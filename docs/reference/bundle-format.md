# World bundle format, version 1

A world bundle is a folder that holds one planet, exported once from World Orogen and read by the simulator. The exporter (`exporter/export-world.mjs`) writes it; `histsim/bundle.py` reads it.

## Files

- `manifest.json`: UTF-8 JSON, described below.
- `<key>.bin`: one raw array each, little-endian, C order, no header.

## manifest.json

```json
{
  "format": "histsim-world",
  "version": 1,
  "name": "poc",
  "radius_km": 6371,
  "planet": { "radius_km": 6371, "water_level": null, "tilt_deg": 23.44, "ocean_share": 0.70 },
  "sea_level_m": 0,
  "cells": 160000,
  "land_cells": 47000,
  "raster": { "width": 2048, "height": 1024 },
  "generator": { "orogen_commit": "723a959", "seed": 12345, "continents": 0.3, "time_myr": 300,
                 "history_cells": 20000, "detail_cells": 640000, "sim_cells": 160000 },
  "arrays": { "<key>": { "file": "<key>.bin", "dtype": "float32", "shape": [160000], "unit": "m", "description": "..." } },
  "techniques": ["flood", "canal", "terrace", "raised"],
  "climate_cases": [ { "dT": 0, "p_scale": 1.0 } ],
  "base_case": 0,
  "legends": { "koppen": ["Ocean", "Af"], "rock": [], "boundary": [], "staple": [], "lifestyle": [], "resource": [] },
  "resource_grades": { "poor": 0.15, "moderate": 0.4, "rich": 0.7 },
  "hotspots": [ { "lat": 0, "lon": 0, "strength": 1, "name": "" } ],
  "notes": [ "anything approximated or missing" ]
}
```

`dtype` is a NumPy type name: `uint8`, `int16`, `int32`, `float16`, `float32`. A legend is a list whose index is the stored code. The `boundary` legend is `none`, `ridge (diverging)`, `transform`, `subducting plate (trench)`, `overriding plate (arc side)`, `collision` (codes 0 to 5). `resource_grades` gives Orogen's own thresholds on the 0-to-1 deposit strength, `{ "poor": 0.15, "moderate": 0.4, "rich": 0.7 }` (geology-config.js `deposits.grades`). The exporter may add further keys (`orogen_reference`, `timings_s`, `finish_stage_s`, `peak_memory_gb`, extra `generator` fields); readers ignore keys they do not know. `cells` is the mesh's own count, which can differ from `sim_cells` by one (Orogen's meshes add a pole cell).

## Conventions

- `N` = `cells` (all simulation cells, sea included), `L` = `land_cells`, `H`,`W` = raster height and width.
- Unit vectors are z-up: +z is the north pole, longitude 0 is +x, longitude 90 E is +y. Latitude and longitude are in degrees.
- Rasters are equirectangular: row 0 at the north edge, column 0 at 180 W, values at pixel centres.
- Months are January first.

## Arrays

Required unless marked optional. An optional array that is left out must be explained in `notes`.

| key | dtype | shape | meaning |
|---|---|---|---|
| `xyz` | float32 | N,3 | cell position, unit vector |
| `lat`, `lon` | float32 | N | degrees |
| `area_km2` | float32 | N | cell area; sums to about 510 million |
| `neighbor_offsets` | int32 | N+1 | CSR start of each cell's neighbours |
| `neighbor_index` | int32 | M | neighbour cell numbers; symmetric |
| `terrain` | uint8 | N | 0 ocean, 1 land, 2 mostly lake |
| `land_cells` | int32 | L | cell numbers with terrain 1 |
| `elevation_m` | float32 | N | area mean of the detail cells; for land cells the mean of their land parts |
| `relief_m` | float32 | N | standard deviation of detail elevation inside the cell; for land cells over their land parts only |
| `lake_fraction` | float32 | N | 0 to 1 |
| `land_km2` | float32 | N | optional; dry-land area inside the cell (no sea, no lake water), km2: `area_km2` times the dry share of its detail cells, so never more than `area_km2` |
| `river_q` | float32 | N | largest river discharge in the cell, m3/s; 0 for none |
| `river_to` | int32 | N | downstream neighbouring cell of the river carrying the most water in the cell, or -1 (mouth, sink, or no river). No cycles. A smaller river sharing a cell with a bigger one follows the bigger from there |
| `temp_c` | float32 | 12,N | monthly mean air temperature |
| `precip_mm` | float32 | 12,N | monthly precipitation; unclamped, so a few extreme outliers occur (tens of thousands of mm a year, mostly polar and at sea) |
| `wind_u`, `wind_v` | float32 | 12,N | optional; surface wind, east and north, m/s (Orogen's circulation already applies its surface share) |
| `koppen` | uint8 | N | legend `koppen`; 0 for ocean |
| `soil`, `flood`, `canal`, `wetland`, `pasture` | float32 | N | 0 to 1; 0 at sea |
| `slope_m_per_km` | float32 | N | ground slope; 0 at sea |
| `rock` | uint8 | N | legend `rock` |
| `boundary` | uint8 | N | plate boundary class at the exported moment, legend `boundary`, 0 for none |
| `volcano` | float32 | N | volcanic activity 0 to 1, larger is more active; cell means below 0.05 are stored as 0. Spreading ridges score 0.3, so most non-zero cells at sea are ridges |
| `resource` | float32 | R,N | optional; deposit strength 0 to 1 per legend `resource`, graded by `resource_grades`. Orogen's deposit grid is 0.25, 0.5, 1 or 2 degrees depending on the detail cells (the manifest notes give the step used), so neighbouring cells often share one value |
| `gem` | float32 | G,N | optional; gem richness 0 to 1 per legend `gem` (Orogen's Gems age: diamonds, rubies and sapphires, emeralds, aquamarine-tourmaline-topaz, opal, turquoise, lapis, amethyst, jade, garnet), graded like `resource`. The richest grid cell in each cell, from geology/ages.js `resourceField` on the same deposit grid |
| `stone` | float32 | S,N | optional; building stone richness 0 to 1 per legend `stone` (limestone, sandstone, granite and gneiss, basalt and tuff, marble, slate, clay): Orogen's Building stone age, the rocks where they make the ground |
| `resource_reach` | float32 | Q,N | optional; ore richness 0 to 1 as an early age could reach it, per legend `resource_reach` (flint, obsidian, agate, salt, bitumen, copper / gold / silver at the surface, copper / tin / gold / lead-silver in pits and shafts, iron of the Iron Age, outcropping coal, peat). Orogen applies each age's reach and cut-off to the deposit richness: the same copper is nothing to the Copper Age, a little to the Bronze Age, a mine to the Industrial. `resource` is the deep, bulk reading; the gap between them is what technology unlocks |
| `rock_age_myr` | int16 | N | optional; rough age of the host rock, Myr: the cover's age where sediment cover is over 0.15 km, else Myr since the last orogeny, else since the crust formed (pre-history crust reads as the history's length plus its start age). Orogen does not date rocks in the finish; this is a reading of the history's record, not a map age. 0 at sea |
| `cover_km` | float32 | N | optional; sediment cover over the basement, km (0 at sea). Under about 50 m a seam or ore lies bare; deeper it wants shafts |
| `exhum_km` | float32 | N | optional; depth the ground has been worn since its rocks lay at depth (what erosion has bared) |
| `wild_food` | float32 | L | optional; people per km2 of the cell's area gatherers could live on from wild plants and game (living.js `gatherAt`, base case), apart from the way of life the land is given |
| `fish_food` | float32 | L | optional; the same from fish, sea and fresh water |
| `river_end` | uint8 | N | optional; 0 no river end here, 1 a river mouth at the sea, 2 a river that ends in a lake or inland sink |
| `coast` | uint8 | N | optional; land cells: 1 next to the open sea, 2 next to a lake only, 0 neither |
| `ice_share` | float32 | N | optional; share of the cell's land that is ice cap (Koppen EF); `koppen` holds only the commonest class |
| `capacity` | float32 | C,16,L | pre-industrial people per km2 each land cell could feed, for climate case `c` and technique mask `m` (bit 0 flood, 1 canal, 2 terrace, 3 raised); per km2 of the cell's whole area (its sea parts feed none), so `capacity * area_km2` is the cell's people. The land inside sea- and lake-majority cells is not lost: its people are added to the land cell sharing the longest edge with it (dropped only where none touches it). Adding a technique can lower a cell's capacity: that is Orogen's rule (watered land is farmed instead of grazed, a way of life can switch) |
| `staple` | uint8 | L | main staple, base case, all techniques; legend `staple` |
| `lifestyle` | uint8 | L | way of life, base case, all techniques; legend `lifestyle` |
| `raster_cell` | int32 | H,W | the simulation cell each pixel falls in |
| `raster_elevation_m` | int16 | H,W | detail elevation, for pictures |
| `raster_water` | uint8 | H,W | 0 land, 1 ocean, 2 lake; from the detail world |
| `river_start` | int32 | K+1 | start of each river polyline in the point arrays |
| `river_lat`, `river_lon`, `river_flow` | float32 | P | polyline points, degrees and m3/s, listed downstream |

## Land side (added after the first three worlds)

The arrays `gem`, `stone`, `resource_reach`, `rock_age_myr`, `cover_km`, `exhum_km`, `wild_food`, `fish_food`, `river_end`, `coast` and `ice_share` are optional, and the legends `gem`, `stone` and `resource_reach` go with the first three. A bundle without them (`poc`, `second`, `third`) loads and runs; the simulator makes proxies from the rock, the height, the slope, the climate and the river tree (`docs/reference/land-side.md` says which). `Bundle.check()` tests their shapes and ranges when present. The exporter writes all of them (`worlds/fourth` is the first world that has them).

## Climate states, deposit size, shelf and planet (round 5, 8 December 2026)

All optional; a bundle without them (every world before `poc2`) loads as before, and `Bundle.planet` / `Bundle.sea_level_m` read as Earth's and 0. `Bundle.check()` tests their shapes and ranges when present.

| key | dtype | shape | meaning |
|---|---|---|---|
| `temp_states` | float32 | KS,L | year mean air temperature of each land row, °C, in KS climate states (as `temp_c`'s year: the mean over the cell's land parts) |
| `rain_states` | float32 | KS,L | year rain of each land row, mm, in the same states |
| `state_dt` | float32 | KS | each state's global mean temperature anomaly, °C, in rising order; exactly one is 0, and that state is the bundle's own climate (`temp_c`'s year to within 0.01 °C) |
| `deposit_size` | float32 | L | relative tonnage 0 to 1: the largest Orogen deposit district (geology/districts.js: ground connected at moderate grade or better, split round its peaks; score = grade × km²) of any metal reaching the row, on a log scale from 100 (0) to 10^6 (1). Orogen holds grade and extent, not tonnes |
| `shelf_depth_m` | float32 | L | depth of the shallowest bundle sea cell next to the land row (that cell's mean floor), m; 0 inland |

The states: Orogen's climate (`planetClimate`) run again on the finish's own climate surface with the energy balance's greenhouse forcing changed, aimed at -3, -1.5, +1 and +2 °C through one probe run (about 0.67 °C per W/m²), then each finished cell's months by `cellClimate` on the finished surface. The exporter's default makes 5 states, about -3, -1.5, 0, +1, +2 °C (land warms a little more than the globe). The ice, rivers, soil and land are held at the base finish; only temperature and rain move. `--no-climate-states` leaves them out. Cost: about 25 s an export, whatever its size (the climate's 1° grid).

Manifest keys:

- `planet`: `{radius_km, water_level, tilt_deg, ocean_share}`. `water_level` is the share of the planet asked to lie under the sea (`--water`), or null for the history's own sea; `ocean_share` is the finished world's actual share of ocean cells. Readers fall back to `{6371, null, 23.4}`.
- `sea_level_m`: how far the bundle's sea stands above the history's own sea level, m (0 unless `--water` or `--sea-level`). All heights in the bundle are measured from the bundle's own sea, so a reader that wants "the sea now" starts at 0, not at `sea_level_m`.
- `radius_km` (top level) equals `planet.radius_km`; `area_km2` sums to 4πR².
- `generator.planet_options` records the flags given (null for those left out), `generator.climate` the climate options (with `tiltDeg` when `--tilt` was given).

## Climate controls (round 6, 8 December 2026)

Optional manifest key `climate`, the climate controls the world was exported with (`exporter/lib/climate-controls.mjs`, `docs/reference/land-side.md` "Climate controls"):

```json
"climate": { "temperature": -0.587, "rainfall": 0.3, "drawn": { "temperature": -0.587, "rainfall": null },
             "greenhouse_wm2": -20.654, "precip_scale": 1.5157, "shape": 1.5 }
```

- `temperature`, `rainfall`: the controls, -1 to 1, as used (a drawn value is written here too).
- `drawn`: the values drawn from the seed (`random`), null for a control given as a number; `drawn` itself is null when neither was drawn.
- `greenhouse_wm2`, `precip_scale`: the Orogen settings they made (also in `generator.climate` as `greenhouseWm2`, `precipScale`).
- `shape`: the Beta(shape, shape) of the random draws.

The exporter writes it on every export from round 6 on (0, 0, null, 0, 1, 1.5 when no control is given; the arrays are then byte for byte as before). A bundle without it reads as the controls at 0 (`Bundle.climate`). `Bundle.check()` tests the keys, the ranges and that `drawn` agrees with the values. The climate states (`temp_states`, `rain_states`, `state_dt`) are run around the chosen climate: `state_dt` 0 is the bundle's own (controlled) climate.

## Climate cases

`climate_cases` lists the temperature offset (C) and rainfall factor applied to the twelve months before food capacity is worked out. The default set is `dT` in -6, -3, 0, +2 crossed with `p_scale` in 0.5, 0.75, 1.0, 1.25 (16 cases). `base_case` is the index of `dT` 0, `p_scale` 1. Soil, rivers and lakes are held at their base values.
