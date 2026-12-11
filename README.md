# FACTORY

FACTORY is a planned **animated storytelling media brand**: original horror, suspense, mystery, emotional, wholesome and science-fiction stories with unexpected endings, told by one permanent animated narrator, made to feel like miniature animated movies. Episodes go to YouTube Shorts and TikTok first, long-form YouTube later. See [CREATIVE-DIRECTION.md](CREATIVE-DIRECTION.md). It is designed to run at near-zero cost on Oracle Cloud's Always Free tier, using Remotion, FFmpeg, local text-to-speech and local captioning.

**Status: research and prototyping. No production application code yet; research prototypes live in [prototypes/](prototypes/).** Building starts only after the owner approves Phase 0 (see [ROADMAP.md](ROADMAP.md)).

## Who works here

| Who | Role |
| --- | --- |
| Owner (human) | Sets direction, approves every phase gate, all spending and any public publishing |
| Claude (Anthropic) | Research, architecture, implementation partner |
| ChatGPT (OpenAI) | Technical and research partner |

Both assistants follow [AGENTS.md](AGENTS.md): claim work in [TASKS.md](TASKS.md) before starting, work on their own branches, and record every change in [CHANGELOG.md](CHANGELOG.md).

## Ground rules (from the owner's brief)

- No money is spent and nothing is published publicly without the owner's approval.
- Never fabricate performance statistics. Every claim is labelled **Verified**, **Reported** or **Assumption**.
- Original content only, compliant with copyright and platform policies.
- Minimise AI token use; repetitive work is conventional code.
- Target zero hosting cost.

## Documents

| File | What it holds |
| --- | --- |
| [CREATIVE-DIRECTION.md](CREATIVE-DIRECTION.md) | What we make, the narrator, look, sound, storytelling rules, audience |
| [AGENTS.md](AGENTS.md) | Shared rules and workflow for Claude and ChatGPT |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Technical architecture and the technology decision log |
| [ROADMAP.md](ROADMAP.md) | Phases, gates and the decisions needed before Phase 0 |
| [TASKS.md](TASKS.md) | Active and pending assignments, with who has claimed each |
| [RESEARCH.md](RESEARCH.md) | Verified findings, corrections, open questions and sources |
| [CHANGELOG.md](CHANGELOG.md) | History of every change to this repository |
| [docs/research/](docs/research/) | The full research reports |
| [prototypes/](prototypes/) | Research prototypes: style tests, mascot concepts, the character system, the storytelling engine pilot, the image-generation studio |

## Planned stack (not yet built)

Oracle Always Free Arm VM (Ubuntu 24.04) · TypeScript on Node 22 · Remotion 4 · FFmpeg · open anime and cinematic image models with automatic QA, run on free or rented GPUs (see [the image pipeline research](docs/research/2026-12-11-image-pipeline.md)) · Kokoro-82M (local voice) · whisper.cpp (local word timings) · SQLite · YouTube Data API · Metricool or manual posting for TikTok · a private iPhone control panel (PWA).
