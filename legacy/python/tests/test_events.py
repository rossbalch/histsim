"""Events and magic, on the made-up world (with one volcano)."""

import dataclasses
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.sim.conditions import Conditions
from histsim.sim import events as events_module
from histsim.sim.events import Events
from histsim.sim.magic import Magic
from histsim.sim.peoples import Peoples
from histsim.sim.world import World
from tests import fixture

POC = scenario.ROOT / "scenarios" / "poc.toml"
OFF = {"drought": 0.0, "plague": 0.0}
QUIET = {"director": False, "rate": {"eruption": 0.0, "curse_winter": 0.0, "wild_surge": 0.0, **OFF}}


class Run:
    """Peoples, magic and events stepped in the engine's order."""

    def __init__(self, world, chosen, seed=1, places=None, network=None):
        self.world = world
        self.peoples = Peoples(world, chosen, seed)
        self.peoples.found()
        self.comm = np.full((len(chosen.species), world.size), -1, np.int32)
        self.magic = Magic(world, chosen, seed)
        self.events = Events(world, chosen, seed, self.magic)
        self.events.places, self.events.network = places, network
        self.year = 0
        self.conditions = []

    def step(self, commands=()):
        self.year += 1
        self.magic.step(self.year, self.peoples)
        cond = self.events.step(self.year, self.peoples, list(commands))
        cond.standing = self.magic.species_factor()
        self.conditions.append(cond)
        self.peoples.step(self.year, self.comm, cond)
        self.events.after(self.year, self.peoples)

    def run(self, years, commands=None):
        for _ in range(years):
            self.step((commands or {}).get(self.year + 1, ()))

    def state(self):
        return (self.peoples.state(), self.magic.state(), self.events.state(), self.comm.copy(), self.year)

    def total(self):
        return self.peoples.pop.sum()

    def load(self, saved):
        self.peoples.load(saved[0])
        self.magic.load(saved[1])
        self.events.load(saved[2])
        self.comm[...] = saved[3]
        self.year = saved[4]


class Places:
    """Settlements as events reads them: fixed places at given rows."""

    def __init__(self, rows, sizes, species=None):
        self.row = list(rows)
        self.size = np.array(sizes, float)
        self.species = list(species or [0] * len(rows))
        self.abandoned = [-1] * len(rows)
        self.trade = np.zeros(len(rows))
        self.name = [f"Town{i}" for i in range(len(rows))]

    def living_ids(self):
        return np.flatnonzero(np.array(self.abandoned) < 0)

    def at(self, row):
        return self.row.index(row) if row in self.row else None

    def nearest(self, row, max_km=None):
        return None


class Network:
    """Trade routes as events reads them: (a, b, flow)."""

    def __init__(self, routes):
        self.adj = {}
        for a, b, flow in routes:
            self.adj.setdefault(a, []).append((b, flow))
            self.adj.setdefault(b, []).append((a, flow))

    def neighbours(self, sid):
        return sorted(self.adj.get(sid, []))


class EventTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.world = World(Bundle(fixture.make(Path(cls.temp.name) / "world", volcano=True)))
        sc = scenario.load(POC)
        # two founding groups a species, which is what the small test world has room for
        cls.scenario = dataclasses.replace(sc, species=[{**sp, "founders": 2} for sp in sc.species])
        cls.vent = int(np.argmax(cls.world.volcano))

    @classmethod
    def tearDownClass(cls):
        try:
            cls.temp.cleanup()
        except PermissionError:
            pass

    def chosen(self, magic=None, events=None):
        return dataclasses.replace(self.scenario, magic={**self.scenario.magic, **(magic or {})},
                                   events={**self.scenario.events, **(events or {})})

    # -- commands --
    def test_check_refuses_malformed_commands(self):
        events = Events(self.world, self.scenario, 1, Magic(self.world, self.scenario, 1))
        bad = [[], {"type": "meteor", "row": 1}, {"type": "eruption"}, {"type": "eruption", "row": -1},
               {"type": "eruption", "row": self.world.size}, {"type": "eruption", "row": 1.0},
               {"type": "eruption", "row": True}, {"type": "eruption", "row": 1, "size": 0},
               {"type": "eruption", "row": 1, "size": 5}, {"type": "eruption", "row": 1, "month": 12},
               {"type": "eruption", "lat": 91, "lon": 0}, {"type": "eruption", "lat": 0},
               {"type": "eruption", "lat": float("nan"), "lon": 0}, {"type": "eruption", "row": 1, "colour": "red"}]
        for command in bad:
            with self.assertRaises(ValueError, msg=command):
                events.validate(command)
        with self.assertRaises(ValueError):
            Events.check({"type": "wild_surge", "row": 1, "year": -5})
        good = Events.check({"type": "wild_surge", "row": 3, "size": 2, "month": 0, "year": 10})
        self.assertEqual(good, {"type": "wild_surge", "row": 3, "size": 2, "month": 0, "year": 10})

    def test_validate_places_commands(self):
        events = Events(self.world, self.scenario, 1, Magic(self.world, self.scenario, 1))
        w = self.world
        row = int(np.argmin((w.lat - 5) ** 2 + (w.lon + 5) ** 2))
        self.assertEqual(events.validate({"type": "wild_surge", "lat": 6.0, "lon": -6.0})["row"], row)
        near = int(np.argmin(np.where(w.volcano > 0, 1e9, (w.lat - w.lat[self.vent]) ** 2
                                      + (w.lon - w.lon[self.vent] - 20) ** 2)))
        snap = events_module.SNAP_KM
        events_module.SNAP_KM = 1500.0                                   # the made-up world's cells are 1,000 km
        try:
            snapped = events.validate({"type": "eruption", "row": near})
        finally:
            events_module.SNAP_KM = snap
        self.assertGreater(w.volcano[snapped["row"]], 0)                 # to a volcanic cell nearby
        far = int(np.argmin((w.lat + 45) ** 2 + (w.lon + 75) ** 2))
        self.assertEqual(events.validate({"type": "eruption", "row": far})["row"], far)   # a new vent
        again = events.validate(snapped)
        self.assertEqual(again, snapped)

    # -- off means off --
    def test_all_off_is_m1(self):
        chosen = self.chosen({"enabled": False}, QUIET)
        run = Run(self.world, chosen)
        plain = Peoples(self.world, chosen, 1)
        plain.found()
        comm = np.full_like(run.comm, -1)
        usual = Conditions.usual(len(chosen.species), self.world.size)
        for _ in range(150):
            run.step()
            plain.step(run.year, comm)
            cond = run.conditions[-1]
            for name in ("farm_factor", "wild_factor", "species_factor", "death"):
                self.assertTrue(np.array_equal(getattr(cond, name), getattr(usual, name)), name)
        self.assertTrue(np.array_equal(run.peoples.pop, plain.pop))
        self.assertTrue(np.array_equal(run.comm, comm))
        self.assertEqual(run.events.log, [])

    def test_magic_off_no_magical_chance_but_user_works(self):
        chosen = self.chosen({"enabled": False}, {"director": True,
                                                  "rate": {"eruption": 0, "curse_winter": 1000,
                                                           "wild_surge": 1000, **OFF}})
        run = Run(self.world, chosen)
        run.run(300, {50: [{"type": "wild_surge", "row": self.vent, "size": 3}]})
        self.assertEqual([(r["type"], r["origin"]) for r in run.events.log], [("wild_surge", "user")])
        self.assertTrue((run.magic.species_factor() == 1).all())
        self.assertNotEqual(run.magic.strength[self.vent], run.magic.base[self.vent])   # the scar stays

    # -- an eruption --
    def test_forced_eruption(self):
        chosen = self.chosen({"enabled": False}, QUIET)
        run = Run(self.world, chosen)
        run.run(300)                                                     # until people live by the volcano
        before = run.peoples.pop.sum(0)
        self.assertGreater(before[self.vent], 1000)
        run.run(20, {301: [{"type": "eruption", "row": self.vent, "size": 4, "month": 5}]})
        record = run.events.log[0]
        for key in ("id", "type", "year", "month", "lat", "lon", "row", "radius_km", "size", "origin", "causes",
                    "effects", "name", "ended"):
            self.assertIn(key, record)
        self.assertEqual((record["year"], record["size"], record["origin"]), (301, 4, "user"))
        self.assertIsNotNone(record["ended"])
        self.assertGreater(record["effects"]["killed"], 0)
        self.assertGreater(record["effects"]["deaths"], record["effects"]["killed"] - 1)
        json.dumps(run.events.log)
        cond = run.conditions[300]                                        # the year of the eruption
        self.assertAlmostEqual(cond.death[self.vent], 0.6)
        w = self.world
        same_lat = np.flatnonzero(np.abs(w.lat - w.lat[self.vent]) < 1)
        east = same_lat[(w.lon[same_lat] > w.lon[self.vent]) & (w.lon[same_lat] < w.lon[self.vent] + 15)]
        west = same_lat[(w.lon[same_lat] < w.lon[self.vent]) & (w.lon[same_lat] > w.lon[self.vent] - 15)]
        self.assertLess(cond.farm_factor[east].max(), cond.farm_factor[west].min())   # ash goes downwind (east)
        self.assertLess(cond.farm_factor.max(), 1.0)                     # a size 4 cools the whole world
        poles = np.abs(w.lat) > 50
        self.assertLess(cond.farm_factor[poles & (np.abs(w.lon - w.lon[self.vent]) > 60)].mean(),
                        cond.farm_factor[~poles & (np.abs(w.lon - w.lon[self.vent]) > 60)].mean())
        later = run.conditions[-1]
        self.assertTrue((later.farm_factor == 1).all() and (later.death == 0).all())   # over and done
        self.assertLess(run.peoples.pop[:, self.vent].sum(), before[self.vent])

    # -- determinism --
    def test_keyed_chance_and_resume(self):
        chosen = self.chosen({}, {"director": True,
                                  "rate": {"eruption": 300.0, "curse_winter": 30.0, "wild_surge": 30.0, **OFF}})
        a = Run(self.world, chosen)
        a.run(80)
        saved = a.state()
        a.run(120)
        b = Run(self.world, chosen)
        b.load(saved)
        b.run(120)
        self.assertEqual(a.events.log, b.events.log)
        self.assertTrue(np.array_equal(a.peoples.pop, b.peoples.pop))
        self.assertTrue(np.array_equal(a.magic.strain, b.magic.strain))
        self.assertTrue(a.events.log)

        # a forced surge elsewhere does not move the chance eruptions (which depend on nothing alive)
        c = Run(self.world, chosen)
        far = int(np.argmin((self.world.lat + 45) ** 2 + (self.world.lon + 75) ** 2))
        c.run(200, {100: [{"type": "wild_surge", "row": far}]})

        def eruptions(run):
            return [(r["year"], r["row"], r["size"], r["month"]) for r in run.events.log
                    if r["type"] == "eruption" and r["origin"] == "chance"]
        self.assertTrue(eruptions(a))
        self.assertEqual(eruptions(a), eruptions(c))

        ids = [r["id"] for r in c.events.log]
        self.assertEqual(ids, list(range(len(ids))))
        def started(log):
            return [(r["id"], r["year"], r["type"], r["row"], r["size"]) for r in log if r["year"] < 100]
        self.assertEqual(started(a.events.log), started(c.events.log))

    def test_disasters_strike_settled_land(self):
        from histsim.sim import events as E
        chosen = self.chosen({}, {"rate": {"earthquake": 1.0}})
        ev = Events(self.world, chosen, 1, Magic(self.world, chosen, 1))
        pop = np.zeros((len(chosen.species), self.world.size))
        ev._pop, ev._totals, ev._settled = pop, None, None
        np.testing.assert_allclose(ev.settled(), E.SETTLED_EMPTY)
        lived = int(np.argmax(ev.quake_weight()))
        pop[0, lived] = 10 * E.SETTLED_REF * float(self.world.area_km2[lived])
        ev._totals, ev._settled = None, None
        self.assertEqual(ev.settled()[lived], 1.0)
        rows = [c["row"] for y in range(1, 400) for c in ev.tile_chance(ev.kinds["earthquake"], y, 1.0, 50.0,
                                                                        ev.quake_weight())]
        self.assertTrue(rows)
        self.assertGreater(rows.count(lived) / len(rows), 0.3)

    def test_magical_chance_is_local(self):
        chosen = self.chosen({"abundance": 1.0, "volatility": 1.0},
                             {"director": False, "rate": {"eruption": 0.0, "curse_winter": 3000.0,
                                                          "wild_surge": 3000.0, **OFF}})
        w = self.world
        far = int(np.argmin((w.lat + 45) ** 2 + (w.lon + 75) ** 2))
        runs = []
        for commands in ({}, {100: [{"type": "wild_surge", "row": far, "size": 4}]}):
            run = Run(w, chosen)
            run.run(130, commands)
            runs.append([(r["year"], r["row"], r["size"]) for r in run.events.log
                         if r["origin"] == "chance" and r["year"] >= 100
                         and np.dot(w.xyz[r["row"]], w.xyz[far]) < np.cos(np.radians(60))])
        self.assertTrue(runs[0])
        self.assertEqual(runs[0], runs[1])            # far from the forced surge, magical chance is unmoved

    # -- magic --
    def test_magic_field_strain_and_surge(self):
        chosen = self.chosen({"enabled": True, "cost": 1.0, "volatility": 1.0}, QUIET)
        run = Run(self.world, chosen)
        magic = run.magic
        self.assertTrue(((magic.strength >= 0) & (magic.strength <= 1)).all())
        self.assertGreater(magic.strength[self.vent], np.median(magic.strength))
        run.run(400)
        self.assertGreater(magic.strain.max(), 0)
        factor = magic.species_factor()
        self.assertEqual(factor.shape, (len(chosen.species), self.world.size))
        self.assertTrue((factor >= 1).all() and (factor > 1).any())
        row = int(np.argmax(magic.strain))
        strain, strength = float(magic.strain[row]), float(magic.strength[row])
        run.run(1, {run.year + 1: [{"type": "wild_surge", "row": row, "size": 4}]})
        self.assertLess(magic.strain[row], strain)
        self.assertNotEqual(magic.strength[row], strength)
        view = magic.view()
        self.assertEqual({k: v.shape for k, v in view.items()},
                         {k: (self.world.size,) for k in ("strength", "strain", "risk")})
        record = run.events.log[-1]
        self.assertGreater(record["effects"]["strain_released"], 0)

    def test_sites(self):
        events = Events(self.world, self.scenario, 1, Magic(self.world, self.scenario, 1))
        volcanoes = events.sites("eruption")
        self.assertEqual(volcanoes[0]["row"], self.vent)
        for kind in ("eruption", "curse_winter", "wild_surge"):
            places = events.sites(kind)
            json.dumps(places)
            self.assertTrue(all({"row", "lat", "lon", "weight", "label"} <= set(p) for p in places))
        with self.assertRaises(ValueError):
            events.sites("meteor")

    def test_harvest_follows_climate_cases(self):
        events = Events(self.world, self.scenario, 1, Magic(self.world, self.scenario, 1))
        ratio = events.harvest(np.array([0.0, -1.5, -3.0, -6.0, -9.0]), np.zeros(5, int))
        # the fixture's capacity goes as 1 + dT / 20
        self.assertTrue(np.allclose(ratio, [1.0, 0.925, 0.85, 0.7, 0.55]))

    # -- accounting --
    def test_eruption_counts_are_honest(self):
        chosen = self.chosen({"enabled": False}, QUIET)
        run = Run(self.world, chosen)
        run.run(300)
        far = int(np.argmin((self.world.lat + 45) ** 2 + (self.world.lon + 75) ** 2))
        run.run(12, {301: [{"type": "eruption", "row": far, "size": 4}]})
        effects = run.events.log[0]["effects"]
        self.assertTrue(effects["new_vent"])
        self.assertEqual(effects["deaths"], effects["killed"] + effects["starved"] + effects["cooling_deaths"])
        self.assertGreater(effects["people_cooled"], effects["people_affected"])
        self.assertGreater(effects["cooled_km2"], 0)

    # -- drought --
    def test_drought(self):
        events = Events(self.world, self.scenario, 1, Magic(self.world, self.scenario, 1))
        rows = np.zeros(3, int)
        self.assertTrue(np.allclose(events.harvest_dry(np.array([1.0, 0.75, 0.5]), rows), [1.0, 0.75, 0.5]))
        chosen = self.chosen({"enabled": False}, QUIET)
        run = Run(self.world, chosen)
        run.run(300)
        row = int(np.argmax(run.peoples.pop.sum(0)))
        run.run(8, {301: [{"type": "drought", "row": row, "size": 4}]})
        record = run.events.log[0]
        self.assertEqual((record["type"], record["ended"]), ("drought", 305))
        first = run.conditions[300]
        self.assertGreaterEqual(first.farm_factor[row], 0.5 - 1e-9)       # at worst half the rain: half the harvest
        self.assertLess(first.farm_factor[row], 0.85)
        self.assertTrue((first.death == 0).all())
        self.assertTrue((run.conditions[-1].farm_factor == 1).all())
        self.assertGreater(record["effects"]["people_affected"], 0)
        self.assertTrue(run.events.sites("drought"))

    # -- plague --
    def plague_world(self):
        chosen = self.chosen({"enabled": False}, QUIET)
        run = Run(self.world, chosen)
        run.run(400)
        totals = run.peoples.pop.sum(0)
        rows = [int(r) for r in np.argsort(-totals, kind="stable")[:5]]
        places = Places(rows, [20000, 8000, 6000, 4000, 9000])
        network = Network([(0, 1, 1.0), (1, 2, 0.9), (2, 3, 0.8)])            # 4 has no routes
        run.events.places, run.events.network = places, network
        return run, places

    def test_plague_travels_the_routes(self):
        run, places = self.plague_world()
        run.run(3, {401: [{"type": "plague", "settlement": 0, "size": 4}]})
        saved = run.state()
        run.run(40)
        record = run.events.log[0]
        json.dumps(record)
        path = record["path"]
        self.assertEqual(path[0], {"year": 401, "settlement": 0, "from": None, "row": places.row[0]})
        struck = [p["settlement"] for p in path]
        self.assertIn(1, struck)
        self.assertNotIn(4, struck)                                           # no route there
        for step in path[1:]:
            self.assertIn(step["from"], struck[:struck.index(step["settlement"])])
        self.assertGreater(record["effects"]["killed"], 0)
        self.assertEqual(record["effects"]["places_struck"], len(path))
        self.assertIsNotNone(record["ended"])
        self.assertGreater(run.events.resistance(np.array([places.row[0]]), 405)[0], 0.5)
        # resume mid-plague, bit for bit
        again, _ = self.plague_world()
        again.load(saved)
        again.run(40)
        self.assertEqual(again.events.log, run.events.log)
        self.assertTrue(np.array_equal(again.peoples.pop, run.peoples.pop))
        # survivors resist: a new plague at the first place kills a smaller share than it would without
        shares = []
        for forget in (True, False):
            branch, _ = self.plague_world()
            branch.load(saved)
            if forget:
                branch.events.resist = {}
            branch.run(1, {404: [{"type": "plague", "settlement": 0, "size": 4}]})
            shares.append(branch.conditions[-1].species_death[:, places.row[0]].max())
        self.assertLess(shares[1], shares[0] * (1 - 0.9 * events_module.RESIST))        # (others' country overlaps)

    def test_plague_spares_those_who_cannot_catch_it(self):
        run, places = self.plague_world()
        run.run(1, {401: [{"type": "plague", "settlement": 0, "size": 4}]})
        susceptible = run.events.active[0]["susceptible"]
        run.events.active[0]["susceptible"] = [1.0] + [0.0] * (len(susceptible) - 1)
        run.run(1)
        dealt = run.conditions[-1].species_death
        self.assertGreater(dealt[0].max(), 0)
        self.assertFalse(dealt[1:].any())
        self.assertFalse(run.peoples.last_killed[1:].any())

    def test_plague_without_routes_stays(self):
        run, places = self.plague_world()
        run.events.network = None
        run.run(10, {401: [{"type": "plague", "settlement": 0, "size": 4}]})
        self.assertEqual(len(run.events.log[0]["path"]), 1)
        run.events.places = None
        run.run(10, {run.year + 1: [{"type": "plague", "row": places.row[2], "size": 2}]})
        record = run.events.log[1]
        self.assertEqual([p["settlement"] for p in record["path"]], [None])

    def test_plague_commands_and_chance(self):
        run, places = self.plague_world()
        events = run.events
        self.assertEqual(events.validate({"type": "plague", "settlement": 2}),
                         {"type": "plague", "settlement": 2, "row": places.row[2]})
        self.assertEqual(events.validate({"type": "plague", "row": places.row[3]})["settlement"], 3)
        for bad in ({"type": "plague", "settlement": 99}, {"type": "eruption", "settlement": 1},
                    {"type": "plague", "settlement": -1}):
            with self.assertRaises(ValueError, msg=bad):
                events.validate(bad)
        self.assertEqual(events.sites("plague")[0]["settlement"], 0)
        events.rate["plague"] = 2000.0
        run.run(30)
        chance = [r for r in events.log if r["origin"] == "chance"]
        self.assertTrue(chance)
        self.assertTrue(all(r["type"] == "plague" and r["settlement"] in range(5) for r in chance))


if __name__ == "__main__":
    unittest.main()
