"""Hold Rust seafaring (sea lanes, invention, spread, voyages) against Python's, from states captured in running
histories.
    python legacy/core-tests/sails.py [name ...]"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

import towns as common
from towns import CORE, ROOT, load, plain, Bundle, Simulation
from histsim.sim.seafaring import Seafaring

CASES = {"second": (600, 1600, 2400), "poc": (800, 1600, 2600)}


def js(v):
    return json.loads(json.dumps(v, default=plain))


def run(scenarios, cases, fields, tool_name, owner, method, capture, results, report):
    """Capture `method` of one of the engine's systems in chosen years, have Rust do those years, compare."""
    common.build()
    tool = next(p for p in (CORE / "target" / "release" / "examples").glob(f"{tool_name}*") if p.suffix in ("", ".exe"))
    failures, numbers = [], 0

    def same(a, b, at):
        nonlocal numbers
        if isinstance(b, dict):
            for k in sorted(set(a or {}) | set(b)):
                same((a or {}).get(k), b.get(k), f"{at}.{k}")
            return
        if isinstance(b, list):
            if not isinstance(a, list) or len(a) != len(b):
                failures.append(f"{at}: {None if a is None else len(a)} entries, Python {len(b)}")
                return
            for i, (x, y) in enumerate(zip(a, b)):
                same(x, y, f"{at}[{i}]")
            return
        numbers += 1
        if isinstance(b, float) and not np.isfinite(b):
            b = None
        if b is None or a is None or isinstance(b, (bool, str)):
            if a != b:
                failures.append(f"{at}: {a!r} and {b!r}")
        elif abs(a - b) > common.CLOSE * max(1.0, abs(b)):
            failures.append(f"{at}: {a} and {b}")

    with tempfile.TemporaryDirectory(prefix=f"histsim-{tool_name}-") as tmp:
        for name in scenarios or cases:
            file = ROOT / "scenarios" / f"{name}.toml"
            scenario = load(file)
            sim = Simulation(scenario, Bundle(scenario.bundle))
            wanted = set(cases.get(name, (1000,)))
            captured = []
            real = getattr(owner, method)

            def wrapped(self, *args, **kwargs):
                if (args[0] if args and isinstance(args[0], int) else sim.year) not in wanted:
                    return real(self, *args, **kwargs)
                given = capture(sim, self, args)
                if given is None:
                    return real(self, *args, **kwargs)
                out = real(self, *args, **kwargs)
                captured.append((given, results(sim, self, args)))
                return out

            setattr(owner, method, wrapped)
            while sim.year < max(wanted):
                sim.step()
            setattr(owner, method, real)
            for i, (given, theirs) in enumerate(captured):
                at = f"{name} year {given['year']}"
                path = Path(tmp) / f"{name}-{i}.json"
                path.write_text(json.dumps(given))
                done = subprocess.run([str(tool), str(file), str(ROOT), str(path)], capture_output=True, text=True)
                if done.returncode:
                    failures.append(f"{at}: {done.stderr.strip()[:300]}")
                    continue
                got = json.loads(done.stdout)
                for key in fields or theirs:
                    same(got.get(key), theirs[key], f"{at} {key}")
                report(at, given, theirs)
    print(f"{numbers} values compared")
    for f in failures[:15]:
        print("  FAIL", f)
    print(f"{len(failures)} differences" if failures else "the same")
    return 1 if failures else 0


def folk(sim, peoples) -> dict:
    out = {k: getattr(peoples, k).ravel().tolist() for k in ("pop", "farming", "tech", "farmed_since", "soil")}
    out["under"] = None if peoples.under_k is None else peoples.under_k.ravel().tolist()
    out["comm"] = sim.comm.ravel().tolist()
    return out


def capture(sim, sea, args):
    year, peoples, comm, settlements, trade = args
    if sea is not sim.seafaring or year % 5:
        return None
    ids = settlements.living_ids().tolist()
    # ships come late in these histories: in the later chosen years peoples are given them, so that voyages are made
    sea.stirred = getattr(sea, "stirred", 0) + 1
    if sea.stirred > 1:
        rng = np.random.default_rng(year)
        lived = peoples.pop > 0
        sea.level[lived] = np.maximum(sea.level[lived], rng.integers(0, 4, int(lived.sum())).astype(np.int8))
    settled = [[[], []] for _ in range(peoples.pop.shape[0])]
    for s, (rows, senders) in (peoples.last_settled or {}).items():
        settled[s] = [np.asarray(rows).tolist(), np.asarray(senders).tolist()]
    state = {k: v.ravel() if isinstance(v, np.ndarray) else v for k, v in sea.state().items()}
    return {"year": year, "land": js(sim.land), "state": js(state), **folk(sim, peoples), "settled": settled,
            "places": [[settlements.row[i], float(settlements.size[i]), float(settlements.trade[i])] for i in ids],
            "routes": [] if trade is None else [list(x) for x in zip(trade.row_a.tolist(), trade.row_b.tolist(),
                                                                     trade.flow.tolist())],
            "cleared": [] if sea.woods is None else sea.woods.cleared.tolist()}


def results(sim, sea, args):
    lanes, state = sea.lanes, sea.state()
    out = {k: lanes[k] for k in ("harbour", "catch", "a", "b", "km", "stage", "shore")}
    out |= {k: state[k] for k in ("level", "since", "lane_used", "voyages", "voyagers", "log", "landfalls")}
    out["level"], out["since"] = out["level"].ravel(), out["since"].ravel()
    out |= {"pop": args[1].pop.ravel(), "comm": args[2].ravel()}
    return js(out)


def report(at, given, theirs):
    print(f"  {at}: {len(theirs['harbour'])} harbours, {len(theirs['a'])} lanes, {theirs['voyages']} voyages so far,"
          f" {len(theirs['log'])} learnings")


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], CASES, None, "sails", Seafaring, "step", capture, results, report))
