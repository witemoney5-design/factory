"""Strict visual QC on synthetic clips: real local motion passes; slideshow, static mouth and floating fail."""
import unittest

from pipelines.render import synth, visual_qc as vq
from tests.test_render_kit import RenderTestCase


class VisualQCTests(RenderTestCase):
    def test_local_motion_passes_and_slideshow_fails(self):
        local = synth.local_motion_clip(self.tmp / "l.mp4", w=270, h=480, dur=3.0)
        r = vq.qc(local, loudness=False)
        for k in ("whole_frame_bounce", "slideshow_static", "still_image_cuts"):
            self.assertTrue(r["checks"][k]["ok"], (k, r["summary"][k]))
        slides = synth.slideshow_clip(self.tmp / "s.mp4", w=270, h=480, per=2.0, n=3)
        r2 = vq.qc(slides, loudness=False)
        self.assertEqual(r2["checks"]["slideshow_static"]["ok"], False, r2["summary"])
        self.assertEqual(r2["checks"]["whole_frame_bounce"]["ok"], False, r2["summary"])
        self.assertGreaterEqual(r2["checks"]["still_image_cuts"]["cuts"], 2)
        self.assertEqual(r2["checks"]["still_image_cuts"]["ok"], False, r2["summary"]["still_image_cuts"])

    def test_mouth_and_sync(self):
        f, tr, sp = synth.mouth_clip(self.tmp / "t.mp4", talking=True, w=270, h=480, dur=5.0, speech=((0.8, 2.2), (3.0, 4.4)))
        r = vq.qc(f, mouth_track=tr, speech=sp, loudness=False)
        self.assertTrue(r["checks"]["static_mouth"]["ok"], r["summary"]["static_mouth"])
        self.assertTrue(r["checks"]["av_sync"]["ok"], r["summary"]["av_sync"])
        self.assertLessEqual(abs(r["checks"]["av_sync"]["lipsync_lag_ms"]), 34)
        f2, tr2, sp2 = synth.mouth_clip(self.tmp / "s.mp4", talking=False, w=270, h=480, dur=5.0, speech=((0.8, 2.2), (3.0, 4.4)))
        self.assertFalse(vq.qc(f2, mouth_track=tr2, speech=sp2, loudness=False)["checks"]["static_mouth"]["ok"])

    def test_floating_needs_contact_shadow(self):
        f, box = synth.grounded_clip(self.tmp / "g.mp4", shadow=True, w=270, h=480, dur=2.0)
        self.assertTrue(vq.qc(f, char_track=box, loudness=False)["checks"]["floating"]["ok"])
        f2, box2 = synth.grounded_clip(self.tmp / "f.mp4", shadow=False, w=270, h=480, dur=2.0)
        self.assertFalse(vq.qc(f2, char_track=box2, loudness=False)["checks"]["floating"]["ok"])

    def test_speech_from_visemes(self):
        sp, ch = vq.speech_from_visemes([{"t": 0, "v": "X"}, {"t": 0.5, "v": "A"}, {"t": 0.7, "v": "C"}, {"t": 1.0, "v": "X"},
                                         {"t": 2.0, "v": "B"}], 3.0)
        self.assertEqual(sp, [[0.5, 1.0], [2.0, 3.0]])
        self.assertEqual(ch, [0.5, 0.7, 1.0, 2.0])


if __name__ == "__main__":
    unittest.main()
