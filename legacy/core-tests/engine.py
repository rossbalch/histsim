"""Hold the Rust engine's layer 1 (the natural history) against Python's with the later parts switched off.
    python legacy/core-tests/engine.py [scenario] [years] [every]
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
          "2c": ("kingdoms", "characters", "politics"),
          "3": ("characters",), "4": ()}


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
                py.append([year, float(sim.peoples.pop.sum()), len(sim.settlements.living_ids()),
                           len(sim.realms.realm_list), sum(1 for r in sim.realms.realm_list if r.get("ended") is None),
                           len(sim.realms.ruler_list), len(sim.realms.annals.log)])
        t_py = time.time() - t
    finally:
        file.unlink(missing_ok=True)
    print(f"{name}: {years} years. Python {t_py:.1f}s, Rust {t_rust:.1f}s")
    print(f"{'year':>6} {'people (py)':>13} {'people (rs)':>13} {'towns py/rs':>12} {'realms py/rs':>13} {'standing':>10} {'rulers':>10} {'annals':>12}")
    for (y, p, tp, *a), (_, r, tr, *b) in zip(py, rust["totals"]):
        print(f"{y:>6} {p:>13,.0f} {r:>13,.0f} {f'{tp}/{tr}':>12} {f'{a[0]}/{b[0]}':>13} {f'{a[1]}/{b[1]}':>10} {f'{a[2]}/{b[2]}':>10} {f'{a[3]}/{b[3]}':>12}")


if __name__ == "__main__":
    main(sys.argv[1:])
