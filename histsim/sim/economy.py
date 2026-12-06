"""Economy: what each place can make, get and learn, and the wealth that follows.

Contract: docs/economy-design.md. Built on commodities.py (the raw goods and the ladder of technologies) and
industry.py (recipes). Off unless the scenario's [economy] switch is on (it needs trade). Every EVERY years, right
after trade has rebuilt its network, for each living place:

1. SUPPLY. What its trade hinterland (the rows trade gave it) can make: the share of its land (by area) where each
   raw good can be had (commodities.suitability), saturating (a few cells of tin are enough to have some tin), and
   the average grade there. Goods need their technology; a place that does not know it makes none.
2. ACCESS. What a place can lay hands on: its own supply, and its neighbours', carried along the routes. A good's
   share that survives a route falls with the route's cost times its bulk (sea routes carry bulk far cheaper) and
   with its perishability. Two rounds reach neighbours of neighbours. Recipes (industry.py) are made from what a
   place has access to (the geometric mean of its inputs) when it knows their technology, then travel the same way.
3. KNOWLEDGE. Each technology is learned by a place in four ways, none the only one:
     local   where the goods it opens are abundant (the problem and the thing it needs are together: the Grainbound's
             first working version), by the place's size;
     trade   where they are got by trade regularly (rare: a smith who buys ore does not often find the furnace);
     spread  from neighbours along the routes, carried by those who travel, against friction;
     leap    rarely, one step beyond what the place has (a prerequisite missing), after which the place is in ferment
             (several times the chance for a while) and what it learned may open the next step at once (a cascade).
   Farming, irrigation, seafaring, delving and spellcraft already exist in the simulation: a place knows them when its
   people do. A place that shrinks far below what a technology needs may lose it unless a neighbour still has it. A new
   place starts with what the nearest older one knows.
4. WEALTH. What a place makes (weighted by how scarce each good is among all places and by its grade), what it can get,
   and what its routes bring (the flow, and how different the two ends' goods are), and a little for a mouth or a
   harbour, as a share of the median: 0 to 1, 0.5 the middle. Wealth lifts or lowers a place's aim in settlements.py;
   trade's flow reads goods that differ; realms' might reads `arms` (the best arms its people can make: bronze for the
   few, iron for the many, steel and enchanted metal beyond) and wealth.

Deterministic keyed chance (rng), everything between updates in state(). The derived layers (which cells can make
which goods) are built at construction from the bundle and the magic field as it starts.
"""

from __future__ import annotations

import numpy as np

from . import commodities as K
from . import industry as I
from . import rng

# ───────────────────────────────── tunable constants ─────────────────────────────────
EVERY = 10                   # years between updates (trade's own rebuild)
SAT_K = 25.0                 # supply = 1 - exp(-SAT_K x share of the hinterland that can make it)
HAUL_KM = 400.0              # easy km over which a good of bulk 1 falls by e on a land route ...
BULK0 = 0.15                 # ... with bulk this much more again (even a pouch of spice has weight)
SEA_HAUL = 0.25              # a sea route carries bulk at this share of the cost
SPOIL_KM = 300.0             # easy km over which a good of perishability 1 falls by e
ROUNDS = 2                   # steps outward along the routes
MIN_INPUT = 0.05             # an input below this is as good as missing
WORTH = {1: 1.0, 2: 2.0, 3: 4.0, 4: 8.0, 5: 16.0}   # by value class
SCARCE_MIN = 0.1             # a good every place has still counts this much of its worth
# knowledge
CAP_REF = (1.0, 60.0, 150.0, 400.0, 1200.0, 4000.0)   # people a place needs to find (and keep) a technology, by age
LOCAL = 3.0e-3               # chance per update at full inputs and capacity
TRADE = 0.4                  # trade-fed finding, as a share of local (and x how regular the trade is)
SPREAD = 0.10                # chance per update per unit of summed route flow from neighbours that know it
FRICTION = 0.4               # share of spread that is lost to those who live by the old way
LEAP = 0.04                  # as a share of local, for a technology one prerequisite away
FERMENT_P = 0.3              # chance that a place that learned something enters ferment ...
FERMENT_YEARS = 80
FERMENT_BOOST = 4.0          # ... and its chances are this many times higher meanwhile
CASCADE = 0.25               # chance the next step follows at once (up to CASCADES times in an update)
CASCADES = 2
NO_INPUTS = 0.25             # a technology that opens no goods of its own is found as if inputs were this abundant
LOSS = 0.01                  # chance per update that a place far too small for a technology loses it ...
LOSS_BELOW = 0.35            # ... when under this share of what it needs, with no neighbour who knows it
# wealth
W_MADE, W_ACCESS, W_COMMERCE = 1.0, 0.5, 1.0
COMPLEMENT = 3.0             # how many times the difference between two ends' goods counts in commerce
W_MOUTH, W_HARBOUR = 0.15, 0.05
RIVER_MOUTH = 50.0           # m3/s of a river at the coast that makes a mouth
FLOW_POWER = 1.0
BIG = 1_000_000              # separates the keys of technologies


class Economy:
    def __init__(self, world, scenario, seed: int, magic=None):
        self.seed = int(seed)
        self.rate = float(scenario.economy["rate"])
        self.species = scenario.species
        self.magical = bool(scenario.magic["enabled"])
        self.world = world
        self.peoples = self.mining = self.seafaring = self.magic = None      # set by the engine
        self.goods, self.recipes, self.techs = K.TREE, I.RECIPES, K.TECHS
        G, R, T = len(self.goods), len(self.recipes), len(self.techs)
        self.G, self.R, self.T, self.C = G, R, T, G + R
        self.col = {c.id: i for i, c in enumerate(self.goods)}
        self.col.update({r.id: G + j for j, r in enumerate(self.recipes)})
        self.tix = {t.id: i for i, t in enumerate(self.techs)}
        C = self.C
        # the ladder
        self.age = np.array([t.age for t in self.techs], np.int64)
        self.req = np.zeros((T, T), np.int64)
        for t in self.techs:
            for u in t.requires:
                self.req[self.tix[t.id], self.tix[u]] = 1
        need = np.zeros((C, T), np.int64)
        for i, c in enumerate(self.goods):
            for u in K.tech_needed(c):
                need[i, self.tix[u]] = 1
        for j, r in enumerate(self.recipes):
            todo, seen = [r.tech], set()
            while todo:
                u = todo.pop()
                if u not in seen:
                    seen.add(u)
                    todo.extend(K.TECH_BY_ID[u].requires)
            for u in seen:
                need[G + j, self.tix[u]] = 1
        self.need = need
        self.need[:, self.tix["foraging"]] = 0
        self.opened = [[] for _ in range(T)]                  # the columns each technology makes worth having
        for i, c in enumerate(self.goods):
            self.opened[self.tix[K.tech_of(c)]].append(i)
        for j, r in enumerate(self.recipes):
            self.opened[self.tix[r.tech]].append(G + j)
        # goods: worth, bulk, perishability
        self.worth = np.array([WORTH[c.value] for c in self.goods] + [WORTH[r.value] * 1.3 for r in self.recipes])
        self.bulk = np.array([c.bulk for c in self.goods] + [r.bulk for r in self.recipes])
        self.perish = np.array([c.perishable for c in self.goods] + [r.perishable for r in self.recipes])
        self.arms_level = np.array([r.arms for r in self.recipes])
        # recipe inputs as column lists
        self.fuel = np.array([self.col[f] for f in I.FUELS])
        self.inputs = []
        for r in self.recipes:
            specs = []
            for x in r.inputs:
                if x == I.FUEL:
                    specs.append(self.fuel)
                else:
                    specs.append(np.array([self.col[y] for y in (x if isinstance(x, tuple) else (x,))]))
            self.inputs.append(specs)
        # hooks: technologies the simulation already has
        self.hooks = {"farming", "irrigation", "spellcraft"}
        self._layers(world, magic)
        self._land(world)
        self._reset()

    # ── the land ──
    def _layers(self, world, magic) -> None:
        bundle = world.bundle
        if not np.array_equal(np.asarray(bundle["land_cells"]), np.asarray(world.cells)):
            raise ValueError("the economy reads the bundle's land cells in the world's order, and they differ")
        f = K.fields(bundle, magic=None if magic is None else np.asarray(magic.strength))
        G, L = self.G, world.size
        self.suit = np.zeros((G, L), np.float32)
        self.price = np.zeros((G, L), np.float32)
        for i, c in enumerate(self.goods):
            ok = K.suitability(c, f) >= 0.5
            self.suit[i] = ok
            q = K.quality(c, f)
            self.price[i] = np.where(ok, np.asarray(K.GRADE_PRICE, np.float32)[K.grade(q)], 0.0)
        self.river = np.asarray(f["river"], np.float64)

    def _land(self, world) -> None:
        self.world = world

    def reland(self, world) -> None:
        """The land has changed (a sundering): drowned rows make nothing from now on."""
        self._land(world)

    def _reset(self) -> None:
        T = self.T
        self.known = np.zeros((T, 0), bool)                # per place id
        self.ferment = np.zeros(0, np.int32)               # year each place's ferment ends
        self.wealth = np.zeros(0, np.float64)
        self.arms = np.zeros(0, np.float64)
        self.sup = np.zeros((0, self.C), np.float32)       # what each place makes, as of the last update
        self.first: dict[str, dict] = {}                   # the first place to learn each technology
        self.counts: dict[str, dict] = {}                  # technology -> how -> places
        self.lost = 0
        self.year = 0

    # ── each update ──
    def step(self, year: int, settlements, trade, peoples) -> None:
        self.year = year
        if year % EVERY or trade is None:
            return
        ids = settlements.living_ids()
        n_all = len(settlements.row)
        self._grow(n_all, settlements)
        if ids.size == 0:
            return
        pos = np.full(n_all, -1, np.int64)
        pos[ids] = np.arange(ids.size)
        rows = settlements.rows_of(ids)
        sizes = settlements.size[ids]
        self._hooked(ids, rows, peoples)
        share, qfac = self._hinterland(trade, ids, pos)
        sup_raw = 1.0 - np.exp(-SAT_K * share)
        routes = self._routes(trade, pos)
        # what could be made, whatever is known: where the finding of technologies is decided
        potential = self._industry(sup_raw, np.ones((ids.size, self.C), bool), routes)
        self._discover(year, ids, rows, sizes, routes, potential[0], potential[1])
        # what is made, with what is known
        gate = ((self.need @ (~self.known[:, ids]).astype(np.int64)) == 0).T
        sup, acc = self._industry(sup_raw, gate, routes)
        self._wealth(ids, rows, sizes, routes, sup, acc, qfac, settlements)

    def _grow(self, n: int, settlements) -> None:
        have = self.known.shape[1]
        if n <= have:
            return
        T = self.T
        self.known = np.concatenate([self.known, np.zeros((T, n - have), bool)], axis=1)
        self.ferment = np.concatenate([self.ferment, np.zeros(n - have, np.int32)])
        self.wealth = np.concatenate([self.wealth, np.full(n - have, 0.5)])
        self.arms = np.concatenate([self.arms, np.zeros(n - have)])
        self.sup = np.concatenate([self.sup, np.zeros((n - have, self.C), np.float32)])
        # new places begin with what the nearest older living place knows (the settlers carry it)
        old = np.array([i for i in settlements.living_ids().tolist() if i < have], np.int64)
        if old.size:
            xyz = self.world.xyz
            for i in range(have, n):
                near = int(old[int(np.argmax(xyz[settlements.rows_of(old)] @ xyz[settlements.row[i]]))])
                self.known[:, i] = self.known[:, near]

    def _hooked(self, ids, rows, peoples) -> None:
        """The technologies the simulation already has, from what each place's people have."""
        if peoples is None:
            return
        pop = peoples.pop[:, rows]
        farms = ((peoples.farming[:, rows] * (pop > 0)).max(0) >= 0.3)
        self.known[self.tix["farming"], ids] = farms
        self.known[self.tix["irrigation"], ids] = farms & ((peoples.tech[:, rows] > 0) & (pop > 0)).any(0)
        if self.magical and self.magic is not None:
            affinity = np.array([s.get("magic_affinity", 0.5) for s in self.species])
            field = np.asarray(self.magic.strength)[rows]
            self.known[self.tix["spellcraft"], ids] = ((affinity[:, None] >= 0.2) & (pop > 0)).any(0) & (field >= 0.05)
        else:
            self.known[self.tix["spellcraft"], ids] = False
        self.hooks = {"farming", "irrigation", "spellcraft"}
        self.known[self.tix["foraging"], ids] = True
        # seafaring and delving are seeded by the simulation's own (ships, mines) but travel by knowledge as well: a
        # place that never dug a mine can learn how from the miners it buys from
        if self.seafaring is not None:
            level = self.seafaring.row_level(peoples.pop)[rows]
            self.known[self.tix["seafaring"], ids] |= level >= 1
        if self.mining is not None:
            self.known[self.tix["delving"], ids] |= self.mining.knows[:, rows].any(0)

    # ── supply and access ──
    def _hinterland(self, trade, ids, pos):
        """(n, G) share of each place's hinterland (by area) that can make each good, and the mean grade price there."""
        w = self.world
        terr = trade.territory
        owner = np.where(terr >= 0, pos[np.maximum(terr, 0)], -1)
        owner[w.drowned] = -1
        cells = np.flatnonzero(owner >= 0)
        n = ids.size
        share, qfac = np.zeros((n, self.G)), np.ones((n, self.G))
        if cells.size == 0:
            return share, qfac
        order = np.argsort(owner[cells], kind="stable")
        cells = cells[order]
        who = owner[cells]
        starts = np.flatnonzero(np.r_[True, who[1:] != who[:-1]])
        present = who[starts]
        area = w.area_km2[cells]
        total = np.add.reduceat(area, starts)
        have = np.add.reduceat(self.suit[:, cells] * area, starts, axis=1)               # (G, m)
        paid = np.add.reduceat(self.price[:, cells] * area, starts, axis=1)
        share[present] = (have / total).T
        qfac[present] = np.where(have > 0, paid / np.maximum(have, 1e-12), 1.0).T
        return share, qfac

    def _routes(self, trade, pos) -> dict:
        a, b = pos[trade.a], pos[trade.b]
        ok = (a >= 0) & (b >= 0)
        a, b = a[ok], b[ok]
        flow, sea = trade.flow[ok], trade.sea[ok]
        cost = np.minimum(np.nan_to_num(trade.cost[ok], nan=1e4, posinf=1e4), 1e4)
        haul = cost * np.where(sea, SEA_HAUL, 1.0)
        keep = np.exp(-haul[:, None] * (BULK0 + self.bulk)[None, :] / HAUL_KM) \
            * np.exp(-cost[:, None] * self.perish[None, :] / SPOIL_KM)
        return {"a": a, "b": b, "flow": flow, "keep": (flow[:, None] ** FLOW_POWER) * keep}

    def _relax(self, sup, routes) -> np.ndarray:
        acc = sup.copy()
        a, b, keep = routes["a"], routes["b"], routes["keep"]
        if a.size == 0:
            return acc
        for _ in range(ROUNDS):
            new = acc.copy()
            np.maximum.at(new, a, keep * acc[b])
            np.maximum.at(new, b, keep * acc[a])
            acc = new
        return acc

    def _industry(self, sup_raw, gate, routes):
        """(supply, access) of all columns: raw goods gated by technology, recipes made from what is to hand."""
        n, G = sup_raw.shape
        sup = np.zeros((n, self.C))
        sup[:, :G] = sup_raw * gate[:, :G]
        acc = self._relax(sup, routes)
        for _ in range(2):                                        # (made things can be had by neighbours; again)
            for j in range(self.R):
                made = self._made(acc, j) * gate[:, G + j]
                sup[:, G + j] = made
                acc[:, G + j] = np.maximum(acc[:, G + j], made)
            acc = self._relax(sup, routes)
        return sup, acc

    def _made(self, acc, j) -> np.ndarray:
        low = np.full(acc.shape[0], np.inf)
        logs = np.zeros(acc.shape[0])
        for cols in self.inputs[j]:
            a = acc[:, cols].max(1)
            low = np.minimum(low, a)
            logs += np.log(np.maximum(a, 1e-3))
        made = np.exp(logs / len(self.inputs[j]))
        return np.where(low >= MIN_INPUT, made, 0.0)

    # ── knowledge ──
    def _discover(self, year, ids, rows, sizes, routes, sup_pot, acc_pot) -> None:
        T, n = self.T, ids.size
        known = self.known[:, ids].copy()
        managed = np.array([t.id in self.hooks or t.id == "foraging" for t in self.techs])
        cap = np.clip((sizes[None, :] / np.array(CAP_REF)[self.age][:, None]) ** 0.5, 0, 1)
        local, total = np.full((T, n), NO_INPUTS), np.full((T, n), NO_INPUTS)
        for t in range(T):
            cols = self.opened[t]
            if cols:
                local[t] = sup_pot[:, cols].max(1)                # any one of the goods it opens, abundant
                total[t] = acc_pot[:, cols].max(1)
        imported = np.maximum(total - local, 0.0)
        a, b, flow = routes["a"], routes["b"], routes["flow"]
        regular = np.minimum(np.bincount(a, flow, minlength=n) + np.bincount(b, flow, minlength=n), 1.0)
        in_ferment = (self.ferment[ids] > year)
        before = known.copy()
        new_how = np.zeros((T, n), np.int8)                       # 1 local, 2 trade, 3 spread, 4 leap, 5 cascade
        newly = np.zeros((T, n), bool)
        for step in range(1 + CASCADES):
            unmet = (self.req @ (~known).astype(np.int64))
            ready = unmet == 0
            if step:
                eligible = ready & ~ready_before & ~known & ~managed[:, None]
            else:
                eligible = ~known & ~managed[:, None]
            boost = 1.0 + (FERMENT_BOOST - 1.0) * in_ferment[None, :]
            spread = np.zeros((n, T))
            if a.size:
                np.add.at(spread, a, flow[:, None] * known[:, b].T)
                np.add.at(spread, b, flow[:, None] * known[:, a].T)
            spread = np.minimum(spread.T, 1.0)
            reach = np.clip((sizes[None, :] / (0.5 * np.array(CAP_REF)[self.age][:, None])) ** 0.5, 0, 1)
            p_local = LOCAL * local * cap * boost
            p_trade = LOCAL * TRADE * imported * regular[None, :] * cap * boost
            p_spread = SPREAD * (1 - FRICTION) * spread * reach * boost
            p_leap = LOCAL * LEAP * np.maximum(total, local) * cap * boost
            # a leap skips one step, not an age: the missing prerequisite must itself be within reach, and the technology
            # no more than one age beyond the best the place has
            best = (known * (self.age + 1)[:, None]).max(0) - 1
            hop = (self.req @ (~known).astype(np.int64)) == 1
            one_missing = hop & (self.age[:, None] <= best[None, :] + 1)
            p = np.where(ready, p_local + p_trade + p_spread, np.where(one_missing, p_leap, 0.0))
            if step:                                           # a cascade: what has just become possible, if the inputs are there
                p = np.where(ready, CASCADE * np.minimum(1.0, local + imported) * cap, 0.0)
            p = np.clip(p * self.rate, 0.0, 1.0) * eligible
            tag = f"economy.learn{step}"
            u = rng.uniform(self.seed, tag, year, (np.arange(T)[:, None] * BIG + ids[None, :]).ravel()).reshape(T, n)
            got = u < p
            if not got.any():
                break
            part = np.stack([np.where(ready, p_local, 0.0), np.where(ready, p_trade, 0.0), np.where(ready, p_spread, 0.0),
                             np.where(~ready, p_leap, 0.0)])
            how = np.argmax(part, axis=0) + 1
            if step:
                how = np.full((T, n), 5, np.int8)
            ready_before = ready
            known |= got
            new_how = np.where(got & ~newly, how, new_how)
            newly |= got
        # ferment: a place that learned something may begin to ferment
        if newly.any():
            who = np.flatnonzero(newly.any(0))
            u = rng.uniform(self.seed, "economy.ferment", year, ids[who])
            self.ferment[ids[who[u < FERMENT_P]]] = year + FERMENT_YEARS
        # loss: far too small, and nobody near knows
        if a.size:
            near = np.zeros((n, T))
            np.add.at(near, a, known[:, b].T.astype(float))
            np.add.at(near, b, known[:, a].T.astype(float))
        else:
            near = np.zeros((n, T))
        small = sizes[None, :] < LOSS_BELOW * np.array(CAP_REF)[self.age][:, None]
        at_risk = known & ~newly & small & (self.age[:, None] >= 2) & ~managed[:, None] & (near.T == 0)
        if at_risk.any():
            u = rng.uniform(self.seed, "economy.lose", year, (np.arange(T)[:, None] * BIG + ids[None, :]).ravel()).reshape(T, n)
            gone = at_risk & (u < LOSS * self.rate)
            known &= ~gone
            self.lost += int(gone.sum())
        # the ledger
        names = {v: k for k, v in {"local": 1, "trade": 2, "spread": 3, "leap": 4, "cascade": 5}.items()}
        for t, p in zip(*np.nonzero(newly)):
            tech, how = self.techs[t].id, names[int(new_how[t, p])]
            self.counts.setdefault(tech, {})
            self.counts[tech][how] = self.counts[tech].get(how, 0) + 1
            if tech not in self.first:
                self.first[tech] = {"year": int(year), "place": int(ids[p]), "how": how}
        self.known[:, ids] = known

    # ── wealth ──
    def _wealth(self, ids, rows, sizes, routes, sup, acc, qfac, settlements) -> None:
        n, G = ids.size, self.G
        worth = self.worth
        scarce = 1.0 - (sup >= 0.3).mean(0) if n else np.ones(self.C)
        scarce = np.clip(scarce, SCARCE_MIN, 1.0)
        grade = np.ones((n, self.C))
        grade[:, :G] = qfac
        made = (sup * grade * (worth * (0.3 + 0.7 * scarce))[None, :]).sum(1) / worth.sum()
        access = (acc * worth[None, :]).sum(1) / worth.sum()
        commerce = np.zeros(n)
        a, b, flow = routes["a"], routes["b"], routes["flow"]
        if a.size:
            diff = (np.abs(sup[a] - sup[b]) * worth[None, :]).sum(1) / worth.sum()
            term = flow * (0.5 + COMPLEMENT * diff)
            commerce = np.bincount(a, term, minlength=n) + np.bincount(b, term, minlength=n)
        w = self.world
        coast = w.coast[rows]
        mouth = coast & (w.river_q[rows] >= RIVER_MOUTH)
        raw = W_MADE * made + W_ACCESS * access + W_COMMERCE * 0.2 * commerce + W_MOUTH * mouth + W_HARBOUR * coast
        middle = max(float(np.median(raw)), 1e-9)
        wealth = raw / (raw + middle)
        # the best arms each place can make
        arms = (sup[:, G:] * self.arms_level[None, :]).max(1) if self.R else np.zeros(n)
        self.wealth[ids] = wealth
        self.arms[ids] = arms
        self.sup[ids] = sup.astype(np.float32)
        dead = np.setdiff1d(np.arange(self.wealth.size), ids)
        self.wealth[dead] = 0.5
        self.arms[dead] = 0.0
        self.sup[dead] = 0.0
        self.known[:, dead] = False
        settlements.set_wealth(np.arange(self.wealth.size), self.wealth)

    # ── read by others ──
    def complement(self, a_ids, b_ids) -> np.ndarray:
        """0 to 1: how different what the places in each pair make (as of the last update) is, by worth."""
        a_ids, b_ids = np.asarray(a_ids, np.int64), np.asarray(b_ids, np.int64)
        out = np.zeros(a_ids.size)
        n = self.sup.shape[0]
        ok = (a_ids < n) & (b_ids < n)
        if ok.any():
            d = (np.abs(self.sup[a_ids[ok]] - self.sup[b_ids[ok]]) * self.worth[None, :]).sum(1) / self.worth.sum()
            out[ok] = np.clip(COMPLEMENT * d, 0, 1)
        return out

    def row_arms(self, territory) -> np.ndarray:
        """(L,) the arms of the place whose hinterland each row is (0 where none)."""
        ok = (territory >= 0) & (territory < self.arms.size)
        out = np.zeros(territory.size)
        out[ok] = self.arms[territory[ok]]
        return out

    def row_wealth(self, territory) -> np.ndarray:
        """(L,) the wealth of the place whose hinterland each row is (0.5, the middle, where none)."""
        ok = (territory >= 0) & (territory < self.wealth.size)
        out = np.full(territory.size, 0.5)
        out[ok] = self.wealth[territory[ok]]
        return out

    def summary(self, settlements=None) -> dict:
        alive = None if settlements is None else settlements.living_ids()
        known = self.known if alive is None else self.known[:, alive]
        return {"techs": {t.id: int(known[i].sum()) for i, t in enumerate(self.techs)},
                "first": {k: dict(v) for k, v in self.first.items()},
                "counts": {k: dict(v) for k, v in self.counts.items()}, "lost": int(self.lost)}

    # ── saving ──
    def state(self) -> dict:
        return {"known": self.known.copy(), "ferment": self.ferment.copy(), "wealth": self.wealth.copy(),
                "arms": self.arms.copy(), "sup": self.sup.copy(),
                "first": {k: dict(v) for k, v in self.first.items()},
                "counts": {k: dict(v) for k, v in self.counts.items()}, "lost": int(self.lost)}

    def load(self, state: dict) -> None:
        self._reset()
        self.known = np.array(state["known"])
        self.ferment = np.array(state["ferment"])
        self.wealth = np.array(state["wealth"])
        self.arms = np.array(state["arms"])
        self.sup = np.array(state["sup"])
        self.first = {k: dict(v) for k, v in state["first"].items()}
        self.counts = {k: dict(v) for k, v in state["counts"].items()}
        self.lost = int(state["lost"])
