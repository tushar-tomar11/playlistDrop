from __future__ import annotations

import threading
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor

from app.core.config import Settings


class BoundedQueueManager:
    """In-process executor. Lost on process exit. Do not use --workers > 1 with this."""

    def __init__(self, settings: Settings) -> None:
        self._lock = threading.RLock()
        self._executor = ThreadPoolExecutor(
            max_workers=settings.max_concurrent_jobs,
            thread_name_prefix="playlistdrop-job",
        )
        self._futures: dict[str, Future[None]] = {}
        self._queued = 0
        self._capacity = settings.max_concurrent_jobs * 4
        self._closed = False

    def available(self) -> bool:
        return not self._closed

    def submit(self, job_id: str, fn: Callable[[], None]) -> bool:
        with self._lock:
            if self._closed:
                return False
            if job_id in self._futures and not self._futures[job_id].done():
                return False
            if len(self._futures) >= self._capacity:
                return False
            self._queued += 1

            def _run() -> None:
                try:
                    fn()
                finally:
                    with self._lock:
                        self._queued = max(0, self._queued - 1)
                        self._futures.pop(job_id, None)

            future = self._executor.submit(_run)
            self._futures[job_id] = future
            return True

    def cancel(self, job_id: str) -> bool:
        with self._lock:
            future = self._futures.get(job_id)
            if future is None:
                return False
            return future.cancel()

    def active_count(self) -> int:
        with self._lock:
            return sum(1 for f in self._futures.values() if f.running())

    def queued_count(self) -> int:
        with self._lock:
            return max(0, self._queued - self.active_count())

    def shutdown(self, wait: bool = True, timeout: float | None = 5.0) -> None:
        with self._lock:
            self._closed = True
        self._executor.shutdown(wait=wait, cancel_futures=True)
        if timeout is not None:
            return
