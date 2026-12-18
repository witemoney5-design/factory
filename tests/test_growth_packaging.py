"""Packaging text rules (limits, grounding, clickbait, stuffing, hashtags, pinned comment) and posting-time basis."""
from __future__ import annotations

import datetime as dt
import glob
import unittest

from pipelines import common
from pipelines.growth import db as gdb, packaging as P, stories as S, timing
from tests.test_growth_kit import SPEC, GrowthCase


class TextRules(unittest.TestCase):
    def test_every_story_gets_grounded_titles_and_valid_text(self):
        files = sorted(glob.glob(str(S.STORIES / "*.json")))
        self.assertTrue(files)
        for f in files:
            spec = S.load(f)
            for p in ("youtube_shorts", "tiktok", "youtube_long"):
                cands = P.title_candidates(spec, p)
                good = [c for c in cands if P.text_checks(c, spec, kind="title", limit=P.LIMITS[p]["title"])["ok"]]
                self.assertGreaterEqual(len(good), 2, (spec["id"], p, cands))
                tags = P.hashtags(spec, p)
                self.assertTrue(P.hashtag_checks(tags, spec, p)["ok"], (spec["id"], tags))
                self.assertLessEqual(len(tags), P.HASHTAG_CAP[p])
                d = P.description(spec, p, tags, duration=50, tl=None)
                self.assertLessEqual(len(d), P.LIMITS[p]["description"])
                self.assertIn(P.DISCLOSURE_TEXT, d)
                self.assertTrue(P.text_checks(d, spec, kind="description")["ok"], (spec["id"], p))
                self.assertTrue(P.text_checks(P.pinned_comment(spec), spec, kind="pinned")["ok"])

    def test_clickbait_ungrounded_reality_claims_and_caps_are_refused(self):
        for bad in ("You Won't Believe This Ghost", "Shocking murder in the flat", "THE TRUE STORY of Three Slow Knocks",
                    "Three Slow Knocks!!", "Three Knocks Knocks Knocks"):
            self.assertFalse(P.text_checks(bad, SPEC, kind="title", limit=100)["ok"], bad)
        self.assertEqual(P.ungrounded("At 2:40, something knocks on Ren's wall", SPEC), [])
        self.assertIn("murder", P.ungrounded("Ren's wall murder", SPEC))

    def test_limits(self):
        long = "Three Slow Knocks " * 8
        r = P.text_checks(long.strip(), SPEC, kind="title", limit=100)
        self.assertFalse(r["ok"])
        self.assertTrue(any("characters > 100" in f for f in r["failures"]))
        self.assertFalse(P.text_checks("a <b> tag", SPEC, kind="description", limit=5000)["ok"])

    def test_hashtags_reject_generic_and_irrelevant(self):
        self.assertFalse(P.hashtag_checks(["#horror", "#fyp"], SPEC, "tiktok")["ok"])
        self.assertFalse(P.hashtag_checks(["#horror", "#cooking"], SPEC, "tiktok")["ok"])
        self.assertFalse(P.hashtag_checks(["#horror", "#horrorstory", "#shortstory", "#animation"], SPEC, "youtube_shorts")["ok"])

    def test_engagement_bait_refused_in_pinned_comment(self):
        self.assertFalse(P.text_checks("Like and subscribe for part 2", SPEC, kind="pinned")["ok"])

    def test_series_label_and_next_episode(self):
        spec = S.load("series-embers-02")
        self.assertEqual(S.series_label(spec), "Embers, Episode 2")
        self.assertEqual(S.next_episode(spec), (3, "What the Eye Sees"))
        self.assertIn("Episode 3, What the Eye Sees", P.pinned_comment(spec))
        self.assertIn("#embers", P.hashtags(spec, "tiktok"))

    def test_first_sentence_keeps_abbreviations(self):
        self.assertEqual(S.first_sentence("Every Sunday at six, Mrs. Ota calls her son. He hasn't answered."),
                         "Every Sunday at six, Mrs. Ota calls her son.")


class PostingTime(GrowthCase):
    def _pub(self, con, item, when, views):
        con.execute("INSERT INTO ops_publications(item_id,platform,url,published_at,actor,ts) VALUES(?,?,?,?,?,?)",
                    (item, "tiktok", f"https://www.tiktok.com/@x/video/{item}", when.isoformat(), "owner", common.now()))
        con.execute("INSERT INTO ops_manual_stats(item_id,platform,observed_at,views,actor,ts) VALUES(?,?,?,?,?,?)",
                    (item, "tiktok", (when + dt.timedelta(hours=72)).isoformat(), views, "owner", common.now()))

    def test_assumption_before_data_then_owner_stats_with_sample_size(self):
        con = gdb.connect()
        now = dt.datetime(2026, 12, 18, 10, 0, tzinfo=dt.timezone.utc)
        r = timing.recommend("tiktok", con, now=now)
        self.assertEqual(r["mode"], "assumption")
        self.assertTrue(r["recommendation_basis"].startswith("Assumption"))
        self.assertIn("0 publication", r["recommendation_basis"])
        base = dt.datetime(2026, 11, 2, tzinfo=dt.timezone.utc)   # a Monday
        for k, (hour, views) in enumerate([(9, 100), (9, 120), (9, 80), (20, 900), (20, 1100), (20, 1000)]):
            self._pub(con, f"i{k}", base + dt.timedelta(days=7 * k, hours=hour), views)
        # NULL views are unknown: they must not count as data
        con.execute("INSERT INTO ops_publications(item_id,platform,url,published_at,actor,ts) VALUES('nul','tiktok','https://www.tiktok.com/@x/video/1',?, 'owner', ?)",
                    (base.isoformat(), common.now()))
        con.execute("INSERT INTO ops_manual_stats(item_id,platform,observed_at,views,likes,actor,ts) VALUES('nul','tiktok',?,NULL,5,'owner',?)",
                    ((base + dt.timedelta(days=5)).isoformat(), common.now()))
        r = timing.recommend("tiktok", con, now=now)
        con.close()
        self.assertEqual(r["mode"], "owner_stats")
        self.assertIn("Mon 20:00", r["recommendation_basis"])
        self.assertIn("n=3", r["recommendation_basis"])
        self.assertIn("across 6 publications", r["recommendation_basis"])
        self.assertTrue(r["recommended_time"].startswith("Mon 2026-12-21 20:00"))

    def test_slots_already_recommended_are_skipped(self):
        con = gdb.connect()
        now = dt.datetime(2026, 12, 18, 10, 0, tzinfo=dt.timezone.utc)
        a = timing.recommend("youtube_shorts", con, now=now)
        b = timing.recommend("youtube_shorts", con, now=now, taken={a["slot_iso"]})
        con.close()
        self.assertNotEqual(a["slot_iso"], b["slot_iso"])


if __name__ == "__main__":
    unittest.main()
