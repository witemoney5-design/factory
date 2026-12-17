"""Watchdog: liveness, engine leases, disk and memory thresholds, stuck jobs, backup freshness.

  python3 -m pipelines.ops.watchdog tick     # factory-watchdog.timer, every 5 minutes
  python3 -m pipelines.ops.watchdog report   # daily health report -> HOME/reports/health-YYYY-MM-DD.json

Each finding opens (or refreshes) one row in ops_incidents keyed by (kind, subject), with the corrective
action taken or recommended; it is resolved automatically when the condition clears. Restarts are done by
systemd (Restart=on-failure); the watchdog does not kill or start services itself. Light: one /proc read,
one statvfs, a few SQL queries; `du` at most hourly.
"""
from __future__ import annotations

import argparse, datetime as dt, gzip, importlib, importlib.util, json, os, shutil, sqlite3, subprocess, sys, time
import urllib.request
from pathlib import Path

from pipelines import common
from pipelines.ops import resources
from pipelines.ops.db import init_db, beat, heartbeats

DISK_WARN, DISK_CRIT, DISK_STOP = 85.0, 95.0, 97.0
MEM_WARN = 95.0
SCHED_STALE_S = 20 * 60          # timer fires every 5 min
DASH_STALE_S = 5 * 60            # dashboard beats every 60 s while running
BACKUP_STALE_H = 36
VERIFY_STALE_D = 8
ENGINE_RUNNER_STALE_S = 120
ENGINE_TASK_SILENT_S = 15 * 60   # handlers must heartbeat at least every 60 s
LOG_ROTATE_BYTES = 20 * 1024 * 1024
LOG_KEEP = 5
SERVICES = ("factory-engine.service", "factory-dashboard.service", "factory-scheduler.timer",
            "factory-watchdog.timer", "factory-backup.timer")


# ---------------------------------------------------------------- incidents
def open_incident(con, kind: str, subject: str, severity: str, detail: str, action: str) -> int:
    r = con.execute("SELECT id FROM ops_incidents WHERE status='open' AND kind=? AND subject=?", (kind, subject)).fetchone()
    t = common.now()
    if r:
        con.execute("UPDATE ops_incidents SET last_seen=?, count=count+1, severity=?, detail=?, action=? WHERE id=?",
                    (t, severity, detail[:2000], action[:2000], r["id"]))
        return r["id"]
    cur = con.execute("INSERT INTO ops_incidents(opened,last_seen,severity,kind,subject,detail,action) VALUES(?,?,?,?,?,?,?)",
                      (t, t, severity, kind, subject, detail[:2000], action[:2000]))
    common.log("watchdog", "incident_opened", level="error" if severity == "critical" else "warning",
               kind=kind, subject=subject, detail=detail[:300], action=action[:300])
    return cur.lastrowid


def resolve(con, kind: str, keep_subjects: set[str], by: str = "watchdog") -> int:
    """Resolve open incidents of `kind` whose subject is no longer failing."""
    n = 0
    for r in con.execute("SELECT id, subject FROM ops_incidents WHERE status='open' AND kind=?", (kind,)).fetchall():
        if r["subject"] not in keep_subjects:
            con.execute("UPDATE ops_incidents SET status='resolved', resolved=?, resolved_by=? WHERE id=?",
                        (common.now(), by, r["id"]))
            common.log("watchdog", "incident_resolved", kind=kind, subject=r["subject"])
            n += 1
    return n


def resolve_by_owner(incident_id: int, note: str = "") -> None:
    con = init_db()
    con.execute("UPDATE ops_incidents SET status='resolved', resolved=?, resolved_by=?, action=COALESCE(action,'') || ? "
                "WHERE id=? AND status='open'", (common.now(), "owner", f" | owner: {note}" if note else "", incident_id))
    con.close()
    common.log("ops", "incident_resolved_by_owner", id=incident_id)


def incidents(status: str | None = None, limit: int = 200) -> list[dict]:
    con = init_db()
    q, args = "SELECT * FROM ops_incidents", ()
    if status:
        q, args = q + " WHERE status=?", (status,)
    rows = [dict(r) for r in con.execute(q + " ORDER BY status='open' DESC, last_seen DESC LIMIT ?", (*args, limit))]
    con.close()
    return rows


# ---------------------------------------------------------------- helpers
def _age_s(iso: str | None) -> float | None:
    if not iso:
        return None
    try:
        return (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(iso)).total_seconds()
    except ValueError:
        return None


def rotate_logs(max_bytes: int = LOG_ROTATE_BYTES, keep: int = LOG_KEEP) -> list[str]:
    """Gzip *.jsonl files over max_bytes to <name>.1.gz (shifting older ones), keep `keep` generations."""
    rotated = []
    logdir = common.HOME / "logs"
    for p in sorted(logdir.glob("*.jsonl")) if logdir.exists() else []:
        if p.stat().st_size < max_bytes:
            continue
        for i in range(keep, 0, -1):
            older = p.with_name(f"{p.name}.{i}.gz")
            if older.exists():
                if i == keep:
                    older.unlink()
                else:
                    older.replace(p.with_name(f"{p.name}.{i + 1}.gz"))
        tmp = p.with_name(p.name + ".rotating")
        p.replace(tmp)
        with open(tmp, "rb") as src, gzip.open(p.with_name(f"{p.name}.1.gz"), "wb", compresslevel=6) as dst:
            shutil.copyfileobj(src, dst)
        tmp.unlink()
        rotated.append(p.name)
    if rotated:
        common.log("watchdog", "logs_rotated", files=rotated)
    return rotated


def systemd_state() -> dict:
    """{unit: active-state} when systemd manages FACTORY here; {} when it does not (container, dev machine)."""
    if not shutil.which("systemctl") or not Path("/run/systemd/system").exists():
        return {}
    out = {}
    for u in SERVICES:
        try:
            r = subprocess.run(["systemctl", "show", u, "--property=LoadState,ActiveState,SubState,NRestarts"],
                               capture_output=True, text=True, timeout=5)
            props = dict(l.split("=", 1) for l in r.stdout.splitlines() if "=" in l)
            if props.get("LoadState") == "loaded":
                out[u] = props
        except (OSError, subprocess.TimeoutExpired):
            pass
    return out


def dashboard_alive(port: int | None = None) -> bool:
    port = port or int(os.environ.get("FACTORY_DASHBOARD_PORT", "8787"))
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


# ---------------------------------------------------------------- checks
def check_resources(con, found: dict) -> dict:
    s = resources.sample()
    resources.store(s)
    dp = s["disk_home"]["used_pct"]["value"]
    sub = str(common.HOME)
    if dp is not None and dp >= DISK_WARN:
        actions = []
        rot = rotate_logs()
        if rot:
            actions.append(f"rotated logs {rot}")
        try:
            from pipelines.ops import backup
            gone = backup.rotate()
            if gone:
                actions.append(f"removed {len(gone)} old backups beyond rotation")
        except Exception as e:
            actions.append(f"backup rotation failed: {e}")
        sev = "warning"
        if dp >= DISK_STOP and not common.stopped():
            from pipelines.ops import controls
            controls.emergency_stop(actor="watchdog", reason=f"disk {dp}% full: protecting the database")
            actions.append("emergency STOP set (owner resumes after freeing space)")
            sev = "critical"
        elif dp >= DISK_CRIT:
            sev = "critical"
        actions.append("free space: check HOME/cache and render outputs (python3 -m pipelines.ops.audit storage)")
        open_incident(con, "disk", sub, sev, f"disk holding {sub} is {dp}% full (measured, statvfs)", "; ".join(actions))
        found.setdefault("disk", set()).add(sub)
    mp = s["memory"]["used_pct"]["value"]
    if mp is not None and mp >= MEM_WARN:
        open_incident(con, "memory", "ram", "warning", f"memory {mp}% used ({s['memory']['used_pct'].get('note','')})",
                      "heavy tasks queue on the heavy lock; lower pool concurrency in Controls if this persists")
        found.setdefault("memory", set()).add("ram")
    return s


def check_services(con, found: dict) -> dict:
    hb = heartbeats()
    units = systemd_state()
    out = {"systemd": bool(units), "units": units}
    for u, p in units.items():
        if p.get("ActiveState") == "failed":
            open_incident(con, "service", u, "critical", f"{u} is failed ({p.get('SubState')}, restarts {p.get('NRestarts')})",
                          f"systemd Restart=on-failure gave up; inspect `journalctl -u {u}` then `sudo systemctl restart {u}`")
            found.setdefault("service", set()).add(u)
    # scheduler: its heartbeat must be fresh once it has ever run
    sch = hb.get("scheduler")
    age = _age_s(sch["ts"]) if sch else None
    if age is not None and age > SCHED_STALE_S and not common.stopped():
        open_incident(con, "service", "scheduler", "warning", f"scheduler last ticked {age / 60:.0f} min ago",
                      "check `systemctl list-timers factory-scheduler.timer`; missed jobs catch up once on the next tick")
        found.setdefault("service", set()).add("scheduler")
    # dashboard: heartbeat stale AND /healthz unreachable
    d = hb.get("dashboard")
    dage = _age_s(d["ts"]) if d else None
    if dage is not None and dage > DASH_STALE_S and not dashboard_alive():
        open_incident(con, "service", "dashboard", "warning", f"dashboard silent for {dage / 60:.0f} min and /healthz unreachable",
                      "systemd restarts factory-dashboard (Restart=on-failure); else `journalctl -u factory-dashboard`")
        found.setdefault("service", set()).add("dashboard")
    out["heartbeats"] = hb
    return out


def check_engine(con, found: dict) -> dict:
    """Use the engine's own API: runner.recover_expired requeues tasks whose lease expired."""
    if importlib.util.find_spec("pipelines.engine") is None:
        return {"available": False, "reason": "engine not installed"}
    out = {"available": True}
    try:
        edb = importlib.import_module("pipelines.engine.db")
        econ = edb.connect()
        try:
            runner = importlib.import_module("pipelines.engine.runner")
            if not common.stopped():
                n = runner.recover_expired(econ, runner_id="ops-watchdog")
                out["leases_recovered"] = n
                if n:
                    open_incident(con, "engine_lease", f"tick-{common.now()[:13]}", "info",
                                  f"{n} task lease(s) had expired (runner died or stalled)",
                                  "requeued with backoff by engine.runner.recover_expired (counts as an attempt)")
            t = time.time()
            stale = econ.execute("SELECT id, host, pid, heartbeat_at FROM eng_runners WHERE state NOT IN ('stopped','exited') "
                                 "AND heartbeat_at < ? AND heartbeat_at > ?", (t - ENGINE_RUNNER_STALE_S, t - 86400)).fetchall()
            silent = econ.execute("SELECT id, kind, heartbeat_at, started_at FROM eng_tasks WHERE state='running' "
                                  "AND COALESCE(heartbeat_at, started_at) < ?", (t - ENGINE_TASK_SILENT_S,)).fetchall()
        finally:
            econ.close()
        out["stale_runners"] = len(stale)
        out["silent_tasks"] = len(silent)
        for r in stale:
            open_incident(con, "engine_runner", r["id"], "warning",
                          f"engine runner {r['id']} (pid {r['pid']} on {r['host']}) silent for {(t - (r['heartbeat_at'] or 0)) / 60:.0f} min",
                          "its leases expire and are requeued; systemd restarts factory-engine (Restart=on-failure)")
            found.setdefault("engine_runner", set()).add(r["id"])
        for r in silent:
            open_incident(con, "stuck_task", r["id"], "warning",
                          f"engine task {r['id']} ({r['kind']}) has not heartbeated for {ENGINE_TASK_SILENT_S // 60}+ min",
                          "the task's timeout kills it; if it repeats, the handler must call ctx.heartbeat() every 60 s")
            found.setdefault("stuck_task", set()).add(r["id"])
    except sqlite3.OperationalError as e:
        out = {"available": False, "reason": f"engine tables not ready: {e}"}
    except Exception as e:
        out = {"available": False, "reason": f"{type(e).__name__}: {e}"}
    return out


def check_scheduler_runs(con, found: dict) -> None:
    from pipelines.ops import scheduler
    try:
        jobs = {j["id"]: j for j in scheduler.load()}
    except Exception as e:
        open_incident(con, "schedule", "schedule.json", "critical", f"schedule unreadable: {e}", "fix infrastructure/schedule.json")
        found.setdefault("schedule", set()).add("schedule.json")
        return
    for r in con.execute("SELECT * FROM ops_sched_runs WHERE status='running'").fetchall():
        limit = int(jobs.get(r["job_id"], {}).get("timeout_s", 3600)) * 2 + 300
        age = _age_s(r["started"])
        if age is not None and age > limit:
            con.execute("UPDATE ops_sched_runs SET status='abandoned', finished=?, detail=COALESCE(detail,'') || ? WHERE id=?",
                        (common.now(), " | abandoned by watchdog", r["id"]))
            open_incident(con, "stuck_job", r["job_id"], "warning",
                          f"scheduled job {r['job_id']} ran {age / 60:.0f} min (limit {limit / 60:.0f})",
                          "marked abandoned; it runs again at its next slot")
            found.setdefault("stuck_job", set()).add(r["job_id"])
    for jid in jobs:
        last = con.execute("SELECT status, detail, slot FROM ops_sched_runs WHERE job_id=? AND status NOT IN ('running','skipped_stop') "
                           "ORDER BY id DESC LIMIT 1", (jid,)).fetchone()
        if last and last["status"] == "failed":
            open_incident(con, "job_failed", jid, "warning", f"last run (slot {last['slot']}) failed: {(last['detail'] or '')[:400]}",
                          f"log in HOME/logs/jobs/{jid}.log; it runs again at its next slot, or `python3 -m pipelines.ops.scheduler run {jid}`")
            found.setdefault("job_failed", set()).add(jid)


def check_backups(con, found: dict) -> None:
    last = con.execute("SELECT * FROM ops_backups ORDER BY ts DESC LIMIT 1").fetchone()
    age = _age_s(last["ts"]) if last else None
    if last is None:
        open_incident(con, "backup", "freshness", "info", "no backup has been made yet",
                      "the backup timer makes one daily; now: python3 -m pipelines.ops.backup run")
        found.setdefault("backup", set()).add("freshness")
    elif age > BACKUP_STALE_H * 3600:
        open_incident(con, "backup", "freshness", "warning", f"latest backup is {age / 3600:.0f} h old",
                      "check factory-backup.timer; run python3 -m pipelines.ops.backup run")
        found.setdefault("backup", set()).add("freshness")
    v = con.execute("SELECT verified, verified_ts FROM ops_backups WHERE verified IS NOT NULL ORDER BY verified_ts DESC LIMIT 1").fetchone()
    if v and v["verified"] == "failed":
        open_incident(con, "backup", "verification", "critical", "latest restore verification failed",
                      "python3 -m pipelines.ops.backup verify --latest shows the problems; make a new backup")
        found.setdefault("backup", set()).add("verification")


def tick() -> dict:
    con = init_db()
    beat("watchdog")
    found: dict[str, set] = {}
    out = {"ts": common.now()}
    for name, fn in (("resources", check_resources), ("services", check_services), ("engine", check_engine),
                     ("scheduler", check_scheduler_runs), ("backups", check_backups)):
        try:
            out[name] = fn(con, found)
        except Exception as e:  # one broken check never hides the others
            common.log("watchdog", "check_failed", level="error", check=name, error=f"{type(e).__name__}: {e}")
            open_incident(con, "watchdog_check", name, "warning", f"check {name} failed: {type(e).__name__}: {e}",
                          "fix pipelines/ops/watchdog.py; other checks still ran")
            found.setdefault("watchdog_check", set()).add(name)
    try:  # "new video ready" notifications (channels are off unless the owner turned one on)
        from pipelines.ops import notify
        out["notify"] = notify.check_and_notify()
    except Exception as e:
        common.log("watchdog", "notify_failed", level="warning", error=f"{type(e).__name__}: {e}")
    for kind in ("disk", "memory", "service", "engine_runner", "stuck_task", "stuck_job", "job_failed", "schedule",
                 "backup", "watchdog_check"):
        resolve(con, kind, found.get(kind, set()))
    # one-off informational incidents (lease recoveries) close themselves after a day
    con.execute("UPDATE ops_incidents SET status='resolved', resolved=?, resolved_by='watchdog' "
                "WHERE status='open' AND kind='engine_lease' AND opened < ?",
                (common.now(), (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1)).isoformat(timespec="seconds")))
    out["open_incidents"] = con.execute("SELECT COUNT(*) FROM ops_incidents WHERE status='open'").fetchone()[0]
    con.close()
    common.log("watchdog", "tick", open_incidents=out["open_incidents"])
    return out


def report() -> dict:
    """Daily health report (used by the scheduler's health-check job)."""
    t = tick()
    from pipelines.ops import scheduler, spend
    con = init_db()
    last_backup = con.execute("SELECT ts, verified FROM ops_backups ORDER BY ts DESC LIMIT 1").fetchone()
    con.close()
    rep = {"ts": common.now(), "stopped": common.stopped(), "settings": common.settings(),
           "resources": resources.latest(), "open_incidents": incidents("open"),
           "jobs": scheduler.overview(), "last_backup": dict(last_backup) if last_backup else None,
           "spend": spend.summary(), "engine": t.get("engine")}
    p = common.path("reports", f"health-{common.now()[:10]}.json")
    p.write_text(json.dumps(rep, indent=1, default=str))
    common.log("watchdog", "health_report", path=str(p), open_incidents=len(rep["open_incidents"]))
    return {"path": str(p), "open_incidents": len(rep["open_incidents"]), "stopped": rep["stopped"]}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pipelines.ops.watchdog")
    ap.add_argument("cmd", choices=["tick", "report"])
    a = ap.parse_args(argv)
    res = tick() if a.cmd == "tick" else report()
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
