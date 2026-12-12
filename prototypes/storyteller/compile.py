"""Lotus story compiler: story file -> lint report, shot list, image jobs, Remotion episode, analytics tags.

Plain Python, no model calls. Usage:
  python compile.py stories/scifi-01-tern.json [--out build]      # one story
  python compile.py --all                                          # every story, lint summary
Exit code 1 if any story has lint errors (warnings do not fail).
"""
import json, math, re, sys, hashlib
from pathlib import Path

HERE = Path(__file__).parent
load = lambda p: json.loads(Path(p).read_text())
CANON = load(HERE / "canon/lotus.json")
LORE = load(HERE / "lore/universe.json")
STRUCT = load(HERE / "structures.json")
MODES = set(CANON["presence_modes"])
FRAME_TAG = {"extreme-wide": "extremely wide shot, scenery, landscape", "wide": "wide shot, scenery", "cowboy": "medium shot",
             "upper": "medium close-up", "face": "close-up", "detail": "close-up, still life, depth of field"}
LOTUS_FRAME = {"extreme-wide": "full", "wide": "full", "cowboy": "cowboy", "upper": "upper", "detail": "upper", "face": "face"}
FORBIDDEN = re.compile(r"\b(subscribe|like and|smash|link in bio|comment below)\b", re.I)


def words(s): return re.findall(r"[A-Za-z0-9'’]+", s)
def sentences(s): return [x for x in re.split(r"(?<=[.!?])\s+", s.strip()) if x]


def lint(st, gen):
    E, W = [], []
    acts = [b["act"] for b in st["beats"]]
    if st["structure"] not in gen["structures"]: E.append(f"structure {st['structure']} not allowed in {gen['id']}")
    tmpl = STRUCT[st["structure"]]["acts"]
    need = [a for a in tmpl if not a.endswith("?")]
    allowed = [a.rstrip("?") for a in tmpl]
    if [a for a in acts if a in need] != need or any(a not in allowed for a in acts):
        E.append(f"acts {acts} do not follow {st['structure']} {tmpl}")
    if st["hook_type"] not in gen["hooks"]: E.append(f"hook type {st['hook_type']} not in {gen['hooks']}")
    if st["ending_type"] not in gen["endings"]: E.append(f"ending {st['ending_type']} not in {gen['endings']}")
    wpm = gen["pacing"]["wpm"]
    first = sentences(st["beats"][0]["line"])[0]
    hook_s = len(words(first)) / wpm * 60
    if hook_s > gen["pacing"]["hook_max_s"]: E.append(f"hook first sentence {hook_s:.1f}s > {gen['pacing']['hook_max_s']}s: '{first}'")
    if not re.search(r"\d|\b[A-Z][a-z]+\b.*\b[A-Z][a-z]+", first): W.append("hook has no number or name: make it concrete")
    locs = {**gen["environments"], **st.get("locations", {}), **{k: v["prompt"] for k, v in LORE["places"].items()}}
    env_all = {}
    for p in (HERE / "genres").glob("*.json"): env_all.update(load(p)["environments"])
    L = gen["lotus"]; C = gen["camera"]
    prev_cam, run = None, 0
    for i, b in enumerate(st["beats"]):
        tag = f"beat {i + 1} ({b['act']})"
        if b["loc"] not in locs:
            (W.append(f"{tag}: location {b['loc']} borrowed from another genre") if b["loc"] in env_all else E.append(f"{tag}: unknown location {b['loc']}"))
        if b["frame"] not in C["frames"]: E.append(f"{tag}: frame {b['frame']} not in genre camera")
        if b.get("cam") and b["cam"] not in C["moves"]: E.append(f"{tag}: camera move {b['cam']} not in {C['moves']}")
        if b.get("cam") and b.get("cam") == prev_cam: W.append(f"{tag}: same camera move twice in a row ({b['cam']})")
        prev_cam = b.get("cam")
        if b["lotus"] not in MODES: E.append(f"{tag}: presence {b['lotus']} unknown")
        if b["lotus"] != "absent":
            if b.get("expr") not in L["expressions"]: E.append(f"{tag}: expression {b.get('expr')} not in genre set {L['expressions']}")
            if b.get("gesture") not in L["gestures"]: E.append(f"{tag}: gesture {b.get('gesture')} not in genre set {L['gestures']}")
        if b.get("lantern") and b["lantern"] not in gen["light"]["lantern_allowed"]: E.append(f"{tag}: lantern {b['lantern']} not allowed")
        run = run + 1 if b["lotus"] in ("absent", "narrate") else 0
        if run > 2: E.append(f"{tag}: three beats in a row without Lotus in the world (slideshow risk)")
        for s_ in sentences(b["line"]):
            if len(words(s_)) > 24: W.append(f"{tag}: long sentence ({len(words(s_))} words)")
        if FORBIDDEN.search(b["line"]): E.append(f"{tag}: call-to-action wording inside the story")
    inworld = sum(b["lotus"] == "in_world" for b in st["beats"]) / len(st["beats"])
    if inworld < 0.25: E.append(f"Lotus is in the world in only {inworld:.0%} of beats (min 25%)")
    if sum(bool(b.get("moth")) for b in st["beats"]) != 1: E.append("the moth must appear exactly once")
    if gen["id"] == "myth-history" and not st.get("sources"): E.append("history story without sources")
    if st["format"] == "series" and not st.get("series", {}).get("threads_open"): E.append("series episode without open threads")
    dur = sum(len(words(b["line"])) for b in st["beats"]) / wpm * 60 / gen["lotus"]["delivery"]["speed"] + len(st["beats"]) * 0.45 * gen["lotus"]["delivery"]["pause_mult"]
    lo, hi = gen["pacing"]["duration_s"]
    if not lo <= dur <= hi: E.append(f"estimated duration {dur:.0f}s outside {lo}-{hi}s")
    return E, W, round(dur, 1), round(inworld, 2)


def lotus_prompt(expr, gesture, frame, lantern_colour):
    """Most important first: CLIP reads 77 tokens. Framing and the neutral background lead (so the scene can
    never bleed into her), then pose, expression and identity; clothing that the frame hides is left out."""
    p = CANON["prompt"]
    lantern = gesture not in ("point", "hush", "listen") and frame in ("full", "cowboy")
    body = frame in ("full", "cowboy")
    parts = [{"full": "full body", "cowboy": "cowboy shot", "upper": "upper body", "face": "portrait"}[frame],
             "white background",
             CANON["gestures"][gesture] if body else "",
             "glowing green lantern" if lantern else "",  # canon lantern; mood colour is added as glow in compositing
             CANON["expressions"]["calm"], p["identity"].replace("solo, original, adult, ", "").replace("long sidelocks, ", ""),
             "open long white coat, green trim, black high collar" + (", black pants, black boots" if frame == "full" else ", black pants" if frame == "cowboy" else "")]
    return ", ".join(x for x in parts if x), lantern


def compile_story(path, out_root):
    st = load(path); gen = load(HERE / f"genres/{st['genre']}.json")
    E, W, est, inworld = lint(st, gen)
    out = Path(out_root) / st["id"]; out.mkdir(parents=True, exist_ok=True)
    locs = {**gen["environments"], **{k: v["prompt"] for k, v in LORE["places"].items()}}
    allenv = {}
    for p in (HERE / "genres").glob("*.json"): allenv.update(load(p)["environments"])
    locs = {**allenv, **locs, **st.get("locations", {})}
    neg_base = "lowres, bad anatomy, text, error, worst quality, low quality, low score, bad score, signature, watermark, blurry"
    plates, poses, shots, exprs = {}, {}, [], {}
    lantern = gen["light"]["lantern"]
    wpm = gen["pacing"]["wpm"] * gen["lotus"]["delivery"]["speed"]
    for i, b in enumerate(st["beats"]):
        lantern = b.get("lantern", lantern)
        dur = len(words(b["line"])) / wpm * 60
        n = max(1, math.ceil(dur / gen["pacing"]["shot_s"][1]))
        pid = f"{b['loc']}--{b['frame']}"
        plates[pid] = {"id": pid, "heads": 0, "pass": 0.62,
                       "prompt": f"no humans, scenery, {FRAME_TAG[b['frame']]}, {locs[b['loc']]}, {gen['visual']['style']}" + (", small pale white moth" if b.get("moth") else ""),
                       "negative": f"{neg_base}, 1girl, 1boy, person, people, character, {gen['visual']['negative']}",
                       "require": ["no humans"], "must": [], "width": 832, "height": 1216}
        pose = None
        if b["lotus"] != "absent":
            fr = "upper" if b["lotus"] == "narrate" else ("full" if b["lotus"] == "witness" else LOTUS_FRAME[b["frame"]])
            body_id = f"lotus--{b['gesture']}--{fr}"
            pose = f"{body_id}--{b['expr']}"
            exprs.setdefault(body_id, set()).add(b["expr"])
            if body_id not in poses:
                prompt, has_lantern = lotus_prompt(b["expr"], b["gesture"], fr, lantern)
                poses[body_id] = {"id": body_id, "prompt": prompt, "ip_reference": "characters/lotus/reference-white.png", "ip_scale": 0.6,
                               "reference": "characters/lotus/reference.png", "heads": 1, "pass": 0.7,
                               "require": ["1girl", "black hair", "green eyes", "white background"], "must": ["1girl"],
                               "identity": {"frame": fr, "lantern": has_lantern},
                               **({"negative": "head out of frame, " + CANON["prompt"]["negative"] + ", worst quality, low quality, bad anatomy"} if fr in ("upper", "cowboy") else {}),
                               "width": 832 if fr != "face" else 1024, "height": 1216 if fr != "face" else 1024}
        for k in range(n):
            shots.append({"beat": i, "act": b["act"], "part": k, "of": n, "plate": pid, "frame": b["frame"],
                          "cam": b.get("cam") or "static-hold", "lotus": b["lotus"], "pose": pose,
                          "lantern": lantern, "moth": bool(b.get("moth")) and k == 0})
    # CLIP reads 77 tokens: identity negatives first, then a short quality tail (gen.py warns if anything is cut)
    job_defaults = {"quality": "masterpiece, high score, great score, absurdres", "negative": CANON["prompt"]["negative"] + ", worst quality, low quality, bad anatomy, watermark",
                    "width": 832, "height": 1216, "steps": 26, "cfg": 5, "candidates": 1, "max_rounds": 3, "pass": 0.7}
    model = {"file": "models/animagine-xl-4.0-opt.safetensors", "config": "cagliostrolab/animagine-xl-4.0", "name": "Animagine XL 4.0 Opt", "license": "CreativeML Open RAIL++-M"}
    json.dump({"model": model, "defaults": {**job_defaults, "negative": neg_base}, "shots": list(plates.values())}, open(out / "job-plates.json", "w"), indent=1)
    json.dump({"model": model, "canon": str((HERE / "canon/lotus.json").resolve()), "defaults": job_defaults, "shots": list(poses.values())}, open(out / "job-poses.json", "w"), indent=1)
    json.dump({k: sorted(v - {"calm"}) for k, v in exprs.items()}, open(out / "job-expressions.json", "w"), indent=1)
    episode = {"id": st["id"], "title": st["title"], "genre": gen["id"], "format": st["format"], "series": st.get("series"),
               "grade": gen["light"]["grade"], "atmosphere": gen["atmosphere"], "transitions": gen["camera"]["transitions"],
               "sound": gen["sound"], "delivery": gen["lotus"]["delivery"], "voice": CANON["voice"],
               "pause_before_twist_s": gen["pacing"]["pause_before_twist_s"], "lantern_moods": CANON["lantern_moods"],
               "beats": [{"act": b["act"], "line": b["line"], "sfx": b.get("sfx", []), "lantern": b.get("lantern")} for b in st["beats"]],
               "shots": shots, "outro": {"ember": True, "line": CANON["personality"]["signature_lines"]["close"] if st["format"] == "series" else None}}
    json.dump(episode, open(out / "episode.json", "w"), indent=1, ensure_ascii=False)
    tags = {"story_id": st["id"], "genre": gen["id"], "structure": st["structure"], "hook_type": st["hook_type"], "ending_type": st["ending_type"],
            "format": st["format"], "series": (st.get("series") or {}).get("id"), "episode": (st.get("series") or {}).get("episode"),
            "visual_style": hashlib.sha1(json.dumps(gen["light"]["grade"], sort_keys=True).encode()).hexdigest()[:8],
            "est_duration_s": est, "lotus_in_world_share": inworld, "shots": len(shots),
            "avg_shot_s": round(est / len(shots), 2), "word_count": sum(len(words(b["line"])) for b in st["beats"])}
    json.dump(tags, open(out / "analytics-tags.json", "w"), indent=1)
    report = {"story": st["id"], "errors": E, "warnings": W, "est_duration_s": est, "plates": len(plates), "poses": len(poses), "shots": len(shots)}
    json.dump(report, open(out / "lint.json", "w"), indent=1)
    return report


if __name__ == "__main__":
    args = sys.argv[1:]
    out = args[args.index("--out") + 1] if "--out" in args else str(HERE / "build")
    files = sorted((HERE / "stories").glob("*.json")) if "--all" in args else [Path(a) for a in args if a.endswith(".json")]
    bad = 0
    for f in files:
        r = compile_story(f, out)
        bad += bool(r["errors"])
        print(f"{r['story']:<26} {'FAIL' if r['errors'] else 'ok':<4} {r['est_duration_s']:>5}s  plates {r['plates']}  poses {r['poses']}  shots {r['shots']}")
        for e in r["errors"]: print("   ERROR", e)
        for w in r["warnings"]: print("   warn ", w)
    sys.exit(1 if bad else 0)
