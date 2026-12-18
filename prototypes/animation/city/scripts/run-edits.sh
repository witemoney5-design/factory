#!/bin/bash
# Rig variants by SDXL inpainting, in holds of <= ~20 min of the heavy lock, then the close-up relight.
cd /home/user/studio && . .venv/bin/activate
M=/home/user/factory/prototypes/animation/city/scripts/measure.py
E=/home/user/factory/prototypes/animation/city/scripts/sdxl_edit.py
flock /home/user/studio/heavy.lock python $M edits-a python $E /home/user/anim/city/jobs/edits-a.json
sleep 30
flock /home/user/studio/heavy.lock python $M edits-b python $E /home/user/anim/city/jobs/edits-b.json
sleep 30
/home/user/factory/prototypes/animation/city/scripts/relight-close.sh
