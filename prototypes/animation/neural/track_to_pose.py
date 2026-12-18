"""Map a Lotus performance track (prototypes/animation/TRACK.md) to THA3 pose vectors, one per frame.

Mapping (design choices, see README):
- visemes (Rhubarb A-H, X, with optional 'amt' openness) -> THA3 mouth vowels aaa/iii/uuu/eee/ooo,
  scaled by openness; 2-frame centred crossfade for coarticulation
- blinks -> eye_wink on her visible eye only (THA3 'left' = her left = image right; see README)
- brows raise / raise_one / furrow -> eyebrow_raised / eyebrow_raised (visible side) / eyebrow_troubled
- gaze x/y -> iris_rotation_y / iris_rotation_x
- head yaw/pitch/roll (degrees) -> head_y / head_x / neck_z, 1.0 = HEAD_DEG degrees (Assumption)
- breath phases -> breathing (0..1)
- expression knowing / concerned -> eye_relaxed + mouth_smirk / eyebrow_troubled + mouth_lowered_corner
Gestures (lantern lift) cannot be expressed: THA3 has no arm parameters.
"""
import json, math
from tha3_hires import pose_vector

HEAD_DEG = 15.0   # Assumption: THA3 face-rotation parameter 1.0 ~ 15 degrees (checked by eye on extremes)
VIS = {  # vowel weights at full openness
    "A": {}, "X": {},
    "B": {"mouth_iii": 0.45, "mouth_aaa": 0.15},
    "C": {"mouth_aaa": 0.55, "mouth_eee": 0.45},
    "D": {"mouth_aaa": 1.0},
    "E": {"mouth_ooo": 0.75, "mouth_aaa": 0.2},
    "F": {"mouth_uuu": 0.9},
    "G": {"mouth_iii": 0.55},
    "H": {"mouth_aaa": 0.45, "mouth_eee": 0.2},
}
BROWS_ON_LIDS = True
VISIBLE = "left"   # her left eye (image right) is the visible one
SIGN = {"gaze_x": -1.0, "gaze_y": 1.0, "yaw": -1.0, "pitch": 1.0, "roll": -1.0}
# Signs measured on bench extremes (sheet_head_hi.png, sheet_eye.png): THA3 head_y+ turns her face to image-left,
# head_x+ lowers the chin, neck_z+ tilts the head top to image-left, iris_rotation_y+ moves the iris to
# image-left, iris_rotation_x+ up. Track: yaw+ = image right, pitch+ = chin down, roll+ = tilt to her
# right, gaze +y up (lipsync README).


def held(keys, t, tk="t"):
    cur = keys[0]
    for k in keys:
        if k[tk] <= t: cur = k
        else: break
    return cur


def ease(x):
    x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)


def interp(keys, t, field, trans=None):
    """Ease-in-out between consecutive keys (TRACK.md rule for head); trans = max transition time."""
    if t <= keys[0]["t"]: return keys[0][field]
    for a, b in zip(keys, keys[1:]):
        if a["t"] <= t < b["t"]:
            span = b["t"] - a["t"]
            if trans is not None and span > trans:  # hold, then move in the last `trans` seconds
                start = b["t"] - trans
                return a[field] if t < start else a[field] + (b[field] - a[field]) * ease((t - start) / trans)
            return a[field] + (b[field] - a[field]) * ease((t - a["t"]) / span)
    return keys[-1][field]


def mouth(track, t):
    acc = {}
    offs = (-0.033, -0.011, 0.011, 0.033)
    for o in offs:
        k = held(track["visemes"], t + o)
        amt = k.get("amt")
        s = 1.0 if amt is None else min(1.0, 0.45 + 0.9 * amt)
        for n, w in VIS[k["v"]].items():
            acc[n] = acc.get(n, 0.0) + w * s / len(offs)
    return acc


def blink(track, t):
    c = 0.0
    for b in track["blinks"]:
        d = b.get("dur", 0.12); x = (t - b["t"]) / d
        if 0 <= x <= 1:
            c = max(c, x / 0.4 if x < 0.4 else 1 - (x - 0.4) / 0.6)
    # frames are 33 ms apart: make sure the eye actually reaches closed on at least one frame
    return min(1.0, c * 1.25)


def brows(track, t):
    keys = track["brows"]
    a = held(keys, t); nxt = next((k for k in keys if k["t"] > t), None)
    def vec(k):
        v, m = k["v"], k.get("amt", 0)
        if v == "raise": return {"eyebrow_raised_left": m, "eyebrow_raised_right": m}
        if v == "raise_one": return {f"eyebrow_raised_{VISIBLE}": m * 1.4}
        if v == "furrow": return {"eyebrow_troubled_left": m, "eyebrow_troubled_right": m}
        return {}
    va = vec(a)
    if nxt is not None:
        f = ease((t - (nxt["t"] - 0.15)) / 0.15) if t > nxt["t"] - 0.15 else 0.0
        vb = vec(nxt)
        return {n: va.get(n, 0) * (1 - f) + vb.get(n, 0) * f for n in set(va) | set(vb)}
    return va


def gaze(track, t):
    keys = track["gaze"]
    def tr(k): return 0.05 if k.get("kind") == "saccade" else 0.2
    a = held(keys, t); nxt = next((k for k in keys if k["t"] > t), None)
    x, y = a["x"], a["y"]
    if nxt is not None and t > nxt["t"] - tr(nxt):
        f = ease((t - (nxt["t"] - tr(nxt))) / tr(nxt)); x += (nxt["x"] - x) * f; y += (nxt["y"] - y) * f
    return x, y


def breath(track, t):
    level = 0.0
    for k in track["breath"]:
        if k["t"] > t: break
        x = min(1.0, (t - k["t"]) / max(1e-3, k.get("dur", 1)))
        amt = k.get("amt", 0.2)
        if k["phase"] == "in": level = level + (amt - level) * ease(x) if x < 1 else amt
        elif k["phase"] == "out": level = amt * (1 - ease(x))
    return level


EXPR = {"calm": {}, "knowing": {"eye_relaxed_left": 0.5},
        "concerned": {"eyebrow_troubled_left": 0.5, "eyebrow_troubled_right": 0.5},
        "sad": {"eyebrow_troubled_left": 0.6, "eyebrow_troubled_right": 0.6, "eye_relaxed_left": 0.3},
        "afraid": {"eye_surprised_left": 0.6, "eyebrow_troubled_left": 0.6, "eyebrow_troubled_right": 0.6},
        "amused": {"eye_happy_wink_left": 0.6, "mouth_raised_corner_left": 0.4, "mouth_raised_corner_right": 0.4},
        "determined": {"eyebrow_serious_left": 0.5, "eyebrow_serious_right": 0.5},
        "curious": {f"eyebrow_raised_{VISIBLE}": 0.5}, "awed": {"eye_surprised_left": 0.6}, "laughing": {"eye_happy_wink_left": 0.8}}


def expression(track, t):
    keys = track.get("expression") or [{"t": 0, "v": "calm"}]
    out = {}
    for i, k in enumerate(keys):
        if k["t"] > t: break
        f = ease((t - k["t"]) / 0.4)
        w = k.get("blend", 1.0) if k.get("blend", 0) > 0 else (1.0 if k["v"] != "calm" else 0.0)
        tgt = {n: v * w for n, v in EXPR.get(k["v"], {}).items()}
        out = {n: out.get(n, 0) * (1 - f) + tgt.get(n, 0) * f for n in set(out) | set(tgt)}
    return out


def pose_at(track, t):
    d = {}
    def add(m):
        for n, v in m.items(): d[n] = d.get(n, 0.0) + v
    add(expression(track, t)); add(brows(track, t))  # mouth: drawn overlay, see mouth_at()
    # Her brows are under her bangs: THA3's brow morphs paint a ghost brow line across the hair (seen in the
    # 5 s excerpt). So brow channels drive the visible eye's lids instead: raise -> eye_surprised (lids
    # widen), furrow/troubled -> eye_raised_lower_eyelid (tense lower lid). BROWS_ON_LIDS = False restores brows.
    if BROWS_ON_LIDS:
        up = max(d.pop("eyebrow_raised_left", 0), d.pop("eyebrow_raised_right", 0))
        fr = max(d.pop("eyebrow_troubled_left", 0), d.pop("eyebrow_troubled_right", 0))
        for n in [n for n in d if n.startswith("eyebrow_")]: d.pop(n)
        d["eye_surprised_left"] = d.get("eye_surprised_left", 0) + 0.6 * up
        d["eye_raised_lower_eyelid_left"] = d.get("eye_raised_lower_eyelid_left", 0) + 0.5 * fr
    c = blink(track, t)
    # blink overrides relaxed lids: closed eye wins
    d[f"eye_wink_{VISIBLE}"] = max(d.get(f"eye_wink_{VISIBLE}", 0), c)
    if c > 0:
        for n in ("eye_relaxed_left", "eye_surprised_left", "eye_raised_lower_eyelid_left"): d[n] = d.get(n, 0) * (1 - c)
    gx, gy = gaze(track, t)
    d["iris_rotation_y"] = max(-1, min(1, SIGN["gaze_x"] * gx))
    d["iris_rotation_x"] = max(-1, min(1, SIGN["gaze_y"] * gy))
    d["head_y"] = SIGN["yaw"] * interp(track["head"], t, "yaw") / HEAD_DEG
    d["head_x"] = SIGN["pitch"] * interp(track["head"], t, "pitch") / HEAD_DEG
    d["neck_z"] = SIGN["roll"] * interp(track["head"], t, "roll") / HEAD_DEG
    d["breathing"] = min(1.0, breath(track, t) * 2.5)
    d = {n: max(-1.0, min(1.0, v)) for n, v in d.items()}
    return d


def mouth_at(track, t):
    """Held viseme (TRACK.md / lipsync README: hold, do not tween) -> (shape, amt) for mouth_overlay."""
    k = held(track["visemes"], t)
    return k["v"], k.get("amt")


def poses(track):
    n = int(round(track["duration_s"] * track.get("fps", 30)))
    return [pose_at(track, i / track.get("fps", 30)) for i in range(n)]


if __name__ == "__main__":
    import sys
    tr = json.load(open(sys.argv[1]))
    ps = poses(tr)
    print(len(ps)); print(json.dumps(ps[12], indent=0)); print(json.dumps(ps[200]))
