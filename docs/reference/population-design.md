# Population: plague, famine, shortages, climate migrations, sparse peoples' holds, colonies

Round 5, builder E. Code: `histsim/sim/disease.py` (a Part, `[disease] enabled`), `histsim/sim/settlements.py`
(holds and `found_at`). Tests: `tests/test_population.py`.

## Switches

`[disease]` is a free table; `disease.py` checks its keys (unknown keys are a `ScenarioError`):

| Key | Default | Meaning |
|---|---|---|
| `enabled` | false | the part exists at all; off, nothing changes (digests in `baseline-digests-round5.json`) |
| `plague` | 1.0 | multiplier on the outbreak hazard (0: no new plagues) |
| `famine` | 1.0 | famines are watched and told (0: not) |
| `shortage` | 1.0 | multiplier on shortage deaths (0: no shortages) |
| `migration` | 1.0 | multiplier on the share that flees failing land in a spell (0: none) |

Switches (`true`/`false`) are read as 1 and 0.

## 1. Plague (`apply`, each year, before the peoples step)

- **Outbreak.** For each living place of at least `PLAGUE_MIN` (1,500) people, the yearly hazard is

  `PLAGUE_RATE × rate × size / PLAGUE_REF × (1 + PLAGUE_TRADE × route flow) × (1 + PLAGUE_SEA × sea routes) × (1 + PLAGUE_NEW × new contact) × (1 − immunity)`.

  New contact is a route to a place of another people whose two species first traded within `NEW_YEARS`. The draw is keyed by year and place.
- **Might.** Each sickness gets a might of `u ** MIGHT_POWER`, so most are mild. Lethality runs from 1% to 30% and the yearly spread chance per route from 0.08 to 0.8.
- **Spread.** Each year, every place struck within `INFECT_YEARS` passes it along each of its trade routes. The chance is `spread × flow ** 0.5`, times 1.3 by sea, times `(1 − immunity / 2)`, and halved for each end that knows `quarantine`. One hop a year, so a plague travels town to town over years. Each strain strikes a place at most once.
- **Deaths.** These go into `conditions.death` on the place's row and, at `COUNTRY` (0.5) as much, on its land neighbours:

  `lethality × crowding × (1 − immunity) × Π(1 − cut)`.

  Crowding is `(size / 5,000) ** 0.25`, kept within 0.4 to 2. The cuts are `sanitation` 0.25, `medicine` 0.15, `public-health` 0.25 and `germ-theory` 0.35, read through `economy.knows`. The realms' `_gather` then strikes the towns, as for any death in the conditions.
- **Immunity.** Survivors get `IMMUNE` (0.7), fading by 1/e over 80 years.
- **Record.** When no place has been struck for `INFECT_YEARS` (or after `MAX_YEARS`), and at least 100 died, one `plague` record is written. Figures: `dead`, `name`, `began`, `years`, `places`, `origin`, `great`, `might`, `farthest_km`. A plague is great when it reaches at least 8 places and kills at least 20,000.

The older event plague in `events.py` still exists. The two are independent.

## 2. Famine (`step`)

The deaths `peoples.py` counts as starvation (`last_starved`) are summed over each town's hinterland (`trade.territory`). Their causes are the climate, droughts and cursed winters, war's ravaged fields, and the conditions generally.

A year with at least 30 such deaths and at least 0.4% of the hinterland's people is a famine year. A run of famine years is an episode. When episodes end, those ending in the same year together make one `famine` record if at least 300 died.

Figures: `dead`, `fled` (the fall in people beyond the dead), `began`, `years`, `places`, and `cause`. The cause is the one with the most dead:
- `war`: ravaged rows in `realms.pending`;
- `routes cut`: a shortage under way;
- `cold` or `drought`: from the climate anomaly;
- `dearth` otherwise.

Flight itself is `peoples.py`'s `FAMINE_FLIGHT`.

## 3. Shortage (`step`, at each economy update)

A town of at least 1,500 can run short of a staple. Grain is the `Crops/Food/*grain` goods; fuel is `industry.FUELS`. It runs short when all of these hold:
- it makes little of the staple itself (`economy.sup` under 0.2);
- at the last update its trade partners' best supply was at least 0.4;
- now its partners offer under 0.2: the routes failed through war, a blockade or a partner gone.

For `SHORT_YEARS` (3) a share of its row then dies each year: 2% for grain, and 0.6% for fuel where the mean year is under 8 °C. Then a `shortage` record is written with `good` (the good the partner used to sell), `staple`, `dead`, `lost` and `cause` (`war` or `routes cut`).

## 4. Climate migrations (`step`, every 5 years)

A spell runs while the climate anomaly is at most −0.7 °C (cold) or the rain is at most −10% (dry).

During a spell, rows whose farm factor is under `MIG_AT` (0.92) send `min(1.2 × (0.92 − factor), 0.3)` of each people every 5 years. They go to the best land within 5 rings: the highest farm factor among rows with room for that people and habitat. The land must be at least 0.06 better.

They fill at most 80% of the room there. Farmers keep their share, and newly settled rows take the community of their biggest sender. People are moved, never made or lost.

This is many times the usual drift, and it is visible as one movement. At the spell's end, each people that moved at least 500 gets a `migration` record:
- `from`: the row that sent most;
- `to`: where that row sent them;
- `people`, `species`, `spell`, `began`, `years`, `km`;
- `from_place` and `to_place`: the nearest places within 400 km.

## 5. Founding for sparse peoples (settlements.py, opt-in)

Highland folk on dry worlds and Forest folk never reached `FOUND_MIN` (300). On `sixth` at year 2000 their best rows aimed at 218 and 17. Two species keys fix this, both added to `scenario.SPECIES_NUMBERS`:

- **`hold`** (default 0). Where this people is the most numerous, a row's local size is at least `hold × its own density round the row × REACH_KM2`. This is a clan hall or a grove gathering a share of the people within reach; the best such rows found first, under the usual spacing.
- **`town_min`** (default 1, at least 0.05). This scales `FOUND_MIN`, the resettling threshold and `ABANDON` for rows and places of that people.

With the defaults, `Settlements.sparse` is false and every rule is the same expression as before.

Settings: Highland `hold = 0.1, town_min = 0.5`, Forest `hold = 0.15, town_min = 0.4`. They are set in `fourth`, `sixth` and `seventh`.

They are not set in `poc`, `second` and `third`, which pinned tests use. They are also not set in `fifth`: `baseline-digests-round5.json` checks `fifth` with the scenario file as it is, so opting in there would move that digest. The coordinator may add the two lines to `fifth.toml` once the digests are re-pinned.

## 6. `Settlements.found_at(row, year, species, people, why="colony") -> int | None`

It returns None for:
- a row out of range (the sea);
- favour 0 (ice, drowned);
- a living place on the row or next to it;
- `people <= 0`;
- `MOST_LIVING` reached;
- a species without habitat there.

Otherwise up to `people` of the species are moved with `peoples.move_party` from the nearest living place of that people, at most half the people there. The community of the source is given to an unpeopled row.

The place is settled, or a ruin there is resettled, at that size. Its fortune starts at `log(size / local size)`, at most `COLONY_FORTUNE` (5), so its aim is its size and it fades as fortune does: a colony lives if its country fills.

`why` is kept in `settlements.why` (saved in state).

## Round 6: hearths on a coarse mesh

A hearth's chance was per cell, so a coarse mesh had fewer chances per km2: `second`/`second2` (40,000 cells, land cells of 12,500 km2, against about 4,200 on the 120,000-cell worlds) farmed about 1,500 years late (no hearth by year 1,500 on seeds 1 to 3; fourth's first at 895), and so had about 97 places and 8 realms at 4,000. The hazard is now x `hearth_area` = max(1, mean land cell km2 / `HEARTH_CELL_KM2` 4,300): 2.9 on second, 1.65 on large, exactly 1 on every other world (their histories are unchanged by this). second2 at 4,000 years, seeds 1 to 3: places 303 / 294 / 171 (113 / 149 / 29), realms 22 / 18 / 10 (7 / 13 / 3), people 64 / 61 / 30 million (32 / 32 / 14). It has no Highland realms because its scenario has only one species (people), not because of a rule.

## Round 6 fix-up: hearths on dry and frozen worlds

The extreme climate worlds had millions of people and no towns: frost about 2 million, 0 to 1 places; randomB (72 % desert) 3.6 million, 4 places; dune 29 places. Towns need farming: a forager band tops out near 0.3 people per km2, so a town's target (urban share x catchment) is 10 to 15, far under `FOUND_MIN` 300. None of the three had a farming hearth by year 2,000. That was a rule gap, not the world. The hearth chance is per ready cell, so a world with only a few good valleys gets almost no chance at all, however many people it has. The summed hearth land (`hearth_land` x `hearth_area`) is 528 on dune, 742 on randomB and 60 on frost; every normal world has 4,789 or more (second, at an area factor of 2.9), and wet has 5,276. Those valleys are also thinly peopled: about 5 to 9 % of randomB's people live on good land (mean crowd squared 0.045), against about 60 % on fourth.

The hazard is now x `hearth_scarce` = min(`HEARTH_LAND_MAX` 100, (`HEARTH_LAND_REF` 4,000 / summed land) ** `HEARTH_LAND_POWER` 2) when the summed land is under 4,000, and exactly 1 otherwise. That covers all ten normal worlds, so their histories do not change. A linear factor (at most 10) gave dune 117 / 96 places but randomB only 20 / 3 places and no realms. At 4,000 years, seeds 1 / 2, with the squared factor:

| world | places | realms ever | people (M) | before (places, realms) |
|---|---|---|---|---|
| dune | 126 / 129 | 4 / 14 | 10.7 / 10.0 | 29, 1.7 |
| randomB | 27 / 20 | 1 / 0 | 4.5 / 4.7 | 4, 0 |
| frost | 10 / 12 | 2 / 3 | 2.5 / 2.9 | 0 to 1, 0 |

randomB now founds towns but hardly any realms: its towns are few and small. First hearths: dune 515 / 390, randomB 630 / 1,970, frost 725 / 440 (fourth 895). Frost (factor at its cap, 100) now farms, but its cold keeps it to 10 to 12 small places: that is the world, not a rule.

## Determinism and saving

All chance is `rng.uniform`, keyed by system, year and place (plague strains by id and source place). `state()` holds:
- the strains (struck places and years, dead);
- immunity per place;
- first contacts;
- famine episodes;
- what each town got at the last update;
- shortages under way;
- the spell's movement arrays.

`digest()` folds all of it in. A fork replays equal (tested).

## Limits

- Plague, famine and shortage need places and routes. On `fifth`, no place stands before about year 1000, so a 1,000-year run has only migrations.
- The dead of a plague are counted from the people at the start of the year.
- Famine `fled` is an estimate: the fall in the hinterland's people beyond the dead.
- The `migration` "to" is where the top sending row went, not a centroid. Several separate movements in one spell are told as one per people.
- The event plague (events.py) and this one can both run. Scenarios that want only this one can set `[events.rate] plague = 0`.
