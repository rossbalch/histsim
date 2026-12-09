"""Saving a history to bytes and resuming it (docs/app-plan.md, A7), and the library's signed saves."""

import tempfile
import unittest
from pathlib import Path

from histsim import scenario as S
from histsim.bundle import Bundle
from histsim.sim.engine import Runner, Simulation
from tests import fixture

POC = S.ROOT / "scenarios" / "poc.toml"


class Resume(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.bundle = Bundle(fixture.make(Path(cls.temp.name) / "world"))
        cls.scenario = S.load(POC)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.temp.cleanup()
        except PermissionError:
            pass

    def test_a_resumed_history_runs_on_as_the_saved_one_would_have(self):
        sim = Simulation(self.scenario, self.bundle, seed=3)
        sim.run(260)                                       # (past a keyframe, so that going back has one)
        saved = sim.save()
        again = Simulation.resume(self.scenario, self.bundle, saved)
        self.assertEqual(again.year, sim.year)
        self.assertEqual(again.digest(), sim.digest())
        self.assertEqual(sorted(again.frames), sorted(sim.frames))
        self.assertEqual(sorted(again.keyframes), sorted(sim.keyframes))
        if sim.kingdoms:
            self.assertEqual(len(again.realms.annals.log), len(sim.realms.annals.log))
        sim.run(60)
        again.run(60)
        self.assertEqual(again.digest(), sim.digest())
        back = again.fork(100)                             # (going back works on a resumed history too)
        self.assertEqual(back.year, 100)
        self.assertEqual(back.digest(), sim.fork(100).digest())

    def test_a_runner_saves_and_resumes_its_history(self):
        runner = Runner(self.scenario, self.bundle)
        try:
            with self.assertRaises(ValueError):
                runner.save()                              # (nothing to save before any years)
            runner.control({"action": "step", "years": 40})
            for _ in range(600):
                st = runner.status()
                if st["year"] >= 40 and not st["playing"]:
                    break
                import time
                time.sleep(0.1)
            saved = runner.save()
            year = runner.status()["year"]
            other = Runner(self.scenario, self.bundle)
            try:
                other.resume(saved)
                self.assertEqual(other.status()["year"], year)
                self.assertEqual(other.simulation.digest(), runner.simulation.digest())
                self.assertFalse(other.status()["playing"])
            finally:
                other.close()
        finally:
            runner.close()


if __name__ == "__main__":
    unittest.main()
