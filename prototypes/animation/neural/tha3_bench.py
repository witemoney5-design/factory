"""Benchmark THA3 variants on CPU and dump a few test poses.
Usage: python tha3_bench.py tha_input.png out_dir variant [variant...]"""
import sys, time, json, resource
from pathlib import Path
THA = "/home/user/anim/neural/src/tha3"; sys.path.insert(0, THA)
import os; os.chdir(THA)
import torch, numpy as np
from PIL import Image
from tha3.poser.modes.load_poser import load_poser
from tha3.util import extract_pytorch_image_from_PIL_image, convert_output_image_from_torch_to_numpy

torch.set_num_threads(4)
inp, out = sys.argv[1], Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
res = {}
for variant in sys.argv[3:]:
    poser = load_poser(variant, torch.device("cpu"))
    dtype = poser.get_dtype()
    names = [poser.get_pose_parameter_groups()]  # noqa
    pp = __import__("tha3.poser.modes.pose_parameters", fromlist=["x"]).get_pose_parameters()
    idx = lambda n: pp.get_parameter_index(n)
    img = extract_pytorch_image_from_PIL_image(Image.open(inp).convert("RGBA")).to(dtype)
    poses = {"neutral": {}, "aaa": {"mouth_aaa": 1.0}, "iii": {"mouth_iii": 1.0}, "ooo": {"mouth_ooo": 1.0},
             "blink": {"eye_wink_left": 1.0, "eye_wink_right": 1.0}, "yaw+": {"head_y": 1.0}, "yaw-": {"head_y": -1.0},
             "pitch+": {"head_x": 1.0}, "roll+": {"neck_z": 1.0}, "brow_up": {"eyebrow_raised_left": 1.0, "eyebrow_raised_right": 1.0},
             "iris_r": {"iris_rotation_y": 1.0}, "breath": {"breathing": 1.0}, "body_y": {"body_y": 1.0}}
    times = []
    with torch.no_grad():
        for k, (name, d) in enumerate(poses.items()):
            p = torch.zeros(1, pp.get_parameter_count(), dtype=dtype)
            for n, v in d.items(): p[0, idx(n)] = v
            p[0, idx("eye_wink_left")] += 0  # noqa
            t = time.perf_counter(); o = poser.pose(img, p)[0]; dt = time.perf_counter() - t
            times.append(dt)
            arr = convert_output_image_from_torch_to_numpy(o.float().detach())
            Image.fromarray(np.uint8(np.rint(np.clip(arr, 0, 1) * 255))).save(out / f"{variant}_{name}.png")
    res[variant] = {"first_s": round(times[0], 3), "mean_s_after_first": round(float(np.mean(times[1:])), 3), "frames": len(times)}
    print(variant, res[variant], flush=True)
res["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
print(json.dumps(res)); (out / "bench.json").write_text(json.dumps(res, indent=1))
