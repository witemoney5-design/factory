"""Objectives and phase milestones, seeded from code. Progress is computed only from verified sources:
ops_publications, ops_manual_stats (owner-entered), read-only platform analytics, biz_revenue, ops_spend, finished renders."""
from __future__ import annotations
import json
from pipelines import common
from pipelines.business import db as bdb, sources, ledger

# (id, phase, title, metric_key, comparator, target, unit, data_source, manual)
M = []
def _m(id, phase, title, key, target, unit, src, defn="", manual=0, cmp=">="):
    M.append((id, phase, len(M), title, defn or f"{key} {cmp} {target:g} {unit}", key, cmp, float(target), unit, src, manual))

_PROD = "finished mp4 renders (file evidence)"
_PUB = "ops_publications (owner-pasted links)"
_VIEWS = "ops_manual_stats (owner-entered) and read-only YouTube Analytics"
_SUBS = "biz_channel_stats (owner-entered or API) else sum of followers_gained"
_REV = "biz_revenue (owner-entered or API, with reference)"
_m("first_production", "establishment", "First production finished", "productions_finished", 1, "videos", _PROD, "At least one finished video render exists (private demo counts as a production, not a release)")
_m("first_approved_release", "establishment", "First approved release", "approved_releases", 1, "videos", "ops_publications + ops_approvals", "A production with an owner 'approve' decision has a published link recorded")
_m("first_100_views", "establishment", "First 100 genuine views", "views", 100, "views", _VIEWS, "Platform-reported or owner-entered views; no bot filtering by FACTORY")
_m("first_10_subs", "establishment", "First 10 subscribers", "subscribers", 10, "subscribers", _SUBS)
_m("first_returning_viewers", "establishment", "First returning viewers", "returning_viewers", 1, "viewers", "biz_channel_stats (owner-entered from Studio audience tab)")
_m("subs_100", "discovery", "100 subscribers", "subscribers", 100, "subscribers", _SUBS)
_m("views_10k", "discovery", "10,000 views", "views", 10_000, "views", _VIEWS)
_m("genres_tested_3", "discovery", "Three genres with measured results", "genres_with_data", 3, "genres", "analytics store tags")
_m("subs_1k", "traction", "1,000 subscribers", "subscribers", 1_000, "subscribers", _SUBS)
_m("views_100k", "traction", "100,000 views", "views", 100_000, "views", _VIEWS)
_m("first_concluded_experiment", "traction", "First valid experiment concluded", "experiments_concluded", 1, "experiments", "biz_experiments")
_m("monetization_thresholds_verified", "monetization", "Verify current eligibility thresholds", "manual", 1, "check", "official platform docs (T-056); owner confirms", "Owner or agent records the current official thresholds with a link; FACTORY states no threshold unverified", manual=1)
_m("monetization_eligible", "monetization", "Eligible for monetization", "manual", 1, "check", "platform dashboard; owner confirms", manual=1)
_m("first_verified_revenue", "monetization", "First verified revenue", "verified_revenue_total", 0.01, "USD", _REV)
for usd in (1, 10, 100, 500, 1000):
    _m(f"month_revenue_{usd}", "profitability", f"${usd:,} revenue in a month", "best_month_revenue", usd, "USD", _REV)
_m("first_profitable_month", "profitability", "First profitable month", "profitable_months", 1, "months", "biz_revenue vs ops_spend + fixed costs")
_m("month_revenue_5000", "expansion", "$5,000 revenue in a month", "best_month_revenue", 5000, "USD", _REV)
_m("month_revenue_10000", "expansion", "$10,000 revenue in a month", "best_month_revenue", 10000, "USD", _REV)
for n, lab in ((100, "100"), (500, "500"), (1_000, "1k"), (5_000, "5k"), (10_000, "10k"), (50_000, "50k"), (100_000, "100k")):
    _m(f"followers_{lab}", "growth", f"{lab} followers", "subscribers", n, "followers", _SUBS)
_m("views_1m", "growth", "1M views", "views", 1_000_000, "views", _VIEWS)

PHASES = ["establishment", "discovery", "traction", "monetization", "profitability", "expansion", "growth"]

OBJECTIVES = [
    ("obj_original_channel", "Build an original, high-quality short-story channel", "Produce and release original stories the owner approves", "approved_releases", 1, ">=", "ops_publications + ops_approvals"),
    ("obj_audience", "Grow a genuine audience", "Subscribers and returning viewers measured from platform data", "subscribers", 1000, ">=", "analytics / owner-entered"),
    ("obj_profit", "Become profitable at near-zero cost", "A month with verified revenue above costs", "profitable_months", 1, ">=", "biz_revenue, ops_spend, fixed costs"),
    ("obj_budget", "Stay within the owner's budget", "Monthly spend never above budget_usd_monthly ($0 by default)", "spend_over_budget", 0, "<=", "ops_spend vs settings"),
    ("obj_learning", "Learn what works, one variable at a time", "Valid concluded experiments", "experiments_concluded", 1, ">=", "biz_experiments"),
]


def seed(con):
    for m in M:
        con.execute("""INSERT INTO biz_milestones(id,phase,ord,title,definition,metric_key,comparator,target,unit,data_source,manual)
            VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET phase=excluded.phase, ord=excluded.ord, title=excluded.title,
            definition=excluded.definition, metric_key=excluded.metric_key, comparator=excluded.comparator, target=excluded.target,
            unit=excluded.unit, data_source=excluded.data_source, manual=excluded.manual""", m)
    for i, o in enumerate(OBJECTIVES):
        con.execute("""INSERT INTO biz_objectives(id,title,description,metric_key,target,comparator,data_source,ord) VALUES(?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET title=excluded.title, description=excluded.description, metric_key=excluded.metric_key,
            target=excluded.target, comparator=excluded.comparator, data_source=excluded.data_source""", (*o[:1], o[1], o[2], o[3], o[4], o[5], o[6], i))


def compute_metrics(con, videos="load") -> dict:
    """Every metric the milestones need: common.metric dicts. Missing sources give 'unavailable', never 0."""
    U = lambda note: common.metric(None, "unavailable", note)
    if videos == "load":
        videos = sources.analytics_videos()
    mt = {}
    demos = sources.demo_renders()
    mt["productions_finished"] = common.metric(len(demos), "measured", f"{len(demos)} finished mp4 file(s) in {sources.demo_dir()}")
    rt = sources.release_totals(con, videos)
    pubs = sources.publications(con)
    mt["published_videos"] = common.metric(rt["published"], "measured", "ops_publications (owner-pasted links)") if rt["published"] is not None else U("ops_publications missing")
    if pubs is None or not bdb.table_exists(con, "ops_approvals"):
        mt["approved_releases"] = U("needs ops_publications and ops_approvals")
    else:
        latest = {}
        for r in con.execute("SELECT item_id, decision FROM ops_approvals ORDER BY id"):
            latest[str(r[0])] = r[1]
        n = len({(p["item_id"], p["platform"]) for p in pubs if latest.get(str(p["item_id"])) == "approve"})
        mt["approved_releases"] = common.metric(n, "measured", "published items whose latest owner decision is approve")
    mt["views"] = common.metric(rt["views"], "measured", "sources: " + ", ".join(rt["sources"]) + " (platform-reported or owner-entered)") if rt["views"] is not None else U("no owner-entered stats or analytics yet")
    snap = sources.latest_channel_stats(con)
    if snap and snap.get("subscribers") is not None:
        mt["subscribers"] = common.metric(snap["subscribers"], "verified" if snap["source"] == "api" else "measured", f"{snap['source']} snapshot {snap['ts']}: {snap['reference']}")
    elif rt["followers_gained"] is not None:
        mt["subscribers"] = common.metric(rt["followers_gained"], "measured", "sum of per-video followers gained; channel total not available (lower bound)")
    else:
        mt["subscribers"] = U("no channel stats entered and no analytics")
    if snap and snap.get("returning_viewers") is not None:
        mt["returning_viewers"] = common.metric(snap["returning_viewers"], "measured", f"{snap['source']} snapshot {snap['ts']}")
    else:
        mt["returning_viewers"] = U("not in analytics store; owner may enter from Studio")
    tags = [str((v.get("tags") or {}).get("genre")) for v in videos or [] if v.get("has_metrics") and (v.get("tags") or {}).get("genre")]
    mt["genres_with_data"] = common.metric(len(set(tags)), "measured", "distinct genres among videos with metrics") if videos is not None else U("analytics store missing")
    rev = ledger.revenue_by_month(con)
    mt["verified_revenue_total"] = common.metric(round(sum(rev.values()), 4), "verified", "biz_revenue rows") if rev else U("no verified revenue rows (not $0)")
    mt["best_month_revenue"] = common.metric(max(rev.values()), "verified", "best month in biz_revenue") if rev else U("no verified revenue rows")
    prof = ledger.profitability(con)
    known = [p for p in prof if p["profitable"] is not None]
    mt["profitable_months"] = common.metric(sum(1 for p in known if p["profitable"]), "measured", f"{len(known)} month(s) with revenue and costs known") if known else U("needs verified revenue and costs")
    mt["experiments_concluded"] = common.metric(con.execute("SELECT COUNT(*) FROM biz_experiments WHERE status='concluded' AND outcome IN ('supported','not_supported')").fetchone()[0], "measured", "biz_experiments")
    var = ledger.variable_costs_by_month(con)
    if var is None:
        mt["spend_over_budget"] = U("ops_spend missing")
    else:
        budget = float(common.settings()["budget_usd_monthly"])
        mt["spend_over_budget"] = common.metric(sum(1 for v in var.values() if v > budget + 1e-9), "measured", f"months where ops_spend exceeded budget ${budget}")
    return mt


def _met(cmp, v, t):
    return v >= t if cmp == ">=" else v <= t


def milestone_progress(con, videos="load", persist=True) -> list[dict]:
    mt = compute_metrics(con, videos)
    out = []
    demos = sources.demo_renders()
    for r in con.execute("SELECT * FROM biz_milestones ORDER BY ord").fetchall():
        r = dict(r)
        item = {k: r[k] for k in ("id", "phase", "title", "definition", "metric_key", "target", "unit", "data_source", "status", "achieved_at", "evidence")}
        if r["manual"]:
            item.update(current=common.metric(None, "unavailable", "manual milestone: needs owner/agent evidence"),
                        progress=None, state=r["status"] if r["status"] == "achieved" else "pending")
        else:
            cur = mt.get(r["metric_key"]) or common.metric(None, "unavailable", "unknown metric")
            item["current"] = cur
            if cur["source"] == "unavailable":
                item["progress"], item["state"] = None, ("achieved" if r["status"] == "achieved" else "unavailable")
            else:
                item["progress"] = round(min(1.0, cur["value"] / r["target"]), 4) if r["target"] else 1.0
                met = _met(r["comparator"], cur["value"], r["target"])
                item["state"] = "achieved" if (met or r["status"] == "achieved") else "in_progress" if cur["value"] else "pending"
                if met and r["status"] != "achieved" and persist:
                    ev = {"metric": r["metric_key"], "value": cur["value"], "source": cur["source"], "note": cur.get("note", "")}
                    if r["id"] == "first_production":
                        ev.update(files=demos, kind="private demo renders; not public releases")
                    con.execute("UPDATE biz_milestones SET status='achieved', achieved_at=?, evidence=?, actor='system' WHERE id=?", (common.now(), json.dumps(ev), r["id"]))
                    item.update(status="achieved", evidence=json.dumps(ev), achieved_at=common.now())
        out.append(item)
    return out


def mark_achieved(con, milestone_id: str, evidence: str, actor: str):
    """Manual milestones only; evidence (a link or statement) is mandatory."""
    row = con.execute("SELECT manual FROM biz_milestones WHERE id=?", (milestone_id,)).fetchone()
    if not row:
        raise KeyError(milestone_id)
    if not row[0]:
        raise ValueError("this milestone is computed from data and cannot be marked by hand")
    if not evidence or not evidence.strip() or actor not in ("owner",) and not actor.startswith("agent"):
        raise ValueError("evidence and an owner/agent actor are required")
    con.execute("UPDATE biz_milestones SET status='achieved', achieved_at=?, evidence=?, actor=? WHERE id=?", (common.now(), json.dumps({"statement": evidence}), actor, milestone_id))


def objectives_progress(con, videos="load") -> list[dict]:
    mt = compute_metrics(con, videos)
    out = []
    for o in con.execute("SELECT * FROM biz_objectives ORDER BY ord"):
        cur = mt.get(o["metric_key"]) or common.metric(None, "unavailable")
        met = None if cur["value"] is None else _met(o["comparator"], cur["value"], o["target"])
        out.append({"id": o["id"], "title": o["title"], "description": o["description"], "metric": o["metric_key"], "target": o["target"],
                    "current": cur, "met": met, "data_source": o["data_source"]})
    return out


def next_milestones(progress, n=3):
    return [p for p in progress if p["state"] != "achieved"][:n]
