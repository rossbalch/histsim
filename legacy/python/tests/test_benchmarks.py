"""Builder F, round 5: every contract annals kind is told, mottoes in a character's language, and the real-history
benchmarks measured on a run with their scoring table."""

import unittest
from types import SimpleNamespace

import numpy as np

from histsim import ensemble, scenario
from histsim.bundle import Bundle
from histsim.sim import chronicle, mottoes
from histsim.sim.chronicle import Teller

POC = scenario.ROOT / "scenarios" / "poc.toml"
WORLD = scenario.ROOT / "worlds" / "poc"
CONTRACT = ("earthquake", "eruption", "flood", "river_moved", "sea_rose", "sea_fell", "plague", "famine", "shortage",
            "migration", "personal_union", "colony_founded", "heir_named", "discovery_realm", "institution")


def teller():
    realm = {"id": 0, "name": "Aram", "peak_towns": 5, "titles": None}
    other = {"id": 1, "name": "Belo", "peak_towns": 1, "titles": None}
    ruler = {"id": 0, "name": "Ostan", "number": 2, "epithet": None, "reign_end": None, "died": None}
    R = SimpleNamespace(realm_list=[realm, other], ruler_list=[ruler], seed=7, belief=None, lifespan=[60])
    places = SimpleNamespace(row=[3, 4], name=["Ketal", ""], named=[0, 0])
    return Teller(R, places, [], ["humans"])


def record(kind, i=0, **figures):
    return {"id": i, "year": 120, "kind": kind, "figures": figures, "realms": [0, 1], "settlements": [0, 1],
            "rulers": [0], "faiths": [], "events": [], "causes": [], "why": []}


class ContractKinds(unittest.TestCase):
    def test_every_contract_kind_is_told(self):
        self.assertEqual(set(CONTRACT), set(chronicle.CONTRACT_KINDS))
        t = teller()
        for k, kind in enumerate(CONTRACT):
            for figures in ({}, {"killed": 1200, "dead": 5000, "rows": 4, "metres": 2.5, "good": "grain",
                                 "people": 3000, "tech": "code-of-law", "how": "local"}):
                text = t.sentence(record(kind, k, **figures))
                self.assertIsInstance(text, str, kind)
                self.assertTrue(text.strip() and "None" not in text and "{" not in text, (kind, text))
                self.assertTrue(text.endswith("."), (kind, text))
            bare = {**record(kind, k), "realms": [], "settlements": [], "rulers": []}
            self.assertTrue(t.sentence(bare), kind)

    def test_a_module_sentence_comes_first_and_falls_back(self):
        t = teller()
        saved = dict(chronicle.REGISTRY)
        try:
            chronicle.register({"famine": lambda a, tl: f"Hunger at {tl.town(a['settlements'][0])}."})
            self.assertEqual(t.sentence(record("famine")), "Hunger at Ketal.")
            chronicle.register({"famine": lambda a, tl: None})
            self.assertTrue(t.sentence(record("famine")).startswith("Famine struck"))
            chronicle.register({"famine": lambda a, tl: a["figures"]["missing"]})
            self.assertTrue(t.sentence(record("famine")).startswith("Famine struck"))
        finally:
            chronicle.REGISTRY.clear()
            chronicle.REGISTRY.update(saved)


class Measures(unittest.TestCase):
    def test_stylized_on_a_made_up_history(self):
        """Known answers: sizes 1/rank give exponent 1; realm lives and wars as set."""
        sizes = 1e5 / np.arange(1, 61)
        realm_list = [{"id": i, "founded": 0, "ended": e, "species": 0} for i, e in enumerate((50, 150, 250, None))]
        realms = SimpleNamespace(realm_list=realm_list, war=[{"began": 10}] * 4, owner=np.array([3] * 60),
                                 annals=SimpleNamespace(log=[
                                     {"id": 0, "year": 100, "kind": "famine", "figures": {"dead": 10}},
                                     {"id": 1, "year": 200, "kind": "plague", "figures": {"dead": 400000}}]))
        sim = SimpleNamespace(settlements=SimpleNamespace(size=sizes, living_ids=lambda: np.arange(60)), realms=realms,
                              peoples=SimpleNamespace(pop=np.array([[1e6]])), year=400, frames={}, economy=None,
                              events=SimpleNamespace(log=[]))
        out = ensemble.stylized(sim)
        self.assertAlmostEqual(out["bench: rank-size exponent"], 1.0, places=6)
        self.assertAlmostEqual(out["bench: primacy (largest / second town of a realm)"], 2.0)
        self.assertEqual(out["bench: realm lifetime median (years)"], 150)
        self.assertAlmostEqual(out["bench: realms ended within 100 years (share)"], 1 / 3)
        self.assertAlmostEqual(out["bench: wars per realm-century"], 8 / 8.5)
        self.assertAlmostEqual(out["bench: worst plague deaths (share)"], 0.4)
        self.assertAlmostEqual(out["bench: famines per realm-century"], 1 / 8.5)
        table = ensemble.score([dict(out, seed=1), dict(out, seed=2)])
        self.assertIn("| rank-size exponent | 0.8-1.3 | 1 | 1 | 1 | within | 2/2 |", table)
        self.assertIn("| wars per realm-century | 1-10 |", table)
        self.assertIn("below", table)
        self.assertEqual(ensemble.verdict(None, 0, 1), "no data")

    def test_towns_only_spread_lag(self):
        """Round 6: the lag over places of SPREAD_TOWN+ only reads the frames' per-place bits."""
        def frame(know):                       # five places: three towns (first three), two hamlets; one technology
            know = np.array(know, bool)[:, None]
            return {"places": {"id": np.arange(5), "size": np.array([5000.0, 2000.0, 1500.0, 50.0, 40.0])},
                    "econ": {"tech_places": np.array([know.sum()]), "know": np.packbits(know, axis=1)}}
        e = SimpleNamespace(first={"bronze": {"year": 100}}, tix={"bronze": 0})
        sim = SimpleNamespace(economy=e, frames={100: frame([1, 0, 0, 0, 0]), 150: frame([1, 1, 0, 0, 0]),
                                                 300: frame([1, 1, 1, 0, 0])})
        self.assertEqual(ensemble.spread_lags(sim), {"bronze": 200})
        self.assertEqual(ensemble.spread_lags(sim, ensemble.SPREAD_TOWN), {"bronze": 50})


@unittest.skipUnless(WORLD.exists(), "needs the exported poc world")
class OnARun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from histsim.sim.engine import Simulation
        sc = scenario.load(POC)
        cls.sim = Simulation(sc, Bundle(sc.bundle), seed=1)
        cls.sim.run(400)

    def test_measures_and_annals_counters(self):
        m = ensemble.measure(self.sim)
        for key in ensemble.BENCHMARKS:
            self.assertIn(key, m)
        kinds = {a["kind"] for a in self.sim.realms.annals.log}
        for k in kinds:
            self.assertEqual(m[f"annals: {k}"], sum(1 for a in self.sim.realms.annals.log if a["kind"] == k))
        self.assertIn("Against real history", "## Against real history\n\n" + ensemble.score([dict(m, seed=1)]))
        self.assertEqual(len(ensemble.score([dict(m, seed=1)]).splitlines()), 2 + len(ensemble.BENCHMARKS))

    def test_mottoes_are_fixed_and_change_nothing(self):
        before = self.sim.digest()
        sim = self.sim
        tried = 0
        for species in range(len(sim.scenario.species)):
            rows = np.flatnonzero(sim.comm[species] >= 0)[:5]
            for i, row in enumerate(rows):
                for calling in ("ruler", "explorer", "healer", "prophet"):
                    c = {"id": i, "key": i * 7919 + 13, "species": species, "row": int(row), "calling": calling,
                         "traits": ["devout", "brave"]}
                    m = mottoes.motto(sim, c)
                    self.assertIsNotNone(m)
                    self.assertEqual(m, mottoes.motto(sim, c))
                    self.assertTrue(m["text"] and m["gloss"] and m["virtue"] in mottoes.VIRTUES)
                    tried += 1
        self.assertTrue(tried)
        self.assertEqual(before, sim.digest())


if __name__ == "__main__":
    unittest.main()
