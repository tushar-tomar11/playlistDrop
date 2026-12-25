# Product Requirements Document — PlaylistDrop

## 1. Vision

Users paste one supported playlist URL, choose tracks and output settings, and download a ZIP of authorized media instead of fetching items one by one.

Tagline: **One link. Every track.**

Primary headline: **Your entire playlist. One download.**

## 2. In-scope MVP

1. Anonymous use (no mandatory registration).
2. Validate and extract metadata for explicitly supported YouTube / YouTube Music playlists.
3. Display playlist title, artwork, duration, track count, per-track availability.
4. Select all, none, or a subset of available tracks.
5. Audio-first processing: original audio, MP3, M4A with validated quality options.
6. User confirmation of authorization before processing starts.
7. Asynchronous job processing (in-process bounded executor) with real progress (SSE + polling fallback). Jobs do not survive backend restarts.
8. Metadata embedding where source data exists (never invented).
9. ZIP of successful files plus a manifest; individual file download.
10. Partial success, retry of eligible failed tracks, cancellation.
11. Automatic expiry and deletion of temporary files.
12. Privacy-first: no permanent media storage, no unnecessary database, no ads.

Video containers (MP4 / WEBM / MKV) and extra audio formats (OPUS / WAV / FLAC) are specified but **sequenced after audio is stable**. They are not in the first processing milestone.

## 3. Out of scope (MVP)

- User accounts, history, or multi-playlist batching
- Docker, Redis, Celery, PostgreSQL, Kubernetes, microservices (production-readiness only)
- DRM circumvention, cookie/credential forwarding, proxy or account rotation
- Private, age-gated, region-locked, paid, or login-required content
- Arbitrary URL fetching (open yt-dlp proxy)
- Browser extension, PWA, desktop app
- Additional platforms (Spotify, SoundCloud, etc.)
- Public production launch without security, capacity, and compliance approval
- Vercel split-origin as a production topology (MVP is localhost Next + FastAPI; see ADR-017/026)

## 4. Primary user journey

1. Open site → paste URL → Fetch Playlist.
2. Backend allowlists, normalizes, and extracts metadata only (no media download).
3. UI shows playlist and tracks; unavailable items are visible and unselectable.
4. User selects tracks, media type, format, quality; sees labeled size estimate.
5. User confirms authorization → job accepted (`202`).
6. Real-time progress by stage and track.
7. ZIP and/or individual files become available until expiry.
8. Failed tracks can be retried when classified as retryable.
9. Files expire and are deleted.

## 5. Functional requirements

| ID | Requirement |
| --- | --- |
| F1 | Accept only allowlisted HTTPS playlist URLs; reject everything else before yt-dlp. |
| F2 | Normalize URLs; strip tracking parameters. |
| F3 | Return structured playlist and track metadata, preserving order and duplicate positions. |
| F4 | Bound extraction (timeout + max entries); never walk unbounded generators. |
| F5 | Classify playlist types; refuse dynamic mixes/radio with `UNSUPPORTED_PLAYLIST_TYPE`. |
| F6 | Count available vs unavailable vs truncated results; surface warnings. |
| F7 | Job and track state machines as specified in architecture. |
| F8 | Validate format/quality combinations on the server. |
| F9 | Do not claim upscaling; explain that transcoding cannot improve source quality. |
| F10 | Isolate storage per job; safe filenames; internal IDs on disk. |
| F11 | Stream archives and files; never load entire ZIP into RAM. |
| F12 | Bind jobs and files to anonymous sessions; job IDs are not credentials. |
| F13 | Rate-limit extraction, job creation, SSE, and downloads (in-memory limiter in MVP; Redis-capable interface). |
| F14 | Health: `GET /health/live` and `GET /health/ready`. |
| F15 | Structured errors with `code`, `message`, `retryable`, `request_id`. |

## 6. Non-functional requirements

| ID | Requirement |
| --- | --- |
| N1 | HTTP API stays responsive while the bounded executor processes media. |
| N2 | Memory and disk are bounded by quotas; preflight disk checks. |
| N3 | No fake progress or fabricated ETAs. |
| N4 | Mobile-first, accessible (keyboard, labels, reduced motion, contrast). |
| N5 | Dark and light themes. |
| N6 | Native Windows 11 development (venv + npm). Docker is production-readiness only. |
| N7 | Secrets never committed; stack traces never shown to users. |
| N8 | Tests written with implementation; phases not declared complete without executed tests. |
| N9 | Logs redacted; no cookies, tokens, or unnecessary full URLs. |
| N10 | Reproducible CI for the MVP (no Docker required). Docker + Redis + workers only before a **production** deploy (Phase 15). |

## 7. Supported sources (MVP)

Supported when publicly extractable **without** authentication:

- `https://www.youtube.com/playlist?list=…`
- `https://youtube.com/playlist?list=…`
- `https://music.youtube.com/playlist?list=…`
- Watch URLs that contain a valid `list=` playlist identifier, after normalization to the playlist URL
- Public playlists
- Unlisted playlists that yt-dlp can read without cookies (best-effort; may fail)

Not supported (detect and explain):

- Dynamic mixes / radio (`RD…` and similar generator playlists)
- Watch Later, Liked, private playlists, membership/paid content
- Age-restricted or region-restricted items
- URLs requiring user cookies, logins, or DRM
- Non-allowlisted hosts, `file://`, localhost, RFC1918, link-local, credentialed URLs, non-HTTPS
- Single-video URLs **as a first-class MVP feature** (optional future; watch URLs without `list=` are rejected)

## 8. Media and quality

Initial audio:

| Format | Quality options | Notes |
| --- | --- | --- |
| Original | Source codec/bitrate preserved | Remux/copy when possible; no unnecessary re-encode |
| MP3 | 128 / 192 / 256 / 320 kbps | CBR estimate uses duration × bitrate / 8 |
| M4A | original, or AAC 128 / 192 / 256 kbps | No 320 kbps option; server-validated |

Later (after audio pipeline is stable): OPUS, WAV, FLAC; video MP4/WEBM/MKV at max 360p–2160p.

Source quality cannot be improved. If requested quality is unavailable: inform the user and apply a documented fallback (next-lower available), never a silent higher claim.

## 9. Limits (initial engineering assumptions)

These are starting knobs, not proven capacity. They will be enforced in bytes and duration during processing, then benchmarked.

| Limit | Initial value |
| --- | --- |
| Tracks per job | 50 |
| Active tracks per job | 2 |
| Global active jobs per worker deployment | 2 |
| Active jobs per anonymous session | 1 |
| Max track duration | 20 minutes |
| Max known playlist duration | 4 hours |
| Max final output per job | 1 GB |
| Max temporary allocation per job | 3 GB |
| Global temp+completed storage | 8 GB |
| Completed file retention | 30 minutes |
| Download lease | 10 minutes, one 10-minute extension max |
| Extraction timeout | 25 seconds (off event loop; max 2 concurrent) |
| M4A quality | original, 128, 192, 256 kbps AAC |
| Quality fallback | next-lower available only; never up |

Example size: 100 tracks × 4 min × 320 kbps ≈ 960 MB audio; temp + archive copies can exceed 2–3×. MVP caps jobs at 50 tracks and 1 GB output.

## 10. Metadata

Embed only when present and supported: title, artist, album, track number, playlist title, artwork. Missing fields stay missing.

Track identity: **playlist entry ID** = stable unique ID per row (not source video ID alone), plus original position, so duplicates keep both rows.

## 11. Legal and authorized-use requirements

- User must confirm they are authorized to download selected content.
- UI must state that public accessibility is not authorization.
- No bypass of technical restrictions, DRM, rate limits, or access control.
- Stop when the source denies access.
- A confirmation checkbox is not a legal opinion. **Public launch is blocked** until a separate compliance review.

Reviewed source: [YouTube Terms of Service](https://www.youtube.com/t/terms) (page retrieved 25 Dec 2026; document dated 5 Jan 2022 on that URL) — Permissions and Restrictions prohibit downloading Content except as specifically permitted by the Service, with prior written permission, or as permitted by applicable law. Automated access is also restricted except limited cases.

## 12. Success definition (MVP)

A user can complete the journey in §4 for a supported authorized playlist, including partial success, retry, cancel, refresh recovery, expiry, and enforced limits, with automated tests and reproducible deployment artifacts. See `MASTER_PROMPT.md` Phase 17 definition of done.
