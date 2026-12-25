# Architecture — PlaylistDrop

## 1. Goals

- Keep HTTP handlers short; all download/convert/zip work runs in the bounded executor (not on the FastAPI event loop).
- Bound CPU, disk, memory, and outbound requests.
- Treat user input as hostile (URLs, titles, metadata, filenames).
- Prefer same-origin access in development; explicit CORS/CSRF when frontend and API are split.
- **MVP: one FastAPI process.** Job state, sessions, rate limits and SSE live in memory. No Redis, Celery, PostgreSQL or Docker.
- Abstractions (`JobManager`, `QueueManager`, `Storage`, `RateLimiter`) keep a later Redis/Celery/S3 swap from rewriting download, conversion or HTTP contracts.
- **In-memory jobs do not survive backend restarts.** Document this to users and operators.

## 2. Logical components (MVP)

| Component | Responsibility |
| --- | --- |
| Next.js frontend | App Router, TypeScript, Tailwind, shadcn/ui, Zod, TanStack Query, EventSource + poll fallback |
| FastAPI / Uvicorn | HTTP, sessions, validation, SSE, file delivery, health |
| JobManager (in-memory) | Thread-safe job/track snapshots, ownership, TTLs |
| QueueManager (bounded executor) | Concurrent job/track limits; never run yt-dlp/FFmpeg on the event loop |
| Storage (local disk) | Per-job temp/completed/archive; quotas; expiry; orphan cleanup |
| RateLimiter (in-memory) | Per-IP / per-session limits |
| FFmpeg / FFprobe | Convert/remux/verify (subprocess) |
| yt-dlp + Deno | Metadata and permitted downloads (subprocess) |
| Cleanup task | Periodic expiry inside the same process |

Production-readiness (not MVP): Redis, Celery, Docker, reverse proxy, object storage implement the same interfaces.

## 3. System architecture (MVP)

```mermaid
flowchart LR
  Browser["Browser"] --> FE["Next.js :3000"]
  Browser --> API["FastAPI / Uvicorn :8000"]
  API --> JM["In-memory JobManager"]
  API --> QM["Bounded executor"]
  API --> Disk["Local job storage"]
  QM --> YT["yt-dlp + Deno"]
  QM --> FF["FFmpeg / FFprobe"]
  QM --> Disk
```

Windows 11 native: two processes (Next, Uvicorn). CORS allowlist `http://127.0.0.1:3000`. Single-backend-process is mandatory for in-memory state. Do not run multiple Uvicorn workers (`--workers` > 1) in the MVP.

## 4. Request lifecycle (playlist resolve)

```mermaid
sequenceDiagram
  participant U as User
  participant FE as Frontend
  participant API as FastAPI
  participant X as PlaylistExtractor
  participant S as Source

  U->>FE: Paste URL
  FE->>API: POST /api/v1/playlists/resolve
  API->>API: Allowlist, normalize, size/scheme checks
  alt Invalid
    API-->>FE: 4xx structured error
  else Valid
    API->>X: metadata-only, flat, bounded
    X->>S: extractor request
    S-->>X: playlist entries
    X-->>API: normalized schema + warnings
    API-->>FE: 200 playlist preview
  end
```

Resolve is **time-bounded (25s)** but **must not run on the asyncio event loop**. A process/thread pool with max 2 concurrent extractions per API instance runs metadata-only, flat, bounded yt-dlp. Timeouts return `EXTRACTION_TIMEOUT`. The API stores a per-session `playlist_ref` snapshot. An asynchronous extraction job remains a fallback only if Phase 2 measurements show the 25s bound is routinely insufficient.

## 5. Background job lifecycle

```mermaid
stateDiagram-v2
  [*] --> CREATED
  CREATED --> QUEUED: accepted
  CREATED --> FAILED: validation
  QUEUED --> PREPARING: executor starts job
  PREPARING --> PROCESSING: limits reserved
  PROCESSING --> PACKAGING: tracks terminal
  PACKAGING --> COMPLETED: all selected succeeded
  PACKAGING --> PARTIALLY_COMPLETED: some failed/skipped
  PROCESSING --> FAILED: unrecoverable job error
  PREPARING --> FAILED
  QUEUED --> FAILED: stale / executor failure unrecoverable
  CREATED --> CANCEL_REQUESTED
  QUEUED --> CANCEL_REQUESTED
  PREPARING --> CANCEL_REQUESTED
  PROCESSING --> CANCEL_REQUESTED
  PACKAGING --> CANCEL_REQUESTED
  CANCEL_REQUESTED --> CANCELLED
  COMPLETED --> EXPIRED
  PARTIALLY_COMPLETED --> EXPIRED
  FAILED --> EXPIRED
  CANCELLED --> EXPIRED
  PARTIALLY_COMPLETED --> QUEUED: retry eligible tracks
  FAILED --> QUEUED: retry eligible tracks
```

Retry **invalidates** `archive.zip` before re-queueing. Completed track files are reused if they still verify.

Track states: `PENDING → DOWNLOADING → CONVERTING → VERIFYING → COMPLETED` with branches to `FAILED`, `SKIPPED`, `CANCELLED`.

Invalid transitions are rejected. The in-memory JobManager stores the snapshot under a threading lock. A generation/fencing counter prevents a cancelled executor callback from mutating a superseded job. There is **no** second worker process in the MVP.

## 6. Data flow

1. Session cookie issued on first API use (`HttpOnly`, `Secure` in HTTPS, `SameSite` per deployment).
2. Resolve stores a **per-session** snapshot in memory (`playlist_ref` token, short TTL, no media).
3. Job create: validate `playlist_ref` + entry IDs + format/quality + authorization + session-scoped idempotency key. Reserve disk quotas. Submit work to the **QueueManager** executor.
4. Executor processes at most two tracks at a time **as subprocesses**. Each track: download → verify → convert/remux → embed metadata → ffprobe verify → move to `completed/` using internal IDs. Duration and byte limits are enforced **here**.
5. JobManager updates the snapshot and increments `seq`. SSE subscribers read that snapshot (in-process queues or async generators). Polling uses `GET /jobs/{id}`.
6. Packaging writes ZIP atomically (`archive.zip.partial` then rename) with ZIP64, numbered display names, and `manifest.json`.
7. Delivery streams from disk after ownership + optional download token checks.
8. A periodic task deletes expired job directories. Active download leases delay deletion (bounded). **Process exit drops all JobManager/session/rate-limit state.** On next start, orphan directories are deleted.

## 7. Storage layout

```text
storage/
├── jobs/
│   └── {job_id}/
│       ├── temporary/
│       ├── completed/
│       ├── manifest.json
│       └── archive.zip
└── quarantine/
```

- `{job_id}` is a server-generated unguessable ID (not used as sole authz).
- Display names (`001 - Title.mp3`) exist in the ZIP and API metadata only.
- On-disk files use `{entry_id}.{ext}` under `completed/`.
- Quarantine holds failed verification artifacts for **15 minutes**, then deletes.
- No symlink following; jobs live under a dedicated local directory. Do not follow user-controlled paths. Production-readiness: dedicated volume, non-root containers.

## 8. Error-handling strategy

- Internal exceptions become typed error codes. User messages are static mappings, never raw yt-dlp/FFmpeg text.
- Retryable vs permanent is explicit (`SOURCE_RATE_LIMITED` vs `PLAYLIST_NOT_FOUND`).
- Track failure does not fail sibling tracks.
- Job-level failure only for conditions that make remaining work impossible (disk full, missing FFmpeg, cancelled, quota).
- Cleanup runs on failure, cancel, expiry, and startup (orphan scan).
- SSE and GET status always prefer the in-memory JobManager snapshot.

## 9. Concurrency and reliability

- **One executor job per playlist job**, not one task per track. Internal semaphore = 2 tracks.
- Thread locks around snapshot mutations.
- Track completion is idempotent if `completed/{entry_id}` already verifies.
- Idempotency key on `POST /jobs` stored in a process-local map scoped by session.
- Queue backpressure: reject with `QUEUE_SATURATED` when active + queued jobs exceed capacity.
- Graceful shutdown: stop taking new tracks at checkpoints; kill subprocess groups; delete partials.
- **Restart:** no job resurrection. UI must say the job is gone if the API no longer has it.
- Heartbeats and stale-job detection apply **only while this process is alive**.

## 10. Frontend integration

- Typed API client; no silent mock fallbacks.
- Job id + session cookie; download URLs use short-lived tokens, not durable secrets in `localStorage`.
- Refresh: `GET /jobs/{id}` snapshot; SSE resumes from last sequence.
- Size estimate: CBR audio `duration_s * bitrate_bps / 8` over selected tracks with known duration; unknown durations labeled; original/video shown as range or “unknown”.

## 11. Capacity, bandwidth, CPU (unbenchmarked)

Host measured 25 Dec 2026: 15.7 GB RAM, 12 logical CPUs, ~230 GB free on C:. MVP capacity is host-process limits, not containers.

| Resource | Initial assumption | Notes |
| --- | --- | --- |
| Active jobs / deployment | 2 | Configurable |
| Tracks in flight / job | 2 | 4 concurrent yt-dlp/FFmpeg processes peak |
| Concurrent playlist resolves / API instance | 2 | Off event loop |
| Per-job temp / final | 3 GB / 1 GB | Enforced during processing |
| Global disk | 8 GB | Preflight; reject new work if insufficient |
| Peak inbound (download from source) | ~4 concurrent streams | Unknown bitrate; treat as unbounded until headers exist |
| Peak outbound (ZIP to user) | 1 stream per download | Do not buffer entire ZIP |
| CPU | 4 transcodes can saturate a 2-core VPS | Limit FFmpeg threads (candidate 2) in Phase 3/11 |
| Executor RSS | Unknown until measured | Subprocess isolation so a leak dies with the child |
| Example audio size | 50 × 4 min × 320 kbps ≈ 480 MB | MASTER example 100 tracks ≈ 960 MB is **above** the 50-track cap |

These are guesses. Phase 11 load tests use **local fixtures**, not YouTube.

## 12. Browser limitations

- `EventSource` is unavailable or flaky in some older browsers and can stall in background tabs (especially iOS). Polling fallback is mandatory.
- Typical connection limit ~6 HTTP/1 connections per host: cap **2 SSE** per session.
- MVP is **cross-origin, same-site**: Next `:3000` and API `:8000`. `SameSite=Lax` cookies are sent on same-site XHR, but **CORS `credentials` + CSRF header are still required**. Ports on `127.0.0.1` are same-site, so Lax is not a CSRF defense against other local ports. Do not rely on third-party cookies.
- Large ZIP downloads must use the API origin with streaming; memory-constrained mobile browsers may fail huge archives — enforce 1 GB job output.
- `Content-Disposition` filenames must be ASCII fallback + RFC 5987 `filename*` for Unicode.
- Reduced motion, `prefers-color-scheme`, and 320px-wide layouts are required (Phase 8).
- No service worker / PWA in MVP (background fetch is out of scope).

## 13. Dependency compatibility matrix (25 Dec 2026)

**Backend:** Python **3.12** in a **venv** (this host: 3.12.13 via `uv`). Do not add Redis, Celery, kombu or Docker images to the MVP graph.

| Package | Planning pin | Python requirement (publisher) | Role |
| --- | --- | --- | --- |
| Python | 3.12.x venv | — | Runtime |
| fastapi | 0.168.4 | ≥3.11 | API |
| starlette | 1.11.2 | (via FastAPI) | ASGI |
| pydantic | 2.14.4 | (via FastAPI ≥2.9) | Schemas |
| pydantic-settings | 2.16.4 | ≥3.11 | Config |
| uvicorn | 0.58.0 | ≥3.11 | Server |
| yt-dlp | 2026.12.12 | ≥3.11 | Extract/download |
| yt-dlp-ejs | 0.9.0 | (default extra) | YouTube JS |
| mutagen | 1.48.1 | (yt-dlp default extra) | Tags |
| httpx | 0.29.0 | — | Tests/HTTP |
| pytest | 8.4.2 | — | Tests |
| ruff | 0.17.8 | ≥3.7 | Lint |
| mypy | 1.20.2 | — | Types |
| Deno | ≥2.9.8 binary (host 2.9.10) | n/a | JS runtime |
| FFmpeg/FFprobe | Host 9.1 (winget Gyan) | n/a | Convert/verify |

Celery 5.7 / Redis 7.4 / Docker images are **deferred** to Phase 15. Do not install them for the MVP.

**Frontend (registry metadata only, not installed):**

| Package | Latest queried | Constraint |
| --- | --- | --- |
| next | 16.5.3 | engines node ≥20.9.0; peer react 18.2 or 19 |
| react / react-dom | 19.3.1 | Use with Next 16 |
| tailwindcss | 4.3.5 | shadcn v4 default |
| shadcn CLI | 4.24.1 | Zod ^4.2; Next 16 init documented |
| zod | 4.6.7 | Client validation |
| @tanstack/react-query | 5.108.9 | peer react 18 or 19 |
| lucide-react | 1.96.0 | peer react 16–19 |
| vitest | 5.1.2 | Phase 8/13 |
| @playwright/test | 1.66.1 | Phase 13 |
| typescript | 7.1.2 on npm | **Do not force**; follow create-next-app pin |

## 14. Long-term maintenance

- Pin yt-dlp; scheduled compatibility job (Phase 16); opt-in live smoke tests; rollback pins.
- Re-pin Next only after `next build` + Playwright on the CI Node version.
- Redis/Celery/Docker appear only in the production-readiness milestone, behind existing interfaces.
- Deno minimum may rise with yt-dlp changelogs (already 2.3.0 then extra ≥2.9.8).
- Never “fix” extractor breakage with cookies, logins, or bypasses — treat as an incident and pin/rollback.

## 15. What this architecture does not do

- It does not make YouTube downloading lawful or ToS-compliant for public users.
- It does not use cookies/credentials to reach private items.
- It does not use Redis, Celery or Docker in the MVP.
- It does not keep jobs after the backend process exits.
- It does not store playlists or media after expiry.

## 16. Abstraction contracts (MVP must implement these protocols)

Callers (API, extractor, converter, ZIP, SSE) depend only on these interfaces. Redis/Celery/S3 later provide new implementations — not new call sites.

**JobManager** (thread-safe): `create`, `get`, `list_for_session`, `transition`, `update_track`, `request_cancel`, `heartbeat`, `sweep_expired`, `get_snapshot(job_id, min_seq)`, `bind_playlist_ref`, `resolve_playlist_ref`, `put_idempotency`, `get_idempotency`. Mutations take a lock. A fencing token/generation is stored on the job; callbacks with a stale generation are no-ops.

**QueueManager**: `submit(job_id)`, `cancel(job_id)`, `active_count`, `queued_count`, `shutdown(wait, timeout)`. Internally a bounded executor (`max_concurrent_jobs`) plus a per-job semaphore (`max_concurrent_track_downloads`). Must not run yt-dlp/FFmpeg on the asyncio event loop.

**Storage**: `job_dir`, `prepare`, `write_atomic`, `open_stream`, `delete_job`, `usage_bytes`, `preflight(needed_bytes)`, `scan_orphans`. Paths are built only from server IDs, never from titles.

**RateLimiter**: `allow(key, cost) -> {allowed, retry_after_s}`, `sweep()`. Keys are `(dimension, ip_or_session)`.

## 17. In-memory bounding (memory / resource exhaustion)

Without caps, sessions, rate-limit keys, SSE queues and `playlist_ref` maps grow until the process dies. Required:

| Structure | Bound |
| --- | --- |
| Sessions | Configurable max (candidate 10_000); sliding TTL; refuse new sessions with `503` when full |
| Jobs | ≤ queue capacity + jobs still within file TTL; sweep from the dict on expiry, not only from disk |
| `playlist_ref` | At most **one** live ref per session (new resolve replaces old); TTL ≤ 15 minutes |
| Idempotency map | TTL ≥ max job lifetime; drop with the session |
| Rate-limit keys | TTL on idle; hard max keys with oldest-evict (candidate 50_000) |
| SSE subscribers | Max 2 per session; remove on disconnect/reset; bounded queue (drop oldest event; snapshot is authoritative) |

A single cleanup loop (candidate 15s) expires jobs, refs, sessions, limiter keys, and orphan dirs. **Do not** keep completed job snapshots forever in RAM.

## 18. Threads, asyncio and Windows processes

- Executor threads update JobManager under the lock, then wake SSE with `loop.call_soon_threadsafe` (or equivalent). Never `asyncio.Queue.put` from a worker thread.
- Subprocesses: argv lists, no `shell=True`. Timeouts kill the **process tree** (yt-dlp plus Deno/FFmpeg children).
- POSIX: `start_new_session=True` then kill the process group.
- **Windows:** POSIX groups do not apply. Use a documented Windows process-tree kill (Job Object and/or recursive child terminate). Phase 3/4 must test that cancelling a job leaves no orphan `ffmpeg.exe` / `deno.exe`.
- Heartbeats: executor sets `last_heartbeat` on the in-memory job; the cleanup loop fails jobs whose heartbeat is stale **in this process only**.

## 19. Split-origin cookies (MVP)

- CORS: `allow_origins` = configured frontend origins (`http://127.0.0.1:3000`, `http://localhost:3000`), `allow_credentials=True`. Never `*`.
- Cookie: `pd_session`; `HttpOnly`; `SameSite=Lax`; `Secure` only on HTTPS; no `Domain` attribute (host-only).
- Mutating JSON: require custom header `X-Requested-With` (and CSRF token if origins are not same-site).
- **Ignore `X-Forwarded-For` in the MVP** (no trusted proxy). Rate-limit on `request.client.host`. Honoring client-supplied XFF is a rate-limit bypass.
