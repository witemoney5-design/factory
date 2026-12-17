"""biz_ tables and defensive readers for other subsystems' tables."""
from __future__ import annotations
import sqlite3
from pipelines import common

SCHEMA = """
CREATE TABLE IF NOT EXISTS biz_objectives(
  id TEXT PRIMARY KEY, title TEXT, description TEXT, metric_key TEXT, target REAL, comparator TEXT, data_source TEXT, ord INTEGER);
CREATE TABLE IF NOT EXISTS biz_milestones(
  id TEXT PRIMARY KEY, phase TEXT, ord INTEGER, title TEXT, definition TEXT, metric_key TEXT, comparator TEXT,
  target REAL, unit TEXT, data_source TEXT, manual INTEGER DEFAULT 0,
  status TEXT DEFAULT 'pending' CHECK(status IN ('pending','achieved')), achieved_at TEXT, evidence TEXT, actor TEXT);
CREATE TABLE IF NOT EXISTS biz_experiments(
  id TEXT PRIMARY KEY, title TEXT, hypothesis TEXT, variable TEXT, comparison_group TEXT,
  arms TEXT, metrics TEXT, primary_metric TEXT, observation_days INTEGER, min_n_per_arm INTEGER,
  status TEXT CHECK(status IN ('proposed','approved','running','concluded','abandoned')),
  proposed_by TEXT, origin TEXT, approved_by TEXT, created_at TEXT, started_at TEXT, concluded_at TEXT,
  result TEXT, outcome TEXT, confidence TEXT, limitations TEXT, recommended_action TEXT);
CREATE TABLE IF NOT EXISTS biz_experiment_videos(
  experiment_id TEXT, arm TEXT, video_id TEXT, added_at TEXT, PRIMARY KEY(experiment_id, video_id));
CREATE TABLE IF NOT EXISTS biz_revenue(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, month TEXT, usd REAL, source TEXT CHECK(source IN ('owner_entered','api')),
  reference TEXT NOT NULL, note TEXT, actor TEXT);
CREATE TABLE IF NOT EXISTS biz_channel_stats(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, subscribers INTEGER, views INTEGER, returning_viewers INTEGER,
  source TEXT CHECK(source IN ('owner_entered','api')), reference TEXT NOT NULL, actor TEXT);
CREATE TABLE IF NOT EXISTS biz_plan_items(
  id TEXT PRIMARY KEY, ord INTEGER, day_from INTEGER, day_to INTEGER, title TEXT, tasks TEXT, gate TEXT,
  gate_status TEXT DEFAULT 'pending' CHECK(gate_status IN ('pending','passed','failed')), gate_evidence TEXT, decided_at TEXT, actor TEXT);
CREATE TABLE IF NOT EXISTS biz_state(key TEXT PRIMARY KEY, value TEXT);
"""


def init_db(con=None):
    from pipelines.business import objectives, plan30
    con = con or common.db()
    con.executescript(SCHEMA)
    objectives.seed(con)
    plan30.seed(con)
    return con


def table_exists(con, name: str) -> bool:
    return con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def columns(con, name: str) -> list[str]:
    if not table_exists(con, name):
        return []
    return [r[1] for r in con.execute(f'PRAGMA table_info("{name}")')]


def tables_with_prefix(con, prefix: str) -> list[str]:
    return [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE ? ESCAPE '\\'",
                                      (prefix.replace("_", "\\_") + "%",))]


def read(con, table: str, where: str = "", params=(), limit: int = 1000):
    """Rows of another subsystem's table, or None when it does not exist (-> unavailable)."""
    if not table_exists(con, table):
        return None
    try:
        return [dict(r) for r in con.execute(f'SELECT * FROM "{table}" {where} LIMIT {int(limit)}', params)]
    except sqlite3.Error:
        return None
