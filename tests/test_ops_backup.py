"""Backups: online SQLite backup, secrets excluded, restore round trip, verification catches damage, rotation."""
from __future__ import annotations

import datetime as dt, sqlite3, tarfile, unittest

from pipelines import common
from pipelines.ops import backup
from pipelines.ops.db import init_db
from tests.test_ops_kit import OpsCase


class BackupTest(OpsCase):
    def setUp(self):
        super().setUp()
        con = init_db()
        con.execute("CREATE TABLE IF NOT EXISTS biz_demo(x)")
        con.executemany("INSERT INTO biz_demo VALUES(?)", [(i,) for i in range(500)])
        con.close()
        common.update_settings({"quality_profile": "cinematic"}, actor="owner")
        common.log("ops", "hello")
        (common.HOME / "secrets").mkdir()
        (common.HOME / "secrets" / "dashboard_token").write_text("SECRET-VALUE")
        common.path("state", "yt_token.json").write_text("SECRET-VALUE")

    def test_round_trip_and_no_secrets(self):
        res = backup.run()
        arc = res["path"]
        with tarfile.open(arc) as t:
            names = t.getnames()
            blob = b"".join(t.extractfile(m).read() for m in t.getmembers() if m.isfile())
        self.assertIn("db/factory.db", names)
        self.assertIn("control/settings.json", names)
        self.assertFalse(any(n.startswith("secrets") or "token" in n for n in names), names)
        self.assertNotIn(b"SECRET-VALUE", blob)
        v = backup.verify(arc)
        self.assertTrue(v["ok"], v["problems"])
        out = self.tmp / "restored"
        backup.restore(arc, out)
        c = sqlite3.connect(out / "state" / "factory.db")
        self.assertEqual(c.execute("SELECT COUNT(*) FROM biz_demo").fetchone()[0], 500)
        c.close()
        self.assertIn("cinematic", (out / "control" / "settings.json").read_text())

    def test_refuses_live_home_without_stop(self):
        arc = backup.run()["path"]
        with self.assertRaises(PermissionError):
            backup.restore(arc, common.HOME)

    def test_verify_detects_damage(self):
        arc = backup.run()["path"]
        bad = self.tmp / "bad.tar.gz"
        with tarfile.open(arc) as src, tarfile.open(bad, "w:gz") as dst:
            for m in src.getmembers():
                data = src.extractfile(m).read()
                if m.name == "control/settings.json":
                    data = data.replace(b"cinematic", b"tampered")
                    m.size = len(data)
                import io
                dst.addfile(m, io.BytesIO(data))
        self.assertFalse(backup.verify(bad)["ok"])

    def test_min_age_and_rotation(self):
        backup.run()
        self.assertIn("skipped", backup.run(min_age_hours=20))
        d = backup.backup_dir()
        base = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
        for i in range(40):
            (d / f"factory-{(base + dt.timedelta(days=i * 3)).strftime('%Y%m%dT%H%M%SZ')}.tar.gz").write_bytes(b"x")
        backup.rotate()
        left = sorted(d.glob("factory-*.tar.gz"))
        self.assertLessEqual(len(left), backup.KEEP_NEWEST + backup.KEEP_WEEKS + backup.KEEP_MONTHS)
        self.assertGreaterEqual(len(left), backup.KEEP_NEWEST)


if __name__ == "__main__":
    unittest.main()
