# Moving the history engine to Rust: plan

Written 11 December 2026. **A proposal: nothing here is built, apart from a scratch trial that is not in the repository.**

## Aims

1. **Faster, with nothing simulated any less finely.** Same years, same cells, same detail.
2. **One engine** for the desktop app, a server and a Godot game, so their rules cannot drift apart.
3. **Several cores,** designed in from the start, giving the same history on 1 core or 24.
4. **No Python in what players install** once the move is done.

Not part of this plan: rewriting Orogen (the planet builder, JavaScript), the web screens, or the Tauri window.

## What the trial showed

The yearly core of population movement (growth, famine, the spread of farming, migration) was written in Rust and run on 40 captured years of a 160,000-cell world with 6 species, around years 2000 and 2800.

| Per simulated year | Python | Rust, one core | Rust, a thread per species (migration only) |
|---|---|---|---|
| Time | 137 ms | 33 ms | 30 ms |

All compared outputs (people, farming, communities, deaths) matched bit for bit. This was on one Windows PC, outside Godot, and without the work done every fifth year (support, soil, hearths, techniques).

## Where the time goes now

100 years from year 2800, 52 s under the profiler:

| System | Seconds |
|---|---|
| Languages | 15.6 |
| Population | 11.4 |
| Economy | 8.6 |
| Characters | 3.1 |
| Realms and politics | 2.7 |
| Trade | 2.0 |
| Everything else | about 8.6 |

Population at the trial's 4x would take about 8.5 s off the 52. **Large gains come only when most systems have moved.**

## Size

| Part | Lines of Python |
|---|---|
| The simulation, `histsim/sim` | 23,500 |
| Server, library, exports, town plans, portraits | 11,900 |

My earlier "one to two weeks of sessions" covered less than this and is too low. I expect several weeks of sessions. Estimate again after stage 3, from what the first systems actually took.

## Shape

```
core/                 a Rust library: world, rules, history, saving. No window, no network.
  server/             a program answering the same HTTP requests the screens make now
  godot/              an extension that runs the core inside the game
  check/              replay and comparison tools
```

- The core reads the built world's bundle and the scenario, and owns all history state.
- The app and Docker run `server`. Godot loads `godot`. All three are the same code.
- Maps and exports stay with the app and server, and reach the game as versioned world files.

## How each part is proved right

The Python engine is the reference until the move is finished.

- **Capture and replay.** Record a system's inputs and outputs from real Python runs; Rust must reproduce them. This is how the trial worked, and it needs no bridge between the languages.
- **Whole histories.** Once a year can be run end to end in Rust, compare every system's state at checkpoints, as was done for the recent speed-up (20 fingerprints every 250 years).
- **Coverage.** Several worlds and scenarios, including what the two test worlds barely use: magic, triggered events, sundering land, branching and rewinding.
- **Cores.** Every comparison also runs with 1 thread and with many.

## Stages

### 0. Prepare (still Python)
- Commit the current speed-up and realm map changes.
- Turn the scratch comparison scripts into `tools/` checks, and record golden runs.
- Hold new simulation rules until stage 5, or accept writing each one twice.

### 1. Foundations
- World and scenario loading.
- The keyed random draws (`rng.uniform`, shown to match in the trial).
- NumPy's random streams (PCG64 with its seeding, and `integers`, `random`, `choice`, `normal`, `permutation`), used by languages, looks, characters and the founding of peoples. These must match bit for bit.
- Python's `round()` (188 uses in the simulation) and its text handling.

### 2. Population and land
Population, climate, woods, land change, hazards, disease.

### 3. Economy and movement of goods
Economy, trade, mining, seafaring, settlements. **Estimate the rest again here.**

### 4. Society
Realms, politics, faiths, characters, events, culture, looks.

### 5. Languages and the chronicle
Tongues, founding languages, grammar, vocabulary, the annals and their telling.

### 6. Whole engine and server
- Run complete histories in Rust and compare.
- A versioned save format, and a converter run by Python for old saved histories.
- The Rust server answers the same requests; compare its replies with Python's, route by route.
- Port the exports, town plans and portraits.
- The app drops Python. Node stays for Orogen.

### 7. Godot
The extension, then world building in the game (see Orogen below).

**What players see meanwhile:** the app stays on Python until stage 6. If an earlier speed gain is wanted, the array-heavy parts (population first) can be called from Python through a plain C interface, with no new dependency. That is extra work which stage 6 throws away.

## Several cores

Systems still run one after another within a year, in the present order. The work **inside** a system is split.

| System | Split by | Note |
|---|---|---|
| Growth, famine, crowding | blocks of cells | independent per cell |
| Migration | species, then blocks of cells | sums must be gathered per destination in the present order |
| Farming contact | destination cell | same |
| Economy | town, technology, goods | |
| Trade routes | source town | only if searches don't depend on each other: check |
| Disease, hazards, looks | cells | check each |
| Realms, characters, events | mostly one core | decisions build on each other |
| Languages | words within one language | see below |
| Branches, comparisons | whole histories | independent, so the easiest gain of all |

Rules for every parallel part:
- **The thread count never changes a result.** Decimal sums are not the same in every order, so each sum keeps a fixed order, and blocks have fixed sizes that don't depend on the number of cores.
- **New ids are given in one place,** in order, after the parallel work.
- **Draws stay keyed** by what they are for.
- **The number of threads is a setting,** so a game can keep cores for itself.

**Languages are the hard case.** Communities change in turn, and a later one borrows words its neighbours have already changed that same step. New changes and loans are numbered in turn too. Splitting by language would therefore change histories. This is the most expensive system, so it limits what extra cores can add unless that rule is altered (decision 2).

## Same history on every platform

During the move, Rust uses the same maths functions Windows gives Python, so that comparisons can be exact. Linux and others may round `exp`, `log`, `sin` and the rest differently in the last digit, and over thousands of years such differences grow. So at stage 6 the core switches to one maths library built into it. **Histories change once** at that point; after it, the same seed gives the same history in the app, on a server and in Godot.

## Orogen

Orogen stays JavaScript. The app and server keep Node. For worlds built inside the Godot game there are two routes, to choose at stage 7: a JavaScript engine inside the extension (its parallel work may not carry over easily), or a Rust port of Orogen (the hardest part, and it would stop receiving upstream improvements).

## Downloads

Each needs approval when its stage begins, with names and sizes. Likely Rust libraries: threading (`rayon`), data files (`serde`, `serde_json`), patterns (`regex`, `fancy-regex`), accents (`unicode-normalization`), maths (`libm`), the server (`tiny_http`), Godot (`godot`). Later, the Godot editor.

## Decisions for you

1. **Rules during the move:** pause new simulation features (recommended), or build each in both.
2. **Languages across cores:** keep today's turn-by-turn borrowing (recommended to start), or have every community borrow from the previous step's words, which can run in parallel but changes histories.
3. **Old saved histories:** write a converter, or let them go.
4. **Speed in the app before stage 6:** skip it (recommended), or hook the population step into Python early.

## Risks

- Exact matching may prove much harder for languages and politics than for the trial's arithmetic. If so, the fallback is to compare outcomes statistically for those systems, which is far weaker proof.
- Rule changes made in Python during the move must be copied across.
- Saved histories are Python pickles; the converter is the only way to carry them over.
