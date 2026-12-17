"""Visual QC against 'slideshow' presentation (owner rejection 2026-12-17 of the floating-cutout style).

Four measured checks, each pass/fail with numbers:
 1. whole_frame_bounce   motion between sampled frames is almost entirely explained by ONE translation+scale+rotation
                         of the whole image (camera move over a still), instead of local motion.
 2. static_imagery       share of 1 s windows with near-zero LOCAL motion (motion left after removing the global move).
 3. static_mouth         during speech, the mouth region barely changes (needs a mouth box track; speech from audio
                         energy or given intervals / a viseme track).
 4. plate_cuts           frequent hard cuts (ffmpeg scdet) between segments that are themselves still plates.

Method (stdlib + ffmpeg): one ffmpeg pass scales to 360x640, samples `sample_fps` frames/s into vidstabdetect, which
block-matches contrasty fields and writes local motion vectors; ffmpeg scdet scores cuts at full frame rate.
For each sampled pair we fit a similarity model (tx, ty, scale, rotation) to the vectors by trimmed least squares.
Fields whose vector the model explains are 'global'; fields with a residual > local_residual_px move on their own.
Thresholds live in visual_qc_targets.json and were calibrated on the three demos and synthetic clips
(experiments/benchmarks/render/README.md, 'Visual QC calibration').

    python3 -m pipelines.render.visual_qc file.mp4 [--mouth-track t.json] [--speech-audio narration.wav | --speech s.json]
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
import tempfile
from pathlib import Path

from .util import FFMPEG, ffprobe, frame_rate, run, stream

TARGETS_FILE = Path(__file__).with_name("visual_qc_targets.json")
AW, AH = 360, 640  # analysis size (vertical); other aspect ratios are scaled to AW wide


def targets(overrides: dict | None = None) -> dict:
    t = {k: v for k, v in json.loads(TARGETS_FILE.read_text()).items() if not k.startswith("_")}
    t.update(overrides or {})
    return t


# ---------------------------------------------------------------- motion analysis

_FRAME = re.compile(r"^Frame (\d+) \(List \d+ \[(.*)\]\)\s*$")
_LM = re.compile(r"\(LM (-?\d+) (-?\d+) (\d+) (\d+) (\d+) ([\d.]+) ([\d.]+)\)")
_SCD = re.compile(r"lavfi\.scd\.score: ([\d.]+), lavfi\.scd\.time: ([\d.]+)")


def _solve(a: list[list[float]], b: list[float]) -> list[float] | None:
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[p][c]) < 1e-9:
            return None
        m[c], m[p] = m[p], m[c]
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                for k in range(c, n + 1):
                    m[r][k] -= f * m[c][k]
    return [m[i][n] / m[i][i] for i in range(n)]


def fit_similarity(fields: list[tuple[float, float, float, float]], cx: float, cy: float, iters: int = 2):
    """fields: (vx, vy, x, y). Model v = (tx + a*dx - b*dy, ty + b*dx + a*dy), d = p - c (a ~ zoom-1, b ~ rotation).
    Returns (params, residuals) after trimmed refits."""
    use = list(range(len(fields)))
    params = [0.0, 0.0, 0.0, 0.0]
    for _ in range(iters + 1):
        ata = [[0.0] * 4 for _ in range(4)]
        atb = [0.0] * 4
        for i in use:
            vx, vy, x, y = fields[i]
            dx, dy = x - cx, y - cy
            for row, val in (([1, 0, dx, -dy], vx), ([0, 1, dy, dx], vy)):
                for r in range(4):
                    atb[r] += row[r] * val
                    for c in range(4):
                        ata[r][c] += row[r] * row[c]
        sol = _solve(ata, atb) if len(use) >= 3 else None
        if sol is None:
            break
        params = sol
        res = _residuals(fields, params, cx, cy)
        med = statistics.median(res) if res else 0
        keep = [i for i in range(len(fields)) if res[i] <= max(1.0, 2.5 * med)]
        if len(keep) < 3 or keep == use:
            break
        use = keep
    return params, _residuals(fields, params, cx, cy)


def _residuals(fields, p, cx, cy):
    tx, ty, a, b = p
    out = []
    for vx, vy, x, y in fields:
        dx, dy = x - cx, y - cy
        out.append(math.hypot(vx - (tx + a * dx - b * dy), vy - (ty + b * dx + a * dy)))
    return out


def _in_regions(x, y, regions, w, h):
    return any(rx * w <= x <= (rx + rw) * w and ry * h <= y <= (ry + rh) * h for rx, ry, rw, rh in regions)


def motion_scan(file, t: dict) -> dict:
    """One ffmpeg pass: vidstab motion fields at sample_fps and scdet cut scores. Returns per-pair stats and cuts."""
    pr = ffprobe(file)
    vs = stream(pr, "video")
    w, h = int(vs["width"]), int(vs["height"])
    aw, ah = AW, int(round(AW * h / w / 2) * 2)
    dur = float(pr["format"]["duration"])
    with tempfile.TemporaryDirectory() as td:
        trf = Path(td) / "m.trf"
        fc = (f"[0:v]scale={aw}:{ah},split[a][b];"
              f"[a]fps={t['sample_fps']},vidstabdetect=shakiness=5:accuracy=15:stepsize=6:mincontrast={t['min_contrast']}:result={trf}[o1];"
              f"[b]scdet=threshold={t['cut_score']}[o2]")
        r = run([FFMPEG, "-hide_banner", "-nostats", "-loglevel", "level+info", "-i", str(file), "-filter_complex", fc,
                 "-map", "[o1]", "-f", "null", "-", "-map", "[o2]", "-f", "null", "-"], timeout=1800)
        cuts = [(float(tm), float(sc)) for sc, tm in _SCD.findall(r.stderr)]
        lines = trf.read_text().splitlines()
    cut_times = [c for c, _ in cuts]
    step = 1.0 / t["sample_fps"]
    pairs = []
    for ln in lines:
        m = _FRAME.match(ln)
        if not m:
            continue
        idx = int(m.group(1))
        t1 = (idx - 1) * step  # vidstab numbers frames from 1; motion is from the previous sample to this one
        t0 = t1 - step
        if idx <= 1:
            continue
        if any(t0 - 1e-6 < c <= t1 + 1e-6 for c in cut_times):
            pairs.append({"t": round(t1, 3), "cut": True})
            continue
        fields = []
        for vx, vy, x, y, _sz, contrast, match in _LM.findall(m.group(2)):
            x, y = float(x), float(y)
            if _in_regions(x, y, t["ignore_regions"], aw, ah) or float(match) > t["max_match"]:
                continue
            fields.append((float(vx), float(vy), x, y))
        if len(fields) < t["min_fields"]:
            pairs.append({"t": round(t1, 3), "fields": len(fields), "few_fields": True})
            continue
        params, res = fit_similarity(fields, aw / 2, ah / 2)
        mags = [math.hypot(f[0], f[1]) for f in fields]
        tx, ty, a, b = params
        model = [math.hypot(tx + a * (x - aw / 2) - b * (y - ah / 2), ty + b * (x - aw / 2) + a * (y - ah / 2)) for _, _, x, y in fields]
        n = len(fields)
        local = sum(1 for r_ in res if r_ > t["local_residual_px"]) / n
        pairs.append({"t": round(t1, 3), "fields": n, "mean_motion_px": round(sum(mags) / n, 3),
                      "global_motion_px": round(sum(model) / n, 3), "local_share": round(local, 4),
                      "global_share": round(sum(1 for r_ in res if r_ <= t["global_residual_px"]) / n, 4),
                      "zoom": round(a, 5), "rot": round(b, 5), "tx": round(tx, 2), "ty": round(ty, 2)})
    return {"width": w, "height": h, "duration_s": dur, "analysis": [aw, ah], "sample_fps": t["sample_fps"],
            "pairs": pairs, "cuts": [{"t": round(c, 3), "score": s} for c, s in cuts]}


def _is_local(p, t):
    return p["local_share"] >= t["local_share_min"]


def check_bounce(scan, t) -> dict:
    ps = [p for p in scan["pairs"] if "local_share" in p]
    moving = [p for p in ps if p["global_motion_px"] >= t["moving_px"] or p["mean_motion_px"] >= t["moving_px"]]
    bounce = [p for p in moving if not _is_local(p, t)]
    ratio = len(bounce) / len(moving) if moving else 0.0
    ok = not (ratio >= t["bounce_ratio_max"] and len(moving) >= t["bounce_min_moving_share"] * max(1, len(ps)))
    return {"ok": ok, "bounce_ratio": round(ratio, 3), "moving_pairs": len(moving), "bounce_pairs": len(bounce),
            "analysed_pairs": len(ps), "mean_local_share_moving": round(statistics.fmean(p["local_share"] for p in moving), 4) if moving else None,
            "threshold": {"bounce_ratio_max": t["bounce_ratio_max"], "local_share_min": t["local_share_min"]}}


def _windows(scan, t):
    ps = [p for p in scan["pairs"] if "local_share" in p]
    win = t["window_s"]
    n = max(1, int(math.ceil(scan["duration_s"] / win)))
    out = []
    for k in range(n):
        inside = [p for p in ps if k * win < p["t"] <= (k + 1) * win]
        if not inside:
            continue
        static = sum(1 for p in inside if not _is_local(p, t)) / len(inside)
        out.append({"start": round(k * win, 2), "static_share": round(static, 3), "static": static >= t["window_static_share"],
                    "local_share_median": round(statistics.median(p["local_share"] for p in inside), 4)})
    return out


def check_static(scan, t) -> dict:
    wins = _windows(scan, t)
    share = sum(1 for w in wins if w["static"]) / len(wins) if wins else 0.0
    return {"ok": share < t["static_time_share_max"], "static_time_share": round(share, 3), "windows": len(wins),
            "static_windows": sum(1 for w in wins if w["static"]),
            "threshold": {"static_time_share_max": t["static_time_share_max"], "window_s": t["window_s"]}}


def check_cuts(scan, t) -> dict:
    dur = scan["duration_s"]
    cuts = [c["t"] for c in scan["cuts"]]
    edges = [0.0, *cuts, dur]
    ps = [p for p in scan["pairs"] if "local_share" in p]
    segs = []
    for a, b in zip(edges, edges[1:]):
        inside = [p for p in ps if a < p["t"] <= b]
        if not inside:
            continue
        st = sum(1 for p in inside if not _is_local(p, t)) / len(inside)
        segs.append({"start": round(a, 2), "end": round(b, 2), "static_share": round(st, 3), "still_plate": st >= t["segment_static_share"]})
    still_time = sum(s["end"] - s["start"] for s in segs if s["still_plate"])
    seg_time = sum(s["end"] - s["start"] for s in segs) or 1.0
    per_min = len(cuts) / (dur / 60) if dur else 0.0
    still_share = still_time / seg_time
    ok = not (per_min >= t["cuts_per_min_max"] and still_share >= t["still_plate_share_max"])
    return {"ok": ok, "cuts": len(cuts), "cuts_per_min": round(per_min, 2), "still_plate_time_share": round(still_share, 3),
            "segments": segs, "threshold": {"cuts_per_min_max": t["cuts_per_min_max"], "still_plate_share_max": t["still_plate_share_max"],
                                            "cut_score": t["cut_score"]}}


# ---------------------------------------------------------------- speech and mouth

def speech_intervals(audio_file, *, rate=16000, frame_s=0.02, min_dbfs=-45.0, above_floor_db=12.0, min_len_s=0.25, gap_s=0.25):
    """Speech (voice activity) from audio energy: RMS per 20 ms above max(min_dbfs, noise floor + above_floor_db)."""
    import subprocess
    raw = subprocess.run([FFMPEG, "-hide_banner", "-v", "error", "-i", str(audio_file), "-map", "0:a:0", "-ac", "1", "-ar", str(rate),
                          "-f", "s16le", "-"], capture_output=True, check=True).stdout
    import array
    a = array.array("h")
    a.frombytes(raw[: len(raw) // 2 * 2])
    n = int(rate * frame_s)
    db = []
    for i in range(0, len(a) - n + 1, n):
        s = sum(x * x for x in a[i:i + n]) / n
        db.append(10 * math.log10(s / (32768.0 ** 2)) if s > 0 else -120.0)
    if not db:
        return []
    floor = sorted(db)[len(db) // 10]
    thr = max(min_dbfs, floor + above_floor_db)
    segs, cur = [], None
    for i, v in enumerate(db):
        tm = i * frame_s
        if v >= thr:
            if cur and tm - cur[1] <= gap_s:
                cur[1] = tm + frame_s
            else:
                if cur:
                    segs.append(cur)
                cur = [tm, tm + frame_s]
    if cur:
        segs.append(cur)
    return [[round(s, 3), round(e, 3)] for s, e in segs if e - s >= min_len_s]


def mouth_activity(file, track: dict, *, scale: float = 0.5) -> dict[int, float]:
    """Mean absolute luma change (0-255) inside the mouth box between consecutive frames, the box following the track.
    Decodes gray frames at `scale` of the source size."""
    import subprocess
    vs = stream(ffprobe(file), "video")
    w, h = int(round(int(vs["width"]) * scale / 2) * 2), int(round(int(vs["height"]) * scale / 2) * 2)
    sx, sy = w / int(vs["width"]), h / int(vs["height"])
    boxes = {int(k): v for k, v in track.items()}
    size = w * h
    proc = subprocess.Popen([FFMPEG, "-hide_banner", "-v", "error", "-i", str(file), "-vf", f"scale={w}:{h}", "-pix_fmt", "gray",
                             "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    out, prev, f = {}, None, 0
    try:
        while True:
            buf = proc.stdout.read(size)
            if len(buf) < size:
                break
            box = boxes.get(f)
            if box and prev is not None:
                pf, pbox = prev
                bx, by, bw, bh = [int(round(v)) for v in (box[0] * sx, box[1] * sy, box[2] * sx, box[3] * sy)]
                px, py = int(round(pbox[0] * sx)), int(round(pbox[1] * sy))
                bw, bh = max(2, bw), max(2, bh)
                tot, cnt = 0, 0
                for row in range(bh):
                    y1, y0 = by + row, py + row
                    if not (0 <= y1 < h and 0 <= y0 < h):
                        continue
                    x1a, x0a = max(0, bx), max(0, px)
                    width = min(w - x1a, w - x0a, bw)
                    if width <= 0:
                        continue
                    r1 = buf[y1 * w + x1a: y1 * w + x1a + width]
                    r0 = pf[y0 * w + x0a: y0 * w + x0a + width]
                    tot += sum(abs(p - q) for p, q in zip(r1, r0))
                    cnt += width
                if cnt:
                    out[f] = tot / cnt
            prev = (buf, box) if box else None
            f += 1
    finally:
        proc.stdout.close()
        proc.wait()
    return out


def check_mouth(file, track: dict | None, speech: list | None, t: dict, fps: float) -> dict:
    if not track:
        return {"ok": None, "skipped": "no mouth track"}
    if not speech:
        return {"ok": None, "skipped": "no speech detected"}
    act = mouth_activity(file, track)
    segs, still_time, sp_time = [], 0.0, 0.0
    for s, e in speech:
        vals = [v for f, v in act.items() if s <= f / fps < e]
        if not vals:
            continue
        mean = statistics.fmean(vals)
        still = mean < t["mouth_change_min"]
        segs.append({"start": s, "end": e, "mouth_change": round(mean, 3), "static": still})
        sp_time += e - s
        still_time += (e - s) if still else 0
    quiet = [v for f, v in act.items() if not any(s <= f / fps < e for s, e in speech)]
    share = still_time / sp_time if sp_time else 0.0
    return {"ok": share < t["static_mouth_share_max"] if segs else None, "static_speech_share": round(share, 3),
            "speech_segments": len(segs), "speech_s": round(sp_time, 2),
            "mouth_change_speech_mean": round(statistics.fmean(s["mouth_change"] for s in segs), 3) if segs else None,
            "mouth_change_silence_mean": round(statistics.fmean(quiet), 3) if quiet else None,
            "segments": segs, "threshold": {"mouth_change_min": t["mouth_change_min"], "static_mouth_share_max": t["static_mouth_share_max"]}}


# ---------------------------------------------------------------- entry point

def qc(file, *, mouth_track: dict | None = None, speech: list | None = None, speech_audio=None,
       targets_override: dict | None = None) -> dict:
    t = targets(targets_override)
    scan = motion_scan(file, t)
    checks = {"whole_frame_bounce": check_bounce(scan, t), "static_imagery": check_static(scan, t),
              "plate_cuts": check_cuts(scan, t)}
    if mouth_track is not None:
        if speech is None:
            speech = speech_intervals(speech_audio or file)
        fps = frame_rate(stream(ffprobe(file), "video")) or 30.0
        checks["static_mouth"] = check_mouth(file, mouth_track, speech, t, fps)
    else:
        checks["static_mouth"] = {"ok": None, "skipped": "no mouth track"}
    fails = [k for k, c in checks.items() if c.get("ok") is False]
    return {"file": str(file), "ok": not fails, "failed_checks": fails, "checks": checks,
            "summary": {k: {kk: vv for kk, vv in c.items() if kk not in ("segments", "threshold")} for k, c in checks.items()},
            "scan": {k: v for k, v in scan.items() if k != "pairs"}, "targets": t}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Visual QC: slideshow detection (JSON pass/fail with numbers)")
    ap.add_argument("file")
    ap.add_argument("--mouth-track", help="JSON {frame: [x,y,w,h]} in source pixels")
    ap.add_argument("--lotus-render-json", help="derive an approximate mouth track from a LotusEpisode render.json")
    ap.add_argument("--speech", help="JSON [[start,end],...] seconds, or a viseme track [{start,end,...}]")
    ap.add_argument("--speech-audio", help="audio file for energy-based speech detection (default: the file's own audio)")
    ap.add_argument("--targets", help="JSON overrides")
    ap.add_argument("--pairs", action="store_true", help="include per-pair motion stats")
    a = ap.parse_args(argv)
    track = json.loads(Path(a.mouth_track).read_text()) if a.mouth_track else None
    if a.lotus_render_json:
        from .lotus_track import mouth_track
        track = mouth_track(json.loads(Path(a.lotus_render_json).read_text()))
    speech = None
    if a.speech:
        sp = json.loads(Path(a.speech).read_text())
        speech = [[x["start"], x["end"]] if isinstance(x, dict) else x for x in sp]
    rep = qc(a.file, mouth_track=track, speech=speech, speech_audio=a.speech_audio,
             targets_override=json.loads(Path(a.targets).read_text()) if a.targets else None)
    if a.pairs:
        rep["pairs"] = motion_scan(a.file, targets(json.loads(Path(a.targets).read_text()) if a.targets else None))["pairs"]
    print(json.dumps(rep, indent=1, default=str))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
