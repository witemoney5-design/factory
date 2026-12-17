"""Crash recovery (lease expiry after a killed runner) and no double execution with two runners on one DB."""
import os
import signal
import time
import unittest
from pathlib import Path

from pipelines.engine import core, db
from pipelines.engine.runner import recover_expired
from tests.test_engine_kit import EngineTestCase


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    try:  # a zombie is dead for our purposes
        return Path(f"/proc/{pid}/stat").read_text().split()[2] != "Z"
    except OSError:
        return False


class RecoveryTests(EngineTestCase):
    def test_lease_expiry_after_killed_runner(self):
        g = core.submit([{"name": "long", "kind": "test.sleep", "retries": 1, "backoff_s": 0.05,
                          "params": {"seconds": 1.5, "log": str(self.log)}}])
        tid = g["tasks"]["long"]
        p = self.cli("run", "--lease-s", "1.5", "--tick", "0.05")
        try:
            self.assertTrue(self.wait_for(lambda: self.state(tid) == "running", 15), "task never started")
            worker_pid = core.task(tid)["pid"]
            p.send_signal(signal.SIGKILL)  # the runner dies without any cleanup
            p.wait(5)
        finally:
            if p.poll() is None:
                p.kill()
            p.stdout.close()
        # the orphaned worker notices its runner is gone and kills its own process group: no duplicate later
        self.assertTrue(self.wait_for(lambda: not alive(worker_pid), 5), "orphaned worker still running")
        self.assertIn(self.state(tid), ("leased", "running"))  # nobody released the lease
        self.assertTrue(self.wait_for(lambda: core.task(tid)["lease_expiry"] < time.time(), 5))
        self.assertEqual(recover_expired(db.connect(), "test"), 1)
        self.assertEqual(self.state(tid), "ready")
        self.run_engine()
        t = core.task(tid)
        self.assertEqual(t["state"], "done")
        self.assertEqual(t["attempts"], 2)
        self.assertEqual(len(self.events("start")), 2)
        self.assertEqual(len(self.events("end")), 1)  # the killed attempt never finished
        outcomes = [r[0] for r in db.connect().execute("SELECT outcome FROM eng_runs WHERE task_id=? ORDER BY id", (tid,))]
        self.assertEqual(outcomes, ["lease_expired", "done"])

    def test_two_runners_no_double_execution(self):
        tasks = [{"name": f"t{i}", "kind": "test.write", "deps": [],
                  "params": {"out": str(self.tmp / f"t{i}.txt"), "log": str(self.log), "name": f"t{i}", "sleep": 0.02}} for i in range(24)]
        tasks += [{"name": "join", "kind": "test.write", "deps": [f"t{i}" for i in range(24)],
                   "params": {"out": str(self.tmp / "join.txt"), "log": str(self.log), "name": "join"}}]
        g = core.submit(tasks)
        a = self.cli("run", "--until-idle", "--tick", "0.02", "--id", "A", "--max-seconds", "25")
        b = self.cli("run", "--until-idle", "--tick", "0.02", "--id", "B", "--max-seconds", "25")
        out_a, out_b = a.communicate(28)[0], b.communicate(28)[0]
        self.assertEqual(a.returncode, 0, out_a)
        self.assertEqual(b.returncode, 0, out_b)
        starts = [e["name"] for e in self.events("start")]
        self.assertEqual(sorted(starts), sorted([f"t{i}" for i in range(24)] + ["join"]))  # each exactly once
        runners = {r[0] for r in db.connect().execute("SELECT runner FROM eng_runs WHERE outcome='done'")}
        self.assertTrue(runners <= {"A", "B"})
        for tid in g["tasks"].values():
            self.assertEqual(self.state(tid), "done")


if __name__ == "__main__":
    unittest.main()
