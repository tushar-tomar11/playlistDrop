# Deployment and environment

## 1. What was actually verified (25 Dec 2026)

Updated 25 Dec 2026. Host Node, Python 3.12 via uv, FFmpeg 9.1 and Deno 2.9.10 are verified. Docker/WSL remain unhealthy and are **not required** for the MVP. Compose, Redis and in-container binaries are out of scope until Phase 15.

| Tool | Result |
| --- | --- |
| OS | Windows NT 10.0.26300 |
| Node | v26.13.0 (`C:\Program Files\nodejs\node.exe`) |
| npm | 11.17.0 |
| pnpm | Broken global install (`pnpm.cjs` MODULE_NOT_FOUND); npm reports pnpm@12.2.1 |
| Python | 3.14.6 only (`C:\Python314\python.exe`). `py -0p` shows 3.14 only |
| python3 | Windows Store alias, not a real interpreter |
| uv | 0.12.0 |
| pip | 26.1.2 (on 3.14) |
| Git | 2.54.0.windows.1; **this folder is not a git repo** |
| Docker | 29.8.1; Compose v5.5.1; Docker Desktop process **not running** |
| FFmpeg / FFprobe | Not on PATH |
| Deno | Not on PATH |
| Redis | Not on PATH |
| gh / origin | Not installed |
| winget | Python.Python.3.12 **3.12.10** available, not installed |
| winget | DenoLand.Deno **2.9.10** available, not installed |
| winget | Gyan.FFmpeg **9.1** (and BtbN builds) available, not installed |
| Hardware | i5-1335U 12 threads, 15.7 GB RAM, C: 230.8 GB free |

## 2. Development strategy (MVP)

**Canonical:** native Windows 11 (or Linux host) with:

- Python **3.12 virtual environment** for FastAPI
- `npm` for Next.js (pnpm is broken on this host)
- Host **FFmpeg / FFprobe / Deno** on PATH
- **One** Uvicorn process (`workers=1`)
- Local temp storage under a configured directory
- CORS between `http://127.0.0.1:3000` and `http://127.0.0.1:8000`

**Do not** install or configure Docker, Compose, Redis, Celery or PostgreSQL for the MVP.

**In-memory jobs cannot survive backend restarts.** Operators and the UI must treat a restarted API as an empty job store.

## 3. Windows setup

1. Do not start Docker Desktop for this project unless Phase 15 is approved.
2. `winget install Python.Python.3.12 DenoLand.Deno Gyan.FFmpeg` (FFmpeg/Deno already on this host).
3. Use npm, not pnpm.
4. Create/activate a 3.12 venv in `backend/` (`python -m venv` or `uv`).
5. `git init` only if you ask for it.

## 4. Linux host setup (optional, still no Docker)

- Python 3.12 venv + lockfile
- Distro FFmpeg/FFprobe + Deno
- Same two-process layout as Windows
- Docker images and Redis belong to **Phase 15**

## 5. Configuration surface

Application environment, frontend URL, backend URL, temp path, max playlist size, max track duration, max job duration, max concurrent jobs, max concurrent track downloads, max job storage, max global storage, file expiration, allowed origins, rate limits, log level, executor timeouts.

**No Redis URL in the MVP.** Validated at API startup (pydantic-settings). Missing/invalid config **fails start**.

## 6. Production sketch (Phase 15 only, not now)

| Piece | Candidate | Constraint |
| --- | --- | --- |
| Frontend | Next behind Caddy/Nginx | Vercel only after a new ADR; never stream ZIPs through serverless |
| API + optional workers | Docker on a VPS | Implement existing JobManager/QueueManager |
| Redis | Private network + password | Never public; durable job state |
| Storage | Persistent volume or object storage | Same Storage protocol |
| TLS | Caddy or Nginx | SSE `proxy_buffering off` / equivalent |
| CI | GitHub Actions | MVP CI must stay Docker-free |

Free-tier PaaS is assumed **unsuitable** for sustained yt-dlp + FFmpeg. Do not deploy publicly without approval and compliance review.

## 7. Rollback (to document in Phase 15)

Previous image, previous env, drain workers, disable job creation. MVP rollback is process restart (jobs already gone).

## 8. Cross-platform notes

- Filenames: Windows reserved names and `<>:"/\|?*` must be sanitized because users unzip on Windows.
- Line endings: `.gitattributes`.
- Path separators: `pathlib` only.
- Deno/FFmpeg: **required on the host PATH** for the MVP.
