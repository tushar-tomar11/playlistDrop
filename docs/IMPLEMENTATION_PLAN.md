# Implementation plan

Work **one phase at a time**. Stop for approval after each phase. Do not skip, do not implement “everything” in one pass.

**MVP architecture (ADR-026):** native Windows 11 + Python venv + in-process jobs. Existing Docker/Redis/Celery files must not be expanded except when re-aligning Phase 1.

**Standing review:** After every phase, run the independent architect/security/QA review against `MASTER_PROMPT.md`, execute tests, fix Critical/High, and **do not start the next phase until that phase’s acceptance criteria pass.** Do not wait for the user to paste the review prompt.

## Phase checklist

### Phase 0 — Requirements, planning, feasibility

- [x] Read MASTER_PROMPT.md
- [x] Inspect repository and host environment
- [x] Document architecture, API, security, testing, deployment, decisions, limits
- [x] Identify blockers and unverified items
- [x] Independent review vs MASTER_PROMPT; Critical/High design gaps fixed
- [x] `uv pip compile` planning graph (Windows); matrix documented
- [x] **Your approval** (user: “move to next phase”)
- [x] MVP-first architecture revision + independent review (H1–H7 fixed)

### Phase 1 — Project initialization

- [x] Git ignore, `.env.example`, repo layout (frontend, backend, docs, scripts)
- [x] Next.js App Router + TS strict + ESLint + Prettier + Tailwind
- [x] FastAPI app + pydantic-settings + Ruff + type checker + Pytest
- [x] Health endpoints (live/ready)
- [x] Host FFmpeg 9.1, FFprobe 9.1, Deno 2.9.10 verified
- [x] Windows PowerShell and Linux **venv** README instructions
- [x] **Re-align:** venv canonical; JobManager/QueueManager/Storage/RateLimiter; readiness **without** Redis; no Compose
- [x] Removed Dockerfiles, `docker-compose.yml`, Celery, Redis client
- **Exit (revised):** frontend and backend start on Windows 11; health ready without Redis; no Docker/Redis/Celery required; no secrets committed. Compose is **out of scope**.

### Phase 2 — Playlist extraction engine

- [x] URL allowlist/normalize
- [x] `PlaylistExtractor` metadata-only, bounded, **subprocess**, off the API event loop
- [x] Schemas and error codes
- [x] Pytest with fixtures; live tests opt-in
- **Exit:** no media downloaded during extract; order/duplicates/unavailable handled. Review: `docs/PHASE2_REVIEW.md`

### Phase 3 — Download and conversion (audio)

- [x] Original / MP3 / M4A + quality validation
- [x] Pipeline: download → verify → convert → embed → ffprobe
- [x] Safe names; per-track failure isolation
- **Exit:** fixture + authorized test media produce valid files. Review: `docs/PHASE3_REVIEW.md`

### Phase 4 — In-process job manager

- [x] Thread-safe in-memory JobManager; bounded Python executor (QueueManager)
- [x] State machines, cancel checkpoints, track isolation, `JobRunner`
- [x] Jobs do not survive process restart
- [x] No Redis/Celery
- **Exit:** jobs bounded; restart does not resurrect jobs. Review: `docs/PHASE4_REVIEW.md`. HTTP routes are Phase 5.

### Phase 5 — FastAPI `/api/v1`

- [x] All endpoints in API_SPEC.md
- [x] Sessions, CSRF, OpenAPI, integration tests
- **Exit:** IDOR rejected; contracts validated. Review: `docs/PHASE5_REVIEW.md`

### Phase 6 — SSE + poll fallback

- [x] Snapshot events, ping comments, terminal close, GET poll, no fake %
- [x] SSE connection cap per session
- **Exit:** covered with Phase 5 tests + SSE implementation. Formal reconnect E2E is Phase 9/13.

### Phase 7 — ZIP and storage lifecycle

- [x] ZIP64 stream, manifest, quotas, expiry, leases during download
- **Exit:** partial success downloadable; expiry deletes; RAM bounded. Review: `docs/PHASE7_REVIEW.md`

### Phase 8 — Design system and UI

- [x] Landing, preview, config, processing, completion, all listed UI states
- [x] a11y + themes + responsive
- **Exit:** no placeholder buttons that pretend to work. Review: `docs/PHASE8_REVIEW.md`

### Phase 9 — Frontend integration

- [x] Typed client, TanStack Query, persistence of non-secrets, estimates
- **Exit:** duplicate clicks safe; refresh recovery. Review: `docs/PHASE9_REVIEW.md`

### Phase 10 — Security hardening

- [x] Rate limits, headers, privacy/terms, abuse, security tests
- **Exit:** no known critical vulns in our code; compliance limits documented. Review: `docs/PHASE10_REVIEW.md`

### Phase 11 — Performance

- [ ] Cache metadata briefly, limit ffmpeg threads, load tests on fixtures
- **Exit:** documented capacity, backpressure proven

### Phase 12 — Edge-case matrix implementation

- [ ] Close gaps from TESTING.md matrix
- **Exit:** jobs do not stick; cleanup reliable

### Phase 13 — Full QA

- [ ] Unit, integration, E2E, lint, types, build
- **Exit:** quality gates; skipped tests documented

### Phase 14 — CI (MVP, no Docker)

- [ ] GitHub Actions: lint, types, unit/integration tests, frontend build
- [ ] No Redis, Celery or Docker required for CI green
- **Exit:** fresh clone + venv + npm instructions work **after they are executed**

### Phase 15 — Production-readiness (optional, explicit approval)

- [ ] Docker / Compose, Redis, Celery or distributed workers, reverse proxy
- [ ] Implement existing JobManager / QueueManager / Storage / RateLimiter backends
- [ ] Compliance review; Redis not public; no baked secrets
- **Exit:** verification list in MASTER_PROMPT production-readiness section

### Phase 16 — Observability

- [ ] Structured logs, metrics, alerts, yt-dlp upgrade procedure
- **Exit:** disk / executor / queue alerts defined; Redis alerts only if Phase 15 landed

### Phase 17 — Final review and roadmap freeze

- [ ] Remove dead code/mocks; confirm definition of done
- **Exit:** honest production-ready claim only if tests and deploy checks ran

## Suggested first code structure (Phase 1)

Matches MASTER_PROMPT: `frontend/`, `backend/` (`app/jobs/`, `app/storage/`, `app/repositories/`), `scripts/`, `docs/`. `infrastructure/` and Dockerfiles belong to Phase 15. No `backend/app/workers/` Celery tree in the MVP.
