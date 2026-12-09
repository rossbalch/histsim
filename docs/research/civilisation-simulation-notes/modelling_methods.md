# Modelling methods and libraries for a civilisation / world-history simulation on a generated planet

Research date: 2026-12-04. Nothing was installed or run.

How to read these notes:
- "(search summary)" means the claim comes from a web search tool's summary of the linked page and the page itself was not opened. Verify before relying on it.
- Everything under "Inferences" is design advice or background knowledge from the researcher. It is not sourced fact, and the formulas and numbers there are starting guesses to tune.

## 0. Starting point: what World Orogen already computes

### Takeaway
World Orogen already has a farming / ways-of-life layer (soil, growing season, irrigation, staple foods, lifestyle, people per km²), and a prototype crop-spread model was built and then moved to a branch. The history simulation should consume these rather than rebuild carrying capacity from raw climate.

### Cited Findings
- The farming model computes growing season (monthly warmth × wetness), soil quality from parent material and climate, slope and waterlogging, irrigation from floodplains, canals and lakes, and selectable techniques (flood farming, canals, terraces, raised fields) — [V2_FARMING_PLAN.md (local)](https://github.com/rossbalch/planet_heightmap_generation/blob/main/plans/V2_FARMING_PLAN.md)
- It has staple food archetypes (paddy, cool-season and warm-season grains, roots and tubers, livestock, fish, wild foods) and lifestyles (Farming, Herding, Gathering); gatherers keep their way unless farming or herding would feed 10× as many; People counts each place by way of life, with a fallow correction for poor tropical soils; exports include Staple food and Lifestyle index maps — [same file](https://github.com/rossbalch/planet_heightmap_generation/blob/main/plans/V2_FARMING_PLAN.md)
- A crop-spread model (3–8 hearths, per-crop multi-source Dijkstra with costs: flat farmable 1/km, hills up to +4, desert +4, river ×0.5, coast ×0.7, open sea expensive) was built, then taken out of that release and kept on branch `farming-spread`; real crop varietals are on branch `crops`; a "cradles of civilization" scoring view was built and removed to be redone later — [same file](https://github.com/rossbalch/planet_heightmap_generation/blob/main/plans/V2_FARMING_PLAN.md)

### Inferences
- The cradle score described there (dense taxable grain in a heartland, circumscription, water works, navigable water, herders nearby) is a ready seed for the state-formation rule.

### Gaps
- Only the plan document was read. Which parts are merged into the current main branch, and the exact export file formats, were not checked in code.

## 1. Carrying capacity, population, dispersal, subsistence

### Takeaway
Use per-cell carrying capacity by subsistence mode plus logistic growth and cost-weighted migration (a Fisher-KPP / wave-of-advance process). This is well established, cheap, and GPU-friendly.

### Cited Findings
- Timmermann & Friedrich (2016) built a reaction-diffusion human dispersal model forced by time-varying temperature, net primary production (NPP), desert fraction and sea level over 125,000 years (search summary) — [Nature doi](https://www.doi.org/10.1038/nature19365)
- Annual NPP as a carrying-capacity proxy has been questioned: a later study argues a seasonal bottleneck explains much of the variation in population density per unit NPP (search summary) — [PMC7611941](https://pmc.ncbi.nlm.nih.gov/articles/PMC7611941)
- Tallavaara, Eronen & Luoto (PNAS) found NPP, biodiversity and pathogen stress strongly shape global hunter-gatherer density; biodiversity matters mainly in low-productivity regions, pathogens (negative) in high-productivity ones (search summary) — [PMC5819417](https://pmc.ncbi.nlm.nih.gov/articles/PMC5819417); their analysis code/document is on [Zenodo](https://zenodo.org/records/1069787/files/Tallavaara_Data_analyses.pdf)
- Ammerman & Cavalli-Sforza estimated the European Neolithic farming front at about 1 km/year and modelled it with Fisher's wave of advance, where front speed depends on growth rate and mobility (search summary) — [PMC1885568](https://pmc.ncbi.nlm.nih.gov/articles/PMC1885568)
- Heterogeneous-landscape extensions find that a high enough mountain barrier stops the wave (search summary) — [arXiv q-bio/0505013](https://arxiv.org/pdf/q-bio/0505013)
- Sources disagree on whether interaction with foragers slows or speeds the farming front; it depends on model assumptions (search summary) — [arXiv 1203.4471](https://www.arxiv.org/pdf/1203.4471), [PMC7237037](https://pmc.ncbi.nlm.nih.gov/articles/PMC7237037)
- A numerical scheme paper exists for stable finite-difference growth-and-diffusion on a map (search summary) — [arXiv 1502.04483](https://arxiv.org/pdf/1502.04483)

### Inferences
- Carrying capacity per cell and per mode: K_mode = area × density_mode(food potential) × technology multiplier × disease factor. Take food potential from Orogen's People/Staple/Lifestyle layers. Add a disease penalty for hot wet cells, in the spirit of Tallavaara.
- Growth: dP = r·P·(1 − P/K) per step, plus migration flux to neighbours proportional to the difference in crowding (P/K) divided by travel cost. The classic front speed is v = 2·sqrt(r·D), which lets D be calibrated. For example, r = 0.02/yr and v = 1 km/yr give D = 12.5 km²/yr.
- Demic and cultural spread should both exist: farmers migrate (carrying language and culture), and foragers adopt farming with a contact-dependent probability. This gives language replacement in some places and continuity in others.
- Jump dispersal (rare long moves along coasts and rivers) is needed for islands and for dramatic migrations; pure diffusion will not produce them.
- Subsistence as a per-population attribute: forager, fisher, pastoralist, swidden, rain-fed farmer, irrigation farmer. Switch when the alternative's K exceeds the current one by a threshold (hysteresis), as Orogen's 10× gatherer rule already does.
- Climate shocks drive drama: multiply K each year by a spatially correlated random field with larger variance in rain-marginal cells; add rare volcanic winters, floods, and river course changes. Famine is P exceeding the shocked K.
- Epidemics: an SIR-type event spreading on the trade graph, with higher virulence on first contact between long-separated regions.

### Gaps
- No verified per-biome or per-subsistence density table was collected (Binford's ethnographic data and HYDE are candidates; neither was checked).
- No open-source, ready-to-use human dispersal code for custom maps was found or verified.

## 2. Settlement placement and trade routes

### Takeaway
Score cells for settlement suitability, then derive routes by least-cost paths over a mode-aware cost graph (land, river, coast, sea). Stanford ORBIS is the best-documented precedent for the cost network.

### Cited Findings
- ORBIS simulates travel time and cost over a Roman network of roads, rivers and sea routes (reported as 678 nodes and 1104 links), with seasonal sea travel over monthly wind conditions (search summary) — [ISAW exhibition page](https://isaw.nyu.edu/exhibitions/space/orbis.html), [Scheidel paper](https://www.ltrr.arizona.edu/~rtouchan/Mediterranean_publications/scheidel.pdf)
- ORBIS v2 edge and node tables are published (search summary; licence not checked) — [Stanford PURL](https://purl.stanford.edu/mn425tz9757)
- Azgaar's Fantasy Map Generator is MIT-licensed (copyright Max Haniyeu) (page fetched) — [LICENSE](https://github.com/Azgaar/Fantasy-Map-Generator/blob/master/LICENSE)

### Inferences
- Settlement score: food within about a day's walk, fresh water, river confluence / ford / estuary / sheltered harbour bonus, mouth of a pass, resource deposits (salt, metals), defensibility, minus flood and disease risk. Place greedily by score with a minimum spacing that grows with settlement rank, and re-evaluate as technology changes the weights.
- Town size from hinterland surplus plus trade throughput. This yields rank-size hierarchies without hand placement.
- Cost graph: per-edge cost = distance × terrain/slope factor (Tobler's hiking function is the usual land choice) with cheap river-downstream and sea edges and transshipment penalties at ports. Seasonal wind and ice from Orogen's climate can modify sea edges.
- Trade volume between towns i and j: gravity form (surplus_i × demand_j / cost^b), filtered by complementary resources. Route traffic is accumulated along shortest paths; heavily used edges become roads that lower their own cost (path reinforcement).
- Goods with high value per weight (spices, silk, tin, gems) should have a much weaker distance decay than grain. This is what makes long chains and chokepoint cities.
- Libraries: scikit-image `MCP_Geometric`, SciPy `csgraph.dijkstra`, NetworkX or rustworkx for graph work; for GPU, many-source distance fields can be done by iterative relaxation in Warp or Taichi, and NVIDIA's cuGraph is not an easy native-Windows option. These are from background knowledge; licences and platform support were not verified in this research.

### Gaps
- The Rihll & Wilson spatial-interaction (settlement hierarchy) model was searched for but not retrieved. Madge et al. (below) includes Alan Wilson as co-author, but the gravity model itself was not read.

## 3. State formation, expansion, collapse

### Takeaway
Combine two layers: the Turchin et al. 2013 cellular warfare model (fully specified in an MIT-licensed Python reimplementation) for where large polities arise, and a per-polity structural-demographic loop for internal crises. Gavrilets/Anderson/Turchin add hierarchical polities that cycle between growth and collapse.

### Cited Findings
Turchin, Currie, Turner & Gavrilets (2013), "War, space, and the evolution of Old World complex societies", PNAS 110:16384:
- A spatial cultural-evolution model on Afroeurasia: ultrasocial traits are binary vectors per cell; military technology originates next to the steppe and diffuses; it explained 65% of variance in observed large-polity distribution, versus 16% without military-technology diffusion (search summary) — [PMC3799307](https://pmc.ncbi.nlm.nih.gov/articles/PMC3799307), [Exeter repository](https://ore.exeter.ac.uk/repository/handle/10871/31320)
- The reimplementation describes discrete two-year time steps over 3000 years (search summary) — [arXiv 1903.11729](https://arxiv.org/pdf/1903.11729v1.pdf)
- Madge et al. reimplemented it from scratch in Python; it agreed well globally with population density and partly with European conflict, but failed to reproduce historical polity shapes; making attacks "greedy" (preferring weak targets) made results worse (page fetched) — [arXiv 1903.11729](https://arxiv.org/abs/1903.11729)
- The code, [alan-turing-institute/guard](https://github.com/alan-turing-institute/guard), is MIT-licensed, needs Python 3.6+ with NumPy/SciPy/matplotlib/pyyaml, and was archived (read-only) on 18 March 2025 (page fetched)
- Default parameters in guard (page fetched): 10 ultrasocial traits; 5 military techs; attack coefficient β=1; elevation defence γ=4; military tech spread probability 0.25 (noted as not specified in the paper); ethnocide min 0.05, max 2 (taken from the authors' APL code), elevation coefficient 1; disintegration base 0.05, size coefficient 0.05, trait protection 2; trait gain mutation 0.0001, loss 0.002; sea attacks on, base distance 1, increment 0.0025 per step (from APL code; paper's 0.025 commented out); attack method "uniform" or "entropy_maximisation"; seeding "steppes" or "uniform" — [parameters.py](https://raw.githubusercontent.com/alan-turing-institute/guard/master/guard/parameters.py)
- Formulas in guard (code fetched): polity power = 1 + β × sum of ultrasocial traits over member cells — [polity.py](https://raw.githubusercontent.com/alan-turing-institute/guard/master/guard/polity.py); defender adds γ × elevation unless attacked by sea; success = max(0, (Pa − Pd)/(Pa + Pd)); ethnocide probability = εmin + (εmax − εmin) × (military techs / 5) − γ1 × elevation, clamped to [0,1]; each attack may copy one randomly chosen military tech to the target with probability σ; traits mutate on and off each step — [community.py](https://raw.githubusercontent.com/alan-turing-institute/guard/master/guard/community.py)
- Disintegration probability in guard = δ0 + max(0, δs × size − δa × mean ultrasocial traits), capped at 1 (code fetched) — [polity.py](https://raw.githubusercontent.com/alan-turing-institute/guard/master/guard/polity.py)

Gavrilets, Anderson & Turchin (2010), "Cycling in the Complexity of Early Societies", Cliodynamics 1:
- Spatial agent-based model in which polities are hierarchical networks of villages that change through conquest, secession and internal processes; predicts continual boom-and-bust cycling; chiefdom growth is offset by rebellion and secession (search summary) — [article](https://journalpub.escholarship.org/cliodynamics/article/38141/galley/28708/download), [author page](https://peterturchin.com/publications/cycling-in-the-complexity-of-early-societies/)
- Related review by Turchin & Gavrilets, "Evolution of Complex Hierarchical Societies" (search summary) — [PDF](https://volweb2.utk.edu/~gavrila/papers/turchin-gavr.pdf)

Structural-demographic theory (SDT):
- Turchin describes elite overproduction (more elite aspirants than positions) as inherently destabilizing (search summary) — [research page](https://peterturchin.com/research/structural-demographic-theory)
- A simple demographic-fiscal formalization with two state variables (population, state finances) is published as a model entry (search summary) — [ASU SES library](https://seslibrary.asu.edu/node/819)
- A 2024 paper applying Turchin's model to Poland reports the original elite equations cannot describe the elite fraction over long periods and proposes a modification (search summary) — [arXiv 2405.01163](https://www.arxiv.org/pdf/2405.01163)
- A third-party "Cliodynamics Replication Project" describes a Python implementation of SDT equations (population, elites, wages, state health, political stress); its quality and licence are unverified (search summary) — [essay](https://bedwards.github.io/turchin/essays/003-mathematics-of-collapse.html)
- HANDY, a related elite-collapse model, has been analysed as always producing crashes in elite-dominated regimes (search summary) — [arXiv 1908.02870](https://arxiv.org/pdf/1908.02870)

Hobby precedent:
- A procedural empire video series by "Fractal Philosophy" uses a Turchin-style "solidarity" cellular automaton (external pressure raises it, internal lowers it; strength = sum over cells; distance from centre matters); version 2 splits cells into cooperator and selfish populations. The code is not open source (page fetched) — [Hackaday](https://hackaday.com/2025/06/25/simulating-empires-with-procedurally-generated-history)

### Inferences
- The guard code is small enough to reimplement directly on Orogen's grid (do not depend on the archived package). Generalisations needed: replace the hard-coded steppe seeding with herding-land cells from Orogen's Lifestyle layer; check elevation units (guard's γ expects the units of its input data, probably km, not verified); rescale probabilities if the time step or cell size differs.
- The Turchin model has no population, economy, people or dynasties, so alone it gives shifting colours rather than stories. Add per polity:
  - population N and surplus per head (from K − N: crowding lowers wages)
  - elite count E, growing faster when wages are low (surplus flows to elites) and shrinking through war and purges
  - treasury S = taxes − army − elite stipends
  - political stress ψ = f(low wages, elites per position, fiscal distress)
  - asabiya / cohesion A per province, rising on hostile frontiers and decaying in the secure core (Turchin's metaethnic frontier idea, from background knowledge)
  - when ψ crosses a stochastic threshold: civil war, succession split along culture/terrain lines, or reform
- Expansion cost: military reach should decay with travel cost from the capital (reusing the trade cost graph), which creates natural size limits and sea or river empires.
- Formation: a chiefdom or state appears where taxable-grain population within a heartland passes a critical mass and circumscription is high; Orogen's removed cradle score already encodes this.
- Characters (rulers, generals, prophets) can be lightweight agents attached to polities, with traits that perturb probabilities. This supplies RPG hooks at little cost.

### Gaps
- Original paper equations could not be read (PMC showed a browser check, PNAS returned 403, Europe PMC returned an error), so the formulas above are from the reimplementation.
- The Gavrilets model equations could not be extracted (empty page).
- The authors' original APL code location and licence were not found.

## 4. Culture, language, religion, technology diffusion, names

### Takeaway
Treat culture, language and faith as separate lineage trees attached to population groups, spreading by migration and contact; use cost-weighted spread and drift/split rules. For names, apply sound changes down the language tree.

### Cited Findings
- Axelrod's culture model gives each agent a vector of categorical features and local interaction; a standard review of when diversity survives is Flache & Macy (search summary) — [NetLogo model](https://ccl.northwestern.edu/netlogo/models/community/Axelrod_Cultural_Dissemination), [arXiv 2507.19757](https://arxiv.org/pdf/2507.19757)
- Azgaar's culture spread assigns culture types by origin terrain, with per-type expansionism, per-biome entry costs (native biome cheap, 10), penalties for changing biome or crossing water, all divided by expansionism, until a cost budget is exhausted. Numbers differ between wiki versions (search summary of a mirror) — [Culture types wiki mirror](https://git.korz.dev/backups/Fantasy-Map-Generator/wiki/Culture-types); project licence MIT (fetched) — [LICENSE](https://github.com/Azgaar/Fantasy-Map-Generator/blob/master/LICENSE)
- Martin O'Leary's `naming-language` generator (apparently JavaScript) is public; it has a LICENSE.md whose type was not shown (page fetched) — [mewo2/naming-language](https://github.com/mewo2/naming-language)
- Lexurgy is a Kotlin sound-change applier; licence not confirmed (search summary) — [reference](https://lexurgy-app.vercel.app/sc/docs/reference)
- `conlangplg`, a Python lexicon generator and sound-change applier, is listed as GPL-3.0 (search summary) — [listing](https://awesome.ecosyste.ms/projects/github.com%2Fclefourrier%2Fconlangplg)
- The classic zompist "sounds" applier is a simple sound-change tool (search summary; licence not checked) — [zompist](https://zompist.com/sounds.htm)
- Forum and modding discussions propose trade as the main technology diffusion channel, with shared religion as a modifier; these are opinion, not research (search summary) — [CivFanatics thread](https://forums.civfanatics.com/threads/how-would-you-solve-the-snowballing-endgame-problem.672991/page-3), [mod issue](https://bitbucket.org/Terkhen/extramodmod/issues/137/technology-propagation)

### Inferences
- Language: each speech community holds a language ID plus an ordered list of sound changes from its parent. Split when contact between two parts (trade flow plus migration) stays below a threshold for N centuries. Borrowing and replacement follow prestige and population ratios. The family tree then falls out of geography.
- Names: write a small own sound-change engine (ordered regex rules over a phoneme inventory, a few hundred lines). This avoids GPL obligations and Kotlin dependencies. Store place names as proto-form + the language that coined them; render through the current speakers' changes so conquered towns keep eroded older names.
- Culture: a short vector of values (e.g. militarism, openness, hierarchy, seafaring) plus discrete traits, drifting slowly and copied with contact; ecology biases drift.
- Religion: network contagion on the trade graph with attributes (universalising vs ethnic, tolerance, organisation); conversion chance rises with ruler adoption and crisis; schism risk grows with extent and distance from the centre.
- Technology: a prerequisite graph where each node has (a) an invention hazard scaled by population × connectivity × relevant environment, and (b) adoption through contact, gated by resources and suitability (no horses without horses, no tin bronze without tin access). Allow loss in small isolated populations. East-west spread being easier than north-south follows automatically if crop adoption depends on climate fit.

### Gaps
- No verified process-based language-diversification model for custom landscapes (Gavin et al. was searched for but not retrieved).
- No academic technology-diffusion model was retrieved.
- Licences of name-generation word lists or Markov-name libraries were not researched.

## 5. Agent-based modelling frameworks and GPU options

### Takeaway
The scale here (thousands to hundreds of thousands of cells, hundreds of polities) does not need a heavy ABM framework. A plain Python core with array code and NVIDIA Warp (Apache-2.0, Windows) for hot loops is the most practical; FLAME GPU 2 is AGPL and C++-oriented.

### Cited Findings
- Mesa is Apache-2.0; Mesa 3 is the current stable line and Mesa 4 is in pre-release (page fetched) — [mesa/mesa](https://github.com/mesa/mesa); Mesa 3 paper — [JOSS](https://joss.theoj.org/papers/10.21105/joss.07668)
- mesa-frames (Polars-backed extension) is Apache-2.0 (search summary) — [repo](https://github.com/tpike3/mesa-frames)
- Agents.jl (Julia) is MIT-licensed (page fetched) — [JuliaDynamics/Agents.jl](https://github.com/JuliaDynamics/Agents.jl)
- FLAME GPU 2: dual-licensed AGPL-3.0-only or commercial; NVIDIA GPUs on Windows and Linux (AMD Linux only); CUDA 12.4+, CMake 3.25.2+, MSVC 2022 or 2026 on Windows; Python bindings `pyflamegpu` via wheels; still release-candidate with possible breaking changes; default GPU RNG engine is Philox (page fetched) — [FLAMEGPU2](https://github.com/FLAMEGPU/FLAMEGPU2)
- NVIDIA Warp is Apache-2.0, runs on Windows x86-64 CPU and CUDA GPUs; older versions had more restrictive NVIDIA licences, and the bundled libmathdx is under an NVIDIA licence; minimum driver depends on the wheel's CUDA version (search summary) — [NVIDIA/warp](https://github.com/NVIDIA/warp), [heise](https://heise.de/-10381872)
- Taichi is Apache-2.0, supports Windows/Linux/macOS with CUDA, Vulkan and other backends; the README as fetched lists Python 3.6–3.10 only and no release date — [taichi-dev/taichi](https://github.com/taichi-dev/taichi)

### Inferences
- Recommended: Python + NumPy (+ Numba) for the first version; move diffusion, distance fields and per-cell updates to Warp if wanted. The RTX 4070 Ti is well beyond what this grid needs.
- Polity-level logic (wars, successions, diplomacy) is branchy, sequential and small; keep it on CPU. GPU suits only per-cell fields.
- GPU parallel reductions and atomics can make floating-point results vary between runs. Keep history-deciding sums on CPU or use integer accumulation.
- Mesa adds scheduling and visualisation but its per-object agents are slow and give little for a field-plus-polity design. Agents.jl is a good choice only if the user wants Julia.
- Taichi's Python version ceiling and development pace are a risk; check PyPI before choosing it. (The 3.10 ceiling in the README may be stale.)

### Gaps
- Agents.jl current version and GPU support were not stated on the fetched page.
- Latest release dates for Warp, Taichi, FLAME GPU 2 and Mesa were not confirmed.
- The FLAME GPU licence of older releases was not compared.

## 6. Open research code and hobby projects on generated maps

### Takeaway
No verified, maintained, permissively licensed drop-in simulator that accepts an external planet map was found. Several projects are useful as design references, and guard (MIT) and Azgaar (MIT) are safe to borrow from.

### Cited Findings
- [guard](https://github.com/alan-turing-institute/guard): MIT, archived 2025; Earth-data oriented (page fetched)
- [Azgaar Fantasy Map Generator](https://github.com/Azgaar/Fantasy-Map-Generator): MIT; has cultures, states and religions layers (licence fetched; features from search summary)
- [SongsOfGPL](https://github.com/Calandiel/SongsOfGPL): Lua source of the unreleased Songs of the Eons 0.3 game; original world generator not included; 723 commits, 68 open issues; licence file not displayed, name suggests GPL (page fetched). Design devlogs: [itch.io](https://demiansky.itch.io/songs-of-the-eons/devlog/66412/why-does-a-living-world-matter)
- [RyanBabij/WorldSim](https://github.com/RyanBabij/WorldSim): C++17 fantasy world sim; "public domain for now" with a stated intention to change later; pre-alpha; civilisation features still planned (page fetched)
- Other repositories surfaced but not opened; licences, activity and quality unverified (search summary): [historia](https://github.com/yetty123/historia) (fork [Smoss/historia](https://github.com/Smoss/historia); economic agent history on generated maps), [ftomassetti/civs](https://www.github.com/ftomassetti/civs) (Clojure; migrations, languages, settlements), [javolio/World-Generator](https://github.com/javolio/World-Generator/blob/master/README.md) (Java), [lvn/god-complex](https://github.com/lvn/god-complex) (Python), [greenthepear/Anaxim](https://github.com/greenthepear/Anaxim) (cell migration on a PNG map), [Aperocky/prehistoric](https://github.com/Aperocky/prehistoric/blob/master/README.md), [dattasid/MapSim](https://github.com/dattasid/MapSim), [flokey82/genworldvoronoi](https://beta.pkg.go.dev/github.com/flokey82/genworldvoronoi) (Go), [Nick Peters-Luciani history generator](https://nick-peters-luciani.github.io/historygenerator.html)

### Inferences
- Build a custom simulator. Adapting any of these to a spherical Orogen world with seasonal climate would likely cost more than writing the core.
- Do not copy code from GPL or unlicensed repositories into the project unless GPL is acceptable; read them for ideas only.

### Gaps
- Dwarf Fortress world-history design talks, Ultima Ratio Regum, and similar devlogs were not researched in this pass.
- Only one general GitHub search was run; the list is not exhaustive.

## 7. Role of LLMs (local narration and leader decisions)

### Takeaway
Use the LLM mainly as a chronicler over a structured event log, after the fact. Letting it decide leader actions is possible with grammar-constrained choices, but it brings reproducibility, consistency and numeracy problems; 12 GB fits roughly 8–12B-class quantised models.

### Cited Findings
- Gemma 4 was released 2 April 2026 under Apache-2.0, with a 12B variant on 3 June 2026; Gemma 3 and earlier use the Gemma Terms of Use (page partly fetched) — [Wikipedia: Gemma](https://en.wikipedia.org/wiki/Gemma_(language_model))
- Secondary blog guides put Gemma 4 12B quantised at about 8 GB and Qwen 3.5 9B at about 7–8 GB, both listed as 12 GB-card options; not verified on official model cards (search summary; attribution among guides uncertain) — [vdf.ai guide](https://vdf.ai/blog/best-local-llm-by-vram/), [Second Talent list](https://www.secondtalent.com/resources/open-weight-llms/)
- Qwen licensing varies by release: many open-weight versions are Apache-2.0, some newer ones use Qwen's own licence or are API-only (search summary) — [Wikipedia: Qwen](https://en.wikipedia.org/wiki/Qwen)
- llama.cpp supports GBNF grammars and converts JSON schemas to grammars; the schema constrains output but is not added to the prompt; several schema features are unsupported or skipped silently (page fetched) — [grammars README](https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md)
- A wrapper's documentation says llama.cpp uses a time-based seed unless one is set, identical seed and parameters repeat output, and temperature 0 is greedy (secondhand; search summary) — [Aspose.LLM docs](https://docs.aspose.com/llm/net/developer-reference/parameters/sampler/seed/)
- Batch size and scheduling can change GPU floating-point addition order and thus outputs (search summary) — [SGLang docs](https://docs.sglang.io/docs/advanced_features/deterministic_inference); vLLM offers an optional batch-invariance mode at a performance cost — [vLLM docs](https://docs.vllm.ai/en/stable/features/batch_invariance/)
- WarAgent (LLM nations simulating the world wars) had to anonymise countries and alter facts so the model would not just recall real history (search summary) — [arXiv 2311.17227](https://arxiv.org/pdf/2311.17227)
- Work on LLM agents playing Unciv (a Civilization-like game) notes difficulty with large decision spaces and numerical reasoning (search summary) — [arXiv 2502.20807](https://arxiv.org/html/2502.20807v1)

### Inferences
- Architecture: the simulation decides facts; the LLM only renders them. Feed it a compact "dossier" (events, named actors, relations, previous summaries) retrieved from the log. Generate on demand (when the user opens an era, region or person), not during the run.
- Hierarchical summaries (event → reign → century → age) keep context small and consistent. Keep a canon store of names and facts; validate generated text against it (reject unknown proper nouns, wrong dates).
- Chronicles written from a biased in-world narrator turn model embellishment into RPG flavour, but keep that text clearly separate from canon.
- If the LLM drives leaders: offer an enumerated list of legal actions computed by the sim, constrain with a grammar, call only at rare dramatic junctures, and record each choice in the log. Replay then reads the log and never re-queries the model, which solves determinism regardless of hardware.
- Cache by hash of (model file, prompt template version, input facts, seed).
- VRAM: a quantised 8–12B model plus 8–16k context should fit in 12 GB, but not necessarily alongside a large GPU sim; run them in separate phases.

### Gaps
- No benchmarks for tokens per second or quality on a 4070 Ti were verified.
- No llama.cpp primary source on determinism across runs on CUDA was found.
- No study of long-horizon consistency in LLM-written world chronicles was retrieved.

## 8. Sensible architecture: time step, spatial structure, event log, reproducibility

### Takeaway
Recommended: a hex or Voronoi region graph on the sphere (built from Orogen's fine rasters), multi-rate time steps, an append-only event log with periodic snapshots, and keyed random streams so runs replay exactly.

### Cited Findings
- H3 is an Apache-2.0 hexagonal hierarchical global grid (C core with bindings); every resolution has exactly 12 pentagons, and each finer level has hexagons about 1/7 the area (search summary) — [H3 docs](https://h3geo.org/docs/)
- The Turchin model, as reimplemented, uses a two-year step (search summary) — [arXiv 1903.11729](https://arxiv.org/pdf/1903.11729v1.pdf)
- Orogen's farming layer already uses stream-separated hash random numbers keyed by (roll, stream, place), so re-rolling one stream does not disturb others — [V2_FARMING_PLAN.md (local)](https://github.com/rossbalch/planet_heightmap_generation/blob/main/plans/V2_FARMING_PLAN.md)
- FLAME GPU 2 defaults to the Philox counter-based random engine on GPU (page fetched) — [FLAMEGPU2](https://github.com/FLAMEGPU/FLAMEGPU2)

### Inferences
- Space: two levels. (a) Cells: H3 or an icosahedral geodesic grid, about 20–100 km spacing on land (H3 resolution 3 or 4; check the area table). Note H3 is calibrated to Earth's radius, so rescale areas and distances for other planet sizes. Orogen's own mesh could be used directly if it exports adjacency. (b) Regions/provinces: clusters of cells bounded by rivers, ridges and biome edges; politics operates on these. Avoid latitude-longitude grids because of polar distortion.
- A cell graph with explicit edge attributes (distance, slope, river, strait, sea) serves diffusion, war, trade and culture alike, and maps well to GPU arrays (compressed adjacency).
- Time: variable by era. Deep prehistory (dispersal, domestication) 25–100 year steps; agrarian history 1–2 years; optional seasonal resolution only inside zoomed-in dramatic episodes (campaigns, plagues). Scale all probabilities as 1 − (1 − p)^dt.
- Pipeline order per step: climate shock → harvest and K → births, deaths, migration → trade and routes (every N steps) → diffusion of technology, culture, faith, disease → polity economy and SDT → war and rebellion → settlement updates → event emission.
- Event log: append-only records {id, year, type, actors, places, causes (ids of earlier events), magnitude, data}. Causal links are what let a chronicler or the user ask "why did this city fall". Store in SQLite or Parquet plus map snapshots every N years.
- Drama: score events by magnitude × rarity × number of named entities affected; surface the top ones as RPG hooks (ruins, lost heirs, abandoned roads, holy sites). Derive ruins and relics directly from logged destruction.
- Reproducibility: one master seed; counter-based RNG (NumPy `Philox`) keyed by (system, entity id, year); stable iteration order; synchronous double-buffered updates with seeded tie-breaking; record code version, config and map hash in the log header; CPU for decisive reductions.
- Branching ("what if"): snapshot + new stream key from that year.
- Build order: (1) import map and K; (2) dispersal and farming spread (revive the `farming-spread` Dijkstra work); (3) settlements and routes; (4) Turchin-style polities; (5) SDT crises and characters; (6) language and names; (7) LLM chronicler.
- Calibration: since this is for RPG use, judge by plausibility metrics (polity size distribution, empire lifespans of a few centuries, city rank-size) and by running the same code on Earth inputs as a sanity check.

### Gaps
- H3 per-resolution areas were not retrieved.
- No source comparing region-graph and grid approaches for history simulation was found; the recommendation is judgement.
- Orogen's export format and mesh adjacency availability were not inspected.
