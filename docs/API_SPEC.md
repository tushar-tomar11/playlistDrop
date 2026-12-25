# API Specification — PlaylistDrop `/api/v1`

This is the Phase 0 contract. Implementation is Phase 5. Field names may be refined only with an ADR if a library constraint appears.

Base prefix: `/api/v1`  
Health (unversioned): `/health/live`, `/health/ready`  
OpenAPI: generated from FastAPI at `/openapi.json` (not public-detailed in production if that leaks internals; `/docs` disabled in production).

## Conventions

- JSON request/response except SSE (`text/event-stream`) and file downloads.
- Strict `Content-Type: application/json` on JSON POST bodies.
- Request body size limit (candidate: 32 KiB; job create is small).
- Header `X-Request-ID` echoed; generated if missing (UUIDv4).
- Auth: anonymous session cookie. Job IDs are not authorization.
- **Restart:** after the API process exits, sessions and jobs are gone. Clients must treat missing jobs as expired/unknown (`404`), never invent progress.
- Idempotency: `Idempotency-Key` header on `POST /api/v1/jobs` (required).
- Errors:

```json
{
  "error": {
    "code": "PLAYLIST_UNAVAILABLE",
    "message": "This playlist is currently unavailable.",
    "retryable": false,
    "request_id": "example-request-id"
  }
}
```

## HTTP status mapping (typical)

| Status | Use |
| --- | --- |
| 200 | Sync success |
| 202 | Job accepted |
| 204 | Successful delete |
| 400 | Validation / invalid URL / bad format-quality |
| 401 | Missing or invalid session cookie on routes that require one |
| 404 | Unknown playlist/job/file **or** job/file not owned by this session (anti-enumeration; do not return 403 for other users’ IDs) |
| 409 | Illegal state transition (retry/cancel/delete) |
| 413 | Body too large |
| 429 | Rate limited (`Retry-After`) |
| 503 | Dependency not ready / queue saturated |

## Session

- Cookie name: `pd_session` (configurable).
- Value: unguessable 32+ byte token.
- Stored in process memory with sliding TTL (candidate 24h, not longer than needed). Lost on backend restart.
- `HttpOnly`; `Secure` when HTTPS; `SameSite=Lax` for same-site proxy; `SameSite=None; Secure` only if Vercel ↔ API cross-site.
- CSRF: MVP split ports are same-site, **not** same-origin. `SameSite=Lax` is not enough. Mutating JSON requires custom header `X-Requested-With`. Cross-site (different registrable domain) requires double-submit CSRF from `GET /api/v1/session`.
- CORS credentials required for `http://127.0.0.1:3000` → `http://127.0.0.1:8000`.
- `GET /api/v1/session` returns `{ "session_id_public": "…" }` (non-secret handle for UI) and sets cookie if absent.

## Endpoints

### `GET /health/live`

Liveness. No dependency checks. `200 { "status": "live" }`

### `GET /health/ready`

Readiness: FFmpeg/FFprobe present, Deno present, storage writable, job manager available. **Not** Redis. No versions, paths, or secrets. `200 { "status": "ready" }` or `503 { "status": "not_ready" }`

### `POST /api/v1/playlists/resolve`

Body:

```json
{ "url": "https://www.youtube.com/playlist?list=PLexample" }
```

Success `200` playlist object:

| Field | Type | Notes |
| --- | --- | --- |
| playlist_id | string | Canonical source playlist id |
| title | string \| null | |
| description | string \| null | |
| owner_name | string \| null | |
| thumbnail_url | string \| null | HTTPS only after allowlist of thumbnail hosts |
| canonical_url | string | Normalized |
| playlist_type | enum | `standard`, `music`, `unlisted_public`, `unknown` |
| total_discovered | int | |
| total_available | int | |
| total_unavailable | int | |
| total_known_duration_seconds | int \| null | |
| unknown_duration_count | int | |
| truncated | bool | Hit max entries |
| warnings | string[] | User-safe codes/messages |
| playlist_ref | string | Opaque, unguessable, session-bound; required to create a job |
| playlist_ref_expires_at | string (ISO-8601) | Short TTL (candidate 15 minutes) |
| tracks | Track[] | Order preserved |

Track:

| Field | Type |
| --- | --- |
| entry_id | string (unique within playlist response) |
| source_video_id | string \| null |
| position | int (1-based original) |
| title | string \| null |
| artist | string \| null |
| duration_seconds | int \| null |
| thumbnail_url | string \| null |
| availability | `available` \| `unavailable` \| `unknown` |
| availability_reason | string \| null (code, not raw extractor text) |
| canonical_url | string \| null |

Resolve error codes: `INVALID_URL`, `UNSUPPORTED_SOURCE`, `UNSUPPORTED_PLAYLIST_TYPE`, `PLAYLIST_NOT_FOUND`, `PLAYLIST_EMPTY`, `PLAYLIST_TOO_LARGE`, `PLAYLIST_UNAVAILABLE`, `SOURCE_RATE_LIMITED`, `SOURCE_UNAVAILABLE`, `EXTRACTION_TIMEOUT`, `EXTRACTION_FAILED`.

### `POST /api/v1/jobs`

Body:

```json
{
  "playlist_ref": "opaque-session-bound-token",
  "entry_ids": ["e1", "e2"],
  "media_type": "audio",
  "output_format": "mp3",
  "quality": "320",
  "include_metadata": true,
  "authorization_confirmed": true
}
```

Rules: `authorization_confirmed` must be true; `playlist_ref` must exist for **this session** and not be expired; `entry_ids` non-empty and subset of that snapshot’s available tracks; format/quality validated. **Do not accept a raw URL or `canonical_url` on this endpoint.** Idempotency-Key required; stored as `idempotency:{session_id}:{key}`.

`202`:

```json
{
  "job_id": "…",
  "status": "QUEUED",
  "expires_at": "2026-12-25T16:00:00Z"
}
```

### `GET /api/v1/jobs/{job_id}`

Job snapshot: id, status, timestamps, format/quality, counters, progress (nullable), stage, eta_seconds (nullable, omit if unreliable), archive available, errors[], tracks[].

### `GET /api/v1/jobs/{job_id}/events`

SSE. Events: `snapshot`, `progress`, `track`, `warning`, `terminal`. Each event includes `seq` (monotonic). Heartbeat comments to keep proxies alive. Close on terminal. `X-Accel-Buffering: no` / disable proxy buffer.

### `GET /api/v1/jobs/{job_id}/files`

List completed files: `file_id`, `entry_id`, `display_name`, `size_bytes`, `content_type`, `download_path`.

### `GET /api/v1/jobs/{job_id}/archive`

Stream ZIP. `Content-Disposition` attachment with sanitized name. Range if feasible. Requires ownership + non-expired + archive ready.

### `GET /api/v1/jobs/{job_id}/files/{file_id}`

Stream one file. Same authz.

### `POST /api/v1/jobs/{job_id}/retry`

Retry eligible failed tracks only from `PARTIALLY_COMPLETED` or `FAILED` (when any selected track is retryable). Marks archive unavailable, deletes `archive.zip`, returns to `QUEUED`/`PROCESSING` with a new fencing token. `202` or `409` if not eligible. Does not re-download tracks already `COMPLETED` unless their files are missing.

### `POST /api/v1/jobs/{job_id}/cancel`

Best-effort cancel. `202` `{ "status": "CANCEL_REQUESTED" }`.

### `DELETE /api/v1/jobs/{job_id}`

Delete data if not mid-write without cancel; if processing, equivalent to cancel+delete. `204`.

### `GET /api/v1/jobs/{job_id}` polling fallback

Clients poll this when EventSource fails (interval candidate 2s, jitter, stop on terminal).

## Playlist URL allowlist (API-enforced)

Allowed hosts: `youtube.com`, `www.youtube.com`, `m.youtube.com`, `music.youtube.com`.  
`youtu.be` only if query contains `list=`.  
Scheme `https` only. Max URL length candidate 2048. Reject userinfo, IPs, localhost, private ranges, redirects off-allowlist.

## Pagination

MVP playlist tracks are capped (50 displayed for jobs; extraction may truncate earlier). No pagination in v1 unless truncation UX requires “first N only” metadata. If added: cursor, not offset.

## Versioning

Breaking changes require `/api/v2`. Additive fields allowed on v1 objects.
