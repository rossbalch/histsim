"""Seafaring: how far over water each people can go, learned in stages inside the run.

Contract: docs/archive/m4-design.md, part A. Used only when the scenario switches it on (`scenario.seafaring`); without it
every sea hop of the world is crossable from year 0 and nothing farther ever is, as before.

Stages (the longest crossing each allows):
  0 rafts             sea hops up to world.RAFT_KM (about 90 km)     everyone starts here
  1 boats             every sea hop of the world (up to 280 km)
  2 sailing ships     open-sea lanes up to world.SHIP_KM (900 km)
  3 ocean-going ships lanes up to world.OCEAN_KM (2,500 km)

Rules in brief (numbers below), all per species s and land row l; `level[s, l]` is the stage they know:

- Knowledge goes with the people: a row newly settled by migration takes the level of the row that sent the most
  settlers, a voyage carries its sailors' level, and a row where a species dies out forgets.
- Invention (every EVERY years, keyed chance): only on a coast, by enough people (MIN_PEOPLE), at INVENT per year
  times the scenario's rate and the species' `seafaring` leaning, times readiness: people (up to PEOPLE_FULL),
  water in sight (shores the next stage would reach, SIGHT_FULL of them counting fully), a river mouth (MOUTH),
  timber near by (TIMBER_BASE without forest) and crowding (CROWD_BASE + crowding, at most CROWD_MAX).
  Sailing ships also need farming (FARMING_NEED of the people) and a port town (a settlement of PORT_TOWN on the
  row); ocean-going ships a large trading port (BIG_PORT people, summed route flow PORT_TRADE) that has had
  sailing ships for SHIPS_YEARS.
- Spread (every EVERY years, keyed chance): a coastal row learns the best level of a teacher at SPREAD per year
  per teaching neighbour, where teachers are the coastal neighbours over land, those over sea hops the teacher can
  cross, other species in the same row, and the far ends of trade routes (TRADE_SPREAD x flow). Another species
  teaches ACROSS as readily.
- Voyages (every EVERY years, keyed chance) over the world's lanes: from the most crowded row of a harbour's coast
  that knows the lane's stage, to the roomiest row of the far harbour's coast, at VOYAGE per year x crowding x
  room, a founding party (PARTY_SHARE of the people, PARTY_MIN to PARTY_MAX) that carries its community, farming,
  techniques and knowledge, and is taken from the people who sent it.
- What is crossable shapes the rest: migration and farming contact over sea hops (peoples), which sea hops keep
  tongues in touch (tongues.set_crossable), and trade (sea hops in hinterlands, and long lanes between ports).

Deterministic: chance only from sim.rng, keyed by year and (species, row) or lane; everything kept is in state().
"""

from __future__ import annotations

import numpy as np

from . import rng
from .world import World

STAGES = ("rafts", "boats", "sailing ships", "ocean-going ships")
EVERY = 5                    # years between invention, spreading and voyage checks
# invention of stage k (index k; stage 0 is known from the start)
INVENT = (0.0, 4.0e-5, 3.0e-4, 1.0e-3)     # per year per fully ready row, at rate 1 and leaning 1
MIN_PEOPLE = (0, 300, 1500, 3000)          # people of the species in the row
PEOPLE_FULL = (1, 3000, 10000, 20000)      # people at which numbers count fully
SIGHT_FULL = (1, 3, 3, 3)                  # shores in reach of the next stage counting fully
SIGHT_BASE = 0.2                           # readiness with nothing in sight (fishing still teaches boats)
MOUTH = 1.0                                # a river mouth (RIVER_Q) makes invention this much likelier again
RIVER_Q = 50.0
TIMBER_BASE = 0.3                          # readiness without forest near by
TIMBER_RAIN = (500.0, 1500.0)              # yearly rain from which there is forest, and from which plenty
CROWD_BASE = 0.5                           # readiness factor = this + crowding (people / what the land supports) ...
CROWD_MAX = 1.5                            # ... with crowding at most this
FARMING_NEED = 0.3                         # sailing ships: share of the row's people farming
PORT_TOWN = 2000.0                         # sailing ships: people of a settlement on the row
BIG_PORT = 6000.0                          # ocean-going ships: people of the port ...
PORT_TRADE = 0.5                           # ... its summed route flow ...
SHIPS_YEARS = 300                          # ... and years it has known sailing ships
# spread
SPREAD = 0.05                # per year, per teaching neighbour of the same species
ACROSS = 0.3                 # another species teaches this much as readily
TRADE_SPREAD = 0.05          # per year along a trade route of flow 1
# voyages over lanes
VOYAGE = 0.004               # per year per lane direction and species, at crowding 1 and full room
VOYAGE_MIN_POP = 500.0       # fewest people in the sending row
PARTY_SHARE = 0.05           # of the sending row's people
PARTY_MIN, PARTY_MAX = 30.0, 400.0
IN_USE_YEARS = 100           # a lane counts as in use for this long after a voyage


class Seafaring:
    woods = None                                   # a Woods, set by the engine

    def __init__(self, world: World, scenario, seed: int):
        self.seed = int(seed)
        self.S, self.L = len(scenario.species), world.size
        self.rate = float(scenario.seafaring["rate"])
        self.leaning = np.array([float(s.get("seafaring", 1.0)) for s in scenario.species])
        self._land(world)
        self._reset()

    def reland(self, world: World) -> None:
        """The land has changed (a sundering): crossings, harbours and coasts from `world` (the lanes keep their
        numbers; those of a drowned harbour are closed)."""
        self._land(world)

    def _land(self, world: World) -> None:
        self.world = world
        self.need = world.sea_need
        w = world
        lanes = w.lanes()
        self.lanes = lanes
        self.harbour, self.catch = lanes["harbour"], lanes["catch"]
        H = self.harbour.size

        # readiness parts that never change
        coast = w.coast
        self.coast = coast
        mouth = coast & (w.river_q > RIVER_Q)
        forest = np.clip((w.rain_year - TIMBER_RAIN[0]) / (TIMBER_RAIN[1] - TIMBER_RAIN[0]), 0, 1) * (w.temp_year > -5)
        near_forest = forest.copy()
        land = ~w.edge_sea
        np.maximum.at(near_forest, w.edge_src[land], forest[w.edge_dst[land]])
        self.place = (1 + MOUTH * mouth) * (TIMBER_BASE + (1 - TIMBER_BASE) * near_forest) * coast
        self.forest, self.mouth = forest, mouth
        # water in sight: for boats, the sea hops only boats cross; for ships, lanes of that stage from the harbour
        sight = np.zeros((4, self.L))
        hops = np.bincount(w.edge_src, self.need.astype(float), minlength=self.L)
        sight[1] = hops
        for stage in (2, 3):
            m = lanes["stage"] == stage
            count = np.bincount(np.concatenate([lanes["a"][m], lanes["b"][m]]), minlength=H).astype(float)
            sight[stage] = np.where(self.catch >= 0, count[np.maximum(self.catch, 0)], 0.0)
        full = np.array(SIGHT_FULL, float)[:, None]
        self.sight = SIGHT_BASE + (1 - SIGHT_BASE) * np.minimum(sight / full, 1.0)
        # lanes both ways, and each harbour's coast
        self.lane_from = np.concatenate([lanes["a"], lanes["b"]])
        self.lane_to = np.concatenate([lanes["b"], lanes["a"]])
        self.lane_id = np.concatenate([np.arange(lanes["a"].size)] * 2)
        self.lane_stage = lanes["stage"][self.lane_id]
        coastal = np.flatnonzero(self.catch >= 0)
        self.coastal = coastal
        self.coastal_harbour = self.catch[coastal]
        self.shore = lanes["shore"]

    def _reset(self):
        self.level = np.zeros((self.S, self.L), np.int8)     # stage known
        self.since = np.zeros((self.S, self.L), np.int32)    # year it was reached there (carried by migrants)
        self.log: list[dict] = []                            # inventions, and each species' first learning of a stage
        self.landfalls: list[dict] = []                      # each species' first coming to a shore by voyage
                                                             # (first: nobody lived on that shore before)
        self.lane_used = np.full(self.lanes["a"].size, -1, np.int32)   # last year a voyage took each lane
        self.voyages = 0
        self.voyagers = 0.0
        self.year = 0

    # ── each year ──
    def step(self, year: int, peoples, comm: np.ndarray, settlements=None, trade=None) -> None:
        """After peoples (and settlements and trade) have stepped: carry knowledge with this year's settlers, forget
        it where people died out; every EVERY years invent, spread and sail."""
        self.year = year
        pop = peoples.pop
        for s, (rows, senders) in (getattr(peoples, "last_settled", None) or {}).items():
            self.level[s, rows] = self.level[s, senders]
            self.since[s, rows] = self.since[s, senders]
        gone = (pop <= 0) & (self.level > 0)
        if gone.any():
            self.level[gone] = 0
            self.since[gone] = 0
        if year % EVERY:
            return
        known = self.known()
        self._invent(year, peoples, settlements)
        self._spread(year, pop, trade)
        self._voyages(year, peoples, comm)
        self._firsts(year, known, pop)

    def known(self) -> np.ndarray:
        """bool (S, 4): which stages each species knows somewhere."""
        out = np.zeros((self.S, 4), bool)
        out[:, 0] = True
        for k in (1, 2, 3):
            out[:, k] = (self.level >= k).any(1)
        return out

    def _had(self, s, k) -> bool:
        """Whether species s has known stage k before (the log holds its first knowing of each stage)."""
        return any(e["species"] == s and e["stage"] == k for e in self.log)

    def _firsts(self, year, before, pop):
        """Log each species' first learning of a stage (inventions are logged as they happen)."""
        after = self.known()
        new = after & ~before
        for s, k in zip(*np.nonzero(new)):
            if self._had(s, k):
                continue                                   # an invention, logged already, or known once before
            rows = np.flatnonzero(self.level[s] >= k)
            row = int(rows[np.argmax(pop[s, rows])])
            self.log.append({"year": int(year), "species": int(s), "stage": int(k), "row": row, "how": "learned",
                             "first": True})

    def _place(self) -> np.ndarray:
        """`place` with the timber that still stands (sim/woods.py)."""
        if self.woods is None or not self.woods.cleared.any():
            return self.place
        standing = self.forest * (1 - self.woods.cleared)
        near = standing.copy()
        w = self.world
        land = ~w.edge_sea
        np.maximum.at(near, w.edge_src[land], standing[w.edge_dst[land]])
        return (1 + MOUTH * self.mouth) * (TIMBER_BASE + (1 - TIMBER_BASE) * near) * self.coast

    def readiness(self, year, peoples, settlements) -> dict:
        """{stage: float (S, L) yearly chance of inventing it} for each stage someone could invent now."""
        pop, lv = peoples.pop, self.level
        cap = peoples.capacity()
        crowd = np.minimum(np.divide(pop, cap, out=np.zeros_like(pop), where=cap > 0), CROWD_MAX)
        port = np.zeros(self.L)
        flow = np.zeros(self.L)
        if settlements is not None:
            ids = settlements.living_ids()
            if ids.size:
                rows = settlements.rows_of(ids)
                port[rows] = settlements.size[ids]
                flow[rows] = np.asarray(settlements.trade)[ids]
        base = self.rate * self.leaning[:, None] * self._place()[None, :] * (CROWD_BASE + crowd)
        out = {}
        for k in (1, 2, 3):
            ready = (lv == k - 1) & (pop >= MIN_PEOPLE[k])
            if k == 2:
                ready &= (peoples.farming >= FARMING_NEED) & (port >= PORT_TOWN)[None, :]
            if k == 3:
                ready &= ((port >= BIG_PORT) & (flow >= PORT_TRADE))[None, :] & (year - self.since >= SHIPS_YEARS)
            if ready.any():
                out[k] = INVENT[k] * base * np.minimum(pop / PEOPLE_FULL[k], 1.0) * self.sight[k][None, :] * ready
        return out

    def _invent(self, year, peoples, settlements):
        hits = []
        for k, hazard in self.readiness(year, peoples, settlements).items():
            cand = np.flatnonzero(hazard.ravel() > 0)
            if cand.size == 0:
                continue
            chance = -np.expm1(-hazard.ravel()[cand] * EVERY)
            got = cand[rng.uniform(self.seed, "seafaring.invent", year, cand * 4 + k) < chance]
            hits += [(int(i), k) for i in got]
        for i, k in hits:
            s, row = divmod(i, self.L)
            self.level[s, row] = k
            self.since[s, row] = year
            first = not self._had(s, k)
            self.log.append({"year": int(year), "species": int(s), "stage": int(k), "row": int(row),
                             "how": "invented", "first": bool(first)})

    def _spread(self, year, pop, trade):
        """Coastal rows learn the best level a teacher near them knows (see the module notes)."""
        w, S, L = self.world, self.S, self.L
        lv = np.where(pop > 0, self.level, -1).astype(np.int64)          # -1: nobody to teach or learn
        src, dst = w.edge_src, w.edge_dst
        both_coast = self.coast[src] & self.coast[dst]
        hazard = np.zeros((S, L))
        best = np.full((S, L), -1, np.int64)                              # best level offered to each learner
        for t in range(S):
            teach = lv[t]
            ok = both_coast & (teach[src] >= 1) & (teach[src] >= self.need)   # over land, or water they can cross
            e = np.flatnonzero(ok)
            for s in range(S):
                weight = SPREAD if s == t else SPREAD * ACROSS
                better = e[teach[src[e]] > lv[s, dst[e]]]
                better = better[lv[s, dst[better]] >= 0]
                if better.size:
                    hazard[s] += np.bincount(dst[better], minlength=L) * weight
                    np.maximum.at(best[s], dst[better], teach[src[better]])
                if s != t:                                                # another species in the same row
                    same = (teach > lv[s]) & (lv[s] >= 0) & self.coast
                    hazard[s] += same * SPREAD * ACROSS
                    best[s] = np.where(same, np.maximum(best[s], teach), best[s])
        if trade is not None and trade.a.size:
            ra, rb, fl = trade.row_a, trade.row_b, trade.flow
            row_best = lv.max(0)
            for x, y in ((ra, rb), (rb, ra)):
                for s in range(S):
                    ok = (row_best[x] > lv[s, y]) & (lv[s, y] >= 0) & self.coast[y]
                    if ok.any():
                        np.add.at(hazard[s], y[ok], TRADE_SPREAD * fl[ok])
                        np.maximum.at(best[s], y[ok], row_best[x][ok])
        hazard *= EVERY
        cand = np.flatnonzero(hazard.ravel() > 0)
        if cand.size == 0:
            return
        chance = -np.expm1(-hazard.ravel()[cand])
        got = cand[rng.uniform(self.seed, "seafaring.spread", year, cand) < chance]
        if got.size:
            gs, gl = np.divmod(got, L)
            self.level[gs, gl] = best[gs, gl].astype(np.int8)
            self.since[gs, gl] = year

    def _voyages(self, year, peoples, comm):
        """Founding parties over the lanes (see the module notes). People are moved, never made or lost."""
        if self.lane_from.size == 0:
            return
        pop, S = peoples.pop, self.S
        H = self.harbour.size
        rows, harb = self.coastal, self.coastal_harbour
        cap = peoples.capacity()
        everyone = pop.sum(0)
        sent = []
        for s in range(S):
            # the most crowded-and-able sender of each harbour's coast, per stage it knows
            p = pop[s, rows]
            room_k = np.maximum(peoples.forage_k[s, rows] - everyone[rows], 0.0)
            # destination: the roomiest row of each harbour's coast
            order = np.lexsort((rows, -room_k, harb))
            first = np.ones(order.size, bool)
            first[1:] = harb[order][1:] != harb[order][:-1]
            dest_row = np.full(H, -1, np.int64)
            dest_room = np.zeros(H)
            dest_row[harb[order][first]] = rows[order][first]
            dest_room[harb[order][first]] = room_k[order][first]
            for stage in (2, 3):
                able = (self.level[s, rows] >= stage) & (p >= VOYAGE_MIN_POP)
                if not able.any():
                    continue
                r, h, q = rows[able], harb[able], p[able]
                order = np.lexsort((r, -q, h))
                first = np.ones(order.size, bool)
                first[1:] = h[order][1:] != h[order][:-1]
                src_row = np.full(H, -1, np.int64)
                src_row[h[order][first]] = r[order][first]
                lanes = np.flatnonzero(self.lane_stage == stage)    # (those who know 3 sailed stage-2 lanes above)
                lanes = lanes[src_row[self.lane_from[lanes]] >= 0]
                lanes = lanes[dest_row[self.lane_to[lanes]] >= 0]
                if lanes.size == 0:
                    continue
                a = src_row[self.lane_from[lanes]]
                b = dest_row[self.lane_to[lanes]]
                crowd = np.minimum(np.divide(pop[s, a], cap[s, a], out=np.zeros(a.size), where=cap[s, a] > 0), CROWD_MAX)
                room = np.minimum(dest_room[self.lane_to[lanes]] / PARTY_MAX, 1.0)
                chance = -np.expm1(-VOYAGE * self.rate * self.leaning[s] * crowd * room * EVERY)
                draw = rng.uniform(self.seed, "seafaring.voyage", year, lanes * S + s)
                go = np.flatnonzero(draw < chance)
                sent += [(int(lanes[i]), s, int(a[i]), int(b[i])) for i in go]
        # sail in a fixed order: by lane, then species; each party is worked out from the people as they are then
        for lane, s, a, b in sorted(sent):
            people = float(peoples.pop[s, a])
            party = min(PARTY_MAX, PARTY_SHARE * people)
            room = max(float(peoples.forage_k[s, b] - peoples.pop[:, b].sum()), 0.0)
            party = min(party, room)
            if party < PARTY_MIN or people - party < VOYAGE_MIN_POP / 2:
                continue
            was_empty = peoples.pop[s, b] <= 0
            shore = int(self.shore[b])
            new_shore = not any(x["species"] == s and x["shore"] == shore for x in self.landfalls)
            nobody = new_shore and not peoples.pop[:, self.shore == shore].any()
            peoples.move_party(s, a, b, party)
            if was_empty:
                comm[s, b] = comm[s, a]
            if self.level[s, a] > self.level[s, b] or was_empty:
                self.level[s, b] = max(self.level[s, a], self.level[s, b])
                self.since[s, b] = self.since[s, a]
            self.lane_used[self.lane_id[lane]] = year
            self.voyages += 1
            self.voyagers += party
            if new_shore:
                self.landfalls.append({"year": int(year), "species": int(s), "shore": shore, "row": int(b),
                                       "from_row": int(a), "stage": int(self.lane_stage[lane]),
                                       "people": round(party, 1), "first": bool(nobody)})

    # ── what is crossable ──
    def row_level(self, pop: np.ndarray) -> np.ndarray:
        """int8 (L,): the best stage known by any species living in each row; -1 where nobody lives."""
        return np.where(pop > 0, self.level, -1).max(0).astype(np.int8)

    def open_edges(self, pop: np.ndarray) -> np.ndarray:
        """bool (E,): the world's edges someone at either end can cross (all land edges)."""
        best = np.maximum(self.row_level(pop), 0)
        w = self.world
        return self.need <= np.maximum(best[w.edge_src], best[w.edge_dst])

    # ── reading ──
    def frame(self, pop: np.ndarray) -> dict:
        """For a snapshot: level (int8 per row, best of the species there, -1 where nobody lives) and the voyage
        lanes in use (int32 lane indices, ascending: a voyage in the last IN_USE_YEARS). (Trade lanes are routes of
        the trade frame with lane > 0.)"""
        used = (self.lane_used >= 0) & (self.year - self.lane_used <= IN_USE_YEARS)
        return {"level": self.row_level(pop), "lanes": np.flatnonzero(used).astype(np.int32)}

    def summary(self, pop: np.ndarray) -> dict:
        best = self.known()
        return {"stage": [int(np.flatnonzero(b).max()) for b in best], "voyages": int(self.voyages),
                "people_by_stage": [float(pop[self.level == k].sum()) for k in range(4)]}

    def lane_list(self, ids=None) -> list[dict]:
        """Lanes as {"id", "a", "b" (harbour rows), "km", "stage", "used" (last year a voyage took it, or None)}."""
        ln = self.lanes
        ids = range(ln["a"].size) if ids is None else ids
        return [{"id": int(i), "a": int(self.harbour[ln["a"][i]]), "b": int(self.harbour[ln["b"][i]]),
                 "km": round(float(ln["km"][i])), "stage": int(ln["stage"][i]),
                 "used": int(self.lane_used[i]) if self.lane_used[i] >= 0 else None} for i in ids]

    # ── saving ──
    def state(self) -> dict:
        return {"level": self.level.copy(), "since": self.since.copy(), "log": [dict(x) for x in self.log],
                "landfalls": [dict(x) for x in self.landfalls], "lane_used": self.lane_used.copy(),
                "voyages": int(self.voyages), "voyagers": float(self.voyagers), "year": int(self.year)}

    def load(self, state: dict) -> None:
        self.level = np.array(state["level"], np.int8)
        self.since = np.array(state["since"], np.int32)
        self.log = [dict(x) for x in state["log"]]
        self.landfalls = [dict(x) for x in state["landfalls"]]
        self.lane_used = np.array(state["lane_used"], np.int32)
        self.voyages = int(state["voyages"])
        self.voyagers = float(state["voyagers"])
        self.year = int(state["year"])
