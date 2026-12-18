"""Calibrate the strict visual QC (pipelines/render/visual_qc.py) on real files and synthetic clips.

    python3 experiments/benchmarks/render/calibrate_qc.py [--only name,...]

Writes raw/qc-strict/<case>.json (full reports with per-pair stats) and raw/qc-strict/summary.json.
Expected verdicts: protoA-rig PASS; protoA-rig-v1 weaker; old floating-cutout renders (Lotus demos, kenburns) FAIL.
Does not take the heavy lock (decode-only work, ~1 CPU).
"""
from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from pipelines.render import lotus_track, synth, visual_qc  # noqa: E402

OUT = Path(__file__).with_name("raw") / "qc-strict"
SCR = Path(tempfile.gettempdir()) / "factory-qc-cal"
PA = Path("/home/user/anim/protoA")
MV = Path("/home/user/my-video")
LP = Path("/home/user/anim/neural/src/liveportrait/assets/examples/driving")
PROTO_MOUTH = [478, 523, 226, 180]        # rig.json sprites.mouth_*.rect (1080x1920 frame)
PROTO_CHAR = [72, 0, 890, 1920]           # union of rig head.png and body.png alpha bounding boxes
PROTO_FACE = [354, 108, 475, 502]         # inner 70 % of rig.json pivots head_center (591, 359) / head_size (679, 717)


def _shift(src: Path, dst: Path, ms: int) -> Path:
    """Re-encode audio shifted by ms (positive: audio late), keeping both streams starting at 0."""
    if dst.exists():
        return dst
    dur = float(json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_format", "-of", "json", str(src)], capture_output=True,
                                          text=True).stdout)["format"]["duration"])
    af = f"adelay={ms}:all=1,atrim=end={dur}" if ms > 0 else f"atrim=start={-ms / 1000},asetpts=PTS-STARTPTS,apad,atrim=end={dur}"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-map", "0:v", "-map", "0:a", "-c:v", "copy", "-af", af,
                    "-c:a", "aac", "-b:a", "192k", str(dst)], check=True)
    return dst


def cases() -> dict:
    SCR.mkdir(exist_ok=True)
    vis = json.loads((PA / "track.json").read_text())["visemes"]
    proto = dict(mouth_track=PROTO_MOUTH, char_track=PROTO_CHAR, face_track=PROTO_FACE, visemes=vis,
                 speech_audio=PA / "audio" / "narration.wav")
    c = {
        "protoA-rig": (PA / "protoA-rig.mp4", proto, "pass"),
        "protoA-rig-v2": (PA / "protoA-rig-v2.mp4", proto, "pass"),
        "protoA-rig-v1": (PA / "protoA-rig-v1.mp4", proto, "weaker"),
        "protoA-rig-mastered": (PA / "protoA-rig-mastered.mp4", proto, "pass+loudness"),
        "protoA-rig-audio-late200": (lambda: _shift(PA / "protoA-rig.mp4", SCR / "late200.mp4", 200), proto, "fail:av_sync"),
        "protoA-rig-audio-early200": (lambda: _shift(PA / "protoA-rig.mp4", SCR / "early200.mp4", -200), proto, "fail:av_sync"),
    }
    for ep in ("comedy-01-ghost-cafe", "horror-01-knocks", "scifi-01-tern"):
        d = json.loads((MV / "public" / "lotus" / ep / "render.json").read_text())
        c[f"demo-{ep}"] = (MV / "out" / "lotus" / f"{ep}.mp4",
                           dict(mouth_track=lotus_track.mouth_track(d), char_track=lotus_track.char_track(d), face_track=lotus_track.face_track(d),
                                speech_audio=MV / "public" / "lotus" / ep / "narration.wav"), "fail")
    c["kenburns"] = (MV / "out" / "kenburns.mp4", {}, "fail")
    for d in ("d3", "d10"):
        c[f"liveportrait-{d}"] = (LP / f"{d}.mp4", {}, "pass:motion")
    c["synth-local-motion"] = (lambda: synth.local_motion_clip(SCR / "local.mp4") if not (SCR / "local.mp4").exists() else SCR / "local.mp4", {}, "pass:motion")
    c["synth-slideshow"] = (lambda: synth.slideshow_clip(SCR / "slides.mp4") if not (SCR / "slides.mp4").exists() else SCR / "slides.mp4", {}, "fail")

    def mouth(talking):
        def make():
            f, tr, sp = synth.mouth_clip(SCR / f"mouth-{talking}.mp4", talking=talking)
            return f, {"mouth_track": tr, "speech": sp}
        return make
    def ground(shadow):
        def make():
            f, box = synth.grounded_clip(SCR / f"ground-{shadow}.mp4", shadow=shadow)
            return f, {"char_track": box}
        return make
    c["synth-grounded-shadow"] = (ground(True), None, "pass:floating")
    c["synth-floating-no-shadow"] = (ground(False), None, "fail:floating")
    c["synth-mouth-talking"] = (mouth(True), None, "pass:mouth")
    c["synth-mouth-static"] = (mouth(False), None, "fail:static_mouth")
    return c


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    summ = {}
    for name, (src, kw, expect) in cases().items():
        if a.only and name not in a.only.split(","):
            continue
        if callable(src):
            got = src()
            src, kw = (got, kw) if kw is not None else got
        t0 = time.monotonic()
        rep = visual_qc.qc(src, keep_pairs=True, **kw)
        ps = [p for p in rep["pairs"] if "deform_share" in p and not p.get("cut")]
        dist = {"subject": rep["summary"]["slideshow_static"].get("subject"),
                "median_window_peak_residual": rep["summary"]["slideshow_static"].get("median_window_peak_residual"),
                "subject_residual_p50": pct([p.get("subject_max_residual", 0) for p in ps], 0.5),
                "subject_residual_p90": pct([p.get("subject_max_residual", 0) for p in ps], 0.9),
                "global_px_p50": pct([p["global_px"] for p in ps], 0.5)}
        rep["calibration"] = {"expect": expect, "seconds": round(time.monotonic() - t0, 1), "distribution": dist}
        (OUT / f"{name}.json").write_text(json.dumps(rep, indent=1, default=str))
        s = rep["summary"]
        summ[name] = {"expect": expect, "ok": rep["ok"], "failed": rep["failed_checks"], **dist,
                      "bounce_time_share": s["whole_frame_bounce"].get("bounce_time_share"),
                      "moving_time_share": s["whole_frame_bounce"].get("moving_time_share"),
                      "static_time_share": s["slideshow_static"].get("static_time_share"),
                      "longest_static_s": s["slideshow_static"].get("longest_static_s"),
                      "cuts_per_min": s["still_image_cuts"].get("cuts_per_min"),
                      "still_image_time_share": s["still_image_cuts"].get("still_image_time_share"),
                      "mouth": {k: s["static_mouth"].get(k) for k in ("excess_change_speech", "excess_change_silence", "energy_corr",
                                                                      "energy_corr_lag_ms", "viseme_change_excess", "no_change_excess", "skipped")},
                      "sync": {k: s["av_sync"].get(k) for k in ("lipsync_lag_ms", "lipsync_corr", "lipsync_measured", "start_offset_s", "duration_diff_s")},
                      "floating": s["floating"], "loudness": {k: s.get("loudness", {}).get(k) for k in ("integrated_lufs", "true_peak_dbtp")}}
        print(name, json.dumps(summ[name], default=str), flush=True)
    old = json.loads((OUT / "summary.json").read_text()) if (OUT / "summary.json").exists() and a.only else {}
    old.update(summ)
    (OUT / "summary.json").write_text(json.dumps(old, indent=1, default=str))


if __name__ == "__main__":
    main()
