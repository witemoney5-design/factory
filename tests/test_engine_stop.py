"""Emergency stop (HOME/control/STOP) and clean SIGTERM shutdown."""
import signal
import time
import unittest

from pipelines import common
from pipelines.engine import core
from tests.test_engine_kit import EngineTestCase


class StopTests(EngineTestCase):
    def test_emergency_stop(self):
        stop = common.path("control", "STOP")
        stop.write_text("owner")
        g = core.submit([{"name": "w", "kind": "test.write", "params": {"out": str(self.tmp / "w.txt"), "log": str(self.log), "name": "w"}}])
        self.runner().run(max_seconds=1.0)
        self.assertEqual(self.state(g["tasks"]["w"]), "ready")
        self.assertEqual(self.events(), [])
        stop.unlink()
        self.run_engine()
        self.assertEqual(self.state(g["tasks"]["w"]), "done")

    def test_stop_kills_running_and_requeues_without_using_an_attempt(self):
        g = core.submit([{"name": "s", "kind": "test.sleep", "retries": 0, "params": {"seconds": 20, "log": str(self.log)}}])
        tid = g["tasks"]["s"]
        r = self.runner()
        try:
            self.assertTrue(self.wait_for(lambda: (r.step(), self.state(tid))[1] == "running", 10))
            common.path("control", "STOP").write_text("owner")
            self.assertTrue(self.wait_for(lambda: (r.step(), self.state(tid))[1] == "ready", 10))
        finally:
            r.shutdown()
        t = core.task(tid)
        self.assertEqual((t["state"], t["attempts"]), ("ready", 0))
        self.assertEqual(self.events("end"), [])

    def test_sigterm_clean_shutdown(self):
        g = core.submit([{"name": "s", "kind": "test.sleep", "params": {"seconds": 20, "log": str(self.log)}}])
        tid = g["tasks"]["s"]
        p = self.cli("run", "--tick", "0.05")
        try:
            self.assertTrue(self.wait_for(lambda: self.state(tid) == "running", 15))
            t0 = time.time()
            p.send_signal(signal.SIGTERM)
            out = p.communicate(timeout=15)[0]
        finally:
            if p.poll() is None:
                p.kill()
                p.communicate()
        self.assertEqual(p.returncode, 0, out)
        self.assertLess(time.time() - t0, 10)
        t = core.task(tid)
        self.assertEqual((t["state"], t["attempts"], t["lease_owner"]), ("ready", 0, None))


if __name__ == "__main__":
    unittest.main()
