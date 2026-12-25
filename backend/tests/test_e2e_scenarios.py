from __future__ import annotations

import io
import json
import shutil
import time
import zipfile
from pathlib import Path
from typing import Any

import pytest
from app.jobs.protocols import JobState, TrackState
from app.jobs.runtime import tick_runtime
from fastapi.testclient import TestClient
from tests.test_media import _sine_wav

FFMPEG = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")
HEADERS = {"X-Requested-With": "XMLHttpRequest"}


def _wait_terminal(client: TestClient, job_id: str, timeout: float = 20.0) -> dict[str, Any]:
    deadline = time.time() + timeout
    while time.time() < deadline:
        res = client.get(f"/api/v1/jobs/{job_id}")
        assert res.status_code == 200
        data: dict[str, Any] = res.json()
        if data["status"] in {
            JobState.COMPLETED.value,
            JobState.PARTIALLY_COMPLETED.value,
            JobState.FAILED.value,
            JobState.CANCELLED.value,
            JobState.EXPIRED.value,
        }:
            return data
        time.sleep(0.1)
    raise AssertionError(f"job {job_id} did not reach terminal state in time")


def _bind_sample_playlist(client: TestClient, tracks: list[dict[str, Any]]) -> str:
    assert client.get("/api/v1/session").status_code == 200
    rt = client.app.state.runtime  # type: ignore[attr-defined]
    cookie = client.cookies.get("pd_session")
    assert cookie is not None
    return str(rt.job_manager.bind_playlist_ref(cookie, {"title": "E2E Mix", "tracks": tracks}))


@pytest.mark.skipif(not FFMPEG, reason="ffmpeg required")
def test_scenario_1_and_2_full_zip_and_individual_download(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wav1 = _sine_wav(tmp_path / "track1.wav")
    wav2 = _sine_wav(tmp_path / "track2.wav")
    rt = client.app.state.runtime  # type: ignore[attr-defined]
    sources = {"vid00000001": wav1, "vid00000002": wav2}
    monkeypatch.setattr(
        rt.processor, "download_audio", lambda vid, _dest: sources[vid]
    )

    ref = _bind_sample_playlist(
        client,
        [
            {
                "entry_id": "e1",
                "availability": "available",
                "title": "Alpha",
                "artist": "Artist A",
                "position": 1,
                "source_video_id": "vid00000001",
                "duration_seconds": 1,
            },
            {
                "entry_id": "e2",
                "availability": "available",
                "title": "Beta",
                "artist": "Artist B",
                "position": 2,
                "source_video_id": "vid00000002",
                "duration_seconds": 1,
            },
        ],
    )
    created = client.post(
        "/api/v1/jobs",
        headers={**HEADERS, "Idempotency-Key": "e2e-s1"},
        json={
            "playlist_ref": ref,
            "entry_ids": ["e1", "e2"],
            "media_type": "audio",
            "output_format": "mp3",
            "quality": "128",
            "include_metadata": True,
            "authorization_confirmed": True,
        },
    )
    assert created.status_code == 202
    job_id = created.json()["job_id"]

    # Scenario 5: simulated browser refresh polling GET /jobs/{id} recovers progress
    snap = _wait_terminal(client, job_id)
    assert snap["status"] == JobState.COMPLETED.value
    assert snap["progress"] == 100
    assert snap["archive_available"] is True

    # Scenario 1: download ZIP and verify manifest & entries
    z_res = client.get(f"/api/v1/jobs/{job_id}/archive")
    assert z_res.status_code == 200
    assert z_res.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(z_res.content)) as zf:
        names = zf.namelist()
        assert "manifest.json" in names
        manifest = json.loads(zf.read("manifest.json"))
        assert len(manifest["completed"]) == 2
        assert len(manifest["failed"]) == 0

    # Scenario 2: list and download individual track file
    files_res = client.get(f"/api/v1/jobs/{job_id}/files")
    assert files_res.status_code == 200
    files = files_res.json()["files"]
    assert len(files) == 2
    assert files[0]["content_type"] == "audio/mpeg"
    one = client.get(files[0]["download_path"])
    assert one.status_code == 200
    assert len(one.content) > 100


@pytest.mark.skipif(not FFMPEG, reason="ffmpeg required")
def test_scenario_3_and_4_partial_success_and_retry(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wav_ok = _sine_wav(tmp_path / "ok.wav")
    wav_retry = _sine_wav(tmp_path / "retry.wav")
    rt = client.app.state.runtime  # type: ignore[attr-defined]
    attempts = {"vid_flaky": 0}

    def flaky_download(vid: str, _dest: Path) -> Path:
        if vid == "vid_good":
            return wav_ok
        attempts["vid_flaky"] += 1
        if attempts["vid_flaky"] == 1:
            raise RuntimeError("transient network error")
        return wav_retry

    monkeypatch.setattr(rt.processor, "download_audio", flaky_download)
    ref = _bind_sample_playlist(
        client,
        [
            {
                "entry_id": "g1",
                "availability": "available",
                "title": "Good Track",
                "artist": "A",
                "position": 1,
                "source_video_id": "vid_good",
                "duration_seconds": 1,
            },
            {
                "entry_id": "f1",
                "availability": "available",
                "title": "Flaky Track",
                "artist": "B",
                "position": 2,
                "source_video_id": "vid_flaky",
                "duration_seconds": 1,
            },
        ],
    )
    created = client.post(
        "/api/v1/jobs",
        headers={**HEADERS, "Idempotency-Key": "e2e-s3"},
        json={
            "playlist_ref": ref,
            "entry_ids": ["g1", "f1"],
            "media_type": "audio",
            "output_format": "mp3",
            "quality": "128",
            "include_metadata": True,
            "authorization_confirmed": True,
        },
    )
    assert created.status_code == 202
    job_id = created.json()["job_id"]

    # Scenario 3: partial success
    partial = _wait_terminal(client, job_id)
    assert partial["status"] == JobState.PARTIALLY_COMPLETED.value
    assert partial["completed_tracks"] == 1
    assert partial["failed_tracks"] == 1

    # Scenario 4: retry failed track -> regenerates archive with both tracks
    retried = client.post(f"/api/v1/jobs/{job_id}/retry", headers=HEADERS)
    assert retried.status_code == 202
    done = _wait_terminal(client, job_id)
    assert done["status"] == JobState.COMPLETED.value
    assert done["completed_tracks"] == 2
    assert done["failed_tracks"] == 0


def test_scenario_6_7_8_9_10_cancel_expire_idor_saturation_crash(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    rt = client.app.state.runtime  # type: ignore[attr-defined]
    ref = _bind_sample_playlist(
        client,
        [
            {
                "entry_id": "c1",
                "availability": "available",
                "title": "Crashable",
                "artist": "A",
                "position": 1,
                "source_video_id": "vid_crash",
                "duration_seconds": 1,
            }
        ],
    )

    # Scenario 10: worker crashes during processing -> job terminates cleanly as FAILED
    def boom(_vid: str, _dest: Path) -> Path:
        raise RuntimeError("simulated worker crash")

    monkeypatch.setattr(rt.processor, "download_audio", boom)
    created = client.post(
        "/api/v1/jobs",
        headers={**HEADERS, "Idempotency-Key": "e2e-s10"},
        json={
            "playlist_ref": ref,
            "entry_ids": ["c1"],
            "media_type": "audio",
            "output_format": "mp3",
            "quality": "128",
            "include_metadata": True,
            "authorization_confirmed": True,
        },
    )
    assert created.status_code == 202
    job_id = created.json()["job_id"]
    failed = _wait_terminal(client, job_id)
    assert failed["status"] == JobState.FAILED.value

    # Scenario 8: another session attempting access gets 404 (anti-enumeration)
    other_token = client.app.state.sessions.create()  # type: ignore[attr-defined]
    orig_cookie = client.cookies.get("pd_session")
    assert orig_cookie is not None
    client.cookies.clear()
    client.cookies.set("pd_session", other_token)
    assert client.get(f"/api/v1/jobs/{job_id}").status_code == 404
    client.cookies.clear()
    client.cookies.set("pd_session", orig_cookie)

    # Scenario 7: job expires -> access denied (404) and files deleted
    with rt.job_manager._lock:
        rt.job_manager._jobs[job_id]["expires_at"] = time.time() - 5
    tick_runtime(rt)
    assert client.get(f"/api/v1/jobs/{job_id}").status_code == 404
    assert not rt.storage.job_dir(job_id).exists()

    # Scenario 6: cancel active job -> transitions and cleans up
    cookie = orig_cookie
    cjob = rt.job_manager.create(
        cookie,
        format="mp3",
        quality="128",
        tracks={"t1": {"state": TrackState.PENDING.value, "position": 1}},
    )
    cjob_id = str(cjob["job_id"])
    rt.job_manager.transition(cjob_id, JobState.QUEUED)
    cancel_res = client.post(f"/api/v1/jobs/{cjob_id}/cancel", headers=HEADERS)
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "CANCEL_REQUESTED"
    rt.job_manager.drop(cjob_id, cookie)

    # Scenario 9: queue saturation returns 503 gracefully
    monkeypatch.setattr(rt.runner, "submit", lambda _jid: False)
    sat = client.post(
        "/api/v1/jobs",
        headers={**HEADERS, "Idempotency-Key": "e2e-s9"},
        json={
            "playlist_ref": ref,
            "entry_ids": ["c1"],
            "media_type": "audio",
            "output_format": "mp3",
            "quality": "128",
            "include_metadata": True,
            "authorization_confirmed": True,
        },
    )
    assert sat.status_code == 503
    assert sat.json()["error"]["code"] == "QUEUE_SATURATED"
