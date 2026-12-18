"""Relight an approved pose into a scene's light, then repair the eye colour if a gate demands it.

Why: Animagine + IP-Adapter on the bright canon portrait paints a hazy, evenly lit room even when the
prompt asks for night and candlelight (measured: 7 of 7 renders on 2026-12-17). Here the chosen render is
first graded toward the target light (darker room, warm candle tones, cool night window), then SDXL
img2img at moderate strength repaints the whole picture so light, shadow and occlusion are painted, not
filtered. The result must pass every identity gate (frame "upper"). If only the iris-colour gate fails,
the visible eye alone is inpainted with "green eyes" (pixel-identical elsewhere) and checked again.

Usage (under heavy.lock):
  python -m prototypes.animation.rig.relight <render.png> <out.png> --prompt "..." [--strength 0.45] [--seeds 11,12]
"""
import argparse, json, os, sys, time
from pathlib import Path
import numpy as np
import cv2
from PIL import Image

sys.path.insert(0, "/home/user/studio")
from prototypes.animation.rig.variants import CANON, identity_ok, run_job  # noqa: E402

QUALITY = "masterpiece, high score, great score, absurdres"
NEG = ("1boy, multiple girls, child, chibi, long hair, very long hair, short hair, hood, hat, red coat, black coat, blonde hair, "
       "brown hair, white hair, red eyes, blue eyes, yellow eyes, both eyes visible, worst quality, low quality, bad anatomy, watermark, bright, haze, fog")


def grade(img, matte):
    """Night-room grade: room much darker, warm mid-tones, bright room areas (window) pushed to cool night blue."""
    a = np.asarray(img.convert("RGB")).astype(np.float32) / 255
    m = matte[..., None]
    lum = a.mean(-1, keepdims=True)
    room = (a ** 1.7) * 0.55 * np.array([1.0, 0.86, 0.7])
    window = np.clip((lum - 0.6) / 0.4, 0, 1) * (1 - m)
    room = room * (1 - window) + window * (a ** 2.2) * 0.45 * np.array([0.55, 0.7, 1.0])
    her = (a ** 1.15) * 0.92 * np.array([1.0, 0.96, 0.9])
    return Image.fromarray((np.clip(room * (1 - m) + her * m, 0, 1) * 255 + 0.5).astype(np.uint8))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("out"); ap.add_argument("--prompt", required=True)
    ap.add_argument("--strength", type=float, default=0.45); ap.add_argument("--seeds", default="11")
    ap.add_argument("--ip", default="/home/user/studio/characters/lotus/portrait.png"); ap.add_argument("--ip-scale", type=float, default=0.5)
    ap.add_argument("--steps", type=int, default=30)
    a = ap.parse_args()
    import torch
    from diffusers import StableDiffusionXLPipeline, StableDiffusionXLImg2ImgPipeline, StableDiffusionXLInpaintPipeline, EulerAncestralDiscreteScheduler
    from imgutils.segment import segment_rgba_with_isnetis
    torch.set_num_threads(os.cpu_count())
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    src = Image.open(a.src).convert("RGB")
    mt, _ = segment_rgba_with_isnetis(src); graded = grade(src, np.clip(np.asarray(mt, np.float32), 0, 1))
    graded.save(out.with_name(out.stem + "-graded.png"))
    t = time.time()
    base = StableDiffusionXLPipeline.from_single_file("/home/user/studio/models/animagine-xl-4.0-opt.safetensors", config="cagliostrolab/animagine-xl-4.0", torch_dtype=torch.bfloat16)
    pipe = StableDiffusionXLImg2ImgPipeline(**base.components)
    pipe.scheduler = EulerAncestralDiscreteScheduler.from_config(pipe.scheduler.config)
    pipe.vae.enable_tiling(); pipe.set_progress_bar_config(disable=True)
    pipe.load_ip_adapter("h94/IP-Adapter", subfolder="sdxl_models", weight_name="ip-adapter-plus_sdxl_vit-h.safetensors", image_encoder_folder="models/image_encoder")
    pipe.image_encoder.to(torch.bfloat16); pipe.set_ip_adapter_scale(a.ip_scale)
    print(f"model loaded in {time.time() - t:.0f}s", flush=True)
    ipimg = Image.open(a.ip).convert("RGB")
    log = []
    for seed in [int(s) for s in a.seeds.split(",")]:
        t = time.time()
        with torch.inference_mode():
            r = pipe(prompt=f"{QUALITY}, {a.prompt}", negative_prompt=NEG, image=graded, strength=a.strength, num_inference_steps=a.steps,
                     guidance_scale=5, ip_adapter_image=ipimg, generator=torch.Generator("cpu").manual_seed(seed)).images[0]
        p = out.with_name(f"{out.stem}-s{seed}.png"); r.save(p)
        idr = identity_ok(p, a.src)
        rec = {"seed": seed, "file": str(p), "gen_s": round(time.time() - t, 1), **idr}; log.append(rec); print(json.dumps(rec), flush=True)
        out.with_name(out.stem + "-log.json").write_text(json.dumps(log, indent=1))
        if idr["pass"]:
            r.save(out); break
    print("done", flush=True)


def eyefix(src, out, seeds=(21, 22, 23), strength=0.5):
    """Repaint only the visible eye with "green eyes" (pixel-identical elsewhere) until the iris gate passes."""
    from PIL import ImageDraw
    from prototypes.animation.rig.parts import detect
    from prototypes.animation.rig.variants import load_pipe
    img = Image.open(src).convert("RGB"); W, H = img.size; det = detect(img)
    x0, y0, x1, y1, _ = det["eyes"][0]; ew, eh = x1 - x0, y1 - y0; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hard = Image.new("L", (W, H), 0); ImageDraw.Draw(hard).ellipse((cx - ew * 0.62, cy - eh * 0.62, cx + ew * 0.62, cy + eh * 0.62), fill=255)
    h = np.asarray(hard) > 127; sm = cv2.GaussianBlur(cv2.erode(h.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(np.float32), (0, 0), 2.5); sm[~h] = 0
    out = Path(out); mp, sp = out.with_name(out.stem + "-eyemask.png"), out.with_name(out.stem + "-eyesoft.png")
    hard.save(mp); Image.fromarray((sm * 255).astype(np.uint8)).save(sp)
    fw = det["face"][2] - det["face"][0]; side = int(min(W, H, fw * 1.3))
    job = {"mask": str(mp), "soft": str(sp), "crop": [int(np.clip(cx - side / 2, 0, W - side)), int(np.clip(cy - side / 2, 0, H - side)), side],
           "prompt": f"{QUALITY}, 1girl, solo, black hair, hair over one eye, green eyes, emerald eyes, looking at viewer, face focus",
           "negative": NEG + ", aqua eyes, grey eyes", "strength": strength}
    pipe = load_pipe(); log = []
    for sd in seeds:
        t = time.time(); full = run_job(pipe, img, job, sd, 832); p = out.with_name(f"{out.stem}-eye{sd}.png"); full.save(p)
        idr = identity_ok(p, src); rec = {"seed": sd, "file": str(p), "gen_s": round(time.time() - t, 1), **idr}; log.append(rec)
        print(json.dumps(rec), flush=True); out.with_name(out.stem + "-eyelog.json").write_text(json.dumps(log, indent=1))
        if idr["pass"]: full.save(out); return True
    return False


if __name__ == "__main__":
    if sys.argv[1] == "--eyefix": eyefix(sys.argv[2], sys.argv[3])
    else: main()
