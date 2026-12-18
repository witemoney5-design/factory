"""Schema, categories, dedupe, discovery, scoring, status and CLI (no network)."""
from __future__ import annotations

import io
import json
import sqlite3
import unittest
from contextlib import redirect_stdout

from pipelines import common
from pipelines.research import categories, db as rdb, dedupe, discover, score
from pipelines.research.connectors import base
from tests.test_research_kit import ResearchCase, fixture


def sparql(rows):
    return {"head": {"vars": []}, "results": {"bindings": [
        {"item": {"value": f"http://www.wikidata.org/entity/{q}"}, "itemLabel": {"value": t}, "sl": {"value": str(sl)},
         **({"desc": {"value": d}} if d else {}), **({"year": {"value": str(y)}} if y else {}), **({"place": {"value": pl}} if pl else {})}
        for q, t, sl, d, y, pl in rows]}}


ROWS = [("Q1", "Serum Run to Nome", 20, "dog sled relay that delivered diphtheria antitoxin", 1925, "Nome"),
        ("Q2", "The Serum Runs to Nome", 18, "relay that delivered antitoxin", 1925, "Nome"),          # duplicate of Q1 (fuzzy)
        ("Q3", "Lost Expedition of Someone", 9, "polar party that never returned, last seen in the arctic", 1845, "Arctic"),
        ("Q4", "List of shipwrecks", 30, "", None, None),
        ("Q5", "Disambiguation thing", 12, "Wikimedia disambiguation page", None, None),
        ("Q1", "Serum Run to Nome", 20, "dup by qid", 1925, "Nome")]


class Schema(ResearchCase):
    def test_tables_match_schema_md(self):
        con = rdb.connect()
        cols = lambda t: [r[1] for r in con.execute(f"PRAGMA table_info({t})")]  # noqa: E731
        self.assertEqual(cols("rsc_candidates")[:14], ["id", "title", "category", "year", "place", "summary", "discovered_via", "wikidata_qid",
                                                       "sitelinks", "status", "score", "score_detail", "dedupe_key", "notes"])
        self.assertEqual(cols("rsc_sources"), ["id", "candidate_id", "url", "title", "publisher", "published", "accessed", "kind",
                                               "independence_group", "credibility", "licence", "notes"])
        self.assertEqual(cols("rsc_claims"), ["id", "candidate_id", "text", "claim_type", "status", "source_ids", "note", "checked"])
        self.assertEqual(cols("rsc_scripts"), ["candidate_id", "version", "beats", "words", "est_seconds", "created"])
        rdb.connect()      # idempotent
        now = common.now()
        with self.assertRaises(sqlite3.IntegrityError):
            con.execute("INSERT INTO rsc_candidates(id,title,category,status,created,updated) VALUES('x','t','c','bogus',?,?)", (now, now))
        with self.assertRaises(sqlite3.IntegrityError):
            con.execute("INSERT INTO rsc_sources(candidate_id,url,kind) VALUES('nope','u','primary')")


class Categories(unittest.TestCase):
    def test_thirty_categories_each_with_keywords_and_queries(self):
        self.assertEqual(len(categories.CATEGORIES), 30)
        for cid, c in categories.CATEGORIES.items():
            self.assertTrue(c["keywords"], cid)
            if cid != "stories-that-sound-fake-but-are-real":
                self.assertTrue(c["queries"], cid)
            for q in c["queries"]:
                self.assertTrue(q["classes"] or q["labels"], (cid, q["name"]))
        labels = {c["label"].lower() for c in categories.CATEGORIES.values()}
        for need in ("true horror", "prison escapes", "people who disappeared", "billion-dollar failures", "stories that sound fake but are real"):
            self.assertIn(need, labels)


class Dedupe(unittest.TestCase):
    def test_key_and_fuzzy(self):
        self.assertEqual(dedupe.key("The Serum Run, to Nome!", 1925, "Nome"), dedupe.key("serum run to nome", 1925, "NOME"))
        self.assertGreaterEqual(dedupe.similar("Serum Run to Nome", "Serum run to Nome (1925)"), 0.0)
        idx = dedupe.Index([{"id": "a", "title": "Great Escape from Alcatraz", "year": 1962, "place": "Alcatraz", "wikidata_qid": "Q7"}])
        self.assertEqual(idx.find("x", qid="Q7"), "a")
        self.assertEqual(idx.find("Great escape from Alcatraz", 1962, "Alcatraz"), "a")
        self.assertEqual(idx.find("Great Escapes from Alcatraz", 1962), "a")              # fuzzy
        self.assertIsNone(idx.find("Great Escapes from Alcatraz", 1990))                   # clearly different year
        self.assertIsNone(idx.find("Completely different story", 1962))


class Discover(ResearchCase):
    def setUp(self):
        super().setUp()
        self.route({"query.wikidata.org": sparql(ROWS)})

    def test_discover_inserts_dedupes_and_records_source(self):
        rep = discover.discover("prison-escapes", max_queries=1)
        self.assertEqual(rep["added"], 2)                      # Q1 and Q3; Q2 fuzzy dup, Q4/Q5 junk, last Q1 dup by qid
        con = rdb.connect()
        rows = {r["id"]: dict(r) for r in con.execute("SELECT * FROM rsc_candidates")}
        self.assertEqual(len(rows), 2)
        c = next(r for r in rows.values() if r["wikidata_qid"] == "Q1")
        self.assertEqual((c["status"], c["category"], c["year"], c["place"], c["sitelinks"]), ("lead", "prison-escapes", 1925, "Nome", 20))
        self.assertIn("wikidata.org/wiki/Q1", c["discovered_via"])
        s = con.execute("SELECT * FROM rsc_sources WHERE candidate_id=?", (c["id"],)).fetchone()
        self.assertEqual((s["kind"], s["independence_group"]), ("tertiary", "wikidata"))
        again = discover.discover("prison-escapes", max_queries=1)                # idempotent
        self.assertEqual(again["added"], 0)

    def test_limit_and_unavailable(self):
        rep = discover.discover("prison-escapes", limit=1, max_queries=3)
        self.assertEqual(rep["added"], 1)
        self.net.routes["query.wikidata.org"] = (429, "")
        base._last.clear()
        rep = discover.discover("true-horror", max_queries=1)
        self.assertEqual(rep["added"], 0)
        self.assertEqual(rep["unavailable"][0]["category"], "true-horror")
        with self.assertRaises(KeyError):
            discover.discover("nope")

    def test_sound_fake_reassignment_and_enrich(self):
        con = rdb.connect()
        now = common.now()
        con.execute("INSERT INTO rsc_candidates(id,title,category,summary,status,created,updated) VALUES('emu','Emu War','true-crime',"
                    "'A bizarre and unusual war against birds','lead',?,?)", (now, now))
        self.assertEqual(discover.derive_sound_fake(con), 1)
        self.assertEqual(con.execute("SELECT category FROM rsc_candidates WHERE id='emu'").fetchone()[0], "stories-that-sound-fake-but-are-real")
        self.route({"www.loc.gov/search": fixture("loc"), "www.loc.gov/collections/chronicling": fixture("chron"), "archive.org": fixture("ia"),
                    "images-api.nasa.gov": fixture("nasa"), "api.crossref.org": fixture("crossref")})
        res = discover.enrich(5, con=con)
        self.assertEqual(res["enriched"], 1)
        hits = rdb.features(con, "emu")["hits"]
        self.assertEqual(set(hits), set(discover.CONNECTORS))
        self.assertGreater(hits["loc"]["total"], 0)

    def test_enrich_stops_asking_a_failing_host(self):
        con = rdb.connect()
        now = common.now()
        for i in range(6):
            con.execute("INSERT INTO rsc_candidates(id,title,category,status,created,updated) VALUES(?,?,?,'lead',?,?)", (f"c{i}", f"T{i}", "true-crime", now, now))
        self.route({"archive.org": fixture("ia")})        # every other host answers 404 -> unavailable
        res = discover.enrich(10, con=con, connectors=("internet_archive", "nasa_images"))
        self.assertEqual(res["connector_status"]["nasa_images"], "unavailable")
        self.assertEqual(res["connector_status"]["internet_archive"], "ok")


class Score(ResearchCase):
    def cand(self, **kw):
        d = {"id": "x", "title": "The Vanished Expedition", "category": "lost-expeditions", "year": 1845, "place": "Arctic",
             "summary": "Polar expedition whose crew vanished; search parties never found survivors.", "sitelinks": 12}
        d.update(kw)
        return d

    def test_deterministic_and_documented(self):
        a = score.compute(self.cand(), {}, {"independent_groups": 0, "claims": 0, "verified_claims": 0})
        b = score.compute(self.cand(), {}, {"independent_groups": 0, "claims": 0, "verified_claims": 0})
        self.assertEqual(a, b)
        self.assertEqual(set(a["criteria"]), set(score.WEIGHTS))
        self.assertEqual(set(score.RULES), set(score.WEIGHTS))
        self.assertEqual(a["label"], "heuristic")
        self.assertTrue(0 <= a["heuristic_total"] <= 100)
        for c in a["criteria"].values():
            self.assertTrue(0 <= c["value"] <= 100 and "inputs" in c)

    def test_lesser_known_favoured(self):
        ev = {"independent_groups": 0, "claims": 0, "verified_claims": 0}
        mid = score.compute(self.cand(sitelinks=15), {}, ev)["criteria"]["originality"]["value"]
        famous = score.compute(self.cand(sitelinks=90), {}, ev)["criteria"]["originality"]["value"]
        tiny = score.compute(self.cand(sitelinks=2), {}, ev)["criteria"]["originality"]["value"]
        self.assertGreater(mid, famous)
        self.assertGreater(mid, tiny)

    def test_hits_raise_evidence_and_visual(self):
        ev = {"independent_groups": 0, "claims": 0, "verified_claims": 0}
        none = score.compute(self.cand(), {}, ev)
        hits = {"hits": {"loc": {"total": 50}, "chronicling_america": {"total": 400}, "internet_archive": {"total": 9}, "nasa_images": {"total": 0},
                         "crossref": {"total": 3}}}
        some = score.compute(self.cand(), hits, ev)
        self.assertGreater(some["criteria"]["evidence_quality"]["value"], none["criteria"]["evidence_quality"]["value"])
        self.assertLessEqual(some["criteria"]["evidence_quality"]["value"], 60)             # unresearched lead is capped
        self.assertGreater(some["criteria"]["visual_potential"]["value"], none["criteria"]["visual_potential"]["value"])

    def test_researched_evidence_can_reach_100(self):
        d = score.compute(self.cand(), {}, {"independent_groups": 3, "claims": 4, "verified_claims": 4})
        self.assertEqual(d["criteria"]["evidence_quality"]["value"], 90)

    def test_reject_flags(self):
        ev = {"independent_groups": 0, "claims": 0, "verified_claims": 0}
        g = score.compute(self.cand(summary="He was tortured and mutilated."), {}, ev)
        self.assertTrue(any(f.startswith("gratuitously_graphic") for f in g["reject_flags"]))
        zero = {"hits": {k: {"total": 0} for k in ("loc", "chronicling_america", "internet_archive", "nasa_images", "crossref")}}
        p = score.compute(self.cand(), zero, ev)
        self.assertTrue(any(f.startswith("poorly_sourced") for f in p["reject_flags"]))
        d = score.compute(self.cand(), {}, ev, near_duplicate=True)
        self.assertTrue(any(f.startswith("duplicate") for f in d["reject_flags"]))
        self.assertEqual(score.compute(self.cand(), {}, ev)["reject_flags"], [])

    def test_score_all_stores_detail_rejects_and_keeps_overrides(self):
        con = rdb.connect()
        now = common.now()
        for i, (t, summ) in enumerate([("Good story", "A polar expedition that vanished."), ("Horrific account", "Torture and mutilation described.")]):
            con.execute("INSERT INTO rsc_candidates(id,title,category,year,summary,sitelinks,status,created,updated) VALUES(?,?,?,?,?,?,'lead',?,?)",
                        (f"c{i}", t, "lost-expeditions", 1900, summ, 12, now, now))
        out = score.score_all(con=con)
        self.assertEqual(out["scored"], 2)
        good = con.execute("SELECT * FROM rsc_candidates WHERE id='c0'").fetchone()
        bad = con.execute("SELECT * FROM rsc_candidates WHERE id='c1'").fetchone()
        self.assertEqual(bad["status"], "rejected")
        self.assertTrue(bad["notes"].startswith("auto:"))
        d = json.loads(good["score_detail"])
        self.assertEqual((d["label"], d["model_score"], d["owner_score"]), ("heuristic", None, None))
        self.assertEqual(good["score"], d["heuristic_total"])
        self.assertEqual(score.set_override("c0", owner_score=88, con=con), 88)
        score.score_all(con=con)
        self.assertEqual(con.execute("SELECT score FROM rsc_candidates WHERE id='c0'").fetchone()[0], 88)       # override survives re-scoring
        con.execute("UPDATE rsc_candidates SET summary='A polar expedition.' WHERE id='c1'")
        self.assertEqual(score.score_all(con=con)["restored"], 1)                                              # auto-reject lifts when flag clears
        self.assertEqual(con.execute("SELECT status FROM rsc_candidates WHERE id='c1'").fetchone()[0], "lead")

    def test_near_duplicate_flagged(self):
        con = rdb.connect()
        now = common.now()
        for i, t in enumerate(["The Franklin Lost Expedition", "Franklin Lost Expedition"]):
            con.execute("INSERT INTO rsc_candidates(id,title,category,year,status,created,updated) VALUES(?,?,?,?,'lead',?,?)",
                        (f"d{i}", t, "lost-expeditions", 1845, f"2026-01-0{i + 1}", now))
        score.score_all(con=con)
        self.assertEqual(con.execute("SELECT status FROM rsc_candidates WHERE id='d0'").fetchone()[0], "lead")
        self.assertEqual(con.execute("SELECT status FROM rsc_candidates WHERE id='d1'").fetchone()[0], "rejected")


class Cli(ResearchCase):
    def run_cli(self, *argv):
        from pipelines.research.__main__ import main
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(list(argv))
        self.assertEqual(rc, 0)
        return buf.getvalue()

    def test_status_discover_score(self):
        self.route({"query.wikidata.org": sparql(ROWS)})
        out = json.loads(self.run_cli("discover", "--category", "prison-escapes", "--limit", "2"))
        self.assertEqual(out["added"], 2)
        self.run_cli("score")
        from pipelines.research.status import status
        st = status()
        self.assertEqual(st["candidates"], {"value": 2, "source": "measured", "note": "rsc_candidates"})
        self.assertEqual(st["scored"]["value"], 2)
        self.assertEqual(len(st["by_category"]["value"]), 30)
        self.assertEqual(st["sources"]["reddit"], "unavailable: needs API access")
        self.assertIn("unavailable", json.loads(self.run_cli("sources"))["reddit"])


if __name__ == "__main__":
    unittest.main()
