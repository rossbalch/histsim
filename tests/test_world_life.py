"""Moving climate, characters with bonds and deeds, the order of the metal ages, what wars are about, species' own realms,
and the ensemble table."""

import dataclasses
import tempfile
import unittest
from pathlib import Path

import numpy as np

from histsim import ensemble, scenario
from histsim.bundle import Bundle
from histsim.scenario import ScenarioError
from histsim.sim import characters as C
from histsim.sim import economy as E
from histsim.sim.climate import Climate
from histsim.sim.engine import Simulation

POC = scenario.ROOT / "scenarios" / "poc.toml"


class Setup(unittest.TestCase):
    def test_the_main_scenario_turns_them_on(self):
        sc = scenario.load(POC)
        self.assertTrue(sc.climate["enabled"])
        self.assertTrue(sc.characters["enabled"])
        by = {s["id"]: s for s in sc.species}
        self.assertLess(by["highland"]["found_size"], 1.0)
        self.assertEqual(by["human"]["found_size"], 1.0)

    def test_characters_need_realms(self):
        text = POC.read_text(encoding="utf-8").replace("\r\n", "\n")
        flipped = text.replace("[kingdoms]\nenabled = true", "[kingdoms]\nenabled = false", 1)
        self.assertNotEqual(text, flipped)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.toml"
            path.write_text(flipped, encoding="utf-8")
            with self.assertRaises(ScenarioError):
                scenario.load(path)


class Weather(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenario = scenario.load(POC)
        cls.bundle = Bundle(scenario.ROOT / "worlds" / "poc")
        from histsim.sim.world import World
        cls.world = World(cls.bundle)

    def make(self, amplitude=1.0, seed=1):
        sc = dataclasses.replace(self.scenario, climate={"enabled": True, "amplitude": amplitude})
        return Climate(self.world, sc, seed)

    def test_no_amplitude_changes_nothing(self):
        c = self.make(0.0)
        for y in (1, 700, 2500):
            farm, wild = c.factors(y)
            self.assertTrue(np.allclose(farm, 1.0) and np.allclose(wild, 1.0))

    def test_it_is_a_function_of_the_year_and_seed(self):
        a, b, other = self.make(), self.make(), self.make(seed=2)
        self.assertEqual([a.anomaly(y) for y in range(0, 4000, 37)], [b.anomaly(y) for y in range(0, 4000, 37)])
        self.assertNotEqual([a.anomaly(y) for y in range(0, 4000, 37)], [other.anomaly(y) for y in range(0, 4000, 37)])
        self.assertEqual(a.anomaly(2222), a.anomaly(2222))

    def test_swings_and_spells_are_bounded_and_there_are_spells(self):
        c = self.make()
        d = np.array([c.anomaly(y)[0] for y in range(0, 4000)])
        self.assertLess(abs(d).max(), 5.0)
        self.assertGreater(abs(d).max(), 1.0)
        spells = c.spells(4000)
        self.assertGreaterEqual(len(spells), 3)
        self.assertTrue({s["kind"] for s in spells} <= {"cold", "warm", "dry", "wet"})

    def test_cold_hurts_cold_land_and_helps_hot_land_less(self):
        c = self.make()
        t = self.world.temp_year
        cold_land, hot_land = np.flatnonzero(t < 2), np.flatnonzero(t > 27)
        spells = [s for s in c.spells(4000) if s["kind"] == "cold"]
        if not spells:
            self.skipTest("no cold spell for this seed")
        year = (spells[0]["start"] + spells[0]["end"]) // 2
        farm, _ = c.factors(year)
        self.assertLess(float(farm[cold_land].mean()), 1.0)
        if hot_land.size:
            self.assertGreaterEqual(float(farm[hot_land].mean()), float(farm[cold_land].mean()))


class Lives(unittest.TestCase):
    YEARS = 1900

    @classmethod
    def setUpClass(cls):
        cls.scenario = scenario.load(POC)
        cls.bundle = Bundle(scenario.ROOT / "worlds" / "poc")
        cls.sim = Simulation(cls.scenario, cls.bundle, seed=1)
        cls.sim.run(cls.YEARS)

    def test_people_rise_and_have_deeds(self):
        ch = self.sim.characters
        self.assertIsNotNone(ch)
        self.assertGreater(len(ch.people), 20)
        cards = ch.cards(most=1000)
        self.assertTrue(all(c["deeds"] and c["score"] >= C.CARD_MIN for c in cards))
        self.assertEqual(len(cards), ch.count())

    def test_attributes_and_traits_obey_the_rules(self):
        for c in self.sim.characters.people:
            self.assertEqual(set(c["attrs"]), set(C.ATTRIBUTES))
            self.assertTrue(all(1 <= v <= 10 for v in c["attrs"].values()), c)
            self.assertTrue(1 <= len(c["traits"]) <= 4)
            self.assertEqual(len(set(c["traits"])), len(c["traits"]))
            if c["calling"] != "ruler":
                self.assertTrue(3 <= len(c["traits"]) <= 4, c["traits"])
                self.assertFalse("craven" in c["traits"] and c["attrs"]["might"] >= 9)
                self.assertFalse("idle" in c["traits"] and c["attrs"]["ambition"] >= 8)
                # never two from one line
                for line in C.LINES:
                    self.assertLessEqual(sum(t in line for t in c["traits"]), 1 + (c["traits"].count("vengeful") > 0))

    def test_cards_hold_what_the_design_says(self):
        ch = self.sim.characters
        card = ch.card(ch.cards(most=1)[0]["id"])
        for key in ("name", "epithet", "species", "calling", "home", "born", "attributes", "traits", "deeds", "bonds", "rarity"):
            self.assertIn(key, card)
        self.assertLessEqual(len(card["deeds"]), 4)
        self.assertIn(card["rarity"], ("common", "uncommon", "rare", "epic", "legendary"))
        for b in ch.bonds_of(card["id"]):
            self.assertIn(b["kind"], ("ally", "friend", "rival", "nemesis"))
            self.assertTrue(b["because"])

    def test_the_callings_are_not_all_one(self):
        kinds = {c["calling"] for c in self.sim.characters.people}
        self.assertGreaterEqual(len(kinds), 4, kinds)

    def test_replay_is_identical_with_characters_and_climate(self):
        other = self.sim.fork(1500)
        other.run(self.YEARS - 1500)
        self.assertEqual(other.digest(), self.sim.digest())

    def test_bronze_comes_before_iron_by_the_gap(self):
        e = self.sim.economy
        iron, bronze = e.tix["iron-working"], e.tix["bronze-working"]
        gap = E.GAPS["iron-working"][1]
        ids = self.sim.settlements.living_ids()
        knows = e.known[iron, ids]
        self.assertTrue(e.known[bronze, ids][knows].all() or not knows.any())
        for i in ids[knows].tolist():
            if e.since[iron, i] > 0 and e.since[bronze, i] > 0:
                self.assertGreaterEqual(int(e.since[iron, i] - e.since[bronze, i]), gap)

    def test_what_a_place_covets(self):
        e = self.sim.economy
        ids = self.sim.settlements.living_ids()
        want, good = e.covets(int(ids[0]), int(ids[-1]))
        self.assertTrue(0.0 <= want <= 1.0)
        self.assertTrue(good is None or isinstance(good, str))
        self.assertEqual(e.covets(int(ids[0]), int(ids[0]))[0], 0.0)

    def test_war_reasons_are_known_words(self):
        known = {"stronger", "other species", "other faith", "lost lands", "turmoil", "rich neighbour", "better arms", "feud",
                 "ambition", "forced", "plunder", "hire", "raid", "expansion"}      # (the last four: politics)
        for war in self.sim.realms.war:
            for w in war["why"]:
                self.assertTrue(w in known or w.startswith("covets "), w)


class Table(unittest.TestCase):
    def test_the_table_has_mean_and_spread(self):
        rows = [{"seed": 1, "year": 10, "wars": 10, "first x": 100, "digest": "a"},
                {"seed": 2, "year": 10, "wars": 30, "first x": None, "digest": "b"}]
        text = ensemble.table(rows)
        self.assertIn("seed 1", text)
        self.assertIn("| wars | 10 | 30 | 20 | 10 | 10 | 30 |", text)
        self.assertIn("| first x | 100 | - | 100 | 0 | 100 | 100 |", text)

    def test_gini(self):
        self.assertAlmostEqual(ensemble.gini([1, 1, 1, 1]), 0.0)
        self.assertGreater(ensemble.gini([0, 0, 0, 10]), 0.7)


if __name__ == "__main__":
    unittest.main()
