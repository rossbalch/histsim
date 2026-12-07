"""Seafaring and kingdoms through the engine and the viewer's questions, on worlds/second (realms rise there after
some 3,200 years, so the history is run once for all the tests: about a minute and a half)."""

import dataclasses
import json
import time
import unittest

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.sim.engine import KEY_EVERY, Runner, Simulation

SECOND = scenario.ROOT / "scenarios" / "second.toml"
YEARS = 3800


def _world_there() -> bool:
    try:
        return (scenario.load(SECOND).bundle / "manifest.json").exists()
    except Exception:
        return False


@unittest.skipUnless(_world_there(), "worlds/second has not been exported")
class KingdomsThroughTheEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenario = scenario.load(SECOND)
        assert cls.scenario.kingdoms["enabled"] and cls.scenario.seafaring["enabled"]
        cls.bundle = Bundle(cls.scenario.bundle)
        cls.sim = Simulation(cls.scenario, cls.bundle, 1)
        cls.sim.run(YEARS)
        cls.runner = Runner(cls.scenario, cls.bundle)
        with cls.runner.lock:
            cls.runner._add(cls.sim, "test", None, 0)

    @classmethod
    def tearDownClass(cls):
        cls.runner.close()

    def past(self) -> int:
        """A recorded year in which realms stood, before the present."""
        years = [y for y, f in sorted(self.sim.frames.items()) if f["realms"] and f["realms"]["realms"] and y < self.sim.year]
        self.assertTrue(years, "no realm rose")
        return years[len(years) // 2]

    def test_a_fork_replays_identically(self):
        sim = self.sim
        self.assertTrue(sim.realms.realm_list and sim.realms.annals.log)
        start = sim.year - KEY_EVERY // 2 - 30                         # between keyframes: some years replayed
        fork = sim.fork(start)
        fork.run(sim.year - start)
        self.assertEqual(fork.digest(), sim.digest())
        # and a forced happening in a branch is the same however often the branch is made
        realms = [r["id"] for r in sim.realms.realms(start)]
        self.assertGreaterEqual(len(realms), 2)
        probe = sim.fork(start)                                    # two realms that touch and are not at war already
        R, T = probe.realms, probe.trade
        pair = None
        for x in realms:
            for y in realms:
                if x < y and not R._warring(x, y) and T is not None and T.a.size and bool(np.any(
                        ((R.owner[T.a] == x) & (R.owner[T.b] == y)) | ((R.owner[T.a] == y) & (R.owner[T.b] == x)))):
                    pair = (x, y)
                    break
            if pair:
                break
        self.assertIsNotNone(pair, "no two neighbouring realms at peace")
        digests = []
        for _ in range(2):
            other = sim.fork(start)
            other.command({"type": "war", "realm": pair[0], "against": pair[1]})
            other.command({"type": "unrest", "realm": pair[0], "amount": 1.0})
            other.run(20)
            digests.append(other.digest())
            forced = [a for a in other.realms.annals.log if a["year"] == start + 1 and a["kind"] in ("war", "unrest")
                      and "forced" in a["why"]]
            self.assertEqual({a["kind"] for a in forced}, {"war", "unrest"})
        self.assertEqual(digests[0], digests[1])

    def test_every_new_question_answers(self):
        runner, sim, year = self.runner, self.sim, self.past()
        cells = self.bundle.cells
        for key in ("realm", "faith", "sea"):
            for when in (None, year):
                values = runner.layer(key, when)
                self.assertEqual(values.shape, (cells,))
                self.assertTrue(np.isfinite(values).any(), key)
        realm = runner.layer("realm", year)
        self.assertTrue(set(np.unique(realm[np.isfinite(realm)]).astype(int) - 1)
                        <= {r["id"] for r in runner.realms(year)})
        sea = runner.layer("sea", None)
        self.assertTrue(set(np.unique(sea[np.isfinite(sea)]).astype(int)) <= {0, 1, 2, 3})

        now, then = runner.realms(None), runner.realms(year)
        self.assertEqual({r["id"] for r in now}, {r["id"] for r in sim.realms.realms()})
        self.assertEqual({r["id"] for r in then}, {r["id"] for r in sim.realms.realms(year)})
        self.assertEqual(then, sorted(sim.frames[year]["realms"]["realms"], key=lambda r: (-r["people"], r["id"])))
        for r in then[:5]:
            detail = runner.realm(r["id"], year)
            self.assertTrue(detail["standing"])
            self.assertEqual((detail["towns"], detail["people"]), (r["towns"], r["people"]))   # as it stood then
            self.assertTrue(all(x["crowned"] <= year for x in detail["rulers"]))
            self.assertTrue(all(x["died"] is None or x["died"] <= year for x in detail["rulers"]))
            self.assertTrue(all(w["began"] <= year for w in detail["wars"]))
            self.assertTrue(runner.chronicle(year, r["id"]))
        later = [r for r in sim.realms.realm_list if r["founded"] > year]
        if later:
            self.assertFalse(runner.realm(later[0]["id"], year)["standing"])
        self.assertEqual(runner.realm(now[0]["id"])["standing"], True)
        faiths = runner.faiths(year)
        self.assertTrue(all(f["founded"] <= year for f in faiths))
        self.assertEqual({f["id"] for f in faiths if f["ended"] is None},
                         {f["id"] for f in sim.frames[year]["realms"]["faiths"]})
        self.assertTrue(runner.faiths(None))
        world = runner.chronicle(None, None)
        self.assertTrue(world and all(x["year"] <= sim.year for x in world))
        self.assertTrue(all(x["year"] <= year for x in runner.chronicle(year, None)))
        sea = runner.seafaring(year)
        self.assertTrue(sea["enabled"] and sea["year"] == year and all(x["year"] <= year for x in sea["log"]))

        network = runner.network(year)
        living = {p["id"] for p in network["places"]}
        self.assertFalse(living & {p["id"] for p in network["ruins"]})
        town = network["places"][0]["id"]
        told = runner.story(town, year)
        self.assertIsNone(told["why"])
        self.assertIsNone(told["settlement"]["abandoned"])
        self.assertTrue(all(x["year"] <= year for x in told["story"]))
        json.dumps([network, told, runner.realm(then[0]["id"], year), runner.faiths(year)])   # all can be sent

    def test_a_ruin_says_why(self):
        runner, sim = self.runner, self.sim
        found = [(y, p) for y in sorted(sim.frames) for p in runner.network(y)["ruins"]]
        found += [(None, p) for p in runner.network(None)["ruins"]]
        if not found:
            self.skipTest("no town fell in this history")
        for year, ruin in found[:6]:
            told = runner.story(ruin["id"], year)
            self.assertIsNotNone(told["settlement"]["abandoned"], (year, ruin))
            self.assertTrue(told["why"] and told["why"]["text"], (year, ruin))
            self.assertLessEqual(told["why"]["abandoned"]["year"], sim.year if year is None else year)
            self.assertTrue(any(x["kind"] == "abandoned" for x in told["story"]))

    def test_forcing_in_the_past_branches(self):
        runner, sim = self.runner, self.sim
        year = self.past()
        standing = [r["id"] for r in sim.realms.realms(year)]
        fallen = [r["id"] for r in sim.realms.realm_list if r["founded"] > year]
        with self.assertRaises(ValueError):
            runner.control({"action": "trigger", "year": year + 1, "event": {"type": "unrest", "realm": 10 ** 6}})
        if fallen:
            with self.assertRaises(ValueError):
                runner.control({"action": "trigger", "year": year + 1, "event": {"type": "unrest", "realm": fallen[0]}})
        with self.assertRaises(ValueError):
            runner.control({"action": "trigger", "year": year + 1,
                            "event": {"type": "war", "realm": standing[0], "against": standing[0]}})
        with self.assertRaises(ValueError):
            runner.control({"action": "trigger", "year": year + 1, "event": {"type": "unrest", "realm": standing[0], "colour": 1}})
        town = runner.network(year)["places"][0]["id"]
        runner.control({"action": "trigger", "year": year + 1, "event": {"type": "prophet", "settlement": town}})
        for _ in range(600):
            status = runner.status()
            if not status["branching"]:
                break
            time.sleep(0.1)
        runner.control({"action": "pause"})
        self.assertIsNone(status["error"], status)
        self.assertEqual(len(status["branches"]), 2)
        branch = runner.simulation
        self.assertIsNot(branch, sim)
        self.assertGreaterEqual(branch.year, year + 1)
        forced = [a for a in branch.realms.annals.log if a["year"] == year + 1
                  and (a["kind"] in ("faith_founded", "command_void"))]
        self.assertTrue(forced)
        with runner.lock:                                      # back to the first history for the other tests
            runner.active = 0
            runner.branches.pop(1)


class WithoutKingdoms(unittest.TestCase):
    @unittest.skipUnless(_world_there(), "worlds/second has not been exported")
    def test_questions_say_so(self):
        base = scenario.load(SECOND)
        off = dataclasses.replace(base, kingdoms={**base.kingdoms, "enabled": False},
                                  seafaring={**base.seafaring, "enabled": False})
        bundle = Bundle(off.bundle)
        runner = Runner(off, bundle)
        try:
            with runner.lock:
                runner._add(Simulation(off, bundle, 1), "test", None, 0)
            for ask in (lambda: runner.realms(None), lambda: runner.layer("realm", None), lambda: runner.faiths(None),
                        lambda: runner.control({"action": "trigger", "year": 0 + 1,
                                                "event": {"type": "unrest", "realm": 0}})):
                with self.assertRaises(ValueError):
                    ask()
            self.assertEqual(runner.seafaring(None), {"enabled": False})
            self.assertEqual(runner.network(None)["ruins"], [])
        finally:
            runner.close()


if __name__ == "__main__":
    unittest.main()
