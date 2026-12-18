---
name: lotus-production
description: Map of the Lotus animation and episode tooling and how to reuse it. Covers the identity rules, voices, lip sync, the layered rig, the neural face, the City episode tools and the quality rules. Use before any Lotus image, animation, episode or render work.
---
# Lotus production map

**Identity (never changes):**
- black hair with a green streak;
- hair covering one eye (the hidden eye never shows);
- green iris;
- white coat with green trim;
- green-glowing lantern.

Clothing may change per world.

The identity gates live in `identity.py`: CCIP head distance, iris_green, hair_mass, colour, single_person.

**Load only what the task needs:**
- **Canon, worlds, story schema and compiler:** `prototypes/storyteller/` (universe/, compile.py, CREATIVE-DIRECTION.md).
- **Performance track format** (visemes, blinks, gaze, gestures): `prototypes/animation/TRACK.md`.
- **Lip sync** (Kokoro voice af_heart, Rhubarb): `prototypes/animation/lipsync/`.
- **Layered in-scene rig and Remotion player:** `prototypes/animation/rig/README.md` and `prototypes/animation/remotion/`. Build with `python3 -m prototypes.animation.rig.build <base.png> --out <rigdir>`.
- **Neural face close-ups:** `prototypes/animation/neural/`. Credit required: "Talking Head(?) Anime from a Single Image 3 models by Pramook Khungurn, CC BY 4.0".
- **City episode tools:** `prototypes/animation/city/`.
- **Prototype B:** `prototypes/animation/protoB/`.
- **Licence decisions** (allowed and rejected models): `docs/research/2026-12-17-character-animation.md`.
- **Runtime media** (not in git): `/home/user/anim/`.

**Rules:**
- Hold `flock /home/user/studio/heavy.lock` for all model work. The machine has 4 CPUs, 15 GB RAM and no GPU.
- The owner's quality checks reject floating cutouts, static mouths, whole-frame bounce, slideshows and identity drift.
- Master the audio to about -14 LUFS.
- Nothing is published or paid for without the owner.
