"""Probe why THA3 does not open Lotus's mouth: try input variants (face scale, bolder mouth line).
Lotus's mouth in portrait.png is a faint broken line (x 451-515, y 476-480): ~16x1 px at THA3's 512 scale.

Usage: python mouth_probe.py cutout_full.png out_dir"""
import sys, json, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np
from PIL import Image, ImageDraw
from tha3_hires import Tha3Hires, load_rgba, to_rgba8, pose_vector
import torch

cut = Image.open(sys.argv[1]).convert("RGBA"); out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
CHIN = (480.0, 570.0)


def bold_mouth(im, width=5, dark=(60, 40, 45)):
    im = im.copy(); d = ImageDraw.Draw(im)
    # a gentle closed smile through the measured mouth line
    pts = [(448, 474), (465, 478), (483, 479), (500, 478), (517, 474)]
    d.line(pts, fill=dark + (255,), width=width, joint="curve")
    return im


def place(src, scale):
    ox, oy = round(256 - CHIN[0] * scale), round(192 - CHIN[1] * scale)
    W, H = round(src.width * scale), round(src.height * scale)
    c = Image.new("RGBA", (512, 512), (0, 0, 0, 0)); c.alpha_composite(src.resize((W, H), Image.LANCZOS), (ox, oy))
    a = np.asarray(c).copy(); a[a[..., 3] == 0, :3] = 0
    return Image.fromarray(a), (ox, oy)


VARS = {"orig_s25": (cut, 0.25), "bold5_s25": (bold_mouth(cut, 5), 0.25), "bold8_s25": (bold_mouth(cut, 8), 0.25),
        "orig_s30": (cut, 0.30), "bold5_s30": (bold_mouth(cut, 5), 0.30)}
POSES = {"neutral": {}, "aaa": {"mouth_aaa": 1.0}, "aaa05": {"mouth_aaa": 0.5}, "iii": {"mouth_iii": 1.0}, "ooo": {"mouth_ooo": 1.0}, "uuu": {"mouth_uuu": 1.0}}
th = Tha3Hires("standard_float")
rows, stats = [], {}
for vn, (src, s) in VARS.items():
    img, (ox, oy) = place(src, s); img.save(out / f"in_{vn}.png")
    th.set_image(load_rgba(out / f"in_{vn}.png"))
    mx, my = 485 * s + ox, 477 * s + oy
    box = (int(mx - 40), int(my - 30), int(mx + 40), int(my + 30))
    row = []
    base = None
    for pn, d in POSES.items():
        o, _ = th.pose(pose_vector(d)); a = to_rgba8(o)
        if base is None: base = a.astype(float)
        stats[f"{vn}/{pn}"] = round(float(np.abs(a.astype(float) - base)[box[1]:box[3], box[0]:box[2], :3].mean()), 2)
        bg = Image.new("RGBA", (512, 512), (90, 90, 100, 255)); bg.alpha_composite(Image.fromarray(a))
        row.append(bg.crop(box).resize((240, 180), Image.NEAREST))
    rows.append((vn, row))
S = Image.new("RGB", (240 * len(POSES), 200 * len(rows)), (30, 30, 30)); dr = ImageDraw.Draw(S)
for j, (vn, row) in enumerate(rows):
    for i, c in enumerate(row):
        S.paste(c, (i * 240, j * 200 + 20)); dr.text((i * 240 + 4, j * 200 + 4), f"{vn} {list(POSES)[i]}", fill=(255, 255, 0))
S.save(out / "mouth_probe.png"); print(json.dumps(stats, indent=0))
