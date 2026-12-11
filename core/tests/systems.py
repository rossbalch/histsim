"""Hold single Rust systems against the Python ones on the same inputs: climate and woods, on every scenario's world.
    python core/tests/systems.py [name ...]"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np

CORE = Path(__file__).resolve().parents[1]
ROOT = CORE.parent
sys.path.insert(0, str(ROOT))
from histsim.bundle import Bundle
from histsim.scenario import load
from histsim.sim.climate import Climate
from histsim.sim.conditions import Conditions
from histsim.sim.woods import Woods
from histsim.sim.world import World

CLOSE = 1e-9
YEARS = (1, 137, 450, 999, 1730, 2500, 3999)


def build(name: str) -> Path:
    cargo = shutil.which("cargo") or str(Path.home() / ".cargo" / "bin" / "cargo")
    subprocess.run([cargo, "build", "--release", "--offline", "--examples"], cwd=CORE, check=True, capture_output=True)
    return next(p for p in (CORE / "target" / "release" / "examples").glob(f"{name}*") if p.suffix in ("", ".exe"))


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
