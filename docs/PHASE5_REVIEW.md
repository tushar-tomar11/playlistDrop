# Independent review — Phase 5 API contract

Compared `MASTER_PROMPT.md` Phase 5 (and overlapping Phase 6 SSE/poll) to `app/api/v1/*` and tests.

## Verdict

Phase 5 **acceptance criteria are met**. Phase 6 backend (SSE snapshot + GET poll, no fake %) is implemented on the same surface. ZIP streaming exists but full ZIP64/manifest/leases remain Phase 7.

## Tests executed

`ruff`, `mypy`, `pytest -q` → **62+ passed** including IDOR 404, CSRF 403, extra URL rejected, OpenAPI, session cookie flags.

## High (fixed)

| ID | Finding | Fix |
| --- | --- | --- |
| H1 | Extra `url` on `POST /jobs` would have been ignored if extra allowed | `extra=forbid`; test asserts 400 |
| H2 | Other session guessing job UUID | `get(..., session_id)` → **404** `NOT_FOUND` (not 403) |
| H3 | Mutating `/api/*` without CSRF header | 403 `CSRF_FAILED` |
| H4 | Unbounded SSE connections per session | Cap via `SessionStore.sse_acquire` (default 2) |
| H5 | Resolve on event loop | `asyncio.to_thread(extractor.extract)` |

## Medium

| ID | Finding |
| --- | --- |
| M1 | Archive ZIP rebuilt on each GET (Phase 7 can persist + lease). |
| M2 | File `path` in job snapshot is internal; public GET job does not include filesystem paths. |
| M3 | Pydantic 422 mapped to 400 `VALIDATION_FAILED`. |

## Acceptance criteria

| Criterion | Status |
| --- | --- |
| Validated contracts | Met |
| Unauthorized job access rejected | Met (404) |
| Consistent errors | Met (`error.code/message/retryable/request_id`) |
| OpenAPI | Met (`/openapi.json`) |
| Integration tests | Met |
