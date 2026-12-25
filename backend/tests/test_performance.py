from __future__ import annotations

import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from app.core.config import Settings
from app.core.metrics import MetricsRegistry
from app.jobs.memory import InMemoryJobManager
from app.jobs.protocols import JobState, TrackState
from app.jobs.queue import BoundedQueueManager
from app.jobs.runner import JobRunner
from app.jobs.runtime import build_runtime
from app.services.media_processor import MediaProcessor
from app.services.playlist_extractor import PlaylistExtractor
from app.storage.local import LocalFilesystemStorage
from fastapi.testclient import TestClient
from tests.test_media import _sine_wav

FFMPEG = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")

_SAMPLE_DUMP: dict[str, Any] = {
    "title": "Perf Playlist",
    "uploader": "Perf Channel",
    "entries": [
        {"id": "dQw4w9WgXcQ", "title": "Track One", "duration": 10},
        {"id": "9bZkp7q19f0", "title": "Track Two", "duration": 12},
    ],
}


def test_playlist_cache_avoids_repeated_extraction_and_evicts_lru() -> None:
    settings = Settings(
        _env_file=None,
        playlist_cache_ttl_seconds=60,
        playlist_cache_max_entries=2,
    )
    metrics = MetricsRegistry()
    extractor = PlaylistExtractor(settings, metrics=metrics)
    calls = 0

    def fake_invoke(_norm: Any) -> dict[str, Any]:
        nonlocal calls
        calls += 1
        return dict(_SAMPLE_DUMP)

    extractor._invoke_ytdlp = fake_invoke  # type: ignore[method-assign]

    url1 = "https://www.youtube.com/playlist?list=PLcachetest000001"
    url2 = "https://www.youtube.com/playlist?list=PLcachetest000002"
    url3 = "https://www.youtube.com/playlist?list=PLcachetest000003"

    p1 = extractor.extract(url1)
    p1_again = extractor.extract(url1)
    assert calls == 1
    assert p1.playlist_id == p1_again.playlist_id
    assert extractor.cache_size() == 1

    extractor.extract(url2)
    extractor.extract(url3)
    assert calls == 3
    assert extractor.cache_size() == 2  # bounded LRU evicted url1

    snap = metrics.snapshot(
        queue_depth=0, active_workers=0, storage_used_bytes=0, storage_quota_bytes=1024
    )
    counters = snap["counters"]
    assert isinstance(counters, dict)
    assert counters["playlist_cache_hits"] == 1


def test_playlist_single_flight_deduplicates_concurrent_identical_urls() -> None:
    settings = Settings(_env_file=None, playlist_cache_ttl_seconds=60)
    extractor = PlaylistExtractor(settings)
    calls = 0
    gate = threading.Event()

    def slow_invoke(_norm: Any) -> dict[str, Any]:
        nonlocal calls
        calls += 1
        gate.wait(timeout=2.0)
        return dict(_SAMPLE_DUMP)

    extractor._invoke_ytdlp = slow_invoke  # type: ignore[method-assign]
    url = "https://www.youtube.com/playlist?list=PLsingleflight001"

    with ThreadPoolExecutor(max_workers=5) as pool:
        futs = [pool.submit(extractor.extract, url) for _ in range(5)]
        time.sleep(0.15)
        gate.set()
        results = [f.result(timeout=5.0) for f in futs]

    assert calls == 1
    assert all(r.playlist_id == "PLsingleflight001" for r in results)


def test_ffmpeg_convert_passes_thread_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings(_env_file=None, storage_path=str(tmp_path), ffmpeg_threads=3)
    proc = MediaProcessor(settings)
    captured: list[list[str]] = []

    class _FakeCompleted:
        returncode = 0
        stdout = b""
        stderr = b""

    def fake_run(argv: list[str], timeout_s: float) -> _FakeCompleted:
        captured.append(argv)
        return _FakeCompleted()

    monkeypatch.setattr("app.services.media_processor.run_subprocess", fake_run)
    src = tmp_path / "in.wav"
    src.write_bytes(b"fake")
    dst = tmp_path / "out.mp3"
    proc._convert("ffmpeg", src, dst, "mp3", "128")
    assert captured
    argv = captured[0]
    idx = argv.index("-threads")
    assert argv[idx + 1] == "3"


@pytest.mark.parametrize("concurrency", [1, 5, 10, 25])
def test_api_responsiveness_under_concurrent_users(
    client: TestClient, concurrency: int
) -> None:
    def _hit() -> int:
        res = client.get("/health/live")
        return res.status_code

    with ThreadPoolExecutor(max_workers=min(concurrency, 10)) as pool:
        codes = list(pool.map(lambda _: _hit(), range(concurrency)))
    assert all(c == 200 for c in codes)


def test_queue_saturation_and_backpressure(tmp_path: Path) -> None:
    settings = Settings(_env_file=None, storage_path=str(tmp_path), max_concurrent_jobs=1)
    queue = BoundedQueueManager(settings)
    gate = threading.Event()
    accepted = 0
    rejected = 0
    try:
        for i in range(10):
            ok = queue.submit(f"job_{i:08d}", lambda: gate.wait(timeout=3.0))
            if ok:
                accepted += 1
            else:
                rejected += 1
        assert accepted == 4  # capacity = max_concurrent_jobs * 4
        assert rejected == 6
    finally:
        gate.set()
        queue.shutdown(wait=True)


def test_backend_restart_clears_jobs_and_orphan_files(tmp_path: Path) -> None:
    settings = Settings(_env_file=None, storage_path=str(tmp_path / "store"))
    rt1 = build_runtime(settings)
    job = rt1.job_manager.create("sess", format="mp3", quality="128")
    job_id = str(job["job_id"])
    rt1.storage.write_atomic(job_id, "completed/t.mp3", b"audio-bytes")
    assert rt1.storage.job_dir(job_id).exists()
    rt1.queue_manager.shutdown(wait=True)

    # Simulate backend process restart: new runtime has no in-memory jobs and sweeps orphans
    rt2 = build_runtime(settings)
    assert rt2.job_manager.get(job_id) is None
    assert not rt2.storage.job_dir(job_id).exists()
    rt2.queue_manager.shutdown(wait=True)


@pytest.mark.skipif(not FFMPEG, reason="ffmpeg required")
def test_bounded_execution_and_disk_pressure(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        storage_path=str(tmp_path / "store"),
        max_concurrent_jobs=1,
        max_job_output_bytes=128,  # force output quota failure
    )
    jobs = InMemoryJobManager(settings)
    queue = BoundedQueueManager(settings)
    storage = LocalFilesystemStorage(settings)
    storage.writable()
    runner = JobRunner(settings, jobs, queue, storage, MediaProcessor(settings))
    wav = _sine_wav(tmp_path / "tone.wav")
    job = jobs.create("sess", format="mp3", quality="128")
    job_id = str(job["job_id"])
    jobs.update_track(job_id, "t1", title="Tone", position=1, state=TrackState.PENDING.value)
    assert runner.submit(job_id, {"t1": wav})
    deadline = time.time() + 15
    while time.time() < deadline:
        snap = jobs.get(job_id)
        if snap and str(snap["state"]) == JobState.FAILED.value:
            break
        time.sleep(0.1)
    snap = jobs.get(job_id)
    assert snap is not None
    assert snap["state"] == JobState.FAILED.value
    tracks = snap["tracks"]
    assert isinstance(tracks, dict)
    assert tracks["t1"]["error"] == "STORAGE_QUOTA"
    queue.shutdown(wait=True)
