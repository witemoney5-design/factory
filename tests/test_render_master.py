"""Loudness mastering: two-pass loudnorm lands on target, true peak under the ceiling, video copied bit for bit."""
import unittest

from pipelines.render import master, synth
from pipelines.render.util import FFMPEG, run
from tests.test_render_kit import RenderTestCase


class MasterTests(RenderTestCase):
    def test_quiet_clip_mastered_to_target(self):
        v = synth.segment(self.tmp / "v.mp4", dur=6.0, audio=False)
        src = self.tmp / "quiet.mp4"
        run([FFMPEG, "-v", "error", "-y", "-i", str(v), "-f", "lavfi", "-i", "sine=f=330:d=6,volume=0.03,tremolo=f=2:d=0.8",
             "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-shortest", str(src)])
        before = master.measure(src)
        self.assertLess(before["integrated_lufs"], -25)
        r = master.master(src, self.tmp / "out.mp4")
        self.assertTrue(r["ok"], r)
        self.assertTrue(r["video_copied"])
        self.assertAlmostEqual(r["after"]["integrated_lufs"], -14.0, delta=1.0)
        self.assertLessEqual(r["after"]["true_peak_dbtp"], -1.0)
        with self.assertRaises(ValueError):
            master.master(src, src)


if __name__ == "__main__":
    unittest.main()
