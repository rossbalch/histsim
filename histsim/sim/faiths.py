"""Faiths: beliefs that arise in towns in hard or wondrous years, spread along trade routes and by rule, split
when they reach far from where they began, and die when no town keeps them.

Contract: docs/archive/m4-design.md (Part B). Each living settlement holds one faith or none (`held[id]`, -1 for none);
the land of its trade hinterland follows it. Rules in brief (numbers below), all every turn of sim/realms.py
(EVERY years):

- Arising: a town of at least FOUND_SIZE people may give rise to a faith, with a yearly hazard FOUND_RATE x
  (1 + HARD_GAIN x the share of it emptied by a shock in the last HARD_YEARS) x (1 + WONDER_GAIN x the magic
  field there) x sqrt(size / FOUND_SIZE) x min(1, age of the faith it holds / YOUNG_YEARS). Its prophet is named in the
  town's tongue; what the faith worships follows from what struck (fire for an eruption, rain for a drought, ...),
  or from the land. The town takes it up at once. A forced prophet (a command) does the same, at once.
- Spreading along routes: each turn a town may take up the faith of a town at the other end of a route with
  chance SPREAD x flow x zeal, halved if it already holds another faith, doubled if its realm keeps that faith.
- By rule: a member town of a realm whose faith differs converts with chance RULE x (0.5 + the ruler's zeal).
- Splitting: a faith held in at least SPLIT_MIN towns, some farther than SPLIT_KM from where it began, may split:
  the largest far town's prophet founds a new faith, which the far towns nearer it than the old centre take up.
- Dying: a faith no living town holds has ended.

Chance only from sim.rng keyed by system, year and town, route or faith id; towns are visited in id order and all
changes of a turn are made after all draws.
"""

from __future__ import annotations

import numpy as np

from . import rng

# ---------------------------------------------------------------------------------------------------------------
# Tunable constants
# ---------------------------------------------------------------------------------------------------------------
FOUND_SIZE = 800.0           # people a town needs to give rise to a faith
FOUND_RATE = 6.0e-5          # per year per town of FOUND_SIZE, with nothing hard or wondrous
HARD_GAIN = 60.0             # x the share of the town emptied by a shock in the last HARD_YEARS
HARD_YEARS = 30
WONDER_GAIN = 4.0            # x the magic field there (0..1; 0 with magic off)
YOUNG_YEARS = 300.0          # a town whose faith is younger than this rarely starts another (faith x age / this)
SPREAD = 0.06                # per turn, along a route of flow 1, at zeal 1
RULE = 0.05                  # per turn, a member town to its realm's faith, at ruler zeal 0.5
SPLIT_MIN = 6                # towns a faith needs before it can split
SPLIT_KM = 1200.0            # a town this far from the faith's first town is far
SPLIT_RATE = 0.01            # per turn, x the share of its towns that are far
ZEAL = (0.5, 1.5)            # a faith's zeal, drawn at its founding
# What a faith worships: by the kind of shock or wonder that gave rise to it, then by the land (meanings in
# tongues_words.MEANINGS)
WORSHIP = {"eruption": ("fire", "mountain", "ash"), "curse_winter": ("snow", "moon", "ice"),
           "wild_surge": ("star", "sky", "fire"), "plague": ("blood", "bone", "night"),
           "drought": ("rain", "cloud", "water"), "war": ("sun", "fire", "blood"), "wonder": ("star", "sky", "moon"),
           "sea": ("sea", "moon", "wind"), "land": ("sun", "earth", "sky", "moon", "star", "river", "tree")}

EARTH_KM = 6371.0


class Faiths:
    def __init__(self, world, scenario, seed: int, annals, namer):
        self.world, self.seed = world, int(seed)
        self.annals, self.namer = annals, namer
        self.enabled = bool(scenario.kingdoms["enabled"]) and bool(scenario.kingdoms.get("faiths", True))
        self.reset()

    def reset(self):
        self.faith: list[dict] = []          # {"id", "name", "meaning", "worships", "founded", "origin" (town id),
                                             #  "row", "prophet", "species", "parent", "zeal", "ended", "towns"}
        self.held = np.full(0, -1, np.int32)
        self.since = np.zeros(0, np.int32)   # year each town took up its faith

    def grow(self, n: int) -> None:
        if n > self.held.size:
            self.held = np.concatenate([self.held, np.full(n - self.held.size, -1, np.int32)])
            self.since = np.concatenate([self.since, np.zeros(n - self.since.size, np.int32)])

    # ── a turn ──
    def turn(self, year, ctx) -> None:
        """ctx: the realms' view of this turn (settlements, trade, owner, realms, rulers, hard, magic, kilometres)."""
        if not self.enabled:
            return
        places = ctx.places
        self.grow(len(places.row))
        dead = np.array(places.abandoned, np.int64) >= 0
        lost = np.flatnonzero(dead[:self.held.size] & (self.held >= 0))
        self.held[lost] = -1
        self._arise(year, ctx)
        self._spread(year, ctx)
        self._split(year, ctx)
        self._count(year)

    def _arise(self, year, ctx):
        places = ctx.places
        ids = places.living_ids()
        if ids.size == 0:
            return
        size = places.size[ids]
        ok = size >= FOUND_SIZE
        ids, size = ids[ok], size[ok]
        if ids.size == 0:
            return
        rows = places.rows_of(ids)
        hard = np.array([ctx.hard[i][3] if i in ctx.hard and year - ctx.hard[i][0] <= HARD_YEARS else 0.0
                         for i in ids.tolist()])
        wonder = ctx.magic_field[rows] if ctx.magic_on else np.zeros(ids.size)
        held = self.held[ids]
        age = np.where(held >= 0, year - np.array([self.faith[f]["founded"] if f >= 0 else year
                                                   for f in held.tolist()]), 0)
        young = np.where(held >= 0, np.minimum(age / YOUNG_YEARS, 1.0), 1.0)
        hazard = (FOUND_RATE * ctx.rate * (1 + HARD_GAIN * hard) * (1 + WONDER_GAIN * wonder)
                  * np.sqrt(size / FOUND_SIZE) * young * ctx.every)
        u = rng.uniform(self.seed, "faiths.arise", year, ids)
        for k in np.flatnonzero(u < hazard).tolist():
            i = int(ids[k])
            why = ctx.hard.get(i) if hard[k] > 0 else None
            self.found(year, i, ctx, why=why, wonder=float(wonder[k]))

    def found(self, year, town, ctx, why=None, wonder=0.0, forced=False, parent=None) -> int:
        """A prophet at `town` founds a faith, which the town takes up. Returns its id."""
        places = ctx.places
        row = int(places.row[town])
        species = int(places.species[town])
        lang = self.namer.language(species, row)
        fid = len(self.faith)
        u = rng.uniform(self.seed, "faiths.found", year, fid * 8 + np.arange(4))
        if parent is not None:
            kind = "split"
            worships = self.faith[parent]["worships"]
        else:
            kind = why[2] if why else ("wonder" if wonder >= 0.3 else
                                       "sea" if self.world.coast[row] and u[0] < 0.4 else "land")
            choices = WORSHIP.get(kind, WORSHIP["land"])
            worships = choices[int(u[1] * len(choices))]
        taken = {f["name"] for f in self.faith}
        name = self.namer.short(lang, worships)
        for extra in ("new", "good", "white", "old", "big"):
            if name not in taken:
                break
            name = self.namer.compose(lang, extra, worships)
        n = 2
        while name in taken:
            name, n = f"{self.namer.short(lang, worships)} {n}", n + 1
        prophet, gloss = self.namer.person(lang, "faiths.prophet", year, fid)
        zeal = ZEAL[0] + (ZEAL[1] - ZEAL[0]) * float(u[2])
        old = int(self.held[town])
        self.faith.append({"id": fid, "name": name, "meaning": worships, "worships": worships, "founded": int(year),
                           "origin": int(town), "row": row, "prophet": prophet, "prophet_meaning": gloss,
                           "species": species, "parent": parent, "zeal": round(zeal, 3), "ended": None, "towns": 1,
                           "peak": 1, "language": self.namer.language_name(lang)})
        self.held[town], self.since[town] = fid, year
        causes = [why[1]] if why and why[1] is not None else []
        events = [why[4]] if why and len(why) > 4 and why[4] is not None else []
        figures = {"prophet": prophet, "worships": worships, "why": "forced" if forced else kind,
                   "replaced": old if old >= 0 else None}
        if parent is not None:
            figures["parent"] = parent
        self.annals.add(year, "faith_split" if parent is not None else "faith_founded", faiths=[fid] + (
            [parent] if parent is not None else []) + ([old] if old >= 0 and old != parent else []),
            settlements=[town], realms=[ctx.owner[town]] if ctx.owner[town] >= 0 else [], figures=figures,
            causes=causes, events=events, why=["forced"] if forced else [kind])
        return fid

    def _spread(self, year, ctx):
        trade, places = ctx.trade, ctx.places
        new = self.held.copy()
        if trade is not None and trade.a.size:
            a, b, flow = trade.a, trade.b, trade.flow
            fa, fb = self.held[a], self.held[b]
            differ = fa != fb
            u = rng.uniform(self.seed, "faiths.spread", year, np.flatnonzero(differ))
            for k, draw in zip(np.flatnonzero(differ).tolist(), u.tolist()):
                # one draw per route: the low part carries a's faith to b, the next part b's to a
                for src, dst in ((int(a[k]), int(b[k])), (int(b[k]), int(a[k]))):
                    f = int(self.held[src])
                    if f < 0:
                        continue
                    p = SPREAD * float(flow[k]) * self.faith[f]["zeal"] * ctx.every / 5
                    if self.held[dst] >= 0:
                        p *= 0.5
                    r = ctx.owner[dst]
                    if r >= 0 and ctx.realms[r]["faith"] == f:
                        p *= 2.0
                    if draw < p:
                        if new[dst] == self.held[dst]:          # (a town takes up one new faith a turn)
                            new[dst] = f
                        break
                    draw -= p
        # by rule
        members = np.flatnonzero(ctx.owner[:self.held.size] >= 0)
        if members.size:
            u = rng.uniform(self.seed, "faiths.rule", year, members)
            for k, i in enumerate(members.tolist()):
                realm = ctx.realms[int(ctx.owner[i])]
                f = realm["faith"]
                if f < 0 or self.held[i] == f or self.faith[f]["ended"] is not None:
                    continue
                zeal = ctx.rulers[realm["ruler"]]["traits"]["zeal"] if realm["ruler"] is not None else 0.5
                if u[k] < RULE * (0.5 + zeal) * self.faith[f]["zeal"] * ctx.every / 5:
                    new[i] = f
        dead = np.array(places.abandoned, np.int64) >= 0
        new[dead[:new.size]] = -1
        changed = np.flatnonzero(new != self.held)
        self.since[changed] = year
        self.held = new

    def _split(self, year, ctx):
        places = ctx.places
        living = np.flatnonzero(self.held >= 0)
        if living.size == 0:
            return
        for f in sorted({int(x) for x in self.held[living].tolist()}):
            towns = living[self.held[living] == f]
            if towns.size < SPLIT_MIN:
                continue
            origin_row = self.faith[f]["row"]
            rows = places.rows_of(towns)
            km = ctx.km(origin_row, rows)
            far = towns[km > SPLIT_KM]
            if far.size == 0:
                continue
            u = rng.uniform(self.seed, "faiths.split", year, [f])[0]
            if u >= SPLIT_RATE * ctx.rate * far.size / towns.size * ctx.every:
                continue
            sizes = places.size[far]
            centre = int(far[np.lexsort((far, -sizes))[0]])
            nid = self.found(year, centre, ctx, parent=f)
            crow = int(places.row[centre])
            near_new = ctx.km(crow, places.rows_of(far)) < ctx.km(origin_row, places.rows_of(far))
            for i in far[near_new].tolist():
                self.held[i], self.since[i] = nid, year

    def _count(self, year):
        living = self.held[self.held >= 0]
        counts = np.bincount(living, minlength=len(self.faith)) if living.size else np.zeros(len(self.faith), int)
        for f in self.faith:
            if f["ended"] is not None:
                continue
            f["towns"] = int(counts[f["id"]])
            f["peak"] = max(f["peak"], f["towns"])
            if f["towns"] == 0:
                f["ended"] = int(year)
                self.annals.add(year, "faith_died", faiths=[f["id"]], figures={"peak": f["peak"],
                                                                               "years": year - f["founded"]})

    # ── questions ──
    def living(self) -> list[dict]:
        return [dict(f) for f in self.faith if f["ended"] is None]

    def state(self) -> dict:
        return {"faith": [dict(f) for f in self.faith], "held": self.held.copy(), "since": self.since.copy()}

    def load(self, state: dict) -> None:
        self.faith = [dict(f) for f in state["faith"]]
        self.held = np.array(state["held"], np.int32)
        self.since = np.array(state["since"], np.int32)
