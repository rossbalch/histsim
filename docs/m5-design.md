# M5 design: depth and use

Done when: **a game session can be prepared from one region's export.** The rules of `m4-design.md` (determinism, one command queue, off means unchanged, nothing placed by hand, plain words, no downloads, no commits) apply here too.

## Part C: the remaining events

| Event | What it does |
|---|---|
| Earthquake | Likely near plate boundaries (bundle fields) and volcanoes. Kills and damages by size and distance; towns may fall |
| Tsunami | From a quake under or beside the sea (or forced). Strikes low coasts the wave can reach over water |
| Flood | On big rivers and low flat land, likelier in wet years. Drowns fields and towns; leaves better soil is optional |
| Sundering | Rare, tectonic or magical: land sinks (becomes sea: nobody can live there, towns drowned, routes and journeys change) or rises (short crossings in the footprint become land) |

- Hazards are rates in `[events.rate]` (names already accepted: `earthquake`, `tsunami`, `flood`, `sundering`). A hazard that the scenario does not name is **off**, so older scenarios give the history they did.
- Each can be forced, joins the event log with causes and effects, is chosen by the director like the others, and is told by the chronicle and the ruin stories.
- Changed land is part of the saved state, never a change to the shared `World` arrays: forks and branches must not see each other's seas. Whatever reads land, edges, coasts or lanes must respect it.
- The outside tools in the plan (Tephra2, GeoClaw, Lexurgy) are optional and are not used.

### As built (constants in `sim/events.py`)

- **Fault field.** Each plate boundary cell weighs by its kind (trench and subducting 1.0, arc side 0.9, transform and collision 0.8, ridge 0.35), spread over the bundle's cells, falling by 1/e over `FAULT_KM` (250 km). Volcanoes add half their activity. Kept on the base world, so every history on a bundle shares it.
- **Earthquake.** Chance per map tile, by fault x area (`QUAKE_RATE`). Shaking falls by 1/e over 35, 70, 130 or 220 km by size. Killing at the epicentre is 0.5 %, 3 %, 10 % or 22 %, more where many live in a town. The year's harvest is cut, fading over about two years. A town may be destroyed (`QUAKE_FALL` x the shaking there). Beside the sea, near a boundary under it, a quake of size 2 or more may raise a wave (`TSUNAMI_FROM_QUAKE`, scaled by the tsunami rate).
- **Tsunami.** By chance on low coasts facing a boundary under the sea, or set off by a quake. It runs over the water (`World.sea_km`) and falls by 1/e over 120 to 1,500 km. Coasts are struck as `exp(-height / 400 m)`. Killing is 2 to 30 % at the source, more in ports. Fields are salted, and a port may be destroyed.
- **Flood.** On rivers of 300 m³/s and more over flat low land (slope, height, the bundle's flood field). Each tile of the map has a keyed wet or dry year (lognormal), and the chance goes as wetness squared. It runs up and down the river (and up tributaries carrying a quarter of its water) and onto the flat land beside it. It drowns 0.2 to 3 %, takes 30 to 75 % of the harvest where full, and may sweep a town away. Floods of size 2 or more leave better soil for three years.
- **Sundering.** By chance on low land near faults, plus magical strain when magic is on (`SUNDER_RATE`, `SUNDER_MAGIC`). It is magical where strain is the larger part. It sinks, or it rises where there is something to raise (`RISE_SHARE`).
  - Sinking: rows within 40 to 220 km sink if `closeness x lowness >= 0.45` and they are joined to the centre over land. 15 to 50 % of the people there die. The rest flee, at the end of the year, to the nearest row left dry by land or short crossings. Where there is no such row, they are lost with the land. Every person is counted as killed or fled.
  - Rising: sea crossings up to 100 to 280 km in its reach become land, and drowned land there comes back.
  - The land round about shakes in either case.
- **Changed land.** `World.changed(drowned, raised)` builds a derived world from the base: no edges or harvest on drowned rows, new coasts, sea hops from the new shore, raised crossings as land edges, lanes and shores redone. It is cached and never alters the base. The engine keeps `land` (drowned rows and raised pairs) in its saved state and keyframes. Every part that reads the land is told the new world (`reland`). Routes over drowned land are dropped, and hinterlands there cleared. Places on sunk land are drowned (kept as drowned ruins, which may rise again). Frames record the land, so the viewer, the story and the region export read the land as it stood in the year shown.
- **Off.** A newer hazard the scenario does not name is off (rate 0), and the older ones still default to 1. With the four off, both worlds give the same 4,000-year digests as before.

## Part D: export a region for a game

From a history at a chosen year, a circle (latitude, longitude, radius in km) on the map produces one zip:

| File | Holds |
|---|---|
| `README.md` | What this region is, in half a page: land, who lives there, who rules, what is tense now |
| `gazetteer.md` | Towns, ruins (with why they fell), rivers, notable land, with names, meanings and positions |
| `realms.md` | Realms touching the region: ruler, faith, strength, quarrels |
| `peoples.md` | Species, languages and faiths there, with a short word list per language and how place names are built |
| `timeline.md` | What happened there, oldest first, grouped by age |
| `names.md` | Fresh personal and place names a game master can use, coined from each local language |
| `rumours.md` | Things locals say, each drawn from a real record: some exact, some muddled. A key for the game master states the truth behind each |
| `map.svg` | The region: coast, rivers, relief, borders, routes, towns, ruins, labels |
| `region.json` | The same facts as data |

- Everything is backed by the simulation: no invented facts, except the marked distortions in rumours.
- Deterministic: the same history, year and circle give the same bytes.
- It only reads the history (names are coined without changing it).
- Past years: use what was recorded for that year; say plainly where only present knowledge exists.
