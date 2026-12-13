"""Economy: what each place can make, get and learn, and the wealth that follows.

Contract: docs/reference/economy-design.md. Built on commodities.py (the raw goods and the ladder of technologies) and
industry.py (recipes). Off unless the scenario's [economy] switch is on (it needs trade). Every EVERY years, right
after trade has rebuilt its network, for each living place:

1. SUPPLY. What its trade hinterland (the rows trade gave it) can make: the share of its land (by area) where each
   raw good can be had (commodities.suitability), saturating (a few cells of tin are enough to have some tin), and
   the average grade there. Goods need their technology; a place that does not know it makes none.
2. ACCESS. What a place can lay hands on: its own supply, and its neighbours', carried along the routes. A good's
   share that survives a route falls with the route's cost times its bulk (sea routes carry bulk far cheaper) and
   with its perishability. Two rounds reach neighbours of neighbours. Recipes (industry.py) are made from what a
   place has access to (the geometric mean of its inputs) when it knows their technology, then travel the same way.
3. KNOWLEDGE. A place can learn a technology only when it knows EVERY technology it rests on (commodities.TECHS
   `requires`): no mechanism skips a step, and a place that loses a technology loses all that rests on it (`_close`).
   Four ways, none the only one, each acting only among technologies whose prerequisites are all known:
     local    where the goods it opens are abundant (the problem and the thing it needs are together: the Grainbound's
              first working version), by the place's size;
     trade    where they are got by trade regularly (rare: a smith who buys ore does not often find the furnace);
     spread   from neighbours along the routes, carried by those who travel, against friction;
     inspired a breakthrough with no inputs behind it, only a ready mind (the way writing and law and the like are found).
   Technology tends to leap, not creep: a place in ferment (it found something lately) has several times the chance, a
   find may open the next step at once (a cascade), a place with schools and writing finds more (the `learning`
   effect), and some technologies wait years after one they rest on (GAPS: iron after bronze). The finding of later
   ages is harder (PACE). Farming, irrigation, seafaring, delving and spellcraft already exist in the simulation: a
   place knows them when its people do. A place that shrinks far below what a technology needs may lose it unless a
   neighbour still has it. A new place starts with what the nearest older one knows.
   What knowing does (commodities.Tech.fx, summed with diminishing returns and a cap, FX_CAP): effect(name) per place,
   row_effect(name, territory) per land row. farm and health act on the year's conditions (apply), health also raises
   a place's size ceiling (settlements), mobility and sea cut the cost of routes (trade), learning the chance of
   finding, admin and defence and arms are read by realms (arms also adds to a place's arms).
   commerce multiplies the commerce term of wealth; sea also gives a harbour a share of wealth (its own ships).
   The ledger: `first` (anywhere), `counts`, `recent`; realm_firsts (each realm's first knowing of a technology, and
   institutions reaching its capital) feeds the annals' discovery_realm and institution records (DESCRIBE).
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
GAPS = {"iron-working": ("bronze-working", 150),         # a technology that must wait years after one of its prerequisites is known at the place
        "steelmaking": ("iron-working", 120), "bureaucracy": ("code-of-law", 80), "printing": ("papermaking", 150),
        "banking": ("minting", 100), "gunpowder": ("alchemy", 100), "cannon": ("gunpowder", 150),
        "steam-power": ("blast-furnace", 180), "railways": ("steam-power", 60), "scientific-method": ("printing", 150),
        "germ-theory": ("microscopy", 80), "heavy-plough": ("iron-working", 60), "sanitation": ("sewers", 50),
        "blast-furnace": ("iron-working", 120), "electrolysis": ("blast-furnace", 200), "drilling": ("blast-furnace", 200),
        "microscopy": ("optics", 120), "public-finance": ("banking", 150), "constitution": ("parliament", 150),
        "universities": ("libraries", 80), "public-health": ("sanitation", 80)}
ALSO_PROMPTS = {"bronze-working": ("copper", "tin")}    # smiths with copper to hand try alloys before they have the tin
PROSPECT = 4                 # hops of land beyond a place's own fields in which its people find ore
MIN_INPUT = 0.05             # an input below this is as good as missing
WORTH = {1: 1.0, 2: 2.0, 3: 4.0, 4: 8.0, 5: 16.0}   # by value class
SCARCE_MIN = 0.1             # a good every place has still counts this much of its worth
# knowledge
CAP_REF = (1.0, 60.0, 150.0, 400.0, 1200.0, 4000.0)   # people a place needs to find (and keep) a technology, by age
LOCAL = 3.0e-3               # chance per update at full inputs and capacity
TRADE = 0.4                  # trade-fed finding, as a share of local (and x how regular the trade is)
SPREAD = 0.08                # chance per update per unit of summed route flow from neighbours that know it (round 5
                             # fix-up: 0.06 left the median spread lag near 2,000 years on most worlds)
REACH_SHARE = 0.2           # spread reaches a place in full at this share of what it needs to find the technology ...
REACH_POWER = 0.35          # ... and below that as (size / (REACH_SHARE x CAP_REF)) ** this (round 6: was 0.5 and 0.5; small
                             # places learned too slowly and the median spread lag stayed near 2,000 years)
SPREAD_POWER = 0.35          # the summed flow counts as flow ** this (round 6, was 1: a thin route still carries news to a hamlet)
FRICTION = 0.4               # share of spread that is lost to those who live by the old way
PACE = (1.0, 1.0, 0.9, 0.55, 0.25, 0.08)   # finding (not spreading) gets this much harder by age: the late ages wait on the long climb
INSPIRE = 0.5                # a breakthrough with no inputs behind it, as a share of local, for a technology whose prerequisites are known
LEARN_GAIN = 1.0             # a place with learning effect 1 finds things this many times more readily again
FERMENT_P = 0.3              # chance that a place that learned something enters ferment ...
FERMENT_YEARS = 80
FERMENT_BOOST = 4.0          # ... and its chances are this many times higher meanwhile
CASCADE = 0.25               # chance the next step follows at once (up to CASCADES times in an update)
CASCADES = 2
CASCADE_MAX_AGE = 4          # cascades reach technologies of this age at most (round 6: 4, so that the Industry age, age 5,
                             # waits on its own finds once faster spreading has made more places ready for it)
NO_INPUTS = 0.25             # a technology that opens no goods of its own is found as if inputs were this abundant
LOSS = 0.01                  # chance per update that a place far too small for a technology loses it ...
LOSS_BELOW = 0.35            # ... when under this share of what it needs, with no neighbour who knows it
# wealth
W_MADE, W_ACCESS, W_COMMERCE = 1.0, 0.5, 1.0
COMPLEMENT = 3.0             # how many times the difference between two ends' goods counts in commerce
W_MOUTH, W_HARBOUR = 0.15, 0.05
W_SEA = 0.3                  # a harbour's share from its ships: coast x the sea effect of what it knows (rigging, navigation...)
SEA_COMMERCE = 1.0           # ... and its commerce counts (1 + this x that) times as much (the sea carries its trade further)
COMMERCE_GAIN = 1.0          # commerce counts (1 + this x the commerce effect: coin, guilds, credit) times as much
RIVER_MOUTH = 50.0           # m3/s of a river at the coast that makes a mouth
FLOW_POWER = 1.0
BIG = 1_000_000              # separates the keys of technologies
# what knowing technologies does (commodities.Tech.fx): per effect, the cap of the diminishing sum  cap x (1 - exp(-sum / cap))
FX_CAP = {"farm": 0.6, "health": 1.0, "admin": 1.0, "mobility": 0.7, "sea": 0.7, "learning": 1.0, "defence": 1.0, "arms": 0.6,
          "commerce": 0.5}
FARM_GAIN = 0.6              # farm_factor x (1 + this x farm effect): at most +36 % from the whole of the farming arts
WILD_GAIN = 0.15             # the same, of what gathering and hunting give (nets, traps, better tools)
HEALTH_DEATH = 0.6           # a bad year kills (1 - this x health effect) of what it would have


class Economy:
    def __init__(self, world, scenario, seed: int, magic=None):
        self.seed = int(seed)
        self.rate = float(scenario.economy["rate"])
        self.species = scenario.species
        self.magical = bool(scenario.magic["enabled"])
        self.world = world
        self.peoples = self.mining = self.seafaring = self.magic = None      # set by the engine
        self.woods = None                                   # likewise: felled woods give less timber
        self.goods, self.recipes, self.techs = K.TREE, I.RECIPES, K.TECHS
        G, R, T = len(self.goods), len(self.recipes), len(self.techs)
        self.G, self.R, self.T, self.C = G, R, T, G + R
        self.col = {c.id: i for i, c in enumerate(self.goods)}
        self.mineral = np.array([c.path.startswith("Minerals/") for c in self.goods])
        self.woody = np.flatnonzero([c.path.startswith(("Natural Resources/Wood", "Natural Resources/Fuel/Firewood"))
                                     for c in self.goods])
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
        for tech, ids in ALSO_PROMPTS.items():                # what else stirs the finding of a technology
            self.opened[self.tix[tech]] += [self.col[x] for x in ids]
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
        # effects per technology
        self.fxv = {e: np.array([t.fx.get(e, 0.0) for t in self.techs]) for e in K.EFFECTS}
        self.trade = None                                     # set by the engine: where each row's place is (hinterlands)
        self.politics = None                                  # set by the engine when realms have regimes: their effect on towns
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
        self.since = np.zeros((T, 0), np.int32)            # the year each was learned there
        self.ferment = np.zeros(0, np.int32)               # year each place's ferment ends
        self.wealth = np.zeros(0, np.float64)
        self.arms = np.zeros(0, np.float64)
        self.sup = np.zeros((0, self.C), np.float32)       # what each place makes, as of the last update
        self.first: dict[str, dict] = {}                   # the first place to learn each technology
        self.counts: dict[str, dict] = {}                  # technology -> how -> places
        self.lost = 0
        self.year = 0
        self.recent: list = []                              # (technology index, place, id, how) learned in the last update
        self.patron: dict = {}                              # place -> wealth a merchant or maker there adds (characters.py)
        self.recent_year = -1                               # the year `recent` was written
        self.realm_known: dict = {}                         # realm id -> (T,) bool: known by any of its towns, as last seen
        self.realm_inst: dict = {}                          # realm id -> (T,) bool: institutions its capital has known
        self.inst_firsts: list = []                         # (realm, tech, how, place) from the last realm_firsts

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
        self.since = np.concatenate([self.since, np.zeros((T, n - have), np.int32)], axis=1)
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
                self.since[:, i] = self.since[:, near]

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
    def _prospect(self, owner) -> np.ndarray:
        """Each land row's place as far as prospectors go: the hinterland, and PROSPECT hops of land beyond it."""
        w = self.world
        far = owner.copy()
        land = ~w.drowned
        walk = ~w.edge_sea
        a, b = w.edge_src[walk], w.edge_dst[walk]
        for _ in range(PROSPECT):
            take = (far[a] >= 0) & (far[b] < 0) & land[b]
            if not take.any():
                break
            order = np.argsort(a[take], kind="stable")
            tb, ta = b[take][order][::-1], a[take][order][::-1]      # the lowest-numbered claimant wins, deterministically
            far[tb] = far[ta]
        return far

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
        if self.woods is not None:                       # timber and firewood only from the woods still standing
            stands = area * (1 - self.woods.cleared[cells])
            for g in self.woody:
                have[g] = np.add.reduceat(self.suit[g, cells] * stands, starts)
                paid[g] = np.add.reduceat(self.price[g, cells] * stands, starts)
        if self.mineral.any():                           # deposits are prospected beyond the fields a place works
            far = self._prospect(owner)
            fc = np.flatnonzero(far >= 0)
            fo = np.argsort(far[fc], kind="stable")
            fc = fc[fo]
            fwho = far[fc]
            fst = np.flatnonzero(np.r_[True, fwho[1:] != fwho[:-1]])
            fpres = fwho[fst]
            fa = w.area_km2[fc]
            fhave = np.add.reduceat(self.suit[:, fc] * fa, fst, axis=1)
            fpaid = np.add.reduceat(self.price[:, fc] * fa, fst, axis=1)
            idx = np.searchsorted(present, fpres)
            for g in np.flatnonzero(self.mineral):
                have[g] = 0.0
                paid[g] = 0.0
                have[g, idx] = fhave[g]
                paid[g, idx] = fpaid[g]
        share[present] = np.minimum(have / total, 1.0).T
        qfac[present] = np.where(have > 0, paid / np.maximum(have, 1e-12), 1.0).T
        return share, qfac

    def _routes(self, trade, pos) -> dict:
        a, b = pos[trade.a], pos[trade.b]
        ok = (a >= 0) & (b >= 0)
        a, b = a[ok], b[ok]
        flow, sea = trade.flow[ok], trade.sea[ok]
        cost = np.minimum(np.nan_to_num(trade.cost[ok], nan=1e4, posinf=1e4), 1e4)
        if self.politics is not None:                       # the realms' orders: dearer or cheaper hops inside and across borders
            cost = cost * self.politics.hop_factor(trade.a[ok], trade.b[ok])
        haul = cost * np.where(sea, SEA_HAUL, 1.0)
        keep = np.exp(-haul[:, None] * (BULK0 + self.bulk)[None, :] / HAUL_KM) \
            * np.exp(-cost[:, None] * self.perish[None, :] / SPOIL_KM)
        return {"a": a, "b": b, "flow": flow, "keep": (flow[:, None] ** FLOW_POWER) * keep}

    def _relax(self, sup, routes) -> np.ndarray:
        acc = sup.copy()
        a, b, keep = routes["a"], routes["b"], routes["keep"]
        if a.size == 0:
            return acc
        # every route offers each end what the other has: gathered by receiving town, its offers side by side
        to = np.concatenate([a, b])
        order = np.argsort(to, kind="stable")
        frm = np.concatenate([b, a])[order]
        to = to[order]
        first = np.flatnonzero(np.concatenate([[True], to[1:] != to[:-1]]))
        towns, kept = to[first], np.concatenate([keep, keep])[order].T      # (goods by offers: quicker to run along)
        for _ in range(ROUNDS):
            offers = kept * np.take(acc.T, frm, axis=1)
            new = acc.copy()
            new[towns] = np.maximum(new[towns], np.maximum.reduceat(offers, first, axis=1).T)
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
    def _close(self, known: np.ndarray) -> np.ndarray:
        """(T, n): `known` without any technology whose prerequisites are not all known (so a loss takes with it
        everything that rests on it, down the tree)."""
        for _ in range(self.T):
            bad = known & ((self.req @ (~known).astype(np.int64)) > 0)
            if not bad.any():
                break
            known = known & ~bad
        return known

    def _discover(self, year, ids, rows, sizes, routes, sup_pot, acc_pot) -> None:
        T, n = self.T, ids.size
        known = self._close(self.known[:, ids].copy())
        since = self.since[:, ids].copy()
        managed = np.array([t.id in self.hooks or t.id == "foraging" for t in self.techs])
        cap = np.clip((sizes[None, :] / np.array(CAP_REF)[self.age][:, None]) ** 0.5, 0, 1)
        pace = np.array(PACE)[self.age][:, None]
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
        learn = 1.0 + LEARN_GAIN * self._fx(known, "learning")      # schools and writing make the next finding likelier
        if self.politics is not None:                              # a realm's order helps or hinders its towns' learning
            learn = learn * self.politics.place_effect("learn", self.known.shape[1])[ids]
        new_how = np.zeros((T, n), np.int8)                       # 1 local, 2 trade, 3 spread, 4 inspired, 5 cascade
        newly = np.zeros((T, n), bool)
        ready_before = None
        for step in range(1 + CASCADES):
            # a technology can be learned only where EVERY prerequisite is known: nothing is ever skipped
            ready = (self.req @ (~known).astype(np.int64)) == 0
            if step:
                eligible = ready & ~ready_before & ~known & ~managed[:, None]
            else:
                eligible = ~known & ~managed[:, None]
            for tech, (first, gap) in GAPS.items():           # the later one waits for the earlier to have been known a while
                eligible[self.tix[tech]] &= ~(known[self.tix[first]] & (since[self.tix[first]] + gap > year)) & known[self.tix[first]]
            boost = (1.0 + (FERMENT_BOOST - 1.0) * in_ferment[None, :]) * learn[None, :]
            spread = np.zeros((n, T))
            if a.size:
                np.add.at(spread, a, flow[:, None] * known[:, b].T)
                np.add.at(spread, b, flow[:, None] * known[:, a].T)
            spread = np.minimum(spread.T, 1.0) ** SPREAD_POWER
            reach = np.clip((sizes[None, :] / (REACH_SHARE * np.array(CAP_REF)[self.age][:, None])) ** REACH_POWER, 0, 1)
            p_local = LOCAL * local * cap * boost * pace
            p_trade = LOCAL * TRADE * imported * regular[None, :] * cap * boost * pace
            p_spread = SPREAD * (1 - FRICTION) * spread * reach * boost
            p_inspire = LOCAL * INSPIRE * cap * boost * pace            # a thinker's breakthrough: no inputs needed, only a ready mind
            p = np.where(ready, p_local + p_trade + p_spread + p_inspire, 0.0)
            if step:                                           # a cascade: what has just become possible, if the inputs are there
                p = np.where(ready & (self.age <= CASCADE_MAX_AGE)[:, None], CASCADE * np.minimum(1.0, local + imported) * cap * pace, 0.0)
            p = np.clip(p * self.rate, 0.0, 1.0) * eligible
            tag = f"economy.learn{step}"
            u = rng.uniform(self.seed, tag, year, (np.arange(T)[:, None] * BIG + ids[None, :]).ravel()).reshape(T, n)
            got = u < p
            if not got.any():
                break
            # which way it came: drawn in proportion to the four chances (not the likeliest, which would call
            # nearly every find made where a neighbour knew it spread)
            ways = np.cumsum(np.stack([p_local, p_trade, p_spread, p_inspire]), axis=0)
            w = rng.uniform(self.seed, f"economy.how{step}", year, (np.arange(T)[:, None] * BIG + ids[None, :]).ravel()).reshape(T, n)
            how = np.minimum((w[None, :, :] * ways[-1][None, :, :] >= ways).sum(0), 3) + 1
            if step:
                how = np.full((T, n), 5, np.int8)
            ready_before = ready
            since = np.where(got & ~known, year, since)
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
            if gone.any():
                kept = self._close(known & ~gone)               # what rests on a lost technology goes with it
                self.lost += int((known & ~kept).sum())
                known = kept
                newly &= known
        # the ledger
        names = {v: k for k, v in {"local": 1, "trade": 2, "spread": 3, "inspired": 4, "cascade": 5}.items()}
        self.recent = []
        self.recent_year = int(year)
        for t, p in zip(*np.nonzero(newly)):
            tech, how = self.techs[t].id, names[int(new_how[t, p])]
            self.recent.append((int(t), int(ids[p]), tech, how))
            self.counts.setdefault(tech, {})
            self.counts[tech][how] = self.counts[tech].get(how, 0) + 1
            if tech not in self.first:
                self.first[tech] = {"year": int(year), "place": int(ids[p]), "how": how}
        self.known[:, ids] = known
        self.since[:, ids] = np.where(known, since, 0)

    # ── the realms' own firsts (annals: discovery_realm, institution) ──
    def realm_firsts(self, year, realms=None) -> list:
        """[(realm id, tech, how, place)] for technologies that one of a realm's towns learned in this year's update and
        that none of its towns knew before (one record per realm and technology, ever: a realm that gains a town which
        already knows something, or is founded knowing it, takes it in silently). Also sets `inst_firsts`, the same
        tuples for institution technologies (INSTITUTIONS) that the realm's capital learned this update and has not
        known before. Call once a year, after the update (the engine's _world_news); empty in other years."""
        self.inst_firsts = []
        if realms is None or self.recent_year != int(year) or not self.recent:
            return []
        owner = np.asarray(realms.owner)
        n = min(owner.size, self.known.shape[1])
        own = owner[:n]
        learned = {}                                         # (realm, tech index) -> (place, how), the lowest place id
        for t, place, _, how in self.recent:
            if place < n and own[place] >= 0:
                key = (int(own[place]), int(t))
                if key not in learned or place < learned[key][0]:
                    learned[key] = (int(place), how)
        out = []
        inst = self._inst_mask()
        for r in np.unique(own[own >= 0]).tolist():
            have = self.known[:, np.flatnonzero(own == r)].any(1)
            seen = self.realm_known.get(r)
            new = have if seen is None else have & ~seen
            for t in np.flatnonzero(new).tolist():
                if (r, t) in learned:
                    place, how = learned[(r, t)]
                    out.append((r, self.techs[t].id, how, place))
            self.realm_known[r] = have if seen is None else seen | have
            cap = int(realms.realm_list[r]["capital"]) if r < len(realms.realm_list) else -1
            if 0 <= cap < n:
                at = self.known[:, cap] & inst
                before = self.realm_inst.get(r)
                fresh = at if before is None else at & ~before
                for t in np.flatnonzero(fresh).tolist():
                    for t2, place, tech, how in self.recent:
                        if t2 == t and place == cap:
                            self.inst_firsts.append((r, tech, how, cap))
                            break
                self.realm_inst[r] = at if before is None else before | at
        return out

    def _inst_mask(self) -> np.ndarray:
        return np.array([t.id in INSTITUTIONS for t in self.techs])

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
        known = self.known[:, ids]
        harbour = coast * self._fx(known, "sea")                 # ships of its own carry its trade
        trading = 1.0 + COMMERCE_GAIN * self._fx(known, "commerce") + SEA_COMMERCE * harbour
        raw = W_MADE * made + W_ACCESS * access + W_COMMERCE * 0.2 * commerce * trading + W_MOUTH * mouth \
            + W_HARBOUR * coast + W_SEA * harbour
        middle = max(float(np.median(raw)), 1e-9)
        wealth = raw / (raw + middle)
        if self.patron:                                  # merchants and makers (characters.py)
            wealth = np.clip(wealth + np.array([self.patron.get(int(i), 0.0) for i in ids]), 0.0, 1.0)
        if self.politics is not None:                    # what the realm's order adds or takes (politics.py)
            wealth = np.clip(wealth + self.politics.place_effect("wealth", self.known.shape[1])[ids], 0.0, 1.0)
        # the best arms each place can make, and what drill, armour and siegecraft add
        arms = (sup[:, G:] * self.arms_level[None, :]).max(1) if self.R else np.zeros(n)
        arms = arms + self._fx(self.known[:, ids], "arms")
        self.wealth[ids] = wealth
        self.arms[ids] = arms
        self.sup[ids] = sup.astype(np.float32)
        dead = np.setdiff1d(np.arange(self.wealth.size), ids)
        self.wealth[dead] = 0.5
        self.arms[dead] = 0.0
        self.sup[dead] = 0.0
        self.known[:, dead] = False
        self.since[:, dead] = 0
        settlements.set_wealth(np.arange(self.wealth.size), self.wealth)
        settlements.set_health(np.arange(self.wealth.size), self.effect("health"))

    # ── effects of what is known ──
    def _fx(self, known, name) -> np.ndarray:
        """(n,) the named effect of the technologies in each column of `known`: a diminishing, capped sum."""
        cap = FX_CAP[name]
        return cap * (1.0 - np.exp(-(self.fxv[name] @ known) / cap))

    def effect(self, name) -> np.ndarray:
        """(n places in all,) the named effect (farm, health, admin, mobility, sea, learning, defence, arms) of what
        each place knows: 0 where it knows nothing that has one (and for places gone)."""
        return self._fx(self.known, name)

    def row_effect(self, name, territory) -> np.ndarray:
        """(L,) the effect of the place whose hinterland each row is (0 where none), like row_arms."""
        ok = (territory >= 0) & (territory < self.known.shape[1])
        out = np.zeros(territory.size)
        if ok.any():
            out[ok] = self.effect(name)[territory[ok]]
        return out

    def knows(self, place_id, tech_id) -> bool:
        """Does the place know the technology?"""
        return bool(0 <= place_id < self.known.shape[1] and self.known[self.tix[tech_id], place_id])

    def apply(self, year, conditions) -> None:
        """The year's conditions as the arts of each hinterland change them: farm and wild factors up with farming
        techniques, the dead of a bad year down with health. Like climate.apply: called by the engine each year."""
        if self.trade is None or self.known.shape[1] == 0:
            return
        terr = self.trade.territory
        if not (terr >= 0).any():
            return
        farm = self.row_effect("farm", terr)
        if self.politics is not None:                       # manors and collectives on the land (politics.py)
            ok = (terr >= 0) & (terr < self.known.shape[1])
            plus = np.zeros(terr.size)
            plus[ok] = self.politics.place_effect("farm", self.known.shape[1])[terr[ok]] - 1.0
        health = self.row_effect("health", terr)
        conditions.farm_factor = conditions.farm_factor * (1.0 + FARM_GAIN * farm)
        if self.politics is not None:
            conditions.farm_factor = conditions.farm_factor * (1.0 + plus)
        conditions.wild_factor = conditions.wild_factor * (1.0 + WILD_GAIN * farm)
        conditions.death = conditions.death * (1.0 - HEALTH_DEATH * health)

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

    def covets(self, mine: int, theirs: int) -> tuple[float, str | None]:
        """(0 to 1, the good) how much of worth the place `theirs` makes and `mine` does not, and the dearest such good."""
        n = self.sup.shape[0]
        if mine >= n or theirs >= n:
            return 0.0, None
        want = np.maximum(self.sup[theirs] - self.sup[mine], 0.0) * self.worth
        total = float(want.sum() / self.worth.sum())
        names = [c.id for c in self.goods] + [r.id for r in self.recipes]
        return float(np.clip(COMPLEMENT * total, 0, 1)), names[int(np.argmax(want))] if want.max() > 0.05 else None

    def place_wealth(self, i: int) -> float:
        return float(self.wealth[i]) if i < self.wealth.size else 0.5

    def place_arms(self, i: int) -> float:
        return float(self.arms[i]) if i < self.arms.size else 0.0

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
        return {"known": self.known.copy(), "since": self.since.copy(), "ferment": self.ferment.copy(), "wealth": self.wealth.copy(),
                "arms": self.arms.copy(), "sup": self.sup.copy(),
                "first": {k: dict(v) for k, v in self.first.items()},
                "counts": {k: dict(v) for k, v in self.counts.items()}, "lost": int(self.lost),
                "realm_known": {r: v.copy() for r, v in self.realm_known.items()},
                "realm_inst": {r: v.copy() for r, v in self.realm_inst.items()}}

    def load(self, state: dict) -> None:
        self._reset()
        self.known = np.array(state["known"])
        self.since = np.array(state["since"]) if "since" in state else np.zeros(self.known.shape, np.int32)
        self.ferment = np.array(state["ferment"])
        self.wealth = np.array(state["wealth"])
        self.arms = np.array(state["arms"])
        self.sup = np.array(state["sup"])
        self.first = {k: dict(v) for k, v in state["first"].items()}
        self.counts = {k: dict(v) for k, v in state["counts"].items()}
        self.lost = int(state["lost"])
        self.realm_known = {int(r): np.array(v, bool) for r, v in (state.get("realm_known") or {}).items()}
        self.realm_inst = {int(r): np.array(v, bool) for r, v in (state.get("realm_inst") or {}).items()}


# ───────────────────────────── the chronicle's sentences ─────────────────────────────
# The institutions among the technologies (docs/archive/contracts-round5.md): an `institution` record is written the first time
# a realm's capital learns one of these.
INSTITUTIONS = frozenset(("customary-law", "code-of-law", "courts", "bureaucracy", "census", "taxation", "standing-army",
                          "civil-service", "guilds", "banking", "universities", "parliament", "constitution",
                          "public-health", "quarantine"))
_HOW = {"local": "worked it out from what lay to hand", "trade": "learned it from the goods its merchants handled",
        "spread": "took it up from its neighbours", "inspired": "came to it in a flash of insight",
        "cascade": "came to it hard on the heels of an earlier find"}


def _tech_name(tech: str) -> str:
    t = K.TECH_BY_ID.get(tech)
    return t.name.lower() if t else tech


def _realm_and_place(record, teller):
    realm = place = None
    try:
        if record.get("realms"):
            realm = teller.realm(record["realms"][0])
        if record.get("settlements"):
            place = teller.town(record["settlements"][0])
    except Exception:                                         # (a teller without these helpers: plain words)
        pass
    return realm or "a realm", place or "one of its towns"


def _describe_discovery_realm(record, teller):
    f = record.get("figures") or {}
    realm, place = _realm_and_place(record, teller)
    how = _HOW.get(f.get("how"), "learned it")
    realm = realm[0].upper() + realm[1:]
    return f"{realm} came to know {_tech_name(f.get('tech', ''))}: {place} {how}."


def _describe_institution(record, teller):
    f = record.get("figures") or {}
    realm, place = _realm_and_place(record, teller)
    return f"{_tech_name(f.get('tech', '')).capitalize()} took hold at {place}, the seat of {realm}."


DESCRIBE = {"discovery_realm": _describe_discovery_realm, "institution": _describe_institution}
