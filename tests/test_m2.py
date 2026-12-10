"""M2 in the whole run: quiet worlds stay as M1, going back replays exactly, and a forced event branches."""

import copy
import json
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.server import make_server
from histsim.sim.engine import KEY_EVERY, Runner, Simulation
from histsim.sim.peoples import Peoples
from histsim.sim.tongues import Tongues
from histsim.sim.world import World
from tests import fixture

POC = scenario.ROOT / "scenarios" / "poc.toml"
ERUPTION = {"type": "eruption", "size": 4}


def quiet(s):
    s = copy.deepcopy(s)
    s.magic["enabled"] = False
    s.events["director"] = False
    for species in s.species:
        species["clearing"] = 0.0                     # (felled woods change what the land feeds)
    if s.climate:
        s.climate["enabled"] = False                   # (a drifting climate changes the peoples too)
    for hazard in scenario.HAZARDS:
        s.events["rate"][hazard] = 0.0
    return s


def crowded_row(sim):
    return int(np.argmax(sim.peoples.pop.sum(axis=0)))


class M2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.folder = fixture.make(Path(cls.temp.name) / "world", volcano=True)
        cls.scenario = scenario.load(POC)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.temp.cleanup()
        except PermissionError:
            pass

    def test_quiet_world_is_peoples_and_tongues_alone(self):
        s = quiet(self.scenario)
        sim = Simulation(s, Bundle(self.folder))
        sim.run(200)
        world = World(Bundle(self.folder))
        peoples, tongues = Peoples(world, s, sim.seed), Tongues(world, s, sim.seed)
        comm = np.full((len(s.species), world.size), -1, np.int32)
        tongues.found(peoples.found(), comm)
        for year in range(1, 201):
            peoples.step(year, comm)
            tongues.step(year, peoples.pop, comm)
        self.assertTrue(np.array_equal(peoples.pop, sim.peoples.pop))
        self.assertTrue(np.array_equal(comm, sim.comm))
        self.assertFalse(sim.events.log)

    def test_fork_replays_exactly(self):
        sim = Simulation(self.scenario, Bundle(self.folder))
        sim.run(2 * KEY_EVERY + 40)
        for year in (0, KEY_EVERY - 7, KEY_EVERY, sim.year):
            other = sim.fork(year)
            self.assertEqual(other.year, year)
            other.run(sim.year - year)
            self.assertEqual(other.digest(), sim.digest(), f"forked at {year}")

    def test_forced_eruption_diverges_only_afterwards(self):
        sim = Simulation(self.scenario, Bundle(self.folder))
        sim.run(400)
        before = sim.digest()
        branch = sim.fork(299)
        self.assertEqual(branch.digest(), sim.fork(299).digest())
        branch.command({**ERUPTION, "year": 300, "row": crowded_row(branch)})
        branch.run(101)
        self.assertEqual(sim.digest(), before)                      # the first history is untouched
        for year in (0, 100, 250):
            self.assertTrue(np.array_equal(branch.frames[year]["pop"], sim.frames[year]["pop"]))
        self.assertFalse(np.array_equal(branch.frames[300]["pop"], sim.frames[300]["pop"]))
        mine = [e for e in branch.events.log if e["origin"] == "user"]
        self.assertEqual(len(mine), 1)
        self.assertEqual(mine[0]["year"], 300)
        again = branch.fork(320)                                    # the command comes along
        again.run(branch.year - 320)
        self.assertEqual(again.digest(), branch.digest())

    def test_a_command_without_a_place_gets_a_likely_one(self):
        sim = Simulation(self.scenario, Bundle(self.folder))
        sim.run(5)
        for kind in ("eruption", "curse_winter", "wild_surge"):
            self.assertIn("row", sim.command({"type": kind}))
        sim.run(1)
        self.assertEqual(len([e for e in sim.events.log if e["origin"] == "user"]), 3)

    def test_commands_are_checked(self):
        sim = Simulation(self.scenario, Bundle(self.folder))
        sim.run(10)
        for bad in ({**ERUPTION, "year": 5}, {"type": "frogs"}, {**ERUPTION, "size": 9}):
            with self.assertRaises(ValueError):
                sim.command(bad)
        self.assertFalse(sim.commands)

    def test_viewer_branches(self):
        server = make_server(self.scenario, Bundle(self.folder), port=0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}"

        def read(path):
            return urllib.request.urlopen(base + path, timeout=30).read()

        def send(**body):
            request = urllib.request.Request(base + "/api/history/control", json.dumps(body).encode(),
                                             {"Content-Type": "application/json", "X-Histsim": "1"})
            return json.loads(urllib.request.urlopen(request, timeout=30).read())

        def wait(ready):
            for _ in range(600):
                status = json.loads(read("/api/history/status"))
                self.assertIsNone(status["error"])
                if ready(status):
                    return status
                time.sleep(0.1)
            self.fail(status)

        try:
            send(action="step", years=200)
            wait(lambda s: s["year"] == 200 and not s["playing"])
            cell = int(np.nanargmax(np.frombuffer(read("/api/history/layer?key=people"), "<f4")))
            send(action="trigger", year=101, event={**ERUPTION, "cell": cell})
            status = wait(lambda s: len(s["branches"]) == 2 and not s["branching"] and not s["playing"])
            self.assertEqual((status["branch"], status["year"]), (1, 200))
            same = json.loads(read("/api/history/compare?other=0&year=100"))
            self.assertTrue(same["same_people"])
            later = json.loads(read("/api/history/compare?other=0&year=150"))
            self.assertFalse(later["same_people"])
            self.assertTrue(later["only_here"])
            cells = json.loads(read("/api/world"))["cells"]
            for key in ("difference&other=0", "magic", "strain"):
                self.assertEqual(len(read(f"/api/history/layer?key={key}")), 4 * cells)
            self.assertTrue(json.loads(read("/api/history/events")))
            self.assertIsInstance(json.loads(read("/api/history/sites?kind=eruption")), list)
            send(action="rewind", year=120)
            wait(lambda s: s["year"] == 120 and not s["branching"])
            send(action="switch", branch=0)
            send(action="trigger", event=ERUPTION)                   # in the present: the next year is taken
            wait(lambda s: s["year"] == 201 and not s["playing"])
            send(action="drop", branch=1)
            self.assertEqual(len(json.loads(read("/api/history/status"))["branches"]), 1)
        finally:
            server.shutdown()
            server.server_close()

    def test_close_while_starting(self):
        runner = Runner(self.scenario, Bundle(self.folder))
        runner.control({"action": "play"})
        runner.control({"action": "reset", "seed": 3})
        runner.close()
        self.assertFalse(runner.thread.is_alive())


if __name__ == "__main__":
    unittest.main()
