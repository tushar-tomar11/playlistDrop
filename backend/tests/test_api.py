from __future__ import annotations

from unittest.mock import patch

import pytest
from app.schemas.playlist import PlaylistPreview, TrackPreview
from fastapi.testclient import TestClient

CSRF = {"X-Requested-With": "XMLHttpRequest"}


def _preview() -> PlaylistPreview:
    return PlaylistPreview(
        playlist_id="PLabcdefghijk1234567890",
        title="T",
        description=None,
        owner_name=None,
        thumbnail_url=None,
        canonical_url="https://www.youtube.com/playlist?list=PLabcdefghijk1234567890",
        playlist_type="standard",
        total_discovered=1,
        total_available=1,
        total_unavailable=0,
        total_known_duration_seconds=10,
        unknown_duration_count=0,
        truncated=False,
        warnings=[],
        tracks=[
            TrackPreview(
                entry_id="PLabcdefghijk1234567890:1:aaaaaaaaaaa",
                source_video_id="aaaaaaaaaaa",
                position=1,
                title="One",
                artist=None,
                duration_seconds=10,
                thumbnail_url=None,
                availability="available",
                availability_reason=None,
                canonical_url="https://www.youtube.com/watch?v=aaaaaaaaaaa",
            )
        ],
    )


def test_session_sets_httponly_cookie(client: TestClient) -> None:
    response = client.get("/api/v1/session")
    assert response.status_code == 200
    assert "session_id_public" in response.json()
    assert "pd_session" in response.cookies
    cookie = response.headers.get("set-cookie", "")
    assert "httponly" in cookie.lower()
    assert "samesite=lax" in cookie.lower()


def test_mutating_without_csrf_is_forbidden(client: TestClient) -> None:
    client.get("/api/v1/session")
    response = client.post("/api/v1/playlists/resolve", json={"url": "https://www.youtube.com/playlist?list=PLabcdefghijk1234567890"})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "CSRF_FAILED"


def test_resolve_uses_extractor_and_binds_ref(client: TestClient) -> None:
    client.get("/api/v1/session")
    with patch.object(client.app.state.runtime.extractor, "extract", return_value=_preview()):
        response = client.post(
            "/api/v1/playlists/resolve",
            json={"url": "https://www.youtube.com/playlist?list=PLabcdefghijk1234567890"},
            headers=CSRF,
        )
    assert response.status_code == 200
    body = response.json()
    assert "playlist_ref" in body
    assert body["canonical_url"].startswith("https://www.youtube.com/playlist")
    assert "error" not in body


def test_job_rejects_raw_url_and_requires_authz(client: TestClient) -> None:
    client.get("/api/v1/session")
    response = client.post(
        "/api/v1/jobs",
        json={
            "playlist_ref": "x" * 16,
            "entry_ids": ["e1"],
            "output_format": "mp3",
            "quality": "192",
            "authorization_confirmed": True,
            "url": "https://www.youtube.com/playlist?list=PLabcdefghijk1234567890",
        },
        headers={**CSRF, "Idempotency-Key": "k1"},
    )
    assert response.status_code == 400
    response = client.post(
        "/api/v1/jobs",
        json={
            "playlist_ref": "x" * 16,
            "entry_ids": ["e1"],
            "output_format": "mp3",
            "quality": "192",
            "authorization_confirmed": False,
        },
        headers={**CSRF, "Idempotency-Key": "k2"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "AUTHORIZATION_REQUIRED"


def test_job_idor_is_404(client: TestClient) -> None:
    client.get("/api/v1/session")
    with patch.object(client.app.state.runtime.extractor, "extract", return_value=_preview()):
        resolved = client.post(
            "/api/v1/playlists/resolve",
            json={"url": "https://www.youtube.com/playlist?list=PLabcdefghijk1234567890"},
            headers=CSRF,
        )
    ref = resolved.json()["playlist_ref"]
    entry = resolved.json()["tracks"][0]["entry_id"]
    with patch.object(client.app.state.runtime.runner, "submit", return_value=True):
        created = client.post(
            "/api/v1/jobs",
            json={
                "playlist_ref": ref,
                "entry_ids": [entry],
                "output_format": "mp3",
                "quality": "128",
                "authorization_confirmed": True,
            },
            headers={**CSRF, "Idempotency-Key": "same-a"},
        )
    assert created.status_code == 202
    job_id = created.json()["job_id"]
    other = TestClient(client.app)
    other.get("/api/v1/session")
    stolen = other.get(f"/api/v1/jobs/{job_id}")
    assert stolen.status_code == 404
    assert stolen.json()["error"]["code"] == "NOT_FOUND"
    owner = client.get(f"/api/v1/jobs/{job_id}")
    assert owner.status_code == 200
    assert owner.json()["job_id"] == job_id


def test_invalid_url_structured_error(client: TestClient) -> None:
    client.get("/api/v1/session")
    response = client.post(
        "/api/v1/playlists/resolve",
        json={"url": "http://127.0.0.1/playlist?list=PLabcdefghijk1234567890"},
        headers=CSRF,
    )
    assert response.status_code == 400
    err = response.json()["error"]
    assert err["code"] in {"INVALID_URL", "UNSUPPORTED_SOURCE"}
    assert "yt-dlp" not in err["message"].lower()
    assert "request_id" in err


def test_openapi_available(client: TestClient) -> None:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert "/api/v1/jobs" in response.text


def test_signed_download_token_allows_cookieless_archive_and_blocks_invalid(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from urllib.parse import parse_qs, urlparse

    from app.core.config import get_settings
    from app.core.logging_config import _sanitize_value
    from app.jobs.protocols import JobState, TrackState

    monkeypatch.setenv("PUBLIC_BACKEND_URL", "https://backend.example.com")
    get_settings.cache_clear()
    try:
        client.get("/api/v1/session")
        with patch.object(client.app.state.runtime.extractor, "extract", return_value=_preview()):
            resolved = client.post(
                "/api/v1/playlists/resolve",
                json={"url": "https://www.youtube.com/playlist?list=PLabcdefghijk1234567890"},
                headers=CSRF,
            )
        ref = resolved.json()["playlist_ref"]
        entry = resolved.json()["tracks"][0]["entry_id"]
        with patch.object(client.app.state.runtime.runner, "submit", return_value=True):
            created = client.post(
                "/api/v1/jobs",
                json={
                    "playlist_ref": ref,
                    "entry_ids": [entry],
                    "output_format": "mp3",
                    "quality": "128",
                    "authorization_confirmed": True,
                },
                headers={**CSRF, "Idempotency-Key": "signed-dl-1"},
            )
        assert created.status_code == 202
        job_id = created.json()["job_id"]
        rt = client.app.state.runtime
        out_dir = rt.storage.job_dir(job_id) / "output"
        out_dir.mkdir(parents=True, exist_ok=True)
        track_file = out_dir / "01 - Track One.mp3"
        track_file.write_bytes(b"ID3fake-mp3-data")

        rt.job_manager.transition(job_id, JobState.QUEUED)
        rt.job_manager.transition(job_id, JobState.PREPARING)
        rt.job_manager.transition(job_id, JobState.PROCESSING)
        rt.job_manager.update_track(
            job_id,
            entry,
            state=TrackState.COMPLETED.value,
            path=str(track_file),
            size_bytes=len(b"ID3fake-mp3-data"),
        )
        rt.job_manager.transition(job_id, JobState.PACKAGING)
        rt.job_manager.transition(job_id, JobState.COMPLETED)

        snap = client.get(f"/api/v1/jobs/{job_id}")
        assert snap.status_code == 200
        dl_url = snap.json()["archive_download_url"]
        assert isinstance(dl_url, str)
        assert dl_url.startswith(f"https://backend.example.com/api/v1/jobs/{job_id}/archive?dl_token=")
        assert _sanitize_value("message", dl_url) == "[redacted-url]"

        parsed = urlparse(dl_url)
        token = parse_qs(parsed.query)["dl_token"][0]

        # Fresh cookieless client (e.g. Safari direct download) succeeds with valid dl_token
        anon = TestClient(client.app)
        ok_resp = anon.get(f"/api/v1/jobs/{job_id}/archive?dl_token={token}")
        assert ok_resp.status_code == 200
        assert ok_resp.headers["content-type"] == "application/zip"

        # Tampered token -> 404 (anti-enumeration)
        bad_char = "1" if token[-1] == "0" else "0"
        bad_resp = anon.get(f"/api/v1/jobs/{job_id}/archive?dl_token={token[:-1]}{bad_char}")
        assert bad_resp.status_code == 404

        # Wrong job_id -> 404
        wrong_job = anon.get(f"/api/v1/jobs/nonexistent_job/archive?dl_token={token}")
        assert wrong_job.status_code == 404

        # Expired token -> 404
        job_rec = rt.job_manager.get(job_id)
        assert job_rec is not None
        expired = client.app.state.sessions.create_download_token(
            job_id, str(job_rec["session_id"]), ttl_seconds=-10
        )
        exp_resp = anon.get(f"/api/v1/jobs/{job_id}/archive?dl_token={expired}")
        assert exp_resp.status_code == 404
    finally:
        monkeypatch.delenv("PUBLIC_BACKEND_URL", raising=False)
        get_settings.cache_clear()


def test_mid_job_inline_track_streaming_with_signed_token(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from urllib.parse import parse_qs, urlparse

    from app.core.config import get_settings
    from app.jobs.protocols import JobState, TrackState

    monkeypatch.setenv("PUBLIC_BACKEND_URL", "https://backend.example.com")
    get_settings.cache_clear()
    try:
        client.get("/api/v1/session")
        base_preview = _preview()
        track2 = base_preview.tracks[0].model_copy(
            update={
                "entry_id": "entry-2",
                "source_video_id": "vid22222222",
                "position": 2,
                "title": "Track Two",
            }
        )
        preview = base_preview.model_copy(
            update={
                "tracks": [*base_preview.tracks, track2],
                "total_discovered": 2,
                "total_available": 2,
            }
        )
        with patch.object(client.app.state.runtime.extractor, "extract", return_value=preview):
            resolved = client.post(
                "/api/v1/playlists/resolve",
                json={"url": "https://www.youtube.com/playlist?list=PLabcdefghijk1234567890"},
                headers=CSRF,
            )
        ref = resolved.json()["playlist_ref"]
        e1 = resolved.json()["tracks"][0]["entry_id"]
        e2 = resolved.json()["tracks"][1]["entry_id"]
        with patch.object(client.app.state.runtime.runner, "submit", return_value=True):
            created = client.post(
                "/api/v1/jobs",
                json={
                    "playlist_ref": ref,
                    "entry_ids": [e1, e2],
                    "output_format": "mp3",
                    "quality": "128",
                    "authorization_confirmed": True,
                },
                headers={**CSRF, "Idempotency-Key": "mid-job-stream-1"},
            )
        assert created.status_code == 202
        job_id = created.json()["job_id"]
        rt = client.app.state.runtime
        out_dir = rt.storage.job_dir(job_id) / "output"
        out_dir.mkdir(parents=True, exist_ok=True)
        track_file = out_dir / "01 - Track One.mp3"
        track_file.write_bytes(b"ID3mid-job-mp3-stream")

        # Job is STILL PROCESSING (track 1 done, track 2 still downloading)
        rt.job_manager.transition(job_id, JobState.QUEUED)
        rt.job_manager.transition(job_id, JobState.PREPARING)
        rt.job_manager.transition(job_id, JobState.PROCESSING)
        rt.job_manager.update_track(
            job_id,
            e1,
            state=TrackState.COMPLETED.value,
            path=str(track_file),
            size_bytes=len(b"ID3mid-job-mp3-stream"),
        )
        rt.job_manager.update_track(job_id, e2, state=TrackState.DOWNLOADING.value)

        snap = client.get(f"/api/v1/jobs/{job_id}")
        assert snap.status_code == 200
        body = snap.json()
        assert body["status"] == "PROCESSING"
        t1 = next(t for t in body["tracks"] if t["entry_id"] == e1)
        t2 = next(t for t in body["tracks"] if t["entry_id"] == e2)
        assert isinstance(t1["stream_url"], str)
        assert t1["stream_url"].startswith(
            f"https://backend.example.com/api/v1/jobs/{job_id}/files/{e1}?inline=1&dl_token="
        )
        assert t2["stream_url"] is None

        token = parse_qs(urlparse(t1["stream_url"]).query)["dl_token"][0]
        anon = TestClient(client.app)

        # Valid signed token streams inline while job is still PROCESSING
        inline_resp = anon.get(f"/api/v1/jobs/{job_id}/files/{e1}?inline=1&dl_token={token}")
        assert inline_resp.status_code == 200
        assert inline_resp.headers["content-type"] == "audio/mpeg"
        assert inline_resp.headers["content-disposition"].startswith("inline;")
        assert inline_resp.headers.get("accept-ranges") == "bytes"
        assert inline_resp.content == b"ID3mid-job-mp3-stream"

        # Without inline=1, defaults to attachment
        attach_resp = anon.get(f"/api/v1/jobs/{job_id}/files/{e1}?dl_token={token}")
        assert attach_resp.status_code == 200
        assert attach_resp.headers["content-disposition"].startswith("attachment;")

        # Invalid/tampered token -> 404
        bad_char = "1" if token[-1] == "0" else "0"
        bad_resp = anon.get(
            f"/api/v1/jobs/{job_id}/files/{e1}?inline=1&dl_token={token[:-1]}{bad_char}"
        )
        assert bad_resp.status_code == 404

        # Token bound to e1 cannot access e2 -> 404
        wrong_file = anon.get(f"/api/v1/jobs/{job_id}/files/{e2}?inline=1&dl_token={token}")
        assert wrong_file.status_code == 404
    finally:
        monkeypatch.delenv("PUBLIC_BACKEND_URL", raising=False)
        get_settings.cache_clear()
