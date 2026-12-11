# Progress report: M1, M2 and M3

5 December 2026. Nothing is committed since M0 (`ba643c8`). Nothing new was downloaded or installed overnight.

## Where it stands

| Milestone | Done when | Result |
|---|---|---|
| M1 peoples and tongues | farming spreads, languages split into families | Built, reviewed, fixed |
| M2 first drama | a forced eruption branches the history, earlier years identical | Passed on both worlds: all 60 earlier snapshots identical (full runs made before the M3 changes; the tests still check it) |
| M3 connected world | a plague travels the trade routes, borrowed words follow | Passed on `poc`; on `second` only by forcing a plague, and without the word borrowing |

80 tests pass. Each milestone had an independent review that found real defects; the serious ones are fixed.

## Full 4,000-year runs (history seed 1, after all fixes)

| | `poc` | `second` |
|---|---|---|
| Time to run (the two side by side) | 246 s | 39 s |
| People at year 4000 | 53 million | 32 million |
| Share farming or herding | 78 % | 52 % |
| Living languages | 226 | 196 |
| Settlements / trade routes | 887 / 2,225 | 128 / 305 |
| Events logged | 170 | 102 |
| of which | 89 eruptions, 38 droughts, 17 plagues, 14 wild surges, 12 curse winters | 64 eruptions, 38 droughts (magic off, no plague) |
| Worst by deaths | a plague, 215,000 | an eruption, 21,000 |

Replaying from a saved year gave exactly the same history on both.

## The M3 test on `poc`

A vast plague forced in year 3500 made 126 jumps between settlements, every one along a route standing that year. It reached 127 places, killed 1.7 million and ended after six years. The species that could not catch it was spared. At 9 stops it crossed into another language; 7 of those language pairs had also borrowed words through trade, against 9 of 2,000 random pairs.

Random pairs are mostly far apart, so that flatters the result. The M3 reviewer used a fairer control on the run before the last fixes: among neighbouring languages, words alike through a trade loan made up 7.3 % for trading pairs and 0.8 % for non-trading ones. The effect is real but small: trade accounts for about 2 % of all loans.

## What you can do in the viewer now

Play, pause and look back; see people, species, languages, farming, magic and strain; see settlements and trade routes; force an eruption, curse winter, wild surge, drought or plague; branch from a past year, compare branches, go back; read places and compare languages.

```powershell
.venv\Scripts\python.exe -m histsim serve scenarios\poc.toml
```

## Choices made for you overnight

All can be changed.

- Our own sound table and family tree check instead of PanPhon and LingPy (neither installed). The check recovers 23 % of exact family splits on `poc`, and agrees with the true tree on 79 % of three-language groupings against 34 % by chance. It uses the simulator's own knowledge of which words share a root, so it measures how tree-like the history is, not what could be worked out from the words alone.
- New scenario switch `[trade] enabled`; drought and plague rates 1.0.
- A sharp harvest failure kills people even where the land is not full.
- At most 6 branches; a history runs to at most 3 times its length; a saved state every 250 years.
- "Anywhere likely" prefers places where people live.

## Fine tuning: your choices

| # | What I saw | Options | My suggestion |
|---|---|---|---|
| 1 | Events leave regional scars that heal in about 50 to 150 years; the world's population barely notices except in a great plague | Keep as is; harsher events; rarer but far bigger ones | Rarer but bigger: more story per event |
| 2 | No settlement was ever abandoned, even after a plague (M3 review, run before the last fixes; the settlement rules are unchanged) | Leave; raise the abandonment threshold; add soil exhaustion; leave the fall of cities to M4 wars | Soil exhaustion now, wars in M4 |
| 3 | `second` farms slowly: 128 settlements, no plague by chance in 4,000 years | Leave worlds different; faster farming there; higher plague rate | Leave it: it is a useful contrast |
| 4 | Borrowing through trade is faint beside borrowing between neighbours | Keep; raise the trade borrowing rate (two to four times) | Raise it |
| 5 | Population is far below what the land could feed after 4,000 years, and still rising | Keep; faster growth and farming; longer runs | Keep until M4 shows what kingdoms need |
| 6 | Language count is still rising at the end; some names are repetitive or awkward; pronouns change more than in real languages | Tune splitting and merging; tune sound habits; leave | Tune names first, they are what you read |
| 7 | A `poc` run takes about 4 minutes; each branch holds about 125 MB of snapshots; branching late in a run replays up to 249 years (about 20 s) | Fine as is; denser saved states (more memory); optimise the language step | Fine for a proof of concept |

## Known limits

- Plague resistance is shared by all diseases in a place.
- Only a few trade routes cross the sea; there is no long-distance shipping.
- Ash is a simple plume, and never enriches the soil.
- A world made here has not been compared with the same world in Orogen's own browser page (that page failed in the built-in browser).
- The rain-band fix in Orogen changed a polar river on the test world, and some cells have impossible rainfall with or without it (`m0-notes.md`).
- No licence file yet. The exporter imports World Orogen (GPL-3.0), so GPL-3.0 is the natural choice.

## Next

M4 in the plan is kingdoms.
