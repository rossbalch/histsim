"""Does an engine make the same *kind* of histories?

    python tools/history_stats.py record out.json                  # seeds 1-12 on four worlds
    python tools/history_stats.py record out.json --seeds 13-24
    python tools/history_stats.py compare tools/golden/stats.json out.json

For work that is meant to keep the intent of the rules but not each history (docs/rust-plan.md): many seeds are run on
several worlds, each is measured every 250 years, and a candidate's averages are held against the reference's, in
units of how much seeds differ among themselves.

It is a coarse net. Seeds differ a great deal (typically by 44% in people, towns and farming share), so with 12 seeds
a side only differences of about half or more are sure to show: farming spreading 20% more slowly passed (11 December
2026). Seeds 13-24 against 1-12, the same engine, flagged nothing. More seeds narrow the net by their square root.
It cannot stand in for checking each system against the Python code on the same inputs.

Another engine takes part by writing the same file: {"runs": {"<world> <seed>": {"<year>": {"<measure>": number}}}}.
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "legacy" / "python"))

import numpy as np

from histsim import scenario
from histsim.bundle import Bundle
from histsim.sim.engine import Simulation

WORLDS = ("second", "second2", "wet", "poc")        # a small world, a hazardous one, many peoples, a larger one
YEARS, EVERY = 3000, 250
FLAG = 3.0                # a measure is flagged when the averages differ by this many standard errors ...
ALLOWED = 0.01            # ... and a candidate passes with at most this share of its measures flagged
RARE = 5.0                # counts of events and annals that average fewer than this are too noisy to judge


def measure(sim: Simulation) -> dict[str, float]:
    frame = sim.frame()
    summary = frame["summary"]
    out: dict[str, float] = {}
    for spec, people in zip(sim.scenario.species, summary["people"]):
        out[f"people.{spec['name']}"] = people
    out["people"] = sum(summary["people"])
    out["farming_share"] = summary["farming_share"]
    out["hearths"] = summary["hearths"]
    out["towns"] = summary["places"]
    sizes = np.asarray(frame["places"]["size"], np.float64)
    out["town_size.mean"] = float(sizes.mean()) if sizes.size else 0.0
    out["town_size.largest"] = float(sizes.max()) if sizes.size else 0.0
    languages = summary["languages"]
    out["languages"] = len(languages)
    out["language_families"] = len({sim.tongues.family(x["id"]) for x in languages})
    if sim.trade:
        out["trade_links"] = int(sim.trade.a.size)
    if sim.seafaring:
        out["sea.stage"] = float(np.mean(summary["seafaring"]["stage"]))
        out["sea.voyages"] = summary["seafaring"]["voyages"]
    if sim.kingdoms:
        living = [r for r in sim.realms.realm_list if r["ended"] is None]
        out["realms"] = len(living)
        out["realms_ever"] = len(sim.realms.realm_list)
        owner = np.asarray(frame["realms"]["owner"]).ravel()
        owned = owner[owner >= 0].astype(np.int64)
        out["land_in_realms"] = float(owned.size / max(owner.size, 1))
        out["largest_realm_share"] = float(np.bincount(owned).max() / owned.size) if owned.size else 0.0
        out["faiths"] = len(sim.realms.belief.living())
        for kind, count in Counter(a["kind"] for a in sim.realms.annals.log).items():
            out[f"annal.{kind}"] = count
    if sim.characters:
        out["characters"] = len(sim.characters.people)
        out["characters.living"] = sum(c["died"] is None for c in sim.characters.people)
    if sim.economy:
        ids = np.asarray(sim.settlements.living_ids(), np.int64)
        ids = ids[ids < sim.economy.known.shape[1]]
        out["techs_per_town"] = float(sim.economy.known[:, ids].sum(0).mean()) if ids.size else 0.0
        out["wealth_per_town"] = float(sim.economy.wealth[ids].mean()) if ids.size else 0.0
    for kind, count in Counter(e["type"] for e in sim.events.log).items():
        out[f"event.{kind}"] = count
    out["event_deaths"] = float(sum(e.get("effects", {}).get("deaths", 0) for e in sim.events.log))
    return {k: float(v) for k, v in out.items()}


def run_one(world: str, seed: int, years: int, changes: dict) -> dict:
    data = copy.deepcopy(scenario.read(ROOT / "scenarios" / f"{world}.toml"))
    for table, values in changes.items():
        data.setdefault(table, {}).update(values)
    settings = scenario.from_dict(data, base=ROOT)
    sim = Simulation(settings, Bundle(settings.bundle), seed)
    out = {}
    while sim.year < years:
        sim.run(min(EVERY, years - sim.year))
        out[str(sim.year)] = measure(sim)
    return out


def record(args) -> int:
    first, _, last = args.seeds.partition("-")
    seeds = range(int(first), int(last or first) + 1)
    changes: dict = {}
    for text in args.change or []:                              # e.g. farming.spread_rate=0.8
        name, value = text.split("=")
        table, key = name.split(".")
        changes.setdefault(table, {})[key] = json.loads(value)
    made = {"worlds": args.worlds, "seeds": args.seeds, "years": args.years, "changes": changes, "runs": {}}
    if args.out.exists():                                       # carry on with what an earlier call did not finish
        old = json.loads(args.out.read_text(encoding="utf-8"))
        if (old["changes"], old["years"]) != (changes, args.years):
            raise SystemExit(f"{args.out} holds other runs: name another file")
        made["runs"] = old["runs"]
    todo = [(w, s) for w in args.worlds for s in seeds if f"{w} {s}" not in made["runs"]]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    failed = 0
    with ProcessPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        start = time.perf_counter()
        jobs = {pool.submit(run_one, w, s, args.years, changes): f"{w} {s}" for w, s in todo}
        for n, job in enumerate(as_completed(jobs), 1):
            key = jobs[job]
            try:
                made["runs"][key] = job.result()
            except Exception as error:
                failed += 1
                print(f"{key}: {type(error).__name__}: {error}", flush=True)
                continue
            args.out.write_text(json.dumps(made, sort_keys=True, separators=(",", ":")), encoding="utf-8", newline="\n")
            print(f"{key} done ({n} of {len(todo)}, {time.perf_counter() - start:.0f} s)", flush=True)
    return 1 if failed else 0


def _values(data: dict) -> dict:
    """{(world, year, measure): [a value for each seed]}; a count nothing of which happened is 0."""
    worlds: dict[str, list] = {}
    for key, run in data["runs"].items():
        worlds.setdefault(key.rsplit(" ", 1)[0], []).append(run)
    out = {}
    for world, runs in worlds.items():
        for year in runs[0]:
            for name in set().union(*(r[year] for r in runs)):
                out[world, int(year), name] = [r[year].get(name, 0.0) for r in runs]
    return out


def compare(args) -> int:
    ref, new = (_values(json.loads(p.read_text(encoding="utf-8"))) for p in (args.reference, args.candidate))
    scores = []
    recorded = {k[2] for k in new}
    for key in sorted(set(ref) | set(new)):
        world, year, name = key
        if args.common and name not in recorded:
            continue                                            # (a measure the other engine does not record)
        a, b = ref.get(key), new.get(key)
        if a is None or b is None:
            known = any(k[0] == world and k[1] == year for k in (ref if a is None else new))
            if not known:
                continue                                        # (a world or year only one side ran)
            a, b = a or [0.0] * len(b), b or [0.0] * len(a)     # (a measure one side never counted)
        x, y = float(np.mean(a)), float(np.mean(b))
        if max(abs(x), abs(y)) < 1e-9 or (name.startswith(("annal.", "event.")) and max(x, y) < RARE):
            continue
        spread = np.var(a, ddof=1) / len(a) + np.var(b, ddof=1) / len(b) + (0.01 * x) ** 2
        scores.append((abs(y - x) / math.sqrt(spread) if spread else math.inf, world, year, name, x, y))
    if not scores:
        print("nothing in common to compare")
        return 1
    flagged = [s for s in scores if s[0] > FLAG]
    share = len(flagged) / len(scores)
    print(f"{len(scores)} measures compared; {len(flagged)} differ by more than {FLAG:g} standard errors ({share:.2%}); "
          f"up to {ALLOWED:.0%} is allowed")
    seen = set()
    for z, world, year, name, x, y in sorted(scores, reverse=True):
        if z <= FLAG or len(seen) >= args.show:
            break
        if (world, name) not in seen:
            seen.add((world, name))
            print(f"  {world:8} {name:28} at {year}: reference {x:,.3f}, candidate {y:,.3f} ({z:.1f})")
    print("PASS" if share <= ALLOWED else "DIFFERENT")
    return 0 if share <= ALLOWED else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="action", required=True)
    r = sub.add_parser("record")
    r.add_argument("out", type=Path)
    r.add_argument("--seeds", default="1-12")
    r.add_argument("--worlds", nargs="+", default=list(WORLDS))
    r.add_argument("--years", type=int, default=YEARS)
    r.add_argument("--change", action="append", help="a setting to alter, as table.key=value")
    r.add_argument("--jobs", type=int, default=5, help="runs at once (each takes up to about 2 GB)")
    c = sub.add_parser("compare")
    c.add_argument("reference", type=Path)
    c.add_argument("candidate", type=Path)
    c.add_argument("--show", type=int, default=15)
    c.add_argument("--common", action="store_true", help="judge only measures both sides recorded (another engine may "
                   "record fewer)")
    args = ap.parse_args()
    return record(args) if args.action == "record" else compare(args)


if __name__ == "__main__":
    sys.exit(main())
