from __future__ import annotations

import re
import shutil
import time
from pathlib import Path
from typing import BinaryIO

from app.core.config import Settings

_JOB_ID = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
_RELATIVE = re.compile(r"^[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*$")


class LocalFilesystemStorage:
    def __init__(self, settings: Settings) -> None:
        self._root = Path(settings.storage_path).resolve()
        self._max_global = settings.max_global_storage_bytes
        self._max_job = settings.max_job_storage_bytes
        self._max_output = settings.max_job_output_bytes
        self._quarantine_ttl = settings.quarantine_ttl_seconds

    def writable(self) -> bool:
        try:
            self._root.mkdir(parents=True, exist_ok=True)
            (self._root / "jobs").mkdir(exist_ok=True)
            (self._root / "quarantine").mkdir(exist_ok=True)
            probe = self._root / ".write_probe"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            return True
        except OSError:
            return False

    def job_dir(self, job_id: str) -> Path:
        if not _JOB_ID.match(job_id):
            raise ValueError("invalid job id")
        jobs_root = (self._root / "jobs").resolve()
        path = (jobs_root / job_id).resolve()
        if path.parent != jobs_root:
            raise ValueError("invalid job path")
        self._reject_symlink(path)
        return path

    def prepare(self, job_id: str) -> Path:
        path = self.job_dir(job_id)
        path.mkdir(parents=True, exist_ok=True)
        self._reject_symlink(path)
        (path / "temporary").mkdir(exist_ok=True)
        (path / "completed").mkdir(exist_ok=True)
        return path

    def write_atomic(self, job_id: str, relative: str, data: bytes) -> Path:
        if not _RELATIVE.match(relative) or ".." in relative:
            raise ValueError("invalid relative path")
        if len(data) > self._max_job:
            raise ValueError("payload exceeds job storage quota")
        if not self.preflight(len(data)):
            raise ValueError("payload exceeds global storage quota")
        base = self.prepare(job_id)
        if self.job_usage_bytes(job_id) + len(data) > self._max_job:
            raise ValueError("payload exceeds job storage quota")
        target = (base / relative).resolve()
        if not target.is_relative_to(base):
            raise ValueError("path escapes job directory")
        target.parent.mkdir(parents=True, exist_ok=True)
        self._reject_symlink(target)
        partial = target.with_name(target.name + ".partial")
        partial.write_bytes(data)
        partial.replace(target)
        return target

    def open_stream(self, job_id: str, relative: str) -> BinaryIO:
        if not _RELATIVE.match(relative) or ".." in relative:
            raise ValueError("invalid relative path")
        base = self.job_dir(job_id)
        target = (base / relative).resolve()
        if not target.is_relative_to(base):
            raise ValueError("path escapes job directory")
        if not target.is_file() or target.is_symlink() or target.name.endswith(".partial"):
            raise FileNotFoundError(relative)
        return target.open("rb")

    def archive_path(self, job_id: str) -> Path:
        return self.job_dir(job_id) / "archive.zip"

    def archive_ready(self, job_id: str) -> bool:
        path = self.archive_path(job_id)
        return path.is_file() and not path.is_symlink() and path.stat().st_size > 22

    def invalidate_archive(self, job_id: str) -> None:
        try:
            path = self.job_dir(job_id)
        except ValueError:
            return
        for name in ("archive.zip", "archive.zip.partial"):
            item = path / name
            if item.is_symlink():
                item.unlink(missing_ok=True)
            elif item.is_file():
                item.unlink(missing_ok=True)

    def cleanup_temporary(self, job_id: str) -> None:
        temp = self.job_dir(job_id) / "temporary"
        if temp.is_symlink():
            temp.unlink(missing_ok=True)
            return
        if temp.exists():
            shutil.rmtree(temp, ignore_errors=True)
        temp.mkdir(exist_ok=True)

    def delete_job(self, job_id: str) -> None:
        path = self.job_dir(job_id)
        if path.is_symlink():
            path.unlink(missing_ok=True)
            return
        if path.exists():
            shutil.rmtree(path)

    def job_usage_bytes(self, job_id: str) -> int:
        path = self.job_dir(job_id)
        if not path.exists():
            return 0
        return self._walk_size(path)

    def output_usage_bytes(self, job_id: str) -> int:
        completed = self.job_dir(job_id) / "completed"
        archive = self.archive_path(job_id)
        total = 0
        if completed.exists() and not completed.is_symlink():
            total += self._walk_size(completed)
        if archive.is_file() and not archive.is_symlink():
            total += archive.stat().st_size
        return total

    def usage_bytes(self) -> int:
        if not self._root.exists():
            return 0
        return self._walk_size(self._root)

    def within_job_quota(self, job_id: str, extra: int = 0) -> bool:
        try:
            used = self.job_usage_bytes(job_id)
        except ValueError:
            return False
        return used + extra <= self._max_job and extra <= self._max_job

    def within_output_quota(self, job_id: str, extra: int = 0) -> bool:
        try:
            used = self.output_usage_bytes(job_id)
        except ValueError:
            return False
        return used + extra <= self._max_output

    def preflight(self, needed_bytes: int) -> bool:
        if needed_bytes < 0:
            return False
        if needed_bytes > self._max_job:
            return False
        try:
            self._root.mkdir(parents=True, exist_ok=True)
        except OSError:
            return False
        usage = self.usage_bytes()
        if usage + needed_bytes > self._max_global:
            return False
        disk = shutil.disk_usage(self._root)
        return disk.free > needed_bytes + (64 * 1024 * 1024)

    def scan_orphans(self) -> list[str]:
        """Delete job directories. In-memory jobs never survive restart, so all are orphans."""
        jobs_root = self._root / "jobs"
        removed: list[str] = []
        if not jobs_root.exists() or jobs_root.is_symlink():
            return removed
        for child in jobs_root.iterdir():
            if child.is_symlink():
                child.unlink(missing_ok=True)
                removed.append(child.name)
                continue
            if child.is_dir():
                shutil.rmtree(child, ignore_errors=True)
                removed.append(child.name)
        return removed

    def purge_unknown(self, known_ids: set[str]) -> list[str]:
        jobs_root = self._root / "jobs"
        removed: list[str] = []
        if not jobs_root.exists() or jobs_root.is_symlink():
            return removed
        for child in jobs_root.iterdir():
            if child.name in known_ids:
                continue
            if child.is_symlink():
                child.unlink(missing_ok=True)
                removed.append(child.name)
            elif child.is_dir():
                shutil.rmtree(child, ignore_errors=True)
                removed.append(child.name)
        return removed

    def sweep_quarantine(self) -> int:
        root = self._root / "quarantine"
        if not root.exists() or root.is_symlink():
            return 0
        cutoff = time.time() - self._quarantine_ttl
        removed = 0
        for child in root.iterdir():
            try:
                mtime = child.stat().st_mtime
            except OSError:
                continue
            if mtime > cutoff:
                continue
            if child.is_symlink() or child.is_file():
                child.unlink(missing_ok=True)
                removed += 1
            elif child.is_dir():
                shutil.rmtree(child, ignore_errors=True)
                removed += 1
        return removed

    def _walk_size(self, root: Path) -> int:
        total = 0
        if root.is_symlink():
            return 0
        for item in root.rglob("*"):
            if item.is_symlink():
                continue
            if item.is_file():
                total += item.stat().st_size
        return total

    def _reject_symlink(self, path: Path) -> None:
        current = path
        root = self._root
        while True:
            if current.is_symlink():
                raise ValueError("symlink rejected")
            if current == root or current.parent == current:
                break
            current = current.parent
            if not current.is_relative_to(root) and current != root:
                break
