"""Reads a world bundle (docs/reference/bundle-format.md) and checks that it hangs together."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

FORMAT, VERSION = "histsim-world", 1
DTYPES = {"uint8": "<u1", "int16": "<i2", "int32": "<i4", "float16": "<f2", "float32": "<f4"}

# key: (dtype, shape in the letters of the format document)
REQUIRED = {
    "xyz": ("float32", ("N", 3)),
    "lat": ("float32", ("N",)),
    "lon": ("float32", ("N",)),
    "area_km2": ("float32", ("N",)),
    "neighbor_offsets": ("int32", ("N+1",)),
    "neighbor_index": ("int32", ("M",)),
    "terrain": ("uint8", ("N",)),
    "land_cells": ("int32", ("L",)),
    "elevation_m": ("float32", ("N",)),
    "relief_m": ("float32", ("N",)),
    "lake_fraction": ("float32", ("N",)),
    "river_q": ("float32", ("N",)),
    "river_to": ("int32", ("N",)),
    "temp_c": ("float32", (12, "N")),
    "precip_mm": ("float32", (12, "N")),
    "koppen": ("uint8", ("N",)),
    "soil": ("float32", ("N",)),
    "flood": ("float32", ("N",)),
    "canal": ("float32", ("N",)),
    "wetland": ("float32", ("N",)),
    "pasture": ("float32", ("N",)),
    "slope_m_per_km": ("float32", ("N",)),
    "rock": ("uint8", ("N",)),
    "boundary": ("uint8", ("N",)),
    "volcano": ("float32", ("N",)),
    "capacity": ("float32", ("C", 16, "L")),
    "staple": ("uint8", ("L",)),
    "lifestyle": ("uint8", ("L",)),
    "raster_cell": ("int32", ("H", "W")),
    "raster_elevation_m": ("int16", ("H", "W")),
    "raster_water": ("uint8", ("H", "W")),
    "river_start": ("int32", ("K+1",)),
    "river_lat": ("float32", ("P",)),
    "river_lon": ("float32", ("P",)),
    "river_flow": ("float32", ("P",)),
}
OPTIONAL = {
    "wind_u": ("float32", (12, "N")),
    "wind_v": ("float32", (12, "N")),
    "resource": ("float32", ("R", "N")),
    "land_km2": ("float32", ("N",)),
    # land side (docs/reference/land-side.md): all optional; the simulator falls back to proxies where they are missing
    "gem": ("float32", ("G", "N")),
    "stone": ("float32", ("S", "N")),
    "resource_reach": ("float32", ("Q", "N")),
    "rock_age_myr": ("int16", ("N",)),
    "cover_km": ("float32", ("N",)),
    "exhum_km": ("float32", ("N",)),
    "wild_food": ("float32", ("L",)),
    "fish_food": ("float32", ("L",)),
    "river_end": ("uint8", ("N",)),
    "coast": ("uint8", ("N",)),
    "ice_share": ("float32", ("N",)),
    # round 5 (docs/reference/bundle-format.md, "Climate states, deposit size, shelf and planet"): optional, readers fall back
    "temp_states": ("float32", ("KS", "L")),
    "rain_states": ("float32", ("KS", "L")),
    "state_dt": ("float32", ("KS",)),
    "deposit_size": ("float32", ("L",)),
    "shelf_depth_m": ("float32", ("L",)),
}
# the planet a bundle without manifest "planet" was made for: Earth's radius and tilt, the history's own sea
EARTH_PLANET = {"radius_km": 6371.0, "water_level": None, "tilt_deg": 23.4}
# the climate a bundle without manifest "climate" was made with: the controls at 0, Orogen's own settings (round 6,
# docs/reference/bundle-format.md "Climate controls")
DEFAULT_CLIMATE = {"temperature": 0.0, "rainfall": 0.0, "drawn": None, "greenhouse_wm2": 0.0, "precip_scale": 1.0, "shape": 1.5}
# optional arrays with one row per legend entry: key -> legend
ROW_LEGENDS = {"resource": "resource", "gem": "gem", "stone": "stone", "resource_reach": "resource_reach"}


class BundleError(Exception):
    """The bundle is missing, incomplete or inconsistent."""


class Bundle:
    """One exported world. Arrays are read-only memory maps, reached as bundle["temp_c"]."""

    def __init__(self, folder: Path | str):
        self.folder = Path(folder)
        path = self.folder / "manifest.json"
        if not path.is_file():
            raise BundleError(f"no world bundle at {self.folder} (manifest.json is missing)")
        try:
            self.manifest = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise BundleError(f"cannot read {path}: {error}") from error
        m = self.manifest
        if m.get("format") != FORMAT or m.get("version") != VERSION:
            raise BundleError(f"{path} is not a {FORMAT} version {VERSION} bundle")
        for key in ("cells", "land_cells", "raster", "arrays", "legends", "climate_cases", "base_case"):
            if key not in m:
                raise BundleError(f"{path} has no '{key}'")
        self.sizes = {"N": m["cells"], "N+1": m["cells"] + 1, "L": m["land_cells"],
                      "H": m["raster"]["height"], "W": m["raster"]["width"],
                      "C": len(m["climate_cases"])}
        self.arrays: dict[str, np.ndarray] = {}
        for key, spec in REQUIRED.items():
            if key not in m["arrays"]:
                raise BundleError(f"the bundle lacks the array '{key}'")
            self.arrays[key] = self._open(key, *spec)
        for key, spec in OPTIONAL.items():
            if key in m["arrays"]:
                self.arrays[key] = self._open(key, *spec)
        self.land_row = np.full(self.cells, -1, np.int32)      # cell number -> row in the land arrays
        land = self["land_cells"]
        if land.size and (land.min() < 0 or land.max() >= self.cells):
            raise BundleError("land_cells names a cell that does not exist")
        self.land_row[land] = np.arange(land.size, dtype=np.int32)

    def _open(self, key: str, dtype: str, shape: tuple) -> np.ndarray:
        entry = self.manifest["arrays"][key]
        actual = tuple(int(n) for n in entry["shape"])
        if entry["dtype"] != dtype:
            raise BundleError(f"'{key}' is {entry['dtype']}, expected {dtype}")
        if len(actual) != len(shape):
            raise BundleError(f"'{key}' has shape {actual}, expected {shape}")
        for got, want in zip(actual, shape):
            if isinstance(want, int):
                expected = want
            else:                       # a size set by the manifest, or by the first array that uses it
                expected = self.sizes.setdefault(want, got)
            if got != expected:
                raise BundleError(f"'{key}' has shape {actual}: expected {want} = {expected}")
        name = entry["file"]
        if Path(name).name != name:
            raise BundleError(f"'{key}' names a file outside the bundle")
        path = self.folder / name
        kind = np.dtype(DTYPES[dtype])
        want_bytes = int(np.prod(actual, dtype=np.int64)) * kind.itemsize
        if not path.is_file() or path.stat().st_size != want_bytes:
            have = path.stat().st_size if path.is_file() else "missing"
            raise BundleError(f"{name}: {have} bytes, expected {want_bytes}")
        if want_bytes == 0:
            return np.empty(actual, kind)
        return np.memmap(path, dtype=kind, mode="r", shape=actual)

    def __getitem__(self, key: str) -> np.ndarray:
        return self.arrays[key]

    def __contains__(self, key: str) -> bool:
        return key in self.arrays

    @property
    def cells(self) -> int:
        return self.manifest["cells"]

    @property
    def planet(self) -> dict:
        """{"radius_km", "water_level", "tilt_deg"} (and "ocean_share" when exported); Earth's for older bundles."""
        got = dict(EARTH_PLANET)
        got["radius_km"] = float(self.manifest.get("radius_km", got["radius_km"]))
        got.update(self.manifest.get("planet") or {})
        return got

    @property
    def climate(self) -> dict:
        """{"temperature", "rainfall" (-1..1), "drawn" ({"temperature", "rainfall"} or None), "greenhouse_wm2",
        "precip_scale", "shape"}: the climate controls the world was exported with; the controls at 0 for older bundles."""
        got = dict(DEFAULT_CLIMATE)
        got.update(self.manifest.get("climate") or {})
        return got

    @property
    def sea_level_m(self) -> float:
        """How far the bundle's sea stands above the history's own (heights are measured from the bundle's sea); 0 for older bundles."""
        return float(self.manifest.get("sea_level_m", 0.0) or 0.0)

    def neighbours(self, cell: int) -> np.ndarray:
        start, end = self["neighbor_offsets"][cell:cell + 2]
        return self["neighbor_index"][start:end]

    def check(self) -> list[str]:
        """Deeper consistency checks. Returns the problems found (empty when sound)."""
        problems: list[str] = []

        def bad(condition, message):
            if condition:
                problems.append(message)

        n = self.cells
        offsets, index = self["neighbor_offsets"], self["neighbor_index"]
        bad(offsets[0] != 0 or offsets[-1] != index.size or np.any(np.diff(offsets) < 0),
            "neighbor_offsets do not describe neighbor_index")
        bad(index.size and (index.min() < 0 or index.max() >= n), "neighbor_index out of range")
        if problems:
            return problems
        source = np.repeat(np.arange(n, dtype=np.int64), np.diff(offsets))
        pairs = source * n + index
        bad(not np.array_equal(np.sort(pairs), np.sort(index.astype(np.int64) * n + source)),
            "neighbours are not symmetric")

        area = float(self["area_km2"].sum(dtype=np.float64))
        sphere = 4 * np.pi * self.manifest.get("radius_km", 6371) ** 2
        bad(abs(area / sphere - 1) > 0.02, f"cell areas sum to {area:.3g} km2, the planet is {sphere:.3g}")
        bad(not np.array_equal(self["land_cells"], np.flatnonzero(self["terrain"] == 1)),
            "land_cells does not match terrain")

        for key in ("temp_c", "precip_mm", "capacity", "elevation_m", "river_q"):
            bad(not np.isfinite(self[key]).all(), f"{key} holds values that are not numbers")
        bad(self["precip_mm"].min() < 0, "precip_mm is negative somewhere")
        bad(self["capacity"].size and self["capacity"].min() < 0, "capacity is negative somewhere")

        down = self["river_to"].astype(np.int64)
        if down.min() < -1 or down.max() >= n:
            problems.append("river_to out of range")
        else:
            has = np.flatnonzero(down >= 0)
            bad(not np.isin(has * n + down[has], pairs).all(), "river_to points past a neighbour")
            # a cycle never reaches an end: follow every link by pointer doubling
            end = np.append(np.where(down >= 0, down, n), n)
            for _ in range(n.bit_length() + 1):
                end = end[end]
            bad(np.any(end != n), "river_to contains a cycle")

        raster = self["raster_cell"]
        bad(raster.min() < 0 or raster.max() >= n, "raster_cell out of range")
        start = self["river_start"]
        bad(start[0] != 0 or start[-1] != self["river_lat"].size or np.any(np.diff(start) < 0),
            "river_start does not describe the river points")
        for key, legend in (("koppen", "koppen"), ("rock", "rock"), ("boundary", "boundary"),
                            ("staple", "staple"), ("lifestyle", "lifestyle")):
            size = len(self.manifest["legends"].get(legend, []))
            bad(self[key].size and self[key].max() >= size, f"{key} has codes beyond its legend")
        for key, legend in ROW_LEGENDS.items():
            if key in self:
                bad(self[key].shape[0] != len(self.manifest["legends"].get(legend, [])),
                    f"{key} rows do not match its legend")
        for key in ("gem", "stone", "resource_reach", "cover_km", "wild_food", "fish_food", "ice_share"):
            if key in self:
                bad(not np.isfinite(self[key]).all() or self[key].min() < 0, f"{key} holds values that are negative or not numbers")
        for key in ("temp_states", "rain_states", "state_dt", "deposit_size", "shelf_depth_m"):
            if key in self:
                bad(not np.isfinite(self[key]).all(), f"{key} holds values that are not numbers")
        if "rain_states" in self:
            bad(self["rain_states"].min() < 0, "rain_states is negative somewhere")
        if "deposit_size" in self:
            bad(self["deposit_size"].min() < 0 or self["deposit_size"].max() > 1, "deposit_size is outside 0 to 1")
        if "shelf_depth_m" in self:
            bad(self["shelf_depth_m"].min() < 0, "shelf_depth_m is negative somewhere")
        if "temp_states" in self:
            bad("state_dt" not in self or "rain_states" not in self, "temp_states without state_dt and rain_states")
            if "state_dt" in self:
                dt = np.asarray(self["state_dt"])
                bad(np.any(np.diff(dt) < 0), "state_dt is not in rising order")
                zero = np.flatnonzero(dt == 0)
                bad(zero.size != 1, "state_dt has no single 0 state (the bundle's own climate)")
                if zero.size == 1 and self["land_cells"].size:
                    year = self["temp_c"][:, self["land_cells"]].mean(axis=0, dtype=np.float64)
                    bad(np.abs(self["temp_states"][zero[0]] - year).max() > 0.01, "the 0 climate state is not temp_c's year")
        planet = self.manifest.get("planet")
        if planet is not None:
            bad(not isinstance(planet, dict) or not {"radius_km", "water_level", "tilt_deg"} <= set(planet),
                "manifest planet lacks radius_km, water_level or tilt_deg")
            if isinstance(planet, dict) and "radius_km" in planet:
                bad(abs(float(planet["radius_km"]) - float(self.manifest.get("radius_km", 6371))) > 1e-6,
                    "manifest planet.radius_km differs from radius_km")
        climate = self.manifest.get("climate")
        if climate is not None:
            keys = set(DEFAULT_CLIMATE)
            bad(not isinstance(climate, dict) or not keys <= set(climate), "manifest climate lacks one of " + ", ".join(sorted(keys)))
            if isinstance(climate, dict) and keys <= set(climate):
                for key in ("temperature", "rainfall"):
                    value = climate[key]
                    bad(not isinstance(value, (int, float)) or not -1 <= value <= 1, f"manifest climate.{key} is not a number from -1 to 1")
                drawn = climate["drawn"]
                bad(drawn is not None and (not isinstance(drawn, dict) or any(
                    drawn.get(k) is not None and drawn.get(k) != climate[k] for k in ("temperature", "rainfall"))),
                    "manifest climate.drawn differs from the climate's values")
                bad(not isinstance(climate["precip_scale"], (int, float)) or climate["precip_scale"] < 0, "manifest climate.precip_scale is negative")
        if "river_end" in self:
            bad(self["river_end"].max() > 2, "river_end has codes beyond 2")
        base = self.manifest["base_case"]
        bad(not 0 <= base < len(self.manifest["climate_cases"]), "base_case out of range")
        return problems
