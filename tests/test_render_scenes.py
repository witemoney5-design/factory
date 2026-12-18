"""Scene ranges from render.json and scene-cache keys (invalidation is per scene)."""
import copy
import unittest

from pipelines.render import cache, scenes
from tests.test_render_kit import RenderTestCase, fixture_render, write_public


class SceneRangeTests(unittest.TestCase):
    def test_shot_and_beat_ranges_cover_every_frame(self):
        d = fixture_render()
        self.assertEqual(scenes.total_frames(d), 180)
        shot = scenes.derive(d, "shot")
        self.assertEqual([(s["start"], s["end"]) for s in shot], [(0, 59), (60, 119), (120, 179)])
        beat = scenes.derive(d, "beat")
        self.assertEqual([(s["start"], s["end"]) for s in beat], [(0, 119), (120, 179)])
        for ss in (shot, beat):
            self.assertEqual(ss[0]["start"], 0)
            self.assertEqual(ss[-1]["end"], 179)
            for a, b in zip(ss, ss[1:]):
                self.assertEqual(a["end"] + 1, b["start"])

    def test_short_scenes_merge(self):
        d = fixture_render()
        d["shots"][1]["start"], d["shots"][0]["end"] = 1.9, 1.9   # still >= 15 frames
        d["shots"][2]["start"], d["shots"][1]["end"] = 2.2, 2.2   # shot 2 lasts 9 frames -> merged
        r = scenes.derive(d, "shot", min_frames=15)
        self.assertEqual([(s["start"], s["end"]) for s in r], [(0, 56), (57, 179)])

    def test_js_rounding(self):
        from pipelines.render.util import js_round
        self.assertEqual(js_round(2.5), 3)
        self.assertEqual(js_round(0.15 * 30), 5)  # 4.5 -> 5 like Math.round, not banker's rounding

    def test_slice_contains_only_touching_shots_and_captions(self):
        d = fixture_render()
        s0, s1, s2 = scenes.derive(d, "shot")
        sl = scenes.scene_slice(d, s1)
        self.assertEqual([x["i"] for x in sl["shots"]], [1])
        self.assertEqual([c["text"] for c in sl["captions"]], ["two"])
        self.assertNotIn("outro", sl)
        self.assertIn("outro", scenes.scene_slice(d, s2))
        self.assertIn("total", scenes.scene_slice(d, s2))
        self.assertNotIn("total", sl)


class CacheKeyTests(RenderTestCase):
    def keys(self, d, profile=None, comp="c1"):
        pub = self.tmp / "proj" / "public"
        prof = profile or {"name": "standard", "crf": 18, "x264_preset": "medium"}
        return [cache.scene_key(d, s, prof, comp, pub) for s in scenes.derive(d, "shot")]

    def setUp(self):
        super().setUp()
        self.d = fixture_render()
        write_public(self.tmp / "proj", self.d)

    def test_one_shot_change_invalidates_one_scene(self):
        base = self.keys(self.d)
        d2 = copy.deepcopy(self.d)
        d2["shots"][1]["cam"] = "static-hold"
        k2 = self.keys(d2)
        self.assertEqual([a == b for a, b in zip(base, k2)], [True, False, True])
        d3 = copy.deepcopy(self.d)
        d3["captions"][2]["text"] = "THREE"
        self.assertEqual([a == b for a, b in zip(base, self.keys(d3))], [True, True, False])
        d4 = copy.deepcopy(self.d)
        d4["log"] = ["anything"]   # not visual
        self.assertEqual(base, self.keys(d4))

    def test_asset_profile_and_source_invalidate(self):
        base = self.keys(self.d)
        (self.tmp / "proj" / "public" / "lotus/ep/plates/p2.png").write_bytes(b"new pixels")
        self.assertEqual([a == b for a, b in zip(base, self.keys(self.d))], [True, True, False])
        self.assertTrue(all(a != b for a, b in zip(base, self.keys(self.d, comp="c2"))))
        self.assertTrue(all(a != b for a, b in zip(base, self.keys(self.d, profile={"name": "draft", "crf": 28, "x264_preset": "veryfast"}))))
        d2 = copy.deepcopy(self.d)
        d2["grade"]["vignette"] = 0.5   # global look changes every scene
        self.assertTrue(all(a != b for a, b in zip(base, self.keys(d2))))

    def test_cache_put_get_and_stats(self):
        from pipelines.render import db as rdb
        k = self.keys(self.d)[0]
        self.assertIsNone(cache.get(k))
        seg = self.tmp / "seg.mp4"
        seg.write_bytes(b"x" * 10)
        cache.put(k, seg, episode="ep", scene={"index": 0, "start": 0, "end": 59}, profile="standard")
        self.assertIsNotNone(cache.get(k))
        rdb.record_run(episode="ep", profile="standard", mode="scenes:shot", scenes=3, cache_hits=1, cache_misses=2, ok=True)
        st = cache.stats()
        self.assertEqual((st["entries"], st["entry_hits"], st["run_hits"], st["run_misses"]), (1, 1, 1, 2))

    def test_plan_reports_cached_scenes(self):
        from pipelines.render import pipeline
        proj = self.tmp / "proj"
        (proj / "public" / "lotus" / "ep" / "render.json").write_text(__import__("json").dumps(self.d))
        prof = {"name": "standard", "crf": 18, "x264_preset": "medium"}
        p = pipeline.plan("ep", profile=prof, project=proj)
        self.assertEqual([s["cached"] for s in p["scenes"]], [False, False, False])
        seg = self.tmp / "seg.mp4"
        seg.write_bytes(b"x")
        cache.put(p["scenes"][1]["key"], seg, episode="ep", scene=p["scenes"][1], profile="standard")
        self.assertEqual([s["cached"] for s in pipeline.plan("ep", profile=prof, project=proj)["scenes"]], [False, True, False])


if __name__ == "__main__":
    unittest.main()
