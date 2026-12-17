"""Scheduler: due slots, catch-up once after missed slots, nothing starts while STOP is set."""
from __future__ import annotations

import datetime as dt, json, sys, unittest

from pipelines import common
from pipelines.ops import scheduler
from pipelines.ops.db import init_db
from tests.test_ops_kit import OpsCase

UTC = dt.timezone.utc


class SchedulerTest(OpsCase):
    def setUp(self):
        super().setUp()
        self.marker = self.tmp / "runs.txt"
        self.sched = self.tmp / "schedule.json"
        cmd = [sys.executable, "-c", f"open({str(self.marker)!r},'a').write('x')"]
        self.sched.write_text(json.dumps({"jobs": [
            {"id": "daily", "every": "daily", "at": "06:00", "command": cmd, "timeout_s": 20},
            {"id": "weekly", "every": "weekly", "weekday": "mon", "at": "07:00", "command": cmd, "timeout_s": 20},
            {"id": "monthly", "every": "monthly", "day": 31, "at": "08:00", "command": cmd, "timeout_s": 20},
            {"id": "needs", "every": "daily", "at": "06:00", "command": cmd, "requires": ["pipelines.does_not_exist"]},
            {"id": "off", "every": "daily", "at": "06:00", "command": cmd, "enabled": False}]}))

    def runs(self, job):
        con = init_db()
        r = [dict(x) for x in con.execute("SELECT * FROM ops_sched_runs WHERE job_id=? ORDER BY id", (job,))]
        con.close()
        return r

    def test_slots(self):
        j = {"every": "monthly", "day": 31, "at": "08:00"}
        self.assertEqual(scheduler.latest_slot(j, dt.datetime(2026, 3, 1, 9, tzinfo=UTC)), dt.datetime(2026, 3, 1, 8, tzinfo=UTC)
                         if False else dt.datetime(2026, 2, 28, 8, tzinfo=UTC))
        w = {"every": "weekly", "weekday": "mon", "at": "07:00"}
        self.assertEqual(scheduler.latest_slot(w, dt.datetime(2026, 12, 17, 12, tzinfo=UTC)), dt.datetime(2026, 12, 14, 7, tzinfo=UTC))
        d = {"every": "daily", "at": "06:00"}
        self.assertEqual(scheduler.latest_slot(d, dt.datetime(2026, 12, 17, 5, tzinfo=UTC)), dt.datetime(2026, 12, 16, 6, tzinfo=UTC))

    def test_catch_up_once_and_not_twice(self):
        t0 = dt.datetime(2026, 12, 10, 6, 30, tzinfo=UTC)
        res = scheduler.tick(t0, self.sched)
        self.assertEqual({r["job"] for r in res}, {"daily", "weekly", "monthly", "needs"})
        self.assertEqual(self.marker.read_text(), "xxx")
        self.assertEqual(self.runs("needs")[0]["status"], "unavailable")
        self.assertEqual(self.runs("off"), [])
        self.assertEqual(scheduler.tick(t0 + dt.timedelta(minutes=5), self.sched), [])  # same slot: nothing
        # the machine was down for 4 days: the daily job runs ONCE, recording 3 missed slots
        later = dt.datetime(2026, 12, 14, 12, tzinfo=UTC)
        res = {r["job"]: r for r in scheduler.tick(later, self.sched)}
        self.assertEqual(res["daily"]["missed"], 3)
        self.assertEqual(len([r for r in self.runs("daily") if r["status"] == "ok"]), 2)
        self.assertEqual(res["weekly"]["missed"], 0)
        self.assertNotIn("monthly", res)

    def test_stop_skips_then_catches_up_after_resume(self):
        common.path("control", "STOP").write_text("test")
        t = dt.datetime(2026, 12, 10, 6, 30, tzinfo=UTC)
        res = scheduler.tick(t, self.sched)
        self.assertTrue(all(r["status"] == "skipped_stop" for r in res))
        self.assertFalse(self.marker.exists())
        scheduler.tick(t + dt.timedelta(minutes=5), self.sched)
        self.assertEqual(len(self.runs("daily")), 1)  # one skipped_stop row per slot, not per tick
        common.path("control", "STOP").unlink()
        res = {r["job"]: r for r in scheduler.tick(t + dt.timedelta(days=2), self.sched)}
        self.assertEqual(res["daily"]["status"], "ok")
        self.assertEqual(res["daily"]["missed"], 0)  # never ran before: one run, no double catch-up
        self.assertEqual(self.marker.read_text(), "xxx")

    def test_failed_command_recorded(self):
        self.sched.write_text(json.dumps({"jobs": [{"id": "bad", "every": "daily", "at": "00:00",
                                                    "command": [sys.executable, "-c", "raise SystemExit(3)"]}]}))
        res = scheduler.tick(dt.datetime(2026, 12, 10, 1, tzinfo=UTC), self.sched)
        self.assertEqual(res[0]["status"], "failed")
        self.assertIn("exit 3", self.runs("bad")[0]["detail"])

    def test_repo_schedule_is_valid(self):
        jobs = scheduler.load(common.ROOT / "infrastructure" / "schedule.json")
        ids = {j["id"] for j in jobs}
        for need in ("health-check", "reserve-check", "analytics-sync", "report-daily", "report-weekly", "report-monthly",
                     "backup-daily", "backup-restore-test", "audit-security", "audit-spend"):
            self.assertIn(need, ids)


if __name__ == "__main__":
    unittest.main()
