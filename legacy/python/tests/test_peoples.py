"""Peoples checks, on the made-up fixture world (fast) and briefly on worlds/poc if it is there."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.sim import peoples
from histsim.sim.conditions import Conditions
from histsim.sim.peoples import Peoples
from histsim.sim.world import World
from tests import fixture

SPECIES = {
    "a": 'id="a"\ntemperature_c=[-5,5,25,35]\nrain_mm=[100,300,2000,4000]\nelevation_m=[-100,0,2000,4000]\n'
         'growth=1.0\nlifespan=60\nfounders=2\nsounds="p t k a i u"\n',
    "b": 'id="b"\ntemperature_c=[-10,0,15,25]\nrain_mm=[100,300,1500,3000]\nelevation_m=[0,500,3000,5000]\n'
         'growth=0.7\nlifespan=140\nmovement=0.5\nfounders=1\nsounds="k g m n a o"\n',
    "c": 'id="c"\ntemperature_c=[5,15,27,34]\nrain_mm=[500,1000,3000,6000]\nelevation_m=[-50,0,1200,3000]\n'
         'growth=0.45\nlifespan=300\nfarming=0.5\nfounders=1\nsounds="f s h l m a e i"\nhomeland=[0, 20]\n',
    "d": 'id="d"\ntemperature_c=[-20,-5,10,20]\nrain_mm=[50,200,1200,3000]\nelevation_m=[-100,0,3000,5000]\n'
         'growth=1.3\nlifespan=40\nmovement=1.5\nfarming=0.2\nfounders=3\nsounds="t d n r a u"\n',
}


class PeoplesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)   # memory maps may still be open
        folder = fixture.make(Path(cls.temp.name) / "world")
        cls.world = World(Bundle(folder))
        cls.folder = folder

    @classmethod
    def tearDownClass(cls):
        cls.world = None
        cls.temp.cleanup()

    def setUp(self):
        # The fixture's cells are about 1,000 km across and its land is poor for crops: let farming pay and
        # cross a cell within a few decades, so that it can be seen in a short test.
        patch = mock.patch.multiple(peoples, REALISED_START=0.3, CONTACT_KM_YEAR=100.0)
        patch.start()
        self.addCleanup(patch.stop)

    def scenario(self, species="abc", hearth_rate=1.0, spread_rate=1.0):
        text = (f'[world]\nbundle="{self.folder.as_posix()}"\n[farming]\nhearth_rate={hearth_rate}\n'
                f'spread_rate={spread_rate}\n')
        text += "".join(f"[[species]]\n{SPECIES[k]}" for k in species)
        path = Path(self.temp.name) / "s.toml"
        path.write_text(text, encoding="utf-8")
        return scenario.load(path)

    def start(self, seed=1, **kw):
        p = Peoples(self.world, self.scenario(**kw), seed)
        groups = p.found()
        comm = np.full(p.pop.shape, -1, np.int32)
        for i, (s, rows) in enumerate(groups):        # stand-in for Tongues.found: one community per group
            comm[s, rows] = i
        return p, groups, comm

    def advance(self, p, comm, first, last):
        for year in range(first, last + 1):
            p.step(year, comm)

    def assert_sound(self, p, comm):
        self.assertTrue(np.isfinite(p.pop).all())
        self.assertTrue((p.pop >= 0).all())
        np.testing.assert_array_equal(comm >= 0, p.pop > 0)
        self.assertTrue(((p.farming >= 0) & (p.farming <= 1)).all())
        self.assertTrue((p.farming[p.pop == 0] == 0).all())
        self.assertTrue((p.tech[p.pop == 0] == 0).all())

    def test_founding(self):
        p, groups, comm = self.start()
        self.assertEqual([s for s, _ in groups], [0, 0, 1, 2])
        for s, rows in groups:
            people = p.pop[s, rows].sum()
            self.assertTrue(peoples.FOUNDERS_MIN - 1e-6 <= people <= peoples.FOUNDERS_MAX + 1e-6)
            self.assertTrue((p.hab[s, rows] > 0).all())
        home = groups[3][1]                                   # species c's first group starts at its homeland
        self.assertLess(abs(self.world.lat[home]).min(), 15)
        self.assertLess(abs(self.world.lon[home] - 20).min(), 15)
        self.assertEqual(int((p.pop > 0).sum()), sum(len(r) for _, r in groups))

    def test_comm_invariant_and_inheritance(self):
        p, groups, comm = self.start(hearth_rate=1e7)
        for year in range(1, 301):
            before = comm.copy()
            p.step(year, comm)
            self.assert_sound(p, comm)
            new = np.argwhere((before < 0) & (comm >= 0))
            for s, row in new:                                # a new cell takes a neighbour's community
                near = self.world.edge_dst[self.world.edge_src == row]
                self.assertIn(comm[s, row], set(before[s, near].tolist()))
        self.assertGreater(int((p.pop > 0).sum()), sum(len(r) for _, r in groups))

    def test_migration_conserves_people(self):
        p, groups, comm = self.start(hearth_rate=1e7)
        self.advance(p, comm, 1, 400)                             # spread out and take up farming first
        self.assertGreater(p.farming.max(), 0)
        with mock.patch.object(peoples, "EXTINCT_POP", 0.0), mock.patch.object(peoples, "ADOPT_RATE", 0.0):
            p.growth = np.zeros_like(p.growth)
            p.spread_rate = 0.0
            p.hearth_rate = 0.0
            for year in range(401, 461):
                total = p.pop.sum(1)
                farmers = (p.pop * p.farming).sum(1)
                p.step(year, comm)
                np.testing.assert_allclose(p.pop.sum(1), total, rtol=1e-11)
                np.testing.assert_allclose((p.pop * p.farming).sum(1), farmers, rtol=1e-5)
                self.assert_sound(p, comm)

    def test_deterministic_and_seeded(self):
        runs = []
        for seed in (7, 7, 8):
            p, _, comm = self.start(seed=seed, hearth_rate=1e7)
            self.advance(p, comm, 1, 250)
            runs.append((p.state(), comm))
        a, b, c = runs
        for key in ("pop", "farming", "tech", "farmed_since"):
            np.testing.assert_array_equal(a[0][key], b[0][key])
        np.testing.assert_array_equal(a[1], b[1])
        self.assertEqual(a[0]["hearths"], b[0]["hearths"])
        self.assertFalse(np.array_equal(a[0]["pop"], c[0]["pop"]))

    def test_resume(self):
        p, _, comm = self.start(hearth_rate=1e7)
        self.advance(p, comm, 1, 123)                             # not a multiple of TECH_EVERY on purpose
        saved, saved_comm = p.state(), comm.copy()
        self.advance(p, comm, 124, 300)
        q = Peoples(self.world, self.scenario(hearth_rate=1e7), 1)
        q.load(saved)
        comm2 = saved_comm.copy()
        self.advance(q, comm2, 124, 300)
        for key in ("pop", "farming", "tech", "farmed_since"):
            np.testing.assert_array_equal(p.state()[key], q.state()[key])
        np.testing.assert_array_equal(comm, comm2)
        self.assertEqual(p.hearths, q.hearths)
        saved["pop"][:] = -1                                  # state() is a copy
        self.assertTrue((p.pop >= 0).all())

    def test_farming_arises_and_spreads(self):
        p, _, comm = self.start(hearth_rate=1e7)
        self.advance(p, comm, 1, 400)
        self.assertGreater(len(p.hearths), 0)
        for h in p.hearths:
            self.assertEqual(set(h), {"year", "row", "species"})
            self.assertGreaterEqual(p.farmed_since[h["row"]], 0)
        self.assertGreater(int((p.farmed_since >= 0).sum()), len(p.hearths))
        cap = p.capacity()
        self.assertEqual(cap.shape, p.pop.shape)
        self.assertTrue((cap >= 0).all() and np.isfinite(cap).all())

    def test_no_hearths_stays_foraging(self):
        p, _, comm = self.start(hearth_rate=0.0)
        self.advance(p, comm, 1, 300)
        self.assertEqual(p.hearths, [])
        self.assertEqual(float(p.farming.max()), 0.0)
        self.assertTrue((p.farmed_since == -1).all())
        self.assertEqual(int(p.tech.max()), 0)
        self.assert_sound(p, comm)
        self.assertGreater(p.pop.sum(), 0)

    def test_one_and_four_species(self):
        for species in ("a", "abcd"):
            with self.subTest(species=species):
                p, groups, comm = self.start(species=species, hearth_rate=1e7)
                self.assertEqual(p.pop.shape[0], len(species))
                self.advance(p, comm, 1, 150)
                self.assert_sound(p, comm)
                self.assertTrue((p.pop.sum(1) > 0).all())

    def test_spread_rate_sets_the_pace(self):
        """Same gatherers, one farming group put in by hand: the faster the spread_rate, the more cells farm."""
        reached = {}
        for rate in (0.0, 0.5, 2.0):
            p, _, comm = self.start(species="a", hearth_rate=0.0, spread_rate=rate)
            self.advance(p, comm, 1, 400)
            row = int(np.argmax(p.pop[0]))
            p.farming[0, row] = 0.5
            self.advance(p, comm, 401, 500)
            reached[rate] = int((p.farmed_since >= 0).sum())
            held = p.pop * p.farming
            self.assertFalse(((held > 0) & (held < peoples.FARMER_FLOOR)).any())   # no fractions of a farmer
        self.assertLess(reached[0.0], reached[0.5])
        self.assertLess(reached[0.5], reached[2.0])

    def warm(self, years=400, **kw):
        p, groups, comm = self.start(**kw)
        self.advance(p, comm, 1, years)
        return p, comm

    def test_usual_conditions_change_nothing(self):
        a, ca = self.warm(hearth_rate=1e7)
        b, cb = self.warm(hearth_rate=1e7)
        usual = Conditions.usual(a.S, a.L)
        for year in range(401, 501):
            a.step(year, ca)
            b.step(year, cb, usual)
        for key in ("pop", "farming", "tech", "farmed_since"):
            np.testing.assert_array_equal(a.state()[key], b.state()[key])
        np.testing.assert_array_equal(ca, cb)
        self.assertEqual(set(a.state()), set(b.state()))
        np.testing.assert_array_equal(usual.farm_factor, 1.0)               # not changed
        self.assertEqual(float(b.last_killed.sum()), 0.0)
        self.assertEqual(float(b.last_starved.sum()), 0.0)

    def test_death_kills_and_keeps_invariants(self):
        p, comm = self.warm(hearth_rate=1e7)
        c = Conditions.usual(p.S, p.L)
        east = self.world.lon > 0
        c.death[east] = 0.5
        c.death[self.world.lon > 40] = 1.0
        given = {k: getattr(c, k).copy() for k in ("farm_factor", "wild_factor", "species_factor", "death")}
        before = p.pop.copy()
        p.step(401, comm, c)
        for key, value in given.items():                                    # not changed
            np.testing.assert_array_equal(getattr(c, key), value)
        np.testing.assert_allclose(p.last_killed, before * c.death[None, :])
        self.assertTrue((p.pop[:, self.world.lon > 40] == 0).all())
        self.assertTrue((comm[:, self.world.lon > 40] == -1).all())
        self.assertLess(p.pop[:, east].sum(), 0.7 * before[:, east].sum())
        self.assert_sound(p, comm)
        self.advance(p, comm, 402, 420)
        self.assert_sound(p, comm)

    def test_bad_harvests_shrink_then_recover(self):
        p, comm = self.warm(years=600, hearth_rate=1e7)
        region = self.world.lon < 0
        start = p.pop[:, region].sum()
        c = Conditions.usual(p.S, p.L)
        c.farm_factor[region] = 0.3
        c.wild_factor[region] = 0.3
        p.step(601, comm, c)
        first = p.pop[:, region].sum()
        self.assertGreater(first, 0.7 * start)                              # not all at once
        self.assertGreater(p.last_starved[:, region].sum(), 0)
        for year in range(602, 631):
            p.step(year, comm, c)
            self.assert_sound(p, comm)
        low = p.pop[:, region].sum()
        self.assertLess(low, 0.6 * start)
        self.advance(p, comm, 631, 1000)
        self.assertGreater(p.pop[:, region].sum(), 0.9 * start)

    def test_standing_support_is_part_of_a_usual_year(self):
        """Support that is always there (magic) feeds more people, and a hard year is measured from it."""
        p, comm = self.warm(years=600, hearth_rate=0.0)
        blessed = Peoples(self.world, self.scenario(hearth_rate=0.0), 1)
        blessed.load(p.state())
        other = comm.copy()
        c = Conditions.usual(p.S, p.L)
        c.standing = np.full((p.S, p.L), 1.3)
        for year in range(601, 901):
            p.step(year, comm)
            blessed.step(year, other, c)
        self.assertGreater(blessed.pop.sum(), 1.15 * p.pop.sum())
        self.assertEqual(float(blessed.last_starved.sum()), 0.0)
        c.farm_factor[:] = 0.5
        c.wild_factor[:] = 0.5
        blessed.step(901, other, c)
        self.assertGreater(float(blessed.last_starved.sum()), 0.0)

    def test_famine_strikes_below_capacity(self):
        """A sharp cut kills people who live well below what the land usually supports; a mild one hardly does;
        plenty kills nobody; last_starved counts deaths, not missing births."""
        p, comm = self.warm(years=60, hearth_rate=0.0)          # still spreading: far below support
        share = p.pop / np.maximum(p.capacity(), 1e-9)
        self.assertLess(float(np.median(share[p.pop > 0])), 0.6)
        runs = {}
        for factor in (1.0, 0.9, 0.3, 2.0):
            q = Peoples(self.world, self.scenario(hearth_rate=0.0), 1)
            q.load(p.state())
            cq = comm.copy()
            c = Conditions.usual(q.S, q.L)
            c.farm_factor[:] = factor
            c.wild_factor[:] = factor
            start, starved, unborn = q.pop.sum(), 0.0, 0.0
            for year in range(61, 70):
                q.step(year, cq, c)
                self.assert_sound(q, cq)
                starved += q.last_starved.sum()
                unborn += q.last_unborn.sum()
                self.assertTrue((q.last_starved >= 0).all() and (q.last_unborn >= 0).all())
            runs[factor] = (q.pop.sum() / start, starved / start, unborn)
        usual, mild, sharp, rich = runs[1.0], runs[0.9], runs[0.3], runs[2.0]
        self.assertEqual(usual[1], 0.0)
        self.assertLess(mild[1], 0.03)                           # a 10% cut: under 3% dead in 9 years
        self.assertGreater(sharp[1], 0.3)                        # a 70% cut: over 30% dead in 9 years
        self.assertLess(sharp[0], 0.7)
        self.assertEqual(rich[1], 0.0)                           # plenty: no deaths, and no fewer people
        self.assertGreaterEqual(rich[0], usual[0])
        self.assertLessEqual(sharp[1], 1.0)                      # deaths cannot exceed who was there

    def test_resume_with_conditions(self):
        p, comm = self.warm(hearth_rate=1e7)
        c = Conditions.usual(p.S, p.L)
        c.wild_factor[:] = 0.5
        c.death[:5] = 0.2
        saved, saved_comm = p.state(), comm.copy()
        self.advance(p, comm, 401, 403)
        for year in range(404, 420):
            p.step(year, comm, c)
        q = Peoples(self.world, self.scenario(hearth_rate=1e7), 1)
        q.load(saved)
        comm2 = saved_comm.copy()
        self.advance(q, comm2, 401, 403)
        for year in range(404, 420):
            q.step(year, comm2, c)
        for key in ("pop", "farming", "tech", "farmed_since"):
            np.testing.assert_array_equal(p.state()[key], q.state()[key])
        np.testing.assert_array_equal(comm, comm2)

    def test_soil_wears_and_rests(self):
        p, groups, comm = self.start(species="a")
        L = p.L
        p.fragile = np.full(L, 1.0)
        p.farmed_since[:] = 0
        p.farming[:] = 1.0
        full = (p.hab * p.best[p.tech.astype(np.intp), np.arange(L)[None, :]]).max(0) * p._ripe(100)
        p.pop[0] = full                                  # farmed to the full: wears
        for year in range(5, 2005, 5):
            p._wear(year)
        worn = p.soil[full > 0]
        self.assertTrue((worn < 1).all())
        self.assertTrue((worn >= 1 - peoples.SOIL_DEPTH - 1e-9).all())
        saved = p.state()["soil"].copy()
        p.pop[:] = 0.0                                   # left empty: recovers
        for year in range(2005, 3005, 5):
            p._wear(year)
        self.assertTrue((p.soil[full > 0] > worn).all())
        q = Peoples(self.world, self.scenario(species="a"), 1)
        q.load({**p.state(), "soil": saved})
        np.testing.assert_array_equal(q.soil, saved)

    def test_types(self):
        p, _, comm = self.start()
        p.step(1, comm)
        self.assertEqual(p.pop.dtype, np.float64)
        self.assertEqual(p.farming.dtype, np.float32)
        self.assertEqual(p.tech.dtype, np.uint8)
        self.assertEqual(p.farmed_since.dtype, np.int32)
        self.assertEqual(p.farmed_since.shape, (self.world.size,))


POC = scenario.ROOT / "scenarios" / "poc.toml"


@unittest.skipUnless((scenario.ROOT / "worlds" / "poc" / "manifest.json").is_file(), "worlds/poc not exported")
class PocTests(unittest.TestCase):
    def test_short_run_on_poc(self):
        s = scenario.load(POC)
        p = Peoples(World(Bundle(s.bundle)), s, 1)
        groups = p.found()
        self.assertEqual(len(groups), sum(x["founders"] for x in s.species))
        comm = np.full(p.pop.shape, -1, np.int32)
        for i, (sp, rows) in enumerate(groups):
            comm[sp, rows] = i
        start = p.pop.sum()
        for year in range(1, 101):
            p.step(year, comm)
        np.testing.assert_array_equal(comm >= 0, p.pop > 0)
        self.assertGreater(p.pop.sum(), start)


if __name__ == "__main__":
    unittest.main()
