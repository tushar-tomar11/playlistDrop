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
