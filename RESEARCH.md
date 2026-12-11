# Research

Verified findings, measurements, corrections and sources for FACTORY. Full reports:

- [Feasibility research report](docs/research/2026-12-10-research-report.md) (Claude, 2026-12-10): hosting, stack, publishing, policy, costs, risks, roadmap.
- [Video production styles](docs/research/2026-12-10-video-styles.md) (Claude, 2026-12-10): 19 styles, 10 test renders, originality, retention, copyright.
- [Character system](docs/research/2026-12-11-character-system.md) (Claude, 2026-12-11): rig, lip sync, identity lock, screen tests, measurements.
- [Image-generation studio](docs/research/2026-12-11-image-pipeline.md) (Claude, 2026-12-11): open anime and cinematic models, licences, compute and costs, identity, image-to-video, automatic QA, CPU prototype.
- [Storytelling engine](docs/research/2026-12-11-storytelling-engine.md) (Claude, 2026-12-11): animated story direction, beat sheets, lighting, procedural sound, free assets, anime look, pilot episode.

Labels: **Verified** = on the provider's own page (linked) · **Reported** = third party · **Assumption** = estimate or judgment · **Measured** = run by an assistant, with machine and method stated. Pages were read on the date of the report; re-check before relying on them (T-008).

## Key findings

| Topic | Finding | Status |
| --- | --- | --- |
| Hosting | Oracle Always Free Arm gives one VM of 2 OCPUs and 12 GB (not the 4/24 older guides cite) | Verified |
| Hosting | Remotion needs glibc 2.35+: Ubuntu 22.04/24.04 works, Oracle Linux 8/9 does not | Verified |
| Arm | `@remotion/compositor-linux-arm64-gnu@4.0.549` contains native aarch64 ffmpeg, ffprobe and compositor binaries | Measured (package unpacked and inspected) |
| Arm | Remotion's Chrome headless shell for Linux arm64 downloads (HTTP 200, about 100 MB) | Measured; not yet run on Arm |
| Licence | Remotion is free for an individual or a team of up to 3, including automated commercial rendering | Verified |
| Voice | Kokoro-82M is Apache-2.0 and runs locally through kokoro-js | Verified |
| Captions | whisper.cpp is MIT and gives word-level timings | Verified |
| YouTube | Uploads by API: 100 a day on the default quota; public uploads no longer need an audit (since 2 Nov 2026); scheduled release supported | Verified |
| YouTube | Reused content needs significant original commentary or change; inauthentic (mass-produced, repetitive) content is not monetizable; spam policy names repetitive AI imagery with AI-read scripts | Verified |
| YouTube | Shorts monetization excludes non-original Shorts; views count every start or replay, revenue uses engaged views | Verified |
| YouTube | Realistic altered or synthetic content must be disclosed | Verified |
| TikTok | Unaudited API apps can post only as "Only me"; the audit excludes single-owner upload tools | Verified |
| TikTok | Completion and replays are strong signals; duplicated content is not recommended (2020 newsroom post) | Verified (dated) |
| TikTok | For You feed eligibility standards took effect 24 Sep 2026 | Verified |
| TikTok | AI-generated content label exists | Reported (page linked, not fully read) |
| Metricool | Free plan auto-publishes up to 20 posts a month; server-side API is on Advanced (from $53/month); free MCP route contradictory | Partly verified (T-006) |
| Costs | About $1–$5 a month, almost all AI text generation | Assumption (prices verified, volumes assumed) |

## Key findings: image-generation studio (2026-12-11)

| Topic | Finding | Status |
| --- | --- | --- |
| Licences | Commercial use allowed: Animagine XL 4.0 (RAIL++-M), Illustrious XL v2.0 (OpenRAIL-M), Qwen-Image, Qwen-Image-Edit-2509/2511, Qwen-Image-2512, Z-Image, FLUX.2 klein 4B, Wan 2.2 (I2V, TI2V, Animate-2, S2V), Index-AniSora (all Apache 2.0 except the first two) | Verified (model cards) |
| Licences | Not for commercial use or conditional: NoobAI-XL (Fair AI licence), Qwen-Image-2.1 (research only), FLUX.2 dev, FLUX.1 Kontext dev, Ideogram 4.6 dev; MiniMax H3 and H3-Image, LTX-2.x and Vidu S3 have revenue-gated community licences | Verified (model cards) |
| Compute | Oracle Always Free has no GPU; Modal Starter gives $30 of compute a month, per-second billing (L4 about $0.74/h) | Verified (Modal pricing page) |
| Compute | RTX 4090 rental about $0.30–$0.50/h (Vast.ai, RunPod Community); Cloudflare Workers AI free tier about 170–230 FLUX schnell images a day | Reported |
| Speed | Animagine XL 4.0 on 4 CPU cores with AMX bf16: 7.4 s per step, about 3.5 min per 832×1216 image | Measured |
| QA | Anime aesthetic, tagger adherence, head and hand detection, CCIP identity and known-character detection run on CPU (dghs-imgutils, MIT) | Measured |
| YouTube | Monetisation policy lists "using AI to visualize a unique character and narrative you invented" as allowed; mass-produced template AI content is not | Verified ([policy](https://support.google.com/youtube/answer/1311392)) |
| Copyright | Purely prompt-generated images are not protected in the US; human selection and modification can be | Reported (Copyright Office report summaries) |

## Key findings: storytelling direction (2026-12-11)

| Topic | Finding | Status |
| --- | --- | --- |
| Story engine | A 45 s animated horror pilot with camera moves, transitions, lighting, a twist and a synthesised soundtrack renders at 1.50 s per video second (4 cores, concurrency 4, peak +2.1 GB) | Measured |
| Sound | Rain, drone, thunder, buzz, heartbeat, knocks, static and a sting synthesised by FFmpeg in 0.9 s; no licence needed | Measured |
| YouTube | Family-targeted content with mature themes (including violent cartoons aimed at children) is not allowed; horror must be "not made for kids" | Verified ([policy](https://support.google.com/youtube/answer/2801999)) |
| Originality | The owner's anime reference resembles Gon Freecss (Hunter × Hunter); use the style, not the design | Reported (Wikipedia, fandom wiki) |
| Assets | Kenney and Poly Haven are CC0 | Verified |
| Assets | ambientCG and FreePD CC0; Sonniss GDC bundles royalty-free without attribution; Incompetech needs credit | Reported |
| Voice | Chatterbox: MIT, emotion-intensity control, watermark | Reported (T-033) |
| Voice | Kokoro has no emotion control and no child voices | Measured (voice list and pilot) |
| Pinterest | Not reachable with the research tools available; use only as a private mood board, never as an asset source | Measured (no results returned) |

## Measurements (4-core x86 container, no GPU, Remotion 4.0.549, FFmpeg 6.1.1)

| Item | Result |
| --- | --- |
| Render, 2D styles, 90 frames at concurrency 2 | 1.22–1.89 s per second of 1080x1920 video |
| Render, 3D with CPU WebGL (`--gl=swangle`) | 4.4 s per video second |
| Render, full 15 s narrated video | 1.08 s/s at concurrency 2; 0.78 s/s at concurrency 4 |
| FFmpeg Ken Burns pan, 10 s | 0.41 s/s |
| Kokoro fp32, 14.7 s of speech | 2.9 s after a 3.9 s model load |
| Kokoro q8, same text | 7.9 s after a 2.2 s load (slower than fp32 here) |
| whisper.cpp base.en, same clip | 2.8 s; 68 s one-time build |
| Runtime Google Fonts loading | Timed out at 30 s; self-hosted fonts fixed it |

None of these were measured on Oracle Arm; that is Phase 0.

## Assets: what FACTORY may use

| Source | Verdict | Status |
| --- | --- | --- |
| Code-drawn visuals (Remotion, noise, three.js) | Default for every style | Libraries MIT/ISC/Apache-2.0, verified from packages |
| Natural Earth, world-atlas | Use for all maps | Public domain / ISC, verified |
| OpenStreetMap | Data with attribution only; never scrape tiles | Verified tile policy |
| NASA media | Use with credit; no logos or implied endorsement | Verified |
| Wikimedia Commons | Per file, with a licence record | Verified |
| Freesound | CC0 and CC BY only; no NC | Verified |
| YouTube Audio Library | YouTube only until TikTok terms are confirmed (T-005) | Verified for YouTube |
| Pexels, Pixabay, Unsplash | Not for automation (see C-001) | Verified |
| LottieFiles | Per file; prefer own animations | Verified |
| Fonts (Anton, Inter, Space Grotesk, JetBrains Mono, Playfair Display) | Self-host | Assumption: SIL OFL (T-002) |
| Smithsonian, Met, Prelinger, Openverse | Unknown | Pages did not load (T-003) |

Every asset a render uses must have a licence record: source URL, licence, author, date fetched, attribution text and file hash.

## Corrections

| ID | Date | Correction | Affects |
| --- | --- | --- | --- |
| C-001 | 2026-12-10 | Pexels has paused new API keys; Pixabay forbids systematic or bulk download; Unsplash's API guidelines restrict automated use. None is a planned automated source. | First report: production stack, costs, style library |
| C-002 | 2026-12-10 | Launch set is seven code-drawn styles, not four | First report: video style library, roadmap Phase 1 |
| C-003 | 2026-12-10 | "Footage narrative" dropped from the style library | First report: video style library |

## Disputed

None yet. Format: `| D-### | Date | Agent | Claim disputed (file and section) | Evidence and sources | Owner ruling |`

## Open questions

Tracked as research tasks T-002 to T-009 in [TASKS.md](TASKS.md).

## Sources


All pages were opened on 10 December 2026.

**First report: Hosting and production**

- [Oracle Always Free resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/resourceref.htm)
- [Remotion server-side rendering](https://www.remotion.dev/docs/ssr), [Linux dependencies](https://www.remotion.dev/docs/miscellaneous/linux-dependencies), [Chrome Headless Shell](https://www.remotion.dev/docs/chrome-headless-shell), [Docker](https://www.remotion.dev/docs/docker), [performance](https://www.remotion.dev/docs/performance)
- [Remotion license](https://www.remotion.dev/docs/license), [license FAQ](https://www.remotion.dev/docs/license/faq), [pricing](https://www.remotion.dev/license)
- [Remotion agent skills](https://www.remotion.dev/docs/ai/skills), [captions](https://www.remotion.dev/docs/captions), [install-whisper-cpp](https://www.remotion.dev/docs/install-whisper-cpp), [templates](https://www.remotion.dev/templates)
- [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M), [kokoro code](https://github.com/hexgrad/kokoro), [Piper](https://github.com/OHF-Voice/piper1-gpl), [old Piper](https://github.com/rhasspy/piper), [Chatterbox](https://github.com/resemble-ai/chatterbox), [Coqui TTS](https://github.com/coqui-ai/TTS), [whisper.cpp](https://github.com/ggml-org/whisper.cpp)
- [short-video-maker](https://github.com/gyoridavid/short-video-maker), [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo), [ShortGPT](https://github.com/RayVentura/ShortGPT), [MoneyPrinterV2](https://github.com/FujiwaraChoki/MoneyPrinterV2)
- [Pexels API](https://www.pexels.com/api/documentation/), [Pixabay API](https://pixabay.com/api/docs/)

**First report: Intelligence**

- [Google Trends API](https://developers.google.com/search/apis/trends), [Trending now RSS](https://trends.google.com/trending/rss?geo=US), [pytrends](https://github.com/GeneralMills/pytrends)
- [Hacker News API](https://github.com/HackerNews/API), [Wikimedia Analytics API](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/), [GDELT](https://www.gdeltproject.org/data.html), [GDELT DOC 2.0](https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/), [Bluesky Jetstream](https://bsky.network/docs/jetstream/), [TikTok Creative Center](https://ads.tiktok.com/business/creativecenter)

**First report: Publishing and policy**

- [YouTube videos.insert](https://developers.google.com/youtube/v3/docs/videos/insert), [quota costs](https://developers.google.com/youtube/v3/determine_quota_cost), [quota and compliance audits](https://developers.google.com/youtube/v3/guides/quota_and_compliance_audits), [videos resource](https://developers.google.com/youtube/v3/docs/videos), [revision history](https://developers.google.com/youtube/v3/revision_history), [Google OAuth 2.0](https://developers.google.com/identity/protocols/oauth2)
- [YouTube Partner Program](https://support.google.com/youtube/answer/72851), [monetization policies](https://support.google.com/youtube/answer/1311392), [altered or synthetic content](https://support.google.com/youtube/answer/14328491), [spam policy](https://support.google.com/youtube/answer/2801973)
- [TikTok Content Posting API](https://developers.tiktok.com/doc/content-posting-api-get-started), [content sharing guidelines](https://developers.tiktok.com/doc/content-sharing-guidelines), [Direct Post reference](https://developers.tiktok.com/doc/content-posting-api-reference-direct-post)
- [Metricool plans and API](https://help.metricool.com/plans-add-ons-and-api-access-explained-xux1u), [MCP limits](https://help.metricool.com/mcp-limits-and-plan-requirements-h72jg), [MCP vs API](https://help.metricool.com/mcp-vs-api-access-what-is-the-difference-5y3ib), [connecting the MCP](https://help.metricool.com/how-to-connect-metricools-mcp-eqp9h), [Free vs paid](https://help.metricool.com/main-differences-between-free-and-premium-plan-bl0v9), [TikTok publishing](https://help.metricool.com/schedule-and-post-on-tiktok-bkepi), [pricing](https://metricool.com/en/pricing/)
- Claude API prices: Anthropic's model price list as of November 2026

**First report, could not be read:** TikTok Creator Rewards and AI-content policy pages (JavaScript-only), Reddit Data API terms (access refused), oracle.com/cloud/free (access refused).


**Styles report: Local checks (this session, 4-core x86 container, no GPU).** Remotion 4.0.549 renders of 10 test compositions; Kokoro-82M via kokoro-js; whisper.cpp base.en; FFmpeg 6.1.1; npm package licences read from each package; `@remotion/compositor-linux-arm64-gnu@4.0.549` unpacked and its binaries inspected; Chrome headless shell arm64 download URLs checked.

**Styles report: Platform policies.** [YouTube channel monetization policies](https://support.google.com/youtube/answer/1311392) · [Shorts monetization](https://support.google.com/youtube/answer/12504220) · [Spam and deceptive practices](https://support.google.com/youtube/answer/2801973) · [Altered or synthetic content](https://support.google.com/youtube/answer/14328491) · [Creating Shorts](https://support.google.com/youtube/answer/10059070) · [Audience retention](https://support.google.com/youtube/answer/9314415) · [How YouTube recommendations work](https://www.youtube.com/howyoutubeworks/product-features/recommendations/) · [TikTok: how recommendations work (2020)](https://newsroom.tiktok.com/en-us/how-tiktok-recommends-videos-for-you) · [TikTok For You feed standards](https://www.tiktok.com/community-guidelines/en/fyf-standards) · [TikTok AI-generated content](https://support.tiktok.com/en/account-and-privacy/personalized-ads-and-data/ai-generated-content)

**Styles report: Asset licences.** [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) · [OpenStreetMap copyright](https://www.openstreetmap.org/copyright) · [OSM tile policy](https://operations.osmfoundation.org/policies/tiles/) · [NASA images and media](https://www.nasa.gov/nasa-brand-center/images-and-media/) · [Wikimedia Commons reuse](https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia) · [Freesound FAQ](https://freesound.org/help/faq/) · [Pexels API](https://www.pexels.com/api/) · [Pixabay licence](https://pixabay.com/service/license-summary/) · [Pixabay terms](https://pixabay.com/service/terms/) · [Unsplash API guidelines](https://help.unsplash.com/en/articles/2511245-unsplash-api-guidelines) · [LottieFiles licence](https://lottiefiles.com/page/license) · [Smithsonian Open Access](https://www.si.edu/openaccess) (did not load) · [Met image policy](https://www.metmuseum.org/policies/image-resources) (did not load) · [Prelinger Archives](https://archive.org/details/prelinger) (did not load) · [Openverse](https://openverse.org/about) (did not load)

**Styles report: Tools.** [Remotion licence FAQ](https://www.remotion.dev/docs/license/faq) · [Remotion GL options](https://www.remotion.dev/docs/gl-options) · [@remotion/three](https://www.remotion.dev/docs/three) · [@remotion/noise](https://www.remotion.dev/docs/noise) · [Remotion maps](https://www.remotion.dev/docs/maps) · [Remotion audio visualisation](https://www.remotion.dev/docs/audio/visualization) · [Remotion captions](https://www.remotion.dev/docs/captions) · [Remotion Chrome headless shell](https://www.remotion.dev/docs/chrome-headless-shell) · [Remotion performance](https://www.remotion.dev/docs/performance) · [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) · [whisper.cpp](https://github.com/ggml-org/whisper.cpp) · [FFmpeg filters](https://ffmpeg.org/ffmpeg-filters.html) · [Revideo](https://github.com/redotvideo/revideo) · [Motion Canvas](https://github.com/motion-canvas/motion-canvas) · [Manim](https://github.com/ManimCommunity/manim) · [Theatre.js](https://github.com/theatre-js/theatre) · [MapLibre GL JS](https://github.com/maplibre/maplibre-gl-js) · [D3](https://github.com/d3/d3) · [p5.js](https://github.com/processing/p5.js) · [Rive](https://github.com/rive-app/rive-wasm) · [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp) · [FLUX.1-schnell](https://huggingface.co/black-forest-labs/FLUX.1-schnell) · [SDXL-Turbo](https://huggingface.co/stabilityai/sdxl-turbo) · [Blender](https://www.blender.org/download/) (did not load)
