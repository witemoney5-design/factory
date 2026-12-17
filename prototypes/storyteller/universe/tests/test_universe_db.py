"""Universe DB: schema validation, references, voice rules, timeline replay."""
import copy, unittest
try:
    from ._path import ROOT  # noqa: F401
except ImportError:
    from _path import ROOT  # noqa: F401
from prototypes.storyteller.universe.db import Universe
from prototypes.storyteller.universe.schema import validate


class TestUniverseDB(unittest.TestCase):
    def setUp(self):
        self.u = Universe()

    def test_seed_db_is_valid(self):
        self.assertEqual(self.u.validate(), [])

    def test_seeded_with_lore_and_city(self):
        for w in ("lantern-archive", "halloway", "morrow"): self.assertIn(w, self.u.worlds)
        for c in ("lotus", "tamsin", "edda-vane", "oriel", "morrow-voice"): self.assertIn(c, self.u.characters)
        self.assertEqual(self.u.characters["oriel"]["voice"], {**self.u.characters["oriel"]["voice"], "id": "am_michael", "status": "locked"})
        self.assertEqual(self.u.mysteries["morrow-buried-sun"]["status"], "open")

    def test_schema_catches_bad_records(self):
        bad = copy.deepcopy(self.u.characters["oriel"]); bad["status"] = "sleeping"; bad["voice"]["id"] = "zz_nobody"
        P = validate(bad, "character")
        self.assertTrue(any("status" in p for p in P)); self.assertTrue(any("voice" in p for p in P))
        w = copy.deepcopy(self.u.worlds["morrow"]); del w["soundscape"]; w["palette"] = ["red"]
        P = validate(w, "world")
        self.assertTrue(any("soundscape" in p for p in P)); self.assertTrue(any("palette" in p for p in P))

    def test_af_heart_is_lotus_only(self):
        u = self.u.copy(); u.characters["oriel"]["voice"]["id"] = "af_heart"
        self.assertTrue(any("af_heart" in p for p in u.validate()))

    def test_voices_unique(self):
        u = self.u.copy(); u.characters["tamsin"]["voice"]["id"] = "am_michael"
        self.assertTrue(any("used by" in p for p in u.validate()))

    def test_timeline_replay(self):
        before = self.u.state_at(4)
        self.assertNotIn("morrow-buried-sun", before.mystery)
        self.assertEqual(before.mystery["lotus-name"], "closed")
        self.assertEqual(before.status["edda-vane"], "missing")
        after = self.u.state_at()
        self.assertEqual(after.mystery["morrow-buried-sun"], "open")
        self.assertIn("lotus-lantern", after.inventory())
        self.assertEqual(after.holder["edda-lantern"], "tamsin")

    def test_timeline_contradiction_detected(self):
        u = self.u.copy()
        u.timeline.append({"id": "x#1", "order": 4, "story": "lotus-city-01", "type": "mystery_closed", "mystery": "lotus-name"})
        self.assertTrue(any("closed twice" in p for p in u.validate()))


if __name__ == "__main__":
    unittest.main()
