"""Prepare Lotus's portrait as a Talking Head Anime 3 input.

THA3 wants a 512x512 RGBA image, background alpha 0, the head (hair top to chin) roughly in the 128x128
box in the middle of the top half (x 192-320, y 64-192), chin near y 192, face centred on x 256.

Lotus has very voluminous hair, so anchoring on the head-detector box makes the face too small. We anchor
on facial landmarks instead (measured by eye on a pixel grid of portrait.png, see README):
    visible (her left) eye centre (580, 380), mouth (485, 475), chin (480, 570)
and scale so eye line -> chin = ~48 px, as in THA3's input_spec.png.

Also writes a high-resolution canvas (HI x the 512 layout) for the "flow transfer" renderer: the
network runs at 512, its warps are applied to this canvas so line art stays sharp.

Usage: python prep_input.py portrait.png out_dir
Writes: cutout_full.png, tha_input.png (512), tha_input_hi.png (512*HI), prep.json"""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image
from imgutils.segment import segment_rgba_with_isnetis

CHIN = (480.0, 570.0)
SCALE = 0.25        # portrait px -> 512-layout px (eye-to-chin 190 px -> 47.5 px)
CHIN_AT = (256.0, 192.0)
HI = 4              # hi canvas = 2048 px; at HI=4 the portrait is at its native resolution (0.25*4 = 1)

src, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
im = Image.open(src).convert("RGB")
_, rgba = segment_rgba_with_isnetis(im)
rgba = rgba.convert("RGBA")
a = np.asarray(rgba).copy(); a[a[..., 3] == 0, :3] = 0
rgba = Image.fromarray(a); rgba.save(out / "cutout_full.png")

def place(scale, size, ox, oy):
    W, H = round(im.width * scale), round(im.height * scale)
    small = rgba.resize((W, H), Image.LANCZOS) if scale != 1 else rgba
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.alpha_composite(small, (ox, oy))
    c = np.asarray(canvas).copy(); c[c[..., 3] == 0, :3] = 0
    return Image.fromarray(c)

ox, oy = round(CHIN_AT[0] - CHIN[0] * SCALE), round(CHIN_AT[1] - CHIN[1] * SCALE)
hi = place(SCALE * HI, 512 * HI, ox * HI, oy * HI)
hi.save(out / "tha_input_hi.png")
# 512 input = area-downsample of the hi canvas, so both are pixel-consistent
lo = hi.resize((512, 512), Image.BOX)
lo.save(out / "tha_input.png")
meta = {"src": str(src), "scale": SCALE, "hi": HI, "offset_512": [ox, oy], "offset_hi": [ox * HI, oy * HI],
        "anchors_src": {"eye": [580, 380], "mouth": [485, 475], "chin": list(CHIN)},
        "note": "src px -> 512 px: x*scale+ox; hi px = 512 px * hi"}
(out / "prep.json").write_text(json.dumps(meta, indent=1)); print(json.dumps(meta))
