"""Magic: a field over the land, and the strain its use builds up.

Contract: docs/archive/m2-design.md. In brief, per land row l:

- strength[l] in 0..1, the field. Its sources are plate boundaries (the bundle's `boundary` classes, arcs and
  trenches strongest), hotspots (manifest), volcanoes and a few rock types; they glow outward over the land's
  edges, and the scenario's `abundance` sets how far and how low the threshold is. Wild surges leave scars that
  raise or lower it for good.
- strain[l] in 0..1, built by use (people x magic_affinity x field, per km2, shared a little with neighbours),
  scaled by `cost`, decaying by itself. Strain and `volatility` make wild surges and curse winters likelier
  (risk()); a surge releases the strain around it.
- species_factor() (S, L): what magic adds to the support of each species, by its magic_affinity, scaled by the
  scenario's `strength` dial; strain dulls it. All ones when magic is off.

Magic off (`magic.enabled = false`): step does nothing, strain stays 0 and species_factor is all ones, so peoples
and tongues run exactly as without magic. The field is still worked out (the viewer may show it, and a surge the
user forces still scars it).
"""

from __future__ import annotations

import numpy as np

from .world import World

# ---------------------------------------------------------------------------------------------------------------
# Tunable constants, all in one place.
# ---------------------------------------------------------------------------------------------------------------
# The field
BOUNDARY_FIELD = {"ridge": 0.5, "transform": 0.4, "trench": 0.7, "arc": 0.9, "collision": 0.6}   # by legend name
ROCK_FIELD = {"basalt": 0.35, "andesite": 0.4, "ophiolite": 0.6, "greenstone": 0.5}             # by legend name
VOLCANO_FIELD = 0.9          # times the bundle's volcanic activity
HOTSPOT_KM = 500.0           # a hotspot's field falls to 1/e this far away
GLOW_KM_MIN = 150.0          # how far the field reaches beyond its sources, at abundance 0 ...
GLOW_KM_MAX = 800.0          # ... and at abundance 1
GLOW_PASSES = 80             # most passes of the spreading
THRESHOLD_MIN = 0.05         # field below this share (after glowing) counts as none, at abundance 1 ...
THRESHOLD_MAX = 0.50         # ... and at abundance 0
# Strain
EVERY = 5                    # years between strain updates
USE_REF = 0.5                # magic users (persons x affinity x field) per km2 that build strain at the base rate
BUILD = 0.01                 # per year, strain built at USE_REF and cost 0.5, on unstrained land
DECAY = 0.02                 # per year, strain fading by itself
NEIGHBOUR_SHARE = 0.5        # share of a row's use that counts the neighbours' use instead (strain is regional)
# Effects
BONUS = 0.3                  # most extra support, at strength dial 0.5, affinity 1, full field, no strain
STRAIN_DULLS = 0.6           # full strain takes this share of the bonus away
RISK_BACKGROUND = 0.004      # risk of an unstrained field, against 1 for a fully strained one
SCAR_KM = 1.5                # a surge's scar reaches this many times its radius

EARTH_KM = 6371.0


class Magic:
    def __init__(self, world: World, scenario, seed: int):
        self.world, self.seed = world, int(seed)
        dials = scenario.magic
        self.enabled = bool(dials["enabled"])
        self.abundance, self.power = float(dials["abundance"]), float(dials["strength"])
        self.cost, self.volatility = float(dials["cost"]), float(dials["volatility"])
        self.affinity = np.array([s["magic_affinity"] for s in scenario.species], float)
        self.S, self.L = len(scenario.species), world.size
        self.base = self._field()
        self._land(world)
        self.scars: list[dict] = []            # {"row", "radius_km", "delta"}: lasting changes from surges, in order
        self.shift = np.zeros(self.L)
        self.strength = self.base.copy()
        self.strain = np.zeros(self.L, np.float32)
        self.year = 0
        self._factor = None
        self._risk = None

    def _land(self, world: World) -> None:
        self.world = world
        z = np.bincount(world.edge_src, minlength=self.L).astype(float)
        self._z = np.maximum(z, 1.0)

    def reland(self, world: World) -> None:
        """The land has changed (a sundering): neighbours from `world`; drowned land breeds no magical happenings.
        (The field itself is the land's from the start, and stays.)"""
        self._land(world)
        self._factor = self._risk = None

    # -----------------------------------------------------------------------------------------------------------
    def _field(self) -> np.ndarray:
        w, bundle = self.world, self.world.bundle
        legends = bundle.manifest.get("legends", {})
        raw = np.zeros(w.size)

        def by_name(key, table):
            names = [str(n).lower() for n in legends.get(key, [])]
            lookup = np.zeros(max(len(names), 1))
            for code, name in enumerate(names):
                lookup[code] = max((v for k, v in table.items() if k in name), default=0.0)
            codes = np.array(bundle[key][w.cells], np.int64)
            return lookup[np.clip(codes, 0, lookup.size - 1)]

        raw = np.maximum(raw, by_name("boundary", BOUNDARY_FIELD))
        raw = np.maximum(raw, by_name("rock", ROCK_FIELD))
        raw = np.maximum(raw, VOLCANO_FIELD * np.clip(w.volcano, 0, 1))
        for spot in bundle.manifest.get("hotspots", []) or []:
            la, lo = np.radians(float(spot["lat"])), np.radians(float(spot["lon"]))
            p = np.array([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)])
            km = EARTH_KM * np.arccos(np.clip(w.xyz @ p, -1, 1))
            raw = np.maximum(raw, np.clip(float(spot.get("strength", 1.0)), 0, 1) * np.exp(-(km / HOTSPOT_KM) ** 2))

        # glow outward along the land's edges: each row takes the most of its neighbours' field, faded by distance
        glow_km = GLOW_KM_MIN + (GLOW_KM_MAX - GLOW_KM_MIN) * self.abundance
        fade = np.exp(-w.edge_km / glow_km)
        start = w.edge_start
        has = np.flatnonzero(start[1:] > start[:-1])
        at = start[has]
        field = raw.copy()
        for _ in range(GLOW_PASSES if at.size else 0):
            new = field.copy()
            new[has] = np.maximum(field[has], np.maximum.reduceat(field[w.edge_dst] * fade, at))
            if np.array_equal(new, field):
                break
            field = new
        threshold = THRESHOLD_MAX + (THRESHOLD_MIN - THRESHOLD_MAX) * self.abundance
        return np.clip((field - threshold) / (1 - threshold), 0, 1)

    # -----------------------------------------------------------------------------------------------------------
    def step(self, year: int, peoples) -> None:
        self.year = int(year)
        if not self.enabled or year % EVERY:
            return
        w = self.world
        users = (peoples.pop * self.affinity[:, None]).sum(0) / w.area_km2 * self.strength
        near = np.bincount(w.edge_src, users[w.edge_dst], minlength=self.L) / self._z
        use = (1 - NEIGHBOUR_SHARE) * users + NEIGHBOUR_SHARE * near
        strain = self.strain.astype(np.float64)
        build = BUILD * (2 * self.cost) * use / USE_REF
        strain = strain + EVERY * (build * (1 - strain) - DECAY * strain)
        self.strain = np.clip(strain, 0, 1).astype(np.float32)
        self._factor = self._risk = None

    def species_factor(self) -> np.ndarray:
        """(S, L) multiplier on each species' support from magic; read-only, all ones when magic is off."""
        if self._factor is None:
            if self.enabled:
                gain = BONUS * (2 * self.power) * self.strength * (1 - STRAIN_DULLS * self.strain.astype(np.float64))
                factor = 1.0 + self.affinity[:, None] * gain[None, :]
            else:
                factor = np.ones((self.S, self.L))
            factor.flags.writeable = False
            self._factor = factor
        return self._factor

    def risk(self) -> np.ndarray:
        """(L,) 0..about 2: how prone each row is to wild surges and curse winters (field x strain x volatility).
        Zero everywhere when magic is off."""
        if self._risk is None:
            if self.enabled:
                strain = self.strain.astype(np.float64)
                risk = self.strength * (RISK_BACKGROUND + strain ** 2) * (2 * self.volatility)
                if self.world.drowned.any():
                    risk = np.where(self.world.drowned, 0.0, risk)
            else:
                risk = np.zeros(self.L)
            risk.flags.writeable = False
            self._risk = risk
        return self._risk

    def surge(self, row: int, radius_km: float, delta: float) -> np.ndarray:
        """A wild surge at `row`: the field around it changes for good by up to `delta` (either sign) and the strain
        there is released. Returns the strain released per row (L,)."""
        scar = {"row": int(row), "radius_km": float(radius_km), "delta": float(delta)}
        self.scars.append(scar)
        weight = self._apply(scar)
        strain = self.strain.astype(np.float64)
        released = strain * 0.9 * weight
        self.strain = np.clip(strain - released, 0, 1).astype(np.float32)
        self._factor = self._risk = None
        return released

    def _apply(self, scar: dict) -> np.ndarray:
        km = EARTH_KM * np.arccos(np.clip(self.world.xyz @ self.world.xyz[scar["row"]], -1, 1))
        weight = np.exp(-(km / (scar["radius_km"] * SCAR_KM)) ** 2)
        weight[weight < 0.01] = 0.0
        self.shift += scar["delta"] * weight
        self.strength = np.clip(self.base + self.shift, 0, 1)
        return weight

    def view(self) -> dict:
        """For the viewer: float32 (L,) per land row, 'strength' and 'strain' (0..1) and 'risk'."""
        return {"strength": self.strength.astype(np.float32), "strain": self.strain.copy(),
                "risk": self.risk().astype(np.float32)}

    # -----------------------------------------------------------------------------------------------------------
    def state(self) -> dict:
        return {"strain": self.strain.copy(), "scars": [dict(s) for s in self.scars], "year": int(self.year)}

    def load(self, state: dict) -> None:
        self.strain = np.array(state["strain"], np.float32)
        self.year = int(state["year"])
        self.scars = []
        self.shift = np.zeros(self.L)
        self.strength = self.base.copy()
        for scar in state["scars"]:
            self.scars.append(dict(scar))
            self._apply(scar)
        self._factor = self._risk = None
