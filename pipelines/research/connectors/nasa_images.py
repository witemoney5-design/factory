"""NASA Image and Video Library (images-api.nasa.gov). NASA media is generally not copyrighted; check each item's note."""
from __future__ import annotations

from . import base

URL = "https://images-api.nasa.gov/search"
NAME = "nasa_images"


def count_and_hits(query: str, limit: int = 5) -> dict:
    d = base.get_json(URL, {"q": query, "page_size": limit})
    try:
        col = d["collection"]
    except (KeyError, TypeError) as e:
        raise base.Unavailable(f"unexpected NASA response: {e}") from e
    hits = []
    for it in col.get("items", []):
        for dd in (it.get("data") or [])[:1]:
            nid = dd.get("nasa_id")
            if not nid:
                continue
            hits.append({"source": NAME, "title": str(dd.get("title") or "")[:300],
                         "url": "https://images.nasa.gov/details/" + str(nid).replace(" ", "%20"),
                         "date": str(dd.get("date_created") or "")[:10], "snippet": str(dd.get("description") or "")[:300],
                         "kind": "primary", "licence": "NASA media: generally not copyrighted (check item and credit line)"})
    return {"total": int((col.get("metadata") or {}).get("total_hits", len(hits))), "hits": hits}


def search(query: str, limit: int = 5) -> list[dict]:
    return count_and_hits(query, limit)["hits"]
