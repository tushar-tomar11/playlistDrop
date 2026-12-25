from __future__ import annotations

from fastapi import APIRouter, Request, Response

from app.api.deps import ensure_session

router = APIRouter()


@router.get("/session")
def get_session(request: Request, response: Response) -> dict[str, str]:
    token = ensure_session(request, response)
    store = request.app.state.sessions
    return {"session_id_public": store.public_handle(token)}
