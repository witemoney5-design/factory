"""Request consumer: regenerate package / thumbnail update ops_requests.status; revisions wait for an engine handler."""
from __future__ import annotations

import unittest

from pipelines.growth import db as gdb, requests as rq
from tests.test_growth_kit import HAVE_FFMPEG, SPEC, GrowthCase, make_video


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg not installed")
class Requests(GrowthCase):
    def _status(self, rid):
        con = gdb.connect()
        s = con.execute("SELECT status FROM ops_requests WHERE id=?", (rid,)).fetchone()[0]
        con.close()
        return s

    def test_regenerate_package_thumbnail_and_revision(self):
        from pipelines.growth import packaging
        from pipelines.ops import inbox
        v = make_video(self.tmp / "short.mp4", seconds=4)
        self.passed_inspection(v)
        packaging.build("test-knocks", v, SPEC)
        con = gdb.connect()
        v1 = gdb.latest_packages(con)["test-knocks"]["youtube_shorts"]
        con.close()

        r1 = inbox.request("test-knocks", "regenerate_package", actor="owner")
        r2 = inbox.request("test-knocks", "regenerate_thumbnail", actor="owner")
        r3 = inbox.request("test-knocks", "revise_video", "the hook is too slow", actor="owner")
        r4 = inbox.request("no-such-item", "regenerate_package", actor="owner")
        out = {r["id"]: r for r in rq.process()}
        self.assertEqual(self._status(r1), "done")
        self.assertEqual(self._status(r2), "done")
        self.assertEqual(self._status(r4), "failed")
        self.assertEqual(self._status(r3), "open")               # no engine revision handler yet: it waits
        self.assertEqual(out[r3]["outcome"], "waiting")

        con = gdb.connect()
        rows = {r["version"]: dict(r) for r in con.execute("SELECT * FROM grw_packages WHERE item_id='test-knocks' AND platform='youtube_shorts'")}
        log = [dict(r) for r in con.execute("SELECT * FROM grw_request_log ORDER BY rowid")]
        con.close()
        self.assertEqual(sorted(rows), [1, 2, 3])
        self.assertEqual(rows[2]["thumbnail_path"], v1["thumbnail_path"])          # package regenerated, thumbnail kept
        t1 = gdb.jload(rows[1]["checks"], {})["thumbnail_detail"]["t"]
        t3 = gdb.jload(rows[3]["checks"], {})["thumbnail_detail"]["t"]
        self.assertNotEqual(rows[3]["thumbnail_path"], v1["thumbnail_path"])       # new thumbnail file
        self.assertGreaterEqual(abs(t3 - t1), 0.6)                                   # from a different frame
        self.assertEqual({l["outcome"] for l in log}, {"done", "failed", "waiting"})

        # a second pass does not duplicate the waiting log entry or touch finished requests
        rq.process()
        con = gdb.connect()
        self.assertEqual(con.execute("SELECT COUNT(*) FROM grw_request_log WHERE outcome='waiting'").fetchone()[0], 1)
        con.close()


if __name__ == "__main__":
    unittest.main()
