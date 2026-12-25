from __future__ import annotations

from typing import Literal

from app.utils.errors import AppError

AudioFormat = Literal["original", "mp3", "m4a"]
AudioQuality = Literal["original", "128", "192", "256", "320"]

_ALLOWED: dict[str, frozenset[str]] = {
    "original": frozenset({"original"}),
    "mp3": frozenset({"128", "192", "256", "320"}),
    "m4a": frozenset({"original", "128", "192", "256"}),
}


def validate_format_quality(fmt: str, quality: str) -> tuple[AudioFormat, AudioQuality]:
    fmt_l = fmt.lower().strip()
    quality_l = quality.lower().strip()
    if fmt_l not in _ALLOWED:
        raise AppError("UNSUPPORTED_FORMAT")
    if quality_l not in _ALLOWED[fmt_l]:
        raise AppError("INVALID_FORMAT_QUALITY")
    return fmt_l, quality_l  # type: ignore[return-value]
