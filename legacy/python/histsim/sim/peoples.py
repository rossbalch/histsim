"""Peoples: how many of each species live where, how they live (gathering or farming), what farming techniques
they know, and where farming was first invented.

Contract: docs/archive/m1-design.md. Rules in brief, all per species s and land row l:

- Habitat hab[s, l] in 0..1 from the species' three trapezoid ranges (yearly temperature, yearly rain, elevation);
  0 on ice.
- Support K = hab * (gatherer density * dry land * (1 - f) + farming density * whole cell area * f), where f is the
  share living by farming. Gatherer density comes from warmth, rain, water, coast and pasture. Farming density is
  world.capacity under the best technique mask the cell knows, times a realised share that grows with the time
  since farming reached the cell, times what the soil still gives (`soil`, 1 at first): long, heavy farming wears
  fragile land (thin, dry soil, ramped FRAGILE_FROM..FRAGILE_TO) down toward 1 - SOIL_DEPTH x fragility over
  SOIL_WEAR_YEARS while it is farmed near what it feeds now, and land left or lightly farmed recovers over
  SOIL_REST_YEARS (see _wear).
- Growth is logistic, p *= exp(r * (1 - crowding)), r from growth and lifespan; above crowding 1 people die
  at exp(-STARVE_RATE * (crowding - 1)) a year. Crowding = own share of the land
  (p / K) + COMPETITION * the shares the other species there fill, so species in one cell coexist, each thinner.
- Movement along the world's edges toward room: gatherers and farmers move separately, each toward the room its
  own way of life would find there; the fuller a cell, the more leave; harder journeys and sea hops are rarer.
  A trickle cannot settle empty land: now and then a party of SETTLE_MIN goes instead (same mean, keyed chance).
  Migration only moves people. A new cell takes the community of the neighbour that sent the most settlers.
- Farming. A cell's farming share grows by local conversion (logistic, ADOPT_RATE x leaning x gain, where gain
  = (farm support - gather support) / their sum) only where a real group of at least MIN_FARMERS farms; where
  farming pays less than gathering it is abandoned. Fewer than FARMER_FLOOR farmers go back to gathering.
  New cells take up farming in two ways:
  * contact: each year a cell next to a farming group is converted with chance CONTACT_KM_YEAR x spread_rate /
    journey effort (easy km) per farming neighbour (another species' farmers count ACROSS_SPECIES), times the
    cell's gain and its species' leaning; a converted cell starts with a whole group (MIN_FARMERS or
    SEED_SHARE of its people) and at once teaches its own neighbours, so the front speed is proportional to
    spread_rate and to gain x leaning. Measured on poc and second at spread_rate 1: median 0.7-0.9 km a year
    from the hearth (gain on newly reached crop land is typically 0.3-0.6), slower over poor or hard land.
  * farmers moving (FARMER_MOBILITY): with spread_rate 0 this alone carries farming, at about 0.3 km a year.
  Measured front (seed 1, median km a year from the first hearth), spread_rate 0 / 0.5 / 1 / 2:
  poc 0.3 / 0.6 / 0.8 / 2.1, second 0.3 / 0.6 / 0.8 / 1.4 (roughly proportional above the demic floor).
- Seafaring (sim/seafaring.py, when the engine sets `seafaring`): a sea hop is open to a species' migrants only where
  they know the stage it needs (world.sea_need), and to farming contact only where someone at either end does.
  `last_settled` lists each step's newly settled rows and their biggest senders, so knowledge can follow;
  move_party carries a voyage's founding party. Without it nothing here changes.
- Hearths: rare independent inventions where gatherers are crowded, crop land is good and seasons are marked,
  away from any farming.
- Techniques (flood, canal, terrace, raised) are invented by settled farmers where they raise capacity, and pass
  between neighbouring farmers.
- Conditions (sim/conditions.py, optional in step): farm_factor and wild_factor scale farming and gathering
  support per row, species_factor per species and row; death kills that share of everyone first. Where support
  falls, crowding rises above 1: people die off over several years (exp(-STARVE_RATE (crowding - 1)) a year,
  whatever the species' growth) and more of them leave.
  Famine: where this year's food falls short of the usual (shortfall = 1 - factor, for farmers from
  farm_factor, for gatherers from wild_factor, both times species_factor), FAMINE_DEATH * shortfall **
  FAMINE_POWER of them die that year, full cell or not (famine replaces, not adds to, the deaths of a usual
  year), births follow this year's food, and FAMINE_FLIGHT * shortfall adds to
  the urge to leave. Support above usual changes no deaths.
  After each step (S, L) float64 arrays, zeros without conditions: last_killed, the people death killed;
  last_starved, real deaths from famine and from crowding beyond a usual year; last_unborn, births a usual year
  would have had that did not happen.
"""

from __future__ import annotations

import numpy as np

from . import rng
from .conditions import Conditions
from .world import World

# ---------------------------------------------------------------------------------------------------------------
# Tunable constants, all in one place.
# ---------------------------------------------------------------------------------------------------------------
# Gathering and hunting
FORAGE_MIN = 0.03            # persons per km2 of dry land on the poorest habitable land
FORAGE_MAX = 0.40            # ... on the richest (warm, wet, rivers, coast, game)
# Growth
GROWTH_RATE = 0.025          # per year, at growth 1 and lifespan LIFESPAN_REF, in an empty cell
LIFESPAN_REF = 60.0
LIFESPAN_POWER = 0.5         # growth scales as (LIFESPAN_REF / lifespan) ** this
COMPETITION = 0.5            # how much the share of a cell's land another species fills crowds this one (0..1)
FAMINE_DEATH = 0.12          # share dying in a year when this year's food is nothing (shortfall 1) ...
FAMINE_POWER = 2.0           # ... falling as shortfall ** this: a 10% cut kills 0.12%, a 50% cut 3%, a 70% cut 6%
FAMINE_FLIGHT = 3.0          # extra urge to leave per unit of shortfall (cf. PUSH)
STARVE_RATE = 0.1            # yearly death exponent per unit of crowding over 1 (in usual years)
EXTINCT_POP = 2.0            # a group below this dies out
# Movement
DIFFUSION_KM2 = 400.0        # km2 a year: how far gatherers roam and drift, at movement 1
FARMER_MOBILITY = 0.01       # farmers' drift relative to gatherers'
DRIFT = 0.1                  # emigration from an empty-feeling cell, relative to a full one
PUSH = 2.0                   # extra emigration per unit of crowding over 1
MAX_OUT = 0.25               # most of a cell's people that leave in one year
SEA_FACTOR = 0.25            # sea hops are rarer than land journeys of the same effort
SETTLE_MIN = 5.0             # fewest people that settle an empty cell in one year
# Farming
REALISED_START = 0.025       # share of world.capacity realised when farming arrives
REALISED_MAX = 0.13          # ... approached after long farming
REALISED_YEARS = 1500.0      # time constant of that rise
SOIL_DEPTH = 0.7             # worn soil: farming support x soil, soil heading for 1 - this x fragility x wear ...
SOIL_FROM = 0.5              # ... wear = (use - this) / (1 - this), use = farmers / what the land feeds now
SOIL_WEAR_YEARS = 500.0      # time constant of the wearing (heavy farming, generation after generation)
SOIL_REST_YEARS = 150.0      # ... and of the recovery where the land is left or lightly farmed
SOIL_DRY_MM = 1200.0         # raw fragility = (1 - bundle soil) x (0.4 + 0.6 x dryness), dryness 1 - rain / this
FRAGILE_FROM, FRAGILE_TO = 0.15, 0.35   # fragility 0 below the first raw value, rising to 1 at the second
ADOPT_RATE = 0.04           # per year: local conversion of gatherers to farming where it pays fully
CONTACT_KM_YEAR = 1.0        # contact: yearly chance that a neighbour with a farming group converts a cell is this
                             # / journey effort (easy km), times spread_rate, the cell's gain and its leaning
SEED_SHARE = 0.1             # share of a cell that takes up farming when contact converts it
MIN_FARMERS = 10.0           # fewer farmers than this do not grow by conversion, teach neighbours or count as farmed
FARMER_FLOOR = 1.0           # fewer farmers than this in a cell go back to gathering
ACROSS_SPECIES = 0.3         # contact with farmers of another species counts this much
FARMED_AT = 0.2              # share of farmers at which a cell counts as farmed (farmed_since)
CROWD_MAX = 50.0             # crowding is capped here (where a species cannot live at all)
# Hearths
HEARTH_HAZARD = 2.0e-6       # per year per cell at full readiness, at hearth_rate 1 and farming 1
HEARTH_CELL_KM2 = 4300.0     # ... for cells of about this size (the 120,000-cell mesh). Round 6: a coarser mesh (second,
                             # 40,000 cells of 12,500 km2) had a third of the chances per km2 and farmed 1,500 years
                             # late; its hazard is scaled up by its mean land cell over this (never down: finer meshes
                             # keep their chances, so their histories are unchanged)
HEARTH_LAND_REF = 4000.0     # round 6 fix-up: a world whose summed hearth readiness land (hearth_land, x hearth_area) is under
HEARTH_LAND_MAX = 100.0      # this (deserts, ice) has its hearth chance x (REF / that sum) ** POWER, at most x MAX: its few river valleys
                             # and oases become hearths as the Nile and the Tigris did, instead of 1,000s of years late. Every
                             # world of round 5 has 5,000 or more (wet 5,276), so they are unchanged
HEARTH_LAND_POWER = 2.0      # (squared: such valleys are also thinly peopled, foragers barely reach them; measured on randomB
                             # the summed readiness was a hundredth of fourth's, with a twelfth of its hearth land)
CROP_GOOD = 40.0             # world.capacity[0] (persons/km2) that counts as fully good crop land
SEASON_SPAN_C = 15.0         # warm-cold month spread for fully marked seasons
HEARTH_SHARE = 0.3           # share of the inventors who farm at once
# Techniques
TECH_EVERY = 5               # years between technique checks (also hearth checks)
TECH_INVENT = 0.002          # per year per farmed cell, where the technique pays fully
TECH_PAYS = 0.25             # relative capacity gain at which a technique pays fully
TECH_MIN_YEARS = 200         # years of farming before a cell invents techniques
TECH_SPREAD = 0.02           # per year, from farming neighbours that know it
TECH_FARMERS = 0.3           # share of farmers a cell needs to invent, adopt or pass on a technique
FOUNDERS_MIN, FOUNDERS_MAX = 300, 3000
FOUNDER_HABITAT = 0.6        # founding groups start where habitat is at least this good
FOUNDER_APART_KM = 1500.0    # founding groups keep at least this far apart where they can
FOUNDER_REGION_KM2 = 2.0e6   # founding groups start on landmasses at least this big where they can

EARTH_KM = 6371.0
TECHNIQUES = 4


def _usual(c: Conditions, S: int, L: int) -> bool:
    """Conditions that change nothing (then the step is exactly that without conditions)."""
    for name, shape in (("farm_factor", (L,)), ("wild_factor", (L,)), ("species_factor", (S, L)), ("death", (L,))):
        if np.shape(getattr(c, name)) != shape:
            raise ValueError(f"conditions.{name} must have shape {shape}, not {np.shape(getattr(c, name))}")
    for name in ("standing", "species_death"):
        value = getattr(c, name)
        if value is not None and np.shape(value) != (S, L):
            raise ValueError(f"conditions.{name} must have shape {(S, L)}, not {np.shape(value)}")
    return bool((c.farm_factor == 1).all() and (c.wild_factor == 1).all() and (c.species_factor == 1).all()
                and (c.death == 0).all() and (c.standing is None or (c.standing == 1).all())
                and (c.species_death is None or not c.species_death.any())
                and (c.standing_forage is None or (c.standing_forage == 1).all()))


def trapezoid(x: np.ndarray, r) -> np.ndarray:
    a, b, c, d = (float(v) for v in r)
    up = np.clip((x - a) / (b - a), 0, 1) if b > a else (x >= a).astype(float)
    down = np.clip((d - x) / (d - c), 0, 1) if d > c else (x <= d).astype(float)
    return np.minimum(up, down)


class Peoples:
    def __init__(self, world: World, scenario, seed: int):
        self.world, self.scenario, self.seed = world, scenario, int(seed)
        species = scenario.species
        S, L = len(species), world.size
        self.S, self.L = S, L
        self.hearth_rate = float(scenario.farming["hearth_rate"])
        self.hearth_area = max(1.0, float(np.mean(world.area_km2)) / HEARTH_CELL_KM2) if L else 1.0
        self.hearth_scarce = None             # (the scarcity factor: set with hearth_land below)
        self.spread_rate = float(scenario.farming["spread_rate"])
        self.leaning = np.array([s["farming"] for s in species], float)
        self.movement = np.array([s["movement"] for s in species], float)
        self.growth = np.array([GROWTH_RATE * s["growth"] * (LIFESPAN_REF / s["lifespan"]) ** LIFESPAN_POWER
                                for s in species])
        self._land(world)

        self.pop = np.zeros((S, L))
        self.last_killed = np.zeros((S, L))     # people conditions.death killed in the last step
        self.last_starved = np.zeros((S, L))    # deaths from famine and crowding beyond a usual year
        self.last_unborn = np.zeros((S, L))     # births a usual year would have had that did not happen
        self.farming = np.zeros((S, L), np.float32)
        self.tech = np.zeros((S, L), np.uint8)
        self.farmed_since = np.full(L, -1, np.int32)
        self.soil = np.ones(L)                  # share of its farming support the land still gives (worn, rested)
        self.hearths: list[dict] = []
        self.year = 0
        self.seafaring = None                   # a Seafaring, set by the engine when the scenario has it
        self.looks = None                       # a Looks, set by the engine: told of parties that move
        self.last_settled: dict = {}            # species -> (rows newly settled in the last step, their senders)

    def reland(self, world: World) -> None:
        """The land has changed (a sundering): what each row offers and who neighbours whom, from `world`."""
        self._land(world)

    def _land(self, world: World) -> None:
        """Everything fixed by the land: habitat, gathering and farming support, edges. Drowned rows support no one."""
        self.world = world
        species, S, L = self.scenario.species, self.S, self.L
        w = world
        hab = np.empty((S, L))
        for i, s in enumerate(species):
            hab[i] = (trapezoid(w.temp_year, s["temperature_c"]) * trapezoid(w.rain_year, s["rain_mm"])
                      * trapezoid(w.elevation_m, s["elevation_m"]))
        hab[:, w.ice] = 0.0
        hab[:, w.drowned] = 0.0
        self.hab = hab

        warm = np.clip((w.temp_year + 10) / 30, 0, 1)
        wet = np.clip(w.rain_year / 800, 0, 1)
        water = 0.3 * (w.river_q > 10) + 0.3 * w.coast + 0.2 * np.clip(w.wetland, 0, 1)
        prod = np.clip(0.6 * np.sqrt(warm * wet) + 0.25 * w.pasture + water, 0, 1.2) / 1.2
        self.forage_d = FORAGE_MIN + (FORAGE_MAX - FORAGE_MIN) * prod     # persons / km2 dry land
        self.forage_k = hab * (self.forage_d * w.area_km2)                # (S, L) persons, all gatherers
        self.forage_land = self.forage_k                                  # ... as the land alone gives it
        self.under_k = None                                               # (S, L) support of halls below ground
        self.below = None                                                 # (S, L) share of them living below ground

        whole = np.array(w.bundle["area_km2"][w.cells], np.float64)       # capacity is per km2 of whole cell
        cap = w.capacity * whole                                          # (16, L) persons
        best = cap.copy()
        for m in range(16):                                               # best over the masks a cell knows
            sub = m
            while sub:
                sub = (sub - 1) & m
                best[m] = np.maximum(best[m], cap[sub])
        self.best = best

        # Hearth readiness parts that do not change
        crop = np.clip(w.capacity[0] / CROP_GOOD, 0, 1) ** 2
        season_t = np.clip((w.temp_warm - w.temp_cold) / SEASON_SPAN_C, 0, 1)
        month = np.maximum(w.rain_year / 12, 1e-6)
        season_r = np.clip(1 - w.rain_driest / month, 0, 1)
        self.hearth_land = crop * np.maximum(season_t, season_r)
        land = float(self.hearth_land.sum()) * self.hearth_area
        self.hearth_scarce = float(min(HEARTH_LAND_MAX, (HEARTH_LAND_REF / land) ** HEARTH_LAND_POWER)) if 0 < land < HEARTH_LAND_REF else 1.0

        # Edges
        src, dst, km = w.edge_src, w.edge_dst, np.maximum(w.edge_km, 1.0)
        travel = np.maximum(w.edge_travel, km)
        z = np.bincount(src, minlength=L).astype(float)
        sea = np.where(w.edge_sea, SEA_FACTOR, 1.0)
        self.src, self.dst, self.z = src, dst, np.maximum(z, 1)
        self.move_e = 4 * DIFFUSION_KM2 / (np.maximum(z[src], 1) * km * travel) * sea   # per year, per edge
        self.contact_e = CONTACT_KM_YEAR * self.spread_rate / travel * sea   # yearly chance per farming neighbour

        self.z_int = z.astype(np.int64)
        # how readily farming wears the land out: thin soil, the more so where it is dry
        raw = np.clip(1 - w.soil, 0, 1) * (0.4 + 0.6 * np.clip(1 - w.rain_year / SOIL_DRY_MM, 0, 1))
        self.fragile = np.clip((raw - FRAGILE_FROM) / (FRAGILE_TO - FRAGILE_FROM), 0, 1)
        self._inv_forage = np.divide(1.0, self.forage_k, out=np.zeros_like(self.forage_k), where=self.forage_k > 0)
        self._livable = (self.forage_k > 0).astype(float)
        self._cached = None

    # -----------------------------------------------------------------------------------------------------------
    def set_under(self, extra: np.ndarray | None, below: np.ndarray | None = None) -> None:
        """Support that halls below ground add (sim/mining.py), whatever way of life; None: none. `below`: the share of
        each people living there, who are settled whatever their way of life (for the places that grow up round them)."""
        self.under_k = extra
        self.below = below
        self.forage_k = self.forage_land if extra is None else self.forage_land + extra
        self._inv_forage = np.divide(1.0, self.forage_k, out=np.zeros_like(self.forage_k), where=self.forage_k > 0)
        self._livable = (self.forage_k > 0).astype(float)
        self._cached = None

    def found(self) -> list[tuple[int, np.ndarray]]:
        w, groups, placed = self.world, [], []
        region = self._region_km2()
        for s, spec in enumerate(self.scenario.species):
            gen = rng.generator(self.seed, "peoples.found", 0, s)
            good = np.flatnonzero(self.hab[s] >= FOUNDER_HABITAT)
            big = good[region[good] >= FOUNDER_REGION_KM2]
            if big.size:
                good = big                                 # no founding on small islands
            if good.size == 0:
                good = np.flatnonzero(self.hab[s] >= self.hab[s].max() * 0.5) if self.hab[s].max() > 0 else good
            if good.size == 0:
                continue                                   # nowhere to live: the species never appears
            taken = np.zeros(self.L, bool)
            for g in range(spec["founders"]):
                free = good[~taken[good]]
                if free.size == 0:
                    break
                if g == 0 and spec["homeland"] is not None:
                    la, lo = np.radians(spec["homeland"])
                    p = np.array([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)])
                    row = int(free[np.argmax(w.xyz[free] @ p)])
                else:
                    far = free
                    if placed:
                        d = self._km(free, np.array(placed))
                        apart = free[d >= FOUNDER_APART_KM]
                        far = apart if apart.size else free[d >= np.percentile(d, 75)]
                    row = int(far[gen.integers(far.size)])
                edges = np.arange(w.edge_start[row], w.edge_start[row + 1])
                near = self.dst[edges[~w.edge_sea[edges]]]
                near = near[(self.hab[s, near] >= FOUNDER_HABITAT * 0.5) & ~taken[near]]
                rows = np.unique(np.concatenate([[row], near])).astype(np.int64)
                people = float(gen.integers(FOUNDERS_MIN, FOUNDERS_MAX + 1))
                weight = self.hab[s, rows]
                self.pop[s, rows] = people * weight / weight.sum()
                taken[rows] = True
                placed.append(row)
                groups.append((s, rows))
        return groups

    def _region_km2(self) -> np.ndarray:
        """Dry land area of the landmass (cells joined by land edges) each row belongs to."""
        w, L = self.world, self.L
        land = ~w.edge_sea
        a, b = w.edge_src[land], w.edge_dst[land]
        label = np.arange(L)
        while True:
            low = label.copy()
            np.minimum.at(low, a, label[b])
            low = low[low]                                 # pointer jumping
            if np.array_equal(low, label):
                break
            label = low
        return np.bincount(label, w.area_km2, minlength=L)[label]

    def _km(self, rows: np.ndarray, others: np.ndarray) -> np.ndarray:
        """Distance from each of rows to the nearest of others."""
        dot = self.world.xyz[rows] @ self.world.xyz[others].T
        return EARTH_KM * np.arccos(np.clip(dot.max(1), -1, 1))

    # -----------------------------------------------------------------------------------------------------------
    def _ripe(self, year: int) -> np.ndarray:
        """(L,) share of world.capacity farming has learned to realise, by the years since it came."""
        since = self.farmed_since
        t = np.where(since >= 0, np.maximum(year - since, 0), 0).astype(float)
        return REALISED_START + (REALISED_MAX - REALISED_START) * (1 - np.exp(-t / REALISED_YEARS))

    def _realised(self, year: int) -> np.ndarray:
        """(L,) share of world.capacity realised: what farming has learned, times what the soil still gives."""
        return self._ripe(year) * self.soil

    def _wear(self, year: int) -> None:
        """Every TECH_EVERY years, before the support is refreshed: heavy farming, generation after generation,
        wears fragile land (thin, dry soil) out; land left or lightly farmed recovers. soil heads for
        1 - SOIL_DEPTH x fragility x wear, wear = (use - SOIL_FROM) / (1 - SOIL_FROM) in 0..1, use = farmers over
        what the land feeds now (so a crowded field keeps wearing until people leave or die back), over
        SOIL_WEAR_YEARS going down and SOIL_REST_YEARS coming back."""
        if SOIL_DEPTH <= 0:
            return
        farmers = (self.pop * self.farming).sum(0)
        full = (self.hab * self.best[self.tech.astype(np.intp), np.arange(self.L)[None, :]]).max(0) * self._realised(year)
        use = np.divide(farmers, full, out=np.zeros(self.L), where=full > 0)
        wear = np.clip((use - SOIL_FROM) / (1 - SOIL_FROM), 0, 1)
        target = 1 - SOIL_DEPTH * self.fragile * wear
        rate = np.where(self.soil > target, -np.expm1(-TECH_EVERY / SOIL_WEAR_YEARS),
                        -np.expm1(-TECH_EVERY / SOIL_REST_YEARS))
        self.soil += rate * (target - self.soil)

    def _farm_k(self, year: int) -> np.ndarray:
        """(S, L) persons the cell would support if all of species s farmed it."""
        best = self.best[self.tech.astype(np.intp), np.arange(self.L)[None, :]]
        farm = self.hab * best * self._realised(year)[None, :]
        return farm if self.under_k is None else farm + self.under_k

    def _refresh(self, year: int) -> None:
        """Farming support and its gain over gathering, as of `year` (a multiple of TECH_EVERY). A pure function
        of tech, farmed_since and that year, kept current by _recache when tech changes, so a resumed run
        computes the same values."""
        self._real = self._realised(year)
        farm = self._farm_k(year)
        both = farm + self.forage_k
        self._farm_k_c = farm
        self._gain = np.divide(farm - self.forage_k, both, out=np.full_like(both, -1.0), where=both > 0)
        self._inv_farm = np.divide(1.0, farm, out=np.zeros_like(farm), where=farm > 0)
        self._cached = year

    def _recache(self, where: np.ndarray) -> None:
        s, l = np.nonzero(where)
        farm = self.hab[s, l] * self.best[self.tech[s, l].astype(np.intp), l] * self._real[l]
        if self.under_k is not None:
            farm = farm + self.under_k[s, l]
        forage = self.forage_k[s, l]
        both = farm + forage
        self._farm_k_c[s, l] = farm
        self._gain[s, l] = np.divide(farm - forage, both, out=np.full_like(both, -1.0), where=both > 0)
        self._inv_farm[s, l] = np.divide(1.0, farm, out=np.zeros_like(farm), where=farm > 0)

    def capacity(self, conditions: Conditions | None = None) -> np.ndarray:
        """(S, L) persons each species' cell could support now as it lives (farming share, techniques); with
        conditions, under that year's factors."""
        f = self.farming.astype(float)
        farm, forage = self._farm_k(self.year), self.forage_k
        if conditions is not None:
            farm = farm * conditions.farm_factor * conditions.species_factor
            forage = forage * conditions.wild_factor * conditions.species_factor
        return forage * (1 - f) + farm * f

    def _edges_of(self, rows: np.ndarray) -> np.ndarray:
        """Indices of all edges leaving the given rows (CSR)."""
        start, count = self.world.edge_start[rows], self.z_int[rows]
        total = int(count.sum())
        if total == 0:
            return np.empty(0, np.int64)
        shift = np.repeat(start - (np.cumsum(count) - count), count)
        return np.arange(total) + shift

    def step(self, year: int, comm: np.ndarray, conditions: Conditions | None = None) -> None:
        """One year: deaths from conditions, growth, farming, migration, die-out, hearths and techniques.
        conditions (sim/conditions.py) is read, never changed; None or usual conditions change nothing."""
        S, L = self.S, self.L
        if year % TECH_EVERY == 0:
            self._wear(year)
            self._cached = None
        if self._cached != year - year % TECH_EVERY:
            self._refresh(year - year % TECH_EVERY)
        if conditions is not None and _usual(conditions, S, L):
            conditions = None
        pop = self.pop
        f = self.farming.astype(np.float64)
        farming_any = bool(f.any())
        self.last_killed = np.zeros((S, L))
        self.last_starved = np.zeros((S, L))
        self.last_unborn = np.zeros((S, L))

        # Support this year
        if conditions is None:
            farm_k, forage_k, gain = self._farm_k_c, self.forage_k, self._gain
            inv_farm, inv_forage = self._inv_farm, self._inv_forage
        else:
            standing = 1.0 if conditions.standing is None else conditions.standing
            farm_k = self._farm_k_c * standing * conditions.farm_factor * conditions.species_factor
            wild = 1.0 if conditions.standing_forage is None else conditions.standing_forage
            forage_k = self.forage_k * standing * wild * conditions.wild_factor * conditions.species_factor
            both = farm_k + forage_k
            gain = np.divide(farm_k - forage_k, both, out=np.full_like(both, -1.0), where=both > 0)
            inv_farm = np.divide(1.0, farm_k, out=np.zeros_like(farm_k), where=farm_k > 0)
            inv_forage = np.divide(1.0, forage_k, out=np.zeros_like(forage_k), where=forage_k > 0)
            death = np.clip(conditions.death, 0, 1)
            if conditions.species_death is not None:
                death = 1 - (1 - death) * (1 - np.clip(conditions.species_death, 0, 1))
            self.last_killed = pop * death
            pop -= self.last_killed                                       # farming share is unchanged

        # Crowding, from the people at the start of the year: each species fills a share of the land it could
        # use; other species' shares crowd it partly.
        share, crowd = self._crowd(pop, f, farm_k, forage_k, farming_any)
        other = crowd - share
        room_g = np.clip(1 - pop * inv_forage - other, 0, 1) * self._livable
        room_f = np.clip(1 - pop * inv_farm - other, 0, 1) * self._livable if farming_any else None
        push = DRIFT + np.minimum(crowd, 1) + PUSH * np.maximum(crowd - 1, 0)   # the fuller, the more leave

        # Growth; in a hard year also famine, and flight from it (below, in migration)
        if conditions is None:
            pop *= np.exp(self._rate(crowd))
        else:
            push = push + self._hard_year(pop, f, crowd, conditions, farming_any)

        if farming_any:
            f = self._farming(year, pop, f, gain)
        new_pop, new_farmers, sender = self._migrate(year, pop, f, farming_any, push, room_g, room_f)

        # Die-out, farming share, communities
        dead = new_pop < EXTINCT_POP
        new_pop[dead] = 0.0
        if farming_any:
            np.clip(new_farmers, 0.0, new_pop, out=new_farmers)
            new_farmers[new_farmers < FARMER_FLOOR] = 0.0               # a stray farmer or two goes back to gathering
            self.farming[...] = np.divide(new_farmers, new_pop, out=np.zeros_like(new_pop), where=new_pop > 0)
        lost = dead & (self.tech > 0)
        if lost.any():
            self.tech[lost] = 0
            self._recache(lost)
        self.last_settled = {}
        for s, (rows, senders) in sender.items():                          # new cells: biggest sender's community
            ok = new_pop[s, rows] > 0
            comm[s, rows[ok]] = comm[s, senders[ok]]
            self.last_settled[s] = (rows[ok], senders[ok])
        comm[dead] = -1
        self.pop[...] = new_pop

        if year % TECH_EVERY == 0:
            self._hearths(year, crowd)
            if farming_any:
                self._techniques(year)
        if farming_any or self.hearths:
            reached = (self._established() & (self.farming >= FARMED_AT)).any(0) & (self.farmed_since < 0)
            self.farmed_since[reached] = year
        self.year = year

    def _hard_year(self, pop, f, crowd, c: Conditions, farming_any: bool) -> np.ndarray:
        """Growth under conditions, in place on pop, with famine: where this year's harvest or game falls short
        of the usual, a share of the people living by it dies whether or not the cell is full (nobody lives off
        an unused average in a bad year): FAMINE_DEATH * shortfall ** FAMINE_POWER, so mild cuts stay mild.
        Fills last_starved (real deaths beyond a usual year) and last_unborn (births that did not happen).
        Returns the extra urge to leave, FAMINE_FLIGHT * shortfall."""
        short_farm = np.clip(1 - c.farm_factor * c.species_factor, 0, 1)
        short_wild = np.clip(1 - c.wild_factor * c.species_factor, 0, 1)
        short = short_wild + (short_farm - short_wild) * f
        famine = FAMINE_DEATH * (short_wild ** FAMINE_POWER + (short_farm ** FAMINE_POWER - short_wild ** FAMINE_POWER) * f)
        standing = 1.0 if c.standing is None else c.standing
        wild = 1.0 if c.standing_forage is None else c.standing_forage
        usual = self._rate(self._crowd(pop, f, self._farm_k_c * standing, self.forage_k * standing * wild, farming_any)[1])
        rate = self._rate(crowd)
        # The shortfall kills through famine alone, full cell or not; deaths from crowding are those of a usual
        # year. Births follow this year's food.
        usual_dying = -np.expm1(np.minimum(usual, 0))
        dying = np.maximum(famine, usual_dying)
        survivors = pop * (1 - dying)
        self.last_starved = pop * (dying - usual_dying)
        self.last_unborn = np.maximum(
            pop * np.expm1(np.maximum(usual, 0)) - survivors * np.expm1(np.maximum(rate, 0)), 0.0)
        pop[...] = survivors * np.exp(np.maximum(rate, 0))
        return FAMINE_FLIGHT * short

    def _rate(self, crowd: np.ndarray) -> np.ndarray:
        """Yearly growth exponent: logistic below full; above it, want kills at a pace no species escapes."""
        return np.where(crowd <= 1, self.growth[:, None] * (1 - crowd), -STARVE_RATE * (crowd - 1))

    def _crowd(self, pop, f, farm_k, forage_k, farming_any):
        """(own share of the land, crowding = own share + COMPETITION * other species' shares), both (S, L)."""
        k = forage_k + (farm_k - forage_k) * f if farming_any else forage_k
        share = np.divide(pop, k, out=(pop > 0) * CROWD_MAX, where=k > 0)
        np.minimum(share, CROWD_MAX, out=share)
        return share, (share + COMPETITION * (share.sum(0) - share) if self.S > 1 else share.copy())

    def _established(self, pop=None, f=None) -> np.ndarray:
        """(S, L) where a species has a real farming group: MIN_FARMERS or more."""
        pop = self.pop if pop is None else pop
        f = self.farming if f is None else f
        return pop * f >= MIN_FARMERS

    def _farming(self, year: int, pop: np.ndarray, f: np.ndarray, gain: np.ndarray) -> np.ndarray:
        """Local conversion where a real farming group exists (abandonment wherever farming does not pay), and
        conversion of new cells by contact with farming neighbours: a keyed chance per year, so the front moves
        in whole groups and its speed scales with spread_rate."""
        S, L = self.S, self.L
        lean = self.leaning[:, None]
        est = self._established(pop, f)
        grow = np.where(gain > 0, est, f > 0)
        rows = np.flatnonzero(grow.any(0))
        if rows.size:
            fc, gc = f[:, rows], gain[:, rows]
            fc = fc + ADOPT_RATE * lean * fc * (1 - fc) * gc * grow[:, rows]
            f[:, rows] = np.clip(fc, 0, 1)

        if self.spread_rate <= 0 or not est.any():
            return f
        strength = est.astype(np.float64)
        best = strength.max(0)
        e = self._edges_of(np.flatnonzero(best > 0))
        src, dst, ce = self.src[e], self.dst[e], self.contact_e[e]
        if self.seafaring is not None:                           # straits nobody at either end can cross
            reach = np.maximum(self.seafaring.row_level(pop), 0)
            ce = ce * (self.world.sea_need[e] <= np.maximum(reach[src], reach[dst]))
        hazard = np.empty((S, L))
        for s in range(S):
            hazard[s] = np.bincount(dst, ce * (strength[s, src] * (1 - ACROSS_SPECIES) + ACROSS_SPECIES * best[src]),
                                    minlength=L)
        # farmers of another species in the same cell teach as a neighbour at no distance would, at most once a
        # century or so
        hazard += ACROSS_SPECIES * CONTACT_KM_YEAR * self.spread_rate / 100.0 * (best[None, :] - strength).clip(0)
        hazard *= lean * np.maximum(gain, 0) * (pop > 0) * ~est
        cand = np.flatnonzero(hazard.ravel() > 0)
        if cand.size:
            hit = cand[rng.uniform(self.seed, "peoples.contact", year, cand) < hazard.ravel()[cand]]
            hs, hl = np.divmod(hit, L)
            people = pop[hs, hl]
            farmers = np.maximum(pop[hs, hl] * f[hs, hl], np.minimum(people, np.maximum(MIN_FARMERS, SEED_SHARE * people)))
            f[hs, hl] = farmers / people
        return f

    def _migrate(self, year, pop, f, farming_any, push, room_g, room_f):
        """Gatherers and farmers each move toward the room their way of life finds. Returns the new people,
        the new farmers (None without farming) and, per species, (newly settled rows, their biggest sender)."""
        S, L, E = self.S, self.L, self.src.size
        farmers = pop * f if farming_any else None
        new_pop = pop.copy()
        new_farmers = farmers.copy() if farming_any else None
        sender = {}
        for s in range(S):
            e = self._edges_of(np.flatnonzero(pop[s] > 0))
            if e.size == 0:
                continue
            src, dst = self.src[e], self.dst[e]
            base = self.move_e[e] * (self.movement[s] * push[s, src])
            if self.seafaring is not None:                       # only the water they can cross
                base = base * (self.seafaring.level[s, src] >= self.world.sea_need[e])
            rg = base * room_g[s, dst]
            if farming_any:
                rf = base * FARMER_MOBILITY * room_f[s, dst]
                rate = rg + (rf - rg) * f[s, src]
            else:
                rate = rg
            out = np.bincount(src, rate, minlength=L)
            over = out > MAX_OUT
            if over.any():
                scale = np.where(over, MAX_OUT / np.where(over, out, 1.0), 1.0)[src]
                rate *= scale
                if farming_any:
                    rf *= scale
            flow = pop[s, src] * rate
            flow_f = farmers[s, src] * rf if farming_any else None
            empty = pop[s, dst] == 0
            small = np.flatnonzero(empty & (flow < SETTLE_MIN) & (flow > 0))
            if small.size:
                # a trickle cannot settle empty land: now and then a whole party goes instead (same mean)
                party = np.minimum(SETTLE_MIN, pop[s, src[small]] * MAX_OUT / self.z[src[small]])
                draw = rng.uniform(self.seed, "peoples.settle", year, e[small] + s * E)
                times = np.where(draw * SETTLE_MIN < flow[small], party / flow[small], 0.0)
                flow[small] *= times
                if farming_any:
                    flow_f[small] *= times
            new_pop[s] += np.bincount(dst, flow, minlength=L) - np.bincount(src, flow, minlength=L)
            if farming_any:
                new_farmers[s] += np.bincount(dst, flow_f, minlength=L) - np.bincount(src, flow_f, minlength=L)
            es = np.flatnonzero(empty & (flow > 0))
            if es.size:
                es = es[np.lexsort((src[es], -flow[es], dst[es]))]     # per new cell: biggest sender first
                first = np.ones(es.size, bool)
                first[1:] = dst[es][1:] != dst[es][:-1]
                sender[s] = (dst[es][first], src[es][first])
        np.maximum(new_pop, 0.0, out=new_pop)
        return new_pop, new_farmers, sender

    # -----------------------------------------------------------------------------------------------------------
    def _hearths(self, year: int, crowd: np.ndarray) -> None:
        if self.hearth_rate <= 0:
            return
        S, L = self.S, self.L
        near = self._established().any(0)
        if near.any():
            near = near | (np.bincount(self.dst, near[self.src].astype(float), minlength=L) > 0)
        dens = np.clip(self.pop / np.maximum(self.world.area_km2 * FORAGE_MAX, 1e-9), 0, 1)
        ready = np.clip(crowd, 0, 1) ** 2 * dens * self.hearth_land[None, :] * (self.pop > 0) * ~near[None, :]
        hazard = HEARTH_HAZARD * self.hearth_rate * self.hearth_area * self.hearth_scarce * self.leaning[:, None] * ready * TECH_EVERY
        cand = np.flatnonzero(hazard.ravel() > 0)
        if cand.size == 0:
            return
        hit = cand[rng.uniform(self.seed, "peoples.hearth", year, cand) < hazard.ravel()[cand]]
        done = set()
        for i in hit:                                      # sorted by species, then row
            s, row = divmod(int(i), L)
            if row in done:
                continue
            done.add(row)
            people = self.pop[s, row]
            self.farming[s, row] = min(people, max(MIN_FARMERS, HEARTH_SHARE * people)) / people
            self.hearths.append({"year": int(year), "row": row, "species": s})

    def _techniques(self, year: int) -> None:
        """Only cells with farmers can invent or adopt; work on those columns alone."""
        S, L = self.S, self.L
        farmer_all = (self.farming >= TECH_FARMERS) & self._established()
        cols = np.flatnonzero(farmer_all.any(0))
        if cols.size == 0:
            return
        n = cols.size
        farmer = farmer_all[:, cols]
        tech = self.tech[:, cols].astype(np.intp)
        base = self.best[tech, cols[None, :]]
        since = self.farmed_since[cols]
        old = (since >= 0) & (year - since >= TECH_MIN_YEARS)
        # edges into these cells, from farming neighbours (edges run both ways)
        e = self._edges_of(cols)
        into = np.repeat(np.arange(n), self.z_int[cols])          # position in cols of each edge's cell
        nb = self.dst[e]
        keep = farmer_all[:, nb].any(0)
        into, nb = into[keep], nb[keep]
        z = self.z[cols]
        ids = np.arange(S)[:, None] * L + cols[None, :]
        for b in range(TECHNIQUES):
            bit = 1 << b
            lacks = (tech & bit) == 0
            up = self.best[tech | bit, cols[None, :]]
            pays = np.clip((np.divide(up, base, out=np.ones_like(up), where=base > 0) - 1) / TECH_PAYS, 0, 1)
            want = lacks & farmer & (pays > 0)
            if not want.any():
                continue
            p = TECH_INVENT * self.leaning[:, None] * pays * old[None, :]
            knows_all = farmer_all & ((self.tech & bit) > 0)
            if knows_all.any():
                known_any = knows_all.any(0)
                local = ACROSS_SPECIES * known_any[cols]          # another species in the cell knows it
                for s in range(S):
                    k = knows_all[s, nb] * (1 - ACROSS_SPECIES) + ACROSS_SPECIES * known_any[nb]
                    share = np.bincount(into, k, minlength=n) / z
                    p[s] += TECH_SPREAD * self.spread_rate * self.leaning[s] * np.maximum(share, local) * pays[s]
            p = np.clip(p * TECH_EVERY, 0, 1) * want
            hit = np.flatnonzero(p.ravel() > 0)
            if hit.size == 0:
                continue
            cand = ids.ravel()[hit]
            draw = rng.uniform(self.seed, "peoples.tech", year, cand * TECHNIQUES + b)
            got = cand[draw < p.ravel()[hit]]
            if got.size:
                gs, gl = np.divmod(got, L)
                self.tech[gs, gl] |= np.uint8(bit)
                changed = np.zeros((S, L), bool)
                changed[gs, gl] = True
                self._recache(changed)

    def move_party(self, s: int, src: int, dst: int, people: float) -> None:
        """A party of species s goes from row src to row dst (a voyage), taking its share of the farmers and the
        techniques it knows. People are moved, never made or lost. (The caller gives the community.)"""
        people = float(min(people, self.pop[s, src]))
        if people <= 0:
            return
        f_src = float(self.farming[s, src])
        farmers = self.pop[s, dst] * float(self.farming[s, dst]) + people * f_src
        self.pop[s, src] -= people
        self.pop[s, dst] += people
        self.farming[s, dst] = farmers / self.pop[s, dst]
        if self.looks is not None:
            self.looks.moved(s, src, dst, people / self.pop[s, dst])
        if f_src > 0 and (self.tech[s, src] & ~self.tech[s, dst]):
            self.tech[s, dst] |= self.tech[s, src]
            if self._cached is not None:
                changed = np.zeros((self.S, self.L), bool)
                changed[s, dst] = True
                self._recache(changed)

    # -----------------------------------------------------------------------------------------------------------
    def state(self) -> dict:
        return {"pop": self.pop.copy(), "farming": self.farming.copy(), "tech": self.tech.copy(),
                "farmed_since": self.farmed_since.copy(), "soil": self.soil.copy(),
                "hearths": [dict(h) for h in self.hearths],
                "year": int(self.year)}

    def load(self, state: dict) -> None:
        self.pop = np.array(state["pop"], np.float64)
        self.farming = np.array(state["farming"], np.float32)
        self.tech = np.array(state["tech"], np.uint8)
        self.farmed_since = np.array(state["farmed_since"], np.int32)
        self.soil = np.array(state["soil"], np.float64) if "soil" in state else np.ones(self.L)
        self.hearths = [dict(h) for h in state["hearths"]]
        self.year = int(state["year"])
        self._cached = None
