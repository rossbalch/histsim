# Contracts for round 5 (the orchestration plan in `orchestration-plan.md`)

Fixed on 8 December 2026 before the builders start. Code against these names. Where another builder's part is missing, fall back as stated; never wait.

## File ownership

| Builder | Owns (only it edits these) |
|---|---|
| A. Export and terrain data | `exporter/*`, `../orogen/*` (only behind the planet-options gate), `histsim/bundle.py`, `docs/reference/bundle-format.md`, `docs/reference/land-side.md`, `docs/archive/m0-notes.md`, new `worlds/*` folders, new `scenarios/poc2.toml`, `second2.toml`, `third2.toml` and new-world scenarios, `tests/test_bundle*.py`, new `tests/test_planet.py` |
| B. Land dynamics and hazards | `histsim/sim/world.py`, `landchange.py`, `climate.py`, `hazards.py`, `tests/test_land.py`, new `tests/test_hazards.py`, `docs/reference/world-life-design.md` (climate section only), new `docs/reference/hazards-design.md` |
| C. Economy and technology | `histsim/sim/commodities.py`, `industry.py`, `economy.py`, `trade.py`, `tests/test_commodities.py`, `tests/test_economy.py`, `docs/reference/economy-design.md`, `docs/reference/commodities-design.md` |
| D. Politics and characters | `histsim/sim/politics.py`, `realms.py`, `characters.py`, `tests/test_politics.py`, `docs/reference/politics-design.md`, `docs/reference/characters-design.md` |
| E. Population, settlements and disease | `histsim/sim/peoples.py`, `settlements.py`, `disease.py`, new `tests/test_population.py`, new `docs/reference/population-design.md` |
| F. Chronicle, viewer and evaluation | `histsim/sim/chronicle.py`, `frames.py`, `histsim/server.py`, `web/*`, `histsim/ensemble.py`, `tests/test_viewer_economy.py`, `tests/test_frames.py`, new `docs/reference/benchmarks.md`; read-only use of `tongues*.py` (a motto helper may go in a new `histsim/sim/mottoes.py`) |

Shared files take small, localized edits only. Re-read the file right before editing, replace an exact string, and assert that it occurs once.
- `histsim/sim/engine.py`, `histsim/scenario.py`: anyone.
- `scenarios/*.toml`: only to add or adjust the owner's own section.

Preserve each file's line endings: check `b"\r\n" in bytes`, then normalise, edit and restore through a small Python script.

## Engine hooks (already in place)

`histsim/sim/parts.py` defines the `Part` protocol: `apply(sim, year, conditions)` before the peoples step, `step(sim, year)` after settlements/trade/economy, `state`, `load`, `digest`, `frame`, `reland`.
- `hazards.Hazards` (B) and `disease.Disease` (E) are stubs, already created by the engine when `[hazards] enabled` or `[disease] enabled`.
- They are saved in keyframes (`state["parts"][name]`), folded into the digest, and recorded in frames as `frame["part_hazards"]` and `frame["part_disease"]`.
- With the stubs on, the history is identical to off (checked: `docs/archive/baseline-digests-round5.json`).

The `[hazards]` and `[disease]` scenario tables are free tables, so the module validates its own keys. Everything except `enabled` is passed through in `scenario.hazards` / `scenario.disease`.

Chronicle: each module declares `DESCRIBE = {kind: fn(record, teller) -> str | None}`. `chronicle.py` registers those of `hazards` and `disease` at import, and `Teller.sentence` looks there first.
- Other modules (economy, realms, characters) that add kinds may also declare `DESCRIBE` and register it with `chronicle.register(...)`, called at the end of `chronicle.py` by F.
- They may instead return text from a function F calls. F keeps the registry.

## Bundle fields (A writes them; readers fall back when missing)

All arrays are per land row (`L`), as in `../reference/bundle-format.md`. Optional.

| Field | dtype | Meaning | Fallback |
|---|---|---|---|
| `temp_states` | float32 (K, L) | mean year temperature, °C, in K exported climate states | the one climate (`temp_year`) |
| `rain_states` | float32 (K, L) | rain, mm a year, in the same states | `rain_year` |
| `state_dt` | float32 (K,) | the global temperature anomaly of each state, °C (0 = the bundle's own) | none: B uses its synthetic swings |
| `deposit_size` | float32 (L,) | deposit size, a relative tonnage 0 to 1 | grade × land area (as now) |
| `rock_age_myr` | float32 (L,) | age of the host rock | the history-record reading (as now) |
| meta `planet` | dict | `{"radius_km", "water_level", "tilt_deg"}` | `{6371, null, 23.4}` |
| meta `sea_level_m` | float | the sea level the bundle was cut at | 0 |
| `shelf_depth_m` | float32 (L,) or per sea cell | depth of the sea next to the coast (for deltas and sea level) | B's proxy |

## Technology ids (C adds the missing ones exactly so)

Institutions: `customary-law`, `code-of-law`, `courts`, `bureaucracy`, `census`, `taxation`, `standing-army`, `civil-service`, `guilds`, `banking`, `universities`, `parliament`, `constitution`, `public-health`, `quarantine`.

Each has sensible prerequisites, an age, and `fx` where meaningful. `public-health` and `quarantine` lower disease spread and death, which E reads through `economy.row_effect("health", ...)` or `economy.knows`.

D reads them through `economy.tix` and treats a missing id as unknown.

## Annals kinds

| Kind | Written by | Figures (at least) |
|---|---|---|
| `earthquake`, `eruption`, `flood`, `river_moved`, `sea_rose`, `sea_fell` | B (`hazards.py`) | `killed`, `rows` or `metres`, the settlements hit |
| `plague`, `famine`, `shortage`, `migration` | E (`disease.py`) | `dead`, `good` for shortages, `from`/`to` rows and `people` for migrations |
| `personal_union`, `colony_founded`, `heir_named` | D (`realms.py`, `characters.py`) | realms, settlements and characters as usual |
| `discovery_realm` | C (economy ledger; the engine's `_world_news` writes the record) | `tech`, `how`; one record per realm, the first time any of its towns knows the technology |
| `institution` | C/D (the first time a realm's capital knows an institution technology) | `tech` |

Every kind gets a sentence (through `DESCRIBE` or in `chronicle.py` by F) and an ensemble count, `annals: <kind>` (F adds a generic counter of every kind).

## Settlements API (E provides; D calls)

`Settlements.found_at(row: int, year: int, species: int, people: float, why: str = "colony") -> int | None`

It founds a new place at a land row, taking `people` from the population there or from the founding realm's towns as E decides, and returns the new settlement id. It returns `None` if the row cannot hold a place (sea, taken, too poor).

D's colonialist realms call it with a coastal row reachable by a sea route. Until E's code lands, D guards the call with `getattr(settlements, "found_at", None)`.

## Scenario switches

- `[hazards] enabled` (B), `[disease] enabled` (E): on in the main scenarios (`poc2`/`second2`/`third2` and `fourth` to `seventh` plus the new worlds). Off in `poc.toml`, `second.toml` and `third.toml`, which pinned tests use.
- `[landchange]` stays as is.
- New keys inside existing sections are allowed for their owners.

## Test budget per builder

Run your own new test module, plus at most two existing fast modules that touch your files. Use no ensembles and never the full suite. Use `--failfast` while developing.

Neutrality is the safety net for builders A, B and E. With their switches off, and old bundles loaded as before, `docs/archive/baseline-digests-round5.json` must still hold for `poc` and `fifth` at 300 years. Check this once at the end with `PYTHONPATH=. .venv/Scripts/python.exe tools/baseline_digests.py <scratch>/out.json`.

C and D change systems that are always on (economy, politics, characters), so the digests will move for them. They check their own tests and the invariants instead: prerequisites, ledger balance, fork replay. F changes no history: its digests must hold.
