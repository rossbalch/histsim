"""The viewer's economy, climate and characters requests, with the parts on and off."""

import dataclasses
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
from tests import fixture

POC = scenario.ROOT / "scenarios" / "poc.toml"
YEARS = 1400


class Viewer:
    def __init__(self, sc, folder):
        self.server = make_server(sc, Bundle(folder), port=0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def read(self, path):
        return urllib.request.urlopen(self.base + path, timeout=60).read()

    def json(self, path):
        return json.loads(self.read(path))

    def run(self, years):
        request = urllib.request.Request(self.base + "/api/history/control", json.dumps({"action": "step", "years": years}).encode(),
                                         {"Content-Type": "application/json", "X-Histsim": "1"})
        urllib.request.urlopen(request, timeout=20).read()
        for _ in range(1800):
            status = self.json("/api/history/status")
            if not status["playing"] and status["year"] >= years:
                return status
            time.sleep(0.1)
        raise AssertionError("the history did not finish")

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class ViewerParts(unittest.TestCase):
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

    def test_parts_on_before_anyone_has_settled(self):
        """The made-up world is too small for settlements: every request still answers."""
        v = Viewer(self.scenario, self.folder)
        try:
            v.run(100)
            self.assertEqual(len(v.read("/api/history/wealth")), 4 * v.json("/api/world")["cells"])
            self.assertTrue(v.json("/api/history/economy")["enabled"])
            self.assertTrue(v.json("/api/history/climate")["enabled"])
            self.assertEqual(v.json("/api/history/cards")["cards"], [])
            life = v.json("/api/history/life")
            self.assertEqual(life["year"], 100)
            for part in ("hazards", "disease", "institutions"):
                self.assertIn("enabled", life[part])
            self.assertEqual(v.json("/api/history/life?year=50")["year"], 50)
        finally:
            v.close()


@unittest.skipUnless((scenario.ROOT / "worlds" / "poc").exists(), "needs the exported poc world")
class ViewerWithData(unittest.TestCase):
    def test_parts_on(self):
        sc = scenario.load(POC)
        v = Viewer(sc, scenario.ROOT / "worlds" / "poc")
        try:
            world = v.json("/api/world")
            self.assertTrue(world["scenario"]["economy"] and world["scenario"]["climate"] and world["scenario"]["characters"])
            v.run(YEARS)
            cells = world["cells"]
            wealth = np.frombuffer(v.read("/api/history/wealth"), "<f4")
            self.assertEqual(len(wealth), cells)
            self.assertTrue(np.isfinite(wealth).any())
            self.assertTrue(np.nanmin(wealth) >= 0 and np.nanmax(wealth) <= 1)
            self.assertEqual(len(v.read("/api/history/wealth?year=100")), 4 * cells)
            table = v.json("/api/history/economy")
            self.assertTrue(table["enabled"] and table["techs"])
            self.assertTrue(all({"name", "age", "places", "first"} <= set(t) for t in table["techs"]))
            self.assertTrue(any(t["first"] for t in table["techs"]))
            then = v.json("/api/history/economy?year=100")
            self.assertEqual(then["year"], 100)
            self.assertLessEqual(max(t["places"] for t in then["techs"]), then["places"])
            for t in then["techs"]:
                self.assertTrue(t["first"] is None or t["first"]["year"] <= 100)
            net = v.json("/api/history/network")
            self.assertTrue(net["places"])
            if net["places"]:
                e = v.json(f"/api/history/place_economy?settlement={net['places'][0]['id']}")
                self.assertTrue(0 <= e["wealth"] <= 1 and e["techs"] <= e["of"] and len(e["goods"]) <= 3)
            life = v.json("/api/history/life?year=1000")
            self.assertEqual(life["year"], 1000)
            self.assertEqual(len(life["disease"]["series"]["years"]), len(life["disease"]["series"]["plague"]))
            if life["institutions"]["enabled"]:
                self.assertTrue(all(r["count"] == len(r["known"]) for r in life["institutions"]["realms"]))
            c = v.json("/api/history/climate")
            self.assertTrue(c["enabled"] and c["series"][0][0] == 0 and c["series"][-1][0] == c["year"])
            self.assertEqual(c["year"], YEARS)
            self.assertEqual(v.json("/api/history/climate?year=100")["year"], 100)
            cards = v.json("/api/history/cards?most=5")
            self.assertTrue(cards["enabled"])
            self.assertLessEqual(len(cards["cards"]), 5)
            if cards["cards"]:                                # (few have earned a card by year 1400)
                cid = cards["cards"][0]["id"]
                one = v.json(f"/api/history/card?id={cid}")
                self.assertEqual(one["id"], cid)
                self.assertIn("motto", one)
                self.assertIn("motto", cards["cards"][0])
                if one["motto"]:
                    self.assertTrue(one["motto"]["text"] and one["motto"]["gloss"])
                svg = v.read(f"/api/history/portrait?id={cid}&size=100")
                self.assertTrue(svg.lstrip().startswith(b"<svg"))
                self.assertEqual(svg, v.read(f"/api/history/portrait?id={cid}&size=100"))
        finally:
            v.close()


@unittest.skipUnless((scenario.ROOT / "worlds" / "poc").exists(), "needs the exported poc world")
class ViewerRegimesAndPast(unittest.TestCase):
    """Regimes, treasuries and the strip; and a past year's economy and cards, re-run to that year."""

    def test_regimes_and_past_year(self):
        sc = scenario.load(POC)
        v = Viewer(sc, scenario.ROOT / "worlds" / "poc")
        try:
            self.assertTrue(v.json("/api/world")["scenario"]["politics"])
            v.run(YEARS)
            cells = v.json("/api/world")["cells"]
            realms = v.json("/api/history/realms")
            self.assertTrue(all({"regime", "regime_label", "ruler_title", "stance", "stance_label"} <= set(r) for r in realms))
            if realms:                                       # (few realms have risen by year 1400)
                now = v.json(f"/api/history/realm?id={realms[0]['id']}")
                for k in ("regime", "ruler_title", "stance", "treasury", "income_year", "debt", "debt_limit", "regime_log"):
                    self.assertIn(k, now)
                self.assertGreaterEqual(now["debt"], 0)
            self.assertEqual(len(v.read("/api/history/regime_layer")), 4 * cells)
            strip = v.json("/api/history/regimes")
            self.assertTrue(strip["enabled"] and strip["years"][-1] == YEARS)
            self.assertEqual(sum(r["now"] for r in strip["regimes"]), len(realms))
            self.assertTrue(all(len(r["counts"]) == len(strip["years"]) for r in strip["regimes"]))
            Y = [f for f in v.json('/api/history/status')['frames'] if f < YEARS][-2]
            # a past year: the realm panel's money, the wealth layer, technologies and cards as they stood then
            then = v.json(f"/api/history/regimes?year={Y}")
            self.assertEqual(then["year"], Y)
            before = v.json(f"/api/history/realms?year={Y}")
            if before:
                old = v.json(f"/api/history/realm?id={before[0]['id']}&year={Y}")
                self.assertEqual(old["year"], Y)
                self.assertTrue(old["regime"] and "treasury" in old and old["regime_log"][-1][0] <= Y)
            self.assertEqual(len(v.read(f"/api/history/regime_layer?year={Y}")), 4 * cells)
            wealth = np.frombuffer(v.read(f"/api/history/wealth?year={Y}"), "<f4")
            self.assertEqual(len(wealth), cells)
            self.assertTrue(np.isfinite(wealth).any())
            table = v.json(f"/api/history/economy?year={Y}")
            self.assertEqual(table["year"], Y)
            self.assertFalse(table["now"])
            self.assertLessEqual(max(t["places"] for t in table["techs"]), table["places"])
            cards = v.json(f"/api/history/cards?year={Y}&most=50")
            self.assertTrue(cards["enabled"] and all(c["born"] <= Y for c in cards["cards"]))
            self.assertEqual(cards["year"], Y)
            # the same past year again is the cached re-run, and gives the same answer
            self.assertEqual(wealth.tobytes(), v.read(f"/api/history/wealth?year={Y}"))
        finally:
            v.close()


class ViewerPartsOff(unittest.TestCase):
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

    def test_parts_off(self):
        off = dataclasses.replace(self.scenario, economy={"enabled": False, "rate": 1.0}, climate=None, characters=None)
        v = Viewer(off, self.folder)
        try:
            world = v.json("/api/world")
            self.assertFalse(world["scenario"]["economy"] or world["scenario"]["climate"] or world["scenario"]["characters"])
            v.run(100)
            self.assertFalse(v.json("/api/history/economy")["enabled"])
            self.assertFalse(v.json("/api/history/climate")["enabled"])
            self.assertEqual(v.json("/api/history/cards"), {"enabled": False, "cards": []})
            self.assertFalse(v.json("/api/history/card?id=0")["enabled"])
            self.assertFalse(v.json("/api/history/place_economy?settlement=0")["enabled"])
            for path in ("/api/history/wealth", "/api/history/portrait?id=0"):
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    v.read(path)
                self.assertEqual(caught.exception.code, 400)
                caught.exception.close()
        finally:
            v.close()


if __name__ == "__main__":
    unittest.main()
