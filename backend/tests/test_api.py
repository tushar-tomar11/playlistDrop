from __future__ import annotations

from unittest.mock import patch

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
