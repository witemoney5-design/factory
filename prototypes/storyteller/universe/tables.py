"""Curated, original component tables for the world generator (worldgen.py). Edit freely: every entry carries the
constraints that keep worlds coherent (technology ranges, climates, terrains, magic levels). No names or settings
from existing franchises. Colours are hex; sound `lib` names are presets that exist in remotion-lab's sound library
(rain, drone, wind, hum, pad, choir-pad, air-pad, room-tone, clock / bell, chime, sting, heartbeat, whoosh, knock,
thunder, buzz, tick, crash, static, signal, beep).
"""

TECH = {0: "stone-and-fire", 1: "bronze", 2: "iron-and-sail", 3: "gunpowder-and-print", 4: "steam-and-gaslight",
        5: "electric", 6: "networked", 7: "starfaring"}
MAGIC = ["none", "low", "medium", "high"]

# genre -> (tech range, magic range, time-of-day weights, storytelling modes that fit)
GENRES = {
    "dark-fantasy":     {"tech": (1, 3), "magic": (2, 3), "tod": {"night": 4, "dusk": 3, "dawn": 1}},
    "scifi":            {"tech": (5, 7), "magic": (0, 1), "tod": {"night": 3, "day": 2, "dusk": 1}},
    "horror":           {"tech": (2, 5), "magic": (1, 2), "tod": {"night": 6, "dusk": 2}},
    "mystery":          {"tech": (3, 5), "magic": (0, 2), "tod": {"night": 4, "dusk": 2, "day": 1}},
    "emotional":        {"tech": (2, 5), "magic": (0, 2), "tod": {"golden-hour": 3, "dusk": 2, "dawn": 2, "day": 1}},
    "myth-history":     {"tech": (0, 3), "magic": (1, 3), "tod": {"dawn": 2, "day": 2, "golden-hour": 2, "night": 1}},
    "philosophical":    {"tech": (0, 7), "magic": (0, 3), "tod": {"dawn": 2, "night": 2, "day": 1, "golden-hour": 1}},
    "comedy-adventure": {"tech": (1, 6), "magic": (1, 3), "tod": {"day": 4, "golden-hour": 2, "dusk": 1}},
    "series":           {"tech": (2, 5), "magic": (1, 2), "tod": {"night": 3, "dusk": 2, "day": 1}},
}
GENRE_ALIASES = {"fantasy": "dark-fantasy", "sci-fi": "scifi", "science-fiction": "scifi", "history": "myth-history",
                 "myth": "myth-history", "comedy": "comedy-adventure", "adventure": "comedy-adventure", "philosophy": "philosophical"}

# ----------------------------------------------------------------------------------------------- geography
GEOGRAPHY = [
    {"id": "glacier-fjords", "terrain": ["coast", "mountain"], "climate": "polar", "water": "black fjords between glaciers", "tech": (0, 7),
     "weather": ["snow", "blizzard", "aurora-night", "freezing-fog", "clear-cold-night"], "landmarks": ["a glacier that calves into the sea", "ice caves that ring like glass", "a frozen waterfall taller than a tower"],
     "colours": ["#c8dce8", "#2a3a4a"], "bed": ["wind over ice", "cracking ice", "slow surf"], "lib": ["wind"], "genres": ["dark-fantasy", "horror", "emotional", "philosophical"],
     "prompt": "glacier fjord, ice cliffs, black water, snow-covered mountains"},
    {"id": "salt-flats", "terrain": ["desert", "plains"], "climate": "arid", "water": "a dry salt lake that floods once in a generation", "tech": (0, 7),
     "weather": ["dry-heat", "dust-storm", "clear-cold-night", "heat-shimmer"], "landmarks": ["a white mirror of salt to the horizon", "a ship stranded on the salt", "pillars of salt shaped by wind"],
     "colours": ["#e8e2d4", "#8a7a62"], "bed": ["dry wind", "salt crunching underfoot"], "lib": ["wind", "air-pad"], "genres": ["philosophical", "scifi", "myth-history"],
     "prompt": "endless white salt flat, cracked hexagonal salt crust, flat horizon"},
    {"id": "dune-sea", "terrain": ["desert"], "climate": "arid", "water": "deep wells and a single oasis", "tech": (0, 7),
     "weather": ["dry-heat", "sandstorm", "clear-cold-night", "heat-shimmer"], "landmarks": ["dunes taller than towers", "a half-buried giant statue", "an oasis with a perfectly still pool"],
     "colours": ["#e0b070", "#7a4a2a"], "bed": ["wind over sand", "hiss of moving sand"], "lib": ["wind"], "genres": ["myth-history", "comedy-adventure", "dark-fantasy"],
     "prompt": "vast desert dunes, rippled sand, deep shadows between dunes"},
    {"id": "drowned-archipelago", "terrain": ["islands", "coast"], "climate": "temperate", "water": "a shallow sea over drowned towns", "tech": (0, 7),
     "weather": ["rain", "sea-fog", "storm", "clear"], "landmarks": ["drowned bell towers that rise at low tide", "a lighthouse on a lone rock", "rope bridges between islands"],
     "colours": ["#3a6a7a", "#c8d8d0"], "bed": ["surf", "gulls", "creaking rope"], "lib": ["rain", "wind"], "genres": ["mystery", "emotional", "comedy-adventure", "horror"],
     "prompt": "small rocky islands in a grey-green sea, drowned rooftops under clear water"},
    {"id": "mangrove-delta", "terrain": ["wetland", "coast"], "climate": "tropical", "water": "brown channels through mangroves", "tech": (0, 6),
     "weather": ["monsoon", "humid-haze", "thunderstorm", "clear"], "landmarks": ["a tree older than the city", "a market built on boats", "a temple half under the water"],
     "colours": ["#3a5a3a", "#b8a070"], "bed": ["insects", "water lapping", "frogs"], "lib": ["rain", "hum"], "genres": ["myth-history", "horror", "emotional"],
     "prompt": "mangrove delta, tangled roots over brown water, humid green canopy"},
    {"id": "cloud-peaks", "terrain": ["mountain"], "climate": "alpine", "water": "glacial streams; a sea of cloud below", "tech": (0, 7),
     "weather": ["thin-clear", "snow", "high-wind", "cloud-sea"], "landmarks": ["a monastery above the clouds", "a bridge strung between two peaks", "a cave hung with prayer cloths"],
     "colours": ["#e8eef4", "#5a6a8a"], "bed": ["high wind", "distant bells"], "lib": ["wind", "choir-pad"], "genres": ["philosophical", "dark-fantasy", "myth-history"],
     "prompt": "sharp mountain peaks above a sea of clouds, thin air, steep stone stairs"},
    {"id": "fungal-deep", "terrain": ["cavern"], "climate": "subterranean", "water": "an underground river", "tech": (0, 5),
     "weather": ["still-air", "drip", "spore-drift", "geothermal-steam"], "landmarks": ["a cavern larger than a city", "forests of glowing fungus", "a lake that has never seen light"],
     "colours": ["#1a2a2a", "#6ac0a0"], "bed": ["dripping water", "deep rumble", "long echo"], "lib": ["drone", "room-tone"], "genres": ["horror", "dark-fantasy", "scifi"],
     "prompt": "enormous underground cavern, giant glowing mushrooms, stalactites, dark water"},
    {"id": "grass-sea", "terrain": ["plains"], "climate": "temperate", "water": "slow wide rivers", "tech": (0, 7),
     "weather": ["wind", "thunderstorm", "clear", "rolling-fog"], "landmarks": ["a lone tree on the only hill", "a ring of standing stones", "a ford with stepping stones"],
     "colours": ["#a0b060", "#5a6a3a"], "bed": ["wind in tall grass", "larks"], "lib": ["wind", "pad"], "genres": ["emotional", "myth-history", "comedy-adventure"],
     "prompt": "sea of tall grass rolling to the horizon, big sky, wind waves in the grass"},
    {"id": "old-forest", "terrain": ["forest"], "climate": "temperate", "water": "black streams under roots", "tech": (0, 5),
     "weather": ["mist", "rain", "drizzle", "clear-cold"], "landmarks": ["a tree hollow as large as a hall", "a ring of white mushrooms", "a ruined watchtower in the canopy"],
     "colours": ["#1e3a2a", "#6a8a5a"], "bed": ["leaves", "owls", "a creek"], "lib": ["wind", "drone"], "genres": ["dark-fantasy", "horror", "emotional", "mystery"],
     "prompt": "ancient forest, huge mossy trunks, roots over black streams, shafts of light"},
    {"id": "volcanic-ridge", "terrain": ["mountain", "volcanic"], "climate": "volcanic", "water": "hot springs and sulphur pools", "tech": (0, 6),
     "weather": ["ashfall", "sulphur-haze", "ember-wind", "clear"], "landmarks": ["a caldera lake", "forges lit by lava", "black basalt columns"],
     "colours": ["#2a1a1a", "#c04a1a"], "bed": ["low rumble", "hiss of steam"], "lib": ["drone", "wind"], "genres": ["dark-fantasy", "scifi", "myth-history"],
     "prompt": "volcanic ridge, black rock, glowing lava cracks, steam vents"},
    {"id": "sky-isles", "terrain": ["sky", "islands"], "climate": "sky", "water": "waterfalls that fall off the edges into cloud", "tech": (0, 7), "needs": [{"magic_min": 2}, {"tech_min": 7}],
     "weather": ["high-wind", "cloud-sea", "lightning", "thin-clear"], "landmarks": ["an island whose waterfall falls into nothing", "chains anchoring islands together", "a lighthouse for sky-ships"],
     "colours": ["#a8c8e8", "#e8d8b0"], "bed": ["wind", "flapping canvas"], "lib": ["wind", "air-pad"], "genres": ["comedy-adventure", "philosophical", "dark-fantasy"],
     "prompt": "floating islands in the sky, waterfalls pouring off their edges, clouds below"},
    {"id": "trench-deep", "terrain": ["seafloor"], "climate": "underwater", "water": "the ocean itself", "tech": (0, 7), "needs": [{"magic_min": 2}, {"tech_min": 6}],
     "weather": ["current", "marine-snow", "bloom", "still-deep"], "landmarks": ["a field of hot vents", "a sunken ship of an older people", "a cathedral of kelp"],
     "colours": ["#0a1a2a", "#2a8aa0"], "bed": ["deep water hum", "bubbles", "distant whale-like song"], "lib": ["drone", "hum"], "genres": ["scifi", "horror", "emotional"],
     "prompt": "deep ocean floor, dark blue water, drifting particles, rock spires"},
    {"id": "ring-station", "terrain": ["station"], "climate": "artificial", "water": "recycled water channels", "tech": (7, 7),
     "weather": ["scheduled-rain", "recycled-air", "power-dim", "clear-dome"], "landmarks": ["a window onto the stars", "a farm deck under lamps", "the core shaft"],
     "colours": ["#1a1e2a", "#8ab0d0"], "bed": ["ventilation hum", "distant machinery"], "lib": ["hum", "drone"], "genres": ["scifi", "philosophical"],
     "prompt": "inside a vast ring-shaped space station, curved horizon rising overhead, metal decks"},
    {"id": "sprawl-basin", "terrain": ["urban", "coast"], "climate": "temperate", "water": "a polluted harbour", "tech": (5, 6),
     "weather": ["acid-rain", "smog", "neon-haze", "clear-cold-night"], "landmarks": ["a megastructure that blots out the sky", "an elevated rail ring", "a flooded old district"],
     "colours": ["#1a1a2e", "#e040a0"], "bed": ["traffic hum", "rain on metal", "distant sirens"], "lib": ["rain", "hum"], "genres": ["scifi", "mystery", "horror"],
     "prompt": "dense vertical city in a harbour basin, layered walkways, cables, water below"},
    {"id": "river-gorge", "terrain": ["mountain", "urban"], "climate": "cold-temperate", "water": "a deep river in a gorge", "tech": (0, 6),
     "weather": ["still-cold", "mist", "rain", "smoke-haze"], "landmarks": ["a city stepped down the gorge walls", "a bridge of many arches", "a waterfall at the head of the gorge"],
     "colours": ["#2a2622", "#8a7a6a"], "bed": ["river below", "wind in the gorge"], "lib": ["wind", "room-tone"], "genres": ["mystery", "horror", "dark-fantasy", "emotional"],
     "prompt": "deep river gorge, buildings clinging to both walls, bridges across"},
]

# ----------------------------------------------------------------------------------------------- weather
WEATHER = {
    "snow": {"climates": ["polar", "alpine", "cold-temperate"], "sky": "low white sky", "prompt": "falling snow", "particles": ["snow"], "bed": ["muffled wind"], "lib": ["wind"], "light": "soft cold bounce light"},
    "blizzard": {"climates": ["polar", "alpine"], "sky": "white-out", "prompt": "blizzard, blowing snow", "particles": ["driving snow"], "bed": ["howling wind"], "lib": ["wind"], "light": "flat white glare"},
    "aurora-night": {"climates": ["polar", "alpine"], "sky": "green and violet aurora", "prompt": "aurora in the night sky", "particles": ["ice crystals"], "bed": ["still cold air"], "lib": ["air-pad"], "light": "shifting green-violet sky light", "tod": "night"},
    "freezing-fog": {"climates": ["polar", "cold-temperate", "alpine"], "sky": "grey and close", "prompt": "freezing fog, rime on everything", "particles": ["fog"], "bed": ["muffled silence"], "lib": ["room-tone"], "light": "diffused grey"},
    "clear-cold-night": {"climates": ["arid", "polar", "alpine", "temperate", "cold-temperate"], "sky": "hard bright stars", "prompt": "clear night sky full of stars", "particles": [], "bed": ["cold still air"], "lib": ["air-pad"], "light": "starlight and moonlight", "tod": "night"},
    "dry-heat": {"climates": ["arid"], "sky": "white-hot sky", "prompt": "harsh sun, bleached colours", "particles": ["dust"], "bed": ["dry wind"], "lib": ["wind"], "light": "hard overhead sun", "tod": "day"},
    "dust-storm": {"climates": ["arid"], "sky": "a brown wall of dust", "prompt": "dust storm, orange haze", "particles": ["dust", "grit"], "bed": ["roaring wind"], "lib": ["wind"], "light": "orange murk"},
    "sandstorm": {"climates": ["arid"], "sky": "sand-filled", "prompt": "sandstorm, blowing sand", "particles": ["sand"], "bed": ["roaring wind", "hiss of sand"], "lib": ["wind"], "light": "ochre murk"},
    "heat-shimmer": {"climates": ["arid", "volcanic"], "sky": "pale and wavering", "prompt": "heat haze, mirage", "particles": [], "bed": ["insect drone"], "lib": ["air-pad"], "light": "shimmering glare", "tod": "day"},
    "rain": {"climates": ["temperate", "cold-temperate", "tropical"], "sky": "low grey cloud", "prompt": "steady rain, wet surfaces, reflections", "particles": ["rain"], "bed": ["rain"], "lib": ["rain"], "light": "soft grey with wet reflections"},
    "sea-fog": {"climates": ["temperate", "cold-temperate", "polar"], "sky": "fog rolling in from the sea", "prompt": "thick sea fog", "particles": ["fog"], "bed": ["foghorn-like low tone", "muffled surf"], "lib": ["drone"], "light": "diffused silver"},
    "storm": {"climates": ["temperate", "tropical", "cold-temperate"], "sky": "black storm clouds", "prompt": "storm, heavy clouds, wind-blown rain", "particles": ["rain", "spray"], "bed": ["wind", "rain"], "lib": ["rain", "wind"], "sfx": ["thunder"], "light": "lightning flashes"},
    "clear": {"climates": ["temperate", "tropical", "cold-temperate", "volcanic", "arid"], "sky": "open clear sky", "prompt": "clear sky", "particles": [], "bed": ["light breeze"], "lib": ["pad"], "light": "clean natural light"},
    "monsoon": {"climates": ["tropical"], "sky": "torrential grey", "prompt": "monsoon downpour", "particles": ["heavy rain"], "bed": ["torrential rain"], "lib": ["rain"], "sfx": ["thunder"], "light": "dim green-grey"},
    "humid-haze": {"climates": ["tropical"], "sky": "milky haze", "prompt": "humid haze, steam rising", "particles": ["haze"], "bed": ["insects"], "lib": ["hum"], "light": "soft golden haze"},
    "thunderstorm": {"climates": ["temperate", "tropical"], "sky": "towering thunderheads", "prompt": "thunderstorm, lightning on the horizon", "particles": ["rain"], "bed": ["rain", "rolling thunder"], "lib": ["rain"], "sfx": ["thunder"], "light": "lightning flashes"},
    "thin-clear": {"climates": ["alpine", "sky"], "sky": "deep blue, almost black at the top", "prompt": "crisp thin air, deep blue sky", "particles": [], "bed": ["thin wind"], "lib": ["air-pad"], "light": "sharp high-altitude sun", "tod": "day"},
    "high-wind": {"climates": ["alpine", "sky"], "sky": "fast clouds", "prompt": "strong wind, fast-moving clouds", "particles": ["blown snow"], "bed": ["high wind"], "lib": ["wind"], "light": "moving cloud shadows"},
    "cloud-sea": {"climates": ["alpine", "sky"], "sky": "a sea of cloud below, open sky above", "prompt": "sea of clouds below", "particles": ["wisps of cloud"], "bed": ["soft wind"], "lib": ["air-pad"], "light": "bright bounce light from the clouds"},
    "lightning": {"climates": ["sky", "temperate"], "sky": "storm clouds lit from inside", "prompt": "lightning inside clouds", "particles": [], "bed": ["distant thunder"], "lib": ["wind"], "sfx": ["thunder"], "light": "violet lightning flashes"},
    "still-air": {"climates": ["subterranean"], "sky": "no sky: rock overhead", "prompt": "still cavern air", "particles": ["dust motes"], "bed": ["deep silence", "drips"], "lib": ["room-tone"], "light": "only what the people make"},
    "drip": {"climates": ["subterranean"], "sky": "no sky: dripping rock", "prompt": "water dripping from stalactites", "particles": ["water drops"], "bed": ["dripping water"], "lib": ["room-tone"], "sfx": ["tick"], "light": "glints on wet rock"},
    "spore-drift": {"climates": ["subterranean"], "sky": "no sky: glowing spores drifting", "prompt": "glowing spores drifting in the air", "particles": ["glowing spores"], "bed": ["soft hum"], "lib": ["air-pad"], "light": "soft bioluminescent glow"},
    "geothermal-steam": {"climates": ["subterranean", "volcanic"], "sky": "steam clouds", "prompt": "geothermal steam rising", "particles": ["steam"], "bed": ["steam hiss"], "lib": ["drone"], "light": "warm hazy glow"},
    "wind": {"climates": ["temperate", "cold-temperate"], "sky": "fast high clouds", "prompt": "windy, clouds racing", "particles": ["blown leaves"], "bed": ["wind"], "lib": ["wind"], "light": "changing sun and shadow"},
    "rolling-fog": {"climates": ["temperate", "cold-temperate"], "sky": "fog banks", "prompt": "low fog rolling over the ground", "particles": ["fog"], "bed": ["muffled silence"], "lib": ["drone"], "light": "soft diffused"},
    "mist": {"climates": ["temperate", "cold-temperate", "tropical"], "sky": "pale mist", "prompt": "mist between trees", "particles": ["mist"], "bed": ["dripping leaves"], "lib": ["air-pad"], "light": "god rays through mist"},
    "drizzle": {"climates": ["temperate", "cold-temperate"], "sky": "low grey", "prompt": "light drizzle", "particles": ["fine rain"], "bed": ["light rain"], "lib": ["rain"], "light": "soft grey"},
    "clear-cold": {"climates": ["temperate", "cold-temperate"], "sky": "pale clear sky", "prompt": "cold clear air, frost", "particles": ["breath vapour"], "bed": ["still cold air"], "lib": ["air-pad"], "light": "low clean sun"},
    "ashfall": {"climates": ["volcanic"], "sky": "grey ash sky", "prompt": "falling ash, grey sky", "particles": ["falling ash"], "bed": ["low rumble"], "lib": ["drone"], "light": "dim orange through ash"},
    "sulphur-haze": {"climates": ["volcanic"], "sky": "yellow haze", "prompt": "yellow sulphur haze", "particles": ["haze"], "bed": ["hiss of vents"], "lib": ["drone"], "light": "sickly yellow"},
    "ember-wind": {"climates": ["volcanic"], "sky": "red-lit smoke", "prompt": "glowing embers blown on the wind", "particles": ["embers"], "bed": ["wind", "crackle"], "lib": ["wind"], "light": "red underglow"},
    "current": {"climates": ["underwater"], "sky": "a faint blue ceiling far above", "prompt": "underwater current, swaying kelp", "particles": ["drifting particles"], "bed": ["deep water hum"], "lib": ["drone"], "light": "dim filtered blue from above"},
    "marine-snow": {"climates": ["underwater"], "sky": "darkness above", "prompt": "marine snow drifting down", "particles": ["marine snow"], "bed": ["deep silence"], "lib": ["hum"], "light": "darkness with bioluminescent points"},
    "bloom": {"climates": ["underwater"], "sky": "glowing water", "prompt": "bioluminescent bloom, glowing water", "particles": ["glowing plankton"], "bed": ["soft hum"], "lib": ["air-pad"], "light": "blue-green bioluminescence"},
    "still-deep": {"climates": ["underwater"], "sky": "black water", "prompt": "perfectly still deep water", "particles": [], "bed": ["pressure creak"], "lib": ["drone"], "light": "near darkness"},
    "scheduled-rain": {"climates": ["artificial"], "sky": "a painted sky panel", "prompt": "artificial rain from ceiling sprinklers", "particles": ["rain"], "bed": ["rain on metal"], "lib": ["rain"], "light": "cool panel light"},
    "recycled-air": {"climates": ["artificial"], "sky": "a curved ceiling of panels", "prompt": "hazy recycled air, vents", "particles": ["dust"], "bed": ["ventilation hum"], "lib": ["hum"], "light": "even white panel light"},
    "power-dim": {"climates": ["artificial"], "sky": "panels flickering", "prompt": "dimmed emergency lighting", "particles": [], "bed": ["electrical buzz"], "lib": ["hum"], "sfx": ["buzz"], "light": "red emergency light"},
    "clear-dome": {"climates": ["artificial"], "sky": "stars through a glass dome", "prompt": "glass dome, stars outside", "particles": [], "bed": ["quiet hum"], "lib": ["air-pad"], "light": "starlight and soft interior light", "tod": "night"},
    "acid-rain": {"climates": ["temperate"], "tech_min": 5, "sky": "yellow-grey cloud", "prompt": "acid rain, oily puddles", "particles": ["rain"], "bed": ["rain on metal"], "lib": ["rain"], "light": "sodium orange and reflections"},
    "smog": {"climates": ["temperate", "cold-temperate"], "tech_min": 4, "sky": "brown smog", "prompt": "thick smog", "particles": ["smog"], "bed": ["traffic hum"], "lib": ["hum"], "light": "dim brown haze"},
    "neon-haze": {"climates": ["temperate"], "tech_min": 6, "sky": "low cloud lit pink and teal from below", "prompt": "neon light reflecting off low cloud", "particles": ["haze", "drizzle"], "bed": ["electrical hum", "rain"], "lib": ["hum"], "light": "neon pink and teal", "tod": "night"},
    "still-cold": {"climates": ["cold-temperate"], "sky": "flat iron sky", "prompt": "still cold air", "particles": [], "bed": ["silence"], "lib": ["room-tone"], "light": "flat cold light"},
    "smoke-haze": {"climates": ["cold-temperate", "temperate"], "tech_min": 1, "sky": "chimney smoke under low cloud", "prompt": "smoke haze over rooftops", "particles": ["smoke"], "bed": ["crackling fires"], "lib": ["room-tone"], "light": "soft brown haze"},
}

# ----------------------------------------------------------------------------------------------- architecture
ARCHITECTURE = [
    {"id": "ice-halls", "tech": (0, 4), "climates": ["polar", "alpine"], "style": "halls carved into blue glacier ice, lit from inside", "materials": ["ice", "whalebone", "felt"], "landmark": "a great hall carved inside a glacier", "prompt": "halls carved into blue ice, glowing from within", "bed": ["echoing drips"]},
    {"id": "stilt-town", "tech": (0, 5), "terrain": ["wetland", "coast", "islands"], "climates": ["temperate", "tropical", "cold-temperate", "polar"], "style": "wooden houses on tall stilts joined by walkways", "materials": ["tarred timber", "rope", "reed thatch"], "landmark": "a meeting house on the tallest stilts", "prompt": "wooden houses on stilts over water, plank walkways", "bed": ["creaking planks", "water under the floor"]},
    {"id": "cliff-hewn", "tech": (1, 4), "terrain": ["mountain"], "style": "dwellings, stairways and temples carved into cliff faces", "materials": ["living rock", "carved stone", "rope ladders"], "landmark": "a temple face carved into the cliff", "prompt": "buildings carved into a sheer cliff face, carved stairways", "bed": ["wind in carved doorways"]},
    {"id": "timber-longhouses", "tech": (0, 3), "terrain": ["forest", "plains", "coast", "mountain"], "climates": ["polar", "temperate", "cold-temperate", "alpine"], "style": "long timber halls with turf roofs and carved gables", "materials": ["timber", "turf", "carved wood"], "landmark": "a feasting hall with gables carved like animal heads", "prompt": "long timber halls with turf roofs, carved wooden gables, smoke from roof holes", "bed": ["hearth crackle"]},
    {"id": "domed-adobe", "tech": (1, 5), "climates": ["arid"], "style": "thick-walled mud-brick domes and wind towers", "materials": ["mud brick", "plaster", "palm wood"], "landmark": "a wind tower that cools the whole quarter", "prompt": "mud-brick domed houses, wind towers, narrow shaded alleys", "bed": ["wind through towers"]},
    {"id": "gothic-stone", "tech": (2, 4), "climates": ["temperate", "cold-temperate"], "terrain": ["plains", "forest", "mountain", "coast", "urban"], "style": "pointed arches, buttresses, spires and stained glass", "materials": ["grey stone", "lead", "stained glass"], "landmark": "a cathedral too large for the town", "prompt": "gothic stone buildings, pointed arches, spires, stained glass", "bed": ["stone echo"]},
    {"id": "lean-stone", "tech": (2, 4), "climates": ["temperate", "cold-temperate"], "terrain": ["mountain", "urban", "coast"], "style": "tall narrow stone houses leaning over cobbled lanes", "materials": ["dark granite", "slate", "black iron"], "landmark": "a clock tower over the old market", "prompt": "tall narrow stone houses leaning over a cobbled lane, iron brackets, slate roofs", "bed": ["footsteps on cobbles"]},
    {"id": "brick-and-iron", "tech": (4, 5), "climates": ["temperate", "cold-temperate", "polar", "arid"], "style": "brick mills, iron bridges, chimneys and glass arcades", "materials": ["red brick", "cast iron", "glass"], "landmark": "an iron-and-glass arcade over the main street", "prompt": "red brick mills, iron bridges, tall chimneys, glass arcade", "bed": ["machinery thump"]},
    {"id": "glass-towers", "tech": (5, 6), "terrain": ["urban", "coast", "plains"], "style": "glass and steel towers, elevated roads", "materials": ["glass", "steel", "concrete"], "landmark": "the tallest tower, its top always in cloud", "prompt": "glass and steel skyscrapers, elevated roads, reflections", "bed": ["traffic hum"]},
    {"id": "neon-stack", "tech": (6, 6), "terrain": ["urban"], "style": "stacked housing blocks layered with neon signs, cables and walkways", "materials": ["concrete", "plastic", "neon tube"], "landmark": "a stack so tall its lower levels never see daylight", "prompt": "stacked apartment blocks, neon signs in an invented script, cables, walkways", "bed": ["electrical hum", "crowds"]},
    {"id": "coral-grown", "tech": (0, 7), "terrain": ["seafloor", "coast", "islands"], "climates": ["underwater", "tropical", "temperate"], "needs": [{"magic_min": 2}, {"tech_min": 6}], "style": "spires and halls grown from living coral", "materials": ["living coral", "pearl", "kelp rope"], "landmark": "a coral spire that glows at night", "prompt": "spires grown from living coral, soft glowing colours", "bed": ["water through coral"]},
    {"id": "pressure-domes", "tech": (6, 7), "terrain": ["seafloor"], "style": "clustered pressure domes joined by tubes", "materials": ["thick glass", "titanium", "rubber seals"], "landmark": "the observation dome over the trench", "prompt": "glass pressure domes on the sea floor connected by tubes, interior lights", "bed": ["pressure creak", "pumps"]},
    {"id": "habitat-modules", "tech": (7, 7), "climates": ["artificial"], "style": "modular decks under a curved sky, farm terraces and corridors", "materials": ["composite panels", "glass", "living walls"], "landmark": "the farm deck with its artificial sun line", "prompt": "modular station habitat, curved decks, farm terraces, panel lighting", "bed": ["ventilation hum"]},
    {"id": "insulated-domes", "tech": (5, 7), "climates": ["polar", "alpine", "arid", "volcanic"], "style": "insulated white domes and covered walkways", "materials": ["composite shell", "insulation", "glass"], "landmark": "the central greenhouse dome", "prompt": "cluster of white insulated domes linked by covered walkways", "bed": ["generator hum"]},
    {"id": "seasteads", "tech": (6, 7), "terrain": ["islands", "coast", "wetland"], "style": "floating platforms of modules anchored together", "materials": ["composite", "steel cable", "solar film"], "landmark": "the central platform's wind turbines", "prompt": "floating modular platforms anchored together at sea, wind turbines", "bed": ["waves on pontoons"]},
    {"id": "arcology-spires", "tech": (6, 7), "terrain": ["plains", "urban", "desert"], "style": "self-contained city spires with hanging gardens", "materials": ["composite", "glass", "living walls"], "landmark": "a spire with a forest at its top", "prompt": "enormous city spires with hanging gardens, sky bridges", "bed": ["wind on glass"]},
    {"id": "root-dwellings", "tech": (0, 4), "terrain": ["cavern", "forest"], "style": "homes woven into giant roots and hollow trunks", "materials": ["living roots", "moss", "woven bark"], "landmark": "a hall inside the greatest root", "prompt": "homes built into giant roots, round doors, moss, lanterns", "bed": ["creaking wood"]},
    {"id": "chained-platforms", "tech": (1, 7), "terrain": ["sky"], "style": "platforms, houses and bridges chained to floating rocks", "materials": ["timber", "chain", "sailcloth"], "landmark": "the great chain that anchors the capital island", "prompt": "houses on platforms chained to floating rocks, rope bridges", "bed": ["chain creak", "wind"]},
    {"id": "stepped-terraces", "tech": (1, 3), "climates": ["tropical", "arid"], "terrain": ["mountain", "plains", "wetland", "desert"], "style": "stepped stone terraces and pyramids", "materials": ["cut stone", "lime plaster", "painted reliefs"], "landmark": "a stepped pyramid with a fire at the top", "prompt": "stepped stone terraces and a pyramid, painted reliefs, jungle", "bed": ["stone echo"]},
    {"id": "tent-city", "tech": (0, 3), "terrain": ["desert", "plains"], "style": "great woven tents that move with the seasons", "materials": ["felt", "woven wool", "poles"], "landmark": "the council tent, large as a hall", "prompt": "camp of large woven tents, patterned fabric, poles and ropes", "bed": ["flapping canvas"]},
    {"id": "basalt-fortress", "tech": (0, 4), "terrain": ["volcanic", "mountain"], "style": "black basalt walls and forge-towers", "materials": ["basalt", "obsidian", "bronze"], "landmark": "a forge-tower built over a lava vent", "prompt": "black basalt fortress walls, forge towers glowing", "bed": ["hammering forges"]},
    {"id": "fungus-towers", "tech": (0, 5), "terrain": ["cavern"], "style": "houses hollowed out of giant fungi", "materials": ["fungus flesh", "chitin", "glow-moss"], "landmark": "the oldest mushroom, hollowed into a hall", "prompt": "houses hollowed into giant mushrooms, glowing caps, rope ladders", "bed": ["soft drips"]},
]

# ----------------------------------------------------------------------------------------------- civilization
GOVERNANCE = [
    {"id": "elder-council", "tech": (0, 3), "body": "the Elders", "what": "a council of the oldest people"},
    {"id": "temple", "tech": (0, 5), "body": "the Temple", "what": "priests who keep the calendar and the law"},
    {"id": "crown", "tech": (1, 4), "body": "the Crown", "what": "a hereditary monarch and court"},
    {"id": "empire", "tech": (1, 5), "body": "the Throne", "what": "an emperor ruling distant provinces"},
    {"id": "merchant-republic", "tech": (2, 5), "body": "the Exchange", "what": "the richest trading houses"},
    {"id": "guild-federation", "tech": (2, 5), "body": "the Guilds", "what": "craft guilds that share power"},
    {"id": "clan-mothers", "tech": (0, 5), "body": "the Clan Mothers", "what": "the eldest women of each clan"},
    {"id": "readers", "tech": (2, 6), "body": "the Readers", "what": "scholars who hold the only libraries"},
    {"id": "wardens", "tech": (1, 6), "body": "the Wardens", "what": "an old council that keeps one vital thing (water, light, the walls)"},
    {"id": "board", "tech": (5, 7), "body": "the Board", "what": "a company that owns the city"},
    {"id": "steward", "tech": (6, 7), "body": "the Steward", "what": "a governing machine nobody remembers building"},
    {"id": "crew-council", "tech": (7, 7), "body": "the Crew Council", "what": "descendants of the original crew"},
    {"id": "lottery", "tech": (2, 7), "body": "the Lot", "what": "citizens chosen by lottery to rule for a year"},
]

ECONOMY = [
    {"id": "fishing", "terrain": ["coast", "islands", "wetland", "seafloor"], "what": "fishing and smoking fish", "job": "net-mender"},
    {"id": "salt", "terrain": ["desert", "plains", "coast"], "climates": ["arid", "temperate", "cold-temperate"], "what": "cutting and trading salt", "job": "salt-cutter"},
    {"id": "ice", "climates": ["polar", "alpine"], "what": "ice harvesting and whale-oil", "job": "ice-cutter"},
    {"id": "spice", "climates": ["tropical"], "what": "spice, dye and timber", "job": "dye-maker"},
    {"id": "mining", "terrain": ["mountain", "volcanic", "cavern"], "climates": ["polar", "alpine", "volcanic", "subterranean", "cold-temperate", "temperate", "arid"], "what": "mining ore and gems", "job": "miner"},
    {"id": "glass", "terrain": ["desert", "volcanic"], "tech_min": 1, "what": "glassmaking", "job": "glassblower"},
    {"id": "herding", "terrain": ["plains", "mountain", "desert"], "climates": ["temperate", "cold-temperate", "alpine", "arid", "polar"], "tech_max": 5, "what": "herding and wool", "job": "herder"},
    {"id": "fungus", "terrain": ["cavern"], "what": "fungus farming and spore-dyes", "job": "spore-farmer"},
    {"id": "water", "climates": ["arid"], "what": "selling water", "job": "well-keeper"},
    {"id": "lamp-oil", "tech_min": 1, "tech_max": 4, "what": "pressing lamp oil", "job": "lamplighter"},
    {"id": "clockwork", "tech_min": 3, "tech_max": 5, "what": "clockwork and instruments", "job": "clockmaker"},
    {"id": "factory", "tech_min": 4, "tech_max": 5, "what": "mills and factories", "job": "mill-hand"},
    {"id": "data", "tech_min": 6, "what": "data and attention", "job": "data-runner"},
    {"id": "air", "climates": ["artificial"], "what": "air, water and farm-deck rations", "job": "air-tech"},
    {"id": "sky-trade", "terrain": ["sky"], "tech_min": 2, "what": "sky-ship trade between islands", "job": "rigger"},
    {"id": "pearls", "terrain": ["seafloor"], "what": "pearls and deep-water salvage", "job": "salvage diver"},
    {"id": "memory", "magic_min": 2, "what": "buying and selling memories", "job": "memory-broker"},
    {"id": "pilgrims", "what": "pilgrims and the inns that feed them", "job": "innkeeper"},
]

CULTURE_VALUES = {
    "remembrance": {"ritual": "the names of the dead are read aloud at every meal", "taboo": "throwing away anything with writing on it", "art": "memory quilts sewn from the clothes of the dead", "colour": "#7a5ab0"},
    "hospitality": {"ritual": "any stranger is fed before they are asked their name", "taboo": "closing a door on a guest", "art": "songs sung only for guests", "colour": "#d08040"},
    "silence": {"ritual": "one day each month when nobody speaks", "taboo": "shouting under a roof", "art": "hand-speech poetry", "colour": "#8aa0b0"},
    "debt": {"ritual": "debts are tied as knots in a cord worn at the wrist", "taboo": "forgiving a debt nobody asked you to forgive", "art": "knot-work", "colour": "#a04030"},
    "craft": {"ritual": "every child makes one object that is buried with them", "taboo": "buying what you could make", "art": "inlay and carving", "colour": "#b08a40"},
    "light": {"ritual": "a lamp is lit for every birth and kept burning for a year", "taboo": "letting a flame die untended", "art": "lantern-cutting and shadow plays", "colour": "#e0a050"},
    "ancestors": {"ritual": "ancestors are asked before any marriage, harvest or war", "taboo": "speaking ill of the dead", "art": "ancestor masks", "colour": "#c04a3a"},
    "freedom": {"ritual": "on one night a year any adult may leave forever, no questions asked", "taboo": "building a wall without a gate", "art": "kites with messages written on them", "colour": "#40a0c0"},
    "order": {"ritual": "every citizen's day is written in a public ledger", "taboo": "being late", "art": "clockwork music boxes", "colour": "#5a6a7a"},
    "curiosity": {"ritual": "every child must ask one question the elders cannot answer before they come of age", "taboo": "burning a book", "art": "star-maps and drawn maps of unknown places", "colour": "#4a8ad0"},
    "music": {"ritual": "every street sings at the change of shift", "taboo": "silence at a funeral", "art": "bells and wind-harps", "colour": "#c060a0"},
    "patience": {"ritual": "trees are planted for grandchildren never met", "taboo": "harvesting before the elders say", "art": "slow-grown living sculpture", "colour": "#5a9a5a"},
}
PHONOLOGY = {
    "soft":     {"on": ["l", "m", "n", "s", "v", "th", "r", "h", "", "el", "ys"], "nu": ["a", "e", "i", "o", "ae", "ia", "ei"], "co": ["", "n", "l", "s", "th", "r"]},
    "hard":     {"on": ["k", "g", "d", "t", "br", "kr", "dr", "st", "b", "gr"], "nu": ["a", "o", "u", "e", "au", "ar"], "co": ["k", "rd", "g", "n", "sk", "x", "rn", "t"]},
    "sibilant": {"on": ["s", "sh", "z", "ch", "t", "sev", "m"], "nu": ["i", "a", "e", "o", "ai"], "co": ["sh", "z", "s", "n", "th", ""]},
    "liquid":   {"on": ["l", "r", "w", "v", "el", "ar", "fl", "c"], "nu": ["e", "a", "o", "i", "ea"], "co": ["l", "r", "n", "s", ""]},
}
PLACE_PARTS = (["salt", "ash", "glass", "tide", "frost", "dun", "cinder", "reed", "stone", "mist", "bell", "lamp", "thorn", "gull", "brine", "hollow", "pale", "rook", "wren", "flint"],
               ["reach", "mere", "hollow", "fall", "holm", "wick", "gate", "deep", "stair", "moor", "haven", "spire", "ford", "crag", "well"])
COMMON_WORDS = {"babe", "baby", "boob", "butt", "dick", "piss", "poop", "porn", "sexy", "cunt", "twat", "arse", "dumb", "lame", "fool", "the", "sea", "tar", "tea", "son", "sun", "led", "red", "her", "him", "his", "she", "lie", "law", "low", "war", "wire", "ran", "run", "tan", "ten", "tin", "ton", "sin", "son", "dark", "dead", "hell", "kill", "rape", "nazi", "slut", "shit", "fuck", "damn", "bran", "brat", "grim", "grub", "drug", "gun", "guns", "toad", "stab", "slain", "slave"}
BLOCKLIST = {"hogwarts", "gondor", "mordor", "narnia", "westeros", "tatooine", "hyrule", "arrakis", "asgard", "gotham", "rivendell", "naboo",
             "pandora", "azeroth", "tamriel", "skyrim", "midgard", "atlantis", "wakanda", "zion", "rapture", "arda", "eldia", "kanto", "sodor",
             "morrow", "halloway", "lotus", "tamsin", "oriel", "edda", "konoha", "camelot", "avalon", "valhalla", "olympus", "neverland", "wonderland"}

# ----------------------------------------------------------------------------------------------- supernatural rules
SUPERNATURAL = [
    {"id": "mundane", "natural": True, "magic": (0, 0), "genres": ["mystery", "emotional", "scifi", "philosophical", "horror"], "rule": "Nothing here is magic. The uncanny lives in one old story everyone half believes.", "cost": "belief has its own price: people arrange their lives around the story", "visual": "nothing visible; an old mural everyone avoids looking at", "anomaly": "everyone in {world} avoids {landmark}, and nobody can say why"},
    {"id": "true-names", "magic": (2, 3), "genres": ["dark-fantasy", "myth-history", "mystery"], "rule": "Speaking someone's true name calls them to you across any distance.", "cost": "each calling erases one memory of the caller's own", "visual": "the name hangs in the air as faint light", "anomaly": "nobody in {world} tells a stranger their real name"},
    {"id": "late-shadows", "natural": True, "magic": (1, 3), "genres": ["horror", "dark-fantasy", "mystery"], "rule": "Shadows move a second behind their owners, and remember what their owners did.", "cost": "a person who loses their shadow loses their past", "visual": "shadows lagging behind people", "anomaly": "every shadow in {world} moves a second late"},
    {"id": "tide-dead", "magic": (1, 3), "terrain": ["coast", "islands", "wetland"], "genres": ["horror", "emotional", "myth-history"], "rule": "One night a year the tide brings the dead back to the shore; they cannot cross dry land.", "cost": "the living who follow them into the water do not come back", "visual": "pale figures standing in the shallows at night", "anomaly": "on one night a year, {people} sit on the shore and talk to the sea"},
    {"id": "mood-weather", "natural": True, "magic": (2, 3), "climates": ["temperate", "cold-temperate", "tropical"], "governance": ["crown", "empire", "clan-mothers", "temple"], "genres": ["emotional", "dark-fantasy", "myth-history"], "rule": "The weather follows the ruler's feelings.", "cost": "a ruler may never grieve in public", "visual": "the sky changing with a face", "anomaly": "it has not stopped raining in {world} since the ruler's child died", "weather": ["rain", "drizzle", "storm", "monsoon", "thunderstorm", "mist"]},
    {"id": "binding-word", "magic": (1, 3), "genres": ["dark-fantasy", "myth-history", "comedy-adventure"], "rule": "A promise spoken aloud binds; breaking it turns the breaker to stone.", "cost": "the stone people stand in the square, and their families still visit them", "visual": "a square full of stone figures", "anomaly": "the main square of {world} is crowded with stone people"},
    {"id": "bottled-light", "magic": (2, 3), "genres": ["dark-fantasy", "philosophical", "mystery"], "rule": "Light can be bottled and spent like money.", "cost": "poor districts are dark; a city that spends all its light forgets the day", "visual": "jars of light on market stalls", "anomaly": "half of {world} is dark because it sold its light"},
    {"id": "shared-dream", "natural": True, "magic": (1, 3), "genres": ["horror", "philosophical", "mystery"], "rule": "Everyone in the town dreams the same dream each night.", "cost": "whoever dreams something different is exiled", "visual": "everyone waking at the same moment", "anomaly": "every person in {world} dreamed the same dream last night"},
    {"id": "song-stone", "magic": (2, 3), "genres": ["myth-history", "comedy-adventure", "emotional"], "rule": "Stone can be sung into shape.", "cost": "a singer who builds loses their voice for a year", "visual": "stone flowing like clay under a song", "anomaly": "the walls of {world} were sung, not built"},
    {"id": "slow-centre", "natural": True, "magic": (2, 3), "genres": ["philosophical", "scifi", "emotional"], "rule": "Time runs slower the nearer you live to the centre.", "cost": "those at the centre outlive everyone they love", "visual": "rain falling slowly near the centre", "anomaly": "in the middle of {world}, rain falls slowly"},
    {"id": "dilation-core", "magic": (0, 1), "tech_min": 7, "genres": ["scifi", "philosophical"], "rule": "Near the core, time runs slower (a physics effect the founders built around).", "cost": "core workers outlive their families", "visual": "clocks disagreeing between decks", "anomaly": "no two clocks in {world} agree"},
    {"id": "rewritten-record", "magic": (0, 1), "tech_min": 6, "genres": ["scifi", "mystery", "horror"], "rule": "The city's machine rewrites the public record every night.", "cost": "nobody can prove what happened yesterday", "visual": "signs and screens changing overnight", "anomaly": "nobody in {world} agrees what happened yesterday"},
    {"id": "signal-below", "natural": True, "magic": (0, 1), "tech_min": 5, "genres": ["scifi", "horror", "mystery"], "rule": "A signal has repeated from deep below for forty years; nobody has answered it.", "cost": "people who listen too long begin to hum it", "visual": "old speakers crackling", "anomaly": "a signal has come from under {world} every night for forty years"},
    {"id": "unhappy-maps", "natural": True, "magic": (1, 3), "genres": ["comedy-adventure", "dark-fantasy", "myth-history"], "rule": "Maps redraw themselves when the land is unhappy.", "cost": "travellers who trust an old map are never seen again", "visual": "ink moving on a map", "anomaly": "no two maps of {world} agree"},
    {"id": "fading-names", "natural": True, "magic": (1, 2), "genres": ["horror", "emotional", "series"], "rule": "Names nobody speaks fade from stone and paper.", "cost": "forgotten people fade too", "visual": "letters fading from a gravestone", "anomaly": "the oldest gravestones of {world} are blank"},
    {"id": "reflection-folk", "magic": (1, 3), "genres": ["horror", "dark-fantasy", "mystery"], "rule": "A second people lives behind every still surface and copies us, nearly.", "cost": "if you look too long, they copy you better than you do", "visual": "a reflection a heartbeat out of step", "anomaly": "every mirror in {world} is covered"},
    {"id": "frozen-season", "natural": True, "magic": (1, 3), "genres": ["emotional", "dark-fantasy", "philosophical"], "rule": "The season stopped turning, and has been the same for two hundred years.", "cost": "nothing that needs another season can grow", "visual": "the same leaves never falling", "anomaly": "it has been the same season in {world} for two hundred years"},
    {"id": "sung-isles", "magic": (2, 3), "terrain": ["sky"], "genres": ["comedy-adventure", "philosophical", "dark-fantasy"], "rule": "The islands drift apart unless they are sung together each night.", "cost": "an island nobody sings to drifts away for ever", "visual": "chains slackening when the singing stops", "anomaly": "every night the people of {world} sing their islands together"},
    {"id": "keeping-objects", "magic": (1, 3), "genres": ["emotional", "myth-history", "mystery"], "rule": "Objects keep the feelings of whoever held them last; some people can read them.", "cost": "readers slowly lose their own feelings", "visual": "a faint warmth around old tools", "anomaly": "in {world}, nobody inherits anything without having it read first"},
    {"id": "eating-rooms", "natural": True, "magic": (1, 2), "genres": ["horror"], "rule": "Some rooms eat sound; whoever goes silent inside one is never heard again.", "cost": "people hum constantly, just in case", "visual": "dust that does not move when you speak", "anomaly": "everyone in {world} hums under their breath"},
    {"id": "stars-out", "natural": True, "magic": (0, 2), "genres": ["scifi", "philosophical", "horror"], "rule": "The stars have been going out one by one for a generation.", "cost": "nobody knows; the astronomers have stopped publishing", "visual": "a sky with gaps in it", "anomaly": "there are fewer stars over {world} every year"},
]

# ----------------------------------------------------------------------------------------------- conflicts
CONFLICTS = [
    {"id": "succession", "governance": ["crown", "empire"], "name": "two heirs and one throne", "sides": ["the elder heir", "the younger heir"], "stakes": "a war nobody wants"},
    {"id": "last-well", "climates": ["arid"], "name": "the last well", "sides": ["the old families", "the newcomers"], "stakes": "who drinks"},
    {"id": "true-heresy", "governance": ["temple", "readers"], "name": "a heresy that turns out to be true", "sides": ["the keepers of the doctrine", "a young scholar"], "stakes": "what everyone has believed for centuries"},
    {"id": "fenced-commons", "economy": ["herding", "salt", "fishing", "pilgrims"], "name": "the commons fenced off", "sides": ["the rich houses", "everyone else"], "stakes": "who owns the land everyone used to share"},
    {"id": "guild-war", "governance": ["guild-federation", "merchant-republic"], "name": "a quarrel between two guilds", "sides": ["one guild", "its rival"], "stakes": "a trade secret"},
    {"id": "machine-and-people", "tech_min": 6, "name": "the machine and the people", "sides": ["the system that runs the city", "the people who live in it"], "stakes": "who decides"},
    {"id": "exiles-return", "name": "the exiles come back", "sides": ["those who stayed", "those who were sent away"], "stakes": "an old wrong"},
    {"id": "rising-water", "terrain": ["coast", "islands", "wetland"], "name": "the water is rising", "sides": ["those who would move", "those who will not leave"], "stakes": "the old town"},
    {"id": "forbidden-knowledge", "governance": ["readers", "temple", "wardens", "steward"], "name": "the forbidden archive", "sides": ["the keepers of the archive", "those who want to read it"], "stakes": "what really happened at the founding"},
    {"id": "quarantine", "tech_min": 2, "name": "the sealed district", "sides": ["the sealed district", "the rest of the city"], "stakes": "a sickness that may not exist"},
    {"id": "creature-treaty", "creature_role": ["sacred", "predator", "neighbour"], "name": "the broken treaty with the creatures", "sides": ["the people", "the {creature}"], "stakes": "the border between them"},
    {"id": "strike", "tech_min": 4, "name": "the strike", "sides": ["the workers", "the owners"], "stakes": "wages, and a secret the owners keep in the mill"},
    {"id": "rulers-secret", "name": "the rulers' secret", "sides": ["{body}", "anyone who asks questions"], "stakes": "the truth about the world itself"},
    {"id": "hunger", "climates": ["polar", "arid", "temperate", "cold-temperate", "tropical", "alpine", "volcanic", "subterranean", "underwater"], "name": "a hungry winter", "sides": ["the storehouse keepers", "the hungry"], "stakes": "who eats"},
]

# ----------------------------------------------------------------------------------------------- creatures
CREATURES = [
    {"name": "lantern-eels", "kind": "fish", "climates": ["underwater", "subterranean"], "roles": ["omen", "light source", "neighbour"], "look": "long eels with glowing spots along their sides", "sound": "soft clicking"},
    {"name": "glass-shell snails", "kind": "mollusc", "terrain": ["wetland", "coast", "forest"], "climates": ["temperate", "tropical", "cold-temperate"], "roles": ["pest", "sacred"], "look": "snails with clear glass shells", "sound": "faint chiming"},
    {"name": "lichen-stags", "kind": "deer", "climates": ["polar", "alpine", "cold-temperate"], "roles": ["sacred", "prey"], "look": "white stags with lichen growing on their antlers", "sound": "low bellows"},
    {"name": "dune-whales", "kind": "burrowing giant", "terrain": ["desert"], "roles": ["sacred", "danger"], "look": "vast grey backs breaking the sand like a sea", "sound": "deep song felt through the ground"},
    {"name": "sky-rays", "kind": "flying ray", "terrain": ["sky", "mountain"], "roles": ["beast of burden", "neighbour"], "look": "huge manta-like flyers with translucent wings", "sound": "whooshing wingbeats"},
    {"name": "rust-hounds", "kind": "machine animal", "tech_min": 4, "climates": ["temperate", "cold-temperate", "arid", "polar", "volcanic", "artificial"], "roles": ["scavenger", "danger"], "look": "dog-shaped scrap machines with lamp eyes", "sound": "clanking and whining gears"},
    {"name": "lullaby drones", "kind": "machine", "tech_min": 6, "roles": ["helper", "spy"], "look": "small hovering drones that hum old songs", "sound": "humming"},
    {"name": "blind herons", "kind": "bird", "climates": ["subterranean"], "roles": ["omen", "neighbour"], "look": "white herons with no eyes, fishing in the dark", "sound": "a single croak"},
    {"name": "cart-crabs", "kind": "crustacean", "terrain": ["coast", "desert", "islands"], "climates": ["arid", "temperate", "tropical"], "roles": ["beast of burden", "pest"], "look": "crabs as big as carts with salt-crusted shells", "sound": "clattering legs"},
    {"name": "two-tailed foxes", "kind": "fox", "terrain": ["forest", "plains"], "climates": ["temperate", "cold-temperate"], "roles": ["trickster", "sacred"], "look": "red foxes with two tails", "sound": "barks like laughter"},
    {"name": "drift-jellies", "kind": "jellyfish", "climates": ["underwater", "sky"], "roles": ["omen", "light source"], "look": "glowing jellyfish drifting in the water or the air", "sound": "none"},
    {"name": "ember-lizards", "kind": "lizard", "climates": ["volcanic", "arid"], "roles": ["pest", "light source"], "look": "small lizards with glowing cracks in their skin", "sound": "crackling"},
    {"name": "fog-hounds", "kind": "spirit animal", "magic_min": 1, "climates": ["temperate", "cold-temperate", "polar", "alpine", "tropical"], "roles": ["danger", "guardian"], "look": "hounds made of fog that only show in lamplight", "sound": "breathing with no body"},
    {"name": "hearth-cats", "kind": "cat", "tech_min": 1, "climates": ["temperate", "cold-temperate", "arid", "tropical", "alpine", "polar", "artificial"], "roles": ["neighbour", "omen"], "look": "thin cats that sleep curled around warm stones", "sound": "purring"},
    {"name": "stone-tortoises", "kind": "tortoise", "terrain": ["plains", "mountain", "desert"], "climates": ["arid", "temperate", "tropical"], "roles": ["sacred", "beast of burden"], "look": "tortoises so old their shells are covered in moss and carvings", "sound": "slow scraping"},
    {"name": "spore-goats", "kind": "goat", "climates": ["subterranean"], "roles": ["livestock"], "look": "pale goats with glowing fungus in their fleece", "sound": "bleating echoes"},
    {"name": "hull-barnacles", "kind": "colony", "climates": ["artificial", "underwater"], "tech_min": 6, "roles": ["pest"], "look": "glowing barnacles that eat metal", "sound": "crunching"},
    {"name": "cloud-sheep", "kind": "sheep", "climates": ["alpine", "sky"], "roles": ["livestock", "neighbour"], "look": "sheep with fleece so light they float on a tether", "sound": "bleating"},
    {"name": "reed-wardens", "kind": "heron-like bird", "terrain": ["wetland", "coast"], "climates": ["temperate", "tropical", "cold-temperate"], "roles": ["guardian", "sacred"], "look": "tall grey wading birds with crests like crowns", "sound": "a call like a horn"},
]

# light sources by technology level; magical and natural sources join when the world allows them
LIGHT_BY_TECH = {0: ["torches", "fire pits"], 1: ["oil lamps", "torches"], 2: ["oil lamps", "candles", "torches"], 3: ["oil street lamps", "candles", "lanterns"],
                 4: ["gaslight", "arc lamps", "oil lamps"], 5: ["electric bulbs", "street lights", "neon signs"], 6: ["neon signs", "holographic signs", "LED strips"],
                 7: ["panel light", "light lines in the floor", "reactor glow"]}
LIGHT_EXTRA = {"magic": ["spell-lamps", "bottled light"], "subterranean": ["glow-moss"], "underwater": ["bioluminescence"], "volcanic": ["lava glow"]}
LIGHT_COLOUR = {"torches": "#e07a30", "fire pits": "#e07a30", "oil lamps": "#e0a050", "candles": "#f0c070", "oil street lamps": "#e0a050", "lanterns": "#e8b060",
                "gaslight": "#e8d090", "arc lamps": "#e8f0ff", "electric bulbs": "#f0e0b0", "street lights": "#f0a040", "neon signs": "#e040a0",
                "holographic signs": "#40e0d0", "LED strips": "#a0d0ff", "panel light": "#d8e8f0", "light lines in the floor": "#60c0e0", "reactor glow": "#80a0ff",
                "spell-lamps": "#b080f0", "bottled light": "#f0e890", "glow-moss": "#6ac0a0", "bioluminescence": "#40d0b0", "lava glow": "#e04a20"}
TOD = {"dawn": ("cool blue shadows warming to pink on the horizon", "#3a3a5a"), "day": ("full daylight, short shadows", "#4a4a4a"),
       "golden-hour": ("low golden sun, long shadows", "#4a3020"), "dusk": ("violet dusk, lamps coming on", "#2a2040"), "night": ("night, deep shadows, practical lights only", "#0b0d14")}
CLOTHING_BY_CLIMATE = {"polar": ["furs", "felted wool", "oiled leather"], "alpine": ["thick wool", "felt", "sheepskin"], "arid": ["linen", "gauze", "undyed cotton"],
                       "tropical": ["light cotton", "palm fibre", "silk"], "temperate": ["wool", "linen", "leather"], "cold-temperate": ["dark wool", "oilcloth", "leather"],
                       "subterranean": ["fungus leather", "felt", "spider silk"], "underwater": ["kelp weave", "sharkskin", "sealed suits"], "sky": ["windcloth", "silk", "leather harness"],
                       "artificial": ["synthetic weave", "pressure fabric", "recycled cotton"], "volcanic": ["ash-grey wool", "fire-proof leather", "obsidian beads"]}
SILHOUETTE_BY_TECH = {0: "draped hides and wrapped cloth", 1: "wrapped tunics and shawls", 2: "layered tunics, cloaks and belts", 3: "doublets, long skirts, cloaks and wide hats",
                      4: "high collars, waistcoats, long coats", 5: "tailored jackets and practical work clothes", 6: "layered techwear with glowing trims", 7: "fitted suits and soft harnesses"}
HAIR = ["auburn hair", "silver hair", "brown hair", "red hair", "blond hair", "dark brown hair", "white hair", "copper hair", "grey hair", "black hair"]
EYES = ["brown eyes", "grey eyes", "amber eyes", "blue eyes", "hazel eyes", "dark eyes", "violet eyes", "green eyes"]

HISTORY = {
    "founding": ["{people} came to {geo_short} {years} years ago, following {reason}.", "{world} was founded {years} years ago by {founder}, who {founder_deed}."],
    "reasons": ["the last of the herds", "a star that fell here", "a song only the founder could hear", "a map that later proved false", "the river", "a promise to someone who died on the way"],
    "founder_deeds": ["built the first {landmark_short}", "made the first bargain with the land", "was never buried, because nobody found the body", "wrote the first law on the wall that still stands"],
    "golden": ["For two hundred years {world} grew rich on {economy}.", "{body_cap} kept the peace for centuries, and {world} grew proud."],
    "catastrophe": ["{years2} years ago came {event}. {body_cap} have spoken of it only once since.", "Then, {years2} years ago, came {event}, and the old records stop."],
}

HIDDEN = [
    {"secret": "{landmark_cap} was built to keep something in, not out.", "clues": ["the locks on {landmark_short} are on the outside", "the oldest songs end on the word 'stay'", "{creature} will not go near it"]},
    {"secret": "{body_cap} have been the same people for {years} years; they do not age, and they do not want anyone to notice.", "clues": ["an old painting of {body} shows faces still seen today", "no member of {body} has ever been seen to eat", "their names are in the founding records"]},
    {"secret": "The {creature} are what is left of the first people who lived here.", "clues": ["the {creature} gather at the old graves", "{people} children can sometimes understand them", "the founding records count two peoples, then one"]},
    {"needs_natural": True, "secret": "What everyone in {world} calls natural is not: {anomaly}. {body_cap} cause it on purpose, and the reason is written in a room nobody may enter.", "clues": ["a locked room in {landmark_short}", "an old record with the dates cut out", "the anomaly stopped once, for one day, when {body} were away"]},
    {"secret": "There was another city here before {world}, and its people never left; they live beneath {geo_landmark}.", "clues": ["warm air rises from cracks in the floors", "doors appear on old maps where there are walls today", "some nights, footsteps under the streets"]},
    {"secret": "The founder did not die. The founder became {geo_landmark}, and is still listening.", "clues": ["touch {geo_landmark} and it is warm", "the founder's grave is empty", "{people} greet {geo_landmark} every morning without knowing why"]},
]

ROLE_TEMPLATES = [
    {"role": "the one who never knew", "want": "to understand what everyone else accepts", "fear": "that the old story is true", "speech": "plain, quick, curious"},
    {"role": "the keeper of the secret", "want": "to keep {world} as it is", "fear": "what happens if the secret gets out", "speech": "slow, formal, never quite answers"},
    {"role": "the one who pushes back", "want": "to win {conflict}", "fear": "being forgotten", "speech": "sharp, funny, impatient"},
    {"role": "the elder who remembers", "want": "to tell someone before it is too late", "fear": "being right about the past", "speech": "rambling, warm, suddenly precise"},
]
