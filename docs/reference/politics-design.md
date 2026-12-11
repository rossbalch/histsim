# Politics: regimes, stances, treasuries, marriages and coups

7 December 2026. Code: `histsim/sim/politics.py` (tables and the `Politics` class), hooks in `sim/realms.py`, `sim/characters.py` (marriages, coups, defections), `sim/chronicle.py` (sentences), `ensemble.py` (measures). Switch: `[politics] enabled = true`, `rate` (how readily regimes and stances change) in the scenario; needs `[kingdoms]`. It is on in `poc`, `second` and `third`. Off, nothing here runs, no random number is drawn, and a history is exactly as it was (`tests/test_politics.py`, `Neutral`).

Tests: `tests/test_politics.py`.

## What a realm now has

- an internal **regime** (`realm["regime"]`): how it is ruled and how its rulers are chosen;
- an external **stance** (`realm["stance"]`): how it behaves toward the free towns and its neighbours;
- a **treasury** (`realm["treasury"]`), a stock of coin, with a ledger by kind (`realm["flows"]`);
- **kin** (`realm["kin"]`): the houses its rulers have married into (claims on the throne, peace for a generation).

All of it is in the realm dictionaries, so it is saved in keyframes, replayed by forks, and part of the digest. The regime and stance appear in `realms()` (and so in the world frame's realms list: `regime`, `regime_label`, `ruler_title`, `stance`, `stance_label`, `treasury_years`, `bankrupt`) and in `realm_detail` (also `treasury`, `income_year`, `income_turn`, `expenses_turn`, `flows`, `debt_limit`, `regime_log`, `stance_log`, `kin`).

## The tables (data, not code)

`REGIMES` and `STANCES` are dictionaries of rows. A row has `need` (prerequisites), `weight` (how likely it is to be chosen) and `mods` (what it does). A new regime or stance is a new row; nothing else needs touching except, for a new way of choosing rulers, the `succession` word. `check_tables()` names any row using a key nobody reads (the tests run it).

### Modifier keys

Factors (1 = no change; regime and stance multiply): `war` (hazard of attacking), `join`, `subdue` (taking a free neighbour: willingly, by force), `reach` (x `HOLD_KM`), `sea_join` (joining over a sea route: the trade routes' `sea` flag), `span` (x `SPAN_TOWNS`: towns before strain), `levy`, `defence`, `coup` (chance a ruler is overthrown in unrest), `crisis` (chance a succession is contested), `fade` (unrest left after a turn), `dist` (how fast loyalty falls with distance), `rise` (towns' readiness to rise), `peace` (chance of peace after a campaign), `tax`, `collect` (how much of the tax is reached), `holy` (war over faith), `faith` (loyalty lost to another faith), `upkeep` (cost of soldiers); and the development keys, read through `Politics.place_effect` (see "What an order does to its towns"): `learn`, `trade`, `border`, `growth`, `farm`.
Amounts (0 = none; added): `raid` (a war motive: plunder), `hire` (readiness to hire swords), `debt` (years of income that may be owed), `roam` (chance a turn the capital moves), `wealth` (added to the wealth of the realm's towns, on the 0 to 1 scale).

### Needs

`tech` (all of), `any` (a list of groups, one of each), `towns` (low, high) with `stay_towns` (a higher limit for staying), `faith` and `zeal` (a faith held and a ruler at least this zealous), `coast`, `land` (herders' country: the capital's farming share within a range, or grass on poor soil, with `stay_` limits), `wealth_or` (a wealth, or one of some regimes), `ruler` (a trait at least so much). The technologies are read at the **capital** with `economy.known[economy.tix[id]]`. Every id the tables name is in the tree (writing, mathematics, philosophy, code-of-law, bureaucracy, banking, minting, printing, seafaring, shipbuilding, riding, herding; a test checks it); the stand-in table `TECH_FALLBACK` is gone, and an id the tree lacks is simply unknown.

### Regimes

| regime | title | rulers | needs | what it does (modifiers) |
|---|---|---|---|---|
| tribal (chiefdom) | chief | heir | at most 6 towns (stays to 8) | unrest fades faster (0.92), little span (0.7), strong levy 1.15, poor taxes (0.5 x 0.7), no debt |
| feudal | king | heir | nothing | loyalty falls faster with distance (1.4), but lords hold more towns (span 1.4); levy 1.1; taxes 0.7 x 0.65; towns rise more (1.25); debt 0.3 |
| oligarchy | high councillor | elected, term 30 | writing | unrest fades (0.94), coups 0.7, crises 0.8, war 0.9, debt 1.5, hires a little |
| merchant republic | doge | elected, term 20 | writing, banking or minting, seafaring or shipbuilding, at most 12 towns | war 0.6, levy 0.6, taxes 1.25 x 1.2, unrest fades (0.88), coups 0.5, peace 1.3, hires (0.8), debt 3.0 |
| republic | president | elected, term 12 | writing, code of law, and philosophy, a parliament or a constitution | unrest fades (0.85), levy 0.8, war 0.8, coups 0.3, crises 0.4, rises 0.7, peace 1.2, debt 1.5 |
| commune | general secretary | elected, term 20 | bureaucracy, printing | levy 1.2 (discipline), taxes 0.85 x 1.2, unrest fades (0.82), coups 0.6, distance 0.9 |
| dictatorship | dictator | the strongest | nothing | levy 1.15, war 1.15, coups 1.5; strong dictator (ability and martial average 0.55 or more): unrest x 0.85; weak (under 0.45): unrest up to +0.04 a turn and a contested succession twice as likely (`strain`, `crisis_factor`) |
| theocracy | high priest | chosen by the faithful | a faith held, ruler's zeal 0.6 | war over faith x1.6 and a stronger motive, little loyalty lost to the faith, unrest fades (0.92) |

The weights of choosing one (`weight`): a base; a factor per way of founding (`rose` by gathering neighbours, `rising` against a parent, `fall` from a ruin, `civil war` out of a split); the realm's wealth, size, the people's `unity` and `span`, the ruler's zeal, unrest. Merchants favour wealth and coasts and small realms; oligarchs wealth; republics and communes risings and unity; dictators unrest, falls and civil war; theocracy the ruler's zeal.

### Stances

| stance | needs | what it does |
|---|---|---|
| neutral | nothing | no settled aim: nothing changes |
| expansionist | ruler's ambition at least 0.35 | war 1.6, joining 1.5, subduing 2.0, reach 1.1, levy 1.1, peace 0.7; tag `expansion` on its wars |
| isolationist | nothing | war 0.25 (fights when attacked), joining 0.6, subduing 0.3, taxes 1.1 (trades more), peace 1.3, defence 1.1; likelier after a defeat or from a fallen realm |
| colonialist | seafaring and shipbuilding, and a port: the capital or any town of the realm on a coast (`facts.port`) | joining over a sea route x4, reach 1.4, war 0.9; free towns a sea route reaches join as `colony`, the distance reckoned from the port the route leaves, not from the far capital |
| city-state | at most 3 towns (stays to 5), wealth 0.55 or a merchant or oligarchic regime | small, fortified (defence 1.4), trading (taxes 1.2), war 0.5, joining 0.2, subduing 0.1, peace 1.3 |
| nomadic | riding or herding, and herders' country: farming share under 0.55 or grass (pasture x (1.2 - soil)) of 0.3 (stays to 0.8 or 0.2) | reach 1.8, span 3.0 (little unrest from size), defence 0.75, war 1.3, `raid` +1.2 (plunder as a war motive, tag `raid`), taxes 0.6 x 0.6, the capital moves now and then (`capital_moved`, why `roamed`) |

## How they are chosen and how they change

- **At founding** (`Politics.found`, from `realms._new_realm`): a weighted draw over what the capital's technologies, the realm's size, wealth, species leaning, the ruler's zeal and ambition, and the way it was founded allow. A realm split off in civil war likes its parent's regime (x3); one born of a rising dislikes it (x0.4).
- **Reform**: each calm turn (unrest under 0.5) a realm looks again with chance `REFORM` x rate and may take another regime allowed by its technologies and circumstances (the present one counts `STICKY` times). A rich realm turns to merchants or oligarchs; new learning opens others. A ruler of an hereditary line leaves office when a reform makes rulers elected (`ruler_left`).
- **Revolution and coup**: when unrest overthrows a ruler, with chance `REVOLUTION` the realm takes a new regime (weighted toward republic, commune and dictatorship by `revolt`), else with chance `DICTATOR` a general takes it (dictatorship).
- **Conquest and size**: a realm of 25 towns or more under an elected regime may turn to a dictator (`OVERSTRETCH`); a realm that has just swallowed a whole realm may become a dictatorship or a feudal order. A tribal realm that outgrows 8 towns becomes feudal at once.
- **Lost needs**: a regime or stance whose technologies, size or faith are lost is left at once for the best allowed (`how: forced`).
- **Stance** is reviewed every turn with chance `STANCE_REVIEW` x rate; the present stance counts `STICKY_STANCE` times, so changes are rare. A realm that lost its capital or split within 40 years leans isolationist; a successful, ambitious ruler leans expansionist; a rich coastal realm with ships, colonialist. A city-state that grows past 5 towns must change.
- Every change is an annals record (`regime_changed`: from, to, how = reform, revolution, coup, conquest, forced, with why tags; `stance_changed`), told in `chronicle.py`. A realm's name in the chronicle follows its regime: the republic, merchant republic, commune, oligarchy, theocracy or chiefdom of X.

### Rulers' succession

`succession` is `heir` (the old way: heir, child and regency, crisis), `elected` (a term of `term` years, a little longer or shorter by chance; low `crisis`; `how: elected`; the ruling class is refreshed more), `strongest` (the best of the claimants; a contested succession in 30 in 100 cases, twice that under a weak dictator; the new ruler is stronger than the average) and `chosen` (by the faithful). A contested succession is a `succession_crisis` with unrest; a realm with a house married into it (below) may then be taken by the claimant (`how: claim`, 50 in 100).

## Money and the costs of war

Amounts are in coin; everything told to the reader is a multiple of a year's income.

- **Income** a year = `TAX_UNIT` x tax (regime x stance) x people x (0.4 + wealth) x collection x reach. Collection is `COLLECT_BASE` plus writing, bureaucracy, banking and mathematics (capital), times the regime's and stance's `collect`; reach is the people-weighted mean of exp(-km from the capital / `COLLECT_KM`).
- **Expenses**: upkeep of the levy under arms (`STANDING` of it in peace, `MOBILISED` at war; cost per soldier from `SOLDIER_COST` x (1 + `ARMS_COST` x arms)), administration (`ADMIN` of income), each battle (the soldiers who took the field x `CAMPAIGN`, a siege extra for the taker), hired swords, interest on debt, and works and court (`WORKS` of what is saved above `RESERVE` years of income, so the treasury does not grow without end).
- **Gains**: plunder from towns taken, subdued or sacked (`PLUNDER_YEARS` years of the town's own taxes), tribute after a won war (`TRIBUTE` of the loser's treasury), bribes for peace. Every flow goes through `Politics.flow`, which books it by kind: **treasury = the sum of `flows`**, always.
- **Debt**: a realm may owe its regime's `debt` years of income, a quarter of that without banking. Past that it is **bankrupt** (annals `bankruptcy`): most of the debt is repudiated, its levy is `BROKE_MIGHT` of what it was, unrest rises, and each war is ended in peace with chance `BROKE_PEACE` a turn (`how: broke`). It stops being bankrupt only when its treasury holds `RECOVER_AT` (a quarter of a year's income), so it does not flap in and out of bankruptcy, which was counted as a new bankruptcy each time.
- **Thrift** (tuning of 7 December): a realm whose treasury is below zero keeps its soldiers and its court `DEBT_THRIFT` (0.3) cheaper; for 30 years after a bankruptcy (the same fading as the development drag) it also cuts its soldiers' keep and campaigns by up to `AUSTERITY` (0.25). `ADMIN` is 0.30 of income (was 0.35), the works and court only take what is above `RESERVE` = 1 year of income (was 0.5), and the keep of a tribal or nomadic realm's soldiers is 0.45 (herders and clansmen feed themselves; was 0.7 and 0.8). Measured cause of the 60 bankruptcies a history: most were realms of one to three towns (nomads, tribes) whose keep of soldiers and administration were 90 to 120 % of their income in peace, so any bad turn bankrupted them, they repudiated, left the state at once and went bankrupt again 10 to 20 years later; the large realms went bankrupt in war, when one battle cost two years of income against a reserve of half a year.
- **Rich realms**: with `HIRE_AT` years of income in hand a realm at war may hire swords (chance `HIRE_BASE` + the regime's and stance's `hire`, a turn): they cost, and add `HIRE_MIGHT` to its might for the turn (annals `hired`, once per war and side). A losing realm with `BRIBE_AT` years in hand may buy peace (annals `tribute`, why `bribe`).
- **War reasons** (a reason is a motive, not a circumstance; `war_motives` is given the attacker's might edge at the front and how much wealthier the target town is than its capital):
  - `plunder`: the attacker is bankrupt or in debt (always); or its treasury is under `PLUNDER_THIN` (1.8) years of income and the neighbour is a prize (a town `PLUNDER_RICH` wealthier than its capital, or a treasury of `PLUNDER_HOARD` years) and not much the stronger (edge under `PLUNDER_EDGE`); or its stance is a raiding one (nomads, `raid` > 0) and the neighbour is a prize. Each adds to the motive. A war with this tag that the attacker wins ends, at the peace, with plunder taken from the loser's coffers (`tribute` annal with `how: plunder`, `LOOT` years of the loser's income, at most its treasury and a third of a year's income more), besides what each town taken yields.
  - `hire`: a realm with `HIRE_MOTIVE_AT` (2) years in hand, not already the stronger (edge under `HIRE_TIPS`, 1.3) but who with `HIRE_MIGHT` more might would stand level or ahead (edge x 1.25 at least `HIRE_LEVEL`, 1.05): the swords a full treasury can buy tip it into a war it would not otherwise take. Before, the tag was on every war of a realm with 2 years in hand (the test `m["hire"] + HIRE_BASE > 0.3` was always true), 60 in 100 of all wars. That a side hired swords is a different fact, kept in `war["hired"]` and in the annals `hired` (ensemble: "wars: a side hired swords (not a reason)").
  - `raid` (nomads), `expansion` (expansionist). Told as "to plunder a richer neighbour and make good a thin treasury", "emboldened by the hired swords a full treasury could buy", "to raid and plunder", "in a bid for wider lands".

## What an order does to its towns (development)

Until 7 December politics changed war, joining, unrest, might, treasury and succession, and nothing it did reached the economy or the settlements. Now each regime and stance also carries six modest modifiers on the towns of its realm. `Politics.place_effect(name, n)` returns an array over places: the owning realm's value, and neutral (1, or 0 for `wealth`) for a free town, for any town when politics is off (`settlements.politics` and `economy.politics` are `None`), and for a place gone. The values are computed from the realm dictionaries each time they are read (no new cache), so forks and replays agree.

| key | read by | what it does |
|---|---|---|
| `learn` | `economy._discover` | x the chance of finding a technology (local, trade, spread, inspired; not the cascade) in the realm's towns, on top of schools and ferment |
| `trade` | `economy._routes` through `Politics.hop_factor` | x the cost of a trade hop whose two ends are in the realm (below 1: cheaper), so the economy's access to goods follows it |
| `border` | the same | x the cost of a hop across the border, the product of the two sides' values (free towns count 1) |
| `growth` | `settlements.step` | x the target size of the realm's towns |
| `wealth` | `economy._wealth` | added to the wealth (0 to 1) of the realm's towns, before the clip |
| `farm` | `economy.apply` | x the farm factor of the realm's lands (manors, collectives) |

Values (regime x stance, multiplied; wealth added): learning 0.85 (tribal) to 1.2 (merchant, republic), with oligarchy 1.12, commune 1.08, feudal 0.97, dictatorship 0.90, theocracy 0.88; stances isolationist 0.92, nomadic 0.92, city-state 1.1, colonialist 1.05. Trade inside the realm: merchant 0.85, republic 0.92, oligarchy 0.95, tribal 1.05; border: isolationist 1.25, merchant and colonialist and city-state 0.90 to 0.95. Growth: merchant 1.04, republic 1.03, city-state 1.03, oligarchy 1.02; tribal, dictatorship 0.97, commune 0.98, nomadic 0.95, expansionist 0.98. Wealth: merchant +0.04, oligarchy, republic, city-state +0.02, colonialist +0.015; tribal, commune, nomadic -0.02, dictatorship -0.015, feudal, theocracy, isolationist -0.01. Farm: feudal 1.03 (the manor), commune 1.02. A test keeps every pair inside 0.7 to 1.35 for learning, 0.88 to 1.1 for growth and 0.07 for wealth, so the world is not dominated by politics.

Drags besides the table (`Politics.realm_effect`), which multiply the growth and take from the wealth:

- **Bankruptcy** (`drag`): 1 while the realm is bankrupt, then fading linearly to 0 over `BROKE_DRAG_YEARS` = 30 years from the year it last went bankrupt (`realm["broke_year"]`, saved with the realm and in the digest). Target size x (1 - 0.06 x drag), wealth - 0.05 x drag.
- **Unrest**: above 0.3, target size x (1 - 0.06 x how far unrest is up to 1).
- **Heavy tax**: tax (regime x stance) above 1.15 takes 0.12 of the excess from the growth (a merchant republic that is also a city-state: 4 %).
- **War**: a realm at war, x 0.985; a capital that knows a code of law, x 1.015 ("peace and law help, tyranny and heavy tax hurt").

`realm_detail` carries `development`: `mean_wealth` of the realm's towns, `techs_at_capital`, `effects` (the six values as they stand now) and `bankruptcy_drag`, so that regimes can be compared (the ensemble prints mean wealth and technologies at the capital by regime: "development: wealth, merchant" and the like).

## Marriages, coups, defections (`characters.py`)

- **Marriage**: after a peace between two realms (chance 25 in 100, `MARRY_PEACE`), or for neighbours whose rulers are friends or allies (`MARRY_FRIENDS` a turn). A `marriage` annal; both realms' `kin` list the other house; the rulers (if they are characters) get a kin bond (`kin` on their cards) and the deed "married into the house of X". Realms whose houses married within `MARRIAGE_YEARS` (30) have war hazard x `MARRIED_WAR` (0.3). For `CLAIM_YEARS` (120) the house may take the throne in a contested succession.
- **Coup**: a hero, lawgiver or revolutionary (ambition 7 or more, trait treacherous, restless or proud) in a realm in unrest (over `PLOT_AT`) or under a weak ruler may seize the throne: chance `COUP_CHAR` a turn x (0.5 + unrest above the line + 0.5 if weak) x ambition / 10, doubled if they are rival or nemesis of the ruler. The character becomes the ruler in their own name (their card: calling `ruler`, `was` the old calling, deed "seized the throne of X", epithet "the Usurper"); the realm may then become a dictatorship (`after_overthrow`).
- **Grudge** (`Characters.grudge`, "a:b" -> ill will between two realms, saved with the characters and in the digest): a war declared adds 0.2 (`GRUDGE_WAR`), a town taken 0.22 (`GRUDGE_TAKEN`; both were 0.25), a peace leaves 0.75 of it, a marriage 0.5, and 2.5 in 100 fades each turn (a half-life of about 140 years). `feud(a, b)` is the rulers' bond (if both are characters) less the grudge, so a quarrel outlives the rulers who began it; below `realms.FEUD` (-0.6) the next war is likelier (tag `feud`). Before this the feud was only the bond between two living rulers, whose reigns are short, and a feud almost never stood: 0.3 per history.
- **Defection**: a hero (might 6 or more) of a town of low loyalty (under 0.7) in a realm at war or in unrest, who is treacherous, restless, proud, greedy or envious (or very ambitious), may take the town over to a neighbouring realm (a friend of the realm if there is one, else an enemy at war with it, else any neighbour). An annals `defection`; the hero's deed "took X over to Y", enmity with the old ruler and trust with the new.

## Tuning of 7 December (second pass)

Measured on `poc` and `third`, 3 seeds each, 4000 years (the first 4000-year ensembles are in `../archive/project-report.md` section 16); the numbers before are the "Final ensembles" there.

| | before (poc / third) | after, poc | after, third |
|---|---|---|---|
| bankruptcies a history | 68 / 56 | 14 | 16 |
| realms ever / standing | 182 / 69 and 219 / 101 | 201 / 88 | 199 / 112 |
| wars | 619 / 540 | 533 | 409 |
| Highland realms ever | 0 / 2 | 7 (11, 10, 0) | 10 (12, 18, 0) |
| Forest realms ever | 0 / 0 | 0.7 | 2 |
| wars with a feud | 0.3 | 20 | 19 |
| republic / commune standing | 2 / 0.3 | 8.7 / 5 | 7 / 5 |
| colonialist standing (ever) | 0.7 | 3 (8) | 3 |
| claim successions (marriages) | 84 in one seed | 45 (91) | 43 (86) |
| coups | 18 / 22 | 14 | 23 |

What was found and changed:

- **Highland and Forest**: not the thresholds on size or span. The Highland folk have a farming share of exactly 0.00 in every town (they delve and herd), and the founding rule asked for 0.05 (`found_farming`), so no Highland town was ever eligible; set to 0 in `poc` and `third`, with `found_size` 0.2 (their towns reach 500 to 800 people). A realm also needed a free smaller neighbour to gather, which their scattered towns lack: a people whose `found_size` is under `realms.LONE_SIZE` (1) may now found a realm of one town. (Before the fix no Highland town was owned by any realm on the samples, so nobody was conquering them either.) The Forest folk are another matter: about 600 people to a land row over 3,000 rows, no town ever founded by them (no place has a Forest majority in a 2600-year sample), so Forest realms stay rare (founded when a few Forest towns do rise); more Forest people per row is the fix (species `growth` or `farming`), not a realm rule.
- **Feuds**: the bond lived between two living rulers (their `bonds` in `characters.py`), whose reigns are short, and a war's first blow is only -0.35, so the -0.6 line was reached by about one war in two thousand (0.3 feuds a history). Realms now keep a grudge that outlives the rulers (see Marriages, coups, defections). Also the hazard formula for a feud was reading `-standing - FEUD + 0.5`, which put the feud's multiplier at 3 at the very line instead of 1.6; it now reads `FEUD - standing + 0.5`.
- **Republic and commune**: the tables already named the real technology ids (the stand-ins in `TECH_FALLBACK` were never used: all of writing, code of law, philosophy, bureaucracy and printing are in the tree), so the needs are unchanged and `TECH_FALLBACK` is gone. What kept them rare was the weights: a reform picks among the regimes whose needs are met with the present one counting 3 times, so a republic (base 0.4, `rose` 0.4) was drawn in 1 reform in 40. Republic base 1.2 (`rose` 1.0), commune 0.8 (0.6).
- **Colonialist**: weight base 0.5 to 1.5 and `wealth` 1.5 to 3.0, neutral 2.0 to 1.5 (neutral with the present-stance factor of 6 swallowed the rest).
- **Claim successions** are 1 to 2 % of all successions (45 in a history of several thousand crownings; 1 in 60 in the 1000-year samples) and about half the marriages; not "most". `CLAIM` and `MARRY_PEACE` are unchanged.

### What the orders do to development, measured

Standing realms at 4000 years, mean over the 3 seeds (poc / third): mean wealth of the realm's towns, and technologies known at the capital (of 118).

| regime | wealth | technologies |
|---|---|---|
| tribal | 0.46 / 0.48 | 66 / 69 |
| feudal | 0.49 / 0.45 | 88 / 76 |
| dictatorship | 0.49 / 0.50 | 100 / 99 |
| theocracy | 0.62 / 0.53 (1 to 3 realms a history) | 79 / 104 |
| commune | 0.55 / 0.55 | 111 / 109 |
| republic | 0.56 / 0.56 | 109 / 110 |
| oligarchy | 0.58 / 0.60 | 110 / 101 |
| merchant republic | 0.69 / 0.64 | 113 / 103 |

Read this carefully: it is **not a clean effect of the modifiers**. The regimes with needs (oligarchy, merchant, republic, commune: writing, law, banking or printing at the capital) can only be taken by a realm whose capital already has those technologies, so they stand on the high side by selection, and merchant realms are chosen for being rich and coastal (`wealth` 4.0, `coast` 1.0 in the weights). Feudal and tribal realms are the young and the small. What can be said: the order of wealth is the order the modifiers give (merchant +0.04, oligarchy and republic +0.02, then feudal, tribal and commune, dictatorship), and every gate-free regime, tribal, feudal and dictatorship, lies well under the others, which the modifiers alone (+-0.04) cannot explain. The modifiers are +-10 to 25 % on learning, +-5 % on size, and the controlled calculations are in `tests/test_politics.py` (`Development`).

## Tuning of 7 December (third pass: war reasons, plunder, colonies, feuds)

Measured on `fifth`, `sixth` and `seventh` (3 seeds each, 4000 years; the "before" is `../archive/ensemble-new-worlds.md`; the ensembles were run with the colonialist weight at 1.2, which was then halved to 0.6, checked on 4 histories replayed from year 1800). Means of the three seeds:

| | before (fifth / sixth / seventh) | after (fifth / sixth / seventh) |
|---|---|---|
| wars with the reason `hire` | 168 / 59 / 274 (64 / 63 / 58 % of wars) | 17 / 3 / 39 (7 / 3 / 7 %) |
| wars with the reason `plunder` | 5.7 / 0.7 / 10.7 (2 / 1 / 2 %) | 24 / 5 / 39 (10 / 6 / 7 %) |
| wars in which a side hired swords | not counted | 131 / 29 / 357 |
| plunder carried off at a peace (`tribute`, how plunder) | 0 | 10 / 1 / 7 |
| bankruptcies | 10 / 1 / 19 | 10 / 3 / 17 |
| colonialist realms ever | 1.3 / 3 / 4.7 | 12 / 5 / 13 (halved weight afterwards: 9 to 11 on the replays of the two big seeds) |
| colonial joins in the annals | 0 / 0 / 0 | 7 / 8 / 11 |
| wars with a feud | 14 / 3.7 / 21 | 4.3 / 0.3 / 10 |
| Highland realms ever | 2.7 / 0 / 7 | 1.7 / 0 / 9 |

What was found and changed:

- **`hire` was on every war of a realm with two years of income in hand**: `war_motives` tested `m["hire"] + HIRE_BASE > 0.3`, and `HIRE_BASE` alone is 0.4, so the regime's readiness never mattered, and the average treasury is 2 years. The tag now needs the swords to tip the fight (see War reasons above); that a side did hire swords is recorded as before (annals `hired`, `war["hired"]`) and counted separately by the ensemble.
- **`plunder` was only for the bankrupt or in debt** (10 bankruptcies a history, so 6 wars). Now also the thin-treasury realm facing a prize, and the raiding stance facing a prize; a won plunder war carries off coin at the peace. Bankruptcies stay where they were (the tag adds a motive, not a cost). Thin means under 1.8 years: treasuries stay near 2 (works spend what is above a year), so a lower line left sixth with no plunder war at all.
- **Colonialists were rare for two reasons.** (1) The need was a *coastal capital*: only 4 to 8 of 40 to 130 standing realms have one (the mesh's coast is a thin line of rows), while nearly all know seafaring and shipbuilding by the end. It is now a *port*: the capital or any town of the realm on a coast (`facts.port`). (2) A free town over the water was reckoned at its distance from the capital, so a colony across the sea a thousand kilometres from the capital was held at `exp(-d / HOLD_KM)` of nothing; a colonialist now reckons it from the nearest of its own towns the sea route leaves. The weight base went 1.5, then 1.2 and is 0.6, now that the realms qualify.
- **Feuds**: `GRUDGE_WAR` 0.25 to 0.2 and `GRUDGE_TAKEN` 0.25 to 0.22; a war with two towns taken made a feud for the next war at once. Feud wars are about 2 in 100 (the count follows the number of wars: 0 to 1 on the small `sixth`, 10 on `seventh`).
- **Highland realms on `sixth`: none, and not a rule problem.** At year 1800 the Highland folk hold 900 land rows and 0.5 million people, but no row's target town size reaches 300 (the founding line, `settlements.FOUND_MIN`): at most 141, against 2,600 for the human towns, and there is not one Highland place in the world (`fifth` at 1800: at most 57, no place either; the 5 to 8 Highland realms of `fifth` and `seventh` come from the later growth of the densest rows). The realm rules cannot found a realm in a place that does not exist; the cure would be in the species (`growth`, `farming`, `found_size` as a town size) or in the settlement rule, not here, and is left.

## Round 5 (8 December 2026): institutions, personal unions, heirs, colonies, skill

### Institutions shape regimes

The contract's institution technologies (`INSTITUTIONS`: customary-law, code-of-law, courts, bureaucracy, census, taxation, standing-army, civil-service, guilds, banking, universities, parliament, constitution, public-health, quarantine) are read at the capital through `economy.tix` (an id the tree lacks is unknown, so this worked before C's ids landed). `realm["inst"]` holds those known at the capital, looked at every turn in `money` (saved with the realm and in the digest). Three data-driven tables:

- `INSTITUTION_MODS` (every regime): customary law and courts make unrest fade (0.98, 0.96) and courts and a code of law make towns rise less; census and taxation collect more (1.03); bureaucracy and the civil service hold more towns (span 1.1, 1.15) and the civil service fewer coups; a standing army a larger, dearer levy; guilds a little wealth and cheaper trade inside; universities learning 1.06; a parliament and a constitution fewer coups and contested successions.
- a regime row's `inst` (that regime only): guilds and banking for merchants (wealth +0.012, trade 0.95), parliament and constitution for republics (coups 0.8), the civil service and census for communes, the standing army for dictators (coups 0.8), courts for feudal kings (risings 0.9).
- a regime row's weight `know` (added to the weight's exponent when known): republics favour parliament (+1.0), a constitution (+1.2) and courts; merchants guilds (+1.0) and banking; oligarchs guilds; communes the civil service; dictators a standing army; feudal kingdoms are less likely with a civil service, a parliament or a constitution (-0.6, -0.5, -1.0), chiefdoms with a code of law or bureaucracy, theocracies with universities or a constitution.
- needs: a republic needs writing and a code of law, and one of philosophy, a parliament or a constitution (was: writing, code of law and philosophy).
- collection (`COLLECT_TECH`): census +0.05, taxation +0.05, civil service +0.10 besides writing, bureaucracy, banking and mathematics (bureaucratic tax collection; at most 1.2).

`mods_of(regime, stance, inst)` combines all of it (cached by the three); `Politics.mods(realm)` reads `realm["inst"]`. `check_tables()` checks the weight keys, the `inst` rows and `INSTITUTION_MODS`. The `institution` annals record (the first time a realm's capital knows one) is written by the engine from C's ledger, not here.

### Personal unions (`realms.py`)

When a contested succession is won by a claim through marriage (`_succeed_in_doubt`, chance `CLAIM`) and the claiming house still rules its own realm, that ruler takes this throne too (`_unite`): a second ruler record, `twin` of the first (same name, birth, span and traits), `how: union`; both realms get `realm["union"] = {with, since, senior, annal}` (the claimant's realm is the senior); annals `personal_union` (how `formed`), and any war between them ends (peace `union`). While united they do not fight each other (`_war_hazard` is 0), and in a war with an outsider each takes `UNION_MIGHT` (0.5) of the other's might at the front. The union ends (`_union_ends`, annals `personal_union` with how `merged` or `parted`):

- the shared ruler dies of age (both records die the same year): with chance `UNION_MERGE` (0.35) the junior realm joins the senior (its towns change hands peacefully, it ends with end `union`), else they part and each chooses its ruler;
- the ruler dies another way (battle, plague): they part, both thrones empty;
- the ruler is overthrown in one realm or leaves office there (a term): they part, and the ruler keeps the other;
- one realm falls: the other goes on alone.

### Named heirs (`characters.py`, `realms._heir_succeeds`)

See `characters-design.md`, "Heirs and skill": a ruler of an hereditary regime names an heir, a character (annals `heir_named`), who is crowned as themselves; an idle, craven or frail heir is contested (`HEIR_TRAITS`), an ambitious treacherous heir may seize the throne early.

### Colonies at new sites (`realms._colonies`)

A colonialist realm (not bankrupt) holding `COLONY_AT` (1) year of income founds a colony with chance `COLONY` (0.06) x rate a turn: from each of its standing ports (member towns on a coast) it looks at empty coastal rows (not iced or drowned, no place within `COLONY_GAP_KM`, 120 km) on **another landmass** (land rows joined by land edges, `_landmass`; a sea hop does not join) `COLONY_KM` (150 to 1,200 km) away, and takes the best land (`world.capacity`, the best way of life, x a keyed 1 to 1.3). It calls `settlements.found_at(row, year, species, people, why="colony")` (builder E; guarded with `getattr`) with `COLONY_PEOPLE` (4 in 100 of the port's people, 150 to 600); the new town joins the realm (loyalty 0.7), the voyage costs `COLONY_COST` (0.5) years of income (flow `colony`), and the annals record `colony_founded` (settlements: the colony and the port; figures `km`, `people`, `row`). Joining free towns over the sea (`colony` joins) goes on as before.

### Skill by practice

Characters and rulers grow in what they do: see `characters-design.md`. A ruler's rule skill (+0.05 a turn) and war skill (+0.08 a battle) raise ability and martial as they act by up to 0.25 (`realms.skilled`): unrest fades faster under a practised ruler, fewer coups, more might.

### Annals sentences

`realms.DESCRIBE` (`personal_union`, `colony_founded`) and `characters.DESCRIBE` (`heir_named`), registered by `chronicle.py`.

### The `sixth` realm-count drop

Realms ever per seed on `sixth` went from 89 / 41 / 24 (`../archive/ensemble-new-worlds.md`, code of `c593b28`) to 38 / 8 / 24 after the third tuning pass, and wars with them. Compared by running seeds 1 and 2 at `c593b28` and at `89f31af` side by side (a worktree of each, the committed `sixth.toml`), every 250 years, and seed 2 every 25 years from 2700:

- **`sixth` is a world of one empire.** On seed 2 a realm founded about 1950 holds 110 of the world's towns by 2725 and 170 by 3600 (all but a handful); at 3500 both versions have had 3 realms in all and 7 wars, and their tallies are nearly the same (the old one only tags some wars `hire`).
- **The histories part at about 2850 to 2900**, on chance: a different stance draw (the tuned colonialist rule made the empire colonialist in one, isolationist in the other) and from then on different successions.
- **What decides the count is whether the empire falls before 4000.** At `c593b28` its line became a dictatorship (strongest-takes-it succession, contested 30 in 100): two contested successions (3540, 3595) and a plague strike took unrest past 1, and in 3620 it collapsed into 37 successor realms, which then fought 56 wars: 41 realms and 63 wars. At `89f31af` the empire stayed an hereditary feudal line with unrest 0.4 to 0.7 and did not fall: 8 realms and 7 wars. Seed 1 is the same story at another scale: both versions have a collapse (fragments `fall` 56 against 25); the old one had a second great collapse in the last 250 years (35 to 89 realms between 3750 and 4000), the new one's came earlier and smaller (48 realms; my replay at the present colonialist weight).
- **The wars follow the realms**: almost all of the wars on `sixth` are among the fragments of a fallen empire.

So it is not a rule problem: nothing in the tuning (the `hire` and `plunder` motives, the colonialist's port, the grudges) changes how an empire falls; the count on a one-empire world is two-valued (a handful of realms, or some 40 more if the empire collapses before the end of the run) and turns on a few contested successions in the last centuries. It should be read with that in mind, over more seeds or with the year of the first great collapse; nothing was changed for it.

### The colonialist weight

Target: 4 to 8 realms that were ever colonialist per history on `fifth` and `seventh`. Replays from year 1800 to 4000 of fifth seeds 1 and 2 and seventh seeds 1 and 3, with all of the round-5 rules (institutions, unions, heirs, colonies, skill, and the other builders' work as it stood), at three weights of the colonialist base:

| base weight | fifth 1 | fifth 2 | seventh 1 | seventh 3 | mean |
|---|---|---|---|---|---|
| 0.15 | 0 | 3 | 2 | 4 | 2.3 |
| 0.3 | 0 | 2 | 4 | 8 | 3.5 |
| 0.6 (kept) | 0 | 3 | 6 | 6 | 3.8 |

Colonies founded at new sites (`colony_founded`) at 0.6: 0, 13, 1, 1; colonial joins 0, 9, 2, 17. The weight is not what limits the count: fifth seed 1 has no colonialist at any weight (no realm meets the need, ships and a port), and the counts move by chance more than by weight between 0.3 and 0.6. The two seventh histories are in the range at 0.6, fifth below it for want of qualifying realms. The weight stays at 0.6; lowering it would take seventh below the range without helping fifth.

Other counts on these replays (1800 to 4000): personal-union records (formed, then merged or parted) 12 to 55 a history, so some 6 to 27 unions; heirs named 800 to 1,800 a history (about one for each hereditary ruler, more where heirs die first).

## What is not built

- Ports across the water that are already owned are not contested by the colonialist stance; a colony is founded only on another landmass (no coastal settling along one's own shore).
- Prices, trade deficits, famine relief; wealth itself is still a score from `economy.py`, taxed but not changed by taxes (so a socialist realm's "lower wealth growth" is only its lower tax).
- Institutions as technologies are the economy's business (builder C); the tables read the contract ids at the capital, and an id the tree lacks is unknown.
- Only rulers marry (heirs do not yet marry into other houses); a union is of two realms only (a ruler of a union takes no third crown).
- No estates, parties, elections as events, or religious law; a democracy is a short term and a low coup rate, nothing more.
- The viewer does not yet show regime, stance or treasury (the data is in the realm lists and details).

## Measurements

`python -m histsim ensemble scenarios/poc.toml --seeds 2 --workers 2`, 4,000 years, with the constants as written here (the nomad rule was the only change after the run; see below).

| | seed 1 | seed 2 |
|---|---|---|
| realms ever / standing at 4000 | 115 / 45 | 276 / 105 |
| wars | 230 | 850 |
| standing realms by regime | tribal 14, feudal 17, dictatorship 4, merchant 6, oligarchy 1, republic 2, theocracy 1 | tribal 25, feudal 40, dictatorship 15, merchant 11, oligarchy 9, republic 2, commune 1, theocracy 2 |
| standing realms by stance | neutral 28, isolationist 10, city-state 4, expansionist 2, colonialist 1 | neutral 59, isolationist 25, city-state 16, expansionist 4, colonialist 1 |
| regime changes / stance changes | 126 / 104 | 357 / 327 |
| bankruptcies | 7 | 33 |
| share of standing realms with a treasury at or below zero | 0 | 0 |
| mean treasury (years of income) | 1.4 | 2.4 |
| coups by characters / defections / marriages | 3 / 12 / 41 | 22 / 36 / 144 |
| tributes and bribes / hirings of swords | 77 / 124 | 344 / 294 |
| successions by a claim through marriage | 12 | 84 |
| wars by new reasons: plunder / hire / raid / expansion | 10 / 8 / 0 / 17 | 37 / 34 / 0 / 140 |

Reading it:

- **Feudal and tribal are the commonest** (together 60 to 70 in 100 of standing realms); the rest appear as their technologies do. With the technology tree as it stood (stand-ins for writing, code of law, philosophy: papermaking and minting) republics and communes are rare: the republic needs three things at the capital and the commune printing (stand-in: steelmaking). They will become commoner when the real ids exist.
- **Wars did not collapse or explode** against the same worlds without politics (seed 1 without: 275 wars and 148 realms ever; 230 and 115 with it; histories differ in detail because every change moves chance).
- **Money bites without ruling**: about 6 to 12 realms in 100 go bankrupt once in their life; at the end none stood with an empty treasury, and the typical treasury is one to two and a half years of income. Plunder and hired swords are in most wars' accounts; "plunder" as a reason is about one war in 12.
- **Nomads**: none in the two ensemble histories (the capital's farming share is 1 almost everywhere); the herders' country rule was added after the run, and in a 700-year sample from year 2900 of seed 1 two nomadic realms stood and 16 wars carried the tag `raid`.
- **Unfinished tuning**: successions by a claim are frequent in seed 2 (84): marriages are many (144) and a contested succession in a kinned realm is taken by the claimant half the time. Lower `CLAIM` or `MARRY_PEACE` if marriages should be rarer.

## Round 6 (9 December): bankruptcies back, capitals at the towns' cost

Measured on 4,000-year runs, seeds 1 and 2, against the round-5 ensemble (same seeds).

- **Bankruptcies.** The round-5 fix-up caps left treasuries that never ran dry (0.3 to 1.7 a history). `RESERVE` (the treasury the works leave untouched) is 0.6 years of income (was 1.0), and the caps are looser: soldiers' keep at most `UPKEEP_PEACE` 0.65 / `UPKEEP_WAR` 0.85 of income (0.5 / 0.6), a battle at most `CAMPAIGN_MAX` 0.8 years (0.4), thrift from `THRIFT_AT` 0.25 years (0.5). `DEBT_NO_BANKING` was tried at 0.35 and 0.25: no change at all (no realm sat between the two limits), so it stays 0.5. The reserve was what mattered; the keep caps alone gave 0 to 12. A lower reserve with a peace cap of 0.75 gave up to 53, too many. Now: fourth 12 and 33 (was 0, 2), seventh 29 and 1 (1, 1), poc2 0 and 1 (0, 1): poc2's realms still almost never go broke.
- **Capital pull** (`capital_pull`): the people a capital gains now come from its realm's other towns (`CAPITAL_DRAW` 1, each keeping at least `CAPITAL_DRAW_MIN` 0.7 of its aim), and `CAPITAL_GAIN` is 1.2 (0.8). So the pull scales with the realm (its other towns' people) and, being zero-sum, adds no town people to the world: it steepens the rank-size rule and lowers the urban share together. Rank-size: fourth 0.91 / 0.77 (0.87 / 0.82), seventh 0.90 / 0.98 (0.76 / 0.74), poc2 1.02 / 1.02 (1.04 / 0.71). Urban share: poc2 0.11 / 0.15 (0.15 / 0.18), fourth 0.07 / 0.11, seventh 0.11 / 0.14. Primacy rose (poc2 seed 2 6.1, seventh seed 2 4.5, above the 1.5 to 4 range; the means stay within).
- **Realm lifetimes on fourth**: seed 1 718 years median with only 40 realms (0.06 ending within a century), seed 2 185 (0.30); seventh 300 / 185. Not tuned further: seed 1's few realms make its median noisy, and the other seeds are within range.

## Round 6 fix-up: bankruptcy for every people, young realms, the primacy bound

Measured on 4,000-year runs, seed 1 (seeds 1 and 2 where given). Single runs are chaotic: the same settings give fourth 2 or 29 bankruptcies with only the primacy bound changed, so read the counts as ranges.

- **Why bankruptcy was world-specific.** All 33 bankruptcies on fourth seed 2 were Forest folk realms (31 of its 122 realms); poc2 and tilted (no Forest realms) had none, and their treasuries never fell below 0.75 years of income. Forest folk farm little, so their taxes are low against their levies: their soldiers' keep sat at the peace cap (0.65) and left no surplus, while a human realm kept a third of its income and refilled its treasury between wars. Worlds with much forest (fourth, seventh) went broke; the rest did not.
- **The fix.** At war every court now keeps exactly `UPKEEP_WAR` 0.8 of the year's income under arms (`UPKEEP_WAR_MIN` 0.8 is a floor, before thrift; was a cap of 0.85, and a lean or rich realm kept less). With administration, a war turn runs about even before its battles, so long or lost wars empty any treasury. The peace cap `UPKEEP_PEACE` is 0.4 (0.65), which leaves the Forest folk a surplus in peace. A floor of 0.75 with thrift gave poc2, tilted and fifth 0 to 2; 0.85 gave seventh 91; 1.0 gave 41 to 271.
- **Young realms** (`realms._strain`): unrest + `YOUNG_STRAIN` 0.3 x exp(-age / `YOUNG_YEARS` 50) a turn. 0.06 changed nothing; 0.12 left fourth's median at 515.
- **Primacy bound** (`CAPITAL_PRIMACY`): the capital's pull may stop at this many times the realm's second town. It is in the code but off (0). At 3.5 to 4.5 it cut primacy to 1.7 to 2.8 but also cut the rank-size exponent by about 0.1 (seed 1 and 2 means: 0.89 with no bound, 0.80 with a bound of 6, 0.78 with 4.5). A small realm whose second place is a hamlet loses its capital's pull altogether. With the fixes above, primacy is already within 1.5 to 4 without it (poc2 2.5 / 2.0, fourth 2.6 / 4.3, seventh 1.5 / 3.5).
- **Final settings, seeds 1 / 2** (before: the round-6 ensemble). Bankruptcies: poc2 1 / 13 (0.7), fifth 7 / 3 (0.3), tilted 8 / 8 (0), fourth 14 / 19 (28), seventh 54 / 14 (21). Lifetime median: poc2 235 / 252 (341), fourth 560 / 238 (384), tilted 195 / 158 (357), seventh 245 / 172, fifth 85 / 235. Share ended within a century: 0.19 to 0.58, most 0.24 to 0.43 (0.20 to 0.24). Primacy 1.6 to 3.8, with fifth seed 1 at 5.0 (poc2 4.43). Rank-size 0.76 to 0.99.

