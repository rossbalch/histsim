# The land side: deposits, wild food, rivers, and slow land change

Written 7 December 2026. Code: `exporter/lib/pipeline.mjs` and `food.mjs` (what is exported), `histsim/bundle.py` (read), `histsim/sim/world.py` (what a land row carries), `histsim/sim/commodities.py` (goods), `histsim/sim/landchange.py` (slow change). Tests: `tests/test_land.py`, `tests/test_commodities.py`. Format: `bundle-format.md`.

## What Orogen could and could not give

Orogen's geology (`orogen/v2/js/geology`) writes, per cell of a 0.25 to 2 degree grid, the richness 0 to 1 of 61 kinds of deposit (`DEPOSITS`) and of 15 metals and fuels (`METALS`, the richest of their sources). `ages.js` reads the same grid through six technological ages (Stone, Copper, Bronze, Iron, Industrial, Fuel) and two more maps, Gems and Building stone. An age has a REACH (surface only; pits and shafts to about 100 m; a kilometre down) and a CUT-OFF per source (an early age wants rich ore: only richness above the cut-off counts). That is the "delving ladder" already built: the same porphyry copper is nothing to the Copper Age, a little to the Bronze Age, a mine to the Industrial. The first exporter wrote only the `METALS` rows, the deep reading.

| Wanted | Orogen has | Exported as |
|---|---|---|
| gems beyond diamonds | yes: ten kinds (Gems age) | `gem` (G,N) |
| building stone by rock | yes: limestone, sandstone, granite and gneiss, basalt and tuff, marble, slate, clay | `stone` (S,N) |
| deposit grade | yes: richness 0 to 1, graded poor 0.15, moderate 0.4, rich 0.7 | `resource` (already), and in every array above |
| deposit size | grade and extent: `geology/districts.js` groups a deposit's ground into districts (grade × km²), no tonnes | `deposit_size` (L) since round 5: the biggest district reaching the row, log scale 0 to 1; bundles without it: grade times the cell's land area |
| ore at its reach (surface / shaft / deep) | yes, through the ages' cut-offs | `resource_reach` (Q,N): flint, obsidian, agate, salt, bitumen, copper, gold and silver at the surface, copper, tin, gold, lead-silver in shafts, Iron Age iron, outcrop coal, peat. `resource` is the deep reading |
| geological age of the host rock | no age map in the finish (checked again in round 5: still none); the history's frame has cover age, last orogeny and crust formation time | `rock_age_myr`: a reading of that record (cover age under sediment, else since the last orogeny, else since the crust formed). Rough: pre-history crust reads old by its start age |
| burial | sediment cover and exhumation in the frame | `cover_km`, `exhum_km` |
| wild food apart from capacity | `gatherAt` computes it per finished cell (plants and game; fish) | `wild_food`, `fish_food` (L), people per km2 of the cell |
| river ends told apart, coast flags | the exporter already worked out sea mouths | `river_end` (1 sea mouth, 2 lake or inland sink), `coast` (1 open sea, 2 lake) |
| glacier cover | Koppen EF per finished cell | `ice_share`; the simulator's `world.ice` is still "mode class is EF" |
| forest cover | the `Wood` strength in `resource` | no new array |
| exact tonnage, exact rock ages, river navigability | no | navigability stays derived in `world.py` (`NAV_Q`, `NAV_SLOPE`) |

The exporter change adds 0.4 s to a 480,000-cell export (the whole export of `worlds/fourth`, 120,000 bundle cells, took 52 s; food capacity is 15 s of it).

## What the simulator does with them (all optional)

`World` (`sim/world.py`) carries `wild_food`, `fish_food` (people per km2, gatherers alone), `river_end`, `cell_km2`, `relief_m`, `rock`, and `rock_age_myr`, `cover_km`, `exhum_km` (None where the bundle has no such array). Where `wild_food` is missing (`wild_source == "proxy"`), they are Orogen's own constants (`living.js GATHER`) applied to the bundle's months: 0.3 people per km2 over a growing season of 0.5 to 9 months by rain, 0.08 by pasture; fish 2.5 on a rich shelf at about a third of its best near an open coast, 0.5 of fresh water by flood or canal water, both over 1 to 4 warm months. `river_end` falls back to "a river with no downstream cell: a sea mouth if the cell is coast, else inland".

`commodities.fields()` turns the stone, gem and reach arrays into rows of `f["resource"]` named `Stone: ...`, `Gem: ...`, `Reach: ...`, so a good reads them with an `ore` need like any deposit. Where the bundle lacks them, `_proxy` builds the same rows from the rock, height and slope (the rules the older goods had): a proxy row holds 0.3 times how well the old rule was met, so an `ore` level of 0.2 means what the rule meant. `f["land_side"]` says which ("bundle" or "proxy"). `depth_class(f)` gives 0 bare, 1 under shallow cover (under 400 m), 2 deep, from `cover_km` or, without it, the height.

Goods and technology:

| good | needs | technology |
|---|---|---|
| `peat`, `firewood` (existing) | Orogen's Peat, Wood | none (foraging) |
| `outcrop_coal` (new) | `Reach: Coal (outcrop)` | none: coal bared by erosion, picked from the bank |
| `bitumen` (new) | `Reach: Bitumen` | none: tar seeps, pitch for hulls and mortar |
| `coal` (existing) | `Coal` (the deep reading) | `deep-mining` (new, age 4, rests on `delving` and `engineering`); it was `delving` |
| `oil` (existing) | `Oil and gas` | `drilling` (age 5, existing) |
| `granite`, `sandstone`, `limestone`, `basalt` (new, Dressed stone) | `Stone: ...` | `quarrying` |
| `marble`, `slate`, `lime`, `clay`, `jade`, `gemstone` (existing) | now read `Stone: ...` / `Gem: ...` rows | as before (`quarrying`, `lime-burning`, `pottery`; `gemstone` stays `delving`) |
| `emerald`, `opal`, `turquoise`, `amethyst`, `garnet` (new gems) | `Gem: ...` | `quarrying` |

`industry.py` gains `outcrop_coal` in `FUELS` and three recipes: `cutstone` (masonry: any dressed stone or marble), `fortwork` (fortification: cut stone and lime), `roofslate` (quarrying). Existing goods keep their ids, so nothing referring to them breaks; `coal` is later than it was, and the early fuels are peat, wood, charcoal and outcrop coal.

Rarity: on the proxies (all of `poc`, `second`, `third`) every new good is inside its band. On `worlds/fourth` (Orogen's own maps) opal, turquoise and emerald come out at 0.2 % to 0.07 % of land, so rarer than "rare"; they are as rare as Orogen draws them, and only the test worlds are held to the bands.

Rarity on real data (round 5): share of land rows at Orogen's poor grade or better (`commodities.share`), on the four worlds with Orogen's own maps:

| good | label | fourth | fifth | sixth | seventh | band |
|---|---|---|---|---|---|---|
| emerald | precious | 0.07 % | 0.05 % | 0.03 % | 0.10 % | under 1 %: right |
| opal | rare | 0.19 % | 1.04 % | 0.39 % | 0.56 % | 1 to 4 %: too rare, reads as precious |
| turquoise | rare | 0.09 % | 0.00 % | 0.14 % | 0.02 % | too rare, reads as precious |
| amethyst | uncommon | 1.8 % | 0.44 % | 1.1 % | 0.24 % | 4 to 15 %: reads as rare |
| gemstone (ruby, sapphire) | rare | 1.2 % | 0.46 % | 0.55 % | 0.55 % | low edge of rare |
| jade | rare | 1.0 % | 0.29 % | 2.6 % | 0.45 % | low edge of rare |
| granite | uncommon | 27 % | 22 % | 22 % | 28 % | reads as common |
| slate | uncommon | 19 % | 14 % | 14 % | 20 % | upper edge of uncommon |
| garnet, marble, clay, limestone, sandstone | as labelled | | | | | inside |

The exporter's thresholds are not at fault: a gem row is Orogen's Gems-age map, the richest deposit-grid cell reaching the bundle cell, graded by Orogen's own poor / moderate / rich. Inflating them to fit the labels would misstate Orogen's geology, so the labels are what should move: opal and turquoise to `precious`, amethyst to `rare`. `commodities.py` is builder C's; the change, with proxies tightened so that `tests/test_commodities.py`'s bands still hold on `poc` and `second` (checked by monkeypatching `_proxy`: opal 0.79 % / 0.37 %, turquoise 0.34 % / 0.56 %, amethyst 3.2 % / 4.0 % on poc / second; precious mean value 4.7 above rare's 3.6), is in the round-5 report. Granite stays `uncommon` (its proxy on `poc`, 13 %, would fail `common`).

## Slow land change (`[landchange]`)

Switched on in the scenario (`scenarios/fourth.toml`); off, nothing runs and the history is the old one (a test compares digests). Keys: `enabled`, `every` (years between steps, 10 to 200, default 50), `rate` (delta growth and coast wearing), and `glaciers`, `deltas`, `coasts` (each true by default).

State: `Simulation.land["shape"] = {"ice": [rows whose ice differs from the bundle's], "delta": [[row, ratio]], "coast": [[row, ratio]]}`, present only once something has changed. It is packed with the keyframes, read by `world_of(frame)`, in every frame's `land`, and in the digest, so a fork replays equal. The changed world is `base.changed(drowned, raised, shape)` (the same derived-world mechanism the sunderings use, cached and shared); every part's `reland` picks up the new `ice`, `capacity`, `river_q`, `area_km2` and edge costs. The change is a pure function of the year, the seed, the bundle and that state.

- Glaciers (every `every` years). The climate's anomaly (`Climate.anomaly`, not edited) is smoothed with a 120-year memory and doubled (a snow line moves more than the air). A row's margin is how many degrees its warmest month is above freezing less its highest ground (half a standard deviation of relief at the lapse rate); ice comes when the smoothed anomaly is colder than that margin, goes when warmer than the margin of a row that has it, one ring a time (ice needs snow, 150 mm, and ice or ground over 1,500 m beside it; it goes from an edge). No anomaly, no change. Needs `[climate]` on to move; without it the glacier step is idle. Ice rows lose their capacity and river; a row freed gets 0.02 people per km2 and a little wild food at once. Records `glacier_advance` and `glacier_retreat` (rows, km2, where, the smoothed anomaly) when at least 3 rows moved.
- Deltas (every second step, 100 years). A sea mouth (`river_end == 1`) of at least 5,000 m3/s whose cell is not yet 97 % land and has shallow sea (above 200 m deep) beside it gains 3 % of its first dry land a century (up to 1.4 times that for the biggest rivers), to at most 1.6 times its first land. The row feeds in proportion. On `poc` that is 7 rivers; on `fourth` 11. Record `delta_grown`. The limit: land rows are the bundle's, so a delta fills its own cell; it cannot reach the next cell out to sea.
- Coasts (the same step). Exposed (half the neighbours sea), low (under 60 m), soft-rock (young sediment, sandstone, mudstone, salt, limestone) coasts that are not deltas lose 1.5 % of their first dry land in a century in the centuries a draw of the seed allows (40 %), never below 75 %. They are not drowned. Record `coast_lost`.

Chronicle: `landchange.text(record)` returns the sentence; `chronicle.py` calls it for any kind in `LANDCHANGE_KINDS` (one branch, one import).

## What is still proxied

Without the bundle arrays (`poc`, `second`, `third`): gems, building stone and ore reach from rock, height and slope; wild food and fish from Orogen's constants on the months; river ends from the river tree and coast. Always: deposit size (grade times land area), rock age (a reading of the history's record), and the effect of new ice on people (they are not moved; capacity falls and the usual hunger and migration follow).

## Planet options (round 5, 8 December 2026)

What Orogen could take before: the axial tilt only (`climate/climate.js climateStages({ tiltDeg })`, read by the insolation, the temperature and the rain; the pages never set it). Sea level existed only as a view setting (`phase8a-terrain.js` `seaLevelKm`, used to paint), and the radius is a constant, 6371 km, in about 190 places.

What was changed in Orogen (`orogen/v2/js/finish/finish.js`, `finish-hydro.js`; nothing else, and nothing when the options are left out):

- `finishPlanet({ ..., planet: { waterShare, seaLevelKm, radiusKm } })`.
- Water: after the surface is drawn and roughened, the sea level is set against that surface's own hypsometry (`waterShare`: the height below which that share of the equal-area cells lies) or by `seaLevelKm`, and every height (and the flood basalts' base) is taken from the new sea. The climate, the carving, the sea's mask, the lakes and the rivers then all see more or less sea. The finished ocean share lands within about 1 % of the share asked.
- Radius: the finish's cell area (`cellKm2`: basins, dissection, sediment, ice) and the hydrology's areas and distances (discharge from basin area, gorge and sea-cut lengths, river steps) follow `radiusKm`. The map itself is drawn on the unit sphere as on Earth and scaled: plates, ranges and the carving's lateral scales grow with the planet, and there is no gravity or rotation change. The exporter's cell areas, edge lengths and distances follow the radius too (`lib/geom.mjs setRadiusKm`).
- Tilt: passed to the climate as `climateOptions.tiltDeg` (no Orogen change needed).

How it was checked (`exporter/test-planet.mjs`, `node test-planet.mjs`, about 2 minutes; seed 4242, 10,000 bundle cells):

| check | result |
|---|---|
| no options: all 50 arrays byte-equal to the export made before the change (SHA-256) | equal |
| `--water 0.8` | land 29.3 % → 19.4 % of the planet, sea 80.6 %; `sea_level_m` 242 |
| `--radius 9556` (1.5 × Earth) | area × 2.250, land share 29.37 % against 29.33 %, largest river 192,000 → 460,000 m3/s |
| `--tilt 40` | land seasonal range 14.1 → 26.7 °C; land with a hard winter (coldest month below -3 °C) 18 % → 39 %, its mean latitude 61° → 49°; land with a tropical summer (warmest month over 22 °C) 73 % → 81 % |

With more tilt Koppen's E and A classes shrink (polar summers grow warm, tropical winters cool): that is the physical answer, not a fault, and the test does not ask for wider Koppen classes.

`tests/test_planet.py` checks that old bundles read as Earth (`Bundle.planet`, `Bundle.sea_level_m`) and that the new arrays are read and checked in their shapes.

## Round-5 worlds (8 December 2026)

Exported with every array (climate states, deposit size, shelf depth, planet). Export times on a machine shared with five other builders; run = 200 years of the scenario (land change, hazards, disease, climate on), seed 1, against `fifth` 41 to 55 s at the same time.

| world | from | options | land rows / cells | land share | export | 200-year run |
|---|---|---|---|---|---|---|
| `poc2` | `poc` (12345, 30 %, 300 Myr) | none | 46,669 / 160,001 | 29.2 % | 204 s | 62 s |
| `second2` | `second` (799224, 38 %, 250 Myr) | none | 14,865 / 40,001 | 37.2 % | 203 s | 6 s |
| `third2` | `third` (424242, 45 %, 300 Myr) | none | 70,341 / 160,001 | 44.0 % | 357 s | 61 s |
| `wet` | `fifth` (31415, 35 %, 120 Myr) | `--water 0.8` (sea +284 m) | 23,818 / 120,001 | 19.8 % (fifth 34.1 %) | 226 s | 9 s |
| `tilted` | `fifth` | `--tilt 40` | 41,320 / 120,001 | 34.4 % | 243 s | 38 s |
| `large` | `fifth` | `--radius 9556` | 54,536 / 160,001 | 34.1 % | 211 s | 125 s (fifth 55 s back to back: 2.3 x) |

`large` at 200,000 cells ran 2.4 x `fifth`; at 160,000 cells 2.3 x. The run's cost follows the planet's area (its people and towns) more than its cells, so fewer cells would buy little; 160,000 keeps each cell at 1.7 times `fifth`'s area. `poc2`, `second2` and `third2` have exactly the land rows of `poc`, `second` and `third`. Scenarios: `scenarios/poc2.toml`, `second2.toml`, `third2.toml`, `wet.toml`, `tilted.toml`, `large.toml`.

## Climate controls (round 6, 8 December 2026)

Two dials, each -1 to +1, that set Orogen's own climate settings (`exporter/lib/climate-controls.mjs`, one module used by the exporter's flags and, through `python -m histsim export`, the scenario keys):

- **temperature**: -1 almost all ice and polar desert, 0 today's worlds, +1 a hot planet with little or no ice. Sets `greenhouseWm2` (`climate/temperature.js`: the planet's heat to space lowered by that many W/m², the pages' Greenhouse slider).
- **rainfall**: -1 nearly all desert on land, 0 today's worlds, +1 very wet. Sets `precipScale` (`climate/rain.js`: the water cycle's evaporation scaled, the pages' Precipitation slider).
- The two are separate: warm and dry make a desert world, warm alone stays green.
- **random**, on each control apart: a symmetric Beta(a, a) on -1..1, a = 1.5 by default (`--climate-shape`, `climate_shape`), drawn from the world seed and the control's name, so one seed always gives one climate. A value given is never redrawn. Beta(1.5, 1.5) has the sd of a normal curve of sd 0.5 but a flatter top: 28.5 % of draws beyond |0.6| against the normal's 23.0 %. (Beyond |0.8| the bounded Beta has 10.4 %, the normal 11.0 %, so "more extremes" holds for the outer bands, not the very ends.)

The mapping (monotone, piecewise linear through these knots; rainfall interpolated in log space; 0 is exactly Orogen's 0 W/m² and 1×, so a 0/0 export is byte for byte today's):

| control | -1 | -0.75 | -0.5 | -0.25 | 0 | 0.5 | 1 |
|---|---|---|---|---|---|---|---|
| temperature → greenhouse, W/m² | -31 | -27.5 | -17 | -7 | 0 | 15 | 45 |
| rainfall → precipitation scale | 0.025 | 0.07 | 0.35 | | 1 | 2 | 4 |

No Orogen change was needed: the core takes any forcing and any scale (only the pages' sliders stop at ±30 W/m² and 0.5–1.5×), and the exporter hands the settings straight to `finishPlanet`'s `climateOptions`. The climate states (`temp_states`) are run around the chosen climate (the forcing changes are added to the chosen one).

Calibration (`exporter/calibrate-climate.mjs`, small exports: seed 4242, 30 % continents, 100 Myr, 10,000 bundle cells; shares of land area by the cell's Koppen class; "polar" = EF + ET, "desert" = BWh + BWk, "forest" = Af + Am + C + D, the Koppen forest climates; savanna Aw apart). Orogen's raw settings:

| greenhouse W/m² | ice EF | tundra ET | cold desert | hot desert | steppe | forest |
|---|---|---|---|---|---|---|
| -35 and below | 100 % | 0 | 0 | 0 | 0 | 0 (a snowball: the ice runs away) |
| -32 | 98 % | 0 | 1.5 % | 0 | 0.3 % | 0 |
| -31 | 83 % | 8 % | 6 % | 0 | 3 % | 0 |
| -30 | 54 % | 18 % | 16 % | 0 | 12 % | 0 |
| -28 | 30 % | 20 % | 31 % | 0 | 19 % | 0.3 % |
| -20 | 16 % | 8 % | 32 % | 0.4 % | 30 % | 13 % |
| -10 | 10 % | 6 % | 13 % | 10 % | 27 % | 21 % |
| 0 | 2.5 % | 4 % | 2 % | 17 % | 22 % | 31 % |
| +10 | 0.1 % | 2 % | 0.3 % | 16 % | 21 % | 38 % |
| +20 | 0 | 0.6 % | 0 | 16 % | 20 % | 42 % |
| +40 | 0 | 0 | 0 | 12.5 % | 18 % | 48 % (wet tropics 29 %) |
| +80 | 0 | 0 | 0 | 8 % | 23 % | 57 % (wet tropics 55 %) |

| precipitation scale (at 0 W/m²) | 0.05 | 0.1 | 0.2 | 0.4 | 0.7 | 1 | 1.5 | 2 | 3 | 4 |
|---|---|---|---|---|---|---|---|---|---|---|
| desert | 90 % | 85 % | 76 % | 48 % | 28 % | 19 % | 9 % | 4 % | 0.4 % | 0.1 % |
| forest | 3 % | 5 % | 8 % | 13 % | 21 % | 31 % | 44 % | 54 % | 68 % | 76 % |

At +30 W/m², scale 0.05 gives 94 % desert, 0.1 gives 82 %.

The controls through the mapping (seed 4242; then a second world, seed 31415, 35 %, 120 Myr, in brackets):

| temperature, rainfall | ice EF | polar EF+ET | cold desert | hot desert | desert | steppe | forest |
|---|---|---|---|---|---|---|---|
| -1, 0 | 83 % [90 %] | 91 % [99 %] | 6 % [0.5 %] | 0 | 6 % | 3 % | 0 |
| -0.85, 0 (`frost`) | 38 % [43 %] | 57 % [85 %] | 28 % [5 %] | 0 | 28 % | 16 % | 0 |
| -0.5, 0 | 14 % [19 %] | 22 % [29 %] | 26 % [13 %] | 3 % | 28 % | 31 % | 19 % [34 %] |
| -0.4, +0.3 (`boreal`) | 11 % | 19 % | 9 % | 2 % | 11 % | 24 % | 35 % |
| 0, 0 | 2.5 % [2 %] | 7 % [8 %] | 2 % | 17 % | 19 % [8 %] | 22 % | 31 % [49 %] |
| +0.5, 0 | 0 | 1.2 % | 0.1 % | 16 % | 16 % | 20 % | 40 % |
| +1, 0 | 0 [0] | 0 [0] | 0 | 12 % | 12 % [4 %] | 18 % | 51 % [57 %] |
| 0, -1 | 2 % | 4 % | 33 % [47 %] | 59 % [40 %] | 92.5 % [87 %] | 1 % | 2 % |
| 0, -0.75 | 2 % | 5 % | 28 % | 60 % | 88 % | 3 % | 4 % |
| 0, -0.5 | 2 % | 6 % | 11 % | 44 % | 55 % | 24 % | 12 % |
| 0, +0.5 | 2.5 % | 7 % | 0.3 % | 4 % | 4 % | 14 % | 54 % |
| 0, +1 | 2.5 % | 7 % | 0.1 % | 0 | 0.1 % | 5 % | 76 % |
| +0.5, -1 | 0 | 0.7 % | 16 % | 79 % | 95 % | 2 % | 3 % |
| +1, -1 | 0 | 0 | 5 % | 94 % | 99 % | 1 % | 0 |
| +0.8, +0.6 (`hothouse`) | 0 | 0.1 % | 0 | 1.3 % [0.2 %] | 1.3 % | 10 % | 72 % [84 %] (wet tropics 49 % [46 %]) |
| +0.8, -0.85 (`dune`) | 0 | 0 | 6 % [13 %] | 88 % [79 %] | 94.5 % [92 %] | 5 % [5 %] | 1 % [2 %] |

So: -1 leaves 91 to 99 % of the land ice or tundra (97 to 99 % with the cold desert, which is polar desert there), and stops just short of the snowball (about -32.5 W/m² on these worlds; beyond it every land cell is ice and no one can live); +1 has no ice; rainfall -1 leaves 87 to 99 % of the land desert at 0 to +1 and +1 leaves almost none. The dry knots were first set at 0.06 (-1) and 0.35 (-0.5): that gave 81 % desert for `dune`'s values on seed 4242 but only 65 to 69 % on `dune`'s own world (seed 60604, small and full exports alike: a wetter world, not the resolution), so they were moved to 0.025 and 0.07 (-0.75); on seed 60604 at +33 W/m² the scale 0.04 gives 88 % desert, 0.07 gives 76 %, 0.10 gives 65 %. The cold end is steep: between -0.75 and -1 the ice share rises fast, and another world may reach the snowball a little sooner or later. A cold world is also a dry one (cold air holds less water), so its unfrozen land is cold desert and steppe more than taiga unless rainfall is raised.

Usage: `--temperature <-1..1|random> --rainfall <-1..1|random> [--climate-shape 1.5]` on `export-world.mjs`, or `temperature`, `rainfall` (a number or `"random"`) and `climate_shape` under `[world.build]` (passed on by `python -m histsim export`). `--greenhouse-wm2` and `--precip-scale` set Orogen's raw values instead (for calibration). The manifest records `climate` (bundle-format.md); `Bundle.climate` reads it (the controls at 0 for older bundles). Test: `node test-climate.mjs` (about 70 s): no flags and 0/0 byte-equal to the export before (all 50 arrays), colder more ice, warmer less, drier more desert, wetter less, the climate states centred on the chosen climate, random repeatable and recorded, 4,000 draws against Beta(1.5, 1.5). `tests/test_climate_meta.py` checks the manifest and the scenario keys.

### The climate worlds (round 6)

New seeds, otherwise `fifth`'s build (35 % continents, 120 Myr, 20,000 / 480,000 / 120,000 cells) and every array; scenarios `scenarios/frost.toml`, `boreal.toml`, `hothouse.toml`, `dune.toml`, `randomA.toml`, `randomB.toml` (copies of `fifth.toml` with `temperature` and `rainfall` under `[world.build]`, and `seventh.toml`'s `[climate] anchor`, `[landchange] spread` and `drown`; hazards and disease on). Export two at a time, about 2 to 2.5 minutes each. Shares of land area by Koppen class; capacity: `histsim check`, millions by rain alone; people: seed 1 after 300 years (`seventh` on the same code: 688,000 in 25 s).

| world | seed | temperature, rainfall | W/m², scale | ice EF | tundra ET | desert BW | steppe BS | A (wet; savanna) | C | D | capacity | people at 300 y | 300-year run |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `frost` | 60601 | -0.85, 0 | -28.9, 1 | 61.0 % | 32.6 % | 2.4 % | 3.9 % | 0 | 0 | 0 | 109 | 314,000 | 28 s |
| `boreal` | 60602 | -0.4, +0.3 | -13, 1.52 | 19.9 % | 8.0 % | 3.6 % | 14.6 % | 2.1 %; 12.0 % | 13.5 % | 26.3 % | 2,344 | 673,000 | 30 s |
| `hothouse` | 60603 | +0.8, +0.6 | 33, 2.30 | 0 | 0.2 % | 2.8 % | 6.5 % | 42.6 %; 14.2 % | 25.4 % | 8.3 % | 3,799 | 564,000 | 19 s |
| `dune` | 60604 | +0.8, -0.85 | 33, 0.046 | 0 | 0.1 % | 89.6 % | 7.7 % | 0; 0.1 % | 0.2 % | 2.2 % | 189 | 385,000 | 18 s |
| `randomA` | 60605 | drawn +0.847, -0.174 | 35.8, 0.69 | 0 | 0.1 % | 8.1 % | 19.6 % | 10.0 %; 17.5 % | 33.1 % | 11.6 % | 3,561 | 729,000 | 18 s |
| `randomB` | 60606 | drawn +0.514, -0.684 | 15.8, 0.107 | 0.7 % | 1.8 % | 72.3 % | 11.5 % | 0; 0.3 % | 0.3 % | 13.2 % | 306 | 136,000 | 18 s |

`fifth` for comparison: capacity 3,432. All six pass `Bundle.check()`. 300 years is early growth from the founders, so people at 300 years follow the capacity only loosely (`frost` feeds a thirtieth of `boreal` and has half its people); the ensemble's longer runs are the measure. `dune` and `randomB` were exported again after the dry end of the mapping was moved (their first exports were at scales 0.10 and 0.18; `dune` then had 69 % desert).

## How to export

```
cd exporter
node --max-old-space-size=14000 export-world.mjs --out ../worlds/<name> --seed <n> --continents 0.22 --time 200 \
     --history-cells 20000 --detail-cells 480000 --sim-cells 120000
```

`worlds/fourth` was made so (seed 777001, 22 % continental crust, the 200 Myr moment).

Planet options (each left out: Earth's and the history's own sea, and the export is as before):

```
node --max-old-space-size=14000 export-world.mjs --out ../worlds/wet --seed 31415 --continents 0.35 --time 120      --history-cells 20000 --detail-cells 480000 --sim-cells 120000 --water 0.8      # 80 % of the planet under the sea
     ... --sea-level 300      # or: the sea raised 300 m (negative: lowered)
     ... --radius 9556        # 1.5 x Earth's radius, km
     ... --tilt 40            # axial tilt, degrees
     ... --no-climate-states  # skip the climate states (saves about 25 s)
     ... --temperature -0.85 --rainfall 0     # the climate controls, -1..1 or random (see "Climate controls")
```

The options are exporter flags, not `[world.build]` keys: a scenario of such a world says them in a comment (`scenarios/wet.toml`, `tilted.toml`, `large.toml`). 52 s; 26,151 land cells of 120,001; `Bundle.check()` sound. Then copy a scenario (`scenarios/fourth.toml` is `third.toml` with the new bundle and `[landchange] enabled = true`). Existing worlds are not re-exported in place; a re-export goes next to them.

## Checked on 7 December 2026

`scenarios/fourth.toml`, seed 1, 2,000 years: 101 s (0.05 s a year; `poc` with the same switch 200 years in 7 s). Ice ended 3,082 rows against the bundle's 2,986 (192 rows differ), 11 deltas grown, 165 coasts worn, 80 annals records (23 advances, 17 retreats, 20 deltas, 20 coasts). The climate's anomaly is not zero at year 0 (random phases, up to about 2 degrees), so the first steps move the ice away from the bundle's map; the bundle's ice is the state at anomaly 0, not at year 0. Tests: `python -m unittest tests.test_land tests.test_commodities` (17 + 25 tests, about 50 s).
