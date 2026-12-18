# Handoff (keep under 40 lines; update at milestones)

Updated 2026-12-18.

**Mode**
- Manual publishing: the owner publishes, and FACTORY never uploads.
- Spending is $0. Nothing goes public without the owner.
- The new visual format waits for the owner's approval.

**Delivered to the owner**
- Prototype A: rig final, mastered (`/home/user/anim/protoA/protoA-rig-mastered.mp4`).
- Prototype B v1 (`/home/user/anim/protoB/protoB.mp4`).
- Prototype C: City v2 (`/home/user/anim/city/city-proto.mp4`).
- Content Inbox screenshot. Live-dashboard setup steps (Oracle + Tailscale); waiting for the owner.

**True-story engine**
- T-067: `pipelines/research`, 2,766 real Wikidata leads, heuristic scores.
- T-068: three pilot dossiers in `data/research/pilot`.

**Open issues**
- The pilot scripts fail the script validator (hook words, 3 s window, hedging).
- The dedupe misses near-duplicates (for example, the Columbus voyages).
- `master` quietens inputs that peak near 0 dB.
- The av_sync check is unreliable on Prototype B.
- `tests/test_registry_lazy` fails only in the full suite (T-051).
- Revision requests need an engine handler (T-052).
- Rig: hands are stiff fists; brows are hidden.
- Wikipedia returns 429 from this IP.
- The Meta (Reels) limits are an Assumption.
- Repo subagents in `.claude/agents` load only in sessions started inside the repo.

**Paused, WIP in snapshots**
- T-051 (registry), T-052 (engine), T-057 (business).
- T-044, T-048, T-049.

**Owner-side**
- T-011: Oracle VM (needed for 24/7).
- T-012: Anthropic Console account.
- T-039: GPU through Modal (needed for full animated scenes).
- T-015: accounts.
- Choice of notification channel.

**Next**
1. Review and deliver the City episode and Prototype B.
2. Get the owner's choice of base style.
3. Master the audio.
4. Resume T-052 and T-051.

Tools: `tools/q` (compact command output) and `tools/token_audit.py` (token use). Skills and subagents: `.claude/`.
