"""Performance director: narration audio + text -> Lotus performance track (prototypes/animation/TRACK.md).

    python3 -m prototypes.animation.lipsync.perform <narration.wav> --text "..." --genre horror --out track.json

Deterministic: every random choice comes from one seeded generator (default seed: hash of text + genre).
Inputs used, when present: <wav dir>/narration.timing.json (Kokoro phonemes and words, from narrate.py).
Without it the words and phones come from Rhubarb's recognition alone.
A report with the viseme comparison and timings is written next to the track (<out>.report.json).
"""
import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path

import numpy as np

from . import audio, g2p, visemes
from .profiles import profile as get_profile

HERE = Path(__file__).resolve().parent
GENRES = HERE.parent.parent / "storyteller" / "genres"
CANON = HERE.parent.parent / "storyteller" / "canon" / "lotus.json"
GENRE_FILE = {"comedy": "comedy-adventure", "fantasy": "dark-fantasy"}

STOP = set("a an the and or but so of to in on at by for from with as is are was were be been am i i'm im you your "
           "my me we our it its it's this that these those there here then than do does did has have had will would "
           "can could shall should may might must about into over under up down out off near".split())
NEGATION = {"not", "don't", "dont", "never", "nobody", "nothing", "no", "can't", "won't", "only"}
LEX = {
    "warm": ["hello", "welcome", "i'm", "kind", "friend", "collect", "stories", "home", "gentle", "safe", "warm"],
    "knowing": ["some are", "not", "but", "of course", "perhaps", "you know", "secret", "only"],
    "ominous": ["door", "other side", "dark", "night", "behind", "don't", "never", "alone", "dead", "blood", "whatever you hear",
                "answer", "shadow", "cold", "knock", "watching", "under", "opens", "scream", "hungry", "grave"],
    "fear": ["run", "help", "it's here", "too late"],
    "curious": ["why", "what if", "how", "wonder", "clue", "strange"],
    "sad": ["lost", "goodbye", "miss", "remember", "gone", "alone", "tears"],
    "funny": ["ridiculous", "of all things", "apparently", "naturally"],
    "wonder": ["magic", "stars", "impossible", "dragon", "sky", "glow", "light of"],
    "resolve": ["must", "will", "promise", "fight"],
}
LOOKAWAY = ["other side", "behind", "outside", "over there", "far away", "long ago", "remember", "once upon"]
GESTURE_RULES = [  # (regex on the sentence, canon gesture, label, anchor word)
    (r"\b(stay|keep|come) (near|close to|by|closer to) my (light|lantern)\b", "raise", "lift_lantern", 0),
    (r"\bfollow my (light|lantern)\b", "raise", "lift_lantern", 0),
    (r"\bdon't (answer|open|look|turn)\b", "shield", "lantern_to_chest", 0),
    (r"\b(hush|quiet|shh|not a sound)\b", "hush", "finger_to_lips", 0),
    (r"\b(listen|hear that)\b", "listen", "hand_to_ear", 0),
    (r"\b(look|there|that one)\b", "point", "point", 0),
]


def _r(x, n=3):
    return round(float(x), n)


# --- text and timing ------------------------------------------------------------------------------

def text_words(text):
    """[(word, punctuation_after)]"""
    return [(m.group(1), m.group(2)) for m in re.finditer(r"([A-Za-z0-9][A-Za-z0-9'’\-]*)([^A-Za-z0-9]*)", text)]


def sentences_from(text, words):
    """Sentences with times. words: [{t0, t1, w}] in text order (one per text word)."""
    tw = text_words(text)
    out, cur = [], []
    for i, (w, punct) in enumerate(tw):
        cur.append(i)
        p = punct.strip()
        if any(c in p for c in ".!?;…") or i == len(tw) - 1:
            end = "?" if "?" in p else ("..." if ("..." in p or "…" in p) else (p[:1] or "."))
            out.append({"idx": cur, "end": end})
            cur = []
    res = []
    for s in out:
        ws = [words[i] for i in s["idx"] if i < len(words)]
        if not ws:
            continue
        res.append({"text": " ".join(tw[i][0] + tw[i][1].strip() for i in s["idx"]), "end": s["end"],
                    "t0": ws[0]["t0"], "t1": ws[-1]["t1"], "words": ws, "widx": s["idx"]})
    return res


def classify(sent, prev_mood, p, allowed):
    t = " " + re.sub(r"[^a-z' ]", " ", sent["text"].lower()) + " "
    t = re.sub(r"\s+", " ", t)
    scores = {m: sum(t.count(" " + k + " ") + (t.count(" " + k + "'") if "'" not in k else 0) for k in ks) for m, ks in LEX.items()}
    if sent["end"] == "?":
        scores["curious"] += 1.5
    mapped = {m: s for m, s in scores.items() if p["mood_map"].get(m) in allowed}
    best = max(mapped.values()) if mapped else 0
    if best == 0:
        return prev_mood or p["default_mood"]
    top = [m for m, s in mapped.items() if s == best]
    return prev_mood if prev_mood in top else top[0]


def load_inputs(wav, timing_path, text, use_rhubarb, workdir):
    x, rate = audio.read_wav(wav)
    dur = len(x) / rate
    env = audio.envelope(x, rate)
    f0 = audio.pitch(x, rate)
    timing = json.loads(Path(timing_path).read_text()) if timing_path and Path(timing_path).exists() else None
    rh = visemes.run_rhubarb(wav, text, workdir) if use_rhubarb else None
    return x, rate, dur, env, f0, timing, rh


# --- channels ---------------------------------------------------------------------------------------

def emphasis_channel(sents, phones, env, f0, p):
    """Score each content word: loudness peak, pitch excursion, lengthening, lexical stress/negation."""
    feats = []
    for si, s in enumerate(sents):
        for wi, w in enumerate(s["words"]):
            k0, k1 = int(w["t0"] * 100), max(int(w["t0"] * 100) + 1, int(w["t1"] * 100))
            seg_e, seg_f = env[k0:k1], f0[k0:k1]
            vf = seg_f[seg_f > 0]
            vowels = [q for q in phones if q["ph"] in g2p.VOWELS and q["t0"] >= w["t0"] - 0.01 and q["t1"] <= w["t1"] + 0.01]
            stressed = [q for q in vowels if q.get("stress", 0) == 2] or [q for q in vowels if q.get("stress", 0)] or vowels
            if stressed:
                v = stressed[0]
                a, b = int(v["t0"] * 100), max(int(v["t0"] * 100) + 1, int(v["t1"] * 100))
                peak_t = (a + int(np.argmax(env[a:b]))) / 100 if b > a and b <= len(env) else v["t0"]
            else:
                peak_t = (k0 + int(np.argmax(seg_e))) / 100 if len(seg_e) else w["t0"]
            feats.append({"s": si, "w": w, "e": float(seg_e.max()) if len(seg_e) else -90.0,
                          "f": float(12 * np.log2(vf.max() / 100.0)) if len(vf) else np.nan,
                          "d": (w["t1"] - w["t0"]) / max(1, len(re.sub(r"[^a-z]", "", w["w"].lower()))),
                          "stress": max([q.get("stress", 0) for q in vowels], default=0), "t": peak_t})
    if not feats:
        return []

    def z(vals):
        v = np.array(vals, float)
        m = np.nanmedian(v)
        sd = np.nanstd(v) or 1.0
        return np.nan_to_num((v - m) / sd)
    ze, zf, zd = z([q["e"] for q in feats]), z([q["f"] for q in feats]), z([q["d"] for q in feats])
    out = []
    for i, q in enumerate(feats):
        lw = q["w"]["w"].lower().replace("’", "'")
        lex = 0.6 if lw in NEGATION else (-1.2 if lw in STOP else 0.0)
        sc = 0.35 * ze[i] + 0.3 * zf[i] + 0.35 * zd[i] + 0.25 * (q["stress"] == 2) + lex
        q["score"] = float(1 / (1 + np.exp(-1.6 * (sc - 0.3))))
    for si in range(len(sents)):
        cand = sorted([q for q in feats if q["s"] == si and q["score"] >= p["emph_threshold"]], key=lambda q: -q["score"])
        for q in cand[:p["emph_per_phrase"]]:
            out.append({"t": _r(q["t"]), "strength": _r(q["score"], 2), "w": q["w"]["w"]})
    return sorted(out, key=lambda e: e["t"])


def pauses_from(env, dur, min_len=0.15):
    sil = audio.silences(env, min_len=min_len)
    return [(a, min(b, dur)) for a, b in sil]


def blink_channel(rng, dur, pauses, emph, sents, p):
    guard = [(e["t"] - p["emphasis_guard_s"], e["t"] + p["emphasis_guard_s"]) for e in emph]
    blocked = lambda t: any(a <= t <= b for a, b in guard) or t < 0.15 or t > dur - 0.2
    cands = []
    mean_iv = 10.0 / p["blink_rate"]
    # phrase boundaries: just after the speech stops (eyes close as the thought lands)
    speech_start = sents[0]["t0"] if sents else 0
    for a, b in pauses:
        if a < speech_start - 0.05:
            continue
        if rng.random() < p["blink_at_boundary_p"] and (not cands or a - cands[-1] >= mean_iv * 0.6):
            quick = rng.random() < 0.6 or b - a < 0.5
            cands.append(a + (rng.uniform(0.03, 0.15) if quick else rng.uniform(0.2, min(0.45, b - a - 0.15))))
    # irregular fill: gamma intervals around the profile's mean
    t = rng.uniform(0.4, 1.2)
    while t < dur:
        if not any(abs(t - c) < mean_iv * 0.45 for c in cands):
            cands.append(t)
        t += rng.gamma(2.5, mean_iv / 2.5)
    cands = sorted(c for c in cands if not blocked(c))
    keep = []
    for c in cands:
        if not keep or c - keep[-1] >= p["blink_min_gap"]:
            keep.append(c)
    # window repair: every 10 s window holds 2..6 (shorter clips: the rate scaled to 10 s)
    def windows():
        if dur <= 10:
            return [(0.0, dur)]
        return [(s, s + 10) for s in np.arange(0, dur - 10 + 1e-9, 0.5)]
    for _ in range(40):
        bad = False
        for a, b in windows():
            inside = [k for k in keep if a <= k < b]
            scale = (b - a) / 10.0
            lo, hi = int(np.ceil(2 * scale - 1e-9)), int(np.floor(6 * scale + 1e-9))
            if len(inside) < lo:
                pts = [a] + inside + [b]
                gaps = sorted(((pts[i + 1] - pts[i], pts[i]) for i in range(len(pts) - 1)), reverse=True)
                for g, st in gaps:
                    tries = [st + g * f for f in (0.5, 0.4, 0.6, 0.3, 0.7)]
                    ok = [x for x in tries if not blocked(x) and all(abs(x - k) >= p["blink_min_gap"] for k in keep)]
                    if ok:
                        keep = sorted(keep + [ok[0]])
                        bad = True
                        break
                if bad:
                    break
            elif len(inside) > hi:
                gaps = [(inside[i + 1] - inside[i], inside[i + 1]) for i in range(len(inside) - 1)]
                keep.remove(min(gaps)[1])
                bad = True
                break
        if not bad:
            break
    out = []
    for k in keep:
        d = rng.uniform(*p["blink_dur"])
        out.append({"t": _r(k), "dur": _r(d)})
        t2 = k + d + 0.12
        if rng.random() < p["double_blink_p"] and not blocked(t2):
            # a double blink counts as two: only where every 10 s window around it stays <= 6
            ts = [b["t"] for b in out] + [x for x in keep if x > k] + [t2]
            if all(sum(a <= x < b for x in ts) <= 6 * (b - a) / 10 + 1e-9 for a, b in windows() if a <= t2 < b):
                out.append({"t": _r(t2), "dur": _r(d * 0.8)})
    return out


def brow_channel(sents, moods, emph, p, lead):
    base_of = {"ominous": ("furrow", p["brow_furrow_amt"]), "fear": ("furrow", p["brow_furrow_amt"] * 0.7),
               "knowing": ("raise_one", 0.25), "curious": ("raise_one", 0.35), "sad": ("furrow", p["brow_furrow_amt"] * 0.6),
               "wonder": ("raise", 0.3)}
    base_keys = [(0.0, ("neutral", 0.0))]
    for s, m in zip(sents, moods):
        base_keys.append((max(0.0, s["t0"] - lead), base_of.get(m, ("neutral", 0.0))))

    def base_at(t):
        cur = base_keys[0][1]
        for bt, v in base_keys:
            if bt <= t:
                cur = v
        return cur
    keys = [{"t": _r(t), "v": v, "amt": _r(a, 2)} for t, (v, a) in base_keys]
    for e in emph:
        b = base_at(e["t"])
        if b[0] == "furrow":
            v, a = "furrow", min(1.0, b[1] + 0.2 * e["strength"])
        else:
            v, a = "raise", p["brow_raise_amt"] * e["strength"]
        keys.append({"t": _r(e["t"] - 0.12), "v": v, "amt": _r(a, 2)})
        bb = base_at(e["t"] + p["brow_raise_hold"])
        keys.append({"t": _r(e["t"] + p["brow_raise_hold"]), "v": bb[0], "amt": _r(bb[1], 2)})
    for s in sents:
        if s["end"] == "?":
            lw = s["words"][-1]
            keys.append({"t": _r(lw["t0"] - 0.1), "v": "raise", "amt": _r(p["brow_question_amt"], 2)})
            bb = base_at(s["t1"] + 0.4)
            keys.append({"t": _r(s["t1"] + 0.4), "v": bb[0], "amt": _r(bb[1], 2)})
    return add_holds(_dedupe(sorted(keys, key=lambda k: k["t"])), ("v", "amt"), 0.15)


def add_holds(keys, fields, ramp):
    """Make plain linear interpolation give quick transitions and steady holds: before each change, repeat
    the previous value `ramp` seconds earlier (when there is room)."""
    out = []
    for k in keys:
        if out:
            prev = out[-1]
            if any(k[f] != prev[f] for f in fields) and k["t"] - ramp > prev["t"] + 0.02:
                out.append(dict(prev, t=_r(k["t"] - ramp), kind="hold") if "kind" in prev else dict(prev, t=_r(k["t"] - ramp)))
        out.append(k)
    return out


def _dedupe(keys, eps=0.02):
    out = []
    for k in keys:
        if out and abs(k["t"] - out[-1]["t"]) < eps:
            out[-1] = k
        else:
            out.append(k)
    return out


def gaze_channel(rng, dur, sents, pauses, emph, words, p):
    """[(t, x, y, kind)]; also returns look-away spans for the head."""
    events, spans = [], []
    side = 1.0 if rng.random() < 0.5 else -1.0
    # look-aways on phrases ("the other side")
    lowered = [w["w"].lower() for w in words]
    for phrase in LOOKAWAY:
        toks = phrase.split()
        for i in range(len(lowered) - len(toks) + 1):
            if lowered[i:i + len(toks)] == toks:
                a = words[max(0, i - 1)]["t0"] if i > 0 and lowered[i - 1] in ("the",) else words[i]["t0"]
                end_word = words[i + len(toks) - 1]
                nxt = [s["t0"] for s in sents if s["t0"] > end_word["t1"] + 0.05]
                b = min(nxt[0] - 0.12 if nxt else end_word["t1"] + 0.8, end_word["t1"] + 1.4)
                spans.append((a - 0.1, b, side * p["lookaway_amt"], -0.08))
    # thinking look-aways in longer pauses (not if already looking away)
    for a, b in pauses:
        if b - a < p["pause_lookaway_min"] or a < 0.3 or b > dur - 0.1:
            continue
        if any(s0 <= a <= s1 for s0, s1, _, _ in spans):
            continue
        if rng.random() < p["think_lookaway_p"]:
            spans.append((a + 0.08, b - 0.1, -side * p["lookaway_amt"] * 0.6, 0.22))
    spans.sort()
    in_span = lambda t: any(s0 <= t <= s1 for s0, s1, _, _ in spans)
    events.append((0.0, 0.0, 0.0, "camera"))
    for s0, s1, x, y in spans:
        events.append((s0, x, y, "lookaway"))
        events.append((s0 + 0.18, x * 1.05, y, "hold"))
        events.append((s1, 0.0, 0.0, "camera"))
    # micro-saccades around the camera
    t = rng.uniform(*p["saccade_every"])
    while t < dur - 0.2:
        if not in_span(t) and not any(abs(t - s0) < 0.25 or abs(t - s1) < 0.25 for s0, s1, _, _ in spans):
            on_emph = any(abs(t - e["t"]) < 0.3 for e in emph)
            amp = 0.0 if on_emph else p["saccade_amp"]
            events.append((t, float(rng.normal(0, amp)), float(rng.normal(0, amp * 0.6)), "saccade"))
        t += rng.uniform(*p["saccade_every"])
    events.sort(key=lambda e: e[0])
    keys = [{"t": _r(t), "x": _r(np.clip(x, -1, 1), 3), "y": _r(np.clip(y, -1, 1), 3), "kind": k} for t, x, y, k in events]
    return add_holds(_dedupe(keys), ("x", "y"), 0.06), spans


def head_channel(rng, dur, sents, moods, pauses, emph, spans, p, lead):
    comps = []  # each: (times, values[n,3]) piecewise-linear, 0 outside
    # slow sway (yaw, pitch, roll)
    ts = [0.0]
    while ts[-1] < dur:
        ts.append(ts[-1] + rng.uniform(*p["sway_period"]))
    sway = np.stack([rng.normal(0, p["sway_deg"], len(ts)), rng.normal(0, p["sway_deg"] * 0.4, len(ts)), rng.normal(0, p["sway_deg"] * 0.6, len(ts))], 1)
    sway[0] = 0
    # settle in pauses: sway damped
    for i, t in enumerate(ts):
        if any(a + 0.1 <= t <= b for a, b in pauses if b - a >= 0.3):
            sway[i] *= 0.3
    comps.append((np.array(ts), sway))
    # ominous chin-down (positive pitch = chin down)
    for s, m in zip(sents, moods):
        if m in ("ominous", "fear") and p["ominous_chin_down_deg"]:
            a, b = s["t0"] - lead, s["t1"] + 0.3
            comps.append((np.array([a - 0.4, a + 0.3, b, b + 0.6]), np.array([[0, 0, 0], [0, p["ominous_chin_down_deg"], 0], [0, p["ominous_chin_down_deg"], 0], [0, 0, 0]], float)))
    # head follows look-aways a little
    for s0, s1, x, y in spans:
        yaw = np.sign(x) * p["lookaway_yaw_deg"] * min(1.0, abs(x) / 0.5)
        comps.append((np.array([s0, s0 + 0.35, max(s0 + 0.36, s1 - 0.1), s1 + 0.3]), np.array([[0, 0, 0], [yaw, -y * 2, yaw * 0.3], [yaw, -y * 2, yaw * 0.3], [0, 0, 0]], float)))
    # nods on emphasis
    for e in emph:
        n = p["nod_deg"] * e["strength"]
        comps.append((np.array([e["t"] - 0.14, e["t"], e["t"] + p["nod_return_s"]]), np.array([[0, 0, 0], [0, n, 0], [0, 0, 0]], float)))
    # tilt on questions
    for s in sents:
        if s["end"] == "?":
            a = s["words"][-1]["t0"] - 0.15
            comps.append((np.array([a, a + 0.3, s["t1"] + 0.5, s["t1"] + 0.9]), np.array([[0, 0, 0], [0, -1.0, p["tilt_deg"]], [0, -1.0, p["tilt_deg"]], [0, 0, 0]], float)))
    times = sorted(set(_r(t, 2) for tt, _ in comps for t in tt if 0 <= t <= dur) | {0.0, _r(dur, 2)})
    thinned = []
    for t in times:
        if not thinned or t - thinned[-1] >= 0.06:
            thinned.append(t)
    T = np.array(thinned)
    total = np.zeros((len(T), 3))
    for ci, (tt, vv) in enumerate(comps):
        for c in range(3):
            if ci == 0:  # sway: defined over the whole clip
                total[:, c] += np.interp(T, tt, vv[:, c])
            else:
                total[:, c] += np.interp(T, tt, vv[:, c], left=0.0, right=0.0)
    lim = np.array([12, 8, 6])
    total = np.clip(total, -lim, lim)
    return [{"t": _r(t), "yaw": _r(v[0], 2), "pitch": _r(v[1], 2), "roll": _r(v[2], 2)} for t, v in zip(T, total)]


def breath_channel(rng, dur, env, p):
    sil = audio.silences(env, min_len=p["breath_min_gap"])
    mask, _ = audio.speech_mask(env)
    sp = np.flatnonzero(mask)
    if not len(sp):
        return [{"t": 0.0, "phase": "rest", "dur": _r(dur), "amt": _r(p["breath_amt"] * 0.4, 2)}]
    first, last = sp[0] / 100, sp[-1] / 100
    # phrases = speech between breath gaps
    gaps = [(a, b) for a, b in sil if a > first and b < last]
    onsets = [first] + [b for a, b in gaps]
    ends = [a for a, b in gaps] + [last]
    out = []
    prev_end = 0.0
    for on, en in zip(onsets, ends):
        g = on - prev_end
        din = min(max(0.12, g - 0.05), rng.uniform(*p["breath_in_s"]))
        amt = p["breath_amt"] * float(np.clip(g / 0.6, 0.4, 1.0)) * float(np.clip((en - on) / 2.5, 0.6, 1.2))
        out.append({"t": _r(max(0.0, on - din)), "phase": "in", "dur": _r(min(din, on)), "amt": _r(min(1.0, amt), 2)})
        out.append({"t": _r(on), "phase": "out", "dur": _r(en - on), "amt": _r(min(1.0, amt), 2)})
        prev_end = en
    out.append({"t": _r(last + 0.05), "phase": "rest", "dur": _r(max(0.0, dur - last - 0.05)), "amt": _r(p["breath_amt"] * 0.4, 2)})
    return out


def gesture_channel(sents, allowed, dur):
    out = [{"t": 0.0, "v": "hold", "dur": _r(dur), "label": "lantern_at_side", "base": True}] if "hold" in allowed else []
    for s in sents:
        low = s["text"].lower().replace("’", "'")
        for rx, g, label, _ in GESTURE_RULES:
            if g not in allowed:
                continue
            m = re.search(rx, low)
            if not m:
                continue
            # the word where the match starts
            nwords = len(re.findall(r"[a-z0-9][a-z0-9'\-]*", low[:m.start()]))
            nmatch = len(re.findall(r"[a-z0-9][a-z0-9'\-]*", m.group(0)))
            w0 = s["words"][min(nwords, len(s["words"]) - 1)]
            wl = s["words"][min(nwords + nmatch - 1, len(s["words"]) - 1)]
            if g == "hush":
                t0 = s["t1"] + 0.05  # never over moving lips
                if dur - t0 < 0.3:
                    continue
            else:
                t0 = w0["t0"] - 0.35
            out.append({"t": _r(max(0.0, t0)), "v": g, "label": label, "peak": _r(wl["t0"] + 0.5 * (wl["t1"] - wl["t0"])), "dur": 0.0})
    out.sort(key=lambda g: g["t"])
    # each non-base gesture lasts until the next one starts, or the sentence block ends (max 4 s)
    act = [g for g in out if not g.get("base")]
    for i, g in enumerate(act):
        nxt = act[i + 1]["t"] if i + 1 < len(act) else dur
        g["dur"] = _r(min(nxt - g["t"], 4.0, dur - g["t"]))
    return out


# --- director ---------------------------------------------------------------------------------------

def build(wav, text, genre, timing_path=None, seed=None, fps=30, workdir=None):
    t_start = time.time()
    p = get_profile(genre)
    gfile = json.loads((GENRES / f"{GENRE_FILE.get(p['genre'], p['genre'])}.json").read_text())
    allowed_expr = set(gfile["lotus"]["expressions"]) | {"calm", "knowing"}
    allowed_gest = set(gfile["lotus"]["gestures"])
    canon = json.loads(CANON.read_text())
    if seed is None:
        seed = int(hashlib.sha256(f"{text}|{p['genre']}".encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(seed)
    if timing_path is None:
        cand = Path(wav).with_name("narration.timing.json")
        timing_path = cand if cand.exists() else None
    x, rate, dur, env, f0, timing, rh = load_inputs(wav, timing_path, text, True, workdir)
    t_analysis = time.time() - t_start
    cues, rh_words, rh_phones, rh_secs = rh
    n = len(env)

    # phones and words
    report = {"rhubarb_seconds": _r(rh_secs, 2)}
    if timing:
        offset, corr = visemes.estimate_offset(timing["phones"], env)
        phones = visemes.shift_phones(timing["phones"], offset, dur)
        phones = visemes.refine_silences(phones, env)
        words = [{"t0": _r(max(0, w["t0"] + offset)), "t1": _r(min(dur, w["t1"] + offset)), "w": w["w"]} for w in timing["words"]]
        # a word ends where its sound ends
        sil = audio.silences(env, min_len=0.08)
        for w in words:
            for a, b in sil:
                if w["t0"] < a < w["t1"]:
                    w["t1"] = _r(a)
        report["kokoro_offset_s"] = offset
        report["kokoro_offset_corr"] = _r(corr)
        ko_shapes = g2p.shapes_from_phones(phones, dur)[:n]
        ko_shapes += ["X"] * (n - len(ko_shapes))
    else:
        phones = [{"t0": a, "t1": b, "ph": ph, "stress": 1 if ph in g2p.VOWELS else 0} for a, b, ph in rh_phones]
        tw = text_words(text)
        words = []
        j = 0
        for w, _ in tw:  # map recognised words onto the text in order
            norm = re.sub(r"[^a-z]", "", w.lower())
            hit = next((k for k in range(j, min(j + 3, len(rh_words))) if re.sub(r"[^a-z]", "", rh_words[k][2]) == norm), None)
            if hit is not None:
                words.append({"t0": _r(rh_words[hit][0]), "t1": _r(rh_words[hit][1]), "w": w})
                j = hit + 1
            else:
                t = words[-1]["t1"] if words else 0.0
                words.append({"t0": _r(t), "t1": _r(t + 0.05), "w": w})
        ko_shapes = None
    rh_shapes = visemes.cues_to_cs(cues, n)

    # visemes: compare, fuse, smooth
    ref_phones_rh = [(a, b, ph) for a, b, ph in rh_phones]
    report["rhubarb_vs_audio"] = visemes.score(rh_shapes, env, ref_phones_rh)
    if ko_shapes is not None:
        ref_phones_ko = [(q["t0"], q["t1"], q["ph"]) for q in phones]
        report["kokoro_vs_audio"] = visemes.score(ko_shapes, env, ref_phones_rh)
        report["rhubarb_on_kokoro_phones"] = visemes.score(rh_shapes, env, ref_phones_ko)
        report["kokoro_on_kokoro_phones"] = visemes.score(ko_shapes, env, ref_phones_ko)
        report["agreement"] = visemes.agreement(ko_shapes, rh_shapes)
        report["word_timing_kokoro_minus_rhubarb"] = visemes.word_timing_diff([(w["t0"], w["t1"], w["w"]) for w in words], rh_words)
        fused = visemes.fuse(ko_shapes, rh_shapes, env)
        report["choice"] = "fused: Kokoro phonemes and timing as the base, audio silences forced to rest, Rhubarb fills sounding gaps"
    else:
        fused = rh_shapes
        report["choice"] = "rhubarb only (no Kokoro timing)"
    report["fused_vs_audio"] = visemes.score(fused, env, ref_phones_rh)
    frames = visemes.to_frames(fused, fps)
    frames = visemes.smooth(frames, min_hold=2, anticipate=1)
    vis_keys = visemes.frames_to_keys(frames, fps, env, p["open_scale"])
    # score the final per-frame track back on the cs grid
    # (undo the 1-frame anticipation so the score compares like with like)
    final_cs = [frames[min(len(frames) - 1, max(0, int(k / 100 * fps) - 1))] for k in range(n)]
    report["final_vs_audio"] = visemes.score(final_cs, env, ref_phones_rh)
    report["final_vs_kokoro_phones"] = visemes.score(final_cs, env, [(q["t0"], q["t1"], q["ph"]) for q in phones]) if ko_shapes is not None else None
    runs = g2p.to_runs(frames)
    report["final_min_hold_frames"] = min(b - a for a, b, _ in runs[1:-1]) if len(runs) > 2 else None

    # sentences, moods, emphasis
    sents = sentences_from(text, words)
    moods, prev = [], None
    for s in sents:
        m = classify(s, prev, p, allowed_expr)
        moods.append(m)
        prev = m
    pauses = pauses_from(env, dur)
    emph = emphasis_channel(sents, phones, env, f0, p)
    lead = p["expr_lead_s"]
    expressions = []
    for s, m in zip(sents, moods):
        v = p["mood_map"].get(m, "calm")
        if v not in canon["expressions"]:
            v = "calm"
        t = 0.0 if not expressions else max(0.0, s["t0"] - lead)
        if not expressions or expressions[-1]["v"] != v:
            expressions.append({"t": _r(t), "v": v, "mood": m, "blend": 0.0 if not expressions else 0.4})
    blinks = blink_channel(rng, dur, pauses, emph, sents, p)
    brows = brow_channel(sents, moods, emph, p, lead)
    gaze, spans = gaze_channel(rng, dur, sents, pauses, emph, words, p)
    head = head_channel(rng, dur, sents, moods, pauses, emph, spans, p, lead)
    breath = breath_channel(rng, dur, env, p)
    gestures = gesture_channel(sents, allowed_gest, dur)

    track = {
        "version": 1, "fps": fps, "duration_s": _r(dur), "audio": str(Path(wav).resolve()), "text": text, "genre": p["genre"],
        "seed": seed,
        "visemes": vis_keys,
        "words": [{"t0": w["t0"], "t1": w["t1"], "w": w["w"]} for w in words],
        "blinks": blinks, "brows": brows, "gaze": gaze, "head": head, "breath": breath,
        "expression": expressions, "gesture": gestures,
        "emphasis": [{"t": e["t"], "strength": e["strength"], "w": e["w"]} for e in emph],
        "sentences": [{"t0": _r(s["t0"]), "t1": _r(s["t1"]), "text": s["text"], "mood": m} for s, m in zip(sents, moods)],
    }
    for k in ("visemes", "blinks", "brows", "gaze", "head", "breath", "expression", "gesture", "emphasis"):
        track[k].sort(key=lambda e: e["t"])
    track["words"].sort(key=lambda e: e["t0"])
    report["seconds_total"] = _r(time.time() - t_start, 2)
    report["seconds_analysis_incl_rhubarb"] = _r(t_analysis, 2)
    report["audio_seconds"] = _r(dur, 2)
    report["blinks_per_10s"] = _r(len(blinks) / dur * 10, 2)
    return track, report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("wav")
    ap.add_argument("--text", required=True)
    ap.add_argument("--genre", default="horror")
    ap.add_argument("--out", required=True)
    ap.add_argument("--timing", help="narration.timing.json (default: next to the wav, if present)")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--workdir", help="keep Rhubarb's files here")
    a = ap.parse_args(argv)
    track, report = build(a.wav, a.text, a.genre, a.timing, a.seed, a.fps, a.workdir)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(track, indent=1, ensure_ascii=False))
    out.with_suffix(".report.json").write_text(json.dumps(report, indent=1))
    print(json.dumps({"out": str(out), "visemes": len(track["visemes"]), "blinks": len(track["blinks"]),
                      "seconds": report["seconds_total"], "audio_s": report["audio_seconds"]}))


if __name__ == "__main__":
    sys.exit(main())
