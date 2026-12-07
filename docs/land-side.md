# The land side: deposits, wild food, rivers, and slow land change

Written 7 December 2026. Code: `exporter/lib/pipeline.mjs` and `food.mjs` (what is exported), `histsim/bundle.py` (read), `histsim/sim/world.py` (what a land row carries), `histsim/sim/commodities.py` (goods), `histsim/sim/landchange.py` (slow change). Tests: `tests/test_land.py`, `tests/test_commodities.py`. Format: `bundle-format.md`.

## What Orogen could and could not give

Orogen's geology (`orogen/v2/js/geology`) writes, per cell of a 0.25 to 2 degree grid, the richness 0 to 1 of 61 kinds of deposit (`DEPOSITS`) and of 15 metals and fuels (`METALS`, the richest of their sources). `ages.js` reads the same grid through six technological ages (Stone, Copper, Bronze, Iron, Industrial, Fuel) and two more maps, Gems and Building stone. An age has a REACH (surface only; pits and shafts to about 100 m; a kilometre down) and a CUT-OFF per source (an early age wants rich ore: only richness above the cut-off counts). That is the "delving ladder" already built: the same porphyry copper is nothing to the Copper Age, a little to the Bronze Age, a mine to the Industrial. The first exporter wrote only the `METALS` rows, the deep reading.

| Wanted | Orogen has | Exported as |
|---|---|---|
| gems beyond diamonds | yes: ten kinds (Gems age) | `gem` (G,N) |
| building stone by rock | yes: limestone, sandstone, granite and gneiss, basalt and tuff, marble, slate, clay | `stone` (S,N) |
| deposit grade | yes: richness 0 to 1, graded poor 0.15, moderate 0.4, rich 0.7 | `resource` (already), and in every array above |
| deposit size | no (grade and a district's share of ground only) | proxy: grade times the cell's land area |
| ore at its reach (surface / shaft / deep) | yes, through the ages' cut-offs | `resource_reach` (Q,N): flint, obsidian, agate, salt, bitumen, copper, gold and silver at the surface, copper, tin, gold, lead-silver in shafts, Iron Age iron, outcrop coal, peat. `resource` is the deep reading |
| geological age of the host rock | no age map in the finish; the history's frame has cover age, last orogeny and crust formation time | `rock_age_myr`: a reading of that record (cover age under sediment, else since the last orogeny, else since the crust formed). Rough: pre-history crust reads old by its start age |
| burial | sediment cover and exhumation in the frame | `cover_km`, `exhum_km` |
| wild food apart from capacity | `gatherAt` computes it per finished cell (plants and game; fish) | `wild_food`, `fish_food` (L), people per km2 of the cell |
| river ends told apart, coast flags | the exporter already worked out sea mouths | `river_end` (1 sea mouth, 2 lake or inland sink), `coast` (1 open sea, 2 lake) |
| glacier cover | Koppen EF per finished cell | `ice_share`; the simulator's `world.ice` is still "mode class is EF" |
| forest cover | the `Wood` strength in `resource` | no new array |
| tonnage, exact rock ages, river navigability | no | navigability stays derived in `world.py` (`NAV_Q`, `NAV_SLOPE`) |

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

## Slow land change (`[landchange]`)

Switched on in the scenario (`scenarios/fourth.toml`); off, nothing runs and the history is the old one (a test compares digests). Keys: `enabled`, `every` (years between steps, 10 to 200, default 50), `rate` (delta growth and coast wearing), and `glaciers`, `deltas`, `coasts` (each true by default).

State: `Simulation.land["shape"] = {"ice": [rows whose ice differs from the bundle's], "delta": [[row, ratio]], "coast": [[row, ratio]]}`, present only once something has changed. It is packed with the keyframes, read by `world_of(frame)`, in every frame's `land`, and in the digest, so a fork replays equal. The changed world is `base.changed(drowned, raised, shape)` (the same derived-world mechanism the sunderings use, cached and shared); every part's `reland` picks up the new `ice`, `capacity`, `river_q`, `area_km2` and edge costs. The change is a pure function of the year, the seed, the bundle and that state.

- Glaciers (every `every` years). The climate's anomaly (`Climate.anomaly`, not edited) is smoothed with a 120-year memory and doubled (a snow line moves more than the air). A row's margin is how many degrees its warmest month is above freezing less its highest ground (half a standard deviation of relief at the lapse rate); ice comes when the smoothed anomaly is colder than that margin, goes when warmer than the margin of a row that has it, one ring a time (ice needs snow, 150 mm, and ice or ground over 1,500 m beside it; it goes from an edge). No anomaly, no change. Needs `[climate]` on to move; without it the glacier step is idle. Ice rows lose their capacity and river; a row freed gets 0.02 people per km2 and a little wild food at once. Records `glacier_advance` and `glacier_retreat` (rows, km2, where, the smoothed anomaly) when at least 3 rows moved.
- Deltas (every second step, 100 years). A sea mouth (`river_end == 1`) of at least 5,000 m3/s whose cell is not yet 97 % land and has shallow sea (above 200 m deep) beside it gains 3 % of its first dry land a century (up to 1.4 times that for the biggest rivers), to at most 1.6 times its first land. The row feeds in proportion. On `poc` that is 7 rivers; on `fourth` 11. Record `delta_grown`. The limit: land rows are the bundle's, so a delta fills its own cell; it cannot reach the next cell out to sea.
- Coasts (the same step). Exposed (half the neighbours sea), low (under 60 m), soft-rock (young sediment, sandstone, mudstone, salt, limestone) coasts that are not deltas lose 1.5 % of their first dry land in a century in the centuries a draw of the seed allows (40 %), never below 75 %. They are not drowned. Record `coast_lost`.

Chronicle: `landchange.text(record)` returns the sentence; `chronicle.py` calls it for any kind in `LANDCHANGE_KINDS` (one branch, one import).

## What is still proxied

Without the bundle arrays (`poc`, `second`, `third`): gems, building stone and ore reach from rock, height and slope; wild food and fish from Orogen's constants on the months; river ends from the river tree and coast. Always: deposit size (grade times land area), rock age (a reading of the history's record), and the effect of new ice on people (they are not moved; capacity falls and the usual hunger and migration follow).

## How to export

```
cd exporter
node --max-old-space-size=14000 export-world.mjs --out ../worlds/<name> --seed <n> --continents 0.22 --time 200 \
     --history-cells 20000 --detail-cells 480000 --sim-cells 120000
```

`worlds/fourth` was made so (seed 777001, 22 % continental crust, the 200 Myr moment; the exporter takes seed, continental share, moment and the three cell counts; planet radius, water level and axial tilt are Orogen defaults and not options). 52 s; 26,151 land cells of 120,001; `Bundle.check()` sound. Then copy a scenario (`scenarios/fourth.toml` is `third.toml` with the new bundle and `[landchange] enabled = true`). Existing worlds are not re-exported in place; a re-export goes next to them.

## Checked on 7 December 2026

`scenarios/fourth.toml`, seed 1, 2,000 years: 101 s (0.05 s a year; `poc` with the same switch 200 years in 7 s). Ice ended 3,082 rows against the bundle's 2,986 (192 rows differ), 11 deltas grown, 165 coasts worn, 80 annals records (23 advances, 17 retreats, 20 deltas, 20 coasts). The climate's anomaly is not zero at year 0 (random phases, up to about 2 degrees), so the first steps move the ice away from the bundle's map; the bundle's ice is the state at anomaly 0, not at year 0. Tests: `python -m unittest tests.test_land tests.test_commodities` (17 + 25 tests, about 50 s).
