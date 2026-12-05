import time

import httpx

from shared.arcade import setting
from shared.logs import REQUEST_ID, log_event


def report_result(player_id, game, game_ref, outcome, points, effort):
    """Tell the gateway a game ended. The gateway ignores a second report of the same game."""
    url = setting("GATEWAY_URL", "http://127.0.0.1:8300") + "/internal/results"
    body = {"player_id": str(player_id), "game": game, "game_ref": str(game_ref), "outcome": outcome,
            "points": int(points), "effort": int(effort)}
    headers = {"x-internal-secret": setting("INTERNAL_SECRET"), "x-request-id": REQUEST_ID.get()}
    for attempt in range(3):
        try:
            response = httpx.post(url, json=body, headers=headers, timeout=5)
            if response.status_code < 500:
                log_event("info", "result_reported", game=game, outcome=outcome, status=response.status_code)
                return response.status_code == 200
        except httpx.HTTPError:
            pass
        time.sleep(0.3 * (attempt + 1))
    log_event("error", "result_report_failed", game=game, outcome=outcome)
    return False
