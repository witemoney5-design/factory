"""Verification model (SCHEMA.md "Verification rule"), the candidate gate, the markdown verification report and the
dossier importer.

Rule applied to each claim from the sources listed in its source_ids:
- tertiary sources (Wikipedia, encyclopedias) never count; sources with credibility 'low' never count;
- independence: sources sharing an independence_group count once (a NULL group counts as its own group);
- verified: >= 2 independent groups, at least one of them primary or high-credibility secondary, none contradicting;
- single_source: exactly one counting group and no contradiction (needs owner review before use as a plain fact);
- disputed: a linked source contradicts (its notes start with 'contradicts' or 'disputes'), or the claim was set disputed by a reviewer;
- false: only a reviewer sets it; unverified: nothing counts.
"""
from __future__ import annotations

import json
from pathlib import Path

from pipelines import common
from . import categories as cats, db as rdb

CLAIM_TYPES = ("fact", "allegation", "eyewitness", "theory", "folklore", "unresolved")
SECTION = {"fact": "Verified facts", "allegation": "Allegations", "eyewitness": "Eyewitness accounts", "theory": "Theories",
           "folklore": "Folklore", "unresolved": "Unresolved questions"}
MANUAL = ("disputed", "false")      # reviewer decisions are never auto-upgraded


def _contradicts(src) -> bool:
    n = (src["notes"] or "").strip().lower()
    return n.startswith("contradicts") or n.startswith("disputes")


def source_ids(claim) -> list[int]:
    raw = claim["source_ids"]
    v = raw if isinstance(raw, list) else (rdb.jload(raw, []) or [])  # DB rows hold JSON text; dossiers hold lists
    return [int(x) for x in v if str(x).lstrip("-").isdigit()]


def evaluate(claim, sources: dict[int, dict]) -> tuple[str, str]:
    """(status, reason) for one claim row, from the source rows (by id)."""
    if claim["status"] in MANUAL:
        return claim["status"], "set by a reviewer"
    linked = [sources[i] for i in source_ids(claim) if i in sources]
    if any(_contradicts(s) for s in linked):
        return "disputed", "a linked source contradicts this claim"
    counting = [s for s in linked if s["kind"] != "tertiary" and s["credibility"] in ("high", "medium")]
    groups: dict[str, list] = {}
    for s in counting:
        groups.setdefault(s["independence_group"] or f"source-{s['id']}", []).append(s)
    strong = any(s["kind"] == "primary" or (s["kind"] == "secondary" and s["credibility"] == "high") for s in counting)
    if len(groups) >= 2 and strong:
        return "verified", f"{len(groups)} independent groups, at least one primary or high-credibility secondary"
    if len(groups) >= 2:
        return "single_source", "2 groups but none primary or high-credibility secondary: owner review"
    if len(groups) == 1:
        return "single_source", "one independent group: owner review before use as a plain fact"
    return "unverified", ("only tertiary or low-credibility sources" if linked else "no sources linked")


def _sources(con, cid) -> dict[int, dict]:
    return {r["id"]: dict(r) for r in con.execute("SELECT * FROM rsc_sources WHERE candidate_id=?", (cid,))}


def verify_candidate(cid: str, *, con=None) -> dict:
    """Recompute every claim's status; set the candidate's status from its fact claims. Returns a summary."""
    own = con is None
    con = con or rdb.connect()
    try:
        cand = con.execute("SELECT status FROM rsc_candidates WHERE id=?", (cid,)).fetchone()
        if not cand:
            raise KeyError(cid)
        srcs = _sources(con, cid)
        counts: dict[str, int] = {}
        facts = []
        for c in con.execute("SELECT * FROM rsc_claims WHERE candidate_id=?", (cid,)).fetchall():
            st, why = evaluate(c, srcs)
            con.execute("UPDATE rsc_claims SET status=?, checked=?, note=COALESCE(note, ?) WHERE id=?", (st, common.now(), why, c["id"]))
            counts[st] = counts.get(st, 0) + 1
            if c["claim_type"] == "fact":
                facts.append(st)
        status = cand["status"]
        if status not in ("produced", "rejected") and facts:
            if "disputed" in facts:
                status = "disputed_core"
            elif all(s == "verified" for s in facts):
                status = "verified"
            else:
                status = "researching"
            con.execute("UPDATE rsc_candidates SET status=?, updated=? WHERE id=?", (status, common.now(), cid))
        elif status == "lead" and counts:
            con.execute("UPDATE rsc_candidates SET status='researching', updated=? WHERE id=?", (common.now(), cid))
            status = "researching"
        return {"candidate": cid, "status": status, "claims": counts}
    finally:
        if own:
            con.close()


def gate(cid: str, version: int | None = None, *, con=None) -> dict:
    """Candidate gate: the candidate may be produced only if its script validates and every cited claim is verified or phrased to
    match its type. Returns {ok, problems}. Does not change status."""
    from . import script
    own = con is None
    con = con or rdb.connect()
    try:
        res = script.validate_stored(cid, version, con=con)
        return {"ok": res["ok"], "problems": res["problems"], "version": res.get("version")}
    finally:
        if own:
            con.close()


# ---------------------------------------------------------------- report
def report(cid: str, *, con=None, write: bool = True) -> str | Path:
    """Markdown verification report. Written to FACTORY_HOME/research/reports/<id>.md; returns the path (or the text if write=False)."""
    own = con is None
    con = con or rdb.connect()
    try:
        c = con.execute("SELECT * FROM rsc_candidates WHERE id=?", (cid,)).fetchone()
        if not c:
            raise KeyError(cid)
        srcs = _sources(con, cid)
        claims = [dict(r) for r in con.execute("SELECT * FROM rsc_claims WHERE candidate_id=? ORDER BY id", (cid,))]
        sc = rdb.jload(c["score_detail"], {}) or {}
        L = [f"# Verification report: {c['title']}", "",
             f"- Candidate: `{cid}`  |  Category: {cats.CATEGORIES.get(c['category'], {}).get('label', c['category'])}",
             f"- Status: **{c['status']}**  |  Year: {c['year'] or 'unknown'}  |  Place: {c['place'] or 'unknown'}",
             f"- Score: {c['score'] if c['score'] is not None else 'not scored'}"
             + (f" ({sc.get('score_status', 'heuristic')}: keyword and metadata heuristic, not an audience measure)" if sc else ""),
             f"- Generated: {common.now()}", "",
             "Rule: a claim is *verified* when at least two sources in different independence groups support it, at least one primary or "
             "high-credibility secondary, and none contradicts it. Tertiary sources (Wikipedia, encyclopedias) are discovery only and never count.", ""]
        if not claims:
            L += ["No claims have been recorded yet: this candidate is an unresearched lead.", ""]
        for t in CLAIM_TYPES:
            rows = [x for x in claims if x["claim_type"] == t and x["status"] != "disputed"]
            if not rows:
                continue
            L += [f"## {SECTION[t]}", ""]
            for x in rows:
                refs = ", ".join(f"S{i}" for i in source_ids(x)) or "no sources"
                L.append(f"- [{x['status']}] {x['text']} ({refs})" + (f" - {x['note']}" if x["note"] else ""))
            L.append("")
        disp = [x for x in claims if x["status"] == "disputed"]
        if disp:
            L += ["## Disputed", ""]
            for x in disp:
                refs = ", ".join(f"S{i}" for i in source_ids(x)) or "no sources"
                L.append(f"- ({x['claim_type']}) {x['text']} ({refs})" + (f" - {x['note']}" if x["note"] else ""))
            L.append("")
        L += ["## Sources", "", "| Ref | Kind | Group | Credibility | Publisher | Published | Title | Licence |", "|---|---|---|---|---|---|---|---|"]
        for i, s in srcs.items():
            L.append(f"| S{i} | {s['kind']} | {s['independence_group'] or '-'} | {s['credibility'] or '-'} | {s['publisher'] or '-'} | "
                     f"{s['published'] or '-'} | [{(s['title'] or s['url'])[:70]}]({s['url']}) | {s['licence'] or '-'} |")
        L.append("")
        text = "\n".join(L)
        if not write:
            return text
        p = common.path("research", "reports", f"{cid}.md")
        p.write_text(text)
        return p
    finally:
        if own:
            con.close()


# ---------------------------------------------------------------- dossier importer
def import_dossier(path: str | Path, *, con=None) -> dict:
    """Import a dossier JSON (SCHEMA shape): {candidate:{...} | top-level candidate fields, sources:[...], claims:[...],
    rsc_scripts:[{version, beats}] (or script:{beats})}. The candidate's category may be an id or the owner's label; claim ids in
    sources/claims/beats are file-local and are remapped to database ids.
    Sources may carry a local `id` or `ref`; claims' source_ids may use those. A source's `excerpt` (or `excerpts` list) is stored
    for quote checking. Idempotent: re-importing replaces the candidate's sources, claims and imported script version."""
    own = con is None
    con = con or rdb.connect()
    d = json.loads(Path(path).read_text())
    cand = dict(d.get("candidate") or {k: v for k, v in d.items() if k not in ("sources", "claims", "script")})
    for need in ("id", "title", "category"):
        if not cand.get(need):
            raise ValueError(f"dossier lacks candidate.{need}")
    by_label = {c["label"].lower(): k for k, c in cats.CATEGORIES.items()}
    cand["category"] = cand["category"] if cand["category"] in cats.CATEGORIES else by_label.get(str(cand["category"]).lower(), cand["category"])
    if cand["category"] not in cats.CATEGORIES:
        raise ValueError(f"unknown category {cand['category']!r}")
    cid, now = cand["id"], common.now()
    try:
        con.execute("BEGIN IMMEDIATE")
        exists = con.execute("SELECT 1 FROM rsc_candidates WHERE id=?", (cid,)).fetchone()
        if exists:
            con.execute("UPDATE rsc_candidates SET title=?, category=?, year=?, place=?, summary=?, discovered_via=COALESCE(?,discovered_via), "
                        "wikidata_qid=COALESCE(?,wikidata_qid), notes=COALESCE(?,notes), updated=? WHERE id=?",
                        (cand["title"], cand["category"], cand.get("year"), cand.get("place"), cand.get("summary"), cand.get("discovered_via"),
                         cand.get("wikidata_qid"), cand.get("notes"), now, cid))
            con.execute("DELETE FROM rsc_scripts WHERE candidate_id=?", (cid,))
            con.execute("DELETE FROM rsc_sources WHERE candidate_id=?", (cid,))
            con.execute("DELETE FROM rsc_claims WHERE candidate_id=?", (cid,))
        else:
            from . import dedupe
            con.execute("INSERT INTO rsc_candidates(id,title,category,year,place,summary,discovered_via,wikidata_qid,sitelinks,status,dedupe_key,"
                        "notes,created,updated) VALUES(?,?,?,?,?,?,?,?,?,'researching',?,?,?,?)",
                        (cid, cand["title"], cand["category"], cand.get("year"), cand.get("place"), cand.get("summary"),
                         cand.get("discovered_via") or f"dossier: {Path(path).name}", cand.get("wikidata_qid"), cand.get("sitelinks"),
                         dedupe.key(cand["title"], cand.get("year"), cand.get("place")), cand.get("notes"), now, now))
        idmap: dict[str, int] = {}
        excerpts: dict[str, str] = {}
        for i, s in enumerate(d.get("sources") or [], 1):
            if s.get("kind") not in ("primary", "secondary", "tertiary") or not s.get("url"):
                raise ValueError(f"source {i}: needs url and kind primary|secondary|tertiary")
            cur = con.execute("INSERT INTO rsc_sources(candidate_id,url,title,publisher,published,accessed,kind,independence_group,credibility,"
                              "licence,notes) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                              (cid, s["url"], s.get("title"), s.get("publisher"), s.get("published"), s.get("accessed") or now[:10], s["kind"],
                               s.get("independence_group"), s.get("credibility"), s.get("licence"), s.get("notes")))
            keys = {str(s["id"]) if "id" in s else "", str(s.get("ref", ""))} - {""}
            if not keys:                      # positions only when the file gives no ids or refs
                keys = {str(i)}
            for k in keys:
                idmap[k] = cur.lastrowid
            ex = s.get("excerpts") or ([s["excerpt"]] if s.get("excerpt") else [])
            if ex:
                excerpts[str(cur.lastrowid)] = "\n".join(ex)
        claim_map: dict[str, int] = {}
        for i, c in enumerate(d.get("claims") or [], 1):
            if c.get("claim_type") not in CLAIM_TYPES:
                raise ValueError(f"claim {i}: claim_type must be one of {CLAIM_TYPES}")
            ids = []
            for ref in c.get("source_ids") or []:
                if str(ref) not in idmap:
                    raise ValueError(f"claim {i}: unknown source reference {ref!r}")
                ids.append(idmap[str(ref)])
            st = c.get("status") if c.get("status") in MANUAL else "unverified"
            cur = con.execute("INSERT INTO rsc_claims(candidate_id,text,claim_type,status,source_ids,note,checked) VALUES(?,?,?,?,?,?,?)",
                              (cid, c["text"], c["claim_type"], st, json.dumps(ids), c.get("note") or None, None))
            claim_map[str(c.get("id", i))] = cur.lastrowid
        rdb.set_feature(con, cid, "excerpts", excerpts)
        if d.get("media_candidates"):
            rdb.set_feature(con, cid, "media_candidates", d["media_candidates"])
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    res = verify_candidate(cid, con=con)
    out = {"n_sources": len(d.get("sources") or []), "n_claims": len(d.get("claims") or []), **res}
    scripts = d.get("rsc_scripts") or ([d["script"]] if d.get("script") else [])
    if scripts:
        from . import script
        out["scripts"] = []
        for sc in scripts:
            beats = sc.get("beats") if isinstance(sc, dict) else sc
            beats = [{**b, "claim_ids": [claim_map[str(x)] for x in b.get("claim_ids") or [] if str(x) in claim_map]} for b in beats]
            r = script.store(cid, beats, con=con, version=sc.get("version") if isinstance(sc, dict) else None)
            out["scripts"].append({"version": r["version"], "ok": r["ok"], "problems": r["problems"]})
    common.log("research", "dossier_imported", candidate=cid, claims=out["n_claims"])
    if own:
        con.close()
    return out
