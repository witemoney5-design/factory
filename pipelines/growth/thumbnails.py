"""Thumbnails from the rendered video (stdlib + ffmpeg; no image libraries).

1. Candidate frames: one low-resolution decode pass (4 frames per second, grey, 180 px wide). Candidates sit mid-shot
   (from the render timeline when there is one), and are rejected when dark or mid-transition; the rest are ranked by
   sharpness (variance of the Laplacian), character presence (timeline / spec hint; never guessed) and exposure.
2. Layout: a large, short text in Inter Black inside a platform safe zone, over a soft dark scrim:
   cover 1080x1920 for YouTube Shorts and TikTok, 1280x720 for YouTube long-form.
3. Readability at mobile size: the finished image is scaled to 160 px wide and checked for text-to-surround contrast,
   text height and background busyness (edge density) behind the text.

Safe zones and thresholds are Assumptions (design judgments): neither platform's documentation read for T-054 gives
pixel safe zones for covers.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from pipelines.growth import media

# Fonts: only fonts whose licence file is present on this machine and says OFL. Inter is one of the brand fonts
# (RESEARCH.md lists the brand fonts' licences as unverified, T-002); this copy comes from the Debian package
# fonts-inter, whose copyright file records SIL OFL 1.1.
FONTS = [
    ("/usr/share/fonts/opentype/inter/Inter-Black.otf", "/usr/share/doc/fonts-inter/copyright", "Inter Black"),
    ("/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf", "/usr/share/doc/fonts-inter/copyright", "Inter ExtraBold"),
    ("/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf", "/usr/share/doc/fonts-liberation2/copyright", "Liberation Sans Bold"),
]

LAYOUTS = {
    # Assumption: keep text clear of the top status/search bar (250 px), the bottom caption/username/sound area
    # (540 px) and the right action-button rail (150 px) that YouTube Shorts and TikTok draw over a vertical video.
    "cover": {"size": (1080, 1920), "safe": (90, 250, 930, 1380), "bands": [(300, 760), (880, 1340)], "align": "center",
              "max_font": 190, "min_font": 96},
    # Assumption: the duration badge covers the bottom-right corner of a long-form thumbnail.
    "long": {"size": (1280, 720), "safe": (60, 50, 1220, 610), "bands": [(110, 610)], "align": "left", "text_w": 720,
             "max_font": 150, "min_font": 72},
}
CHECK = {"min_contrast": 4.5, "min_text_px": 8, "max_edge_fraction": 0.20, "mobile_width": 160}  # Assumptions (WCAG AA ratio)
DARK_MEAN = 45          # Assumption: mean grey below this reads as a dark frame
TRANSITION_MAD = 18.0   # Assumption: mean absolute difference over 0.5 s above this = cut, fade or fast motion
SAMPLE_FPS = 4


def font() -> dict:
    for path, lic, name in FONTS:
        try:
            if Path(path).exists() and "OFL" in Path(lic).read_text(errors="replace"):
                return {"file": path, "name": name, "licence": "SIL OFL 1.1", "licence_record": lic}
        except OSError:
            continue
    raise RuntimeError("no licence-recorded OFL font available for thumbnails")


# ---------------------------------------------------------------- candidate frames
def sample_frames(video, duration: float, width: int = 180) -> tuple[list[bytes], int, int]:
    p = media.run([media.FFMPEG, "-v", "error", "-i", str(video), "-vf", f"fps={SAMPLE_FPS},scale={width}:-2:flags=area,format=gray",
                   "-f", "rawvideo", "-"], timeout=600)
    data = p.stdout
    probe = media.run([media.FFMPEG, "-v", "error", "-i", str(video), "-frames:v", "1", "-vf", f"scale={width}:-2,format=gray",
                       "-f", "rawvideo", "-"], timeout=60).stdout
    h = len(probe) // width
    n = len(data) // (width * h)
    return [data[i * width * h:(i + 1) * width * h] for i in range(n)], width, h


def _plate(timeline: dict, shot: dict) -> str | None:
    """Absolute path of the shot's background plate (render.json paths are relative to the Remotion public/ dir)."""
    if not shot.get("plate") or not timeline.get("_path"):
        return None
    p = Path(timeline["_path"]).parents[2] / shot["plate"]
    return str(p) if p.exists() else None


def subject_top(video, t: float, plate: str, H: int) -> int | None:
    """Top of the character in output pixels, measured as where the frame departs from its own background plate
    (rows whose mean |frame - plate| rises well above the frame's median row difference). None when unclear."""
    try:
        f, w, h = media.gray_frame(video, t, 90)
        pr = media.run([media.FFMPEG, "-v", "error", "-i", plate, "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,"
                        f"crop={w}:{h},format=gray", "-f", "rawvideo", "-"], timeout=60).stdout
    except (RuntimeError, OSError):
        return None
    rows = [sum(abs(f[y * w + x] - pr[y * w + x]) for x in range(w)) / w for y in range(h)]
    sm = [sum(rows[max(0, y - 3):y + 4]) / len(rows[max(0, y - 3):y + 4]) for y in range(h)]
    med, top = media.median(sm), max(sm)
    if top - med < 12:      # Assumption: below this the character does not stand out from the plate
        return None
    thr = med + 0.5 * (top - med)
    y0 = next(y for y, v in enumerate(sm) if v >= thr)
    return int(y0 / h * H)


def candidate_times(duration: float, timeline: dict | None, n_uniform: int = 14) -> list[dict]:
    """Mid-shot times (and pauses between burned-in captions) from the render timeline, else a uniform spread."""
    out = []
    end = duration - 0.8
    caps = []
    if timeline and timeline.get("shots"):
        if (timeline.get("outro") or {}).get("at"):
            end = min(end, float(timeline["outro"]["at"]) - 0.3)
        caps = sorted((float(c.get("start", 0)), float(c.get("end", 0))) for c in timeline.get("captions") or [])
        gaps = [(a[1], b[0]) for a, b in zip(caps, caps[1:]) if b[0] - a[1] >= 0.25]
        for s in timeline["shots"]:
            a, b = float(s.get("start", 0)), float(s.get("end", 0))
            if b - a < 1.0:
                continue
            ts = [a + (b - a) * f for f in ((0.5,) if b - a < 3 else (0.35, 0.65))]
            for g0, g1 in gaps:   # the part of a caption pause that lies inside this shot, away from the cuts
                lo, hi = max(g0 + 0.12, a + 0.25), min(g1 - 0.12, b - 0.25)
                if hi >= lo:
                    ts.append((lo + hi) / 2)
            for t in ts:
                if 0.5 <= t <= end:
                    out.append({"t": round(t, 2), "character": None if s.get("lotus") is None else s.get("lotus") != "absent",
                                "shot": f"{s.get('act')}:{s.get('beat')}", "plate": _plate(timeline, s)})
    if not out:
        for i in range(n_uniform):
            t = duration * (0.08 + 0.82 * i / max(1, n_uniform - 1))
            if 0.5 <= t <= end:
                out.append({"t": round(t, 2), "character": None, "shot": None})
    for c in out:   # a burned-in caption mid-sentence makes a poor cover (None = no caption data)
        c["caption"] = any(a - 0.1 <= c["t"] <= b + 0.1 for a, b in caps) if caps else None
    return out


def rank_candidates(video, duration: float, timeline: dict | None, *, character_always: bool = False,
                    exclude: list[float] | None = None) -> list[dict]:
    frames, w, h = sample_frames(video, duration)
    cands = candidate_times(duration, timeline)
    exclude = exclude or []
    for c in cands:
        i = min(len(frames) - 1, int(round(c["t"] * SAMPLE_FPS)))
        f = frames[i]
        c["mean"] = round(media.mean(f), 1)
        c["sharpness"] = round(media.laplacian_var(f, w, h), 1)
        a, b = frames[max(0, i - 1)], frames[min(len(frames) - 1, i + 1)]
        c["motion"] = round(max(media.mean_abs_diff(a, f), media.mean_abs_diff(f, b)), 1)
        if character_always and c["character"] is None:
            c["character"] = True
        reasons = []
        if c["mean"] < DARK_MEAN:
            reasons.append("dark")
        if c["motion"] > TRANSITION_MAD:
            reasons.append("mid-transition or fast motion")
        if c.get("caption"):
            reasons.append("caption on screen")
        if any(abs(c["t"] - e) < 0.6 for e in exclude):
            reasons.append("used before")
        c["rejected"] = reasons
    top = max([c["sharpness"] for c in cands] or [1]) or 1
    for c in cands:
        expo = 1.0 if 70 <= c["mean"] <= 175 else 0.5
        c["score"] = round(0.6 * c["sharpness"] / top + 0.3 * (1 if c["character"] else 0) + 0.1 * expo, 4)
    return sorted(cands, key=lambda c: (bool(c["rejected"]), -c["score"]))


# ---------------------------------------------------------------- text layout
def _textfile(tmp: Path, s: str, k: str) -> Path:
    p = tmp / f"t-{k}.txt"
    p.write_text(s)
    return p


def _drawtext(fnt: dict, textfile: Path, size: int, x, y, *, color="white", border=True) -> str:
    bw = max(2, round(size * 0.055)) if border else 0
    esc = lambda p: str(p).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")  # noqa: E731
    s = f"drawtext=fontfile='{esc(fnt['file'])}':textfile='{esc(textfile)}':fontsize={size}:fontcolor={color}:x={x}:y={y}"
    if bw:
        s += f":borderw={bw}:bordercolor=black@0.92:shadowx={max(2, size // 30)}:shadowy={max(2, size // 30)}:shadowcolor=black@0.55"
    return s


def measure(fnt: dict, text: str, tmp: Path, size: int = 200) -> int:
    """Rendered ink width of `text` at `size` px (measured from pixels, so kerning and glyph shapes count)."""
    tf = _textfile(tmp, text, "m")
    W, H = size * (len(text) + 2), size * 2
    raw = media.run([media.FFMPEG, "-v", "error", "-f", "lavfi", "-i", f"color=black:s={W}x{H}", "-frames:v", "1",
                     "-vf", _drawtext(fnt, tf, size, 10, 10, border=False) + ",format=gray", "-f", "rawvideo", "-"], timeout=60).stdout
    bb = media.bbox(raw, W, H, thr=100)
    return (bb[2] - bb[0]) if bb else 0


def layout_text(fnt: dict, text: str, box_w: int, band_h: int, max_font: int, min_font: int, tmp: Path) -> dict:
    words = text.split()
    widths = {}

    def width(line: str) -> int:
        if line not in widths:
            widths[line] = measure(fnt, line, tmp)
        return widths[line]

    best = None
    for nlines in range(1, min(3, len(words)) + 1):
        # balanced split: every way to cut the word list into nlines non-empty runs (texts are <= 5 words)
        def splits(ws, k):
            if k == 1:
                yield [" ".join(ws)]
                return
            for i in range(1, len(ws) - k + 2):
                for rest in splits(ws[i:], k - 1):
                    yield [" ".join(ws[:i])] + rest
        for lines in splits(words, nlines):
            wmax = max(width(l) for l in lines) / 200
            size = int(min(max_font, box_w / max(wmax, 1e-6), band_h / (1.12 * nlines)))
            # prefer fewer lines unless more lines buy a clearly larger font (> 12 % per extra line)
            score = size * (1 - 0.12 * (nlines - 1))
            if size >= min_font and (best is None or score > best["score"]):
                best = {"lines": lines, "size": size, "score": score}
    if best is None:
        raise ValueError(f"thumbnail text {text!r} does not fit at >= {min_font} px")
    return best


# ---------------------------------------------------------------- compose + check
def _scrim_alpha(y0: int, y1: int, x_end: int | None, peak: float = 0.66) -> str:
    """geq alpha expression for a smooth dark scrim: a vertical Gaussian band (cover) or a left-to-right fade (long)."""
    a = int(255 * peak)
    if x_end:  # left-aligned text: dark at the left edge, fading out by x_end
        return f"{a}*clip(({x_end}-X)/{x_end * 0.55:.1f},0,1)"
    yc, sig = (y0 + y1) / 2, max(40.0, (y1 - y0) * 0.75)
    return f"{a}*exp(-pow((Y-{yc:.1f})/{sig:.1f},2))"


def compose(video, t: float, text: str, kind: str, out: Path, tmp: Path, *, prefer_lower: bool = False,
            plate: str | None = None) -> dict:
    L = LAYOUTS[kind]
    W, H = L["size"]
    fnt = font()
    sx0, sy0, sx1, sy1 = L["safe"]
    box_w = L.get("text_w", sx1 - sx0)
    # choose the text band whose background is least busy in this frame
    fg, fw, fh = media.gray_frame(video, t, 180)
    band_scores = []
    for (b0, b1) in L["bands"]:
        y0, y1 = int(b0 / H * fh), int(b1 / H * fh)
        band_scores.append((media.edge_fraction(fg, fw, fh, (int(sx0 / W * fw), y0, int(sx1 / W * fw), y1)), (b0, b1)))
    band = min(band_scores)[1]
    placement = "least busy band"
    top = subject_top(video, t, plate, H) if (plate and kind == "cover") else None
    if top is not None and len(L["bands"]) > 1:
        # keep the text off the head: the zone from just above the character's top to a quarter of the frame below it
        head = (top - 60, top + H // 4)
        overlap = lambda b: max(0, min(b[1], head[1]) - max(b[0], head[0]))  # noqa: E731
        band = min(L["bands"], key=lambda b: (overlap(b), L["bands"].index(b)))
        placement = f"clear of the character (top measured at y={top} against the background plate)"
    elif prefer_lower and len(L["bands"]) > 1:
        band = L["bands"][-1]
        placement = "lower band: character on screen, position not measurable (Assumption: face in the upper half)"
    lay = layout_text(fnt, text, box_w, band[1] - band[0], L["max_font"], L["min_font"], tmp)
    for attempt in range(5):
        size, lines = lay["size"], lay["lines"]
        lh = int(size * 1.12)
        block_h = lh * len(lines)
        y_start = band[0] + ((band[1] - band[0]) - block_h) // 2
        tfs = [_textfile(tmp, ln, f"l{i}") for i, ln in enumerate(lines)]
        xexpr = "(w-text_w)/2" if L["align"] == "center" else str(sx0 + max(2, round(size * 0.055)) + 4)
        draws = [_drawtext(fnt, tf, size, xexpr, y_start + i * lh) for i, tf in enumerate(tfs)]
        fills = [_drawtext(fnt, tf, size, xexpr, y_start + i * lh, border=False) for i, tf in enumerate(tfs)]
        # long-form from a taller source: crop high (the narrator's face sits in the upper part; Assumption)
        cy = "(ih-oh)*0.12" if kind == "long" else "(ih-oh)/2"
        base = f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H}:(iw-ow)/2:{cy}"
        alpha = _scrim_alpha(y_start, y_start + block_h, (box_w + sx0 + 160) if L["align"] == "left" else None)
        fc = (f"[0:v]{base},format=rgba[bg];color=black:s={W}x{H},format=rgba,geq=r=0:g=0:b=0:a='{alpha}'[s];"
              f"[bg][s]overlay=format=auto,format=yuv420p,{','.join(draws)}[o]")
        out.parent.mkdir(parents=True, exist_ok=True)
        media.run([media.FFMPEG, "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(video),
                   "-filter_complex", fc, "-map", "[o]", "-frames:v", "1", "-q:v", "2",
                   str(out)], timeout=120)
        # text masks at full size (ink with border, and fill only) to verify the safe zone
        mask_full, _, _ = _mask(W, H, draws, W, True)
        bb = media.bbox(mask_full, W, H, thr=100)
        inside = bool(bb) and bb[0] >= sx0 and bb[1] >= sy0 and bb[2] <= sx1 and bb[3] <= sy1
        if inside or lay["size"] <= L["min_font"]:
            break
        lay = {"lines": lines, "size": max(L["min_font"], int(size * 0.9)), "score": 0}
    chk = readability(out, W, H, draws, fills, len(lines), tmp)
    chk["safe_zone"] = {"ok": inside, "text_box": bb, "safe": list(L["safe"]), "basis": "Assumption (see LAYOUTS)"}
    chk["ok"] = all(v.get("ok", True) for v in chk.values() if isinstance(v, dict))
    return {"path": str(out), "kind": kind, "size": [W, H], "t": t, "text": text, "lines": lines, "font_px": lay["size"],
            "font": {k: fnt[k] for k in ("name", "licence", "licence_record")}, "band": list(band), "placement": placement, "checks": chk}


def _mask(W: int, H: int, chain: list[str], width: int, white_border: bool) -> tuple[bytes, int, int]:
    if white_border:
        chain = [d.replace("bordercolor=black@0.92", "bordercolor=white").replace("shadowcolor=black@0.55", "shadowcolor=white") for d in chain]
    raw = media.run([media.FFMPEG, "-v", "error", "-f", "lavfi", "-i", f"color=black:s={W}x{H}", "-frames:v", "1",
                     "-vf", ",".join(chain) + f",scale={width}:-2:flags=area,format=gray", "-f", "rawvideo", "-"], timeout=60).stdout
    return raw, width, len(raw) // width


def readability(path: Path, W: int, H: int, draws: list[str], fills: list[str], nlines: int, tmp: Path) -> dict:
    """Checks at mobile size (CHECK['mobile_width'] px wide)."""
    mw = CHECK["mobile_width"]
    img, w, h = media.gray_image(path, mw)
    fill, _, _ = _mask(W, H, fills, mw, False)
    ink, _, _ = _mask(W, H, draws, mw, True)
    fill_px = [img[i] for i in range(min(len(img), len(fill))) if fill[i] >= 160]
    fill_bin = bytes(1 if v >= 160 else 0 for v in fill)
    ring = media.dilate(fill, w, h, r=1, thr=160)
    surround = [img[i] for i in range(min(len(img), len(ring))) if ring[i] and not fill_bin[i]]
    out = {}
    fm, sm = media.median(fill_px), media.median(surround)
    if fm is None or sm is None:
        out["contrast"] = {"ok": False, "detail": "text not visible at mobile size"}
    else:
        cr = media.contrast_ratio(fm, sm)
        out["contrast"] = {"ok": cr >= CHECK["min_contrast"], "ratio": round(cr, 2), "min": CHECK["min_contrast"],
                           "text_grey": fm, "surround_grey": sm}
    bb = media.bbox(fill, w, h, thr=160)
    text_px = round((bb[3] - bb[1]) / max(1, nlines) * 0.8, 1) if bb else 0   # ~cap height per line
    out["text_size"] = {"ok": text_px >= CHECK["min_text_px"], "cap_height_px_at_160w": text_px, "min": CHECK["min_text_px"]}
    if bb:
        ink_d = media.dilate(ink, w, h, r=1, thr=64)
        ef = media.edge_fraction(img, w, h, (max(0, bb[0] - 4), max(0, bb[1] - 4), min(w, bb[2] + 4), min(h, bb[3] + 4)), exclude=ink_d)
        out["edge_density"] = {"ok": ef <= CHECK["max_edge_fraction"], "fraction": round(ef, 3), "max": CHECK["max_edge_fraction"]}
    return out


def thumbnail_text(spec: dict) -> str:
    """Short cover text (<= 4 words), grounded in the title or series label; spec['thumbnail_text'] wins."""
    if spec.get("thumbnail_text"):
        return " ".join(str(spec["thumbnail_text"]).split()).upper()
    title = spec["title"]
    s = spec.get("series") or {}
    if s.get("title") and ":" in title:
        sub = title.split(":", 1)[1].strip()
        if len(sub.split()) <= 4:
            return sub.upper()
        return f"{s['title']} {s.get('episode', '')}".strip().upper()
    words = title.replace(",", "").split()
    if len(words) > 4 and words[0].lower() in ("the", "a", "an"):
        words = words[1:]
    return " ".join(words[:4] if len(words) > 4 else words).upper()


def make(video, out_dir: Path, spec: dict, kinds: list[str], *, duration: float, timeline: dict | None,
         exclude: list[float] | None = None) -> dict:
    """Pick the best frame and compose one thumbnail per layout kind. Returns {kind: result, 'candidates': [...]}."""
    cands = rank_candidates(video, duration, timeline, character_always=bool(spec.get("character_always_on_screen")), exclude=exclude)
    ok = [c for c in cands if not c["rejected"]] or cands
    if not ok:
        raise RuntimeError("no candidate frames")
    pick = ok[0]
    text = thumbnail_text(spec)
    res = {"candidates": cands[:12], "picked": pick}
    with tempfile.TemporaryDirectory(prefix="grw-thumb-") as td:
        for kind in kinds:
            name = "cover-1080x1920.jpg" if kind == "cover" else "youtube-1280x720.jpg"
            # Assumption: with the character on screen, the face sits in the upper half of a vertical frame, so the
            # cover text goes in the lower band rather than over the face.
            res[kind] = compose(video, pick["t"], text, kind, out_dir / name, Path(td), prefer_lower=bool(pick.get("character")),
                                plate=pick.get("plate"))
    return res
