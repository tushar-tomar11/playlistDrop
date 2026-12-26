from __future__ import annotations

import logging
import threading
import time
from pathlib import Path

from app.core.config import Settings
from app.core.logging_config import log_event
from app.core.metrics import MetricsRegistry
from app.jobs.memory import InMemoryJobManager
from app.jobs.protocols import JobState, TrackState
from app.jobs.queue import BoundedQueueManager
from app.services.archive import package_job
from app.services.media_processor import MediaProcessor
from app.storage.local import LocalFilesystemStorage
from app.utils.errors import AppError

logger = logging.getLogger(__name__)


class JobRunner:
    def __init__(
        self,
        settings: Settings,
        jobs: InMemoryJobManager,
        queue: BoundedQueueManager,
        storage: LocalFilesystemStorage,
        processor: MediaProcessor,
        metrics: MetricsRegistry | None = None,
    ) -> None:
        self._settings = settings
        self._jobs = jobs
        self._queue = queue
        self._storage = storage
        self._processor = processor
        self._metrics = metrics
        self._track_sema = threading.BoundedSemaphore(settings.max_concurrent_track_downloads)

    def submit(self, job_id: str, local_sources: dict[str, Path] | None = None) -> bool:
        job = self._jobs.get(job_id)
        if job is None:
            return False
        state = str(job.get("state"))
        if state == JobState.CREATED.value:
            if self._jobs.transition(job_id, JobState.QUEUED) is None:
                return False
        elif state != JobState.QUEUED.value:
            return False
        return self._queue.submit(job_id, lambda: self._run(job_id, local_sources or {}))

    def _run(self, job_id: str, local_sources: dict[str, Path]) -> None:
        started = time.perf_counter()
        job = self._jobs.get(job_id)
        if job is None:
            return
        retry_count = _optional_int(job.get("retry_count")) or 0
        queued_at = job.get("queued_at")
        if self._metrics and isinstance(queued_at, (int, float)):
            self._metrics.record_queue_wait((time.time() - float(queued_at)) * 1000.0)
        try:
            gen = job.get("generation")
            generation = gen if isinstance(gen, int) else None
            self._jobs.transition(job_id, JobState.PREPARING, generation)
            if not self._storage.preflight(32 * 1024 * 1024):
                raise AppError("STORAGE_QUOTA")
            self._storage.prepare(job_id)
            self._jobs.transition(job_id, JobState.PROCESSING)
            tracks = job.get("tracks")
            if not isinstance(tracks, dict) or not tracks:
                self._jobs.transition(job_id, JobState.FAILED)
                if self._metrics:
                    self._metrics.inc("jobs_failed_total")
                return
            threads: list[threading.Thread] = []
            for entry_id in list(tracks.keys()):
                thread = threading.Thread(
                    target=self._one_track,
                    args=(job_id, str(entry_id), local_sources),
                    daemon=True,
                )
                threads.append(thread)
                thread.start()
            for thread in threads:
                thread.join()
            latest = self._jobs.get(job_id)
            if latest is None:
                return
            if latest.get("state") == JobState.CANCEL_REQUESTED.value:
                self._jobs.transition(job_id, JobState.CANCELLED)
                self._jobs.set_terminal_retention(job_id, JobState.CANCELLED)
                self._storage.delete_job(job_id)
                if self._metrics:
                    self._metrics.inc("jobs_cancelled_total")
                log_event(
                    logger,
                    logging.INFO,
                    "job cancelled",
                    job_id=job_id,
                    stage=JobState.CANCELLED.value,
                    duration_ms=round((time.perf_counter() - started) * 1000.0, 2),
                    retry_count=retry_count,
                )
                return
            track_rows = latest.get("tracks")
            states = []
            if isinstance(track_rows, dict):
                states = [
                    str(v.get("state"))
                    for v in track_rows.values()
                    if isinstance(v, dict)
                ]
            completed = any(s == TrackState.COMPLETED.value for s in states)
            failed = any(s == TrackState.FAILED.value for s in states)
            all_ok = bool(states) and all(s == TrackState.COMPLETED.value for s in states)
            self._storage.cleanup_temporary(job_id)
            if completed and (failed or not all_ok):
                self._package(job_id, JobState.PARTIALLY_COMPLETED, started, retry_count)
            elif all_ok:
                self._package(job_id, JobState.COMPLETED, started, retry_count)
            else:
                self._jobs.transition(job_id, JobState.FAILED)
                self._jobs.set_terminal_retention(job_id, JobState.FAILED)
                self._storage.cleanup_temporary(job_id)
                if self._metrics:
                    self._metrics.inc("jobs_failed_total")
                log_event(
                    logger,
                    logging.WARNING,
                    "job failed",
                    job_id=job_id,
                    stage=JobState.FAILED.value,
                    duration_ms=round((time.perf_counter() - started) * 1000.0, 2),
                    retry_count=retry_count,
                )
        except AppError as exc:
            log_event(
                logger,
                logging.INFO,
                "job failed with app error",
                job_id=job_id,
                stage=JobState.FAILED.value,
                error_code=exc.code,
                duration_ms=round((time.perf_counter() - started) * 1000.0, 2),
                retry_count=retry_count,
            )
            self._jobs.transition(job_id, JobState.FAILED)
            self._jobs.set_terminal_retention(job_id, JobState.FAILED)
            if self._metrics:
                self._metrics.inc("jobs_failed_total")
        except Exception:
            log_event(
                logger,
                logging.ERROR,
                "job crashed unexpectedly",
                job_id=job_id,
                stage=JobState.FAILED.value,
                duration_ms=round((time.perf_counter() - started) * 1000.0, 2),
                retry_count=retry_count,
            )
            self._jobs.transition(job_id, JobState.FAILED)
            self._jobs.set_terminal_retention(job_id, JobState.FAILED)
            if self._metrics:
                self._metrics.inc("jobs_failed_total")

    def _package(
        self, job_id: str, terminal: JobState, started: float, retry_count: int
    ) -> None:
        if self._finish_if_cancelled(job_id):
            return
        if self._jobs.transition(job_id, JobState.PACKAGING) is None:
            self._finish_if_cancelled(job_id)
            return
        job = self._jobs.get(job_id)
        if job is None:
            return
        try:
            archive_path = package_job(job, self._storage)
            if self._metrics and archive_path.is_file():
                self._metrics.record_archive(archive_path.stat().st_size)
        except Exception:
            log_event(
                logger,
                logging.ERROR,
                "packaging failed",
                job_id=job_id,
                stage=JobState.PACKAGING.value,
                retry_count=retry_count,
            )
            self._jobs.transition(job_id, JobState.FAILED)
            self._jobs.set_terminal_retention(job_id, JobState.FAILED)
            self._storage.invalidate_archive(job_id)
            if self._metrics:
                self._metrics.inc("jobs_failed_total")
            return
        if self._finish_if_cancelled(job_id):
            self._storage.invalidate_archive(job_id)
            return
        self._jobs.transition(job_id, terminal)
        self._jobs.set_terminal_retention(job_id, terminal)
        if self._metrics:
            if terminal == JobState.COMPLETED:
                self._metrics.inc("jobs_completed_total")
            else:
                self._metrics.inc("jobs_partially_completed_total")
        log_event(
            logger,
            logging.INFO,
            "job finished",
            job_id=job_id,
            stage=terminal.value,
            duration_ms=round((time.perf_counter() - started) * 1000.0, 2),
            retry_count=retry_count,
        )

    def _finish_if_cancelled(self, job_id: str) -> bool:
        job = self._jobs.get(job_id)
        if job is None or job.get("state") != JobState.CANCEL_REQUESTED.value:
            return False
        self._jobs.transition(job_id, JobState.CANCELLED)
        self._jobs.set_terminal_retention(job_id, JobState.CANCELLED)
        self._storage.delete_job(job_id)
        if self._metrics:
            self._metrics.inc("jobs_cancelled_total")
        return True

    def _one_track(self, job_id: str, entry_id: str, local_sources: dict[str, Path]) -> None:
        self._track_sema.acquire()
        track_started = time.perf_counter()
        try:
            job = self._jobs.get(job_id)
            if job is None or job.get("state") == JobState.CANCEL_REQUESTED.value:
                self._jobs.update_track(job_id, entry_id, state=TrackState.CANCELLED.value)
                return
            row = job.get("tracks")
            existing: dict[str, object] = {}
            if isinstance(row, dict) and isinstance(row.get(entry_id), dict):
                existing = dict(row[entry_id])
            if str(existing.get("state")) == TrackState.COMPLETED.value:
                path = Path(str(existing.get("path") or ""))
                if path.is_file() and not path.is_symlink():
                    return
            gen = job.get("generation")
            if isinstance(gen, int):
                self._jobs.heartbeat(job_id, gen)
            self._jobs.update_track(job_id, entry_id, state=TrackState.DOWNLOADING.value)
            source = local_sources.get(entry_id)
            meta = existing
            video_id = str(meta.get("source_video_id") or "")
            out = self._storage.job_dir(job_id) / "completed"
            fmt = str(job.get("format") or "mp3")
            quality = str(job.get("quality") or "192")
            if not self._storage.within_job_quota(job_id):
                raise AppError("STORAGE_QUOTA")
            if not self._storage.within_output_quota(job_id):
                raise AppError("STORAGE_QUOTA")
            if not self._storage.preflight(1024 * 1024):
                raise AppError("STORAGE_QUOTA")
            if source is None:
                if not video_id:
                    self._jobs.update_track(
                        job_id,
                        entry_id,
                        state=TrackState.FAILED.value,
                        error="DOWNLOAD_FAILED",
                    )
                    if self._metrics:
                        self._metrics.inc("tracks_failed_total")
                    return
                temp = self._storage.job_dir(job_id) / "temporary"
                source = self._processor.download_audio(video_id, temp)
            latest_before_conv = self._jobs.get(job_id)
            if (
                latest_before_conv is None
                or latest_before_conv.get("state") == JobState.CANCEL_REQUESTED.value
            ):
                self._jobs.update_track(job_id, entry_id, state=TrackState.CANCELLED.value)
                return
            self._jobs.update_track(job_id, entry_id, state=TrackState.CONVERTING.value)
            processed = self._processor.process_local_audio(
                source,
                entry_id=entry_id,
                output_dir=out,
                fmt=fmt,
                quality=quality,
                title=str(meta["title"]) if meta.get("title") else None,
                artist=str(meta["artist"]) if meta.get("artist") else None,
                album=str(job.get("playlist_title")) if job.get("playlist_title") else None,
                track_number=_optional_int(meta.get("position")),
            )
            if not self._storage.within_output_quota(job_id):
                processed.path.unlink(missing_ok=True)
                raise AppError("STORAGE_QUOTA")
            self._jobs.update_track(
                job_id,
                entry_id,
                state=TrackState.COMPLETED.value,
                size_bytes=processed.size_bytes,
                path=str(processed.path),
                error=None,
                error_message=None,
                error_retryable=False,
            )
            if self._metrics:
                self._metrics.inc("tracks_completed_total")
            log_event(
                logger,
                logging.INFO,
                "track completed",
                job_id=job_id,
                track_entry_id=entry_id,
                stage=TrackState.COMPLETED.value,
                duration_ms=round((time.perf_counter() - track_started) * 1000.0, 2),
            )
        except AppError as exc:
            self._jobs.update_track(
                job_id,
                entry_id,
                state=TrackState.FAILED.value,
                error=exc.code,
                error_message=exc.user_message,
                error_retryable=bool(exc.retryable),
            )
            if self._metrics:
                self._metrics.inc("tracks_failed_total")
                if exc.code in {"CONVERSION_FAILED", "VERIFICATION_FAILED"}:
                    self._metrics.inc("conversion_failures_total")
                if exc.code == "SOURCE_RATE_LIMITED":
                    self._metrics.inc("source_rate_limited_total")
            log_event(
                logger,
                logging.WARNING,
                "track failed",
                job_id=job_id,
                track_entry_id=entry_id,
                stage=TrackState.FAILED.value,
                error_code=exc.code,
                duration_ms=round((time.perf_counter() - track_started) * 1000.0, 2),
            )
        except Exception:
            log_event(
                logger,
                logging.ERROR,
                "track crashed",
                job_id=job_id,
                track_entry_id=entry_id,
                stage=TrackState.FAILED.value,
                duration_ms=round((time.perf_counter() - track_started) * 1000.0, 2),
            )
            fallback = AppError("CONVERSION_FAILED")
            self._jobs.update_track(
                job_id,
                entry_id,
                state=TrackState.FAILED.value,
                error=fallback.code,
                error_message=fallback.user_message,
                error_retryable=bool(fallback.retryable),
            )
            if self._metrics:
                self._metrics.inc("tracks_failed_total")
        finally:
            self._track_sema.release()


def _optional_int(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value
