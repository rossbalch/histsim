"""Region exports for a game (docs/archive/m5-design.md, Part D): the made-up fixture world (fast), then worlds/second with
realms (about a minute and a half, skipped when that world has not been exported)."""

import contextlib
import copy
import io
import time
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.dom import minidom

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.export_region import FILES, Region, export_files, export_zip
from histsim.sim.engine import Simulation
from tests import fixture

POC = scenario.ROOT / "scenarios" / "poc.toml"
SECOND = scenario.ROOT / "scenarios" / "second.toml"


def _check_files(test, files):
    test.assertEqual(sorted(files), sorted(FILES))
    for name, data in files.items():
        test.assertTrue(data, name)
        data.decode("utf-8")
    data = json.loads(files["region.json"])
    minidom.parseString(files["map.svg"])
    for name in FILES:
        if name.endswith(".md"):
            text = files[name].decode()
            test.assertTrue(text.startswith("# "), name)
            test.assertNotIn("None", text.replace("Nonesuch", ""), name)
            test.assertNotIn("nan", text.split(), name)
    return data


class FixtureExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        folder = fixture.make(Path(cls.temp.name) / "world", volcano=True)
        cls.sim = Simulation(scenario.load(POC), Bundle(folder), 3)
        cls.sim.run(400)
        P = cls.sim.settlements
        ids = P.living_ids()
        if len(ids):
            row = int(P.row[ids[np.argmax(P.size[ids])]])
        else:
            row = int(np.argmax(cls.sim.peoples.pop.sum(axis=0)))
        cls.lat, cls.lon = float(cls.sim.world.lat[row]), float(cls.sim.world.lon[row])

    @classmethod
    def tearDownClass(cls):
        cls.sim = None
        cls.temp.cleanup()

    def test_files_deterministic_and_read_only(self):
        before = self.sim.digest()
        a = export_zip(self.sim, self.lat, self.lon, 1500)
        b = export_zip(self.sim, self.lat, self.lon, 1500)
        self.assertEqual(a, b)
        self.assertEqual(self.sim.digest(), before)
        with zipfile.ZipFile(io.BytesIO(a)) as z:
            names = z.namelist()
            self.assertEqual(names, sorted(names))
            files = {n.split("/", 1)[1]: z.read(n) for n in names}
            self.assertTrue(all(i.date_time == (1980, 1, 1, 0, 0, 0) for i in z.infolist()))
        data = _check_files(self, files)
        self.assertEqual(data["year"], self.sim.year)
        self.assertEqual(data["circle"]["radius_km"], 1500)

    def test_past_year(self):
        files = export_files(self.sim, self.lat, self.lon, 2000, year=120)
        data = _check_files(self, files)
        self.assertEqual(data["year"], 100)              # the latest recorded year not after the one asked for
        self.assertFalse(data["is_present"])
        self.assertTrue(all(x["year"] <= 100 for x in data["timeline"]))
        self.assertIn("100", files["README.md"].decode())

    def test_bad_requests(self):
        for args in ((self.lat, self.lon, 5), (self.lat, self.lon, 1e6), (95, 0, 300), ("a", 0, 300),
                     (self.lat, self.lon, float("nan"))):
            with self.assertRaises(ValueError):
                Region(self.sim, *args)
        with self.assertRaises(ValueError):
            Region(self.sim, self.lat, self.lon, 300, year=-4)

    def test_cli_refuses_a_bad_circle_before_running(self):
        from histsim.__main__ import main
        for extra in (["--lat", "95", "--lon", "0"], ["--lat", "10", "--lon", "0", "--radius", "5"],
                      ["--lat", "10", "--lon", "0", "--years", "0"]):
            start = time.time()
            with contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(main(["region", str(POC), *extra]), 2)
            self.assertIn("error", err.getvalue())
            self.assertLess(time.time() - start, 20)         # (the history of poc takes minutes)

    def test_unknown_event_type(self):
        sim = copy.deepcopy(self.sim)
        row = int(np.argmin(np.abs(sim.world.lat - self.lat) + np.abs(sim.world.lon - self.lon)))
        sim.events.log.append({"id": 10 ** 6, "type": "sundering", "year": sim.year - 10, "row": row,
                               "lat": self.lat, "lon": self.lon, "radius_km": 300.0, "size": 2,
                               "effects": {"deaths": 1234, "chasm_km": 40}, "name": "The Sundering of Test",
                               "ended": sim.year - 9})
        files = export_files(sim, self.lat, self.lon, 1500)
        data = _check_files(self, files)
        told = [x for x in data["timeline"] if x["source"] == f"event {10 ** 6}"]
        self.assertEqual(len(told), 1)
        self.assertIn("Sundering of Test", told[0]["text"])
        self.assertIn("Sundering of Test", files["timeline.md"].decode())


def _second_there() -> bool:
    try:
        return (scenario.load(SECOND).bundle / "manifest.json").exists()
    except Exception:
        return False


@unittest.skipUnless(_second_there(), "worlds/second has not been exported")
class RealmsExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sc = scenario.load(SECOND)
        cls.sim = Simulation(sc, Bundle(sc.bundle), 1)
        cls.sim.run(3700)
        P = cls.sim.settlements
        ids = P.living_ids()
        mid = int(P.row[ids[np.argsort(-P.size[ids])][min(8, len(ids) - 1)]])
        cls.sim.command({"type": "sundering", "row": mid, "size": 3, "how": "sink"})
        cls.sim.run(100)
        cls.slat, cls.slon = float(cls.sim.world.base.lat[mid]), float(cls.sim.world.base.lon[mid])
        ids = P.living_ids()
        row = int(P.row[ids[np.argmax(P.size[ids])]])
        cls.lat, cls.lon = float(cls.sim.world.lat[row]), float(cls.sim.world.lon[row])

    def test_present_and_past(self):
        before = self.sim.digest()
        files = export_files(self.sim, self.lat, self.lon, 400)
        data = _check_files(self, files)
        self.assertTrue(data["towns"] and data["realms"])
        self.assertEqual(len(data["rumours"]), len({x["source"] for x in data["rumours"]}))
        self.assertTrue(any(not x["true"] for x in data["rumours"]))
        self.assertTrue(data["coined_names"] and data["coined_names"][0]["people"])
        known = {str(n).lower() for n in self.sim.settlements.name if n}
        for lang in data["coined_names"]:
            for p in lang["places"]:
                self.assertNotIn(p["name"].lower(), known)
        years = [y for y, f in sorted(self.sim.frames.items()) if f["realms"] and f["realms"]["realms"]]
        past = years[len(years) // 2]
        old = export_files(self.sim, self.lat, self.lon, 400, year=past + 7)
        data = _check_files(self, old)
        self.assertEqual(data["year"], past)
        self.assertEqual(self.sim.digest(), before)

    def test_owners_replayed_from_the_annals_match_the_present(self):
        r = Region(self.sim, self.lat, self.lon, 400)
        r.present = False
        replayed = r._owners()
        held = {i: int(x) for i, x in enumerate(self.sim.realms.owner.tolist()) if x >= 0}
        living = set(self.sim.settlements.living_ids().tolist())
        self.assertEqual({i: x for i, x in replayed.items() if i in living}, {i: x for i, x in held.items()
                                                                              if i in living})

    def test_unknown_annal_kind(self):
        r = Region(self.sim, self.lat, self.lon, 400)
        record = {"id": 10 ** 6, "year": r.year - 3, "kind": "skies_split", "realms": [r.realms[0]["id"]],
                  "rulers": [], "faiths": [], "settlements": [r.towns[0]["id"]], "figures": {"chasm_km": 12},
                  "causes": [], "events": [], "why": None}
        text = r.sentence(record)
        self.assertTrue(text and r.town_name(r.towns[0]["id"]) in text, text)

    def test_a_sinking_is_told_once(self):
        r = Region(self.sim, self.slat, self.slon, 300)
        self.assertTrue(r.ruins)
        sunk = [e for e in r.events if e["type"] == "sundering"]
        self.assertTrue(sunk)
        told = [h for h in r.happened if not h.get("folded")]
        annal = {a["id"]: a for a in r.annals}
        for e in sunk:
            names = [h for h in told if h["source"] == f"event {e['id']}"]
            self.assertLessEqual(len(names), 1)
            twice = [h for h in told if h["source"].startswith("annal ")
                     and annal[int(h["source"].split()[1])]["kind"] == "sundered"
                     and e["id"] in annal[int(h["source"].split()[1])]["events"]]
            if names:
                self.assertEqual(twice, [])
        title = {e["id"]: r.event_name(e) for e in sunk}
        for t in r.ruins:
            if t.get("drowned") is not None and t.get("why"):
                self.assertFalse(any(n in t["why"] for n in title.values()), t["why"])
        for h in told:                                       # each town at most once in a "struck" line
            if h["source"].startswith("event ") and " struck " in h["text"]:
                towns = [r.town_name(t["id"]) for t in r.towns + r.ruins]
                for n in set(towns):
                    self.assertLessEqual(h["text"].count(n + " ("), 1, h["text"])
        files = export_files(self.sim, self.slat, self.slon, 300)
        _check_files(self, files)
        readme = files["README.md"].decode()
        self.assertNotIn(" 1 languages", readme)


if __name__ == "__main__":
    unittest.main()
