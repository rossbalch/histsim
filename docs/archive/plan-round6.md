# Round 6 plan: climate controls, test worlds, and the round 5 fixes

Written 8 December 2026; executed 8–9 December (results in project-report section 18 and `ensemble-round6.md`). Same pattern as round 5: contracts first, parallel builders on separate files, one integration, one measuring ensemble, at most one fix-up, then report.

## What is being built

**A. Climate controls** (new):
- **Temperature**, −1 (cold) to +1 (warm), drives Orogen's greenhouse forcing. Calibrated so that:
  - −1 is almost all ice and polar desert;
  - 0 is today's worlds;
  - +1 is a hot planet with little or no ice.
- **Rainfall**, −1 (dry) to +1 (wet), drives Orogen's precipitation scale. Calibrated so −1 is nearly all desert on land and +1 is very wet.
- **The two controls are separate.** Warm and dry together make the desert world; warm alone can stay green.
- **Random, on each control separately:** a symmetric Beta(1.5, 1.5) on −1 to +1, keyed by the world seed. It is most likely near the middle but flatter-topped than a normal bell curve, so the ends come up more often. The shape is a setting.
- **Where it lives:** one shared module turns the values (or `random`) into Orogen's settings. The exporter flags and scenario keys call it. A user interface is left for later, once the workflow is settled.

**B. Fixes left from round 5:**
1. Bankruptcies are too rare after the caps (0.3–1.7 per history). Loosen them to about 10–30.
2. Technology spreads too slowly on `fourth` and `seventh` (median about 2,000 years). Let small places adopt faster, and also report a towns-only measure.
3. The rank-size curve is slightly flat on `fourth` and `seventh`, and urban share is too high on `poc2`. Scale the capital pull by world and realm size.
4. Realms live long on `fourth`. Re-check after fix 1; tune only if it persists.
5. Double eruptions: with `[hazards]` on, turn off the old `events.py` eruptions and tsunamis, or merge them into hazards.
6. Check `second`/`second2` is small and has no Highland realms because of the world, not a rule.
7. The viewer check skipped in round 5: on one finished world, look at past years with the life panel, mottoes and regime labels.
8. Measure every world on the final code (the ensemble in phase 2).

Not in this plan: merging the Orogen branch `fix/sea-ice-dome-rain-band` into `main`. That is your call.

## Phase 0: contracts (coordinator, short)

- **Names:**
  - exporter flags `--temperature <-1..1|random>` and `--rainfall <-1..1|random>`, plus `--climate-shape <a>` (default 1.5);
  - scenario keys `[world.build] temperature`, `rainfall`, `climate_shape`;
  - bundle meta `climate: {temperature, rainfall, drawn: {temperature, rainfall} | null, greenhouse_wm2, precip_scale, shape}`.
- **Random draws:** keyed by world seed and control name, so the same seed always gives the same climate. A value given explicitly is never redrawn.
- **File ownership:**
  - G owns the exporter, Orogen climate config if its ranges must widen, `bundle.py`, the new world folders and scenarios, `docs/reference/land-side.md` and `docs/reference/bundle-format.md`.
  - H owns `politics.py`, `realms.py`, `economy.py`, `settlements.py`, `events.py`, `hazards.py`, `ensemble.py`, the economy, politics and benchmarks docs, and their tests.
  - The coordinator does the viewer check.
- **Extreme worlds and the simulator:**
  - G runs 300-year smoke runs of each new world.
  - A crash or a world with no people goes to the coordinator, who passes it to H. H owns the simulator files.
  - G does not patch the simulator.
- **Every brief says:** close what you start (servers, runs, tabs), and list anything still running in the report.

## Phase 1: two builders in parallel, plus the viewer check

**Builder G: climate controls and test worlds**
1. The shared module, with the Beta draw.
2. Calibration. Sweep each control at −1, −0.5, 0, 0.5 and 1 on a small export (10k cells), measuring land shares of ice, polar desert, hot desert, forest and tundra. Fit the mapping so the ends meet their descriptions. If Orogen's ranges (greenhouse ±30 W/m², rain 0.5–1.5×) fall short, widen them in Orogen's config, keeping the defaults byte-equal.
3. Exporter flags, scenario keys and bundle meta. Old bundles load as before, and 0/0 exports are byte-identical to today's.
4. `exporter/test-climate.mjs`:
   - defaults are byte-equal;
   - colder gives more ice, warmer less;
   - drier gives more desert, wetter less;
   - `random` is repeatable for one seed, and its draws over many seeds follow the Beta shape (more extremes than a normal curve with the same spread).
5. Test worlds (new seeds, Earth defaults otherwise), each with a scenario copied from `fifth.toml` with every system on:

   | World | Temperature | Rainfall | Expected |
   |---|---|---|---|
   | `frost` | −0.85 | 0 | almost all ice; a few habitable coasts |
   | `boreal` | −0.4 | +0.3 | cold and wet: taiga and tundra |
   | `hothouse` | +0.8 | +0.6 | hot and green: jungle and swamp |
   | `dune` | +0.8 | −0.85 | nearly all desert |
   | `randomA`, `randomB` | random | random | two draws, recorded in the bundle |

6. Run a `Bundle.check()` and a 300-year smoke run on each world. Report land shares, each world's people at 300 years, run times, and any problems for H.

**Builder H: round 5 fixes 1–6**
- Use short runs and keyframe replays only.
- Handle any extreme-world problems G reports, passed on by the coordinator. These are expected to be guards for worlds with no habitable land, or a species with no homeland.
- Report the before and after numbers from short runs.

**Coordinator: viewer check (fix 7)**
- Start the viewer on one finished world (e.g. `poc2` to year 2500) in the in-app browser.
- Check past years with the life panel, mottoes, regime labels, wealth layer and hazards rings.
- Fix small UI faults directly, since `web/*` and `server.py` belong to no builder this round.
- Stop the server and close the tabs afterwards.

## Phase 2: integration and measurement (coordinator)

1. Full test suite once.
2. One ensemble on all 16 worlds × 3 seeds (48 histories) in three to four parallel streams, scored against the benchmarks: the 10 round-5 worlds plus the 6 climate worlds. The extreme worlds are expected to score poorly on urban share and realm counts. They are reported, not tuned toward Earth's history.
3. A climate summary for each new world: land shares, people, realms, how the history differs.

## Phase 3: one fix-up (only if needed)

There is one brief with everything found. At most one confirming ensemble runs on the affected worlds, then the final full suite.

## Phase 4: close

- Update the project report (section 18), the journal, `../reference/land-side.md` (how to use the controls) and the ensemble results file.
- Check for processes still running and stop this project's.
- Give you one summary, then ask about committing.

## Estimate

About 5 to 7 hours of wall time:
- phase 1: about 2 hours, or longer if Orogen's ranges must widen;
- phase 2: about 3 hours, mostly compute.

Two full test runs and one large ensemble.
