# Saved histories: the two kinds

Updated 15 December 2026 (`core/src/save.rs`, `core/src/snap.rs`, `docs/snapshot-plan.md`, `docs/reports/snapshot-spike.md`).

A saved history is a `.hist` file (JSON) in the world's `histories/` folder with a `.json` of its name, year and size, and, for the second kind, a `.state` file.

| | Recipe (format 1) | With state (format 2) |
|---|---|---|
| What is written | scenario text, seed, orders, year, digest (a few KB) | the same, and the state of the engine in `<id>.state` (deflated) |
| Opening | plays the history again from year 0 to the saved year: 10-16 minutes at year 6000, with a progress bar | reads the state: a few seconds at year 6000 (about 4 s measured) |
| File size | about 5 KB | tens of MB (see the report's measured sizes) |
| Past frames | all, as they are played again | the year 0 frame and the saved year, and the summary of every year recorded (`past` in the save: people, farming, languages, places, realms, sea stage), so the charts and the timeline's figures reach back to the start; the maps of the years between are not there, and going back or branching plays from year 0 |

The save dialogs let the user choose (`kind`: `state` or `recipe` in `POST /api/app/history_save`); the window's own Autosave on close is with state. A format 2 save always holds the whole recipe, so it can be played again: if the state is of another `STATE_VERSION`, damaged, or does not reach the saved digest, the history is played again instead (the page says so).

## The state

`Engine::state_save` writes little-endian bytes: whole numbers as varints, floats as their raw bits, maps in key order, JSON values as text. The first byte says whether the land has changed since `Engine::new` made it: if not, the tables that depend on the land (`land:` fields) are not written; if so, they are, except the world itself, which is made again from the sunderings (`make_world`). The borrowings log is written column by column as differences. Orders are not in the state: they come from the recipe. `Engine::state_load` reads it into an engine made by `Engine::new` for the same scenario, seed and bundle.

## Keeping it right

See "Saved state" in `CLAUDE.md`. `tests/state_roundtrip.rs` compares a loaded engine with a straight run, byte for byte over every field (`Engine::state_all`), on six worlds (four with land change), with orders given before and after the save.
