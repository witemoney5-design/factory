# True story 01: "The Christmas Truce, 1914" (T-069)

Agent: Claude. The first true-story video under AGENTS.md section 1, "True stories first".

- Playable file (outside Git): `/home/user/anim/truth/1914-christmas-truce.mp4`; review sheet
  `/home/user/anim/truth/contact-sheet.jpg`.
- Script: `rsc_scripts` version 2 of `1914-christmas-truce` (`data/research/pilot/1914-christmas-truce.json`), narrated
  **verbatim**. [narration-plan.json](narration-plan.json) only splits it at sentence ends and before each quote; no word
  is added, cut or changed. Timeline: [edl.json](edl.json) (written by `scripts/edit.py`).
- Nothing is uploaded or published. Cost: $0 (CPU only, local models).

## What is on screen

| Shot | Time | Picture | Kind |
| --- | --- | --- | --- |
| S01 | 0.0-2.7 | candles come alight one by one along the German parapet | AI recreation |
| S02 | 2.7-5.1 | one candle on a frozen sandbag, snow | AI recreation |
| S03 | 5.1-9.1 | **Lotus** in a British trench at night, lantern low (speaks the setting lines) | AI (Lotus) |
| S04 | 9.1-13.2 | the parapet line, tilt down from the frosty sky | AI recreation |
| S05 | 13.2-17.3 | a soldier wades out along a flooded trench, breath vapour | AI recreation |
| S06 | 17.3-20.6 | soldiers meeting between the wire, push in toward the handshake, breath | AI recreation |
| S07 | 20.6-23.6 | the same soldiers standing together (no button close-up: both button plates failed) | AI recreation |
| S08 | 23.6-27.0 | **the real photograph**: frontispiece of *Bullets & Billets*, "Photograph of the Author. St. Yvon, Christmas Day, 1914"; gentle push-in | archival |
| S08b | 27.0-30.8 | close on the handshake (under the first quote) | AI recreation |
| S09 | 30.8-34.3 | a ball in the mud, kept soft (the generated ball is oval) | AI recreation |
| S10 | 34.3-38.7 | the meeting far off in drifting fog ("historians still debate") | AI recreation |
| S11 | 38.7-44.0 | another sector: fires, shell flashes, a flare | AI recreation |
| S12 | 44.0-49.3 | the same parapet at dawn, candles burnt out | AI recreation |
| S13 | 49.3-55.0 | **Lotus** alone in no-man's-land at dawn, lantern dimming (speaks the last quote) | AI (Lotus) |
| S14 | 55.0-57.5 | end card "Sources in description." | text |

Burned in (Inter, SIL OFL 1.1): word-timed captions of the exact script; the label "AI recreation" (top left) on
every generated shot; "Bruce Bairnsfather, Bullets & Billets (1916)" during both quotes; "Bruce Bairnsfather,
St. Yvon, Christmas Day 1914 (archival)" under the photograph; the end card. Generated images are never labelled
archival; the archival photograph is resized only (Lanczos), never enhanced, coloured or regenerated.

## How it is made (reuses the T-064 City toolchain)

| Stage | Tool | Code |
| --- | --- | --- |
| Recreation plates | studio `gen.py`, Animagine XL 4.0 Opt (SDXL), one candidate each, judged by eye; retakes where the first was wrong | `jobs/truth-plates-*.json` |
| Lotus (2 shots) | `gen.py` + IP-Adapter on the canon portrait, identity gates | `jobs/truth-lotus.json` |
| Rig | masked SDXL inpainting for mouth shapes (closed-eye edits failed, removed); soft masks; City rig player | City `scripts/make_edits.py`, `sdxl_edit.py`, `prep_char.py` |
| Narration | Kokoro-82M af_heart (locked) per chunk, Rhubarb visemes, whisper.cpp word times | City `scripts/voice.mjs` |
| Compositor | City `cityfx.py`: depth parallax camera, candle/fire light sources with flicker, fog; new: snow, breath vapour, candles lighting in sequence, shell flashes, lantern dimming | `scripts/tfx.py`, `scripts/tshots.py`, `scripts/trender.py` |
| Sound | all synthesised: wind, "Stille Nacht" melody (Gruber 1818, public domain) hummed by a synthetic choir far away, boots in mud, distant guns; ducking | `scripts/sound.py` |
| Cut + text | ffmpeg concat, PIL text pass, mux | `scripts/edit.py` |
| Master, QC | `pipelines.render.master`, `pipelines.render.visual_qc` | |
| Package | `pipelines.research.delivery.package_spec` + `pipelines.growth.packaging.build` | `scripts/package.py` |

Why not T-059's `lipsync.narrate`: its duration helper stops with a phoneme/token mismatch on the word "buttons"
(Measured: `token/phoneme count mismatch`, reproducible with `--text "buttons"`). The City `voice.mjs` path
(kokoro-js, same voice) was used instead. Reported to T-059's owner here, not edited.

## Results (Measured, 2026-12-18)

- Video: 1080x1920, 30 fps, 57.5 s; Lotus on screen 9.7 s = 16.9 %. Narration ends at 54.9 s.
- Master (`pipelines.render.master`): -14.0 LUFS integrated, -3.5 dBTP, linear mode, ok.
- `visual_qc`, full file: **ok** (static share 0.121, longest hold 3.0 s, median residual 21.9; bounce 0.017; still-image
  share 0.059; A/V sync ok; no black segment). Lotus segments cut out and checked with a mouth box: S03 ok
  (mouth energy corr 0.31, lag -33 ms), S13 ok (corr 0.61, lag -67 ms). Logs: `/home/user/anim/truth/logs/qc-*.json`.
- The first cut failed `slideshow_static` (0.59 static, an 11 s hold), `whole_frame_bounce` and `still_image_cuts`:
  camera moves alone read as a still. Fixed with nearer, larger snowflakes (26 near flakes, less blur) and more snow
  on the quiet shots; the end card was lifted from black to night blue (a 2.5 s black segment).
- Packages (`scripts/package.py`): youtube_shorts, tiktok, instagram_reels, version 1, all "ready to publish"; metadata
  carries `sources`, `verification_report` (`python3 -m pipelines.research report 1914-christmas-truce`) and
  `media_licences` (every asset with `ai_generated`); the description says "Contains AI-generated recreations."
- Model time under `flock /home/user/studio/heavy.lock` (lock released between batches): plates a 1162 s, b 940 s,
  c1 621 s, c2 571 s; Lotus 947 s; rig edits 433 + 141 + 234 + 160 s; total about 87 min. Peak RSS 13.3 GB. Voice
  98 s. Compositor 0.15-0.45 s per frame; edit 99 s. Cost $0. Log: `/home/user/anim/truth/logs/measure.jsonl`.

## Packaging notes (bugs in `pipelines/growth`, not edited)

- The clickbait check matches `#1` as a substring, so the dossier's source "Project Gutenberg eBook #11232" fails every
  description. `package.py` writes "eBook 11232".
- The dossier lists Bullets & Billets twice (S2767, S2772, same URL); `package.py` keeps one line per URL, and drops
  "Christmas 1914" from the chapter note, because source titles alone reached the 5-per-caption keyword cap on
  TikTok and Reels.
- The automatic cover is taken at 51.75 s and shows the burned-in caption and source line under the title.

## Licences

Archival photograph: Bruce Bairnsfather, frontispiece of *Bullets & Billets* (1916), Project Gutenberg eBook 11232,
image `img13.jpg`; public domain in the US (published 1916); Gutenberg marks it "Public domain in the USA." and asks
readers outside the US to check local law (Verified on the Gutenberg page). Everything else is generated or
synthesised: see `ASSETS` in [scripts/package.py](scripts/package.py).

## Weak points

- Plates lean to fantasy (starry skies, deep snow, alpine trees on the parapet); period detail of the uniforms is
  approximate; one plate (meet2) carries four shots; the ball is oval; no dawn plate (the night parapet is regraded).
- Lotus: both picks fail the automatic iris-colour gate (green share below 0.05) although the eyes read green; the
  closed-eye edits failed, so she does not blink; mouths are small (S03 lip-sync correlation 0.31 is near the limit).
- The archival photograph is a static print, so it is kept to 3.4 s and the quote plays over S08b.
- `lipsync.narrate` (T-059) could not be used (see above).

## v2 (after review, 2026-12-18)

File `/home/user/anim/truth/1914-christmas-truce-v2.mp4`, sheet `/home/user/anim/truth/contact-sheet-v2.jpg`.
Narration, captions, timing and labels unchanged; only S03, S06, S07, S08b, S09 and S10 re-rendered.

- **S09 ball:** v1 was an oval American football. New plate `ball3` (jobs/truth-v2-ball.json, 3 candidates);
  [scripts/ball_check.py](scripts/ball_check.py) fits an ellipse to the ball mask and rejects minor/major < 0.85:
  v1 ball 0.44 (rejected), pick 0.97.
- **Meeting shots:** v1 reused one plate (meet2, a fedora and long coat) four times. Round 1 (meetA, meetB) and
  round 2 (meetC, meetD), 2 candidates each: most rejected (caps read Soviet, a raised-arm pose, handcuff-like cuffs,
  a gift box, figures in furs and beanies, no button drawn). Used: `meet4g` (S06, S07: two framings; t-meet4 with
  [scripts/field_grey.py](scripts/field_grey.py), left khaki, right field grey), `hands4` (S08b) and `crowd3` (S10, a
  German in field grey and round cap in fog). Picks and reasons: `/home/user/anim/truth/gen/truth-v2-*/pick.json`.
- **Lotus S03:** [scripts/retouch_lotus.py](scripts/retouch_lotus.py) brings the pale iris to the canon portrait's green
  (Measured: hue about 128, saturation 0.27-0.42) and paints out a white glint under the fringe; nothing shows under
  her hair. Identity gates (studio identity.py, upper frame): pass on the retouched pick (iris green 0.77), the rig
  colour (0.77) and a rendered frame (0.75); v1 pick 0.0. [scripts/mouth_contrast.py](scripts/mouth_contrast.py)
  deepens her open mouth shapes (lip-sync QC was borderline).
- **Cover:** package.py writes the cut's text intervals as FACTORY_HOME/renders/<id>/render.json, so the thumbnail
  picker skips frames with captions; cover at 5.37 s (S03), no caption.
- **Results (Measured):** master -14.0 LUFS, -3.5 dBTP. visual_qc full file ok (static 0.138, longest hold 3.0 s,
  bounce 0.017). S03 with mouth box ok (excess 0.106, corr 0.34, limit 0.10/0.30); S13 ok (0.59, 0.61). Packages
  version 2: youtube_shorts, tiktok, instagram_reels "ready to publish".
- **Model time v2:** ball 580 s; meeting rounds 3723 s (4 batches, 62 min); total about 72 min, peak RSS 13.2 GB.
- **Still weak:** S06 and S07 share a plate; faces in the meeting plates are soft and young; no button is drawn
  (only a cuff button, framed out); the ball is large and sits in snow, not mud; S03 lip sync passes by a small margin;
  Lotus S13 (dawn) still fails the automatic iris gate (0.0), and it was not in this review's scope.
