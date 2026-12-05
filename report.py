"""Cost and latency report: play each game with a fixed scenario, 1 warm-up + 20 counted runs, and record every model call.

    python report.py --runs 20                     the default AI brain from models.json (asks "Continue? (y/n)" first)
    python report.py --runs 20 --profile owl --yes measure another brain (spark, owl, home, explorer...)
    python report.py --runs 2 --model fake         practice dry run (written to reports/practice/, never the graded files)

Outputs: reports/cost_report_<date>.csv (one row per model call), reports/summary.json, reports/cost_report_<date>.md
"""
import argparse
import csv
import json
import math
import os
import secrets
import statistics
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "evals"))
load_dotenv(ROOT / ".env")
from stack import running_stack  # noqa: E402

sys.path.insert(0, str(ROOT))
from shared import models  # noqa: E402

RUNS_PER_GAME = 20
WARMUP_RUNS = 1
SPENDING_LIMIT_USD = float(os.environ.get("SPENDING_LIMIT_USD", "") or 5.0)
PRICE_INPUT_PER_M = float(os.environ.get("PRICE_INPUT_PER_M", "") or 0.0)
PRICE_OUTPUT_PER_M = float(os.environ.get("PRICE_OUTPUT_PER_M", "") or 0.0)
COLUMNS = ["game", "run", "step", "started_at", "ended_at", "latency_s", "input_tokens", "output_tokens", "cost_usd",
           "outcome", "retries", "model"]
SCENARIOS = {
    "mystery": [("ask", {"suspect": "s2", "question": "Who carried the tea tray upstairs?"}),
                ("ask", {"suspect": "s3", "question": "Where were you at 11:40 pm?"}),
                ("ask", {"suspect": "s5", "question": "What did the stairs camera show?"}),
                ("search", {"room": "r4"}),
                ("files", {"question": "What does the camera log say about the stairs?"}),
                ("accuse", {"suspect": "s3", "weapon": "w4"}),
                ("confirm", {"confirmed": True})],
    "kitchen": [("order", {"ingredients": ["rice", "egg", "spinach", "carrot", "chicken"], "allergies": ["peanut"], "servings": 2})],
    "quiz": [("rounds", {"topic": "Space", "rounds": 5})],
}
EXPECTED_CALLS = {"mystery": 5, "kitchen": 4, "quiz": 30}


def percentile(values, share):
    """Nearest-rank percentile: sort, then take the value at position ceil(share * n)."""
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, math.ceil(share * len(ordered)) - 1)
    return ordered[index]


def cost(call, pin=None, pout=None):
    pin = PRICE_INPUT_PER_M if pin is None else pin
    pout = PRICE_OUTPUT_PER_M if pout is None else pout
    return round((int(call["input_tokens"]) * pin + int(call["output_tokens"]) * pout) / 1_000_000, 10)


class Player:
    def __init__(self, ports, secret):
        self.ports, self.secret = ports, secret
        self.player_id = "report-" + secrets.token_hex(3)

    def headers(self, label):
        return {"x-internal-secret": self.secret, "x-player-id": self.player_id, "x-run-label": label,
                "x-model-profile": PROFILE_ID}

    def url(self, game, path):
        return f"http://127.0.0.1:{self.ports[game]}/{path}"


def play_one(player, game, label):
    """Play the fixed scenario once against the real service. Returns the player-action latencies (seconds)."""
    actions = []
    with httpx.Client(timeout=300) as client:
        headers = player.headers(label)

        def timed(method, path, body=None):
            started = time.time()
            response = client.request(method, player.url(game, path), json=body, headers=headers)
            text = response.text
            actions.append(time.time() - started)
            return response, text

        if game == "mystery":
            game_id = client.post(player.url(game, "games"), headers=headers).json()["id"]
            for action, body in SCENARIOS["mystery"]:
                timed("POST", f"games/{game_id}/{action}", body)
        elif game == "kitchen":
            for _, body in SCENARIOS["kitchen"]:
                started = time.time()
                job = client.post(player.url(game, "orders"), json=body, headers=headers).json()
                while client.get(player.url(game, f"orders/{job['id']}"), headers=headers).json()["status"] == "cooking":
                    time.sleep(0.2)
                actions.append(time.time() - started)
        else:
            spec = SCENARIOS["quiz"][0][1]
            started = time.time()
            view = client.post(player.url(game, "games"), json={"topic": spec["topic"]}, headers=headers).json()
            actions.append(time.time() - started)
            for number in range(spec["rounds"]):
                timed("POST", f"games/{view['id']}/answer", {"choice": number % 4})
                if number < spec["rounds"] - 1:
                    timed("POST", f"games/{view['id']}/next")
    return actions


def read_calls(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def summarise(game, rows):
    runs = sorted({int(r["run"]) for r in rows})
    by_run = {run: [r for r in rows if int(r["run"]) == run] for run in runs}
    latencies = [float(r["latency_s"]) for r in rows]
    game_latency = []
    for calls in by_run.values():
        start = min(datetime.fromisoformat(c["started_at"].replace("Z", "+00:00")) for c in calls)
        end = max(datetime.fromisoformat(c["ended_at"].replace("Z", "+00:00")) for c in calls)
        game_latency.append((end - start).total_seconds())
    costs = [sum(float(c["cost_usd"]) for c in calls) for calls in by_run.values()]
    n = max(1, len(runs))
    return {
        "runs": len(runs),
        "calls_avg": round(len(rows) / n, 4),
        "calls_max": max((len(c) for c in by_run.values()), default=0),
        "latency_call_avg": round(statistics.fmean(latencies), 4) if latencies else 0.0,
        "latency_call_p50": round(percentile(latencies, 0.5), 4),
        "latency_call_p95": round(percentile(latencies, 0.95), 4),
        "latency_game_avg": round(statistics.fmean(game_latency), 4) if game_latency else 0.0,
        "latency_game_p95": round(percentile(game_latency, 0.95), 4),
        "tokens_in_avg": round(sum(int(r["input_tokens"]) for r in rows) / n, 4),
        "tokens_out_avg": round(sum(int(r["output_tokens"]) for r in rows) / n, 4),
        "cost_game_avg": round(statistics.fmean(costs), 10) if costs else 0.0,
        "cost_game_max": round(max(costs), 10) if costs else 0.0,
        "error_rate": round(sum(1 for r in rows if r["outcome"] != "ok") / max(1, len(rows)), 4),
        "retry_rate": round(sum(1 for r in rows if int(r["retries"]) > 0) / max(1, len(rows)), 4),
    }


def write_report(rows, actions, model_name, out_dir, date):
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / f"cost_report_{date}.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row[k] for k in COLUMNS})
    summary = {"date": date, "model": model_name, "price_input_per_m": PRICE_INPUT_PER_M,
               "price_output_per_m": PRICE_OUTPUT_PER_M}
    for game in SCENARIOS:
        summary[game] = summarise(game, [r for r in rows if r["game"] == game])
    every = summarise("all", [dict(r, run=f"{list(SCENARIOS).index(r['game'])}{int(r['run']):03d}") for r in rows])
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    tables = dict(summary, arcade=every)

    steps = {}
    for row in rows:
        steps.setdefault((row["game"], row["step"]), []).append(float(row["cost_usd"]))
    costliest = max(steps.items(), key=lambda item: sum(item[1]), default=(("-", "-"), [0]))
    lines = [f"# Gigsy cost and latency report ({date})", "",
             f"Model: `{model_name}` · Prices: ${PRICE_INPUT_PER_M}/1M input tokens, ${PRICE_OUTPUT_PER_M}/1M output tokens · "
             f"{summary['mystery']['runs']} counted runs per game after {WARMUP_RUNS} warm-up run (not counted).", "",
             "Percentiles use the nearest-rank method. Game latency = first model call start to last model call end in a run. "
             "Every number below is recomputed from the CSV by `report.py`.", ""]
    for game in list(SCENARIOS) + ["arcade"]:
        s = tables[game]
        title = "Whole arcade (all calls)" if game == "arcade" else game.title()
        lines += [f"## {title}", "", "| Measure | Value |", "|---|---|",
                  f"| Model calls per game | avg {s['calls_avg']}, max {s['calls_max']} |",
                  f"| Latency per call | avg {s['latency_call_avg']} s, p50 {s['latency_call_p50']} s, p95 {s['latency_call_p95']} s |"]
        if game in actions and actions[game]:
            lines.append(f"| Latency per player action | p50 {percentile(actions[game], 0.5):.3f} s, p95 {percentile(actions[game], 0.95):.3f} s |")
        lines += [f"| Latency per whole game | avg {s['latency_game_avg']} s, p95 {s['latency_game_p95']} s |",
                  f"| Tokens per game | in {s['tokens_in_avg']}, out {s['tokens_out_avg']} |",
                  f"| Cost per game | avg ${s['cost_game_avg']:.6f}, most expensive ${s['cost_game_max']:.6f} |",
                  f"| Error and retry rate | errors {s['error_rate'] * 100:.1f}%, retries {s['retry_rate'] * 100:.1f}% of calls |", ""]
    per_game = [summary[g]["cost_game_avg"] for g in SCENARIOS]
    mix = sum(per_game) / len(per_game)
    lines += ["## Estimate", "",
              f"- Average cost per game (equal mix of the three games): **${mix:.6f}**",
              f"- Estimated cost per **100 games**: **${mix * 100:.4f}**",
              f"- Estimated cost per **1,000 games**: **${mix * 1000:.4f}**",
              f"- Costliest step: **{costliest[0][0]} / {costliest[0][1]}** (${sum(costliest[1]):.6f} across all runs).",
              "", "In plain words: running 1,000 games costs about "
              f"${mix * 1000:.2f} in model fees at today's prices.", "",
              "## One change to cut cost or latency", "",
              "_Fill in after re-running with the change: for example, cap the quiz panel's output tokens or put the static "
              "persona text first so repeated prompt prefixes are billed at the cached rate. Compare `cost_game_avg` and "
              "`latency_call_p50` before and after._", ""]
    (out_dir / f"cost_report_{date}.md").write_text("\n".join(lines), encoding="utf-8")
    return csv_path


PROFILE_ID = ""


def main():
    global PROFILE_ID, PRICE_INPUT_PER_M, PRICE_OUTPUT_PER_M
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--runs", type=int, default=RUNS_PER_GAME)
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--model", choices=["real", "fake"], default="real")
    parser.add_argument("--profile", help="AI brain id from models.json (default: the default brain)")
    args = parser.parse_args()
    if args.model == "real":
        if models.forced_practice():
            raise SystemExit("LLM_PROVIDER=fake forces the practice model. Clear it in .env, or use --model fake.")
        PROFILE_ID = args.profile or models.default_id()
        cfg = models.resolve(PROFILE_ID)
        if cfg["provider"] == "fake" or not models.configured(PROFILE_ID):
            raise SystemExit(f"The AI brain '{PROFILE_ID}' is not set up (model, address or key missing in .env).")
        if cfg["local"] or cfg["price_input_per_m"] or cfg["price_output_per_m"]:
            PRICE_INPUT_PER_M, PRICE_OUTPUT_PER_M = cfg["price_input_per_m"], cfg["price_output_per_m"]
        print(f"Measuring brain '{cfg['name']}' ({cfg['model']}) at ${PRICE_INPUT_PER_M}/1M in, ${PRICE_OUTPUT_PER_M}/1M out.")
    total_runs = args.runs + WARMUP_RUNS
    expected = sum(EXPECTED_CALLS.values()) * total_runs
    print(f"About to play {total_runs} games of each of the 3 games ({WARMUP_RUNS} warm-up). "
          f"Expected model calls: about {expected}. Spending limit: ${SPENDING_LIMIT_USD}.")
    if not args.yes and input("Continue? (y/n) ").strip().lower() != "y":
        return 1
    recorder = Path(tempfile.mkdtemp(prefix="gigsy-report-")) / "calls.jsonl"
    actions = {game: [] for game in SCENARIOS}
    stopped = False
    with running_stack(model=args.model, recorder_file=recorder,
                       extra_env={"LIMIT_OVERRIDES": json.dumps({"new_game": [100000, 3600]})}) as stack:
        player = Player(stack["ports"], stack["env"]["INTERNAL_SECRET"])
        for game in SCENARIOS:
            for run in range(-WARMUP_RUNS + 1, args.runs + 1):
                label = "warmup" if run <= 0 else str(run)
                timings = play_one(player, game, label)
                if run > 0:
                    actions[game].extend(timings)
                spent = sum(cost(c) for c in read_calls(recorder))
                print(f"  {game} run {label}: done (spent so far ${spent:.5f})")
                if spent > SPENDING_LIMIT_USD:
                    print("Spending limit reached. Stopping early.")
                    stopped = True
                    break
            if stopped:
                break
    rows = []
    for call in read_calls(recorder):
        if call["run"] in ("", "warmup"):
            continue
        rows.append(dict(call, run=int(call["run"]), cost_usd=cost(call)))
    model_names = sorted({r["model"] for r in rows})
    date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out_dir = ROOT / "reports" if args.model == "real" else ROOT / "reports" / "practice"
    path = write_report(rows, actions, ",".join(model_names) or "none", out_dir, date)
    print(f"Wrote {path} and summary.json ({len(rows)} calls).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
