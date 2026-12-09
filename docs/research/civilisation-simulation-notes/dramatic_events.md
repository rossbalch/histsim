# Dramatic events in a civilisation / world-history simulation on a generated planet

Research date: December 2026. Nothing was installed or run. Evidence labels used below: "(fetched)" means the page itself was fetched and summarised by the fetch tool; "(search summary)" means only a search-result summary was seen, so check the page before relying on exact numbers. Local Orogen files were read as data only. Anything under "Inferences" is design proposal or background knowledge and is not verified by a cited source.

## 1. Event modelling: hazards, magnitudes, physics approximations, effects on people and states, and open-source tools

### Takeaway
Good published anchors exist for earthquakes (tectonic-setting classes), eruption recurrence, volcanic forcing, ash dispersal, tsunami and flood codes, drought indices and epidemic libraries; most full physics codes are heavier than an RPG-inspiration sim needs. The practical design is cheap parametric hazards sampled from the Orogen map, with the heavy tools kept as optional "zoom in on one event" extras.

### Cited Findings

Earthquakes
- Bird and Kagan (2004) assign about 95% of shallow earthquakes to seven plate-boundary classes (continental rift CRB, continental transform CTF, continental convergent CCB, oceanic spreading ridge, oceanic transform OTF, oceanic convergent OCB, subduction SUB) and fit each with a tapered Gutenberg-Richter distribution (search summary) — [SCEC contribution page](https://central.scec.org/node/3563)
- Reported corner magnitudes: CRB 7.64, CTF 8.01, CCB 8.46, OCB 8.04, SUB 9.58 (search summary; ridge and oceanic-transform values, b-values and rates were not retrieved) — [SCEC](https://central.scec.org/node/3563)
- A follow-up study found seismicity does not scale simply linearly with relative plate velocity for subduction zones (search summary) — [SCEC 4035](https://central.scec.org/node/4035)

Volcanic eruptions
- Rougier et al. (2018), for explosive eruptions of magnitude 4.5 and above (LaMEVE database): return period of M8 "super-eruptions" is 17 ka (95% CI 5.2–48 ka) (search summary) — [ADS record](https://ui.adsabs.harvard.edu/abs/2018E&PSL.482..621R/abstract)
- The same line of work reports heavy under-recording: global recording probability below 50% before 1600 CE and below 20% before 1100 CE (search summary) — [PDF at CORE](https://core.ac.uk/download/132201471.pdf)
- Papale (2018): return times within each VEI class are consistent with an exponential (memoryless) distribution. Mean return times derived from its Table 2 rates (fetched; converted from per-day rates by the fetch tool): VEI 3 about 0.22 yr, VEI 4 about 1.8 yr, VEI 5 about 14 yr, VEI 6 about 72 yr, VEI 7 about 2,800 yr, VEI 8 about 78,000 yr — [Papale, Sci. Rep.](https://pmc.ncbi.nlm.nih.gov/articles/PMC5931572/)
- Conflict: M8 return period 17 ka (Rougier) versus VEI 8 about 78 ka (Papale). Methods and size scales differ and are not interchangeable — [Rougier](https://ui.adsabs.harvard.edu/abs/2018E&PSL.482..621R/abstract), [Papale](https://pmc.ncbi.nlm.nih.gov/articles/PMC5931572/)

Ash dispersal
- Tephra2 is a GPL-3.0 C code. The forward model takes a config file (eruption parameters such as total mass, column height, grain-size distribution), a grid file (easting, northing, elevation) and a wind file (height, speed, direction), and writes mass per unit area (kg/m²) and grain-size fractions per grid point. Build needs gcc, openmpi and gc libraries; only the inversion model needs MPI (fetched) — [Tephra2 GitHub](https://github.com/geoscience-community-codes/tephra2)
- Related: TephraProb (MATLAB, GPLv3), Tephra2_PY (a Python reimplementation), AshDisperse (Python advection-diffusion-sedimentation) (search summary; licences of the last two not checked) — [Tephra2_PY](https://github.com/Kosei-Takishita/Tephra2_PY), [AshDisperse readme](https://people.maths.bris.ac.uk/~mw9428/AshDisperseCode/README.txt), [TephraProb paper](https://link.springer.com/10.1186/s13617-016-0050-5)

Volcanic winter
- EVA (Easy Volcanic Aerosol, Toohey et al. 2016) is a Fortran forcing generator: from an eruption list it produces stratospheric aerosol optical properties over time, latitude, height and wavelength, using a three-box transport model plus scaling relations tuned on Pinatubo and Tambora (fetched abstract; code licence not found) — [GMD paper](https://gmd.copernicus.org/articles/9/4049/2016/)
- Radiative forcing is commonly approximated as about −25 W/m² per unit aerosol optical depth (AOD); other estimates are about −19 to −20, and Schmidt et al. (2018) found the relation 13–21% weaker than in IPCC AR5 for large eruptions (search summary) — [arXiv 2404.01675](https://arxiv.org/html/2404.01675v1), [ACP preprint](https://acp.copernicus.org/preprints/acp-2021-654/acp-2021-654-manuscript-version7.pdf)
- For very large eruptions the AOD-to-forcing relation is non-linear: about −20 per unit AOD for Pinatubo-sized events, fitted slopes of about −10 (400 Tg SO2) and −5 (1629 and 3000 Tg). It gives about 0.41 K peak cooling per W/m² of peak forcing, and cites a Toba-scale model case of −18 W/m² and −3.5 K against an older simple-scaling case of about −60 W/m² and −10.7 K (fetched) — [Radiative forcing by super-volcano eruptions](https://arxiv.org/html/2404.01675v1)
- Pinatubo (1991) cooled climate by about 0.5 °C over the following few years (search summary) — [NASA Earthdata](https://www.earthdata.nasa.gov/s3fs-public/imported/NASA_SOP_2000_volcanoes_and_climate_change.pdf)
- A 2024 J. Climate study argues post-eruption cooling is unlikely to exceed about 1.5 °C even for the largest blasts, depending on aerosol particle size (search summary; this disagrees with the larger figures above) — [McGraw et al.](https://columbia.edu/%7Elmp/paps/mcgraw+etal-JCLIM-2024.pdf)

Asteroid impacts
- 140 m impactors: about once per 25,000 yr (BBC Sky at Night) or 30,000 yr (Scientific American). 1 km: about 500,000 yr, 700,000 yr, or 100,000 yr (Britannica). Objects over about 30 m: once every few centuries (National Academies). Treat as order of magnitude (search summary) — [Sky at Night](https://www.skyatnightmagazine.com/space-science/biggest-asteroid-threats), [Scientific American](https://www.scientificamerican.com/article/asteroid-collision/), [Britannica](https://www.britannica.com/science/Earth-impact-hazard/Frequency-of-impacts), [National Academies](https://www.nationalacademies.org/read/25476/chapter/3)
- The Earth Impact Effects Program (Collins, Melosh and Marcus 2005) estimates crater size, ejecta, shaking, air blast and thermal effects from inputs such as impactor diameter, density, velocity and angle. The paper publishes the method; no open-source release or code licence was found (search summary) — [paper](https://articles.adsabs.harvard.edu/pdf/2005M%26PS...40..817C), [web calculator](https://impact.ese.ic.ac.uk/ImpactEarth/ImpactEffects)

Tsunami
- GeoClaw (part of Clawpack, open source, BSD-type licence per CSDMS) solves shallow-water equations with wetting and drying; seafloor motion is supplied as a "dtopo" file (search summary) — [GeoClaw](https://depts.washington.edu/clawpack/geoclaw), [quick start](https://depts.washington.edu/clawpack/sampledocs/v570_docs/v5.3.0/quick_tsunami.html), [CSDMS](https://csdms.colorado.edu/wiki/Model:GeoClaw)
- Green's law: long-wave amplitude grows as depth^(−1/4) in shoaling water; it assumes linear waves over gently varying depth and is limited to small amplitudes (search summary) — [Wikipedia](https://en.wikipedia.org/wiki/Green%27s_law)
- Synolakis (1987) gives a solitary-wave run-up solution for plane beaches (formula not retrieved) — [JFM abstract](https://resolve.cambridge.org/core/journals/journal-of-fluid-mechanics/article/runup-of-solitary-waves/73D7C511B37FCEE47D236F4CE71B1AB4)

Floods and drought
- LISFLOOD-FP 8.0 is described as freely available under GPL v3 (raster flood inundation model); older versions were restricted or non-commercial, and the Bristol page still uses non-commercial wording. Check the licence file (search summary) — [GMD 2021](https://gmd.copernicus.org/articles/14/3577/2021/gmd-14-3577-2021.html), [Bristol page](https://www.bristol.ac.uk/geography/research/hydrology/models/lisflood/), [Zenodo 7.1](https://zenodo.org/records/4268656)
- HAND (Height Above Nearest Drainage) expresses each cell's height above the drainage channel it flows to and is used for quick flood mapping; NOAA cautions about its accuracy (search summary) — [NOAA factsheet](https://www.weather.gov/media/owp/operations/HAND_factsheet.pdf)
- `climate_indices` (Python, open source) computes SPI and SPEI drought indices with Thornthwaite or Hargreaves evapotranspiration; Drought.gov labels the code beta (search summary) — [PyPI](https://pypi.org/project/climate-indices/), [Drought.gov](https://www.drought.gov/data-maps-tools/climate-and-drought-indices-python-spi-spei-pet)

Epidemics
- EoN (Epidemics on Networks) is a Python package on networkx for stochastic and differential-equation epidemic models on contact networks (search summary) — [JOSS](https://joss.theoj.org/papers/10.21105/joss.01731)
- `epidemik` offers a metapopulation model in which sub-populations exchange individuals through a travel matrix (search summary) — [PyPI](https://pypi.org/project/epidemik/)
- Epydemix is an open-source Python package for stochastic compartmental (SIR, SEIR) models with calibration; metapopulation support was not confirmed (search summary) — [docs](https://epydemix.readthedocs.io/)
- Gómez and Verdú (2017) analysed 1,311 Old World cities linked by trade and pilgrimage routes: cities with higher centrality and transitivity were hit harder by the Black Death, controlling for location and arrival time (search summary) — [Sci. Rep.](https://www.doi.org/10.1038/srep43467)
- A University of Oslo thesis used a spatial SIR metapopulation model for medieval plague transmission scenarios (search summary) — [thesis](https://duo.uio.no/handle/10852/45490)

Famine, climate and societal effects
- Büntgen et al. (2016) define a "Late Antique Little Ice Age" (536 to about 660 CE) from tree rings and link it to social upheaval — [Nature Geoscience](https://www.nature.com/articles/ngeo2652)
- Toohey et al. (2016) caution that ice-core eruption magnitudes for 536/540 appear inconsistent with the exceptional cooling in tree rings, while their model still showed multi-year drops in Scandinavian crop production (search summary) — [Climatic Change](https://link.springer.com/article/10.1007/s10584-016-1648-7)
- Artificial Anasazi is a published agent-based model in which households fed by drought-index-driven harvests are removed when food runs short; it tests whether environment alone explains the collapse (search summary) — [NetLogo model page](https://ccl.northwestern.edu/netlogo/models/ArtificialAnasazi)
- MayaSim (open, on Zenodo) combines agents, cellular automata and networks to simulate the Maya (search summary) — [Zenodo](https://zenodo.org/records/13734595)

### Inferences

All formulas and numbers in this subsection that are not cited above are background knowledge or proposals and need checking.

- Common engine: each hazard has (source cells from the map) x (rate per year) x (magnitude sampler) x (footprint function) x (effects). Use Poisson/exponential arrivals as the neutral baseline, which Papale supports for global eruptions.
- Earthquakes: classify each Orogen boundary segment into the Bird and Kagan classes; sample a truncated or tapered Gutenberg-Richter (b about 1) capped near the class corner magnitude; scale rate by segment length and relative speed. Damage falls off with distance; flag cities within a radius that grows with magnitude.
- Eruptions: place volcanoes on subduction arcs, rifts, ridges and hotspot tracks. The global VEI table must be divided among the world's volcanoes, and multiplied by a factor for planet size and tectonic activity. Arc volcanoes should get most of the large explosive events; hotspots and rifts more effusive ones (not verified here).
- Ash, cheap version: an ellipse or Gaussian plume along the seasonal wind vector at the vent, with length scaled by wind speed and column height, thickness decaying with distance. Run it for the eruption's month so season matters. Tephra2 is the upgrade, but needs a vertical wind profile, whereas the Orogen climate docs describe near-surface winds; a synthetic profile (stratosphere or jet-level wind) would be needed.
- Volcanic winter, cheap version: forcing F = −20 to −25 x AOD for Pinatubo-class, saturating for larger events; cooling about 0.4 K per W/m² at peak; exponential recovery with an e-folding time of roughly 1–2 years. Tropical eruptions affect both hemispheres, high-latitude ones mostly one.
- Tsunami, cheap version: trigger from subduction earthquakes above about M7.5, large coastal or submarine eruptions, flank collapse or ocean impacts. Propagate arrival time over the ocean mesh by fast marching with speed sqrt(g·h); decay amplitude with distance; shoal with Green's law; inundate coastal cells below the run-up height, reaching a limited distance inland. Good enough for "which ports are destroyed and when"; not for real hazard figures.
- Floods and drought: Orogen's published climate is a mean seasonal cycle (see section 5), so year-to-year variability has to be added. Option: per-region multiplicative rainfall anomaly from a red-noise (AR(1)) process with spatial correlation, plus a few slow oscillation modes and volcanic offsets. Then compute SPI/SPEI-like thresholds for drought, and trigger floods on high-percentile wet seasons in large catchments, using HAND over the river network for extent.
- Famine: food per cell = Orogen farmland/people capacity x yield multiplier(temperature anomaly, rain anomaly, ash thickness) with storage and trade buffering. Famine when stored plus imported food falls short for the population; two bad years in a row should matter much more than one.
- Epidemic: yearly or weekly SIR/SEIR per settlement with coupling proportional to trade flow; seeded at ports or animal reservoirs; susceptibility raised by famine. A few dozen lines of custom code is likely simpler than adopting a library.
- Effects on states: reduce population, stores, infrastructure and legitimacy; derive unrest from food per head, elite competition and recent shocks; let rebellion, migration, invasion or succession crisis fire from unrest thresholds. Keep shock and response separate so resilient states can absorb a disaster, consistent with the caution in the 536 literature.
- Drama versus realism: real super-eruption and kilometre-impactor rates mean they almost never occur in a few thousand years of history. Provide a "drama multiplier" per hazard and a forced-event option, and log whether an event was sampled or authored.

Suggested event menu:

| Event | Physical anchor in the world | Footprint | Main effects |
|---|---|---|---|
| Eruption | arcs, rifts, hotspots | wind plume, lava radius | deaths, lost harvests, relics buried |
| Volcanic winter | large eruption | global/hemispheric anomaly | famine, migration |
| Earthquake | boundary class | radius by magnitude | city damage, river shifts |
| Tsunami | subduction quake, impact | coastal travel-time field | ports destroyed, fleets lost |
| River flood / avulsion | big catchments, deltas | HAND along rivers | harvest loss, new fertile silt, capital moves |
| Drought / megadrought | dry margins, variability | correlated regions | famine, nomad pressure |
| Long climate shift, sea level | forcing change | planet-wide | farming belts move, land bridges |
| Plague | trade graph, ports | network | population loss, labour and religious upheaval |
| Impact | random location | blast, crater, tsunami | local annihilation, possible winter |
| Succession crisis, schism, revolt, invasion | state and culture graph | political | splits, wars, new dynasties |
| Magical cataclysm | authored or tied to features (ley lines along plate boundaries) | any of the above footprints | reuse physical effects with new causes |

### Gaps
- Per-class earthquake rates, b-values and exact tapered Gutenberg-Richter parameters were not retrieved.
- No sourced split of eruption rates by tectonic setting.
- EVA equations and licence not retrieved; no verified aerosol lifetime figure.
- Synolakis run-up coefficients not retrieved; no validated cheap tsunami model for synthetic worlds found.
- No library was found that combines a trade network with metapopulation SIR for historical settings ready to use.
- No open-source Turchin structural-demographic implementation was found.
- No sourced quantitative mapping from disaster magnitude to population loss or state collapse.

## 2. Event and story systems in games and simulations, and how they trade realism for drama

### Takeaway
There are four reusable patterns: deep causal simulation (Dwarf Fortress), a pacing director that picks events by game state (RimWorld, Left 4 Dead), condition-and-weight content units (Paradox events, storylets), and event-first-then-explain mythic history (Caves of Qud). For RPG inspiration, a hybrid works best: physical simulation proposes, a director and storylets shape, and a sifter and narrator select and tell.

### Cited Findings
- Dwarf Fortress generates a world and simulates its history for a chosen number of years before play; Legends mode lets players browse civilisations and every historical figure (search summary) — [Wikipedia](https://en.wikipedia.org/wiki/Dwarf_Fortress), [Gamasutra Q&A](https://gamasutra.com/design/q-a-dissecting-the-development-of-i-dwarf-fortress-i-with-creator-tarn-adams)
- RimWorld's storyteller is an algorithm that picks events from a categorised database using statistics about the game state, framed by Sylvester as serving story generation over conventional game design (search summary) — [Game Developer](https://gamedeveloper.com/design/rimworld-dwarf-fortress-and-procedurally-generated-story-telling), [GDC Vault talk](https://gdcvault.com/play/1024686/-RimWorld-Contrarian-Ridiculous-and)
- Storytellers consider wealth, colonist and animal counts, recent deaths or serious injuries and time since the last major event; Cassandra follows rising challenge with breathing room, Phoebe spaces disasters further apart, Randy is effectively random. An adaptation score grows over time and drops when the colony takes damage; threat points scale with difficulty; definitions live in XML (StorytellerDef) and C# (fetched, community wiki) — [RimWorld Wiki: AI Storytellers](https://rimworldwiki.com/wiki/AI_Storytellers)
- Left 4 Dead's AI Director paces by cycling between build-up, peak and relax according to estimated player intensity (search summary, mainly secondary; Booth's slides were located but could not be read) — [Booth slides](https://cdn.fastly.steamstatic.com/apps/valve/2009/ai_systems_of_l4d_mike_booth.pdf), [Game Developer](https://gamedeveloper.com/design/structure-or-ai-director-)
- Drama management is surveyed by Roberts and Isbell as a coordinator that tracks narrative progress and directs agents or objects; Façade selects dramatic "beats" using priority and preconditions-style tests (search summary) — [survey PDF](https://www.cs.uky.edu/~sgware/reading/papers/roberts2008survey.pdf), [Mateas and Stern](https://faculty.cc.gatech.edu/~isbell/classes/reading/papers/MateasSternGDC03.pdf)
- Storylets are small, recombinable content units unlocked by state ("qualities"); salience-based narrative instead picks the most applicable unit automatically (search summary) — [Emily Short: storylets](https://emshort.blog/tag/storylets/), [Beyond Branching](https://emshort.blog/2016/04/12/beyond-branching-quality-based-and-salience-based-narrative-structures/)
- Crusader Kings III fires events through on_actions (hooks and regular pulses), including weighted random lists with weight multipliers; Paradox dropped CK2's mean-time-to-happen approach, citing performance, reliability and weighting problems (search summary) — [Dev Diary 30](https://forum.paradoxplaza.com/forum/developer-diary/crusader-kings-3-dev-diary-30-event-scripting.1397140/), [CK3 wiki: Event modding](https://ck3.paradoxwikis.com/Event_modding)
- Caves of Qud: Grinblat and Bucklew's system uses a state machine and replacement grammar; it first decides that a historical event happens, then rationalises a cause from the historical entities' state, avoiding a full causal simulation (search summary; paper PDF could not be text-extracted) — [paper](https://pcgworkshop.com/archive/grinblat2017subverting.pdf), [GDC Vault](https://gdcvault.com/play/1025379/Procedurally-Generating-History-in-Caves)
- Qud's sultan histories: origin event, eight core life events drawn from 17 types, filler events for rulership and regions, death; accounts appear as "gospels" and as tomb inscriptions that exaggerate, omit or alter; events create relics, rename places, add epithets and monuments (fetched, community wiki) — [Qud wiki: Sultan history](https://wiki.cavesofqud.com/wiki/Sultan_history)

### Inferences
Realism-to-drama spectrum and injection patterns:

| Pattern | How events get in | Realism | Drama control | Fit |
|---|---|---|---|---|
| Hazard sampling | rates from map | high | low | baseline physical events |
| Director (RimWorld, L4D) | chooses timing/severity from state and tension | medium | high | pacing a campaign era |
| Scripted/weighted events (Paradox) | trigger + weight + options on a pulse | medium | high, authored | social and political events |
| Storylets | any unit whose preconditions hold | medium | high | modular quests and crises |
| Event-first myth (Qud) | pick event, invent cause | low | very high | ancient past, religions, magic |
| Deep agent sim (DF) | emergent | high-ish, costly | low | long-term goal, not a starting point |

- Recommended injection design: one event schema (id, type, date incl. month, location/footprint, magnitude, cause links, effects, source = sampled | director | user | scripted, visibility/legend variants). Four entry points feed one queue: (1) hazard samplers, (2) director, (3) user "god button" and timeline file (YAML/JSON), (4) rule triggers/storylets reacting to state or to earlier events.
- A director should alter *which* plausible event happens and *when* (re-weighting, choosing a target among at-risk cells), not break physics: for example, choose the volcano near the golden-age capital. Offer a realism slider from 0 (pure sampling) to 1 (full director).
- Use pulses with weights, not per-entity mean-time-to-happen checks, following Paradox's reported experience.
- Seed the random streams separately per system so that injecting one event does not reshuffle all unrelated history; this makes "what if" branches comparable.
- Magical cataclysms can be implemented as authored events that reuse physical effect functions (a "curse winter" is a forcing; a "sunken kingdom" is a local elevation edit), so they stay consistent downstream.
- Event-first rationalisation is useful for the pre-simulation mythic age and for in-world false explanations of real simulated disasters.

### Gaps
- No primary Bay 12 source on Dwarf Fortress's history-event algorithm was retrieved.
- RimWorld cycle parameters (on/off days, points formula) were not retrieved.
- Exact CK3 event syntax and console triggering were not verified (the wiki page failed to load on direct fetch).
- No controlled comparison of realism versus drama approaches was found; the table above is judgement.

## 3. Existing simulators that allow user-triggered or scripted events or mods

### Takeaway
Freeciv has the most explicit documented scripting of disasters, civil war and climate change (on its own tile map); Unciv has data-driven events; Azgaar has editable zones but no war or event simulation; WorldBox is the easiest interactive disaster toy but is not open source (not verified here). None was found that can consume an Orogen planet directly.

### Cited Findings
Freeciv / Freeciv21
- Ruleset `script.lua` connects handlers with `signal.connect()`; signals include `turn_begin`, `city_destroyed`, `city_transferred`, `disaster_occurred(disaster, city)`, `pulse` and others; modules include find, effects, notify, server and edit. These docs are from the Freeciv21 fork (Longturn) (fetched) — [Freeciv21 scripting docs](https://longturn.readthedocs.io/en/latest/Modding/Rulesets/script.html)
- `edit` functions include `climate_change(type, effect)`, `unleash_barbarians(tile)`, `civil_war(player, probability)`, `place_partisans(...)`, unit creation and terrain change (fetched) — [same docs](https://longturn.readthedocs.io/en/latest/Modding/Rulesets/script.html)
- Freeciv (since 2.5) defines disaster types in the ruleset with requirements, frequency and effects such as DestroyBuilding, ReducePopulation and EmptyFoodStock; a `disasters` server setting controls frequency or disables them. Requirements can reference things like rivers or adjacent mountains (search summary) — [example ruleset](https://modpack.freeciv.org/2.5/ancients-2.5-0/ancients/game.ruleset), [forum example](https://forum.freeciv.org/f/viewtopic.php?p=96864), [Redmine](https://redmine.freeciv.org/issues/1231)
- A Lua `disaster(disaster, city)` call is mentioned in a Freeciv forum thread; whether it works in current versions was not confirmed (search summary) — [forum](https://forum.freeciv.org/f/viewtopic.php?p=97845)

Unciv
- `Events.json` defines events with name, text, presentation (None picks a random choice; Alert; Floating) and choices; each choice has text and "uniques" that are triggered and can gate availability. Events are fired by the "Triggers a [event] event" unique (fetched) — [Unciv modder docs](https://yairm210.github.io/Unciv/Modders/Mod-file-structure/5-Miscellaneous-JSON-files/), [uniques developer page](https://yairm210.github.io/Unciv/Developers/Uniques)
- The auto-generated list of implemented uniques is documented (disaster-specific ones not checked) — [uniques reference](https://yairm210.github.io/Unciv/Modders/uniques)

Azgaar Fantasy Map Generator
- Zones are "highlighted areas" for invasions, rebels, plagues, famines or disasters; generated placement follows the economy (invasions on rich border land, rebels or tax revolts in unstable states, disease in busy markets and ports, famine in the poorest countryside). Users can add a zone, paint cells and set type, colour and description (Tools, Zones, Shift+Z) (fetched) — [Knowledge Base](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/Knowledge-Base)
- With a connected AI key or local model, "Azgaar Assistant" can create, remove and move zones and other elements as proposals the user applies (fetched) — [Knowledge Base](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/Knowledge-Base)
- Wars are not simulated; states can be set to "Enemy" relations. A battle simulator resolves fights between regiments (search summary) — [Knowledge Base](https://github.com/Azgaar/Fantasy-Map-Generator/wiki/Knowledge-Base), [Battle Simulator wiki mirror](https://github-wiki-see.page/m/Azgaar/Fantasy-Map-Generator/wiki/Battle-Simulator)

WorldBox
- God powers include a "Nature and Disasters" group and destruction powers (earthquakes, volcanoes, acid rain and others); World Laws toggle natural and other disasters; community mods add plagues, volcano types and more (search summary; third-party and possibly dated) — [Wikipedia](https://en.wikipedia.org/wiki/WorldBox), [DisasterBox mod](https://www.moddb.com/mods/disasterbox)

Dwarf Fortress
- Legends mode exports XML; DFHack's `exportlegends` produces a richer `legends_plus.xml`; LegendsViewer-Next is named as the current viewer (search summary) — [DF wiki XML dump](https://dwarffortresswiki.org/index.php/XML_dump), [DFHack docs](https://dfhack.readthedocs.io/en/latest/docs/tools/exportlegends.html), [Legends viewer](https://dwarffortresswiki.org/Utility:Legends_viewer)

### Inferences
- Options: (a) build a small custom sim that reads Orogen exports (best fit and full event control); (b) import an Orogen heightmap or climate into Azgaar and annotate disasters as zones (cheapest, mostly static); (c) convert to a Freeciv scenario and write Lua disasters (real scripted turns, but coarse square/hex map and conversion work); (d) borrow Unciv's JSON event shape and Freeciv's requirements/frequency/effects shape as schema models.
- Check licences before copying code: Freeciv and Unciv are believed to be GPL and MPL respectively, and Azgaar MIT; none of these was verified in this research.

### Gaps
- Azgaar zone generator source, any scripting API, and whether zones affect later simulation were not verified (a guessed source URL returned 404). The wiki's Chronicle page was not read.
- No official WorldBox wiki or modding documentation retrieved.
- Whether any of these can import an Orogen map faithfully was not tested.

## 4. Turning an event log into readable chronicles and RPG hooks

### Takeaway
Treat it as a pipeline: structured log with causal links, then story sifting to find interesting chains, then templated or grammar-based narration with biased in-world viewpoints, then hooks made from unresolved consequences.

### Cited Findings
- Story sifting means querying a large simulation event log for compelling sequences. Felt is a declarative query language for such patterns; Winnow (Kreminski et al., AIIDE 2021) detects partially complete patterns incrementally and compiles to Felt-like patterns; Winnow is on GitHub (search summary) — [Felt](https://mkremins.github.io/publications/Felt_SimpleStorySifter), [Winnow paper](https://doi.org/10.1609/aiide.v17i1.18903), [Winnow repo](https://github.com/mkremins/winnow)
- Tracery is an Apache-2.0 JSON grammar text generator with Node and Python ports (search summary) — [galaxykate/tracery](https://github.com/galaxykate/tracery), [PyPI](https://pypi.org/pypi/tracery)
- Ink is inkle's MIT-licensed narrative scripting language (search summary) — [inkle/ink](https://github.com/inkle/ink), [inkle](https://inklestudios.com/ink/)
- Caves of Qud presents history as in-world accounts with variant retellings, assembled from templates and era-specific vocabularies, with relics, renamed places and monuments as physical traces (fetched, community wiki) — [Qud wiki](https://wiki.cavesofqud.com/wiki/Sultan_history)
- Dwarf Fortress XML exports are consumed by external legends browsers (search summary) — [DF wiki](https://dwarffortresswiki.org/index.php/XML_dump), [Legendary Gopher](https://awesome.ecosyste.ms/projects/github.com%2Fschmichael%2Flegendarygopher)

### Inferences
- Log fields needed for good prose: who, what, where (place name and cell), when (year and season), magnitude, casualties/effects, `caused_by` ids, witnesses/cultures, artefacts and sites created.
- Salience score = scale of effect x rarity x number of named entities touched x length of causal chain; only the top events go into the chronicle, the rest remain queryable.
- Sifting patterns to start with: eruption then famine then revolt; plague after a trade boom; succession crisis during drought then invasion; city destroyed then refounded; prophecy followed by a matching disaster.
- Narration tiers: (1) deterministic templates for a factual annal; (2) Tracery grammars per culture for voice; (3) optional LLM rewriting of a sifted chain, constrained to supplied facts, with the structured log kept as canon.
- Unreliable chronicles: each culture sees only events it could know of, dates them in its own calendar, assigns its own cause (gods, curse, enemy), and loses detail with age.
- RPG hook generators from state: ruins buried by ash with a known former wealth; relic lost in a tsunami; rival claimants after a succession split; a sleeping volcano whose long repose a sect misreads; plague-emptied province being resettled; old land bridge now drowned with sites offshore; sealed granary; heresy born from a year without summer. Each hook = place + loss or secret + interested factions + current pressure.

### Gaps
- No ready-made open-source "event log to fantasy chronicle" tool was found.
- Maintenance status and licence of Felt and Winnow were not checked.
- No evaluation of LLM chronicle generation faithfulness was researched.

## 5. Feeding events back into terrain and climate (World Orogen, public documentation only)

### Takeaway
Orogen documents two climate controls useful for events (a radiative forcing of ±30 W/m² and a ±50% evaporation scale), an Import tool that re-runs climate on any edited heightmap, and rich data exports; it documents no sea-level control, no transient or event-driven climate, and no headless API for external events. Long-term climate epochs are feasible by re-running; short volcanic winters are better handled as anomalies in the civilisation sim.

### Cited Findings
- Evolution exposes planet Temperature (−30 to +30 W/m²) and Precipitation (±50%): `greenhouseWm2` is a radiative forcing in the energy balance and `precipScale` scales evaporation, so ice, winds, currents and rain respond; they change climate only; links carry `greenhouse=` and `rain=` — [orogen v2/README.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/v2/README.md)
- The same two controls exist on Import; releasing a slider re-finishes the map — [orogen docs/import.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/docs/import.md)
- Developer-recorded Earth global mean temperature changes for forcings of −30 / −28 / −24 / −20 / −10 / +10 / +20 / +30 W/m²: −64.5 / −47.6 / −27.6 / −19.1 / −8.0 / +6.0 / +11.5 / +16.6 °C. Sea ice reaches 96% of the sea at −28. The slider moves in steps of 2 and was deliberately left uncalibrated to keep runaway effects — [orogen plans/V1_NEW_CLIMATE_PLAN.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/plans/V1_NEW_CLIMATE_PLAN.md) (a plan/decision log, so figures may have drifted)
- The same note records global rain x0.34 at −20 W/m² and x2.3 at +30, about twice the real world's hydrological sensitivity — [V1_NEW_CLIMATE_PLAN.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/plans/V1_NEW_CLIMATE_PLAN.md)
- A climate rebuild plan lists axial tilt as fixed at 23.4° unless a control is requested (planning document) — [orogen plans/CLIMATE_REBUILD_PLAN.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/plans/CLIMATE_REBUILD_PLAN.md)
- Import accepts a 2:1 equirectangular greyscale heightmap (black = ocean, brighter = higher land, "white 6 km"), runs climate, rivers, lakes, ice age, land cover and food, with optional erosion; imported maps have no plates, history or Geology view and cannot be shared by planet code — [docs/import.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/docs/import.md)
- Exports include a 16-bit heightmap with sea floor (−11 to +9 km), a 16-bit land heightmap (0 to +9 km, sea black, re-importable), land mask, Köppen classes, rivers and lakes, temperature, precipitation, pressure, wind (speed, east and north parts), ocean currents, ice, aridity, growing season, rain seasonality and others by year/January/July; Plates (data = plate number; Generate and Evolution), rocks, deposits, districts as GeoJSON/CSV; food layers including farmland, people per km² and soil. A README in the ZIP records units and scales — [docs/shared.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/docs/shared.md)
- Evolution saves the whole history and detailed moment to an `.orogen` file — [docs/evolution.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/docs/evolution.md)
- World Orogen's code is GPL-3.0; the README says maps made with it are the user's to use — [orogen README.md](https://github.com/rossbalch/planet_heightmap_generation/blob/main/README.md)

Reference values for sea level
- Last Glacial Maximum sea level was roughly 120 m below present (a model fit gives 118.7 m; some records suggest about 140 m) (search summary) — [IPCC AR4 6.4.3.2](https://archive.ipcc.ch/publications_and_data/ar4/wg1/en/ch6s6-4-3-2.html)

### Inferences
- Volcanic winters should not be produced by dragging the slider to the eruption's peak forcing. The documented Earth response (−8 °C at −10 W/m², about 0.8 K per W/m² and steeper further out) is an equilibrium response with ice feedback, whereas the cited volcanic transient figure is about 0.41 K per W/m². A −3 W/m² event run to equilibrium would likely cool several times more than Pinatubo did. Better: run Orogen once at, say, −4 or −6 W/m², take the per-cell difference from baseline as a spatial pattern, rescale it to the wanted global cooling, and let it decay over a few years.
- Climate epochs library: pre-run a handful of states (for example −6, −2, 0, +4, +8 W/m², dry and wet precipitation variants) for the same world, export temperature, rain, ice and farmland data, then interpolate in the civilisation sim. This needs no changes to Orogen.
- Sea-level change: take the heightmap with sea floor, decode to metres, subtract the sea-level change, clamp below zero to black, re-encode as a land heightmap and re-run Import. Ice-age lows near −120 m open land bridges. Check the grey scale carefully: the export is documented as 0 to +9 km but Import as "white 6 km", which may mean a rescale is needed or one document is out of date. Re-import also redraws rivers and loses plate/geology data, so keep those from the original world and align by lat/lon.
- At coarse resolution and for a 100 m change, many coasts may barely move; the sim can compute inundation itself from the exported elevation, using Orogen only to refresh climate.
- Local terrain events (caldera, crater, landslide dam, sunken city) can be heightmap edits followed by Import with erosion sliders at 0 so the map is used as drawn; for most events an overlay in the sim is sufficient.
- Tectonic hazard sources: since the documented Plates data export is only a plate number, boundary type and relative motion may have to be inferred (plate edges plus elevation patterns and rocks) or read from the planet file; neither is documented in what was read.

### Gaps
- No documented sea-level slider or offset was found in the files searched; searches were keyword-based and not a full read of all docs.
- No documented headless or scripting interface for running Orogen climate in batch was confirmed (README mentions developer check scripts; they were not examined or run).
- The `.orogen` file format and whether plate velocities or boundary types are retrievable were not established from documentation read.
- Orogen's interannual variability was not described in the material read; treating its climate as a mean seasonal cycle is an inference.
- Greenland (about 7.4 m) and Antarctica (about 58 m) sea-level equivalents are from background knowledge and were not verified.
