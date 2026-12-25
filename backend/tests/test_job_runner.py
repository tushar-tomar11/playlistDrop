from __future__ import annotations

import json
import shutil
import time
import zipfile
from pathlib import Path

import pytest
from app.core.config import Settings
from app.jobs.memory import InMemoryJobManager
from app.jobs.protocols import JobState, TrackState
from app.jobs.queue import BoundedQueueManager
from app.jobs.runner import JobRunner
from app.services.media_processor import MediaProcessor
from app.storage.local import LocalFilesystemStorage
from tests.test_media import _sine_wav

FFMPEG = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")


def _runner(tmp: Path) -> tuple[JobRunner, InMemoryJobManager]:
    settings = Settings(_env_file=None, storage_path=str(tmp / "store"), max_concurrent_jobs=1)
    jobs = InMemoryJobManager(settings)
    queue = BoundedQueueManager(settings)
    storage = LocalFilesystemStorage(settings)
    storage.writable()
    runner = JobRunner(settings, jobs, queue, storage, MediaProcessor(settings))
    return runner, jobs


@pytest.mark.skipif(not FFMPEG, reason="ffmpeg required")
def test_job_processes_local_tracks_and_isolates_failure(tmp_path: Path) -> None:
    runner, jobs = _runner(tmp_path)
    wav = _sine_wav(tmp_path / "ok.wav")
    job = jobs.create("sess", format="mp3", quality="128")
    job_id = str(job["job_id"])
    jobs.update_track(job_id, "good", title="Good", position=1, state=TrackState.PENDING.value)
    jobs.update_track(job_id, "bad", title="Bad", position=2, state=TrackState.PENDING.value)
    assert runner.submit(job_id, {"good": wav})
    deadline = time.time() + 20
    state = None
    while time.time() < deadline:
        snap = jobs.get(job_id)
        assert snap is not None
        state = str(snap["state"])
        if state in {
            JobState.PARTIALLY_COMPLETED.value,
            JobState.COMPLETED.value,
            JobState.FAILED.value,
        }:
            break
        time.sleep(0.1)
    assert state == JobState.PARTIALLY_COMPLETED.value
    snap = jobs.get(job_id)
    assert snap is not None
    tracks = snap["tracks"]
    assert isinstance(tracks, dict)
    assert tracks["good"]["state"] == TrackState.COMPLETED.value
    assert tracks["bad"]["state"] == TrackState.FAILED.value
    archive = runner._storage.archive_path(job_id)
    assert archive.is_file()
    with zipfile.ZipFile(archive) as zf:
        payload = json.loads(zf.read("manifest.json"))
    assert payload["failed"]
    assert payload["completed"]
    assert "path" not in json.dumps(payload)
    runner._queue.shutdown(wait=True)


@pytest.mark.skipif(not FFMPEG, reason="ffmpeg required")
def test_cancel_requested_before_submit(tmp_path: Path) -> None:
    runner, jobs = _runner(tmp_path)
    job = jobs.create("sess", format="mp3", quality="128")
    job_id = str(job["job_id"])
    jobs.update_track(job_id, "t1", state=TrackState.PENDING.value)
    jobs.request_cancel(job_id, "sess")
    assert runner.submit(job_id) is False
    runner._queue.shutdown(wait=True)
