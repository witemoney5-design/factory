"""Inbox feed: inbox-ready items, the content reserve against the owner's cadence, and published state.

An item is inbox-ready when its latest package passed technical inspection and every package check, on every platform
it was packaged for. Published state comes from ops_publications (the owner's "mark as published" with the pasted link).
The reserve counts ready items not yet published anywhere, the same rule as pipelines/ops/inbox.py, divided by the
owner's planned cadence `cadence_videos_per_day` (target 7 days; quality is never traded for the reserve).
"""
from __future__ import annotations

from pipelines import common
from pipelines.growth import db as gdb

CADENCE_KEY = "cadence_videos_per_day"
TARGET_DAYS = 7
LEVELS = (("GREEN", 7.0), ("YELLOW", 3.0), ("RED", 0.0))  # GREEN >= 7 days, YELLOW 3 to < 7, RED < 3


def _publications(con) -> dict:
    out: dict = {}
    if gdb.table_exists(con, "ops_publications"):
        for r in con.execute("SELECT item_id, platform, url, published_at FROM ops_publications ORDER BY ts"):
            out.setdefault(r["item_id"], {})[r["platform"]] = {"url": r["url"], "published_at": r["published_at"]}
    return out


def cadence() -> float | None:
    v = common.settings().get(CADENCE_KEY)
    try:
        v = float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None
    return v if v and v > 0 else None


def level(days: float | None) -> str | None:
    if days is None:
        return None
    return next(name for name, lo in LEVELS if days >= lo)


def inbox(con=None) -> dict:
    own = con is None
    con = con or gdb.connect()
    try:
        pk = gdb.latest_packages(con)
        pubs = _publications(con)
    finally:
        if own:
            con.close()
    items = []
    for iid, plats in pk.items():
        ready = all(p["checks"].get("ok") for p in plats.values())
        published = pubs.get(iid, {})
        items.append({
            "item_id": iid,
            "version": max(p["version"] for p in plats.values()),
            "title": next(iter(plats.values()))["title"],
            "ready": ready,
            "status": "ready" if ready else next((p["metadata"].get("inbox_status") for p in plats.values() if not p["checks"].get("ok")), "not ready"),
            "platforms": {p: {"title": v["title"], "recommended_time": v["recommended_time"], "thumbnail_path": v["thumbnail_path"],
                              "published": published.get(p)} for p, v in plats.items()},
            "published_on": sorted(published),
            "published_all": all(p in published for p in plats),
            "created": max(p["created"] for p in plats.values()),
        })
    items.sort(key=lambda x: (x["published_all"], not x["ready"], x["created"]), reverse=False)
    return {"items": items, "reserve": reserve(items)}


def reserve(items: list[dict]) -> dict:
    ready_unpub = [i for i in items if i["ready"] and not i["published_on"]]
    cad = cadence()
    n = len(ready_unpub)
    if cad is None:
        days, lvl = None, None
        dm = common.metric(None, "unavailable", f"set {CADENCE_KEY} (videos per day) in Controls")
    else:
        days = round(n / cad, 1)
        lvl = level(days)
        dm = common.metric(days, "measured", f"{n} ready and unpublished / {cad:g} per day planned")
    # production-priority signal for the engine: how urgently new productions are needed
    signal = {"RED": "high", "YELLOW": "elevated", "GREEN": "normal", None: "unknown"}[lvl]
    return {"ready_unpublished": common.metric(n, "measured", "inbox-ready items with no publication yet"),
            "cadence_per_day": common.metric(cad, "verified" if cad else "unavailable", f"owner setting {CADENCE_KEY}"),
            "days": dm, "level": lvl, "target_days": TARGET_DAYS, "production_priority": signal,
            "shortfall_items": common.metric(max(0, int(round(TARGET_DAYS * cad)) - n) if cad else None,
                                             "measured" if cad else "unavailable", "items needed to reach the 7-day target")}
