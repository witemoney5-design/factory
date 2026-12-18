"""Oriel model sheet: the three locked renders (3/4 grin, front, looking up) and the rig's mouth/eye variants
as an expression row. Output /home/user/anim/city/oriel-model-sheet.jpg"""
import json
from pathlib import Path
from PIL import Image, ImageDraw
CH = Path("/home/user/anim/city/chars")
views = [("oriel-ladder", "3/4, grin"), ("oriel-street", "front, confused"), ("oriel-gallery", "looking up, wonder")]
W = 360; H = 630
sheet = Image.new("RGB", (W * 3, H + 260), (235, 232, 226)); d = ImageDraw.Draw(sheet)
row = []
for i, (n, lab) in enumerate(views):
    P = json.loads((CH / n / "points.json").read_text())
    sheet.paste(Image.open(P["image"]).convert("RGB").resize((W, H)), (i * W, 0)); d.text((i * W + 6, 6), lab, fill=(255, 255, 0))
    hx, hy, rx, ry = P["head"]
    for k in ("base", "mouth_open", "mouth_round", "eyes_closed"):
        p = P["image"] if k == "base" else P["variants"].get(k)
        if p and Path(p).exists():
            row.append((Image.open(p).convert("RGB").crop((hx - rx, hy - ry, hx + rx, hy + ry)).resize((120, 120)), f"{n.split('-')[1]} {k}"))
for j, (im, lab) in enumerate(row[:18]):
    x, y = (j % 9) * 120, H + 10 + (j // 9) * 125
    sheet.paste(im, (x, y)); d.text((x + 3, y + 3), lab, fill=(255, 255, 0))
sheet.save("/home/user/anim/city/oriel-model-sheet.jpg", quality=88); print(len(row), "expression tiles")
