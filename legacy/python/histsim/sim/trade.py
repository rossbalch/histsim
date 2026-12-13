"""Trade: routes between settlements, how much passes along them, and the contacts they make between speech
communities.

Contract: docs/archive/m3-design.md. Rules in brief (numbers below):

- Every EVERY years the network is rebuilt from the living places. Each place spreads outward over the world's
  edges by least effort (easy km: world.edge_travel, x COAST_FACTOR between two coastal rows, x SEA_FACTOR on sea
  hops, which world.py already makes 2.5 times dearer than their distance), with a head start that grows with its
  size (HEAD_KM per doubling over HEAD_FROM people), to at most REACH easy km plus that head start. Each row goes to
  the place that reaches it first: a size-weighted map of hinterlands. Two places whose hinterlands touch are
  joined by a route along the cheapest pair of half-paths through the touching edge, so routes follow easy ground,
  big places draw long routes past small ones, and small places beside a big one hang off it. As settlement fills
  the land, hinterlands meet and separate regional networks join.
- Flow (0..1) = g / (1 + g), g = sqrt(size a x size b) / FLOW_SIZE x exp(-cost / FLOW_KM) x (1 + DIFF_GAIN x
  difference), where difference (0..1) is half climate (yearly warmth and rain of the two places) and half
  resources: the richest deposit of each kind in each hinterland (bundle "resource", weighted by RESOURCE_WEIGHT
  by legend name), compared.
- Between rebuilds, routes to a place that is abandoned are dropped at once (so plague and contacts never use a
  ruin). After each change the summed flow of each place and the people of its hinterland are handed to
  settlements.set_trade, which raise its size.
- Contacts: for each route, the communities living at its two ends (the place's main species fully, other
  species there by MINOR_SPECIES), from the larger end to the smaller at the route's flow and back at flow x
  sqrt(smaller / larger); summed per pair of communities, at most 1.

- Seafaring (when the engine sets `seafaring`): sea hops nobody at either end can cross are closed to hinterlands.
  A port (a coastal place of at least LANE_PORT people) whose people know sailing ships is joined by sea (the
  shortest way through ocean cells, world.sea_km) to other ports from LANE_MIN_KM to world.SHIP_KM away, and with
  ocean-going ships to world.OCEAN_KM, at LANE_COST easy km per km: the best LANE_ROUTES of each port by flow.
  Such a lane's path is its two ends; `lane` gives the stage of ships it needs (0 for other routes) and `sea` is
  set. A lane's cost is cut by the sea effect of its two ports (economy: rigging, compass,
  navigation). Without seafaring nothing here changes.

Deterministic: no chance at all; ties go to the lower edge, row or id. Everything kept between years is in state().

Each year the engine calls step(year, settlements, peoples) right after settlements.step (the work is done in
years divisible by EVERY), then tongues.set_contacts(trade.contacts(comm)). For a plague: neighbours(id),
routes_array() / frame(), nearest(row) (the place whose hinterland a row is), territory (L,) ids.
"""

from __future__ import annotations

import numpy as np

from .world import OCEAN_KM, SHIP_KM, World

# ---------------------------------------------------------------------------------------------------------------
# Tunable constants
# ---------------------------------------------------------------------------------------------------------------
EVERY = 10                   # years between network rebuilds
REACH = 250.0                # easy km a place's hinterland reaches beyond its head start
HEAD_KM = 50.0               # head start per doubling of size over HEAD_FROM
HEAD_FROM = 1500.0
HEAD_MAX = 300.0
COAST_FACTOR = 0.75          # journeys between two coastal rows (coasting boats) are cheaper
SEA_FACTOR = 1.0             # further factor on sea hops (world.py already makes them 2.5 x dearer)
FLOW_SIZE = 20000.0          # persons: sqrt(size a x size b) giving g = 1 at no cost
FLOW_KM = 300.0              # easy km over which flow falls by e
DIFF_GAIN = 1.0              # flow x (1 + this x difference of what the two have)
CLIMATE_C = 15.0             # warmth difference counting fully
CLIMATE_RAIN = 1.5           # natural-log rain ratio counting fully
RESOURCE_SPREAD = 1.5        # summed weighted deposit difference counting fully
RESOURCE_WEIGHT = {"Iron": 1.0, "Copper": 1.0, "Tin": 1.0, "Gold": 0.7, "Silver": 0.7, "Salt": 1.0,
                   "Lead and zinc": 0.5, "Wood": 0.3, "Peat": 0.2, "Diamonds": 0.3}
MINED = 2.0                  # a fully worked deposit counts this many times more again
RESOURCE_OTHER = 0.1         # weight of any other deposit kind
MINOR_SPECIES = 0.3          # weight in contacts of a species at a route's end that is not the place's main one
TUNNEL = 0.3                 # a way through halls beneath a mountain costs this share of the hop over it (mining.py)
ARTS_CUT = 1.0               # a journey costs (1 - this x the mean mobility effect of its two ends) of what it did (economy: roads, wheels, bridges; ships: sea)
LANE_COST = 0.2              # easy km per km of an open-sea lane (ships)
LANE_PORT = 2000.0           # persons: the smallest port a lane joins
LANE_ROUTES = 3              # lanes kept per port, by flow
LANE_MIN_KM = 300.0          # shorter crossings go by the world's edges


class Trade:
    def __init__(self, world: World, scenario, seed: int):
        self.seed = int(seed)
        w = world
        self.L = w.size
        self._land(world)
        self.seafaring = None                     # a Seafaring, set by the engine when the scenario has it
        self.mining = None                        # a Mining, likewise
        self.economy = None                       # an Economy, likewise: what places make decides how much they gain from each other
        if "resource" in w.bundle:
            legend = w.bundle.manifest["legends"].get("resource", [])
            res = np.array(w.bundle["resource"][:, w.cells], np.float64).T          # (L, R)
            weight = np.array([RESOURCE_WEIGHT.get(legend[k] if k < len(legend) else "", RESOURCE_OTHER)
                               for k in range(res.shape[1])])
            self.resource = np.clip(res, 0, 1) * weight[None, :]
        else:
            self.resource = np.zeros((self.L, 0))
        self._reset()

    def _land(self, world: World) -> None:
        self.world = w = world
        both_coast = w.coast[w.edge_src] & w.coast[w.edge_dst] & ~w.edge_sea
        self.cost_e = w.edge_travel * np.where(both_coast, COAST_FACTOR, 1.0) * np.where(w.edge_sea, SEA_FACTOR, 1.0)
        self.degree = np.diff(w.edge_start)

    def reland(self, world: World) -> None:
        """The land has changed (a sundering): journeys over `world` from now on (see prune)."""
        self._land(world)

    def prune(self, settlements) -> None:
        """After the land changed: routes that ran over drowned land, or over a crossing that is no longer there,
        are dropped at once (sea lanes need only their ends dry), and drowned land belongs to no place. The next
        rebuild finds new ways."""
        if self.a.size:
            w = self.world
            lengths = np.diff(self.path_start)
            route = np.repeat(np.arange(self.a.size), lengths)
            wet = np.bincount(route, w.drowned[self.path.astype(np.int64)], minlength=self.a.size) > 0
            at = self.path_edges()
            step = np.repeat(np.arange(self.a.size), lengths)[:-1] if at.size else np.zeros(0, np.int64)
            inner = np.ones(at.size, bool)
            ends = self.path_start[1:-1] - 1
            inner[ends[ends < at.size]] = False
            gone = np.bincount(step[inner & (at < 0)], minlength=self.a.size) > 0 if at.size else np.zeros(self.a.size, bool)
            dead = np.array([settlements.abandoned[a] >= 0 or settlements.abandoned[b] >= 0
                             for a, b in zip(self.a.tolist(), self.b.tolist())], bool)
            broken = wet | (gone & (self.lane == 0)) | dead
            if broken.any():
                self._keep(~broken)
        self.territory[self.world.drowned] = -1
        held = self.territory >= 0                      # the hinterlands of places now gone belong to no one
        if held.any():
            gone_place = np.asarray(settlements.abandoned)[self.territory[held]] >= 0
            self.territory[np.flatnonzero(held)[gone_place]] = -1
        self._hand_over(settlements)

    def _reset(self):
        self.a = np.zeros(0, np.int64)            # settlement ids, a < b
        self.b = np.zeros(0, np.int64)
        self.flow = np.zeros(0, np.float64)
        self.cost = np.zeros(0, np.float64)
        self.sea = np.zeros(0, bool)
        self.size_a = np.zeros(0, np.float64)     # sizes when the flow was worked out (for contacts)
        self.size_b = np.zeros(0, np.float64)
        self.species_a = np.zeros(0, np.int64)    # main species at each end then
        self.species_b = np.zeros(0, np.int64)
        self.row_a = np.zeros(0, np.int64)
        self.row_b = np.zeros(0, np.int64)
        self.lane = np.zeros(0, np.int8)          # stage of ships an open-sea lane needs (2, 3); 0 for others
        self.path_start = np.zeros(1, np.int64)   # route k's rows: path[path_start[k]:path_start[k + 1]], a to b
        self.path = np.zeros(0, np.int32)
        self.territory = np.full(self.L, -1, np.int32)   # settlement whose hinterland each row is, at the rebuild
        self.market_id = np.zeros(0, np.int64)            # places at the rebuild, and the people of their hinterlands
        self.market = np.zeros(0, np.float64)
        self.year = 0
        self._adjacency = None

    # ── each year ──
    def step(self, year: int, settlements, peoples=None) -> None:
        self.year = year
        if settlements is None:
            return
        if year % EVERY == 0:
            self._rebuild(settlements, peoples)
        elif self.a.size:
            dead = np.array(settlements.abandoned, np.int64)
            gone = (dead[self.a] >= 0) | (dead[self.b] >= 0)
            if gone.any():
                self._keep(~gone)
                self.territory[(self.territory >= 0) & (dead[np.maximum(self.territory, 0)] >= 0)] = -1
                self._hand_over(settlements)

    def _hand_over(self, settlements):
        n = len(settlements.row)
        total = np.bincount(self.a, self.flow, minlength=n) + np.bincount(self.b, self.flow, minlength=n)
        market = np.zeros(n)
        keep = self.market_id < n
        market[self.market_id[keep]] = self.market[keep]
        settlements.set_trade(np.arange(n), total[:n], market)

    def _keep(self, keep: np.ndarray):
        lengths = np.diff(self.path_start)
        rows_keep = np.repeat(keep, lengths)
        for key in ("a", "b", "flow", "cost", "sea", "size_a", "size_b", "species_a", "species_b", "row_a", "row_b",
                    "lane"):
            setattr(self, key, getattr(self, key)[keep])
        self.path = self.path[rows_keep]
        self.path_start = np.concatenate([[0], np.cumsum(lengths[keep])]).astype(np.int64)
        self._adjacency = None

    def _arts(self, territory) -> np.ndarray:
        """(E,) what the roads, bridges, carts and rigging of the places hold the land (the hinterlands of the last
        rebuild) multiply each hop's cost by: 1 where nothing is known."""
        w, econ = self.world, self.economy
        land = econ.row_effect("mobility", territory)
        sea = econ.row_effect("sea", territory)
        src, dst = w.edge_src, w.edge_dst
        m = np.where(w.edge_sea, 0.5 * (sea[src] + sea[dst]), 0.5 * (land[src] + land[dst]))
        return 1.0 - ARTS_CUT * m

    def _lane_arts(self, a_ids, b_ids) -> np.ndarray:
        """What an open-sea lane's cost is multiplied by: 1 - ARTS_CUT x the mean sea effect of the two ports."""
        sea = self.economy.effect("sea")
        at = lambda i: np.where(i < sea.size, sea[np.minimum(i, max(sea.size - 1, 0))], 0.0) if sea.size else np.zeros(i.size)
        return 1.0 - ARTS_CUT * 0.5 * (at(a_ids) + at(b_ids))

    def _rebuild(self, settlements, peoples):
        w = self.world
        before = self.territory.copy()
        ids = settlements.living_ids()
        n = ids.size
        self._reset_routes()
        self.territory = np.full(self.L, -1, np.int32)
        if n == 0:
            self._hand_over(settlements)
            return
        rows = settlements.rows_of(ids)
        sizes = settlements.size[ids]
        head = np.minimum(HEAD_KM * np.log2(np.maximum(sizes / HEAD_FROM, 1.0)), HEAD_MAX)

        cost_e = self.cost_e
        if self.economy is not None and (before >= 0).any():      # roads and ships of the places that held the land
            cost_e = cost_e * self._arts(before)
        if self.mining is not None and self.mining.open.any():   # ways beneath mountains where halls meet
            cost_e = np.where(self.mining.tunnels(), cost_e * TUNNEL, cost_e)
        if self.seafaring is not None and peoples is not None:     # sea hops nobody near can cross are closed
            cost_e = np.where(self.seafaring.open_edges(peoples.pop), cost_e, np.inf)

        # hinterlands: a multi-source search, relaxing only the rows that improved last round
        dist = np.full(self.L, np.inf)
        owner = np.full(self.L, -1, np.int64)
        pred = np.full(self.L, -1, np.int64)
        source = np.zeros(self.L, bool)
        dist[rows], owner[rows], pred[rows], source[rows] = -head, np.arange(n), rows, True
        front = np.sort(rows)
        while front.size:
            e = self._edges_of(front)
            s, d = w.edge_src[e], w.edge_dst[e]
            cand = dist[s] + cost_e[e]
            ok = (cand < dist[d]) & (cand <= REACH) & ~source[d]
            if not ok.any():
                break
            e, s, d, cand = e[ok], s[ok], d[ok], cand[ok]
            order = np.lexsort((e, cand, d))                      # per row: cheapest, then lowest edge
            e, s, d, cand = e[order], s[order], d[order], cand[order]
            first = np.ones(d.size, bool)
            first[1:] = d[1:] != d[:-1]
            s, d, cand = s[first], d[first], cand[first]
            dist[d], owner[d], pred[d] = cand, owner[s], s
            front = d                                             # (sorted, unique)
        reached = owner >= 0
        self.territory[reached] = ids[owner[reached]].astype(np.int32)
        self.market_id = ids.astype(np.int64)
        people = peoples.pop.sum(0) if peoples is not None else np.zeros(self.L)
        self.market = np.bincount(owner[reached], people[reached], minlength=n).astype(np.float64)

        # routes: through the cheapest edge where two hinterlands touch
        u, v = w.edge_src, w.edge_dst
        ou, ov = owner[u], owner[v]
        touch = np.flatnonzero((ou >= 0) & (ov >= 0) & (ou < ov))
        if touch.size == 0 and self.seafaring is None:
            self._hand_over(settlements)
            return
        real = dist[u[touch]] + head[ou[touch]] + cost_e[touch] + dist[v[touch]] + head[ov[touch]]
        key = ou[touch] * n + ov[touch]
        order = np.lexsort((touch, real, key))
        touch, real, key = touch[order], real[order], key[order]
        first = np.ones(key.size, bool)
        first[1:] = key[1:] != key[:-1]
        touch, real = touch[first], real[first]
        la, lb = owner[u[touch]], owner[v[touch]]

        paths, starts = [], [0]
        for edge in touch.tolist():
            left = self._back(int(u[edge]), pred)
            left.reverse()
            paths.extend(left)
            paths.extend(self._back(int(v[edge]), pred))
            starts.append(len(paths))
        self.path = np.array(paths, np.int32)
        self.path_start = np.array(starts, np.int64)
        self.sea = self._sea_routes()
        self.a, self.b = ids[la], ids[lb]
        self.row_a, self.row_b = rows[la], rows[lb]
        self.size_a, self.size_b = sizes[la], sizes[lb]
        species = np.array(settlements.species, np.int64)
        self.species_a, self.species_b = species[self.a], species[self.b]
        self.cost = real
        self.lane = np.zeros(self.a.size, np.int8)

        # flow
        res = np.zeros((n, self.resource.shape[1]))
        if res.shape[1]:
            goods = self.resource[reached]
            if self.mining is not None:                       # what is dug counts for more than what lies there
                goods = goods * (1 + MINED * self.mining.output[reached])[:, None]
            np.maximum.at(res, owner[reached], goods)
        self.flow = self._flow(la, lb, rows, sizes, real, res, ids)
        if self.seafaring is not None:
            self._lanes(ids, rows, sizes, res, settlements, peoples)
        self._adjacency = None
        self._hand_over(settlements)

    def _flow(self, la, lb, rows, sizes, cost, res, ids=None) -> np.ndarray:
        """Flow of routes between places la and lb (positions among the living), at a cost in easy km."""
        w = self.world
        ra, rb = rows[la], rows[lb]
        dt = np.abs(w.temp_year[ra] - w.temp_year[rb]) / CLIMATE_C
        dr = np.abs(np.log(np.maximum(w.rain_year[ra], 1.0) / np.maximum(w.rain_year[rb], 1.0))) / CLIMATE_RAIN
        climate = np.clip(0.5 * np.minimum(dt, 1) + 0.5 * np.minimum(dr, 1), 0, 1)
        goods = np.clip(np.abs(res[la] - res[lb]).sum(1) / RESOURCE_SPREAD, 0, 1) if res.shape[1] else np.zeros(la.size)
        if self.economy is not None and ids is not None:        # what the two make (all goods, by worth) as well as what lies there
            goods = 0.5 * goods + 0.5 * self.economy.complement(ids[la], ids[lb])
        diff = 0.5 * climate + 0.5 * goods
        g = np.sqrt(sizes[la] * sizes[lb]) / FLOW_SIZE * np.exp(-cost / FLOW_KM) * (1 + DIFF_GAIN * diff)
        return g / (1 + g)

    def _lanes(self, ids, rows, sizes, res, settlements, peoples):
        """Routes by sea between ports (see the module notes)."""
        w, sea = self.world, self.seafaring
        if peoples is None:
            return
        level = np.maximum(sea.row_level(peoples.pop), 0)
        able = w.coast[rows] & (sizes >= LANE_PORT)
        port = np.flatnonzero(able & (level[rows] >= 2))
        if port.size == 0:
            return
        at_row = np.full(self.L, -1, np.int64)
        at_row[rows[able]] = np.flatnonzero(able)              # partners need no ships of their own
        la, lb, km = [], [], []
        for i in port.tolist():
            reach, dist = w.sea_km(int(rows[i]))
            j = at_row[reach]
            ok = (j >= 0) & (j != i) & (dist >= LANE_MIN_KM) & (dist <= np.where(level[rows[i]] >= 3, OCEAN_KM, SHIP_KM))
            la.append(np.full(int(ok.sum()), i))
            lb.append(j[ok])
            km.append(dist[ok])
        la, lb, km = np.concatenate(la), np.concatenate(lb), np.concatenate(km)
        if la.size == 0:
            return
        swap = ids[la] > ids[lb]
        la, lb = np.where(swap, lb, la), np.where(swap, la, lb)
        key, at = np.unique(ids[la] * (int(ids.max()) + 1) + ids[lb], return_index=True)   # each pair once
        la, lb, km = la[at], lb[at], km[at]
        have = set(zip(self.a.tolist(), self.b.tolist()))
        new = np.array([(int(x), int(y)) not in have for x, y in zip(ids[la], ids[lb])], bool)
        la, lb, km = la[new], lb[new], km[new]
        if la.size == 0:
            return
        need = np.where(km <= SHIP_KM, 2, 3).astype(np.int8)
        cost = km * LANE_COST
        if self.economy is not None:                    # the ships of the two ports: rigging, the compass, navigation
            cost = cost * self._lane_arts(ids[la], ids[lb])
        flow = self._flow(la, lb, rows, sizes, cost, res, ids)
        # the best LANE_ROUTES of each port by flow (ties: lower ids)
        order = np.lexsort((ids[lb], ids[la], -flow))
        count = np.zeros(ids.size, np.int64)
        keep = []
        for k in order.tolist():
            if count[la[k]] < LANE_ROUTES and count[lb[k]] < LANE_ROUTES:
                count[la[k]] += 1
                count[lb[k]] += 1
                keep.append(k)
        if not keep:
            return
        k = np.array(sorted(keep, key=lambda x: (int(ids[la[x]]), int(ids[lb[x]]))), np.int64)
        la, lb, need, cost, flow = la[k], lb[k], need[k], cost[k], flow[k]
        species = np.array(settlements.species, np.int64)
        a, b = ids[la], ids[lb]
        self.a, self.b = np.concatenate([self.a, a]), np.concatenate([self.b, b])
        self.row_a, self.row_b = np.concatenate([self.row_a, rows[la]]), np.concatenate([self.row_b, rows[lb]])
        self.size_a, self.size_b = np.concatenate([self.size_a, sizes[la]]), np.concatenate([self.size_b, sizes[lb]])
        self.species_a = np.concatenate([self.species_a, species[a]])
        self.species_b = np.concatenate([self.species_b, species[b]])
        self.cost, self.flow = np.concatenate([self.cost, cost]), np.concatenate([self.flow, flow])
        self.sea = np.concatenate([self.sea, np.ones(k.size, bool)])
        self.lane = np.concatenate([self.lane, need.astype(np.int8)])
        ends = np.stack([rows[la], rows[lb]], 1).ravel().astype(np.int32)
        self.path = np.concatenate([self.path, ends])
        self.path_start = np.concatenate([self.path_start, self.path_start[-1] + 2 * np.arange(1, k.size + 1)])

    def _reset_routes(self):
        year = self.year
        self._reset()
        self.year = year

    def _back(self, row: int, pred: np.ndarray) -> list[int]:
        out = [row]
        while pred[row] != row:
            row = int(pred[row])
            out.append(row)
        return out

    def path_edges(self) -> np.ndarray:
        """World edge index of each step of each route path (len(path) - routes entries; -1 between routes)."""
        w, p = self.world, self.path.astype(np.int64)
        if p.size < 2:
            return np.zeros(0, np.int64)
        key = p[:-1] * self.L + p[1:]
        edge_key = w.edge_src * self.L + w.edge_dst                    # sorted (world.py orders edges so)
        at = np.minimum(np.searchsorted(edge_key, key), edge_key.size - 1)
        at = np.where(edge_key[at] == key, at, -1)
        ends = self.path_start[1:-1] - 1                                 # a step from one route's end to the next
        at[ends[ends < at.size]] = -1
        return at

    def _sea_routes(self) -> np.ndarray:
        n = self.path_start.size - 1
        if n == 0:
            return np.zeros(0, bool)
        at = self.path_edges()
        sea = np.zeros(at.size, bool)
        sea[at >= 0] = self.world.edge_sea[at[at >= 0]]
        route = np.repeat(np.arange(n), np.diff(self.path_start))[:-1] if at.size else np.zeros(0, np.int64)
        return np.bincount(route, sea, minlength=n) > 0

    def _edges_of(self, rows: np.ndarray) -> np.ndarray:
        start, count = self.world.edge_start[rows], self.degree[rows]
        total = int(count.sum())
        if total == 0:
            return np.empty(0, np.int64)
        shift = np.repeat(start - (np.cumsum(count) - count), count)
        return np.arange(total) + shift

    # ── questions ──
    def routes(self) -> list[dict]:
        """Every route now: {"a", "b" (settlement ids), "flow" 0..1, "cost" easy km, "path": [land rows a to b],
        "sea": bool} (JSON-serialisable)."""
        p, s = self.path, self.path_start
        return [{"a": int(self.a[k]), "b": int(self.b[k]), "flow": round(float(self.flow[k]), 4),
                 "cost": round(float(self.cost[k]), 1), "path": p[s[k]:s[k + 1]].tolist(), "sea": bool(self.sea[k])}
                for k in range(self.a.size)]

    def routes_array(self) -> dict:
        return {"a": self.a, "b": self.b, "flow": self.flow, "cost": self.cost, "sea": self.sea,
                "path_start": self.path_start, "path": self.path}

    def frame(self) -> dict:
        """The routes now, compactly, for a snapshot: a, b (int32 ids), flow (float32), sea (bool), lane (int8: the stage
        of ships an open-sea lane needs, 0 for other routes), and the rows of route k as path[path_start[k]:path_start[k + 1]]
        (int32)."""
        return {"a": self.a.astype(np.int32), "b": self.b.astype(np.int32), "flow": self.flow.astype(np.float32),
                "sea": self.sea.copy(), "lane": self.lane.copy(), "path_start": self.path_start.astype(np.int32),
                "path": self.path.copy()}

    def _adj(self) -> dict:
        if self._adjacency is None:
            adj: dict[int, list] = {}
            for a, b, f in zip(self.a.tolist(), self.b.tolist(), self.flow.tolist()):
                adj.setdefault(a, []).append((b, f))
                adj.setdefault(b, []).append((a, f))
            self._adjacency = {k: sorted(v) for k, v in adj.items()}
        return self._adjacency

    def neighbours(self, settlement_id: int) -> list[tuple[int, float]]:
        """(other settlement id, flow) for each route from this place, by id."""
        return list(self._adj().get(int(settlement_id), []))

    def nearest(self, row: int) -> int | None:
        """The settlement whose hinterland this land row was at the last rebuild (None if beyond every reach)."""
        t = int(self.territory[row])
        return t if t >= 0 else None

    def components(self) -> list[int]:
        """Sizes of the connected route networks (places with at least one route), largest first."""
        if self.a.size == 0:
            return []
        nodes, inv = np.unique(np.concatenate([self.a, self.b]), return_inverse=True)
        a, b = inv[:self.a.size], inv[self.a.size:]
        lab = np.arange(nodes.size)
        while True:
            la, lb = lab[a], lab[b]
            m = la != lb
            if not m.any():
                break
            np.minimum.at(lab, np.maximum(la[m], lb[m]), np.minimum(la[m], lb[m]))
            lab = lab[lab]
        return sorted(np.bincount(lab)[np.bincount(lab) > 0].tolist(), reverse=True)

    def contacts(self, comm: np.ndarray) -> list[tuple[int, int, float]]:
        """(from community, to community, strength 0..1) along the routes, stronger from the larger place to the
        smaller; summed per ordered pair and capped at 1; sorted."""
        if self.a.size == 0:
            return []
        S = comm.shape[0]
        ca, cb = comm[:, self.row_a].astype(np.int64), comm[:, self.row_b].astype(np.int64)    # (S, routes)
        big_a = self.size_a >= self.size_b
        ratio = np.sqrt(np.minimum(self.size_a, self.size_b) / np.maximum(np.maximum(self.size_a, self.size_b), 1e-9))
        froms, tos, strengths = [], [], []
        for s in range(S):
            wa = np.where(self.species_a == s, 1.0, MINOR_SPECIES)
            for t in range(S):
                wb = np.where(self.species_b == t, 1.0, MINOR_SPECIES)
                x, y = ca[s], cb[t]
                ok = (x >= 0) & (y >= 0) & (x != y)
                strong = (self.flow * wa * wb)[ok]
                big = np.where(big_a, x, y)[ok]
                small = np.where(big_a, y, x)[ok]
                froms += [big, small]
                tos += [small, big]
                strengths += [strong, strong * ratio[ok]]
        f, t, v = np.concatenate(froms), np.concatenate(tos), np.concatenate(strengths)
        if f.size == 0:
            return []
        order = np.lexsort((t, f))
        f, t, v = f[order], t[order], v[order]
        first = np.ones(f.size, bool)
        first[1:] = (f[1:] != f[:-1]) | (t[1:] != t[:-1])
        at = np.flatnonzero(first)
        total = np.minimum(np.add.reduceat(v, at), 1.0)
        return list(zip(f[at].tolist(), t[at].tolist(), total.tolist()))

    # ── saving ──
    def state(self) -> dict:
        keys = ("a", "b", "flow", "cost", "sea", "size_a", "size_b", "species_a", "species_b", "row_a", "row_b",
                "path_start", "path", "territory", "market_id", "market", "lane")
        return {**{k: getattr(self, k).copy() for k in keys}, "year": int(self.year)}

    def load(self, state: dict) -> None:
        self._reset()
        for key, value in state.items():
            if key != "year":
                setattr(self, key, np.array(value, getattr(self, key).dtype))
        self.year = int(state["year"])
