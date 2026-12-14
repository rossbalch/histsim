"""Hold the Rust economy (goods, industry, knowledge, wealth) against Python's, from states captured in running
histories.
    python legacy/core-tests/wares.py [name ...]"""

import sys

import numpy as np

from sails import folk, js, run
from histsim.sim.economy import Economy

CASES = {"second": (1000, 1600, 2400), "poc": (1200, 2000, 2600)}
magic0 = {}


class Conditions:
    def __init__(self, rows):
        self.farm_factor, self.wild_factor = np.ones(rows), np.ones(rows)
        self.death = np.full(rows, 0.01)


def state(eco):
    s = eco.state()
    return {"known": s["known"].T, "since": s["since"].T, "ferment": s["ferment"], "wealth": s["wealth"],
            "arms": s["arms"], "sup": s["sup"], "lost": s["lost"], "counts": s["counts"], "first": s["first"]}


def capture(sim, eco, args):
    year, places, trade, peoples = args
    if eco is not sim.economy or year % 10 or trade is None:
        return None
    n = len(places.row)
    orders = {"hop": None, "learn": None, "wealth": None, "farm": None}
    if eco.politics is not None:
        orders = {"hop": eco.politics.hop_factor(trade.a, trade.b),
                  **{k: eco.politics.place_effect(k, n) for k in ("learn", "wealth", "farm")}}
    return {"year": year, "land": js(sim.land), **folk(sim, peoples), "magic0": magic0.get(id(sim), []),
            "state": js(state(eco)), "patron": [[int(k), float(v)] for k, v in eco.patron.items()],
            "towns": [[int(places.row[i]), int(places.abandoned[i]), float(places.size[i])] for i in range(n)],
            "territory": trade.territory.tolist(),
            "routes": js([list(x) for x in zip(trade.a, trade.b, trade.flow,
                                                np.where(np.isfinite(trade.cost), trade.cost, 1e30), trade.sea)]),
            "ships": [] if eco.seafaring is None else eco.seafaring.row_level(peoples.pop).tolist(),
            "miners": [] if eco.mining is None else eco.mining.knows.ravel().tolist(),
            "cleared": [] if eco.woods is None else eco.woods.cleared.tolist(),
            "magic": [] if eco.magic is None else eco.magic.strength.tolist(), "orders": js(orders)}


def results(sim, eco, args):
    places, trade = args[1], args[2]
    out = state(eco)
    cond = Conditions(sim.world.size)
    eco.apply(args[0], cond)
    n = len(places.row)
    pairs = [(i - 1, i) for i in range(1, n, 7)]
    a, b = [p[0] for p in pairs], [p[1] for p in pairs]
    out |= {"suit": eco.suit.ravel(), "price": eco.price.ravel(), "recent": eco.recent,
            "town_wealth": places.wealth, "town_health": places.health, "farm_factor": cond.farm_factor,
            "wild_factor": cond.wild_factor, "death": cond.death, "complement": eco.complement(a, b),
            "covets": [eco.covets(x, y) for x, y in pairs]}
    return js(out)


def report(at, given, theirs):
    print(f"  {at}: {len(theirs['wealth'])} places, {sum(map(sum, theirs['known']))} things known,"
          f" {len(theirs['recent'])} learned this update, {theirs['lost']} lost")


# the economy's layers are built from the magic field as it starts: remember it
real_init = Economy.__init__


def init(self, world, scenario, seed, magic=None):
    real_init(self, world, scenario, seed, magic)
    self.started_with = [] if magic is None else np.asarray(magic.strength).tolist()


Economy.__init__ = init
real_capture = capture


def capture_with_magic(sim, eco, args):
    magic0[id(sim)] = eco.started_with
    return real_capture(sim, eco, args)


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], CASES, None, "wares", Economy, "step", capture_with_magic, results, report))
