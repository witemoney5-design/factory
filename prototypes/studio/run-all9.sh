#!/bin/bash
# Queue 9: expression fixes, substitute chest-up expressions, builds with the locked voice, renders, model sheet.
cd /home/user/studio && . .venv/bin/activate
SB=/home/user/factory/prototypes/storyteller
C=$SB/canon/lotus.json
EPS="scifi-01-tern horror-01-knocks comedy-01-ghost-cafe"
python rejudge_expr.py out/story/lib/expr out/story/lib/poses $C
python - <<'PY'
import json, subprocess, os
m = {s["id"]: s for s in json.load(open("out/story/lib/poses/manifest.json"))["shots"]}
for body, ex in json.load(open("out/story/lib/job-expressions.json")).items():
    fr = body.split("--")[-1]
    if body in m and m[body]["best"].get("rejected") and fr in ("upper", "face"):
        subs = [k for k, v in m.items() if k.endswith("--" + fr) and not v["best"].get("rejected")]
        if not subs: continue
        sub = subs[0]; todo = [e for e in ex if not os.path.exists(f"out/story/lib/expr/{sub}--{e}.png")]
        print(f"substitute {sub} for {body}: {todo}", flush=True)
        if todo: subprocess.run(["python", "expressions.py", f"out/story/lib/poses/{sub}.png", "out/story/lib/expr", "/home/user/factory/prototypes/storyteller/canon/lotus.json", ",".join(todo), fr])
PY
echo FIX_DONE
mkdir -p out/story/scifi-01-tern && ln -sfn /home/user/studio/out/story/scifi/plates out/story/scifi-01-tern/plates
for e in $EPS; do
  ln -sfn /home/user/studio/out/story/lib/poses out/story/$e/poses; ln -sfn /home/user/studio/out/story/lib/expr out/story/$e/expr
  (cd /home/user/my-video && node scripts/lotus-build.mjs $e /home/user/studio/out/story/$e 2>&1 | grep -v "^\s*'" | tail -12 && \
   npx remotion render LotusEpisode out/lotus/$e.mp4 --props="{\"id\":\"$e\"}" --concurrency=2 2>&1 | tail -2)
done
echo RENDERS_DONE
python $SB/model_sheet.py out/model-sheet/job.json && python gen.py out/model-sheet/job.json out/model-sheet
echo ALLDONE9
