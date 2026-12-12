# GPU worker: Lotus character LoRA (T-039, T-041)

The strongest fix for identity drift (face, hair length, costume detail) is a LoRA trained on Lotus herself. It needs a GPU; this folder makes that a one-command job inside Modal's free monthly credit. Nothing here publishes anything.

| File | What it does | Status |
| --- | --- | --- |
| `train_lora.py` | SDXL UNet attention LoRA on Animagine XL 4.0; caches latents and text embeddings, then frees the VAE and text encoders. Same code on CPU and GPU | CPU smoke test: see below |
| `prep_dataset.py` | Training set from model-sheet renders that passed every identity gate; captions = trigger word `lotus_fc` + tags that should stay controllable (identity tags removed) | Run on the model sheet |
| `modal_lotus.py` | Uploads the dataset to a Modal volume, trains on one L4 (2 h hard timeout), downloads `lora/` | Untested on Modal (needs the owner's account) |

## Owner steps (once, free)

1. Create a Modal account at modal.com (Starter plan: $30 of free compute a month; check during sign-up whether a card is asked for. If it is, stop and decide: T-039).
2. `pip install modal && modal setup` on your computer (opens a browser sign-in).
3. From `prototypes/gpu/`: `modal run modal_lotus.py --data <dataset folder>`.

Worst case per run: 2 h × about $0.74/h (L4, modal.com/pricing, Verified 2026-12-11) ≈ $1.50 of the free credit.

## Using the LoRA

Add to an image job's `model`: `"lora": "path/to/lotus-s1500.safetensors", "lora_scale": 0.8`. `gen.py` loads it and puts the trigger word in front of every identity shot. Then recalibrate the identity gates on fresh renders (the LoRA should let the face and full-body thresholds tighten again).
