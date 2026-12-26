from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, Response, StreamingResponse
from starlette.background import BackgroundTask

from app.api.deps import client_ip, require_session, runtime
from app.core.config import get_settings
from app.core.sessions import SessionStore
from app.jobs.protocols import JobState, TrackState
from app.schemas.jobs import CreateJobRequest
from app.services.archive import archive_filename, package_job
from app.services.media_formats import validate_format_quality
from app.utils.errors import AppError, describe_error
from app.utils.filenames import ascii_fallback_filename, display_filename

router = APIRouter()

_ACTIVE = {
    JobState.CREATED.value,
    JobState.QUEUED.value,
    JobState.PREPARING.value,
    JobState.PROCESSING.value,
    JobState.PACKAGING.value,
    JobState.CANCEL_REQUESTED.value,
}

_CONTENT_TYPES: dict[str, str] = {
    "mp3": "audio/mpeg",
    "m4a": "audio/mp4",
    "aac": "audio/aac",
    "opus": "audio/ogg",
    "ogg": "audio/ogg",
    "webm": "audio/webm",
    "wav": "audio/wav",
    "flac": "audio/flac",
}


def _iso(ts: object) -> str | None:
    if isinstance(ts, (int, float)):
        return datetime.fromtimestamp(float(ts), tz=UTC).isoformat()
    return None


def _public_job(
    job: dict[str, object],
    sessions: SessionStore | None = None,
) -> dict[str, object]:
    tracks = job.get("tracks")
    track_list: list[dict[str, object]] = []
    if isinstance(tracks, dict):
        for entry_id, row in tracks.items():
            if isinstance(row, dict):
                err_code = str(row.get("error")) if row.get("error") else None
                default_msg, default_retry = describe_error(err_code)
                err_msg = (
                    str(row.get("error_message")) if row.get("error_message") else default_msg
                )
                err_retry = (
                    bool(row.get("error_retryable"))
                    if row.get("error_retryable") is not None
                    else default_retry
                )
                track_list.append(
                    {
                        "entry_id": entry_id,
                        "state": row.get("state"),
                        "title": row.get("title"),
                        "error": err_code,
                        "error_code": err_code,
                        "error_message": err_msg,
                        "error_retryable": err_retry if err_code else False,
                        "stream_url": _track_stream_url(job, entry_id, row, sessions),
                    }
                )
    completed = sum(1 for t in track_list if t.get("state") == TrackState.COMPLETED.value)
    failed = sum(1 for t in track_list if t.get("state") == TrackState.FAILED.value)
    total = len(track_list)
    state = str(job.get("state") or "")
    progress: int | None = None
    if state in {JobState.COMPLETED.value, JobState.PARTIALLY_COMPLETED.value}:
        progress = 100
    elif total > 0:
        progress = min(99, round(((completed + failed) / total) * 100))
    return {
        "job_id": job.get("job_id"),
        "status": state,
        "created_at": _iso(job.get("created_at")),
        "updated_at": _iso(job.get("updated_at")),
        "expires_at": _iso(job.get("expires_at")),
        "output_format": job.get("format"),
        "quality": job.get("quality"),
        "seq": job.get("seq"),
        "retry_count": job.get("retry_count", 0),
        "stage": state,
        "progress": progress,
        "eta_seconds": None,
        "completed_tracks": completed,
        "failed_tracks": failed,
        "archive_available": (
            archive_ready := state
            in {JobState.COMPLETED.value, JobState.PARTIALLY_COMPLETED.value}
        ),
        "archive_download_url": _archive_download_url(job, sessions) if archive_ready else None,
        "tracks": track_list,
        "errors": list(
            dict.fromkeys(
                str(t["error_message"])
                for t in track_list
                if t.get("state") == TrackState.FAILED.value and t.get("error_message")
            )
        ),
    }


def _archive_download_url(
    job: dict[str, object],
    sessions: SessionStore | None,
) -> str | None:
    if sessions is None:
        return None
    job_id = job.get("job_id")
    session_id = job.get("session_id")
    if not isinstance(job_id, str) or not isinstance(session_id, str):
        return None
    cfg = get_settings()
    dl_token = sessions.create_download_token(job_id, session_id)
    path = f"{cfg.api_prefix}/jobs/{job_id}/archive?dl_token={dl_token}"
    base = cfg.public_backend_url.strip().rstrip("/")
    return f"{base}{path}" if base else path


def _track_stream_url(
    job: dict[str, object],
    entry_id: str,
    row: dict[str, object],
    sessions: SessionStore | None,
) -> str | None:
    if sessions is None or row.get("state") != TrackState.COMPLETED.value:
        return None
    raw_path = row.get("path")
    if not isinstance(raw_path, str) or not raw_path:
        return None
    file_path = Path(raw_path)
    if not file_path.is_file() or file_path.is_symlink():
        return None
    job_id = job.get("job_id")
    session_id = job.get("session_id")
    if not isinstance(job_id, str) or not isinstance(session_id, str):
        return None
    cfg = get_settings()
    dl_token = sessions.create_download_token(job_id, session_id, file_id=entry_id)
    path = f"{cfg.api_prefix}/jobs/{job_id}/files/{entry_id}?inline=1&dl_token={dl_token}"
    base = cfg.public_backend_url.strip().rstrip("/")
    return f"{base}{path}" if base else path


def _authorized_download_job(
    request: Request,
    job_id: str,
    file_id: str | None = None,
) -> dict[str, object]:
    dl_token = request.query_params.get("dl_token", "").strip()
    if dl_token:
        job = runtime(request).job_manager.get(job_id)
        if job is None:
            raise AppError("NOT_FOUND")
        owner_session = job.get("session_id")
        store = getattr(request.app.state, "sessions", None)
        if (
            not isinstance(owner_session, str)
            or not isinstance(store, SessionStore)
            or not store.verify_download_token(dl_token, job_id, owner_session, file_id)
        ):
            raise AppError("NOT_FOUND")
        return job
    return _owned_job(request, job_id)


def _attachment_headers(filename: str, *, inline: bool = False) -> dict[str, str]:
    ascii_name = ascii_fallback_filename(filename).replace('"', "")
    encoded = quote(filename, safe="")
    disposition = "inline" if inline else "attachment"
    headers = {
        "Content-Disposition": (
            f'{disposition}; filename="{ascii_name}"; filename*=UTF-8\'\'{encoded}'
        ),
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store",
    }
    if inline:
        headers["Accept-Ranges"] = "bytes"
    return headers


def _owned_job(request: Request, job_id: str) -> dict[str, object]:
    session_id = require_session(request)
    job = runtime(request).job_manager.get(job_id, session_id)
    if job is None:
        raise AppError("NOT_FOUND")
    return job


@router.post("/jobs")
def create_job(body: CreateJobRequest, request: Request) -> Response:
    rt = runtime(request)
    cfg = get_settings()
    session_id = require_session(request)
    if not body.authorization_confirmed:
        raise AppError("AUTHORIZATION_REQUIRED")
    ip = client_ip(request)
    if not rt.rate_limiter.allow("job_create", ip).allowed:
        raise AppError("RATE_LIMITED")
    if not rt.rate_limiter.allow("job_create", f"session:{session_id}").allowed:
        raise AppError("RATE_LIMITED")
    if not rt.storage.preflight(32 * 1024 * 1024):
        raise AppError("STORAGE_QUOTA")
    key = request.headers.get("idempotency-key", "").strip()
    if not key or len(key) > 128:
        raise AppError("IDEMPOTENCY_REQUIRED")
    existing = rt.job_manager.get_idempotency(session_id, key)
    if existing:
        job = rt.job_manager.get(existing, session_id)
        if job:
            return Response(
                content=json.dumps(
                    {
                        "job_id": job["job_id"],
                        "status": job["state"],
                        "expires_at": _iso(job["expires_at"]),
                    }
                ),
                media_type="application/json",
                status_code=202,
            )
    snapshot = rt.job_manager.resolve_playlist_ref(session_id, body.playlist_ref)
    if snapshot is None:
        raise AppError("INVALID_PLAYLIST_REF")
    fmt, quality = validate_format_quality(body.output_format, body.quality)
    raw_tracks = snapshot.get("tracks")
    if not isinstance(raw_tracks, list):
        raise AppError("INVALID_PLAYLIST_REF")
    by_id = {
        str(t.get("entry_id")): t
        for t in raw_tracks
        if isinstance(t, dict) and t.get("entry_id")
    }
    selected: dict[str, object] = {}
    total_known_duration = 0
    for entry_id in body.entry_ids:
        track = by_id.get(entry_id)
        if not isinstance(track, dict) or track.get("availability") != "available":
            raise AppError("INVALID_SELECTION")
        dur = track.get("duration_seconds")
        if isinstance(dur, int) and not isinstance(dur, bool):
            if dur > cfg.max_track_duration_seconds:
                raise AppError("TRACK_TOO_LONG")
            total_known_duration += dur
        selected[entry_id] = {
            "state": TrackState.PENDING.value,
            "title": track.get("title"),
            "artist": track.get("artist"),
            "position": track.get("position"),
            "source_video_id": track.get("source_video_id"),
        }
    if total_known_duration > cfg.max_job_duration_seconds:
        raise AppError("PLAYLIST_DURATION_EXCEEDED")
    for job in rt.job_manager.list_for_session(session_id):
        if str(job.get("state")) in _ACTIVE:
            raise AppError("JOB_ALREADY_ACTIVE")
    created = rt.job_manager.create(
        session_id,
        format=fmt,
        quality=quality,
        playlist_title=snapshot.get("title"),
        tracks=selected,
    )
    job_id = str(created["job_id"])
    stored = rt.job_manager.put_idempotency(session_id, key, job_id)
    if stored != job_id:
        dropped = rt.job_manager.get(stored, session_id)
        rt.job_manager.drop(job_id, session_id)
        if dropped:
            job_id = stored
            created = dropped
    if not rt.runner.submit(job_id):
        rt.job_manager.clear_idempotency(session_id, key)
        rt.job_manager.drop(job_id, session_id)
        raise AppError("QUEUE_SATURATED")
    rt.metrics.inc("jobs_created_total")
    return Response(
        content=json.dumps(
            {
                "job_id": created["job_id"],
                "status": created.get("state") or JobState.QUEUED.value,
                "expires_at": _iso(created["expires_at"]),
            }
        ),
        media_type="application/json",
        status_code=202,
    )


@router.get("/jobs/{job_id}")
def get_job(job_id: str, request: Request) -> dict[str, object]:
    job = _owned_job(request, job_id)
    store = getattr(request.app.state, "sessions", None)
    return _public_job(job, store if isinstance(store, SessionStore) else None)


@router.get("/jobs/{job_id}/events")
async def job_events(job_id: str, request: Request) -> StreamingResponse:
    session_id = require_session(request)
    rt = runtime(request)
    if rt.job_manager.get(job_id, session_id) is None:
        raise AppError("NOT_FOUND")
    store = request.app.state.sessions
    if not store.sse_acquire(session_id):
        raise AppError("RATE_LIMITED")

    async def gen() -> Any:
        terminal = {
            JobState.COMPLETED.value,
            JobState.PARTIALLY_COMPLETED.value,
            JobState.FAILED.value,
            JobState.CANCELLED.value,
            JobState.EXPIRED.value,
        }
        try:
            while True:
                if await request.is_disconnected():
                    return
                yield ": ping\n\n"
                job = rt.job_manager.get(job_id, session_id)
                if job is None:
                    yield 'event: terminal\ndata: {"status":"EXPIRED"}\n\n'
                    return
                sessions_arg = store if isinstance(store, SessionStore) else None
                payload = json.dumps(_public_job(job, sessions_arg))
                yield f"event: snapshot\ndata: {payload}\n\n"
                if str(job.get("state")) in terminal:
                    yield f"event: terminal\ndata: {payload}\n\n"
                    return
                await asyncio.sleep(1)
        finally:
            store.sse_release(session_id)

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/jobs/{job_id}/files")
def list_files(job_id: str, request: Request) -> dict[str, object]:
    job = _owned_job(request, job_id)
    files = []
    tracks = job.get("tracks")
    if isinstance(tracks, dict):
        for entry_id, row in tracks.items():
            if isinstance(row, dict) and row.get("state") == TrackState.COMPLETED.value:
                ext = (Path(str(row.get("path") or "x.mp3")).suffix.lstrip(".") or "mp3").lower()
                files.append(
                    {
                        "file_id": entry_id,
                        "entry_id": entry_id,
                        "display_name": display_filename(
                            int(row["position"]) if isinstance(row.get("position"), int) else 1,
                            str(row["title"]) if row.get("title") else None,
                            ext,
                        ),
                        "size_bytes": row.get("size_bytes"),
                        "content_type": _CONTENT_TYPES.get(ext, "application/octet-stream"),
                        "download_path": f"/api/v1/jobs/{job_id}/files/{entry_id}",
                    }
                )
    return {"files": files}


@router.get("/jobs/{job_id}/archive")
def download_archive(job_id: str, request: Request) -> FileResponse:
    job = _authorized_download_job(request, job_id)
    if str(job.get("state")) not in {
        JobState.COMPLETED.value,
        JobState.PARTIALLY_COMPLETED.value,
    }:
        raise AppError("JOB_NOT_ELIGIBLE")
    rt = runtime(request)
    if not rt.storage.archive_ready(job_id):
        try:
            package_job(job, rt.storage)
        except ValueError as exc:
            if "quota" in str(exc):
                raise AppError("STORAGE_QUOTA") from exc
            raise AppError("JOB_NOT_ELIGIBLE") from exc
    archive = rt.storage.archive_path(job_id)
    if not rt.storage.archive_ready(job_id):
        raise AppError("JOB_NOT_ELIGIBLE")
    if not rt.rate_limiter.allow("download", client_ip(request)).allowed:
        raise AppError("RATE_LIMITED")
    if not rt.job_manager.begin_download(job_id):
        raise AppError("JOB_NOT_ELIGIBLE")
    name = archive_filename(job)
    return FileResponse(
        archive,
        media_type="application/zip",
        headers=_attachment_headers(name),
        background=BackgroundTask(rt.job_manager.end_download, job_id),
    )


_STREAMABLE_JOB_STATES = {
    JobState.PROCESSING.value,
    JobState.PACKAGING.value,
    JobState.COMPLETED.value,
    JobState.PARTIALLY_COMPLETED.value,
}


@router.get("/jobs/{job_id}/files/{file_id}")
def download_file(
    job_id: str,
    file_id: str,
    request: Request,
    inline: bool = False,
) -> FileResponse:
    job = _authorized_download_job(request, job_id, file_id=file_id)
    if str(job.get("state")) not in _STREAMABLE_JOB_STATES:
        raise AppError("JOB_NOT_ELIGIBLE")
    tracks = job.get("tracks")
    if not isinstance(tracks, dict) or not isinstance(tracks.get(file_id), dict):
        raise AppError("NOT_FOUND")
    row = tracks[file_id]
    assert isinstance(row, dict)
    if row.get("state") != TrackState.COMPLETED.value:
        raise AppError("NOT_FOUND")
    path = Path(str(row.get("path") or ""))
    if not path.is_file() or path.is_symlink():
        raise AppError("NOT_FOUND")
    rt = runtime(request)
    if not rt.rate_limiter.allow("download", client_ip(request)).allowed:
        raise AppError("RATE_LIMITED")
    if not rt.job_manager.begin_download(job_id):
        raise AppError("JOB_NOT_ELIGIBLE")
    ext = (path.suffix.lstrip(".") or "mp3").lower()
    name = display_filename(
        int(row["position"]) if isinstance(row.get("position"), int) else 1,
        str(row["title"]) if row.get("title") else None,
        ext,
    )
    return FileResponse(
        path,
        media_type=_CONTENT_TYPES.get(ext, "application/octet-stream"),
        headers=_attachment_headers(name, inline=inline),
        background=BackgroundTask(rt.job_manager.end_download, job_id),
    )


@router.post("/jobs/{job_id}/retry")
def retry_job(job_id: str, request: Request) -> Response:
    job = _owned_job(request, job_id)
    if str(job.get("state")) not in {JobState.FAILED.value, JobState.PARTIALLY_COMPLETED.value}:
        raise AppError("JOB_NOT_ELIGIBLE")
    cfg = get_settings()
    current_retries = job.get("retry_count")
    if isinstance(current_retries, int) and current_retries >= cfg.max_job_retries:
        raise AppError("RETRY_LIMIT_EXCEEDED")
    rt = runtime(request)
    rt.storage.invalidate_archive(job_id)
    moved = rt.job_manager.transition(job_id, JobState.QUEUED)
    if moved is None:
        raise AppError("JOB_NOT_ELIGIBLE")
    rt.job_manager.reset_active_expiry(job_id)
    if not rt.runner.submit(job_id):
        rt.job_manager.transition(job_id, JobState.FAILED)
        rt.job_manager.set_terminal_retention(job_id, JobState.FAILED)
        raise AppError("QUEUE_SATURATED")
    rt.job_manager.increment_retry(job_id)
    return Response(
        content=json.dumps({"job_id": job_id, "status": "QUEUED"}),
        media_type="application/json",
        status_code=202,
    )


@router.post("/jobs/{job_id}/cancel")
def cancel_job(job_id: str, request: Request) -> dict[str, str]:
    session_id = require_session(request)
    rt = runtime(request)
    if rt.job_manager.get(job_id, session_id) is None:
        raise AppError("NOT_FOUND")
    result = rt.job_manager.request_cancel(job_id, session_id)
    if result is None:
        raise AppError("JOB_NOT_ELIGIBLE")
    rt.queue_manager.cancel(job_id)
    return {"status": "CANCEL_REQUESTED"}


@router.delete("/jobs/{job_id}", status_code=204)
def delete_job(job_id: str, request: Request) -> Response:
    session_id = require_session(request)
    rt = runtime(request)
    job = rt.job_manager.get(job_id, session_id)
    if job is None:
        raise AppError("NOT_FOUND")
    if rt.job_manager.has_inflight_download(job_id):
        raise AppError("JOB_NOT_ELIGIBLE")
    state = str(job.get("state") or "")
    if state in _ACTIVE:
        rt.job_manager.request_cancel(job_id, session_id)
        rt.queue_manager.cancel(job_id)
    rt.job_manager.drop(job_id, session_id)
    try:
        rt.storage.delete_job(job_id)
    except ValueError:
        pass
    return Response(status_code=204)
