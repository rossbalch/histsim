# M1 design: peoples and tongues

The contract between the parts of M1. The plan is `..\..\plans\Fantasy history simulator plan.md`.

**Done when:** several thousand years run; species and farming spread plausibly; related languages visibly share roots; the same scenario and seed give the same history.

## Principles

- The scenario decides everything about a run. No species, map or sound is named in code.
- Rules are written; history emerges. Hearths, spread, language families and names are not scripted.
- Deterministic: chance comes only from `histsim.sim.rng`, keyed by seed, system, year and thing. No `random`, no unseeded generator, no result that depends on set or hash order.
- Python 3.15 and NumPy only. No new packages.
- Fast: 1,000 years on `worlds/poc` (46,669 land cells, 3 species) in under a minute for peoples and tongues together; aim for 20 ms a year for each.
- Later milestones add events, magic, trade and states. Keep state in plain arrays and plain objects with permanent numeric IDs.

## Parts

| Module | Owns | Written by |
|---|---|---|
| `sim/world.py` | the land, per land row, and its neighbour edges | done |
| `sim/rng.py` | keyed chance | done |
| `sim/peoples.py` (and helpers `sim/peoples_*.py`) | population, farming, techniques, hearths | peoples worker |
| `sim/tongues.py` (and helpers `sim/tongues_*.py`) | speech communities, words, sound change, families, place names | tongues worker |
| `sim/engine.py`, server, viewer | the run, snapshots, play and pause | main |

Read `sim/world.py` and `sim/rng.py` before writing: they are the shared ground. `scenario.py` gives `Scenario` (`time.seed`, `farming.hearth_rate`, `farming.spread_rate`, `languages.origin`, `languages.change_rate`, and `species`: a list of dicts with `id`, `name`, `temperature_c`, `rain_mm`, `elevation_m` (each `[dislikes below, happy from, happy to, dislikes above]`), `growth`, `lifespan`, `movement`, `farming`, `magic_affinity`, `founders`, `homeland` (`[lat, lon]` or None), `sounds` (list of tokens)). `S` = number of species, `L` = `world.size`.

## The shared array: `comm`

`comm` is an `int32` array of shape `(S, L)`: the speech community of species `s` living in land row `l`, or -1 where that species does not live. The engine owns the array and passes it to both parts, which change it in place.

- Invariant after every step: `comm[s, l] >= 0` exactly where `pop[s, l] > 0`.
- **Peoples** keeps the invariant: when people settle a cell where their species was absent, the cell takes the community of the neighbouring cell (same species) that sent the most settlers. When a species dies out in a cell, it becomes -1. Peoples never invents community IDs.
- **Tongues** may relabel inhabited cells among communities of the same species (splitting, merging). It never changes where people live.

## Peoples

```python
class Peoples:
    def __init__(self, world: World, scenario: Scenario, seed: int): ...
    pop: np.ndarray        # float64 (S, L): persons
    farming: np.ndarray    # float32 (S, L): share of them living by farming or herding, 0..1
    tech: np.ndarray       # uint8 (S, L): technique mask they know there
    farmed_since: np.ndarray   # int32 (L,): year farming first reached the cell, or -1
    hearths: list[dict]    # {"year", "row", "species" (index)}: independent inventions of farming
    def found(self) -> list[tuple[int, np.ndarray]]:
        """Place the founding groups; returns (species index, land rows) per group, and fills pop."""
    def step(self, year: int, comm: np.ndarray) -> None:   # one year
    def capacity(self) -> np.ndarray:  # float64 (S, L): persons each species' cell could now support (for the viewer)
    def state(self) -> dict            # everything that changes, copied: plain arrays and values
    def load(self, state: dict) -> None
```

Behaviour:

- **Habitat.** Each species' suitability per cell (0..1) comes from its three trapezoid ranges applied to `temp_year`, `rain_year`, `elevation_m`. Nothing lives on ice.
- **Before farming** people live by gathering and hunting: low densities (order 0.05 to 0.5 per km2) from climate, water, coast and pasture, times habitat.
- **Farming and herding** raise what a cell supports, from `world.capacity[mask]` (potential, pre-industrial; realise only a share of it that grows with time since farming arrived and with techniques) times habitat.
- **Growth** is logistic toward the cell's support, scaled by species `growth` and generation length from `lifespan`. Species in one cell compete for the same land, partly (different niches coexist).
- **Movement** along `world.edge_*` toward room and better land, slower for harder `edge_travel`, scaled by `movement`; sea hops rarer. Migration neither creates nor loses people.
- **Hearths.** Farming is invented independently, rarely, where gatherers are many, crop land is good and seasons are marked; scaled by `farming.hearth_rate` and species `farming`. Expect a handful of hearths over a few thousand years, at different dates and places.
- **Spread** of farming both by farmers moving and by neighbours adopting (across species too, more slowly), scaled by `farming.spread_rate`. The front should move about 0.5 to 1.5 km a year over good land, slower over poor or hard land.
- **Techniques** (flood, canal, terrace, raised) are invented where they pay and spread between neighbouring farmers.
- With `hearth_rate = 0` the run stays forager for ever and still works. One species and any number of species work.
- **Founding.** Each species gets `founders` groups of a few hundred to a few thousand people on suitable land, apart from each other; the first at `homeland` if given.

## Tongues

```python
class Tongues:
    def __init__(self, world: World, scenario: Scenario, seed: int): ...
    def found(self, groups: list[tuple[int, np.ndarray]], comm: np.ndarray) -> None:
        """Give each founding group a community and a first language (per scenario languages.origin); fill comm."""
    def step(self, year: int, pop: np.ndarray, comm: np.ndarray) -> None:   # called every year
    def language_of(self) -> np.ndarray:
        """int32 (number of communities ever,): the language each community belongs to now (mutual intelligibility), -1 if extinct."""
    def languages(self) -> list[dict]:
        """Living languages: {"id", "name", "species", "speakers", "family", "communities", "since"}; ids permanent."""
    def tree(self) -> list[dict]:
        """Every language ever recorded: {"id", "name", "parent" (id or None), "born", "died" (or None), "species", "speakers"}."""
    def words(self, language: int, meanings: list[str] | None = None) -> list[str]   # in a readable spelling
    meanings: list[str]                      # the basic meanings, about 200
    def compare(self, a: int, b: int) -> dict:   # {"shared": share of related words 0..1, "intelligibility": 0..1}
    def place_name(self, species: int, row: int) -> dict | None:
        """{"name", "meaning", "given" (year), "language" (name of the namers'), "original" (form when given)}."""
    def state(self) -> dict
    def load(self, state: dict) -> None
```

Behaviour:

- **Communities** are groups of one species in connected cells with steady contact. Each has an inventory of sounds (from its species' `sounds`) and a word, as a sequence of sounds, for each basic meaning.
- **Sound change** is regular: a change rewrites every matching sound in its environment in every word, using natural classes (a small built-in table of sound features). Changes come about once a generation, at a rate scaled by `languages.change_rate`; long-lived species change more slowly per year. Word replacement (new coinage, compounding) is rarer. Words must stay pronounceable and not wear away to nothing.
- **Splitting.** When parts of a community lose contact (travel effort over `world.edge_travel`, distance, sea, gaps) they become separate communities that change on their own. Very large communities split. Communities in close contact share changes, so dialect chains arise; neighbours of one species that become identical enough may merge.
- **Borrowing** between neighbouring communities, more from larger ones, also across species (sounds adapted to the borrower's).
- **Languages** are clusters of mutually intelligible communities. A language keeps its ID while it continues; when it breaks apart, new languages record it as parent. Names of languages come from their own words.
- **Cognacy** is tracked: each word carries the ID of its root, so shared ancestry can be measured exactly.
- **Place names** are coined from the namers' words (river, hill, ford, shore …, plus descriptors fitting the cell) when a cell is first settled, then undergo the sound changes of whoever lives there; if another language takes over the cell, the name is adapted to its sounds.
- Supported sound tokens form a table in the module (`SOUNDS`); a scenario naming an unknown sound gets a clear `ScenarioError`. Include at least every token used in `scenarios/`.
- Communities number hundreds to a few thousand; do the heavy work about every 25 years, spread across years if useful.
