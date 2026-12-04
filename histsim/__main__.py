"""python -m histsim <export|check|serve> <scenario.toml>"""

from __future__ import annotations

import argparse
import subprocess
import sys

from . import layers
from .bundle import Bundle, BundleError
from .scenario import ROOT, Scenario, ScenarioError, differences, load
from .server import make_server

OPTIONS = {"seed": "--seed", "continents": "--continents", "time_myr": "--time",
           "history_cells": "--history-cells", "detail_cells": "--detail-cells", "sim_cells": "--sim-cells"}


def export_command(scenario: Scenario) -> list[str]:
    command = ["node", "--max-old-space-size=16000", str(ROOT / "exporter" / "export-world.mjs"),
               "--out", str(scenario.bundle), "--name", scenario.bundle.name]
    for key, option in OPTIONS.items():
        command += [option, str(scenario.build[key])]
    return command


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="histsim", description="Fantasy history simulator")
    parser.add_argument("action", choices=("export", "check", "serve"),
                        help="export: build the scenario's world; check: validate it; serve: open the viewer")
    parser.add_argument("scenario", help="a scenario file, e.g. scenarios/poc.toml")
    parser.add_argument("--port", type=int, default=8770)
    parser.add_argument("--force", action="store_true", help="export even if the world already exists")
    args = parser.parse_args(argv)
    try:
        scenario = load(args.scenario)
        if args.action == "export":
            if (scenario.bundle / "manifest.json").exists() and not args.force:
                print(f"{scenario.bundle} already holds a world; use --force to build it again")
                return 1
            return subprocess.run(export_command(scenario)).returncode
        bundle = Bundle(scenario.bundle)
        problems = bundle.check()
        for problem in problems:
            print("PROBLEM:", problem)
        stale = differences(scenario, bundle.manifest.get("generator", {}))
        for difference in stale:
            print("WARNING:", difference, "(export again with --force to rebuild)")
        if args.action == "check":
            land = float(bundle["area_km2"][bundle["land_cells"]].sum(dtype="float64"))
            print(f"{bundle.cells:,} cells, {bundle.manifest['land_cells']:,} land ({land / 1e6:.0f} million km2); "
                  f"species: {', '.join(s['name'] for s in scenario.species)}")
            print(f"could feed {layers.totals(bundle, mask=0) / 1e6:.0f} million by rain alone, "
                  f"{layers.totals(bundle, mask=15) / 1e6:.0f} million with every technique")
            print("sound" if not problems else f"{len(problems)} problem(s)")
            return 1 if problems else 0
        if problems:
            return 1
        server = make_server(scenario, bundle, args.port)
        print(f"viewer at http://127.0.0.1:{server.server_address[1]}/  (Ctrl+C to stop)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0
    except (ScenarioError, BundleError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
