"""Hold the Rust engine's layer 1 (the natural history) against Python's with the later parts switched off.
    python core/tests/engine.py [scenario] [years] [every]
Chance differs between the engines only where a part is not yet joined, so totals are compared statistically."""

import json
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from towns import ROOT, load, Bundle, Simulation  # noqa: E402

from stream import Stream  # noqa: E402
from histsim.sim import rng  # noqa: E402

_numpy = rng.generator
# the stream Rust draws from, for every system joined so far (the speech of the peoples is not, and changes nothing here)
rng.generator = lambda seed, system, year, key=0: (_numpy if system.startswith(("tongues", "culture")) else Stream)(
    seed, system, year, key)

LAYERS = {"1": ("trade", "seafaring", "kingdoms", "mining", "economy", "characters", "politics"),
          "2a": ("kingdoms", "mining", "economy", "characters", "politics"),
          "2b": ("kingdoms", "mining", "characters", "politics"),
          "2c": ("kingdoms", "characters", "politics")}


def variant(name: str, layer: str) -> Path:
    text = (ROOT / "scenarios" / f"{name}.toml").read_text(encoding="utf-8")
    for table in LAYERS[layer]:
        text = re.sub(rf"(\[{table}\][^\[]*?enabled\s*=\s*)true", r"\1false", text, count=1, flags=re.S)
    out = ROOT / "scenarios" / f"_layer1_{name}.toml"
    out.write_text(text, encoding="utf-8", newline="\n")
    return out


def main(argv):
    name = argv[0] if argv else "poc"
    years = int(argv[1]) if len(argv) > 1 else 600
    every = int(argv[2]) if len(argv) > 2 else 50
    layer = argv[3] if len(argv) > 3 else "1"
    file = variant(name, layer)
    try:
        subprocess.run(["cargo", "build", "--offline", "--release", "--examples"], cwd=ROOT / "core", check=True,
                       capture_output=True)
        exe = ROOT / "core" / "target" / "release" / "examples" / "engine.exe"
        t = time.time()
        rust = json.loads(subprocess.run([str(exe), str(file), str(ROOT), str(years), str(every)], check=True,
                                         capture_output=True, text=True).stdout)
        t_rust = time.time() - t
        scenario = load(file)
        t = time.time()
        sim = Simulation(scenario, Bundle(scenario.bundle))
        py = []
        for year in range(1, years + 1):
            sim.step()
            if year % every == 0:
                py.append([year, float(sim.peoples.pop.sum()), len(sim.settlements.living_ids())])
        t_py = time.time() - t
    finally:
        file.unlink(missing_ok=True)
    print(f"{name}: {years} years. Python {t_py:.1f}s, Rust {t_rust:.1f}s")
    print(f"{'year':>6} {'people (py)':>14} {'people (rs)':>14} {'ratio':>7} {'towns py':>9} {'towns rs':>9}")
    for (y, p, tp), (_, r, tr) in zip(py, rust["totals"]):
        print(f"{y:>6} {p:>14,.0f} {r:>14,.0f} {r / p if p else 0:>7.2f} {tp:>9} {tr:>9}")


if __name__ == "__main__":
    main(sys.argv[1:])
