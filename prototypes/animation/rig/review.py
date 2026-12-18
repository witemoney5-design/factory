"""Review sheet for a rig render: frames at speech peaks, a blink, the largest head turn, gesture peaks and
rest, each as a full frame plus a face close-up, labelled with time and the track state.

Usage: python -m prototypes.animation.rig.review <video.mp4> <track.json> <rig.json> <out.jpg>
"""
import json, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw


def pick_times(tr):
    picks = []
    vis = sorted([v for v in tr["visemes"] if v["v"] in "CDE"], key=lambda v: -v.get("amt", 0.5))
    for v in vis[:3]: picks.append((v["t"] + 0.04, f"speech {v['v']} amt {v.get('amt', '')}"))
    for v in [v for v in tr["visemes"] if v["v"] in "AFG"][:2]: picks.append((v["t"] + 0.04, f"viseme {v['v']}"))
    if tr["blinks"]: b = tr["blinks"][len(tr["blinks"]) // 2]; picks.append((b["t"] + b["dur"] * 0.45, "blink"))
    h = max(tr["head"], key=lambda k: abs(k["yaw"])); picks.append((h["t"], f"head yaw {h['yaw']}"))
    h = max(tr["head"], key=lambda k: abs(k["pitch"])); picks.append((h["t"], f"head pitch {h['pitch']}"))
    for g in tr["gesture"]:
        if not g.get("base"): picks.append((g.get("peak", g["t"] + g["dur"] / 2), f"gesture {g['v']}"))
    for e in tr["expression"][1:]: picks.append((e["t"] + 0.8, f"expression {e['v']}"))
    picks.append((0.05, "start (rest)"))
    return sorted(picks)


def main():
    vid, trp, rigp, outp = sys.argv[1:5]
    tr = json.loads(Path(trp).read_text()); rig = json.loads(Path(rigp).read_text())
    hcx, hcy = rig["pivots"]["head_center"]; hw, hh = rig["pivots"]["head_size"]
    box = (int(hcx - hw * 0.42), int(hcy - hh * 0.25), int(hcx + hw * 0.42), int(hcy + hh * 0.5))
    tiles = []
    with tempfile.TemporaryDirectory() as td:
        for i, (t, lab) in enumerate(pick_times(tr)):
            f = Path(td) / f"{i}.png"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", vid, "-frames:v", "1", str(f)], check=True)
            im = Image.open(f).convert("RGB"); tiles.append((t, lab, im))
        fw, fh_ = 270, 480; cw = 420; ch = int(cw * (box[3] - box[1]) / (box[2] - box[0]))
        rowh = max(fh_, ch) + 28; cols = 2
        sheet = Image.new("RGB", (cols * (fw + cw + 10), ((len(tiles) + cols - 1) // cols) * rowh), (16, 16, 16)); d = ImageDraw.Draw(sheet)
        for i, (t, lab, im) in enumerate(tiles):
            x, y = (i % cols) * (fw + cw + 10), (i // cols) * rowh
            sheet.paste(im.resize((fw, fh_), Image.LANCZOS), (x, y + 24)); sheet.paste(im.crop(box).resize((cw, ch), Image.LANCZOS), (x + fw, y + 24))
            d.text((x + 4, y + 5), f"t={t:.2f}s  {lab}", fill=(255, 255, 255))
        sheet.save(outp, quality=90)
    print(outp)


if __name__ == "__main__":
    main()
