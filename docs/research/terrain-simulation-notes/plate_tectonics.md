# Plate tectonics and resulting geology for procedural whole-planet terrain (research notes, December 2026)

## Key papers: Cortial et al. 2019 "Procedural Tectonic Planets", follow-ups, and open source implementations

### Takeaway
Cortial et al. 2019 is still the reference graphics method (kinematic plates plus procedural rules, then amplification), but I found no official code from the authors. Several community projects borrow from it; the most mature found are GPL-3.0 (World Orogen, Ticoel/Planet), so reusing their code has copyleft consequences.

### Cited Findings
- "Procedural Tectonic Planets" (Cortial, Peytavie, Galin, Guérin; Computer Graphics Forum 38(2), 2019) replaces expensive physical simulation with procedural approximations of subduction and collision acting on continental and oceanic crust; users steer plates, producing continents, oceanic ridges, mountain ranges and island arcs; a final step amplifies the coarse model with procedural or real-world elevation data. — [Wiley](https://onlinelibrary.wiley.com/doi/abs/10.1111/cgf.13614); author PDF: [LIRIS](https://perso.liris.cnrs.fr/eric.galin/Articles/2019-planets.pdf)
- Follow-up: "Real-time hyper-amplification of planets" (Peytavie, Cortial, Galin, Guérin; The Visual Computer, 2020) starts from low-resolution control maps (elevation, large water bodies, landform types) and applies controlled GPU subdivision rules to produce a hydrologically consistent planet with rivers and valleys; inputs may come from tectonic simulation, procedural generation or authoring. Listed as not open access. — [OpenAlex](https://api.openalex.org/works/doi:10.1007%2FS00371-020-01923-4), [catalogue abstract](https://katalog.lib.cas.cz/KNAV/EdsRecord/edsair,edsair.doi.dedup.....855e4c4c58423e469a844facd4c39993), [Springer](https://link.springer.com/article/10.1007/s00371-020-01923-4)
- Cortial's PhD at LIRIS (supervised by Guérin and Peytavie) was defended 12 November 2020. — [LIRIS](https://liris.cnrs.fr/en/node/9278)
- Subduction uplift as restated second-hand in a third-party GitHub design issue referring to "the paper": u(p) = u0 · f(d) · g(v) · h(z); f = piecewise cubic of distance to the front, max 1 at a control distance, 0 at r_s; g = v/v0 (relative plate speed); h = ((z_i − z_t)/(z_c − z_t))^2; then z(t+dt) = z(t) + u·dt. Values given there: u0 = 0.6 mm/yr, r_s = 1800 km, max erosion 0.03 km/Myr (the last two not explicitly attributed). The issue does not name Cortial itself. — [maloquacious/yaee #24](https://github.com/maloquacious/yaee/issues/24)

Community implementations / derivatives:

| Project | What it is | License | Maturity (as seen) | Link |
|---|---|---|---|---|
| World Orogen (raguilar011095/planet_heightmap_generation) | Browser JS; tectonic history, erosion, seasonal climate with Köppen, rocks/ores/gems; design doc cites Cortial 2019, Cordonnier 2016, Tzathas 2024 | GPL-3.0 (README: maps you make are yours, including commercial use) | 162 stars, 34 forks, 457 commits, 39 open issues | [repo](https://github.com/raguilar011095/planet_heightmap_generation), [design doc](https://raw.githubusercontent.com/raguilar011095/planet_heightmap_generation/main/plans/V2_TECTONIC_HISTORY_DESIGN.md) |
| Ticoel/Planet | Godot 4.7 .NET; Euler-pole plates, Airy isostasy, subduction, ridges, collisions, fracture/fusion on a 2,562-cell icosphere; GLSL compute climate; cites Cortial as starting model; README says code was written by Claude under a human's direction; docs partly French | GPL-3.0 | v1.0.5 dated 27 Nov 2026 | [repo](https://github.com/Ticoel/Planet) |
| kgsherman/tectonics | Browser; 100k-cell Fibonacci lattice + spherical Delaunay, per-plate rotating crust frames, hotspots as inputs, GDH1 ocean deepening, climate; CPU Web Workers. Cortial not mentioned | No license stated | 13 commits, 1 star | [repo](https://github.com/kgsherman/tectonics) |
| finnnosam/Planetary_Diffusion | Staged chain: plates 46 km / 250 Myr, landscape evolution 11.5 km / 30 Myr, ML meso refinement 2.9 km, Terrain Diffusion 90 m decoder (planned); cube-sphere grid and flexure packages; climate not built | No license stated | "Research code, under active development"; 150 commits, 1 star | [repo](https://github.com/finnnosam/Planetary_Diffusion) |
| robertoost/RNGalaxy | Simple C# tectonic planet (Fibonacci points, Voronoi plates, raised collision tiles) | not checked | small | [repo](https://github.com/robertoost/RNGalaxy) |

### Inferences
- With no license file, kgsherman/tectonics and Planetary_Diffusion should be treated as all rights reserved: read for ideas, do not copy code.
- For a personal RPG-map tool, GPL is harmless unless the tool is distributed; a clean-room implementation from the papers keeps licence freedom.
- World Orogen is the closest existing match to the whole project (tectonics to climate to export) and is the first thing the user should try before writing code.

### Gaps
- Full Cortial paper text was not read: the LIRIS PDF exceeded the fetch size limit, HAL blocked automated access, ResearchGate and the Eurographics digital library returned 403. The user (or an agent with download permission) should obtain the [LIRIS PDF](https://perso.liris.cnrs.fr/eric.galin/Articles/2019-planets.pdf) manually. Parameter tables, collision formula, ridge profile, rifting probability and timings are therefore unverified.
- UNVERIFIED, from model training memory only (check against the paper before use): time step about 2 Myr; ridge elevation about −1 km, abyssal plain about −6 km, trench about −10 km, max continental altitude about 10 km; collision influence distance about 4200 km; max plate speed about 100 mm/yr; oceanic damping about 0.04 mm/yr, continental erosion about 0.03 mm/yr, trench sediment fill about 0.3 mm/yr. Also from memory: the paper's method includes slab pull on rotation axes, discrete continental collision/terrane transfer, random plate rifting, and periodic global resampling to create new oceanic crust.
- I found no 2021–2026 peer-reviewed graphics paper that directly extends the Cortial tectonic model (searches were not exhaustive).
- Official author code: none found; this is absence of evidence only.

## Other approaches: PlaTec, particle/convection, static Voronoi heuristics, Tectonics.js, geodynamics codes

### Takeaway
Three practical tiers exist: static boundary-stress heuristics (hours to implement, no history), kinematic time-stepped plate simulation (PlaTec in 2D; Tectonics.js, Cortial-style on spheres), and research codes, of which only the surface-process ones (goSPL, fastscapelib, Badlands) and pyGPlates are plausibly useful; mantle convection (ASPECT) is overkill.

### Cited Findings
Static heuristics:
- Red Blob Games 1843 planet: random Voronoi regions as plate seeds, random-order flood fill, one drift vector per plate; boundaries classed converging/diverging and mapped by a land/ocean rule table to mountain, coastline or ocean; interior elevation interpolated from three distance fields. The author calls the 0.75 threshold arbitrary and noted in 2022 that bugs probably hurt results. — [article](https://www.redblobgames.com/x/1843-planet-generation/); code Apache-2.0 — [repo](https://github.com/redblobgames/1843-planet-generation)
- Andy Gainey (Experilous), 2014: relaxed, perturbed subdivided icosahedron (dual tiles); flood-filled plates with drift axis, drift rate, spin, type and base elevation; boundary relative motion split into pressure (perpendicular, signed) and shear (parallel); elevation rules per boundary type, with a subduction profile (low, rising to a range, falling to plate level) propagated inward by priority queue; also wind/heat/moisture and biomes. No licence on the page. — [mirrored post](https://enki2.tumblr.com/post/104104415794/procedural-planet-generation-20140930-by-andy)

PlaTec family (2D):
- PlaTec came from Lauri Viitanen's 2012 Metropolia (Helsinki) bachelor's thesis; thesis at urn.fi/URN:NBN:fi:amk-201204023993. Original SourceForge project is LGPLv2. — [SourceForge](https://sourceforge.net/projects/platec/), [Mindwerks repo](https://github.com/Mindwerks/plate-tectonics)
- Maintained fork Mindwerks/plate-tectonics: C++ with Python bindings (Python 3.9+), Haskell bindings; LGPL-3.0; 745 commits; API takes width and height. — [repo](https://github.com/Mindwerks/plate-tectonics)
- Mindwerks/pyplatec is LGPL-2.1 and archived since 30 March 2025, superseded by plate-tectonics. — [repo](https://github.com/Mindwerks/pyplatec)
- WorldEngine (MIT; v0.20.0; 977 commits; Python 3.9–3.14; Windows exe "out of date") uses pyplatec for plates as the first phase of world generation. — [repo](https://github.com/Mindwerks/worldengine)
- Forum-reported thesis runtimes on a Pentium 4: 8–15 s at 128², 70–140 s at 512², 300–480 s at 1024² (secondhand). — [GameDev.net thread](https://www.gamedev.net/forums/topic/623145-terrain-generation-with-plate-tectonics/)

Other generators:
- weigert/SimpleTectonics: C++17 clustered-convection plate simulation with some GPU shaders (sediment cascade, heat diffusion, subduction heatmaps); MIT; 42 commits, 24 stars; README does not say whether planar or spherical. — [repo](https://github.com/weigert/SimpleTectonics)
- Tectonics.js (davidson16807): tracks oceanic crust age; age sets density, dense crust subducts, gaps fill with new ridge crust; version 2.0 (2017) moved to a framework the author describes as the one geophysicists use. — [blog](https://davidson16807.github.io/tectonics.js/blog), [v2 post](https://davidson16807.github.io/tectonics.js/2017/09/16/version2.html)
- Tectonics.js licence: repo shows CC-BY-4.0 (1,755 commits, 38 open issues) — [repo](https://github.com/davidson16807/tectonics.js); the blog's About page states both CC non-commercial 2.0 and CC-BY 4.0 — [blog](https://davidson16807.github.io/tectonics.js/blog) (conflict).

Research codes:
- pyGPlates: GPL-2.0; installable on Windows via pip or conda; wheels for CPython 3.8–3.13 in 1.0.0. It is the scripting library of GPlates plate reconstruction. — [PyPI](https://pypi.org/project/pygplates/), [docs](http://www.gplates.org/docs/pygplates/pygplates_getting_started.html), [conda-forge](https://anaconda.org/conda-forge/pygplates)
- goSPL: global, parallel finite-volume landscape and basin evolution on unstructured meshes (claimed tens of millions of nodes); GPL-3.0-or-later; PyPI/conda/Docker; about 1,236 commits, 93 stars. — [repo](https://github.com/Geodels/gospl), [JOSS paper](https://joss.theoj.org/papers/10.21105/joss.02804.pdf) (an old 0.1.1 PyPI page mentioned LGPL — [PyPI](https://pypi.org/project/gospl/0.1.1))
- goSPL on Windows requires WSL; install by mamba from the geodels channel. — [install docs](https://gospl.readthedocs.io/en/latest/getting_started/installConda.html)
- goSPL tectonic inputs: time-windowed vertical uplift/subsidence rate maps (`upsub`, m/yr); optional horizontal displacement (`hdisp`), on global meshes via semi-Lagrangian interpolation at the end of each tectonic interval; global flexure via spherical harmonics (pyshtools). It does not model the cause of the forcing. — [tectonics tech guide](https://gospl.readthedocs.io/en/latest/tech_guide/tecto.html)
- Badlands: Python long-term surface evolution (source to marine) model; LGPL-3.0 (page also reports other licence files); 531 commits, 204 stars; PyPI and Docker. — [repo](https://github.com/badlands-model/badlands)
- Fastscapelib: C++/Python toolkit of landscape evolution algorithms; GPL-3.0. — [repo](https://github.com/fastscape-lem/fastscapelib)
- ASPECT: finite-element mantle convection / lithosphere deformation code built on deal.II; GPL-2.0-or-later. — [repo](https://github.com/geodynamics/aspect)

### Inferences
- Recommended core: a kinematic, time-stepped spherical plate model (Cortial / World Orogen style). Static heuristics give plausible ranges but no ocean-age pattern, old sutures, passive-margin shelves or hotspot chains with consistent history.
- PlaTec is a flat rectangular simulator as far as its API shows, so it is poorly suited to a whole sphere (seam and pole distortion). Useful for study or regional maps only.
- ASPECT is overkill: it solves the physics that drive plates, at high cost, and does not directly give map-quality topography.
- goSPL is the one research code that could slot in as an offline "erosion and sedimentation" stage fed by the user's own uplift and displacement maps, at the cost of WSL, CPU/MPI execution and GPL.
- pyGPlates is useful if the user wants Euler-rotation utilities or to compare against Earth reconstructions; it does not generate tectonics or terrain by itself.

### Gaps
- Viitanen thesis text was not retrieved; exact collision/subduction rules unverified.
- Windows support for ASPECT, Badlands and fastscapelib was not stated on pages read.
- No dedicated "particle/voxel" 3D tectonics generator of notable maturity was found beyond SimpleTectonics (clustered convection); search for this was limited.

## How tectonic output produces mountains, trenches, arcs, rifts, shelves, hotspots, rock types and elevation

### Takeaway
Kinematic models create features by rules keyed to boundary type, crust type, crust age and distance to the boundary; the best open design found (World Orogen v2) records geological history (belts, ages, crust types) and synthesises heights afterwards, which also yields rock types.

### Cited Findings
- World Orogen v2: about 40k-cell sim mesh (100–120 km spacing); plates have Euler pole, angular speed, birth/death, parent, and their own raster of crust; per step, unclaimed cells become new ocean crust, single claims are owned, multiple claims resolve as subduction or collision; then hotspots, collisions, arcs, rifting, back-arc seas, subduction initiation; subduction drives most motion. — [design doc](https://raw.githubusercontent.com/raguilar011095/planet_heightmap_generation/main/plans/V2_TECTONIC_HISTORY_DESIGN.md)
- Same doc, mountains: records belts (type, intensity, start/end age, strike) not heights; belt reach grows with absorbed convergence; cratons block belts; synthesis lays ridges parallel to the front with type-specific cross sections; mean height decays about 5 m/Myr, peaks 8 m/Myr; ridge noise at about a quarter of belt relief stretched along strike, attached to the moving crust. — [design doc](https://raw.githubusercontent.com/raguilar011095/planet_heightmap_generation/main/plans/V2_TECTONIC_HISTORY_DESIGN.md)
- Same doc, other features: ocean depth from half-space cooling of crust age plus abyssal hills and trenches, ocean mean age feeding global sea level; shelves taper toward the coast with width by margin class; island arcs form after 1000 km of slab, volcanoes within 130 km of the volcanic front; rifts cut cratons with near-straight edges and transform steps, shoulders decaying over 400 Myr, failed arms as troughs. — [design doc](https://raw.githubusercontent.com/raguilar011095/planet_heightmap_generation/main/plans/V2_TECTONIC_HISTORY_DESIGN.md)
- Same doc, hotspots and rock/crust: plumes fixed in mantle frame erupt large igneous provinces and stamp age-progressive volcanoes on overriding plates; island if edifice height minus age-derived sea depth minus erosion is above sea level; crust classes ocean, continent, craton, arc, LIP, plus thickness, orogeny, margin class (leading/trailing/passive), terrane and hotspot data. — [design doc](https://raw.githubusercontent.com/raguilar011095/planet_heightmap_generation/main/plans/V2_TECTONIC_HISTORY_DESIGN.md)
- World Orogen reports rocks, ores and gems left by history; its geology tests cover bauxite, peat, salt, enriched copper, opal, turquoise. — [repo](https://github.com/raguilar011095/planet_heightmap_generation)
- Ocean age–depth: Parsons & Sclater (1977): depth about 2500 + 350·sqrt(t) m for t = 0–70 Ma; older floor flattens as about 6400 − 3200·exp(−t/62.8) m (t in Ma, unit inferred). — [Wikipedia](https://en.wikipedia.org/wiki/Seafloor_depth_versus_age), [Parsons & Sclater PDF](https://topex.ucsd.edu/geodynamics/parsons_sclater77.pdf)
- A later half-space fit is 2654 + 323·sqrt(t) m; old seafloor is shallower than pure half-space cooling predicts. — [Korenaga](https://people.earth.yale.edu/sites/default/files/korenaga08b.pdf)
- GDH1 (Stein & Stein 1992) is a widely used alternative; used by kgsherman/tectonics and by Müller et al. ocean-basin bathymetry work. — [Nature](https://www.nature.com/articles/359123a0.pdf), [EarthByte](https://www.earthbyte.org/age-and-bathymetry-of-the-worlds-ocean-crust-for-the-last-140-million-years/), [kgsherman](https://github.com/kgsherman/tectonics)

### Inferences (design suggestions, not sourced facts)
- Feature rules: ocean–continent convergence gives trench offshore plus volcanic cordillera inland; ocean–ocean gives trench plus arc (older, denser plate subducts); continent–continent gives wide high belt/plateau and suture; divergence gives continental rift, then young ocean with ridge; transform gives little relief; passive margins (rifted, no boundary) get broad shelves, active margins narrow ones.
- Rock-type lookup from history: oceanic crust = basalt/gabbro with pelagic sediment thickening with age; arcs = andesite and granitoid roots; continental collision = metamorphics and exposed granite in deeply eroded old belts; cratons = granite/gneiss; stable low basins and shelves = sandstone, shale, limestone (limestone favoured in warm shallow seas, evaporites in arid closed rift basins); hotspots/LIPs = basalt. Use rock type to set erodibility in the erosion stage (and karst on limestone).
- Isostasy: simplest useful form is Airy, elevation proportional to crustal thickness times (1 − rho_crust/rho_mantle), roughly 0.15–0.2 km of surface per km of added crust; apply as a thickness field so erosion causes rebound. Add flexural smoothing later (goSPL shows a global spherical-harmonic approach).

### Gaps
- GDH1 coefficients not verified by fetch. UNVERIFIED from memory: d = 2600 + 365·sqrt(t) m for t < 20 Ma; d = 5651 − 2473·exp(−0.0278·t) m for t >= 20 Ma.
- No open source library dedicated to deriving rock/lithology maps from procedural tectonics was found, and no peer-reviewed procedural lithology model was searched in depth.
- I did not read the full list of rock types World Orogen assigns (the design-doc summary did not include it); inspect its source.
- World Orogen findings come from summaries of its design document, which describes intent and may differ from shipped code.

## Sphere discretisations and distortion

### Takeaway
Use quasi-uniform grids, not latitude-longitude: Fibonacci+Delaunay (simplest unstructured sim mesh), icosphere (hierarchical hex-like neighbours), or cube sphere (best for GPU textures and tiled detail); HEALPix is the choice if exact equal area matters.

### Cited Findings
- Hardin, Michaels & Saff survey: Fibonacci, HEALPix, cubed-sphere and radial icosahedral point sets are all quasi-uniform. — [arXiv 1607.04590](https://arxiv.org/pdf/1607.04590)
- Same paper: HEALPix is an exactly equal-area, iso-latitude, 4-sided, hierarchical pixelisation (12 base pixels); numerically its mesh ratio is bounded by 1. — [arXiv 1607.04590](https://arxiv.org/pdf/1607.04590)
- Same paper: radially projected icosahedral points (N = 10k²+2) are not equidistributed; density is higher near the 12 vertices and lower at face centres; Voronoi cells are 12 pentagons plus hexagons of varying size; mesh ratio bounded about 0.86 (lower is better). — [arXiv 1607.04590](https://arxiv.org/pdf/1607.04590)
- Same paper: radially projected cubed-sphere points are not asymptotically uniform in area; mesh ratio converges to about 1. It also presents an area-preserving icosahedral variant with mesh ratio about 0.74, and equal-area octahedral points about 0.92. — [arXiv 1607.04590](https://arxiv.org/pdf/1607.04590)
- Same paper: Fibonacci points are numerically asymptotically equal area, with visible spiral structure. — [arXiv 1607.04590](https://arxiv.org/pdf/1607.04590)
- Area-preserving cube-to-sphere mappings have been published. — [Roşca & Plonka](https://na.math.uni-goettingen.de/pdf/cubsphere3.pdf)
- Practice: Fibonacci + spherical Delaunay is used by kgsherman/tectonics (100k cells) — [repo](https://github.com/kgsherman/tectonics); icosphere by Ticoel/Planet — [repo](https://github.com/Ticoel/Planet); cube-sphere grid by Planetary_Diffusion — [repo](https://github.com/finnnosam/Planetary_Diffusion); cube-map index for nearest-cell lookup by World Orogen — [design doc](https://raw.githubusercontent.com/raguilar011095/planet_heightmap_generation/main/plans/V2_TECTONIC_HISTORY_DESIGN.md)

### Inferences
- Suggested split: tectonics on 40k–200k cells (Fibonacci or icosphere, precomputed neighbours); resample to six cube-face rasters (equi-angular warp to reduce area distortion) for GPU erosion, climate and amplification; export regional RPG maps by local azimuthal or conformal reprojection from the sphere.
- Arithmetic: Earth surface is about 510 million km²; 40k cells ≈ 113 km spacing, 650k ≈ 28 km, 10M ≈ 7 km; six 4096² cube faces ≈ 100M cells ≈ 2.3 km. A few float fields at 100M cells fit in 12 GB only with care; tiling is needed below about 1–2 km globally.
- Cube-face seams and the 8 corners need explicit neighbour handling for flow routing; unstructured meshes avoid seams but have less coherent GPU memory access.
- Rigid plate motion on a fixed grid blurs or aliases crust; storing crust per plate in its rotating frame (World Orogen, kgsherman) avoids repeated resampling.

### Gaps
- No source found comparing these grids specifically for terrain/flow routing.
- Maintained library choices (healpy on Windows, SciPy SphericalVoronoi, Google S2, H3) were not researched or licence-checked.

## From coarse tectonics to detailed elevation: uplift, erosion, noise, exemplar and ML amplification

### Takeaway
The most practical chain is: tectonics yields uplift, rock and age maps; stream-power erosion (iterative or analytic) builds drainage-consistent relief; then amplification by controlled noise/subdivision, or by Terrain Diffusion (MIT code and weights, runs in about 2 GB VRAM) conditioned on the coarse map.

### Cited Findings
- Cordonnier et al. 2016 combines an uplift map with stream-power fluvial erosion, building a stream graph over the domain and converting it to elevation; presented as the first graphics method combining uplift and hydraulic erosion. — [Wiley](https://onlinelibrary.wiley.com/doi/10.1111/cgf.12820)
- Tzathas, Gailleton, Steer & Cordonnier (Eurographics 2024): analytical stream-power solutions with a multigrid-accelerated iterative process, plus landslide and hillslope terms. — [Eurographics](https://diglib.eg.org/items/0a412929-2e29-4bcb-a597-1a4b2cc558e2), [INRIA page](http://www-sop.inria.fr/reves/Basilic/2024/TGSC24/) (page offers PDF and example data; no code or licence stated)
- Cortial hyper-amplification: GPU controlled subdivision from coarse control maps to hydrologically consistent detail. — [catalogue abstract](https://katalog.lib.cas.cz/KNAV/EdsRecord/edsair,edsair.doi.dedup.....855e4c4c58423e469a844facd4c39993)
- Terrain Diffusion / InfiniteDiffusion (Goslin; listed as SIGGRAPH 2026): sliding-window diffusion giving seed-consistent random access to unbounded terrain; hierarchy of coarse planetary model (about 23 km/px), latent core model (90 m), consistency decoder; trained on MERIT DEM land + ETOPO1 bathymetry + WorldClim climate. — [arXiv 2512.08309](https://arxiv.org/html/2512.08309)
- Reported on RTX 3090 Ti: first 512×512 tile about 1.4–1.7 s, neighbour about 0.65 s, peak VRAM about 2.2 GB fp32 / 1.8 GB half. — [arXiv 2512.08309](https://arxiv.org/html/2512.08309)
- Conditioning: hand-drawn or procedural coarse maps with per-channel noise controlling influence; core model conditions on coarse elevation statistics plus temperature, temperature variability, precipitation, precipitation seasonality. Paper reports equal-area style tiling with longitude stretched by latitude. Limitations include artifacts at T=2 and inefficient scattered point queries. — [arXiv 2512.08309](https://arxiv.org/html/2512.08309)
- Repo: code MIT (copyright Alexander Goslin 2025); 30 m and 90 m checkpoints (coarse maps 7.7 km and 23 km); TIFF conditioning from `heightmap.tif` in metres plus optional climate rasters (missing ones filled with Perlin noise); `--snr` controls refinement strength; includes Azgaar JSON to GeoTIFF converter; NVIDIA CUDA strongly recommended; separate CUDA setup steps for Windows or Linux. — [repo](https://github.com/xandergos/terrain-diffusion), [LICENSE](https://github.com/xandergos/terrain-diffusion/blob/master/LICENSE)
- 90 m model weights are labelled MIT on Hugging Face, trained on MERIT DEM. — [Hugging Face](https://huggingface.co/xandergos/terrain-diffusion-90m)
- Planetary_Diffusion is attempting exactly the tectonics → landscape evolution → ML meso (2.9 km) → Terrain Diffusion chain, unfinished. — [repo](https://github.com/finnnosam/Planetary_Diffusion)

### Inferences
- RTX 4070 Ti (12 GB) comfortably exceeds the reported VRAM; speed should be the same order as the 3090 Ti figures but was not benchmarked.
- Recommended chain: (1) tectonics: uplift rate, crust thickness, ocean age, lithology; (2) base elevation: isostasy + age–depth + boundary profiles + along-strike ridge noise; (3) stream-power erosion on 2–10 km cube-sphere grid with uplift and rainfall from climate, lake handling by depression routing; (4) regional amplification to 30–90 m with Terrain Diffusion or hydrology-aware subdivision.
- Resolution gap: Terrain Diffusion takes 7.7–23 km coarse input and regenerates mid-scale structure, so rivers/ridges from a finer erosion pass may not be preserved; rivers and lakes may need re-derivation or enforcement after ML amplification. Test with low noise settings.
- Because the model learned Earth's present statistics, it will not by itself respect lithology or tectonic history beyond what the coarse elevation/climate channels convey.
- Exemplar-based amplification (patching real DEM exemplars by landform type, as the Cortial abstract mentions "real-world elevation data") is a non-ML alternative; requires checking DEM data licences.

### Gaps
- MERIT DEM licence terms not verified (from memory it is dual non-commercial CC BY-NC / ODbL, UNVERIFIED); check before commercial use of derived weights or exemplars.
- No evidence read that Terrain Diffusion guarantees river connectivity or lakes.
- Terrain Diffusion performance on RTX 4070 Ti and whole-planet export time not found. The arXiv read covered roughly the first 100k characters (v1).
- Other open terrain diffusion/amplification models were not surveyed beyond forks and Planetary_Diffusion.
- Cordonnier 2016 timings not retrieved (PDF too large / mirror refused).

## GPU-friendliness

### Takeaway
Raster-style per-cell work (noise, subdivision, erosion, climate fields, diffusion inference) maps well to the 4070 Ti; plate bookkeeping and exact flow routing are naturally graph algorithms best written first on the CPU, which is fast enough at tectonic resolution.

### Cited Findings
- GPU-Gang/WebGPU-Erosion-Simulation: compute-shader stream-power erosion with a parallel approximation of drainage area; BSD-3-Clause; about 40 FPS at 4.5k textures, 80+ FPS on 1201×1201 Himalaya data (hardware not stated in summary). — [repo](https://github.com/GPU-Gang/WebGPU-Erosion-Simulation)
- Underlying method: Large-scale Terrain Authoring through Interactive Erosion Simulation (ACM TOG), iterative parallel drainage-area approximation with GLSL compute shaders. — [ACM](https://dl.acm.org/doi/10.1145/3592787)
- Other GPU hydraulic erosion code: [bshishov/UnityTerrainErosionGPU](https://github.com/bshishov/UnityTerrainErosionGPU) (shallow water + thermal), [mate-h/bevy_erosion](https://github.com/mate-h/bevy_erosion) (Rust/WGSL particles), [daveaddams91-dev/terrain-erosion-engine](https://github.com/daveaddams91-dev/terrain-erosion-engine) (WebGPU, MIT per search summary). Licences of the first two not checked.
- Particle-based GPU erosion can have race conditions from concurrent writes to the height buffer. — [Galin Heightfield docs](https://perso.liris.cnrs.fr/eric.galin/Doc/Heightfield/class_g_p_u_hydraulic_erosion_particle.html)
- Cortial hyper-amplification runs on GPU interactively. — [catalogue abstract](https://katalog.lib.cas.cz/KNAV/EdsRecord/edsair,edsair.doi.dedup.....855e4c4c58423e469a844facd4c39993)
- CPU tectonics is already tractable: World Orogen's 600 Myr history takes 26 s in Node / 33 s in Chrome; terrain synthesis at 2.5M cells fell to 0.6 s per frame in Node; carving about 2.6 s at 2.5M; WebGPU terrain was deferred. — [design doc](https://raw.githubusercontent.com/raguilar011095/planet_heightmap_generation/main/plans/V2_TECTONIC_HISTORY_DESIGN.md)
- Ticoel/Planet runs climate in GLSL compute shaders with CPU fallback checked against CPU results. — [repo](https://github.com/Ticoel/Planet)
- Terrain Diffusion inference is CUDA-accelerated and low VRAM. — [arXiv](https://arxiv.org/html/2512.08309), [repo](https://github.com/xandergos/terrain-diffusion)
- goSPL is described as parallelised Python; no GPU support mentioned on the repo page. — [repo](https://github.com/Geodels/gospl)

### Inferences
- High GPU value: erosion, thermal erosion, noise/subdivision, distance fields (jump flooding), per-cell climate, ML inference. Medium: per-cell plate ownership and crust advection (parallel lookups into per-plate rasters). Low priority: plate events (rifting, collision, terrane transfer, connected components), priority-flood depression filling and river graph extraction (GPU possible but harder).
- Since run time is not a priority, start tectonics in Python (NumPy/Numba) or C++/Rust on CPU and move only erosion and amplification to GPU (CUDA via Taichi/Warp/PyTorch, or wgpu compute). These toolkit suggestions were not researched or licence-checked.
- Native Windows works for browser tools, Godot, pyGPlates and likely Terrain Diffusion; goSPL needs WSL.

### Gaps
- No open source GPU implementation of planet-scale spherical stream-power erosion was found (the demos above are planar heightfields); seam-aware cube-sphere adaptation would be original work.
- Fastscapelib GPU support: not mentioned on its repo page.
- Research budget: this pass used more searches than planned but did not read the Cortial, Cordonnier 2016 or Viitanen full texts; treat algorithm-level detail for those as incomplete.
