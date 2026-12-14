"""Hold the Rust population system against the Python one, year by year: run Python histories, capture what the system
was given and what it made of it in chosen years, and have Rust do the same years from the same input.
    python legacy/core-tests/replay.py [name ...] [--keep folder]      (names of scenarios/<name>.toml)"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

CORE = Path(__file__).resolve().parents[2] / "core"
ROOT = CORE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "legacy" / "python"))
from histsim.bundle import Bundle
from histsim.scenario import load
from histsim.sim.engine import Simulation
from histsim.sim.peoples import Peoples

YEARS = (1, 2, 3, 5, 6, 100, 101, 400, 401, 405, 800, 801, 1200, 1203, 1205, 1600, 1601, 2000, 2001, 2005, 2400, 2403)
CASES = {"second": 2403, "poc": 1205, "second2": 801, "wet": 801}       # how far each is run
CLOSE = 1e-9                   # how far apart two numbers may be (as a share): the maths libraries differ in last bits

failures: list[str] = []


def fail(text: str) -> None:
    failures.append(text)
    print("  FAIL", text)


def build() -> Path:
    cargo = shutil.which("cargo") or str(Path.home() / ".cargo" / "bin" / "cargo")
    subprocess.run([cargo, "build", "--release", "--offline", "--examples"], cwd=CORE, check=True, capture_output=True)
    return next(p for p in (CORE / "target" / "release" / "examples").glob("replay*") if p.suffix in ("", ".exe"))


def save(folder: Path, name: str, values, dtype: str) -> None:
    np.ascontiguousarray(values, dtype).tofile(folder / f"{name}.bin")


def capture(name: str, folder: Path) -> dict:
    """Run the Python history, writing each chosen year's input; returns what it made of them."""
    scenario = load(ROOT / "scenarios" / f"{name}.toml")
    wanted = {y for y in YEARS if y <= CASES[name]}
    made, original = {}, Peoples.step
    sim = Simulation(scenario, Bundle(scenario.bundle))

    def step(self, year, comm, conditions=None):
        # (a world with changed land is stage 2's later business)
        if year not in wanted or self.world is not self.world.base:
            return original(self, year, comm, conditions)
        at = folder / str(year)
        at.mkdir()
        for key, dtype in (("pop", "<f8"), ("farming", "<f4"), ("tech", "u1"), ("farmed_since", "<i4"), ("soil", "<f8")):
            save(at, key, getattr(self, key), dtype)
        save(at, "comm", comm, "<i4")
        if self.under_k is not None:
            save(at, "under", self.under_k, "<f8")
        if self.seafaring is not None:
            save(at, "level", self.seafaring.level, "i1")
        if conditions is not None:
            for key in ("farm_factor", "wild_factor", "species_factor", "death", "standing", "species_death",
                        "standing_forage"):
                value = getattr(conditions, key)
                if value is not None:
                    save(at, f"c_{key}", np.broadcast_to(value, np.shape(value)), "<f8")
        hearths = lambda: [[h["year"], h["row"], h["species"]] for h in self.hearths]
        given = {"year": year, "hearths": hearths()}
        began = time.perf_counter()
        original(self, year, comm, conditions)
        seconds = time.perf_counter() - began
        # a voyage, tried on copies: from each species' fullest row to a row far off it
        parties = [[s, int(self.pop[s].argmax()), (int(self.pop[s].argmax()) + 997) % self.L, 150.0] for s in range(self.S)]
        (at / "meta.json").write_text(json.dumps(given | {"parties": parties}))
        keep = self.pop.copy(), self.farming.copy(), self.tech.copy(), self.looks
        capacity, self.looks = self.capacity(), None
        for s, src, dst, people in parties:
            self.move_party(s, src, dst, people)
        moved = {"party_pop": self.pop.copy(), "party_farming": self.farming.copy(), "party_tech": self.tech.copy()}
        self.pop[...], self.farming[...], self.tech[...], self.looks = keep
        self._cached = None                       # (worked out again, the same, when next wanted)
        settled = [x for s in sorted(self.last_settled) for row, src in zip(*self.last_settled[s]) for x in (s, row, src)]
        made[year] = {
            "pop": self.pop.copy(), "farming": self.farming.copy(), "tech": self.tech.copy(),
            "farmed_since": self.farmed_since.copy(), "soil": self.soil.copy(), "comm": np.array(comm),
            "killed": self.last_killed.copy(), "starved": self.last_starved.copy(), "unborn": self.last_unborn.copy(),
            "capacity": capacity, **moved, "settled": np.array(settled, np.int32), "hearths": hearths(),
            "seconds": seconds, "hard": conditions is not None,
        }

    # the land's tables and the founding, before any history
    p = sim.peoples
    founded = Peoples(p.world, scenario, p.seed)
    land = {"hab": p.hab, "forage": p.forage_land, "best": p.best, "hearth_land": p.hearth_land, "move_e": p.move_e,
            "contact_e": p.contact_e, "z": p.z, "fragile": p.fragile,
            "hearth": np.array([p.hearth_area, p.hearth_scarce]),
            "founded": [s for s, _rows in founded.found()]}
    Peoples.step = step
    try:
        while sim.year < max(wanted):
            sim.step()
    finally:
        Peoples.step = original
    made["land"] = land
    return made


def apart(ours: np.ndarray, theirs: np.ndarray) -> tuple[int, float]:
    """(numbers that are not identical, the largest difference as a share)"""
    theirs = np.asarray(theirs, np.float64).reshape(-1)
    if ours.size != theirs.size:
        return max(ours.size, theirs.size), float("inf")
    off = ours.astype(np.float64) != theirs
    if not off.any():
        return 0, 0.0
    a, b = ours[off].astype(np.float64), theirs[off]
    return int(off.sum()), float(np.max(np.abs(a - b) / np.maximum(1.0, np.abs(b))))


KINDS = {"pop": "<f8", "farming": "<f4", "tech": "u1", "farmed_since": "<i4", "soil": "<f8", "comm": "<i4",
         "killed": "<f8", "starved": "<f8", "unborn": "<f8", "capacity": "<f8", "settled": "<i4",
         "party_pop": "<f8", "party_farming": "<f4", "party_tech": "u1"}


def compare(name: str, tool: Path, folder: Path) -> None:
    print(name)
    began = time.perf_counter()
    made = capture(name, folder)
    land = made.pop("land")
    years = sorted(made)
    print(f"  Python ran in {time.perf_counter() - began:.0f} s; {len(years)} years captured")

    results = {}
    for threads in (1, 8):
        done = subprocess.run([str(tool), str(ROOT / "scenarios" / f"{name}.toml"), str(ROOT), str(folder), str(threads)],
                              capture_output=True, text=True, encoding="utf-8")
        if done.returncode:
            return fail(f"{name}: {done.stderr.strip()}")
        results[threads] = {y: {key: np.fromfile(folder / str(y) / f"o_{key}.bin", dtype) for key, dtype in KINDS.items()}
                            | json.loads((folder / str(y) / "o_meta.json").read_text()) for y in years}
    for y in years:
        for key in (*KINDS, "hearths"):
            if not np.array_equal(results[1][y][key], results[8][y][key]):
                fail(f"{name} year {y}: {key} depends on the number of cores")

    for key, theirs in land.items():
        if key == "founded":
            ours = [s for s, _n, _people in json.loads((folder / "land" / "founded.json").read_text())]
            if ours != theirs:
                fail(f"{name}: founding groups by species are {ours}, Python's {theirs}")
            continue
        count, off = apart(np.fromfile(folder / "land" / f"{key}.bin", "<f8"), theirs)
        if off > CLOSE:
            fail(f"{name}: the land's {key} differs in {count} places, by up to {off:.2g}")

    worst: dict[str, float] = {}
    numbers = same = 0
    python_s = rust_s = rust_8 = 0.0
    for y in years:
        ours, theirs = results[1][y], made[y]
        for key in KINDS:
            count, off = apart(ours[key], theirs[key])
            numbers += ours[key].size
            same += ours[key].size - min(count, ours[key].size)
            if off > CLOSE:
                fail(f"{name} year {y}: {key} differs in {count} places, by up to {off:.2g}")
            worst[key] = max(worst.get(key, 0.0), off)
        if ours["hearths"] != theirs["hearths"]:
            fail(f"{name} year {y}: hearths differ")
        python_s += theirs["seconds"]
        rust_s += ours["seconds"]
        rust_8 += results[8][y]["seconds"]
    off = max(worst.values(), default=0.0)
    print(f"  {numbers} numbers, {same / max(numbers, 1):.4%} identical, the rest within {off:.1g};"
          f" {sum(made[y]['hard'] for y in years)} of the years had conditions")
    print(f"  a year of population: Python {python_s / len(years) * 1000:.1f} ms, Rust {rust_s / len(years) * 1000:.1f} ms"
          f" ({python_s / rust_s:.1f}x), on 8 cores {rust_8 / len(years) * 1000:.1f} ms ({python_s / rust_8:.1f}x)")


def main() -> int:
    args = argparse.ArgumentParser()
    args.add_argument("names", nargs="*", default=list(CASES))
    args.add_argument("--keep", type=Path)
    given = args.parse_args()
    tool = build()
    with tempfile.TemporaryDirectory(prefix="histsim-replay-") as tmp:
        for name in given.names:
            folder = (given.keep or Path(tmp)) / name
            shutil.rmtree(folder, ignore_errors=True)
            folder.mkdir(parents=True)
            compare(name, tool, folder)
    print(f"{len(failures)} differences" if failures else "the same")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
