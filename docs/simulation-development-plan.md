# Simulation development plan

**Status, 16 December 2026 evening.** The user said to build now, starting with step 0, and to bring the research mechanisms in
later. Done and tested: step 0 (cause-chain functions on the annals, `core/examples/measure.rs`, the `[mechanisms]` section with
a realism setting, `docs/reports/engine-baseline-vs-targets.md`), P1 (early delving, food under the mountains), P2 (herder
confederacies after Barfield, hubs for woodland peoples) and P3 (territory claims, as a reading of each year, with no saved
state), and the realism selector in the history wizard. The research steps 1 to 9 below are **not started**; the baseline report
shows succession (1 to 5% of reigns end in deposition, against 8 to 57%) as the largest gap. The realism modes: *realistic*
keeps today's engine and is the default for any scenario that says nothing; *enhanced* (the wizard's default for new worlds)
turns on early delving, confederacies and claims; *fantastical* adds food under the mountains and longer-lived confederacies.
Confederacy turnover is set by the mode (mean life 73 years gated by a settled neighbour in enhanced, after Barfield's 51 to
95; 150 years with no gate in fantastical). Unresolved: whether realistic mode should also get the Barfield confederacies
(they are the research-backed part), and the churn of founding and falling confederacies (about 20 founded, one standing, in
enhanced).

Written 16 December 2026, after the research phase closed (dossier v5, `decisions-and-targets.md` v5 and the QC fix log of
16 December, all in the git-ignored `docs/research/histsim-dossier/`). **A proposal: no engine code has been changed.** It waits
for the user's go-ahead. Event causes ("no reason known") and click-an-event-to-chronicle stay deferred, as decided.

Tags follow the research sheet: **[M]** measured, read first-hand (confidence High or Medium in the sheet); **[DA]** design
guess, which stays tagged in code comments and is never a pass threshold. Only [M] targets with confidence Medium or better
are used as acceptance tests. Low-confidence figures are shown as diagnostics.

## Where the engine stands (read from the code)

- Annal records already carry `causes`, `events` and `why` (`core/src/annals.rs`). A cause-chain readout needs no new saved
  state, so no `STATE_VERSION` bump.
- Realms have regimes with a succession mode (`heir`, `elected`, `strongest`, `chosen`; `politics.rs`), named heirs from
  characters, unrest, risings, splits, wars with a motive, coups, and a `renewed` clock behind decline.
- Switchable parts are scenario sections with `enabled` (`scenario.rs`, unknown keys refused). The shared symbol and style
  work added keys there in `59572aa`; new switches go in a fresh section, so no clash.
- **The stats baseline cannot judge any of this.** `tools/golden/rust_stats.json` holds people, farming share, towns, realms,
  languages and event counts every 250 years. It has no realm lifetimes, war counts or sizes, reign outcomes, or instability
  per decade. The old Python ensemble scorer (`docs/reference/benchmarks.md`) is archived. So the harness comes first.

## Rules for every mechanism (from the research sheet, plus the project rules)

1. Additive and switchable: one key in a new `[mechanisms]` scenario section, default `false`, its own keyed RNG stream
   (`Stream::new(seed, "mech.<name>", ...)`), so with it off no draw moves and today's digests and golden stats hold.
2. Each mechanism states a **fit target** (what tunes it) and a **held-out test** (a different statistic or era). A target used
   to fit cannot also be the acceptance test.
3. Each has an **ablation**: the switch off, plus where the mechanism has a driver (for example pressure) a switch that removes
   only that driver, to show the effect comes from it.
4. Every new stateful field is placed in `snap_struct!`/`snap_part!` and `STATE_VERSION` is bumped. `state_roundtrip` must pass.
   A mechanism that adds no state needs no bump.
5. Constants carry a comment with source, tag ([M] or [DA]) and the confidence. [DA] numbers are named constants in one block per
   mechanism, never inline targets.
6. After a deliberate change: `cargo test --release`, `tools/rust_stats.py compare`; re-record the baseline only when a
   mechanism is switched on in the stats worlds, and say so in the journal.

## Step 0: harness and cause-chain readout (read-only)

Changes no history. The golden stats stay valid.

- `core/src/measure.rs` plus `core/examples/measure.rs`: run a world in process and write a JSON of statistics per run, from
  the annals and from the realms read each year (no new engine state). Measures, each tagged with the population it applies to:
  realm founding-to-end lifetime and the mature-size duration D (80% and 50% crossings of a realm's peak, from a per-year
  people series kept by the example, not the engine); reign tenure, age at accession, share deposed, share succeeded by a son,
  by regime and succession mode; instability events per decade by phase; wars: starts per year, inter-arrival dispersion,
  durations, tolls above a threshold with the tail index estimated; share of wars ending short of conquest; plague mortality
  per stricken town against town size; cause-chain depth and root kinds.
- `Annals` gets `ancestry(id)`, `descendants(id)` and a depth function (pure, over `causes`), with a test. Readout figures: share
  of records with a cause, depth distribution, longest chains, kind of root. Target from the sheet: any event traces to a root
  in three hops or fewer (a diagnostic, not a threshold). The per-realm political stress Ψ is computed in the example as a
  **readout only**, never a driver (sheet: exponents 1, 1, 1; do not square the elite share).
- Extend `tools/rust_stats.py` to merge the measure output across the 48 runs, so a changed mechanism is compared with an
  unchanged baseline in seed-spread units.
- The first deliverable is a **baseline report** (`docs/reports/engine-baseline-vs-targets.md`): where the engine stands today
  against every [M] target above. That report may reorder the steps below.
- `[mechanisms]` section in `scenario.rs` (all keys false), read and checked like the others. Touches one file the UI session
  has just committed; kept to one new struct and one new section.

## Step 1: succession law (R06)

- **Mechanism.** Law per regime or culture: primogeniture, election, agnatic seniority, plus lateral and term-elective as
  options; heir as challenger; tenure a first-class input. Crisis typing (no heir, many heirs, challenged, clean).
- **Targets [M], Europe 1000 to 1800 only (High for descriptives, Medium for hazard ratios).** Kokkonen and Sundell: deposed
  16% (primogeniture) / 49% (election) / 57% (agnatic seniority) in the authors' coding, or 8 / 21 / 43% in the Dynasties of the
  World coding; tenure 21.6 / 12.4 / 9.1 y; age at accession 26.0 / 30.4 / 35.3; succeeded by son 56 / 25 / 22%. Hazard ratio
  against election: primogeniture 0.25; agnatic seniority centred near 1.98 with a wide band (not significant in the authors'
  controlled coding).
- **Fit** on the share deposed and tenure; **held out**: age at accession, share succeeded by a son, hazard ratios, and the
  state-survival contrast (10 of 19 primogeniture states against 0 of 11).
- **Test.** Shares inside the bands over the ensemble; ordering primogeniture < election < agnatic seniority holds in most
  seeds. **Ablation:** law forced to the current `heir`/`elected` behaviour reproduces today's digest.
- **State.** Law is part of the regime data (no new state); the challenger and crisis type go in the annals `figures`. Likely one
  new field per realm (accession age); version bump.
- **Fantasy caveat.** Tenure and age targets assume human life span; see decision 1.

## Step 2: bounded elite share, internal-war hazard and crisis outcomes (R07, R24-lite, R17b)

The research's "vertical slice" together with step 1 and the chronicle readout.

- **Mechanism.** A per-realm elite share e in [e_min, e_max] moved by rules (mobility while elite income exceeds a rising
  minimum; losses from war, purges, extinction); **no elite ODE**. Internal war on a state-dependent hazard from elite
  overproduction, population pressure and a fiscal ratio (the form is [DA]); a fathers-and-sons cohort term in disintegrative
  phases [DA]. A crisis draws an outcome: dynasty change, regime change, territorial loss, fragmentation, realm death; a
  persistent core identity separate from the realm incarnation.
- **Targets [M], Medium.** Instability per decade: growth phase 0.6 against decline phase 3.8 (ratio near 6) (Turchin and
  Nefedov, seven cycles). Cycle length 2 to 3 centuries for monogamous militarised elites. Crisis mostly ends dynasties or
  regimes, not realms (a conditional fact, not a base rate). Civil-war onset: five-year risk about 11.5% at the mean, about 32%
  right after a war falling about a point a year (Collier and Hoeffler, Medium). Elite concentration targets are Northern Song
  only and stay diagnostics.
- **Fit** on the phase ratio; **held out**: realm lifetime D and founding-to-end (step 3) and the post-war civil-war hazard.
- **Test and ablation.** Pressure-off ablation must remove the phase ratio (instability lowers population, so part of the ratio
  is mechanical). Turn climate forcing off: crisis dates move, cycles stay. Ψ rises one to two decades before simulated
  internal war (Low, diagnostic).
- **State.** Elite share and phase per realm; version bump.

## Step 3: realm lifetime tests and hazard shape (R07a)

Mostly measurement on top of steps 1 and 2. A switch exposes flat or rising-then-flat hazard.

- **Targets [M], Medium.** Mature-size duration D mean 215 y, median 130 (Taagepera, 41 empires selected by size); founding to
  end mean 298, median 210 (Ciliberti, KS against exp(-t/298)). Compared only for realms passing a matching size filter
  (area-time integral at least 1.5 Mm² x century on Earth, scaled to the map; decision 1). The two statistics are never pooled.
- **Test.** D and founding-to-end for the filtered realms; step 2's switch moves them in the expected direction.

## Step 4: plague (R04, R12a)

The sheet has the richest measured set here and `disease.rs` already runs plague along routes, so this is a rebuild of rules,
not a new system.

- **Mechanism.** Plague enters as an external event with a lag, not as an endogenous outbreak: a reservoir crash schedules an
  arrival at a coastal trade node some years later; two channels (rodent-flea keyed to reservoirs, human-ectoparasite keyed to
  infestation intensity) [DA forms]; city mortality drawn independently of size; recovery weighted by coast, river, league and
  road, not size; persecution of a minority; quarantine multiplier.
- **Targets [M], Medium.** Black Death mortality population-weighted about 40% (SD 16.6, range 0 to 93, unrelated to city size
  or trade access); R0 1.48 to 1.91 for the human-ectoparasite channel; untreated bubonic fatality 60%; outbreak duration in a
  settlement 5 to 10 months; entry about 15 +/- 1 years after a climate event (11 of 16 reintroductions); overland about 333 to
  400 km a year; real-wage peak about 100 years after the shock; quarantined city 8% against 30 to 40%. Persecution base 0.83
  falling 0.009 per point of mortality above about 16%. The Justinianic mortality is **no target**: a scenario parameter, the
  chosen end logged.
- **Fit** on mortality mean and spread; **held out**: duration, entry lag, wage peak, recovery in expansion against late
  stagflation (Low, one working paper).
- **Ablation.** Entry lag off; size-independence off; quarantine off.
- **State.** Scheduled arrivals and a per-town memory; version bump.

## Step 5: interstate war (R17, R17a)

- **Mechanism.** Poisson arrivals stay the default; `pressure_marks_arrivals` (dyads chosen by power-shift score, information
  gap, strategic territory) the alternative; war duration by informational against commitment wars; stored pressure logged at
  every war start (this is also the cause data for the deferred chronicle step). Battle contest p = L^a R^l / sum with l a weakly
  identified tuning parameter [DA]. Each draw of war toll capped at the exposed population.
- **Targets [M], Medium.** War size generalised Pareto, shape 1.4985 (se 0.1233) above a 25,000-death threshold (pass band
  1.25 to 1.75); large wars Poisson after 1500, mean gaps 136 / 252 / 372 y at 10 / 20 / 50 M deaths (Cirillo and Taleb);
  interstate duration mean about 15 months, 17% three years or more, 7% five or more (Powell); revenue difference of one SD
  moves win probability 0.545 to 0.628 (Low, 10% significance). Settlement share 64% is a **Low soft prior**, never a pass.
- **Test.** Index of dispersion and KS of inter-arrivals per hazard form; share of wars preceded by a recorded pressure state
  against a shuffled null; tail index from simulated tolls. Never tested on sample means.

## Step 6: regional climate and the collapse rule (R12, R04)

- **Mechanism.** Per-region temperature and moisture series (persistent stochastic part plus shared forced pulses) in place of
  one global curve; a collapse needs at least two non-zero stresses, one non-climatic; a duration gate of about a decade;
  marginal cells fail first; recovery needs the environment and a new organising power. The AND-rule and thresholds are [DA]; the
  mechanisms are [M] (Medium).
- **Targets.** Fewer than half the map's cells share the century of their coldest multidecadal window (Neukom, Medium); cold-
  phase war ratio 1.47 and rebellion ratio 1.95 (Zhang, China AD 1000 to 1911, Medium); eruption cooling about -0.4 C, lagged one
  year; cooling scales with decadal cumulative forcing. Weiss, Maya and Angkor timelines are scenario checks, not targets.
- **Test.** A 200 to 300 year, -30 to -50% drought abandons the driest plains and grows along rivers; a -25 to -40% drought with no
  second stressor does not collapse a polity; collapse plays out over decades; removing forcing shifts crisis dates, not cycles.
- **Order note.** Needs step 2 first (the second stressor).

## Step 7: fiscal capacity and economic anchors (R19, R23)

- **Mechanism.** Central revenue = sum over provinces of output x burden rate x (1 - leakage) x reach, leakage by
  infrastructure type; war spending multiplier; debasement as a fallback; collection in kind pays transport.
- **Targets [M], Medium.** Leakage 0.10 (credit-checked bureaucracy), 0.43 to 0.60 (patrimonial), about 0.67 of net (tax-farming
  empire); central take under 5% of GDP in the 16th century, 5 to 10% by the 1780s; army share about 50% (Rome, Ottoman), over
  80% early modern Europe; pre-industrial income Gini mean 45.7 (range 24.5 to 63.5) with actual inequality a median 75.5% of
  the frontier G* (High as a hard check); growth 0.20% a year 1270 to 1700; natural increase capped at 1.5% a year.
- **Test.** Gini over G* below 1 except in a conquest regime; median richest-polity output growth 0.1 to 0.3% a century over 400
  years with a negative 30-year spell in most runs; nothing below subsistence for more than a generation outside war or famine.

## Step 8: technology adoption, loss and fuel (R10, R10a, R10b)

- **Mechanism.** Two margins per (technology, realm): date (the present known flag) and intensity relative to the leader; a loss
  switch with three settings (off, pool, hazard); fuel switch at about twice coal's cost per unit energy; Allen's four rules.
- **Targets.** Adoption lag mean 42 y, median 37, SD 35 (modern, Medium; no pre-modern data, so scale by connected-pool communication
  speed [DA]); non-leaders use about 47% as much as leaders; toolkit size to the power 0.27 of population (Kline and Boyd) with
  about 29% more tools at high contact; threshold N* = exp(r - 0.577) (Henrich, Medium for the pool effect, Low for constants);
  fuel switch case London 1580s (2x) and north China about 1050 (coal 30 to 50% cheaper).
- **Test.** Right-skewed lags (median/mean about 0.7 to 0.9); after a four-fold fall in the effective pool, technologies with r
  about 7.5 to 8.9 decline and those below 7.5 do not; with loss **off** the history stays plausible.

## Step 9: transport edge costs and closures (R11, R11a)

Per-direction, per-month edge costs from sailing time. The Roman ratio 1 : 5 : 10 : 52 is a Roman-wagon scenario and is not applied
elsewhere. Sea lanes open April to October, coastal lanes all year at x1.56 [M, Roman]; per-route error +/-30%. Test: cost tracks
sailing days at r near 0.88; the January penalty falls out of closure plus nightly stops, not a hand-set factor. Lower priority until
the political steps have settled.

## Populating the map and species rules (the user's proposals of 16 December)

Observed: few under-mountain towns, steppe peoples rarely form realms, and much of the map stays empty. Causes read from the code
(not yet measured): realm founding needs a town of 2,500 x `found_size` people with farmers at least `found_farming` (0.3 by
default) of those round it, so dry grassland never qualifies; there is no pastoral or nomad idea in `realms.rs` or `raids.rs`;
halls need invented mining knowledge (a group of 150 people at a small chance), rock, a deposit and about 500 people. Step 0 adds
**coverage measures** (share of habitable land inside a realm's reach, realms and towns by species and terrain, deep-town count,
realms founded in dry land) so these are settled from data.

None of these has a measured target in the research. They are **[DA]**, shown as diagnostics, and they are what the realism
selector (decision 6) is for. Each is a switch in `[mechanisms]` and a rule of one species, not of all.

- **P1 Underground food and early delving.** A cave food source (fungus farms, as in Dwarf Fortress) for species with a high
  `delving`, adding to the existing halls support (`Peoples::under`); delving species start with mining known or a much lower
  invention threshold. Test: deep towns appear in most mountain worlds, and removing the food returns today's counts.
  Fantastical mode only; enhanced may allow early delving without the fungus.
- **P2 Steppe confederacies.** A loose, decentralised realm kind for pastoral peoples: a claim over grassland rows, with no farming
  requirement and one hub town or camp, members as clans. Turnover follows Barfield [M, Medium, one frontier]: formation needs an
  extractable rich neighbour and no active disruptor; empires mostly last 51 to 95 years; successor khanates 75 to 220 years; split
  after unification. The realism setting sets how strictly the gate applies and how often they turn over. Needs a realm kind
  field (state bump). Overlaps the research's R07b, which this plan had left out: it belongs after steps 2 and 3.
- **P3 Territory claims not tied to towns.** Realms own towns today (`owner[i]`). Forest folk, and the steppe confederacies, would
  claim land rows of their habitat (forest) while keeping few towns. This changes borders on the region map, war motive and the
  founding rules; it is the largest of the four and needs a design pass before code.
- **P4 Filling the map.** After P1 to P3, a check that coverage rose and that realms in new places were not simply added by
  hand: the measure is share of habitable land with a realm claim, with no target, only the before and after.

## Not in this plan (kept for a later plan, so the research is not lost)

Grievance and claims ledger (no measured pair-recurrence target; the kin-tie rule has one but needs a living-kin graph and wide
changes to characters), culture and language kernels, religion and ritual layers, property and serfdom, urban hierarchy, guilds and
information shocks, level sizes as an output label (a cheap read-only check; can join step 0), strategic-layer AI, level of detail
and play layer. Their targets are in the sheet. Character leverage has **no evidence**: character influence on realms stays a
switch and is measured, not tuned.

## Decisions the user must make

1. **Earth-to-map scaling.** The targets come from Earth (areas in Mm², durations for human lives). Proposal: size filters by
   share of the world's land area (a realm "mature" at a fixed fraction of the map's land, set per world), and tenure and age
   targets in **fractions of a species' life span** rather than years (the engine already carries a `span` per species). Rules
   named in the sheet (every row states population, scaling, and whether used to fit) are then written beside each measure.
   Alternative: compare only dimensionless statistics (ratios, shapes, shares) and drop absolute years and areas. Recommended: both,
   dimensionless as the acceptance tests and scaled absolutes as diagnostics.
2. **Old scenarios.** A scenario without `[mechanisms]` has them all off, so every existing recipe save and the golden stats replay
   unchanged. The question is only whether **new** worlds made in the app get mechanisms on, and which. Recommended: off until each
   step has a recorded baseline; then a single "deeper history" switch in the new-world dialog, on for new worlds, off for opened
   saves. State saves (format 2) open from their own state either way, and a `STATE_VERSION` bump just replays their recipe.
3. **Bands against hard thresholds on fantasy worlds.** The sheet says most targets are western Eurasia and China. Recommended:
   acceptance tests are wide bands on shapes and orderings (for example primogeniture < election < agnatic seniority; phase ratio
   at least 3; tail index inside 1.25 to 1.75), reported as pass or fail per seed over an ensemble, with absolute levels as
   diagnostics and never as gates. Species with other life spans, magic and other geography are allowed to differ in level, not
   in direction.
4. **Order** (steps 1 to 9 only; see 7 for the populating steps). Is the order above right? In particular, plague (step 4) could move ahead of succession if a quicker visible gain is
   wanted, since the engine already has plague and the targets are strong. The baseline report from step 0 may suggest a change;
   proposal: I report after step 0 and ask before step 1.
5. **Scope of step 0 in the engine.** `Annals` gets read-only functions and `scenario.rs` gets the `[mechanisms]` section. Nothing
   else in the engine changes. OK to start with that alone, as one commit, once you say go?

6. **A realism selector in the history wizard.** Proposal: `realism = realistic | enhanced | fantastical`. *Realistic*: no species
   special rules beyond habitat, the research's mechanisms on, acceptance tests as bands against the sheet. *Enhanced*: species rules
   that fit the world (mountain folk delve early, steppe confederacies, forest claims, wider founding rules) with the targets as
   diagnostics. *Fantastical*: also the underground food, magic-linked rules and anything the targets do not cover, with no
   targets. The mode would set a preset of `[mechanisms]` keys and species defaults, and could still be overridden in the scenario
   file. Question: is that the intended split, and should the realism setting also set how often steppe empires turn over?
7. **Priority of the populating steps** (P1 to P4) against steps 1 to 3. Recommended: P1 early (small, visible, no new state),
   P2 and P3 after step 3, since they need the realm lifetime tests.

Not decisions: Poisson default for interstate arrivals, Ψ as readout only, no elite ODE, loss mode off by default, Justinianic
mortality as a scenario parameter: all follow the research sheet.
