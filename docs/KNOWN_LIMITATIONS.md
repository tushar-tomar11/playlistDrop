# Known limitations

## Honest product limits

- **Not every playlist can be processed.** Private, age-restricted, region-restricted, paid, login-gated, DRM, and generator/radio mixes are refused or partially empty.
- **Unlisted ≠ authorized.** Unlisted playlists may still be extractable without cookies; the app must not imply that is permission to download.
- **Metadata is incomplete** often (no artist, duration, thumbs). The UI must tolerate nulls.
- **Duplicates** are two playlist rows, not one.
- **Quality is capped by the source.** 320 kbps MP3 of a 128 kbps source is still 128 kbps of information plus transcode loss.
- **Flat playlist extraction often omits duration** (and almost always omits it for private/deleted rows). Size estimates and the 4-hour playlist cap at preview time may be incomplete; **hard duration/byte limits run during processing**.
- **Estimates are estimates.** Unknown durations and original/video sizes may show ranges or “unknown”.
- **MVP is same-origin / self-hosted.** A public Vercel+API cookie design is not specified and would be a new ADR.
- **Global storage 8 GB** can still fill if cleanup lags; cleanup-task failure is an alert condition (Phase 16).
- **Progress may be indeterminate** when content-length is missing. No fake percent.
- **ETA is omitted** unless the executor has a reliable basis.
- **50 tracks / 1 GB / 30 minute retention** are initial caps, not “unlimited playlist” marketing.
- **yt-dlp breaks without notice** when YouTube changes player JS. That is an operational fact. Fixes that require cookies, logins, or restriction bypass will not be implemented.
- **In-memory jobs cannot survive a backend restart.** This is accepted MVP behavior (ADR-026), not a defect.
- **Single Uvicorn process only.** `--workers` > 1 would split in-memory state.
- **Docker, Redis and Celery are out of MVP scope.** They are Phase 15. Celery remains unsupported on Windows if introduced later.
- Python **3.12.13** is available via `uv` in `backend/.venv`. System `python` remains 3.14.6.
- **FFmpeg 9.1 and Deno 2.9.10** are on the host PATH after winget install. They are not verified inside Compose.
- **pnpm is broken** on the host.
- **No application has been run.** There is no performance measurement of real extraction.
- **YouTube Terms restrict downloading and automated access.** A public multi-tenant downloader is not cleared. See SECURITY.md.
- **Single-video URLs** are deferred.
- **Video download** is deferred until audio is stable.
- **OPUS/WAV/FLAC** deferred.
- **S3, accounts, PWA, extra platforms** deferred.
- **Process restart always drops jobs** in the MVP (no Redis persistence).
- **Thumbnail hotlinking** may fail due to referrer policies; UI needs fallbacks.
- **ZIP names** are sanitized and may differ from playlist titles.
- **SSE** can be buffered by misconfigured proxies; polling is required fallback.
- **IPv6 / dual-stack SSRF** must be handled; easy to miss — listed as an implementation risk, not a completed control.
- **Capacity numbers are not load-tested.**

## Unsupported playlist types (detect and tell the user)

- YouTube Mix / radio / “Start radio” (`RD…` and similar)
- Watch Later, Liked videos, Library playlists that need login
- Membership-only or purchased content
- Playlists that exist only as infinite continuation without a stable finite list
- Non-YouTube hosts (Spotify, Apple Music, SoundCloud, etc.)

## Extraction caveats

- Deleted / private / blocked videos appear as unavailable entries.
- `truncated=true` when max entries hit; remaining items are not processed.
- Channel “Uploads” playlists can be huge → treated as over-size, not fully enumerated.
- Geographic availability of **this** host vs production VPS will differ; tests must not assume one region.

## What Phase 0 did **not** verify

- **Installing** the Python or Node graphs (only `uv pip compile` on Windows, not `import` / `next build`)
- Linux lockfile (`uvloop` and image binaries)
- Running yt-dlp against any URL
- Running FFmpeg
- Starting Docker or Redis (not required for MVP)
- `create-next-app` + `shadcn init` on this machine
- Any VPS
- Real YouTube rate-limit behavior
