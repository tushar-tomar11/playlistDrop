from __future__ import annotations

import json
import logging
import shutil
import subprocess
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Literal

from app.core.binaries import deno_binary, ytdlp_auth_args
from app.core.config import Settings
from app.core.logging_config import log_event
from app.core.metrics import MetricsRegistry
from app.schemas.playlist import PlaylistPreview, TrackPreview
from app.services.url_validation import NormalizedPlaylistUrl, normalize_playlist_url
from app.utils.errors import AppError
from app.utils.process import run_subprocess

logger = logging.getLogger(__name__)

_THUMB_HOSTS = (
    "i.ytimg.com",
    "i1.ytimg.com",
    "i9.ytimg.com",
    "yt3.ggpht.com",
    "yt3.googleusercontent.com",
)


@dataclass
class _InflightExtraction:
    event: threading.Event = field(default_factory=threading.Event)
    result: PlaylistPreview | None = None
    error: BaseException | None = None


class PlaylistExtractor:
    def __init__(self, settings: Settings, metrics: MetricsRegistry | None = None) -> None:
        self._settings = settings
        self._metrics = metrics
        self._sema = threading.BoundedSemaphore(settings.playlist_resolve_max_concurrent)
        self._cache_lock = threading.Lock()
        self._cache: OrderedDict[str, tuple[float, PlaylistPreview]] = OrderedDict()
        self._inflight: dict[str, _InflightExtraction] = {}

    def clear_cache(self) -> None:
        with self._cache_lock:
            self._cache.clear()

    def cache_size(self) -> int:
        with self._cache_lock:
            return len(self._cache)

    def _get_cached(self, key: str) -> PlaylistPreview | None:
        if (
            self._settings.playlist_cache_ttl_seconds <= 0
            or self._settings.playlist_cache_max_entries <= 0
        ):
            return None
        now = time.time()
        with self._cache_lock:
            entry = self._cache.get(key)
            if entry is None:
                return None
            expires_at, preview = entry
            if expires_at <= now:
                del self._cache[key]
                return None
            self._cache.move_to_end(key)
            return preview.model_copy(deep=True)

    def _put_cached(self, key: str, preview: PlaylistPreview) -> None:
        ttl = self._settings.playlist_cache_ttl_seconds
        max_entries = self._settings.playlist_cache_max_entries
        if ttl <= 0 or max_entries <= 0:
            return
        with self._cache_lock:
            self._cache[key] = (time.time() + ttl, preview.model_copy(deep=True))
            self._cache.move_to_end(key)
            while len(self._cache) > max_entries:
                self._cache.popitem(last=False)

    def extract(self, raw_url: str) -> PlaylistPreview:
        started = time.perf_counter()
        normalized = normalize_playlist_url(raw_url)
        key = normalized.canonical_url

        cached = self._get_cached(key)
        if cached is not None:
            if self._metrics:
                self._metrics.record_extraction(
                    ok=True,
                    duration_ms=(time.perf_counter() - started) * 1000.0,
                    cache_hit=True,
                )
            return cached

        leader = False
        with self._cache_lock:
            inflight = self._inflight.get(key)
            if inflight is None:
                inflight = _InflightExtraction()
                self._inflight[key] = inflight
                leader = True

        if not leader:
            wait_s = float(self._settings.playlist_resolve_timeout_seconds) + 5.0
            inflight.event.wait(timeout=wait_s)
            if inflight.error is not None:
                raise inflight.error
            if inflight.result is not None:
                if self._metrics:
                    self._metrics.record_extraction(
                        ok=True,
                        duration_ms=(time.perf_counter() - started) * 1000.0,
                        cache_hit=True,
                    )
                return inflight.result.model_copy(deep=True)
            raise AppError("EXTRACTION_TIMEOUT")

        try:
            acquired = self._sema.acquire(timeout=self._settings.playlist_resolve_timeout_seconds)
            if not acquired:
                raise AppError("SOURCE_UNAVAILABLE")
            try:
                payload = self._invoke_ytdlp(normalized)
                preview = self.parse_dump(payload, normalized)
            finally:
                self._sema.release()
            self._put_cached(key, preview)
            inflight.result = preview
            if self._metrics:
                self._metrics.record_extraction(
                    ok=True,
                    duration_ms=(time.perf_counter() - started) * 1000.0,
                )
            return preview.model_copy(deep=True)
        except BaseException as exc:
            inflight.error = exc
            if self._metrics:
                rate_limited = isinstance(exc, AppError) and exc.code == "SOURCE_RATE_LIMITED"
                self._metrics.record_extraction(
                    ok=False,
                    duration_ms=(time.perf_counter() - started) * 1000.0,
                    rate_limited=rate_limited,
                )
            raise
        finally:
            with self._cache_lock:
                self._inflight.pop(key, None)
            inflight.event.set()

    def parse_dump(
        self, payload: dict[str, Any], normalized: NormalizedPlaylistUrl
    ) -> PlaylistPreview:
        entries = payload.get("entries")
        if entries is None:
            entries = []
        if not isinstance(entries, list):
            raise AppError("EXTRACTION_FAILED")

        playlist_count = payload.get("playlist_count")
        known_count = playlist_count if isinstance(playlist_count, int) else None
        if known_count is not None and known_count > self._settings.max_playlist_size:
            raise AppError("PLAYLIST_TOO_LARGE")

        bounded = entries[: self._settings.max_playlist_size]
        truncated = len(entries) > self._settings.max_playlist_size or (
            known_count is not None and known_count > len(bounded)
        )
        if truncated and known_count is not None and known_count > self._settings.max_playlist_size:
            raise AppError("PLAYLIST_TOO_LARGE")

        tracks: list[TrackPreview] = []
        for index, raw in enumerate(bounded, start=1):
            if not isinstance(raw, dict):
                continue
            tracks.append(self._track(raw, normalized.playlist_id, index))

        if not tracks:
            raise AppError("PLAYLIST_EMPTY")

        available = sum(1 for t in tracks if t.availability == "available")
        unavailable = sum(1 for t in tracks if t.availability == "unavailable")
        durations = [t.duration_seconds for t in tracks if t.duration_seconds is not None]
        unknown_duration = sum(1 for t in tracks if t.duration_seconds is None)
        warnings: list[str] = []
        if truncated:
            warnings.append("PLAYLIST_TRUNCATED")
        if unknown_duration:
            warnings.append("UNKNOWN_DURATIONS")
        if unavailable:
            warnings.append("UNAVAILABLE_TRACKS")

        thumb = _safe_thumb(payload.get("thumbnails") or payload.get("thumbnail"))
        playlist_type: Literal["standard", "music", "unlisted_public", "unknown"] = (
            "music" if normalized.playlist_type == "music" else "standard"
        )
        if payload.get("availability") == "unlisted":
            playlist_type = "unlisted_public"

        return PlaylistPreview(
            playlist_id=normalized.playlist_id,
            title=_optional_str(payload.get("title")),
            description=_optional_str(payload.get("description")),
            owner_name=_optional_str(payload.get("uploader") or payload.get("channel")),
            thumbnail_url=thumb,
            canonical_url=normalized.canonical_url,
            playlist_type=playlist_type,
            total_discovered=known_count if known_count is not None else len(entries),
            total_available=available,
            total_unavailable=unavailable,
            total_known_duration_seconds=sum(durations) if durations else None,
            unknown_duration_count=unknown_duration,
            truncated=truncated,
            warnings=warnings,
            tracks=tracks,
        )

    def _invoke_ytdlp(self, normalized: NormalizedPlaylistUrl) -> dict[str, Any]:
        binary = shutil.which("yt-dlp") or shutil.which("yt-dlp.exe")
        if binary is None:
            raise AppError("EXTRACTION_FAILED")
        deno = deno_binary(self._settings)
        argv: list[str] = [
            binary,
            "--skip-download",
            "--flat-playlist",
            "--dump-single-json",
            "--no-warnings",
            "--no-progress",
            "--socket-timeout",
            "15",
            "--playlist-end",
            str(self._settings.max_playlist_size + 1),
            "--",
            normalized.canonical_url,
        ]
        if deno:
            argv[1:1] = ["--js-runtimes", f"deno:{deno}"]
        auth = ytdlp_auth_args(self._settings)
        if auth:
            argv[1:1] = auth
        try:
            completed = run_subprocess(
                argv, timeout_s=float(self._settings.playlist_resolve_timeout_seconds)
            )
        except subprocess.TimeoutExpired as exc:
            log_event(
                logger,
                logging.INFO,
                "yt-dlp extraction timed out",
                stage="playlist_resolve",
                error_code="EXTRACTION_TIMEOUT",
            )
            raise AppError("EXTRACTION_TIMEOUT") from exc
        stderr_text = (completed.stderr or b"").decode("utf-8", errors="replace").lower()
        if completed.returncode != 0:
            raise _map_ytdlp_failure(stderr_text)
        try:
            payload = json.loads(completed.stdout.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AppError("EXTRACTION_FAILED") from exc
        if not isinstance(payload, dict):
            raise AppError("EXTRACTION_FAILED")
        return payload

    def _track(self, raw: dict[str, Any], playlist_id: str, position: int) -> TrackPreview:
        video_id = _optional_str(raw.get("id") or raw.get("url"))
        if video_id and video_id.startswith("http"):
            video_id = _optional_str(raw.get("id"))
        availability, reason = _availability(raw)
        duration = raw.get("duration")
        duration_s = int(duration) if isinstance(duration, (int, float)) and duration >= 0 else None
        return TrackPreview(
            entry_id=f"{playlist_id}:{position}:{video_id or 'unknown'}",
            source_video_id=video_id,
            position=position,
            title=_optional_str(raw.get("title")),
            artist=_optional_str(raw.get("uploader") or raw.get("channel") or raw.get("artists")),
            duration_seconds=duration_s,
            thumbnail_url=_safe_thumb(raw.get("thumbnails") or raw.get("thumbnail")),
            availability=availability,
            availability_reason=reason,
            canonical_url=(
                f"https://www.youtube.com/watch?v={video_id}" if video_id else None
            ),
        )


def _optional_str(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, list) and value:
        value = value[0]
    text = str(value).strip()
    if not text or text.lower() in {"na", "null", "none"}:
        return None
    return text[:500]


def _availability(
    raw: dict[str, Any],
) -> tuple[Literal["available", "unavailable", "unknown"], str | None]:
    flagged = str(raw.get("availability") or raw.get("live_status") or "").lower()
    title = str(raw.get("title") or "").lower()
    if raw.get("id") in {None, ""} and not raw.get("url"):
        return "unavailable", "MISSING_ID"
    if any(token in title for token in ("[deleted]", "[private]", "[unavailable]")):
        return "unavailable", "UNAVAILABLE"
    if flagged in {"private", "premium_only", "subscriber_only", "needs_auth"}:
        return "unavailable", "RESTRICTED"
    if flagged in {"unlisted", "public", "public_unlisted", ""}:
        return "available", None
    if flagged == "unavailable":
        return "unavailable", "UNAVAILABLE"
    return "unknown", None


def _safe_thumb(value: object) -> str | None:
    urls: list[str] = []
    if isinstance(value, str):
        urls = [value]
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, dict) and isinstance(item.get("url"), str):
                urls.append(str(item["url"]))
            elif isinstance(item, str):
                urls.append(item)
    for url in reversed(urls):
        if not url.startswith("https://"):
            continue
        host = url.split("/")[2].split(":")[0].lower()
        if any(host == allowed or host.endswith("." + allowed) for allowed in _THUMB_HOSTS):
            return url[:2000]
    return None


def _map_ytdlp_failure(stderr_text: str) -> AppError:
    if "429" in stderr_text or "http error 429" in stderr_text:
        return AppError("SOURCE_RATE_LIMITED")
    if "too many requests" in stderr_text:
        return AppError("SOURCE_RATE_LIMITED")
    if "404" in stderr_text or "does not exist" in stderr_text:
        return AppError("PLAYLIST_NOT_FOUND")
    if "unable to extract" in stderr_text:
        return AppError("PLAYLIST_NOT_FOUND")
    if "private playlist" in stderr_text or "this playlist is private" in stderr_text:
        return AppError("PLAYLIST_UNAVAILABLE")
    if "timed out" in stderr_text or "timeout" in stderr_text:
        return AppError("EXTRACTION_TIMEOUT")
    if "http error 5" in stderr_text:
        return AppError("SOURCE_UNAVAILABLE")
    return AppError("EXTRACTION_FAILED")
