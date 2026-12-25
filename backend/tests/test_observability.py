from __future__ import annotations

import json
import logging

from app.core.logging_config import JsonFormatter
from fastapi.testclient import TestClient


def test_json_formatter_includes_structured_fields_and_redacts_secrets() -> None:
    formatter = JsonFormatter()
    record = logging.LogRecord(
        name="app.jobs.runner",
        level=logging.INFO,
        pathname="runner.py",
        lineno=10,
        msg="track finished",
        args=(),
        exc_info=None,
    )
    record.request_id = "req-123"
    record.job_id = "job-abc"
    record.track_entry_id = "entry-1"
    record.stage = "COMPLETED"
    record.duration_ms = 42.5
    record.retry_count = 1
    out = json.loads(formatter.format(record))
    assert out["request_id"] == "req-123"
    assert out["job_id"] == "job-abc"
    assert out["track_entry_id"] == "entry-1"
    assert out["stage"] == "COMPLETED"
    assert out["duration_ms"] == 42.5
    assert out["retry_count"] == 1

    # Query-bearing URLs must be redacted
    url_rec = logging.LogRecord(
        name="app.api",
        level=logging.INFO,
        pathname="api.py",
        lineno=1,
        msg="https://example.com/watch?list=secret&token=abc",
        args=(),
        exc_info=None,
    )
    url_out = json.loads(formatter.format(url_rec))
    assert "token=abc" not in url_out["message"]
    assert url_out["message"] == "[redacted-url]"


def test_health_metrics_endpoint_exposes_counters_without_secrets(client: TestClient) -> None:
    assert client.get("/health/live").status_code == 200
    res = client.get("/health/metrics")
    assert res.status_code == 200
    body = res.json()
    assert "uptime_seconds" in body
    assert "counters" in body
    assert "gauges" in body
    assert "latencies" in body
    assert body["counters"]["api_requests_2xx"] >= 1
    raw = json.dumps(body)
    assert "pd_session" not in raw
    assert "storage-test" not in raw
