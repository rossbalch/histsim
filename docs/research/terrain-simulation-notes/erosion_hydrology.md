# Erosion and hydrology simulation for procedural whole-planet terrain (research notes, 4 December 2026)

## 1. Stream power erosion with tectonic uplift: methods, GPU versions, open code, licences

### Takeaway
Stream power with uplift is the right core process for km-scale planetary terrain. Usable code exists as fastscapelib (GPL-3.0, CPU), Schott's StreamPowerErosion (MIT, GPU), FastFlow/FastFlowX (CUDA, Inria non-commercial licence), PyFastFlow (CeCILL 2.1, experimental) and goSPL (GPL-3.0, global, WSL on Windows).

### Cited Findings

Foundations
- Braun & Willett 2013 (Geomorphology 180-181:170-179) is titled as "a very efficient O(n), implicit and parallel method" for the stream power equation; it is cited as such in [Tzathas et al. 2024, reference BW13](http://www-sop.inria.fr/reves/Basilic/2024/TGSC24/Analytical_Terrains_EG.pdf).
- Cordonnier et al. 2016 (CGF 35(2):165-175) generates large terrains from a user-painted uplift map by building a stream graph over the domain and applying the stream power equation; it extends the earlier method to handle water flowing from lakes (abstract level only, via search) — [HAL](https://hal.archives-ouvertes.fr/hal-01262376), [Purdue PDF](https://www.cs.purdue.edu/homes/bbenes/papers/Cordonier16CGF.pdf).

Fastscapelib
- C++/Python library of landscape evolution algorithms, GPL-3.0 — [GitHub](https://github.com/fastscape-lem/fastscapelib). GitHub API shows last push 2 November 2026 — [API](https://api.github.com/repos/fastscape-lem/fastscapelib).
- Grid types: 1-D profile; 2-D raster (Python bindings support only 8-neighbour connectivity); triangular mesh (user supplies triangles; supports variable resolution and planetary domains without boundaries); HEALPix grid on the sphere for planetary simulations. HEALPix grid is available only on Linux and macOS (built by default in conda-forge packages, not PyPI) — [grid guide](https://fastscapelib.readthedocs.io/en/latest/guide_grids.html).
- Closed depressions are resolved either with an explicit basin graph or with priority-flood, in a grid-agnostic design (from search summary of project pages) — [docs](https://fastscapelib.readthedocs.io/en/latest/), [roadmap mirror](https://github-wiki-see.page/m/fastscape-lem/fastscapelib/wiki/Roadmap).

Schott et al. (GPU)
- "Large-scale Terrain Authoring through Interactive Erosion Simulation" (ACM TOG 2023) — [paper](https://dl.acm.org/doi/full/10.1145/3592787).
- Code: StreamPowerErosion, MIT licence, CMake, README says it compiles on Windows or Linux; clone with `--recursive`. Implements continuous stream power erosion with a painted uplift map reaching dendritic equilibrium — [GitHub](https://github.com/H-Schott/StreamPowerErosion). Last push 17 September 2026 — [API](https://api.github.com/repos/H-Schott/StreamPowerErosion).
- Companion: "Terrain Amplification using Multi-scale Erosion" code, MIT, C++/OpenGL 4.3+ compute shaders, Windows or Linux via CMake; passes named erosion, thermal and deposition, alternated with x2 upsampling — [GitHub](https://github.com/H-Schott/MultiScaleErosion).

Tzathas et al. 2024 analytical solution
- Computer Graphics Forum 43(2), DOI 10.1111/cgf.15033. Takes initial terrain, uplift map and a time t and outputs eroded terrain at t without time stepping; river network still needs iteration, accelerated by a multigrid-like scheme or an optimisation that preserves the initial drainage; adds hillslope and thermal terms — [author PDF](http://www-sop.inria.fr/reves/Basilic/2024/TGSC24/Analytical_Terrains_EG.pdf).
- Timings (Table 2) at 512 / 1024 / 2048 grid: multigrid analytical 1.79 / 8.18 / 33.65 s; fixed-point 7.85 / 70.89 / 538.71 s; time-stepping simulation 55.52 / 556.42 / 4799.44 s; optional optimisation 0.94 / 4.10 / 16.61 s — [same PDF](http://www-sop.inria.fr/reves/Basilic/2024/TGSC24/Analytical_Terrains_EG.pdf).
- Authors note GPU stream power simulations (Schott) may be faster in some cases, but use explicit time stepping (small cells force many iterations) and, lacking depression handling, trap water in local minima, so erosion without uplift stays local — [same PDF](http://www-sop.inria.fr/reves/Basilic/2024/TGSC24/Analytical_Terrains_EG.pdf).
- Stated limitations: lack of time consistency at large t; adding sediment deposition or a slope exponent n other than 1 "might prove challenging" — [same PDF](http://www-sop.inria.fr/reves/Basilic/2024/TGSC24/Analytical_Terrains_EG.pdf).

FastFlow / FastFlowX / PyFastFlow (GPU flow and depression routing)
- Jain et al., CGF 2024: O(log n) flow routing and O(log² n) depression routing on GPU; under 55 ms up to 4096² on an RTX A6000 (48 GB); 5x faster flow routing than earlier GPU work and 34-52x faster depression routing than a parallel CPU method at 1024²; scaling tested to 8192²; depression-routing advantage narrows at the largest sizes — [paper](https://www-sop.inria.fr/reves/Basilic/2024/JKGFC24/FastFlowPG2024_Author_Version.pdf).
- Limitations: single flow direction only; the implicit fluvial erosion algorithm assumes linear slope dependence (n = 1) — [paper](https://www-sop.inria.fr/reves/Basilic/2024/JKGFC24/FastFlowPG2024_Author_Version.pdf). Domain treated is a 2D regular grid — [paper](https://www-sop.inria.fr/reves/Basilic/2024/JKGFC24/FastFlowPG2024_Author_Version.pdf).
- Original code uses PyTorch + CUDA kernels; README lists NVIDIA GPU, Visual Studio 2022 on Windows, CUDA 12.4, conda — [README](https://gitlab.inria.fr/landscapes/fastflow/-/blob/main/README.md).
- Licence: Inria custom licence, research/evaluation, non-commercial only — [LICENSE.md](https://gitlab.inria.fr/landscapes/fastflow/-/blob/main/LICENSE.md). This is source-available, not OSI open source.
- FastFlowX (repo created July 2026) is the maintained successor; PyTorch CUDA extension compiled at install (`pip install fastflowx --no-build-isolation`), MSVC listed for Windows, tested only on Debian + H100; API includes `fill_depressions` and `drainage_area` — [README](https://gitlab.inria.fr/landscapes/fastflowx/-/blob/main/README.md). Same style of Inria non-commercial licence — [LICENSE](https://gitlab.inria.fr/landscapes/fastflowx/-/blob/main/LICENSE).
- PyFastFlow (TopoToolbox organisation): Python/Taichi (some parts CuPy-only), implements the Jain et al. routing, stream and multiple-flow accumulation, Cordonnier basin carve/jump, GraphFlood hydraulics, stream power erosion; labelled experimental with API subject to change; D4/D8 grids with periodic boundaries; CeCILL 2.1; README does not mention Windows — [GitHub](https://github.com/TopoToolbox/pyfastflow).

goSPL
- GPL-3.0 global-scale landscape and basin evolution model on unstructured meshes (tens of millions of nodes), with orographic rainfall, marine sediment transport and stratigraphy, optional flexural isostasy, and (per README) near-surface hydrology, weathering, soil and glacial erosion — [GitHub](https://github.com/Geodels/gospl). Last push 4 December 2026 — [API](https://api.github.com/repos/Geodels/gospl).
- Install via conda/mamba (`mamba create -n gospl -c geodels -c conda-forge gospl`); depends on PETSc 3.21, OpenMPI 4, Python 3.11-3.12; Windows 10/11 only through WSL — [install docs](https://gospl.readthedocs.io/en/latest/getting_started/installConda.html).

### Inferences
- For this project the most practical route is probably an own GPU solver (PyTorch/CUDA, Taichi or compute shaders) following the published algorithms: implicit stream power (n = 1) + pointer-jumping accumulation + Cordonnier-style depression routing. Algorithms can be reimplemented even where the reference code licence is restrictive (not legal advice).
- Licence mix matters if the generator is ever distributed: GPL-3.0 (fastscapelib, goSPL, RichDEM, TopoToolbox) imposes copyleft on linked derivative programs; MIT (Schott repos, Landlab) does not; Inria FastFlow/glacial code bars commercial use. Generated maps used for personal RPG inspiration are a different question from distributing code; if maps are to be sold, check the Inria "research and/or evaluation only" wording.
- The analytical method is attractive for regional "instant mountains" but fits poorly as the main planet time loop, where plate motion changes uplift over time and deposition is wanted.
- goSPL is the closest existing "whole-planet" model and could serve as a reference or even the engine (CPU/MPI under WSL, no GPU use mentioned in the sources read).

### Gaps
- No official code repository for Tzathas et al. 2024 was found; a few third-party reimplementations appear in search only. Hardware for its timing table was not extracted.
- Cordonnier 2016 full text could not be fetched (file too large); lake-overflow details not verified from the primary source.
- Schott repos: OpenGL version, grid resolution and VRAM use of StreamPowerErosion not stated in the README. Not built or tested on Windows here.
- FastFlowX on Windows is claimed possible (MSVC) but listed as tested only on Linux; RTX 4070 Ti performance unmeasured.
- Newer (2025-2026) stream power papers with deposition on GPU were not systematically surveyed.

## 2. Hydraulic and thermal erosion on GPU: suitability at planet vs regional scale

### Takeaway
Water-explicit methods (virtual pipes, droplets) are for small-extent detail; at km cells use stream power plus simple hillslope/thermal terms, then apply hydraulic or particle methods only in regional refinement.

### Cited Findings
- Tzathas et al.: methods simulating hydraulic erosion handle water dynamics explicitly, but the resulting numerical constraints limit them to smaller spatiotemporal extents, and scaling their results up reduces plausibility; stream power laws abstract water as drainage area and cover much longer time spans, coupling with uplift to form mountain ranges — [paper, section 2](http://www-sop.inria.fr/reves/Basilic/2024/TGSC24/Analytical_Terrains_EG.pdf).
- The virtual-pipes method is described as high-performance and well suited to GPU parallelism, and later work extends it to multi-layered 3D terrain (search summary) — [Eurographics library](https://diglib.eg.org/server/api/core/bitstreams/184c50f6-f7d5-4fce-b44a-15afd6507d1e/content).
- Vanek et al. 2011 introduced adaptive GPU tiling to address scalability problems of earlier GPU erosion (search summary) — [PDF](https://www.cs.purdue.edu/homes/bbenes/papers/Vanek11CaG.pdf).
- soillib: GPU geomorphology library in C++23 + CUDA with Python bindings, "Tested on Windows and Linux", particle/stochastic transport concepts from Nicholas McDonald — [GitHub](https://github.com/erosiv/soillib). LGPL v3 licence file — [LICENSE](https://github.com/erosiv/soillib/blob/main/LICENSE).
- "Stochastic Geomorphological Transport for Terrain Erosion Simulation" (McDonald & Cordonnier; 2026) reference code, MIT; the full erosion simulation lives in soillib — [geotransport](https://github.com/erosiv/geotransport), [paper PDF](https://erosiv.studio/assets/geotransport/2026_siggraph_geomorphological_transport.pdf) (paper not read).
- SimpleHydrology: particle hydraulic erosion extended to streams and pools, C++ with makefile/gcc — [GitHub](https://github.com/weigert/SimpleHydrology). No licence file was found at the common paths.
- UnityTerrainErosionGPU (MIT) — [GitHub](https://github.com/bshishov/UnityTerrainErosionGPU). Webgl-Erosion (MIT) — [GitHub](https://github.com/LanLou123/Webgl-Erosion).

### Inferences
- At 2-10 km cells, an entire river valley's cross-section is often within one cell, so droplets and pipe-model water depth have no physical meaning; their parameters would be purely artistic. This is reasoning from cell size, consistent with the Tzathas statement above.
- Suggested ladder: planet (2-8 km) = stream power + uplift + deposition + thermal/hillslope; region (100-500 m) = same solver, upsampled with boundary rivers carrying planet-scale discharge, plus multi-scale amplification (Schott MultiScaleErosion); local (1-30 m) = virtual pipes or particles for visual detail.
- When refining a region, inject upstream discharge at boundary inflow cells from the planet solution, and fix outlet elevations, or the regional rivers will not match the world map.
- SimpleHydrology without a licence should be treated as all rights reserved: read it for ideas, do not copy it.

### Gaps
- Mei, Decaudin & Hu 2007 was not retrieved; its own stated limitations are unverified. Virtual pipes code in the two MIT repos was identified by name/licence only, not inspected for method or maintenance.
- No source found giving a quantitative maximum cell size for which pipe or droplet erosion remains valid.

## 3. Flow routing, depression filling, lakes, endorheic basins, precipitation-weighted discharge, evaporation

### Takeaway
Routing and depression handling are well solved (priority-flood, Cordonnier basin graph, FastFlow on GPU); climate-controlled lake levels and endorheic basins need a depression hierarchy with a water balance, for which Fill-Spill-Merge (MIT) and the Water Table Model (GPL-3.0) are the clearest references.

### Cited Findings
- Priority-flood (Barnes et al. 2014) floods a DEM inward from its edges with a priority queue; O(n log n) — [paper](https://richard.science/sci/2014_depressions.pdf); complexity as summarised in [FastFlow](https://www-sop.inria.fr/reves/Basilic/2024/JKGFC24/FastFlowPG2024_Author_Version.pdf).
- Cordonnier et al. 2019 showed depression routing is a minimum spanning tree problem solvable in linear time on a planar graph; FastFlow adapts this to the GPU — [FastFlow](https://www-sop.inria.fr/reves/Basilic/2024/JKGFC24/FastFlowPG2024_Author_Version.pdf).
- Fill-Spill-Merge (Barnes, Callaghan, Wickert 2021) routes water through real depressions without removing them: depressions fill, spill into neighbours and merge — [paper](https://esurf.copernicus.org/articles/9/105/2021/esurf-9-105-2021.pdf). Code is MIT, last push May 2024 — [GitHub](https://github.com/r-barnes/Barnes2020-FillSpillMerge), [API](https://api.github.com/repos/r-barnes/Barnes2020-FillSpillMerge).
- RichDEM: C++ terrain and hydrology analysis, GPL-3.0, last push 2 December 2026 — [GitHub](https://github.com/r-barnes/richdem), [API](https://api.github.com/repos/r-barnes/richdem). A Rust port, richdem-rs, includes Fill-Spill-Merge (licence not checked) — [GitHub](https://github.com/opengeos/richdem-rs).
- Water Table Model (Callaghan): couples groundwater with a Fill-Spill-Merge lake component over a depression hierarchy; with `evap_mode 1` a potential-evaporation grid lets lakes hold water and lose some to evaporation; needs g++, GDAL, RichDEM (PETSc also mentioned); "has not been tested on Windows" — [GitHub](https://github.com/KCallaghan/WTM). GPL v3 — [LICENSE](https://github.com/KCallaghan/WTM/blob/master/LICENSE).
- Landlab: Python earth-surface modelling toolkit, MIT, last push 3 December 2026 — [GitHub](https://github.com/landlab/landlab), [API](https://api.github.com/repos/landlab/landlab). Its LakeMapperBarnes component temporarily fills depressions and reroutes flow across them, and requires a FlowDirector to be set up first — [docs](https://landlab.readthedocs.io/en/latest/reference/components/lake_fill.html).
- TopoToolbox: pytopotoolbox and libtopotoolbox are GPL-3.0, active in late 2026 — [pytopotoolbox](https://github.com/TopoToolbox/pytopotoolbox), [libtopotoolbox](https://github.com/TopoToolbox/libtopotoolbox).
- PyFastFlow offers Cordonnier carve/jump rerouting and fill solvers on GPU, plus multiple-flow-direction accumulation (CuPy) — [GitHub](https://github.com/TopoToolbox/pyfastflow).

### Inferences
- Precipitation-weighted discharge: accumulate (precipitation minus evapotranspiration) x cell area down the receiver tree instead of area alone; use Q in E = K Q^m S^n. This is a one-line change to the accumulation source term in any routing code (the Demiurge project, section 5, writes its law with Q).
- Endorheic basins and lake level: for each depression in the hierarchy, grow the lake until inflow + precipitation on lake = open-water evaporation x lake area(level). If that balance is reached below the spill elevation the basin is endorheic (salt lake/playa); otherwise it overflows with the surplus. Hypsometry per depression (area vs level) makes this cheap on CPU.
- Keep two routings: "carved/jumped" routing for erosion (so river profiles stay continuous) and water-balance lakes for the final map; otherwise every depression drains to the sea.
- RichDEM, TopoToolbox and Landlab are mainly useful for validation and prototyping; the first two are DEM (raster) tools, so they suit regional grids better than a sphere.

### Gaps
- Windows installability of Landlab, RichDEM, pytopotoolbox and fastscapelib (pip/conda wheels) was not verified.
- RichDEM raster-only status and TopoToolbox raster focus are background knowledge, not verified in fetched pages.
- goSPL's specific lake/endorheic/evaporation treatment was not found (docs landing page has no detail; the technical guide was not read).
- Cordonnier, Bovy & Braun 2019 lake-graph paper was not fetched directly.

## 4. Glacial erosion, deltas, coastal processes: what is cheaply available

### Takeaway
Physically based glacial erosion exists as research code (Cordonnier 2023, non-commercial; PyTorch) and inside goSPL; deltas have an MIT model (pyDeltaRCM) at reach scale; no turnkey planet-scale coastal tool was found, so simple parametric rules are the pragmatic choice.

### Cited Findings
- "Forming Terrains by Glacial Erosion" (ACM TOG 42(4), 2023) simulates glaciers over glacial/interglacial cycles with a deep-learning estimate of high-order ice flow, multi-scale time advection and cliff debris; targets U-shaped and hanging valleys, fjords and glacial lakes — [project page](http://www-sop.inria.fr/reves/Basilic/2023/CJPBCBGGG23/).
- Its code needs only numpy, PyTorch and tqdm; example terrain and pretrained net are at 64 m resolution; includes a reimplementation of Schott's GPU fluvial erosion; further glacier work moves to IGM — [readme](https://gitlab.inria.fr/landscapes/glacial-erosion/-/blob/master/readme.md), [IGM](https://github.com/jouvetg/igm2).
- Its licence is a custom Inria licence: research and/or evaluation, non-commercial only — [license.txt](https://gitlab.inria.fr/landscapes/glacial-erosion/-/blob/master/license.txt). Last activity November 2023 — [API](https://gitlab.inria.fr/api/v4/projects/landscapes%2Fglacial-erosion?license=true).
- goSPL README lists coupled glacial erosion and marine sedimentation — [GitHub](https://github.com/Geodels/gospl).
- pyDeltaRCM (delta formation model) is MIT licensed — [GitHub](https://github.com/DeltaRCM/pyDeltaRCM), [LICENSE](https://github.com/DeltaRCM/pyDeltaRCM/blob/master/LICENSE).
- CSDMS uses the separate Coastline Evolution Model (CEM) to study waves and river avulsion on coastlines (search summary; CEM licence and platform not checked) — [CSDMS labs](https://csdms.colorado.edu/wiki/Labs_portal).

### Inferences (design suggestions, not validated by sources)
- Cheap planet-scale glaciation: build an ice mask from climate (mean temperature below threshold, positive accumulation, or an equilibrium line altitude varying with latitude); inside it, replace or augment stream power with an erosion rate proportional to ice-flux^a x slope^b; widen valleys with a lateral smoothing kernel; leave overdeepenings (do not fill) so they become lakes, and let sea level flood coastal troughs to make fjords.
- At km resolution fjords and U-valleys are mostly sub-cell, so apply them in regional refinement (the Cordonnier code at about 64 m is a candidate for personal, non-commercial use).
- Deltas: deposit river sediment flux at the mouth into marine cells up to sea level, spreading to neighbouring shallow cells by slope-limited diffusion; branch distributaries procedurally for the map. Use pyDeltaRCM only for showcase regions.
- Coasts: elevation-band wave erosion scaled by fetch/wind exposure, longshore sediment smoothing, and shelf diffusion; sea-level cycling over time gives drowned valleys (rias) and terraces at little cost.

### Gaps
- IGM licence, Windows support and suitability were not checked.
- pyDeltaRCM's scale range and runtime were not verified.
- No open-source, GPU, planet-scale coastal erosion tool was found; the search effort on coasts was light.
- Whether goSPL has wave/longshore transport is unverified.

## 5. Sphere / unstructured meshes versus grids; memory and resolution on 12 GB VRAM

### Takeaway
Most GPU erosion code assumes a flat regular grid; a planet needs either a custom GPU graph solver (cube-sphere or icosphere neighbour tables) or a CPU/MPI mesh model. A 12 GB card should comfortably handle roughly 4-5 km cells globally and plausibly about 2-3.5 km with lean code (estimate, untested).

### Cited Findings
- Fastscapelib offers a triangular mesh usable for boundary-free planetary domains and a HEALPix grid (Linux/macOS only); the docs note single-flow routing gives more natural networks on triangle meshes than D8 on rasters, though geometry still constrains results — [grid guide](https://fastscapelib.readthedocs.io/en/latest/guide_grids.html).
- goSPL runs global models on unstructured meshes with tens of millions of nodes — [GitHub](https://github.com/Geodels/gospl).
- FastFlow works on a 2D regular grid; its cited linear-time depression algorithm applies to planar graphs; GPU parallelism saturates around 8192² on the A6000 — [paper](https://www-sop.inria.fr/reves/Basilic/2024/JKGFC24/FastFlowPG2024_Author_Version.pdf).
- Tzathas et al. use a regular grid to support their multigrid scheme, require at least one fixed-elevation boundary cell, and report that choosing a random lower neighbour as receiver (rather than the lowest) avoids axis-aligned slopes and straight rivers — [paper](http://www-sop.inria.fr/reves/Basilic/2024/TGSC24/Analytical_Terrains_EG.pdf).
- Demiurge (browser, Three.js/WebGPU) runs stream power erosion with lake filling on a 256² cube grid in a Voronoi-plate planet generator (search summary; licence and quality not checked) — [GitHub](https://github.com/owenyuwono/demiurge).
- The search found no open-source project combining GPU stream power erosion with HEALPix or icosphere tiling (absence in one search, not proof) — closest candidate [Demiurge](https://github.com/owenyuwono/demiurge).

### Inferences (my calculations; Earth surface about 510 million km², spacing = sqrt(area / cells))

| Layout | Cells | Mean spacing |
|---|---|---|
| Cube-sphere 6 x 1024² | 6.3 M | 9.0 km |
| Icosphere level 10 | 10.5 M | 7.0 km |
| Cube-sphere 6 x 2048² | 25.2 M | 4.5 km |
| Equirectangular 8192 x 4096 (very uneven spacing) | 33.6 M | 3.9 km mean |
| Icosphere level 11 | 41.9 M | 3.5 km |
| Cube-sphere 6 x 4096² | 100.7 M | 2.25 km |
| Icosphere level 12 | 167.8 M | 1.74 km |
| Cube-sphere 6 x 8192² | 402.7 M | 1.13 km |

- Memory budget assumption: about 10-11 GB usable of 12 GB under Windows. A lean raster-like solver (about 16 four-byte values per cell: height, uplift, erodibility, precipitation, receiver, discharge, sediment, basin id, pointer-jump and temporary buffers) is 64 B/cell, about 160-170 M cells as a theoretical ceiling. At 100-150 B/cell (explicit neighbour and distance tables for icosphere, framework temporaries) the ceiling is about 70-110 M. PyTorch-style prototypes may use several times more.
- So: 25-42 M cells (3.5-4.5 km) is comfortable; 100 M (2.25 km) is plausible with careful memory design; 1 km global needs tiling/out-of-core.
- Land is about 29% of Earth, so compacting to land plus shelf cells could cut routing and erosion memory by up to about 3x.
- Cube-sphere gives raster-like indexing (reuse of grid algorithms, easy regional tiles) but needs seam handling and distortion-corrected areas/distances; icosphere hex-like grids have near-uniform cells and fewer directional artefacts but need index tables. In either case, flow routing by pointer jumping and basin-graph depression routing operate on a receiver graph, so they should generalise to a spherical mesh; outlets become ocean cells instead of domain edges.
- Recommended architecture: tectonics and climate on a coarser sphere (20-50 km), erosion/hydrology on a 4-10 km sphere (iterate fast, final pass at 2-4 km), regional refinement on locally projected flat grids at 50-500 m using the flat-grid GPU codes.
- Easiest Windows prototype path: own solver or PyFastFlow/FastFlowX for flat regional grids; WSL2 for goSPL, fastscapelib HEALPix and WTM (WSL2 for the latter two is inferred from their Linux support, not tested).

### Gaps
- No published per-cell VRAM figure was extracted for FastFlow, Schott or others; all memory numbers above are estimates.
- Whether FastFlow/PyFastFlow can accept arbitrary (spherical) neighbour graphs without modification was not verified; PyFastFlow documents D4/D8 grids with normal or periodic boundaries only ([GitHub](https://github.com/TopoToolbox/pyfastflow)).
- No benchmarks on RTX 4070 Ti were found; nothing here was installed or run.
- goSPL runtimes and RAM needs at specific global resolutions were not retrieved.
- The research exceeded the suggested tool-call budget but several secondary items (CEM, IGM, Demiurge, richdem-rs licences) remain unchecked.
