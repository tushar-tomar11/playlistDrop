# Independent review — MVP architecture revision

Reviewer: senior architect, security engineer, QA. Compared `MASTER_PROMPT.md` to docs and leftover Phase 1 code on 25 Dec 2026. **Did not assume the previous architecture was correct.**

## Scope

- Phase completed: architecture documentation for MVP-first (no Docker/Redis/Celery/PostgreSQL).
- Not in scope to implement Phase 2+ or a full JobManager.
- Tests executed: `backend` `uv run pytest -q` → **5 passed** (after origin-default fix: re-run recorded below).

## Verdict

Architecture **decisions** for the MVP are now specified tightly enough to implement Phase 1 re-align. **Phase 1 acceptance criteria are not met** by the leftover codebase (Redis still in readiness). **Do not start Phase 2.**

## Critical

None remaining in the **documentation**. Leftover runtime Redis is classified High (Phase 1), not a missing ADR.

## High (fixed in this review)

| ID | Finding | Fix |
| --- | --- | --- |
| H1 | ADR-001/002/004 bodies still ordered Docker/Redis as MVP. Implementers would ignore “superseded”. | Bodies rewritten to forbid Redis/Docker/Celery in MVP. |
| H2 | ARCHITECTURE claimed MVP is same-origin; it is **cross-origin same-site** (`:3000` / `:8000`). Lax cookies are not a CSRF control across local ports. | §12 + §19 + API_SPEC CSRF/CORS. |
| H3 | No contracts for JobManager / QueueManager / Storage / RateLimiter → later Redis/Celery would rewrite call sites. | ARCHITECTURE §16. |
| H4 | Unbounded in-memory sessions, limiter keys, SSE queues, playlist_refs → memory/DoS. | ARCHITECTURE §17. |
| H5 | Executor threads vs asyncio SSE not specified (races). Windows process-tree kill not specified (orphan ffmpeg). | ARCHITECTURE §18. |
| H6 | `X-Forwarded-For` honored “from known proxy” but MVP has no proxy → client IP spoof / rate-limit bypass. | Ignore XFF in MVP (SECURITY + §19). |
| H7 | `.env.example` had `REDIS_URL` and `STORAGE_PATH=/data/storage`; defaults pointed at Caddy `:8080`. | Example and Settings defaults → `:3000`/`:8000`, local `./storage`, no Redis URL. |

## High (open — Phase 1 re-align, not architecture)

| ID | Finding | Why not fixed here |
| --- | --- | --- |
| H8 | `GET /health/ready` still requires Redis; `celery[redis]` in `pyproject.toml`; `docker-compose.yml` present; tests assert a `redis` check key. MASTER_PROMPT Phase 1 AC: readiness must **not** check Redis; Redis must not be required to start. | MASTER_PROMPT forbids expanding Redis; full removal is Phase 1 alignment. Tests still pass because 503 is allowed. |

**Phase 1 is incomplete until H8 is fixed.** Next implementation step after this review: re-align Phase 1 only.

## Medium

| ID | Finding |
| --- | --- |
| M1 | Settings still include `redis_url` (needed by leftover health). Remove with H8. |
| M2 | `infrastructure/` still in MASTER_PROMPT tree while Docker is Phase 15. Harmless placeholder. |
| M3 | Frontend matrix still says some packages were “not installed”; Next is installed. Stale wording. |
| M4 | Job diagram previously said “worker loss”; leftover Celery language in PHASE0_REVIEW history. |
| M5 | Default `storage_path=./storage` is relative to process cwd — document working directory in Phase 1 scripts. |
| M6 | In-memory limiter is per-process; multiple accidental Uvicorn workers split limits (already forbidden, still easy to misconfigure). |

## Low

| ID | Finding |
| --- | --- |
| L1 | pytest Starlette TestClient deprecation warning (`httpx2`). |
| L2 | `uv` vs “standard venv” — both allowed; README now shows both. |
| L3 | shadcn not initialized in the scaffolded frontend (Phase 8). |

## Tests

| Command | Result |
| --- | --- |
| `uv run pytest -q` (before origin default change) | 5 passed |
| `uv run pytest -q` (after `allowed_origins` default change) | **5 passed**, 1 Starlette TestClient deprecation warning |

No frontend tests exist yet (Phase 8/13). Not claimed.

## Acceptance vs MASTER_PROMPT (this phase = architecture)

| Criterion | Status |
| --- | --- |
| Complete architecture documented | **Met** after H1–H7 |
| Technical feasibility (Windows venv, in-process jobs) | **Met** |
| Unsupported scenarios identified | **Met** |
| Dependency matrix without Redis/Celery for MVP | **Met** |
| No unresolved **critical** architectural decisions | **Met** |
| Phase 1 AC (health without Redis, no Celery dep) | **Not met** (H8) |

## Next phase

Do **not** start Phase 2. Re-align **Phase 1**: drop Redis from health and dependencies, freeze or remove Compose/Celery, JobManager/QueueManager/Storage/RateLimiter interfaces, Windows venv scripts, readiness = binaries + storage + job manager.
