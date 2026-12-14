"""Hold Rust's chronicle (the annals told as sentences) against Python's, on the annals of running histories.
    python legacy/core-tests/chronicle.py [name ...]"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

import towns as common
from towns import CORE, ROOT, load, plain, Bundle, Simulation

CASES = {"second": (1500, 2600), "poc": (1500, 2600)}


def js(v):
    return json.loads(json.dumps(v, default=plain))


def book(sim) -> dict:
    R, places = sim.realms, sim.settlements
    keep = ("name", "titles", "peak_towns", "regime_log", "rulers", "ended")
    rulers = [{k: r.get(k) for k in ("name", "number", "epithet", "reign_end", "died", "species", "traits")}
              for r in R.ruler_list]
    return js({"seed": R.seed, "log": R.annals.log, "realms": [{k: r.get(k) for k in keep} for r in R.realm_list],
               "rulers": rulers, "faiths": [{k: f.get(k) for k in ("name", "prophet", "worships")} for f in R.belief.faith],
               "lifespan": list(R.lifespan), "town_names": [n or "" for n in places.name],
               "town_named": list(places.named), "events": [{"name": e["name"]} for e in sim.events.log],
               "species": R.species})


def python_told(sim):
    teller = sim.realms.teller(sim.settlements, sim.events)
    said = []
    for a in sim.realms.annals.log:
        try:
            said.append(teller.sentence(a))
        except Exception as e:                       # (a record Python itself cannot tell)
            said.append(f"raised {type(e).__name__}")
    lines = lambda rows: [[r["id"], r["year"], r["kind"], r["text"]] for r in rows]
    try:
        world = lines(teller.chronicle(most=0))
        realms = [lines(teller.chronicle(realm=r, most=0)) for r in range(len(sim.realms.realm_list))]
        stories = [lines(teller.story(i)["story"]) for i in range(len(sim.settlements.row))]
    except Exception as e:
        return said, None, None, None, repr(e)
    return said, world, realms, stories, None


def main(names):
    common.build()
    tool = next(p for p in (CORE / "target" / "release" / "examples").glob("chronicle*") if p.suffix in ("", ".exe"))
    failures, told, kinds = [], 0, {}
    with tempfile.TemporaryDirectory(prefix="histsim-chronicle-") as tmp:
        for name in names or CASES:
            scenario = load(ROOT / "scenarios" / f"{name}.toml")
            sim = Simulation(scenario, Bundle(scenario.bundle))
            for year in CASES[name]:
                while sim.year < year:
                    sim.step()
                at = f"{name} year {year}"
                said, world, realms, stories, error = python_told(sim)
                if error:
                    failures.append(f"{at}: Python raised {error}")
                    continue
                path = Path(tmp) / f"{name}-{year}.json"
                path.write_text(json.dumps(book(sim)))
                done = subprocess.run([str(tool), str(scenario.bundle), str(ROOT), str(path)], capture_output=True,
                                      text=True)
                if done.returncode:
                    failures.append(f"{at}: {done.stderr.strip()[:300]}")
                    continue
                got = json.loads(done.stdout)
                for i, (a, b) in enumerate(zip(got["said"], said)):
                    kind = sim.realms.annals.log[i]["kind"]
                    if isinstance(b, str) and b.startswith("raised "):
                        continue
                    kinds[kind] = kinds.get(kind, 0) + 1
                    told += 1
                    if a != b:
                        failures.append(f"{at} record {i} ({kind}): {a!r} and {b!r}")
                for label, mine, theirs in (("world", got["world"], world), ("realms", got["realms"], realms),
                                            ("stories", got["stories"], stories)):
                    if mine != theirs:
                        failures.append(f"{at} {label} chronicle differs")
                print(f"  {at}: {len(said)} records, {len(world)} in the world chronicle", flush=True)
    print(f"{told} sentences compared; kinds: " + ", ".join(f"{k} {n}" for k, n in sorted(kinds.items())))
    for f in failures[:20]:
        print("  FAIL", f[:400])
    print(f"{len(failures)} differences")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
