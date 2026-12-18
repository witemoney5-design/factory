# Token efficiency: baseline and tool evaluation (T-066)

Agent: Claude. Date: 2026-12-18.

## Baseline (Measured, `tools/token_audit.py`)

| Transcript | Requests | Cache write | Cache read | Output |
|---|---|---|---|---|
| Main session, 2026-12-11 to 12-18 | 977 | 3.94M | 237.7M | 1.00M |
| All subagents | 1,368 | 10.98M | 234.9M | 1.89M |

- Cache reads are about 98% of input tokens. Each request re-reads the whole context, so long-lived agents and long conversations dominate cost.
- The largest tool-result sources:
  - Main session: Bash (0.68M chars), the Docs guide (0.13M), WebSearch (0.11M).
  - Subagents: Bash (2.2M), WebFetch (2.1M).

## Changes made

| Change | What it does | Result |
|---|---|---|
| `tools/q` | Compacts command output; full log kept on disk | Measured: test suite 3,477 → 1,701 chars; ffmpeg decode 2,036 → 992 chars |
| `.claude/agents/` | scout (haiku), builder (sonnet), visual-qa (sonnet), reviewer (opus) | Model routing; savings not yet measured |
| `.claude/skills/` | frontend-design and webapp-testing (Anthropic, Apache-2.0, vendored with LICENSE.txt, scripts reviewed: local server launcher only); lean-ops and lotus-production (new) | Progressive loading: only the name and description load until used |
| ast-grep 0.51.4 | Structural code search, MIT | Installed with `pip install ast-grep-cli` (container only; reinstall per session) |
| Agent sizing | At most 4 concurrent agents | The 5-hour limit was hit three times with about 10 agents |

## Evaluated, not installed

- **RTK** (rtk-ai/rtk): Apache-2.0 plus BUSL-1.1.
  - It rewrites shell commands through a hook, and needs a Rust build. Building it would compete with renders on 4 CPUs.
  - `tools/q` covers the main need with stdlib only. Revisit if Bash output stays the top source.
- **Serena** (oraios/serena): mixed MIT and GPL-3.0-or-later. It is an MCP server with language servers.
  - Its tool definitions add context on every request.
  - The codebase is small Python, where rg and ast-grep suffice.
- **Superpowers** (obra/superpowers): MIT.
  - Its many workflow skills overlap with AGENTS.md and the built-in skills. Adding all of them raises the per-request skill metadata.
- **Already available in this environment:** skill-creator, claude-api, the Remotion skills, the GitHub MCP.
- **Not reachable:** GitHub API access to these repos is not enabled for this session. They were read through public shallow clones.

## Not possible here

- Live per-turn usage meters are not available to the agent.
- Background work stops when the container is reclaimed.
- Global user settings (`~/.claude`) do not persist in this cloud container. Persistent preferences therefore live in the repo's CLAUDE.md and `.claude/`.
