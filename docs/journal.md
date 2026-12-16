# Agent journal

Newest entries at the bottom. Times are not recorded; entries are in order.

## 4 December 2026

**M0** (world bundle, scenario file, viewer) built, reviewed and committed as `ba643c8`. Details in `archive/m0-notes.md`. An Opus agent built the exporter, a second reviewed it.

**M1 started** on the user's "Yes, start M1". Design contract in `archive/m1-design.md`. The main session wrote the shared ground (`sim/world.py`, `sim/rng.py`), the engine, the play controls and the language panels. Two Opus agents build `sim/peoples.py` and `sim/tongues.py` in parallel.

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

**State at hand-over.** 80 tests pass. Final full runs and the choices for the user are in `archive/progress-report.md`. Nothing committed since `ba643c8`; nothing downloaded overnight. The user's next decisions: commit, tuning, M4, licence.

**M1 to M3 committed** (`ae65882`) on the user's "Let's commit what we have so far and work on M4 and M5". Not pushed.

**Sea travel.** The user asked whether its invention was part of the sim. It was not (every coast pair within 280 km from year 0, nothing farther ever). Asked, the user chose "Yes, in stages", as part of M4.

**M4.** Contract `archive/m4-design.md`. Two Opus agents in parallel: seafaring (rafts, boats, sailing ships, ocean ships) and kingdoms (realms, rulers, war, strain, faiths, annals, chronicle, ruins). Both sections default to off in a scenario, and off gives the `ae65882` history. A third agent built the viewer parts; a fourth reviewed.

**M4 review.** No fault found in repeatability, the off rule, population counts or sea crossings. Fixed: stale reasons for risings, razed towns acting on, duplicate forced wars, unrelated realms named in sacks, ruins blamed on fortune, heirs dying at once, the chronicle using later titles, branch comparison ignoring kingdoms, long-run cost, sea lanes drawn over land. 117 tests, 1 skipped.

**M5.** Contract `archive/m5-design.md`. Region export for a game built and wired (viewer button, `region` command). The four remaining events are being built.

**M5 Part C built.** Earthquake, tsunami, flood and sundering (`sim/events.py`), off unless a scenario names them; `poc` and `second` now name them (1, 1, 1 and sundering 2). Land that sinks or rises is a derived world (`World.changed`), kept in the saved state and never written into the shared one; every part reads it through `reland`. Drowned towns are kept as drowned ruins with their stories. The viewer can force all four (sink or rise), paints drowned and risen land, and marks drowned ruins. Checked: hazards off gives the old digests on both worlds; forks replay equal through sunderings; 126 tests, 1 skipped. Over 4,000 years of `poc`, there were 357 quakes (26,000 dead), 160 floods (14,000), 30 waves (2,600) and 9 sunderings (180). Most sunderings fall on empty land.

**M5 Part C review.** Fixed: a queued event on land that sank since is now recorded as void ("came to nothing") in the log, annals and chronicle instead of breaking the run; two sinkings in one year share one flight against all the drowned land; forced events are moved to dry land and footprints skip drowned land; a plague queued for a drowned town is void; capitals and town owners pass on at once when a town drowns, and trade drops the dead town's land; the map readout says when a cell lies under the sea. Hazards off still gives the old digests. 128 tests, 1 skipped.

**M5 export review.** Fixed: events told several times over, towns listed twice, realms said to speak dead languages, broken river descriptions, ambiguous town names, "troubled" with no reason, and late rejection of bad input on the command line. Added travel distances, deposits near towns, and hooks drawn from the history; the timeline is pruned harder. Not reviewed again after these.

**State at hand-over.** 130 tests, 1 skipped. Final full runs and the choices for the user are in `archive/progress-report-m5.md`. M0 to M5 are all built. Nothing committed since `ae65882`; nothing downloaded. The user's next decisions: commit, tuning, licence.

**M4 and M5 committed** (`05c353b`) with the user's approval. Not pushed.

**Tuning and languages.** The user asked: "Lets implement all the fine tuning choices, if outside tools result in a better simulation lets implement some of those. Currently the languages have a very made up feel. I wonder if we should pick a few foundational languages to help with realism". Asked, they chose "Sound style only" and approved two downloads (NorthEuraLex and WOLD, both CC BY 4.0, into `..\..\downloads`). None of the plan's other outside tools would have made the simulation noticeably better, so none were added. Contract: `archive/tuning-design.md`; two Opus builders in parallel, then an independent review.

**Review of both.** Sound: reproducible data build, determinism, fork and replay, old scenarios, viewer and export, speed and memory, the empire and disaster claims. Found: real words could be recovered from the data file and some reached names; rude or comic strings; most disaster names still from the old syllable table; poor daughter-language names and spelling faults; small peoples' languages barely splitting; too few overthrown rulers; worn soil doing nothing; trade borrowing unchanged. All sent back to the builders and fixed, with the limits noted in `archive/progress-report-languages.md`.

**State.** 151 tests pass. Uncommitted since `05c353b`.

**Languages and tuning committed** on the user's "Yes commit". Not pushed. Open choices are in `archive/progress-report-languages.md`.

**Polynesian foundation.** The user, having said a few real words are no disaster, asked for a Polynesian-inspired language. Built from the Hawaiian vocabulary in the WOLD download already approved (no new download): a glottal stop added to the sound table (old histories unchanged), its own spelling, and a third human founding group on `poc`. Run (seed 1): 34 languages and 5.3 million speakers at year 4000, replay exact, no name exactly a Hawaiian source word. The tests' small world only has room for two human founding groups.

**Grammar and dictionaries.** The user asked whether the words mean anything, follow grammar and could make a dictionary, then chose both. `sim/grammar.py` reads each language's word order, markers and sayings from its history without changing it (markers are worn-down ordinary words, kept by daughters). `export_dictionary.py` writes a dictionary both ways with grammar, sayings, place names and related languages (viewer button, `dictionary` command); the viewer puts short English sentences into a language; the game session pack gives each language's grammar and a few sayings. No independent review.

**Wider vocabulary.** The user asked for the expanded vocabulary. Words go from 210 to 1,416 meanings. The simulation still carries only the 210; it now also records which sound changes each community took up, and `sim/extended.py` works out the other words from that record when asked: coined in the founding speech, put through the same changes, now and then replaced (borrowed along recorded borrowings, compounded or coined), and joined to a telling-apart word where two would be written alike. The meaning list (`sim/vocabulary.py`) was written here; nothing was downloaded. Main world (seed 1): same fingerprint as before (`fbf8e0c28d73148e`), same run time (about 5 minutes), peak memory 1.36 GB, replay equal. These words do not name towns or count towards languages understanding one another. No independent review.

**Polynesian, grammar, dictionaries and wider vocabulary committed** on the user's "yes lets commit". 165 tests passed. Not pushed.

**Before the first push** the commits' author was changed at the user's choice, which changed their IDs. IDs written earlier in these documents map as: `ba643c8` → `441c56f`, `ae65882` → `9e44dd4`, `05c353b` → `e5b83eb`, `690e856` → `9dd9df8`, `65523ca` → `7cc2356`.

**Characters, stage 1.** The user asked for character cards (design in `reference/characters-design.md`) and said to start stage 1: the choice of fantasy species, looks by population and climate (`sim/looks.py`), portraits drawn by code (`portraits.py`) and a sheet of test faces (`faces` command). First sheets showed subtropical peoples far too dark, children drawn like small adults and each people dressed alike; the skin curve was redone after a source check (links in the design), and the drawing fixed. The viewer's new tickboxes were checked in the browser. Main world (seed 1) with all species: same fingerprint (`fbf8e0c28d73148e`). No independent review. Not committed.

**Faces refined** at the user's request ("Refine the faces"): six head shapes and more variety in eyes, brows, noses and mouths (all chance, not ancestry); fur hoods redrawn and fur caps added; headwraps and headcloths redrawn; more hairstyles, beards, necklines and small marks. Only `portraits.py` changed. Checked by eye on test grids and the year-4000 sheet; the looks tests pass.

**Dress, arms and signs.** The user asked for more diversity of dress and for cultural and political symbols made by the simulation, for consistency. New read-only part `sim/culture.py` (tables in `culture_tables.py`, words in `culture_words.py`; design in `reference/culture-design.md`): each people (language) keeps a tradition of 22 choices of everyday and notable dress, inherited when a language parts from its parent, borrowed along recorded trade, rule and borders, and changed with land, means (herding, tilling, trade wealth, deposits in reach, dyes) and fashion, each change logged with its cause. Realms take arms when the annals record their founding (name, founder, seat's land, people's cloth, a zealous founder's faith, civil war, a fallen parent, a rising) and change them only on a usurper, a change of faith, a first conquest or an empire; faiths take signs from what they worship. Each version tells its story from the records. Emblems drawn in code (`emblems.py`, no real-world signs); portraits wear their people's dress, notables the realm's badge and banner (the face is unchanged; without dress a portrait is exactly as before). Faces sheet gains dress and emblem sections, the viewer's realm panel the banner and story, the region pack arms and dress (no new files). Main world (seed 1): same fingerprint (`fbf8e0c28d73148e`), run 275 s against 278–284 s before, peak memory 1.39 GB against 1.39 GB. Checked by eye on rendered sheets. No independent review. Not committed.

**Northern looks.** The user expected more fair northern humans in lands like central and northern Europe. A replay of one recorded history showed humans there averaging 0.60 on the skin scale and none pale: they arrive late. `sim/looks.py` now selects pale skin much faster in weak sun (more among farmers) and spreads fair hair, light eyes and straighter hair in cool moist northern country; afterwards 0.10, 99 % pale. Deliberately quicker than life.

**Review of dress and symbols** (independent, Opus): eight defects found and fixed (unescaped SVG titles, heirs inheriting empire borders unexplained, dress changes wrongly blamed on the land, a sun too like a real flag, and smaller ones). Afterwards, the main session changed one rule: a usurper now keeps the realm's emblem and only recolours it, as 66 violent changes of ruler were replacing emblems and undoing the consistency the user asked for. Main world fingerprint unchanged (`fbf8e0c28d73148e`). Not committed.

**Variety inside every species.** The user thought 99 % pale northern humans too high (Inuit are not always pale), saw Forest folk almost all pale, and wants diversity in all races. The pallor was not an elf rule: one Forest founding group started in cool forest and the northern selection acted on it. `sim/looks.py` now gives founding groups their own leanings (shifted by settlers), keeps cold-coast and arctic non-farmers deeper through diet, and widens individual spread. Individuals in Europe-like lands on a recorded main-world history (pale/medium/deep): humans 75/23/3, highland 71/28/0, forest 41/57/3. The far-southern Forest folk, a single people, are still mostly light. Main world fingerprint unchanged (`fbf8e0c28d73148e`), 273 s. Fixes after review not independently re-reviewed. Not committed.

**Latitude in looks.** The user wanted latitude to count beside climate. It already set most of the favoured skin tone through sunlight, but fair hair and light eyes followed climate (half of Forest folk at 35-45 degrees were far fairer than their latitude suggests: 71 %), and between 15 and 35 degrees peoples barely moved from their ancestors' tone. Now skin pales towards its latitude's value faster away from the equator, middle latitudes favour somewhat paler skin, and fair hair and light eyes need more than about 36 degrees and grow with latitude. Europe-like lands stay about as before (pale skin: humans 76 %, highland 76 %, forest 43 %). 206 tests pass; main world fingerprint unchanged (`fbf8e0c28d73148e`), 283 s. Fixes after review not independently re-reviewed. Not committed.

**Mining, halls under the mountains, and skin hues.** The user asked for mining and valuable resources, with cultures that may live underground, and a chance of blue, green, yellow or purple skin for some fantasy peoples. New `sim/mining.py` (switch `[mining]`, off unless named; `poc` names it; design in `reference/mining-design.md`): deposits are dug and run out, count more in trade; leaning species dig halls into mountain rock that support more people, ease bad harvests and defend better; cave-ins, and rarely something waking. Hues are rolled per founding group and affect looks only. Main world seed 1 with mining: new fingerprint `65a38cb2e247b535`; with mining off the old one (`fbf8e0c28d73148e`, rechecked below). After an Opus review (defects fixed: halls could outgrow what fed them, shelter and walls were too strong, worked-out deposits kept their halls, hues and chronicle details) the effect was retuned smaller: at year 4000 about 190,000 Highland folk live below ground (of about 1.75 million, roughly 11% more than without mining), 57 holds, 21 deposits worked out, 11 holds deserted after the ore went, 3 times something woke, 24 cave-ins, 7 mining lines in the world chronicle. Hold dwellers did not reach the town size needed to found a town (target 8 to 91 against a minimum of 300), so a hall-town rule was added (`HALL_TOWN`, settlements.py: 30% of those living in halls beneath a row make its target): the run then had 18 hold towns (mean size 280) and 27 Highland towns (none before), under the same fingerprint family. Highland folk still found no realms of their own (only humans and one Forest realm), a remaining limit. The political effect measured over two seeds sat within normal run-to-run variation. Hues: chance 40%, five hues incl. red; seed 1 has a yellow Highland group and a red Forest group. 215 tests pass. Not committed.

**Tunnels, hall towns, project report, commodity tree.** Hall towns (settlements `HALL_TOWN`) and tunnels (halls at both ends of a hop through rock cost 30 % of the hop in the trade routes; mining `open`, trade `TUNNEL`): in the main world 18 hold towns, 510 tunnel edges, 44 of 2,284 routes through one. `docs/archive/project-report.md` is the whole-project report. The user chose economy and technology next, with a commodity tree with rarities: `sim/commodities.py` (94 goods, tree of super type, sub type, group), `docs/reference/commodities-design.md`, `tests/test_commodities.py` (rarity measured on both worlds). Nothing uses the tree yet. Not committed.

**Commodity tree revised (six answers from the user).** Names stay ordinary in every world; species get specialties that fit where they live; the magic list grew from 3 to 31 goods; quality varies with local conditions; *Forest* became *Natural Resources* and a *Creatures* super type was added (honey, silk, pearls, coral, truffles, dye insects, leeches, cowries); technology choices were left to us. The tree is now 146 goods (34 common, 39 uncommon, 54 rare, 19 precious), every one inside its rarity band on the main world and within a factor of two on the second. New in `sim/commodities.py`: a ladder of 32 technologies in six ages with prerequisites and the goods each opens (`tech_of`, `available`, `age_of`; farming, seafaring, delving, irrigation and spellcraft already exist in the simulation), `aptitude`/`knack`/`specialties` (species traits for each kind of work times a scenario `knacks` table, validated by `scenario.py`, set for the three species in `poc.toml`), and `quality`/`grade` (four grades by nearness to the middle of a range, or ore richness). The magic field caps at 0.86, so the rarest magic goods carry a second condition to stay under 1 %. Nothing in the simulation reads the tree yet. Design: `reference/commodities-design.md`.

**Economy: made goods, technology, trade and wealth.** The user wanted processed goods and technology to arise mostly where inputs are abundant, rarely by regular trade, with leaps as well as steady progress, all tied into trade, settlement and wealth, drawing on the Grainbound research. New `sim/economy.py` and `sim/industry.py` (35 recipes; 10 more technologies, 42 in six ages; switch `[economy]`, on in `poc`; design in `reference/economy-design.md`). Every 10 years: supply, access over routes (sea much cheaper), technology by five mechanisms (local, trade, spread, leap, cascade, with ferment and loss), made goods, wealth and arms. Wired into settlement targets (wealth), trade flow (complement of made goods) and realm might (arms, wealth). Main world seed 1, 4000 years, economy on against off: size Gini 0.719 against 0.692, top-10 % share 0.583 against 0.557, wars 359 against 288, realms ever 139 against 103; wealth sd 0.195; iron arms in 124 places, steel in 105, bronze arms none (bronze-working only one place, tin is far from copper). Economy off gives the earlier fingerprint (`a72e59ff78427a36`, mining on). Limits: magic strength fixed at the start, chronicle lines for first technologies not done. Fix on the way: silk cloth moved to the silk-rearing technology. 248 tests. Not committed.

**Third world, three histories; the place cap; bronze.** The user asked for a new world and three histories. `scenarios/third.toml` (Orogen seed 424242, 45 % continental crust, `worlds/third`), seeds 1 to 3: very different paces (iron-working first in 1700, 2580 and 2470; realms ever 228, 143 and 217; wars 863, 468 and 718), the early leader ending with four times the iron-making places. Two limits came out, and the user asked for both to be fixed. (1) All three stopped at exactly 1,500 places: `MOST_LIVING` in settlements.py, now 4,000 (seed 1 then ends with 2,256; the main world, under the cap, is unaffected). (2) No place made bronze: tin sat outside every place's hinterland. Mineral goods are now prospected 4 hops beyond a place's fields, copper and tin travel lighter, and tin's ore threshold is 0.03. Bronze-working then reached 8 places on the main world and 384 on `third`, still after iron (smelting is late, and iron cascades from it first). Not committed.

**Bronze made easier.** The user asked for it. Copper to hand now also prompts the finding of bronze-working (`ALSO_PROMPTS` in economy.py, not the good-to-technology map). Seed 1: main world 258 places know it (was 8), first 2470; `third` 691 (was 384), first 1820, but bronze arms stay few (5 and 27) as tin stays rare, and bronze-working still follows iron (2280 and 1700). Not committed.

**Bronze before iron; tin a little commoner.** The user asked for both. Iron-working now rests on bronze-working as well as smelting (`commodities.py`; one test updated), tin's ore threshold is 0.02. Seed 1: main world bronze 2470, iron 2700 (was 2280), 236 places know bronze and 176 iron, 66 make iron arms (was 124); `third` bronze and iron both 1820 (iron was 1700), 79 places make bronze arms (was 27), 316 iron arms (was 721). Wars on the main world 335 (263 before); realms ever unchanged. Not committed.

**Overnight: the weaknesses list (7 December).** The user went to bed leaving: enforce a gap between bronze and iron, address every weakness in section 9 of the project report, carry out section 10, then update the report. Done: iron-working needs bronze-working known 150 years at the place (`GAPS`); wars with reasons from the economy (rich neighbour, covets a named good, better arms) and feuds; `sim/climate.py` (swings and spells, a pure function of year and seed); species' own realm rules (`found_size`, `found_farming`, `unity`, `span`; Highland and Forest realms now exist but are rare); `sim/characters.py` (stages 2 to 4: callings, traits, deeds, bonds from annals, rarity, cards); `ensemble` command; second scenario brought up to date (economy rate 3); viewer panels by a delegated agent (wealth layer, technologies, climate strip, character cards with portraits); `docs/reference/world-life-design.md`; `archive/project-report.md` sections 12 to 15 with a new assessment and road map. Ensembles on `poc` (4 seeds), `third` (3) and `second` (4) are in the report. Fixes on the way: the quiet-world test switches the climate off; the viewer test no longer insists on cards by year 1400 (cards need two deeds' weight, `CARD_MIN`). 267 tests, the full suite passed but for that one viewer test, then fixed and rerun alone. Feud and ally thresholds were lowered after the last ensemble and are not measured. Not committed (everything after `80de253`).

## 8 December 2026: round 5, every suggested improvement

Coordinator wrote the contracts (engine Part hooks for hazards and disease, a chronicle registry, tech ids, annals kinds, bundle fields, the `found_at` API) and baseline digests. Then six builders ran in parallel:
- A: export, and Orogen water and radius behind the planet-options gate;
- B: land and hazards;
- C: economy and institutions;
- D: politics and characters;
- E: population and disease;
- F: chronicle, viewer and benchmarks.

Integration found one stale test (war reason words) and one crash: a colony founded after the economy's last update had no economy row. The ten-world ensemble showed four problems:
- hazards counted the same on every world;
- plague was frequent and mild;
- bankruptcies rose;
- the rank-size curve was flat.

One fix-up builder addressed those and six smaller items, and confirmed them on poc2, fourth and seventh. See project-report section 17.

## 9 December 2026: round 6, climate controls and the round 5 fixes

Plan in `archive/plan-round6.md`. Builder G built the temperature and rainfall controls (a shared mapping module, Beta(1.5, 1.5) random draws keyed by seed, exporter flags, scenario keys and bundle meta; no Orogen change was needed) and six test worlds. Builder H made round 5 fixes 1–6 and fixed the realm-replay test failure G found. The coordinator checked the viewer on poc2 (past years, life panel, regime labels, wealth layer, hazard rings) and fixed a motto that differed between gallery and card.

The sixteen-world ensemble found bankruptcies still tied to Forest realms, long realm lives, high primacy on poc2, and town-less dry and frozen worlds (a hearth rule gap: too little farmable land for the per-cell chance). One fix-up addressed these; the confirming ensemble raised the in-range benchmark means from 76 to 80 of 100 on the normal worlds and from 30 to 43 of 60 on the climate worlds. Final suite: 393 tests, OK. See project-report section 18 and `archive/ensemble-round6.md`.

The entries from here to the end of 10 December, and the packaging work of 11 December, were written on 11 December from the commit messages and plans, not as the work went.

**Alpha 0.1** (`5330d22`): the realm map as a parchment atlas, peoples and migrations on both maps, badges for wars and troubles, settlement marks, and print export as layered SVG or tiled PNG. The plan, research reports and first Orogen trial were brought into `docs/` (`65cdb2c`), and the mayan, elvish and sylvan language foundations added (`bdc707b`).

**The app, phases A and B** (`app-plan.md`; `fac0ee1`, `15737ff`): a folder per world with build jobs, every setting described once for the app's forms, GPLv3 (the user's choice, everything to be open source), previews, signed and resumable saved histories, then the guided screens: start page, new-world wizard, build progress and language samples.

## 10 December 2026

**Phase C, polish for strangers** (`625f06a`): layer switches, projections, grids and scale bars on the realm map; the chronicle as a book with causes and life stories; woods cleared and regrown; raids by people under no realm; new species and 18 language foundations; town plans for any lived-in settlement. 445 tests run, one failed (the quiet-world test did not allow for felled woods), was updated and passed on rerunning with `test_woods`.

**Phase D decided:** a Tauri window, with the engine as a program of its own and Python and Node packed beside it, and no port to another language for now. The aim in the user's words was that people make one download and run it; the strategy game, probably in Godot, comes later.

## 11 December 2026

**Packaging** (`f200fff`, `2c964f0`): `tools/package_engine.py` puts everything into one folder that runs with nothing installed, with downloads checked against pinned checksums, and `--zip` makes the single download. Made public on the user's word.

**0.1.1** (`dab39a8`), from the user's notes on using the app: Next and Cancel above as well as below each wizard step, a world view that turns east to west without end, the realm map below its options bar, and recovery when the engine stops. Clicking a town had given "Refused to connect": the engine had crashed (an access violation in `python315.dll`). The cause is not known and it was not reproduced; the window now offers a restart and keeps a log. Released as a pre-release.

**Speed and the realm map** (`5eb8517`): the user found histories slowing as they ran, and no save button on the realm view. Running in the app was no slower than running the engine directly (measured on a copy of one of their worlds); history itself slows as languages, trade and disease grow. Three changes gave about 10% around year 2800 with identical histories at every checkpoint on two worlds. One change first diverged after year 1250: a second place makes a character a ruler. 125 tests of the changed systems pass; the full suite was not run. The user's condition: no loss of granularity. Not released: the public download is still 0.1.1.

**Rust trial and plan.** The user asked whether the history engine should move to Rust, so that app, server and game share it, and asked that several cores be kept in mind. Trial: the yearly core of the population step, 40 captured years, matched Python bit for bit and ran 4.2 times faster on one thread, 4.6 with a thread per species for migration. The plan is `rust-plan.md`. The user's rulings: the test worlds need not stay loadable, and the Rust engine need not match Python exactly where the intent is the same.

**Stage 0** (`606da7a`): golden runs (`tools/history_check.py`) and a statistical baseline (`tools/history_stats.py`). The statistics are a coarse net: farming spreading 20% more slowly passed unnoticed, as seeds differ among themselves by about 44%. So each system is to be compared with Python on the same inputs.

**Wiki.** On the user's rule, this project's 46 documents were published under `terrain-generator`, and documents are published as they are written.

**Stage 1** (`52c417c`): the crate `core/` reads worlds and scenarios and builds the land as the simulation first sees it, with `serde_json`, `toml` and `libm` (downloads approved by the user). Held against Python on every built world and scenario and on spoilt ones: the same but for the last bit of a few edge distances. The comparison caught one error in the port (the order of an heir's founding sounds), and NumPy turned out to add the terms of a dot product first, third, second. It does not simulate yet. Stage 2 (population and land) is next and has not started.

**Stage 2 begun: population.** `peoples.rs` ports the whole system, and `core/tests/replay.py` holds it against Python year by year from captured input on `second`, `poc`, `second2` and `wet`: no difference beyond last bits, the same on one core and eight. The last two are only compared in their first years, since their land soon changes. It is 1.6 to 2.4 times as fast as Python, less than the trial's 4 times, and more cores gain nothing yet. Climate, woods, land change, hazards and disease are still to come.

**Overnight, 11 December 2026.** The user asked for the plan to be carried on while they slept, with optimisations as they appeared; work is committed locally, not pushed.

**Climate and woods** (`f6a076b`): `climate.rs` and `woods.rs`, held against Python on every built world by `core/tests/systems.py`: the same but for last bits. The woods' annals wait for realms.

**Faster population step** (`e8c4d27`): no growth arithmetic for empty cells, fewer temporary arrays, and the cell-by-cell work split across cores with `rayon` (new dependency). Same numbers on any number of cores. On `poc`, the largest test world, a year of population takes 3 times less than in Python on one core and 4 times less on eight; small worlds gain about 2 times and do not gain from cores.

**Changed land**: `World::changed` (drowned and raised land, ice, deltas and coasts, sea level, moved rivers), the base for hazards and slow land change; `compare.py` holds it against Python on 36 made-up sets of changes.

**Hazards**: `hazards.rs` ports quakes, eruptions and their ash and cooling, floods, moving rivers and the sea level; `systems.py` runs 1,500 years of them on every world against Python (rate raised tenfold, so there are thousands of events): the same but for last bits. Strikes on towns, the annals and the sea's news wait for the settlement and realm stage.

**Slow land change** (stage 2 complete): `landchange.rs` ports glaciers, deltas and coasts; `systems.py` runs 4,000 years of them on every world, gentle and with spreading deltas and drowning coasts, against Python: the same but for last bits. Disease works only through towns, trade and realms, so it moves to stage 3.

**Documents organised** (`399bb53`), at the user's request: only active work at the top of `docs/`, how-it-works pages in `docs/reference/`, old plans and reports in `docs/archive/`, research in `docs/research/`, with `docs/README.md` as the index and the filing rule (to be followed without being asked). The 30 moved wiki pages were moved with their history, using the move operation the wiki's editor uses, then all 47 documents republished.

## 12 December 2026

**Stage 3, most of it**: `settlements.rs`, `trade.rs`, `lanes.rs` with `seafaring.rs`, `mining.rs`, `goods.rs` and `economy.rs`. Each is replayed against Python from states captured in running histories on `second` and `poc` (`core/tests/towns.py`, `routes.py`, `sails.py`, `delves.py`, `wares.py`), and each gives the same. Ships and mine holds appear late or rarely on their own, so those two checks also force some into a captured state.

- The goods, recipes and technologies are not copied by hand: `core/tools/tables.py` writes `core/data/tables.json` from the Python tables. Run it after changing them.
- Names are left to stage 5: places and holds are unnamed in Rust for now.
- **Stage 3 complete**: `disease.rs` (plague, famine, shortage, migration), checked the same way by `core/tests/plagues.py`, with `annals.rs` holding what the parts tell the annals until the realms bring the book.

**Stage 4 begun** (society). Ported and checked against Python:

- the field of magic (`magic.rs`, `core/tests/spells.py`) and raiding (`raids.rs`, `forays.py`): the same;
- how people look (`looks.rs`, `faces.py`): the same to single precision, which is how looks are kept;
- faiths (`faiths.rs`, `creeds.py`): the same, with the annals now a numbered book (`annals.rs`) and names behind a small interface (`names.rs`) that stage 5 will fill.

Looks draws from streams of random numbers, which Rust makes its own way, so its check has Python draw from the same stream (`core/tests/stream.py`). Events followed (`events.rs`, `blows.py`): all nine kinds, forced and by chance, the same as Python on both worlds. Left in stage 4: realms, politics and characters, which are large and lean on each other. Culture only describes (dress, arms, signs), never changes the history and leans on the languages, so it follows stage 5.

**Stage 5 begun**, ahead of the rest of stage 4 (realms and politics call the languages for names, and the languages can be checked in pieces):

- sounds, sound changes and word making (`sounds.rs`, `core/tests/sounds.py`): 153,693 values the same over 300 made-up lexicons;
- the 18 spelling fashions (`spelling.rs`, `spelling.py`): all 3.8 million spellings the same;
- the language foundations and the guard that refuses real and rude words (`foundations.rs`, `foundations.py`): 34,690 values the same, scores to within rounding;
- founding languages and making names (`wordcraft.rs`, `wordcraft.py`): 128,086 values the same;
- the languages as they live in a history (`tongues.rs`, `tongues.py`: splits, sound change, borrowing, new languages, place names): 5.1 million values the same on both worlds.

Still to do in stage 5: grammar, the wider vocabulary and the annals' sentences.

**Stage 4, realms and politics**:

- realms and rulers, wars, risings and falls (`realms.rs`, `core/tests/realms.py`);
- politics (`politics.rs`): regimes, stances, treasuries, elections, personal unions, colonies and what an order does to its towns;
- characters (`characters.rs`): the people who rise out of the history, their deeds, bonds and grudges, royal marriages, named heirs, coups and defections. Their cards, which only show what is there, wait for stage 6.

All three are checked on both worlds, as the history runs and again from states pushed into trouble, so the rare paths are taken. One quirk of the Python is kept: it names a stronger "keep your stance" weight (`STICKY_STANCE`) that it never applies. For the characters' traits Python draws from the same stream as Rust in the check. Left in stage 4: culture, which only describes. The languages now answer the history's requests for names (`spoken.rs`), checked with the language replay; plugging them into one yearly engine is stage 6.

Stage 5, later words: the wider vocabulary (`wider.rs`, 1,206 meanings) and the grammar with its narrow English
reader (`grammar.rs`) are ported. Both are checked by the language replay on both worlds, for words, where each came
from, grammar rules, sayings and the messages for sentences it cannot read.

Stage 5, the chronicle: the annals told as sentences (`chronicle.rs`) are ported and match Python on both worlds
(about 1,900 sentences each, plus the world, realm and place chronicles). The check could not reach kinds the two
histories never wrote (plagues, famines, hazards, coups, defections, risings), so those templates are untested.
Stage 5 is otherwise done; what is left of it waits for the whole engine (stage 6).

Stage 4, culture: dress, the arms of realms and the signs of faiths (`culture.rs`) are ported and match Python on both
worlds (a year each at four dates, including borrowing between peoples, drift, and arms made, changed and quartered
from the annals). The words describing them and the drawings are left for stage 6. The first founding of the peoples'
dress (year 0) is not checked, since Python averages it in single precision.

Stage 6, layer 1: the engine (`engine.rs`) runs the natural history in Python's yearly order: magic, events, climate,
hazards, woods, the peoples, looks and settlements. Held against Python with the later parts switched off and Python
drawing from Rust's random stream, the first world matches exactly for the first 800 years and then drifts by under
0.01% in people (16,473,356 against 16,474,279 at year 1500) with the same number of towns. The small drift from about
year 900 is not yet traced. Rust ran 1,500 years in 46 s against Python's 414 s. Next layers: trade, economy,
seafaring, mining, disease, raids; then realms, characters, speech, culture; then commands, sunken land, saves.

Stage 6, layer 2: trade, seafaring, the economy and mining are joined to the engine, in Python's order. Held against
Python with realms, characters and politics off (Python drawing from Rust's stream), the first world agrees to better
than 0.01% in people at year 1300 (13,134,418 against 13,134,094) with the same number of towns (164). A drift of about
a hundred people shows from about year 900 in every layer and is not yet traced. Disease and raids read the realms, so
they join with them (layer 3, with the speech of the peoples). From there the check is statistical, since Python's
speech code draws from numpy and cannot be made to draw what Rust draws.

Stage 6, layer 3 begun: the peoples' speech, place names, and the realms with their politics are joined. The first
world, 1,500 years, kingdoms on: people agree with Python within 0.1% to year 1250 (12,301,158 against 12,304,097) with
equal realms (3), rulers (31) and towns (139); by year 1500 the histories part (5 realms in Python, 3 in Rust), as two
chaotic runs may once any small difference has grown. Rust has fewer annals because the engine's own entries (climate
spells, discoveries, institutions) and the characters, disease, raids and culture are not yet joined. Rust ran in 56 s
against Python's 443 s.

Stage 6, the engine: every part of the history is now joined in one yearly engine (`engine.rs`): magic, events, climate,
hazards (with their strikes on towns and their annals), woods, disease, the peoples, looks, mining, settlements, trade,
seafaring, the economy, the speech of the peoples and their place names, realms, politics, characters, raids, culture,
land that sinks or rises (people flee, towns drown, every part reads the new land), orders from outside and the world's
own annals. Held against Python (drawing from Rust's stream), the land-changing world agrees to the person for 900
years (7,614,721 against 7,614,722), then the two parts as chaotic runs do; Rust ran 1,500 years in about a minute
against Python's seven. Rust's annals are still fewer than Python's (306 against 354 at year 900): the slow land
change's own records (glaciers, deltas, coasts, sea level) are not yet written.

Saves (`save.rs`, format 1): a save holds the scenario text, seed, year and orders with a digest of the state, and
loading plays the history again, refusing it if the digest differs. No part of the engine is written down, so the
format does not change when a part does; snapshots to skip the replay can be added later. Checked: a 700-year history
saved and replayed to the same digest.

Left in stage 6: the server (about 45 history views and 30 app endpoints), exports, town plans and portraits, the
characters' cards, the chronicle's place cards and `why`, and the words and drawings of dress and emblems.

Stage 6, the server begun (12 December 2026). The user chose to port the whole server (option A in
`server-plan.md`). Built so far: `http.rs` (a loopback HTTP server over `std::net` with the Python server's host,
origin, content-type and size checks), `frames.rs` (recorded years: people, farming, speech, farming start; the
layers that read them), `runner.rs` (a thread owning the engine: play, step, pause, speed, reset, status, frames
every `snapshot_every` years) and `server.rs` (the screens' files, the world's arrays, `/api/history/status`,
`/layer`, `/control`), with a `histsim-server` program. `core/tests/server_smoke.py` starts it, plays 100 years and
checks the replies. Not yet: branches, going back and orders from the screen, the other history views, the library
and app routes, builds, exports and drawings.


Stage 6, more views (12 to 13 December 2026). The server now answers the chronicle, story, realm detail, languages,
tree, land, place, words, phrase, economy (technologies, holders, place), wealth layer, climate, regimes, marks and
life views, from the engine and from recorded frames (which now also carry the economy). Good names were added to
`data/tables.json`. Still missing: character cards, sites, dictionary export, society, portraits, region export,
town plans, emblems, and all app routes.

Stage 6, the app routes (13 December 2026). The Rust server can now be the whole app: `histsim-server --app` keeps a
library of worlds (create, edit, rename, copy, delete, move the library), builds a planet with the Orogen exporter
run as a child process (or links in an example world that has the same planet), makes cached planet previews,
opens a world, and saves, loads and deletes histories. The screens' settings and presets are served from two
JSON files written from the Python once. Events can be forced from the screen for a year to come, and the `sites`
view lists the likely places. Checked in a scratch library: a world made, built, opened, played, saved, loaded,
copied and deleted; a real preview through Node (26 seconds) and its cached repeat. The desktop window starts
the Rust server when the engine folder holds it. Still missing: town plans, exports, portraits, faces, emblems,
branches and going back.

Stage 6, branches (13 December 2026). The Rust server now keeps branches: a forced event in a past year, a plain
fork and going back to an earlier year each replay the history from year 0 with the orders up to that year (so
they take as long as playing to that year), and switching holds the other histories as engines with their frames.
The `compare` view and the `difference` layer work between branches, and the screen's choice of fantasy peoples is
applied on reset. The seafaring view, queued orders and the sea stage in the status are served too. Checked by
`core/tests/server_branches.py`. Still missing: town plans, exports, portraits, faces, emblems.

Stage 6, dictionary, packaging and town plans (13 December 2026). The Rust server serves the dictionary download and a
stand-in portrait, an engine folder can now be packaged without Python or NumPy (`package_engine.py --rust`), and
two display bugs were fixed (the world info lacked magic, events and languages; the status series summed the peoples
into a number the screen showed as NaN). A shape check compares the Python and Rust servers route by route. Town
plans are ported: the whole of `townplan.py` and the reading of the history into a plan, drawn from the Rust
random stream, so the rules and look are kept but each town's houses differ from Python's. Still missing: region
export, society, painted faces, emblems.

Emblems, faces and society (13 December 2026, night). The Rust server now draws realm arms (shield, banner, faith
roundel) and tells their blazon and story, paints faces for characters, the new-world wizard and the map's society
tiles, and serves `society`. The face painter is a fresh one driven by the same inputs (looks, age, sex, dress, skin
hue, marks, arms), so Rust faces differ from Python's in detail. Region export is there too, in a lean edition
(README, gazetteer, realms, peoples, timeline, map, region.json) without the Python pack's rivers, landmarks, coined
names and rumours; sea lanes on the network view are great circles. Every route of the Python server now has a Rust one.

The whole region pack and sea lanes (13 December 2026, night). The user asked for both polish items. Sea lanes on the
network view now follow ocean cells by a shortest path over the world's ocean and shore cells (`seapath.rs`), as
Python's `World.sea_path` does, falling back to a great circle when no path is found (19 lanes on `poc.toml` at year
2600, each 6 to 16 points). The region export is now the whole pack: rivers with their courses and the towns on them,
landmarks (heights, volcanoes, faults, deposits, islands), routes with days of travel, realms with arms, rulers and
wars, languages with word lists, grammar, sayings, dress and how names are built, faiths, a timeline cut into ages
with runs folded, tensions and hooks for a session, coined names, rumours with their key, and a map with a relief
picture, coast, rivers, borders, roads and labels. The names and rumours are drawn from the Rust random stream, so
they differ in detail from Python's. Checked on a populated circle (-50, 70, 800 km, year 1200: 71 towns, 3 realms),
an empty one, and a past year; the SVG and JSON parse, and the earlier server tests still pass. Not checked: the map
by eye beyond its relief picture.

The code review fixes (13 December 2026). The user asked for every item in `docs/core-code-review.md` to be addressed.
The three high items are fixed (a failed resume no longer loops, frames follow the changing land, a bad URL cannot
panic the connection), with the robustness items (a panic in a step or job now ends the play with a message, saves are
vetted, requests and connections are capped, world names are cleaned), a bounds-safe pass over chronicle, culture,
characters, region, world and bundle reads, and several logic fixes made in both Python and Rust so the parity tests
stay meaningful (loan flag, language shift, bond text, unnamed towns). The Rust engine now tells the woods annals and
names mining places as Python does, and sea lanes are searched once per harbour. One fix was undone: an already-ended
guard on `peace()` broke realms parity from year 2165, so a war may still be ended twice, as before. All parity and
server tests pass; the remaining performance and tidy-up notes are listed in the review as not done.

Performance pass on the Rust engine (13 December 2026). The user asked for the remaining performance items from the code
review. Profiled a 2600-year `poc` history by timing each part of the year (76 s). Two changes that leave every number
unchanged: the tables of where quakes, waves, floods and droughts are likely are kept until the land changes, and the
gene flow in `looks` runs a plane to a core. The run is now 71 s. The larger costs (population passes, the draws in
`looks`, language sound changes) are already parallel, fixed in their order of random draws, or string work, so they
were left; the review notes why. The blows, plagues, faces, systems, replay and chronicle comparisons with Python all
still agree.

Rust only (13 December 2026). The user decided: the app ships the Rust engine alone, new rules are written in Rust only, one
last whole-history check is run, a war ends only once (fixed in Rust only), and the Python engine is archived. The check:
`tools/rust_stats.py` (new) plays 4 worlds by 12 seeds for 3000 years through the Rust server and measures people by species,
farming, towns, languages, realms and events every 250 years; against the Python record (`tools/golden/stats.json`) 429
measures were compared and none differed by more than 3 standard errors. The seafaring stage could not be compared (the
server shows its highest stage where the record averages the species). Rust and Python do not share a random stream, so
histories differ from the same seed (the first year's people already differ), which is the point of a statistical check.
Archived: `histsim/`, `tests/`, the Python tools and golden files moved to `legacy/python` (the Python package finds the
repository and `foundations.json` from there; the comparisons in `core/tests` add `legacy/python` to their path); the
language sounds file moved to `core/data/foundations.json`, which the Rust engine reads; `package_engine.py` makes the
Rust engine folder only (no Python or NumPy), and the window starts only the Rust server. `tools/rust_stats.py` also compares,
against `tools/golden/rust_stats.json`, the Rust baseline recorded from this run. The `realms.py` comparison is now
expected to differ where Python ends a war twice.


Rust-only packaged app checked end to end (14 December 2026). Built `histsim-server.exe` (release), packaged it with
`package_engine.py` (folder holds the server, `node`, `web`, `exporter`, `scenarios`, `core/data/foundations.json`, `orogen`;
the launcher runs `histsim-server.exe --app %~dp0histsim`). Run from the packaged folder with a scratch `HISTSIM_HOME`: the
start page and its assets served; a world was made and built through `/api/app/create` and `/build` by the packaged Node and
Orogen (about 95 s, no example linked); it was opened, played 1200 years (111 places, 3 realms), the viewer, atlas, chronicle
and town pages served and three town plans drawn. One bug, in the window: `engine.rs` read the port from the server's first
line by splitting on `/`, but the Rust server prints `http://127.0.0.1:<port>` with no slash, so the newline stayed in the
number, the parse failed and the window killed the engine at once (dialog "engine stopped as it started"). Fixed by trimming.
After the fix `histsim-desktop.exe` found `engine-build/engine`, started the server on 47615 as its child, served `/start`, and
the server was gone when the window closed.

Viewer changes from the user's list of UI issues (14 December 2026). Realm map first: a world opens on `/#atlas` (the start
page's Open goes there, `pages.js` shows the atlas over the world viewer), and "Realm map" is the first, boxed link on every
page. Both maps show the latitude and longitude under the pointer, have a "Go to lat, lon" box (`web/navtools.js`, new, reads
`12.5, -45`, `12.5 N 45 W`, `45W 12N`; a ring marks the place for 8 s), a latitude slider on the left edge, Shift + wheel and Page
Up / Page Down to scroll north and south. Rivers on the realm map: the width keeps growing with zoom past 4x (a pale edge and
a deeper blue there) and the bends are cut finer as the view closes in (depth 3, 4, 5; depth 6 made paths too large and the
canvas stopped drawing). The river points are the engine's own, about 20 km apart, so the winding between them at the 10 km scale
is drawn, not data; a finer river set would be an engine change and was not made. Icons: the town hit box is 14 x 17 px, the
nearest mark wins, and a town or badge now shows alone in the tooltip (terrain only where no icon is under the pointer).
Circles on the world view: they are the rings of "Mark events on history maps" (event rings as wide as the area reached, hazard
rings, dashed plague and famine rings sized by the dead) and the optional hotspot rings; there is now a key under that tick-box
and a tooltip on a ring's edge. Routes: `/api/history/network` already served them (land roads, short boat crossings, sailing
and ocean lanes, each with a flow); the realm map has Roads, Sea routes and Trade routes (the busiest, in gold) layers.
Build progress bar: a server bug, not a UI one. `library.rs` read the exporter's lap lines (`[ 12.1 s] history ...: 12.13 s`)
requiring them to end in " s", but the exporter now adds `(rss 0.33 GB)`, so no stage was ever seen and the bar stayed at its
first-stage guess of 0 until the end. The lap line is now read with or without the memory note (unit test added), the first
stage creeps on a clock instead of waiting for a pace, and the stage weights are the measured shares of a default build
(food capacity and climate states take most of the time). Server change otherwise: `/navtools.js` is served.

Place detail slider (14 December 2026). Both maps now show settlements the way an online map does: the most important first, more as
the view closes in. `Lore.prominent` (lore.js, shared) weighs a place by its people, a realm's capital six times over and more for a
capital of many people, then keeps the heaviest down to a limit that falls with zoom (30,000 people at the whole-world view,
`zoom^-1.4`) and drops any icon closer than 8 to 28 px to a heavier one. A "Place detail" slider (the realm map's bar, the world
viewer's sidebar; remembered between pages) moves both limits. Checked on the user's 6000-year history (`testearthdeux`,
copied to a scratch library and replayed; about 10 minutes to load): 2890 places and 6287 routes at year 6000; at the whole-world view
the slider shows 9, 28, 76, 180 or 435 places at 0, 25, 50, 75 and 100. War and trouble badges are separate switches and still
crowd the busiest regions. Everything from the earlier UI pass (go-to, coordinates, route layers, circle tooltips, rivers) also
worked on that history. The first draw after showing many more icons can take about 0.8 s (icons drawn for the first time).

One slider for every icon (14 December 2026). The "Icon detail" slider (renamed from place detail) now also thins war badges,
trouble badges, event and hazard/plague/famine rings and ruins, through `Lore.thin` (lore.js): the heaviest first (wars still
fought, then troubles by deaths, events by deaths and size), the share kept `0.06 * zoom^1.4 * 10^((detail - 50) / 40)`, all of
them from a zoom of about 6 at the middle setting. Ring tooltips follow the same thinning. Checked on the 6000-year history at the
whole-world view: wars 1, 2 and 21 of 21 and troubles 1, 5 and 71 of 71 at 0, 50 and 100. (The first replay of that history ran out
of memory at about year 5000 on a busy machine; the second finished.) Terrain symbols and peoples keep their own zoom tiers.

Made-up peoples named from their own languages (14 December 2026). The user saw "Unique people 2" in the Chronicle in 1305. Cause:
the new-world screen names made-up peoples ("unique" species) "Unique people N" and the scenario says each takes its name from its
own language when the history begins; the Python reference did this (`_name_peoples`, `Tongues.people_name`) but the Rust port never
did, so every Rust history kept the placeholder in the chronicle, annals, viewer and exports. Fix (Rust only): `Tongues::people_name`
(its own word for a person in the first language of the people, lengthened with earth, mountain, river or sea where short or taken)
and `Tongues::named_scenario`; `Engine::new` runs it right after the languages are founded, and `Engine.scenario` is now a `Cow`
holding the renamed copy (Mining, which copied names at construction, is built after it). No random draw is made, so histories are
unchanged: second seed 1, 1400 years gives the same totals with `unique` on and off. Checked on `second` (seed 1: Reau, Hōmi) and
`third` (seed 7: Árur, Schnult) to year 1400, no placeholder in the chronicle or annals; `core/tests/people_names.rs` (120 years by
default, `HISTSIM_NAMES_YEARS` for longer). The Python parity tests use scenarios without made-up peoples, so none of them differ. Made-up
peoples were named by the wizard before the run, so the pre-run summaries (settings page) still show "Unique people N" until it begins.

Town plan grows past 9,000 (14 December 2026). The user saw a city double from 16,000 to 32,000 with an unchanged town map. Cause: by
design, but too low: `townview.rs` limited the people a plan draws (`MOST`) to 9,000, "of a greater city, its old heart", so every
city above that was drawn the same (the town page does say "The plan shows its old heart"). The plan itself is not capped there: its
extent follows the peak population (`area_of`) on a 2000 by 1600 canvas, laid in fixed steps outward so that the land and the
old streets stay put. Tried with `core/examples/plan.rs` on one site: 16,000 and 20,000 fill the canvas more and more and still end
inside it; from about 24,000 the built-up area runs off the edge (32,000 is clipped on every side; it takes 9 s to draw against 1.4 s at
9,000). `MOST` is now 20,000, the largest town the canvas holds: towns up to 20,000 grow visibly with their people, greater
cities show their heart as before. Same town in the same year is drawn the same way; plans below 9,000 are untouched. A city larger
than 20,000 still stops growing on the page: more would need a bigger canvas (a change to every plan's layout), the user's decision.

Chronicle book opens in about a second (14 December 2026). The user found the book slow to open. Measured on the 6000-year
`testearthdeux` history (replayed in a scratch library): the book asks for the world chronicle eight times (`/api/history/chronicle?year=..&most=1000`,
one per age) and those took 0.3, 0.03, 8.6, 34, 57, 98 s and more (the later ones were stopped), one after another on the engine
thread; every other request the book makes (cards 0.2 s, realms, realm pages, raster layers, network) takes under 0.3 s. Cause:
`Teller::chronicle` told a sentence for every major record up to the year and only then kept the last `most`, and two of the things
a sentence reads (`spell`, `war_on`) scanned the whole log or a realm's whole record, so the cost grew with the square of the
history. Fix (Rust only, `chronicle.rs`): the records are chosen and ordered first and sentences are made newest-first only until
`most` are told, and `Book::index` now keeps the climate spells and each realm's war and peace records so those two lookups
no longer scan. The text is identical: the same 1000-line answers hash the same before and after on a 2500-year run of that world, and
`core/tests/chronicle.py` says 0 differences (3872 sentences). After the change the eight requests take 0.02 to 0.3 s each on the
6000-year history (the first call at 750 also builds the book, 0.3 s). `core/examples/book_time.rs` times it. The front page `web/chronicle.js` is
unchanged (its requests are now cheap); the parallel-looking `Promise.all` was in fact queued on the engine thread.

Rust is the ground truth (14 December 2026). The user decided Python-equivalence tests are not needed any more: Rust is fixed and iterated as necessary, and nothing has to match the archived Python engine. The `core/tests/*.py` comparisons are no longer maintained and may differ as Rust changes; the guards are `cargo test --release` and `tools/rust_stats.py`. Updated: `CLAUDE.md`, `README.md`, `legacy/README.md`, `docs/rust-plan.md`.

Bigger, faster town plans on an A-series canvas (14 December 2026). The user wanted cities to keep growing on the plan, a faster draw, and
the plan in the ratio of ISO A paper. Speed: 94 % of a plan's time was the back-lot house fill, which scanned every road point for the
nearest one on each try; `townplan/build.rs` now finds it with a grid (`Nearest`, same answer, lowest index among equals): five test
plans came out byte for byte the same, 20,000 people in 0.5 s instead of 5 to 7 s. Canvas: `CANVAS` is now 4000 by 2828 m (1 : root 2,
landscape; was 2000 by 1600) and the page's window is always that ratio (it was 0.78 or, for ribbons, 0.68 of its width), so every plan
is laid out afresh once (rivers and shores fall elsewhere), after which a town in a given year is drawn the same way and early streets
stay as the town grows. The growth steps go from 24 to 32 (the first 24 unchanged) and `people_in` searches wider only when the
answer is over 40,000. `MOST` (people a plan draws) is 50,000, the most a ribbon town fits in the canvas; a 50,000 city draws in 2 to 3
seconds, and fits with room in the window; greater cities show their heart. A 50,000 city's SVG is about 20 MB (11 to 18 MB for other
traditions), heavy for the browser to paint though the local server sends it at once. Not done: a coarser drawing for such cities
(merged blocks), compressing the plan on the way, and a canvas above A-series for more than 50,000.

Great cities: scale and level of detail (14 December 2026, step 1 of `town-growth-plan.md`). A city above 50,000 people is now laid
out as one of at most 50,000, each house standing for a block of them, and the plan says so: `metres_per_unit` is
`sqrt(peak / 50,000)` (1 up to 50,000; the greatest city drawn is 2,000,000), the scale bar reads in metres, then kilometres, at that
scale (bars of 100, 200 or 500 units by the width shown), and the town page says each house is a block of about so many. For files
the plans of cities with a view wider than 2,000 units are drawn coarser: trees are larger and fewer (`coarse(view width)`), every
other contour line is left out ("Contours every 4 m"), contour lines are simplified, and above 15,000 people (at true scale) houses
beyond 40 % of the town's radius are drawn as two plain roof polygons (one small circle for round and domed houses) sharing a
`.h` style, not as full houses. A 50,000-person lanes city went from 20 MB to 8.7 MB, rings 18 to 5.9, halls 12 to 5.3, domes 5.1,
courts 8.3, grid 10.8, still drawn in 1 to 5 s; it looks the same in the page. Plans with a view up to 2,000 units wide (to roughly
13,000 people) are byte for byte as before (none of the new rules apply to them); larger ones change. Not done: merged blocks as
polygons and more reduction of the wooded layer (3 MB) and of the remaining non-house art; the files are 5 to 11 MB, not the 6 MB
aimed at. `core/tests/townplan_size.rs` holds the size, scale and ISO ratio.

Works, markets and temples (14 December 2026, steps 2 to 4 of `town-growth-plan.md`). A plan now carries what the town had in the
year drawn: `spec.town` holds the technologies it knew that year (from the frame's economy) and the faiths of its realm, and
`spec.works` the names of its works in its own language (two meanings of its lexicon spoken together, the English kept as a smaller
label beneath). `core/src/townplan/works.rs` holds a table of 30 works, each with the technologies it needs (one of), the fewest
people, how many more for so many more people, and where it stands (by the market, among the houses, at the edge, at the gates, by
the river, on the quay): taverns and inns, smiths, potters, weavers, dyers, tanners, carpenters, breweries, masons, apothecaries,
courts, guildhalls, schools, glassworks, papermakers, baths, granaries, shipyards, warehouses, a mint, libraries, barracks, printers,
an observatory, mage towers, banks, clockmakers, hospitals, foundries, a university, an arsenal. Towns also gain a district market
for each 8,000 people (to six), a fish market on a shore, and a temple for each other faith and each 6,000 people (to eight). Works
take ground that is free, after the streets and houses, from their own streams (`works/<id>/<n>`), so no street moves and a house
may be left out for one; the random stream of the rest of the plan is untouched. A plan without `spec.town` is as before. The technology ids in the table were all checked against the data. Districts and classes (step 5) are next.

Districts and classes (14 December 2026, step 5 of `town-growth-plan.md`). A town of 1,800 or more with a history (`spec.town`) is
laid out in 3 to 12 districts (`core/src/townplan/districts.rs`): centres drawn from their own stream over the town's greatest
extent (one by the market, the rest round it, further out the later they come), each given a class by the town's wealth (that
year's, from the frame's economy), whether it is a capital, whether it has a river or shore, and what it knew: noble, merchant,
artisan, lower town, works (only with smelting, iron or steam), learned (schools, libraries, universities) and garrison (standing
armies, gunpowder). The class sets the size of the houses built in the district (noble 1.3, lower town 0.82 and so on) and their roof
tone, and gives a faint tint under the streets (`l-districts`). Districts are named in the town's tongue with the class in English
beneath. The nearest centre decides the district of a house, so no street moves; plans without a history, and towns under 1,800,
are byte for byte as before (checked on a 9,000 plan). A picture only: the simulation has no classes. Not done: foreign and burnt
quarters (they need the species mix and the year's disasters), class share by regime, per-tradition versions of each class, and the
page's layer switches and legend; those are steps 6 and 7.

Circumstances in the plan (14 December 2026, step 6 of `town-growth-plan.md`, the part the frame can answer). `spec.town` now also
holds the place's magic strength (0 to 1), its mines' output and the other peoples living there (a tenth of the town or more, two at
most). New in the plan: a quarter for each other people, in the outer districts, named for the people in English ("Dwarves
quarter") with its own roof tone and tint; a pit head work where mines yield and the town knows mining or delving; a pest house
where it knows quarantine or hospitals; a ring of ward stones round the town where magic is 0.3 or more; a dashed precinct wall
about the great temple of a town of 3,000 or more that has a faith. Plans without a history are as before. Not done, as the frame
does not hold them for a past year: disease and health (burnt rows, graves), hazards and war (rebuilt or ruined quarters), the
regime (size of the noble class, the centre's building), and the climate answers (noble quarters uphill, courts where hot); the
burnt quarter; class variants by tradition. Each needs the year's data added to the frame or the annals read back, which is a change
to the engine, not the picture: for the user to decide.

Page and reference (14 December 2026, step 7 of `town-growth-plan.md`). The town page has switches for district colours and works
(`l-districts`, `l-works`; all the works, wards and the temple precinct sit in one group), and its facts text now lists the works
and their numbers, the other peoples and faiths, and what the district colours mean. `docs/reference/town-plan-design.md` says how
plans scale, what they hold and what is not done. Checked: Rust tests pass, `node --check web/town.js`, and a plan without a
history is byte for byte as before. Not checked: the page against a real history in a running server (the replay takes about ten
minutes), so the facts text and the two switches have not been seen in the browser.

Lighter great-city plans, by merging (14 December 2026). On the user's suggestion to merge many small objects into clusters, the far
houses of a plan above 15,000 people are no longer one element each: all roof slopes of one tone are written as one path (relative
strokes, so the numbers stay short), far round and domed houses likewise as arcs. Streets are written once, simplified (0.6 unit),
in `<defs>` and used three times (paving, casing, surface), where each was written out three times with a point every 8 metres.
On views over 2,000 units wide the grass ticks are thinned in step with the view, and the crowns of the woods are one path per
green, with their lights another. A 50,000-person plan: lanes 8.7 to 5.6 MB, rings 5.9 to 4.1, halls 5.3 to 3.6, courts 8.3 to
5.3, domes 5.1 to 3.8, grid 10.8 to 5.0 (the aim was 6), drawn in 1 to 5 s. Larger cities draw the same size (they are laid out at
50,000 with a wider scale). Plans up to about 13,000 people are byte for byte as before (checked on a 9,000 plan). Where the merge
shows: overlapping tree crowns of different greens in a wide view are painted by green, not strictly from the back. `core/tests/
townplan_size.rs` now asks for under 7 MB. Still not done: merged blocks as one polygon each (the near-centre houses, within 40 %
of the radius, are still individual).

Far houses varied (14 December 2026). The far houses of a plan above 15,000 people (drawn plain, merged by roof tone) now differ a
little: width and depth 0.82 to 1.22 of the house's own, the turn up to 0.15 radian either way, one of four roof tones in a 20 %
range, and about 28 % have a low annex against one end. The variety comes from a hash of the house's place, so no random number
of the plan is used and the rest of the plan is as it was (a 9,000 plan is byte for byte the same). Size changed little: 50,000
people, grid 5.06 MB, lanes 5.75 MB. A grid town's streets are still a grid; what varies is what stands in the blocks.

Scars, regime and height (14 December 2026, the rest of step 6 that needs no new simulation). The annals already say what befell a
town; `spec.town` now carries up to six events of its last 150 years (sack, razing, capture, battle, plague, and hard years of 20 %
loss or more) and its realm's regime that year (from the frame's standing realms), and the plan reads them.
- Scars (`townplan/damage.rs`): each such event (a sack or razing always; a capture or battle half the time; a plague of 8 % loss or
  more; a flood, quake, eruption or fire) marks a patch of the town, at most four, sized by the loss. What became of it follows the
  time since: within 5 years it is burnt (dark roofs, half the houses shown as dashed footings); to 25 years a shrunken town (below
  85 % of its peak) leaves it ruined and a town that held its size is rebuilding it (pale new roofs, a third of the plots empty); past
  that the shrunken town's patch is overgrown ruins and the other's is rebuilt. Plague gives 8 years of an emptied quarter and
  plague pits at the edge for 80. The data cannot say whether a quarter was rebuilt or left, so a hash of the town's seed and the
  year gives a sixth of the patches to common ground (a green, no houses) and another sixth the opposite outcome (a ruin in a town
  that grew, a rebuilt quarter in one that shrank): a town's long outcomes differ. Each is labelled.
- Regime: a feudal realm's first and second districts are noble; merchant, oligarchy and republic put merchants first and republic,
  commune and tribal have no noble quarter; theocracy puts the learned first and adds a temple; dictatorship and commune add a
  garrison quarter. A town that is not a capital has an assembly hall (merchant, oligarchy, republic, commune) or a governor's
  hall (feudal, dictatorship) by the market.
- Height: the district classes are dealt out by the height of their centres where the town's ground varies by more than 6 m: the
  noble and learned uphill, the lower town low (the first centre, by the market, keeps its class).
Plans without events or regime are as before (9,000 plan byte for byte). Checked: tests, and one plan with four events in the
viewer. Not checked: the event read-back against a real history (the replay takes ten minutes), so what the annals hold for a real
town, and `regime` in the standing realms' JSON, are as read from the code. Not done: courts where it is hot, class variants by
tradition.

Region map plan (14 December 2026). At the user's request, with five reference maps, `docs/region-map-plan.md` sets out a detailed painted
region map drawn on the server from a selection box of the atlas locked to the ISO A-series ratio: what each part of the references
comes from in the simulation, how it would be drawn (ground, banded sea, symbols merged by tone, rivers, roads, places, names,
furniture), a page with export, seven steps, and five decisions for the user. Nothing built.

Region map, steps 1 and 2 (14 December 2026, `docs/region-map-plan.md`, with the recommended choices). The atlas has a "Region map…"
button: a frame locked to the ISO A-series ratio (`web/regionbox.js`) is laid over the map, moved by its title bar, sized by its
corner (the ratio is kept), turned between landscape and portrait, and says how many km it is across (read at its centre, so it
follows the map's zoom and projection); the map beneath still pans and zooms. "Draw map" asks `/api/history/regionmap?lat=&lon=
&width_km=&portrait=&year=` and shows the SVG in a dialog, to save as SVG or as an A4 PNG (3,508 px). The server draws it in
`core/src/regionmap.rs` about the window's centre (azimuthal equidistant, as the region export; 20 to 12,000 km across): the
elevation and water rasters sampled bicubically (a bilinear sample's hill shade shows the raster's pixels as a grid), the world's
climate blurred and read through a wobble so its cells do not show, finer land from noise on the real elevation (rolling hills,
ridged crests where it is high or rough) and a ragged coast, both functions of place on the globe so a coast looks the same in any
window that holds it; the sea from shallow to deep by distance from the shore and depth, three pale rims at fixed widths and a
soft band; land colour from rain, temperature and height, lit from the north-west; the coast in ink; frame, title plate, scale bar
with a round number of km and a compass. The picture is one embedded PNG (about 950 x 660 cells) under vector lines, 0.3 to
1.1 MB, drawn in 0.3 s. Checked: a test (`core/tests/regionmap.rs`: same window same file, both ratios, windows off the scale
refused), and the whole chain in the browser on a scratch history (box, draw, dialog). Not done: rivers, roads, symbols, places,
borders, names (steps 3 to 6), the viewer's layer switches and export sizes (step 7); the larger windows show a plain deep sea.
Small refactor: `region_map.rs` shares `Field`, `inverse`, `bilinear`, `encode_png`, `base64` and `contours_on` with the new module.

Region map, step 3 and part of 5 and 6 (14 December 2026). The picture now carries the year's own data: rivers from the world's river lines (only those with enough flow for the window's size, wandering and smoothed, widening downstream, with a pale core and dark edge), roads and sea routes from the year's network (roads pale with a dark edge, busier wider; sea routes dotted), and places: a village of a few roofs, a town, a walled city with a keep, and a bigger keep for a realm's capital, each with its name in the town's language, placed greatest first and kept clear of those already set down (up to 60 icons). Checked against the long history ('Year 6000', 2,890 places, 6,287 routes): a 600 km, a 2,500 km and a 150 km window all draw in 0.33 s at 0.3 to 0.8 MB, names do not collide, roads reach the places. The page's status line listed the made-up peoples by their placeholder ("Unique people 1") after a start; `runner.rs` now reads the names once the engine is made. Not done: mountain and tree symbols, ruins, mines, volcanoes, borders, the legend and banner, the viewer's layer switches; the window is not clipped to land for routes that cross small islands at small scales.

Region map, step 4: symbols (14 December 2026). `regionmap.rs` now sets down mountains (a lit and a shaded face, snow-capped above about 2,900 m or in the cold), hills, broad-leaved trees (three greens, with trunks) where it is warm and wet, pines where it is cold, and dune strokes where it is dry, each kind on its own jittered grid (spacing 10 to 24 drawing units, so none line up), accepted by the ground under it (height, rain, temperature) times a clumping noise so woods and ranges have edges; sorted from the top down so nearer ones overlap; every symbol of one tone is one path, so the file grows by 0.3 to 0.9 MB. Symbols keep 17 units clear of towns, and are drawn under rivers, roads and places. First tries had solid mountain fields; spacing and acceptance were cut until ranges read as ranges. Checked on a fresh world (a snowy range, a wooded plain) and on the long history ('Year 6000', 900 km and 3,000 km windows around its busiest country: 1.3 to 1.8 MB, 0.7 to 0.9 s, towns, roads and rivers readable through woods). Not done: ranges along ridge lines (mountains are scattered by height, not strung along crests), lakes and marsh, ruins, mines, volcanoes, borders, legend.

Region map, steps 5 and 6 (15 December 2026). The picture now shows who holds the land and what lies on it, all read from the year's frame: each realm tints its ground (16%, the colours of the region export), with its border drawn in a darker shade of its colour (dashed, over a pale halo) and its name in spaced capitals over the middle of its land when it holds more than about 1% of the picture; ruins (towns no longer lived in that the annals say were abandoned, or 'abandoned' in a world without realms) as a broken wall with the old name in the small windows; mines (crossed picks before an adit, one to a patch, at most 40, windows under 4,000 km); the world's volcanoes as dark cones with a red crater and smoke; a legend plate (realms in the picture, then the signs in use); and a title named for the greatest town in the window ("The country round Maropsi"). Realm ground is the realm of the land row under each cell, the lookup wobbled so a border is not a staircase of world cells, land the raster calls sea taking the realm beside it, and one majority-filter pass. Checked on the long history ('Year 6000', 1,200 km and 4,000 km windows about its busiest country): 1.9 and 2.8 MB, 1.2 and 0.8 s; borders, realm names, legend, title and ruins show. Not done: ridge-line ranges, lakes and marsh, a banner with the realm's arms, the viewer's layer switches and export sizes (step 7), the design reference.

Region map, step 7 (15 December 2026). The dialog now holds the picture inline (not as an image), with a switch for each layer the picture has (borders, realm names, symbols, rivers, roads, ruins, mines, volcanoes, places, place names, legend, title, scale, compass); Save as SVG writes only the layers switched on, Save as PNG offers Screen 1,600, A4 3,508, A3 4,961 and A2 7,016 px on the long side. Checked in the browser on a fresh history: switches appear for the layers present, switching symbols off hides them and the saved SVG shrinks (1.20 to 1.10 MB), a PNG is made. The size and speed measures of the long history were kept as they were (1.9 to 2.8 MB, 0.8 to 1.2 s), inside the aim, so there was no change to the drawing. `docs/reference/region-map-design.md` written; `region-map-plan.md` marked built. Not checked: the PNG at A2 in a low-memory browser (an alert tells the user to choose a smaller size if the canvas fails).

Region map: mountains by terrain, lakes, marsh, arms (15 December 2026). Mountains were scattered by height on a screen grid, so a bigger or smaller window changed their number. They are now the peaks of the drawn terrain (at least 1,000 m and 40 m above their surroundings), taken highest first and kept 39 km apart (held to 20 to 60 drawing units), so a range is a string of peaks along its crest and the count follows the mountainous ground; the spacing also sets the symbol's size. Lakes have an ink shore over a pale band (`l-lakes`). Marsh (the world's waterlogging) greens the ground and gets reed tufts and standing-water strokes where it is low and wet. Each realm has arms made from its id and colour (six divisions, six charges, tinctures that read on the field), shown as shields in the legend and as a banner on a pole over its capital (`l-banners`); both are switches in the dialog. Checked on the long history (a 1,200 km window of mountain country shows spaced peaks on crests; a country with lakes shows shores, six realms in the legend with arms, a banner over the capital) and on a fresh world; tests pass. Not done: marsh edge lines, lake names, other styles.

Region map: overlapping peaks sized by height, clear of lakes (15 December 2026). Peak symbols are now 1.35 times the spacing wide (0.6 to 1.5 times by the peak's height, so a tall peak is a bigger symbol) and overlap into ranges; the spacing stays tied to ground (39 km), so the number of peaks follows the mountain ground and a zoom in makes the same peaks larger instead of adding more (test windows over one range: 626, 180, 43, 8 peaks at 2,400, 1,200, 600, 300 km). A peak whose base would touch a lake or the sea is dropped, and trees, hills, dunes and reeds keep 5 units off a lake. Lake labels were asked for when the simulation has named the lake: it names none (only towns, realms, peoples, faiths and rulers have names; a lake is only a mark that a town's name can use), so nothing is labelled; coining lake names from the tongue of the land around would be new. Tests pass.

Region map: lake names (15 December 2026), asked for as coined names. Lakes of three raster pixels or more (about 1,100 km2) that lie whole in the picture are named in italic capitals (`l-lakenames`, a switch in the dialog), largest first, up to 16, each kept clear of the others; the letters grow with the lake and the name sits over a wide lake or above a small one. The name is coined as the history coins place names (a word for a lake and a marking word in the tongue of the land beside it; where no one speaks, the nearest tongue spoken), seeded by the lake's lowest raster pixel so it is the same in every window; nothing is written to the history. Checked with the example run on the engine's first frame (three windows) and on a Year 6000 replay of the first try, which showed that the world's lakes are small (largest about 70 pixels of the picture, in chains along rivers) so my first limits named none; limits are now in raster pixels. The long history was not re-viewed with the final limits (a 20-minute replay), so the labels' look on it is unchecked. `region_map_pic` takes FRAME=1 to draw with the first frame (languages, no towns).

Opening and saving long histories: short-term fixes (15 December 2026, `docs/reports/open-save-investigation.md`). The engine thread now reads its channel between the years of a replay (opening a save, branching, going back): a question for the engine gets 503 `{"error":"still loading the saved history","loading":true,"year":Y,"to":T}` at once, a save asked for meanwhile is refused with that 503 (the save being opened is on disk already), and Stop ends the replay, so closing is quick (`Runner::close` waits 5 s at most). The replay of a save records its frames privately and shows them all when it reaches the saved year, so the maps no longer redraw it; `/api/history/status` has `loading: {year, to, what}`. The realm map and world viewer show "Loading saved history: year X of Y" with a bar, ask for no year while loading, keep one status and one year request out at a time, and take 503 as a state. A history opened from a save counts as saved (no duplicate Autosave), the `pagehide` save is skipped after the world has closed or while loading, the window skips its autosave while loading, and its engine timeout is 30 s, not 600 s. Measured on the scratch copy of `testearthdeux`, "Year 6000" (release, one server): during the replay `/network` 503 in 2 ms, `history_save` 503 in 8-63 ms (0.87 s in the first seconds, while the bundle loads), status 200 in 2 ms, close 0.09 s (before: 964 s, 953 s, and a wait for the whole replay); the page kept updating past year 501 and 671; the replay ended at year 6000 with no digest error; afterwards network 0.42 s, save 0.25 s, close 1.7 s. The replay still takes about 15 minutes (only snapshots remove that). Test: `core/tests/loading.rs`; `cargo test --release` passes. Not verified: the page's final landing on 6000 (the hidden browser pane had throttled its timers, last seen at 5,974 of 6,000), the Tauri window's close path (built by reading only), memory at year 6000.

Saved histories with state (15 December 2026, `docs/snapshot-plan.md`, `docs/reports/snapshot-spike.md`). The spike (random draws stateless; a plain derive writes the whole engine; the tongues are what grow) led to a hand-written state format: `core/src/snap.rs` with `Snap` and `Restore` and the macros `snap_struct!` and `snap_part!`, which list every field of every stateful struct as saved, kept (made again by `Engine::new`), land-dependent (written only once the land has changed; the world itself is made again from the sunderings) or skipped, with no `..` so a new field does not compile until placed. Save format 2 holds the recipe plus a deflated `.state` file; opening reads the state into an engine made as usual, checks year and digest, and lands at once (a year-6000 history in about 4 s, against about 16 minutes); a state that will not do (another `STATE_VERSION`, damaged, other digest) falls back to playing the recipe again. The user chooses the kind when saving (`kind` on `history_save`, a selector on the world viewer and the realm map with an explanation; the window's Autosave is with state). Measured on `testearthdeux`: 139 MB raw and 44 MB deflated at year 500, 274 MB and 98 MB at year 6000, loaded engine byte-identical to the straight run at every mark. Tests: `tests/state_roundtrip.rs` (six worlds, four with land change, orders before and after the save) and the new cases in `tests/loading.rs`. A comparison on the user's world found three tongues tables that `reland` rewrites and that the test worlds had not exercised. Not done: checkpoints (decided against), the size of the borrowings log, and frames of the years before the saved one.

Charts of an opened state (15 December 2026). A state save does not keep the frames (all 121 of a 6000-year history are 564 MB raw, 55 MB deflated), so it keeps the summary of each recorded year in the save (`past`: people, farming share, languages, places, realms, sea stage) and `Runner::status` merges those rows into `series` for years that have no frame. The charts of an opened state reach back to year 0; the maps of the years between are still not there (going back or branching replays from year 0). Test: `tests/loading.rs`. Not clicked through in the web pages.

Shared symbol set (16 December 2026). `web/symbols.json` now holds the map symbols once, as SVG path data in a box 20 wide with colour variants, plus a table of rules that picks a tree from a place's mean temperature and rain: jungle, bamboo, palm, acacia, cactus, scrub, olive, cypress, broad-leaved, birch, conifer, tundra shrub, and a volcano (cone, red crater, lava streak, smoke) and a field. The server serves it (`/symbols.json`) and the Rust engine reads the same file (`core/src/symbols.rs`, `include_str!`). The region map picks trees by those rules (thinned where the woods are felled), draws fields where the frame says land was cleared, and draws volcanoes with the shared cone; the atlas loads the file, draws the trees of the climate in place of its three, and draws volcanoes (strongest vents, none within 14 raster pixels of a stronger one); town plans mix in acacia, cactus, scrub, olive, cypress, birch, bamboo and tundra shrub for their climate. Naming and the simulated history are untouched (the town plans' random draws moved, so plans differ in detail from before). Checked: tests pass; region windows over a fresh world show palms/acacia/scrub/cactus/olive/cypress/birch/jungle where expected; atlas renders without console errors. Not seen: the new town trees and the region-map volcano and fields on a long history. Volcanoes are not on town plans (the plan spec carries no vent flag).

Fantasy symbols designed (16 December 2026). Ten landmark symbols added to `web/symbols.json` under group `fantasy`: wizard's tower, portal, catacomb, dragon's lair, standing stones, ruined temple, giant tree, crystal node, cave mouth, fairy ring, each with three colour variants. Checked on a preview sheet in the browser and the region map test still passes. Nothing places them: the simulation has no sites yet. `docs/reference/fantasy-symbols.md` lists what each stands for and the hooks a site system could use.

Fantasy symbols: floating island and sunken city (16 December 2026). Two more landmarks in `web/symbols.json`: `floating_island` (rock underside, grass top with tree and hut, waterfall, shadow below) and `sunken_city` (pool with pale walls under the water and a broken spire), three variants each, checked on a preview sheet. Still not placed by anything. `docs/reference/fantasy-symbols.md` updated.

Fantasy symbols: ten more (16 December 2026). Haunted hold, witch's hut, giant skeleton, shipwreck, troll bridge, gallows tree, obelisk, colossus, kraken and tent camp added to `web/symbols.json` (group `fantasy`, three variants each), checked on a preview sheet; the set is now 22. Still placed by nothing. `docs/reference/fantasy-symbols.md` lists each and what it could stand for.

Fantasy symbols: lighthouse, barrow mound, battle field, monastery, dwarf gate (16 December 2026). Five more in `web/symbols.json` (the set is now 27), checked on a preview sheet. The dwarf gate is used already: the atlas draws it for deep towns (half or more of the people under the mountain) in place of the old deep-town mark. Not seen on a real history (no scratch history has deep towns yet), so the size and look beside the labels are unchecked.

Settlement styles by people (16 December 2026, `docs/reference/settlement-styles.md`). The atlas drew the dwarf gate for every cavern town; it now draws it only for a people that lives under the mountains. Each species has a style (`common`, `delve`, `sylvan`, `tide`, `desert`, `steppe`): the scenario's new optional `style` key, else one derived from its traits (`Species::settlement_style`). `views::network` gives each place the style of its most numerous people, and the atlas draws twelve new symbols (`home_<style>_<village|town|city>`, three sizes for four new styles) or the gate, with a gold crown on a capital. Checked on a scratch history to year 1654 with styles set in the scenario: the tide huts at the biggest town drew correctly and the style reached the atlas for 120 places. Not seen: the other styles on the map, the derived styles on a history with delvers leading towns (none of the scratch run's towns were led by them), and the region map and world viewer, which still draw plain marks. Cultural change of style and generation-time assignment for unique peoples are designed, not built. The full test suite passes.

Settlement styles on the region map (16 December 2026). `regionmap.rs` now draws a town of a people with a style as that style's symbol (`home_<style>_<tier>` or the dwarf gate; 1.5 to 3 times the symbol size by town size, a gold crown on a capital), and keeps the cluster of roofs for common towns. The style comes from the shared `views::place_style`, also used by the atlas. Checked on a scratch history (year 1529, styles set in the scenario): the tide town Umuneka drew as stilt huts with a boat at 90 km across, and the symbol definitions are written once per picture. Not seen: the other styles and the gate on a region map, and the sizes after a final enlargement (scales raised from 1.2 to 1.5 for villages and so on).

Simulation development plan (16 December 2026). Read the research sheet v5, the QC fix log, the dossier roadmap and the engine's annals, realms and scenario code, and wrote `docs/simulation-development-plan.md`: step 0 a read-only harness and cause-chain readout (the stats baseline has no realm, war or succession measures), then succession, a bounded elite share with internal-war hazard, realm-lifetime tests, plague, interstate war, regional climate and collapse, fiscal anchors, technology, transport; each with measured targets, a held-out test and an ablation switch under a new `[mechanisms]` section (default off). Five decisions are listed for the user. No engine code changed; waiting for the go-ahead.

Settlement styles: set at generation and changing with the culture (16 December 2026). Unique peoples now get a style when generated, from the home they were made for (`app.rs`, no random draw spent). A people's way of building is a new choice in the culture layer, `dwelling` (the 23rd of `culture::SLOTS`), picked at its founding by the style of its speakers (and a little by the land), kept by daughter languages, and changed by the layer's own means: land, borrowing from rulers, trade and neighbours, and drift (floor of 0.2 so a style taken up is kept). A settlement takes the style of the language spoken in it that year (`Culture::dwelling_at`, `views::place_style`); the atlas, the region map and the people's dress text ("They build their homes on stilts over the water") use it, and each change is told in the dress history ("Came to live in felt tents, as the Kimayapa did (through trade)"). The culture layer is read-only and has its own chance, so the history is unchanged; `STATE_VERSION` is now 2, so states saved before are played again. Checked on a scratch history to year 3000 with styles set in the scenario: places showed tide, steppe and common, 22 places changed from tide to steppe between 2000 and 2500 and 152 between 2500 and 3000, and three kinds of told change appeared (through trade, as fashion changed). Not checked: whether the change is too fast or too slow in other worlds (the tide-to-steppe shift of 152 places may be one language replacing another), the Python-side culture comparison (the Rust culture has 23 slots, Python's 22: no test compares them), and the new town-plan or world-viewer use. All tests pass.

Plan update (16 December 2026): the user's proposals added to `docs/simulation-development-plan.md`: a realism selector (realistic, enhanced, fantastical) in the history wizard, and populating steps P1 to P4 (underground food and early delving, steppe confederacies after Barfield, territory claims not tied to towns, coverage check), with causes read from the code for the empty map and the missing steppe realms. Still a proposal; no engine code changed.

Woods as masses (16 December 2026). A wood is now drawn as one fused canopy with trees on its rim and clumps through its middle, in place of scattered trees. Region map (`symbols()` in `regionmap.rs`): where the dense trees (broadleaf, conifer, jungle, birch, bamboo) stand at density 0.5 or more, crowns on a 7.5-unit grid are written as one path per kind and patch shade, outlined once and filled once (the symbols' own stroke-then-fill trick), so the edge scallops; single trees stand on the rim (where a point 11 units off is not wood), and four new `grove_*` symbols (five fused crowns, `web/symbols.json`, group `forest`) fill the interior; all are set back to front. The tree kind follows a smooth noise over the climate's choices so a wood is one kind over a stretch. Crowns are relative moves with whole numbers, which cut the first version (about 3.4 MB for a 150 km window) to 1.8 MB; 600 km 1.4 MB, 2,500 km 1.7 MB. Atlas (`canopy()` in `atlas.js`): a fused canopy is put under the trees where three or more thick-climate trees (Af, Am, D with rain over 300, C with rain over 650 but not Cs) stand within 1.7 tree widths, at every zoom. Sparse trees (palm, acacia, olive, cypress, scrub, tundra) are unchanged. Checked on a scratch history (year 50) at 150, 600 and 2,500 km and on the atlas at world zoom: woods read as masses with ragged edges. Not checked: very close atlas zoom, cold-climate woods in the region map (only the jungle and temperate coast were viewed), the time to draw a big window, and the other maps (world viewer, town plans). The region-map test suite passes; `cargo test` as a whole did not build here because another session's `examples/realms.rs` is mid-change.

Step 0 and populating the map (16 December 2026). The user said to build now. Added: read-only cause-chain functions on the annals (`ancestry`, `descendants`, `depths`, `chain_stats`, tested); `core/examples/measure.rs` (realms, reigns, wars, coverage by terrain and species, cause links); a `[mechanisms]` scenario section with a realism setting (realistic: today's engine and the default for a file that says nothing; enhanced: early delving, herder confederacies, hubs and claims; fantastical: also food under the mountains) and a Mode control in the history step (new worlds default to enhanced); `STATE_VERSION` 3. Measured over six 3,000-year runs: forest folk made no towns and halls averaged six a run before; enhanced gives 123 forest towns, double the highland towns and double the land inside a realm's territory, fantastical 56 halls. Default histories are unchanged (same totals as the committed HEAD on `poc`). The golden `rust_stats.json` already differs from HEAD (41 of 470 measures, sea stage first) before any of this, so it was not re-recorded. Not done: the research steps, a confederacy tribute or raid mechanism, claims that the history reads, wiki sorting. See `docs/reference/realism-and-mechanisms.md` and `docs/reports/engine-baseline-vs-targets.md`.

Map tuning (16 December 2026). Confederacies were rare because dry-grass hubs seldom reached the 500 people a founding needed: founding now needs 250 and claims reach eight rows. Over three worlds (seed 1) confederacies standing went from 1 to 2 (enhanced) and 1 to 24 (fantastical); realms standing 53 to 63 and 63 to 91. Tests pass. See the tuning section of docs/reports/engine-baseline-vs-targets.md.

Atlas trees brought down to the mountains' size (16 December 2026). The shared trees were drawn life-size on the atlas (a tree as wide as a mountain and half again as tall), and the fused canopy under them made them look larger still, so woods dwarfed the mountains and volcanoes beside them. `symbol()` now draws the tree symbols (`TREE_ART`) at 0.75 of the size given (`TREE_SCALE`), and `canopy()` sizes its crowns from that and joins trees within 1.3 of their full spacing. Region map unchanged. Checked at world zoom on the scratch history only; not compared at the closer atlas zooms.

Region-map rivers: under the trees, cut at the coast, smoothed (16 December 2026). Three faults in `rivers()` of `regionmap.rs`. They were drawn over the trees (now before `symbols()`, over the ground and under trees and mountains); they ran out over the sea (the land field was passed in and not used: a line is now cut where the painted land falls under 0.4, so a river ends at the shore); and they ran in straight lengths with corners, because the river data is coarse and was only corner-cut twice (a Catmull-Rom spline through the wandered points, five steps a span, now replaces the corner-cutting). Checked on the scratch history at 12N 96E and 58N 90W, 400 km windows: rivers lie under the woods and stop at the coast and bend smoothly. A river now disappears where a wood stands on it. Not changed: roads, ruins, mines and volcanoes are still drawn over the trees; the river data and flow threshold are as before; the spline was not checked against the tests of other windows or the atlas.

Smaller trees, larger mountains and volcanoes, volcanoes cleared of mountains (16 December 2026). Atlas (`atlas.js`): trees draw at 0.6 of their size (`TREE_SCALE`, was 0.75), mountains and hills at 1.35 times (`RELIEF_SCALE`), volcanoes at 14 to 46 pixels (`ventSize`, was 10 to 34) and vents are kept 22 raster pixels apart (was 14); mountains, hills and trees give way within a cone's reach of a vent (`underVolcano`), in both the far and the close drawing. Region map (`regionmap.rs`): the vents are found once (`vent_points`) and passed to `symbols()`, which leaves mountains, hills and trees out under each cone; the volcano scales with the peak spacing of the picture (1.1 of it, `vent_scale`, was a fixed 1.2 and so tiny beside the mountains of a wide window). Mountain sizes of the region map are unchanged. Checked on the scratch history (year 50): atlas at world zoom and one step closer, and a 2,000 km region window among high ranges: volcanoes stand clear among the peaks. Not checked: the year-6000 history from the screenshots (about 20 minutes to replay), the atlas at its closest zoom, and the tooltips or hit areas for volcanoes, which I did not touch. A 1,500 km window on the scratch world held 26 vents in a field, so volcanoes may look crowded there.

Region map: towns kept inside the frame, mountains and hills placed less like a lattice (16 December 2026). (1) The town marks, their banners and names, the ruins, mines and volcanoes were not clipped to the sheet, and the larger tree-house marks of the sylvan peoples stood out over the border and the title; all are now clipped to the map area like the rest (`clip-path="url(#sheet)"`). (2) Peaks were chosen highest first and kept a fixed distance from the next, which set them in even rows of identical cones. Now the least distance varies by peak (0.6 to 1.0 of the spacing), each stands a little off its cell's centre (up to a quarter of the spacing across), width varies 0.78 to 1.22, height a little, and the apex leans by up to 15 per cent of the width. (3) Peaks were merged into one path per tone, so outlines showed through the cones in front; each is now its own light flank, shaded flank and outline, from the back forward, so peaks overlap solidly. (4) Hills grow with the peak spacing of the window (up to 3 times, and fewer of them), so foothills keep their proportion to the mountains of a wide window. Checked on the scratch history (year 50) in a 1,000 km window of a range with volcanoes; the clipping only in the markup, as the scratch history has no town at an edge. Not checked: the year-6000 window of the screenshot (the history takes about 20 minutes to replay), or the look of hills (still small arcs).

Town plan labels (16 December 2026). Checked on Anemvlos (50,000 people, a coast city) from the user's year-6000 state save (loaded in seconds). Faults: labels were set in the order they were made and, when one hit another, slid a little and were drawn over it anyway; quarters whose centre lay in the sea were named out on the water; the kind of quarter and the English name of a work were separate labels set 12 units under their name, which at a city's type size sent them off to other places; the same quarter name stood twice; street names ran under the quarter names. Now (`names()` in `townplan/build.rs`): labels are placed largest type first; one that finds no clear place after a small slide is left out; none lies on water (a label on water is moved inland toward the middle of the town, or dropped; the harbour's name is exempt); the title and the scale are kept clear; the stretch of a street that carries its name is kept clear; a quarter's name is set once; and a quarter's kind or a work's English name is part of its name's label (two lines), so it stays under it. Labels fall from 102 to 29 over the whole of Anemvlos. `examples/plan.rs` takes PLAN_SPEC=file.json to draw a spec as the engine built it. Not checked: other cities (the small and mid towns draw, but I only looked at Anemvlos), the world viewer's use of the same plans, that dropping labels hides no name the page lists elsewhere, and cavern towns. The labels the plan keeps may differ from before, and the larger works (temple, market) can lose their label to a nearer, larger one.

Atlas roads and sea routes scale with the zoom (16 December 2026). Roads were banded by fixed flow (under 0.1, 0.1 to 0.3, over 0.3); in the year-6000 history of the library 40 per cent of land routes were over 0.3, so a world's worth of roads was drawn at the heaviest weight, and the width grew 3 times with zoom on top, with a wide pale edge. Now routes are ranked by flow within their kind (land, boat crossing, sailing lane, ocean lane) and drawn in four bands (the busiest 6 per cent, the next 14, the next 30, the rest 50: `ROUTE_RANKS`), each shown only from a zoom at which there is room for it (land 0, 2.5, 6 and 14; boat crossings 0, 1.5, 4, 10; the long lanes, few, from 0 or 0.8 or 2: `ROUTE_ZOOM`), widths 0.9 to 2.6 pixels (were 1.2 to 2.8), growth with zoom capped at 1.6 times (was 3), and a narrower, fainter edge. The gold trade-route highlight now marks the busiest 6 per cent of each kind, not every route over 0.3. Checked in the atlas on the year-6000 state save at three zooms: from far off a few great roads and the lanes, filling in as the view nears; the closest view is much calmer than before. Not checked: other worlds and years (the cut is by rank, so it should hold), the region map (its roads are drawn by the server and are not changed), the exported image sizes, and whether the zoom thresholds suit a small screen.

Atlas route lines thinner (16 December 2026). On request, the four route bands are now 0.65, 0.95, 1.35 and 1.9 pixels wide (were 0.9, 1.3, 1.8, 2.6) and the growth with zoom is capped at 1.4 times (was 1.6). Constants only (`ROUTE_RANKS`, `boost` in `drawRoutes`); not looked at on a map after the change, and the thinnest bands may be faint on a pale land colour.

Atlas: every settlement shows when close (16 December 2026). With "Icon detail" at its least, the weight cut and the gap between icons never relaxed, so small places stayed hidden at any zoom. In `web/lore.js`, `filling(zoom)` now eases both away between zoom 30 and 120 (the closest view is 250), so from zoom 120 every settlement is shown whatever the slider says; the slider still decides how soon they arrive. Checked on the year-6000 state (2,890 places) by calling `Lore.prominent` at slider 0, 50 and 100: at zoom 120 and 250 all but one (2,889) pass at every setting (the one is dropped by the crowding gap at the test's synthetic screen positions); at zoom 80 slider 0 shows 2,435, at 30 it shows 903. Not looked at on screen, and at full detail very close icons may overlap in dense regions. Names use the same weight, so they follow.

Atlas route lines thinner again (16 December 2026). Band widths now 0.45, 0.6, 0.85 and 1.2 pixels (were 0.65 to 1.9), zoom growth capped at 1.25 times, pale edge 1.8 times the line (was 2). Constants only in `ROUTE_RANKS` and `drawRoutes`; not looked at on a map. The thinnest bands are faint by design and may look broken on some screens; the busiest are still the clearest.

Atlas: route width slider (16 December 2026). A "Route width" slider beside Icon detail (`#routeWidth` in `atlas.html`, `routeWidthScale()` in `atlas.js`) multiplies every road and sea-route width by a quarter at the left, 1 in the middle and 4 at the right (powers of two); it starts at 35 (about 0.66 times) and is kept between visits in localStorage. Dashes of sea routes follow the width by its square root, so thin lines are not all gaps. Web-only; not looked at in a browser (only the script's syntax was checked), and exports use whatever the slider is set to.

Region map farmland as a patchwork (16 December 2026). Cleared land was a scatter of small field marks (the `field` symbol), which read as speckle over farmed plains. `farmland()` in `core/src/regionmap.rs` now draws it as parcels seen from above, in the layer `l-farms` under borders and rivers: the ground is cut into 80-pixel blocks (nearest of jittered seeds), each with its own direction, laid out in rows (some brick-bonded) of rectangular parcels of 8 to 20 pixels; every parcel takes one of six muted green and ochre tints, is edged by a thin olive hedge line, and 45 per cent carry three furrows; parcels are kept to cleared, dry, low, non-marsh land whose four corners are all farmed and which lies clear of towns, thinning to a ragged edge as the cleared share falls. Merged into one path per tint (about 0.3 to 0.5 MB of a map). Woods: cleared land had almost no trees (the felling factor removed 100 per cent, so Umoneka's map held 5 trees where the realm map shows many); the climate's trees now keep up to 30 per cent through cleared land, and a new loop adds copses and hedgerow trees to farmed ground in clumps (the climate's tree, else broadleaf, or pine when cold), drawn over the parcels. Still pure drawing: no change to the random stream or history. Checked on the user's year-6000 state at Pakahei (331 km) and Umoneka (229 km): continuous satellite-like farmland, with clumped trees through it. Not checked: other climates (rice terraces, vineyards, steppe), the cost on a very wide map, the PNG export of the new layer, or any map near the frame's edge. The old `field` symbol is still in `symbols.json` for the atlas.

Realm map: Close world button (16 December 2026). The realm map's toolbar has a "Close world" button beside Save this history (shown only where the app serves, like the save buttons). It does what the world viewer's does: saves the history as the "Autosave" if it has frames, is not still loading, and is not the year this page just saved, closes the world (`/api/app/close`) and goes to the worlds page. A failure to save stops the close and says why. Web-only (`atlas.html`, `atlas.js`). Checked: with a world open and no history started, the button closed it and landed on "Your worlds". Not checked: the save-then-close path with a long history (it uses the same call as the world viewer), and the Chronicle book and Town plan pages have no such button.
