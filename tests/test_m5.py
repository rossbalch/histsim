"""The newer natural hazards (docs/archive/m5-design.md Part C): earthquakes, great waves, floods and sunderings, on the
made-up world with a plate boundary drawn in; and land that sinks or rises without the shared world changing."""

import dataclasses
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.export_region import export_zip
from histsim.sim import events as events_module
from histsim.sim.engine import KEY_EVERY, Runner, Simulation
from histsim.sim.events import Events
from histsim.sim.magic import Magic
from histsim.sim.world import World
from tests import fixture

POC = scenario.ROOT / "scenarios" / "poc.toml"
NEW = ("earthquake", "tsunami", "flood", "sundering")
OLD_OFF = {"eruption": 0.0, "curse_winter": 0.0, "wild_surge": 0.0, "drought": 0.0, "plague": 0.0}


def _faulted(folder: Path) -> Path:
    """The made-up world with a trench along 40-50 E (land and sea both) and lowland near the coast."""
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    lon = np.fromfile(folder / "lat.bin", "f4"), np.fromfile(folder / "lon.bin", "f4")
    boundary = ((lon[1] > 40) & (lon[1] < 50) & (np.abs(lon[0]) < 70)).astype("u1")
    boundary.tofile(folder / "boundary.bin")
    manifest["legends"]["boundary"] = ["none", "subducting plate (trench)"]
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    return folder


class NewHazards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.folder = _faulted(fixture.make(Path(cls.temp.name) / "world", width=72, height=36))
        cls.bundle = Bundle(cls.folder)
        cls.world = World(cls.bundle)
        cls.scenario = scenario.load(POC)
        # a history with people everywhere it can, and nothing happening by chance
        cls.quiet = cls.chosen({"director": False, "rate": {**OLD_OFF, **{k: 0.0 for k in NEW}}})
        cls.sim = Simulation(cls.quiet, cls.bundle, 1, cls.world)
        cls.sim.run(400)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.temp.cleanup()
        except PermissionError:
            pass

    @classmethod
    def chosen(cls, events):
        return dataclasses.replace(cls.scenario, events={**cls.scenario.events, **events})

    def fork(self):
        return self.sim.fork(self.sim.year)

    def crowded(self, sim, where=None):
        """The most crowded row (of those where `where` holds)."""
        people = sim.peoples.pop.sum(0)
        if where is not None:
            people = np.where(where, people, -1)
        return int(np.argmax(people))

    # -- off means off --
    def test_newer_hazards_are_off_unless_named(self):
        bare = self.chosen({"director": True, "rate": {}})
        events = Events(self.world, bare, 1, Magic(self.world, bare, 1))
        for kind in NEW:
            self.assertEqual(events.rate[kind], 0.0)
        for kind in OLD_OFF:
            self.assertEqual(events.rate[kind], 1.0)          # the older ones keep their meaning
        a = Simulation(self.chosen({"rate": {}}), self.bundle, 3, self.world)
        b = Simulation(self.chosen({"rate": {k: 0.0 for k in NEW}}), self.bundle, 3, self.world)
        a.run(200)
        b.run(200)
        self.assertEqual(a.digest(), b.digest())
        self.assertFalse(any(e["type"] in NEW for e in a.events.log))

    def test_commands(self):
        with self.assertRaises(ValueError):
            Events.check({"type": "eruption", "row": 1, "how": "sink"})
        with self.assertRaises(ValueError):
            Events.check({"type": "sundering", "row": 1, "how": "fly"})
        with self.assertRaises(ValueError):
            Events.check({"type": "meteor", "row": 1})
        self.assertEqual(Events.check({"type": "sundering", "row": 1, "how": "rise"})["how"], "rise")
        events = self.sim.events
        wave = events.validate({"type": "tsunami", "lat": 0.0, "lon": 84.0, "size": 2})
        self.assertTrue(self.world.coast[wave["row"]])              # a wave goes to the nearest coast
        flood = events.validate({"type": "flood", "lat": -2.0, "lon": 20.0})
        self.assertGreaterEqual(self.world.river_q[flood["row"]], events_module.FLOOD_Q)
        for kind in NEW:
            self.assertTrue(events.sites(kind) or kind == "sundering", kind)

    # -- each does something --
    def test_earthquake(self):
        sim = self.fork()
        on_fault = events_module.Events.fault(sim.events) > 0.5
        row = self.crowded(sim, on_fault)
        sim.command({"type": "earthquake", "row": row, "size": 4})
        sim.step()
        e = sim.events.log[-1]
        self.assertEqual(e["type"], "earthquake")
        self.assertTrue(e["name"].startswith("The Shattering of"))
        self.assertGreater(e["effects"]["deaths"], 0)
        self.assertIn("towns_destroyed", e["effects"])

    def test_tsunami(self):
        sim = self.fork()
        row = self.crowded(sim, self.world.coast)
        sim.command({"type": "tsunami", "row": row, "size": 3})
        sim.step()
        e = sim.events.log[-1]
        self.assertEqual(e["type"], "tsunami")
        self.assertGreater(e["effects"]["deaths"], 0)
        foot = sim.events.kinds["tsunami"].footprint({"row": row, "size": 3, "type": "tsunami", "id": e["id"]})
        self.assertTrue(self.world.coast[foot["rows"][foot["weight"] >= 0.5]].all())   # it strikes the coast

    def test_flood(self):
        sim = self.fork()
        sim.command({"type": "flood", "lat": -2.0, "lon": 20.0, "size": 4})
        sim.step()
        e = sim.events.log[-1]
        self.assertEqual(e["type"], "flood")
        self.assertGreater(e["effects"]["flooded_km2"], 0)
        rows, along = sim.events.river_reach(e["row"], 5000.0)
        self.assertGreater(rows.size, 1)                              # down the river (and up it)

    # -- land that sinks and rises --
    def test_sinking_and_rising(self):
        sim = self.fork()
        base = self.world
        edges = base.edge_src.copy()
        row = self.crowded(sim, (base.elevation_m < 800) & ~base.coast)
        people = float(sim.peoples.pop[:, row].sum())
        self.assertGreater(people, 0)
        sim.command({"type": "sundering", "row": row, "size": 2, "how": "sink"})
        sim.step()
        e = sim.events.log[-1]
        self.assertEqual((e["type"], e["how"]), ("sundering", "sink"))
        self.assertIn(row, sim.land["drowned"])
        self.assertIsNot(sim.world, base)                            # a world of its own ...
        self.assertTrue(np.array_equal(base.edge_src, edges))       # ... the shared one untouched
        self.assertFalse(base.drowned.any())
        self.assertIs(self.sim.world, base)
        w = sim.world
        self.assertTrue(w.drowned[row] and not w.coast[row])
        self.assertFalse(np.isin(w.edge_src, sim.land["drowned"]).any())
        self.assertTrue(w.coast[np.unique(base.edge_dst[base.edge_src == row])].all())   # its neighbours: coast now
        self.assertEqual(float(sim.peoples.pop[:, row].sum()), 0.0)
        self.assertFalse((sim.comm[:, row] >= 0).any())
        fx = e["effects"]
        self.assertGreater(fx["fled"], 0)
        self.assertGreater(fx["killed"], 0)
        self.assertAlmostEqual(fx["fled"] + fx.get("lost_with_land", 0) + fx["killed"], people,
                               delta=0.02 * people + 50)               # none vanish: drowned or fled
        for part in (sim.peoples, sim.settlements, sim.trade, sim.tongues, sim.seafaring, sim.magic, sim.realms,
                     sim.events):
            if part is not None:
                self.assertIs(part.world, w, type(part).__name__)
        self.assertEqual(float(sim.peoples.hab[:, row].max()), 0.0)
        self.assertEqual(float(sim.magic.risk()[row]), 0.0)
        sim.run(20)
        self.assertEqual(float(sim.peoples.pop[:, row].sum()), 0.0)   # nobody lives under the sea
        # and it rises again
        sim.command({"type": "sundering", "row": row, "size": 2, "how": "rise"})
        sim.step()
        e = sim.events.log[-1]
        self.assertEqual(e["how"], "rise")
        self.assertNotIn(row, sim.land["drowned"])
        self.assertFalse(sim.world.drowned[row])

    def test_fork_and_replay_with_sunderings(self):
        sim = Simulation(self.quiet, self.bundle, 2, self.world)
        sim.run(100)
        row = self.crowded(sim, self.world.elevation_m < 800)
        sim.command({"type": "sundering", "row": row, "size": 2, "how": "sink", "year": 120})
        sim.run(KEY_EVERY + 40)
        self.assertTrue(sim.land["drowned"])
        whole = sim.digest()
        for start in (125, 130, KEY_EVERY + 10):                       # replayed through it, and from a keyframe after
            fork = sim.fork(start)
            fork.run(sim.year - fork.year)
            self.assertEqual(fork.digest(), whole, start)
            self.assertEqual(fork.land, sim.land)
        before = sim.fork(110)                                         # before it (and without it): the land as it was
        self.assertFalse(before.land["drowned"])
        self.assertIs(before.world, self.world)
        self.assertTrue(sim.world_of(sim.frames[100]) is self.world)
        self.assertTrue(sim.world_of(sim.frames[150]).drowned[row])

    def test_chance_sunderings_and_quakes(self):
        hazards = self.chosen({"director": False, "rate": {**OLD_OFF, "earthquake": 30.0, "tsunami": 30.0,
                                                           "flood": 30.0, "sundering": 3000.0}})
        sim = Simulation(hazards, self.bundle, 4, self.world)
        sim.run(300)
        kinds = {e["type"] for e in sim.events.log}
        self.assertTrue({"earthquake", "sundering"} <= kinds, kinds)
        fault = Events(self.world, hazards, 4, Magic(self.world, hazards, 4)).fault()    # (as the land was)
        for e in sim.events.log:
            if e["type"] == "earthquake" and e["origin"] == "chance":
                self.assertGreater(fault[e["row"]], 0)                # on the fault (or a volcano)

    def test_queued_commands_on_sunk_land_come_to_nothing(self):
        sim = self.fork()
        row = self.crowded(sim, (self.world.elevation_m < 800) & ~self.world.coast)
        y = sim.year
        sim.command({"type": "drought", "row": row, "size": 2, "year": y + 3})
        sim.command({"type": "sundering", "row": row, "size": 2, "how": "sink", "year": y + 1})
        sim.run(8)                                                     # (no error: the history goes on)
        self.assertIsNone(sim.broken)
        void = [v for v in sim.events.voided if v["year"] == y + 3]
        self.assertEqual(len(void), 1)
        self.assertEqual(void[0]["command"]["type"], "drought")
        self.assertIn("sunk", void[0]["why"])
        self.assertFalse(any(e["type"] == "drought" and e["year"] == y + 3 for e in sim.events.log))
        if sim.kingdoms:
            told = [a for a in sim.realms.annals.log if a["kind"] == "command_void" and a["year"] == y + 3]
            self.assertTrue(told)
            self.assertIn("came to nothing", sim.realms.teller().sentence(told[0]))
        # and replaying it gives the same history
        fork = sim.fork(y + 4)                                         # (replayed through the void)
        fork.run(sim.year - fork.year)
        self.assertEqual(fork.digest(), sim.digest())
        # forced on drowned land now: moved to the nearest dry land; footprints leave out the sea
        sim.command({"type": "sundering", "row": row, "size": 2, "how": "sink"})
        sim.step()
        self.assertTrue(sim.world.drowned[row])
        for kind in ("drought", "eruption", "curse_winter", "wild_surge", "earthquake"):
            placed = sim.command({"type": kind, "row": row})
            self.assertFalse(sim.world.drowned[placed["row"]], kind)
        sim.step()
        for active in sim.events.active:
            if active["type"] != "sundering":
                self.assertFalse(sim.world.drowned[sim.events.foot(active)["rows"]].any(), active["type"])
        with self.assertRaises(ValueError):
            sim.events._place_plague({"type": "plague", "row": row})

    def test_two_sinkings_in_one_year(self):
        sim = self.fork()
        land = (self.world.elevation_m < 800)
        a = self.crowded(sim, land)
        km = sim.events.km(a)
        b = self.crowded(sim, land & (km > 400) & (km < 700))
        sim.command({"type": "sundering", "row": a, "size": 4, "how": "sink"})
        sim.command({"type": "sundering", "row": b, "size": 4, "how": "sink"})
        sim.step()
        drowned = sim.world.drowned
        self.assertEqual(float(sim.peoples.pop[:, drowned].sum()), 0.0)        # nobody fled into the other's sea
        self.assertFalse((sim.comm[:, drowned] >= 0).any())
        for _ in range(3):
            sim.step()
        if sim.trade:
            gone = np.asarray(sim.settlements.abandoned)
            held = sim.trade.territory[sim.trade.territory >= 0]
            self.assertFalse((gone[held] >= 0).any())                          # no hinterland for dead towns
        if sim.kingdoms:
            for realm in sim.realms.realm_list:
                if realm["ended"] is None:
                    self.assertLess(sim.settlements.abandoned[realm["capital"]], 0)
            owned = np.flatnonzero(sim.realms.owner >= 0)
            self.assertFalse(any(sim.settlements.abandoned[i] >= 0 for i in owned.tolist()))

    def test_viewer_and_export_after_sinking(self):
        sim = self.fork()
        row = self.crowded(sim, (self.world.elevation_m < 800) & ~self.world.coast)
        sim.command({"type": "sundering", "row": row, "size": 2, "how": "sink"})
        sim.run(60)                                                    # (to the next recorded year)
        runner = Runner(self.quiet, self.bundle)
        try:
            with runner.lock:
                runner._add(sim, "test", None, 0)
            land = runner.land(None)
            cell = int(self.world.cells[row])
            self.assertIn(cell, land["drowned"])
            self.assertTrue(runner.place(cell, None).get("drowned"))
            past = runner.land(100)
            self.assertEqual(past["drowned"], [])
            people = runner.layer("people", None)
            self.assertTrue(np.isnan(people[cell]))
            told = [line for line in sim.realms.annals.log if line["kind"] == "sundered"] if sim.kingdoms else []
            self.assertTrue(told or not sim.kingdoms)
            data = export_zip(sim, float(self.world.lat[row]), float(self.world.lon[row]), 1500.0)
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                text = "".join(z.read(n).decode("utf-8", "replace") for n in z.namelist() if n.endswith(".md"))
            self.assertIn("sank beneath the sea", text)
        finally:
            runner.close()


if __name__ == "__main__":
    unittest.main()
