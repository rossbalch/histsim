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

## How faithful, and how it is checked

*Decided 11 December 2026:* the Rust engine does not have to make the same histories as Python, as long as the **intent** of every rule is the same. The Python code and its design notes are the specification. Nothing is simulated any less finely.

What this saves: copying NumPy's random streams, Python's rounding and the exact order of every sum, and matching Windows' maths. Rust can lay out its data its own way and be parallel from the start. A rough guess is a fifth to a third off the effort; most of the work is still writing the rules again.

What it costs: the strongest check. An exact comparison found a small mistake in the last speed-up (heirs taking a throne were missed) that would very likely have passed a comparison of totals. So:

- **Exact where it is cheap.** Plain arithmetic over cells, as in the trial, is still captured from Python and reproduced exactly. The keyed random draws carry over unchanged, so more can be matched this way than first expected.
- **One system at a time.** Where exactness costs too much, give a system the same inputs in both languages and compare what comes out over thousands of cells, towns or words. This is the main defence.
- **Statistics for whole histories, as a coarse net.** Both engines run many seeds on several worlds. Over time, compare people by species, farming, towns, realms and their sizes, wars, languages and families, technologies, deaths from events, characters. Rust should fall within the spread Python shows between its own seeds.
- **Tests of behaviour.** The Python tests that state what a rule should do are ported with it.
- **Rust against itself, exactly.** Golden runs recorded from Rust: the same history with 1 thread or many, on every platform, before and after any change meant only to make it faster.

## Stages

### 0. Prepare (still Python): started 11 December 2026
- Done: the speed-up and realm map changes are committed.
- Done: `tools/history_check.py` records golden runs and checks the engine against them. Six cases on built worlds: a plain one, one with many peoples, hazards and disease, one with heavy raiding and a spreading, drowning land, one with every triggered event, one that branches, saves and resumes, and a long one on a large world (`--full`).
  - `python tools/history_check.py check` (add `--full` for the long case), after any change meant to leave histories alone.
  - A change meant to alter histories: check which cases differ, then `record` again.
  - The goldens in `tools/golden/` hold for the worlds in `worlds/` (not in the repository) and this platform's maths.
- Done: `tools/history_stats.py` and a baseline in `tools/golden/stats.json` (12 seeds on four worlds, every 250 years to year 3000). A second set of seeds flagged nothing. A deliberate change (farming spreading 20% more slowly) also passed: seeds differ too much among themselves, so with 12 seeds only differences of about half or more are sure to show.
- Before relying on it: more seeds on the two small worlds (a few hundred would bring this to about 20%), cheap once the Rust engine runs them.
- Left for stage 2: capturing one system's inputs and outputs for replay, as the trial did.
- Hold new simulation rules until stage 5, or accept writing each one twice (decision 1, still open).

### 1. Foundations: done 11 December 2026
- The crate `core/` (no window, no network), with `serde_json`, `toml` and `libm`.
- World bundles are read and checked (`bundle.rs`), scenarios read and checked (`scenario.rs`), and the land as the simulation first sees it is built (`world.rs`): the land rows, what each is like, the neighbours and the short sea hops.
- Keyed random draws match Python's to the bit (`rng.rs`, `cargo test`); Rust's own seeded streams replace NumPy's.
- One maths library is built in (`maths.rs`), so every platform computes alike.
- Checked against Python by `core/tests/compare.py`: every scenario and built world read alike (numbers identical but for the last bit of a few edge distances), and spoilt worlds and scenarios refused by both.
- Left for later: changed land (stage 2, with land change), sea routes and lanes (stage 3), writing scenarios (stage 6). `core/data/commodities.tsv` is a copy of the Python commodity ids until stage 3 ports the tree.

### 2. Population and land: done 11 December 2026
Population, climate, woods, land change, hazards. (Disease moved to stage 3: it works only through towns, trade and realms.)
- `core/src`: `peoples.rs`, `climate.rs`, `woods.rs`, `world.rs` (changed land), `hazards.rs`, `landchange.rs`.
- Checks against Python, all the same but for last bits: `core/tests/replay.py` (population, from input captured in running histories, on four worlds), `systems.py` (climate, woods, hazards and slow land change on every built world), `compare.py` (changed land, on made-up changes).
- Speed: a year of population on the largest test world is 3 times faster than Python on one core and 4 times on eight; small worlds gain about 2 times and nothing from more cores.
- Left for later stages, because they need towns or realms: strikes on towns, the people of sunk land taking flight, and everything these systems write in the annals.

### 3. Economy and movement of goods
Economy, trade, mining, seafaring, settlements, disease. **Done 12 December 2026.**

- Checks against Python, all the same but for last bits: `core/tests/towns.py`, `routes.py`, `sails.py`, `delves.py`, `wares.py` and `plagues.py`, each replaying states captured in running histories.
- The goods, recipes and technologies come from the Python tables (`core/tools/tables.py` writes `core/data/tables.json`).
- Left to later stages: names of places and holds (stage 5), what realms and characters do to towns, trade and wealth (stage 4), and joining the systems into one yearly engine (stage 6).

**Estimate for the rest:** this stage, about 3,500 lines of Python, was ported and checked in one night. Stages 4 and 5 hold the largest and most branching files (events, realms, politics, characters, tongues), so I expect a few more sessions for each. Stage 6, with the server, exports and a new save format, remains the least certain.

### 4. Society
Realms, politics, faiths, characters, events, culture, looks.

**Begun 12 December 2026:** magic, raids, faiths, looks and events are ported and checked. Realms, politics and characters followed the same day. Culture followed (`culture.rs`: dress, realms' emblems and faiths' signs, checked on both worlds). Left: the characters' cards, and the words and drawings that describe dress and emblems (`culture_words.py`, `emblems.py`), all stage 6.

Stage 5 was started ahead of the rest of stage 4, because realms, politics and characters can only be checked together while the languages can be checked piece by piece.

### 5. Languages and the chronicle
Tongues, founding languages, grammar, vocabulary, the annals and their telling.

**Begun 12 December 2026:** sounds and sound changes (`sounds.rs`), the spelling fashions (`spelling.rs`) and the language foundations (`foundations.rs`) are ported and checked. The languages themselves as they live in a history (`tongues.rs`) are ported and checked too. The grammar (`grammar.rs`) and the wider vocabulary (`wider.rs`) followed and are checked on both worlds. The annals' sentences (`chronicle.rs`: the world's and a realm's chronicle, a place's story, and the reasons behind falls and coups) followed and match Python on both worlds. Left for stage 6: a place's card and `why` with the events that reached it, and a person's life (it reads the characters' cards).

### 6. Whole engine and server
**Begun 12 December 2026:** the whole engine runs in Rust (`engine.rs`), with a replay-based save format (`save.rs`); see the journal.

**13 December 2026:** the Rust server (`core/src/server.rs`, plan in [server-plan.md](server-plan.md)) answers every route the Python server does: the history views, branches and compare, the app's library of worlds, town plans, emblems, painted faces, society, the dictionary and region export. The region pack is the whole of Python's (rivers, landmarks, coined names, rumours, the map), sea lanes follow ocean cells, and the faces and town houses are new drawings in the old spirit, not copies. The packaged engine (`package_engine.py --rust`) carries no Python or NumPy, and the Tauri app starts it when present. Left: making the Rust engine folder the only one the app ships.
- Run complete histories in Rust and compare them with Python's, statistically.
- A new, versioned save format. Histories saved by the Python engine are not carried over (decision 3).
- The Rust server answers the same requests, with replies of the same shape, so the screens do not change.
- Port the exports, town plans and portraits. (Done, the region export in full.)
- The app drops Python. Node stays for Orogen.

### 7. Godot
The extension, then world building in the game (see Orogen below).

**What players see meanwhile:** the app stays on Python until stage 6. If an earlier speed gain is wanted, the array-heavy parts (population first) can be called from Python through a plain C interface, with no new dependency. That is extra work which stage 6 throws away.

## Several cores

Systems still run one after another within a year, in the present order. The work **inside** a system is split.

| System | Split by | Note |
|---|---|---|
| Growth, famine, crowding | blocks of cells | independent per cell |
| Migration | species, then blocks of cells | sums are gathered per destination, in a fixed order |
| Farming contact | destination cell | same |
| Economy | town, technology, goods | |
| Trade routes | source town | only if searches don't depend on each other: check |
| Disease, hazards, looks | cells | check each |
| Realms, characters, events | mostly one core | decisions build on each other |
| Languages | community | see below |
| Branches, comparisons | whole histories | independent, so the easiest gain of all |

Rules for every parallel part:
- **The thread count never changes a result.** Decimal sums are not the same in every order, so each sum keeps a fixed order, and blocks have fixed sizes that don't depend on the number of cores.
- **New ids are given in one place,** in order, after the parallel work.
- **Draws stay keyed** by what they are for.
- **The number of threads is a setting,** so a game can keep cores for itself.

**Languages** are the most expensive system. In Python, communities change in turn, and a later one borrows words its neighbours have already changed that same step, which forces one core. In Rust every community borrows from the words as they stood at the start of the step, so they can be worked out side by side, and new changes and loans are then numbered in order. Borrowing reaches a neighbour one step later than now; the intent is the same.

## Same history on every platform

With one maths library built into the core from the start, the same seed gives the same history in the app, on a server and in Godot.

## Orogen

Orogen stays JavaScript. The app and server keep Node. For worlds built inside the Godot game there are two routes, to choose at stage 7: a JavaScript engine inside the extension (its parallel work may not carry over easily), or a Rust port of Orogen (the hardest part, and it would stop receiving upstream improvements).

## Downloads

Each needs approval when its stage begins, with names and sizes. Likely Rust libraries: threading (`rayon`), data files (`serde`, `serde_json`), patterns (`regex`, `fancy-regex`), accents (`unicode-normalization`), maths (`libm`), the server (`tiny_http`), Godot (`godot`). Later, the Godot editor.

## Decisions for you

*Rust is the ground truth (14 December 2026; the Python comparison scripts quoted below moved from `core/tests` to `legacy/core-tests`): no Python-equivalence tests are needed any more; Rust is fixed and iterated on its own, guarded by its own tests and `tools/rust_stats.py`.*

*Settled on 13 December 2026:* the app ships Rust only; new simulation rules are written in Rust only; one last whole-history check against the Python engine was run (429 measures over 4 worlds and 12 seeds, none flagged; the Python record and `tools/rust_stats.py` are in `legacy/python/golden` and `tools/golden`); a war now ends only once (Rust only); the Python engine is archived in `legacy/python`. The decisions below are older.

1. **Rules during the move:** pause new simulation features (recommended), or build each in both.
2. **Languages across cores:** *settled by the ruling on intent:* communities borrow from the previous step's words and run side by side.
3. **Old saved histories:** *decided 11 December 2026:* let them go. The worlds so far are test worlds, so no converter and no backwards compatibility.
4. **Speed in the app before stage 6:** skip it (recommended), or hook the population step into Python early.

## Risks

- Comparing whole histories misses all but large mistakes. System-by-system comparison, reviews against the Python code and ported tests are the defence.
- Rule changes made in Python during the move must be copied across.
- Saved histories are Python pickles and will not open in the Rust engine (accepted, decision 3).
