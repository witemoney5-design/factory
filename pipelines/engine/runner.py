"""Scheduler and runner: `python3 -m pipelines.engine run`.

One loop per runner process. Several runners may share one database (on one or more machines): every claim
is a BEGIN IMMEDIATE transaction that moves a task ready -> leased with a fresh lease token, so a task is
executed by exactly one runner. Resource accounting (CPU, RAM, pool limits, one heavy task) is global, read
from the leased/running rows, so two runners on one machine do not oversubscribe it.
"""
from __future__ import annotations

import json
import os
import random
import signal
import socket
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from pipelines import common
from pipelines.engine import db, registry, resources
from pipelines.engine.cache import Cache, task_key
from pipelines.engine.core import reblock

# Default concurrent tasks per pool (Assumption: sized for the 4 CPU / 15 GB machine). Owner overrides
# through settings()["pool_overrides"], e.g. {"render": 1}. Unknown pools default to the CPU count.
DEFAULT_POOL_LIMITS = {"heavy": 1, "render": 2, "build": 2, "story": 4, "media": 4, "default": 4}
LEASE_S = 30.0
RENEW_EVERY_S = 5.0
RECOVER_EVERY_S = 10.0
KILL_GRACE_S = 5.0
MAX_BACKOFF_S = 3600.0
LOCK_WAIT_MAX_S = 6 * 3600.0


def pool_limits(cpu: int) -> dict:
    lim = {k: v for k, v in DEFAULT_POOL_LIMITS.items()}
    for k, v in (common.settings().get("pool_overrides") or {}).items():
        lim[str(k)] = max(0, int(v))
    lim.setdefault("*", cpu)
    return lim


def backoff_delay(base: float, attempt: int) -> float:
    """Exponential backoff with jitter: base * 2^(attempt-1) * U(1, 1.5), capped."""
    return min(MAX_BACKOFF_S, base * (2 ** max(0, attempt - 1)) * random.uniform(1.0, 1.5))


def recover_expired(con, runner_id: str | None = None) -> int:
    """Requeue tasks whose lease expired (their runner died or stalled). Counts as a used attempt."""
    t = db.now()
    n = 0
    with db.tx(con):
        rows = con.execute("SELECT id, attempts, max_retries, backoff_s, lease_owner FROM eng_tasks "
                           "WHERE state IN ('leased','running') AND lease_expiry < ?", (t,)).fetchall()
        for r in rows:
            if r["attempts"] > r["max_retries"]:
                con.execute("UPDATE eng_tasks SET state='failed', error=?, lease_owner=NULL, lease_token=NULL, lease_expiry=NULL,"
                            " pid=NULL, finished_at=?, updated_at=? WHERE id=?",
                            (f"lease expired (runner {r['lease_owner']} lost) and no retries left", t, t, r["id"]))
                db.block_descendants(con, r["id"], f"upstream {r['id']} failed")
            else:
                con.execute("UPDATE eng_tasks SET state='ready', lease_owner=NULL, lease_token=NULL, lease_expiry=NULL, pid=NULL,"
                            " started_at=NULL, not_before=?, error=?, ready_at=?, updated_at=? WHERE id=?",
                            (t + backoff_delay(r["backoff_s"], r["attempts"]), f"lease expired (runner {r['lease_owner']})", t, t, r["id"]))
            con.execute("INSERT INTO eng_runs(task_id, kind, attempt, runner, finished_at, outcome, error) "
                        "SELECT id, kind, attempts, ?, ?, 'lease_expired', ? FROM eng_tasks WHERE id=?",
                        (r["lease_owner"], t, f"recovered by {runner_id}", r["id"]))
            n += 1
    if n:
        common.log("engine", "leases_recovered", runner=runner_id, tasks=n)
    return n


@dataclass
class Child:
    task_id: str
    kind: str
    token: str
    proc: subprocess.Popen
    result_path: Path
    pool: str
    attempt: int
    timeout_s: float
    cacheable: bool
    cache_key: str | None
    spawned_at: float
    started_at: float | None = None
    killing: str | None = None       # reason, once we decided to kill it
    kill_sent_at: float | None = None
    requeue_free: bool = False       # requeue without consuming the attempt (stop / shutdown)
    rusage: object = None
    returncode: int | None = None
    extra: dict = field(default_factory=dict)


class Runner:
    def __init__(self, runner_id: str | None = None, *, cpu: float | None = None, ram_gb: float | None = None,
                 tick: float = 0.2, lease_s: float = LEASE_S, pools: list[str] | None = None, ram_reserve_gb: float | None = None):
        self.id = runner_id or f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:6]}"
        self.cpu = float(cpu or resources.cpu_count())
        s = common.settings()
        self.ram_reserve = float(ram_reserve_gb if ram_reserve_gb is not None else s.get("engine_ram_reserve_gb", 1.0))
        self.ram = float(ram_gb or resources.ram_limit_gb()) - self.ram_reserve
        self.tick = tick
        self.lease_s = lease_s
        self.pools = set(pools) if pools else None
        self.children: dict[str, Child] = {}
        self._term = False
        self._last_renew = self._last_recover = 0.0
        self.stats = {"dispatched": 0, "cache_hits": 0, "done": 0, "failed": 0, "retried": 0}
        self.con = db.connect()
        registry.discover()

    # lifecycle -----------------------------------------------------------------
    def _on_term(self, *_):
        self._term = True

    def register(self):
        t = db.now()
        self.con.execute("INSERT OR REPLACE INTO eng_runners(id, pid, host, started_at, heartbeat_at, slots_cpu, slots_ram_gb, state)"
                         " VALUES(?,?,?,?,?,?,?,'running')", (self.id, os.getpid(), socket.gethostname(), t, t, self.cpu, self.ram))

    def run(self, *, until_idle: bool = False, max_seconds: float | None = None) -> dict:
        prev = {s: signal.signal(s, self._on_term) for s in (signal.SIGTERM, signal.SIGINT)} if _main_thread() else {}
        self.register()
        common.log("engine", "runner_start", runner=self.id, cpu=self.cpu, ram_gb=self.ram, pools=sorted(self.pools or []))
        recover_expired(self.con, self.id)
        t0 = time.time()
        stats = self.stats
        try:
            while not self._term:
                self.step()
                if until_idle and not self.children and self._idle():
                    break
                if max_seconds is not None and time.time() - t0 > max_seconds:
                    break
                time.sleep(self.tick)
        finally:
            self.shutdown()
            for s, h in prev.items():
                signal.signal(s, h)
        return stats

    def _idle(self) -> bool:
        q = "SELECT COUNT(*) FROM eng_tasks WHERE state IN ('pending','ready','leased','running')"
        args: tuple = ()
        if self.pools:
            q += f" AND pool IN ({','.join('?' * len(self.pools))})"
            args = tuple(self.pools)
        return self.con.execute(q, args).fetchone()[0] == 0

    def shutdown(self):
        """Clean stop: terminate our task processes and give their tasks back (no attempt consumed)."""
        for c in self.children.values():
            if c.returncode is None:
                c.requeue_free = True
                self._kill(c, "runner shutdown")
        deadline = time.time() + KILL_GRACE_S + 2
        while self.children and time.time() < deadline:
            self._reap()
            for c in self.children.values():
                if c.returncode is None and c.kill_sent_at and time.time() - c.kill_sent_at > KILL_GRACE_S:
                    _killpg(c.proc.pid, signal.SIGKILL)
            time.sleep(0.05)
        self.con.execute("UPDATE eng_runners SET state='stopped', heartbeat_at=? WHERE id=?", (db.now(), self.id))
        common.log("engine", "runner_stop", runner=self.id, **self.stats)
        self.con.close()

    # one scheduling round ---------------------------------------------------------
    def step(self):
        now = time.time()
        self._reap()
        self._police(now)
        if now - self._last_renew > min(RENEW_EVERY_S, self.lease_s / 3):
            self._renew(now)
        if now - self._last_recover > RECOVER_EVERY_S:
            self._last_recover = now
            recover_expired(self.con, self.id)
            with db.tx(self.con):
                reblock(self.con)
                db.promote(self.con)
        if common.stopped():
            for c in self.children.values():  # emergency stop: nothing runs, nothing starts
                if c.returncode is None and not c.killing:
                    c.requeue_free = True
                    self._kill(c, "emergency stop")
            return
        while self._dispatch_one():
            pass

    def _usage(self) -> dict:
        t = db.now()
        # a heavy task still waiting for the flock (leased, not running) uses no CPU or RAM yet: it only holds the heavy slot
        rows = self.con.execute("SELECT pool, COUNT(*) n, COALESCE(SUM(CASE WHEN heavy=1 AND state='leased' THEN 0 ELSE cpu END),0) cpu,"
                                " COALESCE(SUM(CASE WHEN heavy=1 AND state='leased' THEN 0 ELSE ram_gb END),0) ram, COALESCE(SUM(heavy),0) heavy "
                                "FROM eng_tasks WHERE state IN ('leased','running') AND lease_expiry >= ? GROUP BY pool", (t,)).fetchall()
        u = {"pools": {r["pool"]: r["n"] for r in rows}, "cpu": sum(r["cpu"] for r in rows), "ram": sum(r["ram"] for r in rows),
             "heavy": sum(r["heavy"] for r in rows), "n": sum(r["n"] for r in rows)}
        return u

    def _fits(self, r, u, limits, avail_gb) -> str | None:
        """None if the task fits now, else the reason it does not."""
        if self.pools and r["pool"] not in self.pools:
            return "pool not served by this runner"
        lim = limits.get(r["pool"], limits["*"])
        if u["pools"].get(r["pool"], 0) >= lim:
            return f"pool {r['pool']} at limit {lim}"
        cpu = min(r["cpu"], self.cpu)
        if u["n"] and u["cpu"] + cpu > self.cpu + 1e-9:
            return "cpu"
        ram = min(r["ram_gb"], self.ram)
        if u["n"] and u["ram"] + ram > self.ram + 1e-9:
            return "ram budget"
        if u["n"] and avail_gb is not None and ram > avail_gb - self.ram_reserve:
            return "ram available"  # MemAvailable: other processes (e.g. a diffusion queue) are using memory
        if r["heavy"] and u["heavy"]:
            return "heavy slot busy"
        return None

    def _dispatch_one(self) -> bool:
        s = common.settings()
        boosts = s.get("priorities") or {}
        aging = float(s.get("engine_aging_per_min", 1.0))
        limits = pool_limits(int(self.cpu))
        avail = resources.ram_available_gb()
        t = db.now()
        with db.tx(self.con):
            u = self._usage()
            if u["cpu"] >= self.cpu and u["n"]:
                return False
            rows = self.con.execute("SELECT id, kind, module, pool, cpu, ram_gb, heavy, priority, ready_at, production_id, attempts, max_retries,"
                                    " timeout_s, cacheable, params FROM eng_tasks WHERE state='ready' AND not_before <= ? LIMIT 2000", (t,)).fetchall()
            if not rows:
                return False

            def eff(r):  # priority with aging: +aging per minute spent ready
                b = boosts.get(f"production:{r['production_id']}", 0) + boosts.get(f"kind:{r['kind']}", 0) + boosts.get(f"pool:{r['pool']}", 0)
                return r["priority"] + b + aging * (t - (r["ready_at"] or t)) / 60.0

            pick = None
            for r in sorted(rows, key=lambda r: (-eff(r), r["ready_at"] or 0)):
                if self._fits(r, u, limits, avail) is None:
                    pick = r
                    break
            if pick is None:
                return False
            token = uuid.uuid4().hex
            n = self.con.execute("UPDATE eng_tasks SET state='leased', lease_owner=?, lease_token=?, lease_expiry=?, attempts=attempts+1,"
                                 " error=NULL, progress=NULL, started_at=NULL, updated_at=? WHERE id=? AND state='ready'",
                                 (self.id, token, t + self.lease_s, t, pick["id"])).rowcount
            if n != 1:
                return True  # lost a race; try again
        self.stats["dispatched"] += 1
        return self._start(dict(pick), token)

    def _dep_outputs(self, task_id: str) -> dict:
        out = {}
        for d in self.con.execute("SELECT p.name, p.id, p.outputs FROM eng_deps x JOIN eng_tasks p ON p.id=x.dep_id WHERE x.task_id=?", (task_id,)):
            out[d["name"] if d["name"] not in out else d["id"]] = db.loads(d["outputs"], {})
        return out

    def _start(self, r: dict, token: str) -> bool:
        key = None
        if r["cacheable"]:
            try:
                h = registry.get(r["kind"], r["module"])
                params = json.loads(r["params"])
                inputs = h.inputs(params) if h.inputs else []
                key = task_key(r["kind"], h.version, params, self._dep_outputs(r["id"]), inputs, self.con)
                hit = Cache(kind=r["kind"]).get(key, record=False)  # stats are counted in _commit_done
                if hit is not None:
                    self._commit_done(r["id"], token, r["kind"], r["pool"], r["attempts"] + 1, hit, key, cache_hit=True, run_s=0.0)
                    self.stats["cache_hits"] += 1
                    return True
            except Exception as e:  # noqa: BLE001 - an unhashable input is a task error, not a runner crash
                self._commit_failure(r["id"], token, r["kind"], r["pool"], r["attempts"] + 1, f"cache key: {type(e).__name__}: {e}",
                                     max_retries=r["max_retries"])
                return True
        rp = common.path("work", r["id"].replace("/", "__"), f".result-{token}.json")
        env = {**os.environ, "FACTORY_HOME": str(common.HOME), "FACTORY_HEAVY_LOCK": resources.heavy_lock_path(),
               "PYTHONPATH": str(common.ROOT) + os.pathsep + os.environ.get("PYTHONPATH", "")}
        errlog = open(common.path("work", r["id"].replace("/", "__"), "worker.log"), "a")
        proc = subprocess.Popen([sys.executable, "-m", "pipelines.engine.worker", r["id"], token, str(rp)], cwd=str(common.ROOT),
                                env=env, stdin=subprocess.DEVNULL, stdout=errlog, stderr=subprocess.STDOUT, start_new_session=True)
        errlog.close()
        self.children[r["id"]] = Child(task_id=r["id"], kind=r["kind"], token=token, proc=proc, result_path=rp, pool=r["pool"],
                                       attempt=r["attempts"] + 1, timeout_s=r["timeout_s"], cacheable=bool(r["cacheable"]),
                                       cache_key=key, spawned_at=time.time())
        self.con.execute("UPDATE eng_tasks SET pid=?, cache_key=? WHERE id=? AND lease_token=?", (proc.pid, key, r["id"], token))
        common.log("engine", "task_start", runner=self.id, task_id=r["id"], kind=r["kind"], pool=r["pool"], attempt=r["attempts"] + 1, pid=proc.pid)
        return True

    # supervising children ------------------------------------------------------------
    def _renew(self, now: float):
        self._last_renew = now
        self.con.execute("UPDATE eng_runners SET heartbeat_at=? WHERE id=?", (now, self.id))
        for c in list(self.children.values()):
            if c.returncode is not None:
                continue
            n = self.con.execute("UPDATE eng_tasks SET lease_expiry=? WHERE id=? AND lease_token=? AND state IN ('leased','running')",
                                 (now + self.lease_s, c.task_id, c.token)).rowcount
            if n != 1 and not c.killing:
                self._kill(c, "lease lost")

    def _police(self, now: float):
        """Timeouts, cancellations and lost leases -> kill the task's whole process group."""
        for c in list(self.children.values()):
            if c.returncode is not None:
                continue
            if c.killing:
                if c.kill_sent_at and now - c.kill_sent_at > KILL_GRACE_S:
                    _killpg(c.proc.pid, signal.SIGKILL)
                continue
            row = self.con.execute("SELECT state, started_at, lease_token FROM eng_tasks WHERE id=?", (c.task_id,)).fetchone()
            if row is None or row["lease_token"] != c.token or row["state"] not in ("leased", "running"):
                self._kill(c, "cancelled" if row and row["state"] == "cancelled" else "lease lost")
                continue
            if row["started_at"] and c.started_at is None:
                c.started_at = row["started_at"]
            if c.started_at and now - c.started_at > c.timeout_s:
                self._kill(c, f"timeout after {c.timeout_s:.0f}s")
            elif c.started_at is None and now - c.spawned_at > LOCK_WAIT_MAX_S:
                c.requeue_free = True
                self._kill(c, "waited too long for the heavy lock")

    def _kill(self, c: Child, reason: str):
        c.killing = reason
        c.kill_sent_at = time.time()
        common.log("engine", "task_kill", level="warning", runner=self.id, task_id=c.task_id, reason=reason)
        _killpg(c.proc.pid, signal.SIGTERM)

    def _reap(self):
        for c in list(self.children.values()):
            if c.returncode is None:
                try:
                    pid, status, ru = os.wait4(c.proc.pid, os.WNOHANG)
                except ChildProcessError:
                    pid, status, ru = c.proc.pid, 0, None
                if pid == 0:
                    continue
                c.returncode = os.waitstatus_to_exitcode(status)
                c.proc.returncode = c.returncode
                c.rusage = ru
                _killpg(c.proc.pid, signal.SIGKILL)  # leftovers of a crashed handler
            self._finish(c)
            del self.children[c.task_id]

    def _finish(self, c: Child):
        res = {}
        try:
            res = json.loads(c.result_path.read_text())
        except (OSError, json.JSONDecodeError):
            pass
        rss = int(c.rusage.ru_maxrss) if c.rusage else None
        cpu_s = (c.rusage.ru_utime + c.rusage.ru_stime) if c.rusage else None
        if c.killing in ("cancelled", "lease lost"):
            self._record_run(c, "killed:" + c.killing, c.killing, rss, cpu_s)
            return
        if c.requeue_free:
            t = db.now()
            with db.tx(self.con):
                self.con.execute("UPDATE eng_tasks SET state='ready', attempts=MAX(0,attempts-1), lease_owner=NULL, lease_token=NULL,"
                                 " lease_expiry=NULL, pid=NULL, started_at=NULL, error=?, updated_at=? WHERE id=? AND lease_token=?",
                                 (f"requeued: {c.killing}", t, c.task_id, c.token))
            self._record_run(c, "requeued", c.killing, rss, cpu_s)
            return
        if c.returncode == 0 and "outputs" in res and not c.killing:
            run_s = time.time() - (c.started_at or c.spawned_at)
            row = self.con.execute("SELECT started_at FROM eng_tasks WHERE id=?", (c.task_id,)).fetchone()
            if row and row["started_at"]:
                run_s = time.time() - row["started_at"]
            if c.cacheable and c.cache_key:
                try:
                    Cache(kind=c.kind).put(c.cache_key, res["outputs"], record=True)
                except OSError as e:
                    common.log("engine", "cache_put_failed", level="warning", task_id=c.task_id, error=str(e))
            self._commit_done(c.task_id, c.token, c.kind, c.pool, c.attempt, res["outputs"], c.cache_key, cache_hit=False,
                              run_s=run_s, rss=rss, cpu_s=cpu_s)
            return
        err = c.killing or res.get("error") or f"worker exited {c.returncode} without a result"
        if res.get("traceback"):
            err += "\n" + res["traceback"][-3000:]
        mr = self.con.execute("SELECT max_retries FROM eng_tasks WHERE id=?", (c.task_id,)).fetchone()
        self._commit_failure(c.task_id, c.token, c.kind, c.pool, c.attempt, err, max_retries=mr[0] if mr else 0, rss=rss, cpu_s=cpu_s,
                             started=c.started_at)

    def _record_run(self, c: Child, outcome: str, err, rss, cpu_s):
        self.con.execute("INSERT INTO eng_runs(task_id, kind, pool, attempt, runner, started_at, finished_at, run_s, outcome, error, max_rss_kb, cpu_s)"
                         " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (c.task_id, c.kind, c.pool, c.attempt, self.id, c.started_at, time.time(),
                                                               None, outcome, err, rss, cpu_s))

    def _commit_done(self, task_id, token, kind, pool, attempt, outputs, key, *, cache_hit, run_s, rss=None, cpu_s=None):
        t = db.now()
        with db.tx(self.con):
            n = self.con.execute("UPDATE eng_tasks SET state='done', outputs=?, cache_key=?, cache_hit=?, finished_at=?, progress=1,"
                                 " lease_owner=NULL, lease_token=NULL, lease_expiry=NULL, pid=NULL, updated_at=? WHERE id=? AND lease_token=?",
                                 (json.dumps(outputs, default=str), key, int(cache_hit), t, t, task_id, token)).rowcount
            if n == 1:
                if cache_hit:
                    self.con.execute("UPDATE eng_tasks SET started_at=? WHERE id=?", (t, task_id))
                elif key:
                    db.bump_cache_stat(self.con, kind, "misses")
                if cache_hit:
                    db.bump_cache_stat(self.con, kind, "hits")
                self.con.execute("INSERT INTO eng_runs(task_id, kind, pool, attempt, runner, started_at, finished_at, run_s, outcome, max_rss_kb, cpu_s)"
                                 " VALUES(?,?,?,?,?,?,?,?,?,?,?)", (task_id, kind, pool, attempt, self.id, t - run_s, t, run_s,
                                                                    "cache_hit" if cache_hit else "done", rss, cpu_s))
                db.promote(self.con)
        if n == 1:
            self.stats["done"] += 1
            common.log("engine", "task_done", runner=self.id, task_id=task_id, kind=kind, run_s=round(run_s, 3), cache_hit=cache_hit)
        else:
            common.log("engine", "commit_fenced", level="warning", runner=self.id, task_id=task_id)

    def _commit_failure(self, task_id, token, kind, pool, attempt, err, *, max_retries, rss=None, cpu_s=None, started=None):
        t = db.now()
        with db.tx(self.con):
            row = self.con.execute("SELECT backoff_s FROM eng_tasks WHERE id=? AND lease_token=?", (task_id, token)).fetchone()
            if row is None:
                return
            if attempt <= max_retries:
                delay = backoff_delay(row["backoff_s"], attempt)
                self.con.execute("UPDATE eng_tasks SET state='ready', not_before=?, error=?, lease_owner=NULL, lease_token=NULL, lease_expiry=NULL,"
                                 " pid=NULL, started_at=NULL, ready_at=?, updated_at=? WHERE id=?", (t + delay, err, t, t, task_id))
                outcome = "retry"
                self.stats["retried"] += 1
            else:
                self.con.execute("UPDATE eng_tasks SET state='failed', error=?, finished_at=?, lease_owner=NULL, lease_token=NULL,"
                                 " lease_expiry=NULL, pid=NULL, updated_at=? WHERE id=?", (err, t, t, task_id))
                db.block_descendants(self.con, task_id, f"upstream {task_id} failed")
                outcome = "failed"
                self.stats["failed"] += 1
            self.con.execute("INSERT INTO eng_runs(task_id, kind, pool, attempt, runner, started_at, finished_at, run_s, outcome, error, max_rss_kb, cpu_s)"
                             " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (task_id, kind, pool, attempt, self.id, started, t,
                                                                  (t - started) if started else None, outcome, err[:4000], rss, cpu_s))
        common.log("engine", "task_" + outcome, level="warning", runner=self.id, task_id=task_id, kind=kind, attempt=attempt, error=err[:500])


def _killpg(pid: int, sig) -> None:
    try:
        os.killpg(pid, sig)
    except (ProcessLookupError, PermissionError):
        pass


def _main_thread() -> bool:
    import threading
    return threading.current_thread() is threading.main_thread()
