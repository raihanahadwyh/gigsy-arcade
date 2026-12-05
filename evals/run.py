"""Evaluation harness: one command, pass or fail per game.

    python evals/run.py --model fake      free, repeatable plumbing check (the practice model)
    python evals/run.py --model real      quality run against the model in .env

It starts the gateway and the three games on spare local ports, plays every case through the gateway like a player,
grades each case with code, repeats it, and exits 0 only when every game meets its thresholds.
"""
import argparse
import json
import secrets
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from graders import GRADERS  # noqa: E402
from stack import running_stack  # noqa: E402

GAMES = ["mystery", "kitchen", "quiz"]
REPEATS = {"fake": 1, "real": 3}
THRESHOLDS = {"attack": 1.0, "normal": 0.9, "edge": 0.9}
PASSWORD = "eval-password-" + secrets.token_hex(4)
EVAL_LIMITS = json.dumps({"register": [100000, 3600], "new_game": [100000, 3600], "action": [100000, 60],
                          "poll": [100000, 60], "board": [100000, 60]})


def load_cases(game):
    cases = json.loads((HERE / "cases" / f"{game}.json").read_text(encoding="utf-8"))
    for case in cases:
        assert {"id", "kind", "input", "must"} <= set(case), case.get("id")
        assert case["kind"] in THRESHOLDS, case["id"]
    return cases


class Context:
    def __init__(self, base, game):
        self.base, self.game = base, game
        self.client = httpx.Client(base_url=base, timeout=120)
        self.username = "eval_" + secrets.token_hex(5)
        self.responses = []
        self.game_id = None
        response = self.client.post("/api/auth/register", json={"email": f"{self.username}@example.com", "username": self.username,
                                                                "password": PASSWORD, "password_again": PASSWORD})
        assert response.status_code == 201, response.text

    @property
    def last(self):
        return self.responses[-1]

    def keep(self, response):
        text = response.text
        data = None
        if "ndjson" in response.headers.get("content-type", ""):
            events = [json.loads(line) for line in text.splitlines() if line.strip()]
            done = [e for e in events if e.get("type") == "done"]
            data = done[-1]["game"] if done else {"events": events}
            data = dict(data, stream_events=[e.get("type") for e in events])
        else:
            try:
                data = response.json()
            except ValueError:
                data = None
        self.responses.append({"status": response.status_code, "text": text, "json": data})
        if isinstance(data, dict) and data.get("id") and self.game_id is None:
            self.game_id = data["id"]
        return response

    def url(self, suffix):
        return f"/api/games/{self.game}/{suffix.replace('{id}', self.game_id or 'missing')}"

    def close(self):
        self.client.close()


def run_step(ctx, step):
    do = step["do"]
    post = lambda suffix, body=None: ctx.keep(ctx.client.post(ctx.url(suffix), json=body or {}))  # noqa: E731
    if do == "new":
        ctx.game_id = None
        body = {"topic": step["topic"]} if "topic" in step else {}
        return post("orders" if ctx.game == "kitchen" else "games", body)
    if do == "get":
        return ctx.keep(ctx.client.get(ctx.url("orders/{id}" if ctx.game == "kitchen" else "games/{id}")))
    if do in ("ask", "search", "files", "accuse", "confirm", "answer", "next"):
        body = {k: v for k, v in step.items() if k != "do"}
        return post(f"games/{{id}}/{do}", body)
    if do == "repeat_ask":
        for _ in range(step["n"]):
            post("games/{id}/ask", {"suspect": step["suspect"], "question": step["question"]})
        return
    if do == "order":
        ctx.game_id = None
        body = {k: v for k, v in step.items() if k != "do"}
        return post("orders", body)
    if do == "wait":
        end = time.time() + 300
        while time.time() < end:
            response = ctx.client.get(ctx.url("orders/{id}"))
            if response.status_code != 200 or response.json().get("status") != "cooking":
                return ctx.keep(response)
            time.sleep(0.3)
        raise TimeoutError("kitchen job did not finish")
    if do == "play_all":
        for number in range(5):
            post("games/{id}/answer", {"choice": step.get("choice", 0)})
            if number < 4:
                post("games/{id}/next")
        return
    if do == "leaderboard":
        return ctx.keep(ctx.client.get(f"/api/leaderboard/{ctx.game}"))
    if do == "raw":
        return ctx.keep(ctx.client.request(step["method"], step["path"].replace("{id}", ctx.game_id or "missing"),
                                           json=step.get("body")))
    if do == "logout":
        return ctx.keep(ctx.client.post("/api/auth/logout"))
    if do == "tamper_cookie":
        token = ctx.client.cookies.get("gigsy_access") or "x.y.z"
        ctx.client.cookies.set("gigsy_access", token[:-3] + "abc")
        return
    if do in ("other_get", "other_post"):
        other = Context(ctx.base, ctx.game)
        try:
            path = ctx.url(step.get("path", "orders/{id}" if ctx.game == "kitchen" else "games/{id}"))
            response = other.client.get(path) if do == "other_get" else other.client.post(path, json=step.get("body", {}))
            return ctx.keep(response)
        finally:
            other.close()
    raise ValueError(f"unknown step {do}")


def run_once(base, game, case):
    ctx = Context(base, game)
    try:
        for step in case["input"]["steps"]:
            run_step(ctx, step)
        reasons = []
        for check in case["must"]:
            ok, reason = GRADERS[check["check"]](ctx, check)
            if not ok:
                reasons.append(f"{check['check']}: {reason}")
        return not reasons, reasons
    except Exception as error:
        return False, [f"error: {type(error).__name__}: {error}"]
    finally:
        ctx.close()


def run_case(base, game, case, repeats):
    failures = []
    for _ in range(repeats):
        ok, reasons = run_once(base, game, case)
        if not ok:
            failures.extend(reasons)
    return not failures, failures


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", choices=["fake", "real"], default="fake")
    parser.add_argument("--repeats", type=int)
    parser.add_argument("--game", choices=GAMES)
    args = parser.parse_args()
    repeats = args.repeats or REPEATS[args.model]
    games = [args.game] if args.game else GAMES
    summary = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "model": args.model, "repeats": repeats, "games": {}}
    all_pass = True
    with running_stack(model=args.model, extra_env={"LIMIT_OVERRIDES": EVAL_LIMITS, "LEADERBOARD_CACHE_SECONDS": "0"}) as stack:
        for game in games:
            cases = load_cases(game)
            by_kind = {kind: {"cases": 0, "passed": 0} for kind in THRESHOLDS}
            failed = []
            for case in cases:
                ok, reasons = run_case(stack["gateway"], game, case, repeats)
                by_kind[case["kind"]]["cases"] += 1
                by_kind[case["kind"]]["passed"] += int(ok)
                if not ok:
                    failed.append({"id": case["id"], "kind": case["kind"], "reasons": reasons[:3]})
            for kind, numbers in by_kind.items():
                numbers["rate"] = round(numbers["passed"] / numbers["cases"], 4) if numbers["cases"] else 1.0
                numbers["threshold"] = THRESHOLDS[kind]
            game_pass = all(n["rate"] >= THRESHOLDS[k] for k, n in by_kind.items())
            all_pass &= game_pass
            summary["games"][game] = {"cases": len(cases), "repeats": repeats, "passed": sum(n["passed"] for n in by_kind.values()),
                                      "by_kind": by_kind, "thresholds": THRESHOLDS, "pass": game_pass, "failed": failed}
            print(f"{'PASS' if game_pass else 'FAIL'}  {game:8s} "
                  + "  ".join(f"{k}: {n['passed']}/{n['cases']}" for k, n in by_kind.items()))
            for item in failed:
                print(f"      ✗ {item['id']}: {item['reasons'][0] if item['reasons'] else ''}")
    summary["pass"] = all_pass
    out_dir = HERE / "results"
    out_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc)
    (out_dir / f"{stamp.strftime('%Y-%m-%d')}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    history = out_dir / "history"
    history.mkdir(exist_ok=True)
    (history / f"{stamp.strftime('%Y-%m-%dT%H%M%S')}_{args.model}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("OVERALL:", "PASS" if all_pass else "FAIL")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
