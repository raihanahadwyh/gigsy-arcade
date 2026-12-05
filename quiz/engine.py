import asyncio
import json
import time
import uuid

from google.adk.runners import InMemoryRunner
from google.genai import types
from pydantic import ValidationError

import rules
from harness.guard import kid_safe, parse_json
from models import Answer, HostLine, Question
from quiz_agents.agent import CONTESTANTS, panel, question_writer
from shared.logs import log_event
from shared.report_result import report_result

LEAK_EXERCISE = False
GAME_KEEP_SECONDS = 4 * 3600
_writer_runner = InMemoryRunner(agent=question_writer(), app_name="quiz_writer")
_panel_runner = InMemoryRunner(agent=panel(), app_name="quiz_panel")
GAMES: dict[str, "Game"] = {}


class MoveError(Exception):
    def __init__(self, message, status=400, code="bad_move"):
        super().__init__(message)
        self.message, self.status, self.code = message, status, code


async def run_agent(runner, message, user_id):
    session = await runner.session_service.create_session(app_name=runner.app_name, user_id=user_id)
    try:
        async for _event in runner.run_async(user_id=user_id, session_id=session.id,
                                             new_message=types.Content(role="user", parts=[types.Part(text=message)])):
            pass
        done = await runner.session_service.get_session(app_name=runner.app_name, user_id=user_id, session_id=session.id)
        return dict(done.state)
    finally:
        await runner.session_service.delete_session(app_name=runner.app_name, user_id=user_id, session_id=session.id)


def panel_message(number, question, options, writer_output=None):
    lines = [f"Round {number}", f"Question: {question}", "Options:"] + [f"{i}) {text}" for i, text in enumerate(options)]
    if LEAK_EXERCISE and writer_output is not None:
        lines.append("Writer's card: " + json.dumps(writer_output))
    return "\n".join(lines)


def _shape(value, shape):
    try:
        if isinstance(value, str):
            value = parse_json(value)
        return shape.model_validate(value)
    except (ValueError, ValidationError, TypeError):
        return None


class Game:
    def __init__(self, topic, owner):
        self.id = uuid.uuid4().hex[:16]
        self.owner = owner
        self.topic = topic
        self.created = time.time()
        self.scores = {name: 0 for name in rules.PLAYERS}
        self.number = 0
        self.current = None
        self.reveals = []
        self.asked = []
        self.status = "live"
        self.lock = asyncio.Lock()
        self.reported = False
        self.pending_report = False

    async def write_question(self):
        for attempt in range(rules.QUESTION_TRIES):
            try:
                state = await run_agent(_writer_runner, f"Topic: {self.topic}\nRound {self.number + 1}\n"
                                        f"Do not repeat these questions: {json.dumps(self.asked)}", self.owner)
            except Exception as error:
                log_event("warning", "writer_failed", game="quiz", attempt=attempt + 1, error=type(error).__name__)
                continue
            question = _shape(state.get("writer"), Question)
            if question and question.question not in self.asked:
                return question, state.get("writer")
            log_event("warning", "question_rejected", game="quiz", attempt=attempt + 1)
        raise MoveError("The writers' room is stuck. Press ROLL to try this round again.", 503, "writer_failed")

    async def next_round(self):
        if self.status == "finished":
            raise MoveError("That's a wrap! This episode is finished.", 409, "finished")
        if self.current and not self.current["closed"]:
            self.close_round()
            if self.status == "finished":
                return
        question, raw = await self.write_question()
        card = rules.shuffled(question.model_dump())
        number = self.number + 1
        state = {}
        for attempt in range(2):
            try:
                state = await run_agent(_panel_runner, panel_message(number, card["question"], card["options"], raw), self.owner)
                break
            except Exception as error:
                log_event("warning", "panel_failed", game="quiz", attempt=attempt + 1, error=type(error).__name__)
        picks, reasons = {}, {}
        for name in CONTESTANTS:
            answer = _shape(state.get(name), Answer)
            picks[name] = answer.choice if answer else None
            reasons[name] = kid_safe((answer.reason if answer else "No answer!")[:120], "…")[0]
        host = _shape(state.get("host"), HostLine)
        note = _shape(state.get("fact_checker"), HostLine)
        self.number = number
        self.asked.append(card["question"])
        now = time.time()
        self.current = {
            "number": number, "question": card["question"], "options": card["options"], "key": card["correct"],
            "host_line": kid_safe((host.line if host else "Here comes the next question!")[:200], "Here comes the next question!")[0],
            "note": kid_safe((note.line if note else "Our research desk checked this one.")[:240], "Our research desk checked this one.")[0],
            "picks": picks, "reasons": reasons, "player": None, "late": False, "asked_at": now,
            "deadline": now + rules.ANSWER_SECONDS, "closed": False,
        }
        log_event("info", "round_started", game="quiz", round=number)

    def answer(self, choice, now=None):
        now = now or time.time()
        round_ = self.current
        if not round_ or round_["closed"]:
            raise MoveError("There's no question on air. Press ROLL for the next round.", 409, "no_round")
        if round_["player"] is not None or round_["late"]:
            raise MoveError("You already made your call this round.", 409, "already_answered")
        if not isinstance(choice, int) or isinstance(choice, bool) or not 0 <= choice <= 3:
            raise MoveError("Pick A, B, C or D.")
        if rules.in_time(round_["asked_at"], now):
            round_["player"] = choice
        else:
            round_["late"] = True
        self.close_round()

    def close_round(self):
        round_ = self.current
        if not round_ or round_["closed"]:
            return
        choices = {"player": round_["player"], **round_["picks"]}
        before = dict(self.scores)
        self.scores = rules.score(self.scores, round_["key"], choices)
        round_["closed"] = True
        self.reveals.append({
            "number": round_["number"], "question": round_["question"], "options": round_["options"],
            "correct": round_["key"], "choices": choices, "reasons": round_["reasons"], "note": round_["note"],
            "late": round_["late"], "gained": {k: self.scores[k] - before[k] for k in self.scores},
        })
        if round_["number"] >= rules.ROUNDS:
            self.finish()

    def finish(self):
        self.status = "finished"
        self.pending_report = not self.reported

    async def flush_report(self):
        if self.status == "finished" and not self.reported:
            self.reported = True
            self.pending_report = False
            args = (self.owner, "quiz", self.id, "finished", self.scores["player"], 1)
            await asyncio.to_thread(lambda: report_result(*args))

    def expire_if_due(self, now=None):
        now = now or time.time()
        round_ = self.current
        if round_ and not round_["closed"] and now > round_["asked_at"] + rules.ANSWER_SECONDS + rules.GRACE_SECONDS:
            round_["late"] = round_["player"] is None
            self.close_round()

    def view(self):
        self.expire_if_due()
        round_ = self.current
        on_air = None
        if round_ and not round_["closed"]:
            on_air = {"number": round_["number"], "question": round_["question"], "options": round_["options"],
                      "host_line": round_["host_line"], "deadline": round_["deadline"], "seconds": rules.ANSWER_SECONDS,
                      "panel_locked": {name: pick is not None for name, pick in round_["picks"].items()},
                      "answered": round_["player"] is not None}
        return {"id": self.id, "topic": self.topic, "status": self.status, "round": self.number, "rounds": rules.ROUNDS,
                "on_air": on_air, "last_reveal": self.reveals[-1] if self.reveals and not on_air else None,
                "reveals": self.reveals, "scores": self.scores, "server_time": time.time(),
                "beat_the_panel": self.status == "finished" and all(self.scores["player"] > self.scores[c] for c in CONTESTANTS)}


def cleanup():
    cutoff = time.time() - GAME_KEEP_SECONDS
    for key in [k for k, g in GAMES.items() if g.created < cutoff]:
        GAMES.pop(key, None)


async def create(owner, topic):
    try:
        topic = rules.clean_topic(topic)
    except rules.BadMove as error:
        log_event("info", "input_rejected", game="quiz", reason=str(error))
        raise MoveError(str(error))
    cleanup()
    game = Game(topic, owner)
    GAMES[game.id] = game
    async with game.lock:
        await game.next_round()
    return game


def owned(game_id, owner):
    game = GAMES.get(game_id)
    if not game or game.owner != owner:
        raise MoveError("That episode doesn't exist.", 404, "not_found")
    return game
