"""Owner decisions (CONTRACT.md "Owner decisions"): table ops_approvals, written only by the dashboard's
owner session. Growth and distribution (T-054) read it; they never write it.

Visual format gate (owner instruction, 2026-12-17): public releases in the current floating-cutout
style are suspended until the owner approves a new animated format. The suspension is a constant here,
not a setting, so no approval row and no software can lift it for the old format: release_allowed()
refuses any item whose visual format is in SUSPENDED_FORMATS. Approving the "visual_format" item only
clears the way for productions made in the NEW format.
"""
from __future__ import annotations

from pipelines import common
from pipelines.ops.db import init_db

DECISIONS = ("approve", "reject", "revise")

SUSPENDED_FORMATS = {
    "floating-cutout": "Public releases of the floating-cutout style (character cut-outs floating over "
                       "generated plates) are suspended by the owner until a new animated format is approved.",
}
FORMAT_ITEM = {
    "item_type": "visual_format",
    "item_id": "new-animated-format",
    "title": "Visual format approval: new animated format",
    "detail": "Pending owner review. The current floating-cutout style is suspended for public release; "
              "nothing in the old format can be scheduled, whatever is decided here. Approving records the "
              "owner's acceptance of the new animated format only.",
    "source": "owner instruction 2026-12-17",
}
# status() keys a subsystem may use to offer items for approval: list of {item_type, item_id, title, ...}
QUEUE_KEYS = ("awaiting_approval", "approval_queue", "pending_approval", "approvals_pending")


def record(item_type: str, item_id: str, decision: str, note: str = "", *, actor: str) -> int:
    if actor != "owner":
        common.log("ops", "approval_refused", level="warning", actor=actor, item_type=item_type, item_id=item_id)
        raise PermissionError("only the owner records approvals")
    if decision not in DECISIONS:
        raise ValueError(f"decision must be one of {DECISIONS}")
    if decision == "revise" and not note.strip():
        raise ValueError("a revision request needs a note")
    if not item_type.strip() or not item_id.strip():
        raise ValueError("item_type and item_id are required")
    con = init_db()
    cur = con.execute("INSERT INTO ops_approvals(item_type,item_id,decision,note,actor,ts) VALUES(?,?,?,?,?,?)",
                      (item_type.strip(), item_id.strip(), decision, note.strip()[:2000], actor, common.now()))
    con.close()
    common.log("ops", "approval_recorded", item_type=item_type, item_id=item_id, decision=decision, actor=actor)
    return cur.lastrowid


def latest(item_type: str, item_id: str) -> dict | None:
    con = init_db()
    r = con.execute("SELECT * FROM ops_approvals WHERE item_type=? AND item_id=? ORDER BY id DESC LIMIT 1",
                    (item_type, item_id)).fetchone()
    con.close()
    return dict(r) if r else None


def history(limit: int = 100) -> list[dict]:
    con = init_db()
    rows = [dict(r) for r in con.execute("SELECT * FROM ops_approvals ORDER BY id DESC LIMIT ?", (limit,))]
    con.close()
    return rows


def format_suspended(visual_format: str | None) -> bool:
    return (visual_format or "").strip().lower() in SUSPENDED_FORMATS


def release_allowed(item_type: str, item_id: str, visual_format: str | None = None) -> tuple[bool, str]:
    """The contract's public-release rule plus the visual format gate. Read-only helper for T-054."""
    if format_suspended(visual_format):
        return False, SUSPENDED_FORMATS[visual_format.strip().lower()]
    s = common.settings()
    if common.stopped():
        return False, "emergency STOP is set"
    if s.get("publishing_paused", True):
        return False, "publishing is paused"
    if not s.get("public_publishing_approved", False):
        return False, "public publishing policy not approved by the owner (T-014)"
    row = latest(item_type, item_id)
    if not row or row["decision"] != "approve":
        return False, "latest owner decision is not 'approve'"
    if visual_format is None:
        return False, "visual format unknown: releases must declare their format"
    return True, "ok"


def queue(subsystem_status: dict | None = None) -> list[dict]:
    """Items awaiting a decision: the visual format item plus whatever subsystems offer in status()."""
    items = [dict(FORMAT_ITEM)]
    for name, st in (subsystem_status or {}).items():
        if not isinstance(st, dict):
            continue
        for key in QUEUE_KEYS:
            val = st.get(key)
            if isinstance(val, dict) and "value" in val:  # a metric-wrapped list
                val = val["value"]
            if isinstance(val, list):
                for it in val[:200]:
                    if isinstance(it, dict) and it.get("item_id"):
                        items.append({"item_type": str(it.get("item_type") or "production"),
                                      "item_id": str(it["item_id"]),
                                      "title": str(it.get("title") or it["item_id"]),
                                      "detail": str(it.get("detail") or ""),
                                      "visual_format": it.get("visual_format"),
                                      "source": name})
    seen, out = set(), []
    for it in items:
        k = (it["item_type"], it["item_id"])
        if k in seen:
            continue
        seen.add(k)
        it["latest"] = latest(*k)
        it["suspended"] = format_suspended(it.get("visual_format"))
        out.append(it)
    return out
