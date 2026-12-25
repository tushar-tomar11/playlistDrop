from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest
from app.core.config import Settings
from app.services.media_formats import validate_format_quality
from app.services.media_processor import MediaProcessor
from app.utils.errors import AppError
from app.utils.filenames import display_filename, internal_name

FFMPEG = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")


def test_download_uses_canonical_watch_url_only() -> None:
    captured: list[list[str]] = []

    def fake_run(argv: list[str], **kwargs: object) -> object:
        captured.append(list(argv))

        class Result:
            returncode = 0
            stdout = b""
            stderr = b""

        return Result()

    dest = Path("unused")
    processor = MediaProcessor(Settings(_env_file=None))
    with (
        patch("app.services.media_processor.shutil.which", return_value="yt-dlp"),
        patch("app.services.media_processor.run_subprocess", side_effect=fake_run),
        patch.object(Path, "mkdir"),
        patch.object(Path, "glob", return_value=[]),
        pytest.raises(AppError),
    ):
        processor.download_audio("dQw4w9wgGcQ", dest)
    assert captured
    assert captured[0][-1] == "https://www.youtube.com/watch?v=dQw4w9wgGcQ"
    assert "--no-playlist" in captured[0]
    with pytest.raises(AppError):
        processor.download_audio("https://evil.example/x", dest)


def test_format_quality_matrix() -> None:
    validate_format_quality("mp3", "320")
    validate_format_quality("m4a", "192")
    validate_format_quality("original", "original")
    with pytest.raises(AppError) as exc:
        validate_format_quality("m4a", "320")
    assert exc.value.code == "INVALID_FORMAT_QUALITY"
    with pytest.raises(AppError) as exc2:
        validate_format_quality("wav", "128")
    assert exc2.value.code == "UNSUPPORTED_FORMAT"


def test_display_filename_safety() -> None:
    assert ".." not in display_filename(1, "../../etc/passwd", "mp3")
    assert display_filename(3, "CON", "mp3") == "003 - track.mp3"
    traversed = display_filename(1, "..\\..\\windows\\system.ini", "mp3")
    assert "\\" not in traversed and "/" not in traversed
    long_title = "😀" * 200
    assert len(display_filename(1, long_title, "mp3")) < 120
    assert internal_name("id/../x", "mp3").startswith("id")


def _sine_wav(path: Path) -> Path:
    assert FFMPEG
    subprocess.run(
        [
            FFMPEG,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=1",
            "-ac",
            "1",
            "-ar",
            "44100",
            str(path),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return path


@pytest.mark.skipif(not FFMPEG, reason="ffmpeg required")
def test_convert_and_verify_mp3(tmp_path: Path) -> None:
    src = _sine_wav(tmp_path / "src.wav")
    processor = MediaProcessor(Settings(_env_file=None))
    result = processor.process_local_audio(
        src,
        entry_id="e1",
        output_dir=tmp_path / "out",
        fmt="mp3",
        quality="128",
        title="Fixture Track",
        artist="Fixture Artist",
        album="Fixture Album",
        track_number=1,
    )
    assert result.path.is_file()
    assert result.size_bytes > 0
    assert result.path.suffix == ".mp3"
    from mutagen import File as MutagenFile

    tags = MutagenFile(str(result.path), easy=True)
    assert tags is not None
    assert tags.get("title") == ["Fixture Track"]
    assert tags.get("artist") == ["Fixture Artist"]


@pytest.mark.skipif(not FFMPEG, reason="ffmpeg required")
def test_corrupt_source_is_detected(tmp_path: Path) -> None:
    bad = tmp_path / "bad.wav"
    bad.write_bytes(b"not a wav")
    processor = MediaProcessor(Settings(_env_file=None))
    with pytest.raises(AppError) as exc:
        processor.process_local_audio(
            bad,
            entry_id="e2",
            output_dir=tmp_path / "out",
            fmt="mp3",
            quality="128",
            title=None,
            artist=None,
            album=None,
            track_number=None,
        )
    assert exc.value.code in {"CONVERSION_FAILED", "VERIFICATION_FAILED"}
    assert not any(tmp_path.joinpath("out").glob("*.partial"))


@pytest.mark.skipif(not FFMPEG, reason="ffmpeg required")
def test_failed_track_does_not_block_next(tmp_path: Path) -> None:
    processor = MediaProcessor(Settings(_env_file=None))
    src = _sine_wav(tmp_path / "src.wav")
    bad = tmp_path / "bad.wav"
    bad.write_bytes(b"")
    failed = False
    try:
        processor.process_local_audio(
            bad,
            entry_id="bad",
            output_dir=tmp_path / "out",
            fmt="mp3",
            quality="128",
            title=None,
            artist=None,
            album=None,
            track_number=None,
        )
    except AppError:
        failed = True
    ok = processor.process_local_audio(
        src,
        entry_id="ok",
        output_dir=tmp_path / "out",
        fmt="mp3",
        quality="192",
        title="Ok",
        artist=None,
        album=None,
        track_number=2,
    )
    assert failed is True
    assert ok.path.is_file()
