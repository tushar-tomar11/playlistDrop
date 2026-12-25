from __future__ import annotations

import asyncio
from datetime import UTC, datetime

from fastapi import APIRouter, Request, Response

from app.api.deps import client_ip, ensure_session, runtime
from app.schemas.playlist import ResolveRequest
from app.utils.errors import AppError

router = APIRouter()


@router.post("/playlists/resolve")
async def resolve_playlist(
    body: ResolveRequest, request: Request, response: Response
) -> dict[str, object]:
    rt = runtime(request)
    session_id = ensure_session(request, response)
    ip = client_ip(request)
    decision = rt.rate_limiter.allow("resolve", ip)
    if not decision.allowed:
        raise AppError("RATE_LIMITED")
    decision_s = rt.rate_limiter.allow("resolve", f"session:{session_id}")
    if not decision_s.allowed:
        raise AppError("RATE_LIMITED")
    preview = await asyncio.to_thread(rt.extractor.extract, body.url)
    payload = preview.model_dump()
    token = rt.job_manager.bind_playlist_ref(session_id, payload)
    expires = rt.job_manager.playlist_ref_expires_at(token) or 0
    result = dict(payload)
    result["playlist_ref"] = token
    result["playlist_ref_expires_at"] = datetime.fromtimestamp(expires, tz=UTC).isoformat()
    return result
