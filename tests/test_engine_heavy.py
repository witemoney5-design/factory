"""Heavy tasks hold the flock (a temporary path here), one at a time, and wait for an outside holder."""
import fcntl
import os
import time
import unittest

from pipelines.engine import core
from tests.test_engine_kit import EngineTestCase


class HeavyLockTests(EngineTestCase):
    def heavy(self, name, sleep=0.3):
        return {"name": name, "kind": "test.heavy", "params": {"sleep": sleep, "log": str(self.log)}}

    def test_heavy_tasks_never_overlap(self):
        core.submit([self.heavy(f"h{i}") for i in range(3)])
        self.run_engine(cpu=4)
        starts, ends = self.events("start"), self.events("end")
        self.assertEqual(len(starts), 3)
        self.assertTrue(all(e["lock_held"] for e in starts), "task ran without holding the heavy flock")
        spans = sorted((s["t"], next(e["t"] for e in ends if e["task"] == s["task"])) for s in starts)
        for (s1, e1), (s2, _) in zip(spans, spans[1:]):
            self.assertLessEqual(e1, s2, "two heavy tasks overlapped")

    def test_waits_for_outside_holder_while_light_work_runs(self):
        fd = os.open(os.environ["FACTORY_HEAVY_LOCK"], os.O_RDWR | os.O_CREAT)
        fcntl.flock(fd, fcntl.LOCK_EX)  # e.g. the run-all*.sh generation queue
        g = core.submit([self.heavy("h", 0.1),
                         {"name": "light", "kind": "test.write", "params": {"out": str(self.tmp / "l.txt"), "log": str(self.log), "name": "light"}}])
        r = self.runner()
        released_at = None
        try:
            t0 = time.time()
            while time.time() - t0 < 20:
                r.step()
                if released_at is None and self.state(g["tasks"]["light"]) == "done":
                    self.assertEqual(self.state(g["tasks"]["h"]), "leased")  # waiting for the lock, not running
                    time.sleep(0.5)
                    self.assertEqual(self.state(g["tasks"]["h"]), "leased")
                    released_at = time.time()
                    os.close(fd)
                    fd = None
                if self.state(g["tasks"]["h"]) == "done":
                    break
                time.sleep(0.02)
        finally:
            r.shutdown()
            if fd is not None:
                os.close(fd)
        self.assertIsNotNone(released_at)
        self.assertEqual(self.state(g["tasks"]["h"]), "done")
        h_start = next(e["t"] for e in self.events("start") if e["task"] == g["tasks"]["h"])
        self.assertGreaterEqual(h_start, released_at)


if __name__ == "__main__":
    unittest.main()
