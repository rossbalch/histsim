# The histsim app: plan

Written 9 December 2026.

**Status (9 December 2026).**
- Built: A1 to A5.
  - A1: `scenario.from_dict`, `read` and `dumps`, plus the planet options water, radius_km and tilt_deg in `[world.build]`.
  - A2 and A3: `histsim/settings.py`, served at `/api/app/schema` and `/api/app/presets`.
  - A4 and A5: `histsim/library.py`, served at `/api/app/...` by `python -m histsim app`.
  - Tests: `tests/test_app_settings.py` and `tests/test_app_library.py`. The real build test runs only with `HISTSIM_SLOW=1`.
- Licence: GPLv3, chosen.
- Measured for A6: even a tiny world (40,000 detail cells) takes about 45 s to build. Orogen's finish takes about 15 s, and the warmer and colder climate states take about 19 s. Without the climate states a preview would take about 25 s, not a few seconds. A6 needs a lighter path: Orogen's history stage only, or previews made in the background and cached.
- The library's folder: by default the system's usual place for app data (Windows `%APPDATA%\histsim`, macOS `~/Library/Application Support/histsim`, Linux `~/.local/share/histsim`). The user may choose another folder (`/api/app/library`), with or without moving the worlds there; the choice is remembered in `config.json` in the app's settings folder.
- Built: A6 (previews, about 35 s, cached), A7 (signed saved histories, resume checked identical), and Phase B (start page with thumbnails, new-world wizard of Planet, Peoples, History and Review, build progress, Home and Save buttons in the viewer). Tested end to end in the browser with no command line. Still to come: Phase C polish, D (Electron), S (server mode).

## Aims

1. **Now:** a self-contained app that guides anyone through the whole process with a GUI. It needs no command line, no config editing and no installs.
2. **Later, kept in mind only:** a finished world becomes the start of a strategy game, where the world sets the land, the provinces and the starting factions.

## The shape chosen

A desktop app built with Electron, with the Python engine bundled beside it.

- **Planet building:** Electron's own Node runs the Orogen exporter unchanged (`exporter\export-world.mjs`).
- **Screens:** Electron's own browser shows the guided screens and the existing viewer and realm map.
- **History engine:** the Python engine, `python -m histsim`, ships as a bundled program, so users install nothing.

**Why not a pure web page:**
- A full build runs Node with up to 16 GB of memory, and each world is 100–150 MB, more than a browser tab handles reliably.
- The history engine would need porting from Python and NumPy.

**Why not a launcher that opens a browser tab:** it's fine for developers, but strangers get firewall and antivirus prompts and a "localhost" tab that's easy to close by accident.

**Why the GUI comes first:** the guided screens are ordinary web pages. Phases A to C below are built and tested in a browser tab against the Python server, and Phase D only wraps them.

## What exists today (the starting point)

- **Building:** `python -m histsim export` runs `node exporter\export-world.mjs` with the `[world.build]` settings.
  - A build takes about 40–75 s and makes about 40 arrays.
  - It prints a line as each stage ends (`lap()` in `exporter\lib\pipeline.mjs`), with no percentage.
  - The exporter also takes planet options histsim doesn't pass yet: water, sea level, radius, tilt, greenhouse and rain scale.
- **Server:** `histsim\server.py` serves one scenario and world, fixed at start.
  - `Runner` (`sim\engine.py`) plays the history on a thread.
  - It supports play, pause, step, speed, reset (seed and fantasy species), trigger, branch, rewind and switch.
  - It can already pack its whole state to bytes.
- **Scenarios:** `scenario.py` reads a TOML file and checks it into a frozen `Scenario`. Nothing builds one from a dict, and unknown keys are refused.
  - `[[species]]` needs climate ranges and has no defaults.
- **Viewer:** `web\index.html` (world and history) and `web\atlas.html` (realm map and export). There is no start screen.

## Phase A: an engine the GUI can drive

**A1. Scenarios from data.**
- Split `scenario.load` into `from_dict(data)` (all the current checks) and the file reader.
- Add `to_toml(scenario)`, so every world keeps a readable `scenario.toml` that the command line still runs.

**A2. A settings schema.**
- `scenario.py` describes every setting once: its label, a one-line help text, its type and range, its default, and what it needs (characters needs kingdoms, economy needs trade, and so on).
- `GET /api/app/schema` serves it, and the GUI builds its forms from it, so the forms can't drift from what the engine accepts.
- The schema marks each setting **simple** or **advanced**.

**A3. Presets.**
- Planets from the existing scenarios: earth-like (poc2), wet, tilted, large, frost, dune, hothouse.
- Species templates: humans, forest folk, and the other species the scenarios define, each with sensible climate ranges and default foundations.
- The 19 scenarios become examples and the source of these presets.

**A4. A world library.**
- Each world is a folder in the user's data folder (`%APPDATA%\histsim\worlds\<id>\`) holding:
  - `scenario.toml`;
  - the bundle;
  - a thumbnail;
  - saved histories, packed by `Runner`.
- Endpoints:
  - `GET /api/app/worlds` to list them;
  - create, rename, duplicate ("same planet, new history"), delete;
  - `open`, which switches the server to that world: one open world at a time, keeping today's `/api/...` routes.
- The repo's `worlds\` folder stays for development and tests.

**A5. Build jobs with progress.**
- `POST /api/app/build` starts the exporter as a child process and returns a job.
- `GET /api/app/jobs/<id>` gives the stage, a percentage and the time left. Each `lap()` stage gets a weight, measured from past builds.
- A job can be cancelled.
- The exporter gets a `--progress` flag that prints one machine-readable line per stage.

**A6. Planet previews.**
- An exporter `--preview` mode uses few cells and a small raster, and skips climate states, capacity and deposits. It writes one small picture of the land, and is cached by its settings.
- Aim: a few seconds each. Measure first; if it's too slow, preview with Orogen's history stage only.

**A7. Saving and resuming histories:** save the running history into the world's folder and reopen it later, using `Runner`'s existing pack and unpack.

**A8. Checks and errors:**
- Plain-language messages for everything the GUI can trigger: a build failing, too little memory, a full disk.
- Tests for `from_dict`, `to_toml`, the schema, the library and jobs. Existing tests stay green, and existing histories stay byte-identical.

## Phase B: the guided screens

A start page, `web\start.html`, becomes the app's home.

- **Home:** the world library as thumbnails. Open, duplicate, delete, and "New world".
- **New world, step 1, Planet:**
  - Choose a preset, then adjust seed (with a dice button), land share, sea level, planet size and axial tilt, plus warmth and rainfall.
  - A grid of quick previews, one per seed, to pick from.
  - The world size (detail) is offered by what the computer's memory allows.
- **Step 2, Peoples:**
  - Add species from templates, with an "edit" panel for their climate ranges.
  - For each founding group, pick its language from the 11 foundations. A live sample of invented words and names shows how it sounds (a new `GET /api/app/sample` endpoint).
  - Choose which fantasy species take part.
- **Step 3, History:**
  - Length and history seed.
  - Plain-language switches for farming, trade, seafaring, kingdoms, faiths, mining, climate drift, land change, characters, politics, economy, magic, hazards and disease, each with a sentence on what it does.
  - Rates sit under "Advanced".
- **Step 4, Build:** a summary, then the build with a progress bar and the stage names. It opens the viewer when done.
- **The viewer:**
  - Gains a "Home" button and "Save history".
  - "Start again" moves into a small dialog (seed and fantasy species).
  - Everything else stays as it is.
- **Help:** a short first-run tour and a ? on every setting (from the schema's help texts).
- **Credits and About:** the data sources (CC BY 4.0, from CREDITS.md), Orogen, and the licence.

Test each screen in the browser pane. Close the server and tabs afterwards.

## Phase C: polish for strangers (complete, 10 December 2026)

The user judged this phase done after trying the app. Keyboard use, the dark theme and a first run by a stranger weren't checked as items of their own.

- Sensible defaults everywhere, so "New world → Next → Next → Build" gives a good world.
- Keyboard use, readable sizes, a dark theme matching the viewer.
- A memory check before building: warn, and offer a smaller world (done; measured peak about 1 GB at all three detail levels, builds took 100-150 s, so the warning starts below 2, 3 and 4 GB).
- Handle a closed window cleanly: the history is autosaved (one "Autosave" per world; done). Stopping a running build when the window closes belongs to the Electron shell (Phase D).
- Town plans: a drawn, top-down plan of any lived-in settlement, with switchable labels and SVG or PNG export (done; see the README).
- Also built in this phase: the realm map's layers, projections, grids and scale bars; one window for the map, chronicle and town views; the chronicle as a book, with causes and life stories; woods that are cleared; raids; new species and languages.
- Usability pass: someone who has never seen the project makes a world with no help; note where they stall.

## Phase D: the desktop app

Decided on 10 December 2026: the engine is a program of its own, with Python and Node packed beside it, and no port to another language for now. (11 December 2026: a move of the history engine to Rust has been planned and its preparation begun, see [rust-plan.md](rust-plan.md).) The desktop app and a later strategy game (probably in Godot, where players generate their own worlds and histories) both launch it and talk to it through its HTTP requests; the game reads a versioned world file.

- **Engine folder (done):** `tools/package_engine.py`. Tried with no installed Python or Node on the path: it built a small planet, ran 2,000 years and drew a town.
- **Shell (decided):** Tauri, not Electron, for phase 1, which is a general world-building tool that keeps the web screens. It uses the web view Windows already has, so it adds little to the size. Where the text below says Electron, read Tauri.
- **Window (done):** `desktop/` starts the engine on a free port, shows its screens, saves the history shown on closing (asking first while a world builds) and stops the engine. Tried on Windows: start screen, a history, saving by name, a town plan, a realm map export (it lands in Downloads), closing with unsaved history. Not yet tried: printing the chronicle, closing during a build.
- **Portable (done):** the program and the engine folder run from anywhere. First start asks where worlds are kept (`desktop/src-tauri/src/data.rs`). Tried on one PC: choosing with the program, renaming the folder and reopening a saved history, being asked as a different computer, a missing folder. Not tried: a second PC, a folder that can't be written to.
- Still to do: installer; open the About page's outside link in the browser; one window at a time; document the requests and the world file.

- **Electron shell (`app\`):**
  - Its main process starts the Python engine on a free port, with a one-time token in place of today's Host check.
  - It runs the exporter with Electron's Node (`utilityProcess`), passing a memory limit suited to the machine.
  - It opens `start.html` in its own window.
- **Python bundled:** the embeddable Python or PyInstaller, with NumPy; around 40–60 MB.
- **Orogen bundled:** a copy of the fork's files the exporter imports, pinned to a commit.
- **Installer:** electron-builder (NSIS on Windows) with a Start-menu entry and uninstall that leaves worlds in place unless asked. Mac and Linux builds later.
- **Signing:** unsigned Windows installers get a SmartScreen warning. A code-signing certificate costs money each year. Decide before giving it to strangers.
- **Updates:** automatic updates later, from GitHub releases.

## Server deployment (developed alongside, from Phase B on)

Anyone may also run the engine on a server with Docker: the computing happens there, and their worlds stay with them.

**The same engine, two places to run it.** The screens talk to the engine only through its HTTP API (`/api/app/...` and the viewer's routes), so they never need to know where it runs:
- **Desktop:** the engine runs on this computer; the Electron app starts it.
- **Server:** the engine runs in a Docker container. People use it from a browser, or point the desktop app at the server's address ("Engine: this computer / a server").

**Data with the user, computing on the server.** A built planet is a cache, not data to keep.
- Measured on 9 December 2026: building the same planet twice gave identical files. All 55 data files matched byte for byte; only the timings in the manifest differed. A planet is determined by its scenario, the Orogen commit and the exporter version.
- So what a user keeps is small: a **world file**, a zip of `scenario.toml`, `world.json`, saved histories and the thumbnail. It is a few KB, plus the saved histories, which are still to be measured (A7).
- The 100–150 MB planet is rebuilt on the server when needed, and cached there while in use.
- Flow: the desktop app keeps the library locally. To use a server it sends the world file; the server builds the planet if it doesn't hold it, runs the history, and sends saves and exports back. A browser-only user downloads the world file to keep and opens it again next time.
- The world file is also the desktop app's own "export world / import world", useful without any server.

**What server mode needs, beyond Phase A:**
- `python -m histsim app --host 0.0.0.0` and an access token: today the server only listens on 127.0.0.1 and checks the Host header.
- Upload and download of world files (`/api/app/import`, `/api/app/export`).
- One library per token (person), with a cache of planets that is cleared when unused.
- A limit on builds and histories at once. A build is allowed up to 16 GB of memory (measured peak: 1 GB for a small world; a full world is still to be measured), and a history about 1.4 GB.
- TLS and accounts come from a reverse proxy in front (Caddy, nginx), not from histsim.
- Choosing a library folder is a desktop setting. On a server the library is the container's volume (`HISTSIM_HOME`).

**The image:** a Dockerfile with Python, NumPy, Node, the exporter and a pinned copy of the Orogen fork. The volume holds `/data` (`HISTSIM_HOME`). It is built in CI from Phase B onwards, so it never falls behind.

**Licence note:** GPLv3 lets anyone run it on a server without sharing changes they make. The AGPL would require a server operator to offer their changed source to the server's users. Since everything is to be open source, the AGPL is worth deciding on before the first server release.

## Licences (decide before anyone else gets a copy)

- **Orogen is GPLv3.** The app ships Orogen's code, so the app as a whole must be GPLv3 with its source available. That is fine for a free, open app. A paid, closed strategy game would need the author's permission or a different planet builder.
- **histsim is GPLv3** (`LICENSE`), as Orogen is: chosen by the user on 9 December 2026, with everything to be open source.
- **The language data** (NorthEuraLex, WOLD) is CC BY 4.0. It needs credit in the app (Credits screen), which CREDITS.md already covers.

## Keeping the strategy game possible

There is no work on this now, but these choices keep it open:

- **Versioned world folders:** each world folder has a format version, so a game can read it later.
- **Stable IDs:** settlements, realms, peoples and faiths keep stable IDs across save and reload, and province-like regions (a settlement's hinterland) are already computed (`frames.py`). A later "Start a game here" export can turn a chosen year into provinces and factions.
- **No game rules in the engine:** the game would read a world; it would not change how histories run.

## Order and checkpoints

1. **A1–A3:** scenarios from data, the schema and presets. Checkpoint: the CLI and existing histories unchanged.
2. **A4–A5:** the library and build jobs. Checkpoint: make a world through the API with progress.
3. **A6:** previews. Checkpoint: measured preview time.
4. **B:** the guided screens. Checkpoint: a full new world made with no command line, in a browser tab.
5. **A7, C:** saving, polish and the usability pass.
6. **D:** the Electron app and installer. Checkpoint: install on a clean Windows account and make a world.
7. **S:** server mode and the Docker image, alongside B to D (world files, token, host); the image is built in CI. Checkpoint: make and run a world in a container from another computer's browser, keeping only the world file.

The user approves commits at each checkpoint.
