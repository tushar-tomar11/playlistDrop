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

## Same-site API proxy on Vercel (Safari / strict cookie blocking)

When the browser calls the Render backend directly, the `pd_session` cookie is a third-party cookie, and Safari (and other strict browsers) may drop it. Route the API through the Vercel origin instead:

1. In the Vercel project `playlistdrop`, set `BACKEND_ORIGIN` = `https://<your-backend-domain>` (no trailing slash) and `NEXT_PUBLIC_USE_API_PROXY` = `true` for Production and Preview.
2. Redeploy the frontend. `next.config.ts` then rewrites `/api/v1/*` to the backend, and the frontend calls `/api/v1/*` on its own origin, so the cookie is first-party.
3. Check `https://playlistdrop-livid.vercel.app/api/v1/session` returns `200` and sets `pd_session`.

Leave `NEXT_PUBLIC_USE_API_PROXY` unset for local development, where the frontend calls `NEXT_PUBLIC_API_URL` directly.

## YouTube bot checks on Render (cookies / PO token)

YouTube often answers datacenter IPs (including Render) with "Sign in to confirm you're not a bot" or HTTP 429. The backend reports this as `SOURCE_RATE_LIMITED`. Optional yt-dlp authentication can get past it:

**Option A: cookies file (recommended)**

1. In a private/incognito browser window, sign in to a YouTube account (use a secondary account, not your main one), open `https://www.youtube.com/robots.txt`, then export cookies for youtube.com in Netscape `cookies.txt` format with a "Get cookies.txt" style browser extension. Close the private window without signing out, otherwise the exported cookies are invalidated.
2. In Render, open `playlistdrop-backend` > **Environment** > **Secret Files** > **Add Secret File**. Set **Filename** to `youtube-cookies.txt` and paste the file contents. Render mounts it at `/etc/secrets/youtube-cookies.txt`.
3. On the same page, add the environment variable `YTDLP_COOKIES_FILE` = `/etc/secrets/youtube-cookies.txt` and save. Render redeploys; then retry a download.

**Option B: PO token**

Set `YTDLP_PO_TOKEN` to a PO token such as `web+<token>` or `mweb+<token>`. PO tokens expire, so cookies are usually easier to maintain.

Both options are off when unset. If the cookies path is missing, a directory, or a symlink, the `--cookies` flag is skipped. Cookie contents and PO token values are never logged. Treat `cookies.txt` like a password: never commit it.

## Notes

- Storage is ephemeral. Downloads disappear on redeploy or restart, which matches the short file-expiration window.
- Free Render instances sleep when idle; the first request after sleep is slow and in-memory jobs are lost.
- YouTube may block datacenter IPs. If tracks fail in production with bot-check errors, that is a source restriction, not a container problem.

### Option C: Bundled bgutil PO-token provider + optional residential proxy

The backend Docker image bundles the lightweight Deno `bgutil-ytdlp-pot-provider` HTTP server (`127.0.0.1:4416`) via `backend/start.sh` and sets `YTDLP_POT_PROVIDER_URL=http://127.0.0.1:4416` automatically when it starts. If YouTube still blocks a shared datacenter IP, set `YTDLP_PROXY` (e.g. `http://user:pass@host:port` or `socks5://...`); proxy URLs and credentials are never logged.

### Direct signed ZIP downloads (`PUBLIC_BACKEND_URL`)

Set `PUBLIC_BACKEND_URL=https://playlistdrop-backend.onrender.com` on the backend so completed jobs include a short-lived HMAC-signed `archive_download_url` (`dl_token`, valid 10 minutes). This streams large ZIP archives directly from the backend without hitting Vercel's proxy timeout or Safari third-party cookie blocking.

## Alternative $0 host: Hugging Face Spaces (Docker, 16 GB RAM)

If you want more RAM than Render's 512 MB free tier at $0/month, create a Docker Space on Hugging Face Spaces (2 vCPU, 16 GB RAM, 48-hour idle sleep) pointing to `backend/Dockerfile`, set `PORT=7860` (or let HF inject it), `FRONTEND_URL`, `PUBLIC_BACKEND_URL`, `SESSION_COOKIE_SAMESITE=none`, and point Vercel's `BACKEND_ORIGIN` at the Space URL.
