#!/bin/bash
# T-069 v2 retakes after review: a round 1914 football (3 candidates), then period-correct meeting plates
# (handshake, hands with a button, group, wide crowd; 2 candidates each). Three short batches; the heavy lock is
# released between them so other prototypes can run.
cd /home/user/studio && . .venv/bin/activate
M=/home/user/factory/prototypes/animation/truth/scripts/measure.py
J=/home/user/factory/prototypes/animation/truth/jobs
for b in ${BATCHES:-truth-v2-ball truth-v2-meetA truth-v2-meetB}; do
  flock /home/user/studio/heavy.lock python $M gen-$b python gen.py $J/$b.json /home/user/anim/truth/gen/$b
  sleep 20
done
# Round 2 (meetC, meetD) after review of round 1: caps read Soviet (red band, star), a raised-arm pose, a gift box
# and a star in the hands plate. Run with BATCHES="truth-v2-meetC truth-v2-meetD".
