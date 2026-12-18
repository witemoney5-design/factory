"""status() for the dashboard (CONTRACT.md "Status interface"): cheap, no network, every number a metric."""
from __future__ import annotations

import json

from pipelines import common


def status() -> dict:
    from . import db as rdb, profiles as prof
    con = rdb.connect()
    c = con.execute("SELECT COUNT(*) n, COALESCE(SUM(bytes),0) b FROM rnd_scene_cache").fetchone()
    runs = con.execute("SELECT COUNT(*) n, COALESCE(SUM(cache_hits),0) h, COALESCE(SUM(cache_misses),0) m FROM rnd_runs").fetchone()
    last = con.execute("SELECT episode, profile, mode, finished, wall_s, ok FROM rnd_runs ORDER BY id DESC LIMIT 1").fetchone()
    insp = con.execute("SELECT file, kind, ts, ok, failures, report FROM rnd_inspections ORDER BY id DESC LIMIT 10").fetchall()
    con.close()
    total = runs["h"] + runs["m"]
    out = {
        "quality_profile": prof.get()["name"],
        "scene_cache_entries": common.metric(c["n"], "measured", "rnd_scene_cache rows"),
        "scene_cache_mb": common.metric(round(c["b"] / 1e6, 1), "measured"),
        "renders": common.metric(runs["n"], "measured", "rnd_runs rows"),
        "scene_cache_hit_rate": common.metric(round(runs["h"] / total, 3) if total else None, "measured" if total else "unavailable",
                                              f"{runs['h']} hits / {total} scenes"),
        "last_render": None,
        "recent_checks": [],
    }
    if last:
        out["last_render"] = {"episode": last["episode"], "profile": last["profile"], "mode": last["mode"], "finished": last["finished"],
                              "ok": bool(last["ok"]), "wall_s": common.metric(last["wall_s"], "measured")}
    for r in insp:
        try:
            rep = json.loads(r["report"])
        except (TypeError, json.JSONDecodeError):
            rep = {}
        out["recent_checks"].append({"file": r["file"], "kind": r["kind"], "ts": r["ts"], "ok": bool(r["ok"]),
                                     "failed": rep.get("failed_checks") or rep.get("failures", [])})
    return out
