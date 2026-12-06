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

Factors (1 = no change; regime and stance multiply): `war` (hazard of attacking), `join`, `subdue` (taking a free neighbour: willingly, by force), `reach` (x `HOLD_KM`), `sea_join` (joining over a sea route: the trade routes' `sea` flag), `span` (x `SPAN_TOWNS`: towns before strain), `levy`, `defence`, `coup` (chance a ruler is overthrown in unrest), `crisis` (chance a succession is contested), `fade` (unrest left after a turn), `dist` (how fast loyalty falls with distance), `rise` (towns' readiness to rise), `peace` (chance of peace after a campaign), `tax`, `collect` (how much of the tax is reached), `holy` (war over faith), `faith` (loyalty lost to another faith), `upkeep` (cost of soldiers).
Amounts (0 = none; added): `raid` (a war motive: plunder), `hire` (readiness to hire swords), `debt` (years of income that may be owed), `roam` (chance a turn the capital moves).

### Needs

`tech` (all of), `any` (a list of groups, one of each), `towns` (low, high) with `stay_towns` (a higher limit for staying), `faith` and `zeal` (a faith held and a ruler at least this zealous), `coast`, `land` (herders' country: the capital's farming share within a range, or grass on poor soil, with `stay_` limits), `wealth_or` (a wealth, or one of some regimes), `ruler` (a trait at least so much). The technologies are read at the **capital** with `economy.known[economy.tix[id]]`. A missing id is unknown, except that `TECH_FALLBACK` names an existing technology to stand in until the tree has the real one (writing and philosophy: papermaking; code of law, bureaucracy, banking and diplomacy: minting; printing: steelmaking; navigation: shipbuilding). When the new tree has the ids, the fallbacks fall silent by themselves.

### Regimes

| regime | title | rulers | needs | what it does (modifiers) |
|---|---|---|---|---|
| tribal (chiefdom) | chief | heir | at most 6 towns (stays to 8) | unrest fades faster (0.92), little span (0.7), strong levy 1.15, poor taxes (0.5 x 0.7), no debt |
| feudal | king | heir | nothing | loyalty falls faster with distance (1.4), but lords hold more towns (span 1.4); levy 1.1; taxes 0.7 x 0.65; towns rise more (1.25); debt 0.3 |
| oligarchy | high councillor | elected, term 30 | writing | unrest fades (0.94), coups 0.7, crises 0.8, war 0.9, debt 1.5, hires a little |
| merchant republic | doge | elected, term 20 | writing, banking or minting, seafaring or shipbuilding, at most 12 towns | war 0.6, levy 0.6, taxes 1.25 x 1.2, unrest fades (0.88), coups 0.5, peace 1.3, hires (0.8), debt 3.0 |
| republic | president | elected, term 12 | writing, code of law, philosophy | unrest fades (0.85), levy 0.8, war 0.8, coups 0.3, crises 0.4, rises 0.7, peace 1.2, debt 1.5 |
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
| colonialist | seafaring and shipbuilding, a coastal capital | joining over a sea route x4, reach 1.4, war 0.9; free towns reached by sea join as `colony` |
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
- **Debt**: a realm may owe its regime's `debt` years of income, a quarter of that without banking. Past that it is **bankrupt** (annals `bankruptcy`): most of the debt is repudiated, its levy is `BROKE_MIGHT` of what it was, unrest rises, and each war is ended in peace with chance `BROKE_PEACE` a turn (`how: broke`). It stops being bankrupt when its treasury is above zero.
- **Rich realms**: with `HIRE_AT` years of income in hand a realm at war may hire swords (chance `HIRE_BASE` + the regime's and stance's `hire`, a turn): they cost, and add `HIRE_MIGHT` to its might for the turn (annals `hired`, once per war and side). A losing realm with `BRIBE_AT` years in hand may buy peace (annals `tribute`, why `bribe`).
- **War reasons**: `plunder` (bankrupt or in debt), `hire` (a full treasury), `raid` (nomads), `expansion` (expansionist). Told as "to make good an empty treasury", "with hired swords bought from a full treasury", "to raid and plunder", "in a bid for wider lands".

## Marriages, coups, defections (`characters.py`)

- **Marriage**: after a peace between two realms (chance 25 in 100, `MARRY_PEACE`), or for neighbours whose rulers are friends or allies (`MARRY_FRIENDS` a turn). A `marriage` annal; both realms' `kin` list the other house; the rulers (if they are characters) get a kin bond (`kin` on their cards) and the deed "married into the house of X". Realms whose houses married within `MARRIAGE_YEARS` (30) have war hazard x `MARRIED_WAR` (0.3). For `CLAIM_YEARS` (120) the house may take the throne in a contested succession.
- **Coup**: a hero, lawgiver or revolutionary (ambition 7 or more, trait treacherous, restless or proud) in a realm in unrest (over `PLOT_AT`) or under a weak ruler may seize the throne: chance `COUP_CHAR` a turn x (0.5 + unrest above the line + 0.5 if weak) x ambition / 10, doubled if they are rival or nemesis of the ruler. The character becomes the ruler in their own name (their card: calling `ruler`, `was` the old calling, deed "seized the throne of X", epithet "the Usurper"); the realm may then become a dictatorship (`after_overthrow`).
- **Defection**: a hero (might 6 or more) of a town of low loyalty (under 0.7) in a realm at war or in unrest, who is treacherous, restless, proud, greedy or envious (or very ambitious), may take the town over to a neighbouring realm (a friend of the realm if there is one, else an enemy at war with it, else any neighbour). An annals `defection`; the hero's deed "took X over to Y", enmity with the old ruler and trust with the new.

## What is not built

- Founding colonies at new sites (the colonialist only claims free towns the routes reach, by sea); there is no town-founding in this layer.
- Prices, trade deficits, famine relief; wealth itself is still a score from `economy.py`, taxed but not changed by taxes (so a socialist realm's "lower wealth growth" is only its lower tax).
- Institutions as technologies are the economy's business: the tables use the ids `writing`, `mathematics`, `philosophy`, `code-of-law`, `bureaucracy`, `banking`, `printing` and `navigation` with stand-ins until those exist.
- Personal unions: a claimant takes a throne but the realms stay two. Heirs are not characters; only rulers marry.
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
