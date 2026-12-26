from __future__ import annotations

import os
import shutil
import tempfile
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


def _writable_cookies_copy(source: Path) -> Path:
    """Copy a read-only or symlinked secret mount to a private writable temp file for yt-dlp."""
    dest = Path(tempfile.gettempdir()) / "playlistdrop-ytdlp-cookies.txt"
    data = source.read_bytes()
    dest.write_bytes(data)
    try:
        os.chmod(dest, 0o600)
    except OSError:
        pass
    return dest


def ytdlp_auth_args(settings: Settings) -> list[str]:
    """Optional yt-dlp auth flags (cookies file / YouTube PO token).

    Supports operator-configured secret mounts (including Kubernetes/Render
    read-only symlinks under /etc/secrets/) by copying read-only or symlinked
    cookie files to a private writable temp path so yt-dlp can update cookies
    without failing on a read-only mount. Never log the returned values.
    """
    args: list[str] = []
    cookies = settings.ytdlp_cookies_file.strip()
    if cookies:
        path = Path(cookies)
        try:
            usable = path.is_file()
        except OSError:
            usable = False
        if usable:
            cookie_arg = path
            if path.is_symlink() or not os.access(path, os.W_OK):
                try:
                    cookie_arg = _writable_cookies_copy(path)
                except OSError:
                    cookie_arg = path
            args += ["--cookies", str(cookie_arg)]
    token = settings.ytdlp_po_token.strip()
    if token:
        args += ["--extractor-args", f"youtube:po_token={token}"]
    return args