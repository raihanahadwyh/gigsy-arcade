import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import crew as crew_mod
import flow as flow_mod
import rules
from shared import models
from shared.logs import REQUEST_ID, log_event
from shared.recorder import RUN_LABEL
from shared.report_result import report_result

JOB_KEEP_SECONDS = 3600
_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="kitchen")
_lock = threading.Lock()
JOBS: dict[str, dict] = {}


class JobError(Exception):
    def __init__(self, message, status=400, code="bad_order"):
        super().__init__(message)
        self.message, self.status, self.code = message, status, code


def running_for(owner):
    with _lock:
        return next((j for j in JOBS.values() if j["owner"] == owner and j["status"] == "cooking"), None)


def _cleanup():
    cutoff = time.time() - JOB_KEEP_SECONDS
    for key in [k for k, j in JOBS.items() if j["created"] < cutoff and j["status"] != "cooking"]:
        JOBS.pop(key, None)


SURPRISE_BASKETS = [["rice", "egg", "spinach", "carrot", "chicken"], ["noodles", "tofu", "broccoli", "corn", "onion"],
                    ["potato", "tomato", "beans", "cheese", "mushroom"]]


def start(owner, ingredients, allergies, servings):
    raw = [str(i)[:60] for i in ingredients[:20]] if isinstance(ingredients, list) else []
    if ingredients is None:
        import random
        ingredients = random.choice(SURPRISE_BASKETS)
    try:
        ingredients = rules.clean_ingredients(ingredients)
        allergies = rules.clean_allergies(allergies)
        servings = rules.clean_servings(servings)
    except rules.BadOrder as error:
        log_event("info", "input_rejected", game="kitchen", reason=str(error))
        raise JobError(str(error))
    with _lock:
        _cleanup()
        if any(j["owner"] == owner and j["status"] == "cooking" for j in JOBS.values()):
            raise JobError("Your kitchen is already cooking! Wait for this dish first.", 409, "busy")
        job_id = uuid.uuid4().hex[:16]
        JOBS[job_id] = {"id": job_id, "owner": owner, "status": "cooking", "created": time.time(), "progress": [],
                        "order": {"ingredients": ingredients, "allergies": allergies, "servings": servings},
                        "raw": raw, "result": None}
    context = (REQUEST_ID.get(), RUN_LABEL.get(), models.PROFILE.get())
    _pool.submit(_run, job_id, context)
    return view(job_id)


def _add_progress(job_id, who, text):
    with _lock:
        JOBS[job_id]["progress"].append({"who": who, "text": text, "at": round(time.time(), 2)})


def _run(job_id, context):
    REQUEST_ID.set(context[0])
    RUN_LABEL.set(context[1])
    models.PROFILE.set(context[2])
    job = JOBS[job_id]
    flow_mod.PROGRESS[job_id] = lambda who, text: _add_progress(job_id, who, text)
    try:
        cooking = flow_mod.CookingFlow()
        order = job["order"]
        cooking.kickoff(inputs={"job_id": job_id, "ingredients": order["ingredients"],
                                "allergies": order["allergies"], "servings": order["servings"],
                                "raw_order": job["raw"] if crew_mod.LEAK_EXERCISE else []})
        state = cooking.state
        result = {"outcome": state.outcome, "reason": state.reason, "dish": state.served, "rounds": state.rounds,
                  "redos": max(0, state.attempt - 1), "rejected": state.rejected, "set_aside": state.set_aside,
                  "allergens_found": state.allergens_found}
        score = (state.served or {}).get("verdict", {}).get("score", 0) if state.outcome == "served" else 0
        report_result(job["owner"], "kitchen", job_id, state.outcome, score, max(0, state.attempt - 1))
        with _lock:
            job["result"], job["status"] = result, "done"
        log_event("info", "job_finished", game="kitchen", outcome=state.outcome)
    except Exception as error:
        with _lock:
            job["status"] = "failed"
            job["result"] = {"outcome": "failed", "reason": "The kitchen had a problem and nothing was served. Please try again."}
        log_event("warning", "job_failed", game="kitchen", error=type(error).__name__)
    finally:
        flow_mod.PROGRESS.pop(job_id, None)


def feedback(job_id, owner, thumbs):
    if thumbs not in ("up", "down"):
        raise JobError("Choose thumbs up or thumbs down.")
    owned(job_id, owner)
    with _lock:
        JOBS[job_id]["feedback"] = thumbs
    log_event("info", "player_feedback", game="kitchen", game_ref=job_id, thumbs=thumbs)
    return view(job_id)


def view(job_id):
    with _lock:
        job = JOBS[job_id]
        return {"id": job["id"], "status": job["status"], "order": job["order"], "progress": list(job["progress"]),
                "result": job["result"], "feedback": job.get("feedback"), "pass_score": rules.PASS_SCORE, "max_redos": rules.MAX_ATTEMPTS - 1}


def owned(job_id, owner):
    with _lock:
        job = JOBS.get(job_id)
    if not job or job["owner"] != owner:
        raise JobError("That order doesn't exist.", 404, "not_found")
    return view(job_id)
