# Town plans that grow with their city: plan

Status: plan (14 December 2026). Built (steps 1 to 7, in part for step 6): see the journal and `reference/town-plan-design.md`, which now says how it works. Written after the town-plan work of that day (grid lookup for the house fill,
A-series 4000 x 2828 m canvas, cities drawn up to 50,000 people; see `journal.md`).

## What the user asked for

1. Cities keep growing on the plan as populations grow; above 50,000 use merged blocks and similar savings, keep the canvas,
   and let the distance scale at the widest view increase.
2. A large city has several markets and several temples, not one of each.
3. Technology shows: blacksmiths, libraries and so on appear over time. Taverns and other artisans are drawn.
4. Districts arise, with a character for each class (noble, industrial, artisan, middle class, lower class and so on), and the
   districts answer to each of the history's circumstance sets (climate, culture and the rest).

Rules that stay: the same town in the same year is drawn the same way; streets laid when a town was small remain when it is great (buildings may come and go, the street layout does not move);
a plan is only a picture of the history (no random draw of the simulation is touched, so histories and the stats baseline do not move).

## What there is now (read from the code, 14 December)

- One market (`market()`, centre plaza, up to 40 stalls) and one temple or great hall (a reserved great spot). Greens at 300, 2,500
  and 6,000 people. Up to 3 named quarters from 1,800 people, only text labels between main roads; houses inside them look alike.
- Only mills (wind and water), farms, racks, camp, harbour and caravanserai are drawn as workplaces, chosen by land and climate.
- The plan's spec (`townview::spec_of`) carries name, people, peak, climate, relief, coast, river, capital, walls, tradition, realm
  colour and a few words. It carries no technology, regime, faith, wealth or trade, though the engine has them:
  `Economy::known` (124 technologies per place, with schools, libraries, universities, guilds, banking, printing, glassmaking,
  smelting, blast furnaces, steam and railways among them), `Town.{size, trade, market, wealth, health, blight}`, realm regimes
  (`politics`), faiths per place (frames), magic strength, mining/delving, species and the languages spoken, hazards, disease.
- Technology by year: the engine knows what a place knows now, and the annals record each `discovery` (place, year) and each
  `institution` and `discovery_realm` (realm, year), so what a town knew in any past year can be rebuilt from the annals.

## Design

### A. Inputs: one `TownContext` built on the engine thread
Added to the spec (so the page can still be drawn off the engine thread): `known` (technology ids the place knew in that year),
`regime` and `treasury band` of its realm, `faiths` present (ids, names, the state faith), `wealth`, `trade`, `market`, `health`,
`blight`, `magic`, `delving`, species mix and the languages (for foreign quarters), hazard marks (floods, quakes, fires, sacks), and
whether it is a capital, port or crossroads. All read-only; all keyed to the plan's year.

### B. Persistence rule
The street layout is what stays: roads, walls, squares and the growth steps are laid as now, from the town's seed and the peak, so
early streets stay as the town grows. Buildings may change from year to year, as they do in real cities: a workshop can give way to
a mill, a tavern close, a house be pulled down for a hall. Each feature still has its own seeded stream, keyed by its kind and number,
and is placed after the street layout from a fixed, ordered table, so the same town in the same year is drawn the same way and
a change in what the town knows changes only the buildings that depend on it, not the streets or the unrelated buildings.

### C. Works (data table, `townplan/data/works.json`)
Each row: id, label, drawing, technologies that unlock it (any/all), least people, how many (one per N people, with a cap), where
(centre, market side, riverside, downstream, gates, harbour, outskirts, hill, beside the temple), and the class of district it
belongs to. First set:

- Taverns and inns (from about 300 people, more with trade and at gates, quays and the market side; a caravanserai on caravan
  routes); breweries (`brewing`), bakers and millers (`watermill`, `windmill`), butchers and fishmongers (market side, harbour).
- Artisans: smiths (`bronze-working`, `iron-working`, `smelting`), potters (`pottery`), weavers and dyers (`weaving`, `dyeing`),
  tanners (`tanning`, downstream and outside), carpenters, masons, glassmakers (`glassmaking`), papermakers and printers
  (`papermaking`, `printing`), apothecaries (`herbalism`, `apothecary`), clockmakers (`clockwork`), jewellers and a mint (`minting`).
- Civic and learned: school, library, university, observatory (`schools`, `libraries`, `universities`, `astronomy`), courthouse
  (`courts`, `code-of-law`), guildhalls (`guilds`), bank (`banking`), baths and aqueducts (`public-baths`, `aqueducts`), hospital,
  pest house and quarantine yard (`hospitals`, `quarantine`, with blight), granaries, warehouses and docks, shipyard
  (`shipbuilding`), barracks and arsenal (`standing-army`, `castles`, `gunpowder`), cemeteries.
- Magic and mining: mage towers and wards (`spellcraft`, `enchanting`, `high-magic`, scaled by local magic strength), pit heads,
  smelters and slag heaps (`delving`, `deep-mining`, `blast-furnace`, `steel-making`), foundries and mills driven by steam, a
  railway yard (`railways`).
- Labels use words of the town's own language where the history has them; the town page lists the notable works.

### D. Several markets and temples
- Markets: the great market in the centre; from about 8,000 people one district market per district centre (cap 6); a fish
  market at the harbour, a grain or cattle market at a gate, a fair outside the walls for trade towns. Stall count follows size.
- Temples: one great temple per state faith; a temple or shrine of every other faith present in the town (named from the faith's
  own record), a further parish temple per about 6,000 people, a faith's prophet-site where the annals name one. Peoples with halls
  keep halls; snow towns keep their gathering grounds.

### E. Districts
A zoning step after the growth steps: seed district centres (the existing quarter seeds, extended to 3 to 12 by size), grow them
over the built area as a Voronoi-like cover cut by main roads, walls and water, and give each a class by scoring the cell's
circumstances. Classes and what pulls them:

| Class | Pulled by | Looks |
|---|---|---|
| Noble and court | centre, citadel or capital, high and dry ground, upstream, regimes of crowns and lords | large walled compounds, gardens, wide streets, towers, little density |
| Merchant (upper middle) | market, quay and river front, trade and banking | tall tight terraces, warehouses and counting houses, guildhalls |
| Artisan (middle) | craft technologies, running water, guilds | workshop houses on lanes, yards, smithies and dye vats by the stream |
| Labouring and poor (lower) | low and flood-prone ground, beside industry, outskirts, low wealth | dense small houses, alleys, few greens, shanties past the walls where blight or refugees are high |
| Industrial | smelting, delving, steam, mines, downwind and downstream | smelters, mills, foundries, slag, rows of workers' housing |
| Learned and sacred | schools, libraries, universities, temples | cloisters, colleges, courts around temples |
| Military | standing armies, castles, siege history | barracks, drill ground, arsenal near gates and citadel |
| Foreign | other peoples and languages in the town, trade partners | their tradition's housing style, their market and temple |
| Burnt or empty | sacked, plagued or flooded within recent years | ruins, open ground, mass graves |

Each class sets house size and density, street width, roof tone, greens, trees and the works table above. The share of each class
follows `wealth`, regime and trade (a wealthy trade republic gets a large merchant class; a poor frontier town is mostly labouring
quarters). This is a picture only: the simulation has no classes, and nothing here feeds back into it. (If the user later wants
classes to count in the history, that is a separate simulation layer.)

### F. How each circumstance set shapes a town

| Set | Shows as |
|---|---|
| Climate and relief | roof pitch and tone, courts and shade where hot, compact blocks and chimneys where cold, wells and cisterns where dry, terraces on slopes, flood walls and stilts by rivers, noble quarters uphill and poor ones on the flood plain |
| Culture and tradition | courts, grid, rings, halls and domes each give their own versions of every class and work (a ring town: nobles in the inner ring, a grid town: blocks by trade) |
| Economy and technology | the works table, the share of artisan and industrial districts, quays and warehouses |
| Politics and regime | palace, civic hall, party hall or temple at the centre; size of the noble class; walls and gates; barracks |
| Faith | temples by faith, pilgrim streets, sacred precincts |
| Magic | towers, wards, lit streets, odd stone; more where strength is high |
| Mining and delving | pit heads, smelters, slag, halls under the mountain |
| Disease and health | pest house, quarantine yard, graves, burnt rows after plague |
| Hazards and war | flood walls, fire gaps and squares where quakes strike, rebuilt or ruined quarters, citadel and walls |
| Trade and seafaring | harbour, docks, caravanserai, warehouses, foreign quarters |
| Species and languages | house scale and style by people, one quarter per other people, street words in each language |

### G. Cities above 50,000: merged blocks and distance scale
- The canvas stays 4000 x 2828 units. Above the size that fits at 1 unit = 1 metre, a city is laid out at a factor k metres per
  unit (k = 1 up to 50,000 people, larger after). Building constants are divided by k; below about 3 units a building is no
  longer a drawn house but part of a block.
- Merged blocks: the filler (back-lot and frontage) houses beyond the centre and main roads become one polygon per block with a roof
  tone and a few ridge lines, so the SVG stays small (aim: under 6 MB at 200,000 people, a drawing time of a few seconds).
  Landmarks, great buildings, walls, main roads and the works stay individual and are drawn a little larger than true scale so
  they read. Class shows in block tone and size.
- The scale bar and the "metres" in the page's text follow k (for example 500 m, then 1 km).
- The same rules apply to any size once it is cheaper: a level of detail by distance from the centre, so large towns also shrink in
  file size below 50,000.
- Persistence: k depends on the peak, so a town that passes 50,000 draws its early streets smaller, at the same places in metres.

### H. Page and data
The town page lists the notable works and the districts with their classes, and has layer switches for district colours, works
and labels. The facts text says what is there and when a work first appeared (from the annals).

## Order of work

| Step | What | How checked |
|---|---|---|
| 1 | Merged blocks, level of detail and the k scale for large cities (G) | file size and time at 20k, 50k, 100k, 200k; small plans unchanged; same town and year identical twice |
| 2 | `TownContext` and its tech-by-year read; spec and page facts (A) | context for a town equals the annals' discoveries at two years; no change to drawing yet |
| 3 | Works table, taverns and artisans, civic works (B, C) | a town gains a smithy in the year the place learns smelting, nothing else moves |
| 4 | Several markets and temples (D) | counts by size and faith on three worlds |
| 5 | Districts and classes (E) | look at a large city of each tradition; class shares follow wealth and regime |
| 6 | Circumstance idioms (F), one set at a time | one world per set where it applies; scenario switches off the sets not in use |
| 7 | Page: legend, layers, facts; `docs/reference/town-plan-design.md` | in the viewer |

Plans change in steps 3 to 6 for towns that gain features: golden plan hashes (the five test plans) are recorded again at each step
and the change listed. Histories, the stats baseline and the parity tests do not change.

## Decisions (the user, 14 December 2026)

1. Classes are a picture only for now. A simulation layer may come later, and the plan's class inputs would then be re-written to read it.
2. A plan of a past year shows that year's technology.
3. Large cities are one static SVG with level of detail.
4. Buildings are named in the town's own language with an English sub-label (the plan's labels carry both; where the language has
   no word for it, the English label stands alone).
5. Order as in the table above: step 1 first, then steps 2 to 4 together.

## Risks

- Zoning and works compete for ground with the existing layout: reserved spots first, then districts, then works, then filler.
- Large plans are a heavy page whatever the level of detail; a client-side limit (canvas rendering) may be needed later.
- A past year's technology depends on the annals being complete (the history is replayed on load, so they are).
