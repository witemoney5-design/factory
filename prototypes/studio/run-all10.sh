#!/bin/bash
# Queue 10: after queue 9. Horror rebuilt without indoor rain; LoRA training smoke test on CPU (tiny run).
cd /home/user/studio && . .venv/bin/activate
while pgrep -f run-all9.sh >/dev/null; do sleep 20; done
(cd /home/user/my-video && node scripts/lotus-build.mjs horror-01-knocks /home/user/studio/out/story/horror-01-knocks 2>&1 | grep -v "^\s*'" | tail -6 && \
 npx remotion render LotusEpisode out/lotus/horror-01-knocks.mp4 --props='{"id":"horror-01-knocks"}' --concurrency=2 2>&1 | tail -2)
echo HORROR_DONE
python /home/user/factory/prototypes/gpu/prep_dataset.py out/model-sheet/manifest.json dataset --extra characters/lotus/reference.png characters/lotus/portrait.png
python - <<'PY'
import resource, subprocess, time
t = time.time()
r = subprocess.run(["python", "/home/user/factory/prototypes/gpu/train_lora.py", "--model", "models/animagine-xl-4.0-opt.safetensors", "--data", "dataset",
                    "--out", "lora-smoke", "--steps", "4", "--res", "512", "--rank", "4", "--save-every", "4"])
print(f"LORA_SMOKE exit {r.returncode} wall {time.time() - t:.0f}s peak RSS {resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1e6:.1f} GB", flush=True)
PY
echo ALLDONE10
