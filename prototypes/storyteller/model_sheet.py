"""T-041: Lotus model sheet. Writes an image job (gen.py) of varied views, framings and backgrounds, every
render checked by the canon identity gates. Passing images become the LoRA training set; all candidates,
labelled by eye before reading the gate results, are a fresh held-out test of the gates."""
import json, sys
from pathlib import Path
from compile import lotus_prompt, CANON, HERE

# (id, frame, gesture or None, view tags, background, expression)
SHEET = [
    ("front-full", "full", "hold", "looking at viewer", "white background", "calm"),
    ("front-full-grey", "full", "hold", "looking at viewer", "grey background", "calm"),
    ("side-left-full", "full", "hold", "from side", "white background", "calm"),
    ("three-quarter-full", "full", "walk", "looking at viewer", "white background", "calm"),
    ("raise-cowboy", "cowboy", "raise", "looking at viewer", "white background", "curious"),
    ("raise-cowboy-dark", "cowboy", "raise", "looking at viewer", "dark background", "knowing"),
    ("offer-cowboy", "cowboy", "offer", "looking at viewer", "white background", "calm"),
    ("listen-cowboy", "cowboy", "listen", "looking to the side", "grey background", "curious"),
    ("portrait-front", "upper", None, "looking at viewer", "white background", "calm"),
    ("portrait-side", "upper", None, "looking to the side", "white background", "calm"),
    ("portrait-from-above", "upper", None, "from above, looking up", "white background", "curious"),
    ("portrait-from-below", "upper", None, "from below, looking down", "grey background", "knowing"),
    ("portrait-smile", "upper", None, "looking at viewer", "simple background", "amused"),
    ("face-closeup", "face", None, "looking at viewer", "white background", "calm"),
    ("face-closeup-sad", "face", None, "looking down", "grey background", "sad"),
    ("kneel-full", "full", "kneel", "looking at viewer", "white background", "calm"),
]

def job():
    shots = []
    for sid, fr, gesture, view, bg, expr in SHEET:
        p, lantern = lotus_prompt("calm", gesture or "hold", fr, "#7dffa8")
        p = p.replace("white background", f"{bg}, {view}", 1).replace(CANON["expressions"]["calm"], CANON["expressions"][expr], 1)
        neg = ("head out of frame, " if fr in ("upper", "cowboy") else "") + CANON["prompt"]["negative"] + ", worst quality, low quality, bad anatomy"
        shots.append({"id": f"sheet--{sid}", "prompt": p, "negative": neg, "ip_reference": "characters/lotus/reference-white.png", "ip_scale": 0.6,
                      "reference": "characters/lotus/reference.png", "heads": 1, "pass": 0.7, "require": ["1girl", "black hair", "green eyes"],
                      "must": ["1girl"], "identity": {"frame": fr, "lantern": lantern},
                      "width": 1024 if fr == "face" else 832, "height": 1024 if fr == "face" else 1216})
    return {"model": {"file": "models/animagine-xl-4.0-opt.safetensors", "config": "cagliostrolab/animagine-xl-4.0", "name": "Animagine XL 4.0 Opt", "license": "CreativeML Open RAIL++-M"},
            "canon": str((HERE / "canon/lotus.json").resolve()),
            "defaults": {"quality": "masterpiece, high score, absurdres", "negative": CANON["prompt"]["negative"], "width": 832, "height": 1216,
                         "steps": 26, "cfg": 5, "candidates": 1, "max_rounds": 3, "pass": 0.7}, "shots": shots}

if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else HERE / "build/model-sheet/job-model-sheet.json")
    out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(job(), indent=1)); print(out)
