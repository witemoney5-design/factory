#!/bin/bash
cd /home/user/studio && . .venv/bin/activate
while pgrep -f "job-plates.json out/story/scifi/plates" >/dev/null; do sleep 15; done
B=/home/user/factory/prototypes/storyteller/build/scifi-01-tern
C=/home/user/factory/prototypes/storyteller/canon/lotus.json
python gen.py $B/job-poses.json out/story/scifi/poses
python - <<'PY'
import json, subprocess
for body, ex in json.load(open("/home/user/factory/prototypes/storyteller/build/scifi-01-tern/job-expressions.json")).items():
    if ex:
        subprocess.run(["python", "expressions.py", f"out/story/scifi/poses/{body}.png", "out/story/scifi/expr", "/home/user/factory/prototypes/storyteller/canon/lotus.json", ",".join(ex), body.split("--")[-1]])
PY
python expressions.py characters/lotus/reference.png out/expr-sheet $C curious,awed,concerned,knowing,afraid,sad,laughing,determined full
echo ALLDONE
