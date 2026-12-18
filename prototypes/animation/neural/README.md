# Neural puppet test: Talking Head Anime 3 on CPU (T-061)

Author: Claude, 2026-12-17/18. This prototype tests whether a neural "talking anime head from one image" model can animate Lotus from `portrait.png` on CPU only. It is the alternative to the layered rig (`../rig/`). Every number below is **Measured** on this container (4 vCPU x86, 15 GB RAM, no GPU, torch 2.15.0+cpu), unless it is labelled **Assumption** or **Reported**.

Outputs (runtime, outside Git):
- `/home/user/anim/neural/protoA-neural.mp4`: the full Prototype A, 15.45 s, 1080×1920, 30 fps, with the narration.
- `/home/user/anim/neural/protoA-neural-excerpt.mp4`: the first 5 s (flat placeholder background, brows still on).
- `/home/user/anim/neural/contact-sheet.png`: the contact sheet I reviewed.
- `/home/user/anim/neural/work/frames_full/layer/`: the character alone as RGBA 1080×1920, per frame, for scene integration.
- `results.json` (this folder): measurements and identity scores.

## 1. Candidates and licences

| Candidate | Code licence | Weights licence | Usable here? |
| --- | --- | --- | --- |
| **Talking Head(?) Anime 3** (pkhungurn/talking-head-anime-3-demo) | MIT ([LICENSE](https://github.com/pkhungurn/talking-head-anime-3-demo/blob/main/LICENSE)) | **CC BY 4.0**: "you can use them for commercial purposes", attribution required ([README](https://github.com/pkhungurn/talking-head-anime-3-demo/blob/main/README.md), and `LICENSE.txt` inside the model zip) | **Yes.** Credit: "Talking Head(?) Anime from a Single Image 3 models by Pramook Khungurn, CC BY 4.0". The README asks for an Nvidia GPU; it runs on CPU (measured below) |
| Talking Head Anime 4 (pkhungurn/talking-head-anime-4-demo) | MIT ([LICENSE](https://github.com/pkhungurn/talking-head-anime-4-demo/blob/main/LICENSE)) | **CC BY-NC 4.0** ([README](https://github.com/pkhungurn/talking-head-anime-4-demo/blob/main/README.md), Licence section) | **No**: non-commercial. It would also need about 30 h of per-character distillation on an RTX A6000 (Reported, same README) |
| LivePortrait (KwaiVGI/LivePortrait) | MIT, but its LICENSE says InsightFace's models are "for non-commercial research purposes only" and must be removed for commercial use ([LICENSE](https://github.com/KwaiVGI/LivePortrait/blob/main/LICENSE)) | MIT on the HF card ([KwaiVGI/LivePortrait](https://huggingface.co/KwaiVGI/LivePortrait)) | **No, as shipped.** Its Animals mode needs X-Pose, whose licence is "for Non-commercial Scientific Research Purposes" ([X-Pose LICENSE.txt](https://github.com/IDEA-Research/X-Pose/blob/master/LICENSE.txt)), so that route is blocked too. The human path would need the detector replaced; it is trained on human faces and driven by a video, not by parameters. Not tested |
| Wav2Lip | | non-commercial | No (research doc) |
| MuseTalk | MIT; weights "available for any purpose, even commercially" (Reported by the research agent from its README) | | Mouth inpainting on real video, GPU, human faces. Not a parameter puppet, so not tested here |
| Hallo, InsightFace-based heads | | InsightFace models non-commercial | No |

Licence research for the wider field: `docs/research/2026-12-17-character-animation.md`.

## 2. What was built

| File | Role |
| --- | --- |
| `prep_input.py` | Segments Lotus (anime segmentation, `imgutils` isnetis) and places her into THA3's input layout: 512×512 RGBA, background alpha 0, chin at (256, 192). The scale comes from landmarks I measured on a pixel grid (visible eye (580, 380), mouth (485, 475), chin (480, 570)), not from the head box: her large hair made the face too small that way. Also writes a 4× canvas (2048 px) in which the portrait sits at its native resolution |
| `tha3_hires.py` | THA3 forward pass on CPU, re-implemented stage by stage. The output is identical to the official `poser.pose()` (max abs diff 0.0, `sanity_check.py`). **Flow transfer:** every THA3 stage is "warp with a predicted grid, then blend predicted colour where a predicted alpha says so". I upsample those grids, alphas and colours and apply them to the 2048 canvas. Line art stays at native sharpness; only pixels the network paints itself (closed eyelid, disocclusions) come from the 512 output |
| `track_to_pose.py` | TRACK.md channels → THA3 parameters (table below) |
| `mouth_overlay.py` | Drawn mouth shapes per Rhubarb viseme, painted into the hi canvas *before* the rotation warp, so THA3 carries the mouth with the head |
| `render.py` | Resumable renderer (stops after a time budget to release `heavy.lock`). Composites over an existing interior plate and writes frames, the character layer and timings |
| `identity_eval.py`, `contact_sheet.py` | Identity gates (studio `identity.py`) on sampled frames; review sheet |
| `tha3_bench.py`, `mouth_probe.py`, `sanity_check.py` | Speed of the four variants, mouth investigation, equivalence check |

### Channel mapping

| Track channel | THA3 parameter | Notes |
| --- | --- | --- |
| visemes (Rhubarb A–H, X, `amt`) | **drawn mouth** (`mouth_overlay.py`), held per key as the lipsync README says | THA3's own vowels do nothing on Lotus (see §4). X and A keep her own closed smile |
| blinks | `eye_wink_left` (THA3 "left" = her left = the visible eye) | fast close (40 % of `dur`), slower open |
| brows raise / raise_one / furrow | **eyelids**: `eye_surprised_left` 0.6×amt / same / `eye_raised_lower_eyelid_left` 0.5×amt | Her brows are under her bangs: THA3's brow morphs painted a ghost brow line across the hair in the excerpt, so brows were moved to the lids for the full render (`BROWS_ON_LIDS`) |
| gaze x, y | `iris_rotation_y` = −x, `iris_rotation_x` = +y | signs measured on extreme poses |
| head yaw, pitch, roll (deg) | `head_y` = −yaw/15, `head_x` = +pitch/15, `neck_z` = −roll/15 | ease-in-out between keys; 1.0 ≈ 15° is an **Assumption** (the extreme poses look like roughly 15°); signs measured |
| breath | `breathing` = 2.5 × the phase level (0–1) | chest and shoulders move, nothing else |
| expression | knowing → `eye_relaxed_left` 0.5 × blend; concerned → lower-lid tension | |
| gesture (lantern lift / shield) | **not possible** | THA3 has no arm or hand parameters |

## 3. Speed and memory (Measured)

THA3 network only (512 px), median of 21 poses, 4 threads (`tha3_bench.py`):

| Variant | s/frame 512 | s/frame 512 + 4× flow transfer | Note |
| --- | --- | --- | --- |
| standard_float | 0.737 | 0.922 | used for the renders |
| separable_float | 0.424 | 0.619 | similar quality on the extremes; the blink is a little smudgier |
| standard_half | 0.377 | 0.545 | **output is NaN on CPU**: unusable |
| separable_half | 1.069 | 0.919 | **NaN on CPU**: unusable |

FULL_RENDER_TABLE

Output resolution and the need to upscale: the network works at 512 px with Lotus's head about 128 px high. Flow transfer brings the warped art back to the portrait's native resolution (head about 590 px high), and the composite scales that by 1.3 to fill 1080 px across: a mild upscale with Lanczos, no super-resolution model needed. Pixels the network paints itself are 4× upsampled from 512 and stay soft: the closed eyelid, and the sclera when the iris moves far.

## 4. Findings from looking at the frames

- **Mouth:** THA3's vowels do not open Lotus's mouth. The mean absolute change in the mouth box at full `mouth_aaa` was 0.28 of 255, and 0.01–0.15 for the other vowels. A bolder mouth line and a 20 % larger face did not help (`mouth_probe.py`, sheet `work/probe/mouth_probe.png`). On the author's sample image the same code opens the mouth normally (`work/sanity/crypko_sheet.png`). Her mouth is a faint broken line, 64×4 px, which is 16×1 px at THA3's scale. So the lip sync is drawn: parametric shapes in her line colour, carried by THA3's warp. They read clearly, but they are bolder and more "cartoon" than her delicate line art.
- **Blink:** works on the visible eye. The closed lid is network-painted, so it is softer than the open eye.
- **Hidden eye:** never appears in any frame I looked at; see the identity table for the detector count.
- **Gaze:** small moves (|x| ≤ 0.63) look right. At 1.0 the iris smears and leaves a blurry sclera patch (`work/sheet_eye.png`).
- **Head:** the track's angles (|yaw| ≤ 5.2°, pitch ≤ 4.2°, |roll| ≤ 1.5°) stay clean. At the parameter extremes (about ±15°): ghost hair outlines, a smeared neck and jaw line at full pitch down, and a halo on the hair edge at full yaw (`work/sheet_head_hi.png`).
- **Brows:** ghost brow line on the bangs (excerpt, frames 8–60), hence the lid remap.
- **No whole-image motion:** the frame and background never move; only her head, eye, mouth and chest deform. Lantern flicker is a light modulation only.
- **Not covered:** the lantern gestures, hair sway as physics (hair moves only with the head warp), and coat motion beyond breathing.

IDENTITY_SECTION

## 6. Scene integration (the rig agent's job): what it would need

- Use `frames_full/layer/f_*.png` (RGBA, 1080×1920, already placed) over the scene. Lotus is placed by `place_character()`: scale 1.3, bottom-aligned, with the portrait's bottom cut 40 px below the frame.
- Her source art is lit for a bright misty exterior. In a dim room she needs relighting: today I apply a flat 0.86 darkening plus green lantern spill. The fringes from the white-background segmentation show as a light rim on the coat collar.
- The lantern does not move (no arm control), so a `lift_lantern` gesture would need a separate lantern layer or the rig.
- A contact shadow or occlusion is needed if she is not cut at the frame bottom.

## 7. Verdict

VERDICT

## Reproduce

```
PY=/home/user/studio/.venv/bin/python; N=prototypes/animation/neural
flock /home/user/studio/heavy.lock $PY $N/prep_input.py /home/user/studio/characters/lotus/portrait.png /home/user/anim/neural/work/input
flock /home/user/studio/heavy.lock $PY $N/render.py --track /home/user/anim/protoA/track.json --input /home/user/anim/neural/work/input --out /home/user/anim/neural/work/frames_full --budget 800   # repeat until done
ffmpeg -framerate 30 -i frames_full/f_%05d.jpg -i /home/user/anim/protoA/audio/narration.wav -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac -shortest /home/user/anim/neural/protoA-neural.mp4
flock /home/user/studio/heavy.lock $PY $N/identity_eval.py /home/user/anim/neural/work/frames_full $N/identity.json
```
Setup: clone the THA3 demo into `/home/user/anim/neural/src/tha3`, unzip the models (835 MB zip, 860 MB unpacked) into `/home/user/anim/neural/models`, symlink each variant into `src/tha3/data/models/`, and make the `matplotlib` imports in `tha3/util.py` and `tha3/nn/editor/editor_07.py` optional (they are used only for debug plots). Downloads in total: 835 MB.
