"""Write the SDXL inpainting job for the rig variants (mouth shapes + closed eyes) of every character
render that has a points.json, plus the painted 'sun with its eye shut' in the painting's corner.

  python make_edits.py > /home/user/anim/city/jobs/edits.json
"""
import os
import json
from pathlib import Path

CH = Path(os.environ.get("CHARS_ROOT", "/home/user/anim/city/chars"))
MODEL = {"file": "models/animagine-xl-4.0-opt.safetensors", "config": "cagliostrolab/animagine-xl-4.0"}
WHO = {"lotus": "1girl, solo, black hair, hair over one eye, green streaked hair, green eyes, face focus",
       "oriel": "1boy, solo, young man, short messy brown hair, pale skin, grey eyes, face focus"}
MOUTHS = {"mouth_closed": ("closed mouth", 0.72), "mouth_small": ("parted lips, talking", 0.82), "mouth_open": ("open mouth, talking", 0.9),
          "mouth_round": ("open mouth, :o", 0.9)}
edits = []
import sys
ONLY = sys.argv[1].split(",") if len(sys.argv) > 1 else None
for d in sorted(CH.iterdir()):
    if ONLY and d.name not in ONLY: continue
    pj = d / "points.json"
    if not pj.exists(): continue
    P = json.loads(pj.read_text())
    who = WHO["lotus" if d.name.startswith("lotus") else "oriel"]
    hx, hy, hrx, hry = P["head"]
    mx, my = P["mouth"][:2]
    ey = sum(e[1] for e in P["eyes"]) / max(1, len(P["eyes"])) if P["eyes"] else hy
    cx, cy = (hx + mx) / 2, (ey + my) / 2  # crop centred on the eyes-mouth span, with margin for both masks
    side = int(max(hrx * 1.3, (my - ey) * 3.2, 260))
    x0 = int(min(max(0, cx - side / 2), 768 - side)); y0 = int(min(max(0, cy - side / 2), 1344 - side))
    crop = [x0, y0, x0 + side, y0 + side]
    for name, out in P.get("variants", {}).items():
        if name == "mouth_small": continue  # rendered as a half-blend of closed and open (time budget)
        if name.startswith("mouth"):
            x, y, rx, ry = P["mouth"]; tags, st = MOUTHS[name]
            mask = {"ellipses": [[x, y + ry * 0.3, rx * 1.9, ry * 1.9]]}
        else:
            tags, st = "closed eyes", 0.9
            mask = {"ellipses": [[e[0], e[1], e[2] * 1.3, e[3] * 1.5] for e in P["eyes"]]}
        edits.append({"id": f"{d.name}-{name}", "image": P["image"], "out": out, "mask": mask, "crop": crop, "work": 640, "steps": 22,
                      "prompt": f"{who}, {tags}", "strength": st, "seed": 7, "feather": 5})
if not ONLY or "painting" in ONLY: edits.append({"id": "painting-eye", "image": "/home/user/anim/city/plates/p-painting.png", "out": "/home/user/anim/city/plates/p-painting-eye.png",
              "mask": {"ellipses": [[672, 130, 62, 62]]}, "crop": [544, 0, 768, 260], "work": 768, "strength": 0.9, "seed": 3, "feather": 10,
              "prompt": "traditional media, oil painting, small golden sun symbol with a face, one eye closed, sun with closed eye, gold, cracked paint, orange sky"})
print(json.dumps({"model": MODEL, "defaults": {"steps": 26, "cfg": 5, "quality": "masterpiece, high score, great score, absurdres",
                  "negative": "worst quality, low quality, bad anatomy, watermark, text, blurry"}, "edits": edits}, indent=1))
