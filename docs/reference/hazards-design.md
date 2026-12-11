# Hazards: earthquakes, eruptions, great floods, rivers that move, and the sea level

Written 8 December 2026 (round 5, builder B). Code: `histsim/sim/hazards.py` (the part), `histsim/sim/landchange.py` (`sink`, `flee`, deltas past their cell, drowning coasts), `histsim/sim/world.py` (`World.changed`: rivers, built cells, sea level), `histsim/sim/climate.py` (anchoring, climate states). Tests: `tests/test_hazards.py`, `tests/test_land.py` (`Round5`).

## Switches

`[hazards]` (a free table; `hazards.check` validates it when the scenario loads and raises `ScenarioError`):

| key | default | meaning |
|---|---|---|
| `enabled` | false | off: the part does not exist and the history is the old one |
| `rate` | 1.0 | multiplies the chance of every kind (0 to 10) |
| `quakes`, `eruptions`, `floods`, `rivers`, `sea` | true | each kind on or off |
| `sea_per_degree` | 12 | metres the sea moves for each degree of the climate's lagged anomaly (0 to 60) |

New `[landchange]` keys: `spread` (deltas past their own cell) and `drown` (coasts can be lost to the sea), both false by default. New `[climate]` key: `anchor` (anomaly 0 at year 0), false by default. All three are off by default only because the pinned histories (`poc`, `fifth`) were made without them. Turn them on in new scenarios.

## How a year goes

All chance is keyed: `rng.uniform(seed, "hazards.<kind>", year, ids)`. No stream is shared, so a replay or a fork is equal. The only state is the recent log, the counts, the ash still lying and the last sea level told. It is in `state()`/`load()` and in the digest. The land the hazards change (rivers, sea level) is in `sim.land["shape"]`, which the engine keyframes and digests.

- `apply(sim, year, conditions)`, before the peoples step: each kind draws whether it happens this year, where (a weighted pick over the rows) and how big. Its dead go into `conditions.death` (combined with what is there as independent shares), the same channel the events module uses. Ash and water go into `farm_factor` and `wild_factor`. The figure `killed` is the share times the people there before the step.
- `step(sim, year)`, after settlements, trade and the economy: towns in the footprint fall (`Settlements.destroy`, keyed chance by weight) or are struck (`Settlements.strike`, a loss of three times the share killed). A river's move changes the land. Every few years the sea level is reckoned. Records go to the annals (kingdoms on), and fallen towns leave their realms at once (`sim._fell_now`).

## The kinds

| kind | where | size | what it does |
|---|---|---|---|
| `earthquake` | the bundle's plate `boundary` (transform, trench, arc, collision 1.0; ridge 0.3; their neighbours half), plus 0.15 x relief/1500 m | magnitude 6 + Gutenberg-Richter (b = 1): one in ten is 7+, one in a hundred 8+, at most 9.3 | radius 20 km x 3 a magnitude; killed at the epicentre 0.3 % x 4 a magnitude (at most 35 %), falling off as exp(-d/radius) out to 3 radii; a town falls with 2 % x 3 a magnitude (at most 90 %) x weight |
| `eruption` | the bundle's `volcano` activity, squared (above 0.05); without one, relief near trenches, arcs and collisions | VEI 3 + geometric (one in five is 4+), at most 7 | deadly radius 8 km doubled a VEI step; killed at the vent 3 % doubled a step (at most 60 %); towns 10 % doubled; ash over 4 radii takes up to half the harvest, fading over VEI - 2 years |
| `flood` | rows with river flow of at least 2,000 m3/s, under 400 m, slope under 6 m/km, weighted by sqrt(flow) x (1 + flood land) | size -ln(u) (mean 1; one in twenty 3+) | chance x (1 + 5 x the climate's rain anomaly), 0.3 to 3; the row, two rows down, the rows feeding it and the low land beside it (half); killed 0.4 % x size squared (at most 20 %); towns 2 % x size squared; harvest down by up to half |
| `river_moved` | lowland rows (under 250 m, gentle) with at least 3,000 m3/s; also a flood of size 2.5+ at such a row, half the time | the lowest neighbour that is not its bed, not upstream, at most 10 m above the old bed's next row, drains on and makes no loop | `shape["river"]`: the row flows into the new row; its flow leaves the old course below it and joins the new one (`World._redirect`); the edges' river and barge costs are rebuilt (`_reriver`); towns on the three rows of the old course lose 10 %; 0.2 % killed |
| `sea_rose`, `sea_fell` | every 25 years: `sea_per_degree` x the climate's anomaly (less year 0's), lagged with a 300-year memory, to whole metres | the change since last told | `shape["sea_m"]`: `World.changed` drowns and bares (below). People of drowned rows flee and their towns sink (`landchange.sink`); rows the sea gives back get their drowned ruins back. Told when the level moved 4 m since last told, or any row drowned or came back |

**Round 6: one set of eruptions.** With `[hazards]` on, `events.py` no longer draws its own chance eruptions or tsunamis (as it already did not draw quakes and floods); a forced eruption command still runs there. The world cooling of its great eruptions is kept here: an eruption of VEI 5, 6 or 7 cools every row by `COOL_VEI` (0.3, 0.6, 1.8 degrees; x 0.5 at the equator to 1.6 at the poles) for as long as its ash lies (VEI - 2 years, fading), harvests falling as `Events.harvest` reads the bundle's climate cases, gathering by the square root of that. The record carries `cooling_c`. Hazards' quakes raise no tsunamis, so with `[hazards]` on there are none. With `[hazards]` off nothing changes (`tools/baseline_digests.py`: the off digests equal `docs/archive/baseline-digests-round5.json`). Measured on 4,000-year runs of fourth and seventh: events' eruptions were 24 to 35 in 2,500 years beside hazards' 30 to 41; now 0 beside 53 to 70 in 4,000.

Base rates at `rate` 1, a century over the whole world: 3 quakes, 1.5 eruptions, 3 floods (more in wet ages), 0.8 river moves (plus those after floods). That is a handful of notable events a century.

## The sea level (World.changed)

A row's ground is taken as spread normally about its mean height, with half its relief (at least 10 m) as the deviation. Land the bundle's sea leaves dry is the reference, so a rise of h metres leaves the share P(z > h) / P(z > 0) dry. The row's area and capacity are multiplied by it. A row whose dry share (times any wearing of its coast) falls under `DROWN_AT` (10 %) is lost to the sea. This works ring by ring inland, at most 4 rings, from the coast and from land already under the sea.

A falling sea bares shelf: the row's share of sea neighbours times the share of the sea off it (the bundle's `shelf_depth_m`, else the mean depth of its ocean neighbours) above the new level, up to half the row's land again. On `fifth`: +10 m loses about 150,000 km2 and drowns no row, +20 m loses 410,000 km2 and 12 rows, +40 m loses 1.26 million km2 and 178 rows. -20 m gains about 240,000 km2. The level lives in the shape, so a fork, a keyframe and `world_of(frame)` all see it.

## Deltas past their cell and drowning coasts (`[landchange] spread`, `drown`)

A land row cannot be born. Every array of the history is indexed by the bundle's land rows, and a new one would shift them all. So a delta that has filled its own cell grows the area and capacity of the mouth's row beyond the cell. It claims, one at a time, the shallowest sea cell under 200 m beside the mouth or beside cells it already claimed (at most 4; `shape["built"]`, land on the map through `World.risen_cells`, so the water raster and the sea routes see it). Half its growth goes to neighbouring coastal rows on the same shelf while they are not all land.

Growth is 15 km2 a century per 1,000 m3/s (at least the old 3 % of its land), at most 800 km2. So the biggest rivers build a new cell in about a thousand years.

With `drown`, the coasts that wear are those of the world as it stands: land beside land the sea took counts as coast, and its drowned neighbours count as sea for exposure. Low ones (under 25 m) lose 12 % a century in the centuries the draw allows (40 %), others 1.5 % or more. A coast worn to 10 % of its land drowns, through the same `sink`.

## Records and sentences

Kinds `earthquake`, `eruption`, `flood`, `river_moved`, `sea_rose`, `sea_fell`, through `sim.realms.annals.add` with figures:

- every event: `killed`, `rows`, `row`/`lat`/`lon`, `settlements_destroyed`, `struck`, `near` (the nearest town within 300 km);
- by kind: `magnitude`/`radius_km`, `vei`, `size`/`river_m3s`, `to_row`/`from_row`/`rows_changed`/`after_flood`, or `metres`/`change`/`km2`/`risen`/`fled`.

The settlements destroyed and the nearest town are in the record's `settlements`. `DESCRIBE` gives one sentence per kind. `frame()` gives `{"recent": the last 10 events, "counts"}` for the viewer (`frame["part_hazards"]`).

## Limits

- These are separate from the older events module (`sim/events.py`), which has its own quakes, eruptions, floods and waves as story events. With `[hazards]` on, the events module's chance quakes and floods are switched off (its eruptions, with their world cooling, and its waves stay; forced ones still come); with `[disease]` on, its chance plagues are. Off, nothing changes.
- Geography (round 5 fix-up): each kind's chance a century is its base (QUAKE_C, ERUPT_C, FLOOD_C, RIVER_C) times (the world's exposure / a reference) ** 0.75, clipped to 0.05..5. Exposure is the area-weighted sum of the kind's weight over the base world: plate boundaries and relief for quakes (reference 6e6 km2), volcano cells for eruptions (3e6), big low rivers for floods (3e7), rows where a river can move (1,500). The sea's metres per degree are scaled by the world's ice-capable land (warm months under 10 degrees, or ice) over 1.5e7 km2, clipped to 0.2..2.5. Distances use the planet's radius. Factors on the round-5 worlds: quakes 0.54 (seventh) to 1.89 (second2), floods 0.26 (wet) to 3.3 (large), sea 0.2 (tilted) to 2.05 (large).
- Quakes do not move land or rivers, and eruptions do not cool the climate (the climate is a pure function of the year). A great eruption's cold would need the climate to carry state.
- A moved river carries its flow but not the bundle's flood and canal land or capacity. Farming along the new course is still the bundle's. The new course is one hop, and the rest follows the existing river tree.
- The sea level is uniform and needs `[climate]`. Without it the sea never moves. Rows can drown and come back, but a row cannot be born from the sea (deltas grow their row's area instead).
- Killed is an estimate made before the peoples step: the share times the people there. The events module may credit some of these deaths to its own running events in the same rows.
