# Creative direction

**FACTORY is an animated storytelling media brand.** Owner direction, 2026-12-11 (DEC-018). It replaces the earlier "educational explainer" direction for the channel's main content; that research is kept, and its tools (captions, maps, charts, kinetic type) become props inside stories. Research behind this page: [docs/research/2026-12-11-storytelling-engine.md](docs/research/2026-12-11-storytelling-engine.md).

## What we make

Original short animated stories that feel like **miniature animated movies, not presentations with moving text**.

| Genre | The feeling we aim for | Example premise (original, illustrative) |
| --- | --- | --- |
| Horror | Fear | A voicemail from your own number, recorded tomorrow (pilot episode) |
| Suspense | Dread, tension | A lift that stops at a floor the building doesn't have |
| Mystery | Curiosity | A lighthouse keeper's log with one page written in a stranger's hand |
| Emotional | Sadness, tenderness | A dog waits at the same bus stop every day; we learn why |
| Wholesome | Happiness | A grumpy neighbour's secret night job repairing the street's broken toys |
| Science fiction | Wonder, unease | A colony ship's AI wakes one passenger 300 years early, on purpose |
| Plot twist (any genre) | Surprise | Every story ends on a turn that is unexpected but fair: the clues were on screen |

Every episode names the one feeling it is built for (fear, curiosity, happiness, sadness or surprise) in its beat sheet, and every creative choice (lighting, sound, pacing, colour) serves that feeling.

## The narrator: Lotus

![Lotus, master reference](docs/research/assets/lotus-reference.jpg)

**Owner decision (2026-12-11/12): the narrator is Lotus**, from concept C (the Lantern Keeper, first generated take). This image is her master reference ([character bible](prototypes/studio/characters/lotus/bible.json)).

- **One permanent animated narrator** with the same voice, appearance and personality in every episode. Never rotated (owner rule).
- **Look**: a young woman with black hair falling over one eye, green streaks, green eyes and a light smile. She wears a long white coat with green lining and trim, a black high collar, dark trousers and black boots, and carries a glowing green lantern. Anime cel style in the black / green / white palette of the owner's style reference (the "HOSHI" sheet, used for style only, not stored here).
- **Personality**: calm, kind, a little uncanny. A keeper of strange stories; speaks softly, never rushes a scare, smiles at the dark. Warm with the audience, never cruel; reacts to the story but never spoils it.
- **Signature**: her lantern's light follows the story's mood: amber for safety, green for mystery, red for danger. It ties her to the lighting engine and reads in a thumbnail.
- **Role in an episode**: opens and closes the story (hook or framing line, final line and "next episode" hook) and appears at chosen moments; the story world carries most of the screen time.
- **Identity lock**: the reference image hash, model, seed and prompt tags are recorded; every new image of her is checked automatically and by the owner. Her voice is still to be chosen (T-031).
- **Earlier concepts**: the code-drawn v2 sheets (rejected by the owner) and the other generated v3 concepts ([line-up](docs/research/assets/narrator-v3-lineup.jpg)) are kept as research.

## Lotus's universe and genres

**Owner direction (2026-12-12):** Lotus is FACTORY's official storyteller across every genre, not only horror. She is a persistent virtual creator with her own universe. Engine and files: [prototypes/storyteller/](prototypes/storyteller/README.md); research and measurements: [docs/research/2026-12-12-lotus-storyteller.md](docs/research/2026-12-12-lotus-storyteller.md).

- **Genres**, each a separate module with its own story rules, environments, camera, sound, pacing, emotional delivery and look: horror and paranormal, science fiction, dark fantasy, mystery and suspense, emotional, history and mythology, philosophical and hypothetical, comedy and adventure, original episodic series.
- **What never changes**: her face, hair length, covered right eye, green streak, green eyes, white coat with green trim, black high collar and green lantern. Only the lantern's flame and glow change colour with the mood. Scene light may tint her by at most 12%; weather and particles render behind her.
- **Where she appears**: inside the story's world (in the world, as a witness at the edge of the scene, or speaking to the viewer), never as a slideshow host. At least a quarter of every story's beats place her in the world, and never three beats in a row without her.
- **Universe, the Lantern Archive**: every story leaves an ember; Lotus walks into stories so they are remembered and carries one ember home each time (the ember count rises with every video). Her home is the Stillhouse. A pale moth appears once in every video. The Hush erases stories nobody tells, and is the series' threat. Her covered eye is said to see how stories end, and is never shown.
- **Formats**: standalone shorts (40–75 s) and the episodic series *Embers* (Episode 1 written; each episode works alone and ends on a cliffhanger).
- **Signature lines**: "Another one for the lantern." and "Keep a light on." (series close). No calls to action inside stories.

## How the art is made

**Owner decision (2026-12-11, DEC-022):** characters and environments are generated by a dedicated image pipeline using open anime and cinematic models, then checked automatically and curated by the owner. Image-to-video animates chosen shots. Code orchestrates, composites, lights, edits, subtitles and renders, but never draws the characters. The quality bar is professional anime key art, not placeholders. Research: [docs/research/2026-12-11-image-pipeline.md](docs/research/2026-12-11-image-pipeline.md).

## Look

| Element | Direction |
| --- | --- |
| Rendering | 2D cel-shaded, flat colours, one or two hard shadow shapes per form, bold silhouettes, readable at phone size |
| Light | Motivated, dramatic light: phone screens, lanterns, windows, lightning, light under doors. Darkness is a design tool |
| Colour | Brand palette black / dark green / light green / white; each episode adds a mood palette (cold blue for dread, amber for warmth, red for danger) |
| Camera | Cinematic shots: establishing wide, slow push-in on a clue, close-up on a reaction, insert shots of objects, a held shot before a scare |
| Text | Subtitles only, plus diegetic text (phone screens, notes, signs). No slide-style headings |
| Format | 1080×1920 vertical first; 45–90 s episodes; long-form compilations later |

## Sound

Sound carries half the fear. Every episode has a room tone or ambience bed, motivated effects (rain, knocks, buzzes, footsteps), a rising element under the build-up (drone, heartbeat), silence before the turn, and a sting on the twist. Effects are synthesised in code where possible, otherwise taken only from CC0 or licence-checked libraries (see the research note). Music is original or CC0; never a commercial track.

## Storytelling rules

1. **Hook in the first two seconds**: an image and a line that pose a question ("One new voicemail. From her own number.").
2. **Show, don't tell**: environmental clues on screen (two mugs, one still warm; feet under a door) do work the narration doesn't.
3. **Build**: each beat raises the stakes; sound and light tighten as it goes.
4. **Fair twist**: the ending is unexpected but the clues were there. Re-watching should reward the viewer.
5. **Earned emotion**: no cheap shock, gore or real tragedy for clicks.
6. **Series memory**: recurring places, objects and characters carry across episodes; each episode ends on a hook into the next.

## Audience and safety

- Horror and suspense episodes are **not made for kids** and are marked so on upload; the anime look must not make them appear aimed at children (YouTube's child-safety policy removes family-targeted content with mature themes; see the research note). Owner decision: T-032.
- No real people, no real crimes or victims, no real brands or places shown in a damaging way; fiction is labelled as fiction where it could be mistaken for fact.
- Any realistic synthetic content is disclosed as YouTube requires.

## What stays from earlier research

Production stack (Remotion, Kokoro, whisper.cpp, Rhubarb, FFmpeg), the character rig and identity lock (DEC-015 to DEC-017), the asset licence rules, and every report in [docs/research/](docs/research/). The animal mascot concepts (Sepi, Bramble, Glim) and the seven explainer launch styles are kept as research; they are no longer the brand's direction (T-025 superseded by T-030).
