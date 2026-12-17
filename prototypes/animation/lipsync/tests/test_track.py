"""Tests for the lip-sync and performance director (stdlib unittest; numpy; Rhubarb if installed).

    cd /home/user/factory && python3 -m unittest discover -s prototypes/animation/lipsync/tests -t .
"""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from prototypes.animation.lipsync import audio, g2p, perform, visemes
from prototypes.animation.lipsync.profiles import PROFILES, profile

FIX = Path(__file__).resolve().parent / "fixtures"
WAV = FIX / "hello.wav"
TEXT = "Hello, I'm Lotus. I collect the stories nobody finished telling."
CANON = json.loads((Path(__file__).resolve().parents[3] / "storyteller" / "canon" / "lotus.json").read_text())
HAVE_RHUBARB = Path(visemes.RHUBARB).exists() or shutil.which("rhubarb")
LISTS = ("visemes", "blinks", "brows", "gaze", "head", "breath", "expression", "gesture", "emphasis")


@unittest.skipUnless(HAVE_RHUBARB, "Rhubarb Lip Sync not installed")
class TrackFromFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="lipsync-test-")
        cls.track, cls.report = perform.build(str(WAV), TEXT, "horror", seed=7, workdir=cls.tmp)
        x, rate = audio.read_wav(WAV)
        cls.env = audio.envelope(x, rate)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_schema(self):
        t = self.track
        for k in ("version", "fps", "duration_s", "audio", "text", "genre", "words") + LISTS:
            self.assertIn(k, t)
        self.assertEqual(t["version"], 1)
        self.assertEqual(t["fps"], 30)
        self.assertAlmostEqual(t["duration_s"], 4.45, places=2)
        json.dumps(t)  # serialisable
        for v in t["visemes"]:
            self.assertIn(v["v"], "ABCDEFGHX")
            self.assertTrue(0 <= v["amt"] <= 1)
        for e in t["expression"]:
            self.assertIn(e["v"], CANON["expressions"])
        for g in t["gesture"]:
            self.assertIn(g["v"], CANON["gestures"])
            self.assertGreaterEqual(g["dur"], 0)
        for h in t["head"]:
            self.assertLessEqual(abs(h["yaw"]), 12)
            self.assertLessEqual(abs(h["pitch"]), 8)
            self.assertLessEqual(abs(h["roll"]), 6)
        for g in t["gaze"]:
            self.assertTrue(-1 <= g["x"] <= 1 and -1 <= g["y"] <= 1)
        for b in t["breath"]:
            self.assertIn(b["phase"], ("in", "out", "rest"))
        self.assertEqual([w["w"] for w in t["words"]][:3], ["Hello", "I'm", "Lotus"])

    def test_sorted_keys(self):
        t = self.track
        for k in LISTS:
            ts = [e["t"] for e in t[k]]
            self.assertEqual(ts, sorted(ts), k)
            self.assertTrue(all(0 <= x <= t["duration_s"] + 1e-6 for x in ts), k)
        vt = [v["t"] for v in t["visemes"]]
        self.assertTrue(all(a < b for a, b in zip(vt, vt[1:])), "viseme keys strictly increasing")
        self.assertEqual(vt[0], 0.0)
        w0 = [w["t0"] for w in t["words"]]
        self.assertEqual(w0, sorted(w0))
        self.assertTrue(all(w["t1"] >= w["t0"] for w in t["words"]))

    def test_mouth_at_rest_in_silence(self):
        t = self.track
        keys = t["visemes"]

        def shape_at(x):
            cur = keys[0]["v"]
            for k in keys:
                if k["t"] <= x + 1e-9:
                    cur = k["v"]
            return cur
        sil = audio.silences(self.env, min_len=0.2)
        self.assertGreaterEqual(len(sil), 2)  # lead-in, sentence gap, tail
        for a, b in sil:
            for x in np.arange(a + 0.07, b - 0.07, 0.033):
                self.assertIn(shape_at(x), "XA", f"mouth moving in silence at {x:.2f}s")

    def test_mouth_moves_while_speaking(self):
        changes = [v for v in self.track["visemes"] if 0.3 < v["t"] < 4.1]
        self.assertGreater(len(changes), 15)
        self.assertGreater(len({v["v"] for v in changes}), 4)

    def test_min_hold_two_frames(self):
        vt = [v["t"] for v in self.track["visemes"]] + [self.track["duration_s"]]
        holds = [round((b - a) * 30) for a, b in zip(vt[1:-2], vt[2:-1])]
        self.assertGreaterEqual(min(holds), 2)

    def test_bilabials_closed(self):
        # every Kokoro P/B/M has a closed mouth within +-2 frames (after the measured offset)
        tim = json.loads((FIX / "narration.timing.json").read_text())
        off = self.report["kokoro_offset_s"]
        keys = self.track["visemes"]
        for p in tim["phones"]:
            if p["ph"] in ("P", "B", "M"):
                a, b = p["t0"] + off - 0.07, p["t1"] + off + 0.07
                inside = [k for k in keys if a <= k["t"] <= b]
                before = [k for k in keys if k["t"] < a][-1:]
                self.assertIn("A", [k["v"] for k in before + inside], f"{p['ipa']} in {p['w']} at {p['t0']}")

    def test_blinks_avoid_emphasis(self):
        for b in self.track["blinks"]:
            for e in self.track["emphasis"]:
                self.assertGreater(abs(b["t"] - e["t"]), profile("horror")["emphasis_guard_s"] - 1e-6)

    def test_deterministic(self):
        t2, _ = perform.build(str(WAV), TEXT, "horror", seed=7, workdir=self.tmp)
        self.assertEqual(json.dumps(self.track), json.dumps(t2))


class BlinkStatistics(unittest.TestCase):
    """Blink channel on long synthetic timelines: 2..6 blinks in every 10 s window, irregular intervals."""

    def _sents(self, dur):
        sents, t = [], 0.4
        while t < dur - 2:
            ln = 1.5 + (int(t * 7) % 5) * 0.6
            sents.append({"t0": t, "t1": min(dur - 0.5, t + ln), "end": ".", "words": [], "text": "x"})
            t += ln + 0.4
        pauses = [(a["t1"], b["t0"]) for a, b in zip(sents, sents[1:])]
        return sents, pauses

    def test_rates_all_genres(self):
        for genre in PROFILES:
            p = profile(genre)
            for seed in range(6):
                rng = np.random.default_rng(seed)
                dur = 40.0
                sents, pauses = self._sents(dur)
                emph = [{"t": s["t0"] + 0.5, "strength": 0.8} for s in sents[::2]]
                bl = perform.blink_channel(rng, dur, pauses, emph, sents, p)
                ts = [b["t"] for b in bl]
                for a in np.arange(0, dur - 10 + 1e-9, 0.5):
                    n = sum(a <= x < a + 10 for x in ts)
                    self.assertTrue(2 <= n <= 6, f"{genre} seed {seed} window {a}: {n}")
                iv = np.diff(ts)
                self.assertGreater(np.std(iv) / np.mean(iv), 0.15, f"{genre}: intervals too regular")
                for b in bl:
                    self.assertTrue(p["blink_dur"][0] * 0.8 - 1e-6 <= b["dur"] <= p["blink_dur"][1] + 1e-6)

    def test_blinks_favour_phrase_boundaries(self):
        p = profile("horror")
        near = total = 0
        for seed in range(8):
            sents, pauses = self._sents(40.0)
            bl = perform.blink_channel(np.random.default_rng(seed), 40.0, pauses, [], sents, p)
            total += len(bl)
            near += sum(any(a - 0.05 <= b["t"] <= a + 0.4 for a, _ in pauses) for b in bl)
        self.assertGreater(near / total, 0.4)


class Rules(unittest.TestCase):
    def test_g2p_shapes(self):
        # "mow" then "pa": m -> closed, oʊ -> rounded then puckered, p -> lips shut before the release
        toks = [{"p": "$", "f0": 0, "f1": 8}, {"p": "m", "f0": 8, "f1": 12}, {"p": "ˈ", "f0": 12, "f1": 13},
                {"p": "o", "f0": 13, "f1": 18}, {"p": "ʊ", "f0": 18, "f1": 22}, {"p": " ", "f0": 22, "f1": 30},
                {"p": "p", "f0": 30, "f1": 32}, {"p": "ɑ", "f0": 32, "f1": 38}, {"p": "$", "f0": 38, "f1": 50}]
        ph = g2p.phones_from_chunk({"tokens": toks}, 0.0, 0.025)
        self.assertEqual([p["ph"] for p in ph], ["sil", "M", "OW", "P", "AA", "sil"])
        self.assertEqual(ph[2]["stress"], 2)
        s = g2p.shapes_from_phones(ph, 1.4)
        self.assertEqual(s[25], "A")  # m
        self.assertIn("E", s[33:45])  # o of oʊ
        self.assertIn("F", s[45:60])  # ʊ of oʊ
        p_on = int(round(ph[3]["t0"] * 100))
        self.assertEqual(s[p_on - 2], "A")  # closure before the p release
        self.assertIn("D", s[p_on + 5:p_on + 20])  # ɑ wide open
        self.assertTrue(all(x == "X" for x in s[0:15]))

    def test_smoothing(self):
        f = list("XXXXBCBAEEEEDXXXX")
        out = visemes.smooth(f, min_hold=2, anticipate=1)
        runs = g2p.to_runs(out)
        self.assertTrue(all(b - a >= 2 for a, b, _ in runs[1:-1]))
        self.assertIn("A", out)  # the closure survives
        self.assertEqual(out.index("A"), f.index("A") - 1 if out.count("A") == 1 else out.index("A"))

    def test_profiles_change_amplitudes(self):
        h, c = profile("horror"), profile("comedy")
        self.assertLess(h["open_scale"], c["open_scale"])
        self.assertLess(h["brow_raise_amt"], c["brow_raise_amt"])
        self.assertGreater(h["brow_furrow_amt"], c["brow_furrow_amt"])
        self.assertLess(h["nod_deg"], c["nod_deg"])
        for g in PROFILES:
            self.assertTrue(2.0 <= profile(g)["blink_rate"] <= 6.0)


if __name__ == "__main__":
    unittest.main()
