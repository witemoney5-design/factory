"""Graph submission, cancel, retry and queries. All writes go through BEGIN IMMEDIATE transactions."""
from __future__ import annotations

import hashlib
import json

from pipelines import common
from pipelines.engine import db, registry
from pipelines.engine.cache import canonical, params_hash
from pipelines.engine.db import init_db  # noqa: F401  (re-exported)

DEFAULT_QUEUE_CAP = 1000  # per pool; settings()["pool_queue_caps"] overrides (Assumption: generous default)


class QueueFull(RuntimeError):
    """Backpressure: a pool's queue (pending + ready) would exceed its cap. Submit later."""


def queue_caps() -> dict:
    caps = common.settings().get("pool_queue_caps") or {}
    return {str(k): int(v) for k, v in caps.items()}


def _toposort(names: list[str], deps: dict[str, list[str]]) -> list[str]:
    seen, temp, order = set(), set(), []

    def visit(n, path):
        if n in seen:
            return
        if n in temp:
            raise ValueError(f"dependency cycle: {' -> '.join(path + [n])}")
        temp.add(n)
        for d in deps.get(n, []):
            if d in deps:  # in-graph dependency
                visit(d, path + [n])
        temp.discard(n)
        seen.add(n)
        order.append(n)

    for n in names:
        visit(n, [])
    return order


def submit(tasks: list[dict], *, key: str | None = None, production_id: str | None = None, meta: dict | None = None,
           con=None) -> dict:
    """Submit a whole graph atomically.

    Each task: {"name", "kind", "params", "deps": [names in this graph or existing task ids], optional "priority",
    "pool", "cpu", "ram_gb", "heavy", "timeout_s", "retries", "backoff_s", "scene", "production_id"}.
    `key` is the idempotency key (default: a hash of the graph): submitting the same key again returns the
    existing graph and queues nothing. Raises QueueFull (backpressure), ValueError (bad graph) or KeyError (unknown kind).
    """
    if not tasks:
        raise ValueError("empty graph")
    names = [t["name"] for t in tasks]
    if len(set(names)) != len(names):
        raise ValueError("task names must be unique within a graph")
    for t in tasks:
        if "/" in t["name"]:
            raise ValueError(f"task name {t['name']!r} must not contain '/'")
    spec = [{"name": t["name"], "kind": t["kind"], "params": t.get("params", {}), "deps": sorted(t.get("deps", []))} for t in tasks]
    key = key or "auto:" + hashlib.sha256(canonical(spec).encode()).hexdigest()
    gid = "g" + hashlib.sha256(key.encode()).hexdigest()[:15]
    by_name = {t["name"]: t for t in tasks}
    order = _toposort(names, {t["name"]: list(t.get("deps", [])) for t in tasks})

    resolved = []
    for name in order:
        t = by_name[name]
        h = registry.get(t["kind"])
        params = t.get("params", {})
        json.dumps(params)  # must be JSON-serialisable
        resolved.append(dict(
            id=f"{gid}/{name}", name=name, kind=t["kind"], module=h.module, params=canonical(params),
            params_hash=params_hash(params), priority=int(t.get("priority", 0)), pool=t.get("pool", h.pool),
            cpu=float(t.get("cpu", h.cpu)), ram_gb=float(t.get("ram_gb", h.ram_gb)), heavy=int(bool(t.get("heavy", h.heavy))),
            cacheable=int(bool(t.get("cache", h.cache))), max_retries=int(t.get("retries", h.retries)),
            timeout_s=float(t.get("timeout_s", h.timeout_s)), backoff_s=float(t.get("backoff_s", h.backoff_s)),
            production_id=t.get("production_id", production_id), scene=t.get("scene"),
            deps=[d if d not in by_name else f"{gid}/{d}" for d in t.get("deps", [])]))

    own = con is None
    con = con or db.connect()
    try:
        with db.tx(con):
            row = con.execute("SELECT id FROM eng_graphs WHERE idempotency_key=?", (key,)).fetchone()
            if row:
                ids = {r["name"]: r["id"] for r in con.execute("SELECT name, id FROM eng_tasks WHERE graph_id=?", (row["id"],))}
                return {"graph_id": row["id"], "created": False, "tasks": ids}
            # backpressure: per-pool queue caps
            caps, adding = queue_caps(), {}
            for r in resolved:
                adding[r["pool"]] = adding.get(r["pool"], 0) + 1
            for pool, n in adding.items():
                cap = caps.get(pool, caps.get("*", DEFAULT_QUEUE_CAP))
                queued = con.execute("SELECT COUNT(*) FROM eng_tasks WHERE pool=? AND state IN ('pending','ready')", (pool,)).fetchone()[0]
                if queued + n > cap:
                    common.log("engine", "backpressure", level="warning", pool=pool, queued=queued, adding=n, cap=cap)
                    raise QueueFull(f"pool {pool!r}: {queued} queued + {n} new > cap {cap}")
            t = db.now()
            con.execute("INSERT INTO eng_graphs(id, idempotency_key, production_id, meta, created_at) VALUES(?,?,?,?,?)",
                        (gid, key, production_id, json.dumps(meta or {}), t))
            for r in resolved:
                for d in r["deps"]:
                    if not d.startswith(gid + "/") and not con.execute("SELECT 1 FROM eng_tasks WHERE id=?", (d,)).fetchone():
                        raise ValueError(f"task {r['name']}: unknown dependency {d!r}")
                con.execute(
                    "INSERT INTO eng_tasks(id, graph_id, name, kind, module, params, params_hash, priority, state, pool, cpu, ram_gb,"
                    " heavy, cacheable, max_retries, timeout_s, backoff_s, production_id, scene, created_at, updated_at)"
                    " VALUES(?,?,?,?,?,?,?,?,'pending',?,?,?,?,?,?,?,?,?,?,?,?)",
                    (r["id"], gid, r["name"], r["kind"], r["module"], r["params"], r["params_hash"], r["priority"], r["pool"],
                     r["cpu"], r["ram_gb"], r["heavy"], r["cacheable"], r["max_retries"], r["timeout_s"], r["backoff_s"],
                     r["production_id"], r["scene"], t, t))
                for d in r["deps"]:
                    con.execute("INSERT INTO eng_deps(task_id, dep_id) VALUES(?,?)", (r["id"], d))
            reblock(con)
            db.promote(con)
        common.log("engine", "graph_submitted", graph_id=gid, key=key, tasks=len(resolved), production_id=production_id)
        return {"graph_id": gid, "created": True, "tasks": {r["name"]: r["id"] for r in resolved}}
    finally:
        if own:
            con.close()


def reblock(con) -> int:
    """Pending tasks whose upstream failed, was cancelled or is blocked become blocked (repeat to a fixpoint)."""
    total = 0
    while True:
        n = con.execute(
            "UPDATE eng_tasks SET state='blocked', error=COALESCE(error,'upstream failed'), updated_at=? WHERE state IN ('pending','ready') AND EXISTS ("
            " SELECT 1 FROM eng_deps d JOIN eng_tasks p ON p.id=d.dep_id WHERE d.task_id=eng_tasks.id AND p.state IN ('failed','cancelled','blocked'))",
            (db.now(),)).rowcount
        total += n
        if not n:
            return total


def _targets(con, target: str) -> list[str]:
    """A task id, a graph id or a production id."""
    rows = con.execute("SELECT id FROM eng_tasks WHERE id=? OR graph_id=? OR production_id=?", (target, target, target)).fetchall()
    return [r[0] for r in rows]


def cancel(target: str, con=None) -> int:
    """Cancel a task, graph or production. Running tasks are killed by their runner; dependents elsewhere are blocked."""
    own = con is None
    con = con or db.connect()
    try:
        with db.tx(con):
            ids = _targets(con, target)
            n = 0
            for tid in ids:
                n += con.execute("UPDATE eng_tasks SET state='cancelled', error='cancelled', updated_at=? WHERE id=? "
                                 "AND state IN ('pending','ready','leased','running','blocked')", (db.now(), tid)).rowcount
            for tid in ids:
                db.block_descendants(con, tid, f"upstream {tid} cancelled")
        common.log("engine", "cancelled", target=target, tasks=n)
        return n
    finally:
        if own:
            con.close()


def retry(target: str, con=None) -> int:
    """Re-queue failed, cancelled and blocked tasks of a task, graph or production (attempts reset)."""
    own = con is None
    con = con or db.connect()
    try:
        with db.tx(con):
            ids = _targets(con, target)
            # a retried task also releases its blocked descendants
            for tid in list(ids):
                ids += [d for d in db.descendants(con, tid) if d not in ids]
            n, t = 0, db.now()
            for tid in ids:
                n += con.execute("UPDATE eng_tasks SET state='pending', attempts=0, error=NULL, not_before=0, lease_owner=NULL,"
                                 " lease_token=NULL, lease_expiry=NULL, updated_at=? WHERE id=? AND state IN ('failed','cancelled','blocked')",
                                 (t, tid)).rowcount
            reblock(con)
            db.promote(con)
        common.log("engine", "retried", target=target, tasks=n)
        return n
    finally:
        if own:
            con.close()


def task(task_id: str, con=None) -> dict | None:
    own = con is None
    con = con or db.connect()
    try:
        r = con.execute("SELECT * FROM eng_tasks WHERE id=?", (task_id,)).fetchone()
        if not r:
            return None
        d = dict(r)
        d["params"] = db.loads(d["params"], {})
        d["outputs"] = db.loads(d["outputs"])
        d["deps"] = [x[0] for x in con.execute("SELECT dep_id FROM eng_deps WHERE task_id=?", (task_id,))]
        return d
    finally:
        if own:
            con.close()


def graph(target: str, con=None) -> list[dict]:
    """Tasks of a graph (or production) with their dependencies, in submission order."""
    own = con is None
    con = con or db.connect()
    try:
        rows = con.execute("SELECT id, name, kind, state, pool, heavy, priority, attempts, cache_hit, error, started_at, finished_at"
                           " FROM eng_tasks WHERE graph_id=? OR production_id=? OR id=? ORDER BY rowid", (target, target, target)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["deps"] = [x[0] for x in con.execute("SELECT dep_id FROM eng_deps WHERE task_id=?", (r["id"],))]
            out.append(d)
        return out
    finally:
        if own:
            con.close()
