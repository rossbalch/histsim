"""Settlements: places where people gather, emerging from the population, never placed by hand.

Contract: docs/archive/m3-design.md. A settlement is the chief place of the country round one land row. Its size is a share
of the people living within reach (the row and its land neighbours); no people are taken out of the cells.

Rules in brief (numbers below):

- Favour of a row, fixed for a run: rivers (more for bigger ones), confluences, river mouths, coasts, good crop
  land and mountain passes (saddles: the ground rises and falls twice around the row) raise it; a fixed keyed
  "luck" per row (LUCK) adds variety.
- Density d round a row = people (all species) in the row + NEAR_WEIGHT x in its land neighbours, over the same
  weighting of their land; the catchment is d x REACH_KM2, so results hardly depend on the mesh's cell size.
- Local size = catchment x min(URBAN_MAX, URBAN_BASE x favour x luck x (FARM_FLOOR + (1 - FARM_FLOOR) x farming
  share round it) x (d / DENSITY_REF) ** SCALE_POWER) x soil ** SOIL_SURPLUS (peoples.soil: worn fields leave
  little over for a town). A living place aims at
      local x (1 + TRADE_GAIN x sqrt(trade)) x (1 + MARKET_GAIN x (market / MARKET_REF) ** MARKET_POWER)
      x exp(fortune),
  where trade is the summed flow of its routes and market the people of its trade hinterland (both handed over by
  sim/trade.py through set_trade; 0 without trade), and fortune a slow mean-reverting keyed random walk (the rise
  and fall of places). Density, favour, busy routes, big markets and fortune together make sizes heavy-tailed.
- Every EVERY years: sizes move toward their aims (RELAX), places whose size falls below ABANDON are abandoned (kept
  as ruins, with their names), and new ones are founded at rows whose local size reaches FOUND_MIN, best first,
  at least SPACING_KM (in whole rings of neighbours, at least one) from any living place, only SPACING_WEAK_KM from
  a weaker one. A site on or next to a ruin resettles the ruin (same id, same name). At most MOST_LIVING are lived
  in at once.
- Falls (only with kingdoms on: scenario.kingdoms.enabled; off, nothing here changes). strike(id, loss, year, cause)
  empties a share of a place at once (a sack, a plague, an eruption, people fleeing a famine; the share killed or
  fled in it is worked out by sim/realms.py from the year's Conditions and from war) and leaves a blight: its aim is
  x exp(-blight), blight starting at BLIGHT_GAIN x -ln(1 - loss) (at most BLIGHT_MAX) and fading over BLIGHT_YEARS (fear, burnt
  fields, the dead not replaced). A place emptied to below ABANDON is abandoned at the next update. Every place
  remembers the parts of its aim at its greatest size; when it is abandoned, `fell[id]` says which part fell most
  since: "country" (the people round it went), "soil" (the fields round it wore out under long, heavy farming:
  (SOIL_TOWN + SOIL_SURPLUS) x the fall of peoples.soil in logs is taken from the country's part), "trade" (its
  routes and market fell away), "fortune" (its people drifted to other places), or "blight" (a shock, kept in `shock[id]` as the cause given to strike; it is the cause
  whenever its blight is still above RESETTLE_BLIGHT, whatever else fell more). A ruin is
  shunned (not resettled) while its blight is above RESETTLE_BLIGHT.
- Named by the people of the dominant species there, from tongues.place_name(species, row); a place that cannot yet
  be named is tried again at each later update. The species of a place follows whoever is most numerous there.
- Sparse peoples (opt-in species keys, docs/reference/population-design.md): `hold` (default 0) lets a people that never
  crowds into towns gather a share of its own people within reach into a hold (a clan hall, a grove) where it is
  the most numerous people: local size is at least hold x its own density x REACH_KM2 there. `town_min` (default 1)
  scales FOUND_MIN and ABANDON for rows and places of that people. With the defaults nothing here changes.
- found_at(row, year, species, people, why) founds a place at a chosen row (a realm's colony, sim/realms.py), moving
  `people` there from the nearest place of that people; its fortune starts so that its aim equals its size, fading
  as fortune does.

Deterministic: chance only from sim.rng (a fixed per-row luck, and each place's fortune keyed by id and year);
every choice is ordered by value, then row or id.

Each year the engine calls step(year, peoples, comm, tongues) after peoples (and events.after); work is done only
in years divisible by EVERY.
"""

from __future__ import annotations

import numpy as np

from . import rng
from .world import World

# ---------------------------------------------------------------------------------------------------------------
# Tunable constants
# ---------------------------------------------------------------------------------------------------------------
EVERY = 5                    # years between updates (sizes, founding, abandoning, naming)
NEAR_WEIGHT = 0.5            # weight of the neighbours in the density round a row
REACH_KM2 = 10000.0          # a place draws on the people of this much land round it (any cell size)
URBAN_BASE = 0.025           # share of the catchment living in the place, at favour 1, all farming, DENSITY_REF
DENSITY_REF = 4.0            # persons per km2 of that reference
SCALE_POWER = 0.35           # the share rises as density ** this: crowded country makes towns out of proportion
HALL_TOWN = 0.3             # share of those living in halls beneath a row that make a hall-town (mining.py), whatever the land says
URBAN_MAX = 0.35             # most of the catchment a place can hold
FARM_FLOOR = 0.08            # urban share of pure gatherers relative to farmers (gatherer sites are rare)
TRADE_GAIN = 0.5             # target size x (1 + this x sqrt(summed route flow))
MARKET_GAIN = 1.0            # and x (1 + this x (people of its trade hinterland / MARKET_REF) ** MARKET_POWER)
MARKET_REF = 1.0e6
HEALTH_SIZE = 0.3              # target size x (1 + this x health): sanitation and medicine raise the ceiling (economy.py; health 0 to 1)
WEALTH_GAIN = 0.6              # target size x (1 + this x (wealth - 0.5)): the economy's wealth, 0 to 1, 0.5 the middle (neutral)
MARKET_POWER = 0.5
FORTUNE_SD = 0.6             # each place's fortune: a slow keyed random walk in log size, spread (natural log) ...
FORTUNE_YEARS = 500.0        # ... and how long it takes to forget (mean-reverting); the rise and fall of places
FOUND_MIN = 300.0            # target size at which a place is founded
ABANDON = 100.0              # a place smaller than this is abandoned
RELAX = 0.25                 # share of the gap to its aim a place closes each update (EVERY years) when growing ...
RELAX_DOWN = 0.4             # ... and when shrinking (people leave a failing place faster than they come)
SPACING_KM = 70.0            # land kept free of other places round a place (in whole rings of neighbours, >= 1) ...
SPACING_WEAK_KM = 50.0       # ... but only this much next to a place smaller than the newcomer's target
MOST_LIVING = 4000           # places lived in at once, at most (1500 held back the larger worlds)
LUCK = (0.6, 1.4)            # fixed per-row factor on the urban share (keyed chance)
# Favour: 1 + these
F_RIVER = 0.8                # x log10(river m3/s / RIVER_MIN) / 2, 0 to 1
F_CONFLUENCE = 0.5           # two or more rivers meet
F_MOUTH = 0.8                # a river meets the sea
F_COAST = 0.8
F_SOIL = 0.4                 # x soil (0..1)
F_CROP = 0.6                 # x good crop land (capacity / CROP_GOOD, at most 1)
F_PASS = 0.5                 # a saddle in high ground
CROP_GOOD = 60.0             # persons per km2 (world.capacity, best mask) that count as fully good land
PASS_ELEVATION = 600.0       # a pass is at least this high
RIVER_MIN = 50.0             # m3/s that make a river for the favour and for confluences
# Falls (kingdoms on only)
BLIGHT_YEARS = 40.0          # a shock's hold on a place's aim fades by 1/e over this many years
BLIGHT_MAX = 6.0             # most blight (a razed place: its aim x exp(-6))
BLIGHT_GAIN = 2.0            # blight per unit of -ln(1 - loss): the emptied are not soon replaced
RESETTLE_BLIGHT = 0.3        # a ruin is not resettled while its blight is above this (shunned)
DESTROY_BLIGHT = 2.5         # blight a place destroyed outright (earthquake, wave, flood) leaves on its ruin (kingdoms on)

SOIL_TOWN = 1.35             # a town's aim falls about this many times as fast (in logs) as the soil round it ...
SOIL_SURPLUS = 2.0           # ... besides x soil ** this: worn fields feed their farmers but leave little for a town
PEAK = 7                     # columns of `peak`
TOWN_MIN_LOW = 0.05          # a species' town_min is at least this
COLONY_FORTUNE = 5.0         # most fortune (log) a colony starts with, to hold its aim at its founding size

EARTH_KM = 6371.0


class Settlements:
    def __init__(self, world: World, scenario, seed: int):
        self.seed = int(seed)
        self.L = world.size
        base = world.base                           # (the spacing of places is the mesh's, whatever the sea does)
        land = ~base.edge_sea
        step_km = float(np.median(base.edge_km[land])) if land.any() else 1.0
        self.spacing = max(1, int(round(SPACING_KM / step_km)))
        self.spacing_weak = min(self.spacing, max(1, int(round(SPACING_WEAK_KM / step_km))))
        self.falls = bool((getattr(scenario, "kingdoms", None) or {}).get("enabled", False))
        self.politics = None                         # set by the engine: realms' regimes help or hinder the growth of their towns
        species = getattr(scenario, "species", None) or []
        self.hold = np.array([float(s.get("hold", 0.0)) for s in species], np.float64)
        self.town_min = np.array([max(float(s.get("town_min", 1.0)), TOWN_MIN_LOW) for s in species], np.float64)
        self.sparse = bool((self.hold > 0).any() or (self.town_min != 1.0).any())   # (off: every rule as before)
        self.peoples = self.comm = None              # the last Peoples and communities given to step (found_at moves people)
        self._land(world)
        self.luck = LUCK[0] + (LUCK[1] - LUCK[0]) * rng.uniform(self.seed, "settlements.luck", 0, np.arange(self.L))
        self._reset()

    def reland(self, world: World) -> None:
        """The land has changed (a sundering): neighbours and favour from `world`."""
        self._land(world)

    def _land(self, world: World) -> None:
        self.world = world
        land = ~world.edge_sea
        self.l_src, self.l_dst = world.edge_src[land], world.edge_dst[land]
        self.l_start = np.searchsorted(self.l_src, np.arange(self.L + 1))
        self.reach_km2 = world.area_km2 + NEAR_WEIGHT * np.bincount(self.l_src, world.area_km2[self.l_dst],
                                                                     minlength=self.L)
        self.favour = self._favour()

    def _reset(self):
        self.row: list[int] = []
        self.founded: list[int] = []
        self.abandoned: list[int] = []       # -1 while lived in
        self.resettled: list[int] = []       # year last resettled, -1 if never
        self.species: list[int] = []
        self.name: list[str | None] = []
        self.meaning: list[str | None] = []
        self.language: list[str | None] = []
        self.named: list[int] = []           # year the name was given, -1 if not yet named
        self.size = np.zeros(0, np.float64)
        self.trade = np.zeros(0, np.float64)  # summed route flow, set by trade
        self.market = np.zeros(0, np.float64)  # people of its trade hinterland, set by trade
        self.wealth = np.zeros(0, np.float64)  # 0 to 1, set by the economy (0.5: no opinion)
        self.health = np.zeros(0, np.float64)  # 0 to 1, set by the economy: what the place's medicine and sanitation do
        self.fortune = np.zeros(0, np.float64)  # log size factor, a slow random walk
        self.at_row = np.full(self.L, -1, np.int64)     # living place at each row
        self.ruin_row = np.full(self.L, -1, np.int64)   # ruin at each row
        self.year = 0
        # falls (kingdoms on only; empty or zero otherwise)
        self.blight = np.zeros(0, np.float64)            # log factor holding a place's aim down after a shock
        self.shock: list[dict | None] = []               # the cause of the blight now in force (as strike gave it)
        self.fell: list[dict | None] = []                # why each ruin was last abandoned
        self.peak = np.zeros((0, PEAK), np.float64)      # at its greatest: size, year, then the logs of its aim's
                                                         # parts: country, trade, market, fortune, and of the soil
        # places (living or ruined) whose land sank under the sea: id -> {"year", "event", "rose" (year or None)}
        self.drowned: dict[int, dict] = {}
        self.why: dict[int, str] = {}            # places founded by found_at: id -> why ("colony")
        self.gone_now: list[int] = []            # destroyed or drowned this year, for the engine (not kept)

    # ── fixed: how favoured each row is ──
    def _favour(self) -> np.ndarray:
        w = self.world
        cells = w.cells
        river = w.river_q >= RIVER_MIN
        r_term = np.clip(np.log10(np.maximum(w.river_q, 1e-9) / RIVER_MIN) / 2, 0, 1)
        down = np.array(w.bundle["river_to"], np.int64)[cells]
        row_of = w.bundle.land_row.astype(np.int64)
        down_row = np.where(down >= 0, row_of[np.maximum(down, 0)], -1)
        inflow = np.zeros(self.L, np.int64)
        has = river & (down_row >= 0)
        np.add.at(inflow, down_row[has], 1)
        confluence = (inflow >= 2) & river
        terrain = np.array(w.bundle["terrain"])
        mouth = river & w.coast & ((down < 0) | (terrain[np.maximum(down, 0)] != 1))
        crop = np.clip(w.capacity.max(0) / CROP_GOOD, 0, 1)
        favour = (1 + F_RIVER * r_term + F_CONFLUENCE * confluence + F_MOUTH * mouth + F_COAST * w.coast
                  + F_SOIL * np.clip(w.soil, 0, 1) + F_CROP * crop + F_PASS * self._passes())
        favour[w.ice] = 0.0
        favour[w.drowned] = 0.0
        return favour

    def _passes(self) -> np.ndarray:
        """Saddles: high rows whose land neighbours, taken round the compass, are higher, lower, higher, lower."""
        w = self.world
        src, dst = self.l_src, self.l_dst
        lat, lon = np.radians(w.lat[src]), np.radians(w.lon[src])
        d = w.xyz[dst] - w.xyz[src]
        east = -np.sin(lon) * d[:, 0] + np.cos(lon) * d[:, 1]
        north = -np.sin(lat) * np.cos(lon) * d[:, 0] - np.sin(lat) * np.sin(lon) * d[:, 1] + np.cos(lat) * d[:, 2]
        order = np.lexsort((np.arctan2(north, east), src))
        s, up = src[order], (w.elevation_m[dst] > w.elevation_m[src])[order]
        start = np.searchsorted(s, np.arange(self.L + 1))
        nxt = np.arange(s.size) + 1
        last = start[1:] - 1                                   # wrap each ring round to its first
        has = start[1:] > start[:-1]
        nxt[last[has]] = start[:-1][has]
        changes = np.bincount(s, (up != up[np.minimum(nxt, s.size - 1)]).astype(float), minlength=self.L)
        count = np.diff(start)
        return (changes >= 4) & (count >= 4) & ~w.coast & (w.elevation_m >= PASS_ELEVATION)

    # ── each year ──
    def step(self, year: int, peoples, comm=None, tongues=None) -> None:
        self.year = year
        self.peoples, self.comm = peoples, comm
        if year % EVERY:
            return
        target, pop = self._targets(peoples)

        # the living: grow or shrink toward their targets; abandon the forsaken
        n = len(self.row)
        if n:
            rows = np.array(self.row, np.int64)
            alive = np.array(self.abandoned, np.int64) < 0
            self._wander(year, alive)
            goal = (target[rows] * (1 + TRADE_GAIN * np.sqrt(self.trade))
                    * (1 + MARKET_GAIN * (self.market / MARKET_REF) ** MARKET_POWER) * np.exp(self.fortune)
                    * (1 + WEALTH_GAIN * (self.wealth - 0.5)) * (1 + HEALTH_SIZE * self.health))
            if self.politics is not None:                      # peace and law, tyranny, heavy tax, bankruptcy (politics.place_effect)
                goal = goal * self.politics.place_effect("growth", n)
                if hasattr(self.politics, "capital_pull"):
                    goal = goal * self.politics.capital_pull(self.size)       # the seat of a realm draws on all of it
            if self.falls and self.blight.any():
                goal = goal * np.exp(-self.blight)
            rate = np.where(goal < self.size, RELAX_DOWN, RELAX)
            self.size = np.where(alive, self.size + rate * (goal - self.size), 0.0)
            floor = ABANDON * self.town_min[np.array(self.species, np.int64)] if self.sparse else ABANDON
            gone = np.flatnonzero(alive & (self.size < floor))
            if self.falls:
                soil = getattr(peoples, "soil", None)
                self._remember(year, alive, target[rows], gone, None if soil is None else soil[rows])
            for i in gone.tolist():
                self.abandoned[i] = year
                self.size[i] = 0.0
                self.trade[i] = 0.0
                self.market[i] = 0.0
                self.at_row[rows[i]] = -1
                self.ruin_row[rows[i]] = i
            alive[gone] = False
            dominant = np.argmax(pop[:, rows], axis=0)
            peopled = pop[:, rows].sum(0) > 0
            for i in np.flatnonzero(alive & peopled).tolist():
                self.species[i] = int(dominant[i])
        self._found(year, target, pop)
        if tongues is not None:
            self._name(tongues, pop, year)

    def _parts(self, target_rows, soil_rows=None):
        """(n, 5) logs of the parts of each place's aim: country, trade, market, fortune; and of the soil round it
        (a part of the country's)."""
        soil = np.zeros(len(target_rows)) if soil_rows is None else np.log(np.maximum(soil_rows, 1e-9))
        return np.stack([np.log(np.maximum(target_rows, 1e-9)), np.log1p(TRADE_GAIN * np.sqrt(self.trade)),
                         np.log1p(MARKET_GAIN * (self.market / MARKET_REF) ** MARKET_POWER), self.fortune, soil],
                        axis=1)

    def _remember(self, year, alive, target_rows, gone, soil_rows=None):
        """Keep each place's aim at its greatest size; say why the forsaken fell; let blight fade."""
        parts = self._parts(target_rows, soil_rows)
        top = alive & (self.size > self.peak[:, 0])
        top[gone] = False
        self.peak[top, 0], self.peak[top, 1], self.peak[top, 2:] = self.size[top], year, parts[top]
        for i in gone.tolist():
            drop = self.peak[i, 2:] - parts[i]
            soil = (SOIL_TOWN + SOIL_SURPLUS) * float(drop[4])   # (the share of the country's fall the soil explains)
            drops = {"country": float(drop[0]) - soil, "soil": soil, "trade": float(drop[1] + drop[2]),
                     "fortune": float(drop[3]), "blight": float(self.blight[i])}
            cause = max(drops, key=lambda k: (drops[k], k))
            if self.shock[i] is not None and self.blight[i] >= RESETTLE_BLIGHT:
                cause = "blight"              # a shock still in force is the reason, not the drift that followed
            self.fell[i] = {"year": int(year), "cause": cause, "shock": self.shock[i] if cause == "blight" else None,
                            "peak": int(round(self.peak[i, 0])), "peak_year": int(self.peak[i, 1]),
                            "drops": {k: round(v, 3) for k, v in drops.items()}}
        self.blight *= np.exp(-EVERY / BLIGHT_YEARS)
        faded = (self.blight < 1e-3) & (self.blight > 0)
        self.blight[faded] = 0.0
        for i in np.flatnonzero(faded).tolist():
            self.shock[i] = None

    def strike(self, i: int, loss: float, year: int, cause: dict) -> None:
        """A shock empties `loss` (0..1) of living place i at once and blights its aim for a while (kingdoms on).
        The cause is kept while its blight is the greater part of the blight in force."""
        if not self.falls or self.abandoned[i] >= 0 or loss <= 0:
            return
        loss = min(float(loss), 1.0)
        add = min(-BLIGHT_GAIN * np.log1p(-loss) if loss < 1 else BLIGHT_MAX, BLIGHT_MAX)
        if self.shock[i] is None or add >= self.blight[i]:
            self.shock[i] = dict(cause, year=int(year), loss=round(loss, 3))
        self.blight[i] = min(self.blight[i] + add, BLIGHT_MAX)
        self.size[i] *= 1 - loss

    def destroy(self, i: int, year: int, cause: dict, how: str = "destroyed") -> bool:
        """A living place is destroyed outright (how "destroyed": an earthquake, a great wave, a flood), drowned
        (how "drowned": its land sank under the sea) or deserted by the last of its people after a blow (how
        "blight": a great plague, a long drought; sim/realms.py): abandoned at once, its ruin kept, the reason in fell[i] (with
        kingdoms off too). A destroyed place's ruin is shunned for a while (kingdoms on: blight). People are not
        touched here: the event kills them in the land round it. False if it was not lived in."""
        if self.abandoned[i] >= 0:
            return False
        peak = float(self.peak[i, 0]) if self.falls and self.peak[i, 0] > 0 else float(self.size[i])
        peak_year = int(self.peak[i, 1]) if self.falls and self.peak[i, 0] > 0 else int(year)
        self.fell[i] = {"year": int(year), "cause": how, "shock": dict(cause), "peak": int(round(max(peak, self.size[i]))),
                        "peak_year": peak_year if peak >= self.size[i] else int(year), "drops": {}}
        if self.falls:
            self.shock[i] = dict(cause, year=int(year), loss=1.0)
            self.blight[i] = max(self.blight[i], DESTROY_BLIGHT)
        self.abandoned[i] = int(year)
        self.gone_now.append(int(i))
        self.size[i] = 0.0
        self.trade[i] = 0.0
        self.market[i] = 0.0
        row = self.row[i]
        self.at_row[row] = -1
        self.ruin_row[row] = i
        return True

    def drown(self, rows, year: int, event: int) -> tuple[list[int], list[int]]:
        """Land rows sank under the sea: the places lived in there are drowned (destroyed, how "drowned"), and every
        place there, living or ruined, is remembered as drowned. Returns (living places drowned, ruins drowned)."""
        sunk = np.zeros(self.L, bool)
        sunk[np.asarray(rows, np.int64)] = True
        living, ruins = [], []
        for i, r in enumerate(self.row):
            if not sunk[r]:
                continue
            if self.destroy(i, year, {"kind": "sundering", "event": int(event)}, "drowned"):
                living.append(i)
            else:
                ruins.append(i)
            self.drowned[i] = {"year": int(year), "event": int(event), "rose": None}
        return living, ruins

    def risen(self, rows, year: int) -> list[int]:
        """Drowned land rose again: its ruins are dry once more (they may be resettled). Returns their ids."""
        up = np.zeros(self.L, bool)
        up[np.asarray(rows, np.int64)] = True
        out = []
        for i, entry in sorted(self.drowned.items()):
            if up[self.row[i]] and entry["rose"] is None:
                entry["rose"] = int(year)
                out.append(i)
        return out

    def _wander(self, year, alive):
        """Each living place's fortune takes one step of a mean-reverting random walk (keyed by place and year)."""
        ids = np.flatnonzero(alive)
        if ids.size == 0:
            return
        u = rng.uniform(self.seed, "settlements.fortune", year, np.stack([2 * ids, 2 * ids + 1]))
        normal = np.sqrt(-2 * np.log(1 - u[0])) * np.cos(2 * np.pi * u[1])
        keep = np.exp(-EVERY / FORTUNE_YEARS)
        self.fortune[ids] = self.fortune[ids] * keep + FORTUNE_SD * np.sqrt(1 - keep ** 2) * normal

    def _targets(self, peoples):
        """(L,) size each row's place would have without trade, and the people (S, L)."""
        pop = peoples.pop
        total = pop.sum(0)
        settled = peoples.farming if getattr(peoples, "below", None) is None else np.maximum(peoples.farming, peoples.below)
        farmers = (pop * settled).sum(0)                  # (those who live in halls are as settled as any farmer)
        near = lambda x: x + NEAR_WEIGHT * np.bincount(self.l_src, x[self.l_dst], minlength=self.L)
        reach = near(total)
        density = reach / self.reach_km2
        catchment = density * REACH_KM2
        share = np.divide(near(farmers), reach, out=np.zeros(self.L), where=reach > 0)
        urban = (URBAN_BASE * self.favour * self.luck * (FARM_FLOOR + (1 - FARM_FLOOR) * share)
                 * (density / DENSITY_REF) ** SCALE_POWER)
        soil = getattr(peoples, "soil", None)
        if soil is not None and SOIL_SURPLUS:
            urban = urban * np.clip(soil, 0, 1) ** SOIL_SURPLUS
        target = np.minimum(urban, URBAN_MAX) * catchment
        below = getattr(peoples, "below", None)
        if below is not None:                               # halls are towns in themselves: a crowd gathered in one place
            target = np.maximum(target, HALL_TOWN * (pop * below).sum(0))
        if self.sparse and (self.hold > 0).any():          # holds of sparse peoples, where they are the most numerous
            dom = np.argmax(pop, axis=0)
            for s in np.flatnonzero(self.hold > 0).tolist():
                mine = (dom == s) & (pop[s] > 0)
                if mine.any():
                    own = near(pop[s]) / self.reach_km2 * REACH_KM2 * self.hold[s]
                    target = np.where(mine, np.maximum(target, own), target)
        return target, pop

    def _found_min(self, pop) -> np.ndarray | float:
        """The size at which a place is founded at each row: FOUND_MIN, scaled by the town_min of the people most
        numerous there (sparse peoples)."""
        if not self.sparse:
            return FOUND_MIN
        return FOUND_MIN * self.town_min[np.argmax(pop, axis=0)]

    def _found(self, year, target, pop):
        living = int((self.at_row >= 0).sum())
        room = MOST_LIVING - living
        if room <= 0:
            return
        found_min = self._found_min(pop)
        cand = np.flatnonzero((target >= found_min) & (pop.sum(0) > 0))
        shunned = None
        if self.falls and self.blight.any():
            shunned = np.zeros(self.L, bool)
            ruined = self.ruin_row >= 0
            shunned[ruined] = self.blight[self.ruin_row[ruined]] > RESETTLE_BLIGHT
            cand = cand[~shunned[cand]]
        if cand.size == 0:
            return
        occupied = self.at_row >= 0
        sizes = np.zeros(self.L)
        sizes[occupied] = self.size[self.at_row[occupied]]
        near1 = self._dilate(occupied, self.spacing_weak)
        cand = cand[~near1[cand]]
        if cand.size == 0:
            return
        strong = self._dilate_max(sizes, self.spacing)                      # biggest place within SPACING rings
        cand = cand[strong[cand] < target[cand]]
        cand = cand[np.lexsort((cand, -target[cand]))]                   # best first
        blocked = np.zeros(self.L, bool)
        for r in cand.tolist():
            if room <= 0:
                break
            if blocked[r]:
                continue
            site = r
            if self.ruin_row[r] < 0:                                     # a ruin next door is resettled instead
                nb = self.l_dst[self.l_start[r]:self.l_start[r + 1]]
                ruins = nb[(self.ruin_row[nb] >= 0) & ~blocked[nb] & ~near1[nb]
                           & (target[nb] >= 0.5 * (found_min if np.isscalar(found_min) else found_min[nb]))
                           & (pop[:, nb].sum(0) > 0)]
                if shunned is not None:
                    ruins = ruins[~shunned[ruins]]
                if ruins.size:
                    site = int(ruins[np.lexsort((ruins, -target[ruins]))][0])
            self._settle(site, year, target[site], pop)
            room -= 1
            for x in self._ring(site, self.spacing):
                blocked[x] = True

    def _settle(self, row, year, size, pop):
        species = int(np.argmax(pop[:, row]))
        i = int(self.ruin_row[row])
        if i >= 0:
            self.abandoned[i] = -1
            self.resettled[i] = year
            self.species[i] = species
            self.size[i] = size
            self.fortune[i] = 0.0
            self.ruin_row[row] = -1
            if self.falls:
                self.blight[i], self.shock[i] = 0.0, None
                self.peak[i] = [0, year] + [0] * (PEAK - 2)
        else:
            i = len(self.row)
            self.row.append(int(row))
            self.founded.append(int(year))
            self.abandoned.append(-1)
            self.resettled.append(-1)
            self.species.append(species)
            self.name.append(None)
            self.meaning.append(None)
            self.language.append(None)
            self.named.append(-1)
            self.size = np.append(self.size, float(size))
            self.trade = np.append(self.trade, 0.0)
            self.market = np.append(self.market, 0.0)
            self.fortune = np.append(self.fortune, 0.0)
            self.wealth = np.append(self.wealth, 0.5)
            self.health = np.append(self.health, 0.0)
            self.blight = np.append(self.blight, 0.0)
            self.shock.append(None)
            self.fell.append(None)
            self.peak = np.vstack([self.peak, [[0, year] + [0] * (PEAK - 2)]])
        self.at_row[row] = i

    def found_at(self, row: int, year: int, species: int, people: float, why: str = "colony") -> int | None:
        """Found a place at land row `row` (a realm's colony; contract docs/archive/contracts-round5.md). `people` of `species`
        are moved there from the row of the nearest living place of that people that can spare them (at most half its
        country's people of that kind; none moved if there is none, or before the first step). Its fortune starts so
        that its aim is its size, and fades as any place's does. A ruin at the row is resettled. Returns the place's
        id, or None where no place can stand: out of range, drowned or ice (favour 0), a living place on the row or
        next to it, no people, or MOST_LIVING reached."""
        row, species, people = int(row), int(species), float(people)
        if not (0 <= row < self.L) or people <= 0 or self.favour[row] <= 0:
            return None
        if self.at_row[row] >= 0 or (self.at_row[self.l_dst[self.l_start[row]:self.l_start[row + 1]]] >= 0).any():
            return None
        if int((self.at_row >= 0).sum()) >= MOST_LIVING:
            return None
        peoples = self.peoples
        if peoples is not None:
            if not 0 <= species < peoples.S or peoples.hab[species, row] <= 0:
                return None
            ids = self.living_ids()
            ids = ids[(np.array(self.species, np.int64)[ids] == species)] if ids.size else ids
            if ids.size:
                rows = self.rows_of(ids)
                spare = 0.5 * peoples.pop[species, rows]
                ok = spare > 0
                if ok.any():
                    ids, rows, spare = ids[ok], rows[ok], spare[ok]
                    xyz = self.world.xyz
                    k = int(np.lexsort((ids, -(xyz[rows] @ xyz[row])))[0])        # nearest first, then lowest id
                    moved = min(people, float(spare[k]))
                    if self.comm is not None and self.comm[species, row] < 0:
                        self.comm[species, row] = self.comm[species, int(rows[k])]
                    peoples.move_party(species, int(rows[k]), row, moved)
                    people = moved
            if people <= 0:
                return None
        pop = np.zeros((max(species + 1, 1), self.L)) if peoples is None else peoples.pop
        self._settle(row, int(year), people, pop)
        i = int(self.at_row[row])
        self.species[i] = species
        if peoples is not None:
            target, _ = self._targets(peoples)
            base = max(float(target[row]), 1e-9)
            self.fortune[i] = float(np.clip(np.log(people / base), 0.0, COLONY_FORTUNE))
        else:
            self.fortune[i] = COLONY_FORTUNE
        if self.falls:
            self.shock[i] = None
        self.why[i] = str(why)
        return i

    def _name(self, tongues, pop, year):
        for i, n in enumerate(self.name):
            if n is not None or self.abandoned[i] >= 0:
                continue
            row = self.row[i]
            order = [self.species[i]] + [s for s in np.argsort(-pop[:, row], kind="stable").tolist()
                                         if s != self.species[i] and pop[s, row] > 0]
            for s in order:
                given = tongues.place_name(int(s), row)
                if given:
                    self.name[i], self.meaning[i] = given["name"], given["meaning"]
                    self.language[i], self.named[i] = given["language"], int(year)
                    break

    # ── neighbourhoods over land edges ──
    def _dilate(self, mask: np.ndarray, rings: int) -> np.ndarray:
        out = mask.copy()
        for _ in range(rings):
            out = out | (np.bincount(self.l_src, out[self.l_dst], minlength=self.L) > 0)
        return out

    def _dilate_max(self, values: np.ndarray, rings: int) -> np.ndarray:
        out = values.copy()
        for _ in range(rings):
            grown = out.copy()
            np.maximum.at(grown, self.l_src, out[self.l_dst])
            out = grown
        return out

    def _ring(self, row: int, rings: int) -> list[int]:
        seen, edge = {row}, [row]
        for _ in range(rings):
            nxt = []
            for r in edge:
                for x in self.l_dst[self.l_start[r]:self.l_start[r + 1]].tolist():
                    if x not in seen:
                        seen.add(x)
                        nxt.append(x)
            edge = nxt
        return sorted(seen)

    # ── questions ──
    def living_ids(self) -> np.ndarray:
        """int64 ids of the places lived in now, ascending."""
        return np.flatnonzero(np.array(self.abandoned, np.int64) < 0) if self.row else np.zeros(0, np.int64)

    def rows_of(self, ids) -> np.ndarray:
        return np.array(self.row, np.int64)[np.asarray(ids, np.int64)] if self.row else np.zeros(0, np.int64)

    def at(self, row: int) -> int | None:
        """The place lived in at this land row, if any."""
        i = int(self.at_row[row])
        return i if i >= 0 else None

    def nearest(self, row: int, max_km: float | None = None) -> int | None:
        """The living place nearest this land row (as the crow flies), if any within max_km."""
        ids = self.living_ids()
        if ids.size == 0:
            return None
        xyz = self.world.xyz
        dot = xyz[self.rows_of(ids)] @ xyz[row]
        k = int(np.argmax(dot))
        if max_km is not None and EARTH_KM * np.arccos(np.clip(dot[k], -1, 1)) > max_km:
            return None
        return int(ids[k])

    def _item(self, i: int) -> dict:
        r = self.row[i]
        return {"id": i, "row": r, "lat": round(float(self.world.lat[r]), 3), "lon": round(float(self.world.lon[r]), 3),
                "founded": self.founded[i], "abandoned": self.abandoned[i] if self.abandoned[i] >= 0 else None,
                "resettled": self.resettled[i] if self.resettled[i] >= 0 else None,
                "species": self.species[i], "size": int(round(float(self.size[i]))), "name": self.name[i],
                "meaning": self.meaning[i], "language": self.language[i],
                "named": self.named[i] if self.named[i] >= 0 else None,
                **({"fell": self.fell[i]} if self.falls and self.fell[i] is not None else {})}

    @property
    def items(self) -> list[dict]:
        """Every place ever, by id (JSON-serialisable)."""
        return [self._item(i) for i in range(len(self.row))]

    def living(self) -> list[dict]:
        return [self._item(int(i)) for i in self.living_ids()]

    def frame(self) -> dict:
        """The living places, compactly, for a snapshot: id, row (int32), size (float32), name (list)."""
        ids = self.living_ids()
        return {"id": ids.astype(np.int32), "row": self.rows_of(ids).astype(np.int32),
                "size": self.size[ids].astype(np.float32), "name": [self.name[i] for i in ids.tolist()]}

    def set_trade(self, ids, flow, market=None) -> None:
        """Summed route flow and hinterland people per place (trade calls this after each change of its network;
        places not given get 0)."""
        ids = np.asarray(ids, np.int64)
        self.trade = np.zeros(len(self.row))
        self.trade[ids] = np.asarray(flow, np.float64)
        self.market = np.zeros(len(self.row))
        if market is not None:
            self.market[ids] = np.asarray(market, np.float64)
        ruined = np.array(self.abandoned, np.int64) >= 0
        self.trade[ruined] = 0.0
        self.market[ruined] = 0.0

    def set_health(self, ids, health) -> None:
        """Each place's health effect, 0 to 1 (the economy calls this at each update; places not given get 0)."""
        self.health = np.zeros(len(self.row))
        self.health[np.asarray(ids, np.int64)] = np.asarray(health, np.float64)

    def set_wealth(self, ids, wealth) -> None:
        """Each place's wealth, 0 to 1 (the economy calls this at each update; places not given keep 0.5, the middle)."""
        self.wealth = np.full(len(self.row), 0.5)
        ids = np.asarray(ids, np.int64)
        self.wealth[ids] = np.asarray(wealth, np.float64)

    # ── saving ──
    def state(self) -> dict:
        return {"row": np.array(self.row, np.int32), "founded": np.array(self.founded, np.int32),
                "abandoned": np.array(self.abandoned, np.int32), "resettled": np.array(self.resettled, np.int32),
                "species": np.array(self.species, np.int16), "named": np.array(self.named, np.int32),
                "name": list(self.name), "meaning": list(self.meaning), "language": list(self.language),
                "size": self.size.copy(), "trade": self.trade.copy(), "market": self.market.copy(), "fortune": self.fortune.copy(), "wealth": self.wealth.copy(), "health": self.health.copy(), "year": int(self.year),
                "blight": self.blight.copy(), "shock": [None if x is None else dict(x) for x in self.shock],
                "fell": [None if x is None else {**x, "drops": dict(x["drops"])} for x in self.fell],
                "peak": self.peak.copy(), **({"drowned": [[i, d["year"], d["event"], d["rose"]] for i, d in
                                                     sorted(self.drowned.items())]} if self.drowned else {}),
                **({"why": [[i, w] for i, w in sorted(self.why.items())]} if self.why else {})}

    def load(self, state: dict) -> None:
        self._reset()
        for key in ("row", "founded", "abandoned", "resettled", "species", "named"):
            setattr(self, key, [int(v) for v in state[key]])
        for key in ("name", "meaning", "language"):
            setattr(self, key, list(state[key]))
        self.size = np.array(state["size"], np.float64)
        self.trade = np.array(state["trade"], np.float64)
        self.market = np.array(state["market"], np.float64)
        self.fortune = np.array(state["fortune"], np.float64)
        self.wealth = np.array(state.get("wealth", np.full(len(state["row"]), 0.5)), np.float64)
        self.health = np.array(state.get("health", np.zeros(len(state["row"]))), np.float64)
        self.year = int(state["year"])
        n = len(self.row)
        self.blight = np.array(state.get("blight", np.zeros(n)), np.float64)
        self.shock = [None if x is None else dict(x) for x in state.get("shock", [None] * n)]
        self.fell = [None if x is None else {**x, "drops": dict(x["drops"])} for x in state.get("fell", [None] * n)]
        peak = np.array(state.get("peak", np.zeros((n, PEAK))), np.float64)
        peak = peak.reshape(n, -1) if n else np.zeros((0, PEAK))
        self.peak = np.zeros((n, PEAK))
        self.peak[:, :peak.shape[1]] = peak[:, :PEAK]
        self.drowned = {int(i): {"year": int(y), "event": int(e), "rose": None if r is None else int(r)}
                        for i, y, e, r in state.get("drowned", [])}
        self.why = {int(i): str(w) for i, w in state.get("why", [])}
        for i, (r, a) in enumerate(zip(self.row, self.abandoned)):
            if a < 0:
                self.at_row[r] = i
            else:
                self.ruin_row[r] = i
