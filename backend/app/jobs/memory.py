from __future__ import annotations

import secrets
import threading
import time
from copy import deepcopy

from app.core.config import Settings
from app.jobs.protocols import JobState


def _as_int(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError("expected int")
    return value


def _as_float(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError("expected float")
    return float(value)


_ALLOWED: dict[JobState, frozenset[JobState]] = {
    JobState.CREATED: frozenset(
        {JobState.QUEUED, JobState.FAILED, JobState.CANCEL_REQUESTED}
    ),
    JobState.QUEUED: frozenset(
        {JobState.PREPARING, JobState.FAILED, JobState.CANCEL_REQUESTED}
    ),
    JobState.PREPARING: frozenset(
        {JobState.PROCESSING, JobState.FAILED, JobState.CANCEL_REQUESTED}
    ),
    JobState.PROCESSING: frozenset(
        {JobState.PACKAGING, JobState.FAILED, JobState.CANCEL_REQUESTED}
    ),
    JobState.PACKAGING: frozenset(
        {
            JobState.COMPLETED,
            JobState.PARTIALLY_COMPLETED,
            JobState.FAILED,
            JobState.CANCEL_REQUESTED,
        }
    ),
    JobState.CANCEL_REQUESTED: frozenset({JobState.CANCELLED}),
    JobState.COMPLETED: frozenset({JobState.EXPIRED}),
    JobState.PARTIALLY_COMPLETED: frozenset({JobState.QUEUED, JobState.EXPIRED}),
    JobState.FAILED: frozenset({JobState.QUEUED, JobState.EXPIRED}),
    JobState.CANCELLED: frozenset({JobState.EXPIRED}),
    JobState.EXPIRED: frozenset(),
}


class InMemoryJobManager:
    """Thread-safe process-local jobs. State is lost when this object/process dies."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._lock = threading.RLock()
        self._jobs: dict[str, dict[str, object]] = {}
        self._playlist_refs: dict[str, dict[str, object]] = {}
        self._idempotency: dict[str, dict[str, object]] = {}

    def available(self) -> bool:
        return True

    def create(self, session_id: str, **fields: object) -> dict[str, object]:
        now = time.time()
        job_id = secrets.token_urlsafe(16)
        record: dict[str, object] = {
            **fields,
            "job_id": job_id,
            "session_id": session_id,
            "state": JobState.CREATED.value,
            "generation": 1,
            "seq": 0,
            "retry_count": 0,
            "created_at": now,
            "queued_at": now,
            "updated_at": now,
            "expires_at": now + self._settings.max_job_duration_seconds,
            "last_heartbeat": now,
            "download_lease_until": 0.0,
            "download_lease_extensions": 0,
            "download_inflight": 0,
            "tracks": fields.get("tracks") if isinstance(fields.get("tracks"), dict) else {},
        }
        with self._lock:
            if len(self._jobs) >= self._settings.max_concurrent_jobs * 8:
                self.sweep_expired()
            self._jobs[job_id] = record
            return deepcopy(record)

    def get(self, job_id: str, session_id: str | None = None) -> dict[str, object] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return None
            if session_id is not None and job.get("session_id") != session_id:
                return None
            return deepcopy(job)

    def list_for_session(self, session_id: str) -> list[dict[str, object]]:
        with self._lock:
            return [deepcopy(j) for j in self._jobs.values() if j.get("session_id") == session_id]

    def transition(
        self, job_id: str, to_state: JobState, generation: int | None = None
    ) -> dict[str, object] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return None
            if generation is not None and _as_int(job["generation"]) != generation:
                return None
            current = JobState(str(job["state"]))
            if to_state not in _ALLOWED.get(current, frozenset()):
                return None
            now = time.time()
            job["state"] = to_state.value
            job["updated_at"] = now
            if to_state == JobState.QUEUED:
                job["queued_at"] = now
            job["seq"] = _as_int(job["seq"]) + 1
            if to_state in {JobState.CANCELLED, JobState.FAILED, JobState.EXPIRED}:
                job["generation"] = _as_int(job["generation"]) + 1
            return deepcopy(job)

    def increment_retry(self, job_id: str) -> int:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return 0
            count = _as_int(job.get("retry_count") or 0) + 1
            job["retry_count"] = count
            job["updated_at"] = time.time()
            return count

    def update_track(
        self, job_id: str, entry_id: str, **fields: object
    ) -> dict[str, object] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return None
            tracks = job.setdefault("tracks", {})
            if not isinstance(tracks, dict):
                return None
            existing = tracks.get(entry_id)
            row: dict[str, object] = dict(existing) if isinstance(existing, dict) else {}
            row.update(fields)
            tracks[entry_id] = row
            job["updated_at"] = time.time()
            job["seq"] = _as_int(job["seq"]) + 1
            return deepcopy(job)

    def request_cancel(self, job_id: str, session_id: str) -> dict[str, object] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job.get("session_id") != session_id:
                return None
            generation = _as_int(job["generation"])
        return self.transition(job_id, JobState.CANCEL_REQUESTED, generation)

    def heartbeat(self, job_id: str, generation: int) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or _as_int(job["generation"]) != generation:
                return
            job["last_heartbeat"] = time.time()

    def list_ids(self) -> set[str]:
        with self._lock:
            return set(self._jobs)

    def reset_active_expiry(self, job_id: str) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return
            job["expires_at"] = time.time() + self._settings.max_job_duration_seconds
            job["download_lease_until"] = 0.0
            job["download_lease_extensions"] = 0
            job["download_inflight"] = 0

    def set_terminal_retention(self, job_id: str, state: JobState) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return
            now = time.time()
            if state in {JobState.COMPLETED, JobState.PARTIALLY_COMPLETED}:
                ttl = self._settings.file_expiration_seconds
            elif state == JobState.CANCELLED:
                ttl = self._settings.cancelled_job_retention_seconds
            else:
                ttl = self._settings.failed_job_retention_seconds
            job["expires_at"] = now + ttl
            job["updated_at"] = now

    def touch_download_lease(self, job_id: str) -> bool:
        now = time.time()
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return False
            until = _as_float(job.get("download_lease_until") or 0)
            extensions = _as_int(job.get("download_lease_extensions") or 0)
            lease = float(self._settings.download_lease_seconds)
            extra = float(self._settings.download_lease_max_extension_seconds)
            if until == 0.0:
                job["download_lease_until"] = now + lease
                job["download_lease_extensions"] = 0
                return True
            if until > now:
                return True
            if extra > 0 and extensions == 0:
                job["download_lease_until"] = now + extra
                job["download_lease_extensions"] = 1
                return True
            return False

    def begin_download(self, job_id: str) -> bool:
        with self._lock:
            if self._jobs.get(job_id) is None:
                return False
        if not self.touch_download_lease(job_id):
            return False
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return False
            job["download_inflight"] = _as_int(job.get("download_inflight") or 0) + 1
            return True

    def end_download(self, job_id: str) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return
            current = _as_int(job.get("download_inflight") or 0)
            job["download_inflight"] = max(0, current - 1)

    def has_inflight_download(self, job_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return False
            return _as_int(job.get("download_inflight") or 0) > 0

    def _protected_from_expiry(self, job: dict[str, object], now: float) -> bool:
        inflight = job.get("download_inflight") or 0
        if isinstance(inflight, int) and not isinstance(inflight, bool) and inflight > 0:
            return True
        until = job.get("download_lease_until") or 0
        if isinstance(until, (int, float)) and not isinstance(until, bool) and float(until) > now:
            return True
        return False

    def _should_expire(self, job: dict[str, object], now: float) -> bool:
        state = str(job.get("state"))
        created = _as_float(job["created_at"])
        if state in {
            JobState.CREATED.value,
            JobState.QUEUED.value,
            JobState.PREPARING.value,
            JobState.PROCESSING.value,
            JobState.PACKAGING.value,
            JobState.CANCEL_REQUESTED.value,
        }:
            return now - created >= float(self._settings.max_job_duration_seconds)
        return now >= _as_float(job["expires_at"])

    def sweep_expired(self) -> list[str]:
        now = time.time()
        removed: list[str] = []
        with self._lock:
            for job_id, job in list(self._jobs.items()):
                if self._protected_from_expiry(job, now):
                    continue
                if self._should_expire(job, now):
                    job["state"] = JobState.EXPIRED.value
                    del self._jobs[job_id]
                    removed.append(job_id)
            stale_refs = [
                token
                for token, row in self._playlist_refs.items()
                if _as_float(row["expires_at"]) <= now
            ]
            for token in stale_refs:
                del self._playlist_refs[token]
            stale_idem = [
                key
                for key, row in self._idempotency.items()
                if _as_float(row["expires_at"]) <= now
            ]
            for key in stale_idem:
                del self._idempotency[key]
        return removed

    def get_snapshot(self, job_id: str, min_seq: int = 0) -> dict[str, object] | None:
        job = self.get(job_id)
        if job is None:
            return None
        if _as_int(job["seq"]) < min_seq:
            return job
        return job

    def bind_playlist_ref(self, session_id: str, payload: dict[str, object]) -> str:
        token = secrets.token_urlsafe(16)
        now = time.time()
        with self._lock:
            for existing, row in list(self._playlist_refs.items()):
                if row.get("session_id") == session_id:
                    del self._playlist_refs[existing]
            self._playlist_refs[token] = {
                "session_id": session_id,
                "payload": deepcopy(payload),
                "expires_at": now + self._settings.playlist_ref_ttl_seconds,
            }
            return token

    def resolve_playlist_ref(self, session_id: str, token: str) -> dict[str, object] | None:
        with self._lock:
            row = self._playlist_refs.get(token)
            if row is None or row.get("session_id") != session_id:
                return None
            if _as_float(row["expires_at"]) <= time.time():
                del self._playlist_refs[token]
                return None
            payload = row["payload"]
            return deepcopy(payload) if isinstance(payload, dict) else None

    def put_idempotency(self, session_id: str, key: str, job_id: str) -> str:
        map_key = f"{session_id}:{key}"
        ttl = max(self._settings.file_expiration_seconds, self._settings.max_job_duration_seconds)
        with self._lock:
            existing = self._idempotency.get(map_key)
            if existing is not None and _as_float(existing["expires_at"]) > time.time():
                return str(existing["job_id"])
            self._idempotency[map_key] = {
                "job_id": job_id,
                "expires_at": time.time() + ttl,
            }
            return job_id

    def get_idempotency(self, session_id: str, key: str) -> str | None:
        map_key = f"{session_id}:{key}"
        with self._lock:
            row = self._idempotency.get(map_key)
            if row is None or _as_float(row["expires_at"]) <= time.time():
                return None
            return str(row["job_id"])

    def clear_idempotency(self, session_id: str, key: str) -> None:
        map_key = f"{session_id}:{key}"
        with self._lock:
            self._idempotency.pop(map_key, None)

    def drop(self, job_id: str, session_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job.get("session_id") != session_id:
                return False
            del self._jobs[job_id]
            return True

    def playlist_ref_expires_at(self, token: str) -> float | None:
        with self._lock:
            row = self._playlist_refs.get(token)
            if row is None:
                return None
            return _as_float(row["expires_at"])
