# Progress report: founding languages and tuning

5 December 2026. M0 to M5 are committed (`05c353b`). Everything described here was committed afterwards on the user's approval, and not pushed.

## Where it stands

- All the fine tuning choices from the M5 report are in, except ships, which stay as they were (as suggested).
- Languages are now founded on the sounds and word shapes of English, German, French, Latin, Russian, Swahili and Japanese. The words themselves are new.
- 151 tests pass. Both worlds run 4,000 years and replay correctly. The main world also gave an identical history in a second, separate run.
- Both parts were reviewed independently. The fixes made after that review were checked by tests and measurement, but not reviewed again.
- Of the outside tools in the plan, none would have made the simulation noticeably better, so none were added. The outside help used is two word lists (NorthEuraLex and WOLD, CC BY 4.0, credited in `CREDITS.md`).

## Sample names (history seed 1)

Please judge these by ear; no test can.

| Founding sound | Names from the run |
|---|---|
| English | Sevuy, Beelaer, Nilintef, Mavudge, Upreend, Ditrutter, Neevleen, Sijerous |
| German | Scheim, Flereidel, Hahloodel, Schnuwief, Klegeseschla, Eheneeberz, Nahroodel, Stieber |
| French | Cagra, Sesseursan, Éssopreau, Rovaret, Étatrèilla, Assouicri, Écambrisse, Apliconssa |
| Latin | Bribullum, Patium, Innus |
| Russian | Mokobotka, Dadykhol, Nazhinast, Gryaklo, Astuzapo, Zniyolo |
| Swahili | Chakamabika, Kitokelaa, Kilimati, Kibumera, Ulaveliwo, Tumbingu, Shakatambo |
| Japanese | Oguinichi, Hamurūzu, Suomeshōtsu, Uzuneintsu, Shunjūna |

Names keep their meanings (`Écambrisse` is "stone field"), and spelling follows the family a language descends from.

My own reading: Swahili, Japanese, French, German and Russian are recognisable. English is the weakest: names such as Neevleen or Roovlool read more Dutch or simply invented.

## Tuning, before and after

Full 4,000-year runs, history seed 1, final code. "Before" is the M5 report.

| | `poc` before | `poc` now | `second` before | `second` now |
|---|---|---|---|---|
| People at year 4000 | 55 million | 51 million | 32 million | 31 million |
| Living languages | 322 | 237 | 160 | 159 |
| Towns ever / ruins at the end | 998 / 43 | 902 / 49 | 129 / 3 | 117 / 2 |
| Realms ever / standing at the end | 184 / 81 | 100 / 48 | 10 / 9 | 13 / 12 |
| Largest realm at the end, share of all people | 4 % | 8 % | 12 % | 10 % |
| Best ships | ocean-going | ocean-going | boats | boats |

Across seven runs (three seeds of `poc`, four of `second`), measured on the tuning changes without the language changes:

| Your choice | Before | Now |
|---|---|---|
| Towns lost to war (razed or sacked), share of all lost | about 89 % | about 58 %; plague, drought, curse winters, earthquakes and worn soil take more |
| Largest realm at its height, share of all people | 6 to 22 % | 15 to 31 % (`poc` seed 1, final code: 33 %, in year 3350) |
| Reigns ending in overthrow | about 11 % | about 4 % (2 to 6 %) |
| Disasters per run | about 810 | about 290 |
| Disasters touching 10,000 people or more, per run | about 100 | about 160 |
| Deaths from disasters other than plague | | about doubled |

Borrowing through trade roughly doubled on `poc` (6,900 to 14,800 borrowed words).

## What is still weak

- **Some real words get through.** No coined word or name in the test runs exactly matched a word in the two source lists, but those lists hold only about a thousand meanings each. Ordinary words and names outside them still appear: Tina, Lena, Sly, Ale, Sumo, Ziegel, Eider.
- **Some names contain unfortunate letter runs** (Pakitamboi, Kikena, Lustun). The blocklist catches the worst, not every substring.
- **Repeated town names did not improve:** 73 of 853 towns on `poc` share a name with another. They are further apart than before.
- **Some names are clumsy:** Assouelouésse, Lilileli, a faith called "Ecra 2".
- **Small peoples have few languages.** On `poc`, humans have over 200 and the Latin family has one. Their numbers are too small to split.
- **The second world** still raises few realms that fall, and only ever builds boats.
- **Very long runs** are still heavy (about 1.2 GB at peak on `poc`).
- The data file holds no word list, and an attempt to read the real words back out of it was right only 0.3 to 7 % of the time. It is not zero.
- It is not verified which of the two Zenodo DOIs in the credits belongs to which dataset.

## Choices for you

| # | Question | My suggestion |
|---|---|---|
| 1 | Commit this? | Yes, once the sample names sound acceptable to you |
| 2 | Block more real words? It needs a larger word list of each language, which is a new download | Worth doing for English and German, where it shows most. I would name the files and sizes first |
| 3 | The English family: sharpen it, or use German alone for the Germanic sound? | Sharpen it, mainly its spelling |
| 4 | Latin sits with a small people and barely branches. Give it to a human founding group? | Yes if you want to hear it on the map; it is one line in the scenario |
| 5 | Overthrown rulers at about 4 % | Keep |
| 6 | Licence file for `histsim` (still none) | GPL-3.0 |

## Trying it

```powershell
.venv\Scripts\python.exe -m histsim serve scenarios\poc.toml
```

A species chooses its founding sounds with `foundations` in the scenario file, one per founding group. Without it, the old invented palettes are used.
