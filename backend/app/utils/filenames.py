from __future__ import annotations

import re
import unicodedata

_UNSAFE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)


def display_filename(position: int, title: str | None, extension: str) -> str:
    """ZIP/UI name only. Never use as an on-disk path."""
    stem = (title or "").strip() or "track"
    stem = unicodedata.normalize("NFKC", stem)
    stem = _UNSAFE.sub("", stem).strip(" .")
    if not stem or stem.upper() in _RESERVED:
        stem = "track"
    stem = stem[:80]
    ext = extension.lstrip(".").lower()
    if ext not in {"mp3", "m4a", "aac", "opus", "wav", "flac", "webm", "ogg"}:
        ext = "bin"
    return f"{position:03d} - {stem}.{ext}"


def archive_display_name(title: str | None, fmt: str, quality: str) -> str:
    """ZIP download name only. Never use as an on-disk path."""
    stem = (title or "").strip() or "playlist"
    stem = unicodedata.normalize("NFKC", stem)
    stem = _UNSAFE.sub("", stem).strip(" .")
    if not stem or stem.upper() in _RESERVED:
        stem = "playlist"
    stem = stem[:80]
    fmt_l = fmt.lower().strip()
    quality_l = quality.lower().strip()
    if fmt_l == "original" or quality_l == "original":
        suffix = "Original"
    elif fmt_l == "mp3":
        suffix = f"MP3 {quality_l}kbps"
    elif fmt_l == "m4a":
        suffix = f"M4A {quality_l}kbps"
    else:
        suffix = fmt_l.upper()
    return f"{stem} - {suffix}.zip"


def ascii_fallback_filename(name: str) -> str:
    fallback = name.encode("ascii", "replace").decode("ascii")
    fallback = _UNSAFE.sub("", fallback).strip(" .") or "playlist.zip"
    return fallback[:120]


def internal_name(entry_id: str, extension: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", entry_id)[:80]
    ext = extension.lstrip(".").lower()
    if ext not in {"mp3", "m4a", "aac", "opus", "wav", "flac", "webm", "ogg", "tmp"}:
        ext = "bin"
    return f"{safe}.{ext}"
