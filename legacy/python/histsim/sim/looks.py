"""What people look like: average looks of each species in each place, shaped by ancestry and climate.

- Founding groups start suited to their homeland, with marks of their own that climate says nothing about.
- Looks travel with people who settle new land or sail to it, and blend where neighbours meet and mix.
- They drift, very slowly, towards what the local climate favours (ADAPT: generations to close about two thirds of
  the gap), so a people lately moved still look mostly like their forebears.

Looks are recorded beside the history and read by portraits only. Nothing in the simulation depends on them, and
nothing here draws on the chance any other part uses, so histories are the same with or without them. Looks say
nothing about anyone's character or abilities, and a language's founding sound says nothing about looks.

The links to climate are broad tendencies, unequally supported (docs/reference/characters-design.md has the sources): skin tone
to sunlight (strongly), nose shape to warmth and moisture (some local adaptation), hair curl to sun (an experiment on
how well it shades the head), body build to heat (disputed). Everything else is left to ancestry. The numbers here are
our own choices, shaped to those tendencies, not fitted to measurements.

Latitude counts as well as climate. Sunlight comes mostly from latitude, so skin grades from the equator to the poles,
and pales towards its latitude's value faster the further from the equator. Fair hair and light eyes spread only at high
latitudes, north or south, and more the higher; cool, moist weather there strengthens it.

Northern lands work faster. Where sunlight is weak, pale skin is selected much more strongly, more so among farmers, and
fair hair, light eyes and less curl spread too. Ancient
genomes show pale colouring spreading in Europe within the last several thousand years; why hair and eyes went with it
is not settled. The speed here is far quicker than that, on purpose: peoples reach the far north late in a history of
a few thousand years, and are meant to look at home there within some centuries.

Climate is not the whole story, so that every species stays various:
- Lineages differ. Each founding group has a leaning of its own, deeper or paler skin and darker or lighter hair and
  eyes than its climate alone would bring, spread out among a species' founding groups; each settling of new land shifts
  it a little (a few founders carry only part of their people's variety). Selection moves a people towards the climate's
  value as bent by that leaning.
- Diet matters. Peoples who live by fishing and hunting on cold or sunless coasts and in the arctic, and do not farm,
  get their vitamin D from food: pale skin gains little on them, and they stay deeper, as the Inuit have.
- Individuals of one place differ widely.
"""

from __future__ import annotations

import numpy as np

from ..scenario import HUES
from . import rng

# every feature runs from 0 to 1
FEATURES = ("skin",      # light … deep
            "build",     # stocky … long-limbed
            "nose",      # narrow … broad
            "curl",      # straight … tightly coiled
            "fair",      # dark hair … pale
            "red",       # none … red
            "eyes",      # dark … pale
            "fold",      # open upper eyelid … covering fold
            "lips",      # thin … full
            "face",      # long … broad
            "bridge",    # low nose bridge … high
            "line_skin", # a lineage's own leaning: paler … deeper than its climate brings (not seen, only inherited)
            "line_hair") # the same for hair and eyes: darker … lighter
INDEX = {name: i for i, name in enumerate(FEATURES)}
N = len(FEATURES)
ADAPT = {"skin": 200.0, "build": 300.0, "nose": 300.0, "curl": 350.0}   # generations; features not here do not adapt
# how much individuals of one place differ (standard deviation): more within a people than between neighbours
SPREAD = np.array([0.13, 0.17, 0.15, 0.14, 0.24, 0.14, 0.24, 0.18, 0.16, 0.18, 0.17, 0.0, 0.0])
EVERY = 25                  # years between mixing and drift
GENE_FLOW = 0.08            # share of a place's looks taken from its neighbours each time
DRIFT = 0.004               # chance wander of a place's averages each time
GENERATION_SHARE = 0.45     # of a lifespan
SELECT_PALE = 80.0          # how much faster pale skin spreads where the sun is weakest
FARMER = 0.4                # share of that selection felt by those who do not farm; farmers feel 1 + FARMER
NORTHERN = {"fair": (0.28, 0.66, 8.0), "eyes": (0.36, 0.68, 8.0)}   # what spreads at northern latitudes: towards the first
                                                            # value at 38 degrees and the second past 55, in so many generations
DRY_NORTH = 0.35            # how strongly that is felt at those latitudes where the land is not cool and moist
BEND = 0.12                 # how much paler than in step with the sunlight the middle latitudes favour
SELECT_BELOW = 30.0         # how much faster skin pales among those living wholly below ground
SELECT_LATITUDE = 7.0       # how much faster skin pales towards its latitude's value away from the equator
CURL_NORTH = 16.0           # how much faster hair straightens there
PALEST = 0.13               # what the weakest sun favours: pale, with room for paler and deeper lineages about it
LEAN_SKIN = 0.56            # how far apart in skin the palest and deepest lineages settle in one climate
LEAN_HAIR = 0.85            # the same for fair hair far north or south (eyes: three quarters of it; nearer 38 degrees, less)
FOUNDER = 0.10              # how much a lineage's leaning shifts when a few of its people settle new land
DIET_DEEP = 0.36            # how much deeper skin stays, where the sun is weakest, among those fed from sea and hunt
DIET_SLOWS = 0.92           # and how much of the selection for pale skin they are spared
DIET_HASTE = 25.0           # how much faster than usual skin settles deeper among them
ARCTIC = -2.0               # colder than this (yearly mean), those who do not farm live by the hunt


def sunlight(world) -> np.ndarray:
    """(L,) the strength of sunlight at each row, about 1 on a clear tropical lowland."""
    lat = np.radians(world.lat)
    cloud = np.clip(world.rain_year / 3000, 0, 1)
    return np.cos(lat) ** 2.5 * (1 + 0.08 * np.clip(world.elevation_m, 0, 5000) / 1000) * (1 - 0.22 * cloud)


def northern(world) -> tuple[np.ndarray, np.ndarray]:
    """(weak, country), each (L,) from 0 to 1: how weak the sun is, and how strongly fair hair and light eyes spread.
    The second needs a high latitude (north or south), and is strongest in cool, moist land there, like central and
    northern Europe."""
    weak = np.clip((0.60 - sunlight(world)) / 0.28, 0, 1)
    moist = np.clip((world.rain_year - 250) / 350, 0, 1)
    cool = np.clip((17 - world.temp_year) / 6, 0, 1) * np.clip((world.temp_year + 12) / 8, 0, 1)
    reached = np.clip((np.abs(world.lat) - 36) / 8, 0, 1)
    return weak, reached * (DRY_NORTH + (1 - DRY_NORTH) * moist * cool)


def lineage_hair(name: str, leaning, lat):
    """How far a lineage's leaning moves what spreads: the full width only at high latitudes."""
    width = LEAN_HAIR * (1.0 if name == "fair" else 0.75) * (0.55 + 0.45 * np.clip((np.abs(lat) - 38) / 17, 0, 1))
    return (leaning - 0.5) * width


def favoured(world) -> np.ndarray:
    """(N, L) what each row's latitude and climate lean towards (0.5 where they say nothing)."""
    sun = sunlight(world)
    country = northern(world)[1]
    warm = np.clip((world.temp_year + 5) / 33, 0, 1)
    out = np.full((N, world.size), 0.5)
    step = np.clip((sun - 0.22) / 0.74, 0, 1)
    middle = np.sin(np.pi * np.clip((step - 0.15) / 0.8, 0, 1))                # nothing at either end
    out[INDEX["skin"]] = np.clip(step - BEND * middle, PALEST, 0.92)           # little pigment past about 46 degrees
    out[INDEX["build"]] = np.clip(0.1 + 0.8 * warm, 0, 1)
    out[INDEX["nose"]] = np.clip(0.1 + 0.55 * warm + 0.25 * np.clip(world.rain_year / 2000, 0, 1), 0, 1)
    out[INDEX["curl"]] = np.clip(0.65 * sun + 0.65 * warm - 0.35, 0.02, 0.98)
    high = np.clip((np.abs(world.lat) - 38) / 17, 0, 1)
    for name, (near, far, _) in NORTHERN.items():
        value = near + (far - near) * high
        out[INDEX[name]] = 0.5 + (value - 0.5) * (country > 0)       # (how strongly it is felt: `country`, in _mix)
    return out


class Looks:
    def __init__(self, world, scenario, seed: int):
        self.seed = int(seed)
        self.species = scenario.species
        self.pace = scenario.looks_pace
        self.S = len(self.species)
        self.reland(world)
        self.avg = np.zeros((self.S, N, world.size), np.float32)
        self.known = np.zeros((self.S, world.size), bool)
        self.hue = np.zeros((self.S, len(HUES), world.size), np.float32)     # how strongly each hue is carried
        self.mining = None                          # a Mining, set by the engine: who lives under the mountains

    def reland(self, world) -> None:
        self.world = world
        self.favoured = favoured(world).astype(np.float32)
        self.weak, self.country = northern(world)
        self.away = np.clip((np.abs(world.lat) - 15) / 20, 0, 1)
        self.hunting = np.maximum(np.asarray(world.coast, float), np.clip((ARCTIC + 2 - world.temp_year) / 4, 0, 1))
        land = ~world.edge_sea
        self.src, self.dst = world.edge_src[land], world.edge_dst[land]

    # ── founding and movement ──
    def found(self, groups: list[tuple[int, np.ndarray]]) -> None:
        species = np.array([s for s, _ in groups])
        leans = np.zeros((2, len(groups)))
        for s in range(self.S):                    # a species' founding groups lean apart, from one another
            mine_ = np.flatnonzero(species == s)
            gen = rng.generator(self.seed, "looks.lines", 0, s)
            for k in range(2):
                leans[k, mine_] = (gen.permutation(len(mine_)) + gen.uniform(0, 1, len(mine_))) / max(len(mine_), 1)
        for g, (s, rows) in enumerate(groups):
            gen = rng.generator(self.seed, "looks.found", 0, g)
            mine = gen.uniform(0.12, 0.88, N)                       # the group's own marks
            here = self.favoured[:, rows].mean(1)
            for name in ADAPT:                                       # already suited to the homeland
                mine[INDEX[name]] = np.clip(here[INDEX[name]] + gen.normal(0, 0.05), 0, 1)
            mine[INDEX["line_skin"]], mine[INDEX["line_hair"]] = leans[:, g]
            mine[INDEX["skin"]] = np.clip(mine[INDEX["skin"]] + (leans[0, g] - 0.5) * LEAN_SKIN, 0.03, 0.96)
            felt = float(self.country[rows].mean())
            for name in NORTHERN:
                value = float(here[INDEX[name]]) if felt == 0 else float(
                    self.favoured[INDEX[name], rows][self.country[rows] > 0].mean())
                target = value + lineage_hair(name, leans[1, g], float(np.abs(self.world.lat[rows]).mean()))
                mine[INDEX[name]] += felt * (np.clip(target, 0.05, 0.97) - mine[INDEX[name]])
            self.avg[s][:, rows] = mine[:, None].astype(np.float32)
            self.known[s, rows] = True
            self._roll_hue(g, s, rows)

    def _roll_hue(self, g: int, s: int, rows: np.ndarray) -> None:
        """A founding group of a species that has hues may carry one: a chance of its own, aside from all other looks."""
        spec = self.species[s]
        self.hue[s][:, rows] = 0.0
        if not spec.get("hues"):
            return
        gen = rng.generator(self.seed, "looks.hue", 0, g)
        if gen.random() >= spec.get("hue_chance", 0.4):
            return
        kind = HUES.index(spec["hues"][int(gen.integers(len(spec["hues"])))])
        self.hue[s][kind, rows] = np.float32(gen.uniform(0.6, 1.0))

    def moved(self, s: int, src: int, dst: int, share: float) -> None:
        """People went from one row to another and are now `share` of those there."""
        if not self.known[s, src]:
            return
        share = 1.0 if not self.known[s, dst] else float(np.clip(share, 0, 1))
        self.avg[s][:, dst] = (1 - share) * self.avg[s][:, dst] + share * self.avg[s][:, src]
        self.hue[s][:, dst] = (1 - share) * self.hue[s][:, dst] + share * self.hue[s][:, src]
        self.known[s, dst] = True

    def step(self, year: int, peoples) -> None:
        for s, (rows, senders) in peoples.last_settled.items():      # settlers bring their looks to new land
            if len(rows):
                self.avg[s][:, rows] = self.avg[s][:, senders]
                self.hue[s][:, rows] = self.hue[s][:, senders]
                self.known[s, rows] = self.known[s, senders]
                shift = rng.generator(self.seed, "looks.settle", year, s).normal(0, FOUNDER, (2, len(rows)))
                for k, name in enumerate(("line_skin", "line_hair")):
                    i = INDEX[name]
                    self.avg[s][i, rows] = np.clip(self.avg[s][i, rows] + shift[k] * self.known[s, rows], 0, 1)
        if year % EVERY == 0:
            for s in range(self.S):
                self._mix(year, s, peoples.pop[s], peoples.farming[s])

    def _mix(self, year: int, s: int, pop: np.ndarray, farming: np.ndarray) -> None:
        L = self.world.size
        lived = pop > 0
        self.known[s] &= lived
        self.avg[s][:, ~lived] = 0.0
        self.hue[s][:, ~lived] = 0.0
        have = self.known[s]
        a = self.avg[s].astype(np.float64)
        weight = np.where(have, pop, 0.0)
        edge = have[self.src] & have[self.dst]
        src, dst = self.src[edge], self.dst[edge]
        total = np.bincount(src, weights=weight[dst], minlength=L)
        near = np.stack([np.bincount(src, weights=weight[dst] * a[k, dst], minlength=L) for k in range(N)])
        near = np.divide(near, total, out=a.copy(), where=total > 0)
        a += GENE_FLOW * (near - a)
        h = self.hue[s].astype(np.float64)
        if h.any():                                  # hues pass between neighbours like the rest, and do not adapt
            mixed = np.stack([np.bincount(src, weights=weight[dst] * h[k, dst], minlength=L) for k in range(len(HUES))])
            mixed = np.divide(mixed, total, out=h.copy(), where=total > 0)
            self.hue[s] = (h + GENE_FLOW * (mixed - h)) * lived
        generations = self.pace * EVERY / (GENERATION_SHARE * self.species[s]["lifespan"])
        farmed = np.clip(farming, 0, 1)
        farmers = FARMER + farmed
        fed = self.hunting * (1 - farmed)            # how far people here live by sea and hunt
        leaning = a[INDEX["line_skin"]] - 0.5
        for name, slow in ADAPT.items():
            k = INDEX[name]
            target, haste = self.favoured[k], 1.0
            if name == "skin":                       # weak sun selects for pale skin far harder than strong sun for deep
                target = np.clip(target + leaning * LEAN_SKIN + DIET_DEEP * self.weak * fed, 0.03, 0.96)
                paling = (SELECT_PALE * self.weak + SELECT_LATITUDE * self.away) * farmers * (1 - DIET_SLOWS * fed)
                haste = 1.0 + np.where(target < a[k], paling, DIET_HASTE * self.weak * fed)
                if self.mining is not None:              # below ground there is no sun at all
                    below = self.mining.under[s]
                    target = target * (1 - below) + PALEST * below
                    haste = haste + SELECT_BELOW * below
            elif name == "curl":
                haste = 1.0 + CURL_NORTH * self.country
            a[k] += (1 - np.exp(-generations * haste / slow)) * (target - a[k])
        for name, (_, _, slow) in NORTHERN.items():
            k = INDEX[name]
            target = np.clip(self.favoured[k] + lineage_hair(name, a[INDEX["line_hair"]], self.world.lat), 0.05, 0.97)
            a[k] += self.country * (1 - DIET_SLOWS * fed) * (1 - np.exp(-generations * farmers / slow)) * (target - a[k])
        a += DRIFT * rng.generator(self.seed, "looks.drift", year, s).standard_normal(a.shape)
        a = np.clip(a, 0, 1)
        new = lived & ~have                      # people with no looks yet (none should be): the species' average
        if new.any():
            a[:, new] = (a[:, have].mean(1) if have.any() else self.favoured[:, new].mean(1))[:, None]
        a[:, ~lived] = 0.0
        self.avg[s] = a
        self.known[s] = lived

    # ── people ──
    def of(self, s: int, row: int) -> np.ndarray:
        """The average looks of a species' people at a row (what the climate favours where none are recorded)."""
        return self.avg[s][:, row].astype(np.float64) if self.known[s, row] else self.favoured[:, row].astype(np.float64)

    def person(self, s: int, row: int, key: int, parents: list | None = None) -> np.ndarray:
        """One person's looks: from their parents if given (two feature arrays or one), else from the people of their
        home, with the wide difference there is between individuals."""
        gen = rng.generator(self.seed, "looks.person", s, int(key))
        base = self.of(s, row) if not parents else np.mean(parents, axis=0)
        spread = SPREAD * (0.6 if parents else 1.0)
        return np.clip(base + gen.standard_normal(N) * spread, 0, 1)

    def hue_of(self, s: int, row: int, key: int) -> tuple[str, float] | None:
        """One person's skin hue and how strong it is, or None."""
        base = self.hue[s][:, row].astype(np.float64) if self.known[s, row] else np.zeros(len(HUES))
        total = float(base.sum())
        if total < 0.05:
            return None
        gen = rng.generator(self.seed, "looks.hue.person", s, int(key))
        kind = int(gen.choice(len(HUES), p=base / total))
        strength = float(np.clip(total + gen.normal(0, 0.12), 0, 1))
        return (HUES[kind], strength) if strength >= 0.12 else None

    # ── saving ──
    def state(self) -> dict:
        return {"avg": self.avg.copy(), "known": self.known.copy(), "hue": self.hue.copy()}

    def load(self, state: dict) -> None:
        self.avg = np.array(state["avg"], np.float32)
        self.known = np.array(state["known"], bool)
        self.hue = np.array(state["hue"], np.float32)
