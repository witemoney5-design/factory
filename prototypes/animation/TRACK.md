# Lotus performance track (shared format, 2026-12-17)

The animation overhaul splits into parts that work in parallel. They meet in one file:
- the **performance track**, written by the lip-sync and performance director (`prototypes/animation/lipsync/`);
- read by the layered rig (`prototypes/animation/rig/`, Remotion player) and the neural puppet test (`prototypes/animation/neural/`).

Runtime files live outside Git in `/home/user/anim/<production>/`. For Prototype A that is `/home/user/anim/protoA/`.

```json
{
  "version": 1,
  "fps": 30,
  "duration_s": 15.2,
  "audio": "/home/user/anim/protoA/audio/narration.wav",
  "text": "the spoken line",
  "genre": "horror",
  "visemes":    [{"t": 0.00, "v": "X"}, {"t": 0.31, "v": "B"}],
  "words":      [{"t0": 0.31, "t1": 0.62, "w": "Hello"}],
  "blinks":     [{"t": 1.84, "dur": 0.14}],
  "brows":      [{"t": 0.0, "v": "neutral", "amt": 0.0}],
  "gaze":       [{"t": 0.0, "x": 0.0, "y": 0.0}],
  "head":       [{"t": 0.0, "yaw": 0.0, "pitch": 0.0, "roll": 0.0}],
  "breath":     [{"t": 0.0, "phase": "in"}],
  "expression": [{"t": 0.0, "v": "warm"}],
  "gesture":    [{"t": 5.2, "v": "lift_lantern", "dur": 1.2}],
  "emphasis":   [{"t": 3.1, "strength": 0.7}]
}
```

- `visemes`: Rhubarb Lip Sync mouth shapes, held from `t` until the next entry. The shapes are A (closed: M, B, P), B (slightly open, teeth: most consonants), C (open: EH, AE), D (wide open: AA), E (rounded: AO, ER), F (puckered: UW, OO, W), G (F, V), H (L) and X (rest).
- `head`: angles in degrees. Small values (|yaw| ≤ 12, |pitch| ≤ 8, |roll| ≤ 6) are interpolated with ease-in-out between keys.
- `gaze`: −1 to 1 in screen space.
- `expression`: one of the canon expressions in `prototypes/storyteller/canon/lotus.json`.
- Every list is sorted by `t`. Players interpolate between keys or hold them; they never invent motion that is not in the track, except continuous secondary motion (hair, coat, breathing amplitude), which is simulated from the track.

## Prototype A (owner brief, 2026-12-17)

15 s, 1080×1920, 30 fps. Lotus speaks directly to the camera with synchronised lips, natural blinking, eyebrow and expression changes, subtle head motion, breathing and hair sway, in a dim room that has its own gentle motion (candle flicker, dust). The voice is the locked canon voice af_heart. The line:

> Hello, I'm Lotus. I collect the stories nobody finished telling. Some are kind. Some are not. Tonight's is about a door that only opens from the other side... so stay near my light, and whatever you hear, don't answer it.

Not allowed: moving or scaling the whole image, a static mouth while she speaks, a cutout floating over a background.
