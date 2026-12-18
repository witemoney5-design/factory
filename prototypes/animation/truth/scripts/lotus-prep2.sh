#!/bin/bash
# T-069: larger mouth retake for the dawn shot, then rig layers for both Lotus shots (under the lock).
cd /home/user/studio && . .venv/bin/activate
M=/home/user/factory/prototypes/animation/truth/scripts/measure.py
CS=/home/user/factory/prototypes/animation/city/scripts
export CHARS_ROOT=/home/user/anim/truth/chars
flock /home/user/studio/heavy.lock python $M edits-dawn2 python $CS/sdxl_edit.py /home/user/anim/truth/jobs/edits-dawn2.json
while pgrep -f "edits-trench2.json" >/dev/null; do sleep 10; done
for c in lotus-trench lotus-dawn; do flock /home/user/studio/heavy.lock python $M prepchar-$c python $CS/prep_char.py $c; done
echo lotus-prep2-done
