"""The land side: optional bundle fields and their proxies, deposits behind technology, and slow land change."""

import dataclasses
import json
import unittest
from pathlib import Path

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.sim import commodities as K
from histsim.sim import landchange as LC
from histsim.sim.engine import Simulation
from histsim.sim.world import World

POC = scenario.ROOT / "scenarios" / "poc.toml"
FOURTH = scenario.ROOT / "worlds" / "fourth"
ON = {"enabled": True, "every": 20, "rate": 1.0, "glaciers": True, "deltas": True, "coasts": True}


class Still:
    """A climate whose anomaly is the same every year (for the ice)."""
    def __init__(self, degrees):
        self.degrees = degrees

    def anomaly(self, year):
        return (self.degrees, 0.0)


def poc_with(**changes):
    return dataclasses.replace(scenario.load(POC), **changes)


class Fields(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = Bundle(scenario.ROOT / "worlds" / "poc")

    def test_an_old_bundle_without_the_new_arrays_loads_and_gets_proxies(self):
        b = self.bundle
        for key in ("gem", "stone", "resource_reach", "wild_food", "river_end", "coast", "rock_age_myr"):
            self.assertNotIn(key, b)
        self.assertEqual(b.check(), [])
        w = World(b)
        self.assertEqual(w.wild_source, "proxy")
        self.assertTrue((w.wild_food >= 0).all() and (w.wild_food[~w.ice] > 0).any())
        self.assertTrue(set(np.unique(w.river_end)) <= {0, 1, 2})
        f = K.fields(b)
        self.assertEqual(f["land_side"], "proxy")
        for name in ("Stone: Granite and gneiss", "Gem: Garnet", "Reach: Coal (outcrop)", "Reach: Bitumen"):
            self.assertIn(name, f["resource_names"])
        self.assertEqual(f["resource"].shape[0], len(f["resource_names"]))
        self.assertIsNone(f["cover_km"])
        self.assertEqual(set(np.unique(K.depth_class(f))), {0, 1, 2})

    @unittest.skipUnless(FOURTH.is_dir(), "worlds/fourth is not exported here")
    def test_a_new_bundle_carries_orogens_own_maps(self):
        b = Bundle(FOURTH)
        self.assertEqual(b.check(), [])
        for key, legend in (("gem", "gem"), ("stone", "stone"), ("resource_reach", "resource_reach")):
            self.assertEqual(b[key].shape[0], len(b.manifest["legends"][legend]))
        self.assertGreater(float(b["stone"].max()), 0.5)
        f = K.fields(b)
        self.assertEqual(f["land_side"], "bundle")
        self.assertIsNotNone(f["cover_km"])
        w = World(b)
        self.assertEqual(w.wild_source, "bundle")
        self.assertGreater(float(w.wild_food.max()), 0.1)
        self.assertTrue(((w.river_end == 1) & (w.river_q_open > 0)).any())


class Ladder(unittest.TestCase):
    def test_surface_fuel_is_early_deep_coal_and_oil_are_late(self):
        by = K.BY_ID
        for early in ("peat", "outcrop_coal", "bitumen", "firewood"):
            self.assertTrue(K.available(by[early], []), early)
        self.assertFalse(K.available(by["coal"], ["delving"]))
        self.assertFalse(K.available(by["coal"], []))
        self.assertTrue(K.available(by["coal"], list(K.tech_needed(by["coal"]))))
        self.assertEqual(K.tech_of(by["coal"]), "deep-mining")
        self.assertEqual(K.tech_of(by["oil"]), "drilling")
        self.assertLess(K.age_of(by["outcrop_coal"]), K.age_of(by["coal"]))
        self.assertLess(K.age_of(by["coal"]), K.age_of(by["oil"]))
        self.assertIn("delving", K.TECH_BY_ID["deep-mining"].requires)

    def test_stone_waits_for_the_quarry_and_gems_for_the_pick(self):
        by = K.BY_ID
        for good in ("granite", "sandstone", "limestone", "basalt", "marble", "garnet", "opal"):
            self.assertFalse(K.available(by[good], []), good)
            self.assertTrue(K.available(by[good], ["quarrying"]), good)
        self.assertEqual(K.tech_of(by["gemstone"]), "delving")
        from histsim.sim import industry
        self.assertIn("cutstone", industry.BY_ID)
        self.assertEqual(industry.BY_ID["cutstone"].tech, "masonry")
        self.assertIn("outcrop_coal", industry.FUELS)

    def test_a_good_reads_the_bundles_row_where_it_has_one(self):
        b = Bundle(scenario.ROOT / "worlds" / "poc")
        f = K.fields(b)
        s = K.suitability(K.BY_ID["granite"], f)
        rock = np.isin(f["rock"], [f["rock_names"].index(r) for r in ("Granite", "Gneiss", "Shield granite-gneiss")])
        self.assertTrue(((s >= 0.5) == rock).all())          # the proxy is the old rock rule


class Ice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = World(Bundle(scenario.ROOT / "worlds" / "poc"))
        cls.lc = LC.LandChange(cls.world, poc_with(landchange=ON), 1, None)

    def run_years(self, lag, years=range(50, 1000, 50)):
        shape = None
        for y in years:
            shape, _ = self.lc.advance(y, shape, None, lag=lag)
        return shape

    def test_no_anomaly_no_change(self):
        self.assertEqual(self.run_years(0.0)["ice"], [])          # (deltas and coasts change with time, not with the climate)

    def test_cold_brings_ice_and_warmth_takes_it(self):
        base = int(self.world.ice.sum())
        cold = self.lc.ice_now(self.run_years(-2.0))
        warm = self.lc.ice_now(self.run_years(2.0))
        self.assertGreater(int(cold.sum()), base + 100)
        self.assertLess(int(warm.sum()), base - 50)
        # (new ice has snow, and stands beside ice or high)
        came = np.flatnonzero(cold & ~self.world.ice)
        self.assertTrue(self.lc.snowy[came].all())

    def test_the_ice_moves_one_ring_at_a_time(self):
        a, _ = self.lc.advance(50, None, None, lag=-2.0)
        b, _ = self.lc.advance(100, a, None, lag=-2.0)
        self.assertGreater(len(b["ice"]), len(a["ice"]))

    def test_the_lagged_anomaly_follows_the_climate_slowly(self):
        lc = LC.LandChange(self.world, poc_with(landchange=ON), 1, Still(-2.0))
        self.assertAlmostEqual(lc.lagged(2000), -2.0, places=6)
        steps = {"a": 0}

        class Swing:
            def anomaly(self, y):
                return (-2.0 if y > 1000 else 0.0, 0.0)
        lc.climate = Swing()
        self.assertGreater(lc.lagged(1010), -0.5)             # a decade after the cold begins
        self.assertLess(lc.lagged(1300), -1.5)                # three centuries on

    def test_a_derived_world_has_the_ice_in_its_arrays(self):
        shape = self.run_years(-2.0, range(50, 400, 50))
        w = self.world.changed([], [], shape)
        self.assertIsNot(w, self.world)
        self.assertIs(self.world.changed([], [], shape), w)    # shared, and the base untouched
        came = np.flatnonzero(w.ice & ~self.world.ice)
        self.assertTrue(came.size)
        self.assertEqual(float(w.capacity[:, came].max()), 0.0)
        self.assertEqual(float(w.river_q[came].max()), 0.0)
        self.assertGreater(float(self.world.capacity[:, came].max()), 0.0)
        gone = np.flatnonzero(self.world.ice & ~self.world.changed([], [], self.run_years(3.0)).ice)
        self.assertTrue(gone.size)
        free = self.world.changed([], [], self.run_years(3.0))
        self.assertGreater(float(free.capacity[:, gone].max()), 0.0)     # (thawed ground can feed someone)
        self.assertIs(self.world.changed([], [], None), self.world)


class DeltasAndCoasts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = World(Bundle(scenario.ROOT / "worlds" / "poc"))
        cls.lc = LC.LandChange(cls.world, poc_with(landchange=ON), 1, None)

    def test_only_big_river_mouths_are_deltas(self):
        w = self.world
        rows = self.lc.delta_rows
        self.assertTrue(0 < rows.size < 40)
        self.assertTrue((w.river_end[rows] == 1).all())
        self.assertTrue((w.river_q_open[rows] >= LC.DELTA_Q).all())
        self.assertTrue(w.coast[rows].all())
        small = np.flatnonzero((w.river_end == 1) & (w.river_q_open < LC.DELTA_Q))
        self.assertGreater(small.size, 100)
        shape = None
        for y in range(100, 2100, 100):
            shape, _ = self.lc.advance(y, shape, None, lag=0.0)
        grown = {r for r, _ in shape["delta"]}
        self.assertTrue(grown and grown <= set(rows.tolist()))
        for r, ratio in shape["delta"]:
            self.assertGreater(ratio, 1.0)
            self.assertLessEqual(ratio * w.area_km2[r], w.cell_km2[r] * LC.DELTA_FULL + 1e-6)
            self.assertLessEqual(ratio, LC.DELTA_MAX + 1e-9)

    def test_the_grown_delta_feeds_more_and_a_worn_coast_less(self):
        shape = None
        for y in range(100, 1100, 100):
            shape, records = self.lc.advance(y, shape, None, lag=0.0)
        self.assertTrue(shape["delta"] and shape["coast"])
        w = self.world.changed([], [], shape)
        r, ratio = shape["delta"][0]
        self.assertAlmostEqual(float(w.area_km2[r] / self.world.area_km2[r]), ratio, places=3)
        self.assertGreater(float(w.capacity[:, r].max()), float(self.world.capacity[:, r].max()))
        r, ratio = shape["coast"][0]
        self.assertLess(ratio, 1.0)
        self.assertGreaterEqual(ratio, LC.COAST_FLOOR - 1e-9)
        self.assertLess(float(w.area_km2[r]), float(self.world.area_km2[r]))
        self.assertFalse(w.drowned.any())                     # (a coast wears, it is not drowned)

    def test_records_and_sentences(self):
        shape, records = self.lc.advance(80, None, None, lag=0.0)
        kinds = {k for k, _ in records}
        self.assertTrue({"delta_grown", "coast_lost"} <= kinds)
        for kind, figures in records:
            self.assertIn(kind, LC.LANDCHANGE_KINDS)
            self.assertIsInstance(LC.text({"kind": kind, "figures": figures}), str)
            json.dumps(figures)
        self.assertTrue(LC.text({"kind": "glacier_advance", "figures": {"km2": 12345, "lat": 71.0}}).count("12,345"))


class OnARun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = Bundle(scenario.ROOT / "worlds" / "poc")
        base = scenario.load(POC)
        cls.cold = dataclasses.replace(base, landchange=ON, climate={"enabled": True, "amplitude": 3.0})

    def test_off_is_neutral(self):
        base = scenario.load(POC)
        off = dataclasses.replace(base, landchange={**ON, "enabled": False})
        a, b = Simulation(base, self.bundle, seed=1), Simulation(off, self.bundle, seed=1)
        a.run(60)
        b.run(60)
        self.assertEqual(a.digest(), b.digest())
        self.assertIsNone(b.landchange)
        self.assertNotIn("shape", b.land)

    def test_on_changes_the_land_and_a_fork_replays_it_equal(self):
        sim = Simulation(self.cold, self.bundle, seed=1)
        sim.run(100)
        self.assertTrue(sim.land.get("shape"), "the land did not change in 100 years")
        self.assertIsNot(sim.world, sim.world.base)
        kinds = {a["kind"] for a in sim.realms.annals.log}
        self.assertTrue(kinds & set(LC.LANDCHANGE_KINDS))
        fork = sim.fork(40)
        fork.run(60)
        self.assertEqual(fork.digest(), sim.digest())
        self.assertEqual(fork.land, sim.land)
        again = sim.fork(100)                                  # (the present, restored from its packed state)
        self.assertEqual(again.digest(), sim.digest())
        self.assertEqual(sim.world_of().ice.sum(), sim.world.ice.sum())
        self.assertIsNotNone(sim.frame()["land"]["shape"])

    def test_the_state_is_part_of_the_digest(self):
        a = Simulation(self.cold, self.bundle, seed=1)
        a.run(40)
        d = a.digest()
        a.land["shape"] = {"ice": [], "delta": [], "coast": [[int(a.landchange.coast_rows[0]), 0.9]]}
        self.assertNotEqual(a.digest(), d)

    def test_scenario_switch_is_checked(self):
        import tempfile
        text = POC.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "s.toml"
            path.write_text(text.replace("bundle = \"worlds/poc\"", f"bundle = \"{(scenario.ROOT / 'worlds' / 'poc').as_posix()}\"")
                            + "\n[landchange]\nenabled = true\nevery = 100\nrate = 0.5\n", encoding="utf-8")
            s = scenario.load(path)
            self.assertEqual((s.landchange["enabled"], s.landchange["every"], s.landchange["rate"]), (True, 100, 0.5))
            path.write_text(text + "\n[landchange]\nenabled = true\nevery = 3\n", encoding="utf-8")
            with self.assertRaises(scenario.ScenarioError):
                scenario.load(path)
        self.assertFalse(scenario.load(POC).landchange["enabled"])


if __name__ == "__main__":
    unittest.main()


class Round5(unittest.TestCase):
    """Anchored climate and exported climate states; deltas past their cell; coasts and the sea that drown."""

    @classmethod
    def setUpClass(cls):
        cls.world = World(Bundle(scenario.ROOT / "worlds" / "poc"))

    def climate(self, world=None, **more):
        from histsim.sim.climate import Climate
        sc = poc_with(climate={"enabled": True, "amplitude": 1.0, **more})
        return Climate(world or self.world, sc, 1)

    def test_anchored_climate_starts_at_the_bundles_own(self):
        free, fixed = self.climate(), self.climate(anchor=True)
        self.assertNotEqual(free.anomaly(0), (0.0, 0.0))                  # (random phases)
        self.assertEqual(fixed.anomaly(0), (0.0, 0.0))
        for y in (17, 500, 1234):
            self.assertAlmostEqual(fixed.anomaly(y)[0], free.anomaly(y)[0] - free.anomaly(0)[0], places=9)

    def test_climate_states_are_blended_by_the_global_anomaly(self):
        import copy
        w = copy.copy(self.world)
        w.base = w
        pole = np.abs(w.lat) / 90.0
        w.temp_states = np.stack([w.temp_year - 2.0 - 4.0 * pole, w.temp_year, w.temp_year + 1.0 + pole])
        w.rain_states = np.stack([w.rain_year * 0.8, w.rain_year, w.rain_year * 1.1])
        w.state_dt = np.array([-3.0, 0.0, 1.5])
        c = self.climate(w)
        self.assertTrue(c.states and c.anchored)
        self.assertEqual(c.anomaly(0), (0.0, 0.0))
        dt, dr = c.local(0.0)
        self.assertAlmostEqual(float(np.abs(dt).max()), 0.0)
        dt, dr = c.local(-1.5)                                              # halfway to the cold state
        np.testing.assert_allclose(dt, -0.5 * (2.0 + 4.0 * pole))
        np.testing.assert_allclose(dr, -0.1, atol=1e-6)
        self.assertGreater(float(dt.max() - dt.min()), 1.0)                 # (geography, not one shift)
        dt, _ = c.local(-5.0)                                               # past the coldest: shifted on
        np.testing.assert_allclose(dt, -2.0 - 4.0 * pole - 2.0)
        farm, _ = c.factors(300)
        self.assertEqual(farm.shape, (w.size,))
        # without states: the uniform shift as before
        self.assertEqual(self.climate().local(-1.5, 0.1), (-1.5, 0.1))

    def test_a_delta_grows_past_its_cell(self):
        lc = LC.LandChange(self.world, poc_with(landchange={**ON, "spread": True}), 1, None)
        self.assertGreaterEqual(lc.spread_rows.size, lc.delta_rows.size)
        shape = None
        for y in range(100, 3100, 100):
            shape, _ = lc.advance(y, shape, None, lag=0.0)
        self.assertTrue(shape.get("built"), "no delta claimed a sea cell in 3,000 years")
        w = self.world.changed([], [], shape)
        sea = np.asarray(self.world.bundle["terrain"]) == 0
        cells = [c for _, c in shape["built"]]
        self.assertTrue(sea[cells].all())
        self.assertTrue(set(cells) <= set(w.risen_cells.tolist()))
        self.assertEqual(int(w.land_change()[cells].min()), 2)
        r = shape["built"][0][0]
        self.assertGreater(float(w.area_km2[r]), float(self.world.cell_km2[r]))   # (beyond its own cell)
        grown = {row for row, _ in shape["delta"]}
        self.assertTrue(grown - set(lc.spread_rows.tolist()), "no neighbouring row took part of a delta")
        self.assertFalse(w.drowned.any())

    def test_coasts_can_drown_and_their_people_flee(self):
        lc = LC.LandChange(self.world, poc_with(landchange={**ON, "drown": True}), 1, None)
        shape = None
        for y in range(100, 4100, 100):
            shape, records = lc.advance(y, shape, None, lag=0.0)
        from histsim.sim.world import DROWN_AT
        gone = [r for r, x in shape["coast"] if x <= DROWN_AT]
        self.assertTrue(gone, "no coast drowned in 4,000 years")
        w = self.world.changed([], [], shape)
        self.assertTrue(w.drowned[gone].all())
        self.assertFalse(w.coast[gone].any())
        # on a run: the drowned rows are emptied and their towns sink
        sim = Simulation(poc_with(landchange={**ON, "drown": True}), self.world.bundle, seed=1)
        sim.run(5)
        some = np.array(gone[:3])
        sim.peoples.pop[:, some] = 10.0
        before = float(sim.peoples.pop.sum())
        hit = LC.sink(sim, 5, w, "coast_lost")
        self.assertEqual(hit["rows"], len(gone))
        self.assertEqual(float(sim.peoples.pop[:, gone].sum()), 0.0)
        self.assertAlmostEqual(float(sim.peoples.pop.sum()) + hit["lost"], before, delta=2.0)
        self.assertIs(sim.world, w)

    def test_the_sea_level_drowns_low_coasts_and_bares_shelf(self):
        w0 = self.world
        last = 0.0
        for level in (5.0, 15.0, 40.0):
            w = w0.changed([], [], {"sea_m": level})
            dry = float(w.area_km2[~w.drowned].sum())
            self.assertLess(dry, float(w0.area_km2.sum()) - last)
            last = float(w0.area_km2.sum()) - dry
        self.assertTrue(w0.changed([], [], {"sea_m": 40.0}).drowned.any())
        low = w0.changed([], [], {"sea_m": -20.0})
        self.assertGreater(float(low.area_km2.sum()), float(w0.area_km2.sum()))
        self.assertFalse(low.drowned.any())
        self.assertIs(w0.changed([], [], {"ice": [], "delta": [], "coast": [], "sea_m": 0.0}), w0)

    def test_new_keys_are_checked(self):
        s = scenario.load(POC)
        self.assertFalse(s.climate["anchor"])
        self.assertFalse(s.landchange["spread"] or s.landchange["drown"])
