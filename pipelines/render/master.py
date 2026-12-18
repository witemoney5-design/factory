"""Audio mastering for a finished mp4: two-pass ffmpeg loudnorm to the delivery loudness, video stream copied untouched.

    python3 -m pipelines.render.master in.mp4 out.mp4 [--lufs -14] [--tp -1] [--bitrate 320k]

Pass 1 measures (loudnorm print_format=json); pass 2 applies the measured values (linear gain when the true-peak
limit allows it, else loudnorm's dynamic mode). The result is re-measured with ebur128 (the same meter as
inspect.py); if it is still outside the tolerance a final static gain correction is applied once.
The target true peak sent to loudnorm sits `tp_margin` below the limit because AAC encoding raises peaks slightly.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

from pipelines import common

from .util import FFMPEG, ffprobe, run, stream

_I = re.compile(r"Integrated loudness:\s*\n\s*I:\s*(-?[\d.]+|-inf) LUFS")
_TP = re.compile(r"True peak:\s*\n\s*Peak:\s*(-?[\d.]+|-inf) dBFS")
_LRA = re.compile(r"LRA:\s*(-?[\d.]+) LU")


def measure(file) -> dict:
    """Integrated loudness (LUFS), true peak (dBTP) and LRA (LU) with ffmpeg ebur128."""
    r = run([FFMPEG, "-hide_banner", "-nostats", "-i", str(file), "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-"], check=True)
    s = r.stderr[r.stderr.rfind("Summary:"):]
    f = lambda m: None if not m else (float("-inf") if m.group(1) == "-inf" else float(m.group(1)))
    return {"integrated_lufs": f(_I.search(s)), "true_peak_dbtp": f(_TP.search(s)), "lra_lu": f(_LRA.search(s))}


def video_md5(file) -> str:
    """md5 of the video stream's packets (identical when the stream was copied untouched)."""
    return run([FFMPEG, "-hide_banner", "-v", "error", "-i", str(file), "-map", "0:v:0", "-c", "copy", "-f", "md5", "-"]).stdout.strip()


def _loudnorm_json(stderr: str) -> dict:
    j = stderr[stderr.rfind("{"):stderr.rfind("}") + 1]
    return json.loads(j)


def master(src, dst, *, lufs: float = -14.0, tp: float = -1.0, tolerance: float = 0.5, tp_margin: float = 0.5,
           bitrate: str = "320k", sample_rate: int = 48000) -> dict:
    """Normalise the audio of `src` into `dst` (video copied bit for bit). Returns before/after measurements."""
    src, dst = Path(src), Path(dst)
    if src.resolve() == dst.resolve():
        raise ValueError("write the mastered file to a new path")
    pr = ffprobe(src)
    if not stream(pr, "audio"):
        raise ValueError(f"{src} has no audio stream")
    before = measure(src)
    tgt_tp = tp - tp_margin
    lra = max(7.0, min(50.0, (before["lra_lu"] or 7.0) + 1.0))
    base = f"loudnorm=I={lufs}:TP={tgt_tp}:LRA={lra}"
    p1 = run([FFMPEG, "-hide_banner", "-nostats", "-i", str(src), "-map", "0:a:0", "-af", f"{base}:print_format=json", "-f", "null", "-"])
    m = _loudnorm_json(p1.stderr)
    af = (f"{base}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true:print_format=json")
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.stem + ".mastering" + dst.suffix)

    def encode(filt, out):
        return run([FFMPEG, "-hide_banner", "-nostats", "-y", "-i", str(src), "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy",
                    "-af", filt, "-ar", str(sample_rate), "-c:a", "aac", "-b:a", bitrate, "-shortest", "-movflags", "+faststart", str(out)])

    p2 = encode(af, tmp)
    m2 = _loudnorm_json(p2.stderr)
    after = measure(tmp)
    correction = None
    if after["integrated_lufs"] is not None and (abs(after["integrated_lufs"] - lufs) > tolerance or (after["true_peak_dbtp"] or -99) > tp):
        # one static correction: move integrated loudness onto the target, never above the peak limit
        gain = lufs - after["integrated_lufs"]
        if after["true_peak_dbtp"] is not None:
            gain = min(gain, tgt_tp - after["true_peak_dbtp"])
        correction = round(gain, 2)
        encode(f"{af},volume={gain}dB,alimiter=limit={10 ** (tgt_tp / 20):.4f}:level=false", tmp)
        after = measure(tmp)
    tmp.replace(dst)
    rep = {"src": str(src), "dst": str(dst), "target": {"integrated_lufs": lufs, "true_peak_dbtp": tp, "tolerance_lu": tolerance},
           "before": before, "after": after, "loudnorm_mode": m2.get("normalization_type"), "correction_db": correction,
           "video_copied": video_md5(src) == video_md5(dst),
           "ok": after["integrated_lufs"] is not None and abs(after["integrated_lufs"] - lufs) <= max(tolerance, 1.0) and (after["true_peak_dbtp"] or -99) <= tp}
    common.log("render", "mastered", **{k: v for k, v in rep.items() if k != "target"})
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Master the audio of a finished mp4 (two-pass loudnorm, video copied)")
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--lufs", type=float, default=-14.0)
    ap.add_argument("--tp", type=float, default=-1.0, help="true-peak ceiling in dBTP")
    ap.add_argument("--bitrate", default="320k")
    a = ap.parse_args(argv)
    rep = master(a.src, a.dst, lufs=a.lufs, tp=a.tp, bitrate=a.bitrate)
    print(json.dumps(rep, indent=1))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
