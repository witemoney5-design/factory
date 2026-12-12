#!/bin/bash
cd /home/user/studio && . .venv/bin/activate
B=/home/user/factory/prototypes/storyteller/build/scifi-01-tern
python gen.py $B/job-poses.json out/story/scifi/poses
python - <<'PY'
import json, subprocess, os
m = {s["id"]: s for s in json.load(open("out/story/scifi/poses/manifest.json"))["shots"]}
for body, ex in json.load(open("/home/user/factory/prototypes/storyteller/build/scifi-01-tern/job-expressions.json")).items():
    todo = [e for e in ex if not os.path.exists(f"out/story/scifi/expr/{body}--{e}.png")]
    if todo and body in m and not m[body]["best"].get("rejected"):
        subprocess.run(["python", "expressions.py", f"out/story/scifi/poses/{body}.png", "out/story/scifi/expr", "/home/user/factory/prototypes/storyteller/canon/lotus.json", ",".join(todo), body.split("--")[-1]])
    elif todo: print(f"skip expressions for {body}: pose rejected", flush=True)
PY
echo POSES_EXPR_DONE
cd /home/user/my-video && node scripts/lotus-build.mjs scifi-01-tern /home/user/studio/out/story/scifi bf_emma 2>&1 | grep -v "^\s*'" | tail -15
npx remotion render LotusEpisode out/lotus/scifi-01-tern.mp4 --props='{"id":"scifi-01-tern"}' --concurrency=2 2>&1 | tail -3
echo RENDER_DONE
echo ALLDONE6
