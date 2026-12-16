# Realism modes and the added parts

How a history can go beyond the rules every scenario had at first, and how to switch each part. Code: `core/src/scenario.rs`
(`Realism`, `Mechanisms`), `mining.rs`, `settlements.rs`, `realms.rs`, `engine.rs`; tests `core/tests/mechanisms.rs` and the
last case of `core/tests/state_roundtrip.rs`. Every number below marked [DA] is a design guess, not a measured figure.

## The setting

`[mechanisms]` in a scenario, or **Realism** in the history step of the new-world wizard:

| Mode | What it turns on |
|---|---|
| `realistic` (the default where a scenario says nothing; today's engine) | nothing added |
| `enhanced` (the wizard's default for a new world) | `early_delving`, `confederacies`, `claims` |
| `fantastical` | all of enhanced, and `delve_food`; confederacies last longer and need no settled neighbour |

Each switch can be set on its own (`early_delving`, `delve_food`, `confederacies`, `claims`) and then overrides the mode. A
scenario without the section gives the history it always did (checked: the same totals as before on `poc`).

## The parts

- **Early delving** (`mining.rs`). A people whose `delving` is at least 0.35 invents mining at 4 times the chance, with 30% of the
  usual people and a faint deposit nearby in place of a good one. [DA]
- **Food under the mountains** (`mining.rs`). For those peoples a fungus bed counts as half a rich deposit, both for where halls
  are dug (no ore needed) and for how many people a hall feeds. [DA]
- **Hubs** (`settlements.rs`). With claims on, a woodland or steppe people (by `style`, or by its climate) that names no hold
  gathers a tenth of the people round it into a hub that stands at 0.4 of a human town. With confederacies on, herders of any people
  on dry grass (rain 200 to 650 mm) gather the same way. [DA]
- **Confederacies** (`realms.rs`). A hub on dry grass with too few farmers to found a realm founds a confederacy at a tenth of the
  usual size, with no farming needed and no lone-town rule. In enhanced mode it needs a settled realm's town within two routes
  (Barfield: a steppe power forms beside a settled land worth its tribute); in fantastical it needs none. Each falls apart by chance,
  on average after 73 years (enhanced; Barfield found steppe empires mostly last 51 to 95) or 150 (fantastical), and the hub rests
  40 years before founding another. A fallen confederacy's great towns become realms as for any collapse. Marked `confed` on the
  realm; saved state (STATE_VERSION 3).
- **Claims** (`engine.rs`, `claim`). In each year's frame a realm claims the land within eight rows of what its towns' markets serve,
  where its people could live (habitat 0.3 or more). A reading, not state: nothing in the history reads it, so the map shows the
  claim and the measure counts it. [DA]

## Measuring

`core/examples/measure.rs <scenario> <folder> <years> [seed]` writes one JSON of statistics (realms, reigns, wars, coverage by
terrain and species, how records link to their causes). `Annals::ancestry`, `descendants`, `depths` and `chain_stats`
(`annals.rs`) read the cause links. The first readings are in `docs/reports/engine-baseline-vs-targets.md`.
