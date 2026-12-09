# World Orogen trial, 4 December 2026

Version: v3.0.1, commit `ed466f9` (9 November 2026), cloned to `..\orogen`. Run from a local static server in the Claude desktop browser pane.

## How to run it

```powershell
python -I -m http.server 8765 --bind 127.0.0.1 --directory D:\Coding\terraingenerator\orogen
```

Then open `http://localhost:8765/evolution.html`, `import.html` or `generate.html`. With this server, use the `.html` names; the site's own menu links (`/evolution`) need the repo's `tuning/dev-server.mjs` instead.

The pages load Three.js and Delaunator from cdn.jsdelivr.net, so an internet connection is needed. A search of the app code found no analytics calls (not a full audit).

The clone has its own `.claude/settings.json` with a hook that runs `node v2/tools/check-style.mjs` after file edits. This applies if a Claude Code session is opened inside `orogen`.

## Measured timings (one run each)

| Task | Time |
|---|---|
| 1,200 Myr tectonic history (default settings) | 110 s |
| Add detail, 2.5M cells (15 km), at 800 Myr | 68 s |
| Import built-in Earth heightmap, 204k cells, with climate | 18 s |

The console reports the map being painted on the GPU. The history ran in a worker; no sign of GPU simulation.

## What was seen (world seed 1147854392)

- Terrain: continents, mountain belts, island chains, a rift-like sea, rivers and lakes. Convincing as map inspiration (`orogen-screens/01`, `02`).
- The detail pass logged 1,185 closed basins, 442 deltas and 6 ice sheets.
- Seasons: January and July rainfall differ clearly, with the tropical rain belt moving (`03`, `04`).
- Winds and ocean currents each have their own layer.
- Earth check: the Köppen map shows the Sahara, Arabian and Australian deserts, the Amazon and Siberia's continental climates where expected (`05`). Judged by eye only; no score was computed.
- Fault: a narrow, ruler-straight rain band near 60 degrees latitude, on Earth at about 60 S (`06`) and on the generated world at about 60 N.

## Export (panel inspected, nothing downloaded)

- Colour and data layers: heightmaps, land mask, Köppen, rivers and lakes, temperature, precipitation, pressure, wind, currents, ice, geology, resources, food.
- Season choices are Year, January, July or all three; no choice of 12 individual months.
- Ten projections. At 2.5M cells the native width is 4096; 8192 and 16384 are labelled as enlargements.
- Maximum detail offered is 10M cells (8 km, about 3 min).

## Not tested

Actual export files, the 10M detail level, the Generate tool, Geology and Food layers, whether mountains match plate history, a second seed, kgsherman/tectonics, world-gen, web-exoplasim and Terrain Diffusion.

## Rain band fix (4 December 2026)

Changed in the local clone: `v2/js/climate/temperature.js`. A copy of the diff is in `orogen-rain-band-fix.patch`.

**Cause.** Open-sea cells poleward of about 61 degrees were treated as perennial ice sheet and given the 1.5 km "ice dome", which chilled the surface air over water by about 12 C. Rain piled up along that step.

**Fix.** The dome height is now multiplied by the share of land around each cell (Gaussian, 800 km), so it rises gradually inland and vanishes over open sea. A first attempt that cut it off at the coastline removed the band but caused heavy rain on single Antarctic coast cells.

| Annual rain, mm/month | Before | After |
|---|---|---|
| Earth: largest 1-degree jump in zonal mean, 50-75 S | 86 | 11 |
| Mostly-ocean test world: largest jump, 45-80 degrees | 91 | 4 |
| Earth sea cells 60-80 S, 95th percentile | 313 | 127 |
| Earth land cells 60-80 S, median | 13 | 34 |
| Earth land cells 60-80 S, 95th percentile | 69 | 131 |

**Side effects.**
- Antarctica gets more rain than before; a few cells on the Peninsula and Victoria Land still reach 300-600.
- Koppen class changes on 2.6% of Earth land cells, mostly between 15 and 75 N and along the Antarctic coast (about 200 of 27,000 cells there go from ice cap to tundra).
- Global temperatures away from the poles move by 0.3 C or less.

**Not checked.** The Koppen accuracy score against observed climate: it needs the reference data and two npm packages downloaded. The repo's `check-phase` tests were not run. The generated world from the trial was not re-run in the app.

See `orogen-screens/07-earth-rain-fixed.jpg`.

## Accuracy score for the rain band fix (4 December 2026)

Orogen's own `tuning/climate/evaluate.mjs`, which compares the Koppen map from the built-in Earth heightmap with the observed Kottek et al. grid (1976-2000). Run on copies of the original and fixed code.

| Mesh, seed | Exact class, before / after | Major group, before / after | Objective, before / after |
|---|---|---|---|
| 160k, 1234 | 47.03 / 46.53 % | 79.09 / 79.20 % | 0.7272 / 0.7256 |
| 160k, 7 | 47.70 / 47.23 % | 79.43 / 79.55 % | 0.7267 / 0.7262 |
| 160k, 99 | 47.16 / 46.71 % | 78.92 / 79.04 % | 0.7271 / 0.7259 |
| 40k, 1234 | 46.35 / 45.65 % | 79.16 / 79.36 % | 0.7235 / 0.7222 |

The fix is slightly worse on exact class (0.5 to 0.7 points) and the objective, slightly better on major group (0.1 to 0.2 points).

Net change in exactly matched cells (160k, seed 1234; 48,532 scored): north 45-66 -118, Antarctic -69, south mid-latitudes -63, Arctic -22, north 20-45 -1, tropics +26.

Likely reason, not tested: the model's parameters were tuned with the cold ocean dome present, so removing it shifts temperatures slightly away from the tuned state.

Downloads (kept in the session's temporary folder only): `Koeppen-Geiger-ASCII.zip` from the Wayback Machine, and npm packages pngjs 7.0.0, delaunator 5.0.1, robust-predicates 3.0.3, installed with scripts disabled.

**Decision (4 December 2026):** keep the fix. Committed locally in `orogen` as `723a959` on branch `fix/sea-ice-dome-rain-band`; not pushed.
