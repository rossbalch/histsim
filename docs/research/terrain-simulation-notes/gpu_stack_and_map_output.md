# GPU technology stack and map output pipeline (Windows 11, RTX 4070 Ti 12 GB; researched 4 December 2026)

## 1. GPU compute options on Windows with NVIDIA

### Takeaway
For a Python-first simulation on native Windows, NVIDIA Warp is the strongest-supported option (Apache-2.0, monthly releases, Windows CUDA wheels), with CuPy/PyTorch as array companions. Upstream Taichi has had no release since July 2025 (its fork Quadrants is very active but robotics-driven), JAX has no native Windows GPU support, and Rust + wgpu is the best route if a distributable standalone app matters more than iteration speed.

### Cited Findings

Comparison of versions (queried 4 Dec 2026):

| Stack | Latest release | License | Native Windows NVIDIA |
|---|---|---|---|
| Warp | 1.20.0 (2026-11-30) | Apache-2.0 | Yes |
| Taichi | 1.7.4 (2025-07-31) | Apache-2.0 | Yes (wheels) |
| Quadrants (Taichi fork) | 1.5.0 (2026-12-02) | Apache-2.0 | Yes |
| CuPy | 14.2.0 (2026-08-20) | MIT | Yes |
| numba-cuda | 0.30.4 (2026-07-03) | BSD-2-Clause | Yes (wheels) |
| JAX | 0.12.1 (2026-11-18) | Apache-2.0 | No |
| PyTorch | 2.15.0 (2026-10-28) | multi-license expression (permissive) | Yes (wheels) |
| wgpu (Rust) | 30.0.2 (2026-11-12) | Apache-2.0 (as detected by GitHub) | Yes (Vulkan, DX12) |
| wgpu-py | 0.33.0 (2026-11-06) | BSD-2-Clause | Yes (wheel) |
| CUDA Toolkit (C++) | 13.5 per install guide | NVIDIA proprietary terms (not verified) | Yes |
| CUDA.jl | 6.5.1 (2026-11-03) | not auto-detected by GitHub | Yes (CI is Linux only) |
| Godot | 4.7.2-stable (2026-08-18) | MIT | Yes |

**NVIDIA Warp**
- Apache-2.0; publishes Windows x86-64 wheels (plus experimental Arm64) with CUDA acceleration; requires an R580-series or newer driver and a Turing or newer GPU. Kernels are differentiable; includes FEM examples. — [Warp README](https://github.com/NVIDIA/warp)
- Releases 1.18.0 (2026-10-05), 1.19.0 (2026-11-02), 1.20.0 (2026-11-30). — [Warp releases](https://github.com/NVIDIA/warp/releases)
- 1.20.0 requires Python 3.11+; adds reusable Krylov solvers (CG, CR, BiCGSTAB, GMRES) and batched block-sparse matrix-vector products; deprecates some APIs for removal in 1.24; saved graph format changed (version 20). — [Warp CHANGELOG](https://raw.githubusercontent.com/NVIDIA/warp/main/CHANGELOG.md)
- Kernel limitations: no recursion, lambdas, exceptions, dynamic lists/dicts; arrays max 4 dimensions, each dimension up to 2^31-1; `float64` atomics need compute capability 6.0+. — [Warp limitations](https://nvidia.github.io/warp/stable/user_guide/limitations.html)

**Taichi and Quadrants**
- Taichi's latest releases: v1.7.4 (2025-07-31), v1.7.3 (2024-12-23), v1.7.2 (2024-08-22). Repository not archived; last push 2026-10-05. — [Taichi releases](https://github.com/taichi-dev/taichi/releases), [GitHub API](https://api.github.com/repos/taichi-dev/taichi)
- PyPI 1.7.4 ships Windows amd64 wheels for CPython 3.9 to 3.13; none for 3.14. — [PyPI taichi](https://pypi.org/project/taichi/)
- Maintainer (14 Jun 2024) said Taichi was "still very much alive and maintained", with slowed development as the team moved to a commercial GenAI product. No maintainer reply to 2025 user reports (CUDA 12.9 build failure, ARM64 build error) in that thread. — [Discussion #8506](https://github.com/taichi-dev/taichi/discussions/8506)
- Quadrants (Genesis AI) forked from Taichi in June 2025; its README states upstream Taichi is no longer maintained (contradicts the 2024 maintainer statement above; it is a fork's claim). Backends: CUDA, Vulkan, Metal, ROCm, x86/ARM CPU; supports Windows; Python 3.12-3.14; no backward compatibility goal. Removed GUI/GGUI, C-API, AOT, DX11/12, OpenGL/GLES, mobile targets, CLI. — [Quadrants README](https://github.com/Genesis-Embodied-AI/quadrants)
- Quadrants 1.5.0 released 2026-12-02, Apache-2.0, Windows amd64 wheels for cp312-cp314. — [PyPI quadrants](https://pypi.org/project/quadrants/)

**CuPy**
- MIT; Windows wheels from PyPI/conda-forge; packages `cupy-cuda12x` and `cupy-cuda13x` (add `[ctk]` for CUDA component wheels); Python 3.10-3.14; the docs' listed tested Windows platform is Windows Server 2016 x86_64. — [CuPy install](https://docs.cupy.dev/en/stable/install.html), [PyPI cupy-cuda13x](https://pypi.org/project/cupy-cuda13x/)

**Numba CUDA**
- Numba's built-in CUDA target is deprecated (since 0.61); development moved to NVIDIA's `numba-cuda` package, which keeps the `numba.cuda` namespace; built-in target to be removed in a future version. — [Numba deprecation notices](https://numba.readthedocs.io/en/latest/reference/deprecation.html)
- numba-cuda 0.30.4 (2026-07-03), BSD-2-Clause, has Windows amd64 wheels. — [PyPI numba-cuda](https://pypi.org/project/numba-cuda/)

**JAX**
- Official support table: NVIDIA GPU on native Windows x86_64 = "no"; WSL2 = "experimental". Docs warn the CUDA pip installs do not work on Windows and may fail silently. — [JAX installation](https://docs.jax.dev/en/latest/installation.html)

**PyTorch**
- 2.15.0 (2026-10-28), Windows amd64 wheels, Python 3.11+. — [PyPI torch](https://pypi.org/project/torch/)

**Rust + wgpu / WebGPU**
- wgpu on Windows: Vulkan and DX12 are "first-class"; OpenGL is best-effort. Minimum Rust 1.87. — [wgpu README](https://github.com/gfx-rs/wgpu)
- wgpu-py provides WebGPU from Python (BSD-2-Clause, 0.33.0). — [PyPI wgpu](https://pypi.org/project/wgpu/)
- WebGPU in browsers: Chrome/Edge on Windows (D3D12) since 113, Firefox on Windows since 141, Safari 26 on Apple platforms. — [web.dev](https://web.dev/blog/webgpu-supported-major-browsers) (late-2025 article)
- WebGPU's default `maxStorageBufferBindingSize` is 128 MiB; higher limits must be requested at device creation, and community survey data shows many Windows NVIDIA adapters report about 2 GiB. — [MDN GPUSupportedLimits](https://developer.mozilla.org/en-US/docs/Web/API/GPUSupportedLimits), [web3dsurvey](https://web3dsurvey.com/webgpu/limits/maxStorageBufferBindingSize/platform/Windows) (via search summary)

**C++/CUDA**
- CUDA 13.5 supports Windows 11 (22H2-SV2 to 25H2); needs MSVC (Visual Studio 2019, 2022 or 2026); driver is no longer bundled from CUDA 13.1; C++ default dialect C++14, C++17/20 available. — [CUDA Windows install guide](https://docs.nvidia.com/cuda/cuda-installation-guide-microsoft-windows/index.html)

**Julia CUDA.jl**
- Supports Windows x86_64; only hard requirement is the NVIDIA driver (toolkit downloaded automatically); main development and only CI platform is x86_64 Linux, so other platforms may have bugs. — [CUDA.jl installation](https://cuda.juliagpu.org/stable/installation/overview/)

**Godot compute shaders**
- Require Forward+ or Mobile (RenderingDevice) renderer; written in GLSL (`#version 450`); local RenderingDevices cannot be debugged with RenderDoc; long dispatches can trigger Windows TDR driver reset (typically 5-10 s per the Godot docs), so split work. — [Godot compute shaders](https://docs.godotengine.org/en/stable/tutorials/shaders/compute_shaders.html)

### Inferences
- Ranking for this project: (1) Python + Warp, with NumPy/SciPy for graph algorithms; (2) Python + Quadrants or Taichi if cross-vendor (Vulkan) support matters; (3) Rust + wgpu for a polished open-source desktop/web app that runs on non-NVIDIA GPUs; (4) C++/CUDA only if the developer already prefers it. JAX is a poor fit on native Windows.
- Warp and CUDA lock users to NVIDIA GPUs (Warp also runs on CPU). For an open-source tool this is the main trade-off against wgpu/Quadrants.
- None of these stacks was found to provide a ready-made unstructured spherical-grid solver. The practical pattern is to build the mesh on CPU, upload fixed-width neighbour index arrays (6 neighbours on an icosahedral grid, 12 cells with 5) plus areas and edge lengths, and write gather-style kernels. Warp, Quadrants, CuPy, CUDA and wgpu can all express this. Warp's `wp.Mesh`/BVH and block-sparse solvers are extra advantages (point location on the sphere for semi-Lagrangian advection or plate rotation; implicit diffusion/elliptic solves).
- Cell budget, computed from icosahedral subdivision (N = 10*4^k + 2, Earth area about 510 million km2): k=8 is 655k cells (about 28 km spacing); k=9 is 2.6M (about 14 km); k=10 is 10.5M (about 7 km); k=11 is 42M (about 3.5 km). At 100 float32 fields, 10.5M cells is about 4.2 GB, so k=10 fits in 12 GB; k=11 would not without trimming or tiling.
- The RTX 4070 Ti (Ada generation) satisfies Warp's Turing-or-newer requirement.
- Flow routing, depression filling and lake detection are graph algorithms that are harder to parallelise than stencil updates; plan for CPU (Numba) versions first.
- The 4070 Ti also drives the Windows display, so any long single kernel should be split to avoid TDR.
- A browser-only WebGPU build is feasible for previews but the 128 MiB default binding limit forces explicit limit requests or buffer splitting at multi-million-cell resolution.

### Gaps
- No performance benchmarks comparing these stacks on stencil/unstructured workloads or on an RTX 4070 Ti were collected.
- wgpu is commonly described as MIT OR Apache-2.0 and CUDA.jl as MIT; the GitHub API did not confirm either (Apache-2.0 and "NOASSERTION" respectively). Check LICENSE files.
- CUDA Toolkit EULA terms for redistribution were not retrieved.
- Whether Quadrants keeps Taichi's sparse data structures (SNodes) was not stated in its README.
- Whether numba's built-in CUDA target has actually been removed in 0.68 was not verified.

## 2. Spherical meshes/grids, geo data formats and tools

### Takeaway
Use your own icosahedral (or Fibonacci-points + convex hull) mesh for the simulation, and convert to regular lat-lon GeoTIFF / GeoPackage / NetCDF for output. healpy does not support Windows; H3 and cdshealpix/astropy-healpix do ship Windows wheels.

### Cited Findings
- SciPy `SphericalVoronoi` builds Voronoi diagrams on a sphere via the convex hull (spherical Delaunay), offers `calculate_areas()`, rejects duplicate points, and the docs say empirical tests suggest quadratic time complexity. — [SciPy docs](https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.SphericalVoronoi.html)
- stripy: LGPL-3.0; latest release 2.3.3 (December 2023); repo last pushed 2026-07-23; PyPI Windows wheels only up to cp312 (listed: cp37-39, cp310-312). — [stripy releases](https://github.com/underworldcode/stripy/releases), [PyPI stripy](https://pypi.org/project/stripy/)
- healpy: GPL-2.0-only; 1.20.1 (2026-10-03); PyPI page states healpy does not currently support Windows; no Windows wheels. — [PyPI healpy](https://pypi.org/project/healpy/)
- cdshealpix: BSD-3-Clause, 0.9.0 (2026-10-20), win_amd64 abi3 wheel. — [PyPI cdshealpix](https://pypi.org/project/cdshealpix/)
- astropy-healpix: BSD-3-Clause, 2.0.1 (2026-07-20), win_amd64 wheels. — [PyPI astropy-healpix](https://pypi.org/project/astropy-healpix/)
- HEALPix pixels are equal-area at a given resolution, arranged on iso-latitude rings, from 12 base pixels. — [HEALPix](https://healpix.sourceforge.io/)
- H3: Apache-2.0; h3 4.6.0 and h3-py 4.5.1 (both 2026-11-18); Windows amd64/arm64 wheels. — [H3 releases](https://github.com/uber/h3/releases), [PyPI h3](https://pypi.org/project/h3/)
- H3 cells: res 4 = 288,122 cells (avg hexagon about 1,770 km2); res 5 = 2.0M (253 km2); res 6 = 14.1M (36 km2). Always 12 pentagons; cells are not equal-area (hexagon max/min ratio about 1.2 to 2.0). — [H3 resolution table](https://h3geo.org/docs/core-library/restable)
- S2 geometry: Apache-2.0, v0.14.0 (2026-04-23); the `s2geometry` PyPI release listed no Windows wheels. — [S2 releases](https://github.com/google/s2geometry/releases), [PyPI s2geometry](https://pypi.org/project/s2geometry/)
- UXarray: Xarray extension for unstructured climate/weather grids following UGRID conventions, mentions HEALPix, MPAS and ICON; Apache-2.0; v2026.11.1 (2026-11-30). — [UXarray docs](https://uxarray.readthedocs.io/en/latest/), [releases](https://github.com/UXARRAY/uxarray/releases)
- Other Python geo packages: xarray 2026.12.0 (Apache-2.0, Python 3.12+); zarr 3.4.2 (MIT); rasterio 1.5.2 (BSD-3, Windows wheels, Python 3.12+); geopandas 1.2.1 (BSD-3); pyproj 3.8.0 (MIT, Windows wheels); cartopy 0.26.0 (BSD-3, Windows wheels). — [xarray](https://pypi.org/project/xarray/), [zarr](https://pypi.org/project/zarr/), [rasterio](https://pypi.org/project/rasterio/), [geopandas](https://pypi.org/project/geopandas/), [pyproj](https://pypi.org/project/pyproj/), [cartopy](https://pypi.org/project/cartopy/)
- GDAL 3.13.3 (2026-08-18), MIT per PyPI. GDAL ships no official Windows binaries; options are conda-forge, pixi, vcpkg, OSGeo4W, GISInternals, NuGet. — [PyPI gdal](https://pypi.org/project/gdal/), [GDAL download](https://gdal.org/en/stable/download.html)
- QGIS: GPL-2.0; 4.4.0 and 3.44.16 tagged 2026-11-20. — [QGIS releases](https://github.com/qgis/QGIS/releases)
- Plate tooling: pygplates 1.0.0 (GPL; Windows wheels) and GPlately 2.0.0 (GPL-2.0). — [PyPI pygplates](https://pypi.org/project/pygplates/), [PyPI gplately](https://pypi.org/project/gplately/)

### Inferences
- Grid choice: icosahedral geodesic grid (hex/pentagon dual) gives near-uniform cells, fixed connectivity and easy multigrid refinement, and avoids lat-lon polar problems. Fibonacci/jittered points + 3D convex hull gives more organic coastlines but irregular connectivity. HEALPix is attractive for equal area but has quadrilateral cells with 7-8 neighbours. Cube-sphere is the most GPU-friendly (2D arrays) but needs seam handling. H3 and S2 are better as indexing/export systems than as simulation grids.
- Given SciPy's stated quadratic behaviour, avoid `SphericalVoronoi` for millions of points; generate the icosphere connectivity analytically (or compute the hull once and derive neighbours).
- Suggested formats: Zarr or NetCDF (UGRID layout) for cached simulation state; Cloud-Optimized GeoTIFF for resampled rasters; GeoPackage for coastlines, rivers, lakes, biomes; PNG (16-bit) for external heightmap consumers.
- GIS tools assume Earth CRSs. For a fictional planet, define a custom sphere radius (PROJ `+R`) so distances and areas are right.
- Licensing: importing GPL libraries (healpy, pygplates, GPlately) may oblige a GPL distribution; if the project wants MIT/Apache, prefer cdshealpix/astropy-healpix and keep GPL tools optional or external. QGIS used as a separate application does not affect the tool's license. (Not legal advice.)

### Gaps
- Whether S2 has a maintained Windows-friendly Python binding (e.g. third-party packages) was not researched.
- stripy on Python 3.13+/Windows was not tested; building it needs a compiler toolchain is an assumption, not verified.
- UXarray's operator set (gradient, remap) on custom meshes was not verified from the fetched page.

## 3. Visualisation, map rendering and export targets

### Takeaway
The open pipeline is: resample to lat-lon rasters, then GDAL (hillshade, colour relief, contour polygons) plus PROJ/cartopy projections and QGIS styling. Azgaar (MIT, very active) accepts images through its heightmap Image Converter and exports GeoJSON; the commercial RPG tools mainly take raster images used as backgrounds or tracing references.

### Cited Findings
**Rendering**
- `gdaldem` modes: hillshade, slope, aspect, color-relief, TRI, TPI, roughness. Hillshade has `-multidirectional` (225/270/315/360 degrees), `-combined`, `-igor`. For lat-lon rasters the vertical/horizontal scale (111120 for metres) is only accurate near the equator; reproject first or use `-xscale`/`-yscale` (GDAL 3.11+). — [gdaldem](https://gdal.org/en/stable/programs/gdaldem.html)
- `gdal_contour -p` outputs polygons between levels, with `MIN`/`MAX` keywords and `-amin`/`-amax` attributes. — [gdal_contour](https://gdal.org/en/stable/programs/gdal_contour.html)
- Equal Earth (`+proj=eqearth`) is an equal-area pseudocylindrical world projection with a Robinson-like look; supports a custom sphere radius `+R`. — [PROJ Equal Earth](https://proj.org/en/stable/operations/projections/eqearth.html)

**Azgaar's Fantasy Map Generator**
- v1.161.0 released 2026-12-03; very active. — [releases](https://github.com/Azgaar/Fantasy-Map-Generator/releases)
- MIT license with an added clause expressly allowing derivative works, including commercial use of created maps. — [LICENSE](https://raw.githubusercontent.com/Azgaar/Fantasy-Map-Generator/master/LICENSE)
- Heightmap import: Tools > Heightmap (Shift+H) > Image Converter; place image (whole image / fill / stretch); assign colours to heights, automatically by luminosity, hue or Azgaar's colour scheme; monochrome images recommended with black = ocean; max colours default 100; unassigned colours become ocean. — [Heightmap customization wiki](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/Heightmap-customization)
- A community search summary reports the heightmap-editing workflow requires at least 200 land cells (verify against current version). — [Wiki mirror](https://github-wiki-see.page/m/Azgaar/Fantasy-Map-Generator/wiki/Heightmap-customization)
- GeoJSON export for cells, routes, rivers, markers, zones, in lon/lat based on the map coordinates set under Options > Configure > Climate; cell polygons carry height, biome, population, state, culture etc.; separate plain JSON export; burgs exportable as CSV; cell exports can have gaps/overlaps. — [GIS data export wiki](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/GIS-data-export)
- Cell count strongly affects performance (the Q&A suggests 10K points to improve speed). — [Q&A wiki](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/Q&A)

**Wonderdraft** (commercial)
- $29.99 one-time, DRM-free; map dimensions 512 to 8192 px; landmass brushes with automatic coastlines, rivers, roads; page states no additional commercial licensing. — [wonderdraft.net](http://wonderdraft.net/)
- An unofficial copy of the manual lists a "Trace Tool" and a "Heightmap Importer". — [Scribd copy](https://www.scribd.com/document/827630328/Manual) (unofficial, unverified)

**Inkarnate** (commercial web app)
- Asset uploads: PNG/JPG/JPEG/WebP, max 30 MB, max 16,384 x 16,384 px. — [Uploading Assets](https://help.inkarnate.com/articles/6836412-uploading-assets)
- Tracing: upload a reference image via the Stamp Tool catalog, place it, trace, then hide/remove. — [How to Trace a Map](https://help.inkarnate.com/articles/9164868-how-to-trace-a-map) (via search summary)
- Search summary of Inkarnate's FAQ/pricing: free Hobby tier has 2K export and no custom assets; paid Creator tier has 8K export and 100 custom assets; the summary noted pricing and FAQ wording differ. — [Inkarnate FAQ](https://inkarnate.com/faq/) (verify)

**Dungeondraft** (commercial)
- $19.99 one-time; Universal VTT export for Foundry VTT, Roll20, MapTool, Fantasy Grounds Unity; built-in dungeon/cave generator; offline, DRM-free. — [dungeondraft.net](https://dungeondraft.net/)
- Has a "Trace Image" option in map settings with adjustable scale and opacity. — [Encounter Library](https://encounterlibrary.com/dungeondraft-basics/settings-tracing-exporting/) (third party)

**Foundry VTT** (commercial)
- Scene background image sets scene dimensions; grid types square, hex, or gridless; grid size in px (default 100, minimum 50); free-text distance units (e.g. miles, km). — [Foundry Scenes](https://foundryvtt.com/article/scenes/)
- A third-party Azgaar-to-Foundry module exists (`Ethck/azgaar-foundry`); its current compatibility was not checked. — [GitHub](https://github.com/Ethck/azgaar-foundry)

### Inferences
- Export targets and recommended artefacts:
  - Azgaar: equirectangular (or cropped regional) grayscale PNG with ocean forced to pure black and land elevation quantised to fewer than 100 grey levels; import with "by luminosity"; then fix sea level by hand. Azgaar will recompute its own climate and rivers on its far coarser cells, so simulated climate/biomes/rivers will not carry over through the heightmap route. A custom converter that writes Azgaar's native save file would be needed for fidelity.
  - QGIS: GeoTIFF + GeoPackage directly; best open route for finished cartography.
  - Wonderdraft: grayscale heightmap (importer) or a flat coastline image as trace; at most 8192 px.
  - Inkarnate and Dungeondraft: styled PNG as tracing reference. Dungeondraft is a battle/dungeon-map tool, so it is of little use for world maps.
  - Foundry VTT: PNG/WebP regional or world map as a gridless or hex scene, with grid scale in km/miles computed from the projection.
- Vectorising: coastlines and lakes from `gdal_contour -p` (or marching on the native mesh, which avoids resampling stair-steps), then simplify/smooth; rivers should be taken directly from the simulation's drainage graph as polylines with discharge/stream-order attributes, which is much better than raster skeletonisation. Add fractal meander noise only at render time.
- World views: Equal Earth for the world map; orthographic for globes; for regions, reproject to a local azimuthal equidistant or Lambert azimuthal equal-area projection before hillshading, so scale bars are meaningful.
- Regional zoom: a 7-14 km world grid is too coarse for a regional RPG map. Add a "refine region" stage that upsamples and runs local erosion with seeded noise, using the global result as boundary conditions (river inflows, climate).
- The commercial tools (Wonderdraft, Inkarnate, Dungeondraft, Foundry) are not open source as far as the pages seen indicate (paid licences); treat them as optional consumers.

### Gaps
- Azgaar: supported image formats and maximum heightmap resolution are not documented on the wiki page. My recollection that Azgaar heights run 0-100 with sea level at 20 is unverified; check source code. No documented GeoTIFF or GeoJSON *import* was found; the native `.map` format was not researched.
- Wonderdraft: heightmap importer behaviour (greyscale mapping, PNG vs JPG) not confirmed from official docs.
- Foundry: supported background formats and maximum dimensions were not stated on the page fetched.
- Dungeondraft and Foundry license texts were not reviewed.

## 4. Open-source fantasy map styling tools

### Takeaway
Azgaar is the only strong, actively maintained open-source fantasy map styler found; other projects are small, flat-only or unmaintained. A hand-drawn style renderer for this tool will likely be partly custom (QGIS styles or an own SVG renderer).

### Cited Findings
- Azgaar: web application generating interactive, highly customisable maps; MIT-based license; active (see section 3). — [GitHub](https://github.com/Azgaar/Fantasy-Map-Generator)
- mapgen4 (Red Blob Games): Apache-2.0; real-time paintable terrain with wind, rainfall, biomes, rivers, oblique rendering with outlines; scales to 1M+ cells but rendering tuned for about 25k; flat maps only. — [mapgen4](https://github.com/redblobgames/mapgen4)
- mewo2/terrain: code behind widely copied fantasy-map generation notes; last push August 2016; no license auto-detected; a search summary says the author does not intend to maintain it. — [GitHub](https://github.com/mewo2/terrain)
- rlguy/FantasyMapGenerator: C++ implementation based on those notes, outputs PNG. — [project listing](https://awesome.ecosyste.ms/projects/github.com%2Frlguy%2FFantasyMapGenerator) (via search summary)
- Atlas Fantasia: JavaScript library for drawing/rendering fantasy maps in browser, LGPL v3. — [npm](https://www.npmjs.com/package/@atlas-fantasia/map) (via search summary)

### Inferences
- A practical styling stack: QGIS project template (hypsometric tints, multidirectional hillshade, coastline halo/"water lining" via buffers, mountain and forest SVG symbols placed by point pattern, serif labels), exported via print layout; and/or an own Python-to-SVG renderer borrowing ideas from mapgen4 and mewo2 (slope strokes, mountain glyphs, parchment texture). Inkscape and Krita (open source) can be used for hand finishing; their licenses and versions were not checked here.
- Code with no license (possibly mewo2/terrain) should not be copied; use only the ideas unless a license file is confirmed.

### Gaps
- No dedicated, maintained heightmap-to-hand-drawn-style renderer was found in a single search; more may exist.
- Open-source symbol/brush packs and their licenses, QGIS fantasy style libraries, and Blender relief-shading workflows were not researched.

## 5. Architecture patterns (staged pipeline, cached layers, seeds, user overrides)

### Takeaway
Not directly source-researched beyond tool availability: the recommendations below are design inferences. Build a staged pipeline of pure(ish) functions over a shared mesh, with hashed cached layers, per-stage seeds, and user edits stored as separate override layers reapplied on each run.

### Cited Findings
- Orchestration/caching tools available: Snakemake 9.27.2 (MIT, Python 3.11+) and DVC 3.67.1 (Apache-2.0). — [PyPI snakemake](https://pypi.org/project/snakemake/), [PyPI dvc](https://pypi.org/project/dvc/)
- Zarr 3.4.2 (MIT) for chunked array storage. — [PyPI zarr](https://pypi.org/project/zarr/)
- mapgen4 demonstrates the paint-then-regenerate pattern: user paints elevation constraints and rainfall/rivers/biomes are regenerated in real time (flat maps). — [mapgen4](https://github.com/redblobgames/mapgen4)
- Warp saved graphs are version-specific (format bumped in 1.20.0), so they are not a durable cache format. — [Warp CHANGELOG](https://raw.githubusercontent.com/NVIDIA/warp/main/CHANGELOG.md)

### Inferences
- Suggested stages: mesh -> plates (seeded or painted) -> tectonic history/uplift -> coarse erosion and sea level -> winds and ocean currents -> seasonal temperature/precipitation -> hydrology (rivers, lakes) -> erosion/climate feedback loop -> biomes -> regional refinement -> export/render. Iterate erosion and climate as an explicit outer loop with a fixed iteration count so caching stays well-defined.
- Cache key per stage = hash(upstream keys, stage parameters, stage seed, override layer content, code version). A small custom DAG runner writing Zarr groups is likely enough; Snakemake/DVC are file-based and heavier than needed for interactive use.
- Seeds: derive each stage's seed from (world seed, stage name) so editing one stage does not reshuffle others. GPU reductions/atomic float accumulation can be order-dependent, so do not promise bit-exact reproducibility across drivers/GPUs; cache outputs as the authoritative artefact, and prefer gather over scatter kernels.
- Overrides: store painted data resolution-independently (lon/lat polygons or strokes in GeoJSON/GeoPackage, plate seeds and Euler poles as JSON, raster masks in equirectangular) and rasterise onto the mesh at run time. QGIS can then serve as a free first "painting UI" for plates and uplift masks before any custom editor exists.
- Support "lock and resume": the user can freeze a stage output, hand-edit it, and run only downstream stages; also allow checkpoints inside long tectonic runs with preview images.
- UI options: matplotlib/cartopy static previews first; later a globe viewer (wgpu-py/pygfx, web viewer, or Godot front-end reading exported files). Keep the simulation core headless and separate from any UI.
- Recommended starting stack: Python 3.12 or 3.13, Warp + NumPy/SciPy/Numba, own icosahedral mesh, Zarr cache, xarray/rasterio/geopandas/pyproj export (install GDAL stack via conda-forge or pixi), QGIS for inspection and cartography, Azgaar as optional downstream. Python 3.12+ is the floor implied by current xarray, rasterio and pyproj releases.

### Gaps
- No documented architecture references from comparable open-source planet generators were gathered here (likely covered, if at all, by the simulation-methods research).
- GPU determinism guarantees for Warp/Quadrants/wgpu were not researched.
- License compatibility of the final dependency set needs a proper review once chosen.
