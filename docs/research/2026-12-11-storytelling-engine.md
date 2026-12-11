# Storytelling engine: animated short films with code and free assets

Agent: Claude · Date: 2026-12-11 · Task: T-028 · Direction: [CREATIVE-DIRECTION.md](../../CREATIVE-DIRECTION.md)

Labels: **Verified** (provider's own page, linked) · **Reported** (third party) · **Assumption** · **Measured** (run here: 4-core x86 container, no GPU, Remotion 4.0.549, FFmpeg 6.1.1).

## Summary

- A story engine built on the existing stack works. **Measured:** a 45 s original horror pilot episode ("AFTER HOURS, Episode 1: The 3:12 Call") with seven shots, camera moves, four kinds of transition, a lighting engine (motivated lights, flicker, lightning), environmental clues, a twist and a cliffhanger, plus a fully synthesised soundtrack. Audio build 11.7 s; video render 67.8 s (1.50 s per video second) on 4 cores; 8.9 MB MP4; −16 LUFS integrated. No paid service, no downloaded asset, no AI video generation.
- **The episode is data.** A beat sheet (JSON) names each beat's act, set, narration, camera move, transition, lighting mood, sound levels and sound cues. Code turns it into audio and picture. A new episode on existing sets is a new beat sheet; new places are new set components (drawn once, reused across a series).
- **The hard part is art, not code.** Code-drawn sets read clearly but look simple next to the anime reference. The quality ceiling is set by how the narrator and sets are drawn: code-drawn SVG (free, limited), hand-drawn layered vector art rigged in code (best fit; needs drawing time or a paid artist), or 3D toon renders (free tools, steep effort). See "Reaching the anime look".
- **The owner's reference character resembles Gon Freecss** (Hunter × Hunter) closely. We should adopt the style, not the design (T-030).
- **Horror with an anime narrator needs care on YouTube**: family-targeted content with mature themes is removed under the child-safety policy, so horror episodes must be set "not made for kids" and must not look aimed at children (T-032).
- **Pinterest could not be researched directly**: no Pinterest pages were returned by the search tools available here. Design ideas below come from published character-sheet and background-art guidance instead. Pinterest is fine as a private mood board; nothing from it may be used as an asset (unknown rights).

## 1. What each storytelling capability needs, and how we do it in code

| Capability | Technique | How it is implemented | Status |
| --- | --- | --- | --- |
| Strong opening hooks | Question-raising image + line in the first 2 s; open on the strangest true detail; start mid-action; no logo intro | Beat sheet `act: "hook"` first; validator can check the hook line is ≤ 2.5 s into the video and the first frame is not black for long | Pilot: phone lights up, "From her own number" at 4.5 s. **Assumption:** the 0.9 s fade from black should be shorter |
| Cinematic scene changes | Cut, dip to black, white flash (lightning or shock), match cut, whip pan; camera moves per shot (push-in, pull-back, drift, handheld shake) | `in: "cut" / "dip" / "flash" / "black"`; `cam: [[x,y,zoom],[x,y,zoom]]` eased over the beat; `shake` uses seeded noise | Measured in pilot. Match cut and whip pan are not built yet (the cast system has whip transitions) |
| Environmental storytelling | The set tells part of the story: objects out of place, signs of someone else, a clock, light where there should be none | Sets are parameterised components (`<HallSet door />` adds feet in the light gap); clues are props the camera pushes into | Pilot: two mugs (one steaming), chair pulled out, clock at 3:12, feet under the door |
| Suspense and emotional build-up | Slower cuts, longer holds, quieter mix then silence, rising drone or heartbeat, darker light, tighter framing, delayed reveal | Per-beat `hold`, `drone`, `rain`, `shake`; lights dim or flicker; sound cues timed from the narration | Pilot: heartbeat + static under "she pressed play", rain drops out before the knock |
| Dynamic lighting | Motivated lights (phone, lantern, window, door gap), darkness as a layer, flicker, lightning, colour shifts with mood | `Lighting` component: a tinted darkness layer with soft holes (SVG mask of radial gradients) plus additive glow (screen blend); flicker and lightning are deterministic functions of time | Measured: renders inside the 1.5 s/s budget |
| Sound design | Ambience bed, effects on action, rising elements, silence, sting on the twist | `scripts/lib/sfx.mjs` synthesises rain, drone, thunder, phone buzz, heartbeat, knocks, static and a sting with FFmpeg filters; `story-build.mjs` mixes them with per-beat levels and cue times | Measured: library 0.9 s, mix 0.4 s. Quality: good for rain, drone, sting, buzz; knocks and thunder are passable; footsteps, doors, voices need recorded CC0 sounds |
| Character expressions and reactions | Face sets (scared, sad, sly, surprised), body reactions (flinch, lean, freeze), reaction shots cut in | Cast rig already has emotions, gestures, reaction beats, gaze and morph; added `scared`, `sad`, `sly` expressions and a `lantern` track (colour and intensity keyed in time) to the rig | Code added; the narrator itself waits for the design (T-030) |
| Unexpected but satisfying endings | Twist reframes earlier clues; payoff shot; sting; final line from the narrator | Beat sheet `act: "twist"` then `"hook-next"`; planted clues listed in `continuity.carry` so the writer and a validator can check each was shown before the twist | Pilot: "Recorded: Friday. Tomorrow." |
| Multi-episode stories | Series bible, recurring sets and characters, continuity facts, cliffhangers, "previously on" recap | Episode JSON carries `series`, `episode`, `continuity`; sets are reused; the end card announces the next part | Pilot has the fields; a series bible file and continuity checker are next (T-035) |

## 2. The beat sheet

The pilot's beat sheet is [prototypes/remotion-lab/src/story/episodes/ep01.json](../../prototypes/remotion-lab/src/story/episodes/ep01.json). Per beat:

```json
{ "id": "knock", "act": "escalation", "scene": "door", "in": "cut", "pre": 0.3, "hold": 1.6,
  "tts": "Someone knocked.", "cam": [[540, 900, 1.6], [540, 900, 1.75]],
  "rain": 0.0, "drone": 0.15, "sfx": [{ "t": 1.0, "s": "knock" }] }
```

Timing comes from the voice: each beat lasts `pre` + narration + `hold`, so a writer controls pacing (pauses, held silences) in seconds, and every sound cue is placed relative to the start of its narration. This is what makes the engine repeatable without model calls: a language model (or the owner) writes the beat sheet once; everything after is deterministic code (AGENTS.md rule 7).

Act structure used: `hook` → `setup` → `clue` → `escalation` → `twist` → `hook-next`. Proposed rules for a validator (not built): hook line ends before 7 s; at least one clue beat before the twist; every `continuity.carry` item appears on screen before the twist; no beat shorter than 1.5 s except shock cuts; the episode names one target feeling.

## 3. Assets: free and commercially permitted

Default rule (proposal, DEC-021): **code-made first, then CC0, then CC BY with credit; never NC, never "free for personal use", never Pinterest or search-engine images, never ripped game or film audio.** Every asset is logged with source URL, licence and date (RESEARCH.md, "Assets").

| Source | What | Licence | Status |
| --- | --- | --- | --- |
| Procedural (FFmpeg `anoisesrc`, `aevalsrc`, filters) | Ambiences, drones, impacts, stings, UI sounds | Our own output | Measured in pilot |
| [Kenney](https://kenney.nl/support) | 2D/3D game assets, UI, some audio | CC0, commercial use allowed | Verified |
| [Poly Haven](https://polyhaven.com/license) | HDRIs, textures, 3D models | CC0 | Verified ([FAQ](https://polyhaven.com/faq)) |
| ambientCG | PBR textures, HDRIs | CC0 | Reported ([overview](https://www.lilachbullock.com/where-to-get-free-textures/)); check ambientCG's own licence page before use |
| Freesound | Recorded effects | Per sound: CC0 (no credit), CC BY (credit), CC BY-NC (**excluded**) | Verified in RESEARCH.md ("Assets"); see also [Wikipedia](https://en.wikipedia.org/wiki/Freesound), [licence guide](https://licenseorg.com/guide/music-audio/freesound). Filter by licence, log each file |
| Sonniss GDC bundles | Large professional effects libraries | Royalty-free, commercial use, no attribution (reported); the 2024 terms reportedly forbid AI training | Reported ([2024](https://bedroomproducersblog.com/2024/06/27/sonniss-gdc-2024/), [2026](https://rekkerd.org/sonniss-releases-gdc-2026-game-audio-bundle/)); read sonniss.com's licence before use |
| FreePD | Music | CC0 | Reported ([README mirror](https://a.ocv.me/pub/stuff/music/freepd/README.md)) |
| Incompetech (Kevin MacLeod) | Music | CC BY: credit required | Reported ([overview](https://uppbeat.io/blog/public-domain-music)) |
| Any public-domain or CC0 music | Music | Free, but Content ID may still claim it if someone registered a version | Reported (same overview); prefer original or procedural music |
| Fonts already in the lab | Anton, Space Grotesk, Inter, JetBrains Mono, Playfair Display | SIL OFL | Assumption until T-002 closes (RESEARCH.md, "Assets") |

Free tools for making original art (no cost, no licence on output): Inkscape (vector, layered SVG that Remotion can load), Krita (painting), Blender (3D, toon shading via Grease Pencil or shader-to-RGB). **Assumption:** these cover everything needed; the limit is drawing time and skill.

## 4. Voice

- **Kokoro-82M** (Apache-2.0, in use): fast (8.6 s to voice 32 s of narration, measured), clear, but **no emotion control** and **no child voices**. The pilot used `bm_fable` at 0.9 speed as a stand-in. Good enough for a calm adult narrator; weak for whispers, fear or excitement.
- **Chatterbox** (Resemble AI): reported MIT licence, an `exaggeration` setting for emotional intensity (default 0.5; around 0.7 and above is dramatic, with lower `cfg`), a built-in inaudible watermark (PerTh), and a Turbo variant with tags such as laughs and sighs. Reported ([resemble.ai/chatterbox](https://www.resemble.ai/chatterbox/)); licence file and CPU speed not verified here (T-033). It also clones voices from a reference clip, which we would use only with a voice we own and have consent for (DEC-014 rejects cloning real people).
- **Anime convention**: boy characters are often voiced by adult women. A narrator who *looks* young needs a voice the owner is comfortable keeping for years. Options: a Kokoro voice as is, a Chatterbox voice built from a consenting voice actor's sample (may cost money: owner approval), or the owner's own voice. Owner decision: T-031.

## 5. Reaching the anime look

| Route | What it is | Quality | Cost | Fit |
| --- | --- | --- | --- | --- |
| A. Code-drawn SVG | Everything drawn in TypeScript, as in the pilot and the cast system | Clean, simple; anime faces and hair are hard to get right in code | Free; slow to iterate on art | Sets, lighting, props, UI. **Assumption:** not good enough for the narrator's face at anime quality |
| B. Drawn once, rigged in code (cut-out animation) | Narrator and key sets drawn by hand in Inkscape or Krita as layered parts (head turns, eyes, mouths for 9 Rhubarb shapes, arms, expressions); Remotion swaps and moves the parts | Close to the reference style if the drawing is good; this is how most TV cut-out animation works | Free if the owner or a volunteer draws; a commissioned model sheet and parts cost money (owner approval) | **Recommended** for the narrator. Reuses the existing rig, lip sync and identity lock |
| C. 3D toon | Blender model with cel shader, rendered to image sequences per pose or shot | Highest flexibility (any camera angle) | Free software; weeks of modelling; render time unmeasured | Later, for hero shots or backgrounds |
| D. AI image generation | Generate sheets or frames | Variable; consistency across episodes is hard; licence and originality concerns | Local models need a GPU we do not have; APIs cost money | Not recommended (DEC-014 already rejects AI video generation) |

Design ideas gathered (from published guidance, not Pinterest):

- A model sheet should hold turnaround views (front, 3/4 front, side, 3/4 back, back), a height line-up, expressions, key poses, a colour palette and detail call-outs ([BINUS](https://dkv.binus.ac.id/2021/11/09/what-is-character-turnaround/), [Adobe](https://www.adobe.com/creativecloud/illustration/discover/character-design-sheet.html)). The owner's reference already follows this; our identity lock can store the approved sheet as the reference.
- Cel shading: flat base colours plus one or two hard-edged shadow shapes per form, bold colours, high contrast ([Inven forum note](https://www.inven.co.kr/board/lostark/6271/4082035), Reported). The pilot uses this rule.
- Horror backgrounds: dim light with a few motivated sources, atmospheric perspective (distant things paler and bluer), muted palettes with one accent colour, and props that suggest a story ([itch.io horror pack](https://clairemaster.itch.io/horror-assets), [ArtStation trailer backgrounds](https://liam-michalski.artstation.com/projects/gR4OyP), [UMN thesis on 2D horror environments](https://kc.umn.ac.id/id/eprint/23784/3/BAB_II.pdf)).

## 6. The reference character and originality

The owner's reference ("HOSHI ホシ": spiky black hair with green tips, green eyes, white jacket with green trim and belt, white shorts, tall white laced boots, 145 cm) matches the look of **Gon Freecss** from *Hunter × Hunter* in its most recognisable features: spiky black hair shading to green, green jacket-and-shorts costume and tall boots ([Wikipedia](https://en.wikipedia.org/wiki/Gon_Freecss), [fandom wiki](https://hunterxhunter.fandom.com/wiki/Gon_Freecss)). Using it as is risks a copyright or trade-dress complaint and would undercut the "original content" rule.

Proposal for T-030: keep the anime cel style, the black/green/white palette and the model-sheet format; change what makes a character recognisable:

1. **Silhouette**: a different hair shape (for example a long side fringe or a tied-back tail rather than upward spikes) and a coat or hooded cape rather than jacket and shorts.
2. **Signature prop**: the mood lantern (story-world tie-in, readable in thumbnails).
3. **Age and role**: an ageless "keeper of stories" reads better as a horror host than a child hero, and avoids the made-for-kids problem.
4. **Check before lock**: compare the final sheet against well-known anime characters (owner review plus a reverse-image search) and record the check.

### Narrator concepts v2

The owner chose (2026-12-11) to keep only the reference's style. Three original concepts, all named Hoshi for now, drawn in code as drafts (`prototypes/remotion-lab/src/narrator/Concepts.tsx`; render with `node scripts/narrator-stills.mjs`). Each sheet has a full figure, a silhouette, six expressions (neutral, smile, curious, scared, sad, surprised) and the palette.

| # | Concept | Silhouette and costume | Signature | Personality |
| --- | --- | --- | --- | --- |
| 1 | [The Lantern Keeper](assets/narrator-keeper.jpg) | Long side fringe over one eye, low tail, one green streak; long white coat with green trim, hood, dark sash | Mood lantern (ties into the lighting engine) | Calm, kind, a little uncanny |
| 2 | [The Night Archivist](assets/narrator-archivist.jpg) | Soft bob with a green under-layer, round glasses; dark green vest, white shirt, long scarf | Green book that lights up when a story begins | Curious, warm, leans in at clues |
| 3 | [The After-Hours Host](assets/narrator-host.jpg) | Undercut with one swept quiff, green tips; oversized white hoodie, green headphones | On-air light that flickers with the mood | Easy charm, dry humour, sincere |

None uses radial spikes, shorts with tall boots, or a child's proportions, so none shares the reference's resemblance to Gon Freecss. **Assumption:** an originality check (owner review and reverse-image search) is still due on the chosen design before it is locked. Faces share one code-drawn base; the final art (route B) would be redrawn by hand as layered parts.

## 7. Platform policy

- **YouTube child safety**: content that targets young minors and families but contains violent, sexual or other mature themes is not allowed; cartoons with violence or death aimed at children are given as examples ([policy](https://support.google.com/youtube/answer/2801999)). Content for adults with mature themes may be age-restricted. **Verified.** So horror episodes are set "not made for kids" ([made-for-kids guidance](https://support.google.com/youtube/answer/9528076)), titles and thumbnails do not target children, and violence stays implied rather than shown (proposal).
- Reused-content, inauthentic-content and synthetic-content disclosure rules from the earlier reports still apply ([RESEARCH.md](../../RESEARCH.md)). **Assumption:** original stories with a consistent narrator and hand-made visuals are the strongest position under the inauthentic-content rule; mass-produced near-identical episodes are the risk.

## 8. Measurements (pilot episode)

| Step | Time | Notes |
| --- | --- | --- |
| Kokoro model load | 0.97 s | Model already cached on disk |
| Narration, 7 beats (32 s of speech) | 8.64 s | fp32, CPU |
| Procedural sound library (8 effects) | 0.92 s | Built once, cached |
| Mix (narration + 2 beds + 7 cues) | 0.42 s | FFmpeg |
| Video render, 45.2 s at 1080×1920, 30 fps | 67.8 s | concurrency 4; 91 % CPU; peak +2.1 GB RAM; 8.9 MB H.264 |

Speed is 1.50 s per video second, slower than the cast screen tests (about 1.2) because of full-frame SVG masks and grain. **Assumption:** on the Oracle 2-OCPU Arm VM, expect roughly 3 s per video second (the 2-core x86 test of the cast system ran 1.9× slower than 4 cores); a 60 s episode would take about 3 minutes. To be measured in Phase 0. Cost per episode: $0 in services; the only AI cost is writing the beat sheet (estimate in the research report).

## 9. Risks

| Risk | Mitigation |
| --- | --- |
| Visual quality below viewer expectations for "animated movies" | Route B art (hand-drawn parts); reuse sets across a series; invest in light and sound, which are cheap in code |
| Narrator design too close to an existing character | T-030 originality check before lock |
| Horror read as made for kids | "Not made for kids", adult framing, no gore, owner sign-off on intensity (T-032) |
| Repetitive episodes flagged as inauthentic | Original stories, varied sets, the owner approves each episode before release |
| Kokoro sounds flat in emotional scenes | Voice audition (T-031); Chatterbox test (T-033) |
| Synthetic sound lacks realism | Add logged CC0 recordings for footsteps, doors, voices |

## 10. Next steps

T-030 narrator concept (owner), T-031 voice, T-032 audience setting, T-033 Chatterbox test, T-034 cut-out narrator pipeline, T-035 series bible and continuity checker, then T-026 three demonstration episodes in different genres. See [TASKS.md](../../TASKS.md).

## Files

Pilot code: `prototypes/remotion-lab/src/story/` (beat sheet, sets, lighting, renderer) and `prototypes/remotion-lab/scripts/story-build.mjs`, `story-render.mjs`, `story-stills.mjs`, `lib/sfx.mjs`. Contact sheet: [assets/story-ep01-contact.jpg](assets/story-ep01-contact.jpg). Metrics: [assets/story-ep01-render-metrics.json](assets/story-ep01-render-metrics.json). The MP4 is in the owner's private preview gallery, not in Git.
