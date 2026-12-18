"""Strict visual QC for a finished mp4: rejects 'slideshow' presentation (owner rejections of 2026-12-17/18).

Checks (each pass/fail with the measured numbers):
 whole_frame_bounce  motion that is one translation/scale/rotation of the whole image with nothing deforming
                     (camera move or bounce over a still picture).
 slideshow_static    long holds and stretches where nothing deforms (only rigid moves of still images, or no motion).
 still_image_cuts    frequent hard cuts (ffmpeg scdet) between segments that are themselves still images.
 static_mouth        mouth region barely changes while speech plays (mouth box track + audio energy; viseme track
                     from track.json when given).
 av_sync             container start/duration offsets, plus the lip-sync lag that best aligns mouth motion with the
                     audio envelope (needs a mouth track).
 floating            character feet visible but no darker contact band under them (needs a character box track).
 loudness            integrated loudness / true peak from inspect.py (ebur128).

Motion method (numpy, already installed on the studio machine): frames are decoded once by ffmpeg (gray, 540 px wide;
ffmpeg scdet finds cuts in the same pass). Pairs sampled at sample_fps are analysed at 270 px wide: a global shift by
phase correlation, per-block vectors (15 px blocks, +-4 px), a similarity model (pan/zoom/rotation) fitted to them,
then frame 0 is warped by that model and each block searches +-2 px again. The remaining residual is DEFORMATION:
a still picture moved rigidly (camera pan or zoom, a cut-out sliding over a plate) leaves ~0, while a mouth, a blink,
hair or cloth leave residual. Liveness is measured in the SUBJECT region (face box, else character box, else the
whole frame): a 1 s window is alive when its peak subject residual reaches alive_residual. Pairs within 0.5 s after
a cut are ignored (cut, fade-in). Mouth: change in the mouth box minus change in same-size boxes beside it (camera and
cut-out moves cancel), correlated with the speech energy; the lag of the best correlation is the lip-sync offset.
Thresholds: visual_qc_targets.json, calibrated on real files (experiments/benchmarks/render/README.md, Measured).

    python3 -m pipelines.render.visual_qc file.mp4 [--track track.json] [--mouth-box x,y,w,h] [--char-box x,y,w,h]
                                                    [--lotus-render-json render.json] [--speech-audio narration.wav]
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import subprocess
import sys
import threading
from pathlib import Path

from .util import FFMPEG, ffprobe, frame_rate, stream

try:
    import numpy as np
except ImportError:  # pragma: no cover - numpy is installed on the studio machine
    np = None

TARGETS_FILE = Path(__file__).with_name("visual_qc_targets.json")
DW = 540   # decode width (mouth, floating); motion runs at DW/2
_SCD = re.compile(r"lavfi\.scd\.score: ([\d.]+), lavfi\.scd\.time: ([\d.]+)")


def targets(overrides: dict | None = None) -> dict:
    t = {k: v for k, v in json.loads(TARGETS_FILE.read_text()).items() if not k.startswith("_")}
    t.update(overrides or {})
    return t


# ------------------------------------------------------------------ decoding

def decode(file, t: dict):
    """Yield (frame_index, gray uint8 array DH x DW) for every frame; scdet cut list is filled when the generator ends."""
    vs = stream(ffprobe(file), "video")
    w, h = int(vs["width"]), int(vs["height"])
    dh = int(round(DW * h / w / 2) * 2)
    fc = f"[0:v]scale={DW}:{dh}:flags=area,format=gray,split[a][b];[b]scdet=threshold={t['cut_score']}[s]"
    p = subprocess.Popen([FFMPEG, "-hide_banner", "-nostats", "-loglevel", "level+info", "-i", str(file), "-filter_complex", fc,
                          "-map", "[a]", "-f", "rawvideo", "-pix_fmt", "gray", "-", "-map", "[s]", "-f", "null", "-"],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    err = []
    th = threading.Thread(target=lambda: err.append(p.stderr.read().decode(errors="replace")), daemon=True)
    th.start()
    size, f = DW * dh, 0
    cuts: list = []
    try:
        while True:
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            yield f, np.frombuffer(buf, np.uint8).reshape(dh, DW), cuts
            f += 1
    finally:
        p.stdout.close()
        p.wait()
        th.join()
        p.stderr.close()
        cuts += [(float(tm), float(sc)) for sc, tm in _SCD.findall(err[0] if err else "")]


def _pool2(a):
    h, w = a.shape[0] // 2 * 2, a.shape[1] // 2 * 2
    a = a[:h, :w].astype(np.float32)
    return (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4


def _blur(a):
    p = np.pad(a, 1, mode="edge")
    return (p[:-2, :-2] + p[:-2, 1:-1] + p[:-2, 2:] + p[1:-1, :-2] + p[1:-1, 1:-1] + p[1:-1, 2:] + p[2:, :-2] + p[2:, 1:-1] + p[2:, 2:]) / 9


def _phase_shift(a, b):
    """Integer (dx, dy) such that b(x) ~ a(x - d)."""
    win = np.outer(np.hanning(a.shape[0]), np.hanning(a.shape[1])).astype(np.float32)
    fa, fb = np.fft.rfft2((a - a.mean()) * win), np.fft.rfft2((b - b.mean()) * win)
    r = fb * np.conj(fa)
    r /= np.abs(r) + 1e-6
    c = np.fft.irfft2(r, s=a.shape)
    iy, ix = np.unravel_index(int(np.argmax(c)), c.shape)
    dy = iy - a.shape[0] if iy > a.shape[0] // 2 else iy
    dx = ix - a.shape[1] if ix > a.shape[1] // 2 else ix
    return int(dx), int(dy), float(c.max())


def _fit_similarity(vx, vy, x, y, iters=2):
    """Trimmed least squares v = (tx + a*x - b*y, ty + b*x + a*y). Returns params and per-point residuals."""
    keep = np.ones(len(vx), bool)
    params = np.zeros(4)
    for _ in range(iters + 1):
        if keep.sum() < 4:
            break
        A = np.zeros((2 * keep.sum(), 4))
        xs, ys = x[keep], y[keep]
        A[0::2, 0], A[0::2, 2], A[0::2, 3] = 1, xs, -ys
        A[1::2, 1], A[1::2, 2], A[1::2, 3] = 1, ys, xs
        bb = np.empty(2 * keep.sum())
        bb[0::2], bb[1::2] = vx[keep], vy[keep]
        params = np.linalg.lstsq(A, bb, rcond=None)[0]
        res = np.hypot(vx - (params[0] + params[2] * x - params[3] * y), vy - (params[1] + params[2] * y + params[3] * x))
        med = float(np.median(res))
        new = res <= max(1.0, 2.5 * med)
        if (new == keep).all():
            break
        keep = new
    res = np.hypot(vx - (params[0] + params[2] * x - params[3] * y), vy - (params[1] + params[2] * y + params[3] * x))
    return params, res


def _search(src, tgt, y0, x0, nby, nbx, B, R, bx, by, tie=0.02):
    """Per-block best integer shift of src onto tgt within +-R around (bx, by); ties go to the smallest shift."""
    best = np.full((nby, nbx), np.inf, np.float32)
    bdx = np.full((nby, nbx), bx, np.float32)
    bdy = np.full((nby, nbx), by, np.float32)
    for dx, dy in sorted(((dx, dy) for dy in range(-R, R + 1) for dx in range(-R, R + 1)), key=lambda d: (abs(d[0]) + abs(d[1]), d)):
        sy, sx = by + dy, bx + dx
        cand = src[y0 - sy:y0 - sy + nby * B, x0 - sx:x0 - sx + nbx * B]
        sad = np.abs(tgt - cand).reshape(nby, B, nbx, B).mean(axis=(1, 3))
        better = sad < best - tie
        best = np.where(better, sad, best)
        bdx = np.where(better, sx, bdx)
        bdy = np.where(better, sy, bdy)
    return best, bdx, bdy


def _warp(a, params):
    """Bilinear sample of `a` at p - v(p), v the similarity motion field; also returns a validity mask."""
    H, W = a.shape
    tx, ty, za, rb = params
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx, dy = xx - W / 2, yy - H / 2
    sx = xx - (tx + za * dx - rb * dy)
    sy = yy - (ty + rb * dx + za * dy)
    ok = (sx >= 0) & (sx <= W - 1) & (sy >= 0) & (sy <= H - 1)
    sx, sy = np.clip(sx, 0, W - 1.001), np.clip(sy, 0, H - 1.001)
    x0, y0 = sx.astype(np.int32), sy.astype(np.int32)
    fx, fy = sx - x0, sy - y0
    out = (a[y0, x0] * (1 - fx) * (1 - fy) + a[y0, x0 + 1] * fx * (1 - fy) + a[y0 + 1, x0] * (1 - fx) * fy + a[y0 + 1, x0 + 1] * fx * fy)
    return out.astype(np.float32), ok


def pair_motion(f0, f1, t: dict, mask) -> dict:
    """Motion and deformation between two sampled frames (float32, motion resolution).

    Stage 1: global shift by phase correlation, per-block vectors (+-search_px), similarity model fitted to them.
    Stage 2: frame 0 warped by that model, per-block residual after a +-2 px local search = deformation
    (what no rigid move of the picture or of a cut-out layer explains)."""
    a, b = _blur(f0), _blur(f1)
    s0, s1 = a.std() + 1e-6, b.std() + 1e-6
    a = (a - a.mean()) / s0 * s1 + b.mean()   # global brightness/contrast change (flicker, fades) is not deformation
    gx, gy, _ = _phase_shift(a, b)
    H, W = a.shape
    R, B = t["search_px"], t["block_px"]
    if abs(gx) > t["max_global_px"] or abs(gy) > t["max_global_px"]:
        return {"fast_pan": True, "gx": gx, "gy": gy}
    m = R + max(abs(gx), abs(gy))
    nby, nbx = (H - 2 * m) // B, (W - 2 * m) // B
    y0, x0 = m + ((H - 2 * m) - nby * B) // 2, m + ((W - 2 * m) - nbx * B) // 2
    tgt = b[y0:y0 + nby * B, x0:x0 + nbx * B]
    best, bdx, bdy = _search(a, tgt, y0, x0, nby, nbx, B, R, gx, gy)
    tex = tgt.reshape(nby, B, nbx, B).std(axis=(1, 3))
    valid = mask[y0:y0 + nby * B:B, x0:x0 + nbx * B:B][:nby, :nbx] if mask is not None else np.ones((nby, nbx), bool)
    textured = valid & (tex >= t["texture_min"])
    yy, xx = np.mgrid[0:nby, 0:nbx]
    cx = (x0 + (xx + 0.5) * B - W / 2)[textured]
    cy = (y0 + (yy + 0.5) * B - H / 2)[textured]
    vx, vy = bdx[textured], bdy[textured]
    if textured.sum() >= 6:
        params, res = _fit_similarity(vx.astype(float), vy.astype(float), cx, cy)
        model = np.hypot(params[0] + params[2] * cx - params[3] * cy, params[1] + params[2] * cy + params[3] * cx)
        global_px, mean_motion = float(model.mean()), float(np.hypot(vx, vy).mean())
        global_share = float((res <= t["global_residual_px"]).mean())
        layer_share = float((res > t["layer_residual_px"]).mean())
    else:
        params, global_px, global_share, layer_share, mean_motion = np.array([gx, gy, 0.0, 0.0]), float(np.hypot(gx, gy)), 1.0, 0.0, 0.0
    aw, ok = _warp(a, params)
    R2 = t["local_search_px"]
    best2, _, _ = _search(np.pad(aw, R2, mode="edge"), tgt, y0 + R2, x0 + R2, nby, nbx, B, R2, 0, 0)
    okb = ok[y0:y0 + nby * B, x0:x0 + nbx * B].reshape(nby, B, nbx, B).all(axis=(1, 3))
    v2 = valid & okb
    deform = v2 & (best2 > t["deform_residual"])
    return {"gx": gx, "gy": gy, "global_px": round(global_px, 3), "mean_motion_px": round(mean_motion, 3),
            "global_share": round(global_share, 4), "layer_share": round(layer_share, 4),
            "deform_blocks": int(deform.sum()), "deform_share": round(float(deform.sum() / max(1, v2.sum())), 5),
            "residual_p99": round(float(np.percentile(best2[v2], 99)), 3) if v2.any() else 0.0,
            "residual_mean": round(float(best2[v2].mean()), 3) if v2.any() else 0.0,
            "blocks": int(v2.sum()), "over": [int((v2 & (best2 > x)).sum()) for x in (3, 4, 6, 8, 12)],
            "zoom": round(float(params[2]), 5), "raw_change": round(float(np.abs(f1 - f0).mean()), 3),
            "_map": (deform, v2, y0, x0, B, best2)}


def _subject_blocks(pm, box, scale) -> tuple[int, int] | None:
    """(deforming blocks, valid blocks) of a pair inside a box given in source pixels."""
    if "_map" not in pm:
        return None
    deform, valid, y0, x0, B, res = pm["_map"]
    if box is None:
        return int(deform.sum()), int(valid.sum()), round(float(res[valid].max()), 2) if valid.any() else 0.0
    x, y, w, h = [v * scale for v in box]
    j0, j1 = max(0, int((x - x0) // B)), min(deform.shape[1], int(math.ceil((x + w - x0) / B)))
    i0, i1 = max(0, int((y - y0) // B)), min(deform.shape[0], int(math.ceil((y + h - y0) / B)))
    if j1 <= j0 or i1 <= i0:
        return 0, 0, 0.0
    v = valid[i0:i1, j0:j1]
    return int(deform[i0:i1, j0:j1].sum()), int(v.sum()), round(float(res[i0:i1, j0:j1][v].max()), 2) if v.any() else 0.0


# ------------------------------------------------------------------ audio

def audio_envelope(file, fps: float, rate: int = 16000):
    """RMS in dBFS per video frame of the first audio stream of `file` (numpy array), or None if there is no audio."""
    r = subprocess.run([FFMPEG, "-hide_banner", "-v", "error", "-i", str(file), "-map", "0:a:0", "-ac", "1", "-ar", str(rate),
                        "-f", "s16le", "-"], capture_output=True)
    if r.returncode != 0 or not r.stdout:
        return None
    a = np.frombuffer(r.stdout[: len(r.stdout) // 2 * 2], np.int16).astype(np.float32) / 32768
    n = rate / fps
    frames = int(len(a) / n)
    out = np.empty(frames, np.float32)
    for i in range(frames):
        seg = a[int(i * n):int((i + 1) * n)]
        out[i] = 10 * math.log10(float((seg * seg).mean()) + 1e-12)
    return out


def speech_from_envelope(db, fps, min_dbfs=-45.0, above_floor=12.0, gap_s=0.25, min_s=0.2):
    if db is None or not len(db):
        return []
    thr = max(min_dbfs, float(np.percentile(db, 10)) + above_floor)
    on = db >= thr
    segs, start, last = [], None, None
    for i, v in enumerate(on):
        if v:
            if start is None or (i - last) / fps > gap_s:
                if start is not None:
                    segs.append([start / fps, (last + 1) / fps])
                start = i
            last = i
    if start is not None:
        segs.append([start / fps, (last + 1) / fps])
    return [[round(a, 3), round(b, 3)] for a, b in segs if b - a >= min_s]


def speech_from_visemes(vis: list, duration: float):
    """Track visemes [{t, v, amt}] -> speech intervals (viseme != X) and change times."""
    segs, cur = [], None
    for i, x in enumerate(vis):
        end = vis[i + 1]["t"] if i + 1 < len(vis) else duration
        if x["v"] != "X":
            if cur is None:
                cur = [x["t"], end]
            else:
                cur[1] = end
        elif cur is not None:
            segs.append(cur)
            cur = None
    if cur is not None:
        segs.append(cur)
    changes = [x["t"] for i, x in enumerate(vis) if i and x["v"] != vis[i - 1]["v"]]
    return [[round(a, 3), round(b, 3)] for a, b in segs], changes


# ------------------------------------------------------------------ main analysis

def _box(track, f):
    if track is None:
        return None
    if isinstance(track, (list, tuple)):
        return track
    return track.get(f) or track.get(str(f))


def _crop(img, box, sx, sy):
    x, y, w, h = box
    x0, y0 = max(0, int(round(x * sx))), max(0, int(round(y * sy)))
    x1, y1 = min(img.shape[1], int(round((x + w) * sx))), min(img.shape[0], int(round((y + h) * sy)))
    return (x0, y0, x1, y1) if x1 - x0 >= 2 and y1 - y0 >= 2 else None


def analyse(file, t: dict, mouth_track=None, char_track=None, face_track=None) -> dict:
    """Decode once; per sampled pair motion/deformation (subject = face box, else character box, else frame),
    per frame mouth and reference-region change, and contact-band luma under visible feet."""
    if np is None:
        raise RuntimeError("numpy is not installed: visual QC needs it")
    pr = ffprobe(file)
    vs = stream(pr, "video")
    W, H = int(vs["width"]), int(vs["height"])
    fps = frame_rate(vs) or 30.0
    dur = float(pr["format"]["duration"])
    step = max(1, int(round(fps / t["sample_fps"])))
    sx = DW / W
    pairs, mouth, contact = [], {}, []
    prev_s, prev_f, mask = None, None, None
    char_frames = 0
    cuts = []
    for f, img, cuts in decode(file, t):
        sy = img.shape[0] / H
        if mask is None:
            mh, mw = img.shape[0] // 2, img.shape[1] // 2
            mask = np.ones((mh, mw), bool)
            for rx, ry, rw, rh in t["ignore_regions"]:
                mask[int(ry * mh):int((ry + rh) * mh), int(rx * mw):int((rx + rw) * mw)] = False
        if f % step == 0:
            cur = _pool2(img)
            if prev_s is not None:
                pm = pair_motion(prev_s, cur, t, mask)
                fbox, cbox = _box(face_track, f), _box(char_track, f)
                sb = _subject_blocks(pm, fbox or cbox, (DW // 2) / W)
                pm.pop("_map", None)
                pm["subject"] = "face" if fbox else "character" if cbox else "frame"
                if sb:
                    pm["subject_deform_blocks"], pm["subject_blocks"], pm["subject_max_residual"] = sb
                pairs.append({"t": round(f / fps, 3), **pm})
            prev_s = cur
        mb, pb = _box(mouth_track, f), _box(mouth_track, f - 1)
        if mb and pb and prev_f is not None:
            vals = []
            for ox in (0.0, -1.0, 1.0):  # the mouth box, then same-size boxes left and right of it (cheeks: reference)
                c1 = _crop(img, [mb[0] + ox * mb[2], mb[1], mb[2], mb[3]], sx, sy)
                c0 = _crop(prev_f, [pb[0] + ox * pb[2], pb[1], pb[2], pb[3]], sx, sy)
                if not (c1 and c0):
                    vals.append(None)
                    continue
                hh, ww = min(c1[3] - c1[1], c0[3] - c0[1]), min(c1[2] - c1[0], c0[2] - c0[0])
                m1 = img[c1[1]:c1[1] + hh, c1[0]:c1[0] + ww].astype(np.float32)
                m0 = prev_f[c0[1]:c0[1] + hh, c0[0]:c0[0] + ww].astype(np.float32)
                vals.append(float(np.abs(m1 - m0).mean()))
            if vals[0] is not None:
                refs = [v for v in vals[1:] if v is not None]
                mouth[f] = (vals[0], statistics.fmean(refs) if refs else 0.0)
        cb = _box(char_track, f)
        if cb:
            char_frames += 1
            x, y, w, h = cb
            bottom = y + h
            if bottom <= H * (1 - t["feet_margin"]) and bottom > 0:
                band_h = max(4.0, h * t["contact_band"])
                yb = bottom - band_h * 0.2   # the band just under the feet (a contact shadow sits here)
                under = _crop(img, [x + 0.2 * w, yb, 0.6 * w, band_h], sx, sy)
                left = _crop(img, [x - 0.9 * w, yb, 0.4 * w, band_h], sx, sy)    # floor beside the figure (reference)
                right = _crop(img, [x + 1.5 * w, yb, 0.4 * w, band_h], sx, sy)
                sides = [img[c[1]:c[3], c[0]:c[2]].mean() for c in (left, right) if c]
                if under and sides:
                    u = float(img[under[1]:under[3], under[0]:under[2]].mean())
                    contact.append({"f": f, "ratio": round(u / max(1.0, float(np.mean(sides))), 3)})
                else:
                    contact.append({"f": f, "ratio": None})
        prev_f = img
    return {"width": W, "height": H, "fps": fps, "duration_s": dur, "frames": f + 1 if prev_f is not None else 0,
            "sample_step": step, "pairs": pairs, "cuts": [{"t": round(c, 3), "score": s} for c, s in cuts],
            "mouth": mouth, "contact": contact, "char_frames": char_frames}


# ------------------------------------------------------------------ checks

def _mark_cuts(a, settle_s: float = 0.5):
    """Flag sampled pairs that straddle a detected cut or fall in the `settle_s` after it (cut, fade-in, transition)."""
    dt = a["sample_step"] / a["fps"]
    cuts = [c["t"] for c in a["cuts"]]
    for p in a["pairs"]:
        p["cut"] = any(p["t"] - dt - 1e-6 < c <= p["t"] + 1e-6 or c < p["t"] <= c + settle_s for c in cuts)
    return [p for p in a["pairs"] if not p["cut"]]


def _alive(p) -> float:
    """Strongest non-rigid change in the subject region of a pair (luma levels at motion size)."""
    return 0.0 if p.get("fast_pan") else p.get("subject_max_residual", 0.0)


def _moving(p, t) -> bool:
    return bool(p.get("fast_pan")) or p["global_px"] >= t["moving_px"]


def check_bounce(a, t) -> dict:
    """A 1 s window is 'bounce' when the picture moves as a whole in most of its pairs while the subject does not deform."""
    ps = _mark_cuts(a)
    wins = _windows(a, t, ps)
    bounce = [w for w in wins if w["moving_share"] >= t["bounce_moving_share"] and w["static"]]
    moving = [w for w in wins if w["moving_share"] >= t["bounce_moving_share"]]
    share = len(bounce) / max(1, len(wins))
    return {"ok": share < t["bounce_time_share_max"], "bounce_time_share": round(share, 3),
            "moving_time_share": round(len(moving) / max(1, len(wins)), 3),
            "bounce_of_moving": round(len(bounce) / max(1, len(moving)), 3), "windows": len(wins),
            "subject": _subject(ps), "threshold": {k: t[k] for k in ("bounce_time_share_max", "moving_px", "bounce_moving_share", "alive_residual")}}


def _subject(ps):
    kinds = {p.get("subject") for p in ps}
    return "face" if "face" in kinds else "character" if "character" in kinds else "frame"


def _windows(a, t, ps):
    win, out = t["window_s"], []
    for k in range(int(math.ceil(a["duration_s"] / win))):
        inside = [p for p in ps if k * win < p["t"] <= (k + 1) * win]
        if inside:
            peak = max(_alive(p) for p in inside)
            mv = sum(1 for p in inside if _moving(p, t)) / len(inside)
            out.append({"start": round(k * win, 2), "peak_residual": round(peak, 2), "static": peak < t["alive_residual"], "moving_share": round(mv, 2)})
    return out


def check_static(a, t) -> dict:
    ps = _mark_cuts(a)
    wins = _windows(a, t, ps)
    share = sum(1 for w in wins if w["static"]) / max(1, len(wins))
    longest = run = 0.0
    for w in wins:
        run = run + t["window_s"] if w["static"] else 0.0
        longest = max(longest, run)
    ok = share < t["static_time_share_max"] and longest < t["longest_hold_max_s"]
    return {"ok": ok, "static_time_share": round(share, 3), "longest_static_s": round(longest, 2), "windows": len(wins),
            "median_window_peak_residual": statistics.median(w["peak_residual"] for w in wins) if wins else None,
            "subject": _subject(ps),
            "threshold": {k: t[k] for k in ("static_time_share_max", "longest_hold_max_s", "alive_residual")}}


def check_cuts(a, t) -> dict:
    dur = a["duration_s"]
    ps = _mark_cuts(a)
    cuts = [c["t"] for c in a["cuts"]]
    edges = [0.0, *cuts, dur]
    wins = _windows(a, t, ps)
    segs = []
    for s, e in zip(edges, edges[1:]):
        inside = [w for w in wins if s - 1e-6 <= w["start"] and w["start"] + t["window_s"] <= e + t["window_s"] / 2]
        if inside:
            st = sum(1 for w in inside if w["static"]) / len(inside)
            segs.append({"start": round(s, 2), "end": round(e, 2), "static_share": round(st, 3), "still_image": st >= 0.5})
    still = sum(x["end"] - x["start"] for x in segs if x["still_image"]) / max(1e-6, sum(x["end"] - x["start"] for x in segs))
    per_min = len(cuts) / (dur / 60) if dur else 0.0
    ok = not (per_min >= t["cuts_per_min_max"] and still >= t["still_image_share_max"])
    return {"ok": ok, "cuts": len(cuts), "cuts_per_min": round(per_min, 2), "still_image_time_share": round(still, 3),
            "segments": segs, "threshold": {k: t[k] for k in ("cuts_per_min_max", "still_image_share_max", "cut_score")}}


def _xcorr_lag(x, y, max_lag):
    """Lag L (frames) maximising corr(x[i], y[i - L]); L > 0: x (mouth) follows y (audio)."""
    best = (0, -2.0)
    for L in range(-max_lag, max_lag + 1):
        if L >= 0:
            xs, ys = x[L:], y[:len(y) - L]
        else:
            xs, ys = x[:L], y[-L:]
        n = min(len(xs), len(ys))
        if n < 10:
            continue
        xs, ys = xs[:n], ys[:n]
        if xs.std() < 1e-3 or ys.std() < 1e-3:
            continue
        c = float(np.corrcoef(xs, ys)[0, 1])
        if c > best[1]:
            best = (L, c)
    return best


def _smooth(x, k):
    return np.convolve(x, np.ones(k) / k, mode="same") if k > 1 else x


def _mouth_series(a, n):
    """Per-frame mouth change minus the cheek reference change (camera and cut-out moves cancel), and a 'tracked' mask."""
    ex, have = np.zeros(n, np.float32), np.zeros(n, bool)
    for f, (m, ref) in a["mouth"].items():
        if f < n:
            ex[f], have[f] = m - ref, True
    return ex, have


def _speech_corr(a, t, env):
    """(lag frames, corr) between smoothed mouth excess change and smoothed speech energy, tracked frames only."""
    if env is None or len(env) < 20 or not a["mouth"]:
        return None
    n = min(len(env), a["frames"])
    ex, have = _mouth_series(a, n)
    if have.sum() < 30:
        return None
    e = np.clip(env[:n], -50, 0).astype(np.float32)
    k = t["sync_smooth_frames"]
    xs, es = _smooth(np.where(have, ex, ex[have].mean()), k), _smooth(np.where(have, e, e[have].mean()), k)
    return _xcorr_lag(xs, es, int(round(t["sync_search_s"] * a["fps"])))


def check_mouth(a, t, speech, env, visemes=None) -> dict:
    """Mouth must move with the voice: mouth-minus-cheek change correlates with speech energy, and is higher in speech."""
    if not a["mouth"]:
        return {"ok": None, "skipped": "no mouth track"}
    fps = a["fps"]
    if not speech:
        return {"ok": None, "skipped": "no speech found"}
    in_speech = lambda f: any(s <= f / fps < e for s, e in speech)
    sp = [m - r for f, (m, r) in a["mouth"].items() if in_speech(f)]
    qu = [m - r for f, (m, r) in a["mouth"].items() if not in_speech(f)]
    if len(sp) < 15:
        return {"ok": None, "skipped": "mouth not on screen during speech"}
    out = {"excess_change_speech": round(statistics.fmean(sp), 3), "excess_change_silence": round(statistics.fmean(qu), 3) if qu else None,
           "mouth_change_speech": round(statistics.fmean(m for f, (m, r) in a["mouth"].items() if in_speech(f)), 3),
           "speech_s": round(sum(e - s for s, e in speech), 2), "speech_frames_with_mouth": len(sp)}
    sc = _speech_corr(a, t, env)
    if sc:
        out["energy_corr"], out["energy_corr_lag_ms"] = round(sc[1], 3), round(1000 * sc[0] / fps)
    if visemes:
        changes = {int(round(c * fps)) for c in visemes}
        at = [m - r for f, (m, r) in a["mouth"].items() if f in changes or f - 1 in changes]
        off = [m - r for f, (m, r) in a["mouth"].items() if in_speech(f) and f not in changes and f - 1 not in changes]
        if at and off:
            out["viseme_change_excess"], out["no_change_excess"] = round(statistics.fmean(at), 3), round(statistics.fmean(off), 3)
    corr = out.get("energy_corr", 0.0)
    out["ok"] = corr >= t["mouth_corr_min"] and out["excess_change_speech"] >= t["mouth_excess_min"]
    out["threshold"] = {k: t[k] for k in ("mouth_corr_min", "mouth_excess_min", "sync_smooth_frames")}
    return out


def check_sync(file, a, t, env) -> dict:
    pr = ffprobe(file)
    vs, au = stream(pr, "video"), stream(pr, "audio")
    if not au:
        return {"ok": None, "skipped": "no audio"}
    st = abs(float(au.get("start_time") or 0) - float(vs.get("start_time") or 0))
    dd = abs(float(au.get("duration") or 0) - float(vs.get("duration") or 0))
    out = {"start_offset_s": round(st, 3), "duration_diff_s": round(dd, 3)}
    ok = st <= t["av_start_tolerance_s"] and dd <= t["av_duration_tolerance_s"]
    sc = _speech_corr(a, t, env)
    if sc:
        lag, c = sc
        ms = 1000 * (lag - t["sync_bias_frames"]) / a["fps"]
        out.update(lipsync_lag_ms=round(ms), lipsync_corr=round(c, 3), lipsync_measured=c >= t["sync_min_corr"])
        if c >= t["sync_min_corr"]:
            # lag > 0: mouth after sound (audio early). Limits: ITU-R BT.1359 detectability (Reported, not re-checked here).
            # sync_bias_frames: estimator offset measured on a perfectly synced synthetic clip (+1 frame).
            ok = ok and (-t["audio_late_max_ms"] <= ms <= t["audio_early_max_ms"])
    out["ok"] = ok
    out["threshold"] = {k: t[k] for k in ("av_start_tolerance_s", "av_duration_tolerance_s", "audio_early_max_ms", "audio_late_max_ms", "sync_min_corr")}
    return out


def check_floating(a, t) -> dict:
    if not a["char_frames"]:
        return {"ok": None, "skipped": "no character track"}
    c = [x for x in a["contact"] if x["ratio"] is not None]
    exp_share = len(a["contact"]) / max(1, a["char_frames"])
    if not c or exp_share < t["feet_visible_share_min"]:
        return {"ok": True, "feet_visible_share": round(exp_share, 3), "note": "feet not in frame: no ground contact expected"}
    no_contact = sum(1 for x in c if x["ratio"] > t["contact_ratio_max"]) / len(c)
    return {"ok": no_contact < t["no_contact_share_max"], "feet_visible_share": round(exp_share, 3), "no_contact_share": round(no_contact, 3),
            "median_contact_ratio": round(statistics.median(x["ratio"] for x in c), 3),
            "threshold": {"contact_ratio_max": t["contact_ratio_max"], "no_contact_share_max": t["no_contact_share_max"]}}


def check_loudness(file) -> dict:
    from .inspect import inspect as media_inspect
    r = media_inspect(file)
    m = r.get("measured", {})
    lf = [x for x in r["failures"] if "loudness" in x or "true peak" in x]
    return {"ok": not lf, "integrated_lufs": m.get("integrated_lufs"), "true_peak_dbtp": m.get("true_peak_dbtp"), "failures": lf,
            "other_media_failures": [x for x in r["failures"] if x not in lf]}


def qc(file, *, mouth_track=None, char_track=None, face_track=None, visemes=None, speech=None, speech_audio=None,
       targets_override: dict | None = None, loudness: bool = True, keep_pairs: bool = False) -> dict:
    """Run every check on a finished mp4. Tracks are {frame: [x,y,w,h]} dicts or one static [x,y,w,h] box (source px).
    face_track (or char_track) is the subject whose deformation proves the picture is alive; mouth_track drives the
    mouth and lip-sync checks; char_track drives the floating check. speech_audio: clean voice track if available."""
    t = targets(targets_override)
    a = analyse(file, t, mouth_track, char_track, face_track)
    env = audio_envelope(speech_audio or file, a["fps"])
    if speech is None:
        speech = speech_from_visemes(visemes, a["duration_s"])[0] if visemes else speech_from_envelope(env, a["fps"])
    changes = speech_from_visemes(visemes, a["duration_s"])[1] if visemes else None
    file_env = env if not speech_audio else audio_envelope(file, a["fps"])
    checks = {"whole_frame_bounce": check_bounce(a, t), "slideshow_static": check_static(a, t), "still_image_cuts": check_cuts(a, t),
              "static_mouth": check_mouth(a, t, speech, env, changes), "av_sync": check_sync(file, a, t, file_env),
              "floating": check_floating(a, t)}
    if loudness:
        checks["loudness"] = check_loudness(file)
    fails = [k for k, c in checks.items() if c.get("ok") is False]
    rep = {"file": str(file), "ok": not fails, "failed_checks": fails,
           "summary": {k: {kk: vv for kk, vv in c.items() if kk not in ("segments", "threshold")} for k, c in checks.items()},
           "checks": checks, "speech": speech, "cuts": a["cuts"], "targets": t}
    if keep_pairs:
        rep["pairs"] = a["pairs"]
        rep["mouth_series"] = {str(k): [round(v[0], 3), round(v[1], 3)] for k, v in sorted(a["mouth"].items())}
    return rep


def _parse_box(s):
    return [float(v) for v in s.split(",")] if s else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Strict visual QC (slideshow, bounce, static mouth, floating, sync, loudness)")
    ap.add_argument("file")
    ap.add_argument("--track", help="performance track.json with 'visemes' [{t, v, amt}] (speech and viseme timing)")
    ap.add_argument("--mouth-track", help="JSON {frame: [x,y,w,h]} in source pixels")
    ap.add_argument("--mouth-box", help="static mouth box x,y,w,h in source pixels")
    ap.add_argument("--char-track", help="JSON {frame: [x,y,w,h]} character box in source pixels")
    ap.add_argument("--char-box", help="static character box x,y,w,h")
    ap.add_argument("--face-track", help="JSON {frame: [x,y,w,h]} face interior box (subject for the liveness checks)")
    ap.add_argument("--face-box", help="static face box x,y,w,h")
    ap.add_argument("--lotus-render-json", help="derive mouth, face and character tracks from a LotusEpisode render.json")
    ap.add_argument("--speech", help="JSON [[start,end],...] seconds")
    ap.add_argument("--speech-audio", help="audio for speech detection and lip-sync (default: the file's own audio)")
    ap.add_argument("--targets", help="JSON threshold overrides")
    ap.add_argument("--no-loudness", action="store_true")
    ap.add_argument("--pairs", action="store_true", help="include per-pair motion stats and the mouth series")
    a = ap.parse_args(argv)
    mt = json.loads(Path(a.mouth_track).read_text()) if a.mouth_track else _parse_box(a.mouth_box)
    ct = json.loads(Path(a.char_track).read_text()) if a.char_track else _parse_box(a.char_box)
    ft = json.loads(Path(a.face_track).read_text()) if a.face_track else _parse_box(a.face_box)
    if a.lotus_render_json:
        from . import lotus_track
        d = json.loads(Path(a.lotus_render_json).read_text())
        mt, ct, ft = mt or lotus_track.mouth_track(d), ct or lotus_track.char_track(d), ft or lotus_track.face_track(d)
    vis = json.loads(Path(a.track).read_text()).get("visemes") if a.track else None
    sp = json.loads(Path(a.speech).read_text()) if a.speech else None
    rep = qc(a.file, mouth_track=mt, char_track=ct, face_track=ft, visemes=vis, speech=sp, speech_audio=a.speech_audio,
             targets_override=json.loads(Path(a.targets).read_text()) if a.targets else None, loudness=not a.no_loudness, keep_pairs=a.pairs)
    print(json.dumps(rep, indent=1, default=str))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
