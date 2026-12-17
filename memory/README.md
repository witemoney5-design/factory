# FACTORY persistent memory

What FACTORY has learned, kept so that later sessions (Claude, ChatGPT or code) do not re-learn it.
It complements, and does not replace, the human-readable record: [TASKS.md](../TASKS.md) and
[CHANGELOG.md](../CHANGELOG.md) stay the progress log; `docs/research/` holds the full reports.

## Where it lives

- Table `ops_memory` in `$FACTORY_HOME/state/factory.db` (runtime state, not in Git).
- `memory/runtime/<category>.jsonl` in Git: facts learned at runtime, written by
  `python3 -m pipelines.ops.memory export` (commit them like any other change). Facts seeded from the repo are
  not exported: `ingest` rebuilds them.

## Record format

Every fact has: `category`, `subject`, `fact` (quoted text or exact values), `source`
(`measured`, `verified`, `reported`, `assumption`, `owner-decision` or `record`), `evidence` (a repo path with
`#L<line>` or `#/json/pointer`, or a file in `$FACTORY_HOME`), `confidence` (`high`, `medium`, `low`) and
`origin` (`ingest` or `runtime`).

Categories: concepts, published_videos, characters, continuity, visual_styles_good, visual_styles_bad,
hooks_good, hooks_bad, narration, retention_patterns, costs, render_times, failures, bugs, solutions,
experiments, channel_performance (`python3 -m pipelines.ops.memory categories`).

## Rules

- **Ingest copies, never infers.** `ingest` reads CHANGELOG.md bullets, lines of `docs/research/*.md` labelled
  Measured, and run manifests in `prototypes/studio/runs/`, and stores the exact line or the exact values with
  the reference. A keyword rule picks the category; when no rule matches, the line is skipped.
- Synthetic test results go to `experiments`, never to audience categories. `published_videos`,
  `channel_performance`, `retention_patterns` and the hook categories accept only `measured` or `verified`
  facts (owner-entered statistics or an authorised analytics API). They are empty today because nothing has
  been published.
- `check` re-resolves every ingested reference; `ingest` is idempotent and replaces all ingested rows (line
  numbers move when documents change) while keeping runtime facts.

## Commands

```
python3 -m pipelines.ops.memory ingest
python3 -m pipelines.ops.memory query identity gate --min-confidence high
python3 -m pipelines.ops.memory query -c render_times
python3 -m pipelines.ops.memory add -c failures --fact "scene 4 render timed out at 1800 s" \
    --evidence ~/.factory/logs/engine.jsonl --source measured --confidence high
python3 -m pipelines.ops.memory stats | check | export
```

For a new session: run `stats`, then `query` the category you are about to work on before starting, and add
what you measured with `add` (evidence required) when you finish. The scheduler refreshes the ingest weekly.
