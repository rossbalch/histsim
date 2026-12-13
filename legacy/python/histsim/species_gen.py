"""Peoples made up for one world: a way of life, a build, a few marks on the face, and languages drawn at random.
Their name is not made here: the history names them from their own language when it begins (sim/engine.py)."""

from __future__ import annotations

import random

from . import scenario as S

# (temperature, rain, height) a people of each home is happy in, and what comes with living there
HOMES = (
    ("river lands", [-4, 10, 24, 32], [200, 600, 1800, 3500], [-100, 0, 900, 2500], {"knacks": {"Crops/Food": 1.2}}),
    ("open grassland", [-10, 2, 18, 28], [100, 250, 700, 1200], [0, 200, 1800, 3500],
     {"movement": 1.5, "knacks": {"Animals/Mount": 1.4}}),
    ("deserts", [10, 20, 32, 42], [0, 50, 350, 900], [-100, 0, 1200, 2800], {"knacks": {"Minerals/Stone": 1.2}}),
    ("rainforest", [16, 22, 30, 36], [1200, 1800, 4000, 7000], [-50, 0, 900, 2000],
     {"knacks": {"Crops/Medicine": 1.4, "Natural Resources/Wood": 1.2}}),
    ("marshes", [0, 12, 26, 34], [600, 1000, 2800, 5000], [-100, -20, 200, 700], {"knacks": {"Crops/Food": 1.2}}),
    ("high mountains", [-14, -2, 16, 26], [100, 400, 1800, 3500], [500, 1500, 3500, 5500],
     {"delving": 0.7, "movement": 0.6, "knacks": {"Minerals/Metal": 1.3, "Minerals/Stone": 1.3}}),
    ("the cold north and south", [-25, -10, 8, 18], [50, 200, 900, 1800], [-50, 0, 1200, 3000], {"warlike": 1.2}),
    ("cool woodland", [-6, 6, 18, 28], [500, 900, 2000, 3500], [-50, 0, 1200, 2800],
     {"knacks": {"Natural Resources/Wood": 1.3}}),
    ("coasts and islands", [-2, 12, 26, 34], [300, 800, 2500, 4500], [-100, 0, 200, 800],
     {"seafaring": 1.5, "knacks": {"Sea": 1.5}}),
)
LIVES = ((35, 1.5), (50, 1.2), (70, 1.0), (110, 0.75), (200, 0.55), (320, 0.45))      # (lifespan, growth)
BUILDS = ("human", "stout", "slender", "broad")
HEAD = ("horns", "ram_horns", "antlers", "crest", "feathers", None, None)
EARS = ("pointed_ears", "long_ears", None, None)
FACE = ("tusks", "brow_ridge", "third_eye", "slit_eyes", "markings", "scales", "mane")
MOST = 6


def _one(r: random.Random, number: int) -> dict:
    where, temp, rain, height, extra = r.choice(HOMES)
    shift, wetter = r.randint(-2, 2), r.uniform(0.85, 1.15)
    lifespan, growth = r.choice(LIVES)
    founders = r.choice((1, 2, 2, 3))
    marks = [m for m in (r.choice(HEAD), r.choice(EARS)) if m]
    marks += r.sample(FACE, 1 if len(marks) > 1 else 2)
    hued = r.random() < 0.55
    row = {"id": f"unique{r.randrange(16 ** 6):06x}", "name": f"Unique people {number}", "unique": True, "fantasy": True,
           "about": f"At home in {where}.", "body": r.choice(BUILDS), "marks": marks,
           "temperature_c": [t + shift for t in temp], "rain_mm": [int(round(v * wetter, -1)) for v in rain],
           "elevation_m": list(height), "growth": growth, "lifespan": lifespan,
           "movement": round(r.uniform(0.6, 1.3), 2),
           "clearing": round(r.uniform(0.05, 0.4) if "wood" in where or "forest" in where else r.uniform(0.3, 1.6), 2), "farming": round(r.uniform(0.4, 1.2), 2),
           "warlike": round(r.uniform(0.7, 1.3), 2), "magic_affinity": round(r.uniform(0.05, 0.9), 2),
           "delving": round(r.uniform(0.0, 0.25), 2), "founders": founders,
           "hues": list(S.HUES) if hued else [], "hue_chance": 0.7 if hued else 0.0,
           "foundations": [S.RANDOM_FOUNDATION] * founders}
    for key, value in extra.items():
        row[key] = dict(value) if isinstance(value, dict) else value
    if growth < 0.8:                       # few and slow: they make realms of smaller towns, and fall out less
        row.update(found_size=0.3, found_farming=0.0, unity=0.2, span=0.6)
    return row


def unique(count: int, seed: int) -> list[dict]:
    """`count` made-up peoples (the same seed, the same peoples)."""
    r = random.Random(int(seed))
    return [_one(r, k + 1) for k in range(max(0, min(MOST, int(count))))]
