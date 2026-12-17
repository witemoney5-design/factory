# FACTORY engine contract (T-051 to T-057)

Every subsystem built in the 2026-12-17 expansion follows this contract, so parts built in parallel fit together.

## Language and dependencies

- **Python 3.11+, standard library only** for the engine, registry, growth, business and ops code (sqlite3, http.server, concurrent.futures, subprocess, hashlib, json, unittest). No pip installs for core code. Model work keeps using the existing venv at `/home/user/studio/.venv` through subprocess calls.
- This changes the earlier decision "TypeScript on Node 22" in ARCHITECTURE.md: the working pipeline (gen.py, compile.py, analytics.py) is Python, and Remotion stays Node, called as a subprocess.
- Run from the repo root with `python3 -m ...`; the repo root is the import root (`from pipelines import common`).

## Shared module: `pipelines/common.py` (owned by the main session; do not edit, ask instead)

- `HOME` (env `FACTORY_HOME`, default `~/.factory`): runtime state, never committed.
- `db()`: one SQLite file, WAL mode. **Each subsystem prefixes its tables**: `eng_` engine, `reg_` registry, `rnd_` render, `grw_` growth and distribution, `biz_` business and reporting, `ops_` operations, memory and dashboard. Create tables with `CREATE TABLE IF NOT EXISTS` in an `init_db()` function in your own package.
- `log(component, event, **fields)`: JSON lines in `HOME/logs/<component>.jsonl`.
- `settings()` / `update_settings(changes, actor=)`: owner controls. `public_publishing_approved` and `budget_usd_monthly` change only with `actor="owner"`. Software never raises them.
- `stopped()`: emergency stop. Check it before starting any new task.
- `spend_allowed(usd, purpose)`: hard budget gate, $0 by default. Every paid call asks first. The ledger table is `ops_spend(ts, usd, purpose, provider)`, owned by ops.
- `metric(value, source)`: every number for the owner carries its source: `measured`, `verified`, `estimate` or `unavailable`.

## Engine handler interface (owned by T-052)

A task kind is a plain function registered in `pipelines/<subsystem>/handlers.py`:

```python
from pipelines.engine import handler

@handler("render.scene", pool="render", cpu=2, ram_gb=3, heavy=False, timeout_s=1800, retries=2)
def render_scene(params: dict, ctx) -> dict:   # returns the outputs (JSON-serialisable), raises on failure
    ctx.heartbeat(progress=0.5)                 # long tasks call this at least every 60 s
    return {"file": "..."}
```

- `heavy=True` means the task holds `common.HEAVY_LOCK` (`flock`) while it runs: diffusion and any model over 2 GB RAM. Only one heavy task runs at a time on this 15 GB machine.
- `ctx`: `task_id`, `workdir` (a Path), `log(event, **f)`, `heartbeat(progress=None)`, `cache` (content-addressed get/put by key) and `params_hash`.
- The engine discovers handlers by importing `pipelines.*.handlers`. Until T-052 lands, subsystems keep their logic in plain functions and keep `handlers.py` as a thin wrapper.

## Status interface (read by the dashboard, T-055)

Each subsystem exposes `pipelines/<subsystem>/status.py: status() -> dict`. The function is cheap, makes no network calls and wraps every number with `common.metric`. The dashboard imports these lazily and shows "unavailable" when one fails.

## Rules every subsystem inherits

- No spending (`spend_allowed`), no public publishing (`public_publishing_approved`), no external posting, no account creation.
- Never fabricate data: analytics, revenue, views and competitor numbers come from an authorised API or a cited public page, or are `unavailable`.
- Tests: `tests/test_<subsystem>_*.py`, stdlib `unittest`, each test under 30 s. Tests use a temporary `FACTORY_HOME` and never touch `~/.factory`. Run with `python3 -m unittest discover -s tests -t .`.
- Secrets never go in Git: tokens live in `HOME/secrets/` (mode 600) or in environment variables.

## Owner decisions (shared by T-054 and T-055)

- Table `ops_approvals(id INTEGER PRIMARY KEY, item_type TEXT, item_id TEXT, decision TEXT CHECK(decision IN ('approve','reject','revise')), note TEXT, actor TEXT, ts TEXT)`. Only the dashboard's owner session writes it (T-055 creates the table); growth and distribution (T-054) read it and never write it.
- A production may be scheduled for public release only when its latest row is `approve`, `settings()["public_publishing_approved"]` is true and `publishing_paused` is false. Otherwise uploads stay private or draft, or do not happen.

## Package map

| Task | Owns |
| --- | --- |
| T-051 | `skills/`, `agents/`, `docs/inventory/` |
| T-052 | `pipelines/engine/`, `experiments/benchmarks/engine/` |
| T-053 | `pipelines/render/`, `experiments/benchmarks/render/` |
| T-054 | `pipelines/growth/`, `integrations/` |
| T-055 | `pipelines/ops/`, `dashboard/`, `infrastructure/`, `memory/` |
| T-056 | `docs/research/2026-12-17-platform-docs.md` |
| T-057 | `pipelines/business/`, `experiments/registry/` |

Each owns its `tests/test_<prefix>_*.py`. Never edit another task's paths: read them, and say what you need in your report.

## Manual publishing mode (owner, 2026-12-17)

The owner publishes every video personally. FACTORY never uploads anything. Work on the upload integrations (`integrations/`) is paused, and the code written so far stays untouched and unused. FACTORY produces finished, packaged videos into a Content Inbox.

| Table | Written by | Read by | Rows |
| --- | --- | --- | --- |
| `grw_packages(item_id, version, platform, video_path, thumbnail_path, title, title_alternatives JSON, description, hashtags JSON, pinned_comment, recommended_time, recommendation_basis, metadata JSON, checks JSON, created)` | T-054 packaging | T-055 inbox | One per item, version and platform (`youtube_shorts`, `tiktok`, `youtube_long`) |
| `ops_requests(id, item_id, kind, note, actor, ts, status)` | T-055 (owner buttons) | T-054 and the engine | `kind` is `regenerate_package`, `regenerate_thumbnail` or `revise_video`; `status` is `open`, `done` or `failed` |
| `ops_publications(id, item_id, platform, url, published_at, actor, ts)` | T-055 ("mark as published", pasted link) | T-054 reserve, T-057, analytics | One per platform publication |
| `ops_manual_stats(id, item_id, platform, observed_at, views, likes, comments, shares, saves, avg_view_duration_s, avg_percent_viewed, followers_gained, note, actor, ts)` | T-055 (owner entry) | analytics, T-057 | Unknown fields are NULL, never 0; source is `owner-entered` |

- Reserve: days of finished, inbox-ready content against the owner's planned cadence, which is a setting. The target is 7 days when capacity permits. Quality is never traded for the reserve.
- "Recommended posting time" carries its basis. Before real data exists, the basis is a labelled assumption from public platform guidance. After that it comes from the owner's own stats.
- Notifications on "new video ready" go through a channel the owner chooses. Nothing is sent to a third-party service without the owner's approval.
