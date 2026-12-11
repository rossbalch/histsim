# The whole project so far: what it does, what it leaves out, where to go next

6 December 2026, with a new assessment and road map added on 7 December 2026 (sections 12 to 15 supersede 9 to 11 and the "does not exist" lists in sections 4 and 6). Written from the code, its docs and measured runs, so we can choose how to proceed. Where I
could not check something I say so ("not checked").

## 1. The shape of the project

Two programs side by side in `D:\Coding\terraingenerator`:

| Part | What it is | Language | Size |
|---|---|---|---|
| `orogen` | World Orogen: makes a planet (plates, land, climate, rivers, rocks, ores, food). Our fix for a rain band near 60 degrees is on a local branch | JavaScript, browser | not ours |
| `histsim` | Our fantasy history simulator, on a planet exported from Orogen | Python 3.15 + NumPy | about 15,000 lines in `histsim/sim`, 215 tests |

The link between them is a **world bundle** (`docs/reference/bundle-format.md`): Orogen's output frozen as raw arrays, one
planet per folder (`worlds/poc`: 160,001 cells, 46,669 land; `worlds/second`: 40,001 cells). The simulator reads
only the bundle; it never runs Orogen itself.

## 2. Land generation (Orogen), in sequence

Orogen's stated aim: plausible and good-looking, "possible worlds, not predictions". Its order of work:

1. **Tectonic history** (v2 phases 1 to 13). A supercontinent of cratons breaks up; plates move by driving forces;
   ridges and trenches form; continents collide and weld, with belts, island arcs and docked terranes; rifting and
   new oceanic plates; hotspots and large igneous provinces; back-arc seas; erosive margins and arc recycling
   (a crust budget); the supercontinent cycle (breakup, dispersal, regathering about 90 degrees away). A history
   runs up to 1,500 Myr and can be told to end in a chosen stage. Mesh: 20K to 80K plate cells.
2. **Terrain** from the records: heights along each belt, rivers that persist and cut gorges as land rises,
   flood basalts cut into mesas, cratons with foothills and forelands.
3. **Add detail ("the finish")**, up to 10 million cells: surface warped and roughened, climate computed on it,
   rivers carving with the climate's runoff (closed dry basins, pans), sediment fans and deltas, soil creep, an
   Earth-like last ice age (fjords, U-valleys, lake hollows), wind (sand seas, loess), rock hardness shaping relief.
4. **Climate** (the project's stated spine): seasonal energy balance, winds, ocean currents, rain, Koppen classes,
   twelve months of temperature and rain per cell.
5. **Geology**: about 14 rock kinds that follow the terrain's structure; about 35 kinds of ore, fuel and mineral in
   districts (copper and gold over arcs, tin inboard and scarce, diamonds on cratons, salt in dry pans, coal in
   forelands...), each poor, moderate or rich; gems and "ages" data (what Stone to Industrial peoples could reach).
6. **Food**: farmland by soil, ground and growing season, with four techniques (flood, canal, terrace, raised
   fields), a staple (paddy grains, cool or warm grains, tubers, livestock, fish, wild foods), a way of life (farm,
   herd, gather) and a pre-industrial people-per-km2 capacity.

**What our exporter takes** (`exporter/export-world.mjs`): positions, neighbours, elevation, relief, rivers (flow,
direction, polylines), monthly temperature and rain, wind, Koppen, soil/flood/canal/wetland/pasture, slope, rock,
plate boundary type, volcanic activity, 15 resource strengths, capacity per climate case and technique, staple and
lifestyle. Exported once; the simulator then treats the land as fixed, apart from sunderings (below).

**Not simulated, or left behind in the bundle**
- Orogen's gem, building-stone and "ages" data are not exported or used.
- Climate does not change over the 4,000 years except through eruption cooling, curse winters and droughts as events
  (the bundle has climate cases for warmer, colder, wetter, drier, but runs do not move between them: not checked
  that nothing reads them).
- No erosion, sedimentation or glaciation during a run; land only changes in rare "sunderings" (sinking and rising).
- No ocean life as such beyond fish as a food category; no animals or domestication (a species' herding is a way of
  life from the bundle).
- Known rough edges (`m0-notes.md`): rainfall outliers (tens of thousands of mm) that I clamp, a very large polar
  river created by our rain-band fix, small rivers absorbed by larger ones, 0.7 % of capacity dropped on cells with
  no land neighbour, and the exporter's volcano index is our own estimate. The match with Orogen's own page in a
  browser was never verified.

**What could be improved on the land side**
1. Climate that moves (ice ages, warm periods) so farming and peoples migrate for reasons, using the cases already
   exported or a further export.
2. Export gems, building stone, coal/oil/peat as real resources, and Orogen's "ages" tables so technology can unlock
   deposits instead of the current single mining rule.
3. Navigable rivers and wild-food separate from capacity (the bundle notes flag both as missing).
4. Slow land change: delta growth, coast erosion, glaciers advancing.
5. A second and third world export, to check nothing is tuned to one planet.

## 3. The history simulator: order of a year

Each simulated year (`engine.py`), in this order: magic field and strain; events (chance, user commands, the
director); realm shocks from last year's war; **peoples** (growth, movement, farming); mining; looks; events'
aftermath; **settlements**; **trade**; seafaring; **realms** (kingdoms, wars, rulers, faiths); languages; culture.
Some systems work every 5 or 25 years. All chance is drawn from keyed random numbers (system, year, thing), so a
run repeats exactly and any year can be branched ("forked") with identical earlier history. A full 4,000 year run
of the main world takes about 4.5 to 6 minutes and about 1.4 to 1.7 GB.

## 4. What is simulated on the civilisation side

**Peoples (peoples.py).** Three species in `poc`: Humans (3 founding groups), Highland folk (2), Forest folk (2),
each with temperature, rain and elevation tolerances, growth, lifespan, movement, farming leaning, delving leaning,
magic affinity. People are counted per species per land cell. Support per cell comes from gathering density or
farming capacity (from the bundle), logistic growth, famine deaths when crowded, and several species share a cell.
Movement goes along cell edges toward room, with rare founding parties. Farming starts in a few hearths and spreads
by contact (about 0.8 km a year) and by moving farmers; four techniques are invented where they help and pass
between neighbours; soil wears under long heavy farming and recovers when rested.

**Settlements (settlements.py).** Towns emerge where people are dense, near rivers, confluences, coasts, crop land
and mountain passes; size follows local density, trade and a slow luck walk; places are abandoned (kept as ruins),
resettled, and named by the local language. Halls under mountains now count as towns when crowded (new this session).

**Trade (trade.py).** Routes join towns across the cheapest ground (mountains, rivers, coast and sea lanes cost
different amounts); flow depends on town sizes, distance and *difference* (climate and deposits). Trade raises town
size, carries languages' loanwords, culture, faiths and plague. Seafaring opens sea routes.

**Seafaring (seafaring.py).** Four stages: rafts, boats, sailing ships, ocean-going ships; invented on coasts by
enough people with timber and crowding, spread by neighbours and trade, and carried by voyages that found colonies.

**Languages (tongues.py and friends).** Speech communities with words, regular sound change, dialect chains,
splits and mergers, loans along neighbours and trade routes, place names that follow their speakers. Founding
languages follow real sound styles (English, French, Latin, Russian, Swahili, Japanese, Polynesian). Dictionaries
and grammar are worked out afterwards from the recorded history.

**Realms (realms.py).** Towns found realms, towns join (freely or by force), neighbours go to war, campaigns take
border towns, towns are sacked or razed, peace follows, realms strain and split or collapse into successors.
Might comes from people, warlike leaning, farming technology, ruler quality, magic and unrest.

**Faiths (faiths.py).** Arise in towns in hard or wondrous years, spread along routes and by rule, split when far
from home, and die.

**Magic (magic.py).** A field over the land from plate boundaries, hotspots, volcanoes and some rocks; users build
strain; strain makes wild surges and curse winters likelier; magic adds support for affine species.

**Mining and halls (mining.py).** Described in section 6.

**Culture and looks (culture.py, looks.py, emblems.py, portraits.py).** Read-only observers: dress traditions per
language, realm emblems, faith signs; skin, hair and eyes shaped by latitude, climate, diet and lineage, with
fantasy skin hues (blue, green, yellow, purple, red, 40 % chance per founding group); code-drawn portraits and a
face sheet.

## 5. Events

Natural: eruptions (4 sizes, ash, cooling), droughts, plague (spreads along trade routes, species-specific
immunity), earthquakes and tsunamis near boundaries, floods of big rivers, sunderings (land sinks or rises).
Magical: curse winters, wild surges (leave lasting scars on the field). Realm events: succession crises, risings,
coups, collapse. Mining events: cave-ins and "something woke". A **director** can pick dramatic moments. Each event
changes the year's *conditions* (harvest, deaths, species factors), which every other system then feels; deaths of
war and shocks empty towns and leave blight. The user can force any event and branch the history.

## 6. Resources, industry, and what mining adds

**Resources that exist:** the 15 in the bundle (iron, copper, gold, silver, tin, lead and zinc, aluminium, nickel,
platinum and chromium, diamonds, salt, coal, oil and gas, peat, wood) as a 0 to 1 strength per cell. They matter in
four places only: (1) trade flow differs more between regions with different ores; (2) mined deposits multiply a
town's trade goods up to 3 times; (3) dress ornament and dye choices (metals for ornament, iron for black dye);
(4) mining. Mining counts 11 of them as worth digging (not aluminium, oil and gas, peat or wood).

**Industries that exist:** gathering, farming (four techniques), herding, seafaring and shipping, trade, mining,
and (new) living in halls. **Industries that do not:** metalworking and crafts (no bronze or iron ages), manufacture,
building trades, fuel and energy, markets or money, taxes, labour, guilds, scholarship, an army that is separate from
the levy of the population.

**Mining in detail.** Deposits are found and the skill spreads between neighbours (more readily within a species);
a worked deposit wears down, is "worked out" below 12 % and can be left. Species leaning to delve dig halls into rock
above 700 m; halls support more people (capped so that they never outgrow what they can feed), ease bad harvests,
raise defence in sieges, and can end in a cave-in or something waking. Hold towns form where crowds live below ground
(new), and hops between two hall rows through rock become tunnels costing 30 % of the surface hop (new).

Measured on the main world, seed 1, year 4000, with mining on: about 190,000 Highland folk below ground (of 1.75
million, about 11 % more than without), 57 holds, 21 deposits worked out, 24 cave-ins, 3 wakings, 18 hold towns
(mean size 280), 510 tunnel edges, of which 44 of 2,284 trade routes pass through one at the end. History
fingerprints: mining off `fbf8e0c28d73148e` (unchanged), mining on `a72e59ff78427a36` (changes with each rule).

**Limits.** Highland folk still found no realms of their own (they are gatherers and farm little), so tunnels matter
to human realms that border their towns more than to any under-mountain state. Tunnels are not yet limited to
under-dwellers' permission, and no battle or conquest has been checked to confirm a war went through one. No ore
types differ in effect (iron and gold behave alike except in worth), and nothing is built from metal.

## 7. How interpersonal events work

**There are no individuals except rulers and prophets.** What exists:
- Each realm has a ruler with fixed traits (martial, ambition, justice, zeal, cruelty, ability) and a natural
  lifespan from the species. Rulers die of age, illness, battle, plague in the capital, or are overthrown in a coup
  (likelier past an unrest threshold, less often an able ruler).
- An heir follows with a chance; a child heir means a regency, no heir means a succession crisis that can split the
  realm. A new house on the throne moves the realm's "renewed" date and changes its emblem colour.
- Rulers earn epithets from deeds. Their traits steer war hazard (ambition), loyalty (justice), conversion (zeal),
  sacking (cruelty) and unrest (ability).
- Prophets found faiths in hard or wondrous years; the faith carries the prophet's name and a worship that follows
  what struck.
- Towns have loyalties to a realm that move with distance, species, tongue, faith, unrest and just rule; disloyal
  towns rise and are freed or crushed.
- Every record goes into the **annals** with causes (earlier records and events), and the chronicle turns them into
  sentences, so a town's or realm's story can be followed back to what started it.

**Not present:** marriage, family trees, other courtiers, generals, merchants, priests as people, friendships,
feuds, assassinations by named hands, personal fame, and anything below the ruler. This is the gap the
**characters and trading cards** proposal fills (`docs/reference/characters-design.md`): stage 1 (species choice, looks,
portraits, face sheet) is built; stages 2 to 4 (who gets a card, how traits act, bonds from events, deeds, rarity)
are not built.

## 8. What the main world looks like at year 4000 (seed 1)

About 55 million people (human about 48 million, Highland 1.75 million, Forest 5 million), roughly 900 towns,
2,300 trade routes, around 100 realms founded over the run (56 standing), several hundred wars, 200 or so languages,
dozens of faiths. Events: 89 eruptions, 38 droughts, 17 plagues, 14 wild surges and 12 curse winters in an earlier
measurement. People are well below what the land could feed.

## 9. What is weakest right now (honest list)

1. **Almost no economy.** Resources change flows and fortunes a little; nothing is made, priced, taxed or stored, so
   wars are not about anything but borders, prestige and unrest.
2. **No technology beyond farming, seafaring and mining.** There are no ages, no bronze or iron, no writing or
   institutions. Orogen's "ages" data would give a cause-based ladder.
3. **No individuals.** All drama is at realm level.
4. **Static climate** over 4,000 years.
5. **Fantasy peoples are thin.** Two species barely found realms (Highland, Forest); only human realms matter
   politically. The species differ in numbers, tolerances and looks, but little in institutions or war.
6. **Magic has few consequences** beyond support, strain and two disaster types: no spellcasters, no magical items or
   places in the story.
7. **Chaos in comparison.** Runs diverge strongly when a rule changes (the history is chaotic), so judging a rule
   from one seed is weak; I used two seeds.
8. **Tuning is by one planet and a few seeds**; the second world has not been re-checked for several recent systems.

## 10. Options for how to proceed

| Option | What it gives | Rough cost |
|---|---|---|
| A. Characters, stages 2 to 4 | Individuals with bonds from events; the cards become real; interpersonal drama | Large; design exists |
| B. Economy and technology | Ages (using Orogen's data), metal use, goods, wealth, wars with reasons | Large; touches trade, realms, mining |
| C. Moving climate | Migrations, collapses and rises with cause | Medium; needs export of more climate states |
| D. Fantasy depth | Species-specific realms, institutions, magic users, magical places | Medium |
| E. More worlds and validation | Confidence the rules are not tuned to one planet; bundle gaps filled | Medium |
| F. Viewer and play | Polish the browser viewer, branching, comparisons | Small to medium |

I recommend **B before A**: characters will be shallow if realms have nothing to fight over, and Orogen already
supplies the data B needs. D could be folded into B (a species-specific use of metals and magic). A and B together
are the large step toward the project's goal of emergent stories.

## 11. Where things stand (tests and checks)

All 217 tests pass with hall towns and tunnels.
Nothing is committed since histsim `43cf961`; all of the looks, culture, faces, mining,
hall-town and tunnel work is uncommitted.

## 12. What changed since section 9 was written (7 December 2026)

Built and checked: `../reference/economy-design.md`, `../reference/world-life-design.md`.

| Weakness (section 9) | Now |
|---|---|
| 1. Almost no economy | 35 recipes, goods made from what is to hand, wealth per place, arms by metal, access over routes (sea far cheaper), prospecting for ore beyond a place's fields. Wars now have reasons from it: a rich neighbour, a named good the other place makes (`covets tin`), better arms. Not built: money, taxes, stores, prices. |
| 2. No technology | 42 technologies in six ages, found five ways (local, trade, spread, leap, cascade) with ferment and loss. Bronze comes before iron by an enforced gap of 150 years at each place. Not built: writing, law and other institutions as technologies. |
| 3. No individuals | `sim/characters.py`: people rise by calling out of the circumstances of a town, with attributes, traits (each read by code), deeds, bonds from events (war, towns taken, peace, risings), rarity and cards; a feud or alliance between rulers changes war. Cards and portraits in the viewer. Not built: marriage, coups from bonds, mottoes, effects for prophets and explorers. |
| 4. Static climate | `sim/climate.py`: swings and spells of cold, warmth, drought and wet, felt by cold, hot and dry land differently. Synthetic, not from Orogen. Not yet written into the annals as a cause. |
| 5. Fantasy peoples thin | Each species sets its own founding size, farming need, unity and span. Highland and Forest realms now exist (see below), but rarely. |
| 6. Magic few consequences | Mages (a calling, in strong magic with affine peoples), magical goods and enchanted arms in the economy. Still no magical places as named sites and no spell system. |
| 7. Chaos | `python -m histsim ensemble`: N seeds in parallel, a table with mean, spread and range. |
| 8. One planet | Three planets checked (`poc`, `second`, new `third`, seed 424242). |

### What the ensembles show (4000 years)

| | `poc` (4 seeds) | `third` (3 seeds) | `second` (4 seeds, economy rate 3) |
|---|---|---|---|
| people, millions | 26 to 92 | 89 to 129 | 11 to 65 |
| places | 437 to 1,753 | 1,600 to 2,473 | 6 to 281 |
| realms ever | 43 to 368 | 166 to 315 | 1 to 40 |
| wars | 150 to 1,383 | 524 to 898 | 0 to 104 |
| size Gini / top-10 % share | 0.70 to 0.73 / 0.57 to 0.60 | 0.71 to 0.74 / 0.59 to 0.65 | 0.42 to 0.73 / 0.39 to 0.60 |
| first iron-working | 2820 to 3380 | 2630 to 3230 | 2450 to 3510 |
| wealth sd | 0.18 to 0.21 | 0.17 to 0.19 | 0.07 to 0.15 |

- **Chance matters a great deal for how big and violent a history is** (the number of wars varies about ninefold between seeds on the main world), but the shape is stable: size concentration (Gini about 0.7), wealth spread (sd about 0.19) and the metal order (smelting, bronze, iron, steel) hold across seeds and planets. A rule can be judged on those shapes from one seed but not on counts.
- **Wars about what?** On `poc`, of about 735 wars per history on average, 512 count strength among the reasons, 387 faith, 100 lost lands, 61 a coveted good, 47 a rich neighbour, 22 better arms. About a third of wars now carry an economic motive. Feuds between rulers appeared in no run: the first thresholds were never reached, and have been lowered (`FEUD` -0.6, `ALLY` 0.5), not yet measured.
- **Highland and Forest folk found realms** on `third`: 0 to 15 and 0 to 4 per history, against 160 to 300 for humans. Better than none, still thin.
- **The small planet is slow.** `second` has few and small places; at the usual technology rate only one of four seeds reached iron at all, so its scenario sets `[economy] rate = 3`. Seed 3 there stays tiny (6 places, 1 realm): the history itself is stagnant, which predates the economy.
- **Characters:** every history has thousands of people who rose; cards are limited to those with at least two deeds' weight (`CARD_MIN`).

## 13. What is weakest now (new honest list)

1. **Technology is not tied to anything but places.** No writing, law or institutions, no iron plough, and no goods that change farm capacity or army size beyond arms level. Leaps can skip a metal (steelmaking before iron-working in one seed).
2. **The economy has no money or stores.** Wealth is a score from what a place makes and reaches, not a stock; there are no prices, taxes, famine relief, or trade deficits. Wars have economic motives but no economic costs.
3. **Individuals are thin in effect.** Eight of eleven callings do something real, but a character never marries, plots, defects or founds anything; bonds are made only by war events; no mottoes; no inheritance of traits or looks from parents; rulers' cards are built from their traits, not rolled.
4. **The climate is synthetic and uncaused.** A cold spell is felt but not recorded as the cause of a famine or a migration in the annals or chronicle.
5. **Fantasy species still hardly rule.** Highland and Forest realms exist but are rare and short-lived; no institution differs by species beyond four numbers; no spells, magical sites or species-specific wars.
6. **Small and stagnant worlds** (`second`, seed 3) show that the history has no way to recover when towns stay below the size needed for realms and technology.
7. **The viewer shows present data for past years** for wealth, technologies and characters, because frames do not record the economy or characters.
8. **The main world is still the only one every system was tuned on.** `second` needed its own technology rate.

## 14. Road map

| Step | What it gives | Cost |
|---|---|---|
| A. Write the climate and its consequences into the annals and chronicle | Causes for famines, migrations and collapses (point 4) | Small |
| B. Money, prices and costs of war | Wealth as a stock, trade balance, war that can bankrupt, taxes that feed realms (point 2) | Large |
| C. Institutions as technologies (writing, law, coin) with effects on unrest, span and wealth | Points 1, 3 | Medium |
| D. Characters: marriage between houses, coups and defection driven by bonds, mottoes, inherited traits and looks | Point 3; the cards become stories | Medium |
| E. Species-specific rule: spells, sites of magic, institutions per species | Point 5 | Medium |
| F. Recovery for stagnant worlds (migration of ideas, new founding sites) and per-world tuning from the world itself | Points 6, 8 | Medium |
| G. Record economy and characters in the frames the viewer reads | Point 7 | Small |
| H. More planets and an automated ensemble gate in the test suite (run 3 planets x 3 seeds for shape, not counts) | Confidence | Medium |

I recommend A and G first (small, and they make runs explainable), then B and C together (the economy gets its costs), then D.

## 15. Where things stand (tests and checks)

See the end of the journal entry of 7 December for the test count. Nothing is committed since `80de253` (looks, culture, mining, commodity tree and economy); everything after it is uncommitted: the place cap, prospecting, bronze before iron, climate, characters, peoples' own realms, war reasons, ensemble, `third` world and the viewer panels.


## 16. Technology gating, politics and money (7 December 2026, later)

Built by two parallel builders after the sections above; details in `../reference/economy-design.md`, `../reference/commodities-design.md` and `../reference/politics-design.md`.

- **Gating.** The leap past a missing prerequisite is gone. A place learns a technology only with all its prerequisites; leaps now come from ferment, cascades and an inspiration chance. Losing a technology removes what rests on it. 14 gaps between techs (steel after iron, printing after paper, and so on). Invariant test checks it at three years of a real run.
- **Tree.** 42 technologies became 117 (writing, law, advanced agriculture, sanitation, transport, learning, war), with effects on farming, health, administration, trade cost, learning and arms, wired into conditions, settlement size, trade routes and discovery.
- **Animals.** 39 animal goods (wool kinds, pelts, hides, feathers, tallow, wax, milk and more) and 59 recipes (woolcloth, felt, leather goods, cheese, candles, books, lenses, clocks).
- **Navigable rivers.** Hops on rivers of 200 m3/s or more and gentle slope cost 0.2 of their length.
- **Politics.** Eight regimes and six external stances as data tables, gated by technology at the capital, changing by pressure, coup and conquest. Treasuries with income, upkeep, debt and bankruptcy. War reasons plunder, hire, raid, expansion. Marriages between houses, coups and defections by characters.
- **Measured (poc, 2 seeds).** Steel before 4000 in both; 115 and 276 realms ever; mixed regimes (feudal and tribal common, merchant, dictatorship, oligarchy, theocracy present); bankruptcies 7 and 33; coups 3 and 22.

### Still weak or not built

1. Republic and commune are rare; nomads and raids not confirmed in a full ensemble (fix checked on a 700-year sample only).
2. Claim successions through marriage are frequent in one seed; consider lowering `CLAIM` or `MARRY_PEACE`.
3. Seed 2 reaches the late ages around 2400 to 2700; may want larger gaps or lower `PACE`.
4. Replay bug: `Economy.recent` is not saved in keyframes, so with politics off characters can double-credit discoveries after a fork. Fixed only with politics on.
5. Not done: climate events in the chronicle, economy, characters, regime and treasury in recorded viewer frames and panels, glaciers and delta growth, gems, building stone, coal, oil and peat as technology-unlocked deposits (needs exporter work), wild food apart from capacity, institutions as technologies, colonies at new sites.
6. Politics tables use stand-ins (`TECH_FALLBACK`) only where an id is missing; with the new tree they should no longer be used.

### Road map now
A. Fix the `recent` ledger. B. Chronicle lines for climate and technology finds. C. Frames and viewer panels for economy, characters, regimes and treasuries. D. Tune late-age pace and claim rates, re-run three-world ensembles. E. Exporter work for deposits and ages tables, glaciers and deltas.

### Final ensembles (3 seeds, 4000 years, merged build)

| | poc | second | third |
|---|---|---|---|
| places | 1510 | 91 (6 to 143) | 2270 |
| realms ever / standing | 182 / 69 | 8 / 6 | 219 / 101 |
| wars | 619 | 18 | 540 |
| first bronze / iron / steel | 1760 / 2190 / 2420 | 2680 / 3010 / 3230 | 2070 / 2430 / 2670 |
| coups / marriages / bankruptcies | 18 / 122 / 68 | 0.7 / 2 / 6 | 22 / 102 / 56 |
| treasury at or below zero at end | 7 % | 3 % | 2 % |

Regimes standing (poc): feudal 22, tribal 17, dictatorship 11, merchant 10, oligarchy 5, republic 2, commune 0.3, theocracy 1. Stances: neutral 36, isolationist 13, city state 10, nomadic 8, expansionist 2, colonialist 0.7. Nomads now appear on all three worlds. Same order everywhere: smelting, bronze, iron, steel, with bronze before iron by about 400 years.

Remaining from these runs: Highland realms still 0 on poc (2 on third); feuds almost never (0.3 per history); republic, commune and colonialist stances stay rare; bankruptcies are frequent (about 60 per history); `second` still has seeds with only a handful of places.

## 17. Round 5: every suggested improvement (8 December 2026)

Run as one orchestrated pass (`orchestration-plan.md`, contracts in `contracts-round5.md`): six parallel builders, one integration, one ten-world ensemble, one fix-up, one final test run.

**Terrain.**
- Orogen now takes water level and planet radius. It already took tilt. Defaults are byte-equal to before, and `exporter/test-planet.mjs` checks this.
- The export carries five climate states, deposit size, shelf depth, sea level and the planet. Rock age is still a proxy, because Orogen has none.
- Worlds `poc2`, `second2` and `third2` were re-exported with every field. New worlds: `wet`, `tilted` and `large`.
- In the simulator:
  - the climate is anchored at year 0 and blends the exported states;
  - deltas spread over shelf cells and low coasts drown;
  - sea level follows the climate;
  - new hazards: earthquakes, eruptions, great floods and rivers changing course, scaled by each world's exposure (`../reference/hazards-design.md`).

**Civilisation.**
- **Institutions as technologies:** 15 institutions are technologies that shape regimes. A republic needs code-of-law and parliament, philosophy or constitution.
- **Rulers and colonies:** personal unions through marriage, heirs as characters, colonies founded at new coastal sites, and character skills built by practice.
- **Population:** plague along trade routes (rare, great ones killing about 40 % where they reach), famine and shortages, climate migrations, and small founding holds for sparse peoples. Highland and Forest realms now form.
- **Economy:** sea technology in lane costs and harbour wealth, a commerce effect, and a discovery mix less dominated by spread (about 60 %).
- **Capitals:** they draw people from their realm's towns.
- **Chronicle:** realm-level discoveries, mottoes in the character's language, regime on map labels, and a life panel (hazards, plague, famine, institutions). Minor kinds stay in each realm's own story.
- **Evaluation:** real-history benchmarks with sources (`../reference/benchmarks.md`), scored in every ensemble report.

**Measured (ten worlds × 3 seeds, then poc2, fourth and seventh again after the fix-up).**
- Within the benchmark ranges on most worlds: primacy, realm lifetimes, share of realms ending within a century, wars per realm-century, famines, worst plague (37–43 % after the fix-up), and rank-size on poc2 (0.83).
- Still outside:
  - rank-size on fourth and seventh (0.76–0.79, just below);
  - technology spread lag on fourth and seventh (about 2,000 years, above), driven by slow adoption in small places;
  - realm lifetimes on fourth (median 302, above);
  - urban share on poc2 (0.17, above);
  - bankruptcies, which are now very rare (0.3–1.7 per history; the caps may be too tight).

**Still weak / road map.**
1. Loosen the bankruptcy caps a little.
2. Let small places adopt technology faster, or measure spread on towns only.
3. Check the capital pull against urban share.
4. Rock ages need Orogen to track them.
5. The `large` world runs 2.3 times as long as `fifth`.
6. Old eruptions and tsunamis in `events.py` still run alongside the new hazards.

## 18. Round 6: climate controls and the round 5 fixes (8–9 December 2026)

Run per `plan-round6.md`: two parallel builders (G climate, H fixes), a viewer check, one sixteen-world ensemble, one fix-up, a confirming ensemble and the final test run (393 tests, OK).

**Climate controls (terrain).**
- Two separate controls, each -1 to +1: **temperature** (Orogen's greenhouse forcing, -31 to +45 W/m²) and **rainfall** (Orogen's precipitation scale, 0.025× to 4×). Mapping in `exporter/lib/climate-controls.mjs`, calibrated by `calibrate-climate.mjs`.
- Cold -1 gives 91–99 % ice and tundra; dry -1 gives 87–92 % desert at temperature 0 and 95–99 % when warm. Warm alone stays green; warm and dry together make the desert world.
- `random` on either control draws from Beta(1.5, 1.5) on -1..1, keyed by the world seed and the control's name; explicit values are never redrawn. The draw is recorded in the bundle (`climate` in the manifest, `Bundle.climate`).
- Exporter flags `--temperature`, `--rainfall`, `--climate-shape`; scenario keys under `[world.build]`. 0/0 exports are byte-equal to before. Orogen needed no change. Usage is in `../reference/land-side.md`. A user interface is left for later.
- Six new worlds: `frost`, `boreal`, `hothouse`, `dune`, `randomA`, `randomB` (land shares in `../reference/land-side.md`).

**Fixes (civilisation).**
- Bankruptcies: lower reserve, and a fixed share of income under arms in war with a lower peace upkeep. They had come almost only from Forest realms; now 2–43 a history on the Earth-like worlds (most 5–18).
- Technology spread: small places adopt faster (route flow counted as flow^0.35), plus a towns-only lag measure. Side effect: the first age-5 discoveries come 300–600 years earlier.
- Capitals: their gain now comes from their realm's other towns, so the pull scales with realm size. A primacy bound exists but is off (`CAPITAL_PRIMACY` 0): turning it on costs about 0.1 of rank-size exponent.
- Young realms: a strain in their first decades that fades with age (`YOUNG_STRAIN`).
- Hazards on: `events.py` no longer draws its own eruptions and tsunamis; large hazard eruptions cool the world for a few years.
- Hearths: the chance scales with cell area (it was per cell, so coarse `second` farmed 1,500 years late), and rises where farmable land is scarce (dry and frozen worlds had about a tenth of the land a hearth needed). Both are exactly 1 on the normal worlds except the area term on `large` (1.65).
- Realm replay in `export_region` now follows unions, defections and colonies.
- Viewer: a character keeps one motto in every year shown.

**Measured (`ensemble-round6.md`).** Benchmark means within range: 80 of 100 on the ten Earth-like worlds (76 before the fix-up), 43 of 60 on the climate worlds (30 before). Every outside value on the normal worlds is near the edge: realm lifetime on poc2 and fourth, primacy on fifth, tilted and hothouse (4.05–4.46), whole-place tech lag on sixth and seventh (the towns-only lag is within), rank-size on large and randomA (0.74–0.75), wars on sixth and wet.

How climate changes history:
- `boreal` and `hothouse` run like Earth-like worlds (76M and 96M people, 38 and 64 realms).
- `randomA` (warm, slightly dry) is the richest world yet: 208M people, 182 realms, 1,000 wars.
- `dune` has a few oasis kingdoms: 133 places, 11 realms, long-lived and seldom at war.
- `randomB` and `frost` stay nearly stateless: 2.8–5.2M people, 13–40 places, about 2 realms.

**Still weak / road map.**
1. Primacy just above 4 on three worlds, and rank-size a little flat on large and randomA; a softer bound than the one tried.
2. Earlier age-5 discoveries after the spread change.
3. A user interface for the climate controls, once the workflow is settled.
4. `second2` stays small and quiet (one species, coarse cells).
5. The Orogen branch `fix/sea-ice-dome-rain-band` is still not merged into `main`.
