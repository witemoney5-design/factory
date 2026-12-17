"""Read-only access to real data: the storyteller analytics store, demo renders, owner-entered snapshots.
Nothing here invents a number: missing source -> None (callers label it unavailable)."""
from __future__ import annotations
import importlib.util, json, os, sqlite3, itertools
from pathlib import Path
from pipelines import common
from pipelines.business import db as bdb

ANALYTICS_PY = common.ROOT / "prototypes" / "storyteller" / "analytics.py"
# Platform-reported sources the analytics store can hold. Anything else is ignored, never counted.
SOURCE_LABEL = {"yt-api": "verified", "studio-csv": "measured"}


def analytics_path() -> Path:
    return Path(os.environ.get("LOTUS_ANALYTICS_DB", common.ROOT / "prototypes" / "storyteller" / "analytics.db"))


def demo_dir() -> Path:
    return Path(os.environ.get("FACTORY_DEMO_DIR", "/home/user/my-video/out/lotus"))


def demo_renders() -> list[dict]:
    d = demo_dir()
    if not d.is_dir():
        return []
    out = []
    for p in sorted(d.glob("*.mp4")):
        st = p.stat()
        if st.st_size > 0:
            out.append({"file": str(p), "bytes": st.st_size, "mtime": common._dt.datetime.fromtimestamp(st.st_mtime, common._dt.timezone.utc).isoformat(timespec="seconds")})
    return out


def _load_analytics_module():
    spec = importlib.util.spec_from_file_location("_factory_storyteller_analytics", ANALYTICS_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def analytics_videos():
    """Published videos with platform metrics from the existing analytics store (read-only). None if no store."""
    p = analytics_path()
    if not p.exists() or not ANALYTICS_PY.exists():
        return None
    try:
        c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        c.row_factory = sqlite3.Row
        vids = c.execute("SELECT video_id, story_id, tags FROM videos").fetchall()
        out = []
        scores = {}
        try:
            mod = _load_analytics_module()
            scores = {s["video_id"]: s["score"] for s in mod.video_scores()}
        except Exception:
            scores = {}
        for v in vids:
            m = c.execute("SELECT * FROM metrics WHERE video_id=? AND source IN ('yt-api','studio-csv') ORDER BY fetched_at DESC LIMIT 1", (v["video_id"],)).fetchone()
            ret = [(r[0], r[1]) for r in c.execute("SELECT ratio, watch FROM retention WHERE video_id=? ORDER BY ratio", (v["video_id"],))]
            try:
                tags = json.loads(v["tags"] or "{}")
            except json.JSONDecodeError:
                tags = {}
            rec = {"video_id": v["video_id"], "story_id": v["story_id"], "tags": tags, "retention": ret, "has_metrics": m is not None,
                   "score": scores.get(v["video_id"])}
            if m is not None:
                rec.update({k: m[k] for k in m.keys() if k != "video_id"})
                rec["label"] = SOURCE_LABEL[m["source"]]
            out.append(rec)
        c.close()
        return out
    except sqlite3.Error:
        return None


def video_metric(video, metric: str):
    """Per-video value for an experiment metric, or None if unavailable."""
    if not video or not video.get("has_metrics"):
        return None
    if metric == "score":
        return video.get("score")
    if metric == "retention_3s":
        return retention_at(video, 3)
    return video.get(metric)


def retention_at(video, seconds=None, ratio=None):
    ret = video.get("retention") or []
    if not ret:
        return None
    if ratio is None:
        dur = (video.get("tags") or {}).get("est_duration_s")
        if not dur:
            return None
        ratio = seconds / dur
    return min(ret, key=lambda r: abs(r[0] - ratio))[1]


def totals(videos):
    """Aggregate platform numbers across videos that have metrics."""
    have = [v for v in (videos or []) if v.get("has_metrics")]
    if not have:
        return None
    return {"views": sum(v.get("views") or 0 for v in have), "subs_gained": sum(v.get("subs") or 0 for v in have),
            "n_videos": len(have), "sources": sorted({v["source"] for v in have})}


def latest_channel_stats(con):
    if not bdb.table_exists(con, "biz_channel_stats"):
        return None
    r = con.execute("SELECT * FROM biz_channel_stats ORDER BY ts DESC, id DESC LIMIT 1").fetchone()
    return dict(r) if r else None


# ---- Manual publishing mode: the owner publishes; FACTORY reads what the dashboard recorded ----
def publications(con):
    """ops_publications rows (owner-pasted links), or None if the table does not exist."""
    return bdb.read(con, "ops_publications", "ORDER BY ts", limit=100000)


STAT_FIELDS = ["views", "likes", "comments", "shares", "saves", "avg_view_duration_s", "avg_percent_viewed", "followers_gained"]


def manual_stats(con):
    """Latest ops_manual_stats row per (item_id, platform). NULL stays None: unknown, never 0. None if no table."""
    rows = bdb.read(con, "ops_manual_stats", "ORDER BY observed_at, id", limit=100000)
    if rows is None:
        return None
    latest = {}
    for r in rows:
        latest[(r.get("item_id"), r.get("platform"))] = r
    return list(latest.values())


def item_metric(con, item_id: str, metric: str):
    """Per-video metric for an experiment: owner-entered stats first, then platform analytics. None = unknown."""
    for r in manual_stats(con) or []:
        if r.get("item_id") == item_id and r.get(metric) is not None:
            return r[metric]
    for v in analytics_videos() or []:
        if item_id in (v["video_id"], v.get("story_id")):
            val = video_metric(v, metric)
            if val is not None:
                return val
    return None


def release_totals(con, videos=None):
    """Releases and audience numbers from the allowed sources only. Each field None when unknown."""
    pubs = publications(con)
    manual = manual_stats(con)
    out = {"published": None, "views": None, "followers_gained": None, "sources": []}
    if pubs is not None:
        out["published"] = len({(p["item_id"], p["platform"]) for p in pubs}); out["sources"].append("ops_publications")
    t = totals(videos)
    if t:
        out["views"] = t["views"]; out["followers_gained"] = t["subs_gained"]; out["sources"].append("yt-analytics")
    if manual:
        mv = [r["views"] for r in manual if r.get("views") is not None]
        mf = [r["followers_gained"] for r in manual if r.get("followers_gained") is not None]
        if mv:
            out["views"] = max(out["views"] or 0, sum(mv)); out["sources"].append("owner-entered")
        if mf:
            out["followers_gained"] = max(out["followers_gained"] or 0, sum(mf))
    return out
