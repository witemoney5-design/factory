"""ops_ tables. Every ops module calls init_db() before touching the database."""
from __future__ import annotations

from pipelines import common

SCHEMA = """
CREATE TABLE IF NOT EXISTS ops_approvals(
  id INTEGER PRIMARY KEY,
  item_type TEXT NOT NULL,
  item_id TEXT NOT NULL,
  decision TEXT NOT NULL CHECK(decision IN ('approve','reject','revise')),
  note TEXT,
  actor TEXT NOT NULL,
  ts TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ops_approvals_item ON ops_approvals(item_type, item_id, id);

CREATE TABLE IF NOT EXISTS ops_spend(
  id INTEGER PRIMARY KEY,
  ts TEXT NOT NULL,
  usd REAL NOT NULL,
  purpose TEXT NOT NULL,
  provider TEXT NOT NULL,
  evidence TEXT NOT NULL,          -- invoice / receipt / billing-API reference of the REAL charge
  recorded_by TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ops_incidents(
  id INTEGER PRIMARY KEY,
  opened TEXT NOT NULL,
  last_seen TEXT NOT NULL,
  resolved TEXT,
  status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','resolved')),
  severity TEXT NOT NULL CHECK(severity IN ('info','warning','critical')),
  kind TEXT NOT NULL,
  subject TEXT NOT NULL,
  detail TEXT,
  action TEXT,                     -- corrective action taken or recommended
  count INTEGER NOT NULL DEFAULT 1,
  resolved_by TEXT
);
CREATE INDEX IF NOT EXISTS ops_incidents_open ON ops_incidents(status, kind, subject);

CREATE TABLE IF NOT EXISTS ops_resources(
  ts TEXT NOT NULL,
  name TEXT NOT NULL,
  value REAL,
  unit TEXT,
  source TEXT NOT NULL,
  note TEXT
);
CREATE INDEX IF NOT EXISTS ops_resources_ts ON ops_resources(name, ts);

CREATE TABLE IF NOT EXISTS ops_sched_runs(
  id INTEGER PRIMARY KEY,
  job_id TEXT NOT NULL,
  slot TEXT NOT NULL,              -- the scheduled time this run satisfies (UTC ISO)
  started TEXT NOT NULL,
  finished TEXT,
  status TEXT NOT NULL,            -- running | ok | failed | unavailable | skipped_stop | abandoned | submitted
  mode TEXT,                       -- command | engine
  missed INTEGER NOT NULL DEFAULT 0,  -- slots missed before this one (caught up once)
  detail TEXT
);
CREATE INDEX IF NOT EXISTS ops_sched_runs_job ON ops_sched_runs(job_id, slot);

CREATE TABLE IF NOT EXISTS ops_backups(
  id INTEGER PRIMARY KEY,
  ts TEXT NOT NULL,
  path TEXT NOT NULL,
  bytes INTEGER,
  sha256 TEXT,
  verified TEXT,                   -- NULL | ok | failed
  verified_ts TEXT,
  detail TEXT
);

CREATE TABLE IF NOT EXISTS ops_memory(
  id INTEGER PRIMARY KEY,
  key TEXT UNIQUE NOT NULL,        -- sha1 of category+evidence+fact: ingest is idempotent
  category TEXT NOT NULL,
  subject TEXT,
  fact TEXT NOT NULL,
  source TEXT NOT NULL,            -- measured | verified | reported | assumption | owner-decision | record
  evidence TEXT NOT NULL,          -- repo path with #Lline or #/json/pointer, or a HOME path
  confidence TEXT NOT NULL CHECK(confidence IN ('high','medium','low')),
  origin TEXT NOT NULL,            -- ingest | runtime
  ts TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ops_memory_cat ON ops_memory(category);

CREATE TABLE IF NOT EXISTS ops_heartbeats(
  service TEXT PRIMARY KEY,
  ts TEXT NOT NULL,
  pid INTEGER,
  detail TEXT
);
-- Manual publishing mode (CONTRACT.md): owner buttons in the Content Inbox
CREATE TABLE IF NOT EXISTS ops_requests(
  id INTEGER PRIMARY KEY,
  item_id TEXT NOT NULL,
  kind TEXT NOT NULL CHECK(kind IN ('regenerate_package','regenerate_thumbnail','revise_video')),
  note TEXT,
  actor TEXT NOT NULL,
  ts TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','done','failed'))
);
CREATE INDEX IF NOT EXISTS ops_requests_item ON ops_requests(item_id, status);

CREATE TABLE IF NOT EXISTS ops_publications(
  id INTEGER PRIMARY KEY,
  item_id TEXT NOT NULL,
  platform TEXT NOT NULL CHECK(platform IN ('youtube_shorts','tiktok','youtube_long','instagram_reels')),
  url TEXT NOT NULL,
  published_at TEXT NOT NULL,
  actor TEXT NOT NULL,
  ts TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ops_publications_item ON ops_publications(item_id, platform);

CREATE TABLE IF NOT EXISTS ops_manual_stats(
  id INTEGER PRIMARY KEY,
  item_id TEXT NOT NULL,
  platform TEXT NOT NULL CHECK(platform IN ('youtube_shorts','tiktok','youtube_long','instagram_reels')),
  observed_at TEXT NOT NULL,
  views INTEGER, likes INTEGER, comments INTEGER, shares INTEGER, saves INTEGER,
  avg_view_duration_s REAL, avg_percent_viewed REAL, followers_gained INTEGER,
  note TEXT,
  actor TEXT NOT NULL,
  ts TEXT NOT NULL,
  source TEXT NOT NULL DEFAULT 'owner-entered'
);
CREATE INDEX IF NOT EXISTS ops_manual_stats_item ON ops_manual_stats(item_id, platform, observed_at);

-- which inbox items the owner has been notified about / has seen
CREATE TABLE IF NOT EXISTS ops_inbox_events(
  item_id TEXT PRIMARY KEY,
  first_seen TEXT NOT NULL,
  notified TEXT,
  opened TEXT
);
"""


def init_db(con=None):
    con = con or common.db()
    con.executescript(SCHEMA)
    from pipelines.growth.db import widen_platform_check   # T-067: instagram_reels on databases created earlier
    for t in ("ops_publications", "ops_manual_stats"):
        widen_platform_check(con, t)
    return con


def beat(service: str, detail: str = "") -> None:
    """Record that an ops service ran (dashboard, scheduler, watchdog, backup)."""
    import os
    con = init_db()
    con.execute("INSERT INTO ops_heartbeats(service, ts, pid, detail) VALUES(?,?,?,?) "
                "ON CONFLICT(service) DO UPDATE SET ts=excluded.ts, pid=excluded.pid, detail=excluded.detail",
                (service, common.now(), os.getpid(), detail))
    con.close()


def heartbeats() -> dict:
    con = init_db()
    rows = {r["service"]: dict(r) for r in con.execute("SELECT * FROM ops_heartbeats")}
    con.close()
    return rows
