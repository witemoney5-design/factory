"""Dashboard: auth, CSRF, rate limit, owner controls, rendering with every subsystem missing."""
from __future__ import annotations

import json, os, stat, unittest

from pipelines import common
from tests.test_ops_kit import Client, DashboardCase


class AuthTest(DashboardCase):
    def test_token_file_is_private(self):
        p = common.HOME / "secrets" / "dashboard_token"
        self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o600)
        self.assertGreaterEqual(len(self.token), 40)

    def test_pages_require_login(self):
        for path in ("/", "/status", "/controls", "/approvals", "/activity", "/incidents", "/costs", "/memory"):
            st, h, _ = self.c.req(path)
            self.assertEqual(st, 303, path)
            self.assertEqual(h.get("Location"), "/login")
        st, _, _ = self.c.req("/api/status")
        self.assertEqual(st, 401)
        st, _, _ = self.c.req("/healthz")
        self.assertEqual(st, 200)

    def test_wrong_token_and_rate_limit(self):
        for _ in range(4):
            st, _, _ = self.c.login("wrong-token")
            self.assertEqual(st, 401)
        st, _, _ = self.c.login("wrong-token")  # the fifth failure locks this client
        self.assertEqual(st, 429)
        st, _, body = self.c.login(self.token)  # locked even with the right token
        self.assertEqual(st, 429)
        self.assertIn(b"Too many failed attempts", body)

    def test_login_sets_strict_httponly_cookie(self):
        st, h, _ = self.c.login(self.token)
        self.assertEqual(st, 303)
        cookie = h.get("Set-Cookie", "")
        self.assertIn("factory_session=", cookie)
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        st, h, body = self.c.req("/")
        self.assertEqual(st, 200)
        self.assertIn("default-src 'self'", h.get("Content-Security-Policy", ""))
        self.assertEqual(h.get("Cache-Control"), "no-store")

    def test_login_requires_form_token(self):
        st, _, _ = self.c.req("/login", {"pre": "forged", "token": self.token})
        self.assertEqual(st, 403)

    def test_forged_session_cookie_rejected(self):
        c = Client(self.c.base)
        st, _, _ = c.req("/", headers={"Cookie": "factory_session=9999999999.abc.forgedsignature"})
        self.assertEqual(st, 303)

    def test_csrf_enforced_on_every_post(self):
        c = self.owner()
        before = common.settings()["quality_profile"]
        for data in ({"section": "quality", "quality_profile": "draft"},
                     {"section": "quality", "quality_profile": "draft", "csrf": "nope"}):
            st, _, body = c.req("/controls", data)
            self.assertEqual(st, 403, data)
        self.assertEqual(common.settings()["quality_profile"], before)
        for path, data in (("/approvals", {"item_type": "x", "item_id": "y", "decision": "approve"}),
                           ("/inbox/request", {"item_id": "y", "kind": "regenerate_package"}),
                           ("/inbox/publish", {"item_id": "y", "platform": "tiktok", "url": "https://www.tiktok.com/@a/video/1"})):
            st, _, _ = c.req(path, data)
            self.assertEqual(st, 403, path)

    def test_unknown_host_refused(self):
        st, _, _ = self.c.req("/healthz", headers={"Host": "evil.example"})
        self.assertEqual(st, 421)


class ControlsTest(DashboardCase):
    def test_owner_controls_write_settings(self):
        c = self.owner()
        tok = c.csrf()
        posts = [{"section": "quality", "quality_profile": "cinematic"},
                 {"section": "pools", "pool:render": "1", "pool:heavy": "0"},
                 {"section": "priorities", "priorities": "production:a = 10\nproduction:b = -5"},
                 {"section": "genres", "genre": ["mystery", "horror"]},
                 {"section": "cadence", "cadence": "1"}]
        for p in posts:
            st, h, _ = c.req("/controls", {**p, "csrf": tok})
            self.assertEqual(st, 303, p)
            self.assertIn("ok=", h["Location"], p)
        s = common.settings()
        self.assertEqual(s["quality_profile"], "cinematic")
        self.assertEqual(s["pool_overrides"], {"render": 1, "heavy": 0})
        self.assertEqual(s["priorities"], {"production:a": 10, "production:b": -5})
        self.assertEqual(s["preferred_genres"], ["mystery", "horror"])
        self.assertEqual(s["cadence_videos_per_day"], 1.0)
        # owner-only keys are never offered by the dashboard and stay at their safe defaults
        self.assertFalse(s["public_publishing_approved"])
        self.assertEqual(s["budget_usd_monthly"], 0.0)

    def test_bad_value_is_reported_not_saved(self):
        c = self.owner()
        st, h, _ = c.req("/controls", {"section": "quality", "quality_profile": "ultra", "csrf": c.csrf()})
        self.assertEqual(st, 303)
        self.assertIn("err=", h["Location"])
        self.assertEqual(common.settings()["quality_profile"], "standard")

    def test_stop_and_resume(self):
        c = self.owner()
        tok = c.csrf()
        c.req("/controls", {"section": "stop", "reason": "test", "csrf": tok})
        self.assertTrue(common.stopped())
        st, _, body = c.req("/")
        self.assertIn(b"EMERGENCY STOP is on", body)
        c.req("/controls", {"section": "resume", "csrf": tok})
        self.assertFalse(common.stopped())

    def test_no_automatic_publishing_controls(self):
        c = self.owner()
        st, _, body = c.req("/controls")
        self.assertNotIn(b"Resume publishing", body)
        self.assertNotIn(b'name="paused"', body)
        self.assertIn(b"Manual", body.replace(b"manual mode", b"Manual"))
        self.assertIn(b"pending owner review", body)

    def test_rotate_token_logs_everyone_out(self):
        c = self.owner()
        st, h, _ = c.req("/controls", {"section": "rotate", "csrf": c.csrf()})
        self.assertEqual(h["Location"], "/login")
        st, _, _ = c.req("/")
        self.assertEqual(st, 303)


class RenderWithoutSubsystemsTest(DashboardCase):
    def setUp(self):
        super().setUp()
        from pipelines.ops import subsystems
        self.subsystems = subsystems
        subsystems._overrides.update({n: None for n in subsystems.SUBSYSTEMS})

    def tearDown(self):
        self.subsystems._overrides.clear()
        super().tearDown()

    def test_every_page_renders_with_every_subsystem_missing(self):
        c = self.owner()
        for path in ("/", "/status", "/approvals", "/controls", "/activity", "/incidents", "/costs", "/memory",
                     "/memory?c=bugs", "/activity?l=warning"):
            st, _, body = c.req(path)
            self.assertEqual(st, 200, path)
            self.assertNotIn(b"Something failed", body, path)
        st, _, body = c.req("/status")
        self.assertGreaterEqual(body.count(b'class="pill na">unavailable'), len(self.subsystems.SUBSYSTEMS))
        st, _, body = c.req("/api/status")
        data = json.loads(body)
        self.assertTrue(all(v.get("available") is False for v in data.values()))

    def test_broken_subsystem_is_unavailable_not_a_crash(self):
        def boom():
            raise RuntimeError("kaput")
        self.subsystems._overrides["engine"] = boom
        self.subsystems._overrides["render"] = lambda: {"queue": 3, "fps": {"value": 1.5, "source": "measured"}}
        c = self.owner()
        st, _, body = c.req("/status")
        self.assertEqual(st, 200)
        self.assertIn(b"kaput", body)
        self.assertIn(b"no source", body)        # the raw number is flagged
        self.assertIn(b"m m-measured", body)     # the metric keeps its label

    def test_unavailable_never_shown_as_zero(self):
        from pipelines.ops import dashboard
        html = dashboard.metric_html("views", common.metric(None, "unavailable", "no API"))
        self.assertIn("unavailable", html)
        self.assertNotIn(">0<", html)


class PwaTest(DashboardCase):
    def test_manifest_icons_and_service_worker_are_public(self):
        st, h, body = self.c.req("/manifest.webmanifest")
        self.assertEqual(st, 200)
        man = json.loads(body)
        self.assertEqual(man["display"], "standalone")
        for path in ("/icon-192.png", "/icon-512.png", "/apple-touch-icon.png"):
            st, h, body = self.c.req(path)
            self.assertEqual(st, 200)
            self.assertTrue(body.startswith(b"\x89PNG"))
        st, _, body = self.c.req("/icon.svg")
        self.assertIn(b"<svg", body)
        st, _, _ = self.c.req("/sw.js")
        self.assertEqual(st, 200)
        st, _, _ = self.c.req("/static/../pipelines/common.py")
        self.assertEqual(st, 404)


if __name__ == "__main__":
    unittest.main()
