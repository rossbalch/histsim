"""The plan of one of the history's settlements: what its land, its people and its realm make of it, drawn by
`townplan`. Reading the history (`spec_of`, under the runner's lock) is kept apart from drawing (`draw`, which takes
a few seconds for a large town and needs no lock)."""

from __future__ import annotations

import json
import math
import threading
import zlib
from collections import OrderedDict

import numpy as np

from . import townplan

MOST = 9000          # the most people a plan draws: of a greater city, its old heart
KEEP = 8             # plans remembered

# words a town makes its street and quarter names of, in its own language (those the language has)
NOUNS = ("river", "stone", "mountain", "earth", "sea", "tree", "sun", "water", "fire", "horse", "bird", "wind", "salt",
         "gold", "iron", "fish", "house", "road", "hill", "snow", "moon", "star", "wolf", "field", "wood", "dog",
         "bread", "seed", "night", "day", "king", "mother", "father", "old", "new", "red", "white", "black")
ACCENTS = ("#8f3b2f", "#2f6a86", "#5c7a34", "#7b3f6e", "#b0792a", "#2f7a6a", "#a8452f", "#44588f")
SAID = {"lanes": "winding lanes", "courts": "houses round courts", "grid": "streets laid out square",
        "rings": "rings about a common", "halls": "great halls", "domes": "domed snow houses"}
GROUND = {"plain": "level ground", "hills": "hills", "mountain": "a mountain valley", "canyon": "a canyon",
          "dunes": "dune country", "cavern": "caverns under the mountain"}

_drawn: OrderedDict = OrderedDict()
_drawn_lock = threading.Lock()


def _hash(*parts) -> int:
    return zlib.crc32(":".join(str(p) for p in parts).encode())


def coast_bearing(bundle, lat: float, lon: float) -> float | None:
    """Which way the sea lies from a place (a compass bearing), or None if there is none close by."""
    size = bundle.manifest["raster"]
    wide, high = size["width"], size["height"]
    water = np.asarray(bundle["raster_water"]).reshape(high, wide)
    cx, cy = int((lon + 180) / 360 * wide) % wide, min(max(int((90 - lat) / 180 * high), 0), high - 1)
    narrow = max(math.cos(math.radians(lat)), 0.2)
    for reach in (2, 4, 8, 16, 32):
        ys = np.arange(max(cy - reach, 0), min(cy + reach + 1, high))
        dx = np.arange(-int(reach / narrow), int(reach / narrow) + 1)
        sea = water[np.ix_(ys, (cx + dx) % wide)] == 1
        if sea.sum() >= max(3, reach):
            north = float((sea * (cy - ys)[:, None]).sum())
            east = float((sea * (dx * narrow)[None, :]).sum())
            if north or east:
                return round(math.degrees(math.atan2(east, north)) % 360, 1)
    return None


def _tradition(seed: int, family: int, temp: float, rain: float, delving: bool) -> str:
    """How a people builds: its language family's way, as far as the land allows."""
    if delving:
        return "lanes"
    if temp < -6:
        return "domes"
    if temp < 3:
        ways = ("halls", "halls", "lanes", "grid")
    elif temp > 18 and rain < 400:
        ways = ("courts", "courts", "courts", "grid", "lanes")
    elif temp > 21 and rain > 1400:
        ways = ("rings", "rings", "lanes", "courts")
    else:
        ways = ("lanes", "lanes", "lanes", "courts", "grid", "rings", "halls")
    return ways[_hash(seed, "tradition", family) % len(ways)]


def _words(tongues, language: int, seed: int) -> list[str]:
    meanings = [m for m in NOUNS if m in tongues._at]
    if language < 0 or not meanings:
        return []
    plain = [w for w in tongues.words(language, meanings) if w]
    order = np.random.default_rng(seed).permutation(len(plain))
    out: list[str] = []
    short = ""
    for i in order:
        word = short + plain[int(i)]
        if len(word) < 4:                        # (two short words make one name)
            short = word
            continue
        short = ""
        name = word[:1].upper() + word[1:]
        if name not in out:
            out.append(name)
    return out[:16]


def past_of(sim, settlement: int, year: int) -> tuple[int, float, int, int]:
    """What the history remembers of a place up to a year: when it was first lived in, the most who lived there,
    and the people and language that founded it."""
    founded, peak, species, language = year, 0.0, -1, -1
    for when in sorted(sim.frames):
        if when > year:
            break
        frame = sim.frames[when]
        here = np.flatnonzero(frame["places"]["id"] == settlement)
        if not len(here):
            continue
        k = int(here[0])
        peak = max(peak, float(frame["places"]["size"][k]))
        if species < 0:
            row = int(frame["places"]["row"][k])
            pop = frame["pop"][:, row]
            if pop.sum() > 0:
                founded, species = when, int(np.argmax(pop))
                language = int(frame["language"][species, row])
    return founded, peak, species, language


def spec_of(runner, settlement: int, year: int | None = None) -> tuple[dict, dict]:
    """(what to draw, what to say about it) for a lived-in settlement of the shown history. Call under runner.lock."""
    sim = runner._need()
    frame = runner.frame_at(year)
    places = frame["places"]
    here = np.flatnonzero(places["id"] == settlement)
    if not len(here):
        raise ValueError("nobody lives there in that year: only lived-in places have a plan")
    k = int(here[0])
    row, people, name = int(places["row"][k]), float(places["size"][k]), places["name"][k]
    name = name or f"Settlement {settlement}"
    world = sim.world

    pop = frame["pop"][:, row]
    species = int(np.argmax(pop)) if pop.sum() > 0 else int(sim.settlements.species[settlement])
    language = int(frame["language"][species, row])
    kind = next((s for s in runner.scenario.species if s["name"] == sim.species[species]), {})
    under = 0.0
    if frame.get("mining") is not None and pop.sum() > 0:
        under = float((frame["mining"]["under"][:, row] / 255.0 * pop).sum() / pop.sum())

    temp, rain = float(world.temp_year[row]), float(world.rain_year[row])
    relief_m, river = float(world.relief_m[row]), float(world.river_q[row]) >= 40
    lat, lon = float(world.lat[row]), float(world.lon[row])
    coast = coast_bearing(runner.bundle, lat, lon) if world.coast[row] else None
    if under > 0.5:
        relief, coast = "cavern", None
    elif relief_m > 900:
        relief = "mountain"
    elif rain < 250 and relief_m > 350 and river:
        relief = "canyon"
    elif rain < 150 and temp > 15:
        relief = "dunes"
    elif relief_m > 300:
        relief = "hills"
    else:
        relief = "plain"

    woods = frame.get("part_woods")
    cleared = float(woods["cleared"][row]) / 255.0 if woods else 0.0
    if relief == "cavern":
        wooded = 0.35
    elif bool(sim.woods.wooded[row]):
        wooded = 0.06 + 0.55 * (1 - cleared)
    else:
        wooded = 0.2 if rain > 600 else 0.05

    # the streets are the founders': laid their way, named in their tongue, and kept as long as the town
    founded, peak, first, tongue = past_of(sim, settlement, int(frame["year"]))
    peak = max(peak, people)
    if first < 0:
        first, tongue = species, language

    realm, capital = None, False
    if sim.kingdoms and frame.get("realms") is not None:
        owner = int(frame["realms"]["owner"][row])
        realm = owner if owner >= 0 else None
        capital = any(r.get("capital") == settlement for r in frame["realms"]["realms"])
    seed = _hash(runner.seed, "town", settlement)
    family = int(sim.tongues.l_found[tongue]) if 0 <= tongue < len(sim.tongues.l_found) else first
    tradition = _tradition(runner.seed, family, temp, rain, under > 0.5)
    shown = int(min(max(people, 40), MOST))
    most = int(min(max(peak, 40), MOST))
    spec = dict(name=name, seed=seed % (2 ** 31), population=shown, peak=most, temp=round(temp, 1), rain=round(rain),
                relief=relief, wooded=round(wooded, 3), wetland=bool(world.wetland[row] > 0.4 and relief == "plain"),
                coast=coast, river=river and relief not in ("dunes",), capital=capital,
                walls=capital or peak >= (1500 if sim.kingdoms else 3000), tradition=tradition,
                accent=ACCENTS[(realm if realm is not None else family) % len(ACCENTS)],
                words=_words(sim.tongues, tongue, seed % (2 ** 31)))
    if relief != "cavern":
        spec["hills"] = round(min(max(relief_m / 900, 0.05), 1.0), 3)
    if relief == "dunes":
        spec["oasis"] = coast is None

    about = {"id": int(settlement), "name": name, "year": int(frame["year"]), "people": int(round(people)),
             "drawn": shown, "founded": int(founded), "peak": int(round(peak)), "species": sim.species[species], "body": kind.get("body"), "capital": capital,
             "language": sim.tongues.l_name[language] if 0 <= language < len(sim.tongues.l_name) else None,
             "ground": GROUND[relief], "building": SAID[tradition], "walls": spec["walls"],
             "river": spec["river"], "coast": coast is not None}
    if tradition == "rings" and seed % 3:      # (rings about a common, but not every such town a plain round)
        spec["shape"] = "sprawl"
    return spec, about


def draw(spec: dict) -> str:
    """The plan as SVG, remembered for the next time it is asked for."""
    key = json.dumps(spec, sort_keys=True)
    with _drawn_lock:
        if key in _drawn:
            _drawn.move_to_end(key)
            return _drawn[key]
    svg = townplan.draw(spec)
    with _drawn_lock:
        _drawn[key] = svg
        while len(_drawn) > KEEP:
            _drawn.popitem(last=False)
    return svg
