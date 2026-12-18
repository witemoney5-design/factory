# Handoff (keep under 40 lines; update at milestones)

Updated 2026-12-18.

**Mode**
- Manual publishing: the owner publishes, and FACTORY never uploads.
- Spending is $0. Nothing goes public without the owner.
- The new visual format waits for the owner's approval.

**Delivered to the owner**
- Prototype A: rig final (`/home/user/anim/protoA/protoA-rig.mp4`), rig v1, and the neural-face version.
- Content Inbox screenshot with a sample package.

**Running, or resume with SendMessage**
- T-064: City episode render.
- T-062: Prototype B v1 rendered (`/home/user/anim/protoB/protoB.mp4`); QC av_sync open (see protoB README).
- T-053: render QC and loudness mastering.

**Open issues**
- All test videos are too quiet (-18 to -22 LUFS against -14). T-053 is adding mastering.
- `tests/test_registry_lazy` fails only in the full suite, because of import order (T-051).
- Revision requests need an engine handler (T-052).
- Rig limits: no real arm motion; brows hidden under the bangs.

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
