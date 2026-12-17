"""DAG ordering, blocking, idempotent submit, backpressure, cancel/retry, priority with aging."""
import unittest

from pipelines import common
from pipelines.engine import core, db
from tests.test_engine_kit import EngineTestCase


class DagTests(EngineTestCase):
    def w(self, name, deps=(), **params):
        return {"name": name, "kind": "test.write", "deps": list(deps),
                "params": {"out": str(self.tmp / f"{name}.txt"), "log": str(self.log), "name": name, **params}}

    def test_order_and_diamond(self):
        g = core.submit([self.w("a"), self.w("b", ["a"]), self.w("c", ["a"]), self.w("d", ["b", "c"])])
        self.assertTrue(g["created"])
        self.assertEqual(self.state(g["tasks"]["a"]), "ready")
        self.assertEqual(self.state(g["tasks"]["d"]), "pending")
        self.run_engine()
        ev = {e["name"]: e for e in self.events("start")}
        end = {e["name"]: e for e in self.events("end")}
        self.assertLessEqual(end["a"]["t"], ev["b"]["t"])
        self.assertLessEqual(end["a"]["t"], ev["c"]["t"])
        self.assertLessEqual(max(end["b"]["t"], end["c"]["t"]), ev["d"]["t"])
        for n in "abcd":
            self.assertEqual(self.state(g["tasks"][n]), "done")

    def test_failure_blocks_only_dependents(self):
        bad = {"name": "bad", "kind": "test.flaky", "deps": [], "retries": 0, "params": {"succeed_on": 99, "log": str(self.log)}}
        g = core.submit([self.w("ok1"), bad, self.w("child", ["bad"]), self.w("grandchild", ["child"]), self.w("ok2", ["ok1"])])
        self.run_engine()
        t = g["tasks"]
        self.assertEqual(self.state(t["bad"]), "failed")
        self.assertEqual(self.state(t["child"]), "blocked")
        self.assertEqual(self.state(t["grandchild"]), "blocked")
        self.assertEqual(self.state(t["ok1"]), "done")
        self.assertEqual(self.state(t["ok2"]), "done")
        self.assertTrue((self.tmp / "ok2.txt").exists())
        self.assertFalse((self.tmp / "child.txt").exists())
        # retry: once the cause is fixed (here: succeed_on reachable) the blocked chain runs; done work is untouched
        con = db.connect()
        con.execute("UPDATE eng_tasks SET params=? WHERE id=?", ('{"succeed_on": 1}', t["bad"]))
        self.assertEqual(core.retry(g["graph_id"]), 3)
        self.run_engine()
        for n in ("bad", "child", "grandchild"):
            self.assertEqual(self.state(t[n]), "done")
        self.assertEqual(len([e for e in self.events("start") if e["name"] == "ok1"]), 1)

    def test_idempotent_submit(self):
        spec = [self.w("a"), self.w("b", ["a"])]
        g1 = core.submit(spec, key="episode-7")
        g2 = core.submit(spec, key="episode-7")
        self.assertTrue(g1["created"])
        self.assertFalse(g2["created"])
        self.assertEqual(g1["graph_id"], g2["graph_id"])
        g3 = core.submit(spec)  # no key: the graph's own hash is the key
        g4 = core.submit(spec)
        self.assertFalse(g4["created"])
        self.assertEqual(g3["graph_id"], g4["graph_id"])
        n = db.connect().execute("SELECT COUNT(*) FROM eng_tasks").fetchone()[0]
        self.assertEqual(n, 4)
        self.run_engine()
        self.assertEqual(len(self.events("start")), 4)

    def test_cycle_and_unknown(self):
        with self.assertRaises(ValueError):
            core.submit([self.w("a", ["b"]), self.w("b", ["a"])])
        with self.assertRaises(KeyError):
            core.submit([{"name": "x", "kind": "no.such.kind", "params": {}}])
        with self.assertRaises(ValueError):
            core.submit([self.w("a", ["gdoesnotexist/a"])])
        self.assertEqual(db.connect().execute("SELECT COUNT(*) FROM eng_graphs").fetchone()[0], 0)  # atomic: nothing half-written

    def test_cross_graph_dependency(self):
        g1 = core.submit([self.w("a")], key="one")
        g2 = core.submit([self.w("b", [g1["tasks"]["a"]])], key="two")
        self.assertEqual(self.state(g2["tasks"]["b"]), "pending")
        self.run_engine()
        self.assertEqual(self.state(g2["tasks"]["b"]), "done")

    def test_backpressure(self):
        common.update_settings({"pool_queue_caps": {"default": 3}}, actor="test")
        core.submit([self.w("a"), self.w("b")], key="k1")
        with self.assertRaises(core.QueueFull):
            core.submit([self.w("c"), self.w("d")], key="k2")
        self.run_engine()
        core.submit([self.w("c"), self.w("d")], key="k2")  # queue drained: accepted

    def test_cancel(self):
        g = core.submit([self.w("a"), self.w("b", ["a"])], key="c")
        other = core.submit([self.w("z")], key="other")
        self.assertEqual(core.cancel(g["graph_id"]), 2)
        self.run_engine()
        self.assertEqual(self.state(g["tasks"]["a"]), "cancelled")
        self.assertEqual(self.state(other["tasks"]["z"]), "done")
        self.assertFalse((self.tmp / "a.txt").exists())

    def test_priority_and_aging(self):
        con = db.connect()
        g = core.submit([dict(self.w("low"), priority=0), dict(self.w("high"), priority=5)], key="p")
        self.run_engine(cpu=1)
        order = [e["name"] for e in self.events("start")]
        self.assertEqual(order, ["high", "low"])
        # aging: a low-priority task that has waited 10 minutes beats a fresh priority-5 task (1 point per minute)
        g2 = core.submit([dict(self.w("old"), priority=0)], key="p2")
        con.execute("UPDATE eng_tasks SET ready_at=ready_at-600 WHERE id=?", (g2["tasks"]["old"],))
        core.submit([dict(self.w("new"), priority=5)], key="p3")
        self.log.unlink()
        self.run_engine(cpu=1)
        self.assertEqual([e["name"] for e in self.events("start")], ["old", "new"])
        del g


if __name__ == "__main__":
    unittest.main()
