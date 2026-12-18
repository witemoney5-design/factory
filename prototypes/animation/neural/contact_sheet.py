"""Contact sheet for review: picked moments (extremes of head rotation, widest mouth, blinks, look-away,
rounded/puckered/F-V mouths) plus every Nth frame. Each tile: the full 1080x1920 frame scaled down and a
face close-up.

Usage: python contact_sheet.py track.json frames_dir out.png [every]"""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw

tr = json.load(open(sys.argv[1])); fr = Path(sys.argv[2]); out = sys.argv[3]
every = int(sys.argv[4]) if len(sys.argv) > 4 else 30
fps = tr.get("fps", 30)
have = sorted(int(p.stem[2:]) for p in fr.glob("f_*.jpg"))
def f(t): return min(have, key=lambda i: abs(i - round(t * fps)))
picks = []
for key in ("yaw", "pitch", "roll"):
    h = max(tr["head"], key=lambda k: abs(k[key])); picks.append((f(h["t"]), f"max {key} {h[key]:+.1f} deg"))
d = max((v for v in tr["visemes"] if v["v"] == "D"), key=lambda v: v.get("amt", 0), default=None)
if d: picks.append((f(d["t"] + 0.02), f"widest D amt {d.get('amt')}"))
for b in tr["blinks"][:2]: picks.append((f(b["t"] + b.get("dur", 0.12) * 0.4), "blink"))
g = max(tr["gaze"], key=lambda k: abs(k["x"])); picks.append((f(g["t"] + 0.1), f"gaze x {g['x']:+.2f}"))
for v in "EFG":
    k = next((x for x in tr["visemes"] if x["v"] == v), None)
    if k: picks.append((f(k["t"] + 0.02), f"viseme {v}"))
picks += [(i, "") for i in have[::every]]
TW, TH, FW = 270, 480, 300
S = Image.new("RGB", (4 * (TW + FW), ((len(picks) + 3) // 4) * (TH + 24)), (20, 20, 20)); dr = ImageDraw.Draw(S)
for j, (i, lab) in enumerate(picks):
    im = Image.open(fr / f"f_{i:05d}.jpg")
    x, y = (j % 4) * (TW + FW), (j // 4) * (TH + 24)
    S.paste(im.resize((TW, TH), Image.LANCZOS), (x, y + 24))
    S.paste(im.crop((330, 560, 870, 1100)).resize((FW, FW), Image.LANCZOS), (x + TW, y + 24))
    v = [k for k in tr["visemes"] if k["t"] <= i / fps][-1]["v"]
    dr.text((x + 4, y + 6), f"f{i} t={i / fps:.2f}s vis {v} {lab}", fill=(255, 230, 0))
S.save(out); print(out, len(picks))
