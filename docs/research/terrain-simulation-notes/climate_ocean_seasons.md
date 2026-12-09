# Climate, Ocean Currents and Seasons for a Fictional-Planet Terrain Generator (research notes, accessed 2026-12-04)

## Which fidelity tier fits the project: (a) heuristic, (b) intermediate, (c) real GCM?

### Takeaway
All three tiers have usable open-source options. The most practical design is a fast heuristic or intermediate climate built into the generator for iteration, with ExoPlaSim as an optional slow "high fidelity" pass; no tool found combines a GCM atmosphere, a dynamic ocean, GPU support and an easy Windows workflow.

### Cited Findings
Tier (a), heuristic:
- World Orogen (browser app, GPL-3.0) has a staged climate: temperature, pressure and wind, ocean (sea temperature, currents, upwelling), rain, Köppen; parameters have literature-based ranges and are tuned against observed Köppen-Geiger data (Beck et al. 2023) with per-continent regression checks — [World Orogen climate tuning README](https://raw.githubusercontent.com/raguilar011095/planet_heightmap_generation/main/tuning/climate/README.md); [repo](https://github.com/raguilar011095/planet_heightmap_generation)
- FantasyWorldBuilder (MIT) uses three-cell winds with migrating ITCZ, thermal wind anomalies, moisture transport with recycling, orographic rain and rain shadow, and Köppen from monthly T and P — [repo](https://github.com/Carboxylate652/FantasyWorldBuilder)

Tier (b), intermediate:
- FantasyWorldBuilder's temperature is a seasonal Budyko-Sellers energy balance model (EBM) in sin(latitude) with ice-albedo feedback and separate land/ocean heat capacity, plus 6.5 °C/km lapse rate — [repo](https://github.com/Carboxylate652/FantasyWorldBuilder)
- climlab (MIT) provides moist and dry EBMs with seasonal and annual-mean insolation; latest release 0.9.2 (March 2025); conda binaries are for macOS and Linux, Windows is not currently supported — [climlab repo](https://github.com/climlab/climlab)

Tier (c), GCMs: see the per-tool section below.

### Inferences
Comparison (judgement from the cited findings and general climate-modelling knowledge, not benchmarked):

| Tier | What you get | Weak points | Cost per world | Windows/GPU |
|---|---|---|---|---|
| (a) Heuristic | Plausible bands, monsoon-like ITCZ shift, rain shadows, painted gyres; directly on a fine grid; fully controllable | Rules encode Earth; unusual tilt or rotation need new rules; no real energy or water conservation | seconds to minutes | Easy; GPU easy to add |
| (b) Intermediate | EBM temperature with real seasons and obliquity response, moisture advection-diffusion, barotropic wind-driven currents, simple snow/ice | Winds still prescribed or diagnosed; needs own integration work | seconds to an hour | Easy in Python (Numba/CuPy) or own compute shaders |
| (c) GCM | Emergent winds, monsoons, storm tracks; responds to arbitrary tilt, rotation, eccentricity | Coarse (about 2.8-5.6 degrees), mostly slab ocean, biases, install friction | hours to days | Usually WSL2; GPU only in newer Julia/JAX tools |

- Recommended path: build (b) as the default (own code: EBM + prescribed/diagnosed winds + moisture advection + Stommel gyres), and support ExoPlaSim export/import as the (c) option. Use ExoPlaSim output to sanity-check the fast model on the same fictional world.
- A seasonal EBM written from scratch (a few hundred lines) is likely simpler on Windows than depending on climlab.
- Feeding Stommel-derived currents back into temperature (as heat transport or a Q-flux) is the main improvement over slab-ocean GCMs available cheaply.

### Gaps
- No quantitative head-to-head skill comparison of heuristic vs EBM vs GCM on the same fictional or Earth topography was found.

## For each GCM/tool: license, topography, orbit parameters, seasons, ocean, GPU, Windows/WSL2, runtime, maintenance

### Takeaway
ExoPlaSim is the most worldbuilder-ready GCM (custom topography, tilt, eccentricity, rotation; slab ocean; CPU only; WSL2), but its README marks 3.x as in final maintenance. SpeedyWeather.jl is the most promising GPU-capable alternative (EUPL-1.2, active, slab ocean); dynamic ocean currents require a separate ocean model (Veros, Oceananigans) or heavier systems (PlaSim-LSG, ROCKE-3D).

### Cited Findings

#### ExoPlaSim
- License GPL-2.0; Windows 10 supported via WSL; needs gcc/g++/gfortran, numpy, scipy; optional MPI and netCDF4; README says "Final maintenance release for 3.x" — [GitHub](https://github.com/alphaparrot/ExoPlaSim)
- Latest PyPI version 3.4.2, requires Python >=3.8, GPLv2 classifier — [PyPI JSON](https://pypi.org/pypi/exoplasim/json); GitHub releases page lists up to v3.4.1 (numpy 2.0 / scipy 1.14 compatibility) — [releases](https://github.com/alphaparrot/ExoPlaSim/releases)
- Configure options: `obliquity`, `eccentricity`, `rotationperiod` (days), `landmap` and `topomap` (.sra land mask and geopotential height), `aquaplanet`, `mldepth` (mixed-layer ocean, default 50 m), glacier growth/shrink option, sea ice (the `seaice` flag only disables its radiative effects); default year tuned to 360 Earth days, overridable via `runsteps` — [source](https://raw.githubusercontent.com/alphaparrot/ExoPlaSim/master/exoplasim/__init__.py)
- Glacier module changes orography by accumulation and melt only; no glacial flow — [GitHub](https://github.com/alphaparrot/ExoPlaSim)
- Ocean is a mixed-layer slab with no dynamic currents; the guide notes high latitudes may be too cold for lack of deep-ocean transport — [Worldbuilding Pasta guide](https://worldbuildingpasta.blogspot.com/2021/11/an-apple-pie-from-scratch-part-vi.html)
- Runtime: T21, 10 levels, 45-min step: about 30-60 s per model year on cluster nodes, about 3.75 min on a quad-core laptop; T42, 15-min step, 16 MPI threads: about 15-16 min per year on Xeon E5-2650; T21 with 5-min step about 6 min per year — [Paradise et al., ExoPlaSim paper](https://ar5iv.labs.arxiv.org/html/2107.07685)
- A 10-year default test takes "under 10 minutes to over an hour" depending on CPU; WSL2 Ubuntu is the suggested Windows route; version 3.2.4 suggested if 3.3.0 gives trouble; T63/T106/T127 may need manual compilation; "non-finite temperature" crashes usually need a shorter timestep — [Worldbuilding Pasta guide](https://worldbuildingpasta.blogspot.com/2021/11/an-apple-pie-from-scratch-part-vi.html)
- Known biases: weak East Asian monsoon, too much Mediterranean climate, small islands and peninsulas too dry; greenhouse heating underestimated above about 0.1 bar CO2; pressures outside about 0.1-10 bar problematic — [guide](https://worldbuildingpasta.blogspot.com/2021/11/an-apple-pie-from-scratch-part-vi.html)

#### PlaSim (parent model)
- PlaSim can run with a mixed-layer ocean with diffusive transport, or the dynamical Large-Scale Geostrophic (LSG) ocean (Hamburg model, 2.5 x 5 degrees) with thermodynamic sea ice — [Angeloni et al. GMD preprint](https://gmd.copernicus.org/preprints/gmd-2020-245/gmd-2020-245.pdf); [coupled high-obliquity study](https://arxiv.org/pdf/1803.10751)
- Public repository with a commit adding LSG and T42 atmosphere is on a UCL Gogs server (surfaced by search; direct fetch failed with connection refused on 2026-12-04) — [TECLIM/PlaSim](https://gogs.elic.ucl.ac.be/TECLIM/PlaSim)

#### Isca
- GPL-3.0 (with third-party components: RRTM/RRTMG, Socrates under their own terms); Fortran core with Python wrapper, conda environment files incl. `ubuntu_conda`; supports idealized or realistic continents/topography; repo actively maintained (2,134 commits, open PRs) — [GitHub](https://github.com/ExeClim/Isca)
- Slab ocean: `depth` default 40 m; no horizontal transport except prescribed Q-flux (analytic or from file; compute from a prescribed-SST control run); land via `land_option` (`input` land mask, `zsurf`, `lonlat`) — [mixed layer docs](https://execlim.github.io/Isca/modules/mixedlayer.html)
- Orbit namelist `astronomy_nml`: `ecc` (default 0), `obliq` (23.439), `per` (perihelion longitude), `period` (year length, s) — [astronomy.f90](https://raw.githubusercontent.com/ExeClim/Isca/master/src/shared/astronomy/astronomy.f90)
- Reference paper — [Vallis et al. 2018, GMD](https://gmd.copernicus.org/articles/11/843/2018/gmd-11-843-2018.html)

#### SpeedyWeather.jl
- EUPL-1.2; slab ocean, thermodynamic sea ice, 2-layer land bucket with snow; GPU on Nvidia/AMD (README claims typically 5-50x faster), Metal on Apple; T32 L8 reaches about 1,400 simulated years per wall-clock day on a laptop-scale CPU; T512 about 4 minutes per 10 days on one Nvidia GPU — [GitHub](https://github.com/SpeedyWeather/SpeedyWeather.jl)
- v0.24.0 registered November 2026, includes GPU fixes — [Julia registry PR](https://github.com/JuliaRegistries/General/pull/175625)
- `Earth` planet fields: `rotation`, `axial_tilt` (23.4), `length_of_year`, `gravity`; eccentricity lives in the `KeplerOrbit` orbit field (default 0.0167) — [planet.jl](https://raw.githubusercontent.com/SpeedyWeather/SpeedyWeather.jl/main/SpeedyWeather/src/dynamics/planet.jl)
- Custom orography (netCDF or custom `AbstractOrography`) and custom fractional land-sea mask are documented — [orography](https://speedyweather.github.io/SpeedyWeather.jl/dev/orography); [land-sea mask](https://speedyweather.github.io/SpeedyWeather.jl/dev/land_sea_mask)
- A JuliaCon 2026 abstract reports 100x+ single-GPU vs single-CPU for most parts, with spherical harmonic transforms still a bottleneck — [JuliaCon 2026](https://pretalx.com/juliacon-2026/talk/W7FRKU/)

#### JAX-GCM (JCM)
- Apache 2.0; differentiable JAX GCM combining Google's Dinosaur dynamical core with SPEEDY physics; runs on CPU/GPU/TPU; quoted benchmark about 22.7 s per simulated day for ECHAM T63L47 with RRTMGP on one GPU — [GitHub](https://github.com/climate-analytics-lab/jax-gcm); [SPEEDY physics docs](https://jax-gcm.readthedocs.io/en/latest/speedy_physics.html); [GMD 2026 paper](https://gmd.copernicus.org/articles/19/6451/2026/gmd-19-6451-2026.pdf)
- JAX NVIDIA GPU: not supported on native Windows; WSL2 x86_64 is experimental — [JAX install docs](https://docs.jax.dev/en/latest/installation.html)

#### Oceananigans.jl / ClimaOcean / NumericalEarth (ocean)
- Oceananigans: MIT; CPU and Nvidia GPU; hydrostatic (`HydrostaticFreeSurfaceModel`) and nonhydrostatic Boussinesq; Julia 1.10+ — [GitHub](https://github.com/CliMA/Oceananigans.jl)
- ClimaOcean's coupling and data-wrangling code is moving into NumericalEarth.jl; ClimaOcean remains focused on realistic ocean/sea-ice runs forced by reanalysis (JRA55-do) — [NumericalEarth docs](https://numericalearth.github.io/NumericalEarthDocumentation/dev); [ClimaOcean repo](https://github.com/CliMA/ClimaOcean.jl)
- Documented near-global example builds bathymetry from ETOPO1 with an immersed boundary on a GPU grid — [ClimaOcean example](https://clima.github.io/ClimaOceanDocumentation/stable/literated/near_global_ocean_simulation); a NumericalEarth version of the example reports about 8 simulated years per wall-day on an H100 — [NumericalEarth example](https://numericalearth.github.io/NumericalEarthDocumentation/stable/literated/near_global_ocean_simulation/) (figure taken from search summary; verify)

#### Veros (ocean)
- GPL-3.0; NumPy backend and JAX backend with CPU/GPU, multi-GPU via MPI; custom setups by subclassing `VerosSetup`; ready-made idealized setups — [GitHub](https://github.com/team-ocean/veros); [PyPI](https://pypi.org/project/veros)

#### ROCKE-3D
- NASA GISS planetary version of ModelE; source snapshots publicly downloadable; needs SOCRATES radiation code and spectral files — [ROCKE-3D page](https://simplex.giss.nasa.gov/gcm/ROCKE-3D/); [snapshots](https://simplex.giss.nasa.gov/snapshots)
- Version 2.0 (descendant of ModelE2.1) described in a 2025 GMD paper — [GMD 18, 5825](https://gmd.copernicus.org/articles/18/5825/2025/gmd-18-5825-2025.html)

#### NeuralGCM
- Code Apache 2.0, checkpoints CC BY-SA 4.0 — [announcement](https://groups.google.com/g/neuralgcm-announce/c/Fyjs-L1ORiM); [mirror card](https://huggingface.co/OneScience-Group/NeuralGCM) (mirror is not official)
- Trained on ERA5 over short (about 5 days or less) windows, so it does not directly learn seasonal evolution — [study](https://arxiv.org/pdf/2505.01455); [precipitation paper](https://arxiv.org/pdf/2412.11973)

### Inferences
- NeuralGCM is not suitable for fictional planets: learned physics is Earth-specific, so alien continents, tilt or rotation are out of distribution.
- ExoPlaSim cost on a modern desktop: T21, 50-100 model years is likely a few hours or less; T42, 50-100 years likely about half a day to a few days. Extrapolated from the 2021 paper timings.
- ExoPlaSim has no GPU path (none of the sources mention one; it is MPI/CPU Fortran). The 4070 Ti does not help it.
- ExoPlaSim's `topomap`/`landmap` + three orbit parameters + monthly netCDF output + koppenpasta make it the lowest-effort GCM integration: export heightmap to .sra, run in WSL2 via subprocess, read netCDF.
- SpeedyWeather is the best GPU candidate. Julia and CUDA.jl run natively on Windows (general knowledge, not verified for SpeedyWeather here). At climate resolutions (about T32) CPU is already fast, so GPU matters less. The 4070 Ti is weak in Float64; use Float32.
- Seasons: ExoPlaSim, Isca, SpeedyWeather all take axial tilt and so produce a seasonal cycle; save monthly means from the last N equilibrated years.
- None of ExoPlaSim, Isca (as documented), or SpeedyWeather provides dynamic ocean currents; their slab oceans need currents diagnosed offline from wind stress.
- Oceananigans/Veros could produce emergent currents on fictional bathymetry, but spin-up of a 3D ocean takes centuries to millennia of model time and requires hand-built forcing and bathymetry; wind-driven gyres alone equilibrate in years to decades. Probably excessive for RPG maps. 12 GB VRAM is ample for a 1-2 degree ocean.
- Isca is feasible in WSL2 Ubuntu via its conda config but has more setup friction than ExoPlaSim (not tested).

### Gaps
- ExoPlaSim release years for 3.4.x not shown on fetched pages; current activity level unverified. Whether ExoPlaSim exposes PlaSim's LSG ocean: no evidence found in the `configure` excerpt (file not fully read).
- ROCKE-3D: license terms, ocean configurations (known from literature to offer dynamic and Q-flux oceans, not verified here), custom topography workflow and runtime not verified. Part of the modelE resources are restricted-access.
- PlaSim license and maintenance status, and PlaSim-LSG runtime, not verified.
- SpeedyWeather: Windows support not stated; it is unclear whether any ocean heat transport/Q-flux is built in; docs pages for orography/orbit were only seen via search summaries and source.
- JCM: custom orography detail, ocean treatment, and orbital parameters not documented on pages read; multi-year stability on non-Earth topography unknown.
- Oceananigans: custom (non-ETOPO) bathymetry via `GridFittedBottom` is standard in my background knowledge but was not confirmed on fetched pages.
- Other candidates not investigated: ExoCAM, cGENIE, CLIMBER-X, ClimaAtmos/ClimaEarth, SPEEDY Fortran.

## Open-source heuristic climate implementations used by worldbuilders

### Takeaway
The best-documented worldbuilder resources are the Worldbuilding Pasta ExoPlaSim guide plus koppenpasta (GCM route), and World Orogen and FantasyWorldBuilder (heuristic route with Köppen output).

### Cited Findings
- Worldbuilding Pasta ExoPlaSim guide: heightmap prep (equirectangular 2:1 greyscale, black = ocean), conversion to `.sra`, T21 for tests and T42+ for maps; the author reports large T21 vs T42 differences (one example world needed 0.825 bar CO2 at T21 vs 0.011 bar at T42); interpolation of output with scipy `RectSphereBivariateSpline`; most recent date mentioned March 2025 — [guide](https://worldbuildingpasta.blogspot.com/2021/11/an-apple-pie-from-scratch-part-vi.html) (only first half of this long page was read)
- koppenpasta repo (GPL-3.0): `im2sra_n.py` (heightmap to .sra), `koppenpasta.py` (classification maps), `eps_avg.py` (averaging; needs NCO) — [GitHub](https://github.com/hersfeldtn/koppenpasta)
- World Orogen: GPL-3.0, copyright 2026 Robert Aguilar; 457 commits; maps made with it usable commercially; JavaScript browser app; imports Earth heightmap in tuning suite — [GitHub](https://github.com/raguilar011095/planet_heightmap_generation)
- A World Orogen fork reports matching observed Köppen on about half the land — [fork listing](https://github.com/iamtanmay/planet_heightmap_generation) (from search summary; unverified)
- FantasyWorldBuilder: MIT; CLI `worldgen import-heightmap` for PNG heightmaps; no separate sea-ice model; its search listing describes it as "AI vibe-coded" — [GitHub](https://github.com/Carboxylate652/FantasyWorldBuilder)
- radomd92/climate-simulator: WebGL2 estimation of vapor, temperature, pressure, wind and Köppen-like biomes from an equirectangular heightmap — [GitHub](https://github.com/radomd92/climate-simulator)
- genworldvoronoi (Go, WIP): graph-based planet generator with approximate global winds, precipitation, temperature — [GitHub](https://github.com/Flokey82/genworldvoronoi)
- C_ClWxSim: very simple worldbuilding weather sim; wind still "planned" — [GitHub](https://github.com/RosesHaveThorns/C_ClWxSim)

### Inferences
- World Orogen is worth studying for algorithms and its tuning-against-Earth methodology; copying its code makes a distributed derivative GPL-3.0. FantasyWorldBuilder (MIT) is more reusable but of unverified quality.
- Running the generator's heuristic climate on real Earth topography and scoring against observed Köppen is the cheapest realism test.

### Gaps
- Licenses and maintenance of radomd92/climate-simulator, genworldvoronoi, C_ClWxSim not checked.
- Other popular tools (Azgaar Fantasy Map Generator, mapgen4, WorldEngine, Clima-Sim) were not examined.
- World Orogen's physics inside each stage was not read (see `v2/js/climate/`).

## Deriving wind-driven surface currents cheaply

### Takeaway
Solve the linear Stommel (or Stommel-Munk) streamfunction equation forced by wind-stress curl on the masked global grid; `xinvert` (MIT) already does this with irregular land masks, periodic longitude and optional Nvidia GPU. Add an Ekman drift term for surface flow.

### Cited Findings
- Stommel-Munk form used by xinvert: A4∇⁴ψ − (R/D)∇²ψ − β ∂ψ/∂x = −curl(τ)/(ρ0 D); A4=0 gives Stommel, zero friction R gives Munk; solved by successive over-relaxation (SOR); example values R=1e-4, D=100-200 m, β=1.8e-11, A4 3e3-1e4; global case uses fixed latitudinal and periodic longitudinal boundaries; the Munk example hit its 4000-iteration cap before reaching tolerance — [xinvert notebook](https://xinvert.readthedocs.io/en/latest/notebooks/08_Stommel_Munk_model.html)
- xinvert: MIT; irregular land/sea masks supported with SOR; `pip install "xinvert[gpu]"` (Numba CUDA + CuPy, CUDA 12), reported up to about 26x speedup on an RTX 3090 SOR benchmark — [GitHub](https://github.com/miniufo/xinvert)
- Stommel model is steady, linear, wind-curl forced with bottom drag; Munk uses lateral friction — [lecture notes](https://moodle2.units.it/pluginfile.php/740706/mod_resource/content/1/CD_notes_ch7_8_2024.pdf)
- Observation-based surface current products combine geostrophic and Ekman components; Sudre et al. fit Ekman amplitude and deflection angle by latitude with special equatorial treatment — [GEKCO paper listing](https://hal.archives-ouvertes.fr/hal-00798745); [Bonjean & Lagerloef 2002](https://data-ww3.ifremer.fr/BIB/Bonjean_Lagerloef_JPO2002.pdf)

### Inferences
Suggested recipe (standard oceanography from background knowledge; not tested):
1. Monthly 10 m winds (from heuristic model or GCM) to stress τ = ρ_air C_d |U| U, with C_d about 1.3e-3.
2. Compute curl on the sphere; solve for ψ with ψ = const on coasts, on a 0.5-1 degree grid.
3. Islands/separate continents: each coastline needs its own ψ constant (island rule). Setting ψ=0 on all land blocks or distorts flow through straits and circumpolar channels, so handle at least major landmasses explicitly. Verify how xinvert treats this.
4. Surface current = gyre flow (ψ derivatives / D) + Ekman drift (a few percent of wind speed, deflected about 20-45 degrees, right in NH, left in SH, reversed for retrograde rotation); taper near the equator where f goes to 0.
5. Choose R or A4 so the western boundary layer spans at least 1-2 grid cells. Scale β and f with the planet's rotation rate and radius.
6. Warm/cold current tagging: advect SST (from EBM) by these currents for a few years with relaxation to the zonal radiative value; the anomaly feeds coastal temperature and evaporation.
7. Upwelling: from Ekman divergence and equatorward winds on eastern boundaries.
- A dynamic alternative at similar effort: a single-layer (reduced-gravity) shallow water model, which also gives equatorial currents better than Stommel; thermohaline circulation is captured by neither.

### Gaps
- No ready-made package doing the full fictional-planet pipeline (winds to coastal-aware global currents with island rule) was found.
- Exact Ekman parameter values from Sudre et al. were not retrieved.

## Köppen / Holdridge biome classification tools

### Takeaway
koppenpasta covers the most schemes (including Holdridge, Whittaker, BIOME1) and is built for ExoPlaSim output; climaclass (Apache 2.0) is a cleaner library candidate.

### Cited Findings
- koppenpasta supports Köppen-Geiger, Köppen-Trewartha, Holdridge, Thornthwaite-Feddema, BIOME1, Pasta Bioclimate, Whittaker, Woodward, IPCC zones and others; GPL-3.0 — [GitHub](https://github.com/hersfeldtn/koppenpasta)
- Pasta Bioclimate System is the author's proposed alternative to Köppen aimed at varied planets — [Part II](https://worldbuildingpasta.blogspot.com/2025/03/beyond-koppen-geiger-climate.html); [Part III assessment](https://worldbuildingpasta.blogspot.com/2025/05/beyond-koppen-geiger-climate.html)
- climaclass: pure Python, takes 12 monthly mean temperatures and 12 monthly precipitation totals; includes Köppen-Geiger and Holdridge; Apache 2.0 — [PyPI](https://pypi.org/project/climaclass) (from search summary)
- kgcpy is Köppen-Geiger only, oriented to lat/lon lookup — [PyPI](https://pypi.org/project/kgcPy)
- Biome.jl (Julia) includes a Köppen implementation — [docs](https://clechartre.github.io/Biome.jl/dev/koppen)

### Inferences
- Writing Köppen yourself from monthly T/P is small work and avoids GPL; classify after downscaling, not before, so mountains get correct zones.
- Köppen thresholds assume Earth-like year length; for other year lengths, resample into 12 equal bins and handle precipitation totals per Earth-year equivalent.
- For RPG maps, a Whittaker or Holdridge-style biome set is more directly paintable than Köppen codes.

### Gaps
- kgcpy and Biome.jl licenses not verified; climaclass maturity unknown.

## Downscaling coarse climate onto high-resolution terrain

### Takeaway
Use lapse-rate correction for temperature and a wind-aware orographic model for precipitation (CHELSA-style terrain effects or the Smith-Barstad linear model, available MIT-licensed in `orographic_precipitation`).

### Cited Findings
- CHELSA downscales temperature with lapse rates and high-resolution elevation; precipitation uses wind field, exposure and boundary-layer-height predictors (mechanistic rather than pure regression) — [CHELSA paper](https://www.nature.com/articles/sdata2017122); [methods preprint](https://arxiv.org/abs/1607.00217v2); [UCAR guide](https://climatedataguide.ucar.edu/climate-data/chelsa-high-resolution-land-surface-temperature-and-precipitation)
- The same approach has been applied to GCM output — [PMC7378208](https://pmc.ncbi.nlm.nih.gov/articles/PMC7378208)
- `orographic_precipitation` (fastscape-lem): Python implementation of Smith & Barstad (2004) linear theory, MIT, numpy-only dependency, pip/conda-forge; parameter names changed between 0.1 and 1.0 — [GitHub](https://github.com/fastscape-lem/orographic-precipitation); [PyPI](https://pypi.org/project/orographic-precipitation)
- The ExoPlaSim guide notes higher-resolution topography is brought to model resolution before lapse-rate adjustment — [guide](https://worldbuildingpasta.blogspot.com/2021/11/an-apple-pie-from-scratch-part-vi.html)

### Inferences
- Pipeline: (1) smooth hi-res elevation to GCM resolution; (2) interpolate coarse monthly T on the sphere, add −Γ(z_hi − z_coarse) with Γ about 5-6.5 K/km; (3) precipitation: interpolate coarse P, multiply by an orographic factor from the linear model or a moisture-advection pass on a 5-20 km grid using monthly winds, then renormalize to conserve coarse-cell totals (avoids double counting mountains); (4) recompute snow/ice, PET and biomes at high resolution; add land/sea mask correction at coasts.
- The linear orographic model is FFT-based on a planar grid, so apply in regional tiles with overlap, with local wind direction and Coriolis parameter; it is a good GPU (CuPy) candidate.
- The roughly 310-625 km equatorial cells of T42/T21 cannot resolve narrow ranges, so rain shadows will mostly come from the downscaling step.

### Gaps
- CHELSA's exact wind-effect equations and code license were not retrieved. No off-the-shelf downscaler designed for fictional planets was found.

## Sea ice, snow and seasons

### Takeaway
GCM options include thermodynamic sea ice and land snow; in a custom fast model, an energy-balance or degree-day scheme driven by monthly temperature is sufficient.

### Cited Findings
- ExoPlaSim computes sea ice and snow with spectrally varying albedos — [paper](https://ar5iv.labs.arxiv.org/html/2107.07685)
- SpeedyWeather includes thermodynamic sea ice and land snow in its bucket model — [GitHub](https://github.com/SpeedyWeather/SpeedyWeather.jl)
- Dynamic sea ice has been added to PlaSim-LSG in research work — [ECCOMAS abstract](https://riunet.upv.es/bitstream/10251/186607/1/AdamAndresRehfeld%20-%20The%20role%20of%20dynamic%20sea%20ice%20in%20a%20simplified%20general%20circulation%20model%20used%20fo....pdf)

### Inferences
- Fast model: freeze where SST < about −1.8 °C, grow/melt from surface energy balance; snow accumulates when P falls below about 0 °C and melts by degree-day; permanent ice where annual snow exceeds melt. Output 4 or 12 map layers for seasonal views.

### Gaps
- No standalone open-source sea-ice tool suited to this use was evaluated.

## Coupling climate with erosion and hydrology (precipitation to river discharge)

### Takeaway
Convert monthly precipitation to runoff (subtract evapotranspiration, add snowmelt), then accumulate runoff-weighted flow; Landlab (MIT) supports a spatial runoff rate directly.

### Cited Findings
- Landlab is MIT-licensed — [GitHub](https://github.com/landlab/landlab)
- Landlab `FlowAccumulator` produces drainage area and discharge fields, accepts a runoff-rate field (including negative values, e.g. transmission losses), supports D4/D8 among directors — [docs](https://landlab.readthedocs.io/en/latest/reference/components/flow_accum.html)
- Steady-state discharge = spatially averaged effective runoff times drainage area is an assumption rarely met in large catchments or storm-dominated landscapes — [Landlab OverlandFlow paper](https://gmd.copernicus.org/preprints/gmd-2016-277/gmd-2016-277.pdf)
- fastscapelib (C++/Python landscape evolution) is GPL-3.0 with bundled third-party code under other licenses — [GitHub](https://github.com/fastscape-lem/fastscapelib)
- The same organization publishes the MIT orographic precipitation package — [GitHub](https://github.com/fastscape-lem/orographic-precipitation)

### Inferences
- Runoff: annual Budyko/Turc-Pike relation R = P − E(P, PET), PET from temperature and insolation; monthly bucket model for seasonal rivers. Discharge Q = sum of R times cell area downstream; use Q instead of area in stream-power erosion (E = K Q^m S^n).
- Lakes: fill depressions, then balance inflow against lake evaporation to get endorheic or salt lakes in dry zones.
- Coupling loop: terrain, then climate, then runoff, then erosion, then re-run the cheap climate/orographic step every N erosion iterations. Do not re-run a GCM inside the erosion loop; coarse climate barely changes with valley-scale erosion.

### Gaps
- fastscapelib support for variable precipitation/runoff in the current version not confirmed. No Budyko library was searched successfully; Windows installation of Landlab/fastscapelib not verified (conda-forge is likely).
