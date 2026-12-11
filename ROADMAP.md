# Roadmap

**Where we are: research phase (complete enough to start Phase 0). Phase 0 has not started and needs the owner's approval.**

Each phase opens only after its gate is met and the owner approves, so no money is spent and nothing goes public without the owner's decision. Durations are estimates (assumption).

```mermaid
flowchart TB
  P0["Phase 0 · Feasibility tests · about 2 weeks · NEXT<br/>Oracle Arm VM; 45 s 1080x1920 test render; time Kokoro and whisper.cpp<br/>YouTube token survives past 7 days with the app in production status<br/>Metricool Free: TikTok auto-publish; does the MCP token work from a server<br/>Compare script quality and cost: Claude Haiku 5.5 vs Sonnet 5.5"]
  G0{"Gate 0: renders fast enough, tokens refresh,<br/>costs confirmed; owner approves the build"}
  P1["Phase 1 · Approval-gated MVP · 3–4 weeks<br/>Trend collectors and a daily topic digest in the iPhone panel<br/>Launch styles; script, voice, captions and render pipeline<br/>YouTube uploads kept private; TikTok files sent to the phone"]
  G1{"Gate 1: 20 videos produced and the owner<br/>judges them ready to go public"}
  P2["Phase 2 · Scheduled publishing · 3–4 weeks<br/>Public YouTube releases after approval; Metricool scheduling if Phase 0 allowed it<br/>Analytics ingestion, health checks, cost and quota ledger, nightly backups"]
  G2{"Gate 2: 30 days of real performance data"}
  P3["Phase 3 · Learning loop · 4+ weeks<br/>Topic and style choice weighted by measured retention; title tests; more styles<br/>Approval relaxed only for styles the owner chooses to trust"]
  G3{"Gate 3: views or retention improve<br/>against the Phase 2 baseline"}
  P4["Phase 4 · Expansion · ongoing<br/>Long-form YouTube at 1920x1080; more channels or languages<br/>Quota audit if over 100 uploads a day; any paid tool only with owner approval"]
  P0 --> G0 --> P1 --> G1 --> P2 --> G2 --> P3 --> G3 --> P4
```

## Research phase (now)

| Milestone | Status |
| --- | --- |
| Feasibility research report: hosting, stack, publishing, policy, costs, risks | Done 2026-12-10 |
| Video production styles research: 19 styles, 10 test renders, local voice and captions | Done 2026-12-10 |
| Shared GitHub workspace for Claude and ChatGPT | Done 2026-12-10 |
| Character system and screen tests | Done 2026-12-11 |
| Creative direction: animated storytelling brand ([CREATIVE-DIRECTION.md](CREATIVE-DIRECTION.md)) | Done 2026-12-11 (owner direction) |
| Storytelling engine research and 45 s pilot episode | Done 2026-12-11 |
| Image-generation studio research and CPU prototype (T-038) | Done 2026-12-11 |
| Narrator concept, voice, audience setting and GPU compute (T-030, T-031, T-032, T-039) | Waiting for the owner |
| Three demonstration episodes in different genres (T-026) | After T-030 and T-031 |
| Open research questions (see TASKS.md) | Pending |

## Phase 0: feasibility tests on the real platform

Settles every assumption before building. Tests to run on the Oracle Arm VM:

| Test | Why | Pass mark |
| --- | --- | --- |
| Render each launch style, 90 frames at concurrency 2 and 4 | Speeds so far are from a 4-core x86 machine | 1 minute of video renders in under 5 minutes |
| 3D composition with `--gl=swangle` | CPU WebGL was the slowest style (4.4 s per video second) | Renders without errors |
| Kokoro fp32 and q8 | Speed on Arm unmeasured | Faster than real time |
| whisper.cpp build and base.en | Same | 15 s of audio in under 10 s |
| Chrome headless shell arm64 | Download verified, never run | Launches and renders a still |
| YouTube OAuth token with the app in production status | Testing-status tokens expire after 7 days | Still valid after 8 days |
| Metricool Free: TikTok auto-publish; MCP token from a server | Contradictory documentation | Works unattended, or rule it out |
| Script quality and cost: Claude Haiku 5.5 vs Sonnet 5.5 | Cost estimate is an assumption | Owner picks one |

**Gate 0:** renders fast enough, tokens refresh, costs confirmed; the owner approves the build.

## Phases 1–4

See the diagram above. Detail in [docs/research/2026-12-10-research-report.md](docs/research/2026-12-10-research-report.md#phased-development-roadmap). Phase 1 now produces animated story episodes from beat sheets with the permanent narrator (DEC-018, DEC-019); the seven explainer styles are kept as props inside stories.

## Owner decisions needed before Phase 0

Tracked as owner tasks in [TASKS.md](TASKS.md):

- Niche and language: niche set to animated storytelling (2026-12-11); language still assumed English and the US market.
- Oracle signup: approve creating the account (a card is likely needed for verification) and choose the home region.
- AI budget: approve an Anthropic Console account with a monthly cap, for example $10.
- TikTok route: start with posting from the iPhone, and approve a Metricool Free test account.
- Approval policy: every video waits for owner approval before going public, at least until Phase 3.
- Channel identity: a new YouTube channel and TikTok account under a brand name.
- Synthetic-voice labelling: whether to label every video that uses a synthetic voice (recommended).
- Manual check: TikTok Creator Rewards eligibility for the owner's country, in the TikTok app.
