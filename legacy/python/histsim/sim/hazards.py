"""Earthquakes, eruptions, great floods, rivers that move, and a sea level that rises and falls. (Builder B.)

Design: docs/reference/hazards-design.md. Switched on by `[hazards] enabled = true`; off, the part does not exist.

Keys (`[hazards]`, checked here): `rate` (multiplies every kind's chance, 0 to 10, default 1), `quakes`, `eruptions`,
`floods`, `rivers`, `sea` (each true by default), `sea_per_degree` (metres the sea moves for each degree of the
climate's slow anomaly, 0 to 60, default 12).

Every draw is keyed: `rng.uniform(seed, "hazards.<kind>", year, ids)`, so a replay or a fork is equal. A year's
quake, eruption, flood and river change are decided in `apply` (before the peoples step: their dead go into
`conditions.death`, the ash and the water into `farm_factor`); towns are struck and the annals written in `step`. The
sea level is reckoned in `step` every SEA_EVERY years from the climate (sim/climate.py), lagged SEA_MEMORY years, and
kept in the land shape (`sim.land["shape"]["sea_m"]`: World.changed drowns or bares low coasts from it; the people of
drowned rows flee and their towns sink, landchange.sink). A river's move is kept there too (`shape["river"]`).

Annals kinds (contract): earthquake, eruption, flood, river_moved, sea_rose, sea_fell.
"""

from __future__ import annotations

import math

import numpy as np

from . import rng
from .parts import Part
from .landchange import land_world, shape_copy, shape_or_none, sink
from .world import NAV_SLOPE

KINDS = ("earthquake", "eruption", "flood", "river_moved", "sea_rose", "sea_fell")
KEYS = ("enabled", "rate", "quakes", "eruptions", "floods", "rivers", "sea", "sea_per_degree")

# chances: notable events a century over the whole world, at rate 1, for a world of the reference geography below
QUAKE_C, ERUPT_C, FLOOD_C, RIVER_C = 3.0, 1.5, 3.0, 0.8
# the geography scales them (round 5 fix-up): a kind's chance is its C times (the world's exposure / the reference)
# ** GEO_POW, clipped to GEO_CLIP. Exposure is the area-weighted sum of the kind's weight (km2): plate boundaries and
# relief for quakes, volcano cells for eruptions, big lowland rivers for floods, rivers that can move (rows). A planet
# with little ice-capable land (warm months under 10 degrees, or ice) moves its sea little: sea_per_degree is scaled
# by that land over SEA_ICE_REF, clipped to SEA_ICE_CLIP.
QUAKE_REF, ERUPT_REF, FLOOD_REF, RIVER_REF = 6.0e6, 3.0e6, 3.0e7, 1500.0
GEO_POW, GEO_CLIP = 0.75, (0.05, 5.0)
SEA_ICE_REF, SEA_ICE_CLIP, SEA_ICE_WARM = 1.5e7, (0.2, 2.5), 10.0
# earthquakes: magnitude 6 + Gutenberg-Richter (b = 1: one in ten is 7 or more, one in a hundred 8 or more)
QUAKE_MIN, QUAKE_MAX = 6.0, 9.3
QUAKE_KM = 20.0                     # radius of strong shaking at magnitude 6, times 3 a magnitude
QUAKE_KILL = 0.003                  # share killed at the epicentre at magnitude 6, times 4 a magnitude (at most 0.35)
QUAKE_TOWN = 0.02                   # chance a town at the epicentre falls at magnitude 6, times 3 a magnitude (at most 0.9)
# eruptions: VEI 3 + geometric (one in five is VEI 4 or more, one in 25 VEI 5 ...)
VEI_MIN, VEI_MAX = 3, 7
ERUPT_KM = 8.0                      # radius of the deadly ground at VEI 3, doubled a step; the ash four times as far
ERUPT_KILL = 0.03                   # at the vent at VEI 3, doubled a step (at most 0.6)
ERUPT_TOWN = 0.1
ASH_CUT = 0.5                       # share of the harvest the ash takes at the vent, the first year
# a great eruption cools the whole world for a few years (round 6: taken over from events.py, whose own eruptions are
# off with [hazards] on): degrees by VEI, fading over the years the ash lies, more towards the poles
COOL_VEI = {5: 0.3, 6: 0.6, 7: 1.8}
COOL_POLAR = (0.5, 1.6)             # x at the equator and at the poles
# floods: size = -ln(u) (mean 1; one in twenty is 3 or more); wet years more likely
FLOOD_Q = 2000.0                    # m3/s
FLOOD_LOW = 400.0                   # m
FLOOD_SLOPE = 6.0                   # m per km
FLOOD_KILL = 0.004                  # times size squared (at most 0.2)
FLOOD_TOWN = 0.02                   # times size squared (at most 0.6)
FLOOD_CUT = 0.5                     # share of the harvest lost at size 3 or more
FLOOD_WET = 5.0                     # chance x (1 + FLOOD_WET x rain anomaly), 0.3 to 3
# rivers that move: a large lowland river leaves its bed for a lower neighbour (or after a great flood there)
RIVER_Q = 3000.0
RIVER_LOW = 250.0
RIVER_RISE = 10.0                   # m: the new bed may lie this much above the old one at the most
RIVER_FLOOD = 2.5                   # a flood this big at a river that can move moves it, half the time
RIVER_KILL = 0.002
RIVER_TOWN_LOSS = 0.1               # towns on the old course lose this share (trade and water gone)
# the sea
SEA_EVERY = 25
SEA_MEMORY = 300.0                  # years
SEA_NEWS = 4.0                      # m since last told, or any row drowned or bared, for the annals
NEAR_KM = 300.0
RECENT = 40                         # events kept for the viewer and the state


def check(table: dict) -> dict:
    """The [hazards] table, checked, with defaults (a bad one raises scenario.ScenarioError)."""
    try:
        return _check(table)
    except ValueError as error:
        from ..scenario import ScenarioError
        raise ScenarioError(str(error)) from None


def _check(table: dict) -> dict:
    table = dict(table or {})
    unknown = sorted(set(table) - set(KEYS))
    if unknown:
        raise ValueError(f"[hazards]: unknown key(s) {', '.join(unknown)} (known: {', '.join(KEYS)})")
    out = {"enabled": bool(table.get("enabled", False))}
    for key in ("quakes", "eruptions", "floods", "rivers", "sea"):
        v = table.get(key, True)
        if not isinstance(v, bool):
            raise ValueError(f"[hazards] {key} must be true or false")
        out[key] = v
    for key, default, low, high in (("rate", 1.0, 0.0, 10.0), ("sea_per_degree", 12.0, 0.0, 60.0)):
        v = table.get(key, default)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not low <= v <= high:
            raise ValueError(f"[hazards] {key} must be a number from {low} to {high}")
        out[key] = float(v)
    return out


def _pick(weight: np.ndarray, u: float) -> int:
    cum = np.cumsum(weight)
    return int(min(np.searchsorted(cum, u * cum[-1], side="right"), weight.size - 1))


class Hazards(Part):
    name = "hazards"

    def __init__(self, world, scenario, seed: int):
        self.seed = int(seed)
        self.table = check(getattr(scenario, "hazards", None))
        self.rate = self.table["rate"]
        self.log: list[dict] = []           # recent events (RECENT), for the viewer and the state
        self.counts = {k: 0 for k in KINDS}
        self.ash: list[list] = []           # [row, vei, year] of eruptions whose ash still lies
        self.told_sea = 0.0
        self._pending: list[dict] = []
        self.geo = None
        self.reland(world.base)              # (the base geography sets the chances: fixed for the history, so a fork
        self.geo = self._geo(world.base)     # replays equal whatever land it starts from)
        self.reland(world)

    def _geo(self, b) -> dict:
        area = b.area_km2

        def factor(exposure, ref):
            return float(np.clip((exposure / ref) ** GEO_POW, *GEO_CLIP)) if exposure > 0 else 0.0

        cold = float(area[(b.temp_warm < SEA_ICE_WARM) | b.ice].sum())
        return {"quake": factor(float((self.w_quake * area).sum()), QUAKE_REF),
                "eruption": factor(float((self.w_erupt * area).sum()), ERUPT_REF),
                "flood": factor(float((self.w_flood * area).sum()), FLOOD_REF),
                "river": factor(float(self.movable.size), RIVER_REF),
                "sea": float(np.clip(cold / SEA_ICE_REF, *SEA_ICE_CLIP))}

    # ── the land ──
    def reland(self, world) -> None:
        self.world = world
        w, b = world, world.base
        dry = ~w.drowned
        land = ~w.edge_sea
        a, d = w.edge_src[land], w.edge_dst[land]
        self._a, self._d = a, d
        bundle = b.bundle
        relief = np.clip(b.relief_m / 1500.0, 0.0, 1.0)
        if "boundary" in bundle.arrays:
            code = np.asarray(bundle["boundary"])[b.cells].astype(np.int64)
        else:
            code = np.zeros(b.size, np.int64)
        plate = np.select([code >= 2, code == 1], [1.0, 0.3], 0.0)
        near = np.zeros(b.size)
        np.maximum.at(near, a, plate[d])
        self.w_quake = np.where(dry, np.maximum(plate, 0.5 * near) + 0.15 * relief, 0.0)
        volc = np.clip(np.asarray(b.volcano, np.float64), 0.0, 1.0)
        if (volc[dry] > 0.05).any():
            self.w_erupt = np.where(dry & (volc > 0.05), volc ** 2, 0.0)
        else:
            arc = np.isin(code, (3, 4, 5)).astype(float)
            self.w_erupt = np.where(dry, (arc + 0.5 * near * (code == 0)) * relief ** 2, 0.0)
        q = w.river_q
        low = dry & (q >= FLOOD_Q) & (b.elevation_m < FLOOD_LOW) & (b.slope < FLOOD_SLOPE)
        self.w_flood = np.where(low, np.sqrt(q / FLOOD_Q) * (1.0 + b.flood), 0.0)
        self.movable = np.flatnonzero(dry & (q >= RIVER_Q) & (w.down >= 0) & (b.elevation_m < RIVER_LOW)
                                      & (b.slope < 1.5 * NAV_SLOPE) & ~w.ice)
        self.radius_km = float(getattr(b.bundle, "planet", {}).get("radius_km", 6371.0))

    def _km(self, row: int) -> np.ndarray:
        xyz = self.world.xyz
        return self.radius_km * np.arccos(np.clip(xyz @ xyz[row], -1.0, 1.0))

    def _new_bed(self, row: int) -> int | None:
        """The lowest neighbour a river at `row` could leave its bed for, or None: not its bed, not upstream, not
        much higher, under no ice or sea, and draining on (a river of its own, or the coast)."""
        w = self.world
        down = w.down
        best = None
        for n in sorted(set(self._d[self._a == row].tolist())):
            if n == down[row] or down[n] == row or w.drowned[n] or w.ice[n]:
                continue
            if w.elevation_m[n] > w.elevation_m[down[row]] + RIVER_RISE:
                continue
            if down[n] < 0 and not w.coast[n]:
                continue
            r, steps, loop = n, 0, False
            while r >= 0 and steps < w.size:
                if r == row:
                    loop = True
                    break
                r, steps = int(down[r]), steps + 1
            if loop:
                continue
            key = (w.elevation_m[n], n)
            if best is None or key < best:
                best = key
        return None if best is None else int(best[1])

    # ── the year ──
    def apply(self, sim, year: int, conditions) -> None:
        self._pending = []
        t = self.table
        pop = sim.peoples.pop.sum(0)
        chance = self.rate / 100.0
        if t["quakes"] and self.w_quake.any():
            u = rng.uniform(self.seed, "hazards.quake", year, np.arange(4))
            if u[0] < QUAKE_C * chance * self.geo["quake"]:
                self._quake(year, int(_pick(self.w_quake, u[1])), u[2], pop, conditions)
        if t["eruptions"] and self.w_erupt.any():
            u = rng.uniform(self.seed, "hazards.eruption", year, np.arange(4))
            if u[0] < ERUPT_C * chance * self.geo["eruption"]:
                self._erupt(year, int(_pick(self.w_erupt, u[1])), u[2], pop, conditions)
        self._ash(year, conditions, sim)
        if t["floods"] and self.w_flood.any():
            wet = 0.0
            if sim.climate is not None:
                wet = sim.climate.anomaly(year)[1]
            u = rng.uniform(self.seed, "hazards.flood", year, np.arange(4))
            if u[0] < FLOOD_C * chance * self.geo["flood"] * float(np.clip(1.0 + FLOOD_WET * wet, 0.3, 3.0)):
                self._flood(year, int(_pick(self.w_flood, u[1])), u[2], u[3], pop, conditions, sim)
        if t["rivers"] and self.movable.size:
            u = rng.uniform(self.seed, "hazards.river", year, np.arange(3))
            if u[0] < RIVER_C * chance * self.geo["river"] and not any(e["kind"] == "river_moved" for e in self._pending):
                row = int(self.movable[min(int(u[1] * self.movable.size), self.movable.size - 1)])
                self._river(year, row, pop, conditions)

    def _hit(self, ev: dict, rows: np.ndarray, share: np.ndarray, pop: np.ndarray, conditions) -> None:
        share = np.clip(share, 0.0, 1.0)
        d = conditions.death
        d[rows] = 1.0 - (1.0 - d[rows]) * (1.0 - share)
        ev["killed"] = int(round(float((pop[rows] * share).sum())))
        ev["rows"] = int(rows.size)
        ev["_rows"], ev["_share"] = rows, share

    def _event(self, kind: str, year: int, row: int, **more) -> dict:
        w = self.world
        return {"kind": kind, "year": int(year), "row": int(row), "lat": round(float(w.lat[row]), 1),
                "lon": round(float(w.lon[row]), 1), **more}

    def _quake(self, year, row, u, pop, conditions):
        m = min(QUAKE_MAX, QUAKE_MIN - math.log10(max(float(u), 1e-12)))
        radius = QUAKE_KM * 3.0 ** (m - QUAKE_MIN)
        km = self._km(row)
        rows = np.flatnonzero((km <= 3.0 * radius) & ~self.world.drowned)
        rows = np.union1d(rows, [row])
        weight = np.exp(-km[rows] / radius)
        weight[rows == row] = 1.0
        ev = self._event("earthquake", year, row, magnitude=round(m, 1), radius_km=round(radius))
        self._hit(ev, rows, min(0.35, QUAKE_KILL * 4.0 ** (m - QUAKE_MIN)) * weight, pop, conditions)
        ev["_town"] = min(0.9, QUAKE_TOWN * 3.0 ** (m - QUAKE_MIN)) * weight
        self._pending.append(ev)

    def _erupt(self, year, row, u, pop, conditions):
        vei = int(min(VEI_MAX, VEI_MIN + math.floor(math.log(max(float(u), 1e-12)) / math.log(0.2))))
        radius = ERUPT_KM * 2.0 ** (vei - VEI_MIN)
        km = self._km(row)
        rows = np.union1d(np.flatnonzero((km <= 2.0 * radius) & ~self.world.drowned), [row])
        weight = np.exp(-km[rows] / radius)
        weight[rows == row] = 1.0
        ev = self._event("eruption", year, row, vei=vei, radius_km=round(radius))
        if vei in COOL_VEI:
            ev["cooling_c"] = COOL_VEI[vei]
        self._hit(ev, rows, min(0.6, ERUPT_KILL * 2.0 ** (vei - VEI_MIN)) * weight, pop, conditions)
        ev["_town"] = min(0.9, ERUPT_TOWN * 2.0 ** (vei - VEI_MIN)) * weight
        self._pending.append(ev)
        self.ash.append([int(row), vei, int(year)])

    def _ash(self, year, conditions, sim=None):
        """The ash of eruptions lies on the fields for VEI - 2 years, fading; four times the deadly radius. A great
        eruption (COOL_VEI) also cools the world as long, harvests falling as the bundle's climate cases say."""
        keep = []
        for row, vei, start in self.ash:
            t = year - start
            if t >= vei - 2:
                continue
            keep.append([row, vei, start])
            radius = 4.0 * ERUPT_KM * 2.0 ** (vei - VEI_MIN)
            km = self._km(row)
            rows = np.flatnonzero(km <= 2.0 * radius)
            cut = ASH_CUT * np.exp(-km[rows] / radius) * (1.0 - t / (vei - 2))
            conditions.farm_factor[rows] *= 1.0 - cut
            conditions.wild_factor[rows] *= 1.0 - 0.5 * cut
            cool = COOL_VEI.get(vei, 0.0) * (1.0 - t / (vei - 2))
            harvest = getattr(getattr(sim, "events", None), "harvest", None)
            if cool > 0 and harvest is not None:
                lat = np.abs(np.sin(np.radians(self.world.lat)))
                ratio = harvest(-cool * (COOL_POLAR[0] + (COOL_POLAR[1] - COOL_POLAR[0]) * lat))
                conditions.farm_factor *= ratio
                conditions.wild_factor *= ratio ** 0.5
        self.ash = keep

    def _flood(self, year, row, u, v, pop, conditions, sim):
        w = self.world
        size = -math.log(max(float(u), 1e-12))
        down = w.down
        rows = {row}
        r = row
        for _ in range(2):                                   # two rows downstream
            r = int(down[r])
            if r < 0 or w.drowned[r]:
                break
            rows.add(r)
        up = self._a[(self._d == row) & (down[self._a] == row)]
        rows |= set(up.tolist())
        side = self._d[(self._a == row)]
        side = side[(w.elevation_m[side] < w.elevation_m[row] + 30.0) & ~w.drowned[side]]
        rows = np.array(sorted(rows | set(side.tolist())), np.int64)
        weight = np.where(np.isin(rows, side) & ~np.isin(rows, list({row} | set(up.tolist()))), 0.5, 1.0)
        ev = self._event("flood", year, row, size=round(size, 1), river_m3s=int(round(float(w.river_q[row]))))
        self._hit(ev, rows, min(0.2, FLOOD_KILL * size ** 2) * weight, pop, conditions)
        ev["_town"] = min(0.6, FLOOD_TOWN * size ** 2) * weight
        cut = FLOOD_CUT * min(1.0, size / 3.0) * weight
        conditions.farm_factor[rows] *= 1.0 - cut
        self._pending.append(ev)
        if self.table["rivers"] and size >= RIVER_FLOOD and row in set(self.movable.tolist()) and v < 0.5:
            self._river(year, row, pop, conditions, flood=True)

    def _river(self, year, row, pop, conditions, flood=False):
        new = self._new_bed(row)
        if new is None:
            return
        w = self.world
        old = []
        r = int(w.down[row])
        for _ in range(3):
            if r < 0:
                break
            old.append(r)
            r = int(w.down[r])
        rows = np.array(sorted({row, new, *old}), np.int64)
        ev = self._event("river_moved", year, row, to_row=int(new), from_row=int(w.down[row]),
                         river_m3s=int(round(float(w.river_q[row]))), after_flood=bool(flood))
        self._hit(ev, rows, np.full(rows.size, RIVER_KILL), pop, conditions)
        ev["_old"] = old
        self._pending.append(ev)

    # ── after the year: towns, the land, the annals ──
    def step(self, sim, year: int) -> None:
        places = sim.settlements
        for ev in self._pending:
            rows, towns, struck = ev.pop("_rows"), [], 0
            share = ev.pop("_share")
            town = ev.pop("_town", None)
            old = ev.pop("_old", None)
            at = places.at_row[rows] if len(places.row) else np.full(rows.size, -1)
            has = at >= 0
            if town is not None and has.any():
                ids, chance, loss = at[has], town[has], share[has]
                u = rng.uniform(self.seed, f"hazards.town.{ev['kind']}", year, ids)
                for i, c, l, x in zip(ids.tolist(), chance.tolist(), loss.tolist(), u.tolist()):
                    if x < c:
                        if places.destroy(int(i), year, {"kind": ev["kind"]}):
                            towns.append(int(i))
                    else:
                        places.strike(int(i), min(1.0, 3.0 * l), year, {"kind": ev["kind"]})
                        struck += 1
            if ev["kind"] == "river_moved":
                for r in old:
                    i = int(places.at_row[r]) if len(places.row) else -1
                    if i >= 0:
                        places.strike(i, RIVER_TOWN_LOSS, year, {"kind": "river_moved"})
                        struck += 1
                self._move_river(sim, year, ev)
            ev["destroyed"], ev["struck"] = towns, struck
            near = places.nearest(ev["row"], NEAR_KM) if len(places.row) else None
            ev["near"] = int(near) if near is not None else -1
            self._record(sim, year, ev)
        self._pending = []
        if places.gone_now:
            sim._fell_now(year)
        if self.table["sea"] and sim.climate is not None and year > 0 and year % SEA_EVERY == 0:
            self._sea(sim, year)

    def _move_river(self, sim, year, ev):
        shape = shape_copy(sim.land.get("shape"))
        moves = {int(r): int(n) for r, n in shape.get("river", ())}
        moves[ev["row"]] = ev["to_row"]
        shape["river"] = sorted([r, n] for r, n in moves.items())
        sim.land["shape"] = shape_or_none(shape)
        world = land_world(sim.world.base, sim.land)
        if not np.array_equal(world.drowned, sim.world.drowned):
            sink(sim, year, world, "river_moved")
        else:
            sim._reland(world)
        ev["rows_changed"] = int(world.rerivered.size)

    def lagged(self, climate, year: int) -> float:
        total = weight = 0.0
        zero = climate.anomaly(0)[0]
        for back in range(0, int(4 * SEA_MEMORY) + 1, SEA_EVERY):
            y = year - back
            if y < 0:
                break
            k = math.exp(-back / SEA_MEMORY)
            total += k * (climate.anomaly(y)[0] - zero)
            weight += k
        return total / weight if weight else 0.0

    def _sea(self, sim, year: int) -> None:
        level = float(round(self.table["sea_per_degree"] * self.geo["sea"] * self.lagged(sim.climate, year)))      # (whole metres)
        shape = shape_copy(sim.land.get("shape"))
        was = float(shape.get("sea_m", 0.0))
        if level == was:
            return
        if level:
            shape["sea_m"] = level
        else:
            shape.pop("sea_m", None)
        before = float(sim.world.area_km2[~sim.world.drowned].sum())
        sim.land["shape"] = shape_or_none(shape)
        world = land_world(sim.world.base, sim.land)
        kind = "sea_rose" if level > was else "sea_fell"
        if not np.array_equal(world.drowned, sim.world.drowned):
            hit = sink(sim, year, world, kind)
        else:
            sim._reland(world)
            hit = {"rows": 0, "risen": 0, "lost": 0, "fled": 0, "towns": []}
        after = float(sim.world.area_km2[~sim.world.drowned].sum())
        if abs(level - self.told_sea) < SEA_NEWS and not hit["rows"] and not hit["risen"]:
            return
        kind = "sea_rose" if level > self.told_sea else "sea_fell"
        ev = {"kind": kind, "year": int(year), "metres": level, "change": round(level - self.told_sea, 1),
              "rows": hit["rows"], "risen": hit["risen"], "km2": int(round(after - before)), "killed": hit["lost"],
              "fled": hit["fled"], "destroyed": hit["towns"], "near": -1}
        self.told_sea = level
        self._record(sim, year, ev)

    def _record(self, sim, year, ev):
        self.counts[ev["kind"]] += 1
        self.log.append(ev)
        del self.log[:-RECENT]
        if sim.kingdoms:
            figures = {k: v for k, v in ev.items() if k not in ("kind", "year", "destroyed", "near")}
            figures["settlements_destroyed"] = len(ev.get("destroyed", []))
            towns = list(ev.get("destroyed", []))
            if ev.get("near", -1) >= 0:
                figures["near"] = ev["near"]
                towns = sorted(set(towns) | {ev["near"]})
            sim.realms.annals.add(year, ev["kind"], settlements=towns, figures=figures)

    # ── keeping ──
    def state(self) -> dict:
        return {"log": [dict(e) for e in self.log], "counts": dict(self.counts), "ash": [list(a) for a in self.ash],
                "told_sea": self.told_sea}

    def load(self, state: dict) -> None:
        self.log = [dict(e) for e in state.get("log", [])]
        self.counts = {k: 0 for k in KINDS} | dict(state.get("counts", {}))
        self.ash = [list(a) for a in state.get("ash", [])]
        self.told_sea = float(state.get("told_sea", 0.0))
        self._pending = []

    def digest(self) -> bytes:
        import json
        return json.dumps(self.state(), sort_keys=True).encode()

    def frame(self) -> dict:
        keep = ("kind", "year", "row", "lat", "lon", "killed", "magnitude", "vei", "size", "metres")
        return {"recent": [{k: e[k] for k in keep if k in e} for e in self.log[-10:]], "counts": dict(self.counts)}


# ── the chronicle's sentences ──
def _near(record, teller) -> str:
    f = record["figures"]
    if f.get("near", -1) >= 0:
        return f" near {teller.town(f['near'])}"
    return ""


def _dead(f) -> str:
    k = int(f.get("killed", 0))
    return f"some {k:,} died" if k >= 50 else "few died"


def _towns(f) -> str:
    n = int(f.get("settlements_destroyed", 0))
    return "" if not n else (" and a town was laid in ruins" if n == 1 else f" and {n} towns were laid in ruins")


def _quake(record, teller):
    f = record["figures"]
    m = float(f["magnitude"])
    word = "A great earthquake" if m >= 8 else "A strong earthquake" if m >= 7 else "An earthquake"
    return f"{word} (magnitude {m:.1f}) shook the land{_near(record, teller)}: {_dead(f)}{_towns(f)}."


def _eruption(record, teller):
    f = record["figures"]
    v = int(f["vei"])
    word = "A cataclysmic eruption" if v >= 6 else "A great eruption" if v >= 5 else "A volcano erupted"
    ash = " Ash darkened the fields for years." if v >= 5 else ""
    return f"{word}{_near(record, teller)}: {_dead(f)}{_towns(f)}.{ash}"


def _flood(record, teller):
    f = record["figures"]
    word = "A great flood" if float(f.get("size", 0)) >= 3 else "A flood"
    return f"{word} came down a river of {int(f.get('river_m3s', 0)):,} m3/s{_near(record, teller)}: {_dead(f)}{_towns(f)}."


def _river(record, teller):
    f = record["figures"]
    after = " after a great flood" if f.get("after_flood") else ""
    return f"A great river left its bed{after}{_near(record, teller)} and cut a new course to the sea."


def _sea(record, teller):
    f = record["figures"]
    rose = record["kind"] == "sea_rose"
    km2 = abs(int(f.get("km2", 0)))
    lead = f"The sea rose to {f['metres']:+.1f} m" if rose else f"The sea fell to {f['metres']:+.1f} m"
    land = (f": some {km2:,} square kilometres of low coast were lost" if rose else
            f": some {km2:,} square kilometres of shore lay bare") if km2 >= 100 else ""
    towns = _towns(f).replace("laid in ruins", "drowned") if rose else ""
    return f"{lead} against the old shore{land}{towns}."


DESCRIBE = {"earthquake": _quake, "eruption": _eruption, "flood": _flood, "river_moved": _river,
            "sea_rose": _sea, "sea_fell": _sea}
