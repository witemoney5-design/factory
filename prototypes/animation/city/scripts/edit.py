"""T-064 edit: the timeline (shots, dialogue placement, SFX, beds) -> edl.json, the mixed soundtrack and the
final cut /home/user/anim/city/city-proto.mp4.

  python edit.py [--audio-only] [--no-audio]
Shot clips come from render.py (/home/user/anim/city/shots/<id>.mp4); each is trimmed to its slot.
"""
import json, subprocess, sys
from pathlib import Path

ROOT = Path("/home/user/anim/city")
HERE = Path(__file__).resolve().parent
LL = ROOT / "audio" / "lines"
def lotus(i): return str(LL / i / "narration.wav")
def other(i): return str(LL / "others" / f"{i}.wav")

# (shot id, clip id, in-point s, duration s, Lotus on screen?)
TIMELINE = [
    ("S01", "door", 0.0, 2.6, False),
    ("S02", "skyline", 0.0, 4.0, False),
    ("S03", "lotus-walk", 0.0, 3.0, True),
    ("S04", "chain", 0.0, 2.2, False),
    ("S05", "street-pov", 0.4, 2.0, False),
    ("S06", "oriel-ladder", 0.0, 5.4, False),
    ("S07", "oriel-street", 0.0, 5.1, False),
    ("S08", "gallery", 0.0, 3.0, False),
    ("S09", "painting", 0.0, 3.0, False),
    ("S10", "corner", 0.0, 1.0, False),
    ("S11", "oriel-gallery", 0.0, 3.2, False),
    ("S12", "lotus-close", 0.0, 3.8, True),
    ("S13", "lights-out", 0.3, 4.3, False),
    ("S14", "lotus-dark", 0.0, 1.6, True),
    ("S15", "black", 0.0, 2.2, False),
    ("S16", "cobbles", 0.0, 3.2, False),
    ("S17", "reveal", 0.0, 4.0, False),
]


def starts():
    t, out = 0.0, {}
    for sid, clip, i0, d, lot in TIMELINE:
        out[sid] = t; t += d
    return out, t


def edl():
    st, total = starts()
    lines = [
        {"id": "l01-hook", "wav": lotus("l01-hook"), "at": st["S01"] + 0.5},
        {"id": "l02-lamps", "wav": lotus("l02-lamps"), "at": st["S03"] + 0.3},
        {"id": "o03-ladder", "wav": other("o03-ladder"), "at": st["S06"] + 0.2},
        {"id": "l04-allnight", "wav": lotus("l04-allnight"), "at": st["S06"] + 4.1},
        {"id": "o05-onlynight", "wav": other("o05-onlynight"), "at": st["S07"] + 0.1},
        {"id": "l06-morning", "wav": lotus("l06-morning"), "at": st["S07"] + 1.75},
        {"id": "o07-thewhat", "wav": other("o07-thewhat"), "at": st["S07"] + 3.3},
        {"id": "l08-painting", "wav": lotus("l08-painting"), "at": st["S08"] + 0.2},
        {"id": "o09-bright", "wav": other("o09-bright"), "at": st["S11"] + 0.25},
        {"id": "l10-sun", "wav": lotus("l10-sun"), "at": st["S12"] + 0.35},
        {"id": "v11-buried", "wav": other("v11-buried"), "wav_low": str(LL / "others" / "v11-buried-low.wav"), "fx": "many", "at": st["S15"] + 0.3},
        {"id": "l12-warm", "wav": lotus("l12-warm"), "at": st["S16"] + 0.2, "gain": 0.85},
    ]
    sfx = [{"kind": "shimmer", "at": st["S01"] + 0.05}, {"kind": "bell", "at": st["S02"] + 0.4, "gain": 0.8}]
    sfx += [{"kind": "step", "at": st["S03"] + 0.12 + 0.48 * k, "gain": 0.5} for k in range(6)]
    from shots import LightsOut  # lamp deaths (shot time) -> sputter sounds
    sfx += [{"kind": "sputter", "at": st["S13"] - 0.3 + d, "gain": 0.6 + 0.08 * k} for k, d in enumerate(LightsOut.DEATHS)]
    sfx += [{"kind": "heartbeat", "at": st["S12"] + 3.0 + 0.95 * k, "gain": 0.7} for k in range(5)]
    sfx += [{"kind": "sting", "at": st["S15"] + 0.1}, {"kind": "heartbeat", "at": st["S16"] + 0.6, "gain": 0.5}, {"kind": "heartbeat", "at": st["S16"] + 2.2, "gain": 0.5},
            {"kind": "bell", "at": st["S17"] + 1.0, "gain": 0.35}]
    beds = [{"kind": "ambience", "from": 0.0, "to": st["S13"] + 3.8, "gain": 1.0},
            {"kind": "pad", "from": 0.0, "to": st["S12"] + 3.0, "gain": 1.0},
            {"kind": "pad", "from": st["S16"], "to": total, "gain": 0.8}]
    lot = sum(d for _, _, _, d, l in TIMELINE if l)
    return {"duration_s": round(total, 3), "shots": [dict(zip(("id", "clip", "in", "dur", "lotus"), x), start=round(st[x[0]], 3)) for x in TIMELINE],
            "lines": lines, "sfx": sfx, "beds": beds, "lotus_on_screen_s": round(lot, 2), "lotus_share": round(lot / total, 3)}


def cut(e, audio):
    parts = []
    for k, s in enumerate(e["shots"]):
        src = ROOT / "shots" / f"{s['clip']}.mp4"
        if not src.exists(): raise SystemExit(f"missing clip {src}")
        parts.append(src)
    inputs, filt = [], []
    for k, (s, src) in enumerate(zip(e["shots"], parts)):
        inputs += ["-i", str(src)]
        filt.append(f"[{k}:v]trim=start={s['in']}:duration={s['dur']},setpts=PTS-STARTPTS,fps=30[v{k}]")
    filt.append("".join(f"[v{k}]" for k in range(len(parts))) + f"concat=n={len(parts)}:v=1:a=0[v]")
    cmd = ["ffmpeg", "-y", "-loglevel", "error"] + inputs + (["-i", str(audio)] if audio else []) + ["-filter_complex", ";".join(filt), "-map", "[v]"]
    if audio: cmd += ["-map", f"{len(parts)}:a", "-c:a", "aac", "-b:a", "320k", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(ROOT / "city-proto.mp4")]
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    e = edl()
    (HERE.parent / "edl.json").write_text(json.dumps(e, indent=1))
    print("duration", e["duration_s"], "lotus", e["lotus_on_screen_s"], e["lotus_share"])
    wav = ROOT / "audio" / "mix.wav"
    if "--no-audio" not in sys.argv:
        subprocess.run([sys.executable, str(HERE / "sound.py"), str(HERE.parent / "edl.json"), str(wav)], check=True)
    if "--audio-only" not in sys.argv:
        cut(e, wav if wav.exists() else None)
        print("wrote", ROOT / "city-proto.mp4")
