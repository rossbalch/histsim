"""The realm map's own requests: the headcount layer, the wars and troubles marks, and a society of one tile."""

import tempfile
import unittest
from pathlib import Path

import numpy as np

from histsim import scenario
from tests import fixture
from tests.test_viewer_economy import POC, Viewer


class AtlasRequests(unittest.TestCase):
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

    def test_atlas_requests(self):
        v = Viewer(self.scenario, self.folder)
        try:
            v.run(100)
            world = v.json("/api/world")
            for page in ("/atlas", "/atlas.js", "/atlas-export.js", "/lore.js"):   # the realm map and its export are served
                self.assertGreater(len(v.read(page)), 1000)
            heads = np.frombuffer(v.read("/api/history/layer?key=headcount&species=0&year=100"), np.float32)
            dense = np.frombuffer(v.read("/api/history/layer?key=people&species=0&year=100"), np.float32)
            self.assertEqual(heads.size, world["cells"])
            lived = ~np.isnan(heads)
            self.assertTrue(lived.any())
            self.assertTrue(np.array_equal(lived, ~np.isnan(dense)))         # the same cells, counted not per km²
            self.assertGreater(float(np.nansum(heads)), 0)

            network = v.json("/api/history/network?year=100")             # each place's share living under the mountain
            for place in network["places"]:
                self.assertTrue(0 <= place.get("under", 0) <= 1)

            marks = v.json("/api/history/marks?year=100")
            self.assertEqual(marks["year"], 100)
            self.assertIsInstance(marks["wars"], list)
            self.assertIsInstance(marks["troubles"], list)

            # a tile round the most peopled cell
            lat = np.frombuffer(v.read("/api/lat"), np.float32)
            lon = np.frombuffer(v.read("/api/lon"), np.float32)
            top = int(np.nanargmax(np.where(lived, heads, -1)))
            deg = 8.0
            lat0 = 90 - np.floor((90 - lat[top]) / deg) * deg
            lon0 = -180 + np.floor((lon[top] + 180) / deg) * deg
            s = v.json(f"/api/history/society?lat={lat0}&lon={lon0}&deg={deg}&year=100")
            self.assertGreater(s["people"], 0)
            self.assertEqual(len(s["folk"]), 5)
            for p in s["folk"]:
                self.assertTrue(p["svg"].startswith("<svg"))
                self.assertTrue(p["trade"])
                self.assertGreater(p["years"], 0)
            again = v.json(f"/api/history/society?lat={lat0}&lon={lon0}&deg={deg}&year=100")
            self.assertEqual([p["name"] for p in again["folk"]], [p["name"] for p in s["folk"]])   # the same people
            with self.assertRaises(Exception):
                v.read(f"/api/history/society?lat={lat0}&lon={lon0}&deg=90")            # too large a tile
        finally:
            v.close()


if __name__ == "__main__":
    unittest.main()
