from __future__ import annotations

import shutil
from pathlib import Path

from app.core.config import Settings


def _resolve(configured: str, names: tuple[str, ...]) -> str | None:
    if configured:
        path = Path(configured)
        if path.is_file():
            return str(path)
        return None
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    return None


def ffmpeg_binary(settings: Settings) -> str | None:
    return _resolve(settings.ffmpeg_path, ("ffmpeg", "ffmpeg.exe"))


def ffprobe_binary(settings: Settings) -> str | None:
    return _resolve(settings.ffprobe_path, ("ffprobe", "ffprobe.exe"))


def deno_binary(settings: Settings) -> str | None:
    return _resolve(settings.deno_path, ("deno", "deno.exe"))


def ytdlp_auth_args(settings: Settings) -> list[str]:
    """Optional yt-dlp auth flags (cookies file / YouTube PO token).

    The cookies flag is only added when the configured path is an existing
    regular file that is not a symlink. Never log the returned values: they
    reference secret material.
    """
    args: list[str] = []
    cookies = settings.ytdlp_cookies_file.strip()
    if cookies:
        path = Path(cookies)
        try:
            usable = path.is_file() and not path.is_symlink()
        except OSError:
            usable = False
        if usable:
            args += ["--cookies", str(path)]
    token = settings.ytdlp_po_token.strip()
    if token:
        args += ["--extractor-args", f"youtube:po_token={token}"]
    return args
