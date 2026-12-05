import contextvars
import json
import os
import threading
import time
from datetime import datetime, timezone

CALLS = []
RUN_LABEL = contextvars.ContextVar("run_label", default="")
_LOCK = threading.Lock()


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def record(game, step, started, input_tokens, output_tokens, model, outcome="ok", retries=0, ended=None):
    ended = ended or time.time()
    row = {
        "game": game,
        "run": RUN_LABEL.get(),
        "step": step,
        "started_at": iso(started),
        "ended_at": iso(ended),
        "latency_s": round(ended - started, 4),
        "input_tokens": int(input_tokens or 0),
        "output_tokens": int(output_tokens or 0),
        "model": model,
        "outcome": outcome,
        "retries": int(retries),
    }
    with _LOCK:
        CALLS.append(row)
        if len(CALLS) > 5000:
            del CALLS[:1000]
        path = os.environ.get("RECORDER_FILE", "").strip()
        if path:
            with open(path, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(row) + "\n")
    return row
