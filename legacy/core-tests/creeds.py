"""Hold Rust faiths against Python's, from states captured at the realms' turns of running histories. Faiths are made
to arise and split far more often. Names come from the languages (stage 5) and are left out.
    python legacy/core-tests/creeds.py [name ...]"""

import sys

from sails import js, run
from histsim.sim.faiths import Faiths

CASES = {"second": tuple(range(1000, 2600)), "poc": tuple(range(1500, 2700))}
FIELDS = ("worships", "founded", "origin", "row", "species", "parent", "zeal", "ended", "towns", "peak")
count = {}


def capture(sim, belief, args):
    year, ctx = args
    places = ctx.places
    key = (sim.scenario.name if hasattr(sim.scenario, "name") else "", id(sim))
    count[key] = count.get(key, 0) + 1
    ctx.rate = ctx.rate * 4
    if count[key] % 12 or not belief.enabled or not len(places.row):
        return None
    n = len(places.row)
    belief.grow(n)
    realms = []
    for r in range(int(max(ctx.owner, default=-1)) + 1):
        realm = ctx.realms[r]
        ruler = realm["ruler"]
        realms.append([int(realm["faith"]), None if ruler is None else float(ctx.rulers[ruler]["traits"]["zeal"])])
    belief.before = len(belief.annals.log)
    return js({"year": year, "land": sim.land, "every": ctx.every, "rate": float(ctx.rate), "annals": belief.before,
               "towns": [[places.row[i], places.species[i], places.size[i], places.abandoned[i]] for i in range(n)],
               "routes": [] if ctx.trade is None else [list(x) for x in zip(ctx.trade.a, ctx.trade.b, ctx.trade.flow)],
               "owner": ctx.owner, "realms": realms,
               "hard": [[i, v[0], v[1], v[2], v[3], v[4] if len(v) > 4 else None] for i, v in ctx.hard.items()],
               "magic": ctx.magic_field if ctx.magic_on else None, "faith": belief.faith, "held": belief.held,
               "since": belief.since})


def results(sim, belief, args):
    return js({"held": belief.held, "since": belief.since,
               "faith": [{k: f[k] for k in FIELDS} for f in belief.faith],
               "annals": [{k: r[k] for k in ("id", "kind", "realms", "faiths", "settlements", "causes", "events", "why")}
                          for r in belief.annals.log[belief.before:]]})


def report(at, given, theirs):
    kinds = [r["kind"] for r in theirs["annals"]]
    if kinds or at.endswith("00"):
        print(f"  {at}: {sum(f['ended'] is None for f in theirs['faith'])} living faiths, "
              f"{ {k: kinds.count(k) for k in set(kinds)} }")


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], CASES, None, "creeds", Faiths, "turn", capture, results, report))
