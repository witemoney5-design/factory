"""Discovery: run each category's Wikidata queries, insert de-duplicated leads, then optionally enrich with media/source
hit counts from LOC, Chronicling America, Internet Archive, NASA and Crossref. Real records only: every lead carries the
URL it came from. Wikipedia (when reachable), Reddit and Google Trends are reported with their availability."""
from __future__ import annotations

import concurrent.futures as cf
import re

from pipelines import common
from . import categories as cats, db as rdb, dedupe
from .connectors import base, chronicling_america, crossref, internet_archive, loc, nasa_images, stubs, wikidata, wikipedia

JUNK_DESC = ("wikimedia", "disambiguation")
JUNK_TITLE = re.compile(r"^(list of|category:|template:|portal:)", re.I)


def slug(title: str, year: int | None) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", dedupe.norm(title)).strip("-")[:60] or "item"
    return f"{year}-{s}" if year and str(year) not in s else s


def _unique_id(con, base_id: str, qid: str | None) -> str:
    cid, n = base_id, 1
    while con.execute("SELECT 1 FROM rsc_candidates WHERE id=?", (cid,)).fetchone():
        n += 1
        cid = f"{base_id}-{(qid or '').lower() or n}" if n == 2 and qid else f"{base_id}-{n}"
    return cid


def usable(lead: dict) -> bool:
    d = (lead.get("description") or "").lower()
    return bool(lead.get("title")) and not JUNK_TITLE.match(lead["title"]) and not any(j in d for j in JUNK_DESC)


def summary_text(lead: dict) -> str:
    d = (lead.get("description") or "").strip()
    bits = []
    if d:
        bits.append(d[0].upper() + d[1:].rstrip(".") + ".")
    where = []
    if lead.get("place"):
        where.append(f"Place: {lead['place']}")
    if lead.get("year"):
        where.append(f"Year: {lead['year']}")
    if where:
        bits.append("; ".join(where) + ".")
    return " ".join(bits)


def insert_lead(con, idx: dedupe.Index, lead: dict, category: str, via: str) -> str | None:
    """Insert one lead unless it duplicates an existing candidate. Returns the new id or None."""
    qid, title, year, place = lead.get("qid"), lead["title"], lead.get("year"), lead.get("place") or ""
    if idx.find(title, year, place, qid):
        return None
    cid = _unique_id(con, slug(title, year), qid)
    now = common.now()
    con.execute("INSERT INTO rsc_candidates(id,title,category,year,place,summary,discovered_via,wikidata_qid,sitelinks,status,"
                "dedupe_key,created,updated) VALUES(?,?,?,?,?,?,?,?,?,'lead',?,?,?)",
                (cid, title, category, year, place or None, summary_text(lead), via, qid, lead.get("sitelinks"),
                 dedupe.key(title, year, place), now, now))
    con.execute("INSERT INTO rsc_sources(candidate_id,url,title,publisher,published,accessed,kind,independence_group,credibility,licence,notes) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (cid, lead["url"], title, "Wikidata", None, now[:10], "tertiary", "wikidata", "medium", lead.get("licence", "CC0 (Wikidata)"),
                 "Discovery only; tertiary sources never count toward verification."))
    idx.add(cid, title, year, place, qid)
    return cid


def discover(category: str | None = None, limit: int | None = None, *, con=None, max_queries: int | None = None) -> dict:
    """Run category queries. `limit` caps the number of NEW leads. Returns a report dict."""
    own = con is None
    con = con or rdb.connect()
    idx = dedupe.Index(con.execute("SELECT id,title,year,place,wikidata_qid FROM rsc_candidates"))
    todo = [category] if category else list(cats.CATEGORIES)
    if category and category not in cats.CATEGORIES:
        raise KeyError(f"unknown category {category!r}")
    rep = {"categories": {}, "unavailable": [], "added": 0}
    nq = 0
    try:
        for cid in todo:
            c = cats.CATEGORIES[cid]
            r = rep["categories"].setdefault(cid, {"added": 0, "duplicates": 0, "queries": []})
            for q in c["queries"]:
                if common.stopped() or (limit is not None and rep["added"] >= limit) or (max_queries and nq >= max_queries):
                    break
                nq += 1
                res = base.safe(wikidata.leads, q["classes"], min_sitelinks=q["min"], max_sitelinks=q["max"], limit=q["limit"],
                                subclasses=q["subclasses"], extra=q["extra"], prop=q["prop"], labels=q["labels"])
                if res["status"] != "ok":
                    r["queries"].append({"name": q["name"], "status": "unavailable", "reason": res["reason"]})
                    rep["unavailable"].append({"category": cid, "query": q["name"], "reason": res["reason"]})
                    continue
                added = dup = 0
                for lead in res["items"]:
                    if limit is not None and rep["added"] >= limit:
                        break
                    if not usable(lead):
                        continue
                    if insert_lead(con, idx, lead, cid, f"wikidata: {lead['url']} (query: {q['name']})"):
                        added += 1
                        rep["added"] += 1
                    else:
                        dup += 1
                r["added"] += added
                r["duplicates"] += dup
                r["queries"].append({"name": q["name"], "status": "ok", "rows": len(res["items"]), "added": added})
    finally:
        if own:
            con.close()
    common.log("research", "discover", added=rep["added"], unavailable=len(rep["unavailable"]))
    return rep


GENERIC_SF = {"only", "accidentally", "mistaken", "strange", "unusual", "sounds fake"}


def derive_sound_fake(con) -> int:
    """Move leads whose title+summary match a distinctive keyword (or two generic ones) of 'stories that sound fake but are real'
    into that category. Wikidata descriptions are short, so few leads match; the count is reported, never inflated."""
    sf = "stories-that-sound-fake-but-are-real"
    kws = cats.CATEGORIES[sf]["keywords"]
    strong = [k for k in kws if k not in GENERIC_SF]
    n = 0
    for r in con.execute("SELECT id,title,summary FROM rsc_candidates WHERE status='lead' AND category!=?", (sf,)).fetchall():
        t = f"{r['title']} {r['summary']}".lower()
        if any(k in t for k in strong) or sum(1 for k in GENERIC_SF if k in t) >= 2:
            con.execute("UPDATE rsc_candidates SET category=?, updated=? WHERE id=?", (sf, common.now(), r["id"]))
            n += 1
    return n


# ---------------------------------------------------------------- enrichment
CONNECTORS = {"loc": loc, "chronicling_america": chronicling_america, "internet_archive": internet_archive,
              "nasa_images": nasa_images, "crossref": crossref}


def _query_for(name: str, title: str) -> str:
    t = re.sub(r"\s*\(.*?\)", "", title).strip()
    return f'"{t}"' if name in ("loc", "chronicling_america") else t


def enrich(limit: int = 100, *, con=None, connectors: tuple[str, ...] = tuple(CONNECTORS)) -> dict:
    """Store source-hit counts for leads lacking them (rsc_features 'hits'), best-scored leads first (run `score` before this).
    Hosts are queried in parallel, 1 req/s each."""
    own = con is None
    con = con or rdb.connect()
    try:
        rows = con.execute("SELECT id,title FROM rsc_candidates WHERE status IN ('lead','researching') AND id NOT IN "
                           "(SELECT candidate_id FROM rsc_features WHERE key='hits') "
                           "ORDER BY (score IS NULL), score DESC, COALESCE(sitelinks,0) ASC LIMIT ?", (limit,)).fetchall()
        results: dict[str, dict] = {r["id"]: {} for r in rows}
        status: dict[str, str] = {}

        def work(name):
            mod = CONNECTORS[name]
            fails = 0
            for r in rows:
                if common.stopped() or fails >= 3:      # three failures in a row: the host is unavailable, stop asking it
                    status[name] = "unavailable" if fails >= 3 else "stopped"
                    return
                res = base.safe(mod.count_and_hits, _query_for(name, r["title"]), 3)
                if res["status"] == "ok":
                    fails = 0
                    results[r["id"]][name] = {"total": res["items"]["total"],
                                              "samples": [{"title": h["title"], "url": h["url"], "date": h["date"], "licence": h["licence"]}
                                                          for h in res["items"]["hits"][:2]]}
                else:
                    fails += 1
                    results[r["id"]][name] = {"unavailable": res["reason"]}
            status.setdefault(name, "ok")

        with cf.ThreadPoolExecutor(max_workers=len(connectors)) as ex:
            list(ex.map(work, connectors))
        for cid, hits in results.items():
            rdb.set_feature(con, cid, "hits", hits)
        return {"enriched": len(rows), "connector_status": status}
    finally:
        if own:
            con.close()


def source_status() -> dict:
    """Availability of the non-Wikidata lead sources (Wikipedia is probed through the cache)."""
    return {"wikipedia": wikipedia.status(), "reddit": stubs.reddit()["reason"], "google_trends": stubs.google_trends()["reason"]}
