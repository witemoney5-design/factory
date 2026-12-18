---
name: lean-ops
description: Token-saving working rules for FACTORY sessions and agents. Covers command output compression, targeted code reading, research reuse, model routing, agent sizing and usage measurement. Use when planning multi-step work, spawning agents, running verbose commands, or researching.
---
# Lean operations

**Measured baseline** (2026-12-18, `tools/token_audit.py`, main session plus subagents):
- Cache reads (the model re-reading the context on every request) were about 98% of input tokens.
- The largest tool-result sources were Bash output (about 2.9M chars) and WebFetch pages (about 2.1M chars).

So keep contexts short, keep tool output small, and never fetch the same page twice.

**Commands.** Run tests, builds, renders and installs through `tools/q -- <cmd>`.
- It prints the exit code, unique error lines (digits and hex masked) and a collapsed tail.
- The full log is saved under `~/.factory/logs/cmd/`. Read it only when correctness needs it.
- Measured: about 50% fewer characters on the test suite and on an ffmpeg run.

**Code.**
- Search first: `rg -n`, or for structure `ast-grep run -p 'def $F($$$)' -l python`. Then read only the line ranges you need.
- Prefer `git diff` and `git log -p -- path` over rereading files.
- Never print lockfiles, JSON over 200 lines, or media.

**Research.**
- Check `docs/research/` (dated notes with sources) before searching the web.
- Write new findings there, so no agent researches the same thing twice.

**Agents** (`.claude/agents/`):

| Agent | Model | Use for |
|---|---|---|
| scout | haiku | Discovery |
| builder | sonnet | Routine build work |
| visual-qa | sonnet | Frames and screenshots |
| reviewer | opus | High-impact review |

- Size the swarm to the work: 1 agent for a simple task, 2–3 for independent work, at most 4 at once. The shared 5-hour limit was hit three times with about 10 agents.
- Give each agent only its objective, the files involved, the constraints, the deliverable and the checks.
- Resume a finished agent with SendMessage rather than starting a new one.
- No agent spawns further agents.

**Creative work.**
- Reuse the Lotus rig, voices, plates and caches.
- Render a low-resolution or short preview, inspect frames, then render at full quality.
- When one scene changes, re-render only that scene.

**Reporting.** Keep chat updates short: DONE / VERIFIED / BLOCKED / NEXT. Put the details in project files. `docs/HANDOFF.md` is the compact resume point.

**Measure.**
- Run `python3 tools/token_audit.py <transcript.jsonl or dir>` before and after a change.
- Never claim savings without a measurement.
