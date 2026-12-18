"""Performance view: owner-entered stats keep NULL as unknown; read-only YouTube Analytics is reported 'not connected'."""
from __future__ import annotations

import sqlite3
import unittest

from pipelines.growth import performance
from tests.test_growth_kit import GrowthCase


class Performance(GrowthCase):
    def test_null_stays_unknown_and_age_is_measured(self):
        from pipelines.ops import inbox
        inbox.publish("a", "tiktok", "https://www.tiktok.com/@x/video/123", "2026-12-10T18:00:00+00:00", actor="owner")
        inbox.add_stats("a", "tiktok", {"views": "1200", "likes": "80"}, "2026-12-12T18:00:00+00:00", actor="owner")
        res = performance.ingest()
        self.assertEqual(res["owner_entered"], 1)
        self.assertEqual(res["youtube_analytics"], "not connected")
        rows = performance.view("a")
        self.assertEqual(len(rows), 1)
        r = rows[0]
        self.assertEqual(r["views"]["value"], 1200)
        self.assertIsNone(r["comments"]["value"])                 # blank stays unknown, never 0
        self.assertEqual(r["comments"]["source"], "unavailable")
        self.assertIsNone(r["engagement_rate"]["value"])          # needs likes, comments and shares
        self.assertEqual(r["age_hours"], 48.0)
        self.assertEqual(r["source"], "owner-entered")

    def test_youtube_analytics_rows_are_read_only_and_matched_by_url(self):
        from pipelines.ops import inbox
        import os
        db = self.tmp / "analytics.db"
        c = sqlite3.connect(db)
        c.executescript("create table metrics(video_id text, source text, period text, views int, avg_view_s real, avg_view_pct real, "
                        "likes int, comments int, shares int, subs int, impressions int, ctr real, fetched_at text);")
        c.execute("insert into metrics values('abcdefghijk','yt-api','p',500,20.0,0.55,10,2,1,3,NULL,NULL,'2026-12-15T00:00:00')")
        c.execute("insert into metrics values('zzzzzzzzzzz','yt-api','p',9,1.0,0.1,0,0,0,0,NULL,NULL,'2026-12-15T00:00:00')")
        c.commit(); c.close()
        os.environ["LOTUS_ANALYTICS_DB"] = str(db)
        inbox.publish("b", "youtube_shorts", "https://www.youtube.com/shorts/abcdefghijk", "2026-12-12T00:00:00+00:00", actor="owner")
        res = performance.ingest()
        self.assertEqual((res["yt_api"], res["yt_unmatched"]), (1, 1))
        r = performance.view("b")[0]
        self.assertEqual(r["source"], "yt-api")
        self.assertAlmostEqual(r["avg_percent_viewed"]["value"], 55.0)
        self.assertAlmostEqual(r["engagement_rate"]["value"], 13 / 500)
        self.assertIsNone(r["saves"]["value"])


if __name__ == "__main__":
    unittest.main()
