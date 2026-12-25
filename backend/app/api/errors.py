from __future__ import annotations

from fastapi import Request
from fastapi.responses import JSONResponse

from app.utils.errors import HTTP_STATUS, USER_MESSAGES, AppError


def error_payload(code: str, request_id: str, retryable: bool | None = None) -> dict[str, object]:
    retry = bool(retryable) if retryable is not None else False
    return {
        "error": {
            "code": code,
            "message": USER_MESSAGES.get(code, USER_MESSAGES["EXTRACTION_FAILED"]),
            "retryable": retry,
            "request_id": request_id,
        }
    }


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    request_id = getattr(request.state, "request_id", "unknown")
    status = HTTP_STATUS.get(exc.code, 400)
    headers: dict[str, str] = {}
    if status == 429:
        headers["Retry-After"] = "60"
    return JSONResponse(
        error_payload(exc.code, request_id, exc.retryable),
        status_code=status,
        headers=headers,
    )
