"""Trade: routes between settlements, how much passes along them, and the contacts they make between speech
communities.

Contract: docs/m3-design.md. Rules in brief (numbers below):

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

Deterministic: no chance at all; ties go to the lower edge, row or id. Everything kept between years is in state().

Each year the engine calls step(year, settlements, peoples) right after settlements.step (the work is done in
years divisible by EVERY), then tongues.set_contacts(trade.contacts(comm)). For a plague: neighbours(id),
routes_array() / frame(), nearest(row) (the place whose hinterland a row is), territory (L,) ids.
"""

from __future__ import annotations

import numpy as np

from .world import World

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
RESOURCE_OTHER = 0.1         # weight of any other deposit kind
MINOR_SPECIES = 0.3          # weight in contacts of a species at a route's end that is not the place's main one


class Trade:
    def __init__(self, world: World, scenario, seed: int):
        self.world, self.seed = world, int(seed)
        w = world
        self.L = w.size
        both_coast = w.coast[w.edge_src] & w.coast[w.edge_dst] & ~w.edge_sea
        self.cost_e = w.edge_travel * np.where(both_coast, COAST_FACTOR, 1.0) * np.where(w.edge_sea, SEA_FACTOR, 1.0)
        self.degree = np.diff(w.edge_start)
        if "resource" in w.bundle:
            legend = w.bundle.manifest["legends"].get("resource", [])
            res = np.array(w.bundle["resource"][:, w.cells], np.float64).T          # (L, R)
            weight = np.array([RESOURCE_WEIGHT.get(legend[k] if k < len(legend) else "", RESOURCE_OTHER)
                               for k in range(res.shape[1])])
            self.resource = np.clip(res, 0, 1) * weight[None, :]
        else:
            self.resource = np.zeros((self.L, 0))
        self._reset()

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
        for key in ("a", "b", "flow", "cost", "sea", "size_a", "size_b", "species_a", "species_b", "row_a", "row_b"):
            setattr(self, key, getattr(self, key)[keep])
        self.path = self.path[rows_keep]
        self.path_start = np.concatenate([[0], np.cumsum(lengths[keep])]).astype(np.int64)
        self._adjacency = None

    def _rebuild(self, settlements, peoples):
        w = self.world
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
            cand = dist[s] + self.cost_e[e]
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
        if touch.size == 0:
            self._hand_over(settlements)
            return
        real = dist[u[touch]] + head[ou[touch]] + self.cost_e[touch] + dist[v[touch]] + head[ov[touch]]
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

        # flow
        res = np.zeros((n, self.resource.shape[1]))
        if res.shape[1]:
            np.maximum.at(res, owner[reached], self.resource[reached])
        dt = np.abs(w.temp_year[self.row_a] - w.temp_year[self.row_b]) / CLIMATE_C
        dr = np.abs(np.log(np.maximum(w.rain_year[self.row_a], 1.0) / np.maximum(w.rain_year[self.row_b], 1.0))) / CLIMATE_RAIN
        climate = np.clip(0.5 * np.minimum(dt, 1) + 0.5 * np.minimum(dr, 1), 0, 1)
        goods = np.clip(np.abs(res[la] - res[lb]).sum(1) / RESOURCE_SPREAD, 0, 1) if res.shape[1] else np.zeros(la.size)
        diff = 0.5 * climate + 0.5 * goods
        g = np.sqrt(self.size_a * self.size_b) / FLOW_SIZE * np.exp(-self.cost / FLOW_KM) * (1 + DIFF_GAIN * diff)
        self.flow = g / (1 + g)
        self._adjacency = None
        self._hand_over(settlements)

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
        """The routes now, compactly, for a snapshot: a, b (int32 ids), flow (float32), sea (bool), and the rows
        of route k as path[path_start[k]:path_start[k + 1]] (int32)."""
        return {"a": self.a.astype(np.int32), "b": self.b.astype(np.int32), "flow": self.flow.astype(np.float32),
                "sea": self.sea.copy(), "path_start": self.path_start.astype(np.int32), "path": self.path.copy()}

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
                "path_start", "path", "territory", "market_id", "market")
        return {**{k: getattr(self, k).copy() for k in keys}, "year": int(self.year)}

    def load(self, state: dict) -> None:
        self._reset()
        for key, value in state.items():
            if key != "year":
                setattr(self, key, np.array(value, getattr(self, key).dtype))
        self.year = int(state["year"])
