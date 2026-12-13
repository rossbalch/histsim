# Deepening the history simulation

Research report, 13 December 2026. No code was changed. Written against `main` as of this date (Python reference in `histsim/sim/*.py`, Rust port in `core/src`).

## Summary

The simulation is already wide: land, farming, trade, economy, plague, realms, regimes, treasuries, characters, faiths, languages and hazards all exist, and the annals already record causes (`causes=[...]`, `why=[...]`) for most events. What it lacks is **memory and stored pressure**. Most causes are *instantaneous* (a hazard this turn, a motive computed from this turn's state) and most state is a *scalar* (unrest, loyalty, a faith's label). The best-regarded systems get their depth from things that **accumulate and then discharge**: grudges, claims, elite frustration, collective cohesion, doctrine, individual ambitions, scars on the land.

Seven gaps stand out from the code (section 3), and the ranked proposals (section 4) address them. In short, in order of value for effort:

1. A read-only **causal-chain and stress readout** (small, no parity risk, and it is the instrument for judging everything else).
2. A **grievance and claims ledger** between realms, faiths and peoples, with slow decay (medium).
3. **Cohesion (asabiya) and elite-pressure stress** per realm, in the style of Turchin's structural-demographic work (medium to large).
4. **Doctrine-carrying faiths**, written as data rows like the existing regimes and stances (medium).
5. **Disaster legacies** (marks that change later responses) (small to medium).
6. **Individual goals** for characters, plus an event-first **myth layer** for the deep past (medium).
7. **Overlordship, tribute states and coalitions** (large; most invasive of the war code).

Every proposal is built as a switchable part following `histsim/sim/parts.py`, with new keyed chance systems, so a scenario with it off keeps today's digests. That is the cheapest way to keep the Rust against Python parity tests green.

## 1. What the well-regarded systems do, and what they cost

Caveat on evidence: the paper-based entries below were checked through search summaries of the papers' abstracts and pages, not by reading the full texts. The Dwarf Fortress, Crusader Kings, Victoria and RimWorld mechanism descriptions rest partly on developer diaries seen through search and partly on general knowledge and the earlier notes in `docs/research/civilisation-simulation-notes/`. Treat the "cost" column as informed judgement, not measured fact.

| System | Where the depth comes from | Cost to build (judgement) | Lesson for us |
|---|---|---|---|
| **Dwarf Fortress** worldgen and Legends ([wiki: World gen](https://dwarffortresswiki.org/index.php/v0.31:World_gen), [wiki: Legends](https://dwarffortresswiki.org/index.php/v0.31:Legends)) | History is simulated for a chosen number of years from many interacting entities (civilisations, individual figures, sites, deities); the Legends view lets you browse the result. Creation myths and magic were later planned as generators that shape civilisations ([PC Gamer on myth and magic](https://www.pcgamer.com/uk/dwarf-fortress-creator-tarn-adams-talks-about-simulating-the-most-complex-magic-system-ever/)). Depth is *breadth of individual entities that all keep records*. | Very large; two developers over many years. | Individual figures with their own records and a browsable cross-referenced history. We have this partly (annals, characters). |
| **Caves of Qud** history ([Grinblat and Bucklew, PCG workshop 2017](https://pcgworkshop.com/archive/grinblat2017subverting.pdf)) | Does *not* simulate cause and effect. A state machine and replacement grammar decide an event happened, then invent a plausible reason afterwards ("historical rationalisation"). Different retellings of one event come out contradictory on purpose. | Small to medium; very high flavour per line of code. | A cheap, read-only mythic layer for the *deep* past and for disputed accounts. Complements, not replaces, the causal simulation. |
| **Crusader Kings 3** ([dev diary: schemes, secrets and hooks](https://forum.paradoxplaza.com/forum/threads/ck3-dev-diary-5-schemes-secrets-and-hooks.1289167), [dev diary: stress](https://admin-forum.paradoxplaza.com/forum/developer-diary/ck3-dev-diary-31-a-stressful-situation.1399764/page-2)) | People are bundles of traits and relations (opinion, hooks, secrets, rivalries). They *pursue schemes with goals* over time, and acting against one's own nature builds stress that changes behaviour. Events are weighted lists fired from regular pulses ([earlier notes](civilisation-simulation-notes/dramatic_events.md)). | Large (a decade of Paradox content and tooling), but the core loop (goals, opinions, hooks) is modest. | Characters with *goals* and *ledgers of who owes whom*. Our characters have bonds and callings but no goals. |
| **Victoria 3** ([dev diary 6, interest groups](https://forum.paradoxplaza.com/forum/developer-diary/victoria-3-dev-diary-6-interest-groups.1481423/latest), [dev diary 14, political movements](https://admin-forum.paradoxplaza.com/forum/developer-diary/victoria-3-dev-diary-14-political-movements.1490045), [dev diary 41, revolutions](https://www.paradoxinteractive.com/games/victoria-3/news/dev-diary-41-revolutions)) | Population groups carry politics: interest groups with clout and approval, individuals who become radicals or loyalists, movements that organise an armed rising when radicalism passes a threshold. Cause and consequence are legible in the UI. | Large: needs pops, goods, laws. | The pattern *stored discontent, then a threshold, then a rising* is cheap to copy at a coarse level (three or four estates per realm). |
| **Cliodynamics: structural-demographic theory** ([Turchin's framework page](https://peterturchin.com/research/structural-demographic-theory)) | Three accumulating pressures: mass immiseration, elite overproduction (more aspirants than offices), and state fiscal distress. Their combination (the Political Stress Indicator) correlates with instability; pre-industrial "secular cycles" last about 300 years, with a shorter 40 to 60 year instability rhythm. | Small as a model (a few coupled variables per polity). | Strong fit for our realms: we already have people, wealth, treasury and unrest. We lack the *elite* variable. |
| **Cliodynamics: metaethnic frontier and asabiya** ([Historical Dynamics, summaries](https://www.econlib.org/library/Columns/y2016/KlingTurchin.html), [Turchin's state formation page](https://peterturchin.com/topics/state-formation-and-empires)) | Collective solidarity (asabiya, after Ibn Khaldun) rises where groups are pressed against a frontier with an outsider, and erodes in the safe core, so empires grow from frontiers and then decay. Critics note the concept is imprecisely defined. | Small as a model. | Our `renewed`/COHESION_YEARS decline is a clock; asabiya would make cohesion *respond* to threat and success. |
| **Spatial agent-based state formation** ([Turchin, Currie, Turner and Gavrilets, PNAS 2013](https://pmc.ncbi.nlm.nih.gov/articles/PMC3799307)) | A spatial model on a real map where warfare selects for larger, more complex polities predicted where large-scale societies arose (about two thirds of the variation, per the press coverage). The model is structurally close to ours. | Medium. | Warfare intensity as the selector for institutions: our regimes, stances and institutions could be selected by war pressure rather than only by size and wealth. |
| **Seshat** ([Seshat project summary, Complexity Science Hub](https://csh.ac.at/?p=45784); [2022 agent-based plus data analysis](https://pmc.ncbi.nlm.nih.gov/articles/PMC9232109)) | A databank in which one component captures about three quarters of the variation in social complexity; warfare and agriculture came out as main drivers of complexity in a model tested against the data. | Data work, not code. | A source of *targets* for `docs/reference/benchmarks.md` (we already cite Seshat durations). |
| **Tainter's collapse theory** ([arXiv: biophysical examination](https://arxiv.org/pdf/1810.07056)) | Complexity pays diminishing returns, so upkeep eventually outruns benefit and simplification (collapse) becomes rational. | Small as a rule. | Our institutions, admin and bureaucracy bring gains and costs, but the costs do not grow with age. |
| **Talk of the Town / Bad News, Neighborly** ([Ryan et al., CHI 2016](https://eis.ucsc.edu/papers/ryanEtAl_BadNewsCHI2016.pdf), [Neighborly, CoG 2022](https://www.kmjn.org/publications/Neighborly_CoG22.pdf)) | A town is simulated from its founding; characters keep *beliefs* that propagate, mutate and can be wrong. Emergent stories are mined afterwards from the generated data. | Medium. | Beliefs and rumour: "who is believed to have started the plague" can drive war and persecution without being true. |
| **RimWorld storytellers** ([earlier notes](civilisation-simulation-notes/dramatic_events.md)) | A director picks events by the state of the game and a drama dial. | Small. | We already have a director (events come from "the user's, chance's or the director's" commands). The gap is *measuring* drama (proposal 1). |
| **Songs of Syx** | A city builder with several species whose different needs and dislikes create friction. Not researched here beyond the earlier survey notes; mentioned only for the idea of species-specific demands, which our `[[species]]` table could echo. | n/a | Low priority. |

## 2. What already exists (so we do not propose it twice)

From `CLAUDE.md`, `docs/journal.md`, the module headers and the reference pages:

- **Land and people**: farming wave with soil wear and recovery (`peoples.py`), woods cleared and regrown with lasting effects on foraging, timber, ships, war and raids (`woods.py`), slow climate swings and spells (`climate.py`), glaciers, deltas and coasts (`landchange.py`).
- **Economy**: 169 goods, a technology tree where nothing skips a prerequisite, four routes of discovery (local, trade, spread, inspired), ferment, cascades, loss of technology, wealth and arms (`economy.py`, `commodities.py`, `industry.py`).
- **Realms**: founding, joining, subduing, war with a motive made of might, species, faith, lost land, plunder, goods and woods felled; sacks and razing; unrest, loyalty, decline, risings, splits (`realms.py`). Regimes, stances, treasuries, bankruptcy, marriages, coups, personal unions, colonies, named heirs, skill by practice (`politics.py`, `characters.py`).
- **Faiths**: arise in hard or wondrous times, spread along routes and by rule, split far from home, die when unheld (`faiths.py`).
- **Disease and hazards**: plague along routes, famine, shortage, climate migration, quakes, eruptions, floods, rivers that move (`disease.py`, `hazards.py`); raids by unruled folk (`raids.py`); mining, seafaring, magic.
- **Benchmarks**: ensemble scoring against stylised facts from Zipf, Bairoch, Arbesman, Levy, the Black Death and others (`docs/reference/benchmarks.md`).
- **Annals with causes**: records link to the records that caused them. This is the strongest asset for everything below.

## 3. Gaps, judged from the code

1. **Realms have no long memory.** War motive (`realms._war_hazard`) includes "lands it lost to that realm", but it is computed from this turn's state. Nothing stored says "this realm sacked our capital three generations ago" or "this faith was forced on us", and nothing fades over generations. Bonds between rulers (`characters.py`) decay with the characters. So wars do not cluster into rivalries the way real histories do, and peace does not leave resentments.
2. **No elite or class variable.** Peoples are head counts per species per land row; a realm has people, wealth, a treasury, unrest, and a loyalty per member town. There is no ruling class that can grow faster than the offices available, no immiseration signal, nothing like a Political Stress Indicator. Collapse comes from scalar unrest plus the `DECLINE` clock (`1 - exp(-years since renewed / COHESION_YEARS)`), which is time-driven, not pressure-driven.
3. **Cohesion does not respond to the frontier.** The decline clock restarts on a new house, not when a realm is threatened. Realms in the safe core and on the contested frontier decay at the same rate, so the frontier-forges-empires dynamic cannot emerge.
4. **Faiths are labels.** A faith has a prophet, a worship (fire, rain, and so on), a set of holding towns and a ruler's `zeal` trait. It does not say anything about *what is believed*. `politics-design.md` states "no estates, parties, elections as events, or religious law". Splits happen by distance, not by doctrine, so there are no heresies, no holy wars with a doctrinal cause, no tolerance as a policy.
5. **Diplomacy is war hazard only.** There are ally and feud multipliers from ruler bonds, marriages that keep a peace for a generation, and a one-off tribute after war. There are no standing treaties, no overlord and subordinate states (a search of `histsim/sim/` finds no vassal concept), no balance-of-power coalition against a runaway realm, and a union is two realms only.
6. **Characters have callings, not goals.** Each calling applies a fixed effect (scientist hurries techniques, hero adds might). Ambition appears only in coups and plots. Nobody tries to *get* something over several turns and succeeds or fails, which is what makes CK-style stories.
7. **Culture is a read-only skin.** `culture.rs` says "Read only: nothing in the history reads it". Dress, emblems and signs do not drift in response to history and do not feed back into likeness, loyalty or cohesion. (Languages do drift and feed likeness through tongue distance, so the machinery for it exists.)
8. **Disasters have a clean up and no legacy.** Plague, quake, eruption and invasion kill, ravage fields, strain realms and can found faiths (`HARD_GAIN`), but a town does not *remember*: no lasting caution that changes later plague cuts, no memorial, no resettled ruin, no hereditary fear of a volcano. The land does carry some long scars (soil wear, felled woods, magic scars), which is good and could be extended.
9. **Ecological feedbacks are partial.** Soil wear and woods exist. Missing: irrigation stock that needs upkeep and salinises, over-hunting or pasture collapse, and a visible "ecological overshoot, then collapse" chain in the annals.
10. **Complexity upkeep is flat.** Administration, writing and bureaucracy raise collection and help the realm, but there is no age-growing cost of keeping them (Tainter), so complex realms are not more fragile in their own right.

## 4. Ranked proposals

Order is by (depth gained) against (cost and risk), best first. "Parity risk" assumes the part is off by default, uses a new keyed rng system name so no existing draw moves, and is built in the order Python, test vectors, Rust.

### 1. Causal-chain and stress readout (read-only)

- **Adds**: from the annals' existing `causes`/`why` links, compute for any record its *ancestry* (the chain of causes back to a root such as a hazard) and *descendants*; per run, report chain-depth statistics, the longest chains, and a "drama curve" (events per century weighted by deaths and by realms affected). Add, per realm per turn, a derived Political Stress readout from existing quantities (unrest, treasury, share of towns lost, ruler turnover) so that proposals 3 and 2 can be compared against a baseline before they are enabled.
- **Hooks into**: `annals.py`, `chronicle.py` (`why`), `wider.rs` and `extended.py` (the read-only pattern), the ensemble scorer.
- **Size**: small.
- **Parity risk**: very low. It does not change a history. It needs to exist in both languages only if the app shows it from Rust; otherwise do it once in the export or ensemble tooling.
- **Working when**: chains of depth 3 or more appear in a good share of dramatic records (a quake, then a famine, then a rising, then a fall); the stress curve of real runs peaks before realm collapses (check by lag correlation against `realm ended` records).

### 2. Grievance and claims ledger

- **Adds**: a slow-decaying ledger of wrongs between ordered pairs of realms, and between realms and peoples or faiths: sacks, razings, lands lost, forced conversion, broken marriage, a plague blamed on a trading partner, raids. Decay half-life of a few generations, and a *claim* object (a named town or region a realm believes is rightfully its own) that outlives the war. The wrong feeds war motive, lowers peace chance, raises the sack and raid chance, and is *told* in the annals ("avenging the sack of X, a hundred years gone"). Optional later step: beliefs (Talk-of-the-Town style) so a blamed party need not be guilty.
- **Hooks into**: `realms._war_hazard` (motive terms, `MOTIVE_EXTRA`), `reasons.py`, `raids.py` (target choice), `politics` (marriage as a settlement of a wrong), `characters` (nemesis bonds already exist for rulers).
- **Size**: medium.
- **Parity risk**: medium. It touches the war hazard, so it must be a switch with the term multiplied by zero when off. Needs vectors for the ledger update and for the changed hazard in both languages.
- **Working when**: wars between the same pair cluster (a pair that fought once is far likelier to fight within 100 years than a random pair); share of wars whose recorded reason names a stored grievance; rivalries last longer than any one ruler; the benchmark "wars per realm-century" stays inside its 1 to 10 range.

### 3. Cohesion (asabiya) and elite pressure

- **Adds**: two stored variables per realm. *Cohesion* rises with threat at a frontier (neighbouring stronger or different realms, raiders) and decays in the safe core, replacing the pure time clock behind `DECLINE`. *Elite pressure* is the share of the ruling class (a fraction of people, grown by wealth and by regime) against offices and income (towns, treasury, titles), plus an immiseration term from famine and tax. Together they give a structural-demographic stress that raises unrest, coup and civil-war chance with long lags, so that secular cycles of about 200 to 300 years can emerge. Add Tainter-style upkeep: institutions that raise collection also raise a cost growing with their age, so a complex realm is cheaper to simplify than to keep when stressed.
- **Hooks into**: `realms.py` (unrest, decline, loyalty), `politics.py` (treasury, regimes, `TAX_UNIT` flows), `characters.py` (aspirants who become revolutionaries, claimants and usurpers), `disease.py`/`peoples.py` (immiseration from famine).
- **Size**: medium to large (three coupled variables, two new flows, tuning).
- **Parity risk**: medium to high, because it replaces a term inside the realm turn. Keep the old term as the default and the new one behind a scenario switch, and vector-test the new update separately.
- **Working when**: realm lifetime median stays in the 80 to 300 year band; the autocorrelation of per-region instability shows a period of 150 to 300 years (as in [Secular Cycles](https://peterturchin.com/research/structural-demographic-theory)); frontier-born realms outlast core-born ones; the lag between stress and collapse is visible in proposal 1's readout.

### 4. Doctrine-carrying faiths

- **Adds**: each faith draws, at founding, two or three doctrine axes from the circumstances that founded it (for instance martial against pacific, ascetic against worldly, exclusive against tolerant, learned against ecstatic), stored as data like the `REGIMES` and `STANCES` rows. Axes act through the same modifier keys the regimes use (tax, unrest, learning, warlike, likeness). Splits follow doctrine distance as well as geography, producing heresies; a ruler's `zeal` turns a doctrine into policy; tolerance sets the likeness penalty for other faiths; a faith with a martial doctrine gives holy-war motive.
- **Hooks into**: `faiths.py`, `realms` (likeness factor `LIKE_FAITH`, war motive, subdue), `politics` (MULT/ADD tables), `economy` (learning effect), `chronicle` (sentences).
- **Size**: medium. The data-row pattern is already proven in `politics.py`, which lowers the cost.
- **Parity risk**: medium. It adds state to faiths and a few terms to the realm turn. Switchable; Python tables mirrored in Rust data.
- **Working when**: some faiths found in the same hard year differ by doctrine; schisms between two faiths of near geography occur; the share of wars with a faith motive varies by doctrine; religious tolerance changes the number of forced conversions.

### 5. Disaster legacies

- **Adds**: lasting *marks* on a town or region written by a disaster and read by later systems: a plague leaves a memory that shifts the `CUTS` (earlier quarantine and sanitation uptake); a flood raises the chance of embankment and a ford tolerance; an eruption leaves a shrine and a fear that slows resettlement of the slope; a sack leaves a ruin that can be resettled by a later colony or refugees. Marks fade slowly or are reinforced by a repeat, and each is told in the town's story.
- **Hooks into**: `disease.py` (immunity and cuts), `hazards.py`, `settlements.py` (`found_at`, abandon), `economy.py` (institution uptake), `faiths.py` (shrines, which gives the faith founders a place).
- **Size**: small to medium.
- **Parity risk**: low to medium. Mostly additive state with one reader per mark; start with a single mark (the plague memory) and add the rest in the same pattern.
- **Working when**: the second plague in a region kills a smaller share than the first by more than immunity alone explains; ruins get resettled; the annals can state "after the great flood, the town raised walls" with a recorded cause.

### 6. Character goals, and a mythic layer for the deep past

- **Adds, part A (goals)**: a notable character picks one goal from the situation and traits (take a crown, avenge a named wrong from proposal 2, found a town, convert a realm, outdo a rival, reach an unknown land), pursues it over several turns with a stored progress and stress that changes behaviour when frustrated, and succeeds or fails with a recorded deed. The existing coup, plot, defection and marriage code become *the means* of goals rather than free-standing rolls.
- **Adds, part B (myth)**: Qud-style event-first stories for the era before the records begin and for contested accounts: the grammar chooses an origin event, then rationalises a cause, with variant retellings by different peoples. Read-only, like `wider.rs`.
- **Hooks into**: `characters.py` (bonds, callings, `TRAIT_FORCE`), `realms.py` (coups, heirs), `politics.py` (marriages), `chronicle.py`, `grammar.py`.
- **Size**: A medium; B small to medium.
- **Parity risk**: A medium (new keyed draws, changes who does what); B very low (derived text, but text must be identical across languages if the app shows it, so share the template data).
- **Working when**: A: a measurable share of coups and wars are "explained" by a goal chain across several turns; goals fail as often as they succeed. B: each people and faith has an origin story; two peoples' retellings of the same event differ.

### 7. Overlordship, tribute states and coalitions

- **Adds**: a realm can become the *overlord* of another instead of annexing it (tribute each turn, troops on call, the subject's ruler a vassal), subjects can rebel when the overlord is weak, and neighbours can form a coalition against a realm whose might passes a share of the region. Alliances become standing pacts that can be called and broken, a hook for proposal 2.
- **Hooks into**: `realms.py` war and peace and joining, `politics.py` (the `flow()` ledger, `tribute`), `characters.py` (marriage and allies).
- **Size**: large.
- **Parity risk**: high. It changes the structure of a realm (members and subjects), the war loop, and the saved state. Do last, and only after proposals 2 and 3 have settled what the war loop reads.
- **Working when**: share of realms in a subject relation; subject revolts cluster after overlord crises; coalitions form against the largest realm and keep the maximum realm size bounded without a hard cap.

### Lower priority, noted

- **Culture as state** (gap 7): making culture drift and feed likeness would deepen identity but is the biggest parity commitment per unit of depth, since culture is currently the one read-only subsystem. Defer until a stored cohesion (proposal 3) shows what culture should feed.
- **Estates (three or four strata per realm)** and **age structure**: worth having only as the carriers of proposal 3; do not build standalone.
- **More ecology** (irrigation and salinisation, over-grazing, fish): a medium add on the soil and woods pattern, best done after proposal 5 so collapse chains have somewhere to be remembered.

## 5. How to keep parity cheap

- **One new part per proposal**, following `parts.py` (`apply`, `step`, `state`, `load`, `digest`, `frame`) and the existing switch idiom in the scenario (`[xyz] enabled`). Off, it does not exist and changes nothing; the digests in `core/tests` for existing scenarios do not move.
- **New chance only under new keyed system names**, so no existing draw is displaced. The project already relies on keyed chance (`sim/rng.py`).
- **Read-only first**: proposals 1 and 6B change no history. They are safe to land during the current Rust optimisation work.
- **Order of work for each**: Python, then test vectors (`core/tests/vectors.py`), then Rust, then the part's own test beside the existing ones (`realms.py`, `systems.py` and the like). Compare a run with the part off against today's digest first, then with it on in both languages.
- **Avoid parallel edits** to `realms.rs`/`realms.py` while another session is changing `engine.rs`: proposals 2, 3 and 7 all edit the realm turn, so build them one at a time.
- **Judging success**: reuse `docs/reference/benchmarks.md` and the ensemble scorer. Add benchmarks for the new proposals (pair-war recurrence, instability period, share of wars with a stored cause, chain depth), and always run an on/off ablation across seeds, not a single run.

## 6. Suggested order

1. Proposal 1 (readout), because it is the measuring instrument.
2. Proposal 5 (plague-memory mark only), as a low-risk first proof of a stored legacy.
3. Proposal 2 (grievances), the largest depth gain per line.
4. Proposal 3 (cohesion and elite pressure), tuned against the benchmarks and proposal 1's readout.
5. Proposal 4 (doctrine), then 6A and 6B.
6. Proposal 7 (overlords) last.

## Sources

- Turchin, Currie, Turner, Gavrilets (2013), [War, space, and the evolution of Old World complex societies](https://pmc.ncbi.nlm.nih.gov/articles/PMC3799307), PNAS.
- Turchin, [structural-demographic theory](https://peterturchin.com/research/structural-demographic-theory) and [state formation and empires](https://peterturchin.com/topics/state-formation-and-empires); [Econlib on Turchin](https://www.econlib.org/library/Columns/y2016/KlingTurchin.html) (critique of asabiya).
- Seshat: [Complexity Science Hub summary](https://csh.ac.at/?p=45784), [agent-based plus data analysis](https://pmc.ncbi.nlm.nih.gov/articles/PMC9232109).
- Tainter model, [biophysical examination](https://arxiv.org/pdf/1810.07056).
- Grinblat and Bucklew (2017), [Subverting historical cause and effect](https://pcgworkshop.com/archive/grinblat2017subverting.pdf).
- Paradox: [CK3 dev diary 5](https://forum.paradoxplaza.com/forum/threads/ck3-dev-diary-5-schemes-secrets-and-hooks.1289167), [CK3 dev diary 31](https://admin-forum.paradoxplaza.com/forum/developer-diary/ck3-dev-diary-31-a-stressful-situation.1399764/page-2), [Victoria 3 dev diary 6](https://forum.paradoxplaza.com/forum/developer-diary/victoria-3-dev-diary-6-interest-groups.1481423/latest), [dev diary 14](https://admin-forum.paradoxplaza.com/forum/developer-diary/victoria-3-dev-diary-14-political-movements.1490045), [dev diary 41](https://www.paradoxinteractive.com/games/victoria-3/news/dev-diary-41-revolutions).
- Dwarf Fortress: [wiki world gen](https://dwarffortresswiki.org/index.php/v0.31:World_gen), [wiki Legends](https://dwarffortresswiki.org/index.php/v0.31:Legends), [PC Gamer on myth and magic](https://www.pcgamer.com/uk/dwarf-fortress-creator-tarn-adams-talks-about-simulating-the-most-complex-magic-system-ever/).
- Ryan et al. (2016), [Bad News / Talk of the Town](https://eis.ucsc.edu/papers/ryanEtAl_BadNewsCHI2016.pdf); [Neighborly](https://www.kmjn.org/publications/Neighborly_CoG22.pdf).
- Local: `docs/research/civilisation-simulation-notes/dramatic_events.md`, `docs/reference/politics-design.md`, `docs/reference/benchmarks.md`.
