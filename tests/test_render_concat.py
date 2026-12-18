"""Lossless concat of same-codec segments, audio mux, and frame-accurate verification against a reference."""
import unittest

from pipelines.render import ffm, pipeline, synth
from pipelines.render.util import FFMPEG, ffprobe, run, stream, video_frames
from tests.test_render_kit import RenderTestCase

ENC = ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-pix_fmt", "yuv420p"]


class ConcatTests(RenderTestCase):
    def test_segments_concat_frame_accurate(self):
        ref = synth.segment(self.tmp / "ref.mp4", dur=3.0, audio=False, w=160, h=284, crf=18)
        segs = []
        for i, (a, b) in enumerate([(0, 30), (30, 75), (75, 90)]):   # scene ranges in frames
            s = self.tmp / f"s{i}.mp4"
            run([FFMPEG, "-v", "error", "-y", "-i", str(ref), "-vf", f"trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS", *ENC, str(s)])
            segs.append(s)
        out = ffm.concat(segs, self.tmp / "cat.mp4")
        self.assertEqual(video_frames(out), 90)
        v = pipeline.verify(ref, out)
        self.assertTrue(v["ok"], v)
        self.assertGreater(v["ssim_min"], 0.95)
        # a one-frame shift is caught by the frame count and the SSIM check
        shifted = self.tmp / "shift.mp4"
        run([FFMPEG, "-v", "error", "-y", "-i", str(ref), "-vf", "trim=start_frame=1,setpts=PTS-STARTPTS", *ENC, str(shifted)])
        self.assertFalse(pipeline.verify(ref, shifted)["ok"])

    def test_mismatched_segments_refused_and_audio_mux(self):
        a = synth.segment(self.tmp / "a.mp4", dur=1.0, audio=False)
        b = synth.segment(self.tmp / "b.mp4", dur=1.0, audio=False, w=120, h=212)
        with self.assertRaises(ValueError):
            ffm.concat([a, b], self.tmp / "x.mp4")
        wav = self.tmp / "a.wav"
        run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=500:d=0.6", str(wav)])   # shorter than video: padded
        out = ffm.mux_audio(a, wav, self.tmp / "m.mp4", audio_bitrate="96k")
        p = ffprobe(out)
        self.assertAlmostEqual(float(stream(p, "audio")["duration"]), float(stream(p, "video")["duration"]), delta=0.05)


if __name__ == "__main__":
    unittest.main()
