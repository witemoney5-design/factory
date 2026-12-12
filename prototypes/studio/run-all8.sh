#!/bin/bash
# Queue 8: continues queue 7 after its first pose pass; poses get up to 5 rounds (earlier candidates are reused).
cd /home/user/studio && . .venv/bin/activate
SB=/home/user/factory/prototypes/storyteller
C=$SB/canon/lotus.json
EPS="scifi-01-tern horror-01-knocks comedy-01-ghost-cafe"
while pgrep -f "gen.py out/story/lib/job-poses.json" >/dev/null; do sleep 15; done
python gen.py out/story/lib/job-poses.json out/story/lib/poses
echo POSES_DONE
python - <<'PY'
import json, subprocess, os
m = {s["id"]: s for s in json.load(open("out/story/lib/poses/manifest.json"))["shots"]}
for body, ex in json.load(open("out/story/lib/job-expressions.json")).items():
    todo = [e for e in ex if not os.path.exists(f"out/story/lib/expr/{body}--{e}.png")]
    if todo and body in m and not m[body]["best"].get("rejected"):
        subprocess.run(["python", "expressions.py", f"out/story/lib/poses/{body}.png", "out/story/lib/expr", "/home/user/factory/prototypes/storyteller/canon/lotus.json", ",".join(todo), body.split("--")[-1]])
    elif todo: print(f"skip expressions for {body}: pose rejected", flush=True)
PY
echo EXPR_DONE
# 2. plates per episode (sci-fi plates already exist)
for e in horror-01-knocks comedy-01-ghost-cafe; do python gen.py $SB/build/$e/job-plates.json out/story/$e/plates; done
echo PLATES_DONE
# 3. assemble asset folders, build with the locked voice, render
mkdir -p out/story/scifi-01-tern && ln -sfn /home/user/studio/out/story/scifi/plates out/story/scifi-01-tern/plates
for e in $EPS; do
  ln -sfn /home/user/studio/out/story/lib/poses out/story/$e/poses; ln -sfn /home/user/studio/out/story/lib/expr out/story/$e/expr
  (cd /home/user/my-video && node scripts/lotus-build.mjs $e /home/user/studio/out/story/$e 2>&1 | grep -v "^\s*'" | tail -12 && \
   npx remotion render LotusEpisode out/lotus/$e.mp4 --props="{\"id\":\"$e\"}" --concurrency=2 2>&1 | tail -2)
done
echo RENDERS_DONE
# 4. model sheet (LoRA training set + fresh held-out test of the gates)
python $SB/model_sheet.py out/model-sheet/job.json && python gen.py out/model-sheet/job.json out/model-sheet
echo ALLDONE8
