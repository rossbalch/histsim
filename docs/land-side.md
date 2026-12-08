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
```

The options are exporter flags, not `[world.build]` keys: a scenario of such a world says them in a comment (`scenarios/wet.toml`, `tilted.toml`, `large.toml`). 52 s; 26,151 land cells of 120,001; `Bundle.check()` sound. Then copy a scenario (`scenarios/fourth.toml` is `third.toml` with the new bundle and `[landchange] enabled = true`). Existing worlds are not re-exported in place; a re-export goes next to them.

## Checked on 7 December 2026

`scenarios/fourth.toml`, seed 1, 2,000 years: 101 s (0.05 s a year; `poc` with the same switch 200 years in 7 s). Ice ended 3,082 rows against the bundle's 2,986 (192 rows differ), 11 deltas grown, 165 coasts worn, 80 annals records (23 advances, 17 retreats, 20 deltas, 20 coasts). The climate's anomaly is not zero at year 0 (random phases, up to about 2 degrees), so the first steps move the ice away from the bundle's map; the bundle's ice is the state at anomaly 0, not at year 0. Tests: `python -m unittest tests.test_land tests.test_commodities` (17 + 25 tests, about 50 s).
