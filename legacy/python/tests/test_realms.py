"""Realms, faiths, annals, the chronicle and the fall of towns, on the made-up fixture world (fast)."""

import copy
import json
import pickle
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

from histsim.bundle import Bundle
from histsim.sim import realms as realms_mod
from histsim.sim import settlements as settlements_mod
from histsim.sim import trade as trade_mod
from histsim.sim.conditions import Conditions
from histsim.sim.realms import Realms
from histsim.sim.settlements import Settlements
from histsim.sim.trade import Trade
from histsim.sim.world import World
from tests import fixture

S = 2


def scenario(enabled=True, faiths=True, war=1.0):
    species = [{"name": "Folk", "warlike": 1.0, "lifespan": 60.0, "magic_affinity": 0.5},
               {"name": "Hill folk", "warlike": 2.0, "lifespan": 120.0, "magic_affinity": 0.3}]
    return SimpleNamespace(kingdoms={"enabled": enabled, "rate": 1.0, "war": war, "faiths": faiths},
                           magic={"enabled": False}, species=species)


class StubTongues:
    """What realms and settlements ask of the tongues: one language per species, words made up from meanings."""
    l_name = ["Firstish", "Secondish"]

    def place_name(self, species, row):
        return {"name": f"Place{row}", "meaning": "hill", "given": 0, "language": self.l_name[species],
                "original": f"Place{row}"}

    def language_of(self):
        return np.array([0, 1], np.int32)

    def family(self, lid):
        return lid

    def words(self, lid, meanings):
        return [("ka" if lid == 0 else "du") + m[:2].replace(" ", "") for m in meanings]


def people(world, year, density=5.0):
    rows = np.arange(world.size)
    wave = 1.0 + 0.3 * np.sin(year / 60.0 + rows * 0.7)
    total = density * world.area_km2 * wave
    pop = np.zeros((S, world.size))
    pop[0] = 0.8 * total
    pop[1] = 0.2 * total * (rows % 4 == 0)
    return SimpleNamespace(pop=pop, farming=np.ones((S, world.size), np.float32),
                           tech=np.zeros((S, world.size), np.uint8))


class StubEvents:
    """One running event that reaches some rows, as Events gives them to realms (active, foot, log)."""

    def __init__(self, rows, weight=1.0, kind="eruption", name="The Great Eruption of Mount Test"):
        self.active = [{"id": 0, "type": kind}]
        self.rows = np.array(sorted(rows), np.int64)
        self.weight = weight
        self.log = [{"id": 0, "type": kind, "name": name, "year": 0, "row": int(self.rows[0]), "radius_km": 100.0,
                     "effects": {"deaths": 1000}}]

    def foot(self, active):
        return {"rows": self.rows, "weight": np.full(self.rows.size, self.weight)}


class RealmTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.folder = fixture.make(Path(cls.temp.name) / "world")
        cls.world = World(Bundle(cls.folder))

    @classmethod
    def tearDownClass(cls):
        cls.world = None
        cls.temp.cleanup()

    def setUp(self):
        # the fixture's cells are about 1,000 km across: let hinterlands, holding and might reach over several
        for patch in (mock.patch.multiple(trade_mod, REACH=4000.0, FLOW_KM=3000.0),
                      mock.patch.multiple(realms_mod, HOLD_KM=5000.0, REACH_KM=8000.0, LOYAL_KM=0.02)):
            patch.start()
            self.addCleanup(patch.stop)

    def make(self, sc=None):
        sc = sc or scenario()
        w = self.world
        return SimpleNamespace(st=Settlements(w, sc, 3), tr=Trade(w, sc, 3), rl=Realms(w, sc, 3), year=0,
                               comm=np.tile(np.arange(S, dtype=np.int32)[:, None], (1, w.size)))

    def play(self, h, years, commands=None, conditions=None, events=None):
        tongues = StubTongues()
        for _ in range(years):
            y = h.year + 1
            p = people(self.world, y)
            cond = Conditions.usual(S, self.world.size)
            if conditions:
                conditions(y, cond)
            h.rl.pressures(y, cond, p, events, h.st)
            h.st.step(y, p, h.comm, tongues)
            h.tr.step(y, h.st, p)
            h.rl.step(y, p, h.comm, h.st, h.tr, tongues, events, None, (commands or {}).get(y, []))
            h.year = y
        return h

    # ── off means unchanged ──
    def test_off_changes_nothing(self):
        on, off = self.play(self.make(), 60), self.play(self.make(scenario(enabled=False)), 60)
        self.assertEqual(off.rl.realm_list, [])
        self.assertEqual(off.rl.annals.log, [])
        self.assertEqual(off.rl.contacts(off.comm), [])
        self.assertTrue((off.rl.frame()["owner"] == -1).all())
        cond = Conditions.usual(S, self.world.size)
        off.rl.pending = [[61, [0, 1], 0.5, 0.5, 70]]
        off.rl.pressures(61, cond, people(self.world, 61), None, off.st)
        self.assertTrue((cond.death == 0).all() and (cond.farm_factor == 1).all())
        # settlements without kingdoms are those of ae65882: no blight, strikes ignored
        plain = Settlements(self.world, None, 3)
        self.assertFalse(plain.falls)
        self.run_settlements(plain, 30)
        sizes = plain.size.copy()
        plain.strike(0, 0.9, 30, {"kind": "test"})
        self.assertTrue(np.array_equal(plain.size, sizes))
        self.assertGreater(len(on.rl.realm_list), 0)

    def run_settlements(self, st, years):
        for y in range(1, years + 1):
            st.step(y, people(self.world, y), None, StubTongues())

    # ── realms ──
    def test_realms_rise_with_rulers_and_land(self):
        h = self.play(self.make(), 200)
        self.assertGreater(len(h.rl.realm_list), 0)
        living = h.rl.realms()
        frame = h.rl.frame()
        self.assertEqual(frame["owner"].dtype, np.int16)
        self.assertEqual(frame["owner"].shape, (self.world.size,))
        for r in living:
            self.assertGreaterEqual(r["towns"], 1)
            self.assertIsNotNone(r["ruler"])
            self.assertTrue((frame["owner"] == r["id"]).any())          # its land is its towns' hinterlands
            detail = h.rl.realm(r["id"])
            self.assertIn(r["capital"], detail["members"])
            self.assertTrue(detail["rulers"])
            self.assertTrue(detail["name"] and detail["name"][0].isupper())
        json.dumps(h.rl.realms())
        json.dumps([h.rl.realm(r) for r in range(len(h.rl.realm_list))], default=float)
        json.dumps(h.rl.annals.log)
        for record in h.rl.annals.log:
            for c in record["causes"]:
                self.assertLess(c, record["id"])                     # causes come before
        for item in h.rl.contacts(h.comm):
            self.assertEqual(len(item), 3)
            self.assertTrue(0 < item[2] <= 1)

    def test_deterministic_and_resumable(self):
        a = self.play(self.make(), 120)
        saved = pickle.dumps({"st": a.st.state(), "tr": a.tr.state(), "rl": a.rl.state()})
        self.play(a, 80)
        b = self.play(self.make(), 200)
        self.assertEqual(json.dumps(a.rl.annals.log), json.dumps(b.rl.annals.log))
        c = self.make()
        state = pickle.loads(saved)
        c.st.load(state["st"])
        c.tr.load(state["tr"])
        c.rl.load(state["rl"])
        c.year = 120
        d = self.make()
        d.rl.load(state["rl"])
        self.assertTrue((d.rl.frame()["owner"] >= 0).any())      # a restored run shows its realms before a step
        self.play(c, 80)
        self.assertEqual(json.dumps(a.rl.annals.log), json.dumps(c.rl.annals.log))
        self.assertTrue(np.array_equal(a.rl.owner, c.rl.owner))
        self.assertTrue(np.array_equal(a.st.blight, c.st.blight))

    def test_commands(self):
        h = self.play(self.make(), 150)
        with self.assertRaises(ValueError):
            h.rl.check({"type": "war", "realm": 0})
        with self.assertRaises(ValueError):
            h.rl.check({"type": "riot", "realm": 0})
        with self.assertRaises(ValueError):
            h.rl.check({"type": "unrest", "realm": 10 ** 6})
        town = int(h.st.living_ids()[0])
        commands = {151: [h.rl.check({"type": "prophet", "settlement": town})]}
        living = [r["id"] for r in h.rl.realms()]
        commands[151].append(h.rl.check({"type": "unrest", "realm": living[0], "amount": 0.5}))
        los, his, _, _ = h.rl._neighbours(SimpleNamespace(trade=h.tr))
        busy = {(w["a"], w["b"]) for w in h.rl.war if w["ended"] is None}
        free = [(int(a), int(b)) for a, b in zip(los, his) if (a, b) not in busy and (b, a) not in busy]
        if free:
            a, b = free[0]
            # the same war asked for three times and the other way round: one war, the rest void
            commands[151] += [h.rl.check({"type": "war", "realm": a, "against": b}) for _ in range(3)]
            commands[151].append(h.rl.check({"type": "war", "realm": b, "against": a}))
        before = len(h.rl.belief.faith)
        self.play(h, 1, commands)
        self.assertEqual(len(h.rl.belief.faith), before + 1)
        self.assertEqual(int(h.rl.belief.held[town]), before)
        kinds = [a["kind"] for a in h.rl.annals.log if a["year"] == 151]
        self.assertIn("faith_founded", kinds)
        self.assertIn("unrest", kinds)
        if free:
            self.assertEqual(kinds.count("war"), 1)
            void = [x for x in h.rl.annals.log if x["year"] == 151 and x["kind"] == "command_void"]
            self.assertEqual([x["figures"]["why"] for x in void], ["at war"] * 3)

    def test_forced_war_between_realms_that_do_not_touch_is_void(self):
        h = self.play(self.make(), 150)
        living = [r["id"] for r in h.rl.realms()]
        los, his, _, _ = h.rl._neighbours(SimpleNamespace(trade=h.tr))
        touching = set(zip(los.tolist(), his.tolist()))
        apart = [(a, b) for a in living for b in living if a < b and (a, b) not in touching]
        if not apart:
            self.skipTest("every two realms touch on this fixture")
        a, b = apart[0]
        self.play(h, 1, {151: [h.rl.check({"type": "war", "realm": a, "against": b})]})
        last = h.rl.annals.log[-1] if h.rl.annals.log[-1]["kind"] == "command_void" else             next(x for x in h.rl.annals.log if x["year"] == 151 and x["kind"] == "command_void")
        self.assertEqual(last["figures"]["why"], "no border")
        self.assertIn("no border", h.rl.teller(h.st, None).sentence(last))

    def test_town_emptied_by_a_disaster_falls_and_its_story_says_why(self):
        # (the fixture's towns are vast: let a blow hold one down for long enough to empty it)
        patch = mock.patch.multiple(settlements_mod, BLIGHT_GAIN=5.0, BLIGHT_MAX=20.0)
        patch.start()
        self.addCleanup(patch.stop)
        h = self.play(self.make(), 100)
        victim = int(h.st.living_ids()[0])
        row = int(h.st.row[victim])
        events = StubEvents([row])

        def blow(y, cond):
            if y == 101:
                cond.death[row] = 0.999
        self.play(h, 1, conditions=blow, events=events)
        self.play(h, 10)
        self.assertGreaterEqual(h.st.abandoned[victim], 0)
        self.assertEqual(h.st.fell[victim]["cause"], "blight")
        self.assertEqual(h.st.fell[victim]["shock"]["kind"], "eruption")
        story = h.rl.story(victim, h.st, events)
        kinds = [x["kind"] for x in story["story"]]
        self.assertIn("struck", kinds)
        self.assertIn("abandoned", kinds)
        self.assertIn("the Great Eruption of Mount Test", story["why"]["text"])
        for line in story["story"]:
            self.assertNotIn("None", line["text"])
            self.assertNotIn("{", line["text"])
        # a shunned ruin is not lived in again while its blight lasts
        self.play(h, 20)
        self.assertGreaterEqual(h.st.abandoned[victim], 0)

    def test_razed_town_story(self):
        patch = mock.patch.multiple(realms_mod, SACK=10.0, RAZE=10.0, RAZE_MAX=1e12, DEFENCE=1e-6, PEACE=0.0,
                                    PEACE_TURN=0.0, PEACE_LOST=0.0)
        patch.start()
        self.addCleanup(patch.stop)
        h = self.play(self.make(), 150)
        for ruler in h.rl.ruler_list:
            ruler["traits"]["cruelty"] = 1.0
        living = [r["id"] for r in h.rl.realms()]
        if len(living) < 2:
            self.skipTest("one realm only on this fixture")
        los, his, _, _ = h.rl._neighbours(SimpleNamespace(trade=h.tr))
        if not los.size:
            self.skipTest("no neighbouring realms on this fixture")
        a, b = int(los[0]), int(his[0])
        self.play(h, 30, {151: [h.rl.check({"type": "war", "realm": a, "against": b})]})
        razed = [x for x in h.rl.annals.log if x["kind"] == "razed"]
        self.assertTrue(razed)
        town = razed[0]["settlements"][0]
        story = h.rl.story(town, h.st, None)
        self.assertTrue(any("razed" in line["text"] for line in story["story"]))
        if h.st.abandoned[town] >= 0:
            self.assertIn("razed", story["why"]["text"])
        lines = h.rl.chronicle(places=h.st)
        self.assertTrue(lines)
        for line in lines:
            self.assertNotIn("None", line["text"])
            self.assertTrue(line["text"][0].isupper())

    # ── fixes after review ──
    def ctx(self, h):
        return h.rl._context(h.year, people(self.world, h.year), h.comm, h.st, h.tr, None, None)

    def test_conquered_only_when_these_rulers_took_it_lately(self):
        h = self.play(self.make(), 150)
        realm = next((r for r in h.rl.realms() if len(h.rl._members(r["id"])) > 1), None)
        if realm is None:
            self.skipTest("no realm of two towns on this fixture")
        r = realm["id"]
        i = int(next(x for x in h.rl._members(r).tolist() if x != realm["capital"]))
        ctx = self.ctx(h)
        h.rl.taken_by[i], h.rl.lost_by[i] = -1, 99          # joined freely, though once lost by another
        self.assertNotIn("conquered", h.rl._grievances(r, i, ctx))
        h.rl.taken_by[i], h.rl.joined[i] = r, h.year - 20
        self.assertIn("conquered", h.rl._grievances(r, i, ctx))
        h.rl.joined[i] = h.year - 150                         # long ago: no longer a grievance
        self.assertNotIn("conquered", h.rl._grievances(r, i, ctx))

    def test_razed_town_leaves_its_realm_and_is_not_sacked_twice(self):
        patch = mock.patch.multiple(realms_mod, SACK=10.0, RAZE=0.0, RAZE_MAX=1e12)
        patch.start()
        self.addCleanup(patch.stop)
        h = self.play(self.make(), 150)
        realm = next((r for r in h.rl.realms() if len(h.rl._members(r["id"])) > 1), None)
        if realm is None:
            self.skipTest("no realm of two towns on this fixture")
        r = realm["id"]
        i = int(next(x for x in h.rl._members(r).tolist() if x != realm["capital"]))
        h.rl.ruler_list[realm["ruler"]["id"]]["traits"]["cruelty"] = 1.0
        ctx = self.ctx(h)
        before = len(h.rl.annals.log)
        h.rl._maybe_sack(h.year, r, i, ctx, [], victim=None)
        h.rl._maybe_sack(h.year, r, i, ctx, [], victim=None)  # the same year: not again
        sacks = [a for a in h.rl.annals.log[before:] if a["kind"] in ("sacked", "razed")]
        self.assertEqual(len(sacks), 1)
        self.assertEqual(sacks[0]["realms"], [r])             # no victim given: only the sacker is named
        realms_mod.RAZE = 10.0
        j = int(next((x for x in h.rl._members(r).tolist() if x not in (realm["capital"], i)), -1))
        if j < 0:
            return
        h.rl.ruler_list[realm["ruler"]["id"]]["traits"]["cruelty"] = 1.0
        h.rl._maybe_sack(h.year, r, j, ctx, [], victim=None)
        self.assertEqual(h.rl.annals.log[-1]["kind"], "razed")
        self.assertEqual(int(h.rl.owner[j]), -1)              # nothing left to hold
        self.assertLess(float(h.st.size[j]), settlements_mod.ABANDON)
        self.assertFalse(h.rl._standing(j, h.st))               # not fought over, sacked or risen in
        self.play(h, 30)
        later = [a for a in h.rl.annals.about("settlements", j) if a["year"] > 150]
        self.assertTrue(all(a["kind"] in ("abandoned", "resettled", "founded", "named") for a in later), later)

    def test_heirs_live_some_years_and_fallen_rulers_die_in_time(self):
        h = self.play(self.make(), 150)
        realm = h.rl.realms()[0]
        r = realm["id"]
        span = h.rl.lifespan[h.rl.realm_list[r]["species"]]
        ctx = self.ctx(h)
        left = []
        for k in range(40):
            rid = h.rl._new_ruler(h.year, r, "heir", ctx, age=0.9 * span)
            left.append(h.rl.ruler_list[rid]["death_age"] - 0.9 * span)
        self.assertTrue(min(left) >= 0)
        self.assertGreater(float(np.mean(left)), 0.08 * span)   # an old heir has years left, not one
        rid = h.rl.realm_list[r]["ruler"]
        h.rl._fall(h.year, r, "conquered", ctx, [])
        self.assertIsNone(h.rl.ruler_list[rid]["died"])
        self.play(h, int(span * 1.3))
        ruler = h.rl.ruler_list[rid]
        self.assertIsNotNone(ruler["died"])
        self.assertGreaterEqual(ruler["died"], ruler["reign_end"])
        self.assertEqual(ruler["end"], "realm fell")

    def test_chronicle_names_things_as_they_stood(self):
        h = self.play(self.make(), 150)
        realm = h.rl.realm_list[0]
        realm["titles"] = [[realm["founded"], "city"], [realm["founded"] + 10, "empire"]]
        teller = h.rl.teller(h.st, None)
        teller.now = realm["founded"]
        self.assertTrue(teller.realm(0).startswith("the city-state of"))
        teller.now = realm["founded"] + 10
        self.assertTrue(teller.realm(0).startswith("the empire of"))
        ruler = h.rl.ruler_list[realm["rulers"][0]]
        ruler.update(epithet="the Bold", died=realm["founded"] + 30)
        teller.now = realm["founded"] + 5
        self.assertNotIn("the Bold", teller.ruler(ruler["id"]))
        teller.now = realm["founded"] + 30
        self.assertIn("the Bold", teller.ruler(ruler["id"]))

    def test_ids_must_be_whole_numbers(self):
        from histsim.sim.engine import Runner
        h = self.play(self.make(), 100)
        runner = object.__new__(Runner)
        for bad in (1.0, "3", None, True):
            with self.assertRaises(ValueError):
                h.rl.realm(bad)
            with self.assertRaises(ValueError):
                h.rl.story(bad, h.st, None)
            with self.assertRaises(ValueError):
                runner.realm(bad)
            with self.assertRaises(ValueError):
                runner.story(bad)

    def test_keyframes_keep_only_the_annals_length(self):
        a = self.play(self.make(), 120)
        saved = pickle.dumps(a.rl.state(annals=False))
        st, tr = a.st.state(), a.tr.state()
        self.assertNotIn("annals", pickle.loads(saved))
        b = self.play(self.make(), 200)
        self.play(a, 80)
        self.assertEqual(json.dumps(a.rl.annals.log), json.dumps(b.rl.annals.log))
        # back to year 120 in the same history: the log is cut back, and replaying gives the same again
        a.rl.load(pickle.loads(saved))
        a.st.load(st)
        a.tr.load(tr)
        a.year = 120
        self.assertEqual(len(a.rl.annals.log), pickle.loads(saved)["annals_length"])
        self.play(a, 80)
        self.assertEqual(json.dumps(a.rl.annals.log), json.dumps(b.rl.annals.log))
        self.assertEqual(a.rl.annals.about("realms", 0), b.rl.annals.about("realms", 0))
        # a fork shares the records, not the list
        c = self.make()
        c.rl.annals.share(b.rl.annals)
        c.rl.annals.truncate(10)
        self.assertEqual(len(b.rl.annals.log), len(a.rl.annals.log))
        with self.assertRaises(ValueError):
            c.rl.annals.truncate(11)

    def test_branch_comparison_tells_kingdom_differences(self):
        from histsim.sim.engine import Runner
        here, there = self.play(self.make(), 150), self.play(self.make(), 150)
        living = [r["id"] for r in here.rl.realms()]
        self.play(here, 20)
        self.play(there, 20, {151: [there.rl.check({"type": "unrest", "realm": living[0], "amount": 2.0})]})
        wrap = lambda h: SimpleNamespace(kingdoms=True, realms=h.rl)
        frame = lambda h: {"year": 170, "realms": h.rl.frame()}
        same = Runner._kingdoms_compared(wrap(here), wrap(here), frame(here), frame(here))
        self.assertEqual((same["only_here_count"], same["only_there_count"]), (0, 0))
        out = Runner._kingdoms_compared(wrap(here), wrap(there), frame(here), frame(there))
        self.assertGreater(out["only_there_count"], 0)
        self.assertTrue(any("Unrest swept" in x["text"] for x in out["only_there"]))
        self.assertEqual(len(out["realms"]), 2)

    def test_war_deaths_go_through_conditions_next_year(self):
        h = self.play(self.make(), 50)
        h.rl.pending = [[51, [0, 1], 0.1, 0.2, 55]]
        cond = Conditions.usual(S, self.world.size)
        h.rl.pressures(51, cond, people(self.world, 51), None, h.st)
        self.assertAlmostEqual(cond.death[0], 0.1)
        self.assertAlmostEqual(cond.farm_factor[1], 0.8)
        cond = Conditions.usual(S, self.world.size)
        h.rl.pressures(52, cond, people(self.world, 52), None, h.st)
        self.assertEqual(cond.death[0], 0.0)                         # killing once, ravaging for the turn
        self.assertAlmostEqual(cond.farm_factor[1], 0.8)


if __name__ == "__main__":
    unittest.main()
