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

**M1 to M3 committed** (`ae65882`) on the user's "Let's commit what we have so far and work on M4 and M5". Not pushed.

**Sea travel.** The user asked whether its invention was part of the sim. It was not (every coast pair within 280 km from year 0, nothing farther ever). Asked, the user chose "Yes, in stages", as part of M4.

**M4.** Contract `m4-design.md`. Two Opus agents in parallel: seafaring (rafts, boats, sailing ships, ocean ships) and kingdoms (realms, rulers, war, strain, faiths, annals, chronicle, ruins). Both sections default to off in a scenario, and off gives the `ae65882` history. A third agent built the viewer parts; a fourth reviewed.

**M4 review.** No fault found in repeatability, the off rule, population counts or sea crossings. Fixed: stale reasons for risings, razed towns acting on, duplicate forced wars, unrelated realms named in sacks, ruins blamed on fortune, heirs dying at once, the chronicle using later titles, branch comparison ignoring kingdoms, long-run cost, sea lanes drawn over land. 117 tests, 1 skipped.

**M5.** Contract `m5-design.md`. Region export for a game built and wired (viewer button, `region` command). The four remaining events are being built.

**M5 Part C built.** Earthquake, tsunami, flood and sundering (`sim/events.py`), off unless a scenario names them; `poc` and `second` now name them (1, 1, 1 and sundering 2). Land that sinks or rises is a derived world (`World.changed`), kept in the saved state and never written into the shared one; every part reads it through `reland`. Drowned towns are kept as drowned ruins with their stories. The viewer can force all four (sink or rise), paints drowned and risen land, and marks drowned ruins. Checked: hazards off gives the old digests on both worlds; forks replay equal through sunderings; 126 tests, 1 skipped. Over 4,000 years of `poc`, there were 357 quakes (26,000 dead), 160 floods (14,000), 30 waves (2,600) and 9 sunderings (180). Most sunderings fall on empty land.

**M5 Part C review.** Fixed: a queued event on land that sank since is now recorded as void ("came to nothing") in the log, annals and chronicle instead of breaking the run; two sinkings in one year share one flight against all the drowned land; forced events are moved to dry land and footprints skip drowned land; a plague queued for a drowned town is void; capitals and town owners pass on at once when a town drowns, and trade drops the dead town's land; the map readout says when a cell lies under the sea. Hazards off still gives the old digests. 128 tests, 1 skipped.

**M5 export review.** Fixed: events told several times over, towns listed twice, realms said to speak dead languages, broken river descriptions, ambiguous town names, "troubled" with no reason, and late rejection of bad input on the command line. Added travel distances, deposits near towns, and hooks drawn from the history; the timeline is pruned harder. Not reviewed again after these.

**State at hand-over.** 130 tests, 1 skipped. Final full runs and the choices for the user are in `progress-report-m5.md`. M0 to M5 are all built. Nothing committed since `ae65882`; nothing downloaded. The user's next decisions: commit, tuning, licence.

**M4 and M5 committed** (`05c353b`) with the user's approval. Not pushed.

**Tuning and languages.** The user asked: "Lets implement all the fine tuning choices, if outside tools result in a better simulation lets implement some of those. Currently the languages have a very made up feel. I wonder if we should pick a few foundational languages to help with realism". Asked, they chose "Sound style only" and approved two downloads (NorthEuraLex and WOLD, both CC BY 4.0, into `..\..\downloads`). None of the plan's other outside tools would have made the simulation noticeably better, so none were added. Contract: `tuning-design.md`; two Opus builders in parallel, then an independent review.

**Review of both.** Sound: reproducible data build, determinism, fork and replay, old scenarios, viewer and export, speed and memory, the empire and disaster claims. Found: real words could be recovered from the data file and some reached names; rude or comic strings; most disaster names still from the old syllable table; poor daughter-language names and spelling faults; small peoples' languages barely splitting; too few overthrown rulers; worn soil doing nothing; trade borrowing unchanged. All sent back to the builders and fixed, with the limits noted in `progress-report-languages.md`.

**State.** 151 tests pass. Uncommitted since `05c353b`.

**Languages and tuning committed** on the user's "Yes commit". Not pushed. Open choices are in `progress-report-languages.md`.

**Polynesian foundation.** The user, having said a few real words are no disaster, asked for a Polynesian-inspired language. Built from the Hawaiian vocabulary in the WOLD download already approved (no new download): a glottal stop added to the sound table (old histories unchanged), its own spelling, and a third human founding group on `poc`. Run (seed 1): 34 languages and 5.3 million speakers at year 4000, replay exact, no name exactly a Hawaiian source word. The tests' small world only has room for two human founding groups.

**Grammar and dictionaries.** The user asked whether the words mean anything, follow grammar and could make a dictionary, then chose both. `sim/grammar.py` reads each language's word order, markers and sayings from its history without changing it (markers are worn-down ordinary words, kept by daughters). `export_dictionary.py` writes a dictionary both ways with grammar, sayings, place names and related languages (viewer button, `dictionary` command); the viewer puts short English sentences into a language; the game session pack gives each language's grammar and a few sayings. No independent review.

**Wider vocabulary.** The user asked for the expanded vocabulary. Words go from 210 to 1,416 meanings. The simulation still carries only the 210; it now also records which sound changes each community took up, and `sim/extended.py` works out the other words from that record when asked: coined in the founding speech, put through the same changes, now and then replaced (borrowed along recorded borrowings, compounded or coined), and joined to a telling-apart word where two would be written alike. The meaning list (`sim/vocabulary.py`) was written here; nothing was downloaded. Main world (seed 1): same fingerprint as before (`fbf8e0c28d73148e`), same run time (about 5 minutes), peak memory 1.36 GB, replay equal. These words do not name towns or count towards languages understanding one another. No independent review.

**Polynesian, grammar, dictionaries and wider vocabulary committed** on the user's "yes lets commit". 165 tests passed. Not pushed.

**Before the first push** the commits' author was changed at the user's choice, which changed their IDs. IDs written earlier in these documents map as: `ba643c8` → `441c56f`, `ae65882` → `9e44dd4`, `05c353b` → `e5b83eb`, `690e856` → `9dd9df8`, `65523ca` → `7cc2356`.
