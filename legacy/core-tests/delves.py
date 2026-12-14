"""Hold Rust mining (learning, working, digging, dangers, holds) against Python's, from states captured in running
histories. Place names are left out of the capture (tongues are stage 5).
    python legacy/core-tests/delves.py [name ...]"""

import sys

import numpy as np

from sails import folk, js, run
from histsim.sim.mining import Mining

CASES = {"second": (1000, 2000, 2400), "poc": (1200, 2000, 2600)}


def flat(state):
    return js({k: v.ravel() if isinstance(v, np.ndarray) else v for k, v in state.items()})


def capture(sim, mining, args):
    if mining is not sim.mining or args[0] % 25:
        return None
    mining.tongues = mining.realms = None
    rows = sim.world.size
    rng = np.random.default_rng(args[0])
    # few holds arise in these years of their own: from the second chosen year on, people are set digging
    mining.stirred = getattr(mining, "stirred", 0) + 1
    if mining.stirred > 1:
        lived = sim.peoples.pop >= 100
        mining.knows |= lived & (rng.random(lived.shape) < 0.5)
        mining.under[:] = np.where(lived, np.maximum(mining.under, rng.uniform(-0.4, 0.7, lived.shape)), mining.under)
        mining.left[:] = np.minimum(mining.left, rng.uniform(0.05, 1.0, rows))
        mining.magic = type("Stirred", (), {"strength": rng.uniform(0.0, 40.0, rows)})()
        mining.magical = True
    farm, wild = rng.uniform(0.1, 1.3, rows), rng.uniform(0.1, 1.3, rows)
    mining.trial = farm, wild
    return {"year": args[0], "land": js(sim.land), "state": flat(mining.state()), **folk(sim, sim.peoples),
            "magical": mining.magical, "strength": mining.magic.strength.tolist() if mining.magical else [],
            "farm_factor": farm.tolist(), "wild_factor": wild.tolist()}


def results(sim, mining, args):
    out = flat(mining.state())

    class Bad:
        farm_factor, wild_factor = mining.trial
        species_factor = np.ones((mining.S, sim.world.size))

    mining.shelter(Bad)
    pop = sim.peoples.pop
    out |= js({"pop": pop.ravel(), "forage_k": sim.peoples.forage_k.ravel(), "sheltered": Bad.species_factor.ravel(),
               "defence": [mining.defence(r, pop) for r in range(0, sim.world.size, 37)],
               "tunnels": mining.tunnels()})
    return out


def report(at, given, theirs):
    print(f"  {at}: {sum(theirs['knows'])} rows know mining, {len(theirs['holds'])} holds, {len(theirs['log'])} tales,"
          f" {sum(theirs['tunnels'])} ways under")


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], CASES, None, "delves", Mining, "step", capture, results, report))
