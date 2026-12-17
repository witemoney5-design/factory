"""Technical media inspection: one ffmpeg decode pass plus ffprobe -> JSON pass/fail with reasons.

Checks: black frames (blackdetect), frozen frames (freezedetect; holds are reported with durations, only holds longer
than freeze_max_s fail), integrated loudness and true peak (ebur128), audio/video duration mismatch,
resolution / fps / codec / pixel format, corrupt streams (any decoder error), file size.

    python3 -m pipelines.render.inspect out.mp4 [--profile draft] [--targets file.json]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from .util import FFMPEG, ffprobe, frame_rate, run, stream

TARGETS_FILE = Path(__file__).with_name("inspect_targets.json")


def targets(overrides: dict | None = None, profile: dict | None = None) -> dict:
    t = {k: v for k, v in json.loads(TARGETS_FILE.read_text()).items() if not k.startswith("_")}
    if profile:
        s = float(profile.get("scale", 1))
        t["width"], t["height"] = int(round(t["width"] * s)), int(round(t["height"] * s))
    t.update(overrides or {})
    return t


_BLACK = re.compile(r"black_start:([\d.]+) black_end:([\d.]+) black_duration:([\d.]+)")
_FREEZE_S = re.compile(r"lavfi\.freezedetect\.freeze_start: ([\d.]+)")
_FREEZE_D = re.compile(r"lavfi\.freezedetect\.freeze_duration: ([\d.]+)")
_FREEZE_E = re.compile(r"lavfi\.freezedetect\.freeze_end: ([\d.]+)")
_I = re.compile(r"Integrated loudness:\s*\n\s*I:\s*(-?[\d.]+|-inf) LUFS")
_LRA = re.compile(r"LRA:\s*(-?[\d.]+) LU")
_TP = re.compile(r"True peak:\s*\n\s*Peak:\s*(-?[\d.]+|-inf) dBFS")


def analyse(file, t: dict, has_audio: bool) -> dict:
    """One decode pass: blackdetect + freezedetect on video, ebur128 on audio; collects decoder errors."""
    v = f"[0:v]blackdetect=d={t['black_min_s']}:pix_th={t['black_pix_th']},freezedetect=n={t['freeze_noise']}:d={t['freeze_min_s']}[v]"
    fc, maps = v, ["-map", "[v]"]
    if has_audio:
        fc += ";[0:a:0]ebur128=peak=true[a]"
        maps += ["-map", "[a]"]
    r = run([FFMPEG, "-hide_banner", "-nostats", "-loglevel", "level+info", "-i", str(file), "-filter_complex", fc, *maps,
             "-f", "null", "-"], check=False, timeout=1800)
    log = r.stderr
    errors = [ln.strip() for ln in log.splitlines() if "[error]" in ln or "[fatal]" in ln]
    if r.returncode != 0 and not errors:
        errors.append(f"ffmpeg exited {r.returncode}")
    black = [{"start": float(a), "end": float(b), "duration": float(c)} for a, b, c in _BLACK.findall(log)]
    starts, durs, ends = _FREEZE_S.findall(log), _FREEZE_D.findall(log), _FREEZE_E.findall(log)
    freezes = [{"start": float(s), "duration": float(durs[i]) if i < len(durs) else None, "end": float(ends[i]) if i < len(ends) else None}
               for i, s in enumerate(starts)]
    summ = log[log.rfind("Summary:"):] if "Summary:" in log else ""
    num = lambda m: (None if m is None else (float("-inf") if m.group(1) == "-inf" else float(m.group(1))))
    return {"black": black, "freezes": freezes, "errors": errors[:20],
            "integrated_lufs": num(_I.search(summ)), "lra_lu": num(_LRA.search(summ)), "true_peak_dbtp": num(_TP.search(summ))}


def inspect(file, *, targets_override: dict | None = None, profile: dict | None = None) -> dict:
    file = Path(file)
    t = targets(targets_override, profile)
    fails, warns = [], []
    if not file.exists() or file.stat().st_size == 0:
        return {"file": str(file), "ok": False, "failures": ["file missing or empty"], "warnings": [], "targets": t}
    try:
        pr = ffprobe(file)
    except RuntimeError as e:
        return {"file": str(file), "ok": False, "failures": [f"unreadable container: {str(e)[:300]}"], "warnings": [], "targets": t}
    vs, au = stream(pr, "video"), stream(pr, "audio")
    size_mb = file.stat().st_size / 1e6
    fmt_dur = float(pr["format"].get("duration") or 0)
    m = {"size_mb": round(size_mb, 2), "duration_s": round(fmt_dur, 3)}
    if not vs:
        fails.append("no video stream")
    else:
        vd = float(vs.get("duration") or fmt_dur)
        m.update(width=vs.get("width"), height=vs.get("height"), fps=round(frame_rate(vs), 3), video_codec=vs.get("codec_name"),
                 pix_fmt=vs.get("pix_fmt"), frames=int(vs.get("nb_read_packets") or 0), video_duration_s=round(vd, 3),
                 video_bitrate_kbps=round(int(vs.get("bit_rate") or 0) / 1000))
        if (vs.get("width"), vs.get("height")) != (t["width"], t["height"]):
            fails.append(f"resolution {vs.get('width')}x{vs.get('height')} != {t['width']}x{t['height']}")
        if abs(frame_rate(vs) - t["fps"]) > 0.01:
            fails.append(f"fps {frame_rate(vs):.3f} != {t['fps']}")
        if vs.get("codec_name") != t["video_codec"]:
            fails.append(f"video codec {vs.get('codec_name')} != {t['video_codec']}")
        if vs.get("pix_fmt") != t["pix_fmt"]:
            fails.append(f"pixel format {vs.get('pix_fmt')} != {t['pix_fmt']}")
    if au:
        ad = float(au.get("duration") or fmt_dur)
        m.update(audio_codec=au.get("codec_name"), sample_rate=int(au.get("sample_rate") or 0), channels=au.get("channels"),
                 audio_duration_s=round(ad, 3), audio_bitrate_kbps=round(int(au.get("bit_rate") or 0) / 1000))
        if au.get("codec_name") != t["audio_codec"]:
            fails.append(f"audio codec {au.get('codec_name')} != {t['audio_codec']}")
        if vs:
            diff = abs(ad - m["video_duration_s"])
            m["av_duration_diff_s"] = round(diff, 3)
            if diff > t["av_duration_tolerance_s"]:
                fails.append(f"audio/video duration mismatch {diff:.3f}s > {t['av_duration_tolerance_s']}s")
    elif t["require_audio"]:
        fails.append("no audio stream")
    if size_mb > t["max_size_mb"]:
        fails.append(f"file size {size_mb:.1f} MB > {t['max_size_mb']} MB")
    if not (t["min_duration_s"] <= fmt_dur <= t["max_duration_s"]):
        fails.append(f"duration {fmt_dur:.2f}s outside {t['min_duration_s']}-{t['max_duration_s']}s")

    a = analyse(file, t, bool(au)) if vs else {"black": [], "freezes": [], "errors": [], "integrated_lufs": None, "lra_lu": None, "true_peak_dbtp": None}
    if a["errors"]:
        fails.append(f"decode errors ({len(a['errors'])}): {a['errors'][0][:200]}")
    for b in a["black"]:
        if b["start"] < 0.05 and b["duration"] > t["black_start_max_s"]:
            fails.append(f"black opening {b['duration']:.2f}s > {t['black_start_max_s']}s")
        elif b["duration"] > t["black_max_s"]:
            fails.append(f"black segment {b['start']:.2f}-{b['end']:.2f}s ({b['duration']:.2f}s) > {t['black_max_s']}s")
        else:
            warns.append(f"short black {b['start']:.2f}-{b['end']:.2f}s ({b['duration']:.2f}s)")
    for fz in a["freezes"]:
        d = fz["duration"] if fz["duration"] is not None else max(0.0, fmt_dur - fz["start"])
        fz["duration"] = round(d, 3)
        if d > t["freeze_max_s"]:
            fails.append(f"frozen video {fz['start']:.2f}s for {d:.2f}s > {t['freeze_max_s']}s")
        else:
            warns.append(f"hold {fz['start']:.2f}s for {d:.2f}s (allowed <= {t['freeze_max_s']}s)")
    if au:
        i, tp = a["integrated_lufs"], a["true_peak_dbtp"]
        if i is None:
            fails.append("loudness not measured")
        elif abs(i - t["loudness_target_lufs"]) > t["loudness_tolerance_lu"]:
            fails.append(f"integrated loudness {i} LUFS outside {t['loudness_target_lufs']}±{t['loudness_tolerance_lu']}")
        if tp is not None and tp > t["true_peak_max_dbtp"]:
            fails.append(f"true peak {tp} dBTP > {t['true_peak_max_dbtp']}")
    m.update(integrated_lufs=a["integrated_lufs"], lra_lu=a["lra_lu"], true_peak_dbtp=a["true_peak_dbtp"],
             black_segments=a["black"], holds=a["freezes"], decode_errors=a["errors"])
    return {"file": str(file), "ok": not fails, "failures": fails, "warnings": warns, "measured": m, "targets": t}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Technical media inspection (JSON pass/fail)")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--profile", help="quality profile name: expected resolution follows its scale")
    ap.add_argument("--targets", help="JSON file with target overrides")
    ap.add_argument("--record", action="store_true", help="store the report in rnd_inspections")
    a = ap.parse_args(argv)
    from . import profiles as prof
    over = json.loads(Path(a.targets).read_text()) if a.targets else None
    reps = []
    for f in a.files:
        r = inspect(f, targets_override=over, profile=prof.get(a.profile) if a.profile else None)
        if a.record:
            from . import db as rdb
            rdb.record_inspection(f, "media", r)
        reps.append(r)
    print(json.dumps(reps if len(reps) > 1 else reps[0], indent=1, default=str))
    return 0 if all(r["ok"] for r in reps) else 1


if __name__ == "__main__":
    sys.exit(main())
