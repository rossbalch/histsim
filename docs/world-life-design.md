# Climate, characters, peoples' own realms, war reasons and the ensemble

7 December 2026. Built overnight to answer the weaknesses list of the project report (sections 9 and 10 of `project-report.md`). Every part is a scenario switch and is neutral when off.

## A moving climate (`sim/climate.py`, `[climate]`)

The bundle holds one climate. Here it drifts, as a pure function of the year and the seed (no state, so replays and forks are equal by construction).

- Slow swings: three waves of about 1,100, 420 and 180 years, random phases (about +-1.6 degrees at the most at `amplitude` 1), and two waves for rain (700 and 260 years, up to 10 % and 6 %).
- Spells: each century may hold one (14 %), 30 to 90 years long, eased in and out: cold (-1.2 to -2.6 degrees, drier), warm (+0.8 to +1.6), dry or wet.
- Effect: a multiplier on what farming and gathering support that year (`Conditions.farm_factor`, `wild_factor`). Cold land (mean year under about 10 degrees) gains in warmth and loses in cold, hot land (over 24) the reverse and less, dry land (under about 900 mm of rain) follows the rain. Gathering feels half as much. Clipped to 0.5 to 1.4.
- Migrations, hunger, desertion and the fall of realms follow from the machinery already there. They are not yet written into the annals as caused by the climate.
- Not the real thing: the swings are synthetic, not exported from Orogen's climate states (that would need the exporter to write more than one state).

## Peoples' own realms (`found_size`, `found_farming`, `unity`, `span` in `[[species]]`)

Highland and Forest folk founded no realms because the founding rule (a town of 2,500 with 30 % farmers) was written for human farmers. Each species may now set the town size it needs (`found_size`, a share of 2,500), the farming share (`found_farming`), how fast unrest fades (`unity`), and how many towns a realm holds before it strains (`span`). In `poc`: Highland 0.25, 0.05, 0.25, 0.4 (clan holds, small and loyal); Forest 0.3, 0.0, 0.35, 0.5 (small long-lived courts). Defaults reproduce the old rules.

## War reasons (`realms._war_hazard`)

Wars gained motives from the economy: a *rich neighbour* (the target's capital is wealthier than the attacker's), *covets* a named good the target's place makes and the attacker's does not (`Economy.covets`), *better arms*, and from characters a *feud* between rulers (an ally pair makes war less likely). Reasons are written in the annals and the chronicle text (`for the wealth of X`, `to have its tin`, `in an old feud between their rulers`).

## Characters (`sim/characters.py`, `[characters]`, design in `characters-design.md`)

Stages 2 to 4 of the design, in a compact form.

- Birth: every 5 years each town of 150 or more has a small chance (`SPAWN` x sqrt(size / 500)) of bringing forth someone; circumstances weight the calling (large peaceful trading towns: scientists; towns at war: heroes; unrest: revolutionaries; wealth: makers and merchants; strong magic with affine peoples: mages; coasts: explorers; and so on). Rulers become characters once they have done something.
- Attributes (8, 1 to 10) lean to the calling; 3 or 4 traits from 16 lines, never two from a line, with attribute bars (no craven at might 9). A trait is listed only if code reads it (`TRAIT_FORCE`, `TRAIT_BOND`).
- Effects, limited to what is modelled: scientists and inventors keep their town in ferment and are credited with its discoveries; merchants and makers add wealth; heroes and mages add to realm might; revolutionaries raise unrest, lawgivers lower it; healers spare their town in bad years; prophets and explorers are only credited with deeds.
- Bonds come only from annals: war (rulers and heroes on opposite sides: enmity; in one army: trust), a town taken, peace, a rising. They fade unless a trait says otherwise and past thresholds read as ally, friend, rival, nemesis, with the events as the reason. Rulers in a feud fight sooner.
- Cards: `card(id)`, `cards(calling, rarity, species)`. Rarity from the weight of the deeds (diminishing for repeats). A person with no deed has no card.
- Not built: marriage and coups driven by bonds, mottoes in the character's language, calling effects for prophets and explorers, characters' own looks inherited from parents.

## The ensemble (`python -m histsim ensemble scenarios/poc.toml --seeds 6`)

Runs seeds 1 to N of a scenario in parallel processes and writes a table with the mean, spread and range of the main measures (people, places, concentration, realms, wars and what they were about, wealth, when technologies first came, how many places know them, characters). Judge a rule by the spread across seeds, not one run. Results are in `project-report.md`.

## The viewer

New in the viewer (`web/extras.js`, `server.py`): a wealth layer, a technology table, a climate strip with spells, and a gallery of character cards with portraits. Past years: recorded frames still hold no economy, treasury or character data (frames are made in `sim/engine.py`, left alone), so for a past year `server.past()` re-runs the history with `sim.fork(year)` (from the nearest keyframe, up to 250 years of replay) and keeps the last 3 in an LRU cache. The wealth layer, technology table, place economy, cards and a realm's treasury/income/debt then show that year's values. The first request for a new past year costs the replay; scrubbing among cached years is quick. Realm panel shows regime, stance, ruler's title and money; the layer 'Realms by regime' colours realms by regime; the 'regimes' strip (`/api/history/regimes`) stacks standing realms by regime over time from each realm's regime log (the `regime_changed` records).
