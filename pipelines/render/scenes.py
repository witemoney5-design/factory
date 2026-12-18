"""Scene ranges from a LotusEpisode render.json, and the per-scene slice that determines its pixels.

The composition (my-video/src/story/LotusEpisode.tsx) is time-local: frame f shows
  - each shot as a <Sequence from=round(start*30) durationInFrames=round(end*30)-from> (the last shot runs to `total`),
  - a transition overlay during the first 0.4 s of a shot, captions while start <= t < end + 0.08,
  - the series title for 0.8 < t < 4, the outro after outro.at, and grain/vignette from global `grade` and t.
So a scene's frames depend only on the global look fields, its absolute frame range, and the shots, captions,
series and outro that touch that range. That is the cache slice. (Assumption, checked by reading the TSX; the
scene-vs-full SSIM verification in pipeline.verify() is the measured check.)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from .util import js_round

# Top-level fields that never change video pixels of a muted render, or are handled per scene.
PER_TIME = {"shots", "captions", "outro", "series", "total"}
NOT_VISUAL = {"log", "voice", "audio", "title", "genre"}
TRANSITION_S = 0.4      # transition overlay length after a shot start (LotusEpisode.transition)
CAPTION_TAIL_S = 0.08   # captions stay up until end + 0.08 s
SERIES_WINDOW = (0.8, 4.0)


def load(path) -> dict:
    return json.loads(Path(path).read_text())


def total_frames(d: dict) -> int:
    # calcLotus: durationInFrames = Math.ceil(data.total * 30); the composition fps is 30.
    return int(math.ceil(d["total"] * d.get("fps", 30) - 1e-9))


def shot_frames(d: dict) -> list[tuple[int, int]]:
    """[from, end) frame range of every shot's <Sequence>."""
    fps, shots = d.get("fps", 30), d["shots"]
    out = []
    for i, s in enumerate(shots):
        a = js_round(s["start"] * fps)
        end = js_round((d["total"] if i == len(shots) - 1 else s["end"]) * fps)
        out.append((a, a + max(1, end - a)))
    return out


def derive(d: dict, granularity: str = "shot", min_frames: int = 15) -> list[dict]:
    """Split the episode into scenes at shot starts ('shot') or beat starts ('beat').

    Returns [{"index", "start", "end"}] with inclusive frame numbers covering 0..N-1 without gaps.
    Scenes shorter than min_frames merge into the previous one (the first scene absorbs the lead-in before shot 0).
    """
    n = total_frames(d)
    cuts = set()
    prev_key = None
    for s, (a, _) in zip(d["shots"], shot_frames(d)):
        key = (s.get("act"), s.get("beat")) if granularity == "beat" else None
        if granularity == "shot" or key != prev_key:
            cuts.add(a)
        prev_key = key
    bounds = sorted(c for c in cuts if 0 < c < n)
    edges = [0]
    for c in bounds:
        if c - edges[-1] >= min_frames:
            edges.append(c)
    if n - edges[-1] < min_frames and len(edges) > 1:
        edges.pop()
    edges.append(n)
    return [{"index": i, "start": edges[i], "end": edges[i + 1] - 1} for i in range(len(edges) - 1)]


def scene_slice(d: dict, scene: dict) -> dict:
    """Everything in render.json that can affect the pixels of frames scene.start..scene.end."""
    fps = d.get("fps", 30)
    a, b = scene["start"], scene["end"]
    t0, t1 = a / fps, (b + 1) / fps
    shots = []
    for i, (s, (fa, fe)) in enumerate(zip(d["shots"], shot_frames(d))):
        overlaps = fa <= b and fe > a
        transition_in = t0 - TRANSITION_S - 1 / fps <= s["start"] < t1 - 1e-9
        if overlaps or transition_in:
            shots.append({"i": i, "from": fa, "end": fe, **s})
    caps = [c for c in d.get("captions", []) if c["start"] < t1 and c["end"] + CAPTION_TAIL_S + 1 / fps >= t0]
    out = {
        "global": {k: v for k, v in d.items() if k not in PER_TIME | NOT_VISUAL},
        "range": [a, b],
        "shots": shots,
        "captions": caps,
    }
    if d.get("series") and t0 <= SERIES_WINDOW[1] and t1 >= SERIES_WINDOW[0]:
        out["series"] = d["series"]
    o = d.get("outro")
    if o and t1 >= o.get("at", 1e9):
        out["outro"] = o
    if b >= total_frames(d) - 1 or any(sh["i"] == len(d["shots"]) - 1 for sh in shots):
        out["total"] = d["total"]  # the last shot's Sequence and the composition length depend on it
    return out


def scene_assets(d: dict, scene_or_slice: dict) -> list[str]:
    """public/-relative asset paths referenced by the scene (plates and Lotus cut-outs)."""
    sl = scene_or_slice if "shots" in scene_or_slice and "range" in scene_or_slice else scene_slice(d, scene_or_slice)
    out = set()
    for s in sl["shots"]:
        if s.get("plate"):
            out.add(s["plate"])
        if s.get("pose") and s["pose"].get("src"):
            out.add(s["pose"]["src"])
    return sorted(out)
