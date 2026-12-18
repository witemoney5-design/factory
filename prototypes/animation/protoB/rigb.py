"""Face rig for Prototype B, reusing Prototype A's inpainted face parts.

The Prototype B base keeps the Prototype A frame bit-identical above the chest (compose.py), so A's mouth shapes,
eye states and their masks are valid as they are. This script builds a new rig work folder from A's, replaces the
base and the character matte below the chest (anime-seg on the new frame), then runs the normal assemble stage
(Real-ESRGAN, layers, weight maps, sprites, rig.json) from prototypes/animation/rig/build.py.

  python -m prototypes.animation.protoB.rigb <clean-base.png> --out <rigdir> [--from /home/user/anim/protoA/rig/work]
(heavy steps: anime-seg and Real-ESRGAN; run under heavy.lock)
"""
import argparse, json, shutil, sys
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
KEEP_Y = 800


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("base"); ap.add_argument("--out", required=True)
    ap.add_argument("--from", dest="src", default="/home/user/anim/protoA/rig/work"); ap.add_argument("--window", default="0,395,140,955")
    a = ap.parse_args()
    sys.path.insert(0, str(ROOT))
    from prototypes.animation.rig import parts, build
    src = Path(a.src); out = Path(a.out); work = out / "work"; work.mkdir(parents=True, exist_ok=True)
    for f in ("jobs.json", "variants.json", "review.json", "overrides.json"):
        if (src / f).exists(): shutil.copy(src / f, work / f)
    shutil.copytree(src / "masks", work / "masks", dirs_exist_ok=True); (work / "variants").mkdir(exist_ok=True)
    new = Image.open(a.base).convert("RGB"); old = Image.open(src / "base.png").convert("RGB")
    na, oa = np.asarray(new), np.asarray(old)
    same = (na[:KEEP_Y] == oa[:KEEP_Y]).all(-1).mean()
    print(f"pixels identical to Prototype A above y={KEEP_Y}: {same:.4f}", flush=True)
    new.save(work / "base.png")
    M = dict(np.load(src / "masks.npz"))
    mp = work / "matte_new.npy"
    if mp.exists(): mt = np.load(mp)
    else: mt = parts.matte(new); np.save(mp, mt)
    low = np.zeros(mt.shape, bool); low[KEEP_Y:] = True
    M["matte"] = np.where(low, mt, M["matte"]).astype(np.float32)
    M["char"] = np.where(low, mt > 0.5, M["char"])
    for k in ("head", "face", "hair", "neck"): M[k] = M[k] & ~low
    M["body"] = M["char"] & ~M["head"]; M["torso"] = M["body"]; M["lantern"] = np.zeros_like(M["char"])
    np.savez_compressed(work / "masks.npz", **M)
    det = json.loads((src / "parts.json").read_text()); det.pop("lantern", None)
    (work / "parts.json").write_text(json.dumps(det, indent=1))
    x0, y0, x1, y1 = [int(v) for v in a.window.split(",")]
    (work / "env.json").write_text(json.dumps({"source": "manual (by eye on the Prototype B base)", "items": [{"label": "window", "box": [x0, y0, x1, y1]}]}))
    build.assemble(work, out)


if __name__ == "__main__":
    main()
