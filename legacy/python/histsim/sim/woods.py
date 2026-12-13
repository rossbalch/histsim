"""Woods: how much of each place's woodland has been cleared, and what that costs. Farmers clear fields and pasture,
and everyone takes some timber and fuel; each people at its own rate (the species' `clearing`). Land left alone grows
back, more slowly than it was cleared.

Cleared share heads for 1 - exp(-(taken km² per km² of land)), where each person takes their species' `clearing` times
FIELD_KM2 if they farm, or FUEL_KM2 if they gather.

Where woods would stand (a forest climate with rain enough), clearing them:
  - leaves less to forage and hunt, for everyone (FORAGE_LOST);
  - leaves a woodland people (one that fells little itself) less to live on altogether (HOME_LOST);
  - leaves less timber and fuel to the towns (sim/economy.py) and less to build ships of (sim/seafaring.py);
  - gives a woodland realm a cause for war against whoever felled the woods at its border (sim/realms.py).
These are lasting states of the land, not hard years: they change what a place can feed, and kill nobody outright.
(Woodland folk under no realm also raid the towns that cleared their woods: sim/raids.py.)
"""

from __future__ import annotations

import numpy as np

from .parts import Part

FIELD_KM2 = 0.2          # land a farmer keeps open (fields, fallow, pasture, timber), at clearing 1
FUEL_KM2 = 0.01          # ... and a gatherer (fire and fuel)
CLEAR_YEARS = 40.0       # time constant of felling
REGROW_YEARS = 150.0     # ... and of the woods coming back

WOOD_RAIN = 300.0        # mm a year from which a forest climate carries woods (the maps use the same rule: web/lore.js)
FORAGE_LOST = 0.5        # share of foraging lost where the woods are all gone
HOME_LOST = 0.5          # ... and of all support, for a people wholly of the woods
WOODLAND_BELOW = 0.6     # a people clearing less than this lives off the woods, the more so the less it clears
WOODLAND = 0.5           # need from which a people counts as a woodland people (clearing 0.3 or less)

TELL_EVERY = 10          # years between looks for something worth telling
BARE, GROWN = 0.5, 0.25  # a realm's woods are "gone" above BARE cleared, and "back" below GROWN
REALM_KM2 = 20000.0      # ... if it had at least this much woodland
HOME_PEOPLE = 200.0      # a woodland people counts as living in a place from this many


class Woods(Part):
    name = "woods"

    def __init__(self, world, scenario, seed: int):
        self.world, self.scenario, self.seed = world, scenario, int(seed)
        self.rate = np.array([s["clearing"] for s in scenario.species], float)
        self.need = np.clip((WOODLAND_BELOW - self.rate) / WOODLAND_BELOW, 0.0, 1.0)     # how much of the woods
        self.cleared = np.zeros(world.size, np.float32)
        self.told: dict = {}                                # what has been told and still holds (see _tell)
        legend = world.bundle.manifest["legends"]["koppen"]
        forest = np.array([name[:1] in "ACD" for name in legend])
        kind = np.array(world.bundle["koppen"][world.cells], np.int64)
        self.wooded = forest[np.clip(kind, 0, forest.size - 1)] & (world.rain_year > WOOD_RAIN)

    def gone(self) -> np.ndarray:
        """(L,) share of each place that had woods and has lost them; 0 where none would grow."""
        return np.where(self.wooded, self.cleared, 0.0)

    def apply(self, sim, year: int, conditions) -> None:
        gone = self.gone()
        if not gone.any():
            return
        conditions.standing_forage = 1.0 - FORAGE_LOST * gone
        if self.need.any():
            home = 1.0 - HOME_LOST * self.need[:, None] * gone[None, :]
            conditions.standing = home if conditions.standing is None else conditions.standing * home

    def step(self, sim, year: int) -> None:
        pop, farming = sim.peoples.pop, sim.peoples.farming
        taken = self.rate @ (pop * (FUEL_KM2 + (FIELD_KM2 - FUEL_KM2) * farming))
        target = 1.0 - np.exp(-taken / self.world.area_km2)
        years = np.where(target > self.cleared, CLEAR_YEARS, REGROW_YEARS)
        self.cleared += ((target - self.cleared) / years).astype(np.float32)
        if year % TELL_EVERY == 0 and sim.kingdoms and sim.trade is not None:
            self._tell(sim, year)

    def _tell(self, sim, year: int) -> None:
        """Annals: a realm's woods gone, or grown back; a woodland people's woods felled by another people's realm."""
        realms = sim.realms
        town = sim.trade.territory                          # the town whose country each place is (-1: none)
        owner = np.asarray(realms.owner, np.int64)
        held = (town >= 0) & (town < owner.size)
        of = np.full(self.world.size, -1, np.int64)
        of[held] = owner[town[held]]
        wood = self.world.area_km2 * self.wooded
        count = len(realms.realm_list)
        rows = np.flatnonzero(of >= 0)
        total = np.bincount(of[rows], weights=wood[rows], minlength=count)
        felled = np.bincount(of[rows], weights=(wood * self.cleared)[rows], minlength=count)
        for r, realm in enumerate(realms.realm_list):
            if realm["ended"] is not None or total[r] < REALM_KM2:
                continue
            share = float(felled[r] / total[r])
            key = f"realm:{r}"
            if share >= BARE and key not in self.told:
                self.told[key] = realms.annals.add(year, "woods_felled", realms=[r], figures={"share": round(share, 2)})
            elif share <= GROWN and key in self.told:
                realms.annals.add(year, "woods_returned", realms=[r], figures={"share": round(share, 2)},
                                  causes=[self.told.pop(key)])
        for s in np.flatnonzero(self.need >= WOODLAND).tolist():
            home = np.flatnonzero((of >= 0) & self.wooded & (sim.peoples.pop[s] >= HOME_PEOPLE))
            if not home.size:
                continue
            area = self.world.area_km2[home]
            there = np.bincount(of[home], weights=area, minlength=count)
            gone = np.bincount(of[home], weights=area * self.cleared[home], minlength=count)
            for r in np.flatnonzero(there > 0).tolist():
                realm = realms.realm_list[r]
                key = f"people:{r}:{s}"
                if (realm["ended"] is None and key not in self.told and gone[r] / there[r] >= BARE
                        and self.need[realm["species"]] < WOODLAND):
                    self.told[key] = realms.annals.add(year, "woods_taken", realms=[r],
                                                       figures={"people": sim.species[s], "species": s})

    def state(self) -> dict:
        return {"cleared": self.cleared.copy(), "told": dict(self.told)}

    def load(self, state: dict) -> None:                # (histories saved before woods were kept start uncleared)
        self.cleared = np.array(state.get("cleared", np.zeros(self.world.size)), np.float32)
        self.told = dict(state.get("told", {}))

    def digest(self) -> bytes:
        return self.cleared.tobytes()

    def frame(self) -> dict:
        return {"cleared": np.rint(self.cleared * 255).astype(np.uint8)}


def _felled_text(a, t):
    return f"The woods of {t.realm(a['realms'][0])} had been felled: little but field and pasture was left where they stood."


def _returned_text(a, t):
    return f"Trees closed over old fields in {t.realm(a['realms'][0])}, and the woods came back."


def _taken_text(a, t):
    who = a["figures"].get("people", "woodland folk")
    return f"{t.realm(a['realms'][0])} cleared away the woods where {who} had lived."


DESCRIBE = {"woods_felled": _felled_text, "woods_returned": _returned_text, "woods_taken": _taken_text}
