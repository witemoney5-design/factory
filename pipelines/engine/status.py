"""Engine status for the dashboard (CONTRACT.md "Status interface"): cheap, local, every number wrapped in metric()."""
from __future__ import annotations

import time

from pipelines import common


def status() -> dict:
    m = common.metric
    try:
        from pipelines.engine import db, resources
        from pipelines.engine.runner import pool_limits
        con = db.connect()
    except Exception as e:  # noqa: BLE001
        return {"available": False, "error": str(e)}
    try:
        counts = {r["state"]: r["n"] for r in con.execute("SELECT state, COUNT(*) n FROM eng_tasks GROUP BY state")}
        g = lambda *s: sum(counts.get(x, 0) for x in s)  # noqa: E731
        cpu = resources.cpu_count()
        limits = pool_limits(cpu)
        active = {r["pool"]: r["n"] for r in con.execute(
            "SELECT pool, COUNT(*) n FROM eng_tasks WHERE state IN ('leased','running') GROUP BY pool")}
        queued = {r["pool"]: r["n"] for r in con.execute(
            "SELECT pool, COUNT(*) n FROM eng_tasks WHERE state IN ('pending','ready') GROUP BY pool")}
        pools = {}
        for p in sorted(set(active) | set(queued) | {k for k in limits if k != "*"}):
            lim = limits.get(p, limits["*"])
            pools[p] = {"active": m(active.get(p, 0), "measured"), "queued": m(queued.get(p, 0), "measured"),
                        "limit": m(lim, "verified", "settings pool_overrides or engine default"),
                        "utilisation": m(round(active.get(p, 0) / lim, 3) if lim else None, "measured" if lim else "unavailable")}
        by_kind = {r["kind"]: {"avg_s": m(round(r["avg"], 3), "measured", f"{r['n']} completed runs"), "runs": m(r["n"], "measured")}
                   for r in con.execute("SELECT kind, AVG(run_s) avg, COUNT(*) n FROM eng_runs WHERE outcome='done' AND run_s IS NOT NULL GROUP BY kind")}
        cs = con.execute("SELECT COALESCE(SUM(hits),0) h, COALESCE(SUM(misses),0) mi FROM eng_cache_stats").fetchone()
        lookups = cs["h"] + cs["mi"]
        runners = [dict(r) for r in con.execute("SELECT id, host, pid, state, heartbeat_at FROM eng_runners WHERE state='running' AND heartbeat_at > ?",
                                                (time.time() - 60,))]
        return {
            "available": True,
            "active": m(g("leased", "running"), "measured"),
            "queued": m(g("pending", "ready"), "measured"),
            "failed": m(g("failed"), "measured"),
            "blocked": m(g("blocked"), "measured"),
            "done": m(g("done"), "measured"),
            "cancelled": m(g("cancelled"), "measured"),
            "pools": pools,
            "avg_task_s_by_kind": by_kind,
            "cache_hit_rate": m(round(cs["h"] / lookups, 3) if lookups else None, "measured" if lookups else "unavailable",
                                f"{cs['h']} hits / {lookups} lookups"),
            "runners": m(len(runners), "measured", ", ".join(r["id"] for r in runners)),
            "capacity": {"cpu": m(cpu, "measured", "sched_getaffinity / cgroup quota"),
                         "ram_gb": m(resources.ram_limit_gb(), "measured", "min(cgroup limit, MemTotal)")},
            "stopped": common.stopped(),
        }
    finally:
        con.close()
