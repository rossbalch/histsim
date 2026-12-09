# Porting a World Orogen world map into civilisation simulators and games

Research date: 2026-12-04. Local sources are the clone at the Orogen clone (`..\orogen`) (read only; nothing was run or modified). External repository facts were read through the GitHub API on the default branch, so they reflect the code on that date. "Search snippet only" marks claims taken from a search summary and not confirmed on the page itself.

## Q1. What exactly can World Orogen export?

### Takeaway
Orogen exports a rich, documented set: PNG rasters up to 16,384 x 8,192 (equirectangular or nine other projections), with data variants for elevation (16-bit), Koppen id (8-bit), climate variables, rock ids, resource richness masks, farmland, staple, lifestyle and people per km², plus district points as GeoJSON/CSV and a Markdown resource atlas. Rivers and lakes export only as a picture (no vector or flow data), and there are no polygons, settlements or states.

### Cited Findings

**Container, size, projection**
- Export widths start at 1024 px and double up to 16,384 px (4096 on phones). Height is width/2 for equirectangular. Wider than the detailed picture means enlarged with finer-than-mesh detail drawn in. One map saves as PNG, several as a ZIP with an optional README.txt naming every file, scale, projection and centre — [docs/shared.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/docs/shared.md)
- Ten projections: equirectangular, Mercator, Robinson, Equal Earth, Mollweide, Hammer, Winkel Tripel, orthographic hemispheres, azimuthal equidistant, Van der Grinten. In non-equirectangular ones, colours and classes are sampled nearest pixel, numbers bilinearly, outside is transparent. Central meridian is selectable from 180W to 180E — [docs/shared.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/docs/shared.md)
- The planet is treated as a sphere of Earth's size (6371 km radius); equirectangular maps wrap left to right. Data files are linear greyscales: value = lo + grey/top x (hi - lo) — [export-raster.js](https://github.com/rossbalch/planet_heightmap_generation/blob/main/v2/js/view/export-raster.js)
- Exports come from a "finished"/detailed moment (on Generate and Import once the finish is done; on Evolution after Add detail) — [docs/shared.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/docs/shared.md)
- Mesh detail: Generate 5,000 to 2,560,000 Voronoi cells (default 204,000); continent shapes are stable across detail levels — [docs/generate.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/docs/generate.md). Evolution detail is 160K, 640K, 2.5M (default) or 10M cells — [docs/evolution.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/docs/evolution.md)
- Climate is solved for 12 months on a fixed 1 degree grid, then each region gets a Koppen class at its own height — [docs/shared.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/docs/shared.md). The finish's climate raster is capped at 4096 px wide (`CLIMATE_WIDTH_MAX`) — [finish.js](https://github.com/rossbalch/planet_heightmap_generation/blob/main/v2/js/finish/finish.js)
- Evolution can also save the whole history plus detailed moment as one `.orogen` file — [docs/evolution.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/docs/evolution.md)

**Elevation** — [export.js](https://github.com/rossbalch/planet_heightmap_generation/blob/main/v2/js/evolution/export.js)
- Heightmap with sea floor: 16-bit grey, -11,000 m (0) to +9,000 m (65535), linear, same on every planet. Sea level is at 55 % (about grey 36044 by arithmetic).
- Land heightmap: 16-bit, sea = 0; land 0 to 9,000 m mapped to 1..65535. Lake beds below sea level are written as 0 m.
- Land mask: 8-bit, land 255 (lakes count as land), sea 0. Hillshade: 8-bit.
- The Import page reads white as 6 km, not 9 km — [docs/import.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/docs/import.md); the export tooltip says the same — [export.js](https://github.com/rossbalch/planet_heightmap_generation/blob/main/v2/js/evolution/export.js)

**Climate** — [export-raster.js](https://github.com/rossbalch/planet_heightmap_generation/blob/main/v2/js/view/export-raster.js), [koppen.js](https://github.com/rossbalch/planet_heightmap_generation/blob/main/v2/js/climate/koppen.js)
- Koppen data file: 8-bit class index. 0 Ocean, 1 Af, 2 Am, 3 Aw, 4 BWh, 5 BWk, 6 BSh, 7 BSk, 8 Cfa, 9 Cfb, 10 Cfc, 11 Csa, 12 Csb, 13 Csc, 14 Cwa, 15 Cwb, 16 Cwc, 17 Dfa, 18 Dfb, 19 Dfc, 20 Dfd, 21 Dsa, 22 Dsb, 23 Dsc, 24 Dsd, 25 Dwa, 26 Dwb, 27 Dwc, 28 Dwd, 29 ET, 30 EF. A colour PNG with fixed per-class RGB also exports.
- 16-bit data scales (lo..hi): temperature -60..60 °C; precipitation 0..1000 mm/month (the "year" file is the monthly mean); pressure 950..1050 hPa; wind speed 0..40 m/s and u/v -40..40; sea temperature anomaly -10..10 °C; current u/v -3..3 m/s; upwelling 0..5 m/day; sea ice, snow, ice sheet 0..1; temperature range 0..80 °C; rain shadow ratio 0..4; aridity (P/PET) 0..5; growing season 0..12 months above 10 °C; rain seasonality 0..1.5.
- Seasonal layers export as year, January, July, or all three. There is no 12-month series export in the catalogue.

**Rivers and lakes**
- The only river export is "Rivers & lakes": an RGBA PNG on a transparent ground, lakes in terrain-view colours and rivers drawn as lines (line width relative to a 2048 px wide picture; density chosen in the view). The row has a colour variant only, no data variant — [export.js](https://github.com/rossbalch/planet_heightmap_generation/blob/main/v2/js/evolution/export.js)

**Geology and resources** — [geology-export.js](https://github.com/rossbalch/planet_heightmap_generation/blob/main/v2/js/evolution/geology-export.js)
- Rock type index (8-bit, 0 = sea, names listed in README.txt).
- Deposits: one 8-bit richness mask (0 none .. 255 richest, sea black except oil and gas on the shelf) per metal/mineral/fuel. Metals listed in the docs: iron, copper, gold, silver, tin, lead-zinc, aluminium, nickel, platinum, diamonds, salt, plus coal, oil and gas, peat, wood — [docs/evolution.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/docs/evolution.md)
- Per technological age (Stone, Copper, Bronze, Iron, Industrial, plus fuel, gems, building stone): a mask per reachable resource, plus bronze/iron "potential" masks — [geology-export.js](https://github.com/rossbalch/planet_heightmap_generation/blob/main/v2/js/evolution/geology-export.js), [docs/evolution.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/docs/evolution.md)
- Districts as GeoJSON Points (lon, lat) and CSV with columns: resource, group, kind, grade (poor/moderate/rich), richness, areaKm2, landmass, landmassId, rank, of, lat, lon, story. Not affected by projection or centre longitude.
- Resource atlas: Markdown, per landmass rocks/metals/fuels/gems, bronze and iron potential, richest districts with generated "stories".

**Food (includes population and lifestyle: yes)**
- Farmland: 16-bit 0..1, two files (with chosen techniques; rain only). Techniques: flood, canal, terrace, raised fields — [farming-export.js](https://github.com/rossbalch/planet_heightmap_generation/blob/main/v2/js/evolution/farming-export.js), [farming.js](https://github.com/rossbalch/planet_heightmap_generation/blob/main/v2/js/farming/farming.js)
- Staple food: 8-bit index: 0 Nothing, 1 Paddy grains, 2 Cool-season grains, 3 Warm-season grains, 4 Roots & tubers, 5 Livestock, 6 Fish, 7 Wild foods — [farming.js](https://github.com/rossbalch/planet_heightmap_generation/blob/main/v2/js/farming/farming.js)
- Lifestyle: 8-bit index: 0 Uninhabited, 1 Farming, 2 Herding, 3 Gathering — [living.js](https://github.com/rossbalch/planet_heightmap_generation/blob/main/v2/js/farming/living.js)
- People: 16-bit, 0..1000 people per km² (pre-industrial). Soil fertility: 16-bit 0..1. Growing season: 16-bit 0..12 months, rain-only and watered — [farming-export.js](https://github.com/rossbalch/planet_heightmap_generation/blob/main/v2/js/evolution/farming-export.js)
- "People" means how many the land could feed before industry, by way of life; gatherers keep their way unless farming or herding would feed ten times as many. The Food tab is in beta and "describes what the land allows, not what its people must do" — [docs/evolution.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/docs/evolution.md), [docs/shared.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/docs/shared.md). A source comment says it is not where farming came from nor who lives there — [farming-view.js](https://github.com/rossbalch/planet_heightmap_generation/blob/main/v2/js/evolution/farming-view.js)

### Inferences
- Ground resolution at the equator (40,030 km circumference): about 2.4 km/px at 16384, 4.9 at 8192, 9.8 at 4096, 19.5 at 2048. Climate information is much coarser (1 degree is about 111 km) even though terrain-driven Koppen detail is finer.
- People density integrated over pixels with cos(latitude) area weighting gives a world carrying capacity and per-region totals. It is a good seed for initial population, not a history.
- Not in the export catalogue: vector rivers, flow volume, lake polygons, coastline vectors, region/province polygons, settlements, nations, cultures. A converter has to derive these.
- Converters should read the data PNGs with a 16-bit-capable library (browser canvases and many simple image tools drop to 8 bits).

### Gaps
- Exact rock-type and per-age resource id lists were not transcribed (the README.txt in an export ZIP lists rocks; ids are in `v2/js/geology/rocks.js` and `ages.js`).
- Whether the `.orogen` planet file is practical to parse externally (it presumably holds river networks) was not investigated.

## Q2. What map import does Azgaar's Fantasy Map Generator offer?

### Takeaway
Azgaar is the most accessible target: it imports an image as a heightmap and allows hand-painting biomes, but there is no UI import for per-cell climate, rivers or GeoJSON; deeper transfer needs console scripting or writing `.map` files. It is also not a running civilisation simulation (its economy is a snapshot; its history is a chronicle).

### Cited Findings
- Actively developed: release v1.161.0 published 2026-12-03; MIT licence — [Repo](https://github.com/Azgaar/Fantasy-Map-Generator), [LICENSE](https://github.com/Azgaar/Fantasy-Map-Generator/blob/master/LICENSE)
- Heightmap import: Tools > Heightmap > Erase > Image converter; fit options Whole image / Fill map / Stretch; auto-assign by luminosity, hue or Azgaar scheme; default 100 colours; unassigned colours become ocean; monochrome with black ocean recommended; at least 200 land cells — [Wiki: Heightmap customization](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/Heightmap-customization)
- In code, the image is drawn into a canvas of the grid's size (`grid.cellsX` x `grid.cellsY`) and colour-quantised (max settable 255 colours). Luminosity assignment uses CIELAB L*: if L* < 13, height = L*/13 x 20 (water); otherwise height = L* (land). Height 20 is the water/land threshold — [heightmap-editor.ts](https://github.com/Azgaar/Fantasy-Map-Generator/blob/master/src/controllers/physical/heightmap-editor.ts)
- Cell count: Points slider steps 1,000 to 100,000; default 10,000; UI warns above 50,000 (red) and the tooltip calls 10K the only recommended value — [graph-density.ts](https://github.com/Azgaar/Fantasy-Map-Generator/blob/master/src/data/graph-density.ts), [options-tab.ts](https://github.com/Azgaar/Fantasy-Map-Generator/blob/master/src/app/chrome/tabs/options-tab.ts)
- Full globe maps: use 2:1 aspect ratio; hex or square lattices with jitter 0 are available ("Hex board") — [Wiki: Advanced options](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/Advanced-options)
- Climate is configured globally: map size relative to the world and latitude position, equator and pole temperatures, wind directions, and a single precipitation value — [Wiki: Quick Start Tutorial](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/Quick-Start-Tutorial)
- Biomes can be manually reassigned ("Paint Biomes") instead of following the default moisture/temperature pattern — [biomes-editor.ts](https://github.com/Azgaar/Fantasy-Map-Generator/blob/master/src/controllers/physical/biomes-editor.ts)
- Uploads: whole map only as `.map`/`.gz` saved by the generator. CSV upload (update existing ids only) for States, Cultures, Religions, Provinces, Burgs, Rivers, Routes, Markers, Zones, Biomes, Features, Goods. River CSV changes only name/type/group/tags; biome CSV only name, colour, habitability; territory is not part of the files. Population cells are people. GeoJSON and JSON exports "cannot be loaded back" — [Wiki: Data import](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/Data-import)
- `grid` and `pack` data objects are JavaScript globals (`globalThis.grid`, `globalThis.pack`) — [globals.ts](https://github.com/Azgaar/Fantasy-Map-Generator/blob/master/src/model/globals.ts)
- A built-in AI Assistant (needs a key) can propose edits including creating states, burgs, cultures, rivers, custom biomes and painting biomes; it does not edit the heightmap — [Wiki: Assistant](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/Assistant)
- River editor and river creator modules exist — [src/controllers/physical/rivers](https://github.com/Azgaar/Fantasy-Map-Generator/tree/master/src/controllers/physical/rivers)
- URL parameter `maplink` opens a `.map` from a CORS-enabled URL — [Wiki: URL parameters](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/URL-parameters)
- "The economy is a snapshot of one typical day, not a running simulation" — [Wiki: Economy](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/Economy)
- The Chronicle records wars, battles, alliances, vassalages and user-written events; a new map starts with a short sample history; changes come from user actions and the Battle Simulator — [Wiki: Chronicle](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/Chronicle)
- Height-to-altitude display uses a height exponent (1.5 to 2.2, default 2), and altitude affects temperature and biomes — [Wiki: Scale and distance](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/Scale-and-distance)

### Inferences
- **Do not feed Orogen's linear land heightmap straight into the luminosity converter.** L* = 13 corresponds to about sRGB grey 33/255 (about 13 % of range), which on a 0..9 km linear scale is about 1,200 m, so land lower than that would turn into sea. (Computed from the code and the standard sRGB/L* formula; not tested.) Fix: a pre-converter that maps elevation to a target Azgaar height h (20..100 for land, below 20 for sea), then writes the sRGB grey whose L* equals h (for h > 8: Y = ((h+16)/116)^3, then sRGB-encode). Use a non-linear elevation curve so lowlands keep detail, and set max colours high (255) since land has only about 80 height steps.
- With 100,000 cells over a whole Earth-size 2:1 map, average cell area is about 5,100 km² of sphere (about 70 km across), fewer than that for land. The equirectangular grid oversamples high latitudes, so equatorial cells cover more ground than polar ones.
- Azgaar regenerates climate, rivers and biomes from the heightmap with its own simple model, so Orogen's climate will be lost unless injected. A browser-console script that samples the Orogen Koppen/temperature/precipitation rasters at each cell's x,y and writes `pack.cells.biome` (verified field) and the temperature/precipitation arrays on `grid.cells` (field names assumed, not verified) is the plausible route; downstream rivers, population and states would then need recalculation. Untested.

### Gaps
- No official public scripting API or `.map` format specification was verified; the Data model wiki page did not load. The `.map` serialisation is in `src/services/io/save.ts`.
- Whether Azgaar wraps east-west in generation (rivers, states, routes across the antimeridian) was not verified. (Its "Wrap Tool" is a cell-corner warping brush, not world wrap — [Wiki: Wrap Tool](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/Wrap-Tool).)

## Q3. What do Freeciv, Unciv and C7/OpenCiv3 accept?

### Takeaway
All three have text-based map formats that a custom converter can write directly, preserving terrain, resources and rivers per tile. Freeciv handles by far the largest maps (up to about 2 million tiles); Unciv is JSON and small; OpenCiv3 is pre-alpha with a JSON save structure.

### Cited Findings

**Freeciv**
- Scenarios are essentially savegames with `[scenario]` section and `is_scenario=TRUE`; may be map-only; can include Lua script; "Save Scenario"/`/scensave` creates them; older formats can still load — [doc/README.scenarios](https://github.com/freeciv/freeciv/blob/main/doc/README.scenarios)
- `[map]` stores terrain as one string per row (`t0000=...`), extras as hex bitmask layers (`e00_0000...`), plus start positions. Terrain characters in the classic ruleset sample: space ocean, `:` deep ocean, `+` lake, `a` glacier, `d` desert, `f` forest, `g` grassland, `h` hills, `j` jungle, `m` mountains, `p` plains, `s` swamp, `t` tundra, `i` inaccessible. Sample uses `wrap="WRAPX"` — [earth-small.sav](https://github.com/freeciv/freeciv/blob/main/data/scenarios/earth-small.sav)
- Bundled earth-large is 160 x 90 with `WRAPX`, north/south latitude settings 1000/-1000, `have_resources=FALSE` — [earth-large.sav](https://github.com/freeciv/freeciv/blob/main/data/scenarios/earth-large.sav)
- `MAP_MAX_SIZE` is 2048 (thousands of tiles) in desktop builds and 38 in the FREECIV_WEB build; `MAP_MIN_LINEAR_SIZE` 16; default topology is isometric hex, original is wrap-X — [common/map.h](https://github.com/freeciv/freeciv/blob/main/common/map.h)
- Community members make maps by reducing elevation images to terrain letters and pasting layers into `.sav` files (forum, mostly 2.6.x; search snippet only) — [Freeciv forum](https://forum.freeciv.org/f/viewtopic.php?p=110202)
- A `civ2civ3` ruleset and `civ2` ruleset ship in the repo — [data/](https://github.com/freeciv/freeciv/tree/main/data)

**Unciv**
- Latest release 5.0.4 at time of check — [Releases](https://github.com/yairm210/Unciv/releases)
- Maps are a `TileMap` serialised to JSON, saved under `maps/<name>`, zipped by default, plain JSON also accepted on load — [MapSaver.kt](https://github.com/yairm210/Unciv/blob/master/core/src/com/unciv/logic/files/MapSaver.kt). "Zip" is gzip then base64 — [FileConversions.kt](https://github.com/yairm210/Unciv/blob/master/core/src/com/unciv/logic/files/FileConversions.kt)
- Serialised per tile: `position`, `baseTerrain`, `terrainFeatures`, `resource`, `resourceAmount`, `naturalWonder`, `improvement`, road fields, rivers as three edge booleans (`hasBottomRightRiver`, `hasBottomRiver`, `hasBottomLeftRiver`), `continent` and others — [Tile.kt](https://github.com/yairm210/Unciv/blob/master/core/src/com/unciv/logic/map/tile/Tile.kt)
- TileMap serialised fields include `mapParameters`, `tileList`, `startingLocations`, `description` — [TileMap.kt](https://github.com/yairm210/Unciv/blob/master/core/src/com/unciv/logic/map/TileMap.kt)
- Shapes: rectangular, hexagonal, flat-earth hexagonal; world wrap optional — [MapParameters.kt](https://github.com/yairm210/Unciv/blob/master/core/src/com/unciv/logic/map/MapParameters.kt). Predefined sizes (radius, width, height): Tiny 10/23/15 up to Huge 40/87/57; Civ5Huge-labelled 128/80/58; wrap requires even width and at least 32 — [MapSize.kt](https://github.com/yairm210/Unciv/blob/master/core/src/com/unciv/logic/map/MapSize.kt)
- Unciv already contains an importer (`OdMapImport.kt`) that resamples another game's province raster (Open Doctrines `.odmap`) onto a hex grid, default 80 x 50, deriving climate from latitude if terrain is absent — [OdMapImport.kt](https://github.com/yairm210/Unciv/blob/master/core/src/com/unciv/logic/map/OdMapImport.kt)
- Gods & Kings terrain names include Ocean, Coast, Grassland, Plains, Tundra, Desert, Lakes, Mountain, Snow, Hill, Forest, Jungle, Marsh, Oasis, Flood plains, Ice, Atoll — [Terrains.json](https://github.com/yairm210/Unciv/blob/master/android/assets/jsons/Civ%20V%20-%20Gods%20%26%20Kings/Terrains.json). Resources include Cattle, Sheep, Deer, Wheat, Stone, Fish, Horses, Iron, Coal, Oil, Aluminum, Uranium, Gems, Gold Ore, Silver, Marble, Copper, Salt and luxuries — [TileResources.json](https://github.com/yairm210/Unciv/blob/master/android/assets/jsons/Civ%20V%20-%20Gods%20%26%20Kings/TileResources.json)

**C7 / OpenCiv3**
- MIT; release v0.3-dutch-2 dated 2026-10-31; README describes pre-alpha, rudimentary playable — [Repo](https://github.com/C7-Game/Prototype)
- Imports Civ3 `.sav` and `.biq` — [ImportCiv3.cs](https://github.com/C7-Game/Prototype/blob/Development/C7Engine/C7GameData/ImportCiv3.cs)
- Native save classes use System.Text.Json (camelCase) — [SaveGame.cs](https://github.com/C7-Game/Prototype/blob/Development/C7Engine/C7GameData/Save/SaveGame.cs). `SaveMap`: tilesWide, tilesTall, wrapHorizontally, wrapVertically, tiles, startingLocations; `SaveTile`: X, Y, baseTerrain, overlayTerrain, resource, features (including river flags, snowCapped, pineForest), overlays — [SaveMap.cs](https://github.com/C7-Game/Prototype/blob/Development/C7Engine/C7GameData/Save/SaveMap.cs), [SaveTile.cs](https://github.com/C7-Game/Prototype/blob/Development/C7Engine/C7GameData/Save/SaveTile.cs)

### Inferences
- A converter from Orogen rasters to any of these is a modest script (a few hundred lines in Python): pick grid size; for each tile area-sample Koppen mode, land fraction, elevation mean and relief, river pixels; apply terrain lookup; place resources from masks/districts; write the file.
- Suggested terrain mapping (design proposal, not from any source): Af/Am to grassland or plains + jungle (Freeciv `j`); Aw to plains; BWh/BWk to desert; BSh/BSk to plains; Cfa/Cfb/Cwa to grassland (+forest); Cs* to plains/grassland; Df*/Dw*/Ds* to forest or plains, subarctic to tundra + forest; ET to tundra; EF to Snow/glacier; high elevation or relief to hills/mountains; Lake from the rivers/lakes layer; Coast from sea-floor depth; sea ice layer to Unciv Ice.
- Rivers: Unciv rivers live on tile edges, so Orogen river lines must be snapped to hex edge chains; Orogen exports no connectivity, so tracing the rendered lines (or choosing "Few" density) is needed.
- Freeciv is the only one of these that can hold a high-resolution Earth-size world (for example 1600 x 900 = 1.44 M tiles, about 25 km per tile), although play on such a map would be very slow; practical sizes are far smaller.

### Gaps
- Freeciv: current stable version, and the exact encoding of rivers/resources in extras layers for the current save format, were not verified; the easiest check is to save a small scenario with rivers in the Freeciv editor and inspect it. Freeciv tileset details were not researched (tilesets do not affect map conversion).
- C7: whether a hand-written JSON save loads cleanly as a new game was not verified.

## Q4. WorldBox and Dwarf Fortress

### Takeaway
Dwarf Fortress can take imposed terrain: world-gen presets (`PS_EL`, `PS_RF`, `PS_TP`, etc. in `world_gen.txt`) accept painted elevation, rainfall, temperature and more at very coarse resolution, then DF simulates history on it, which is a strong match for "dramatic events". WorldBox has only unofficial community image-to-map converters (as far as found).

### Cited Findings

**Dwarf Fortress**
- DFHack's `export-worldgen` script writes preset tokens `PS_EL` (elevation), `PS_RF` (rainfall), `PS_TP` (temperature), `PS_DR` (drainage), `PS_VL` (volcanism), `PS_SV` (savagery), one row of colon-separated values per map row. World-painter elevation scale: 1-99 water, 100-299 land, 300-399 mountains, 400 peak; rainfall/drainage/volcanism/savagery 0-100; temperature on the worldgen scale — [export-worldgen.lua](https://github.com/DFHack/scripts/blob/master/export-worldgen.lua)
- `export-worldgen` appends a `[WORLD_GEN]` stanza to `prefs/world_gen.txt`, selectable at "create world" — [export-worldgen docs](https://github.com/DFHack/scripts/blob/master/docs/export-worldgen.rst)
- A third-party tool translates an 8-bit greyscale image matching a DF map size into any preset variable (elevation, rainfall, temperature, drainage, volcanism, savagery); last pushed 2021-10-11 — [Dwarf-Fortress-Heightmap-Translator](https://github.com/CrainFartor/Dwarf-Fortress-Heightmap-Translator)
- PerfectWorldDF is a third-party utility that edits these world_gen parameters (search snippet only) — [DFFD listing](https://dffd.bay12games.com/file.php?id=2354)
- A 2020 user report said custom heightmap presets stopped appearing in a newer version (old, unverified) — [Reddit mirror](https://lr.in.psf.lt/r/dwarffortress/comments/jx8ry3/world_generation_files_for_maps_based_on_real)

**WorldBox** (all unofficial)
- Python script converting an image to a `.wbox` map (needs Pillow); notes an apparent limit around 1000 x 1000 pixels before freezing, dimensions as multiples of 64, minimum 64 x 64; last pushed 2024-12 — [worldbox_map_creation](https://github.com/gloop-6/worldbox_map_creation)
- Other converters: [HerzMapper](https://github.com/IgnizGitHub/HerzMapper) (Rust, last push 2025-04), [WorldBox-Img2MapTopo](https://github.com/Kasimir123/WorldBox-Img2MapTopo) (colour-to-tile mapping, 2024-04)

### Inferences
- DF's largest world is, from background knowledge, 257 x 257 region tiles (not verified in this research). An Earth-size 2:1 planet cannot fit meaningfully: either squash to square (distorting) or, better, crop a continent-scale region and downsample. DF re-runs its own rivers, erosion and biome derivation from the painted fields, so rivers will differ from Orogen's.
- DF conversion mapping: Orogen elevation to the 1-400 painter scale; annual precipitation to 0-100 rainfall (a chosen curve); annual temperature to DF's scale (the script comment gives temperature x 3/4 + 10000 = degrees Urist); drainage from soil/rock (proxy); volcanism from rock ids; savagery inversely from People density (a nice use).
- WorldBox: render a colour-coded terrain image from Orogen data layers, then run a converter; check that the converter still matches the current game's save format.

### Gaps
- The Dwarf Fortress wiki returned HTTP 429, so max dimensions, exact preset syntax, temperature range, and current Steam-version behaviour with `PS_*` presets are unverified. Test with a small preset.
- No official WorldBox heightmap/image import was found; current game version compatibility of converters is unknown.

## Q5. Civ VI / Civ V and Paradox games (EU4, CK3, Victoria) and others

### Takeaway
Civ VI has a community bitmap-to-map converter (YnABMC), the easiest route into a commercial Civ. Paradox total conversions are by far the largest effort (colour-keyed province maps plus extensive game files); tools exist (AzgaarFMGtoCK3, RandomParadox) but are partial or ageing.

### Cited Findings

**Civilization**
- Yet (not) Another Bit Map Converter: Windows tool; draw maps as 24-bit BMP; produces a working Civ VI map in the style of YnAMP; can also read Civ 5 maps exported via YnAMP's "Export Map To Log" Lua.log; fine-tune in WorldBuilder. Thread states no size limits — [CivFanatics](https://forums.civfanatics.com/threads/yet-not-another-bit-map-converter-an-easier-way-to-create-maps-for-civ-6.635533)
- `.Civ5Map` to PNG viewer/converter exists (search snippet only) — [civ5mapimage](https://github.com/samuelyuan/civ5mapimage)

**Paradox**
- CK3 vanilla: heightmap.png 18432 x 9216, twice each dimension of provinces.png and rivers.png (9216 x 4608); heightmap size must match `original_heightmap_size`; province colours must match definition.csv (search snippet only; the wiki page itself failed to load) — [CK3 Wiki: Map modding](https://ck3.paradoxwikis.com/Map_modding). Older forum posts give an 8192 x 4096 vanilla heightmap and differing multiple-of-N size rules (conflicting) — [Paradox forum](https://forum.paradoxplaza.com/forum/threads/beginners-guide-to-ck3s-map-editor.1437846)
- AzgaarFMGtoCK3: converts Azgaar maps into CK3; GPL-3.0; 25 stars; last push 2024-05-20 — [Repo](https://github.com/niefia/AzgaarFMGtoCK3)
- RandomParadox: generates scenarios/total-conversion map files from inputs (for example a fantasy map, with latitude/longitude parameters); "only Hearts of Iron IV is fully supported"; Victoria 3 and EU4 mods load but map data "isn't fully correct yet"; depends on a not-yet-open-source library; Windows releases, v0.11.1 dated 2026-07-25 — [panik4/RandomParadox](https://github.com/panik4/RandomParadox)

### Inferences
- A suggested chain for CK3 is Orogen heightmap, then Azgaar (states, provinces, cultures, religions, burgs), then AzgaarFMGtoCK3. It is the shortest route found, but the converter's last push (mid-2024) means it may not match CK3's version in December 2026. Untested.
- Paradox maps are flat with no east-west wrap handling needed for CK3-style regional maps; choose a region of the Orogen world and export a suitable projection (Mercator or equirectangular crop). Orogen's People, Staple and Lifestyle layers could drive development/culture/government assignments; districts GeoJSON could drive special buildings and resources.
- Of all targets, Paradox games give the most scripted drama but cost the most conversion effort (provinces, adjacency, history files, titles, localisation).

### Gaps
- EU4 map modding wiki failed to load; EU5 and Victoria 3 map pipelines and converters were not verified.
- Whether YnABMC and YnAMP work with the current Civ VI build, and Civ VI maximum map sizes, were not verified. Civ VII map import was not researched.
- Other games (for example Songs of Syx, RimWorld, Old World, Humankind) were not researched.

## Q6. Conversion concerns: sphere to flat/hex grid, wrapping, poles, resolution, resources

### Takeaway
Export equirectangular data layers, then resample with sphere-aware area weighting into the target grid; handle east-west wrap natively where supported, pick the central meridian to put the seam in ocean, and treat the poles as expendable. Target grids are 1 to 3 orders of magnitude coarser than Orogen, so aggregation rules (and resource placement from district points) matter more than pixel fidelity.

### Cited Findings
- Orogen lets you set any central meridian and records it in the file name; equirectangular wraps left to right; Mercator and equal-area projections (Equal Earth, Mollweide, Hammer) are available — [docs/shared.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/docs/shared.md)
- East-west wrap support: Freeciv `WRAPX` — [earth-large.sav](https://github.com/freeciv/freeciv/blob/main/data/scenarios/earth-large.sav); Unciv optional world wrap with even width of at least 32 — [MapSize.kt](https://github.com/yairm210/Unciv/blob/master/core/src/com/unciv/logic/map/MapSize.kt); C7 `wrapHorizontally` — [C7 SaveMap.cs](https://github.com/C7-Game/Prototype/blob/Development/C7Engine/C7GameData/Save/SaveMap.cs)
- Azgaar models a map's position on a globe by map size and latitude; 2:1 for full globe — [Quick Start](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/Quick-Start-Tutorial), [Advanced options](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/Advanced-options)

### Inferences
- Approximate equatorial tile width on an Earth-size planet (40,030 km / columns): Unciv Huge-rectangular 87 columns about 460 km; Unciv 128 about 310 km; Freeciv 160 about 250 km; a 512-column grid about 78 km; 1600 columns about 25 km. Unciv/Civ-sized maps keep continents but lose most islands, isthmuses, straits and narrow ranges; fix these by hand or with "preserve straits/isthmuses" rules.
- Equirectangular-to-grid stretches high latitudes (east-west factor 1/cos(lat): 2x at 60 degrees, about 5.8x at 80). Options: crop above about 70-75 degrees and replace with ice; use Mercator or a compromise projection and accept area distortion; use an equal-area cylindrical resampling of your own (not in Orogen's list) so tile counts reflect real area.
- Recommended aggregation: categorical layers (Koppen, rock, staple, lifestyle) by area-weighted mode; elevation by mean plus relief (standard deviation) for hills/mountains; people by area-weighted sum (not mean of colour); rivers by presence/longest segment; deposits placed from districts.geojson points (rank and grade give a clean top-N selection) rather than thresholding masks.
- Resource mapping to Civ-like sets (proposal): iron, coal, oil, aluminium (Aluminum), copper, silver, gold (Gold Ore), salt, diamonds/other gems (Gems), building stone (Stone/Marble) map directly to Unciv names; tin, lead-zinc, nickel, platinum, peat have no listed equivalent (need a mod ruleset or be dropped); Uranium has no Orogen equivalent among the listed metals; food resources (Wheat, Cattle, Fish, etc.) can be placed from the Staple food layer, upwelling and farmland. Enforce game-balance quotas, since geological realism clusters resources heavily.
- Practical priority for the user's goal (feed the world into a simulation with dramatic events): (1) Dwarf Fortress preset (it simulates history itself; coarse, regional); (2) Freeciv or Unciv converter (easy, text formats, AI civilisations); (3) Azgaar for political/cultural worldbuilding, optionally then CK3 via converter; (4) WorldBox via community converters for quick spectacle; (5) full Paradox total conversion only as a large project. A custom simulator could consume Orogen's rasters and districts directly with no format loss, which other researchers may cover.
- Licensing note: Orogen's export README states the maps are the user's to use however they like, including commercially — [export-raster.js](https://github.com/rossbalch/planet_heightmap_generation/blob/main/v2/js/view/export-raster.js)

### Gaps
- No existing tool that converts World Orogen exports directly into any target was found (no dedicated search of GitHub for "orogen" converters was exhaustive).
- None of the conversion routes above were executed or tested.
