"""Automatic visual quality assessment for anime frames (CPU, ONNX models via dghs-imgutils, MIT).

Scores one image on five checks and returns a 0..1 total:
- aesthetic: anime aesthetic model (percentile vs a large anime image set)
- adherence: share of the shot's required tags that a WD14 tagger finds in the image
- anatomy:   exactly the expected number of heads; hands detected are counted for review
- sharpness: Laplacian variance (blur check)
- identity:  CCIP distance to the character reference, when one is given (lower = same character)
Hard fails: the tagger recognises a known existing character (originality), or identity drift.
"""
from imgutils.metrics import anime_dbaesthetic, ccip_difference, laplacian_score
from imgutils.tagging import get_wd14_tags
from imgutils.detect import detect_heads, detect_hands

CCIP_SAME = 0.178  # dghs-imgutils default threshold for ccip-caformer-24-randaug-pruned (verify per model)

def assess(path, require, reference=None, heads=1, must=()):
    label, pct = anime_dbaesthetic(str(path))
    rating, general, chars = get_wd14_tags(str(path), character_threshold=0.6)
    found = [t for t in require if general.get(t.replace(" ", "_"), general.get(t, 0)) >= 0.35]
    adherence = len(found) / len(require) if require else 1.0
    n_heads = len(detect_heads(str(path)))
    n_hands = len(detect_hands(str(path)))
    sharp = laplacian_score(str(path))
    s = {
        "aesthetic": round(float(pct), 3), "aesthetic_label": label,
        "adherence": round(adherence, 3), "missing": [t for t in require if t not in found],
        "heads": n_heads, "hands": n_hands, "sharpness": round(sharp, 1),
        "known_characters": {k: round(v, 2) for k, v in chars.items()},
    }
    total = 0.45 * s["aesthetic"] + 0.35 * adherence + 0.1 * (1.0 if n_heads == heads else 0.0) + 0.1 * min(1.0, sharp / 150)
    fails = [f"missing required: {t}" for t in must if t in s["missing"]]
    if chars:
        fails.append("resembles an existing character: " + ", ".join(chars))
    if reference:
        d = ccip_difference(str(path), reference)
        s["identity_distance"] = round(float(d), 3)
        if d > CCIP_SAME:
            fails.append(f"identity drift {d:.3f} > {CCIP_SAME}")
    s["fails"] = fails
    s["total"] = round(0.0 if fails else total, 3)
    return s
