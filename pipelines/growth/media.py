"""Small ffmpeg/ffprobe helpers and pure-Python image measurements (stdlib only; ffmpeg does all pixel work).

Frames come back as 8-bit grey rasters (bytes, width, height). Every measurement here is light: frames are scaled down to
about 180 px wide before Python touches them.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"
NICE = ["nice", "-n", "15"] if shutil.which("nice") else []   # a generation queue shares this machine


def run(cmd: list, *, timeout: int = 120, input: bytes | None = None) -> subprocess.CompletedProcess:
    p = subprocess.run(NICE + [str(c) for c in cmd], capture_output=True, timeout=timeout, input=input)
    if p.returncode != 0:
        raise RuntimeError(f"{Path(str(cmd[0])).name} failed ({p.returncode}): {p.stderr.decode(errors='replace')[-600:]}")
    return p


def probe(path) -> dict:
    """{duration_s, width, height, fps, has_audio} measured with ffprobe."""
    out = run([FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)], timeout=60).stdout
    d = json.loads(out)
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), None)
    if v is None:
        raise ValueError(f"no video stream in {path}")
    num, _, den = (v.get("r_frame_rate") or "0/1").partition("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 0.0
    return {"duration_s": float(d.get("format", {}).get("duration") or v.get("duration") or 0), "width": int(v["width"]),
            "height": int(v["height"]), "fps": round(fps, 3), "has_audio": any(s.get("codec_type") == "audio" for s in d["streams"]),
            "bytes": os.path.getsize(path)}


def gray_frame(video, t: float, width: int = 180) -> tuple[bytes, int, int]:
    """One frame at time t, scaled to `width` px wide, as 8-bit grey."""
    p = run([FFMPEG, "-v", "error", "-ss", f"{max(0.0, t):.3f}", "-i", str(video), "-frames:v", "1",
             "-vf", f"scale={width}:-2:flags=area,format=gray", "-f", "rawvideo", "-"], timeout=60)
    data = p.stdout
    if not data:
        raise RuntimeError(f"no frame at {t:.2f}s")
    return data, width, len(data) // width


def gray_image(path, width: int) -> tuple[bytes, int, int]:
    """A still image file scaled to `width` px wide, as 8-bit grey (used for the mobile-size readability check)."""
    p = run([FFMPEG, "-v", "error", "-i", str(path), "-vf", f"scale={width}:-2:flags=area,format=gray", "-f", "rawvideo", "-"], timeout=60)
    return p.stdout, width, len(p.stdout) // width


def mean(px: bytes) -> float:
    return sum(px) / max(1, len(px))


def laplacian_var(px: bytes, w: int, h: int) -> float:
    """Variance of the 4-neighbour Laplacian: a standard focus (sharpness) measure."""
    vals = []
    for y in range(1, h - 1):
        row = y * w
        for x in range(1, w - 1):
            i = row + x
            vals.append(4 * px[i] - px[i - 1] - px[i + 1] - px[i - w] - px[i + w])
    if not vals:
        return 0.0
    m = sum(vals) / len(vals)
    return sum((v - m) ** 2 for v in vals) / len(vals)


def mean_abs_diff(a: bytes, b: bytes) -> float:
    n = min(len(a), len(b))
    return sum(abs(a[i] - b[i]) for i in range(n)) / max(1, n)


def edge_fraction(px: bytes, w: int, h: int, box: tuple[int, int, int, int], exclude: bytes | None = None, thr: int = 40) -> float:
    """Share of pixels in box (x0, y0, x1, y1) whose gradient magnitude exceeds thr, skipping pixels where exclude > 0."""
    x0, y0, x1, y1 = max(1, box[0]), max(1, box[1]), min(w - 1, box[2]), min(h - 1, box[3])
    n = e = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            i = y * w + x
            if exclude is not None and exclude[i]:
                continue
            n += 1
            if abs(px[i + 1] - px[i - 1]) + abs(px[i + w] - px[i - w]) > thr:
                e += 1
    return e / n if n else 0.0


def rel_luminance(v8: float) -> float:
    """WCAG relative luminance of a grey level (0-255)."""
    c = v8 / 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def contrast_ratio(a8: float, b8: float) -> float:
    la, lb = sorted((rel_luminance(a8), rel_luminance(b8)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def median(xs: list) -> float | None:
    xs = sorted(xs)
    if not xs:
        return None
    m = len(xs) // 2
    return float(xs[m]) if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2


def bbox(mask: bytes, w: int, h: int, thr: int = 128) -> tuple[int, int, int, int] | None:
    xs, ys = [], []
    for y in range(h):
        row = mask[y * w:(y + 1) * w]
        if max(row) >= thr:
            ys.append(y)
            for x, v in enumerate(row):
                if v >= thr:
                    xs.append(x)
    if not xs:
        return None
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def dilate(mask: bytes, w: int, h: int, r: int = 1, thr: int = 64) -> bytes:
    out = bytearray(len(mask))
    for y in range(h):
        for x in range(w):
            if mask[y * w + x] >= thr:
                for yy in range(max(0, y - r), min(h, y + r + 1)):
                    for xx in range(max(0, x - r), min(w, x + r + 1)):
                        out[yy * w + xx] = 1
    return bytes(out)


def place_file(src: Path, dst: Path) -> Path:
    """Hard-link src to dst (same filesystem) or copy it; idempotent."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and dst.stat().st_size == src.stat().st_size:
        return dst
    tmp = dst.with_suffix(dst.suffix + ".tmp")
    tmp.unlink(missing_ok=True)
    try:
        os.link(src, tmp)
    except OSError:
        shutil.copyfile(src, tmp)
    tmp.replace(dst)
    return dst
