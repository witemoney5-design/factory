"""Machine resources (CPU count, RAM limit from cgroup or /proc) and the heavy flock."""
from __future__ import annotations

import fcntl
import os
from pathlib import Path

from pipelines import common

GB = 1024 ** 3


def cpu_count() -> int:
    """CPUs this process may use: cgroup CPU quota, then affinity mask, then os.cpu_count()."""
    n = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else (os.cpu_count() or 1)
    quota = None
    try:  # cgroup v2
        q, period = Path("/sys/fs/cgroup/cpu.max").read_text().split()
        if q != "max":
            quota = int(q) / int(period)
    except (OSError, ValueError):
        try:  # cgroup v1
            q = int(Path("/sys/fs/cgroup/cpu/cpu.cfs_quota_us").read_text())
            period = int(Path("/sys/fs/cgroup/cpu/cpu.cfs_period_us").read_text())
            if q > 0:
                quota = q / period
        except (OSError, ValueError):
            pass
    if quota:
        n = min(n, max(1, int(quota)))
    return max(1, n)


def _meminfo(field: str) -> float | None:
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith(field + ":"):
                return int(line.split()[1]) * 1024 / GB
    except OSError:
        pass
    return None


def ram_limit_gb() -> float:
    """The smallest of: cgroup v2 memory.max, cgroup v1 memory.limit_in_bytes, MemTotal."""
    vals = []
    total = _meminfo("MemTotal")
    if total:
        vals.append(total)
    for p in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try:
            raw = Path(p).read_text().strip()
            if raw != "max" and int(raw) < (1 << 60):
                vals.append(int(raw) / GB)
        except (OSError, ValueError):
            pass
    return round(min(vals), 2) if vals else 4.0


def ram_available_gb() -> float | None:
    return _meminfo("MemAvailable")


def heavy_lock_path() -> str:
    return os.environ.get("FACTORY_HEAVY_LOCK", common.HEAVY_LOCK)


def heavy_lock_held_elsewhere(path: str | None = None) -> bool:
    """True when another process holds the heavy flock right now (non-blocking probe; released immediately)."""
    p = path or heavy_lock_path()
    try:
        fd = os.open(p, os.O_RDWR | os.O_CREAT, 0o644)
    except OSError:
        return False
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(fd, fcntl.LOCK_UN)
        return False
    except BlockingIOError:
        return True
    finally:
        os.close(fd)


def acquire_heavy(path: str | None = None) -> int:
    """Block until the heavy flock is ours and return the fd; closing it, or process exit, releases the lock.
    A blocking flock() is woken by the kernel as soon as the holder releases, so we compete fairly with the
    `flock` command used by the run-all*.sh queues (polling with LOCK_NB would mostly lose those races)."""
    p = path or heavy_lock_path()
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(p, os.O_RDWR | os.O_CREAT, 0o644)
    fcntl.flock(fd, fcntl.LOCK_EX)
    return fd
