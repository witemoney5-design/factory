"""Lotus character LoRA for Animagine XL 4.0 (T-041). Same code on CPU (smoke test) and GPU (Modal, modal_lotus.py).

  python train_lora.py --model animagine-xl-4.0-opt.safetensors --data dataset/ --out lora/ [--steps 1500 --res 1024 --rank 16]

dataset/: image files plus a .txt caption beside each (prep_dataset.py writes them: trigger word + tags that vary,
identity tags removed so the trigger carries her look). UNet attention LoRA only; text encoders frozen.
Latents and text embeddings are computed once, then the VAE and text encoders are freed.
"""
import argparse, json, math, random, time
from pathlib import Path
import torch
import torch.nn.functional as F
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("--model", required=True); ap.add_argument("--config", default="cagliostrolab/animagine-xl-4.0")
ap.add_argument("--data", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--steps", type=int, default=1500); ap.add_argument("--res", type=int, default=1024)
ap.add_argument("--rank", type=int, default=16); ap.add_argument("--lr", type=float, default=1e-4)
ap.add_argument("--save-every", type=int, default=500); ap.add_argument("--seed", type=int, default=7)
a = ap.parse_args()

from diffusers import StableDiffusionXLPipeline, DDPMScheduler
from diffusers.training_utils import cast_training_params
from diffusers.utils import convert_state_dict_to_diffusers
from peft import LoraConfig
from peft.utils import get_peft_model_state_dict

gpu = torch.cuda.is_available()
dev, dtype = ("cuda", torch.float16) if gpu else ("cpu", torch.bfloat16)
torch.manual_seed(a.seed); random.seed(a.seed)
t0 = time.time()
pipe = StableDiffusionXLPipeline.from_single_file(a.model, config=a.config, torch_dtype=dtype).to(dev)
if gpu: pipe.vae.to(torch.float32)  # the SDXL VAE overflows in fp16
sched = DDPMScheduler.from_config(pipe.scheduler.config)
pred = sched.config.prediction_type

# buckets near res*res area, multiples of 64 (portrait, square, landscape)
B = [(round(a.res * r ** 0.5 / 64) * 64, round(a.res / r ** 0.5 / 64) * 64) for r in (832 / 1216, 1.0, 1216 / 832)]

items = []
files = sorted(p for p in Path(a.data).iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))
assert files, "no images in dataset"
with torch.no_grad():
    for f in files:
        im = Image.open(f).convert("RGB"); ar = im.width / im.height
        w, h = min(B, key=lambda b: abs(b[0] / b[1] - ar))
        s = max(w / im.width, h / im.height); im = im.resize((math.ceil(im.width * s), math.ceil(im.height * s)), Image.LANCZOS)
        l, t = (im.width - w) // 2, (im.height - h) // 2; im = im.crop((l, t, l + w, t + h))
        x = torch.from_numpy(__import__("numpy").asarray(im)).permute(2, 0, 1)[None].float().div(127.5).sub(1).to(dev, pipe.vae.dtype)
        lat = pipe.vae.encode(x).latent_dist.sample() * pipe.vae.config.scaling_factor
        cap = f.with_suffix(".txt").read_text().strip() if f.with_suffix(".txt").exists() else "lotus_fc"
        pe, _, pooled, _ = pipe.encode_prompt(cap, device=dev, do_classifier_free_guidance=False)
        ids = torch.tensor([[h, w, 0, 0, h, w]], device=dev, dtype=dtype)
        items.append((lat.to(dtype).cpu(), pe.cpu(), pooled.cpu(), ids.cpu()))
print(f"cached {len(items)} images in {time.time() - t0:.0f}s", flush=True)
unet = pipe.unet
del pipe.vae, pipe.text_encoder, pipe.text_encoder_2
if gpu: torch.cuda.empty_cache()

unet.requires_grad_(False)
unet.add_adapter(LoraConfig(r=a.rank, lora_alpha=a.rank, init_lora_weights="gaussian", target_modules=["to_k", "to_q", "to_v", "to_out.0"]))
cast_training_params(unet, dtype=torch.float32)  # LoRA weights train in fp32, the frozen UNet stays half precision
unet.enable_gradient_checkpointing(); unet.train()
params = [p for p in unet.parameters() if p.requires_grad]
opt = torch.optim.AdamW(params, lr=a.lr, weight_decay=1e-2)
print(f"trainable LoRA parameters: {sum(p.numel() for p in params) / 1e6:.1f} M", flush=True)


def save(tag):
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    sd = convert_state_dict_to_diffusers(get_peft_model_state_dict(unet))
    StableDiffusionXLPipeline.save_lora_weights(out, unet_lora_layers=sd, weight_name=f"lotus-{tag}.safetensors")
    (out / "train.json").write_text(json.dumps({**vars(a), "images": len(items), "device": dev, "last": tag, "seconds": round(time.time() - t0)}, indent=1))


losses = []
for step in range(1, a.steps + 1):
    lat, pe, pooled, ids = (v.to(dev) for v in random.choice(items))
    noise = torch.randn_like(lat)
    ts = torch.randint(0, sched.config.num_train_timesteps, (1,), device=dev)
    noisy = sched.add_noise(lat, noise, ts)
    target = noise if pred == "epsilon" else sched.get_velocity(lat, noise, ts)
    with torch.autocast(dev, dtype=dtype):
        out = unet(noisy, ts, encoder_hidden_states=pe, added_cond_kwargs={"text_embeds": pooled, "time_ids": ids}).sample
    loss = F.mse_loss(out.float(), target.float())
    loss.backward(); torch.nn.utils.clip_grad_norm_(params, 1.0); opt.step(); opt.zero_grad(set_to_none=True)
    losses.append(loss.item())
    if step % 10 == 0 or step == 1 or step == a.steps:
        print(f"step {step}/{a.steps} loss {sum(losses[-10:]) / len(losses[-10:]):.4f} {time.time() - t0:.0f}s", flush=True)
    if step % a.save_every == 0 or step == a.steps: save(f"s{step}")
print("done", flush=True)
