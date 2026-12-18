"""Identity checks on rendered frames with the studio's strict gates (/home/user/studio/identity.py).

For each sampled frame: the full 'upper' framing check (CCIP head distance vs portrait.png, iris_green,
hair_over_eye tag, colours...) plus an eye count: anime eye detections in the head crop. Lotus shows one
eye; 2 detections means the hidden eye has appeared (or a false detection: look at the frame).

Usage: python identity_eval.py frames_dir out.json [frame indices...]  (default: every 15th frame)"""
import json, sys
from pathlib import Path
sys.path.insert(0, "/home/user/studio")
import identity as I
from imgutils.detect import detect_eyes

CANON = "/home/user/factory/prototypes/storyteller/canon/lotus.json"
frames, out = Path(sys.argv[1]), Path(sys.argv[2])
files = sorted(frames.glob("f_*.jpg"))
if len(sys.argv) > 3:
    want = {int(x) for x in sys.argv[3:]}
    files = [f for f in files if int(f.stem[2:]) in want]
else:
    files = files[::15]
canon = I.load_canon(CANON)
rows = []
for f in [Path("/home/user/studio/characters/lotus/portrait.png")] + files:
    r = I.check(canon, str(f), "upper", True)
    hc = I.head_crop(str(f))
    eyes = [] if hc is None else [round(float(s), 2) for _, _, s in detect_eyes(hc.resize((512, round(512 * hc.height / hc.width))))]
    row = {"frame": f.name, "pass": r["pass"], "failed": r["failed"], "overall_ccip": r["overall_ccip"],
           "head_ccip": r["gates"].get("face", {}).get("distance"), "iris_green": r["gates"].get("iris_colour", {}).get("iris_green"),
           "eye_detections": eyes, "eyes_over_0.35": sum(1 for s in eyes if s >= 0.35)}
    rows.append(row); print(json.dumps(row), flush=True)
hd = [r["head_ccip"] for r in rows[1:] if r["head_ccip"] is not None]
ig = [r["iris_green"] for r in rows[1:] if r["iris_green"] is not None]
summary = {"n": len(rows) - 1, "pass": sum(r["pass"] for r in rows[1:]),
           "head_ccip_min": min(hd) if hd else None, "head_ccip_median": sorted(hd)[len(hd) // 2] if hd else None, "head_ccip_max": max(hd) if hd else None,
           "head_ccip_limit_upper": 0.045, "iris_green_min": min(ig) if ig else None, "iris_green_limit": 0.2,
           "frames_with_2plus_eyes": [r["frame"] for r in rows[1:] if r["eyes_over_0.35"] >= 2],
           "portrait_self": rows[0]}
out.write_text(json.dumps({"summary": summary, "rows": rows}, indent=1)); print(json.dumps(summary, indent=1))
