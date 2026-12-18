"""Render a performance track with THA3 (+ hi-res flow transfer) and composite into a 1080x1920 frame.

Resumable: existing frames are skipped, and the run stops after --budget seconds so heavy.lock is
released (another agent needs it). Run it repeatedly under `flock /home/user/studio/heavy.lock`.

Usage: python render.py --track track.json --input input_dir --out frames_dir [--variant standard_float]
                        [--start 0 --end N] [--budget 1000] [--every 1]
Writes frames_dir/f_00000.jpg (1080x1920 composite), frames_dir/lo/f_00000.png (512 network output),
frames_dir/times.jsonl (per-frame seconds, measured)."""
import argparse, json, resource, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from tha3_hires import Tha3Hires, load_rgba, to_rgba8, pose_vector
import track_to_pose as T

W, H = 1080, 1920


def dark_room(w=W, h=H):
    """Static placeholder: dim room, wall/floor split, vignette. Scene integration is the rig agent's job."""
    y = np.linspace(0, 1, h)[:, None]; x = np.linspace(-1, 1, w)[None, :]
    wall = np.array([24, 26, 34], np.float32); floor = np.array([16, 15, 18], np.float32)
    t = np.clip((y - 0.72) / 0.02, 0, 1)[..., None]
    img = wall * (1 - t) + floor * t
    glow = np.exp(-((x * 0.9) ** 2 + ((y - 0.45) * 1.6) ** 2) * 2.2)[..., None]  # soft light behind her
    img = img + glow * np.array([10, 16, 13], np.float32)
    vig = (1 - 0.55 * np.clip(x ** 2 + (y - 0.5) ** 2 * 1.4, 0, 1))[..., None]
    return Image.fromarray(np.uint8(np.clip(img * vig, 0, 255)))


def composite(bg, hi_rgba, prep, scale=1.3, bottom_overhang=40):
    """hi canvas (2048) holds the portrait at native res at prep['offset_hi']. Crop around it with a
    margin for head motion, scale, and bottom-align (portrait cut kept below the frame edge)."""
    ox, oy = prep["offset_hi"]; pw, ph = 832, 1216
    m = 80
    box = (ox - m, max(0, oy - m), ox + pw + m, oy + ph)
    crop = Image.fromarray(hi_rgba).crop(box)
    cw, ch = round(crop.width * scale), round(crop.height * scale)
    crop = crop.resize((cw, ch), Image.LANCZOS)
    frame = bg.copy().convert("RGBA")
    frame.alpha_composite(crop, ((W - cw) // 2, H - ch + bottom_overhang))
    return frame.convert("RGB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--track"); ap.add_argument("--input"); ap.add_argument("--out")
    ap.add_argument("--variant", default="standard_float")
    ap.add_argument("--start", type=int, default=0); ap.add_argument("--end", type=int, default=None)
    ap.add_argument("--every", type=int, default=1)
    ap.add_argument("--budget", type=float, default=1000)
    a = ap.parse_args()
    t_start = time.perf_counter()
    out = Path(a.out); (out / "lo").mkdir(parents=True, exist_ok=True)
    track = json.load(open(a.track)); poses = T.poses(track)
    inp = Path(a.input); prep = json.load(open(inp / "prep.json"))
    th = Tha3Hires(a.variant); th.set_image(load_rgba(inp / "tha_input.png"), load_rgba(inp / "tha_input_hi.png"))
    bg = dark_room()
    end = len(poses) if a.end is None else min(a.end, len(poses))
    done = 0
    with open(out / "times.jsonl", "a") as log:
        for i in range(a.start, end, a.every):
            f = out / f"f_{i:05d}.jpg"
            if f.exists(): continue
            if time.perf_counter() - t_start > a.budget:
                print("budget reached, stopping at", i, flush=True); break
            t0 = time.perf_counter()
            lo, hi = th.pose(pose_vector(poses[i]))
            t1 = time.perf_counter()
            hi8 = to_rgba8(hi)
            frame = composite(bg, hi8, prep)
            t2 = time.perf_counter()
            frame.save(f, quality=93)
            Image.fromarray(to_rgba8(lo)).save(out / "lo" / f"f_{i:05d}.png")
            log.write(json.dumps({"i": i, "net_plus_hires_s": round(t1 - t0, 3), "composite_s": round(t2 - t1, 3),
                                  "total_s": round(time.perf_counter() - t0, 3),
                                  "rss_peak_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)}) + "\n")
            log.flush(); done += 1
    print(json.dumps({"rendered": done, "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)}))


if __name__ == "__main__":
    main()
