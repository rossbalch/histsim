"""Slow land change: glaciers that advance and retreat with the climate, river deltas that grow, soft coasts that wear.

Contract: docs/reference/land-side.md. Switched on by `[landchange] enabled = true` in the scenario; off, nothing here runs and
the history is the one without it (the digest is equal).

What changes, and how (all of it a function of the year, the seed, the bundle and the state in `land["shape"]`, so a
replay or a fork is equal by construction):

- GLACIERS, every `every` years (50). The climate's anomaly (Climate.anomaly) is smoothed with a memory of ICE_MEMORY
  years (ice answers slowly) and multiplied by ICE_SENSE (a glacier's snow line moves more than the air does). A land
  row's MARGIN is how many degrees its warmest month sits above freezing, less what its mountains add (half a
  standard deviation of the cell's relief at the lapse rate): positive where the bundle has no ice (it must grow
  colder than the margin for ice to come), negative where the bundle has ice (it must grow warmer than that for the ice
  to go). Ice comes to a row that has snow (rain at least ICE_RAIN mm) and touches ice, or stands high (ICE_HIGH m: valley
  glaciers); it goes from a row on the ice's edge. One ring a time, so the ice moves a cell in 50 years at the most.
  World.ice, the capacity and travel cost of the row change with it (World.changed).
- DELTAS, every second interval (100 years). A mouth of a river of at least DELTA_Q m3/s that ends at the sea, where the
  cell is not yet all land and a shallow shelf (the sea cells beside it, shallower than SHELF_M) lies off it, gains
  DELTA_RATE of its dry land (more for a bigger river, up to twice) a century, until the cell is nearly all land or
  has grown to DELTA_MAX times its first dry land. The row keeps what it feeds in proportion. (A row cannot be born from
  the sea: the land rows are the bundle's, so a delta fills its own cell, it does not reach the next one.)
- COASTS, the same interval. An exposed (most neighbours sea), low (under COAST_LOW m), soft (young sediment, sand or
  mud rock, salt, limestone) coast that is not a delta mouth loses COAST_RATE of its first dry land in a century, in the
  centuries a draw of the seed allows (COAST_ODDS), never below COAST_FLOOR of it.

With `spread = true` (off by default: the pinned histories were made without it), a delta grows beyond its own cell.
The land rows are the bundle's and cannot be born (every array of the history is indexed by them), so a delta that has
filled its cell grows the AREA and capacity of the mouth's row past the cell: it claims, one at a time, the shallowest
shallow-shelf sea cell beside the mouth or beside cells it already claimed (at most DELTA_CELLS, shape["built"],
drawn as land on the map: World.risen_cells), and gives part of its growth to neighbouring coastal rows on the same
shelf that are not yet all land. Growth in this mode is DELTA_KM2 km2 a century per 1,000 m3/s (at least the old
share), at most DELTA_KM2_MAX; a delta past its cell feeds its new land in proportion.

With `drown = true` (off by default), coasts can be lost: the eligible coasts are those of the world as it now stands
(land beside land the sea took counts as coast; its exposure counts the drowned neighbours as sea), they may wear to
nothing, low ones (under DROWN_LOW m) at DROWN_RATE a century, and a row worn to World.DROWN_AT of its first land
drowns (the people flee, the towns there sink: `sink`). The sea level (sim/hazards.py, shape["sea_m"]) drowns rows the
same way.

Records for the annals: glacier_advance and glacier_retreat (the ice moved on that many rows), delta_grown (the delta
that grew most this time), coast_lost (the coast that lost most). `text()` tells them as chronicle sentences. With
`spread` the deltas are told only when the world's built land passes a multiple of DELTA_NEWS_KM2, and with `drown`
the coasts when the land lost passes one of COAST_NEWS_KM2, so the count follows the world's rivers, shelves and soft
coasts instead of being one a century.
"""

from __future__ import annotations

import math

import numpy as np

from . import rng

LANDCHANGE_KINDS = ("glacier_advance", "glacier_retreat", "delta_grown", "coast_lost")

ICE_MEMORY = 120.0                  # years: how slowly the ice follows the climate
ICE_SENSE = 2.0                     # degrees of snow-line shift per degree of anomaly
ICE_RAIN = 150.0                    # mm a year of rain (snow, there) for ice to come
ICE_HIGH = 1500.0                   # m: ground this high can hold a glacier without ice beside it
ICE_LAPSE = 0.0065                  # degrees per metre: half a standard deviation of relief is the highest ground in a cell
MARGIN_MIN = 0.3                    # a row without ice is at least this many degrees from it
DELTA_Q = 5000.0                    # m3/s
DELTA_RATE = 0.03                   # of its first dry land, a century
DELTA_MAX = 1.6
DELTA_FULL = 0.97                   # land share of the cell at which the delta has filled it
SHELF_M = 200.0
COAST_LOW = 60.0                    # m
COAST_EXPOSED = 0.5                 # share of the neighbours that are sea
COAST_RATE = 0.015
COAST_ODDS = 0.4
COAST_FLOOR = 0.75
MIN_NEWS = 3                        # rows the ice must move over for the annals to tell of it (the state changes either way)
DELTA_KM2 = 15.0                    # km2 a century per 1,000 m3/s (spread)
DELTA_KM2_MAX = 800.0
DELTA_CELLS = 4                     # sea cells one delta may claim (spread)
DELTA_SIDE = 0.5                    # share of a delta's growth its neighbouring shelf rows take, while they can (spread)
DROWN_LOW = 25.0                    # m (drown)
DROWN_RATE = 0.12                   # of the first land, a century, in the centuries the draw allows (drown)
DELTA_NEWS_KM2 = 5000.0             # (spread) the annals tell of the deltas each time the world's built land passes a multiple
COAST_NEWS_KM2 = 15000.0            # (drown) and of the coasts each time the land lost passes one
SOFT = ("Young sediment", "Sandstone", "Shale & mudstone", "Salt & gypsum", "Limestone")


def has_shape(land: dict | None) -> bool:
    return bool(land and land.get("shape"))


def land_changed(land: dict | None) -> bool:
    """Is any land different from the bundle's: sunk, risen, or shaped."""
    return bool(land and (land["drowned"] or land["raised"] or land.get("shape")))


def land_copy(land: dict) -> dict:
    """A copy of the changed-land record (the lists copied; `shape` only when there is one)."""
    out = {"drowned": list(land["drowned"]), "raised": [list(p) for p in land["raised"]]}
    shape = land.get("shape")
    if shape:
        out["shape"] = shape_copy(shape)
    return out


def shape_copy(shape: dict | None) -> dict:
    """A copy of a land shape: the old keys always, the newer ones (river, built, sea_m) only when present (so a
    shape without them is what it was, digest and all)."""
    shape = shape or {}
    out = {"ice": list(shape.get("ice", ())), "delta": [list(x) for x in shape.get("delta", ())],
           "coast": [list(x) for x in shape.get("coast", ())]}
    for key in ("river", "built"):
        if shape.get(key):
            out[key] = [list(x) for x in shape[key]]
    if shape.get("sea_m"):
        out["sea_m"] = float(shape["sea_m"])
    return out


def shape_or_none(shape: dict) -> dict | None:
    """The shape, or None where it holds nothing."""
    return shape if any(shape.get(k) for k in ("ice", "delta", "coast", "river", "built", "sea_m")) else None


def land_world(base, land: dict | None):
    """The world with this changed land (the base itself where nothing changed)."""
    if not land:
        return base
    return base.changed(land["drowned"], land["raised"], land.get("shape"))


class LandChange:
    def __init__(self, world, scenario, seed: int, climate=None):
        base = world.base
        table = scenario.landchange or {}
        self.base, self.seed, self.climate = base, int(seed), climate
        self.every = int(table.get("every", 50))
        self.rate = float(table.get("rate", 1.0))
        self.glaciers = bool(table.get("glaciers", True))
        self.deltas = bool(table.get("deltas", True))
        self.coasts = bool(table.get("coasts", True))
        self.spread = bool(table.get("spread", False))
        self.drown = bool(table.get("drown", False))
        self._prepare(base)

    # ── what does not change ──
    def _prepare(self, w) -> None:
        peak = w.temp_warm - ICE_LAPSE * 0.5 * w.relief_m
        self.margin = np.where(w.ice, np.minimum(peak, -MARGIN_MIN), np.maximum(peak, MARGIN_MIN))     # (no anomaly, no change)
        self.snowy = w.rain_year >= ICE_RAIN
        self.high = w.elevation_m >= ICE_HIGH
        land = ~w.edge_sea
        self.src, self.dst = w.edge_src[land], w.edge_dst[land]
        sea = np.asarray(w.bundle["terrain"]) == 0
        offsets = np.asarray(w.bundle["neighbor_offsets"], np.int64)
        index = np.asarray(w.bundle["neighbor_index"], np.int64)
        count = np.diff(offsets)
        wet = np.add.reduceat(sea[index].astype(np.int64), offsets[:-1]) if index.size else np.zeros(w.bundle.cells, np.int64)
        self.sea_share = (wet / np.maximum(count, 1))[w.cells]
        # a shallow shelf: an ocean neighbour of the row shallower than SHELF_M
        shallow = sea & (np.asarray(w.bundle["elevation_m"], np.float64) > -SHELF_M)
        self.shelf = (np.add.reduceat(shallow[index].astype(np.int64), offsets[:-1]) > 0)[w.cells] if index.size else np.zeros(w.size, bool)
        q = w.river_q_open
        mouth = w.river_end == 1
        share = w.area_km2 / np.maximum(w.cell_km2, 1.0)
        self.delta_rows = np.flatnonzero(mouth & (q >= DELTA_Q) & (share < DELTA_FULL) & self.shelf & ~w.ice)
        self.delta_pull = np.minimum(2.0, q / DELTA_Q)
        rocks = w.bundle.manifest["legends"]["rock"]
        soft = np.isin(w.rock, [rocks.index(r) for r in SOFT if r in rocks])
        is_delta = np.zeros(w.size, bool)
        is_delta[self.delta_rows] = True
        self.coast_rows = np.flatnonzero(w.coast & soft & (w.elevation_m < COAST_LOW) & (self.sea_share >= COAST_EXPOSED) & ~is_delta & ~w.ice)
        self.soft = soft
        self.spread_rows = np.flatnonzero(mouth & (q >= DELTA_Q) & self.shelf & ~w.ice)
        self.sea_mask = sea
        self.sea_depth = -np.asarray(w.bundle["elevation_m"], np.float64)
        self.offsets, self.index = offsets, index
        self.count = count

    # ── the smoothed anomaly ──
    def lagged(self, year: int) -> float:
        """The temperature anomaly the ice is answering: the climate's, with a memory of ICE_MEMORY years (sampled every
        10 years back over four memories). 0 where there is no climate."""
        if self.climate is None:
            return 0.0
        total = weight = 0.0
        for back in range(0, int(4 * ICE_MEMORY) + 1, 10):
            y = year - back
            if y < 0:
                break
            k = math.exp(-back / ICE_MEMORY)
            total += k * self.climate.anomaly(y)[0]
            weight += k
        return total / weight if weight else 0.0

    # ── the steps ──
    def due(self, year: int) -> bool:
        return year > 0 and year % self.every == 0

    def advance(self, year: int, shape: dict | None, drowned=None, lag: float | None = None):
        """The shape after this year's change and the records it earns: (shape, [(kind, figures)]). `shape` is
        {"ice": [rows], "delta": [[row, ratio]], "coast": [[row, ratio]]} or None. `lag` overrides the smoothed anomaly
        (tests). Does not touch anything; the caller keeps the result."""
        w = self.base
        extra = shape_copy(shape)
        shape = {"ice": extra["ice"], "delta": extra["delta"], "coast": extra["coast"], "built": extra.get("built", [])}
        wet = np.zeros(w.size, bool) if drowned is None else np.asarray(drowned, bool)
        records = []
        if self.glaciers:
            records += self._ice(year, shape, wet, self.lagged(year) if lag is None else lag)
        if year % (2 * self.every) == 0:
            if self.deltas:
                records += self._spread(year, shape, wet) if self.spread else self._deltas(year, shape, wet)
            if self.coasts:
                records += self._drown(year, shape, wet) if self.drown else self._coasts(year, shape, wet)
        out = {"ice": sorted(int(r) for r in shape["ice"]), "delta": sorted([int(r), round(float(x), 4)] for r, x in shape["delta"]),
               "coast": sorted([int(r), round(float(x), 4)] for r, x in shape["coast"])}
        if extra.get("river"):
            out["river"] = extra["river"]
        if shape["built"]:
            out["built"] = sorted([int(r), int(c)] for r, c in shape["built"])
        if extra.get("sea_m"):
            out["sea_m"] = extra["sea_m"]
        return shape_or_none(out), records

    def ice_now(self, shape: dict | None) -> np.ndarray:
        ice = self.base.ice.copy()
        rows = np.array((shape or {}).get("ice", ()), np.int64)
        ice[rows] = ~ice[rows]
        return ice

    def _ice(self, year: int, shape: dict, wet: np.ndarray, lag: float) -> list:
        w = self.base
        ice = self.ice_now(shape)
        if self.climate is not None and getattr(self.climate, "states", False):
            eff = ICE_SENSE * self.climate.local(lag)[0]         # (per row: the exported cold or warm state's geography)
        else:
            eff = lag * ICE_SENSE
        near = np.zeros(w.size, bool)                        # a row beside ice
        near[self.src[ice[self.dst]]] = True
        edge = np.zeros(w.size, bool)                        # an ice row beside ice-free land or the sea
        edge[self.src[ice[self.src] & ~ice[self.dst]]] = True
        edge |= ice & w.coast
        come = ~ice & ~wet & self.snowy & (eff < -self.margin) & (near | self.high)
        go = ice & ~wet & edge & (eff > -self.margin)
        flips = set(shape["ice"])
        for rows in (np.flatnonzero(come), np.flatnonzero(go)):
            for r in rows.tolist():
                flips ^= {r}
        shape["ice"] = sorted(flips)
        out = []
        for rows, kind in ((np.flatnonzero(come), "glacier_advance"), (np.flatnonzero(go), "glacier_retreat")):
            if rows.size >= MIN_NEWS:
                out.append((kind, self._figures(rows, year, lag=round(float(lag), 2), ice_rows=int(self.ice_now(shape).sum()))))
        return out

    def _figures(self, rows: np.ndarray, year: int, **more) -> dict:
        w = self.base
        top = rows[np.argmax(w.area_km2[rows])]
        return {"rows": int(rows.size), "km2": int(round(float(w.area_km2[rows].sum()))), "lat": round(float(w.lat[top]), 1),
                "lon": round(float(w.lon[top]), 1), "row": int(top), **more}

    def _deltas(self, year: int, shape: dict, wet: np.ndarray) -> list:
        w = self.base
        have = {int(r): float(x) for r, x in shape["delta"]}
        grew = []
        for r in self.delta_rows.tolist():
            if wet[r]:
                continue
            ratio = have.get(r, 1.0)
            top = min(DELTA_MAX, w.cell_km2[r] * DELTA_FULL / w.area_km2[r])
            if ratio >= top - 1e-9:
                continue
            new = min(top, ratio + DELTA_RATE * self.rate * math.sqrt(self.delta_pull[r]))
            new = math.floor(new * 1e4) / 1e4                  # (kept to four places, so the state is what it is replayed from)
            have[r] = new
            grew.append((r, (new - ratio) * w.area_km2[r]))
        shape["delta"] = [[r, x] for r, x in have.items()]
        if not grew:
            return []
        rows = np.array([r for r, _ in grew])
        best = max(grew, key=lambda g: g[1])[0]
        return [("delta_grown", {**self._figures(rows, year), "row": int(best), "lat": round(float(w.lat[best]), 1), "lon": round(float(w.lon[best]), 1),
                                 "km2": int(round(sum(a for _, a in grew))), "river_m3s": int(round(float(w.river_q_open[best])))})]

    def _coasts(self, year: int, shape: dict, wet: np.ndarray) -> list:
        w = self.base
        have = {int(r): float(x) for r, x in shape["coast"]}
        rows = self.coast_rows
        if not rows.size:
            return []
        draw = rng.uniform(self.seed, "landchange.coast", year // 100, rows)
        lost = []
        for r, u in zip(rows.tolist(), draw.tolist()):
            if wet[r] or u >= COAST_ODDS * min(1.0, self.rate):
                continue
            ratio = have.get(r, 1.0)
            if ratio <= COAST_FLOOR + 1e-9:
                continue
            new = max(COAST_FLOOR, ratio - COAST_RATE * (1.0 + (self.sea_share[r] - COAST_EXPOSED)))
            new = math.ceil(new * 1e4) / 1e4
            have[r] = new
            lost.append((r, (ratio - new) * w.area_km2[r]))
        shape["coast"] = [[r, x] for r, x in have.items()]
        if not lost:
            return []
        best = max(lost, key=lambda g: g[1])[0]
        return [("coast_lost", {**self._figures(np.array([r for r, _ in lost]), year), "row": int(best), "lat": round(float(w.lat[best]), 1),
                                "lon": round(float(w.lon[best]), 1), "km2": int(round(sum(a for _, a in lost)))})]

    # ── deltas past their cell, coasts that drown (spread, drown) ──
    def _shelf_cell(self, row: int, mine: list, taken: set) -> int | None:
        """The shallowest shallow-shelf sea cell beside the mouth's cell or a cell the delta claimed, not yet taken."""
        cells = [int(self.base.cells[row])] + [int(c) for c in mine]
        best = None
        for c in cells:
            for n in self.index[self.offsets[c]:self.offsets[c + 1]].tolist():
                if not self.sea_mask[n] or n in taken or self.sea_depth[n] >= SHELF_M:
                    continue
                key = (self.sea_depth[n], n)
                if best is None or key < best:
                    best = key
        return None if best is None else int(best[1])

    def _spread(self, year: int, shape: dict, wet: np.ndarray) -> list:
        w = self.base
        have = {int(r): float(x) for r, x in shape["delta"]}
        built = [[int(r), int(c)] for r, c in shape["built"]]
        taken = {c for _, c in built}
        cell_area = np.asarray(w.bundle["area_km2"], np.float64)
        ice = self.ice_now(shape)
        mouths = set(self.spread_rows.tolist())
        grew, claimed = [], 0
        for r in self.spread_rows.tolist():
            if wet[r]:
                continue
            area0 = w.area_km2[r]
            g = min(DELTA_KM2_MAX, max(DELTA_KM2 * w.river_q_open[r] / 1000.0, DELTA_RATE * math.sqrt(self.delta_pull[r]) * area0)) * self.rate
            given = 0.0
            sides = [int(n) for n in self.dst[self.src == r].tolist()
                     if n not in mouths and w.coast[n] and self.shelf[n] and not ice[n] and not wet[n]]
            room = []
            for n in sorted(set(sides)):
                top = w.cell_km2[n] * DELTA_FULL / w.area_km2[n]
                if have.get(n, 1.0) < top - 1e-9:
                    room.append((n, top))
            for n, top in room:
                part = DELTA_SIDE * g / len(room)
                old = have.get(n, 1.0)
                new = math.floor(min(top, old + part / w.area_km2[n]) * 1e4) / 1e4
                if new > old:
                    have[n] = new
                    given += (new - old) * w.area_km2[n]
            g -= given
            ratio = have.get(r, 1.0)
            mine = [c for rr, c in built if rr == r]
            cap = w.cell_km2[r] * DELTA_FULL + float(cell_area[mine].sum()) if mine else w.cell_km2[r] * DELTA_FULL
            if area0 * ratio + g > cap and len(mine) < DELTA_CELLS:
                cell = self._shelf_cell(r, mine, taken)
                if cell is not None:
                    built.append([r, cell])
                    taken.add(cell)
                    cap += float(cell_area[cell])
                    claimed += 1
            new = math.floor(max(ratio, min(area0 * ratio + g, cap) / area0) * 1e4) / 1e4
            if new > ratio:
                have[r] = new
            if new > ratio or given > 0:
                grew.append((r, (new - ratio) * area0 + given))
        before = _grown(shape["delta"], w.area_km2)
        shape["delta"] = [[r, x] for r, x in have.items()]
        shape["built"] = built
        if not grew or _grown(shape["delta"], w.area_km2) // DELTA_NEWS_KM2 <= before // DELTA_NEWS_KM2:
            return []                                        # (told only as the world's new land passes a milestone)
        rows = np.array([r for r, _ in grew])
        best = max(grew, key=lambda g: g[1])[0]
        return [("delta_grown", {**self._figures(rows, year), "row": int(best), "lat": round(float(w.lat[best]), 1),
                                 "lon": round(float(w.lon[best]), 1), "km2": int(round(sum(a for _, a in grew))),
                                 "river_m3s": int(round(float(w.river_q_open[best]))), "cells_built": claimed,
                                 "cells_total": len(built)})]

    def _drown(self, year: int, shape: dict, wet: np.ndarray) -> list:
        from .world import DROWN_AT
        w = self.base
        have = {int(r): float(x) for r, x in shape["coast"]}
        gone = wet.copy()
        for r, x in have.items():
            if x <= DROWN_AT:
                gone[r] = True
        near = np.bincount(self.src[gone[self.dst]], minlength=w.size)
        count = np.maximum(self.count[w.cells], 1)
        share = np.minimum(1.0, self.sea_share + near / count)
        is_delta = np.zeros(w.size, bool)
        is_delta[self.spread_rows] = True
        is_delta[self.delta_rows] = True
        rows = np.flatnonzero((w.coast | (near > 0)) & self.soft & (w.elevation_m < COAST_LOW) & (share >= COAST_EXPOSED)
                              & ~is_delta & ~self.ice_now(shape) & ~gone)
        if not rows.size:
            return []
        draw = rng.uniform(self.seed, "landchange.coast", year // 100, rows)
        lost, sunk = [], []
        before = _lost(shape["coast"], w.area_km2)
        for r, u in zip(rows.tolist(), draw.tolist()):
            if u >= COAST_ODDS * min(1.0, self.rate):
                continue
            ratio = have.get(r, 1.0)
            step = DROWN_RATE if w.elevation_m[r] < DROWN_LOW else COAST_RATE * (1.0 + (share[r] - COAST_EXPOSED))
            new = math.ceil(max(0.0, ratio - step) * 1e4) / 1e4
            if new <= DROWN_AT:
                new = 0.0
                sunk.append(r)
            have[r] = new
            lost.append((r, (ratio - new) * w.area_km2[r]))
        shape["coast"] = [[r, x] for r, x in have.items()]
        if not lost or _lost(shape["coast"], w.area_km2) // COAST_NEWS_KM2 <= before // COAST_NEWS_KM2:
            return []                                        # (told only as the land lost passes a milestone)
        best = max(lost, key=lambda g: g[1])[0]
        return [("coast_lost", {**self._figures(np.array([r for r, _ in lost]), year), "row": int(best), "lat": round(float(w.lat[best]), 1),
                                "lon": round(float(w.lon[best]), 1), "km2": int(round(sum(a for _, a in lost))),
                                "drowned_rows": len(sunk)})]

    # ── the engine's hook ──
    def apply(self, sim, year: int) -> None:
        """Make this year's change, if it is due: the shape into `sim.land`, the annals, and every part of the history
        reading the changed world from now on (rows the sea took: their people flee and their towns sink, `sink`)."""
        if not self.due(year):
            return
        old = sim.land.get("shape")
        shape, records = self.advance(year, old, sim.world.drowned)
        if shape == (old or None) and not records:
            return
        if shape:
            sim.land["shape"] = shape
        else:
            sim.land.pop("shape", None)
        world = land_world(sim.world.base, sim.land)
        if not np.array_equal(world.drowned, sim.world.drowned):
            hit = sink(sim, year, world, "coast_lost")
            for kind, figures in records:
                if kind == "coast_lost":
                    figures.update(killed=hit["lost"], fled=hit["fled"], settlements=hit["towns"])
        else:
            sim._reland(world)
        if sim.kingdoms:
            for kind, figures in records:
                towns = figures.get("settlements", []) if kind == "coast_lost" else []
                sim.realms.annals.add(year, kind, figures=figures, settlements=towns)


def _grown(delta, area) -> float:
    """km2 the deltas have built so far (from shape["delta"])."""
    return float(sum(max(0.0, x - 1.0) * area[r] for r, x in delta))


def _lost(coast, area) -> float:
    """km2 the coasts have lost so far (from shape["coast"])."""
    return float(sum(max(0.0, 1.0 - x) * area[r] for r, x in coast))


def sink(sim, year: int, world, cause: str) -> dict:
    """The sim moves to `world`, whose land under the sea differs from now: the people of rows going under flee to the
    nearest dry row (Events.flight; with nowhere to go they are lost), the places there sink (destroyed, "drowned",
    remembered in Settlements.drowned with no event), rows coming up give their drowned ruins back. Returns
    {"rows", "risen", "fled", "lost", "towns"}."""
    old = sim.world.drowned
    down = np.flatnonzero(world.drowned & ~old)
    up = np.flatnonzero(old & ~world.drowned)
    fled = lost = 0.0
    towns = []
    if down.size:
        flight = dict(sim.events.flight(down.tolist()))
        fled, lost = flee(sim, [(r, flight.get(r, -1)) for r in down.tolist()])
        places = sim.settlements
        under = np.zeros(world.size, bool)
        under[down] = True
        for i, r in enumerate(places.row):
            if not under[r]:
                continue
            if places.destroy(i, year, {"kind": cause}, "drowned"):
                towns.append(i)
            places.drowned[i] = {"year": int(year), "event": -1, "rose": None}
    sim._reland(world)
    risen = sim.settlements.risen(up.tolist(), year) if up.size else []
    sim._fell_now(year)
    if sim.trade:
        sim.trade.prune(sim.settlements)
    if sim.seafaring:
        sim.tongues.set_crossable(sim.seafaring.open_edges(sim.peoples.pop))
    return {"rows": int(down.size), "risen": int(up.size), "ruins_risen": len(risen), "fled": int(round(fled)),
            "lost": int(round(lost)), "towns": towns}


def flee(sim, moves: list) -> tuple[float, float]:
    """People of each (row, destination) go there with their community, ships and farming; destination -1: they are
    lost. (fled, lost). As the engine's `_flee`, without an event to credit."""
    pop, fled, lost = sim.peoples.pop, 0.0, 0.0
    for row, dst in moves:
        for s in np.flatnonzero(pop[:, row] > 0).tolist():
            people = float(pop[s, row])
            if dst < 0:
                pop[s, row] = 0.0
                lost += people
                continue
            was_empty = pop[s, dst] <= 0
            sim.peoples.move_party(s, row, dst, people)
            pop[s, row] = 0.0
            if was_empty or sim.comm[s, dst] < 0:
                sim.comm[s, dst] = sim.comm[s, row]
            if sim.seafaring and sim.seafaring.level[s, row] > sim.seafaring.level[s, dst]:
                sim.seafaring.level[s, dst] = sim.seafaring.level[s, row]
                sim.seafaring.since[s, dst] = sim.seafaring.since[s, row]
            fled += people
        sim.comm[:, row] = -1
    return fled, lost


# ── the chronicle's sentences ──
def _zone(lat: float) -> str:
    side = "north" if lat >= 0 else "south"
    a = abs(lat)
    if a >= 62:
        return f"the far {side}"
    if a >= 40:
        return f"the cold {side}"
    return "the high mountains"


def text(record: dict) -> str:
    """One chronicle sentence for a landchange record (kind in LANDCHANGE_KINDS)."""
    k, f = record["kind"], record["figures"]
    where = _zone(float(f.get("lat", 0.0)))
    km2 = f"{int(f.get('km2', 0)):,}"
    if k == "glacier_advance":
        return f"The ice came on in {where}: some {km2} square kilometres more lay under it."
    if k == "glacier_retreat":
        return f"The ice drew back in {where}, and about {km2} square kilometres of ground lay bare again."
    if k == "delta_grown":
        return f"A great river built out its delta: some {km2} square kilometres of new land at its mouth in the last century."
    if k == "coast_lost":
        return f"The sea wore away the soft coast: about {km2} square kilometres of shore gave way."
    raise KeyError(k)
