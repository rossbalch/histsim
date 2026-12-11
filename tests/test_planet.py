"""The planet options and the round-5 bundle fields (docs/reference/bundle-format.md): bundles without them load as before and read
as Earth; a bundle with them carries the options in its manifest and the arrays in the shapes the contract gives. The
exporter's own check of the options (defaults byte-equal, each option moving the world the right way) is
exporter/test-planet.mjs (node)."""

import gc
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from histsim import scenario
from histsim.bundle import EARTH_PLANET, Bundle, BundleError

WORLDS = scenario.ROOT / "worlds"
OLD = WORLDS / "second"                                     # made before the options: none of the new fields
NEW = {"wet": {"water_level": 0.8}, "tilted": {"tilt_deg": 40.0}, "large": {"radius_km": 9556.0},
       "poc2": {}, "second2": {}, "third2": {}}
NEW_KEYS = ("temp_states", "rain_states", "state_dt", "deposit_size", "shelf_depth_m")


@unittest.skipUnless((OLD / "manifest.json").is_file(), "worlds/second has not been exported")
class OldBundles(unittest.TestCase):
    def test_old_bundle_reads_as_earth(self):
        b = Bundle(OLD)
        self.assertEqual(b.planet["radius_km"], 6371)
        self.assertIsNone(b.planet["water_level"])
        self.assertAlmostEqual(b.planet["tilt_deg"], EARTH_PLANET["tilt_deg"])
        self.assertEqual(b.sea_level_m, 0.0)
        for key in NEW_KEYS:
            self.assertNotIn(key, b)

    def test_new_fields_read_and_checked(self):
        """A copy of the old bundle with the new fields added by hand: read in their shapes, checked, bad ones refused."""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            folder = Path(tmp) / "w"
            shutil.copytree(OLD, folder)
            man = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
            L = man["land_cells"]
            temp = np.fromfile(folder / "temp_c.bin", "<f4").reshape(12, -1)
            land = np.fromfile(folder / "land_cells.bin", "<i4")
            year = temp[:, land].mean(axis=0, dtype=np.float64).astype("<f4")
            dt = np.array([-3, 0, 2], "<f4")
            arrays = {"temp_states": np.stack([year - 3, year, year + 2]), "rain_states": np.full((3, L), 500, "<f4"),
                      "state_dt": dt, "deposit_size": np.linspace(0, 1, L, dtype="<f4"), "shelf_depth_m": np.full(L, 80, "<f4")}
            for key, a in arrays.items():
                a.astype("<f4").tofile(folder / f"{key}.bin")
                man["arrays"][key] = {"file": f"{key}.bin", "dtype": "float32", "shape": list(a.shape), "unit": "", "description": ""}
            man["planet"] = {"radius_km": 6371, "water_level": 0.75, "tilt_deg": 30.0}
            man["sea_level_m"] = 120.5
            (folder / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
            b = Bundle(folder)
            self.assertEqual(b["temp_states"].shape, (3, L))
            self.assertEqual(b["state_dt"].shape, (3,))
            self.assertEqual(b.planet["water_level"], 0.75)
            self.assertEqual(b.planet["tilt_deg"], 30.0)
            self.assertEqual(b.sea_level_m, 120.5)
            self.assertEqual(b.check(), [])
            del b
            gc.collect()                                   # (the memory maps let go of the files: Windows)
            # a state array with the wrong number of land rows is refused on loading
            np.zeros((3, L + 1), "<f4").tofile(folder / "rain_states.bin")
            man["arrays"]["rain_states"]["shape"] = [3, L + 1]
            (folder / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
            with self.assertRaises(BundleError):
                Bundle(folder)
            # and a 0 state that is not the bundle's own climate is a problem for check()
            arrays["rain_states"].tofile(folder / "rain_states.bin")
            man["arrays"]["rain_states"]["shape"] = [3, L]
            (year + 1).astype("<f4").tofile(folder / "temp_states.bin")
            man["arrays"]["temp_states"]["shape"] = [1, L]
            man["arrays"]["state_dt"]["shape"] = [3]
            (folder / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
            with self.assertRaises(BundleError):          # (1 state against 3 state_dt: the sizes disagree)
                Bundle(folder)


class NewWorlds(unittest.TestCase):
    """The re-exported and new worlds, where they have been exported."""

    def test_new_worlds(self):
        seen = 0
        for name, planet in NEW.items():
            folder = WORLDS / name
            if not (folder / "manifest.json").is_file():
                continue
            seen += 1
            with self.subTest(world=name):
                b = Bundle(folder)
                self.assertIn("planet", b.manifest)
                for key, value in planet.items():
                    self.assertAlmostEqual(b.planet[key], value, places=3)
                for key in NEW_KEYS:
                    self.assertIn(key, b)
                K = b["state_dt"].shape[0]
                self.assertGreaterEqual(K, 3)
                self.assertLessEqual(float(b["state_dt"].min()), -2.5)
                self.assertGreaterEqual(float(b["state_dt"].max()), 1.5)
                self.assertEqual(b["temp_states"].shape, (K, b.sizes["L"]))
                if planet.get("water_level"):
                    self.assertGreater(b.sea_level_m, 0)
                    self.assertLess(b["land_cells"].size / b.cells, 0.25)
                if planet.get("radius_km"):
                    self.assertAlmostEqual(float(b["area_km2"].sum(dtype=np.float64)) / (4 * np.pi * planet["radius_km"] ** 2), 1, places=2)
        if not seen:
            self.skipTest("no round-5 world has been exported yet")


if __name__ == "__main__":
    unittest.main()
