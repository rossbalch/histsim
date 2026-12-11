# Economy: made goods, technology, trade and wealth

Code: `histsim/sim/economy.py` (the `Economy` class), `histsim/sim/industry.py` (59 recipes), the tech tree in `histsim/sim/commodities.py` (124 technologies in six ages, the institutions among them, with prerequisites that must all be known, and effects). Switch: `[economy] enabled = true` in the scenario (`poc.toml` has it on). With it off every factor it adds is exactly 1, and the main world's fingerprint is unchanged (mining on, economy off: `a72e59ff78427a36`).

Tests: `tests/test_economy.py`.

## What it does

Every 10 years, right after the trade routes are rebuilt, each settlement gets:

1. **Supply** of each raw good from its hinterland (the share of cells that can make it, saturating).
2. **Access** to goods it cannot make itself, relaxed over the trade routes. Bulky goods and perishables lose reach quickly; sea hauls are four times cheaper than land (`SEA_HAUL` 0.25).
3. **Known technologies**, a 0/1 table of places by technology.
4. **Made goods**: a recipe (cloth, wine, bronze, steel, arms, ships, potions...) is made where its technology is known and its inputs are had (geometric mean of the inputs' access, two passes so made goods feed other made goods). Bronze needs copper, tin and fuel; tin and copper rarely lie together, so bronze needs trade. Charcoal is bulky, so furnaces sit by the wood.
5. **Wealth** 0 to 1 (median about 0.5): made goods weighted by scarcity and quality grade, plus access to goods (`W_ACCESS`), plus a commerce term (how well the place's goods complement its trade partners'), plus a bonus for river mouths and harbours. Commerce counts more with the `commerce` effect (coin, guilds, banking) and in a harbour with the `sea` effect (its own ships), and a harbour gains `W_SEA` x its sea effect besides.
6. **Arms** from the best arms recipe it can make (bronze arms few, iron many, steel late).

## How technology arises (the mix the user asked for)

Technology mostly arises where the inputs are abundant, rarely where people buy the inputs regularly by trade, and it tends to leap. **A place can learn a technology only when it knows every technology it rests on.** There is no skipping: a technology with a missing prerequisite has chance 0 by every mechanism. The leaping that was wanted now happens among technologies whose prerequisites are all known: a place in ferment, cascades and inspiration. Four mechanisms and one multiplier run each decade, per place and technology whose prerequisites are known:

| Mechanism | Chance | Notes |
|---|---|---|
| local | `LOCAL` 3e-3 x abundance of the technology's inputs | the main route for craft techs |
| trade | `TRADE` 0.4 x regular flow of the inputs | rare, scaled by how much of them arrives by trade |
| spread | `SPREAD` 0.06 along routes from a place that knows, x `FRICTION` 0.4, reach by size | needs a carrier; still the commonest way |
| inspired | `INSPIRE` 0.5 x `LOCAL`, not tied to inputs | a thinker's breakthrough: how writing, law and mathematics are found |
| cascade | `CASCADE` 0.25, up to 2 | a find that makes the next step possible is followed by it at once |

Multipliers on the first, second, fourth and fifth: place size (`CAP_REF` by age), **ferment** (x4 for 80 years after a find, 30 % of finds), **learning** (`LEARN_GAIN` 1.0 x the learning effect of what the place knows: schools, writing, printing, the scientific method) and **pace** (`PACE`: 1, 1, 0.9, 0.55, 0.25, 0.08 by age, so the late ages wait on the long climb; spread is not slowed). Some techs have a **gap** (`GAPS`): years they wait after one prerequisite is known at the place (iron-working 150 after bronze-working; steelmaking 120 after iron-working; printing 150 after papermaking; blast furnace 120 after iron-working; electrolysis and drilling 200 after the blast furnace; steam power 180; scientific method 150 after printing; cannon 150 after gunpowder; also bureaucracy, banking, gunpowder, railways, microscopy, germ theory, sanitation, heavy plough, universities, public health, public finance, constitution).

**Which way a find came** (`how` in the ledger) is drawn in proportion to the four chances (keyed `economy.how<step>`), not taken as the likeliest: before, a find anywhere a neighbour knew the technology was called spread, though local and inspired chances were there too. The gap's first technology is always one of the requirements (a test checks it).

Knowledge can be **lost** in places far too small (below `LOSS_BELOW` of the age's reference size) with no neighbour who knows; **everything resting on a lost technology is lost with it** (`_close`, applied to every place each update). Farming, irrigation and spellcraft are set exactly from the simulation; seafaring and delving are OR-ed with it; foraging is always known.

Grounding from the Grainbound material: invention happens first where the inputs are local; spread needs supply chains and carriers and loses force with distance; sea transport is far cheaper than land; metals form a staircase gated by fuel and knowledge; wealth feeds city size, which feeds trade flow, which feeds wealth.

## What knowing does: effects

Each technology can carry effects (`Tech.fx`: farm, health, admin, mobility, sea, learning, defence, arms, commerce). A place's effect is the sum over what it knows, with diminishing returns: `cap x (1 - exp(-sum / cap))` (`FX_CAP`). `Economy.effect(name)` is an array over all place ids (0 where none), `Economy.row_effect(name, territory)` an array over land rows like `row_arms`, `Economy.knows(place, tech)` a bool.

| Effect | Where it acts |
|---|---|
| farm | `Economy.apply(year, conditions)`, called in `engine.step` right after the climate: `farm_factor` x (1 + 0.6 x farm), `wild_factor` x (1 + 0.15 x farm) per row, by the hinterland's place |
| health | `apply`: `death` x (1 - 0.6 x health); and `settlements.health`: target size x (1 + 0.3 x health) |
| mobility, sea | `Trade._rebuild`: each hop's cost x (1 - mean of the two rows' effect), over land and over water; open-sea lanes between ports x (1 - mean sea effect of the two ports) (`Trade._lane_arts`); the economy's access reads the same costs |
| sea (wealth) | a harbour (coastal place) gains `W_SEA` 0.3 x its sea effect, and its commerce counts (1 + `SEA_COMMERCE` x that) times |
| commerce | the commerce term of wealth x (1 + `COMMERCE_GAIN` x commerce): minting, guilds, courts, banking, parliament, public finance (cap 0.5) |
| learning | the chance of finding technology, up to twice |
| arms | added to the place's `arms` (drill, armour, siegecraft on top of the best arms it can make) |
| admin, defence | read by realms through `row_effect` (not wired here) |

## Navigable rivers

`world.edge_nav` marks the hops that follow a river downstream (or up) where the discharge is at least `NAV_Q` = 200 m3/s at both ends (about the top fifth of the river hops on the main world) and the land is gentle (mean slope at most `NAV_SLOPE` = 4 m/km). Such a hop costs `NAV_FACTOR` = 0.2 of its length in easy km (a barge: poled or towed up, drifting down), against 1 to 2 on land and half that on a small river. Because trade, the economy's access and settlement growth all read route cost, rivers now carry goods and make river towns and mouths richer. (Peoples' spread takes the larger of the travel and the plain distance, so it is unchanged.)

## Wiring into the rest of the simulation

- **Settlements**: target size multiplied by `1 + 0.6 x (wealth - 0.5)` and `1 + 0.3 x health`.
- **Trade**: the flow's "difference" term is half the old resource difference and half `economy.complement`, so places trade for what they lack in goods and made goods.
- **Realms**: might multiplied by `(1 + 0.5 × arms)` and `(1 + 0.3 × (wealth − 0.5))`.
- **Politics** (new, 7 December; `docs/reference/politics-design.md`, "What an order does to its towns"): with `[politics]` on, `economy.politics` and `settlements.politics` are the realms' `Politics`, and a realm's regime and stance reach its towns by `place_effect` arrays (free towns, and every place with politics off, are neutral): `learn` multiplies the learning boost in `_discover` (a merchant republic's towns find things 20 % readier than neutral, a dictatorship's 10 % less); `trade` and `border` multiply the cost of a hop in `_routes` (so the access to goods and the trade routes' value follow the order; the trade network itself is not rebuilt with them); `wealth` is added to each town's wealth in `_wealth` (merchant +0.04 to tribal -0.02); `farm` multiplies the farm factor in `apply`; `growth` (with the drags from bankruptcy, unrest, heavy tax and war) multiplies a town's target size in `settlements.step`. The sums are modest on purpose: +-5 % on size, +-10 to 25 % on learning, +-0.04 on wealth.
- State is saved in keyframes, restored and forked like the other parts; the digest includes the economy arrays when it is on.

## Measurements (main world, seed 1, 4000 years, economy on against off)

| | on | off |
|---|---|---|
| places at 4000 | 933 | 928 |
| size Gini | 0.719 | 0.692 |
| top-10 % share of people | 0.583 | 0.557 |
| realms alive / ever | 56 / 139 | 56 / 103 |
| wars | 359 | 288 |
| wealth sd / Gini | 0.195 / 0.214 | — |

The economy makes wealth and size concentrate a little more, and raises the number of wars and short-lived realms. The richest 10 % of places are 4 to 5 times the mean size (positive feedback), but the twelve richest places are a mix of coast, river and inland, large and small, so size is not the whole story.

### After the tech tree grew (7 December: 117 technologies, gating, effects, animals, navigable rivers)

`histsim ensemble scenarios/poc.toml --seeds 2 --workers 2` (4000 years; seed 1 and seed 2 differ most in how early places multiply: 57 against 469 places at year 2000, 972 against 1737 at 4000):

| | seed 1 | seed 2 |
|---|---|---|
| people at 4000 (millions) | 60.3 | 95 |
| first smelting / bronze / iron / steel | 1710 / 2150 / 2550 / 2840 | 1470 / 1800 / 2010 / 2290 |
| places knowing iron-working / steelmaking at 4000 | 636 / 491 | 1366 / 1140 |
| first papermaking / minting / shipbuilding | 1320 / 1950 / 1740 | 1340 / 1670 / 1730 |
| wealth sd | 0.186 | 0.150 |

Order and counts by branch (first year found, places knowing at 4000 out of 972 on seed 1 / 1737 on seed 2; from a run of each with the same constants): writing 1590 on seed 1 (719 places), code of law 2050 / 1880 (655 / 1482); mathematics 2370 / 1820, philosophy 2600 / 2020, schools 2710 / 2230, printing 2170 / 2090, optics 2600 / 2260, scientific method 2920 / 2590 (423 / 1034); bureaucracy 2440 / 2260, banking 2670 / 2350, civil service 2810 / 2380; heavy plough 2850 / 2400 (505 / 1161), crop rotation 2230 / 1990, watermill 2100 / 2060; medicine 1980 / 2020, sanitation 2960 / 2490 (430 / 1067), germ theory 3160 / 2720 (238 / 942); wheel 1970, roads 2630 / 2240, navigation 2920 / 2440, railways 3460 / 2640; masonry 1750, fortification 1950 / 2130, standing army 2840 / 2320, gunpowder 2620 / 2050, cannon 3020 / 2620. Nothing appears before its prerequisites (a test checks every place after 1400, 1900 and 2400 years). Steel arrives before 4000 in every history; the whole tree except the rarest (arcane smithing, high magic, enchanting: tied to the magic field) reaches a fifth to nine tenths of places by 4000. About 80 % of finds are by spread, a few percent each local, inspired and cascade (the first place to find a technology is usually by inspiration, cascade or local finding); cascades are most of the early finds of technologies that open no goods (law, writing, bridges). Knowledge lost: 6 and 1 over a run. Late-age technologies come 500 to 700 years after the iron age; `PACE` slows their finding (without it railways and germ theory came at 2800 on seed 1).

### Regimes and development (7 December, politics wired in)

Standing realms at 4000 years, 3 seeds each of `poc` and `third`: mean wealth of the towns and technologies at the capital by regime, tribal 0.46 to 0.48 and 66 to 69; feudal 0.45 to 0.49 and 76 to 88; dictatorship 0.49 to 0.50 and 99 to 100; oligarchy 0.58 to 0.60 and 101 to 110; republic 0.56 and 109 to 110; commune 0.55 and 109 to 111; merchant republic 0.64 to 0.69 and 103 to 113. These are in large part selection (the learned regimes need writing, law, banking or printing to be chosen at all); the modifiers themselves are small (learning 0.85 to 1.2, wealth -0.02 to +0.04, size 0.95 to 1.04). See `politics-design.md`, "What the orders do to development, measured".

## Prospecting and the place cap

Tin lies far from where people live: at year 2600 none of the 354 tin cells on the main world lay in any place's hinterland, so bronze could not be made at all. Mineral goods are now found within `PROSPECT` = 4 hops (about 230 km) of land beyond a place's own fields (`_prospect`), copper and tin travel as ingots (bulk 0.4 and 0.2), and the tin ore threshold fell from 0.1 to 0.03 (still under 1 % of land, so still precious). The number of places lived in at once (`MOST_LIVING` in `settlements.py`) rose from 1500 to 4000: the new world was stopping at exactly 1500 places in every history; uncapped, seed 1 ends with 2,256.

## Limits

- The magic layer is fixed at its starting strength when the economy is built.
- Iron-working now needs bronze-working as well as smelting, so a bronze age comes first: main world bronze 2470, iron 2700 (before: 2280); `third` bronze 1820, iron 1820 (before 1700), steel 1890. Bronze-working is also prompted by copper to hand (`ALSO_PROMPTS`). Bronze arms: 5 places on the main world, 79 on `third` (tin's ore threshold is 0.02, 0.76 % of land, still precious). Iron arms fell to 66 and 316 places as iron comes later.
- Technology finds appear in the annals: `discovery` (the first anywhere, engine), `discovery_realm` (the first time any town of a realm knows a technology it learned in that update; a realm gaining a town that already knows it, or founded knowing it, takes it in silently, so one record per realm and technology at most) and `institution` (the first time a realm's capital learns an institution technology, `economy.INSTITUTIONS`). `Economy.realm_firsts(year, realms)` returns them and sets `inst_firsts`; the per-realm sets (`realm_known`, `realm_inst`) are saved in state. Sentences: `economy.DESCRIBE` (registered by the chronicle).
- The trade mechanism is rare (12 finds), as asked, but is the least tested.
- Farming arts (the iron plough, crop rotation and the rest) now raise farm capacity through `farm`; characters have no skills from practice.

## Institutions (round 5, 8 December)

The contract ids (`docs/archive/contracts-round5.md`) are all technologies: `customary-law` (Farming), `taxation` (Bronze), `code-of-law`, `census`, `bureaucracy`, `courts`, `guilds`, `standing-army` (Iron), `civil-service`, `banking`, `universities`, `parliament`, `quarantine`, `public-health` (Steel), `constitution` (Industry). New this round: `courts` (code of law, taxation; admin 0.08, commerce 0.02), `guilds` (customary law, minting, weaving; commerce 0.10, learning 0.02), `universities` (schools, libraries, courts; learning 0.18), `parliament` (courts, taxation, guilds; admin 0.10), `public-health` (sanitation, bureaucracy, census; health 0.15), `constitution` (parliament, printing, civil service; admin 0.15). `quarantine` now also rests on `census`. Realms read them by `tix` / `knows`; disease reads `public-health` and `quarantine` through `health`.

### Discovery mix and pace (round 5, `poc.toml`, 2500 years)

The `how` of a find is now drawn in proportion to the four chances; `SPREAD` 0.10 to 0.06; `PACE` for the Iron, Steel and Industry ages 0.6/0.35/0.15 to 0.55/0.25/0.08; new or longer gaps (blast furnace, electrolysis, drilling, steam power, scientific method, cannon, microscopy and the late institutions).

| | seed 1 before | seed 1 after | seed 2 before | seed 2 after |
|---|---|---|---|---|
| finds (all ways) | 2356 | 1517 | 20768 | 11083 |
| spread / local / inspired / cascade / trade | 81 / 6 / 6 / 7 / 0 % | 59 / 14 / 19 / 8 / 0.2 % | 87 / 3 / 4 / 6 / 0 % | 65 / 12 / 15 / 7 / 0.1 % |
| firsts by age 1-5 | 8 / 31 / 23 / 4 / 0 | 8 / 31 / 19 / 1 / 0 | 8 / 31 / 41 / 22 / 3 | 8 / 31 / 38 / 7 / 0 |
| first of age 4 / age 5 | 2030 / — | 2340 / — | 2070 / 2210 | 2090 / none by 2500 |
| annals discovery_realm / institution | — | 150 / 7 | — | 598 / 36 |

The early ages are untouched (the same firsts to the decade); the Steel age opens at the same time but fills more slowly, and on seed 2 no Industry technology is found by 2500 (before: 2210). Diffusion is slower, so fewer places know each technology at a given year.

## Round 6 (9 December): small places adopt faster

The median spread lag (first find to half the living places) was about 2,000 years on fourth and seventh. At year 3,250 on fourth (seed 1) places under 300 people knew 3 to 9 technologies against 43 to 73 in towns of 1,000+; most middle-age technologies had reached 80 to 90 % of the towns but 0 to 14 % of the hamlets. The binding term was the route flow, not the size: a hamlet's summed flow is about 0.01, so its spread chance was a hundredth of a town's.

- `REACH_SHARE` 0.2, `REACH_POWER` 0.35 (were 0.5 and 0.5): `reach` = (size / (0.2 x CAP_REF[age])) ** 0.35, so a place of 50 reaches 0.85 of an age-3 technology's spread (was 0.5). Alone this changed little (fourth seed 1: 1,860 years).
- `SPREAD_POWER` 0.35 (was 1): the summed flow counts as flow ** 0.35, so a thin route still carries news to a hamlet (0.01 counts as 0.2).
- `CASCADE_MAX_AGE` 4: a cascade no longer reaches age-5 technologies, which must be found locally or by a thinker. It delays little: most first age-5 finds are `inspired` or `local`.

Measured (4,000 years, seeds 1 and 2; round 5 in brackets): spread lag fourth 1,330 / 1,510 (1,680 / 2,210), seventh 1,620 / 1,140 (2,220 / 1,690), poc2 1,000 / 690 (1,310 / 1,250). The towns-only lag (places of 1,000+, `ensemble.SPREAD_TOWN`) is 440 to 750. First age-5 finds: 2,750 / 2,320 on fourth, 3,020 / 2,160 on seventh, 2,810 / 2,370 on poc2: half come before 2,900, about 300 to 600 years earlier than with the reach change alone (3,030 / 3,180, 3,430 / 2,390, 3,340 / 2,750). Lower `PACE[4]`/`PACE[5]` (0.18 / 0.03) did not delay them either. Faster spread also raised bankruptcies (more realms know costly arms), see politics-design.md.
