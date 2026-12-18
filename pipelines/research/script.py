"""Script validation against the beat structure and the truth rules (SCHEMA.md "Script structure").

Beat: {t0, t1, purpose, text, claim_ids, visual, recreation}. Purposes in order: hook, setting, tension, extraordinary, outcome,
covering 0-3, 3-10, 10-35, 35-50 and 50-60 s of a 60 s script (scaled proportionally for longer scripts).
Words per second: WPS = 2.5 for Kokoro af_heart (Assumption: a typical narration pace, not measured on this voice).
Blocks: beats without claim ids, unverified/false claims, claims not phrased to match their type or status, quotes not found
in a cited source's stored excerpt, recreation visuals described as authentic footage, greetings.
"""
from __future__ import annotations

import json
import math
import re

from pipelines import common
from . import db as rdb, verify

WPS = 2.5
PURPOSES = ("hook", "setting", "tension", "extraordinary", "outcome")
WINDOWS = {"hook": (0, 3), "setting": (3, 10), "tension": (10, 35), "extraordinary": (35, 50), "outcome": (50, 60)}
EDGE_TOL = 2.0
WORD_SLACK = 1.15
GREETINGS = ("hello", "hi ", "hey ", "welcome", "what's up", "greetings", "good evening", "good morning", "in this video", "today we", "today i")
HEDGES = {
    "allegation": ("alleg", "accus", "claimed", "claims", "charged", "denied", "denies", "said to have", "suspected"),
    "eyewitness": ("witness", "wrote", "saw", "seeing", "said they", "said he", "said she", "recalled", "according to", "testif", "described", "reported", "account"),
    "theory": ("theory", "theori", "believe", "suggest", "speculat", "hypothes", "may have", "might have", "possibl", "could have", "perhaps", "some say"),
    "folklore": ("legend", "folklore", "story goes", "said to", "myth", "locals say", "tradition", "tale", "lore"),
    "unresolved": ("unknown", "never", "unclear", "no one knows", "nobody knows", "remains", "unresolved", "unanswered", "to this day", "still", "?", "no answer"),
    "disputed": ("dispute", "contest", "disagree", "debate", "while others", "but others", "historians differ", "not everyone"),
    "single_source": ("according to", "reported", "recorded", "one account", "a single", "only record", "claimed", "wrote", "said"),
}
FAKE_FOOTAGE = ("archival footage", "real footage", "actual footage", "original footage", "authentic footage", "actual photograph",
                "real photograph", "original photograph", "documentary footage", "newsreel of")
RECREATION_WORDS = ("recreation", "re-creation", "reenactment", "re-enactment", "ai-generated", "ai generated", "generated")
QUOTE = re.compile(r"[\u201c\"]([^\u201d\"]{3,})[\u201d\"]")


ALIASES = {"circumstances": "setting", "events": "tension", "development": "extraordinary", "twist": "extraordinary", "peak": "extraordinary",
           "aftermath": "outcome", "open question": "outcome", "ending": "outcome", "factual hook": "hook"}


def purpose_of(b: dict) -> str | None:
    p = re.sub(r"[-_]+", " ", str(b.get("purpose") or "").strip().lower())
    return ALIASES.get(p, p)


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", "", re.sub(r"\s+", " ", (s or "").lower().replace("\u2019", "'"))).strip()


def _has(text: str, markers) -> bool:
    t = text.lower()
    return any(m in t for m in markers)


def words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9\u00c0-\u024f]+(?:['\u2019-][A-Za-z0-9]+)*", text or ""))


def windows_for(total: float) -> dict[str, tuple[float, float]]:
    k = total / 60.0
    return {p: (a * k, b * k) for p, (a, b) in WINDOWS.items()}


def validate(beats: list[dict], claims: dict[int, dict], excerpts: dict[str, str] | None = None) -> dict:
    """Pure validation. `claims` maps claim id -> {text, claim_type, status, source_ids}; `excerpts` maps source id (str) -> stored text."""
    P: list[str] = []      # problems (block)
    W: list[str] = []      # warnings
    excerpts = excerpts or {}
    if not beats:
        return {"ok": False, "problems": ["script has no beats"], "warnings": [], "words": 0, "est_seconds": 0.0}
    total = float(beats[-1].get("t1", 0))
    if total < 30:
        P.append(f"script ends at {total:g} s: shorter than the 30 s minimum")
    prev_end = 0.0
    order = []
    n_words = 0
    for i, b in enumerate(beats, 1):
        tag = f"beat {i} ({b.get('purpose')})"
        purpose = purpose_of(b)
        try:
            t0, t1 = float(b["t0"]), float(b["t1"])
        except (KeyError, TypeError, ValueError):
            P.append(f"{tag}: t0 and t1 must be numbers")
            continue
        if abs(t0 - prev_end) > 0.01:
            P.append(f"{tag}: starts at {t0:g} s but the previous beat ended at {prev_end:g} s (gap or overlap)")
        if t1 <= t0:
            P.append(f"{tag}: t1 must be after t0")
        prev_end = t1
        if purpose not in PURPOSES:
            P.append(f"{tag}: purpose must be one of {PURPOSES}")
        order.append(purpose)
        text = b.get("text") or ""
        if not text.strip():
            P.append(f"{tag}: empty text")
        nw = words(text)
        n_words += nw
        cap = math.ceil(WPS * (t1 - t0) * WORD_SLACK)
        if nw > cap:
            P.append(f"{tag}: {nw} words need about {nw / WPS:.1f} s but the window is {t1 - t0:g} s (max {cap} words at {WPS} words/s)")
        low = text.strip().lower()
        if i == 1 and any(low.startswith(g) for g in GREETINGS):
            P.append(f"{tag}: opens with a greeting or filler; the hook must be a fact")
        # claims
        ids = b.get("claim_ids") or []
        if not ids:
            P.append(f"{tag}: cites no claim ids")
        cited = []
        for cid in ids:
            c = claims.get(int(cid)) if str(cid).isdigit() else None
            if not c:
                P.append(f"{tag}: claim {cid} does not exist for this candidate")
                continue
            cited.append((int(cid), c))
        for cid, c in cited:
            st, ct = c["status"], c["claim_type"]
            if st == "false":
                P.append(f"{tag}: claim {cid} is marked false")
            elif st == "unverified":
                P.append(f"{tag}: claim {cid} is unverified and cannot be used")
            elif st == "disputed" and not _has(text, HEDGES["disputed"]):
                P.append(f"{tag}: claim {cid} is disputed; the beat must say it is disputed and by whom")
            elif st == "single_source" and not _has(text, HEDGES["single_source"]):
                P.append(f"{tag}: claim {cid} has a single source; attribute it (for example 'according to ...')")
            if ct != "fact" and st in ("verified", "single_source") and not _has(text, HEDGES[ct]):
                P.append(f"{tag}: claim {cid} is {ct}; phrase it as {ct}, not as fact")
        if purpose == "hook":
            if not any(c["claim_type"] == "fact" and c["status"] == "verified" for _, c in cited):
                P.append(f"{tag}: the hook must rest on at least one verified fact")
        # quotes
        for q in QUOTE.findall(text):
            if len(q.split()) < 2:
                continue
            src_ids = {str(s) for _, c in cited for s in verify.source_ids(c)}
            hay = " ".join(_norm(excerpts.get(s, "")) for s in src_ids)
            if _norm(q) not in hay:
                P.append(f"{tag}: quote {q[:50]!r} does not appear in the stored excerpt of any cited source (invented quote)")
        # recreation
        rec = b.get("recreation")
        vis = (b.get("visual") or "")
        if not isinstance(rec, bool):
            P.append(f"{tag}: recreation must be true or false")
        elif rec:
            if not vis.strip():
                P.append(f"{tag}: recreation beat needs a visual description")
            if _has(vis, FAKE_FOOTAGE):
                P.append(f"{tag}: a generated recreation must not be described as authentic footage or photograph")
        elif _has(vis, RECREATION_WORDS):
            P.append(f"{tag}: visual describes a recreation but recreation is false")
    if total:
        order_clean = [p for p in order if p in PURPOSES]
        if sorted(set(order_clean), key=PURPOSES.index) != list(PURPOSES):
            P.append(f"all five purposes {PURPOSES} are required")
        elif order_clean != sorted(order_clean, key=PURPOSES.index):
            P.append("beats must follow the order hook, setting, tension, extraordinary, outcome")
        else:
            wins = windows_for(total)
            for p in PURPOSES:
                bs = [b for b in beats if purpose_of(b) == p and "t0" in b and "t1" in b]
                a, z = float(bs[0]["t0"]), float(bs[-1]["t1"])
                wa, wz = wins[p]
                if abs(a - wa) > EDGE_TOL or abs(z - wz) > EDGE_TOL:
                    P.append(f"{p} beats span {a:g}-{z:g} s; expected about {wa:g}-{wz:g} s (tolerance {EDGE_TOL:g} s)")
    est = n_words / WPS
    if total and est > total * WORD_SLACK:
        P.append(f"narration needs about {est:.0f} s but the script runs {total:g} s")
    if any(b.get("recreation") for b in beats):
        W.append("contains AI recreations: the render must show the label 'AI recreation' and the description must say so")
    return {"ok": not P, "problems": P, "warnings": W, "words": n_words, "est_seconds": round(est, 1), "total_s": total,
            "has_recreation": any(b.get("recreation") is True for b in beats)}


def _claims(con, cid) -> dict[int, dict]:
    return {r["id"]: dict(r) for r in con.execute("SELECT * FROM rsc_claims WHERE candidate_id=?", (cid,))}


def validate_stored(cid: str, version: int | None = None, *, con=None) -> dict:
    own = con is None
    con = con or rdb.connect()
    try:
        q = ("SELECT * FROM rsc_scripts WHERE candidate_id=? " + ("AND version=?" if version else "ORDER BY version DESC LIMIT 1"))
        r = con.execute(q, (cid, version) if version else (cid,)).fetchone()
        if not r:
            return {"ok": False, "problems": ["no script stored"], "warnings": []}
        ex = rdb.features(con, cid).get("excerpts") or {}
        res = validate(rdb.jload(r["beats"], []), _claims(con, cid), ex)
        res["version"] = r["version"]
        return res
    finally:
        if own:
            con.close()


def store(cid: str, beats: list[dict], *, con=None, version: int | None = None) -> dict:
    """Store a new script version (validation result returned; a failing script is stored but the gate blocks it)."""
    own = con is None
    con = con or rdb.connect()
    try:
        res = validate(beats, _claims(con, cid), rdb.features(con, cid).get("excerpts") or {})
        v = version or (con.execute("SELECT COALESCE(MAX(version),0) FROM rsc_scripts WHERE candidate_id=?", (cid,)).fetchone()[0]) + 1
        con.execute("INSERT INTO rsc_scripts(candidate_id,version,beats,words,est_seconds,created) VALUES(?,?,?,?,?,?)",
                    (cid, v, json.dumps(beats), res["words"], res["est_seconds"], common.now()))
        return {"version": v, **res}
    finally:
        if own:
            con.close()


def has_recreation(beats: list[dict]) -> bool:
    return any(b.get("recreation") is True for b in beats)
