"""WORLD ARCHITECT: deterministic procedural world generator (no model calls).

  python3 -m prototypes.storyteller.universe.worldgen --seed 7 --genre dark-fantasy          # world bible (JSON) to stdout
  python3 -m prototypes.storyteller.universe.worldgen --seed 7 --genre scifi --brief         # one-paragraph summary
  python3 -m prototypes.storyteller.universe.worldgen --seed 7 --genre horror --out w.json   # write a file
  python3 -m prototypes.storyteller.universe.worldgen --seed 7 --genre horror --save         # add to data/worlds.json as 'proposed'

Same seed and genre -> same world, byte for byte. Components come from tables.py; constraint rules keep them coherent:
geography sets the climate and terrain; technology must fit the geography and the genre; architecture must fit
technology, terrain and climate; weather must fit the climate (and technology, for smog or neon); creatures must fit
their habitat; light sources follow technology (fire never lights an underwater world); clothing follows climate and
era; conflicts need their preconditions (a succession needs a crown, the last well needs a desert). Every world is
re-checked by check_coherence() and validated against the world schema before it is returned.
"""
import argparse, hashlib, json, random, re, sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3])); __package__ = "prototypes.storyteller.universe"
from . import tables as T  # noqa: E402
from .schema import validate  # noqa: E402

FIRE = {"torches", "fire pits", "oil lamps", "candles", "oil street lamps", "lanterns", "gaslight"}
MAGIC_N = {m: i for i, m in enumerate(T.MAGIC)}


def rng_for(seed, genre):
    return random.Random(int(hashlib.sha256(f"lotus-worldgen:{seed}:{genre}".encode()).hexdigest()[:16], 16))


def fits(e, tech, magic, geo):
    """Does a table entry fit this world? Every key it carries is a constraint."""
    if "tech" in e and not e["tech"][0] <= tech <= e["tech"][1]: return False
    if "tech_min" in e and tech < e["tech_min"]: return False
    if "tech_max" in e and tech > e["tech_max"]: return False
    if "magic" in e and not e["magic"][0] <= magic <= e["magic"][1]: return False
    if "magic_min" in e and magic < e["magic_min"]: return False
    if "needs" in e and not any(all((tech >= n.get("tech_min", 0)) and (magic >= n.get("magic_min", 0)) for _ in [0]) for n in e["needs"]): return False
    if geo is not None:
        if "climates" in e and geo["climate"] not in e["climates"]: return False
        if "terrain" in e and not set(e["terrain"]) & set(geo["terrain"]): return False
    return True


def arch_fits(a, tech, magic, geo):
    """Architecture is stricter than other tables: climate AND terrain must both fit where both are given."""
    if not fits({k: v for k, v in a.items() if k not in ("climates", "terrain")}, tech, magic, None): return False
    if "climates" in a and geo["climate"] not in a["climates"]: return False
    if "terrain" in a and not set(a["terrain"]) & set(geo["terrain"]): return False
    return True


def weather_fits(wid, tech, geo):
    w = T.WEATHER[wid]
    return geo["climate"] in w["climates"] and tech >= w.get("tech_min", 0)


def wpick(rng, items, weight):
    tot = sum(weight(x) for x in items); r = rng.random() * tot
    for x in items:
        r -= weight(x)
        if r <= 0: return x
    return items[-1]


def slug(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def make_name(rng, phon, syl=(2, 2), taken=()):
    P = T.PHONOLOGY[phon]
    for _ in range(200):
        n = "".join(rng.choice(P["on"]) + rng.choice(P["nu"]) + (rng.choice(P["co"]) if k == syl[1] - 1 or rng.random() < 0.3 else "")
                    for k in range(rng.randint(*syl)))
        n = n.capitalize()
        if re.search(r"[aeiouy]{3}|([^aeiouy])\1|[^aeiouy]{3}", n.lower()) or n.lower() in T.COMMON_WORDS: continue
        if 4 <= len(n) <= 9 and n.lower() not in T.BLOCKLIST and n not in taken and not any(b in n.lower() for b in ("lotus", "hush")):
            return n
    return "Unnamed"


def place_name(rng, phon, taken=()):
    for _ in range(100):
        n = (rng.choice(T.PLACE_PARTS[0]) + rng.choice(T.PLACE_PARTS[1])).capitalize() if rng.random() < 0.45 else make_name(rng, phon, (2, 3), taken)
        if n.lower() not in T.BLOCKLIST and n not in taken: return n
    return make_name(rng, phon, (2, 3), taken)


def combos(genre):
    G = T.GENRES[genre]
    out = []
    for geo in T.GEOGRAPHY:
        for tech in range(max(G["tech"][0], geo["tech"][0]), min(G["tech"][1], geo["tech"][1]) + 1):
            for magic in range(G["magic"][0], G["magic"][1] + 1):
                if "needs" in geo and not any(tech >= n.get("tech_min", 0) and magic >= n.get("magic_min", 0) for n in geo["needs"]): continue
                if not any(arch_fits(a, tech, magic, geo) for a in T.ARCHITECTURE): continue
                if not any(weather_fits(w, tech, geo) for w in geo["weather"]): continue
                if not any(fits(s, tech, magic, geo) for s in T.SUPERNATURAL): continue
                out.append((geo, tech, magic))
    return out


def generate(seed, genre, universe=None):
    genre = T.GENRE_ALIASES.get(genre, genre)
    if genre not in T.GENRES: raise SystemExit(f"unknown genre {genre}; use one of {sorted(T.GENRES)}")
    rng = rng_for(seed, genre); G = T.GENRES[genre]
    C = combos(genre)
    geo = wpick(rng, sorted({id(c[0]): c[0] for c in C}.values(), key=lambda g: g["id"]), lambda g: 3 if genre in g["genres"] else 1)
    tech, magic = rng.choice([(t, m) for g, t, m in C if g is geo])
    weathers = [w for w in geo["weather"] if weather_fits(w, tech, geo)]
    weather = rng.choice(weathers); W = T.WEATHER[weather]
    tod = W.get("tod") or wpick(rng, sorted(G["tod"]), lambda k: G["tod"][k])
    if geo["climate"] in ("subterranean", "underwater") and tod in ("day", "golden-hour", "dawn"): tod = "night"
    arch = wpick(rng, [a for a in T.ARCHITECTURE if arch_fits(a, tech, magic, geo)], lambda a: 2 if a["tech"][1] - a["tech"][0] <= 3 else 1)
    govs = [g for g in T.GOVERNANCE if fits(g, tech, magic, None) and (g["id"] != "crew-council" or geo["climate"] == "artificial")]
    gov = rng.choice(govs)
    econs = [e for e in T.ECONOMY if fits(e, tech, magic, geo)]
    economy = rng.sample(econs, min(2, len(econs)))
    values = rng.sample(sorted(T.CULTURE_VALUES), 2)
    phon = rng.choice(sorted(T.PHONOLOGY))
    taken = set()
    if universe: taken |= {w["name"] for w in universe.worlds.values()} | {c["name"] for c in universe.characters.values()}
    name = place_name(rng, phon, taken); taken.add(name)
    people = name.rstrip("aeiouy") + rng.choice(["folk", "ians", "i", "ese", "en"]) if rng.random() < 0.6 else f"the people of {name}"
    if people[0].islower() is False and not people.startswith("the "): people = people.capitalize()
    sups = [s for s in T.SUPERNATURAL if fits(s, tech, magic, geo) and gov["id"] in s.get("governance", [gov["id"]]) and weather in s.get("weather", [weather])]
    sup = wpick(rng, sups, lambda s: 3 if genre in s["genres"] else 1)
    creatures_ok = [c for c in T.CREATURES if fits(c, tech, magic, geo)]
    creatures = rng.sample(creatures_ok, min(len(creatures_ok), rng.choice([2, 2, 3])))
    creatures = [{"name": c["name"], "kind": c["kind"], "role": rng.choice(c["roles"]), "habitat": geo["terrain"][0], "look": c["look"], "sound": c["sound"]} for c in creatures]
    lights = list(T.LIGHT_BY_TECH[tech])
    if geo["climate"] == "underwater": lights = [l for l in lights if l not in FIRE]
    if magic >= 2: lights.append(T.LIGHT_EXTRA["magic"][rng.randrange(2)])
    lights += T.LIGHT_EXTRA.get(geo["climate"], [])
    if not lights: lights = ["bioluminescence"]
    lights = list(dict.fromkeys(lights))
    body = gov["body"]
    landmark = rng.choice(geo["landmarks"]); landmark2 = rng.choice([l for l in geo["landmarks"] if l != landmark])
    lm_short = "the " + re.sub(r"^(a|an|the) ", "", arch["landmark"]).split(",")[0]
    if arch["id"] in ("tent-city", "chained-platforms"): lm_short = re.sub(r"^(a|an) ", "the ", landmark)
    anomaly = sup["anomaly"].format(world=name, landmark=landmark.replace("a ", "the ", 1), people=people, weather_word={"rain": "raining", "storm": "storming", "snow": "snowing"}.get(weather, "raining"))
    conf_ok = []
    for c in T.CONFLICTS:
        if "governance" in c and gov["id"] not in c["governance"]: continue
        if "economy" in c and not {e["id"] for e in economy} & set(c["economy"]): continue
        if "creature_role" in c and not any(cr["role"] in c["creature_role"] for cr in creatures): continue
        if not fits({k: v for k, v in c.items() if k in ("tech_min", "climates", "terrain")}, tech, magic, geo): continue
        conf_ok.append(c)
    main_c, minor_c = rng.sample(conf_ok, 2)
    cre = next((cr for cr in creatures if cr["role"] in ("sacred", "predator", "neighbour", "danger", "guardian")), creatures[0] if creatures else {"name": "beasts"})
    def fmt_conf(c):
        return {"name": c["name"], "sides": [s.format(body=body, creature=cre["name"]) for s in c["sides"]], "stakes": c["stakes"]}
    conflicts = [fmt_conf(main_c), fmt_conf(minor_c)]
    # history
    scale = {0: 2000, 1: 1500, 2: 900, 3: 700, 4: 400, 5: 250, 6: 150, 7: 300}[tech]
    years = rng.randrange(scale // 2, scale) // 10 * 10; years2 = rng.randrange(max(20, years // 6), max(30, years // 2)) // 10 * 10
    founder = make_name(rng, phon, (2, 2), taken); taken.add(founder)
    fmt = dict(world=name, people=people, geo_short=geo["prompt"].split(",")[0], years=years, years2=years2, body=body, founder=founder,
               reason=rng.choice(T.HISTORY["reasons"]), landmark_short=lm_short.replace("the ", "", 1), economy=economy[0]["what"], body_cap=body[0].upper() + body[1:])
    fmt["founder_deed"] = rng.choice(T.HISTORY["founder_deeds"]).format(**fmt)
    events = {"anomaly": f"the day {anomaly}", "conflict": f"{conflicts[0]['name']}"}
    history = [{"era": "the founding", "years_ago": years, "event": rng.choice(T.HISTORY["founding"]).format(**fmt)},
               {"era": "the long peace", "years_ago": years - years2 - 10 if years - years2 > 20 else None, "event": rng.choice(T.HISTORY["golden"]).format(**fmt)},
               {"era": "the turning", "years_ago": years2, "event": rng.choice(T.HISTORY["catastrophe"]).format(**fmt, event=rng.choice([f"the first sign that {anomaly}", f"the beginning of {conflicts[0]['name']}"]))},
               {"era": "now", "years_ago": 0, "event": f"{anomaly[0].upper() + anomaly[1:]}. {conflicts[0]['name'][0].upper() + conflicts[0]['name'][1:]} is coming to a head."}]
    hid = rng.choice([h for h in T.HIDDEN if not h.get("needs_natural") or sup.get("natural")])
    hfmt = dict(landmark_cap=lm_short[0].upper() + lm_short[1:], landmark_short=lm_short, body=body, body_cap=body[0].upper() + body[1:], years=years,
                creature=cre["name"], people=people, anomaly=anomaly, world=name, geo_landmark=re.sub(r"^(a|an) ", "the ", landmark))
    hidden = [{"secret": hid["secret"].format(**hfmt), "clues": [c.format(**hfmt) for c in hid["clues"]]}]
    # clothing, palette, lighting
    mats = T.CLOTHING_BY_CLIMATE[geo["climate"]]
    if geo["climate"] == "underwater" and tech < 6: mats = [m for m in mats if m != "sealed suits"]
    vcol = [T.CULTURE_VALUES[v]["colour"] for v in values]
    main_light = lights[0]
    palette = [T.TOD[tod][1], geo["colours"][1], geo["colours"][0], T.LIGHT_COLOUR.get(main_light, "#e0a050"), vcol[0]]
    lighting = {"key": f"{T.TOD[tod][0]}; {W['light']}" if geo["climate"] not in ("subterranean", "underwater") else f"no sun: {W['light']}, lit by {', '.join(lights[:2])}",
                "practicals": lights[:3], "time_of_day": tod, "mood": {"horror": "dread", "mystery": "curiosity", "emotional": "tenderness", "scifi": "wonder and unease",
                "dark-fantasy": "beauty before danger", "myth-history": "awe", "philosophical": "stillness", "comedy-adventure": "bright mischief", "series": "suspense"}[genre]}
    # people of the world (archetypes) with drawn prompts and free voices
    free = universe.free_voices() if universe else [v for v in ["af_bella", "af_nova", "af_sarah", "am_adam", "am_eric", "am_liam", "bf_alice", "bf_emma", "bm_daniel", "bm_fable", "bm_lewis"]]
    archetypes, used_v = [], set()
    jobs = [e["job"] for e in economy]
    for k, R in enumerate(T.ROLE_TEMPLATES):
        sex = rng.choice(["f", "m"])
        pool = [v for v in free if v[1] == sex and v not in used_v] or [v for v in free if v not in used_v]
        voice = rng.choice(pool) if pool else None; used_v.add(voice)
        hair = rng.choice(T.HAIR); eyes = rng.choice(T.EYES)
        if hair == "black hair" and eyes == "green eyes": eyes = "grey eyes"   # never confusable with Lotus
        cname = make_name(rng, phon, (1, 2), taken); taken.add(cname)
        servant = body.replace("the ", "a servant of the ") if gov["id"] in ("steward", "crown", "empire") else body.replace("the ", "a member of the ")
        occupation = [jobs[0], servant, jobs[-1], "elder"][k]
        age = {"the elder who remembers": "old", "the keeper of the secret": "middle-aged"}.get(R["role"], rng.choice(["young adult", "adult"]))
        tag = {"f": "1girl", "m": "1boy"}[sex]
        look = f"{age} {('official of ' + body) if k == 1 else occupation}, {hair}, {eyes}, {T.SILHOUETTE_BY_TECH[tech].split(',')[0]} in {rng.choice(mats)}"
        archetypes.append({"role": R["role"], "name": cname, "occupation": occupation, "want": R["want"].format(world=name, conflict=conflicts[0]["name"]),
                           "fear": R["fear"], "speech": R["speech"], "look": look, "voice_suggestion": voice,
                           "prompt": f"{tag}, solo, original, {'mature' if age != 'young adult' else 'adult'}, {hair}, {eyes}, {T.SILHOUETTE_BY_TECH[tech].split(',')[0]}, {rng.choice(mats)}"})
    # plates for the image pipeline (no humans; compile.py adds framing tags)
    plates = {
        f"{slug(name)}-establishing": f"{geo['prompt']}, {landmark}, {arch['prompt']}, {W['prompt']}, {T.TOD[tod][0].split(',')[0]}",
        f"{slug(name)}-street": f"{arch['prompt']}, {', '.join(lights[:2])}, {W['prompt']}, {' '.join(geo['terrain'][:1])} town",
        f"{slug(name)}-interior": f"interior of {arch['style'].split(',')[0]}, {', '.join(arch['materials'])}, {T.CULTURE_VALUES[values[0]]['art']}, {lights[0]}",
        f"{slug(name)}-wilds": f"{geo['prompt']}, {landmark2}, {W['prompt']}",
        f"{slug(name)}-secret": f"hidden place beneath {lm_short.replace('the ', '', 1)}, {arch['materials'][0]}, darkness, one faint light, dust",
        f"{slug(name)}-relic": f"close-up of an old object on a worn surface, {T.CULTURE_VALUES[values[0]]['art']}, {lights[0]}, dust, depth of field",
    }
    sfx_lib = sorted({*W.get("sfx", []), *(["bell"] if values[0] in ("music", "remembrance") or gov["id"] == "temple" else []),
                      *(["buzz", "static"] if tech >= 5 else []), *(["tick"] if tech in (3, 4) else []), "sting"})
    soundscape = {"bed_tags": list(dict.fromkeys(geo["bed"] + W["bed"] + arch.get("bed", []))), "sfx_tags": [c["sound"] for c in creatures if c["sound"] != "none"] + [f"{values[0]} ritual"],
                  "library": {"bed": list(dict.fromkeys(geo["lib"] + W["lib"]))[:2], "sfx": sfx_lib}, "silence": "before the turn, the bed drops out entirely"}
    outfit, why = choose_outfit(geo, tech, genre, gov, universe)
    arrival = wpick(rng, ["threshold-door", "page-turn", "mirror-step", "ember-trail", "fracture", "symbol-gate"],
                    lambda t: {"fracture": 3 if genre in ("horror", "scifi") else 1, "page-turn": 3 if genre in ("myth-history", "emotional") else 1}.get(t, 2))
    departure = rng.choice(["lantern-gutter", "door-closes", "page-close"])
    modes = [m for m, d in __import__("json").loads((Path(__file__).parent / "rules/storytelling.json").read_text())["modes"].items() if genre in d["fits"]] or ["A", "B", "E"]
    openings = ["new-doorway", "mid-adventure", "stranger-speaks", "relic-first", "aftermath", "in-the-past"]
    seeds = []
    for k in range(3):
        a = archetypes[k]
        m = modes[(k + rng.randrange(len(modes))) % len(modes)]
        seeds.append({"mode": m, "opening": openings[(k * 2 + rng.randrange(6)) % 6],
                      "premise": [f"{a['name']}, {a['occupation']}, asks Lotus the question nobody in {name} is allowed to ask: why {anomaly}.",
                                  f"{a['name']} is the last person who knows the truth about {lm_short}, and wants Lotus to carry it away before {conflicts[0]['name']} ends it.",
                                  f"Lotus arrives in the middle of {conflicts[1]['name']}; {a['name']} hides her, and pays for it."][k]})
    world = {
        "id": slug(name), "name": name, "status": "generated", "origin": "worldgen", "kind": "world", "genre": genre, "seed": seed,
        "summary": f"{name}: {arch['style']} in {geo['prompt'].split(',')[0]}. {T.TECH[tech].replace('-', ' ').capitalize()} technology, {T.MAGIC[magic]} magic. {anomaly[0].upper() + anomaly[1:]}.",
        "explain": f"{'a city' if 'urban' in geo['terrain'] or tech >= 5 else 'a land'} among {geo['prompt'].split(',')[0]}",
        "geography": {"terrain": ", ".join(geo["terrain"]), "climate": geo["climate"], "water": geo["water"], "scale": rng.choice(["one city and its hinterland", "a scatter of towns", "a single great settlement", "a small country"]), "landmarks": [landmark, landmark2]},
        "architecture": {"style": arch["style"], "materials": arch["materials"], "landmark": arch["landmark"]},
        "civilization": {"people": people, "governance": f"{body}: {gov['what']}", "population": rng.choice(["a few thousand", "tens of thousands", "about a hundred thousand", "several hundred thousand"]),
                         "economy": "; ".join(e["what"] for e in economy)},
        "culture": {"values": values, "rituals": [T.CULTURE_VALUES[v]["ritual"] for v in values], "taboos": [T.CULTURE_VALUES[v]["taboo"] for v in values],
                    "arts": [T.CULTURE_VALUES[v]["art"] for v in values], "language": f"{phon} sounds ({', '.join(T.PHONOLOGY[phon]['on'][:3])}...)"},
        "technology": {"level": tech, "level_name": T.TECH[tech], "notable": [e["what"] for e in economy], "light_sources": lights},
        "clothing": {"materials": mats, "silhouette": T.SILHOUETTE_BY_TECH[tech], "palette": [vcol[0], geo["colours"][1]], "accessories": [f"tools of the {jobs[0]}", T.CULTURE_VALUES[values[1]]["art"]]},
        "weather": {"pattern": weather.replace("-", " "), "sky": W["sky"], "seasons": "none" if geo["climate"] in ("artificial", "subterranean") else "yes"},
        "history": history,
        "lighting": lighting,
        "atmosphere": {"particles": W["particles"] or ["dust motes"], "air": geo["water"], "mood_words": [lighting["mood"], weather.replace("-", " "), T.TECH[tech].split("-")[0]]},
        "soundscape": soundscape,
        "supernatural": {"magic_level": T.MAGIC[magic], "rules": [{"rule": sup["rule"], "cost": sup["cost"], "visual": sup["visual"]}], "anomaly": anomaly},
        "conflicts": conflicts,
        "hidden_mysteries": hidden,
        "creatures": creatures,
        "archetypes": archetypes,
        "palette": palette,
        "plates": plates,
        "visual": {"style": f"anime background, cinematic lighting, detailed, atmospheric, {T.TOD[tod][0].split(',')[0]}", "negative": "gore, modern brand logos" + (", modern, car, phone" if tech <= 3 else "")},
        "lotus": {"outfit": outfit, "outfit_reason": why, "arrival": arrival, "departure": departure},
        "beyond_episode": f"Beyond what Lotus sees: {conflicts[1]['name']} goes on in another district; {economy[-1]['what']} carries on at every hour; and {body} meet in a room nobody else has entered.",
        "story_seeds": seeds,
        "_gen": {"geography": geo["id"], "tech": tech, "magic": magic, "weather": weather, "architecture": arch["id"], "governance": gov["id"],
                 "economy": [e["id"] for e in economy], "supernatural": sup["id"], "conflicts": [main_c["id"], minor_c["id"]],
                 "creatures": [c["name"] for c in creatures], "tod": tod, "phonology": phon},
    }
    problems = check_coherence(world, universe)
    if problems: raise AssertionError(f"incoherent world (seed {seed}, {genre}): {problems}")
    return world


def choose_outfit(geo, tech, genre, gov, universe):
    """First outfit in preference order whose tech range fits the world."""
    outfits = universe.outfits if universe else json.loads((Path(__file__).parent / "data/outfits.json").read_text())
    c, prefs = geo["climate"], []
    if c == "underwater": prefs.append(("underwater", "deep water"))
    if c in ("polar", "alpine"): prefs.append(("winter-traveler", f"{c} climate"))
    if c == "arid": prefs.append(("desert-wanderer", "arid climate"))
    if gov["id"] in ("crown", "empire") and genre in ("myth-history", "dark-fantasy"): prefs.append(("royal-court", "a court world"))
    if genre == "horror": prefs.append(("supernatural-investigator", "haunting"))
    prefs += [("space-explorer", "starfaring technology"), ("cyberpunk-explorer", "networked city"), ("modern-casual", "electric age"),
              ("victorian-investigator", "steam and gaslight"), ("medieval-traveler", f"{T.TECH[tech]} world"), ("archive-keeper", "default")]
    for oid, why in prefs:
        o = outfits.get(oid)
        if o and o["tech_range"][0] <= tech <= o["tech_range"][1]: return oid, why
    return "archive-keeper", "default"


def check_coherence(w, universe=None):
    """Re-check every constraint from the recorded component ids. Returns a list of problems."""
    P = []
    g = w["_gen"]; geo = next(x for x in T.GEOGRAPHY if x["id"] == g["geography"]); tech, magic = g["tech"], g["magic"]
    arch = next(a for a in T.ARCHITECTURE if a["id"] == g["architecture"])
    if not arch_fits(arch, tech, magic, geo): P.append(f"architecture {arch['id']} does not fit tech {tech} / {geo['id']}")
    if not geo["tech"][0] <= tech <= geo["tech"][1]: P.append(f"tech {tech} impossible in {geo['id']}")
    if "needs" in geo and not any(tech >= n.get("tech_min", 0) and magic >= n.get("magic_min", 0) for n in geo["needs"]): P.append(f"{geo['id']} needs magic or high tech")
    if g["weather"] not in geo["weather"] or not weather_fits(g["weather"], tech, geo): P.append(f"weather {g['weather']} does not fit {geo['id']}")
    gov = next(x for x in T.GOVERNANCE if x["id"] == g["governance"])
    if not fits(gov, tech, magic, None): P.append(f"governance {gov['id']} does not fit tech {tech}")
    sup = next(x for x in T.SUPERNATURAL if x["id"] == g["supernatural"])
    if not fits(sup, tech, magic, geo): P.append(f"supernatural rule {sup['id']} does not fit magic {magic}/tech {tech}")
    if gov["id"] not in sup.get("governance", [gov["id"]]) or g["weather"] not in sup.get("weather", [g["weather"]]): P.append(f"supernatural rule {sup['id']} needs other rulers or weather")
    for e in g["economy"]:
        if not fits(next(x for x in T.ECONOMY if x["id"] == e), tech, magic, geo): P.append(f"economy {e} does not fit")
    for cn in g["creatures"]:
        if not fits(next(x for x in T.CREATURES if x["name"] == cn), tech, magic, geo): P.append(f"creature {cn} does not fit {geo['id']}")
    for l in w["technology"]["light_sources"]:
        lvl = next((k for k, v in T.LIGHT_BY_TECH.items() if l in v), None)
        if lvl is not None and lvl > tech: P.append(f"light source {l} is beyond tech {tech}")
        if geo["climate"] == "underwater" and l in FIRE: P.append(f"fire light {l} under water")
        if l in T.LIGHT_EXTRA["magic"] and magic < 2: P.append(f"magical light {l} without magic")
    if any(m not in T.CLOTHING_BY_CLIMATE[geo["climate"]] for m in w["clothing"]["materials"]): P.append("clothing materials do not fit the climate")
    if w["lotus"]["outfit"] and universe and w["lotus"]["outfit"] not in universe.outfits: P.append(f"unknown outfit {w['lotus']['outfit']}")
    if universe and w["lotus"]["outfit"] in universe.outfits:
        o = universe.outfits[w["lotus"]["outfit"]]
        if not o["tech_range"][0] <= tech <= o["tech_range"][1]: P.append(f"outfit {o['id']} does not fit tech {tech}")
    for a in w["archetypes"]:
        if "black hair" in a["prompt"] and "green eyes" in a["prompt"]: P.append(f"{a['name']} could be confused with Lotus")
        if a.get("voice_suggestion") == "af_heart": P.append(f"{a['name']} has Lotus's voice")
        if universe and a.get("voice_suggestion") in universe.voices(): P.append(f"{a['name']}: voice {a['voice_suggestion']} already belongs to someone")
    names = [w["name"]] + [a["name"] for a in w["archetypes"]]
    if len(set(names)) != len(names): P.append("duplicate names")
    if any(n.lower() in T.BLOCKLIST for n in names): P.append("blocklisted name")
    P += validate({k: v for k, v in w.items() if not k.startswith("_")}, "world")
    return P


def brief(w):
    a = ", ".join(f"{x['name']} ({x['occupation']})" for x in w["archetypes"][:3])
    return (f"{w['name']} [{w['genre']}, seed {w['seed']}]: {w['summary']} Ruled by {w['civilization']['governance']}. "
            f"Weather: {w['weather']['pattern']} under {w['weather']['sky']}; light from {', '.join(w['lighting']['practicals'])}. "
            f"Creatures: {', '.join(c['name'] for c in w['creatures'])}. Conflict: {w['conflicts'][0]['name']}. Secret: {w['hidden_mysteries'][0]['secret']} "
            f"People: {a}. Lotus wears {w['lotus']['outfit']} and arrives by {w['lotus']['arrival']}.")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Lotus procedural world generator")
    ap.add_argument("--seed", type=int, required=True); ap.add_argument("--genre", required=True)
    ap.add_argument("--out"); ap.add_argument("--brief", action="store_true"); ap.add_argument("--save", action="store_true")
    a = ap.parse_args(argv)
    from .db import Universe
    u = Universe()
    w = generate(a.seed, a.genre, u)
    if a.brief: print(brief(w))
    text = json.dumps(w, indent=1, ensure_ascii=False)
    if a.out: Path(a.out).write_text(text + "\n")
    if a.save:
        rec = {k: v for k, v in w.items() if not k.startswith("_")}; rec["status"] = "proposed"
        u.worlds[rec["id"]] = rec; u.save(); print(f"saved {rec['id']} to data/worlds.json (status proposed)", file=sys.stderr)
    if not a.brief and not a.out: print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
