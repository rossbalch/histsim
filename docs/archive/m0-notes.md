# M0 notes, 4 December 2026

M0 is the world bundle, the scenario file and the viewer. Nothing is simulated yet.

## Result

| | poc | second |
|---|---|---|
| Seed, continents, moment | 12345, 30 %, 300 Myr | 799224, 38 %, 250 Myr |
| Simulation cells / land | 160,001 / 46,669 | 40,001 / 14,865 |
| Could feed, rain alone / all techniques | 2,973 / 3,851 million | 3,843 / 5,170 million |
| Export time (exporter's measurement) | 73 s | 39 s |
| `histsim check` | sound | sound |

The second world loads with no code change. 9 Python tests pass.

Both worlds were seen in the viewer before the review fixes; `poc` was looked at again afterwards (height layer).

## Not verified

- **Match with Orogen in the browser.** The exporter follows the Evolution page's code path, but the page itself failed in the Claude desktop browser pane with "a helper stopped", also on default settings. The cause was not found. To compare, serve the Orogen clone, open `evolution.html?seed=12345&cont=30&len=300&end=none&sim=20000` in an ordinary browser, add detail, and set it beside the viewer's height layer.
- Food capacity under the warmer, colder, wetter and drier cases has no Orogen figure to compare with.
- The volcano index is the exporter's own estimate, not Orogen's volcano list.

## Things M1 must allow for

- **Rainfall has extreme outliers**, up to about 37,000 mm a year on land in a finer test run. They occur with and without our rain band fix. Clamp them.
- **The rain band fix feeds a large polar river.** On the test world (640,000 detail cells), the biggest river south of 66 S carries 59,000 m3/s without the fix and 142,000 m3/s with it, ending inland near 74 S. The number of very wet polar land cells barely changes (18 and 19). Rivers on ice caps should be ignored for settlement and travel.
- **Adding a farming technique can lower capacity** in some cells. This is Orogen's own rule.
- **People are conserved only partly:** about 0.7 % of Orogen's capacity, on cells with no land neighbour, is dropped.
- **Small rivers can be absorbed** by a larger one that shares a cell (11 of the 200 largest in `poc`).

## Missing from the bundle, likely needed later

River ends told apart (sea, lake, inland sink), coast flags for sea travel, wild food separate from capacity, forest and glacier cover, deposit grades per cell, river navigability.

**Done since (7 December 2026, see `../reference/land-side.md`):** `river_end` (sea mouth, lake or inland), `coast`, `wild_food` and `fish_food` apart from capacity, `ice_share` (glacier cover), gems, building stone and ore-by-reach as `gem`, `stone` and `resource_reach`, and the host rock's age and burial (`rock_age_myr`, `cover_km`, `exhum_km`). Deposit grades per cell were already in `resource` (poor, moderate, rich). Still missing: forest cover as its own array (`resource` Wood is the forest's strength), river navigability (the simulator derives it: `NAV_Q` and `NAV_SLOPE` in `world.py`), deposit tonnage (Orogen holds grade only), exact rock ages. `poc`, `second` and `third` have none of the new arrays and run on proxies.

**Round 5 (8 December 2026, `../reference/land-side.md` "Planet options", `../reference/bundle-format.md`):** climate states (`temp_states`, `rain_states`, `state_dt`), a relative deposit size from Orogen's districts (`deposit_size`), the shelf depth beside each coast (`shelf_depth_m`), and the planet options water level, radius and axial tilt (manifest `planet`, `sea_level_m`; Orogen's finish changed for water and radius). `poc2`, `second2` and `third2` are `poc`, `second` and `third` re-exported with every array; `wet`, `tilted` and `large` use the options. Exact rock ages and tonnes are still not in Orogen.

## How it was built

The exporter was written by an Opus subagent and reviewed by a second one. The review found rivers cut inland, wind scaled twice, a misleading boundary label, rough-looking coasts, lost coastal capacity and weak input checks. All were fixed.
