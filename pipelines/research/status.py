"""status() for the dashboard (pipelines/CONTRACT.md): cheap, no network calls, every number a metric."""
from __future__ import annotations

from pipelines import common


def status() -> dict:
    from . import categories, db as rdb
    con = rdb.connect()
    try:
        n = con.execute("SELECT COUNT(*) FROM rsc_candidates").fetchone()[0]
        by_status = {r["status"]: r["n"] for r in con.execute("SELECT status, COUNT(*) n FROM rsc_candidates GROUP BY status")}
        by_cat = {r["category"]: r["n"] for r in con.execute("SELECT category, COUNT(*) n FROM rsc_candidates GROUP BY category")}
        scored = con.execute("SELECT COUNT(*) FROM rsc_candidates WHERE score IS NOT NULL").fetchone()[0]
        enriched = con.execute("SELECT COUNT(*) FROM rsc_features WHERE key='hits'").fetchone()[0]
        claims = {r["status"]: r["n"] for r in con.execute("SELECT status, COUNT(*) n FROM rsc_claims GROUP BY status")}
        top = [{"id": r["id"], "title": r["title"], "category": r["category"], "score": r["score"]} for r in
               con.execute("SELECT id,title,category,score FROM rsc_candidates WHERE status IN ('lead','researching','verified') "
                           "AND score IS NOT NULL ORDER BY score DESC LIMIT 5")]
    finally:
        con.close()
    target = 500
    return {
        "candidates": common.metric(n, "measured", "rsc_candidates"),
        "target": common.metric(target, "verified", "owner target: rolling database of at least 500 candidates"),
        "progress_to_target": common.metric(round(100 * n / target, 1), "measured", "percent"),
        "by_status": common.metric(by_status, "measured"),
        "by_category": common.metric({c: by_cat.get(c, 0) for c in categories.CATEGORIES}, "measured"),
        "scored": common.metric(scored, "measured", "heuristic scores (not audience data)"),
        "enriched_with_source_hits": common.metric(enriched, "measured"),
        "claims_by_status": common.metric(claims, "measured"),
        "top_leads": top,
        "sources": {"wikidata": "connector ready", "loc": "connector ready", "chronicling_america": "connector ready",
                    "internet_archive": "connector ready", "nasa_images": "connector ready", "crossref": "connector ready",
                    "wikipedia": "connector ready; may be unavailable from some networks (403/429); probed on use",
                    "reddit": "unavailable: needs API access", "google_trends": "unavailable: needs API access"},
    }
