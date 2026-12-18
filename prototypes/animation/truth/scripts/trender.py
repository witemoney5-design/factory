"""Render T-069 shots to silent 1080x1920 30 fps clips, in parallel over frames.

  python render.py <shot_id> [<shot_id> ...] [--workers 4] [--draft] [--stills]
Clips: /home/user/anim/truth/shots/<id>.mp4 ; stills (first/mid/last) with --stills.
Each worker builds the shot once (assets in memory) and renders the frames it is given.
"""
import argparse, json, subprocess, sys, time
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import tfx  # noqa: F401  (sets the truth runtime root first)
import cityfx as fx
import tshots as S

OUT = fx.ROOT / "shots"
_shot = None


def init(sid):
    global _shot
    import cv2; cv2.setNumThreads(1)
    _shot = S.SHOTS[sid]()


def work(i):
    return _shot.frame(i / fx.FPS)


def render(sid, workers, stills):
    t0 = time.time()
    shot = S.SHOTS[sid]
    n = int(round(shot.dur * fx.FPS))
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"{sid}.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{fx.W}x{fx.H}", "-r", str(fx.FPS),
                           "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    keep = {0, n // 2, n - 1}
    with Pool(workers, initializer=init, initargs=(sid,)) as p:
        for i, fr in enumerate(p.imap(work, range(n), chunksize=2)):
            ff.stdin.write(fr.tobytes())
            if stills and i in keep:
                Image.fromarray(fr).save(OUT / f"{sid}-f{i:04d}.jpg", quality=90)
    ff.stdin.close(); ff.wait()
    rec = {"shot": sid, "frames": n, "wall_s": round(time.time() - t0, 1), "s_per_frame": round((time.time() - t0) / n, 3), "end": time.strftime("%H:%M:%S")}
    print(json.dumps(rec), flush=True)
    with open(fx.ROOT / "logs" / "render.jsonl", "a") as f: f.write(json.dumps(rec) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("ids", nargs="+"); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--stills", action="store_true")
    a = ap.parse_args()
    for sid in a.ids: render(sid, a.workers, a.stills)
