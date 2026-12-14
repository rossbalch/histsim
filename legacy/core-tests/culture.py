"""Hold Rust's culture (dress, emblems, signs) against Python's, from states captured in running histories.
    python legacy/core-tests/culture.py [name ...]"""

import sys

import numpy as np

import sails
import towns as common
from histsim.sim.culture import Culture

CASES = {"second": (1000, 1525, 2000, 2500), "poc": (1000, 1500, 2025, 2500)}
theirs = {}


def capture(sim, c, args):
    year, peoples, comm, trade = args
    T, R, P = sim.tongues, sim.realms, sim.settlements
    lang = T.language_of()
    ids = P.living_ids()
    rows = P.rows_of(ids)
    keep = ("id", "ended", "capital", "species", "titles", "parent", "meaning", "lang_id", "rulers", "first_capital",
            "faith")
    js = sails.js
    given = {
        "year": year, "land": js(sim.land), "kingdoms": c.kingdoms, "state": js(c.state()),
        "speech": {"lang_of": lang.tolist(), "parent": list(T.l_parent), "died": list(T.l_died),
                   "family": [T.family(i) for i in range(len(T.l_name))]},
        "pop": peoples.pop.ravel().tolist(), "farming": np.asarray(peoples.farming, np.float64).ravel().tolist(),
        "tech": np.asarray(peoples.tech).ravel().tolist(), "comm": comm.ravel().tolist(),
        "places": [[int(i), int(P.row[i]), int(P.species[i]), float(P.size[i]), float(P.trade[i])] for i in ids],
        "town_rows": [int(x) for x in P.row], "town_species": [int(x) for x in P.species],
        "owner": [int(x) for x in R.owner],
        "realms": [{k: r.get(k) for k in keep} for r in R.realm_list],
        "rulers": [{"id": r["id"], "meaning": r.get("meaning"), "traits": {"zeal": r["traits"]["zeal"]}}
                   for r in R.ruler_list],
        "faiths": [{"worships": f.get("worships"), "parent": f.get("parent")} for f in R.belief.faith],
        "log": js(R.annals.log),
        "trade": js([list(x) for x in trade.contacts(comm)]) if trade is not None else None,
    }
    return given


def results(sim, c, args):
    return {"state": sails.js(c.state())}


def report(at, given, out):
    s = out["state"]
    print(f"  {at}: {len(s['wear'])} peoples, {sum(len(x) for x in s['changes'])} changes, "
          f"{sum(len(v) for v in s['arms'].values())} arms versions, {len(s['signs'])} signs")


if __name__ == "__main__":
    sys.exit(sails.run(sys.argv[1:], CASES, None, "culture", Culture, "step", capture, results, report))
