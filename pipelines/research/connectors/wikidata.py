"""Wikidata SPARQL (https://query.wikidata.org/sparql). Structured discovery; CC0 data. Tertiary: discovery only."""
from __future__ import annotations

from . import base

ENDPOINT = "https://query.wikidata.org/sparql"
NAME = "wikidata"


def sparql(query: str, ttl: int = 7 * 86400) -> list[dict]:
    """Run a SELECT; return rows as {var: value}."""
    d = base.get_json(ENDPOINT, data={"query": query}, ttl=ttl, accept="application/sparql-results+json")
    try:
        return [{k: v["value"] for k, v in b.items()} for b in d["results"]["bindings"]]
    except (KeyError, TypeError) as e:
        raise base.Unavailable(f"unexpected SPARQL response: {e}") from e


def class_query(classes: list[str], *, min_sitelinks: int, max_sitelinks: int, limit: int, subclasses: bool = False,
                extra: str = "", prop: str = "P31", labels: list[str] | None = None) -> str:
    """Items related by `prop` (default instance of) to any of `classes` (QIDs) or to classes with an exact English
    label in `labels`, with sitelinks in range. Returns item, label, description, sitelinks, year, place label."""
    path = f"wdt:{prop}/wdt:P279*" if subclasses else f"wdt:{prop}"
    if labels:
        vals = " ".join(f'"{l}"@en' for l in labels)
        sel = f"VALUES ?lbl {{ {vals} }} ?cls rdfs:label ?lbl ."
    else:
        sel = "VALUES ?cls { " + " ".join(f"wd:{c}" for c in classes) + " }"
    return f"""SELECT ?item ?itemLabel ?desc ?sl (MIN(?yr) AS ?year) (SAMPLE(?pl) AS ?place) WHERE {{
  {sel}
  ?item {path} ?cls ; wikibase:sitelinks ?sl .
  FILTER(?sl >= {min_sitelinks} && ?sl <= {max_sitelinks})
  {extra}
  OPTIONAL {{ ?item wdt:P585|wdt:P580|wdt:P571|wdt:P577|wdt:P746 ?d . BIND(YEAR(?d) AS ?yr) }}
  OPTIONAL {{ ?item wdt:P276|wdt:P17|wdt:P131 ?p . ?p rdfs:label ?pl FILTER(lang(?pl)="en") }}
  OPTIONAL {{ ?item schema:description ?desc FILTER(lang(?desc)="en") }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}} GROUP BY ?item ?itemLabel ?desc ?sl ORDER BY DESC(?sl) LIMIT {limit}"""


def parse_rows(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        qid = r.get("item", "").rsplit("/", 1)[-1]
        label = r.get("itemLabel", "")
        if not qid.startswith("Q") or not label or label == qid:   # no English label: not usable
            continue
        yr = r.get("year")
        out.append({"source": NAME, "qid": qid, "title": label, "description": r.get("desc", ""),
                    "sitelinks": int(r["sl"]) if r.get("sl") else None,
                    "year": int(float(yr)) if yr not in (None, "") else None, "place": r.get("place", ""),
                    "url": f"https://www.wikidata.org/wiki/{qid}", "kind": "tertiary", "licence": "CC0 (Wikidata)"})
    return out


def leads(classes: list[str], *, min_sitelinks: int = 6, max_sitelinks: int = 70, limit: int = 60,
          subclasses: bool = False, extra: str = "", prop: str = "P31", labels: list[str] | None = None) -> list[dict]:
    return parse_rows(sparql(class_query(classes, min_sitelinks=min_sitelinks, max_sitelinks=max_sitelinks, limit=limit,
                                         subclasses=subclasses, extra=extra, prop=prop, labels=labels)))
