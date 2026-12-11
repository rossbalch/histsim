# Fantasy history simulator: plan

4 December 2026, revision 2. A plan only; no simulator code has been written.

## What this is

A proof of concept: a map of an Orogen world that you can watch, pause and interfere with, running from the first farms to roughly medieval kingdoms over several thousand years, with multiple species and magic.

| Choice | Decision |
|---|---|
| Time span | First farms to kingdoms |
| Interaction | Watch, pause, trigger events, rewind and branch |
| Fantasy | From the start: multiple species, magic, magical cataclysms |
| World, species, magic | **Left to the user.** The proof of concept uses whatever is convenient for validation |
| Emergence | Things should arise from the rules where possible, including languages with common roots |
| Tools | Any that help the simulation |
| God game | Not a goal now; keep the door open |

## Principle 1: the user sets the world up

One scenario file describes a run. The simulator contains no named species, no fixed map and no fixed kind of magic.

| Setting | The user can choose | Proof-of-concept default |
|---|---|---|
| World | Any exported world bundle | The small test world (seed 12345), which builds in about 30 s |
| Species | Any number, each a row of traits | Humans, highland folk, forest folk |
| Magic | Abundance, strength, cost and volatility, or off | Moderate on all four |
| Events | Rate of each hazard, director on or off | Rates raised so that tests see events |
| Time | Start, length, speed | A few thousand years |
| First languages | One shared ancestor, one per species, or one per founding group | One per species |

Species traits: climate and terrain preferences, growth, lifespan, movement, farming leanings, magic affinity, starting attitudes, and the sounds its languages can use. Adding a species needs no new code.

Magic is a strength field over the map, strong along plate boundaries, hotspots and chosen rock types. Using it helps harvests, health and war; heavy use builds regional strain that raises the chance of a surge, blight or curse winter. The four settings span rare and dangerous to common and practical.

## Principle 2: write rules, let history emerge

| Written by hand | Should emerge |
|---|---|
| The land, from Orogen | Where farming starts and how it spreads |
| How people grow, move, trade and fight | Settlements and trade routes |
| Species traits and magic settings | States, borders, collapses |
| Kinds of event and their physical effects | Languages, dialects, place names |
| How words change and pass between groups | Customs, faiths, relations between species |

Emergence is not free: some rules will need several attempts before the results look like history. Each layer therefore gets a measurable check.

## Languages

A small model of our own. A quick search found sound change tools and academic agent-based studies, but no ready-made open simulator of language families on a map.

- **Speech communities.** A group of one species in neighbouring cells with steady contact. It has a set of sounds and words for about 200 basic meanings, stored as sound sequences.
- **Change.** About once a generation a community may gain a sound change that applies to *every* matching word, which is what leaves regular correspondences between related languages. Now and then a word is replaced.
- **New things.** Crops, metals, magic and strangers get new words, compounded from old ones or borrowed.
- **Splitting.** Contact comes from travel cost on the map. When mountains, sea, war or distance cut it, communities drift apart: first accents, then dialects, then separate languages. Chains of neighbours that understand each other can form without being told to.
- **Borrowing.** Flows with trade, conquest and prestige.
- **Place names.** Coined from the words of the day, then worn down or reshaped by later speakers, so an old city can carry a name from a language nobody speaks.
- **What you see.** A family tree, a word compared across languages, a language map for any year, and each place name's history.

Cost should be small: hundreds or thousands of communities with a few hundred words each, updated every 25 years or so (an estimate, not measured). Grammar is left out at first.

**Checks:** related languages share more words the more recently they split; barriers on the map line up with language boundaries; a family tree rebuilt from the words alone (using LingPy) resembles the true one.

## Tools

Each outside tool sits behind a plain interface with a simple built-in version, so the simulator runs without it.

| Tool | Use | Licence | Arrives |
|---|---|---|---|
| [NumPy](https://numpy.org) | The simulation core | BSD | M0 |
| [PanPhon](https://github.com/dmort27/panphon) | Features of speech sounds, so changes act on natural groups of sounds | MIT | M1 |
| [LingPy](https://github.com/lingpy/lingpy) | Outside check: finds related words and rebuilds trees | GPL-3.0 | M3 |
| [climate-indices](https://pypi.org/project/climate-indices/) | Standard drought severity measures | not checked | M3 |
| [Tracery](https://github.com/galaxykate/tracery), or plain templates | Chronicle text | not checked | M4 |
| [Lexurgy](https://github.com/def-gthill/lexurgy) or [ASCA](https://github.com/Girv98/asca-rust) | Optional: users write their own sound changes | GPL-3.0 | M5 |
| [Tephra2](https://github.com/geoscience-community-codes/tephra2) | Optional detailed ash fall. Needs winds by height, which we would have to construct; Windows build untried | GPL-3.0 | M5 |
| [GeoClaw](https://depts.washington.edu/clawpack/geoclaw) | Optional detailed tsunami. Needs a Fortran compiler; on Windows, [WSL](https://depts.washington.edu/clawpack/users/installing.html) is the likely route | not checked | M5 |
| [NVIDIA Warp](https://github.com/NVIDIA/warp) | GPU speed for per-cell steps | Apache-2.0 | When measurements call for it |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | A local model rewriting logged facts as chronicles | not checked | Later |

None of these has been installed or tried. Because several are GPL-3.0, as Orogen is, releasing the simulator under GPL-3.0 is the simplest choice.

## Keeping a god game possible

Not being built now. These rules cost little today and would be expensive to add later.

- **One way in.** Every change to the world is a command in one queue. Chance, rules, the director and you are just different senders, so a player is nothing new.
- **Core apart from screen.** The simulation runs without a display; the viewer only reads state and sends commands.
- **Everything has an identity.** Species, towns, rulers, languages and places keep permanent IDs that can be inspected and targeted.
- **Interventions are data.** New ones, from raising a mountain to inspiring a prophet, are added as event types. Costs or limits on them can be layered on later.
- **Land can change.** Terrain is part of the saved state. Orogen's climate calculation has run from a script on a supplied heightmap, so it could be re-run after a large edit. Re-running rivers would take extra work.
- **Watchable speed.** Keep each simulated year fast enough to follow live.

## What was checked

A script built an Orogen world in Node, without the browser, and read the results: seed 12345, 300 Myr of history, 20,000 simulation cells, finished at 160,000 cells.

| Step | Result |
|---|---|
| History | 12 s |
| Detail and climate | 16 s |
| Rivers | 25,860 reaches, with discharge, season and cell number |
| Geology | rock types and deposits |
| Food layers | soil, growing season, flood and canal water, slope, pasture, crops |
| Climate | Köppen, annual temperature and rain per cell; temperature, rain and wind fields on a grid |
| Carrying capacity, all techniques | about 3.9 billion people on 150 million km2 |

The history frame also carries boundary and volcano fields and a list of hotspots (names read in the code; contents not inspected).

The branch `origin/farming-spread` in your Orogen clone (last commit 1 November 2026, not merged; `main` has 135 commits it lacks) holds a prototype of crop hearths, domestication dates, the spread of crops and animals over thousands of years, and Earth-like names for them. Only file headers were read.

## Shape of the program

```
Orogen (JavaScript)          Simulator (Python)              Browser
exporter script   ──files──▶ world model, events, history ──▶ map, timeline,
runs once per world          snapshots, event log        ◀── pause / trigger / branch
```

**Exporter.** A Node script on its own branch of your Orogen clone. It builds a chosen world, then averages it onto a sphere mesh for the simulation (160,000 cells, about 56 km apart, roughly 47,000 of them land). It writes plain binary arrays and a `manifest.json`.

| In the world bundle | Used for |
|---|---|
| Cell positions, areas, neighbours | Movement and borders, with no polar distortion |
| Height, sea, lakes, slope | Travel cost, defence, harbours, language barriers |
| River links and discharge | Water, trade routes, floods |
| Twelve months of temperature, rain and wind | Seasons, droughts, ash plumes |
| Food capacity for each combination of the 4 farming techniques, under warmer, colder, wetter and drier cases | Technology and bad years |
| Rock, deposits, boundaries, volcanoes, hotspots | Metals, hazards, magic |

**Simulator.** Python and NumPy, in this repository with its own git repository and its own Python environment (your system Python, 3.15.2, has no NumPy). One step is one year; events carry a month.

**Viewer.** A local web page: globe or flat map, layers, play, pause, speed, timeline, click a place to read what happened there.

## Events

Every event is one record: type, year and month, place or footprint, size, causes, effects, and sender.

| Event | First version | Arrives |
|---|---|---|
| Eruption | Burial and ash downwind; harvest loss; short cooling | M2 |
| Curse winter (magical) | Regional cold for several years | M2 |
| Wild surge (magical) | Local destruction, displaced people, changed magic strength | M2 |
| Drought | Rain shortfall cuts capacity | M3 |
| Plague | Spreads along trade routes | M3 |
| Earthquake, tsunami, flood | Damage by boundary, coast and river | M5 |
| Sundering (land sinks or rises) | Edits terrain and routes | M5 |

- Each hazard has a frequency setting and a "force it now" button.
- An optional director picks among plausible events, for example waking the volcano nearest a rich capital.
- Cooling takes its regional pattern from a cooled Orogen run, scaled to the event and faded over a few years.

## Watching, rewinding, branching

- A snapshot every 50 years and an append-only log of events with their causes.
- Random numbers come from streams keyed by system, year and place, so adding one event does not reshuffle unrelated chance elsewhere.
- Rewind loads the nearest snapshot and replays. A branch is a snapshot plus your commands.
- Two branches can be compared: population, borders, languages, and when each region first differs.

## Milestones

| | Build | Done when |
|---|---|---|
| **M0** World bundle | Exporter, scenario file, viewer for the layers | A world from any chosen settings appears with believable coasts, rivers and climate; a second world loads with no code change |
| **M1** Peoples and tongues | Species, farming hearths and spread, speech communities, sound change, family tree, play and pause | Several thousand years run; species and farming spread plausibly; related languages visibly share roots; same seed gives the same history |
| **M2** First drama | Event log, magic field, eruption, curse winter, surge, trigger, rewind, branch | You force an eruption and the branch visibly diverges while earlier years are identical |
| **M3** Connected world | Settlements, trade, borrowing, drought, plague | A plague travels the trade routes; borrowed words follow them too |
| **M4** Kingdoms | States, rulers, war, collapse, faiths, template chronicle | Realms rise and fall, and clicking a ruined city explains why |
| **M5** Depth and use | Remaining events, optional detailed tools, export of gazetteer, timeline, maps, names and rumours | A game session can be prepared from one region's export |

M0 to M2 are the real test. If watching peoples spread, talk differently and then suffer a catastrophe is not interesting by M2, change the design before building states.

## Checks as it grows

- Same scenario and seed give an identical history.
- Population is never negative, and migration neither creates nor loses people.
- Farming spreads at a believable pace (Europe's front moved about 1 km a year).
- The 3.9 billion figure is potential with every technique, far above any real pre-industrial population. Technology and a realised share must scale it down.
- Every layer runs with magic off and with a single species.
- Speed target, not measured: 1,000 years in under a minute without drawing.

## Risks

| Risk | Response |
|---|---|
| Scripted export differs from what Orogen shows in the browser | Compare pictures in M0 |
| Languages drift into noise or all sound alike | Keep rules to natural groups of sounds, limit each language's sound set, test over many seeds |
| States look like blobs (a published warfare model matched population density but not real polity shapes) | Borders follow rivers, mountains and travel cost; judge and tune |
| Everything ends in one empire, or nothing forms | Distance costs, strain and succession crises; run many seeds and count |
| User settings produce dead or broken worlds | Sensible ranges, and a short warning report after a trial run |
| Scope grows with every tool and layer | Tools are optional; no milestone starts before the previous check passes |
| The farming-spread prototype does not run headlessly | Write a simpler hearth rule |
