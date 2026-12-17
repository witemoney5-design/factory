"""Spend ledger ops_spend (CONTRACT.md): rows ONLY for real charges, each with evidence (invoice, receipt
or billing-API reference). Estimates never go here. common.spend_allowed() reads this table.

CLI:
  python3 -m pipelines.ops.spend summary
  python3 -m pipelines.ops.spend record --usd 1.23 --purpose "..." --provider anthropic --evidence "invoice ..."
"""
from __future__ import annotations

import argparse, json, math

from pipelines import common
from pipelines.ops.db import init_db


def record_charge(usd: float, purpose: str, provider: str, evidence: str, *, recorded_by: str) -> int:
    usd = float(usd)
    if not math.isfinite(usd) or usd <= 0:
        raise ValueError("a charge must be a positive amount")
    if not evidence.strip():
        raise ValueError("a charge needs evidence (invoice, receipt or billing API reference)")
    if not purpose.strip() or not provider.strip():
        raise ValueError("purpose and provider are required")
    con = init_db()
    cur = con.execute("INSERT INTO ops_spend(ts,usd,purpose,provider,evidence,recorded_by) VALUES(?,?,?,?,?,?)",
                      (common.now(), usd, purpose.strip(), provider.strip(), evidence.strip(), recorded_by))
    con.close()
    common.log("ops", "spend_recorded", usd=usd, purpose=purpose, provider=provider, recorded_by=recorded_by)
    return cur.lastrowid


def rows(limit: int = 200) -> list[dict]:
    con = init_db()
    out = [dict(r) for r in con.execute("SELECT * FROM ops_spend ORDER BY ts DESC, id DESC LIMIT ?", (limit,))]
    con.close()
    return out


def summary() -> dict:
    con = init_db()
    month = common.now()[:7]
    n_all = con.execute("SELECT COUNT(*) FROM ops_spend").fetchone()[0]
    m = con.execute("SELECT COUNT(*), COALESCE(SUM(usd),0) FROM ops_spend WHERE substr(ts,1,7)=?", (month,)).fetchone()
    by_provider = {r[0]: round(r[1], 4) for r in con.execute(
        "SELECT provider, SUM(usd) FROM ops_spend WHERE substr(ts,1,7)=? GROUP BY provider", (month,))}
    con.close()
    s = common.settings()
    note = f"sum of {m[0]} ledger row(s) for {month}; only real charges with evidence are recorded; provider bills are not connected"
    return {
        "month": month,
        "spent_month_usd": common.metric(round(m[1], 4), "measured", note),
        "budget_month_usd": common.metric(float(s["budget_usd_monthly"]), "verified", "owner setting budget_usd_monthly"),
        "ledger_rows": common.metric(n_all, "measured", "rows in ops_spend"),
        "by_provider": {k: common.metric(v, "measured", "ledger") for k, v in by_provider.items()},
    }


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pipelines.ops.spend")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("summary")
    r = sub.add_parser("record", help="record a REAL charge (owner, by hand)")
    r.add_argument("--usd", type=float, required=True)
    r.add_argument("--purpose", required=True)
    r.add_argument("--provider", required=True)
    r.add_argument("--evidence", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "summary":
        print(json.dumps(summary(), indent=1))
    else:
        print(record_charge(a.usd, a.purpose, a.provider, a.evidence, recorded_by="owner-cli"))


if __name__ == "__main__":
    main()
