from __future__ import annotations

import time
from pathlib import Path

import pytest
from app.core.binaries import ytdlp_auth_args
from app.core.config import Settings
from app.core.metrics import MetricsRegistry
from app.jobs.memory import InMemoryJobManager
from app.jobs.protocols import JobState, TrackState
from app.jobs.queue import BoundedQueueManager
from app.jobs.runner import JobRunner
from app.services.media_processor import MediaProcessor
from app.services.playlist_extractor import PlaylistExtractor
from app.services.url_validation import normalize_playlist_url
from app.storage.local import LocalFilesystemStorage
from app.utils.errors import AppError

PLAYLIST_URL = "https://www.youtube.com/playlist?list=PLabcdefghijk1234567890"


class _Result:
    def __init__(self, stdout: bytes = b"") -> None:
        self.returncode = 0
        self.stdout = stdout
        self.stderr = b""


def _settings(**overrides: object) -> Settings:
    return Settings(_env_file=None, **overrides)  # type: ignore[arg-type]


def _capture_download(monkeypatch: pytest.MonkeyPatch, settings: Settings) -> list[str]:
    captured: list[list[str]] = []

    def fake_run(argv: list[str], **kwargs: object) -> object:
        captured.append(list(argv))
        return _Result()

    monkeypatch.setattr("app.services.media_processor.shutil.which", lambda name: "yt-dlp")
    monkeypatch.setattr("app.services.media_processor.run_subprocess", fake_run)
    monkeypatch.setattr(Path, "mkdir", lambda *a, **k: None)
    monkeypatch.setattr(Path, "glob", lambda *a, **k: iter(()))
    with pytest.raises(AppError):
        MediaProcessor(settings).download_audio("dQw4w9wgGcQ", Path("unused"))
    assert captured
    return captured[0]


def _capture_extract(
    monkeypatch: pytest.MonkeyPatch, settings: Settings, dump: bytes
) -> list[str]:
    captured: list[list[str]] = []

    def fake_run(argv: list[str], **kwargs: object) -> object:
        captured.append(list(argv))
        return _Result(dump)

    monkeypatch.setattr("app.services.playlist_extractor.shutil.which", lambda name: "yt-dlp")
    monkeypatch.setattr("app.services.playlist_extractor.run_subprocess", fake_run)
    PlaylistExtractor(settings).extract(PLAYLIST_URL)
    assert captured
    return captured[0]


@pytest.fixture
def dump() -> bytes:
    return (Path(__file__).parent / "fixtures" / "playlist_dump.json").read_bytes()


def test_settings_read_ytdlp_auth_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("YTDLP_COOKIES_FILE", "/etc/secrets/youtube-cookies.txt")
    monkeypatch.setenv("YTDLP_PO_TOKEN", "web+abc")
    settings = _settings()
    assert settings.ytdlp_cookies_file == "/etc/secrets/youtube-cookies.txt"
    assert settings.ytdlp_po_token == "web+abc"


def test_no_auth_args_by_default() -> None:
    assert ytdlp_auth_args(_settings()) == []
    assert ytdlp_auth_args(_settings(ytdlp_cookies_file="   ", ytdlp_po_token=" ")) == []


def test_cookies_arg_only_when_file_exists(tmp_path: Path) -> None:
    cookies = tmp_path / "youtube-cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    assert ytdlp_auth_args(_settings(ytdlp_cookies_file=str(cookies))) == [
        "--cookies",
        str(cookies),
    ]
    missing = tmp_path / "missing.txt"
    assert ytdlp_auth_args(_settings(ytdlp_cookies_file=str(missing))) == []
    assert ytdlp_auth_args(_settings(ytdlp_cookies_file=str(tmp_path))) == []


def test_cookies_arg_skipped_for_symlink(tmp_path: Path) -> None:
    target = tmp_path / "real-cookies.txt"
    target.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    link = tmp_path / "link-cookies.txt"
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks not permitted on this host")
    assert ytdlp_auth_args(_settings(ytdlp_cookies_file=str(link))) == []


def test_cookies_arg_skipped_for_symlink_via_check(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # Covers hosts where creating a real symlink is not permitted.
    cookies = tmp_path / "youtube-cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File" + chr(92) + "n", encoding="utf-8")
    monkeypatch.setattr(Path, "is_symlink", lambda self: True)
    assert ytdlp_auth_args(_settings(ytdlp_cookies_file=str(cookies))) == []


def test_po_token_arg() -> None:
    assert ytdlp_auth_args(_settings(ytdlp_po_token="mweb+tok123")) == [
        "--extractor-args",
        "youtube:po_token=mweb+tok123",
    ]


def test_download_passes_cookies_and_po_token(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cookies = tmp_path / "youtube-cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    argv = _capture_download(
        monkeypatch, _settings(ytdlp_cookies_file=str(cookies), ytdlp_po_token="web+tok")
    )
    assert argv[argv.index("--cookies") + 1] == str(cookies)
    assert argv[argv.index("--extractor-args") + 1] == "youtube:po_token=web+tok"
    # Options must come before the "--" separator and the URL.
    assert argv.index("--cookies") < argv.index("--")
    assert argv[-2:] == ["--", "https://www.youtube.com/watch?v=dQw4w9wgGcQ"]


def test_download_skips_missing_cookies(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    argv = _capture_download(
        monkeypatch, _settings(ytdlp_cookies_file=str(tmp_path / "nope.txt"))
    )
    assert "--cookies" not in argv
    assert "--extractor-args" not in argv


def test_extract_passes_cookies_and_po_token(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, dump: bytes
) -> None:
    cookies = tmp_path / "youtube-cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    argv = _capture_extract(
        monkeypatch,
        _settings(ytdlp_cookies_file=str(cookies), ytdlp_po_token="web+tok"),
        dump,
    )
    assert argv[argv.index("--cookies") + 1] == str(cookies)
    assert argv[argv.index("--extractor-args") + 1] == "youtube:po_token=web+tok"
    assert argv.index("--cookies") < argv.index("--")
    assert argv[-1] == normalize_playlist_url(PLAYLIST_URL).canonical_url


def test_extract_without_auth_has_no_cookie_args(
    monkeypatch: pytest.MonkeyPatch, dump: bytes
) -> None:
    argv = _capture_extract(monkeypatch, _settings(), dump)
    assert "--cookies" not in argv
    assert "--extractor-args" not in argv


def test_track_rate_limit_increments_metric(tmp_path: Path) -> None:
    settings = _settings(storage_path=str(tmp_path / "store"), max_concurrent_jobs=1)
    jobs = InMemoryJobManager(settings)
    queue = BoundedQueueManager(settings)
    storage = LocalFilesystemStorage(settings)
    storage.writable()
    processor = MediaProcessor(settings)

    def rate_limited(video_id: str, dest_dir: Path) -> Path:
        raise AppError("SOURCE_RATE_LIMITED")

    processor.download_audio = rate_limited  # type: ignore[method-assign]
    metrics = MetricsRegistry()
    runner = JobRunner(settings, jobs, queue, storage, processor, metrics)
    job = jobs.create("sess", format="mp3", quality="128")
    job_id = str(job["job_id"])
    jobs.update_track(
        job_id,
        "t1",
        title="One",
        position=1,
        state=TrackState.PENDING.value,
        source_video_id="dQw4w9wgGcQ",
    )
    assert runner.submit(job_id)
    deadline = time.time() + 15
    state = ""
    while time.time() < deadline:
        snap = jobs.get(job_id)
        assert snap is not None
        state = str(snap["state"])
        if state in {JobState.FAILED.value, JobState.COMPLETED.value}:
            break
        time.sleep(0.05)
    assert state == JobState.FAILED.value
    snap = jobs.get(job_id)
    assert snap is not None
    tracks = snap["tracks"]
    assert isinstance(tracks, dict)
    assert tracks["t1"]["error"] == "SOURCE_RATE_LIMITED"
    counters = metrics.snapshot(
        queue_depth=0, active_workers=0, storage_used_bytes=0, storage_quota_bytes=0
    )["counters"]
    assert isinstance(counters, dict)
    assert counters["source_rate_limited_total"] == 1
    assert counters["tracks_failed_total"] == 1
    queue.shutdown()
