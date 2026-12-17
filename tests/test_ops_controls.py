"""Owner controls and approvals: owner-only keys refused for software actors; approvals recorded; format gate."""
from __future__ import annotations

import unittest

from pipelines import common
from pipelines.ops import approvals, controls
from pipelines.ops.db import init_db
from tests.test_ops_kit import OpsCase


class ControlsTest(OpsCase):
    def test_owner_changes_settings(self):
        s = controls.apply({"quality_profile": "draft", "pool_overrides": {"render": "2"}, "preferred_genres": ["mystery"]},
                           actor="owner")
        self.assertEqual((s["quality_profile"], s["pool_overrides"], s["preferred_genres"]), ("draft", {"render": 2}, ["mystery"]))

    def test_non_owner_refused_for_budget_and_approval_keys(self):
        for key, val in (("budget_usd_monthly", 50.0), ("public_publishing_approved", True)):
            for actor in ("engine", "growth", "scheduler", "watchdog", "dashboard"):
                with self.assertRaises(PermissionError, msg=f"{actor} {key}"):
                    controls.apply({key: val}, actor=actor)
        s = common.settings()
        self.assertEqual(s["budget_usd_monthly"], 0.0)
        self.assertFalse(s["public_publishing_approved"])

    def test_validation(self):
        for bad in ({"quality_profile": "8k"}, {"pool_overrides": {"render": 99}}, {"priorities": {"a": "x"}},
                    {"cadence_videos_per_day": 0}, {"unknown_key": 1}, {"timezone": "Mars/Base"}):
            with self.assertRaises(ValueError, msg=bad):
                controls.apply(bad, actor="owner")

    def test_stop_only_owner_resumes(self):
        controls.emergency_stop(actor="watchdog", reason="disk")
        self.assertTrue(common.stopped())
        with self.assertRaises(PermissionError):
            controls.resume(actor="watchdog")
        controls.resume(actor="owner")
        self.assertFalse(common.stopped())


class ApprovalsTest(OpsCase):
    def test_approvals_recorded_with_history(self):
        approvals.record("production", "ep-1", "revise", "shorter hook", actor="owner")
        approvals.record("production", "ep-1", "approve", actor="owner")
        self.assertEqual(approvals.latest("production", "ep-1")["decision"], "approve")
        con = init_db()
        rows = [tuple(r) for r in con.execute("SELECT item_type, item_id, decision, note, actor FROM ops_approvals ORDER BY id")]
        con.close()
        self.assertEqual(rows, [("production", "ep-1", "revise", "shorter hook", "owner"), ("production", "ep-1", "approve", "", "owner")])

    def test_approvals_refused_for_non_owner_and_bad_input(self):
        with self.assertRaises(PermissionError):
            approvals.record("production", "ep-1", "approve", actor="growth")
        with self.assertRaises(ValueError):
            approvals.record("production", "ep-1", "publish", actor="owner")
        with self.assertRaises(ValueError):
            approvals.record("production", "ep-1", "revise", "", actor="owner")

    def test_visual_format_item_pending_and_old_format_never_allowed(self):
        q = approvals.queue({})
        self.assertEqual(q[0]["item_type"], "visual_format")
        self.assertIsNone(q[0]["latest"])
        common.update_settings({"public_publishing_approved": True, "publishing_paused": False}, actor="owner")
        approvals.record("production", "ep-1", "approve", actor="owner")
        approvals.record("visual_format", "new-animated-format", "approve", actor="owner")
        ok, why = approvals.release_allowed("production", "ep-1", "floating-cutout")
        self.assertFalse(ok)
        self.assertIn("suspended", why)
        self.assertTrue(approvals.release_allowed("production", "ep-1", "animated-v2")[0])


if __name__ == "__main__":
    unittest.main()
