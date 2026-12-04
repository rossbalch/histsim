# Agent journal

Newest entries at the bottom. Times are not recorded; entries are in order.

## 4 December 2026

**M0** (world bundle, scenario file, viewer) built, reviewed and committed as `ba643c8`. Details in `m0-notes.md`. An Opus agent built the exporter, a second reviewed it.

**M1 started** on the user's "Yes, start M1". Design contract in `m1-design.md`. The main session wrote the shared ground (`sim/world.py`, `sim/rng.py`), the engine, the play controls and the language panels. Two Opus agents build `sim/peoples.py` and `sim/tongues.py` in parallel.

- PanPhon (named in the plan) was not installed: a small sound table of our own avoids another download.
- Peoples agent reported: farming front about 0.5 to 1.1 km a year, deterministic, 17 ms a year on `poc`.
- First joint run to year 1,000 worked: 7 languages, first hearth.

**Overnight instruction from the user**, in their words: "I'm going to bed now, once M1 is finished, please continue with M2, and M3, update the agent journal (or start one if you haven't already), then you can present a report on your progress and present any fine tuning choices."

How this is being read:
- Finish M1, then build M2 (event log, magic field, eruption, curse winter, wild surge, trigger, rewind, branch) and M3 (settlements, trade, borrowing, drought, plague).
- Heavier subagents (Opus) are used where they improve results, as allowed earlier.
- No commits, pushes or downloads: none were asked for or approved. Work stays uncommitted until the user says.
- Choices that are the user's are made with a sensible default, written down here and listed in the morning report.

**M1 integrated.** Both agents finished. 32 tests pass. Full 4,000-year runs (seed 1): `poc` 152 s, ending with 49 million people, 230 languages, 10 hearths, 77 % farming; `second` 52 s, 33 million, 151 languages, 5 hearths. The viewer was checked live (play, language map, word table, family list). Fixed one viewer bug: the map did not switch to the history layer after the first Play.

Known weak spots from the agents: forest folk end with only 2 languages (300-year lives slow change); language count still rising at the end; the 25-yearly language step reaches about 1 s late in a run; some language and place names are repetitive or awkward; pronouns change more than in real languages.

An independent review of M1 comes next.

**M1 review** (Opus, read-only). Sound: determinism across processes, exact resume. Defects: the farming spread setting barely mattered (fractions of a farmer led the front); loanwords counted as shared ancestry; a few engine, server and viewer faults. Fixed by the original agents and the main session.

**M2 built.** Main session: command queue, saved states every 250 years, going back, branches, comparison, trigger controls. Opus agent: events and magic. Peoples agent: the hook for conditions. Done-when passed on both worlds (60 of 60 earlier snapshots identical).

**5 December 2026.**

**M2 review.** Core sound (replay, branching, no reshuffled chance, no thread faults in a hammer test). Fixed: viewer not repainting after switching branch; blank compare list; stale event figures; dishonest death counts; hunger only above capacity (famine rule added).

**M3 built.** Opus agents: settlements and trade; borrowing along contacts and a family tree check of our own (LingPy not installed); drought and plague. Main session: wiring, `[trade] enabled`, viewer. Done-when passed on `poc`.

**M3 review.** Confirmed with a fair control that borrowing follows trade (small effect) and that plague follows routes, not distance. Fixed by the main session: plague killing species that cannot catch it; magic support being cancelled by the famine rule; a queued plague for a vanished town breaking a run; three viewer faults. Left as tuning choices: settlements never fall; resistance is shared between diseases.

**State at hand-over.** 80 tests pass. Final full runs and the choices for the user are in `progress-report.md`. Nothing committed since `ba643c8`; nothing downloaded overnight. The user's next decisions: commit, tuning, M4, licence.
