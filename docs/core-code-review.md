# histsim-core code review, 2026-12-13

Seven read-only Fable reviewers read all of `core/src` (about 40,000 lines) in seven groups. Nothing was built or run, so every finding comes from reading. I spot-checked the first two "high" items and the `unescape` one in the code and they hold. The rest are the reviewers' claims and are marked unverified where they said so. "Also in Python" means the reference behaves the same.

No reviewer found a secret, token, email or personal path in the code. No reviewer found a determinism hazard: every HashMap is lookup-only and float sorts use `total_cmp`.


## Status, 13 December 2026 (after the fixes)

Everything below was worked through. Checked after the fixes: `cargo test` (the new `unescape` and recipe tests pass), and the Python-against-Rust parity tests `chronicle`, `towns`, `realms`, `culture`, `compare`, `tongues`, `replay` and `server_world` (all "the same"), plus the server tests (smoke, app, branches, town, dictionary, emblems, preview, region at 800 km and at the 2500 km maximum, sea lanes).

**Fixed:** all three high items; items 4 to 8 and 10 to 11 (panic guard on steps and jobs, save validation and `vet`, request caps and a 64-connection limit, name sanitising, society frames keyed on the frame's year, bounds-safe indexing across chronicle, culture, characters, region, world, bundle, foundations and layers, `Bundle::check` on open); duplicate constants (`EARTH_KM`) and dead code (`ruins_in`, `project_many`, `INK`); sea-lane search now worked out once per harbour; woods annals ("woods_felled", "woods_returned", "woods_taken") now told in Rust as Python tells them; mining place names now filled in (eruptions and galleries name the land); the tongues loan flag no longer set when the repair fails, and language shift reads what each won cell takes before relabelling (both in Python and Rust); `spelling` no longer panics on an unknown scheme.

**Tried and put back:** item 9 (a war ending twice). Adding an already-ended guard to `peace()` in both languages broke the realms parity test from year 2165 (a second ending is part of how the model runs: unrest and the cast of characters differ without it). It is left as the model has it, to be settled as a design choice, not a defect fix.

**Deliberately not changed** (speed only, or a design change that needs its own piece of work; none changes what a history says): the quadratic scans in characters, chronicle `spell()`/`war_on()`, per-year caches in events, the `World` clone in `changed()`, and the other performance notes; the Python-inherited quirks (ruler deed text fixed at creation, `economy` table-index panics, past-year sea lanes drawn over today's sea); the duplicated capitalise and `crc32` helpers and `save::replay` (used by one example). They stay listed below for a later pass.

**Performance pass (13 December 2026).** Profiled a 2600-year `poc` history in Rust (76 s on 24 cores) by timing each part of the year. Where the time goes: population (`peoples.step`) 29 s spread over many whole-map passes, language (`tongues.step`) 10 s (sound changes 5 s), events 7 s (mostly tables of where quakes, waves, floods and droughts are likely, rebuilt every year), looks 5.5 s (mostly the random draws), trade and economy 5 s, the rest under 3 s each. Changed: the four event tables are now worked out once for as long as the land stays as it is (checked by a stamp of the land), and the gene flow between neighbours in `looks` runs a plane to a core. Both give the same numbers (the blows, plagues, faces, systems, replay and chronicle comparisons are all "the same"); the 2600-year run went from about 76 s to 71 s. Not changed, and why: the population passes and the looks draws are already spread over the cores or must keep a fixed order of random draws, so speeding them means restructuring the stream; the language sound changes are string work with no single waste to remove; the quadratic scans in characters and chronicle cost under a second a history (0.3 s and not on the yearly path), so they are not worth the risk to parity. The review's other per-request costs (book clone, array clones, trade inputs gated to the update year, sea-lane search per harbour) were done in the first pass.

## High

1. **A failed resume spins forever** (`runner.rs:268, 313-335, 347`). `resuming` is only cleared after a successful build. If `Bundle::open`, the foundations read or `Engine::new` fails during a resume, `continue 'worlds` retries at once and never reads the channel. Result: 100% CPU, `Stop` is never seen and `close()` hangs. Fix: set `resuming = None` in both error arms. (Spot-checked.)
2. **Frames keep the year-0 ground** (`runner.rs:337-342`, `engine.rs:1003`). `ground` is built once and never refreshed. After a sundering, river move or coast change the frames still carry the old drowned and risen cells, so `views.rs:505` land change stays empty. `engine.rs:1003` compares `&self.world` with `self.base` by pointer (always unequal) and then looks only at `drowned` and `raised`, so land changed through `shape` is missed. Fix: rebuild the ground when the land changes (a land-version counter) and derive `changed` from the world. (Spot-checked: `ground` is never reassigned by `record`.)
3. **`unescape` can panic on a bad URL** (`http.rs:134-135`). It slices a `&str` by byte offset, so `%a` followed by a multibyte character panics. This runs before `catch_unwind`, so the connection thread dies without a reply. `from_str_radix` also accepts `%+4`. Fix: test for ASCII hex digits and decode from bytes. (Spot-checked.)

## Medium

4. **A panic in `step()` or a job kills the engine thread silently** (`runner.rs`). `state.playing` stays true, `error` is never set and every later call says "the history stopped". Region export runs on this thread too (`server.rs:201` via `runner.rs:392`). Fix: `catch_unwind` around step and jobs, record `state.error`, return to idle.
5. **Saves are trusted** (`runner.rs:278-285, 349`, `save.rs:52-112`, `events.rs`, `realms.rs:2820`). `year` is unbounded, so a damaged save replays toward i64::MAX with no cancel. The seed skips the 0..2^31 check. Orders, event kinds, rows, months and war targets are not range-checked, so a corrupt save can panic (`TYPES[kind]`, `w.drowned[row]`) or declare a realm's war on itself. An empty digest skips verification. A save also stores its scenario but never reads it back. Fix: cap the year, validate orders on load, reject `a == b`, verify the digest when present.
6. **Unbounded request input** (`http.rs:190, 202`, `http.rs:39`, `server.rs:198, 246`). `read_line` has no cap and there is no limit on connection threads. `float()` accepts NaN and inf, and the export radius has no upper bound. Fix: `take(MAX_HEAD)`, `is_finite`, clamp the radius.
7. **Scenario text injection** (`library.rs:783`). The world name goes raw into a TOML comment, so a newline injects lines into `scenario.toml`. Fix: strip control characters and cap the length.
8. **Society view mixes a past frame with live state** (`society.rs:26, 75-99, 132, 160`). Draws are keyed on `e.year`, not `f.year`, and community, language and dormancy come from the present. Ids index the live engine unchecked. Unverified that `frame_at` can differ from `e.year`; `server.rs:248` suggests it can.
9. **War can be ended twice** (`realms.rs:2363`, also in Python). `peace()` has no already-ended guard. A conquest of a last town writes two peace annals, and a union can end a war and then roll peace and tribute against an ended realm.
10. **Unchecked indexing on record and JSON data**:
    - `chronicle.rs` at about 20 sites: `rs[0]`, `book.realms[r]`, `book.log[c]` and others.
    - `culture.rs:1084-1097, 1232-1316, 1380-1411`: annal handlers and `load` index straight from JSON.
    - `characters.rs:576, 630, 790, 899`: `realms.owner[i]` with no length guard.
    - `region*.rs`: eruption rows, `SEA_STAGES`, `realms[rid]`, river start arrays, raster shapes.
    - `world.rs:124-279`: `World::new` panics on malformed bundles unless `Bundle::check` ran first. `App::new` never runs it.
    - `foundations.rs:130-144`: `Bloom` with `k = 0` or `m = 0`.

    Fix: `.get()` with a skip, validate on load, run `Bundle::check` on every open path.
11. **Wrong attribution of "none" ids** (`culture_words.rs:166, 169, 205`). `r.max(0)` turns -1 into realm or ruler 0. Reachable through a "converted" fact with a null ruler.
12. **Empty charge entry** (`culture.rs:262`). `MEANING_CHARGE` ends with `("", "")`, which Python lacks, so a realm or faith can draw an empty charge or kind `""` instead of `"stars"`.
13. **Cross-platform maths** (`events.rs:946, 958, 1244, 222, 1455`). `hypot` and `powi` bypass `crate::maths`, which exists so results match across systems. These feed ash-plume weights and plague spread.
14. **Region export garbles and lags**:
    - `region_text.rs:873` turns "11 deeds" into "1one deeds".
    - The alias for same-named towns is not used in map labels, language towns, faith towns, islands, rumours or `chief_town`.
    - The owner tint (`region_map.rs:125-129`) is brute force and may be very slow at 2500 km; river snapping and `goods()` are also slow. Timings unverified.
15. **Hot-path cloning**:
    - `e.book()` clones the whole annals log and is called per card (`views.rs:1153`, up to 300 per request) and per society request.
    - `bundle.rs:129 floats()` clones whole arrays about 20 times per cell click.
    - `engine.rs:379-399` builds trade and economy inputs every year though they are used every tenth year.
    - `culture_step` rebuilds JSON for everything ever, every year.
    - `characters.rs` never prunes the dead, so cost grows roughly quadratically.

    Fix: build the book once per request, borrow arrays, gate on the update year, index living people per realm.
16. **Library housekeeping** (`library.rs`): a failed second rename leaves the good bundle as `bundle.old`, the next build deletes it, two builds can start at once, a partly failed move splits worlds, `delete` proceeds after the join timeout, `encode_png` errors are swallowed, the history `.json` is written non-atomically, and Windows reserved slugs (`con`, `nul`) fail.

## Low

- **Frame and sea lanes:** sea lanes use today's sea for past years (`seapath.rs:32`, `views.rs:101`). Lanes jump across the antimeridian (`views.rs:113`). `i16` realm and faith ids wrap past 32767 (`engine.rs:1128`). `seapath.rs` allocates two all-cell vectors per lane.
- **Longitude:** accepted up to 360 though the message says -180 to 180, and the zip name uses the raw value (`region.rs:1216, 1263`).
- **Python "None" in prose:** `region_text.rs:468`, `chronicle.rs:429-452`, `characters.rs:334`.
- **Region text slips:** years can attach to the wrong faith (`region_text.rs:801`); a "muddled" rumour can be true at 50% (`region_tales.rs:342`); islands cut by row order, not size (`region_story.rs:138`); placeholders treated as a shared name (`region.rs:741, 834`).
- **Loan bug** (`tongues.rs:1282-1349`, also in Python): if repair of a borrowed word fails, `loan` and `donor` stay set and a native coinage is logged as a borrowing. Also `shift` drops cells won twice (`tongues.rs:797`).
- **Panics on data that is fine today:** cyclic recipes in `wider.rs`, `panic!` on an unknown spelling scheme (`spelling.rs:789`), string lookups that panic on unknown names, `lex[1..len-1]`, `rows == 0` divisions, `acos` without a lower clamp (NaN), `seed.abs()` on `i64::MIN`, `move_party` with `src == dst`, `partial_cmp` sorts with NaN, `great_circle` near antipodes.
- **Loops that rely on scenario validation:** `generation == 0` (`wider.rs:279`), lifespan ≤ 0 (`realms.rs:1214`), `folk.span * m.span` (`realms.rs:2428`), `deg` near 0 (`society.rs:75`).
- **Draw-key collisions:** `raids.rs:223` above 16 species, `tongues.rs:1222, 1398` at very large counts.
- **Inherited from Python:** war prefilter bound ignores the feud multiplier (`realms.rs:1895`); ruler deed text frozen at creation (`characters.rs:548`); `year % N` truncation for negative years.
- **Runner and library:** a `trigger` in the past replies Ok before any check (`runner.rs:456`); `save()` rereads the scenario file from disk; `open_world` closes the current world before the new one opens (`server.rs:74`); the app caches a failed `foundations.json` read forever (`app.rs:197`); the argument parser turns a bad port into 8770 and `--app <folder> <library>` misreads the library as the port.
- **Possibly unfinished:** mining and woods name closures return None, so every hold is "an unnamed height" (`engine.rs:362, 438, 869`).
- **Dead and duplicated code:** `crc32` (twice), `EARTH_KM` (five files), `strip_nulls`, MARKS/HUES, five capitalise helpers, two intelligibility copies in `tongues.rs`, `COMPLEMENT` in two files, `PERSON_PARTS`, `Harvest` versus `Events::ratios`, `project_many`, `years_word`, `fine`, `covering`, and others.

## Suggested order

1. Items 1, 2, 3 (small, clear fixes).
2. Items 4 and 5 (robustness: catch panics, validate saves), then 6 and 7.
3. Item 10 (`.get()` sweep, `Bundle::check` everywhere) and 11, 12.
4. Items 13, 14, 15 (parity and speed) once the above are done.
5. Items 8, 9 and the Python-inherited ones: decide whether to fix in both implementations.
