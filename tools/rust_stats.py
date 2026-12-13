"""Does the engine still make the same *kind* of histories? Many seeds are run on several worlds through the Rust server,
each measured every 250 years, and the averages are held against a recorded baseline, in units of how much seeds differ
among themselves.

    python tools/rust_stats.py record out.json [--seeds 1-12] [--worlds second second2 wet poc] [--years 3000] [--jobs 6]
    python tools/rust_stats.py compare tools/golden/rust_stats.json out.json

It is a coarse net: seeds differ a great deal (typically by 44% in people, towns and farming share), so with 12 seeds a
side only differences of about half or more are sure to show. It cannot stand in for the unit tests. The baseline,
`golden/rust_stats.json`, was recorded on 13 December 2026 from the Rust engine, after it had been held against the Python
engine's own record (429 measures, none flagged). After a deliberate change of rules, record a new one and keep it.

Each run starts the Rust server on a free port with a copy of the world's scenario at the seed, plays it, reads the
status series (every 50 years) and the events, and stops that server (by its process id)."""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
import statistics
import tempfile
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "core" / "target" / "release" / "histsim-server.exe"
EVERY = 250


def call(base: str, path: str, body=None):
    host = base.removeprefix("http://")
    headers = {"Host": host}
    if body is not None:
        headers |= {"Content-Type": "application/json", "Origin": base, "X-Histsim": "1"}
    request = urllib.request.Request(base + path, json.dumps(body).encode() if body is not None else None, headers)
    return json.loads(urllib.request.urlopen(request, timeout=900).read())


def run_one(world: str, seed: int, years: int) -> dict:
    text = (ROOT / "scenarios" / f"{world}.toml").read_text(encoding="utf-8")
    head, found, rest = text.partition("[time]")
    rest = re.sub(r"^seed\s*=\s*\d+", f"seed = {seed}", rest, count=1, flags=re.M)
    with tempfile.TemporaryDirectory(prefix="histsim-stats-") as tmp:
        file = Path(tmp) / f"{world}.toml"
        file.write_text(head + found + rest, encoding="utf-8")
        proc = subprocess.Popen([str(EXE), str(file), str(ROOT), "0"], stdout=subprocess.PIPE, text=True)
        try:
            base = proc.stdout.readline().strip()
            call(base, "/api/history/control", {"action": "step", "years": years})
            while True:
                status = call(base, "/api/history/status")
                if status["year"] >= years and not status["playing"]:
                    break
                if status.get("error"):
                    raise RuntimeError(status["error"])
                time.sleep(1.0)
            names = status["species"]
            events = call(base, "/api/history/events")
            out = {}
            for row in status["series"]:
                year = row["year"]
                if year == 0 or year % EVERY or year > years:
                    continue
                m = {f"people.{n}": p for n, p in zip(names, row["people"])}
                m["people"] = sum(row["people"])
                m["farming_share"] = row["farming_share"]
                m["towns"] = row["places"]
                m["languages"] = row["languages"]
                m["realms"] = row["realms"]
                m["sea.stage"] = row["sea_stage"]
                for kind, n in Counter(e["type"] for e in events if e["year"] <= year).items():
                    m[f"event.{kind}"] = n
                out[str(year)] = m
            return out
        finally:
            proc.terminate()
            try:
                proc.wait(20)
            except subprocess.TimeoutExpired:
                proc.kill()


FLAG = 3.0        # a measure is flagged when the averages differ by this many standard errors ...
ALLOWED = 0.01    # ... and a candidate passes with at most this share of its measures flagged
RARE = 5.0        # counts of events that average fewer than this are too noisy to judge


def record(args) -> int:
    first, _, last = args.seeds.partition("-")
    seeds = range(int(first), int(last or first) + 1)
    made = json.loads(args.out.read_text(encoding="utf-8")) if args.out.exists() else {"runs": {}}
    todo = [(w, s) for w in args.worlds for s in seeds if f"{w} {s}" not in made["runs"]]
    failed, start = 0, time.perf_counter()
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        jobs = {pool.submit(run_one, w, s, args.years): f"{w} {s}" for w, s in todo}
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


def compare(reference: Path, candidate: Path, show: int) -> int:
    ref, new = (_values(json.loads(p.read_text(encoding="utf-8"))) for p in (reference, candidate))
    scores = []
    for key in sorted(set(ref) | set(new)):
        world, year, name = key
        a, b = ref.get(key), new.get(key)
        if a is None or b is None:
            if not any(k[0] == world and k[1] == year for k in (ref if a is None else new)):
                continue                                        # (a world or year only one side ran)
            a, b = a or [0.0] * len(b), b or [0.0] * len(a)     # (a measure one side never counted)
        x, y = statistics.fmean(a), statistics.fmean(b)
        if max(abs(x), abs(y)) < 1e-9 or (name.startswith("event.") and max(x, y) < RARE):
            continue
        spread = statistics.variance(a) / len(a) + statistics.variance(b) / len(b) + (0.01 * x) ** 2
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
        if z <= FLAG or len(seen) >= show:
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
    r.add_argument("--worlds", nargs="+", default=["second", "second2", "wet", "poc"])
    r.add_argument("--years", type=int, default=3000)
    r.add_argument("--jobs", type=int, default=6)
    c = sub.add_parser("compare")
    c.add_argument("reference", type=Path)
    c.add_argument("candidate", type=Path)
    c.add_argument("--show", type=int, default=15)
    args = ap.parse_args()
    return record(args) if args.action == "record" else compare(args.reference, args.candidate, args.show)


if __name__ == "__main__":
    sys.exit(main())
