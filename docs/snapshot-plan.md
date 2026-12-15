# Plan: saves that hold state (checkpoints)

Status (15 December 2026): phases 0, 1 and 3 done, phase 2 dropped. Follows the short-term open/save fixes (`docs/reports/open-save-investigation.md`).

- **Phase 0 (spike):** done; see `docs/reports/snapshot-spike.md`.
- **Phase 1:** done. A hand-written `Snap`/`Restore` trait with macros (`core/src/snap.rs`), save format 2 (recipe plus deflated `.state`), opening from state with a fall back to replay, one snapshot per save, a choice of save kind in the UI with an explanation, round-trip tests on six worlds (`core/tests/state_roundtrip.rs`) and open tests (`core/tests/loading.rs`). A year-6000 history opens in about 4 s instead of about 16 minutes; the state is 98 MB deflated there.
- **Phase 2 (checkpoints): dropped** by the user's decision ("no checkpoints"). Going back or branching from a past year still plays from year 0. Instead a state save keeps a summary of every recorded year (`past`), so the charts of an opened state reach back to year 0; maps exist only for year 0 and the saved year (all frames would be about 55 MB deflated more).
- **Phase 3:** tests, `docs/reference/save-format.md`, the journal and the report are done. Repackaging is the orchestrator's.
- **Decisions taken:** files may be tens of MB, and the user chooses between the two kinds; no checkpoints; hand-written trait and macros. The bit-for-bit question is answered by the tests: a loaded engine equals a straight run in every field.
- **Open:** the size (the borrowings log is 44 MB of the 274 MB raw state at year 6000), a faster Autosave (about 6 s at year 6000), maps for past years, the Tauri window not tested with the save kinds.

## The problem

A save (`core/src/save.rs`, format 1) is a recipe: scenario text, seed, orders, year, and a digest. Opening it plays the history again from year 0 on the engine thread. For the user's 'Year 6000' save that takes about 15 minutes (13 years a second early on, 3.4 late) and about 2 GB for the 121 kept frames. Branching and going back (`runner.rs`, about 232-262) replay from year 0 the same way. The short-term fixes keep the app responsive during the replay and show progress; they do not shorten it.

## What the code looks like (so the plan is honest about the work)

- `Engine` (`core/src/engine.rs:53`) has about 25 parts and about 100 structs below them (`peoples`, `tongues`, `events`, `realms`, `settlements`, `economy`, `trade`, `seafaring`, `climate`, `hazards`, `mining`, `raids`, `disease`, `culture`, `looks`, `magic`, `woods`, `landchange`, ...). It derives neither `Clone` nor serde. `Cargo.toml` has only `serde_json`, `toml`, `rayon`, `libm`, `png`; `serde` and `serde_derive` 1.0.230 are already in the cargo cache and `Cargo.lock`, so derive works offline.
- Random draws are **stateless**: `Stream::new(seed, system, year, thing)` (`rng.rs:44`) is keyed, not carried forward, so there is almost no generator state to save. This is the main reason the work is feasible. Verify it (one grep and a read of each part) before relying on it; `region_tales.rs` holds a `Stream` field but is a drawing, not history.
- Parts that are pure functions of (scenario, seed, bundle) can be rebuilt by `Engine::new` and need not be saved: `base`, `bundle`, the initial `world`, `magic`, `woods`, `lanes`, the `shape`. Only the dynamic state (what changes year to year) goes in the snapshot. `book_cache`, `log_values` and frames are caches and are rebuilt.
- `Tongues<'a>` borrows the library; the borrow is rebuilt on load.

## Design

1. **State snapshot of the dynamic engine state**, one per checkpoint year, in a binary form (little-endian, length-prefixed; a hand-written writer/reader per part or `serde` derive plus a compact binary serialiser; choose in the spike). Floats are stored as raw bits: no decimal round trip. Compressed with the `flate2` already in the tree (or none if the spike shows it is not needed).
2. **Checkpoints, not one snapshot.** A save holds a snapshot at the saved year and also every N years (start with 500). Opening lands on the saved year at once. Going back, branching and the viewer's year scrubbing replay from the nearest earlier checkpoint (at most N years) instead of year 0. This also repairs branch/back, which is slow for the same reason.
3. **Frames.** The viewer needs frames for past years. Do not store frames in the save (each is about 4-8 MB). Store them lazily: on open, build the frame at the saved year from the snapshot; frames for other years are made on demand by replaying from the nearest checkpoint, with a small cache (keep memory well under today's 2 GB).
4. **Format and safety.** Format 2 with a version number; format 1 saves still open by replay (kept as the fallback, including the short-term "still loading" behaviour). A snapshot is checked on load: the digest of the loaded state equals the digest recorded at save time, and (in tests) so does a run on from it. A snapshot from a different engine build is refused and the save replays instead (record an engine-state version number that is bumped when any saved part changes shape).
5. **Determinism rule.** Loading a snapshot at year N and running to year M must give a byte-identical state to a straight run from year 0 to M. That is the acceptance test, for several worlds and seeds, with orders given before and after N.

## Phases

- **Phase 0, spike (about 1-2 days).** Verify the stateless-random claim. Pick the dynamic fields of each part. Write a throwaway serialiser for two or three parts and measure: snapshot size at year 6000 on the user's world, write and read time. Report size, time and the list of parts and any that look awkward (borrows, `RefCell`, `Arc`, lazily built tables). Decide the serialiser. **Stop and report to the user before phase 1.**
- **Phase 1 (about 1 week).** Write and read every part; the engine-state version; the round-trip test (snapshot at N, load, run to M, compare the full state with a straight run) on at least four worlds; the digest check; format 2 file with one snapshot at the saved year; open uses it; format 1 still works.
- **Phase 2 (about 2-3 days).** Checkpoints every N years; branch, back and year scrubbing start from the nearest checkpoint; lazy frames with a small cache; save size and open time measured on the 6000-year world.
- **Phase 3 (about 1-2 days).** Tests and docs: the save format described in `docs/reference/`, the journal, and `docs/reports/open-save-investigation.md` status. Repackage is done by the orchestrator, not the session.

## Risks

- **Silent drift.** A field missed in the writer makes a loaded history differ later. The acceptance test and a per-part "state hash" that covers every saved field (not only today's `fingerprint`, which covers part of the state) are the defence; add a test that fails when a struct gains a field the writer does not list (for example by exhaustive destructuring in each writer).
- **Format churn.** Every later engine change touches the writer. The version number plus replay fallback keeps old saves usable; say so in `CLAUDE.md` guidance for engine work.
- **Size.** Estimated 10-60 MB raw at year 6000 (not measured). Checkpoints every 500 years multiply it; compression and sparse checkpoints (fewer late) are the levers. The spike decides.
- **Threading.** The engine uses rayon; the snapshot must be taken between years, from the engine thread.

## Decisions for the user (after the spike)

- Checkpoint spacing and whether the file may be tens of MB (a world's save currently is 5 KB).
- Whether a loaded history may differ in floating-point bits from a replayed one (the plan assumes not, and tests for it).

## Not in scope

Frames in the save; migrating old format 1 saves to format 2 automatically (opening one by replay and saving again makes a format 2 file); changing what the simulation computes.
