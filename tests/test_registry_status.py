"""Status computation on a temporary fixture tree (T-051): missing, planned, partial, implemented, tested, operational."""
import tempfile, unittest
from pathlib import Path
from skills import registry as R


def skill(sid, **kw):
    s = {"id": sid, "slug": sid.lower(), "name": sid, "implementation": None, "scope": "full", "validation_tests": [],
         "evidence": [], "proof": [], "planned_by": None, "landed_globs": []}
    s.update(kw)
    return s


class StatusFixture(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "pkg").mkdir()
        (self.root / "pkg" / "__init__.py").write_text("")
        (self.root / "pkg" / "mod.py").write_text("def real():\n    return 1\n")
        (self.root / "tests").mkdir()
        (self.root / "tests" / "test_ok.py").write_text("import unittest\nclass T(unittest.TestCase):\n    def test(self):\n        self.assertTrue(True)\n")
        (self.root / "tests" / "test_bad.py").write_text("import unittest\nclass T(unittest.TestCase):\n    def test(self):\n        self.assertTrue(False)\n")
        (self.root / "doc.md").write_text("evidence")
        (self.root / "demo.mp4").write_text("render")

    def tearDown(self):
        self._tmp.cleanup()

    def st(self, s, run=True):
        return R.compute_all([s], root=self.root, run_tests=run)[s["id"]]

    def test_missing_and_planned(self):
        self.assertEqual(self.st(skill("A"))["status"], "missing")
        self.assertEqual(self.st(skill("B", planned_by="T-052", implementation="py:pkg.later:run"))["status"], "planned")
        self.assertEqual(self.st(skill("B", planned_by="T-052"))["planned_by"], "T-052")

    def test_missing_symbol_is_not_implemented(self):
        self.assertEqual(self.st(skill("A", implementation="py:pkg.mod:nope"))["status"], "missing")

    def test_partial_vs_implemented(self):
        self.assertEqual(self.st(skill("A", implementation="py:pkg.mod:real", scope="partial"))["status"], "partial")
        self.assertEqual(self.st(skill("A", implementation="py:pkg.mod:real"))["status"], "implemented")
        self.assertEqual(self.st(skill("A", implementation="file:doc.md"))["status"], "implemented")

    def test_tested_needs_passing_named_tests(self):
        base = dict(implementation="py:pkg.mod:real")
        self.assertEqual(self.st(skill("A", validation_tests=["tests/test_ok.py"], **base))["status"], "tested")
        r = self.st(skill("A", validation_tests=["tests/test_bad.py"], **base))
        self.assertEqual(r["status"], "implemented")
        self.assertIn("named tests failing", r["reasons"])
        r = self.st(skill("A", validation_tests=["tests/test_missing_*.py"], **base))
        self.assertEqual(r["status"], "implemented")
        self.assertTrue(any("not found" in x for x in r["reasons"]))
        self.assertEqual(self.st(skill("A", validation_tests=["tests/test_ok.py", "tests/test_bad.py"], **base))["status"], "implemented")

    def test_fast_mode_never_claims_tested(self):
        r = self.st(skill("A", implementation="py:pkg.mod:real", validation_tests=["tests/test_ok.py"]), run=False)
        self.assertEqual(r["status"], "implemented")
        self.assertTrue(any("not run" in x for x in r["reasons"]))

    def test_partial_scope_never_exceeds_partial(self):
        r = self.st(skill("A", implementation="py:pkg.mod:real", scope="partial", validation_tests=["tests/test_ok.py"]))
        self.assertEqual(r["status"], "partial")

    def test_operational_needs_tests_evidence_and_proof(self):
        base = dict(implementation="py:pkg.mod:real", validation_tests=["tests/test_ok.py"], evidence=["doc.md"])
        self.assertEqual(self.st(skill("A", proof=["demo.mp4"], **base))["status"], "operational")
        self.assertEqual(self.st(skill("A", proof=["missing.mp4"], **base))["status"], "tested")
        self.assertEqual(self.st(skill("A", proof=["demo.mp4"], implementation="py:pkg.mod:real", evidence=["doc.md"]))["status"], "implemented")   # proof without tests
        self.assertEqual(self.st(skill("A", proof=["demo.mp4"], **{**base, "evidence": ["nope.md"]}))["status"], "tested")

    def test_status_upgrades_when_planned_files_land(self):
        s = skill("A", planned_by="T-052", landed_globs=["pipelines/engine/*.py"], validation_tests=["tests/test_ok.py"])
        self.assertEqual(self.st(s)["status"], "planned")
        (self.root / "pipelines" / "engine").mkdir(parents=True)
        (self.root / "pipelines" / "engine" / "queue.py").write_text("x = 1\n")
        self.assertEqual(self.st(s)["status"], "tested")                 # scope full + passing tests
        s2 = dict(s, scope="partial")
        self.assertEqual(self.st(s2)["status"], "partial")

    def test_handler_target(self):
        (self.root / "pipelines" / "render").mkdir(parents=True)
        (self.root / "pipelines" / "render" / "handlers.py").write_text('@handler("render.scene", pool="render")\ndef f(): pass\n')
        self.assertEqual(self.st(skill("A", implementation="handler:render.scene"))["status"], "implemented")
        self.assertEqual(self.st(skill("A", implementation="handler:render.other"))["status"], "missing")

    def test_summary_counts_real_registry_without_running_tests(self):
        summ = R.status_summary(run_tests=False)
        self.assertEqual(summ["count"], 270)
        self.assertEqual(sum(summ["total"].values()), 270)
        self.assertEqual(set(summ["departments"]), set(R.DEPARTMENT_FOLDERS))
        # honesty: nothing is operational without a passing test and a proof file
        for sid, x in summ["skills"].items():
            if x["status"] == "operational":
                self.assertTrue(x["has_proof"])


if __name__ == "__main__":
    unittest.main()
