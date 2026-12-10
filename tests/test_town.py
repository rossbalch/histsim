"""Settlement plans: the drawing (townplan), what the history makes of a settlement (townview) and the viewer's page."""

import unittest
import urllib.error
import xml.dom.minidom

from histsim import scenario, townplan, townview
from tests.test_viewer_economy import Viewer

LAYERS = ("title", "streets", "quarters", "places", "scale", "contours", "shading", "woods")


def spec(**more) -> dict:
    return dict(dict(name="Tarn <&> Co", seed=7, population=2500, temp=11, rain=800, relief="hills", wooded=0.3,
                     tradition="lanes", river=True, walls=True, capital=True,
                     words=["Alda", "Brun", "Cor", "Dun", "Esk", "Fal", "Gor", "Hul"]), **more)


class Drawing(unittest.TestCase):
    def parse(self, **more):
        return xml.dom.minidom.parseString(townplan.draw(spec(**more))).documentElement

    def classes(self, root):
        return {c for e in root.getElementsByTagName("*") for c in e.getAttribute("class").split()}

    def test_every_layer_can_be_found(self):
        root = self.parse()
        found = self.classes(root)
        for name in LAYERS:
            self.assertIn(f"l-{name}", found)
        self.assertIn("Tarn <&> Co", "".join(t.firstChild.nodeValue for t in root.getElementsByTagName("text")
                                             if t.firstChild and t.firstChild.nodeValue))

    def test_the_same_town_is_drawn_the_same(self):
        self.assertEqual(townplan.draw(spec()), townplan.draw(spec()))

    def test_old_streets_stay_as_a_town_grows_and_dwindles(self):
        for tradition in ("lanes", "grid", "rings"):
            with self.subTest(tradition=tradition):
                laid = []
                for people, peak in ((300, 300), (2500, 2500), (400, 2500)):
                    plan = townplan.Plan(spec(population=people, peak=peak, tradition=tradition, walls=False, capital=False))
                    plan.build()
                    laid.append((plan, {tuple(pts.round(1).ravel()) for pts, _, _ in plan.roads}))
                (village, first), (town, grown), (_, dwindled) = laid
                self.assertLessEqual(first, grown)                  # every street of the village is in the town
                self.assertGreater(len(grown), len(first))
                self.assertEqual(dwindled, grown)                   # and the town's are left when its people go
                self.assertEqual(village.river_line.tolist(), town.river_line.tolist())

    def test_every_kind_of_ground_and_building(self):
        for relief, temp, rain, tradition, more in (
                ("plain", 25, 2200, "rings", {"wetland": True}), ("mountain", 6, 900, "lanes", {}),
                ("canyon", 24, 120, "courts", {"coast": 180}), ("dunes", 28, 60, "courts", {"oasis": True, "river": False}),
                ("cavern", 8, 600, "lanes", {}), ("plain", -15, 200, "domes", {"coast": 200, "population": 120}),
                ("plain", 1, 500, "halls", {"coast": 90, "population": 300}), ("hills", 18, 900, "grid", {})):
            with self.subTest(relief=relief, tradition=tradition):
                self.parse(relief=relief, temp=temp, rain=rain, tradition=tradition, **more)


WORLD = scenario.ROOT / "worlds" / "poc"          # (the made-up test world is too small for anyone to settle)


@unittest.skipUnless(WORLD.is_dir(), "the proof-of-concept world is not built here")
class FromAHistory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sc = scenario.load(scenario.ROOT / "scenarios" / "poc.toml")
        cls.viewer = Viewer(sc, WORLD)
        cls.viewer.run(1200)
        cls.places = cls.viewer.json("/api/history/network")["places"]

    @classmethod
    def tearDownClass(cls):
        cls.viewer.close()

    def test_a_settlement_has_a_plan(self):
        self.assertTrue(self.places, "the test history founded no settlements")
        places = sorted(self.places, key=lambda p: -p["size"])
        for place in (places[0], places[len(places) // 2], places[-1]):
            with self.subTest(place=place["id"]):
                town = self.viewer.json(f"/api/history/town?settlement={place['id']}")
                self.assertEqual(town["id"], place["id"])
                self.assertAlmostEqual(town["people"], place["size"], delta=2)
                self.assertLessEqual(town["drawn"], townview.MOST)
                self.assertGreaterEqual(town["peak"] + 1, town["people"])
                self.assertLessEqual(town["founded"], town["year"])
                if place["name"]:
                    self.assertEqual(town["name"], place["name"])
                self.assertEqual(xml.dom.minidom.parseString(town["svg"]).documentElement.tagName, "svg")

    def test_a_past_year_and_a_place_not_there(self):
        past = self.viewer.json("/api/history/network?year=800")["places"]
        if past:
            town = self.viewer.json(f"/api/history/town?settlement={past[0]['id']}&year=800")
            self.assertLessEqual(town["year"], 800)
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.viewer.read("/api/history/town?settlement=999999")
        self.assertEqual(caught.exception.code, 400)
        caught.exception.close()

    def test_the_page_is_served(self):
        self.assertIn(b"town.js", self.viewer.read("/town?id=1"))
        self.assertIn(b"history/town", self.viewer.read("/town.js"))


if __name__ == "__main__":
    unittest.main()
