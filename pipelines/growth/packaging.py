"""Publishing packages for the owner's manual uploads (CONTRACT.md "Manual publishing mode"). FACTORY never uploads.

Deterministic code, no model calls. Per finished production and platform (youtube_shorts, tiktok, youtube_long, and instagram_reels for researched true stories):
title plus 2-4 alternatives, description, hashtags, suggested pinned comment, platform metadata, recommended posting
time with its basis, a thumbnail, and checks. Each run writes one new version (all platforms) into grw_packages.

Gate: a package is written only when the production passed technical inspection (rnd_inspections, or
pipelines.render.inspect run read-only here) and every text check passes. `allow_not_ready=True` exists for samples in a
temporary FACTORY_HOME; such packages say so in their metadata.

Platform facts (Verified on the providers' pages, 2026-12-17):
- YouTube title <= 100 characters, description <= 5,000, no '<' or '>'; tags <= 500 characters in total; the
  status.containsSyntheticMedia flag discloses realistic altered or synthetic content.
  https://developers.google.com/youtube/v3/docs/videos (last updated 2026-12-03)
- paidProductPlacementDetails.hasPaidProductPlacement no longer defaults to false (2026-11-16).
  https://developers.google.com/youtube/v3/revision_history
- YouTube Shorts: up to 3 minutes, square or vertical. https://support.google.com/youtube/answer/12779649
- TikTok caption <= 2,200 UTF-16 code units; is_aigc labels a post "Creator labeled as AI-generated"; videos up to
  10 minutes (all creators can post 3 minutes). https://developers.tiktok.com/doc/content-posting-api-reference-direct-post
  and https://developers.tiktok.com/doc/content-posting-api-media-requirements (last updated 2026-12-16)
Everything else here (hashtag caps, wording rules, safe zones) is an Assumption: a design judgment.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from pipelines import common
from pipelines.growth import db as gdb, media, stories, thumbnails, timing

PLATFORMS = ("youtube_shorts", "tiktok", "youtube_long", "instagram_reels")
LIMITS = {  # Verified (see module docstring)
    "youtube_shorts": {"title": 100, "description": 5000, "max_duration_s": 180},
    "youtube_long": {"title": 100, "description": 5000},
    "tiktok": {"title": 100, "description": 2200, "max_duration_s": 600, "all_creators_duration_s": 180},
    # Assumption (T-067): Instagram caption limit 2,200 characters and Reels up to 3 minutes are widely reported but were not
    # confirmed on Meta's own documentation (developers.facebook.com answered with a redirect only). Verify before relying on them.
    "instagram_reels": {"title": 100, "description": 2200, "max_duration_s": 180},
}
# Assumption: the TikTok "title" here is the caption's first line; 100 characters keeps it whole on screen.
HASHTAG_CAP = {"youtube_shorts": 3, "youtube_long": 3, "tiktok": 5, "instagram_reels": 5}   # Assumption: few and relevant (Instagram: not verified from Meta docs)
CAPTION_PLATFORMS = ("tiktok", "instagram_reels")   # caption-style: first line is the title, '<' and '>' are fine
GENRE_TAGS = {  # Assumption: plain genre tags a viewer would search for; no generic reach tags
    "horror": ["#horror", "#horrorstory", "#scarystories"],
    "scifi": ["#scifi", "#sciencefiction", "#scifistory"],
    "dark-fantasy": ["#darkfantasy", "#fantasy", "#fantasystory"],
    "mystery": ["#mystery", "#mysterystory", "#puzzle"],
    "emotional": ["#emotional", "#shortstory", "#storytime"],
    "myth-history": ["#history", "#ancienthistory", "#archaeology"],   # fact-checked stories (with sources)
    "myth": ["#mythology", "#folklore", "#legend"],                    # myth-history without sources
    "philosophical": ["#philosophy", "#whatif", "#thoughtexperiment"],
    "comedy-adventure": ["#comedy", "#funnystory", "#ghoststory"],
    "true-story": ["#truestory", "#truestories", "#history"],          # T-067 researched stories (sources and verification report)
}
COMMON_TAGS = ["#shortstory", "#animation", "#storytelling"]
BANNED_TAGS = {"#fyp", "#foryou", "#foryoupage", "#viral", "#trending", "#xyzbca", "#explore", "#blowthisup"}
GENRE_WORD = {"horror": "Horror", "scifi": "Sci-Fi", "dark-fantasy": "Dark Fantasy", "mystery": "Mystery", "emotional": "Emotional",
              "myth-history": "History", "myth": "Myth", "philosophical": "What-If", "comedy-adventure": "Comedy", "true-story": "True Story"}
FRAMING = {"a", "an", "the", "short", "story", "stories", "episode", "series", "part", "and", "of", "in", "horror", "sci-fi", "scifi",
           "dark", "fantasy", "mystery", "emotional", "history", "myth", "what-if", "comedy", "philosophical", "told", "by", "lotus"}
STOP = {"a", "an", "the", "and", "or", "of", "to", "in", "on", "at", "for", "with", "from", "by", "is", "it", "its", "his", "her",
        "he", "she", "they", "we", "you", "i", "be", "was", "were", "has", "have", "had", "that", "this", "who", "what", "not",
        "no", "one", "just", "all", "every", "so", "if", "as", "are", "but", "do", "does", "did", "there", "their", "them", "s"}
CLICKBAIT = ["you won't believe", "you wont believe", "shocking", "gone wrong", "insane", "must watch", "must-see", "wait for it",
             "wait till the end", "watch till the end", "100%", "secret they", "nobody is talking", "doctors hate", "omg",
             "unbelievable", "what happens next will", "this will change", "number 1", "#1", "gone sexual"]
REALITY_CLAIMS = ["true story", "real story", "based on true events", "really happened", "actually happened", "caught on camera",
                  "real footage", "not fake"]
ENGAGEMENT_BAIT = ["like and subscribe", "smash that", "comment below", "tag a friend", "tag someone", "follow for part",
                   "follow for more", "share this", "like if", "comment if", "subscribe for", "hit the bell", "drop a"]
PINNED = {  # Assumption: one genuine question per genre (no requests to like, follow or share)
    "horror": "Where did you first feel that something was wrong?",
    "scifi": "What would you have answered?",
    "dark-fantasy": "Would you have paid that price?",
    "mystery": "When did you work it out, if you did?",
    "emotional": "What did that ending mean to you?",
    "myth-history": "Which detail surprised you most?",
    "philosophical": "What would you choose?",
    "comedy-adventure": "What should he try next?",
    "true-story": "Which detail surprised you most?",
}
DISCLOSURE_TEXT = "Visuals and narration were made with AI tools."
RECREATION_TEXT = "Contains AI-generated recreations."   # T-067: required in the description when any beat is a recreation


# ---------------------------------------------------------------- words and grounding
def _tok(s: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9][a-z0-9:'\-]*", (s or "").lower())]


def _norm(w: str) -> str:
    w = w.strip("'-").replace("’", "'")
    for suf in ("'s", "s'"):
        if w.endswith(suf):
            w = w[: -len(suf)]
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def vocabulary(spec: dict) -> set[str]:
    src = " ".join([spec.get("title", ""), spec.get("logline", ""), spec.get("hook", ""), (spec.get("series") or {}).get("title", ""),
                    GENRE_WORD.get(spec.get("genre"), "")])
    return {_norm(w) for w in _tok(src)}


def ungrounded(text: str, spec: dict) -> list[str]:
    """Content words in `text` that appear nowhere in the story's title, logline, hook or series name."""
    vocab = vocabulary(spec) | {_norm(w) for w in FRAMING}
    return [w for w in _tok(text) if _norm(w) not in STOP and _norm(w) not in vocab]

def text_checks(text: str, spec: dict, *, kind: str, limit: int | None = None) -> dict:
    """Pass/fail with reasons for one title, description or pinned comment."""
    fails, low = [], (text or "").lower()
    if not text or not text.strip():
        fails.append("empty")
    if limit and len(text) > limit:
        fails.append(f"{len(text)} characters > {limit}")
    if kind != "tiktok_caption" and ("<" in text or ">" in text):
        fails.append("contains '<' or '>' (YouTube rejects them)")
    fails += [f"clickbait phrase {p!r}" for p in CLICKBAIT if p in low]
    if not (spec.get("sources") or spec.get("facts_checked")):
        fails += [f"claims reality ({p!r}) for fiction" for p in REALITY_CLAIMS if p in low]
    fails += [f"engagement bait {p!r}" for p in ENGAGEMENT_BAIT if p in low]
    if text.count("!") > 1 or "?!" in text or "!?" in text:
        fails.append("exclamation marks")
    caps = [w for w in re.findall(r"\b[A-Z]{4,}\b", text) if w not in ("AI",)]
    if kind == "title" and caps:
        fails.append(f"all-caps words {caps}")
    if kind == "title":
        bad = ungrounded(text, spec)
        if bad:
            fails.append(f"words not grounded in the story: {sorted(set(bad))}")
    words = [_norm(w) for w in _tok(text) if _norm(w) not in STOP and len(w) > 2 and not w.startswith("#")]
    if words:
        counts = {w: words.count(w) for w in set(words)}
        top, n = max(counts.items(), key=lambda kv: kv[1])
        cap = 2 if kind == "title" else max(3, int(len(words) * 0.06))
        if n > cap:
            fails.append(f"keyword stuffing: {top!r} x{n} (max {cap})")
    return {"ok": not fails, "failures": fails}


# ---------------------------------------------------------------- content
def tag_genre(spec: dict) -> str | None:
    """Genre key for words and tags; a myth-history story without sources is a myth, not history."""
    g = (spec.get("series") or {}).get("home_genre") or spec.get("genre")
    if g == "myth-history" and not (spec.get("sources") or spec.get("facts_checked")):
        return "myth"
    return g


def title_candidates(spec: dict, platform: str) -> list[str]:
    t, genre = spec["title"].strip(), spec.get("genre")
    hook1 = stories.first_sentence(spec.get("hook", ""))
    log1 = stories.first_sentence(spec.get("logline", ""))
    s = spec.get("series") or {}
    gw = GENRE_WORD.get(tag_genre(spec))
    out = [t]
    if 15 <= len(hook1) <= 95:
        out.append(hook1.rstrip("."))
    if gw and tag_genre(spec) == "true-story":
        out.append(f"{t} | A True Story")
    elif gw:
        art = "An" if gw[0] in "AEIOU" else "A"
        out.append(f"{t} | {art} {gw} Short Story" if not s else f"{t} | {gw} Series")
    else:
        out.append(f"{t} | A Lotus Story")
    if len(log1) > 95:   # keep the first clause (still the story's own words)
        log1 = next((c for c in re.split(r"[,;:]\s", log1) if 15 <= len(c) <= 95), "")
    if 15 <= len(log1) <= 95:
        out.append(log1.rstrip("."))
    seen, uniq = set(), []
    for c in out:
        if c.lower() not in seen:
            seen.add(c.lower())
            uniq.append(c)
    return uniq


def hashtags(spec: dict, platform: str) -> list[str]:
    s = spec.get("series") or {}
    g = tag_genre(spec)
    tags = []
    if s.get("title"):
        tags.append("#" + re.sub(r"[^a-z0-9]", "", s["title"].lower()))
    tags += GENRE_TAGS.get(g, [])[:2] + COMMON_TAGS
    out = []
    for x in tags:
        if x not in out:
            out.append(x)
    return out[:HASHTAG_CAP[platform]]


def hashtag_checks(tags: list[str], spec: dict, platform: str) -> dict:
    s = spec.get("series") or {}
    allowed = set(COMMON_TAGS) | set(GENRE_TAGS.get(tag_genre(spec), []))
    if s.get("title"):
        allowed.add("#" + re.sub(r"[^a-z0-9]", "", s["title"].lower()))
    fails = []
    if len(tags) > HASHTAG_CAP[platform]:
        fails.append(f"{len(tags)} hashtags > cap {HASHTAG_CAP[platform]}")
    if len(set(t.lower() for t in tags)) != len(tags):
        fails.append("duplicate hashtags")
    fails += [f"generic reach tag {t}" for t in tags if t.lower() in BANNED_TAGS]
    fails += [f"not relevant to this story's genre or series: {t}" for t in tags if t not in allowed and t.lower() not in BANNED_TAGS]
    return {"ok": not fails, "failures": fails}


def _chapters(tl: dict | None, duration: float) -> str:
    """YouTube chapters from the render timeline (first at 00:00); only for long-form with >= 3 sections."""
    if not tl or duration < 180:
        return ""
    seen, rows = set(), []
    for s in tl.get("shots") or []:
        act = s.get("act")
        if act and act not in seen:
            seen.add(act)
            t = 0 if not rows else int(float(s.get("start", 0)))
            rows.append(f"{t // 60:02d}:{t % 60:02d} {act.replace('-', ' ').capitalize()}")
    return "\n".join(rows) if len(rows) >= 3 else ""


def description(spec: dict, platform: str, tags: list[str], *, duration: float, tl: dict | None) -> str:
    label = stories.series_label(spec)
    nxt = stories.next_episode(spec)
    lines = []
    if platform in CAPTION_PLATFORMS:
        lines.append(stories.first_sentence(spec.get("hook", "")) or spec["title"])
        if spec.get("logline"):
            lines.append(spec["logline"])
    else:
        if spec.get("logline"):
            lines.append(spec["logline"])
        if label:
            lines.append(f"{label}." + (f" Next: Episode {nxt[0]}, {nxt[1]}." if nxt else ""))
    lines.append("")
    if spec.get("sources"):
        lines.append("Sources: " + "; ".join(str(s) for s in spec["sources"][:5]))
    else:
        lines.append("An original story told by Lotus." if platform not in CAPTION_PLATFORMS else "Original story, told by Lotus.")
    lines.append(DISCLOSURE_TEXT)
    if (spec.get("research") or {}).get("has_recreation"):
        lines.append(RECREATION_TEXT)
    ch = _chapters(tl, duration) if platform == "youtube_long" else ""
    if ch:
        lines += ["", ch]
    lines += ["", " ".join(tags)]
    return "\n".join(lines).strip()


def pinned_comment(spec: dict) -> str:
    s = spec.get("series") or {}
    nxt = stories.next_episode(spec)
    if s and nxt:
        return f"Episode {nxt[0]}, {nxt[1]}, is next. What do you think happens?"
    if s:
        return "What do you think happens next?"
    return PINNED.get(spec.get("genre"), "What did you notice first?")


def metadata(spec: dict, platform: str, probe: dict, thumb: dict, slot: dict, *, inspection: dict, not_ready: str | None) -> dict:
    is_short = platform != "youtube_long"
    md = {
        "inbox_status": not_ready or "ready to publish",
        "series_label": stories.series_label(spec),
        "format": (f"{'vertical' if probe['height'] > probe['width'] else 'horizontal'} {probe['width']}x{probe['height']}, "
                   f"{probe['duration_s']:.1f} s"),
        "thumbnail": {"file": Path(thumb["path"]).name, "size": f"{thumb['size'][0]}x{thumb['size'][1]}",
                      "frame": f"{thumb['t']:.2f} s", "text": thumb["text"]},
        "recommended_slot_iso": slot["slot_iso"],
        "language": spec.get("language", "en"),
    }
    if platform.startswith("youtube"):
        md["ai_disclosure"] = {
            "setting": "YouTube Studio: 'Altered or synthetic content' = Yes (API field status.containsSyntheticMedia)",
            "recommendation": "Yes. The visuals and narration are AI-generated; YouTube requires disclosure for realistic "
                              "altered or synthetic content and FACTORY discloses by default (Assumption: conservative choice).",
            "source": "Verified: https://developers.google.com/youtube/v3/docs/videos (status.containsSyntheticMedia)"}
        md["made_for_kids"] = {"recommendation": "No",
                               "note": "Assumption: Lotus stories are written for a general teen and adult audience. The "
                                       "'made for kids' answer is the owner's legal declaration in YouTube Studio; confirm it."}
        md["paid_product_placement"] = {"recommendation": "No (answer it explicitly)",
                                        "source": "Verified: the API no longer defaults hasPaidProductPlacement to false "
                                                  "(https://developers.google.com/youtube/v3/revision_history, 2026-11-16)"}
        md["category_suggestion"] = "Film & Animation (Assumption)"
        if is_short:
            md["shorts_eligible"] = {"ok": probe["duration_s"] <= 180 and probe["height"] >= probe["width"],
                                     "rule": "Verified: up to 3 minutes, square or vertical (https://support.google.com/youtube/answer/12779649)"}
    elif platform == "instagram_reels":
        md["ai_disclosure"] = {
            "setting": "Instagram share screen: add the 'AI info' label when the video has realistic AI-generated visuals",
            "recommendation": "On (Assumption: conservative choice; the exact label name and availability vary by app version and were not verified on Meta's documentation).",
            "source": "Assumption: not verified from Meta documentation"}
        md["caption_limit"] = {"characters": LIMITS["instagram_reels"]["description"], "hashtag_cap": HASHTAG_CAP["instagram_reels"],
                               "label": "Assumption: not verified from Meta documentation"}
        md["duration_ok"] = {"ok": probe["duration_s"] <= LIMITS["instagram_reels"]["max_duration_s"],
                             "rule": "Assumption: Reels up to 3 minutes (not verified from Meta documentation)"}
    else:
        md["ai_disclosure"] = {
            "setting": "TikTok post settings: 'AI-generated content' label ON (API field post_info.is_aigc)",
            "recommendation": "On. The visuals and narration are AI-generated (Assumption: conservative choice).",
            "source": "Verified: https://developers.tiktok.com/doc/content-posting-api-reference-direct-post (is_aigc)"}
        md["made_for_kids"] = {"recommendation": "Not made for children",
                               "note": "Assumption: general teen and adult audience; the owner confirms in the TikTok app."}
        md["cover"] = (f"Choose the cover frame at {thumb['t']:.1f} s, or upload {Path(thumb['path']).name} if your app "
                       "offers image covers (Assumption: availability varies by app version).")
        md["duration_ok"] = {"ok": probe["duration_s"] <= LIMITS["tiktok"]["all_creators_duration_s"],
                             "rule": "Verified: all creators can post 3-minute videos; some 5 or 10 minutes "
                                     "(https://developers.tiktok.com/doc/content-posting-api-media-requirements)"}
    r = spec.get("research")
    if r:   # T-067: what the owner needs to check and cite (pipelines/research/delivery.py builds spec["research"])
        md["sources"] = list(spec.get("sources") or [])
        md["verification_report"] = r.get("verification_report")
        md["media_licences"] = list(r.get("media_licences") or [])
        md["contains_ai_recreations"] = bool(r.get("has_recreation"))
        md["research_candidate"] = r.get("candidate_id")
    if spec.get("dry_run") or spec.get("demo"):
        md["do_not_publish"] = "Dry run / demo package: not for publication."
    md["inspection"] = {"ok": inspection.get("ok"), "source": inspection.get("source")}
    return md


# ---------------------------------------------------------------- inspection gate
def inspection_for(con, paths: list[str], *, run_if_missing: bool = True) -> dict:
    """Latest technical-inspection verdict for the video (render's rnd_inspections), else run render.inspect read-only."""
    if gdb.table_exists(con, "rnd_inspections"):
        q = "SELECT ok, report, ts FROM rnd_inspections WHERE file IN (%s) ORDER BY id DESC LIMIT 1" % ",".join("?" * len(paths))
        r = con.execute(q, paths).fetchone()
        if r:
            rep = gdb.jload(r["report"], {})
            return {"ok": bool(r["ok"]), "failures": rep.get("failures", []), "source": f"rnd_inspections {r['ts']}"}
    if not run_if_missing:
        return {"ok": False, "failures": ["no technical inspection recorded"], "source": "none"}
    try:
        from pipelines.render.inspect import inspect as render_inspect
    except Exception as e:  # render subsystem unavailable
        return {"ok": False, "failures": [f"render inspection unavailable: {e}"], "source": "none"}
    rep = render_inspect(paths[0])
    return {"ok": bool(rep.get("ok")), "failures": rep.get("failures", []), "warnings": rep.get("warnings", [])[:5],
            "source": "pipelines.render.inspect (run read-only by growth packaging; not recorded)"}


class NotReady(RuntimeError):
    pass


# ---------------------------------------------------------------- items
def register(item_id: str, video: str | Path, story: str | Path | dict) -> dict:
    """Remember where a production's video and story are, so requests can re-package it later."""
    spec = stories.load(story)
    con = gdb.connect()
    con.execute("INSERT INTO grw_items(item_id, video_path, story_path, spec, registered) VALUES(?,?,?,?,?) "
                "ON CONFLICT(item_id) DO UPDATE SET video_path=excluded.video_path, story_path=excluded.story_path, spec=excluded.spec",
                (item_id, str(Path(video).resolve()), spec.get("_path"), json.dumps(spec), common.now()))
    con.close()
    return spec


def item(item_id: str) -> dict | None:
    con = gdb.connect()
    r = con.execute("SELECT * FROM grw_items WHERE item_id=?", (item_id,)).fetchone()
    con.close()
    if not r:
        return None
    d = dict(r)
    d["spec"] = gdb.jload(d["spec"], None)
    return d


def platforms_for(probe: dict, spec: dict | None = None) -> list[str]:
    vertical = probe["height"] >= probe["width"]
    if vertical and probe["duration_s"] <= LIMITS["youtube_shorts"]["max_duration_s"]:
        # Instagram Reels is offered for researched true stories only (spec["research"], T-067)
        return ["youtube_shorts", "tiktok"] + (["instagram_reels"] if (spec or {}).get("research") else [])
    plats = ["youtube_long"]
    if probe["duration_s"] <= LIMITS["tiktok"]["all_creators_duration_s"]:
        plats.append("tiktok")
    return plats


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ---------------------------------------------------------------- the package
def build(item_id: str, video: str | Path | None = None, story: str | Path | dict | None = None, *,
          regenerate_thumbnail: bool = False, reuse_thumbnail: bool = False, allow_not_ready: bool = False,
          inspection: dict | None = None, note: str | None = None) -> dict:
    """Package one production for every applicable platform; writes one new version. Returns {version, platforms, ...}."""
    if common.stopped():
        raise RuntimeError("emergency stop is set (control/STOP): not starting new work")
    known = item(item_id)
    if video is None or story is None:
        if not known:
            raise KeyError(f"unknown item {item_id!r}: register it with a video and a story first")
        video = video or known["video_path"]
        story = story or known["spec"] or known["story_path"]
    spec = register(item_id, video, story)
    src = Path(video).resolve()
    probe = media.probe(src)
    con = gdb.connect()
    try:
        insp = inspection or inspection_for(con, [str(src), str(Path(video))])
        version = gdb.next_version(con, item_id)
        prev = gdb.latest_packages(con, item_id).get(item_id, {})
        plats = platforms_for(probe, spec)
        tl = stories.timeline(spec)
        # media inside FACTORY_HOME/packages so the inbox may serve it (pipelines/ops/inbox.py media_roots)
        pkg_dir = common.HOME / "packages" / item_id
        sha = _sha(src)
        vid = media.place_file(src, pkg_dir / "media" / f"{sha[:16]}{src.suffix.lower()}")
        kinds = sorted({"long" if p == "youtube_long" else "cover" for p in plats})
        thumbs: dict = {}
        if reuse_thumbnail and prev:
            for p, pk in prev.items():
                k = "long" if p == "youtube_long" else "cover"
                old = pk["checks"].get("thumbnail_detail")
                if old and Path(pk.get("thumbnail_path") or "").exists():
                    thumbs[k] = old
        missing = [k for k in kinds if k not in thumbs]
        if missing:
            used = [(pk["checks"].get("thumbnail_detail") or {}).get("t") for pk in prev.values()] if regenerate_thumbnail else []
            res = thumbnails.make(vid, pkg_dir / f"v{version}", spec, missing, duration=probe["duration_s"], timeline=tl,
                                  exclude=[u for u in used if u is not None])
            for k in missing:
                thumbs[k] = {**res[k], "candidates": [{x: c[x] for x in ("t", "score", "rejected", "character", "sharpness", "mean", "motion")}
                                                      for c in res["candidates"][:6]]}
        rows, summary = [], {}
        for p in plats:
            kind = "long" if p == "youtube_long" else "cover"
            th = thumbs[kind]
            cands = title_candidates(spec, p)
            tchecks = {c: text_checks(c, spec, kind="title", limit=LIMITS[p]["title"]) for c in cands}
            good = [c for c in cands if tchecks[c]["ok"]]
            title = good[0] if good else cands[0]
            alts = good[1:5]
            tags = hashtags(spec, p)
            desc = description(spec, p, tags, duration=probe["duration_s"], tl=tl)
            pin = pinned_comment(spec)
            slot = timing.recommend(p, con, taken=timing.taken_slots(con, p, item_id))
            checks = {
                "inspection": insp,
                "title": tchecks[title],
                "alternatives": {"ok": len(alts) >= 2, "count": len(alts), "rejected": {c: v["failures"] for c, v in tchecks.items() if not v["ok"]}},
                "description": text_checks(desc, spec, kind="tiktok_caption" if p in CAPTION_PLATFORMS else "description", limit=LIMITS[p]["description"]),
                "hashtags": hashtag_checks(tags, spec, p),
                "pinned_comment": text_checks(pin, spec, kind="pinned"),
                "thumbnail": th["checks"],
                "ai_disclosure_in_description": {"ok": DISCLOSURE_TEXT in desc},
            }
            rs = spec.get("research")
            if rs:   # T-067: a researched story must ship its sources, its report and honest labels
                checks["sources_listed"] = {"ok": bool(spec.get("sources")) and "Sources:" in desc}
                checks["verification_report"] = {"ok": bool(rs.get("verification_report")) and Path(str(rs["verification_report"])).exists()}
                if rs.get("has_recreation"):
                    checks["recreation_disclosed"] = {"ok": RECREATION_TEXT in desc}
            if p == "youtube_shorts":
                checks["shorts_format"] = {"ok": probe["duration_s"] <= 180 and probe["height"] >= probe["width"],
                                           "duration_s": probe["duration_s"]}
            text_ok = all(v.get("ok", False) for k, v in checks.items() if k not in ("inspection",))
            not_ready = None
            if not insp.get("ok"):
                not_ready = "NOT READY: technical inspection failed: " + "; ".join(insp.get("failures", [])[:3])
            elif not text_ok:
                not_ready = "NOT READY: package checks failed: " + ", ".join(k for k, v in checks.items() if not v.get("ok", False))
            checks["ok"] = not not_ready
            checks["thumbnail_detail"] = {k: th.get(k) for k in ("path", "kind", "size", "t", "text", "lines", "font_px", "font", "band", "placement",
                                                                  "checks", "candidates")}
            md = metadata(spec, p, probe, th, slot, inspection=insp, not_ready=not_ready)
            md["video_sha256"] = sha
            if note:
                md["request_note"] = note
            rows.append((item_id, version, p, str(vid), th["path"], title, json.dumps(alts), desc, json.dumps(tags), pin,
                         slot["recommended_time"], slot["recommendation_basis"], json.dumps(md, default=str),
                         json.dumps(checks, default=str), common.now()))
            summary[p] = {"title": title, "ok": checks["ok"], "status": md["inbox_status"]}
        blocked = [p for p, s in summary.items() if not s["ok"]]
        if blocked and not allow_not_ready:
            common.log("growth", "package_refused", level="warning", item_id=item_id, version=version, platforms=summary)
            raise NotReady(f"{item_id}: not packaged for the inbox: " + " | ".join(summary[p]["status"] for p in blocked))
        con.execute("BEGIN IMMEDIATE")
        con.executemany("INSERT INTO grw_packages(item_id, version, platform, video_path, thumbnail_path, title, title_alternatives, "
                        "description, hashtags, pinned_comment, recommended_time, recommendation_basis, metadata, checks, created) "
                        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
        con.execute("COMMIT")
    finally:
        con.close()
    common.log("growth", "package_written", item_id=item_id, version=version, platforms=summary)
    return {"item_id": item_id, "version": version, "platforms": summary, "video_path": str(vid),
            "thumbnails": {k: v["path"] for k, v in thumbs.items()}}
