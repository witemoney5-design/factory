"""T-064 sound: every SFX, ambience and music bed is synthesised here with numpy (original, no third-party
samples; licence: ours, CC0-equivalent). Dialogue comes from the voice tracks. The mix ducks the beds
under speech (sidechain envelope) and is loudness-normalised with ffmpeg loudnorm.

  python sound.py <edl.json> <out.wav>
"""
import json, subprocess, sys, wave
from pathlib import Path
import numpy as np

SR = 48000
rng = np.random.default_rng(11)


def read_wav(p):
    out = Path("/tmp/claude-0/s/674535328363/scratchpad") / (Path(p).stem + ".48k.wav")
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(p), "-ar", str(SR), "-ac", "1", str(out)], check=True)
    with wave.open(str(out)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768


def write_wav(p, x):
    x = np.clip(x, -1, 1)
    with wave.open(str(p), "w") as w:
        w.setnchannels(2 if x.ndim == 2 else 1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def lp(x, a):  # one-pole low-pass, a in (0,1): smaller = darker
    from scipy.signal import lfilter
    return lfilter([a], [1, a - 1], x)


def hp(x, a): return x - lp(x, a)


def env(n, att, rel):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(att, 1e-4)) * np.exp(-t / rel)


def bell(dur=4.0, f0=196.0):
    n = int(dur * SR); t = np.arange(n) / SR
    parts = [(0.5, 1.0, 3.5), (1.0, 0.8, 2.5), (1.19, 0.5, 2.0), (1.56, 0.35, 1.5), (2.0, 0.3, 1.2), (2.74, 0.2, 0.8), (3.0, 0.12, 0.6)]
    x = sum(a * np.sin(2 * np.pi * f0 * r * t + rng.random() * 6) * np.exp(-t / d) for r, a, d in parts)
    return 0.25 * x * np.minimum(1, t / 0.004)


def shimmer(dur=2.2):
    n = int(dur * SR); t = np.arange(n) / SR
    x = np.zeros(n)
    for k in range(9):
        f = 880 * 2 ** (rng.integers(0, 24) / 12)
        on = rng.random() * dur * 0.6
        e = np.where(t > on, np.exp(-(t - on) / 0.6) * np.minimum(1, (t - on) / 0.01), 0)
        x += 0.07 * np.sin(2 * np.pi * f * t) * e
    air = hp(rng.standard_normal(n), 0.3) * 0.03 * np.sin(np.pi * t / dur) ** 2
    return x + air


def sputter():
    """a gas lamp dying: a fizz, a soft pop, a dull thunk"""
    n = int(0.5 * SR); t = np.arange(n) / SR
    fizz = hp(rng.standard_normal(n), 0.5) * np.exp(-t / 0.12) * 0.12
    pop = lp(rng.standard_normal(n), 0.2) * np.exp(-t / 0.02) * 0.5
    thunk = np.sin(2 * np.pi * 70 * t) * np.exp(-t / 0.08) * 0.35
    return fizz + pop + thunk


def step():
    n = int(0.18 * SR); t = np.arange(n) / SR
    return (lp(rng.standard_normal(n), 0.35) * np.exp(-t / 0.025) * 0.35 + np.sin(2 * np.pi * 110 * t) * np.exp(-t / 0.03) * 0.15)


def heartbeat():
    n = int(0.9 * SR); t = np.arange(n) / SR
    def thump(t0, a):
        u = np.clip(t - t0, 0, None)
        return a * np.sin(2 * np.pi * 52 * u) * np.exp(-u / 0.09) * (t >= t0)
    return thump(0, 0.6) + thump(0.28, 0.4)


def sting(dur=3.0):
    n = int(dur * SR); t = np.arange(n) / SR
    boom = np.sin(2 * np.pi * (38 + 10 * np.exp(-t / 0.3)) * t) * np.exp(-t / 1.2) * 0.6
    sub = lp(rng.standard_normal(n), 0.02) * np.exp(-t / 1.5) * 1.5
    return boom + sub


def ambience(dur):
    """night city: low wind, a distant hum of thousands of gas lamps, faint far-off chains."""
    n = int(dur * SR); t = np.arange(n) / SR
    wind = lp(rng.standard_normal(n), 0.004) * 6 * (0.7 + 0.3 * np.sin(2 * np.pi * t / 7.3))
    hiss = hp(rng.standard_normal(n), 0.6) * 0.004
    hum = 0.01 * np.sin(2 * np.pi * 55 * t) + 0.005 * np.sin(2 * np.pi * 110.4 * t)
    return wind * 0.06 + hiss + hum


def pad(dur, root=55.0):
    """music bed: a slow minor drone (root, minor third, fifth) with beating partials, swelling."""
    n = int(dur * SR); t = np.arange(n) / SR
    x = np.zeros(n)
    for r, a in ((1, 0.5), (1.5, 0.3), (2, 0.25), (2.378, 0.18), (3, 0.1), (4.757, 0.05)):
        for det in (-0.6, 0.6):
            x += a * np.sin(2 * np.pi * (root * r + det) * t + rng.random() * 6)
    x = lp(x, 0.08)
    return 0.05 * x * (0.6 + 0.4 * np.sin(2 * np.pi * t / 11 - 1.5))


def place(bus, x, at, gain=1.0):
    i = int(at * SR)
    if i >= len(bus): return
    m = min(len(x), len(bus) - i); bus[i:i + m] += gain * x[:m]


def main(edl_path, out):
    edl = json.loads(Path(edl_path).read_text())
    dur = edl["duration_s"]; n = int(dur * SR)
    dlg, sfx, bed = np.zeros(n), np.zeros(n), np.zeros(n)
    for l in edl["lines"]:
        x = read_wav(l["wav"])
        if l.get("fx") == "many":  # the voice in the dark: the take doubled, ~3 semitones down at 30%, slight delay
            low = read_wav(l["wav_low"]); x2 = np.zeros(max(len(x), len(low) + 960)); x2[:len(x)] += x; x2[960:960 + len(low)] += 0.3 * low
            x = x2 * 1.1
        place(dlg, x, l["at"], l.get("gain", 1.0))
    S = {"bell": bell, "shimmer": shimmer, "sputter": sputter, "step": step, "heartbeat": heartbeat, "sting": sting}
    for e in edl["sfx"]:
        place(sfx, S[e["kind"]](), e["at"], e.get("gain", 1.0))
    for s in edl["beds"]:
        i0, i1 = int(s["from"] * SR), int(s["to"] * SR)
        x = (ambience if s["kind"] == "ambience" else pad)(s["to"] - s["from"]) * s.get("gain", 1.0)
        fade = np.minimum(1, np.minimum(np.arange(len(x)), len(x) - np.arange(len(x))) / (0.4 * SR))
        bed[i0:i0 + len(x)] += (x * fade)[: max(0, n - i0)]
    # ducking: beds drop ~9 dB under speech (attack 40 ms, release 300 ms)
    e = np.abs(dlg); from scipy.ndimage import maximum_filter1d
    e = maximum_filter1d(e, int(0.05 * SR)); g = np.clip(e / 0.05, 0, 1)
    g = lp(lp(g, 1 / (0.15 * SR)), 1 / (0.15 * SR))
    duck = 1 - 0.65 * np.clip(g, 0, 1)
    mix = dlg + sfx * 0.8 + bed * duck
    # mastering (v2): v1's single-pass loudnorm landed at -16.2 LUFS with -0.1 dBTP. Now: measure, apply gain,
    # soft-limit peaks (oversampled tanh knee, ceiling -3.5 dBFS: AAC adds up to ~2 dB of true peak), re-measure; 4 passes converge to ~-14 LUFS.
    tmp = Path(out).with_suffix(".pre.wav")
    mix = mix / (np.abs(mix).max() + 1e-9) * 0.5
    for _ in range(4):
        write_wav(tmp, mix)
        lufs = measure_lufs(tmp)
        mix = soft_limit(mix * 10 ** ((-14.0 - lufs) / 20), ceiling=10 ** (-3.5 / 20))
    write_wav(out, mix)
    print("master LUFS", round(measure_lufs(out), 2), "peak dBFS", round(20 * np.log10(np.abs(mix).max()), 2))
    print("mixed", out, round(dur, 2))


def measure_lufs(p):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(p), "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True)
    import re
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)[-1])


def soft_limit(x, ceiling=0.79, knee=0.6):
    """Linear below knee*ceiling, tanh-compressed above, never exceeding ceiling (4x oversampled to keep true peak down)."""
    from scipy.signal import resample_poly
    up = resample_poly(x, 4, 1)
    t = knee * ceiling; a = np.abs(up)
    over = a > t
    up[over] = np.sign(up[over]) * (t + (ceiling - t) * np.tanh((a[over] - t) / (ceiling - t)))
    y = resample_poly(up, 1, 4)
    return np.clip(y, -ceiling, ceiling)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
