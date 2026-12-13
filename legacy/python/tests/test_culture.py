"""Dress, the arms of realms and the signs of faiths (sim/culture.py), and how they are drawn (emblems.py, portraits.py)."""

import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

from histsim import emblems, scenario
from histsim.bundle import Bundle
from histsim.export_faces import sheet
from histsim.portraits import draw
from histsim.sim import culture_tables as C
from histsim.sim.annals import Annals
from histsim.sim.culture import OPTIONS, SLOTS, Culture
from histsim.sim.engine import Simulation
from histsim.sim.looks import N
from histsim.sim.world import World

from . import fixture

POC = scenario.ROOT / "scenarios" / "poc.toml"
HOW = {"parted", "trade", "rule", "neighbours", "land", "dress", "fashion"}


def sound(svg: str) -> None:
    assert "nan" not in svg
    assert ET.fromstring(svg).tag == "{http://www.w3.org/2000/svg}svg"


class Run(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.bundle = Bundle(fixture.make(Path(cls.temp.name) / "world"))
        cls.sim = Simulation(scenario.load(POC), cls.bundle)
        cls.sim.run(400)

    @classmethod
    def tearDownClass(cls):
        cls.sim = cls.bundle = None
        cls.temp.cleanup()

    def test_every_people_has_a_whole_tradition(self):
        c, tongues = self.sim.culture, self.sim.tongues
        self.assertEqual(len(c.wear), len(tongues.l_name))
        for wear in c.wear:
            self.assertEqual(set(wear), set(SLOTS))
            for slot in SLOTS:
                self.assertIn(wear[slot], OPTIONS[slot], slot)
        self.assertGreater(len({(w["cut"], w["pattern"], w["colour"], w["head"]) for w in c.wear}), len(c.wear) // 3)

    def test_dress_never_touches_the_history(self):
        with mock.patch.object(Culture, "step", lambda *a, **k: None), \
                mock.patch.object(Culture, "found", lambda *a, **k: None):
            bare = Simulation(scenario.load(POC), self.bundle)
            bare.run(400)
        self.assertEqual(bare.digest(), self.sim.digest())
        self.assertEqual(bare.culture.wear, [])

    def test_a_history_repeats_and_its_dress_with_it(self):
        again = Simulation(scenario.load(POC), self.bundle)
        again.run(400)
        self.assertEqual(again.culture.state(), self.sim.culture.state())

    def test_a_fork_and_a_restore_keep_the_dress(self):
        fork = self.sim.fork(310)
        self.assertEqual(fork.year, 310)
        fork.run(90)
        self.assertEqual(fork.culture.state(), self.sim.culture.state())
        self.assertEqual(fork.digest(), self.sim.digest())
        back = self.sim.fork(self.sim.year)
        self.assertEqual(back.culture.state(), self.sim.culture.state())

    def test_a_new_people_dresses_as_its_parent_did_but_for_what_it_changed(self):
        c, tongues = self.sim.culture, self.sim.tongues
        checked = 0
        for lid, (born, parent) in enumerate(c.born):
            if parent < 0 or c.born[parent][0] >= born:
                continue
            mine, theirs = c.wear_of(lid, born), c.wear_of(parent, born - 1)
            parted = {x[1] for x in c.changes[lid] if x[0] == born and x[4] == "parted"}
            changed_at_birth = {x[1] for x in c.changes[lid] if x[0] == born}
            for slot in SLOTS:
                if slot not in changed_at_birth:
                    self.assertEqual(mine[slot], theirs[slot], (lid, slot))
            self.assertTrue(parted <= set(SLOTS))
            self.assertEqual(tongues.l_parent[lid], parent)
            checked += 1
        self.assertGreater(checked, 0)

    def test_each_change_has_a_recorded_cause(self):
        c = self.sim.culture
        for lid, log in enumerate(c.changes):
            years = [x[0] for x in log]
            self.assertEqual(years, sorted(years))
            for year, slot, old, new, how, source in log:
                self.assertIn(how, HOW)
                self.assertIn(new, OPTIONS[slot])
                self.assertNotEqual(old, new)
                if how in ("trade", "rule", "neighbours", "parted"):
                    self.assertTrue(0 <= source < len(c.wear))
        d = c.describe(0)
        self.assertTrue(d["ordinary"] and d["notable"] and d["history"])
        self.assertIn(self.sim.tongues.l_name[0], d["history"][0]["text"] + d["name"])

    def test_dress_in_words_reads_right(self):
        from histsim.sim.culture_words import ordinary_words
        wear = dict(self.sim.culture.wear_of(0), paint="cheek bars", paint_who="all", head="cap", head_who="all")
        text = ordinary_words(wear)
        self.assertIn("Everyone wears bars painted", text)
        self.assertIn("Everyone wears soft caps", text)

    def test_the_past_is_read_back(self):
        c = self.sim.culture
        lid = max(range(len(c.changes)), key=lambda l: len(c.changes[l]))
        log = c.changes[lid]
        self.assertTrue(log)
        year, slot, old, new, _, _ = log[-1]
        self.assertEqual(c.wear_of(lid, year)[slot], new)
        if not any(x[0] == year and x[1] == slot for x in log[:-1]):
            self.assertEqual(c.wear_of(lid, year - 1)[slot], old)
        self.assertIsNone(c.wear_of(len(c.wear) - 1, -1))

    def test_a_changed_land_is_read_again(self):
        c = self.sim.culture
        before = c.reach.copy()
        self.sim._reland(self.sim.world)
        np.testing.assert_array_equal(c.reach, before)
        self.assertEqual(c.rows.shape[1], self.sim.world.size)

    def test_people_are_drawn_in_their_peoples_dress(self):
        c = self.sim.culture
        arms = {"field": "root red", "division": "per bend", "field2": "deep blue",
                "charge": {"kind": "tower", "tint": "gold", "count": 1}, "chief": None, "quarter": None,
                "border": None, "mark": None}
        sign = {"kind": "stars", "field": "deep blue", "tint": "gold", "rings": 1}
        gen = np.random.default_rng(2)
        for lid in range(len(c.wear)):
            wear = c.wear_of(lid)
            for n, (sex, notable) in enumerate((("f", False), ("m", False), ("f", True), ("m", True))):
                svg = draw(gen.uniform(0, 1, N), key=lid * 4 + n, sex=sex, age=float(gen.uniform(0.1, 0.9)),
                           body=scenario.BODIES[lid % len(scenario.BODIES)], dress=wear, notable=notable,
                           arms=arms if notable else None, sign=sign if notable else None)
                sound(svg)

    def test_dress_leaves_the_face_alone(self):
        f, wear = np.full(N, 0.4), self.sim.culture.wear_of(0)
        plain, dressed = draw(f, key=11, sex="f", age=0.4), draw(f, key=11, sex="f", age=0.4, dress=wear)
        self.assertEqual(dressed, draw(f, key=11, sex="f", age=0.4, dress=wear))
        self.assertNotEqual(plain, dressed)
        pupil = lambda svg: svg[svg.rindex("<ellipse", 0, svg.index('fill="#0d0806"')):svg.index('fill="#0d0806"')]
        self.assertEqual(pupil(plain), pupil(dressed))  # (the eyes are where they were)

    def test_the_sheet_shows_dress_and_changes_nothing(self):
        before = self.sim.digest()
        page = sheet(self.sim, 2)
        self.assertIn("Dress by people", page)
        self.assertEqual(self.sim.digest(), before)


class StubTongues:
    l_name = ["Aram"]

    def family(self, lid):
        return 0


class Symbols(unittest.TestCase):
    """Arms and signs made from annals written by hand."""

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.world = World(Bundle(fixture.make(Path(cls.temp.name) / "world")))
        cls.row = int(np.flatnonzero(~cls.world.drowned)[0])

    @classmethod
    def tearDownClass(cls):
        cls.world = None
        cls.temp.cleanup()

    def setUp(self):
        realm = lambda i, name, meaning, parent=None: {
            "id": i, "name": name, "meaning": meaning, "species": 0, "lang_id": -1, "capital": 0, "first_capital": 0,
            "founded": 10, "ended": None, "parent": parent, "rulers": [i], "faith": 0, "titles": []}
        ruler = lambda i, name, meaning, zeal: {"id": i, "name": name, "meaning": meaning, "traits": {"zeal": zeal}}
        self.R = SimpleNamespace(
            annals=Annals(), happenings=None, owner=np.full(1, -1),
            realm_list=[realm(0, "Redwater", "red river"), realm(1, "Farwater", "far river", parent=0),
                        realm(2, "Stonehold", "big stone")],
            ruler_list=[ruler(0, "Asa", "snake", 0.9), ruler(1, "Bel", "dog", 0.1), ruler(2, "Cor", "tree", 0.1),
                        ruler(3, "Dun", "bird", 0.2), ruler(4, "Eth", "moon", 0.95)],
            belief=SimpleNamespace(faith=[{"name": "Starlit", "worships": "star", "parent": None},
                                          {"name": "Deep Starlit", "worships": "star", "parent": 0}]))
        self.places = SimpleNamespace(row=np.array([self.row]), name=["Ashford"])
        sc = SimpleNamespace(kingdoms={"enabled": True})
        self.c = Culture(self.world, sc, 1, StubTongues(), self.R, self.places)

    def write(self, year, kind, **what):
        self.R.annals.add(year, kind, **what)
        self.c._symbols(year)

    def test_a_realm_takes_arms_from_its_name_founder_land_and_faith(self):
        self.write(5, "faith_founded", faiths=[0], settlements=[0], figures={"why": "wonder", "worships": "star"})
        self.write(10, "realm_founded", realms=[0], rulers=[0], settlements=[0], figures={"how": "rose"})
        arms = self.c.arms_of(0)
        self.assertEqual(arms["field"], "root red")           # "red" in its name
        self.assertIn(arms["charge"]["kind"], {"river", "snake"} | {x[1] for x in C.LAND_CHARGES})
        self.assertEqual(arms["chief"]["kind"], "stars")        # a zealous founder keeps the faith of the stars
        story = self.c.arms_story(0)
        self.assertIn("Ashford", story[0]["text"])
        self.assertIn("red river", story[0]["text"])
        self.assertIn("Starlit", story[0]["text"])
        self.assertEqual(self.c.sign_of(0)["kind"], "stars")
        self.assertIn("worships star", self.c.sign_story(0)[0]["text"])

    def test_later_arms_follow_the_annals(self):
        self.write(10, "realm_founded", realms=[0], rulers=[0], settlements=[0], figures={"how": "rose"})
        first = self.c.arms_of(0)
        self.write(20, "realm_founded", realms=[1], rulers=[1], settlements=[0], figures={"how": "civil war"})
        split = self.c.arms_of(1)
        self.assertEqual((split["field"], split["charge"]["tint"]), (first["charge"]["tint"], first["field"]))
        self.assertIsNotNone(split["border"])
        self.write(30, "crowned", realms=[0], rulers=[2], figures={"how": "chosen"})
        self.assertEqual(self.c.arms_of(0), first)              # a chosen heir keeps the arms
        self.write(40, "crowned", realms=[0], rulers=[3], figures={"how": "usurper"})
        new = self.c.arms_of(0)                                  # a new house keeps the emblem, in its own colour
        self.assertEqual((new["charge"]["kind"], new["field"]), (first["charge"]["kind"], first["field"]))
        self.assertNotEqual(new["charge"]["tint"], first["charge"]["tint"])
        self.assertIn("new house", self.c.arms_story(0)[-1]["text"])
        self.assertEqual(self.c.arms_of(0, 39), first)           # (as they stood before)
        self.write(50, "realm_founded", realms=[2], rulers=[4], settlements=[0], figures={"how": "rose"})
        self.c.arms[2][-1]["arms"]["charge"]["kind"] = "bone"        # (unlike the conqueror's, so that it shows)
        self.write(60, "taken", realms=[0, 2], settlements=[0])
        self.write(60, "realm_fell", realms=[2], figures={"how": "conquered"})
        quarter = self.c.arms_of(0)["quarter"]
        self.assertEqual(quarter["kind"], self.c.arms_of(2)["charge"]["kind"])
        self.R.realm_list[0]["titles"] = [[70, "empire"]]
        self.c._symbols(70)
        self.assertEqual(self.c.arms_of(0)["border"], "gold")
        texts = [s["text"] for s in self.c.arms_story(0)]
        self.assertTrue(any("Dun" in t and "new house" in t for t in texts))
        self.assertTrue(any("Stonehold" in t for t in texts))
        self.assertTrue(any("empire" in t for t in texts))
        for vs in self.c.arms.values():
            for v in vs:
                sound(emblems.shield(v["arms"]))
                sound(emblems.banner(v["arms"]))

    def test_the_heir_of_a_fallen_realm_keeps_only_its_charge(self):
        self.write(5, "faith_founded", faiths=[0], settlements=[0], figures={"why": "wonder", "worships": "star"})
        self.write(10, "realm_founded", realms=[0], rulers=[0], settlements=[0], figures={"how": "rose"})
        self.R.realm_list[0]["titles"] = [[15, "empire"]]
        self.c._symbols(15)
        parent = self.c.arms_of(0)
        self.assertEqual((parent["border"], parent["chief"]["kind"]), ("gold", "stars"))
        self.write(20, "realm_founded", realms=[1], rulers=[1], settlements=[0], figures={"how": "fall"})
        heir = self.c.arms_of(1)                                # (its founder is not zealous)
        self.assertEqual((heir["charge"]["kind"], heir["mark"]), (parent["charge"]["kind"], "label"))
        self.assertIsNone(heir["border"])
        self.assertIsNone(heir["chief"])
        self.assertNotIn("border", self.c.arms_story(1)[0]["blazon"])

    def test_no_red_sun_on_white(self):
        arms = {"field": "white", "division": "plain", "field2": None, "charge": {"kind": "sun", "tint": "root red"}}
        self.c._version(0, 10, arms, [])
        self.assertEqual(self.c.arms_of(0)["charge"]["tint"], "deep blue")
        self.R.belief.faith.append({"name": "Dawn", "worships": "sun", "parent": None})
        for year in range(1, 60):                               # (whatever field chance gives it)
            self.c.signs.pop(2, None)
            self.write(year, "faith_founded", faiths=[2], settlements=[0], figures={"why": "land", "worships": "sun"})
            sign = self.c.sign_of(2)
            self.assertFalse(sign["tint"] == "root red" and sign["field"] in ("white", "silver"), sign)

    def test_a_choice_that_goes_badly_with_the_dress_is_not_blamed_on_the_land(self):
        s = self.c._fallback()
        self.assertEqual(Culture._cause("fastening", "toggles", s, "mild"), ("dress", "cut"))
        self.assertEqual(Culture._cause("hair_m", "long", s, "mild"), ("dress", "hair_m"))
        self.assertEqual(Culture._cause("material", "fur", s, "mild"), ("land", "mild"))

    def test_a_split_faith_keeps_its_parents_sign_in_another_ring(self):
        self.write(5, "faith_founded", faiths=[0], settlements=[0], figures={"why": "wonder", "worships": "star"})
        self.write(9, "faith_split", faiths=[1, 0], settlements=[0], figures={"why": "schism"})
        a, b = self.c.sign_of(0), self.c.sign_of(1)
        self.assertEqual((b["kind"], b["rings"]), (a["kind"], a["rings"] + 1))
        self.assertIn("Starlit", self.c.sign_story(1)[0]["text"])
        sound(emblems.sign(b))

    def test_symbols_repeat_and_are_saved_whole(self):
        self.write(5, "faith_founded", faiths=[0], settlements=[0], figures={"why": "wonder", "worships": "star"})
        self.write(10, "realm_founded", realms=[0], rulers=[0], settlements=[0], figures={"how": "rose"})
        state = self.c.state()
        other = Culture(self.world, SimpleNamespace(kingdoms={"enabled": True}), 1, StubTongues(), self.R, self.places)
        other.load(state)
        self.assertEqual(other.state(), state)
        fresh = Culture(self.world, SimpleNamespace(kingdoms={"enabled": True}), 1, StubTongues(), self.R, self.places)
        fresh._symbols(10)
        self.assertEqual(fresh.arms, self.c.arms)


class Drawing(unittest.TestCase):
    def test_every_charge_has_a_drawing(self):
        named = set(C.MEANING_CHARGE.values()) | {x[1] for x in C.LAND_CHARGES} | set(C.CHARGE_WORDS)
        self.assertEqual(named - set(emblems.CHARGES), set())
        for division in C.DIVISIONS:
            for kind in emblems.CHARGES:
                arms = {"field": "deep blue", "division": division, "field2": "gold",
                        "charge": {"kind": kind, "tint": "silver", "count": 1}, "chief": None,
                        "quarter": None, "border": None, "mark": None}
                sound(emblems.shield(arms, 60))
            sound(emblems.banner(dict(arms, chief={"kind": "sun", "field": "white", "tint": "root red"},
                                      quarter={"kind": "fish", "field": "gold", "tint": "deep blue"},
                                      border="gold", mark="label")))

    def test_titles_are_escaped(self):
        arms = {"field": "gold", "division": "plain", "charge": {"kind": "bird", "tint": "gall black"}}
        for svg in (emblems.shield(arms, title="Fish & <Fowl>"), emblems.banner(arms, title="Fish & <Fowl>"),
                    emblems.sign({"kind": "fish", "field": "white", "tint": "deep blue"}, title="Fish & <Fowl>")):
            sound(svg)
            self.assertIn("<title>Fish &amp; &lt;Fowl&gt;</title>", svg)

    def test_the_same_arms_draw_the_same_and_ids_do_not_clash(self):
        a = {"field": "gall black", "division": "plain", "charge": {"kind": "bird", "tint": "gold"}}
        b = dict(a, field="root red")
        self.assertEqual(emblems.shield(a), emblems.shield(a))
        ids = lambda svg: ET.fromstring(svg).find(".//{http://www.w3.org/2000/svg}clipPath").get("id")
        self.assertNotEqual(ids(emblems.shield(a)), ids(emblems.shield(b)))

    def test_without_dress_a_portrait_is_drawn_as_before(self):
        f = np.full(N, 0.4)
        self.assertEqual(draw(f, key=5), draw(f, key=5, dress=None, notable=True, arms=None))


if __name__ == "__main__":
    unittest.main()
