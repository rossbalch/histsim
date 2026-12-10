"""Every scenario setting described once, for the app's forms (docs/app-plan.md, Phase A2 and A3).

`SECTIONS` lists the settings a scenario file may hold, section by section, with a label, a one-line help text, a type
and range, the value the engine takes when a file leaves the setting out (`default`), whether it is shown at once or
under "Advanced" (`level`), and what it needs. `SPECIES` does the same for one [[species]] entry. The app builds its
forms from these (served at /api/app/schema), so they cannot drift from what `scenario.from_dict` accepts: the tests
check that every setting the example scenarios use is here, and that every default and range is what the engine takes.

`PLANETS` and `SPECIES_TEMPLATES` are the presets a new world starts from (served at /api/app/presets), and
`new_world()` the whole scenario a new world starts with.
"""

from __future__ import annotations

import copy

from . import scenario as S

# kinds: int, number, switch, choice (choices), text, seed (a whole number with a dice button), climate (a number from
# -1 to 1, or "random"), range4 (four rising numbers), foundations (a list of foundation names), hues (a list of hues),
# knacks (a table of goods and multipliers)


def _f(key, label, kind, default, help, level="simple", **more):
    return {"key": key, "label": label, "kind": kind, "default": default, "help": help, "level": level, **more}


SECTIONS = [
    {"id": "world.build", "title": "Planet", "help": "How the planet is made: its plates, land, sea and climate. "
     "Changing these needs a new build of the world.",
     "fields": [
         _f("seed", "Planet seed", "seed", 12345, "Another number, another planet: the plates, coasts and mountains all "
            "follow from it.", min=0, max=2**31 - 1),
         _f("continents", "Land share of the crust", "number", 0.30, "How much of the crust is continental: more makes "
            "larger landmasses.", min=0.05, max=0.6, step=0.01),
         _f("time_myr", "Age of the plates", "int", 300, "How many million years the plates drift before the history "
            "starts: young worlds have fresher, sharper mountains.", min=10, max=600, step=10),
         _f("water", "Sea share", "number", None, "The share of the planet under the sea. Left empty, the sea fills the "
            "basins the plates made (about 65 to 70 %).", min=0.3, max=0.95, step=0.01, optional=True),
         _f("radius_km", "Planet radius (km)", "number", None, "The planet's size. Earth's is 6371 km; a larger planet "
            "has more room and larger cells.", min=3000, max=12000, step=50, optional=True),
         _f("tilt_deg", "Axial tilt (degrees)", "number", None, "How far the planet leans: more tilt, stronger seasons. "
            "Earth's is 23.44.", min=0, max=60, step=0.5, optional=True),
         _f("temperature", "Warmth", "climate", None, "Colder or warmer than Earth: -1 an ice world, +1 a hot one, or "
            "random (drawn from the seed).", min=-1, max=1, step=0.05, optional=True),
         _f("rainfall", "Rainfall", "climate", None, "Drier or wetter than Earth: -1 a desert world, +1 a very wet one, "
            "or random.", min=-1, max=1, step=0.05, optional=True),
         _f("climate_shape", "Spread of random climates", "number", None, "When warmth or rainfall is random: how far "
            "the draws stray from Earth's (higher stays nearer).", "advanced", min=0.05, max=100, step=0.05,
            optional=True),
         _f("history_cells", "Plate mesh cells", "int", 20000, "Detail of the plate simulation.", "advanced",
            min=2000, max=2000000, step=1000),
         _f("detail_cells", "Detail cells", "int", 640000, "Detail of the finished land. More is slower to build and "
            "needs more memory.", "advanced", min=10000, max=20000000, step=10000),
         _f("sim_cells", "History cells", "int", 160000, "Places the history runs on. More is finer but slower; no "
            "more than the detail cells.", "advanced", min=1000, max=5000000, step=1000),
     ]},
    {"id": "time", "title": "History", "help": "How long the history runs, and its own chance.",
     "fields": [
         _f("years", "Years of history", "int", 4000, "How long a run lasts.", min=1, max=100000, step=100),
         _f("seed", "History seed", "seed", 1, "Another number, another history on the same planet.", min=0,
            max=2**31 - 1),
         _f("snapshot_every", "Years between snapshots", "int", 50, "How often the history is recorded for looking back.",
            "advanced", min=1, max=1000),
     ]},
    {"id": "farming", "title": "Farming", "help": "Farming is invented in a few hearths and spreads from them.",
     "fields": [
         _f("hearth_rate", "Invention", "number", 1.0, "How readily farming is invented; 0: never.", "advanced",
            min=0, max=10, step=0.1),
         _f("spread_rate", "Spread", "number", 1.0, "How fast it passes to neighbours.", "advanced", min=0, max=10,
            step=0.1),
     ]},
    {"id": "trade", "title": "Trade", "help": "Routes between settlements. Borrowed words, goods and plagues travel them.",
     "fields": [_f("enabled", "Trade", "switch", True, "Settlements trade along routes over land and sea.")]},
    {"id": "seafaring", "title": "Seafaring", "help": "Boats, then ships, are invented and spread.",
     "fields": [
         _f("enabled", "Seafaring", "switch", False, "Peoples invent better boats and ships, and reach farther over the "
            "sea. Off: the same short crossings for ever."),
         _f("rate", "Pace", "number", 1.0, "How readily better ships are invented.", "advanced", min=0, max=10,
            step=0.1, needs="seafaring.enabled"),
     ]},
    {"id": "kingdoms", "title": "Realms", "help": "Realms form round towns, fight, split and fall.",
     "fields": [
         _f("enabled", "Realms and wars", "switch", False, "Realms rise round towns, with rulers, wars and collapses."),
         _f("faiths", "Faiths", "switch", True, "Faiths arise and spread between peoples.", needs="kingdoms.enabled"),
         _f("rate", "Realm founding", "number", 1.0, "How readily realms form.", "advanced", min=0, max=10, step=0.1,
            needs="kingdoms.enabled"),
         _f("war", "Warfare", "number", 1.0, "How readily realms fight.", "advanced", min=0, max=10, step=0.1,
            needs="kingdoms.enabled"),
     ]},
    {"id": "politics", "title": "Politics", "help": "How realms are ruled, and how that changes.",
     "fields": [
         _f("enabled", "Politics", "switch", False, "Regimes (feudal, oligarchy, merchant, republic ...), stances "
            "(expansionist, isolationist ...), treasuries, marriages and coups.", needs="kingdoms.enabled"),
         _f("rate", "Pace", "number", 1.0, "How readily regimes and stances change.", "advanced", min=0, max=10,
            step=0.1, needs="politics.enabled"),
     ]},
    {"id": "raids", "title": "Raiding", "help": "People who live under no realm fall on the towns of those that do, "
     "out of habit, hunger, or the loss of their woods.",
     "fields": [
         _f("rate", "How often they raid", "number", 1.0, "How readily they take to raiding: 0 never, 1 usual, higher "
            "more often.", min=0, max=10, step=0.1, needs="kingdoms.enabled"),
     ]},
    {"id": "characters", "title": "Characters", "help": "Named people with traits, bonds and deeds, and their cards.",
     "fields": [
         _f("enabled", "Characters", "switch", False, "Notable people rise in the realms: rulers, heroes, scholars, "
            "villains, each with a card.", needs="kingdoms.enabled"),
         _f("rate", "Pace", "number", 1.0, "How readily notable people rise.", "advanced", min=0, max=10, step=0.1,
            needs="characters.enabled"),
     ]},
    {"id": "economy", "title": "Economy", "help": "Goods, technologies and wealth.",
     "fields": [
         _f("enabled", "Economy", "switch", False, "What places make and learn, and how trade and size follow.",
            needs="trade.enabled"),
         _f("rate", "Pace", "number", 1.0, "How readily technologies are found and spread.", "advanced", min=0, max=10,
            step=0.1, needs="economy.enabled"),
     ]},
    {"id": "mining", "title": "Mining", "help": "Deposits are dug; some peoples come to live under the mountains.",
     "fields": [
         _f("enabled", "Mining", "switch", False, "Ore, stone and gems are dug, and deep towns may grow under the "
            "mountains."),
         _f("rate", "Pace", "number", 1.0, "How readily mining is learned, and how often it goes wrong.", "advanced",
            min=0, max=10, step=0.1, needs="mining.enabled"),
     ]},
    {"id": "climate", "title": "Changing climate", "help": "The climate drifts in slow swings and long spells.",
     "fields": [
         _f("enabled", "Changing climate", "switch", False, "Slow swings and long spells of cold, warmth, drought and "
            "wet, which move peoples and topple realms."),
         _f("amplitude", "Strength", "number", 1.0, "1: about 1.6 degrees at the most; 0: none.", "advanced", min=0,
            max=5, step=0.1, needs="climate.enabled"),
         _f("anchor", "Start in the planet's own climate", "switch", False, "The history starts in the climate the "
            "planet was built with.", "advanced", needs="climate.enabled"),
     ]},
    {"id": "landchange", "title": "Changing land", "help": "Glaciers follow the climate, deltas grow, soft coasts wear.",
     "fields": [
         _f("enabled", "Changing land", "switch", False, "Glaciers advance and retreat, river deltas grow, soft coasts "
            "wear away."),
         _f("every", "Years between steps", "int", 50, "How often the land is changed (deltas and coasts every second "
            "step).", "advanced", min=10, max=200, step=10, needs="landchange.enabled"),
         _f("rate", "Pace", "number", 1.0, "Multiplies the growth of deltas and the wearing of coasts.", "advanced",
            min=0, max=10, step=0.1, needs="landchange.enabled"),
         _f("glaciers", "Glaciers", "switch", True, "Ice follows the climate (needs a changing climate).", "advanced",
            needs="landchange.enabled"),
         _f("deltas", "Deltas", "switch", True, "River deltas grow.", "advanced", needs="landchange.enabled"),
         _f("coasts", "Coasts", "switch", True, "Soft coasts wear.", "advanced", needs="landchange.enabled"),
         _f("spread", "Deltas onto the shelf", "switch", False, "Deltas build past their cell onto the shelf.",
            "advanced", needs="landchange.enabled"),
         _f("drown", "Drowning coasts", "switch", False, "Soft low coasts can wear away and drown.", "advanced",
            needs="landchange.enabled"),
     ]},
    {"id": "hazards", "title": "Natural disasters", "help": "Earthquakes, eruptions, great floods, rivers moving and "
     "sea level.",
     "fields": [
         _f("enabled", "Natural disasters", "switch", False, "Earthquakes, eruptions and great floods strike; rivers "
            "move and the sea rises and falls with the climate."),
         _f("rate", "Frequency", "number", 1.0, "How often they strike.", "advanced", min=0, max=10, step=0.1,
            needs="hazards.enabled"),
         _f("quakes", "Earthquakes", "switch", True, "", "advanced", needs="hazards.enabled"),
         _f("eruptions", "Eruptions", "switch", True, "", "advanced", needs="hazards.enabled"),
         _f("floods", "Great floods", "switch", True, "", "advanced", needs="hazards.enabled"),
         _f("rivers", "Rivers moving", "switch", True, "", "advanced", needs="hazards.enabled"),
         _f("sea", "Sea level", "switch", True, "The sea rises and falls with the climate.", "advanced",
            needs="hazards.enabled"),
         _f("sea_per_degree", "Sea rise per degree (m)", "number", 12.0, "", "advanced", min=0, max=60, step=1,
            needs="hazards.enabled"),
     ]},
    {"id": "disease", "title": "Plague and famine", "help": "Plague, famine, shortages and climate migrations.",
     "fields": [
         _f("enabled", "Plague and famine", "switch", False, "Plagues travel trade routes, famines follow bad years, "
            "and peoples move when the climate turns."),
         _f("plague", "Plague", "number", 1.0, "0: none.", "advanced", min=0, max=10, step=0.1, needs="disease.enabled"),
         _f("famine", "Famine", "number", 1.0, "0: none.", "advanced", min=0, max=10, step=0.1,
            needs="disease.enabled"),
         _f("shortage", "Shortages", "number", 1.0, "0: none.", "advanced", min=0, max=10, step=0.1,
            needs="disease.enabled"),
         _f("migration", "Climate migrations", "number", 1.0, "0: none.", "advanced", min=0, max=10, step=0.1,
            needs="disease.enabled"),
     ]},
    {"id": "magic", "title": "Magic", "help": "How much magic the world holds, and what it costs.",
     "fields": [
         _f("enabled", "Magic", "switch", True, "Magic exists, with its wonders and its catastrophes."),
         _f("abundance", "Abundance", "number", 0.5, "0 rare … 1 everywhere.", min=0, max=1, step=0.05,
            needs="magic.enabled"),
         _f("strength", "Strength", "number", 0.5, "0 faint … 1 mighty.", min=0, max=1, step=0.05,
            needs="magic.enabled"),
         _f("cost", "Cost", "number", 0.5, "0 free … 1 a ruinous strain.", "advanced", min=0, max=1, step=0.05,
            needs="magic.enabled"),
         _f("volatility", "Volatility", "number", 0.5, "0 steady … 1 prone to surges.", "advanced", min=0, max=1,
            step=0.05, needs="magic.enabled"),
     ]},
    {"id": "events", "title": "Dramatic events", "help": "Catastrophes the history may throw at its peoples.",
     "fields": [
         _f("director", "Event director", "switch", True, "Dramatic events come when a history has been quiet too "
            "long."),
     ]},
    {"id": "events.rate", "title": "How often each catastrophe comes", "help": "Multipliers on each one's usual "
     "frequency; 0 switches it off.", "level": "advanced",
     "fields": [_f(h, label, "number", 1.0, help, "advanced", min=0, max=20, step=0.5) for h, label, help in (
         ("eruption", "Eruptions", ""), ("curse_winter", "Cursed winters", ""), ("wild_surge", "Wild magic surges", ""),
         ("drought", "Droughts", ""), ("plague", "Plagues", ""),
         ("earthquake", "Earthquakes", "Near plate boundaries and volcanoes; may raise a great wave."),
         ("tsunami", "Great waves", ""), ("flood", "Floods", "Big rivers over low flat land, likelier in wet years."),
         ("sundering", "Sunderings", "Land sinks under the sea or rises from it: rare."))]},
    {"id": "languages", "title": "Languages", "help": "How the first languages are founded, and how fast they change.",
     "fields": [
         _f("origin", "First languages", "choice", "per_species", "One for everyone, one for each species, or one for "
            "each founding group.", "advanced", choices=list(S.LANGUAGE_ORIGINS)),
         _f("change_rate", "Pace of change", "number", 1.0, "How fast languages change and split.", min=0, max=5,
            step=0.1),
     ]},
    {"id": "peoples", "title": "Peoples", "help": "Which fantasy species take part, and how looks change.",
     "fields": [
         _f("looks_pace", "Pace of changing looks", "number", 1.0, "How fast looks follow a new climate: 1 usual, 0 "
            "never.", "advanced", min=0, max=20, step=0.1),
     ]},
]

SPECIES = [
    _f("id", "Id", "text", None, "A short name, unique in the world, used to refer to the species."),
    _f("name", "Name", "text", None, "As the species is called in the viewer."),
    _f("fantasy", "Fantasy species", "switch", False, "Can be left out of a run."),
    _f("body", "Build", "choice", "human", "How its faces are drawn.", choices=list(S.BODIES)),
    _f("marks", "Marks", "marks", [], "What else its people bear: horns, ears, scales and so on.", choices=list(S.MARKS)),
    _f("unique", "Made-up people", "switch", False, "Takes its name from its own language when the history begins."),
    _f("about", "About", "text", "", "A line on where and how they live."),
    _f("founders", "Founding groups", "int", 1, "Separate groups the species starts as, each with its own language.",
       min=1, max=8),
    _f("foundations", "Languages", "foundations", [], "The real languages whose sounds its founding groups' languages "
       "start from: one for all, or one per founding group.", choices=list(S.FOUNDATIONS)),
    _f("temperature_c", "Temperature (°C)", "range4", None, "Too cold below the first; happy between the middle two; "
       "too hot above the last."),
    _f("rain_mm", "Rain (mm a year)", "range4", None, "Too dry below the first; happy between the middle two; too wet "
       "above the last.", min=0),
    _f("elevation_m", "Height (m)", "range4", None, "Too low below the first; happy between the middle two; too high "
       "above the last."),
    _f("growth", "Growth", "number", 1.0, "Relative population growth.", min=0, max=5, step=0.05),
    _f("lifespan", "Lifespan (years)", "number", 60.0, "", min=1, max=2000, step=5),
    _f("clearing", "Felling woods", "number", 1.0, "How much woodland it clears (0: none). Peoples at 0.3 or less live off the woods and suffer where they are felled.",
       min=0, max=3, step=0.05),
    _f("movement", "Wandering", "number", 1.0, "How readily it moves into new land.", min=0, max=5, step=0.05),
    _f("farming", "Farming", "number", 1.0, "Leaning to take up and improve farming.", min=0, max=5, step=0.05),
    _f("seafaring", "Seafaring", "number", 1.0, "Leaning to take to the sea.", "advanced", min=0, max=5, step=0.05),
    _f("warlike", "Warlike", "number", 1.0, "Leaning to war.", "advanced", min=0, max=5, step=0.05),
    _f("magic_affinity", "Magic", "number", 0.5, "Affinity for magic.", min=0, max=1, step=0.05),
    _f("delving", "Delving", "number", 0.1, "Leaning to live under the mountains, 0 to 1.", min=0, max=1, step=0.05),
    _f("homeland", "Homeland", "latlon", None, "Where it starts, as [latitude, longitude]; left empty, where it "
       "suits best.", "advanced", optional=True),
    _f("hues", "Skin hues", "hues", [], "Unusual skin hues a founding group may carry (fantasy species have them all "
       "unless set).", "advanced", choices=list(S.HUES)),
    _f("hue_chance", "Chance of a hue", "number", 0.4, "Each founding group's chance of carrying one.", "advanced",
       min=0, max=1, step=0.05),
    _f("found_size", "Town size for realms", "number", 1.0, "Realms found at this share of the size a human town "
       "needs.", "advanced", min=0, max=5, step=0.05),
    _f("found_farming", "Farming round realms", "number", 0.3, "The farming share a town needs to found a realm.",
       "advanced", min=0, max=1, step=0.05),
    _f("unity", "Unity", "number", 0.0, "Loyalty: unrest fades faster.", "advanced", min=0, max=1, step=0.05),
    _f("span", "Reach of realms", "number", 1.0, "Below 1, a realm strains at fewer towns.", "advanced", min=0, max=5,
       step=0.05),
    _f("hold", "Holds", "number", 0.0, "Sparse peoples: the share of a clan that gathers round its densest hall.",
       "advanced", min=0, max=1, step=0.05),
    _f("town_min", "Hold size", "number", 1.0, "A hold stands at this share of the size a human town needs.",
       "advanced", min=0, max=5, step=0.05),
    _f("knacks", "Knacks", "knacks", {}, "Goods it takes to (more than 1) or not (less): a good's id or a path of the "
       "goods tree, with a multiplier.", "advanced"),
    _f("sounds", "Invented sounds", "text", "", "Without languages: the sounds of invented ones, separated by spaces.",
       "advanced"),
]

# ── presets ──────────────────────────────────────────────────────────────────────────────────────────────────────────
# Planets from the example scenarios; `world` names an example world already built with exactly these settings (the
# app can copy it rather than build it again).

PLANETS = [
    {"id": "earthlike", "name": "Earth-like", "world": "poc2",
     "help": "Mid-sized continents and oceans, a familiar climate.",
     "build": {"seed": 12345, "continents": 0.30, "time_myr": 300}},
    {"id": "broad", "name": "Broad continents", "world": "third2",
     "help": "Large landmasses with wide interiors.",
     "build": {"seed": 424242, "continents": 0.45, "time_myr": 300}},
    {"id": "scattered", "name": "Scattered lands", "world": "sixth",
     "help": "Little land, in many pieces.",
     "build": {"seed": 27182, "continents": 0.15, "time_myr": 260}},
    {"id": "young", "name": "Young mountains", "world": "seventh",
     "help": "Plates that have only begun to drift: sharp, fresh ranges.",
     "build": {"seed": 16180, "continents": 0.30, "time_myr": 80}},
    {"id": "islands", "name": "Island seas", "world": "wet",
     "help": "Eighty per cent sea: coasts, islands and seafarers.",
     "build": {"seed": 31415, "continents": 0.35, "time_myr": 120, "water": 0.8}},
    {"id": "seasons", "name": "Strong seasons", "world": "tilted",
     "help": "A 40-degree tilt: hot summers and hard winters.",
     "build": {"seed": 31415, "continents": 0.35, "time_myr": 120, "tilt_deg": 40}},
    {"id": "large", "name": "Large planet", "world": "large",
     "help": "One and a half times Earth's radius: more than twice the room.",
     "build": {"seed": 31415, "continents": 0.35, "time_myr": 120, "radius_km": 9556}},
    {"id": "boreal", "name": "Cold and wet", "world": "boreal",
     "help": "Taiga and tundra.",
     "build": {"seed": 60602, "continents": 0.35, "time_myr": 120, "temperature": -0.4, "rainfall": 0.3}},
    {"id": "frost", "name": "Ice world", "world": "frost",
     "help": "Almost all ice; a few habitable coasts.",
     "build": {"seed": 60601, "continents": 0.35, "time_myr": 120, "temperature": -0.85, "rainfall": 0.0}},
    {"id": "dune", "name": "Desert world", "world": "dune",
     "help": "Nearly all desert.",
     "build": {"seed": 60604, "continents": 0.35, "time_myr": 120, "temperature": 0.8, "rainfall": -0.85}},
    {"id": "hothouse", "name": "Hothouse", "world": "hothouse",
     "help": "Hot and green: jungle and swamp.",
     "build": {"seed": 60603, "continents": 0.35, "time_myr": 120, "temperature": 0.8, "rainfall": 0.6}},
]

# (the full detail the example worlds were built with, unless a preset's world says otherwise)
_DETAIL = {"history_cells": 20000, "detail_cells": 640000, "sim_cells": 160000}
_MEDIUM = {"detail_cells": 480000, "sim_cells": 120000}
_WORLD_DETAIL = {w: _MEDIUM for w in ("sixth", "seventh", "wet", "tilted", "boreal", "frost", "dune", "hothouse")}

SPECIES_TEMPLATES = [
    {"id": "human", "name": "Humans", "help": "Adaptable farmers and sailors, spread everywhere.",
     "species": {"id": "human", "name": "Humans", "temperature_c": [-8, 8, 26, 36], "rain_mm": [100, 500, 2000, 4500],
                 "elevation_m": [-100, 0, 1500, 4000], "growth": 1.0, "lifespan": 60, "movement": 1.0, "farming": 1.0, "clearing": 1.0,
                 "founders": 3, "delving": 0.15,
                 "knacks": {"Sea": 1.2, "Animals/Mount": 1.3, "Crops/Food": 1.1}, "magic_affinity": 0.4,
                 "foundations": ["english", "french", "polynesian"]}},
    {"id": "highland", "name": "Highland folk", "help": "Stout, long-lived delvers and herders of the mountains.",
     "species": {"id": "highland", "name": "Highland folk", "fantasy": True, "body": "stout",
                 "temperature_c": [-14, 0, 18, 28], "rain_mm": [100, 400, 1800, 3500],
                 "elevation_m": [100, 800, 3000, 5000], "growth": 0.7, "lifespan": 140, "movement": 0.5, "clearing": 0.7,
                 "farming": 0.9, "founders": 2, "delving": 0.9, "found_size": 0.2, "found_farming": 0.0,
                 "unity": 0.25, "span": 0.4,
                 "knacks": {"Minerals/Stone": 1.4, "Minerals/Metal": 1.2, "Animals/Herd/Highland stock": 1.3,
                            "Animals/Herd/Small stock": 1.2},
                 "hues": list(S.HUES), "hue_chance": 0.4, "magic_affinity": 0.3,
                 "foundations": ["russian", "japanese"]}},
    {"id": "forest", "name": "Forest folk", "help": "Slender, very long-lived dwellers of wet forests, steeped in "
     "magic.",
     "species": {"id": "forest", "name": "Forest folk", "fantasy": True, "body": "slender",
                 "temperature_c": [-2, 12, 27, 34], "rain_mm": [600, 1200, 3000, 6000],
                 "elevation_m": [-50, 0, 1200, 3000], "growth": 0.45, "lifespan": 300, "movement": 0.7, "clearing": 0.15,
                 "farming": 0.5, "founders": 2, "delving": 0.02, "found_size": 0.3, "found_farming": 0.0,
                 "unity": 0.35, "span": 0.5,
                 "knacks": {"Natural Resources/Wood": 1.4, "Crops/Medicine": 1.3, "Creatures": 1.3,
                            "Magical/Herb": 1.3},
                 "hues": list(S.HUES), "hue_chance": 0.4, "magic_affinity": 0.9,
                 "foundations": ["elvish", "sylvan"]}},
    {"id": "mountain", "name": "Mountainfolk", "help": "Big, hardy people of the high peaks, above where others "
     "can live.",
     "species": {"id": "mountain", "name": "Mountainfolk", "fantasy": True, "body": "broad", "marks": ["brow_ridge"],
                 "temperature_c": [-22, -8, 10, 20], "rain_mm": [100, 300, 1800, 3500],
                 "elevation_m": [700, 1800, 4500, 6500], "growth": 0.6, "lifespan": 90, "movement": 0.8, "clearing": 0.5,
                 "farming": 0.6, "founders": 2, "delving": 0.4, "warlike": 1.2, "found_size": 0.2,
                 "found_farming": 0.0, "unity": 0.2, "span": 0.4,
                 "knacks": {"Minerals/Stone": 1.3, "Animals/Herd/Highland stock": 1.4},
                 "hues": ["blue", "red"], "hue_chance": 0.15, "magic_affinity": 0.3,
                 "foundations": ["german", "mayan"]}},
]

FOUNDATION_NAMES = {"english": "English", "german": "German", "french": "French", "latin": "Latin",
                    "russian": "Russian", "swahili": "Swahili", "japanese": "Japanese",
                    "polynesian": "Polynesian (Hawaiian)", "mayan": "Mayan (Q'eqchi')",
                    "elvish": "Elvish (Finnish and Latin)", "sylvan": "Sylvan (Welsh)",
                    "arabic": "Arabic", "norse": "Norse (Icelandic)", "greek": "Greek", "turkish": "Turkish",
                    "hindi": "Hindi", "mandarin": "Mandarin Chinese (without tones)", "spanish": "Spanish"}


def planet_build(preset_id: str) -> dict:
    """The full [world.build] of a planet preset."""
    p = next((p for p in PLANETS if p["id"] == preset_id), None)
    if p is None:
        raise S.ScenarioError(f"no planet preset {preset_id}")
    return {**p["build"], **_DETAIL, **_WORLD_DETAIL.get(p["world"], {})}


def new_world(planet: str = "earthlike", species=("human", "highland", "forest")) -> dict:
    """The whole scenario a new world starts with (as plain data, `world.bundle` left for the library to fill): every
    part of the history switched on, on a planet preset, with species from the templates."""
    by_id = {t["id"]: t for t in SPECIES_TEMPLATES}
    return {
        "world": {"bundle": "", "build": planet_build(planet)},
        "time": {"years": 4000, "snapshot_every": 50, "seed": 1},
        "farming": {"hearth_rate": 1.0, "spread_rate": 1.0},
        "trade": {"enabled": True},
        "seafaring": {"enabled": True, "rate": 1.0},
        "kingdoms": {"enabled": True, "rate": 1.0, "war": 1.0, "faiths": True},
        "mining": {"enabled": True, "rate": 1.0},
        "climate": {"enabled": True, "amplitude": 1.0, "anchor": True},
        "landchange": {"enabled": True, "every": 50, "rate": 1.0, "spread": True, "drown": True},
        "characters": {"enabled": True, "rate": 1.0},
        "politics": {"enabled": True, "rate": 1.0},
        "raids": {"rate": 1.0},
        "economy": {"enabled": True, "rate": 1.0},
        "magic": {"enabled": True, "abundance": 0.5, "strength": 0.5, "cost": 0.5, "volatility": 0.5},
        "events": {"director": True},
        "languages": {"origin": "per_species", "change_rate": 1.0},
        "peoples": {"fantasy": "all", "looks_pace": 1.0},
        "species": [copy.deepcopy(by_id[s]["species"]) for s in species],
        "hazards": {"enabled": True},
        "disease": {"enabled": True},
    }


def schema() -> dict:
    """Everything the app's forms need, as plain data."""
    return {"sections": SECTIONS, "species": SPECIES, "foundations": [{"id": f, "name": FOUNDATION_NAMES[f]}
                                                                      for f in S.FOUNDATIONS],
            "bodies": list(S.BODIES), "hues": list(S.HUES), "marks": list(S.MARKS), "hazards": list(S.HAZARDS)}


def presets() -> dict:
    return {"planets": [{**p, "build": planet_build(p["id"])} for p in PLANETS],
            "species": SPECIES_TEMPLATES, "new_world": new_world()}
