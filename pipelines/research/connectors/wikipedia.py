"""Wikipedia REST + action API. Tertiary: initial discovery and background only, never counted toward verification.

From some networks Wikipedia answers 403/429 to automated clients. Every call then raises base.Unavailable, and
callers use `status()` or `base.safe()` to report 'unavailable' instead of failing.
"""
from __future__ import annotations

import urllib.parse

from . import base

REST = "https://en.wikipedia.org/api/rest_v1/page/summary/"
ACTION = "https://en.wikipedia.org/w/api.php"
NAME = "wikipedia"
LICENCE = "CC BY-SA 4.0 (Wikipedia text; attribution and share-alike apply)"


def summary(title: str) -> dict:
    d = base.get_json(REST + urllib.parse.quote(title.replace(" ", "_"), safe=""))
    return {"source": NAME, "title": d.get("title", title), "url": ((d.get("content_urls") or {}).get("desktop") or {}).get("page", ""),
            "date": d.get("timestamp", "")[:10], "snippet": d.get("extract", "")[:600], "kind": "tertiary", "licence": LICENCE}


def search(query: str, limit: int = 5) -> list[dict]:
    d = base.get_json(ACTION, {"action": "query", "list": "search", "srsearch": query, "srlimit": limit, "format": "json"})
    try:
        rows = d["query"]["search"]
    except (KeyError, TypeError) as e:
        raise base.Unavailable(f"unexpected Wikipedia response: {e}") from e
    return [{"source": NAME, "title": r["title"], "url": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(r["title"].replace(" ", "_")),
             "date": r.get("timestamp", "")[:10], "snippet": r.get("snippet", ""), "kind": "tertiary", "licence": LICENCE} for r in rows]


def status() -> dict:
    """Probe once (cached): {'status': 'ok'|'unavailable', 'reason': ...}."""
    r = base.safe(search, "test", 1)
    return {"status": r["status"], **({"reason": r["reason"]} if "reason" in r else {})}
