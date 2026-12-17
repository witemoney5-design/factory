"""Continuity inspector: the City episode passes; seeded contradictions are caught."""
import copy, json, unittest
try:
    from ._path import STORYTELLER
except ImportError:
    from _path import STORYTELLER
from prototypes.storyteller.universe.db import Universe
from prototypes.storyteller.universe.continuity import inspect

CITY = json.loads((STORYTELLER / "stories/lotus-city-01.json").read_text())


class TestContinuity(unittest.TestCase):
    def setUp(self):
        self.u = Universe(); self.s = copy.deepcopy(CITY)

    def test_city_passes(self):
        E, W = inspect(self.s, self.u)
        self.assertEqual(E, [])

    def test_outlines_pass(self):
        for f in ("lotus-outline-02-rookhaven.json", "lotus-outline-03-morrow-below.json"):
            E, _ = inspect(json.loads((STORYTELLER / "stories" / f).read_text()), self.u)
            self.assertEqual(E, [], f)

    def test_dead_character_speaking(self):
        self.u.timeline.append({"id": "t#1", "order": 3.5, "story": "series-embers-03", "type": "character_died", "character": "oriel"})
        self.u.stories["series-embers-03"]["order"] = 3.5
        E, _ = inspect(self.s, self.u)
        self.assertTrue(any("oriel is dead" in e and "speaks" in e for e in E), E)

    def test_dead_character_allowed_in_past(self):
        self.u.timeline.append({"id": "t#1", "order": 3, "story": "series-embers-03", "type": "character_died", "character": "oriel"})
        for b in self.s["beats"]: b["past"] = True
        E, _ = inspect(self.s, self.u)
        self.assertFalse(any("speaks" in e for e in E), E)

    def test_outfit_change_mid_episode(self):
        self.s["beats"][3]["shots"][0]["outfit"] = "archive-keeper"
        E, _ = inspect(self.s, self.u)
        self.assertTrue(any("outfit change" in e for e in E), E)

    def test_object_she_no_longer_has(self):
        self.s["beats"][2]["lotus_uses"] = ["edda-lantern"]   # given to Tamsin in Embers 3
        E, _ = inspect(self.s, self.u)
        self.assertTrue(any("no longer has it" in e for e in E), E)

    def test_mystery_closed_twice(self):
        self.s["continuity"]["events"].append({"type": "mystery_closed", "mystery": "halloway-erasure"})
        E, _ = inspect(self.s, self.u)
        self.assertTrue(any("closed twice" in e for e in E), E)

    def test_mystery_opened_twice(self):
        self.s["continuity"]["events"].append({"type": "mystery_opened", "mystery": "the-hush"})
        E, _ = inspect(self.s, self.u)
        self.assertTrue(any("already opened" in e for e in E), E)

    def test_voice_rules(self):
        self.s["cast"]["oriel"]["voice"] = "af_heart"
        E, _ = inspect(self.s, self.u)
        self.assertTrue(any("af_heart" in e for e in E), E)
        self.assertTrue(any("locked voice" in e for e in E), E)

    def test_unknown_character(self):
        self.s["cast"]["ghost"] = {"character": "nobody-here", "voice": "am_adam"}
        E, _ = inspect(self.s, self.u)
        self.assertTrue(any("not in the universe DB" in e for e in E), E)

    def test_new_viewer_unexplained_term(self):
        self.s["terms"] = {}
        self.s["beats"][0]["lines"][0]["text"] = "Nobody remembers the sun. Morrow forgot it first."
        self.s["beats"][1]["lines"][0]["text"] = "The Hush was here before me."
        E, _ = inspect(self.s, self.u)
        self.assertTrue(any("'Morrow'" in e for e in E), E)
        self.assertTrue(any("'the Hush'" in e for e in E), E)


if __name__ == "__main__":
    unittest.main()
