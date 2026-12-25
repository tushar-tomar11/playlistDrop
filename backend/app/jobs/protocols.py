from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum
from typing import Protocol, runtime_checkable


class JobState(StrEnum):
    CREATED = "CREATED"
    QUEUED = "QUEUED"
    PREPARING = "PREPARING"
    PROCESSING = "PROCESSING"
    PACKAGING = "PACKAGING"
    COMPLETED = "COMPLETED"
    PARTIALLY_COMPLETED = "PARTIALLY_COMPLETED"
    FAILED = "FAILED"
    CANCEL_REQUESTED = "CANCEL_REQUESTED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class TrackState(StrEnum):
    PENDING = "PENDING"
    DOWNLOADING = "DOWNLOADING"
    CONVERTING = "CONVERTING"
    VERIFYING = "VERIFYING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    CANCELLED = "CANCELLED"


@runtime_checkable
class JobManager(Protocol):
    def available(self) -> bool: ...

    def create(self, session_id: str, **fields: object) -> dict[str, object]: ...

    def get(self, job_id: str, session_id: str | None = None) -> dict[str, object] | None: ...

    def list_for_session(self, session_id: str) -> list[dict[str, object]]: ...

    def transition(
        self, job_id: str, to_state: JobState, generation: int | None = None
    ) -> dict[str, object] | None: ...

    def update_track(
        self, job_id: str, entry_id: str, **fields: object
    ) -> dict[str, object] | None: ...

    def request_cancel(self, job_id: str, session_id: str) -> dict[str, object] | None: ...

    def heartbeat(self, job_id: str, generation: int) -> None: ...

    def sweep_expired(self) -> list[str]: ...

    def get_snapshot(self, job_id: str, min_seq: int = 0) -> dict[str, object] | None: ...

    def bind_playlist_ref(self, session_id: str, payload: dict[str, object]) -> str: ...

    def resolve_playlist_ref(self, session_id: str, token: str) -> dict[str, object] | None: ...

    def put_idempotency(self, session_id: str, key: str, job_id: str) -> str: ...

    def get_idempotency(self, session_id: str, key: str) -> str | None: ...

    def list_ids(self) -> set[str]: ...

    def drop(self, job_id: str, session_id: str) -> bool: ...

    def set_terminal_retention(self, job_id: str, state: JobState) -> None: ...

    def reset_active_expiry(self, job_id: str) -> None: ...

    def touch_download_lease(self, job_id: str) -> bool: ...

    def begin_download(self, job_id: str) -> bool: ...

    def end_download(self, job_id: str) -> None: ...


@runtime_checkable
class QueueManager(Protocol):
    def submit(self, job_id: str, fn: Callable[[], None]) -> bool: ...

    def cancel(self, job_id: str) -> bool: ...

    def active_count(self) -> int: ...

    def queued_count(self) -> int: ...

    def available(self) -> bool: ...

    def shutdown(self, wait: bool = True, timeout: float | None = 5.0) -> None: ...


class AllowResult(Protocol):
    allowed: bool
    retry_after_s: float


@runtime_checkable
class RateLimiter(Protocol):
    def allow(self, dimension: str, identity: str, cost: float = 1.0) -> AllowResult: ...

    def sweep(self) -> int: ...
