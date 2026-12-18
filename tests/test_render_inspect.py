"""Media inspection on tiny ffmpeg-made clips: black, frozen, loudness, A/V mismatch, format, corruption."""
import unittest

from pipelines.render import inspect as ins, synth
from pipelines.render.util import FFMPEG, run
from tests.test_render_kit import RenderTestCase

SMALL = {"width": 108, "height": 192, "min_duration_s": 1}


class InspectTests(RenderTestCase):
    def test_black_and_frozen_segments_found(self):
        f = synth.inspect_clip(self.tmp / "c.mp4", ok_s=1.0, black_s=1.5, frozen_s=2.5)
        r = ins.inspect(f, targets_override=SMALL)
        m = r["measured"]
        self.assertEqual(len(m["black_segments"]), 1)
        self.assertAlmostEqual(m["black_segments"][0]["start"], 1.0, delta=0.1)
        self.assertAlmostEqual(m["black_segments"][0]["duration"], 1.5, delta=0.1)
        # the black segment itself is also a freeze; the still frame after it is the 2.5 s hold
        holds = sorted(h["duration"] for h in m["holds"])
        self.assertTrue(any(2.0 <= h <= 2.6 for h in holds), holds)   # the 2.5 s still frame (encoder noise trims it slightly)
        self.assertIn("black segment", " ".join(r["failures"]))   # 1.5 s > black_max_s 1.0
        self.assertFalse(any("frozen" in x for x in r["failures"]))  # holds under freeze_max_s are allowed
        r2 = ins.inspect(f, targets_override={**SMALL, "freeze_max_s": 1.0})
        self.assertTrue(any("frozen" in x for x in r2["failures"]))

    def test_loudness_resolution_and_good_clip(self):
        f = synth.segment(self.tmp / "s.mp4", dur=6.0)
        r = ins.inspect(f, targets_override={**SMALL, "loudness_tolerance_lu": 50})
        self.assertTrue(r["ok"], r["failures"])
        self.assertIsNotNone(r["measured"]["integrated_lufs"])
        r2 = ins.inspect(f)   # default target is 1080x1920 at -14 LUFS
        self.assertTrue(any("resolution" in x for x in r2["failures"]))
        quiet = self.tmp / "q.mp4"
        run([FFMPEG, "-v", "error", "-y", "-i", str(f), "-c:v", "copy", "-af", "volume=-30dB", "-c:a", "aac", str(quiet)])
        r3 = ins.inspect(quiet, targets_override=SMALL)
        self.assertTrue(any("loudness" in x for x in r3["failures"]))

    def test_av_mismatch_missing_audio_and_corruption(self):
        v = synth.segment(self.tmp / "v.mp4", dur=3.0, audio=False)
        r = ins.inspect(v, targets_override=SMALL)
        self.assertIn("no audio stream", r["failures"])
        mm = self.tmp / "mm.mp4"
        run([FFMPEG, "-v", "error", "-y", "-i", str(v), "-f", "lavfi", "-i", "sine=f=300:d=2", "-c:v", "copy", "-c:a", "aac", str(mm)])
        r2 = ins.inspect(mm, targets_override=SMALL)
        self.assertTrue(any("mismatch" in x for x in r2["failures"]), r2["failures"])
        bad = self.tmp / "bad.mp4"
        data = bytearray(synth.segment(self.tmp / "g.mp4", dur=3.0).read_bytes())
        for i in range(len(data) // 3, len(data) // 3 + 4000, 7):   # flip bytes inside the media data
            data[i] ^= 0xFF
        bad.write_bytes(bytes(data))
        r3 = ins.inspect(bad, targets_override={**SMALL, "loudness_tolerance_lu": 50})
        self.assertFalse(r3["ok"])
        self.assertTrue(any("decode errors" in x or "unreadable" in x for x in r3["failures"]), r3["failures"])


if __name__ == "__main__":
    unittest.main()
