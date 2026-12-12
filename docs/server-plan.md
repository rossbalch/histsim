# The Rust server: plan

Written 12 December 2026. Stage 6 of `rust-plan.md`, chosen by the user as **option A: port the whole server to Rust**, not a Python server over the Rust engine. The app is not in general release and time is not the constraint, so the aim is to do it right.

## Aim

One program, `histsim-server`, answering the requests the screens make now with replies of the same shape, so the web screens need no change. Python is then not needed to run the app (Node stays for Orogen).

## Decisions

1. **HTTP by hand over `std::net`.** The server only listens on 127.0.0.1 and answers the app's own screens. No HTTP crate is in the offline cache and none is needed: requests are small, replies are JSON or raw bytes. The checks Python makes are kept (Host and Origin must be the viewer's own, POST must be JSON, size limits).
2. **Same routes, same shapes.** `/api/app/*` (settings, library, builds, previews, saves), `/api/history/*` (views of a history at a year), `/api/world`, `/api/layer`, rasters and the binary arrays. Each route is checked against Python's reply on the same world.
3. **Views read from frames.** Python's views read recorded frames of past years. The Rust engine will keep the same: a frame every few years (people, places, realms), so a view of year N reads the nearest frame.
4. **Saves are replays** (`save.rs`); frames are rebuilt on load.
5. **Pieces that draw** (town plans, portraits, emblems, exports) are ported last and checked by comparing what they draw, not byte for byte where the drawing uses floating point.

## Python to port

| Python | Lines | What it is |
|---|---|---|
| `server.py` | 979 | routes and views |
| `sim/engine.py` | 1,458 | the runner: frames, status, layers, logs, control |
| `library.py`, `settings.py`, `scenario.py` | 1,508 | worlds on disk, settings, scenario checks, builds, previews |
| `export_*.py`, `export_text.py` | ~1,500 | exports |
| `townplan.py`, `townview.py` | 2,474 | town plans |
| `portraits.py`, `emblems.py` | ~1,300 | faces and emblems |
| `sim/chronicle.py`, `culture_words.py`, `reasons.py`, `grammar.py`, `frames.py` | | the words in the views |

## Order

1. HTTP layer, routing, errors, app state (open world, runner) and the `status`, `layer`, `network`, `events` views.
2. The rest of the history views: realms, realm, town, faiths, story, chronicle, languages, tree, words, land, place, economy, climate, marks, society, life, cards, card.
3. App routes: library, worlds, settings, presets, schema, create, update, rename, duplicate, delete, check, history save/load/delete.
4. Builds and previews of planets (these call Orogen, which is JavaScript: the server launches it as a child process).
5. Exports, town plans, portraits, emblems.
6. The app (Tauri) starts the Rust server; Python removed from the install.

## Checking

For every route: the same request on the same world and year against both servers, and the replies compared (JSON equal apart from agreed differences; arrays equal). The harness lives in `core/tests/`.

Where Rust's history differs from Python's (different random draws, see the journal), views are compared on the engine's own state rather than across engines.

## Progress

- 12 December, done: `http.rs`, `frames.rs`, `runner.rs`, `server.rs`, `layers.rs`, `views.rs`, program `histsim-server`.
- Routes done: the screens' files; `/api/<array>`; `/api/world`, `/api/layer`, `/api/wind`, `/api/cell`, `/api/total` (checked equal to Python on all 21 layers, cells and totals: `core/tests/server_world.py`); `/api/history/status`, `layer` (people, headcount, species, farming, farmed_since, language, realm, faith, magic, strain, cleared, sea, under, mines), `events`, `network`, `realms`, `faiths`, `control` (play, step, pause, speed, reset). `core/tests/server_smoke.py` plays 1,100 years and reads them.
- Known gaps in what is done: `status` shows 0 for languages; `difference` layer, branches, rewind and orders from the screen are refused; `under` was not checked against Python.
- Views done (12 to 13 December): `chronicle`, `story`, `realm` (detail, with politics), `languages`, `tree`, `land`, `place`, `words`, `phrase`, `wealth` (layer), `economy`, `tech_places`, `place_economy`, `climate`, `regimes`, `regime_layer`, `marks`, `life`. All smoke-tested for shape in `server_smoke.py`; not value-compared with Python (the two histories draw differently).
- Gaps: realm `emblem` is null (emblems not ported); `life` has no part frames (`part` null); realm detail for a past year lacks money and members.
- Also done (13 December): character `cards` and `card` (with mottoes and a shorter life than Python's), event `sites`, and forced events from the screen (`trigger` for a year to come: events, unrest, war, prophet). Realms' and events' orders are kept in the save and replayed.
- App routes done (13 December): `library.rs` and `app.rs`: schema and presets (data/schema.json, data/presets.json, written from Python once), current, worlds, library (and moving it), system, world, create, update, rename, duplicate, delete, check, unique peoples, language sample, build (Orogen exporter as a child process, an example world linked in when the planet matches a preset), job, cancel, previews (cached pictures by key), thumbnails, open, close, history save, load and delete. Saved histories are the engine's replay saves (plain JSON, so no signing key); a `.hist` file the Python app made cannot be opened. `histsim-server --app <histsim folder> [port] [library folder]` starts the app; `core/tests/server_app.py` and `server_preview.py` check it.
- The desktop window starts `histsim-server.exe --app` when the engine folder holds it, else Python as before (`desktop/src-tauri/src/engine.rs`). Packaging (`tools/package_engine.py`) does not yet put the Rust program or `foundations.json` in the engine folder.
- Done since: `seafaring` view, `queued` orders and `sea_stage` in status, branches (past-year forced events, plain forks, rewind, switch, drop; up to 6, other branches held as engines with their frames), the `compare` view, the `difference` layer, and choosing fantasy peoples on reset.
- Done 13 December: `dictionary` download (a stored zip of dictionary.md and words.csv), a stand-in `portrait` (a head-and-shoulders SVG coloured from the character's hash; the painted faces are not ported), the `/api/world` scenario block with magic, events and languages, per-species `people` in the status series, `tools/package_engine.py --rust` (an engine folder with no Python or NumPy: `histsim-server.exe`, the screens, data, and `foundations.json`; checked by `core/tests/server_packaged.py`), and `core/tests/shape_compare.py` (the same routes of the Python and Rust servers have the same JSON shape).
- Done 13 December: `town` plans. `core/src/townplan/` is the port of `townplan.py` (land, streets, trees and farms, buildings, the SVG) and `core/src/townview.rs` of `townview.spec_of` (relief, coast bearing, tradition, street words from the founders' language). The rules and look are the Python's; chance is the Rust `Stream`, so a town has the same kind of streets, walls, greens and farms but not the same houses. Checked by `core/tests/server_town.py` and by eye on the town page (river, walls, quarters, greens, farms, woods). Plans are drawn on the request thread and are not cached.
- Done 13 December (night): realm emblems (`emblems.rs` draws the shield, banner, roundel, badge and pennant; `culture_words.rs` tells the blazon and the story of each version; the realm view carries `emblem`), painted faces (`portraits.rs`: a fresh painter driven by the same inputs as `portraits.py`: looks, age, sex, dress, hue, marks, arms; used by `portrait`, `/api/app/face` and `society`), and `society` (`society.rs`). The painter is new code in the spirit of the old one, so faces are alike in kind but not identical. Checked by `core/tests/server_emblems.py` and by eye (a sheet of twenty portraits, a society tile).
- Done 13 December (night): region `export` (`region.rs`), the first, lean edition of the pack (`region.rs`).
- Done 13 December (later): the whole region pack, ported from `export_region.py`, `export_text.py`, `export_tales.py` and `export_map.py` (`region.rs`, `region_story.rs`, `region_time.rs`, `region_text.rs`, `region_tales.rs`, `region_map.rs`): README, gazetteer, realms, peoples (word lists, grammar, sayings, dress, name-building), timeline (ages, folded runs), names, rumours with their key, map.svg (relief picture, coast, rivers, borders, roads, places) and region.json, with rivers, landmarks, islands, tensions and hooks. Names and rumours draw from the Rust random stream, so they differ in detail from Python's. Sea lanes in `network` now follow ocean cells (`seapath.rs`, as `World.sea_path`). Checked by `core/tests/server_region.py` (it can unpack the zip) and `server_sealanes.py`.
- Still to do: the rest of the Python pack (rivers, landmarks, coined names, rumours, ages, hooks), a closer match of the faces to Python's, dropping Python from the engine folder for good (the packaging README, the leftover debug prints).
