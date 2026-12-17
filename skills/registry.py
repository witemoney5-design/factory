"""FACTORY skill registry (T-051): metadata search, computed status, lazy loading, model routing. Stdlib only.

    python3 -m skills.registry status [--no-run-tests] [--json] [--department D]
    python3 -m skills.registry find [QUERY] [--department D] [--agent A] [--phase N] [--status S]
    python3 -m skills.registry show ID [--no-run-tests]
    python3 -m skills.registry validate
    python3 -m skills.registry generate [--no-run-tests]     # rewrite JSON, routing, agents, docs from skills/catalogue.py

Reading metadata (find/show/for_task) only parses JSON: no skill implementation is imported until load().
Status is COMPUTED from the files on disk, never stored by hand:
  missing      no implementation, nothing planned
  planned      no implementation yet, a task is named (planned (T-0xx)); flips automatically when its files land
  partial      code or data exists but covers only part of the skill (one genre, one character, one platform ...)
  implemented  code exists and covers the skill; no passing named tests
  tested       implemented AND every named test file exists and passes
  operational  tested AND evidence and proof of real use (for example a finished demo render) exist
"""
from __future__ import annotations
import argparse, ast, glob, importlib, json, os, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / "skills"
AGENTS_FILE = ROOT / "agents" / "agents.json"
ROUTING_FILE = SKILLS_DIR / "routing.json"
TEST_CACHE = SKILLS_DIR / ".test-results.json"

DEPARTMENT_FOLDERS = ["channel-strategy", "research", "ideation", "scriptwriting", "genres", "directing", "art-generation",
                      "animation", "audio", "editing", "packaging", "publishing", "analytics", "engineering", "operations"]
STATUSES = ["missing", "planned", "partial", "implemented", "tested", "operational"]
TIERS = ["deterministic", "local-cpu-model", "small-hosted-model", "large-hosted-model", "vision"]
POOLS = ["research", "script", "storyboard", "image", "video", "animation", "voice", "audio", "edit", "render", "qa",
         "publish", "analytics", "ops"]
REQUIRED = ["id", "slug", "name", "description", "version", "department", "agents", "inputs", "outputs", "tools",
            "dependencies", "procedure", "permissions", "resources", "quality_standards", "validation_tests",
            "error_handling", "recovery", "implementation", "evidence", "phase", "status"]
NESTED_ENV = "FACTORY_REGISTRY_NESTED"
TEST_TIMEOUT_S = 90


class SkillLoadError(RuntimeError):
    pass


# ---------------------------------------------------------------- metadata (JSON only; imports nothing)
_CACHE: dict[Path, list[dict]] = {}


def load_all(skills_dir: Path | None = None) -> list[dict]:
    d = Path(skills_dir or SKILLS_DIR)
    if d not in _CACHE:
        out: list[dict] = []
        for folder in DEPARTMENT_FOLDERS:
            f = d / folder / "skills.json"
            if f.exists():
                out.extend(json.loads(f.read_text())["skills"])
        _CACHE[d] = sorted(out, key=lambda s: s["id"])
    return _CACHE[d]


def clear_cache() -> None:
    _CACHE.clear()


def norm_id(x) -> str:
    s = str(x).strip().upper()
    if s.startswith("S"):
        s = s[1:]
    return f"S{int(s):03d}" if s.isdigit() else str(x)


def get(skill_id, skills_dir=None) -> dict:
    sid = norm_id(skill_id)
    for s in load_all(skills_dir):
        if s["id"] == sid or s["slug"] == str(skill_id):
            return s
    raise KeyError(f"unknown skill {skill_id!r}")


def find(query: str | None = None, department: str | None = None, agent: str | None = None, phase: int | None = None,
         status: str | None = None, skills_dir=None, root: Path = ROOT, run_tests: bool = False) -> list[dict]:
    """Search metadata. No implementation module is imported. `status` filters on computed status (tests not run)."""
    toks = [t for t in (query or "").lower().split() if t]
    res = []
    for s in load_all(skills_dir):
        if department and department not in (s["department"], s["department"].split("-")[0]):
            continue
        if agent and agent not in s["agents"]:
            continue
        if phase is not None and int(phase) != s["phase"]:
            continue
        hay = " ".join([s["id"], s["slug"], s["name"], s["description"], " ".join(s["agents"])]).lower()
        if toks and not all(t in hay for t in toks):
            continue
        res.append(s)
    if status:
        st = compute_all(res, root=root, run_tests=run_tests)
        res = [s for s in res if st[s["id"]]["status"] == status]
    return res


def for_task(kind: str, with_deps: bool = False, skills_dir=None) -> list[str]:
    """Minimal skill set for a task kind (e.g. 'render.scene'). Dependencies describe pipeline order, not runtime
    requirements, so they are added only on request."""
    kinds = json.loads((SKILLS_DIR / "task_kinds.json").read_text()) if (SKILLS_DIR / "task_kinds.json").exists() else {}
    if skills_dir is not None and (Path(skills_dir) / "task_kinds.json").exists():
        kinds = json.loads((Path(skills_dir) / "task_kinds.json").read_text())
    ids = kinds.get(kind)
    if ids is None:
        pref = [k for k in kinds if k.split(".")[0] == kind.split(".")[0]]
        if kind in kinds or not pref:
            hits = find(kind.replace(".", " "), skills_dir=skills_dir)[:5]
            return [h["id"] for h in hits]
        ids = sorted({i for k in pref for i in kinds[k]})
    if with_deps:
        seen: list[str] = []
        by = {s["id"]: s for s in load_all(skills_dir)}

        def visit(i):
            if i in seen:
                return
            for d in by[i]["dependencies"]:
                visit(d)
            seen.append(i)
        for i in ids:
            visit(i)
        return seen
    return list(ids)


# ---------------------------------------------------------------- lazy loading
_LOADED: dict[str, object] = {}


def load(skill_id, root: Path = ROOT, skills_dir=None):
    """Import the implementation on demand. Returns the callable/module for 'py:' targets, a Path for 'file:' targets,
    a list of Paths for 'glob:' targets and a descriptor for 'handler:' targets."""
    s = get(skill_id, skills_dir)
    key = s["id"]
    if key in _LOADED:
        return _LOADED[key]
    target = s.get("implementation")
    if not target:
        raise SkillLoadError(f"{key} has no implementation (status: {compute(s, root=root, run_tests=False)['status']})")
    kind, _, rest = target.partition(":")
    if kind == "py":
        mod, _, sym = rest.partition(":")
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        try:
            m = importlib.import_module(mod)
            obj = getattr(m, sym) if sym else m
        except Exception as e:          # heavy prototypes may need packages that are not installed
            raise SkillLoadError(f"{key}: cannot import {target}: {type(e).__name__}: {e}") from e
    elif kind == "file":
        obj = Path(root) / rest
        if not obj.exists():
            raise SkillLoadError(f"{key}: {rest} not found")
    elif kind == "glob":
        obj = [Path(p) for p in sorted(glob.glob(str(Path(root) / rest)))]
        if not obj:
            raise SkillLoadError(f"{key}: no files match {rest}")
    elif kind == "handler":
        obj = {"handler": rest, "note": "register via pipelines.engine; run through the engine, not directly"}
    else:
        raise SkillLoadError(f"{key}: unknown implementation kind {kind!r}")
    _LOADED[key] = obj
    return obj


def loaded_ids() -> list[str]:
    return sorted(_LOADED)


# ---------------------------------------------------------------- status computation
def _matches(root: Path, pattern: str) -> list[str]:
    return sorted(glob.glob(str(Path(root) / pattern)))


def _defines(path: Path, symbol: str) -> bool:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, SyntaxError):
        return False
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.name == symbol:
            return True
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == symbol for t in n.targets):
            return True
        if isinstance(n, (ast.Import, ast.ImportFrom)) and any((a.asname or a.name).split(".")[0] == symbol for a in n.names):
            return True
    return False


def resolve_impl(target: str | None, root: Path = ROOT) -> tuple[bool, str]:
    """Is the implementation target present? Checked statically (AST), nothing is imported."""
    if not target:
        return False, "no implementation target"
    kind, _, rest = target.partition(":")
    root = Path(root)
    if kind == "py":
        mod, _, sym = rest.partition(":")
        base = root / mod.replace(".", "/")
        f = base.with_suffix(".py") if base.with_suffix(".py").exists() else base / "__init__.py"
        if not f.exists():
            return False, f"module file {mod} not found"
        if sym and not _defines(f, sym):
            return False, f"{sym} not defined in {f.relative_to(root)}"
        return True, f"{f.relative_to(root)}" + (f":{sym}" if sym else "")
    if kind == "file":
        p = root / rest
        return (p.exists(), rest if p.exists() else f"{rest} not found")
    if kind == "glob":
        m = _matches(root, rest)
        return (bool(m), f"{len(m)} file(s) match {rest}")
    if kind == "handler":
        for h in glob.glob(str(root / "pipelines" / "**" / "handlers.py"), recursive=True):
            try:
                if f'"{rest}"' in Path(h).read_text() or f"'{rest}'" in Path(h).read_text():
                    return True, f"handler {rest}"
            except OSError:
                pass
        return False, f"handler {rest} not registered"
    return False, f"unknown kind {kind}"


def _load_cache() -> dict:
    try:
        return json.loads(TEST_CACHE.read_text())
    except (OSError, ValueError):
        return {}


def run_test_files(files: list[str], root: Path = ROOT, timeout: int = TEST_TIMEOUT_S, save: bool = True) -> dict[str, dict]:
    """Run each test file (unittest if it imports unittest, otherwise as a script that asserts). Returns {path: result}."""
    root = Path(root)
    env_home = tempfile.mkdtemp(prefix="factory-registry-test-")

    def one(rel: str) -> tuple[str, dict]:
        p = root / rel
        txt = p.read_text(errors="replace")
        cmd = [sys.executable, "-m", "unittest", rel] if "unittest" in txt else [sys.executable, rel]
        env = {**os.environ, "FACTORY_HOME": env_home, NESTED_ENV: "1"}
        t0 = time.time()
        try:
            r = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True, timeout=timeout)
            ok, tail = r.returncode == 0, (r.stdout + r.stderr).strip().splitlines()[-1:]
        except subprocess.TimeoutExpired:
            ok, tail = False, [f"timeout after {timeout}s"]
        return rel, {"ok": ok, "secs": round(time.time() - t0, 1), "mtime": p.stat().st_mtime, "ts": time.time(), "tail": tail[0] if tail else ""}

    with ThreadPoolExecutor(max_workers=3) as ex:
        res = dict(ex.map(one, files))
    if save and Path(root) == ROOT:
        cache = _load_cache()
        cache.update(res)
        try:
            TEST_CACHE.write_text(json.dumps(cache, indent=1, sort_keys=True))
        except OSError:
            pass
    return res


def _cached(rel: str, root: Path) -> dict | None:
    c = _load_cache().get(rel)
    p = Path(root) / rel
    if c and p.exists() and abs(c.get("mtime", 0) - p.stat().st_mtime) < 1e-3:
        return c
    return None


def compute_all(skills: list[dict] | None = None, root: Path = ROOT, run_tests: bool = True) -> dict[str, dict]:
    """Status for many skills; each distinct test file runs at most once."""
    root = Path(root)
    skills = load_all() if skills is None else skills
    if os.environ.get(NESTED_ENV):
        run_tests = False                    # never recurse: tests may call the registry
    files: dict[str, list[str]] = {}
    for s in skills:
        for pat in s.get("validation_tests", []):
            if pat not in files:
                files[pat] = [os.path.relpath(f, root) for f in _matches(root, pat)]
    distinct = sorted({f for v in files.values() for f in v})
    results: dict[str, dict] = {}
    if distinct and run_tests:
        results = run_test_files(distinct, root)
    elif distinct:
        for f in distinct:
            c = _cached(f, root)
            if c:
                results[f] = {**c, "cached": True}
    out = {}
    for s in skills:
        out[s["id"]] = _compute_one(s, root, files, results, run_tests)
    return out


def compute(skill: dict, root: Path = ROOT, run_tests: bool = True) -> dict:
    return compute_all([skill], root=root, run_tests=run_tests)[skill["id"]]


def _compute_one(s: dict, root: Path, files: dict, results: dict, ran: bool) -> dict:
    reasons: list[str] = []
    ok_impl, d_impl = resolve_impl(s.get("implementation"), root)
    landed = [f for g in s.get("landed_globs", []) for f in _matches(root, g)]
    present = ok_impl or bool(landed)
    info = {"planned_by": s.get("planned_by"), "implementation_found": ok_impl, "landed_files": [str(Path(f).relative_to(root)) for f in landed][:5],
            "tests": {}, "has_proof": False, "reasons": reasons}
    if not present:
        reasons.append(d_impl if s.get("implementation") else "no implementation target")
        info["status"] = "planned" if s.get("planned_by") else "missing"
        return info
    reasons.append(f"implementation: {d_impl}" if ok_impl else f"landed: {info['landed_files'][0]}")
    status = "partial" if s.get("scope", "partial") == "partial" else "implemented"
    # named tests
    pats = s.get("validation_tests", [])
    tests_pass = None
    if pats:
        tfiles = sorted({f for p in pats for f in files.get(p, [])})
        missing = [p for p in pats if not files.get(p)]
        if missing:
            reasons.append("named tests not found: " + ", ".join(missing))
            tests_pass = False
        else:
            states = []
            for f in tfiles:
                r = results.get(f)
                if r and not r["ok"] and r.get("tail") == "NO TESTS RAN":
                    info["tests"][f] = "no tests inside (helper module), ignored"
                    continue
                info["tests"][f] = (("pass" if r["ok"] else "FAIL") + (" (cached)" if r.get("cached") else "")) if r else "not run"
                states.append(None if not r else r["ok"])
            if states and all(x is True for x in states):
                tests_pass = True
            elif any(x is False for x in states):
                tests_pass = False
                reasons.append("named tests failing")
            else:
                reasons.append("named tests not run" + ("" if ran else " (fast mode)"))
    if status == "implemented" and tests_pass:
        status = "tested"
    # proof and evidence of real use
    proof = s.get("proof", [])
    ev = s.get("evidence", [])
    proof_ok = bool(proof) and all((Path(root) / p).exists() if not os.path.isabs(p) else Path(p).exists() for p in proof)
    ev_ok = all((Path(root) / p).exists() for p in ev)
    info["has_proof"] = proof_ok
    if status == "tested" and proof_ok and ev_ok:
        status = "operational"
    elif proof and not proof_ok:
        reasons.append("proof files missing")
    if ev and not ev_ok:
        reasons.append("evidence files missing")
    info["status"] = status
    return info


def status_summary(root: Path = ROOT, run_tests: bool = True, skills: list[dict] | None = None) -> dict:
    skills = load_all() if skills is None else skills
    st = compute_all(skills, root=root, run_tests=run_tests)
    per: dict[str, dict] = {}
    for s in skills:
        d = per.setdefault(s["department"], {k: 0 for k in STATUSES})
        d[st[s["id"]]["status"]] += 1
    total = {k: sum(v[k] for v in per.values()) for k in STATUSES}
    return {"departments": per, "total": total, "skills": st, "count": len(skills)}


# ---------------------------------------------------------------- routing and agents
def routing(skill_id=None, skills_dir=None) -> dict:
    data = json.loads(ROUTING_FILE.read_text())
    if skill_id is None:
        return data
    r = dict(data["skills"][norm_id(skill_id)])
    r["available_now"] = tier_available(r["tier"])
    return r


def _budget() -> float:
    try:
        home = Path(os.environ.get("FACTORY_HOME", Path.home() / ".factory"))
        return float(json.loads((home / "control" / "settings.json").read_text()).get("budget_usd_monthly", 0.0))
    except (OSError, ValueError):
        return 0.0


def tier_available(tier: str) -> bool:
    if tier in ("deterministic", "local-cpu-model"):
        return True
    if tier == "vision":
        return False        # local Qwen3-VL-2B judge is a CPU feasibility run (T-044); hosted vision needs T-012
    return _budget() > 0    # hosted tiers need an approved Anthropic Console account and budget (T-012), currently $0


def agents() -> list[dict]:
    return json.loads(AGENTS_FILE.read_text())["agents"]


def agent_backing(root: Path = ROOT, run_tests: bool = False) -> dict[str, dict]:
    st = compute_all(load_all(), root=root, run_tests=run_tests)
    out = {}
    for a in agents():
        stats = [st[i]["status"] for i in a["skills"] if i in st]
        real = [x for x in stats if x not in ("missing", "planned")]
        out[a["id"]] = {"skills": len(stats), "with_code": len(real), "backed_by_code": bool(real)}
    return out


# ---------------------------------------------------------------- validation
def validate(skills_dir=None, agents_file=None, root: Path = ROOT) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warns: list[str] = []
    skills = load_all(skills_dir)
    ids = [s["id"] for s in skills]
    if len(ids) != len(set(ids)):
        errors.append("duplicate skill ids")
    if len(skills) != 270:
        errors.append(f"expected 270 skills, found {len(skills)}")
    slugs = [s["slug"] for s in skills]
    if len(slugs) != len(set(slugs)):
        errors.append("duplicate slugs")
    idset = set(ids)
    ag = {a["id"]: a for a in json.loads(Path(agents_file or AGENTS_FILE).read_text())["agents"]} if Path(agents_file or AGENTS_FILE).exists() else {}
    for s in skills:
        miss = [k for k in REQUIRED if k not in s]
        if miss:
            errors.append(f"{s.get('id')}: missing fields {miss}")
            continue
        if s["department"] not in DEPARTMENT_FOLDERS:
            errors.append(f"{s['id']}: bad department {s['department']}")
        if not 1 <= s["phase"] <= 8:
            errors.append(f"{s['id']}: phase {s['phase']}")
        if s["status"] not in STATUSES:
            errors.append(f"{s['id']}: status {s['status']}")
        if not s["agents"]:
            errors.append(f"{s['id']}: no agents")
        for a in s["agents"]:
            if ag and a not in ag:
                errors.append(f"{s['id']}: unknown agent {a}")
            elif ag and s["id"] not in ag[a]["skills"]:
                errors.append(f"{s['id']}: agent {a} does not list it")
        for d in s["dependencies"]:
            if d not in idset:
                errors.append(f"{s['id']}: unknown dependency {d}")
        for k in ("agents", "inputs", "outputs", "tools", "procedure", "permissions", "quality_standards", "error_handling", "recovery"):
            if not isinstance(s[k], list):
                errors.append(f"{s['id']}: {k} must be a list")
        if s["resources"].get("model_tier") not in TIERS or s["resources"].get("pool") not in POOLS:
            errors.append(f"{s['id']}: bad resources {s['resources']}")
        for p in s.get("evidence", []):
            if not (Path(root) / p).exists():
                warns.append(f"{s['id']}: evidence missing {p}")
    for aid, a in ag.items():
        for i in a["skills"]:
            if i not in idset:
                errors.append(f"agent {aid}: unknown skill {i}")
            elif aid not in next(s for s in skills if s["id"] == i)["agents"]:
                errors.append(f"agent {aid}: {i} does not list it")
    cyc = find_cycle({s["id"]: s["dependencies"] for s in skills})
    if cyc:
        errors.append("dependency cycle: " + " -> ".join(cyc))
    return errors, warns


def find_cycle(graph: dict[str, list[str]]) -> list[str] | None:
    WHITE, GREY, BLACK = 0, 1, 2
    color = {k: WHITE for k in graph}
    stack: list[str] = []

    def dfs(u):
        color[u] = GREY
        stack.append(u)
        for v in graph.get(u, []):
            if color.get(v, BLACK) == GREY:
                return stack[stack.index(v):] + [v]
            if color.get(v) == WHITE:
                r = dfs(v)
                if r:
                    return r
        stack.pop()
        color[u] = BLACK
        return None
    for k in list(graph):
        if color[k] == WHITE:
            r = dfs(k)
            if r:
                return r
    return None


# ---------------------------------------------------------------- CLI
def _fmt_status(st: dict, sid: str) -> str:
    x = st[sid]
    return f"planned ({x['planned_by']})" if x["status"] == "planned" else x["status"]


def _print_table(summary: dict) -> None:
    cols = STATUSES
    print(f"{'department':<18}" + "".join(f"{c[:11]:>12}" for c in cols) + f"{'total':>8}")
    for folder in DEPARTMENT_FOLDERS:
        d = summary["departments"].get(folder)
        if d:
            print(f"{folder:<18}" + "".join(f"{d[c]:>12}" for c in cols) + f"{sum(d.values()):>8}")
    t = summary["total"]
    print(f"{'TOTAL':<18}" + "".join(f"{t[c]:>12}" for c in cols) + f"{sum(t.values()):>8}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m skills.registry")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("status"); p.add_argument("--no-run-tests", action="store_true"); p.add_argument("--json", action="store_true"); p.add_argument("--department")
    p = sub.add_parser("find"); p.add_argument("query", nargs="?"); p.add_argument("--department"); p.add_argument("--agent"); p.add_argument("--phase", type=int); p.add_argument("--status"); p.add_argument("--no-run-tests", action="store_true")
    p = sub.add_parser("show"); p.add_argument("id"); p.add_argument("--no-run-tests", action="store_true")
    sub.add_parser("validate")
    p = sub.add_parser("generate"); p.add_argument("--no-run-tests", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "status":
        skills = load_all()
        if a.department:
            skills = [s for s in skills if s["department"] == a.department]
        summ = status_summary(run_tests=not a.no_run_tests, skills=skills)
        if a.json:
            print(json.dumps(summ, indent=1))
        else:
            _print_table(summ)
            if a.no_run_tests:
                print("\n(fast mode: tests not run; results from skills/.test-results.json are used when still valid)")
        return 0
    if a.cmd == "find":
        res = find(a.query, a.department, a.agent, a.phase, a.status, run_tests=not getattr(a, "no_run_tests", True))
        st = compute_all(res, run_tests=False)
        for s in res:
            print(f"{s['id']}  {s['name']:<34} {s['department']:<16} phase {s['phase']}  {_fmt_status(st, s['id'])}")
        print(f"{len(res)} skill(s)")
        return 0
    if a.cmd == "show":
        try:
            s = get(a.id)
        except KeyError as e:
            print(e); return 2
        info = compute(s, run_tests=not a.no_run_tests)
        print(json.dumps({**s, "status_computed": info["status"], "status_detail": info, "routing": routing(s["id"])}, indent=1))
        return 0
    if a.cmd == "validate":
        errs, warns = validate()
        for w in warns[:40]:
            print("warn ", w)
        for e in errs:
            print("ERROR", e)
        print(f"{len(load_all())} skills, {len(errs)} error(s), {len(warns)} warning(s)")
        return 1 if errs else 0
    if a.cmd == "generate":
        from skills import generate
        generate.run(run_tests=not a.no_run_tests)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
