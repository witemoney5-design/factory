"""Convert geom.json (base pixels) to <rigdir>/annot.json (rig pixels, 1080x1920) with the rig's own scale/crop.
  python3 -m prototypes.animation.protoB.annot <rigdir> [--geom prototypes/animation/protoB/geom.json]"""
import argparse, json
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent


def convert(rigdir, geom):
    g = json.loads(Path(geom).read_text()); rigdir = Path(rigdir)
    bw, bh = Image.open(rigdir / "work" / "base.png").size; RW, RH = 1080, 1920
    s = RH / bh; ox = (round(bw * s) - RW) // 2
    P = lambda p: [round(p[0] * s - ox, 2), round(p[1] * s, 2)]
    pts = g["points"]; a = {}
    for k in ("elbow", "hand", "lantern", "zoom_center"): a[k] = P(pts[k])
    a["book"] = [P(p) for p in pts["book"]]
    for k in ("arm_poly", "table", "chair"): a[k] = [[P(p) for p in poly] for poly in pts[k]]
    cx, cy, r = pts["arm_disc"]; import math
    a["arm_poly"].append([P((cx + r * math.cos(t / 24 * 2 * math.pi), cy + r * math.sin(t / 24 * 2 * math.pi))) for t in range(24)])
    a["table_back_edge"] = [P(p) for p in pts["table_back_edge"]]
    a["window"] = [P(b[:2]) + P(b[2:]) for b in pts["window"]]
    a["leather_box"] = [int(v) for v in P(pts["leather_box"][:2]) + P(pts["leather_box"][2:])]
    a["contact"] = [[[P(p) for p in poly], k, sig * s, [o[0] * s, o[1] * s]] for poly, k, sig, o in pts["contact"]]
    for k, v in g["lengths"].items(): a[k] = [x * s for x in v] if isinstance(v, list) else v * s
    a.update(g["params"]); a["beats"] = g["beats"]; a["flares"] = g["flares"]; a["extra_blinks"] = g["extra_blinks"]
    a["expression"] = g["expression"]; a["layers"] = g["layers"]; a["rig_geo"] = {"scale": s, "ox": ox}
    (rigdir / "annot.json").write_text(json.dumps(a, indent=1))
    return a


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("rigdir"); ap.add_argument("--geom", default=str(HERE / "geom.json"))
    x = ap.parse_args(); convert(x.rigdir, x.geom); print("annot.json written")
