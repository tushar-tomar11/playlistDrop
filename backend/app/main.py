from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.deps import UnauthorizedError
from app.api.errors import app_error_handler, error_payload
from app.api.health import router as health_router
from app.api.middleware import (
    BodyLimitMiddleware,
    CsrfMiddleware,
    RequestIdMiddleware,
    SecurityHeadersMiddleware,
)
from app.api.v1.jobs import router as jobs_router
from app.api.v1.playlists import router as playlists_router
from app.api.v1.session import router as session_router
from app.core.config import get_settings
from app.core.logging_config import configure_logging
from app.core.sessions import SessionStore
from app.jobs.runtime import build_runtime, tick_runtime
from app.utils.errors import AppError

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    runtime = build_runtime(settings)
    application.state.runtime = runtime
    application.state.sessions = SessionStore(settings)
    stop = asyncio.Event()

    async def _cleanup_loop() -> None:
        while not stop.is_set():
            try:
                tick_runtime(runtime)
                application.state.sessions.sweep()
            except Exception:
                logger.exception("cleanup tick failed")
            try:
                await asyncio.wait_for(
                    stop.wait(), timeout=float(settings.cleanup_interval_seconds)
                )
            except TimeoutError:
                continue

    task = asyncio.create_task(_cleanup_loop())
    try:
        yield
    finally:
        stop.set()
        task.cancel()
        runtime.queue_manager.shutdown(wait=True, timeout=5.0)


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    application = FastAPI(
        title="PlaylistDrop API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if settings.app_env != "production" else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.app_env != "production" else None,
    )
    application.add_middleware(SecurityHeadersMiddleware)
    application.add_middleware(CsrfMiddleware)
    application.add_middleware(BodyLimitMiddleware)
    application.add_middleware(RequestIdMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-Requested-With", "Idempotency-Key", "X-Request-ID"],
    )
    application.add_exception_handler(AppError, app_error_handler)  # type: ignore[arg-type]
    application.add_exception_handler(UnauthorizedError, _unauthorized)  # type: ignore[arg-type]
    application.add_exception_handler(RequestValidationError, _validation)  # type: ignore[arg-type]
    application.include_router(health_router)
    prefix = settings.api_prefix
    application.include_router(session_router, prefix=prefix)
    application.include_router(playlists_router, prefix=prefix)
    application.include_router(jobs_router, prefix=prefix)
    return application


async def _unauthorized(request: Request, exc: UnauthorizedError) -> JSONResponse:
    return JSONResponse(exc.payload, status_code=401)


async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
    request_id = getattr(request.state, "request_id", "unknown")
    return JSONResponse(error_payload("VALIDATION_FAILED", str(request_id), False), status_code=400)


app = create_app()
