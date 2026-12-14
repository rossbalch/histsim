"""Hold Rust raiding against Python's, from states captured in running histories. Raids are made five times as common.
    python legacy/core-tests/forays.py [name ...]"""

import sys

import numpy as np

from sails import folk, js, run
from histsim.sim.raids import Raids

CASES = {"second": tuple(range(1599, 1700, 10)) + tuple(range(2399, 2500, 10)),
         "poc": tuple(range(1999, 2100, 10)) + tuple(range(2499, 2600, 10))}


def state(r):
    s = r.state()
    return js({**s, "towns": {str(k): v for k, v in s["towns"].items()}, "bands": {str(k): v for k, v in s["bands"].items()}})


def capture(sim, raids, args):
    raids.rate = max(raids.rate, 5.0)
    kingdoms = getattr(sim, "kingdoms", False)
    places = sim.settlements
    return {"year": args[1], "land": js(sim.land), **folk(sim, sim.peoples),
            "starved": sim.peoples.last_starved.ravel().tolist(), "cleared": sim.woods.cleared.tolist(),
            "towns": [[int(places.row[i]), int(places.abandoned[i])] for i in range(len(places.row))],
            "territory": None if sim.trade is None else sim.trade.territory.tolist(),
            "owner": sim.realms.owner.tolist() if kingdoms else None, "rate": raids.rate, "state": state(raids)}


struck = []
real_strike = Raids._strike


def strike(self, sim, year, s, town, realm, community, motive, odds, rows, camps):
    first = f"{realm}:{s}" not in self.begun
    dead = int(round(float(sim.peoples.pop[:, rows].sum()) * 0.03 * odds))
    struck.append({"species": s, "town": town, "realm": realm, "motive": motive, "dead": dead, "first": first})
    return real_strike(self, sim, year, s, town, realm, community, motive, odds, rows, camps)


Raids._strike = strike
real_step = Raids.step


def step(self, sim, year):
    struck.clear()
    return real_step(self, sim, year)


Raids.step = step


class Next:
    species_death = None

    def __init__(self, rows):
        self.farm_factor = np.ones(rows)


def results(sim, raids, args):
    now = list(struck)
    out = state(raids)
    keep = raids.raids
    cond = Next(sim.world.size)
    raids.apply(sim, args[1] + 1, cond)
    out["raids"] = state(raids)["raids"]
    raids.raids = keep
    out["begun"] = sorted(out["begun"])
    out |= js({"struck": now, "farm_factor": cond.farm_factor,
               "species_death": [] if cond.species_death is None else cond.species_death.ravel()})
    return out


def report(at, given, theirs):
    if theirs["struck"]:
        print(f"  {at}: {len(theirs['struck'])} raids, motives {sorted({x['motive'] for x in theirs['struck']})}")


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], CASES, None, "forays", Raids, "step", capture, results, report))
