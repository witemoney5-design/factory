"""Library of Congress (www.loc.gov ?fo=json). Public-domain / rights-statement material; primary archive records."""
from __future__ import annotations

import re

from . import base

BASE = "https://www.loc.gov"
NAME = "loc"


def _first(v):
    if isinstance(v, list):
        return v[0] if v else ""
    return v or ""


def _hits(d: dict, source: str, kind: str) -> list[dict]:
    out = []
    for r in d.get("results") or []:
        url = (r.get("url") or r.get("id") or "").strip()
        if not url:
            continue
        rights = _first(r.get("rights_advisory") or r.get("rights")) if isinstance(r, dict) else ""
        out.append({"source": source, "title": str(r.get("title") or "")[:300], "url": url, "date": str(r.get("date") or ""),
                    "snippet": re.sub(r"\s+", " ", str(_first(r.get("description")) or ""))[:400], "kind": kind,
                    "licence": "check item rights statement (LOC)" + (f": {str(rights)[:120]}" if rights else "")})
    return out


def count_and_hits(query: str, limit: int = 5, *, path: str = "/search/", extra: dict | None = None) -> dict:
    """{total, hits}: total number of LOC results for the query."""
    d = base.get_json(BASE + path, {"q": query, "fo": "json", "c": limit, **(extra or {})})
    total = (d.get("pagination") or {}).get("total")
    return {"total": int(total) if total is not None else len(d.get("results") or []), "hits": _hits(d, NAME, "primary")}


def search(query: str, limit: int = 5) -> list[dict]:
    return count_and_hits(query, limit=limit)["hits"]
