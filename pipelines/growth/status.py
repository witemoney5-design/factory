"""status() for the dashboard (CONTRACT.md "Status interface"): cheap, no network calls, every number a metric."""
from __future__ import annotations

from pipelines import common


def status() -> dict:
    from pipelines.growth import db as gdb, feed, performance
    con = gdb.connect()
    try:
        f = feed.inbox(con)
        n_pk = con.execute("SELECT COUNT(DISTINCT item_id) FROM grw_packages").fetchone()[0]
        open_req = (con.execute("SELECT COUNT(*) FROM ops_requests WHERE status='open'").fetchone()[0]
                    if gdb.table_exists(con, "ops_requests") else None)
        waiting = con.execute("SELECT COUNT(DISTINCT request_id) FROM grw_request_log WHERE outcome='waiting'").fetchone()[0]
        failed = [dict(r) for r in con.execute("SELECT request_id, ts, detail FROM grw_request_log WHERE outcome='failed' "
                                               "ORDER BY ts DESC LIMIT 5")]
        perf_rows = con.execute("SELECT COUNT(*) FROM grw_performance").fetchone()[0]
    finally:
        con.close()
    not_ready = [i for i in f["items"] if not i["ready"]]
    r = f["reserve"]
    return {
        "publishing_mode": "manual: the owner publishes; FACTORY never uploads (upload integrations paused)",
        "reserve_level": r["level"] or "unknown (cadence not set)",
        "reserve_days": r["days"],
        "reserve_target_days": common.metric(r["target_days"], "verified", "owner target"),
        "production_priority": r["production_priority"],
        "packaged_items": common.metric(n_pk, "measured", "grw_packages"),
        "inbox_ready_unpublished": r["ready_unpublished"],
        "not_ready_items": common.metric(len(not_ready), "measured", "latest package failed inspection or checks"),
        "next_recommended": [{"item_id": i["item_id"], "platform": p, "time": v["recommended_time"]}
                             for i in f["items"] if i["ready"] for p, v in i["platforms"].items() if not v["published"]][:6],
        "open_requests": common.metric(open_req, "measured" if open_req is not None else "unavailable", "ops_requests"),
        "revisions_waiting_for_engine": common.metric(waiting, "measured", "grw_request_log"),
        "recent_failures": failed,
        "performance_rows": common.metric(perf_rows, "measured", "grw_performance (owner-entered + read-only APIs)"),
        "youtube_analytics": performance.youtube_analytics_status()["state"],
        "platform_upload_auth": "not connected (paused by design)",
    }
