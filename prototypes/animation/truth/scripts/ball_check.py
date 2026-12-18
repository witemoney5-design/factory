"""T-069 v2: reject an oval (American/rugby) ball. A 1914 association football is round.

Mask = the largest dark, non-blue blob (leather against frost and ice: value < 0.42, not a saturated ice blue;
brown leather under cold light measures purple-brown, so hue alone does not work), cleaned with an opening (drops
barbed wire) and a closing (bridges laces and seams); an ellipse is fitted to its convex hull. Round enough when minor/major >= 0.85 (a sphere projects to a near circle). Writes an overlay
next to each image (<name>-ballmask.jpg) so a person can see what was measured.

    python ball_check.py cand1.png [cand2.png ...]      -> one JSON line per image
"""
import json
import sys
import cv2
import numpy as np

MIN_RATIO = 0.85


def check(path):
    bgr = cv2.imread(path); h, w = bgr.shape[:2]
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    hue, s, v = hsv[..., 0].astype(int) * 2, hsv[..., 1] / 255, hsv[..., 2] / 255
    m = ((v < 0.42) & ~((hue >= 185) & (hue <= 235) & (s > 0.35))).astype(np.uint8) * 255
    m[: int(0.12 * h)] = 0  # sky and horizon line
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41)))  # bridge laces and seams
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cs:
        return {"image": path, "ok": False, "why": "no brown blob"}
    def score(q):  # big and solid (a ball), not big and ragged (a dark puddle)
        ha = cv2.contourArea(cv2.convexHull(q))
        return cv2.contourArea(q) * (cv2.contourArea(q) / ha) ** 3 if ha > 0 else 0
    c = max(cs, key=score)
    hull = cv2.convexHull(c)
    if len(hull) < 5:
        return {"image": path, "ok": False, "why": "blob too small"}
    (cx, cy), (a, b), ang = cv2.fitEllipse(hull)
    ratio = min(a, b) / max(a, b)
    area = cv2.contourArea(c) / (h * w)
    fill = cv2.contourArea(c) / (np.pi * a * b / 4)
    ov = bgr.copy(); ov[m > 0] = (0.5 * ov[m > 0] + (0, 0, 127)).astype(np.uint8)
    cv2.ellipse(ov, ((cx, cy), (a, b), ang), (0, 255, 0), 3)
    cv2.imwrite(path.rsplit(".", 1)[0] + "-ballmask.jpg", cv2.resize(ov, (w // 2, h // 2)))
    ok = ratio >= MIN_RATIO and area > 0.01
    return {"image": path, "ok": bool(ok), "ratio": round(ratio, 3), "area_share": round(area, 4), "fill": round(fill, 3),
            "centre": [round(cx), round(cy)], "axes": [round(a), round(b)], "why": None if ok else ("oval" if ratio < MIN_RATIO else "too small")}


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(json.dumps(check(p)))
