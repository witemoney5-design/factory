#!/bin/bash
# T-069 retakes: handshake + kickabout (the first meeting plate drew a giant monolith), then a one-hand button close-up
# and a round ball (the first ball came out oval). Two short batches, lock released between them.
while pgrep -f gen-chain.sh >/dev/null; do sleep 30; done
cd /home/user/studio && . .venv/bin/activate
for b in truth-plates-c1 truth-plates-c2; do
  flock /home/user/studio/heavy.lock python /home/user/factory/prototypes/animation/truth/scripts/measure.py gen-$b \
    python gen.py /home/user/factory/prototypes/animation/truth/jobs/$b.json /home/user/anim/truth/gen/$b
  sleep 20
done
