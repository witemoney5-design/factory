# Lotus storyteller (T-045)

FACTORY's multi-genre storytelling engine around one persistent narrator, **Lotus**. Plain Python and JSON; no model calls. It turns a written story into image jobs for the studio pipeline (`prototypes/studio/`), a Remotion episode (`prototypes/remotion-lab/src/story/LotusEpisode.tsx`) and analytics tags.

| Part | File | What it does |
| --- | --- | --- |
| Canon | `canon/lotus.json` | Her fixed look (prompt), identity gates, personality, voice spec, lantern moods, expressions, gestures, presence modes |
| Lore | `lore/universe.json` | The Lantern Archive: the Stillhouse, embers, the moth, the Hush, her hidden eye; continuity state |
| Structures | `structures.json` | Nine act templates (cold-open twist, mystery box, slow burn, emotional arc, myth retelling, what-if, comic escalation, quest, series episode) |
| Genres | `genres/*.json` | Nine modules, each with its own structures, hook and ending types, pacing, camera, light and grade, atmosphere, sound, Lotus's delivery and reactions, environment library and writing rules |
| Stories | `stories/*.json` | One original story per genre, plus *Embers* Episode 1 |
| Compiler | `compile.py` | Lints a story against its genre (hook length, act order, Lotus in the world in at least 25% of beats, never three beats without her, the moth exactly once, sources for history, no calls to action), then writes `build/<id>/` (plate and pose jobs, expression list, episode, analytics tags, lint report) |
| Analytics | `analytics.py` | SQLite; ingests YouTube Studio CSV exports or the YouTube Analytics API (needs owner OAuth, T-046); per-dimension Bayesian scores; plans the next videos with Thompson sampling plus 30% exploration. Prints "no data" until real data exists |
| Test | `tests/test_analytics.py` | Runs the loop on synthetic data in a temporary database (fixtures only, never results) |

```
python compile.py --all                         # lint and compile every story
python compile.py stories/scifi-01-tern.json    # one story
python tests/test_analytics.py                  # synthetic test of the learning loop
```

Production path for one story, all on CPU (the GPU is optional and faster):
1. `compile.py` → `build/<id>/job-poses.json`, `job-plates.json`, `job-expressions.json`
2. `studio/gen.py` renders the plates and the Lotus body poses. Poses are on a white background so the scene can't bleed into her. Each pose must pass every identity gate (`studio/identity.py`) or it is regenerated.
3. `studio/expressions.py` repaints only her face for each expression, then re-checks identity
4. `remotion-lab/scripts/lotus-build.mjs` → narration (Kokoro), cut-outs, timeline, procedural sound mix
5. Remotion `LotusEpisode` composites her into each plate with parallax, capped scene light (12%), lantern glow, atmosphere behind her, captions and the ember outro
