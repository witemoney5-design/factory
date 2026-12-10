# FACTORY — video production styles research

Dec 10, 2026 · written by Claude, exported from the original Claude Doc

## Summary

FACTORY can make visually distinct, original Shorts with no paid video API. This report profiles 19 production styles. Ten were built and rendered in a test Remotion project, together with a full local voice, caption and render chain.

- **Launch with seven code-drawn styles:** kinetic typography, data story, map and globe, quiz, timeline, scale comparison and generative-art essay. All are fully automatic and need no third-party footage.
- **Rendering is cheap.** 2D styles rendered at 1.2–1.9 s per second of video on 4 CPU cores. A full 15 s narrated video rendered faster than real time at concurrency 4. 3D through CPU WebGL is the outlier at 4.4 s.
- **Voice and captions run locally.** Kokoro generated 14.7 s of narration in 2.9 s; whisper.cpp timed every word in 2.8 s.
- **Oracle Arm is compatible, but its speed is untested.** Remotion ships native Arm64 binaries (verified). Speed on Oracle's cores is the first thing to measure.
- **Originality comes from a system, not a template.** Seeded components, rotating art direction and a diversity check against recent videos keep each video different. Every video still carries its own research and script.
- **Stock footage is out.** Pexels has paused new API keys, and Pixabay and Unsplash restrict automated use. This changes the first report, which listed Pexels as a free source.
- **Rejected:** text over gameplay footage (reused content) and music-visualiser loops (music rights and repetition risk).

No money was spent and nothing was published. Retention ratings are this report's assessments, not measurements: the platforms publish signals, not formulas.

## Method

Each style is judged on seven points: visual quality and creative range, open-source building blocks, production and render cost, Oracle Arm compatibility, retention potential, monetization and copyright exposure, and how fully it can be automated. Claims use the same labels as the first FACTORY research report:

| Label | Meaning |
| --- | --- |
| **Verified** | Confirmed on an official page or by a test run for this report |
| **Measured** | Timed or rendered in this workspace; the numbers are real but come from different hardware than Oracle's |
| **Reported** | Stated by a third party |
| **Assessment** | Judgment based on the evidence above; not a measurement |

**What was actually run:** real test compositions for several styles were built in the Remotion project from the first session and rendered at 1080x1920. Frames and timings appear under Test renders. The test machine is a 4-core x86-64 cloud container with 15 GB of RAM and no GPU. Oracle's free VM has 2 Arm cores and 12 GB, so its times will differ; Phase 0 must repeat the benchmark there.

**Retention potential** is rated High, Medium or Low as an assessment. No style has a measured retention figure, because FACTORY has published nothing yet. Platform guidance on what drives retention is summarised in its own section.

## Styles at a glance

*(Diagram in the original doc: the 19 styles placed by assessed retention and by whether production is fully automatic. The table below carries the same ratings.)*

No style that needs a person scores High on retention, so the launch set gives up nothing by being fully automatic.

| # | Style | Render (s per video s) | Retention | Rights risk | Phase |
| --- | --- | --- | --- | --- | --- |
| 1 | Kinetic typography | 1.6 measured | Medium–High | Low | Launch |
| 2 | Icon and infographic explainer | \~1.2–1.6 est. | Medium | Low (icon licences) | 2 |
| 3 | Whiteboard and line drawing | \~1.2–1.5 est. | Medium | Low | 2 |
| 4 | Quiz and challenge | 1.35 measured | High | Low; answers need sources | Launch |
| 5 | Code and tool walkthrough | 1.2 measured | Medium (niche) | Low | 2 |
| 6 | Generative-art essay | 1.9 measured | Medium | Low | Launch |
| 7 | Procedural 2.5D parallax | 1.4 measured | Medium | Low | 2 |
| 8 | Data story and chart race | 1.2 measured | High | Low; data needs sources | Launch |
| 9 | Map and globe story | 1.6 measured | Medium–High | Low with Natural Earth | Launch |
| 10 | Timeline and history | 1.3 measured | Medium | Low; dates need sources | Launch |
| 11 | Scale and comparison | \~1.2–1.6 est. | High | Low | Launch |
| 12 | Simulation explainer | \~2 est. | Medium–High | Low | 2 |
| 13 | 3D object and scene | 4.4 measured | Medium–High | Low if procedural | 2, as accents |
| 14 | Stock-footage narrative | not measured | Medium | High | Do not build |
| 15 | Public-domain archive documentary | 0.4 measured (FFmpeg) | Medium–High (history) | Medium; per-file licences | 3 |
| 16 | Audiogram with word captions | 1.08 measured (full 15 s) | Low–Medium | Low | Caption layer for all |
| 17 | Music visualiser and ambient loop | \~1.3–2 est. | Low | High | Do not build |
| 18 | Locally generated still images | not measured | Medium | Medium; disclosure | 4, experiment |
| 19 | Text story over gameplay | — | — | Rejected | Do not build |

## Style profiles: typography and motion graphics

These seven styles are drawn entirely in code, so FACTORY owns every pixel and carries no third-party media risk. Five were rendered for this report; render costs are seconds of render time per second of finished video at concurrency 2, measured on the test machine.

### 1. Kinetic typography (tested)

- **Quality and range:** bold words animate in time with narration, with springs, scale and colour emphasis. The range is wide: font pairing, rhythm, background and emphasis rules give many distinct looks.
- **Building blocks:** Remotion `spring` and `interpolate`; self-hosted OFL fonts; @remotion/captions for word timing.
- **Render cost:** 1.6 s per video second (measured).
- **Oracle Arm:** pure HTML and CSS; no Arm-specific risk (assessment).
- **Retention potential:** Medium to High. Large text hooks the eye in the first second but is a common format (assessment).
- **Rights and monetization:** no third-party media. Weak if the words merely restate a list; needs a real explanation behind it.
- **Automation:** fully automatic from script plus word timings; an emphasis rule picks highlighted words.

### 2. Icon and infographic explainer

- **Quality and range:** flat vector scenes built from icons, arrows and labelled diagrams, like an animated textbook figure. High range when scenes are composed per topic rather than templated.
- **Building blocks:** Lucide or Tabler icon sets (open licences, verify per set), @remotion/shapes, @remotion/paths for drawing strokes, @remotion/transitions.
- **Render cost:** similar to kinetic type, about 1.2–1.6 s (assessment from comparable SVG tests).
- **Oracle Arm:** no risk (assessment).
- **Retention potential:** Medium; depends on how surprising the explanation is (assessment).
- **Rights and monetization:** icon licences need a per-set check; otherwise clean.
- **Automation:** an LLM writes a scene plan (objects, positions, arrows) as JSON; code lays it out. Layout quality is the hard part.

### 3. Whiteboard and line drawing

- **Quality and range:** strokes draw themselves while the narrator explains; reads as hand-made. Pen style, paper and colour vary per channel.
- **Building blocks:** @remotion/paths (`evolvePath`), SVG path data, open-licensed sketch-style fonts.
- **Render cost:** about 1.2–1.5 s (assessment).
- **Oracle Arm:** no risk (assessment).
- **Retention potential:** Medium (assessment).
- **Rights and monetization:** clean if drawings are generated or self-made.
- **Automation:** the bottleneck is getting good line art; options are icon outlines, simple generated diagrams, or traced public-domain illustrations.

### 4. Quiz and challenge (tested)

- **Quality and range:** question, timer, reveal. Bright and readable; range comes from the question types (picture, map, odd-one-out, estimate).
- **Building blocks:** Remotion springs and SVG timers.
- **Render cost:** 1.35 s (measured).
- **Oracle Arm:** no risk (assessment).
- **Retention potential:** High. Viewers stay to see the answer and may replay (assessment; TikTok names replays and completion as signals).
- **Rights and monetization:** clean. Risk is repetitiveness: identical quiz layouts back to back read as templated.
- **Automation:** fully automatic; an LLM drafts questions, but every answer must be checked against a cited source.

### 5. Code and tool walkthrough (tested)

- **Quality and range:** typed code with highlighting, terminal output and callouts. Niche but high-value for tech audiences.
- **Building blocks:** Remotion; Code Hike template (Remotion templates); self-hosted monospace font.
- **Render cost:** 1.2 s (measured).
- **Oracle Arm:** no risk (assessment).
- **Retention potential:** Medium within developer niches (assessment).
- **Rights and monetization:** code written by FACTORY is clean; third-party code needs licence checks.
- **Automation:** fully automatic, but code shown on screen should run in a sandbox first so it is correct.

### 6. Generative-art essay (tested)

- **Quality and range:** noise fields, particles and shapes that move with the narration. Each video can have a unique look from its own seed, which is the strongest built-in defence against "templated" judgments.
- **Building blocks:** @remotion/noise, Remotion `random(seed)`, SVG or canvas.
- **Render cost:** 1.9 s (measured, 420 animated paths); denser scenes cost more.
- **Oracle Arm:** CPU-bound JavaScript; no Arm-specific risk (assessment).
- **Retention potential:** Medium; beautiful but abstract, so the script must carry the video (assessment).
- **Rights and monetization:** fully original.
- **Automation:** fully automatic; palette, motion and density chosen from the topic's mood.

### 7. Procedural 2.5D parallax (tested)

- **Quality and range:** layered landscapes or dioramas that slide at different speeds to suggest depth. Works for places, eras and moods.
- **Building blocks:** @remotion/noise for ridgelines, SVG layers; later, cut-out public-domain images.
- **Render cost:** 1.4 s (measured).
- **Oracle Arm:** no risk (assessment).
- **Retention potential:** Medium (assessment).
- **Rights and monetization:** procedural layers are original; image layers inherit their source licence.
- **Automation:** fully automatic for procedural scenes; image cut-outs need a background-removal step.

## Style profiles: data, maps and explainers

These six styles turn real information into motion: the most defensible kind of original content, provided every number comes from a cited source. Four were rendered for this report.

### 8. Data story and chart race (tested)

- **Quality and range:** bars, lines or dots build towards one finding; races show rankings changing over time. Range comes from chart type, annotation and pacing.
- **Building blocks:** D3 scales and shapes (ISC licence), SVG in Remotion.
- **Render cost:** 1.2 s (measured).
- **Oracle Arm:** no risk (assessment).
- **Retention potential:** High; viewers wait to see who wins or where the line ends (assessment).
- **Rights and monetization:** data must be real and cited; the test render used labelled illustrative values. Public statistics (World Bank, Our World in Data, national statistics offices) need per-source licence checks (not verified here).
- **Automation:** fully automatic once a dataset is fetched; the LLM picks the finding and the chart type from a small menu.

### 9. Map and globe story (tested)

- **Quality and range:** rotating globes, routes, highlighted countries, zooms between places. Strong for geography, history and news.
- **Building blocks:** d3-geo projections and world-atlas boundaries drawn as SVG (tested); the remotion-maps skill uses MapLibre GL with Turf.js.
- **Render cost:** 1.6 s for SVG globes (measured). MapLibre needs WebGL and Remotion's maps guide renders it at concurrency 1, so it is much slower on a CPU-only VM (verified guidance; speed not measured).
- **Oracle Arm:** SVG maps have no risk. MapLibre on software WebGL is untested.
- **Retention potential:** Medium to High (assessment).
- **Rights and monetization:** OpenStreetMap's public tile servers forbid prefetching, bulk downloads and offline use, so FACTORY must not render videos from them (verified). Natural Earth data is public domain (verified); world-atlas packages derived boundaries.
- **Automation:** fully automatic from place names, coordinates and a route.

### 10. Timeline and history (tested)

- **Quality and range:** a scrolling line of dated events with a focused current card. Editorial feel; works with archive images.
- **Building blocks:** Remotion, serif display font, optional public-domain images.
- **Render cost:** 1.3 s (measured).
- **Oracle Arm:** no risk (assessment).
- **Retention potential:** Medium (assessment).
- **Rights and monetization:** dates and facts must be verified. The test used six Moon landing milestones.
- **Automation:** fully automatic from a verified list of dated events.

### 11. Scale and comparison

- **Quality and range:** objects drawn to true relative size, side-by-side "X vs Y" panels, or a camera zooming out through orders of magnitude.
- **Building blocks:** SVG shapes, D3 scales, icon sets, Remotion camera moves.
- **Render cost:** about 1.2–1.6 s (assessment).
- **Oracle Arm:** no risk (assessment).
- **Retention potential:** High; the reveal of the final size is a built-in payoff (assessment).
- **Rights and monetization:** clean if visuals are drawn; measurements must be cited.
- **Automation:** fully automatic from a table of items and sizes.

### 12. Simulation explainer

- **Quality and range:** physics, probability or growth simulated step by step: falling objects, spreading networks, compound interest. Each run is unique.
- **Building blocks:** deterministic simulation in plain TypeScript, precomputed per frame and drawn in SVG; Manim Community (MIT, Python) for math-heavy scenes.
- **Render cost:** SVG similar to generative art, about 2 s (assessment).
- **Oracle Arm:** plain code has no risk; Manim needs Cairo and Pango, untested on Arm.
- **Retention potential:** Medium to High (assessment).
- **Rights and monetization:** fully original.
- **Automation:** templates per simulation type; parameters from the script. Results must be deterministic so the narration matches.

### 13. 3D object and scene (tested)

- **Quality and range:** lit, rotating 3D models and simple scenes. Most premium-looking style here.
- **Building blocks:** @remotion/three with React Three Fiber and three.js; CC0 models where available.
- **Render cost:** 4.4 s (measured, software WebGL via `--gl=swangle`), about three times the 2D styles.
- **Oracle Arm:** software WebGL should work on Arm Chrome but is untested; Remotion's docs warn CPU-only rendering of WebGL "might be slow" (verified).
- **Retention potential:** Medium to High (assessment).
- **Rights and monetization:** procedural geometry is original; downloaded models need per-model licences.
- **Automation:** procedural shapes are easy to automate; scenes needing many models are not. Use sparingly as accent shots.

## Style profiles: footage, archive, audio and generated images

These six styles depend on media FACTORY did not make, so licence and originality risks rise. Two were tested: a narrated audiogram with word captions, and an FFmpeg Ken Burns pan.

### 14. Stock-footage narrative

- **Quality and range:** real-world clips with narration and captions; looks like a mini documentary. Range is limited by what the stock libraries hold.
- **Building blocks:** Pexels and Pixabay; Remotion `<Video>` from @remotion/media; FFmpeg for trims.
- **Render cost:** not measured; video decoding adds cost over pure graphics (assessment).
- **Oracle Arm:** Remotion's FFmpeg and compositor ship as native Arm64 binaries (verified).
- **Retention potential:** Medium; the format is common, so the script must stand out (assessment).
- **Rights and monetization:** **Pexels has paused issuing new API keys** (verified, Dec 2026). Pixabay forbids systematic or bulk downloading and use "in a political context" (verified). Identifiable people and logos carry third-party rights on both. YouTube's spam policy names "repetitive AI generated imagery" read over AI scripts, and stock-clip slideshows sit close to that line.
- **Automation:** search by keywords from the script, but a human-quality pick needs visual checking; at low volume, a person can approve clip choices.

### 15. Public-domain archive documentary (Ken Burns tested)

- **Quality and range:** slow pans and zooms over archive photos, maps and paintings, with narration and captions. Credible and calm; suits history and science.
- **Building blocks:** FFmpeg `zoompan` and `drawtext` (tested), or Remotion transforms; sources such as NASA and Wikimedia Commons.
- **Render cost:** FFmpeg rendered 10 s of 1080x1920 Ken Burns in 4.1 s, or 0.4 s per video second (measured): the cheapest style tested.
- **Oracle Arm:** FFmpeg runs natively on Arm (verified binaries).
- **Retention potential:** Medium to High in history niches (assessment).
- **Rights and monetization:** NASA material is generally not copyrighted in the US, but NASA logos and current staff are restricted and endorsement must not be implied (verified). Wikimedia Commons licences differ per file, and share-alike files can bind the video (verified). The Smithsonian, Met and Prelinger terms could not be read.
- **Automation:** search archives by topic, keep only files whose licence field is public domain or CC0, and log each licence with the video.

### 16. Audiogram with word captions (tested)

- **Quality and range:** narration with animated word-by-word captions and an audio visualiser. Simple; works for quotes, stories and commentary.
- **Building blocks:** Kokoro-82M voice, whisper.cpp word timings, @remotion/captions, @remotion/media-utils `visualizeAudio`.
- **Render cost:** a full 15 s clip rendered in 16.2 s at concurrency 2, 1.08 s per video second (measured).
- **Oracle Arm:** whisper.cpp supports Arm NEON (verified); Kokoro on Arm untested.
- **Retention potential:** Low to Medium on its own (assessment). Better as a building block inside other styles.
- **Rights and monetization:** voice and visuals are original. A generic synthetic narrator is not covered either way by YouTube's disclosure page (verified).
- **Automation:** fully automatic; this was the full voice, caption and render chain, run end to end.

### 17. Music visualiser and ambient loop

- **Quality and range:** procedural visuals reacting to music. Can be beautiful; offers little information.
- **Building blocks:** `visualizeAudio`, generative art, licensed music.
- **Render cost:** about 1.3–2 s (assessment from the audiogram and generative tests).
- **Oracle Arm:** no risk (assessment).
- **Retention potential:** Low (assessment).
- **Rights and monetization:** high risk. Music libraries' terms differ by platform: YouTube's Audio Library is cleared for YouTube monetization but says nothing about TikTok (verified). Endless near-identical loops fit YouTube's "inauthentic content" description.
- **Automation:** easy, which is part of the problem. Not recommended as a main format.

### 18. Locally generated still images

- **Quality and range:** AI-generated illustrations animated with parallax or Ken Burns. High range in theory.
- **Building blocks:** stable-diffusion.cpp (MIT) running SDXL-Turbo or FLUX.1-schnell.
- **Render cost:** not measured. FLUX.1-schnell has 12 billion parameters, so CPU generation on 2 Arm cores is likely very slow (assessment).
- **Oracle Arm:** stable-diffusion.cpp lists x86 CPU optimisations only (verified); Arm untested.
- **Retention potential:** Medium (assessment).
- **Rights and monetization:** FLUX.1-schnell is Apache 2.0 (verified). SDXL-Turbo's card points commercial users to Stability's licence (verified; terms not read). Realistic AI scenes need YouTube's synthetic-content disclosure (verified, first report).
- **Automation:** possible, but generation time and quality control make it a Phase 4 experiment at most.

### 19. Text story over gameplay or unrelated footage (rejected)

- **Why it is listed:** it is the most common automated Shorts format.
- **Why it is rejected:** YouTube excludes compilations and reuploaded content without original additions from Shorts monetization, and its reused-content policy covers content "downloaded or copied from another online source" (verified). Gameplay footage also carries publisher rights. TikTok's 2020 explanation says it does not recommend duplicated content (verified).

## Test renders

Ten styles were built as Remotion compositions in the test project (`/home/user/my-video`) and rendered at 1080×1920, 30 fps, on a 4-core x86 container with no GPU. These are measurements, not estimates; the Oracle Arm machine has not been tested yet.

Render speed, seconds of rendering per second of finished 1080x1920 video (4-core x86, no GPU; measured):

| Test | s per video s |
| --- | --- |
| 3D object (CPU WebGL, `--gl=swangle`) | 4.40 |
| Generative-art essay | 1.89 |
| Kinetic typography | 1.60 |
| Map and globe | 1.57 |
| Procedural parallax | 1.44 |
| Quiz | 1.35 |
| Audiogram | 1.32 |
| Timeline | 1.27 |
| Data race | 1.23 |
| Code walkthrough | 1.22 |
| Audiogram, full 15 s, concurrency 2 | 1.08 |
| Audiogram, full 15 s, concurrency 4 | 0.78 |
| FFmpeg Ken Burns, 10 s (no browser) | 0.41 |

The first ten rows are 90-frame tests at concurrency 2; the last three are full-length renders.

Every 2D style rendered a minute of video in under two minutes at concurrency 2, and a full-length render at concurrency 4 ran faster than real time. 3D through CPU WebGL (`--gl=swangle`) is the slow style and the first to test on Arm.

**Voice and captions, same machine:**

| Step | Tool | Result |
| --- | --- | --- |
| Narration, 14.7 s of audio | Kokoro-82M fp32 (kokoro-js) | 2.9 s to generate after a 3.9 s model load |
| Narration, same text | Kokoro-82M q8 | 7.9 s after a 2.2 s load: the smaller model was slower here |
| Word timings | whisper.cpp base.en | 2.8 s for the 14.7 s clip; 68 s one-time build |
| Loudness normalisation | FFmpeg loudnorm | 0.3 s |
| Bundling the Remotion project | Remotion bundler | 3–16 s, once per batch |

**What this means for cost.** At these speeds a 4-core machine renders an hour of finished Shorts in roughly 1.2 to 1.9 hours at concurrency 2, and faster at concurrency 4, so rendering, voice and captions cost nothing beyond the free-tier machine. The binding limit is CPU time, not money.

**Contact sheet of the ten test renders:**

![Contact sheet: one frame from each of the ten test renders](assets/style-sheet.png)

## Oracle Arm compatibility

The whole Remotion rendering chain exists as native Arm64 Linux binaries. This settles the open question in the first report about whether Remotion's FFmpeg ships for Arm. What remains unknown is speed on Oracle's cores, not compatibility.

| Component | Check run for this report | Result | Status |
| --- | --- | --- | --- |
| Remotion compositor and FFmpeg | Downloaded `@remotion/compositor-linux-arm64-gnu` 4.0.549 from npm and inspected the files | Contains `ffmpeg`, `ffprobe` and `remotion` as "ELF 64-bit, ARM aarch64" executables, plus FFmpeg libraries | Verified |
| glibc needed by those binaries | Read symbol versions with `objdump` | FFmpeg needs glibc 2.17; the compositor needs 2.25 | Verified |
| Chrome Headless Shell for Arm | Requested the URL Remotion 4.0.549 builds for linux-arm64 | `remotion.media` serves a 100 MB Arm64 build (HTTP 200), used when glibc is 2.35 or newer; Google's Chrome for Testing also has one (130 MB) | Verified |
| Kokoro TTS | Runs on onnxruntime via kokoro-js | Arm support not checked | Assumption: test |
| whisper.cpp | Project documentation | Optimised with Arm NEON; official linux/arm64 image | Verified (first report) |
| Software WebGL for 3D and MapLibre | Remotion docs recommend `swangle` without a GPU | Worked on x86; Arm untested | Assumption: test |
| Manim (Python) | Install docs | Needs Cairo, Pango and a C compiler; Arm not stated | Assumption: test |
| stable-diffusion.cpp | Repository | CPU optimisations listed for x86 only | Not suitable without testing |

**Lesson from the test runs (measured):** Remotion's Google Fonts loader fetched every weight and subset at render time and timed out after 30 s. Headless Chrome also bypassed this workspace's network proxy. Self-hosting the font files fixed both. FACTORY should bundle all fonts, images and data locally so a render never depends on the network.

## Open-source toolbox

Remotion plus a handful of permissively licensed libraries covers every recommended style. Other animation engines are worth knowing but add a second toolchain without adding a style Remotion cannot already make.

### Rendering and animation engines

| Tool | Licence | Headless video | Fit for FACTORY |
| --- | --- | --- | --- |
| [Remotion](https://www.remotion.dev/docs/license) and its packages (three, noise, paths, shapes, transitions, captions, media-utils) | Free for individuals and teams of up to 3, including automation | Yes | Core engine (verified, tested) |
| [FFmpeg](https://ffmpeg.org/ffmpeg-filters.html) filters: zoompan, drawtext, xfade, showwaves | LGPL/GPL | Yes | Finishing, Ken Burns, loudness (tested) |
| [Revideo](https://github.com/redotvideo/revideo) | MIT | Yes, `renderVideo()` | Alternative engine; sends anonymous telemetry unless disabled |
| [Motion Canvas](https://github.com/motion-canvas/motion-canvas) | MIT | Not documented | Editor-first; less suited to automation |
| [Manim Community](https://github.com/ManimCommunity/manim) | MIT | Yes (Python, Cairo) | Math scenes; project says it is mid-refactor and not accepting features |
| [Theatre.js](https://github.com/theatre-js/theatre) | Core Apache 2.0, Studio AGPL | Via browser | Development moved private before 1.0; avoid for now |
| Blender | Not verified (site refused access) | Yes | Too heavy for 2 cores; not assessed |

### Graphics libraries used inside Remotion

| Library | Licence | Use |
| --- | --- | --- |
| [D3](https://github.com/d3/d3) (scales, shapes, geo) | ISC | Charts and map projections (tested) |
| world-atlas (boundaries derived from Natural Earth) | ISC | Country shapes for SVG maps (tested; licence from package metadata) |
| [MapLibre GL JS](https://github.com/maplibre/maplibre-gl-js) | BSD-3-Clause | Detailed vector maps; needs WebGL |
| three.js with React Three Fiber | MIT | 3D scenes (tested) |
| [p5.js](https://github.com/processing/p5.js) | LGPL-2.1 | Creative coding; optional |
| [Rive runtime](https://github.com/rive-app/rive-wasm) | MIT | Designer-made interactive animations; free exports show a Rive splash |
| kokoro-js | Apache 2.0 | Local narration (tested) |
| whisper.cpp | MIT | Word timings (tested) |

### Free asset libraries

| Source | Licence | Monetized video | Automation limits | Status |
| --- | --- | --- | --- | --- |
| [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) | Public domain | Yes; credit optional | None | Verified |
| [NASA images and media](https://www.nasa.gov/nasa-brand-center/images-and-media/) | Generally not copyrighted in the US | Yes, if no endorsement is implied; no NASA logos or current staff | No API on that page | Verified |
| [Wikimedia Commons](https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia) | Per file (CC BY, CC BY-SA, public domain…) | Per file; people may need consent | Filter by licence field | Verified |
| [Pexels](https://www.pexels.com/license/) | Pexels licence; no attribution needed | Yes; no unaltered resale; care with people | **New API keys paused**; 200 requests an hour | Verified |
| [Pixabay](https://pixabay.com/service/license-summary/) | Pixabay Content License | Yes, as part of a new work; no political use | **Bulk and systematic downloading forbidden** | Verified |
| [Unsplash](https://unsplash.com/license) | Unsplash licence | Yes | API guidelines say "non-automated" use | Verified |
| [Freesound](https://freesound.org/help/faq/) | Per sound: CC0, CC BY, CC BY-NC | CC0 and CC BY only; never NC | Data packs advised for volume | Verified |
| [YouTube Audio Library](https://support.google.com/youtube/answer/3376882) | YouTube terms | Yes on YouTube; other platforms not stated | Download in YouTube Studio only | Verified |
| [LottieFiles](https://lottiefiles.com/page/license) | Lottie Simple License | Allowed, but redistribution must carry the same terms | None stated | Verified; rendered-video status unclear |
| [OpenStreetMap tiles](https://operations.osmfoundation.org/policies/tiles/) | ODbL data | Data yes; public tile servers no | Prefetch, bulk and offline use forbidden | Verified |
| Smithsonian, The Met, Prelinger, Openverse, Google Fonts | Pages could not be read | — | — | Not verified |

**Fonts:** the fonts used in the tests come from Google Fonts. They are normally under the SIL Open Font License, which permits commercial use. The licence page could not be read, so check each font's licence file before use.

## The originality engine

Automated channels look repetitive when the same layout, palette, music and voice return every day. FACTORY avoids that by separating what a video says from how it looks, and choosing the look afresh for each video from a large set of parts.

```mermaid
flowchart TB
  A["Topic and facts<br/>Intelligence picks a topic; every fact carries its source"] --> B["Story shape<br/>reveal, countdown, myth vs fact, race, journey or comparison"]
  B --> C["Art direction<br/>style, palette, type pairing, motion, music and voice from rotation"]
  C --> D["Scene plan<br/>JSON checked against a schema; code fills it wherever it can"]
  D --> E["Render<br/>seeded procedural parts, so no two renders draw the same frames"]
  E --> F{"Diversity check<br/>style, palette, music, voice and frames vs recent videos"}
  F -- "too similar: change style, palette or music" --> C
  F -- passes --> G["Owner approval<br/>nothing is published publicly until the owner approves it"]
```

A plan that is too close to recent videos goes back to art direction; only a plan that passes reaches you.

**How it avoids templates:**

- **A style is a grammar, not a template.** Each style is a set of components (title, chart, map, caption layer, transition) with parameters: palette, type pairing, pacing, camera moves and a random seed. The test compositions already work this way; the generative essay takes a seed and draws different flow fields from it.
- **Styles combine.** A map story can open with kinetic type and end on a quiz. Mixing components from the seven launch styles gives far more distinct videos than seven fixed templates.
- **The plan is data.** One small LLM call writes the script and a JSON scene plan: beats, and which component shows each beat. Code validates the plan, picks the assets and renders it. Everything repetitive is code, as the brief asks.
- **Rotation memory.** A small database stores a fingerprint of each published video: style, palette, font pair, music track, voice, story shape, and perceptual hashes of sampled frames. The planner picks the least recently used options, and the check rejects a plan too close to recent videos. (Design only; not yet tested.)
- **Human taste where it matters.** Palettes, font pairings and motion presets are designed once and reviewed by you; the machine only combines approved parts.
- **Original substance, not only original visuals.** Each video carries its own research, script and data. YouTube's reused-content rule looks for that added value; visual variety alone does not satisfy it.

## Retention: what the platforms say

Neither platform publishes a formula for Shorts retention, so FACTORY must learn it from its own analytics. The official statements below are what is verified; everything about hooks and loops beyond them is an assumption to test.

| Platform statement | Source | Status |
| --- | --- | --- |
| Shorts views count every start or replay with no minimum watch time; YPP eligibility and Shorts revenue use "engaged views" instead | [YouTube: creating Shorts](https://support.google.com/youtube/answer/10059070) | Verified |
| YouTube's Shorts "Get feedback" tool analyses a video's hook and pacing | Same page | Verified |
| Retention reports show spikes where viewers rewatch or share and dips where they skip; dips appear only on videos of 60 s or more | [YouTube: audience retention](https://support.google.com/youtube/answer/9314415) | Verified |
| Recommendations use viewing behaviour, likes, dislikes, subscriptions, survey feedback, and channel reputation and quality | [How YouTube works](https://www.youtube.com/howyoutubeworks/product-features/recommendations/) | Verified |
| Finishing a video is weighted more than weak signals; replays are an early signal; follower count is not a direct factor | [TikTok newsroom, 2020](https://newsroom.tiktok.com/en-us/how-tiktok-recommends-videos-for-you) | Verified (dated) |
| The For You feed generally avoids two videos in a row with the same sound or creator, and does not recommend duplicated content | Same page | Verified (dated) |
| Recommendation eligibility rules took effect 24 September 2026; creators can see in analytics if a video was made ineligible | [TikTok For You feed standards](https://www.tiktok.com/community-guidelines/en/fyf-standards) | Verified |

**Design rules for retention (assumptions to test in Phase 2):**

1. Show the payoff question in the first second, in words on screen and in the voice.
2. End on the answer or reveal, so finishing the video is rewarded.
3. Keep visual change every 1–2 seconds; the tested styles all animate continuously.
4. Build in a natural rewatch: quizzes and races reward a second viewing.
5. Measure, don't guess: FACTORY logs style, hook type, length and pacing for each video, then compares engaged views and average view duration by style.

## Copyright and monetization

The safest pixel is one FACTORY draws itself. Every style recommended for launch is built from code, public-domain data and permissively licensed libraries, so no third-party footage or photo is needed.

**Platform rules that shape the styles (verified on the pages linked):**

- YouTube's [reused content rule](https://support.google.com/youtube/answer/1311392) requires a channel to add significant original commentary or change to anything it did not make; it applies to the whole channel, not one video.
- [Shorts monetization](https://support.google.com/youtube/answer/12504220) excludes non-original Shorts such as unedited clips and re-uploads.
- YouTube's [spam policy](https://support.google.com/youtube/answer/2801973) names content that is mass-produced or repetitive. This is the main reason the originality engine below exists.
- YouTube asks creators to [disclose realistic altered or synthetic content](https://support.google.com/youtube/answer/14328491); TikTok has an [AI-generated content label](https://support.tiktok.com/en/account-and-privacy/personalized-ads-and-data/ai-generated-content). Whether a synthetic narrator over animated graphics needs a label is an assumption to settle per video: FACTORY should default to labelling.

**Assets by source:**

| Source | Licence or terms | Automated use | FACTORY verdict |
| --- | --- | --- | --- |
| Code-drawn visuals (Remotion, noise, three.js) | FACTORY's own work; libraries MIT, ISC or Apache-2.0 | Yes | Default for every style |
| [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) and world-atlas | Public domain; world-atlas ISC | Yes | Use for all maps |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) data | ODbL, attribution required | Data yes; the [tile servers](https://operations.osmfoundation.org/policies/tiles/) forbid bulk prefetch | Render own map from vector data; never scrape tiles |
| [NASA](https://www.nasa.gov/nasa-brand-center/images-and-media/) media | Generally not copyrighted; no logos, no implied endorsement | Yes, with care | Good for space topics; credit NASA |
| [Wikimedia Commons](https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia) | Per file (public domain to CC BY-SA) | Yes, if each file's licence is logged | Use selectively; credit per file |
| [Freesound](https://freesound.org/help/faq/) | CC0 or CC BY usable; NC not for monetized use | Yes | Sound effects; skip NC files |
| YouTube Audio Library | Copyright-safe on YouTube; other platforms not stated | Manual library | YouTube only, until terms for TikTok are confirmed |
| [Pexels](https://www.pexels.com/api/) | Free licence | New API keys paused (verified) | Do not depend on it (this changes the first report) |
| [Pixabay](https://pixabay.com/service/license-summary/) | Free licence | Terms forbid systematic or bulk download | Avoid in automation |
| [Unsplash](https://help.unsplash.com/en/articles/2511245-unsplash-api-guidelines) | Free licence | API guidelines restrict automated use | Avoid in automation |
| [LottieFiles](https://lottiefiles.com/page/license) animations | Free licence with conditions | Per file | Prefer FACTORY's own animations |
| Fonts (Anton, Inter, Space Grotesk, JetBrains Mono, Playfair Display) | SIL Open Font License (assumption: Google Fonts page did not load; check each font's licence file) | Yes | Self-host the files, as the test project does |
| Kokoro voices | Apache-2.0 model | Yes | Synthetic voice; label as above |

**Licence log.** Each asset a render uses gets one record: source URL, licence, author, date fetched, attribution text and file hash. The render step refuses to start if any asset lacks a record, and the upload step writes the required credits into the description. This turns copyright compliance from a judgement into a check.

## Recommendations

**Launch set (Phase 1, Shorts and TikTok).** Seven styles that are fully code-drawn, tested here, and different enough from each other to rotate:

1. Kinetic typography (#1), for quotes, facts and hooks.
2. Data story and chart race (#8), from public datasets.
3. Map and globe story (#9), from Natural Earth.
4. Quiz and challenge (#4), which builds in a rewatch.
5. Timeline and history (#10).
6. Scale and comparison (#11), built from the same parts as #8 and #13.
7. Generative-art essay (#6), with a narrated script.

Audiogram captions (#16) are not a style on their own: they are a caption layer that every launch style uses.

**Phase 2.** Icon explainer (#2), whiteboard drawing (#3), simulation explainer (#12), 3D scene (#13) once Oracle render speed is known, procedural parallax (#7) and code walkthrough (#5) for a technology channel.

**Phase 3 (long-form).** Public-domain archive documentary (#15), after a licence review of each archive.

**Phase 4 (experiment only).** Locally generated stills (#18), if Arm CPU generation proves fast enough.

**Do not build.** Stock-footage narrative (#14) depends on APIs that restrict automation; music visualiser loops (#17) carry high music-rights and repetition risk; text over gameplay (#19) is rejected as reused content.

**Tests to run on the Oracle Arm machine before building (no cost on the free tier):**

| Test | Why | Pass mark |
| --- | --- | --- |
| Render each launch style for 90 frames at concurrency 2 and 4 | The numbers here are from a 4-core x86 machine | 1 minute of video renders in under 5 minutes |
| ThreeD with `--gl=swangle` | CPU WebGL was the slowest style here (4.4 s per video second) | Renders without errors |
| Kokoro fp32 and q8 | Speed on Arm is unmeasured | Faster than real time |
| whisper.cpp build and base.en | Same | 15 s of audio in under 10 s |
| Chrome headless shell arm64 | Remotion's download exists (verified) but has not been run | Launches and renders a still |

**Decisions for you:**

- Replace the Pexels dependency in the first report with code-drawn visuals and public-domain sources, as above.
- Whether to label every video that uses a synthetic voice (recommended).

## Sources

**Local checks (this session, 4-core x86 container, no GPU).** Remotion 4.0.549 renders of 10 test compositions; Kokoro-82M via kokoro-js; whisper.cpp base.en; FFmpeg 6.1.1; npm package licences read from each package; `@remotion/compositor-linux-arm64-gnu@4.0.549` unpacked and its binaries inspected; Chrome headless shell arm64 download URLs checked.

**Platform policies.** [YouTube channel monetization policies](https://support.google.com/youtube/answer/1311392) · [Shorts monetization](https://support.google.com/youtube/answer/12504220) · [Spam and deceptive practices](https://support.google.com/youtube/answer/2801973) · [Altered or synthetic content](https://support.google.com/youtube/answer/14328491) · [Creating Shorts](https://support.google.com/youtube/answer/10059070) · [Audience retention](https://support.google.com/youtube/answer/9314415) · [How YouTube recommendations work](https://www.youtube.com/howyoutubeworks/product-features/recommendations/) · [TikTok: how recommendations work (2020)](https://newsroom.tiktok.com/en-us/how-tiktok-recommends-videos-for-you) · [TikTok For You feed standards](https://www.tiktok.com/community-guidelines/en/fyf-standards) · [TikTok AI-generated content](https://support.tiktok.com/en/account-and-privacy/personalized-ads-and-data/ai-generated-content)

**Asset licences.** [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) · [OpenStreetMap copyright](https://www.openstreetmap.org/copyright) · [OSM tile policy](https://operations.osmfoundation.org/policies/tiles/) · [NASA images and media](https://www.nasa.gov/nasa-brand-center/images-and-media/) · [Wikimedia Commons reuse](https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia) · [Freesound FAQ](https://freesound.org/help/faq/) · [Pexels API](https://www.pexels.com/api/) · [Pixabay licence](https://pixabay.com/service/license-summary/) · [Pixabay terms](https://pixabay.com/service/terms/) · [Unsplash API guidelines](https://help.unsplash.com/en/articles/2511245-unsplash-api-guidelines) · [LottieFiles licence](https://lottiefiles.com/page/license) · [Smithsonian Open Access](https://www.si.edu/openaccess) (did not load) · [Met image policy](https://www.metmuseum.org/policies/image-resources) (did not load) · [Prelinger Archives](https://archive.org/details/prelinger) (did not load) · [Openverse](https://openverse.org/about) (did not load)

**Tools.** [Remotion licence FAQ](https://www.remotion.dev/docs/license/faq) · [Remotion GL options](https://www.remotion.dev/docs/gl-options) · [@remotion/three](https://www.remotion.dev/docs/three) · [@remotion/noise](https://www.remotion.dev/docs/noise) · [Remotion maps](https://www.remotion.dev/docs/maps) · [Remotion audio visualisation](https://www.remotion.dev/docs/audio/visualization) · [Remotion captions](https://www.remotion.dev/docs/captions) · [Remotion Chrome headless shell](https://www.remotion.dev/docs/chrome-headless-shell) · [Remotion performance](https://www.remotion.dev/docs/performance) · [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) · [whisper.cpp](https://github.com/ggml-org/whisper.cpp) · [FFmpeg filters](https://ffmpeg.org/ffmpeg-filters.html) · [Revideo](https://github.com/redotvideo/revideo) · [Motion Canvas](https://github.com/motion-canvas/motion-canvas) · [Manim](https://github.com/ManimCommunity/manim) · [Theatre.js](https://github.com/theatre-js/theatre) · [MapLibre GL JS](https://github.com/maplibre/maplibre-gl-js) · [D3](https://github.com/d3/d3) · [p5.js](https://github.com/processing/p5.js) · [Rive](https://github.com/rive-app/rive-wasm) · [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp) · [FLUX.1-schnell](https://huggingface.co/black-forest-labs/FLUX.1-schnell) · [SDXL-Turbo](https://huggingface.co/stabilityai/sdxl-turbo) · [Blender](https://www.blender.org/download/) (did not load)
