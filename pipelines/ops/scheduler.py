"""Scheduler: runs the recurring jobs in infrastructure/schedule.json.

  python3 -m pipelines.ops.scheduler tick          # run every job whose latest slot is not yet done
  python3 -m pipelines.ops.scheduler list          # jobs, last run, next slot
  python3 -m pipelines.ops.scheduler run <job-id>  # run one job now (manual; still refused while STOP)

Driven by factory-scheduler.timer every 5 minutes. Rules:
- A job is due when its most recent slot (daily/weekly/monthly time in settings()['timezone']) has no
  consuming run (ok, failed, unavailable, submitted, abandoned). Several missed slots are caught up ONCE:
  one run, with `missed` = how many earlier slots were skipped.
- While control/STOP exists nothing starts; a `skipped_stop` row is recorded, which does not consume the
  slot, so the job catches up once after the owner resumes.
- A job submits its `engine_task` when pipelines.engine is installed and knows the handler; otherwise it
  runs its `command` under nice with a timeout. Missing `requires` -> recorded as unavailable.
- One tick at a time (flock).
"""
from __future__ import annotations

import argparse, calendar, datetime as dt, fcntl, importlib, importlib.util, inspect, json, os, subprocess, sys
from pathlib import Path
from zoneinfo import ZoneInfo

from pipelines import common
from pipelines.ops.db import init_db, beat

SCHEDULE = common.ROOT / "infrastructure" / "schedule.json"
CONSUMING = ("ok", "failed", "unavailable", "submitted", "abandoned", "running")
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
UTC = dt.timezone.utc


def load(path: Path | None = None) -> list[dict]:
    data = json.loads(Path(path or os.environ.get("FACTORY_SCHEDULE", SCHEDULE)).read_text())
    jobs = []
    for j in data["jobs"]:
        if j.get("enabled", True) is False:
            continue
        if j["every"] not in ("hourly", "daily", "weekly", "monthly"):
            raise ValueError(f"{j['id']}: unknown every={j['every']}")
        if not (j.get("command") or j.get("engine_task")):
            raise ValueError(f"{j['id']}: needs a command or an engine_task")
        jobs.append(j)
    return jobs


def _tz() -> ZoneInfo:
    try:
        return ZoneInfo(common.settings().get("timezone") or "UTC")
    except Exception:
        return ZoneInfo("UTC")


def latest_slot(job: dict, at: dt.datetime, tz: ZoneInfo | None = None) -> dt.datetime:
    """Most recent scheduled time <= at (returned in UTC)."""
    tz = tz or _tz()
    loc = at.astimezone(tz)
    hh, mm = (int(x) for x in job.get("at", "00:00").split(":"))
    every = job["every"]
    if every == "hourly":
        c = loc.replace(minute=int(job.get("minute", 0)), second=0, microsecond=0)
        if c > loc:
            c -= dt.timedelta(hours=1)
    elif every == "daily":
        c = loc.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if c > loc:
            c = (c - dt.timedelta(days=1)).replace(hour=hh, minute=mm)
    elif every == "weekly":
        wd = WEEKDAYS.index(job.get("weekday", "mon"))
        c = loc.replace(hour=hh, minute=mm, second=0, microsecond=0) - dt.timedelta(days=(loc.weekday() - wd) % 7)
        if c > loc:
            c -= dt.timedelta(days=7)
    else:  # monthly
        day = int(job.get("day", 1))
        y, m = loc.year, loc.month
        for _ in range(2):
            d = min(day, calendar.monthrange(y, m)[1])
            c = loc.replace(year=y, month=m, day=d, hour=hh, minute=mm, second=0, microsecond=0)
            if c <= loc:
                break
            y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    # re-localise: wall time may sit on a DST change
    c = c.replace(tzinfo=None).replace(tzinfo=tz)
    return c.astimezone(UTC)


def next_slot(job: dict, at: dt.datetime, tz: ZoneInfo | None = None) -> dt.datetime:
    probe = at
    step = {"hourly": dt.timedelta(hours=1), "daily": dt.timedelta(days=1),
            "weekly": dt.timedelta(days=7), "monthly": dt.timedelta(days=32)}[job["every"]]
    cur = latest_slot(job, at, tz)
    for _ in range(3):
        probe = probe + step
        s = latest_slot(job, probe, tz)
        if s > cur:
            return s
    return cur + step


def missed_between(job: dict, after: dt.datetime | None, latest: dt.datetime, tz=None, cap: int = 1000) -> int:
    """Number of slots strictly between `after` and `latest`."""
    if after is None:
        return 0
    n, s = 0, latest
    while n < cap:
        s = latest_slot(job, s - dt.timedelta(minutes=1), tz)
        if s <= after:
            break
        n += 1
    return n


def _iso(t: dt.datetime) -> str:
    return t.astimezone(UTC).isoformat(timespec="seconds")


def _parse(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s)


def last_consumed(con, job_id: str) -> dict | None:
    r = con.execute(f"SELECT * FROM ops_sched_runs WHERE job_id=? AND status IN ({','.join('?' * len(CONSUMING))}) "
                    "ORDER BY slot DESC, id DESC LIMIT 1", (job_id, *CONSUMING)).fetchone()
    return dict(r) if r else None


def _missing_requirements(job: dict) -> list[str]:
    missing = []
    for req in job.get("requires", []):
        if "/" in req or req.endswith(".py"):
            if not (common.ROOT / req).exists():
                missing.append(req)
        else:
            try:
                if importlib.util.find_spec(req) is None:
                    missing.append(req)
            except (ImportError, ValueError):
                missing.append(req)
    return missing


def _engine_submit(job: dict, slot: dt.datetime):
    """Submit job['engine_task'] through the engine's public API (pipelines.engine.submit, a task graph with an
    idempotency key per job and slot) when the engine is installed and knows the kind.
    Returns (task_ref, None) on success, (None, reason) when the engine route is not usable."""
    et = job.get("engine_task")
    if not et:
        return None, "no engine_task"
    if importlib.util.find_spec("pipelines.engine") is None:
        return None, "engine not installed"
    try:
        eng = importlib.import_module("pipelines.engine")
        submit = getattr(eng, "submit")
        known = eng.discover() if callable(getattr(eng, "discover", None)) else getattr(eng, "REGISTRY", {})
        if et["kind"] not in known:
            return None, f"engine has no handler {et['kind']}"
        prio = int(common.settings().get("priorities", {}).get(f"job:{job['id']}", 0))
        params = inspect.signature(submit).parameters
        if "tasks" in params:
            r = submit([{"name": job["id"], "kind": et["kind"], "params": et.get("params", {}), "priority": prio}],
                       key=f"ops-scheduler:{job['id']}:{_iso(slot)}", meta={"scheduled_by": "ops.scheduler", "slot": _iso(slot)})
            return f"graph {r.get('graph_id')} ({'new' if r.get('created') else 'already queued'})", None
        return str(submit(et["kind"], et.get("params", {}))), None
    except Exception as e:
        return None, f"engine submit failed: {type(e).__name__}: {e}"


def _run_command(job: dict) -> tuple[str, str]:
    cmd = [sys.executable if c == "python3" else c for c in job["command"]]
    cwd = common.ROOT / job.get("cwd", ".")
    env = dict(os.environ, FACTORY_HOME=str(common.HOME), PYTHONPATH=str(common.ROOT))
    logf = common.path("logs", "jobs", f"{job['id']}.log")
    try:
        r = subprocess.run(["nice", "-n", "10", *cmd], cwd=cwd, env=env, capture_output=True, text=True,
                           timeout=int(job.get("timeout_s", 600)))
        out = (r.stdout + ("\n" + r.stderr if r.stderr else "")).strip()
        with open(logf, "a") as f:
            f.write(f"--- {common.now()} exit {r.returncode}\n{out[-20000:]}\n")
        return ("ok" if r.returncode == 0 else "failed"), f"exit {r.returncode}: {out[-1500:]}"
    except subprocess.TimeoutExpired:
        return "failed", f"timed out after {job.get('timeout_s', 600)} s"
    except OSError as e:
        return "failed", f"could not start: {e}"


def run_job(con, job: dict, slot: dt.datetime, missed: int = 0) -> dict:
    started = common.now()
    missing = _missing_requirements(job)
    if missing:
        con.execute("INSERT INTO ops_sched_runs(job_id,slot,started,finished,status,mode,missed,detail) VALUES(?,?,?,?,?,?,?,?)",
                    (job["id"], _iso(slot), started, common.now(), "unavailable", None, missed,
                     "missing: " + ", ".join(missing)))
        common.log("scheduler", "job_unavailable", job=job["id"], missing=missing)
        return {"job": job["id"], "status": "unavailable", "missing": missing}
    cur = con.execute("INSERT INTO ops_sched_runs(job_id,slot,started,status,missed) VALUES(?,?,?,?,?)",
                      (job["id"], _iso(slot), started, "running", missed))
    rid = cur.lastrowid
    tid, why = _engine_submit(job, slot)
    if tid:
        status, mode, detail = "submitted", "engine", f"engine {tid}"
    elif job.get("command"):
        mode = "command"
        status, detail = _run_command(job)
        if job.get("engine_task"):
            detail = f"engine route not used ({why}); {detail}"
    else:
        status, mode, detail = "unavailable", "engine", why
    con.execute("UPDATE ops_sched_runs SET finished=?, status=?, mode=?, detail=? WHERE id=?",
                (common.now(), status, mode, detail[:4000], rid))
    common.log("scheduler", "job_run", level="info" if status in ("ok", "submitted") else "warning",
               job=job["id"], slot=_iso(slot), status=status, mode=mode, missed=missed)
    return {"job": job["id"], "status": status, "mode": mode, "missed": missed, "detail": detail[:300]}


def tick(now: dt.datetime | None = None, schedule: Path | None = None) -> list[dict]:
    now = now or dt.datetime.now(UTC)
    lockf = open(common.path("state", "scheduler.lock"), "w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        common.log("scheduler", "tick_skipped_locked")
        return [{"status": "locked"}]
    try:
        con = init_db()
        beat("scheduler")
        tz = _tz()
        results = []
        for job in load(schedule):
            slot = latest_slot(job, now, tz)
            last = last_consumed(con, job["id"])
            last_slot = _parse(last["slot"]) if last else None
            if last_slot is not None and last_slot >= slot:
                continue
            if common.stopped():
                seen = con.execute("SELECT 1 FROM ops_sched_runs WHERE job_id=? AND slot=? AND status='skipped_stop'",
                                   (job["id"], _iso(slot))).fetchone()
                if not seen:
                    con.execute("INSERT INTO ops_sched_runs(job_id,slot,started,finished,status,detail) VALUES(?,?,?,?,?,?)",
                                (job["id"], _iso(slot), common.now(), common.now(), "skipped_stop", "emergency STOP set"))
                    common.log("scheduler", "job_skipped_stop", level="warning", job=job["id"], slot=_iso(slot))
                results.append({"job": job["id"], "status": "skipped_stop"})
                continue
            missed = missed_between(job, last_slot, slot, tz)
            results.append(run_job(con, job, slot, missed))
        con.close()
        return results
    finally:
        fcntl.flock(lockf, fcntl.LOCK_UN)
        lockf.close()


def overview(now: dt.datetime | None = None) -> list[dict]:
    now = now or dt.datetime.now(UTC)
    try:
        jobs = load()
    except Exception as e:
        return [{"id": "schedule.json", "error": str(e)}]
    con = init_db()
    tz = _tz()
    out = []
    for j in jobs:
        last = con.execute("SELECT * FROM ops_sched_runs WHERE job_id=? ORDER BY id DESC LIMIT 1", (j["id"],)).fetchone()
        lc = last_consumed(con, j["id"])
        slot = latest_slot(j, now, tz)
        out.append({"id": j["id"], "title": j.get("title", j["id"]), "every": j["every"],
                    "last": dict(last) if last else None,
                    "due_now": not lc or _parse(lc["slot"]) < slot,
                    "next": _iso(next_slot(j, now, tz))})
    con.close()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pipelines.ops.scheduler")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("tick")
    sub.add_parser("list")
    r = sub.add_parser("run")
    r.add_argument("job")
    a = ap.parse_args(argv)
    if a.cmd == "tick":
        res = tick()
        print(json.dumps(res, indent=1))
    elif a.cmd == "list":
        for j in overview():
            last = j.get("last") or {}
            print(f"{j['id']:<22} {j.get('every',''):<8} last={last.get('status','never'):<12} {last.get('slot','')}  next={j.get('next','')}")
    else:
        if common.stopped():
            print("emergency STOP is set: nothing starts", file=sys.stderr)
            sys.exit(2)
        job = next((j for j in load() if j["id"] == a.job), None)
        if not job:
            sys.exit(f"unknown job {a.job}")
        con = init_db()
        print(json.dumps(run_job(con, job, dt.datetime.now(UTC)), indent=1))


if __name__ == "__main__":
    main()
