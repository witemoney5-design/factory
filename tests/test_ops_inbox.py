"""Content Inbox: media behind auth with range requests, path safety, publications, stats (NULL for blanks), requests."""
from __future__ import annotations

import os, re, unittest

from pipelines import common
from pipelines.ops import inbox
from pipelines.ops.db import init_db
from tests.test_ops_kit import DashboardCase, OpsCase, make_package_table


def _media(home):
    d = home / "media"
    d.mkdir(parents=True, exist_ok=True)
    video = d / "ep.mp4"
    video.write_bytes(bytes(range(256)) * 40)  # 10240 bytes with a known pattern
    thumb = d / "ep.jpg"
    thumb.write_bytes(b"\xff\xd8\xff" + b"x" * 100)
    return video, thumb


class InboxDashboardTest(DashboardCase):
    def setUp(self):
        super().setUp()
        self.video, self.thumb = _media(common.HOME)
        (common.HOME / "secrets" / "note.mp4").write_bytes(b"secret")  # must never be served
        outside = self.tmp / "outside.mp4"
        outside.write_bytes(b"outside")
        con = init_db()
        make_package_table(con, [
            {"item_id": "ep-1", "platform": "youtube_shorts", "video_path": str(self.video), "thumbnail_path": str(self.thumb),
             "title": "Lantern at Midnight", "hashtags": ["lotus", "#story"]},
            {"item_id": "ep-1", "platform": "tiktok", "video_path": str(self.video), "thumbnail_path": str(self.thumb)},
            {"item_id": "evil", "platform": "youtube_shorts", "video_path": str(common.HOME / "secrets" / "note.mp4"),
             "thumbnail_path": "../../outside.mp4"},
            {"item_id": "evil2", "platform": "youtube_shorts", "video_path": str(outside)},
        ])
        con.close()

    def test_inbox_is_main_page_with_package(self):
        c = self.owner()
        st, _, body = c.req("/")
        self.assertEqual(st, 200)
        for needle in (b"Content Inbox", b"Lantern at Midnight", b"<video", b"playsinline", b"Download video",
                       b"Download thumbnail", b"data-copy=", b"Title alternatives", b"Suggested pinned comment",
                       b"Recommended posting time", b"Basis:", b"YouTube Shorts", b"TikTok", b"AI-generated content",
                       b"Regenerate package", b"Regenerate thumbnail", b"Request revision", b"Mark as published",
                       b"#lotus #story", b"Visual format approval: pending owner review"):
            self.assertIn(needle, body, needle)

    def test_media_requires_auth(self):
        st, _, _ = self.c.req("/media/ep-1/youtube_shorts/video")
        self.assertEqual(st, 401)

    def test_range_requests(self):
        c = self.owner()
        st, h, body = c.req("/media/ep-1/youtube_shorts/video")
        self.assertEqual(st, 200)
        self.assertEqual(h["Accept-Ranges"], "bytes")
        self.assertEqual(body, self.video.read_bytes())
        st, h, body = c.req("/media/ep-1/youtube_shorts/video", headers={"Range": "bytes=256-511"})
        self.assertEqual(st, 206)
        self.assertEqual(h["Content-Range"], "bytes 256-511/10240")
        self.assertEqual(body, bytes(range(256)))
        st, h, body = c.req("/media/ep-1/youtube_shorts/video", headers={"Range": "bytes=-10"})
        self.assertEqual(st, 206)
        self.assertEqual(body, self.video.read_bytes()[-10:])
        st, h, body = c.req("/media/ep-1/youtube_shorts/video", headers={"Range": "bytes=10200-"})
        self.assertEqual(h["Content-Range"], "bytes 10200-10239/10240")
        st, h, _ = c.req("/media/ep-1/youtube_shorts/video", headers={"Range": "bytes=99999-"})
        self.assertEqual(st, 416)
        st, h, _ = c.req("/media/ep-1/youtube_shorts/thumbnail?download=1")
        self.assertEqual(st, 200)
        self.assertIn("attachment", h["Content-Disposition"])

    def test_media_only_from_allowed_dirs(self):
        c = self.owner()
        for path in ("/media/evil/youtube_shorts/video", "/media/evil/youtube_shorts/thumbnail",
                     "/media/evil2/youtube_shorts/video", "/media/..%2F..%2Fsecrets/youtube_shorts/video",
                     "/media/ep-1/youtube_shorts/../../secrets", "/media/nope/tiktok/video"):
            st, _, body = c.req(path)
            self.assertEqual(st, 404, path)
            self.assertNotIn(b"secret", body)
        os.environ["FACTORY_MEDIA_DIRS"] = str(self.tmp)  # owner adds an extra media folder
        st, _, body = c.req("/media/evil2/youtube_shorts/video")
        self.assertEqual((st, body), (200, b"outside"))
        st, _, _ = c.req("/media/evil/youtube_shorts/video")  # secrets/ stays forbidden whatever the roots
        self.assertEqual(st, 404)

    def test_publication_stats_and_requests_rows(self):
        c = self.owner()
        tok = c.csrf("/")
        st, h, _ = c.req("/inbox/publish", {"csrf": tok, "item_id": "ep-1", "platform": "youtube_shorts",
                                            "url": "https://youtube.com/shorts/abcDEF12345"})
        self.assertIn("ok=", h["Location"])
        st, h, _ = c.req("/inbox/publish", {"csrf": tok, "item_id": "ep-1", "platform": "tiktok",
                                            "url": "https://youtube.com/shorts/abc"})
        self.assertIn("err=", h["Location"])  # a YouTube link is not a TikTok publication
        st, h, _ = c.req("/inbox/stats", {"csrf": tok, "item_id": "ep-1", "platform": "youtube_shorts", "views": "1,234",
                                          "likes": "", "comments": "0", "avg_percent_viewed": "61.5", "observed_at": "2026-12-17"})
        self.assertIn("ok=", h["Location"])
        st, h, _ = c.req("/inbox/request", {"csrf": tok, "item_id": "ep-1", "kind": "revise_video", "note": "slower hook"})
        self.assertIn("ok=", h["Location"])
        st, h, _ = c.req("/inbox/request", {"csrf": tok, "item_id": "ep-1", "kind": "revise_video", "note": ""})
        self.assertIn("err=", h["Location"])  # a revision needs a note
        c.req("/inbox/request", {"csrf": tok, "item_id": "ep-1", "kind": "regenerate_thumbnail"})
        con = init_db()
        pubs = [dict(r) for r in con.execute("SELECT * FROM ops_publications")]
        stats = [dict(r) for r in con.execute("SELECT * FROM ops_manual_stats")]
        reqs = [dict(r) for r in con.execute("SELECT * FROM ops_requests ORDER BY id")]
        con.close()
        self.assertEqual([(p["platform"], p["actor"]) for p in pubs], [("youtube_shorts", "owner")])
        self.assertEqual(len(stats), 1)
        s = stats[0]
        self.assertEqual((s["views"], s["comments"], s["avg_percent_viewed"], s["source"]), (1234, 0, 61.5, "owner-entered"))
        for k in ("likes", "shares", "saves", "followers_gained", "avg_view_duration_s"):
            self.assertIsNone(s[k], k)  # blank means unknown: NULL, never 0
        self.assertEqual([(r["kind"], r["status"]) for r in reqs], [("revise_video", "open"), ("regenerate_thumbnail", "open")])
        st, _, body = c.req("/")
        self.assertIn(b"youtube.com/shorts/abcDEF12345", body)
        self.assertIn(b"Enter statistics", body)


class InboxUnitTest(OpsCase):
    def test_url_validation(self):
        ok = [("youtube_shorts", "https://www.youtube.com/shorts/AbC123"), ("youtube_long", "https://youtu.be/AbC123"),
              ("youtube_long", "https://www.youtube.com/watch?v=AbC123"), ("tiktok", "https://www.tiktok.com/@me/video/123"),
              ("tiktok", "https://vm.tiktok.com/ZMabc/")]
        bad = [("youtube_shorts", "http://youtube.com/shorts/a"), ("youtube_shorts", "https://youtube.com.evil.com/shorts/a"),
               ("youtube_shorts", "https://evil.com/?youtube.com"), ("tiktok", "https://www.youtube.com/shorts/a"),
               ("youtube_shorts", "https://youtube.com/"), ("youtube_shorts", "javascript:alert(1)"),
               ("youtube_shorts", "https://user:pw@youtube.com/shorts/a"), ("instagram", "https://instagram.com/p/1")]
        for p, u in ok:
            self.assertEqual(inbox.validate_url(p, u), u)
        for p, u in bad:
            with self.assertRaises(ValueError, msg=u):
                inbox.validate_url(p, u)

    def test_only_owner_writes(self):
        with self.assertRaises(PermissionError):
            inbox.publish("x", "tiktok", "https://www.tiktok.com/@a/video/1", actor="engine")
        with self.assertRaises(PermissionError):
            inbox.add_stats("x", "tiktok", {"views": "1"}, actor="growth")
        with self.assertRaises(PermissionError):
            inbox.request("x", "regenerate_package", actor="growth")

    def test_stats_blank_is_null_and_rejects_nonsense(self):
        rid = inbox.add_stats("x", "tiktok", {"views": " ", "shares": "7"}, actor="owner")
        con = init_db()
        row = dict(con.execute("SELECT * FROM ops_manual_stats WHERE id=?", (rid,)).fetchone())
        con.close()
        self.assertIsNone(row["views"])
        self.assertEqual(row["shares"], 7)
        for fields in ({"views": "-1"}, {"views": "abc"}, {"likes": "1.5"}, {}):
            with self.assertRaises(ValueError):
                inbox.add_stats("x", "tiktok", fields, actor="owner")

    def test_inbox_without_package_table(self):
        data = inbox.items()
        self.assertEqual(data["items"], [])
        self.assertIn("grw_packages", data["packages_reason"])
        r = inbox.reserve(data)
        self.assertEqual(r["days"]["source"], "unavailable")
        self.assertEqual(r["ready_items"]["value"], 0)

    def test_reserve_days_against_cadence(self):
        video, thumb = _media(common.HOME)
        con = init_db()
        make_package_table(con, [{"item_id": f"ep-{i}", "platform": "tiktok", "video_path": str(video)} for i in range(6)])
        con.close()
        common.update_settings({"cadence_videos_per_day": 2}, actor="owner")
        inbox.publish("ep-0", "tiktok", "https://www.tiktok.com/@a/video/1", actor="owner")
        r = inbox.reserve()
        self.assertEqual(r["ready_items"]["value"], 5)
        self.assertEqual((r["days"]["value"], r["days"]["source"]), (2.5, "measured"))
        self.assertEqual(r["target_days"]["value"], 7)


    def test_package_that_failed_checks_is_not_ready(self):
        video, _ = _media(common.HOME)
        con = init_db()
        make_package_table(con, [
            {"item_id": "good", "platform": "tiktok", "video_path": str(video), "checks": {"ok": True}},
            {"item_id": "loud", "platform": "tiktok", "video_path": str(video), "checks": {"ok": False}},
        ])
        con.close()
        data = inbox.items()
        ready = {i["item_id"]: i["ready"] for i in data["items"]}
        self.assertEqual(ready, {"good": True, "loud": False})
        self.assertEqual(inbox.reserve(data)["ready_items"]["value"], 1)


class NotifyTest(OpsCase):
    def test_channels_off_by_default_and_third_party_needs_approval(self):
        from pipelines.ops import notify
        st = notify.channel_state()
        self.assertTrue(all(not ok for ok, _ in st.values()))
        notify.new_ntfy_topic()
        notify.save_config({"ntfy": {"enabled": True, "server": "https://ntfy.sh"}}, actor="owner")
        ok, why = notify.channel_state()["ntfy"]
        self.assertFalse(ok)
        self.assertIn("third-party", why)
        with self.assertRaises(PermissionError):
            notify.save_config({"ntfy": {"enabled": True}}, actor="growth")
        res = notify.send("t", "b")  # nothing usable: nothing is sent anywhere
        self.assertTrue(all(v.startswith("skipped") for v in res.values()))

    def test_new_ready_items_marked_notified_once(self):
        from pipelines.ops import notify
        video, _ = _media(common.HOME)
        con = init_db()
        make_package_table(con, [{"item_id": "ep-9", "platform": "tiktok", "video_path": str(video)}])
        con.close()
        self.assertEqual(notify.check_and_notify()["new_ready"], 1)
        self.assertEqual(notify.check_and_notify()["new_ready"], 0)


if __name__ == "__main__":
    unittest.main()
