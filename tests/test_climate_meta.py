"""The climate controls in the bundle and the scenario (round 6; docs/reference/bundle-format.md, "Climate controls"): bundles
without manifest "climate" read as the controls at 0; a bundle with it reads it back and check() refuses a malformed one;
the scenario's [world.build] temperature, rainfall and climate_shape are parsed and passed to the exporter. The
exporter's own check (defaults byte-equal, each control moving the world the right way, the random draws) is
exporter/test-climate.mjs (node)."""

import gc
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from histsim import scenario
from histsim.__main__ import export_command
from histsim.bundle import DEFAULT_CLIMATE, Bundle

WORLDS = scenario.ROOT / "worlds"
OLD = WORLDS / "second"
SCENARIOS = scenario.ROOT / "scenarios"


@unittest.skipUnless((OLD / "manifest.json").is_file(), "worlds/second has not been exported")
class BundleClimate(unittest.TestCase):
    def test_old_bundle_reads_controls_at_zero(self):
        b = Bundle(OLD)
        self.assertEqual(b.climate, DEFAULT_CLIMATE)
        self.assertNotIn("climate", b.manifest)

    def test_climate_read_and_checked(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            folder = Path(tmp) / "w"
            shutil.copytree(OLD, folder)
            man = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
            good = {"temperature": -0.587, "rainfall": 0.3, "drawn": {"temperature": -0.587, "rainfall": None},
                    "greenhouse_wm2": -20.654, "precip_scale": 1.5157, "shape": 1.5}
            man["climate"] = good
            (folder / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
            b = Bundle(folder)
            self.assertEqual(b.climate, good)
            self.assertEqual(b.check(), [])
            del b
            gc.collect()
            for bad in ({**good, "temperature": 1.4}, {**good, "drawn": {"temperature": 0.2, "rainfall": None}},
                        {key: value for key, value in good.items() if key != "precip_scale"}):
                man["climate"] = bad
                (folder / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
                b = Bundle(folder)
                self.assertTrue(any("climate" in p for p in b.check()), bad)
                del b
                gc.collect()


class ScenarioClimate(unittest.TestCase):
    def write(self, folder: Path, build: str) -> Path:
        path = folder / "s.toml"
        text = (SCENARIOS / "fifth.toml").read_text(encoding="utf-8")       # (fifth.toml with the lines added to its build)
        anchor = "sim_cells = 120000"
        self.assertIn(anchor, text)
        path.write_text(text.replace(anchor, f"{anchor}\n{build}", 1), encoding="utf-8")
        return path

    def test_keys_parsed_and_passed(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = scenario.load(self.write(Path(tmp), 'temperature = -0.85\nrainfall = "random"\nclimate_shape = 2'))
            self.assertEqual((s.build["temperature"], s.build["rainfall"], s.build["climate_shape"]), (-0.85, "random", 2))
            command = export_command(s)
            self.assertEqual(command[command.index("--temperature") + 1], "-0.85")
            self.assertEqual(command[command.index("--rainfall") + 1], "random")
            self.assertEqual(command[command.index("--climate-shape") + 1], "2")
            plain = scenario.load(self.write(Path(tmp), ""))
            self.assertNotIn("temperature", plain.build)        # (left out: the build, and the export, as before)
            self.assertNotIn("--temperature", export_command(plain))
            self.assertEqual(scenario.differences(plain, dict(plain.build)), [])
            for bad in ("temperature = 1.5", 'rainfall = "wet"', "climate_shape = 0"):
                with self.assertRaises(scenario.ScenarioError):
                    scenario.load(self.write(Path(tmp), bad))

    def test_climate_worlds(self):
        wanted = {"frost": (-0.85, 0), "boreal": (-0.4, 0.3), "hothouse": (0.8, 0.6), "dune": (0.8, -0.85),
                  "randomA": ("random", "random"), "randomB": ("random", "random")}
        for name, (t, r) in wanted.items():
            s = scenario.load(SCENARIOS / f"{name}.toml")
            self.assertEqual((s.build["temperature"], s.build["rainfall"]), (t, r), name)
            self.assertTrue(s.landchange["enabled"] and s.landchange["spread"] and s.landchange["drown"] and s.climate["anchor"], name)
            self.assertTrue(s.hazards["enabled"] and s.disease["enabled"], name)


if __name__ == "__main__":
    unittest.main()
