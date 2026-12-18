"""Consumer of the owner's Content Inbox buttons (ops_requests, written by T-055).

- regenerate_package   -> a new package version (new text and time; the thumbnail is kept)  -> status done / failed
- regenerate_thumbnail -> a new package version with a thumbnail from a different frame      -> status done / failed
- revise_video         -> handed to the engine as a task when pipelines.engine has a revision handler (status done);
                          otherwise the row stays `open` and grw_request_log records it as waiting for one.
Every outcome is also logged in grw_request_log. This module only ever changes ops_requests.status.
"""
from __future__ import annotations

import json

from pipelines import common
from pipelines.growth import db as gdb, packaging

REVISE_KINDS = ("production.revise", "video.revise", "story.revise")   # whichever the engine registers first


def _log(con, rid: int, outcome: str, detail) -> None:
    con.execute("INSERT INTO grw_request_log(request_id, ts, outcome, detail) VALUES(?,?,?,?)",
                (rid, common.now(), outcome, json.dumps(detail, default=str)[:4000]))


def _set(con, rid: int, status: str) -> bool:
    return con.execute("UPDATE ops_requests SET status=? WHERE id=? AND status='open'", (status, rid)).rowcount == 1


def engine_video(con, item_id: str) -> str | None:
    """Rendered video of a finished engine production (eng_tasks, read-only)."""
    if not gdb.table_exists(con, "eng_tasks"):
        return None
    r = con.execute("SELECT params, outputs FROM eng_tasks WHERE production_id=? AND kind='episode.render' AND state='done' "
                    "ORDER BY finished_at DESC LIMIT 1", (item_id,)).fetchone()
    if not r:
        return None
    out = gdb.jload(r["outputs"], {}) or {}
    return out.get("file") or out.get("out") or gdb.jload(r["params"], {}).get("out")


def _ensure_known(con, item_id: str) -> None:
    if packaging.item(item_id):
        return
    v = engine_video(con, item_id)
    if not v:
        raise KeyError(f"{item_id}: no registered video and no finished engine render")
    packaging.register(item_id, v, item_id)


def _revise(con, req: dict) -> tuple[str, dict]:
    try:
        from pipelines.engine import core, registry
    except Exception as e:
        return "waiting", {"reason": f"engine not importable: {e}"}
    registry.discover()
    kind = next((k for k in REVISE_KINDS if k in registry.REGISTRY), None)
    if not kind:
        return "waiting", {"reason": f"the engine has no revision handler yet (looked for {list(REVISE_KINDS)})"}
    g = core.submit([{"name": "revise", "kind": kind, "params": {"item_id": req["item_id"], "note": req.get("note") or "",
                                                                "request_id": req["id"]}}],
                    key=f"revise:{req['id']}", production_id=req["item_id"], meta={"from": "ops_requests", "request_id": req["id"]})
    return "done", {"engine_kind": kind, "graph": g}


def process(limit: int = 20) -> list[dict]:
    """Handle open requests, oldest first. Returns one result per request looked at."""
    con = gdb.connect()
    if not gdb.table_exists(con, "ops_requests"):
        con.close()
        return []
    reqs = [dict(r) for r in con.execute("SELECT * FROM ops_requests WHERE status='open' ORDER BY id LIMIT ?", (limit,))]
    waiting_logged = {r[0] for r in con.execute("SELECT request_id FROM grw_request_log WHERE outcome='waiting'")}
    results = []
    for req in reqs:
        if common.stopped():
            break
        rid, kind, iid = req["id"], req["kind"], req["item_id"]
        try:
            if kind == "revise_video":
                outcome, detail = _revise(con, req)
            elif kind in ("regenerate_package", "regenerate_thumbnail"):
                _ensure_known(con, iid)
                res = packaging.build(iid, regenerate_thumbnail=(kind == "regenerate_thumbnail"),
                                      reuse_thumbnail=(kind == "regenerate_package"), note=req.get("note"))
                outcome, detail = "done", res
            else:
                outcome, detail = "failed", {"error": f"unknown request kind {kind!r}"}
        except Exception as e:  # the owner sees "failed" and the reason in the log
            outcome, detail = "failed", {"error": f"{type(e).__name__}: {e}"}
        if outcome in ("done", "failed"):
            _set(con, rid, outcome)
            _log(con, rid, outcome, detail)
        elif rid not in waiting_logged:
            _log(con, rid, outcome, detail)
        common.log("growth", "request_processed", level="info" if outcome != "failed" else "warning", request_id=rid, kind=kind,
                   item_id=iid, outcome=outcome)
        results.append({"id": rid, "kind": kind, "item_id": iid, "outcome": outcome, "detail": detail})
    con.close()
    return results


def package_finished_productions(limit: int = 10) -> list[dict]:
    """Package finished engine productions that have no package yet (refusals are logged, not raised)."""
    con = gdb.connect()
    out = []
    try:
        if not gdb.table_exists(con, "eng_tasks"):
            return []
        done = [r[0] for r in con.execute("SELECT production_id FROM eng_tasks WHERE production_id IS NOT NULL GROUP BY production_id "
                                          "HAVING SUM(state!='done')=0 LIMIT 200")]
        have = set(gdb.latest_packages(con))
    finally:
        con.close()
    for iid in [d for d in done if d not in have][:limit]:
        try:
            con = gdb.connect()
            _ensure_known(con, iid)
            con.close()
            out.append({"item_id": iid, "result": packaging.build(iid)})
        except Exception as e:
            out.append({"item_id": iid, "error": f"{type(e).__name__}: {e}"})
    return out
