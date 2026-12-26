from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from app.core.binaries import ytdlp_auth_args
from app.core.config import Settings
from app.core.metrics import MetricsRegistry
from app.jobs.memory import InMemoryJobManager
from app.jobs.protocols import JobState
from app.jobs.runner import JobRunner
from app.storage.local import LocalFilesystemStorage
from app.utils.errors import AppError


def test_ytdlp_auth_args_empty_by_default() -> None:
    settings = Settings(_env_file=None)
    assert ytdlp_auth_args(settings) == []


def test_ytdlp_auth_args_cookies_and_po_token(tmp_path: Path) -> None:
    cookie_file = tmp_path / "youtube-cookies.txt"
    cookie_file.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    settings = Settings(
        _env_file=None,
        ytdlp_cookies_file=str(cookie_file),
        ytdlp_po_token="web+testtoken123",
    )
    args = ytdlp_auth_args(settings)
    assert args == [
        "--cookies",
        str(cookie_file),
        "--extractor-args",
        "youtube:po_token=web+testtoken123",
    ]


def test_ytdlp_auth_args_skips_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "missing.txt"
    settings = Settings(_env_file=None, ytdlp_cookies_file=str(missing))
    assert ytdlp_auth_args(settings) == []


def test_ytdlp_auth_args_copies_readonly_or_symlink_secret_mount(tmp_path: Path) -> None:
    cookie_file = tmp_path / "youtube-cookies.txt"
    cookie_file.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    settings = Settings(_env_file=None, ytdlp_cookies_file=str(cookie_file))
    with patch.object(Path, "is_symlink", return_value=True):
        args = ytdlp_auth_args(settings)
    assert len(args) == 2
    assert args[0] == "--cookies"
    copied = Path(args[1])
    assert copied.is_file()
    assert copied != cookie_file
    assert copied.read_text(encoding="utf-8") == "# Netscape HTTP Cookie File\n"


def test_runner_increments_source_rate_limited_metric(tmp_path: Path) -> None:
    settings = Settings(_env_file=None, storage_path=str(tmp_path / "storage"))
    jobs = InMemoryJobManager(settings)
    storage = LocalFilesystemStorage(settings)
    storage.writable()
    metrics = MetricsRegistry()

    class _RateLimitedMedia:
        def download_audio(self, video_id: str, dest_dir: Path) -> Path:
            raise AppError("SOURCE_RATE_LIMITED")

    created = jobs.create(
        "sess-1",
        output_format="mp3",
        quality="192",
        tracks=[
            {
                "entry_id": "e1",
                "source_video_id": "dQw4w9WgXcQ",
                "position": 1,
                "title": "Test",
                "artist": "Artist",
            }
        ],
    )
    job_id = str(created["job_id"])
    jobs.transition(job_id, JobState.QUEUED)
    runner = JobRunner(settings, jobs, storage, _RateLimitedMedia(), metrics=metrics)  # type: ignore[arg-type]
    runner.run_job(job_id)
    snap = metrics.snapshot()
    assert snap["counters"]["source_rate_limited_total"] == 1
    assert snap["counters"]["tracks_failed_total"] == 1