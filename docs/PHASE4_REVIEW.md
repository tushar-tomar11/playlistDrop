# Independent review — Phase 4 in-process jobs

Compared `MASTER_PROMPT.md` Phase 4 to `JobManager`, `QueueManager`, `JobRunner`, and tests.

## Verdict

Phase 4 **acceptance criteria are met** for the in-process runner. HTTP job routes remain Phase 5. ZIP remains Phase 7 (states PACKAGING/COMPLETED only).

## Tests executed

`ruff`, `mypy`, `pytest -q` → **54 passed**.

## High (checked)

| Topic | Result |
| --- | --- |
| Work off the event loop | `BoundedQueueManager` ThreadPoolExecutor + per-job track semaphore |
| Failed track isolation | `test_job_processes_local_tracks_and_isolates_failure` |
| Invalid transitions | Existing JobManager tests |
| Restart | In-memory jobs gone across manager instances (Phase 1); disk orphans scanned at runtime start |
| Cancel | `request_cancel` before submit rejected; in-flight cancel checked per track |
| User URL in download | Runner downloads only `source_video_id` via `canonicalize_watch_url` |

## Medium

| ID | Finding |
| --- | --- |
| M1 | In-flight cancel does not kill FFmpeg until the current track function returns (checkpoint, not SIGKILL of the track thread). |
| M2 | Duplicate `submit` of the same job_id is rejected by the queue, not by HTTP idempotency (Phase 5). |
| M3 | No periodic heartbeat loop yet (heartbeats on track start only). |

## Acceptance criteria

| Criterion | Status |
| --- | --- |
| HTTP stays responsive | Met by design (no yt-dlp on asyncio); API not in this phase |
| Jobs async | Met |
| Concurrency bounded | Met |
| Duplicate submit safe | Met at queue layer |
| Executor failure isolated | Met |
| Restart: files cleaned, memory gone | Met (startup scan + in-memory) |
| Cancellation | Met for pre-submit; checkpoint during run |
| Consistent state | Met for COMPLETED / PARTIAL / FAILED |
