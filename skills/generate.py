"""Generate skills/<department>/skills.json, skills/routing.json, skills/task_kinds.json, agents/agents.json and
docs/inventory/{inventory,roadmap}.md from skills/catalogue.py. Run: python3 -m skills.registry generate"""
from __future__ import annotations
import json
from pathlib import Path

from skills import catalogue as C, registry as R
from agents import definitions as AD

ROOT = R.ROOT
PHASE_BLOCKERS = {
    1: ["T-011 Oracle Cloud signup and region (deploy kit exists only as files, nothing is deployed)", "T-018 approve the start of Phase 0", "T-052 and T-055 landing (engine, ops, dashboard)"],
    2: ["T-012 Anthropic Console account and monthly cap (no automated writer, ideator or researcher without a hosted model; budget is $0)", "T-010 niche and language", "T-032 horror intensity and audience", "T-063 universe, story schema v2 and continuity inspector"],
    3: ["T-039 GPU compute (Modal account) for the Lotus LoRA (T-041) and image-to-video (T-042)", "T-060 / T-061 outcome of the layered rig versus the neural puppet", "T-048 floor-aware staging", "T-049 identity gate recalibration"],
    4: ["T-059 speech and performance layer", "T-037 CC0 recorded sound pack (music selection has no licensed source yet)", "T-033 alternative TTS check", "T-016 labelling of synthetic voice"],
    5: ["T-053 inspection modules (frame, loudness, A/V sync)", "T-044 vision-language judge (CPU feasibility only)", "T-049 gate recalibration"],
    6: ["T-014 approval policy for public posts and T-065 standing publishing policy", "T-015 brand YouTube channel and TikTok account", "T-013 TikTok route", "T-016 synthetic-voice labelling", "T-054 landing (dry run only)"],
    7: ["T-046 read-only YouTube Analytics access (needs the channel)", "Real audience data; today only synthetic fixtures exist", "T-057 experiment registry"],
    8: ["T-015 one account per channel", "T-012 / budget for more compute", "T-017 TikTok Creator Rewards eligibility", "Phases 6 and 7 working on the first channel"],
}
PHASE_DEPENDS = {1: [], 2: [1], 3: [1, 2], 4: [1, 3], 5: [3, 4], 6: [5], 7: [6], 8: [6, 7]}


def build() -> tuple[list[dict], dict[int, dict]]:
    depts, table = C.parse_table()
    agent_rules = C.rules(C.AGENT_RULES)
    tier_rules = C.rules(C.TIER_RULES)
    phase_rules = C.rules(C.PHASE_RULES)
    pool_rules = C.rules(C.POOL_RULES)
    perm_rules = C.rules(C.PERM_RULES)
    deps = C.deps_map()

    def last(rs, n, default):
        v = default
        for ids, vals in rs:
            if n in ids:
                v = vals[0]
        return v

    def collect(rs, n):
        out = []
        for ids, vals in rs:
            if n in ids:
                out += vals
        return out
    skills = []
    for t in table:
        n, d = t["n"], C.DEPARTMENTS[t["dept"]]
        folder = depts[t["dept"]]["folder"]
        f = C.IMPL.get(n, {})
        agents = list(dict.fromkeys(d["agents"] + collect(agent_rules, n)))
        tier = last(tier_rules, n, d["tier"])
        pool = last(pool_rules, n, d["pool"])
        perms = list(dict.fromkeys(d["perms"] + collect(perm_rules, n) + ([C.TIER_PERM[tier]] if tier in C.TIER_PERM else [])))
        res = {"pool": pool, **C.RES_OVERRIDES.get(n, d["res"]), "model_tier": tier}
        quality = C.GENERIC_QUALITY + C.DEPT_QUALITY.get(t["dept"], [])
        skills.append({
            "id": f"S{n:03d}", "slug": C.slugify(t["name"]), "name": t["name"], "description": t["description"],
            "version": "0.1.0", "department": folder, "agents": agents,
            "inputs": d["inputs"], "outputs": d["outputs"], "tools": d["tools"],
            "dependencies": [f"S{x:03d}" for x in deps.get(n, [])],
            "procedure": [x.format(name=t["name"]) for x in C.GENERIC_PROCEDURE],
            "permissions": perms, "resources": res, "quality_standards": quality,
            "validation_tests": f.get("tests", []), "validation_notes": C.GENERIC_TESTS,
            "error_handling": C.GENERIC_ERRORS, "recovery": C.GENERIC_RECOVERY,
            "implementation": f.get("impl"), "evidence": f.get("ev", []), "proof": f.get("proof", []),
            "phase": int(last(phase_rules, n, d["phase"])), "scope": f.get("scope", "partial"),
            "planned_by": f.get("plan"), "landed_globs": f.get("landed", []), "notes": f.get("note", ""),
            "status": "missing",
        })
    return skills, depts


def agent_records(skills: list[dict]) -> list[dict]:
    recs = AD.base()
    inv: dict[str, list[str]] = {}
    for s in skills:
        for a in s["agents"]:
            inv.setdefault(a, []).append(s["id"])
    out = []
    for r in recs:
        r = dict(r)
        r["skills"] = sorted(inv.get(r["id"], []))
        r["worker_pools"] = [p for p in r["worker_pools"] if p in R.POOLS]
        r["backed_by_code"] = False
        r["kind"] = "role definition used by the engine (not a simulated process)"
        out.append(r)
    return out


def run(run_tests: bool = True) -> dict:
    skills, depts = build()
    errs_agents = {a for s in skills for a in s["agents"]} - {a["id"] for a in AD.base()}
    if errs_agents:
        raise SystemExit(f"unknown agents in catalogue rules: {sorted(errs_agents)}")
    # status snapshot (computed now; the registry recomputes live)
    st = R.compute_all(skills, root=ROOT, run_tests=run_tests)
    for s in skills:
        s["status"] = st[s["id"]]["status"]
    by_folder: dict[str, list[dict]] = {}
    for s in skills:
        by_folder.setdefault(s["department"], []).append(s)
    for n, d in depts.items():
        folder = d["folder"]
        (ROOT / "skills" / folder).mkdir(parents=True, exist_ok=True)
        doc = {"department": folder, "number": n, "title": d["title"], "count": len(by_folder[folder]),
               "note": "GENERATED by python3 -m skills.registry generate from skills/catalogue.py. `status` is a snapshot; the registry recomputes it from files on disk.",
               "skills": by_folder[folder]}
        (ROOT / "skills" / folder / "skills.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    # routing
    tiers_doc = {
        "deterministic": "Plain code, no model. Always preferred.",
        "local-cpu-model": "Local model on this CPU box (Kokoro, whisper.cpp, SDXL via the studio venv, WD14, CCIP). Free; heavy ones hold the heavy lock.",
        "small-hosted-model": "Haiku-class hosted model. Needs an approved Anthropic Console account and monthly budget (T-012); budget is $0 today, so unavailable.",
        "large-hosted-model": "Sonnet/Opus-class hosted model for writing and judgement. Same approval (T-012); unavailable at $0.",
        "vision": "Image judgement. Local Qwen3-VL-2B on CPU is a feasibility run (T-044); hosted vision needs T-012. Not available for production.",
    }
    routes = {}
    for s in skills:
        t = s["resources"]["model_tier"]
        routes[s["id"]] = {"tier": t, "pool": s["resources"]["pool"],
                           "fallback": {"large-hosted-model": "small-hosted-model", "small-hosted-model": "deterministic",
                                        "vision": "deterministic", "local-cpu-model": "deterministic", "deterministic": None}[t],
                           "needs_account": t in ("small-hosted-model", "large-hosted-model"),
                           "blocked_by": "T-012" if t in ("small-hosted-model", "large-hosted-model", "vision") else None}
    counts = {t: sum(1 for r in routes.values() if r["tier"] == t) for t in R.TIERS}
    (ROOT / "skills" / "routing.json").write_text(json.dumps({
        "policy": "Prefer deterministic code; use a model only where code cannot do the job; use the cheapest tier that meets the quality standard.",
        "hosted_tiers_need": "an approved Anthropic Console account and monthly budget (T-012); the budget is $0 today, so hosted tiers are unavailable and those skills cannot run unattended yet",
        "tiers": tiers_doc, "counts": counts, "skills": routes}, indent=1) + "\n")
    (ROOT / "skills" / "task_kinds.json").write_text(json.dumps({k: [f"S{i:03d}" for i in v] for k, v in C.TASK_KINDS.items()}, indent=1) + "\n")
    # agents
    recs = agent_records(skills)
    R.clear_cache()
    st_by = {s["id"]: s["status"] for s in skills}
    for a in recs:
        a["backed_by_code"] = any(st_by[i] not in ("missing", "planned") for i in a["skills"])
        a["skills_with_code"] = sum(1 for i in a["skills"] if st_by[i] not in ("missing", "planned"))
    (ROOT / "agents" / "agents.json").write_text(json.dumps({
        "note": "GENERATED by python3 -m skills.registry generate. Roles used by the engine to pick skills, worker pools and model tiers; not simulated processes. backed_by_code is a snapshot: true when at least one assigned skill has code (status partial or better).",
        "creative_direction": C.CREATIVE_NOTE,
        "pools": R.POOLS, "counts": {g: sum(1 for a in recs if a["group"] == g) for g in ("mandatory", "growth", "business", "universe")},
        "agents": recs}, indent=1, ensure_ascii=False) + "\n")
    inv_dir = ROOT / "docs" / "inventory"
    inv_dir.mkdir(parents=True, exist_ok=True)
    (inv_dir / "inventory.md").write_text(inventory_md(skills, depts, st, recs, counts))
    (inv_dir / "roadmap.md").write_text(roadmap_md(skills, st))
    return {"statuses": st}


def _stat(st, s):
    x = st[s["id"]]
    return f"planned ({x['planned_by']})" if x["status"] == "planned" else x["status"]


def inventory_md(skills, depts, st, recs, counts) -> str:
    L = ["# Skill inventory (generated)", "",
         "Generated by `python3 -m skills.registry generate` from [skills/catalogue.py](../../skills/catalogue.py). Do not edit by hand. Status is computed from files on disk "
         "(see the definitions in [skills/registry.py](../../skills/registry.py)); `python3 -m skills.registry status` shows the live numbers. Capability evidence: [2026-12-17-audit.md](2026-12-17-audit.md).", "",
         "Creative direction (owner, 2026-12-17): " + C.CREATIVE_NOTE, "",
         "Status meanings: **missing** nothing exists or is planned; **planned (T-0xx)** a task will deliver it, nothing yet; **partial** code or data exists for part of the skill; "
         "**implemented** code covers it, no passing named tests; **tested** named tests exist and pass; **operational** tested plus a finished artefact proving real use.", ""]
    cols = R.STATUSES
    L += ["## Status by department", "", "| Department | " + " | ".join(cols) + " | total |", "|---|" + "---:|" * (len(cols) + 1)]
    tot = {c: 0 for c in cols}
    for n, d in sorted(depts.items()):
        row = {c: sum(1 for s in skills if s["department"] == d["folder"] and st[s["id"]]["status"] == c) for c in cols}
        for c in cols:
            tot[c] += row[c]
        L.append(f"| {n}. {d['title']} (`{d['folder']}`) | " + " | ".join(str(row[c]) for c in cols) + f" | {sum(row.values())} |")
    L.append("| **Total** | " + " | ".join(f"**{tot[c]}**" for c in cols) + f" | **{sum(tot.values())}** |")
    L += ["", "## Model tiers", "", "| Tier | Skills |", "|---|---:|"] + [f"| {t} | {counts[t]} |" for t in R.TIERS]
    L += ["", "Hosted tiers (small and large) need an approved Anthropic Console account and budget (T-012); the budget is $0, so they are unavailable today.", ""]
    L += ["## Agents", "", f"{len(recs)} role definitions (25 mandatory, 17 growth after merging COMMUNITY MANAGER, 7 business, 10 universe). `code` = at least one assigned skill has code.", "",
          "| Agent | Group | Skills | With code | Pools | Tier |", "|---|---|---:|---:|---|---|"]
    for a in recs:
        L.append(f"| {a['name']} | {a['group']} | {len(a['skills'])} | {a['skills_with_code']} | {', '.join(a['worker_pools'])} | {a['model_tier']} |")
    L += ["", "## All skills", ""]
    for n, d in sorted(depts.items()):
        L += [f"### {n}. {d['title']}", "", "| ID | Skill | Phase | Tier | Status | Evidence or plan |", "|---|---|---:|---|---|---|"]
        for s in skills:
            if s["department"] != d["folder"]:
                continue
            note = s["notes"] or (s["implementation"] or "")
            L.append(f"| {s['id']} | {s['name']} | {s['phase']} | {s['resources']['model_tier']} | {_stat(st, s)} | {note.replace('|', '/')} |")
        L.append("")
    return "\n".join(L) + "\n"


def roadmap_md(skills, st) -> str:
    L = ["# Roadmap by phase (generated)", "",
         "Phases are the owner's brief of 2026-12-17. Each skill belongs to exactly one phase (the phase in which it must work first). Generated from the catalogue; counts are computed from files on disk.", ""]
    for p, title in C.PHASES.items():
        ss = [s for s in skills if s["phase"] == p]
        cnt = {c: sum(1 for s in ss if st[s["id"]]["status"] == c) for c in R.STATUSES}
        depts = {}
        for s in ss:
            depts[s["department"]] = depts.get(s["department"], 0) + 1
        L += [f"## Phase {p}: {title}", "",
              f"- Skills: **{len(ss)}** ({', '.join(f'{v} {k}' for k, v in cnt.items() if v)})",
              "- By department: " + ", ".join(f"{k} {v}" for k, v in sorted(depts.items(), key=lambda x: -x[1])),
              "- Depends on phases: " + (", ".join(map(str, PHASE_DEPENDS[p])) or "none"),
              "- Owner blockers and open tasks:"]
        L += [f"  - {b}" for b in PHASE_BLOCKERS[p]]
        want = [s for s in ss if st[s["id"]]["status"] in ("missing", "planned")]
        L += ["- Skills with no code yet: " + (", ".join(f"{s['id']} {s['name']}" for s in want[:40]) + (f" and {len(want) - 40} more" if len(want) > 40 else "") if want else "none"), ""]
    return "\n".join(L) + "\n"
