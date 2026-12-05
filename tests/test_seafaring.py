"""Seafaring: stages learned in the run, lanes over open sea, voyages, and nothing changed when it is off."""

import dataclasses
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.sim import seafaring as SF
from histsim.sim.engine import Runner, Simulation
from histsim.sim.trade import Trade
from histsim.sim.world import World
from tests import fixture

POC = scenario.ROOT / "scenarios" / "poc.toml"


def with_sea(base, enabled=True, rate=1.0):
    return dataclasses.replace(base, seafaring={"enabled": enabled, "rate": rate})


class SeafaringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.islands = fixture.make(Path(cls.temp.name) / "islands", width=72, height=36, islands=True)
        cls.plain = fixture.make(Path(cls.temp.name) / "plain")
        cls.scenario = scenario.load(POC)
        cls.world = World(Bundle(cls.islands))

    @classmethod
    def tearDownClass(cls):
        try:
            cls.temp.cleanup()
        except PermissionError:
            pass

    def shores(self):
        w = self.world
        shore = w.shores()
        main = shore[np.argmax(np.bincount(shore, w.area_km2, minlength=w.size))]
        return shore, main

    def test_lanes_join_the_islands_over_open_sea(self):
        lanes = self.world.lanes()
        shore, main = self.shores()
        h = lanes["harbour"]
        ends = {(int(shore[h[a]]), int(shore[h[b]]), int(st)) for a, b, st in zip(lanes["a"], lanes["b"], lanes["stage"])}
        islands = sorted(set(shore.tolist()) - {int(main)})
        self.assertEqual(len(islands), 2)
        near_one = [i for i in islands if (min(main, i), max(main, i), 2) in ends]
        self.assertEqual(len(near_one), 1, ends)                  # sailing ships reach one island ...
        far_one = [i for i in islands if i not in near_one][0]
        stages = {st for a, b, st in ends if far_one in (a, b)}
        self.assertEqual(stages, {3})                             # ... only ocean-going ships the other
        self.assertTrue((lanes["km"] <= 2500).all() and (lanes["km"] > 280).all())
        self.assertTrue(np.array_equal(lanes["stage"] == 2, lanes["km"] <= 900))
        self.assertFalse(self.world.edge_sea.any())               # no sea hops: the islands are out of reach

    def test_off_changes_nothing(self):
        """Building the lanes and the edge needs (lazily) leaves a run without seafaring as it was."""
        sc = with_sea(self.scenario, False)
        digests = []
        for build in (False, True):
            world = World(Bundle(self.plain))
            if build:
                world.lanes(), world.sea_need
            sim = Simulation(sc, Bundle(self.plain), 3, world)
            self.assertIsNone(sim.seafaring)
            sim.run(120)
            digests.append(sim.digest())
        self.assertEqual(digests[0], digests[1])

    def started(self, seed=1, rate=1.0, years=150):
        sim = Simulation(with_sea(self.scenario, True, rate), Bundle(self.islands), seed, self.world)
        sim.run(years)
        return sim

    def settle(self, sim, rows, share=0.8):
        """Put species 0 on these rows (the fixture's coasts fill slowly), speaking one of its tongues."""
        p = sim.peoples
        speech = int(sim.comm[0, np.flatnonzero(sim.comm[0] >= 0)[0]])
        p.pop[0, rows] = np.maximum(p.pop[0, rows], share * p.forage_k[0, rows])
        sim.comm[0, rows] = np.where(sim.comm[0, rows] >= 0, sim.comm[0, rows], speech)

    def island_people(self, sim):
        shore, main = self.shores()
        return sim.peoples.pop[:, shore != main].sum()

    def test_islands_need_ships_and_voyages_keep_people(self):
        sim = self.started()
        sea = sim.seafaring
        shore, main = self.shores()
        east = (shore == main) & self.world.coast & (self.world.lon > 60)
        self.settle(sim, east)
        self.assertEqual(self.island_people(sim), 0.0)
        before = self.island_people(sim)
        # no ships: no voyages, whatever the crowding
        for year in range(sim.year + 1, sim.year + 60):
            sea._voyages(year, sim.peoples, sim.comm)
        self.assertEqual(self.island_people(sim), before)
        self.assertEqual(sea.voyages, 0)
        # ships known along the east coast: parties sail, and people are moved, never made
        sea.level[:, east] = 3
        total = sim.peoples.pop.sum()
        for year in range(sim.year + 1, sim.year + 400):
            sea._voyages(year, sim.peoples, sim.comm)
            if self.island_people(sim) > 0 and len({x["shore"] for x in sea.landfalls}) == 2:
                break
        self.assertGreater(sea.voyages, 0)
        self.assertAlmostEqual(sim.peoples.pop.sum(), total, delta=total * 1e-12)
        self.assertEqual({x["shore"] for x in sea.landfalls}, set(shore.tolist()) - {int(main)})
        landed = (sim.peoples.pop > 0) & (shore != main)[None, :]
        self.assertTrue((sim.comm[landed] >= 0).all())            # they brought their tongue ...
        self.assertTrue((sea.level[landed] >= 2).all())           # ... and their ships
        for x in sea.landfalls:
            self.assertIn(x["stage"], (2, 3))

    def test_sailing_ships_reach_only_the_near_island(self):
        sim = self.started()
        sea = sim.seafaring
        shore, main = self.shores()
        coast = (shore == main) & self.world.coast
        self.settle(sim, coast)
        sea.level[:, coast] = 2
        for year in range(sim.year + 1, sim.year + 400):
            sea._voyages(year, sim.peoples, sim.comm)
        reached = {x["shore"] for x in sea.landfalls}
        self.assertEqual(len(reached), 1)
        self.assertTrue(all(x["stage"] == 2 for x in sea.landfalls))

    def test_trade_lanes_need_ships(self):
        w = self.world
        row = lambda lat, lon: int(np.argmin((w.lat - lat) ** 2 + (w.lon - lon) ** 2))
        home, near, south, far = row(42.5, 77.5), row(42.5, 87.5), row(-7.5, 77.5), row(-7.5, 97.5)
        rows = [home, near, south, far]

        class Ports:
            def __init__(self):
                self.row, self.species, self.abandoned = rows, [0] * 4, [-1] * 4
                self.size = np.full(4, 5000.0)

            def living_ids(self):
                return np.arange(4)

            def rows_of(self, ids):
                return np.array(self.row)[ids]

            def set_trade(self, ids, flow, market=None):
                self.flow = flow

        pop = np.zeros((len(self.scenario.species), w.size))
        pop[0, rows] = 5000.0
        peoples = SimpleNamespace(pop=pop)
        sea = SF.Seafaring(w, with_sea(self.scenario), 1)
        found = {}
        for stage in (1, 2, 3):
            sea.level[0, [home, south]] = stage
            trade = Trade(w, None, 1)
            trade.seafaring = sea
            trade.step(10, Ports(), peoples)
            found[stage] = {(int(r["a"]), int(r["b"])): int(k) for r, k in zip(trade.routes(), trade.lane)}
            self.assertTrue(all(r["sea"] for r in trade.routes()))
        self.assertEqual(found[1], {})                            # boats: no open sea
        self.assertEqual(found[2], {(0, 1): 2})                   # sailing ships: the near island
        self.assertEqual(found[3], {(0, 1): 2, (2, 3): 3})        # ocean-going ships: the far one too

    def test_lanes_are_drawn_over_the_water(self):
        """A trade lane's drawn way runs through ocean cells, as far as sea_km says; a voyage lane's great circle
        stays over water. Asking changes nothing in a run."""
        w = World(Bundle(self.islands))
        b = w.bundle
        row = lambda lat, lon: int(np.argmin((w.lat - lat) ** 2 + (w.lon - lon) ** 2))
        home, near = row(42.5, 77.5), row(42.5, 87.5)
        sim = Simulation(with_sea(self.scenario), Bundle(self.islands), 1, w)
        sim.run(30)
        digest = sim.digest()
        terrain = np.asarray(b["terrain"])
        offsets, index = np.asarray(b["neighbor_offsets"]), np.asarray(b["neighbor_index"])
        beside = lambda c: set(index[offsets[c]:offsets[c + 1]].tolist())
        land = b.land_row.astype(np.int64)
        xyz = np.asarray(b["xyz"], np.float64)
        rows, far = w.sea_km(home)
        farthest = int(rows[np.argmax(far)])
        for to in (near, farthest):
            cells = w.sea_path(home, to)
            self.assertGreaterEqual(cells.size, 1)
            self.assertTrue((terrain[cells] == 0).all())
            for c, d in zip(cells[:-1], cells[1:]):
                self.assertIn(int(d), beside(int(c)))             # one unbroken way, cell to cell
            self.assertIn(home, {int(land[c]) for c in beside(int(cells[0]))})
            self.assertIn(to, {int(land[c]) for c in beside(int(cells[-1]))})
            ends = np.vstack([w.xyz[home], xyz[cells], w.xyz[to]])
            km = 6371.0 * np.arccos(np.clip(np.einsum("ij,ij->i", ends[:-1], ends[1:]), -1, 1)).sum()
            self.assertAlmostEqual(km, float(far[np.searchsorted(rows, to)]), delta=1e-6)
            self.assertIs(w.sea_path(home, to), cells)            # remembered
        self.assertGreater(w.sea_path(home, farthest).size, 2)
        cells = w.sea_path(home, near)
        points = Runner._by_sea(sim, home, near)
        self.assertEqual(len(points), cells.size + 2)
        self.assertEqual(points[0], [round(float(w.lat[home]), 2), round(float(w.lon[home]), 2)])
        # voyage lanes: the great circle between the harbours, over water but near its ends
        lanes = w.lanes()
        water = np.asarray(b["raster_water"])
        height, width = water.shape
        end_km = float(np.median(w.edge_km[~w.edge_sea]))         # as World._over_water: not counted by the harbours
        for a, c, km in zip(lanes["harbour"][lanes["a"]], lanes["harbour"][lanes["b"]], lanes["km"]):
            lat, lon = w.great_circle(a, c)
            self.assertGreater(lat.size, 10)
            self.assertAlmostEqual(lat[0], w.lat[a], places=4)
            self.assertAlmostEqual(lon[-1], w.lon[c], places=4)
            y = np.clip(((90 - lat) / 180 * height).astype(int), 0, height - 1)
            x = np.clip(((lon + 180) / 360 * width).astype(int), 0, width - 1)
            along = np.linspace(0, km, lat.size)
            middle = (along > end_km) & (along < km - end_km)
            self.assertLessEqual((water[y, x] == 0)[middle].sum(), 0.1 * max(middle.sum(), 1))
        self.assertEqual(sim.digest(), digest)
        sim.run(30)
        again = Simulation(with_sea(self.scenario), Bundle(self.islands), 1, World(Bundle(self.islands)))
        again.run(60)
        self.assertEqual(again.digest(), sim.digest())            # a run that drew lanes goes on as one that did not

    def test_resumed_and_forked_equal_straight(self):
        sc = with_sea(self.scenario, True, 50.0)
        straight = Simulation(sc, Bundle(self.islands), 2, self.world)
        straight.run(300)
        fork = straight.fork(260)
        fork.run(40)
        self.assertEqual(fork.digest(), straight.digest())
        self.assertIsNotNone(straight.seafaring)
        self.assertTrue(np.array_equal(fork.seafaring.level, straight.seafaring.level))

    def test_invented_in_different_places_by_seed(self):
        firsts = []
        for seed in (1, 2, 3):
            sim = self.started(seed, years=50)
            sea = sim.seafaring
            self.settle(sim, self.world.coast, 0.5)
            sea.rate = 100.0
            for year in range(sim.year + SF.EVERY, sim.year + 2000, SF.EVERY):
                sea._invent(year, sim.peoples, sim.settlements)
                if sea.log:
                    break
            log = sea.log
            self.assertTrue(log, "nothing invented at a high rate")
            self.assertTrue(all(x["how"] in ("invented", "learned") for x in log))
            self.assertTrue(all(set(x) == {"year", "species", "stage", "row", "how", "first"} for x in log))
            firsts.append((log[0]["year"], log[0]["row"]))
            self.assertTrue(self.world.coast[[x["row"] for x in log if x["how"] == "invented"]].all())
        self.assertGreater(len(set(firsts)), 1)

    def test_knowledge_goes_with_settlers_and_dies_with_them(self):
        sim = self.started(years=40)
        sea, pop = sim.seafaring, sim.peoples.pop
        lived = pop > 0
        sea.level[lived] = 1
        sim.run(60)
        lived_now = sim.peoples.pop > 0
        self.assertTrue((sea.level[~lived_now] == 0).all())
        newly = lived_now & ~lived
        self.assertTrue(newly.any())
        self.assertTrue((sea.level[newly] >= 1).all())

    def test_frame_layer_and_question(self):
        sim = self.started(years=60)
        frame = sim.frame()
        level = frame["sea"]["level"]
        self.assertEqual(level.dtype, np.int8)
        self.assertTrue(np.array_equal(level >= 0, sim.peoples.pop.sum(0) > 0))
        self.assertIn("seafaring", frame["summary"])
        runner = Runner(with_sea(self.scenario), Bundle(self.islands))
        try:
            with runner.lock:
                runner._add(sim, "test", None, 0)
            layer = runner.layer("sea", None)
            cells = self.world.cells
            self.assertTrue(np.array_equal(np.isnan(layer[cells]), level < 0))
            answer = runner.seafaring(None)
            self.assertTrue(answer["enabled"])
            self.assertEqual(answer["stages"], list(SF.STAGES))
            self.assertIn("lanes", answer)
        finally:
            runner.close()


if __name__ == "__main__":
    unittest.main()
