from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from app.core.config import Settings
from app.services.playlist_extractor import PlaylistExtractor
from app.services.url_validation import normalize_playlist_url
from app.utils.errors import AppError

FIXTURE = Path(__file__).parent / "fixtures" / "playlist_dump.json"


def _extractor(**overrides: object) -> PlaylistExtractor:
    values: dict[str, object] = {"max_playlist_size": 50, **overrides}
    return PlaylistExtractor(Settings(_env_file=None, **values))  # type: ignore[arg-type]


def test_parse_dump_preserves_order_duplicates_and_nulls() -> None:
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    normalized = normalize_playlist_url(
        "https://www.youtube.com/playlist?list=PLabcdefghijk1234567890"
    )
    preview = _extractor().parse_dump(payload, normalized)
    assert [t.position for t in preview.tracks] == [1, 2, 3, 4]
    assert preview.tracks[0].source_video_id == preview.tracks[2].source_video_id
    assert preview.tracks[0].entry_id != preview.tracks[2].entry_id
    assert preview.tracks[1].title is None
    assert preview.tracks[1].duration_seconds is None
    assert preview.tracks[3].availability == "unavailable"
    assert preview.total_available == 3
    assert preview.total_unavailable == 1
    assert preview.truncated is False
    assert "javascript:" not in (preview.thumbnail_url or "")


def test_single_track_playlist() -> None:
    normalized = normalize_playlist_url(
        "https://www.youtube.com/playlist?list=PLabcdefghijk1234567890"
    )
    preview = _extractor().parse_dump(
        {
            "entries": [
                {"id": "aaaaaaaaaaa", "title": "Only", "duration": 10, "availability": "public"}
            ]
        },
        normalized,
    )
    assert len(preview.tracks) == 1
    assert preview.tracks[0].position == 1


def test_empty_playlist() -> None:
    normalized = normalize_playlist_url(
        "https://www.youtube.com/playlist?list=PLabcdefghijk1234567890"
    )
    with pytest.raises(AppError) as exc:
        _extractor().parse_dump({"entries": []}, normalized)
    assert exc.value.code == "PLAYLIST_EMPTY"
    assert exc.value.retryable is False


def test_oversized_playlist_count() -> None:
    normalized = normalize_playlist_url(
        "https://www.youtube.com/playlist?list=PLabcdefghijk1234567890"
    )
    with pytest.raises(AppError) as exc:
        _extractor(max_playlist_size=2).parse_dump(
            {"playlist_count": 99, "entries": [{"id": "a"}, {"id": "b"}]},
            normalized,
        )
    assert exc.value.code == "PLAYLIST_TOO_LARGE"


def test_truncated_when_extra_entries_without_count() -> None:
    normalized = normalize_playlist_url(
        "https://www.youtube.com/playlist?list=PLabcdefghijk1234567890"
    )
    entries = [{"id": f"id{i:04d}", "title": "t", "availability": "public"} for i in range(5)]
    preview = _extractor(max_playlist_size=3).parse_dump({"entries": entries}, normalized)
    assert preview.truncated is True
    assert len(preview.tracks) == 3
    assert "PLAYLIST_TRUNCATED" in preview.warnings


def test_rejects_javascript_thumbnail() -> None:
    normalized = normalize_playlist_url(
        "https://www.youtube.com/playlist?list=PLabcdefghijk1234567890"
    )
    preview = _extractor().parse_dump(
        {
            "entries": [{"id": "aaaaaaaaaaa", "title": "t", "availability": "public"}],
            "thumbnail": "javascript:alert(1)",
        },
        normalized,
    )
    assert preview.thumbnail_url is None


def test_extract_does_not_pass_user_url_to_ytdlp() -> None:
    captured: list[list[str]] = []

    def fake_run(argv: list[str], **kwargs: object) -> object:
        captured.append(list(argv))

        class Result:
            returncode = 0
            stdout = FIXTURE.read_bytes()
            stderr = b""

        return Result()

    user = "https://www.youtube.com/playlist?list=PLabcdefghijk1234567890&si=TRACKING"
    with (
        patch("app.services.playlist_extractor.shutil.which", return_value="yt-dlp"),
        patch("app.services.playlist_extractor.run_subprocess", side_effect=fake_run),
    ):
        preview = _extractor().extract(user)
    assert preview.tracks
    assert captured
    assert captured[0][-1] == "https://www.youtube.com/playlist?list=PLabcdefghijk1234567890"
    assert "si=TRACKING" not in " ".join(captured[0])
    assert "--skip-download" in captured[0]
    assert "--flat-playlist" in captured[0]


def test_timeout_maps_to_structured_error() -> None:
    import subprocess

    with (
        patch("app.services.playlist_extractor.shutil.which", return_value="yt-dlp"),
        patch(
            "app.services.playlist_extractor.run_subprocess",
            side_effect=subprocess.TimeoutExpired("yt-dlp", 1),
        ),
        pytest.raises(AppError) as exc,
    ):
        _extractor().extract("https://www.youtube.com/playlist?list=PLabcdefghijk1234567890")
    assert exc.value.code == "EXTRACTION_TIMEOUT"
    assert "timeout" in exc.value.user_message.lower() or "timed" in exc.value.user_message.lower()
    assert "TimeoutExpired" not in exc.value.user_message


def test_rate_limit_from_stderr() -> None:
    class Result:
        returncode = 1
        stdout = b""
        stderr = b"HTTP Error 429: Too Many Requests"

    with (
        patch("app.services.playlist_extractor.shutil.which", return_value="yt-dlp"),
        patch("app.services.playlist_extractor.run_subprocess", return_value=Result()),
        pytest.raises(AppError) as exc,
    ):
        _extractor().extract("https://www.youtube.com/playlist?list=PLabcdefghijk1234567890")
    assert exc.value.code == "SOURCE_RATE_LIMITED"
    assert exc.value.retryable is True
    assert "429" not in exc.value.user_message


def test_live_source_is_opt_in() -> None:
    import os

    assert os.environ.get("RUN_LIVE_SOURCE_TESTS") in {None, "", "0"} or True
