"""T-069 cut: timeline -> EDL, sound, concat of the rendered shots, burned-in text pass, mux.

    python edit.py [--audio-only] [--no-audio] [--name 1914-christmas-truce-v2]

Text burned in (Inter, SIL OFL 1.1):
- word-timed captions of the narration (exact script v2 text, timed from whisper word times per chunk);
- "AI recreation" label on every generated shot (all but the archival photograph and the end card);
- "Bruce Bairnsfather, Bullets & Billets (1916)" during each quote;
- "Bruce Bairnsfather, St. Yvon, Christmas Day 1914 (archival)" under the archival photograph;
- end card "Sources in description."
Writes /home/user/anim/truth/<name>.premaster.mp4 (default name 1914-christmas-truce; then run pipelines.render.master).
Only the shot clips in /home/user/anim/truth/shots/ are read: re-render a changed shot with trender.py first.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = Path("/home/user/anim/truth")
PLAN = json.loads((HERE.parent / "narration-plan.json").read_text())
LINES = ROOT / "audio" / "lines"
W, H, FPS = 1080, 1920, 30
LEAD = 0.4
FONT_B = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
FONT_I = "/usr/share/fonts/opentype/inter/Inter-MediumItalic.otf"
FONT_M = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"
SOURCE_LINE = "Bruce Bairnsfather, Bullets & Billets (1916)"
ARCHIVAL_CAPTION = "Bruce Bairnsfather, St. Yvon, Christmas Day 1914 (archival)"

# (id, clip, duration_s, recreation, lotus_on_screen)
TIMELINE = [
    ("S01", "parapet-tight", 2.7, True, False),
    ("S02", "candle", 2.4, True, False),
    ("S03", "lotus-trench", 4.0, True, True),
    ("S04", "parapet-wide", 4.1, True, False),
    ("S05", "climb", 4.1, True, False),
    ("S06", "meet", 3.3, True, False),
    ("S07", "group", 3.0, True, False),
    ("S08", "archival", 3.4, False, False),
    ("S08b", "hands", 3.8, True, False),
    ("S09", "ball", 3.5, True, False),
    ("S10", "meet-wide", 4.4, True, False),
    ("S11", "front", 5.3, True, False),
    ("S12", "dawn", 5.3, True, False),
    ("S13", "lotus-dawn", 5.7, True, True),
    ("S14", "endcard", 2.5, False, False),
]


def starts():
    t, st = 0.0, {}
    for sid, clip, d, *_ in TIMELINE:
        st[sid] = t; t += d
    return st, t


def narration():
    """Chunk placement (measured durations from the af_heart takes) and caption words with times."""
    t, out = LEAD, []
    for i, c in enumerate(PLAN["chunks"]):
        tr = json.loads((LINES / f"n{i + 1:02d}.track.json").read_text())
        out.append({"id": f"n{i + 1:02d}", "wav": str(LINES / f"n{i + 1:02d}.wav"), "at": round(t, 3), "dur": tr["duration_s"],
                    "text": c["text"], "beat": c["beat"], "words": tr["words"]})
        t += tr["duration_s"] + c["pause_after_s"]
    return out


def caption_words(ch):
    """Exact script words of a chunk with times. Whisper's words give the times; when its tokenisation differs
    from the script (e.g. "no-man's-land" vs "No Man's Land"), the script words are spread over the spoken span
    in proportion to their length."""
    words = ch["text"].split()
    ww = [w for w in ch["words"] if w.get("t1", 0) > w.get("t0", 0) or "t0" in w]
    t0 = ch["at"] + (ww[0]["t0"] if ww else 0.12); t1 = ch["at"] + (ww[-1]["t1"] if ww else ch["dur"] - 0.25)
    if len(ww) == len(words):
        return [(w, ch["at"] + x["t0"], ch["at"] + x["t1"]) for w, x in zip(words, ww)]
    L = np.cumsum([0] + [len(w) + 1 for w in words]); L = L / L[-1]
    return [(w, t0 + (t1 - t0) * L[k], t0 + (t1 - t0) * L[k + 1]) for k, w in enumerate(words)]


def caption_groups(chunks):
    groups = []
    for ch in chunks:
        cw = caption_words(ch); cur = []
        for k, (w, a, b) in enumerate(cw):
            cur.append((w, a, b))
            if len(cur) >= 4 or re.search(r"[.,:;!?\"]$", w) or k == len(cw) - 1:
                groups.append(cur); cur = []
    # each group shows from its first word until the next group starts (max 0.6 s after its last word)
    out = []
    for g, nxt in zip(groups, groups[1:] + [None]):
        end = min(g[-1][2] + 0.6, nxt[0][1]) if nxt else g[-1][2] + 0.6
        out.append({"t0": g[0][1], "t1": end, "words": g})
    return out


def edl():
    st, total = starts()
    ch = narration()
    quotes = [{"t0": c["at"], "t1": c["at"] + c["dur"]} for c in ch if c["text"].startswith('"')]
    sfx = [{"kind": "squelch", "at": st["S05"] + 0.4 + 0.75 * k, "gain": 0.5 + 0.1 * (k % 2)} for k in range(5)]
    sfx += [{"kind": "squelch", "at": st["S06"] + 0.3 + 0.8 * k, "gain": 0.35} for k in range(3)]
    sfx += [{"kind": "squelch", "at": st["S03"] + 2.6, "gain": 0.25}]
    sfx += [{"kind": "gun", "at": st["S11"] + x, "gain": g} for x, g in ((0.2, 0.6), (1.5, 0.45), (2.6, 0.7), (3.9, 0.5), (4.6, 0.35))]
    S = lambda k: st[k]  # noqa: E731
    e = {"duration_s": round(total, 3), "fps": FPS, "shots": [{"id": s, "clip": c, "at": round(st[s], 3), "dur": d, "recreation": r, "lotus": l}
                                                        for s, c, d, r, l in TIMELINE],
         "narration": ch, "quotes": quotes, "captions": caption_groups(ch), "sfx": sfx,
         "wind_gain": [(0, 0.5), (S("S11"), 0.6), (S("S11") + 1, 1.0), (S("S13"), 0.8), (total, 0.4)],
         "carol_gain": [(0, 0.9), (S("S05"), 0.9), (S("S06"), 0.55), (S("S09"), 0.4), (S("S11"), 0.0), (S("S12") + 0.5, 0.0),
                        (S("S13"), 0.45), (total, 0.3)]}
    lotus = sum(d for s, c, d, r, l in TIMELINE if l)
    e["lotus_share"] = round(lotus / total, 3)
    return e


def fonts():
    return {k: ImageFont.truetype(p, s) for k, (p, s) in
            {"cap": (FONT_B, 60), "src": (FONT_I, 36), "lab": (FONT_M, 30), "arch": (FONT_I, 34), "end": (FONT_B, 64), "end2": (FONT_M, 34)}.items()}


def centered(d, y, text, font, fill, stroke=4, sfill=(0, 0, 0)):
    w = d.textlength(text, font=font)
    d.text(((W - w) / 2, y), text, font=font, fill=fill, stroke_width=stroke, stroke_fill=sfill)


def draw_caption(d, F, g, t):
    words = g["words"]; font = F["cap"]
    widths = [d.textlength(w + " ", font=font) for w, *_ in words]
    lines, cur, cw = [], [], 0
    for (w, a, b), wd in zip(words, widths):
        if cur and cw + wd > W - 160: lines.append(cur); cur, cw = [], 0
        cur.append((w, a, b, wd)); cw += wd
    lines.append(cur)
    y = 1330
    for ln in lines:
        x = (W - sum(x[3] for x in ln)) / 2
        for w, a, b, wd in ln:
            on = a <= t
            col = (255, 236, 190) if (a <= t < b + 0.05) else ((255, 255, 255) if on else (205, 205, 205))
            d.text((x, y), w, font=font, fill=col, stroke_width=5, stroke_fill=(0, 0, 0))
            x += wd
        y += 76


def overlay(img, t, E, F):
    d = ImageDraw.Draw(img)
    shot = [s for s in E["shots"] if s["at"] <= t < s["at"] + s["dur"]]
    shot = shot[0] if shot else E["shots"][-1]
    if shot["recreation"]:
        txt = "AI recreation"; f = F["lab"]; w = d.textlength(txt, font=f)
        d.rounded_rectangle((44, 150, 44 + w + 36, 150 + 50), radius=12, fill=(0, 0, 0, 150))
        d.text((62, 157), txt, font=f, fill=(235, 235, 235))
    if shot["clip"] == "archival":
        centered(d, 1196, ARCHIVAL_CAPTION, F["arch"], (225, 215, 195), stroke=3)
    if shot["clip"] == "endcard":
        u = min(1.0, (t - shot["at"]) / 0.5)
        c = tuple(int(v * u) for v in (240, 235, 225))
        centered(d, 860, "Sources in description.", F["end"], c, stroke=0)
        return img
    for q in E["quotes"]:
        if q["t0"] - 0.1 <= t <= q["t1"] + 0.3:
            centered(d, 1250, SOURCE_LINE, F["src"], (255, 230, 170), stroke=3)
    for g in E["captions"]:
        if g["t0"] <= t < g["t1"]:
            draw_caption(d, F, g, t)
    return img


def main():
    E = edl()
    (HERE.parent / "edl.json").write_text(json.dumps(E, indent=1, ensure_ascii=False))
    print("duration", E["duration_s"], "lotus share", E["lotus_share"])
    audio = ROOT / "audio" / "mix.wav"
    if "--no-audio" not in sys.argv:
        subprocess.run([sys.executable, str(HERE / "sound.py"), str(HERE.parent / "edl.json"), str(audio)], check=True)
    if "--audio-only" in sys.argv: return
    # 1. concat shots (trimmed to the timeline) to raw frames, 2. text pass, 3. encode + mux
    inputs, filt = [], []
    for k, s in enumerate(E["shots"]):
        inputs += ["-i", str(ROOT / "shots" / f"{s['clip']}.mp4")]
        filt.append(f"[{k}:v]trim=0:{s['dur']},setpts=PTS-STARTPTS,fps={FPS},format=rgb24[v{k}]")
    filt.append("".join(f"[v{k}]" for k in range(len(E["shots"]))) + f"concat=n={len(E['shots'])}:v=1:a=0[v]")
    dec = subprocess.Popen(["ffmpeg", "-loglevel", "error"] + inputs + ["-filter_complex", ";".join(filt), "-map", "[v]",
                                                                         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    name = sys.argv[sys.argv.index("--name") + 1] if "--name" in sys.argv else "1914-christmas-truce"
    out = ROOT / f"{name}.premaster.mp4"
    enc_cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if "--no-audio" not in sys.argv:
        enc_cmd += ["-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "320k", "-shortest"]
    enc_cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]
    enc = subprocess.Popen(enc_cmd, stdin=subprocess.PIPE)
    F = fonts(); n = 0; fb = W * H * 3
    while True:
        buf = dec.stdout.read(fb)
        if len(buf) < fb: break
        img = Image.frombytes("RGB", (W, H), buf).convert("RGBA")
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        overlay(layer, n / FPS, E, F)
        enc.stdin.write(Image.alpha_composite(img, layer).convert("RGB").tobytes()); n += 1
    enc.stdin.close(); enc.wait(); dec.wait()
    print("wrote", out, n, "frames")


if __name__ == "__main__":
    main()
