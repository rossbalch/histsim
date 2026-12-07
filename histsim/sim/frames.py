"""What a recorded frame holds of the economy, the realms' money, the characters and the climate, so that the viewer can
show a past year without re-running the history. Every part is compact and left out where its scenario part is off.
Frames made by older runs lack these keys: readers must treat each as optional.

    "econ":  wealth (uint8, 0..255) and technologies known, per living place in the order of frame["places"]["id"]:
             know (uint8 [places, ceil(T/8)], bit i of the row is technology i, packbits big-endian), know_n (uint8 count),
             tech_places (uint16 [T], places knowing each), ways (how each was first learned) and lost; and `hinterland`,
             zlib bytes of a uint16 per land row: the position in the living list of the place whose hinterland the row
             is (65535: none), which paints the wealth layer.
    "polit": per standing realm, in the order of frame["realms"]["realms"]: id (int32), regime and stance (uint8 index in
             politics.REGIMES / STANCES), treasury in years of income (float16, NaN where no income), flags (bit 0 bankrupt).
    "chars": every card (score at or above CARD_MIN) at that year: id (int32), rarity (uint8, index in `RARITY` from the
             lowest), alive (uint8), score (float16); the totals as `Characters.summary` gives them; the latest deeds.
    "clim":  float32 [2], the anomaly of the year: degrees and share of rain.
"""

from __future__ import annotations

import copy
import zlib

import numpy as np

DEEDS_KEPT = 12              # latest deeds a frame remembers
DEED_WINDOW = 50             # ... of this many years back (a frame is made every `snapshot_every` years)


def extras(sim) -> dict:
    """The keys to add to `Simulation.frame()`. Reads only; never draws a random number."""
    out: dict = {}
    if sim.economy is not None:
        out["econ"] = _econ(sim)
    if sim.kingdoms and sim.realms.politics is not None:
        out["polit"] = _polit(sim)
    if sim.characters is not None:
        out["chars"] = _chars(sim)
    if sim.climate is not None:
        out["clim"] = np.array(sim.climate.anomaly(sim.year), np.float32)
    return out


def _econ(sim) -> dict:
    eco = sim.economy
    ids = sim.settlements.living_ids().astype(np.int64)
    T = len(eco.techs)
    have = eco.known.shape[1]
    ok = ids < have
    known = np.zeros((T, ids.size), bool)
    known[:, ok] = eco.known[:, ids[ok]]
    wealth = np.full(ids.size, 0.5)
    wealth[ok] = eco.wealth[ids[ok]]
    hinterland = None
    territory = getattr(sim.trade, "territory", None) if sim.trade else None
    if territory is not None and ids.size < 65535:
        territory = np.asarray(territory, np.int64)
        at = np.full(territory.size, 65535, np.uint16)
        order = np.argsort(ids)
        pos = np.searchsorted(ids[order], np.maximum(territory, 0))
        pos = np.minimum(pos, max(ids.size - 1, 0))
        hit = (territory >= 0) & (ids.size > 0)
        if ids.size:
            hit &= ids[order][pos] == territory
            at[hit] = order[pos[hit]].astype(np.uint16)
        hinterland = zlib.compress(at.tobytes(), 1)
    return {"wealth": np.round(np.clip(wealth, 0, 1) * 255).astype(np.uint8), "hinterland": hinterland,
            "know": np.packbits(known.T, axis=1), "know_n": known.sum(axis=0).astype(np.uint8),
            "tech_places": known.sum(axis=1).astype(np.uint16),
            "ways": copy.deepcopy(eco.counts), "lost": int(getattr(eco, "lost", 0))}


def _polit(sim) -> dict:
    from .politics import REGIMES, STANCES
    regimes, stances = list(REGIMES), list(STANCES)
    pol = sim.realms.politics
    ids, regime, stance, years, flags = [], [], [], [], []
    for r in sim.realms.realm_list:
        if r["ended"] is not None or "regime" not in r:
            continue
        y = pol.years(r)
        ids.append(r["id"])
        regime.append(regimes.index(r["regime"]))
        stance.append(stances.index(r["stance"]))
        years.append(np.nan if y is None else y)
        flags.append(1 if r.get("bankrupt") else 0)
    return {"id": np.array(ids, np.int32), "regime": np.array(regime, np.uint8), "stance": np.array(stance, np.uint8),
            "treasury": np.clip(np.array(years, np.float64), -60000, 60000).astype(np.float16),
            "flags": np.array(flags, np.uint8)}


def _chars(sim) -> dict:
    from . import characters as C
    chars = sim.characters
    floors = [f for f, _ in reversed(C.RARITY)]            # lowest first
    ids, rarity, alive, score = [], [], [], []
    by_rarity, by_calling, recent = {}, {}, []
    since = sim.year - DEED_WINDOW
    for c in chars.people:
        if c["score"] >= C.CARD_MIN:
            r = max(i for i, f in enumerate(floors) if c["score"] >= f)
            ids.append(c["id"])
            rarity.append(r)
            alive.append(1 if c["died"] is None else 0)
            score.append(c["score"])
            name = C.RARITY[len(floors) - 1 - r][1]
            by_rarity[name] = by_rarity.get(name, 0) + 1
            by_calling[c["calling"]] = by_calling.get(c["calling"], 0) + 1
        for d in c["deeds"]:
            if d["year"] > since:
                recent.append((d["year"], c["id"], d["kind"], d["text"]))
    recent.sort(key=lambda x: (x[0], x[1]))
    return {"id": np.array(ids, np.int32), "rarity": np.array(rarity, np.uint8), "alive": np.array(alive, np.uint8),
            "score": np.array(score, np.float16),
            "summary": {"characters": len(chars.people), "cards": len(ids), "rarity": by_rarity, "callings": by_calling,
                        "bonds": len(chars.bonds)},
            "deeds": [{"year": y, "id": i, "kind": k, "text": t} for y, i, k, t in recent[-DEEDS_KEPT:]]}
