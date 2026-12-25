from __future__ import annotations

import logging
from dataclasses import dataclass, field

from app.core.config import Settings
from app.core.metrics import MetricsRegistry
from app.jobs.memory import InMemoryJobManager
from app.jobs.queue import BoundedQueueManager
from app.jobs.rate_limit import InMemoryRateLimiter
from app.jobs.runner import JobRunner
from app.services.media_processor import MediaProcessor
from app.services.playlist_extractor import PlaylistExtractor
from app.storage.local import LocalFilesystemStorage

logger = logging.getLogger(__name__)


@dataclass
class Runtime:
    job_manager: InMemoryJobManager
    queue_manager: BoundedQueueManager
    rate_limiter: InMemoryRateLimiter
    storage: LocalFilesystemStorage
    extractor: PlaylistExtractor
    processor: MediaProcessor
    runner: JobRunner
    metrics: MetricsRegistry = field(default_factory=MetricsRegistry)


def build_runtime(settings: Settings) -> Runtime:
    storage = LocalFilesystemStorage(settings)
    storage.writable()
    storage.scan_orphans()
    jobs = InMemoryJobManager(settings)
    queue = BoundedQueueManager(settings)
    processor = MediaProcessor(settings)
    metrics = MetricsRegistry()
    return Runtime(
        job_manager=jobs,
        queue_manager=queue,
        rate_limiter=InMemoryRateLimiter(settings),
        storage=storage,
        extractor=PlaylistExtractor(settings, metrics=metrics),
        processor=processor,
        runner=JobRunner(settings, jobs, queue, storage, processor, metrics=metrics),
        metrics=metrics,
    )


def tick_runtime(runtime: Runtime) -> None:
    expired = runtime.job_manager.sweep_expired()
    for job_id in expired:
        try:
            runtime.storage.delete_job(job_id)
        except ValueError:
            logger.info("skip delete for invalid expired job id")
        except OSError:
            runtime.metrics.inc("cleanup_failures_total")
            logger.warning("failed to delete expired job storage")
    try:
        runtime.storage.purge_unknown(runtime.job_manager.list_ids())
        runtime.storage.sweep_quarantine()
    except OSError:
        runtime.metrics.inc("cleanup_failures_total")
        logger.warning("failed during storage sweep")
    runtime.rate_limiter.sweep()
