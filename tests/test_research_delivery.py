"""Research delivery through growth packaging: sources, verification report, media licences, Instagram Reels, recreation label."""
from __future__ import annotations

import json
import unittest

from pipelines import common
from pipelines.growth import db as gdb, packaging
from pipelines.research import delivery, script, verify
from tests.test_growth_kit import HAVE_FFMPEG, GrowthCase, make_video
from tests.test_research_verify import dossier
from tests.test_research_verify import beats as raw_beats


def prepare(case):
    f = case.tmp / "d.json"
    f.write_text(json.dumps(dossier()))
    verify.import_dossier(f)
    from pipelines.research import db as rdb
    con = rdb.connect()
    ids = {c["text"]: c["id"] for c in con.execute("SELECT * FROM rsc_claims")}
    m = {1: ids["The relay ran 674 miles."], 5: ids["A driver reported seeing lights."], 9: ids["Some believe the sled was cursed."]}
    b = raw_beats()
    for x in b:
        x["claim_ids"] = [m[c] for c in x["claim_ids"]]
    script.store("t-1925", b, con=con)
    con.close()
    return b


class Migration(GrowthCase):
    def test_old_check_constraint_is_widened_in_place(self):
        con = common.db()
        con.execute("CREATE TABLE grw_packages(item_id TEXT NOT NULL, version INTEGER NOT NULL, platform TEXT NOT NULL "
                    "CHECK(platform IN ('youtube_shorts','tiktok','youtube_long')), title TEXT, PRIMARY KEY(item_id, version, platform))")
        con.execute("INSERT INTO grw_packages VALUES('a',1,'tiktok','kept')")
        self.assertTrue(gdb.widen_platform_check(con, "grw_packages"))
        con.execute("INSERT INTO grw_packages VALUES('a',1,'instagram_reels','new')")
        self.assertEqual(con.execute("SELECT COUNT(*) FROM grw_packages").fetchone()[0], 2)
        self.assertFalse(gdb.widen_platform_check(con, "grw_packages"))
        con.close()

    def test_fresh_tables_accept_instagram(self):
        con = gdb.connect()
        con.execute("INSERT INTO grw_packages(item_id,version,platform,title,description,created) VALUES('a',1,'instagram_reels','t','d','now')")
        from pipelines.ops import db as odb
        odb.init_db().close()


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg not installed")
class Packaging(GrowthCase):
    def test_true_story_package_carries_research_delivery(self):
        b = prepare(self)
        spec = delivery.package_spec("t-1925")
        v = make_video(self.tmp / "short.mp4", seconds=4)
        self.passed_inspection(v)
        res = packaging.build("t-1925", v, spec)
        self.assertEqual(set(res["platforms"]), {"youtube_shorts", "tiktok", "instagram_reels"})
        con = gdb.connect()
        rows = {r["platform"]: r for r in con.execute("SELECT * FROM grw_packages WHERE item_id='t-1925'")}
        for p, r in rows.items():
            md = json.loads(r["metadata"])
            self.assertTrue(md["sources"] and md["sources"][0].startswith("Source"), p)
            self.assertTrue(md["verification_report"].endswith("t-1925.md"))
            self.assertTrue(md["contains_ai_recreations"])
            self.assertEqual(sum(1 for x in md["media_licences"] if x["ai_generated"]), 2)
            self.assertIn("Sources:", r["description"])
            self.assertIn("Contains AI-generated recreations.", r["description"])
            self.assertIn(packaging.DISCLOSURE_TEXT, r["description"])
            ck = json.loads(r["checks"])
            self.assertTrue(ck["sources_listed"]["ok"] and ck["verification_report"]["ok"] and ck["recreation_disclosed"]["ok"], (p, ck))
            self.assertTrue(ck["ok"], (p, ck))
        ig = rows["instagram_reels"]
        self.assertLessEqual(len(ig["description"]), 2200)
        self.assertLessEqual(len(json.loads(ig["hashtags"])), 5)
        self.assertIn("Assumption", json.dumps(json.loads(ig["metadata"])["ai_disclosure"]))
        self.assertIn("#truestory", json.loads(rows["tiktok"]["hashtags"]))

    def test_no_recreation_means_no_label_and_plain_story_has_no_instagram(self):
        b = prepare(self)
        for x in b:
            x["recreation"] = False
            x["visual"] = "map"
        script.store("t-1925", b)
        spec = delivery.package_spec("t-1925")
        self.assertFalse(spec["research"]["has_recreation"])
        v = make_video(self.tmp / "short.mp4", seconds=4)
        self.passed_inspection(v)
        res = packaging.build("t-1925", v, spec)
        con = gdb.connect()
        d = con.execute("SELECT description FROM grw_packages WHERE item_id='t-1925' AND platform='tiktok'").fetchone()[0]
        self.assertNotIn("recreations", d)
        from tests.test_growth_kit import SPEC
        res2 = packaging.build("test-knocks", v, SPEC)
        self.assertEqual(set(res2["platforms"]), {"youtube_shorts", "tiktok"})

    def test_inbox_accepts_an_instagram_link(self):
        from pipelines.ops import inbox
        self.assertIn("instagram_reels", inbox.PLATFORMS)
        self.assertTrue(inbox.URL_RULES["instagram_reels"].match("www.instagram.com"))
        self.assertFalse(inbox.URL_RULES["instagram_reels"].match("evil.com"))


if __name__ == "__main__":
    unittest.main()
