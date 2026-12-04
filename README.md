# histsim

A proof-of-concept fantasy history simulator on [World Orogen](https://github.com/raguilar011095/planet_heightmap_generation) planets. The plan is in `..\plans\Fantasy history simulator plan.md`.

**State: M3.** A world is exported from Orogen and a history runs on it: species spread and take up farming, languages split into families, eruptions, magical disasters, droughts and plagues strike, settlements and trade routes grow, and words and sickness travel them. The viewer plays it, branches it and compares branches. Results, limits and open tuning choices are in `docs\progress-report.md`; cautions about the worlds in `docs\m0-notes.md`.

## Needs

- Node 26 and the Orogen clone in `..\orogen`
- Python 3.15 with NumPy in `.venv`
- `exporter\node_modules` (delaunator, robust-predicates)

To set up from nothing:

```powershell
uv venv .venv --python 3.15
```

```powershell
uv pip install --python .venv\Scripts\python.exe numpy==2.5.5
```

```powershell
npm install --prefix exporter --ignore-scripts
```

## Use

Run these from this folder. Build the world the scenario describes:

```powershell
.venv\Scripts\python.exe -m histsim export scenarios\poc.toml
```

Check it:

```powershell
.venv\Scripts\python.exe -m histsim check scenarios\poc.toml
```

Look at it (then open the address it prints):

```powershell
.venv\Scripts\python.exe -m histsim serve scenarios\poc.toml
```

For another world, copy the scenario, change `world.bundle` and `world.build`, and export again.

## Test

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -t .
```

## Layout

| Folder | Holds |
|---|---|
| `exporter` | Node script that builds an Orogen world and writes a bundle |
| `docs` | The bundle format, design notes, the agent journal and the progress report |
| `scenarios` | Scenario files |
| `histsim` | Python: bundle reader, scenario reader, map layers, local server; `sim` holds the simulation |
| `tests` | Tests |
| `web` | The viewer |
| `worlds` | Exported bundles (not in git) |

## Licence

World Orogen is GPL-3.0, and the exporter imports its code. No licence file has been added to this repository yet.
