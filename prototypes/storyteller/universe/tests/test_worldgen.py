"""World generator: determinism, constraints, coherence across genres and seeds, CLI."""
import json, subprocess, sys, unittest
try:
    from ._path import ROOT
except ImportError:
    from _path import ROOT
from prototypes.storyteller.universe import worldgen, tables as T
from prototypes.storyteller.universe.db import Universe


class TestWorldgen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.u = Universe()

    def test_deterministic(self):
        a = json.dumps(worldgen.generate(42, "dark-fantasy", self.u), sort_keys=True)
        b = json.dumps(worldgen.generate(42, "dark-fantasy", self.u), sort_keys=True)
        self.assertEqual(a, b)
        self.assertNotEqual(a, json.dumps(worldgen.generate(43, "dark-fantasy", self.u), sort_keys=True))

    def test_every_genre_many_seeds_coherent(self):
        for g in T.GENRES:
            for seed in range(40):
                w = worldgen.generate(seed, g, self.u)   # raises if incoherent
                self.assertEqual(worldgen.check_coherence(w, self.u), [], (g, seed))
                lo, hi = T.GENRES[g]["tech"]
                self.assertTrue(lo <= w["technology"]["level"] <= hi, (g, seed))

    def test_constraints(self):
        for seed in range(80):
            w = worldgen.generate(seed, "scifi", self.u)
            if w["geography"]["climate"] == "underwater":
                self.assertFalse(set(w["technology"]["light_sources"]) & worldgen.FIRE)
            arch = next(a for a in T.ARCHITECTURE if a["id"] == w["_gen"]["architecture"])
            self.assertTrue(arch["tech"][0] <= w["technology"]["level"] <= arch["tech"][1])
            wid = w["_gen"]["weather"]
            self.assertIn(w["geography"]["climate"], T.WEATHER[wid]["climates"])
            for a in w["archetypes"]:
                self.assertNotEqual(a["voice_suggestion"], "af_heart")
                self.assertNotIn(a["voice_suggestion"], self.u.voices())

    def test_checker_catches_incoherence(self):
        w = worldgen.generate(5, "dark-fantasy", self.u)
        w["_gen"]["weather"] = "neon-haze"; w["technology"]["light_sources"].append("reactor glow")
        P = worldgen.check_coherence(w, self.u)
        self.assertTrue(any("weather" in p for p in P)); self.assertTrue(any("reactor glow" in p for p in P))

    def test_bible_has_production_fields(self):
        w = worldgen.generate(9, "horror", self.u)
        for k in ("palette", "lighting", "soundscape", "plates", "archetypes", "story_seeds", "beyond_episode"):
            self.assertTrue(w[k], k)
        self.assertGreaterEqual(len(w["plates"]), 5)
        self.assertIn(w["lotus"]["outfit"], self.u.outfits)

    def test_cli(self):
        r = subprocess.run([sys.executable, "-m", "prototypes.storyteller.universe.worldgen", "--seed", "3", "--genre", "mystery"],
                           cwd=ROOT, capture_output=True, text=True, timeout=20)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["seed"], 3)


if __name__ == "__main__":
    unittest.main()
