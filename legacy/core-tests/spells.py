"""Hold the Rust field of magic against Python's, from states captured in running histories.
    python legacy/core-tests/spells.py [name ...]"""

import sys

from sails import js, run
from histsim.sim.magic import Magic

CASES = {"second": (500, 1500, 2500), "poc": (1000, 2000, 2600)}


def capture(sim, magic, args):
    year, peoples = args
    if magic is not sim.magic or year % 5:
        return None
    magic.trial_row = int(peoples.pop.sum(0).argmax())
    return {"year": year, "land": js(sim.land), "pop": peoples.pop.ravel().tolist(), "scars": js(magic.scars),
            "strain": magic.strain.tolist(), "surge": magic.trial_row}


def results(sim, magic, args):
    out = {"base": magic.base, "strain": magic.strain.copy(), "factor": magic.species_factor().ravel(),
           "risk": magic.risk()}
    keep = magic.state()
    out["released"] = magic.surge(magic.trial_row, 300.0, -0.2)
    out |= {"strength": magic.strength.copy(), "after_surge": magic.strain.copy()}
    magic.load(keep)                      # (the trial surge is undone)
    return js(out)


def report(at, given, theirs):
    print(f"  {at}: {sum(v > 0 for v in theirs['base'])} rows with a field, {len(given['scars'])} scars,"
          f" strain up to {max(theirs['strain']):.3f}")


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], CASES, None, "spells", Magic, "step", capture, results, report))
