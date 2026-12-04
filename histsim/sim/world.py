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


class World:
    """Fixed for a run. Arrays are read-only by agreement.

    Per land row (L): cells, lat, lon, xyz (L,3), area_km2 (dry ground), temp_year, temp_cold, temp_warm (°C),
    rain_year (mm), rain_driest (mm in the driest month), elevation_m, slope (m/km), river_q (m3/s; 0 on ice),
    coast (bool), ice (bool), soil, flood, canal, wetland, pasture (0…1), volcano.
    capacity[m, L]: people per km2 the land could feed with technique mask m (bit0 flood, 1 canal, 2 terrace,
    3 raised), pre-industrial potential; 0 on ice.

    Neighbours, as directed edges sorted by source (CSR): edge_start (L+1), edge_src, edge_dst (E),
    edge_km (E), edge_sea (E, bool: a hop over water), edge_travel (E): the effort of the journey in "easy
    kilometres" — distance made longer by mountains, ice and water, shorter along rivers. Every edge exists
    in both directions with the same km and travel.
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
        self.river_q = np.where(self.ice, 0.0, np.array(bundle["river_q"][rows], np.float64))
        for key in ("soil", "flood", "canal", "wetland", "pasture", "volcano"):
            setattr(self, key, np.array(bundle[key][rows], np.float64))
        base = bundle.manifest["base_case"]
        self.capacity = np.array(bundle["capacity"][base], np.float64)
        self.capacity[:, self.ice] = 0.0
        self._edges()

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
        factor = np.where(sea, 2.5, factor)
        self.edge_src, self.edge_dst, self.edge_sea, self.edge_km = a, b, sea, km
        self.edge_travel = km * factor
        self.edge_start = np.searchsorted(a, np.arange(size + 1))

    def _sea_hops(self, taken: np.ndarray):
        """Pairs of coastal land rows within a short voyage of each other that are not neighbours: each coast's
        few nearest, then made two-way."""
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
            others = [j for d in near for j in boxes.get((key[0] + d[0], key[1] + d[1], key[2] + d[2]), ())]
            others = np.array(others)
            for i in members:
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
