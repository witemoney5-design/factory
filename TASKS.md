# Tasks

How to claim and finish a task: [AGENTS.md](AGENTS.md#3-avoiding-duplicate-work-and-conflicts). Claim before you start; one claimant per task.

Types: `research` · `docs` · `prototype` · `build` · `owner-decision`. Statuses: `pending` · `in progress` · `blocked` · `done`.

## Active

| ID | Task | Type | Owner | Status | Claimed | Link |
| T-047 | Demo episodes for the six remaining genres (dark fantasy, mystery, emotional, history and myth, philosophical, series) with the locked voice; private | prototype | Claude | stopped 2026-12-17: the owner rejected the floating-cutout presentation; generated poses, expressions and plates are kept for reuse | 2026-12-17 | |
| T-048 | Floor-aware staging on CPU: estimate where the floor is in each generated plate so Lotus stands on it | prototype | Claude (agent) | in progress | 2026-12-17 | |
| T-049 | Recalibrate the identity gates on calibration set v3 (34 labelled model-sheet renders); report false-reject and false-pass rates with the method used | prototype | Claude (agent) | in progress | 2026-12-17 | |
| T-050 | Series "Embers": write episodes 2 and 3, advance the lore continuity, lint-clean | prototype | Claude (agent) | in progress | 2026-12-17 | |
| T-063 | Lotus multiverse story system: character bible, travel rules, outfit system, universe database, procedural world generator, storytelling modes, story schema v2 with cast and dialogue, continuity inspector; script "The City Where Everyone Forgot the Sun" | build | Claude (agent) | done | 2026-12-17 | [universe](prototypes/storyteller/universe/) |
| T-064 | Visual production of "The City Where Everyone Forgot the Sun" (Prototype C, 45-60 s): shot list, layered city plates with light masks, original resident, animated lighting, dialogue, sound, render | prototype | Claude (agent) | v2 delivered to owner 2026-12-18; weak: Oriel consistency, mostly camera-on-plate motion | 2026-12-17 | |
| T-065 | Standing automatic publishing policy | owner-decision | Owner | not needed for now: the owner publishes manually (2026-12-17) | | |
| T-066 | Efficiency upgrade: token audit tool and baseline, output-compressing command wrapper, model-routed subagents, project skills (frontend-design, webapp-testing, lean-ops, lotus-production), ast-grep, compact handoff; evaluation of RTK, Serena, Superpowers | build | Claude | done | 2026-12-18 | [note](docs/research/2026-12-18-token-tools.md) |
| T-067 | True-story research engine: source connectors (LOC, Chronicling America, Internet Archive, NASA, Crossref, Wikipedia/Wikidata), candidate database toward 500, claim and source verification model (two independent sources), 0-100 story scoring, duplicate detection, script structure, delivery with sources, verification report and licensing records, Instagram Reels | build | Claude (agent) | done | 2026-12-18 | pipelines/research/ (commit T-067) |
| T-068 | Pilot verified true stories (1972 fall survival, 1925 serum run, 1914 Christmas truce): dossiers with sourced claims, disputed points marked, Lotus scripts | research | Claude (agent) | done | 2026-12-18 | data/research/pilot/ |
| T-058 | Research character animation and cinematic methods (lip sync, 2D rigs, 3D/VRM, neural talking heads, image-to-video) with licences and CPU/GPU tiers | research | Claude (agent) | done | 2026-12-17 | [note](docs/research/2026-12-17-character-animation.md) |
| T-059 | Speech and performance layer: narration, Rhubarb/phoneme visemes, blinks, brows, gaze, head, breathing, expressions, gestures by genre (prototypes/animation/TRACK.md) | prototype | Claude (agent) | done | 2026-12-17 | [README](prototypes/animation/lipsync/README.md) |
| T-060 | Layered in-scene 2D rig for Lotus (inpainted mouth/eye/brow variants, segmentation, mesh deformation, secondary motion) played in Remotion; Prototype A render | prototype | Claude (agent) | done | 2026-12-17 | [README](prototypes/animation/rig/README.md) |
| T-061 | Neural single-image anime puppet on CPU (licence check, speed, identity), competing with T-060 | prototype | Claude (agent) | done | 2026-12-17 | [README](prototypes/animation/neural/README.md) |
| T-062 | Owner prototypes A (15 s talking to camera), B (20 s seated in a room, interacting with an object), C (60 s cinematic story); playable files with time, hardware, cost and limitations | prototype | Claude | in progress | 2026-12-17 | |
| T-051 | Repository audit and skill system: 270-skill inventory with honest status (missing/planned/partial/implemented/tested/operational), skill registry with metadata, lazy loader, agent role definitions, validation tests | build | Claude (agent) | in progress | 2026-12-17 | |
| T-052 | Orchestration engine: persistent SQLite task DAG, resource-aware worker pools, leases and heartbeats, retries with backoff, content-addressed cache; benchmark before and after on real work | build | Claude (agent) | in progress | 2026-12-17 | |
| T-053 | Scene-level rendering and quality profiles (draft/standard/cinematic): per-scene Remotion renders, cache, ffmpeg concat; render benchmarks; frame, loudness and A/V sync inspection | build | Claude (agent) | QC and mastering done; render benchmarks wait for a heavy-lock window | 2026-12-17 | |
| T-054 | Packaging for manual publishing: titles, descriptions, hashtags, pinned comment, posting-time recommendation, platform metadata, thumbnails with readability checks, inbox feed, 7-day reserve, revision requests, analytics ingest (owner-entered and read-only). Upload integrations paused (owner, 2026-12-17) | build | Claude (agent) | done (revision handler waits for T-052) | 2026-12-17 | [code](pipelines/growth/) |
| T-055 | Operations: iPhone dashboard with the Content Inbox (preview, downloads, copy buttons, mark as published, manual stats entry) and owner controls, scheduler and watchdog services (systemd units), backups, structured logs, persistent memory store, Oracle deploy kit (not deployed) | build | Claude (agent) | done (not deployed: needs T-011) | 2026-12-17 | [infrastructure](infrastructure/README.md) |
| T-056 | Verify current official documentation: YouTube Data API upload and quota, YouTube Analytics, TikTok Content Posting and Display APIs, YouTube Partner Program and TikTok Creator Rewards thresholds, Oracle Always Free limits | research | Claude (agent) | in progress | 2026-12-17 | |
| T-057 | Business layer: objectives and milestone registry, experiment registry, revenue and cost ledger, daily, weekly and monthly owner reports from verified data only | build | Claude (agent) | in progress | 2026-12-17 | |
| --- | --- | --- | --- | --- | --- | --- |
| T-038 | Image-generation studio pipeline: research models, free and paid compute, identity, image-to-video, automatic QA; prototype generate-assess-regenerate | research / prototype | Claude | in progress | 2026-12-11 | |
| T-046 | Approve read-only YouTube Analytics access (OAuth, scope yt-analytics.readonly) once the channel exists, so the learning loop can read retention and engagement. No spending, publishes nothing | owner-decision | Claude | blocked: owner signs in once the channel exists (script ready and tested offline) | 2026-12-12 | [note §8](docs/research/2026-12-12-lotus-storyteller.md#8-second-round-voice-three-demos-model-sheet-gpu-preparation-owner-do-all) |
| T-039 | Approve GPU compute: a Modal account (free $30 monthly credit; check whether a card is needed) and, later, an hourly GPU rental with a monthly cap you set | owner-decision | Claude | blocked: owner creates the free Modal account (stop if a card is asked) and runs modal setup | 2026-12-12 | [note §8](docs/research/2026-12-12-lotus-storyteller.md#8-second-round-voice-three-demos-model-sheet-gpu-preparation-owner-do-all) |

## Pending: research (open to Claude or ChatGPT)

| ID | Task | Type | Owner | Status | Claimed | Link |
| --- | --- | --- | --- | --- | --- | --- |
| T-002 | Verify the licence of each brand font (Anton, Inter, Space Grotesk, JetBrains Mono, Playfair Display) from its own licence file; the Google Fonts page did not load | research | unassigned | pending | | |
| T-003 | Read the terms of Smithsonian Open Access, the Met's image policy, Prelinger Archives and Openverse (pages did not load in the first pass); record per-source verdicts in RESEARCH.md | research | unassigned | pending | | |
| T-004 | Find licences for public statistics sources (World Bank, Our World in Data, national statistics offices) for the data-story style | research | unassigned | pending | | |
| T-005 | Verify whether YouTube Audio Library tracks may be used on TikTok; list other music sources with terms that allow both platforms | research | unassigned | pending | | |
| T-006 | Resolve Metricool's contradictory documentation on the free MCP token and server-side posting (documentation only; no account) | research | unassigned | pending | | |
| T-007 | Read the Blender download/licence page (returned 403) and assess Blender for headless 3D renders on Arm | research | unassigned | pending | | |
| T-008 | Re-check every **Verified** item in RESEARCH.md that is older than 30 days before Phase 0 starts | research | unassigned | pending | | |
| T-009 | Review both research reports for errors or weak sources; file disagreements under "Disputed" in RESEARCH.md | research | unassigned | pending | | |

## Pending: research and prototypes (story direction)

| ID | Task | Type | Owner | Status | Claimed | Link |
| --- | --- | --- | --- | --- | --- | --- |
| T-033 | Verify Chatterbox TTS licence from its repository; measure CPU speed and emotional range against Kokoro | research | unassigned | pending | | |
| T-034 | Layering of generated art: cut out characters, background plates and depth for 2.5D camera and lighting in Remotion; inpainted mouth and eye variants with Rhubarb lip sync (replaces the Inkscape cut-out plan) | prototype | unassigned | pending | | |
| T-041 | Narrator model sheet (turnaround, expressions, outfit details) and character LoRA; extend the identity lock with the LoRA and CCIP checks | prototype | Claude | in progress: model sheet and dataset done; training waits for T-039 | 2026-12-12 | [note §8](docs/research/2026-12-12-lotus-storyteller.md#8-second-round-voice-three-demos-model-sheet-gpu-preparation-owner-do-all) |
| T-042 | Image-to-video test: Wan 2.2 I2V with Lightning LoRAs on a GPU; measure time and cost per second; per-frame identity and flicker QA | prototype | unassigned | blocked by T-039 | | |
| T-043 | Shot-list and prompt builder: beat sheet to keyframe prompts (characters, location bible, lighting and camera vocabulary) | prototype | unassigned | pending | | |
| T-044 | Vision-language judge for composition and hands (local Qwen-VL on the GPU worker; Claude vision only for final checks) | research | Claude (agent) | in progress (CPU feasibility) | 2026-12-17 |  |
| T-035 | Series bible and continuity file; a beat-sheet validator (hook timing, clues before twist, one target feeling) | prototype | unassigned | pending | | |
| T-037 | Recorded CC0 sound starter pack (footsteps, doors, cloth, voices) with licence records | research | unassigned | pending | | |

## Pending: owner decisions (block Phase 0)

| ID | Task | Type | Owner | Status | Claimed | Link |
| --- | --- | --- | --- | --- | --- | --- |
| T-010 | Choose niche and language | owner-decision | Owner | pending | | |
| T-011 | Approve Oracle Cloud signup and pick a home region | owner-decision | Owner | pending | | |
| T-012 | Approve an Anthropic Console account and monthly cap | owner-decision | Owner | pending | | |
| T-013 | Choose the TikTok route; approve a Metricool Free test account | owner-decision | Owner | pending | | |
| T-014 | Confirm the approval policy for public posts | owner-decision | Owner | pending | | |
| T-015 | Create the brand YouTube channel and TikTok account | owner-decision | Owner | pending | | |
| T-016 | Decide on labelling videos that use a synthetic voice | owner-decision | Owner | pending | | |
| T-017 | Check TikTok Creator Rewards eligibility for your country in the app | owner-decision | Owner | pending | | |
| T-018 | Approve the start of Phase 0 | owner-decision | Owner | pending | | |
| T-032 | Audience and intensity: horror episodes set "not made for kids"; how far scares may go (implied vs shown) | owner-decision | Owner | pending | | docs/research/2026-12-11-storytelling-engine.md#7-platform-policy |

## Blocked until Phase 0 is approved

| ID | Task | Type | Owner | Status | Claimed | Link |
| --- | --- | --- | --- | --- | --- | --- |
| T-020 | Phase 0 benchmarks on the Oracle Arm VM (see ROADMAP.md) | prototype | unassigned | blocked by T-011, T-018 | | |
| T-021 | YouTube token longevity test | prototype | unassigned | blocked by T-015, T-018 | | |
| T-022 | Haiku vs Sonnet script quality and cost comparison | prototype | unassigned | blocked by T-012, T-018 | | |
| T-027 | Script markup that turns a script into scene direction (style per line, word-triggered actions); superseded in part by the beat sheet (T-028) | prototype | unassigned | pending | | |

## Owner decisions recorded

| Date | Decision |
| --- | --- |
| 2026-12-10 | Architecture accepted in principle; continue research before implementation |
| 2026-12-10 | Claude and ChatGPT collaborate through this repository; no application development yet |
| 2026-12-11 | The repository may be public |
| 2026-12-11 | One permanent original narrator; voice, look and brand never rotate between videos. Research and prototyping continue before deployment |
| 2026-12-12 | The narrator is Lotus: the first generated take of the Lantern Keeper concept, as a woman. Her image is the master reference |
| 2026-12-11 | Professional anime and cinematic artwork from an image-generation pipeline; no characters drawn with code; image-to-video allowed; FACTORY to operate like an autonomous animation studio (DEC-022). The code-drawn concept sheets were rejected. T-036 (who draws the narrator) is closed by this decision |
| 2026-12-11 | The HOSHI reference sheet is a style guide only (cel shading, palette, sheet layout); the narrator is a new original design |
| 2026-12-11 | FACTORY becomes an animated storytelling media brand: original horror, suspense, mystery, emotional, wholesome and science-fiction stories with twists; videos should feel like miniature animated movies. Narrator style target: the owner's anime reference sheet (see CREATIVE-DIRECTION.md). T-025 (choose Sepi, Bramble or Glim) superseded by T-030 |

## Done

| ID | Task | Type | Owner | Status | Claimed | Link |
| T-026 | Three demonstration episodes in different genres with Lotus, the chosen voice and brand (the sci-fi demo from T-045 uses a provisional voice) | prototype | Claude | done (sci-fi, horror, comedy; private) | 2026-12-12 | [note §8](docs/research/2026-12-12-lotus-storyteller.md#8-second-round-voice-three-demos-model-sheet-gpu-preparation-owner-do-all) |
| T-031 | Choose Lotus's permanent voice. Four Kokoro auditions ready (bf_emma, af_heart, bf_isabella, af_nicole, same lines); a consenting voice actor via Chatterbox or the owner remain options | owner-decision | Claude (owner delegated: "Do all") | done (af_heart; owner may veto before the first public video) | 2026-12-12 | [note §8](docs/research/2026-12-12-lotus-storyteller.md#8-second-round-voice-three-demos-model-sheet-gpu-preparation-owner-do-all) |
| T-045 | Lotus multi-genre storyteller: canon and identity gates, nine genre modules, story compiler and linter, recurring lore, in-world shots, analytics learning loop (CPU first, GPU optional) | prototype | Claude | done | 2026-12-12 | [note](docs/research/2026-12-12-lotus-storyteller.md) |
| --- | --- | --- | --- | --- | --- | --- |
| T-000 | Feasibility research report | research | Claude | done | 2026-12-10 | docs/research/2026-12-10-research-report.md |
| T-001 | Video production styles research and test renders | research | Claude | done | 2026-12-10 | docs/research/2026-12-10-video-styles.md |
| T-019 | Set up the shared repository and documentation | docs | Claude | done | 2026-12-10 | CHANGELOG.md |
| T-023 | Three mascot concepts (v1): designs, voices, lip sync, concept episodes | prototype | Claude | done | 2026-12-10 | prototypes/remotion-lab/src/mascots/ |
| T-024 | Reusable character system, seven-style screen tests, identity lock, measurements | prototype | Claude | done | 2026-12-11 | docs/research/2026-12-11-character-system.md |
| T-025 | Choose the narrator among Sepi, Bramble and Glim | owner-decision | Owner | superseded by T-030 (owner, 2026-12-11) | | |
| T-030 | Approve the narrator concept | owner-decision | Owner | done: Lotus (concept C, Lantern Keeper take 1), 2026-12-12 | | CREATIVE-DIRECTION.md |
| T-028 | Creative direction: animated storytelling brand; storytelling engine research and pilot episode | research / prototype | Claude | done | 2026-12-11 | docs/research/2026-12-11-storytelling-engine.md |
