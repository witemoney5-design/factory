"""Lazy loading: find() and friends never import an implementation; load() imports on demand (T-051)."""
import json, sys, tempfile, unittest
from pathlib import Path
from skills import registry as R


def impl_modules():
    mods = set()
    for s in R.load_all():
        t = s["implementation"] or ""
        if t.startswith("py:"):
            mods.add(t.split(":")[1])
    return mods - {"skills.registry", "pipelines.common"}    # the registry itself and shared plumbing may be imported


class Lazy(unittest.TestCase):
    def test_find_imports_no_implementation(self):
        mods = impl_modules()
        self.assertTrue(mods)
        for m in mods:
            self.assertFalse(m in sys.modules, f"{m} was imported before the test")
        before = set(sys.modules)
        R.find("image")
        R.find(department="audio", agent="voice-director")
        R.find(phase=3)
        R.find(status="partial")                     # status is computed by file inspection, not import
        R.for_task("render.scene")
        R.get("S109")
        R.status_summary(run_tests=False)
        imported = set(sys.modules) - before
        for m in mods:
            self.assertFalse(m in sys.modules, f"find() imported {m}")
        self.assertFalse([m for m in imported if m.startswith(("prototypes", "pipelines.engine", "pipelines.render"))], imported)
        self.assertEqual(R.loaded_ids(), [])

    def test_find_filters(self):
        self.assertEqual([s["id"] for s in R.find("image generation")][:1], ["S109"])
        self.assertTrue(all(s["department"] == "audio" for s in R.find(department="audio")))
        self.assertTrue(all("watchdog" in s["agents"] for s in R.find(agent="watchdog")))
        self.assertTrue(all(s["phase"] == 5 for s in R.find(phase=5)))
        self.assertEqual(R.find("zzzz-no-such-skill"), [])

    def test_load_imports_on_demand_with_fixture(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "lazyfix").mkdir()
            (root / "lazyfix" / "__init__.py").write_text("")
            (root / "lazyfix" / "mod.py").write_text("IMPORTED = True\ndef run():\n    return 42\n")
            sk = root / "skills"
            (sk / "audio").mkdir(parents=True)
            skill = {"id": "S001", "slug": "x", "name": "X", "description": "d", "department": "audio", "agents": ["a"],
                     "dependencies": [], "implementation": "py:lazyfix.mod:run", "phase": 1}
            (sk / "audio" / "skills.json").write_text(json.dumps({"skills": [skill]}))
            R.clear_cache()
            try:
                self.assertEqual(R.find("x", skills_dir=sk)[0]["id"], "S001")
                self.assertNotIn("lazyfix.mod", sys.modules)             # find did not import it
                fn = R.load("S001", root=root, skills_dir=sk)
                self.assertIn("lazyfix.mod", sys.modules)                # load did
                self.assertEqual(fn(), 42)
                self.assertEqual(R.load("S001", root=root, skills_dir=sk), fn)   # cached
            finally:
                R._LOADED.pop("S001", None)
                sys.modules.pop("lazyfix.mod", None); sys.modules.pop("lazyfix", None)
                if str(root) in sys.path:
                    sys.path.remove(str(root))
                R.clear_cache()

    def test_load_errors_are_clear(self):
        with self.assertRaises(R.SkillLoadError):
            R.load("S001")                                               # no implementation: missing skill
        with self.assertRaises(KeyError):
            R.get("S999")


if __name__ == "__main__":
    unittest.main()
