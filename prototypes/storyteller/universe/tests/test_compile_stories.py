"""Every schema-1 story still compiles exactly as before; the City episode compiles clean, on budget."""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path
try:
    from ._path import STORYTELLER
except ImportError:
    from _path import STORYTELLER

V1 = [p for p in sorted((STORYTELLER / "stories").glob("*.json")) if "schema" not in json.loads(p.read_text()) and json.loads(p.read_text()).get("kind") != "outline"]


class TestCompile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = subprocess.run([sys.executable, "compile.py", "--all", "--out", cls.tmp.name], cwd=STORYTELLER, capture_output=True, text=True, timeout=60)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_all_compile_without_errors(self):
        self.assertEqual(self.out.returncode, 0, self.out.stdout + self.out.stderr)
        self.assertNotIn("ERROR", self.out.stdout)

    def test_v1_outputs_unchanged(self):
        """Compare with the build/ outputs the pre-multiverse compiler produced (where present)."""
        self.assertGreaterEqual(len(V1), 11)
        compared = 0
        for p in V1:
            sid = json.loads(p.read_text())["id"]
            ref = STORYTELLER / "build" / sid
            if not ref.exists(): continue
            for f in ("episode.json", "job-plates.json", "job-poses.json", "job-expressions.json", "analytics-tags.json", "lint.json"):
                if (ref / f).exists():
                    self.assertEqual((Path(self.tmp.name) / sid / f).read_text(), (ref / f).read_text(), f"{sid}/{f}")
                    compared += 1
        self.assertGreater(compared, 0)

    def test_city_episode(self):
        r = json.loads((Path(self.tmp.name) / "lotus-city-01" / "lint.json").read_text())
        self.assertEqual(r["errors"], [])
        self.assertTrue(45 <= r["est_duration_s"] <= 60, r["est_duration_s"])
        self.assertTrue(0.10 <= r["lotus_screen_share"] <= 0.20, r["lotus_screen_share"])
        ep = json.loads((Path(self.tmp.name) / "lotus-city-01" / "episode.json").read_text())
        voices = {d["who"]: d["voice"] for d in ep["dialogue"]}
        self.assertEqual(voices, {"lotus": "af_heart", "oriel": "am_michael", "voice": "bm_george"})
        self.assertIn("We buried it.", [d["text"] for d in ep["dialogue"]])
        poses = json.loads((Path(self.tmp.name) / "lotus-city-01" / "job-poses.json").read_text())["shots"]
        self.assertTrue(all("ivory greatcoat" in p["prompt"] and p["outfit"] == "morrow-greatcoat" for p in poses))
        cast = json.loads((Path(self.tmp.name) / "lotus-city-01" / "job-cast.json").read_text())["shots"]
        self.assertTrue(cast and all(c["character"] == "oriel" for c in cast))


if __name__ == "__main__":
    unittest.main()
