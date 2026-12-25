from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

_ALLOWED_FIELDS = (
    "request_id",
    "job_id",
    "track_entry_id",
    "stage",
    "error_code",
    "duration_ms",
    "retry_count",
    "method",
    "path",
    "status_code",
)

_SENSITIVE_MARKERS = (
    "cookie",
    "authorization",
    "password",
    "secret",
    "token",
    "pd_session",
    "set-cookie",
)


def _sanitize_value(key: str, value: Any) -> Any:
    lower_key = key.lower()
    if any(marker in lower_key for marker in _SENSITIVE_MARKERS):
        return "[redacted]"
    if isinstance(value, str):
        # Never log full query-bearing URLs or raw credentials
        if "://" in value and ("?" in value or "@" in value):
            return "[redacted-url]"
        return value[:500]
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return str(value)[:500]


class JsonFormatter(logging.Formatter):
    """Structured JSON log formatter that omits secrets, cookies, and full URLs."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": _sanitize_value("message", record.getMessage()),
        }
        for field in _ALLOWED_FIELDS:
            val = getattr(record, field, None)
            if val is not None:
                payload[field] = _sanitize_value(field, val)
        if record.exc_info and record.exc_info[0] is not None:
            payload["exception_type"] = record.exc_info[0].__name__
        return json.dumps(payload, ensure_ascii=True, separators=(",", ":"))


def configure_logging(level: str = "info") -> None:
    numeric = getattr(logging, level.upper(), logging.INFO)
    root = logging.getLogger("app")
    root.setLevel(numeric)
    if not any(isinstance(h.formatter, JsonFormatter) for h in root.handlers):
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        root.handlers = [handler]
        root.propagate = False


def log_event(
    log: logging.Logger,
    level: int,
    message: str,
    **fields: Any,
) -> None:
    extra = {k: v for k, v in fields.items() if k in _ALLOWED_FIELDS and v is not None}
    log.log(level, message, extra=extra)
