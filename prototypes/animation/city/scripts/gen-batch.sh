#!/bin/bash
# Run one studio gen.py job under the shared heavy lock (one batch <= ~25 min), with measured time and RAM.
# Usage: gen-batch.sh <label> <job.json> <outdir>
set -e
cd /home/user/studio && . .venv/bin/activate
M=/home/user/factory/prototypes/animation/city/scripts/measure.py
flock /home/user/studio/heavy.lock python $M "$1" python gen.py "$2" "$3"
