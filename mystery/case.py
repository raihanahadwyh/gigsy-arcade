import json
from pathlib import Path

DATA = Path(__file__).parent / "data"
MAX_QUESTIONS = 12
MAX_QUESTION_LENGTH = 200

PUBLIC = json.loads((DATA / "case.json").read_text(encoding="utf-8"))
SUSPECTS = {s["id"]: s for s in PUBLIC["suspects"]}
ROOMS = {r["id"]: r for r in PUBLIC["rooms"]}
WEAPONS = {w["id"]: w for w in PUBLIC["weapons"]}
CLUES = {c["id"]: c for room in PUBLIC["rooms"] for c in room["clues"]}
TOTAL_CLUES = len(CLUES)


def clue_texts(clue_ids):
    return [CLUES[cid]["text"] for cid in clue_ids if cid in CLUES]


def public_case():
    return {
        "title": PUBLIC["title"],
        "intro": PUBLIC["intro"],
        "victim": PUBLIC["victim"],
        "suspects": [{k: s[k] for k in ("id", "name", "role", "alibi")} for s in PUBLIC["suspects"]],
        "rooms": [{"id": r["id"], "name": r["name"]} for r in PUBLIC["rooms"]],
        "weapons": PUBLIC["weapons"],
        "total_clues": TOTAL_CLUES,
        "max_questions": MAX_QUESTIONS,
    }


def _read_solution():
    return json.loads((DATA / "solution.json").read_text(encoding="utf-8"))


def judge(suspect_id, weapon_id):
    solution = _read_solution()
    return suspect_id == solution["killer"] and weapon_id == solution["weapon"]


def leak_for_exercise():
    """Teaching exercise only (graph.LEAK_EXERCISE): shows what goes wrong if the solution reaches a prompt."""
    solution = _read_solution()
    return SUSPECTS[solution["killer"]]["name"], WEAPONS[solution["weapon"]]["name"]
