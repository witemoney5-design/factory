# Prototype B: Lotus seated at a table, opening a book (T-062)

Agent: Claude. Status: prototype v1. 20 s, 1080x1920, 30 fps, CPU only. Runtime files live in `/home/user/anim/protoB/` (not in Git).

Line (Kokoro af_heart, mystery profile): "This one came back to me last night. No name on the cover... just my handwriting. I don't remember writing it. So either I'm losing my mind... or someone wants me to think I am. Let's find out which."

## How it is built

| Step | Command (from `factory/`; `P=/home/user/studio/.venv/bin/python`) | Lock |
| --- | --- | --- |
| 1. Voice | `python3 -m prototypes.animation.lipsync.narrate --plan prototypes/animation/protoB/delivery.json --out /home/user/anim/protoB/audio` | no |
| 2. Track | `python3 -m prototypes.animation.lipsync.perform <narration.wav> --text "..." --genre mystery --out /home/user/anim/protoB/track.json` | no |
| 3. Layout | `$P -m prototypes.animation.protoB.compose guide /home/user/anim/protoA/relight/protoA-relit.png /home/user/anim/protoB/compose` | no |
| 4. Seated frame | `$P -m prototypes.animation.protoB.compose inpaint /home/user/anim/protoB/compose --seeds 21,22 --strength 0.8` | yes |
| 5. Seam + clean plate | `$P -m prototypes.animation.protoB.compose fix prototypes/animation/protoB/jobs/fix.json <chosen.png> /home/user/anim/protoB/fix` | yes |
| 6. Face rig | `$P -m prototypes.animation.protoB.rigb <clean.png> --out /home/user/anim/protoB/rig` | yes |
| 7. Geometry + layers | `$P -m prototypes.animation.protoB.annot <rig>` then `$P -m prototypes.animation.protoB.layers <rig> --orig <frame with arm>` | yes (ESRGAN) |
| 8. Direction | `python3 -m prototypes.animation.protoB.scene <rig> <track.json> --out-track /home/user/anim/protoB/track-b.json` | no |
| 9. Render | in `/home/user/lotus-anim`: `npx remotion render ProtoB <out.mp4> --gl=swangle` | no |
| 10. Mix + master | `prototypes/animation/protoB/master.sh <render.mp4> <narration.wav> mix.mp4` (quiet rain bed), then `python3 -m pipelines.render.master mix.mp4 protoB.mp4` (-14 LUFS) | no |
| 11. Review | `python3 -m prototypes.animation.protoB.review protoB.mp4 <rig> review.jpg` | no |
| 12. QC | `python3 -m pipelines.render.visual_qc protoB.mp4 --mouth-box 478,523,226,180 --face-box 370,281,440,431 --char-box 130,60,870,1700 --track track-b.json` | no |

The run scripts used for the delivery (`run-*.sh`) and the measured times (`measure.jsonl`) are in `/home/user/anim/protoB/`.

### Why the frame is composed, not generated whole

Free txt2img of "sitting at a table" gave a side view with drifted eye colour (1 candidate, iris gate failed; Measured). So the approved Prototype A frame is kept bit-identical above the chest, and only the lower part is repainted from a drawn layout (table, chair, forearm, book, lantern) by masked SDXL inpainting (`compose.py`). The face is untouched, so Prototype A's inpainted mouth shapes and eye states are reused unchanged (`rigb.py`); no new face inpainting was needed. Every repainted frame passed the identity gates (`identity.py`, frame `upper`).

### Layers (back to front)

`plate` (room) → `chair` → `body` (breathing) → `head` (face sprites, gaze, blinks, head turn) → `table` (table, tome, lantern, book block, contact shadows) → `pages` → cover shadow → `cover` (3D hinge) → arm shadow → `arm` (forearm and hand) → light (lantern flicker and glow) → dust.

- The book is a separate object: its cover is a textured rectangle turned about the spine in book space and projected with a homography per frame (`scene.py`). The pages and the inside of the cover are drawn procedurally (`layers.py`); they never exist in the base frame.
- The forearm and hand are one rigid part cut from the frame and turned (with a little foreshortening scale) about a fixed elbow. The elbow disc stays in the static frame and is also the top of the arm part, so the joint has no seam. A copy of the table texture fills the table under the arm (`fix.json` "clean" job, then a wood patch).
- The arm, the cover and the book cast soft shadows that move with them. The camera push-in (3%) is the only transform shared by all layers.
- `scene.py` also directs the track: gaze down to the book (with the lowered-lid sprite and chin down) and back up to the camera, an extra blink on the look-up, and expressions per line.

## Measured (2026-12-18, shared 4-CPU machine)

| Step | Wall | Peak RSS |
| --- | --- | --- |
| voice + track | 12 s + 16 s | 1.3 GB |
| seated frame, 2 inpaint candidates (SDXL, 1024) | 445 s | 13.3 GB |
| seam + clean plate (2 inpaints) | 692 s | 12.8 GB |
| face rig assemble (anime-seg, Real-ESRGAN) | 148 s | 3.5 GB |
| scene layers (Real-ESRGAN of the arm frame) | 106 s | 3.5 GB |
| Remotion render, 600 frames, SwiftShader | 194–317 s | 0.6 GB |
| mix + master | 13 s | 0.1 GB |

Lock waits behind the City episode are not included. Visual QC v5: whole-frame bounce, slideshow, static mouth, floating and loudness (-13.8 LUFS, -3.5 dBTP) pass; `av_sync` fails at +67 ms (limit +45). The estimator gave +67 ms for viseme leads of 0, 67 and 133 ms alike (three renders), so it does not track the viseme timing on this video; the track keeps the Prototype A calibration (unresolved). The floating check is not meaningful here (no feet in frame); contact was checked by eye.

## Known limits (v1)

- The hand is one rigid part: the curled fist lifts the cover; fingers do not open.
- The cover is edge-on for about two frames near 90 degrees (the hinge axis points at the camera).
- The wood under the arm is a copied patch; a lighter wedge shows left of the forearm when it turns.
- The face rig is Prototype A's (same frame above the chest): same head angle and expressions.

## Player

`RigPlayerB.tsx` and `shadersB.ts` in `prototypes/animation/remotion/src/rig/` (mirror of `/home/user/lotus-anim/src`), composition `ProtoB`. Pass 1 is the Prototype A shader rendered into a texture, with the chair layer added. Pass 2 composites the scene layers through per-frame inverse transforms from `scene.json`.

## Licences

Nothing new. Animagine XL 4.0 (CreativeML Open RAIL++-M), IP-Adapter (Apache-2.0), anime-seg (Apache-2.0), Real-ESRGAN (BSD-3-Clause), Kokoro (Apache-2.0), Rhubarb (MIT) and Remotion are already recorded in `../rig/README.md` and `../lipsync/README.md`. The rain bed is generated noise (ffmpeg `anoisesrc`).
