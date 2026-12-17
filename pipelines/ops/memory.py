"""Persistent memory: facts FACTORY has learned, each with source, evidence path and confidence.

  python3 -m pipelines.ops.memory ingest                 # (re)seed from facts already documented in the repo
  python3 -m pipelines.ops.memory query [TEXT] [-c CATEGORY] [--source S] [--min-confidence high] [--json]
  python3 -m pipelines.ops.memory add -c failures --fact "..." --evidence PATH [--source measured] [--confidence high]
  python3 -m pipelines.ops.memory stats
  python3 -m pipelines.ops.memory export                 # runtime facts -> memory/runtime/<category>.jsonl (for Git)
  python3 -m pipelines.ops.memory check                  # every ingested evidence reference still resolves

Table ops_memory. Ingest is deterministic and only copies facts that the repo already documents, quoting
the line (CHANGELOG.md bullets, docs/research/*.md lines labelled Measured) or reading exact values from
run manifests (prototypes/studio/runs/**/*.json, JSON pointer evidence). It never infers or invents numbers.
Re-running ingest replaces all origin='ingest' rows (line numbers move when documents change); facts added
at runtime (origin='runtime') are kept. See memory/README.md.
"""
from __future__ import annotations

import argparse, hashlib, json, re, sys
from pathlib import Path

from pipelines import common
from pipelines.ops.db import init_db

CATEGORIES = {
    "concepts": "Story concepts and premises tried or planned",
    "published_videos": "Videos actually published (none until the owner approves publishing)",
    "characters": "Characters, identity locks and their checks",
    "continuity": "Canon, lore and series continuity",
    "visual_styles_good": "Visual results that passed QA",
    "visual_styles_bad": "Visual results that failed QA or looked wrong",
    "hooks_good": "Opening hooks that worked (measured retention only)",
    "hooks_bad": "Opening hooks that did not work (measured retention only)",
    "narration": "Voice, narration and timing",
    "retention_patterns": "Audience retention patterns from real analytics",
    "costs": "Real costs and measured resource costs",
    "render_times": "Measured render and generation times",
    "failures": "Things that failed, with numbers",
    "bugs": "Bugs found",
    "solutions": "Fixes and rules adopted",
    "experiments": "Experiments and their outcomes",
    "channel_performance": "Channel-level analytics from an authorised API",
}
SOURCES = ("measured", "verified", "reported", "assumption", "owner-decision", "record")
CONF_RANK = {"low": 0, "medium": 1, "high": 2}
RUNTIME_DIR = common.ROOT / "memory" / "runtime"

# Ordered keyword rules: first match wins. Synthetic results never count as audience data.
RULES = [
    ("experiments", r"synthetic|fixture|planted effect|smoke test"),
    ("bugs", r"\bbug\b|silent(ly)?\b.*(drop|bug)|bypassed|timed out"),
    ("failures", r"falsely reject|false pass|\bfail(ed|s|ure)?\b|rejected|mismatch|did not|could not|bled into"),
    ("costs", r"\$\d"),
    ("render_times", r"per video second|rendered in|\brender(s|ed)?\b.*\d+(\.\d+)? ?s\b|per step|per image|s each|minutes per|\bspeed\b"),
    ("costs", r"\bcost\b|credit"),
    ("narration", r"kokoro|\bvoice\b|narrat|whisper|speech|af_heart"),
    ("continuity", r"\bcanon\b|\blore\b|continuity|\bseries\b"),
    ("characters", r"\blotus\b|narrator|character|identity|ccip|model sheet|expression"),
    ("visual_styles_bad", r"aesthetic \"?(normal|bad|worst)|showed one .* not two|contaminat"),
    ("visual_styles_good", r"aesthetic|\bstyle\b|palette|\bplates?\b|camera|lighting"),
    ("hooks_good", r"\bhook\b"),
    ("solutions", r"\bfix(ed|es)?\b|new rule|\bnow\b|added|locked"),
    ("experiments", r"\btest(s|ed)?\b|experiment|prototype|benchmark|demo"),
]
NEGATED_MEASURE = re.compile(r"\b(not|no|never|un|yet to be|to be)\b[^.|]{0,60}\bmeasured|unmeasured|not yet measured", re.I)


def categorize(text: str) -> str | None:
    t = text.lower()
    for cat, rx in RULES:
        if re.search(rx, t):
            return cat
    return None


def _key(category: str, evidence: str, fact: str) -> str:
    return hashlib.sha1(f"{category}|{evidence}|{fact}".encode()).hexdigest()


def _clean(line: str, limit: int = 600) -> str:
    s = line.strip()
    if s[:2] in ("- ", "* "):
        s = s[2:].strip()
    return s if len(s) <= limit else s[:limit]


# ---------------------------------------------------------------- ingest sources
def from_changelog(root: Path) -> list[dict]:
    p = root / "CHANGELOG.md"
    if not p.exists():
        return []
    out, header = [], ""
    for i, line in enumerate(p.read_text().splitlines(), 1):
        if line.startswith("## "):
            header = line[3:].strip()
            continue
        if not header or not line.startswith("- ") or line.startswith("- Files:"):
            continue
        fact = _clean(line)
        cat = categorize(fact)
        if not cat:
            continue
        measured = bool(re.search(r"\bmeasured\b", fact, re.I)) and not NEGATED_MEASURE.search(fact)
        out.append(dict(category=cat, subject=header, fact=fact, source="measured" if measured else "record",
                        evidence=f"CHANGELOG.md#L{i}", confidence="high" if measured else "medium"))
    return out


def from_research(root: Path) -> list[dict]:
    out = []
    for p in sorted((root / "docs" / "research").glob("*.md")):
        rel = p.relative_to(root).as_posix()
        heading, in_code = "", False
        for i, line in enumerate(p.read_text().splitlines(), 1):
            if line.startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                continue
            if line.startswith("#"):
                heading = line.lstrip("#").strip()
                continue
            s = line.strip()
            if len(s) < 40 or s.startswith("| ---") or s.lower().startswith("labels:") or "**Measured** |" in s:
                continue
            if s.startswith("|") and re.match(r"^\|\s*(Stage|Style|Model|Resource|Test|Item)\s*\|", s):
                continue  # table header rows
            labelled = re.search(r"\bmeasured\b", s, re.I) and not NEGATED_MEASURE.search(s)
            under_measured_heading = "measured" in heading.lower() and (s.startswith("|") or s.startswith("-"))
            if not (labelled or under_measured_heading):
                continue
            fact = _clean(s)
            cat = categorize(fact)
            if not cat:
                continue
            mixed = bool(re.search(r"assumption|estimate", fact, re.I))
            out.append(dict(category=cat, subject=f"{p.stem} / {heading}"[:200], fact=fact, source="measured",
                            evidence=f"{rel}#L{i}", confidence="medium" if mixed else "high"))
    return out


def _model_name(d: dict) -> str:
    m = d.get("model") if isinstance(d, dict) else None
    return m.get("name", "") if isinstance(m, dict) else ""


def from_manifests(root: Path) -> list[dict]:
    out = []
    for p in sorted((root / "prototypes" / "studio" / "runs").rglob("*.json")):
        rel = p.relative_to(root).as_posix()
        try:
            d = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and isinstance(d.get("shots"), list):
            model = _model_name(d)
            for si, shot in enumerate(d["shots"]):
                b = shot.get("best") or {}
                if not b:
                    continue
                fails = b.get("fails") or []
                rounds = len(shot.get("rounds") or [])
                fact = (f"shot {shot.get('id')}: best of {rounds} round(s) total={b.get('total')} aesthetic={b.get('aesthetic')} "
                        f"({b.get('aesthetic_label')}) adherence={b.get('adherence')} fails={fails} seed={b.get('seed')}"
                        + (f" model={model}" if model else ""))
                good = not fails and b.get("aesthetic_label") in ("good", "great", "best", "masterpiece")
                out.append(dict(category="visual_styles_good" if good else "visual_styles_bad", subject=str(shot.get("id")),
                                fact=fact, source="measured", evidence=f"{rel}#/shots/{si}/best", confidence="high"))
                for ri, r in enumerate(shot.get("rounds") or []):
                    if r.get("fails"):
                        out.append(dict(category="failures", subject=str(shot.get("id")),
                                        fact=f"shot {shot.get('id')} round {r.get('round', ri)} (seed {r.get('seed')}) failed QA: {r.get('fails')}",
                                        source="measured", evidence=f"{rel}#/shots/{si}/rounds/{ri}", confidence="high"))
        elif isinstance(d, list):
            for ii, it in enumerate(d):
                if not isinstance(it, dict) or "sec" not in it:
                    continue
                label = it.get("expression") or it.get("id") or f"item {ii}"
                out.append(dict(category="render_times", subject=str(label),
                                fact=f"{label} ({it.get('file')}): generated in {it.get('sec')} s, pass={it.get('pass')}",
                                source="measured", evidence=f"{rel}#/{ii}", confidence="high"))
                if it.get("pass") is False:
                    out.append(dict(category="failures", subject=str(label),
                                    fact=f"{label} ({it.get('file')}) failed identity gates: {it.get('failed')}",
                                    source="measured", evidence=f"{rel}#/{ii}", confidence="high"))
    return out


def collect(root: Path | None = None) -> list[dict]:
    root = root or common.ROOT
    return from_changelog(root) + from_research(root) + from_manifests(root)


def ingest(root: Path | None = None) -> dict:
    recs = collect(root)
    con = init_db()
    con.execute("BEGIN IMMEDIATE")
    try:
        con.execute("DELETE FROM ops_memory WHERE origin='ingest'")
        t = common.now()
        for r in recs:
            con.execute("INSERT OR IGNORE INTO ops_memory(key,category,subject,fact,source,evidence,confidence,origin,ts) "
                        "VALUES(?,?,?,?,?,?,?,?,?)",
                        (_key(r["category"], r["evidence"], r["fact"]), r["category"], r.get("subject"), r["fact"],
                         r["source"], r["evidence"], r["confidence"], "ingest", t))
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    by = {row[0]: row[1] for row in con.execute("SELECT category, COUNT(*) FROM ops_memory GROUP BY category")}
    con.close()
    common.log("memory", "ingest", records=len(recs), by_category=by)
    return {"ingested": len(recs), "by_category": by}


# ---------------------------------------------------------------- evidence resolution
def resolve_evidence(evidence: str, root: Path | None = None):
    """Return the referenced text/value, or raise LookupError. Accepts path#Lnn, path#/json/pointer, plain path."""
    root = root or common.ROOT
    path, _, frag = evidence.partition("#")
    p = Path(path)
    p = p if p.is_absolute() else root / p
    if not p.exists():
        raise LookupError(f"{path} does not exist")
    if not frag:
        return str(p)
    if frag.startswith("L"):
        lines = p.read_text().splitlines()
        n = int(frag[1:])
        if not 1 <= n <= len(lines):
            raise LookupError(f"{path} has no line {n}")
        return lines[n - 1]
    if frag.startswith("/"):
        node = json.loads(p.read_text())
        for part in frag.strip("/").split("/"):
            node = node[int(part)] if isinstance(node, list) else node[part]
        return node
    raise LookupError(f"unknown fragment {frag}")


def check(root: Path | None = None) -> list[str]:
    """Problems with ingested references (empty list = every reference resolves and still says the same)."""
    con = init_db()
    rows = con.execute("SELECT * FROM ops_memory WHERE origin='ingest'").fetchall()
    con.close()
    problems = []
    for r in rows:
        try:
            val = resolve_evidence(r["evidence"], root)
        except (LookupError, KeyError, IndexError, ValueError) as e:
            problems.append(f"{r['evidence']}: {e}")
            continue
        if "#L" in r["evidence"] and r["fact"][:80] not in val:
            problems.append(f"{r['evidence']}: line no longer contains the fact")
    return problems


# ---------------------------------------------------------------- runtime API
def add(category: str, fact: str, *, evidence: str, source: str = "measured", confidence: str = "medium",
        subject: str = "") -> int:
    """Record a fact learned at runtime. Evidence must exist (repo path or an absolute path, e.g. a log in HOME)."""
    if category not in CATEGORIES:
        raise ValueError(f"unknown category {category}; one of {sorted(CATEGORIES)}")
    if source not in SOURCES:
        raise ValueError(f"source must be one of {SOURCES}")
    if confidence not in CONF_RANK:
        raise ValueError("confidence must be high, medium or low")
    if not fact.strip() or not evidence.strip():
        raise ValueError("fact and evidence are required")
    path = evidence.partition("#")[0]
    if not (Path(path).exists() if Path(path).is_absolute() else (common.ROOT / path).exists()):
        raise ValueError(f"evidence path {path} does not exist")
    if category in ("published_videos", "retention_patterns", "channel_performance", "hooks_good", "hooks_bad") \
            and source not in ("measured", "verified"):
        raise ValueError(f"{category} takes only measured or verified facts (analytics from an authorised API)")
    con = init_db()
    cur = con.execute("INSERT OR IGNORE INTO ops_memory(key,category,subject,fact,source,evidence,confidence,origin,ts) "
                      "VALUES(?,?,?,?,?,?,?,?,?)",
                      (_key(category, evidence, fact), category, subject, fact.strip(), source, evidence.strip(),
                       confidence, "runtime", common.now()))
    con.close()
    common.log("memory", "add", category=category, evidence=evidence)
    return cur.lastrowid


def query(text: str = "", category: str | None = None, source: str | None = None, min_confidence: str = "low",
          limit: int = 50) -> list[dict]:
    q, args = "SELECT * FROM ops_memory WHERE 1=1", []
    if category:
        q += " AND category=?"
        args.append(category)
    if source:
        q += " AND source=?"
        args.append(source)
    for w in text.split():
        q += " AND (fact LIKE ? OR subject LIKE ? OR evidence LIKE ?)"
        args += [f"%{w}%"] * 3
    ok = [c for c, r in CONF_RANK.items() if r >= CONF_RANK[min_confidence]]
    q += f" AND confidence IN ({','.join('?' * len(ok))}) ORDER BY origin='runtime' DESC, ts DESC, id LIMIT ?"
    con = init_db()
    rows = [dict(r) for r in con.execute(q, (*args, *ok, limit))]
    con.close()
    return rows


def stats() -> dict:
    con = init_db()
    by = {r[0]: {"total": r[1]} for r in con.execute("SELECT category, COUNT(*) FROM ops_memory GROUP BY category")}
    con.close()
    return {c: by.get(c, {"total": 0})["total"] for c in CATEGORIES}


def export(dest: Path | None = None) -> dict:
    """Write runtime facts (the ones not reproducible from the repo) to memory/runtime/<category>.jsonl."""
    dest = dest or RUNTIME_DIR
    con = init_db()
    rows = [dict(r) for r in con.execute("SELECT category,subject,fact,source,evidence,confidence,ts FROM ops_memory "
                                         "WHERE origin='runtime' ORDER BY category, ts, id")]
    con.close()
    dest.mkdir(parents=True, exist_ok=True)
    by: dict[str, list] = {}
    for r in rows:
        by.setdefault(r["category"], []).append(r)
    for cat, rs in by.items():
        (dest / f"{cat}.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rs))
    return {"exported": len(rows), "files": sorted(by)}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pipelines.ops.memory")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("ingest")
    q = sub.add_parser("query")
    q.add_argument("text", nargs="*")
    q.add_argument("-c", "--category", choices=sorted(CATEGORIES))
    q.add_argument("--source", choices=SOURCES)
    q.add_argument("--min-confidence", choices=list(CONF_RANK), default="low")
    q.add_argument("-n", "--limit", type=int, default=30)
    q.add_argument("--json", action="store_true")
    a_ = sub.add_parser("add")
    a_.add_argument("-c", "--category", required=True, choices=sorted(CATEGORIES))
    a_.add_argument("--fact", required=True)
    a_.add_argument("--evidence", required=True)
    a_.add_argument("--source", default="measured", choices=SOURCES)
    a_.add_argument("--confidence", default="medium", choices=list(CONF_RANK))
    a_.add_argument("--subject", default="")
    sub.add_parser("stats")
    sub.add_parser("export")
    sub.add_parser("check")
    sub.add_parser("categories")
    a = ap.parse_args(argv)
    if a.cmd == "ingest":
        print(json.dumps(ingest(), indent=1))
    elif a.cmd == "query":
        rows = query(" ".join(a.text), a.category, a.source, a.min_confidence, a.limit)
        if a.json:
            print(json.dumps(rows, indent=1))
        else:
            for r in rows:
                print(f"[{r['category']}] {r['fact']}\n    evidence: {r['evidence']}  ({r['source']}, {r['confidence']} confidence)")
            if not rows:
                print("no matching facts")
    elif a.cmd == "add":
        print(add(a.category, a.fact, evidence=a.evidence, source=a.source, confidence=a.confidence, subject=a.subject))
    elif a.cmd == "stats":
        for c, n in stats().items():
            print(f"{c:<20} {n}")
    elif a.cmd == "export":
        print(json.dumps(export(), indent=1))
    elif a.cmd == "check":
        probs = check()
        print("\n".join(probs) or "all ingested references resolve")
        sys.exit(1 if probs else 0)
    else:
        for c, d in CATEGORIES.items():
            print(f"{c:<20} {d}")


if __name__ == "__main__":
    main()
