from sqlalchemy import select

import config
from db import Result, Unlock
from results import BOARD_SIZE, full_ranking

STAMPS = {"mystery": "won", "kitchen": "served", "quiz": "finished"}
PROFESSION_NAMES = {"mystery": "Detective", "kitchen": "Chef", "quiz": "TV Producer"}
RANKS = [(15, "Expert"), (5, "Senior"), (1, "Junior"), (0, "Trainee")]


def sparks_for(result):
    if result.game == "mystery":
        return 100 + 5 * max(0, 12 - result.effort) if result.outcome == "won" else 20
    if result.game == "kitchen":
        if result.outcome == "served":
            return max(10, 10 * result.points - 10 * result.effort)
        return 15 if result.outcome == "refused_allergy" else 5
    return result.points + 10


def passport(db, user):
    results = db.scalars(select(Result).where(Result.user_id == user.id)).all()
    unlocks = db.scalars(select(Unlock).where(Unlock.user_id == user.id)).all()
    jobs = {}
    for game, success in STAMPS.items():
        mine = [r for r in results if r.game == game]
        wins = sum(1 for r in mine if r.outcome == success)
        rank = None
        if mine:
            rank = next(name for need, name in RANKS if wins >= need)
            if rank == "Expert":
                top = [r["user_id"] for r in full_ranking(db, game)[:BOARD_SIZE]]
                if user.id not in top:
                    rank = "Senior"
        jobs[game] = {"profession": PROFESSION_NAMES[game], "stamp": wins > 0, "shifts": len(mine),
                      "successes": wins, "rank": rank, "sparks": sum(sparks_for(r) for r in mine)}
    complete = all(job["stamp"] for job in jobs.values())
    used_free = sum(1 for u in unlocks if u.source == "passport")
    return {
        "jobs": jobs,
        "stamps": sum(1 for job in jobs.values() if job["stamp"]),
        "complete": complete,
        "sparks": sum(job["sparks"] for job in jobs.values()),
        "free_unlocks": max(0, (1 if complete else 0) - used_free),
        "unlocked": [u.profession for u in unlocks],
        "next_district": [{"id": key, **value, "unlocked": any(u.profession == key for u in unlocks), "playable": False}
                          for key, value in config.PROFESSIONS.items()],
    }


def unlock_free(db, user, profession):
    if profession not in config.PROFESSIONS:
        return None, "unknown"
    state = passport(db, user)
    if profession in state["unlocked"]:
        return None, "already"
    if not state["complete"] or state["free_unlocks"] < 1:
        return None, "locked"
    db.add(Unlock(user_id=user.id, profession=profession, source="passport"))
    db.commit()
    return profession, "ok"
