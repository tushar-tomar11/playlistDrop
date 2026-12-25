from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.core.binaries import deno_binary, ffmpeg_binary, ffprobe_binary
from app.core.config import get_settings
from app.jobs.runtime import Runtime

router = APIRouter()


@router.get("/health/live")
def live() -> dict[str, str]:
    return {"status": "live"}


@router.get("/health/ready")
def ready(request: Request) -> JSONResponse:
    settings = get_settings()
    runtime = getattr(request.app.state, "runtime", None)
    job_ok = isinstance(runtime, Runtime) and runtime.job_manager.available()
    storage_ok = isinstance(runtime, Runtime) and runtime.storage.writable()
    checks = {
        "ffmpeg": ffmpeg_binary(settings) is not None,
        "ffprobe": ffprobe_binary(settings) is not None,
        "deno": deno_binary(settings) is not None,
        "storage": storage_ok,
        "job_manager": job_ok,
    }
    payload = {"status": "ready" if all(checks.values()) else "not_ready", "checks": checks}
    return JSONResponse(payload, status_code=200 if all(checks.values()) else 503)


@router.get("/health/metrics")
def metrics(request: Request) -> JSONResponse:
    settings = get_settings()
    runtime = getattr(request.app.state, "runtime", None)
    if not isinstance(runtime, Runtime):
        return JSONResponse({"status": "unavailable"}, status_code=503)
    snap = runtime.metrics.snapshot(
        queue_depth=runtime.queue_manager.queued_count(),
        active_workers=runtime.queue_manager.active_count(),
        storage_used_bytes=runtime.storage.usage_bytes(),
        storage_quota_bytes=settings.max_global_storage_bytes,
        storage_root=Path(settings.storage_path).resolve(),
    )
    return JSONResponse(snap, status_code=200)
