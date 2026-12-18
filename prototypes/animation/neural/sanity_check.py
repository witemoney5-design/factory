"""Sanity check: (1) my re-implemented pipeline == official poser.pose(); (2) does THA3 open the mouth on
the author's own sample image (crypko_00.png, CC BY-NC, used only as a test, never shipped) vs Lotus?
Usage: python sanity_check.py lotus_tha_input.png out_dir"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np, torch
from PIL import Image
from tha3_hires import Tha3Hires, load_rgba, to_rgba8, pose_vector, THA
out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
th = Tha3Hires("standard_float")
res = {}
for name, path in [("crypko", f"{THA}/data/images/crypko_00.png"), ("lotus", sys.argv[1])]:
    th.set_image(load_rgba(path))
    for pn, d in [("neutral", {}), ("aaa", {"mouth_aaa": 1.0}), ("ooo", {"mouth_ooo": 1.0})]:
        mine, _ = th.pose(pose_vector(d))
        ref = th.poser.pose(th.lo, torch.tensor(pose_vector(d)).view(1, -1))[0]
        res[f"{name}_{pn}_maxdiff_vs_official"] = float((ref.detach() - mine[0]).abs().max())
        Image.fromarray(to_rgba8(mine)).save(out / f"{name}_{pn}.png")
print(json.dumps(res, indent=1)); (out / "sanity.json").write_text(json.dumps(res, indent=1))
