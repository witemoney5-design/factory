"""status() for the dashboard (CONTRACT.md "Status interface"): cheap, no network, every number a metric."""
from __future__ import annotations

import datetime as dt

from pipelines import common


def _age_min(iso):
    try:
        return round((dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(iso)).total_seconds() / 60, 1)
    except (TypeError, ValueError):
        return None


def status() -> dict:
    from pipelines.ops import approvals, resources, spend
    from pipelines.ops.db import init_db, heartbeats
    con = init_db()
    hb = heartbeats()
    services = {}
    for svc in ("dashboard", "scheduler", "watchdog", "backup"):
        h = hb.get(svc)
        services[svc] = (common.metric(_age_min(h["ts"]), "measured", f"minutes since last heartbeat ({h['ts']})")
                         if h else common.metric(None, "unavailable", "never ran on this machine"))
    inc = con.execute("SELECT severity, COUNT(*) n FROM ops_incidents WHERE status='open' GROUP BY severity").fetchall()
    by_sev = {r["severity"]: r["n"] for r in inc}
    last_b = con.execute("SELECT ts, verified, bytes FROM ops_backups ORDER BY ts DESC LIMIT 1").fetchone()
    mem_n = con.execute("SELECT COUNT(*) FROM ops_memory").fetchone()[0]
    last_runs = con.execute("SELECT status, COUNT(*) n FROM ops_sched_runs WHERE started >= ? GROUP BY status",
                            ((dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)).isoformat(timespec="seconds"),)).fetchall()
    pending_format = approvals.latest(approvals.FORMAT_ITEM["item_type"], approvals.FORMAT_ITEM["item_id"])
    con.close()
    s = common.settings()
    try:
        from pipelines.ops import inbox
        inbox_state = inbox.reserve()
        con2 = init_db()
        inbox_state["publications"] = common.metric(con2.execute("SELECT COUNT(*) FROM ops_publications").fetchone()[0],
                                                    "measured", "owner-marked publications (ops_publications)")
        inbox_state["open_requests"] = common.metric(con2.execute("SELECT COUNT(*) FROM ops_requests WHERE status='open'").fetchone()[0],
                                                     "measured", "ops_requests")
        con2.close()
    except Exception as e:
        inbox_state = {"error": common.metric(None, "unavailable", str(e))}
    return {
        "available": True,
        "stopped": common.stopped(),
        "publishing_mode": "manual: the owner publishes; FACTORY never uploads",
        "content_inbox": inbox_state,
        "services_minutes_since_heartbeat": services,
        "open_incidents": {sev: common.metric(by_sev.get(sev, 0), "measured", "ops_incidents") for sev in ("critical", "warning", "info")},
        "last_backup": {
            "age_hours": common.metric(round(_age_min(last_b["ts"]) / 60, 1), "measured", last_b["ts"]) if last_b
            else common.metric(None, "unavailable", "no backup yet"),
            "verified": (last_b["verified"] or "not yet") if last_b else "no backup",
            "bytes": common.metric(last_b["bytes"], "measured", "archive size") if last_b
            else common.metric(None, "unavailable", "no backup yet"),
        },
        "scheduler_runs_7d": {r["status"]: common.metric(r["n"], "measured", "ops_sched_runs, last 7 days") for r in last_runs},
        "memory_facts": common.metric(mem_n, "measured", "ops_memory rows"),
        "resources": resources.latest(),
        "spend": spend.summary(),
        "visual_format": {
            "suspended_formats": sorted(approvals.SUSPENDED_FORMATS),
            "new_format_decision": pending_format["decision"] if pending_format else "pending owner review",
        },
    }
