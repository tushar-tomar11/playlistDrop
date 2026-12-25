from __future__ import annotations

from fastapi import Request, Response

from app.api.errors import error_payload
from app.api.middleware import cookie_secure
from app.core.config import Settings, get_settings
from app.core.sessions import SessionStore
from app.jobs.runtime import Runtime
from app.utils.errors import AppError


class UnauthorizedError(Exception):
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload


def runtime(request: Request) -> Runtime:
    value = getattr(request.app.state, "runtime", None)
    if not isinstance(value, Runtime):
        raise AppError("SOURCE_UNAVAILABLE")
    return value


def settings() -> Settings:
    return get_settings()


def client_ip(request: Request) -> str:
    if request.client is None:
        return "unknown"
    return request.client.host


def request_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", "unknown"))


def require_session(request: Request) -> str:
    cfg = get_settings()
    store = _session_store(request)
    token = request.cookies.get(cfg.session_cookie_name)
    if token and store.touch(token):
        return token
    raise UnauthorizedError(error_payload("UNAUTHORIZED", request_id(request), False))


def ensure_session(request: Request, response: Response) -> str:
    cfg = get_settings()
    store = _session_store(request)
    token = request.cookies.get(cfg.session_cookie_name)
    if token and store.touch(token):
        return token
    token = store.create()
    response.set_cookie(
        key=cfg.session_cookie_name,
        value=token,
        httponly=True,
        samesite="lax",
        secure=cookie_secure(cfg),
        path="/",
        max_age=24 * 3600,
    )
    return token


def _session_store(request: Request) -> SessionStore:
    store = getattr(request.app.state, "sessions", None)
    if not isinstance(store, SessionStore):
        raise AppError("SOURCE_UNAVAILABLE")
    return store
