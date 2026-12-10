# FACTORY — research report

Dec 10, 2026 · written by Claude, exported from the original Claude Doc

> **Read with corrections.** This is the first research report, kept as written. Later research changed three points; see [RESEARCH.md](../../RESEARCH.md#corrections):
>
> - C-001: Pexels has paused new API keys, and Pixabay and Unsplash restrict automated use, so they are no longer planned asset sources.
> - C-002: the launch set is now seven code-drawn styles, not the four in "Video style library" below.
> - C-003: "Footage narrative" is dropped from the style library.


## Summary

FACTORY is technically feasible at about **$1–$5 a month** for YouTube. TikTok cannot yet be confirmed as free and fully unattended. The main threat to revenue is YouTube's policy against mass-produced AI content, not the technology, so FACTORY should be designed for fewer, distinct, fact-checked videos.

| Question | Answer | Status |
| --- | --- | --- |
| Can Oracle's free tier host it? | Yes, on one Arm VM with **2 OCPUs and 12 GB**, not the 4 / 24 that older guides cite | Verified |
| Does Remotion run there? | Yes: Arm64 Linux is supported (Ubuntu 22.04+); free for an individual, including automated commercial use | Verified |
| How fast will it render? | Unknown; must be benchmarked first | Assumption |
| Local voice and captions? | Yes: Kokoro (Apache 2.0) and whisper.cpp (MIT) | Verified licences; speed to test |
| Can YouTube publishing be automated? | Yes, free: 100 uploads a day, public uploads no longer need an audit (since 2 Nov 2026), scheduled release supported | Verified |
| Can TikTok publishing be automated directly? | No: unaudited apps post "Only me", and TikTok's audit excludes single-owner upload tools | Verified |
| Does Metricool Free allow unattended publishing from Oracle? | Not confirmed. Free auto-publishes up to 20 posts a month, but server access is verified only through the API on Advanced (from $53 a month); the free MCP route is contradictory and must be tested | Partly verified |
| Free trend data? | Yes for search, news, YouTube, Wikipedia and Bluesky; nothing permitted for TikTok trends | Verified |
| Monetization bar? | YouTube: 1,000 subscribers plus 10 million Shorts views in 90 days or 4,000 long-form hours in 12 months; TikTok rules not readable | Verified (YouTube) |

**Recommendation:** start with a two-week Phase 0 of feasibility tests, then an approval-gated MVP. It publishes to YouTube automatically and hands TikTok videos to your iPhone for one-tap posting.

## How to read this report

Every claim carries one of three labels, so the review can focus on what still needs testing.

| Label | Meaning | What to do with it |
| --- | --- | --- |
| **Verified** | Confirmed on the provider's own documentation or terms page, opened for this report and linked in Sources | Safe to design around; re-check before launch, since terms change |
| **Reported** | Stated by a third party (blog, forum, repository README), not by the provider | Treat as likely; confirm with a small test |
| **Assumption** | An estimate or design judgment, not checked against a source | Must be tested in Phase 0 before anything depends on it |

No performance, revenue or view figures in this report are measured results. Cost figures are estimates from published price lists.

## Hosting: Oracle Cloud Always Free

Oracle's free Arm allowance is now **2 OCPUs and 12 GB of memory**, half the 4 OCPU / 24 GB that older guides quote. That is enough for one render worker producing Shorts, but not for parallel rendering. ([Oracle Always Free resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/resourceref.htm))

| Resource | Free allowance | Status |
| --- | --- | --- |
| Ampere A1 (Arm) VM | 2 OCPUs, 12 GB RAM total (1,500 OCPU-hours, 9,000 GB-hours a month) | Verified |
| AMD micro VMs | 2 instances, 1/8 OCPU and 1 GB RAM each | Verified |
| Block storage | 200 GB total, boot volumes included; 5 backups | Verified |
| Object storage | 20 GB combined tiers, 50,000 requests a month (10 GB per tier on a paid account) | Verified |
| Outbound data | 10 TB a month | Verified |
| Databases | 2 Autonomous Databases (20 GB each), 1 MySQL HeatWave (50 GB), NoSQL (3 tables of 25 GB) | Verified |
| Notifications and email | 1,000 email notifications and 3,000 delivery emails a month | Verified |
| Vault | 150 secrets | Verified |

**Constraints that shape the design**

- **Idle reclamation (verified):** Oracle may reclaim an Always Free VM if, over 7 days, 95th-percentile CPU, network and memory use all stay under 20%. A worker that renders daily should stay above this; one that sits idle for a week may not.
- **Capacity (verified):** "Out of host capacity" errors are a known, temporary shortage of free shapes in the home region. Oracle's suggested fixes are retrying, another availability domain, or upgrading to Pay As You Go.
- **Pay As You Go (verified / reported):** Oracle states it does not charge for Always Free resources after an upgrade. Community reports say upgraded accounts are not subject to idle reclamation, but the Oracle page does not say so. Upgrading attaches a payment card, so it needs your approval.
- **Home region (verified):** Always Free compute must live in the home region chosen at signup, which cannot be changed later.
- **Operating system (verified):** Remotion needs glibc 2.35 or later. Ubuntu 22.04 or 24.04 qualifies; Oracle Linux 8 and 9 do not. Use the Canonical Ubuntu Arm image.
- **Signup (assumption):** Oracle asks for a card to verify identity at signup even for the free tier. Confirm before starting.

## Production stack

Every production step can run free on the Oracle Arm VM: Remotion renders, Kokoro speaks, whisper.cpp times the captions, and FFmpeg finishes. Only render speed on 2 Arm cores is unproven, and it is the first thing Phase 0 must measure.

| Component | Role | License and cost | Arm64 Linux | Status |
| --- | --- | --- | --- | --- |
| [Remotion](https://www.remotion.dev/docs/ssr) 4.0.549 | React compositions rendered to MP4 | Free License: individuals and teams of up to 3, commercial use and unlimited automated renders allowed | Chrome Headless Shell ships for linux-arm64 | Verified |
| Remotion FFmpeg | Encoding inside Remotion | GPLv2+, downloaded on first render | Docs do not name arm64 builds | Assumption: test |
| System FFmpeg | Loudness normalising, trims, platform re-encodes | LGPL/GPL, free | Ubuntu packages | Verified (distribution) |
| [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) | Local narration, 54 voices in 8 languages | Apache 2.0 code and weights | CPU use reported by short-video-maker; no Arm statement | Reported: benchmark |
| [Piper](https://github.com/OHF-Voice/piper1-gpl) | Faster, plainer backup voice | GPL-3.0; project is seeking maintainers | Not stated | Verified license |
| [whisper.cpp](https://github.com/ggml-org/whisper.cpp) | Word-level timing for captions | MIT | ARM NEON optimised; linux/arm64 image | Verified |
| [@remotion/captions](https://www.remotion.dev/docs/captions) and [install-whisper-cpp](https://www.remotion.dev/docs/install-whisper-cpp) | Caption data and animated subtitles | MIT | Uses whisper.cpp | Verified |
| [Pexels API](https://www.pexels.com/api/documentation/) | Stock video and photos | Free; 200 requests an hour, 20,000 a month; credit Pexels | n/a | Verified |
| [Pixabay API](https://pixabay.com/api/docs/) | Stock video, photos, music | Free; 100 requests a minute; cache 24 h; no mass downloading | n/a | Verified |

**Remotion details that matter**

- **Agent skills (verified):** the 14 official [Remotion skills](https://www.remotion.dev/docs/ai/skills) are already installed in this workspace. They guide whoever writes compositions (you or Claude) and add no runtime cost.
- **CPU-only rendering (verified):** cloud VMs have no GPU, so WebGL, heavy CSS filters, shadows and blurs render slowly. Styles should use flat vector motion, pre-rendered images and the `<Video>` element from `@remotion/media`.
- **Useful templates (verified list, contents not reviewed):** [TikTok](https://www.remotion.dev/templates/tiktok) captions, Prompt to Video, Audiogram, Music Visualization and Render Server.
- **License trigger (verified):** if FACTORY ever runs inside a company of 4 or more people, automated rendering moves to the Automators plan at $0.01 a render with a $100 monthly minimum.

**Voice choices to avoid:** [Chatterbox](https://github.com/resemble-ai/chatterbox) was retired in August 2026 and watermarks its output. Coqui XTTS's model license could not be confirmed, so it stays out until checked. Edge TTS is free but runs on Microsoft's cloud under unclear terms, so it is not local.

**Speed (assumption):** no source gives Remotion or Kokoro speeds on Oracle's Arm cores. Phase 0 renders a 45-second 1080x1920 test video. If it takes longer than about 10 minutes, the plan drops to 720x1280 masters or fewer videos a day.

## Existing open-source projects

No existing project covers FACTORY's intelligence, analytics or approval loop. The closest match for production, short-video-maker, already combines Remotion, Kokoro, whisper.cpp and Pexels, but it was archived on 1 December 2026. Use it as a reference, not a dependency.

| Project | What it does | License | State (Dec 2026) | Use for FACTORY |
| --- | --- | --- | --- | --- |
| [gyoridavid/short-video-maker](https://github.com/gyoridavid/short-video-maker) | Script → Kokoro voice → whisper.cpp captions → Pexels footage → Remotion render; REST and MCP API | MIT | Archived 1 Dec 2026; 1.5k stars; English only; needs 2 vCPU and 3–4 GB RAM | Study and copy patterns (MIT allows it); do not depend on it |
| [harry0703/MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) | Topic → LLM script → TTS → stock footage → MoviePy video | MIT | Active; 148.7k stars | Reference for provider adapters and subtitles; Python/MoviePy, not Remotion |
| [RayVentura/ShortGPT](https://github.com/RayVentura/ShortGPT) | Short-video and dubbing automation | MIT | Self-described experimental; 8.3k stars | Low value |
| [FujiwaraChoki/MoneyPrinterV2](https://github.com/FujiwaraChoki/MoneyPrinterV2) | Shorts uploader, Twitter bot, affiliate tools | AGPL-3.0 | 32.7k stars | Avoid: AGPL and off-scope |
| [Remotion templates](https://www.remotion.dev/templates) | Official TikTok captions, Prompt to Video, Audiogram, Render Server | Remotion license | Maintained with Remotion | Starting points for styles |

**Recommendation:** write FACTORY's own pipeline in TypeScript around Remotion, borrowing short-video-maker's structure. Everything in it (Kokoro via kokoro-js, whisper.cpp, Remotion) is Node-native, so the system can stay in one language.

## Intelligence: free trend sources

Free sources can cover search demand, news, YouTube popularity and online discussion. No free, permitted feed exists for what is trending on TikTok itself, which is the largest gap in the Intelligence department.

| Source | Signal | Access and limits | Status |
| --- | --- | --- | --- |
| [Google Trends "Trending now" RSS](https://trends.google.com/trending/rss?geo=US) | Daily rising searches with approximate traffic and linked news | Works without a key; undocumented, terms not published | Verified working; could change without notice |
| [Google Trends API](https://developers.google.com/search/apis/trends) | 5 years of scaled interest by region | Alpha, by application only | Verified; apply now |
| [pytrends](https://github.com/GeneralMills/pytrends) | Unofficial Trends scraper | Archived April 2025 | Verified; do not use |
| [YouTube Data API](https://developers.google.com/youtube/v3/determine_quota_cost) | Most-popular videos by region and category; competitor channel stats | videos.list 1 unit from 10,000 a day; search.list 100 calls a day | Verified |
| [Hacker News API](https://github.com/HackerNews/API) | Tech stories and scores | Free, no key, no rate limit stated | Verified |
| [Wikimedia Pageviews API](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/) | Daily most-viewed articles: a strong general-interest signal | Free, CC0 data; User-Agent header required | Verified |
| [GDELT DOC 2.0](https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/) | Global news volume and tone, 65 languages, 15-minute windows | Free; up to 250 records a query; commercial terms not checked | Verified access; terms to check |
| [Bluesky Jetstream](https://bsky.network/docs/jetstream/) | Live public posts, for spotting rising terms | Free, no authentication for the live stream | Verified |
| [TikTok Creative Center](https://ads.tiktok.com/business/creativecenter) | Trending hashtags, songs, top ads | Web pages only; no data API offered | Verified; manual reference only |
| Reddit Data API | Subreddit discussion | Terms page refused automated access | Not verified |
| X (Twitter) API | Real-time trends | Pricing not checked | Not verified; likely paid |
| News RSS feeds | Headlines from publishers' own feeds | Free; reuse limited to linking and facts | Assumption |

**How Intelligence should work:** collectors are plain scheduled scripts with no AI, writing to one database. They score topics by cross-source momentum, such as a term rising on Trends, Wikipedia and news at once. Only the top 10 or so topics a day go to an LLM for angle and audience notes. That keeps AI use to a few cents a day.

**Competition research** uses the YouTube API's channel and video statistics for public channels in a chosen niche: upload rate, views per video and title patterns. Scraping TikTok profiles is excluded as a terms-of-service risk (assumption: TikTok's terms were not reviewed).

## Publishing: YouTube Data API

YouTube can be fully automated from Oracle at no cost. Since 2 November 2026, uploads from unverified API projects are **no longer forced to private**, which removes the old audit barrier for public posting. ([revision history](https://developers.google.com/youtube/v3/revision_history))

| Capability | Detail | Status |
| --- | --- | --- |
| Upload | [videos.insert](https://developers.google.com/youtube/v3/docs/videos/insert) has its own bucket: 100 uploads a day per project, 1 unit each | Verified |
| Other calls | 10,000 units a day; videos.list 1, thumbnails.set 50, captions.insert 400 | Verified |
| Public uploads without audit | Allowed within default quota since 2 Nov 2026 | Verified |
| Scheduled publishing | Upload as private with `status.publishAt`; YouTube makes it public at that time | Verified |
| AI disclosure | `status.containsSyntheticMedia` flag on upload | Verified |
| Made for kids | `status.selfDeclaredMadeForKids` must be set | Verified |
| Custom Shorts thumbnails | thumbnails.set supports Shorts since 3 Nov 2026 | Verified |
| Quota increase | Requires a compliance audit through Google's form | Verified |

**The unattended-access trap (verified):** a Google Cloud project whose OAuth consent screen is external and in "Testing" status issues refresh tokens that **expire after 7 days**. Unattended uploads would then stop every week. The project must be switched to "In production". ([Google OAuth docs](https://developers.google.com/identity/protocols/oauth2))

**Assumption to test:** a production-status app used only by its owner can keep running unverified, after clicking through Google's "unverified app" warning once. Google may still ask for verification of the upload scope.

**Analytics (assumption, not checked):** the YouTube Analytics API reports views, watch time, retention and, with a separate monetary scope, revenue. It is free and should feed the Analytics department.

## Publishing: TikTok and Metricool

**Metricool Free cannot be confirmed to support unattended publishing from Oracle.** Metricool Free does auto-publish TikTok videos that sit in its planner, up to 20 posts a month. The verified way for a server to put posts there is the Metricool API, which needs the Advanced plan (from $53 a month on annual billing). A free route through Metricool's MCP connector may exist, but Metricool's own pages contradict each other about it.

### Metricool findings

| Question | Finding | Status |
| --- | --- | --- |
| Can Metricool auto-publish to TikTok? | Yes, for personal and business accounts, with AUTO PUBLISH on; otherwise it sends a phone notification to finish in the TikTok app | Verified ([TikTok guide](https://help.metricool.com/schedule-and-post-on-tiktok-bkepi)) |
| TikTok limits through Metricool | MP4 or MOV, up to 500 MB, 3 s to 10 min; no line breaks in captions; music limited to TikTok's top 100 for business accounts; AI-content toggle available | Verified |
| Free plan caps | 1 brand, 1 profile per network, **20 published posts a month** across all networks | Verified ([Free vs paid](https://help.metricool.com/main-differences-between-free-and-premium-plan-bl0v9)) |
| API access | Advanced and Custom plans only | Verified ([plans and API](https://help.metricool.com/plans-add-ons-and-api-access-explained-xux1u)) |
| Advanced price | From $53 a month (annual billing); monthly price not confirmed | Verified (annual) ([pricing](https://metricool.com/en/pricing/)) |
| MCP connector | Available on Free; can create and edit scheduled posts | Verified ([MCP limits](https://help.metricool.com/mcp-limits-and-plan-requirements-h72jg)) |
| MCP from a headless server | Normal sign-in is browser OAuth. One page lists a token option with no plan requirement; another says token connections use the API and need Advanced | Conflicting: test |
| Server location | Once a post is in the planner, Metricool's own systems publish it, so Oracle is not in the publishing path | Assumption |

### TikTok's own API

Posting directly through TikTok's Content Posting API is not viable for FACTORY. ([Get started](https://developers.tiktok.com/doc/content-posting-api-get-started), [sharing guidelines](https://developers.tiktok.com/doc/content-sharing-guidelines))

- **Unaudited apps (verified):** posts are limited to "Only me" visibility, and the account itself must be private.
- **Audit scope (verified):** TikTok lists "a utility tool to help upload contents to the account(s) you or your team manages" as not acceptable. A single-owner pipeline is exactly that.
- **Required UI (verified):** the user must choose privacy manually, with no default, and consent before each upload.
- **Labels and caps (verified):** an `is_aigc` flag labels AI content; posting is capped at roughly 15 posts a day per creator.

### Three ways to publish to TikTok

| Option | Cost | Unattended | Verdict |
| --- | --- | --- | --- |
| A. FACTORY renders; you post from iPhone using the share sheet (about 30 s a video) | $0 | No | Phase 1 default: free, compliant, no cap |
| B. Metricool Free, with posts added through the MCP token or by hand in the Metricool app | $0 | Partly; up to 20 posts a month | Test in Phase 0 |
| C. Metricool Advanced API | From $53 a month | Yes | Needs your spending approval; only worth it once TikTok shows traction |

## Monetization and policy risk

YouTube's rules on mass-produced AI content are the biggest threat to FACTORY's revenue, larger than any technical limit. YouTube's spam policy names "using automated tools or AI to churn out high volumes of similar content with minimal changes", and the penalty can be channel termination. FACTORY must be built to produce fewer, clearly distinct videos with real informational value.

### YouTube Partner Program

| Requirement | Detail | Status |
| --- | --- | --- |
| Shorts route | 1,000 subscribers and 10 million public Shorts-feed views in the last 90 days | Verified ([YPP](https://support.google.com/youtube/answer/72851)) |
| Long-form route | 1,000 subscribers and 4,000 public long-form watch hours in 12 months | Verified |
| Other conditions | Supported country, no active strikes, 2-step verification, AdSense account; human review of about a month | Verified |
| Activity | Monetization may be turned off after 6 months without uploads | Verified |
| Terms change | Updated YPP terms take effect 1 February 2027; accept in YouTube Studio by 31 January 2027 | Verified (contents not reviewed) |
| Lower fan-funding tier | Not covered by the page read | Not verified |

### What YouTube's policies say about automated and AI content

- **Inauthentic content (verified, renamed 15 July 2025):** not monetizable if mass-produced, generic or repetitive. Named examples include templated storylines, image slideshows or scrolling text with little narrative, and "AI-generated content made with generic or unoriginal templates". ([policy](https://support.google.com/youtube/answer/1311392))
- **Allowed (verified):** using AI to edit scripts or create a unique background visual, and AI used to visualise an original character and story. Automated tools are fine if "the final product must still demonstrate your creative vision".
- **AI personas (verified):** a channel whose AI persona presents itself as a human expert on health, legal, financial or political topics cannot monetize.
- **Spam policy (verified):** names channels using "the exact same background music and repetitive AI generated imagery across many videos, with each video reading out an AI-generated script". It applies to private and unlisted videos and to networks of channels. ([spam policy](https://support.google.com/youtube/answer/2801973))
- **Disclosure (verified):** required for realistic synthetic content: real people saying things they did not, altered real events, or realistic invented scenes. Not required for clearly animated or non-realistic content or AI help with scripts. Disclosure alone does not reduce reach or earnings. ([disclosure](https://support.google.com/youtube/answer/14328491))
- **Synthetic narrator voices:** not addressed either way by the disclosure page (not verified).

### TikTok

- **Creator Rewards Program (not verified):** TikTok's eligibility pages would not load for automated reading. Follower, view, video-length and country rules must be checked by hand before planning TikTok revenue.
- **AI labeling (verified via API):** TikTok offers an AI-generated label (`is_aigc`), and Metricool exposes the same toggle. TikTok's written AI policy could not be loaded.

### Design rules that follow

1. Each video needs a specific claim, explanation or story: no filler slideshows or read-aloud lists.
2. Rotate styles, music and voices; no two consecutive videos share a template and track.
3. Fact-check scripts against cited sources and store the sources with each video.
4. No AI persona presented as a human expert; no realistic depictions of real people.
5. Set YouTube's synthetic-media flag and TikTok's AI label whenever content is realistic and AI-made.
6. Hold to a modest volume (assumption: 1–2 Shorts a day) until analytics justify more.

## Video style library

FACTORY should launch with 4 styles and grow to about 10, each a reusable Remotion composition driven by a JSON script. Every style below runs on CPU-only rendering. The styles and their topic fits are design proposals, not measured results.

| Style | What it looks like | Best topics | Main Remotion parts | Phase |
| --- | --- | --- | --- | --- |
| Kinetic explainer | Bold animated type and icons synced word by word to narration | Concepts, "how X works", definitions | captions, markup, interactivity | 1 |
| Data story | Animated bar, line or race charts that build to one finding | Statistics, rankings, economics, sport | markup, charts in elements | 1 |
| Map story | Animated maps zooming between places with labels | Geography, history, travel, news by location | remotion-maps | 1 |
| Footage narrative | Licensed stock clips with captions and a narrator | Nature, places, human-interest stories | multimedia, captions | 1 |
| Timeline | Dates scrolling along a line with images and captions | History, product histories, "how we got here" | markup | 2 |
| Myth vs fact | Split screen: claim, then verdict with a cited source | Health basics, science, viral claims | markup, captions | 2 |
| Countdown list | Numbered reveals with a distinct visual per item | Rankings, "5 things" (needs strong items to avoid the slideshow rule) | markup | 2 |
| Quiz | Question, timer, reveal; comments become engagement | Trivia, geography, language | interactivity | 2 |
| Headline brief | 3 stories in 60 seconds as styled cards with source credits | Tech and general news | elements | 3 |
| Code or tool walkthrough | Animated code or screen steps | Programming, AI tools, how-tos | Code Hike template | 3 |

**How a style is chosen (design):** a rule table maps topic category and audience to the 2–3 styles that fit. Analytics then weights the choice by past retention for that pairing. A variety rule blocks repeating the same style, music track or voice in consecutive uploads, which also serves YouTube's inauthentic-content rule.

**Common building blocks:** one shared brand kit (fonts, colours, safe areas for the platform UI), a caption component, a music bed with ducking under narration, and 1080x1920 at 30 fps output. Long-form versions in Phase 4 reuse the same scenes at 1920x1080.

## Proposed technical architecture

All six departments run as scheduled jobs on one Oracle Arm VM around a shared database. AI is called only for writing tasks; everything repetitive is conventional code.

```mermaid
flowchart LR
  subgraph IN["Outside inputs"]
    T["Free trend sources<br/>Google Trends RSS, YouTube, Wikipedia, HN, GDELT, Bluesky"]
    C["Claude API<br/>topic angles, scripts, titles, fact-checks"]
    A["Asset sources<br/>public-domain and permissively licensed only (see RESEARCH.md)"]
  end
  subgraph VM["Oracle Always Free VM · Ubuntu 24.04 Arm · 2 OCPUs, 12 GB · one shared database"]
    I["Intelligence<br/>scheduled collectors, no AI; scores topics by momentum; top 10 a day get AI notes"]
    CD["Creative direction<br/>picks a style per topic; enforces variety rules; learns from retention data"]
    P["Production<br/>script, Kokoro voice, whisper.cpp captions, Remotion render, FFmpeg QA"]
    D["Distribution<br/>titles, tags, schedules; YouTube upload by API; TikTok handoff or Metricool"]
    AN["Analytics<br/>YouTube Analytics and Metricool stats daily; never estimates missing data"]
    O["Operations<br/>health checks, quota and cost ledger, nightly backups, alerts"]
  end
  PH["iPhone control panel<br/>approve videos and spending; private link via Tailscale"]
  YT["YouTube<br/>Shorts now, long-form later; scheduled public release after approval"]
  TT["TikTok<br/>share-sheet post from phone, or Metricool auto-publish"]
  T --> I
  C --> I
  C --> P
  A --> P
  I --> CD --> P --> D
  D --> YT
  D --> TT
  YT --> AN
  TT --> AN
  AN -- "what worked" --> CD
  O -- "alerts and approvals" --> PH
  PH -- "approval" --> D
```

> Superseded detail: the asset-source box originally read "Pexels and Pixabay". See RESEARCH.md, correction C-001.

Work flows left to right along the top row and returns through Analytics, which feeds what worked back into Creative direction. The iPhone panel is the only way a video becomes public or money is spent.

| Layer | Choice | Why |
| --- | --- | --- |
| Language | TypeScript on Node 22 | Remotion, kokoro-js and whisper.cpp bindings are all Node-native |
| Scheduling | systemd timers plus a job queue table in the database | No extra services; retries and logs built in |
| Database | SQLite at first; Postgres if the panel needs concurrent writers | Zero cost, one file to back up (assumption: enough for this scale) |
| Control panel | Mobile-first web app (PWA) installed to the iPhone home screen | No App Store; works in Safari |
| Remote access | Tailscale, with no public ports | Private by default (assumption: personal plan free) |
| Alerts | Push to the panel plus Oracle email notifications | 1,000 free emails a month (verified) |
| Code and deploys | GitHub repository; the VM pulls tagged releases | Keeps the VM rebuildable in one command |
| Secrets | Oracle Vault or an encrypted env file | 150 free Vault secrets (verified) |

## Estimated operating costs

FACTORY can run for about **$1–$5 a month**, almost all of it AI text generation. Automated TikTok through Metricool's API would add at least $53 a month. All figures are estimates: prices are verified, but usage volumes are assumptions.

| Item | Monthly cost | Basis |
| --- | --- | --- |
| Oracle Always Free VM, storage, transfer | $0 | Verified free allowance |
| YouTube Data API, upload and analytics | $0 | Verified default quota |
| Remotion | $0 | Verified Free License for an individual or team of up to 3 |
| Kokoro, whisper.cpp, FFmpeg | $0 | Open source |
| Pexels and Pixabay media | $0 | Verified free tiers |
| Remote access to the control panel (Tailscale personal or Cloudflare Tunnel) | $0 | Assumption: free tiers not checked |
| AI scripts and topic analysis, Claude Sonnet 5.5 | about $2–$5 | $2 input / $10 output per million tokens (Anthropic list, Nov 2026); assumes 60 videos and about 7,000 tokens each, plus daily topic scoring |
| Same work on Claude Haiku 5.5 | under $0.50 | $0.10 / $0.50 per million tokens; quality to be compared in Phase 0 |
| Metricool Free | $0 | Verified; 20 posts a month |
| Metricool Advanced (optional) | from $53 | Verified annual-billing price; needs your approval |
| Domain name (optional) | about $1 | Assumption: about $10–$15 a year |

**Notes on the estimate**

- **AI cost per Short (assumption):** about $0.03 on Sonnet 5.5, covering roughly 5,000 input and 2,000 output tokens for script, titles and fact-check. The Batch API halves this for work that can wait.
- **Claude subscription is separate:** a claude.ai or Claude Code subscription does not cover API calls from the server. API use is billed to a Console account, which you would fund only after approving it.
- **Hidden costs to watch:** the Oracle Pay As You Go upgrade (free if usage stays in the Always Free limits); paid stock or music if free libraries run short; Remotion licensing if a team of 4 or more forms.

## Limitations and risks

The three risks most likely to stop FACTORY are YouTube's mass-production policy, the lack of free automated TikTok publishing, and render speed on 2 Arm cores. The first is a business risk managed by design; the other two are settled by Phase 0 tests.

| Risk | Impact | Likelihood | Mitigation |
| --- | --- | --- | --- |
| YouTube judges the channel mass-produced or spam | Demonetization or termination | High without design rules | Style rotation, fact-checked scripts, modest volume, your approval before public posts |
| No free unattended TikTok route | TikTok stays manual | Likely | Post from iPhone (option A); test the Metricool MCP token; Advanced only with your approval |
| Renders too slow on 2 OCPUs | Fewer videos a day | Unknown | Benchmark first; simpler styles; 720p masters; render overnight |
| Oracle reclaims an idle VM or lacks capacity | Downtime, rebuild | Medium | Infrastructure as code, nightly backups to object storage, Pay As You Go upgrade if you approve |
| YouTube OAuth token expiry | Uploads stop after 7 days | Certain in Testing status | Set the consent screen to In production; alert on any auth failure |
| Monetization thresholds not reached | No revenue | Unknown; 10 million Shorts views in 90 days is a high bar | Long-form in Phase 4; judge success by growth, not revenue, in the first months |
| No TikTok trend data | Weaker TikTok topic choice | Certain | Use cross-platform signals; review Creative Center manually |
| AI factual errors or defamation | Strikes, reputational damage | Medium | Source-backed scripts, a claim-check step, no real people in realistic AI imagery |
| Copyright claims on media or music | Blocked or muted videos | Low to medium | Only licensed libraries; keep a licence record per asset |
| Undocumented sources change (Trends RSS) | Lost signal | Medium | Several sources; health checks flag empty feeds |
| Single VM is a single point of failure | Full outage | Medium | Stateless workers, database backups, one-command rebuild |
| Terms change (Metricool, YouTube, TikTok) | Features break | Ongoing | Re-check this report's verified items before each phase |

**Out of scope for free hosting:** AI video generation (text-to-video), voice cloning of real people, and GPU effects. All are costly or policy-sensitive, and none is needed for the styles above.

## Phased development roadmap

Building starts with two weeks of feasibility tests, not features. Each later phase opens only after its gate is met and you approve, so no money is spent and nothing goes public without your decision.

```mermaid
flowchart TB
  P0["Phase 0 · Feasibility tests · about 2 weeks · NEXT<br/>Oracle Arm VM; 45 s 1080x1920 test render; time Kokoro and whisper.cpp<br/>YouTube token survives past 7 days with the app in production status<br/>Metricool Free: TikTok auto-publish; does the MCP token work from a server<br/>Compare script quality and cost: Claude Haiku 5.5 vs Sonnet 5.5"]
  G0{"Gate 0: renders fast enough, tokens refresh,<br/>costs confirmed; owner approves the build"}
  P1["Phase 1 · Approval-gated MVP · 3–4 weeks<br/>Trend collectors and a daily topic digest in the iPhone panel<br/>Launch styles; script, voice, captions and render pipeline<br/>YouTube uploads kept private; TikTok files sent to the phone"]
  G1{"Gate 1: 20 videos produced and the owner<br/>judges them ready to go public"}
  P2["Phase 2 · Scheduled publishing · 3–4 weeks<br/>Public YouTube releases after approval; Metricool scheduling if Phase 0 allowed it<br/>Analytics ingestion, health checks, cost and quota ledger, nightly backups"]
  G2{"Gate 2: 30 days of real performance data"}
  P3["Phase 3 · Learning loop · 4+ weeks<br/>Topic and style choice weighted by measured retention; title tests; more styles<br/>Approval relaxed only for styles the owner chooses to trust"]
  G3{"Gate 3: views or retention improve<br/>against the Phase 2 baseline"}
  P4["Phase 4 · Expansion · ongoing<br/>Long-form YouTube at 1920x1080; more channels or languages<br/>Quota audit if over 100 uploads a day; any paid tool only with owner approval"]
  P0 --> G0 --> P1 --> G1 --> P2 --> G2 --> P3 --> G3 --> P4
```

Phase 0 settles every assumption marked in this report. If renders are too slow or the YouTube token fails, the plan changes before any real build work.

## Decisions needed before Phase 0

- [ ] **Niche and language:** which 1–2 topic areas and which language to start with (English and the US market assumed in this report)
- [ ] **Oracle signup:** approve creating the account (a card is likely needed for verification) and choose the home region
- [ ] **AI provider budget:** approve an Anthropic Console account with a monthly cap, for example $10
- [ ] **TikTok route:** start with posting from iPhone (option A), and approve a Metricool Free test account
- [ ] **Approval policy:** confirm every video waits for your approval in the control panel before going public, at least until Phase 3
- [ ] **Channel identity:** a new YouTube channel and TikTok account under a brand name, owned by you
- [ ] **Manual checks:** look up TikTok's Creator Rewards eligibility for your country in the TikTok app, since its pages could not be read automatically

## Sources

All pages were opened on 10 December 2026.

**Hosting and production**

- [Oracle Always Free resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/resourceref.htm)
- [Remotion server-side rendering](https://www.remotion.dev/docs/ssr), [Linux dependencies](https://www.remotion.dev/docs/miscellaneous/linux-dependencies), [Chrome Headless Shell](https://www.remotion.dev/docs/chrome-headless-shell), [Docker](https://www.remotion.dev/docs/docker), [performance](https://www.remotion.dev/docs/performance)
- [Remotion license](https://www.remotion.dev/docs/license), [license FAQ](https://www.remotion.dev/docs/license/faq), [pricing](https://www.remotion.dev/license)
- [Remotion agent skills](https://www.remotion.dev/docs/ai/skills), [captions](https://www.remotion.dev/docs/captions), [install-whisper-cpp](https://www.remotion.dev/docs/install-whisper-cpp), [templates](https://www.remotion.dev/templates)
- [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M), [kokoro code](https://github.com/hexgrad/kokoro), [Piper](https://github.com/OHF-Voice/piper1-gpl), [old Piper](https://github.com/rhasspy/piper), [Chatterbox](https://github.com/resemble-ai/chatterbox), [Coqui TTS](https://github.com/coqui-ai/TTS), [whisper.cpp](https://github.com/ggml-org/whisper.cpp)
- [short-video-maker](https://github.com/gyoridavid/short-video-maker), [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo), [ShortGPT](https://github.com/RayVentura/ShortGPT), [MoneyPrinterV2](https://github.com/FujiwaraChoki/MoneyPrinterV2)
- [Pexels API](https://www.pexels.com/api/documentation/), [Pixabay API](https://pixabay.com/api/docs/)

**Intelligence**

- [Google Trends API](https://developers.google.com/search/apis/trends), [Trending now RSS](https://trends.google.com/trending/rss?geo=US), [pytrends](https://github.com/GeneralMills/pytrends)
- [Hacker News API](https://github.com/HackerNews/API), [Wikimedia Analytics API](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/), [GDELT](https://www.gdeltproject.org/data.html), [GDELT DOC 2.0](https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/), [Bluesky Jetstream](https://bsky.network/docs/jetstream/), [TikTok Creative Center](https://ads.tiktok.com/business/creativecenter)

**Publishing and policy**

- [YouTube videos.insert](https://developers.google.com/youtube/v3/docs/videos/insert), [quota costs](https://developers.google.com/youtube/v3/determine_quota_cost), [quota and compliance audits](https://developers.google.com/youtube/v3/guides/quota_and_compliance_audits), [videos resource](https://developers.google.com/youtube/v3/docs/videos), [revision history](https://developers.google.com/youtube/v3/revision_history), [Google OAuth 2.0](https://developers.google.com/identity/protocols/oauth2)
- [YouTube Partner Program](https://support.google.com/youtube/answer/72851), [monetization policies](https://support.google.com/youtube/answer/1311392), [altered or synthetic content](https://support.google.com/youtube/answer/14328491), [spam policy](https://support.google.com/youtube/answer/2801973)
- [TikTok Content Posting API](https://developers.tiktok.com/doc/content-posting-api-get-started), [content sharing guidelines](https://developers.tiktok.com/doc/content-sharing-guidelines), [Direct Post reference](https://developers.tiktok.com/doc/content-posting-api-reference-direct-post)
- [Metricool plans and API](https://help.metricool.com/plans-add-ons-and-api-access-explained-xux1u), [MCP limits](https://help.metricool.com/mcp-limits-and-plan-requirements-h72jg), [MCP vs API](https://help.metricool.com/mcp-vs-api-access-what-is-the-difference-5y3ib), [connecting the MCP](https://help.metricool.com/how-to-connect-metricools-mcp-eqp9h), [Free vs paid](https://help.metricool.com/main-differences-between-free-and-premium-plan-bl0v9), [TikTok publishing](https://help.metricool.com/schedule-and-post-on-tiktok-bkepi), [pricing](https://metricool.com/en/pricing/)
- Claude API prices: Anthropic's model price list as of November 2026

**Could not be read:** TikTok Creator Rewards and AI-content policy pages (JavaScript-only), Reddit Data API terms (access refused), oracle.com/cloud/free (access refused).
