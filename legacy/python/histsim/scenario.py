"""Reads a scenario file: the one place a user sets up a run."""

from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]   # the repository (this package sits in legacy/python)

MAGIC_DIALS = ("abundance", "strength", "cost", "volatility")
RANGES = ("temperature_c", "rain_mm", "elevation_m")
SPECIES_NUMBERS = {"growth": 1.0, "lifespan": 60.0, "movement": 1.0, "farming": 1.0, "magic_affinity": 0.5, "founders": 1,
                   "seafaring": 1.0, "warlike": 1.0, "found_size": 1.0, "found_farming": 0.3, "unity": 0.0, "span": 1.0,
                   "hold": 0.0, "town_min": 1.0, "clearing": 1.0}   # (hold, town_min: sparse peoples' holds, sim/settlements.py)
LANGUAGE_ORIGINS = ("one", "per_species", "per_founder")
# (in a scenario's foundations: one drawn from the history's seed when the history begins)
RANDOM_FOUNDATION = "random"
FOUNDATIONS = ("english", "german", "french", "latin", "russian", "swahili", "japanese", "polynesian", "mayan",
               "elvish", "sylvan",
               "arabic", "norse", "greek", "turkish", "hindi", "mandarin", "spanish")   # (sim/tongues_found.py)
# How readily the ready-made peoples fell woods, for worlds written before species had `clearing` (others: 1).
CLEARING_BY_ID = {"forest": 0.15, "highland": 0.7, "mountain": 0.5}
BODIES = ("human", "stout", "slender", "broad")      # the drawn build of a species' faces (portraits.py)
MARKS = ("pointed_ears", "long_ears", "horns", "ram_horns", "antlers", "crest", "feathers", "tusks", "brow_ridge",
         "third_eye", "slit_eyes", "scales", "markings", "mane")      # what else a people may bear (portraits.py)
HUES = ("blue", "green", "yellow", "purple", "red")  # skin hues a fantasy people may carry (sim/looks.py)
HAZARDS = ("eruption", "curse_winter", "wild_surge", "drought", "plague", "earthquake", "tsunami", "flood", "sundering")
BUILD_DEFAULTS = {"seed": 12345, "continents": 0.30, "time_myr": 300,
                  "history_cells": 20000, "detail_cells": 640000, "sim_cells": 160000}
CLIMATE_BUILD = ("temperature", "rainfall", "climate_shape")   # the climate controls (exporter/lib/climate-controls.mjs); only when given
PLANET_BUILD = {"water": (0.3, 0.95), "radius_km": (3000, 12000), "tilt_deg": (0, 60)}   # the planet options; only when given


class ScenarioError(Exception):
    """The scenario file is missing or says something that cannot be used."""


@dataclass(frozen=True)
class Scenario:
    path: Path
    bundle: Path
    build: dict
    time: dict
    magic: dict
    events: dict
    languages: dict
    farming: dict
    species: list[dict]
    trade: dict
    seafaring: dict
    kingdoms: dict
    left_out: tuple = ()          # ids of fantasy species this run goes without
    every: tuple = ()             # all the species as the file gives them
    looks_pace: float = 1.0       # how fast looks drift towards what a climate favours (0: never)
    mining: dict = None           # mining and life under the mountains (off unless the file says)
    economy: dict = None          # goods, technologies and wealth (off unless the file says; needs trade)
    climate: dict = None          # a climate that drifts and has long spells (off unless the file says)
    characters: dict = None       # named people with bonds, deeds and cards (off unless the file says; needs kingdoms)
    politics: dict = None         # regimes, stances, treasuries, marriages and coups (off unless the file says; needs kingdoms)
    hazards: dict = None          # earthquakes, eruptions, great floods, rivers moving, sea level (off unless the file says)
    disease: dict = None          # plague, famine, shortages, climate migrations (off unless the file says)
    raids: dict = None            # how readily people under no realm raid (sim/raids.py; needs kingdoms)
    landchange: dict = None       # slow land change: glaciers, river deltas, eroding coasts (off unless the file says; glaciers need [climate])


def _number(table: dict, key: str, default, where: str, low=None, high=None):
    value = table.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ScenarioError(f"{where}.{key} must be a number, not {value!r}")
    if (low is not None and value < low) or (high is not None and value > high):
        raise ScenarioError(f"{where}.{key} = {value} is outside {low} to {high if high is not None else 'any'}")
    return value


def _switch(table: dict, key: str, default: bool, where: str) -> bool:
    value = table.get(key, default)
    if not isinstance(value, bool):
        raise ScenarioError(f"{where}.{key} must be true or false")
    return value


def _knacks(given, ident) -> dict:
    """A species' knacks: goods or parts of the commodity tree it takes to (more than 1) or not (less), as
    {"Natural Resources/Wood" = 1.4, pearl = 2}. Keys are a good's id or a path (or the front of one)."""
    from .sim import commodities
    if not isinstance(given, dict):
        raise ScenarioError(f"{ident}.knacks must be a table of name = multiplier")
    out = {}
    for key, value in given.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0.1 <= value <= 4:
            raise ScenarioError(f"{ident}.knacks.{key} must be a number from 0.1 to 4")
        if key not in commodities.BY_ID and not commodities.of_path(key):
            raise ScenarioError(f"{ident}.knacks: {key} is not a good or a part of the commodity tree "
                                f"(try a path such as Crops/Spice, or an id such as saffron)")
        out[key] = float(value)
    return out


def _table(parent: dict, key: str, where: str) -> dict:
    value = parent.get(key, {})
    if not isinstance(value, dict):
        raise ScenarioError(f"[{where}] must be a section")
    return value


def _known(table: dict, allowed, where: str):
    unknown = sorted(set(table) - set(allowed))
    if unknown:
        raise ScenarioError(f"unknown setting in [{where}]: {', '.join(unknown)}")


def differences(scenario: Scenario, generator: dict) -> list[str]:
    """Where a bundle was built with other settings than the scenario asks for."""
    out = []
    for key, wanted in scenario.build.items():
        built = generator.get(key)
        if built is not None and abs(built - wanted) > 1e-9:
            out.append(f"world.build.{key} is {wanted}, but the world was built with {built}")
    return out


def choose(scenario: Scenario, fantasy) -> Scenario:
    """The scenario with only some of its fantasy species: "all", "none", or a list of their ids. The first species
    that is not fantasy takes over the founding groups, and their founding sounds, of those left out, so the world is
    as widely peopled."""
    every = list(scenario.every or scenario.species)
    fancy = [s["id"] for s in every if s["fantasy"]]
    if fantasy == "all":
        wanted = set(fancy)
    elif fantasy == "none":
        wanted = set()
    elif isinstance(fantasy, (list, tuple)) and all(isinstance(f, str) for f in fantasy):
        unknown = sorted(set(fantasy) - set(fancy))
        if unknown:
            raise ScenarioError(f"no fantasy species {', '.join(unknown)}; there are {', '.join(fancy) or 'none'}")
        wanted = set(fantasy)
    else:
        raise ScenarioError('peoples.fantasy must be "all", "none" or a list of species ids')
    out = [s for s in every if s["fantasy"] and s["id"] not in wanted]
    kept = [dict(s) for s in every if s not in out]
    if out:
        heir = next((s for s in kept if not s["fantasy"]), None)
        if heir is None:
            raise ScenarioError("leaving out fantasy species needs one species that is not fantasy")
        sounds = lambda s: [s["foundations"][g % len(s["foundations"])] for g in range(s["founders"])] if s["foundations"] else []
        mine, theirs = sounds(heir), [f for s in out for f in sounds(s)]
        heir["founders"] += sum(s["founders"] for s in out)
        if mine:
            more = theirs + mine * heir["founders"]
            heir["foundations"] = (mine + more)[:heir["founders"]]
    return replace(scenario, species=kept, left_out=tuple(s["id"] for s in out), every=tuple(every))


def read(path: Path | str) -> dict:
    """A scenario file as plain data (its tables and values, unchecked)."""
    path = Path(path).resolve()
    try:
        with path.open("rb") as handle:
            return tomllib.load(handle)
    except OSError as error:
        raise ScenarioError(f"cannot read {path}: {error}") from error
    except tomllib.TOMLDecodeError as error:
        raise ScenarioError(f"{path.name}: {error}") from error


def load(path: Path | str) -> Scenario:
    path = Path(path).resolve()
    return from_dict(read(path), path)


def from_dict(data: dict, path: Path | str | None = None, base: Path | None = None) -> Scenario:
    """A scenario from plain data, as a file holds it (from the app's forms, say), checked as `load` checks a file.
    `path`: the file it stands for (only named in messages and summaries); `base`: the folder world.bundle is relative
    to (the histsim folder unless given)."""
    path = Path(path).resolve() if path is not None else ROOT / "scenario.toml"
    if not isinstance(data, dict):
        raise ScenarioError("a scenario is a table of sections")
    _known(data, ("world", "time", "magic", "events", "languages", "farming", "species", "trade", "seafaring",
                  "kingdoms", "peoples", "mining", "economy", "climate", "characters", "politics", "landchange", "hazards", "disease",
                  "raids"), "top level")

    world = _table(data, "world", "world")
    _known(world, ("bundle", "build"), "world")
    if not isinstance(world.get("bundle"), str):
        raise ScenarioError("world.bundle must name the bundle folder")
    bundle = ((base or ROOT) / world["bundle"]).resolve()

    given = _table(world, "build", "world.build")
    _known(given, (*BUILD_DEFAULTS, *CLIMATE_BUILD, *PLANET_BUILD), "world.build")
    build = {key: _number(given, key, default, "world.build", 0) for key, default in BUILD_DEFAULTS.items()}
    for key in ("history_cells", "detail_cells", "sim_cells"):
        _number(build, key, None, "world.build", 1000)
    for key in ("seed", "time_myr", "history_cells", "detail_cells", "sim_cells"):
        if build[key] != int(build[key]):
            raise ScenarioError(f"world.build.{key} must be a whole number")
        build[key] = int(build[key])
    if not 0 < build["continents"] < 1:
        raise ScenarioError("world.build.continents is a share between 0 and 1")
    if build["time_myr"] < 10 or build["time_myr"] % 10:
        raise ScenarioError("world.build.time_myr must be a multiple of 10")
    for key in ("temperature", "rainfall"):
        if key in given:
            if given[key] == "random":
                build[key] = "random"
            else:
                build[key] = _number(given, key, None, "world.build", -1, 1)
    if "climate_shape" in given:
        build["climate_shape"] = _number(given, "climate_shape", None, "world.build", 0.05, 100)
    for key, (low, high) in PLANET_BUILD.items():
        if key in given:
            build[key] = _number(given, key, None, "world.build", low, high)

    time = _table(data, "time", "time")
    _known(time, ("years", "snapshot_every", "seed"), "time")
    time = {"years": _number(time, "years", 4000, "time", 1),
            "snapshot_every": _number(time, "snapshot_every", 50, "time", 1),
            "seed": _number(time, "seed", 1, "time", 0)}
    for key, value in time.items():
        if value != int(value):
            raise ScenarioError(f"time.{key} must be a whole number")
        time[key] = int(value)

    given = _table(data, "magic", "magic")
    _known(given, ("enabled", *MAGIC_DIALS), "magic")
    enabled = given.get("enabled", True)
    if not isinstance(enabled, bool):
        raise ScenarioError("magic.enabled must be true or false")
    magic = {"enabled": enabled, **{k: _number(given, k, 0.5, "magic", 0, 1) for k in MAGIC_DIALS}}

    given = _table(data, "events", "events")
    _known(given, ("director", "rate"), "events")
    rate = _table(given, "rate", "events.rate")
    _known(rate, HAZARDS, "events.rate")
    director = given.get("director", True)
    if not isinstance(director, bool):
        raise ScenarioError("events.director must be true or false")
    events = {"director": director, "rate": {k: _number(rate, k, 1.0, "events.rate", 0) for k in rate}}

    given = _table(data, "languages", "languages")
    _known(given, ("origin", "change_rate"), "languages")
    change = _number(given, "change_rate", 1.0, "languages", 0)
    origin = given.get("origin", "per_species")
    if origin not in LANGUAGE_ORIGINS:
        raise ScenarioError(f"languages.origin must be one of {', '.join(LANGUAGE_ORIGINS)}")

    given = _table(data, "farming", "farming")
    _known(given, ("hearth_rate", "spread_rate"), "farming")
    farming = {key: _number(given, key, 1.0, "farming", 0) for key in ("hearth_rate", "spread_rate")}

    given = _table(data, "trade", "trade")
    _known(given, ("enabled",), "trade")
    trading = given.get("enabled", True)
    if not isinstance(trading, bool):
        raise ScenarioError("trade.enabled must be true or false")

    # (both off where a file says nothing, so that a scenario written before them gives the history it always did)
    given = _table(data, "seafaring", "seafaring")
    _known(given, ("enabled", "rate"), "seafaring")
    seafaring = {"enabled": _switch(given, "enabled", False, "seafaring"),
                 "rate": _number(given, "rate", 1.0, "seafaring", 0)}

    given = _table(data, "kingdoms", "kingdoms")
    _known(given, ("enabled", "rate", "war", "faiths"), "kingdoms")
    kingdoms = {"enabled": _switch(given, "enabled", False, "kingdoms"),
                "rate": _number(given, "rate", 1.0, "kingdoms", 0), "war": _number(given, "war", 1.0, "kingdoms", 0),
                "faiths": _switch(given, "faiths", True, "kingdoms")}

    given = _table(data, "mining", "mining")
    _known(given, ("enabled", "rate"), "mining")
    mining = {"enabled": _switch(given, "enabled", False, "mining"), "rate": _number(given, "rate", 1.0, "mining", 0)}

    given = _table(data, "economy", "economy")
    _known(given, ("enabled", "rate"), "economy")
    economy = {"enabled": _switch(given, "enabled", False, "economy"), "rate": _number(given, "rate", 1.0, "economy", 0)}
    given = _table(data, "climate", "climate")
    _known(given, ("enabled", "amplitude", "anchor"), "climate")
    climate = {"enabled": _switch(given, "enabled", False, "climate"), "amplitude": _number(given, "amplitude", 1.0, "climate", 0),
               "anchor": _switch(given, "anchor", False, "climate")}
    given = _table(data, "characters", "characters")
    _known(given, ("enabled", "rate"), "characters")
    characters = {"enabled": _switch(given, "enabled", False, "characters"), "rate": _number(given, "rate", 1.0, "characters", 0)}
    if characters["enabled"] and not kingdoms["enabled"]:
        raise ScenarioError("[characters] needs realms: switch [kingdoms] on, or characters off")
    given = _table(data, "politics", "politics")
    _known(given, ("enabled", "rate"), "politics")
    politics = {"enabled": _switch(given, "enabled", False, "politics"), "rate": _number(given, "rate", 1.0, "politics", 0)}
    if politics["enabled"] and not kingdoms["enabled"]:
        raise ScenarioError("[politics] needs realms: switch [kingdoms] on, or politics off")
    if economy["enabled"] and not trading:
        raise ScenarioError("[economy] needs trade: switch [trade] on, or the economy off")
    given = _table(data, "landchange", "landchange")
    _known(given, ("enabled", "every", "rate", "glaciers", "deltas", "coasts", "spread", "drown"), "landchange")
    landchange = {"enabled": _switch(given, "enabled", False, "landchange"),
                  "every": int(_number(given, "every", 50, "landchange", 10, 200)),
                  "rate": _number(given, "rate", 1.0, "landchange", 0),
                  "glaciers": _switch(given, "glaciers", True, "landchange"),
                  "deltas": _switch(given, "deltas", True, "landchange"),
                  "coasts": _switch(given, "coasts", True, "landchange"),
                  "spread": _switch(given, "spread", False, "landchange"),
                  "drown": _switch(given, "drown", False, "landchange")}
    given = _table(data, "raids", "raids")
    _known(given, ("rate",), "raids")
    raids = {"rate": _number(given, "rate", 1.0, "raids", 0)}
    extra = {}
    for name in ("hazards", "disease"):             # free tables: `enabled` here, the rest checked by sim/<name>.py
        given = _table(data, name, name)
        for key, value in given.items():
            if not isinstance(value, (bool, int, float, str)):
                raise ScenarioError(f"{name}.{key} must be a number, a switch or a word")
        extra[name] = {**given, "enabled": _switch(given, "enabled", False, name)}
    if extra["hazards"]["enabled"]:                  # (sim/hazards.py checks its own keys)
        from .sim.hazards import check as _check_hazards
        _check_hazards(extra["hazards"])

    entries = data.get("species", [])
    if not isinstance(entries, list) or not entries:
        raise ScenarioError("the scenario needs at least one [[species]]")
    species, seen = [], set()
    for position, entry in enumerate(entries, 1):
        where = f"species {position}"
        if not isinstance(entry, dict):
            raise ScenarioError(f"{where} must be a [[species]] section")
        _known(entry, ("id", "name", "sounds", "foundations", "homeland", "fantasy", "body", "hues", "hue_chance",
                       "marks", "unique", "about",
                       "delving", "knacks", *RANGES, *SPECIES_NUMBERS),
               where)
        ident = entry.get("id")
        if not isinstance(ident, str) or not ident or ident in seen:
            raise ScenarioError(f"{where} needs an id of its own")
        seen.add(ident)
        row = {"id": ident, "name": str(entry.get("name", ident))}
        for key in RANGES:
            value = entry.get(key)
            if (not isinstance(value, list) or len(value) != 4
                    or any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in value)
                    or value != sorted(value)):
                raise ScenarioError(f"{ident}.{key} must be four numbers in rising order")
            if key == "rain_mm" and value[0] < 0:
                raise ScenarioError(f"{ident}.rain_mm cannot be negative")
            row[key] = value
        for key, default in SPECIES_NUMBERS.items():
            if key == "clearing":
                default = CLEARING_BY_ID.get(ident, default)
            row[key] = _number(entry, key, default, ident, 1 if key == "lifespan" else 0)
        if row["founders"] != int(row["founders"]) or row["founders"] < 1:
            raise ScenarioError(f"{ident}.founders must be a whole number, 1 or more")
        row["founders"] = int(row["founders"])
        # foundations: real languages whose sound style the founding groups' languages take, one per group (or one
        # for all); without them, the species' own sounds make invented ones
        found = entry.get("foundations", [])
        if isinstance(found, str):
            found = [found]
        if not isinstance(found, list) or any(not isinstance(f, str) for f in found):
            raise ScenarioError(f"{ident}.foundations must be a list of names")
        unknown = [f for f in found if f not in FOUNDATIONS and f != RANDOM_FOUNDATION]
        if unknown:
            raise ScenarioError(f"{ident}.foundations: unknown {', '.join(unknown)}; known are {', '.join(FOUNDATIONS)}")
        if found and len(found) not in (1, row["founders"]):
            raise ScenarioError(f"{ident}.foundations names {len(found)}: give one, or one per founding group "
                                f"({row['founders']})")
        row["foundations"] = found
        sounds = str(entry.get("sounds", "")).split()
        if len(sounds) < 5 and not found:
            raise ScenarioError(f"{ident}.sounds needs at least five sounds, separated by spaces")
        row["sounds"] = sounds
        home = entry.get("homeland")
        if home is not None and (not isinstance(home, list) or len(home) != 2
                or any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in home)
                or not -90 <= home[0] <= 90 or not -180 <= home[1] <= 180):
            raise ScenarioError(f"{ident}.homeland must be [latitude, longitude]")
        row["homeland"] = home
        row["fantasy"] = _switch(entry, "fantasy", False, ident)
        row["body"] = entry.get("body", "human")
        if row["body"] not in BODIES:
            raise ScenarioError(f"{ident}.body must be one of {', '.join(BODIES)}")
        marks = entry.get("marks", [])
        if not isinstance(marks, list) or any(m not in MARKS for m in marks):
            raise ScenarioError(f"{ident}.marks must be a list from {', '.join(MARKS)}")
        row["marks"] = marks
        row["unique"] = _switch(entry, "unique", False, ident)     # (named from its own tongue: sim/engine.py)
        row["about"] = str(entry.get("about", ""))
        hues = entry.get("hues", list(HUES) if row["fantasy"] else [])
        if not isinstance(hues, list) or any(h not in HUES for h in hues):
            raise ScenarioError(f"{ident}.hues must be a list from {', '.join(HUES)}")
        row["hues"] = hues
        row["hue_chance"] = float(_number(entry, "hue_chance", 0.4, ident, 0, 1))
        row["delving"] = float(_number(entry, "delving", 0.1, ident, 0, 1))
        row["knacks"] = _knacks(entry.get("knacks", {}), ident)
        species.append(row)

    given = _table(data, "peoples", "peoples")
    _known(given, ("fantasy", "looks_pace"), "peoples")
    pace = _number(given, "looks_pace", 1.0, "peoples", 0, 20)
    whole = Scenario(path, bundle, build, time, magic, events, {"origin": origin, "change_rate": change}, farming, species,
                     {"enabled": trading}, seafaring, kingdoms, every=tuple(species),
                     looks_pace=float(pace), mining=mining, economy=economy, climate=climate, characters=characters,
                     politics=politics, landchange=landchange, raids=raids,
                     hazards=extra["hazards"], disease=extra["disease"])
    return choose(whole, given.get("fantasy", "all"))


# ── writing scenarios ──
# The app keeps each world's scenario as a file the command line can run too. Plain data in, TOML out: tables,
# arrays of tables ([[species]]), and values that are switches, numbers, words or lists of them.

def _value(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if v != v or v in (float("inf"), float("-inf")):
            raise ScenarioError("a scenario number must be finite")
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)       # (a JSON string is a TOML basic string)
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_value(x) for x in v) + "]"
    if isinstance(v, dict):                             # (an inline table, for knacks and the like)
        return "{" + ", ".join(f"{_key(k)} = {_value(x)}" for k, x in v.items()) + "}"
    raise ScenarioError(f"cannot write {v!r} in a scenario")


def _key(k: str) -> str:
    return k if k and all(c.isalnum() or c in "_-" for c in k) else json.dumps(k, ensure_ascii=False)


def _tables(data: dict, prefix: str, out: list[str]):
    plain = {k: v for k, v in data.items() if not isinstance(v, dict) and not _is_table_list(v)}
    subs = {k: v for k, v in data.items() if isinstance(v, dict) and k not in _INLINE}
    lists = {k: v for k, v in data.items() if _is_table_list(v)}
    plain.update({k: v for k, v in data.items() if isinstance(v, dict) and k in _INLINE})
    if prefix and (plain or not (subs or lists)):
        out.append(f"\n[{prefix}]")
    for k, v in plain.items():
        out.append(f"{_key(k)} = {_value(v)}")
    for k, v in subs.items():
        _tables(v, f"{prefix}.{_key(k)}" if prefix else _key(k), out)
    for k, items in lists.items():
        name = f"{prefix}.{_key(k)}" if prefix else _key(k)
        for item in items:
            out.append(f"\n[[{name}]]")
            for kk, vv in item.items():
                out.append(f"{_key(kk)} = {_value(vv)}")


_INLINE = {"knacks"}                                    # tables written inline (within a species)


def _is_table_list(v) -> bool:
    return isinstance(v, list) and bool(v) and all(isinstance(x, dict) for x in v)


def dumps(data: dict, comment: str = "") -> str:
    """Plain scenario data (as `read` gives it, or the app's forms) as TOML text that `read` gives back the same."""
    out = [f"# {line}" for line in comment.splitlines()]
    _tables(data, "", out)
    return "\n".join(out).lstrip("\n") + "\n"

