"""Crossref REST API (api.crossref.org): scholarly works metadata. Polite use: User-Agent only, no mailto (no personal data)."""
from __future__ import annotations

from . import base

URL = "https://api.crossref.org/works"
NAME = "crossref"


def count_and_hits(query: str, limit: int = 5) -> dict:
    d = base.get_json(URL, {"query.title": query, "rows": limit, "select": "DOI,title,issued,container-title,type"})
    try:
        msg = d["message"]
    except (KeyError, TypeError) as e:
        raise base.Unavailable(f"unexpected Crossref response: {e}") from e
    hits = []
    for r in msg.get("items", []):
        doi = r.get("DOI")
        if not doi:
            continue
        parts = ((r.get("issued") or {}).get("date-parts") or [[None]])[0]
        hits.append({"source": NAME, "title": str((r.get("title") or [""])[0])[:300], "url": f"https://doi.org/{doi}",
                     "date": "-".join(str(x) for x in parts if x), "snippet": str((r.get("container-title") or [""])[0])[:200],
                     "kind": "secondary", "licence": "none (metadata only; check the publisher's terms)"})
    return {"total": int(msg.get("total-results", len(hits))), "hits": hits}


def search(query: str, limit: int = 5) -> list[dict]:
    return count_and_hits(query, limit)["hits"]
