# Orchestration plan: every suggested improvement in one pass

Written 8 December 2026, from the state at commit `89f31af`. Not yet executed.

Aim: all the improvements on the terrain and civilisation lists, done by parallel builders with fixed contracts. There is one integration test round and one measuring round at the end, not a test-and-tune cycle per item.

## Principles (to save time and tokens)

1. **Contracts first, by the coordinator, once.** Tech ids, annals kinds, bundle field names and engine hook points are fixed before anyone builds. Builders then code against them without waiting for each other.
2. **One owner per file.** No two builders edit the same file. `engine.py` gets its hook points in phase 0, so builders fill hooks in their own modules instead of editing it. If a builder must edit it, the edit is small and localized: exact string, a count assertion, and a re-read first.
3. **Builders do not measure.** Each builder runs only its own new tests plus at most two fast existing modules, and runs no ensembles. Every builder must leave neutral switches (off means the old history), so integration failures are rare and local.
4. **One integration, one measurement, one fix-up.**
   - The coordinator runs the full suite once and one large ensemble once.
   - One fix-up builder handles everything found, with at most one confirming ensemble on the worlds affected.
5. **Briefs are self-contained.** Each builder gets its own file list, contracts and done criteria, so it reads only what it needs. Sub-agents report in under 400 words.

## Phase 0: contracts (coordinator, about 30 minutes, no agents)

- **`docs/archive/contracts-round5.md`:** file ownership table (below); the new bundle fields with names, dtypes and meanings; the new technology ids; the new annals kinds and which module describes each; and the scenario switches.
- **Chronicle registry:** a small hook in `chronicle.py`.
  - Any module may export `DESCRIBE = {kind: fn(record, teller) -> str}`, and `Teller.sentence` falls through to the registry.
  - Builders then write their own sentences without touching `chronicle.py`. `landchange.py` already works this way.
- **Engine hooks:** empty calls in `engine.step`, `state`/`load`/`digest` and `frame` for the new modules `hazards`, `disease` and `institutions`, each guarded by its scenario switch. Builders implement the modules; the engine is already wired.
- **Fixed technology ids (institutions):** `customary-law`, `code-of-law`, `courts`, `bureaucracy`, `census`, `taxation`, `standing-army`, `civil-service`, `guilds`, `banking`, `universities`, `parliament`, `constitution`, `public-health`, `quarantine`. Some exist already; the economy builder adds the rest with these exact names.
- **Fixed annals kinds:**
  - land and hazards: `earthquake`, `eruption`, `flood`, `river_moved`, `sea_rose`, `sea_fell`;
  - population: `plague`, `famine`, `shortage`, `migration`;
  - politics and characters: `personal_union`, `colony_founded`, `heir_named`;
  - economy: `discovery_realm` (first in a realm);
  - institutions: `institution`.
- **Baseline:** record the current digests of `poc` and `fifth` (a few hundred years each) so "off is neutral" can be checked against something.

## Phase 1: six builders in parallel (one wave)

| Builder | Owns | Work |
|---|---|---|
| **A. Export and terrain data** | `exporter/*`, Orogen source if needed, `bundle.py`, `docs/reference/bundle-format.md`, `docs/reference/land-side.md`, `worlds/*` (new folders only) | (1) deposit size or tonnage and real rock ages, if Orogen holds them, else documented proxies; (2) planet options: water level, radius and axial tilt (see 'Planet options gate' below); (3) export Orogen's climate states (several, for the sim to blend) in the field names fixed by contract; (4) recalibrate gem and stone rarity on real export data; (5) re-export `poc`, `second` and `third` with all new fields, and export one wet and one high-tilt world, next to the old ones |
| **B. Land dynamics and hazards** | `world.py`, `landchange.py`, `climate.py`, new `hazards.py`, `tests/test_land.py`, new `tests/test_hazards.py` | (1) climate anomaly zero at year 0 (or the bundle's state at year 0), and blending of exported climate states when present; (2) multi-cell deltas (land rows that can be born from shelf cells) and coasts that can drown; (3) sea level that moves with climate; (4) earthquakes, eruptions, great floods and river course changes as keyed events that change land and hit towns |
| **C. Economy and technology** | `commodities.py`, `industry.py`, `economy.py`, `trade.py`, `tests/test_commodities.py`, `tests/test_economy.py`, the economy and commodities docs | (1) institutions as technologies (contract ids) with effects; (2) the `sea` effect in wealth and the open-sea lanes; (3) a less spread-dominated discovery mix and slower late ages; (4) `discovery_realm` records, so each realm's first find is told |
| **D. Politics and characters** | `politics.py`, `realms.py`, `characters.py`, `tests/test_politics.py`, `docs/reference/politics-design.md` | (1) institutions shape regimes: needs and modifiers read the contract ids, and missing ids count as unknown until C's work lands; (2) personal unions from marriage claims; (3) heirs as characters; (4) colonies founded at new coastal sites (through the settlements API agreed with E); (5) character skills built by practice; (6) investigate the `sixth` realm drop and settle the colonialist weight in short replays only |
| **E. Population, settlements and disease** | `peoples.py`, `settlements.py`, new `disease.py`, new `tests/test_population.py` | (1) plague and disease spread along trade routes, eased by sanitation, `public-health` and `quarantine`; (2) famine and food or fuel shortages from climate, war and trade cut-off; (3) migrations driven by climate, told in the annals; (4) a founding rule for sparse peoples, so Highland on dry worlds and Forest folk can found towns and realms (scenario numbers or `found_*` rules); (5) a settlements API for D's new colonies (`found_at(row, year, people, realm)`) |
| **F. Chronicle, viewer and evaluation** | `chronicle.py` (after phase 0), `server.py`, `web/*`, `frames.py`, `tongues*` (read only, except a motto helper), `ensemble.py`, new `docs/reference/benchmarks.md`, `tests/test_viewer_economy.py`, `tests/test_frames.py` | (1) mottoes in the character's language; (2) regime and stance on map labels; (3) viewer layers for hazards, disease and institutions, reading frames; (4) a real browser check that the wealth layer paints; (5) real-history benchmarks (city-size rank and size, realm lifetimes, war frequency, technology diffusion lags, from published sources) as ensemble measures, with a scoring table; (6) ensemble measures for every new annals kind |

**Planet options gate (builder A, decided by the user).** A first checks whether Orogen can take water level, planet radius and axial tilt.
- If it can, A passes them through the exporter and carries on.
- If it cannot, A stops its other work and changes Orogen itself (`orogen` fork): sea level against the hypsometry, radius through surface area, gravity-free scaling of cell sizes and distances, and tilt through the insolation and seasons that drive the climate and biomes.
- A then validates the change before resuming:
  - with default values, the output is identical to today's (same seed, byte-equal bundle or equal checksums);
  - each option moves the result the right way: more water gives less land, a larger radius gives more area and the same land share, and more tilt gives stronger seasons and wider polar and tropical zones;
  - a test script in the exporter covers these cases.
- Only then does A do the re-exports and the new worlds. Those worlds use the new options (one wet, one high-tilt, one large-radius).
- The gate pauses A only. B to F keep building, because they read A's output only through the contract field names with fallbacks.
- If the Orogen change takes A past the others, phase 2 waits for A: the re-exported worlds are part of the big ensemble.

How the dependencies are handled without waiting:
- B reads A's climate and sea fields through the contract names, with a fallback when they are missing.
- D reads C's institution ids through `tix`, treating a missing id as unknown.
- D calls E's `found_at` through the contract signature. Until E lands it uses a stub that refuses, so D's tests force it.
- F writes measures and layers for kinds that B, C, D and E emit, through the contract list.

Each builder:
- runs its own new tests plus at most two fast existing modules;
- does not run ensembles;
- does not commit.

## Phase 2: integration and measurement (coordinator)

1. Full test suite once, in the background (about 25 minutes). Fix trivial breakages directly, such as tests pinned to a chance outcome like the two earlier fixes. Collect anything real for phase 3.
2. One large ensemble with no tuning in between, in the background (about 2.5 to 3 hours at 3 workers):
   - all worlds, including the re-exported ones and the two new exports;
   - 3 seeds each, 4,000 years;
   - scored against F's benchmarks and the targets in the briefs.
3. A cheap smoke test of the viewer on one world, in the in-app browser, for past years and the new layers.

## Phase 3: one fix-up builder (only if needed)

One builder gets the full list in a single brief: failing tests, tuning targets missed and viewer issues. It works from short replays of saved keyframes and is allowed one confirming ensemble on the affected worlds only. The coordinator then runs the full suite a last time.

## Phase 4: close (coordinator)

- Update `project-report.md` (new section and road map), `journal.md` and the ensemble results file.
- Write one summary for the user.
- Ask about the commit at the very end. Nothing is committed or pushed without approval.

## Cost and time estimate

- **Agents:** 6 builders, 1 fix-up, and possibly 1 browser check (inside F).
- **Wall time:** phase 1 is about 1.5 to 2 hours in parallel, or 3 to 4 hours if builder A has to change Orogen; phase 2 about 3 hours, mostly unattended compute; phase 3 about 1.5 hours if needed. That is about 6 to 7 hours in all.
- **Test rounds:** two full-suite runs in total (integration and final) and one large ensemble, plus at most one small confirming ensemble.

## Defaults the coordinator will take unless told otherwise

- **Re-exported worlds:** `poc`, `second` and `third` are re-exported to new folders (`poc2`, `second2`, `third2`), and the main scenarios are switched to them. Tests that pin a fingerprint of the old world keep using the old bundle, so they stay meaningful.
- **New systems:** they are on in all scenarios except the pinned test ones, and off means the old history.
- **Planet options:** decided: if Orogen lacks them, builder A implements and validates them in Orogen first (see the gate above).
- **Benchmarks:** they come from published secondary sources, cited in `docs/reference/benchmarks.md`, and are used to score, not to fit.
