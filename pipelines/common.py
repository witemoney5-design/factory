"""Shared plumbing for every FACTORY subsystem (stdlib only, Python 3.11+).

State lives OUTSIDE the repository in FACTORY_HOME (default ~/.factory):
  state/factory.db   one SQLite file (WAL); each subsystem owns tables with its own prefix
  logs/<component>.jsonl   structured logs, one JSON object per line
  cache/              content-addressed cache
  control/settings.json   OWNER controls (only the owner, via the dashboard or by hand, changes them)
  control/STOP        emergency stop: when present, nothing starts new work
See pipelines/CONTRACT.md.
"""
from __future__ import annotations
import json, os, sqlite3, time, datetime as _dt
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("FACTORY_HOME", Path.home() / ".factory"))
HEAVY_LOCK = os.environ.get("FACTORY_HEAVY_LOCK", "/home/user/studio/heavy.lock")

# Safe defaults: nothing public, nothing paid, publishing paused.
DEFAULT_SETTINGS = {
    "publishing_paused": True,
    "public_publishing_approved": False,   # T-014: owner approves the publishing policy
    "budget_usd_monthly": 0.0,             # hard spending limit; $0 until the owner authorises more
    "quality_profile": "standard",         # draft | standard | cinematic
    "pool_overrides": {},                  # e.g. {"render": 1}
    "priorities": {},                      # e.g. {"production:emotional-01-sunday": 10}
    "timezone": "UTC",
}
OWNER_ONLY = {"public_publishing_approved", "budget_usd_monthly"}


def path(*parts: str) -> Path:
    p = HOME.joinpath(*parts)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


def db() -> sqlite3.Connection:
    con = sqlite3.connect(path("state", "factory.db"), timeout=30, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=30000")
    con.execute("PRAGMA foreign_keys=ON")
    return con


def log(component: str, event: str, level: str = "info", **fields) -> None:
    rec = {"ts": now(), "component": component, "level": level, "event": event, **fields}
    with open(path("logs", f"{component}.jsonl"), "a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


def settings() -> dict:
    p = path("control", "settings.json")
    s = dict(DEFAULT_SETTINGS)
    if p.exists():
        try:
            s.update(json.loads(p.read_text()))
        except json.JSONDecodeError:
            log("common", "settings_unreadable", level="error")  # fall back to safe defaults
    return s


def update_settings(changes: dict, *, actor: str) -> dict:
    """Change owner controls. actor must be 'owner' for OWNER_ONLY keys; software may never raise them."""
    bad = OWNER_ONLY & set(changes)
    if bad and actor != "owner":
        log("common", "owner_control_refused", level="warning", actor=actor, keys=sorted(bad))
        raise PermissionError(f"only the owner may change {sorted(bad)}")
    s = settings(); s.update(changes)
    p = path("control", "settings.json"); tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=1)); tmp.replace(p)
    log("common", "settings_changed", actor=actor, keys=sorted(changes))
    return s


def stopped() -> bool:
    return path("control", "STOP").exists()


def spend_allowed(usd: float, purpose: str) -> bool:
    """Hard budget gate. Every paid call must ask first. Spending ledger: table ops_spend (pipelines/ops)."""
    limit = float(settings()["budget_usd_monthly"])
    spent = 0.0
    try:
        month = now()[:7]
        row = db().execute("SELECT COALESCE(SUM(usd),0) FROM ops_spend WHERE substr(ts,1,7)=?", (month,)).fetchone()
        spent = float(row[0])
    except sqlite3.OperationalError:
        pass  # ledger not created yet: nothing spent
    ok = usd <= 0 or spent + usd <= limit
    log("common", "spend_check", level="info" if ok else "warning", usd=usd, purpose=purpose, spent=spent, limit=limit, allowed=ok)
    return ok


def metric(value, source: str, note: str = "") -> dict:
    """Every number shown to the owner carries its source: measured | verified | estimate | unavailable."""
    assert source in {"measured", "verified", "estimate", "unavailable"}
    return {"value": value, "source": source, **({"note": note} if note else {})}
