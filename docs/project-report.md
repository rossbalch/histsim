# The whole project so far: what it does, what it leaves out, where to go next

6 December 2026. Written from the code, its docs and measured runs, so we can choose how to proceed. Where I
could not check something I say so ("not checked").

## 1. The shape of the project

Two programs side by side in `D:\Coding\terraingenerator`:

| Part | What it is | Language | Size |
|---|---|---|---|
| `orogen` | World Orogen: makes a planet (plates, land, climate, rivers, rocks, ores, food). Our fix for a rain band near 60 degrees is on a local branch | JavaScript, browser | not ours |
| `histsim` | Our fantasy history simulator, on a planet exported from Orogen | Python 3.15 + NumPy | about 15,000 lines in `histsim/sim`, 215 tests |

The link between them is a **world bundle** (`docs/bundle-format.md`): Orogen's output frozen as raw arrays, one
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
**characters and trading cards** proposal fills (`docs/characters-design.md`): stage 1 (species choice, looks,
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
