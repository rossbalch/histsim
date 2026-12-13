"""Mining and life under the mountains. Off unless a scenario switches it on ([mining] enabled): without it nothing
here runs and histories are as they were.

Every EVERY years, from the world's deposits (bundle "resource"):

- Mining is invented where settled people live by a good deposit, and passes to neighbours.
- Deposits worked by enough people yield (`output`), and slowly run out (`left`).
- Peoples with a leaning for it (species `delving`) who know mining dig halls into mountain rock (`under`: the share of
  them living below ground). Halls add support there (stores, deep gardens, food bought with metal), the more so by a
  worked deposit, so mountains too poor to feed a people on top can hold one underneath. Halls outlast their ore, smaller.

What it changes elsewhere:
- Peoples: the added support (Peoples.set_under); in a bad year, those below feel less of it (shelter).
- Trade: worked deposits count for more as goods (Trade.mining).
- War: a town whose people live below is harder to take (defence).
- Looks and portraits (read only): skin pales without sun.

Dangers: cave-ins; and, where magic is on, something may wake in deep, much-worked rock, emptying a hold for centuries.
A "hold" is a place where many of one species live below ground; its founding, troubles and end are logged.

All chance is keyed (sim/rng.py); a saved and resumed run is the same run. The numbers are our own choices.
"""

from __future__ import annotations

import numpy as np

from . import rng

EVERY = 25                  # years between updates
# how much each kind of deposit is worth digging for (others: not mined)
WORTH = {"Gold": 1.0, "Silver": 0.9, "Diamonds": 1.0, "Copper": 0.9, "Tin": 1.0, "Iron": 0.8, "Lead and zinc": 0.5,
         "Platinum and chromium": 0.6, "Nickel": 0.4, "Salt": 0.6, "Coal": 0.2}
FAINT = 0.15                # weaker deposits than this are not worth anything
GOOD = 0.4                  # a deposit worth this can set people mining on their own
ROCK_FROM, ROCK_OVER = 700.0, 800.0     # metres: rock for halls begins here and is full this much higher
INVENT_PEOPLE = 150.0       # fewer than this invent nothing
INVENT = 0.0015             # chance per update of inventing it, by a good deposit
SPREAD = 0.22               # chance per update of learning it, with every neighbour knowing it
ACROSS = 0.3                # how much a neighbour of another species counts
LEARNERS = 50.0             # people needed to learn it
MINERS = 100.0              # people needed to work a deposit at all ...
FULL_WORK = 600.0           # ... and to work it fully
WEAR = 0.012                # share of an average deposit dug away per update of full work
SPENT = 0.12                # less than this left: worked out
BARE = 0.15                 # what peoples aim at in rock with no ore worked near it: few stay once it is gone
DIGGERS = 100.0             # people needed to dig halls
DIG = 0.12                  # share of the gap to what they aim at, closed per update
LEAST_UNDER = 0.06          # aims below this come to nothing
HALL = 2.0                  # people per km2 that full halls support on their own ...
HALL_CAP = 1.0              # ... but never more than this share of those living below (halls feed their own)
HALL_RICH = 2.0             # ... and as many times more again by a fully worked deposit
SHELTER = 0.7               # share of a bad year that those fully below do not feel
DEFENCE = 1.5               # a town whose people all live below defends this much better again
HOLD_SHARE, HOLD_PEOPLE = 0.3, 500.0    # a hold: this share below, and this many
HOLD_KEEP, HOLD_LEFT = 0.15, 150.0      # ... and it is no more under these
CAVE_IN = 0.004             # chance per update of a cave-in in a hold
WAKE = 0.006                # chance per update, at full magic, of something waking in worked rock
WAKE_LEFT = 0.6             # only once this little of the deposit is left
TUNNEL_UNDER = 0.25          # halls this deep at both ends of a hop through rock open a way beneath it ...
# (and trade.py: TUNNEL, the share of the way over that such a way costs; routes, and so wars, run through it)
SHUN = 300                  # years nobody digs there again


class Mining:
    def __init__(self, world, scenario, seed: int):
        self.seed = int(seed)
        self.rate = float(scenario.mining["rate"])
        self.species = scenario.species
        self.S = len(self.species)
        self.delving = np.array([s.get("delving", 0.1) for s in self.species], float)
        self.peoples = self.magic = self.tongues = None             # set by the engine
        self.places = self.realms = None                            # settlements; realms where there are kingdoms
        self.magical = bool(scenario.magic["enabled"])
        bundle = world.bundle
        self.kinds = list(bundle.manifest["legends"].get("resource", [])) if "resource" in bundle else []
        self._deposits(world)
        self._land(world)
        L = world.size
        self.knows = np.zeros((self.S, L), bool)
        self.under = np.zeros((self.S, L))
        self.left = np.ones(L)
        self.output = np.zeros(L)
        self.extra = np.zeros((self.S, L))                          # what halls add now (made at an update, kept)
        self.open = np.zeros(L, bool)                               # rows whose halls are open to passage (made at an update, kept)
        self.shunned = np.zeros(L, np.int32)                        # no digging before this year
        self.holds: list[dict] = []
        self.log: list[dict] = []

    # ── the land ──
    def _deposits(self, world) -> None:
        L = world.size
        self.ore, self.kind = np.zeros(L), np.full(L, -1, np.int16)
        if not self.kinds:
            return
        raw = np.asarray(world.bundle["resource"])[:, world.cells].astype(np.float64)
        worth = np.array([WORTH.get(k.capitalize() if k.islower() else k, 0.0) for k in self.kinds])
        value = np.where(raw >= FAINT, raw, 0.0) * worth[:, None]
        best = np.argmax(value, axis=0)
        self.ore = value[best, np.arange(L)]
        self.kind = np.where(self.ore > 0, best, -1).astype(np.int16)

    def _land(self, world) -> None:
        self.world = world
        self.rock = np.clip((world.elevation_m - ROCK_FROM) / ROCK_OVER, 0, 1) * ~world.drowned * ~world.ice
        land = ~world.edge_sea
        self.src, self.dst = world.edge_src[land], world.edge_dst[land]
        self.degree = np.maximum(np.bincount(self.src, minlength=world.size), 1)

    def reland(self, world) -> None:
        self._land(world)
        gone = world.drowned
        self.under[:, gone] = 0.0
        self.knows[:, gone] = False
        self.output[gone] = 0.0
        self.open[gone] = False
        self.extra[:, gone] = 0.0
        self._give()

    def _nearby(self, values: np.ndarray) -> np.ndarray:
        """(L,) the most of `values` at each row or beside it."""
        out = values.copy()
        np.maximum.at(out, self.src, values[self.dst])
        return out

    # ── read by other parts ──
    def shelter(self, conditions) -> None:
        """Ease a bad year for those below ground (changes conditions.species_factor)."""
        if not self.under.any():
            return
        harvest = np.maximum(conditions.farm_factor, conditions.wild_factor)
        bad = harvest < 1
        if not bad.any():
            return
        gain = np.where(bad, 1 / np.clip(harvest, 0.2, 1) - 1, 0.0)
        conditions.species_factor = conditions.species_factor * (1 + SHELTER * self.under * gain[None, :])

    def defence(self, row: int, pop: np.ndarray) -> float:
        """How many times better a town at `row` defends for its people living below."""
        people = pop[:, row].sum()
        return 1.0 + DEFENCE * float((self.under[:, row] * pop[:, row]).sum() / people) if people > 0 else 1.0

    def _support(self) -> None:
        """Work out what halls add (at an update only: it is saved, not recomputed from people who may have moved
        since), and give it to the peoples."""
        rich = 1 + HALL_RICH * self._nearby(self.output)
        wide = self.under * (HALL * self.rock * self.world.area_km2 * rich)[None, :]
        self.extra = np.minimum(wide, HALL_CAP * self.under * self.peoples.pop)
        self._give()

    def _give(self) -> None:
        if self.peoples is not None:
            self.peoples.set_under(self.extra if self.extra.any() else None, self.under)

    # ── time ──
    def step(self, year: int) -> None:
        if year % EVERY or not self.kinds or self.rate <= 0:
            return
        pop = self.peoples.pop
        self.knows &= pop > 0
        self.under[pop <= 0] = 0.0
        self._learn(year, pop)
        self._work(pop)
        self._dig(year, pop)
        self._dangers(year, pop)
        self._holds(year, pop)
        self._support()
        self.open = (self.under.max(axis=0) >= TUNNEL_UNDER) & (self.shunned <= year) & (self.rock > 0)

    def _learn(self, year: int, pop: np.ndarray) -> None:
        L = self.world.size
        farming = self.peoples.farming
        anyone = self.knows.any(axis=0)
        new = np.zeros_like(self.knows)
        for s in range(self.S):
            lean = self.delving[s]
            invent = (INVENT * (0.4 + 2 * lean) * (0.25 + 0.75 * farming[s])) * ((pop[s] >= INVENT_PEOPLE) & (self.ore >= GOOD))
            weight = self.knows[s, self.dst] * (1 - ACROSS) + ACROSS * anyone[self.dst]
            share = np.bincount(self.src, weights=weight, minlength=L) / self.degree
            share = np.maximum(share, ACROSS * anyone)                # others in the same place know it
            learn = SPREAD * (0.5 + lean) * share * (pop[s] >= LEARNERS)
            chance = np.clip(self.rate * (invent + learn), 0, 1) * ~self.knows[s]
            rows = np.flatnonzero(chance > 0)
            if rows.size:
                got = rows[rng.uniform(self.seed, "mining.learn", year, s * L + rows) < chance[rows]]
                new[s, got] = True
                if got.size and not self.knows[s].any() and not any(e["kind"] == "invented" and e["species"] == s for e in self.log):
                    row = int(got[np.argmax(self.ore[got])])
                    self._tell(year, "invented", s, row, f"The {self.species[s]['name']} began to mine"
                                                         f"{self._of(row)}{self._at(s, row)}.")
        self.knows |= new

    def _work(self, pop: np.ndarray) -> None:
        miners = (pop * self.knows).sum(axis=0)
        effort = np.where(miners >= MINERS, np.clip(miners / FULL_WORK, 0, 1), 0.0)
        effort *= (self.ore > 0) & (self.left > SPENT)
        self.output = self.ore * self.left * effort
        self.left = np.clip(self.left - WEAR * effort / (0.4 + self.ore), 0, 1)

    def _dig(self, year: int, pop: np.ndarray) -> None:
        near = np.clip(1.5 * self._nearby(self.output), 0, 1)
        open_rock = self.rock * (self.shunned <= year)
        aim = self.delving[:, None] * open_rock[None, :] * (BARE + (1 - BARE) * near)[None, :]
        aim = np.where(self.knows & (pop >= DIGGERS) & (aim >= LEAST_UNDER), aim, 0.0)
        kept = np.where(pop >= DIGGERS, 0.35 * self.under, 0.0)        # halls once dug are lived in, if fewer
        aim = np.maximum(aim, kept * (self.shunned <= year)[None, :])
        self.under += DIG * (aim - self.under)
        self.under[self.under < 0.005] = 0.0

    def _dangers(self, year: int, pop: np.ndarray) -> None:
        L = self.world.size
        for hold in self.holds:
            if hold["ended"] is not None:
                continue
            s, row = hold["species"], hold["row"]
            u = rng.uniform(self.seed, "mining.danger", year, (s * L + row) * 4 + np.arange(4))
            below = self.under[s, row] * pop[s, row]
            if below <= 0:
                continue
            strange = float(self.magic.strength[row]) if self.magical else 0.0
            if self.left[row] < WAKE_LEFT and u[0] < WAKE * self.rate * strange:
                dead = below * (0.2 + 0.4 * u[1])
                pop[s, row] -= dead
                self.peoples.last_killed[s, row] += dead
                self.under[:, row] = 0.0
                self.shunned[row] = year + SHUN
                self._tell(year, "woke", s, row, f"Something woke in the deep workings of {hold['name']}: "
                                                 f"{_people(dead)} died, and the rest came up into the light.", hold, dead)
                hold["ended"], hold["why"] = year, "woke"
            elif u[2] < CAVE_IN * (2 - self.left[row]):
                dead = below * (0.03 + 0.12 * u[3])
                pop[s, row] -= dead
                self.peoples.last_killed[s, row] += dead
                self.under[s, row] *= 0.85
                self._tell(year, "cave_in", s, row, f"Galleries fell in at {hold['name']}, and {_people(dead)} died.",
                           hold, dead)

    def _holds(self, year: int, pop: np.ndarray) -> None:
        below = self.under * pop
        standing = set()
        for hold in self.holds:
            if hold["ended"] is not None:
                continue
            s, row = hold["species"], hold["row"]
            if not hold["spent"] and self.ore[row] > 0 and self.left[row] <= SPENT:
                hold["spent"] = True
                self._tell(year, "spent", s, row, f"The {self._name_of(row)} of {hold['name']} was worked out.", hold)
            if self.under[s, row] < HOLD_KEEP or below[s, row] < HOLD_LEFT:
                why = ("the sea took it" if self.world.drowned[row] else "its ore was gone" if hold["spent"]
                       else "its people dwindled or left")
                hold["ended"], hold["why"] = year, why
                self._tell(year, "deserted", s, row, f"The halls of {hold['name']} were left empty: {why}.", hold)
            else:
                hold["most"] = max(hold["most"], int(below[s, row]))
                standing.add((s, row))
        new = np.argwhere((self.under >= HOLD_SHARE) & (below >= HOLD_PEOPLE))
        taken: dict[int, set] = {}
        for s, row in standing:
            taken.setdefault(s, set()).update([row, *self._beside(row)])
        for s, row in sorted(new.tolist(), key=lambda x: (-below[x[0], x[1]], x[0], x[1])):
            if row in taken.get(s, ()):
                continue
            taken.setdefault(s, set()).update([row, *self._beside(row)])
            name = self._place(s, row)
            hold = {"id": len(self.holds), "species": s, "row": row, "name": name, "founded": year, "ended": None,
                    "why": None, "spent": False, "most": int(below[s, row])}
            self.holds.append(hold)
            by = f", by the {self._name_of(row)}" if self.output[row] > 0 else ""
            self._tell(year, "hold", s, row, f"The {self.species[s]['name']} made their home under the mountain at "
                                             f"{name}{by}.", hold)

    def _beside(self, row: int) -> list[int]:
        w = self.world
        return w.edge_dst[w.edge_start[row]:w.edge_start[row + 1]].tolist()

    # ── words ──
    def _place(self, s: int, row: int) -> str:
        if self.tongues is not None:
            got = self.tongues.place_name(s, row)
            name = got["name"] if got else self.tongues.local_name(row)
            if name:
                return name
        return "an unnamed height"

    def _at(self, s: int, row: int) -> str:
        name = self._place(s, row)
        return "" if name == "an unnamed height" else f" near {name}"

    def _name_of(self, row: int) -> str:
        return self.kinds[self.kind[row]].lower() if self.kind[row] >= 0 else "stone"

    def _of(self, row: int) -> str:
        return f" {self._name_of(row)}" if self.kind[row] >= 0 else ""

    def _tell(self, year, kind, s, row, text, hold=None, dead=0.0) -> None:
        first = not any(e["kind"] == kind and e["species"] == s for e in self.log)
        self.log.append({"year": int(year), "kind": kind, "species": int(s), "row": int(row), "text": text,
                         "hold": None if hold is None else hold["id"], "dead": int(round(float(dead)))})
        if self.realms is None:
            return
        town = self._town(row)                                      # so that the chronicle and a town's story tell it
        owner = int(self.realms.owner[town]) if town is not None and town < self.realms.owner.size else -1
        self.realms.annals.add(year, "mining", settlements=[] if town is None else [town],
                               realms=[owner] if owner >= 0 else [],
                               figures={"what": kind, "text": text, "first": first, "species": int(s),
                                        "dead": int(round(float(dead)))})

    def _town(self, row: int) -> int | None:
        """The living settlement at a row or, failing that, beside it."""
        if self.places is None:
            return None
        living = self.places.living_ids()
        if not len(living):
            return None
        where = {int(self.places.row[i]): int(i) for i in living}
        for r in [row, *self._beside(row)]:
            if r in where:
                return where[r]
        return None

    def tunnels(self) -> np.ndarray:
        """(E,) which hops of the world's edges run through halls at both ends: a way beneath the mountain."""
        w = self.world
        return ~w.edge_sea & self.open[w.edge_src] & self.open[w.edge_dst]

    def living(self) -> list[dict]:
        return [h for h in self.holds if h["ended"] is None]

    def summary(self) -> dict:
        pop = self.peoples.pop
        return {"below": [float(v) for v in (self.under * pop).sum(axis=1)], "holds": len(self.living()),
                "ever": len(self.holds), "worked": int((self.output > 0).sum()),
                "spent": int(((self.ore > 0) & (self.left <= SPENT)).sum())}

    # ── saving ──
    def state(self) -> dict:
        return {"knows": self.knows.copy(), "under": self.under.copy(), "left": self.left.copy(),
                "output": self.output.copy(), "open": self.open.copy(), "shunned": self.shunned.copy(), "extra": self.extra.copy(),
                "holds": [dict(h) for h in self.holds], "log": [dict(e) for e in self.log]}

    def load(self, state: dict) -> None:
        for key in ("knows", "under", "left", "output", "shunned", "extra"):
            setattr(self, key, np.array(state[key]))
        self.open = np.array(state["open"]) if "open" in state else np.zeros(self.world.size, bool)
        self.holds = [dict(h) for h in state["holds"]]
        self.log = [dict(e) for e in state["log"]]
        self._give()


def _people(count: float) -> str:
    n = int(round(float(count)))
    if n >= 1000:
        return f"some {round(n, -2):,}"
    return f"some {round(n, -1):,}" if n >= 20 else "a few"
