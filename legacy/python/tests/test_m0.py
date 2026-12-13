"""M0 checks. Run from the histsim folder:  .venv/Scripts/python -m unittest discover -s tests -t ."""

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

from histsim import layers, scenario
from histsim.bundle import Bundle, BundleError
from histsim.server import make_server
from tests import fixture

POC = scenario.ROOT / "scenarios" / "poc.toml"


class ScenarioTests(unittest.TestCase):
    def test_default_scenario_loads(self):
        s = scenario.load(POC)
        self.assertEqual([x["id"] for x in s.species], ["human", "highland", "forest"])
        self.assertTrue(s.magic["enabled"])

    def load_text(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "s.toml"
            path.write_text(text, encoding="utf-8")
            return scenario.load(path)

    def test_one_species_and_no_magic(self):
        s = self.load_text('[world]\nbundle="worlds/x"\n[magic]\nenabled=false\n[[species]]\nid="a"\n'
                           'temperature_c=[0,1,2,3]\nrain_mm=[0,1,2,3]\nelevation_m=[0,1,2,3]\nsounds="a b c d e"\n')
        self.assertEqual(len(s.species), 1)
        self.assertFalse(s.magic["enabled"])

    def test_a_world_built_otherwise_is_noticed(self):
        s = scenario.load(POC)
        self.assertEqual(scenario.differences(s, dict(s.build)), [])
        self.assertEqual(len(scenario.differences(s, {**s.build, "seed": 1})), 1)

    def test_mistakes_are_reported(self):
        good = POC.read_text(encoding="utf-8")
        for old, new in (("abundance = 0.5", "abundance = 7"), ("time_myr = 300", "time_myr = 305"),
                         ('origin = "per_species"', 'origin = "some"'), ("snapshot_every", "snapshot_evry"),
                         ('id = "forest"', 'id = "human"'), ("[-8, 8, 26, 36]", "[8, -8, 26, 36]"),
                         ("eruption = 5.0", "erupton = 5.0"), ("lifespan = 60", "lifespan = 0"),
                         ("[100, 500, 2000, 4500]", "[-100, 500, 2000, 4500]"),
                         ("history_cells = 20000", "history_cells = 0")):
            with self.subTest(new=new), self.assertRaises(scenario.ScenarioError):
                self.assertIn(old, good)
                self.load_text(good.replace(old, new))


class BundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = fixture.make(Path(self.temp.name) / "world")

    def tearDown(self):
        self.bundle = None
        try:
            self.temp.cleanup()
        except PermissionError:
            pass

    def test_sound_bundle(self):
        self.assertEqual(Bundle(self.folder).check(), [])

    def test_truncated_array_is_refused(self):
        (self.folder / "lat.bin").write_bytes(b"1234")
        with self.assertRaises(BundleError):
            Bundle(self.folder)

    def test_river_cycle_is_found(self):
        down = np.fromfile(self.folder / "river_to.bin", "<i4")
        a = int(np.flatnonzero(down >= 0)[0])
        down[down[a]] = a
        down.tofile(self.folder / "river_to.bin")
        self.assertIn("river_to contains a cycle", Bundle(self.folder).check())

    def test_layers(self):
        bundle = Bundle(self.folder)
        for layer in layers.catalogue(bundle):
            with self.subTest(layer=layer["key"]):
                self.assertEqual(layers.values(bundle, layer["key"]).shape, (bundle.cells,))
        self.assertLess(layers.totals(bundle, mask=0), layers.totals(bundle, mask=15))
        for wrong in ({"case": -1}, {"mask": -1}):
            with self.assertRaises(ValueError):
                layers.totals(bundle, **wrong)
        for bad in ({"key": "nope"}, {"key": "temp_c", "month": 12}, {"key": "capacity", "mask": 16}):
            with self.assertRaises(ValueError):
                layers.values(bundle, **bad)

    def test_server(self):
        server = make_server(scenario.load(POC), Bundle(self.folder), port=0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            read = lambda path: urllib.request.urlopen(base + path, timeout=10).read()
            world = json.loads(read("/api/world"))
            self.assertEqual(world["name"], "fixture")
            self.assertEqual(len(read("/api/layer?key=temp_c&month=3")), 4 * world["cells"])
            self.assertIn(b"<canvas", read("/"))
            for path, status in (("/api/layer?key=temp_c&month=40", 400), ("/api/cell?id=-5", 400),
                                 ("/../scenarios/poc.toml", 404)):
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    read(path)
                self.assertEqual(caught.exception.code, status)
                caught.exception.close()
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(urllib.request.Request(base + "/api/world", headers={"Host": "evil.example"}), timeout=10)
            caught.exception.close()
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
