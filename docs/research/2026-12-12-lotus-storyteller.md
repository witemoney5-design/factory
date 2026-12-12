# Lotus, multi-genre storyteller: engine, identity gates and learning loop (T-045)

Owner direction, 2026-12-12: Lotus is FACTORY's official storyteller across nine genres. She is a persistent virtual creator with her own universe; her face, hair length, eyes, coat, green accents and lantern never change; environments must not contaminate her identity; she appears inside the worlds she narrates; inconsistent renders are rejected and regenerated; stories have strong hooks, progression, endings and recurring lore, as standalones and as series; analytics drive learning once available; CPU first, GPU optional.

Labels: **Measured** (run here), **Verified** (primary source), **Reported** (secondary source), **Assumption**.

## 1. What was built

| Part | Where | Status |
| --- | --- | --- |
| Lotus canon: prompt, 12 identity gates, personality, voice spec, lantern moods, 10 expressions, 10 gestures, 4 presence modes | `prototypes/storyteller/canon/lotus.json` | Built |
| Universe (the Lantern Archive): Stillhouse, embers and ember count, the moth, the Hush, her covered eye | `lore/universe.json` | Built |
| Nine genre modules, each with its own structures, hooks, endings, pacing, camera, light and grade, atmosphere, sound, Lotus's delivery and reactions, environment library and writing rules | `genres/*.json` | Built |
| Nine original stories (one per genre) and *Embers* Episode 1 with a two-episode outline | `stories/*.json` | Written; all pass the linter |
| Story compiler and linter | `compile.py` | Built; Measured below |
| Strict identity verifier | `prototypes/studio/identity.py`, wired into `gen.py` | Built; Measured below |
| Face-only expression inpainting | `prototypes/studio/expressions.py` | Built; Measured below |
| Cut-out and lantern finder | `prototypes/studio/cutout.py` | Built |
| Episode build (narration, timeline, sound) and renderer | `remotion-lab/scripts/lotus-build.mjs`, `src/story/LotusEpisode.tsx` | Built; Measured below |
| Genre sound library (12 beds, 10 effects, all synthesised) | `remotion-lab/scripts/lib/genre-sfx.mjs` | Built |
| Analytics and learning loop | `storyteller/analytics.py` | Built; tested on synthetic data only |

## 2. Genres

| Genre | Structures | Pace (wpm, shot length) | Look | Sound bed | Lotus |
| --- | --- | --- | --- | --- | --- |
| Horror and paranormal | cold-open twist, slow burn, series | 138, 2.2–5.5 s | desaturated, single practical light, heavy vignette | drone, rain; silence before the twist | sees danger first; afraid, never panicked |
| Science fiction | mystery box, what-if, twist, series | 150, 2.5–6 s | cool panels, hard rim, scale shots first | hum, pad | quiet wonder |
| Dark fantasy | quest, myth retelling, twist, series | 140, 2.5–6.5 s | moonlight and firelight, god rays | choir pad, wind | solemn; her lantern is the only safe light |
| Mystery and suspense | mystery box, twist, series | 155, 2–4.5 s | noir window light, detail shots carry clues | clock, pad | spots the clue before she names it |
| Emotional | emotional arc, slow burn | 128, 3–7 s | golden hour, soft bloom | piano pad, room tone | a respectful witness |
| History and mythology | myth retelling, mystery box | 148, 2.5–6 s | period light, epic wides | wind, drums | time traveller, awed by people |
| Philosophical and hypothetical | what-if, emotional arc | 145, 3–7 s | surreal, minimal, negative space | air pad | thinks aloud with the viewer, gives no answer |
| Comedy and adventure | comic escalation, quest | 168, 1.5–4 s | bright, saturated | pluck loop | deadpan calm in chaos |
| Original episodic series | series episode | 145, 2.2–5.5 s | inherits the home genre | drone, pad | personally involved (the Hush) |

Each module also lists the hook and ending types allowed, camera moves, transitions, lantern colours, atmosphere, five environments and four or five writing rules (for example, mystery: every clue is on screen before the reveal; history: sources required, no invented quotes; comedy: never punch down).

## 3. Story linter (Measured)

The first run of `compile.py --all` failed all nine stories, for real reasons: six hooks were too slow for their genre (first sentence 4.3–6.0 s against limits of 3.0–4.5 s), several beats used gestures or camera moves their genre does not allow, and the emotional story had Lotus in the world in only 17% of beats (minimum 25%). After rewriting the hooks and adding a neutral "hold" gesture to every genre, all nine pass. Estimated lengths are 40–74 s.

Unique assets the nine stories need: 51 background plates and 19 Lotus body poses (gesture × framing); expressions are face-inpainted on top of the body poses, not generated as new images.

## 4. Identity: gates instead of one score (Measured)

The owner's rule: a high overall similarity must not override an individual mismatch. The old check (one CCIP distance below 0.178) is replaced by gates; a render passes only if **every** gate that applies to its framing passes:

| Gate | Method |
| --- | --- |
| female, hair colour, hair over one eye, green streak, eye colour, lantern | WD14 tagger, thresholds relative to the approved reference |
| hair length | geometric: dark-pixel share beside the shoulders (the tagger calls the reference itself "long hair" at 0.85, so the tag cannot measure length) |
| coat, coat colour, green accents | tagger plus colour measured on the segmented character only |
| no contamination | the white coat must stay neutral (mean saturation of bright character pixels ≤ 0.30) |
| face | CCIP distance between head crops (threshold calibrated on her images) |
| overall | full-image CCIP ≤ 0.178 (kept, but it can only reject, never rescue) |

**Calibration set** (13 images, labels from Claude's visual review): five true Lotus images (the reference, the approved portrait, three edits of the reference) and eight wrong ones (the drifted hallway and sheet renders, two look-alike Lantern Keeper takes, two Archivists, two Hosts).

| Result | Value |
| --- | --- |
| Head-crop CCIP alone | not separable: the closest look-alike (0.040) is nearer than a real portrait (0.072). Threshold set to keep every true Lotus (0.090); other gates must reject look-alikes |
| Old single-score check | would have passed **all 8** wrong images (overall CCIP 0.039–0.172, all under 0.178) |
| New gates | **13 of 13** correct; each wrong image is rejected by named gates (for example the sheet: hair length 0.166 > 0.11 and face 0.114 > 0.090; the look-alike keeper: not female) |
| Scene-light contamination (reference tinted red, blue or amber) | 12% tint passes, 35% tint fails (coat colour, green accents, coat tinted). That defines the compositor's lighting budget: scene light on Lotus is capped at 12% |

**Gates v2 (after the first pose round).** The demo's first poses showed three problems: the coat tag is unreliable for chest-up framing, faces in chest-up shots were compared with a full-body reference, and the tagger missed hair clips. Changes: a coat-colour gate for chest-up frames; the face is compared with a reference of the same framing (the full reference for full and knee-up shots, the approved portrait for chest-up, limit 0.045); "hair ornament, hairclip" were added to the negative prompt.

| Test (labels from Claude's visual review) | Result |
| --- | --- |
| 26 labelled images (the 13 above + 13 sci-fi pose candidates) | 10 true pass, 0 false pass, 14 true reject, 2 false reject (both from an older prompt) |
| Held-out: 3 fresh full-body lantern-holding renders, all judged on-model | **3 false rejects**, 0 false passes (face 0.101 and 0.115 against 0.090; coat tag 0.31; accent share 0.0089) |

After the held-out round the thresholds were loosened: full-body face 0.12, accent share 0.006, coat tag 0.2. **These values were tuned on the held-out images, so those images no longer count as a clean test;** a fresh held-out set is needed. The gates are deliberately strict: a false reject costs one more CPU render, a false pass puts an off-model Lotus in a video. Before gates v2, 1 of 15 pose candidates passed.

**Iris colour gate (added after the expression sheet).** The "green eyes" tag gate does not run on full-body frames, where the eyes are too small for the tagger, so a full-body expression had no eye check at all. New measured gate for every framing: find the head, scale it to 512 px, detect the eyes, and take the share of green hue among the coloured pixels in the visible eye. The reference scores 0.928, the five true-Lotus calibration images 0.84–0.99, the expression variants and on-model poses 0.335–0.76, and the one teal-grey-eyed pose (the chest-up "offer" pose the demo used) 0.005. Minimum set to 0.2. The wrong designs in the calibration set also have green eyes (0.27–0.92), so this gate catches eye-colour drift only; the other gates catch look-alikes. A correction from the same review: on a downscaled contact sheet Claude read the "afraid" expression as lavender-eyed, but at full resolution the eye is green (0.684), so it was not a false pass.

Limits: 13 images is a small calibration set; the hair-length gate is a heuristic (a raised dark glove beside the shoulder may trigger it), and its threshold must be recalibrated on the model sheet (T-041). A vision-language judge (T-044) is the planned second opinion.

## 5. Lotus inside the worlds (CPU path)

- **Body poses** are generated on a white background, with IP-Adapter conditioned on a cut-out of the reference on white. Measured: with the original reference, the reference's rocky background bled into a "white background" pose. Poses must pass every gate.
- **Expressions** are painted only inside a face ellipse at strength 0.55. Hair over her eye, coat, lantern and colours stay pixel-identical; each variant is re-checked.
- **Compositing** places the cut-out in the generated plate by presence mode (in the world, witness, narrate) with camera parallax, a contact shadow, breathing and sway, a lantern glow in the mood colour, and scene tint capped at 12%. Weather and particles render behind her only.
- **GPU path (optional, T-039/T-042)**: integrated in-scene generation and Wan 2.2 image-to-video for real movement; the same gates check sampled frames.

## 6. Analytics and learning (built; no data yet)

`analytics.py` links each published video to its story tags (genre, structure, hook type, ending type, visual style, format) and scores it: 0.5 × average percentage viewed + 0.3 × retention at 3 s + 0.2 × engagement rate (scaled; weights editable). Per dimension it keeps a Bayesian estimate (Normal–Normal, prior = channel mean worth three videos) and marks arms with fewer than three videos as untrusted. `plan N` reserves 30% of slots for the least-tested genres, so Lotus stays multi-genre, and fills the rest by Thompson sampling within what each genre module allows. With fewer than six videos it only rotates genres and makes no claims.

Inputs: YouTube Studio CSV exports (works now, manual) or the YouTube Analytics API v2 (`views, averageViewDuration, averageViewPercentage, likes, comments, shares, subscribersGained`; retention via `elapsedVideoTimeRatio` / `audienceWatchRatio`; metric names as Reported in Google's documentation; needs the owner's read-only OAuth, T-046; untested here).

Test (synthetic, Measured): 24 fake videos with a planted effect (mystery +0.20 viewed share). The report ranked mystery first and the plan exploited it while keeping three exploration slots. These are fixtures, not results. **No audience numbers exist yet; none are claimed.**

## 7. Demo: *The Probe That Answered First* (science fiction)

A 51.2 s vertical short (1080×1920, 30 fps, 13 shots, 27 MB) compiled from `stories/scifi-01-tern.json` and rendered end to end on this CPU-only host. It is private and has not been published.

| Stage | Measured |
| --- | --- |
| Background plates | 6 generated, all passed QA on the first pass (scores 0.76–0.88; about 195–225 s each). The workbench plate was regenerated once after the genre style forced a "space station" into a home workshop; the style was fixed in the genre module |
| Lotus body poses | 5 needed. Final picks: listen/full 0.959, point/upper 0.938, raise/upper 0.95, hold/full 0.862, offer/upper 0.843. Before gates v2, 1 of 15 candidates passed; the "offer" pose was replaced after the iris gate rejected its teal-grey eye |
| Expressions (face-only inpaint) | 4 in the episode (curious ×2, awed, knowing), each passed on the first try, about 131–142 s each. On the rejected point pose, two attempts correctly failed (face 0.121 and 0.132) |
| Expression sheet on the reference | 8 of 8 passed on the first try (curious, awed, concerned, knowing, afraid, sad, laughing, determined; 140–153 s each). By eye, awed, laughing, concerned and sad read clearly; curious and determined are subtle |
| Voice | Kokoro bf_emma (provisional, T-031), local, free |
| Sound | genre bed and effects synthesised with FFmpeg; the bed ducks into silence before the twist |
| Fallbacks in the final build | one: the "offer" shot uses the body pose's calm face, which is its intended expression |

![Expression sheet](assets/lotus-expressions.jpg)

![Frames from the demo, one per shot](assets/lotus-scifi-demo-frames.jpg)

**Defects found by reviewing frames, and fixes.** First render: in the witness shot Lotus floated, chest-up poses showed the image's flat top edge, she was doll-sized on the workbench, and the ember text crossed her neck. Second render: chest-up poses ended in a hard edge above the bottom of the frame, and she faded out and back in when one beat was split into two shots. All of these are fixed in `LotusEpisode.tsx`: she is anchored to the frame edges, the cut edges sit outside the frame, and she fades in only when a beat starts. **Still open:** in the chest-up "point" shots the head is cropped and the frame centres on her torso (the source pose is cropped tight at the head), and in the witness shot her feet do not meet a real floor in the plate, because plates have no floor data. Proper fixes are a composition rule in the pose prompt (headroom) and in-scene generation on GPU (T-042).

**Not verified:** how an audience responds. No retention or engagement numbers exist and none are claimed.

## 8. Second round: voice, three demos, model sheet, GPU preparation (owner: "Do all")

**Voice locked (T-031).** The owner delegated the choice. Claude cannot listen, so it measured the four auditions against the canon spec (warm alto, soft, unhurried) and chose **Heart (af_heart)**: the warmest spectrum (energy share above 3 kHz 0.383 against 0.420–0.461), median pitch 195 Hz, and the kokoro-js package's own grade A (Emma B-, Nicole B-, Isabella C). Nicole is breathy and near-whispered (36% voiced, 18.5 s against 10.4–11.2 s for the same lines). The build now reads the voice from the canon and refuses any other. The owner can still veto this before the first public video.

**A silent prompt bug (Measured).** CLIP reads 77 tokens. The pose negative prompt was 96 tokens long, so "hood, glasses, armor, dress, skirt, red coat, black coat, multiple girls" had never reached the model. The prompts are reordered (identity first), "open coat" and a headroom rule for chest-up poses are added, and `gen.py` now prints a warning naming whatever a prompt loses to the limit.

**Three demos (T-026)**, all private: sci-fi *The Probe That Answered First* (54.6 s), horror *Knocks* (55.9 s) and comedy *The Ghost Café* (38.4 s), with the locked voice. One shared pose library serves all three: 10 poses, 20 renders, 9 passed. The chest-up "point" pose failed 5 rounds, so a passing chest-up pose stands in (chest-up prompts carry no gesture). Plates: 11 new, 13 renders, none rejected. Expressions: 13 of 14 passed (one by re-check, below). By eye the genres look clearly different: horror dark, rainy and lantern-lit; comedy bright and warm; sci-fi cool. Lotus stays the same character in all three.

| Defect found by frame review | Fix |
| --- | --- |
| rain falling inside the bedroom and hallway | weather is dropped on shots whose plate prompt is an interior |
| head cut off in chest-up shots | headroom negative ("head out of frame") for chest-up and knee-up poses |
| Lotus seems to stand on the café counter | open: plates have no floor data (T-042 in-scene generation) |

**Expression variants.** Chest-up variants failed the face gate narrowly (0.048–0.049 against 0.045) although only the face was repainted on a pose that had already passed. New rule: if the face gate is the only failure, the variant's face is compared with its verified pose (on-model variants measured 0.002–0.032 from their pose; limit 0.04). Every other gate is unchanged, so two lighter yellow-green eyes still fail the iris gate.

**Fresh held-out test of the gates: the 34 model-sheet renders** (16 views, labelled by Claude by eye from thumbnails; some gate outcomes had been seen in progress logs):

| | gates pass | gates reject |
| --- | --- | --- |
| on-model (29) | 10 | **19 false rejects** |
| off-model (5) | **1 false pass** (hair ornament, winking eye) | 4 |

The gates are far too strict (66% of good renders rejected, which roughly triples CPU time) and catch some bad renders by chance: the two-girl close-ups failed only on face distance. Causes of the false rejects: chest-up face limit 11, hair-mass heuristic 5, coat tag 3, iris 2. Change made: a new **single-person gate** (exactly one head detected); it now rejects the two-girl renders directly. Thresholds were **not** loosened on this test. These 34 labels are saved as calibration set v3 (`prototypes/studio/calib/labels-v3.json`); the next recalibration should use them, then be tested on new renders. The real fix is the character LoRA, which should make faces consistent enough for the face limit to separate.

**YouTube Analytics (T-046).** `python analytics.py auth client_secret.json` runs a one-time loopback sign-in with PKCE that requests only `yt-analytics.readonly` and stores the refresh token outside the repository (mode 600). `python analytics.py sync` then ingests every linked video and prints the report; with no access or no videos it says so and claims nothing. An offline test with a simulated browser and token endpoint passes: forged state ignored, token stored, refresh works. Not tested against Google: no channel exists yet.

**GPU and LoRA (T-039, T-041).** `prototypes/gpu/`: `prep_dataset.py` builds the training set from gate-passing model-sheet renders, with captions of the trigger word plus the tags that should stay controllable. `train_lora.py` trains an SDXL UNet attention LoRA, the same code on CPU or GPU. `modal_lotus.py` runs it on one L4 inside Modal's free credit: 2 h hard timeout, worst case about $1.50 of the $30 monthly credit. The Modal side is untested; it needs the owner's account. `gen.py` loads a LoRA when a job names one.

CPU smoke test of `train_lora.py` (Measured): 13 images (11 gate-passing sheet renders plus the reference and portrait), 512 px, rank 4, 4 steps. Caching took 31 s, steps about 5 s each at 512 px, peak memory 12.5 GB, exit 0. The saved LoRA (23 MB) loads in `gen.py` and renders. This shows that the code runs end to end, **not** that the LoRA is good: 4 steps learn nothing. Before real training, drop the gate-passing image Claude marked off-model (the hair ornament) with `--labels calib/labels-v3.json`.

## 9. Next steps and owner decisions

- **T-031 Voice**: locked to Heart (af_heart) on the owner's "Do all"; the owner can veto it before the first public video.
- **T-039 GPU**: the owner creates a free Modal account (stop if a card is required, and decide), runs `modal setup`, then `modal run modal_lotus.py --data <dataset>`. Nothing is spent beyond the free credit.
- **T-041 LoRA**: train on the model sheet, render a fresh labelled set with the LoRA, recalibrate the gates on calibration set v3, then test on new renders.
- **T-046 Analytics**: when the channel exists, the owner creates a free Google Cloud OAuth client (Desktop app) and runs `python analytics.py auth client_secret.json` once; a daily `sync` then feeds the learning loop.
- **Engineering, no decision needed**: demo episodes for the other six genres; floor-aware staging (T-042); a vision-language second opinion for the gates (T-044).
