"""Content Inbox data layer (CONTRACT.md "Manual publishing mode").

FACTORY never uploads: the owner publishes every video personally. This module
- reads finished packages from grw_packages (written by T-054; absent -> items are listed without packages),
- lists completed productions from the engine when it is installed (items without packages yet),
- writes the owner's buttons: ops_requests (regenerate / revise), ops_publications (mark as published,
  with the pasted URL) and ops_manual_stats (owner-entered statistics; blank = NULL, never 0),
- computes the reserve: days of inbox-ready content against the owner's planned cadence, target 7 days,
- resolves media paths for the dashboard, only inside allowed directories.
"""
from __future__ import annotations

import datetime as dt, json, math, os, re, sqlite3
from pathlib import Path
from urllib.parse import urlparse

from pipelines import common
from pipelines.ops.db import init_db

PLATFORMS = {"youtube_shorts": "YouTube Shorts", "tiktok": "TikTok", "youtube_long": "YouTube long-form",
             "instagram_reels": "Instagram Reels"}
REQUEST_KINDS = ("regenerate_package", "regenerate_thumbnail", "revise_video")
RESERVE_TARGET_DAYS = 7
CADENCE_KEY = "cadence_videos_per_day"   # owner setting; see controls.py
STAT_INT = ("views", "likes", "comments", "shares", "saves", "followers_gained")
STAT_REAL = ("avg_view_duration_s", "avg_percent_viewed")
MEDIA_EXT = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm",
             ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
# Platform reminders shown with each package (Assumption-level guidance: the owner checks the platform UI).
PLATFORM_NOTES = {
    "youtube_shorts": ["Set 'Altered or synthetic content' in YouTube Studio when the video shows realistic AI-generated "
                       "people or scenes (YouTube's disclosure setting).",
                       "Vertical 9:16, up to 3 minutes for Shorts."],
    "tiktok": ["Turn on the 'AI-generated content' label in TikTok's post settings for AI-generated visuals or voice.",
               "Paste hashtags into the caption; check music rights in the TikTok editor."],
    "youtube_long": ["Set 'Altered or synthetic content' in YouTube Studio when applicable.",
                     "Add chapters in the description when the video has sections."],
    "instagram_reels": ["Turn on Instagram's 'AI info' label when the video contains realistic AI-generated visuals (Assumption: check the label in the app).",
                        "Paste the caption and hashtags into the Reels share screen."],
}
URL_RULES = {
    "youtube_shorts": re.compile(r"^(www\.|m\.)?youtube\.com$|^youtu\.be$"),
    "youtube_long": re.compile(r"^(www\.|m\.)?youtube\.com$|^youtu\.be$"),
    "tiktok": re.compile(r"^(www\.|m\.|vm\.|vt\.)?tiktok\.com$"),
    "instagram_reels": re.compile(r"^(www\.)?instagram\.com$|^instagr\.am$"),
}


# ---------------------------------------------------------------- media access
def media_roots() -> list[Path]:
    """Directories media may be served from: FACTORY_HOME work areas plus FACTORY_MEDIA_DIRS (colon-separated).
    Never secrets/, backups/, state/, control/ or logs/."""
    h = common.HOME
    roots = [h / d for d in ("media", "renders", "render", "packages", "productions", "outputs", "cache", "tmp", "work")]
    roots += [Path(p) for p in os.environ.get("FACTORY_MEDIA_DIRS", "").split(":") if p.strip()]
    return [r.resolve() for r in roots]


FORBIDDEN = ("secrets", "backups", "state", "control", "logs")


def safe_media_path(p: str | None) -> Path | None:
    """Resolved path if it is an existing media file inside an allowed root, else None."""
    if not p:
        return None
    try:
        rp = Path(p)
        rp = (rp if rp.is_absolute() else common.HOME / rp).resolve(strict=True)
    except (OSError, RuntimeError, ValueError):
        return None
    if not rp.is_file() or rp.suffix.lower() not in MEDIA_EXT:
        return None
    home = common.HOME.resolve()
    for bad in FORBIDDEN:
        if rp.is_relative_to(home / bad):
            return None
    return rp if any(rp.is_relative_to(r) for r in media_roots()) else None


# ---------------------------------------------------------------- packages and items
def _table_exists(con, name: str) -> bool:
    return bool(con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone())


def _j(v, default):
    if v is None:
        return default
    if isinstance(v, (list, dict)):
        return v
    try:
        return json.loads(v)
    except (TypeError, ValueError):
        return default


def packages(con=None) -> tuple[dict, str | None]:
    """{item_id: {platform: latest package dict}} and None, or ({}, reason) when grw_packages is unavailable."""
    own = con is None
    con = con or init_db()
    try:
        if not _table_exists(con, "grw_packages"):
            return {}, "grw_packages not created yet (distribution packaging, T-054)"
        rows = con.execute("SELECT p.* FROM grw_packages p JOIN (SELECT item_id, platform, MAX(version) v FROM grw_packages "
                           "GROUP BY item_id, platform) m ON p.item_id=m.item_id AND p.platform=m.platform AND p.version=m.v "
                           "ORDER BY p.created DESC").fetchall()
    except sqlite3.Error as e:
        return {}, f"grw_packages unreadable: {e}"
    finally:
        if own:
            con.close()
    out: dict = {}
    for r in rows:
        d = dict(r)
        for k, dflt in (("title_alternatives", []), ("hashtags", []), ("metadata", {}), ("checks", {})):
            d[k] = _j(d.get(k), dflt)
        out.setdefault(d["item_id"], {})[d["platform"]] = d
    return out, None


def engine_productions(con) -> list[dict]:
    """Productions whose every engine task is done (read-only use of eng_tasks)."""
    try:
        if not _table_exists(con, "eng_tasks"):
            return []
        rows = con.execute("SELECT production_id, MAX(finished_at) f FROM eng_tasks WHERE production_id IS NOT NULL "
                           "GROUP BY production_id HAVING SUM(state!='done')=0 ORDER BY f DESC LIMIT 100").fetchall()
        return [{"item_id": r["production_id"],
                 "finished": dt.datetime.fromtimestamp(r["f"], dt.timezone.utc).isoformat(timespec="seconds") if r["f"] else None}
                for r in rows]
    except sqlite3.Error:
        return []


def items() -> dict:
    """Everything the inbox shows. Newest first; published-everywhere items last."""
    con = init_db()
    pk, pk_reason = packages(con)
    ids: dict[str, dict] = {}
    for iid, plats in pk.items():
        created = max((p.get("created") or "") for p in plats.values())
        ids[iid] = {"item_id": iid, "packages": plats, "created": created}
    for prod in engine_productions(con):
        ids.setdefault(prod["item_id"], {"item_id": prod["item_id"], "packages": {}, "created": prod["finished"] or ""})
    pubs: dict = {}
    for r in con.execute("SELECT * FROM ops_publications ORDER BY ts"):
        pubs.setdefault(r["item_id"], {})[r["platform"]] = dict(r)
    reqs: dict = {}
    for r in con.execute("SELECT * FROM ops_requests ORDER BY id DESC"):
        reqs.setdefault(r["item_id"], []).append(dict(r))
    stats: dict = {}
    for r in con.execute("SELECT * FROM ops_manual_stats ORDER BY observed_at DESC, id DESC"):
        stats.setdefault((r["item_id"], r["platform"]), []).append(dict(r))
    t = common.now()
    for iid in ids:  # remember when each item first appeared (for "new" badges and notifications)
        con.execute("INSERT OR IGNORE INTO ops_inbox_events(item_id, first_seen) VALUES(?,?)", (iid, t))
    seen = {r["item_id"]: dict(r) for r in con.execute("SELECT * FROM ops_inbox_events")}
    con.close()
    out = []
    for iid, it in ids.items():
        it["publications"] = pubs.get(iid, {})
        it["requests"] = reqs.get(iid, [])
        it["stats"] = {p: stats.get((iid, p), []) for p in PLATFORMS}
        it["new"] = not (seen.get(iid) or {}).get("opened")
        # ready only when every platform package passed inspection and text checks (T-054 writes checks.ok)
        it["ready"] = bool(it["packages"]) and all((pk.get("checks") or {}).get("ok", True) for pk in it["packages"].values())
        it["published_all"] = bool(it["packages"]) and all(p in it["publications"] for p in it["packages"])
        out.append(it)
    # ready and unpublished first, then not packaged yet, then published everywhere; newest first in each group
    groups: dict = {}
    for x in out:
        groups.setdefault((x["published_all"], not x["ready"]), []).append(x)
    ordered = []
    for k in sorted(groups):
        ordered += sorted(groups[k], key=lambda x: x["created"] or "", reverse=True)
    return {"items": ordered, "packages_reason": pk_reason}


def mark_opened(item_ids: list[str]) -> None:
    if not item_ids:
        return
    con = init_db()
    t = common.now()
    con.executemany("UPDATE ops_inbox_events SET opened=COALESCE(opened, ?) WHERE item_id=?", [(t, i) for i in item_ids])
    con.close()


def unseen_count() -> int:
    try:
        con = init_db()
        n = con.execute("SELECT COUNT(*) FROM ops_inbox_events WHERE opened IS NULL").fetchone()[0]
        con.close()
        return n
    except Exception:
        return 0


# ---------------------------------------------------------------- owner writes
def _owner(actor: str, what: str):
    if actor != "owner":
        common.log("ops", "inbox_write_refused", level="warning", actor=actor, what=what)
        raise PermissionError("only the owner writes the inbox tables")


def _item_id(item_id: str) -> str:
    item_id = (item_id or "").strip()
    if not item_id or len(item_id) > 200:
        raise ValueError("item_id is required")
    return item_id


def request(item_id: str, kind: str, note: str = "", *, actor: str) -> int:
    _owner(actor, "request")
    if kind not in REQUEST_KINDS:
        raise ValueError(f"kind must be one of {REQUEST_KINDS}")
    if kind == "revise_video" and not note.strip():
        raise ValueError("a revision request needs a note saying what to change")
    con = init_db()
    cur = con.execute("INSERT INTO ops_requests(item_id,kind,note,actor,ts,status) VALUES(?,?,?,?,?, 'open')",
                      (_item_id(item_id), kind, note.strip()[:2000], actor, common.now()))
    con.close()
    common.log("ops", "inbox_request", item_id=item_id, kind=kind)
    return cur.lastrowid


def validate_url(platform: str, url: str) -> str:
    if platform not in PLATFORMS:
        raise ValueError(f"platform must be one of {list(PLATFORMS)}")
    url = (url or "").strip()
    u = urlparse(url)
    if u.scheme != "https" or not u.netloc or u.username or u.password or u.port:
        raise ValueError("paste the full https:// link of the published video")
    host = u.hostname or ""
    if not URL_RULES[platform].match(host):
        want = {"tiktok": "tiktok.com", "instagram_reels": "instagram.com"}.get(platform, "youtube.com or youtu.be")
        raise ValueError(f"a {PLATFORMS[platform]} link must be on {want}")
    if len(url) > 500 or (host.endswith("youtu.be") and len(u.path) < 2) or (not host.endswith("youtu.be") and u.path in ("", "/")
                                                                           and "v=" not in u.query):
        raise ValueError("that link does not point to a video")
    return url


def _parse_when(s: str | None, default_now: bool = True) -> str:
    s = (s or "").strip()
    if not s:
        if default_now:
            return common.now()
        raise ValueError("a date is required")
    try:
        d = dt.datetime.fromisoformat(s)
    except ValueError:
        raise ValueError("dates look like 2026-12-17 or 2026-12-17T18:30")
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    if d > dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1):
        raise ValueError("that date is in the future")
    return d.astimezone(dt.timezone.utc).isoformat(timespec="seconds")


def publish(item_id: str, platform: str, url: str, published_at: str | None = None, *, actor: str) -> int:
    _owner(actor, "publication")
    url = validate_url(platform, url)
    con = init_db()
    cur = con.execute("INSERT INTO ops_publications(item_id,platform,url,published_at,actor,ts) VALUES(?,?,?,?,?,?)",
                      (_item_id(item_id), platform, url, _parse_when(published_at), actor, common.now()))
    con.close()
    common.log("ops", "inbox_published", item_id=item_id, platform=platform)
    return cur.lastrowid


def _num(name: str, raw, integer: bool):
    """Blank -> None (unknown). Never turns a blank into 0."""
    if raw is None:
        return None
    s = str(raw).strip().replace(",", "").replace("\u202f", "").replace(" ", "")
    if s == "":
        return None
    try:
        v = float(s.rstrip("%"))
    except ValueError:
        raise ValueError(f"{name.replace('_', ' ')} must be a number (or blank if unknown)")
    if not math.isfinite(v) or v < 0:
        raise ValueError(f"{name.replace('_', ' ')} cannot be negative")
    if integer:
        if v != int(v):
            raise ValueError(f"{name.replace('_', ' ')} must be a whole number")
        return int(v)
    return v


def add_stats(item_id: str, platform: str, fields: dict, observed_at: str | None = None, note: str = "", *, actor: str) -> int:
    _owner(actor, "stats")
    if platform not in PLATFORMS:
        raise ValueError(f"platform must be one of {list(PLATFORMS)}")
    vals = {k: _num(k, fields.get(k), True) for k in STAT_INT}
    vals.update({k: _num(k, fields.get(k), False) for k in STAT_REAL})
    if vals["avg_percent_viewed"] is not None and vals["avg_percent_viewed"] > 1000:
        raise ValueError("average % viewed looks wrong")
    if all(v is None for v in vals.values()):
        raise ValueError("enter at least one number")
    con = init_db()
    cols = list(vals)
    cur = con.execute(f"INSERT INTO ops_manual_stats(item_id,platform,observed_at,{','.join(cols)},note,actor,ts,source) "
                      f"VALUES(?,?,?,{','.join('?' * len(cols))},?,?,?, 'owner-entered')",
                      (_item_id(item_id), platform, _parse_when(observed_at), *[vals[c] for c in cols], note.strip()[:1000],
                       actor, common.now()))
    con.close()
    common.log("ops", "inbox_stats", item_id=item_id, platform=platform, fields=[k for k, v in vals.items() if v is not None])
    return cur.lastrowid


# ---------------------------------------------------------------- reserve
def reserve(data: dict | None = None) -> dict:
    """Days of inbox-ready, not-yet-published content against the owner's planned cadence (target 7 days)."""
    data = data or items()
    ready = [i for i in data["items"] if i["ready"] and not i["publications"]]
    n = common.metric(len(ready), "measured", "inbox items with a package and no publication yet")
    cad = common.settings().get(CADENCE_KEY)
    try:
        cad = float(cad) if cad not in (None, "") else None
    except (TypeError, ValueError):
        cad = None
    if not cad or cad <= 0:
        days = common.metric(None, "unavailable", "set your planned cadence (videos per day) in Controls")
        cadm = common.metric(None, "unavailable", "planned cadence not set")
    else:
        days = common.metric(round(len(ready) / cad, 1), "measured", f"{len(ready)} ready / {cad:g} per day planned")
        cadm = common.metric(cad, "verified", "owner setting " + CADENCE_KEY)
    return {"ready_items": n, "cadence_per_day": cadm, "days": days,
            "target_days": common.metric(RESERVE_TARGET_DAYS, "verified", "owner target when capacity permits")}
