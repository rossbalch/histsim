# histsim

A proof-of-concept fantasy history simulator on [World Orogen](https://github.com/raguilar011095/planet_heightmap_generation) planets. The plan is in `..\plans\Fantasy history simulator plan.md`.

**State: M5.** A world is exported from Orogen and a history runs on it: species spread and take up farming, languages split into families, settlements and trade routes grow, seafaring is invented, realms rise, fight and fall, faiths spread, and disasters strike, some of them changing the land itself. The viewer plays it, branches it, compares branches and explains ruins, and any region can be exported as a pack for a game. Languages are founded on the sounds of real ones, Polynesian among them (a species may name `foundations` in its scenario), and each has a small grammar and a dictionary. Results, limits and open choices are in `docs\progress-report-languages.md` (earlier: `docs\progress-report-m5.md`, `docs\progress-report.md`); cautions about the worlds in `docs\m0-notes.md`.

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

Write a game session pack for one region (this runs the whole history first):

```powershell
.venv\Scripts\python.exe -m histsim region scenarios\second.toml --lat 7.8 --lon 49.36 --radius 400
```

Write dictionaries and grammars of its languages (this runs the whole history first). Without `--language` you get the biggest language of each founding sound:

```powershell
.venv\Scripts\python.exe -m histsim dictionary scenarios\poc.toml
```

In the viewer, the Languages panel does the same for any living language, and puts a short English sentence into it. Languages know about 1,400 meanings and a small grammar (`histsim\sim\grammar.py`): enough for names, sayings, inscriptions and short sentences, not for ordinary prose. The history itself carries 210 basic words; the rest (`vocabulary.py`) are worked out when asked from the sound changes and borrowings it records (`extended.py`), so related languages keep regular correspondences and adding words changes no history.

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

`histsim/sim/foundations.json` (the sound statistics behind the founding languages) is derived from NorthEuraLex and WOLD, both CC BY 4.0. See `CREDITS.md` for the sources, the authors and what was changed.
