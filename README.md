# PlaylistDrop

**One link. Every track.**

Self-hosted playlist processing app (MVP complete: Phases 0–14, 16–17).

Source of product requirements: [`MASTER_PROMPT.md`](MASTER_PROMPT.md).

## Current status

**Architecture:** Native Windows 11 & Linux, Python 3.12 venv, FastAPI, Next.js App Router, bounded in-process executor, in-memory `JobManager`, local disk storage. No Docker, Redis, Celery, or PostgreSQL in the MVP (reserved for Phase 15).

| Item | Status |
| --- | --- |
| MVP Phases | **Complete** (Phases 0–14, 16–17; Phase 15 deferred by design) |
| Frontend | Next.js 16.5.3 App Router (strict TypeScript, ESLint, Vitest + RTL) |
| Backend | FastAPI, in-memory `JobManager`, bounded executor, structured JSON logging, `/health/metrics` |
| CI | `.github/workflows/ci.yml` (no Docker/Redis/Celery) |
| Secrets | `.env` is gitignored; only `.env.example` is committed |

## Quick start

### Windows PowerShell

Do **not** install Docker or Redis for the MVP.

Host tools:

```powershell
winget install --id Gyan.FFmpeg -e
winget install --id DenoLand.Deno -e
```

Setup and verify:

```powershell
Copy-Item .env.example .env
cd backend
uv python install 3.12
uv sync --python 3.12 --group dev
uv run ruff check app tests
uv run mypy app
uv run pytest
cd ..\frontend
npm install
npm run lint
npm run typecheck
npm test
npm run build
```

Run (two terminals; **one Uvicorn process only** — do not pass `--workers` > 1):

```powershell
# terminal 1
cd backend
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000

# terminal 2
cd frontend
npx next dev -H 127.0.0.1 -p 3000
```

- API live: `http://127.0.0.1:8000/health/live`
- API ready: `http://127.0.0.1:8000/health/ready`
- API metrics: `http://127.0.0.1:8000/health/metrics`
- UI: `http://127.0.0.1:3000/`

**Important MVP limit:** In-memory jobs and sessions do not survive backend restarts; leftover job directories are cleaned automatically on startup.

### Linux (venv, no Docker)

```bash
cp .env.example .env
cd backend && python3.12 -m venv .venv && source .venv/bin/activate && pip install -e ".[dev]" && pytest
cd ../frontend && npm install && npm test && npm run build
```

## Documentation

| Document | Purpose |
| --- | --- |
| [docs/PRD.md](docs/PRD.md) | Product requirements |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | System design |
| [docs/API_SPEC.md](docs/API_SPEC.md) | `/api/v1` contracts |
| [docs/CAPACITY_PLANNING.md](docs/CAPACITY_PLANNING.md) | Performance & capacity limits |
| [docs/EDGE_CASES.md](docs/EDGE_CASES.md) | Edge-case test matrix |
| [docs/OBSERVABILITY.md](docs/OBSERVABILITY.md) | Structured logging, metrics, alerts, maintenance |
| [docs/SECURITY.md](docs/SECURITY.md) | Threat model & controls |
| [docs/TESTING.md](docs/TESTING.md) | Test strategy |
| [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) | MVP limits |
| [docs/PROGRESS.md](docs/PROGRESS.md) | Phase progress log |
| [docs/FINAL_REVIEW.md](docs/FINAL_REVIEW.md) | Final MVP audit |

## Compliance

YouTube Terms restrict downloading and automated access except as the Service permits, with written permission, or as applicable law allows. This project is **self-hosted authorized-use**. Do not deploy publicly without a legal review. See [docs/SECURITY.md](docs/SECURITY.md).
