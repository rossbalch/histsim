# Progress report: M4, M5 and seafaring

5 December 2026. M1 to M3 are committed (`ae65882`). Everything below is **not committed**. Nothing was downloaded or installed.

## Where it stands

| Milestone | Done when | Result |
|---|---|---|
| Seafaring (added to M4) | sea travel is invented and spreads | Built, reviewed. With it switched off the history is unchanged |
| M4 kingdoms | realms rise and fall, and a ruined city explains why | Met on the main world. Weak on the second world, where only 1 of 10 realms fell |
| M5 depth and use | a game session can be prepared from one region's export | Built, reviewed, fixed. The reviewer, as game master: usable, but with much improvising. Export text was improved after that and not reviewed again |

130 tests pass, 1 skipped.

## Full 4,000-year runs, everything on (history seed 1, final code, both side by side)

| | `poc` | `second` |
|---|---|---|
| Time to run | 220 s | 37 s |
| People at year 4000 | 55 million | 32 million |
| Share farming or herding | 76 % | 52 % |
| Living languages | 322 | 160 |
| Towns ever / ruins at the end | 998 / 43 | 129 / 3 |
| Realms ever / standing at the end | 184 / 81 | 10 / 9 |
| Largest realm, share of all people at the end | 4 % | 12 % |
| Faiths ever founded | 124 | 11 |
| Best ships | ocean-going | boats |
| Voyages / first landings on empty shores | 371 / 31 | none |
| Replay from year 3600 gives the same history | yes | yes |

| Events (deaths) | `poc` | `second` |
|---|---|---|
| Earthquake | 357 (26,000) | 381 (9,200) |
| Flood | 160 (14,000) | 318 (13,000) |
| Eruption | 89 (17,000) | 63 (29,000) |
| Drought | 38 (29,000) | 36 (36,000) |
| Tsunami | 30 (2,600) | 32 (60) |
| Plague | 14 (1,150,000) | none |
| Wild surge | 14 (154,000) | none (magic off) |
| Curse winter | 12 (4,500) | none (magic off) |
| Sundering | 9 (180) | 4 (0) |

## Sea travel

It was not invented before: every people could cross 280 km from year 0, and nobody could go farther. Now there are four stages.

| Stage | Crossing | First on `poc` (seed 1) |
|---|---|---|
| Rafts | about 90 km | from the start |
| Boats | about 280 km | year 535, Humans; Forest folk on their own in 1050 |
| Sailing ships | about 900 km | year 2380, Humans |
| Ocean-going ships | about 2,500 km | year 2755, Humans |

Highland folk learned from others (boats 1575, sailing ships 3515, ocean ships 3840). The second world only ever reached boats.

## What is new in the viewer

Realm, faith and seafaring maps; sea lanes; ruins you can click to learn why they fell; realm, faith and chronicle panels; forcing unrest, war or a prophet; forcing earthquakes, tsunamis, floods and sinking or rising land; and a "Game session pack" download.

```powershell
.venv\Scripts\python.exe -m histsim serve scenarios\poc.toml
```

## The game session pack

A zip with a summary and hooks, gazetteer (with travel distances and days), realms, peoples and word lists, timeline, fresh names, rumours with a truth key, a map and the same facts as data. Samples are in `worlds\exports\`. From the command line (this runs the whole history first):

```powershell
.venv\Scripts\python.exe -m histsim region scenarios\second.toml --lat 7.8 --lon 49.36 --radius 400
```

## Choices made along the way

- The outside tools in the plan (Tephra2, GeoClaw, Lexurgy, Tracery) are not used; simple versions of our own instead.
- Seafaring, kingdoms and the four new disasters are off in any scenario that does not name them. `poc` and `second` name them all.
- Travel in the pack assumes 30 km a day by road and 80 km by sea.
- A war between realms that no route joins cannot be forced.

## Fine tuning: your choices

| # | What I saw | My suggestion |
|---|---|---|
| 1 | Towns fall mostly through war; plague and hunger seldom empty one | Let great plagues and long droughts empty towns |
| 2 | On `poc`, many realms but no great power (largest 4 % of people at the end; 6 to 21 % at most in earlier test seeds) | Make strong realms hold together better, so a few empires arise |
| 3 | The chronicle is crowded with rulers overthrown and thrones seized | Fewer successful risings against rulers |
| 4 | The four new disasters are mostly small, and sinking land mostly falls on empty country | Rarer but bigger, aimed more often at settled land |
| 5 | Ships come late, and the second world never gets past boats | Keep: it makes worlds differ |
| 6 | Still open from M3: faint borrowing through trade, repetitive names, population still rising | Names first; they fill the pack |
| 7 | Very long runs are heavy: three times the length of `second` took about 2.7 GB of memory | Fine for a proof of concept |

## Known limits

- The pack knows no named people besides rulers, nor town defences, factions or buildings, because the simulation has none. Hooks are thin in quiet regions.
- Word lists in a pack for a past year are today's words.
- On `second`, whose cells are large, a sundering usually takes only one cell.
- A world made here has still not been compared with the same world in Orogen's own browser page.
- No licence file yet; GPL-3.0 is the natural choice.

## Next

The plan's milestones (M0 to M5) are all built.
