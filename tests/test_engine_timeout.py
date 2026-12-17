"""Timeouts kill the whole process group; failures retry with exponential backoff and jitter."""
import os
import time
import unittest

from pipelines.engine import core, db
from pipelines.engine.runner import backoff_delay
from tests.test_engine_kit import EngineTestCase


class TimeoutRetryTests(EngineTestCase):
    def test_timeout_kills_process_group(self):
        pidfile = self.tmp / "grandchild.pid"
        g = core.submit([{"name": "slow", "kind": "test.sleep", "timeout_s": 0.8, "retries": 0,
                          "params": {"seconds": 30, "spawn": str(pidfile), "log": str(self.log)}}])
        t0 = time.time()
        self.run_engine()
        self.assertLess(time.time() - t0, 15)
        t = core.task(g["tasks"]["slow"])
        self.assertEqual(t["state"], "failed")
        self.assertIn("timeout", t["error"])
        gpid = int(pidfile.read_text())
        self.assertTrue(self.wait_for(lambda: not _alive(gpid), 5), "grandchild survived the timeout")
        self.assertEqual(self.events("end"), [])

    def test_retry_with_backoff(self):
        g = core.submit([{"name": "flaky", "kind": "test.flaky", "retries": 3, "backoff_s": 0.3,
                          "params": {"succeed_on": 3, "log": str(self.log)}}])
        self.run_engine()
        t = core.task(g["tasks"]["flaky"])
        self.assertEqual(t["state"], "done")
        self.assertEqual(t["outputs"], {"attempt": 3})
        att = self.events("attempt")
        self.assertEqual([e["attempt"] for e in att], [1, 2, 3])
        # gaps are at least base * 2^(n-1): 0.3 s then 0.6 s (plus jitter up to 50 %)
        self.assertGreaterEqual(att[1]["t"] - att[0]["t"], 0.3)
        self.assertGreaterEqual(att[2]["t"] - att[1]["t"], 0.6)
        outcomes = [r[0] for r in db.connect().execute("SELECT outcome FROM eng_runs WHERE task_id=? ORDER BY id", (t["id"],))]
        self.assertEqual(outcomes, ["retry", "retry", "done"])

    def test_retries_exhausted(self):
        g = core.submit([{"name": "never", "kind": "test.flaky", "retries": 1, "backoff_s": 0.05, "params": {"succeed_on": 9}}])
        self.run_engine()
        t = core.task(g["tasks"]["never"])
        self.assertEqual((t["state"], t["attempts"]), ("failed", 2))
        self.assertIn("planned failure on attempt 2", t["error"])

    def test_backoff_formula(self):
        for attempt in range(1, 6):
            d = backoff_delay(2.0, attempt)
            self.assertGreaterEqual(d, 2.0 * 2 ** (attempt - 1))
            self.assertLessEqual(d, 2.0 * 2 ** (attempt - 1) * 1.5)
        self.assertLessEqual(backoff_delay(10, 30), 3600)


def _alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    try:
        with open(f"/proc/{pid}/stat") as f:
            return f.read().split()[2] != "Z"
    except OSError:
        return False


if __name__ == "__main__":
    unittest.main()
