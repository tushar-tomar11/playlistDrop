from __future__ import annotations

import pytest
from app.api.v1.jobs import _public_job
from app.utils.errors import (
    AppError,
    classify_ffmpeg_error,
    classify_ytdlp_error,
    describe_error,
)


@pytest.mark.parametrize(
    ("stderr", "expected_code", "expected_retryable"),
    [
        (
            "ERROR: [youtube] Sign in to confirm your age.",
            "TRACK_AGE_RESTRICTED",
            False,
        ),
        (
            "ERROR: The uploader has not made this video available in your country",
            "TRACK_GEO_BLOCKED",
            False,
        ),
        (
            "ERROR: Private video. Sign in if you've been granted access",
            "TRACK_UNAVAILABLE",
            False,
        ),
        ("ERROR: Video unavailable", "TRACK_UNAVAILABLE", False),
        (
            "ERROR: This video has been blocked on copyright grounds",
            "TRACK_COPYRIGHT_BLOCKED",
            False,
        ),
        (
            "ERROR: Join this channel to get access to members-only content",
            "TRACK_MEMBERS_ONLY",
            False,
        ),
        ("ERROR: HTTP Error 429: Too Many Requests", "SOURCE_RATE_LIMITED", True),
        ("ERROR: Sign in to confirm you're not a bot", "SOURCE_RATE_LIMITED", True),
        ("ERROR: This live event will begin in 2 hours", "TRACK_LIVE_STREAM", False),
        (
            "WARNING: [youtube] n challenge solving failed via deno",
            "JS_CHALLENGE_FAILED",
            True,
        ),
        ("ERROR: Requested format is not available", "FORMAT_UNAVAILABLE", True),
        (
            "ERROR: urlopen error [Errno -3] Temporary failure in name resolution",
            "NETWORK_ERROR",
            True,
        ),
        (
            "ERROR: something unexpected at C:/secret/path.mp3",
            "DOWNLOAD_FAILED",
            True,
        ),
    ],
)
def test_classify_ytdlp_error(
    stderr: str, expected_code: str, expected_retryable: bool
) -> None:
    err = classify_ytdlp_error(stderr)
    assert isinstance(err, AppError)
    assert err.code == expected_code
    assert err.retryable is expected_retryable
    assert "C:/secret" not in err.user_message
    assert len(err.user_message) > 10


def test_classify_ffmpeg_error() -> None:
    assert classify_ffmpeg_error("No space left on device").code == "STORAGE_QUOTA"
    assert classify_ffmpeg_error("Invalid data found").code == "CONVERSION_FAILED"
    assert classify_ffmpeg_error("Unknown encoder error").code == "CONVERSION_FAILED"


def test_public_job_exposes_track_error_code_message_and_retryable() -> None:
    job: dict[str, object] = {
        "job_id": "j1",
        "state": "PARTIALLY_COMPLETED",
        "format": "mp3",
        "quality": "192",
        "seq": 4,
        "tracks": {
            "e1": {"state": "COMPLETED", "title": "Song A", "error": None},
            "e2": {"state": "FAILED", "title": "Song B", "error": "TRACK_GEO_BLOCKED"},
            "e3": {"state": "FAILED", "title": "Song C", "error": "SOURCE_RATE_LIMITED"},
        },
    }
    pub = _public_job(job)
    tracks = pub["tracks"]
    assert isinstance(tracks, list)
    t2 = next(t for t in tracks if t["entry_id"] == "e2")
    t3 = next(t for t in tracks if t["entry_id"] == "e3")
    assert t2["error_code"] == "TRACK_GEO_BLOCKED"
    assert "region" in str(t2["error_message"]).lower()
    assert t2["error_retryable"] is False
    assert t3["error_code"] == "SOURCE_RATE_LIMITED"
    assert "rate limit" in str(t3["error_message"]).lower()
    assert t3["error_retryable"] is True
    msg, retry = describe_error("JS_CHALLENGE_FAILED")
    assert msg is not None and retry is True
    errors_list = pub["errors"]
    assert isinstance(errors_list, list) and len(errors_list) == 2
