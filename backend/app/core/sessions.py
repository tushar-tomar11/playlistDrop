from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time

from app.core.config import Settings


class SessionStore:
    def __init__(self, settings: Settings) -> None:
        self._lock = threading.Lock()
        self._sessions: dict[str, float] = {}
        self._sse: dict[str, int] = {}
        self._max = settings.max_sessions
        self._ttl = 24 * 3600
        self._sse_limit = settings.rate_limit_sse_per_session
        self._dl_secret = secrets.token_bytes(32)

    def create(self) -> str:
        token = secrets.token_urlsafe(32)
        now = time.time()
        with self._lock:
            self._sweep(now)
            if len(self._sessions) >= self._max:
                oldest = min(self._sessions, key=lambda key: self._sessions[key])
                del self._sessions[oldest]
            self._sessions[token] = now + self._ttl
        return token

    def touch(self, token: str) -> bool:
        now = time.time()
        with self._lock:
            expires = self._sessions.get(token)
            if expires is None or expires <= now:
                self._sessions.pop(token, None)
                return False
            self._sessions[token] = now + self._ttl
            return True

    def public_handle(self, token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()[:16]

    def sse_acquire(self, token: str) -> bool:
        with self._lock:
            current = self._sse.get(token, 0)
            if current >= self._sse_limit:
                return False
            self._sse[token] = current + 1
            return True

    def sse_release(self, token: str) -> None:
        with self._lock:
            current = self._sse.get(token, 0)
            if current <= 1:
                self._sse.pop(token, None)
            else:
                self._sse[token] = current - 1

    def create_download_token(
        self,
        job_id: str,
        session_id: str,
        file_id: str | None = None,
        ttl_seconds: int = 600,
    ) -> str:
        exp = int(time.time()) + ttl_seconds
        msg = f"{exp}:{job_id}:{session_id}:{file_id or ''}".encode()
        sig = hmac.new(self._dl_secret, msg, hashlib.sha256).hexdigest()
        return f"{exp}.{sig}"

    def verify_download_token(
        self,
        token: str,
        job_id: str,
        session_id: str,
        file_id: str | None = None,
    ) -> bool:
        parts = token.split(".", 1)
        if len(parts) != 2 or not parts[0].isdigit():
            return False
        exp = int(parts[0])
        if exp < int(time.time()):
            return False
        msg = f"{exp}:{job_id}:{session_id}:{file_id or ''}".encode()
        expected = hmac.new(self._dl_secret, msg, hashlib.sha256).hexdigest()
        return hmac.compare_digest(parts[1], expected)

    def sweep(self) -> None:
        with self._lock:
            self._sweep(time.time())

    def _sweep(self, now: float) -> None:
        for key, expires in list(self._sessions.items()):
            if expires <= now:
                del self._sessions[key]
