# True-story research: data contract (T-067, T-068)

The tables live in `common.db()` and use the prefix `rsc_`. The code is stdlib only. Every factual claim that reaches a script must trace to rows here.

## Tables

### rsc_candidates

| Column | Meaning |
|---|---|
| id | TEXT PRIMARY KEY: a slug, for example `1925-serum-run-nome` |
| title | Short title |
| category | One of the 30 owner categories (`CATEGORIES` in `pipelines/research/categories.py`) |
| year | Year of the event, if known |
| place | Where it happened |
| summary | Two or three neutral sentences, no embellishment |
| discovered_via | Connector name plus a URL |
| wikidata_qid | Wikidata item ID, nullable |
| sitelinks | Number of Wikipedia language editions, nullable; used as a fame proxy |
| status | One of the status values below |
| score | 0–100, nullable |
| score_detail | JSON of each criterion's value and how it was computed |
| dedupe_key | Normalised key used for duplicate detection |
| created | Timestamp |
| updated | Timestamp |

Status values:
- `lead`: found, not researched.
- `researching`
- `verified`: the core claims are verified.
- `disputed_core`: a central claim is contested. The story can still be told, but as a dispute.
- `rejected`: reason recorded in `notes`.
- `produced`

Leads from Reddit or trend sources stay `lead` until confirmed elsewhere.

### rsc_sources

| Column | Meaning |
|---|---|
| id | INTEGER PRIMARY KEY |
| candidate_id | The candidate this source belongs to |
| url | Source URL |
| title | Source title |
| publisher | Publisher name |
| published | Publication date |
| accessed | Access date |
| kind | `primary`, `secondary` or `tertiary` |
| independence_group | Sources from the same outlet, or one copying another, share a group |
| credibility | `high`, `medium` or `low` |
| licence | Licence of any media taken from the source, for example `public domain (LOC)`, `CC BY 4.0`, or `none` (text cited, no media used) |
| notes | Free text |

`kind` values:
- `primary`: archive record, court record, government report, contemporaneous newspaper, the paper itself.
- `secondary`: reputable news, books, documentaries.
- `tertiary`: Wikipedia, encyclopedias. Tertiary sources are used for discovery only and never count toward verification.

### rsc_claims

| Column | Meaning |
|---|---|
| id | INTEGER PRIMARY KEY |
| candidate_id | The candidate this claim belongs to |
| text | One checkable statement |
| claim_type | `fact`, `allegation`, `eyewitness`, `theory`, `folklore` or `unresolved` |
| status | `verified`, `single_source`, `disputed`, `unverified` or `false` |
| source_ids | JSON list of rsc_sources ids |
| note | Free text |
| checked | Timestamp |

### rsc_scripts

| Column | Meaning |
|---|---|
| candidate_id | The candidate this script is for |
| version | Version number |
| beats | JSON: list of `{t0, t1, purpose, text, claim_ids, visual, recreation}` |
| words | Word count |
| est_seconds | Estimated length |
| created | Timestamp |

Every beat sentence lists the claim ids it relies on. `recreation` is true when the visual is AI-generated, and the render must then show the label "AI recreation".

## Verification rule

- **verified:** at least 2 credible sources in different independence groups, at least one of them primary or high-credibility secondary, and none contradicting it. A single high-quality primary source with no contradiction is `single_source`, which needs owner review before use as a plain fact.
- **disputed:** credible sources disagree. A script must present it as disputed, and name who disputes it.
- **Quotes:** only verbatim from a cited source, with the source id. Lotus never invents dialogue for real people.
- **Gate:** a candidate reaches `verified` only when every claim in its script is `verified`, or is phrased in the script to match its type (allegation, theory, disputed).

## Script structure (default 60 s; longer if the story earns it)

| Time | Beat |
|---|---|
| 0–3 s | Factual hook |
| 3–10 s | Setting and circumstances |
| 10–35 s | Tension through actual events |
| 35–50 s | The most extraordinary development |
| 50–60 s | Outcome, aftermath or open question |

Lotus voice: intelligent, mysterious, warm; no greetings, no robotic or encyclopedic reading, no invented suspense.

## Delivery additions

Each finished item's `grw_packages.metadata` carries:
- `sources`: the list cited on screen and in the description;
- `verification_report`: a path to markdown;
- `media_licences`: each asset with its origin and licence, and `ai_generated` true or false.

Platforms: youtube, tiktok and instagram_reels.

## Implementation notes (T-067)

- `rsc_candidates.notes` exists (the schema above refers to it). Automatic rejections write `notes` beginning `auto:`; a later `score` run lifts them if the flag clears.
- Additive table `rsc_features(candidate_id, key, value JSON, ts)`: `hits` (source-hit counts from LOC, Chronicling America, Internet Archive, NASA, Crossref), `excerpts` ({source id: stored text, used to check quotes}), `media_candidates`.
- `score_detail` JSON: `label` "heuristic", `criteria` (value, weight, inputs per criterion), `heuristic_total`, `reject_flags`, and the reserved `model_score` and `owner_score` (null until set; when set, `score` takes owner, then model, then heuristic).
- Claim sources that contradict a claim carry `notes` beginning `contradicts` or `disputes`. Reviewer decisions `disputed` and `false` on a claim are never auto-upgraded.
- Script beat purposes: hook, setting, tension, extraordinary, outcome (aliases such as "open question" map to outcome). Narration pace constant `WPS = 2.5` words/s for Kokoro af_heart is an Assumption.
- Platforms in `grw_packages`: `youtube_shorts`, `tiktok`, `youtube_long`, `instagram_reels` (researched stories only). The Instagram caption limit (2,200), hashtag cap (5) and Reels length (3 min) are Assumptions: not verified from Meta's documentation.
