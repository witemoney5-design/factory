"""Watchdog: samples resources, opens and resolves incidents, abandons stuck scheduler runs."""
from __future__ import annotations

import datetime as dt, json, sys, unittest
from unittest import mock

from pipelines import common
from pipelines.ops import watchdog, resources
from pipelines.ops.db import init_db
from tests.test_ops_kit import OpsCase


class WatchdogTest(OpsCase):
    def test_tick_samples_and_flags_missing_backup(self):
        out = watchdog.tick()
        self.assertIn("resources", out)
        latest = resources.latest()
        self.assertEqual(latest["mem_total_bytes"]["source"], "measured")
        kinds = {(i["kind"], i["subject"]) for i in watchdog.incidents("open")}
        self.assertIn(("backup", "freshness"), kinds)
        from pipelines.ops import backup
        backup.run()
        watchdog.tick()
        self.assertNotIn(("backup", "freshness"), {(i["kind"], i["subject"]) for i in watchdog.incidents("open")})

    def test_disk_full_sets_stop_with_action(self):
        fake = {"used_pct": common.metric(98.0, "measured", "test"), "free_bytes": common.metric(1, "measured", "t"),
                "used_bytes": common.metric(1, "measured", "t"), "total_bytes": common.metric(2, "measured", "t")}
        with mock.patch.object(resources, "disk", return_value=fake):
            watchdog.tick()
        self.assertTrue(common.stopped())
        inc = [i for i in watchdog.incidents("open") if i["kind"] == "disk"][0]
        self.assertEqual(inc["severity"], "critical")
        self.assertIn("STOP", inc["action"])

    def test_stuck_scheduler_run_abandoned(self):
        con = init_db()
        old = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=2)).isoformat(timespec="seconds")
        con.execute("INSERT INTO ops_sched_runs(job_id,slot,started,status) VALUES('health-check',?,?,'running')", (old, old))
        con.close()
        watchdog.tick()
        con = init_db()
        st = con.execute("SELECT status FROM ops_sched_runs WHERE job_id='health-check'").fetchone()[0]
        con.close()
        self.assertEqual(st, "abandoned")
        self.assertIn("stuck_job", {i["kind"] for i in watchdog.incidents("open")})

    def test_owner_resolves_incident(self):
        con = init_db()
        iid = watchdog.open_incident(con, "test", "x", "warning", "d", "a")
        con.close()
        watchdog.resolve_by_owner(iid, "fixed by hand")
        self.assertEqual(watchdog.incidents("open"), [i for i in watchdog.incidents("open") if i["id"] != iid])


if __name__ == "__main__":
    unittest.main()
