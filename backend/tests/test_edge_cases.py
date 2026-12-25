from __future__ import annotations

import shutil
import time
import wave
from pathlib import Path
from typing import Any

import pytest
from app.core.config import Settings
from app.jobs.protocols import JobState, TrackState
from app.services.media_processor import MediaProcessor
from app.services.playlist_extractor import PlaylistExtractor
from app.services.url_validation import normalize_playlist_url
from app.utils.errors import AppError
from app.utils.filenames import display_filename
from fastapi.testclient import TestClient

FFMPEG = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")
HEADERS = {"X-Requested-With": "XMLHttpRequest"}


def test_playlist_edge_cases_parsing() -> None:
    settings = Settings(_env_file=None, max_playlist_size=5)
    ext = PlaylistExtractor(settings)
    norm = normalize_playlist_url("https://www.youtube.com/playlist?list=PLedgecase00001")

    # Empty playlist
    with pytest.raises(AppError) as exc_empty:
        ext.parse_dump({"title": "Empty", "entries": []}, norm)
    assert exc_empty.value.code == "PLAYLIST_EMPTY"

    # Single-track playlist with missing metadata & unknown duration
    single = ext.parse_dump(
        {"title": None, "entries": [{"id": "abc12345678", "title": None, "duration": None}]},
        norm,
    )
    assert single.total_available == 1
    assert single.unknown_duration_count == 1
    assert "UNKNOWN_DURATIONS" in single.warnings

    # Duplicate video IDs get distinct positional entry_ids
    dups = ext.parse_dump(
        {
            "title": "Dups",
            "availability": "unlisted",
            "entries": [
                {"id": "dupVideo001", "title": "Same Song", "duration": 60},
                {"id": "dupVideo001", "title": "Same Song", "duration": 60},
                {"id": "privVid0001", "title": "[Private video]", "availability": "private"},
            ],
        },
        norm,
    )
    assert dups.playlist_type == "unlisted_public"
    assert len({t.entry_id for t in dups.tracks}) == 3
    assert dups.total_available == 2
    assert dups.total_unavailable == 1
    assert "UNAVAILABLE_TRACKS" in dups.warnings

    # Exceeding playlist size
    with pytest.raises(AppError) as exc_big:
        ext.parse_dump({"playlist_count": 51, "entries": [{"id": "a"}]}, norm)
    assert exc_big.value.code == "PLAYLIST_TOO_LARGE"


def test_unicode_and_duplicate_filename_sanitization() -> None:
    name1 = display_filename(1, "Café — 日本語 / Song: *?<>|", "mp3")
    assert name1.startswith("001 - ")
    assert name1.endswith(".mp3")
    for bad in ("/", "\\", ":", "*", "?", "<", ">", "|"):
        assert bad not in name1
    assert display_filename(1, "CON", "mp3") == "001 - track.mp3"
    assert display_filename(2, "   ", "mp3") == "002 - track.mp3"


@pytest.mark.skipif(not FFMPEG, reason="ffmpeg required")
def test_media_edge_cases_zero_byte_corrupt_and_too_long(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None, storage_path=str(tmp_path), max_track_duration_seconds=1
    )
    proc = MediaProcessor(settings)

    # Zero-byte file
    zero = tmp_path / "zero.wav"
    zero.write_bytes(b"")
    with pytest.raises(AppError) as exc_zero:
        proc.process_local_audio(
            zero,
            entry_id="e0",
            output_dir=tmp_path / "out",
            fmt="mp3",
            quality="128",
            title="Zero",
            artist=None,
            album=None,
            track_number=1,
        )
    assert exc_zero.value.code == "VERIFICATION_FAILED"

    # Corrupt file
    corrupt = tmp_path / "corrupt.wav"
    corrupt.write_bytes(b"not-valid-audio-data-at-all")
    with pytest.raises(AppError) as exc_corrupt:
        proc.process_local_audio(
            corrupt,
            entry_id="e1",
            output_dir=tmp_path / "out",
            fmt="mp3",
            quality="128",
            title="Corrupt",
            artist=None,
            album=None,
            track_number=2,
        )
    assert exc_corrupt.value.code == "CONVERSION_FAILED"

    # Unexpectedly long duration (2s wav against 1s max_track_duration_seconds)
    long_wav = tmp_path / "long.wav"
    with wave.open(str(long_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(8000)
        wf.writeframes(b"\x00\x00" * 20000)
    with pytest.raises(AppError) as exc_long:
        proc.process_local_audio(
            long_wav,
            entry_id="e2",
            output_dir=tmp_path / "out",
            fmt="mp3",
            quality="128",
            title="TooLong",
            artist=None,
            album=None,
            track_number=3,
        )
    assert exc_long.value.code == "TRACK_TOO_LONG"


def test_create_job_rejects_track_and_playlist_duration_limits(client: TestClient) -> None:
    assert client.get("/api/v1/session").status_code == 200
    rt = client.app.state.runtime  # type: ignore[attr-defined]
    cookie = client.cookies.get("pd_session")
    assert cookie is not None

    ref = rt.job_manager.bind_playlist_ref(
        cookie,
        {
            "title": "Long List",
            "tracks": [
                {
                    "entry_id": "t_long",
                    "availability": "available",
                    "title": "Very Long",
                    "artist": "A",
                    "position": 1,
                    "source_video_id": "dQw4w9WgXcQ",
                    "duration_seconds": 9999,
                }
            ],
        },
    )
    res = client.post(
        "/api/v1/jobs",
        headers={**HEADERS, "Idempotency-Key": "dur-test-1"},
        json={
            "playlist_ref": ref,
            "entry_ids": ["t_long"],
            "media_type": "audio",
            "output_format": "mp3",
            "quality": "128",
            "include_metadata": True,
            "authorization_confirmed": True,
        },
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "TRACK_TOO_LONG"


def test_retry_limit_and_delete_job_endpoint(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert client.get("/api/v1/session").status_code == 200
    rt = client.app.state.runtime  # type: ignore[attr-defined]
    cookie = client.cookies.get("pd_session")
    assert cookie is not None

    job = rt.job_manager.create(
        cookie,
        format="mp3",
        quality="128",
        tracks={"t1": {"state": TrackState.FAILED.value, "title": "Fail", "position": 1}},
    )
    job_id = str(job["job_id"])
    rt.job_manager.transition(job_id, JobState.FAILED)
    rt.storage.write_atomic(job_id, "completed/dummy.mp3", b"123")

    # Exhaust retries
    monkeypatch.setattr(rt.runner, "submit", lambda _jid: True)
    for _ in range(3):
        r = client.post(f"/api/v1/jobs/{job_id}/retry", headers=HEADERS)
        assert r.status_code == 202
        rt.job_manager.transition(job_id, JobState.FAILED)

    r_over = client.post(f"/api/v1/jobs/{job_id}/retry", headers=HEADERS)
    assert r_over.status_code == 409
    assert r_over.json()["error"]["code"] == "RETRY_LIMIT_EXCEEDED"

    # Delete endpoint cleans up job and storage
    r_del = client.delete(f"/api/v1/jobs/{job_id}", headers=HEADERS)
    assert r_del.status_code == 204
    assert not rt.storage.job_dir(job_id).exists()
    assert client.get(f"/api/v1/jobs/{job_id}").status_code == 404


def test_retry_rolls_back_state_on_queue_saturation(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert client.get("/api/v1/session").status_code == 200
    rt = client.app.state.runtime  # type: ignore[attr-defined]
    cookie = client.cookies.get("pd_session")
    assert cookie is not None

    job = rt.job_manager.create(
        cookie,
        format="mp3",
        quality="128",
        tracks={"t1": {"state": TrackState.FAILED.value, "title": "Fail", "position": 1}},
    )
    job_id = str(job["job_id"])
    rt.job_manager.transition(job_id, JobState.FAILED)
    monkeypatch.setattr(rt.runner, "submit", lambda _jid: False)

    res = client.post(f"/api/v1/jobs/{job_id}/retry", headers=HEADERS)
    assert res.status_code == 503
    assert res.json()["error"]["code"] == "QUEUE_SATURATED"
    # Must NOT remain stuck in QUEUED
    snap = rt.job_manager.get(job_id, cookie)
    assert snap is not None
    assert snap["state"] == JobState.FAILED.value


def test_download_protected_while_cleanup_runs(client: TestClient) -> None:
    assert client.get("/api/v1/session").status_code == 200
    rt = client.app.state.runtime  # type: ignore[attr-defined]
    cookie = client.cookies.get("pd_session")
    assert cookie is not None

    job = rt.job_manager.create(
        cookie,
        format="mp3",
        quality="128",
        tracks={"t1": {"state": TrackState.COMPLETED.value, "title": "Ok", "position": 1}},
    )
    job_id = str(job["job_id"])
    rt.job_manager.transition(job_id, JobState.QUEUED)
    rt.job_manager.transition(job_id, JobState.PREPARING)
    rt.job_manager.transition(job_id, JobState.PROCESSING)
    rt.job_manager.transition(job_id, JobState.PACKAGING)
    rt.job_manager.transition(job_id, JobState.COMPLETED)

    # Mark expired in the past, but start an inflight download
    with rt.job_manager._lock:
        rt.job_manager._jobs[job_id]["expires_at"] = time.time() - 10
    assert rt.job_manager.begin_download(job_id) is True
    removed = rt.job_manager.sweep_expired()
    assert job_id not in removed

    # Delete while download inflight is rejected with 409
    r_del = client.delete(f"/api/v1/jobs/{job_id}", headers=HEADERS)
    assert r_del.status_code == 409
    rt.job_manager.end_download(job_id)


def test_missing_binaries_report_503_ready(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.api.health.ffmpeg_binary", lambda _s: None)
    res = client.get("/health/ready")
    assert res.status_code == 503
    body: dict[str, Any] = res.json()
    assert body["status"] == "not_ready"
    assert body["checks"]["ffmpeg"] is False
