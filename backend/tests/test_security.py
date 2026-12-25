from __future__ import annotations

from fastapi.testclient import TestClient


def test_security_headers_on_health(client: TestClient) -> None:
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.headers.get("x-content-type-options") == "nosniff"
    assert response.headers.get("x-frame-options") == "DENY"
    assert response.headers.get("referrer-policy") == "no-referrer"
    assert "camera=()" in (response.headers.get("permissions-policy") or "")
    assert response.headers.get("content-security-policy") == "default-src 'none'"


def test_does_not_trust_forwarded_ip_for_rate_limit(client: TestClient) -> None:
    headers = {
        "X-Requested-With": "XMLHttpRequest",
        "X-Forwarded-For": "8.8.8.8",
        "X-Real-IP": "1.1.1.1",
    }
    client.get("/api/v1/session")
    for _ in range(12):
        response = client.post(
            "/api/v1/playlists/resolve",
            json={"url": "http://127.0.0.1/playlist?list=PLabcdefghijk1234567890"},
            headers=headers,
        )
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "RATE_LIMITED"
    assert "retry-after" in {k.lower() for k in response.headers}


def test_unknown_job_is_404_not_403(client: TestClient) -> None:
    client.get("/api/v1/session")
    response = client.get("/api/v1/jobs/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
