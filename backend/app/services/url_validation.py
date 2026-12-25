from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse, urlunparse

from app.utils.errors import AppError

_MAX_URL_LEN = 2048
_ALLOWED_HOSTS = frozenset(
    {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "youtu.be",
        "www.youtu.be",
    }
)
_PLAYLIST_ID = re.compile(r"^(PL|OLAK5uy_|RDCLAK5uy_)[A-Za-z0-9_-]{10,64}$")
_VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_UNSUPPORTED_PREFIXES = ("RD", "WL", "LL", "UU", "FL")


@dataclass(frozen=True)
class NormalizedPlaylistUrl:
    canonical_url: str
    playlist_id: str
    playlist_type: str
    host: str


def normalize_playlist_url(raw: str | None) -> NormalizedPlaylistUrl:
    if raw is None or not str(raw).strip():
        raise AppError("INVALID_URL")
    text = str(raw).strip()
    if len(text) > _MAX_URL_LEN:
        raise AppError("INVALID_URL")
    if any(ch.isspace() for ch in text):
        raise AppError("INVALID_URL")
    parsed = urlparse(text)
    if parsed.scheme.lower() != "https":
        raise AppError("INVALID_URL")
    if parsed.username is not None or parsed.password is not None:
        raise AppError("INVALID_URL")
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host or host not in _ALLOWED_HOSTS:
        raise AppError("UNSUPPORTED_SOURCE")
    if _host_is_ip(host):
        raise AppError("INVALID_URL")
    query = parse_qs(parsed.query, keep_blank_values=False)
    list_ids = query.get("list", [])
    playlist_id = list_ids[0] if list_ids else ""
    path = (parsed.path or "").rstrip("/")
    if not playlist_id:
        raise AppError("INVALID_URL")
    if not playlist_id.startswith("RDCLAK5uy_") and playlist_id.startswith(_UNSUPPORTED_PREFIXES):
        raise AppError("UNSUPPORTED_PLAYLIST_TYPE")
    if not _PLAYLIST_ID.match(playlist_id):
        raise AppError("INVALID_URL")
    if host in {"youtu.be", "www.youtu.be"}:
        if not playlist_id:
            raise AppError("INVALID_URL")
    elif path not in {"/playlist", "/watch"}:
        raise AppError("INVALID_URL")
    playlist_type = "music" if host == "music.youtube.com" else "standard"
    if host == "music.youtube.com":
        canonical = urlunparse(
            ("https", "music.youtube.com", "/playlist", "", f"list={playlist_id}", "")
        )
    else:
        canonical = urlunparse(
            ("https", "www.youtube.com", "/playlist", "", f"list={playlist_id}", "")
        )
    return NormalizedPlaylistUrl(
        canonical_url=canonical,
        playlist_id=playlist_id,
        playlist_type=playlist_type,
        host=host,
    )


def canonicalize_watch_url(video_id: str) -> str:
    if not _VIDEO_ID.match(video_id):
        raise AppError("INVALID_URL")
    return f"https://www.youtube.com/watch?v={video_id}"


def _host_is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False
