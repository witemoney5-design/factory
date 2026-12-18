"""Chronicling America (historic US newspapers, 1770-1963) through the loc.gov API.

chroniclingamerica.loc.gov answers 308 and points at loc.gov; this module calls the loc.gov collection directly
(`/collections/chronicling-america/`, page-level full-text search). Contemporaneous newspapers are primary sources.
"""
from __future__ import annotations

from . import base, loc

NAME = "chronicling_america"
PATH = "/collections/chronicling-america/"


def count_and_hits(query: str, limit: int = 5) -> dict:
    d = base.get_json(loc.BASE + PATH, {"q": query, "fo": "json", "c": limit, "dl": "page"})
    total = (d.get("pagination") or {}).get("total")
    return {"total": int(total) if total is not None else 0, "hits": loc._hits(d, NAME, "primary")}


def search(query: str, limit: int = 5) -> list[dict]:
    return count_and_hits(query, limit)["hits"]
