# Existing open source whole-world terrain/world generators (survey as of 2026-12-04)

Method note: repository licence, dates, stars and language come from the GitHub REST API queried on 2026-12-04 (cited as the repo URL). "Pushed" means last push to any branch, which can be later than the last commit on the default branch. Feature descriptions are mostly the authors' own README/doc claims. Nothing was installed or run, so no output quality has been verified first hand.

## Which projects exist?

### Takeaway
The field changed sharply in 2026: several new spherical generators that chain tectonics, climate, currents and hydrology now exist (World Orogen is the most developed), while the older well-known ones (WorldEngine, Tectonics.js, mapgen4) are much weaker on climate or are dormant. Physics-based climate is available separately through ExoPlaSim and its new browser/WebGPU port.

### Cited Findings

#### Tier 1: broad pipelines (tectonics + climate, whole world)

| Project | Licence | Language / GPU | Created / pushed | Stars | Source |
|---|---|---|---|---|---|
| World Orogen (raguilar011095/planet_heightmap_generation) | GPL-3.0 | JavaScript, browser (Three.js) | 2026-02 / 2026-11-28 | 162 | [repo](https://github.com/raguilar011095/planet_heightmap_generation) |
| kgsherman/tectonics ("Worldgen") | none detected | TypeScript, browser, Web Workers | 2026-10-01 / 2026-10-23 | 1 | [repo](https://github.com/kgsherman/tectonics) |
| bjricketts/world-gen | MIT | Python (GitHub tags it Jupyter) | 2026-09-17 / 2026-10-31 | 0 | [repo](https://github.com/bjricketts/world-gen) |
| dahinojosa/geoplanetary-simulator | MIT | Python, CPU | 2026-12-01 / 2026-12-03 | 0 | [repo](https://github.com/dahinojosa/geoplanetary-simulator) |
| davudk/procedural-world-generation | MIT | TypeScript, raw WebGL2 | 2026-10-16 / 2026-11-24 | 0 | [repo](https://github.com/davudk/procedural-world-generation) |
| dunkean/neural-earth | no top-level licence detected | Python/PyTorch CUDA, or Rust-WASM + WebGPU | 2026-10-07 / 2026-11-12 | 14 | [repo](https://github.com/dunkean/neural-earth) |
| ra100/planet-gen | MIT | Rust, wgpu (GPU) | 2026-03-28 / 2026-10-29 | 0 | [repo](https://github.com/ra100/planet-gen) |
| lplabuskes/procgen | none detected | Python (numba, PySide6, PyOpenGL) | 2025-03 / 2026-11-11 | 0 | [repo](https://github.com/lplabuskes/procgen) |
| Guy-Shalev/terrain-generator | MIT | Python (NumPy/SciPy/Pygame) | 2026-07-26 / 2026-10-10 | 27 | [repo](https://github.com/Guy-Shalev/terrain-generator) |
| FreezeDriedMangos/realistic-planet-generation-and-simulation | none detected | JavaScript | 2021-08 / 2023-02-16 | 16 | [repo](https://github.com/FreezeDriedMangos/realistic-planet-generation-and-simulation) |

#### Tier 2: established generators

| Project | Licence | Language | Pushed | Stars | Source |
|---|---|---|---|---|---|
| WorldEngine | MIT | Python | 2026-11-16 | 1086 | [repo](https://github.com/Mindwerks/worldengine) |
| plate-tectonics (platec) | LGPL-3.0 | C++ with Python bindings | 2025-11-23 | 97 | [repo](https://github.com/Mindwerks/plate-tectonics) |
| Undiscovered Worlds (new, globes) | GPL-3.0 | C++ | 2024-09-09 | 107 | [repo](https://github.com/JonathanCRH/Undiscovered_Worlds) |
| Undiscovered Worlds Classic (flat) | GPL-3.0 | C++ | 2024-09-08 | 30 | [repo](https://github.com/JonathanCRH/Undiscovered_Worlds_Classic) |
| Azgaar's Fantasy Map Generator | MIT ([LICENSE](https://github.com/Azgaar/Fantasy-Map-Generator/blob/master/LICENSE)) | TypeScript, browser | 2026-12-03 | 6268 | [repo](https://github.com/Azgaar/Fantasy-Map-Generator) |
| mapgen4 | Apache-2.0 | TypeScript, browser | 2026-03-29 | 986 | [repo](https://github.com/redblobgames/mapgen4) |
| Red Blob 1843-planet-generation | Apache-2.0 | JavaScript | 2026-06-06 | 168 | [repo](https://github.com/redblobgames/1843-planet-generation) |
| Tectonics.js | CC-BY-4.0 | JavaScript, browser | 2020-08-22 | 234 | [repo](https://github.com/davidson16807/tectonics.js) |
| Flokey82/genworldvoronoi | Apache-2.0 | Go | pushed 2026-12-01; last default-branch commit seen 2024-05-18 | 24 | [repo](https://github.com/Flokey82/genworldvoronoi) |

#### Climate, tectonics and terrain components

| Project | Role | Licence | Pushed | Source |
|---|---|---|---|---|
| ExoPlaSim | simplified 3D global climate model (Fortran core, Python) | GPL-2.0 | 2026-11-20 | [repo](https://github.com/alphaparrot/ExoPlaSim) |
| ryoung48/web-exoplasim | ExoPlaSim in browser, WebGPU + WASM engines (11 stars) | GPL-2.0 | 2026-10-31 | [repo](https://github.com/ryoung48/web-exoplasim) |
| Astervolans/web-exoplasim-qol | personal quality-of-life fork of the above (9 stars) | GPL-2.0 | 2026-11-22 | [repo](https://github.com/Astervolans/web-exoplasim-qol) |
| hersfeldtn/koppenpasta | heightmap import + climate-class maps from ExoPlaSim output | GPL-3.0 | 2026-01-14 | [repo](https://github.com/hersfeldtn/koppenpasta) |
| OstimeusAlex/ExoPlaSim-InCon | ExoPlaSim input configurator UI | none detected | 2026-09-23 | [repo](https://github.com/OstimeusAlex/ExoPlaSim-InCon) |
| GPlates / pyGPlates | interactive plate-reconstruction desktop app + Python library | GNU GPL ([COPYING](https://github.com/GPlates/GPlates/blob/master/COPYING)) | 2026-12-03 | [repo](https://github.com/GPlates/GPlates) |
| GPlately | Python package around GPlates | GPL-2.0 | 2026-12-01 | [repo](https://github.com/GPlates/gplately) |
| xandergos/terrain-diffusion | learned (diffusion) planetary terrain, SIGGRAPH 2026 (1522 stars) | MIT | 2026-08-12 | [repo](https://github.com/xandergos/terrain-diffusion) |
| weigert/SimpleHydrology | particle hydraulic erosion with streams and pools (759 stars) | none detected | 2023-03-20 | [repo](https://github.com/weigert/SimpleHydrology) |
| weigert/SimpleTectonics | clustered-convection tectonics experiment | none detected by API | 2022-07-24 | [repo](https://github.com/weigert/SimpleTectonics) |
| dandrino/terrain-erosion-3-ways | erosion reference code | MIT | 2022-11-22 | [repo](https://github.com/dandrino/terrain-erosion-3-ways) |
| SebLague/Hydraulic-Erosion | erosion reference code | MIT | 2024-01-04 | [repo](https://github.com/SebLague/Hydraulic-Erosion) |

#### Smaller, early or niche (not assessed in depth)

| Project | Notes | Licence / pushed | Source |
|---|---|---|---|
| Ober3550/planet-simulator | Zig + WebGPU; aims at GPU tectonics, water cycle, erosion, glaciers; only milestone 1 (Voronoi plates) under way | none / 2026-12-01 | [repo](https://github.com/Ober3550/planet-simulator) |
| dmrobe001/plate-player | WebGPU particle plate-tectonics model | none / 2026-11-03 | [repo](https://github.com/dmrobe001/plate-player) |
| luncat8/planet-geotectonics | JS 3D tectonics, in development | MIT / 2026-10-24 | [repo](https://github.com/luncat8/planet-geotectonics) |
| geshtalbt/planet-sim | Rust/Bevy planet sim | MIT / 2026-11-26 | [repo](https://github.com/geshtalbt/planet-sim) |
| nico2525nn/geogenesis | Rust + WASM landscape-evolution engine, single-day repo | MIT / 2026-10-21 | [repo](https://github.com/nico2525nn/geogenesis) |
| LackOfSkillz/worldbuilder-by-aetos | Rust; planet with winds/currents for Evennia MUD games; README calls itself groundwork | none / 2026-09-19 | [repo](https://github.com/LackOfSkillz/worldbuilder-by-aetos) |
| Muhv16/MapRegionizer | C# strategy-map generator with tectonics, climate, hydrology | MIT / 2026-10-24 | [repo](https://github.com/Muhv16/MapRegionizer) |
| Nixis | Python planet-wide terrain/erosion; README warns early development | MIT / 2024-02-12 | [repo](https://github.com/MightyBOBcnc/nixis) |
| WorldMachina | Python/OpenGL viewer on PyPlatec | AGPL-3.0 / 2025-05-05 | [repo](https://github.com/SAED2906/WorldMachina) |
| driftworld-tectonics | Unity partial implementation of Cortial et al. "Procedural Tectonic Planets" | CC-BY-4.0 / 2022-10-29 | [repo](https://github.com/hecubah/driftworld-tectonics) |
| VictorGordan/4x_planet_generator_godot | Godot planet with simple tectonics (44 stars) | Apache-2.0 / 2026-02-01 | [repo](https://github.com/VictorGordan/4x_planet_generator_godot) |
| Ynlsen/tectonicPlanetGenerator | C# tectonic planet geography | MIT / 2025-10-01 | [repo](https://github.com/Ynlsen/tectonicPlanetGenerator) |
| Songs of the Eons (SongsOfFOSS) | Lua release of unreleased game v0.3; README says original world generator NOT included | MIT for most files, asset dirs excluded / 2025-02-08 | [repo](https://github.com/Calandiel/SongsOfFOSS) |
| Gleba (Calandiel) | world simulator; downloads only, no licence or source stated (treat as not open source) | n/a | [itch page](https://calandiel.itch.io/gleba) |

### Inferences
- Many 2026 repos are weeks old with near-zero stars (geoplanetary-simulator was 3 days old at survey time). Their feature lists should be treated as claims until run.
- Several newer repos carry AI-coding-assistant config files (e.g. World Orogen has a CLAUDE.md, kgsherman/tectonics a .claude folder) ([Orogen README](https://github.com/raguilar011095/planet_heightmap_generation), [kgsherman repo](https://github.com/kgsherman/tectonics)). This probably explains the burst of ambitious new projects; it is not by itself a quality signal either way.
- Repos with no detected licence (kgsherman, procgen, FreezeDriedMangos, SimpleHydrology, Ober3550, plate-player, worldbuilder-by-aetos) can be read for ideas but should not be forked/redistributed without the author's permission (default copyright).

### Gaps
- Experilous planet generator (Andy Gainey): known as the tectonics approach Red Blob Games cites, but I found no source-code licence or repository; only a copy of the 2016 write-up and archive references ([Red Blob 1843](https://www.redblobgames.com/x/1843-planet-generation/)). Licence unverified.
- Not examined: Torben Mogensen's planet generator ([page](https://hjemmesider.diku.dk/~torbenm/Planet/)), pytectonics ([site](https://pytectonics.sourceforge.net/)), tectonicplanet ([SourceForge](https://sourceforge.net/projects/tectonicplanet/)), Smerom/WorldBuilder ([repo](https://github.com/Smerom/WorldBuilder)), mewo2/terrain.
- GitHub search is not exhaustive; GitLab, Codeberg and itch.io-hosted source were barely covered.
- I found no usable Reddit (r/proceduralgeneration, r/worldbuilding) discussion threads giving independent user assessments.

## What does each simulate, how, and how good is it?

### Takeaway
No project does physically simulated tectonics, erosion, climate, winds, currents, seasons, rivers and lakes all on the GPU. The richest integrated feature sets (World Orogen, kgsherman, geoplanetary-simulator, world-gen) use simplified energy-balance climate plus rule-based or reduced wind/current models, mostly on the CPU; true GCM-style climate on GPU exists only in web-exoplasim, which has no ocean currents.

### Cited Findings

#### World Orogen
- Three browser tools: Generate (seconds, hand-editable plates, "closed form" geological past), Import (own equirectangular heightmap, runs climate, rivers, lakes), Evolution (simulated tectonic history with supercontinent breakup/reassembly; then rivers, lakes, glaciers, fjords, climate, rocks/ores, food [beta]) — [README](https://github.com/raguilar011095/planet_heightmap_generation)
- Evolution: history 300-1500 Myr (default 1200); plate mesh 20K-160K cells, terrain 160K-2.5M; "Add detail" 160K to 10M cells (about three minutes for the top end; a few seconds to a few minutes generally); automates the Worldbuilding Pasta GPlates method — [docs/evolution.md](https://github.com/raguilar011095/planet_heightmap_generation/blob/main/docs/evolution.md)
- Climate: seasonal energy balance (axial tilt, snow/sea-ice albedo, ice sheets), pressure belts and winds (ITCZ, Hadley/Ferrel cells, monsoons), wind-driven ocean (gyres, western boundary currents, circumpolar currents, upwelling, seasonal tropical currents), moisture budget with orographic rain/rain shadows; solved for 12 months on a fixed 1 degree grid in a few seconds; Koppen output matches observed Earth Koppen on about half of land (the project's previous model about 38%) — [docs/shared.md](https://github.com/raguilar011095/planet_heightmap_generation/blob/main/docs/shared.md)
- Season views are Year, January, July; rivers can be coloured by regime (permanent/seasonal) — [docs/shared.md](https://github.com/raguilar011095/planet_heightmap_generation/blob/main/docs/shared.md)
- Export: PNG or ZIP with units README; 1024 to 16,384 px wide; 10 projections; 16-bit heightmaps (-11 to +9 km); Koppen class index; rivers/lakes; temperature, precipitation, pressure, wind (speed/east/north), currents, upwelling, ice, rocks, deposits, soils; districts as GeoJSON/CSV; whole planet save file for Evolution — [docs/shared.md](https://github.com/raguilar011095/planet_heightmap_generation/blob/main/docs/shared.md), [README](https://github.com/raguilar011095/planet_heightmap_generation)
- Runs from any static HTTP server, no build step; latest release v3.0.1 on 2026-11-09 — [README](https://github.com/raguilar011095/planet_heightmap_generation), [releases](https://github.com/raguilar011095/planet_heightmap_generation/releases)
- Author's own framing: science is real but simplified; worlds are possible rather than predictive — [README](https://github.com/raguilar011095/planet_heightmap_generation)
- Erosion methods draw on stream-power incision and Priority-Flood drainage — [Neural Earth README](https://github.com/dunkean/neural-earth)

#### kgsherman/tectonics
- Watchable plate simulation on a spherical Fibonacci lattice (default 100k cells; 40k/100k/160k): spreading ridges, subduction polarity, arcs, cordilleras, trenches, collision plateaus, hotspots, rifting/merging, ocean-floor ageing, continental erosion toward isostatic freeboard; draw-your-own plates; present-day Earth preset (plate motions from NNR-NUVEL1A) that can be run forward — [README](https://github.com/kgsherman/tectonics)
- Climate: coupled seasonal energy balance (land, mixed layer, sea ice), pressure belts and monsoons, Rayleigh-friction winds, Stommel barotropic ocean currents with Ekman drift and upwelling, moisture transport with orography, monthly T/P into Koppen-Geiger; validated against Earth zonal temperatures, Koppen areas and about 80 cities — [README](https://github.com/kgsherman/tectonics)
- Rivers and lakes from flow accumulation; CPU painters and Web Workers; PNG export; headless CLI — [README](https://github.com/kgsherman/tectonics)

#### bjricketts/world-gen
- Physical inputs (star, orbit, mass, atmosphere); plate-tectonic simulation or heuristic landforms; sea level from water inventory; rivers, lakes, erosion; seasonal energy-balance climate with ice sheets, vegetation, biomes, Koppen; moons/giants; regional zoom maps; settlements — [README](https://github.com/bjricketts/world-gen)
- Export: GeoTIFF, PNG, RAW, engine heightmaps, tile pyramids, meshes, 3D globe; Python 3.10+ — [README](https://github.com/bjricketts/world-gen)
- Self-documented limitations at v1.0.0: no explicit winds, clouds or ocean currents; ocean heat transport is a fixed zonal shape; Koppen C classes 17-28% of land vs 13% on Earth, D 12-30% vs 25%; polar temperatures too warm; snowline about 350 m too high — [docs/open-points.md](https://github.com/bjricketts/world-gen/blob/main/docs/open-points.md)

#### geoplanetary-simulator
- Domain-warped plates with Euler-pole rotation, orogeny/rifts/arcs/hotspots, isostasy, seafloor cooling, thermal+hydraulic erosion; deep-time drift viewing at past/future ages; Budyko-Sellers energy balance with geostrophic winds, Ekman transport, sparse-LU Stommel gyres; flow routing, endorheic lakes, Whittaker biomes; minerals, fauna, agent-based history — [README](https://github.com/dahinojosa/geoplanetary-simulator)
- Python 3.9+, TUI/CLI, example size 2000x1000, PNG layers (including winds, currents, rivers/lakes), 8 projections, .glb mesh, GIF time-lapse, regression tests — [README](https://github.com/dahinojosa/geoplanetary-simulator)
- Its listed outputs show a single daily-average insolation map; the README feature list does not mention seasons — [README](https://github.com/dahinojosa/geoplanetary-simulator)

#### davudk/procedural-world-generation
- Flat finite region or cube-sphere planet; plates with motion/boundary classes, stream-power erosion, summer and winter moisture advection by latitude-band winds, ocean currents, 25 Koppen-style biomes, water-balance lakes (incl. salt lakes/playas), Strahler river graph, deltas, glacial/volcanic/karst landforms, named landmarks, 3D view and labels — [README](https://github.com/davudk/procedural-world-generation)
- Export: screenshot, 16-bit heightmap, colour map, world JSON, share link; GPU used for 4096x4096 close-zoom detail heightmap with erosion; generation in a Web Worker; live demo at procedural-world-gen.web.app — [README](https://github.com/davudk/procedural-world-generation)

#### Neural Earth + Terrain Diffusion
- Neural Earth combines bundled World Orogen (tectonics, erosion, seasonal climate) with Terrain Diffusion neural refinement; 30 m native resolution, experimental 15 m / 7.5 m; soils, biomes, map/globe exploration — [README](https://github.com/dunkean/neural-earth)
- Python edition runs on Windows or Linux, needs NVIDIA CUDA + BF16; 24 GB card (RTX 3090) is the tested reference, smaller cards have no certified minimum; alternative Rust/WASM + browser WebGPU engine (NF4 B75) exists; an experimental under-100 MB base model release exists — [README](https://github.com/dunkean/neural-earth)
- Bundles GPL-3.0 Orogen and a GPL-3.0-only erosion component; model checkpoint terms are on Hugging Face — [THIRD_PARTY_NOTICES](https://github.com/dunkean/neural-earth/blob/main/THIRD_PARTY_NOTICES.md)
- Terrain Diffusion alone: diffusion-model replacement for noise, streams terrain and climate data, uses CUDA on Windows/Linux, GeoTIFF export, can condition on an Azgaar full-JSON export (converted to elevation/temperature/precipitation GeoTIFFs) — [README](https://github.com/xandergos/terrain-diffusion), [paper](https://arxiv.org/abs/2512.08309)

#### ra100/planet-gen
- GPU procedural planet generator aimed at VFX: tectonic plates, terrain, biomes, Hadley-cell climate (latitude temperature, pressure-gradient wind with Coriolis and terrain deflection, rain shadows, continentality), weather-driven clouds; prebuilt Windows 10/11 binary; Vulkan/DX12/Metal; equirectangular EXR/PNG export, 16K = 32,768x16,384; Blender add-on — [README](https://github.com/ra100/planet-gen)
- 8K/16K exports run a bounded 2,048 px erosion pass upsampled onto full resolution; weather capped at 384 px per cube face — [README](https://github.com/ra100/planet-gen)
- A search summary reports its plates shader assigns pixels to the nearest plate by Voronoi and mantle convection is a future phase (i.e. not time-evolved tectonics) — [repo](https://github.com/ra100/planet-gen) (search-excerpt based, verify in code)

#### lplabuskes/procgen
- Seed to full globe on a hex/pentagon icosphere: plates/elevation, climate, rivers, lakes with climate feedback, biomes, resources, optional medieval settlements, trade and polities; 2D viewer, .npz save; stated goal is RPG procgen; setup instructions assume Python 3.13 via Homebrew — [README](https://github.com/lplabuskes/procgen)

#### Guy-Shalev/terrain-generator
- 2D map wrapping east-west with ocean at poles (not a sphere); plate boundary-derived relief, hotspots, erosion, wind-carried rain and rain shadows, lakes, meandering rivers, biomes, individual trees; 640x448 about 3 s, 3840x2160 a little over 2 min; Pygame viewer; exports 16-bit height and lake depth PNGs, biome/canopy PNGs, rivers JSON, rebuildable config — [README](https://github.com/Guy-Shalev/terrain-generator)

#### FreezeDriedMangos
- Plate terrain (inspired by Red Blob) plus dynamic air/ocean temperature, humidity, clouds, rain, wind, rivers, lakes, groundwater, day/night, seasons; ocean currents by a geometric gyre-assignment heuristic the author describes as unexplained in why it works for splitting — [README](https://github.com/FreezeDriedMangos/realistic-planet-generation-and-simulation)
- Author reports rendering bugs in the web build — [README](https://github.com/FreezeDriedMangos/realistic-planet-generation-and-simulation)

#### WorldEngine and platec
- Claims plate simulation, erosion, rain shadows, Holdridge life zones; saves protobuf or HDF5 plus PNG maps including "ancient map" style; v0.20.0 released 2025-11-18 (previous release 2016); recent commits are largely maintenance (dependency bumps, Python version drops) — [README](https://github.com/Mindwerks/worldengine), [releases](https://github.com/Mindwerks/worldengine/releases), [commits](https://github.com/Mindwerks/worldengine/commits)
- Precipitation in current source is simplex noise scaled by a temperature gamma curve, not wind transport — [precipitation.py](https://github.com/Mindwerks/worldengine/blob/master/worldengine/simulations/precipitation.py)
- Simulation modules are biome, erosion, humidity, hydrology (droplet watermap), icecap, irrigation, permeability, precipitation, temperature; no wind, current or season module is present — [simulations folder](https://github.com/Mindwerks/worldengine/tree/master/worldengine/simulations)
- Windows: README says the release .exe is out of date; pip/source install works via venv; latest release assets are a wheel and source tarball — [README](https://github.com/Mindwerks/worldengine)
- platec: C++ library returning heightmaps and related data, CMake build with Windows instructions, v1.4.3 on 2025-11-18 — [README](https://github.com/Mindwerks/plate-tectonics), [releases](https://github.com/Mindwerks/plate-tectonics/releases)

#### Undiscovered Worlds
- Global plus regional maps (about 1 km/px regional), monthly temperature/precipitation, climate zones, rivers, lakes, deltas, sea ice; "tectonic"/"non-tectonic" world styles with no described tectonic model; custom imports (2048x1025 PNG, land/sea/mountain/volcano maps) then computes climate, rivers, lakes; Windows — [blog](https://undiscoveredworlds.blogspot.com/2019/01/what-is-undiscovered-worlds.html), [Classic README](https://github.com/JonathanCRH/Undiscovered_Worlds_Classic)
- Known issues: imperfect climate, occasional lake problems, export failures/crashes, import artefacts — [Classic README](https://github.com/JonathanCRH/Undiscovered_Worlds_Classic)
- New globe version is "early experimental": no save/load or custom worlds, no regional maps, same seed not always same planet, occasional crashes; uses raylib/rlImGui — [README](https://github.com/JonathanCRH/Undiscovered_Worlds)

#### Azgaar, mapgen4, Red Blob planet, genworldvoronoi, Tectonics.js
- Azgaar: map creation/editing web app for writers and GMs; has heightmap template editor, heightmap image overlay/import, river editor; very actively developed — [README](https://github.com/Azgaar/Fantasy-Map-Generator), [docs/wiki](https://github.com/Azgaar/Fantasy-Map-Generator/tree/master/docs/wiki)
- Azgaar v1.90 added independent pole temperature controls and a tropical belt in temperature calculation — [release notes](https://github.com/Azgaar/Fantasy-Map-Generator/tree/master/docs/updates/v1.90.0)
- Azgaar exports cell data as GeoJSON for GIS — [GIS data export wiki](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/GIS-data-export)
- mapgen4: real-time paintable wilderness maps; its README says it aims to look pretty rather than realistic and carries an "unmaintained" badge — [README](https://github.com/redblobgames/mapgen4)
- 1843 planet: Voronoi sphere, random plates, boundary-motion mountains, random per-plate moisture (no wind/climate), rivers; a roughly one-week experiment with admitted mountain problems and a plate-boundary bug noted in 2022 — [article](https://www.redblobgames.com/x/1843-planet-generation/)
- genworldvoronoi: Go port/extension of 1843 with approximate global winds, precipitation, temperature; SVG/PNG/OBJ output; seasons listed as TODO; author notes generation is slow — [README](https://github.com/Flokey82/genworldvoronoi)
- Tectonics.js: browser 3D planet with crust age/density, subduction, plate formation, ridges; uses graphics shaders for speed; last push 2020 — [blog](http://davidson16807.github.io/tectonics.js/blog), [repo](https://github.com/davidson16807/tectonics.js)

#### ExoPlaSim route
- ExoPlaSim is maintained by a single developer in spare time — [README](https://github.com/alphaparrot/ExoPlaSim)
- Supported on Linux, macOS, Colab; Windows only via WSL; needs gcc/gfortran; conda OpenMPI >= 5.0.1 fails to compile it; no GPU support mentioned — [docs](https://exoplasim.readthedocs.io/en/latest/)
- web-exoplasim WebGPU engine (FP32): T21 (64x32), T42 (128x64), T63 (192x96), 5 or 10 layers; on RTX 2070 SUPER about 35 / 10 / 1.7 simulated days per second (CPU WASM: 2 / 0.5 / none); live, monthly and annual maps, Koppen and Pasta classes from 10-year averages, checkpoints, terrain import — [README](https://github.com/ryoung48/web-exoplasim)
- web-exoplasim caveats: experimental; slab ocean (no simulated ocean currents); GPU/Fortran long-term equivalence not established; Earth preset runs too warm and is not calibrated; too many Mediterranean-type zones; coarse grid; glacier formation incomplete — [README](https://github.com/ryoung48/web-exoplasim)
- koppenpasta: imports greyscale heightmaps as ExoPlaSim topography, outputs Koppen-Geiger, Holdridge, Pasta bioclimates, Whittaker etc. — [README](https://github.com/hersfeldtn/koppenpasta)
- Worldbuilding Pasta publishes a tutorial for ExoPlaSim (2021) and a global terrain construction guide that builds on the simulated climate (2023); the 2021 post notes low resolution and an apparent Mediterranean bias — [Part VI supplement](https://worldbuildingpasta.blogspot.com/2021/11/an-apple-pie-from-scratch-part-vi.html), [Part VIIc](https://worldbuildingpasta.blogspot.com/2023/03/an-apple-pie-from-scratch-part-viic.html)

#### Gleba (not open source, reference)
- Tectonic simulation producing orogenies and ocean features, global climate with yearly rainfall/temperature statistics, water movement with soil transport/erosion, lakes and inland seas; proof-of-concept v0.3.6 (v0.3.5 dated 2026-08-09); Windows and Linux binaries (about 232 MB Windows) — [itch page](https://calandiel.itch.io/gleba)

#### Capability matrix (derived from the sources above; Y = claimed, P = partial/simplified/heuristic, - = absent or not mentioned)

| Project | Time-evolved tectonics | Erosion | Wind | Currents | Seasons | Rivers/lakes | Sphere | GPU in simulation | Windows | Reusable licence |
|---|---|---|---|---|---|---|---|---|---|---|
| World Orogen | Y (Evolution) | Y | Y | Y | Y | Y | Y | - (see inference) | browser | GPL-3 |
| kgsherman | Y | P | Y | Y (Stommel) | Y (monthly) | P | Y | - | browser/Node | none |
| bjricketts world-gen | P/Y | Y | - | - | Y | Y | Y | - | Python (untested) | MIT |
| geoplanetary-sim | P (deep-time drift) | Y | Y | Y (Stommel) | - | Y | P (equirect grid with cross-pole handling) | - | Python | MIT |
| davudk | P (static plates) | Y | P (lat bands) | P | P (summer/winter) | Y | Y (cube-sphere option) | P (zoom detail) | browser | MIT |
| planet-gen | P | P | P | - (not claimed) | P (season slider) | - (not found) | Y | Y | binary | MIT |
| procgen | P | - (not mentioned) | - (not mentioned) | - | - | Y | Y | - | unverified | none |
| WorldEngine | Y (platec) | P | - | - | - | P | - (flat map) | - | pip/source | MIT |
| Undiscovered Worlds | - (style only) | - (not verified) | - (not described) | - (not described) | P (monthly data) | Y | new version only | - | Y | GPL-3 |
| web-exoplasim | - (climate only) | - | Y (GCM) | - (slab ocean) | Y | - | Y | Y (WebGPU) | browser | GPL-2 |
| Azgaar | - (not verified) | - | P (unverified) | - | - | Y | - (flat map) | - | browser | MIT |

### Inferences
- World Orogen's file tree and docs show GPU use for painting/display (v2/js/view/gpu-paint.js, GPU map tiles); I found no evidence of GPU compute for tectonics/climate/erosion in it, so it is presumably CPU JavaScript. Not a full code audit. ([repo](https://github.com/raguilar011095/planet_heightmap_generation))
- On an RTX 4070 Ti, web-exoplasim should run faster than the quoted 2070 SUPER figures. At the quoted T42 rate (10 days/s) a model year is under a minute, so multi-decade spin-ups are well within an hour or so. Not measured.
- ExoPlaSim/web-exoplasim climate resolution (at best 192x96, about 1.9 degrees) is coarse for RPG regional detail; downscaling is needed. Orogen's 1 degree climate grid has a similar issue, mitigated by per-region height correction.
- A 12 GB 4070 Ti is half the tested reference VRAM for Neural Earth's PyTorch path; the WebGPU NF4 path or the 99 MB base may be needed. Unverified.
- Azgaar's precipitation is, to my background knowledge, a simple latitude-wind cell sweep with no tectonics; I did not verify this from a primary source in this session.
- All "Y" entries mean "claimed by the author", not "realistic".

### Gaps
- No independent quality reviews found for any 2026 project; visual and physical plausibility must be checked by running them.
- Export formats for kgsherman beyond PNG, procgen beyond .npz, FreezeDriedMangos and Tectonics.js were not established.
- Licence terms of the Terrain Diffusion model weights were not read (check Hugging Face).
- GPU use of Gleba, Undiscovered Worlds not stated anywhere I read (assumed none).

## Which come closest to the requirements, and what gaps remain?

### Takeaway
World Orogen (GPL-3.0) is clearly the closest existing match: simulated tectonic history, seasonal climate with winds and currents, rivers/lakes, whole-planet export, runs in a Windows browser. The main gaps across the field are GPU-accelerated simulation, two-way coupling between tectonics, climate and erosion over geological time, validated climate realism, and regional-scale detail for RPG mapping.

### Cited Findings
- Orogen covers Evolution history, rivers/lakes, glaciers, seasonal climate, winds, currents and rich exports in one free browser tool — [README](https://github.com/raguilar011095/planet_heightmap_generation), [shared docs](https://github.com/raguilar011095/planet_heightmap_generation/blob/main/docs/shared.md)
- Orogen's own Earth benchmark: about half of land Koppen-correct — [shared docs](https://github.com/raguilar011095/planet_heightmap_generation/blob/main/docs/shared.md)
- Orogen Evolution is desktop-oriented and its Food layer is beta — [evolution docs](https://github.com/raguilar011095/planet_heightmap_generation/blob/main/docs/evolution.md)
- Downstream use of Orogen already exists: Neural Earth bundles it for neural zoom to tens of metres, with planned city/road integration — [Neural Earth](https://github.com/dunkean/neural-earth)
- Orogen's Import tool accepts equirectangular B/W heightmaps from any source and runs the full climate on them — [shared docs](https://github.com/raguilar011095/planet_heightmap_generation/blob/main/docs/shared.md)

### Inferences
- Suggested ranking against the brief:
  1. World Orogen: try first; reuse as-is for inspiration, or fork (GPL-3.0 obliges GPL for distributed derivatives).
  2. kgsherman/tectonics: technically very close (watchable tectonics, plate drawing, Stommel currents, Earth validation) but no licence; ask the author before forking.
  3. bjricketts/world-gen (MIT) and geoplanetary-simulator (MIT): permissive Python bases; the former is better documented about its error but lacks winds/currents; the latter has winds/currents but is brand new and apparently lacks seasons.
  4. davudk (MIT): strong on landforms, hydrology and map presentation (RPG-friendly); climate simpler.
  5. web-exoplasim/ExoPlaSim: best physics for wind and seasons, GPU, as an optional climate stage; not a terrain generator and no currents.
  6. Neural Earth / Terrain Diffusion: best route to regional detail on an NVIDIA GPU; VRAM and licensing caveats.
- Reuse components if building: platec (LGPL-3.0) for tectonics (2D, older method); GPlates for hand-directed plate histories; koppenpasta for classifications; Azgaar (MIT) as a downstream political/fantasy layer.
- Lowest-effort pipeline: generate in Orogen, export 16-bit equirectangular heightmap, optionally cross-check climate in web-exoplasim (it supports terrain import), refine detail with Terrain Diffusion, finish in Azgaar/Wonderdraft. Format compatibility between these steps has not been tested.
- Licence mixing: ExoPlaSim/web-exoplasim are GPL-2.0 and Orogen GPL-3.0; whether they can be combined in one program depends on whether the GPL-2.0 code is "or later" (not checked). Running them as separate tools exchanging files avoids the question.
- Remaining gaps worth building:
  - GPU compute for tectonics/erosion/climate at high resolution (only early or partial efforts: planet-gen, Ober3550, plate-player, web-exoplasim for atmosphere).
  - Climate-erosion-tectonics feedback through geological time at fine resolution.
  - A proper (even shallow-water or barotropic) ocean coupled to a GCM-class atmosphere.
  - Seamless planet-to-region zoom with consistent rivers (Neural Earth notes coastlines can move during neural refinement).
  - Standard GIS outputs: GeoTIFF is offered by world-gen and Terrain Diffusion; vector rivers by few (Guy-Shalev JSON, Azgaar GeoJSON).
  - Longevity: most strong candidates are under ten months old and appear single-author.

### Gaps
- No head-to-head comparison of outputs exists that I found; recommend a half-day hands-on trial of Orogen, kgsherman, world-gen and web-exoplasim.
- Orogen's contributor count, test coverage and code quality were not audited.
- Whether Orogen can be run headlessly for batch generation was not established.

## Non-open-source reference points

### Takeaway
Commercial terrain tools target local terrain erosion and art direction rather than planetary tectonics or climate, so they are finishing tools at most. GPlates, often grouped with them, is actually open source.

### Cited Findings
- Gaea (QuadSpinner): free Community edition (1024x1024 build limit, non-commercial) and one-time paid tiers listed at $99 / $199 / $299 (read via search excerpt) — [order page](https://quadspinner.com/Order/)
- World Machine: Windows 10+, one-time perpetual licence with a year of updates, free Basic edition for non-commercial use (read via search excerpt) — [purchase page](https://www.world-machine.com/purchase.php)
- GPlates is a desktop application for interactive plate-tectonics visualisation, with the pyGPlates Python library; GPL; Windows build instructions in repo — [GPlates](https://github.com/GPlates/GPlates)
- Gleba: free-to-download proof of concept without stated licence or source — [itch page](https://calandiel.itch.io/gleba)

### Inferences
- Gaea/World Machine could polish regional tiles cut from a planetary heightmap; they do not replace the planetary simulation.

### Gaps
- Wonderdraft price/licence not verified (it is, from background knowledge, a paid closed-source map-drawing tool).
- Gaea 3.0 release status (announced as expected production-ready by June 2026) and World Machine's current development activity not verified.
