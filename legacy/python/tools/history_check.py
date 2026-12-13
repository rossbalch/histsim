"""Does the engine still make the same histories?

    python tools/history_check.py record            # run the golden cases and keep their fingerprints
    python tools/history_check.py check             # run them again and compare
    python tools/history_check.py check quiet       # only some cases

Each case runs a history on one of the built worlds in worlds/ and, at checkpoints, takes a fingerprint of every
part of its state: every number, in the order held. A change to the code that is meant to be faster, or the same
rules written again (docs/rust-plan.md), must give the same fingerprints.

`check` runs with another PYTHONHASHSEED than `record`, so a history that depends on the order of a set shows up.
The fingerprints are of one platform's maths: record and check on the same kind of machine. A world rebuilt with
other contents is reported as such, not as a difference of the engine.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import pickle
import sys
import time
import zlib
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "legacy" / "python"))

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.sim.engine import Simulation

GOLDEN = Path(__file__).resolve().parents[1] / "golden" / "history.json"
EVENTS = ("drought", "plague", "eruption", "earthquake", "tsunami", "flood", "curse_winter", "wild_surge")


# ── fingerprints ──
def _feed(h, x) -> None:
    """Every value, in the order it is held: a change to a number, an order or a type changes the print."""
    if isinstance(x, np.ndarray):
        h.update(f"A{x.dtype}{x.shape}".encode())
        if x.dtype == object:
            for y in x.ravel():
                _feed(h, y)
        else:
            h.update(np.ascontiguousarray(x).tobytes())
    elif isinstance(x, dict):
        h.update(f"D{len(x)}".encode())
        for k, v in x.items():
            _feed(h, k)
            _feed(h, v)
    elif isinstance(x, (list, tuple)):
        h.update(f"{type(x).__name__}{len(x)}".encode())
        for y in x:
            _feed(h, y)
    elif isinstance(x, (set, frozenset)):
        h.update(f"S{len(x)}{sorted(map(repr, x))}".encode())
    elif isinstance(x, (bool, int, float, str, bytes, type(None), np.generic)):
        h.update(f"{type(x).__name__}:{x!r};".encode())
    elif hasattr(x, "bit_generator"):
        _feed(h, x.bit_generator.state)
    else:
        fields = dict(getattr(x, "__dict__", {}))
        for slot in getattr(type(x), "__slots__", ()):
            fields[slot] = getattr(x, slot, None)
        h.update(f"O{type(x).__name__}".encode())
        if fields:
            _feed(h, fields)
        else:
            h.update(repr(x).encode())


def _print(value) -> str:
    h = hashlib.sha256()
    _feed(h, value)
    return h.hexdigest()[:16]


def fingerprints(sim: Simulation) -> dict[str, str]:
    now = pickle.loads(zlib.decompress(sim.pack()))                 # (bytes this process has just made)
    out = {name: _print(value) for name, value in now.items()}
    out["frames"] = _print(sim.frames)
    out["annals"] = _print(sim.realms.annals.state() if sim.kingdoms else None)
    out["commands"] = _print(sim.commands)
    out["digest"] = sim.digest()[:16]
    return out


def covered(sim: Simulation) -> dict:
    """How much of the rules a history has reached (a case that reaches little proves little)."""
    realms = sim.realms.realm_list if sim.kingdoms else []
    kinds: dict[str, int] = {}
    for e in sim.events.log:
        kinds[e["type"]] = kinds.get(e["type"], 0) + 1
    return {"people": int(sim.peoples.pop.sum()), "towns": len(sim.settlements.frame()["id"]),
            "languages": len(sim.tongues.languages()), "realms_ever": len(realms),
            "characters": len(sim.characters.people) if sim.characters else 0, "events": dict(sorted(kinds.items())),
            "annals": len(sim.realms.annals.log) if sim.kingdoms else 0}


# ── cases ──
class Run:
    """One case under way: the history, and the fingerprints taken of it."""

    def __init__(self, case: dict):
        data = copy.deepcopy(scenario.read(ROOT / "scenarios" / f"{case['scenario']}.toml"))
        for table, values in case.get("changes", {}).items():
            data.setdefault(table, {}).update(values)
        if case.get("world"):
            data["world"] = {"bundle": str(Path(case["world"]).resolve())}
        self.scenario = scenario.from_dict(data, base=ROOT)
        self.bundle = Bundle(self.scenario.bundle)
        self.sim = Simulation(self.scenario, self.bundle)
        self.checkpoints: dict[str, dict] = {}

    def mark(self, name: str) -> None:
        self.checkpoints[name] = fingerprints(self.sim)

    def to(self, year: int, every: int = 250) -> None:
        while self.sim.year < year:
            self.sim.run(min(every - self.sim.year % every, year - self.sim.year))
            if self.sim.year % every == 0 or self.sim.year == year:
                self.mark(str(self.sim.year))


def plain(run: Run, case: dict) -> None:
    run.to(case["years"])


def triggered(run: Run, case: dict) -> None:
    """Every kind of thing that can be made to happen, a hundred years apart."""
    sim = run.sim
    run.to(1750)                                          # (this world has towns and realms by then)
    year = 1750
    for command in [{"type": k, "size": 3} for k in EVENTS] + [{"type": "sundering", "size": 2, "how": "sink"}]:
        sim.command({**command, "year": year + 1})
        year += 50
        run.to(year)
    sunk = [e for e in sim.events.log if e["type"] == "sundering"][-1]          # land rises only by what sank
    sim.command({"type": "sundering", "size": 2, "how": "rise", "row": int(sunk["row"]), "year": year + 1})
    run.to(year + 50)
    living = [r["id"] for r in sim.realms.realm_list if r["ended"] is None]
    towns = sim.settlements.frame()["id"].tolist()
    if len(living) < 2 or not towns:
        raise RuntimeError("the triggered case needs two realms and a town: it no longer reaches them")
    for command in ({"type": "unrest", "realm": living[0], "amount": 0.8},
                    {"type": "war", "realm": living[0], "against": living[1]},
                    {"type": "prophet", "settlement": int(towns[0])}):
        try:
            sim.command({**command, "year": sim.year + 1})
        except ValueError as refused:                    # (the realm may have just ended: the refusal must match too)
            run.checkpoints[f"refused {command['type']}"] = {"message": _print(str(refused))}
        run.to(sim.year + 50)
    run.to(case["years"])


def branching(run: Run, case: dict) -> None:
    """Back to an earlier year on a branch, then saved and resumed."""
    run.to(1200)
    run.sim = run.sim.fork(700)
    run.mark("forked at 700")
    run.to(1300)
    saved = run.sim.save()
    run.sim = Simulation.resume(run.scenario, run.bundle, saved)
    run.mark("resumed at 1300")
    run.to(case["years"])


CASES = {
    # a small world with the rules of most scenarios
    "quiet": {"scenario": "second", "years": 2500, "how": plain},
    # many peoples, hazards, disease and a changing land
    "hazards": {"scenario": "wet", "years": 2000, "how": plain},
    # far more raiding, and the options of a changing land that are off unless asked for
    "raids": {"scenario": "second2", "years": 2000, "how": plain,
              "changes": {"raids": {"rate": 3.0}, "landchange": {"spread": True, "drown": True}}},
    "triggered": {"scenario": "second", "years": 2600, "how": triggered},
    "branching": {"scenario": "second", "years": 1600, "how": branching},
    # a large, long history (--full)
    "long": {"scenario": "third", "years": 3000, "how": plain, "full": True},
}


def bundle_print(folder: Path) -> str:
    h = hashlib.sha256()
    for path in sorted(folder.glob("*")):
        if path.is_file() and path.suffix in (".bin", ".json"):
            h.update(path.name.encode())
            h.update(path.read_bytes())
    return h.hexdigest()[:16]


def run_case(name: str, case: dict) -> dict:
    start = time.perf_counter()
    run = Run(case)
    case["how"](run, case)
    return {"scenario": case["scenario"], "world": bundle_print(run.bundle.folder), "checkpoints": run.checkpoints,
            "covered": covered(run.sim), "seconds": round(time.perf_counter() - start)}


def compare(name: str, old: dict, new: dict) -> list[str]:
    if old["world"] != new["world"]:
        return [f"{name}: the world in worlds/ is not the one recorded (built again?): record afresh"]
    if list(old["checkpoints"]) != list(new["checkpoints"]):
        return [f"{name}: checkpoints differ: {list(old['checkpoints'])} / {list(new['checkpoints'])}"]
    for mark, before in old["checkpoints"].items():
        after = new["checkpoints"][mark]
        parts = [k for k in sorted(set(before) | set(after)) if before.get(k) != after.get(k)]
        if parts:                                        # the first is the one to look into: later ones follow
            return [f"{name}: first differs at {mark}: {', '.join(parts)}"]
    return []


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("action", choices=("record", "check"))
    ap.add_argument("cases", nargs="*", help=f"of {', '.join(CASES)} (default: all but the long one)")
    ap.add_argument("--full", action="store_true", help="the long case too")
    ap.add_argument("--jobs", type=int, default=3, help="cases at once (each takes up to about 3 GB)")
    ap.add_argument("--golden", type=Path, default=GOLDEN)
    ap.add_argument("--world", help="run the named cases on this built world instead (keep its --golden elsewhere)")
    ap.add_argument("--hashseed", help="PYTHONHASHSEED for the runs (default: 0 to record, 1 to check)")
    args = ap.parse_args()
    unknown = [c for c in args.cases if c not in CASES]
    if unknown:
        ap.error(f"no such case: {', '.join(unknown)}")
    if args.world and args.golden == GOLDEN:
        ap.error("--world needs its own --golden file")
    names = args.cases or [n for n, c in CASES.items() if args.full or not c.get("full")]
    golden = json.loads(args.golden.read_text(encoding="utf-8")) if args.golden.exists() else {"cases": {}}
    if args.action == "check":
        missing = [n for n in names if n not in golden["cases"]]
        if missing and args.cases:
            ap.error(f"not recorded yet: {', '.join(missing)}")
        names = [n for n in names if n not in missing]
        if not names:
            ap.error(f"nothing is recorded in {args.golden}")
    os.environ["PYTHONHASHSEED"] = args.hashseed or ("0" if args.action == "record" else "1")
    made = {"python": sys.version.split()[0], "numpy": np.__version__, "platform": sys.platform}
    wrong: list[str] = []
    with ProcessPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        jobs = {pool.submit(run_case, n, {**CASES[n], **({"world": args.world} if args.world else {})}): n for n in names}
        for job in as_completed(jobs):
            name = jobs[job]
            try:
                result = job.result()
            except Exception as error:                   # a case that cannot run fails the check, the rest go on
                wrong.append(f"{name}: {type(error).__name__}: {error}")
                print(wrong[-1], flush=True)
                continue
            print(f"{name}: {len(result['checkpoints'])} checkpoints in {result['seconds']} s; reached "
                  f"{json.dumps(result['covered'])}", flush=True)
            if args.action == "record":
                golden["cases"][name] = result
            else:
                found = compare(name, golden["cases"][name], result)
                wrong += found
                print(found[0] if found else f"{name}: identical", flush=True)
    if args.action == "record" and not wrong:
        golden["made_with"] = made
        args.golden.parent.mkdir(parents=True, exist_ok=True)
        args.golden.write_text(json.dumps(golden, indent=1), encoding="utf-8", newline="\n")
        print(f"recorded {len(names)} cases in {args.golden}")
        return 0
    if args.action == "check" and golden.get("made_with") != made:
        print(f"note: recorded with {golden.get('made_with')}, checked with {made}")
    print("\n".join(["", *wrong]) if wrong else "all identical")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
