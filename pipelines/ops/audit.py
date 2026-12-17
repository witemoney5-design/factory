"""Scheduled audits (infrastructure/schedule.json).

  python3 -m pipelines.ops.audit security   # secrets in tracked files, secret file modes, owner-only settings
  python3 -m pipelines.ops.audit spend      # ledger rows have evidence; month spend within the owner budget
  python3 -m pipelines.ops.audit storage    # sizes of HOME parts, backups, logs; rotates big logs

Findings become ops_incidents (kind audit_<name>); the command exits 1 when anything critical is found.
Secret values are never printed or logged: only file, line and pattern name.
"""
from __future__ import annotations

import argparse, json, os, re, stat, subprocess, sys

from pipelines import common
from pipelines.ops.db import init_db

SECRET_PATTERNS = {
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    "Anthropic key": re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}"),
    "OpenAI-style key": re.compile(r"\bsk-[A-Za-z0-9]{32,}\b"),
    "Slack token": re.compile(r"\bxox[abpr]-[A-Za-z0-9-]{10,}"),
    "Tailscale auth key": re.compile(r"\btskey-[A-Za-z0-9-]{10,}"),
    "Google API key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    "OAuth refresh token": re.compile(r'"refresh_token"\s*:\s*"[^"]{20,}"'),
}
MAX_SCAN_BYTES = 2 * 1024 * 1024


def _tracked_files() -> list[str]:
    try:
        r = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=common.ROOT,
                           capture_output=True, timeout=30)
        if r.returncode == 0:
            return [f for f in r.stdout.decode().split("\0") if f]
    except (OSError, subprocess.TimeoutExpired):
        pass
    out = []
    for root, dirs, files in os.walk(common.ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__", "build")]
        out += [os.path.relpath(os.path.join(root, f), common.ROOT) for f in files]
    return out


def scan_secrets() -> list[dict]:
    hits = []
    for rel in _tracked_files():
        p = common.ROOT / rel
        try:
            if not p.is_file() or p.stat().st_size > MAX_SCAN_BYTES:
                continue
            text = p.read_text(errors="ignore")
        except OSError:
            continue
        if rel.startswith("pipelines/ops/audit.py") or rel.startswith("tests/test_ops_"):
            continue  # the patterns themselves and their test fixtures
        for i, line in enumerate(text.splitlines(), 1):
            for name, rx in SECRET_PATTERNS.items():
                if rx.search(line):
                    hits.append({"file": rel, "line": i, "pattern": name})
    return hits


def fix_secret_modes() -> list[str]:
    d = common.HOME / "secrets"
    fixed = []
    if not d.exists():
        return fixed
    if stat.S_IMODE(d.stat().st_mode) != 0o700:
        os.chmod(d, 0o700)
        fixed.append(f"{d} -> 700")
    for p in d.rglob("*"):
        if p.is_file() and stat.S_IMODE(p.stat().st_mode) & 0o077:
            os.chmod(p, 0o600)
            fixed.append(f"{p.name} -> 600")
    return fixed


def security() -> dict:
    from pipelines.ops.watchdog import open_incident, resolve
    con = init_db()
    hits = scan_secrets()
    fixed = fix_secret_modes()
    s = common.settings()
    found = set()
    for h in hits:
        subj = f"{h['file']}:{h['line']}"
        open_incident(con, "audit_security", subj, "critical", f"possible {h['pattern']} in a repository file",
                      "remove it from the file AND from Git history, then rotate the credential")
        found.add(subj)
    if fixed:
        open_incident(con, "audit_security", "secret-modes", "info", "secret files had loose permissions",
                      "fixed: " + ", ".join(fixed))
        found.add("secret-modes")
    resolve(con, "audit_security", found)
    con.close()
    res = {"secret_hits": hits, "modes_fixed": fixed,
           "public_publishing_approved": s["public_publishing_approved"], "budget_usd_monthly": s["budget_usd_monthly"],
           "stopped": common.stopped()}
    common.log("audit", "security", hits=len(hits), modes_fixed=len(fixed))
    return res


def spend_audit() -> dict:
    from pipelines.ops import spend
    from pipelines.ops.watchdog import open_incident, resolve
    con = init_db()
    found = set()
    bad = [dict(r) for r in con.execute("SELECT id FROM ops_spend WHERE TRIM(COALESCE(evidence,''))='' OR usd<=0")]
    for r in bad:
        open_incident(con, "audit_spend", f"row-{r['id']}", "warning", "ledger row without evidence or with a non-positive amount",
                      "attach the invoice reference or delete the row (only real charges belong in ops_spend)")
        found.add(f"row-{r['id']}")
    summ = spend.summary()
    spent, budget = summ["spent_month_usd"]["value"], summ["budget_month_usd"]["value"]
    if spent > budget:
        open_incident(con, "audit_spend", "over-budget", "critical", f"recorded spend ${spent:.2f} exceeds the budget ${budget:.2f}",
                      "emergency STOP recommended; find the charge in ops_spend and the provider console")
        found.add("over-budget")
    resolve(con, "audit_spend", found)
    con.close()
    common.log("audit", "spend", rows_bad=len(bad), spent=spent, budget=budget)
    return {"bad_rows": bad, "summary": summ}


def storage() -> dict:
    from pipelines.ops import resources
    from pipelines.ops.watchdog import rotate_logs
    rotated = rotate_logs()
    parts = {}
    for sub in ("state", "logs", "cache", "backups", "reports"):
        p = common.HOME / sub
        parts[sub] = resources.dir_size(p) if p.exists() else common.metric(0, "measured", f"{p} absent")
    backups = sorted((common.HOME / "backups").glob("factory-*.tar.gz")) if (common.HOME / "backups").exists() else []
    res = {"rotated_logs": rotated, "sizes": parts, "backups": len(backups),
           "disk_home": resources.disk(common.HOME)}
    common.log("audit", "storage", rotated=rotated, backups=len(backups))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pipelines.ops.audit")
    ap.add_argument("what", choices=["security", "spend", "storage"])
    a = ap.parse_args(argv)
    res = {"security": security, "spend": spend_audit, "storage": storage}[a.what]()
    print(json.dumps(res, indent=1, default=str))
    critical = bool(res.get("secret_hits")) or (a.what == "spend" and
                                                res["summary"]["spent_month_usd"]["value"] > res["summary"]["budget_month_usd"]["value"])
    sys.exit(1 if critical else 0)


if __name__ == "__main__":
    main()
