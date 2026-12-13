"""Plague along the trade routes, famine and shortages, and migrations driven by the climate (`[disease] enabled`).

Contract: docs/archive/contracts-round5.md, design: docs/reference/population-design.md. A Part (sim/parts.py): `apply` before the
peoples step puts this year's deaths into the conditions; `step`, after settlements, trade and the economy, watches
what happened and moves people. Off, it does not exist and changes nothing.

1. PLAGUE. A sickness starts rarely in a big town (at least PLAGUE_MIN people): the hazard grows with its size, its
   summed route flow, its sea routes and routes to a people first met in trade within NEW_YEARS. Its might is
   u ** MIGHT_POWER (most are mild, a few terrible): lethality and spread rise with it. Each year every place struck
   within INFECT_YEARS passes it along each of its trade routes (land or sea) with a keyed chance (spread x flow **
   FLOW_POWER, more by sea), so it travels town to town over years; quarantine at either end slows it. A stricken
   place and the country round it (COUNTRY as much) lose lethality x crowding x (1 - immunity) x the cuts of what the
   place knows (sanitation, medicine, public-health, germ-theory: CUTS). Survivors are immune (IMMUNE), fading over
   IMMUNE_YEARS. When a plague dies out an annals `plague` record is written (kingdoms on) with the dead, the places,
   the years and a name.
2. FAMINE. The deaths peoples.py counts as starvation (last_starved: climate, drought, war's ravage, hard years) are
   summed over each town's hinterland; a run of years over FAMINE_SHARE of its people is a famine, written as one
   `famine` record per year for the episodes that ended, with the dead, the people who fled and a cause (war, routes
   cut, cold, drought, dearth).
3. SHORTAGE. At each economy update, a sizable town that makes little grain (or fuel) itself but got it from its
   trade partners, and whose partners now give none (the routes failed: war, a blockade, the partner gone), runs
   short: a share of its people die over SHORT_YEARS (fuel only where it is cold), then a `shortage` record names
   the good.
4. MIGRATION. During a cold or dry spell (the climate's anomaly past SPELL_DT / SPELL_DR), every MIG_EVERY years
   people of rows whose farming falls below MIG_AT leave toward the best land within MIG_RINGS rings that has room
   (a share many times the usual drift), in one visible movement; at the spell's end each people's movement is
   written as a `migration` record (from, to, people).

Deterministic: keyed rng.uniform only; everything between years in state(); digest() folds it in.
"""

from __future__ import annotations

import json
import math

import numpy as np

from . import rng
from .parts import Part

# ── plague ──
PLAGUE_RATE = 1.8e-5          # per year, per place of PLAGUE_REF people with no trade, at rate 1 (round 5 fix-up: was
                              # 2e-4, which made hundreds of small plagues a history and no great one)
PLAGUE_REF = 10000.0
PLAGUE_WORLD = 0.025          # outbreaks a year over the whole world at the most (at rate 1): many big towns share it
PLAGUE_MIN = 1500.0           # smaller places never start one
PLAGUE_TRADE = 1.5            # x (1 + this x summed route flow)
PLAGUE_SEA = 0.5              # x (1 + this x sea routes, at most SEA_MOST)
SEA_MOST = 4
PLAGUE_NEW = 2.0              # x (1 + this) on a route to a people first met in trade within NEW_YEARS
NEW_YEARS = 100
MIGHT_POWER = 3.0             # a sickness's might is u ** this: most are mild
LETHAL = (0.01, 0.60)         # share killed in a stricken place of CROWD_REF people, at might 0 and 1 (the land
                              # round it loses COUNTRY as much: a great plague takes a quarter to a half where it comes)
SPREAD = (0.05, 0.95)         # yearly chance it passes along a route of flow 1, at might 0 and 1
FLOW_POWER = 0.5
SEA_SPREAD = 1.3              # ships carry it more readily
CROWD_REF = 5000.0
CROWD = (0.25, 0.5, 1.5)      # killing x (size / CROWD_REF) ** [0], kept within [1] .. [2]
COUNTRY = 0.5                 # the land round a stricken place loses this share as much
INFECT_YEARS = 2              # years a stricken place passes it on, + INFECT_MIGHT x might (a great one lingers)
INFECT_MIGHT = 2.0
MAX_YEARS = 30
IMMUNE = 0.7                  # survivors resist this share of a later plague ...
IMMUNE_YEARS = 80.0           # ... fading by 1/e over this many years
CUTS = {"sanitation": 0.25, "medicine": 0.15, "public-health": 0.25, "germ-theory": 0.35}   # deaths averted
QUARANTINE = 0.5              # spread out of or into a place that knows quarantine x (1 - this)
PLAGUE_RECORD = 5000          # a plague with fewer dead leaves no record (was 100: the annals held hundreds)
GREAT_PLACES, GREAT_DEAD = 8, 20000   # a great plague: at least this many places and dead ...
GREAT_SHARE = 0.2             # ... and this share of the people of the lands it reached
WORDS = ("Red", "Grey", "Sweating", "Black", "Coughing", "Spotted", "Wasting", "Burning", "Pale", "Shaking")
NOUNS = ("Death", "Plague", "Sickness", "Fever", "Pestilence")
# ── famine ──
FAMINE_SHARE = 0.004          # starved in a year, share of a hinterland's people, that makes a famine year ...
FAMINE_MIN = 30.0             # ... and at least this many
FAMINE_RECORD = 300           # an ended famine (or the year's famines together) with fewer dead leaves no record
# ── shortage ──
OWN_LOW = 0.2                 # a town makes little of a staple when its supply is under this ...
GOT_HIGH = 0.4                # ... and got it by trade when its partners' best was at least this
SHORT_SIZE = 1500.0           # smaller towns live off their own fields
SHORT_DEATH = 0.02            # share of the town's row dying a year of a grain shortage ...
FUEL_DEATH = 0.006            # ... and of a fuel shortage where it is cold (mean year under COLD_C)
COLD_C = 8.0
SHORT_YEARS = 3
# ── migration ──
SPELL_DT, SPELL_DR = 0.7, 0.10   # a cold spell: anomaly at most -this degrees; dry: rain at most -this share
MIG_EVERY = 5
MIG_AT = 0.92                 # rows whose farm factor is under this are failing
MIG_RATE = 1.2                # share leaving per MIG_EVERY years = this x (MIG_AT - factor), at most MIG_MOST
MIG_MOST = 0.3
MIG_GAIN = 0.06               # the land they go to is better by at least this
MIG_RINGS = 5
MIG_ROOM = 0.8                # they fill at most this share of the room there
MIG_RECORD = 500              # a people's movement in a spell with fewer leaves no record
MIG_NEAR_KM = 400.0           # a place this near names the land left or reached

EARTH_KM = 6371.0
KEYS = ("enabled", "plague", "famine", "shortage", "migration")


def _plural(n, one, many):
    return one if n == 1 else many


class Disease(Part):
    name = "disease"

    def __init__(self, world, scenario, seed: int):
        super().__init__(world, scenario, seed)
        unknown = sorted(set(self.table) - set(KEYS))
        if unknown:
            from ..scenario import ScenarioError
            raise ScenarioError(f"unknown setting in [disease]: {', '.join(unknown)}; known are {', '.join(KEYS)}")
        self.rate = {}
        for key in KEYS[1:]:
            value = self.table.get(key, 1.0)
            if isinstance(value, bool):
                value = 1.0 if value else 0.0
            if not isinstance(value, (int, float)) or value < 0:
                from ..scenario import ScenarioError
                raise ScenarioError(f"disease.{key} must be a number, 0 or more (0: off), or a switch")
            self.rate[key] = float(value)
        self._reset()

    def _reset(self):
        self.strains: list[dict] = []          # every plague: id, start, origin, might, lethal, spread, name, struck, dead, done
        self.immune = np.zeros(0)              # per place: immunity when gained ...
        self.immune_year = np.zeros(0, np.int64)   # ... and the year
        self.met: dict[str, int] = {}          # "a/b" species pair -> year first linked by a trade route
        self.famine: dict[int, dict] = {}      # place -> famine episode under way
        self.got: dict[int, list] = {}         # place -> [grain got, fuel got, grain good, fuel good] at the last update
        self.hunger: list[dict] = []           # shortages under way
        self.spell: dict | None = None         # the cold or dry spell under way: kind, start, and people moved (S, L)
        self.counts = {"plague": 0, "famine": 0, "shortage": 0, "migration": 0, "outbreaks": 0, "great": 0}
        self.dead = {"plague": 0.0, "famine": 0.0, "shortage": 0.0}
        self.moved = 0.0

    # ── each year ──
    def apply(self, sim, year: int, conditions) -> None:
        places = sim.settlements
        n = len(places.row)
        self._grow(n)
        if n == 0:
            return
        if self.rate["plague"] > 0 or any(not s["done"] for s in self.strains):
            self._plague(sim, year, conditions)
        if self.hunger:
            self._hungry(sim, year, conditions)

    def step(self, sim, year: int) -> None:
        if self.rate["famine"] > 0 and sim.trade is not None:
            self._famine(sim, year)
        if self.rate["shortage"] > 0 and sim.economy is not None and sim.trade is not None:
            self._shortage(sim, year)
        if self.rate["migration"] > 0 and getattr(sim, "climate", None) is not None and year % MIG_EVERY == 0:
            self._migrate(sim, year)

    def _grow(self, n):
        have = self.immune.size
        if n > have:
            self.immune = np.concatenate([self.immune, np.zeros(n - have)])
            self.immune_year = np.concatenate([self.immune_year, np.zeros(n - have, np.int64)])

    def _immunity(self, ids, year) -> np.ndarray:
        ids = np.asarray(ids, np.int64)
        return self.immune[ids] * np.exp(-(year - self.immune_year[ids]) / IMMUNE_YEARS)

    @staticmethod
    def _annals(sim):
        return sim.realms.annals if getattr(sim, "kingdoms", False) else None

    @staticmethod
    def _realms_of(sim, ids) -> list[int]:
        if not getattr(sim, "kingdoms", False):
            return []
        owner = sim.realms.owner
        return sorted({int(owner[i]) for i in ids if i < owner.size and owner[i] >= 0})

    @staticmethod
    def _knows(sim, place, tech) -> bool:
        econ = sim.economy
        return econ is not None and tech in econ.tix and econ.knows(int(place), tech)

    def _cut(self, sim, place) -> float:
        """Share of a plague's deaths a place still suffers, for what it knows."""
        keep = 1.0
        for tech, cut in CUTS.items():
            if self._knows(sim, place, tech):
                keep *= 1.0 - cut
        return keep

    def _country(self, places, row):
        nb = places.l_dst[places.l_start[row]:places.l_start[row + 1]]
        return np.concatenate([[row], nb]).astype(np.int64), np.concatenate([[1.0], np.full(nb.size, COUNTRY)])

    # ── plague ──
    def _routes(self, sim):
        """{place: [(other, flow, by sea)]} of the trade routes now."""
        t = sim.trade
        if t is None or t.a.size == 0:
            return {}
        sea = t.sea if t.sea.size == t.a.size else np.zeros(t.a.size, bool)
        adj: dict[int, list] = {}
        for a, b, f, s in zip(t.a.tolist(), t.b.tolist(), t.flow.tolist(), sea.tolist()):
            adj.setdefault(a, []).append((b, f, s))
            adj.setdefault(b, []).append((a, f, s))
        return adj

    def _plague(self, sim, year, cond):
        places = sim.settlements
        alive = np.array(places.abandoned, np.int64) < 0
        routes = self._routes(sim)
        struck_now: list[tuple[dict, int]] = []
        # spread: each place struck lately passes it along its routes
        for strain in self.strains:
            if strain["done"]:
                continue
            struck = strain["struck"]
            infect = strain.get("infect", INFECT_YEARS)
            frontier = sorted(p for p, y in struck.items() if 0 < year - y <= infect and alive[p])
            for src in frontier:
                out = [(d, f, s) for d, f, s in routes.get(src, []) if d not in struck and alive[d]]
                if not out:
                    continue
                dst = np.array([d for d, _, _ in out], np.int64)
                flow = np.array([f for _, f, _ in out])
                sea = np.array([s for _, _, s in out], bool)
                p = strain["spread"] * np.clip(flow, 0, 1) ** FLOW_POWER * np.where(sea, SEA_SPREAD, 1.0)
                p = p * (1 - 0.5 * self._immunity(dst, year))
                if self._knows(sim, src, "quarantine"):
                    p = p * (1 - QUARANTINE)
                p = p * np.array([1 - QUARANTINE if self._knows(sim, d, "quarantine") else 1.0 for d in dst.tolist()])
                u = rng.uniform(self.seed, f"disease.spread/{strain['id']}/{src}", year, dst)
                for d in dst[u < np.clip(p, 0, 1)].tolist():
                    if d not in struck:
                        struck[d] = int(year)
                        strain["path"].append([int(d), int(src), int(year)])
                        struck_now.append((strain, d))
        # new sicknesses
        ids = np.flatnonzero(alive & (places.size >= PLAGUE_MIN)) if alive.size else np.zeros(0, np.int64)
        if ids.size:
            busy = places.trade[ids] if places.trade.size == alive.size else np.zeros(ids.size)
            sea_n = np.array([min(sum(1 for _, _, s in routes.get(int(i), []) if s), SEA_MOST) for i in ids])
            fresh = self._fresh(sim, year, routes, ids)
            hazard = (PLAGUE_RATE * self.rate["plague"] * places.size[ids] / PLAGUE_REF * (1 + PLAGUE_TRADE * busy)
                      * (1 + PLAGUE_SEA * sea_n) * (1 + PLAGUE_NEW * fresh) * (1 - self._immunity(ids, year)))
            world = float(hazard.sum())                       # a crowded world breeds no more than PLAGUE_WORLD a year
            if world > PLAGUE_WORLD * self.rate["plague"]:
                hazard = hazard * (PLAGUE_WORLD * self.rate["plague"] / world)
            u = rng.uniform(self.seed, "disease.plague", year, ids)
            for i in ids[u < -np.expm1(-hazard)].tolist():
                v = rng.uniform(self.seed, "disease.plague.what", year, i * 4 + np.arange(4))
                might = float(v[0]) ** MIGHT_POWER
                name = places.name[i] or "a town"
                strain = {"id": len(self.strains), "start": int(year), "origin": int(i), "might": round(might, 4),
                          "lethal": LETHAL[0] + (LETHAL[1] - LETHAL[0]) * might,
                          "spread": SPREAD[0] + (SPREAD[1] - SPREAD[0]) * might,
                          "infect": INFECT_YEARS + int(round(INFECT_MIGHT * might)),
                          "name": f"the {WORDS[int(v[1] * len(WORDS))]} {NOUNS[int(v[2] * len(NOUNS))]} of {name}",
                          "struck": {int(i): int(year)}, "path": [[int(i), -1, int(year)]], "dead": 0.0, "done": False}
                self.strains.append(strain)
                self.counts["outbreaks"] += 1
                struck_now.append((strain, i))
        # deaths, in the stricken places and the land round them
        pop = sim.peoples.pop
        for strain, i in struck_now:
            row = places.row[i]
            rows, weight = self._country(places, row)
            crowd = min(max((max(float(places.size[i]), 1.0) / CROWD_REF) ** CROWD[0], CROWD[1]), CROWD[2])
            share = strain["lethal"] * crowd * (1 - float(self._immunity([i], year)[0])) * self._cut(sim, i)
            share = np.minimum(share * weight, 0.9)
            cond.death[rows] = 1 - (1 - cond.death[rows]) * (1 - share)
            here = pop[:, rows].sum(0)
            dead = float((here * share).sum())
            seen = strain.setdefault("seen", [])               # the people of the lands it reached (each row once)
            new = ~np.isin(rows, seen)
            strain["exposed"] = strain.get("exposed", 0.0) + float(here[new].sum())
            seen.extend(int(r) for r in rows[new])
            strain["dead"] += dead
            self.dead["plague"] += dead
            now = float(self._immunity([i], year)[0])
            self.immune[i] = max(now, IMMUNE)
            self.immune_year[i] = int(year)
        # plagues that have run their course
        for strain in self.strains:
            if strain["done"]:
                continue
            last = max(strain["struck"].values())
            if year - last >= strain.get("infect", INFECT_YEARS) or year - strain["start"] >= MAX_YEARS:
                strain["done"] = True
                self._told_plague(sim, year, strain)
                strain.pop("seen", None)                       # (only needed while it runs)

    def _fresh(self, sim, year, routes, ids) -> np.ndarray:
        """1 for places with a route to a people first met in trade within NEW_YEARS (and note new meetings)."""
        sp = sim.settlements.species
        out = np.zeros(ids.size)
        if not routes:
            return out
        for a in sorted(routes):
            for b, _, _ in routes[a]:
                if b > a and sp[a] != sp[b]:
                    key = f"{min(sp[a], sp[b])}/{max(sp[a], sp[b])}"
                    self.met.setdefault(key, int(year))
        for k, i in enumerate(ids.tolist()):
            for b, _, _ in routes.get(i, []):
                if sp[b] != sp[i] and year - self.met.get(f"{min(sp[b], sp[i])}/{max(sp[b], sp[i])}", -10 ** 9) < NEW_YEARS:
                    out[k] = 1.0
                    break
        return out

    def _told_plague(self, sim, year, strain):
        dead = int(round(strain["dead"]))
        great = (len(strain["struck"]) >= GREAT_PLACES and dead >= GREAT_DEAD
                 and strain["dead"] / max(strain.get("exposed", strain["dead"]), 1.0) >= GREAT_SHARE)
        if dead < PLAGUE_RECORD:
            return
        self.counts["plague"] += 1
        self.counts["great"] += int(great)
        annals = self._annals(sim)
        if annals is None:
            return
        order = sorted(strain["struck"], key=lambda p: (strain["struck"][p], p))
        xyz, rows = sim.world.xyz, sim.settlements.row
        far = max(EARTH_KM * math.acos(min(1.0, float(xyz[rows[p]] @ xyz[rows[strain["origin"]]]))) for p in order)
        annals.add(year, "plague", realms=self._realms_of(sim, order), settlements=order[:30],
                   figures={"dead": dead, "name": strain["name"], "began": strain["start"], "years": int(year - strain["start"] + 1),
                            "places": len(order), "origin": strain["origin"], "great": bool(great),
                            "might": strain["might"], "farthest_km": int(round(far)),
                            "share": round(strain["dead"] / max(strain.get("exposed", 0.0), 1.0), 4)},
                   why=["trade routes"] if len(order) > 1 else [])

    # ── shortages ──
    def _hungry(self, sim, year, cond):
        places, pop = sim.settlements, sim.peoples.pop
        keep = []
        for h in self.hunger:
            i = h["place"]
            if places.abandoned[i] < 0 and year <= h["until"]:
                row = places.row[i]
                share = h["share"]
                cond.death[row] = 1 - (1 - cond.death[row]) * (1 - share)
                dead = float(pop[:, row].sum() * share)
                h["dead"] += dead
                self.dead["shortage"] += dead
            if year < h["until"] and places.abandoned[i] < 0:
                keep.append(h)
            else:
                self._told_shortage(sim, year, h)
        self.hunger = keep

    def _told_shortage(self, sim, year, h):
        self.counts["shortage"] += 1
        annals = self._annals(sim)
        if annals is None:
            return
        annals.add(year, "shortage", realms=self._realms_of(sim, [h["place"]]), settlements=[h["place"]],
                   figures={"good": h["good"], "staple": h["staple"], "dead": int(round(h["dead"])),
                            "began": h["start"], "lost": h["lost"], "cause": h["cause"]},
                   why=["routes cut"])

    def _shortage(self, sim, year):
        econ, places = sim.economy, sim.settlements
        if econ.year != year or year % 10:
            return
        ids = places.living_ids()
        n = econ.sup.shape[0]
        if ids.size == 0 or n == 0:
            return
        if not hasattr(self, "_staples"):
            from . import commodities as K, industry as I
            grain = [econ.col[c.id] for c in K.TREE if c.path.startswith("Crops/Food/") and "grain" in c.path]
            fuel = [econ.col[f] for f in I.FUELS if f in econ.col]
            self._staples = (np.array(grain, np.int64), np.array(fuel, np.int64))
            self._names = [c.id for c in econ.goods] + [r.id for r in econ.recipes]
        routes = self._routes(sim)
        sup = econ.sup
        busy = {h["place"] for h in self.hunger}
        now: dict[int, list] = {}
        temp = sim.world.temp_year
        for i in ids.tolist():
            if i >= n:
                continue
            partners = [b for b, _, _ in routes.get(i, []) if b < n]
            row = []
            for cols in self._staples:
                if partners and cols.size:
                    block = sup[np.array(partners)][:, cols]
                    k = np.unravel_index(int(np.argmax(block)), block.shape)
                    row += [float(block[k]), int(cols[k[1]])]
                else:
                    row += [0.0, -1]
            now[i] = [row[0], row[2], row[1], row[3]]
            before = self.got.get(i)
            if before is None or places.size[i] < SHORT_SIZE or i in busy:
                continue
            for s, (cols, staple) in enumerate(zip(self._staples, ("grain", "fuel"))):
                if cols.size == 0:
                    continue
                own = float(sup[i, cols].max())
                if own < OWN_LOW and before[s] >= GOT_HIGH and now[i][s] < OWN_LOW:
                    share = SHORT_DEATH if staple == "grain" else FUEL_DEATH * float(temp[places.row[i]] < COLD_C)
                    good = self._names[before[2 + s]] if before[2 + s] >= 0 else staple
                    lost = len([b for b, _, _ in routes.get(i, [])])
                    cause = "war" if self._at_war(sim, i) else "routes cut"
                    self.hunger.append({"place": int(i), "start": int(year), "until": int(year + SHORT_YEARS),
                                        "share": share * self.rate["shortage"], "staple": staple, "good": good,
                                        "dead": 0.0, "lost": lost, "cause": cause})
                    busy.add(i)
                    break
        self.got = now

    @staticmethod
    def _at_war(sim, place) -> bool:
        if not getattr(sim, "kingdoms", False):
            return False
        owner = sim.realms.owner
        if place >= owner.size or owner[place] < 0:
            return False
        r = int(owner[place])
        return any(w.get("ended") is None and r in (w.get("a"), w.get("b")) for w in getattr(sim.realms, "war", []))

    # ── famine ──
    def _famine(self, sim, year):
        places, peoples, trade = sim.settlements, sim.peoples, sim.trade
        starved = peoples.last_starved.sum(0)
        n = len(places.row)
        terr = trade.territory
        ok = (terr >= 0) & (terr < n)
        if ok.any() and starved.any():
            dead = np.bincount(terr[ok], starved[ok], minlength=n)
            people = np.bincount(terr[ok], peoples.pop.sum(0)[ok], minlength=n)
        else:
            dead = people = np.zeros(n)
        on = (dead >= FAMINE_MIN) & (dead >= FAMINE_SHARE * np.maximum(people, 1.0))
        alive = np.array(places.abandoned, np.int64) < 0
        on &= alive
        for i in np.flatnonzero(on).tolist():
            ep = self.famine.get(i)
            if ep is None:
                ep = self.famine[i] = {"start": int(year), "dead": 0.0, "people": float(people[i] + dead[i]),
                                       "cause": self._cause(sim, year, i)}
            ep["dead"] += float(dead[i])
            ep["last_people"] = float(people[i])
            self.dead["famine"] += float(dead[i])
        ended = [i for i in sorted(self.famine) if not (i < on.size and on[i])]
        if not ended:
            return
        eps = {i: self.famine.pop(i) for i in ended}
        total = sum(e["dead"] for e in eps.values())
        if total < FAMINE_RECORD:
            return
        self.counts["famine"] += 1
        annals = self._annals(sim)
        if annals is None:
            return
        fled = sum(max(e["people"] - e.get("last_people", e["people"]) - e["dead"], 0.0) for e in eps.values())
        by = sorted(eps, key=lambda i: (-eps[i]["dead"], i))
        causes: dict[str, float] = {}
        for e in eps.values():
            causes[e["cause"]] = causes.get(e["cause"], 0.0) + e["dead"]
        cause = max(causes, key=lambda k: (causes[k], k))
        annals.add(year, "famine", realms=self._realms_of(sim, by), settlements=by[:12],
                   figures={"dead": int(round(total)), "fled": int(round(fled)), "began": min(e["start"] for e in eps.values()),
                            "years": int(year - min(e["start"] for e in eps.values())), "places": len(by), "cause": cause},
                   why=[cause])

    def _cause(self, sim, year, place) -> str:
        row = sim.settlements.row[place]
        for item in getattr(sim.realms, "pending", []) if getattr(sim, "kingdoms", False) else []:
            when, rows, share, ravage, until = item
            if ravage > 0 and when <= year <= until and row in set(np.asarray(rows).tolist()):
                return "war"
        if any(h["place"] == place for h in self.hunger):
            return "routes cut"
        climate = getattr(sim, "climate", None)
        if climate is not None:
            dt, dr = climate.anomaly(year)
            if dt <= -0.5:
                return "cold"
            if dr <= -0.06:
                return "drought"
        return "dearth"

    # ── migration ──
    def _migrate(self, sim, year):
        climate, peoples, places = sim.climate, sim.peoples, sim.settlements
        dt, dr = climate.anomaly(year)
        kind = "cold" if dt <= -SPELL_DT else "dry" if dr <= -SPELL_DR else None
        if kind is None:
            if self.spell is not None:
                self._told_migration(sim, year)
                self.spell = None
            return
        S, L = peoples.S, peoples.L
        if self.spell is None:
            self.spell = {"kind": kind, "start": int(year), "out": np.zeros((S, L)), "in": np.zeros((S, L)),
                          "to": np.full((S, L), -1, np.int64)}
        farm = np.asarray(climate.factors(year)[0], np.float64)
        pop = peoples.pop
        failing = farm < MIG_AT
        if not failing.any():
            return
        cap = peoples.capacity() * farm[None, :]
        w = sim.world
        land = ~w.edge_sea
        a, b = w.edge_src[land], w.edge_dst[land]
        drowned = w.drowned
        for s in range(S):
            src_ok = failing & (pop[s] > 1.0)
            if not src_ok.any():
                continue
            room = np.maximum(cap[s] - pop[s], 0.0)
            good = (room > 0.05 * np.maximum(cap[s], 1e-9)) & (peoples.hab[s] > 0) & ~drowned
            q = np.where(good, np.floor(np.clip(farm, 0, 9.99) * 1e4), -1).astype(np.int64)
            key = np.where(q >= 0, q * L + (L - 1 - np.arange(L)), -1)
            best = key.copy()
            for _ in range(MIG_RINGS):
                grown = best.copy()
                np.maximum.at(grown, a, best[b])
                best = grown
            has = best >= 0
            dest = np.where(has, L - 1 - best % L, -1)
            dfarm = np.where(has, (best // L) / 1e4, 0.0)
            go = src_ok & has & (dfarm >= farm + MIG_GAIN) & (dest != np.arange(L))
            if not go.any():
                continue
            src = np.flatnonzero(go)
            dst = dest[src]
            share = np.minimum(MIG_RATE * self.rate["migration"] * (MIG_AT - farm[src]), MIG_MOST)
            people = pop[s, src] * share
            want = np.bincount(dst, people, minlength=L)
            scale = np.divide(MIG_ROOM * room, want, out=np.ones(L), where=want > 0)
            people = people * np.minimum(scale[dst], 1.0)
            keep = people > 0.5
            src, dst, people = src[keep], dst[keep], people[keep]
            if src.size == 0:
                continue
            f_src = peoples.farming[s, src].astype(np.float64)
            farmers_dst = pop[s] * peoples.farming[s].astype(np.float64) + np.bincount(dst, people * f_src, minlength=L)
            farmers_dst -= np.bincount(src, people * f_src, minlength=L)
            empty = pop[s] <= 0
            pop[s] -= np.bincount(src, people, minlength=L)
            pop[s] += np.bincount(dst, people, minlength=L)
            np.maximum(pop[s], 0.0, out=pop[s])
            peoples.farming[s] = np.clip(np.divide(np.maximum(farmers_dst, 0.0), pop[s], out=np.zeros(L), where=pop[s] > 0), 0, 1)
            new = np.flatnonzero(empty & (pop[s] > 0))
            if new.size:                                     # newly settled rows take the community of their biggest sender
                comm = sim.comm
                order = np.lexsort((src, -people, dst))
                first = np.ones(order.size, bool)
                first[1:] = dst[order][1:] != dst[order][:-1]
                lead = {int(d): int(r) for d, r in zip(dst[order][first].tolist(), src[order][first].tolist())}
                for r in new.tolist():
                    if r in lead:
                        comm[s, r] = comm[s, lead[r]]
            self.spell["out"][s] += np.bincount(src, people, minlength=L)
            self.spell["in"][s] += np.bincount(dst, people, minlength=L)
            self.spell["to"][s, src] = dst
            self.moved += float(people.sum())

    def _told_migration(self, sim, year):
        sp = self.spell
        places = sim.settlements
        annals = self._annals(sim)
        for s in range(sp["out"].shape[0]):
            total = float(sp["out"][s].sum())
            if total < MIG_RECORD:
                continue
            self.counts["migration"] += 1
            if annals is None:
                continue
            frm = int(np.argmax(sp["out"][s]))
            to = int(sp["to"][s, frm]) if sp["to"][s, frm] >= 0 else int(np.argmax(sp["in"][s]))
            near_f = places.nearest(frm, MIG_NEAR_KM)
            near_t = places.nearest(to, MIG_NEAR_KM)
            xyz = sim.world.xyz
            km = EARTH_KM * math.acos(min(1.0, float(xyz[frm] @ xyz[to])))
            annals.add(year, "migration", realms=self._realms_of(sim, [p for p in (near_f, near_t) if p is not None]),
                       settlements=[p for p in (near_f, near_t) if p is not None],
                       figures={"from": frm, "to": to, "people": int(round(total)), "species": int(s), "spell": sp["kind"],
                                "began": sp["start"], "years": int(year - sp["start"]), "km": int(round(km)),
                                "from_place": near_f, "to_place": near_t},
                       why=[sp["kind"]])

    # ── saving ──
    def state(self) -> dict:
        spell = None
        if self.spell is not None:
            spell = {"kind": self.spell["kind"], "start": self.spell["start"],
                     "out": self.spell["out"].copy(), "in": self.spell["in"].copy(), "to": self.spell["to"].copy()}
        return {"strains": json.loads(json.dumps(self.strains)), "immune": self.immune.copy(),
                "immune_year": self.immune_year.copy(), "met": dict(self.met),
                "famine": json.loads(json.dumps(self.famine)), "got": json.loads(json.dumps(self.got)),
                "hunger": json.loads(json.dumps(self.hunger)), "spell": spell, "counts": dict(self.counts),
                "dead": dict(self.dead), "moved": float(self.moved)}

    def load(self, state: dict) -> None:
        self._reset()
        if not state:
            return
        self.strains = json.loads(json.dumps(state["strains"]))
        for s in self.strains:
            s["struck"] = {int(k): int(v) for k, v in s["struck"].items()}
        self.immune = np.array(state["immune"], np.float64)
        self.immune_year = np.array(state["immune_year"], np.int64)
        self.met = dict(state["met"])
        self.famine = {int(k): dict(v) for k, v in state["famine"].items()}
        self.got = {int(k): list(v) for k, v in state["got"].items()}
        self.hunger = [dict(h) for h in state["hunger"]]
        sp = state["spell"]
        self.spell = None if sp is None else {"kind": sp["kind"], "start": sp["start"],
                                              "out": np.array(sp["out"], np.float64), "in": np.array(sp["in"], np.float64),
                                              "to": np.array(sp["to"], np.int64)}
        self.counts = dict(state["counts"])
        self.dead = {k: float(v) for k, v in state["dead"].items()}
        self.moved = float(state["moved"])

    def digest(self) -> bytes:
        st = self.state()
        spell = st.pop("spell")
        imm, immy = st.pop("immune"), st.pop("immune_year")
        out = json.dumps(st, sort_keys=True, default=float).encode() + imm.tobytes() + immy.tobytes()
        if spell is not None:
            out += json.dumps([spell["kind"], spell["start"]]).encode() + spell["out"].tobytes() + spell["in"].tobytes() + spell["to"].tobytes()
        return out

    def frame(self) -> dict:
        active = [[s["id"], len(s["struck"])] for s in self.strains if not s["done"]]
        return {"plagues": active, "hunger": [h["place"] for h in self.hunger],
                "spell": None if self.spell is None else self.spell["kind"], "counts": dict(self.counts),
                "dead": {k: int(round(v)) for k, v in self.dead.items()}, "moved": int(round(self.moved))}


# ── sentences ──
def _towns(teller, ids, most=3):
    names = [teller.town(i) for i in ids]
    names = ([x for x in names if x not in ("an unnamed settlement", "a place now unknown")] or names)[:most]
    if len(names) <= 1:
        return names[0] if names else "a town"
    return ", ".join(names[:-1]) + " and " + names[-1]


def _plague(a, t):
    f = a["figures"]
    name = f["name"][0].upper() + f["name"][1:]
    n = f["places"]
    if n <= 1:
        return f"{name} broke out in {f['began']}; some {t.count(f['dead'])} died before it burned out."
    where = f" along the trade roads to {n - 1} other {_plural(n - 1, 'place', 'places')}"
    years = f"over {f['years']} {_plural(f['years'], 'year', 'years')}"
    great = "A great plague: " if f.get("great") else ""
    return f"{great}{name} broke out in {f['began']} and spread{where} {years}; some {t.count(f['dead'])} died."


def _famine(a, t):
    f = a["figures"]
    why = {"war": "War burned the fields", "routes cut": "With the roads cut", "cold": "The cold ruined the harvests",
           "drought": "The rains failed", "dearth": "The harvests failed"}.get(f.get("cause"), "The harvests failed")
    fled = f", and {t.count(f['fled'])} fled" if f.get("fled", 0) >= 100 else ""
    return f"{why}: famine in the country round {_towns(t, a['settlements'])}; some {t.count(f['dead'])} starved{fled}."


def _shortage(a, t):
    f = a["figures"]
    town = t.town(a["settlements"][0]) if a["settlements"] else "a town"
    good = str(f.get("good", f.get("staple", "grain"))).replace("_", " ")
    why = "at war and cut off" if f.get("cause") == "war" else "cut off from those who sold it"
    dead = f"; some {t.count(f['dead'])} died" if f.get("dead", 0) >= 10 else ""
    return f"{town}, {why}, ran short of {good}{dead}."


def _migration(a, t):
    f = a["figures"]
    who = t.kind_of(f.get("species", -1))
    what = {"cold": "Driven by the cold", "dry": "Driven by drought"}.get(f.get("spell"), "Driven by hard years")
    frm = f" the country round {t.town(f['from_place'])}" if f.get("from_place") is not None else " their failing land"
    to = f" for the land near {t.town(f['to_place'])}" if f.get("to_place") is not None else " for better land"
    return f"{what}, some {t.count(f['people'])} {who} left{frm}{to}, about {t.count(f.get('km', 0))} km away."


DESCRIBE: dict = {"plague": _plague, "famine": _famine, "shortage": _shortage, "migration": _migration}
