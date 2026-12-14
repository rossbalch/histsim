# histsim

A proof-of-concept fantasy history simulator on [World Orogen](https://github.com/raguilar011095/planet_heightmap_generation) planets. The documents are sorted in `docs` (see `docs\README.md`): active plans at the top, how things work in `docs\reference`, old plans and reports in `docs\archive`, research and the first Orogen trial in `docs\research`.

**State: alpha 0.1** (milestone M5). A world is exported from Orogen and a history runs on it: species spread and take up farming, languages split into families, settlements and trade routes grow, seafaring is invented, realms rise, fight and fall, faiths spread, and disasters strike, some of them changing the land itself. The viewer plays it, branches it, compares branches and explains ruins, and any region can be exported as a pack for a game. Languages are founded on the sounds of real ones, Polynesian among them (a species may name `foundations` in its scenario), and each has a small grammar and a dictionary. Results, limits and open choices are in `docs\archive\progress-report-languages.md` (earlier: `docs\archive\progress-report-m5.md`, `docs\archive\progress-report.md`); cautions about the worlds in `docs\archive\m0-notes.md`.

Licensed under the GNU General Public License v3 (`LICENSE`), as Orogen is.

## Download

To use histsim, get the zip from [Releases](https://github.com/rossbalch/histsim/releases) (Windows 10 or 11, 64-bit), unzip it and run `histsim.exe`. Nothing else needs installing. The program is not signed, so Windows may warn the first time: choose "More info", then "Run anyway".

Everything below is for building it from source.

## Needs

- Rust (to build the engine in `core`), Node 26, and in `..\orogen` (beside this folder) [this fork of World Orogen](https://github.com/rossbalch/planet_heightmap_generation), which has changes histsim depends on
- `exporter\node_modules` (delaunator, robust-predicates)
- Python 3 only for the helper scripts in `tools` (packaging, the statistical check); the engine itself is Rust. The first engine, in Python, is kept in `legacy\python` as the reference the Rust one was checked against (`legacy\README.md`).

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
npm install --prefix exporter --ignore-scripts
```

Build the engine (the server, `histsim-server`):

```powershell
cd core; cargo build --release; cd ..
```

## Use

The app is `histsim-server --app`: it starts the app and prints its address (open `http://127.0.0.1:8770/start`, or the port shown). There you make a world step by step (planet with a preview, peoples and their languages, the history), watch it build, and open it; no command line or scenario file is needed. Worlds are kept in the system's usual place for app data (such as `%APPDATA%\histsim` on Windows), in a folder of your choosing, or in `HISTSIM_HOME` when that is set.

```powershell
.\core\target\release\histsim-server.exe --app . 8770
```

To make a folder that runs the app on a Windows PC with nothing installed (the server, Node and the Orogen files), run this (any recent Python 3); it downloads Node from nodejs.org, checks it against a pinned checksum, and writes `engine\` in the folder you name. Start it there with `Start histsim.cmd`.

```powershell
python tools\package_engine.py ..\engine-build
```

For the app in its own window (Tauri; needs Rust, Node and Microsoft's C++ build tools), build the engine folder above, then:

```powershell
cd desktop; npm ci; npm run build
```

This makes `desktop\src-tauri\target\release\histsim-desktop.exe`. It looks for the engine in `engine` beside itself, in `engine-build\engine` above it, or where `HISTSIM_ENGINE` says. Closing the window saves the history shown as "Autosave" and stops the engine.

**The download:** build the window, then run `tools\package_engine.py ..\engine-build --zip` with everything committed. It makes one zip holding `histsim.exe`, the `engine` folder and a note; whoever downloads it unzips it and runs the program, with nothing else to install. (Without `--zip` it still puts the program beside `engine`.) On first start it asks where to keep your worlds: with the program (in `data\`, so copying the folder brings them along), where they are now or in your user folder, or a folder you pick. The answer is kept in `histsim-settings.json` beside the program; delete it to be asked again. A choice outside the program's folder is remembered for each computer, so it asks again on another one, and also if the folder can't be opened. The other computer needs 64-bit Windows 10 or 11 with WebView2.

Without the app, serve one scenario's world and history to the viewer (then open the address it prints):

```powershell
.\core\target\release\histsim-server.exe scenarios\poc.toml . 8770
```

The viewer does the rest: the region pack for a game session (run the history to the year wanted, then export a circle of the map), the dictionaries and grammars of the languages (the Languages panel, which also puts a short English sentence into any living language), test faces, and the dress, arms and signs with their stories. The command-line versions of these (`export`, `check`, `region`, `dictionary`, `faces`) belong to the Python engine and are in `legacy\python` only. Languages know about 1,400 meanings and a small grammar (`core/src/grammar.rs`): enough for names, sayings, inscriptions and short sentences, not for ordinary prose. The history itself carries 210 basic words; the rest (`core/src/words.rs`, `core/src/dictionary.rs`) are worked out when asked from the sound changes and borrowings it records, so related languages keep regular correspondences and adding words changes no history.

Each species names `foundations` in its scenario section, one per founding group: the real languages whose sounds and word shapes its first languages take, before their own sound changes carry them away. `"random"` in place of a name draws one from the history's seed when the history begins; new worlds in the app start with it. They are english, german, french, latin, russian, swahili, japanese, polynesian (Hawaiian), mayan (Q'eqchi', checked against Tzotzil), arabic, norse (Icelandic), greek, turkish, hindi, mandarin (without its tones), spanish, and two for elves: elvish (Finnish with Latin, airy, with qu and long vowels marked é) and sylvan (Welsh, with dd, ll and softening consonants). The elvish two draw on the same real languages that famous invented elvish tongues did, but copy none of their words or names.

Which fantasy species take part is chosen by `fantasy` under `[peoples]` in the scenario or by the viewer's tickboxes before a history starts. Humans take the founding groups of those left out. What people look like (`core/src/looks.rs`) follows ancestry and, slowly, climate (`looks_pace` sets how slowly); portraits are drawn by code (`core/src/portraits.rs`). Looks affect nothing in the history.

Each people (the speakers of one language) keeps a tradition of dress, and each realm and faith an emblem (`core/src/culture.rs`, design in `docs\reference\culture-design.md`): dress is inherited when a language parts from its parent, borrowed along recorded trade, rule and borders, and changed with land, means and fashion; arms are made when the annals record a realm's founding and change only with what they record later (a usurper's house, a change of faith, a conquest, an empire). Each tells its own story from those records. Portraits wear their people's dress; the viewer's realm panel shows a realm's banner as of the year shown (`core/src/emblems.rs`). Culture affects nothing in the history.

With `[mining] enabled`, deposits are dug and run out, and some peoples come to live in halls under the mountains (`core/src/mining.rs`, design in `docs\reference\mining-design.md`); a species' `delving` sets its leaning, and `hues` and `hue_chance` give fantasy peoples a chance of blue, green, yellow, purple or red skin.

The realm map (the viewer's link, or `/atlas`) draws the history as a parchment atlas that scrolls round the world: realms with light shading and borders, terrain symbols, rivers, settlements by size (deep towns under the mountains and capitals marked), peoples as figures with their migrations, and badges for wars and troubles; click a group of figures to meet five of its people. Its Export… button writes the whole world or the view as an SVG with named layers for printing at any size, or as a large PNG, at a chosen detail and print size and with a choice of what to include (`web\atlas-export.js`). The world viewer shows the same peoples, migrations, badges and settlement marks over a natural-colour map.

Any lived-in settlement has a **town plan** (`/town`): a top-down vector drawing made from what the history knows of the place in the year shown. Its climate and ground choose the building materials, hills and trees; its people's language family chooses how they lay out a town (lanes, courts, grid, rings, great halls, snow domes) and gives its streets and quarters their names; its size, realm and surroundings give it walls, a citadel, a harbour, a river, farms and mills. Open one by clicking a town on the realm map, from a town's story in the world viewer, or from the "Town plans" link. Name plate, quarter, street and landmark names, scale bar, contour lines, hill shading and woods can each be switched off, and the plan saved as SVG or as PNG (2,000 to 8,000 pixels wide), whole or only the part on screen, with what is switched off left out. A city of more than 9,000 people is drawn as its old heart. The same town in the same year is drawn the same way. The river, shore and hills of a site are fixed, and a town grows outward from its market, so the streets it laid when small are still there when it is great; they keep their founders' pattern and names whoever lives there later. A town that has shrunk keeps its old streets and walls, with the deserted parts in ruins. Code: `core/src/townview.rs` (from the history to a description), `core/src/townplan` (the drawing), `web/town.js`.

For another world, copy the scenario, change `world.bundle` and `world.build`, and export again.

## Test

The engine's unit tests, and the check that its histories are the same kind as the recorded ones (a few minutes on a fast machine):

```powershell
cd core; cargo test --release; cd ..
```

```powershell
python tools\rust_stats.py record out.json
```

```powershell
python tools\rust_stats.py compare tools\golden\rust_stats.json out.json
```

The scripts in `core\tests\*.py` compared the Rust engine with the Python one while it was being ported. Rust is the ground truth now, so they are no longer maintained and may differ; the Python environment for them is in `legacy\README.md`.

## Layout

| Folder | Holds |
|---|---|
| `exporter` | Node script that builds an Orogen world and writes a bundle |
| `docs` | The plan, the bundle format, design notes, the agent journal and the progress reports; `research` holds the two research reports with their notes, `trials` the first trial of Orogen |
| `scenarios` | Scenario files |
| `core` | The engine and server, in Rust (crate `histsim-core`); `tests` holds the old comparisons with the Python engine (no longer maintained), `data` the tables it reads |
| `desktop` | The window (Tauri) |
| `legacy` | The first engine, in Python, kept as the reference the Rust one was checked against |
| `tools` | Packaging, the language foundations builder and the statistical check |
| `web` | The viewer |
| `worlds` | Exported bundles (not in git) |

## Licence

World Orogen is GPL-3.0, and the exporter imports its code. No licence file has been added to this repository yet.

`core/data/foundations.json` (the sound statistics behind the founding languages) is derived from NorthEuraLex and WOLD, both CC BY 4.0. See `CREDITS.md` for the sources, the authors and what was changed.
