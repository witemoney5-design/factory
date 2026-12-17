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
    st = load(path)
    if st.get("kind") == "outline": return check_outline(st)
    if st.get("schema") == 2: return compile_v2(st, out_root)
    gen = load(HERE / f"genres/{st['genre']}.json")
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


# ---------------------------------------------------------------------------------------------------------
# Story schema 2 (Lotus multiverse, 2026-12-17). Schema-1 stories never reach the code below, so their output
# is byte-identical to before. A v2 story has a world, a storytelling mode, Lotus's outfit, a cast with locked
# voices, dialogue lines per character, explicit shots with shot types and per-shot Lotus presence, travel and
# into-the-past transitions, and continuity events checked against the universe DB (universe/continuity.py).

def _universe():
    root = str(HERE.parents[1])
    if root not in sys.path: sys.path.insert(0, root)
    from prototypes.storyteller.universe import db, continuity
    return db, continuity


def timeline_v2(st, gen, u):
    """Durations: each line is timed from its words (speaker's speed); a beat lasts as long as its speech or its
    fixed shots, whichever is longer; shots without `s` share the rest; one pause per beat as in schema 1."""
    wpm, L = gen["pacing"]["wpm"], gen["lotus"]["delivery"]
    cast = st["cast"]
    def speed(who):
        if who == "lotus": return L["speed"]
        c = cast.get(who, {}); cid = c.get("character", who)
        return c.get("speed") or (u.characters.get(cid, {}).get("voice", {}).get("speed")) or 1.0
    t, beats, lines, shots = 0.0, [], [], []
    for i, b in enumerate(st["beats"]):
        lt, durs = 0.1, []
        for l in b["lines"]:
            d = len(words(l["text"])) / (wpm * speed(l["who"])) * 60
            lines.append({"beat": i, "who": l["who"], "start": round(t + lt, 2), "end": round(t + lt + d, 2), "dur": round(d, 2)})
            durs.append(d); lt += d + 0.25
        speech = sum(durs) + 0.25 * max(0, len(durs) - 1) + 0.1
        fixed = [s_.get("s") for s_ in b["shots"]]
        fsum = sum(x for x in fixed if x); free = [k for k, x in enumerate(fixed) if not x]
        if free:
            each = max(0.8, (speech - fsum) / len(free)); d_ = [x if x else each for x in fixed]
        else:
            d_ = [x * max(1.0, speech / fsum) for x in fixed]
        d_[-1] += 0.45 * L["pause_mult"]
        start = t
        for k, (s_, d) in enumerate(zip(b["shots"], d_)):
            shots.append({"beat": i, "k": k, "start": round(t, 2), "dur": round(d, 2), "shot": s_}); t += d
        beats.append({"start": round(start, 2), "end": round(t, 2), "speech_s": round(speech, 2)})
    return beats, lines, shots, round(t, 1)


def lint_v2(st, gen, u, continuity):
    E, W = [], []
    from prototypes.storyteller.universe.schema import validate
    E += validate(st, "story_v2", st.get("id", "story"))
    if E: return E, W, None
    acts = [b["act"] for b in st["beats"]]
    if st["structure"] not in gen["structures"]: E.append(f"structure {st['structure']} not allowed in {gen['id']}")
    tmpl = STRUCT[st["structure"]]["acts"]
    need = [a for a in tmpl if not a.endswith("?")]; allowed = [a.rstrip("?") for a in tmpl]
    if [a for a in acts if a in need] != need or any(a not in allowed for a in acts): E.append(f"acts {acts} do not follow {st['structure']} {tmpl}")
    if st["hook_type"] not in gen["hooks"]: E.append(f"hook type {st['hook_type']} not in {gen['hooks']}")
    if st["ending_type"] not in gen["endings"]: E.append(f"ending {st['ending_type']} not in {gen['endings']}")
    first_line = st["beats"][0]["lines"][0]["text"] if st["beats"][0]["lines"] else ""
    first = (sentences(first_line) or [""])[0]
    hook_s = len(words(first)) / gen["pacing"]["wpm"] * 60
    if not first: E.append("the first beat has no line: the hook needs words in the first two seconds")
    if hook_s > gen["pacing"]["hook_max_s"]: E.append(f"hook first sentence {hook_s:.1f}s > {gen['pacing']['hook_max_s']}s: '{first}'")
    if first and not re.search(r"\d|\b[A-Z][a-z]+\b.*\b[A-Z][a-z]+", first): W.append("hook has no number or name: make it concrete")
    env_all = {}
    for p in (HERE / "genres").glob("*.json"): env_all.update(load(p)["environments"])
    locs = {**env_all, **{k: v["prompt"] for k, v in LORE["places"].items() if "prompt" in v}, **u.all_locations(), **st.get("locations", {})}
    Lg, C = gen["lotus"], gen["camera"]
    shot_types = continuity.load_rules("storytelling")["shot_types"]
    prev_cam, moth = None, 0
    for i, b in enumerate(st["beats"]):
        tag = f"beat {i + 1} ({b['act']})"
        if b.get("lantern") and b["lantern"] not in gen["light"]["lantern_allowed"]: E.append(f"{tag}: lantern {b['lantern']} not allowed")
        moth += bool(b.get("moth"))
        for k, s_ in enumerate(b["shots"]):
            stag = f"{tag} shot {k + 1} ({s_['type']})"
            if s_["loc"] not in locs: E.append(f"{stag}: unknown location {s_['loc']}")
            if s_["frame"] not in C["frames"]: E.append(f"{stag}: frame {s_['frame']} not in genre camera {list(C['frames'])}")
            elif s_["type"] in shot_types and s_["frame"] not in shot_types[s_["type"]]["default_frame"]:
                W.append(f"{stag}: frame {s_['frame']} is unusual for a {s_['type']} shot ({shot_types[s_['type']]['default_frame']})")
            if s_.get("cam") and s_["cam"] not in C["moves"]: E.append(f"{stag}: camera move {s_['cam']} not in {C['moves']}")
            if s_.get("cam") and s_["cam"] == prev_cam: W.append(f"{stag}: same camera move twice in a row ({s_['cam']})")
            prev_cam = s_.get("cam")
            if s_["lotus"] != "absent":
                if s_.get("expr") not in Lg["expressions"]: E.append(f"{stag}: expression {s_.get('expr')} not in genre set {Lg['expressions']}")
                if s_.get("gesture") not in Lg["gestures"]: E.append(f"{stag}: gesture {s_.get('gesture')} not in genre set {Lg['gestures']}")
            moth += bool(s_.get("moth"))
        for l in b["lines"]:
            for s_ in sentences(l["text"]):
                if len(words(s_)) > 24: W.append(f"{tag}: long sentence ({len(words(s_))} words)")
            if FORBIDDEN.search(l["text"]): E.append(f"{tag}: call-to-action wording inside the story")
    if moth != 1: E.append(f"the moth must appear exactly once (found {moth})")
    if gen["id"] == "myth-history" and not st.get("sources"): E.append("history story without sources")
    if st["format"] == "series" and not st.get("series", {}).get("threads_open"): E.append("series episode without open threads")
    beats, lines, shots, dur = timeline_v2(st, gen, u)
    lo, hi = gen["pacing"]["duration_s"]
    if not lo <= dur <= hi: E.append(f"estimated duration {dur:.0f}s outside the genre's {lo}-{hi}s")
    if st.get("target_s") and not st["target_s"][0] <= dur <= st["target_s"][1]: E.append(f"estimated duration {dur:.0f}s outside the story's target {st['target_s']}")
    on = sum(x["dur"] for x in shots if x["shot"]["lotus"] != "absent")
    share = on / dur if dur else 0
    smin, smax = st["lotus"].get("screen_share") or [0.10, 0.20]
    if not smin <= share <= smax: W.append(f"Lotus is on screen {on:.1f}s of {dur:.1f}s ({share:.0%}); the budget is {smin:.0%}-{smax:.0%}")
    ce, cw = continuity.inspect(st, u)
    E += [f"continuity: {x}" for x in ce]; W += [f"continuity: {x}" for x in cw]
    return E, W, {"beats": beats, "lines": lines, "shots": shots, "dur": dur, "on": round(on, 1), "share": round(share, 3)}


def lotus_prompt_v2(gesture, frame, outfit):
    """As lotus_prompt, but the clothing comes from the episode's outfit (universe/data/outfits.json); the identity
    tags (face, hair, eyes) are unchanged canon. Returns (prompt, has_lantern, negative)."""
    p = CANON["prompt"]
    lantern = gesture not in ("point", "hush", "listen") and frame in ("full", "cowboy")
    body = frame in ("full", "cowboy")
    clothes = outfit["prompt"]["full" if frame == "full" else "cowboy" if frame == "cowboy" else "upper"]
    parts = [{"full": "full body", "cowboy": "cowboy shot", "upper": "upper body", "face": "portrait"}[frame], "white background",
             CANON["gestures"][gesture] if body else "", "glowing green lantern" if lantern else "",
             CANON["expressions"]["calm"], p["identity"].replace("solo, original, adult, ", "").replace("long sidelocks, ", ""), clothes]
    neg = [x.strip() for x in p["negative"].split(",") if x.strip() not in outfit["negative_remove"]] + outfit["negative_add"]
    return ", ".join(x for x in parts if x), lantern, ", ".join(neg)


def check_outline(st):
    _, continuity = _universe()
    E, W = continuity.inspect(st)
    return {"story": st["id"], "outline": True, "errors": E, "warnings": W, "est_duration_s": None, "plates": 0, "poses": 0, "shots": 0}


def compile_v2(st, out_root):
    db, continuity = _universe()
    u = db.Universe()
    gen = load(HERE / f"genres/{st['genre']}.json")
    E, W, T = lint_v2(st, gen, u, continuity)
    out = Path(out_root) / st["id"]; out.mkdir(parents=True, exist_ok=True)
    if T is None:
        report = {"story": st.get("id"), "errors": E, "warnings": W, "est_duration_s": 0, "plates": 0, "poses": 0, "shots": 0}
        json.dump(report, open(out / "lint.json", "w"), indent=1); return report
    world = u.worlds.get(st["world"], {})
    outfit = u.outfits.get(st["lotus"]["outfit"]) or u.outfits["archive-keeper"]
    allenv = {}
    for p in (HERE / "genres").glob("*.json"): allenv.update(load(p)["environments"])
    locs = {**allenv, **gen["environments"], **{k: v["prompt"] for k, v in LORE["places"].items() if "prompt" in v}, **u.all_locations(), **st.get("locations", {})}
    style = (world.get("visual") or {}).get("style") or gen["visual"]["style"]
    wneg = (world.get("visual") or {}).get("negative") or gen["visual"]["negative"]
    neg_base = "lowres, bad anatomy, text, error, worst quality, low quality, low score, bad score, signature, watermark, blurry"
    cast = {k: {**c, "character": c.get("character", k)} for k, c in st["cast"].items()}
    plates, poses, cast_jobs, exprs, shots, dialogue = {}, {}, {}, {}, [], []
    lantern = gen["light"]["lantern"]
    for x in T["shots"]:
        i, s_, b = x["beat"], x["shot"], st["beats"][x["beat"]]
        lantern = b.get("lantern", lantern)
        pid = f"{s_['loc']}--{s_['frame']}"
        plates[pid] = {"id": pid, "heads": 0, "pass": 0.62,
                       "prompt": f"no humans, scenery, {FRAME_TAG[s_['frame']]}, {locs[s_['loc']]}, {style}" + (", small pale white moth" if s_.get("moth") or (b.get("moth") and x["k"] == 0) else ""),
                       "negative": f"{neg_base}, 1girl, 1boy, person, people, character, {wneg}", "require": ["no humans"], "must": [], "width": 832, "height": 1216}
        pose = None
        if s_["lotus"] != "absent":
            fr = "upper" if s_["lotus"] == "narrate" else ("full" if s_["lotus"] == "witness" else LOTUS_FRAME[s_["frame"]])
            body_id = f"lotus--{outfit['id']}--{s_['gesture']}--{fr}"
            pose = f"{body_id}--{s_['expr']}"
            exprs.setdefault(body_id, set()).add(s_["expr"])
            if body_id not in poses:
                prompt, has_lantern, neg = lotus_prompt_v2(s_["gesture"], fr, outfit)
                poses[body_id] = {"id": body_id, "prompt": prompt, "outfit": outfit["id"],
                                  "ip_reference": "characters/lotus/reference-white.png", "ip_scale": 0.6, "reference": "characters/lotus/reference.png",
                                  "heads": 1, "pass": 0.7, "require": ["1girl", "black hair", "green eyes", "white background"], "must": ["1girl"],
                                  "identity": {"frame": fr, "lantern": has_lantern, "outfit": outfit["id"], "outfit_gates": outfit["gates"], "outfit_gate_status": outfit["gate_status"]},
                                  "negative": ("head out of frame, " if fr in ("upper", "cowboy") else "") + neg + ", worst quality, low quality, bad anatomy",
                                  "width": 832 if fr != "face" else 1024, "height": 1216 if fr != "face" else 1024}
        chars = []
        for c in s_.get("chars", []):
            cid = cast.get(c["id"], {}).get("character", c["id"]); rec = u.characters.get(cid, {})
            fr = LOTUS_FRAME[s_["frame"]]
            jid = f"{cid}--{fr}"
            vis = rec.get("visual", {})
            if vis.get("drawn") and vis.get("prompt"):
                job = cast_jobs.setdefault(jid, {"id": jid, "character": cid, "frame": fr,
                    "prompt": f"{ {'full': 'full body', 'cowboy': 'cowboy shot', 'upper': 'upper body', 'face': 'portrait'}[fr]}, white background, {vis['prompt']}",
                    "negative": f"{vis.get('negative', '')}, worst quality, low quality, bad anatomy, watermark", "heads": 1, "pass": 0.7,
                    "require": ["white background"], "expressions": [], "poses": [], "width": 832, "height": 1216})
                if c.get("expr") and c["expr"] not in job["expressions"]: job["expressions"].append(c["expr"])
                if c.get("pose") and c["pose"] not in job["poses"]: job["poses"].append(c["pose"])
            chars.append({"id": cid, "job": jid if vis.get("drawn") else None, "expr": c.get("expr"), "pose": c.get("pose")})
        shots.append({"beat": i, "act": b["act"], "part": x["k"], "of": len(b["shots"]), "plate": pid, "frame": s_["frame"], "type": s_["type"],
                      "start": x["start"], "s": x["dur"], "cam": s_.get("cam") or "static-hold", "lotus": s_["lotus"], "pose": pose,
                      "lantern": lantern, "moth": bool(s_.get("moth") or (b.get("moth") and x["k"] == 0)), "chars": chars,
                      "symbols": s_.get("symbols", []), "transition": b.get("transition") if x["k"] == 0 else None,
                      "past": bool(b.get("past")), "note": s_.get("note")})
    for l, tl in zip([l for b in st["beats"] for l in b["lines"]], T["lines"]):
        c = cast[l["who"]]; rec = u.characters.get(c["character"], {})
        dialogue.append({"beat": tl["beat"], "who": l["who"], "character": c["character"], "name": rec.get("name"),
                         "voice": c.get("voice") or rec.get("voice", {}).get("id"), "speed": gen["lotus"]["delivery"]["speed"] if l["who"] == "lotus" else (c.get("speed") or rec.get("voice", {}).get("speed") or 1.0),
                         "voice_fx": rec.get("voice", {}).get("delivery") if l["who"] != "lotus" else None,
                         "text": l["text"], "vo": bool(l.get("vo")), "delivery": l.get("delivery"), "start": tl["start"], "end": tl["end"]})
    job_defaults = {"quality": "masterpiece, high score, great score, absurdres", "negative": CANON["prompt"]["negative"] + ", worst quality, low quality, bad anatomy, watermark",
                    "width": 832, "height": 1216, "steps": 26, "cfg": 5, "candidates": 1, "max_rounds": 3, "pass": 0.7}
    model = {"file": "models/animagine-xl-4.0-opt.safetensors", "config": "cagliostrolab/animagine-xl-4.0", "name": "Animagine XL 4.0 Opt", "license": "CreativeML Open RAIL++-M"}
    json.dump({"model": model, "defaults": {**job_defaults, "negative": neg_base}, "shots": list(plates.values())}, open(out / "job-plates.json", "w"), indent=1)
    json.dump({"model": model, "canon": str((HERE / "canon/lotus.json").resolve()), "defaults": job_defaults, "shots": list(poses.values())}, open(out / "job-poses.json", "w"), indent=1)
    json.dump({"model": model, "defaults": {**job_defaults, "negative": "worst quality, low quality, bad anatomy, watermark"}, "shots": list(cast_jobs.values())}, open(out / "job-cast.json", "w"), indent=1)
    json.dump({k: sorted(v - {"calm"}) for k, v in exprs.items()}, open(out / "job-expressions.json", "w"), indent=1)
    sound = {**gen["sound"], **({"bed": world["soundscape"]["library"]["bed"]} if world.get("soundscape") else {})}
    episode = {"schema": 2, "id": st["id"], "title": st["title"], "genre": gen["id"], "format": st["format"], "series": st.get("series"),
               "world": {"id": st["world"], "name": world.get("name"), "palette": world.get("palette"), "lighting": world.get("lighting"),
                         "atmosphere": world.get("atmosphere"), "soundscape": world.get("soundscape")},
               "mode": st["mode"], "opening": st["opening"], "outfit": outfit["id"],
               "grade": gen["light"]["grade"], "atmosphere": gen["atmosphere"], "transitions": gen["camera"]["transitions"],
               "sound": sound, "delivery": gen["lotus"]["delivery"], "voice": CANON["voice"],
               "cast": {k: {"character": c["character"], "voice": c.get("voice")} for k, c in cast.items()},
               "pause_before_twist_s": gen["pacing"]["pause_before_twist_s"], "lantern_moods": CANON["lantern_moods"],
               "beats": [{"act": b["act"], "line": " ".join(l["text"] for l in b["lines"]),
                          "lotus_line": " ".join(l["text"] for l in b["lines"] if l["who"] == "lotus"),
                          "sfx": b.get("sfx", []), "lantern": b.get("lantern"), "start": T["beats"][i]["start"], "end": T["beats"][i]["end"],
                          "transition": b.get("transition"), "past": bool(b.get("past"))} for i, b in enumerate(st["beats"])],
               "dialogue": dialogue, "shots": shots, "duration_s": T["dur"],
               "lotus_on_screen_s": T["on"], "lotus_screen_share": T["share"],
               "outro": {"ember": True, "line": CANON["personality"]["signature_lines"]["close"] if st["format"] == "series" else None}}
    json.dump(episode, open(out / "episode.json", "w"), indent=1, ensure_ascii=False)
    tags = {"story_id": st["id"], "schema": 2, "genre": gen["id"], "structure": st["structure"], "hook_type": st["hook_type"], "ending_type": st["ending_type"],
            "format": st["format"], "series": (st.get("series") or {}).get("id"), "episode": (st.get("series") or {}).get("episode"),
            "world": st["world"], "mode": st["mode"], "opening": st["opening"], "outfit": outfit["id"],
            "visual_style": hashlib.sha1(json.dumps(world.get("palette") or gen["light"]["grade"], sort_keys=True).encode()).hexdigest()[:8],
            "est_duration_s": T["dur"], "lotus_screen_share": T["share"], "lotus_on_screen_s": T["on"], "shots": len(shots),
            "avg_shot_s": round(T["dur"] / len(shots), 2), "word_count": sum(len(words(l["text"])) for b in st["beats"] for l in b["lines"]),
            "speakers": sorted({l["who"] for b in st["beats"] for l in b["lines"]})}
    json.dump(tags, open(out / "analytics-tags.json", "w"), indent=1)
    report = {"story": st["id"], "errors": E, "warnings": W, "est_duration_s": T["dur"], "plates": len(plates), "poses": len(poses),
              "cast_jobs": len(cast_jobs), "shots": len(shots), "world": st["world"], "mode": st["mode"],
              "lotus_on_screen_s": T["on"], "lotus_screen_share": T["share"]}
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
        if r.get("outline"):
            print(f"{r['story']:<26} {'FAIL' if r['errors'] else 'ok':<4} outline (continuity checked, not compiled)")
            for e in r["errors"]: print("   ERROR", e)
            for w in r["warnings"]: print("   warn ", w)
            continue
        print(f"{r['story']:<26} {'FAIL' if r['errors'] else 'ok':<4} {r['est_duration_s']:>5}s  plates {r['plates']}  poses {r['poses']}  shots {r['shots']}")
        if "lotus_screen_share" in r: print(f"   v2: world {r['world']}, mode {r['mode']}, Lotus on screen {r['lotus_on_screen_s']}s of {r['est_duration_s']}s ({r['lotus_screen_share']:.0%})")
        for e in r["errors"]: print("   ERROR", e)
        for w in r["warnings"]: print("   warn ", w)
    sys.exit(1 if bad else 0)
