"""Revenue and cost ledger. Revenue rows exist only when the owner entered them or an API returned them, with a reference.
Costs = ops_spend (ops subsystem) + fixed monthly costs from HOME/control/business.json (default: hosting $0)."""
from __future__ import annotations
import json, re
from pipelines import common
from pipelines.business import db as bdb

DEFAULT_FIXED = [{"name": "hosting", "usd": 0.0}]
MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def config() -> dict:
    p = common.path("control", "business.json")
    if p.exists():
        try:
            return json.loads(p.read_text())
        except json.JSONDecodeError:
            common.log("business", "config_unreadable", level="error")
    return {}


def fixed_costs() -> dict:
    items = config().get("fixed_monthly_costs", DEFAULT_FIXED)
    return {"items": items, "total": round(sum(float(i.get("usd", 0)) for i in items), 4)}


def add_revenue(con, usd: float, month: str, source: str, reference: str, note: str = "", actor: str = "owner") -> int:
    if source not in ("owner_entered", "api"):
        raise ValueError("revenue source must be owner_entered or api")
    if not reference or not reference.strip():
        raise ValueError("a reference is required (statement, payout id, API report)")
    if not MONTH_RE.match(month):
        raise ValueError("month must be YYYY-MM")
    if usd < 0:
        raise ValueError("revenue cannot be negative")
    if source == "owner_entered" and actor != "owner":
        raise PermissionError("owner_entered revenue must be entered by the owner")
    cur = con.execute("INSERT INTO biz_revenue(ts,month,usd,source,reference,note,actor) VALUES(?,?,?,?,?,?,?)",
                      (common.now(), month, float(usd), source, reference.strip(), note, actor))
    common.log("business", "revenue_added", month=month, usd=usd, source=source, actor=actor)
    return cur.lastrowid


def add_channel_stats(con, reference: str, subscribers=None, views=None, returning_viewers=None, source="owner_entered", actor="owner") -> int:
    if not reference or not reference.strip():
        raise ValueError("a reference is required (e.g. 'YouTube Studio overview, 2026-12-20')")
    if source == "owner_entered" and actor != "owner":
        raise PermissionError("owner_entered stats must be entered by the owner")
    if all(v is None for v in (subscribers, views, returning_viewers)):
        raise ValueError("give at least one number")
    cur = con.execute("INSERT INTO biz_channel_stats(ts,subscribers,views,returning_viewers,source,reference,actor) VALUES(?,?,?,?,?,?,?)",
                      (common.now(), subscribers, views, returning_viewers, source, reference.strip(), actor))
    return cur.lastrowid


def revenue_by_month(con) -> dict:
    return {r[0]: round(r[1], 4) for r in con.execute("SELECT month, SUM(usd) FROM biz_revenue GROUP BY month ORDER BY month")}


def variable_costs_by_month(con):
    """ops_spend per month, or None if the ops ledger does not exist yet."""
    if not bdb.table_exists(con, "ops_spend"):
        return None
    try:
        return {r[0]: round(r[1], 4) for r in con.execute("SELECT substr(ts,1,7), COALESCE(SUM(usd),0) FROM ops_spend GROUP BY 1 ORDER BY 1")}
    except Exception:
        return None


def profitability(con, current_month: str | None = None) -> list[dict]:
    current_month = current_month or common.now()[:7]
    rev, var, fixed = revenue_by_month(con), variable_costs_by_month(con), fixed_costs()
    months = sorted(set(rev) | set(var or {}) | {current_month})
    out = []
    for m in months:
        r = common.metric(rev[m], "verified", "owner-entered or API revenue rows with references") if m in rev else \
            common.metric(None, "unavailable", "no verified revenue row for this month (not the same as $0)")
        if var is None:
            c = common.metric(None, "unavailable", "ops_spend table not present; fixed costs known: %s" % fixed["total"])
        else:
            c = common.metric(round(var.get(m, 0.0) + fixed["total"], 4), "measured",
                              f"ops_spend {var.get(m, 0.0)} + fixed {fixed['total']}")
        if r["value"] is not None and c["value"] is not None:
            profit = common.metric(round(r["value"] - c["value"], 4), "measured", "revenue - costs")
        else:
            profit = common.metric(None, "unavailable", "needs verified revenue and costs")
        out.append({"month": m, "revenue_usd": r, "costs_usd": c, "profit_usd": profit,
                    "profitable": None if profit["value"] is None else profit["value"] > 0})
    return out
