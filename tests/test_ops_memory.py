"""Persistent memory: ingest only documented facts; every evidence reference resolves; runtime facts need evidence."""
from __future__ import annotations

import unittest

from pipelines import common
from pipelines.ops import memory
from tests.test_ops_kit import OpsCase


class MemoryTest(OpsCase):
    def test_ingest_references_exist(self):
        res = memory.ingest()
        self.assertGreater(res["ingested"], 20)
        self.assertEqual(memory.check(), [])
        rows = memory.query(limit=10000)
        self.assertEqual(len(rows), res["ingested"])
        for r in rows:
            self.assertIn(r["category"], memory.CATEGORIES)
            self.assertIn(r["confidence"], ("high", "medium", "low"))
            val = memory.resolve_evidence(r["evidence"])
            if "#L" in r["evidence"]:
                self.assertIn(r["fact"][:60], val, r["evidence"])
        # nothing is published and there is no audience data yet: those categories stay empty
        st = memory.stats()
        for cat in ("published_videos", "channel_performance", "retention_patterns"):
            self.assertEqual(st[cat], 0, cat)

    def test_ingest_is_idempotent_and_keeps_runtime_facts(self):
        memory.ingest()
        n = sum(memory.stats().values())
        memory.add("solutions", "test fact", evidence="CHANGELOG.md", source="record")
        memory.ingest()
        self.assertEqual(sum(memory.stats().values()), n + 1)

    def test_runtime_add_rules(self):
        with self.assertRaises(ValueError):
            memory.add("bugs", "x", evidence="does/not/exist.md")
        with self.assertRaises(ValueError):
            memory.add("channel_performance", "1M views", evidence="CHANGELOG.md", source="assumption")
        with self.assertRaises(ValueError):
            memory.add("nonsense", "x", evidence="CHANGELOG.md")
        memory.add("failures", "render timed out", evidence="CHANGELOG.md#L1", confidence="high")
        self.assertEqual(memory.query("timed out", "failures")[0]["origin"], "runtime")

    def test_export_writes_runtime_only(self):
        memory.ingest()
        memory.add("bugs", "a runtime bug", evidence="CHANGELOG.md")
        out = self.tmp / "export"
        res = memory.export(out)
        self.assertEqual(res, {"exported": 1, "files": ["bugs"]})


if __name__ == "__main__":
    unittest.main()
