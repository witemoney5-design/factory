"""Part variants by masked SDXL inpainting (CPU), resumable, with a time budget.

Each job repaints one masked region of the base frame (a mouth shape, an eye state, an expression).
The result is composited back with a feathered mask at the base resolution, so every pixel outside
the mask is bit-identical to the base: parts composite exactly in the rig player. Every candidate is
checked by the studio identity gates (studio/identity.py, frame "upper"); when the face gate is the only
failure it is judged against the base frame instead (same rule as studio/expressions.py: <= 0.04).

Usage (normally called by build.py, always under heavy.lock):
  python -m prototypes.animation.rig.variants <rigwork_dir> [--budget-min 22]
Reads <rigwork_dir>/jobs.json, writes <rigwork_dir>/variants/<job>-s<seed>.png and variants.json.
"""
import argparse, json, os, sys, time
from pathlib import Path
import numpy as np
from PIL import Image

STUDIO = Path("/home/user/studio")
sys.path.insert(0, str(STUDIO))
CANON = "/home/user/factory/prototypes/storyteller/canon/lotus.json"
FACE_VS_BASE_MAX = 0.04  # studio/expressions.py VARIANT_FACE_MAX (measured 0.002-0.032 for on-model variants)


def load_pipe():
    import torch
    from diffusers import StableDiffusionXLPipeline, StableDiffusionXLInpaintPipeline, EulerAncestralDiscreteScheduler
    torch.set_num_threads(os.cpu_count())
    base = StableDiffusionXLPipeline.from_single_file(str(STUDIO / "models/animagine-xl-4.0-opt.safetensors"),
                                                      config="cagliostrolab/animagine-xl-4.0", torch_dtype=torch.bfloat16)
    pipe = StableDiffusionXLInpaintPipeline(**base.components)
    pipe.scheduler = EulerAncestralDiscreteScheduler.from_config(pipe.scheduler.config)
    pipe.vae.enable_tiling(); pipe.set_progress_bar_config(disable=True)
    return pipe


def run_job(pipe, base, job, seed, res=1024):
    """Inpaint one job; returns the full-size composite (identical to `base` where soft mask == 0)."""
    import torch
    x0, y0, side = job["crop"]
    hard = Image.open(job["mask"]).convert("L")          # region the model may repaint (base res)
    soft = Image.open(job["soft"]).convert("L")          # feathered paste-back weight, zero outside `hard`
    crop = base.crop((x0, y0, x0 + side, y0 + side))
    m = hard.crop((x0, y0, x0 + side, y0 + side))
    g = torch.Generator("cpu").manual_seed(seed)
    with torch.inference_mode():
        r = pipe(prompt=job["prompt"], negative_prompt=job["negative"], image=crop.resize((res, res), Image.LANCZOS),
                 mask_image=m.resize((res, res), Image.LANCZOS), strength=job["strength"], num_inference_steps=job.get("steps", 28),
                 guidance_scale=job.get("cfg", 5), generator=g, width=res, height=res).images[0]
    r = r.resize((side, side), Image.LANCZOS)
    a = np.asarray(soft.crop((x0, y0, x0 + side, y0 + side))).astype(np.float32)[..., None] / 255
    c = np.asarray(crop).astype(np.float32); rr = np.asarray(r).astype(np.float32)
    out = np.asarray(base).copy()
    out[y0:y0 + side, x0:x0 + side] = np.where(a > 0, np.clip(c * (1 - a) + rr * a + 0.5, 0, 255), c).astype(np.uint8)
    full = Image.fromarray(out)
    sa = np.asarray(soft)
    assert (np.asarray(full)[sa == 0] == np.asarray(base)[sa == 0]).all(), "pixels outside the mask changed"
    return full


def identity_ok(path, base_path):
    import identity
    from imgutils.metrics import ccip_difference
    canon = identity.load_canon(CANON)
    chk = identity.check(canon, str(path), "upper", lantern=False)
    vs = None
    if chk["failed"] and all(f.startswith("face:") for f in chk["failed"]):
        vs = round(float(ccip_difference(identity.head_crop(str(path)), identity.head_crop(str(base_path)))), 3)
        if vs <= FACE_VS_BASE_MAX: chk["pass"], chk["failed"] = True, []
    return {"pass": chk["pass"], "failed": chk["failed"], "face": chk["gates"].get("face", {}).get("distance"),
            "iris_green": chk["gates"].get("iris_colour", {}).get("iris_green"), "face_vs_base": vs}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("work"); ap.add_argument("--budget-min", type=float, default=22)
    ap.add_argument("--only", default=""); ap.add_argument("--no-identity", action="store_true")
    a = ap.parse_args()
    work = Path(a.work); t_start = time.time()
    jobs = json.loads((work / "jobs.json").read_text())
    base_path = work / "base.png"; base = Image.open(base_path).convert("RGB")
    (work / "variants").mkdir(exist_ok=True)
    logp = work / "variants.json"
    log = json.loads(logp.read_text()) if logp.exists() else {}
    only = set(a.only.split(",")) if a.only else None
    todo = [(j, s) for j in jobs for s in j["seeds"] if (only is None or j["name"] in only) and f"{j['name']}-s{s}" not in log]
    print(f"{len(todo)} candidates to render", flush=True)
    pipe = None
    for j, s in todo:
        el = (time.time() - t_start) / 60
        if el > a.budget_min:
            print(f"budget reached after {el:.1f} min; {len(todo)} left for the next run", flush=True); break
        if pipe is None:
            t = time.time(); pipe = load_pipe(); print(f"model loaded in {time.time() - t:.0f}s", flush=True)
        key = f"{j['name']}-s{s}"; t = time.time()
        full = run_job(pipe, base, j, s, j.get("res", 1024)); p = work / "variants" / f"{key}.png"; full.save(p)
        gen_s = time.time() - t
        idr = {"pass": None} if a.no_identity else identity_ok(p, base_path)
        log[key] = {"job": j["name"], "group": j["group"], "seed": s, "file": str(p), "gen_s": round(gen_s, 1),
                    "check_s": round(time.time() - t - gen_s, 1), **idr}
        print(json.dumps(log[key]), flush=True)
        logp.write_text(json.dumps(log, indent=1))
    print("variants done" if all(f"{j['name']}-s{s}" in log for j, s in todo) else "variants partial", flush=True)


if __name__ == "__main__":
    main()
