# Opening and saving long histories: investigation

15 December 2026, at git HEAD 993585c. This covers three things the user reported: opening a save replays the whole history, Save and Close is slow, and drawing hung at year 501. This was an investigation only, and no code was changed. The measurements used a copy of world `testearthdeux` and its save "Year 6000", in a scratch `HISTSIM_HOME`. They were run on the release `histsim-server.exe` built from HEAD.

## Measurements

| What | Result |
|---|---|
| Size of the save file (`.hist`) | 4,954 bytes. It holds the scenario text, the seed, the orders (none here), the year and a digest. |
| Replay of "Year 6000" through `history_load` | 990 s (16.5 min) while two other histsim servers were running. Years 0-2000 took 150 s, 2000-3000 took 130 s, 3000-4000 took 185 s, 4000-5000 took 225 s and 5000-6000 took 295 s. The digest matched. |
| Server memory during replay | 0.52 GB at start, 1.0 GB at year 1500, about 2.0 GB at year 6000 (121 frames kept). |
| `/api/history/network`, sent 22 s into the replay | answered after 964 s, at the end of the replay |
| `history_save` (auto), sent 33 s into the replay | answered after 953 s, at the end of the replay |
| `history_save` after the replay finished, three times | 237, 231 and 252 ms |
| `/api/app/close` after the replay | 2.3 s |

## A. What a save is, and why opening replays the whole history

**Finding:** a save is a replay recipe, not the state of the history. `core/src/save.rs:1-7` says so outright: *"A save holds what a history was made from, not what it became"*. `save()` (`save.rs:82-92`) writes the format, the engine version, the scenario text, the seed, the year, the orders and a fingerprint. Opening it goes like this:

1. `app.rs:147-152` (`history_load`) calls `Runner::resume` (`runner.rs:201-208`). That sends `{"action":"resume"}`, which is answered at once.
2. The engine thread goes back to the top of its `'worlds` loop (`runner.rs:501-510` and `611-619`). It reloads the bundle and library and builds a fresh `Engine::new`. Then `runner.rs:374-381` steps from year 0 to the saved year, recording a frame into the shared `frames` map every `snapshot_every` (50) years and updating `state.year` each year. It checks the fingerprint at the end (`runner.rs:385-388`).
3. While this runs, `status.starting` is true and frames keep appearing. The realm map (`web/atlas.js:1714`) polls every 2 s while `starting` is true and follows the latest frame (`atlas.js:895-901`), so the user watches the history being drawn again from year 0. The world viewer's caption says "Founding the first peoples…" for all of it (`web/history.js:73`), and nothing says it is loading a save or how far it has got.

So nothing is broken here: the format was built to work this way. Snapshots were left for later (`save.rs:7`, `docs/server-plan.md:14`). The Python engine kept saved states every 250 years, and the Rust port dropped them. Branching and going back replay from year 0 for the same reason (`runner.rs:232-262`).

**What a fix needs.** The engine (`engine.rs:53-95`) holds about 25 parts: peoples, settlements, realms with their annals and characters, tongues, culture, economy, trade, seafaring, disease, climate, hazards, land change, raids, woods, looks, magic and events, plus each part's RNG state. None of them derives `Serialize`, and `Engine` is not `Clone`. It borrows `Scenario`, `Bundle`, `World` and `Library` (`Engine<'a>`, `Tongues<'a>`). A snapshot needs serde (or hand-written) serialisation of every owned field and a rebuilt set of borrowed references when it is loaded. It also needs a test: run to year N, snapshot, load, run to year M, and compare the fingerprint with a straight run. A weak point is that the fingerprint (`save.rs:19-34`) covers only part of the state.

Size: the world has 160,001 cells, of which about 20,000 are history cells. My estimate is 10-60 MB of state at year 6000, mostly annals, characters and per-cell arrays. Compressed it would be a few MB. I did not measure this.

Options:

1. **State snapshot in the save (recommended for the long term).** Write the full engine state at the saved year next to the recipe, and keep the recipe as a fallback and for verifying. Opening then takes seconds. Frames of earlier years would be missing, so the timeline starts at the saved year unless frames are saved too. Each frame is about 4-8 MB, judging by the memory growth above, which makes 0.5-1 GB for 121 frames. That is too big, so save sparse frames or none. Effort: 1-2 weeks, most of it adding serde derives across about 35 files and the determinism test. Risks: every later change to an engine part changes the format (the reason `save.rs` avoided this), so the format needs a version number and the replay kept as a fallback. Floating-point and RNG state must come back bit-exact, or histories diverge after loading. Iteration order of hash maps, if any part uses them, could also break determinism.
2. **Checkpoints every K years (for example 500), in memory and optionally in the save.** The same serialisation work as option 1. It also makes rewind and branch fast.
3. **Short-term fix with no format change (hours, do this now):** keep the replay but make it behave:
   - keep the recorded frames private during the replay and publish them once at the end, so the map does not redraw every frame;
   - show "Loading saved history: year X of Y" with a progress bar, using `state.year`;
   - drain the message channel between steps during the replay (see C), so other requests do not hang;
   - let Stop cancel the replay (see B).

## B. Why Save and Close is slow

**Finding:** the save itself is cheap: 0.23-0.25 s to serialise and write about 5 KB, and closing the world takes 2.3 s. It is slow when the history is still being replayed (or branched), because both steps go through the engine thread, which reads no messages during a replay.

- `Runner::save` → `ask` (`runner.rs:195-198`, `117-124`) sends a job on the channel and waits for the answer. The replay loop at `runner.rs:375-381` (and the branch replay at `runner.rs:566-600`) never reads the channel, so the save waits for the whole replay. Measured: **953 s** for a save sent 33 s after opening, against 0.24 s once the replay was done.
- `/api/app/close` → `close_world` → `Runner::close` (`server.rs:96-101`, `runner.rs:210-215`) sends `Stop` and then `join`s the thread. `Stop` is also unread until the replay ends, so closing waits for it as well.
- The window (`desktop/src-tauri/src/main.rs:84-123`) hides itself first, then asks `history_save` with a 600 s read timeout (`engine.rs:99`). If the replay is still going, the window is hidden and the process lingers for up to 10 minutes. After that it reports "could not be saved" or saves late. On this machine a full replay takes 10-16 minutes, longer than the timeout.
- Every leave also saves a duplicate Autosave. `savedYear` is set only by the manual save button (`history.js:5`, `1087`), so after a load `status.year !== savedYear` is always true. "Saving and closing…" (`history.js:1072-1077`) and the window close always save again, even when nothing changed. The `pagehide` handler (`history.js:1064-1067`) then fires one more save after the world has been closed, which fails without anyone seeing it. These cost little once the replay is done, but they are the reason a close made soon after opening waits.

**Verdict:** this is a bug, in that the save and stop are blocked behind the replay. It is not the cost of saving. My confidence is high (measured).

**Fix (about half a day):**

- In the replay loops (`runner.rs:375-381`, `248-253` for forks), call `rx.try_recv()` every step or every few steps. Answer `Ask` and `Other` with a quick 503 "still loading the saved history", and on `Stop` return at once. Better still, answer a save request during a replay from the save being loaded, which is already in hand as `orders`, `year` and `digest`.
- In `history.js`, set `savedYear` to the loaded save's year after `history_load`, and do not autosave when nothing has moved since. Drop the `pagehide` save when `leave()` has already saved.
- In `main.rs`, skip the autosave when `status.starting` is true, because the save being loaded is already on disk. Show a "saving…" window rather than hiding first.

## C. Drawing hung at year 501

**Reproduced** in the built-in browser. I opened the scratch copy from the start page ("Carries on Autosave"), as the user would. The realm map's year label moved 149 → 224 → 298 → 372 → 444 → 469 and then **froze at "Year 469 (now)", "Drawing…"** about 30 s in. The server's own status meanwhile went past year 604 and kept going. The network log showed every `/api/history/network` request still pending, and from that point every new `/api/history/status` request stayed pending too. The exact year depends on how fast the machine replays; 501 for the user fits.

**Cause:** the browser runs out of connections behind requests that the engine thread will not answer until the replay ends.

1. `/api/history/network` (`server.rs:311-314`) and `/api/history/marks`, `events` and others call `runner.ask`, which waits for the engine thread. That thread does not read messages during the replay (B), so each such request hangs for the rest of the replay (measured: 964 s).
2. The realm map polls `refreshStatus` every 2 s while `starting` is true (`atlas.js:1714`). It has no in-flight guard, and each poll starts `loadYear` (`atlas.js:904-937`) with a fresh `/network` request. The world viewer underneath (`history.js:150-159`) holds one more `/network`.
3. The HTTP server has no limit that matters here (64 connections, one thread each; `http.rs:190`). Chromium/WebView2, however, allows **6 connections per host** on HTTP/1.1. After about 6 hung `/network` requests, about 12 s of polling, every later request is queued in the browser, including `/api/history/status`. The year label stops changing and the map stays on "Drawing…" until the replay ends, 10-16 minutes later.

It is not a panic, a deadlock, memory or a heavy draw. Region map, town plans and icon thinning do not come into it, because the hang happens before any of those are drawn and none of their requests are made. Confidence: high.

I did not watch the page recover after the replay. By the code, the queued `network` asks should all be answered when the replay ends and the page should then catch up. If the user closed or left during the freeze, B follows: the close waited for the replay.

**Fix:**

- The B fix covers most of it: answer quickly during a replay instead of hanging.
- In `atlas.js`, add an in-flight guard like `history.js`'s `busy`, and do not call `loadYear` while `status.starting` is true. Instead show "Loading saved history: year X of Y" and draw once when it ends.

About 1-2 hours on top of B.

## Also noticed

- Memory grows to about 2 GB at year 6000. Frames are kept for all 121 recorded years, plus the engine. Two servers running at once, or another heavy program, could explain the out-of-memory error reported at about year 5000. I did not reproduce that. Keeping fewer frames for very long histories (for example every 100 years past 2000) would roughly halve it.
- Each replay year gets slower as the history grows: 13 years a second over years 0-2000 and 3.4 years a second over years 5000-6000. A full load of a 6000-year history takes 10-16 minutes on this machine, so snapshots (A, option 1) are the only real cure for the wait.

## Not verified

- The size of a state snapshot (estimated, not measured).
- That the page recovers by itself once the replay ends.
- The out-of-memory error at about year 5000.
- The packaged `engine-build` engine itself. I tested the HEAD build. The save replayed to the same digest under it, so it behaves the same.
- The Tauri window's close path. It was read, not run; its timing follows from the measured `history_save` behaviour.

## Status: short-term fixes (15 December 2026)

Done, with the save format unchanged and nothing the replay computes changed:

- **Engine (`core/src/runner.rs`, `http.rs`).** The replay of a save and the replay for a branch or going back read the request channel between years. A question for the engine (save, `/network`, marks, events and so on) is answered at once with HTTP 503 and `{"error":"still loading the saved history","loading":true,"year":Y,"to":T}`. A save asked for during a replay is refused with that 503 rather than made from the recipe in hand: the save being opened is already on disk, so nothing is lost, and a second save of an unfinished history would be a worse copy. Stop returns at once, so closing cancels the replay; `Runner::close` waits at most 5 s for the thread. `/api/history/status` has a new `loading` field (`{year, to, what: "open"|"branch"}`, null otherwise).
- **Frames.** A save being opened records its frames into a private map and publishes them in one step when it reaches the saved year, so `frames`/`series` stay empty while it loads and nothing is redrawn. The same frames are kept as before (the final timeline is unchanged), so memory does not grow.
- **Web.** `atlas.js` and `history.js` show "Loading saved history: year X of Y" with a progress bar (`#loadBar`) and ask for no year while loading. `refreshStatus` and `loadYear` in `atlas.js` never have two requests of the same kind out at once (a call meanwhile re-runs when the first ends). A 503 "still loading" is a state, not an error. A history opened from a save counts as saved (`savedYear`), so Save and Close does not write a duplicate Autosave; the `pagehide` save is skipped once `leave()` has closed the world or while loading.
- **Window (`desktop/src-tauri`).** No autosave while the history is loading (the save it comes from is on disk); the engine request timeout is 30 s instead of 600 s.
- **Test:** `core/tests/loading.rs` (a short history opened from a save answers 503 with the target year, shows no frames, then lands on its year with the same digest; Stop during a replay returns in under 3 s).

Measured on the scratch copy of `testearthdeux`, "Year 6000" (release build, one server): see the journal entry for the table. The wait for the full replay (10-16 minutes) is unchanged; only the snapshot work (option 1) removes it.

Still open: state snapshots (A, option 1), thinning frames for very long histories, and the replay's slowdown with age.

## Status: long-term fix, saves that hold state (15 December 2026)

Done (`docs/snapshot-plan.md`, `docs/reports/snapshot-spike.md`, `docs/reference/save-format.md`). Option 1 of the cure is built as save format 2: the recipe plus the engine's state, so a history opens by reading it instead of playing it. Measured on `testearthdeux` at year 6000: the state is 274 MB raw and 98 MB deflated, reads and checks in about 4 s (against 10-16 minutes of replay), and a loaded engine equals a straight run in every field (earlier marks, 500 to 3000, likewise). The user chooses between a state save and a recipe save when saving; the recipe stays small and slow to open, and a state that will not load falls back to replay. The size of a state, listed above as not measured, is now measured.

Not done: checkpoints (decided against, so going back or branching replays from year 0), thinning frames for very long histories (memory is unchanged by this work), the out-of-memory error at about year 5000 (not reproduced), the replay's slowdown with age (it still applies to a recipe save), and the Tauri window's close path with the new save kinds (not run).
