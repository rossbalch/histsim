"""Hold the Rust trade routes against the Python ones, from states captured in running histories.
    python legacy/core-tests/routes.py [name ...]"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

import towns as common
from towns import CORE, ROOT, load, plain, state, Bundle, Simulation
from histsim.sim.trade import Trade

CASES = {"second": (1600, 2400), "poc": (1400, 2000, 2600)}


def aid(trade, peoples) -> dict:
    out = {}
    econ, mining, sea = trade.economy, trade.mining, trade.seafaring
    if econ is not None:
        out["mobility"], out["sea"] = econ.effect("mobility").tolist(), econ.effect("sea").tolist()
        out["sup"], out["worth"] = econ.sup.ravel().tolist(), econ.worth.tolist()
    if mining is not None:
        if mining.open.any():
            out["tunnels"] = np.asarray(mining.tunnels(), bool).tolist()
        out["mined"] = np.asarray(mining.output, float).tolist()
    if sea is not None:
        out["open"] = np.asarray(sea.open_edges(peoples.pop), bool).tolist()
        out["ships"] = np.maximum(sea.row_level(peoples.pop), 0).astype(int).tolist()
    return out


def main() -> int:
    common.build()
    tool = next(p for p in (CORE / "target" / "release" / "examples").glob("routes*") if p.suffix in ("", ".exe"))
    failures, numbers = [], 0

    def same(a, b, at):
        nonlocal numbers
        if isinstance(b, list):
            if not isinstance(a, list) or len(a) != len(b):
                failures.append(f"{at}: {None if a is None else len(a)} entries, Python {len(b)}")
                return
            for i, (x, y) in enumerate(zip(a, b)):
                same(x, y, f"{at}[{i}]")
            return
        numbers += 1
        if isinstance(b, float) and np.isinf(b):
            b = None
        if b is None or a is None or isinstance(b, bool):
            if a != b:
                failures.append(f"{at}: {a!r} and {b!r}")
        elif abs(a - b) > common.CLOSE * max(1.0, abs(b)):
            failures.append(f"{at}: {a} and {b}")

    with tempfile.TemporaryDirectory(prefix="histsim-routes-") as tmp:
        for name in sys.argv[1:] or CASES:
            file = ROOT / "scenarios" / f"{name}.toml"
            scenario = load(file)
            sim = Simulation(scenario, Bundle(scenario.bundle))
            wanted = set(CASES.get(name, (1000,)))
            captured = []
            real = Trade.step

            def step(self, year, settlements, peoples=None):
                if year not in wanted or self is not sim.trade or settlements is None:
                    return real(self, year, settlements, peoples)
                given = {"year": year, "towns": state(settlements), "land": json.loads(json.dumps(sim.land, default=plain)),
                         "territory": self.territory.tolist(), "pop": peoples.pop.ravel().tolist(),
                         "comm": sim.comm.ravel().tolist(), **aid(self, peoples)}
                real(self, year, settlements, peoples)
                after = json.loads(json.dumps(self.state(), default=plain))
                after["places"] = [settlements.trade.tolist(), settlements.market.tolist()]
                after["contacts"] = [list(c) for c in self.contacts(sim.comm)]
                captured.append((given, after))

            Trade.step = step
            while sim.year < max(wanted):
                sim.step()
            Trade.step = real
            for given, after in captured:
                at = f"{name} year {given['year']}"
                path = Path(tmp) / f"{name}-{given['year']}.json"
                path.write_text(json.dumps(given))
                done = subprocess.run([str(tool), str(file), str(ROOT), str(path)], capture_output=True, text=True)
                if done.returncode:
                    failures.append(f"{at}: {done.stderr.strip()[:300]}")
                    continue
                got = json.loads(done.stdout)
                for key, theirs in after.items():
                    if key != "year":
                        same(got[key], theirs, f"{at} {key}")
                print(f"  {at}: {len(after['a'])} routes ({sum(1 for x in after['lane'] if x)} by sea lane),"
                      f" {len(after['contacts'])} contacts; extras: {sorted(k for k in given if k in ('sup', 'tunnels', 'mined', 'open'))}")
    print(f"{numbers} values compared")
    for f in failures[:15]:
        print("  FAIL", f)
    print(f"{len(failures)} differences" if failures else "the same")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
