"""The AI brains a player may choose. Only friendly names reach the page; keys and addresses stay here."""
import time

import httpx

from shared import models

PROBE_SECONDS = 30
_probe_cache: dict[str, tuple[float, bool]] = {}


async def _local_up(base_url):
    hit = _probe_cache.get(base_url)
    if hit and hit[0] > time.time():
        return hit[1]
    try:
        async with httpx.AsyncClient(timeout=1.5) as client:
            response = await client.get(base_url.rstrip("/") + "/models")
            up = response.status_code < 500
    except httpx.HTTPError:
        up = False
    _probe_cache[base_url] = (time.time() + PROBE_SECONDS, up)
    return up


async def ready(profile_id):
    if profile_id not in models.ids() or not models.configured(profile_id):
        return False
    if models.forced_practice():
        return next(p for p in models.load()["profiles"] if p["id"] == profile_id).get("provider") == "fake"
    cfg = models.resolve(profile_id)
    if cfg["provider"] != "fake" and cfg["local"]:
        return await _local_up(cfg["base_url"])
    return True


async def choice_for(user):
    wanted = user.model_profile
    if wanted and await ready(wanted):
        return wanted
    default = models.default_id()
    if await ready(default):
        return default
    profiles = models.load()["profiles"]
    ordered = [p["id"] for p in profiles if p.get("provider") != "fake"] + [p["id"] for p in profiles if p.get("provider") == "fake"]
    for profile_id in ordered:
        if await ready(profile_id):
            return profile_id
    return default


async def listing(user):
    brains = []
    for brain in models.public_list():
        brains.append(dict(brain, ready=await ready(brain["id"])))
    return {"current": await choice_for(user), "brains": brains, "practice_only": models.forced_practice()}
