from __future__ import annotations

import threading
import time
from pathlib import Path

from app.core.config import Settings
from app.jobs.memory import InMemoryJobManager
from app.jobs.protocols import JobState
from app.jobs.queue import BoundedQueueManager
from app.jobs.rate_limit import InMemoryRateLimiter
from app.storage.local import LocalFilesystemStorage


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {"storage_path": "./storage-test", **overrides}
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


def test_create_ignores_client_supplied_job_id() -> None:
    manager = InMemoryJobManager(_settings())
    created = manager.create("sess", job_id="attacker-chosen")
    assert created["job_id"] != "attacker-chosen"
    assert created["session_id"] == "sess"


def test_job_state_lost_across_manager_instances() -> None:
    settings = _settings()
    first = InMemoryJobManager(settings)
    created = first.create("sess-a")
    job_id = str(created["job_id"])
    assert first.get(job_id, "sess-a") is not None
    second = InMemoryJobManager(settings)
    assert second.get(job_id, "sess-a") is None


def test_job_idor_session_mismatch() -> None:
    manager = InMemoryJobManager(_settings())
    created = manager.create("owner")
    assert manager.get(str(created["job_id"]), "other") is None


def test_invalid_transition_rejected() -> None:
    manager = InMemoryJobManager(_settings())
    created = manager.create("sess")
    job_id = str(created["job_id"])
    assert manager.transition(job_id, JobState.COMPLETED) is None
    assert manager.transition(job_id, JobState.QUEUED) is not None


def test_playlist_ref_is_session_bound_and_replaced() -> None:
    manager = InMemoryJobManager(_settings(playlist_ref_ttl_seconds=60))
    token_a = manager.bind_playlist_ref("s1", {"url": "https://example.com/a"})
    token_b = manager.bind_playlist_ref("s1", {"url": "https://example.com/b"})
    assert manager.resolve_playlist_ref("s1", token_a) is None
    payload = manager.resolve_playlist_ref("s1", token_b)
    assert payload == {"url": "https://example.com/b"}
    assert manager.resolve_playlist_ref("s2", token_b) is None


def test_idempotency_is_session_scoped() -> None:
    manager = InMemoryJobManager(_settings())
    first = manager.put_idempotency("s1", "key", "job-1")
    again = manager.put_idempotency("s1", "key", "job-2")
    other = manager.put_idempotency("s2", "key", "job-3")
    assert first == again == "job-1"
    assert other == "job-3"


def test_queue_runs_work_and_respects_capacity() -> None:
    started = threading.Event()
    release = threading.Event()
    queue = BoundedQueueManager(_settings(max_concurrent_jobs=1))

    def blocker() -> None:
        started.set()
        release.wait(timeout=5)

    assert queue.submit("j1", blocker)
    assert started.wait(timeout=2)
    accepted = [queue.submit(f"j{i}", lambda: None) for i in range(2, 8)]
    assert False in accepted
    release.set()
    deadline = time.time() + 5
    while queue.active_count() and time.time() < deadline:
        time.sleep(0.05)
    queue.shutdown(wait=True)


def test_rate_limiter_blocks_then_allows() -> None:
    limiter = InMemoryRateLimiter(_settings(rate_limit_resolve_per_minute=1))
    first = limiter.allow("resolve", "127.0.0.1")
    second = limiter.allow("resolve", "127.0.0.1")
    assert first.allowed is True
    assert second.allowed is False
    assert second.retry_after_s > 0


def test_storage_rejects_traversal_and_writes_atomic(tmp_path: Path) -> None:
    root = tmp_path
    storage = LocalFilesystemStorage(_settings(storage_path=str(root)))
    storage.writable()
    try:
        storage.job_dir("../etc")
        raised = False
    except ValueError:
        raised = True
    assert raised
    path = storage.write_atomic("jobid_ok1", "manifest.json", b'{"ok":true}')
    assert path.read_bytes() == b'{"ok":true}'
    assert not path.with_name("manifest.json.partial").exists()
    removed = storage.scan_orphans()
    assert "jobid_ok1" in removed
    assert not (root / "jobs" / "jobid_ok1").exists()
