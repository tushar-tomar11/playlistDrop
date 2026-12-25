from fastapi.testclient import TestClient


def test_live_returns_ok(client: TestClient) -> None:
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "live"}


def test_ready_does_not_leak_paths_or_require_redis(client: TestClient) -> None:
    response = client.get("/health/ready")
    body = response.json()
    assert "status" in body
    assert "checks" in body
    assert set(body["checks"]) == {"ffmpeg", "ffprobe", "deno", "storage", "job_manager"}
    assert "redis" not in body["checks"]
    dumped = response.text.lower()
    assert "c:\\" not in dumped
    assert "/usr/" not in dumped
    assert "password" not in dumped
    assert response.status_code in {200, 503}
    assert body["checks"]["job_manager"] is True
    assert body["checks"]["storage"] is True
