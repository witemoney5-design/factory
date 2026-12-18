"""End to end with the T-055 Content Inbox: grw_packages rows, the inspection gate, reserve levels, published state."""
from __future__ import annotations

import json
import unittest

from pipelines import common
from pipelines.growth import db as gdb, feed, packaging, status
from tests.test_growth_kit import HAVE_FFMPEG, SPEC, GrowthCase, make_video

CONTRACT_COLUMNS = ["item_id", "version", "platform", "video_path", "thumbnail_path", "title", "title_alternatives", "description",
                    "hashtags", "pinned_comment", "recommended_time", "recommendation_basis", "metadata", "checks", "created"]


def fake_package(con, item_id, ok=True, platform="youtube_shorts"):
    con.execute("INSERT INTO grw_packages(item_id, version, platform, video_path, thumbnail_path, title, title_alternatives, description, "
                "hashtags, pinned_comment, recommended_time, recommendation_basis, metadata, checks, created) "
                "VALUES(?,1,?,NULL,NULL,'T','[]','D','[]','P','Fri 18:00','Assumption','{}',?,?)",
                (item_id, platform, json.dumps({"ok": ok}), common.now()))


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg not installed")
class InboxEndToEnd(GrowthCase):
    def test_package_shows_in_the_content_inbox(self):
        v = make_video(self.tmp / "short.mp4", seconds=4)
        self.passed_inspection(v)
        res = packaging.build("test-knocks", v, SPEC)
        self.assertEqual(set(res["platforms"]), {"youtube_shorts", "tiktok"})
        con = gdb.connect()
        cols = [r[1] for r in con.execute("PRAGMA table_info(grw_packages)")]
        self.assertEqual(cols, CONTRACT_COLUMNS)
        con.close()
        from pipelines.ops import dashboard, inbox
        data = inbox.items()
        it = next(i for i in data["items"] if i["item_id"] == "test-knocks")
        self.assertTrue(it["ready"])
        for p, pkg in it["packages"].items():
            self.assertEqual(pkg["title"], "Three Slow Knocks")
            self.assertGreaterEqual(len(pkg["title_alternatives"]), 2)
            self.assertTrue(pkg["hashtags"] and all(t.startswith("#") for t in pkg["hashtags"]))
            self.assertTrue(pkg["recommendation_basis"].startswith("Assumption"))
            self.assertTrue(pkg["checks"]["ok"])
            self.assertIn("ai_disclosure", pkg["metadata"])
            self.assertIsNotNone(inbox.safe_media_path(pkg["video_path"]), "inbox must be allowed to serve the video")
            self.assertIsNotNone(inbox.safe_media_path(pkg["thumbnail_path"]), "inbox must be allowed to serve the thumbnail")
        html = dashboard.inbox_body("csrf")
        self.assertIn("Three Slow Knocks", html)
        self.assertIn("Download thumbnail", html)
        f = feed.inbox()
        self.assertTrue(f["items"][0]["ready"])

    def test_failed_inspection_is_not_packaged_unless_marked_not_ready(self):
        v = make_video(self.tmp / "short.mp4", seconds=4)
        bad = {"ok": False, "failures": ["integrated loudness -22 LUFS"], "source": "test"}
        with self.assertRaises(packaging.NotReady):
            packaging.build("test-knocks", v, SPEC, inspection=bad)
        con = gdb.connect()
        self.assertEqual(con.execute("SELECT COUNT(*) FROM grw_packages").fetchone()[0], 0)
        con.close()
        packaging.build("test-knocks", v, SPEC, inspection=bad, allow_not_ready=True)
        f = feed.inbox()
        self.assertFalse(f["items"][0]["ready"])
        self.assertIn("NOT READY", f["items"][0]["status"])
        self.assertEqual(f["reserve"]["ready_unpublished"]["value"], 0)

    def test_horizontal_long_video_gets_youtube_long_layout(self):
        v = make_video(self.tmp / "long.mp4", w=640, h=360, seconds=4)
        self.passed_inspection(v)
        res = packaging.build("test-long", v, SPEC)
        self.assertIn("youtube_long", res["platforms"])
        self.assertTrue(res["thumbnails"]["long"].endswith("youtube-1280x720.jpg"))


class Reserve(GrowthCase):
    def test_levels_follow_cadence_setting(self):
        con = gdb.connect()
        for k in range(7):
            fake_package(con, f"item{k}")
        fake_package(con, "broken", ok=False)
        con.close()
        self.assertIsNone(feed.inbox()["reserve"]["level"])            # cadence unset -> unknown, not invented
        for cad, lvl, days in ((1, "GREEN", 7.0), (2, "YELLOW", 3.5), (3, "RED", 2.3)):
            common.update_settings({"cadence_videos_per_day": cad}, actor="owner")
            r = feed.inbox()["reserve"]
            self.assertEqual((r["level"], r["days"]["value"]), (lvl, days))
        self.assertEqual(r["production_priority"], "high")

    def test_published_items_leave_the_reserve(self):
        from pipelines.ops import inbox
        con = gdb.connect()
        fake_package(con, "a")
        fake_package(con, "b")
        con.close()
        common.update_settings({"cadence_videos_per_day": 1}, actor="owner")
        inbox.publish("a", "youtube_shorts", "https://www.youtube.com/shorts/abcdefghijk", actor="owner")
        f = feed.inbox()
        self.assertEqual(f["reserve"]["ready_unpublished"]["value"], 1)
        a = next(i for i in f["items"] if i["item_id"] == "a")
        self.assertEqual(a["published_on"], ["youtube_shorts"])
        self.assertTrue(a["published_all"])
        s = status.status()
        self.assertEqual(s["youtube_analytics"], "not connected")
        self.assertIn("never uploads", s["publishing_mode"])


if __name__ == "__main__":
    unittest.main()
