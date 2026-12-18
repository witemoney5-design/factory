#!/bin/bash
# T-069: plate prep + rig edits for the Lotus dawn shot, then rig layers for both Lotus shots (all under the lock).
cd /home/user/studio && . .venv/bin/activate
M=/home/user/factory/prototypes/animation/truth/scripts/measure.py
CS=/home/user/factory/prototypes/animation/city/scripts
export CHARS_ROOT=/home/user/anim/truth/chars
flock /home/user/studio/heavy.lock python $M prep-lotus-dawn python $CS/prep.py /home/user/anim/truth/gen/truth-lotus/l-dawn-pick.png /home/user/anim/truth/layers/lotus-dawn --no-lights
flock /home/user/studio/heavy.lock python $M edits-dawn python $CS/sdxl_edit.py /home/user/anim/truth/jobs/edits-dawn.json
while pgrep -f "edits-trench.json" >/dev/null; do sleep 15; done
for c in lotus-trench lotus-dawn; do flock /home/user/studio/heavy.lock python $M prepchar-$c python $CS/prep_char.py $c; done
echo lotus-prep-done
