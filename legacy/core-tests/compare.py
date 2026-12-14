"""Hold what the Rust engine reads against what the Python engine reads: every scenario, every built world (and the
tests' made-up ones), and broken ones that both must refuse.
    python legacy/core-tests/compare.py [world folders ...]        (cargo must be on the PATH, or in ~/.cargo/bin)"""

import dataclasses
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
from histsim import scenario as scenarios
from histsim.bundle import Bundle, BundleError
from histsim.sim import hazards
from histsim.sim.world import World
from tests import fixture

CLOSE = 1e-12                  # how far apart two numbers may be (as a share): maths libraries differ in the last bit
FLOATS = ("lat", "lon", "area_km2", "cell_km2", "temp_year", "temp_cold", "temp_warm", "rain_year", "rain_driest",
          "elevation_m", "relief_m", "slope", "river_q", "river_q_open", "soil", "flood", "canal", "wetland", "pasture",
          "volcano", "capacity", "capacity_open", "wild_food", "fish_food", "shelf_depth", "sea_share", "coast", "ice",
          "rock", "river_end", "cells", "down", "xyz", "edge_src", "edge_dst", "edge_km", "edge_travel", "edge_sea",
          "edge_nav", "edge_start")
MAYBE = ("rock_age_myr", "cover_km", "exhum_km", "temp_states", "rain_states", "state_dt")

failures: list[str] = []


def fail(text: str) -> None:
    failures.append(text)
    print("  FAIL", text)


def build() -> Path:
    cargo = shutil.which("cargo") or str(Path.home() / ".cargo" / "bin" / "cargo")
    subprocess.run([cargo, "build", "--release", "--offline", "--examples"], cwd=CORE, check=True,
                   capture_output=True)
    return next(p for p in (CORE / "target" / "release" / "examples").glob("dump*") if p.suffix in ("", ".exe"))


def run(tool: Path, *args) -> subprocess.CompletedProcess:
    return subprocess.run([str(tool), *map(str, args)], capture_output=True, text=True, encoding="utf-8")


def world(tool: Path, folder: Path, work: Path) -> None:
    out = work / "arrays"
    shutil.rmtree(out, ignore_errors=True)
    done = run(tool, "world", folder, out)
    if done.returncode:
        return fail(f"{folder.name}: {done.stderr.strip()}")
    bundle = Bundle(folder)
    problems = json.loads(done.stdout)
    if len(problems) != len(bundle.check()):
        fail(f"{folder.name}: check() found {problems}, Python {bundle.check()}")
    python = World(bundle)
    same = total = 0
    worst, where = 0.0, ""
    for name in (*FLOATS, *MAYBE):
        theirs = getattr(python, name, None)
        file = out / f"{name}.bin"
        if theirs is None or not file.is_file():
            if (theirs is None) != (not file.is_file()):
                fail(f"{folder.name}: only one engine has {name}")
            continue
        theirs = np.asarray(theirs, np.float64).reshape(-1)
        ours = np.fromfile(file, "<f8")
        if ours.size != theirs.size:
            fail(f"{folder.name}: {name} holds {ours.size} numbers, Python's {theirs.size}")
            continue
        equal = ours == theirs
        same, total = same + int(equal.sum()), total + ours.size
        if not equal.all():
            a, b = ours[~equal], theirs[~equal]
            off = float(np.max(np.abs(a - b) / np.maximum(1.0, np.abs(b))))
            if not off <= CLOSE:
                fail(f"{folder.name}: {name} differs in {int((~equal).sum())} places, by up to {off:.2g}")
            if not off <= worst:
                worst, where = off, name
    note = f", the rest within {worst:.1g} ({where})" if where else ""
    print(f"  {folder.name:12} {python.size:7} land rows, {total:10} numbers, {same / max(total, 1):.4%} identical{note}")


def changes_of(python: World, seed: int) -> dict:
    """Made-up changes of land: a stretch sunk, a few shores joined, and slow change of every kind."""
    draw = np.random.default_rng(seed)
    L = python.size

    def some(rows, count):
        return [int(x) for x in draw.choice(rows, min(count, len(rows)), replace=False)] if len(rows) else []

    middle = int(draw.integers(L))
    near = np.argsort(-(python.xyz @ python.xyz[middle]), kind="stable")
    drowned = [int(x) for x in near[:max(L // 200, 3)]]
    coast = np.flatnonzero(python.coast)
    raised = []
    for a in some(coast, 8):
        far = coast[np.argsort(-(python.xyz[coast] @ python.xyz[a]), kind="stable")]
        raised.append([a, int(far[min(len(far) - 1, int(draw.integers(5, 40)))])])
    rivers = np.flatnonzero((python.river_q > 100) & (python.down >= 0))
    moves = []
    for row in some(rivers, 5):
        edges = np.arange(python.edge_start[row], python.edge_start[row + 1])
        near_rows = python.edge_dst[edges[~python.edge_sea[edges]]]
        away = [int(n) for n in near_rows if n != python.down[row] and python.down[n] != row]
        if away:
            moves.append([row, away[0]])
    ocean = np.flatnonzero(np.asarray(python.bundle["terrain"]) == 0)
    ice = some(np.flatnonzero(python.ice), 40) + some(np.flatnonzero(~python.ice), 40)
    shape = {"ice": sorted(set(ice)),
             "delta": [[r, float(draw.uniform(1.05, 1.4))] for r in some(rivers, 6)],
             "coast": [[r, float(draw.uniform(0.0, 0.9))] for r in some(coast, 30)],
             "river": moves, "built": [[r, int(draw.choice(ocean))] for r in some(coast, 3)],
             "sea_m": float([40.0, -80.0, 5.0, 120.0][seed % 4])}
    return {"drowned": drowned, "raised": raised, "shape": shape}


def changed(tool: Path, folder: Path, work: Path) -> int:
    """The same changes of land in both engines; returns how many were tried."""
    python = World(Bundle(folder))
    tried = 0
    for seed in range(4):
        spec = changes_of(python, seed)
        if seed == 3:
            spec["shape"] = None                      # (sinking and rising alone)
        (work / "changes.json").write_text(json.dumps(spec))
        out = work / "arrays"
        shutil.rmtree(out, ignore_errors=True)
        done = run(tool, "changed", folder, work / "changes.json", out)
        if done.returncode:
            fail(f"{folder.name} change {seed}: {done.stderr.strip()[:400]}")
            continue
        theirs = python.changed(spec["drowned"], spec["raised"], spec["shape"])
        for name in (*FLOATS, "drowned", "risen_cells"):
            b = np.asarray(getattr(theirs, name), np.float64).reshape(-1)
            a = np.fromfile(out / f"{name}.bin", "<f8")
            if a.size != b.size:
                fail(f"{folder.name} change {seed}: {name} holds {a.size} numbers, Python's {b.size}")
                continue
            off = np.where(a == b, 0.0, np.abs(a - b) / np.maximum(1.0, np.abs(b)))
            if (~(off <= CLOSE)).any():
                fail(f"{folder.name} change {seed}: {name} differs in {int((~(off <= CLOSE)).sum())} places, by up to {np.nanmax(off):.2g}")
        tried += 1
    return tried


def plain(s) -> dict:
    """A Python scenario as the dump tool writes the Rust one."""
    out = dataclasses.asdict(s)
    del out["path"], out["bundle"]
    out["hazards"] = hazards.check(s.hazards) if s.hazards["enabled"] else {"enabled": False}
    out["raids"] = {"rate": s.raids["rate"]}
    return json.loads(json.dumps(out))


def scenario(tool: Path, file: Path, label: str) -> None:
    done = run(tool, "scenario", file, ROOT)
    try:
        theirs = plain(scenarios.load(file))
    except (scenarios.ScenarioError, ValueError, OverflowError, TypeError) as error:
        if not done.returncode:
            fail(f"{label}: Python refuses it ({error}), Rust takes it")
        return
    if done.returncode:
        return fail(f"{label}: Rust refuses it ({done.stderr.strip()})")
    ours = json.loads(done.stdout)
    for key in sorted(set(ours) | set(theirs)):
        if ours.get(key) != theirs.get(key):
            fail(f"{label}: {key} differs: {json.dumps(ours.get(key))[:200]} / {json.dumps(theirs.get(key))[:200]}")


# Scenarios that must be refused (or taken) alike: changes to the first built scenario's data.
def changes():
    def put(*path, value):
        def change(data):
            for key in path[:-1]:
                data = data[key] if isinstance(key, int) else data.setdefault(key, {})
            data[path[-1]] = value
        return change

    yield "unknown section", put("nonsense", value={})
    yield "unknown setting", put("time", "yeers", value=5)
    yield "years not whole", put("time", "years", value=10.5)
    yield "dial too big", put("magic", "strength", value=2)
    yield "switch not a switch", put("trade", "enabled", value=1)
    yield "bad origin", put("languages", "origin", value="two")
    yield "continents", put("world", "build", "continents", value=1.0)
    yield "time_myr", put("world", "build", "time_myr", value=15)
    yield "few cells", put("world", "build", "sim_cells", value=500)
    yield "random climate", put("world", "build", "temperature", value="random")
    yield "planet options", put("world", "build", "water", value=0.5)
    yield "planet out of range", put("world", "build", "tilt_deg", value=90)
    yield "characters without realms", lambda d: (d.setdefault("kingdoms", {}).update(enabled=False),
                                                  d.setdefault("characters", {}).update(enabled=True))
    yield "hazards unknown key", put("hazards", value={"enabled": True, "quake": True})
    yield "hazards rate", put("hazards", value={"enabled": True, "rate": 11})
    yield "no fantasy", put("peoples", "fantasy", value="none")
    yield "one fantasy", put("peoples", "fantasy", value=["forest"])
    yield "unknown fantasy", put("peoples", "fantasy", value=["trolls"])
    yield "species twice", lambda d: d["species"].append(dict(d["species"][0]))
    yield "range order", put("species", 0, "temperature_c", value=[3, 2, 1, 0])
    yield "no sounds", lambda d: (d["species"][0].pop("sounds", None), d["species"][0].pop("foundations", None))
    yield "unknown foundation", put("species", 0, "foundations", value=["klingon"])
    yield "one foundation, as a word", put("species", 0, "foundations", value="norse")
    yield "knack by path", put("species", 0, "knacks", value={"Crops/Spice": 2, "pearl": 1.5})
    yield "knack unknown", put("species", 0, "knacks", value={"Crops/Spic": 2})
    yield "knack too big", put("species", 0, "knacks", value={"pearl": 9})
    yield "bad mark", put("species", 0, "marks", value=["gills"])
    yield "half a founder", put("species", 0, "founders", value=1.5)


def broken_bundles(good: Path, work: Path):
    """Copies of a bundle, each spoilt one way."""
    def spoil(name, how):
        folder = work / f"broken-{name}"
        shutil.rmtree(folder, ignore_errors=True)
        shutil.copytree(good, folder)
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        how(folder, manifest)
        (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        return name, folder

    def array(name, dtype, change):
        def how(folder, manifest):
            file = folder / manifest["arrays"][name]["file"]
            values = np.fromfile(file, dtype).copy()
            change(values)
            values.tofile(file)
        return how

    def set_(i, v):
        return lambda a: a.__setitem__(i, v)

    yield spoil("version", lambda f, m: m.update(version=2))
    yield spoil("lacks-array", lambda f, m: m["arrays"].pop("soil"))
    yield spoil("dtype", lambda f, m: m["arrays"]["soil"].update(dtype="int32"))
    yield spoil("short-file", lambda f, m: (f / m["arrays"]["soil"]["file"]).write_bytes(b"1234"))
    yield spoil("outside", lambda f, m: m["arrays"]["soil"].update(file="../soil.bin"))
    yield spoil("terrain", array("terrain", "u1", set_(0, 1)))
    yield spoil("not-a-number", array("temp_c", "<f4", set_(3, np.nan)))
    yield spoil("negative-rain", array("precip_mm", "<f4", set_(3, -1)))
    yield spoil("lopsided", array("neighbor_index", "<i4", set_(0, 5)))
    yield spoil("river-cycle", array("river_to", "<i4", lambda a: a.__setitem__(a[a >= 0][0], np.flatnonzero(a >= 0)[0])))
    yield spoil("rock-code", array("rock", "u1", set_(0, 200)))
    yield spoil("base-case", lambda f, m: m.update(base_case=99))


def main() -> int:
    tool = build()
    with tempfile.TemporaryDirectory(prefix="histsim-compare-") as tmp:
        work = Path(tmp)
        print("worlds")
        built = [Path(a) for a in sys.argv[1:]] or sorted(
            p.parent for p in (ROOT / "worlds").glob("*/manifest.json"))
        made = [fixture.make(work / "made-small"),
                fixture.make(work / "made-islands", width=72, height=36, volcano=True, islands=True)]
        for folder in (*made, *built):
            world(tool, folder, work)

        print("changed land")
        count = sum(changed(tool, folder, work) for folder in (made[1], *built[:8]))
        print(f"  {count} changes tried")

        print("broken worlds")
        count = 0
        for name, folder in broken_bundles(made[0], work):
            try:
                theirs = Bundle(folder).check()
            except (BundleError, ValueError) as error:
                theirs = [str(error)]
            done = run(tool, "world", folder, work / "arrays")
            ours = [done.stderr.strip()] if done.returncode else json.loads(done.stdout)
            count += 1
            if not theirs or not ours:
                fail(f"{name}: Python says {theirs}, Rust says {ours}")
        print(f"  {count} spoilt, each noticed by both" if not any("Python says" in f for f in failures) else "")

        print("scenarios")
        files = sorted((ROOT / "scenarios").glob("*.toml"))
        files += [f for f in (ROOT / "scenario.toml",) if f.is_file()]
        for file in files:
            scenario(tool, file, file.name)
        print(f"  {len(files)} files")
        base = scenarios.read(files[0])
        count = 0
        for label, change in changes():
            data = json.loads(json.dumps(base))
            change(data)
            file = work / "changed.toml"
            file.write_text(scenarios.dumps(data), encoding="utf-8")
            scenario(tool, file, label)
            count += 1
        print(f"  {count} changed")
    print(f"{len(failures)} differences" if failures else "the same")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
