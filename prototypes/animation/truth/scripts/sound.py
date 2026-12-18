"""T-069 sound for "The Christmas Truce, 1914": every sound is synthesised here (no recordings, no samples).

- wind: low-passed noise with slow gusts;
- distant carol: the melody of "Stille Nacht" (Franz Gruber, 1818; public domain) hummed by a small synthetic
  male choir (detuned voices, "mm" formant, vibrato), low-passed and reverberated so it sounds far across the wire;
- boots in mud: squelch (filtered noise burst + low suction tone) at given times;
- distant guns for the "fighting went on" beat: low thumps with rumble;
- the narration (Kokoro af_heart chunks) placed at the planned times; beds duck under speech.
Mastering: gain + 4x-oversampled soft limiter iterated to about -14 LUFS (ceiling -3.5 dBFS: AAC adds true peak);
the final mp4 then goes through `python3 -m pipelines.render.master`.

    python sound.py edl.json out.wav
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "city" / "scripts"))
from sound import SR, read_wav, write_wav, lp, hp, measure_lufs, soft_limit  # noqa: E402  (T-064 helpers)

rng = np.random.default_rng(1914)

# Stille Nacht (Gruber 1818, public domain): (note, eighths) in C major, 6/8. Notes as semitones from C4.
N = {"C4": 0, "D4": 2, "E4": 4, "F4": 5, "G4": 7, "A4": 9, "B4": 11, "C5": 12, "D5": 14, "E5": 16, "F5": 17}
MELODY = ([("G4", 3), ("A4", 1), ("G4", 2), ("E4", 6)] * 2 +
          [("D5", 4), ("D5", 2), ("B4", 6), ("C5", 4), ("C5", 2), ("G4", 6)] +
          [("A4", 4), ("A4", 2), ("C5", 3), ("B4", 1), ("A4", 2), ("G4", 3), ("A4", 1), ("G4", 2), ("E4", 6)] * 2 +
          [("D5", 4), ("D5", 2), ("F5", 3), ("D5", 1), ("B4", 2), ("C5", 6), ("E5", 6),
           ("C5", 3), ("G4", 1), ("E4", 2), ("G4", 3), ("F4", 1), ("D4", 2), ("C4", 12)])


def wind(dur):
    n = int(dur * SR); t = np.arange(n) / SR
    gust = 0.6 + 0.4 * np.sin(2 * np.pi * t / 9.1) * np.sin(2 * np.pi * t / 3.7 + 1)
    w = lp(rng.standard_normal(n), 0.006) * 7 * gust
    whistle = lp(hp(rng.standard_normal(n), 0.3), 0.05) * 0.4 * np.clip(gust - 0.7, 0, 1)
    return w * 0.07 + whistle * 0.05


def hum_voice(f, n, vib_ph):
    t = np.arange(n) / SR
    f_t = f * (1 + 0.006 * np.sin(2 * np.pi * 5.1 * t + vib_ph))
    ph = 2 * np.pi * np.cumsum(f_t) / SR
    # "mm": strong fundamental, weak upper harmonics (closed mouth)
    return sum((0.8 ** k) * np.sin(k * ph) for k in range(1, 6)) * (1.0 / 2.5)


def carol(dur, eighth=0.4, transpose=-12 - 2):
    """Hummed melody (male choir an octave down, in Bb), repeated to fill dur; far away (dark, reverberant)."""
    n = int(dur * SR); out = np.zeros(n + SR * 4)
    t = 0.0; i = 0
    while t < dur:
        note, e = MELODY[i % len(MELODY)]; i += 1
        d = e * eighth; m = int(d * SR)
        f = 261.63 * 2 ** ((N[note] + transpose) / 12)
        a = np.minimum(1, np.arange(m) / (0.12 * SR)) * np.minimum(1, (m - np.arange(m)) / (0.18 * SR))
        s = int(t * SR)
        for v, det in enumerate((-0.004, 0.0, 0.005, 0.009)):
            seg = hum_voice(f * (1 + det), m, v * 1.7) * a * (0.9 if v else 1.0)
            out[s:s + m] += seg[: max(0, len(out) - s)]
        t += d
    out = lp(lp(out, 0.05), 0.08)
    # far-field reverb: convolve with a decaying noise tail (2.5 s)
    ir_n = int(2.5 * SR); ir = rng.standard_normal(ir_n) * np.exp(-np.arange(ir_n) / (0.7 * SR)); ir[0] = 6
    from scipy.signal import fftconvolve
    wet = fftconvolve(out, ir)[: len(out)]
    y = (0.25 * out + wet / np.abs(wet).max() * np.abs(out).max() * 0.9)[:n]
    return y / (np.abs(y).max() + 1e-9)


def squelch():
    n = int(0.32 * SR); t = np.arange(n) / SR
    burst = lp(rng.standard_normal(n), 0.08) * np.exp(-t / 0.05) * 1.6
    suck = np.sin(2 * np.pi * (90 + 60 * np.exp(-t / 0.06)) * t) * np.exp(-((t - 0.12) / 0.06) ** 2) * 0.35
    slap = lp(rng.standard_normal(n), 0.3) * np.exp(-t / 0.012) * 0.4
    return burst + suck + slap


def gun():
    n = int(2.2 * SR); t = np.arange(n) / SR
    thump = np.sin(2 * np.pi * (48 + 30 * np.exp(-t / 0.08)) * t) * np.exp(-t / 0.25)
    rumble = lp(rng.standard_normal(n), 0.004) * 9 * np.exp(-t / 0.8)
    return lp(thump * 0.9 + rumble * 0.4, 0.05)


def place(bus, x, at, gain=1.0):
    i = int(at * SR)
    if i >= len(bus): return
    m = min(len(x), len(bus) - i)
    bus[i:i + m] += x[:m] * gain


def main(edl_path, out):
    edl = json.loads(Path(edl_path).read_text())
    dur = edl["duration_s"]; n = int(dur * SR)
    dlg = np.zeros(n); sfx = np.zeros(n); bed = np.zeros(n)
    for c in edl["narration"]:
        x = read_wav(c["wav"]); place(dlg, x, c["at"], 1.0)
    for s in edl["sfx"]:
        place(sfx, {"squelch": squelch, "gun": gun}[s["kind"]](), s["at"], s.get("gain", 1.0))
    t = np.arange(n) / SR
    bed += wind(dur) * np.interp(t, *zip(*edl["wind_gain"]))
    bed += carol(dur) * 0.05 * np.interp(t, *zip(*edl["carol_gain"]))
    # ducking under speech (attack 40 ms, release 300 ms)
    from scipy.ndimage import maximum_filter1d
    e = maximum_filter1d(np.abs(dlg), int(0.05 * SR)); g = np.clip(e / 0.05, 0, 1)
    g = lp(lp(g, 1 / (0.15 * SR)), 1 / (0.15 * SR))
    mix = dlg + sfx * 0.7 + bed * (1 - 0.55 * np.clip(g, 0, 1))
    fade = np.minimum(1, (n - np.arange(n)) / (1.5 * SR)); mix *= fade
    tmp = Path(out).with_suffix(".pre.wav")
    mix = mix / (np.abs(mix).max() + 1e-9) * 0.5
    for _ in range(4):
        write_wav(tmp, mix)
        lufs = measure_lufs(tmp)
        mix = soft_limit(mix * 10 ** ((-14.0 - lufs) / 20), ceiling=10 ** (-3.5 / 20))
    write_wav(out, mix)
    print("master LUFS", round(measure_lufs(out), 2), "peak dBFS", round(20 * np.log10(np.abs(mix).max()), 2))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
