"""Shared fixtures for the ops tests (no test cases here): a temporary FACTORY_HOME and a live dashboard."""
from __future__ import annotations

import http.cookiejar, json, os, re, shutil, tempfile, threading, unittest, urllib.error, urllib.parse, urllib.request
from pathlib import Path

from pipelines import common


class OpsCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ops-test-"))
        self._old_home = common.HOME
        self._old_env = {k: os.environ.get(k) for k in ("FACTORY_HOME", "FACTORY_MEDIA_DIRS", "FACTORY_SCHEDULE")}
        common.HOME = self.tmp / "home"
        common.HOME.mkdir()
        os.environ["FACTORY_HOME"] = str(common.HOME)
        os.environ.pop("FACTORY_MEDIA_DIRS", None)
        os.environ.pop("FACTORY_SCHEDULE", None)

    def tearDown(self):
        common.HOME = self._old_home
        for k, v in self._old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(self.tmp, ignore_errors=True)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


class Client:
    """urllib client with its own cookie jar; never follows redirects, never raises on HTTP errors."""

    def __init__(self, base: str):
        self.base = base
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar), NoRedirect)

    def req(self, path: str, data: dict | None = None, headers: dict | None = None):
        body = urllib.parse.urlencode(data, doseq=True).encode() if data is not None else None
        r = urllib.request.Request(self.base + path, data=body, headers=headers or {})
        if body is not None:
            r.add_header("Content-Type", "application/x-www-form-urlencoded")
        try:
            with self.op.open(r, timeout=10) as resp:
                return resp.status, dict(resp.headers), resp.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()

    def login(self, token: str):
        st, h, body = self.req("/login")
        pre = re.search(rb'name="pre" value="([^"]+)"', body).group(1).decode()
        return self.req("/login", {"pre": pre, "token": token})

    def csrf(self, path: str = "/controls") -> str:
        st, h, body = self.req(path)
        m = re.search(rb'name="csrf" value="([^"]+)"', body)
        return m.group(1).decode() if m else ""


class DashboardCase(OpsCase):
    """Starts the dashboard on a free port in this test's HOME."""

    def setUp(self):
        super().setUp()
        from pipelines.ops import dashboard
        self.srv = dashboard.make_server("127.0.0.1", 0)
        self.port = self.srv.server_address[1]
        self.th = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.th.start()
        self.token = (common.HOME / "secrets" / "dashboard_token").read_text().strip()
        self.c = Client(f"http://127.0.0.1:{self.port}")

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        super().tearDown()

    def owner(self) -> Client:
        st, h, _ = self.c.login(self.token)
        self.assertEqual(st, 303, "login should redirect")
        return self.c


def make_package_table(con, rows: list[dict]):
    """grw_packages as CONTRACT.md defines it (T-054 owns it; tests create it in a temp HOME only)."""
    con.execute("""CREATE TABLE IF NOT EXISTS grw_packages(item_id TEXT, version INTEGER, platform TEXT, video_path TEXT,
      thumbnail_path TEXT, title TEXT, title_alternatives TEXT, description TEXT, hashtags TEXT, pinned_comment TEXT,
      recommended_time TEXT, recommendation_basis TEXT, metadata TEXT, checks TEXT, created TEXT)""")
    for r in rows:
        con.execute("INSERT INTO grw_packages VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            r["item_id"], r.get("version", 1), r["platform"], r.get("video_path"), r.get("thumbnail_path"),
            r.get("title", "A title"), json.dumps(r.get("title_alternatives", ["Alt one"])), r.get("description", "Desc"),
            json.dumps(r.get("hashtags", ["#a"])), r.get("pinned_comment", "Pin"), r.get("recommended_time", "18:00"),
            r.get("recommendation_basis", "Assumption: test"), json.dumps(r.get("metadata", {})), json.dumps(r.get("checks", {})),
            common.now()))
