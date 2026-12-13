"""Recorded frames carry compact economy, realm, character and climate data, and the viewer reads them for past years."""

import pickle
import time
import unittest

import numpy as np

from histsim import scenario, server
from histsim.bundle import Bundle
from histsim.sim import characters as C, frames as F
from histsim.sim.engine import Runner

POC = scenario.ROOT / "scenarios" / "poc.toml"
WORLD = scenario.ROOT / "worlds" / "poc"
YEARS = 1400
NEW = ("econ", "polit", "chars", "clim")


def same(a, b):
    """Equal in value (pickled bytes can differ for equal values)."""
    if isinstance(a, np.ndarray):
        return isinstance(b, np.ndarray) and a.dtype == b.dtype and np.array_equal(a, b, equal_nan=a.dtype.kind == "f")
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


@unittest.skipUnless(WORLD.exists(), "needs the exported poc world")
class RecordedFrames(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runner = Runner(scenario.load(POC), Bundle(WORLD))
        cls.runner.control({"action": "step", "years": YEARS})
        for _ in range(1800):
            if not cls.runner.playing and not cls.runner.job and cls.runner.simulation and cls.runner.simulation.year >= YEARS:
                break
            time.sleep(0.1)
        cls.sim = cls.runner.simulation
        assert cls.sim.year >= YEARS
        cls.past_year = [y for y in sorted(cls.sim.frames) if y <= YEARS - 100][-1]

    @classmethod
    def tearDownClass(cls):
        cls.runner.close()

    def stripped(self, year):
        """The frame of `year` as an older run made it: without the new keys. Returns what to put back."""
        frame = self.sim.frames[year]
        return {k: frame.pop(k) for k in NEW if k in frame}

    def test_fields(self):
        for year, frame in self.sim.frames.items():
            n = len(frame["places"]["id"])
            e = frame["econ"]
            self.assertEqual(e["wealth"].dtype, np.uint8)
            self.assertEqual(len(e["wealth"]), n)
            self.assertEqual(e["know"].shape[0], n)
            bits = np.unpackbits(e["know"], axis=1)[:, :len(self.sim.economy.techs)]
            self.assertTrue(np.array_equal(bits.sum(axis=1), e["know_n"]))
            self.assertTrue(np.array_equal(bits.sum(axis=0), e["tech_places"]))
            self.assertEqual(len(e["tech_places"]), len(self.sim.economy.techs))
            self.assertEqual(frame["clim"].tolist(), np.array(self.sim.climate.anomaly(year), np.float32).tolist())
            p = frame["polit"]
            self.assertEqual(len(p["id"]), len(frame["realms"]["realms"]))
            self.assertEqual(sorted(p["id"].tolist()), sorted(r["id"] for r in frame["realms"]["realms"]))
            self.assertTrue((p["regime"] < 8).all() and (p["stance"] < 6).all())
            c = frame["chars"]
            self.assertEqual(c["summary"]["cards"], len(c["id"]))
            self.assertEqual(sum(c["summary"]["rarity"].values()), len(c["id"]))
            self.assertLessEqual(len(c["deeds"]), F.DEEDS_KEPT)
            self.assertTrue(all(year - F.DEED_WINDOW < d["year"] <= year for d in c["deeds"]))
        last = self.sim.frames[max(self.sim.frames)]
        self.assertTrue(last["econ"]["wealth"].max() > 0 and last["econ"]["tech_places"].max() > 0)
        self.assertEqual(last["econ"]["wealth"].tolist(),
                         np.round(np.clip(self.sim.economy.wealth[last["places"]["id"]], 0, 1) * 255).astype(np.uint8).tolist())

    def test_frame_size(self):
        """A frame grows by well under a third (and in fact by a fraction of a percent)."""
        total = grown = 0
        for frame in self.sim.frames.values():
            total += len(pickle.dumps({k: v for k, v in frame.items() if k not in NEW}, 5))
            grown += len(pickle.dumps(frame, 5))
        self.assertLess(grown / total - 1, 0.30)

    def test_past_year_from_frame_equals_fork(self):
        Y, runner = self.past_year, self.runner
        runner.__dict__.pop("_viewer_past", None)
        wealth = server.wealth_values(runner, Y)
        regimes = server.regime_values(runner, Y)
        table = server.economy_table(runner, Y)
        some = max(table["techs"], key=lambda t: t["places"])
        holders = server.tech_holders(runner, some["id"], Y)
        cards = server.character_cards(runner, {"year": str(Y), "most": "300"})
        climate = server.climate_strip(runner, Y)
        self.assertTrue(table["recorded"] and cards.get("recorded"))
        self.assertFalse(runner.__dict__.get("_viewer_past"))          # (no fork was needed for any of it)
        self.assertEqual(len(holders["places"]), some["places"])
        saved = self.stripped(Y)
        try:
            w2 = server.wealth_values(runner, Y)                       # now by re-running to the year
            self.assertTrue(runner.__dict__.get("_viewer_past"))
            self.assertTrue(np.array_equal(np.isnan(wealth), np.isnan(w2)))
            self.assertTrue(np.isfinite(wealth).any())
            self.assertLessEqual(float(np.nanmax(np.abs(wealth - w2))), 1 / 255 + 1e-6)
            self.assertTrue(np.array_equal(np.nan_to_num(regimes, nan=-1), np.nan_to_num(server.regime_values(runner, Y), nan=-1)))
            t2 = server.economy_table(runner, Y)
            self.assertFalse(t2["recorded"])
            self.assertEqual([(t["id"], t["places"], t["first"]) for t in table["techs"]],
                             [(t["id"], t["places"], t["first"]) for t in t2["techs"]])
            self.assertEqual(table["places"], t2["places"])
            h2 = server.tech_holders(runner, some["id"], Y)
            self.assertEqual([p["id"] for p in holders["places"]], [p["id"] for p in h2["places"]])
            c2 = server.character_cards(runner, {"year": str(Y), "most": "300"})
            self.assertNotIn("recorded", c2)
            self.assertEqual({c["id"]: c["rarity"] for c in cards["cards"]}, {c["id"]: c["rarity"] for c in c2["cards"]})
            self.assertEqual(cards["summary"]["cards"], c2["summary"]["cards"])
            self.assertEqual(cards["summary"]["rarity"], c2["summary"]["rarity"])
            self.assertEqual(climate["degrees"], server.climate_strip(runner, Y)["degrees"])
        finally:
            self.sim.frames[Y].update(saved)

    def test_old_frames_still_answer(self):
        """Every reader copes with a frame that lacks all the new keys."""
        Y = self.past_year
        saved = self.stripped(Y)
        try:
            self.assertEqual(len(server.wealth_values(self.runner, Y)), self.sim.world.bundle.cells)
            self.assertFalse(server.economy_table(self.runner, Y)["recorded"])
            self.assertTrue(server.regime_strip(self.runner, Y)["enabled"])
            self.assertEqual(len(server.regime_values(self.runner, Y)), self.sim.world.bundle.cells)
            self.assertTrue(server.climate_strip(self.runner, Y)["enabled"])
            self.assertTrue(server.character_cards(self.runner, {"year": str(Y)})["enabled"])
        finally:
            self.sim.frames[Y].update(saved)

    def test_recording_is_deterministic_and_does_not_change_the_history(self):
        """A replay makes the same frames, and the digest is the same whether or not the extras are recorded."""
        Y = max(y for y in self.sim.frames if y <= YEARS - 100)
        a = self.sim.fork(Y)
        for year in sorted(a.frames):
            if year <= Y and year > max(a.keyframes):
                for key in NEW:
                    self.assertTrue(same(a.frames[year][key], self.sim.frames[year][key]), (year, key))
        plain = F.extras
        try:
            F.extras = lambda sim: {}
            b = self.sim.fork(Y)
        finally:
            F.extras = plain
        self.assertEqual(a.digest(), b.digest())


if __name__ == "__main__":
    unittest.main()
