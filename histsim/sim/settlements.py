"""Settlements: places where people gather, emerging from the population, never placed by hand.

Contract: docs/m3-design.md. A settlement is the chief place of the country round one land row. Its size is a share
of the people living within reach (the row and its land neighbours); no people are taken out of the cells.

Rules in brief (numbers below):

- Favour of a row, fixed for a run: rivers (more for bigger ones), confluences, river mouths, coasts, good crop
  land and mountain passes (saddles: the ground rises and falls twice around the row) raise it; a fixed keyed
  "luck" per row (LUCK) adds variety.
- Density d round a row = people (all species) in the row + NEAR_WEIGHT x in its land neighbours, over the same
  weighting of their land; the catchment is d x REACH_KM2, so results hardly depend on the mesh's cell size.
- Local size = catchment x min(URBAN_MAX, URBAN_BASE x favour x luck x (FARM_FLOOR + (1 - FARM_FLOOR) x farming
  share round it) x (d / DENSITY_REF) ** SCALE_POWER). A living place aims at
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
- Named by the people of the dominant species there, from tongues.place_name(species, row); a place that cannot yet
  be named is tried again at each later update. The species of a place follows whoever is most numerous there.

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
URBAN_MAX = 0.35             # most of the catchment a place can hold
FARM_FLOOR = 0.08            # urban share of pure gatherers relative to farmers (gatherer sites are rare)
TRADE_GAIN = 0.5             # target size x (1 + this x sqrt(summed route flow))
MARKET_GAIN = 1.0            # and x (1 + this x (people of its trade hinterland / MARKET_REF) ** MARKET_POWER)
MARKET_REF = 1.0e6
MARKET_POWER = 0.5
FORTUNE_SD = 0.6             # each place's fortune: a slow keyed random walk in log size, spread (natural log) ...
FORTUNE_YEARS = 500.0        # ... and how long it takes to forget (mean-reverting); the rise and fall of places
FOUND_MIN = 300.0            # target size at which a place is founded
ABANDON = 100.0              # a place smaller than this is abandoned
RELAX = 0.25                 # share of the gap to its aim a place closes each update (EVERY years) when growing ...
RELAX_DOWN = 0.4             # ... and when shrinking (people leave a failing place faster than they come)
SPACING_KM = 70.0            # land kept free of other places round a place (in whole rings of neighbours, >= 1) ...
SPACING_WEAK_KM = 50.0       # ... but only this much next to a place smaller than the newcomer's target
MOST_LIVING = 1500           # places lived in at once, at most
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

EARTH_KM = 6371.0


class Settlements:
    def __init__(self, world: World, scenario, seed: int):
        self.world, self.seed = world, int(seed)
        self.L = world.size
        land = ~world.edge_sea
        self.l_src, self.l_dst = world.edge_src[land], world.edge_dst[land]
        self.l_start = np.searchsorted(self.l_src, np.arange(self.L + 1))
        self.reach_km2 = world.area_km2 + NEAR_WEIGHT * np.bincount(self.l_src, world.area_km2[self.l_dst],
                                                                     minlength=self.L)
        step_km = float(np.median(world.edge_km[land])) if land.any() else 1.0
        self.spacing = max(1, int(round(SPACING_KM / step_km)))
        self.spacing_weak = min(self.spacing, max(1, int(round(SPACING_WEAK_KM / step_km))))
        self.favour = self._favour()
        self.luck = LUCK[0] + (LUCK[1] - LUCK[0]) * rng.uniform(self.seed, "settlements.luck", 0, np.arange(self.L))
        self._reset()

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
        self.fortune = np.zeros(0, np.float64)  # log size factor, a slow random walk
        self.at_row = np.full(self.L, -1, np.int64)     # living place at each row
        self.ruin_row = np.full(self.L, -1, np.int64)   # ruin at each row
        self.year = 0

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
                    * (1 + MARKET_GAIN * (self.market / MARKET_REF) ** MARKET_POWER) * np.exp(self.fortune))
            rate = np.where(goal < self.size, RELAX_DOWN, RELAX)
            self.size = np.where(alive, self.size + rate * (goal - self.size), 0.0)
            gone = np.flatnonzero(alive & (self.size < ABANDON))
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
        farmers = (pop * peoples.farming).sum(0)
        near = lambda x: x + NEAR_WEIGHT * np.bincount(self.l_src, x[self.l_dst], minlength=self.L)
        reach = near(total)
        density = reach / self.reach_km2
        catchment = density * REACH_KM2
        share = np.divide(near(farmers), reach, out=np.zeros(self.L), where=reach > 0)
        urban = (URBAN_BASE * self.favour * self.luck * (FARM_FLOOR + (1 - FARM_FLOOR) * share)
                 * (density / DENSITY_REF) ** SCALE_POWER)
        return np.minimum(urban, URBAN_MAX) * catchment, pop

    def _found(self, year, target, pop):
        living = int((self.at_row >= 0).sum())
        room = MOST_LIVING - living
        if room <= 0:
            return
        cand = np.flatnonzero((target >= FOUND_MIN) & (pop.sum(0) > 0))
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
                ruins = nb[(self.ruin_row[nb] >= 0) & ~blocked[nb] & ~near1[nb] & (target[nb] >= 0.5 * FOUND_MIN)
                           & (pop[:, nb].sum(0) > 0)]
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
        self.at_row[row] = i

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
                "named": self.named[i] if self.named[i] >= 0 else None}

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

    # ── saving ──
    def state(self) -> dict:
        return {"row": np.array(self.row, np.int32), "founded": np.array(self.founded, np.int32),
                "abandoned": np.array(self.abandoned, np.int32), "resettled": np.array(self.resettled, np.int32),
                "species": np.array(self.species, np.int16), "named": np.array(self.named, np.int32),
                "name": list(self.name), "meaning": list(self.meaning), "language": list(self.language),
                "size": self.size.copy(), "trade": self.trade.copy(), "market": self.market.copy(), "fortune": self.fortune.copy(), "year": int(self.year)}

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
        self.year = int(state["year"])
        for i, (r, a) in enumerate(zip(self.row, self.abandoned)):
            if a < 0:
                self.at_row[r] = i
            else:
                self.ruin_row[r] = i
