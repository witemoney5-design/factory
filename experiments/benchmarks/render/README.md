# T-053 render: strict QC, mastering, scene rendering (Claude, 2026-12-17/18)

Code: `pipelines/render/`. Raw data: `raw/`. Every number below is **Measured** on this machine (4 CPU, 15 GB)
unless labelled otherwise. Calibration is reproducible with `python3 experiments/benchmarks/render/calibrate_qc.py`.
No step here took the heavy lock (decode-only work, about 1 CPU).

## Commands

```
python3 -m pipelines.render.visual_qc FILE.mp4 [--track track.json] [--mouth-box x,y,w,h] [--face-box x,y,w,h] \
        [--char-box x,y,w,h] [--speech-audio narration.wav] [--lotus-render-json render.json]
python3 -m pipelines.render.master IN.mp4 OUT.mp4 [--lufs -14 --tp -1]     # loudness mastering, video copied untouched
python3 -m pipelines.render.inspect FILE.mp4 [--profile draft]             # technical inspection
python3 -m pipelines.render plan|render|full|verify|status ...             # scene-level rendering (see __main__.py)
python3 -m unittest tests.test_render_scenes tests.test_render_inspect tests.test_render_concat tests.test_render_qc tests.test_render_master
```

From Python: `visual_qc.qc(file, mouth_track=, face_track=, char_track=, visemes=, speech_audio=)` and
`master.master(src, dst)`. Tracks are `{frame: [x,y,w,h]}` or one static `[x,y,w,h]` box in source pixels.

## Strict visual QC: what each check measures

| check | rejects | measurement (thresholds in `pipelines/render/visual_qc_targets.json`) |
| --- | --- | --- |
| whole_frame_bounce | a camera move or bounce over a still picture | share of 1 s windows where the picture moves as a whole (similarity model ≥ 0.25 px per 0.1 s at 270 px wide, in ≥ 50 % of pairs) and the subject does not deform; fail ≥ 0.25 |
| slideshow_static | long holds where nothing comes alive | per 1 s window, the peak non-rigid residual in the subject (face box, else character box, else frame) after removing pan, zoom and rotation and a ±2 px local search; alive at ≥ 15 luma levels; fail if static share ≥ 0.5 or a static run ≥ 4 s |
| still_image_cuts | frequent cuts between still images | ffmpeg scdet cuts (score ≥ 10); fail if ≥ 4 cuts/min and ≥ 50 % of the time between cuts is static |
| static_mouth | a still mouth while speech plays | mouth-box change minus the change of same-size boxes beside it (camera and cut-out moves cancel), correlated with the speech energy (5-frame smoothing, ±0.5 s); fail if the correlation < 0.3 or the mean speech excess < 0.1 |
| av_sync | A/V desync | stream start offset ≤ 0.05 s, duration difference ≤ 0.1 s, and the lip-sync lag (lag of the best mouth/energy correlation, minus a 1-frame estimator bias) within +45 / -125 ms, ITU-R BT.1359 detectability (**Reported**, not re-checked in this session); only when the correlation is ≥ 0.3 |
| floating | feet in frame with no ground contact | luma of a band under the feet ÷ the floor beside the figure; contact at ≤ 0.85; fail if ≥ 50 % of the frames with feet visible lack it; not applicable when the feet are out of frame |
| loudness | outside -14 LUFS ±2, true peak above -1 dBTP | ebur128, as in `inspect.py` |

Why deformation and not frame difference: the Lotus demos move a lot in pixel terms (camera pushes, particles,
captions), and a still picture under a zoom leaves resampling residue. After the global similarity warp, Ken Burns
and the synthetic slideshow leave **0** blocks above 6 luma levels at p90. The comedy demo's background particles
deform as many blocks as protoA's face, so whole-frame counts do not separate them. The face interior does: the
Lotus cut-outs never deform there, and the rig's mouth, blinks and hair do.

## Calibration (Measured, 2026-12-18)

protoA boxes come from `rig.json` (mouth sprite rect; face = inner 70 % of the head pivot box). Lotus boxes come from
`render.json` through `lotus_track.py`, a port of the composition's placement maths, checked by drawing them on
frames. Lip-sync shifted copies are protoA-rig with the audio re-encoded 200 ms late or early.

| case | expected | failed checks | median window peak subject residual | bounce | static | longest static s | cuts/min | still-image share | mouth excess (speech) | mouth/energy corr | lip-sync ms | contact ratio | LUFS |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| protoA-rig.mp4 | pass | loudness | 22.4 | 0.0 | 0.125 | 1.0 | 0 | 0 | 0.377 | 0.327 | +33 | n/a (feet out of frame) | -22.3 |
| protoA-rig-v2.mp4 | pass | loudness | 22.3 | 0.0 | 0.125 | 1.0 | 0 | 0 | 0.401 | 0.331 | +33 | n/a | -22.3 |
| protoA-rig-v1.mp4 | weaker | loudness | 24.4 | 0.0 | 0.125 | 1.0 | 0 | 0 | 0.737 | 0.468 | 0 | n/a | -22.3 |
| protoA-rig-mastered.mp4 | pass | **none** | 22.4 | 0.0 | 0.125 | 1.0 | 0 | 0 | 0.377 | 0.327 | +33 | n/a | **-14.0** |
| protoA-rig, audio 200 ms late | fail | av_sync, loudness | 22.4 | 0.0 | 0.125 | 1.0 | 0 | 0 | 0.377 | 0.327 | **-167** | n/a | -22.3 |
| protoA-rig, audio 200 ms early | fail | av_sync, loudness | 22.4 | 0.0 | 0.125 | 1.0 | 0 | 0 | 0.377 | 0.327 | **+233** | n/a | -22.3 |
| comedy-01-ghost-cafe (cut-out demo) | fail | slideshow_static, still_image_cuts, static_mouth, loudness | 6.6 | 0.231 | 1.0 | 39 | 15.6 | 1.0 | -3.09 | -0.04 | not measurable | n/a | -19.7 |
| horror-01-knocks (cut-out demo) | fail | whole_frame_bounce, slideshow_static, still_image_cuts, static_mouth, loudness | 8.3 | 0.268 | 0.929 | 33 | 7.5 | 1.0 | -0.55 | 0.09 | not measurable | n/a | -18.1 |
| scifi-01-tern (cut-out demo) | fail | whole_frame_bounce, slideshow_static, still_image_cuts, static_mouth, loudness | 7.3 | 0.527 | 0.782 | 21 | 13.2 | 0.697 | -0.46 | -0.11 | not measurable | n/a | -18.6 |
| my-video/out/kenburns.mp4 | fail | whole_frame_bounce, slideshow_static | 4.6 | 0.70 | 1.0 | 10 | 0 | 1.0 | - | - | - | - | no audio |
| LivePortrait driving d3 (real face video) | pass (motion) | loudness only | 39.6 | 0.167 | 0.167 | 2 | 0 | 0 | - | - | - | - | -70 (silent) |
| LivePortrait driving d10 (real face video) | pass (motion) | loudness only | 59.1 | 0.0 | 0.0 | 0 | 0 | 0 | - | - | - | - | -11.0 |
| synthetic local motion | pass | none | 150 | 0.0 | 0.0 | 0 | 0 | 0 | - | - | - | - | - |
| synthetic slideshow (Ken Burns + cuts) | fail | bounce, static, cuts | 4.0 | 1.0 | 1.0 | 9 | 13.3 | 1.0 | - | - | - | - | - |
| synthetic figure with contact shadow | floating passes | (static, loudness: the clip is a still) | - | - | - | - | - | - | - | - | - | 0.615 | - |
| synthetic figure without shadow | floating fails | floating (+ static, loudness) | - | - | - | - | - | - | - | - | - | 1.108 | - |
| synthetic talking mouth | mouth passes | loudness | - | - | - | - | - | - | 17.1 | 0.862 | 0 | - | - |
| synthetic static mouth | mouth fails | static_mouth (+ static, loudness) | - | - | - | - | - | - | 0.0 | (flat) | - | - | - |

Reading the numbers:
- protoA passes every visual check. Its only failure is loudness (-22.3 LUFS); the mastered copy passes everything.
- **protoA-rig-v1 does not score weaker on these checks.** It has more mouth change (0.737 against 0.377) and a
  higher mouth/energy correlation. Whatever makes v1 weaker is not measured here (for example identity or artefacts).
- The demos fail on still images, cuts every 4-8 s and a static mouth. comedy passes the bounce check (0.231 < 0.25)
  because its camera mostly holds still; scifi bounces most (0.527).
- **Floating could not be measured on the demos**: every Lotus shot puts the feet below the frame edge (0 % of
  frames with feet visible). The check works on synthetic clips; it needs real footage with visible feet before
  its 0.85 threshold is trusted.
- Lip-sync: the shifted copies move the estimate by exactly ±200 ms (+33 → -167 / +233), so relative accuracy is
  one frame (33 ms). The 1-frame bias was measured on the synthetic perfectly synced clip. Real lip-sync of protoA
  reads +33 ms (mouth slightly after the sound), inside the limits.
- Without a face or character track the liveness checks use the whole frame. Particle overlays then count as
  life, so a slideshow with heavy particles can pass. The Lotus pipeline should always pass tracks.

## Loudness mastering (Measured)

`pipelines/render/master.py`: loudnorm pass 1 measures, pass 2 applies the values (linear when the peak allows,
otherwise loudnorm's dynamic mode), targeting a true peak 0.5 dB under the ceiling for AAC overshoot. The video
stream is stream-copied; the packet md5 is checked. The output is re-measured with ebur128, and one static
correction is applied if it is still off target.

| file | before | after | mode | video stream |
| --- | --- | --- | --- | --- |
| /home/user/anim/protoA/protoA-rig-mastered.mp4 | -22.3 LUFS, -6.3 dBTP, LRA 1.9 | **-14.0 LUFS, -1.5 dBTP**, LRA 2.0 | dynamic | identical md5 |

Wall time is 3.2 s for the 15.5 s clip. `inspect.py` on the result: pass, A/V difference 0.01 s.

## Technical inspection of the finished demos (Measured, `raw/inspect-demos.json`)

| file | result | integrated / true peak / LRA | format | other |
| --- | --- | --- | --- | --- |
| comedy-01-ghost-cafe.mp4 | FAIL: loudness | -19.7 LUFS / -3.1 dBTP / 7.9 LU | 1080x1920, 30 fps, h264 High, yuv420p, AAC 48 kHz, 1152 frames, 18.3 MB | black 0-0.17 s (lead-in), no holds, A/V diff 0.000 s |
| horror-01-knocks.mp4 | FAIL: loudness | -18.1 / -2.9 / 3.6 | same, 1678 frames, 22.2 MB | black 0-0.17 s, A/V diff 0.003 s |
| scifi-01-tern.mp4 | FAIL: loudness | -18.6 / -3.0 / 5.7 | same, 1637 frames, 28.5 MB | black 0-0.17 s, A/V diff 0.004 s |
| protoA-rig.mp4 | FAIL: loudness | -22.3 / -6.3 / 1.9 | 1080x1920, 464 frames, 7.0 MB | no black, no holds |
| protoA-rig-mastered.mp4 | PASS | -14.0 / -1.5 / 2.0 | same | A/V diff 0.010 s |

No decode errors in any file. freezedetect found no holds of 1 s or more (the grain overlay changes every frame).

## Scene-level rendering and quality profiles: status

Built and unit-tested: scene derivation from render.json (shot or beat), the scene cache, video-only frame-range
renders, the concat demuxer, a single audio mux, verification against a full render, and profiles
(`pipelines/render/profiles.json`). Measured end to end on Remotion: a 60-frame muted frame-range render from a
pre-built bundle (1080x1920, 60 frames, 16.8 s wall including about 8 s of startup, concurrency 2, 2026-12-17, under
the heavy lock). Bundling is about 1-2 s once rspack's cache is warm.

**Not measured:** the full-render concurrency sweep (1, 2, 4), the scene-parallel render, the cache re-render
and the draft/standard/cinematic comparison. On 2026-12-18 the coordinator ruled out taking the heavy lock, and the
original task requires every Remotion render to run under it. These benchmarks need a lock window of about 40 min.
Until they run, the profiles beyond `standard` (Remotion's defaults, what the queue uses today) are design
judgments (Assumption), not measured recommendations.
