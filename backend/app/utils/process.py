from __future__ import annotations

import os
import signal
import subprocess
import sys
from collections.abc import Sequence


def run_subprocess(
    argv: Sequence[str],
    *,
    timeout_s: float,
    max_output_bytes: int = 8_000_000,
) -> subprocess.CompletedProcess[bytes]:
    """Run argv with no shell. Kill the process tree on timeout."""
    kwargs: dict[str, object] = {
        "args": list(argv),
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
    }
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True

    proc = subprocess.Popen(**kwargs)  # type: ignore[call-overload]
    try:
        stdout, stderr = proc.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        kill_process_tree(proc.pid)
        try:
            stdout, stderr = proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            stdout, stderr = proc.communicate()
        raise
    if len(stdout) > max_output_bytes:
        stdout = stdout[:max_output_bytes]
    if len(stderr) > max_output_bytes:
        stderr = stderr[:max_output_bytes]
    return subprocess.CompletedProcess(list(argv), proc.returncode or 0, stdout, stderr)


def kill_process_tree(pid: int) -> None:
    if pid <= 0:
        return
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        return
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        try:
            os.kill(pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError):
            return
