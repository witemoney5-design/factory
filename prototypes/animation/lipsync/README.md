# Lotus lip-sync and performance director (T-059)

This package turns narration audio and its text into the **performance track** defined in [../TRACK.md](../TRACK.md). The track contains visemes, words, blinks, brows, gaze, head, breath, expression, gesture and emphasis. Everything runs on the CPU, needs no lock and is deterministic for a given seed.

## Pipeline

| Step | Command (run from `/home/user/factory`) | Output |
| --- | --- | --- |
| 1. Narration | `python3 -m prototypes.animation.lipsync.narrate --plan prototypes/animation/lipsync/fixtures/protoA-delivery.json --out /home/user/anim/protoA/audio` (or `--text "..." --genre horror`) | `narration.wav` (48 kHz mono, 16-bit) and `narration.timing.json` (phones and words) |
| 2. Track | `python3 -m prototypes.animation.lipsync.perform /home/user/anim/protoA/audio/narration.wav --text "..." --genre horror --out /home/user/anim/protoA/track.json` | `track.json` and `track.report.json` |
| 3. Preview | `python3 -m prototypes.animation.lipsync.preview /home/user/anim/protoA/track.json --out /home/user/anim/protoA/audio/track-preview.mp4 [--frames-at 9.43,12.2]` | a debug face-diagram video with the audio |
| Tests | `python3 -m unittest discover -s prototypes/animation/lipsync/tests -t .` | 13 tests, about 9 s (Measured) |

### One-time setup (outside Git)

- Rhubarb 1.14.0: `/home/user/tools/Rhubarb-Lip-Sync-1.14.0-Linux/` (override with `RHUBARB=`).
- Kokoro with durations: `/home/user/tools/kokoro-dur/model_dur.onnx`. Build it with `/home/user/tools/lipsync-venv/bin/python -I tools/expose_durations.py <kokoro model.onnx> <out>`. The venv contains `onnx` 1.23.2.

## How it works

- **Exact phoneme timing.** kokoro-js returns only the waveform. However, the ONNX graph computes an integer duration for each phoneme token (`/encoder/Gather_output_0`). `tools/expose_durations.py` adds that tensor as a second output and changes nothing else. `tts_durations.mjs` runs the modified model with kokoro-js's own phonemiser, tokenizer and af_heart voice style.
  - The audio matches `tts.generate` (Measured): max |diff| 1.3e-6, which is float noise.
  - One duration frame is 600 samples, or 25 ms (Measured).
- **Delivery.** Each sentence is synthesised separately, trimmed of Kokoro's own silence and placed with chosen pauses: 0.22–0.42 s at sentence ends and 0.77 s at "...". Speed goes from 1.0 in the warm opening to 0.88 in the warning. The plan is in `fixtures/protoA-delivery.json`, and these choices are Assumptions.
- **Calibration.** Kokoro's token times run about 50 ms late against the audio (Measured three ways):
  - cross-correlation of predicted loudness with the envelope: −0.05 s;
  - Rhubarb's independently recognised word starts: Kokoro median +0.057 s later;
  - energy onsets: 50–120 ms earlier than Kokoro's first phone.

  `perform` measures this offset on each file and applies it. It also cuts phones where the audio is silent, because Kokoro gives a sentence-final consonant the trailing silence too.
- **Visemes.**
  - Track 1 is Rhubarb with `-d` (the transcript) and `--extendedShapes GHX`.
  - Track 2 maps Kokoro phones to Rhubarb shapes with a port of Rhubarb's own rules (`animationRules`, `roughAnimation`, `pauseAnimation`: `g2p.py`).
  - Both tracks are scored against the audio and against each other (`track.report.json`).
  - The fused track uses Kokoro as the base, forces rest wherever the audio is silent for ≥ 0.15 s, and fills from Rhubarb where Kokoro says rest but the audio sounds.
  - It is then reduced to 30 fps and smoothed: **anticipation 1 frame** (every change one frame early) and **minimum hold 2 frames**. A short closure (A) or open vowel is lengthened rather than dropped.
- **Director** (`perform.py`, profiles in `profiles.py`). One seeded generator drives every choice.
  - Moods come from a lexicon per sentence and map to canon expressions. For Prototype A, warm→calm, then knowing, then ominous→concerned.
  - Emphasis is scored from loudness peak, pitch excursion, lengthening, stress and negation.
  - Blinks:
    - 2–6 in every 10 s window;
    - gamma-irregular intervals;
    - preferred just after phrase ends;
    - never within ±0.3 s of emphasis.
  - Brows raise on emphasis and questions and furrow on ominous lines.
  - Gaze holds the camera with micro-saccades. It looks away on phrases such as "the other side" (held through the "..." pause) and in thinking pauses.
  - Head:
    - nods on emphasis;
    - tilts on questions;
    - lowers the chin on ominous lines;
    - yaws a little with look-aways;
    - sways slowly, and the sway settles in pauses.
  - Breath inhales in each gap before a phrase.
  - Gestures are triggered by text and limited to the genre's allowed list. "stay near my light" → `raise` (label `lift_lantern`) and "don't answer" → `shield`.
  - Genre profiles change mouth amplitude, blink rate and duration, brow amounts, nod and tilt size, saccade rhythm, breath depth and the mood→expression map.

## Measured on Prototype A (15.45 s, horror, seed from text)

| Check | Rhubarb | Kokoro phones | Final track |
| --- | --- | --- | --- |
| mouth at rest in silences ≥ 0.15 s | 0.845 | 0.835 | 0.976 |
| loudest 25 % of frames with an open shape | 0.51 | 0.58 | 0.60 |
| P/B/M with a closed mouth (8 recognised by Rhubarb) | 8/8 | 8/8 | 8/8 |
| OW/UW/AO/W with a rounded shape (11) | 11/11 | 11/11 | 11/11 |
| correlation of mouth openness with loudness | 0.08 | 0.17 | 0.17 |

- The two tracks agree exactly on 77 % of 10 ms frames.
- After calibration, Kokoro and Rhubarb word timings differ by a median of 0.007 s, with a 90th-percentile |diff| of 0.044 s, over 40/40 words.
- The preview frames were checked by eye at "I'm", "Some", "opens" and "my" (closed), "door", "so" and "you" (rounded) and in the pauses (rest).
- The weak openness–loudness correlation is expected: B (teeth, "ee") is loud but narrow.

Timings for 15.45 s of audio (Measured, shared 4-CPU machine under load 4–5):

| Step | Time |
| --- | --- |
| narration (incl. model load and resample) | 12.4–13.6 s |
| `perform` | 7.8–11.4 s, almost all of it Rhubarb |
| preview | 7.6–9.7 s |

## What the rig player does with each channel

- **visemes**: hold each shape from `t` to the next key; do not tween (the timing already anticipates by one frame). `amt` (0–1) may scale the jaw/lip opening (horror whisper ≈ 0.8×).
- **words**: captions or debugging only.
- **blinks**: close the lids over `dur` (fast close, slower open). Blinks override eye openness.
- **brows**: `v` ∈ neutral, raise, raise_one (right brow only), furrow; `amt` 0–1. Interpolate `amt` linearly. Holds are already in the keys, so linear interpolation gives quick moves.
- **gaze**: linear interpolation between keys gives fast saccades and steady holds. x and y run from −1 to 1, with +y up.
- **head**: ease-in-out between keys, in degrees. Pitch is positive when the chin goes down, and roll is positive when the head tilts to its right. Apply to the head layer only, never to the whole image.
- **breath**: `in` raises chest and shoulders by `amt` over `dur`, `out` lowers them slowly while she speaks, and `rest` is idle breathing. Hair and coat sway follow from it.
- **expression**: crossfade to the canon expression over `blend` s; `mood` is informative.
- **gesture**: `hold` is the base pose for the whole clip. Each other gesture starts at `t`, reaches its pose by `peak`, holds and returns over `dur`. `v` is a canon gesture id, and `label` is a finer action.
- **emphasis**: optional accents (for example a small lantern flare or a light pulse). Nods and brows already use it.

## Licences (verified in each tool's own repository, 2026-12-17)

| Tool | Licence | Source |
| --- | --- | --- |
| Rhubarb Lip Sync 1.14.0 | MIT. Dependencies (PocketSphinx, CMU Sphinx model, Boost, Flite, WebRTC and others) are BSD, MIT or Boost. | https://github.com/DanielSWolf/rhubarb-lip-sync/blob/master/LICENSE.md. Release zip sha256 `a9a9074862cff47b2d59b8bf399a678a3b0b74f9452ad6ad94cb292913dd8667` |
| kokoro-js 1.2.1 | Apache-2.0 | https://github.com/hexgrad/kokoro/blob/main/kokoro.js/package.json |
| Kokoro-82M-v1.0-ONNX | Apache-2.0 | https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX |
| onnx (Python, graph edit only) | Apache-2.0 | https://github.com/onnx/onnx/blob/main/LICENSE |
| onnxruntime-node | MIT | https://github.com/microsoft/onnxruntime/blob/main/LICENSE |
| numpy, Pillow, ffmpeg | already in the system image; not re-checked here | ffmpeg only resamples audio and encodes the debug preview |
