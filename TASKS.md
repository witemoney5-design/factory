# Tasks

How to claim and finish a task: [AGENTS.md](AGENTS.md#3-avoiding-duplicate-work-and-conflicts). Claim before you start; one claimant per task.

Types: `research` · `docs` · `prototype` · `build` · `owner-decision`. Statuses: `pending` · `in progress` · `blocked` · `done`.

## Active

| ID | Task | Type | Owner | Status | Claimed | Link |
| --- | --- | --- | --- | --- | --- | --- |
| T-028 | Creative direction: animated storytelling brand; storytelling engine research and pilot episode | research / prototype | Claude | in progress | 2026-12-11 | |
| T-025 | Choose the narrator (Sepi, Bramble, Glim or a mix), its name and voice; see the screen tests | owner-decision | Owner | pending | | docs/research/2026-12-11-character-system.md |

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

## Blocked until Phase 0 is approved

| ID | Task | Type | Owner | Status | Claimed | Link |
| --- | --- | --- | --- | --- | --- | --- |
| T-020 | Phase 0 benchmarks on the Oracle Arm VM (see ROADMAP.md) | prototype | unassigned | blocked by T-011, T-018 | | |
| T-021 | YouTube token longevity test | prototype | unassigned | blocked by T-015, T-018 | | |
| T-022 | Haiku vs Sonnet script quality and cost comparison | prototype | unassigned | blocked by T-012, T-018 | | |
| T-026 | Three demonstration videos on different subjects with the approved narrator, voice and brand | prototype | Claude | blocked by T-025 | | |
| T-027 | Script markup that turns a script into scene direction (style per line, word-triggered actions) | prototype | unassigned | blocked by T-025 | | |

## Owner decisions recorded

| Date | Decision |
| --- | --- |
| 2026-12-10 | Architecture accepted in principle; continue research before implementation |
| 2026-12-10 | Claude and ChatGPT collaborate through this repository; no application development yet |
| 2026-12-11 | The repository may be public |
| 2026-12-11 | One permanent original narrator; voice, look and brand never rotate between videos. Research and prototyping continue before deployment |

## Done

| ID | Task | Type | Owner | Status | Claimed | Link |
| --- | --- | --- | --- | --- | --- | --- |
| T-000 | Feasibility research report | research | Claude | done | 2026-12-10 | docs/research/2026-12-10-research-report.md |
| T-001 | Video production styles research and test renders | research | Claude | done | 2026-12-10 | docs/research/2026-12-10-video-styles.md |
| T-019 | Set up the shared repository and documentation | docs | Claude | done | 2026-12-10 | CHANGELOG.md |
| T-023 | Three mascot concepts (v1): designs, voices, lip sync, concept episodes | prototype | Claude | done | 2026-12-10 | prototypes/remotion-lab/src/mascots/ |
| T-024 | Reusable character system, seven-style screen tests, identity lock, measurements | prototype | Claude | done | 2026-12-11 | docs/research/2026-12-11-character-system.md |
