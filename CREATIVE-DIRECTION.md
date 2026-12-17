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

- **Role (owner, 2026-12-17)**: Lotus is the **traveling host and narrator of a multiverse**. She travels between worlds, realities, civilisations, dimensions and times, and finds and tells the stories of the people, creatures and events in them. She is **not the protagonist**: each story has its own main and supporting characters, conflict, dialogue, emotional arc and ending. She is physically on screen **10-20% of the runtime**; the story's own animated scenes fill 80-90%, and she can narrate off screen. Example: she walks through a ruin, finds a relic, the camera goes into the past where we watch its story, and she returns at the end before traveling on.
- **What never changes**: one narrator with the same voice (af_heart), face, hair, covered right eye, green streak, green eyes, proportions, lantern and personality in every episode.
- **What may change (owner, 2026-12-17)**: her **clothing, per world** (medieval traveller, neon-city explorer, space explorer, gaslight investigator, winter, desert, royal court, deep water, modern, night investigator, or a world's own outfit). Every outfit keeps a green accent, a high collar and the lantern, and never covers her hair or eye. **One outfit per episode.** This replaces the earlier "never rotate her appearance" rule for clothing only.
- **Look (canonical outfit, the Archive keeper)**: a young woman with black hair falling over one eye, green streaks, green eyes and a light smile. She wears a long white coat with green lining and trim, a black high collar, dark trousers and black boots, and carries a glowing green lantern. Anime cel style in the black / green / white palette of the owner's style reference (the "HOSHI" sheet, used for style only, not stored here).
- **Personality**: curious, intelligent, adventurous, mysterious, occasionally sarcastic (at most one dry line in a serious episode), emotionally expressive, compassionate, capable of real fear, drawn to forgotten stories. She remembers earlier adventures. She never mocks the people of a world, never takes what is not given, never carries a weapon and never explains a twist after it lands. Full bible with behaviours, mannerisms, emotional range, sarcasm and fear rules: [canon/lotus.json](prototypes/storyteller/canon/lotus.json) (sections personality, history, travel, outfits, voice_direction).
- **Signature**: her lantern's light follows the story's mood: amber for safety, green for mystery, red for danger. It ties her to the lighting engine and reads in a thumbnail.
- **Identity lock**: the reference image hash, model, seed and prompt tags are recorded; every new image of her is checked automatically and by the owner. The face, hair and eye gates stay global; the coat gates must become per-outfit before non-white outfits are rendered (see the COSTUME DESIGNER role in [universe/agents.json](prototypes/storyteller/universe/agents.json) and the outfit records in [universe/data/outfits.json](prototypes/storyteller/universe/data/outfits.json)).
- **Earlier concepts**: the code-drawn v2 sheets (rejected by the owner) and the other generated v3 concepts ([line-up](docs/research/assets/narrator-v3-lineup.jpg)) are kept as research.

## Lotus's universe and genres

**Owner direction (2026-12-12, extended 2026-12-17):** Lotus is FACTORY's storyteller across every genre, and the host of a persistent multiverse. Engine and files: [prototypes/storyteller/](prototypes/storyteller/README.md) and its universe system [prototypes/storyteller/universe/](prototypes/storyteller/universe/agents.json); research: [docs/research/2026-12-12-lotus-storyteller.md](docs/research/2026-12-12-lotus-storyteller.md).

- **Genres**, each a separate module with its own story rules, environments, camera, sound, pacing, emotional delivery and look: horror and paranormal, science fiction, dark fantasy, mystery and suspense, emotional, history and mythology, philosophical and hypothetical, comedy and adventure, original episodic series.
- **The Lantern Archive**: an endless library between worlds. Every world that has told a story has a shelf, and every shelf ends in a door. Lotus lives in the Stillhouse inside it, keeps one ember from every story, and is threatened by the Hush, which erases stories nobody tells. A pale moth appears once in every video. Her covered eye is said to see how stories end, and is never shown.
- **Travel** ([rules](prototypes/storyteller/universe/rules/travel.json)): her lantern answers the story nearest to being forgotten and opens a frame onto it (a door, mirror, painting, book page, glowing symbol or crack in the world). Each crossing burns flame: she stays until it gutters, carries home only what was given to her freely, cannot change the past (she only witnesses it), and nothing alive crosses with her except the moth. Cinematic transitions are templates: threshold door, page turn, mirror step, ember trail, fracture, symbol gate in; lantern gutter, door closes, page close out; relic glow and memory ripple into the past.
- **Worlds** are generated deterministically from curated original tables with coherence rules (technology fits architecture, weather fits geography, creatures fit habitat, light fits era) and give the writer, image and sound steps a world bible: palette, lighting, soundscape, plate prompts, characters, a hidden mystery and story seeds. `python3 -m prototypes.storyteller.universe.worldgen --seed N --genre G`.
- **Storytelling modes**, rotated (never the same twice in a row): A Witness, B Investigator, C Participant, D Historian, E Traveler, F Survivor, G Guide, H Memory. **Openings** vary too: a new doorway, mid-adventure, a stranger speaking to her, a relic first, the Archive calling, already in the past, the aftermath.
- **Canonical database** ([universe/data/](prototypes/storyteller/universe/data/)): worlds, characters with one locked voice each (af_heart is Lotus's alone), objects, locations, mysteries with clues and secret answers, a timeline of consequences, relationships, recurring symbols, outfits and future hooks. Characters can return and consequences carry over; the continuity inspector rejects dead characters speaking, objects she no longer has, outfit changes mid-episode and mysteries closed twice, and checks that every name is explained the first time it is spoken, so each episode works for a new viewer.
- **Screen time**: schema-2 stories mark Lotus's presence per shot; the compiler warns outside 10-20% of runtime. The older rule (in the world in at least a quarter of beats, never three beats without her) still applies to the schema-1 stories written before 2026-12-17.
- **Formats**: standalone shorts (45-90 s), the episodic series *Embers* (three episodes, Halloway arc closed) and *The Lantern Archive* (episode 1, "The City Where Everyone Forgot the Sun", written: [lotus-city-01](prototypes/storyteller/stories/lotus-city-01.json)). Each episode works alone and seeds a thread.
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
