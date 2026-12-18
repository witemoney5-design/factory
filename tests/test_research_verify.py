"""Verification rule, report, dossier import, script validation, delivery spec."""
from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from pipelines import common
from pipelines.research import db as rdb, delivery, script, verify
from tests.test_research_kit import ResearchCase

PILOT = Path(__file__).resolve().parent.parent / "data" / "research" / "pilot"


def S(i, kind="primary", group=None, cred="high", notes=None, licence="none (text cited, no media used)", excerpt=None):
    return {"id": i, "url": f"https://example.org/{i}", "title": f"Source {i}", "publisher": f"Pub {i}", "published": "1925-02-01", "kind": kind,
            "independence_group": group or f"g{i}", "credibility": cred, "licence": licence, "notes": notes, **({"excerpt": excerpt} if excerpt else {})}


def dossier():
    return {
        "candidate": {"id": "t-1925", "title": "Test Run", "category": "Real-life heroes", "year": 1925, "place": "Nome", "summary": "Relay. It worked."},
        "sources": [S(1, excerpt='The driver wrote: "the wind was a wall of knives" in his log.'), S(2, "secondary", cred="high"), S(3, "tertiary", "wiki", "medium"),
                    S(4, "secondary", "g2", "medium", licence="CC BY 4.0"), S(5, "primary", "g5", "high", notes="contradicts claim 6")],
        "claims": [
            {"id": 1, "text": "The relay ran 674 miles.", "claim_type": "fact", "source_ids": [1, 2]},
            {"id": 2, "text": "Only one source says the dog led.", "claim_type": "fact", "source_ids": [1]},
            {"id": 3, "text": "Wikipedia says the date.", "claim_type": "fact", "source_ids": [3]},
            {"id": 4, "text": "Same publisher twice.", "claim_type": "fact", "source_ids": [2, 4]},
            {"id": 5, "text": "A driver reported seeing lights.", "claim_type": "eyewitness", "source_ids": [1, 2]},
            {"id": 6, "text": "The death toll was exact.", "claim_type": "fact", "source_ids": [1, 5]},
            {"id": 7, "text": "No source at all.", "claim_type": "fact", "source_ids": []},
            {"id": 8, "text": "Reviewer says false.", "claim_type": "fact", "status": "false", "source_ids": [1, 2]},
            {"id": 9, "text": "Some believe the sled was cursed.", "claim_type": "folklore", "source_ids": [1, 2]},
        ],
    }


def beats(**over):
    b = [
        {"t0": 0, "t1": 3, "purpose": "hook", "text": "Six hundred miles. One night.", "claim_ids": [1], "visual": "dark trail", "recreation": False},
        {"t0": 3, "t1": 10, "purpose": "setting", "text": "Nome, Alaska, in nineteen twenty-five, waited on a relay of dog sleds.", "claim_ids": [1],
         "visual": "AI recreation of a street in winter", "recreation": True},
        {"t0": 10, "t1": 35, "purpose": "tension", "text": "One driver reported seeing lights on the ice. " + "The trail ran on through the night. " * 4,
         "claim_ids": [5], "visual": "map", "recreation": False},
        {"t0": 35, "t1": 50, "purpose": "extraordinary", "text": "The package arrived intact, the archive says, after the last leg in the dark.", "claim_ids": [1],
         "visual": "AI recreation of the last leg", "recreation": True},
        {"t0": 50, "t1": 60, "purpose": "outcome", "text": "Locals say the sled was cursed. The story outlived every driver.", "claim_ids": [9],
         "visual": "archive page", "recreation": False},
    ]
    for k, v in over.items():
        i, field = k.split("_", 1)
        b[int(i)][field] = v
    return b


class Rule(ResearchCase):
    def setUp(self):
        super().setUp()
        self.f = self.tmp / "d.json"
        self.f.write_text(json.dumps(dossier()))
        self.res = verify.import_dossier(self.f)
        self.con = rdb.connect()
        self.cl = {r["text"]: dict(r) for r in self.con.execute("SELECT * FROM rsc_claims")}

    def st(self, text):
        return self.cl[text]["status"]

    def test_statuses(self):
        self.assertEqual(self.st("The relay ran 674 miles."), "verified")
        self.assertEqual(self.st("Only one source says the dog led."), "single_source")
        self.assertEqual(self.st("Wikipedia says the date."), "unverified")                 # tertiary never counts
        self.assertEqual(self.st("Same publisher twice."), "single_source")                 # sources 2 and 4 share an independence group
        self.assertEqual(self.st("A driver reported seeing lights."), "verified")
        self.assertEqual(self.st("The death toll was exact."), "disputed")                  # source 5 contradicts
        self.assertEqual(self.st("No source at all."), "unverified")
        self.assertEqual(self.st("Reviewer says false."), "false")                           # reviewer decision survives
        self.assertEqual(self.res["status"], "disputed_core")

    def test_two_secondary_without_strong_source_is_single_source(self):
        con = self.con
        con.execute("UPDATE rsc_sources SET credibility='medium' WHERE url LIKE '%/2'")
        r = verify.verify_candidate("t-1925", con=con)
        row = con.execute("SELECT status FROM rsc_claims WHERE text='The relay ran 674 miles.'").fetchone()
        self.assertEqual(row[0], "verified")        # source 1 is primary: still strong
        con.execute("UPDATE rsc_sources SET kind='secondary', credibility='medium' WHERE url LIKE '%/1'")
        verify.verify_candidate("t-1925", con=con)
        row = con.execute("SELECT status FROM rsc_claims WHERE text='The relay ran 674 miles.'").fetchone()
        self.assertEqual(row[0], "single_source")

    def test_candidate_verified_when_all_facts_verified(self):
        d = dossier()
        d["claims"] = [c for c in d["claims"] if c["id"] in (1, 5, 9)]
        self.f.write_text(json.dumps(d))
        self.assertEqual(verify.import_dossier(self.f)["status"], "verified")

    def test_import_is_idempotent_and_rejects_bad_input(self):
        verify.import_dossier(self.f)
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM rsc_claims").fetchone()[0], 9)
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM rsc_sources").fetchone()[0], 5)
        bad = dossier()
        bad["claims"][0]["source_ids"] = [99]
        self.f.write_text(json.dumps(bad))
        with self.assertRaises(ValueError):
            verify.import_dossier(self.f)
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM rsc_claims").fetchone()[0], 9)     # rolled back

    def test_report_sections(self):
        p = verify.report("t-1925", con=self.con)
        t = Path(p).read_text()
        for h in ("## Verified facts", "## Eyewitness accounts", "## Folklore", "## Disputed", "## Sources"):
            self.assertIn(h, t)
        self.assertIn("[verified] The relay ran 674 miles. (S", t)
        self.assertIn("Tertiary sources", t)
        self.assertNotIn("## Theories", t)
        self.assertIn("CC BY 4.0", t)


class Script(ResearchCase):
    def setUp(self):
        super().setUp()
        f = self.tmp / "d.json"
        f.write_text(json.dumps(dossier()))
        verify.import_dossier(f)
        self.con = rdb.connect()
        self.claims = script._claims(self.con, "t-1925")
        self.ids = {c["text"]: i for i, c in self.claims.items()}
        self.ex = rdb.features(self.con, "t-1925")["excerpts"]

    def beats(self, **over):
        b = beats(**over)
        m = {1: self.ids["The relay ran 674 miles."], 5: self.ids["A driver reported seeing lights."], 9: self.ids["Some believe the sled was cursed."]}
        for x in b:
            x["claim_ids"] = [m[c] for c in x["claim_ids"]]
        return b

    def check(self, b):
        return script.validate(b, self.claims, self.ex)

    def test_good_script_passes(self):
        r = self.check(self.beats())
        self.assertTrue(r["ok"], r["problems"])
        self.assertTrue(r["has_recreation"])
        self.assertLessEqual(r["est_seconds"], 60)

    def test_words_per_second(self):
        long = self.beats()
        long[0]["text"] = "One two three four five six seven eight nine ten eleven twelve."
        r = self.check(long)
        self.assertTrue(any("12 words" in p for p in r["problems"]))
        self.assertEqual(script.WPS, 2.5)

    def test_every_beat_cites_claims(self):
        b = self.beats()
        b[1]["claim_ids"] = []
        self.assertTrue(any("cites no claim ids" in p for p in self.check(b)["problems"]))
        b[1]["claim_ids"] = [999]
        self.assertTrue(any("does not exist" in p for p in self.check(b)["problems"]))

    def test_blocks_unverified_false_and_disputed_as_fact(self):
        for text, frag in (("No source at all.", "unverified"), ("Reviewer says false.", "marked false")):
            b = self.beats()
            b[2]["claim_ids"].append(self.ids[text])
            self.assertTrue(any(frag in p for p in self.check(b)["problems"]), text)
        b = self.beats()
        b[2]["claim_ids"].append(self.ids["The death toll was exact."])
        self.assertTrue(any("disputed" in p for p in self.check(b)["problems"]))
        b[2]["text"] += " The toll is disputed by the state archive."
        self.assertFalse(any("is disputed" in p for p in self.check(b)["problems"]))

    def test_single_source_needs_attribution_and_types_need_phrasing(self):
        b = self.beats()
        b[3]["claim_ids"] = [self.ids["Only one source says the dog led."]]
        b[3]["text"] = "The dog led the team."
        self.assertTrue(any("single source" in p for p in self.check(b)["problems"]))
        b[3]["text"] = "According to the log, the dog led the team."
        self.assertFalse(any("single source" in p for p in self.check(b)["problems"]))
        b = self.beats()
        b[4]["text"] = "The sled was cursed."
        self.assertTrue(any("folklore" in p for p in self.check(b)["problems"]))

    def test_hook_must_be_verified_fact_and_no_greeting(self):
        b = self.beats()
        b[0]["claim_ids"] = [self.ids["A driver reported seeing lights."]]
        self.assertTrue(any("hook must rest" in p for p in self.check(b)["problems"]))
        b = self.beats()
        b[0]["text"] = "Hello friends."
        self.assertTrue(any("greeting" in p for p in self.check(b)["problems"]))

    def test_invented_quotes_blocked_real_quotes_allowed(self):
        b = self.beats()
        b[2]["text"] = 'The driver wrote that "the wind was a wall of knives" reported seeing lights.'
        self.assertFalse(any("quote" in p for p in self.check(b)["problems"]))
        b[2]["text"] = 'He said "we will never stop for anything" and reported seeing lights.'
        self.assertTrue(any("invented quote" in p for p in self.check(b)["problems"]))

    def test_recreation_marks(self):
        b = self.beats()
        b[1]["visual"] = "archival footage of the street"
        self.assertTrue(any("authentic footage" in p for p in self.check(b)["problems"]))
        b = self.beats()
        b[0]["visual"] = "AI-generated sled"
        self.assertTrue(any("recreation is false" in p for p in self.check(b)["problems"]))
        b = self.beats()
        b[0]["recreation"] = "yes"
        self.assertTrue(any("true or false" in p for p in self.check(b)["problems"]))

    def test_structure(self):
        b = self.beats()
        b[2]["t0"] = 12
        self.assertTrue(any("gap or overlap" in p for p in self.check(b)["problems"]))
        b = self.beats()[:4]
        self.assertFalse(self.check(b)["ok"])
        b = self.beats()
        b[4]["purpose"] = "open question"                      # alias of outcome
        self.assertTrue(self.check(b)["ok"])
        self.assertEqual(script.windows_for(120)["tension"], (20.0, 70.0))

    def test_store_gate_and_delivery(self):
        res = script.store("t-1925", self.beats(), con=self.con)
        self.assertEqual(res["version"], 1)
        self.assertTrue(verify.gate("t-1925", con=self.con)["ok"])
        bad = self.beats()
        bad[2]["claim_ids"].append(self.ids["No source at all."])
        script.store("t-1925", bad, con=self.con)
        g = verify.gate("t-1925", con=self.con)
        self.assertFalse(g["ok"])
        self.assertEqual(g["version"], 2)
        self.con.close()
        with self.assertRaises(ValueError):
            delivery.package_spec("t-1925")
        spec = delivery.package_spec("t-1925", version=1)
        self.assertEqual(spec["genre"], "true-story")
        r = spec["research"]
        self.assertTrue(r["has_recreation"])
        self.assertTrue(Path(r["verification_report"]).exists())
        self.assertTrue(spec["sources"] and spec["sources"][0].startswith("Source"))
        lic = r["media_licences"]
        self.assertEqual(sum(1 for x in lic if x["ai_generated"]), 2)
        self.assertTrue(all("ai_generated" in x for x in lic))
        self.assertTrue(Path(r["licences_file"]).exists())


@unittest.skipUnless(PILOT.exists(), "pilot dossiers not present")
class Pilot(ResearchCase):
    def test_pilot_dossiers_import_with_real_sources(self):
        files = sorted(PILOT.glob("*.json"))
        self.assertGreaterEqual(len(files), 1)
        for f in files:
            res = verify.import_dossier(f)
            self.assertGreater(res["n_claims"], 5)
            self.assertIn(res["status"], ("researching", "verified", "disputed_core"))
            t = Path(verify.report(res["candidate"])).read_text()
            self.assertIn("## Sources", t)


if __name__ == "__main__":
    unittest.main()
