from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any

from app.jobs.protocols import TrackState
from app.storage.local import LocalFilesystemStorage
from app.utils.filenames import archive_display_name, display_filename

_ELIGIBLE = {"COMPLETED", "PARTIALLY_COMPLETED"}


def archive_filename(job: dict[str, object]) -> str:
    return archive_display_name(
        str(job["playlist_title"]) if job.get("playlist_title") else None,
        str(job.get("format") or "mp3"),
        str(job.get("quality") or "192"),
    )


def build_manifest(job: dict[str, object]) -> dict[str, Any]:
    tracks = job.get("tracks")
    completed: list[dict[str, object]] = []
    failed: list[dict[str, object]] = []
    skipped: list[dict[str, object]] = []
    order: list[str] = []
    if isinstance(tracks, dict):
        rows: list[tuple[int, str, dict[str, object]]] = []
        for entry_id, row in tracks.items():
            if not isinstance(row, dict):
                continue
            position = row.get("position")
            if isinstance(position, int) and not isinstance(position, bool):
                pos = position
            else:
                pos = 10_000
            rows.append((pos, str(entry_id), row))
        rows.sort(key=lambda item: (item[0], item[1]))
        for pos, entry_id, row in rows:
            order.append(entry_id)
            state = str(row.get("state"))
            title = str(row["title"]) if row.get("title") else None
            actual = None
            display = None
            size = row.get("size_bytes") if isinstance(row.get("size_bytes"), int) else None
            path_raw = row.get("path")
            if isinstance(path_raw, str) and path_raw:
                suffix = Path(path_raw).suffix.lstrip(".") or "mp3"
                display = display_filename(pos if pos != 10_000 else 1, title, suffix)
                actual = suffix
            item: dict[str, object] = {
                "entry_id": entry_id,
                "position": pos if pos != 10_000 else None,
                "title": title,
                "state": state,
                "error": row.get("error"),
            }
            if state == TrackState.COMPLETED.value:
                item["display_name"] = display
                item["actual_format"] = actual
                item["size_bytes"] = size
                completed.append(item)
            elif state == TrackState.SKIPPED.value:
                skipped.append(item)
            else:
                failed.append(item)
    warnings = job.get("warnings")
    return {
        "playlist_title": job.get("playlist_title"),
        "requested_format": job.get("format"),
        "requested_quality": job.get("quality"),
        "job_status": job.get("state"),
        "track_order": order,
        "completed": completed,
        "failed": failed,
        "skipped": skipped,
        "warnings": warnings if isinstance(warnings, list) else [],
    }


def package_job(job: dict[str, object], storage: LocalFilesystemStorage) -> Path:
    job_id = str(job["job_id"])
    if str(job.get("state")) not in _ELIGIBLE | {"PACKAGING"}:
        raise ValueError("job not eligible for archive")
    dest = storage.archive_path(job_id)
    if storage.archive_ready(job_id):
        return dest
    storage.prepare(job_id)
    if not storage.preflight(64 * 1024):
        raise ValueError("storage quota")
    partial = dest.with_name("archive.zip.partial")
    if partial.exists():
        partial.unlink()
    manifest = build_manifest(job)
    tracks = job.get("tracks")
    try:
        with zipfile.ZipFile(
            partial,
            mode="w",
            compression=zipfile.ZIP_STORED,
            allowZip64=True,
        ) as zf:
            used_names: set[str] = set()
            if isinstance(tracks, dict):
                rows: list[tuple[int, str, dict[str, object]]] = []
                for entry_id, row in tracks.items():
                    if isinstance(row, dict) and row.get("state") == TrackState.COMPLETED.value:
                        position = row.get("position")
                        pos = (
                            position
                            if isinstance(position, int) and not isinstance(position, bool)
                            else 1
                        )
                        rows.append((pos, str(entry_id), row))
                rows.sort(key=lambda item: (item[0], item[1]))
                for pos, _entry_id, row in rows:
                    src = Path(str(row.get("path") or ""))
                    if not src.is_file() or src.is_symlink():
                        continue
                    if not storage.within_job_quota(job_id, src.stat().st_size):
                        raise ValueError("storage quota")
                    name = display_filename(
                        pos,
                        str(row["title"]) if row.get("title") else None,
                        src.suffix.lstrip(".") or "mp3",
                    )
                    unique = name
                    n = 2
                    while unique in used_names:
                        stem, dot, ext = name.rpartition(".")
                        unique = f"{stem} ({n}).{ext}" if dot else f"{name}-{n}"
                        n += 1
                    used_names.add(unique)
                    zf.write(src, arcname=unique)
            zf.writestr(
                "manifest.json",
                json.dumps(manifest, indent=2, ensure_ascii=False),
            )
        extra = partial.stat().st_size if partial.is_file() else 0
        over_job = not storage.within_job_quota(job_id, 0)
        over_out = not storage.within_output_quota(job_id, extra)
        if over_job or over_out:
            partial.unlink(missing_ok=True)
            raise ValueError("storage quota")
        partial.replace(dest)
    except Exception:
        partial.unlink(missing_ok=True)
        raise
    return dest
