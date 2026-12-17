"""Lotus universe database: JSON files in universe/data/ plus a small API. Standard library only.

  python3 -m prototypes.storyteller.universe.db validate          # schema + references + timeline replay
  python3 -m prototypes.storyteller.universe.db state --at 4       # canon state before Lotus's 4th adventure
  python3 -m prototypes.storyteller.universe.db apply stories/lotus-city-01.json [--dry-run]
  python3 -m prototypes.storyteller.universe.db voices             # locked and reserved voices

The timeline is the single record of consequences: each event belongs to a story and has an `order`
(Lotus's own sequence of adventures). State at any point is a replay of the events before it, so a
character who died in adventure 7 can still speak in adventure 5, or in a memory sequence later.
"""
import json, sys, copy
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3])); __package__ = "prototypes.storyteller.universe"
from .schema import validate as schema_validate  # noqa: E402

HERE = Path(__file__).parent
DATA = HERE / "data"
RULES = HERE / "rules"
STORYTELLER = HERE.parent
DICTS = {"worlds": "world", "characters": "character", "locations": "location", "objects": "object", "mysteries": "mystery",
         "symbols": "symbol", "outfits": "outfit", "stories": "story_record", "hooks": "hook"}
LISTS = {"timeline": "event", "relationships": "relationship"}
LOTUS_VOICE = "af_heart"


def load_rules(name):
    return json.loads((RULES / f"{name}.json").read_text())


class State:
    """Canon at one point of Lotus's timeline."""
    def __init__(self, u):
        self.status = {c: v.get("origin_status", "alive") for c, v in u.characters.items()}
        self.introduced = {"lotus"}
        self.holder = {o: v.get("origin_holder", v["holder"]) for o, v in u.objects.items()}
        self.object_status = {o: "intact" for o in u.objects}
        self.mystery = {}          # id -> "open" | "closed"
        self.visited = set()
        self.symbols_seen = set()
        self.embers = 0
        self.stories = []          # story ids in order
        self.last = {}             # story id -> {"mode", "opening", "outfit"}

    def inventory(self, who="lotus"):
        return sorted(o for o, h in self.holder.items() if h == who and self.object_status[o] != "destroyed")

    def as_dict(self):
        return {"characters": self.status, "introduced": sorted(self.introduced), "lotus_inventory": self.inventory(),
                "open_mysteries": sorted(k for k, v in self.mystery.items() if v == "open"),
                "closed_mysteries": sorted(k for k, v in self.mystery.items() if v == "closed"),
                "worlds_visited": sorted(self.visited), "embers": self.embers, "stories": self.stories}


def apply_event(st, e, u, problems):
    """Apply one event to the state, appending contradictions to problems."""
    t = e["type"]; tag = f"{e.get('story', '?')}: {t}"
    def need(coll, key):
        ok = e.get(key) in getattr(u, coll)
        if not ok: problems.append(f"{tag}: unknown {key} '{e.get(key)}' (add it to data/{coll}.json)")
        return ok
    if t == "world_visited":
        if need("worlds", "world"): st.visited.add(e["world"])
    elif t == "outfit_worn":
        need("outfits", "outfit")
    elif t == "character_introduced":
        if need("characters", "character"):
            st.introduced.add(e["character"])
    elif t == "character_died":
        if need("characters", "character"):
            if st.status[e["character"]] == "dead": problems.append(f"{tag}: {e['character']} is already dead")
            st.status[e["character"]] = "dead"
    elif t == "character_status":
        if need("characters", "character"):
            if st.status[e["character"]] == "dead" and e.get("status") != "dead" and not e.get("resurrection"):
                problems.append(f"{tag}: {e['character']} is dead; changing status needs resurrection: true")
            st.status[e["character"]] = e.get("status", "alive")
    elif t in ("object_gained", "object_given"):
        if need("objects", "object"):
            o = e["object"]
            if st.object_status[o] == "destroyed": problems.append(f"{tag}: {o} was destroyed")
            if t == "object_gained" and e.get("by", "lotus") == "lotus" and not e.get("given_freely", True):
                problems.append(f"{tag}: a taken object cannot cross worlds (travel rule): mark given_freely or keep it in its world")
            prev = st.holder[o]; by = e.get("by")
            if by and prev != by and prev in u.characters and prev != e.get("to"):
                problems.append(f"{tag}: {by} gives {o}, but {prev} holds it")
            st.holder[o] = e.get("to", "lotus") if t == "object_given" else e.get("by", "lotus")
    elif t in ("object_lost", "object_destroyed"):
        if need("objects", "object"):
            o = e["object"]
            if st.object_status[o] == "destroyed": problems.append(f"{tag}: {o} was already destroyed")
            if u.objects[o].get("permanent") and t == "object_destroyed": problems.append(f"{tag}: {o} is permanent canon and cannot be destroyed")
            st.holder[o] = e.get("where"); st.object_status[o] = "destroyed" if t == "object_destroyed" else "lost"
    elif t == "mystery_opened":
        if need("mysteries", "mystery"):
            m = e["mystery"]
            if m in st.mystery: problems.append(f"{tag}: mystery '{m}' was already opened")
            st.mystery[m] = "open"
    elif t == "mystery_closed":
        if need("mysteries", "mystery"):
            m = e["mystery"]
            if st.mystery.get(m) == "closed": problems.append(f"{tag}: mystery '{m}' closed twice")
            elif m not in st.mystery: problems.append(f"{tag}: mystery '{m}' closed but never opened")
            st.mystery[m] = "closed"
    elif t == "clue_found":
        if need("mysteries", "mystery") and st.mystery.get(e["mystery"]) == "closed":
            problems.append(f"{tag}: clue for closed mystery '{e['mystery']}'")
    elif t == "relationship_changed":
        for k in ("a", "b"):
            if e.get(k) not in u.characters: problems.append(f"{tag}: unknown character '{e.get(k)}'")
    elif t == "symbol_seen":
        if need("symbols", "symbol"): st.symbols_seen.add(e["symbol"])
    elif t == "ember_collected":
        st.embers += 1


class Universe:
    def __init__(self, root=DATA):
        self.root = Path(root)
        for name in list(DICTS) + list(LISTS):
            p = self.root / f"{name}.json"
            setattr(self, name, json.loads(p.read_text()) if p.exists() else ({} if name in DICTS else []))

    # ---------- queries ----------
    def events(self, before=None, exclude_story=None):
        ev = [e for e in self.timeline if (before is None or e["order"] < before) and e["story"] != exclude_story]
        return sorted(ev, key=lambda e: (e["order"], self.timeline.index(e)))

    def state_at(self, order=None, exclude_story=None, problems=None):
        """Replay the timeline up to (not including) `order`."""
        st = State(self); probs = [] if problems is None else problems
        seen = []
        for e in self.events(order, exclude_story):
            if e["story"] not in seen:
                seen.append(e["story"]); st.stories.append(e["story"])
            apply_event(st, e, self, probs)
        for sid in st.stories:
            r = self.stories.get(sid)
            if r: st.last[sid] = {"mode": r["mode"], "opening": r["opening"], "outfit": r["outfit"]}
        return st

    def world_locations(self, world):
        out = {k: v["prompt"] for k, v in self.locations.items() if v["world"] == world}
        out.update(self.worlds.get(world, {}).get("plates", {}))
        return out

    def all_locations(self):
        out = {k: v["prompt"] for k, v in self.locations.items()}
        for w in self.worlds.values(): out.update(w.get("plates", {}))
        return out

    def voices(self):
        return {c["voice"]["id"]: (cid, c["voice"]["status"]) for cid, c in self.characters.items() if c["voice"].get("id")}

    def free_voices(self):
        from .schema import SCHEMA
        used = set(self.voices())
        return [v for v in SCHEMA["$defs"]["voiceId"]["enum"] if v not in used and v != LOTUS_VOICE]

    def glossary(self):
        """Spoken names and terms a new viewer may not know -> (kind, id, explanation)."""
        g = {}
        for coll in ("characters", "worlds", "locations", "objects", "symbols", "mysteries"):
            for k, v in getattr(self, coll).items():
                name = v.get("name")
                if coll == "symbols" and not v.get("spoken_name_allowed"): continue
                if coll == "mysteries": continue
                if name and name[0].isupper(): g[name] = (coll, k, v.get("explain"))
        for term, ex in (("the Hush", "something that erases stories nobody tells any more"), ("Stillhouse", "her tower of ember jars"),
                         ("Lantern Archive", "the endless library between worlds"), ("Halloway", "a small town that forgot its names")):
            g.setdefault(term, ("lore", term, ex))
        return g

    # ---------- validation ----------
    def validate(self):
        P = []
        for name, sch in DICTS.items():
            for k, v in getattr(self, name).items():
                if v.get("id") != k: P.append(f"{name}.{k}: id '{v.get('id')}' does not match its key")
                P += schema_validate(v, sch, f"{name}.{k}")
        for name, sch in LISTS.items():
            ids = [x.get("id") for x in getattr(self, name)]
            if len(ids) != len(set(ids)): P.append(f"{name}: duplicate ids")
            for i, v in enumerate(getattr(self, name)): P += schema_validate(v, sch, f"{name}[{i}]")
        W, C = self.worlds, self.characters
        for k, v in C.items():
            if v["world"] not in W: P.append(f"characters.{k}: unknown world {v['world']}")
        # voices: af_heart is Lotus's alone; no two characters share a voice; recurring speaking characters are locked
        by_voice = {}
        for k, v in C.items():
            vid = v["voice"].get("id")
            if vid: by_voice.setdefault(vid, []).append(k)
            if vid == LOTUS_VOICE and k != "lotus": P.append(f"characters.{k}: af_heart is Lotus's voice and no other character may use it")
        if C.get("lotus", {}).get("voice", {}).get("id") != LOTUS_VOICE: P.append("characters.lotus: voice must be af_heart (locked canon)")
        for vid, who in by_voice.items():
            if len(who) > 1: P.append(f"voice {vid} used by {who}: voices are unique per character")
        for k, v in self.locations.items():
            if v["world"] not in W: P.append(f"locations.{k}: unknown world {v['world']}")
        for k, v in self.objects.items():
            h = v["holder"]
            if h is not None and h not in C and h not in self.locations: P.append(f"objects.{k}: holder '{h}' is neither a character nor a location")
        for k, v in W.items():
            if v["lotus"]["outfit"] not in self.outfits: P.append(f"worlds.{k}: unknown outfit {v['lotus']['outfit']}")
        for k, v in self.outfits.items():
            for w in v["worlds"]:
                if w not in W: P.append(f"outfits.{k}: unknown world {w}")
        for r in self.relationships:
            for e in ("a", "b"):
                if r[e] not in C: P.append(f"relationships.{r['id']}: unknown character {r[e]}")
        for k, v in self.stories.items():
            if v["outfit"] not in self.outfits: P.append(f"stories.{k}: unknown outfit {v['outfit']}")
        for k, v in self.hooks.items():
            for c in v["characters"]:
                if c not in C: P.append(f"hooks.{k}: unknown character {c}")
            for m in v["mysteries"]:
                if m not in self.mysteries: P.append(f"hooks.{k}: unknown mystery {m}")
        for e in self.timeline:
            if e["story"] not in self.stories: P.append(f"timeline {e['id']}: unknown story {e['story']}")
            elif self.stories[e["story"]]["order"] != e["order"]: P.append(f"timeline {e['id']}: order {e['order']} differs from its story's order")
        # replay the whole timeline: contradictions inside the canon itself
        st = self.state_at(problems=P)
        for m, v in self.mysteries.items():
            if m in st.mystery and st.mystery[m] != v["status"]:
                P.append(f"mysteries.{m}: record says {v['status']}, timeline says {st.mystery[m]}")
            if m not in st.mystery and v["opened_in"] in {e["story"] for e in self.timeline}:
                P.append(f"mysteries.{m}: opened_in {v['opened_in']} but no mystery_opened event")
        for c, v in C.items():
            if v["status"] in ("dead", "missing") and st.status[c] != v["status"]:
                P.append(f"characters.{c}: record says {v['status']} but no timeline event makes it so")
            if st.status[c] == "dead" and v["status"] != "dead": P.append(f"characters.{c}: timeline says dead, record says {v['status']}")
        return P

    # ---------- writing ----------
    def apply_story(self, story, status=None):
        """Replace the timeline events of story['id'] with its continuity events, and register the story."""
        sid, order = story["id"], story["order"]
        self.timeline = [e for e in self.timeline if e["story"] != sid]
        for i, e in enumerate(story.get("continuity", {}).get("events", [])):
            self.timeline.append({"id": f"{sid}#{i + 1}", "order": order, "story": sid, **e})
        rec = self.stories.get(sid, {})
        self.stories[sid] = {"id": sid, "title": story["title"], "order": order, "world": story["world"], "mode": story["mode"],
                             "opening": story["opening"], "status": status or rec.get("status", "written"),
                             "file": rec.get("file", f"stories/{sid}.json"),
                             "outfit": story.get("lotus", {}).get("outfit") or story.get("outfit")}
        return self

    def save(self, root=None):
        root = Path(root or self.root); root.mkdir(parents=True, exist_ok=True)
        for name in list(DICTS) + list(LISTS):
            (root / f"{name}.json").write_text(json.dumps(getattr(self, name), indent=1, ensure_ascii=False) + "\n")

    def copy(self):
        return copy.deepcopy(self)


def main(argv):
    u = Universe()
    cmd = argv[0] if argv else "validate"
    if cmd == "validate":
        P = u.validate()
        for p in P: print("ERROR", p)
        print(f"universe: {len(u.worlds)} worlds, {len(u.characters)} characters, {len(u.locations)} locations, {len(u.objects)} objects, "
              f"{len(u.mysteries)} mysteries, {len(u.timeline)} events, {len(u.outfits)} outfits: {'ok' if not P else f'{len(P)} problems'}")
        return 1 if P else 0
    if cmd == "state":
        at = float(argv[argv.index("--at") + 1]) if "--at" in argv else None
        print(json.dumps(u.state_at(at).as_dict(), indent=1)); return 0
    if cmd == "voices":
        for v, (c, s) in sorted(u.voices().items()): print(f"{v:<12} {s:<9} {c}")
        print("free:", " ".join(u.free_voices())); return 0
    if cmd == "apply":
        path = Path(argv[1]); story = json.loads((path if path.exists() else STORYTELLER / path).read_text())
        u.apply_story(story)
        P = u.validate()
        for p in P: print("ERROR", p)
        if P: return 1
        if "--dry-run" not in argv: u.save(); print(f"applied {story['id']}: {len(story.get('continuity', {}).get('events', []))} events")
        else: print("dry run ok")
        return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
