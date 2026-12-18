"""Review contact sheet for Prototype B: frames at the action beats, each as the full frame plus a face crop and a
hand/book crop, labelled with time and beat.

  python3 -m prototypes.animation.protoB.review <video.mp4> <rigdir> <out.jpg> [--times 0.2,1.6,...]
"""
import argparse, json, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw

DEFAULT = [(0.2, "rest, at camera"), (1.2, "reach to the book, gaze down"), (2.7, "speech, hand on cover"), (4.7, "'cover': hand slides"),
           (5.9, "lifting the cover"), (6.25, "cover past vertical"), (6.9, "cover lands, hand to page"), (7.7, "'handwriting': trace"),
           (9.4, "'writing it', looking down"), (11.3, "looks up to camera"), (12.9, "'mind'"), (15.2, "tap on 'think'"),
           (17.3, "'which': lantern flare"), (19.5, "end")]


def frame_at(video, t, tmp):
    p = Path(tmp) / f"f{t:.2f}.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", str(p)], check=True)
    return Image.open(p).convert("RGB")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("video"); ap.add_argument("rigdir"); ap.add_argument("out"); ap.add_argument("--times", default="")
    a = ap.parse_args()
    an = json.loads((Path(a.rigdir) / "annot.json").read_text())
    rig = json.loads((Path(a.rigdir) / "rig.json").read_text())
    times = [(float(x), "") for x in a.times.split(",")] if a.times else DEFAULT
    TW, TH = 270, 480; CW = 330; asp = CW / TH
    hx, hy = rig["pivots"]["head_center"]; hw, hh = rig["pivots"]["head_size"]
    fh = hh * 1.15; fw = fh * asp; face = (int(hx - fw / 2), int(hy - fh * 0.42), int(hx + fw / 2), int(hy + fh * 0.58))
    bx = [p[0] for p in an["book"]]; by = [p[1] for p in an["book"]]; bwid = max(bx) - min(bx)
    ax0 = an["elbow"][0] - 90; ax1 = max(bx) + bwid * 1.15; aw = ax1 - ax0; ah = aw / asp; acy = (min(by) + max(by)) / 2
    act = (int(ax0), int(acy - ah * 0.45), int(ax1), int(acy + ah * 0.55))
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for t, lab in times:
            im = frame_at(a.video, t, tmp)
            row = Image.new("RGB", (TW + 2 * CW + 8, TH + 22), (16, 16, 16)); d = ImageDraw.Draw(row)
            row.paste(im.resize((TW, TH), Image.LANCZOS), (0, 22))
            row.paste(im.crop(face).resize((CW, TH), Image.LANCZOS), (TW + 4, 22))
            row.paste(im.crop(act).resize((CW, TH), Image.LANCZOS), (TW + CW + 8, 22))
            d.text((6, 5), f"t={t:.2f}s  {lab}", fill=(255, 255, 255)); rows.append(row)
    cols = 2; rw, rh = rows[0].size; n = len(rows)
    sheet = Image.new("RGB", (cols * rw + 6, ((n + cols - 1) // cols) * rh), (0, 0, 0))
    for i, r in enumerate(rows): sheet.paste(r, ((i % cols) * (rw + 6), (i // cols) * rh))
    sheet.save(a.out, quality=88); print(a.out, sheet.size)


if __name__ == "__main__":
    main()
