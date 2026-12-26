from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.core.binaries import deno_binary, ffmpeg_binary, ffprobe_binary, ytdlp_auth_args
from app.core.config import Settings
from app.services.media_formats import AudioFormat, AudioQuality, validate_format_quality
from app.services.url_validation import canonicalize_watch_url
from app.utils.errors import AppError, classify_ffmpeg_error, classify_ytdlp_error
from app.utils.filenames import internal_name
from app.utils.process import run_subprocess

logger = logging.getLogger(__name__)

_MAX_ART_BYTES = 2 * 1024 * 1024


@dataclass
class ProcessedTrack:
    path: Path
    format: str
    codec: str | None
    duration_seconds: float | None
    size_bytes: int
    display_extension: str


class MediaProcessor:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def download_audio(self, video_id: str, dest_dir: Path) -> Path:
        url = canonicalize_watch_url(video_id)
        binary = shutil.which("yt-dlp") or shutil.which("yt-dlp.exe")
        if binary is None:
            raise AppError("DOWNLOAD_FAILED")
        dest_dir.mkdir(parents=True, exist_ok=True)
        out_tmpl = str(dest_dir / "%(id)s.%(ext)s")
        deno = deno_binary(self._settings)
        argv = [
            binary,
            "--no-playlist",
            "--no-progress",
            "--no-warnings",
            "--retries",
            "2",
            "--fragment-retries",
            "2",
            "-f",
            "bestaudio/best/b*",
            "-o",
            out_tmpl,
            "--",
            url,
        ]
        if deno:
            argv[1:1] = ["--js-runtimes", f"deno:{deno}", "--remote-components", "ejs:github"]
        auth = ytdlp_auth_args(self._settings)
        if auth:
            argv[1:1] = auth
        try:
            completed = run_subprocess(
                argv, timeout_s=float(self._settings.max_track_duration_seconds)
            )
        except subprocess.TimeoutExpired as exc:
            raise AppError("TRACK_TIMEOUT") from exc
        if completed.returncode != 0:
            stderr_text = completed.stderr.decode("utf-8", errors="replace")
            err_lines = [ln.strip() for ln in stderr_text.splitlines() if ln.strip()]
            first_err = next(
                (ln for ln in err_lines if "ERROR:" in ln),
                err_lines[-1] if err_lines else "",
            )
            logger.warning(
                "yt-dlp download failed (cookies_used=%s, po_token_used=%s, "
                "proxy_used=%s, pot_provider_used=%s): %s",
                "--cookies" in auth,
                bool(self._settings.ytdlp_po_token.strip()),
                "--proxy" in auth,
                "youtubepot-bgutilhttp" in " ".join(auth),
                re.sub(r"https?://\S+", "<url>", first_err)[:240],
            )
            raise classify_ytdlp_error(stderr_text)
        matches = list(dest_dir.glob(f"{video_id}.*"))
        files = [p for p in matches if p.is_file() and p.suffix != ".part"]
        if not files:
            raise AppError("DOWNLOAD_FAILED")
        return files[0]

    def process_local_audio(
        self,
        source: Path,
        *,
        entry_id: str,
        output_dir: Path,
        fmt: str,
        quality: str,
        title: str | None,
        artist: str | None,
        album: str | None,
        track_number: int | None,
    ) -> ProcessedTrack:
        fmt_v, quality_v = validate_format_quality(fmt, quality)
        if not source.is_file() or source.stat().st_size == 0:
            raise AppError("VERIFICATION_FAILED")
        ffmpeg = ffmpeg_binary(self._settings)
        ffprobe = ffprobe_binary(self._settings)
        if not ffmpeg or not ffprobe:
            raise AppError("CONVERSION_FAILED")
        output_dir.mkdir(parents=True, exist_ok=True)
        ext = _output_ext(fmt_v, source)
        dest = output_dir / internal_name(entry_id, ext)
        tmp = dest.with_name(f"{dest.stem}.partial{dest.suffix}")
        try:
            self._convert(ffmpeg, source, tmp, fmt_v, quality_v)
            info = self._probe(ffprobe, tmp)
            if not info.get("has_audio"):
                raise AppError("VERIFICATION_FAILED")
            duration = info.get("duration")
            if (
                isinstance(duration, (int, float))
                and duration > float(self._settings.max_track_duration_seconds)
            ):
                raise AppError("TRACK_TOO_LONG")
            self._embed_metadata(
                tmp,
                title=title,
                artist=artist,
                album=album,
                track_number=track_number,
            )
            size = tmp.stat().st_size
            if size == 0:
                raise AppError("VERIFICATION_FAILED")
            if size > self._settings.max_job_output_bytes:
                raise AppError("STORAGE_QUOTA")
            tmp.replace(dest)
        except Exception:
            tmp.unlink(missing_ok=True)
            dest.unlink(missing_ok=True)
            raise
        return ProcessedTrack(
            path=dest,
            format=fmt_v,
            codec=str(info.get("codec")) if info.get("codec") else None,
            duration_seconds=info.get("duration"),
            size_bytes=dest.stat().st_size,
            display_extension=ext,
        )

    def _convert(
        self,
        ffmpeg: str,
        source: Path,
        dest: Path,
        fmt: AudioFormat,
        quality: AudioQuality,
    ) -> None:
        argv = [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-threads",
            str(self._settings.ffmpeg_threads),
            "-i",
            str(source),
        ]
        argv.extend(_ffmpeg_audio_args(fmt, quality, source))
        argv.extend(["-vn", "-map_metadata", "-1", str(dest)])
        try:
            limit = min(300, self._settings.max_track_duration_seconds + 60)
            completed = run_subprocess(argv, timeout_s=limit)
        except subprocess.TimeoutExpired as exc:
            raise AppError("TRACK_TIMEOUT") from exc
        if completed.returncode != 0:
            stderr_text = completed.stderr.decode("utf-8", errors="replace")
            raise classify_ffmpeg_error(stderr_text)

    def _probe(self, ffprobe: str, path: Path) -> dict[str, Any]:
        argv = [
            ffprobe,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_streams",
            "-show_format",
            str(path),
        ]
        try:
            completed = run_subprocess(argv, timeout_s=30)
        except subprocess.TimeoutExpired as exc:
            raise AppError("VERIFICATION_FAILED") from exc
        if completed.returncode != 0:
            raise AppError("VERIFICATION_FAILED")
        try:
            payload = json.loads(completed.stdout.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AppError("VERIFICATION_FAILED") from exc
        streams = payload.get("streams") if isinstance(payload, dict) else None
        if not isinstance(streams, list):
            raise AppError("VERIFICATION_FAILED")
        audio = next(
            (s for s in streams if isinstance(s, dict) and s.get("codec_type") == "audio"),
            None,
        )
        duration = None
        if isinstance(payload, dict):
            fmt = payload.get("format")
            if isinstance(fmt, dict) and fmt.get("duration"):
                try:
                    duration = float(fmt["duration"])
                except (TypeError, ValueError):
                    duration = None
        return {
            "has_audio": audio is not None,
            "codec": audio.get("codec_name") if isinstance(audio, dict) else None,
            "duration": duration,
        }

    def _embed_metadata(
        self,
        path: Path,
        *,
        title: str | None,
        artist: str | None,
        album: str | None,
        track_number: int | None,
    ) -> None:
        try:
            from mutagen import File as MutagenFile
        except ImportError:
            return
        audio = MutagenFile(str(path), easy=True)
        if audio is None:
            return
        if title:
            audio["title"] = [title[:200]]
        if artist:
            audio["artist"] = [artist[:200]]
        if album:
            audio["album"] = [album[:200]]
        if track_number is not None:
            audio["tracknumber"] = [str(track_number)]
        audio.save()


def _output_ext(fmt: AudioFormat, source: Path) -> str:
    if fmt == "mp3":
        return "mp3"
    if fmt == "m4a":
        return "m4a"
    suffix = source.suffix.lower().lstrip(".")
    if suffix in {"m4a", "mp3", "opus", "ogg", "webm", "wav", "flac", "aac"}:
        return suffix
    return "m4a"


def _ffmpeg_audio_args(fmt: AudioFormat, quality: AudioQuality, source: Path) -> list[str]:
    """Allowlisted flags only. Never upgrade claimed bitrate beyond the selected quality."""
    if fmt == "original":
        if source.suffix.lower() in {".m4a", ".aac", ".mp3", ".opus"}:
            return ["-c:a", "copy"]
        return ["-c:a", "aac", "-b:a", "192k"]
    if fmt == "mp3":
        return ["-c:a", "libmp3lame", "-b:a", f"{quality}k"]
    if quality == "original":
        if source.suffix.lower() in {".m4a", ".aac"}:
            return ["-c:a", "copy"]
        return ["-c:a", "aac", "-b:a", "192k"]
    return ["-c:a", "aac", "-b:a", f"{quality}k"]
