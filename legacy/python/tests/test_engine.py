"""The whole run together, on the made-up world, and the viewer's history requests."""

import json
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.server import make_server
from histsim.sim.engine import Simulation
from tests import fixture

POC = scenario.ROOT / "scenarios" / "poc.toml"


class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.folder = fixture.make(Path(cls.temp.name) / "world")
        cls.scenario = scenario.load(POC)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.temp.cleanup()
        except PermissionError:
            pass

    def test_same_seed_same_history(self):
        runs = []
        for seed in (1, 1, 2):
            sim = Simulation(self.scenario, Bundle(self.folder), seed)
            sim.run(300)
            runs.append(sim.digest())
        self.assertEqual(runs[0], runs[1])
        self.assertNotEqual(runs[0], runs[2])

    def test_frames_and_languages(self):
        sim = Simulation(self.scenario, Bundle(self.folder))
        sim.run(120)
        self.assertEqual(sorted(sim.frames), [0, 50, 100])
        frame = sim.frames[100]
        self.assertTrue(np.array_equal(frame["language"] >= 0, frame["pop"] > 0))
        self.assertTrue(np.array_equal(sim.comm >= 0, sim.peoples.pop > 0))
        self.assertTrue(frame["summary"]["languages"])

    def test_viewer_requests(self):
        server = make_server(self.scenario, Bundle(self.folder), port=0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}"

        def read(path):
            return urllib.request.urlopen(base + path, timeout=20).read()

        def send(body, **headers):
            headers = {"Content-Type": "application/json", "X-Histsim": "1", **headers}
            request = urllib.request.Request(base + "/api/history/control", json.dumps(body).encode(), headers)
            return json.loads(urllib.request.urlopen(request, timeout=20).read())

        def refused(call, status):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                call()
            self.assertEqual(caught.exception.code, status)
            caught.exception.close()

        try:
            refused(lambda: read("/api/history/layer?key=people"), 400)
            refused(lambda: send({"action": "play"}, **{"X-Histsim": "0"}), 403)
            refused(lambda: send({"action": "play"}, Origin="http://evil.example"), 403)
            refused(lambda: send({"action": "fly"}), 400)
            send({"action": "step", "years": 100})
            for _ in range(300):
                status = json.loads(read("/api/history/status"))
                if not status["playing"] and status["year"] == 100:
                    break
                time.sleep(0.1)
            self.assertEqual(status["year"], 100, status)
            self.assertIsNone(status["error"])
            cells = json.loads(read("/api/world"))["cells"]
            for key in ("people", "species", "language", "farming", "farmed_since"):
                self.assertEqual(len(read(f"/api/history/layer?key={key}&year=50")), 4 * cells)
            living = json.loads(read("/api/history/languages"))
            self.assertTrue(living)
            table = json.loads(read(f"/api/history/words?ids={living[0]['id']}&count=10"))
            self.assertEqual(len(table["languages"][0]["words"]), 10)
            self.assertTrue(json.loads(read("/api/history/tree")))
            people = np.frombuffer(read("/api/history/layer?key=people"), "<f4")
            cell = int(np.nanargmax(people))
            self.assertTrue(json.loads(read(f"/api/history/place?cell={cell}"))["groups"])
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
