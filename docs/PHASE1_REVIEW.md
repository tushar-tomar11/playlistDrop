# Independent review — Phase 1 re-align

Compared `MASTER_PROMPT.md` Phase 1 to the tree on 25 Dec 2026. Tests were executed.

## Verdict

Phase 1 **acceptance criteria are met**. Do **not** start Phase 2 until you ask for it (playlist extraction is a new phase).

## Tests executed

| Command | Result |
| --- | --- |
| `uv lock` / `uv sync --group dev` | Celery, Redis, kombu **removed** |
| `uv run ruff check app tests` | All checks passed |
| `uv run mypy app` | Success, 20 files |
| `uv run pytest -q` | **15 passed** |
| TestClient `GET /health/ready` | **200** `{ffmpeg, ffprobe, deno, storage, job_manager: true}` — no `redis` |

## Critical

None.

## High (fixed during this phase)

| ID | Finding | Fix |
| --- | --- | --- |
| H8 | Redis in ready check, Celery deps, Compose | Removed; ready checks binaries + storage + job manager |
| H9 | `create(**fields)` could overwrite `job_id` / `session_id` | Server fields applied last; test added |

## Medium

| ID | Finding |
| --- | --- |
| M1 | `infrastructure/Caddyfile` remains (Phase 15). Unused. |
| M2 | CORS `allow_headers` is an allowlist; extra browser headers may need expansion in Phase 5. |
| M3 | `scan_orphans` deletes **all** job dirs on every process start (correct for in-memory, surprising if you expected files to survive). |
| M4 | Starlette TestClient deprecation warning (`httpx2`). |
| M5 | Suggested `frontend/src/{features,hooks,...}` folders are not all present yet (Phase 8). |

## Low

| ID | Finding |
| --- | --- |
| L1 | Job HTTP API is not implemented (Phase 5) — interfaces only, as specified. |
| L2 | shadcn/ui not initialized (Phase 8). |

## Acceptance criteria

| Criterion | Status |
| --- | --- |
| Frontend starts on Windows 11 without Docker | **Met** (existing Next 16.5.3; not re-built this phase) |
| Backend starts in a venv without Docker | **Met** |
| FFmpeg, FFprobe, Deno on PATH | **Met** (ready 200) |
| Health ready does not check Redis | **Met** |
| Env vars validated | **Met** (`extra=forbid`, pytest) |
| No Docker, Redis, Celery, PostgreSQL required | **Met** |
| In-memory job interfaces | **Met** |
| No secrets committed | **Met** (`.env` gitignored) |

## Fake or incomplete?

Job processing, playlist extract, SSE, ZIP are **not** Phase 1. Interfaces are real in-memory stores, not mocked HTTP. Restart cannot resurrect jobs (tested via two manager instances).
