"""Plague, famine, shortages and climate migrations (sim/disease.py), founding for sparse peoples and found_at
(sim/settlements.py). Design: docs/reference/population-design.md."""

import dataclasses
import unittest
from types import SimpleNamespace

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.sim import disease as D
from histsim.sim.annals import Annals
from histsim.sim.chronicle import Teller
from histsim.sim.conditions import Conditions
from histsim.sim.engine import Simulation

POC = scenario.ROOT / "scenarios" / "poc.toml"
SIXTH = scenario.ROOT / "scenarios" / "sixth.toml"


# ── a small world of towns on a line, for the plague, famine and shortage rules ──
class Places:
    def __init__(self, n, size=20000.0):
        self.row = list(range(n))
        self.abandoned = [-1] * n
        self.size = np.full(n, float(size))
        self.trade = np.full(n, 0.5)
        self.name = [f"Town{i}" for i in range(n)]
        self.species = [0] * n
        # land neighbours on a line
        src, dst = [], []
        for r in range(n):
            for q in (r - 1, r + 1):
                if 0 <= q < n:
                    src.append(r)
                    dst.append(q)
        self.l_dst = np.array(dst, np.int64)
        self.l_start = np.searchsorted(np.array(src), np.arange(n + 1))

    def living_ids(self):
        return np.flatnonzero(np.array(self.abandoned) < 0)

    def nearest(self, row, max_km=None):
        return int(row)


class Econ:
    def __init__(self, n, known=()):
        self.tix = {t: k for k, t in enumerate(("sanitation", "medicine", "public-health", "quarantine", "germ-theory"))}
        self.known = set(known)
        self.year = 0

    def knows(self, place, tech):
        return tech in self.known


def town_sim(n=8, routes=None, known=(), sea=False):
    places = Places(n)
    if routes is None:
        routes = [(i, i + 1) for i in range(n - 1)]
    a = np.array([r[0] for r in routes], np.int64)
    b = np.array([r[1] for r in routes], np.int64)
    trade = SimpleNamespace(a=a, b=b, flow=np.full(a.size, 0.8), sea=np.full(a.size, sea),
                            territory=np.arange(n, dtype=np.int32))
    pop = np.full((1, n), 30000.0)
    peoples = SimpleNamespace(pop=pop, last_starved=np.zeros((1, n)), S=1, L=n)
    xyz = np.stack([np.cos(np.arange(n) * 0.01), np.sin(np.arange(n) * 0.01), np.zeros(n)], 1)
    realms = SimpleNamespace(annals=Annals(), owner=np.full(n, -1, np.int32), pending=[], war=[],
                             realm_list=[], seed=1)
    return SimpleNamespace(settlements=places, trade=trade, peoples=peoples, economy=Econ(n, known), climate=None,
                           kingdoms=True, realms=realms, world=SimpleNamespace(xyz=xyz, temp_year=np.full(n, 5.0)),
                           comm=np.zeros((1, n), np.int32), species=["Humans"])


def part(**table):
    sc = SimpleNamespace(disease={"enabled": True, **table})
    return D.Disease(None, sc, 7)


def outbreak(d, origin=0, might=1.0):
    d.strains.append({"id": len(d.strains), "start": 0, "origin": origin, "might": might,
                      "lethal": D.LETHAL[0] + (D.LETHAL[1] - D.LETHAL[0]) * might,
                      "spread": D.SPREAD[0] + (D.SPREAD[1] - D.SPREAD[0]) * might,
                      "name": "the Grey Death of Town0", "struck": {origin: 0}, "path": [[origin, -1, 0]],
                      "dead": 0.0, "done": False})


def run_plague(sim, d, years=12):
    deaths = np.zeros(sim.peoples.L)
    for year in range(1, years + 1):
        cond = Conditions.usual(1, sim.peoples.L)
        d.apply(sim, year, cond)
        deaths = 1 - (1 - deaths) * (1 - cond.death)
    return deaths


class Plague(unittest.TestCase):
    def test_spreads_along_the_routes_only(self):
        sim = town_sim(8, routes=[(0, 1), (1, 2), (2, 3), (3, 4)])          # 5, 6, 7 are off the network
        d = part(plague=0.0)                                                # (no new outbreaks: only this one)
        outbreak(d)
        run_plague(sim, d)
        struck = d.strains[0]["struck"]
        self.assertGreater(len(struck), 2, struck)
        self.assertFalse({5, 6, 7} & set(struck))
        years = [struck[p] for p in sorted(struck)]
        self.assertEqual(years, sorted(years))                              # town to town, over the years
        for p, src, _ in d.strains[0]["path"][1:]:
            self.assertEqual(abs(p - src), 1)                               # only along a route
        self.assertTrue(d.strains[0]["done"])
        rec = [a for a in sim.realms.annals.log if a["kind"] == "plague"]
        self.assertEqual(len(rec), 1)
        self.assertGreater(rec[0]["figures"]["dead"], 0)
        text = D.DESCRIBE["plague"](rec[0], Teller(sim.realms, sim.settlements, [], sim.species))
        self.assertIn("Grey Death", text)

    def test_less_with_sanitation_and_quarantine(self):
        def total(known):
            out = []
            for k in range(6):                                                # several chains of chance
                sim = town_sim(10, known=known)
                d = D.Disease(None, SimpleNamespace(disease={"enabled": True, "plague": 0.0}), 100 + k)
                outbreak(d)
                deaths = run_plague(sim, d, 15)
                out.append((len(d.strains[0]["struck"]), float(deaths.sum())))
            return np.array(out).sum(0)
        plain = total(())
        guarded = total(("sanitation", "medicine", "public-health", "quarantine"))
        self.assertLess(guarded[1], 0.6 * plain[1])
        self.assertLessEqual(guarded[0], plain[0])

    def test_immunity(self):
        sim = town_sim(3)
        d = part(plague=1e6)                                                # every town falls sick at once
        run_plague(sim, d, 1)
        self.assertGreater(d._immunity([0], 1)[0], 0.6)
        self.assertLess(d._immunity([0], 400)[0], 0.05)

    def test_outbreaks_start_in_big_busy_towns(self):
        sim = town_sim(6)
        sim.settlements.size[:3] = 500.0                                   # too small to breed one
        d = part(plague=200.0)
        for year in range(1, 60):
            d.apply(sim, year, Conditions.usual(1, 6))
        origins = {s["origin"] for s in d.strains}
        self.assertTrue(origins)
        self.assertFalse(origins & {0, 1, 2})

    def test_unknown_key(self):
        with self.assertRaises(scenario.ScenarioError):
            part(pestilence=1.0)


class Hunger(unittest.TestCase):
    def test_famine_under_a_forced_bad_year(self):
        sim = town_sim(4)
        d = part()
        sim.peoples.last_starved[0, 1] = 400.0                             # a bad year round town 1 ...
        sim.peoples.last_starved[0, 2] = 300.0
        d.step(sim, 1)
        self.assertEqual(sorted(d.famine), [1, 2])
        sim.peoples.last_starved[:] = 0.0                                   # ... and then a good one
        d.step(sim, 2)
        rec = [a for a in sim.realms.annals.log if a["kind"] == "famine"]
        self.assertEqual(len(rec), 1)
        self.assertEqual(rec[0]["figures"]["dead"], 700)
        self.assertEqual(rec[0]["settlements"], [1, 2])
        self.assertTrue(D.DESCRIBE["famine"](rec[0], Teller(sim.realms, sim.settlements, [], sim.species)))

    def test_shortage_when_the_routes_fail(self):
        sim = town_sim(3, routes=[(0, 1)])
        econ = sim.economy
        econ.col = {"wheat": 0, "firewood": 1}
        econ.goods = [SimpleNamespace(id="wheat"), SimpleNamespace(id="firewood")]
        econ.recipes = []
        d = part()
        d._staples = (np.array([0]), np.array([1]))
        d._names = ["wheat", "firewood"]
        econ.sup = np.array([[0.0, 0.9], [0.9, 0.9], [0.9, 0.9]], np.float32)   # town 0 buys its grain from town 1
        econ.year = 10
        d._shortage(sim, 10)
        self.assertFalse(d.hunger)
        sim.trade.a, sim.trade.b = np.zeros(0, np.int64), np.zeros(0, np.int64)     # the route is cut
        sim.trade.flow, sim.trade.sea = np.zeros(0), np.zeros(0, bool)
        econ.year = 20
        d._shortage(sim, 20)
        self.assertEqual([h["place"] for h in d.hunger], [0])
        for year in range(21, 25):
            cond = Conditions.usual(1, 3)
            d.apply(sim, year, cond)
            if year <= 23:
                self.assertGreater(cond.death[0], 0)
        rec = [a for a in sim.realms.annals.log if a["kind"] == "shortage"]
        self.assertEqual(len(rec), 1)
        self.assertEqual(rec[0]["figures"]["good"], "wheat")
        self.assertIn("wheat", D.DESCRIBE["shortage"](rec[0], Teller(sim.realms, sim.settlements, [], sim.species)))


class History(unittest.TestCase):
    """A real run of the proof-of-concept world with disease on."""

    @classmethod
    def setUpClass(cls):
        cls.sc = scenario.load(POC)
        cls.bundle = Bundle(cls.sc.bundle)
        cls.on = dataclasses.replace(cls.sc, disease={"enabled": True})
        cls.sim = Simulation(cls.on, cls.bundle, seed=1)
        cls.sim.run(260)

    def disease(self, sim):
        return [p for p in sim.parts if p.name == "disease"][0]

    def test_off_is_neutral(self):
        off = Simulation(self.sc, self.bundle, seed=1)
        self.assertFalse(any(p.name == "disease" for p in off.parts))
        self.assertFalse(off.settlements.sparse)                           # (poc's species keep the old rules)
        zero = dataclasses.replace(self.sc, disease={"enabled": True, "plague": 0, "famine": 0, "shortage": 0,
                                                     "migration": 0})
        quiet = Simulation(zero, self.bundle, seed=1)
        off.run(60)
        quiet.run(60)
        self.assertTrue(np.array_equal(off.peoples.pop, quiet.peoples.pop))
        self.assertEqual(off.settlements.frame()["row"].tolist(), quiet.settlements.frame()["row"].tolist())

    def test_deterministic_and_fork_equal(self):
        again = Simulation(self.on, self.bundle, seed=1)
        again.run(260)
        self.assertEqual(again.digest(), self.sim.digest())
        fork = self.sim.fork(255)
        while fork.year < 260:
            fork.step()
        self.assertEqual(fork.digest(), self.sim.digest())
        self.assertEqual(self.disease(fork).state()["counts"], self.disease(self.sim).state()["counts"])

    def test_migration_in_a_forced_cold_spell(self):
        sim = self.sim.fork(self.sim.year)
        d = self.disease(sim)
        L = sim.world.size
        farm = np.where(np.arange(L) % 3 == 0, 0.6, 1.0)                     # every third row fails, its neighbours hold
        sim.climate = SimpleNamespace(anomaly=lambda year: (-2.0, -0.05), factors=lambda year: (farm, farm))
        before = sim.peoples.pop.sum()
        north = sim.peoples.pop[:, farm < 1].sum()
        for year in (265, 270, 275):
            d.step(sim, year)
        self.assertAlmostEqual(sim.peoples.pop.sum(), before, delta=before * 1e-9)     # moved, not made or lost
        self.assertLess(sim.peoples.pop[:, farm < 1].sum(), north * 0.95)
        self.assertGreater(d.moved, 0)
        sim.climate = SimpleNamespace(anomaly=lambda year: (0.0, 0.0), factors=lambda year: (np.ones(L), np.ones(L)))
        n = len(sim.realms.annals.log)
        d.step(sim, 280)                                                    # the spell ends: told
        rec = [a for a in sim.realms.annals.log[n:] if a["kind"] == "migration"]
        self.assertTrue(rec)
        f = rec[0]["figures"]
        self.assertGreater(farm[f["to"]], farm[f["from"]])
        self.assertGreaterEqual(f["people"], D.MIG_RECORD)
        teller = Teller(sim.realms, sim.settlements, sim.events.log, sim.species)
        self.assertIn("Driven by the cold", D.DESCRIBE["migration"](rec[0], teller))


class FoundAt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sc = scenario.load(POC)
        cls.sim = Simulation(sc, Bundle(sc.bundle), seed=1)
        cls.sim.run(150)

    def test_found_at_and_refusals(self):
        sim = self.sim.fork(self.sim.year)
        st, P = sim.settlements, sim.peoples
        s = 0
        rows = np.flatnonzero((P.pop[s] > 50) & (st.favour > 0) & (st.at_row < 0))
        free = [r for r in rows.tolist()
                if not (st.at_row[st.l_dst[st.l_start[r]:st.l_start[r + 1]]] >= 0).any()]
        self.assertTrue(free)
        row = max(free, key=lambda r: (P.pop[s, r], -r))
        total = P.pop.sum()
        i = st.found_at(row, sim.year, s, 200.0)
        self.assertIsNotNone(i)
        self.assertEqual(st.at(row), i)
        self.assertEqual(st.species[i], s)
        self.assertEqual(st.why[i], "colony")
        self.assertAlmostEqual(P.pop.sum(), total, delta=1e-6 * total)                # people moved, not made
        self.assertIsNone(st.found_at(row, sim.year, s, 200.0))                       # taken
        nb = int(st.l_dst[st.l_start[row]])
        self.assertIsNone(st.found_at(nb, sim.year, s, 200.0))                        # next to a place
        self.assertIsNone(st.found_at(-1, sim.year, s, 200.0))                        # not a land row (the sea)
        self.assertIsNone(st.found_at(st.L, sim.year, s, 200.0))
        ice = np.flatnonzero(st.favour <= 0)
        if ice.size:
            self.assertIsNone(st.found_at(int(ice[0]), sim.year, s, 200.0))          # ice or drowned
        self.assertIsNone(st.found_at(free[-1], sim.year, s, 0.0))                    # nobody to go
        # it lives on for a while (its fortune holds its aim at its size) and survives a save
        for _ in range(10):
            sim.step()
        self.assertLess(st.abandoned[i], 0)
        copy = sim.fork(sim.year)
        self.assertEqual(copy.settlements.why, {i: "colony"})


class SparseFounding(unittest.TestCase):
    def test_highland_holds_on_the_dry_world(self):
        sc = scenario.load(SIXTH)
        by = {s["id"]: s for s in sc.species}
        self.assertGreater(by["highland"]["hold"], 0)
        self.assertGreater(by["forest"]["hold"], 0)
        self.assertEqual(by["human"]["hold"], 0.0)
        self.assertEqual(by["human"]["town_min"], 1.0)
        bundle = Bundle(sc.bundle)
        h = [s["id"] for s in sc.species].index("highland")

        def highland_places(scn):
            sim = Simulation(scn, bundle, seed=1)
            sim.run(300)
            st = sim.settlements
            return sum(1 for i in range(len(st.row)) if st.species[i] == h), st

        got, st = highland_places(sc)
        self.assertGreater(got, 0)
        self.assertTrue(st.sparse)
        plain = dataclasses.replace(sc, species=[dict(s, hold=0.0, town_min=1.0) for s in sc.species])
        none, st = highland_places(plain)
        self.assertEqual(none, 0)
        self.assertFalse(st.sparse)


if __name__ == "__main__":
    unittest.main()
