"""Hold Rust looks (founding, mixing, adapting, people) against Python's, from states captured in running histories.
Python draws from the Rust core's stream here (tests/stream.py), so that drawn things compare exactly.
    python legacy/core-tests/faces.py [name ...]"""

import sys
from types import SimpleNamespace

import numpy as np

import towns
from sails import js, run
from stream import Stream
from histsim.sim import looks as module
from histsim.sim.looks import Looks

module.rng = SimpleNamespace(generator=Stream, uniform=module.rng.uniform)      # (looks alone)
# looks are kept in single precision, and numpy's single-precision exp is an ulp off libm's now and then
towns.CLOSE = 3e-7
CASES = {"second": (500, 1500, 2400), "poc": (1000, 2000, 2600)}


def capture(sim, looks, args):
    year, peoples = args
    if looks is not sim.looks or year % 25:
        return None
    pop = peoples.pop
    rng = np.random.default_rng(year)
    # a founding to try: a few groups of each species on rows where people live
    groups = []
    for s in range(looks.S):
        lived = np.flatnonzero(pop[s] > 0)
        if lived.size > 40:
            groups += [(s, np.sort(rng.choice(lived, 12, replace=False))) for _ in range(3)]
    looks.trial = groups
    asked = []
    for s in range(looks.S):
        lived = np.flatnonzero(pop[s] > 0)
        asked += [[s, int(r), int(r) * 7 + year] for r in rng.choice(lived, min(5, lived.size), replace=False)]
    looks.asked = asked
    settled = [[[], []] for _ in range(looks.S)]
    for s, (rows, senders) in peoples.last_settled.items():
        settled[s] = [np.asarray(rows).tolist(), np.asarray(senders).tolist()]
    return {"year": year, "land": js(sim.land), "groups": [[s, rows.tolist()] for s, rows in groups],
            "avg": looks.avg.ravel().tolist(), "known": looks.known.ravel().tolist(), "hue": looks.hue.ravel().tolist(),
            "settled": settled, "pop": pop.ravel().tolist(), "farming": peoples.farming.ravel().tolist(),
            "under": [] if looks.mining is None else looks.mining.under.ravel().tolist(), "asked": asked}


def results(sim, looks, args):
    fresh = Looks.__new__(Looks)
    fresh.seed, fresh.species, fresh.pace, fresh.S = looks.seed, looks.species, looks.pace, looks.S
    fresh.reland(looks.world)
    fresh.avg, fresh.known, fresh.hue = np.zeros_like(looks.avg), np.zeros_like(looks.known), np.zeros_like(looks.hue)
    fresh.found(looks.trial)
    people = []
    for s, row, key in looks.asked:
        one = looks.person(s, row, key)
        hue = looks.hue_of(s, row, key)
        people.append({"one": one, "child": looks.person(s, row, key + 1, [one, looks.of(s, row)]),
                       "hue": None if hue is None else list(hue)})
    keep = looks.state()
    for s, row, _ in looks.asked:
        looks.moved(s, row, (row + 11) % sim.world.size, 0.3)
    out = {"founded_avg": fresh.avg.ravel(), "founded_known": fresh.known.ravel(), "founded_hue": fresh.hue.ravel(),
           "avg": looks.avg.ravel().copy(), "known": looks.known.ravel().copy(), "hue": looks.hue.ravel().copy(),
           "people": people}
    out = js(out)
    looks.load(keep)
    return out


def report(at, given, theirs):
    print(f"  {at}: {sum(theirs['known'])} rows with looks, {len(given['groups'])} trial groups,"
          f" {sum(p['hue'] is not None for p in theirs['people'])} hued of {len(theirs['people'])}")


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], CASES, None, "faces", Looks, "step", capture, results, report))
