from __future__ import annotations

import threading
import time
from dataclasses import dataclass

from app.core.config import Settings


@dataclass(frozen=True)
class AllowDecision:
    allowed: bool
    retry_after_s: float


@dataclass
class _Bucket:
    tokens: float
    updated: float
    last_seen: float
    capacity: float
    refill_per_sec: float


class InMemoryRateLimiter:
    def __init__(self, settings: Settings) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[tuple[str, str], _Bucket] = {}
        self._max_keys = settings.max_rate_limit_keys
        self._limits = {
            "resolve": (float(settings.rate_limit_resolve_per_minute), 60.0),
            "job_create": (float(settings.rate_limit_job_create_per_minute), 60.0),
            "sse": (float(settings.rate_limit_sse_per_session), 60.0),
            "download": (float(settings.rate_limit_download_per_minute), 60.0),
        }

    def allow(self, dimension: str, identity: str, cost: float = 1.0) -> AllowDecision:
        capacity, window_s = self._limits.get(dimension, (10.0, 60.0))
        refill = capacity / window_s
        key = (dimension, identity)
        now = time.monotonic()
        with self._lock:
            if key not in self._buckets and len(self._buckets) >= self._max_keys:
                oldest = min(self._buckets.items(), key=lambda item: item[1].last_seen)
                del self._buckets[oldest[0]]
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = _Bucket(
                    tokens=capacity,
                    updated=now,
                    last_seen=now,
                    capacity=capacity,
                    refill_per_sec=refill,
                )
                self._buckets[key] = bucket
            elapsed = now - bucket.updated
            bucket.tokens = min(bucket.capacity, bucket.tokens + elapsed * bucket.refill_per_sec)
            bucket.updated = now
            bucket.last_seen = now
            if bucket.tokens >= cost:
                bucket.tokens -= cost
                return AllowDecision(True, 0.0)
            missing = cost - bucket.tokens
            retry = missing / bucket.refill_per_sec if bucket.refill_per_sec else window_s
            return AllowDecision(False, retry)

    def sweep(self) -> int:
        now = time.monotonic()
        removed = 0
        with self._lock:
            for key, bucket in list(self._buckets.items()):
                if now - bucket.last_seen > 3600:
                    del self._buckets[key]
                    removed += 1
        return removed
