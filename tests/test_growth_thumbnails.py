"""Thumbnails: frame choice (dark and mid-transition frames rejected), sizes, safe zone, mobile readability, font licence."""
from __future__ import annotations

import unittest
from pathlib import Path

from pipelines.growth import media, thumbnails as T
from tests.test_growth_kit import HAVE_FFMPEG, SPEC, GrowthCase, make_video


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg not installed")
class Thumbnails(GrowthCase):
    def test_cover_and_long_layouts_pass_checks(self):
        v = make_video(self.tmp / "v.mp4", seconds=4)
        res = T.make(v, self.tmp / "out", SPEC, ["cover", "long"], duration=4.0, timeline=None)
        for kind, size in (("cover", (1080, 1920)), ("long", (1280, 720))):
            r = res[kind]
            pr = media.probe(r["path"])
            self.assertEqual((pr["width"], pr["height"]), size)
            c = r["checks"]
            self.assertTrue(c["safe_zone"]["ok"], c)
            self.assertTrue(c["contrast"]["ok"], c)
            self.assertGreaterEqual(c["contrast"]["ratio"], 4.5)
            self.assertTrue(c["text_size"]["ok"], c)
            self.assertIn("edge_density", c)
            self.assertEqual(r["text"], "THREE SLOW KNOCKS")
            self.assertEqual(r["font"]["licence"], "SIL OFL 1.1")

    def test_dark_frames_are_rejected(self):
        v = make_video(self.tmp / "d.mp4", seconds=4, dark_until=2.0)
        cands = T.rank_candidates(v, 4.0, None)
        dark = [c for c in cands if c["t"] < 1.9]
        self.assertTrue(dark and all("dark" in c["rejected"] for c in dark))
        self.assertGreater(cands[0]["t"], 2.0)   # the best candidate is a lit frame

    def test_mid_transition_rejected_and_timeline_character_preferred(self):
        v = make_video(self.tmp / "d.mp4", seconds=4, dark_until=2.0)
        tl = {"shots": [{"start": 0.0, "end": 2.0, "lotus": "absent"}, {"start": 2.0, "end": 4.0, "lotus": "narrate"}]}
        cands = T.rank_candidates(v, 4.0, tl)
        lit = [c for c in cands if not c["rejected"]]
        self.assertTrue(lit and all(c["character"] for c in lit))
        # a frame right at the cut (0.25 s either side) counts as mid-transition
        frames, w, h = T.sample_frames(v, 4.0)
        i = 2 * T.SAMPLE_FPS
        self.assertGreater(max(media.mean_abs_diff(frames[i - 1], frames[i]), media.mean_abs_diff(frames[i], frames[i + 1])),
                           T.TRANSITION_MAD)

    def test_contrast_maths(self):
        self.assertAlmostEqual(media.contrast_ratio(255, 0), 21.0, places=1)
        self.assertAlmostEqual(media.contrast_ratio(128, 128), 1.0, places=3)

    def test_text_is_short_and_grounded(self):
        self.assertEqual(T.thumbnail_text({"title": "The Probe That Answered First"}), "PROBE THAT ANSWERED FIRST")
        self.assertEqual(T.thumbnail_text({"title": "Embers, Episode 3: What the Eye Sees", "series": {"title": "Embers", "episode": 3}}),
                         "WHAT THE EYE SEES")
        self.assertLessEqual(len(T.thumbnail_text({"title": "One Two Three Four Five Six Seven"}).split()), 4)

    def test_font_licence_recorded(self):
        f = T.font()
        self.assertTrue(Path(f["file"]).exists())
        self.assertIn("OFL", Path(f["licence_record"]).read_text(errors="replace"))


if __name__ == "__main__":
    unittest.main()
