"""Train the Lotus LoRA on a Modal GPU, inside Modal's free monthly credit (T-039, T-041). Untested on Modal:
the training code itself is smoke-tested on CPU (see README.md); Modal API usage follows Modal's documentation.

One-time owner setup (free; nothing is published):
  pip install modal && modal setup          # opens a browser to sign in to the owner's Modal account
Then, from this folder:
  modal run modal_lotus.py --data ../../../studio/dataset --steps 1500
The LoRA is saved to the Modal volume "factory-lotus" and downloaded to ./lora/ at the end.

Cost guard: one L4 GPU, hard timeout 2 h. L4 is about $0.74 per hour on modal.com/pricing (Verified 2026-12-11),
so the 2-hour worst case is about $1.50 of the $30 monthly free credit. Assumption: a 1500-step run at 1024 px
takes 45-75 min on an L4 (not measured yet).
"""
from pathlib import Path
import modal

app = modal.App("factory-lotus-lora")
vol = modal.Volume.from_name("factory-lotus", create_if_missing=True)
MODEL_URL = "https://huggingface.co/cagliostrolab/animagine-xl-4.0/resolve/main/animagine-xl-4.0-opt.safetensors"
image = (modal.Image.debian_slim(python_version="3.11")
         .pip_install("torch==2.5.1", "diffusers==0.32.2", "transformers==4.47.1", "peft==0.14.0", "accelerate==1.2.1",
                      "safetensors", "pillow", "numpy<2")
         .add_local_file(Path(__file__).parent / "train_lora.py", "/root/train_lora.py"))


@app.function(image=image, gpu="L4", volumes={"/vol": vol}, timeout=2 * 3600)
def train(steps: int = 1500, rank: int = 16, res: int = 1024):
    import subprocess, urllib.request, os
    model = "/vol/models/animagine-xl-4.0-opt.safetensors"
    if not os.path.exists(model):
        os.makedirs("/vol/models", exist_ok=True); urllib.request.urlretrieve(MODEL_URL, model); vol.commit()
    subprocess.run(["python", "/root/train_lora.py", "--model", model, "--data", "/vol/dataset", "--out", "/vol/lora",
                    "--steps", str(steps), "--rank", str(rank), "--res", str(res)], check=True)
    vol.commit()
    return {p: open(f"/vol/lora/{p}", "rb").read() for p in os.listdir("/vol/lora")}


@app.local_entrypoint()
def main(data: str, steps: int = 1500, rank: int = 16, res: int = 1024):
    with vol.batch_upload(force=True) as up:
        up.put_directory(data, "/dataset")
    files = train.remote(steps, rank, res)
    out = Path("lora"); out.mkdir(exist_ok=True)
    for name, blob in files.items(): (out / name).write_bytes(blob)
    print("saved", sorted(files), "to", out.resolve())
