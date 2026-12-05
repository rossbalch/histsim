"""Reads a scenario file: the one place a user sets up a run."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

MAGIC_DIALS = ("abundance", "strength", "cost", "volatility")
RANGES = ("temperature_c", "rain_mm", "elevation_m")
SPECIES_NUMBERS = {"growth": 1.0, "lifespan": 60.0, "movement": 1.0, "farming": 1.0, "magic_affinity": 0.5, "founders": 1,
                   "seafaring": 1.0, "warlike": 1.0}
LANGUAGE_ORIGINS = ("one", "per_species", "per_founder")
FOUNDATIONS = ("english", "german", "french", "latin", "russian", "swahili", "japanese", "polynesian")   # (sim/tongues_found.py)
HAZARDS = ("eruption", "curse_winter", "wild_surge", "drought", "plague", "earthquake", "tsunami", "flood", "sundering")
BUILD_DEFAULTS = {"seed": 12345, "continents": 0.30, "time_myr": 300,
                  "history_cells": 20000, "detail_cells": 640000, "sim_cells": 160000}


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


def load(path: Path | str) -> Scenario:
    path = Path(path).resolve()
    try:
        with path.open("rb") as handle:
            data = tomllib.load(handle)
    except OSError as error:
        raise ScenarioError(f"cannot read {path}: {error}") from error
    except tomllib.TOMLDecodeError as error:
        raise ScenarioError(f"{path.name}: {error}") from error
    _known(data, ("world", "time", "magic", "events", "languages", "farming", "species", "trade", "seafaring",
                  "kingdoms"), "top level")

    world = _table(data, "world", "world")
    _known(world, ("bundle", "build"), "world")
    if not isinstance(world.get("bundle"), str):
        raise ScenarioError("world.bundle must name the bundle folder")
    bundle = (ROOT / world["bundle"]).resolve()

    given = _table(world, "build", "world.build")
    _known(given, BUILD_DEFAULTS, "world.build")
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

    entries = data.get("species", [])
    if not isinstance(entries, list) or not entries:
        raise ScenarioError("the scenario needs at least one [[species]]")
    species, seen = [], set()
    for position, entry in enumerate(entries, 1):
        where = f"species {position}"
        if not isinstance(entry, dict):
            raise ScenarioError(f"{where} must be a [[species]] section")
        _known(entry, ("id", "name", "sounds", "foundations", "homeland", *RANGES, *SPECIES_NUMBERS), where)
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
        unknown = [f for f in found if f not in FOUNDATIONS]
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
        species.append(row)

    return Scenario(path, bundle, build, time, magic, events, {"origin": origin, "change_rate": change}, farming, species,
                    {"enabled": trading}, seafaring, kingdoms)
