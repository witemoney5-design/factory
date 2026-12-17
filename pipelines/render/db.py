"""rnd_ tables (render subsystem) in the shared FACTORY database."""
from __future__ import annotations

import json
import sqlite3

from pipelines import common

SCHEMA = """
CREATE TABLE IF NOT EXISTS rnd_scene_cache (
  key TEXT PRIMARY KEY, episode TEXT, scene_index INTEGER, frame_start INTEGER, frame_end INTEGER,
  profile TEXT, file TEXT, bytes INTEGER, created TEXT, last_used TEXT, hits INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS rnd_runs (
  id INTEGER PRIMARY KEY, episode TEXT, profile TEXT, mode TEXT, started TEXT, finished TEXT,
  wall_s REAL, scenes INTEGER, cache_hits INTEGER, cache_misses INTEGER, output TEXT, ok INTEGER, detail TEXT
);
CREATE TABLE IF NOT EXISTS rnd_inspections (
  id INTEGER PRIMARY KEY, file TEXT, kind TEXT, ts TEXT, ok INTEGER, failures INTEGER, report TEXT
);
"""

_ready: set[str] = set()


def init_db() -> None:
    con = common.db()
    con.executescript(SCHEMA)
    con.close()


def connect() -> sqlite3.Connection:
    key = str(common.HOME)
    if key not in _ready:
        init_db()
        _ready.add(key)
    return common.db()


def record_run(**f) -> int:
    con = connect()
    cur = con.execute(
        "INSERT INTO rnd_runs(episode, profile, mode, started, finished, wall_s, scenes, cache_hits, cache_misses, output, ok, detail)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (f.get("episode"), f.get("profile"), f.get("mode"), f.get("started"), common.now(), f.get("wall_s"), f.get("scenes"),
         f.get("cache_hits", 0), f.get("cache_misses", 0), f.get("output"), int(bool(f.get("ok"))), json.dumps(f.get("detail", {}), default=str)),
    )
    return cur.lastrowid


def record_inspection(file: str, kind: str, report: dict) -> None:
    connect().execute(
        "INSERT INTO rnd_inspections(file, kind, ts, ok, failures, report) VALUES (?,?,?,?,?,?)",
        (file, kind, common.now(), int(bool(report.get("ok"))), len(report.get("failures", [])), json.dumps(report, default=str)),
    )
