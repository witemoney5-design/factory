#!/bin/bash
# T-069: SDXL batches for the Christmas truce video, each under the shared heavy lock (released between batches).
cd /home/user/studio && . .venv/bin/activate
M=/home/user/factory/prototypes/animation/truth/scripts/measure.py
J=/home/user/factory/prototypes/animation/truth/jobs
O=/home/user/anim/truth/gen
for b in truth-plates-a truth-plates-b truth-lotus; do
  flock /home/user/studio/heavy.lock python $M "gen-$b" python gen.py "$J/$b.json" "$O/$b"
  sleep 20
done
echo chain-done
