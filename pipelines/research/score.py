"""Deterministic 0-100 story score from the owner's 11 criteria. Label: HEURISTIC (Assumption), not a model or audience measure.

Every criterion is 0-100 and has a documented rule in RULES. The inputs behind each value are stored in score_detail so
the owner can audit any score. `model_score` and `owner_score` are reserved fields for a later model or the owner's own
judgement; when `owner_score` is set it becomes the candidate's `score`, then `model_score`, else the heuristic total.
Reject flags: poorly_sourced, gratuitously_graphic, duplicate.
"""
from __future__ import annotations

import json
import math
import re

from pipelines import common
from . import categories as cats, db as rdb, dedupe

VERSION = 1
WEIGHTS = {"curiosity": 11, "emotional_impact": 9, "opening_hook": 10, "unexpected_twists": 8, "visual_potential": 9,
           "audience_relevance": 8, "originality": 10, "historical_significance": 7, "retention_potential": 9,
           "shareability": 8, "evidence_quality": 11}
assert sum(WEIGHTS.values()) == 100

RULES = {
    "curiosity": "30 + 14 per curiosity word (unexplained, vanished, unsolved, secret, lost, first, only, never, unknown...) in title+summary, "
                 "+10 for categories built on a mystery (unsolved, unexplained, missing, ocean, space...); cap 100.",
    "emotional_impact": "30 + 12 per human-stakes word (survived, rescued, trapped, saved, killed, family, children, sacrificed...), "
                        "+ category prior (survival, heroes, animals +15; true horror, disasters +10); cap 100.",
    "opening_hook": "35 + 15 if a year is known + 10 if a place is known + 12 per hook word (only, first, last, vanished, never, "
                    "impossible) + 8 if a number appears in the summary + 8 if the title has at most 6 words; cap 100.",
    "unexpected_twists": "30 + 14 per twist word (but, however, turned out, actually, hoax, secretly, impostor, betrayed, accidentally, "
                         "discovered) + category prior (betrayals, coincidences, scientific discoveries, sound-fake +20); cap 100. "
                         "Short descriptions rarely expose twists, so this stays low until the dossier is researched.",
    "visual_potential": "25 + 15 per visual word (ship, ruins, island, tunnel, storm, cave, ice, city, desert, mountain...) "
                        "+ archival media: 10 per source family with hits (LOC, Chronicling America, Internet Archive, NASA) "
                        "+ 10 if the year is 1840 or later (photographic era); cap 100.",
    "audience_relevance": "category prior for short-form true-story audiences (50-85) + 10 if the item has 10 or more language editions. "
                          "Assumption: no audience data exists yet; replace with measured retention once the owner enters stats.",
    "originality": "Lesser-known favoured, by Wikipedia language editions: <6 -> 45, 6-7 -> 75, 8-25 -> 100, 26-40 -> 70, 41-60 -> 40, >60 -> 15; "
                   "unknown -> 50. -20 if a near-duplicate exists.",
    "historical_significance": "20 + 16 * ln(sitelinks / 3) (sitelinks 3..90 span 20..75) + 10 if before 1990 + 10 if a government or "
                               "scientific source family has hits; cap 100.",
    "retention_potential": "35 + 12 per narrative-arc word (expedition, escape, search, trial, investigation, rescue, journey, siege, "
                           "manhunt, days, years) + 10 if the summary names a place and a year; cap 100.",
    "shareability": "0.5 * curiosity + 0.3 * emotional impact + 0.1 * visual potential + 10 if 'sounds-fake' words appear; cap 100.",
    "evidence_quality": "Unresearched lead: capped at 60 = 10 + 8 per source family with hits (LOC, Chronicling America, Internet Archive, "
                        "NASA, Crossref) + log10(total hits) * 6. Not enriched: 20. Researched: 40 per verified claim share + "
                        "10 per independent primary or secondary source group, up to 100. Tertiary sources never count.",
}

CURIOSITY = ["unexplained", "vanished", "disappear", "unsolved", "secret", "lost", "first", "only", "never", "unknown", "mystery", "strange",
             "unidentified", "last", "hidden", "forgotten", "impossible", "survived", "unusual", "abandoned"]
HUMAN = ["survived", "survivor", "rescued", "rescue", "trapped", "saved", "killed", "died", "family", "children", "child", "sacrificed",
         "refused", "stranded", "lost", "mother", "father", "crew", "passengers", "victims", "hero", "orphan"]
HOOK = ["only", "first", "last", "vanished", "never", "impossible", "unknown", "lost", "survived", "disappeared", "secret"]
TWIST = ["but", "however", "turned out", "actually", "hoax", "secretly", "impostor", "betray", "accidentally", "discovered", "revealed",
         "mistaken", "unexpected", "coincidence", "traitor", "double agent", "fake"]
VISUAL = ["ship", "ruins", "island", "tunnel", "storm", "cave", "ice", "city", "desert", "mountain", "ocean", "sea", "volcano", "aircraft",
          "plane", "train", "mine", "castle", "temple", "lighthouse", "polar", "arctic", "jungle", "bridge", "dam", "rocket", "spacecraft"]
NARRATIVE = ["expedition", "escape", "search", "trial", "investigation", "rescue", "journey", "siege", "manhunt", "days", "years", "voyage",
             "mission", "operation", "flight", "attempt", "heist", "crossing"]
SOUND_FAKE = ["bizarre", "absurd", "emu", "molasses", "declared war", "sounds fake", "strange", "unusual", "exploding"]
GRAPHIC = ["gore", "mutilat", "dismember", "torture", "rape", "sexual assault", "child abuse", "decapitat", "snuff", "necrophil", "beheading",
           "cannibal", "sexual abuse", "child sexual", "lynching"]
SOURCE_FAMILIES = ("loc", "chronicling_america", "internet_archive", "nasa_images")

CAT_CURIOSITY = {"unsolved-mysteries", "unexplained-phenomena", "missing-civilizations", "ocean-mysteries", "space-mysteries",
                 "people-who-disappeared", "lost-expeditions", "internet-mysteries", "medical-mysteries", "documented-paranormal-claims"}
CAT_EMOTION = {"real-survival-stories": 15, "real-life-heroes": 15, "animal-survival-stories": 15, "military-survival-stories": 12,
               "true-horror": 10, "disasters-and-accidents": 10, "disturbing-historical-events": 8, "people-who-disappeared": 8,
               "prison-escapes": 8, "incredible-coincidences": 8}
CAT_TWIST = {"historical-betrayals": 20, "incredible-coincidences": 20, "strange-scientific-discoveries": 20,
             "stories-that-sound-fake-but-are-real": 20, "true-crime": 12, "prison-escapes": 12, "declassified-government-operations": 14,
             "billion-dollar-failures": 10}
CAT_AUDIENCE = {"true-crime": 85, "unsolved-mysteries": 85, "real-survival-stories": 85, "disasters-and-accidents": 75, "true-horror": 80,
                "people-who-disappeared": 80, "space-mysteries": 75, "ocean-mysteries": 75, "prison-escapes": 80,
                "stories-that-sound-fake-but-are-real": 85, "unexplained-phenomena": 75, "lost-expeditions": 75,
                "animal-survival-stories": 80, "real-life-heroes": 75, "declassified-government-operations": 75}
DEFAULT_AUDIENCE = 60


_PAT: dict[str, re.Pattern] = {}


def _count(words, text):
    """Number of distinct words/phrases found at a word start (so 'but' does not match 'about'; 'disappear' matches 'disappeared')."""
    n = 0
    for w in words:
        p = _PAT.get(w) or _PAT.setdefault(w, re.compile(r"\b" + re.escape(w)))
        if p.search(text):
            n += 1
    return n


def _hits_info(feat: dict) -> dict:
    h = feat.get("hits")
    if not h:
        return {"enriched": False, "families": 0, "total": 0, "by": {}}
    by = {k: v.get("total", 0) for k, v in h.items() if isinstance(v, dict) and "total" in v}
    fam = sum(1 for k in SOURCE_FAMILIES if by.get(k, 0) > 0)
    return {"enriched": True, "families": fam, "total": sum(by.values()), "by": by,
            "crossref": by.get("crossref", 0) > 0, "reachable": len(by)}


def _sitelink_originality(sl) -> int:
    if sl is None:
        return 50
    if sl < 6:
        return 45
    if sl < 8:
        return 75
    if sl <= 25:
        return 100
    if sl <= 40:
        return 70
    if sl <= 60:
        return 40
    return 15


def evidence_inputs(con, cid: str) -> dict:
    srcs = con.execute("SELECT kind, independence_group FROM rsc_sources WHERE candidate_id=?", (cid,)).fetchall()
    groups = {s["independence_group"] or f"u{i}" for i, s in enumerate(srcs) if s["kind"] in ("primary", "secondary")}
    claims = con.execute("SELECT status FROM rsc_claims WHERE candidate_id=?", (cid,)).fetchall()
    nver = sum(1 for c in claims if c["status"] == "verified")
    return {"independent_groups": len(groups), "claims": len(claims), "verified_claims": nver}


def compute(row: dict, feat: dict, ev: dict, *, near_duplicate: bool = False) -> dict:
    """Pure function: candidate row + features + evidence summary -> score_detail dict (without model/owner fields)."""
    text = f"{row['title']} {row.get('summary') or ''}".lower()
    cat, year, sl = row["category"], row.get("year"), row.get("sitelinks")
    hi = _hits_info(feat)
    crit: dict[str, dict] = {}

    def put(name, value, **inputs):
        crit[name] = {"value": int(round(max(0, min(100, value)))), "weight": WEIGHTS[name], "inputs": inputs}

    n = _count(CURIOSITY, text)
    put("curiosity", 30 + 14 * n + (10 if cat in CAT_CURIOSITY else 0), words=n, mystery_category=cat in CAT_CURIOSITY)
    n = _count(HUMAN, text)
    put("emotional_impact", 30 + 12 * n + CAT_EMOTION.get(cat, 0), words=n, category_prior=CAT_EMOTION.get(cat, 0))
    n = _count(HOOK, text)
    nw = len(row["title"].split())
    put("opening_hook", 35 + (15 if year else 0) + (10 if row.get("place") else 0) + 12 * n + (8 if re.search(r"\d", row.get("summary") or "") else 0)
        + (8 if nw <= 6 else 0), year=bool(year), place=bool(row.get("place")), words=n, title_words=nw)
    n = _count(TWIST, text)
    put("unexpected_twists", 30 + 14 * n + CAT_TWIST.get(cat, 0), words=n, category_prior=CAT_TWIST.get(cat, 0))
    n = _count(VISUAL, text)
    put("visual_potential", 25 + 15 * n + 10 * hi["families"] + (10 if year and year >= 1840 else 0), words=n,
        media_families=hi["families"], photographic_era=bool(year and year >= 1840))
    base_aud = CAT_AUDIENCE.get(cat, DEFAULT_AUDIENCE)
    put("audience_relevance", base_aud + (10 if sl and sl >= 10 else 0), category_prior=base_aud, sitelinks=sl)
    put("originality", _sitelink_originality(sl) - (20 if near_duplicate else 0), sitelinks=sl, near_duplicate=near_duplicate)
    sig = 20 + (16 * math.log(max(sl, 3) / 3) if sl else 0) + (10 if year and year < 1990 else 0)
    gov = bool(hi.get("by", {}).get("nasa_images") or hi.get("by", {}).get("loc"))
    put("historical_significance", sig + (10 if gov else 0), sitelinks=sl, before_1990=bool(year and year < 1990), government_family=gov)
    n = _count(NARRATIVE, text)
    put("retention_potential", 35 + 12 * n + (10 if row.get("place") and year else 0), words=n)
    sf = _count(SOUND_FAKE, text)
    put("shareability", 0.5 * crit["curiosity"]["value"] + 0.3 * crit["emotional_impact"]["value"] + 0.1 * crit["visual_potential"]["value"]
        + (10 if sf else 0), sound_fake_words=sf)
    if ev["claims"]:
        share = ev["verified_claims"] / ev["claims"]
        evq = 40 * share + 10 * ev["independent_groups"] + (20 if share == 1 else 0)
        put("evidence_quality", evq, mode="researched", **ev)
    elif not hi["enriched"]:
        put("evidence_quality", 20, mode="not_enriched", **ev)
    else:
        evq = 10 + 8 * hi["families"] + (6 * math.log10(hi["total"]) if hi["total"] > 0 else 0)
        put("evidence_quality", min(60, evq), mode="lead_hits", families=hi["families"], total_hits=hi["total"], **ev)

    total = sum(c["value"] * c["weight"] for c in crit.values()) / 100
    flags = []
    if _count(GRAPHIC, text):
        flags.append("gratuitously_graphic: graphic-content keyword in title or summary")
    if near_duplicate:
        flags.append("duplicate: near-duplicate of an earlier candidate")
    if hi["enriched"] and hi["reachable"] >= 3 and hi["total"] == 0 and not ev["independent_groups"]:
        flags.append("poorly_sourced: no hits in any reachable archive and no primary or secondary source")
    return {"label": "heuristic", "assumption": "Heuristic score from keywords, Wikipedia language-edition counts, source and media hits; "
            "not an audience measure.", "version": VERSION, "criteria": crit, "heuristic_total": round(total, 1), "reject_flags": flags}


HARD_FLAGS = ("gratuitously_graphic", "duplicate", "poorly_sourced")


def final_score(detail: dict) -> float:
    for k in ("owner_score", "model_score"):
        if detail.get(k) is not None:
            return float(detail[k])
    return detail["heuristic_total"]


def score_all(*, con=None, only_unscored: bool = False) -> dict:
    """Score every non-final candidate. Applies/clears automatic rejection (notes beginning 'auto:')."""
    own = con is None
    con = con or rdb.connect()
    try:
        rows = [dict(r) for r in con.execute("SELECT * FROM rsc_candidates ORDER BY created, id")]
        seen: list[dict] = []
        out = {"scored": 0, "rejected": 0, "restored": 0}
        for r in rows:
            dup = False
            for s in seen:
                if (r["year"] and s["year"] and abs(r["year"] - s["year"]) > 1) or dedupe.similar(r["title"], s["title"]) < dedupe.FUZZY:
                    continue
                dup = True
                break
            if not dup and (r["status"] != "rejected" or (r["notes"] or "").startswith("auto:")):
                seen.append(r)
            if only_unscored and r["score"] is not None:
                continue
            old = rdb.jload(r["score_detail"], {}) or {}
            d = compute(r, rdb.features(con, r["id"]), evidence_inputs(con, r["id"]), near_duplicate=dup)
            for k in ("model_score", "owner_score"):
                d[k] = old.get(k)
            d["score_status"] = "heuristic" if d["owner_score"] is None and d["model_score"] is None else "overridden"
            sc = final_score(d)
            status, notes = r["status"], r["notes"]
            bad = [f for f in d["reject_flags"] if f.split(":")[0] in HARD_FLAGS]
            if bad and status == "lead":
                status, notes = "rejected", "auto: " + "; ".join(bad)
                out["rejected"] += 1
            elif not bad and status == "rejected" and (notes or "").startswith("auto:"):
                status, notes = "lead", None
                out["restored"] += 1
            con.execute("UPDATE rsc_candidates SET score=?, score_detail=?, status=?, notes=?, updated=? WHERE id=?",
                        (sc, json.dumps(d), status, notes, common.now(), r["id"]))
            out["scored"] += 1
        return out
    finally:
        if own:
            con.close()


def set_override(cid: str, *, model_score: float | None = None, owner_score: float | None = None, con=None) -> float:
    own = con is None
    con = con or rdb.connect()
    try:
        r = con.execute("SELECT score_detail FROM rsc_candidates WHERE id=?", (cid,)).fetchone()
        if not r:
            raise KeyError(cid)
        d = rdb.jload(r["score_detail"], {}) or {}
        if "heuristic_total" not in d:
            raise ValueError("score the candidate first")
        if model_score is not None:
            d["model_score"] = model_score
        if owner_score is not None:
            d["owner_score"] = owner_score
        d["score_status"] = "overridden"
        sc = final_score(d)
        con.execute("UPDATE rsc_candidates SET score=?, score_detail=?, updated=? WHERE id=?", (sc, json.dumps(d), common.now(), cid))
        return sc
    finally:
        if own:
            con.close()
