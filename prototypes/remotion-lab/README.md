# remotion-lab — research prototypes (not production)

Throwaway-quality code used to test ideas for FACTORY. Nothing here publishes anything. See
[docs/research/2026-12-11-character-system.md](../../docs/research/2026-12-11-character-system.md) for what was tested and measured.

## What is in here

| Path | What it is |
| --- | --- |
| `src/styles/` | The 10 style tests from the video styles research (2026-12-10). |
| `src/mascots/` | Mascot concepts v1: Sepi, Bramble, Glim, expression sheets and 15-second concept episodes. Kept unchanged. |
| `src/cast/` | **Character system v2.** Shared rig maths (`core.ts`), the three characters on it (`chars/`), locked brand kits (`brand.ts`, `config.json`), the seven launch styles as scene kits (`scenes.tsx`), and the screen-test and capability-sheet compositions (`Comps.tsx`). |
| `scripts/cast-voice.mjs` | Voice pipeline: Kokoro-82M speech → Rhubarb mouth shapes → whisper.cpp word timings → `public/cast/<id>/`. |
| `scripts/cast-render.mjs` | Renders the screen tests and records time, CPU and memory to `out/cast/render-metrics.json`. |
| `scripts/cast-stills.mjs` | Contact strip: one still per scene. |
| `scripts/setup-tools.sh` | Downloads Rhubarb Lip Sync and whisper.cpp (not stored in Git). |
| `public/cast/`, `public/mascots/` | Generated voice tracks, mouth cues, word timings. |
| `public/fonts/` | Self-hosted SIL Open Font License fonts. |

## Run it

```bash
npm install
scripts/setup-tools.sh            # x86-64 Linux; Rhubarb has no Arm build
node scripts/cast-voice.mjs       # ~1 minute for all three voices
npx remotion studio               # preview: Cast-sepi, Cast-bramble, Cast-glim, CastSheet-*
node scripts/cast-render.mjs      # MP4s + metrics in out/cast/
```

Renders are not committed (size, and nothing is for publication). Previews were shared with the owner privately.

Remotion is free for individuals and companies of up to 3 people; see https://www.remotion.dev/license.
