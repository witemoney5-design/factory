"""Performance view for the learning loop: owner-entered stats plus optional read-only YouTube Analytics.

Sources:
- ops_manual_stats (T-055; source `owner-entered`): every observation, NULL kept as None (unknown, never 0);
- YouTube Analytics API v2, read-only, through prototypes/storyteller/analytics.py + yt_auth.py (T-046). Not connected
  yet: this module only READS the rows analytics.py has already stored (source `yt-api`) and never makes a network call.
Rows are joined to ops_publications (published_at, url) and rebuilt into grw_performance on each ingest.
"""
from __future__ import annotations

import datetime as dt
import os
import re
import sqlite3
from pathlib import Path

from pipelines import common
from pipelines.growth import db as gdb

STORYTELLER = common.ROOT / "prototypes" / "storyteller"
FIELDS = ("views", "likes", "comments", "shares", "saves", "avg_view_duration_s", "avg_percent_viewed", "followers_gained")


def youtube_analytics_status() -> dict:
    """Connection state of read-only YouTube Analytics (no network call)."""
    tok = Path(os.environ.get("YT_TOKEN_FILE", Path.home() / ".config/factory/yt-analytics-token.json"))
    if os.environ.get("YT_ANALYTICS_TOKEN") or tok.exists():
        return {"state": "token present (read-only scope yt-analytics.readonly); not verified by this check",
                "how": "python prototypes/storyteller/analytics.py sync"}
    return {"state": "not connected", "how": "owner runs 'python prototypes/storyteller/analytics.py auth client_secret.json' once (T-046)"}


def _parse(ts):
    try:
        d = dt.datetime.fromisoformat(ts)
        return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError):
        return None


def _engagement(r: dict):
    parts = [r.get("likes"), r.get("comments"), r.get("shares")]
    if r.get("views") in (None, 0) or any(p is None for p in parts):
        return None   # unknown stays unknown
    return round(sum(parts) / r["views"], 5)


def _video_id(url: str) -> str | None:
    m = re.search(r"(?:v=|youtu\.be/|/shorts/|/live/)([A-Za-z0-9_-]{6,})", url or "")
    return m.group(1) if m else None


def _yt_rows(pubs: list[dict]) -> tuple[list[dict], int]:
    db = Path(os.environ.get("LOTUS_ANALYTICS_DB", STORYTELLER / "analytics.db"))
    if not db.exists():
        return [], 0
    by_vid = {}
    for p in pubs:
        v = _video_id(p["url"]) if p["platform"].startswith("youtube") else None
        if v:
            by_vid[v] = p
    out, unmatched = [], 0
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        for r in con.execute("SELECT * FROM metrics WHERE source='yt-api'"):
            p = by_vid.get(r["video_id"])
            if not p:
                unmatched += 1
                continue
            out.append({"item_id": p["item_id"], "platform": p["platform"], "observed_at": r["fetched_at"], "source": "yt-api",
                        "views": r["views"], "likes": r["likes"], "comments": r["comments"], "shares": r["shares"], "saves": None,
                        "avg_view_duration_s": r["avg_view_s"],
                        "avg_percent_viewed": None if r["avg_view_pct"] is None else r["avg_view_pct"] * 100,
                        "followers_gained": r["subs"]})
    except sqlite3.Error:
        pass
    finally:
        con.close()
    return out, unmatched


def ingest() -> dict:
    """Rebuild grw_performance. Returns counts per source."""
    con = gdb.connect()
    pubs = [dict(r) for r in con.execute("SELECT * FROM ops_publications")] if gdb.table_exists(con, "ops_publications") else []
    pub_at = {(p["item_id"], p["platform"]): p for p in pubs}
    rows = []
    if gdb.table_exists(con, "ops_manual_stats"):
        for r in con.execute("SELECT * FROM ops_manual_stats ORDER BY observed_at, id"):
            d = dict(r)
            rows.append({**{k: d.get(k) for k in FIELDS}, "item_id": d["item_id"], "platform": d["platform"],
                         "observed_at": d["observed_at"], "source": d.get("source") or "owner-entered"})
    yt, unmatched = _yt_rows(pubs)
    rows += yt
    now = common.now()
    con.execute("BEGIN IMMEDIATE")
    con.execute("DELETE FROM grw_performance")
    for r in rows:
        p = pub_at.get((r["item_id"], r["platform"]))
        a, b = _parse(p["published_at"]) if p else None, _parse(r["observed_at"])
        age = round((b - a).total_seconds() / 3600, 1) if a and b else None
        con.execute("INSERT INTO grw_performance(item_id, platform, observed_at, source, published_at, url, age_hours, views, likes, "
                    "comments, shares, saves, avg_view_duration_s, avg_percent_viewed, followers_gained, engagement_rate, ingested) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (r["item_id"], r["platform"], r["observed_at"], r["source"], p["published_at"] if p else None,
                     p["url"] if p else None, age, *[r.get(k) for k in FIELDS], _engagement(r), now))
    con.execute("COMMIT")
    con.close()
    res = {"owner_entered": sum(1 for r in rows if r["source"] == "owner-entered"), "yt_api": len(yt), "yt_unmatched": unmatched,
           "youtube_analytics": youtube_analytics_status()["state"]}
    common.log("growth", "performance_ingested", **res)
    return res


def view(item_id: str | None = None, latest_only: bool = True) -> list[dict]:
    """Per item and platform (latest observation per source by default). Unknown values are None, never 0."""
    con = gdb.connect()
    q = "SELECT * FROM grw_performance" + (" WHERE item_id=?" if item_id else "") + " ORDER BY item_id, platform, source, observed_at"
    rows = [dict(r) for r in con.execute(q, (item_id,) if item_id else ())]
    con.close()
    if not latest_only:
        return rows
    last = {}
    for r in rows:
        last[(r["item_id"], r["platform"], r["source"])] = r
    out = []
    for r in last.values():
        out.append({**r, **{k: common.metric(r[k], "measured" if r[k] is not None else "unavailable",
                                             r["source"] if r[k] is not None else "not entered")
                            for k in FIELDS + ("engagement_rate",)}})
    return out
