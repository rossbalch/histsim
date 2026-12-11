# histsim

A proof-of-concept fantasy history simulator on [World Orogen](https://github.com/raguilar011095/planet_heightmap_generation) planets. The documents are sorted in `docs` (see `docs\README.md`): active plans at the top, how things work in `docs\reference`, old plans and reports in `docs\archive`, research and the first Orogen trial in `docs\research`.

**State: alpha 0.1** (milestone M5). A world is exported from Orogen and a history runs on it: species spread and take up farming, languages split into families, settlements and trade routes grow, seafaring is invented, realms rise, fight and fall, faiths spread, and disasters strike, some of them changing the land itself. The viewer plays it, branches it, compares branches and explains ruins, and any region can be exported as a pack for a game. Languages are founded on the sounds of real ones, Polynesian among them (a species may name `foundations` in its scenario), and each has a small grammar and a dictionary. Results, limits and open choices are in `docs\archive\progress-report-languages.md` (earlier: `docs\archive\progress-report-m5.md`, `docs\archive\progress-report.md`); cautions about the worlds in `docs\archive\m0-notes.md`.

Licensed under the GNU General Public License v3 (`LICENSE`), as Orogen is.

## Download

To use histsim, get the zip from [Releases](https://github.com/rossbalch/histsim/releases) (Windows 10 or 11, 64-bit), unzip it and run `histsim.exe`. Nothing else needs installing. The program is not signed, so Windows may warn the first time: choose "More info", then "Run anyway".

Everything below is for building it from source.

## Needs

- Node 26, and in `..\orogen` (beside this folder) [this fork of World Orogen](https://github.com/rossbalch/planet_heightmap_generation), which has changes histsim depends on
- Python 3.15 with NumPy in `.venv`
- `exporter\node_modules` (delaunator, robust-predicates)

To set up from nothing, start in the folder that will hold both:

```powershell
git clone https://github.com/rossbalch/histsim.git
```

```powershell
git clone https://github.com/rossbalch/planet_heightmap_generation.git orogen
```

```powershell
cd histsim
```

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

The app is being built (`docs\app-plan.md`). This starts the app and prints its address (open `http://127.0.0.1:8770/start`, or the port shown). There you make a world step by step (planet with a preview, peoples and their languages, the history), watch it build, and open it; no command line or scenario file is needed. Worlds are kept in the system's usual place for app data (such as `%APPDATA%\histsim` on Windows), in a folder of your choosing, or in `HISTSIM_HOME` when that is set.

```powershell
.\.venv\Scripts\python.exe -m histsim app
```

To make a folder that runs the app on a Windows PC with nothing installed (about 180 MB, with Python, NumPy, Node and the Orogen files inside), run this; it downloads three files from python.org, PyPI and nodejs.org, checks them against pinned checksums, and writes `engine\` in the folder you name. Start it there with `Start histsim.cmd`.

```powershell
.\.venv\Scripts\python.exe tools\package_engine.py ..\engine-build
```

For the app in its own window (Tauri; needs Rust, Node and Microsoft's C++ build tools), build the engine folder above, then:

```powershell
cd desktop; npm ci; npm run build
```

This makes `desktop\src-tauri\target\release\histsim-desktop.exe`. It looks for the engine in `engine` beside itself, in `engine-build\engine` above it, or where `HISTSIM_ENGINE` says. Closing the window saves the history shown as "Autosave" and stops the engine.

**The download:** build the window, then run `tools\package_engine.py ..\engine-build --zip` with everything committed. It makes one zip holding `histsim.exe`, the `engine` folder and a note; whoever downloads it unzips it and runs the program, with nothing else to install. (Without `--zip` it still puts the program beside `engine`.) On first start it asks where to keep your worlds: with the program (in `data\`, so copying the folder brings them along), where they are now or in your user folder, or a folder you pick. The answer is kept in `histsim-settings.json` beside the program; delete it to be asked again. A choice outside the program's folder is remembered for each computer, so it asks again on another one, and also if the folder can't be opened. The other computer needs 64-bit Windows 10 or 11 with WebView2.

Without the app, run these from this folder. Build the world the scenario describes:

```powershell
.\.venv\Scripts\python.exe -m histsim export scenarios\poc.toml
```

Check it:

```powershell
.\.venv\Scripts\python.exe -m histsim check scenarios\poc.toml
```

Look at it (then open the address it prints):

```powershell
.\.venv\Scripts\python.exe -m histsim serve scenarios\poc.toml
```

Write a game session pack for one region (this runs the whole history first):

```powershell
.\.venv\Scripts\python.exe -m histsim region scenarios\second.toml --lat 7.8 --lon 49.36 --radius 400
```

Write dictionaries and grammars of its languages (this runs the whole history first). Without `--language` you get the biggest language of each founding sound:

```powershell
.\.venv\Scripts\python.exe -m histsim dictionary scenarios\poc.toml
```

In the viewer, the Languages panel does the same for any living language, and puts a short English sentence into it. Languages know about 1,400 meanings and a small grammar (`histsim\sim\grammar.py`): enough for names, sayings, inscriptions and short sentences, not for ordinary prose. The history itself carries 210 basic words; the rest (`vocabulary.py`) are worked out when asked from the sound changes and borrowings it records (`extended.py`), so related languages keep regular correspondences and adding words changes no history.

Each species names `foundations` in its scenario section, one per founding group: the real languages whose sounds and word shapes its first languages take, before their own sound changes carry them away. `"random"` in place of a name draws one from the history's seed when the history begins; new worlds in the app start with it. They are english, german, french, latin, russian, swahili, japanese, polynesian (Hawaiian), mayan (Q'eqchi', checked against Tzotzil), arabic, norse (Icelandic), greek, turkish, hindi, mandarin (without its tones), spanish, and two for elves: elvish (Finnish with Latin, airy, with qu and long vowels marked é) and sylvan (Welsh, with dd, ll and softening consonants). The elvish two draw on the same real languages that famous invented elvish tongues did, but copy none of their words or names.

Draw a sheet of test faces, grouped by species and climate, then the dress of the largest peoples and the arms of realms and signs of faiths with their stories (this runs the whole history first; the page goes to `worlds\exports`):

```powershell
.\.venv\Scripts\python.exe -m histsim faces scenarios\poc.toml
```

Which fantasy species take part is chosen by `fantasy` under `[peoples]` in the scenario, by `--fantasy all|none|ids` on the command line, or by the viewer's tickboxes before a history starts. Humans take the founding groups of those left out. What people look like (`sim\looks.py`) follows ancestry and, slowly, climate (`looks_pace` sets how slowly); portraits are drawn by code (`portraits.py`). Looks affect nothing in the history.

Each people (the speakers of one language) keeps a tradition of dress, and each realm and faith an emblem (`sim\culture.py`, design in `docs\reference\culture-design.md`): dress is inherited when a language parts from its parent, borrowed along recorded trade, rule and borders, and changed with land, means and fashion; arms are made when the annals record a realm's founding and change only with what they record later (a usurper's house, a change of faith, a conquest, an empire). Each tells its own story from those records. Portraits wear their people's dress; the viewer's realm panel shows a realm's banner as of the year shown (`emblems.py`). Culture affects nothing in the history.

With `[mining] enabled`, deposits are dug and run out, and some peoples come to live in halls under the mountains (`sim\mining.py`, design in `docs\reference\mining-design.md`); a species' `delving` sets its leaning, and `hues` and `hue_chance` give fantasy peoples a chance of blue, green, yellow, purple or red skin.

The realm map (the viewer's link, or `/atlas`) draws the history as a parchment atlas that scrolls round the world: realms with light shading and borders, terrain symbols, rivers, settlements by size (deep towns under the mountains and capitals marked), peoples as figures with their migrations, and badges for wars and troubles; click a group of figures to meet five of its people. Its Export… button writes the whole world or the view as an SVG with named layers for printing at any size, or as a large PNG, at a chosen detail and print size and with a choice of what to include (`web\atlas-export.js`). The world viewer shows the same peoples, migrations, badges and settlement marks over a natural-colour map.

Any lived-in settlement has a **town plan** (`/town`): a top-down vector drawing made from what the history knows of the place in the year shown. Its climate and ground choose the building materials, hills and trees; its people's language family chooses how they lay out a town (lanes, courts, grid, rings, great halls, snow domes) and gives its streets and quarters their names; its size, realm and surroundings give it walls, a citadel, a harbour, a river, farms and mills. Open one by clicking a town on the realm map, from a town's story in the world viewer, or from the "Town plans" link. Name plate, quarter, street and landmark names, scale bar, contour lines, hill shading and woods can each be switched off, and the plan saved as SVG or as PNG (2,000 to 8,000 pixels wide), whole or only the part on screen, with what is switched off left out. A city of more than 9,000 people is drawn as its old heart. The same town in the same year is drawn the same way. The river, shore and hills of a site are fixed, and a town grows outward from its market, so the streets it laid when small are still there when it is great; they keep their founders' pattern and names whoever lives there later. A town that has shrunk keeps its old streets and walls, with the deserted parts in ruins. Code: `histsim	ownview.py` (from the history to a description), `histsim	ownplan.py` (the drawing), `web	own.js`; `tools	own_examples.py` draws a set of examples without a history.

For another world, copy the scenario, change `world.bundle` and `world.build`, and export again.

## Test

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -t .
```

## Layout

| Folder | Holds |
|---|---|
| `exporter` | Node script that builds an Orogen world and writes a bundle |
| `docs` | The plan, the bundle format, design notes, the agent journal and the progress reports; `research` holds the two research reports with their notes, `trials` the first trial of Orogen |
| `scenarios` | Scenario files |
| `histsim` | Python: bundle reader, scenario reader, map layers, local server; `sim` holds the simulation |
| `tests` | Tests |
| `web` | The viewer |
| `worlds` | Exported bundles (not in git) |

## Licence

World Orogen is GPL-3.0, and the exporter imports its code. No licence file has been added to this repository yet.

`histsim/sim/foundations.json` (the sound statistics behind the founding languages) is derived from NorthEuraLex and WOLD, both CC BY 4.0. See `CREDITS.md` for the sources, the authors and what was changed.
