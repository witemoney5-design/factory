"""Render a performance track with THA3 (+ hi-res flow transfer, drawn mouth) and composite it into a
1080x1920 frame over an existing dim interior plate, with lantern-light falloff and flicker (light only).

Resumable: existing frames are skipped, and the run stops after --budget seconds so heavy.lock is
released (another agent needs it). Run it repeatedly under `flock /home/user/studio/heavy.lock`.

Usage: python render.py --track track.json --input input_dir --out frames_dir [--variant standard_float]
                        [--start 0 --end N] [--budget 1000] [--every 1]
Writes frames_dir/f_00000.jpg (1080x1920 composite), frames_dir/layer/f_00000.png (character RGBA layer,
1080x1920), frames_dir/lo/f_00000.png (512 network output),
frames_dir/times.jsonl (per-frame seconds, measured)."""
import argparse, json, resource, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from tha3_hires import Tha3Hires, load_rgba, to_rgba8, pose_vector
import track_to_pose as T
import mouth_overlay as M

W, H = 1080, 1920


PLATE = "/home/user/studio/out/story/horror-01-knocks/plates/corner-bedroom--wide.png"  # existing story plate (Animagine XL 4.0, Open RAIL++-M)
LANTERN = (733, 1705)   # lantern centre in the frame (portrait (565, 1020) through composite())
GLOW = np.array([150, 235, 170], np.float32) / 255  # her lantern's green


def flicker(t):
    """Deterministic candle-like flicker, about +-1 around 0: sum of incommensurate sines plus a fast jitter."""
    return (0.55 * np.sin(2 * np.pi * 1.3 * t) + 0.3 * np.sin(2 * np.pi * 3.7 * t + 1.1)
            + 0.15 * np.sin(2 * np.pi * 9.1 * t + 2.3) + 0.12 * np.sin(2 * np.pi * 17.3 * t + 0.4))


def room_plate(w=W, h=H):
    """Dim interior plate, cover-scaled, shallow depth-of-field blur, darkened; returns float32 0..1."""
    im = Image.open(PLATE).convert("RGB")
    s = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x0 = (im.width - w) // 2; im = im.crop((x0, 0, x0 + w, h)).filter(ImageFilter.GaussianBlur(7))
    return np.asarray(im).astype(np.float32) / 255 * 0.8


_YX = None
def lantern_falloff(w=W, h=H, sigma=620.0):
    global _YX
    if _YX is None:
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        _YX = np.exp(-((x - LANTERN[0]) ** 2 + (y - LANTERN[1]) ** 2) / (2 * sigma ** 2))[..., None]
    return _YX


def place_character(hi_rgba, prep, scale=1.3, bottom_overhang=40):
    """hi canvas (2048) holds the portrait at native res at prep['offset_hi']. Crop around it with a
    margin for head motion, scale, bottom-align (portrait cut kept below the frame edge). Returns a
    full-frame RGBA layer."""
    ox, oy = prep["offset_hi"]; pw, ph = 832, 1216
    m = 80
    box = (ox - m, max(0, oy - m), ox + pw + m, oy + ph)
    crop = Image.fromarray(hi_rgba).crop(box)
    cw, ch = round(crop.width * scale), round(crop.height * scale)
    crop = crop.resize((cw, ch), Image.LANCZOS)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer.alpha_composite(crop, ((W - cw) // 2, H - ch + bottom_overhang))
    return layer


def composite(bg, layer, t):
    """Room + lantern light on the room + character with lantern flicker as light modulation only
    (nothing moves). bg: float32 0..1 room plate."""
    fl = flicker(t)
    fo = lantern_falloff()
    room = bg * (1 + fo * (0.9 + 0.12 * fl)) + fo * GLOW * (0.22 + 0.03 * fl)   # warm-green pool around her
    c = np.asarray(layer).astype(np.float32) / 255
    a = c[..., 3:]
    # her: a little darker than the bright source art (dim room), lantern spill + flicker strongest near it
    near = fo ** 0.5
    ch = c[..., :3] * (0.86 + 0.05 * fl * near) + near * GLOW * (0.05 + 0.015 * fl)
    out = room * (1 - a) + np.clip(ch, 0, 1) * a
    return Image.fromarray(np.uint8(np.clip(out, 0, 1) * 255 + 0.5))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--track"); ap.add_argument("--input"); ap.add_argument("--out")
    ap.add_argument("--variant", default="standard_float")
    ap.add_argument("--start", type=int, default=0); ap.add_argument("--end", type=int, default=None)
    ap.add_argument("--every", type=int, default=1)
    ap.add_argument("--budget", type=float, default=1000)
    a = ap.parse_args()
    t_start = time.perf_counter()
    out = Path(a.out); (out / "lo").mkdir(parents=True, exist_ok=True); (out / "layer").mkdir(exist_ok=True)
    track = json.load(open(a.track)); poses = T.poses(track)
    inp = Path(a.input); prep = json.load(open(inp / "prep.json"))
    th = Tha3Hires(a.variant); th.set_image(load_rgba(inp / "tha_input.png"), load_rgba(inp / "tha_input_hi.png"))
    bg = room_plate()
    end = len(poses) if a.end is None else min(a.end, len(poses))
    done = 0
    with open(out / "times.jsonl", "a") as log:
        for i in range(a.start, end, a.every):
            f = out / f"f_{i:05d}.jpg"
            if f.exists(): continue
            if time.perf_counter() - t_start > a.budget:
                print("budget reached, stopping at", i, flush=True); break
            t0 = time.perf_counter()
            v, amt = T.mouth_at(track, i / track.get("fps", 30))
            ov = M.draw(v, amt)
            if ov is not None:
                ov = (ov[0], ov[1] + prep["offset_hi"][0], ov[2] + prep["offset_hi"][1])
            lo, hi = th.pose(pose_vector(poses[i]), overlay=ov)
            t1 = time.perf_counter()
            hi8 = to_rgba8(hi)
            layer = place_character(hi8, prep)
            layer.save(out / "layer" / f"f_{i:05d}.png", compress_level=1)  # character alone, for scene integration
            frame = composite(bg, layer, i / track.get("fps", 30))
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
