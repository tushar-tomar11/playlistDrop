# Edge-Case Test Matrix (Phase 12)

Every failure produces a structured JSON `error` payload (`code`, `message`, `retryable`, `request_id`), preserves consistent job state, cleans up temporary files, and avoids leaking internal paths or secrets.

## Playlist Edge Cases

| Case | Expected Behavior | Automated Coverage |
| --- | --- | --- |
| Invalid URL / bad scheme | 400 `INVALID_URL` | `test_url_validation.py`, `test_api.py` |
| Unsupported domain / SSRF / IP / localhost | 400 `UNSUPPORTED_SOURCE` | `test_url_validation.py`, `test_security.py` |
| Missing playlist identifier | 400 `INVALID_URL` | `test_url_validation.py` |
| Dynamic mix (`RD*`, `LL`, `WL`) | 400 `UNSUPPORTED_PLAYLIST_TYPE` | `test_url_validation.py` |
| Deleted / not-found playlist | 400 `PLAYLIST_NOT_FOUND` | `test_playlist_extractor.py` |
| Private playlist | 400 `PLAYLIST_UNAVAILABLE` | `test_playlist_extractor.py` |
| Empty playlist | 400 `PLAYLIST_EMPTY` | `test_edge_cases.py` |
| Single-track / missing metadata / unknown durations | Succeeds with `UNKNOWN_DURATIONS` warning | `test_edge_cases.py` |
| Unlisted public playlist | Succeeds with `playlist_type="unlisted_public"` | `test_edge_cases.py` |
| Unavailable tracks mixed in | Marked `unavailable`, `UNAVAILABLE_TRACKS` warning | `test_edge_cases.py` |
| Duplicate video IDs in playlist | Distinct positional `entry_id` per entry | `test_edge_cases.py` |
| Playlist exceeding track limit | 400 `PLAYLIST_TOO_LARGE` | `test_edge_cases.py` |
| Selected track or total duration > limit | 400 `TRACK_TOO_LONG` / `PLAYLIST_DURATION_EXCEEDED` | `test_edge_cases.py` |

## Media Edge Cases

| Case | Expected Behavior | Automated Coverage |
| --- | --- | --- |
| Unsupported format / invalid quality | 400 `UNSUPPORTED_FORMAT` / `INVALID_FORMAT_QUALITY` | `test_media.py` |
| Zero-byte source file | Track fails `VERIFICATION_FAILED`, temp cleaned | `test_edge_cases.py` |
| Corrupt source file / missing audio stream | Track fails `CONVERSION_FAILED` / `VERIFICATION_FAILED` | `test_edge_cases.py`, `test_media.py` |
| Unexpectedly long probed duration | Track fails `TRACK_TOO_LONG`, partial deleted | `test_edge_cases.py` |
| Output exceeds job quota | Track fails `STORAGE_QUOTA`, partial deleted | `test_performance.py` |
| Unicode / reserved Windows / duplicate filenames | Sanitized safely, ASCII fallback header + UTF-8 `filename*` | `test_edge_cases.py`, `test_archive.py` |

## User Interaction Edge Cases

| Case | Expected Behavior | Automated Coverage |
| --- | --- | --- |
| Double-clicking Start Download | `Idempotency-Key` returns existing job (202) | `test_api.py` |
| No tracks selected | 400 `VALIDATION_FAILED` + UI button disabled | `test_api.py`, `components.test.tsx` |
| Browser refresh during processing | `sessionStorage` job id recovers via `GET /jobs/{id}` | `test_e2e_scenarios.py`, `lib.test.ts` |
| SSE disconnect / fallback | `request.is_disconnected()` releases slot; UI falls back to polling | `test_api.py`, `components.test.tsx` |
| Cancel before/during processing/packaging | Transitions to `CANCELLED`, deletes storage | `test_job_runner.py`, `test_e2e_scenarios.py` |
| Repeated retries | Enforces `MAX_JOB_RETRIES` -> 409 `RETRY_LIMIT_EXCEEDED` | `test_edge_cases.py` |
| `DELETE /api/v1/jobs/{job_id}` | 204 deletes storage; 409 if download inflight | `test_edge_cases.py` |
| Expired archive / download during cleanup | Expired -> 404; inflight download & lease protected from sweep | `test_edge_cases.py`, `test_archive.py` |

## Infrastructure Edge Cases

| Case | Expected Behavior | Automated Coverage |
| --- | --- | --- |
| FFmpeg / FFprobe / Deno unavailable | `/health/ready` returns 503 with boolean checks | `test_edge_cases.py`, `test_health.py` |
| Queue saturated | 503 `QUEUE_SATURATED`, idempotency cleared / retry state rolled back | `test_edge_cases.py`, `test_e2e_scenarios.py` |
| Backend process restart | In-memory jobs cleared; startup `scan_orphans()` removes leftover dirs | `test_performance.py` |
| Worker exception during track | Isolated to track/job `FAILED`; API remains healthy | `test_e2e_scenarios.py` |
