# Architecture

Status: **design only, nothing built.** The owner accepted this architecture in principle on 2026-12-10 ("The architecture looks good") and asked for more research before implementation. Full reasoning and sources: [docs/research/2026-12-10-research-report.md](docs/research/2026-12-10-research-report.md) and [docs/research/2026-12-10-video-styles.md](docs/research/2026-12-10-video-styles.md).

## Overview

All six departments run as scheduled jobs on one Oracle Arm VM around a shared database. AI is called only for writing tasks; everything repetitive is conventional code. The iPhone control panel is the only way a video becomes public or money is spent.

```mermaid
flowchart LR
  subgraph IN["Outside inputs"]
    T["Free trend sources<br/>Google Trends RSS, YouTube, Wikipedia, HN, GDELT, Bluesky"]
    C["Claude API<br/>topic angles, scripts, titles, fact-checks"]
    A["Asset sources<br/>public-domain and permissively licensed only (see RESEARCH.md)"]
  end
  subgraph VM["Oracle Always Free VM · Ubuntu 24.04 Arm · 2 OCPUs, 12 GB · one shared database"]
    I["Intelligence<br/>scheduled collectors, no AI; scores topics by momentum; top 10 a day get AI notes"]
    CD["Creative direction<br/>picks a style per topic; enforces variety rules; learns from retention data"]
    P["Production<br/>script, Kokoro voice, whisper.cpp captions, Remotion render, FFmpeg QA"]
    D["Distribution<br/>titles, tags, schedules; YouTube upload by API; TikTok handoff or Metricool"]
    AN["Analytics<br/>YouTube Analytics and Metricool stats daily; never estimates missing data"]
    O["Operations<br/>health checks, quota and cost ledger, nightly backups, alerts"]
  end
  PH["iPhone control panel<br/>approve videos and spending; private link via Tailscale"]
  YT["YouTube<br/>Shorts now, long-form later; scheduled public release after approval"]
  TT["TikTok<br/>share-sheet post from phone, or Metricool auto-publish"]
  T --> I
  C --> I
  C --> P
  A --> P
  I --> CD --> P --> D
  D --> YT
  D --> TT
  YT --> AN
  TT --> AN
  AN -- "what worked" --> CD
  O -- "alerts and approvals" --> PH
  PH -- "approval" --> D
```

| Department | Job | Uses AI? |
| --- | --- | --- |
| Intelligence | Collects free trend signals on a schedule and scores topics by momentum | Only short notes on the top 10 topics a day |
| Creative direction | Picks a story shape and art direction per topic; enforces variety rules; learns from retention | No (rules and data) |
| Production | Script, voice, captions, render, quality checks | Script and scene plan only |
| Distribution | Titles, tags, schedules; YouTube upload; TikTok handoff | Titles only |
| Analytics | Pulls platform statistics daily; never estimates missing data | No |
| Operations | Health checks, quota and cost ledger, backups, alerts | No |

## Platform layers

| Layer | Choice | Why | Status |
| --- | --- | --- | --- |
| Host | Oracle Always Free Arm VM, 2 OCPUs, 12 GB, Ubuntu 24.04 | Free; Remotion needs glibc 2.35+, which Oracle Linux 8/9 lack | Verified allowance; speed untested |
| Language | TypeScript on Node 22 | Remotion, kokoro-js and whisper.cpp tooling are Node-native | Decision |
| Scheduling | systemd timers plus a job-queue table | No extra services; retries and logs built in | Decision |
| Database | SQLite first; Postgres only if the panel needs concurrent writers | Zero cost, one file to back up | Assumption: enough at this scale |
| Control panel | Mobile-first web app (PWA) on the iPhone home screen | No App Store | Decision |
| Remote access | Tailscale, no public ports | Private by default | Assumption: personal plan free |
| Alerts | Push to the panel plus Oracle email notifications | 1,000 free emails a month | Verified |
| Code and deploys | This GitHub repository; the VM pulls tagged releases | Rebuildable in one command | Decision |
| Secrets | Oracle Vault or an encrypted env file, never Git | 150 free Vault secrets | Verified |

## Production pipeline (per video)

1. **Topic and facts**: Intelligence picks a topic; every fact carries a source URL.
2. **Script and scene plan**: one small LLM call writes the script and a JSON scene plan (beats, and which component shows each beat). Code validates it against a schema.
3. **Voice**: Kokoro-82M (fp32) generates narration locally.
4. **Word timings**: whisper.cpp (base.en) times every word for captions.
5. **Render**: Remotion renders 1080x1920 at 30 fps from the scene plan; seeded procedural components make each render unique. FFmpeg normalises loudness and checks the output.
6. **Diversity check**: compare with recent videos (style, palette, music, voice, perceptual frame hashes).
7. **Licence check**: every asset used must have a licence record, or the render is refused.
8. **Owner approval** in the control panel, then scheduled upload.

Measured on a 4-core x86 test machine (not yet on Oracle): 2D styles render at 1.2–1.9 s per video second at concurrency 2; Kokoro produced 14.7 s of speech in 2.9 s; whisper.cpp timed it in 2.8 s. See RESEARCH.md.

## Originality engine

```mermaid
flowchart TB
  A["Topic and facts<br/>Intelligence picks a topic; every fact carries its source"] --> B["Story shape<br/>reveal, countdown, myth vs fact, race, journey or comparison"]
  B --> C["Art direction<br/>style, palette, type pairing, motion, music and voice from rotation"]
  C --> D["Scene plan<br/>JSON checked against a schema; code fills it wherever it can"]
  D --> E["Render<br/>seeded procedural parts, so no two renders draw the same frames"]
  E --> F{"Diversity check<br/>style, palette, music, voice and frames vs recent videos"}
  F -- "too similar: change style, palette or music" --> C
  F -- passes --> G["Owner approval<br/>nothing is published publicly until the owner approves it"]
```

A style is a grammar of components with parameters (palette, type pairing, pacing, camera moves, seed), not a fixed template. Styles combine (for example a map story that opens with kinetic type and ends on a quiz). Palettes, font pairings and motion presets are designed once and approved by the owner; the machine only combines approved parts. The rotation memory and frame-hash check are **design only, not yet tested**.

## Style library

**Direction changed on 2026-12-11 (DEC-018):** the main channel tells animated stories; the styles below are kept as tools and props inside stories (a map in a mystery, a chart in a science-fiction log), not as the format. See [CREATIVE-DIRECTION.md](CREATIVE-DIRECTION.md).

Launch set (Phase 1), all drawn by code and fully automatic: kinetic typography, data story and chart race, map and globe story, quiz and challenge, timeline and history, scale and comparison, generative-art essay. Word-caption audiogram is a caption layer used by every style. Phase 2 adds icon explainer, whiteboard drawing, simulation explainer, 3D accents, procedural parallax and code walkthrough. Full profiles of all 19 styles studied: [docs/research/2026-12-10-video-styles.md](docs/research/2026-12-10-video-styles.md).

## Technology decision log

Statuses: **Accepted** (owner approved) · **Proposed** (research recommendation awaiting the owner) · **Rejected** · **Superseded**. Change a decision only by adding a new one that supersedes it (see AGENTS.md).

| ID | Decision | Status | Basis |
| --- | --- | --- | --- |
| DEC-001 | Host on one Oracle Always Free Arm VM (2 OCPUs, 12 GB, Ubuntu 24.04) | Accepted in principle; Oracle signup awaits owner | First report: free allowance verified; Remotion Arm64 binaries verified |
| DEC-002 | Render with Remotion 4 plus FFmpeg | Accepted in principle | Remotion free licence covers an individual or team of up to 3, including automation (verified); 10 styles rendered in tests |
| DEC-003 | Local voice: Kokoro-82M via kokoro-js, fp32 model | Proposed | Apache-2.0; fp32 was faster than q8 in tests (2.9 s vs 7.9 s for 14.7 s of speech) |
| DEC-004 | Local word timings: whisper.cpp base.en | Proposed | MIT; 2.8 s for a 14.7 s clip |
| DEC-005 | Self-host font files with `@remotion/fonts`; no runtime Google Fonts loading | Proposed | Runtime loading timed out in tests; headless Chrome bypassed the network proxy |
| DEC-006 | TypeScript on Node 22; SQLite; systemd timers | Accepted in principle | First report |
| DEC-007 | Assets: code-drawn visuals and public-domain data first (Natural Earth, NASA); Wikimedia Commons and Freesound per file with a licence record; no OSM tile scraping | Proposed | Video styles report, "Copyright and monetization" |
| DEC-008 | Pexels, Pixabay and Unsplash are not automated asset sources | Proposed; supersedes the first report's Pexels/Pixabay plan | Pexels paused new API keys (verified); Pixabay forbids systematic download; Unsplash restricts automated use |
| DEC-009 | Launch with the seven code-drawn styles listed above | Proposed; supersedes the first report's four launch styles | Video styles report, "Recommendations" |
| DEC-010 | YouTube publishing via the YouTube Data API, scheduled release after approval | Accepted in principle | Verified: 100 uploads a day on the default quota |
| DEC-011 | TikTok: hand off files to the iPhone for manual posting first; test Metricool Free | Proposed | TikTok's API posts unaudited apps as "Only me" (verified) |
| DEC-012 | Claude API for writing tasks only; compare Haiku 5.5 and Sonnet 5.5 in Phase 0 | Proposed; spending needs owner approval | Estimated $1–$5 a month (assumption) |
| DEC-013 | Originality engine: seeded components, rotating art direction, diversity check, licence log | Proposed | Video styles report, "The originality engine" |
| DEC-014 | Rejected formats: stock-footage narrative, music-visualiser loops, text over gameplay, AI video generation, voice cloning of real people | Rejected; the AI-video part superseded by DEC-022 (owner, 2026-12-11) | Rights, reused-content and spam policy risk; cost |
| DEC-015 | One permanent code-drawn narrator on a shared rig (SVG in Remotion); every style is a scene kit the narrator performs in | Proposed; rig kept, character now chosen under DEC-018 (T-030); DEC-019 proposes hand-drawn parts on the rig | Character system research 2026-12-11: ~1.2 s render per video second on 4 cores |
| DEC-016 | Identity lock: hash the character's design files and voice preset and compare a rendered reference sheet before every render | Proposed | Tested 2026-12-11: caught a voice-speed change |
| DEC-017 | Lip sync with Rhubarb Lip Sync 1.14.0 (MIT), mouth cues from the narration audio and script | Proposed | 8–10 s per 30 s of speech; no official Arm Linux build (untested on Arm) |
| DEC-018 | Creative direction: animated storytelling brand (horror, suspense, mystery, emotional, wholesome, science fiction, twist endings), one permanent narrator in an original anime cel style; explainer styles become props inside stories | Accepted (owner, 2026-12-11) | [CREATIVE-DIRECTION.md](CREATIVE-DIRECTION.md); supersedes the explainer-first parts of the style library and DEC-013's story shapes for the main channel |
| DEC-019 | Story engine: an episode is a JSON beat sheet (acts, sets, narration, camera, transitions, light, sound cues); code renders it. Narrator drawn once by hand as layered parts and rigged in code (cut-out animation) | Proposed (T-030, T-034) | Pilot 2026-12-11: 45 s episode, 1.5 s render per video second on 4 cores |
| DEC-020 | Sound design synthesised with FFmpeg by default; recorded effects only from CC0 (or logged CC BY) sources | Proposed | Pilot: 8 effects in 0.9 s, no licences to track |
| DEC-021 | Asset order of preference: made in code → CC0 → CC BY with credit. Never NC, personal-use-only, Pinterest or search-engine images | Proposed | [Storytelling engine research](docs/research/2026-12-11-storytelling-engine.md#3-assets-free-and-commercially-permitted) |
| DEC-022 | Character and environment art comes from an image-generation pipeline (open anime and cinematic models), with image-to-video for chosen shots. Code orchestrates, composites, edits, subtitles and renders; it does not illustrate characters | Accepted (owner, 2026-12-11) | [Image pipeline research](docs/research/2026-12-11-image-pipeline.md); supersedes the code-drawn narrator in DEC-015 and the hand-drawn parts in DEC-019 |
| DEC-023 | Model set: Illustrious XL v2.0 or Animagine XL 4.0 with a character LoRA (characters); Qwen-Image-Edit-2511 (reference edits); Z-Image (backgrounds); Wan 2.2 I2V, Animate-2 and S2V (motion). Only licences that allow commercial use | Proposed | Licences verified on the model cards, 2026-12-11 |
| DEC-024 | Compute: Oracle Always Free orchestrates, renders and runs QA; GPU jobs run on Modal's free monthly credit first, then an hourly rented GPU under an owner-set monthly cap; hosted APIs only as a capped fallback | Proposed; accounts and any spending need owner approval (T-039) | Oracle Always Free has no GPU |
| DEC-025 | Every generated image passes an automatic QA gate (aesthetic, prompt adherence, anatomy, sharpness, character identity, originality) and is regenerated below the bar; every decision is logged in a manifest | Proposed | Prototype in prototypes/studio/ |
| DEC-026 | Multi-genre story engine: a story is JSON checked by a linter against a genre module (structures, hooks, endings, pacing, camera, light, sound, Lotus's delivery, environments, rules) and compiled to image jobs, an episode and analytics tags | Proposed (T-045) | [Lotus storyteller research](docs/research/2026-12-12-lotus-storyteller.md) |
| DEC-027 | Character identity is a set of independent gates (gender, hair colour and length, covered eye, streak, eyes, coat, accents, lantern, face against a framing-matched reference, scene contamination); any failed gate rejects the render. Lotus poses are generated on white and composited | Proposed (T-045) | Measured on 26 labelled images and a held-out round |
| DEC-028 | Learning loop: per-video scores from YouTube data, Bayesian per-dimension estimates, Thompson sampling with 30% exploration across genres; reads CSV exports now and the Analytics API after owner OAuth | Proposed (T-045, T-046) | Tested on synthetic data only |
