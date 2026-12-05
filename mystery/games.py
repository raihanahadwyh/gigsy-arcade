import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

import case
from graph import build_graph
from harness.guard import InputRejected, clean_input
from shared.arcade import setting
from shared.llm import ModelError
from shared.logs import log_event
from shared.report_result import report_result

DATA_DIR = Path(setting("MYSTERY_DATA_DIR", str(Path(__file__).parent / "state")))
DATA_DIR.mkdir(parents=True, exist_ok=True)
_conn = sqlite3.connect(DATA_DIR / "mystery.db", check_same_thread=False)
_conn.execute("CREATE TABLE IF NOT EXISTS games (id TEXT PRIMARY KEY, owner TEXT, created REAL, reported INTEGER DEFAULT 0)")
_conn.commit()
_db_lock = threading.Lock()
checkpointer = SqliteSaver(sqlite3.connect(DATA_DIR / "checkpoints.db", check_same_thread=False))
GRAPH = build_graph(checkpointer)
_game_locks: dict[str, threading.Lock] = {}


class GameError(Exception):
    def __init__(self, message, status=400, code="bad_move"):
        super().__init__(message)
        self.message, self.status, self.code = message, status, code


def _config(game_id):
    return {"configurable": {"thread_id": game_id}}


def lock_for(game_id):
    with _db_lock:
        return _game_locks.setdefault(game_id, threading.Lock())


def create(owner):
    game_id = uuid.uuid4().hex[:16]
    with _db_lock:
        _conn.execute("INSERT INTO games (id, owner, created) VALUES (?, ?, ?)", (game_id, owner, time.time()))
        _conn.commit()
    GRAPH.invoke({"turn": {"action": "start"}, "history": [{"who": "narrator", "text": case.PUBLIC["intro"]}], "clues": [],
                                          "searched": [], "questions_used": 0, "tokens_used": 0, "status": "investigating"}, _config(game_id))
    log_event("info", "game_created", game="mystery", game_ref=game_id)
    return game_id


def owned(game_id, owner):
    with _db_lock:
        row = _conn.execute("SELECT owner FROM games WHERE id = ?", (game_id,)).fetchone()
    if not row or row[0] != owner:
        raise GameError("That case file doesn't exist.", 404, "not_found")


def snapshot(game_id):
    return GRAPH.get_state(_config(game_id))


def pending(snap):
    for task in snap.tasks or ():
        for item in task.interrupts or ():
            return item.value
    return None


def view(game_id):
    snap = snapshot(game_id)
    state = snap.values or {}
    used = state.get("questions_used", 0)
    return {
        "id": game_id,
        "status": state.get("status", "investigating"),
        "questions_used": used,
        "questions_left": max(0, case.MAX_QUESTIONS - used),
        "clues": [{"id": cid, "text": case.CLUES[cid]["text"]} for cid in state.get("clues", [])],
        "searched": state.get("searched", []),
        "history": state.get("history", [])[-80:],
        "pending_accusation": pending(snap),
        "accusation": state.get("accusation"),
        "case": case.public_case(),
    }


def _check_open(game_id):
    snap = snapshot(game_id)
    state = snap.values or {}
    if state.get("status") in ("won", "lost"):
        raise GameError("This case is closed. Start a new one!", 409, "finished")
    return snap, state


def validate_turn(game_id, owner, action, body):
    owned(game_id, owner)
    snap, state = _check_open(game_id)
    if pending(snap) and action != "confirm":
        raise GameError("Answer the 'Are you sure?' question first.", 409, "confirm_first")
    try:
        if action == "ask":
            if body.get("suspect") not in case.SUSPECTS:
                raise GameError("Pick one of the five suspects.")
            if state.get("questions_used", 0) >= case.MAX_QUESTIONS:
                raise GameError("You have no questions left. Time to search, read the files or accuse!", 409, "no_questions")
            question = clean_input(body.get("question", ""), limit=case.MAX_QUESTION_LENGTH)
            return {"action": "ask", "suspect": body["suspect"], "question": question}
        if action == "search":
            if body.get("room") not in case.ROOMS:
                raise GameError("Pick one of the four rooms.")
            return {"action": "search", "room": body["room"]}
        if action == "files":
            return {"action": "files", "question": clean_input(body.get("question", ""), limit=case.MAX_QUESTION_LENGTH)}
        if action == "accuse":
            if body.get("suspect") not in case.SUSPECTS or body.get("weapon") not in case.WEAPONS:
                raise GameError("Choose one suspect and one weapon.")
            return {"action": "accuse", "suspect": body["suspect"], "weapon": body["weapon"]}
    except InputRejected as error:
        log_event("info", "input_rejected", game="mystery", reason=str(error))
        raise GameError(str(error))
    raise GameError("Unknown action.", 404, "not_found")


def stream_turn(game_id, owner, turn):
    """Run one turn of the graph. Yields events for the page: tokens while a suspect speaks, then the new view."""
    with lock_for(game_id):
        try:
            for mode, chunk in GRAPH.stream({"turn": turn}, _config(game_id), stream_mode=["custom", "updates"]):
                if mode == "custom":
                    yield chunk
        except ModelError as error:
            log_event("warning", "turn_failed", game="mystery", game_ref=game_id)
            yield {"type": "error", "message": error.args[0]}
        _after_turn(game_id, owner)
        yield {"type": "done", "game": view(game_id)}


def run_turn(game_id, owner, turn):
    error = None
    for event in stream_turn(game_id, owner, turn):
        if event["type"] == "error":
            error = event["message"]
    if error:
        raise GameError(error, 503, "model_failed")
    return view(game_id)


def confirm(game_id, owner, confirmed):
    owned(game_id, owner)
    snap, _ = _check_open(game_id)
    if not pending(snap):
        raise GameError("There is no accusation waiting.", 409, "nothing_pending")
    with lock_for(game_id):
        GRAPH.invoke(Command(resume=bool(confirmed)), _config(game_id))
        _after_turn(game_id, owner)
    return view(game_id)


def _after_turn(game_id, owner):
    state = snapshot(game_id).values or {}
    if state.get("status") not in ("won", "lost"):
        return
    with _db_lock:
        reported = _conn.execute("SELECT reported FROM games WHERE id = ?", (game_id,)).fetchone()[0]
    if reported:
        return
    won = state["status"] == "won"
    if report_result(owner, "mystery", game_id, "won" if won else "lost", 1 if won else 0, state.get("questions_used", 0)):
        with _db_lock:
            _conn.execute("UPDATE games SET reported = 1 WHERE id = ?", (game_id,))
            _conn.commit()


def dumps(event):
    return json.dumps(event) + "\n"
