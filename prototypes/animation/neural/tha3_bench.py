"""Benchmark THA3 variants on CPU (Measured) and dump single-parameter extreme poses for review.

Usage: python tha3_bench.py input_dir out_dir variant [variant...]
input_dir holds tha_input.png and tha_input_hi.png from prep_input.py."""
import sys, time, json, resource
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np, torch
from PIL import Image
from tha3_hires import Tha3Hires, load_rgba, to_rgba8, pose_vector

inp, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
lo, hi = load_rgba(inp / "tha_input.png"), load_rgba(inp / "tha_input_hi.png")
POSES = {"neutral": {}, "aaa": {"mouth_aaa": 1.0}, "iii": {"mouth_iii": 1.0}, "uuu": {"mouth_uuu": 1.0},
         "eee": {"mouth_eee": 1.0}, "ooo": {"mouth_ooo": 1.0},
         "blink_both": {"eye_wink_left": 1.0, "eye_wink_right": 1.0}, "wink_left": {"eye_wink_left": 1.0},
         "wink_right": {"eye_wink_right": 1.0}, "head_y+": {"head_y": 1.0}, "head_y-": {"head_y": -1.0},
         "head_x+": {"head_x": 1.0}, "head_x-": {"head_x": -1.0}, "neck_z+": {"neck_z": 1.0}, "neck_z-": {"neck_z": -1.0},
         "brow_raised": {"eyebrow_raised_left": 1.0, "eyebrow_raised_right": 1.0},
         "brow_troubled": {"eyebrow_troubled_left": 1.0, "eyebrow_troubled_right": 1.0},
         "iris_x+": {"iris_rotation_x": 1.0}, "iris_y+": {"iris_rotation_y": 1.0}, "iris_y-": {"iris_rotation_y": -1.0},
         "breathing": {"breathing": 1.0}, "body_y+": {"body_y": 1.0}}
res = {}
for variant in sys.argv[3:]:
    t0 = time.perf_counter()
    th = Tha3Hires(variant); th.set_image(lo, hi)
    load_s = time.perf_counter() - t0
    tl, th_ = [], []
    for name, d in POSES.items():
        # timing of the network alone (512) and of network + hi transfer
        th.hi, th.k = None, None
        t = time.perf_counter(); o_lo, _ = th.pose(pose_vector(d)); tl.append(time.perf_counter() - t)
        th.hi, th.k = hi, 4
        t = time.perf_counter(); o_lo, o_hi = th.pose(pose_vector(d)); th_.append(time.perf_counter() - t)
        if name in ("neutral", "aaa", "head_y+"):  # my re-implementation must equal the official pipeline
            ref = th.poser.pose(th.lo, torch.tensor(pose_vector(d), dtype=th.dtype).view(1, -1))[0]
            res.setdefault("max_abs_diff_vs_official", {})[f"{variant}_{name}"] = float((ref.float() - o_lo[0].float()).abs().max())
        Image.fromarray(to_rgba8(o_lo)).save(out / f"{variant}_{name}_512.png")
        if variant == sys.argv[3]:
            Image.fromarray(to_rgba8(o_hi)).save(out / f"{variant}_{name}_hi.png")
    res[variant] = {"load_s": round(load_s, 2), "s_per_frame_512": round(float(np.median(tl[1:])), 3),
                    "s_per_frame_512_plus_hires": round(float(np.median(th_[1:])), 3), "n": len(tl)}
    print(variant, res[variant], flush=True)
res["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
res["torch"] = torch.__version__; res["threads"] = torch.get_num_threads()
print(json.dumps(res)); (out / "bench.json").write_text(json.dumps(res, indent=1))
