import threading
import time

from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError

from db import Result, User
from shared.arcade import setting

GAMES = ["mystery", "kitchen", "quiz"]
OUTCOMES = {"mystery": {"won", "lost"}, "kitchen": {"served", "refused", "refused_allergy"}, "quiz": {"finished"}}
BOARD_SIZE = 10
CACHE_SECONDS = int(setting("LEADERBOARD_CACHE_SECONDS", "30"))
RANKING = {
    "mystery": "Most cases solved, then fewest questions used on solved cases. Solving is the job; fewer questions shows sharper detective work.",
    "kitchen": "Highest total of critic scores for served dishes, then fewest redos. Only dishes that passed the critic and the allergy check count.",
    "quiz": "Most total ratings points across finished episodes, then most episodes finished.",
}
_cache = {}
_lock = threading.Lock()


def record_result(db, user_id, game, game_ref, outcome, points, effort):
    if game not in GAMES or outcome not in OUTCOMES[game]:
        raise ValueError("unknown game or outcome")
    db.add(Result(user_id=user_id, game=game, game_ref=f"{game}:{game_ref}", outcome=outcome,
                  points=int(points), effort=int(effort)))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return False
    with _lock:
        _cache.pop(game, None)
    return True


def _ranking_rows(db, game):
    if game == "mystery":
        primary = func.sum(case((Result.outcome == "won", 1), else_=0))
        secondary = func.sum(case((Result.outcome == "won", Result.effort), else_=0))
        order = (primary.desc(), secondary.asc())
        labels = ("cases_solved", "questions_used")
    elif game == "kitchen":
        primary = func.sum(case((Result.outcome == "served", Result.points), else_=0))
        secondary = func.sum(case((Result.outcome == "served", Result.effort), else_=0))
        order = (primary.desc(), secondary.asc())
        labels = ("critic_total", "redos")
    else:
        primary = func.sum(Result.points)
        secondary = func.count(Result.id)
        order = (primary.desc(), secondary.desc())
        labels = ("ratings_points", "episodes_finished")
    stmt = (select(Result.user_id, User.username, User.game_id, primary.label("a"), secondary.label("b"))
            .join(User, User.id == Result.user_id).where(Result.game == game)
            .group_by(Result.user_id, User.username, User.game_id).order_by(*order, User.username))
    rows = []
    for rank, row in enumerate(db.execute(stmt).all(), start=1):
        rows.append({"rank": rank, "user_id": row.user_id, "username": row.username, "game_id": row.game_id,
                     labels[0]: int(row.a or 0), labels[1]: int(row.b or 0)})
    return rows


def full_ranking(db, game):
    with _lock:
        hit = _cache.get(game)
        if hit and hit[0] > time.time():
            return hit[1]
    rows = _ranking_rows(db, game)
    with _lock:
        _cache[game] = (time.time() + CACHE_SECONDS, rows)
    return rows


def _public(row):
    return {k: v for k, v in row.items() if k != "user_id"}


def board(db, game, player_id):
    rows = full_ranking(db, game)
    mine = next((r for r in rows if r["user_id"] == player_id), None)
    return {"game": game, "rule": RANKING[game], "top": [_public(r) for r in rows[:BOARD_SIZE]],
            "you": _public(mine) if mine else None}


def clear_cache():
    with _lock:
        _cache.clear()
