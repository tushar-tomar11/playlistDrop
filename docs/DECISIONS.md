# Architecture decisions

Status key: **Accepted** (locked for MVP unless a later ADR supersedes), **Needs your approval**, **Deferred**.

Decisions here are the Phase 0 architectural lock. Product/legal launch is not an architecture gap; it is a launch gate.

---

## ADR-001 — Canonical runtime is Linux Docker, Python 3.12

**Status:** Superseded for MVP by ADR-026. Remains the production-readiness target.

MASTER_PROMPT specifies Python 3.12. This host has **only Python 3.14.6**. Verified library classifiers/docs:

- yt-dlp 2026.12.12: `requires-python >=3.11`, classifiers include 3.12 and 3.14 ([PyPI](https://pypi.org/project/yt-dlp/), [pyproject.toml](https://github.com/yt-dlp/yt-dlp/blob/master/pyproject.toml))
- FastAPI 0.168.4: `>=3.11`, classifiers include 3.12–3.15 ([PyPI](https://pypi.org/project/fastapi/))
- Celery 5.7.0: documents CPython 3.11–3.15 ([docs](https://docs.celeryq.dev/en/latest/getting-started/introduction.html))
- Uvicorn 0.58.0: `>=3.11` ([PyPI](https://pypi.org/project/uvicorn/))

Lock **3.12.10** in Docker (winget id `Python.Python.3.12` version `3.12.10` exists; **not installed** locally). Rationale: matches the prompt, avoids depending on a very new 3.14 host toolchain for production images.

**Superseded:** the MVP runs on a native Windows 3.12 venv with an in-process executor. Docker workers are Phase 15 only.

---

## ADR-002 — Celery workers are not supported on Windows

**Status:** Superseded for MVP by ADR-026 (Celery not used). Still true if Celery is introduced later.

Celery FAQ: “Does Celery support Windows? Answer: No. Since Celery 4.x, Windows is no longer supported.” ([FAQ](https://docs.celeryq.dev/en/stable/faq.html#windows))

**Superseded:** MVP jobs run in-process on Windows. Docker Desktop is not required.

---

## ADR-003 — One Celery task per job

**Status:** Superseded for MVP by ADR-026 (one executor job per playlist job).

**Superseded for MVP:** one QueueManager executor job per playlist job owns track concurrency (max 2). Completing a track is idempotent via on-disk artifacts. Celery chords remain forbidden if Celery is introduced later.

---

## ADR-004 — Redis 7.4.x Alpine, not Redis 8, no PostgreSQL

**Status:** Superseded for MVP by ADR-026 (no Redis). No PostgreSQL remains. Redis choice is deferred to production-readiness.

Celery 5.7 documents Redis server **≥ 6.2.0**. Official Docker Hub lists `7.4.12-alpine` and Redis 8.x. Redis 8 uses RSALv2 / SSPLv1 / AGPLv3. 7.4.x is dual RSALv2/SSPLv1 per Docker Hub license notes.

**Superseded for MVP: no Redis.** If Redis is introduced in Phase 15, prefer 7.4.x Alpine (not Redis 8 licensing) pinned by digest, internal-only. Valkey remains an alternative if license review rejects Redis 7.4.

No PostgreSQL unless a later persistent feature is approved.

---

## ADR-005 — npm for frontend; do not use the broken pnpm install

**Status:** Accepted

npm `11.17.0` works. `npm list -g pnpm` reports `pnpm@12.2.1` but `pnpm.cjs` is missing (`MODULE_NOT_FOUND`). Phase 1 uses **npm + package-lock.json**. Repairing pnpm is optional later.

---

## ADR-006 — Next.js 16 App Router (current `latest`)

**Status:** Accepted

npm `next@latest` is **16.5.3** (retrieved 25 Dec 2026, engines `node >= 20.9.0`). Host Node is `v26.13.0` (satisfies engines). Pin **≥ 16.5.2** (App Router security patches). shadcn CLI 4.24.x changelog documents Next 16 init, Tailwind v4, and Zod 4.

Override to the 15.5.x backport line only with an explicit later ADR. Phase 1 will install and build; a failed `next build` on this Node would force a pin to Node 22 in Docker/CI, not a silent downgrade of Next.

---

## ADR-007 — Deno is required for YouTube via yt-dlp

**Status:** Accepted

yt-dlp 2025.11.12+ requires an external JS runtime for full YouTube support. Deno is the default/recommended runtime; changelog 2026.06.09 raises minimum Deno to **2.3.0**; PyPI extra `deno>=2.9.8`. Winget `DenoLand.Deno` **2.9.10** exists; **not installed** on the host. Images will install Deno ≥ 2.9.8. Node 26 could theoretically be passed as `--js-runtimes node` but Deno remains the default.

Install Python package as `yt-dlp[default]` so `yt-dlp-ejs` is present.

---

## ADR-008 — Synchronous playlist resolve with hard timeout

**Status:** Accepted

`POST /playlists/resolve` waits up to 25s for metadata-only flat extraction with max entries. Work runs **off the event loop** (ADR-022). No media download. If Phase 2 measurements show frequent timeouts, ADR-008b will add an async extraction job.

---

## ADR-009 — Same-origin proxy in Docker; split origin allowed in production with CSRF

**Status:** Accepted with MVP amendment (ADR-026)

**MVP:** Next.js `:3000` and FastAPI `:8000` on Windows. CORS allowlist + CSRF as required for split origin. `SameSite=Lax` on localhost.

**Production-readiness:** Caddy/Nginx same-origin proxy, or Vercel + VPS with `SameSite=None; Secure` + CSRF. File/ZIP downloads go **directly to the API host**, never through Vercel functions.

---

## ADR-010 — Anonymous sessions + ownership; job IDs are not secrets enough

**Status:** Accepted

HttpOnly session cookie. The in-memory session store maps session → jobs. Downloads may add short-lived tokens for `<a download>` navigation. Guessing a job UUID without the cookie is forbidden. Sessions die with the process.

---

## ADR-011 — Audio-first MVP; video after audio acceptance

**Status:** Accepted (matches MASTER_PROMPT Phase 3)

Phases 3–7 land original/MP3/M4A. Video and extra audio codecs wait until that pipeline is tested.

---

## ADR-012 — Local disk storage; S3 adapter interface only

**Status:** Accepted

MVP: local temp directory with quotas, TTL, and startup orphan cleanup. A storage protocol (put/get/delete/stream) exists so object storage can be added later without rewriting jobs. No S3 implementation in MVP.

---

## ADR-013 — Stdlib ZIP with ZIP64; no extra compression by default

**Status:** Accepted

`zipfile` with `allowZip64=True`, streamed writes. Media is already compressed; default compress `ZIP_STORED`. Benchmark in Phase 7 before enabling DEFLATE.

---

## ADR-014 — MVP posture is self-hosted authorized-use, not a public multi-tenant downloader

**Status:** Accepted (legal launch remains a Phase 15 gate)

Leaving this open blocked Phase 0 acceptance (“no unresolved critical architectural decisions”). Default:

- **MVP / development:** operator-controlled, same-origin deployment (laptop Compose or a private VPS). Processing is for media the operator is authorized to handle. Automated tests use **local fixtures**. Live YouTube calls are opt-in.
- **Not MVP:** public anonymous multi-tenant website, ads, or any design that assumes YouTube ToS permits general downloading.

YouTube Terms (retrieved 25 Dec 2026 from [youtube.com/t/terms](https://www.youtube.com/t/terms)) restrict downloading and automated access except as the Service permits, with written permission, or as applicable law allows.

Engineering still: no cookie import, login, proxies, DRM bypass, or restriction evasion. Public launch requires a separate legal review **and** a new ADR. That review is not an architecture hole in Phase 0.

---

## ADR-015 — GitHub Actions CI; no auto-deploy

**Status:** Accepted

`gh` is not installed on this host. CI is Phase 14. No production deploy without explicit approval.

---

## ADR-016 — Package versions will be pinned in Phase 1 lockfiles

**Status:** Accepted

Phase 0 recorded registry versions **and** a `uv pip compile --python-version 3.12` of the backend planning set (25 Dec 2026, this Windows host). That is **not** a production lockfile: it omitted Linux-only wheels (`uvloop`), and packages were not imported.

Frontend: Next 16.5.3 peers include React 18.2 or 19; shadcn 4.24.1 depends on Zod ^4.2; Tailwind 4.3.x is current. Packages were **not** installed; `create-next-app` + `shadcn init` in Phase 1 is the install proof.

Type checker: **mypy** (resolved 1.20.2 in the planning compile). Switch to `ty` only with an ADR after it is checked against Python 3.12 in-image.

---

## Unresolved items that are **not** critical architecture

| Item | Why it can wait |
| --- | --- |
| Exact ffmpeg AAC flags | Allowlist against the image binary in Phase 3 (enum is locked) |
| Caddy vs Nginx | Equivalent for SSE; pick in Phase 15 |
| Exact VPS provider | Cost evaluation is Phase 15 |
| Redis persistence vs ephemeral | **N/A in MVP.** Jobs are process-local and die on restart (documented). If Redis is added in Phase 15, choose AOF/RDB then. |

---

## ADR-017 — Same-origin reverse proxy is the MVP topology

**Status:** Superseded for MVP by ADR-026

**MVP:** split localhost origins (Next `:3000`, API `:8000`) with CORS allowlist. No reverse proxy required.

**Production-readiness:** one origin (Caddy or Nginx) → Next.js and FastAPI. Vercel remains a later ADR; never stream ZIPs through serverless.

---

## ADR-018 — yt-dlp and FFmpeg run as subprocesses

**Status:** Accepted

Library-in-process yt-dlp is hard to time out, kill, and isolate (Deno children, RSS growth). The executor invokes `yt-dlp` and `ffmpeg`/`ffprobe` with argument **lists** (no shell), process-group kill on timeout/cancel, and stderr captured but never returned raw to users.

---

## ADR-019 — Opaque per-session `playlist_ref`; never re-trust a client URL for jobs

**Status:** Accepted

`POST /playlists/resolve` stores a short-TTL snapshot in the process-local JobManager/session store. `POST /jobs` accepts `playlist_ref` + `entry_ids` only. The executor reads the stored canonical URL. Global caches keyed only by playlist ID are forbidden.

---

## ADR-020 — Idempotency keys are session-scoped

**Status:** Accepted

Process-local map: `idempotency:{session_id}:{client_key}` with TTL ≥ max job lifetime. Insert-if-absent. Same key from another session is a different job. Lost on process restart.

---

## ADR-021 — Quality fallback never upgrades

**Status:** Accepted

If the requested bitrate/resolution is unavailable: pick the **highest available option strictly below** the request. If none, fail the **track** with `QUALITY_UNAVAILABLE` (retryable only if the source later offers it — treated as permanent for that job unless the user retries). Never claim a higher quality than delivered. Record **actual** format in the manifest.

---

## ADR-022 — Concurrent resolve is bounded off the event loop

**Status:** Accepted

Playlist extraction runs in a thread/process pool (not the asyncio loop). Max **2** concurrent resolves per API instance. Additional requests get `429` or `503` with `retryable: true`. Hard timeout (initial **25s**) yields `EXTRACTION_TIMEOUT`.

---

## ADR-023 — Global disk cap, download leases, quarantine TTL

**Status:** Accepted

- Global temp+completed cap: **8 GB** (preflight before each job and each track).
- Per-job temp: **3 GB**; final output: **1 GB** (unchanged).
- Download lease: **10 minutes**, at most **one** extension of 10 minutes (max 20). No indefinite extension.
- Quarantine TTL: **15 minutes**.
- Beat never deletes a job directory with an unexpired lease.

---

## ADR-024 — M4A quality options

**Status:** Accepted

M4A: `original` (remux/copy when the source is already AAC/M4A) or transcode with the distro `aac` encoder at **128 / 192 / 256** kbps. **320 kbps is MP3-only** (do not advertise 320 AAC). Exact ffmpeg flags are allowlisted in Phase 3 against the binary in the image — this ADR only locks the user-visible enum.

---

## ADR-025 — SSE is snapshot-authoritative

**Status:** Accepted

SSE is in-process. On connect and reconnect the client receives a full snapshot. `seq` is monotonic. Extra tabs beyond **2 SSE connections per session** must poll `GET /jobs/{id}`. If the backend restarted, the job is gone — show expired/unknown, do not invent progress.

---

## ADR-026 — MVP is native Windows, in-process jobs, no Docker/Redis/Celery

**Status:** Accepted (user-directed architecture revision, 25 Dec 2026)

Supersedes ADR-001/002/003/004 **for the MVP only**.

- Develop on **Windows 11** with a **standard Python venv** and `npm`.
- **Do not** install or configure Docker or Compose for initial development.
- **Do not** introduce Redis, Celery or PostgreSQL in the MVP.
- Jobs: `JobManager` + bounded executor (`QueueManager`) in **one** Uvicorn process (`workers=1`).
- Storage: local temp dirs with quotas, expiry, startup orphan cleanup.
- Rate limits: in-memory `RateLimiter` protocol.
- SSE + polling unchanged as the progress transport.
- Interfaces must allow Redis, Celery and object storage later **without rewriting** extract/convert/API contracts.
- **In-memory jobs cannot survive backend restarts.** This is a documented product limitation, not a bug.
- Docker, Redis, Celery, distributed workers and production hosting = **Phase 15 production-readiness milestone**, not Phases 1–13.

Phase 1 re-align removed `docker-compose.yml`, Dockerfiles, Celery and Redis from the MVP tree. Production-readiness may reintroduce them behind the existing protocols.
