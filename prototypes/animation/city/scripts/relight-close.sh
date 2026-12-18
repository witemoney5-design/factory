#!/bin/bash
# Relight the Lotus close-up into the dark gallery with T-060's relight.py (night grade + SDXL img2img 0.45,
# identity gates, iris repair), under the heavy lock.
cd /home/user/factory
M=/home/user/factory/prototypes/animation/city/scripts/measure.py
flock /home/user/studio/heavy.lock /home/user/studio/.venv/bin/python $M relight-close /home/user/studio/.venv/bin/python -m prototypes.animation.rig.relight \
  /home/user/anim/city/lotus/l-close-r0-s677092.png /home/user/anim/city/lotus/l-close-relit.png --seeds 11,12 \
  --prompt "1girl, solo, black hair, medium hair, hair over one eye, green streaked hair, green eyes, ivory greatcoat, green trim, black high collar, upper body, looking to the side, closed mouth, warm golden light on face, dark gallery, night, darkness"
