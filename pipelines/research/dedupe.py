"""Duplicate detection: Wikidata QID, normalised title+year+place key, fuzzy title match (difflib)."""
from __future__ import annotations

import difflib
import re
import unicodedata

STOP = {"the", "a", "an", "of", "in", "at", "on", "and", "de", "la", "le", "von", "van"}
FUZZY = 0.90


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return " ".join(w for w in s.split() if w not in STOP)


def key(title: str, year: int | None, place: str | None) -> str:
    return f"{norm(title)}|{year or ''}|{norm(place or '')}"


def similar(a: str, b: str) -> float:
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    sm = difflib.SequenceMatcher(None, na, nb)
    if sm.real_quick_ratio() < FUZZY or sm.quick_ratio() < FUZZY:
        return 0.0
    return sm.ratio()


class Index:
    """In-memory index over existing candidates: find(title, year, place, qid) -> id of a duplicate or None."""

    def __init__(self, rows):
        self.by_qid, self.by_key, self.items = {}, {}, []
        for r in rows:
            self.add(r["id"], r["title"], r["year"], r["place"], r["wikidata_qid"])

    def add(self, cid, title, year, place, qid):
        if qid:
            self.by_qid[qid] = cid
        self.by_key[key(title, year, place)] = cid
        self.items.append((cid, title, year))

    def find(self, title, year=None, place=None, qid=None):
        if qid and qid in self.by_qid:
            return self.by_qid[qid]
        k = key(title, year, place)
        if k in self.by_key:
            return self.by_key[k]
        for cid, t, y in self.items:
            if year and y and abs(year - y) > 1:     # clearly different years: different events with similar names
                continue
            if similar(title, t) >= FUZZY:
                return cid
        return None
