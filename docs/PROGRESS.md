# Progress

## Phases 11–14, 16–17 — Performance, Edge Cases, QA, CI, Observability & Final Audit (25 Dec 2026)

**Status:** Complete (MVP ready; Phase 15 production Docker/Redis/Celery deferred per `MASTER_PROMPT.md`).

### What changed

- **Phase 11 (Performance):** Bounded LRU+TTL playlist metadata cache and single-flight deduplication in `PlaylistExtractor`; FFmpeg `-threads` cap (`FFMPEG_THREADS`); runtime track duration (`TRACK_TOO_LONG`) and output quota enforcement; `docs/CAPACITY_PLANNING.md`; local-fixture load & backpressure tests (`tests/test_performance.py`).
- **Phase 12 (Edge Cases):** Added `DELETE /api/v1/jobs/{job_id}`, retry cap (`MAX_JOB_RETRIES`), retry queue-saturation rollback, SSE disconnect detection, accurate audio MIME types, duration validation at job creation, `docs/EDGE_CASES.md`, and `tests/test_edge_cases.py`.
- **Phase 13 (QA):** Full 10-scenario backend E2E integration suite (`tests/test_e2e_scenarios.py`) and frontend Vitest + React Testing Library suite (`frontend/tests/`).
- **Phase 14 (CI):** Added `.github/workflows/ci.yml` running backend and frontend lint, typecheck, tests, build, and vulnerability audits without Docker/Redis/Celery.
- **Phase 16 (Observability):** Structured JSON logging with secret/URL redaction (`app/core/logging_config.py`), thread-safe bounded `MetricsRegistry` (`app/core/metrics.py`), `GET /health/metrics`, `docs/OBSERVABILITY.md`, and `tests/test_observability.py`.
- **Phase 17 (Final Review):** Updated `README.md` and `docs/FINAL_REVIEW.md`.

---

## Phase 10 — Security, privacy, abuse (25 Dec 2026)

**Status:** Complete. Independent review: [`docs/PHASE10_REVIEW.md`](PHASE10_REVIEW.md).

### What changed

- API security headers + Next.js HTML headers.
- Per-IP download rate limit; tests that `X-Forwarded-For` does not bypass resolve limits.
- `/abuse` reporting page. Privacy/terms already in Phase 8–9.
- `docs/SECURITY.md` Phase 10 notes.

### Tests

`pytest` **71 passed**. Frontend lint/build includes `/abuse`.

---

## Phase 8–9 — UI and API integration (25 Dec 2026)

**Status:** Complete. Reviews: [`docs/PHASE8_REVIEW.md`](PHASE8_REVIEW.md), [`docs/PHASE9_REVIEW.md`](PHASE9_REVIEW.md).

### What changed

- Design tokens, dark/light toggle, landing → preview → config → processing → completion.
- Typed `fetch` client (`credentials`, CSRF header, Idempotency-Key, timeouts).
- TanStack Query for files; SSE with poll fallback; sessionStorage job id only.
- CBR size estimates labeled as estimates.
- `/privacy` and `/terms`.

### Tests

`npm run lint` pass; `npm run build` pass. Browser: invalid URL hits FastAPI and shows the structured message.

---

## Phase 7 — ZIP packaging and storage lifecycle (25 Dec 2026)

**Status:** Complete. Independent review: [`docs/PHASE7_REVIEW.md`](PHASE7_REVIEW.md). AC met.

### What changed

- Atomic ZIP64 `archive.zip` (ZIP_STORED) with `manifest.json` (no internal paths).
- Per-job / global / output quotas and disk preflight.
- Terminal retention (completed 30m, failed/cancelled shorter); active jobs not swept by ordinary TTL.
- Download leases (10 minutes + one 10-minute extension) and inflight guards.
- Periodic `tick_runtime` cleanup; startup still deletes orphan job dirs.
- Retry invalidates the archive; completed tracks with files are not re-downloaded.

### Tests

`ruff` pass, `mypy` pass, `pytest` **68 passed**.

---

## Phase 1 re-align — native venv, in-memory jobs (25 Dec 2026)

**Status:** Complete. Independent review: [`docs/PHASE1_REVIEW.md`](PHASE1_REVIEW.md). AC met. **Not starting Phase 2.**

### What changed

- Removed Redis, Celery, Docker Compose, Dockerfiles from the MVP.
- Added `JobManager`, `QueueManager`, `Storage`, `RateLimiter` with in-memory/local implementations.
- `/health/ready` checks ffmpeg, ffprobe, deno, storage, job_manager only.
- Startup deletes leftover job directories (in-memory jobs cannot survive restart).
- Scripts start Uvicorn/Next, not Compose.

### Tests

`ruff` pass, `mypy` pass, `pytest` **15 passed**. Ready **200** on this host.

---

## Architecture revision — MVP-first (25 Dec 2026)

**Status:** Documentation updated and independently reviewed (`docs/ARCHITECTURE_REVIEW.md`). H1–H7 fixed. H8 closed by Phase 1 re-align.

### What changed

- MVP: native Windows 11, standard Python venv, Next.js + FastAPI, in-process bounded executor, thread-safe in-memory jobs, SSE + polling, local temp storage with quotas/expiry.
- Out of MVP: Docker, Compose, Redis, Celery, PostgreSQL, distributed workers.
- Interfaces: JobManager, QueueManager, Storage, RateLimiter — so Redis/Celery/object storage can land later without rewriting extract/convert/HTTP.
- Documented product limit: **in-memory jobs do not survive backend restarts.**
- Phase 15 is the production-readiness milestone (Docker/Redis/Celery).

### What did not change

Functional requirements, security (SSRF, IDOR, subprocess allowlists, sessions), validation, error handling, edge cases, testing and quality gates in `MASTER_PROMPT.md`.

### Code

Leftover Compose/Celery/Redis were removed in Phase 1 re-align.

---

## Phase 1 — Project initialization and environment setup

**Status (historical):** Code and lockfiles created. Host frontend/backend start verified. Compose/Redis were blocked and are **no longer required**. Not starting Phase 2. **Await architecture approval** before re-aligning Phase 1.

### Phase objective

Create a maintainable development environment with health checks and validated config. Docker Compose was in the original Phase 1; it is **not** part of the revised MVP.

### Architecture decisions

Unchanged from Phase 0. Python 3.12.13 via `uv` (not the host 3.14). Next 16.5.3 + React 19.3.1 as created by `create-next-app`.

### Files created (application)

- `frontend/` Next.js app, Prettier, Docker image
- `backend/` FastAPI app, `pyproject.toml`, `uv.lock`, tests, Docker image
- `docker-compose.yml`, `infrastructure/Caddyfile`
- `.gitignore`, `.env.example`, `scripts/dev.ps1`, `scripts/dev.sh`, `scripts/test-backend.*`
- `.github/workflows/.gitkeep`

### Files modified

- `README.md`, `docs/IMPLEMENTATION_PLAN.md`, `docs/PROGRESS.md`

### Features implemented

- `GET /health/live`, `GET /health/ready` (boolean checks, no paths)
- pydantic-settings startup validation
- Celery app stub (`playlistdrop.ping`)
- Placeholder landing page (no fake download UI)

### Commands executed

- `npx create-next-app@16.5.3` (exit 0)
- `uv python install 3.12` → 3.12.13; `uv lock`; `uv sync --group dev`
- `uv run ruff check`; `uv run mypy app`; `uv run pytest -q` → **5 passed**
- `npm run lint` exit 0; `npm run build` Next 16.5.3 success
- `winget install Gyan.FFmpeg` 9.1; `winget install DenoLand.Deno` 2.9.10
- `ffmpeg -version` / `ffprobe -version` / `deno --version` verified after PATH refresh
- `git init` (no commit)
- `docker compose up --build -d` → **failed** (`dockerDesktopLinuxEngine` HTTP 500)
- `wsl -l -v` → **WSL is not installed**
- `uvicorn` on :8000; `next dev` on :3000
- `GET /health/live` → 200 `{"status":"live"}`
- `GET /health/ready` → 503 `{"status":"not_ready"}` (Redis down)
- Browser: http://127.0.0.1:3000/ title PlaylistDrop

### Tests executed

- Backend: ruff, mypy, pytest (5 passed, 1 Starlette TestClient deprecation warning)
- Frontend: eslint, `next build`
- Compose integration: **not executed**

### Known limitations / blockers

Docker Desktop’s Linux engine is not usable on this PC because **WSL is not installed**. Official `Redis.Redis` on winget is **3.0.504**, below Celery 5.7’s Redis **≥ 6.2** requirement, so it was not installed. Redis therefore cannot be verified until WSL2 + Docker work.

### Security concerns

- `.env` copied locally from example (no secrets). Must stay gitignored.
- Ready endpoint now returns check **names** and booleans only.

### Remaining risks

- First Compose build (Deno image path `/usr/bin/deno` vs `/bin/deno`) is untested.
- ESLint 10 vs eslint-config-next plugins peer range (overridden; lint still passed).

### Acceptance criteria status

| Criterion | Status |
| --- | --- |
| Frontend starts | **Met** (dev + production build) |
| Backend starts | **Met** (uvicorn) |
| Redis connectivity | **N/A (removed from MVP)** |
| Media binaries available | **Met on host**; not met inside Compose |
| Health endpoints | **Met** (live 200, ready 503 without Redis, no leaks) |
| Env vars validated | **Met** (pytest + MAX_PLAYLIST_SIZE=0 rejected) |
| Docker Compose starts | **N/A (removed from MVP)** |
| No secrets committed | **Met** (no commit; `.env` gitignored) |

### Recommended next step

Approve the revised architecture. Then re-align Phase 1 (venv, health without Redis, JobManager interfaces) before Phase 2.

---

## Phase 0 — Requirements, planning, feasibility

**Status:** Documentation complete, then independently reviewed. Critical/High **design** findings were fixed in the docs. **Stopped pending your approval.** Phase 1 has not started. No application code exists.

### Phase objective

Understand the application, inspect the real environment, write architecture/planning docs, and surface blockers without writing production code.

### Architecture decisions

Recorded in [DECISIONS.md](DECISIONS.md). **Current lock:** ADR-026 — Windows 11 + venv + in-memory jobs. Historical Phase 0 also recorded Docker/Celery/Redis; those ADRs are superseded for the MVP.

Needs your call: public vs self-hosted product (ADR-014); Next 16 vs 15.x if you dislike 16.

### Files created

- `README.md`
- `docs/PRD.md`
- `docs/ARCHITECTURE.md`
- `docs/IMPLEMENTATION_PLAN.md`
- `docs/API_SPEC.md`
- `docs/SECURITY.md`
- `docs/TESTING.md`
- `docs/DEPLOYMENT.md`
- `docs/DECISIONS.md`
- `docs/KNOWN_LIMITATIONS.md`
- `docs/PROGRESS.md`
- `docs/PHASE0_REVIEW.md` (review artifact)

### Files modified

- None of the application (none existed). `MASTER_PROMPT.md` was read only.

### Features implemented

- None (planning only).

### Commands executed (evidence)

Environment (PowerShell):

- `node -v` → `v26.13.0`
- `npm -v` → `11.17.0`
- `python --version` → `Python 3.14.6`
- `py -0p` → `3.14` only
- `git --version` → `2.54.0.windows.1`
- `docker --version` → `29.8.1`
- `docker compose version` → `v5.5.1`
- `docker info` / `docker ps` → **failed** (Docker engine pipe missing)
- `uv --version` → `0.12.0`
- `ffmpeg` / `ffprobe` / `deno` / `redis-cli` → **not found**
- `npm list -g pnpm --depth=0` → `pnpm@12.2.1` listed
- `node …/pnpm/bin/pnpm.cjs --version` → **MODULE_NOT_FOUND**
- `winget search Python.Python.3.12` → `3.12.10`
- `winget search DenoLand.Deno` → `2.9.10`
- `winget search ffmpeg` → Gyan.FFmpeg 9.1 and BtbN builds listed
- Disk/CPU/RAM CIM queries as recorded in DEPLOYMENT.md
- `Get-ChildItem` on workspace → only `MASTER_PROMPT.md` then these docs
- `git status` in workspace → **not a git repository**

Registry/docs fetches (25 Dec 2026):

- yt-dlp PyPI 2026.12.12; GitHub pyproject classifiers 3.11–3.15; Deno extra ≥2.9.8; JS runtime announcement
- FastAPI 0.168.4; Pydantic ≥2.9; Python ≥3.11
- Celery 5.7.0 docs (Python 3.11–3.15, Redis broker, Windows unsupported)
- Uvicorn 0.58.0 Python ≥3.11
- Ruff 0.17.8 Python ≥3.7, claims 3.15 compatibility
- npm `next@16.5.3` latest, engines node ≥20.9.0
- Docker Hub Redis tags including `7.4.12-alpine` and 8.x; license notes
- YouTube Terms of Service page

### Tests executed

- Application tests: **none** (no code).
- `uv pip compile` planning `requirements.in` for Python 3.12: **exit 0** (Windows host).
- Same compile for Python 3.14: **exit 0**.
- npm `view` for next@16.5.3, react, tailwindcss, zod, shadcn, @tanstack/react-query: **queried**, not installed.

### Actual test results

- Resolver produced fastapi 0.168.4, pydantic 2.14.4, celery 5.7.0, yt-dlp 2026.12.12, yt-dlp-ejs 0.9.0, redis-py 7.4.1, mypy 1.20.2, ruff 0.17.8, pytest 8.4.2. `uvloop` **not** in the Windows lock (expected). Packages were **not imported**.

### Known limitations

See [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

### Security concerns

- YouTube ToS vs public downloader (launch blocker).
- SSRF, IDOR, path traversal, resource exhaustion must be designed in from Phase 1 onward.
- Redis 7.4 license is irrelevant until Phase 15.
- Host has a broken pnpm path; use npm. Use Python 3.12 venv, not system 3.14.

### Remaining risks (historical Phase 0; Docker no longer blocking)

- Live YouTube extraction latency unknown; sync resolve may need ADR-008b.
- yt-dlp YouTube extractor can break at any time.
- Node 26 is newer than Next’s documented minimum (20.9); Next 16.5.3 later built successfully.
- No git remote/CI yet.

### Technical blockers for Phase 1 (must clear or accept)

| Blocker | Severity | Mitigation |
| --- | --- | --- |
| Docker daemon not running | **N/A for MVP** | Phase 15 only (ADR-026) |
| Python 3.12 | **Met** via uv 3.12.13 | Keep using the venv, not 3.14 |
| FFmpeg/FFprobe/Deno | **Met** on host | Required for ready |
| Redis / Celery | **N/A for MVP** | In-memory JobManager |
| YouTube ToS / copyright | **High for public deploy** | Self-hosted/dev only until legal review |
| No git repo | Low | `git init` if you want history |
| Broken pnpm | Low | Use npm |

### Manual verification instructions (for you)

1. Read ADR-026 and the revised `MASTER_PROMPT.md` architecture.
2. Approve the architecture before any further implementation.
3. Do not install Docker or Redis for the MVP.
