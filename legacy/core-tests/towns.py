"""Hold the Rust settlements against the Python ones, from states captured in running histories: a year's update,
then strikes, destruction, drowning and a colony on a copy.
    python legacy/core-tests/towns.py [name ...]"""

import copy
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

CORE = Path(__file__).resolve().parents[2] / "core"
ROOT = CORE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "legacy" / "python"))
from histsim.bundle import Bundle
from histsim.scenario import load
from histsim.sim.engine import Simulation
from histsim.sim.settlements import Settlements

CASES = {"second": (1600, 2000, 2400), "poc": (1400, 2000, 2400, 2600)}
CLOSE = 1e-9


def build() -> Path:
    cargo = shutil.which("cargo") or str(Path.home() / ".cargo" / "bin" / "cargo")
    subprocess.run([cargo, "build", "--release", "--offline", "--examples"], cwd=CORE, check=True, capture_output=True)
    return next(p for p in (CORE / "target" / "release" / "examples").glob("towns*") if p.suffix in ("", ".exe"))


def plain(v):
    if isinstance(v, np.ndarray):
        return v.tolist()
    if isinstance(v, (np.integer, np.floating, np.bool_)):
        return v.item()
    raise TypeError(type(v))


def state(towns: Settlements) -> dict:
    s = json.loads(json.dumps(towns.state(), default=plain))
    s["gone_now"] = list(towns.gone_now)
    return s


def trial(towns: Settlements, peoples, comm, year: int):
    """Everything that can befall places, on a copy. Returns (what was done, the state after, the people after)."""
    t = Settlements(towns.world, SCENARIO, towns.seed)
    t.load(towns.state())
    p = copy.copy(peoples)
    for key, value in vars(peoples).items():
        if isinstance(value, np.ndarray):
            setattr(p, key, value.copy())
    t.peoples, t.comm = p, comm.copy()
    ids = t.living_ids().tolist()
    do = {"strike": ids[::7], "destroy": ids[::11], "drown": [t.row[i] for i in ids[::13]], "found": []}
    for i in do["strike"]:
        t.strike(i, 0.4, year, {"kind": "war"})
    for i in do["destroy"]:
        t.destroy(i, year, {"kind": "flood"})
    t.drown(do["drown"], year, 3)
    do["risen"] = t.risen(do["drown"], year)
    for s in range(p.pop.shape[0]):
        for row in np.argsort(-p.pop[s], kind="stable")[:400].tolist():
            if t.found_at(row, year, s, 500.0) is not None:
                do["found"].append([row, s])
                break
            do["found"].append([row, s])
    return do, state(t), p.pop


def main() -> int:
    global SCENARIO
    tool = build()
    failures, numbers, places = [], 0, 0

    def same(a, b, at):
        nonlocal numbers
        if isinstance(b, dict):
            for k in sorted(set(a or {}) | set(b)):
                same((a or {}).get(k), b.get(k), f"{at}.{k}")
        elif isinstance(b, list):
            if not isinstance(a, list) or len(a) != len(b):
                failures.append(f"{at}: {None if a is None else len(a)} entries, Python {len(b)}")
                return
            for i, (x, y) in enumerate(zip(a, b)):
                same(x, y, f"{at}[{i}]")
        elif isinstance(b, float) or (isinstance(b, int) and not isinstance(b, bool) and isinstance(a, float)):
            numbers += 1
            if a is None or abs(a - b) > CLOSE * max(1.0, abs(b)):
                failures.append(f"{at}: {a} and {b}")
        else:
            numbers += 1
            if a != b:
                failures.append(f"{at}: {a!r} and {b!r}")

    with tempfile.TemporaryDirectory(prefix="histsim-towns-") as tmp:
        for name in sys.argv[1:] or CASES:
            file = ROOT / "scenarios" / f"{name}.toml"
            SCENARIO = load(file)
            sim = Simulation(SCENARIO, Bundle(SCENARIO.bundle))
            wanted = set(CASES.get(name, (5, 400, 800)))
            captured = []
            real = Settlements.step

            def step(self, year, peoples, comm=None, tongues=None):
                if year not in wanted or self is not sim.settlements:
                    return real(self, year, peoples, comm, tongues)
                before = state(self)
                n = len(self.row)
                rule = None
                if self.politics is not None and n:
                    rule = np.asarray(self.politics.place_effect("growth", n) * np.ones(n))
                    if hasattr(self.politics, "capital_pull"):
                        rule = rule * self.politics.capital_pull(self.size)
                given = {"year": year, "state": before, "land": json.loads(json.dumps(sim.land, default=plain)), "rule": None if rule is None else rule.tolist(),
                         "pop": peoples.pop.ravel().tolist(), "farming": peoples.farming.ravel().tolist(),
                         "soil": peoples.soil.tolist(), "comm": comm.ravel().tolist(),
                         "below": None if getattr(peoples, "below", None) is None else peoples.below.ravel().tolist()}
                real(self, year, peoples, comm, None)              # (naming is the languages' work, stage 5)
                after = state(self)
                given["do"], after_trial, pop = trial(self, peoples, comm, year)
                captured.append((given, after, after_trial, pop.copy()))
                if tongues is not None:
                    self._name(tongues, peoples.pop, year)

            Settlements.step = step
            while sim.year < max(wanted):
                sim.step()
            Settlements.step = real
            for given, after, after_trial, pop in captured:
                at = f"{name} year {given['year']}"
                path = Path(tmp) / f"{name}-{given['year']}.json"
                path.write_text(json.dumps(given))
                done = subprocess.run([str(tool), str(file), str(ROOT), str(path)], capture_output=True, text=True)
                if done.returncode:
                    failures.append(f"{at}: {done.stderr.strip()[:300]}")
                    continue
                got = json.loads(done.stdout)
                skip = ("name", "meaning", "language", "named")
                for key, theirs in (("after", after), ("trial", after_trial)):
                    for k in skip:
                        theirs.pop(k, None)
                    same(got[key], theirs, f"{at} {key}")
                same(got["pop"], pop.ravel().tolist(), f"{at} pop")
                places += len(after["row"])
                print(f"  {at}: {len(after['row'])} places, {sum(a >= 0 for a in after['abandoned'])} ruins,"
                      f" {sum(1 for _, _ in given['do']['found'])} colony tries")
    print(f"{places} places, {numbers} values compared")
    for f in failures[:15]:
        print("  FAIL", f)
    print(f"{len(failures)} differences" if failures else "the same")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
