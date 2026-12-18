"""grw_ tables (growth and distribution, T-054) in the shared FACTORY database.

Manual publishing mode (CONTRACT.md): FACTORY never uploads. grw_packages is what the Content Inbox (pipelines/ops/inbox.py)
reads; its columns follow the contract exactly. ops_requests / ops_publications / ops_manual_stats belong to T-055: this
package reads them and only updates ops_requests.status.
"""
from __future__ import annotations

import json
import sqlite3

from pipelines import common

SCHEMA = """
CREATE TABLE IF NOT EXISTS grw_packages(
  item_id TEXT NOT NULL,
  version INTEGER NOT NULL,
  platform TEXT NOT NULL CHECK(platform IN ('youtube_shorts','tiktok','youtube_long','instagram_reels')),
  video_path TEXT,
  thumbnail_path TEXT,
  title TEXT NOT NULL,
  title_alternatives TEXT NOT NULL DEFAULT '[]',
  description TEXT NOT NULL,
  hashtags TEXT NOT NULL DEFAULT '[]',
  pinned_comment TEXT,
  recommended_time TEXT,
  recommendation_basis TEXT,
  metadata TEXT NOT NULL DEFAULT '{}',
  checks TEXT NOT NULL DEFAULT '{}',
  created TEXT NOT NULL,
  PRIMARY KEY(item_id, version, platform)
);
-- one row per production FACTORY knows how to package (where its video and story are)
CREATE TABLE IF NOT EXISTS grw_items(
  item_id TEXT PRIMARY KEY,
  video_path TEXT NOT NULL,
  story_path TEXT,
  spec TEXT,
  registered TEXT NOT NULL
);
-- what this package did with each ops_requests row (the contract's status column only has open/done/failed)
CREATE TABLE IF NOT EXISTS grw_request_log(
  request_id INTEGER NOT NULL,
  ts TEXT NOT NULL,
  outcome TEXT NOT NULL,
  detail TEXT
);
-- normalised performance view for the learning loop (rebuilt by performance.ingest)
CREATE TABLE IF NOT EXISTS grw_performance(
  item_id TEXT NOT NULL,
  platform TEXT NOT NULL,
  observed_at TEXT NOT NULL,
  source TEXT NOT NULL,
  published_at TEXT,
  url TEXT,
  age_hours REAL,
  views INTEGER, likes INTEGER, comments INTEGER, shares INTEGER, saves INTEGER,
  avg_view_duration_s REAL, avg_percent_viewed REAL, followers_gained INTEGER,
  engagement_rate REAL,
  ingested TEXT NOT NULL
);
"""


def widen_platform_check(con, table: str) -> bool:
    """Databases created before instagram_reels (T-067) carry a CHECK without it: rebuild the table with the wider CHECK.
    Returns True when a rebuild happened. Safe to call repeatedly."""
    row = con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
    if not row or "instagram_reels" in row[0] or "'youtube_long')" not in row[0]:
        return False
    new_sql = row[0].replace("'youtube_long')", "'youtube_long','instagram_reels')", 1).replace(f"CREATE TABLE {table}", f"CREATE TABLE {table}__new", 1)
    new_sql = new_sql.replace(f"CREATE TABLE IF NOT EXISTS {table}", f"CREATE TABLE {table}__new", 1)
    idx = [r[0] for r in con.execute("SELECT sql FROM sqlite_master WHERE type='index' AND tbl_name=? AND sql IS NOT NULL", (table,))]
    con.execute("BEGIN IMMEDIATE")
    try:
        con.execute(new_sql)
        con.execute(f"INSERT INTO {table}__new SELECT * FROM {table}")
        con.execute(f"DROP TABLE {table}")
        con.execute(f"ALTER TABLE {table}__new RENAME TO {table}")
        for q in idx:
            con.execute(q)
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    return True


def connect() -> sqlite3.Connection:
    """A connection to the shared database with the grw_ tables present (common.HOME is read at call time)."""
    con = common.db()
    con.executescript(SCHEMA)
    widen_platform_check(con, "grw_packages")
    return con


init_db = connect


def table_exists(con, name: str) -> bool:
    return bool(con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone())


def jload(v, default):
    if v is None:
        return default
    try:
        return json.loads(v)
    except (TypeError, ValueError):
        return default


def latest_packages(con, item_id: str | None = None) -> dict:
    """{item_id: {platform: package dict}} for the highest version per item and platform."""
    q = ("SELECT p.* FROM grw_packages p JOIN (SELECT item_id, platform, MAX(version) v FROM grw_packages GROUP BY item_id, platform) m "
         "ON p.item_id=m.item_id AND p.platform=m.platform AND p.version=m.v")
    rows = con.execute(q + (" WHERE p.item_id=?" if item_id else ""), ((item_id,) if item_id else ())).fetchall()
    out: dict = {}
    for r in rows:
        d = dict(r)
        for k, dflt in (("title_alternatives", []), ("hashtags", []), ("metadata", {}), ("checks", {})):
            d[k] = jload(d.get(k), dflt)
        out.setdefault(d["item_id"], {})[d["platform"]] = d
    return out


def next_version(con, item_id: str) -> int:
    return int(con.execute("SELECT COALESCE(MAX(version),0) FROM grw_packages WHERE item_id=?", (item_id,)).fetchone()[0]) + 1
