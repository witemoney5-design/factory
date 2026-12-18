"""Recommended posting time, always with its basis (CONTRACT.md, "Manual publishing mode").

Before real data exists the basis is a labelled assumption. Once the owner has entered enough statistics
(ops_manual_stats, observed at least MIN_AGE_H after publishing), the hour comes from the owner's own numbers per
weekday and hour, with the sample size stated. Unknown views (NULL) are skipped, never counted as 0.
"""
from __future__ import annotations

import datetime as dt
import math
from zoneinfo import ZoneInfo

from pipelines import common
from pipelines.growth import db as gdb

MIN_AGE_H = 48          # Assumption: views observed earlier than 48 h after posting are not comparable
MIN_PUBLICATIONS = 6    # Assumption: below this, the owner's data is too thin to beat the default
MIN_PER_SLOT = 2
# Assumption (not a verified platform rule): no official, platform-wide "best time" was found in the YouTube or TikTok
# documentation read for T-054. Early evening local time is a common creator heuristic; midday and late evening are
# used for a second and third daily slot.
DEFAULT_HOURS = {"youtube_shorts": [18, 12, 21], "tiktok": [19, 13, 21], "youtube_long": [17, 12, 20]}
ASSUMPTION = ("Assumption: no verified platform-wide best time; FACTORY's default is early evening in your time zone "
              "({tz}). YouTube Studio and TikTok Studio show when your own audience is online once you have viewers; "
              "after {need} publications with views entered at least {age} h after posting, this switches to your own "
              "statistics. Data so far: {n} publication(s) with usable stats on this platform.")


def _tz() -> ZoneInfo:
    try:
        return ZoneInfo(common.settings().get("timezone") or "UTC")
    except Exception:
        return ZoneInfo("UTC")


def _parse(ts: str | None) -> dt.datetime | None:
    if not ts:
        return None
    try:
        d = dt.datetime.fromisoformat(ts)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def observations(con, platform: str) -> list[dict]:
    """One row per publication on `platform`: published time and the latest view count observed >= MIN_AGE_H later."""
    if not (gdb.table_exists(con, "ops_publications") and gdb.table_exists(con, "ops_manual_stats")):
        return []
    out = []
    for p in con.execute("SELECT item_id, published_at FROM ops_publications WHERE platform=?", (platform,)):
        pub = _parse(p["published_at"])
        if pub is None:
            continue
        best = None
        for s in con.execute("SELECT observed_at, views FROM ops_manual_stats WHERE item_id=? AND platform=? AND views IS NOT NULL "
                             "ORDER BY observed_at DESC", (p["item_id"], platform)):
            obs = _parse(s["observed_at"])
            if obs and (obs - pub).total_seconds() >= MIN_AGE_H * 3600:
                best = {"item_id": p["item_id"], "published_at": pub, "views": int(s["views"]), "observed_at": obs}
                break
        if best:
            out.append(best)
    return out


def _median(xs):
    xs = sorted(xs)
    m = len(xs) // 2
    return xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2


def slot_stats(obs: list[dict], tz: ZoneInfo) -> list[dict]:
    buckets: dict = {}
    for o in obs:
        loc = o["published_at"].astimezone(tz)
        buckets.setdefault((loc.weekday(), loc.hour), []).append(o["views"])
    rows = [{"weekday": k[0], "hour": k[1], "n": len(v), "median_views": _median(v)} for k, v in buckets.items()]
    return sorted(rows, key=lambda r: (-r["median_views"], -r["n"]))


WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _next(now_l: dt.datetime, hour: int, weekday: int | None, taken: set[str]) -> dt.datetime:
    d = now_l.replace(minute=0, second=0, microsecond=0)
    for _ in range(24 * 60):
        d += dt.timedelta(hours=1)
        if d.hour == hour and (weekday is None or d.weekday() == weekday) and d.isoformat() not in taken:
            return d
    return d


def recommend(platform: str, con, *, taken: set[str] | None = None, now: dt.datetime | None = None) -> dict:
    """{recommended_time, recommendation_basis, slot_iso, mode, sample} for the next free slot on `platform`."""
    tz = _tz()
    now_l = (now or dt.datetime.now(dt.timezone.utc)).astimezone(tz)
    taken = taken or set()
    obs = observations(con, platform)
    slots = slot_stats(obs, tz)
    usable = [s for s in slots if s["n"] >= MIN_PER_SLOT]
    if len(obs) >= MIN_PUBLICATIONS and len(usable) >= 2:
        best = usable[0]
        d = _next(now_l, best["hour"], best["weekday"], taken)
        others = "; ".join(f"{WEEKDAYS[s['weekday']]} {s['hour']:02d}:00 median {s['median_views']:g} (n={s['n']})" for s in usable[1:4])
        basis = (f"Your entered stats (owner-entered, measured): {WEEKDAYS[best['weekday']]} {best['hour']:02d}:00 had the highest "
                 f"median views, {best['median_views']:g} (n={best['n']}), across {len(obs)} publications observed at least "
                 f"{MIN_AGE_H} h after posting. Next best: {others or 'none with enough data'}.")
        mode = "owner_stats"
    else:
        try:
            cad = float(common.settings().get("cadence_videos_per_day") or 1)
        except (TypeError, ValueError):
            cad = 1.0
        hours = DEFAULT_HOURS.get(platform, [18])[:max(1, min(3, math.ceil(cad)))]
        cands = [_next(now_l, h, None, taken) for h in hours]
        d = min(cands)
        basis = ASSUMPTION.format(tz=tz.key, need=MIN_PUBLICATIONS, age=MIN_AGE_H, n=len(obs))
        mode = "assumption"
    return {"recommended_time": f"{WEEKDAYS[d.weekday()]} {d:%Y-%m-%d %H:%M} {tz.key}", "recommendation_basis": basis,
            "slot_iso": d.isoformat(), "mode": mode, "sample": {"publications_with_stats": len(obs), "slots": slots[:10]}}


def taken_slots(con, platform: str, exclude_item: str) -> set[str]:
    """Slots already recommended to other inbox items that are not yet published on this platform."""
    published = set()
    if gdb.table_exists(con, "ops_publications"):
        published = {r[0] for r in con.execute("SELECT item_id FROM ops_publications WHERE platform=?", (platform,))}
    out = set()
    for iid, plats in gdb.latest_packages(con).items():
        p = plats.get(platform)
        if iid != exclude_item and iid not in published and p and p["metadata"].get("recommended_slot_iso"):
            out.add(p["metadata"]["recommended_slot_iso"])
    return out
