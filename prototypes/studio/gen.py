"""FACTORY studio: generate -> assess -> select -> regenerate.

One job file describes shots. For each shot the script renders N candidates with
different seeds, scores every candidate automatically, keeps the best, and renders
a new batch if the best is below the quality bar (up to max_rounds). Everything it
decides is written to manifest.json next to the images, so a person (or the next
pipeline stage) can see why an image was chosen.

Backends: "local" (diffusers on this machine, CPU or GPU). A ComfyUI or hosted
backend plugs in by implementing generate(shot, seed) -> PIL.Image.

Usage: python gen.py jobs/narrator-concepts.json out/narrator
"""
import json, sys, time, os, hashlib
from pathlib import Path

import torch
from PIL import Image
from qa import assess

JOB, OUT = Path(sys.argv[1]), Path(sys.argv[2])
job = json.loads(JOB.read_text())
OUT.mkdir(parents=True, exist_ok=True)
torch.set_num_threads(os.cpu_count())
DTYPE = torch.bfloat16

_pipe = None
def pipe():
    global _pipe
    if _pipe is None:
        from diffusers import StableDiffusionXLPipeline, EulerAncestralDiscreteScheduler
        t = time.time()
        _pipe = StableDiffusionXLPipeline.from_single_file(job["model"]["file"], config=job["model"]["config"], torch_dtype=DTYPE)
        _pipe.scheduler = EulerAncestralDiscreteScheduler.from_config(_pipe.scheduler.config)
        _pipe.set_progress_bar_config(disable=True)
        # memory: the 1216x832 sheet + IP-Adapter hit the 15 GB OOM limit; VAE tiling cuts the decode peak (attention slicing conflicts with IP-Adapter) (measured 2026-12-12)
        _pipe.vae.enable_tiling()
        if job["model"].get("lora"):  # T-041: Lotus character LoRA (trained on the GPU worker); trigger word added to identity shots
            _pipe.load_lora_weights(job["model"]["lora"]); _pipe.fuse_lora(lora_scale=job["model"].get("lora_scale", 0.8))
        if any(s.get("ip_reference") for s in job["shots"]):
            # IP-Adapter Plus (Apache 2.0): conditions generation on a reference image of the character
            _pipe.load_ip_adapter("h94/IP-Adapter", subfolder="sdxl_models", weight_name="ip-adapter-plus_sdxl_vit-h.safetensors", image_encoder_folder="models/image_encoder")
            _pipe.image_encoder.to(DTYPE)
        print(f"model loaded in {time.time() - t:.1f}s", flush=True)
    return _pipe

def generate(shot, seed):
    d = job["defaults"]
    g = torch.Generator("cpu").manual_seed(seed)
    extra = {}
    p = pipe()
    if job["shots"] and any(s.get("ip_reference") for s in job["shots"]):
        ref = shot.get("ip_reference")
        p.set_ip_adapter_scale(shot.get("ip_scale", 0.6) if ref else 0.0)
        extra["ip_adapter_image"] = Image.open(ref or job["shots"][0]["ip_reference"]).convert("RGB")
    trigger = job["model"].get("lora_trigger", "lotus_fc") + ", " if job["model"].get("lora") and shot.get("identity") else ""
    prompt, neg = d["quality"] + ", " + trigger + shot["prompt"], shot.get("negative", d["negative"])
    for name, text in (("prompt", prompt), ("negative", neg)):  # CLIP reads 77 tokens; the rest is silently dropped
        ids = p.tokenizer(text)["input_ids"]
        if len(ids) > 77:
            print(f"WARNING {shot['id']}: {name} is {len(ids)} tokens; ignored: {p.tokenizer.decode(ids[76:-1])}", flush=True)
    with torch.inference_mode():
        return p(**extra, prompt=prompt, negative_prompt=neg,
                      width=shot.get("width", d["width"]), height=shot.get("height", d["height"]),
                      num_inference_steps=shot.get("steps", d["steps"]), guidance_scale=d["cfg"], generator=g).images[0]

_canon_obj = None
def _canon():
    global _canon_obj
    if _canon_obj is None:
        import identity
        _canon_obj = identity.load_canon(job["canon"])
    return _canon_obj

manifest = {"job": JOB.name, "model": job["model"], "shots": []}
for shot in job["shots"]:
    rec = {"id": shot["id"], "rounds": []}
    best = None
    seed0 = int(hashlib.sha1(shot["id"].encode()).hexdigest()[:6], 16)
    for rnd in range(job["defaults"]["max_rounds"]):
        for k in range(shot.get("candidates", job["defaults"]["candidates"])):
            seed = seed0 + rnd * 100 + k
            path = OUT / f"{shot['id']}-r{rnd}-s{seed}.png"
            t = time.time()
            if path.exists():  # resume: reuse a candidate rendered by an earlier run
                gen_s = None
            else:
                generate(shot, seed).save(path)
                gen_s = time.time() - t
            ref = shot.get("reference")
            score = assess(path, shot.get("require", []), ref, heads=shot.get("heads", 1), must=shot.get("must", ()))
            if shot.get("identity") and job.get("canon"):
                # strict identity gates: any failed canon feature rejects the render, whatever its total
                import identity
                idr = identity.check(_canon(), path, shot["identity"].get("frame", "full"), shot["identity"].get("lantern", True))
                score["identity"] = {k: idr[k] for k in ("pass", "failed", "overall_ccip")}
                if not idr["pass"]:
                    score["fails"] = score["fails"] + ["identity: " + f for f in idr["failed"]]
                    score["total"] = 0.0
            score.update(seed=seed, round=rnd, file=path.name, gen_s=gen_s and round(gen_s, 1))
            rec["rounds"].append(score)
            print(json.dumps(score), flush=True)
            if best is None or score["total"] > best["total"]:
                best = score
        bar = shot.get("pass", job["defaults"]["pass"])
        if best["total"] >= bar:
            break
        print(f"{shot['id']}: best {best['total']:.2f} below bar {bar}, regenerating", flush=True)
    if best["total"] < shot.get("pass", job["defaults"]["pass"]):
        best = dict(best, rejected=True)  # nothing passed: keep the record, flag for a person, do not use downstream
    rec["best"] = best
    Image.open(OUT / best["file"]).save(OUT / f"{shot['id']}.png")
    manifest["shots"].append(rec)
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1))
print("done")
