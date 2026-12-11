"""The land as the simulation sees it: the land cells of a bundle, what each is like, and who neighbours whom.

Everything here is indexed by LAND ROW (0 … L-1), not by bundle cell number; `cells` maps rows to cells.
"""

from __future__ import annotations

import numpy as np

from ..bundle import Bundle

RAIN_MONTH_MAX_MM = 1000.0          # Orogen has rare absurdly wet spots
RAIN_YEAR_MAX_MM = 6000.0
SEA_HOP_MAX_KM = 280.0              # the widest water early boats cross
SEA_HOPS_PER_CELL = 4
# Seafaring (used only when a scenario switches it on; nothing above depends on these)
RAFT_KM = 90.0                      # sea hops this short are crossed on rafts (stage 0); longer hops need boats
SHIP_KM = 900.0                     # open-sea lanes this long need sailing ships (stage 2) ...
OCEAN_KM = 2500.0                   # ... and up to this long ocean-going ships (stage 3)
HARBOUR_KM = 150.0                  # lanes start at harbours: coastal rows at least this far apart on one coast
LANE_NEAREST = 4                    # each harbour gets a lane to the nearest harbour of this many other shores ...
LANE_BIG = 2                        # ... and of this many more of the nearest big ones (dry land at least BIG_KM2)
BIG_KM2 = 1.0e5
LANE_TRIES = 3                      # harbours of a shore tried, nearest first, for a lane over open water
LANE_LAND = 0.05                    # most of a lane's middle that may cross land (pixels of small islets)
LANE_SAMPLE_KM = 15.0               # spacing of the points along a lane checked against the water raster
# Navigable rivers: a hop between a river cell and the one it flows into, where the river's discharge is at least
# NAV_Q (m3/s: a river a barge can use all year, about the top fifth of river hops on the main world) at both ends and
# the land is gentle (the mean slope of the two cells at most NAV_SLOPE, m per km), costs NAV_FACTOR of its length in
# "easy km" in either direction (a barge, poled or towed upstream, drifting down): a fifth of the cost of the same
# distance over flat plain (edge_nav marks these hops). Smaller rivers keep the old halving.
NAV_Q = 200.0
NAV_SLOPE = 4.0
NAV_FACTOR = 0.2
DERIVED_KEPT = 8                    # worlds with changed land kept for reuse (by forks and going back)
THAW_FLOOR = 0.02                   # people per km2 a row freed from ice can feed at once (all masks), before anything else
DROWN_AT = 0.1                      # a row whose dry land falls to this share of the bundle's is lost to the sea
SEA_SPREAD_M = 10.0                 # m: the least spread of a row's ground about its mean height (sea level)
SEA_GAIN_MAX = 0.5                  # a falling sea bares at most this share of a row's land again in shelf
SEA_RINGS = 4                       # rings inland a rising sea can drown in one change (each must touch the sea)
# Wild food when the bundle has no wild_food / fish_food (older worlds): Orogen's living.js GATHER constants (wildPeople 0.3
# over a growing season of 0.5 to 9 months by rain, gamePeople 0.08 by pasture; fishPeople 2.5 on a rich shelf at about a
# third of its richest, freshPeople 0.5 by flood or canal water; both over 1 to 4 warm months)
WILD_PEOPLE, GAME_PEOPLE, FISH_PEOPLE, FISH_SHARE, FRESH_PEOPLE = 0.3, 0.08, 2.5, 0.35, 0.5


class World:
    """Fixed for a run. Arrays are read-only by agreement.

    Per land row (L): cells, lat, lon, xyz (L,3), area_km2 (dry ground), temp_year, temp_cold, temp_warm (°C),
    rain_year (mm), rain_driest (mm in the driest month), elevation_m, slope (m/km), river_q (m3/s; 0 on ice),
    coast (bool), ice (bool), soil, flood, canal, wetland, pasture (0…1), volcano.
    capacity[m, L]: people per km2 the land could feed with technique mask m (bit0 flood, 1 canal, 2 terrace,
    3 raised), pre-industrial potential; 0 on ice.

    Neighbours, as directed edges sorted by source (CSR): edge_start (L+1), edge_src, edge_dst (E),
    edge_km (E), edge_sea (E, bool: a hop over water), edge_travel (E): the effort of the journey in "easy
    kilometres" — distance made longer by mountains, ice and water, shorter along rivers (much shorter on a
    navigable one: edge_nav, E bool). Every edge exists in both directions with the same km and travel.

    For seafaring (built on first use, never changing the arrays above): sea_need (E, int8), the stage of ships an
    edge needs (0 on land and over sea hops up to RAFT_KM, 1 over longer hops), and lanes(): open-sea lanes between
    shores that the edges do not join.
    """

    def __init__(self, bundle: Bundle):
        self.bundle = bundle
        rows = np.array(bundle["land_cells"], np.int64)
        self.cells, self.size = rows, rows.size
        self.lat = np.array(bundle["lat"][rows], np.float64)
        self.lon = np.array(bundle["lon"][rows], np.float64)
        self.xyz = np.array(bundle["xyz"][rows], np.float64)
        area = bundle["land_km2"] if "land_km2" in bundle else bundle["area_km2"]
        self.area_km2 = np.maximum(np.array(area[rows], np.float64), 1.0)
        temp = np.array(bundle["temp_c"][:, rows], np.float64)
        rain = np.minimum(np.array(bundle["precip_mm"][:, rows], np.float64), RAIN_MONTH_MAX_MM)
        self.temp_year, self.temp_cold, self.temp_warm = temp.mean(0), temp.min(0), temp.max(0)
        self.rain_year = np.minimum(rain.sum(0), RAIN_YEAR_MAX_MM)
        self.rain_driest = rain.min(0)
        self.elevation_m = np.array(bundle["elevation_m"][rows], np.float64)
        self.slope = np.array(bundle["slope_m_per_km"][rows], np.float64)
        koppen = bundle.manifest["legends"]["koppen"]
        code = koppen.index("EF") if "EF" in koppen else -1
        self.ice = np.array(bundle["koppen"][rows]) == code
        self.river_q_open = np.array(bundle["river_q"][rows], np.float64)        # (before ice takes it: World.changed)
        self.river_q = np.where(self.ice, 0.0, self.river_q_open)
        for key in ("soil", "flood", "canal", "wetland", "pasture", "volcano"):
            setattr(self, key, np.array(bundle[key][rows], np.float64))
        base = bundle.manifest["base_case"]
        self.capacity = np.array(bundle["capacity"][base], np.float64)
        self.capacity_open = self.capacity.copy()                                # (before ice takes it: World.changed)
        self.capacity[:, self.ice] = 0.0
        self._edges()
        self._land_side(bundle, rows, temp, rain)
        row_of = bundle.land_row.astype(np.int64)                    # the row each river row flows into (-1: none)
        down = np.asarray(bundle["river_to"], np.int64)[rows]
        self.down = np.where(down >= 0, row_of[np.maximum(down, 0)], -1)
        self.redirects = np.zeros((0, 2), np.int64)
        # changed land (World.changed): none here. A world with changed land is another World object whose `base`
        # is this one; this one never changes.
        self.base = self
        self.drowned = np.zeros(self.size, bool)
        self.drowned.flags.writeable = False
        self.raised = np.zeros((0, 2), np.int64)
        self.risen_cells = np.zeros(0, np.int64)
        self._derived: dict = {}
        self._fresh()

    def _land_side(self, bundle: Bundle, rows: np.ndarray, temp: np.ndarray, rain: np.ndarray) -> None:
        """What the land side adds (docs/reference/land-side.md), from the bundle's optional arrays or, where it lacks them, from
        proxies: wild_food and fish_food (people per km2 of the cell, gatherers alone), river_end (1 sea mouth, 2 ends
        inland), cell_km2 (the whole cell), relief_m, rock_age_myr, cover_km."""
        have = bundle.arrays
        self.cell_km2 = np.array(bundle["area_km2"][rows], np.float64)
        self.relief_m = np.array(bundle["relief_m"][rows], np.float64)
        self.rock = np.array(bundle["rock"][rows])
        for key, source in (("rock_age_myr", "rock_age_myr"), ("cover_km", "cover_km"), ("exhum_km", "exhum_km")):
            setattr(self, key, np.array(bundle[source][rows], np.float64) if source in have else None)
        warm_months = (temp >= 6.0).sum(0)
        rain_months = (rain >= 40.0).sum(0)
        grow = np.minimum(warm_months, rain_months).astype(float)
        if "wild_food" in have:
            self.wild_food = np.array(have["wild_food"], np.float64)
            self.fish_food = np.array(have["fish_food"], np.float64) if "fish_food" in have else np.zeros(self.size)
            self.wild_source = "bundle"
        else:
            summer = _ramp(warm_months.astype(float), 1.0, 4.0)
            self.wild_food = WILD_PEOPLE * _ramp(grow, 0.5, 9.0) + GAME_PEOPLE * np.array(bundle["pasture"][rows], np.float64)
            fresh = np.maximum(np.array(bundle["flood"][rows], np.float64), 0.5 * np.array(bundle["canal"][rows], np.float64))
            self.fish_food = (FISH_PEOPLE * FISH_SHARE * self._coast_near(bundle) + FRESH_PEOPLE * fresh) * summer
            self.wild_source = "proxy"
        self.wild_food = np.where(self.ice, 0.0, self.wild_food)
        self.fish_food = np.where(self.ice, 0.0, self.fish_food)
        if "river_end" in have:
            self.river_end = np.array(have["river_end"][rows], np.int8)
        else:                                    # a river that ends (no downstream cell) next to the sea is a mouth
            down = np.array(bundle["river_to"][rows])
            self.river_end = np.where((self.river_q_open > 0) & (down < 0), np.where(self.coast, 1, 2), 0).astype(np.int8)
        # exported climate states (docs/archive/contracts-round5.md; None where the bundle has none): mean year temperature
        # (degrees) and rain (mm a year) per row in K states, and each state's global anomaly; sim/climate.py blends them
        self.temp_states = self.rain_states = self.state_dt = None
        if "temp_states" in have and "rain_states" in have and "state_dt" in have:
            self.temp_states = _per_row(have["temp_states"], rows, bundle.cells, self.size)
            self.rain_states = np.minimum(_per_row(have["rain_states"], rows, bundle.cells, self.size), RAIN_YEAR_MAX_MM)
            self.state_dt = np.asarray(have["state_dt"], np.float64).reshape(-1)
        # m: the depth of the sea off a row (the bundle's shelf_depth_m, else the mean depth of its ocean neighbours)
        if "shelf_depth_m" in have:
            self.shelf_depth = np.abs(_per_row(have["shelf_depth_m"], rows, bundle.cells, self.size))
        else:
            offsets = np.asarray(bundle["neighbor_offsets"], np.int64)
            index = np.asarray(bundle["neighbor_index"], np.int64)
            ocean = np.asarray(bundle["terrain"]) == 0
            depth = np.where(ocean, -np.minimum(np.asarray(bundle["elevation_m"], np.float64), 0.0), 0.0)
            if index.size:
                n = np.add.reduceat(ocean[index].astype(np.float64), offsets[:-1])
                d = np.add.reduceat(depth[index], offsets[:-1])
                self.shelf_depth = np.where(n > 0, d / np.maximum(n, 1), np.inf)[rows]
            else:
                self.shelf_depth = np.full(self.size, np.inf)
            self.sea_share = (n / np.maximum(np.diff(offsets), 1))[rows] if index.size else np.zeros(self.size)
        if not hasattr(self, "sea_share"):
            offsets = np.asarray(bundle["neighbor_offsets"], np.int64)
            index = np.asarray(bundle["neighbor_index"], np.int64)
            ocean = (np.asarray(bundle["terrain"]) == 0)[index].astype(np.float64)
            n = np.add.reduceat(ocean, offsets[:-1]) if index.size else np.zeros(bundle.cells)
            self.sea_share = (n / np.maximum(np.diff(offsets), 1))[rows]

    def _coast_near(self, bundle: Bundle) -> np.ndarray:
        """0 to 1: how much open coast a row has (its share of ocean neighbours, doubled, for the fish proxy)."""
        offsets = np.asarray(bundle["neighbor_offsets"], np.int64)
        index = np.asarray(bundle["neighbor_index"], np.int64)
        ocean = (np.asarray(bundle["terrain"]) == 0)[index]
        count = np.add.reduceat(ocean.astype(np.int64), offsets[:-1]) if index.size else np.zeros(bundle.cells, np.int64)
        total = np.maximum(np.diff(offsets), 1)
        share = np.minimum(1.0, 2.0 * count / total)
        return share[self.cells]

    def _fresh(self):
        """Forget what is built on first use (each World keeps its own)."""
        self._sea_need = None
        self._lanes = None
        self._water = None
        self._raster = None
        self._sea_cache: dict[int, tuple] = {}
        self._path_cache: dict[tuple, np.ndarray] = {}

    def _edges(self):
        bundle, rows, size = self.bundle, self.cells, self.size
        row_of = bundle.land_row.astype(np.int64)
        offsets = np.array(bundle["neighbor_offsets"], np.int64)
        index = np.array(bundle["neighbor_index"], np.int64)
        source = np.repeat(np.arange(bundle.cells), np.diff(offsets))
        keep = (row_of[source] >= 0) & (row_of[index] >= 0)
        land_a, land_b = row_of[source[keep]], row_of[index[keep]]
        wet = np.zeros(bundle.cells, bool)
        np.logical_or.at(wet, source, np.array(bundle["terrain"])[index] == 0)
        self.coast = wet[rows]

        sea_a, sea_b = self._sea_hops(land_a * size + land_b)
        a = np.concatenate([land_a, sea_a])
        b = np.concatenate([land_b, sea_b])
        sea = np.concatenate([np.zeros(land_a.size, bool), np.ones(sea_a.size, bool)])
        order = np.argsort(a * size + b, kind="stable")
        a, b, sea = a[order], b[order], sea[order]
        km = 6371.0 * np.arccos(np.clip(np.einsum("ij,ij->i", self.xyz[a], self.xyz[b]), -1, 1))

        down = np.array(bundle["river_to"], np.int64)
        river = ((down[rows[a]] == rows[b]) | (down[rows[b]] == rows[a])) & (self.river_q[a] > 0) & (self.river_q[b] > 0)
        steep = (self.slope[a] + self.slope[b]) / 2
        climb = np.abs(self.elevation_m[a] - self.elevation_m[b])
        factor = 1.0 + steep / 12.0 + climb / 500.0 + 2.0 * (self.ice[a] | self.ice[b])
        factor = np.where(river, factor * 0.5, factor)
        nav = river & (np.minimum(self.river_q[a], self.river_q[b]) >= NAV_Q) & (steep <= NAV_SLOPE) & ~sea
        factor = np.where(nav, NAV_FACTOR, factor)
        factor = np.where(sea, 2.5, factor)
        self.edge_src, self.edge_dst, self.edge_sea, self.edge_km = a, b, sea, km
        self.edge_nav = nav
        self.edge_travel = km * factor
        self.edge_start = np.searchsorted(a, np.arange(size + 1))

    def _sea_hops(self, taken: np.ndarray, only=None):
        """Pairs of coastal land rows within a short voyage of each other that are not neighbours: each coast's
        few nearest, then made two-way. With `only` (bool per row), hops are sought only from those rows."""
        coast = np.flatnonzero(self.coast)
        if coast.size < 2:
            return np.empty(0, np.int64), np.empty(0, np.int64)
        chord = 2 * np.sin(SEA_HOP_MAX_KM / 6371.0 / 2)
        points = self.xyz[coast]
        boxes: dict[tuple, list[int]] = {}
        for i, key in enumerate(map(tuple, np.floor(points / chord).astype(int))):
            boxes.setdefault(key, []).append(i)
        near = [(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1)]
        taken = np.sort(taken)
        pairs = set()
        for key, members in boxes.items():
            if only is not None and not only[coast[members]].any():
                continue
            others = [j for d in near for j in boxes.get((key[0] + d[0], key[1] + d[1], key[2] + d[2]), ())]
            others = np.array(others)
            for i in members:
                if only is not None and not only[coast[i]]:
                    continue
                distance = np.linalg.norm(points[others] - points[i], axis=1)
                ok = (distance <= chord) & (others != i)
                found = others[ok][np.argsort(distance[ok], kind="stable")]
                ids = coast[i] * self.size + coast[found]
                if taken.size:
                    at = np.minimum(np.searchsorted(taken, ids), taken.size - 1)
                    found = found[taken[at] != ids]
                for j in found[:SEA_HOPS_PER_CELL]:
                    pairs.add((int(coast[i]), int(coast[j])))
                    pairs.add((int(coast[j]), int(coast[i])))
        if not pairs:
            return np.empty(0, np.int64), np.empty(0, np.int64)
        both = np.array(sorted(pairs), np.int64)
        return both[:, 0], both[:, 1]

    # ── changed land (sunderings) ──
    def changed(self, drowned, raised, shape=None) -> "World":
        """The world with land changed: `drowned` land rows lie under the sea (no edges, no harvest, not coast),
        `raised` pairs of rows (a short sea crossing) are joined by new land. Built from the base world, never
        changing it, and shared between histories with the same changes (read-only, like the base). No change:
        the base itself.

        `shape` (slow land change and hazards, sim/landchange.py, sim/hazards.py; None or empty for none) is
        {"ice": [rows whose ice differs from the bundle's], "delta": [[row, ratio]], "coast": [[row, ratio]],
        "river": [[row, new downstream row]], "built": [[row, bundle sea cell]], "sea_m": metres}: the ratios
        multiply a row's dry land and what it feeds (a delta grown, a headland worn back; a coast ratio at or below
        DROWN_AT is a row lost to the sea); a river redirect sends a row's river into another row (the flow moves
        with it, and the edges' river and barge costs); a built cell is a sea cell a delta has filled (land on the
        map; its area is in the row's delta ratio); `sea_m` is the sea level against the bundle's, which drowns low
        coasts (rows whose dry share falls below DROWN_AT, ring by ring inland) or, falling, bares shelf."""
        base = self.base
        sunk = np.zeros(base.size, bool)
        sunk[np.asarray(drowned, np.int64)] = True
        shape = shape_key(shape)
        dry = None
        if shape is not None:
            sea_sunk, dry = base._sea(shape, sunk)
            sunk |= sea_sunk
        pairs = sorted({(int(min(a, b)), int(max(a, b))) for a, b in np.asarray(raised, np.int64).reshape(-1, 2)
                        if a != b and not sunk[a] and not sunk[b]})
        if not sunk.any() and not pairs and shape is None:
            return base
        key = (np.flatnonzero(sunk).tobytes(), tuple(pairs), shape)
        cache = base._derived
        if key in cache:
            cache[key] = cache.pop(key)                     # (most recently used last)
            return cache[key]
        w = object.__new__(World)
        w.__dict__.update({k: v for k, v in base.__dict__.items() if k != "_derived"})
        w._fresh()
        w._derived = {}
        w.drowned = sunk
        w.drowned.flags.writeable = False
        w.raised = np.array(pairs, np.int64).reshape(-1, 2)
        w.capacity = base.capacity.copy()
        w.river_q = base.river_q
        w.freed = w.iced = w.rerivered = np.zeros(0, np.int64)
        if shape is not None:
            w._shape(base, shape, dry)
        w.capacity[:, sunk] = 0.0
        w.river_q = np.where(sunk, 0.0, w.river_q)
        w._rebuild_edges(base)
        if w.freed.size or w.iced.size:
            w._retravel(np.concatenate([w.freed, w.iced]))
        if w.rerivered.size:
            w._reriver(w.rerivered)
        w.risen_cells = w._cells_between(w.raised)
        if shape is not None and shape[4]:
            w.risen_cells = np.union1d(w.risen_cells, np.array([c for _, c in shape[4]], np.int64))
        cache[key] = w
        while len(cache) > DERIVED_KEPT:
            cache.pop(next(iter(cache)))
        return w

    def sea_dry(self, level: float, rows: np.ndarray) -> np.ndarray:
        """The share of each row's dry land left dry with the sea `level` m above the bundle's (above 1: shelf bared
        by a lower sea). The row's ground is taken as spread normally about its mean height with half its relief
        (at least SEA_SPREAD_M) as the deviation; land the bundle's sea level leaves dry is the reference. A falling
        sea bares the row's share of sea neighbours times the share of the shelf off it (shelf_depth) above the
        new level, at most SEA_GAIN_MAX of the row's land."""
        b = self.base
        rows = np.asarray(rows, np.int64)
        if level == 0 or rows.size == 0:
            return np.ones(rows.size)
        if level < 0:
            bare = np.clip(-level / np.maximum(b.shelf_depth[rows], 1.0), 0.0, 1.0)
            return 1.0 + SEA_GAIN_MAX * b.sea_share[rows] * bare
        sd = np.maximum(0.5 * b.relief_m[rows], SEA_SPREAD_M)
        e = b.elevation_m[rows]
        above0 = 1.0 - _phi((0.0 - e) / sd)
        above = 1.0 - _phi((level - e) / sd)
        return np.clip(above / np.maximum(above0, 1e-6), 0.0, 1.0)

    def _sea(self, shape: tuple, sunk: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(rows lost to the sea, dry share per row) for a shape: coasts worn to DROWN_AT, and the sea level's
        drowning, ring by ring inland from the coast and from land already under the sea (SEA_RINGS rings)."""
        lost = np.zeros(self.size, bool)
        for row, ratio in shape[2]:
            if ratio <= DROWN_AT:
                lost[row] = True
        dry = np.ones(self.size)
        level = shape[5]
        if level == 0:
            return lost, dry
        land = ~self.edge_sea
        a, b = self.edge_src[land], self.edge_dst[land]
        gone = sunk | lost
        if level < 0:
            rows = np.flatnonzero(self.coast & ~gone)
            dry[rows] = self.sea_dry(level, rows)
            return lost, dry
        worn = np.ones(self.size)                        # (a worn coast drowns sooner)
        for row, ratio in shape[2]:
            worn[row] = ratio
        done = np.zeros(self.size, bool)
        front = self.coast.copy()
        front[a[gone[b]]] = True
        for _ in range(SEA_RINGS):
            rows = np.flatnonzero(front & ~gone & ~done)
            if not rows.size:
                break
            share = self.sea_dry(level, rows)
            dry[rows] = share
            done[rows] = True
            new = rows[share * worn[rows] < DROWN_AT]
            if not new.size:
                break
            lost[new] = True
            gone[new] = True
            front = np.zeros(self.size, bool)
            front[a[np.isin(b, new)]] = True
        return lost, dry

    def _shape(self, base: "World", shape: tuple, dry: np.ndarray | None = None) -> None:
        """Ice, deltas, worn coasts, moved rivers and the sea level on top of the base (before drowned rows are
        taken out)."""
        flipped, delta, coast, river, built, level = shape
        if flipped:
            rows = np.array(flipped, np.int64)
            ice = base.ice.copy()
            ice[rows] = ~ice[rows]
            self.ice = ice
            self.iced = np.flatnonzero(ice & ~base.ice)
            self.freed = np.flatnonzero(base.ice & ~ice)
            self.capacity[:, self.iced] = 0.0
            self.capacity[:, self.freed] = np.maximum(base.capacity_open[:, self.freed], THAW_FLOOR)
            self.river_q = np.where(ice, 0.0, base.river_q_open)
            self.wild_food = np.where(ice, 0.0, base.wild_food)
            self.fish_food = np.where(ice, 0.0, base.fish_food)
            if self.freed.size:                      # (the thawed ground feeds gatherers a little, as tundra does)
                self.wild_food[self.freed] = np.maximum(self.wild_food[self.freed], 0.02)
        if river:
            self._redirect(base, river)
        if delta or coast or level:
            area = base.area_km2.copy()
            for table in (delta, coast):
                for row, ratio in table:
                    area[row] = base.area_km2[row] * ratio
                    self.capacity[:, row] *= ratio
            if level and dry is not None:
                moved = np.flatnonzero(dry != 1.0)
                area[moved] *= dry[moved]
                self.capacity[:, moved] *= dry[moved]
            self.area_km2 = np.maximum(area, 1e-3)

    def _redirect(self, base: "World", river: tuple) -> None:
        """Rivers moved: each listed row flows into a new row; the flow it carries leaves its old course below it and
        joins the new one."""
        down = base.down.copy()
        q = base.river_q_open.copy()
        touched = set()
        for row, new in river:
            flow = q[row]
            for sign, start in ((-1.0, down[row]), (1.0, new)):
                r, steps = int(start), 0
                while r >= 0 and steps < self.size:
                    q[r] = max(0.0, q[r] + sign * flow)
                    touched.add(r)
                    r, steps = int(down[r]) if r != row else -1, steps + 1
            down[row] = new
            touched.add(int(row))
        q[q < 1.0] = 0.0
        self.down = down
        self.river_q_open = q
        self.river_q = np.where(self.ice, 0.0, q)
        self.redirects = np.array(river, np.int64).reshape(-1, 2)
        end = base.river_end.copy()
        for row, new in river:
            if down[new] < 0 and q[new] > 0:
                end[new] = 1 if base.coast[new] else 2
        self.river_end = end
        self.rerivered = np.array(sorted(touched), np.int64)

    def _retravel(self, rows: np.ndarray) -> None:
        """The journey cost of land edges at rows where the ice came or went (travel there takes ice into account)."""
        moved = np.zeros(self.size, bool)
        moved[rows] = True
        a, b = self.edge_src, self.edge_dst
        sel = np.flatnonzero((moved[a] | moved[b]) & ~self.edge_sea & ~self.edge_nav)
        if not sel.size:
            return
        a, b = a[sel], b[sel]
        down = self.down
        river = ((down[a] == b) | (down[b] == a)) & (self.river_q[a] > 0) & (self.river_q[b] > 0)
        steep = (self.slope[a] + self.slope[b]) / 2
        climb = np.abs(self.elevation_m[a] - self.elevation_m[b])
        factor = 1.0 + steep / 12.0 + climb / 500.0 + 2.0 * (self.ice[a] | self.ice[b])
        factor = np.where(river, factor * 0.5, factor)
        self.edge_travel = self.edge_travel.copy()
        self.edge_travel[sel] = self.edge_km[sel] * factor

    def _reriver(self, rows: np.ndarray) -> None:
        """River, barge and journey cost of the land edges at rows whose river changed (moved rivers)."""
        moved = np.zeros(self.size, bool)
        moved[rows] = True
        a, b = self.edge_src, self.edge_dst
        sel = np.flatnonzero((moved[a] | moved[b]) & ~self.edge_sea)
        if not sel.size:
            return
        a, b = a[sel], b[sel]
        down = self.down
        river = ((down[a] == b) | (down[b] == a)) & (self.river_q[a] > 0) & (self.river_q[b] > 0)
        steep = (self.slope[a] + self.slope[b]) / 2
        climb = np.abs(self.elevation_m[a] - self.elevation_m[b])
        factor = 1.0 + steep / 12.0 + climb / 500.0 + 2.0 * (self.ice[a] | self.ice[b])
        factor = np.where(river, factor * 0.5, factor)
        nav = river & (np.minimum(self.river_q[a], self.river_q[b]) >= NAV_Q) & (steep <= NAV_SLOPE)
        factor = np.where(nav, NAV_FACTOR, factor)
        self.edge_travel = self.edge_travel.copy()
        self.edge_travel[sel] = self.edge_km[sel] * factor
        self.edge_nav = self.edge_nav.copy()
        self.edge_nav[sel] = nav

    def _rebuild_edges(self, base: "World"):
        """Edges of the base without those of drowned rows; new short sea hops from rows that the sea now reaches;
        raised pairs made land."""
        sunk, size = self.drowned, self.size
        # coast: the bundle's, and land beside drowned land (over the land edges of the base)
        land = ~base.edge_sea
        near_sunk = np.zeros(size, bool)
        near_sunk[base.edge_src[land & sunk[base.edge_dst]]] = True
        near_sunk &= ~sunk
        self.coast = (base.coast | near_sunk) & ~sunk
        keep = ~(sunk[base.edge_src] | sunk[base.edge_dst])
        a, b = base.edge_src[keep], base.edge_dst[keep]
        sea, km, travel = base.edge_sea[keep], base.edge_km[keep], base.edge_travel[keep]
        nav = base.edge_nav[keep]
        if near_sunk.any():                      # the shores the sea now reaches get their short crossings
            sa, sb = self._sea_hops(a * size + b, only=near_sunk)
            if sa.size:
                hop_km = 6371.0 * np.arccos(np.clip(np.einsum("ij,ij->i", self.xyz[sa], self.xyz[sb]), -1, 1))
                a, b = np.concatenate([a, sa]), np.concatenate([b, sb])
                sea = np.concatenate([sea, np.ones(sa.size, bool)])
                km = np.concatenate([km, hop_km])
                travel = np.concatenate([travel, hop_km * 2.5])
                nav = np.concatenate([nav, np.zeros(sa.size, bool)])
        if self.raised.size:
            ra, rb = self.raised[:, 0], self.raised[:, 1]
            ra, rb = np.concatenate([ra, rb]), np.concatenate([rb, ra])
            pair = ra * size + rb
            was = np.isin(a * size + b, pair)
            a, b, sea, km, travel, nav = a[~was], b[~was], sea[~was], km[~was], travel[~was], nav[~was]
            rkm = 6371.0 * np.arccos(np.clip(np.einsum("ij,ij->i", self.xyz[ra], self.xyz[rb]), -1, 1))
            steep = (self.slope[ra] + self.slope[rb]) / 2
            climb = np.abs(self.elevation_m[ra] - self.elevation_m[rb])
            factor = 1.0 + steep / 12.0 + climb / 500.0 + 2.0 * (self.ice[ra] | self.ice[rb])
            a, b = np.concatenate([a, ra]), np.concatenate([b, rb])
            sea = np.concatenate([sea, np.zeros(ra.size, bool)])
            km = np.concatenate([km, rkm])
            travel = np.concatenate([travel, rkm * factor])
            nav = np.concatenate([nav, np.zeros(ra.size, bool)])
        order = np.argsort(a * size + b, kind="stable")
        key = (a * size + b)[order]
        first = np.ones(key.size, bool)
        first[1:] = key[1:] != key[:-1]
        order = order[first]
        self.edge_src, self.edge_dst, self.edge_sea = a[order], b[order], sea[order]
        self.edge_km, self.edge_travel = km[order], travel[order]
        self.edge_nav = nav[order]
        self.edge_start = np.searchsorted(self.edge_src, np.arange(size + 1))

    def _cells_between(self, pairs: np.ndarray) -> np.ndarray:
        """The bundle's ocean cells on the way between the rows of each raised pair (nearest the great circle)."""
        if pairs.size == 0:
            return np.zeros(0, np.int64)
        b = self.bundle
        ocean = np.array(b["terrain"]) == 0
        sea_cells = np.flatnonzero(ocean)
        sea_xyz = np.asarray(b["xyz"], np.float64)[sea_cells]
        found = set()
        for ra, rb in pairs.tolist():
            lat, lon = self.great_circle(ra, rb, 15.0)
            la, lo = np.radians(lat), np.radians(lon)
            p = np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], 1)
            far = np.cos(2 * SEA_HOP_MAX_KM / 6371.0)
            near = np.flatnonzero(sea_xyz @ p[len(p) // 2] >= far)
            if near.size == 0:
                continue
            dot = p @ sea_xyz[near].T                        # (points, near cells)
            best = np.argmax(dot, axis=1)
            land_dot = p @ self.xyz[[ra, rb]].T
            closer = dot[np.arange(len(p)), best] > land_dot.max(1)   # (the ends lie on land)
            found.update(sea_cells[near[best[closer]]].tolist())
        return np.array(sorted(found), np.int64)

    def ocean_cells(self) -> np.ndarray:
        """bool per bundle cell: open sea now (the bundle's ocean, drowned land, less land risen from the sea)."""
        ocean = np.array(self.bundle["terrain"]) == 0
        if self.base is not self:
            ocean[self.cells[self.drowned]] = True
            ocean[self.risen_cells] = False
        return ocean

    def water_raster(self) -> np.ndarray:
        """The bundle's water raster (0 land, 1 ocean, 2 lake) with drowned land as ocean and risen land as land."""
        if self._raster is None:
            water = np.asarray(self.bundle["raster_water"])
            if self.base is not self:
                change = np.zeros(self.bundle.cells, np.int8)
                change[self.cells[self.drowned]] = 1
                change[self.risen_cells] = 2
                at = change[np.asarray(self.bundle["raster_cell"])]
                water = np.where(at == 1, 1, np.where(at == 2, 0, water)).astype(np.uint8)
            self._raster = water
        return self._raster

    def land_change(self) -> np.ndarray:
        """int8 per bundle cell: 1 land now drowned, 2 sea now risen land, 0 as the bundle has it."""
        change = np.zeros(self.bundle.cells, np.int8)
        if self.base is not self:
            change[self.cells[self.drowned]] = 1
            change[self.risen_cells] = 2
        return change

    # ── seafaring (built on first use) ──
    @property
    def sea_need(self) -> np.ndarray:
        """int8 (E,): the stage of ships each edge needs: 0 on land and over sea hops up to RAFT_KM, else 1."""
        if self._sea_need is None:
            self._sea_need = (self.edge_sea & (self.edge_km > RAFT_KM)).astype(np.int8)
        return self._sea_need

    def shores(self) -> np.ndarray:
        """int64 (L,): the shore (landmass, with the islands boats reach over the sea hops) of each row, labelled by
        its lowest row."""
        return _components(self.size, self.edge_src, self.edge_dst)

    def lanes(self) -> dict:
        """Open-sea lanes between shores that the world's edges do not join, for ships of stage 2 (up to SHIP_KM)
        and 3 (up to OCEAN_KM). A lane runs between two harbours along the great circle and must stay over water
        (the bundle's water raster), but for LANE_LAND of its middle. Each harbour gets lanes to the nearest
        harbours of its LANE_NEAREST nearest other shores and of LANE_BIG more big ones; lanes run both ways.

        Returns {"harbour": rows (H,), "catch": (L,) the harbour whose coast each coastal row belongs to (-1 inland),
        "a", "b": harbour indices of each lane (a < b, sorted), "km", "stage" (int8), "shore": (L,) labels}."""
        if self._lanes is None:
            self._lanes = self._build_lanes() if self.base is self else self._changed_lanes()
        return self._lanes

    def _changed_lanes(self) -> dict:
        """The base world's lanes (so that they keep their numbers), closed (stage 0) where a harbour has drowned;
        coastal rows whose harbour drowned, and drowned rows, belong to none; shores as the land now joins them."""
        base = self.base.lanes()
        sunk = self.drowned
        harbour = base["harbour"]
        lost = sunk[harbour] if harbour.size else np.zeros(0, bool)
        catch = base["catch"].copy()
        has = catch >= 0
        if lost.size:
            catch[has & lost[np.maximum(catch, 0)]] = -1
        catch[sunk] = -1
        stage = base["stage"].copy()
        if stage.size:
            stage[lost[base["a"]] | lost[base["b"]]] = 0
        return {**base, "catch": catch, "stage": stage, "shore": self.shores()}

    def _build_lanes(self) -> dict:
        shore = self.shores()
        coast = np.flatnonzero(self.coast)
        catch = np.full(self.size, -1, np.int64)
        empty = {"harbour": np.zeros(0, np.int64), "catch": catch, "a": np.zeros(0, np.int64),
                 "b": np.zeros(0, np.int64), "km": np.zeros(0), "stage": np.zeros(0, np.int8), "shore": shore}
        if coast.size < 2:
            return empty
        # harbours: per shore, greedily, river mouths first, at least HARBOUR_KM apart
        chord = 2 * np.sin(HARBOUR_KM / 6371.0 / 2)
        order = coast[np.lexsort((coast, -self.river_q[coast]))]
        boxes: dict[tuple, list[int]] = {}
        harbours = []
        near = [(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1)]
        for row in order.tolist():
            p = self.xyz[row]
            key = tuple(np.floor(p / chord).astype(int))
            label = int(shore[row])
            close = [h for d in near for h in boxes.get((label, key[0] + d[0], key[1] + d[1], key[2] + d[2]), ())]
            if close and np.linalg.norm(self.xyz[close] - p, axis=1).min() < chord:
                continue
            boxes.setdefault((label, *key), []).append(row)
            harbours.append(row)
        harbour = np.array(sorted(harbours), np.int64)
        H = harbour.size
        hshore = shore[harbour]
        # each coastal row belongs to the nearest harbour of its shore
        for label in np.unique(hshore).tolist():
            mine = harbour[hshore == label]
            rows = coast[shore[coast] == label]
            dot = self.xyz[rows] @ self.xyz[mine].T
            catch[rows] = np.searchsorted(harbour, mine[np.argmax(dot, axis=1)])
        empty["harbour"], empty["catch"] = harbour, catch
        if np.unique(hshore).size < 2:
            return empty

        # candidate lanes: per harbour, the nearest few harbours of each of its nearest other shores
        area = np.bincount(shore, self.area_km2, minlength=self.size)
        big = area[hshore] >= BIG_KM2
        xyz = self.xyz[harbour]
        reach = np.cos(OCEAN_KM / 6371.0)
        pairs = []
        for i in range(H):
            dot = xyz @ xyz[i]
            j = np.flatnonzero((dot >= reach) & (hshore != hshore[i]))
            if j.size == 0:
                continue
            j = j[np.lexsort((j, -dot[j], hshore[j]))]            # per shore, nearest first
            first = np.ones(j.size, bool)
            first[1:] = hshore[j][1:] != hshore[j][:-1]
            rank = np.arange(j.size) - np.maximum.accumulate(np.where(first, np.arange(j.size), 0))
            heads = j[first]                                       # the nearest harbour of each shore
            byd = heads[np.lexsort((heads, -dot[heads]))]
            nearest = hshore[byd[:LANE_NEAREST]]
            more = byd[big[byd] & ~np.isin(hshore[byd], nearest)][:LANE_BIG]
            pick = np.concatenate([nearest, hshore[more]])
            keep = j[(rank < LANE_TRIES) & np.isin(hshore[j], pick)]
            pairs += [(i, int(k)) for k in keep.tolist()]
        if not pairs:
            return empty
        pairs = np.array(pairs, np.int64)
        ok = self._over_water(harbour[pairs[:, 0]], harbour[pairs[:, 1]])
        km = 6371.0 * np.arccos(np.clip(np.einsum("ij,ij->i", xyz[pairs[:, 0]], xyz[pairs[:, 1]]), -1, 1))
        # per harbour and shore: the nearest lane that stays over water
        i, j, km = pairs[ok, 0], pairs[ok, 1], km[ok]
        order = np.lexsort((j, km, hshore[j], i))
        i, j, km = i[order], j[order], km[order]
        first = np.ones(i.size, bool)
        first[1:] = (i[1:] != i[:-1]) | (hshore[j][1:] != hshore[j][:-1])
        a, b = np.minimum(i[first], j[first]), np.maximum(i[first], j[first])
        key, at = np.unique(a * H + b, return_index=True)
        a, b, km = key // H, key % H, km[first][at]
        stage = np.where(km <= SHIP_KM, 2, 3).astype(np.int8)
        return {**empty, "a": a, "b": b, "km": km, "stage": stage}

    def sea_km(self, row: int) -> tuple[np.ndarray, np.ndarray]:
        """Coastal rows a ship from this row reaches by sea within OCEAN_KM, and how far (km): the shortest way
        through the bundle's ocean cells. (rows ascending, km); empty for a row not on the coast. Remembered per
        row, which only saves time."""
        row = int(row)
        if row not in self._sea_cache:
            self._sea_cache[row] = self._sea_search(row)
        return self._sea_cache[row]

    def _sea_graph(self):
        if self._water is None:
            b = self.bundle
            offsets = np.array(b["neighbor_offsets"], np.int64)
            index = np.array(b["neighbor_index"], np.int64)
            source = np.repeat(np.arange(b.cells), np.diff(offsets))
            ocean = self.ocean_cells()
            xyz = np.array(b["xyz"], np.float64)
            km = 6371.0 * np.arccos(np.clip(np.einsum("ij,ij->i", xyz[source], xyz[index]), -1, 1))
            wet = ocean[source] & ocean[index]
            order = np.argsort(source[wet], kind="stable")
            ws, wd, wk = source[wet][order], index[wet][order], km[wet][order]
            row_of = b.land_row.astype(np.int64)
            dry = row_of >= 0
            dry[self.cells[self.drowned]] = False
            shore = dry[source] & ocean[index]                       # land row -> ocean cell
            self._water = {"src": ws, "dst": wd, "km": wk, "start": np.searchsorted(ws, np.arange(b.cells + 1)),
                           "land": row_of[source[shore]], "sea": index[shore], "land_km": km[shore],
                           "cells": b.cells}
        return self._water

    def sea_path(self, ra: int, rb: int) -> np.ndarray:
        """The bundle's ocean cells (int64, from ra's coast to rb's) along the shortest way by sea between two
        coastal rows that sea_km joins; empty if there is none. For drawing only: the simulation never asks.
        Remembered per pair."""
        key = (int(ra), int(rb))
        if key not in self._path_cache:
            self._path_cache[key] = self._sea_walk(*key)
        return self._path_cache[key]

    def _sea_walk(self, ra: int, rb: int) -> np.ndarray:
        g = self._sea_graph()
        none = np.zeros(0, np.int64)
        dist, first = self._sea_dist(ra)
        if dist is None:
            return none
        end = np.flatnonzero(g["land"] == rb)
        if end.size == 0:
            return none
        reach = dist[g["sea"][end]] + g["land_km"][end]
        if not np.isfinite(reach).any():
            return none
        cell = int(g["sea"][end[np.argmin(reach)]])
        start, dst, km = g["start"], g["dst"], g["km"]
        path = [cell]
        while dist[cell] < first[cell]:                 # walk back downhill until a cell first reached from ra
            e = np.arange(start[cell], start[cell + 1])
            back = dist[dst[e]] + km[e]
            k = int(np.argmin(back))
            if not dist[dst[e[k]]] < dist[cell]:
                break
            cell = int(dst[e[k]])
            path.append(cell)
        return np.array(path[::-1], np.int64)

    def great_circle(self, ra: int, rb: int, step_km: float = 50.0) -> tuple[np.ndarray, np.ndarray]:
        """Points (lat, lon in degrees) every ~step_km along the great circle from row ra to row rb, ends included."""
        a, b = self.xyz[int(ra)], self.xyz[int(rb)]
        theta = float(np.arccos(np.clip(a @ b, -1, 1)))
        n = max(int(np.ceil(6371.0 * theta / step_km)), 1) + 1
        t = np.linspace(0, 1, n)[:, None]
        if theta < 1e-9:
            p = np.repeat(a[None], n, 0)
        else:
            p = (np.sin((1 - t) * theta) * a + np.sin(t * theta) * b) / np.sin(theta)
        p /= np.linalg.norm(p, axis=1, keepdims=True)
        return np.degrees(np.arcsin(np.clip(p[:, 2], -1, 1))), np.degrees(np.arctan2(p[:, 1], p[:, 0]))

    def _sea_dist(self, row: int):
        """Per bundle cell: the km by sea from this row's coast (inf where not reached within OCEAN_KM), and the
        km at which the search started there (inf away from the coast); (None, None) for a row not on the coast."""
        g = self._sea_graph()
        mine = g["land"] == row
        if not mine.any():
            return None, None
        dist = np.full(g["cells"], np.inf)
        np.minimum.at(dist, g["sea"][mine], g["land_km"][mine])
        first = dist.copy()
        front = np.unique(g["sea"][mine])
        start, src, dst, km = g["start"], g["src"], g["dst"], g["km"]
        count = np.diff(start)
        while front.size:
            n = count[front]
            e = np.repeat(start[front] - (np.cumsum(n) - n), n) + np.arange(int(n.sum()))
            cand = dist[src[e]] + km[e]
            ok = (cand < dist[dst[e]]) & (cand <= OCEAN_KM)
            if not ok.any():
                break
            np.minimum.at(dist, dst[e][ok], cand[ok])
            front = np.unique(dst[e][ok])
        return dist, first

    def _sea_search(self, row: int):
        g = self._sea_graph()
        empty = (np.zeros(0, np.int64), np.zeros(0))
        dist, _ = self._sea_dist(row)
        if dist is None:
            return empty
        reach = dist[g["sea"]] + g["land_km"]
        ok = (reach <= OCEAN_KM) & (g["land"] != row)
        if not ok.any():
            return empty
        best = np.full(self.size, np.inf)
        np.minimum.at(best, g["land"][ok], reach[ok])
        rows = np.flatnonzero(np.isfinite(best))
        return rows, best[rows]

    def _over_water(self, ra: np.ndarray, rb: np.ndarray) -> np.ndarray:
        """Whether the great circle between rows ra and rb stays over water (see lanes)."""
        water = self.water_raster()
        height, width = water.shape
        land_km = self.edge_km[~self.edge_sea]
        end_km = float(np.median(land_km)) if land_km.size else 0.0
        out = np.zeros(ra.size, bool)
        for k0 in range(0, ra.size, 1024):
            a, b = self.xyz[ra[k0:k0 + 1024]], self.xyz[rb[k0:k0 + 1024]]
            theta = np.arccos(np.clip(np.einsum("ij,ij->i", a, b), -1, 1))
            km = 6371.0 * theta
            n = int(np.ceil(km.max() / LANE_SAMPLE_KM)) + 1
            t = np.linspace(0, 1, n)[None, :]
            sin = np.maximum(np.sin(theta), 1e-12)[:, None]
            wa = np.sin((1 - t) * theta[:, None]) / sin
            wb = np.sin(t * theta[:, None]) / sin
            p = wa[..., None] * a[:, None, :] + wb[..., None] * b[:, None, :]
            p /= np.linalg.norm(p, axis=2, keepdims=True)
            lat = np.degrees(np.arcsin(np.clip(p[..., 2], -1, 1)))
            lon = np.degrees(np.arctan2(p[..., 1], p[..., 0]))
            y = np.clip(((90 - lat) / 180 * height).astype(np.int64), 0, height - 1)
            x = np.clip(((lon + 180) / 360 * width).astype(np.int64), 0, width - 1)
            land = water[y, x] == 0
            along = t * km[:, None]
            middle = (along > end_km) & (along < km[:, None] - end_km)
            count = middle.sum(1)
            out[k0:k0 + 1024] = (land & middle).sum(1) <= LANE_LAND * np.maximum(count, 1)
        return out


def _ramp(x, a, b):
    return np.clip((x - a) / (b - a), 0.0, 1.0)


def shape_key(shape) -> tuple | None:
    """A hashable form of a land shape ({"ice", "delta", "coast", "river", "built", "sea_m"}), or None where it holds
    nothing: (ice, delta, coast, river, built, sea_m)."""
    if not shape:
        return None
    ice = tuple(sorted(int(r) for r in shape.get("ice", ())))
    delta = tuple(sorted((int(r), float(x)) for r, x in shape.get("delta", ())))
    coast = tuple(sorted((int(r), float(x)) for r, x in shape.get("coast", ())))
    river = tuple(sorted((int(r), int(x)) for r, x in shape.get("river", ())))
    built = tuple(sorted((int(r), int(c)) for r, c in shape.get("built", ())))
    sea = float(shape.get("sea_m", 0.0) or 0.0)
    return (ice, delta, coast, river, built, sea) if (ice or delta or coast or river or built or sea) else None


def _components(size: int, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Connected components of an undirected graph (edges listed both ways), labelled by their lowest node."""
    label = np.arange(size)
    while True:
        low = label.copy()
        np.minimum.at(low, a, label[b])
        low = low[low]
        if np.array_equal(low, label):
            return label
        label = low


def _per_row(a, rows: np.ndarray, cells: int, size: int) -> np.ndarray:
    """An optional array (last axis per bundle cell or per land row) per land row."""
    a = np.asarray(a, np.float64)
    return a[..., rows] if a.shape[-1] == cells and cells != size else a


def _phi(x: np.ndarray) -> np.ndarray:
    """The standard normal distribution function (Abramowitz and Stegun 7.1.26, to 1.5e-7)."""
    z = np.abs(x) / np.sqrt(2.0)
    t = 1.0 / (1.0 + 0.3275911 * z)
    erf = 1.0 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * np.exp(-z * z)
    return 0.5 * (1.0 + np.sign(x) * erf)
