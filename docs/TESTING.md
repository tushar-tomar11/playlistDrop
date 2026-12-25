# Testing strategy

## Principles

- Tests are written with the phase that introduces the code.
- Fixtures and mocks for CI; **live source tests are opt-in** (`RUN_LIVE_SOURCE_TESTS=1`) and never required to merge.
- Do not claim tests passed unless they were executed in that environment.
- Critical services need meaningful tests more than a vanity coverage percentage.

## Layers

| Layer | Tools (planned) | Notes |
| --- | --- | --- |
| Backend unit | Pytest | URL, state machines, sanitization, quotas, estimates |
| Backend integration | Pytest + in-memory JobManager | No Redis, no Docker, no Testcontainers in MVP |
| FFmpeg | Local fixtures | Tiny generated/sample files; not YouTube |
| Frontend unit | Vitest + Testing Library | Selection, format/quality matrix, estimates, errors |
| E2E | Playwright | Critical journeys against local Next + Uvicorn |
| Lint/types | Ruff, MyPy or equivalent, ESLint, `tsc` |
| Security | Dedicated tests in Phase 10 |
| Load | Phase 11, local fixtures only |

Versions of Vitest/Playwright will be pinned in Phase 1/8 when frontend is scaffolded. They are not installed today.

## Backend unit (Phase 2–7, 10)

- Job create rejects client-supplied URLs (only `playlist_ref`)
- Idempotency keys do not collide across sessions
- URL normalization and rejection battery
- Playlist type detection (including `RD` mixes)
- Metadata null handling
- Format/quality matrix
- Filename sanitization (Windows reserved, unicode, empty, `..`)
- CBR size estimate and unknown duration
- Job/track legal transitions
- Retry classification
- Expiration math
- Authz checks
- Quota reservation/release

## Backend integration

- Health endpoints
- Resolve validation errors
- Job 202 + in-memory JobManager state
- SSE sequence + terminal close
- Conversion of fixture WAV/MP3
- ZIP64 smoke (file count / size)
- Partial success + manifest
- Cancel during fake sleep stages
- Retry regenerate archive
- Worker kill → job not stuck forever
- Cleanup after expiry

## Frontend

- URL input and paste
- Preview, search, filter, select-all preserving selection
- Dynamic quality options
- Labeled estimates
- Loading/error/empty/expired
- SSE reconnect using mocked EventSource
- Completion, retry, download buttons (no fake success)

## E2E scenarios (MASTER_PROMPT Phase 13)

1. Valid playlist fixture → select all → MP3 → ZIP
2. Subset → individual files
3. Unavailable tracks → partial ZIP
4. Injected retryable failure → retry → new archive
5. Refresh mid-job → recover
6. Cancel → files gone or marked cancelled + cleaned
7. Expire → 403/404 + files deleted
8. Other session job → denied
9. Queue full → graceful error
10. Kill worker → recover or terminal fail, not infinite PROCESSING

Until yt-dlp is wired, “valid playlist” in E2E is a **stub extractor fixture**, not YouTube.

## Edge-case matrix

### Playlist

| Case | Expected |
| --- | --- |
| Empty / invalid / bad domain / no `list=` | `INVALID_URL` / `UNSUPPORTED_SOURCE` |
| Deleted | `PLAYLIST_NOT_FOUND` or `PLAYLIST_UNAVAILABLE` |
| Empty playlist | `PLAYLIST_EMPTY` |
| Single track | Success |
| Private | Unavailable / not found; no cookie prompt |
| Unlisted without auth | Best-effort; failure is structured |
| Dynamic/radio | `UNSUPPORTED_PLAYLIST_TYPE` |
| Unavailable entries | Listed, unselectable |
| Duplicates | Two rows, two `entry_id`s |
| Missing metadata | Nulls, still downloadable if available |
| Changed after extract | Job uses frozen entry list from resolve cache |
| Over max tracks | Truncate or `PLAYLIST_TOO_LARGE` (job still capped at 50) |
| Unknown durations | Counted; estimates partial |

### Media

Requested quality missing; bad codec; corrupt source; convert fail; timeouts; zero-byte; missing streams; oversized; over-duration; missing art; invalid tags; unicode/duplicate names.

### User

Double fetch; double start (idempotency); no selection; format change after create ignored; refresh; close tab (job continues); multi-tab; offline; cancel at each stage; retry storms; expired download; download vs cleanup race.

### Infrastructure

Missing FFmpeg/FFprobe/Deno; API/process restart (jobs must disappear); executor exception; disk full; EACCES; missing storage dir; queue full; DNS fail; source 429. Docker SIGTERM is Phase 15 only.

Every failure: structured internal error, safe user message, consistent state, temp cleanup, no internals leaked, retry only if retryable.

## Quality gates (Phase 13+)

Production frontend build, backend lint/types/tests, integration, critical E2E, vulnerability scan, no open critical bugs. Document skipped tests and why.
