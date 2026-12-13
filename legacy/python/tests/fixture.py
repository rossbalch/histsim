"""A tiny made-up world bundle, so the reader and viewer can be tested without Orogen."""

import json
from pathlib import Path

import numpy as np


def make(folder: Path, width: int = 36, height: int = 18, raster: int = 4, volcano: bool = False,
         islands: bool = False) -> Path:
    """With volcano, one active volcano (0.9) stands on land near 25 N 15 E, its neighbours a little active.
    With islands, two islands lie east of the continent: one 85-95 E, 30-50 N (about 750-950 km of open sea away,
    nearer in the north: sailing ships), the other 95-105 E, 15 S-0 (about 2,000 km away: ocean-going ships).
    Use them with width=72, height=36 (5-degree cells)."""
    folder.mkdir(parents=True, exist_ok=True)
    n = width * height
    lat = np.repeat(90 - (np.arange(height) + 0.5) * 180 / height, width).astype("f4")
    lon = np.tile(-180 + (np.arange(width) + 0.5) * 360 / width, height).astype("f4")
    la, lo = np.radians(lat), np.radians(lon)
    xyz = np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], axis=1).astype("f4")
    area = np.cos(la)
    area = (area / area.sum() * 4 * np.pi * 6371 ** 2).astype("f4")
    offsets, index = [0], []
    for c in range(n):
        y, x = divmod(c, width)
        near = [y * width + (x - 1) % width, y * width + (x + 1) % width]
        near += [c + d for d, ok in ((-width, y > 0), (width, y < height - 1)) if ok]
        index += near
        offsets.append(len(index))
    terrain = ((np.abs(lon) < 80) & (np.abs(lat) < 60)).astype("u1")
    if islands:
        terrain |= ((lon > 85) & (lon < 95) & (lat > 30) & (lat < 50)).astype("u1")
        terrain |= ((lon > 95) & (lon < 105) & (lat > -15) & (lat < 0)).astype("u1")
    land = np.flatnonzero(terrain).astype("i4")
    river_to = np.full(n, -1, "i4")
    row = height // 2
    path = [row * width + x for x in range(width // 2, width // 2 + 6)]
    river_to[path[:-1]] = path[1:]
    river_q = np.zeros(n, "f4")
    river_q[path] = np.linspace(100, 2000, len(path))
    months = np.arange(12)[:, None]
    temp = (27 - 0.5 * np.abs(lat)[None, :] + 8 * np.cos(2 * np.pi * (months - 6) / 12) * np.sin(la)[None, :]).astype("f4")
    rain = np.broadcast_to(80 + 60 * np.cos(2 * la)[None, :], (12, n)).astype("f4")
    cases = [{"dT": d, "p_scale": p} for d in (-6, -3, 0, 2) for p in (0.5, 0.75, 1.0, 1.25)]
    capacity = np.empty((16, 16, land.size), "f4")
    for c, case in enumerate(cases):
        for m in range(16):
            capacity[c, m] = 10 * case["p_scale"] * (1 + case["dT"] / 20) * (1 + bin(m).count("1") / 4)
    big_h, big_w = height * raster, width * raster
    raster_cell = np.repeat(np.repeat(np.arange(n, dtype="i4").reshape(height, width), raster, 0), raster, 1)
    water = np.where(terrain[raster_cell] == 1, 0, 1).astype("u1")
    elevation = np.where(terrain == 1, 300 + 1000 * np.abs(np.sin(3 * lo)), -3000).astype("f4")

    zeros = np.zeros(n, "f4")
    active = zeros.copy()
    if volcano:
        vent = int(np.argmin((lat - 25) ** 2 + (lon - 15) ** 2))
        active[index[offsets[vent]:offsets[vent + 1]]] = 0.3
        active[vent] = 0.9
    arrays = {
        "xyz": xyz, "lat": lat, "lon": lon, "area_km2": area,
        "neighbor_offsets": np.array(offsets, "i4"), "neighbor_index": np.array(index, "i4"),
        "terrain": terrain, "land_cells": land, "elevation_m": elevation, "relief_m": zeros,
        "lake_fraction": zeros, "river_q": river_q, "river_to": river_to, "temp_c": temp, "precip_mm": rain,
        "wind_u": np.full((12, n), 3, "f4"), "wind_v": np.zeros((12, n), "f4"),
        "koppen": terrain.copy(), "soil": terrain * np.float32(0.5), "flood": zeros, "canal": zeros,
        "wetland": zeros, "pasture": zeros, "slope_m_per_km": zeros, "rock": terrain.copy(),
        "boundary": np.zeros(n, "u1"), "volcano": active,
        "resource": np.zeros((1, n), "f4"), "capacity": capacity,
        "staple": np.ones(land.size, "u1"), "lifestyle": np.ones(land.size, "u1"),
        "raster_cell": raster_cell, "raster_elevation_m": elevation[raster_cell].astype("i2"), "raster_water": water,
        "river_start": np.array([0, len(path)], "i4"), "river_lat": lat[path], "river_lon": lon[path],
        "river_flow": river_q[path],
    }
    manifest = {
        "format": "histsim-world", "version": 1, "name": "fixture", "radius_km": 6371,
        "cells": n, "land_cells": int(land.size), "raster": {"width": big_w, "height": big_h},
        "generator": {}, "techniques": ["flood", "canal", "terrace", "raised"],
        "climate_cases": cases, "base_case": 10,
        "legends": {"koppen": ["Ocean", "Cfb"], "rock": ["none", "granite"], "boundary": ["none"],
                    "staple": ["none", "wheat"], "lifestyle": ["none", "farming"], "resource": ["copper"]},
        "hotspots": [{"lat": 10, "lon": 20, "strength": 1, "name": "test"}], "notes": ["made-up test world"],
        "arrays": {},
    }
    for key, array in arrays.items():
        array = np.ascontiguousarray(array)
        array.tofile(folder / f"{key}.bin")
        manifest["arrays"][key] = {"file": f"{key}.bin", "dtype": array.dtype.name, "shape": list(array.shape)}
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    return folder
