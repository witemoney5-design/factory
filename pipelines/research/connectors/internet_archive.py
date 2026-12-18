"""Internet Archive advanced search (archive.org/advancedsearch.php). Books, periodicals, film; check each item's licence."""
from __future__ import annotations

from . import base

URL = "https://archive.org/advancedsearch.php"
NAME = "internet_archive"


def count_and_hits(query: str, limit: int = 5, mediatypes: tuple[str, ...] = ("texts", "movies", "image")) -> dict:
    mt = " OR ".join(f"mediatype:{m}" for m in mediatypes)
    q = f'title:("{query}") AND ({mt})'
    d = base.get_json(URL, {"q": q, "fl[]": ["identifier", "title", "date", "licenseurl", "mediatype"], "rows": limit,
                            "output": "json"})
    try:
        resp = d["response"]
    except (KeyError, TypeError) as e:
        raise base.Unavailable(f"unexpected Internet Archive response: {e}") from e
    hits = []
    for r in resp.get("docs", []):
        ident = r.get("identifier")
        if not ident:
            continue
        lic = r.get("licenseurl")
        hits.append({"source": NAME, "title": str(r.get("title") or "")[:300], "url": f"https://archive.org/details/{ident}",
                     "date": str(r.get("date") or ""), "snippet": r.get("mediatype", ""), "kind": "secondary",
                     "licence": lic if lic else "unknown: check the item's rights before using any media"})
    return {"total": int(resp.get("numFound", 0)), "hits": hits}


def search(query: str, limit: int = 5) -> list[dict]:
    return count_and_hits(query, limit)["hits"]
