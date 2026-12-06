"""Mining and life under the mountains, and the skin hues of fantasy peoples."""

import tempfile
import unittest
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.export_faces import sheet
from histsim.portraits import draw
from histsim.sim.engine import Simulation
from histsim.sim.looks import N

from . import fixture

POC = scenario.ROOT / "scenarios" / "poc.toml"
YEARS = 700


def settings(enabled=True, rate=15.0, **species):
    whole = scenario.load(POC)
    kinds = [{**s, **species} for s in whole.species]
    return replace(whole, mining={"enabled": enabled, "rate": rate}, species=kinds, every=tuple(kinds))


class Hues(unittest.TestCase):
    def test_fantasy_species_may_have_hues_and_humans_none(self):
        kinds = {s["id"]: s for s in scenario.load(POC).species}
        self.assertEqual(kinds["human"]["hues"], [])
        self.assertEqual(set(kinds["highland"]["hues"]), set(scenario.HUES))

    def test_a_hued_face_is_a_sound_drawing_and_differs(self):
        features = np.full(N, 0.4)
        plain = draw(features, key=3)
        for name in scenario.HUES:
            tinted = draw(features, key=3, hue=(name, 0.9), lamp=True)
            ET.fromstring(tinted)
            self.assertNotEqual(tinted, plain)


class Under(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        folder = fixture.make(Path(cls.temp.name) / "world")
        shape = (1, 36 * 18)
        np.full(shape, 0.8, "f4").tofile(folder / "resource.bin")         # copper everywhere
        cls.bundle = Bundle(folder)
        cls.sim = Simulation(settings(delving=1.0, hue_chance=1.0, hues=["blue"]), cls.bundle)
        cls.sim.run(YEARS)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.temp.cleanup()
        except PermissionError:      # (the world's files are still mapped on Windows)
            pass

    def test_deposits_are_worked_run_down_and_lived_beneath(self):
        m = self.sim.mining
        self.assertTrue(m.knows.any())
        self.assertLess(m.left.min(), 1.0)
        self.assertTrue((m.left >= 0).all() and (m.under >= 0).all() and (m.under <= 1).all())
        self.assertGreater(m.under.max(), 0.2)
        self.assertFalse(m.under[:, m.rock == 0].any())
        self.assertTrue(m.holds)
        self.assertTrue(any(e["kind"] == "hold" for e in m.log))

    def test_halls_add_support(self):
        peoples, m = self.sim.peoples, self.sim.mining
        s, row = np.unravel_index(int(np.argmax(m.under)), m.under.shape)
        self.assertGreater(peoples.forage_k[s, row], peoples.forage_land[s, row])

    def test_a_history_repeats_and_a_fork_of_it_too(self):
        again = self.sim.fork(YEARS - 130)
        again.run(130)
        self.assertEqual(again.digest(), self.sim.digest())
        self.assertEqual(again.mining.log, self.sim.mining.log)
        np.testing.assert_array_equal(again.looks.hue, self.sim.looks.hue)

    def test_a_bad_year_bites_less_below(self):
        m = self.sim.mining
        conditions = type("C", (), {})()
        size, kinds = self.sim.world.size, len(self.sim.species)
        conditions.farm_factor, conditions.wild_factor = np.full(size, 0.5), np.full(size, 0.5)
        conditions.species_factor = np.ones((kinds, size))
        m.shelter(conditions)
        self.assertTrue((conditions.species_factor[m.under > 0] > 1).all())
        self.assertTrue((conditions.species_factor[m.under == 0] == 1).all())
        self.assertTrue((conditions.species_factor * 0.5 <= 1).all())

    def test_crowded_halls_found_towns(self):
        s, p = self.sim.settlements, self.sim.peoples
        crowd = (p.pop * p.below).sum(0)
        target, _ = s._targets(p)
        big = crowd * 0.3 >= 300
        if big.any():
            self.assertTrue((target[big] >= 300).all())

    def test_halls_open_cheaper_ways_beneath_rock(self):
        m, w = self.sim.mining, self.sim.world
        way = m.tunnels()
        self.assertEqual(way.shape, w.edge_src.shape)
        self.assertTrue(m.open.any())
        self.assertTrue((m.open[w.edge_src[way]] & m.open[w.edge_dst[way]]).all())
        self.assertFalse(way[w.edge_sea].any())

    def test_hues_travel_with_people(self):
        looks = self.sim.looks
        s = int(np.argmax(looks.hue.sum(axis=(1, 2))))
        row = int(np.argmax(looks.hue[s].sum(0) * (self.sim.peoples.pop[s] > 0)))
        hue = looks.hue_of(s, row, 1)
        self.assertEqual(hue[0], "blue")
        self.assertEqual(hue, looks.hue_of(s, row, 1))
        self.assertGreater((looks.hue[s].sum(0) > 0.05).sum(), 5)

    def test_the_sheet_shows_the_halls(self):
        before = self.sim.digest()
        self.assertIn("Under the mountains", sheet(self.sim, 2))
        self.assertEqual(self.sim.digest(), before)

    def test_mining_that_never_happens_changes_nobody(self):
        without = Simulation(settings(enabled=False), self.bundle)
        idle = Simulation(settings(rate=0.0), self.bundle)
        without.run(300)
        idle.run(300)
        self.assertIsNone(without.mining)
        np.testing.assert_array_equal(without.peoples.pop, idle.peoples.pop)
        np.testing.assert_array_equal(without.comm, idle.comm)


if __name__ == "__main__":
    unittest.main()
