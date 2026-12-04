"""Events: what happens to the land from outside the yearly rules, and the log of it.

Contract: docs/m2-design.md. Every event starts from a command, whoever sends it: the user (commands passed to
step), chance (keyed draws, scaled by the scenario's events.rate) or the director (events.director). Each kind of
event is one small class below (Eruption, CurseWinter, WildSurge, Drought, Plague): it says how likely it is by
chance, where it reaches, and what it does to each year's Conditions while it lasts. Another hazard is another such
class added to KINDS (and its name to TYPES).

Chance is keyed by system, year and the thing it is about (rng.uniform, never a shared stream), so adding a
command does not reshuffle any other draw. With every rate 0, the director off, magic off and no commands, step
returns Conditions.usual and the run is exactly that of M1.

Order each year (the engine's):  magic.step; cond = events.step(year, peoples, commands);
cond.species_factor *= magic.species_factor(); peoples.step(year, comm, cond); events.after(year, peoples);
then settlements and trade. Plague reads `events.places` (Settlements) and `events.network` (Trade), set by the
engine and possibly None, so it sees last year's network.

Log records: {"id", "type", "year", "month", "lat", "lon", "row", "radius_km", "size", "origin", "causes",
"effects", "name", "ended"}; "ended" is None while the event still runs and the year it ended after that, when
"effects" is final. Every count is of one place and one cause:
  "killed"            people the event killed outright in its footprint (Conditions.death)
  "starved"           deaths in its footprint from the support it took away (peoples.last_starved there, shared
                      between overlapping events by the harm each did)
  "cooling_deaths"    (eruptions of size 3 and 4) the same, but from the world-wide cooling, anywhere
  "deaths"            killed + starved + cooling_deaths
  "births_lost"       births that did not happen in its footprint (peoples.last_unborn, when peoples gives it)
  "people_affected"   living in the footprint when it began (plague: in the country of each stricken place when
                      struck), "area_km2" the land of that footprint, "people_after" there when it ended
  "people_cooled", "cooled_km2"   (eruptions with cooling) living where it cut harvests by 5 % or more
and per kind "ash_km2", "cooling_c", "magic_change", "strain_released", "new_vent", "dryness",
"places_struck", "farthest_km", "susceptible" (plague: per species, 0 = immune). A plague's record also has
"path": [{"year", "settlement", "from", "row"}], every place it struck, in order.
"""

from __future__ import annotations

import math

import numpy as np

from . import rng
from .conditions import Conditions
from .world import World

# ---------------------------------------------------------------------------------------------------------------
# Tunable constants, all in one place. Tuples are per size 1..4.
# ---------------------------------------------------------------------------------------------------------------
# Eruptions
ERUPTION_RATE = 0.0015       # per year, at rate 1, per million km2 of volcanic land (activity squared x area)
ERUPTION_SIZES = (0.72, 0.21, 0.058, 0.012)   # chance of each size, steep
VENT_MIN = 0.2               # volcanic activity a volcano (the vent of a chance eruption) needs
VENT_APART_KM = 150.0        # volcanoes stand at least this far apart; the cells between belong to the nearest
VOLCANIC_MIN = 0.05          # a user eruption snaps to the nearest cell at least this active ...
SNAP_KM = 300.0              # ... within this distance; farther, it opens a new vent where asked
KILL_KM = (12.0, 25.0, 50.0, 100.0)            # pyroclastic flows and falls: deaths fall to 1/e this far out
KILL = (0.02, 0.08, 0.30, 0.60)                # share killed at the vent
ASH_KM = (80.0, 200.0, 500.0, 1200.0)          # ash fall reaches about this far downwind (at 5 m/s)
ASH_WIDTH = 0.3              # plume half-width per km downwind, plus ASH_BASE_KM
ASH_BASE_KM = 30.0
ASH_UPWIND = 0.15            # how far ash reaches upwind, relative to downwind
ASH_CUT = (0.3, 0.5, 0.75, 0.9)                # harvest lost at the vent the first year
ASH_YEARS = (0.8, 1.2, 2.0, 3.0)               # e-folding time of the ash harm, years
COOL_C = (0.0, 0.0, 0.6, 1.8)                  # world cooling the year of a large eruption, °C (mean)
COOL_YEARS = 1.5             # e-folding time of the cooling
POLAR = (0.5, 1.6)           # cooling multiplier at the equator and at the poles
WILD_HARM = 0.6              # gathering and hunting lose this share of what farming loses to ash and surges
COLD_WILD = 0.5              # ... and gathering keeps harvest_ratio ** this in the cold
# Curse winters (magical)
CURSE_RATE = 0.010           # per year, at rate 1, per million km2 of fully risky land (Magic.risk x area)
CURSE_SIZES = (0.45, 0.33, 0.17, 0.05)
CURSE_KM = (250.0, 400.0, 650.0, 1000.0)       # radius (1/e of the cold)
CURSE_C = (3.0, 5.0, 7.0, 10.0)                # cold at the centre, °C below usual
CURSE_YEARS = (2, 4, 6, 9)                     # how long it lasts
CURSE_KILL = (0.005, 0.01, 0.02, 0.04)         # killed by the cold itself, the first year, at the centre
CURSE_WILD = 0.7             # gathering keeps harvest_ratio ** this in a curse winter (game dies off too)
# Wild surges (magical)
SURGE_RATE = 0.016
SURGE_SIZES = (0.5, 0.3, 0.15, 0.05)
SURGE_KM = (40.0, 80.0, 150.0, 250.0)
SURGE_KILL = (0.08, 0.2, 0.4, 0.6)
SURGE_CUT = 0.6              # support lost at the centre the first year (people driven out)
SURGE_YEARS = (1.0, 2.0, 3.0, 4.0)
SURGE_SCAR = (0.1, 0.2, 0.3, 0.45)             # lasting change to the field at the centre
SURGE_DEAD = 0.35            # chance a surge leaves the field weaker (a dead zone) rather than stronger
# Droughts (natural)
DROUGHT_RATE = 0.0005        # per year, at rate 1, per million km2 of fully drought-prone land (see dry_prone)
DROUGHT_SIZES = (0.45, 0.30, 0.18, 0.07)
DROUGHT_KM = (250.0, 400.0, 650.0, 1000.0)     # radius (1/e of the dryness)
DROUGHT_RAIN = (0.8, 0.7, 0.6, 0.5)            # rain at the centre, against usual, in the worst year
DROUGHT_YEARS = (1, 2, 3, 5)
DROUGHT_SWING = 0.4          # each year of a drought is between 1 - this and 1 times as bad (keyed)
DROUGHT_WILD = 0.7           # gathering keeps harvest_ratio ** this in a drought
# Plague (natural; needs settlements to arise by chance, trade routes to travel)
PLAGUE_RATE = 6.0e-6         # per year, at rate 1, per settlement of PLAGUE_REF people with no trade
PLAGUE_REF = 10000.0
PLAGUE_MIN = 1000.0          # smaller places never start one
PLAGUE_TRADE = 2.0           # x (1 + this x the place's summed route flow): busy places breed plague
PLAGUE_SIZES = (0.50, 0.30, 0.15, 0.05)
PLAGUE_LETHAL = (0.04, 0.10, 0.20, 0.35)       # share killed in a stricken place of PLAGUE_CROWD_REF people
PLAGUE_CROWD_REF = 5000.0
PLAGUE_CROWD = (0.25, 0.5, 2.0)                # killing rises as (size / ref) ** [0], kept within [1] .. [2]
PLAGUE_COUNTRY = 0.5         # the country round a stricken place (its land neighbours) loses this share as much
PLAGUE_SPREAD = (0.12, 0.25, 0.4, 0.6)        # chance a stricken place passes it along a route of flow 1, a year
PLAGUE_HOPS = 3              # waves of passing on within one year (several hops a year)
PLAGUE_HOP_FADE = 0.6        # each further wave in a year is this much less likely
PLAGUE_INFECTIOUS = 2        # years a stricken place passes it on
PLAGUE_MAX_YEARS = 40
PLAGUE_CROSS = (0.15, 0.25, 0.35, 0.5)         # chance each other species can catch it, by size
PLAGUE_SNAP_KM = 150.0       # a plague command at a row goes to the settlement there or nearest within this
RESIST = 0.8                 # survivors resist this share of a later plague ...
RESIST_YEARS = 60.0          # ... fading by 1/e over this many years (a few generations)
RESIST_MIN = 0.01            # less is none
PLAGUE_WORDS = ("Red", "Grey", "Sweating", "Black", "Coughing", "Spotted", "Wasting", "Burning", "Pale", "Shaking")
PLAGUE_NOUNS = ("Death", "Plague", "Sickness", "Fever")
# Director
DIRECTOR_START = 300         # years before the director first acts
DIRECTOR_CHANCE = 1 / 200    # per year when not in a quiet spell
DIRECTOR_SIZES = (0.0, 0.35, 0.5, 0.15)
QUIET_YEARS = 400            # the director stays quiet this long after a big blow (or its own)
BLOW_SIZE, BLOW_PEOPLE = 3, 10000   # a big blow: this size or more, reaching this many people
VENT_REACH_KM = 400.0        # the director counts the people this near a volcano
# Footprints and records
WEIGHT_MIN = 0.02            # footprint weights below this are dropped
AFFECTED_MIN = 0.1           # rows count toward people_affected from this weight
FADE_END = 0.03              # an effect ends when it has faded to this share
TILE_DEG = 10.0              # magical and drought chance is drawn per tile of this many degrees (keeps it local)
SITES_MAX, SITES_APART_KM = 40, 400.0          # sites(): how many magical places, how far apart

EARTH_KM = 6371.0
TYPES = ("eruption", "curse_winter", "wild_surge", "drought", "plague")
COMMAND_KEYS = ("type", "year", "row", "lat", "lon", "size", "month", "settlement")
SYLLABLES = ("ka", "ra", "vo", "thu", "mel", "dor", "an", "is", "gal", "bre", "um", "tor", "sha", "en", "lo",
             "kir", "va", "zun", "el", "mor", "ty", "hal", "ost", "ri", "nar", "gu", "fen", "da", "ul", "sor")
CURSE_WORDS = ("Grey", "Long", "Iron", "White", "Hungry", "Silent", "Bitter", "Pale", "Black", "Howling")
SURGE_WORDS = ("Wild", "Burning", "Singing", "Breaking", "Bright", "Shattering", "Weeping", "Green")


def _pick(weights, u: float) -> int:
    """Index chosen by one uniform draw from weights (need not sum to 1)."""
    cum = np.cumsum(weights)
    return int(min(np.searchsorted(cum, u * cum[-1], side="right"), len(cum) - 1))


def _years(tau: float) -> int:
    """Years until exp(-t / tau) falls to FADE_END."""
    return max(1, int(math.ceil(tau * math.log(1 / FADE_END))))


class Kind:
    """One kind of event. Subclasses set `name`, `magical`, `sizes` and fill the methods."""
    name = ""
    magical = False
    sizes = (1.0,)

    def __init__(self, events: "Events"):
        self.ev = events

    def chance(self, year: int, rate: float) -> list:
        """Commands for this year's chance events of this kind (mostly none)."""
        return []

    def duration(self, active: dict) -> int:
        return 1

    def footprint(self, active: dict) -> dict:
        """{"rows", "weight", ...}: where it reaches; recomputed from the active entry alone (not kept in state)."""
        raise NotImplementedError

    def begin(self, active: dict, record: dict) -> None:
        """Once, when it starts: fill the record (radius, name, first effects)."""

    def apply(self, active: dict, year: int, cond: Conditions) -> None:
        """Each year it runs: change cond (through Events._harm, ._kill, ._cool)."""
        raise NotImplementedError


class Eruption(Kind):
    name, magical, sizes = "eruption", False, ERUPTION_SIZES

    def chance(self, year, rate):
        ev = self.ev
        hazard = ERUPTION_RATE * rate * ev.activity
        u = ev.uniform("events.eruption", year, np.arange(4))
        if ev.vents.size == 0 or u[0] >= 1 - math.exp(-hazard):
            return []
        row = int(ev.vents[_pick(ev.vent_weight, u[1])])
        return [{"type": self.name, "row": row, "size": _pick(self.sizes, u[2]) + 1, "month": int(u[3] * 12)}]

    def duration(self, active):
        s = active["size"] - 1
        cool = _years(COOL_YEARS) if COOL_C[s] > 0 else 1
        return max(_years(ASH_YEARS[s]), cool)

    def footprint(self, active):
        ev, s, row = self.ev, active["size"] - 1, active["row"]
        u, v = ev.wind(row, active["month"])
        speed = math.hypot(u, v)
        reach = ASH_KM[s] * min(max(speed / 5.0, 0.5), 2.0)
        east, north = ev.local(row)
        if speed < 0.5:
            weight = np.exp(-np.hypot(east, north) / (reach * 0.5))
        else:
            along = (east * u + north * v) / speed
            across = (-east * v + north * u) / speed
            down = np.maximum(along, 0.0)
            width = ASH_BASE_KM + ASH_WIDTH * down
            up = np.minimum(along, 0.0)
            weight = np.where(along >= 0, np.exp(-down / reach), np.exp(up / (reach * ASH_UPWIND)))
            weight = weight * np.exp(-(across / width) ** 2)
        km = ev.km(row)
        weight[km > 3 * reach + ASH_BASE_KM] = 0.0          # (the flat map folds the far side of the world back)
        kill = KILL[s] * np.exp(-(km / KILL_KM[s]) ** 2)
        kill[row] = KILL[s]
        weight[row] = 1.0
        rows = np.flatnonzero((weight >= WEIGHT_MIN) | (kill >= 1e-4))
        out = {"rows": rows, "weight": weight[rows], "kill": kill[rows]}
        if COOL_C[s] > 0:
            out["polar"] = POLAR[0] + (POLAR[1] - POLAR[0]) * np.abs(np.sin(np.radians(ev.world.lat)))
        return out

    def begin(self, active, record):
        ev, s = self.ev, active["size"] - 1
        foot = ev.foot(active)
        record["radius_km"] = round(ASH_KM[s], 1)
        ash = foot["rows"][foot["weight"] >= AFFECTED_MIN]
        record["effects"]["ash_km2"] = round(float(ev.world.area_km2[ash].sum()))
        if COOL_C[s] > 0:
            record["effects"]["cooling_c"] = COOL_C[s]
            record["effects"]["cooling_deaths"] = 0
            cooled = np.flatnonzero(ev.harvest(-COOL_C[s] * foot["polar"]) <= 0.95)
            record["effects"]["people_cooled"] = round(float(ev.totals()[cooled].sum()))
            record["effects"]["cooled_km2"] = round(float(ev.world.area_km2[cooled].sum()))
        mount = "Mount " + ev.place(active["row"])
        record["name"] = {0: f"Rumbling of {mount}", 1: f"Eruption of {mount}", 2: f"Great eruption of {mount}",
                          3: f"Cataclysm of {mount}"}[s]
        if active.get("new_vent"):
            record["effects"]["new_vent"] = True

    def apply(self, active, year, cond):
        ev, s = self.ev, active["size"] - 1
        foot, t = ev.foot(active), year - active["start"]
        if t == 0:
            ev._kill(active, foot["rows"], foot["kill"], cond)
        fade = math.exp(-t / ASH_YEARS[s])
        if fade >= FADE_END:
            ev._harm(active, foot["rows"], ASH_CUT[s] * foot["weight"] * fade, cond)
        if COOL_C[s] > 0:
            cool = COOL_C[s] * math.exp(-t / COOL_YEARS)
            if cool >= 0.05:
                ev._cool(active, None, -cool * foot["polar"], cond, COLD_WILD, "cooling_deaths")


class CurseWinter(Kind):
    name, magical, sizes = "curse_winter", True, CURSE_SIZES

    def chance(self, year, rate):
        return self.ev.magical_chance(self, year, rate, CURSE_RATE)

    def duration(self, active):
        return CURSE_YEARS[active["size"] - 1]

    def footprint(self, active):
        ev, s = self.ev, active["size"] - 1
        weight = np.exp(-(ev.km(active["row"]) / CURSE_KM[s]) ** 2)
        rows = np.flatnonzero(weight >= WEIGHT_MIN)
        return {"rows": rows, "weight": weight[rows]}

    def begin(self, active, record):
        ev, s = self.ev, active["size"] - 1
        record["radius_km"] = CURSE_KM[s]
        record["effects"]["cooling_c"] = CURSE_C[s]
        word = CURSE_WORDS[int(ev.draw("events.curse_name", active["start"], active["row"]) * len(CURSE_WORDS))]
        record["name"] = f"The {word} Winter of {ev.place(active['row'])}"

    def apply(self, active, year, cond):
        ev, s = self.ev, active["size"] - 1
        foot, t, years = ev.foot(active), year - active["start"], CURSE_YEARS[active["size"] - 1]
        if t == 0:
            ev._kill(active, foot["rows"], CURSE_KILL[s] * foot["weight"], cond)
        shape = min(1.0, (years - t) / max(1.0, 0.4 * years))       # full, then easing over the last years
        ev._cool(active, foot["rows"], -CURSE_C[s] * foot["weight"] * shape, cond, CURSE_WILD)


class WildSurge(Kind):
    name, magical, sizes = "wild_surge", True, SURGE_SIZES

    def chance(self, year, rate):
        return self.ev.magical_chance(self, year, rate, SURGE_RATE)

    def duration(self, active):
        return _years(SURGE_YEARS[active["size"] - 1])

    def footprint(self, active):
        ev, s = self.ev, active["size"] - 1
        weight = np.exp(-(ev.km(active["row"]) / SURGE_KM[s]) ** 2)
        weight[active["row"]] = 1.0
        rows = np.flatnonzero(weight >= WEIGHT_MIN)
        return {"rows": rows, "weight": weight[rows]}

    def begin(self, active, record):
        ev, s, row = self.ev, active["size"] - 1, active["row"]
        record["radius_km"] = SURGE_KM[s]
        magic = ev.magic
        dead = ev.draw("events.surge_sign", active["start"], row) < SURGE_DEAD
        scale = 0.5 + magic.power if magic.enabled else 1.0
        delta = (-1 if dead else 1) * SURGE_SCAR[s] * scale
        released = magic.surge(row, SURGE_KM[s], delta)
        core = ev.foot(active)
        core = core["rows"][core["weight"] >= 0.3]
        record["effects"]["magic_change"] = round(delta, 3)
        record["effects"]["strain_released"] = round(float(released[core].mean()) if core.size else 0.0, 3)
        word = SURGE_WORDS[int(ev.draw("events.surge_name", active["start"], row) * len(SURGE_WORDS))]
        record["name"] = f"The {'Withering' if dead else word} Surge at {ev.place(row)}"

    def apply(self, active, year, cond):
        ev, s = self.ev, active["size"] - 1
        foot, t = ev.foot(active), year - active["start"]
        if t == 0:
            scale = 0.5 + ev.magic.power if ev.magic.enabled else 1.0
            ev._kill(active, foot["rows"], np.minimum(SURGE_KILL[s] * scale * foot["weight"], 0.95), cond)
        fade = math.exp(-t / SURGE_YEARS[s])
        if fade >= FADE_END:
            ev._harm(active, foot["rows"], SURGE_CUT * foot["weight"] * fade, cond)


class Drought(Kind):
    name, magical, sizes = "drought", False, DROUGHT_SIZES

    def chance(self, year, rate):
        ev = self.ev
        return ev.tile_chance(self, year, rate, DROUGHT_RATE, ev.dry_prone() * ev.world.area_km2)

    def duration(self, active):
        return DROUGHT_YEARS[active["size"] - 1]

    def footprint(self, active):
        ev, s = self.ev, active["size"] - 1
        weight = np.exp(-(ev.km(active["row"]) / DROUGHT_KM[s]) ** 2)
        rows = np.flatnonzero(weight >= WEIGHT_MIN)
        return {"rows": rows, "weight": weight[rows]}

    def begin(self, active, record):
        ev, s, row = self.ev, active["size"] - 1, active["row"]
        record["radius_km"] = DROUGHT_KM[s]
        record["effects"]["dryness"] = round(1 - DROUGHT_RAIN[s], 2)
        title = ("The Dry Year", "The Dry Years", "The Great Drought", "The Long Drought")[s]
        record["name"] = f"{title} of {ev.place(row)}"

    def apply(self, active, year, cond):
        ev, s = self.ev, active["size"] - 1
        foot = ev.foot(active)
        swing = 1 - DROUGHT_SWING * ev.draw(f"events.drought/{active['start']}", year, active["row"])
        rain = 1 - (1 - DROUGHT_RAIN[s]) * swing * foot["weight"]
        ev._ratio_harm(active, foot["rows"], ev.harvest_dry(rain, foot["rows"]), cond, DROUGHT_WILD)


class Plague(Kind):
    """Arises in a big busy settlement, passes along the trade routes (events.network) to other settlements, a few
    hops a year, and kills in each stricken place and the country round it, by the disease (size), the crowding
    and the resistance left by earlier plagues. Without settlements or routes it stays where it began."""
    name, magical, sizes = "plague", False, PLAGUE_SIZES

    def chance(self, year, rate):
        ev, places = self.ev, self.ev.places
        if places is None:
            return []
        ids = np.asarray(places.living_ids(), np.int64)
        if ids.size == 0:
            return []
        size = np.asarray(places.size, np.float64)[ids]
        trade = np.asarray(getattr(places, "trade", np.zeros(0)), np.float64)
        busy = trade[ids] if trade.size > ids.max() else np.zeros(ids.size)
        hazard = PLAGUE_RATE * rate * (size / PLAGUE_REF) * (1 + PLAGUE_TRADE * busy) * (size >= PLAGUE_MIN)
        keep = hazard > 0
        ids, hazard = ids[keep], hazard[keep]
        if ids.size == 0:
            return []
        u = ev.uniform("events.plague", year, ids)
        out = []
        for i in ids[u < -np.expm1(-hazard)]:
            v = ev.uniform("events.plague.what", year, int(i) * 4 + np.arange(2))
            out.append({"type": self.name, "row": int(places.row[i]), "settlement": int(i),
                        "size": _pick(self.sizes, v[0]) + 1, "month": int(v[1] * 12)})
        return out

    def duration(self, active):
        return PLAGUE_INFECTIOUS

    def footprint(self, active):
        rows, weight = {}, {}
        for step in self.ev.log[active["id"]]["path"]:
            for r, w in zip(*self.ev.country(step["row"])):
                weight[r] = max(weight.get(r, 0.0), w)
        rows = np.array(sorted(weight), np.int64)
        return {"rows": rows, "weight": np.array([weight[r] for r in rows.tolist()])}

    def begin(self, active, record):
        ev, s, row = self.ev, active["size"] - 1, active["row"]
        places = ev.places
        sid = active.get("settlement", -1)
        species = int(places.species[sid]) if sid >= 0 else int(np.argmax(ev.pop()[:, row]))
        u = ev.uniform(f"events.plague/{active['start']}/{row}", 0, np.arange(2 * ev.S + 2))
        susceptible = [1.0 if k == species else (0.4 + 0.6 * float(u[2 * k + 1]) if u[2 * k] < PLAGUE_CROSS[s] else 0.0)
                       for k in range(ev.S)]
        active["susceptible"] = susceptible
        record["path"] = []
        record["effects"].update({"people_affected": 0, "area_km2": 0, "places_struck": 0, "farthest_km": 0,
                                  "susceptible": [round(x, 2) for x in susceptible]})
        names = getattr(places, "name", None) if sid >= 0 else None
        home = (names[sid] if names is not None and sid < len(names) else None) or ev.place(row)
        word = PLAGUE_WORDS[int(u[-2] * len(PLAGUE_WORDS))]
        noun = PLAGUE_NOUNS[int(u[-1] * len(PLAGUE_NOUNS))]
        record["name"] = f"The {word} {noun} of {home}"
        record["radius_km"] = 0.0
        ev.strike(active, record, active["start"], sid if sid >= 0 else None, None, row)

    def apply(self, active, year, cond):
        ev = self.ev
        record = ev.log[active["id"]]
        self._spread(active, record, year)
        for step in record["path"]:
            if step["year"] == year:
                ev.plague_kill(active, step, cond, year)

    def _spread(self, active, record, year):
        ev, places, network = self.ev, self.ev.places, self.ev.network
        if places is None or network is None:
            return
        s = active["size"] - 1
        path = record["path"]
        struck = {p["settlement"] for p in path}
        frontier = sorted({p["settlement"] for p in path
                           if p["settlement"] is not None and year - p["year"] < PLAGUE_INFECTIOUS})
        abandoned, species, rows = places.abandoned, places.species, places.row
        system = f"events.plague/{active['start']}/{active['row']}"
        susceptible = active["susceptible"]
        for wave in range(PLAGUE_HOPS):
            new = []
            for src in frontier:
                cand = [(dst, flow) for dst, flow in network.neighbours(src)
                        if dst not in struck and dst < len(rows) and abandoned[dst] < 0
                        and susceptible[int(species[dst])] > 0]
                if not cand:
                    continue
                dst = np.array([c[0] for c in cand], np.int64)
                flow = np.array([c[1] for c in cand], np.float64)
                u = ev.uniform(system, year, (src * 2 ** 21 + dst) * 4 + wave)
                guard = 1 - ev.resistance(np.array([rows[d] for d in dst.tolist()], np.int64), year)
                catch = np.array([susceptible[int(species[d])] for d in dst.tolist()])
                p = PLAGUE_SPREAD[s] * np.sqrt(np.clip(flow, 0, 1)) * catch * guard * PLAGUE_HOP_FADE ** wave
                for d in dst[u < p].tolist():
                    if d in struck:
                        continue
                    struck.add(d)
                    new.append(d)
                    ev.strike(active, record, year, d, src, int(rows[d]))
            frontier = sorted(new)
            if not frontier:
                break


KINDS = (Eruption, CurseWinter, WildSurge, Drought, Plague)


class Events:
    def __init__(self, world: World, scenario, seed: int, magic):
        self.world, self.seed, self.magic = world, int(seed), magic
        self.S, self.L = len(scenario.species), world.size
        given = scenario.events
        self.rate = {kind: float(given["rate"].get(kind, 1.0)) for kind in TYPES}
        self.director = bool(given["director"])
        self.magic_on = bool(scenario.magic["enabled"])
        self.kinds = {cls.name: cls(self) for cls in KINDS}
        self.log: list[dict] = []
        self.active: list[dict] = []
        self.quiet_until = 0
        self.year = 0
        self.network = None             # the Trade object, set by the engine (or None)
        self.places = None              # the Settlements object, set by the engine (or None)
        self.resist: dict[int, tuple[float, int]] = {}   # row -> (resistance to plague, year it was gained)
        self._pop = None
        self._totals = None

        v = np.clip(world.volcano, 0, 1)
        self.activity = float((v ** 2 * world.area_km2).sum() / 1e6)
        self.volcanic = np.flatnonzero(v >= VOLCANIC_MIN)
        self.vents, self.vent_weight = self._volcanoes(v)
        self._ratio = None              # harvest ratio table, built when first needed
        self._near = None               # vent neighbourhoods for the director
        self._feet: dict[int, dict] = {}
        self._risk_of = None
        self._tiles_of: dict = {}
        self._dry = None                # rain ratio table, built when first needed
        self._prone = None
        tile = (np.floor((90 - world.lat) / TILE_DEG).astype(np.int64) * int(math.ceil(360 / TILE_DEG))
                + np.floor((world.lon + 180) / TILE_DEG).astype(np.int64))
        self._tile_order = np.argsort(tile, kind="stable")
        _, first = np.unique(tile[self._tile_order], return_index=True)
        self._tile_start = np.append(first, world.size)
        self._year_kill: list = []
        self._year_harm: list = []

    def _volcanoes(self, v: np.ndarray):
        """The volcanoes: the most active cells, each at least VENT_APART_KM from a more active one. Each weighs
        the activity (squared, times area) of the volcanic cells nearest it, so a wide field erupts more often."""
        xyz = self.world.xyz
        cand = np.flatnonzero(v >= VENT_MIN)
        cand = cand[np.argsort(-v[cand], kind="stable")]
        chord2 = (2 * math.sin(VENT_APART_KM / EARTH_KM / 2)) ** 2
        free = np.ones(cand.size, bool)
        vents = []
        for i in range(cand.size):
            if free[i]:
                vents.append(int(cand[i]))
                free[i:] &= np.sum((xyz[cand[i:]] - xyz[cand[i]]) ** 2, axis=1) > chord2
        vents = np.array(vents, np.int64)
        if vents.size == 0:
            return vents, np.empty(0)
        member = self.volcanic
        nearest = np.argmax(xyz[member] @ xyz[vents].T, axis=1)
        weight = np.bincount(nearest, v[member] ** 2 * self.world.area_km2[member], minlength=vents.size)
        return vents, weight

    # -----------------------------------------------------------------------------------------------------------
    # Commands
    @staticmethod
    def check(command, rows: int | None = None) -> dict:
        """A normalised copy of a command, or ValueError if it is malformed. With `rows`, the row must be one."""
        if not isinstance(command, dict):
            raise ValueError("a command must be an object")
        unknown = sorted(set(command) - set(COMMAND_KEYS))
        if unknown:
            raise ValueError(f"unknown command field(s): {', '.join(map(str, unknown))}")
        kind = command.get("type")
        if kind not in TYPES:
            raise ValueError(f"command type must be one of {', '.join(TYPES)}")
        out = {"type": kind}

        def whole(key, low, high):
            value = command[key]
            if isinstance(value, bool) or not isinstance(value, (int, np.integer)):
                raise ValueError(f"{key} must be a whole number")
            if not low <= value <= high:
                raise ValueError(f"{key} must be from {low} to {high if high < 2 ** 62 else 'any'}")
            return int(value)

        if "year" in command:
            out["year"] = whole("year", 0, 2 ** 62)
        if "row" in command:
            out["row"] = whole("row", 0, (rows - 1) if rows is not None else 2 ** 62)
        if ("lat" in command) != ("lon" in command):
            raise ValueError("give both lat and lon")
        if "lat" in command:
            for key, limit in (("lat", 90.0), ("lon", 180.0)):
                value = command[key]
                if isinstance(value, bool) or not isinstance(value, (int, float, np.integer, np.floating)) \
                        or not math.isfinite(value) or not -limit <= value <= limit:
                    raise ValueError(f"{key} must be a number from {-limit:g} to {limit:g}")
                out[key] = float(value)
        if "settlement" in command:
            if kind != "plague":
                raise ValueError("only a plague can be given a settlement")
            out["settlement"] = whole("settlement", 0, 2 ** 62)
        if "row" not in out and "lat" not in out and "settlement" not in out:
            raise ValueError("a command needs a row, lat and lon, or (a plague) a settlement")
        if "size" in command:
            out["size"] = whole("size", 1, 4)
        if "month" in command:
            out["month"] = whole("month", 0, 11)
        return out

    def validate(self, command) -> dict:
        """check(), then place it: lat/lon go to the nearest land row, an eruption to the nearest volcanic cell
        within SNAP_KM (or, failing that, a new vent where asked), a plague to its settlement, or to the living
        settlement at or nearest its row within PLAGUE_SNAP_KM (or, failing that, stays at the row). Returns
        {"type", "row", ["year", "size", "month", "settlement"]}."""
        cmd = self.check(command, self.L)
        if cmd["type"] == "plague":
            return self._place_plague(cmd)
        if "row" not in cmd:
            la, lo = math.radians(cmd["lat"]), math.radians(cmd["lon"])
            p = np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)])
            cmd["row"] = int(np.argmax(self.world.xyz @ p))
        cmd.pop("lat", None)
        cmd.pop("lon", None)
        if cmd["type"] == "eruption" and self.volcanic.size and self.world.volcano[cmd["row"]] < VOLCANIC_MIN:
            km = EARTH_KM * np.arccos(np.clip(self.world.xyz[self.volcanic] @ self.world.xyz[cmd["row"]], -1, 1))
            nearest = int(np.argmin(km))
            if km[nearest] <= SNAP_KM:
                cmd["row"] = int(self.volcanic[nearest])
        return cmd

    def _place_plague(self, cmd: dict) -> dict:
        places = self.places
        if "row" not in cmd and "lat" in cmd:
            la, lo = math.radians(cmd["lat"]), math.radians(cmd["lon"])
            p = np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)])
            cmd["row"] = int(np.argmax(self.world.xyz @ p))
        cmd.pop("lat", None)
        cmd.pop("lon", None)
        if "settlement" in cmd:
            sid = cmd["settlement"]
            if places is None or sid >= len(places.row) or places.abandoned[sid] >= 0:
                raise ValueError(f"no living settlement {sid}")
        else:
            sid = None
            if places is not None:
                sid = places.at(cmd["row"])
                if sid is None:
                    sid = places.nearest(cmd["row"], PLAGUE_SNAP_KM)
            if sid is not None:
                cmd["settlement"] = int(sid)
        if sid is not None:
            cmd["row"] = int(places.row[sid])
        return cmd

    def _still_there(self, cmd: dict) -> dict:
        """A command queued for a settlement that has since been forsaken goes to the spot where it stood."""
        sid, places = cmd.get("settlement"), self.places
        if sid is None or places is None or "row" not in cmd or (sid < len(places.row) and places.abandoned[sid] < 0):
            return cmd
        return {key: value for key, value in cmd.items() if key != "settlement"}

    # -----------------------------------------------------------------------------------------------------------
    # The year
    def step(self, year: int, peoples, commands=None) -> Conditions:
        year = int(year)
        self.year = year
        self._pop, self._totals = peoples.pop, None
        starts = [(self.validate(self._still_there(c)), "user", ["user"]) for c in commands or ()]
        for kind in TYPES:
            hazard = self.kinds[kind]
            rate = self.rate[kind]
            if rate > 0 and (self.magic_on or not hazard.magical):
                for cmd in hazard.chance(year, rate):
                    starts.append((cmd, "chance", self._causes(cmd, year)))
        if self.director and year >= max(self.quiet_until, DIRECTOR_START):
            cmd = self._direct(year, peoples)
            if cmd is not None:
                starts.append((cmd, "director", ["director", cmd.pop("why")]))
        for cmd, origin, causes in starts:
            self._start(year, cmd, origin, causes)

        cond = Conditions.usual(self.S, self.L)
        self._year_kill, self._year_harm = [], []
        for active in self.active:
            self.kinds[active["type"]].apply(active, year, cond)
        return cond

    def after(self, year: int, peoples) -> None:
        """Record this year's outcomes in the running events; close those that are over."""
        if not self.active:
            return
        L = self.L
        killed = getattr(peoples, "last_killed", None)
        starved = getattr(peoples, "last_starved", None)
        unborn = getattr(peoples, "last_unborn", None)
        killed = killed.sum(0) if killed is not None else None
        starved = starved.sum(0) if starved is not None else None
        unborn = unborn.sum(0) if unborn is not None else None
        if killed is not None and self._year_kill:
            total = np.zeros(L)
            for _, rows, share in self._year_kill:
                total[rows] += share
            for active, rows, share in self._year_kill:
                part = killed[rows] * np.divide(share, total[rows], out=np.zeros_like(share), where=total[rows] > 0)
                active["killed"] += float(part.sum())
        if (starved is not None or unborn is not None) and self._year_harm:
            total = np.zeros(L)
            for _, rows, harm, _ in self._year_harm:
                if rows is None:
                    total += harm
                else:
                    total[rows] += harm
            for active, rows, harm, channel in self._year_harm:
                share = np.divide(harm, total if rows is None else total[rows], out=np.zeros_like(harm),
                                  where=(total if rows is None else total[rows]) > 0)
                for source, key in ((starved, channel), (unborn, "births_lost")):
                    if source is not None:
                        part = source * share if rows is None else source[rows] * share
                        active[key] = active.get(key, 0.0) + float(part.sum())
        totals = None
        still = []
        for active in self.active:
            record = self.log[active["id"]]
            effects = record["effects"]
            for key in ("killed", "starved", "cooling_deaths", "births_lost"):
                if key in active:
                    effects[key] = round(active[key])
            effects["deaths"] = round(active["killed"] + active["starved"] + active.get("cooling_deaths", 0.0))
            if year >= active["end"]:
                if totals is None:
                    totals = peoples.pop.sum(0)
                foot = self.foot(active)
                effects["people_after"] = round(float(totals[foot["rows"][foot["weight"] >= AFFECTED_MIN]].sum()))
                record["ended"] = int(year)
                self._feet.pop(active["id"], None)
            else:
                still.append(active)
        self.active = still
        self._year_kill, self._year_harm = [], []
        if year % 50 == 0 and self.resist:            # forget resistance that has faded to nothing (exact)
            self.resist = {r: v for r, v in self.resist.items() if self._resist_now(v, year) > 0}

    # -----------------------------------------------------------------------------------------------------------
    def _start(self, year, cmd, origin, causes):
        kind, row = cmd["type"], int(cmd["row"])
        code = TYPES.index(kind)
        if "size" not in cmd or "month" not in cmd:
            u = self.uniform("events.fill", year, (code * self.L + row) * 2 + np.arange(2))
            cmd.setdefault("size", _pick(self.kinds[kind].sizes, u[0]) + 1)
            cmd.setdefault("month", int(u[1] * 12))
        active = {"id": len(self.log), "type": kind, "row": row, "size": int(cmd["size"]),
                  "month": int(cmd["month"]), "start": year, "killed": 0.0, "starved": 0.0}
        if kind == "eruption" and self.world.volcano[row] < VOLCANIC_MIN:
            active["new_vent"] = True
        if kind == "eruption" and COOL_C[active["size"] - 1] > 0:
            active["cooling_deaths"] = 0.0
        if "settlement" in cmd:
            active["settlement"] = int(cmd["settlement"])
        active["end"] = year + self.kinds[kind].duration(active) - 1
        record = {"id": active["id"], "type": kind, "year": year, "month": active["month"],
                  "lat": round(float(self.world.lat[row]), 3), "lon": round(float(self.world.lon[row]), 3),
                  "row": row, "radius_km": 0.0, "size": active["size"], "origin": origin, "causes": list(causes),
                  "effects": {"deaths": 0, "killed": 0, "starved": 0}, "name": "", "ended": None}
        if "settlement" in cmd:
            record["settlement"] = int(cmd["settlement"])
        self.log.append(record)
        self.kinds[kind].begin(active, record)
        foot = self.foot(active)
        near = foot["rows"][foot["weight"] >= AFFECTED_MIN]
        effects = record["effects"]
        effects.setdefault("people_affected", round(float(self.totals()[near].sum())))
        effects.setdefault("area_km2", round(float(self.world.area_km2[near].sum())))
        self.active.append(active)
        big = active["size"] >= BLOW_SIZE and effects["people_affected"] >= BLOW_PEOPLE
        if big or origin == "director":
            self.quiet_until = max(self.quiet_until, year + QUIET_YEARS)

    def _causes(self, cmd, year) -> list:
        """Why a chance event happened: the volcano, or the strain, and related magical events not long before."""
        if cmd["type"] == "eruption":
            return ["volcano"]
        if cmd["type"] == "drought":
            return ["dry land"]
        if cmd["type"] == "plague":
            return ["a crowded, busy place"]
        causes = ["strain"]
        xyz = self.world.xyz
        for record in reversed(self.log):
            if year - record["year"] > 500 or len(causes) >= 3:
                break
            if record["type"] in ("wild_surge", "curse_winter"):
                km = EARTH_KM * math.acos(min(1.0, float(xyz[record["row"]] @ xyz[cmd["row"]])))
                if km <= 1000:
                    causes.append(record["id"])
        return causes

    def magical_chance(self, kind: Kind, year: int, rate: float, base: float) -> list:
        """Chance magical events this year, by Magic.risk x area (see tile_chance)."""
        risk = self.magic.risk()
        if self._risk_of is not risk:
            self._risk_of = risk
            self._risk_area = risk * self.world.area_km2
        return self.tile_chance(kind, year, rate, base, self._risk_area)

    def tile_chance(self, kind: Kind, year: int, rate: float, base: float, weight: np.ndarray) -> list:
        """Chance events of a kind this year: one keyed draw per tile of the map for whether (by the tile's sum of
        weight, per million), one for where in it. Tiles keep chance local: what happens on one side of the world
        does not move the draws on the other. `weight` must be the same array object while it is unchanged."""
        cached = self._tiles_of.get(kind.name)
        if cached is None or cached[0] is not weight:
            ordered = weight[self._tile_order]
            total = np.add.reduceat(ordered, self._tile_start[:-1]) if ordered.size else np.empty(0)
            cached = self._tiles_of[kind.name] = (weight, ordered, total)
        _, ordered, total = cached
        hazard = base * rate * total / 1e6
        tiles = np.flatnonzero(hazard > 0)
        if tiles.size == 0:
            return []
        u = self.uniform("events." + kind.name, year, tiles)
        out = []
        for tile in tiles[u < -np.expm1(-hazard[tiles])]:
            a, b = self._tile_start[tile], self._tile_start[tile + 1]
            v = self.uniform("events." + kind.name + ".where", year, int(tile) * 4 + np.arange(4))
            row = int(self._tile_order[a + _pick(ordered[a:b], v[0])])
            out.append({"type": kind.name, "row": row, "size": _pick(kind.sizes, v[1]) + 1, "month": int(v[2] * 12)})
        return out

    def _direct(self, year, peoples):
        """Now and then, a plausible blow where it makes a story: a volcano by crowded land, a magical event where
        strain and people meet, a drought on crowded marginal land, a plague in a great trading city."""
        u = self.uniform("events.director", year, np.arange(6))
        if u[0] >= DIRECTOR_CHANCE:
            return None
        totals = peoples.pop.sum(0)
        if totals.sum() < 1e4:
            return None
        options = []
        if self.vents.size and self.rate["eruption"] > 0:
            crowd = self._vent_crowd(totals) * self.vent_weight
            if crowd.max() > 0:
                options.append(("eruption", self.vents, crowd, 2.0, "crowded land below a volcano"))
        if self.magic_on:
            risk = self.magic.risk()
            if self.rate["curse_winter"] > 0:
                options.append(("curse_winter", None, risk * totals, 1.0, "strain among many people"))
            if self.rate["wild_surge"] > 0:
                options.append(("wild_surge", None, risk ** 2 * totals, 1.0, "strain at breaking point"))
        if self.rate["drought"] > 0:
            options.append(("drought", None, self.dry_prone() * totals, 1.0, "hungry farmers on marginal land"))
        places = self.places
        if self.rate["plague"] > 0 and places is not None:
            ids = np.asarray(places.living_ids(), np.int64)
            if ids.size:
                size = np.asarray(places.size, np.float64)[ids]
                trade = np.asarray(getattr(places, "trade", np.zeros(0)), np.float64)
                busy = trade[ids] if trade.size > ids.max() else np.zeros(ids.size)
                weight = size * (1 + PLAGUE_TRADE * busy) * (size >= PLAGUE_MIN)
                options.append(("plague", ids, weight, 1.0, "a great city on busy roads"))
        options = [o for o in options if o[2].size and o[2].max() > 0]
        if not options:
            return None
        kind, rows, weight, _, why = options[_pick([o[3] for o in options], u[1])]
        top = np.argsort(-weight, kind="stable")[:8]
        chosen = top[_pick(weight[top] ** 2, u[2])]            # among the likeliest few, mostly the likeliest
        out = {"type": kind, "size": _pick(DIRECTOR_SIZES, u[3]) + 1, "month": int(u[4] * 12), "why": why}
        if kind == "plague":
            out["settlement"] = int(rows[chosen])
            out["row"] = int(places.row[out["settlement"]])
        else:
            out["row"] = int(rows[chosen]) if rows is not None else int(chosen)
        return out

    def _vent_crowd(self, totals: np.ndarray) -> np.ndarray:
        if self._near is None:
            vents, rows = [], []
            chord = 2 * math.sin(VENT_REACH_KM / EARTH_KM / 2)
            for i, vent in enumerate(self.vents):
                near = np.flatnonzero(np.sum((self.world.xyz - self.world.xyz[vent]) ** 2, axis=1) <= chord ** 2)
                vents.append(np.full(near.size, i))
                rows.append(near)
            self._near = (np.concatenate(vents), np.concatenate(rows)) if vents else (np.empty(0, int),) * 2
        index, rows = self._near
        return np.bincount(index, totals[rows], minlength=self.vents.size)

    # -----------------------------------------------------------------------------------------------------------
    # What kinds use
    def foot(self, active: dict) -> dict:
        foot = self._feet.get(active["id"])
        if foot is None:
            foot = self._feet[active["id"]] = self.kinds[active["type"]].footprint(active)
        return foot

    def km(self, row: int) -> np.ndarray:
        return EARTH_KM * np.arccos(np.clip(self.world.xyz @ self.world.xyz[row], -1, 1))

    def local(self, row: int):
        """East and north offsets (km) of every row from `row`, on the tangent plane there."""
        la, lo = math.radians(self.world.lat[row]), math.radians(self.world.lon[row])
        east = np.array([-math.sin(lo), math.cos(lo), 0.0])
        north = np.array([-math.sin(la) * math.cos(lo), -math.sin(la) * math.sin(lo), math.cos(la)])
        d = self.world.xyz - self.world.xyz[row]
        return EARTH_KM * (d @ east), EARTH_KM * (d @ north)

    def wind(self, row: int, month: int):
        """Surface wind (east, north; m/s) at a row in a month: the bundle's, or a plain belt pattern."""
        bundle = self.world.bundle
        if "wind_u" in bundle and "wind_v" in bundle:
            cell = int(self.world.cells[row])
            return float(bundle["wind_u"][month, cell]), float(bundle["wind_v"][month, cell])
        lat = abs(float(self.world.lat[row]))
        return (-4.0 if lat < 30 else 6.0 if lat < 60 else -3.0), 0.0

    def uniform(self, system: str, year: int, ids) -> np.ndarray:
        """Keyed chance (sim.rng), salted with the world's size so that two worlds run with one seed do not share
        their dates."""
        return rng.uniform(self.seed, system, year, ids, salt=self.L)

    def draw(self, system: str, year: int, row: int) -> float:
        return float(self.uniform(system, year, [row])[0])

    def place(self, row: int) -> str:
        """A made-up name for a place, the same every time for the same row and seed."""
        u = self.uniform("events.place", 0, row * 4 + np.arange(4))
        count = 2 + int(u[0] * 2)
        name = "".join(SYLLABLES[int(x * len(SYLLABLES))] for x in u[1:1 + count])
        return name.capitalize()

    def pop(self) -> np.ndarray:
        """(S, L) people at the start of this year's step."""
        return self._pop

    def totals(self) -> np.ndarray:
        """(L,) people at the start of this year's step, all species."""
        if self._totals is None:
            self._totals = self._pop.sum(0) if self._pop is not None else np.zeros(self.L)
        return self._totals

    def country(self, row: int):
        """A place's country: its row (weight 1) and its land neighbours (PLAGUE_COUNTRY)."""
        w = self.world
        e = np.arange(w.edge_start[row], w.edge_start[row + 1])
        near = np.unique(w.edge_dst[e[~w.edge_sea[e]]])
        near = near[near != row]
        weight = np.concatenate([[1.0], np.full(near.size, PLAGUE_COUNTRY)])
        return np.concatenate([[row], near]).astype(np.int64), weight

    @staticmethod
    def _resist_now(entry, year: int) -> float:
        level, since = entry
        value = level * math.exp(-(year - since) / RESIST_YEARS)
        return value if value >= RESIST_MIN else 0.0

    def resistance(self, rows: np.ndarray, year: int) -> np.ndarray:
        """Resistance to plague (0..1) of the people of each row, left by earlier plagues."""
        return np.array([self._resist_now(self.resist[r], year) if r in self.resist else 0.0
                         for r in np.asarray(rows).tolist()])

    def strike(self, active, record, year, settlement, source, row) -> None:
        """A plague reaches a place (settlement id, or None for a bare row) from another (or None)."""
        empty = {"rows": np.zeros(0, np.int64), "weight": np.zeros(0)}
        foot = self.foot(active) if record["path"] else empty          # (before this strike)
        record["path"].append({"year": int(year), "settlement": settlement, "from": source, "row": int(row)})
        rows, weight = self.country(row)
        new = rows[~np.isin(rows, foot["rows"])]
        merged = np.concatenate([foot["rows"], rows])                  # grow it as footprint() would make it
        weights = np.concatenate([foot["weight"], weight])
        order = np.lexsort((-weights, merged))
        merged, weights = merged[order], weights[order]
        first = np.ones(merged.size, bool)
        first[1:] = merged[1:] != merged[:-1]
        self._feet[active["id"]] = {"rows": merged[first], "weight": weights[first]}
        effects = record["effects"]
        effects["people_affected"] += round(float(self.totals()[new].sum()))
        effects["area_km2"] += round(float(self.world.area_km2[new].sum()))
        effects["places_struck"] = len(record["path"])
        km = EARTH_KM * math.acos(min(1.0, float(self.world.xyz[row] @ self.world.xyz[record["row"]])))
        effects["farthest_km"] = max(effects["farthest_km"], round(km))
        record["radius_km"] = float(effects["farthest_km"])
        active["end"] = min(max(active["end"], year + PLAGUE_INFECTIOUS - 1), active["start"] + PLAGUE_MAX_YEARS - 1)

    def plague_kill(self, active, step, cond, year) -> None:
        """Deaths in a stricken place and its country: by the disease, the crowding, who can catch it there and
        who resists; survivors resist later plagues."""
        s = active["size"] - 1
        rows, weight = self.country(step["row"])
        people = self.pop()[:, rows]
        total = people.sum(0)
        catch = np.divide(np.asarray(active["susceptible"]) @ people, total, out=np.zeros(rows.size), where=total > 0)
        sid = step["settlement"]
        crowd = float(self.places.size[sid]) if sid is not None and self.places is not None else float(total[0])
        crowd = min(max((max(crowd, 1.0) / PLAGUE_CROWD_REF) ** PLAGUE_CROWD[0], PLAGUE_CROWD[1]), PLAGUE_CROWD[2])
        # each species by whether it can catch it; the event is credited with the share of everyone that makes
        at_risk = np.minimum(PLAGUE_LETHAL[s] * crowd * weight * (1 - self.resistance(rows, year)), 0.95)
        each = np.outer(np.asarray(active["susceptible"], np.float64), at_risk)            # (S, rows)
        if cond.species_death is None:
            cond.species_death = np.zeros((self.S, self.L))
        cond.species_death[:, rows] = 1 - (1 - cond.species_death[:, rows]) * (1 - each)
        share = np.divide((each * people).sum(0), total, out=at_risk * catch, where=total > 0)
        hit = share > 0
        if hit.any():
            self._year_kill.append((active, rows[hit], share[hit]))
        for r, x in zip(rows.tolist(), share.tolist()):
            if x > 0:
                level = max(self._resist_now(self.resist[r], year) if r in self.resist else 0.0, RESIST)
                self.resist[r] = (level, int(year))

    def _kill(self, active, rows, share, cond):
        keep = share > 0
        rows, share = rows[keep], share[keep]
        cond.death[rows] = 1 - (1 - cond.death[rows]) * (1 - share)
        self._year_kill.append((active, rows, share))

    def _harm(self, active, rows, harm, cond, channel="starved"):
        """Support lost (0..1) on rows: farming loses harm, gathering WILD_HARM of it. The deaths it causes are
        counted in the event's effects under `channel`."""
        harm = np.clip(harm, 0, 1)
        cond.farm_factor[rows] *= 1 - harm
        cond.wild_factor[rows] *= 1 - WILD_HARM * harm
        self._year_harm.append((active, rows, harm, channel))

    def _cool(self, active, rows, dt, cond, wild_power, channel="starved"):
        """Colder by -dt °C on rows (None: all): harvests as the bundle's climate cases say."""
        self._ratio_harm(active, rows, self.harvest(dt, rows), cond, wild_power, channel)

    def _ratio_harm(self, active, rows, ratio, cond, wild_power, channel="starved"):
        """Harvests times ratio on rows (None: all); gathering times ratio ** wild_power."""
        if rows is None:
            cond.farm_factor *= ratio
            cond.wild_factor *= ratio ** wild_power
        else:
            cond.farm_factor[rows] *= ratio
            cond.wild_factor[rows] *= ratio ** wild_power
        self._year_harm.append((active, rows, 1 - ratio, channel))

    def harvest_dry(self, rain: np.ndarray, rows=None) -> np.ndarray:
        """Share of the usual harvest (0..1) with rain times `rain` (per row), from the bundle's capacity under all
        techniques in its climate cases at the usual temperature, against the base case; linear between cases."""
        if self._dry is None:
            self._dry = self._ratios("p_scale", "dT", 0.0, lambda p: np.clip(1 - 0.8 * (1 - p), 0, 1.2),
                                     ([0.5, 1.0], [0.6, 1.0]))
        return self._interp(self._dry, rain, rows)

    def dry_prone(self) -> np.ndarray:
        """(L,) 0..1: how much a dry spell (three quarters of the rain) cuts the harvest: high where rain is
        marginal; 0 where nothing grows. Chance droughts are drawn in proportion to this times area."""
        if self._prone is None:
            cap = np.array(self.world.capacity[15])
            prone = np.clip(1 - self.harvest_dry(np.full(self.L, 0.75)), 0, 1) * (cap > 0)
            prone.flags.writeable = False
            self._prone = prone
        return self._prone

    def harvest(self, dt: np.ndarray, rows=None) -> np.ndarray:
        """Share of the usual harvest (0..1) at a temperature change dt (°C, per row), from the bundle's capacity
        under all techniques in its climate cases at usual rain, against the base case; linear between cases and
        beyond the coldest. Never above 1: these colds feed no one."""
        if self._ratio is None:            # one climate case only: a plain rule, 6 % of the harvest per °C
            self._ratio = self._ratios("dT", "p_scale", 1.0, lambda d: np.clip(1 + 0.06 * d, 0, 1.2),
                                       ([-6.0, 0.0], [0.64, 1.0]))
        return self._interp(self._ratio, dt, rows)

    @staticmethod
    def _interp(table, x, rows):
        xs, tab = table
        x = np.asarray(x, np.float64)
        tab = tab if rows is None else tab[:, rows]
        i = np.clip(np.searchsorted(xs, x) - 1, 0, xs.size - 2)
        cols = np.arange(x.size)
        lo, hi = tab[i, cols], tab[i + 1, cols]
        t = (x - xs[i]) / (xs[i + 1] - xs[i])
        return np.clip(lo + (hi - lo) * t, 0, 1)

    def _ratios(self, along: str, held: str, usual_value: float, fallback, plain):
        """Capacity (all techniques) of the climate cases along one axis, the other held nearest its usual value,
        against the base case, per row: (values (K,), ratios (K, L)). `fallback(value)` where the base case feeds
        no one; `plain` ((values), (ratios)) if the bundle has fewer than two such cases."""
        bundle, w = self.world.bundle, self.world
        cases = bundle.manifest["climate_cases"]
        base = bundle.manifest["base_case"]
        default = {"dT": 0.0, "p_scale": 1.0}
        usual = min(abs(c.get(held, default[held]) - usual_value) for c in cases)
        chosen = sorted({float(c.get(along, default[along])): i for i, c in enumerate(cases)
                         if abs(c.get(held, default[held]) - usual_value) == usual}.items())
        whole = np.array(bundle["capacity"][base, 15], np.float64)
        values, rows = [], []
        for value, i in chosen:
            cap = np.array(bundle["capacity"][i, 15], np.float64)
            rows.append(np.divide(cap, whole, out=np.full(w.size, float(fallback(value))), where=whole > 0))
            values.append(value)
        if len(values) < 2:
            values, rows = plain[0], [np.full(w.size, r) for r in plain[1]]
        return np.array(values), np.array(rows)

    # -----------------------------------------------------------------------------------------------------------
    def sites(self, kind: str) -> list[dict]:
        """Plausible places for an event of this kind, likeliest first: [{"row", "lat", "lon", "weight" (0..1),
        "label"}]. Eruptions: the volcanoes. Magical events: where field and strain are greatest (the field alone
        when magic is off), spread apart. Droughts: land where rain is marginal, spread apart. Plague: the biggest,
        busiest living settlements (each with "settlement": id), or the most crowded land if there are none."""
        w = self.world
        extra = None
        if kind == "eruption":
            order = np.argsort(-self.vent_weight, kind="stable")[:200]
            rows, weight = self.vents[order], self.vent_weight[order]
            labels = ["Mount " + self.place(int(r)) for r in rows]
        elif kind in ("curse_winter", "wild_surge"):
            score = self.magic.risk() if self.magic_on else self.magic.strength
            rows, weight = self._spaced(np.asarray(score, np.float64))
            labels = [self.place(int(r)) for r in rows]
        elif kind == "drought":
            rows, weight = self._spaced(self.dry_prone() * w.area_km2)
            labels = [self.place(int(r)) for r in rows]
        elif kind == "plague":
            places = self.places
            ids = np.asarray(places.living_ids(), np.int64) if places is not None else np.zeros(0, np.int64)
            if ids.size:
                size = np.asarray(places.size, np.float64)[ids]
                trade = np.asarray(getattr(places, "trade", np.zeros(0)), np.float64)
                busy = trade[ids] if trade.size > ids.max() else np.zeros(ids.size)
                score = size * (1 + PLAGUE_TRADE * busy)
                order = np.argsort(-score, kind="stable")[:SITES_MAX]
                ids, weight = ids[order], score[order]
                rows = np.array([places.row[i] for i in ids.tolist()], np.int64)
                labels = [(places.name[i] if hasattr(places, "name") and places.name[i] else self.place(int(r)))
                          for i, r in zip(ids.tolist(), rows.tolist())]
                extra = [{"settlement": int(i)} for i in ids.tolist()]
            else:                                        # no settlements: the most crowded land
                rows, weight = self._spaced(self.totals() / w.area_km2)
                labels = [self.place(int(r)) for r in rows]
        else:
            raise ValueError(f"no such event type: {kind!r}")
        top = float(weight.max()) if weight.size else 1.0
        extra = extra or [{}] * len(rows)
        return [{"row": int(r), "lat": round(float(w.lat[r]), 3), "lon": round(float(w.lon[r]), 3),
                 "weight": round(float(x) / top, 4) if top > 0 else 0.0, "label": label, **more}
                for r, x, label, more in zip(rows, weight, labels, extra)]

    def _spaced(self, score: np.ndarray):
        """The likeliest rows by score, each at least SITES_APART_KM from a likelier one: (rows, scores)."""
        w = self.world
        order = np.argsort(-score, kind="stable")[:3000]
        order = order[score[order] > 0]
        picked = []
        chord = 2 * math.sin(SITES_APART_KM / EARTH_KM / 2)
        free = np.ones(order.size, bool)
        for i, r in enumerate(order):                      # likeliest first, each keeping the next ones apart
            if not free[i]:
                continue
            picked.append(int(r))
            if len(picked) >= SITES_MAX:
                break
            free &= np.sum((w.xyz[order] - w.xyz[r]) ** 2, axis=1) > chord ** 2
        rows = np.array(picked, np.int64)
        return rows, (score[rows] if rows.size else np.empty(0))

    # -----------------------------------------------------------------------------------------------------------
    def state(self) -> dict:
        return {"log": [_copy(r) for r in self.log], "active": [_copy_active(a) for a in self.active],
                "quiet_until": int(self.quiet_until), "year": int(self.year),
                "resist": sorted([r, v[0], v[1]] for r, v in self.resist.items())}

    def load(self, state: dict) -> None:
        self.log = [_copy(r) for r in state["log"]]
        self.active = [_copy_active(a) for a in state["active"]]
        self.quiet_until = int(state["quiet_until"])
        self.year = int(state["year"])
        self.resist = {int(r): (float(level), int(since)) for r, level, since in state.get("resist", [])}
        self._feet = {}
        self._year_kill, self._year_harm = [], []


def _copy(record: dict) -> dict:
    out = dict(record)
    out["effects"] = dict(record["effects"])
    out["causes"] = list(record["causes"])
    if "path" in record:
        out["path"] = [dict(p) for p in record["path"]]
    for key, value in out["effects"].items():
        if isinstance(value, list):
            out["effects"][key] = list(value)
    return out


def _copy_active(active: dict) -> dict:
    out = dict(active)
    if "susceptible" in out:
        out["susceptible"] = list(out["susceptible"])
    return out
