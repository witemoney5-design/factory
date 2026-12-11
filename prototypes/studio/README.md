# studio: image generation with automatic quality control (research prototype)

The first piece of FACTORY's animation studio: it renders candidates for each shot, scores every candidate automatically, keeps the best, and regenerates when nothing clears the quality bar. Research and measurements: [docs/research/2026-12-11-image-pipeline.md](../../docs/research/2026-12-11-image-pipeline.md).

| File | What it does |
| --- | --- |
| `gen.py` | Runs a job: for each shot, N seeds per round, up to `max_rounds`; resumes by reusing candidates already on disk; writes `manifest.json` with every score and the choice |
| `qa.py` | Scores one image: anime aesthetic percentile, prompt adherence (WD14 tags), head count, hands, sharpness, identity distance to a reference (CCIP), and hard fails for missing must-have tags or a recognised existing character |
| `jobs/*.json` | Shot lists: model, defaults (quality tags, negative prompt, size, steps, CFG, candidates, rounds, pass bar) and shots (prompt, required tags, must-have tags, expected heads, optional reference) |
| `requirements.txt` | Exact versions used |

Run (CPU works; a CUDA GPU is about 40× faster, assumption):

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install --index-url https://download.pytorch.org/whl/cpu torch && pip install -r requirements.txt
curl -L -o models/animagine-xl-4.0-opt.safetensors https://huggingface.co/cagliostrolab/animagine-xl-4.0/resolve/main/animagine-xl-4.0-opt.safetensors
python gen.py jobs/narrator-concepts.json out/narrator
```

Prompts must stay under 77 CLIP tokens or the end (quality tags) is cut off; quality tags go first. Model weights and outputs are not stored in Git. Model: Animagine XL 4.0 Opt, CreativeML Open RAIL++-M (commercial use allowed under its use restrictions). QA models: dghs-imgutils (MIT), CCIP weights (OpenRAIL).
