from __future__ import annotations

from dataclasses import dataclass

USER_MESSAGES: dict[str, str] = {
    "INVALID_URL": "Enter a valid playlist URL.",
    "UNSUPPORTED_SOURCE": "This URL is not from a supported public playlist source.",
    "UNSUPPORTED_PLAYLIST_TYPE": "This playlist type is not supported.",
    "PLAYLIST_NOT_FOUND": "This playlist could not be found.",
    "PLAYLIST_UNAVAILABLE": "This playlist is currently unavailable.",
    "PLAYLIST_EMPTY": "This playlist has no tracks.",
    "PLAYLIST_TOO_LARGE": "This playlist exceeds the maximum supported size.",
    "PLAYLIST_DURATION_EXCEEDED": "The selected tracks exceed the maximum allowed total duration.",
    "TRACK_TOO_LONG": "This track exceeds the maximum allowed duration.",
    "SOURCE_RATE_LIMITED": "YouTube is temporarily rate limiting requests. Try again shortly.",
    "SOURCE_UNAVAILABLE": "The source is temporarily unavailable. Try again shortly.",
    "EXTRACTION_TIMEOUT": "Reading the playlist timed out. Try again.",
    "EXTRACTION_FAILED": "Could not read this playlist.",
    "UNSUPPORTED_FORMAT": "This output format is not supported.",
    "INVALID_FORMAT_QUALITY": "This quality option is not valid for the selected format.",
    "DOWNLOAD_FAILED": "This track could not be downloaded from YouTube.",
    "TRACK_AGE_RESTRICTED": "Age-restricted on YouTube — cannot be downloaded without signing in.",
    "TRACK_GEO_BLOCKED": "Blocked in your region by the uploader or music label.",
    "TRACK_UNAVAILABLE": "Private, deleted, or no longer available on YouTube.",
    "TRACK_COPYRIGHT_BLOCKED": "Removed or blocked due to a copyright claim.",
    "TRACK_MEMBERS_ONLY": "Restricted to channel members or YouTube Music Premium.",
    "TRACK_LIVE_STREAM": "Live streams and upcoming premieres cannot be downloaded.",
    "JS_CHALLENGE_FAILED": "YouTube playback signature check failed. Retry in a moment.",
    "FORMAT_UNAVAILABLE": "No downloadable audio stream was offered for this track.",
    "NETWORK_ERROR": "Network error interrupted the download. Try again shortly.",
    "CONVERSION_FAILED": "Audio conversion failed while encoding this track.",
    "VERIFICATION_FAILED": "The converted audio file could not be verified.",
    "TRACK_TIMEOUT": "Downloading or converting this track timed out.",
    "QUEUE_SATURATED": "The server is busy. Try again shortly.",
    "JOB_ALREADY_ACTIVE": "Wait for your current job to finish or cancel it first.",
    "AUTHORIZATION_REQUIRED": "Confirm you are authorized to download this content.",
    "INVALID_PLAYLIST_REF": "Refresh the playlist before starting a download.",
    "INVALID_SELECTION": "Select at least one available track from this playlist.",
    "CSRF_FAILED": "Request rejected. Reload the page and try again.",
    "IDEMPOTENCY_REQUIRED": "An Idempotency-Key header is required.",
    "RATE_LIMITED": "Too many requests. Try again shortly.",
    "JOB_NOT_ELIGIBLE": "This action is not available for the job in its current state.",
    "RETRY_LIMIT_EXCEEDED": "Maximum retry attempts reached for this job.",
    "BODY_TOO_LARGE": "The request is too large.",
    "UNAUTHORIZED": "A valid session is required.",
    "NOT_FOUND": "This item was not found.",
    "VALIDATION_FAILED": "The request could not be validated.",
    "STORAGE_QUOTA": "Not enough storage is available to process this job.",
}

RETRYABLE = frozenset(
    {
        "SOURCE_RATE_LIMITED",
        "SOURCE_UNAVAILABLE",
        "EXTRACTION_TIMEOUT",
        "EXTRACTION_FAILED",
        "TRACK_TIMEOUT",
        "DOWNLOAD_FAILED",
        "JS_CHALLENGE_FAILED",
        "FORMAT_UNAVAILABLE",
        "NETWORK_ERROR",
        "QUEUE_SATURATED",
        "RATE_LIMITED",
        "STORAGE_QUOTA",
    }
)

HTTP_STATUS: dict[str, int] = {
    "INVALID_URL": 400,
    "UNSUPPORTED_SOURCE": 400,
    "UNSUPPORTED_PLAYLIST_TYPE": 400,
    "UNSUPPORTED_FORMAT": 400,
    "INVALID_FORMAT_QUALITY": 400,
    "AUTHORIZATION_REQUIRED": 400,
    "INVALID_PLAYLIST_REF": 400,
    "INVALID_SELECTION": 400,
    "IDEMPOTENCY_REQUIRED": 400,
    "TRACK_TOO_LONG": 400,
    "PLAYLIST_DURATION_EXCEEDED": 400,
    "CSRF_FAILED": 403,
    "UNAUTHORIZED": 401,
    "NOT_FOUND": 404,
    "VALIDATION_FAILED": 400,
    "PLAYLIST_NOT_FOUND": 400,
    "PLAYLIST_EMPTY": 400,
    "PLAYLIST_TOO_LARGE": 400,
    "PLAYLIST_UNAVAILABLE": 400,
    "JOB_NOT_ELIGIBLE": 409,
    "JOB_ALREADY_ACTIVE": 409,
    "RETRY_LIMIT_EXCEEDED": 409,
    "RATE_LIMITED": 429,
    "QUEUE_SATURATED": 503,
    "STORAGE_QUOTA": 507,
    "SOURCE_RATE_LIMITED": 429,
    "SOURCE_UNAVAILABLE": 503,
    "EXTRACTION_TIMEOUT": 504,
    "EXTRACTION_FAILED": 502,
    "BODY_TOO_LARGE": 413,
}


def describe_error(code: str | None) -> tuple[str | None, bool]:
    if not code:
        return None, False
    return USER_MESSAGES.get(code, USER_MESSAGES["DOWNLOAD_FAILED"]), code in RETRYABLE


def classify_ytdlp_error(stderr_text: str) -> AppError:
    """Map raw yt-dlp stderr to a safe, user-facing AppError without leaking internals."""
    text = stderr_text.lower()
    if any(
        needle in text
        for needle in (
            "sign in to confirm your age",
            "age-restricted",
            "age restricted",
            "inappropriate for some users",
        )
    ):
        return AppError("TRACK_AGE_RESTRICTED")
    if any(
        needle in text
        for needle in (
            "not available in your country",
            "available in your country",
            "geo-restricted",
            "geo blocked",
        )
    ):
        return AppError("TRACK_GEO_BLOCKED")
    if any(
        needle in text
        for needle in (
            "copyright claim",
            "copyright grounds",
            "blocked it on copyright",
        )
    ):
        return AppError("TRACK_COPYRIGHT_BLOCKED")
    if any(
        needle in text
        for needle in (
            "members-only",
            "join this channel",
            "music premium",
            "requires payment",
            "available to music premium",
        )
    ):
        return AppError("TRACK_MEMBERS_ONLY")
    if any(
        needle in text
        for needle in (
            "http error 429",
            "too many requests",
            "rate limit",
            "sign in to confirm you're not a bot",
            "sign in to confirm you\u2019re not a bot",
            "confirm you’re not a bot",
        )
    ):
        return AppError("SOURCE_RATE_LIMITED")
    if any(
        needle in text
        for needle in (
            "live event will begin",
            "premieres in",
            "is a live stream",
            "live stream recording is not available",
        )
    ):
        return AppError("TRACK_LIVE_STREAM")
    if any(
        needle in text
        for needle in (
            "private video",
            "video unavailable",
            "has been removed",
            "terminated",
            "this video is unavailable",
            "video is no longer available",
        )
    ):
        return AppError("TRACK_UNAVAILABLE")
    if any(
        needle in text
        for needle in (
            "n challenge",
            "signature extraction failed",
            "nsig",
            "unable to extract player",
            "ejs",
            "deno",
        )
    ):
        return AppError("JS_CHALLENGE_FAILED")
    if any(
        needle in text
        for needle in (
            "requested format is not available",
            "no video formats found",
            "only images are available",
        )
    ):
        return AppError("FORMAT_UNAVAILABLE")
    if any(
        needle in text
        for needle in (
            "timed out",
            "connection reset",
            "temporary failure in name resolution",
            "urlopen error",
            "network is unreachable",
            "http error 503",
            "http error 502",
            "http error 500",
        )
    ):
        return AppError("NETWORK_ERROR")
    return AppError("DOWNLOAD_FAILED")


def classify_ffmpeg_error(stderr_text: str) -> AppError:
    """Map raw ffmpeg stderr to a safe, user-facing AppError without leaking paths."""
    text = stderr_text.lower()
    if "no space left on device" in text:
        return AppError("STORAGE_QUOTA")
    return AppError("CONVERSION_FAILED")


@dataclass
class AppError(Exception):
    code: str
    retryable: bool | None = None

    def __post_init__(self) -> None:
        if self.retryable is None:
            self.retryable = self.code in RETRYABLE
        self.user_message = USER_MESSAGES.get(self.code, USER_MESSAGES["EXTRACTION_FAILED"])

    def __str__(self) -> str:
        return self.code
