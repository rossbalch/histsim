"""python -m histsim app  (the app: a world library in the browser)
python -m histsim <export|check|serve|region|dictionary|faces|ensemble> <scenario.toml>"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from . import layers
from .bundle import Bundle, BundleError
from .library import node_program
from .scenario import ROOT, Scenario, ScenarioError, choose, differences, load
from .server import make_server

OPTIONS = {"seed": "--seed", "continents": "--continents", "time_myr": "--time",
           "history_cells": "--history-cells", "detail_cells": "--detail-cells", "sim_cells": "--sim-cells"}
CLIMATE_OPTIONS = {"temperature": "--temperature", "rainfall": "--rainfall", "climate_shape": "--climate-shape",
                   "water": "--water", "radius_km": "--radius", "tilt_deg": "--tilt"}   # (only when the scenario gives them)


def export_command(scenario: Scenario) -> list[str]:
    command = [node_program(), "--max-old-space-size=16000", str(ROOT / "exporter" / "export-world.mjs"),
               "--out", str(scenario.bundle), "--name", scenario.bundle.name]
    for key, option in OPTIONS.items():
        command += [option, str(scenario.build[key])]
    for key, option in CLIMATE_OPTIONS.items():          # (the climate controls, only when the scenario gives them)
        if key in scenario.build:
            command += [option, str(scenario.build[key])]
    return command


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="histsim", description="Fantasy history simulator")
    parser.add_argument("action", choices=("app", "export", "check", "serve", "region", "dictionary", "faces", "ensemble"),
                        help="app: the app, with its world library (no scenario needed); "
                             "export: build the scenario's world; check: validate it; serve: open the viewer; "
                             "region: run the history and write one region of it for a game; "
                             "dictionary: run the history and write dictionaries and grammars of its languages; "
                             "faces: run the history and write a sheet of test faces; "
                             "ensemble: run several seeds of the scenario and tabulate how much they differ")
    parser.add_argument("scenario", nargs="?", help="a scenario file, e.g. scenarios/poc.toml")
    parser.add_argument("--port", type=int, default=8770)
    parser.add_argument("--force", action="store_true", help="export even if the world already exists")
    parser.add_argument("--lat", type=float, help="region: latitude of its centre")
    parser.add_argument("--lon", type=float, help="region: longitude of its centre")
    parser.add_argument("--radius", type=float, default=300.0, help="region: radius in km")
    parser.add_argument("--year", type=int, help="region: the year to export (default: the last one run)")
    parser.add_argument("--years", type=int, help="region, dictionary, faces: years of history to run (default: the scenario's)")
    parser.add_argument("--out", help="region, dictionary: zip file to write; faces: page to write")
    parser.add_argument("--seeds", type=int, default=6, help="ensemble: how many seeds to run (1 to N)")
    parser.add_argument("--workers", type=int, default=3, help="ensemble: runs at once")
    parser.add_argument("--each", type=int, default=12, help="faces: how many to draw per species and climate")
    parser.add_argument("--language", action="append", help="dictionary: a language by name or number (may be "
                        "repeated; default: the biggest of each founding sound)")
    parser.add_argument("--fantasy", help='which fantasy species take part: all, none, or ids with commas '
                        "(default: as the scenario says)")
    args = parser.parse_args(argv)
    if args.action == "app":
        return app(args.port)
    if args.scenario is None:
        parser.error(f"{args.action} needs a scenario file")
    if args.action == "region" and (args.lat is None or args.lon is None):
        parser.error("region needs --lat and --lon")
    try:
        scenario = load(args.scenario)
        if args.fantasy is not None:
            word = args.fantasy.strip()
            scenario = choose(scenario, word if word in ("all", "none") else [w.strip() for w in word.split(",") if w.strip()])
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
        if args.action == "region":
            from .export_region import check_circle, export_name, export_zip
            from .sim.engine import Simulation
            try:                                        # (a bad circle is refused before the long run)
                check_circle(args.lat, args.lon, args.radius, args.year)
                if args.years is not None and args.years < 1:
                    raise ValueError("--years must be 1 or more")
            except ValueError as error:
                print(f"error: {error}", file=sys.stderr)
                return 2
            sim = Simulation(scenario, bundle)
            sim.run(args.years or scenario.time["years"])
            try:
                data = export_zip(sim, args.lat, args.lon, args.radius, args.year)
            except ValueError as error:
                print(f"error: {error}", file=sys.stderr)
                return 2
            out = Path(args.out or export_name(sim, args.lat, args.lon, args.radius, args.year))
            out.write_bytes(data)
            print(f"wrote {out}")
            return 0
        if args.action == "ensemble":
            from .ensemble import ensemble
            if args.seeds < 1 or args.workers < 1:
                print("error: --seeds and --workers must be 1 or more", file=sys.stderr)
                return 2
            print(ensemble(args.scenario, range(1, args.seeds + 1), args.years, args.workers, args.out))
            return 0
        if args.action == "dictionary":
            from .export_dictionary import dictionary_zip, find_language, main_languages, zip_name
            from .sim.engine import Simulation
            if args.years is not None and args.years < 1:
                print("error: --years must be 1 or more", file=sys.stderr)
                return 2
            sim = Simulation(scenario, bundle)
            sim.run(args.years or scenario.time["years"])
            try:
                wanted = [find_language(sim, w) for w in args.language] if args.language else main_languages(sim)
                data = dictionary_zip(sim, list(dict.fromkeys(wanted)))
            except ValueError as error:
                print(f"error: {error}", file=sys.stderr)
                return 2
            out = Path(args.out or scenario.bundle.parent / "exports" / zip_name(sim, list(dict.fromkeys(wanted))))
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(data)
            print(f"wrote {out}")
            return 0
        if args.action == "faces":
            from .export_faces import sheet
            from .sim.engine import Simulation
            if (args.years is not None and args.years < 1) or args.each < 1:
                print("error: --years and --each must be 1 or more", file=sys.stderr)
                return 2
            sim = Simulation(scenario, bundle)
            sim.run(args.years or scenario.time["years"])
            out = Path(args.out or scenario.bundle.parent / "exports" / f"faces-{scenario.bundle.name}-y{sim.year}.html")
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(sheet(sim, args.each), encoding="utf-8")
            print(f"wrote {out}")
            return 0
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



def app(port: int) -> int:
    """The app: the world library and the viewer, with no world open until one is chosen."""
    from .library import Library
    library = Library()
    server = make_server(port=port, library=library)
    print(f"histsim at http://127.0.0.1:{server.server_address[1]}/start  (worlds in {library.root}; Ctrl+C to stop)",
          flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
