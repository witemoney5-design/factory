# Character system and narrator screen tests

- **Date:** 2026-12-11
- **Agent:** Claude
- **Task:** T-024 (character system v2), building on T-023 (mascot concepts v1)
- **Status:** prototype finished; **waiting for the owner to choose a narrator** (T-025). Nothing published, nothing bought.
- **Code:** [prototypes/remotion-lab/src/cast/](../../prototypes/remotion-lab/src/cast/)

Labels: **Verified** (checked against a primary source or measured here) · **Reported** (a source says so, not checked) · **Assumption**.

## Summary

FACTORY's narrator is now a reusable, code-drawn animated character instead of a one-off animation. One shared rig gives every character the same abilities: lip sync from its own voice, nine blended expressions, reactions, pointing and reaching at moving targets, walking, thinking and explaining gestures, a fake three-quarter turn, gaze, and a camera with shot sizes, tilt and parallax. The seven launch styles are rebuilt as scene kits the character performs in. Each of the three concepts (Sepi, Bramble, Glim) performed the same eight-line screen test across all seven styles. An identity lock stops the character's look or voice from drifting between videos.

**Verified (measured here):** a 26–34 s screen test renders in 33–39 s on 4 CPU cores (1.17–1.27 s per video second), with about 2.6–2.8 GB of extra memory at its peak. Voice, lip sync and word timings add 20–24 s per test. No paid service was used; money spent: $0.

## What the owner asked for, and where it is

| Requirement (owner, 2026-12-11) | How the prototype meets it | Status |
| --- | --- | --- |
| Speak with synchronised mouth movements | Kokoro-82M voice → Rhubarb Lip Sync mouth cues (9 shapes) → shared `Mouth` | **Verified** in all three tests |
| Express emotions and react to information | 9 expressions blended over time; reactions: hop, recoil, nod, shake, bounce | **Verified** |
| Interact with graphs, maps, objects, environments | Named scene targets (bar top, map pin, quiz answers, giraffe head, a floating point); hands solved every frame toward them; scenes respond (bar outline, pin drop, answer reveal, flow field swirling around the hand) | **Verified** |
| Walk, point, think, explain | Walk cycles tied to distance travelled (legs, arm-walking, small feet); gestures `point`, `reach`, `chin`, `explain` (beats follow speech), `cheer`, `shrug`, `present`, `wave`, `hold` | **Verified** |
| Different camera angles and scenes | Shots that track the actor (wide, medium, close-up, extreme close-up), low-angle tilt, Dutch roll, parallax layers, three-quarter turn | **Verified**; the turn is a 2D illusion, not a true rotation |
| Consistent appearance and personality | One locked file set, palette and voice preset per character; identity lock check (below) | **Verified** |
| Recurring creator, not a talking logo | Same show frame, caption style, sign-off and signature exit in every scene | **Assumption** that viewers read it that way; no audience test |
| Lightweight, programmatic, no paid generation APIs | Pure SVG drawn by React in Remotion; all models run locally | **Verified** |
| Integrates with all seven launch styles | One scene kit per style (table below) | **Verified** |

## Architecture

```mermaid
flowchart LR
  S[config.json<br/>lines, voice presets] --> V[cast-voice.mjs]
  V --> K[Kokoro-82M<br/>speech]
  K --> R[Rhubarb<br/>mouth cues]
  K --> W[whisper.cpp<br/>word timings]
  R & W --> M[manifest.json<br/>segments, words]
  M --> SC[scene kits<br/>scenes.tsx]
  B[brand.ts<br/>locked kit] --> SC
  SC --> A[actorAt / camAt<br/>core.ts]
  A --> C[character body<br/>chars/*.tsx]
  C --> RM[Remotion render<br/>MP4]
  L[identity.lock.json] -. check .-> C
```

| File | Role |
| --- | --- |
| `core.ts` | Pure, frame-deterministic maths: gesture solver, bent-limb curves, tracks, actor state (position, facing, walk phase, reactions, gaze, mouth), camera and parallax. Scenes can ask where a hand or head will be at any time. |
| `chars/Sepi.tsx`, `Bramble.tsx`, `Glim.tsx` | Each character's drawing plus a `Rig` record: ground point, shoulders, reach, stride, bob, and per-character gesture overrides. |
| `brand.ts`, `config.json` | The locked brand kit per concept (show name, colours, fonts, voice preset, signature exit) and the shared script. |
| `scenes.tsx` | The seven launch styles plus the sign-off, as scene kits: blocking, camera shots, targets and parallax layers, all keyed to word timings. |
| `Comps.tsx` | The screen-test composition (whip-pan transitions, captions, brand bug) and the capability sheet. |
| `scripts/lib/words.mjs` | Aligns whisper tokens to script lines. whisper's timestamps drifted by up to about 0.3 s at line edges, so words are assigned to lines by count when whisper heard every word (it did in all three tests), and clamped inside each line. |

## The seven launch styles with a narrator

| Style | What the character does | Interaction |
| --- | --- | --- |
| Kinetic typography | Waves in, explains while the words land, points at "question" | Points at the moving word line |
| Data story | Walks in, walks along the chart, turns back and points at the bar that overtook | Hand tracks the growing bar; bar outline pulses |
| Map and globe | Walks in, points at a pin as the globe turns, presents as it spins | Pin drop; globe rotation |
| Quiz | Thinks, points at each answer, cheers and hops at the reveal | Answer states driven by the reveal |
| Timeline | Walks the length of the timeline; year markers grow as it passes | Markers react to the actor's position |
| Scale and comparison | Starts in close-up, camera pulls out to a 1.7 m person and a 5 m giraffe; recoils and points up | Rulers grow; points at the giraffe's head |
| Generative-art essay | Close-up; reaches into a flow field that swirls around its hand | Field bends around the hand position |

Chart values, the map location and the timeline are illustrative and labelled on screen; sizes are labelled "approximate". Persons and animals are silhouettes, not real individuals.

## Identity lock

`scripts/cast-identity.mjs lock` stores a fingerprint (SHA-256) of each character's design files, the shared rig, its voice preset, and a reference capability sheet. `check` redraws the sheet and compares it with the reference using FFmpeg's PSNR (pass at 40 dB or more), and fails on any changed file or voice setting.

**Verified:** with nothing changed, all three passed as identical images. With Glim's voice speed changed from 1.1 to 1.15, the check failed with "voice settings changed". The lock taken on 2026-12-11 records the concept state only; after the owner picks a narrator, it should be re-taken on the approved design.

## Measurements

Machine: 4-core Intel Xeon 2.3 GHz cloud container, 16 GB RAM, no GPU. Remotion 4.0.549, 1080×1920 at 30 fps, H.264 CRF 20. Raw numbers: [assets/2026-12-11-render-metrics.json](assets/2026-12-11-render-metrics.json).

| Concept | Video | Kokoro speech | Rhubarb | whisper.cpp | Render (4 frames at a time) | Render ÷ video | CPU busy | Extra memory at peak | MP4 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sepi | 27.7 s | 6.9 s | 9.6 s | 9.4 s | 33.0 s | 1.19 | 92% | 2.6 GB | 10.7 MB |
| Bramble | 33.8 s | 7.3 s | 9.9 s | 7.2 s | 39.4 s | 1.17 | 90% | 2.8 GB | 10.0 MB |
| Glim | 25.6 s | 5.8 s | 8.1 s | 5.7 s | 32.5 s | 1.27 | 93% | 2.7 GB | 9.9 MB |

All **Verified** (measured). Kokoro's model load added 9.3 s once per run. Restricted to 2 cores, Glim rendered in 57.4 s (2.24 s per video second, 1.4 GB extra memory): [assets/2026-12-11-render-metrics-2cores-glim.json](assets/2026-12-11-render-metrics-2cores-glim.json). Memory is the rise in total resident memory of all processes during the render, sampled every 0.5 s.

**Assumption:** the planned Oracle Arm VM (2 OCPUs) would land near the 2-core figure, about 1 minute of rendering per 30 s video. This has not been tested on Arm, and Rhubarb has no official Arm Linux build.

## Production cost

- **Money:** $0 per video in these tests (local open-source tools, no paid API). On the planned free hosting the running cost would stay $0 (**Assumption**: Oracle Always Free signup still awaits the owner). On a paid machine the cost would be its hourly price × about 1.5 minutes of compute per 30 s video.
- **One-off work:** the rig and scene kits are written once. Per episode, only the script, the style of each line and its data change; the direction is generated from word timings.
- **AI tokens:** none were used by the pipeline itself. Writing scripts with the Claude API is a separate, not yet measured, cost (T-022).

## Concepts

The three designs are unchanged from the concept sheets (v1). Detailed profiles, voice notes and risks: the Claude Doc "FACTORY — mascot concepts" (owner's workspace).

| Concept | Show | Look | Voice (Kokoro preset) | Signature |
| --- | --- | --- | --- | --- |
| Sepi | Ink & Wonder | Coral cuttlefish; skin colour follows mood from six locked palettes | `af_heart`, speed 1.05 | Ink-cloud exit; walks on its arms |
| Bramble | Field Notes | Pangolin storyteller with satchel and pencil | `bm_fable`, speed 0.95 | Rolls into a ball (v1 episode); walks off at the end |
| Glim | Bright Idea | A glowing spark with floating hand-sparks | `am_puck`, speed 1.1 | Turns into charts, globes and bolts; flash exit |

![Sepi capability sheet](assets/sepi-sheet.jpg)
![Bramble capability sheet](assets/bramble-sheet.jpg)
![Glim capability sheet](assets/glim-sheet.jpg)

## Limitations and open questions

- The three-quarter turn moves facial features and narrows the far eye; it is not a true side view. A profile view would need extra drawings.
- Sepi's colour changes with mood. That is part of the concept, but the owner may read it as an inconsistent look. The palettes are fixed, so the change is rule-based and repeatable.
- Scene direction is hand-written per style and keyed to words. Before Phase 0, a simple script markup (which style each line uses, which words trigger which actions) should replace hand-written timings.
- Peak memory of 2.6–2.8 GB with 4 parallel frames is within the planned 12 GB VM (**Assumption** until tested there).
- whisper.cpp heard "Sepi" correctly this time; it heard "Seppi" in the v1 test. Names in captions should come from the script, not from whisper.

## Next steps (after the owner chooses)

1. Re-take the identity lock on the approved design and voice.
2. Produce three demonstration videos on different subjects with the same narrator, voice and brand (T-026).
3. Add the script markup and run the identity check before every render.

## Sources

- Remotion documentation: https://www.remotion.dev/docs
- Rhubarb Lip Sync 1.14.0 (MIT): https://github.com/DanielSWolf/rhubarb-lip-sync
- Kokoro-82M (Apache-2.0): https://huggingface.co/hexgrad/Kokoro-82M
- whisper.cpp (MIT): https://github.com/ggml-org/whisper.cpp
- Natural Earth via world-atlas (public domain): https://github.com/topojson/world-atlas
- Measurements: `prototypes/remotion-lab/scripts/cast-render.mjs`, run 2026-12-11
