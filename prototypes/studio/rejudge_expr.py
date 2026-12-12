"""Re-check expression tries that failed under the old face rule (no regeneration); adopt the first that passes now."""
import glob, json, shutil, sys
from pathlib import Path
import identity
from imgutils.metrics import ccip_difference
EXPR, POSES, CANON = Path(sys.argv[1]), Path(sys.argv[2]), identity.load_canon(sys.argv[3])
for t in sorted(EXPR.glob("*-t[0-9].png")):
    stem, k = t.name.rsplit("-t", 1)
    final = EXPR / f"{stem}.png"
    if final.exists(): continue
    body = stem.rsplit("--", 1)[0]; base = POSES / f"{body}.png"; frame = body.split("--")[-1]
    chk = identity.check(CANON, t, frame, lantern=False); vs = None
    if chk["failed"] and all(f.startswith("face:") for f in chk["failed"]) and base.exists():
        vs = round(float(ccip_difference(identity.head_crop(str(t)), identity.head_crop(str(base)))), 3)
        if vs <= 0.04: chk["pass"], chk["failed"] = True, []
    print(json.dumps({"rejudge": t.name, "pass": chk["pass"], "failed": chk["failed"], "face_vs_pose": vs}), flush=True)
    if chk["pass"]: shutil.copy(t, final)
