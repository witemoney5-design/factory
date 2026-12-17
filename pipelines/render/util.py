"""Small shared helpers for the render subsystem: subprocess running, ffprobe, hashing, heavy lock, resource sampling.

Stdlib only. ffmpeg/ffprobe/npx are called as subprocesses.
"""
from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import subprocess
import threading
import time
from pathlib import Path

from pipelines import common

FFMPEG = os.environ.get("FACTORY_FFMPEG", "ffmpeg")
FFPROBE = os.environ.get("FACTORY_FFPROBE", "ffprobe")
REMOTION_PROJECT = Path(os.environ.get("FACTORY_REMOTION_PROJECT", "/home/user/my-video"))


def js_round(x: float) -> int:
    """JavaScript Math.round (halves round up), used by the composition for frame positions."""
    import math
    return int(math.floor(x + 0.5))


def run(cmd: list[str], *, cwd=None, timeout=None, check=True, env=None) -> subprocess.CompletedProcess:
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, timeout=timeout, capture_output=True, text=True, env=env)
    if check and r.returncode != 0:
        raise RuntimeError(f"command failed ({r.returncode}): {' '.join(map(str, cmd))[:300]}\n{r.stderr[-2000:]}")
    return r


def ffprobe(file) -> dict:
    r = run([FFPROBE, "-v", "error", "-show_format", "-show_streams", "-count_packets", "-of", "json", str(file)])
    return json.loads(r.stdout)


def stream(probe: dict, kind: str) -> dict | None:
    return next((s for s in probe.get("streams", []) if s.get("codec_type") == kind), None)


def frame_rate(s: dict) -> float:
    num, _, den = (s.get("avg_frame_rate") or s.get("r_frame_rate") or "0/1").partition("/")
    try:
        return float(num) / float(den or 1) if float(den or 1) else 0.0
    except ValueError:
        return 0.0


def video_frames(file) -> int:
    v = stream(ffprobe(file), "video")
    return int(v.get("nb_read_packets") or v.get("nb_frames") or 0) if v else 0


_hash_memo: dict[tuple, str] = {}


def file_hash(p) -> str:
    """sha256 of a file's bytes, memoised by (path, size, mtime_ns)."""
    p = Path(p)
    st = p.stat()
    key = (str(p.resolve()), st.st_size, st.st_mtime_ns)
    if key not in _hash_memo:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        _hash_memo[key] = h.hexdigest()
    return _hash_memo[key]


def tree_hash(paths, *, suffixes=None) -> str:
    """sha256 over (relative path, file hash) of every file under the given paths (files or directories)."""
    h = hashlib.sha256()
    for root in paths:
        root = Path(root)
        if not root.exists():
            h.update(f"missing:{root}".encode())
            continue
        files = [root] if root.is_file() else sorted(p for p in root.rglob("*") if p.is_file())
        for f in files:
            if suffixes and f.suffix not in suffixes:
                continue
            h.update(str(f.relative_to(root.parent)).encode())
            h.update(file_hash(f).encode())
    return h.hexdigest()


def canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def sha(obj) -> str:
    return hashlib.sha256(canon(obj).encode()).hexdigest()


@contextlib.contextmanager
def heavy_lock(enabled: bool = True, path: str | None = None):
    """Hold the studio heavy lock (same flock(2) lock as `flock /home/user/studio/heavy.lock`).
    Yields the seconds spent waiting for it."""
    if not enabled:
        yield 0.0
        return
    t0 = time.monotonic()
    fd = os.open(path or common.HEAVY_LOCK, os.O_RDWR | os.O_CREAT, 0o666)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield time.monotonic() - t0
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def _cpu_busy() -> tuple[int, int]:
    with open("/proc/stat") as f:
        v = [int(x) for x in f.readline().split()[1:]]
    idle = v[3] + (v[4] if len(v) > 4 else 0)
    return sum(v) - idle, sum(v)


def _children(pid: int) -> list[int]:
    out = []
    try:
        for t in os.listdir(f"/proc/{pid}/task"):
            with open(f"/proc/{pid}/task/{t}/children") as f:
                out += [int(x) for x in f.read().split()]
    except OSError:
        pass
    return out


def _mem_kb(pid: int) -> tuple[int, int]:
    """(rss_kb, pss_kb) of one process."""
    rss = pss = 0
    try:
        with open(f"/proc/{pid}/smaps_rollup") as f:
            for line in f:
                if line.startswith("Rss:"):
                    rss = int(line.split()[1])
                elif line.startswith("Pss:"):
                    pss = int(line.split()[1])
    except OSError:
        pass
    return rss, pss


class ResourceMonitor:
    """Samples a process tree (rooted at this process) every `interval` s.

    Reports wall time, system-wide CPU utilisation (all cores, /proc/stat), CPU seconds of reaped children
    (getrusage) and the peak summed PSS and RSS of the descendant tree (RSS double-counts shared pages; PSS does not).
    """

    def __init__(self, interval: float = 0.5):
        self.interval = interval
        self.peak_pss_kb = self.peak_rss_kb = 0
        self._stop = threading.Event()

    def __enter__(self):
        self.t0 = time.monotonic()
        self.ru0 = os.getrusage(os.RUSAGE_CHILDREN)
        self.cpu0 = _cpu_busy()
        self._th = threading.Thread(target=self._loop, daemon=True)
        self._th.start()
        return self

    def _loop(self):
        me = os.getpid()
        while not self._stop.wait(self.interval):
            seen, todo = set(), _children(me)
            rss = pss = 0
            while todo:
                p = todo.pop()
                if p in seen:
                    continue
                seen.add(p)
                r, s = _mem_kb(p)
                rss += r
                pss += s
                todo += _children(p)
            self.peak_rss_kb = max(self.peak_rss_kb, rss)
            self.peak_pss_kb = max(self.peak_pss_kb, pss)

    def __exit__(self, *exc):
        self._stop.set()
        self._th.join()
        self.wall_s = time.monotonic() - self.t0
        ru = os.getrusage(os.RUSAGE_CHILDREN)
        self.child_cpu_s = (ru.ru_utime - self.ru0.ru_utime) + (ru.ru_stime - self.ru0.ru_stime)
        b1, t1 = _cpu_busy()
        self.system_cpu_util = (b1 - self.cpu0[0]) / max(1, t1 - self.cpu0[1])
        return False

    def result(self) -> dict:
        return {
            "wall_s": round(self.wall_s, 2),
            "system_cpu_util": round(self.system_cpu_util, 3),
            "child_cpu_s": round(self.child_cpu_s, 1),
            "child_cpu_util": round(self.child_cpu_s / max(1e-9, self.wall_s) / (os.cpu_count() or 1), 3),
            "peak_tree_pss_mb": round(self.peak_pss_kb / 1024, 1),
            "peak_tree_rss_mb": round(self.peak_rss_kb / 1024, 1),
        }
