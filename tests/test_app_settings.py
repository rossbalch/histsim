"""The app's settings (docs/app-plan.md, Phase A1 to A3): scenarios from data and back to TOML, the settings schema
and the presets."""

import json
import tomllib
import unittest

from histsim import scenario as S
from histsim import settings

FILES = sorted((S.ROOT / "scenarios").glob("*.toml"))


def _minimal() -> dict:
    return {"world": {"bundle": "worlds/x"}, "species": [{"id": "a", "temperature_c": [0, 1, 2, 3],
                                                           "rain_mm": [0, 1, 2, 3], "elevation_m": [0, 1, 2, 3],
                                                           "sounds": "p t k a i"}]}


class ScenariosAsData(unittest.TestCase):
    def test_every_example_round_trips(self):
        for f in FILES:
            raw = S.read(f)
            back = tomllib.loads(S.dumps(raw, "a comment\nover two lines"))
            self.assertEqual(back, raw, f.name)
            self.assertEqual(S.from_dict(back, f), S.load(f), f.name)

    def test_from_dict_checks_as_load_does(self):
        data = _minimal()
        data["time"] = {"years": "many"}
        with self.assertRaises(S.ScenarioError):
            S.from_dict(data)
        with self.assertRaises(S.ScenarioError):
            S.from_dict({**_minimal(), "nonsense": {}})

    def test_bundle_is_relative_to_the_base(self):
        sc = S.from_dict(_minimal(), base=S.ROOT / "worlds")
        self.assertEqual(sc.bundle, (S.ROOT / "worlds" / "worlds" / "x").resolve())

    def test_planet_options(self):
        data = _minimal()
        data["world"]["build"] = {"water": 0.8, "radius_km": 9556, "tilt_deg": 40}
        sc = S.from_dict(data)
        self.assertEqual((sc.build["water"], sc.build["radius_km"], sc.build["tilt_deg"]), (0.8, 9556, 40))
        self.assertNotIn("water", S.from_dict(_minimal()).build)        # (only when given: old worlds unchanged)
        data["world"]["build"] = {"tilt_deg": 75}
        with self.assertRaises(S.ScenarioError):
            S.from_dict(data)
        from histsim.__main__ import export_command
        command = export_command(sc)
        self.assertEqual(command[command.index("--water") + 1], "0.8")
        self.assertEqual(command[command.index("--tilt") + 1], "40")


class Schema(unittest.TestCase):
    def _fields(self):
        return {(sec["id"], f["key"]): f for sec in settings.SECTIONS for f in sec["fields"]}

    def test_every_setting_the_examples_use_is_described(self):
        fields, species = self._fields(), {f["key"] for f in settings.SPECIES}

        def walk(table, where):
            for key, value in table.items():
                if key == "species" and not where:
                    for entry in value:
                        self.assertLessEqual(set(entry), species | {"seafaring"}, entry["id"])
                elif isinstance(value, dict) and (f"{where}.{key}" if where else key) in {s["id"] for s in settings.SECTIONS}:
                    walk(value, f"{where}.{key}" if where else key)
                elif isinstance(value, dict) and key in ("world",):
                    walk(value, key)
                elif where and key not in ("bundle",) and not (where == "peoples" and key == "fantasy"):
                    self.assertIn((where, key), fields, f"{where}.{key}")
        for f in FILES:
            walk(S.read(f), "")

    def test_defaults_are_what_the_engine_takes(self):
        bare = S.from_dict(_minimal())
        data = _minimal()
        for sec in settings.SECTIONS:
            table = data
            for part in sec["id"].split("."):
                table = table.setdefault(part, {})
            for f in sec["fields"]:
                if f["default"] is not None:
                    table[f["key"]] = f["default"]
        full = S.from_dict(data)
        for name in ("build", "time", "magic", "farming", "trade", "seafaring", "kingdoms", "mining", "economy",
                     "climate", "characters", "politics", "landchange", "languages", "looks_pace"):
            self.assertEqual(getattr(full, name), getattr(bare, name), name)
        self.assertEqual(full.events["director"], bare.events["director"])
        for key in ("hazards", "disease"):
            self.assertEqual(getattr(full, key)["enabled"], getattr(bare, key)["enabled"])
        # and a species with every described default is the species with none
        entry = dict(_minimal()["species"][0])
        for f in settings.SPECIES:
            if f["default"] is not None and f["key"] not in entry:
                entry[f["key"]] = f["default"]
        self.assertEqual(S.from_dict({**_minimal(), "species": [entry]}).species, bare.species)

    def test_ranges_are_accepted(self):
        for sec in settings.SECTIONS:
            for f in sec["fields"]:
                if f["kind"] not in ("int", "number", "climate", "seed") or "min" not in f:
                    continue
                for value in (f["min"], f["max"]):
                    data = _minimal()
                    table = data
                    for part in sec["id"].split("."):
                        table = table.setdefault(part, {})
                    table[f["key"]] = value
                    if sec["id"] == "world.build" and f["key"] == "sim_cells":
                        continue          # (checked by the exporter against the detail cells)
                    try:
                        S.from_dict(data)
                    except S.ScenarioError as error:
                        self.fail(f"{sec['id']}.{f['key']} = {value}: {error}")

    def test_needs_name_switches(self):
        fields = self._fields()
        for f in fields.values():
            if "needs" in f:
                where, key = f["needs"].rsplit(".", 1)
                self.assertEqual(fields[(where, key)]["kind"], "switch", f["needs"])

    def test_schema_is_plain_data(self):
        json.dumps(settings.schema())
        json.dumps(settings.presets())


class Presets(unittest.TestCase):
    def test_a_new_world_is_a_valid_scenario(self):
        for planet in settings.PLANETS:
            data = settings.new_world(planet["id"])
            data["world"]["bundle"] = "worlds/new"
            sc = S.from_dict(data)
            self.assertTrue(sc.kingdoms["enabled"] and sc.characters["enabled"] and sc.economy["enabled"])
            self.assertEqual(len(sc.species), 3)

    def test_planet_presets_match_their_example_worlds(self):
        for planet in settings.PLANETS:
            manifest = S.ROOT / "worlds" / planet["world"] / "manifest.json"
            if not manifest.exists():
                continue
            m = json.loads(manifest.read_text(encoding="utf-8"))
            built, options = m["generator"], m["generator"].get("planet_options", {})
            build = settings.planet_build(planet["id"])
            for key in ("seed", "continents", "time_myr", "history_cells", "detail_cells", "sim_cells"):
                self.assertAlmostEqual(build[key], built[key], msg=f"{planet['id']} {key}")
            for key, option in (("water", "water"), ("radius_km", "radius_km"), ("tilt_deg", "tilt_deg")):
                self.assertEqual(build.get(key), options.get(option), f"{planet['id']} {key}")

    def test_species_templates_are_valid(self):
        for t in settings.SPECIES_TEMPLATES:
            S.from_dict({"world": {"bundle": "x"}, "species": [t["species"]]})


if __name__ == "__main__":
    unittest.main()
