"""Hold single Rust systems against the Python ones on the same inputs: climate and woods, on every scenario's world.
    python legacy/core-tests/systems.py [name ...]"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np

CORE = Path(__file__).resolve().parents[2] / "core"
ROOT = CORE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "legacy" / "python"))
from histsim.bundle import Bundle
from histsim.scenario import load
from histsim.sim.climate import Climate
from histsim.sim import hazards
from histsim.sim.conditions import Conditions
from histsim.sim.events import Events
from histsim.sim.landchange import LandChange
from histsim.sim.woods import Woods
from histsim.sim.world import World

CLOSE = 1e-9
YEARS = (1, 137, 450, 999, 1730, 2500, 3999)


def build(name: str) -> Path:
    cargo = shutil.which("cargo") or str(Path.home() / ".cargo" / "bin" / "cargo")
    subprocess.run([cargo, "build", "--release", "--offline", "--examples"], cwd=CORE, check=True, capture_output=True)
    return next(p for p in (CORE / "target" / "release" / "examples").glob(f"{name}*") if p.suffix in ("", ".exe"))


class Harvests:
    """Just enough of Events for its harvest rule."""
    harvest, _ratios, _interp = Events.harvest, Events._ratios, staticmethod(Events._interp)

    def __init__(self, world):
        self.world, self._ratio = world, None


def sink(sim, year, world, cause):
    sim._reland(world)
    return {"rows": 0, "risen": 0, "lost": 0, "fled": 0, "towns": []}


hazards.sink = sink                                         # (nobody to move and no town to drown here)


def hazard_years(scenario, world: World, pop: np.ndarray) -> dict:
    scenario = SimpleNamespace(hazards={**(scenario.hazards or {}), "enabled": True, "rate": 10.0},
                               climate=scenario.climate, time=scenario.time)
    seed, L = scenario.time["seed"], world.size
    climate = Climate(world, scenario, seed)
    part = hazards.Hazards(world, scenario, seed)
    places = SimpleNamespace(row=[], gone_now=[], at_row=[])
    sim = SimpleNamespace(peoples=SimpleNamespace(pop=pop), climate=climate, events=Harvests(world), world=world,
                          land={"drowned": [], "raised": [], "shape": None}, settlements=places, kingdoms=False)

    def reland(w):
        sim.world = w
        part.reland(w)

    sim._reland = reland
    weight = np.arange(L) % 97 + 1
    years, events = [], []
    for year in range(1500):
        c = Conditions.usual(len(pop), L)
        part.apply(sim, year, c)
        years += [float(((1.0 - v) * weight).sum()) for v in (c.death, c.farm_factor, c.wild_factor)]
        pending = list(part._pending)
        for e in pending:
            kind = ("earthquake", "eruption", "flood", "river_moved").index(e["kind"])
            events += [year, kind, e["row"], e["killed"], e["rows"]]
        part.step(sim, year)
        shape = sim.land["shape"] or {}
        years += [shape.get("sea_m", 0.0), int(sim.world.drowned.sum())]
    return {"hazard_years": np.array(years), "hazard_events": np.array(events, float)}


def land_years(scenario, world: World) -> np.ndarray:
    seed = scenario.time["seed"]
    climate = Climate(world, scenario, seed)
    weight = np.arange(world.size) % 97 + 1
    out = []
    for wild in (False, True):
        table = {**(scenario.landchange or {}), "spread": wild, "drown": wild, "glaciers": True, "deltas": True,
                 "coasts": True}
        change = LandChange(world, SimpleNamespace(landchange=table), seed, climate)
        now, shape = world, None
        for year in range(1, 4001):
            if not change.due(year):
                continue
            new, _ = change.advance(year, shape, now.drowned)
            if new != shape:
                shape = new
                now = world if shape is None else world.changed([], [], shape)
            s = shape or {}
            out += [len(s.get("ice", ())), sum(float(weight[l]) for l in s.get("ice", ())),
                    sum(x * weight[l] for l, x in s.get("delta", ())), sum(x * weight[l] for l, x in s.get("coast", ())),
                    sum(float(c) * weight[l] for l, c in s.get("built", ())), int(now.drowned.sum())]
    return np.array(out, float)


def python(scenario, world: World, folder: Path) -> dict:
    """Make up the inputs, run the Python systems on them, return what they made."""
    seed, S, L = scenario.time["seed"], len(scenario.species), world.size
    out = {}
    climate = Climate(world, scenario, seed)
    out["anomalies"] = np.array([climate.anomaly(y) for y in range(4001)]).reshape(-1)
    spells = [s for c in range(41) for s in climate._century(c) if s["start"] <= 4000]
    out["spells"] = np.array([[s["start"], s["end"], s["dt"], s["dr"]] for s in spells], float).reshape(-1)
    for year in YEARS:
        c = Conditions.usual(S, L)
        climate.apply(year, c)
        out[f"farm_{year}"], out[f"wild_{year}"] = c.farm_factor, c.wild_factor

    draw = np.random.default_rng(7)
    pop = np.where(draw.random((S, L)) < 0.6, draw.random((S, L)) ** 4 * 2.0e5, 0.0)
    farming = draw.random((S, L)).astype(np.float32)
    pop.tofile(folder / "pop.bin")
    farming.tofile(folder / "farming.bin")
    out |= hazard_years(scenario, world, pop)
    out["land_years"] = land_years(scenario, world)
    woods = Woods(world, scenario, seed)
    sim = SimpleNamespace(peoples=SimpleNamespace(pop=pop, farming=farming), kingdoms=False, trade=None)
    for step in range(300):
        woods.step(sim, 1)
        if step % 100 == 99:
            out[f"cleared_{step}"] = woods.cleared.astype(float)
    c = Conditions.usual(S, L)
    c.standing = np.full((S, L), 1.25)
    woods.apply(sim, 1, c)
    out["standing"] = c.standing
    out["standing_forage"] = np.empty(0) if c.standing_forage is None else c.standing_forage
    return out


def main() -> int:
    tool = build("systems")
    files = [ROOT / "scenarios" / f"{n}.toml" for n in sys.argv[1:]] or sorted((ROOT / "scenarios").glob("*.toml"))
    failures = numbers = same = 0
    worst, worlds, states = 0.0, 0, 0
    with tempfile.TemporaryDirectory(prefix="histsim-systems-") as tmp:
        for file in files:
            scenario = load(file)
            if not (scenario.bundle / "manifest.json").is_file():
                continue
            folder = Path(tmp) / file.stem
            folder.mkdir()
            world = World(Bundle(scenario.bundle))
            theirs = python(scenario, world, folder)
            done = subprocess.run([str(tool), str(file), str(ROOT), str(folder)], capture_output=True, text=True)
            if done.returncode:
                print(f"  FAIL {file.stem}: {done.stderr.strip()}")
                failures += 1
                continue
            happened = theirs["hazard_events"].reshape(-1, 5)[:, 1]
            sea = theirs["hazard_years"].reshape(-1, 5)[:, 3]
            print(f"  {file.stem}: quakes, eruptions, floods, river moves {np.bincount(happened.astype(int), minlength=4).tolist()};"
                  f" sea {sea.min():+.0f} to {sea.max():+.0f} m")
            worlds, states = worlds + 1, states + (world.temp_states is not None)
            for key, value in theirs.items():
                a = np.fromfile(folder / f"o_{key}.bin", "<f8")
                b = np.asarray(value, np.float64).reshape(-1)
                if a.size != b.size:
                    print(f"  FAIL {file.stem}: {key} holds {a.size} numbers, Python's {b.size}")
                    failures += 1
                    continue
                off = np.abs(a - b) / np.maximum(1.0, np.abs(b))
                numbers, same = numbers + a.size, same + int((a == b).sum())
                worst = max(worst, float(off.max(initial=0.0)))
                if (off > CLOSE).any():
                    print(f"  FAIL {file.stem}: {key} differs in {int((off > CLOSE).sum())} places, by up to {off.max():.2g}")
                    failures += 1
    print(f"{worlds} worlds ({states} with climate states), {numbers} numbers, {same / max(numbers, 1):.4%} identical,"
          f" the rest within {worst:.1g}")
    print(f"{failures} differences" if failures else "the same")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
