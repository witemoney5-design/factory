"""Resource monitor: CPU, RAM (cgroup v2 aware, v1 and /proc/meminfo fallback), disk of HOME and repo.

sample() is cheap: CPU use is the delta of /proc/stat against the previous sample kept in
HOME/state/ops_cpu.json (a 0.3 s probe only when there is no recent previous sample); directory sizes
use `du` under nice at most once an hour. Every value is a common.metric. The watchdog stores samples in
ops_resources.

CLI: python3 -m pipelines.ops.resources
"""
from __future__ import annotations

import json, os, shutil, subprocess, time
from pathlib import Path

from pipelines import common
from pipelines.ops.db import init_db

CG = Path(os.environ.get("FACTORY_CGROUP_ROOT", "/sys/fs/cgroup"))
DIR_SIZE_EVERY_S = 3600


def _read(p: Path) -> str | None:
    try:
        return p.read_text().strip()
    except OSError:
        return None


def _cgroup_v2_dir() -> Path | None:
    """The process's own cgroup v2 directory, if the unified hierarchy is mounted at CG."""
    if not (CG / "cgroup.controllers").exists():
        return None
    rel = "/"
    for line in (_read(Path("/proc/self/cgroup")) or "").splitlines():
        if line.startswith("0::"):
            rel = line[3:] or "/"
    d = CG / rel.lstrip("/")
    # walk up until a directory with memory.max (the root has none; use memory.current at least)
    while d != CG and not (d / "memory.max").exists():
        d = d.parent
    return d


def memory() -> dict:
    meminfo = {}
    for line in (_read(Path("/proc/meminfo")) or "").splitlines():
        k, _, v = line.partition(":")
        parts = v.split()
        if parts:
            meminfo[k] = int(parts[0]) * 1024
    host_total = meminfo.get("MemTotal")
    host_avail = meminfo.get("MemAvailable")
    d = _cgroup_v2_dir()
    if d is not None:
        cur = _read(d / "memory.current")
        mx = _read(d / "memory.max")
        if cur and cur.isdigit():
            limit = int(mx) if mx and mx.isdigit() else host_total
            used = int(cur)
            # page cache that can be reclaimed is not pressure: subtract inactive_file like `docker stats`
            for line in (_read(d / "memory.stat") or "").splitlines():
                if line.startswith("inactive_file "):
                    used = max(0, used - int(line.split()[1]))
            src = f"cgroup v2 {d}" + ("" if mx and mx.isdigit() else " (no limit: host total)")
            return {"used_bytes": common.metric(used, "measured", src),
                    "total_bytes": common.metric(limit, "measured", src),
                    "used_pct": common.metric(round(100 * used / limit, 1) if limit else None,
                                              "measured" if limit else "unavailable", src)}
    if host_total and host_avail is not None:
        used = host_total - host_avail
        src = "/proc/meminfo (MemTotal - MemAvailable)"
        return {"used_bytes": common.metric(used, "measured", src),
                "total_bytes": common.metric(host_total, "measured", src),
                "used_pct": common.metric(round(100 * used / host_total, 1), "measured", src)}
    na = common.metric(None, "unavailable", "no cgroup or /proc/meminfo")
    return {"used_bytes": na, "total_bytes": na, "used_pct": na}


def _proc_stat() -> tuple[int, int] | None:
    line = (_read(Path("/proc/stat")) or "").splitlines()[:1]
    if not line or not line[0].startswith("cpu "):
        return None
    v = [int(x) for x in line[0].split()[1:]]
    idle = v[3] + (v[4] if len(v) > 4 else 0)
    return sum(v[:8]), idle


def cpu(state_file: Path | None = None) -> dict:
    state_file = state_file or common.path("state", "ops_cpu.json")
    now = _proc_stat()
    if now is None:
        na = common.metric(None, "unavailable", "/proc/stat unreadable")
        return {"used_pct": na, "load1": na, "cores": common.metric(os.cpu_count(), "measured", "os.cpu_count")}
    prev = None
    try:
        p = json.loads(state_file.read_text())
        if time.time() - p["t"] < 3600:
            prev = (p["total"], p["idle"])
    except (OSError, ValueError, KeyError):
        pass
    if prev is None or now[0] - prev[0] <= 0:
        time.sleep(0.3)
        prev, now = now, _proc_stat()
        window = "0.3 s probe"
    else:
        window = "since previous sample"
    state_file.write_text(json.dumps({"t": time.time(), "total": now[0], "idle": now[1]}))
    dt, di = now[0] - prev[0], now[1] - prev[1]
    pct = round(100 * (dt - di) / dt, 1) if dt > 0 else None
    try:
        load1 = os.getloadavg()[0]
        load = common.metric(round(load1, 2), "measured", "os.getloadavg")
    except OSError:
        load = common.metric(None, "unavailable", "no load average")
    quota = None
    d = _cgroup_v2_dir()
    if d is not None:
        mx = (_read(d / "cpu.max") or "").split()
        if len(mx) == 2 and mx[0] != "max":
            quota = round(int(mx[0]) / int(mx[1]), 2)
    return {"used_pct": common.metric(pct, "measured" if pct is not None else "unavailable", f"/proc/stat, {window}"),
            "load1": load,
            "cores": common.metric(os.cpu_count(), "measured", "os.cpu_count"),
            "cgroup_cpu_quota": common.metric(quota, "measured", "cgroup v2 cpu.max") if quota
            else common.metric(None, "unavailable", "no cgroup v2 CPU quota")}


def disk(p: Path) -> dict:
    try:
        u = shutil.disk_usage(p)
        src = f"statvfs {p}"
        return {"used_bytes": common.metric(u.used, "measured", src),
                "total_bytes": common.metric(u.total, "measured", src),
                "free_bytes": common.metric(u.free, "measured", src),
                "used_pct": common.metric(round(100 * u.used / u.total, 1), "measured", src)}
    except OSError as e:
        na = common.metric(None, "unavailable", str(e))
        return {"used_bytes": na, "total_bytes": na, "free_bytes": na, "used_pct": na}


def dir_size(p: Path, timeout: int = 30) -> dict:
    if not p.exists():
        return common.metric(None, "unavailable", f"{p} does not exist")
    try:
        r = subprocess.run(["nice", "-n", "15", "du", "-sxb", str(p)], capture_output=True, text=True, timeout=timeout)
        if r.returncode in (0, 1) and r.stdout.split():
            note = f"du -sxb {p}" + (" (some entries unreadable)" if r.returncode else "")
            return common.metric(int(r.stdout.split()[0]), "measured", note)
        return common.metric(None, "unavailable", f"du failed: {r.stderr[:200]}")
    except (OSError, subprocess.TimeoutExpired) as e:
        return common.metric(None, "unavailable", f"du: {e}")


def _last_dir_sizes() -> dict | None:
    try:
        con = init_db()
        rows = con.execute("SELECT name, value, source, note, ts FROM ops_resources WHERE name IN ('home_bytes','repo_bytes') "
                           "AND ts >= ? ORDER BY ts DESC LIMIT 2",
                           (time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - DIR_SIZE_EVERY_S)),)).fetchall()
        con.close()
    except Exception:
        return None
    got = {r["name"]: common.metric(r["value"], r["source"], f"{r['note']} at {r['ts']}") for r in rows}
    return got if len(got) == 2 else None


def sample(include_dirs: bool = True) -> dict:
    home = common.HOME
    out = {"ts": common.now(), "cpu": cpu(), "memory": memory(),
           "disk_home": disk(home if home.exists() else home.parent),
           "disk_repo": disk(common.ROOT)}
    if include_dirs:
        cached = _last_dir_sizes()
        out["home_bytes"] = cached["home_bytes"] if cached else dir_size(home)
        out["repo_bytes"] = cached["repo_bytes"] if cached else dir_size(common.ROOT)
        out["dir_sizes_cached"] = bool(cached)
    return out


FLAT = {  # ops_resources name -> (path in sample, unit)
    "cpu_pct": (("cpu", "used_pct"), "%"),
    "load1": (("cpu", "load1"), ""),
    "mem_used_bytes": (("memory", "used_bytes"), "B"),
    "mem_total_bytes": (("memory", "total_bytes"), "B"),
    "mem_pct": (("memory", "used_pct"), "%"),
    "disk_home_pct": (("disk_home", "used_pct"), "%"),
    "disk_home_free_bytes": (("disk_home", "free_bytes"), "B"),
    "disk_repo_pct": (("disk_repo", "used_pct"), "%"),
    "home_bytes": (("home_bytes",), "B"),
    "repo_bytes": (("repo_bytes",), "B"),
}


def store(s: dict, keep_days: int = 30) -> None:
    con = init_db()
    for name, (keys, unit) in FLAT.items():
        m = s
        for k in keys:
            m = m.get(k) if isinstance(m, dict) else None
        if not isinstance(m, dict):
            continue
        if name in ("home_bytes", "repo_bytes") and s.get("dir_sizes_cached"):
            continue  # a cached value: already stored
        con.execute("INSERT INTO ops_resources(ts,name,value,unit,source,note) VALUES(?,?,?,?,?,?)",
                    (s["ts"], name, m.get("value"), unit, m["source"], m.get("note", "")))
    cutoff = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - keep_days * 86400))
    con.execute("DELETE FROM ops_resources WHERE ts < ?", (cutoff,))
    con.close()


def latest() -> dict:
    """Most recent stored value per resource, as metrics (unavailable when never sampled)."""
    try:
        con = init_db()
        rows = con.execute("SELECT r.* FROM ops_resources r JOIN (SELECT name, MAX(ts) ts FROM ops_resources GROUP BY name) m "
                           "ON r.name=m.name AND r.ts=m.ts").fetchall()
        con.close()
    except Exception as e:
        return {"error": common.metric(None, "unavailable", str(e))}
    got = {r["name"]: common.metric(r["value"], r["source"] if r["value"] is not None else "unavailable",
                                    f"{r['note']} (sampled {r['ts']})") for r in rows}
    return {n: got.get(n, common.metric(None, "unavailable", "never sampled: run the watchdog")) for n in FLAT}


if __name__ == "__main__":
    print(json.dumps(sample(), indent=1))
