# Deploy the PlaylistDrop backend

The Next.js frontend is on Vercel: https://playlistdrop-livid.vercel.app

The FastAPI backend cannot run on Vercel. It needs a long-lived process with `ffmpeg`, `ffprobe`, and `deno`, and it keeps job state in memory. Host it on Render or Railway with `backend/Dockerfile`.

The backend must run as **one instance with one worker**. Job state lives in memory, so a second worker or instance would not see jobs created by the first.

## Environment variables

| Variable | Production value |
| --- | --- |
| `APP_ENV` | `production` |
| `FRONTEND_URL` | `https://playlistdrop-livid.vercel.app` (or your custom frontend domain) |
| `ALLOWED_ORIGINS` | Same origin as `FRONTEND_URL`. `FRONTEND_URL` is also allowed automatically. |
| `SESSION_COOKIE_SAMESITE` | `none` — the Vercel site and the backend are different sites, so the `pd_session` cookie must be `SameSite=None; Secure` |
| `STORAGE_PATH` | `/tmp/playlistdrop-storage` (`STORAGE_ROOT` works as an alias) |
| `MAX_PLAYLIST_SIZE` | `150` |

Leave `SESSION_COOKIE_SAMESITE` unset (default `lax`) for local development on `http://127.0.0.1`.

`PORT` is provided by Render and Railway. The container listens on `0.0.0.0:${PORT:-8000}`.

## Render

1. Push this repo to GitHub. In Render choose **New > Blueprint**, select `tushar-tomar11/playlistDrop`, and apply `render.yaml`. It builds `backend/Dockerfile` and sets the variables above.
2. Wait for the deploy, then open `https://<your-service>.onrender.com/health/ready`. It should return `200` with `ffmpeg`, `ffprobe`, `deno`, `storage`, and `job_manager` ready.
3. Copy the service URL and connect it to Vercel (below).

Manual alternative: **New > Web Service**, runtime **Docker**, root directory `backend`, Dockerfile `./Dockerfile`, health check path `/health/ready`, then add the variables above.

## Railway

1. Create a new project from the GitHub repo `tushar-tomar11/playlistDrop`. In the service settings set **Root Directory** to `backend` so `backend/railway.toml` and `backend/Dockerfile` are used.
2. Add the environment variables from the table above, generate a public domain (Settings > Networking), and deploy. Railway checks `/health/ready`.
3. Open `https://<your-domain>/health/ready` and confirm `200`, then connect it to Vercel.

## Connect the backend to Vercel

1. In the Vercel project `playlistdrop`, open **Settings > Environment Variables**.
2. Add `NEXT_PUBLIC_API_URL` = `https://<your-backend-domain>` (no trailing slash) for Production, and Preview if you want previews to work.
3. Redeploy the frontend. `NEXT_PUBLIC_*` values are baked in at build time, so a redeploy is required.
4. On the backend, `FRONTEND_URL` and `ALLOWED_ORIGINS` must match the exact frontend origin the browser uses (scheme + host, no trailing slash). If you add a custom frontend domain, update both and redeploy the backend.

The frontend already sends `credentials: "include"` and opens job event streams with `withCredentials`, so the cross-site session cookie works once `SESSION_COOKIE_SAMESITE=none` is set.

## Notes

- Storage is ephemeral. Downloads disappear on redeploy or restart, which matches the short file-expiration window.
- Free Render instances sleep when idle; the first request after sleep is slow and in-memory jobs are lost.
- YouTube may block datacenter IPs. If tracks fail in production with bot-check errors, that is a source restriction, not a container problem.
