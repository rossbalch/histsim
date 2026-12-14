"""Hold Rust events against Python's, from states captured in running histories, with every kind of event forced and
chance made commoner. Names come from the languages (stage 5) and are left out.
    python legacy/core-tests/blows.py [name ...]"""

import copy
import sys

import numpy as np

from sails import js, run
from histsim.sim.events import Events, TYPES

CASES = {"second": (500, 501, 502, 1500, 1501, 2400, 2401), "poc": (1000, 1001, 1002, 2000, 2001, 2600)}
extra = []
real_step = Events.step


def step(self, year, peoples, commands=None):
    given = list(commands or []) + extra
    extra.clear()
    return real_step(self, year, peoples, given)


def force(self, year, peoples):
    """Make chance commoner, and in round years force one of every kind where many live."""
    if not hasattr(self, "usual_rate"):
        self.usual_rate = self.rate
    self.rate = {k: v * 40 for k, v in self.usual_rate.items()}
    if year % 100:
        return
    rng = np.random.default_rng(year)
    lived = np.flatnonzero((peoples.pop.sum(0) > 0) & ~self.world.drowned)
    ranked = lived[np.argsort(-peoples.pop.sum(0)[lived])][:200]
    for kind in TYPES:
        cmd = {"type": kind, "row": int(rng.choice(ranked)), "size": 2 + int(rng.integers(3))}
        if kind == "plague" and self.places is not None and len(self.places.living_ids()):
            best = max(self.places.living_ids(), key=lambda i: self.places.size[i])
            cmd = {"type": kind, "settlement": int(best), "row": int(self.places.row[best]), "size": 3}
        if kind == "sundering":
            cmd["how"] = "rise" if year % 200 == 0 else "sink"
        extra.append(cmd)


Events.step = step


def capture(sim, events, args):
    year, peoples = args[0], args[1]
    force(events, year, peoples)
    places, trade = events.places, events.network
    n = len(places.row)
    state = events.state()
    return js({"year": year, "land": sim.land, "state": state, "strain": sim.magic.strain,
               "scars": sim.magic.scars, "falls": bool(places.falls), "rate": [events.rate[k] for k in TYPES],
               "towns": [[places.row[i], places.species[i], places.size[i], places.abandoned[i],
                          places.trade[i] if i < len(places.trade) else 0.0] for i in range(n)],
               "routes": [] if trade is None else [list(x) for x in zip(trade.a, trade.b, trade.flow)],
               "commands": list(args[2] or []) + extra, "pop": peoples.pop.ravel()})


def record(r):
    out = {k: r[k] for k in ("id", "type", "year", "month", "lat", "lon", "row", "radius_km", "size", "causes",
                             "effects", "ended")}
    out["rows"], out["towns"] = r.get("rows", []), r.get("towns", [])
    out["path"] = [[p["year"], p["settlement"], p["from"], p["row"]] for p in r.get("path", [])]
    return out


class Later:
    def __init__(self, pop):
        self.pop = pop * 0.97
        total = self.pop.sum(0)
        self.last_killed, self.last_starved, self.last_unborn = (total[None] * f for f in (0.01, 0.02, 0.005))


def results(sim, events, args):
    year, peoples = args[0], args[1]
    cond = sim.conditions_seen
    written = int(sim.written_before)
    changes = [{k: c[k] for k in ("event", "sink", "flee", "raise", "up")} for c in events.land_changes]
    started = [record(r) for r in events.log[written:]]
    keys = ("log", "active", "_year_kill", "_year_harm", "other_kill", "other_harm", "resist", "_feet")
    saved = {k: getattr(events, k) for k in keys}
    for k, v in copy.deepcopy(saved).items():
        setattr(events, k, v)
    events.after(year, Later(peoples.pop))
    out = {"started": started, "records": [record(r) for r in events.log],
           "active": [[a["id"], a["end"], a["killed"], a["starved"], a.get("cooling_deaths"), a.get("births_lost")]
                      for a in events.active],
           "quiet_until": events.quiet_until, "resist": sorted([r, v[0], v[1]] for r, v in events.resist.items()),
           "farm_factor": cond.farm_factor, "wild_factor": cond.wild_factor, "death": cond.death,
           "species_death": [] if cond.species_death is None else cond.species_death.ravel(), "changes": changes,
           "voided": len(events.voided) - sim.voided_before, "strength": sim.magic.strength,
           "abandoned": events.places.abandoned}
    out = js(out)
    for k, v in saved.items():
        setattr(events, k, v)
    return out


def noted(self, year, peoples, commands=None):
    """Keep what `step` returned, and how long the log was before it, for `results`."""
    engine = ENGINE[0]
    engine.written_before, engine.voided_before = len(self.log), len(self.voided)
    engine.conditions_seen = out = step(self, year, peoples, commands)
    return out


ENGINE = [None]
Events.step = noted
_capture = capture


def capture_for(sim, events, args):
    ENGINE[0] = sim
    return _capture(sim, events, args)


def report(at, given, theirs):
    kinds = sorted({r["type"] for r in theirs["started"]})
    print(f"  {at}: {len(theirs['started'])} started ({', '.join(kinds)}), {len(theirs['active'])} running, "
          f"{len(theirs['changes'])} land changes")


if __name__ == "__main__":
    import histsim.sim.engine as engine_module
    begin = engine_module.Simulation.__init__

    def init(self, *args, **kwargs):
        ENGINE[0] = self
        begin(self, *args, **kwargs)

    engine_module.Simulation.__init__ = init
    sys.exit(run(sys.argv[1:], CASES, None, "blows", Events, "step", capture_for, results, report))
