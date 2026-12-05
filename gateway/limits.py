import math
import threading
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timezone

from fastapi import HTTPException

import config
from shared.arcade import setting
from shared.logs import log_event

REDIS_URL = setting("REDIS_URL", "memory://")


def too_many(wait, message="Too many requests. Please wait a moment."):
    return HTTPException(429, message, headers={"Retry-After": str(max(1, int(math.ceil(wait))))})


class MemoryWindow:
    """Single-process sliding window. Used only by the Player build (one process)."""

    def __init__(self):
        self.hits = defaultdict(deque)
        self.lock = threading.Lock()

    def count(self, key, window):
        with self.lock:
            q = self.hits[key]
            cutoff = time.time() - window
            while q and q[0] <= cutoff:
                q.popleft()
            return len(q), (q[0] if q else None)

    def add(self, key, window):
        with self.lock:
            self.hits[key].append(time.time())

    def reset(self):
        with self.lock:
            self.hits.clear()


class RedisWindow:
    """Sliding window in a Redis sorted set, shared by every gateway worker."""

    def __init__(self, url):
        import redis
        self.client = redis.Redis.from_url(url, decode_responses=True)

    def count(self, key, window):
        now = time.time()
        pipe = self.client.pipeline()
        pipe.zremrangebyscore(key, 0, now - window)
        pipe.zcard(key)
        pipe.zrange(key, 0, 0, withscores=True)
        _, size, oldest = pipe.execute()
        return size, (oldest[0][1] if oldest else None)

    def add(self, key, window):
        now = time.time()
        pipe = self.client.pipeline()
        pipe.zadd(key, {f"{now}:{uuid.uuid4().hex[:6]}": now})
        pipe.expire(key, int(window) + 5)
        pipe.execute()

    def reset(self):
        for key in self.client.scan_iter("limit:*"):
            self.client.delete(key)


store = MemoryWindow() if REDIS_URL.startswith("memory") else RedisWindow(REDIS_URL)


def _key(rule, who):
    return f"limit:{rule}:{who}"


def check(rule, who, message=None):
    size, window = config.LIMITS[rule]
    count, oldest = store.count(_key(rule, who), window)
    if count >= size:
        wait = (oldest + window - time.time()) if oldest else window
        log_event("warning", "rate_limited", rule=rule)
        raise too_many(wait, message or "Too many requests. Please wait a moment.")


def add(rule, who):
    store.add(_key(rule, who), config.LIMITS[rule][1])


def take(rule, who, message=None):
    check(rule, who, message)
    add(rule, who)


def take_daily_model_action(player_id):
    day = datetime.now(timezone.utc).strftime("%Y%m%d")
    key = f"limit:daily:{player_id}:{day}"
    count, _ = store.count(key, 86400)
    if count >= config.DAILY_MODEL_ACTIONS:
        tomorrow = 86400 - (time.time() % 86400)
        log_event("warning", "daily_budget_reached")
        raise too_many(tomorrow, "Gigsy City is closing for today! Come back tomorrow for more shifts.")
    store.add(key, 86400)
