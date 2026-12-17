"""Prepare Lotus's portrait as a THA3 input: 512x512 RGBA, background alpha 0, head (hair top to chin)
inside the 128x128 box centred in the top half (x 192-320, y 64-192).

Usage: python prep_input.py portrait.png out_dir [head_px]
Writes: cutout_full.png (full-res RGBA cutout), tha_input.png (512 RGBA), prep.json (transform)."""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image
from imgutils.segment import segment_rgba_with_isnetis
from imgutils.detect import detect_heads

src, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
head_px = float(sys.argv[3]) if len(sys.argv) > 3 else 128.0
im = Image.open(src).convert("RGB")
mask, rgba = segment_rgba_with_isnetis(im)
rgba = rgba.convert("RGBA"); rgba.save(out / "cutout_full.png")
heads = detect_heads(im)
(x0, y0, x1, y1), _, sc = max(heads, key=lambda h: h[2])
# head box from the detector covers hair top to chin; scale so its height = head_px
s = head_px / (y1 - y0)
cx, top = (x0 + x1) / 2, y0
W, H = round(im.width * s), round(im.height * s)
small = rgba.resize((W, H), Image.LANCZOS)
canvas = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
ox, oy = round(256 - cx * s), round(64 - top * s)
canvas.paste(small, (ox, oy), small)
a = np.asarray(canvas).copy(); a[a[..., 3] == 0, :3] = 0  # premultiplied-clean background
Image.fromarray(a).save(out / "tha_input.png")
meta = {"src": str(src), "head_box_src": [float(x0), float(y0), float(x1), float(y1)], "head_score": float(sc), "scale": s,
        "offset": [ox, oy], "input_size": 512, "note": "src px -> tha px: (x*scale+ox, y*scale+oy)"}
(out / "prep.json").write_text(json.dumps(meta, indent=1)); print(json.dumps(meta))
