# Changelog

Every change to this repository, newest first. Format and rules: [AGENTS.md](AGENTS.md#4-formats).

## 2026-12-18 · Claude · T-067
- True-story research engine (`pipelines/research/`, stdlib only): rsc_ tables per SCHEMA.md; 30 owner categories with Wikidata queries and keywords; cached, rate-limited connectors (Wikidata, LOC, Chronicling America, Internet Archive, NASA, Crossref, Wikipedia; Reddit and Google Trends report "unavailable: needs API access"); discovery with duplicate detection; deterministic 0-100 heuristic score with stored inputs; verification rule, report and dossier importer; script validator (beats, claim ids, quotes, recreation marks); delivery metadata and Instagram Reels in growth packaging.
- Touched other tasks' files minimally: growth/db.py and packaging.py (instagram_reels, migration), ops/db.py and ops/inbox.py (instagram_reels platform).
- Files: pipelines/research/*, pipelines/growth/db.py, pipelines/growth/packaging.py, pipelines/ops/db.py, pipelines/ops/inbox.py, tests/test_research_*.py, tests/fixtures/research/

## 2026-12-18 · Claude · T-068
- Three pilot true-story dossiers (1972 Vulović fall, disputed core; 1925 serum run; 1914 Christmas truce) with sourced claims, verification reports, Lotus scripts and media-licence leads. Several claims single_source or unverified and flagged; IWM, NYT, Guardian, Smithsonian unreachable from the build machine.
- Files: data/research/pilot/*.json, data/research/pilot/*-report.md

## 2026-12-18 · Claude · T-062 (Prototype B)
- Prototype B v1: Lotus seated at a table opens a book (20 s, 1080x1920). The Prototype A frame is kept above the chest and the seated scene is inpainted below; the forearm and the book cover are separate animated layers with shadows; gaze goes down to the book and back.
- Files: prototypes/animation/protoB/, prototypes/animation/remotion/src/ (ProtoB, RigPlayerB, shadersB)

## 2026-12-12 · Claude · T-031, T-026, T-041, T-046, T-039 (owner: "Do all")
- Voice locked: Kokoro af_heart (measured warmth and pitch against the canon spec, package grade A); the build refuses any other voice.
- Fixed a silent prompt bug: negative prompts over CLIP's 77 tokens had dropped "hood, dress, skirt, multiple girls"; gen.py now warns on any truncation. Headroom rule for chest-up poses.
- Three private demo episodes (sci-fi, horror, comedy) from one shared pose library; same-framing substitutes for rejected chest-up poses; expression variants judged against their verified pose; no weather indoors.
- Model sheet (16 views, 34 renders) as the LoRA training set and a fresh held-out test of the gates: 19 of 29 good renders falsely rejected, 1 false pass. Added a single-person gate; thresholds not loosened; labels saved as calibration set v3.
- Read-only YouTube Analytics sign-in (PKCE, token outside the repo) and a daily `sync` command; offline test passes.
- prototypes/gpu: LoRA dataset prep, training script (CPU smoke test passes; the LoRA loads in gen.py), Modal job inside the free credit (untested; needs the owner's account).
- Files: CHANGELOG.md, TASKS.md, docs/research/2026-12-12-lotus-storyteller.md, prototypes/storyteller/, prototypes/studio/, prototypes/gpu/, prototypes/remotion-lab/

## 2026-12-12 · Claude · T-045
- Lotus becomes FACTORY's multi-genre storyteller (DEC-026 to DEC-028, Proposed): a canon file locks her face, hair, eyes, coat, green accents and lantern, plus her personality, voice spec, 10 expressions and 10 gestures; universe lore (the Lantern Archive); nine genre modules, each with its own story rules, environments, camera, light, sound, pacing, delivery and visual direction; nine original stories, including a series episode.
- Story compiler and linter (hook timing, structure, allowed gestures and moves, Lotus in the world in at least 25% of beats, recurring lore, sources for history) produce image jobs, the episode plan and analytics tags.
- Identity checks: every gate must pass, and a high overall score can no longer rescue a mismatch. Measured gates: hair length, coat and accent colour, tint contamination, framing-matched face, iris colour. Rejected renders are regenerated. Expressions are inpainted on the face only and re-checked.
- Remotion `LotusEpisode`: Lotus is composited inside the generated worlds, with camera moves, capped scene light, lantern glow, atmosphere, captions and transitions. A private 51 s sci-fi demo was rendered; nothing is published.
- `analytics.py`: SQLite store, YouTube Studio CSV import, YouTube Analytics API reader (untested; needs OAuth, T-046), Bayesian estimates and Thompson-sampling plans that keep exploring genres. Synthetic test only; no audience data.
- Files: CREATIVE-DIRECTION.md, ARCHITECTURE.md, TASKS.md, docs/research/2026-12-12-lotus-storyteller.md, docs/research/assets/lotus-*.jpg, prototypes/storyteller/, prototypes/studio/, prototypes/remotion-lab/

## 2026-12-12 · Claude · T-038, T-030
- Owner decision: the narrator is **Lotus** (concept C, Lantern Keeper take 1). CREATIVE-DIRECTION.md, her character bible and reference image added; T-030 done.
- Image-generation studio prototype (DEC-022): local SDXL anime model with a generate, assess and regenerate loop (aesthetic, tag adherence, must-have tags, known-character originality check, CCIP identity), environments, IP-Adapter identity tests and a 12 s Remotion composite of generated plates. Results and limits measured in section 7 of the image-pipeline note; run manifests in prototypes/studio/runs/.
- Files: CREATIVE-DIRECTION.md, TASKS.md, docs/research/2026-12-11-image-pipeline.md, docs/research/assets/, prototypes/studio/

## 2026-12-11 · Claude · T-030 (concepts)
- Owner decision: the HOSHI reference is a style guide only. Drew three original narrator concepts (sheets, expressions, silhouettes, line-up) for the owner to choose from; shared privately.
- Files: prototypes/remotion-lab/src/narrator/, prototypes/remotion-lab/scripts/narrator-stills.mjs, docs/research/assets/narrator-*.jpg, docs/research/2026-12-11-storytelling-engine.md, CREATIVE-DIRECTION.md, TASKS.md

## 2026-12-11 · Claude · T-028
- New creative direction (owner): FACTORY is an animated storytelling brand. Added CREATIVE-DIRECTION.md and DEC-018 (accepted); proposed DEC-019 to DEC-021.
- Storytelling engine research note and a 45 s pilot episode (beat sheet, sets, lighting engine, procedural sound, twist, cliffhanger), measured; MP4 shared privately with the owner.
- Added scared, sad and sly expressions and a lantern track to the rig. T-025 superseded by T-030; new tasks T-030 to T-037. Earlier research kept unchanged.
- Files: CREATIVE-DIRECTION.md, docs/research/2026-12-11-storytelling-engine.md, docs/research/assets/story-ep01-*, prototypes/remotion-lab/, ARCHITECTURE.md, TASKS.md, RESEARCH.md, ROADMAP.md, README.md, AGENTS.md

## 2026-12-11 · Claude · T-023, T-024
- Added `prototypes/remotion-lab/`: the Remotion test project (style tests, mascot concepts v1, character system v2), its scripts and generated voice tracks. Renders and large tool binaries stay out of Git.
- Character system v2: shared rig (lip sync, expressions, reactions, pointing, walking, gestures, turn, gaze, camera), the seven launch styles as scene kits, and an identity lock that fails when a character's look or voice changes.
- Screen tests of all three concepts rendered and measured; MP4 previews shared privately with the owner.
- New research note with measurements; proposed decisions DEC-015 to DEC-017; owner decision T-025 opened.
- Files: prototypes/remotion-lab/, docs/research/2026-12-11-character-system.md, docs/research/assets/, ARCHITECTURE.md, TASKS.md, AGENTS.md, README.md

## 2026-12-10 · Claude · T-019
- Set up the shared workspace for Claude and ChatGPT: README, ARCHITECTURE (with the technology decision log), ROADMAP, TASKS, RESEARCH, CHANGELOG, AGENTS, and a CLAUDE.md pointer to AGENTS.md.
- Imported both research reports from Claude Docs into `docs/research/`, with diagrams redrawn as Mermaid and the contact sheet of test renders.
- Recorded corrections C-001 to C-003 (Pexels and other stock sources, launch styles, footage narrative).
- No application code. The Remotion test project used for benchmarks stays outside this repository.
- Files: README.md, AGENTS.md, CLAUDE.md, ARCHITECTURE.md, ROADMAP.md, TASKS.md, RESEARCH.md, CHANGELOG.md, docs/research/

## 2026-12-10 · Claude · T-001
- Video production styles research: 19 styles profiled, 10 rendered and benchmarked, local voice and caption chain tested.
- Files: docs/research/2026-12-10-video-styles.md

## 2026-12-10 · Claude · T-000
- Feasibility research report: hosting, production stack, intelligence sources, publishing, policy, costs, risks and roadmap. Architecture accepted in principle by the owner.
- Files: docs/research/2026-12-10-research-report.md
