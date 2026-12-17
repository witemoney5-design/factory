"""Engine tables (prefix eng_) in the shared FACTORY database. See pipelines/CONTRACT.md."""
from __future__ import annotations

import json
import time
from contextlib import contextmanager

from pipelines import common

STATES = ("pending", "ready", "leased", "running", "done", "failed", "blocked", "cancelled")
ACTIVE = ("leased", "running")
QUEUED = ("pending", "ready")
TERMINAL = ("done", "failed", "cancelled")

SCHEMA = """
CREATE TABLE IF NOT EXISTS eng_graphs(
  id TEXT PRIMARY KEY,
  idempotency_key TEXT UNIQUE NOT NULL,
  production_id TEXT,
  meta TEXT,
  created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS eng_tasks(
  id TEXT PRIMARY KEY,
  graph_id TEXT NOT NULL REFERENCES eng_graphs(id),
  name TEXT NOT NULL,
  kind TEXT NOT NULL,
  module TEXT,
  params TEXT NOT NULL,
  params_hash TEXT NOT NULL,
  priority INTEGER NOT NULL DEFAULT 0,
  state TEXT NOT NULL CHECK(state IN ('pending','ready','leased','running','done','failed','blocked','cancelled')),
  pool TEXT NOT NULL DEFAULT 'default',
  cpu REAL NOT NULL DEFAULT 1,
  ram_gb REAL NOT NULL DEFAULT 0.5,
  heavy INTEGER NOT NULL DEFAULT 0,
  cacheable INTEGER NOT NULL DEFAULT 0,
  attempts INTEGER NOT NULL DEFAULT 0,
  max_retries INTEGER NOT NULL DEFAULT 0,
  timeout_s REAL NOT NULL DEFAULT 3600,
  backoff_s REAL NOT NULL DEFAULT 5,
  not_before REAL NOT NULL DEFAULT 0,
  lease_owner TEXT,
  lease_token TEXT,
  lease_expiry REAL,
  heartbeat_at REAL,
  progress REAL,
  pid INTEGER,
  cache_key TEXT,
  cache_hit INTEGER NOT NULL DEFAULT 0,
  outputs TEXT,
  error TEXT,
  production_id TEXT,
  scene TEXT,
  created_at REAL NOT NULL,
  ready_at REAL,
  started_at REAL,
  finished_at REAL,
  updated_at REAL NOT NULL,
  UNIQUE(graph_id, name)
);
CREATE INDEX IF NOT EXISTS eng_tasks_state ON eng_tasks(state, pool);
CREATE INDEX IF NOT EXISTS eng_tasks_graph ON eng_tasks(graph_id);
CREATE INDEX IF NOT EXISTS eng_tasks_prod ON eng_tasks(production_id);
CREATE TABLE IF NOT EXISTS eng_deps(
  task_id TEXT NOT NULL REFERENCES eng_tasks(id),
  dep_id TEXT NOT NULL REFERENCES eng_tasks(id),
  PRIMARY KEY(task_id, dep_id)
);
CREATE INDEX IF NOT EXISTS eng_deps_dep ON eng_deps(dep_id);
CREATE TABLE IF NOT EXISTS eng_runs(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  task_id TEXT NOT NULL,
  kind TEXT NOT NULL,
  pool TEXT,
  attempt INTEGER,
  runner TEXT,
  started_at REAL,
  finished_at REAL,
  run_s REAL,
  outcome TEXT,
  error TEXT,
  max_rss_kb INTEGER,
  cpu_s REAL
);
CREATE INDEX IF NOT EXISTS eng_runs_kind ON eng_runs(kind);
CREATE TABLE IF NOT EXISTS eng_cache_stats(
  kind TEXT PRIMARY KEY,
  hits INTEGER NOT NULL DEFAULT 0,
  misses INTEGER NOT NULL DEFAULT 0,
  puts INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS eng_filehash(
  path TEXT PRIMARY KEY,
  size INTEGER, mtime_ns INTEGER, sha256 TEXT
);
CREATE TABLE IF NOT EXISTS eng_runners(
  id TEXT PRIMARY KEY,
  pid INTEGER, host TEXT,
  started_at REAL, heartbeat_at REAL,
  slots_cpu REAL, slots_ram_gb REAL, state TEXT
);
"""

_initialised: set[str] = set()


def connect():
    """A connection to the shared DB with the engine tables created (once per FACTORY_HOME per process)."""
    con = common.db()
    # WAL + synchronous=NORMAL: commits survive a process crash (only an OS crash or power loss can lose the last
    # transactions); FULL would fsync on every claim and heartbeat.
    con.execute("PRAGMA synchronous=NORMAL")
    home = str(common.HOME)
    if home not in _initialised:
        con.executescript(SCHEMA)
        _initialised.add(home)
    return con


def init_db() -> None:
    connect().close()


@contextmanager
def tx(con):
    """BEGIN IMMEDIATE: takes SQLite's write lock up front, so concurrent runners serialise their claims."""
    con.execute("BEGIN IMMEDIATE")
    try:
        yield con
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise


def now() -> float:
    return time.time()


def promote(con) -> int:
    """pending -> ready when every dependency is done."""
    t = now()
    cur = con.execute(
        "UPDATE eng_tasks SET state='ready', ready_at=?, updated_at=? WHERE state='pending' AND NOT EXISTS ("
        " SELECT 1 FROM eng_deps d JOIN eng_tasks p ON p.id=d.dep_id WHERE d.task_id=eng_tasks.id AND p.state!='done')",
        (t, t))
    return cur.rowcount


def block_descendants(con, task_id: str, reason: str) -> int:
    """A failed or cancelled task blocks only what depends on it (transitively); other work stays valid."""
    t = now()
    cur = con.execute(
        "WITH RECURSIVE down(id) AS (SELECT task_id FROM eng_deps WHERE dep_id=? "
        " UNION SELECT d.task_id FROM eng_deps d JOIN down ON d.dep_id=down.id) "
        "UPDATE eng_tasks SET state='blocked', error=?, updated_at=? WHERE id IN (SELECT id FROM down) AND state IN ('pending','ready')",
        (task_id, reason, t))
    return cur.rowcount


def descendants(con, task_id: str) -> list[str]:
    return [r[0] for r in con.execute(
        "WITH RECURSIVE down(id) AS (SELECT task_id FROM eng_deps WHERE dep_id=? "
        " UNION SELECT d.task_id FROM eng_deps d JOIN down ON d.dep_id=down.id) SELECT id FROM down", (task_id,))]


def bump_cache_stat(con, kind: str, field: str, n: int = 1) -> None:
    assert field in ("hits", "misses", "puts")
    con.execute(f"INSERT INTO eng_cache_stats(kind,{field}) VALUES(?,?) ON CONFLICT(kind) DO UPDATE SET {field}={field}+excluded.{field}",
                (kind, n))


def loads(s, default=None):
    return json.loads(s) if s else default
