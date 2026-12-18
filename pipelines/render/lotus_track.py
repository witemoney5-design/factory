"""Approximate per-frame boxes of Lotus in a LotusEpisode render (character, mouth, contact shadow), for visual QC.

Ported from my-video/src/story/LotusEpisode.tsx (place(), MOVES, Lotus). Approximations: noise-driven camera moves
(drift, shake) are taken as their mean, breathing scale (0.7 %) and sway (0.35 deg) are ignored, the head box in
render.json pose.head is read as normalised [x, y, w, h] of the pose image (hair top to chin), and the mouth as
x 32-68 %, y 76-96 % of it (checked by drawing the boxes on comedy frames 60-1000).
"""
from __future__ import annotations

import math

from .scenes import shot_frames, total_frames

W, H = 1080, 1920


def _ease(x: float) -> float:
    return (1 - math.cos(math.pi * x)) / 2


MOVES = {
    "slow-push": lambda k, t: (0, 0, 1 + 0.14 * k),
    "static-hold": lambda k, t: (0, 0, 1.04 + 0.01 * k),
    "orbit-drift": lambda k, t: (-50 + 100 * k, 0, 1.1),
    "rise": lambda k, t: (0, 90 - 160 * k, 1.08),
    "parallax-glide": lambda k, t: (60 - 120 * k, 0, 1.1),
    "creep-track": lambda k, t: (-40 * k, 0, 1 + 0.1 * k),
    "dutch-drift": lambda k, t: (0, 0, 1.08),
    "snap-zoom": lambda k, t: (0, 0, 1 + 0.22 * min(1, t / 0.25)),
    "crane-down": lambda k, t: (0, -110 + 150 * k, 1.1),
    "pan-reveal": lambda k, t: (-120 + 180 * k, 0, 1.12),
    "rack-detail": lambda k, t: (0, 0, 1.15 + 0.08 * k),
    "drift": lambda k, t: (0, 0, 1.06),
    "whip-pan": lambda k, t: (max(0.0, 1 - t / 0.25) * 600, 0, 1.06),
    "shake": lambda k, t: (0, 0, 1.08),
}


def _cam(s, t):
    k = _ease(min(1.0, t / max(0.1, s["end"] - s["start"])))
    return MOVES.get(s["cam"], MOVES["static-hold"])(k, t)


def _place(s, p):
    side = 1 if s["beat"] % 2 else -1
    upper = p.get("frame") in ("upper", "face")
    head_top = p["head"][1] if p.get("head") else 0
    if upper:
        top = -H * 0.03 if head_top < 0.01 else H * 0.12
        h = max(H * 0.86 if s["lotus"] == "narrate" else H * 0.8, H * 1.08 - top)
        return h, W / 2 + (0 if s["lotus"] == "narrate" else side * 150), top + h
    if s["lotus"] == "witness":
        return H * 0.62, W / 2 + side * 290, H * 1.03
    if s["lotus"] == "narrate":
        return H * 1.25, W / 2, H * 1.45
    if s.get("frame") in ("cowboy", "upper", "detail"):
        return H * 1.15, W / 2 + side * 210, H * 1.32
    return H * 0.74, W / 2 + side * 230, H * 1.04


def boxes(render: dict) -> dict[int, dict]:
    """{frame: {"char": [x,y,w,h], "mouth": [x,y,w,h] | None, "shadow": [x,y,w,h] | None}} for frames where Lotus is on screen."""
    out = {}
    n = total_frames(render)
    spans = shot_frames(render)
    for s, (fa, fe) in zip(render["shots"], spans):
        p = s.get("pose")
        if not p or s.get("lotus") == "absent":
            continue
        lh, lx, lbottom = _place(s, p)
        for f in range(fa, min(fe, n)):
            t = (f - fa) / 30
            cx, cy, z = _cam(s, t)
            h = lh * (0.96 + 0.04 * z)
            w = h * p["w"] / p["h"]
            enter = 1.0 if s.get("part", 0) > 0 else min(1.0, t / 0.35)
            walk = (-30 + 60 * t / max(1e-6, s["end"] - s["start"])) if "--walk--" in p["src"] else 0
            left = lx - w / 2 + cx * 1.18 + walk
            top = lbottom - h + cy * 1.18 + (1 - enter) * 24
            rec = {"char": [left, top, w, h], "mouth": None, "face": None, "shadow": None, "opacity": enter}
            if p.get("head"):
                hx, hy, hw, hh = p["head"]
                rec["mouth"] = [left + (hx + 0.32 * hw) * w, top + (hy + 0.76 * hh) * h, 0.36 * hw * w, 0.2 * hh * h]
                # face interior (inner 60 % of the head box): no transparent pixels, no layer edges
                rec["face"] = [left + (hx + 0.2 * hw) * w, top + (hy + 0.25 * hh) * h, 0.6 * hw * w, 0.7 * hh * h]
            if not p.get("touches_bottom") or lbottom < H:
                rec["shadow"] = [lx - w * 0.35 + cx, lbottom - h * 0.025 + cy, w * 0.7, h * 0.05]
            out[f] = rec
    return out


def mouth_track(render: dict) -> dict[str, list]:
    return {str(f): r["mouth"] for f, r in boxes(render).items() if r["mouth"] and r["opacity"] > 0.5}


def char_track(render: dict) -> dict[str, list]:
    return {str(f): r["char"] for f, r in boxes(render).items() if r["opacity"] > 0.5}


def face_track(render: dict) -> dict[str, list]:
    return {str(f): r["face"] for f, r in boxes(render).items() if r["face"] and r["opacity"] > 0.5}
