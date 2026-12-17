"""SDXL inpainting jobs for T-064 (same model file as studio/gen.py, CPU, bfloat16).

Used for (a) mouth/eye variants for the rig (closed, parted, open, round, eyes closed) and
(b) clean plates: filling the hole a character leaves when it is split into its own layer.

Job JSON:
{"model": {...as gen.py...}, "defaults": {"steps": 26, "cfg": 5, "quality": "...", "negative": "..."},
 "edits": [{"id": "res-mouth-open", "image": "/abs/in.png", "out": "/abs/out.png",
            "mask": "/abs/mask.png" | {"ellipses": [[cx, cy, rx, ry], ...]} | {"rects": [[x0,y0,x1,y1]]},
            "crop": [x0, y0, x1, y1] (optional: region processed at work_size), "work": 1024,
            "prompt": "...", "strength": 0.7, "seed": 1, "feather": 12, "ip_reference": optional}]}
The edit is pasted back through the feathered mask only, so pixels outside the mask never change.
Run under the heavy lock:  flock /home/user/studio/heavy.lock python sdxl_edit.py job.json
"""
import json, os, sys, time
from pathlib import Path
import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFilter

job = json.loads(Path(sys.argv[1]).read_text())
only = set(sys.argv[2:])
torch.set_num_threads(os.cpu_count())
DT = torch.bfloat16
os.chdir("/home/user/studio")


def load():
    from diffusers import StableDiffusionXLPipeline, StableDiffusionXLInpaintPipeline, EulerAncestralDiscreteScheduler
    t = time.time()
    base = StableDiffusionXLPipeline.from_single_file(job["model"]["file"], config=job["model"]["config"], torch_dtype=DT)
    p = StableDiffusionXLInpaintPipeline(**base.components)
    p.scheduler = EulerAncestralDiscreteScheduler.from_config(p.scheduler.config)
    p.set_progress_bar_config(disable=True)
    p.vae.enable_tiling()
    if any(e.get("ip_reference") for e in job["edits"]):
        p.load_ip_adapter("h94/IP-Adapter", subfolder="sdxl_models", weight_name="ip-adapter-plus_sdxl_vit-h.safetensors", image_encoder_folder="models/image_encoder")
        p.image_encoder.to(DT)
    print(f"model loaded {time.time() - t:.0f}s", flush=True)
    return p


def make_mask(spec, size):
    if isinstance(spec, str):
        return Image.open(spec).convert("L").resize(size)
    m = Image.new("L", size, 0); d = ImageDraw.Draw(m)
    for cx, cy, rx, ry in spec.get("ellipses", []): d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=255)
    for r in spec.get("rects", []): d.rectangle(r, fill=255)
    return m


pipe = None
log = []
for e in job["edits"]:
    if only and e["id"] not in only: continue
    if Path(e["out"]).exists() and not e.get("force"):
        print("skip", e["id"]); continue
    pipe = pipe or load()
    d = job["defaults"]
    img = Image.open(e["image"]).convert("RGB")
    mask = make_mask(e["mask"], img.size)
    x0, y0, x1, y1 = e.get("crop", [0, 0, img.width, img.height])
    work = e.get("work", 1024)
    cw, ch = x1 - x0, y1 - y0
    s = work / max(cw, ch)
    W, H = int(round(cw * s / 8) * 8), int(round(ch * s / 8) * 8)
    ci = img.crop((x0, y0, x1, y1)).resize((W, H), Image.LANCZOS)
    cm = mask.crop((x0, y0, x1, y1)).resize((W, H), Image.LANCZOS)
    extra = {}
    if e.get("ip_reference"):
        pipe.set_ip_adapter_scale(e.get("ip_scale", 0.5)); extra["ip_adapter_image"] = Image.open(e["ip_reference"]).convert("RGB")
    elif hasattr(pipe, "image_encoder") and pipe.image_encoder is not None and any(x.get("ip_reference") for x in job["edits"]):
        pipe.set_ip_adapter_scale(0.0); extra["ip_adapter_image"] = ci
    t = time.time()
    with torch.inference_mode():
        out = pipe(prompt=d["quality"] + ", " + e["prompt"], negative_prompt=e.get("negative", d["negative"]), image=ci, mask_image=cm,
                   width=W, height=H, strength=e.get("strength", 0.7), num_inference_steps=e.get("steps", d["steps"]),
                   guidance_scale=d["cfg"], generator=torch.Generator("cpu").manual_seed(e.get("seed", 1)), **extra).images[0]
    dt = time.time() - t
    out = out.resize((cw, ch), Image.LANCZOS)
    f = e.get("feather", 10)
    soft = mask.crop((x0, y0, x1, y1)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(f))
    res = img.copy(); res.paste(Image.composite(out, img.crop((x0, y0, x1, y1)), soft), (x0, y0))
    Path(e["out"]).parent.mkdir(parents=True, exist_ok=True)
    res.save(e["out"])
    log.append({"id": e["id"], "s": round(dt, 1), "work": [W, H], "strength": e.get("strength", 0.7)})
    print(json.dumps(log[-1]), flush=True)
print("done")
