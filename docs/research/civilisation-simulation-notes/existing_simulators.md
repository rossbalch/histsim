# Existing civilisation / world-history simulators

Research date: 2026-12-04. Nothing was installed or run; all assessments come from READMEs, source excerpts, repository metadata, store pages and search results. "Last push" dates and licence fields marked "(GitHub API)" were queried from the GitHub API on 2026-12-04 and can be checked at the linked repository. A push date shows repository activity, not necessarily meaningful development.

## Key question 1: Which open source (or source-visible) projects exist?

### Takeaway
There is no single mature, GPU-accelerated, open source history simulator with first-class custom map import. The closest fits are small browser projects (Simman, khalidibnwalid/map-generator, both without a licence file/grant), the MIT-licensed but older Worlds (Zematus) and Songs of the Eons FOSS release, and adapted 4X games (Freeciv, Unciv).

### Cited Findings

#### Autonomous history simulators that accept a user map (most relevant)

**Simman** (Senior-Execute-Vibe-Development-Chief/Simman-)
- Browser-based procedural world generator plus emergent civilisation simulator: Neolithic villages, trade routes, states, wars, overextension and collapse; "Nothing is scripted". Needs Node 20+ to build; builds to a single HTML file; live build on GitHub Pages — [README](https://github.com/Senior-Execute-Vibe-Development-Chief/Simman-)
- Simulated: settlements (no individual agents except royals), farming, population, six knowledge tracks from Stone to Modern eras, road/sea trade with money and prices, polities, taxation, war, plagues, famines, fragmentation; cultures carried by population with generated phonologies; faiths that spread and schism; sampled royal genealogies with succession crises; "historiography" that renders biased or lossy scribes' versions alongside the true event log — [README](https://github.com/Senior-Execute-Vibe-Development-Chief/Simman-)
- Import mode accepts Azgaar Full-JSON exports or grayscale heightmap images — [README](https://github.com/Senior-Execute-Vibe-Development-Chief/Simman-)
- Import code: Azgaar JSON supplies cell heights, temperature, precipitation, states and cultures (states are used to seed tribes; rivers are regenerated). Heightmap images are nearest-pixel sampled, sea level around 0.3 brightness, with moisture and temperature derived from latitude — [src/mapImport.js](https://github.com/Senior-Execute-Vibe-Development-Chief/Simman-/blob/HEAD/src/mapImport.js)
- "Export History" downloads a world bible (structured event log, registries, realm chronicles); full save/load to JSON; a "Levers" panel changes tuning constants on a running world; simulation runs in Web Workers with a canvas renderer — [README](https://github.com/Senior-Execute-Vibe-Development-Chief/Simman-)
- JavaScript; no licence detected; created 2026-03-22, last push 2026-09-11; 0 stars (GitHub API) — [repo](https://github.com/Senior-Execute-Vibe-Development-Chief/Simman-). The repo contains CLAUDE.md, a spec/ directory and claude/** preview branches (AI-assisted development) — [repo](https://github.com/Senior-Execute-Vibe-Development-Chief/Simman-)

**Fantasy World Map Generator** (khalidibnwalid/map-generator)
- Browser app: tectonic continents, climate, rivers, biomes, then nations, provinces, cultures, cities, roads, sea lanes, trade flows; year-by-year expansion, wars, battles, collapse; dynasties and rulers; filterable chronicle; timeline replay; animated GIF export; what-if branches (rewind to any recorded year and let history diverge); player-commanded battles optional; border painting and nation/city add/delete — [README](https://github.com/khalidibnwalid/map-generator)
- Land can be shaped from an image: filled blob, coastline sketch, colour map or grayscale heightmap (blue = sea, browns/white = mountains). Map sizes 400x225 to 1600x900 cells — [README](https://github.com/khalidibnwalid/map-generator). Import code can take land, relief, sea depth and moisture hints from colours, with a selectable heightmap sea level — [src/game/ImageGuide.ts](https://github.com/khalidibnwalid/map-generator/blob/HEAD/src/game/ImageGuide.ts)
- Version 0.3+ histories add plague spreading along roads, famine, multi-decade culture migrations, wonders/libraries/universities spreading knowledge, and occasional town renaming — [src/game/sim/worldLife.ts](https://github.com/khalidibnwalid/map-generator/blob/HEAD/src/game/sim/worldLife.ts)
- Exports: .world save (seed plus edits), poster, layered SVG, game-engine zip (world.json, 16-bit RAW heightmap, lookup images). TypeScript/Vite, WebGL2 renderer, all client-side — [README](https://github.com/khalidibnwalid/map-generator); live at [GitHub Pages](https://khalidibnwalid.github.io/map-generator/)
- No licence (GitHub API licence = null); created 2026-03-04, last push 2026-11-26; 18 stars — [repo](https://github.com/khalidibnwalid/map-generator)

**Worlds** (Zematus/Worlds, "World History Simulator")
- C#/Unity, MIT, 72 stars, created 2015, last push 2025-10-13 (GitHub API) — [repo](https://github.com/Zematus/Worlds). The October 2025 commits seen were housekeeping (Unity security patch, ignoring builds); the one before was 2022-09-26 (version update) — [commits](https://github.com/Zematus/Worlds/commits)
- Generates a world from an image (PSD, TIFF, JPG, TGA, PNG, BMP, PICT), minimum 400x200, larger images downscaled to 400x200; grayscale maps to -15,000 to +15,000 m; sea level/mountain scale may need correction in the map editor — [README](https://github.com/Zematus/Worlds)
- Simulation speed from 1 day/sec to unlimited; population and polity overlays; globe and flat views; image export and world save; distributed via itch.io — [repo page](https://github.com/Zematus/Worlds)
- Source tree contains cell cultures, polity and faction cultures, knowledges (agriculture, shipbuilding, social organisation), discoveries, skills (biome survival, seafaring), language generation tests, and an event system; JSON "Mods" define decisions (clan split/migration, tribe expansion etc.), discoveries and events — [source tree](https://github.com/Zematus/Worlds/tree/HEAD/Assets/Scripts/WorldEngine), [Mods/Base](https://github.com/Zematus/Worlds/tree/HEAD/Mods/Base)

**Songs of the Eons FOSS release** (Calandiel/SongsOfFOSS, README titled "SongsOfGPL")
- Lua/LÖVE release of the game part of unreleased v0.3; original world generator not included; run on Windows via run-sote-windows.bat; 90 stars; last push 2025-02-08 (GitHub API) — [repo](https://github.com/Calandiel/SongsOfFOSS)
- LICENSE file: all files except certain asset directories (emblems, engine, icons, music, data) are MIT, (c) 2024 Calandiel — [LICENSE](https://github.com/Calandiel/SongsOfFOSS/blob/HEAD/LICENSE). Conflicts with the "GPL" naming; a [search summary of the author's itch.io profile](https://itch.io/profile/calandiel) said GPL. The LICENSE file is the better source.
- Roadmap marks as done: preliminary realms, culture, religion and language generation, time progression, playable characters, preliminary economics with supply/demand prices, simple migration, stone-age technologies, PNG map import ("we can import PNGs for maps directly now"). Plagues, families, warbands and later eras are in not-done/partial versions; several features listed as abandoned — [README](https://github.com/Calandiel/SongsOfFOSS)
- World loader reads PNG layers from sote/default/ (heightmap, tectonics, January/July water flow, soil layers, ice, rocks), with a code comment saying default-PNG loading is "for debugging purposes" — [world-loader.lua](https://github.com/Calandiel/SongsOfFOSS/blob/HEAD/sote/game/scenes/world-loader.lua)

#### Map tools with civilisation layers but no (or no verified) running history

**Azgaar's Fantasy Map Generator**
- MIT (c) 2017-2024 Max Haniyeu — [LICENSE](https://github.com/Azgaar/Fantasy-Map-Generator/blob/master/LICENSE); TypeScript, ~6,270 stars, last push 2026-12-03 (GitHub API) — [repo](https://github.com/Azgaar/Fantasy-Map-Generator). Site listed v1.160.0 in search results — [site](https://azgaar.github.io/Fantasy-Map-Generator/)
- Image converter in the heightmap editor imports a user image and assigns colours to heights (by luminosity, hue, scheme or by hand); monochrome with black ocean recommended; at least 200 land cells — [wiki: Heightmap customization](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/Heightmap-customization)
- Has states, provinces, cultures, religions, population and military regiments; regiment generation uses diplomacy, culture, religion, biome, elevation (search-result summary of wiki mirror) — [Military Forces wiki mirror](https://github-wiki-see.page/m/Azgaar/Fantasy-Map-Generator/wiki/Military-Forces)
- A Battle Simulator pits regiments against each other and the result can be accepted or discarded (search-result summary of wiki mirror) — [Battle Simulator wiki mirror](https://github-wiki-see.page/m/Azgaar/Fantasy-Map-Generator/wiki/Battle-Simulator); a third-party wiki says the battle screen does not change saved map state — [DeepWiki](https://deepwiki.com/Azgaar/Fantasy-Map-Generator/6.2-military-and-battle-system) (secondary, AI-generated; unverified)

**WorldEngine** (Mindwerks/worldengine): MIT, Python, last push 2026-11-16 (GitHub API); world generator whose README points to the separate [civs](https://github.com/ftomassetti/civs) project for civilisation simulation — [repo](https://github.com/Mindwerks/worldengine)

**civs** (ftomassetti/civs): Clojure, Apache-2.0, last push 2016-09-01 (dead). Bands, tribes, chiefdoms, nations, migration, language development, settlements — [repo](https://github.com/ftomassetti/civs)

**Undiscovered Worlds** (JonathanCRH/Undiscovered_Worlds GPL-3.0, last push 2024-09-09; fork lukabergs/UndiscoveredWorlds last push 2026-11-01; GitHub API): described as a procedural map creator — [original](https://github.com/JonathanCRH/Undiscovered_Worlds), [fork](https://github.com/lukabergs/UndiscoveredWorlds)

#### Other history simulators found (no custom map support seen)

- **Entendore/CivSim**: Python (PySide6, NumPy; optional Numba and CuPy), CC0-1.0, created 2026-06-09, last push 2026-11-22, 0 stars. Runs autonomously on a procedural island; up to 12 civs; diplomacy, war, tech sharing, culture flips; events include plagues, famines, natural disasters, golden ages, civil wars, migrations; live charts — [repo](https://github.com/Entendore/CivSim)
- **JacksonAHannan/world-history-simulator**: Python 3.11+/NumPy with browser atlas; deterministic; population cohorts, food, trade, migration, political control, languages, technology; checkpoint branching; SVG/GeoJSON/CSV export; seed-generated geography only; README says no software licence is granted; one commit, 2026-10-04; setup instructions are Unix-style — [repo](https://github.com/JacksonAHannan/world-history-simulator)
- **Frey** (new-umechan/Frey): "From plate tectonics to civilization" graph-automaton simulator; Rust + WASM + TypeScript/Three.js; MIT; Japanese README; aims at causal generation of states, wars and language areas from geography; has a polity module; 5 stars, last push 2026-08-23. Maturity of the human-history layer not verified — [repo](https://github.com/new-umechan/Frey)
- **Oikoumene** (GeoLambdaAI/oikoumene): Python, AGPL-3.0, last push 2026-11-23; agent-based human civilisation on Earth from Out-of-Africa to post-2100, with learned (JEPA) planners; optional PyTorch backend, CUDA-ready; README says Windows untested, developed largely with Claude Code, and its own ablation found no pre-specified outcome benefit from the latent-space planner; Earth grids are synthetic files — [repo](https://github.com/GeoLambdaAI/oikoumene)
- **TechTonicCortex/civsim**: single HTML file; sine-wave terrain, expansion, trade, war, chronicle; author calls it a toy; no licence checked; created/pushed Nov 2026 — [repo](https://github.com/TechTonicCortex/civsim)
- **oppiet30/emergent-civilization**: PHP, MIT, created 2026-10-27; search summary describes early-stage 32x32 worlds with MariaDB persistence — [repo](https://github.com/oppiet30/emergent-civilization)
- **world-js** (anvoz): JavaScript history-of-humankind simulation, MIT, 165 stars, last push 2023-10-04 — [repo](https://github.com/anvoz/world-js)
- **df-style-worldgen** (Dozed12): Python, MIT, last push 2018; README says it will "eventually" simulate civilisations and history — [repo](https://github.com/Dozed12/df-style-worldgen)
- **UtilityHotbar/civsim**: Python 3.8; Perlin terrain; civ growth, collapse, successor and breakaway states; diplomacy listed as todo; no licence; last push 2021 — [repo](https://github.com/UtilityHotbar/civsim)
- **RyanBabij/WorldSim**: C++ 2D sandbox RPG with procedurally generated world simulation; no licence; last push 2024-05-09 — [repo](https://github.com/RyanBabij/WorldSim)
- **PAX_SAPIENTICA** (AsPJT): C++, CC0; agent-based modelling and GIS for archaeological/anthropological data (real-world research tool) — [repo](https://github.com/AsPJT/PAX_SAPIENTICA)
- Also surfaced, not examined: [alugocp/CivSim2](https://github.com/alugocp/CivSim2) (Java, 2019), [Bbran4/civilization-legacy](https://github.com/Bbran4/civilization-legacy) (Godot; currently a terrain/climate/biome map editor with heightmap import, no licence), [tihloh/earth-evo](https://github.com/tihloh/earth-evo) (JS 3D civ sim, no licence), [liu07090801-sys/worldtree](https://github.com/liu07090801-sys/worldtree) (Chinese worldbuilding workbench with seed-based auto history).

#### Open source strategy games usable as spectator simulations

- **Freeciv**: GPL-2.0, C, last push 2026-12-04 (GitHub API) — [repo](https://github.com/freeciv/freeciv). AI-only server "autogame": minplayers 0, aifill N, timeout settings, then start; timeout -1 mode only in debug builds (search-result summary of hacking docs) — [Freeciv wiki: Hacking](https://freeciv.fandom.com/wiki/Hacking), [Freeciv21 hacking guide](https://longturn.readthedocs.io/en/latest/Coding/hacking.html). A Global Observer client can watch the whole game (forum, search summary) — [forum](https://forum.freeciv.org/f/viewtopic.php?p=1862)
- A converter from Civ2 scenarios/saves to Freeciv 3.2+ exists (pushed 2026-09-11) — [grestrep/civ2-to-freeciv](https://github.com/grestrep/civ2-to-freeciv)
- **Unciv**: MPL-2.0, Kotlin, ~11,700 stars, last push 2026-12-02 (GitHub API) — [repo](https://github.com/yairm210/Unciv). Has an AutoPlay menu including multi-turn "Start AutoPlay" (disabled in online multiplayer) — [AutoPlayMenu.kt](https://github.com/yairm210/Unciv/blob/HEAD/core/src/com/unciv/ui/screens/worldscreen/status/AutoPlayMenu.kt). Scenarios are authored by creating a game with a spectator and editing with a console; on loading, civs are set to AI and the spectator removed — [docs/Modders/Scenarios.md](https://github.com/yairm210/Unciv/blob/HEAD/docs/Modders/Scenarios.md)
- **C-evo**: source public domain, graphics freeware; original in Delphi; forks include C-evo-x and C-evo: New Horizons (Lazarus/FPC) — [Wikipedia](https://en.wikipedia.org/wiki/C-evo), [C-evo-x docs](https://donmccaughey.github.io/C-evo-x/), [Gamicus](https://gamicus.fandom.com/wiki/C-evo)
- **OpenVic** (open reimplementation project in the Victoria 2 vein): LICENSE file is MIT — [LICENSE.md](https://github.com/OpenVicProject/OpenVic/blob/HEAD/LICENSE.md); Godot + C++ (CMake), last push 2026-12-03, ~486 stars — [repo](https://github.com/OpenVicProject/OpenVic). One search summary claimed GPL-3.0; the LICENSE file says MIT (submodules may differ; not checked).

#### LLM-agent "civilisation" simulations
- **Project Sid** (Altera): the GitHub repo contains the technical report only; 10 to 1000+ agents in Minecraft developing roles, rules, cultural and religious transmission; no licence; last push 2024-11-04 — [repo](https://github.com/altera-al/project-sid), [arXiv 2411.00114](https://arxiv.org/abs/2411.00114)
- **AgentSociety** (Tsinghua FIB lab): Apache-2.0, Python, last push 2026-12-01; v2 is an LLM-native social-science agent simulation platform (needs an LLM API); v1.x was city-scale — [repo](https://github.com/tsinghua-fib-lab/AgentSociety)
- **shekkawai/ai-civilization**: Apache-2.0, TypeScript, last push 2026-09-19; two LLMs run rival block-world civilisations with spectator UI and chronicles — [repo](https://github.com/shekkawai/ai-civilization)
- Other small ones, not examined: [ScottColeSW/Evo](https://github.com/ScottColeSW/Evo) (local models, MIT), [DDharm007/EON](https://github.com/DDharm007/EON) (prehistoric multi-agent, MIT), [marky1flag/AstraLife](https://github.com/marky1flag/AstraLife) (MIT), [utamir/aicivilization](https://github.com/utamir/aicivilization)
- "Emergence World" (Emergence AI, May 2026), a long-running multi-agent world, appeared only in a search summary; code availability and licence unverified — [arXiv 2606.08367](https://arxiv.org/html/2606.08367v1)

### Inferences
- The 2026 wave of new repos (many with 0 stars, weeks-to-months old, some visibly AI-assisted) means feature lists often outrun community testing. README claims should be treated as unvalidated until run.
- LLM-agent sims operate at the scale of individuals in small sandboxes (Minecraft, block worlds, cities), not centuries over a planet map. None found accepts a world terrain map. They are a poor fit for the user's goal, though an LLM could narrate another simulator's event log.
- Repos with no licence are "all rights reserved" by default: the user can look at and (for hosted ones) use the live page, but modification/redistribution rights are not granted. Asking the author to add a licence would be worthwhile for Simman and khalidibnwalid/map-generator.

### Gaps
- GitHub keyword search is noisy; this catalogue is certainly not exhaustive. Reddit (r/proceduralgeneration, r/worldbuilding), itch.io and non-English communities were not searched systematically.
- No "Demographics-style" open sim specifically matching that label was identified.
- Azgaar: no source found showing any autonomous year-by-year history simulation; its absence was not conclusively verified against the full wiki/changelog.
- WorldEngine "extensions" beyond civs were not found.

## Key question 2: Notable closed source reference points and custom map support

### Takeaway
Ages of Conflict (watch-only nation sim with map creator) and WorldBox (god sandbox with cultures, languages, religions, history logs) are the closest closed-source matches for "watch and meddle". Dwarf Fortress has the richest exportable history but only indirect custom-map input.

### Cited Findings

**Dwarf Fortress**
- Legends mode can export an XML dump; DFHack produces a fuller legends_plus.xml (search summary of wiki) — [DF wiki: XML dump](https://dwarffortresswiki.org/index.php/XML_dump)
- Advanced world generation offers preset field values via a world painter, and parameter sets are text in world_gen.txt with elevation and other field tags (search summaries; wiki returned HTTP 429 on direct fetch) — [Worldgen examples](https://dwarffortresswiki.org/index.php/Worldgen_examples), [World painter](https://dwarffortresswiki.org/index.php/World_painter). A search summary also said the old World Painter is not in the current version and pointed to the Perfect World DF utility — [DF wiki: Utilities](https://dwarffortresswiki.org/Utilities). These statements conflict by version; verify.
- A community tool translates an 8-bit greyscale image of a DF map size into preset elevation, rainfall, temperature, drainage, volcanism or savagery (last push 2021-10-11, no licence) — [CrainFartor/Dwarf-Fortress-Heightmap-Translator](https://github.com/CrainFartor/Dwarf-Fortress-Heightmap-Translator) (description from GitHub search; compatibility with the current Steam version unverified)

**WorldBox**
- Latest on official changelog: 0.51.4 (mobile, 2026-05-25); PC/Mac/Linux 0.51.2. 0.50.x/0.51.x notes cover kingdoms and wars, cultures, languages, religions (with splitting), clans and families, a history system for units and "meta objects", world history logs including disasters — [official changelog](https://www.superworldbox.com/changelog) (only the first ~100k characters read)
- Image-to-map: a community Python script converts an image into a .wbox map; sizes in multiples of 64 recommended — [gloop-6/worldbox_map_creation](https://github.com/gloop-6/worldbox_map_creation)
- Community chronicle mods exist, e.g. "Chronicle: History Replay & Atlas" and "World History Mod" (features from search summary; mod page itself gave no description on fetch) — [GameBanana 729020](https://gamebanana.com/mods/729020), [GameBanana 732300](https://gamebanana.com/mods/732300)

**Ages of Conflict: World War Simulator**
- Watch-and-shape simulation of AI nations with alliances, revolts, puppet states; map creator; Steam Workshop scenarios including fantasy worlds; borders, terrain, nation stats and AI behaviour editable during a running simulation; Windows/macOS/Linux; Early Access since 2023-02-17 — [Steam](https://store.steampowered.com/app/2186320)
- Image-based custom map via a custom maps folder is described only in a user comment (unverified, may be version-dependent) — [itch.io comments](https://jokupelle.itch.io/ages-of-conflict/comments?after=231)

**The End of History**
- Early Access on Steam since 2025-12-10: fictional medieval feudal world where NPCs pursue goals and history emerges from systems; US$28 base — [press release](https://www.gamespress.com/Emergent-history-simulation-The-End-of-History-marks-six-months-in-Ear). Autonomous mode and custom maps not mentioned.

**Songs of Syx**: city builder with a customisable generated world — [wiki: World](https://songsofsyx.com/wiki/index.php/World) (search summary); a community mod "Songs of Maps" adds real-world geography — [mod listing](https://catalogue.smods.ru/archives/250119) (aggregator)

**Ultima Ratio Regum**: still in development; 0.11 targeted for 2026 and no release confirmation found as of November 2026 devlogs (search summary) — [developer blog](https://www.markrjohnsongames.com/category/ultima-ratio-regum/)

**Old World**: has an in-game map editor that can randomise and save maps, plus community map scripts (Steam forum / mod.io, search summary) — [Steam discussion](https://steamcommunity.com/app/597180/discussions/0/3283699172752498842/), [mod.io](https://mod.io/g/oldworld?tags=Map)

**Paradox titles**: a CK3 heightmap pipeline/procedural map generator exists in open source (1 star, pushed 2026-10-03) — [babylettuce22/ck3-heightmap-forge](https://github.com/babylettuce22/ck3-heightmap-forge); a fork named Fantasy-Map-Generator-Ck3 also exists (pushed 2025-06) — [kroryan/Fantasy-Map-Generator-Ck3](https://github.com/kroryan/Fantasy-Map-Generator-Ck3). Neither was inspected.

### Inferences
- Porting a whole-world map into a Paradox game is a substantial modding project (provinces, history files) compared with the browser tools' single image import.
- Dwarf Fortress world maps are small, fixed-size, square regions relative to a planet, so a whole-world Orogen map would be heavily reinterpreted. (From general knowledge; not verified in this research.)

### Gaps
- Europa Universalis V custom map support and Azgaar-to-EU converters: no reliable source found.
- "Europa Universalis converters" (save converters between Paradox titles) were not researched.
- Songs of Syx custom image import: no official feature found.
- Dwarf Fortress current-version preset-field support: wiki fetches failed (429).
- Whether WorldBox runs indefinitely unattended and exports its history natively was not verified (it is widely used as a watch sandbox, but no primary source was captured).

## Key question 3: For each, what is simulated, autonomy, export, map input, language, licence, activity, Windows, GPU, and dramatic events

### Takeaway
GPU acceleration is essentially absent from history simulation cores; "GPU" in this field mostly means WebGL rendering. The best candidates for porting a user world are Simman (depth, chronicle export, heightmap/Azgaar import), khalidibnwalid/map-generator (richest image import, what-if branches, plagues/famines/migrations), and Worlds (MIT, heightmap import, moddable events, but low resolution and slow development).

### Cited Findings

Sources for each row are the links in the row name; detail and additional sources are in key questions 1 and 2. "n/v" = not verified.

| Project | Simulates | Autonomous | History export | Map input | Language / licence | Last activity | Windows | GPU |
|---|---|---|---|---|---|---|---|---|
| [Simman](https://github.com/Senior-Execute-Vibe-Development-Chief/Simman-) | pop, settlements, economy/trade, culture, language, faith, war, tech, dynasties, plagues | yes | full event log + chronicles | heightmap, Azgaar JSON | JS / none | 2026-09-11 | browser (inferred) | none seen (Web Workers, canvas) |
| [khalid map-generator](https://github.com/khalidibnwalid/map-generator) | nations, cultures, diplomacy, cities, trade, war, dynasties, plague/famine/migration, knowledge | yes | chronicle on screen, GIF; data export zip (chronicle text export n/v) | sketch, colour map, grayscale heightmap | TS / none | 2026-11-26 | browser (inferred) | WebGL2 rendering |
| [Worlds](https://github.com/Zematus/Worlds) | population groups, culture, knowledge/discoveries, language, polities/factions | yes (speed control; degree of prompts n/v) | image export, saves, log folder (history export n/v) | heightmap image to 400x200 | C#/Unity / MIT | 2025-10-13 (substantive work older) | n/v (Unity; paths in README use backslashes) | none mentioned |
| [Songs of the Eons FOSS](https://github.com/Calandiel/SongsOfFOSS) | realms, culture, religion, language, POPs, economy, migration, characters, early tech | n/v (it is a game) | n/v | PNG layer set (debug loader) | Lua / MIT except some assets | 2025-02-08 | yes (.bat) | n/v |
| [Azgaar FMG](https://github.com/Azgaar/Fantasy-Map-Generator) | static states, cultures, religions, population, military; manual battle sim | no time simulation found | map exports (JSON, images) | image-to-heightmap converter | TS / MIT | 2026-12-03 | browser | n/v |
| [Entendore CivSim](https://github.com/Entendore/CivSim) | territory, population, resources, diplomacy, war, events | yes | live charts (export n/v) | procedural island only (from README portion read) | Python / CC0 | 2026-11-22 | n/v (Python/Qt) | optional CuPy |
| [JacksonAHannan WHS](https://github.com/JacksonAHannan/world-history-simulator) | cohorts, food, trade, migration, politics, language, tech | yes | SVG, GeoJSON, CSV, events | seed only | Python / none granted | 2026-10-04 (1 commit) | n/v (Unix instructions) | none mentioned |
| [Oikoumene](https://github.com/GeoLambdaAI/oikoumene) | agents, settlements, nations, trade, conflict, traits, climate | yes (per description) | n/v | Earth only | Python / AGPL-3.0 | 2026-11-23 | "untested" | optional PyTorch/CUDA |
| [Freeciv](https://github.com/freeciv/freeciv) | cities, tech, diplomacy, war (4X) | AI-only autogame with observer | n/v | scenarios; Civ2 converter; no image importer found | C / GPL-2.0 | 2026-12-04 | n/v in this research | none found |
| [Unciv](https://github.com/yairm210/Unciv) | cities, tech, culture, religion-era Civ V rules, war (4X) | AutoPlay; spectator in scenario creation | n/v | map editor/scenarios; image import not found | Kotlin / MPL-2.0 | 2026-12-02 | desktop (repo describes Android/Desktop) | none found |
| [OpenVic](https://github.com/OpenVicProject/OpenVic) | in-development grand strategy engine | n/v | n/v | n/v | GDScript+C++ / MIT | 2026-12-03 | build instructions include Windows | none found |
| [civs](https://github.com/ftomassetti/civs) | bands to nations, migration, language, settlements | yes (turns) | n/v | n/v (linked from WorldEngine) | Clojure / Apache-2.0 | 2016 | n/v | none |
| [WorldBox](https://www.superworldbox.com/changelog) (closed) | individuals, clans, kingdoms, cultures, languages, religions, war | yes, god sandbox (n/v from primary) | in-game history logs; chronicle mods | map editor; community image-to-.wbox script | closed | 0.51.x, 2026 | yes (PC build) | n/v |
| [Ages of Conflict](https://store.steampowered.com/app/2186320) (closed) | nations, alliances, revolts, puppets, war | yes | n/v | map creator, workshop; image import unverified | closed | Early Access | yes | n/v |
| [Dwarf Fortress](https://dwarffortresswiki.org/index.php/XML_dump) (closed) | individuals, civilisations, history | world-gen history, then Legends browsing | XML dump, DFHack legends_plus | preset fields; community greyscale translator | closed | n/v | yes (n/v here) | n/v |

Dramatic events (user-driven or built in):
- Ages of Conflict: borders, terrain, nation stats and AI editable mid-simulation — [Steam](https://store.steampowered.com/app/2186320)
- WorldBox: changelog refers to disasters recorded in world history logs, meteor and lightning strikes — [changelog](https://www.superworldbox.com/changelog)
- Entendore CivSim: built-in random plagues, famines, natural disasters, civil wars, migrations — [README](https://github.com/Entendore/CivSim)
- khalid map-generator: built-in plague, famine, migration — [worldLife.ts](https://github.com/khalidibnwalid/map-generator/blob/HEAD/src/game/sim/worldLife.ts); user can branch history, paint borders, add/delete nations and cities, command attacks — [README](https://github.com/khalidibnwalid/map-generator)
- Simman: plagues and famines emerge; live tuning levers — [README](https://github.com/Senior-Execute-Vibe-Development-Chief/Simman-)
- Worlds: events and decisions defined in JSON mod files — [Mods/Base](https://github.com/Zematus/Worlds/tree/HEAD/Mods/Base)
- Songs of the Eons: roadmap lists droughts, heat waves, cold snaps and extreme weather as done in the worldgen-era versions — [README](https://github.com/Calandiel/SongsOfFOSS) (whether these run in the FOSS game, which lacks the original generator, is unverified)

### Inferences
- Pipeline options for a World Orogen map: (a) export grayscale heightmap and load into Simman or khalid map-generator directly; (b) load into Azgaar via its image converter, edit states/cultures, export Full JSON into Simman; (c) downscale to a 2:1 400x200 grayscale for Worlds (its aspect matches an equirectangular world map); (d) write converters producing SoTE's PNG layer set, a Freeciv scenario, or a .wbox file.
- Climate fidelity is the main loss: Simman's heightmap path derives temperature/moisture from latitude; Worlds takes only elevation; khalid's importer takes moisture hints from colour maps. None found ingests World Orogen's climate/rivers/lakes directly. A custom adapter (most easily in Simman's src/mapImport.js, or khalid's TerrainGuide) would be the way to carry them over. Both lack licences.
- User-triggered dramatic events with physical effects (asteroid, volcano, sea-level rise changing terrain mid-run) were not found as a documented feature in any open source candidate. Realistically it means forking: Worlds (MIT, event JSON) or CivSim (CC0, small Python) are the legally cleanest bases; Simman/khalid have deeper features but need author permission.
- RTX 4070 Ti: none of the credible candidates would materially use it for simulation. CivSim's CuPy and Oikoumene's PyTorch backends are the only GPU compute paths found, and neither takes the user's map without modification. GPU would matter mainly for a custom-built simulator or for running a local LLM to narrate chronicles.
- Windows 11: browser projects should run as-is; Node 20+/pnpm are needed only for local builds.

### Gaps
- No project was run, so quality of emergent history, performance, stability and import fidelity are untested.
- Several table cells are "n/v": history export for Worlds, SoTE, Freeciv, Unciv; observer mode for SoTE; Unciv's ability to run a fully AI game indefinitely; OpenVic's playable state, need for original Victoria 2 files and map support.
- Licences for some minor repos (TechTonicCortex/civsim, civilization-legacy) were not confirmed from LICENSE files beyond API metadata.
- GitHub "last push" dates may reflect any branch and not feature development.
