"""Two viseme sources, their comparison against each other and the audio, fusion and co-articulation smoothing.

Sources
- Rhubarb Lip Sync 1.14.0 (MIT) on the audio with the transcript (-d) and extended shapes G, H, X. Its debug
  log also gives the words and phones PocketSphinx recognised, which serve as an independent acoustic alignment.
- Kokoro's own phoneme durations (narration.timing.json) mapped to Rhubarb shapes by the ported Rhubarb rules
  (g2p.shapes_from_phones), after a measured time-offset calibration and an energy-based silence refinement.

All internal timelines are per centisecond (index k = k/100 s).
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np

from . import audio, g2p

RHUBARB = os.environ.get("RHUBARB", "/home/user/tools/Rhubarb-Lip-Sync-1.14.0-Linux/rhubarb")
# how open each shape is (0 closed .. 1 wide); used for energy agreement and the rig's `amt`
OPENNESS = {"X": 0.0, "A": 0.0, "B": 0.25, "G": 0.2, "F": 0.3, "H": 0.55, "E": 0.6, "C": 0.75, "D": 1.0}
BILABIAL = {"P", "B", "M"}


# --- Rhubarb --------------------------------------------------------------------------------------

def run_rhubarb(wav, text, workdir=None):
    """Returns (cues [(t0, t1, shape)], words [(t0, t1, w)], phones [(t0, t1, ph)], seconds)."""
    exe = RHUBARB if Path(RHUBARB).exists() else shutil.which("rhubarb")
    if not exe:
        raise FileNotFoundError("Rhubarb not found; set RHUBARB=/path/to/rhubarb")
    tmp = Path(workdir or tempfile.mkdtemp(prefix="rhubarb-"))
    tmp.mkdir(parents=True, exist_ok=True)
    dlg, out, log = tmp / "dialog.txt", tmp / "rhubarb.json", tmp / "rhubarb.log"
    cmd = [exe, "-q", "-f", "json", "--extendedShapes", "GHX", "--logFile", str(log), "--logLevel", "Debug", "-o", str(out)]
    if text:
        dlg.write_text(text)
        cmd += ["-d", str(dlg)]
    t0 = time.time()
    subprocess.run(cmd + [str(wav)], check=True)
    secs = time.time() - t0
    cues = [(c["start"], c["end"], c["value"]) for c in json.loads(out.read_text())["mouthCues"]]
    words, phones = [], []
    for line in log.read_text().splitlines():
        m = re.search(r"##(word|rawPhone)\[([\d.]+)-([\d.]+)\]: (\S+)", line)
        if not m:
            continue
        item = (float(m.group(2)), float(m.group(3)), re.sub(r"\(\d+\)$", "", m.group(4)))
        if m.group(1) == "word" and not item[2].startswith("<"):
            words.append(item)
        elif m.group(1) == "rawPhone":
            phones.append(item)
    return cues, sorted(words), sorted(phones), secs


def cues_to_cs(cues, n):
    seq = ["X"] * n
    for a, b, s in cues:
        for k in range(int(round(a * 100)), min(n, int(round(b * 100)))):
            seq[k] = s
    return seq


# --- Kokoro timing calibration -------------------------------------------------------------------

def _predicted_loudness(phones, n):
    pred = np.zeros(n)
    for p in phones:
        v = 0.0 if p["ph"] == "sil" else (1.0 if p["ph"] in g2p.VOWELS else (0.2 if p["ph"] in ("P", "B", "T", "D", "K", "G") else 0.6))
        pred[int(p["t0"] * 100):int(p["t1"] * 100)] = v
    return pred


def estimate_offset(phones, env_db, max_cs=15):
    """Lag (s) to add to Kokoro phone times so that predicted loudness best matches the envelope
    (cross-correlation, 10 ms steps). Measured on Prototype A: -0.05 s, agreeing with Rhubarb's
    recognised word starts (Kokoro median +0.057 s later) and with energy onsets."""
    n = len(env_db)
    pred = _predicted_loudness(phones, n)
    e = np.clip((env_db - env_db.max() + 50) / 50, 0, 1)
    best = (-2.0, 0)
    for lag in range(-max_cs, max_cs + 1):
        a = pred[max(0, lag):n + min(0, lag)]
        b = e[max(0, -lag):n - max(0, lag)]
        if a.std() == 0 or b.std() == 0:
            continue
        c = float(np.corrcoef(a, b)[0, 1])
        if c > best[0]:
            best = (c, lag)
    return -best[1] / 100.0, best[0]


def shift_phones(phones, dt, total):
    out = []
    for p in phones:
        q = dict(p, t0=min(max(0.0, p["t0"] + dt), total), t1=min(max(0.0, p["t1"] + dt), total))
        if q["t1"] > q["t0"]:
            out.append(q)
    return out


def refine_silences(phones, env_db, min_len=0.08):
    """Kokoro gives a sentence-final consonant the trailing silence too ('light,' ends 0.26 s after the
    sound stops). Cut speech phones where the audio is silent for >= min_len, except bilabial closures
    (a silent P/B/M is the lips being shut, which is what we want to show)."""
    sil = audio.silences(env_db, min_len=min_len)
    out = []
    for p in phones:
        segs = [(p["t0"], p["t1"])]
        if p["ph"] != "sil" and p["ph"] not in BILABIAL:
            for a, b in sil:
                nxt = []
                for s0, s1 in segs:
                    if b <= s0 or a >= s1:
                        nxt.append((s0, s1))
                        continue
                    if a > s0:
                        nxt.append((s0, a))
                    if b < s1:
                        nxt.append((b, s1))
                segs = nxt
        if not segs:
            out.append(dict(p, ph="sil", ipa="_"))
            continue
        # keep the longest remaining piece as the phone, the rest becomes silence
        k = max(range(len(segs)), key=lambda i: segs[i][1] - segs[i][0])
        if segs[k][0] > p["t0"]:
            out.append(dict(p, ph="sil", ipa="_", t1=segs[k][0]))
        out.append(dict(p, t0=segs[k][0], t1=segs[k][1]))
        if segs[k][1] < p["t1"]:
            out.append(dict(p, ph="sil", ipa="_", t0=segs[k][1]))
    return out


# --- comparison ----------------------------------------------------------------------------------

def score(seq, env_db, ref_phones, hop=0.01):
    """Agreement of a per-cs shape sequence with the audio and with reference phones.
    - silence_rest: share of frames inside silences >= 0.15 s where the mouth is at rest/closed (X or A)
    - open_on_loud: share of the loudest 25 % of speech frames with an open shape (C, D, E, H)
    - energy_corr: Pearson correlation of shape openness with the loudness envelope (speech frames)
    - bilabial_closed: share of reference P/B/M phones with an A within the phone +-40 ms
    - rounded_on_o: share of reference OW/UW/AO/W phones with E or F within the phone +-40 ms
    """
    n = min(len(seq), len(env_db))
    seq = seq[:n]
    env = env_db[:n]
    mask, _ = audio.speech_mask(env)
    sil = np.zeros(n, bool)
    for a, b in audio.silences(env, min_len=0.15):
        sil[int(a * 100):int(b * 100)] = True
    rest = np.array([s in "XA" for s in seq])
    opn = np.array([OPENNESS[s] for s in seq])
    loud_thr = np.percentile(env[mask], 75) if mask.any() else 0
    loud = mask & (env >= loud_thr)
    is_open = np.array([s in "CDEH" for s in seq])

    def hit(phset, shapes):
        tot = ok = 0
        for a, b, ph in ref_phones:
            if ph in phset:
                tot += 1
                k0, k1 = max(0, int(a * 100) - 4), min(n, int(b * 100) + 4)
                ok += any(seq[k] in shapes for k in range(k0, k1))
        return (ok / tot if tot else None), tot

    bil, nb = hit(BILABIAL, "A")
    rnd, nr = hit({"OW", "UW", "AO", "W", "UH"}, "EF")
    corr = float(np.corrcoef(opn[mask], env[mask])[0, 1]) if mask.sum() > 2 else 0.0
    return {"silence_rest": round(float(rest[sil].mean()) if sil.any() else 1.0, 3),
            "open_on_loud": round(float(is_open[loud].mean()) if loud.any() else 0.0, 3),
            "energy_corr": round(corr, 3), "bilabial_closed": None if bil is None else round(bil, 3), "n_bilabial": nb,
            "rounded_on_o": None if rnd is None else round(rnd, 3), "n_rounded": nr}


def agreement(s1, s2):
    n = min(len(s1), len(s2))
    exact = sum(a == b for a, b in zip(s1[:n], s2[:n])) / n
    basic = sum(g2p._BASIC[a] == g2p._BASIC[b] or {a, b} <= set("XA") for a, b in zip(s1[:n], s2[:n])) / n
    return {"exact": round(exact, 3), "same_family": round(basic, 3)}


def word_timing_diff(words_a, words_b):
    """Median start/end difference (a - b) over words matched by spelling in order."""
    norm = lambda w: re.sub(r"[^a-z]", "", w.lower())
    i, d0, d1 = 0, [], []
    for a0, a1, wa in words_a:
        for j in range(i, min(i + 3, len(words_b))):
            if norm(words_b[j][2]) == norm(wa):
                d0.append(a0 - words_b[j][0])
                d1.append(a1 - words_b[j][1])
                i = j + 1
                break
    if not d0:
        return None
    return {"matched": len(d0), "of": len(words_a), "start_median_s": round(float(np.median(d0)), 3),
            "start_abs_p90_s": round(float(np.percentile(np.abs(d0), 90)), 3), "end_median_s": round(float(np.median(d1)), 3)}


# --- fusion and smoothing ------------------------------------------------------------------------

def fuse(kokoro, rhubarb, env_db):
    """Kokoro shapes as the base (exact phonemes of the real text). Where the audio is silent for >= 0.15 s the
    mouth rests (X), whichever source says otherwise; where Kokoro says rest but the audio is clearly
    sounding and Rhubarb has an open shape, Rhubarb's shape is used."""
    n = min(len(kokoro), len(rhubarb), len(env_db))
    out = list(kokoro[:n])
    mask, _ = audio.speech_mask(env_db[:n])
    for a, b in audio.silences(env_db[:n], min_len=0.15):
        for k in range(int(a * 100), min(n, int(b * 100))):
            if out[k] != "A":
                out[k] = "X"
    for k in range(n):
        if out[k] == "X" and mask[k] and rhubarb[k] not in "XA":
            out[k] = rhubarb[k]
    return out


def to_frames(seq_cs, fps):
    """Per-cs shapes -> per-video-frame shapes by majority over each frame's span (closures win ties)."""
    n_frames = int(np.ceil(len(seq_cs) / 100 * fps))
    out = []
    for f in range(n_frames):
        a, b = int(f / fps * 100), max(int(f / fps * 100) + 1, int((f + 1) / fps * 100))
        span = seq_cs[a:min(b, len(seq_cs))] or [out[-1] if out else "X"]
        counts = {}
        for s in span:
            counts[s] = counts.get(s, 0) + 1
        top = max(counts.values())
        cands = [s for s, c in counts.items() if c == top]
        out.append("A" if "A" in counts and counts["A"] >= max(1, len(span) // 3) else cands[0])
    return out


def smooth(frames, min_hold=2, anticipate=1):
    """Co-articulation rules on a per-frame shape list.
    1. Anticipation: every change happens `anticipate` frames early (the mouth forms the shape before
       the sound); rest at the very start stays.
    2. Minimum hold: no shape shorter than `min_hold` frames. A short closure (A) or a short open vowel
       is kept and lengthened into its longer neighbour; other short shapes merge into the neighbour that
       is easiest to reach (Rhubarb's effort order).
    """
    f = list(frames)
    if anticipate > 0:
        f = f[anticipate:] + [f[-1]] * anticipate
    for _ in range(4 * len(f) + 10):
        runs = g2p.to_runs(f)
        changed = False
        for i, (a, b, s) in enumerate(runs):
            if b - a >= min_hold:
                continue
            prev = runs[i - 1] if i > 0 else None
            nxt = runs[i + 1] if i + 1 < len(runs) else None
            if prev is None and nxt is None:
                continue
            if s in "AD" or (s in "CEF" and OPENNESS[s] >= 0.6):
                # keep it: steal frames from the longer neighbour if it can spare them
                donor = max([r for r in (prev, nxt) if r], key=lambda r: r[1] - r[0])
                if donor[1] - donor[0] > min_hold:
                    if donor is nxt:
                        f[b] = s
                    else:
                        f[a - 1] = s
                    changed = True
                    break
            cands = [r for r in (prev, nxt) if r]
            tgt = min(cands, key=lambda r: g2p._EFFORT[s].index(r[2]))
            for k in range(a, b):
                f[k] = tgt[2]
            changed = True
            break
        if not changed:
            break
    # final pass guarantees the hold (any survivor merges into the previous run)
    runs = g2p.to_runs(f)
    for i, (a, b, s) in enumerate(runs):
        if b - a < min_hold and i > 0:
            for k in range(a, b):
                f[k] = f[a - 1]
    return f


def frames_to_keys(frames, fps, env_db=None, open_scale=1.0):
    """Per-frame shapes -> [{t, v, amt}] keys at changes. amt = openness scaled by local loudness."""
    keys = []
    for a, b, s in g2p.to_runs(frames):
        t = round(a / fps, 3)
        amt = OPENNESS[s]
        if env_db is not None and s not in "XA":
            k0, k1 = int(a / fps * 100), max(int(a / fps * 100) + 1, int(b / fps * 100))
            seg = env_db[k0:k1]
            if len(seg):
                loud = float(np.clip((seg.max() - (env_db.max() - 40)) / 40, 0.3, 1.0))
                amt = amt * loud
        keys.append({"t": t, "v": s, "amt": round(float(min(1.0, amt * open_scale)), 2)})
    return keys
