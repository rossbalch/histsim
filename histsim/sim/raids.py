"""Raids: people who live under no realm fall on the towns of those that do.

A band is the people of one species living under no realm within RAID_REACH places of a town's country. It raids for
one or more reasons:
  - custom: some communities are raiders by habit (drawn once for each community, more often among warlike peoples);
  - hunger: its own people have been starving;
  - felled woods: a woodland people whose woods have been cleared about the town (sim/woods.py).
Some of the townsfolk die and the fields are burned for a few years, and the raiders lose some of their own. The first
raids of a people on a realm strain it and are told in the world chronicle; later ones are kept in the town's and the
realm's own stories.
"""

from __future__ import annotations

import numpy as np

from . import rng
from .parts import Part
from .woods import WOODLAND

EVERY = 10               # years between chances to raid
BAND = 500.0             # raiders needed
RAID_REACH = 2           # places beyond a town's country from which they come
RAIDER_SHARE = 0.12      # share of communities that raid by custom, x warlike
CUSTOM = 0.06            # chance of a raid in EVERY years, from a band that raids by custom
HUNGER = 0.12            # ... from a starving one
HUNGRY = 0.05            # share starved (lately) from which hunger is at its worst
PECKISH = 0.01           # ... and below which it moves nobody to raid
WOODS = 0.10             # ... from woodland folk, x share of the town's woods cleared
FELLED = 0.4             # woods cleared about a town from which they take it ill
TOWN_GAP = 60            # years before the same town is raided again
BAND_GAP = 40            # ... and before the same community raids again
WALLS = 0.1              # weight of one townsperson against one raider
DEAD = 0.03              # share of the townsfolk killed, x the raiders' odds
LOSS = 0.02              # share of the raiders lost, x the odds against them
RAVAGE = 0.25            # share of the harvest burned
BURNT = 4                # ... for this many years
UNREST = 0.05            # what a people's first raids add to a realm's unrest
HUNGER_FADES = 0.9       # how much of the memory of hunger is left a year on


class Raids(Part):
    name = "raids"

    def __init__(self, world, scenario, seed: int):
        self.world, self.scenario, self.seed = world, scenario, int(seed)
        self.warlike = np.array([s["warlike"] for s in scenario.species], float)
        self.rate = float((scenario.raids or {}).get("rate", 1.0))     # the world's "how often they raid"
        self.hunger = np.zeros(world.size, np.float32)      # share of each place's people starved lately
        self.raids: list = []                               # raids still to strike or still burning
        self.towns: dict = {}                               # town -> year of its last raid
        self.bands: dict = {}                               # community -> year it last raided
        self.begun: dict = {}                               # "realm:species" -> annal of the first raids

    def apply(self, sim, year: int, conditions) -> None:
        """This year's dead of the raids, and the fields they burned."""
        if not self.raids:
            return
        for raid in self.raids:
            rows = np.asarray(raid["rows"], np.int64)
            conditions.farm_factor[rows] *= 1 - RAVAGE
            if year == raid["year"]:
                share = np.zeros((self.warlike.size, self.world.size))
                share[:, rows] = raid["dead"]
                share[raid["species"], np.asarray(raid["camps"], np.int64)] = raid["lost"]
                before = 0.0 if conditions.species_death is None else conditions.species_death
                conditions.species_death = 1 - (1 - share) * (1 - before)
        self.raids = [r for r in self.raids if year < r["year"] + BURNT - 1]

    def step(self, sim, year: int) -> None:
        pop = sim.peoples.pop
        total = pop.sum(axis=0)
        starved = np.divide(sim.peoples.last_starved.sum(axis=0), total, out=np.zeros(self.world.size), where=total > 0)
        self.hunger = (self.hunger * HUNGER_FADES + starved).astype(np.float32)
        if year % EVERY == 0 and self.rate > 0 and sim.kingdoms and sim.trade is not None:
            self._raid(sim, year)

    def _raid(self, sim, year: int) -> None:
        places, realms, w = sim.settlements, sim.realms, self.world
        towns, count = places.living_ids(), len(places.row)
        owner = np.full(count, -1, np.int64)
        held = np.asarray(realms.owner, np.int64)[:count]
        owner[:held.size] = held
        targets = towns[owner[towns] >= 0] if towns.size else towns        # only a realm's towns are raided
        if not targets.size:
            return
        term = np.asarray(sim.trade.territory, np.int64)
        free = np.ones(w.size, bool)                        # places under no realm
        free[term >= 0] = owner[term[term >= 0]] < 0
        near = np.where((term >= 0) & ~free, term, -1)      # the raidable town each place is within reach of
        land = ~w.edge_sea
        src, dst = w.edge_src[land], w.edge_dst[land]
        for _ in range(RAID_REACH):
            reach = (near[src] >= 0) & (near[dst] < 0)
            near[dst[reach]] = near[src[reach]]
        camps = np.flatnonzero(free & (near >= 0))
        if not camps.size:
            return
        pop, woods = sim.peoples.pop, sim.woods
        rest = 1 / np.sqrt(max(self.rate, 1.0))              # (raided and raiding folk rest less when raids are common)
        within = np.flatnonzero(near >= 0)
        wood = np.bincount(near[within], weights=(w.area_km2 * woods.wooded)[within], minlength=count)
        cut = np.bincount(near[within], weights=(w.area_km2 * woods.gone())[within], minlength=count)
        gone = np.divide(cut, wood, out=np.zeros(count), where=wood > 0)
        inside = np.flatnonzero(term >= 0)
        walls = np.bincount(term[inside], weights=pop.sum(axis=0)[inside], minlength=count)
        for s in range(self.warlike.size):
            there = camps[pop[s, camps] > 0]
            if not there.size:
                continue
            at = near[there]
            band = np.bincount(at, weights=pop[s, there], minlength=count)
            ready = targets[(band[targets] >= BAND) & (walls[targets] > 0)]
            if not ready.size:
                continue
            starving = np.bincount(at, weights=pop[s, there] * self.hunger[there], minlength=count)
            order = np.lexsort((-pop[s, there], at))        # each band's community: that of its largest camp
            first = order[np.flatnonzero(np.r_[True, np.diff(at[order]) != 0])]
            community = np.full(count, -1, np.int64)
            community[at[first]] = sim.comm[s, there[first]]
            ready = ready[community[ready] >= 0]
            comm = community[ready]
            custom = rng.uniform(self.seed, "raids.custom", 0, comm) < RAIDER_SHARE * self.warlike[s]
            hunger = starving[ready] / band[ready]
            force = band[ready] * self.warlike[s]
            odds = force / (force + WALLS * walls[ready])
            why = {"custom": CUSTOM * custom,
                   "hunger": HUNGER * np.where(hunger >= PECKISH, np.minimum(hunger / HUNGRY, 1.0), 0.0),
                   "felled woods": WOODS * np.where((woods.need[s] >= WOODLAND) & (gone[ready] >= FELLED), gone[ready], 0.0)}
            chance = self.rate * sum(why.values()) * self.warlike[s] * np.minimum(3 * odds, 1.0)
            drawn = rng.uniform(self.seed, "raids.raid", year, ready * 16 + s)
            for k in np.flatnonzero(drawn < chance).tolist():
                t, c = int(ready[k]), int(comm[k])
                if (year - self.towns.get(t, -TOWN_GAP) < TOWN_GAP * rest
                        or year - self.bands.get(c, -BAND_GAP) < BAND_GAP * rest):
                    continue
                motive = max(why, key=lambda name: why[name][k])
                self._strike(sim, year, s, t, int(owner[t]), c, motive, float(odds[k]),
                             np.flatnonzero(term == t), there[at == t])

    def _strike(self, sim, year, s, town, realm, community, motive, odds, rows, camps) -> None:
        dead = DEAD * odds
        self.towns[town] = self.bands[community] = year
        self.raids.append({"year": year + 1, "rows": rows.tolist(), "species": s, "dead": dead,
                           "camps": camps.tolist(), "lost": LOSS * (1 - odds)})
        tongue = int(sim.tongues.language_of()[community])
        figures = {"people": sim.species[s], "species": s, "motive": motive,
                   "tongue": next((x["name"] for x in sim.tongues.languages() if x["id"] == tongue), ""),
                   "dead": int(round(float(sim.peoples.pop[:, rows].sum()) * dead))}
        key = f"{realm}:{s}"
        new = key not in self.begun
        aid = sim.realms.annals.add(year, "raids_began" if new else "raid", realms=[realm], settlements=[town],
                                    figures=figures, why=[motive])
        if new:
            self.begun[key] = aid
            sim.realms._unrest(realm, UNREST, aid, year)

    def state(self) -> dict:
        return {"hunger": self.hunger.copy(), "raids": [dict(r) for r in self.raids], "towns": dict(self.towns),
                "bands": dict(self.bands), "begun": dict(self.begun)}

    def load(self, state: dict) -> None:
        self.hunger = np.array(state.get("hunger", np.zeros(self.world.size)), np.float32)
        self.raids = [dict(r) for r in state.get("raids", [])]
        self.towns, self.bands = dict(state.get("towns", {})), dict(state.get("bands", {}))
        self.begun = dict(state.get("begun", {}))

    def digest(self) -> bytes:
        return self.hunger.tobytes() + repr((self.raids, sorted(self.begun.items()))).encode()


# ── the chronicle ──
def _who(a) -> str:
    people, tongue = a["figures"].get("people", "folk"), a["figures"].get("tongue")
    return f"{people} who speak {tongue}" if tongue else people


def _cost(a, t) -> str:
    n = a["figures"].get("dead", 0)
    return f"{t.count(n)} died" if n else "the fields were burned"


def _began_text(a, t):
    realm, town = t.realm(a["realms"][0]), t.town(a["settlements"][0])
    lead = {"hunger": f"Hunger drove bands of {_who(a)}, who bow to no ruler, to raid {realm}",
            "felled woods": f"Driven from their woods, {_who(a)} began to raid {realm}"}.get(
        a["figures"].get("motive"), f"Bands of {_who(a)}, who live by raiding and bow to no ruler, began to harry {realm}")
    return f"{lead}: they fell on {town}, and {_cost(a, t)}."


def _raid_text(a, t):
    why = {"hunger": "Hungry raiders", "felled woods": "Raiders out of what was left of the woods"}.get(
        a["figures"].get("motive"), "Raiders")
    return f"{why}, {_who(a)}, fell on {t.town(a['settlements'][0])}; {_cost(a, t)}."


DESCRIBE = {"raids_began": _began_text, "raid": _raid_text}
