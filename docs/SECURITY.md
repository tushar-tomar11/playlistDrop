# Security, privacy, and compliance

## 1. Threat model (STRIDE-oriented)

| Threat | Example | Primary controls |
| --- | --- | --- |
| SSRF | URL `http://169.254.169.254/` or redirect to Redis | HTTPS allowlist, no IP hosts, redirect host checks, no user URL passed unchecked to yt-dlp |
| Command injection | Title `; rm -rf` in FFmpeg args | Never `shell=True`; argv arrays; FFmpeg flags from allowlist only |
| Path traversal | `../../Windows/system.ini` titles | Internal IDs on disk; sanitized ZIP names; reject `..`, reserved Windows names |
| XSS | SVG/HTML in titles rendered in UI | React text encoding; CSP; sanitize download filenames in headers |
| CSRF | Cross-site `POST /jobs` | SameSite cookies; custom header; CSRF token if cross-origin |
| IDOR | Guess job UUID, steal ZIP | Session binding; 403/404; unguessable IDs still not sufficient alone |
| DoS / exhaustion | 10k jobs, huge playlists, SSE floods | Rate limits, quotas, queue caps, body limits, track/duration/byte caps |
| Malicious metadata | Huge artwork, nested zip names | Size caps on embeds; filename sanitization |
| Unsafe redirects | Playlist URL → file:// | Redirect allowlist |
| Session hijacking | XSS steals cookie | HttpOnly; Secure; short TTL; no token in localStorage |
| Queue flooding | Idempotency missing | Session-scoped Idempotency-Key + per-session 1 active job |
| Cache leak | Global playlist cache | Per-session `playlist_ref` only |
| Event-loop DoS | Sync yt-dlp in handler | Bounded thread/process pool, 2-at-a-time |
| Client URL swap | Job body includes playlist URL | Executor uses stored snapshot URL only |
| Dependency risk | yt-dlp / Next advisories | Pin, CI audit, no blind prod upgrades |
| Supply chain | Unpinned `latest` images | Pin versions; image digests only in Phase 15 |
| In-memory DoS | Unbounded session/rate-limit maps | Caps + TTL sweep (ARCHITECTURE §17) |
| XFF spoof | Client sends `X-Forwarded-For` | Ignore forwarded IPs in MVP |

## 2. Backend controls (required)

- Allowlisted hosts and schemes only.
- Block loopback, RFC1918, link-local, IPv6 unique-local, metadata IPs even if they appear after DNS.
- Subprocess: `yt-dlp` and `ffmpeg` via argument lists. Users cannot pass extractor or FFmpeg arguments.
- Non-root / least-privilege when Docker is added later. MVP: do not run the API as Administrator; restrict the storage directory ACL where practical.
- Resource limits: executor concurrency, disk quotas, timeouts (no Compose/K8s in MVP).
- Secure random IDs (`secrets.token_urlsafe`).
- Expiring download credentials.
- No Redis in MVP (nothing to publish). Production-readiness: Redis internal-only.
- Request body limits; max URL length; max `entry_ids` array length = job cap.
- Do not log cookies, tokens, or full query strings that may contain secrets.
- Trusted proxy config: **MVP has no proxy — ignore `X-Forwarded-For` / `X-Real-IP`.** Only honor forwarded IP headers in production-readiness from a known reverse proxy.

## 3. Rate limiting

In-memory token bucket (thread-safe). Dimensions:

- Playlist resolve per IP and per session
- Job create per IP and per session
- Active jobs per session (1)
- File delivery per session
- Concurrent SSE per session
- Global queue capacity

`429` with `Retry-After`. Limits are config, not hardcoded magic in handlers.

## 4. Privacy

- Store: session id, job snapshots, rate-limit keys, temp files.
- Do not store: accounts, payment data, source cookies, playlist history (unless a future opt-in feature).
- Delete media on expiry, cancel, delete, failed cleanup paths.
- Privacy policy and terms pages in the UI (Phase 10).
- Abuse report contact in footer (Phase 10).

Retention (initial): completed files 30 minutes; failed/cancelled 15 minutes; quarantine 15 minutes; download lease 10+10 minutes; sessions 24h sliding or until last job expiry + 30 minutes, whichever is sooner (implement in Phase 5).

## 5. Copyright and platform terms

**Verified by fetching** [YouTube Terms of Service](https://www.youtube.com/t/terms) on 25 Dec 2026. The page identified the terms as dated **5 January 2022** (English courtesy translation). Permissions and Restrictions include:

- No accessing, reproducing, **downloading**, distributing, etc. of Content except (a) as specifically permitted by the Service, (b) with prior written permission from YouTube and rights holders, or (c) as permitted by applicable law.
- No circumventing security or copy-restriction features.
- No automated access (robots/scrapers) except search engines per robots.txt, prior written permission, or applicable law.

A user checkbox does not satisfy (a) or (b). Applicable-law exceptions (if any) are a legal question, not an engineering toggle.

Engineering rules:

- No DRM circumvention.
- No user-cookie import.
- Stop on source denial.
- Document this limitation in the product UI.
- **Do not deploy publicly** until a compliance review you commission says otherwise.

This project can still be developed as a local/self-hosted processor for media the operator is legally allowed to handle, using **local fixtures** as the default test source.

## 6. Secrets handling

- `.env` local only; `.env.example` without secrets (Phase 1).
- Never bake secrets in images or Git.
- Redis password only if Redis is introduced in production-readiness.

## 7. Security test obligations (Phase 10/13)

- IDOR attempts on jobs/files
- SSRF URL battery
- Path-traversal titles
- CSRF on mutating routes
- Rate-limit enforcement
- Cookie flags
- No stack traces on 500s
- Dependency scan (`pip-audit` / `npm audit`) — tools chosen in Phase 14 after verifying current CLI docs

## 8. Phase 10 implementation notes

- API sets `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, and `default-src 'none'` CSP on `/api` and `/health`.
- Next.js sets the same clickjacking/MIME headers on HTML routes.
- File downloads are rate-limited per client socket IP (`download` dimension). `X-Forwarded-For` is ignored.
- `/abuse` documents that there is no public multi-tenant abuse inbox; the operator of a self-hosted instance is the contact.
- Privacy and terms pages exist in the app. Public launch still requires a separate legal review (ADR-014).

## 9. Residual risk

yt-dlp is an adversarial-maintenance dependency. YouTube changes break extraction without a product bug. Treat extractor failure as expected. Never “fix” breakage by adding login, cookies, or restriction bypass.
