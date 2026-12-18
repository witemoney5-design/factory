# Prototype C: "The City Where Everyone Forgot the Sun" (T-064)

Agent: Claude. Status: prototype v2 (complete cut with sound and all dialogue). A 53.6 s vertical (1080x1920, 30 fps) cinematic episode in which the
city, its resident and its lights carry the story; Lotus is on screen 8.4 s (15.7 %).

- Playable file (outside Git): `/home/user/anim/city/city-proto.mp4`; review sheet `/home/user/anim/city/contact-sheet.jpg`.
- Script, names and voices come from T-063: `prototypes/storyteller/stories/lotus-city-01.json` and
  `universe/data/characters.json` (Oriel, am_michael; the voice in the dark, bm_george). Dialogue used: [dialogue.json](dialogue.json).
- Shot list (cinematic director's version of the story's list, with the changes and why): [shotlist.json](shotlist.json).
  The timeline actually cut is [edl.json](edl.json).

## How it is made (all CPU)

| Stage | Tool | Code |
| --- | --- | --- |
| Plates (8 locations) | studio `gen.py` (Animagine XL 4.0 Opt, SDXL), one candidate each, judged by eye | `jobs/city-plates*.json` |
| Lotus in scene (walk, close-up) | `gen.py` + IP-Adapter on the canon reference, Morrow greatcoat prompt, identity gates | `jobs/city-lotus.json` |
| Oriel in scene (3 renders) | `gen.py`, T-063's character prompt | `jobs/city-oriel.json` |
| Plate prep | Real-ESRGAN animevideov3 (T-060 `rig/upscale.py`) to 1350 px wide overscan; Depth-Anything-V2-Small disparity; bright-warm-blob light detection | `scripts/prep.py` |
| Character layers | anime-seg ISNet matte; background behind the character filled (OpenCV Telea) only for parallax reveal; soft masks for mouth, eyes, head, torso, hair, lantern, coat | `scripts/prep_char.py` |
| Rig variants | masked SDXL inpainting (mouth closed/open/round, eyes closed), pasted back through a feathered mask so the rest is pixel-identical | `scripts/sdxl_edit.py`, `scripts/make_edits.py` |
| Close-up relight | T-060 `rig/relight.py` (night grade + img2img 0.45 + identity gates + iris repair) | `scripts/relight-close.sh` |
| Voices | Lotus: T-059 `lipsync.narrate` (af_heart, exact phone timings) + `lipsync.perform`; Oriel and the voice: kokoro-js (am_michael, bm_george) + Rhubarb + whisper.cpp, then `lipsync.perform` where it accepts the line | `scripts/voice.mjs` |
| Compositor | numpy/OpenCV, linear light, per-layer 2.5D camera with disparity (parallax + occlusion), controllable light sources, moving lantern light, fog, dust, character rig playback, grade | `scripts/cityfx.py`, `scripts/shots.py`, `scripts/render.py` |
| Sound | every SFX, ambience and the music drone synthesised (numpy); sidechain ducking under speech; gain + 4x-oversampled soft limiter iterated to -14 LUFS, then the repo's `pipelines.render.master` (two-pass loudnorm) on the final mp4 | `scripts/sound.py` |
| Cut | ffmpeg trim + concat + mux | `scripts/edit.py`, review sheet `scripts/contact.py` |

The Remotion player (T-060) was not used: the 2.5D lighting model (each lamp a controllable source with its
own falloff on walls, cobbles and fog) is simpler in numpy, and the same rig ideas (mouth sprites from
masked inpainting, soft weight masks, head warp about the neck, breathing, hair lag) are played there. No
composition was registered in `/home/user/lotus-anim`, so nothing in T-060's project changed.

### The lights-out beat
The street plate's own painted light is made controllable: `lit = dark + (plate - dark) * field`, where the
field is a per-pixel share of each source (7 lamps chosen by eye, every detected window; anisotropic falloff so
wet-cobble reflections belong to the lamp above them; each emitter's glass owned by its own source). Lamps die
far to near (sputter: flare, dip, flicker, out), windows follow their stretch of street, the ambient share
falls with the lamps, the fog loses its glow, then black. Depth for the street is analytic (one-point
corridor: inverse depth grows with distance from the vanishing point) because Depth-Anything flattened the walls.

### Walking
A believable walk cycle is not achievable on CPU from one still (no leg animation in the rig, no
image-to-video). The walk shot is staged honestly: cowboy framing (legs out of frame), the camera trucks with
her so the street slides behind her with parallax, a two-step bob and roll, the lantern swings on its handle
and its green light moves on the surroundings, hair and coat lag.

## Measured (this machine)

Hardware: 4 CPUs, 15 GB RAM, no GPU (shared with 2-3 other agents' jobs through `heavy.lock`). Cost: **$0** (CPU
only, local models, no paid services).

| Stage | Measured |
| --- | --- |
| SDXL plates | 217-341 s per 768x1344 image (7 images; 6-image batch 1490 s wall, peak RSS 12.0 GB) |
| Lotus renders (IP-Adapter) | 212-427 s per image (4 candidates, 2 kept) |
| Oriel renders | 432-787 s per image under CPU contention (3 images; model load 308 s) |
| Plate prep (upscale + depth + lights) | 10-52 s per plate |
| Voices | Lotus 7 lines 50.6 s (incl. model load); Oriel + voice 5 lines: load 9.2 s, TTS 6.1 s, Rhubarb 25.9 s, whisper 22.9 s; perform 3-4 s per line |
| Compositor | 0.30-0.82 s per frame per worker (2 niced workers): see `/home/user/anim/city/logs/render.jsonl` |
| Rig variants (masked SDXL inpaint, 4 per character render, 12 + 1 painting edit) | batch A 536.7 s (peak RSS 13.02 GB), B 958.4 s (12.80 GB), C 1215.1 s (12.36 GB, incl. 362 s cold model load after a container restart); 55-360 s per edit depending on CPU contention |
| Close-up relight (T-060 `rig/relight.py`, 1 seed passed the identity gates) | 219.2 s, peak RSS 12.45 GB |
| Compositor, all iterations | see `render.jsonl`: final shots 0.29-0.73 s per frame with 3 workers |
| Cut + mix (`edit.py`) + master | about 2 min |

**Peak RAM (Measured): 13.02 GB** (SDXL inpaint batch). Model work summed from the logged steps: about 2 h
wall (Measured per step, several of them slowed by other agents' jobs). Compositing all iterations: about 40 min.
Total studio time including tuning by eye: several hours spread over 4 sessions (restarts); not a clean single-run number.

## Still weak (honest review against the owner's rejection list)

See the section "Review" at the end.

## What a GPU (image-to-video) would change

Assumption, not measured here: an image-to-video model (for example a Wan/LTX-class model on a 24 GB GPU) could turn the
in-scene stills into real motion: an actual walk cycle with feet on the ground, cloth and hair simulation,
Oriel climbing down the ladder, Lotus raising her lantern, the dust sheet sliding off the painting. SDXL
plates and variants would take seconds instead of 4-13 minutes each, so every shot could get several
candidates and a consistent model sheet with IP-Adapter for Oriel. The lighting and lights-out logic here
would remain useful as a control pass.

## QC (Measured, `pipelines.render.visual_qc` and `pipelines.render.master`)

| Check | v1 | v2 (final) |
| --- | --- | --- |
| whole_frame_bounce | FAIL 0.574 | PASS 0.083 of moving windows |
| slideshow_static | FAIL 83 % static, 22 s hold | FAIL on one rule only: 13 % static (limit 50 %), but one 4.0 s run (limit < 4 s) = the deliberate dark beat 42-46 s (lights out, her green-lit reaction, "We buried it."). Dark frames give residual 2-11 (alive >= 15) even with the swinging lantern light, parallax drift and pulsing seams |
| still_image_cuts | FAIL | PASS (still share 0.068) |
| av_sync | PASS | PASS |
| loudness | FAIL -16.2 LUFS / -0.1 dBTP | PASS -13.8 LUFS / -1.9 dBTP (master: linear mode) |
| static_mouth, Lotus close-up S12 (mouth box 840,935,100,60, segment cut from the final file) | not run | PASS: mouth change in speech 2.36, energy corr 0.38, lip-sync lag -67 ms |

Note on `pipelines.render.master`: with an input whose true peak was -0.3 dBTP it fell back to loudnorm's dynamic
mode and its correction step moved the wrong way (-14.1 to -15.6 LUFS, `ok: false`). Feeding it a mix limited to
-3.5 dBFS (AAC at 320k) lets it use linear gain and it passes. Reported to the owner of T-053, not edited here.

## Review (v2, judged by looking at `/home/user/anim/city/contact-sheet.jpg` and full-size frames)

Against the owner's rejection list:

| Rejection | Status | Notes |
| --- | --- | --- |
| Floating cutouts | mostly avoided | Characters are generated inside their plates (no pasting); only Oriel's/Lotus's own pixels move, the background behind them is filled. Contact shadows are the plates' own. |
| Static mouths | avoided where they speak | Oriel (3 shots) and Lotus (close-up) play inpainted mouth shapes from Rhubarb/T-059 visemes. "small" is a 55 % blend of open and can ghost. Lotus's walk line is VO by design. |
| Whole-image bounce | passes QC | Motion is per layer: parallax camera, fog, ash, lamps, lantern light, head/breath warps. |
| Sliding feet | avoided by staging | No shot shows feet in contact while moving: the walk is cowboy-framed (honest CPU limit). |
| Wrong shadows | partly | Lights-out darkens the plate's own painted light; cast shadows are not re-computed (painted shadows remain baked in). |
| Broken anatomy | none seen | Checked the generated stills; the eyes-closed edits are weak (Lotus's reads as a smudge for 2-3 frames). |
| Identity drift | some, Oriel | Soot marks and collar (fur vs plain) vary between Oriel's 3 renders: `/home/user/anim/city/oriel-model-sheet.jpg`. Lotus walk passes the identity gates; the close-up passed after relight. |
| Slideshow pacing | improved | 17 shots in 53.6 s; v1 failed the slideshow checks; v2 adds faster fog, near ash, flicker, bigger parallax and a living black beat. |

Still weak: the walk shot's background is a snowy, generic street; the gallery dust sheet is a flat white shape;
no arm motion (lantern raise replaced by a dark reaction), brows hidden; Oriel never climbs the ladder.

## Licences (Reported from the model cards unless stated)

All sound (SFX, ambience, drone) is synthesised in `scripts/sound.py`: no third-party audio (Verified: no audio
files are read except our own TTS). Voices: Kokoro-82M (Apache-2.0). Images: Animagine XL 4.0 (CreativeML Open
RAIL++-M), IP-Adapter Plus (Apache-2.0), Real-ESRGAN (BSD-3-Clause), Depth-Anything-V2-Small (Apache-2.0),
anime-seg ISNet (Apache-2.0). Lip sync: Rhubarb (MIT), whisper.cpp (MIT). Characters and plates are original
designs from our prompts.
