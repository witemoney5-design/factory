"""ffmpeg operations: lossless concat, audio mux, frame-accurate comparison (SSIM/PSNR)."""
from __future__ import annotations

import re
import tempfile
from pathlib import Path

from .util import FFMPEG, ffprobe, run, stream


def concat(segments: list, out, *, workdir=None) -> Path:
    """Concatenate segments with identical codec parameters through the concat demuxer (stream copy, no re-encode)."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    params = set()
    for s in segments:
        v = stream(ffprobe(s), "video")
        params.add((v["codec_name"], v["width"], v["height"], v["pix_fmt"], v.get("r_frame_rate"), v.get("profile")))
    if len(params) != 1:
        raise ValueError(f"segments differ in codec parameters, cannot stream-copy concat: {sorted(params)}")
    with tempfile.NamedTemporaryFile("w", suffix=".txt", dir=workdir, delete=False) as f:
        for s in segments:
            f.write("file '" + str(Path(s).resolve()).replace("'", r"'\''") + "'\n")
        lst = f.name
    try:
        run([FFMPEG, "-hide_banner", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-map", "0:v", "-c", "copy", str(out)])
    finally:
        Path(lst).unlink(missing_ok=True)
    return out


def mux_audio(video, audio, out, *, audio_bitrate="320k", audio_codec="aac", sample_rate=48000) -> Path:
    """Add the whole episode audio track once (no per-scene audio seams); padded or trimmed to the video duration."""
    v = stream(ffprobe(video), "video")
    dur = float(v.get("duration") or 0) or float(ffprobe(video)["format"]["duration"])
    run([FFMPEG, "-hide_banner", "-v", "error", "-y", "-i", str(video), "-i", str(audio), "-map", "0:v:0", "-map", "1:a:0",
         "-c:v", "copy", "-c:a", audio_codec, "-b:a", audio_bitrate, "-ar", str(sample_rate), "-af", "apad",
         "-t", f"{dur:.6f}", "-movflags", "+faststart", str(out)])
    return Path(out)


_SSIM = re.compile(r"n:(\d+).*?All:([\d.]+|inf)")
_PSNR = re.compile(r"n:(\d+).*?psnr_avg:([\d.]+|inf)")


def compare(ref, test, *, workdir=None) -> dict:
    """Frame-by-frame SSIM and PSNR of `test` against `ref` (test is scaled to ref's size if they differ)."""
    pr, pt = ffprobe(ref), ffprobe(test)
    vr, vt = stream(pr, "video"), stream(pt, "video")
    with tempfile.TemporaryDirectory(dir=workdir) as td:
        s_log, p_log = Path(td) / "ssim.log", Path(td) / "psnr.log"
        scale = f"scale={vr['width']}:{vr['height']}:flags=bicubic," if (vr["width"], vr["height"]) != (vt["width"], vt["height"]) else ""
        fc = (f"[1:v]{scale}format={vr['pix_fmt']},split[t0][t1];[0:v]split[r0][r1];"
              f"[t0][r0]ssim=stats_file={s_log}[s];[t1][r1]psnr=stats_file={p_log}[p]")
        run([FFMPEG, "-hide_banner", "-v", "error", "-i", str(ref), "-i", str(test), "-filter_complex", fc,
             "-map", "[s]", "-f", "null", "-", "-map", "[p]", "-f", "null", "-"])
        ssim = [(int(n), float(x)) for n, x in _SSIM.findall(s_log.read_text())]
        psnr = [(int(n), float("inf") if x == "inf" else float(x)) for n, x in _PSNR.findall(p_log.read_text())]
    fin = [p for _, p in psnr if p != float("inf")]
    worst = min(ssim, key=lambda x: x[1]) if ssim else (None, None)
    return {
        "frames_ref": int(vr.get("nb_read_packets") or 0), "frames_test": int(vt.get("nb_read_packets") or 0),
        "duration_ref": float(pr["format"]["duration"]), "duration_test": float(pt["format"]["duration"]),
        "frames_compared": len(ssim),
        "ssim_mean": round(sum(x for _, x in ssim) / len(ssim), 5) if ssim else None,
        "ssim_min": round(worst[1], 5) if ssim else None, "ssim_min_frame": worst[0],
        "psnr_mean_db": round(sum(fin) / len(fin), 2) if fin else (float("inf") if psnr else None),
        "psnr_min_db": round(min(fin), 2) if fin else (float("inf") if psnr else None),
        "identical_frames": sum(1 for _, p in psnr if p == float("inf")),
        "ssim_series": [round(x, 4) for _, x in ssim],
    }
