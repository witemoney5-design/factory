"""Build the Lotus LoRA training set from images that passed every identity gate (T-041). Run in the studio venv.

  python prep_dataset.py out/model-sheet/manifest.json dataset/ [--labels calib/labels-v3.json] [--extra characters/lotus/reference.png ...]

--labels: a person's (or Claude's) by-eye labels; an image the gates passed but a person marked off-model is left out.

Captions: trigger word, then the tags that should stay controllable (framing, pose, view, expression, background).
Identity tags are removed so the trigger word, not the prompt, carries her face, hair, eyes, coat and lantern.
"""
import json, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "studio"))
from identity import tags  # WD14 tagger, same as the gates

TRIGGER = "lotus_fc"
IDENTITY = {"black hair", "medium hair", "short hair", "hair over one eye", "green eyes", "streaked hair", "multicolored hair", "green hair",
            "two-tone hair", "colored inner hair", "white coat", "coat", "long coat", "labcoat", "open coat", "lantern", "holding lantern",
            "high collar", "black pants", "boots", "black footwear", "sidelocks", "bangs", "hair between eyes", "1girl", "solo", "breasts",
            "large breasts", "medium breasts", "female focus"}

def caption(img):
    t = {k: v for k, v in tags(str(img)).items() if v >= 0.35 and k not in IDENTITY and not k.startswith("rating")}
    return ", ".join([TRIGGER, "1girl"] + [k for k, _ in sorted(t.items(), key=lambda x: -x[1])][:20])

if __name__ == "__main__":
    man, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    extra = sys.argv[sys.argv.index("--extra") + 1:] if "--extra" in sys.argv else []
    labels = json.loads(Path(sys.argv[sys.argv.index("--labels") + 1]).read_text())["labels"] if "--labels" in sys.argv else {}
    vetoed = {Path(k).name for k, v in labels.items() if not v["lotus"]}
    picks = []
    for s in json.loads(man.read_text())["shots"]:
        for r in s["rounds"]:  # every passing candidate, not only the best one: more variety for training
            if r["total"] > 0 and (r.get("identity") or {}).get("pass") and r["file"] not in vetoed: picks.append(man.parent / r["file"])
    picks += [Path(p) for p in extra]
    for i, p in enumerate(picks):
        dst = out / f"{i:03d}{p.suffix}"; shutil.copy(p, dst); dst.with_suffix(".txt").write_text(caption(p))
    print(f"{len(picks)} images in {out}")
