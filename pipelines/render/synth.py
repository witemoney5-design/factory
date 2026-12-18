"""Synthetic test clips made with ffmpeg lavfi sources (tests and QC calibration). No external assets."""
from __future__ import annotations

import json
from pathlib import Path

from .util import FFMPEG, run

_ENC = ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "23", "-pix_fmt", "yuv420p"]


def _run(args):
    run([FFMPEG, "-hide_banner", "-v", "error", "-y", *args])


def segment(out, *, w=108, h=192, fps=30, dur=1.0, src="testsrc2", audio=True, crf=23, preset="ultrafast", gop=None) -> Path:
    """A plain test clip; all clips made with the same arguments share codec parameters (concat-compatible)."""
    v = f"{src}=s={w}x{h}:r={fps}:d={dur}" if src in ("testsrc", "testsrc2") else f"{src}:s={w}x{h}:r={fps}:d={dur}"
    args = ["-f", "lavfi", "-i", v]
    if audio:
        args += ["-f", "lavfi", "-i", f"sine=f=440:r=48000:d={dur}", "-c:a", "aac", "-b:a", "64k"]
    args += ["-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p", *(["-g", str(gop)] if gop else [])]
    _run([*args, "-shortest", str(out)])
    return Path(out)


def inspect_clip(out, *, w=108, h=192, fps=30, ok_s=2.0, black_s=1.5, frozen_s=2.5, tone_db=-14.0) -> Path:
    """testsrc2 (moving) + a black segment + a frozen segment, with a sine at a given level.
    Layout: [0, ok_s) moving, [ok_s, ok_s+black_s) black, then frozen_s of one still frame, then 1 s moving."""
    total = ok_s + black_s + frozen_s + 1.0
    fc = (f"testsrc2=s={w}x{h}:r={fps}:d={total}[src];[src]split=3[a][b][c];"
          f"[a]trim=0:{ok_s},setpts=PTS-STARTPTS[p1];"
          f"color=c=black:s={w}x{h}:r={fps}:d={black_s}[p2];"
          f"[b]trim=start_frame=10:end_frame=11,setpts=PTS-STARTPTS,loop=loop={int(frozen_s * fps) - 1}:size=1:start=0,setpts=N/{fps}/TB[p3];"
          f"[c]trim={ok_s}:{ok_s + 1},setpts=PTS-STARTPTS[p4];"
          f"[p1][p2][p3][p4]concat=n=4:v=1:a=0,format=yuv420p[v];"
          f"sine=f=1000:r=48000:d={total},volume={tone_db + 3.0}dB[a]")
    _run(["-filter_complex", fc, "-map", "[v]", "-map", "[a]", *_ENC, "-c:a", "aac", "-b:a", "96k", "-t", f"{total}", str(out)])
    return Path(out)


def local_motion_clip(out, *, w=1080, h=1920, fps=30, dur=8.0) -> Path:
    """Static background with several independently moving, internally animated objects (real local motion)."""
    s = w / 1080
    o = int(260 * s)
    fc = (f"smptehdbars=s={w}x{h}:r={fps}:d={dur}[bg];"
          f"testsrc2=s={o}x{o}:r={fps}:d={dur}[o1];testsrc=s={o}x{o}:r={fps}:d={dur}[o2];"
          f"life=s={o}x{o}:r={fps}:mold=10:ratio=0.3:death_color=#202020:life_color=#ffcc66,trim=0:{dur}[o3];"
          f"testsrc2=s={int(o * 0.7)}x{int(o * 1.3)}:r={fps}:d={dur},hue=h=t*60[o4];"
          f"[bg][o1]overlay=x='{int(120 * s)}+{int(300 * s)}*sin(t*1.3)':y='{int(300 * s)}+{int(500 * s)}*(1+cos(t*0.9))'[t1];"
          f"[t1][o2]overlay=x='{int(650 * s)}-{int(250 * s)}*sin(t*2.1)':y='{int(1300 * s)}-{int(400 * s)}*sin(t*0.7)'[t2];"
          f"[t2][o3]overlay=x='{int(400 * s)}+{int(200 * s)}*cos(t*1.7)':y='{int(800 * s)}+{int(150 * s)}*sin(t*2.3)'[t3];"
          f"[t3][o4]overlay=x='{int(800 * s)}-{int(500 * s)}*(t/{dur})':y='{int(200 * s)}+{int(1200 * s)}*(t/{dur})',format=yuv420p[v]")
    _run(["-filter_complex", fc, "-map", "[v]", *_ENC, "-t", f"{dur}", str(out)])
    return Path(out)


def slideshow_clip(out, *, w=1080, h=1920, fps=30, per=3.0, n=3) -> Path:
    """Still images with a slow Ken Burns zoom and hard cuts between them (the 'slideshow' defect)."""
    srcs = [f"mandelbrot=s={w}x{h}:r={fps}:end_pts=50:start_scale=0.6", f"cellauto=s={w}x{h}:r={fps}:rule=110:random_fill_ratio=0.5,trim=end_frame=400",
            f"life=s={w}x{h}:r={fps}:ratio=0.2:mold=5:life_color=#e0b060:death_color=#203040"]
    parts, labels = [], []
    frames = int(per * fps)
    for i in range(n):
        src = srcs[i % len(srcs)]
        parts.append(f"{src},trim=start_frame=200:end_frame=201,setpts=PTS-STARTPTS,"
                     f"scale={w * 2}:{h * 2},zoompan=z='1+0.0015*on':x='iw/2-(iw/zoom/2)+{(-1) ** i * 2}*on':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps}[s{i}]")
        labels.append(f"[s{i}]")
    fc = ";".join(parts) + f";{''.join(labels)}concat=n={n}:v=1:a=0,format=yuv420p[v]"
    _run(["-filter_complex", fc, "-map", "[v]", *_ENC, str(out)])
    return Path(out)


def mouth_clip(out, *, talking: bool, w=540, h=960, fps=30, dur=6.0, speech=((1.0, 2.5), (3.5, 5.0))) -> tuple[Path, dict, list]:
    """A face-like box with a mouth that opens and closes during speech (talking=True) or stays shut (talking=False).
    A dark mouth interior is covered by a skin-coloured lip box whose offset follows the speech.
    Returns (file, mouth track {frame: [x,y,w,h]}, speech intervals). Audio: voiced tone bursts during speech."""
    on = "+".join(f"between(t,{a},{b})" for a, b in speech)
    mx, my, mw, A = w // 2 - w // 10, int(h * 0.42), w // 5, max(6, h // 30)
    off = f"if({on},{A}*abs(sin(t*11)),0)" if talking else "0"
    fc = (f"color=c=0x3a4a5a:s={w}x{h}:r={fps}:d={dur},"
          f"drawbox=x={w // 4}:y={int(h * 0.25)}:w={w // 2}:h={int(h * 0.25)}:color=0xd8b090:t=fill,"
          f"drawbox=x={mx}:y={my}:w={mw}:h={A}:color=0x401010:t=fill[base];"
          f"color=c=0xd8b090:s={mw}x{A}:r={fps}:d={dur}[lip];"
          f"[base][lip]overlay=x={mx}:y='{my}+{off}':eval=frame,format=yuv420p[v];"
          f"sine=f=180:r=48000:d={dur},volume='if({on},0.5+0.5*abs(sin(t*11)),0)':eval=frame[a]")
    _run(["-filter_complex", fc, "-map", "[v]", "-map", "[a]", *_ENC, "-c:a", "aac", "-b:a", "96k", "-t", f"{dur}", str(out)])
    track = {str(f): [mx, my - A // 2, mw, 2 * A] for f in range(int(dur * fps))}
    return Path(out), track, [list(s) for s in speech]


def grounded_clip(out, *, shadow: bool, w=540, h=960, fps=30, dur=3.0) -> tuple[Path, list]:
    """A figure standing on a lit floor with its feet in frame, with or without a contact shadow under the feet.
    Returns (file, character box [x,y,w,h])."""
    cx, cw, ch, bottom = w // 2 - w // 10, w // 5, int(h * 0.45), int(h * 0.8)
    sh = f"drawbox=x={cx - cw // 8}:y={bottom - h // 100}:w={cw + 2 * (cw // 8)}:h={h // 30}:color=black@0.6:t=fill," if shadow else ""
    fc = (f"color=c=0x30384a:s={w}x{h}:r={fps}:d={dur},drawbox=x=0:y={int(h * 0.55)}:w={w}:h={h}:color=0x9a8a70:t=fill,{sh}"
          f"drawbox=x={cx}:y={bottom - ch}:w={cw}:h={ch}:color=0xe0e0f0:t=fill,noise=alls=4:allf=t,format=yuv420p[v];"
          f"sine=f=220:r=48000:d={dur}[a]")
    _run(["-filter_complex", fc, "-map", "[v]", "-map", "[a]", *_ENC, "-c:a", "aac", "-b:a", "64k", "-t", f"{dur}", str(out)])
    return Path(out), [cx, bottom - ch, cw, ch]


def write_json(obj, path) -> Path:
    Path(path).write_text(json.dumps(obj))
    return Path(path)
