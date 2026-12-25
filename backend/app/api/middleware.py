from __future__ import annotations

import logging
import time
import uuid

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.api.errors import error_payload
from app.core.config import Settings
from app.core.logging_config import log_event
from app.jobs.runtime import Runtime

logger = logging.getLogger(__name__)


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):  # type: ignore[no-untyped-def]
        incoming = request.headers.get("x-request-id", "").strip()
        request_id = incoming if incoming and len(incoming) <= 128 else str(uuid.uuid4())
        request.state.request_id = request_id
        started = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
        response.headers["X-Request-ID"] = request_id
        rt = getattr(request.app.state, "runtime", None)
        if isinstance(rt, Runtime):
            rt.metrics.record_api_request(response.status_code, duration_ms)
        log_event(
            logger,
            logging.INFO,
            "http request",
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=duration_ms,
        )
        return response


class BodyLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, max_bytes: int = 32 * 1024) -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self._max = max_bytes

    async def dispatch(self, request: Request, call_next):  # type: ignore[no-untyped-def]
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > self._max:
            request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
            return JSONResponse(error_payload("BODY_TOO_LARGE", request_id), status_code=413)
        return await call_next(request)


class CsrfMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):  # type: ignore[no-untyped-def]
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.url.path.startswith(
            "/api/"
        ):
            header = request.headers.get("x-requested-with", "")
            if header != "XMLHttpRequest":
                request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
                payload = error_payload("CSRF_FAILED", request_id, False)
                return JSONResponse(payload, status_code=403)
        return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):  # type: ignore[no-untyped-def]
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        response.headers.setdefault("Cache-Control", "no-store")
        if request.url.path.startswith("/api/") or request.url.path.startswith("/health"):
            response.headers.setdefault("Content-Security-Policy", "default-src 'none'")
        return response


def cookie_secure(settings: Settings) -> bool:
    return settings.frontend_url.startswith("https://") or settings.app_env == "production"
