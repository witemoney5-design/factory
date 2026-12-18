"""The 30 owner categories with Wikidata discovery queries and keyword sets.

Each query spec: {name, classes (QIDs; verified by exact English label lookup on 2026-12-18), subclasses, prop, labels,
extra (SPARQL fragment), min, max, limit}. Sitelink bounds favour lesser-known items: very famous items (many language
editions) are skipped by default because the owner prioritises lesser-known stories. `keywords` feed category affinity,
scoring and reject flags.
Category 30 ("stories that sound fake but are real") has no class: it is derived from leads of other categories whose
text matches its keywords (see discover.derive_sound_fake).
"""
from __future__ import annotations

# QIDs used below (label as returned by Wikidata): Q852190 shipwreck, Q906512 shipwrecking, Q30880545 sinking (event),
# Q744913 aviation accident, Q1550225 mining accident, Q1078765 railway accident, Q68800046 industrial disaster,
# Q3839081 disaster, Q7944 earthquake, Q179057 explosion, Q1033074 dam failure, Q7935 avalanche, Q168247 famine,
# Q44512 epidemic, Q3241045 disease outbreak, Q3199915 massacre, Q2920604 prison riot, Q598041 prison escape, ...


def Q(name, classes=(), *, subclasses=False, prop="P31", labels=None, extra="", min=6, max=70, limit=60):
    return {"name": name, "classes": list(classes), "subclasses": subclasses, "prop": prop, "labels": labels,
            "extra": extra, "min": min, "max": max, "limit": limit}


CATEGORIES: dict[str, dict] = {}


def _cat(cid, label, queries, keywords):
    CATEGORIES[cid] = {"id": cid, "label": label, "queries": queries, "keywords": keywords}


_cat("true-horror", "True horror",
     [Q("mass hysteria", ["Q847836"]), Q("mass suicide", ["Q142824"]), Q("cults", ["Q11038979"]), Q("ghost ships", ["Q281019"])],
     ["horror", "terror", "cult", "hysteria", "ghost ship", "abandoned", "vanished", "haunted", "sealed", "plague", "dread", "nightmare"])
_cat("unsolved-mysteries", "Unsolved mysteries",
     [Q("unsolved murders", ["Q19393843"]), Q("cold cases", ["Q2055205"]), Q("numbers stations", ["Q140699"]),
      Q("undeciphered writing", ["Q1156875"]), Q("mysteries", ["Q1247195"], min=5)],
     ["unsolved", "mystery", "unknown", "unidentified", "cold case", "never found", "never solved", "cipher", "undeciphered", "unexplained"])
_cat("disturbing-historical-events", "Disturbing historical events",
     [Q("famines", ["Q168247"]), Q("epidemics", ["Q44512"]), Q("prison riots", ["Q2920604"]), Q("massacres", ["Q3199915"], min=8, limit=40)],
     ["famine", "epidemic", "riot", "atrocity", "forced", "quarantine", "massacre", "cover-up", "experiment", "persecution"])
_cat("real-survival-stories", "Real survival stories",
     [Q("mountain rescues", ["Q349967"], min=3), Q("cave rescues", ["Q1643871"], min=3), Q("search and rescue", ["Q741964"], min=3),
      Q("mountaineering accidents", ["Q820355"], min=4), Q("sinkings", ["Q30880545"], min=8), Q("rescues", ["Q1341429"], min=4)],
     ["survived", "survivor", "stranded", "rescued", "rescue", "trapped", "days", "lifeboat", "marooned", "castaway", "avalanche"])
_cat("missing-civilizations", "Missing civilizations",
     [Q("lost cities", ["Q2974842"], min=3), Q("ancient cities", ["Q15661340"], min=10), Q("geoglyphs", ["Q45791"], min=4),
      Q("megaliths", ["Q164240"], min=10, limit=40)],
     ["lost city", "civilization", "vanished", "ancient", "collapse", "ruins", "buried", "forgotten", "undeciphered", "bronze age"])
_cat("unexplained-phenomena", "Unexplained phenomena",
     [Q("ball lightning", ["Q192962"], min=2), Q("earthquake lights", ["Q1348952"], min=2), Q("unidentified flying objects", ["Q421"], min=4),
      Q("meteorological phenomena", ["Q16332653"], min=8)],
     ["unexplained", "phenomenon", "anomaly", "lights", "strange sound", "unidentified", "sighting", "inexplicable", "hum", "mystery"])
_cat("documented-paranormal-claims", "Documented paranormal claims",
     [Q("poltergeists", ["Q216893"], min=2), Q("haunted houses", ["Q545599"], min=3), Q("ghosts", ["Q45529"], min=3),
      Q("cryptids", ["Q772636"], min=4), Q("paranormal", ["Q332102"], min=4)],
     ["paranormal", "haunting", "poltergeist", "ghost", "apparition", "cryptid", "sighting", "claimed", "alleged", "investigated"])
_cat("true-crime", "True crime",
     [Q("bank robberies", ["Q806824"], min=4), Q("art thefts", ["Q1756454"], min=4), Q("kidnappings", ["Q318296"], min=6),
      Q("hijackings", ["Q1933595"], min=6), Q("Ponzi schemes", ["Q219407"], min=4), Q("fraud", ["Q28813"], min=8)],
     ["heist", "robbery", "stolen", "theft", "kidnapped", "hijack", "fraud", "con", "trial", "arrested", "ransom", "forger"])
_cat("prison-escapes", "Prison escapes",
     [Q("prison escapes", ["Q598041"], min=2, limit=80), Q("prison escapes (subclasses)", ["Q598041"], subclasses=True, min=2, limit=40),
      Q("prisoner-of-war camps", ["Q1070290"], min=8, limit=40)],
     ["escape", "escaped", "prison", "tunnel", "inmate", "jailbreak", "fugitive", "break out", "prisoner", "camp"])
_cat("military-survival-stories", "Military survival stories",
     [Q("sieges", ["Q188055"], min=8, limit=50), Q("prisoner-of-war camps", ["Q1070290"], min=6, limit=40),
      Q("military operations", ["Q645883"], min=10, limit=50)],
     ["siege", "survived", "behind enemy lines", "evaded", "pow", "stranded", "holdout", "last stand", "rescued", "escape", "soldier"])
_cat("strange-scientific-discoveries", "Strange scientific discoveries",
     [Q("meteorites", ["Q60186"], min=4), Q("supernovae", ["Q3937"], min=6), Q("comets", ["Q3559"], min=8), Q("radio signals", ["Q114899177"], min=2),
      Q("paradoxes", ["Q483372"], min=8, limit=40)],
     ["discovery", "discovered", "anomaly", "signal", "meteorite", "accident", "unexpected", "experiment", "fossil", "species", "physicist"])
_cat("internet-mysteries", "Internet mysteries",
     [Q("alternate reality games", ["Q438419"], min=3), Q("creepypasta", ["Q3002431"], min=2), Q("viral videos", ["Q1030329"], min=4),
      Q("lost films", ["Q1268687"], min=5, limit=40), Q("internet memes", ["Q2927074"], min=8, limit=40)],
     ["internet", "online", "anonymous", "forum", "puzzle", "video", "viral", "unknown author", "lost media", "cipher", "posted"])
_cat("disasters-and-accidents", "Disasters and accidents",
     [Q("aviation accidents", ["Q744913"], min=8), Q("mining accidents", ["Q1550225"], min=4), Q("railway accidents", ["Q1078765"], min=6),
      Q("industrial disasters", ["Q68800046"], min=4), Q("dam failures", ["Q1033074"], min=4), Q("explosions", ["Q179057"], min=8),
      Q("avalanches", ["Q7935"], min=4), Q("disasters", ["Q3839081"], min=10, limit=50)],
     ["disaster", "accident", "explosion", "crash", "collapse", "fire", "flood", "failure", "investigation", "killed", "survivors", "blast"])
_cat("ocean-mysteries", "Ocean mysteries",
     [Q("shipwrecks", ["Q852190"], min=8), Q("shipwreckings", ["Q906512"], min=6), Q("ghost ships", ["Q281019"], min=2),
      Q("sea monsters", ["Q920028"], min=4), Q("unidentified submerged objects", ["Q1150511"], min=2), Q("ocean liners", ["Q697196"], min=12, limit=40)],
     ["ship", "sea", "ocean", "vanished", "wreck", "ghost ship", "crew", "abandoned at sea", "depths", "sank", "lost at sea", "triangle"])
_cat("space-mysteries", "Space mysteries",
     [Q("space missions", ["Q2133344"], min=8, limit=60), Q("space probes", ["Q26529"], min=8, limit=60), Q("launch failures", ["Q99654400"], min=2),
      Q("radio signals", ["Q114899177"], min=2), Q("extraterrestrial life", ["Q181508"], min=8, limit=30)],
     ["space", "orbit", "spacecraft", "lost contact", "signal", "astronaut", "probe", "mission", "anomaly", "moon", "mars", "cosmonaut"])
_cat("abandoned-locations", "Abandoned locations",
     [Q("ghost towns", ["Q74047"], min=4), Q("abandoned villages", ["Q350895"], min=4)],
     ["abandoned", "ghost town", "deserted", "evacuated", "left behind", "ruins", "empty", "closed", "exclusion zone", "sealed"])
_cat("historical-betrayals", "Historical betrayals",
     [Q("treason", ["Q160128"], min=4), Q("mutinies", ["Q511866"], min=3), Q("espionage", ["Q165950"], min=8, limit=40),
      Q("conspiracies", ["Q930164"], min=6), Q("coups d'etat", ["Q45382"], min=10, limit=50), Q("assassinations", ["Q3882219"], min=10, limit=50)],
     ["betrayal", "betrayed", "treason", "mutiny", "traitor", "spy", "conspiracy", "coup", "defected", "plot", "double agent"])
_cat("incredible-coincidences", "Incredible coincidences",
     [Q("coincidences", labels=["coincidence", "synchronicity"], min=2), Q("serendipity", ["Q166039"], min=3)],
     ["coincidence", "same day", "same name", "twin", "by chance", "years apart", "identical", "met again", "happened to", "uncanny"])
_cat("medical-mysteries", "Medical mysteries",
     [Q("syndromes", ["Q179630"], min=10, limit=60), Q("disease outbreaks", ["Q3241045"], min=4), Q("mass hysteria", ["Q847836"], min=3),
      Q("plague", ["Q133780"], min=10, limit=20)],
     ["syndrome", "outbreak", "mystery illness", "patient", "doctors", "cause unknown", "disease", "symptoms", "dancing", "sleep", "epidemic"])
_cat("lost-expeditions", "Lost expeditions",
     [Q("expeditions", ["Q2401485"], min=6, limit=80), Q("polar expeditions", ["Q69502940"], min=3), Q("polar expeditions (subclasses)", ["Q69502940"], subclasses=True, min=5, limit=40)],
     ["expedition", "lost", "vanished", "explorers", "arctic", "antarctic", "search party", "never returned", "frozen", "last camp", "diary"])
_cat("real-psychological-experiments", "Real psychological experiments",
     [Q("psychological experiments", ["Q2116008"], min=2, limit=80)],
     ["experiment", "psychology", "participants", "study", "obedience", "prison", "conformity", "ethics", "subjects", "behaviour", "trial"])
_cat("declassified-government-operations", "Declassified government operations",
     [Q("covert operations", ["Q1546073"], min=3, limit=80), Q("secret projects", ["Q55720035"], min=2), Q("chemical weapons", ["Q3639228"], min=8, limit=20)],
     ["declassified", "covert", "cia", "secret", "operation", "classified", "program", "project", "cold war", "intelligence", "memo", "mi6", "kgb"])
_cat("extraordinary-human-achievements", "Extraordinary human achievements",
     [Q("first ascents", ["Q1194369"], min=4), Q("transatlantic flights", ["Q732410"], min=4), Q("circumnavigations", ["Q1135885"], min=4),
      Q("world records", ["Q688615"], min=6, limit=40)],
     ["first", "record", "achievement", "solo", "ascent", "crossed", "endurance", "against the odds", "pioneer", "breakthrough"])
_cat("animal-survival-stories", "Animal survival stories",
     [Q("individual animals", ["Q26401003"], min=6, limit=100)],
     ["dog", "cat", "horse", "elephant", "animal", "survived", "lost", "found", "journey", "rescued", "miles", "returned"])
_cat("people-who-disappeared", "People who disappeared",
     [Q("people with a date of disappearance", ["Q5"], extra="?item wdt:P746 ?disap .", min=4, limit=100),
      Q("missing persons", ["Q388505"], min=2), Q("disappearances", ["Q3030513"], min=4)],
     ["disappeared", "vanished", "missing", "never seen again", "last seen", "search", "left behind", "disappearance", "unaccounted", "abducted"])
_cat("forgotten-inventions", "Forgotten inventions",
     [Q("inventions", ["Q12579633"], min=8, limit=50), Q("obsolete technologies", labels=["obsolete technology", "failed invention"], min=3),
      Q("lost films", ["Q1268687"], min=6, limit=30)],
     ["invented", "inventor", "patent", "forgotten", "prototype", "obsolete", "lost", "ahead of its time", "failed", "machine", "device"])
_cat("archaeological-discoveries", "Archaeological discoveries",
     [Q("archaeological finds", ["Q10855061"], min=5), Q("archaeological sites", ["Q839954"], min=10, limit=50), Q("mummies", ["Q43616"], min=4),
      Q("hoards", ["Q164099"], min=4), Q("time capsules", ["Q348"], min=3), Q("tombs", ["Q381885"], min=12, limit=40)],
     ["excavation", "unearthed", "discovered", "tomb", "hoard", "artifact", "burial", "archaeologists", "buried", "ancient", "mummy", "dig"])
_cat("real-life-heroes", "Real-life heroes",
     [Q("Medal of Honor recipients", ["Q203535"], prop="P166", min=4, limit=50), Q("George Cross recipients", ["Q1143510"], prop="P166", min=4, limit=40),
      Q("Righteous Among the Nations", ["Q112197"], prop="P166", min=4, limit=60)],
     ["hero", "saved", "rescued", "bravery", "courage", "sacrificed", "refused", "lives", "medal", "righteous", "risked"])
_cat("billion-dollar-failures", "Billion-dollar failures",
     [Q("corporate scandals", ["Q21996358"], min=3), Q("financial crises", ["Q114380"], min=6), Q("Ponzi schemes", ["Q219407"], min=3),
      Q("bankruptcies", ["Q152074"], min=8, limit=40), Q("launch failures", ["Q99654400"], min=3, limit=30)],
     ["billion", "bankruptcy", "collapse", "failed", "failure", "lost", "bubble", "scandal", "write-off", "cancelled", "wasted", "fraud"])
_cat("stories-that-sound-fake-but-are-real", "Stories that sound fake but are real", [],
     ["bizarre", "unusual", "strange", "absurd", "emu", "molasses", "declared war", "lost to", "defeated by", "exploding", "dancing", "sounds fake", "only", "accidentally", "mistaken"])

assert len(CATEGORIES) == 30
OWNER_ORDER = list(CATEGORIES)


def label(cid: str) -> str:
    return CATEGORIES[cid]["label"]


def keyword_scores(text: str) -> dict[str, int]:
    """How many of each category's keywords appear in `text` (lower-cased substring match)."""
    t = (text or "").lower()
    return {cid: sum(1 for k in c["keywords"] if k in t) for cid, c in CATEGORIES.items()}
