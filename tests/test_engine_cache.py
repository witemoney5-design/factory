"""Content-addressed cache: hits skip execution; changed inputs or changed dependencies invalidate."""
import time
import unittest

from pipelines.engine import core, db
from pipelines.engine.cache import Cache
from tests.test_engine_kit import EngineTestCase


class CacheTests(EngineTestCase):
    def hash_task(self, f, key):
        return core.submit([{"name": "h", "kind": "test.hash", "params": {"file": str(f), "log": str(self.log)}}], key=key)

    def stats(self):
        r = db.connect().execute("SELECT hits, misses FROM eng_cache_stats WHERE kind='test.hash'").fetchone()
        return (r["hits"], r["misses"]) if r else (0, 0)

    def test_hit_and_input_invalidation(self):
        f = self.tmp / "input.txt"
        f.write_text("alpha")
        g1 = self.hash_task(f, "1")
        self.run_engine()
        g2 = self.hash_task(f, "2")  # same kind, params and input content: served from cache
        self.run_engine()
        self.assertEqual(len(self.events("run")), 1)
        t2 = core.task(g2["tasks"]["h"])
        self.assertEqual(t2["cache_hit"], 1)
        self.assertEqual(t2["outputs"], core.task(g1["tasks"]["h"])["outputs"])
        self.assertEqual(self.stats(), (1, 1))
        time.sleep(0.01)
        f.write_text("beta")  # input changed: new key, runs again
        g3 = self.hash_task(f, "3")
        self.run_engine()
        self.assertEqual(len(self.events("run")), 2)
        self.assertEqual(core.task(g3["tasks"]["h"])["cache_hit"], 0)
        self.assertEqual(self.stats(), (1, 2))

    def test_dependency_change_invalidates(self):
        def graph(text, key):
            return core.submit([
                {"name": "src", "kind": "test.write", "params": {"out": str(self.tmp / "src.txt"), "text": text, "name": "src"}},
                {"name": "up", "kind": "test.upper", "deps": ["src"], "params": {"log": str(self.log)}}], key=key)
        graph("hello", "a")
        self.run_engine()
        g = graph("hello", "b")  # upstream re-ran with the same result: downstream is a hit
        self.run_engine()
        self.assertEqual(core.task(g["tasks"]["up"])["cache_hit"], 1)
        g = graph("world", "c")  # upstream output changed: downstream recomputes
        self.run_engine()
        t = core.task(g["tasks"]["up"])
        self.assertEqual((t["cache_hit"], t["outputs"]["text"]), (0, "WORLD"))
        self.assertEqual(len(self.events("run")), 2)

    def test_stale_output_file_is_a_miss(self):
        f = self.tmp / "input.txt"
        f.write_text("alpha")
        g1 = self.hash_task(f, "1")
        self.run_engine()
        out = core.task(g1["tasks"]["h"])["outputs"]["file"]
        with open(out, "a") as fh:
            fh.write("tampered")  # the cached result references a file that no longer has the recorded content
        self.hash_task(f, "2")
        self.run_engine()
        self.assertEqual(len(self.events("run")), 2)

    def test_ctx_cache_get_put(self):
        c = Cache(kind="ctx-test")
        k = Cache.key("thumbnail", {"w": 320})
        self.assertIsNone(c.get(k))
        c.put(k, {"score": 0.5})
        self.assertEqual(c.get(k), {"score": 0.5})
        src = self.tmp / "blob.bin"
        src.write_bytes(b"\x00\x01")
        p = c.put_file(k, src)
        self.assertEqual(c.get_file(k).read_bytes(), b"\x00\x01")
        self.assertTrue(str(p).startswith(str(self.tmp)))
        f = self.tmp / "in.txt"
        f.write_text("x")
        k1 = Cache.key("a", files=[f])
        f.write_text("y")
        self.assertNotEqual(k1, Cache.key("a", files=[f]))


if __name__ == "__main__":
    unittest.main()
