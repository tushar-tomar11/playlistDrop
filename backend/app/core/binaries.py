from __future__ import annotations

import logging
import os
import shutil
import tempfile
from pathlib import Path

from app.core.config import Settings

logger = logging.getLogger(__name__)

_SECRETS_DIR = Path("/etc/secrets")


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



def _list_names(directory: Path) -> list[str]:
    try:
        if directory.is_dir():
            return sorted((p.name for p in directory.iterdir()), key=str.lower)
    except OSError as exc:
        return [f"<unreadable:{type(exc).__name__}>"]
    return []


def _secret_data_dirs() -> list[Path]:
    """Kubernetes/Render projected secret volumes keep the real files under ..data."""
    dirs: list[Path] = []
    data = _SECRETS_DIR / "..data"
    if data.is_dir():
        dirs.append(data)
    try:
        if _SECRETS_DIR.is_dir():
            for entry in _SECRETS_DIR.iterdir():
                if entry.name.startswith("..") and entry.name != "..data" and entry.is_dir():
                    dirs.append(entry)
    except OSError:
        pass
    return dirs


def _resolve_cookies_path(configured: str) -> Path | None:
    """Resolve configured cookies path, with fallback for Render /etc/secrets mounts."""
    cleaned = configured.strip().strip('"').strip("'").strip()
    if not cleaned:
        return None

    candidates: list[Path] = [Path(cleaned)]
    basename = Path(cleaned).name
    if basename:
        secret_candidate = _SECRETS_DIR / basename
        if secret_candidate not in candidates:
            candidates.append(secret_candidate)
        for data_dir in _secret_data_dirs():
            nested = data_dir / basename
            if nested not in candidates:
                candidates.append(nested)
        app_candidate = Path("/app") / basename
        if app_candidate not in candidates:
            candidates.append(app_candidate)

    for candidate in candidates:
        try:
            if candidate.is_file():
                if os.access(candidate, os.R_OK):
                    return candidate
                logger.warning(
                    "YTDLP_COOKIES_FILE exists but is not readable: %s",
                    candidate.name,
                )
        except OSError as exc:
            logger.warning(
                "Error checking YTDLP_COOKIES_FILE candidate %s: %s",
                candidate.name,
                type(exc).__name__,
            )

    # Fallback: check /etc/secrets for any cookie-like or .txt secret file.
    secrets_files: list[str] = []
    try:
        if _SECRETS_DIR.is_dir():
            entries = sorted(_SECRETS_DIR.iterdir(), key=lambda p: p.name.lower())
            secrets_files = [p.name for p in entries]
            for data_dir in _secret_data_dirs():
                try:
                    nested_entries = sorted(data_dir.iterdir(), key=lambda p: p.name.lower())
                except OSError:
                    nested_entries = []
                nested_names = ",".join(p.name for p in nested_entries)
                secrets_files.append(f"{data_dir.name}/:{nested_names}")
                entries.extend(nested_entries)
            preferred = [
                p for p in entries if p.is_file() and "cookie" in p.name.lower()
            ]
            fallback_txt = [
                p
                for p in entries
                if p.is_file() and p.suffix.lower() == ".txt" and p not in preferred
            ]
            for entry in [*preferred, *fallback_txt]:
                if os.access(entry, os.R_OK):
                    logger.info(
                        "Resolved yt-dlp cookies via /etc/secrets fallback: %s",
                        entry.name,
                    )
                    return entry
    except OSError as exc:
        logger.warning("Error scanning /etc/secrets: %s", type(exc).__name__)

    logger.warning(
        "YTDLP_COOKIES_FILE configured (%s) but no readable file found "
        "(secrets_dir_exists=%s, secrets_files=%s)",
        cleaned,
        _SECRETS_DIR.is_dir(),
        secrets_files,
    )
    return None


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
        path = _resolve_cookies_path(cookies)
        if path is not None:
            cookie_arg = path
            if path.is_symlink() or not os.access(path, os.W_OK):
                try:
                    cookie_arg = _writable_cookies_copy(path)
                except OSError as exc:
                    logger.warning(
                        "Could not copy read-only cookies file (%s); using original path",
                        type(exc).__name__,
                    )
                    cookie_arg = path
            args += ["--cookies", str(cookie_arg)]
    proxy = settings.ytdlp_proxy.strip()
    if proxy:
        args += ["--proxy", proxy]
    pot_url = settings.ytdlp_pot_provider_url.strip()
    if pot_url:
        args += ["--extractor-args", f"youtubepot-bgutilhttp:base_url={pot_url}"]
    token = settings.ytdlp_po_token.strip()
    yt_args: list[str] = []
    if "--cookies" in args:
        yt_args.append("player_client=tv,web_safari,ios;player_skip=webpage")
    if token:
        yt_args.append(f"po_token={token}")
    if yt_args:
        args += ["--extractor-args", "youtube:" + ";".join(yt_args)]
    return args
