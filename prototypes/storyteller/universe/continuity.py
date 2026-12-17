"""CONTINUITY INSPECTOR: checks a schema-2 story (or an outline) against the universe database.

  python3 -m prototypes.storyteller.universe.continuity stories/lotus-city-01.json

Contradictions (errors): unknown world/outfit/character/symbol/object; a dead character speaking or on screen
outside a past/memory sequence; Lotus using an object she does not hold; an outfit change mid-episode (allowed
only at a travel transition into another world); a mystery opened twice or closed twice; a voice that differs
from the character's locked voice, af_heart on anyone but Lotus, two cast members sharing a voice.
New-viewer checks: the first time a known name or invented term is spoken, the same beat must explain it
(an apposition, "I'm X", or the story's `terms` map whose phrase must actually appear in that beat).
Variety (warnings): same storytelling mode or opening as the previous adventure.
"""
import json, re, sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3])); __package__ = "prototypes.storyteller.universe"
from .db import Universe, State, apply_event, load_rules, LOTUS_VOICE, STORYTELLER  # noqa: E402
from .schema import validate as schema_validate  # noqa: E402

STOP = {"I", "I'm", "I'll", "I've", "I'd", "OK", "Mr", "Mrs", "Ms", "Dr"}


def _past_beats(story):
    """Indices of beats inside a past/memory sequence (between into-past and out-of-past)."""
    past, inside = set(), False
    for i, b in enumerate(story["beats"]):
        t = (b.get("transition") or {}).get("type")
        if t == "into-past": inside = True
        if inside or b.get("past"): past.add(i)
        if t == "out-of-past": inside = False; past.discard(i) if not b.get("past") else None
    return past


def _explained(term, beat_text, line_text, story):
    t = re.escape(term)
    if term.startswith("the "): t = "[Tt]he " + re.escape(term[4:])
    if re.search(rf"(I'm|I am|my name is|called|named|this is)\s+{t}\b", line_text, re.I): return True
    if re.search(rf"\b{t},\s+(the|a|an|who|which|where|whose|my|our|his|her)\b", line_text): return True
    if re.search(rf"\b{t}\s+(is|was|has been|had been)\s+(a|an|the|dark|old|where)\b", line_text): return True
    phrase = (story.get("terms") or {}).get(term)
    return bool(phrase) and phrase.lower() in beat_text.lower()


def understandability(story, u, E, W):
    """First spoken mention of every name/term must be explained in the same beat."""
    gloss = u.glossary()
    known = set(load_rules("storytelling")["always_known_terms"])
    seen = set()
    for i, b in enumerate(story["beats"]):
        beat_text = " ".join(l["text"] for l in b.get("lines", []))
        for l in b.get("lines", []):
            text = l["text"]
            # DB names and lore terms (multi-word first)
            for term in sorted(gloss, key=len, reverse=True):
                if term in seen or term in known: continue
                if re.search(rf"\b{re.escape(term)}\b", text, re.I if term.startswith("the ") else 0):
                    seen.add(term)
                    if not _explained(term, beat_text, text, story):
                        E.append(f"beat {i + 1}: '{term}' is spoken for the first time without an explanation a new viewer can follow "
                                 f"(say what it is in the same beat, or add it to the story's terms map; DB gloss: {gloss[term][2]!r})")
            # other capitalised words mid-sentence: invented names the DB does not know yet
            for s in re.split(r"(?<=[.!?])\s+", text):
                for w in re.findall(r"(?<=\s)([A-Z][a-z'’]+(?:\s[A-Z][a-z'’]+)*)", " " + s.split(" ", 1)[1] if " " in s else ""):
                    if w in STOP or w in known or w in seen or any(w in g for g in gloss): continue
                    seen.add(w)
                    if not _explained(w, beat_text, text, story):
                        W.append(f"beat {i + 1}: name or term '{w}' first appears without an explanation")


def inspect(story, u=None):
    """Return (errors, warnings) for a schema-2 story or an outline."""
    u = u or Universe()
    E, W = [], []
    outline = story.get("kind") == "outline"
    E += schema_validate(story, "outline" if outline else "story_v2", story.get("id", "story"))
    if E: return E, W
    sid, order = story["id"], story["order"]
    st = u.state_at(order, exclude_story=sid)
    world = story["world"]
    if world not in u.worlds: E.append(f"unknown world '{world}' (generate it with worldgen and add it to data/worlds.json)")
    outfit = story["outfit"] if outline else story["lotus"]["outfit"]
    if outfit not in u.outfits: E.append(f"unknown Lotus outfit '{outfit}'")
    elif world in u.worlds and u.outfits[outfit]["kind"] == "world" and world not in u.outfits[outfit]["worlds"]:
        E.append(f"outfit '{outfit}' belongs to {u.outfits[outfit]['worlds']}, not {world}")

    # cast and voices
    cast = story["cast"]
    voices = {}
    for key, c in cast.items():
        cid = c.get("character", key) if isinstance(c, dict) else c
        rec = u.characters.get(cid)
        if not rec: E.append(f"cast '{key}': character '{cid}' is not in the universe DB (add it to data/characters.json with a locked voice)"); continue
        v = c.get("voice") if isinstance(c, dict) else None
        v = v or rec["voice"].get("id")
        if rec["voice"]["status"] == "locked" and v != rec["voice"]["id"]:
            E.append(f"cast '{key}': voice {v} differs from {cid}'s locked voice {rec['voice']['id']}")
        if v == LOTUS_VOICE and cid != "lotus": E.append(f"cast '{key}': af_heart is Lotus's voice only")
        if cid == "lotus" and v != LOTUS_VOICE: E.append("Lotus must use af_heart")
        if v in voices: E.append(f"cast '{key}' and '{voices[v]}' share voice {v}")
        if v: voices[v] = key
        if st.status.get(cid) == "dead" and not story.get("memory_episode"):
            W.append(f"cast '{key}': {cid} is dead at this point of the timeline; they may only appear in past or memory sequences")
    cast_ids = {k: (c.get("character", k) if isinstance(c, dict) else c) for k, c in cast.items()}

    if not outline:
        past = _past_beats(story)
        locs = set(u.all_locations()) | set(story.get("locations", {}))
        templates = load_rules("travel")["transition_templates"]
        cur_world, cur_outfit = world, outfit
        for i, b in enumerate(story["beats"]):
            tag = f"beat {i + 1}"
            tr = b.get("transition")
            if tr:
                tpl = templates.get(tr["template"])
                if not tpl: E.append(f"{tag}: unknown transition template '{tr['template']}'")
                elif tpl["type"] != tr["type"]: E.append(f"{tag}: template '{tr['template']}' is a {tpl['type']} transition, not {tr['type']}")
                if tr["type"] == "travel-in" and tr.get("world") and tr["world"] != cur_world:
                    cur_world = tr["world"]
                    if b.get("outfit"): cur_outfit = b["outfit"]
            if b.get("outfit") and b["outfit"] != cur_outfit:
                E.append(f"{tag}: Lotus's outfit changes mid-episode ({cur_outfit} -> {b['outfit']}); outfits change only at a travel transition into another world")
            for l in b["lines"]:
                who = cast_ids.get(l["who"])
                if who is None: E.append(f"{tag}: speaker '{l['who']}' is not in the cast"); continue
                if st.status.get(who) == "dead" and i not in past:
                    E.append(f"{tag}: {who} is dead (timeline before adventure {order}) but speaks outside a past or memory sequence")
            for k, s in enumerate(b["shots"]):
                stag = f"{tag} shot {k + 1}"
                if s.get("outfit") and s["outfit"] != cur_outfit: E.append(f"{stag}: outfit change mid-episode ({cur_outfit} -> {s['outfit']})")
                if s["loc"] not in locs: E.append(f"{stag}: location '{s['loc']}' is not in the universe DB or the story")
                elif s["loc"] in u.locations and u.locations[s["loc"]]["world"] not in (cur_world, "lantern-archive"):
                    W.append(f"{stag}: location '{s['loc']}' belongs to {u.locations[s['loc']]['world']}, not {cur_world}")
                for c in s.get("chars", []):
                    cid = cast_ids.get(c["id"], c["id"])
                    if cid not in u.characters: E.append(f"{stag}: character '{c['id']}' unknown")
                    elif st.status.get(cid) == "dead" and i not in past: E.append(f"{stag}: {cid} is dead but appears outside a past sequence")
                for sym in s.get("symbols", []):
                    if sym not in u.symbols: E.append(f"{stag}: unknown symbol '{sym}'")
                for o in s.get("props", []):
                    if o not in u.objects: E.append(f"{stag}: unknown object '{o}'")
                    elif s.get("lotus") != "absent" and u.objects[o]["kind"] != "painting" and st.holder.get(o) not in ("lotus", None) \
                            and st.holder.get(o) in u.characters and i not in past:
                        W.append(f"{stag}: {o} is held by {st.holder[o]}, check the scene")
            for o in b.get("lotus_uses", []):
                if o not in u.objects: E.append(f"{tag}: unknown object '{o}'")
                elif st.holder.get(o) != "lotus": E.append(f"{tag}: Lotus uses {o}, but she no longer has it (holder: {st.holder.get(o)})")
                elif st.object_status.get(o) == "destroyed": E.append(f"{tag}: {o} was destroyed")
        understandability(story, u, E, W)
        # speakers who are 'on screen' should be in a shot of their beat
        for i, b in enumerate(story["beats"]):
            shown = {c["id"] for s in b["shots"] for c in s.get("chars", [])}
            for l in b["lines"]:
                if l["who"] != "lotus" and not l.get("vo") and l["who"] not in shown:
                    W.append(f"beat {i + 1}: {l['who']} speaks on screen but is in none of the beat's shots (mark the line vo: true or add them)")

    # consequences: replay this story's events on top of the canon before it
    sim, probs = u.copy(), []
    st2 = sim.state_at(order, exclude_story=sid)
    for e in story.get("continuity", {}).get("events", []):
        apply_event(st2, {**e, "story": sid}, sim, probs)
    E += probs

    # variety against the previous adventure
    prev = [s for s in st.stories if s in u.stories and u.stories[s]["order"] < order]
    if prev:
        p = u.stories[prev[-1]]
        if p["mode"] == story["mode"]: W.append(f"same storytelling mode ({story['mode']}) as the previous adventure {p['id']}")
        if p["opening"] == story["opening"]: W.append(f"same opening ({story['opening']}) as the previous adventure {p['id']}")
    return E, W


def main(argv):
    bad = 0
    for a in argv:
        p = Path(a); p = p if p.exists() else STORYTELLER / a
        E, W = inspect(json.loads(p.read_text()))
        print(f"{p.name}: {'FAIL' if E else 'ok'}")
        for e in E: print("   ERROR", e)
        for w in W: print("   warn ", w)
        bad += bool(E)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
