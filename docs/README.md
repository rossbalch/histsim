# histsim documents

## Where things go

| Folder | Holds | When it moves |
|---|---|---|
| `docs/` (here) | Active work only: plans being carried out, and the journal | To `archive/` when its work is done |
| `docs/reference/` | How things work now. Kept up to date as the code changes | To `archive/` when what it describes is replaced |
| `docs/archive/` | Finished or superseded plans, contracts, reports and measurements. Not updated | Stays |
| `docs/research/` | Background research and trials | Stays |

A new document goes into the right folder from the start and gets a line below.

## Active

- [rust-plan.md](rust-plan.md): moving the history engine to Rust
- [app-plan.md](app-plan.md): the desktop app and server (installer and some loose ends still to do)
- [town-growth-plan.md](town-growth-plan.md): town plans that grow with their city: large cities, works, markets and temples, districts
- [region-map-plan.md](region-map-plan.md): a detailed painted region map from a selection box of the atlas, in ISO A-series ratio
- [simulation-development-plan.md](simulation-development-plan.md): deeper simulation mechanisms in order, each with target, test and ablation, and the decisions it needs (step 0 and the populating parts built; the research steps not started)
- [reports/engine-baseline-vs-targets.md](reports/engine-baseline-vs-targets.md): what the engine does today against the research targets
- [snapshot-plan.md](snapshot-plan.md): saves that hold state (checkpoints), so opening a long history is quick
- [journal.md](journal.md): what was done, and why
- [core-code-review.md](core-code-review.md): the review of the Rust engine, what was fixed and what was left

## Reference

- [bundle-format.md](reference/bundle-format.md): the world bundle the simulator reads
- [save-format.md](reference/save-format.md): saved histories, as a recipe or with the engine state
- [town-plan-design.md](reference/town-plan-design.md): how town plans scale, what works and districts they hold and why
- [land-side.md](reference/land-side.md): deposits, wild food, rivers, slow land change, climate and planet options
- [hazards-design.md](reference/hazards-design.md): earthquakes, eruptions, floods, moving rivers, sea level
- [world-life-design.md](reference/world-life-design.md): moving climate, characters, peoples' realms, war reasons, ensemble
- [population-design.md](reference/population-design.md): plague, famine, shortages, climate migration
- [economy-design.md](reference/economy-design.md): goods, technology, trade and wealth
- [commodities-design.md](reference/commodities-design.md): the commodity tree
- [politics-design.md](reference/politics-design.md): regimes, treasuries, marriages, coups
- [characters-design.md](reference/characters-design.md): characters, looks and cards
- [culture-design.md](reference/culture-design.md): dress, arms and signs
- [mining-design.md](reference/mining-design.md): mining, halls under the mountains, skin hues
- [realism-and-mechanisms.md](reference/realism-and-mechanisms.md): the realism modes and the parts they switch on
- [benchmarks.md](reference/benchmarks.md): facts of real history a run is scored against

These were sorted by what they describe; they have not been re-read against the code line by line.
The basics of peoples, tongues, events, trade, seafaring and realms have no reference page of their own yet: the
milestone designs in the archive (`m1-design.md` to `m5-design.md`) are the nearest, with the code.

## Archive

- Plans and contracts: the first plan (`fantasy-history-simulator-plan.md`), `m1` to `m5` designs, `tuning-design.md`,
  `orchestration-plan.md`, `contracts-round5.md`, `plan-round6.md`
- Reports: `m0-notes.md`, the three progress reports, `project-report.md`
- Measurements: `ensemble-new-worlds.md`, `ensemble-round6.md`, `baseline-digests-round5.json`

## Research

- [research/civilisation-simulation-for-generated-worlds.md](research/civilisation-simulation-for-generated-worlds.md) and [research/open-source-world-terrain-simulation.md](research/open-source-world-terrain-simulation.md): the first two reports, with their notes
- [research/deepening-the-simulation.md](research/deepening-the-simulation.md): where the simulation lacks memory and stored pressure, and ranked proposals
- [research/histsim-dossier/dossier.md](research/histsim-dossier/dossier.md): real-world societies, storytelling and game design, turned into a system map, a phased roadmap and a validation plan; with [reading-list.md](research/histsim-dossier/reading-list.md) (what to source first) and the notes behind it
