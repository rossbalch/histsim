# Climate, characters, peoples' own realms, war reasons and the ensemble

7 December 2026. Built overnight to answer the weaknesses list of the project report (sections 9 and 10 of `../archive/project-report.md`). Every part is a scenario switch and is neutral when off.

## A moving climate (`sim/climate.py`, `[climate]`)

The bundle holds one climate. Here it drifts, as a pure function of the year and the seed (no state, so replays and forks are equal by construction).

- Slow swings: three waves of about 1,100, 420 and 180 years, random phases (about +-1.6 degrees at the most at `amplitude` 1), and two waves for rain (700 and 260 years, up to 10 % and 6 %).
- Spells: each century may hold one (14 %), 30 to 90 years long, eased in and out: cold (-1.2 to -2.6 degrees, drier), warm (+0.8 to +1.6), dry or wet.
- Effect: a multiplier on what farming and gathering support that year (`Conditions.farm_factor`, `wild_factor`). Cold land (mean year under about 10 degrees) gains in warmth and loses in cold, hot land (over 24) the reverse and less, dry land (under about 900 mm of rain) follows the rain. Gathering feels half as much. Clipped to 0.5 to 1.4.
- Migrations, hunger, desertion and the fall of realms follow from the machinery already there. They are not yet written into the annals as caused by the climate.
- Anchoring (`anchor = true`; always on when the bundle exports climate states): the anomaly at year 0 is subtracted from every year's, so a history starts in the bundle's own climate. Without it the random phases start the world up to about 2 degrees away from the bundle, and the glaciers (`[landchange]`) jump in their first steps. It is off by default because the pinned histories (`poc`, `fifth`, `docs/archive/baseline-digests-round5.json`) were made without it; new scenarios should set it.
- Exported climate states (bundle `temp_states`, `rain_states` (K, L) and `state_dt` (K,), written by the exporter, contract in `../archive/contracts-round5.md`): the year's global anomaly picks the two states that bracket it, and each row's temperature and rain are blended linearly between them, relative to the blend at anomaly 0. Past the coldest or warmest state, that state is shifted by the rest. A cold age therefore has the cold state's geography (high latitudes and mountains cool most, the rain belts move) instead of one uniform shift. The synthetic rain swing is added on top. `Climate.local(dt)` gives the per-row change for any anomaly; the glaciers read it too. Without states, the uniform shift applies as before.
- The swings themselves stay synthetic. The states give their geography, not their timing.
- The sea level follows the climate's slow anomaly (`[hazards] sea`, see `hazards-design.md`).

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

Runs seeds 1 to N of a scenario in parallel processes and writes a table with the mean, spread and range of the main measures (people, places, concentration, realms, wars and what they were about, wealth, when technologies first came, how many places know them, characters). Judge a rule by the spread across seeds, not one run. Results are in `../archive/project-report.md`.

## The viewer

New in the viewer (`web/extras.js`, `server.py`): a wealth layer, a technology table, a climate strip with spells, and a gallery of character cards with portraits.

### Recorded frames carry the economy (`sim/frames.py`)

Each snapshot frame (every `snapshot_every` years) now holds compact data next to the people, realms and routes, so a past year is read, not replayed. Keys are optional: a frame made by an older run lacks them and the viewer falls back to `sim.fork(year)` for that year (`server.past()`, from the nearest keyframe, up to 250 years of replay, last 3 forks cached).

| key | holds | encoding |
|---|---|---|
| `econ` | wealth per living place (in the order of `places.id`), technologies known | `wealth` uint8 (0..255); `know` uint8 `[places, ceil(T/8)]` bitset (bit i, big-endian packbits); `know_n` uint8 count per place; `tech_places` uint16 `[T]`; `ways` (how each was first learned) and `lost`; `hinterland` zlib bytes of a uint16 per land row (position in the living list, 65535 none) that paints the wealth layer |
| `polit` | per standing realm, in the order of `realms.realms` | `id` int32, `regime` and `stance` uint8 indices into `politics.REGIMES`/`STANCES`, `treasury` float16 (years of income, NaN with no income), `flags` bit 0 bankrupt |
| `chars` | every card at that year | `id` int32, `rarity` uint8 (0 common upward), `alive` uint8, `score` float16; `summary` (as `Characters.summary`); `deeds` the latest 12 of the last 50 years |
| `clim` | the year's anomaly | float32 `[2]`: degrees, share of rain |

Size: on the `poc` world a frame is about 2 MB (the people arrays); over a 4,000-year run (81 frames, 162 MB) the new keys add 1.1 MB, 0.7 % in all: 2 KB per frame early, 45 KB (2.2 %) in the last frames, when about 1,500 places and 11,000 cards exist. Frames are held uncompressed in memory, so nothing is compressed on store; only the hinterland map is zlib bytes. Recording reads state and draws no random number, so frames of one seed are identical (a replay reproduces them) and `digest()` is unchanged; `tests/test_frames.py` checks both.

What the viewer reads where:

- Wealth layer (`/api/history/wealth`): the frame's wealth and hinterland for a past year; the live simulation for the present. Within 1/255 of the forked values.
- Technology table (`/api/history/economy`): `tech_places`, `ways`, `lost` from the frame; first learners from the live record cut at the year. Clicking a row lists the places that know it (`/api/history/tech_places?tech=ID&year=`) from the bitset, richest first.
- Regime layer and strip: regime indices from `polit` (older frames: from the realm list); the strip reads the realms' regime logs, which are exact.
- Climate strip: the year's numbers from `clim`; the course is a pure function of the year.
- Card gallery: the cards, rarity, score and totals of the year from `chars`; each card shows only the deeds and death that fell by then, and no bonds (they are the present's). One card's details (`/card`), a realm's money, income and flows (`/realm`) and a place's arms and goods (`/place_economy`) are not in a frame and still re-run the history to that year.
- Scrubbing the timeline therefore repaints the wealth and regime layers, the regime and climate strips, the technology table and the gallery without a replay.

Limits: only snapshot years have frames (a year between them reads the frame at or below it); a card's score is as recorded, so a rarity can change between frames; the hinterland of a place is that of the recorded year, not of the present.

Realm panel shows regime, stance, ruler's title and money; the layer 'Realms by regime' colours realms by regime; the 'regimes' strip (`/api/history/regimes`) stacks standing realms by regime over time from each realm's regime log (the `regime_changed` records).
