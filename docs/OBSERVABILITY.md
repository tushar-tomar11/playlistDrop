# Observability & Maintenance (Phase 16)

## Structured Logging

The backend configures JSON-line structured logging (`app/core/logging_config.py`) on the `app` logger hierarchy.

Included fields (when applicable):
- `timestamp` (UTC ISO-8601), `level`, `logger`, `message`
- `request_id`, `method`, `path`, `status_code`, `duration_ms`
- `job_id`, `track_entry_id`, `stage`, `error_code`, `retry_count`

Excluded / Redacted:
- Session cookies (`pd_session`), `Authorization` headers, secret tokens, passwords.
- Full query-bearing URLs (`[redacted-url]`).

## Metrics (`GET /health/metrics`)

In-memory bounded `MetricsRegistry` (`app/core/metrics.py`) exposes non-sensitive numeric counters, gauges, and latency summaries (p50/p95/avg/max over a bounded ring buffer):
- **API:** `api_requests_2xx`, `api_requests_4xx`, `api_requests_5xx`, `api_errors_total`, `latencies.api`
- **Extraction:** `playlist_extractions_total`, `playlist_extractions_succeeded`, `playlist_extractions_failed`, `playlist_cache_hits`, `source_rate_limited_total`, `latencies.playlist_extraction`
- **Jobs & Tracks:** `jobs_created_total`, `jobs_completed_total`, `jobs_partially_completed_total`, `jobs_failed_total`, `jobs_cancelled_total`, `tracks_completed_total`, `tracks_failed_total`, `conversion_failures_total`, `latencies.queue_wait`
- **Storage & Archives:** `archives_created_total`, `archive_bytes_total`, `cleanup_failures_total`, `gauges.storage_used_bytes`, `gauges.storage_quota_bytes`, `gauges.disk_free_bytes`, `gauges.max_archive_bytes`
- **Workers & Process:** `gauges.queue_depth`, `gauges.active_workers`, `gauges.process_rss_bytes`, `uptime_seconds`

## Recommended Alert Thresholds

| Condition | Threshold | Action |
| --- | --- | --- |
| High disk usage | `storage_used_bytes / storage_quota_bytes > 0.85` or `disk_free_bytes < 1 GiB` | Inspect `storage/jobs`, trigger cleanup, reduce retention TTL |
| Readiness failure | `GET /health/ready` returns `503` for > 60 s | Verify `ffmpeg`, `ffprobe`, `deno`, and storage permissions |
| Queue saturation | `503 QUEUE_SATURATED` or `queue_depth >= capacity` sustained > 2 min | Check stuck tracks or raise `MAX_CONCURRENT_JOBS` if host permits |
| High failure rate | `jobs_failed_total / jobs_created_total > 0.25` over 15 min | Check `yt-dlp` compatibility or upstream rate limits |
| Cleanup failures | `cleanup_failures_total > 0` | Check filesystem permissions / antivirus locks on Windows |
| Source rate limiting | `source_rate_limited_total` spiking | Back off extraction rate limits (`RATE_LIMIT_RESOLVE_PER_MINUTE`) |

## Dependency Maintenance (`yt-dlp`, FFmpeg, Deno)

1. Pin ranges in `backend/pyproject.toml` and lock exact versions in `backend/uv.lock` and `frontend/package-lock.json`.
2. Before upgrading `yt-dlp`: run `uv run ruff check app tests && uv run mypy app && uv run pytest` locally and verify opt-in authorized-source smoke test.
3. Run `uvx pip-audit` (backend) and `npm audit --audit-level=high` (frontend) via CI on every PR and weekly schedule.
4. Rollback: restore previous `uv.lock` / `package-lock.json` from git and re-run `uv sync` / `npm ci`.
