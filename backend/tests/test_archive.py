from __future__ import annotations

import json
import zipfile
from pathlib import Path

from app.core.config import Settings
from app.jobs.memory import InMemoryJobManager
from app.jobs.protocols import JobState, TrackState
from app.jobs.queue import BoundedQueueManager
from app.jobs.rate_limit import InMemoryRateLimiter
from app.jobs.runtime import Runtime, tick_runtime
from app.services.archive import build_manifest, package_job
from app.storage.local import LocalFilesystemStorage
from app.utils.filenames import archive_display_name


def _settings(tmp: Path, **overrides: object) -> Settings:
    values: dict[str, object] = {"storage_path": str(tmp), **overrides}
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


def test_archive_display_name_sanitizes() -> None:
    name = archive_display_name('Late Night Mix: *', "mp3", "320")
    assert name.endswith(".zip")
    assert ":" not in name
    assert "*" not in name
    assert "MP3 320kbps" in name


def test_package_job_writes_zip64_manifest_without_paths(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    storage = LocalFilesystemStorage(settings)
    storage.writable()
    job_id = "jobid_zip01"
    completed = storage.prepare(job_id) / "completed"
    audio = completed / "good.mp3"
    audio.write_bytes(b"ID3" + b"\x00" * 64)
    job: dict[str, object] = {
        "job_id": job_id,
        "state": JobState.PACKAGING.value,
        "playlist_title": "Late Night Mix",
        "format": "mp3",
        "quality": "192",
        "tracks": {
            "e1": {
                "state": TrackState.COMPLETED.value,
                "title": "One",
                "position": 1,
                "path": str(audio),
                "size_bytes": audio.stat().st_size,
            },
            "e2": {
                "state": TrackState.FAILED.value,
                "title": "Two",
                "position": 2,
                "error": "DOWNLOAD_FAILED",
                "path": "/secret/server/two.mp3",
            },
        },
    }
    archive = package_job(job, storage)
    assert archive.is_file()
    assert not archive.with_name("archive.zip.partial").exists()
    with zipfile.ZipFile(archive) as zf:
        names = zf.namelist()
        assert "manifest.json" in names
        assert any(n.endswith(".mp3") for n in names)
        payload = json.loads(zf.read("manifest.json"))
    dumped = json.dumps(payload)
    assert "/secret/" not in dumped
    assert "path" not in dumped
    assert payload["requested_format"] == "mp3"
    assert payload["requested_quality"] == "192"
    assert payload["playlist_title"] == "Late Night Mix"
    assert len(payload["completed"]) == 1
    assert len(payload["failed"]) == 1
    again = package_job(job, storage)
    assert again.stat().st_mtime == archive.stat().st_mtime


def test_manifest_omits_internal_paths() -> None:
    manifest = build_manifest(
        {
            "playlist_title": "T",
            "format": "m4a",
            "quality": "192",
            "state": "PARTIALLY_COMPLETED",
            "tracks": {
                "a": {
                    "state": "COMPLETED",
                    "title": "A",
                    "position": 1,
                    "path": "C:\\Users\\hidden\\a.m4a",
                    "size_bytes": 12,
                }
            },
        }
    )
    blob = json.dumps(manifest)
    assert "C:\\\\Users" not in blob
    assert "hidden" not in blob


def test_storage_quota_and_preflight(tmp_path: Path) -> None:
    settings = _settings(tmp_path, max_job_storage_bytes=80, max_global_storage_bytes=200)
    storage = LocalFilesystemStorage(settings)
    storage.writable()
    storage.write_atomic("jobid_ok2", "manifest.json", b"a" * 40)
    try:
        storage.write_atomic("jobid_ok2", "other.json", b"b" * 50)
        raised = False
    except ValueError:
        raised = True
    assert raised
    tiny = LocalFilesystemStorage(_settings(tmp_path / "b", max_job_storage_bytes=10))
    tiny.writable()
    assert tiny.preflight(11) is False


def test_sweep_skips_leased_then_deletes_expired(tmp_path: Path) -> None:
    settings = _settings(
        tmp_path,
        file_expiration_seconds=60,
        download_lease_seconds=600,
        download_lease_max_extension_seconds=600,
        max_job_duration_seconds=3600,
    )
    jobs = InMemoryJobManager(settings)
    storage = LocalFilesystemStorage(settings)
    storage.writable()
    created = jobs.create("sess")
    job_id = str(created["job_id"])
    jobs.transition(job_id, JobState.QUEUED)
    jobs.transition(job_id, JobState.PREPARING)
    jobs.transition(job_id, JobState.PROCESSING)
    jobs.transition(job_id, JobState.PACKAGING)
    jobs.transition(job_id, JobState.COMPLETED)
    jobs.set_terminal_retention(job_id, JobState.COMPLETED)
    storage.prepare(job_id)
    (storage.job_dir(job_id) / "keep.txt").write_text("x", encoding="utf-8")
    with jobs._lock:
        jobs._jobs[job_id]["expires_at"] = 0.0
    assert jobs.begin_download(job_id) is True
    runtime = Runtime(
        job_manager=jobs,
        queue_manager=BoundedQueueManager(settings),
        rate_limiter=InMemoryRateLimiter(settings),
        storage=storage,
        extractor=None,  # type: ignore[arg-type]
        processor=None,  # type: ignore[arg-type]
        runner=None,  # type: ignore[arg-type]
    )
    tick_runtime(runtime)
    assert jobs.get(job_id, "sess") is not None
    assert storage.job_dir(job_id).exists()
    jobs.end_download(job_id)
    with jobs._lock:
        jobs._jobs[job_id]["download_lease_until"] = 0.0
        jobs._jobs[job_id]["download_lease_extensions"] = 1
        jobs._jobs[job_id]["expires_at"] = 0.0
    tick_runtime(runtime)
    assert jobs.get(job_id, "sess") is None
    assert not storage.job_dir(job_id).exists()
    runtime.queue_manager.shutdown(wait=False)


def test_lease_extends_once_only() -> None:
    settings = Settings(
        _env_file=None,
        download_lease_seconds=60,
        download_lease_max_extension_seconds=60,
        storage_path="./storage-test",
    )
    jobs = InMemoryJobManager(settings)
    job_id = str(jobs.create("s")["job_id"])
    assert jobs.touch_download_lease(job_id) is True
    with jobs._lock:
        jobs._jobs[job_id]["download_lease_until"] = 0.1
    assert jobs.touch_download_lease(job_id) is True
    with jobs._lock:
        assert jobs._jobs[job_id]["download_lease_extensions"] == 1
        jobs._jobs[job_id]["download_lease_until"] = 0.1
    assert jobs.touch_download_lease(job_id) is False
