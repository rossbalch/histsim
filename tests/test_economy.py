"""Recipes, the economy's knowledge, supply and wealth, and their reach into trade, settlements and war."""

import dataclasses
import tempfile
import unittest
from pathlib import Path

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.scenario import ScenarioError
from histsim.sim import commodities as K
from histsim.sim import economy as E
from histsim.sim import industry as I
from histsim.sim.engine import Simulation

POC = scenario.ROOT / "scenarios" / "poc.toml"


class Recipes(unittest.TestCase):
    def test_every_recipe_is_well_formed_and_ordered(self):
        ids = [r.id for r in I.RECIPES]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertFalse(set(ids) & set(K.BY_ID), "a recipe shares an id with a raw good")
        for r in I.RECIPES:
            self.assertIn(r.tech, K.TECH_BY_ID, r.id)
            self.assertIn(r.value, range(1, 6), r.id)
            self.assertTrue(0 <= r.bulk <= 1 and 0 <= r.perishable <= 1, r.id)
            for item in r.inputs:
                for y in (item if isinstance(item, tuple) else (item,)):
                    self.assertTrue(y == I.FUEL or y in K.BY_ID or I.ORDER.get(y, 10 ** 6) < I.ORDER[r.id], f"{r.id} needs {y}")

    def test_nothing_is_made_before_its_materials_can_be_had(self):
        for r in I.RECIPES:
            ages = []
            for item in r.inputs:
                alt = [y for y in (item if isinstance(item, tuple) else (item,)) if y in K.BY_ID]
                if alt:
                    ages.append(min(K.age_of(K.BY_ID[y]) for y in alt))
            self.assertLessEqual(max(ages, default=0), K.AGES.index(K.AGES[K.TECH_BY_ID[r.tech].age]) + 1, r.id)

    def test_the_metal_staircase(self):
        by = I.BY_ID
        self.assertEqual(sorted(x for x in (by["arms_bronze"].arms, by["arms_iron"].arms, by["arms_steel"].arms,
                                            by["enchanted"].arms, by["wyrmarmour"].arms)),
                         [by["arms_bronze"].arms, by["arms_iron"].arms, by["arms_steel"].arms, by["enchanted"].arms,
                          by["wyrmarmour"].arms])
        self.assertIn("tin", by["bronze"].inputs)                    # tin lies far from copper: bronze is a trade
        self.assertIn(I.FUEL, by["bronze"].inputs)
        self.assertIn(I.FUEL, by["ironware"].inputs)                 # the furnace goes to the wood
        self.assertGreater(by["charcoal"].bulk, 0.8)
        self.assertLess(K.TECH_BY_ID["bronze-working"].age, K.TECH_BY_ID["iron-working"].age)

    def test_every_technology_does_something(self):
        used = {r.tech for r in I.RECIPES} | {u for t in K.TECHS for u in t.requires} | {K.tech_of(c) for c in K.TREE}
        for t in K.TECHS:
            if t.id != "foraging":
                self.assertTrue(t.opens or t.id in used, t.id)


class Setup(unittest.TestCase):
    def test_economy_needs_trade_and_knows_its_keys(self):
        text = POC.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as folder:
            for bad, why in (("[trade]\r\nenabled = true", "[trade]\r\nenabled = false"), ("[economy]\r\nenabled = true", "[economy]\r\nenabled = true\r\nfoo = 1")):
                path = Path(folder) / "bad.toml"
                src = text.replace("\r\n", "\n").replace("\n", "\r\n")
                if bad not in src:
                    self.skipTest("poc.toml has no [trade] enabled line to flip")
                path.write_text(src.replace(bad, why, 1), encoding="utf-8")
                with self.assertRaises(ScenarioError, msg=why):
                    scenario.load(path)

    def test_the_main_scenario_has_it_on(self):
        self.assertTrue(scenario.load(POC).economy["enabled"])


class OnARun(unittest.TestCase):
    YEARS = 1800

    @classmethod
    def setUpClass(cls):
        cls.scenario = scenario.load(POC)
        cls.bundle = Bundle(scenario.ROOT / "worlds" / "poc")
        cls.sim = Simulation(cls.scenario, cls.bundle, seed=1)
        cls.sim.run(cls.YEARS)

    def test_wealth_arms_and_knowledge_are_sane(self):
        e, s = self.sim.economy, self.sim.settlements
        ids = s.living_ids()
        self.assertGreater(ids.size, 20)
        self.assertTrue(((e.wealth[ids] >= 0) & (e.wealth[ids] <= 1)).all())
        self.assertTrue((e.arms >= 0).all())
        self.assertTrue(e.known[e.tix["foraging"], ids].all())
        self.assertTrue(e.known[e.tix["farming"], ids].any())
        self.assertGreater(float(e.wealth[ids].std()), 0.03)             # places differ
        self.assertTrue(np.allclose(s.wealth[ids], e.wealth[ids]))       # and settlements were told

    def test_the_richer_places_are_the_bigger(self):
        e, s = self.sim.economy, self.sim.settlements
        ids = s.living_ids()
        a, b = np.argsort(np.argsort(e.wealth[ids])), np.argsort(np.argsort(s.size[ids]))
        self.assertGreater(float(np.corrcoef(a, b)[0, 1]), 0.1)

    def test_trade_reads_what_places_make(self):
        e = self.sim.economy
        ids = self.sim.settlements.living_ids()[:6]
        c = e.complement(ids[:3], ids[3:6])
        self.assertTrue(((c >= 0) & (c <= 1)).all())
        self.assertEqual(float(e.complement(ids[:1], ids[:1])[0]), 0.0)
        self.assertTrue(np.allclose(e.complement(ids[:3], ids[3:6]), e.complement(ids[3:6], ids[:3])))

    def test_replay_from_a_keyframe_is_identical(self):
        other = self.sim.fork(1500)
        other.run(self.YEARS - 1500)
        self.assertEqual(other.digest(), self.sim.digest())

    def test_a_realm_without_the_economy_is_neutral(self):
        bare = dataclasses.replace(self.scenario, economy={"enabled": False, "rate": 1.0})
        sim = Simulation(bare, self.bundle, seed=1)
        sim.run(30)
        self.assertIsNone(sim.economy)
        self.assertTrue(np.all(sim.settlements.wealth == 0.5))


if __name__ == "__main__":
    unittest.main()
