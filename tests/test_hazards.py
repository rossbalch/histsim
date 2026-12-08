"""Hazards: earthquakes, eruptions, great floods, rivers that move, and a sea level that follows the climate."""

import dataclasses
import json
import unittest

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.sim import hazards as H
from histsim.sim.conditions import Conditions
from histsim.sim.engine import Simulation
from histsim.sim.world import World

POC = scenario.ROOT / "scenarios" / "poc.toml"


def poc_with(**changes):
    return dataclasses.replace(scenario.load(POC), **changes)


class Fake:
    """Just enough of a Simulation for Hazards.apply: people everywhere, no climate."""
    def __init__(self, world, people=100.0):
        self.world = world
        self.climate = None
        self.peoples = type("P", (), {"pop": np.full((1, world.size), people)})()


def usual(world):
    return Conditions.usual(1, world.size)


class Decisions(unittest.TestCase):
    """The keyed draws alone (no run): each kind happens, inside its bounds."""

    @classmethod
    def setUpClass(cls):
        cls.world = World(Bundle(scenario.ROOT / "worlds" / "poc"))

    def hazards(self, **table):
        return H.Hazards(self.world, poc_with(hazards={"enabled": True, **table}), 1)

    def count(self, h, years):
        sim, out = Fake(self.world), {k: 0 for k in H.KINDS}
        for y in years:
            h.apply(sim, y, usual(self.world))
            for ev in h._pending:
                out[ev["kind"]] += 1
        return out

    def test_rates_stay_within_bounds_over_500_years(self):
        n = self.count(self.hazards(), range(1, 501))
        self.assertTrue(4 <= n["earthquake"] <= 40, n)
        self.assertTrue(1 <= n["eruption"] <= 25, n)
        self.assertTrue(4 <= n["flood"] <= 45, n)
        self.assertTrue(n["river_moved"] <= 20, n)
        total = n["earthquake"] + n["eruption"] + n["flood"] + n["river_moved"]
        self.assertTrue(15 <= total <= 100, n)                      # a handful a century

    def test_each_kind_happens_and_kills_where_it_strikes(self):
        h = self.hazards(rate=10.0)
        sim = Fake(self.world)
        seen = {}
        for y in range(1, 400):
            c = usual(self.world)
            h.apply(sim, y, c)
            for ev in h._pending:
                seen.setdefault(ev["kind"], (ev, c))
            if len(seen) == 4:
                break
        self.assertEqual(set(seen), {"earthquake", "eruption", "flood", "river_moved"})
        for kind, (ev, c) in seen.items():
            self.assertGreater(float(c.death[ev["_rows"]].max()), 0.0, kind)
            self.assertGreater(ev["killed"], 0, kind)
            json.dumps({k: v for k, v in ev.items() if not k.startswith("_")})
        quake = seen["earthquake"][0]
        self.assertTrue(H.QUAKE_MIN <= quake["magnitude"] <= H.QUAKE_MAX)
        self.assertTrue(self.world.volcano[seen["eruption"][0]["row"]] > 0.05)
        self.assertGreaterEqual(self.world.river_q[seen["flood"][0]["row"]], H.FLOOD_Q)

    def test_magnitudes_are_rare_large(self):
        h = self.hazards(rate=10.0, eruptions=False, floods=False, rivers=False)
        m = []
        sim = Fake(self.world)
        for y in range(1, 3000):
            h.apply(sim, y, usual(self.world))
            m += [e["magnitude"] for e in h._pending]
        m = np.array(m)
        self.assertGreater(m.size, 300)
        self.assertGreater((m < 7).mean(), 0.8)
        self.assertLess((m >= 8).mean(), 0.05)

    def test_a_great_eruption_cools_the_world(self):
        """Round 6: VEI 5 and more cools every row for as long as its ash lies (events.py's eruptions are off)."""
        class Ev:
            @staticmethod
            def harvest(dt):
                return np.clip(1 + 0.06 * dt, 0, 1)
        sim = Fake(self.world)
        sim.events = Ev()
        h = self.hazards()
        h.ash = [[0, 6, 10]]
        c = usual(self.world)
        h._ash(11, c, sim)
        self.assertLess(float(c.farm_factor.max()), 1.0)                     # everywhere, if a little
        far = c.farm_factor.argmax()
        self.assertGreater(float(c.farm_factor[far]), 0.9)
        h.ash = [[0, 4, 10]]
        c = usual(self.world)
        h._ash(10, c, sim)
        self.assertEqual(float(c.farm_factor.max()), 1.0)                    # a small one only round its vent
        from histsim.sim.events import Events
        from histsim.sim.magic import Magic
        sc = poc_with(hazards={"enabled": True})
        ev = Events(self.world, sc, 1, None)
        self.assertEqual((ev.rate["eruption"], ev.rate["tsunami"]), (0.0, 0.0))
        ev = Events(self.world, poc_with(hazards={"enabled": False}), 1, None)
        self.assertGreater(ev.rate["eruption"], 0.0)

    def test_switches_and_keys(self):
        h = self.hazards(quakes=False, eruptions=False, floods=False, rivers=False)
        self.assertEqual(sum(self.count(h, range(1, 300)).values()), 0)
        for bad in ({"quake": True}, {"rate": -1}, {"floods": 1}, {"sea_per_degree": "x"}):
            with self.assertRaises(scenario.ScenarioError):
                H.check({"enabled": True, **bad})
        self.assertEqual(H.check({"enabled": True})["rate"], 1.0)

    def test_sentences(self):
        teller = type("T", (), {"town": lambda self, i: "Ur"})()
        figures = {"earthquake": {"magnitude": 8.1, "killed": 1234, "settlements_destroyed": 2, "near": 0},
                   "eruption": {"vei": 6, "killed": 10}, "flood": {"size": 3.2, "river_m3s": 9000, "killed": 500},
                   "river_moved": {"after_flood": True, "near": 0},
                   "sea_rose": {"metres": 9.0, "km2": 12000, "settlements_destroyed": 1}, "sea_fell": {"metres": -6.0, "km2": 300}}
        for kind in H.KINDS:
            text = H.DESCRIBE[kind]({"kind": kind, "figures": figures[kind]}, teller)
            self.assertIsInstance(text, str)
        self.assertIn("Ur", H.DESCRIBE["earthquake"]({"kind": "earthquake", "figures": figures["earthquake"]}, teller))


class OnARun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = Bundle(scenario.ROOT / "worlds" / "poc")
        cls.on = poc_with(hazards={"enabled": True, "rate": 10.0})

    def test_off_is_neutral(self):
        a = Simulation(scenario.load(POC), self.bundle, seed=1)
        b = Simulation(poc_with(hazards={"enabled": False, "rate": 10.0}), self.bundle, seed=1)
        a.run(30)
        b.run(30)
        self.assertEqual(a.digest(), b.digest())
        self.assertFalse(any(p.name == "hazards" for p in b.parts))

    def test_on_is_deterministic_and_a_fork_replays_equal(self):
        a = Simulation(self.on, self.bundle, seed=1)
        a.run(60)
        h = next(p for p in a.parts if p.name == "hazards")
        self.assertGreater(sum(h.counts.values()), 0)
        kinds = {r["kind"] for r in a.realms.annals.log}
        self.assertTrue(kinds & set(H.KINDS))
        b = Simulation(self.on, self.bundle, seed=1)
        b.run(60)
        self.assertEqual(a.digest(), b.digest())
        fork = a.fork(40)
        fork.run(20)
        self.assertEqual(fork.digest(), a.digest())
        self.assertEqual(fork.land, a.land)
        self.assertIn("recent", a.frame()["part_hazards"])
        other = Simulation(self.on, self.bundle, seed=2)
        other.run(60)
        self.assertNotEqual(other.digest(), a.digest())

    def test_a_river_moves_and_its_flow_with_it(self):
        sim = Simulation(self.on, self.bundle, seed=1)
        sim.run(1)
        h = next(p for p in sim.parts if p.name == "hazards")
        w = sim.world
        row = next(int(r) for r in h.movable if h._new_bed(int(r)) is not None)
        new, old = h._new_bed(row), int(w.down[row])
        q = float(w.river_q[row])
        h._pending = []
        h._river(2, row, sim.peoples.pop.sum(0), usual(w))
        h.step(sim, 2)
        self.assertEqual(sim.land["shape"]["river"], [[row, new]])
        now = sim.world
        self.assertEqual(int(now.down[row]), new)
        self.assertAlmostEqual(float(now.river_q[new]), float(w.river_q[new]) + q, delta=1.0)
        self.assertLess(float(now.river_q[old]), float(w.river_q[old]))
        e = np.flatnonzero((now.edge_src == row) & (now.edge_dst == new))
        self.assertTrue(e.size and now.edge_travel[e[0]] < w.edge_travel[np.flatnonzero((w.edge_src == row) & (w.edge_dst == new))[0]])
        self.assertEqual(h.log[-1]["kind"], "river_moved")

    def test_a_rising_sea_drowns_low_coast(self):
        sim = Simulation(poc_with(hazards={"enabled": True, "rate": 0.0, "sea_per_degree": 60.0}), self.bundle, seed=1)
        sim.run(1)
        h = next(p for p in sim.parts if p.name == "hazards")

        class Warm:
            def anomaly(self, y):
                return (0.0 if y == 0 else 2.0, 0.0)

            def reland(self, world):
                pass
        sim.climate = Warm()
        for y in (25, 50, 75, 100, 125, 150):
            h._sea(sim, y)
        self.assertGreater(sim.land["shape"]["sea_m"], 20.0)
        drowned = np.flatnonzero(sim.world.drowned)
        self.assertTrue(drowned.size)
        self.assertEqual(float(sim.peoples.pop[:, drowned].sum()), 0.0)
        self.assertTrue((sim.world.base.elevation_m[drowned] < 200).all())
        rose = [r for r in sim.realms.annals.log if r["kind"] == "sea_rose"]
        self.assertTrue(rose and rose[-1]["figures"]["rows"] >= 0)

        class Cold:
            def anomaly(self, y):
                return (0.0 if y == 0 else -2.0, 0.0)

            def reland(self, world):
                pass
        sim.climate = Cold()
        for y in range(175, 1500, 25):
            h._sea(sim, y)
        self.assertLess(sim.land["shape"]["sea_m"], 0.0)
        self.assertFalse(sim.world.drowned.any())                           # (the sea gave them back)
        self.assertTrue(any(r["kind"] == "sea_fell" for r in sim.realms.annals.log))


if __name__ == "__main__":
    unittest.main()
