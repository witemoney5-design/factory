# Layered 2D rig for Lotus (T-060)

Agent: Claude. Status: prototype. Turns one painted frame into a rig that a Remotion WebGL player
animates from a performance track (`../TRACK.md`). CPU only.

## Pipeline

```
python -m prototypes.animation.rig.build <base.png> --out <rigdir> [--stage prep|variants|assemble|all]
```
(run with `/home/user/studio/.venv/bin/python` from the `factory/` folder; heavy steps take `heavy.lock`,
at most `--budget-min` minutes per hold, and resume where they stopped).

| Stage | What | Code |
| --- | --- | --- |
| base frame | txt2img with the studio pipeline (`studio/gen.py`, IP-Adapter on `portrait.png`); then `relight.py`: night grade + SDXL img2img (strength 0.45) so the room light is painted; all identity gates must pass | `jobs/protoA-base*.json`, `relight.py` |
| prep | head/face/eye boxes (imgutils detectors), character matte (anime-seg), part masks (SAM ViT-B with detector prompts + colour rules), mouth locator, window/candle regions (Qwen3-VL grounding, or a hand-made `work/env.json`), inpainting jobs | `parts.py`, `env.py`, `build.py` |
| variants | masked SDXL inpainting per part (mouth shapes for Rhubarb A-H, rest mouths per mood, eye half/closed, expression eyes+brow); composited back so pixels outside the mask are bit-identical (asserted); each candidate through `studio/identity.py` (frame `upper`) | `variants.py` |
| assemble | pick candidates (identity + measured mouth openness / iris share), Real-ESRGAN anime x4 then Lanczos to 1080x1920, layers `plate` (room), `body`, `head` (RGBA), weight maps `w1..w4`, sprites, `rig.json`, `variants-sheet.jpg` | `build.py`, `upscale.py` |
| review | frames at speech peaks, blink, head turn, gestures, expressions; full frame + face crop | `review.py` |

Manual fallbacks: `<rigdir>/work/overrides.json` (`{"head": {"add": [[polygon]], "sub": [...]}, "mouth_point": [cx, cy, half_width]}`)
and `<rigdir>/work/env.json` (`{"items": [{"label": "window", "box": [x0, y0, x1, y1]}]}`).

## Player

`prototypes/animation/remotion/` mirrors the Remotion source in `/home/user/lotus-anim/src` (composition `ProtoA`).
One fragment shader composites plate -> body -> head, each with its own backward warp driven by the weight maps:
head yaw/pitch as depth parallax, roll about the neck, hair spring lag, jaw drop, brow lift, breathing on the body,
lantern gesture, collar following the head. Sprites (mouth, eyes) are sampled in the head's warped space and
cross-faded (visemes 2 frames). Scene: lantern/candle flicker on the light map, rain inside the window mask,
dust motes as additive points. Nothing ever transforms the whole frame. Render with `--gl=swangle` (SwiftShader).

## Licences of new components

- Real-ESRGAN weights `RealESRGAN_x4plus_anime_6B.pth`, `realesr-animevideov3.pth`: BSD-3-Clause (xinntao/Real-ESRGAN LICENSE, checked 2026-12-17). Verified.
- SAM ViT-B `facebook/sam-vit-base`: Apache-2.0 (model card). Reported.
- Qwen3-VL-2B-Instruct: Apache-2.0 (model card). Reported. Not usable here yet: its processor needs torchvision, which the shared venv lacks.
- Everything else was already in the studio stack (Animagine XL 4.0 Opt: CreativeML Open RAIL++-M; IP-Adapter: Apache-2.0; dghs-imgutils: MIT; anime-seg: Apache-2.0).
