# Snapshot spike (phase 0): what a saved state would hold

15 December 2026, at git HEAD 5d91f26 (plan: `docs/snapshot-plan.md`). The spike is throwaway and lives outside the repo's source tree: a copy of `core/` with `#[derive(serde::Serialize)]` added to every struct and enum in the engine's parts (`snapshot-spike/derive.py`), a few `#[serde(skip)]`, and one example program (`snapshot-spike/spike.rs`) with a compact binary serde serialiser (varints, floats as raw bits). Nothing in `core/` was changed; save format 1 is untouched. Measured on a scratch copy of `testearthdeux` (seed 1), release build, run straight from year 0 to 6000 in 17.5 minutes (1056 s, with another run in parallel). Logs: `snapshot-spike/parts6000.log` (size per part at 100, 500, 1000, 2000 ... 6000) and `snapshot-spike/dyn6000.log` (which fields changed).

## 1. Random draws are stateless: confirmed

Every random source in the engine is `Stream::new(seed, system, year, thing)` or `Draws::new(seed, system, year, salt)` (`rng.rs`), keyed and made where it is used. The 32 `Stream::new` calls are all local variables (characters, looks, peoples, tongues, wider); no engine struct has a `Stream` or `Draws` field. The only struct holding a `Stream` is `region_tales.rs`'s `Rumours`, a drawing. So there is no generator state to save, and a loaded engine draws exactly what a replayed one would. (Hash map iteration order is the other determinism risk: see section 4.)

## 2. A plain derive covers nearly the whole engine

After adding the derive to about 170 types in 36 files, the whole `Engine` serialised after skipping only: `scenario`, `bundle` and `base` (borrows, rebuilt by `Engine::new`), `book_cache` (a cache), `Peoples.pool` (the rayon pool) and `Tongues.kit` (see below). Every other part, including `Realms`, `Culture`, `Economy` and `Tongues`, has no structural obstacle to being written. The `Minds`, `Env`, `Now`, `Felled` and `disease::Realms` types (borrowed slices and closures) are per-year views, not state, and are not saved.

## 3. Size and time at year 6000

Everything the engine holds, written naively (static tables included), in binary form, one thread:

| Year | Raw | Deflated (fast) | Write, all parts |
|---|---|---|---|
| 100 | 303 MB | 94 MB | 1.5 s |
| 1000 | 321 MB | 105 MB | 1.4 s |
| 3000 | 347 MB | 118 MB | 1.8 s |
| 6000 | 509 MB | 188 MB | 3.3 s |

Most of that is not history. Comparing the bytes of each leaf field at year 100 and later, 260 MB of the 303 MB at year 100 is fields that never changed (per-cell tables copied from the bundle: the `World` copy 42 MB (and a second copy inside `Culture`, 42 MB), `Economy.suit`/`price` 83 MB, `Land` 20 MB, `Looks`, `Trade`, `Mining`, `LandChange`, `Climate`). `Engine::new` rebuilds those from the scenario and bundle. At year 6000, 323 MB of leaf fields differ from year 100 and 150 MB do not. The changed 323 MB is not all state either: some of it is derived from the history so far (`World.capacity`, `Land.best`, `Land.contact_e/move_e`, `Trade.cost`, `Edge.km/travel`, which change with land change and climate) and would be rebuilt rather than saved, if rebuilding is deterministic (to be tested in phase 1).

**What grows is the tongues.** `Tongues` is 8 MB raw at year 100, 11 MB at 500 and **177 MB at 6000 (80 MB deflated)**, of the 509 MB total. The big pieces at year 6000:

| Field | Raw | What it is |
|---|---|---|
| `Tongues.loan_log` | 80 MB | every borrowing ever, `[i64; 8]` per row, append only |
| `Tongues.snapshot` | 22 MB | dead languages as last spoken |
| `Tongues.born_words` | 19 MB | each language's words when it was born |
| `Speech.lex` + `adopted`, `loan`, `roots` | 26 MB | living lexicons |
| `Tongues.distances` | 10 MB | a cache (HashMap), can be dropped |
| `Looks.avg` and `hue` | 25 MB | per-cell, deflates to 6 MB |

The rest is smaller: `Realms` 22 MB (7.8 deflated), `Peoples` 39 MB (18 deflated, much of it derived `Land`), `Events` 4.9 MB, `Settlements` 3.3 MB.

**Estimate of a real snapshot at year 6000** (static tables left out, caches dropped, derived tables rebuilt): roughly 120-200 MB raw and 40-70 MB deflated with `loan_log` stored plainly; the log alone is about a quarter to a third of it. Stored column by column with deltas (years rise, languages and meanings repeat), `loan_log` should shrink several times over, which would bring a year-6000 snapshot to about 30-50 MB deflated. At year 1000 it is a fraction of that (the changed leaf fields are 127 MB raw at year 1000 against 323 MB at 6000). These are estimates built from the measurements above, not a measured snapshot. A save file is 5 KB today.

**Time.** Writing all parts takes 1.5-3.3 s at year 6000 on one thread (about 2 s for the saved subset). Deflating about 150-300 MB takes a few seconds more; I did not time it. **Reading was not measured**: the spike has no deserialiser. I expect it to cost about the same as writing plus allocation, so an open of a year-6000 snapshot should take around 5-15 s (against about 15 minutes by replay today). That needs the real reader to confirm. The engine process itself held about 2.2 GB at year 6000 in the spike (no frames kept).

## 4. Awkward parts

1. **`Tongues<'a>` and `Kit`.** `Kit` holds a `&Library` and the `Foundation`s, which `Tongues` makes while it runs (`tongues.rs:369`, by name) and which carry caches (`RefCell` memo tables, a `OnceCell`). Save the foundation names; rebuild the rest.
2. **`&'static str` fields**: `Event.origin` and `why` (`events.rs:246, 298`), `Raids.motive`, `Culture.land`, `local`, `dyes`, `have`. Writing them is fine; reading needs a table that maps the text back to the static string.
3. **`serde_json::Value` fields**: `Event.causes` and `effects`, `Events.follow`, `Culture.arms` and `signs`, plus the cache `Engine.log_values`. A binary derive cannot read a `Value` back (it needs a self-describing format), so store them as JSON text or as typed fields. Number types must survive exactly (the engine compares integers and floats).
4. **`HashMap` / `HashSet` state**: `events.feet` (with `Rc<Foot>`, so shared pointers become copies), `trade.found`, `tongues.coined`, `rows`, `distances`, `wider.loans/chains/made`, `culture.dyes/have`, `realms.path`, `seapath.reached` (a `RefCell<Rc<..>>` cache). Write them sorted, so the file is the same each time; drop the pure caches (`distances`, `coined`, `reached`).
5. **Derived but history-dependent tables** (the `World` after land change, `Land.*`, `Trade.cost`, `Edge`): whether to save them or rebuild them is a per-field decision, and the round-trip test decides it.
6. **`Peoples.pool`** (a rayon `ThreadPool`) and `Option::take` use: `None` only during a step; snapshots are taken between years, so it is always `Some`.
7. **`Engine::new` itself** also builds the initial state of the dynamic parts (founding peoples, languages). On load those must be overwritten in place, not constructed: see the serialiser decision.
8. Float and integer widths (`f32` in `Culture.rows`, `Land`; `i8`, `i32` per-place tables) are written as raw bits, so no rounding.

## 5. Serialiser decision

**Recommendation: a small hand-written snapshot trait with a macro, not serde derive.** Reasons:

- Serde derive was the quickest way to see that everything can be written, and it would write a snapshot with no work. But reading is the problem: a derived `Deserialize` builds a new value, and about half the engine is rebuilt by `Engine::new` (borrowed `Bundle`, `Library`, closures-free but table-heavy static fields). A `#[serde(skip)]` field needs a `Default` that these types do not have, and serde's in-place deserialisation is not stable. We want "build the engine as usual, then overwrite the dynamic fields".
- A `Snap` trait (impls for integers, floats as bits, `Vec`, arrays, `Option`, tuples, `BTreeMap`, `String`, and the few `&'static str` and `Value` cases) plus a `snap!` macro per struct, listing its fields as either saved or rebuilt, gives that. The macro can destructure the struct exhaustively (`let Self { a, b, c } = self;`), so a field added later without a decision is a compile error. That answers the plan's "silent drift" risk directly, which derive would hide (a new field would just be written, or silently skipped).
- The binary writer in the spike (about 100 lines) is most of the writer side already; the reader is symmetric.

Format: little-endian, varints for counts and integers, floats as raw bits, per-part length prefix (so a part can be skipped or checked), one deflate over the whole. Long append-only logs (`loan_log`, annals) written column by column.

## 6. What this means for the plan

- Phase 1 stays about a week, but the size findings change phase 2: **a checkpoint every 500 years holding 30-70 MB each is too much for a save file** (12 checkpoints is hundreds of MB). Options: keep intermediate checkpoints only in memory (or a cache folder) during a session, and save one snapshot at the saved year; or write append-only logs once and the other state per checkpoint; or save checkpoints sparsely and late.
- Add to phase 1: a compact encoding of `loan_log` and of the dead-language data.
- The determinism test must run to at least 1000 years after loading, because the tongues are where state is largest and richest.

## Decisions for the user

1. **File size.** Is a save of about 30-70 MB at year 6000 (a few MB at year 500, tens of MB at 2000) acceptable? A save is 5 KB now. The levers are the loan log encoding and leaving derived tables out.
2. **Checkpoints.** One snapshot per save (opens fast; going back and branching still replay from year 0), or checkpoints as well (fast back and branch, much larger files, or kept in memory only)?
3. **Serialiser**: the hand-written trait and macro recommended above, or serde derive with a custom in-place reader (more risk, less typing).

## Not verified

- No snapshot was read back; load time and the digest of a loaded state are estimates.
- The classification of "derived" against "saved" fields is by changed-bytes only, not by reading each part's code.
- Deflate time, and compression of the compact `loan_log` encoding (estimated).
- Other worlds and seeds: one world only, and `testearthdeux` has no player orders.

## Status: phase 1 done (15 December 2026)

Decisions taken by the user: a save may be tens of MB, and the user chooses between the two kinds (state and recipe) with the difference explained; no checkpoints; the hand-written trait and macro.

Built: `core/src/snap.rs` (`Snap`, `Restore`, `snap_struct!`, `snap_part!`: every field of every stateful struct is listed as saved, kept, land-dependent or skipped, with no `..`, so a new field does not compile until it is placed); `Engine::state_save/state_load/state_all`; save format 2 (the format 1 recipe plus `<id>.state`, deflated at level 3); opening from the state with a fall back to playing the history again if the state is of another `STATE_VERSION`, damaged, or reaches another digest; `kind` on `history_save` and a choice with explanation on the world viewer and realm map; the saved list says which kind each save is. Documented in `docs/reference/save-format.md` and `CLAUDE.md`.

**Measured on the user's `testearthdeux` (seed 1, straight run from year 0), release build, one thread:**

| Year | State raw | Deflated (level 3, about 4.5 s at year 6000) | Write | Inflate + read + `Engine::new` | Same as the straight run |
|---|---|---|---|---|---|
| 500 | 139 MB | 44 MB (level 1) | 0.1 s | 1.2 s | yes |
| 1000 | 150 MB | 53 MB (level 1) | 0.2 s | 1.4 s | yes |
| 3000 | 166 MB | 62 MB (level 1) | 0.2 s | 1.1 s | yes |
| 6000 | 274 MB | 98 MB (level 3; 111 MB at level 1; 96 MB at 9) | 0.8 s | about 3 s | yes |

"Same as the straight run" is a byte comparison of every field of the loaded engine with the engine that was saved (`Engine::state_all`, which covers the fields made again as well as the saved ones). So a year-6000 save, which took about 16 minutes to open, now opens in about 4 s (state read and checked), and writing it takes about 6 s (write plus deflate). The size is above the 30-70 MB the spike estimated: the borrowings log is 44 MB of the 274 MB at year 6000 even written column by column, `tongues.living` 19 MB, `snapshot` 15 MB, `born_words` 10 MB. A short history is much smaller (38 MB at year 400 with this world's land change).

Tests: `tests/state_roundtrip.rs` (six worlds, four with land change, orders given before and after the save; each loads at year N, runs on, and compares every field with a straight run), `tests/loading.rs` (the open from state takes 0.4 s at year 400, plays on to the same digest, and a damaged state falls back to replay), unit tests of the byte format. `cargo test --release` passes.

Found on the way: the first version of the tongues part kept three tables (`land_marks`, `weight_all`, `easy_all`) that `reland` rewrites, which the comparison caught on the user's world, not on the six test worlds (their land did not change in that way, or not yet). They are now land-dependent fields. That is why the comparison runs on real worlds of every length.

Frames (measured 15 December 2026 with `examples/frame_size.rs`): all 121 frames of a 6000-year history are 564 MB raw, about 55 MB deflated (4-5 MB each, mostly per-row arrays), too much to add to every save. A save with state therefore holds only the summary of each recorded year (`past`, a few KB in the `.hist`), and an opened state shows charts back to year 0 with maps only for year 0 and the saved year. Tested in `tests/loading.rs`.

Still open: the size at long histories (the borrowings log and the dead languages are the levers; the log is the same shape as the annals and could be thinned or stored once and shared by checkpoints); going back and branching still replay from year 0 (no checkpoints, by decision); the past frames of an opened state (only year 0 and the saved year are there, so the timeline has two points until the history is played on); `STATE_VERSION` must be bumped by hand when a part's saved fields change in meaning (a new field is caught by the compiler); the window's Autosave takes about 6 s at year 6000 because it is with state.
