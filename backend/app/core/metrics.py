from __future__ import annotations

import os
import shutil
import threading
import time
from collections import deque
from pathlib import Path


class _LatencyTracker:
    def __init__(self, maxlen: int = 512) -> None:
        self._samples: deque[float] = deque(maxlen=maxlen)
        self._count = 0
        self._sum = 0.0
        self._max = 0.0

    def observe(self, value_ms: float) -> None:
        v = max(0.0, float(value_ms))
        self._samples.append(v)
        self._count += 1
        self._sum += v
        if v > self._max:
            self._max = v

    def summary(self) -> dict[str, float | int]:
        if self._count == 0:
            return {"count": 0, "avg_ms": 0.0, "p50_ms": 0.0, "p95_ms": 0.0, "max_ms": 0.0}
        ordered = sorted(self._samples)
        n = len(ordered)
        p50 = ordered[int(0.50 * (n - 1))] if n else 0.0
        p95 = ordered[int(0.95 * (n - 1))] if n else 0.0
        return {
            "count": self._count,
            "avg_ms": round(self._sum / self._count, 2),
            "p50_ms": round(p50, 2),
            "p95_ms": round(p95, 2),
            "max_ms": round(self._max, 2),
        }


class MetricsRegistry:
    """Thread-safe bounded in-memory metrics for observability without leaking PII or paths."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._started_at = time.time()
        self._counters: dict[str, int] = {
            "api_requests_2xx": 0,
            "api_requests_4xx": 0,
            "api_requests_5xx": 0,
            "api_errors_total": 0,
            "playlist_extractions_total": 0,
            "playlist_extractions_succeeded": 0,
            "playlist_extractions_failed": 0,
            "playlist_cache_hits": 0,
            "source_rate_limited_total": 0,
            "jobs_created_total": 0,
            "jobs_completed_total": 0,
            "jobs_partially_completed_total": 0,
            "jobs_failed_total": 0,
            "jobs_cancelled_total": 0,
            "tracks_completed_total": 0,
            "tracks_failed_total": 0,
            "conversion_failures_total": 0,
            "cleanup_failures_total": 0,
            "archive_bytes_total": 0,
            "archives_created_total": 0,
        }
        self._max_archive_bytes = 0
        self._api_latency = _LatencyTracker()
        self._extraction_latency = _LatencyTracker()
        self._queue_wait = _LatencyTracker()

    def inc(self, name: str, amount: int = 1) -> None:
        with self._lock:
            self._counters[name] = self._counters.get(name, 0) + amount

    def record_api_request(self, status_code: int, duration_ms: float) -> None:
        with self._lock:
            if 200 <= status_code < 400:
                self._counters["api_requests_2xx"] += 1
            elif 400 <= status_code < 500:
                self._counters["api_requests_4xx"] += 1
                self._counters["api_errors_total"] += 1
            else:
                self._counters["api_requests_5xx"] += 1
                self._counters["api_errors_total"] += 1
            self._api_latency.observe(duration_ms)

    def record_extraction(
        self, *, ok: bool, duration_ms: float, cache_hit: bool = False, rate_limited: bool = False
    ) -> None:
        with self._lock:
            self._counters["playlist_extractions_total"] += 1
            if ok:
                self._counters["playlist_extractions_succeeded"] += 1
            else:
                self._counters["playlist_extractions_failed"] += 1
            if cache_hit:
                self._counters["playlist_cache_hits"] += 1
            if rate_limited:
                self._counters["source_rate_limited_total"] += 1
            self._extraction_latency.observe(duration_ms)

    def record_queue_wait(self, wait_ms: float) -> None:
        with self._lock:
            self._queue_wait.observe(wait_ms)

    def record_archive(self, size_bytes: int) -> None:
        with self._lock:
            self._counters["archives_created_total"] += 1
            self._counters["archive_bytes_total"] += max(0, size_bytes)
            if size_bytes > self._max_archive_bytes:
                self._max_archive_bytes = size_bytes

    def snapshot(
        self,
        *,
        queue_depth: int,
        active_workers: int,
        storage_used_bytes: int,
        storage_quota_bytes: int,
        storage_root: Path | None = None,
    ) -> dict[str, object]:
        disk_free = 0
        if storage_root is not None:
            try:
                disk_free = shutil.disk_usage(storage_root).free
            except OSError:
                disk_free = 0
        with self._lock:
            return {
                "uptime_seconds": round(max(0.0, time.time() - self._started_at), 2),
                "counters": dict(self._counters),
                "gauges": {
                    "queue_depth": queue_depth,
                    "active_workers": active_workers,
                    "storage_used_bytes": storage_used_bytes,
                    "storage_quota_bytes": storage_quota_bytes,
                    "disk_free_bytes": disk_free,
                    "max_archive_bytes": self._max_archive_bytes,
                    "process_rss_bytes": _process_rss_bytes(),
                },
                "latencies": {
                    "api": self._api_latency.summary(),
                    "playlist_extraction": self._extraction_latency.summary(),
                    "queue_wait": self._queue_wait.summary(),
                },
            }


def _process_rss_bytes() -> int:
    try:
        # Works on Linux without external deps
        statm = Path(f"/proc/{os.getpid()}/statm")
        sysconf = getattr(os, "sysconf", None)
        if statm.is_file() and callable(sysconf):
            pages = int(statm.read_text(encoding="utf-8").split()[1])
            return pages * int(sysconf("SC_PAGE_SIZE"))
    except Exception:
        pass
    return 0
