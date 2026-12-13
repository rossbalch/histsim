"""The choice of fantasy species, what people look like, and the portraits drawn from it."""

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
from histsim.sim.looks import INDEX, N, Looks, favoured, northern

from . import fixture

POC = scenario.ROOT / "scenarios" / "poc.toml"


class Choice(unittest.TestCase):
    def test_all_keeps_every_species(self):
        whole = scenario.load(POC)
        self.assertEqual([s["id"] for s in whole.species], [s["id"] for s in whole.every])
        self.assertEqual(whole.left_out, ())

    def test_humans_only_keeps_the_world_as_widely_peopled(self):
        whole = scenario.load(POC)
        alone = scenario.choose(whole, "none")
        self.assertFalse(any(s["fantasy"] for s in alone.species))
        self.assertEqual(sum(s["founders"] for s in alone.species), sum(s["founders"] for s in whole.species))
        heir = alone.species[0]
        self.assertEqual(len(heir["foundations"]), heir["founders"])
        self.assertEqual(scenario.choose(alone, "all").species, whole.species)

    def test_one_species_and_mistakes(self):
        whole = scenario.load(POC)
        some = scenario.choose(whole, ["forest"])
        self.assertEqual(some.left_out, ("highland",))
        for wrong in (["nobody"], "some", 3):
            with self.assertRaises(scenario.ScenarioError):
                scenario.choose(whole, wrong)


class Climate(unittest.TestCase):
    class Flat:
        lat = np.array([0.0, 30.0, 55.0, -55.0])
        rain_year = np.full(4, 700.0)
        elevation_m = np.zeros(4)
        temp_year = np.array([27.0, 18.0, 4.0, 4.0])
        size = 4
        coast = np.zeros(4, bool)

    def test_deeper_skin_is_favoured_under_stronger_sun(self):
        skin = favoured(self.Flat)[INDEX["skin"]]
        self.assertGreater(skin[0], skin[1])
        self.assertGreater(skin[1], skin[2])
        self.assertAlmostEqual(skin[2], skin[3])

    def test_what_climate_says_nothing_about_is_left_alone(self):
        out = favoured(self.Flat)
        for name in ("red", "fold", "lips", "face", "bridge", "line_skin", "line_hair"):
            self.assertTrue((out[INDEX[name]] == 0.5).all(), name)

    def test_fair_colouring_belongs_to_cool_northern_country(self):
        weak, country = northern(self.Flat)
        self.assertEqual((weak[0], country[0], country[1]), (0.0, 0.0, 0.0))
        self.assertGreater(country[2], 0.5)
        self.assertTrue((favoured(self.Flat)[INDEX["fair"], :2] == 0.5).all())

    def test_latitude_counts_where_the_weather_is_alike(self):
        class Alike(self.Flat):
            lat = np.array([5.0, 30.0, 42.0, -60.0])
            temp_year = np.full(4, 9.0)
        out = favoured(Alike)
        skin, country = out[INDEX["skin"]], northern(Alike)[1]
        self.assertTrue((np.diff(skin) < 0).all(), skin)
        self.assertEqual((country[0], country[1]), (0.0, 0.0))
        self.assertGreater(country[3], country[2])
        for name in ("fair", "eyes"):
            self.assertGreater(out[INDEX[name], 3], out[INDEX[name], 2], name)

    def test_dry_northern_land_gets_some_of_what_moist_land_gets(self):
        class Dry(self.Flat):
            rain_year = np.array([700.0, 700.0, 700.0, 150.0])
        country = northern(Dry)[1]
        self.assertTrue(0 < country[3] < country[2], country)

    def test_pale_skin_spreads_in_weak_sun_faster_among_farmers(self):
        looks = Looks(self.Flat_with_edges(), scenario.load(POC), 1)
        deep = np.zeros((looks.S, N, 4), np.float32) + 0.85
        out = []
        for farming in (0.0, 1.0):
            looks.avg, looks.known = deep.copy(), np.ones((looks.S, 4), bool)
            looks.avg[:, INDEX["line_skin"]] = looks.avg[:, INDEX["line_hair"]] = 0.5
            for year in range(25, 126, 25):
                looks._mix(year, 0, np.array([1000.0] * 4), np.full(4, farming))
            out.append(looks.avg[0][INDEX["skin"]].copy())
        self.assertLess(out[1][2], out[0][2])
        self.assertLess(out[1][2], 0.4)
        self.assertGreater(out[1][0], 0.75)                       # the tropics stay deep

    def test_coastal_hunters_and_deep_lineages_stay_deeper(self):
        def settle(coast, lean):
            world = self.Flat_with_edges()
            world.coast = np.full(4, coast)
            looks = Looks(world, scenario.load(POC), 1)
            looks.avg, looks.known = np.zeros((looks.S, N, 4), np.float32) + 0.85, np.ones((looks.S, 4), bool)
            looks.avg[:, INDEX["line_skin"]], looks.avg[:, INDEX["line_hair"]] = lean, 0.5
            for year in range(25, 1501, 25):
                looks._mix(year, 0, np.full(4, 1000.0), np.zeros(4))
            return float(looks.avg[0][INDEX["skin"], 2])
        inland = settle(False, 0.5)
        self.assertGreater(settle(True, 0.5), inland + 0.15)
        self.assertGreater(settle(False, 0.9), settle(False, 0.1) + 0.2)

    def Flat_with_edges(self):
        world = self.Flat()
        world.edge_sea = np.zeros(0, bool)
        world.edge_src = world.edge_dst = np.zeros(0, np.int64)
        return world


class Run(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.bundle = Bundle(fixture.make(Path(cls.temp.name) / "world"))
        cls.sim = Simulation(scenario.load(POC), cls.bundle)
        cls.sim.run(400)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.temp.cleanup()
        except PermissionError:      # (the world's files are still mapped on Windows)
            pass

    def test_looks_go_where_people_are(self):
        looks, pop = self.sim.looks, self.sim.peoples.pop
        self.assertTrue((looks.avg >= 0).all() and (looks.avg <= 1).all())
        for s in range(looks.S):
            self.assertGreater(looks.known[s, pop[s] > 0].mean() if (pop[s] > 0).any() else 1.0, 0.99)

    def test_a_history_repeats_and_its_looks_with_it(self):
        again = Simulation(scenario.load(POC), self.bundle)
        again.run(400)
        self.assertEqual(again.digest(), self.sim.digest())
        np.testing.assert_array_equal(again.looks.avg, self.sim.looks.avg)

    def test_looks_never_touch_the_history(self):
        still = Simulation(replace(scenario.load(POC), looks_pace=0.0), self.bundle)
        still.run(400)
        self.assertEqual(still.digest(), self.sim.digest())
        self.assertFalse(np.array_equal(still.looks.avg, self.sim.looks.avg))

    def test_people_of_one_place_differ_and_stay_themselves(self):
        looks = self.sim.looks
        s, row = 0, int(np.argmax(self.sim.peoples.pop[0]))
        some = np.stack([looks.person(s, row, k) for k in range(200)])
        self.assertEqual(some.shape, (200, N))
        seen = [i for name, i in INDEX.items() if not name.startswith("line_")]
        self.assertTrue((some.std(0)[seen] > 0.04).all())
        np.testing.assert_array_equal(some[7], looks.person(s, row, 7))

    def test_a_run_without_fantasy_species(self):
        alone = Simulation(scenario.choose(scenario.load(POC), "none"), self.bundle)
        alone.run(100)
        self.assertEqual(len(alone.looks.avg), len(alone.scenario.species))
        self.assertGreater(alone.peoples.pop.sum(), 0)

    def test_the_sheet_of_faces_is_made_and_changes_nothing(self):
        before = self.sim.digest()
        page = sheet(self.sim, 4)
        self.assertGreater(page.count("<figure>"), 3)
        self.assertEqual(page, sheet(self.sim, 4))
        self.assertEqual(self.sim.digest(), before)


class Portraits(unittest.TestCase):
    def test_every_kind_of_person_draws_as_sound_svg(self):
        gen = np.random.default_rng(1)
        for n in range(400):
            body = scenario.BODIES[n % len(scenario.BODIES)]
            svg = draw(gen.uniform(0, 1, N) if n > 1 else np.full(N, float(n)), key=n, body=body, sex="fm"[n % 2],
                       age=float(gen.uniform(0.05, 1.0)), temp=float(gen.uniform(-15, 32)),
                       rain=float(gen.uniform(0, 3000)), culture=n % 7, scars=n % 3)
            self.assertNotIn("nan", svg)
            self.assertEqual(ET.fromstring(svg).tag, "{http://www.w3.org/2000/svg}svg")

    def test_the_same_person_draws_the_same_face(self):
        f = np.full(N, 0.4)
        self.assertEqual(draw(f, key=5), draw(f, key=5))
        self.assertNotEqual(draw(f, key=5), draw(f, key=6))


if __name__ == "__main__":
    unittest.main()
