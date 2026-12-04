"""Settlements and trade checks, on the made-up fixture world (fast)."""

import json
import pickle
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.sim import settlements, trade
from histsim.sim.peoples import Peoples
from histsim.sim.settlements import Settlements
from histsim.sim.tongues import Tongues
from histsim.sim.trade import Trade
from histsim.sim.world import World
from tests import fixture


class StubTongues:
    """place_name as Tongues gives it, without the languages."""

    def __init__(self, missing=()):
        self.missing = set(missing)

    def place_name(self, species, row):
        if row in self.missing:
            return None
        return {"name": f"Place{row}s{species}", "meaning": "hill", "given": 0, "language": "Testish",
                "original": f"Place{row}"}


def people(world, year, density=5.0, species=2):
    """A made-up population that changes smoothly with the year: farmers everywhere, denser in the middle rows."""
    rows = np.arange(world.size)
    wave = 1.0 + 0.5 * np.sin(year / 40.0 + rows * 0.7)
    total = density * world.area_km2 * wave
    pop = np.zeros((species, world.size))
    pop[0] = 0.7 * total
    pop[1] = 0.3 * total * (rows % 3 == 0)
    return SimpleNamespace(pop=pop, farming=np.ones((species, world.size), np.float32))


class TradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.folder = fixture.make(Path(cls.temp.name) / "world")
        cls.world = World(Bundle(cls.folder))

    @classmethod
    def tearDownClass(cls):
        cls.world = None
        cls.temp.cleanup()

    def setUp(self):
        # The fixture's cells are about 1,000 km across: let hinterlands reach over several of them.
        patch = mock.patch.multiple(trade, REACH=4000.0, FLOW_KM=3000.0)
        patch.start()
        self.addCleanup(patch.stop)

    def run_years(self, years, start=1, st=None, tr=None, tongues=None, comm=None):
        w = self.world
        st = st or Settlements(w, None, 3)
        tr = tr or Trade(w, None, 3)
        tongues = tongues or StubTongues()
        for y in range(start, start + years):
            p = people(w, y)
            st.step(y, p, comm, tongues)
            tr.step(y, st, p)
        return st, tr

    def neighbours_of(self, row):
        w = self.world
        return set(w.edge_dst[w.edge_start[row]:w.edge_start[row + 1]].tolist())

    # ── settlements ──
    def test_founded_spaced_named_and_serialisable(self):
        st, _ = self.run_years(20)
        living = st.living()
        self.assertGreater(len(living), 5)
        rows = [p["row"] for p in living]
        self.assertEqual(len(rows), len(set(rows)))
        for r in rows:                                   # never two places on neighbouring rows
            self.assertFalse(self.neighbours_of(r) & set(rows) - {r})
        for p in living:
            self.assertTrue(p["name"].startswith(f"Place{p['row']}"))
            self.assertIsNone(p["abandoned"])
            self.assertGreaterEqual(p["size"], 0)
            self.assertIn(p["species"], (0, 1))
        json.dumps(st.items)
        json.dumps(living)
        frame = st.frame()
        self.assertEqual(frame["id"].dtype, np.int32)
        self.assertEqual(len(frame["name"]), frame["row"].size)
        self.assertTrue(np.array_equal(frame["row"], [p["row"] for p in living]))

    def test_sizes_follow_people_and_no_people_no_places(self):
        w = self.world
        st = Settlements(w, None, 3)
        empty = SimpleNamespace(pop=np.zeros((2, w.size)), farming=np.zeros((2, w.size), np.float32))
        st.step(5, empty, None, StubTongues())
        self.assertEqual(st.living(), [])
        dense = Settlements(w, None, 3)
        sparse = Settlements(w, None, 3)
        dense.step(5, people(w, 5, density=20.0), None, StubTongues())
        sparse.step(5, people(w, 5, density=5.0), None, StubTongues())
        self.assertGreater(dense.size.sum(), sparse.size.sum())

    def test_gatherers_found_few_places(self):
        w = self.world
        farmers, gatherers = Settlements(w, None, 3), Settlements(w, None, 3)
        p = people(w, 5)
        farmers.step(5, p, None, StubTongues())
        gatherers.step(5, SimpleNamespace(pop=p.pop, farming=np.zeros_like(p.farming)), None, StubTongues())
        self.assertLess(len(gatherers.living()), len(farmers.living()))

    def test_abandoned_keeps_name_and_is_resettled(self):
        w = self.world
        st, tr = self.run_years(20)
        victim = st.living()[0]
        name, row = victim["name"], victim["row"]
        gone = np.array(sorted(self.neighbours_of(row) | {row}))
        for y in range(21, 121):
            p = people(w, y)
            p.pop[:, gone] = 0.0
            st.step(y, p, None, StubTongues())
            tr.step(y, st, p)
        ruin = st.items[victim["id"]]
        self.assertIsNotNone(ruin["abandoned"])
        self.assertEqual(ruin["name"], name)
        self.assertNotIn(victim["id"], [p["id"] for p in st.living()])
        for k in range(tr.a.size):                      # no route to a ruin
            self.assertNotIn(victim["id"], (int(tr.a[k]), int(tr.b[k])))
        count = len(st.items)
        self.run_years(30, start=121, st=st, tr=tr)
        again = st.items[victim["id"]]
        self.assertIsNone(again["abandoned"])
        self.assertIsNotNone(again["resettled"])
        self.assertEqual(again["name"], name)
        self.assertEqual(st.at(row), victim["id"])
        self.assertLessEqual(len(st.items), count + 2)

    def test_unnamed_place_named_later(self):
        w = self.world
        st = Settlements(w, None, 3)
        st.step(5, people(w, 5), None, StubTongues(missing=range(w.size)))
        self.assertTrue(st.living())
        self.assertTrue(all(p["name"] is None for p in st.living()))
        st.step(10, people(w, 10), None, StubTongues())
        self.assertTrue(all(p["name"] for p in st.living()))
        self.assertTrue(all(p["named"] == 10 for p in st.living()))

    def test_nearest_and_at(self):
        st, tr = self.run_years(20)
        for p in st.living():
            self.assertEqual(st.at(p["row"]), p["id"])
            self.assertEqual(st.nearest(p["row"]), p["id"])
            self.assertEqual(tr.nearest(p["row"]), p["id"])
        free = next(r for r in range(self.world.size) if st.at(r) is None)
        self.assertIsNotNone(st.nearest(free))
        self.assertIsNone(st.nearest(free, max_km=1.0))

    # ── trade ──
    def test_routes_follow_the_land(self):
        st, tr = self.run_years(20)
        routes = tr.routes()
        self.assertTrue(routes)
        json.dumps(routes)
        row = {p["id"]: p["row"] for p in st.living()}
        for r in routes:
            self.assertLess(r["a"], r["b"])
            self.assertEqual(r["path"][0], row[r["a"]])
            self.assertEqual(r["path"][-1], row[r["b"]])
            for x, y in zip(r["path"][:-1], r["path"][1:]):
                self.assertIn(y, self.neighbours_of(x))
            self.assertTrue(0 < r["flow"] < 1)
            self.assertGreater(r["cost"], 0)
            self.assertFalse(r["sea"])                  # the fixture has one landmass
        pairs = {(r["a"], r["b"]) for r in routes}
        self.assertEqual(len(pairs), len(routes))
        for p in st.living():                            # neighbours are symmetric and match the routes
            for other, flow in tr.neighbours(p["id"]):
                self.assertIn((p["id"], flow), tr.neighbours(other))
                self.assertIn((min(other, p["id"]), max(other, p["id"])), pairs)
        self.assertEqual(sum(tr.components()), len({r["a"] for r in routes} | {r["b"] for r in routes}))
        frame = tr.frame()
        self.assertEqual(frame["path_start"].size, frame["a"].size + 1)
        self.assertEqual(int(frame["path_start"][-1]), frame["path"].size)
        self.assertEqual(frame["flow"].dtype, np.float32)

    def test_trade_raises_sizes(self):
        w = self.world
        with_trade, _ = self.run_years(60)
        alone = Settlements(w, None, 3)
        for y in range(1, 61):
            alone.step(y, people(w, y), None, StubTongues())
        self.assertGreater(with_trade.size.sum(), alone.size.sum())
        self.assertTrue((with_trade.trade > 0).any())
        self.assertFalse(alone.trade.any())

    def test_contacts(self):
        st, tr = self.run_years(20)
        w = self.world
        comm = np.full((2, w.size), -1, np.int32)
        rows = st.rows_of(st.living_ids())
        comm[0, rows] = np.arange(rows.size)             # every place its own community
        contacts = tr.contacts(comm)
        self.assertTrue(contacts)
        self.assertEqual(contacts, sorted(contacts))
        strength = {(f, t): s for f, t, s in contacts}
        for f, t, s in contacts:
            self.assertTrue(0 < s <= 1)
            self.assertIn((t, f), strength)
        for k in range(tr.a.size):                       # stronger from the larger to the smaller
            a, b = int(tr.a[k]), int(tr.b[k])
            ca, cb = int(comm[0, tr.row_a[k]]), int(comm[0, tr.row_b[k]])
            big, small = (ca, cb) if tr.size_a[k] >= tr.size_b[k] else (cb, ca)
            self.assertGreaterEqual(strength[(big, small)], strength[(small, big)])
        same = np.zeros((2, w.size), np.int32)          # one community everywhere: nothing to borrow
        self.assertEqual(tr.contacts(same), [])
        self.assertEqual(Trade(w, None, 3).contacts(comm), [])

    # ── replay ──
    def test_deterministic_and_resumes_exactly(self):
        st1, tr1 = self.run_years(120)
        st2, tr2 = self.run_years(60)
        saved = pickle.loads(pickle.dumps((st2.state(), tr2.state())))
        st3, tr3 = Settlements(self.world, None, 3), Trade(self.world, None, 3)
        st3.load(saved[0])
        tr3.load(saved[1])
        self.run_years(60, start=61, st=st2, tr=tr2)
        self.run_years(60, start=61, st=st3, tr=tr3)
        for st, tr in ((st2, tr2), (st3, tr3)):
            self.assertEqual(json.dumps(st.items), json.dumps(st1.items))
            self.assertEqual(json.dumps(tr.routes()), json.dumps(tr1.routes()))
            self.assertTrue(np.array_equal(st.size, st1.size))
            self.assertTrue(np.array_equal(tr.territory, tr1.territory))
        other = Settlements(self.world, None, 4)
        for y in range(1, 121):
            other.step(y, people(self.world, y), None, StubTongues())
        self.assertNotEqual(other.size.tolist(), st1.size.tolist())   # another seed, other fortunes

    def test_with_real_tongues(self):
        """Names come from the real Tongues.place_name."""
        text = (f'[world]\nbundle="{self.folder.as_posix()}"\n[[species]]\nid="a"\ntemperature_c=[-20,0,30,40]\n'
                f'rain_mm=[0,100,3000,5000]\nelevation_m=[-500,0,3000,5000]\nfounders=1\nsounds="p t k m n s a i u"\n')
        path = Path(self.temp.name) / "s.toml"
        path.write_text(text, encoding="utf-8")
        sc = scenario.load(path)
        w = self.world
        peoples, tongues = Peoples(w, sc, 1), Tongues(w, sc, 1)
        comm = np.full((1, w.size), -1, np.int32)
        tongues.found(peoples.found(), comm)
        land = np.flatnonzero(comm[0] >= 0)
        tongues.step(1, peoples.pop, comm)
        st = Settlements(w, sc, 1)
        p = SimpleNamespace(pop=np.where(comm >= 0, 5.0 * w.area_km2, 0.0), farming=np.ones((1, w.size), np.float32))
        st.step(5, p, comm, tongues)
        self.assertTrue(st.living())
        for place in st.living():
            self.assertIn(place["row"], land)
            self.assertEqual(place["name"], tongues.place_name(0, place["row"])["name"])
            self.assertIsInstance(place["language"], str)


if __name__ == "__main__":
    unittest.main()
