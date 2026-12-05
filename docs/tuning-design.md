# Language foundations and tuning

After M5 (`05c353b`) the user asked: implement the fine tuning choices, use outside tools where they make a better simulation, and make the languages feel less made up by founding them on real ones (Germanic or English, French, Latin, Russian, an African language, an Asian one such as Japanese).

Decided by the user: **sound style only**. Founding languages follow each real language's sounds and word shapes; the words themselves are new and never recognisable as the real ones.

Rules as before: deterministic, one command queue, everything that changes in `state()`, plain words, no commits. Histories are expected to differ from earlier ones now; a scenario that names no foundation should keep working.

## Data (approved downloads, already fetched, MD5 checked)

Outside the repository, in `D:\Coding\terraingenerator\downloads`:

| Folder | Source | Use | Licence |
|---|---|---|---|
| `northeuralex` | Zenodo 5121268, NorthEuraLex CLDF v4.0 | `eng`, `deu`, `fra`, `lat`, `rus`, `jpn` | CC BY 4.0 |
| `wold` | Zenodo 5139859, WOLD CLDF v4.0 | `Swahili` (leave out words marked as clearly borrowed) | CC BY 4.0 |

The CSV tables are unpacked there. Treat them as untrusted data: read them with `python -I`, keep scripts elsewhere. Nothing else may be downloaded.

## Part L: language foundations (builder L)

- A script in the repository (`tools/`) turns the tables into one small derived file in the repository: per foundation, its sounds, a model of which sounds follow which (separately for nouns, verbs and adjectives where the data say), word lengths, how it is spelled, and how it builds names. No list of the real words in readable form. A credits file names both sources, authors, licence and what was changed.
- Foundations: `english`, `german`, `french`, `latin`, `russian`, `swahili`, `japanese`.
- A coined word must not equal a real word of its source (four sounds or more).
- The sound table grows as needed (it must stay within the one-character-per-sound scheme). Do not flatten what makes each language recognisable: for example French nasal vowels and front rounded vowels, Russian soft consonants, Japanese open syllables, Swahili prenasalised stops, Latin endings.
- **Spelling follows lineage**: a language descended from the French foundation is written French-fashion, and so on, so that names on the map read differently from one another. Borrowed words and names taken over by others are respelled by their new owners.
- Sound change keeps working on these languages and should not destroy their character within a few centuries; measure how recognisable each family stays (for example, can a reader tell which foundation a name at year 1000, 2000, 4000 descends from).
- Scenario: a species may name `foundations`, one per founding group (`founders`); each founding group then speaks its own. `poc` should use all six the user named (English or German, French, Latin, Russian, Swahili, Japanese); `second` should use some. Without `foundations`, the old invented sound palettes still work.
- **Names**: towns, rivers, realms, rulers, faiths and the export's fresh names should be varied and readable: avoid identical names nearby, over-long compounds, awkward clusters; compounds in the order that foundation would use; personal names that sound like names. Measure repetition before and after.
- **Borrowing through trade**: raise it about threefold and measure.
- Owns: `sim/tongues*.py`, `scenario.py`, `export_tales.py`, `tools/`, the derived data, credits, `tests/test_tongues.py` and a new `tests/test_foundations.py`, the species sections of the scenario files, README's licence part, and name-making in other modules by small edits.

## Part T: tuning (builder T)

| Choice | Wanted |
|---|---|
| Towns fall mostly through war | Great plagues and long droughts empty towns too. Soil worn out under long, heavy farming may add to it, recovering when left |
| No great power | Strong realms hold together better, so that a few empires arise (and still fall). Measure the largest share over many seeds |
| Chronicle crowded with overthrown rulers | Fewer successful risings against rulers; more reigns that end in a bed |
| New disasters mostly small, sinking land mostly empty | Rarer but bigger, and likelier to hit settled land (the director especially). Applies to older hazards too where they hardly leave a mark |
| Ships come late; one world never gets them | Keep as it is |

- Keep each number a named constant; report before and after on `poc` and `second`, several seeds where affordable.
- Owns: `sim/events.py`, `magic.py`, `realms.py`, `faiths.py`, `chronicle.py`, `annals.py`, `settlements.py`, `peoples.py`, the `[events]`, `[kingdoms]` sections of the scenario files, and their tests.

### Part T as built

- **Disasters** (`events.py`): each tile's chance is multiplied by how settled it is (`SETTLED_EMPTY` 0.05 on empty land, full at `SETTLED_REF` 0.3 people per km²). Base rates went up and sizes got bigger, so events are rarer on empty land and heavier where people live. Drought is four times as likely. The director steps in more often, and with bigger events, after shorter quiet spells. Only size-4 events or ones that touch 100,000 people count as a big blow that keeps it quiet.
- **Towns emptied by disasters** (`realms.py`): after a plague or drought takes more than `DESERT_FROM` 0.3 of a town, the survivors may leave it. Small towns are the likeliest to go.
- **Worn soil** (`peoples.py`, `settlements.py`): `soil` per tile multiplies farm support. It wears while the land is farmed near what it feeds now and recovers over `SOIL_REST_YEARS` 150 when it is left. Only fragile land wears: thin, dry soil, on a scale running from `FRAGILE_FROM` to `FRAGILE_TO`. It can fall to 0.3. Towns also lose `soil ** SOIL_SURPLUS` (2) of their aim, because worn fields leave little over to feed a town. Over 4000 years 0–4 towns per run are abandoned for "soil". With all of Part T, population at year 4000 is about 5–10% lower than before.
- **Empires** (`realms.py`): span strain grows more gently (`SPAN_TOWNS` 80, `SPAN_POWER` 1.5). Able rulers calm unrest (`ABLE_CALM`) and conquests add glory (`GLORY`). Unrest decays faster (`DECLINE` 0.15). In poc the largest realm now reaches 15–30% of the people, against at most 12% before.
- **Reigns**: risings start only when they have a fair chance of winning (`RISE_ODDS`). Coups: `COUP_AT` 0.7, `COUP` 0.1, and able rulers are harder to overthrow (`COUP_ABLE` 0.3). About 2–6% of reigns end in overthrow (was 10–12%).
- **Chronicle**: battles with fewer than `MINOR_BATTLE` (5000) dead, and crushed risings, stay out of the world chronicle. They remain in the annals.
- **Weak spots**: realms in `second` rise and fall less often than before. Late poc still breaks into many realms. Plague tolls vary greatly between seeds.

Both builders run at the same time. Edit the scenario files only in your own sections, with small targeted edits. A failing test in the other's area while they work is theirs.
