"""Woods are felled and grow back, and felling them costs food and can bring war; peoples under no realm raid."""

import unittest
from unittest import mock

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.sim import raids as A
from histsim.sim import woods as W
from histsim.sim.conditions import Conditions
from histsim.sim.engine import Simulation

POC = scenario.ROOT / "scenarios" / "poc.toml"


class Woodland(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sim = Simulation(scenario.load(POC), Bundle(scenario.ROOT / "worlds" / "poc"), seed=1)
        cls.sim.run(60)

    def woods(self, clearing=0.0):
        """A Woods of its own over the same world, its first people clearing as given."""
        w = W.Woods(self.sim.world, self.sim.scenario, 1)
        w.rate[0] = clearing
        w.need[0] = max((W.WOODLAND_BELOW - clearing) / W.WOODLAND_BELOW, 0.0)
        return w

    def test_farmers_fell_the_woods_and_they_grow_back(self):
        w = self.woods(1.0)
        S, L = self.sim.peoples.pop.shape
        farmers = type("P", (), {"pop": np.zeros((S, L)), "farming": np.ones((S, L))})()
        farmers.pop[0] = 10 * self.sim.world.area_km2
        sim = type("Sim", (), {"peoples": farmers, "kingdoms": False})()
        for year in range(1, 101):
            w.step(sim, year)
        felled = float(w.cleared.mean())
        self.assertGreater(felled, 0.6)
        farmers.pop[0] = 0
        for year in range(101, 201):
            w.step(sim, year)
        self.assertLess(float(w.cleared.mean()), felled)
        self.assertGreater(float(w.cleared.mean()), felled * 0.4)            # slower back than felled

    def test_felled_woods_cost_food_and_a_woodland_people_most(self):
        w = self.woods(0.0)
        w.cleared[:] = 1.0
        S, L = self.sim.peoples.pop.shape
        c = Conditions.usual(S, L)
        w.apply(self.sim, 1, c)
        self.assertTrue(w.wooded.any())
        self.assertTrue(np.allclose(c.standing_forage[w.wooded], 1 - W.FORAGE_LOST))
        self.assertTrue(np.allclose(c.standing[0, w.wooded], 1 - W.HOME_LOST))
        self.assertTrue(np.allclose(c.standing_forage[~w.wooded], 1))
        self.assertTrue((c.farm_factor == 1).all() and (c.wild_factor == 1).all())      # no hard year

    def test_a_fork_replays_equal(self):
        fork = self.sim.fork(40)
        fork.run(20)
        self.assertEqual(fork.digest(), self.sim.digest())
        self.assertGreater(float(self.sim.woods.cleared.max()), 0)


class WithRealms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sim = Simulation(scenario.load(POC), Bundle(scenario.ROOT / "worlds" / "poc"), seed=1)
        cls.sim.run(2500)

    def test_the_chronicle_can_tell_it(self):
        teller = self.sim.realms.teller()
        for kind in W.DESCRIBE:
            record = {"id": 0, "year": 1, "kind": kind, "realms": [0], "rulers": [], "faiths": [], "settlements": [],
                      "figures": {"people": "Forest folk"}, "causes": [], "events": [], "why": []}
            self.assertTrue(teller.sentence(record).endswith("."))

    def test_a_woodland_realm_goes_to_war_over_felled_woods(self):
        sim = self.sim.fork(self.sim.year)
        R, woods = sim.realms, sim.woods
        living = [r for r in R.realm_list if r["ended"] is None and r["ruler"] is not None and len(R._members(r["id"]))]
        self.assertGreater(len(living), 1)
        a, b = living[0], living[1]
        woods.need = np.zeros(len(woods.need))
        woods.need[0] = 1.0                                              # the first people lives off the woods
        a["species"], b["species"] = 0, 1
        woods.cleared[:] = 1.0
        woods.wooded[:] = True
        ctx = R._context(sim.year, sim.peoples, sim.comm, sim.settlements, sim.trade, sim.events, sim.magic)
        R._land_of(ctx)
        R._might = lambda *args, **kwargs: 1.0                            # (evenly matched, whatever they are)
        hazard, why, _ = R._war_hazard(a["id"], b["id"], [(a["capital"], b["capital"])], ctx, 0)
        self.assertGreater(hazard, 0)
        self.assertIn("felled woods", why)


    def test_people_under_no_realm_raid_a_realms_towns(self):
        sim = self.sim.fork(self.sim.year)
        part = next(p for p in sim.parts if p.name == "raids")
        part.towns, part.bands, part.begun, part.raids = {}, {}, {}, []
        before = len(sim.realms.annals.log)
        with mock.patch.multiple(A, CUSTOM=100.0, RAIDER_SHARE=100.0, BAND=1.0):
            part._raid(sim, sim.year)
        records = [r for r in sim.realms.annals.log[before:] if r["kind"] in A.DESCRIBE]
        self.assertTrue(records)
        self.assertIn("raids_began", {r["kind"] for r in records})
        teller = sim.realms.teller()
        for record in records[:20]:
            self.assertEqual(record["figures"]["motive"], "custom")
            self.assertTrue(teller.sentence(record).endswith("."))
        for raid in part.raids:                                           # nobody raids their own town's country
            self.assertFalse(set(raid["rows"]) & set(raid["camps"]))
        c = Conditions.usual(*sim.peoples.pop.shape)
        part.apply(sim, sim.year + 1, c)
        self.assertTrue((c.farm_factor < 1).any())
        self.assertGreater(float(c.species_death.max()), 0)


if __name__ == "__main__":
    unittest.main()
