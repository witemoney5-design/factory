#!/bin/bash
# Upscale (Real-ESRGAN) + depth (Depth-Anything-V2-Small) + light detection for each plate, under the heavy lock.
# Usage: prep-plates.sh <gen-subdir> <id> [<id> ...]
cd /home/user/studio && . .venv/bin/activate
P=/home/user/factory/prototypes/animation/city/scripts/prep.py
M=/home/user/factory/prototypes/animation/truth/scripts/measure.py
D=$1; shift
for id in "$@"; do
  name=${id#t-}
  flock /home/user/studio/heavy.lock python $M "prep-$name" python $P /home/user/anim/truth/gen/$D/$id.png /home/user/anim/truth/layers/$name
done
