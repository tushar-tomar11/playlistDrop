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
        "--extractor-args",
        "youtube:player_client=tv,web_safari,ios;player_skip=webpage",
    ]
    missing = tmp_path / "missing.txt"
    assert ytdlp_auth_args(_settings(ytdlp_cookies_file=str(missing))) == []
    assert ytdlp_auth_args(_settings(ytdlp_cookies_file=str(tmp_path))) == []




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
    assert (
        argv[argv.index("--extractor-args") + 1]
        == "youtube:player_client=tv,web_safari,ios;player_skip=webpage;po_token=web+tok"
    )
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
    assert (
        argv[argv.index("--extractor-args") + 1]
        == "youtube:player_client=tv,web_safari,ios;player_skip=webpage;po_token=web+tok"
    )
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
def test_ytdlp_auth_args_copies_readonly_or_symlink_secret_mount(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cookie_file = tmp_path / "youtube-cookies.txt"
    cookie_file.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    settings = Settings(_env_file=None, ytdlp_cookies_file=str(cookie_file))
    monkeypatch.setattr(Path, "is_symlink", lambda self: True)
    args = ytdlp_auth_args(settings)
    assert args[0] == "--cookies"
    assert "--extractor-args" in args
    copied = Path(args[1])
    assert copied.is_file()
    assert copied != cookie_file
    assert copied.read_text(encoding="utf-8") == "# Netscape HTTP Cookie File\n"


def test_ytdlp_auth_args_resolves_relative_and_fallback_in_secrets_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secrets_dir = tmp_path / "secrets"
    secrets_dir.mkdir()
    cookie_file = secrets_dir / "cookies.txt"
    cookie_file.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    monkeypatch.setattr("app.core.binaries._SECRETS_DIR", secrets_dir)

    settings = _settings(ytdlp_cookies_file='"/etc/secrets/youtube-cookies.txt"')
    assert ytdlp_auth_args(settings) == [
        "--cookies",
        str(cookie_file),
        "--extractor-args",
        "youtube:player_client=tv,web_safari,ios;player_skip=webpage",
    ]

    settings2 = _settings(ytdlp_cookies_file="cookies.txt")
    assert ytdlp_auth_args(settings2) == [
        "--cookies",
        str(cookie_file),
        "--extractor-args",
        "youtube:player_client=tv,web_safari,ios;player_skip=webpage",
    ]


def test_dockerfile_appuser_in_render_secrets_group_1000() -> None:
    dockerfile = (Path(__file__).resolve().parents[1] / "Dockerfile").read_text(encoding="utf-8")
    assert "--gid 1000" in dockerfile


def test_ytdlp_auth_args_reads_projected_secret_under_dot_data(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secrets_dir = tmp_path / "secrets"
    data_dir = secrets_dir / "..data"
    data_dir.mkdir(parents=True)
    cookie_file = data_dir / "youtube-cookies.txt"
    cookie_file.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    monkeypatch.setattr("app.core.binaries._SECRETS_DIR", secrets_dir)

    settings = _settings(ytdlp_cookies_file="/etc/secrets/youtube-cookies.txt")
    args = ytdlp_auth_args(settings)
    assert args[0] == "--cookies"
    assert Path(args[1]).read_text(encoding="utf-8") == "# Netscape HTTP Cookie File\n"


def test_ytdlp_auth_args_proxy_and_pot_provider_without_cookies() -> None:
    settings = _settings(
        ytdlp_proxy="http://user:pass@proxy.example:8080",
        ytdlp_pot_provider_url="http://127.0.0.1:4416",
    )
    args = ytdlp_auth_args(settings)
    assert args == [
        "--proxy",
        "http://user:pass@proxy.example:8080",
        "--extractor-args",
        "youtubepot-bgutilhttp:base_url=http://127.0.0.1:4416",
    ]
    assert "player_skip=webpage" not in " ".join(args)


def test_ytdlp_auth_args_pot_provider_combines_with_cookies(tmp_path: Path) -> None:
    cookie_file = tmp_path / "cookies.txt"
    cookie_file.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    settings = _settings(
        ytdlp_cookies_file=str(cookie_file),
        ytdlp_pot_provider_url="http://127.0.0.1:4416",
    )
    args = ytdlp_auth_args(settings)
    assert "--cookies" in args
    assert "youtubepot-bgutilhttp:base_url=http://127.0.0.1:4416" in args
    assert "youtube:player_client=tv,web_safari,ios;player_skip=webpage" in args
