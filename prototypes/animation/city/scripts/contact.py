"""Review contact sheet for the cut: for every shot, frames at 15 %, 50 % and 85 % of its slot, labelled with
shot id, clip and time. Also a mouth strip: face crops of the talking shots every 2 frames.

  python contact.py [video] [out.jpg] [edl.json]   (edl defaults to the City cut; T-069 passes its own)
"""
import json, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path("/home/user/anim/city")
vid = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "city-proto.mp4"
out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "contact-sheet.jpg"
edl = json.loads((Path(sys.argv[3]) if len(sys.argv) > 3 else Path(__file__).resolve().parent.parent / "edl.json").read_text())


def grab(t, w=216):
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", str(vid), "-frames:v", "1", "-vf", f"scale={w}:-1", "-f", "image2pipe", "-vcodec", "png", "-"],
                       capture_output=True, check=True).stdout
    from io import BytesIO
    return Image.open(BytesIO(p)).convert("RGB")


tiles = []
for s in edl["shots"]:
    for f in (0.15, 0.5, 0.85):
        t = s.get("start", s.get("at")) + f * s["dur"]
        im = grab(t); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, im.width, 14], fill=(0, 0, 0))
        d.text((3, 2), f"{s['id']} {s['clip']} {t:.1f}s" + (" L" if s["lotus"] else ""), fill=(255, 255, 0))
        tiles.append(im)
cols = 9; w, h = tiles[0].size; rows = (len(tiles) + cols - 1) // cols
sheet = Image.new("RGB", (cols * w, rows * h), (20, 20, 20))
for i, im in enumerate(tiles): sheet.paste(im, ((i % cols) * w, (i // cols) * h))
sheet.save(out, quality=86)
print("sheet", out, len(tiles))
