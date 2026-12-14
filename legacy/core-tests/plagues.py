"""Hold Rust sickness and hunger (plague, famine, shortage, migration) against Python's, from states captured in running
histories. Sickness is made ten times as likely, so that there is plenty of it.
    python legacy/core-tests/plagues.py [name ...]"""

import sys

import numpy as np

from sails import folk, js, run
from histsim.sim.disease import Disease
from histsim.sim.economy import Economy

# years in a run of ten: the first few of each ten are compared
CASES = {"second2": tuple(y - 1 for s in (1200, 1600, 2000, 2400) for y in range(s, s + 40, 5)),
         "poc2": tuple(y - 1 for s in (1400, 2000, 2400) for y in range(s, s + 40, 5))}

real_init = Economy.__init__


def init(self, world, scenario, seed, magic=None):
    real_init(self, world, scenario, seed, magic)
    self.started_with = [] if magic is None else np.asarray(magic.strength).tolist()


Economy.__init__ = init


def state(d):
    s = d.state()
    for strain in s["strains"]:
        if strain.get("done"):
            strain.pop("seen", None)
    if s["spell"] is not None:
        s["spell"] = {k: v.ravel() if isinstance(v, np.ndarray) else v for k, v in s["spell"].items()}
    return js(s)


def capture(sim, disease, args):
    year = args[1]
    if disease.rate["plague"] < 5:
        disease.rate["plague"] = 10.0
    places, trade, eco = sim.settlements, sim.trade, sim.economy
    n = len(places.row)
    if trade is None or n == 0:
        return None
    # shortages are rare: in some updates places are made to lose the staples they and their partners had
    if eco is not None and eco.year == year and year % 20 == 0:
        rng = np.random.default_rng(year)
        bare = np.flatnonzero(rng.random(eco.sup.shape[0]) < 0.7)
        eco.sup[bare] = 0.0
        for i in range(n):
            disease.got[i] = [0.9, 0.9, 0, -1]
    kingdoms = getattr(sim, "kingdoms", False)
    ravaged = []
    for when, rows, share, ravage, until in getattr(sim.realms, "pending", []) if kingdoms else []:
        if ravage > 0 and when <= year <= until:
            ravaged += np.asarray(rows).tolist()
    return {"year": year, "land": js(sim.land), **folk(sim, sim.peoples), "starved": sim.peoples.last_starved.ravel().tolist(),
            "towns": [[int(places.row[i]), int(places.abandoned[i]), float(places.size[i]), float(places.trade[i]),
                       int(places.species[i])] for i in range(n)],
            "names": [places.name[i] or None for i in range(n)],
            "routes": js([list(x) for x in zip(trade.a, trade.b, trade.flow, trade.sea)]),
            "territory": trade.territory.tolist(),
            "economy": None if eco is None else {"year": eco.year, "known": js(eco.known.T), "sup": js(eco.sup)},
            "magic0": [] if eco is None else eco.started_with,
            "climate": None if getattr(sim, "climate", None) is None else True,
            "rates": disease.rate, "state": state(disease),
            "owner": sim.realms.owner.tolist() if kingdoms else None,
            "at_war": sorted({int(w[k]) for w in getattr(sim.realms, "war", []) if w.get("ended") is None
                              for k in ("a", "b")}) if kingdoms else [],
            "ravaged": ravaged}


def results(sim, disease, args):
    records = []
    annals = Disease._annals(sim)
    real = None if annals is None else annals.add

    def add(year, kind, **kwargs):
        records.append({"year": year, "kind": kind, **{k: kwargs.get(k, []) for k in ("realms", "settlements", "why")},
                        "figures": kwargs.get("figures")})
        return real(year, kind, **kwargs)

    # (step has been run: do the same to the year's records, then bring the next year's deaths)
    class Next:
        death = np.full(sim.world.size, 0.01)

    if annals is not None:
        annals.add = add
        records.extend(disease.stepped)
    disease.apply(sim, args[1] + 1, Next)
    if annals is not None:
        annals.add = real
    out = state(disease)
    out |= js({"records": records, "pop": sim.peoples.pop.ravel(), "farming": sim.peoples.farming.ravel(),
               "comm": sim.comm.ravel(), "death": Next.death})
    return out


# the records `step` itself writes: caught as it runs
real_step = Disease.step


def step(self, sim, year):
    self.stepped = []
    annals = Disease._annals(sim)
    if annals is None:
        return real_step(self, sim, year)
    real = annals.add

    def add(when, kind, **kwargs):
        self.stepped.append({"year": when, "kind": kind,
                             **{k: kwargs.get(k, []) for k in ("realms", "settlements", "why")},
                             "figures": kwargs.get("figures")})
        return real(when, kind, **kwargs)

    annals.add = add
    try:
        return real_step(self, sim, year)
    finally:
        annals.add = real


Disease.step = step


def report(at, given, theirs):
    report.n = getattr(report, "n", 0) + 1
    if report.n % 8 == 0:
        print(f"  {at}: {theirs['counts']}, {sum(not s['done'] for s in theirs['strains'])} plagues running,"
              f" {len(theirs['hunger'])} hungry, {theirs['moved']:.0f} moved")


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], CASES, None, "plagues", Disease, "step", capture, results, report))
