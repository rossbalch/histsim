# Credits

## Founding-language sound statistics

`histsim/sim/foundations.json` is built by `tools/build_foundations.py` from two word lists. It gives the founding languages (english, german, french, latin, russian, swahili, japanese, polynesian) their sounds and syllable shapes. Both sources are published under the Creative Commons Attribution 4.0 International licence (CC BY 4.0, https://creativecommons.org/licenses/by/4.0/).

| Source | Authors | Used for |
|---|---|---|
| NorthEuraLex 0.9, CLDF dataset v4.0 (lexibank), https://northeuralex.org | Dellert, J., Daneyko, T., Münch, A. et al. (2020). NorthEuraLex (Version 0.9). Language Resources and Evaluation. https://doi.org/10.1007/s10579-019-09480-6 | English, German, French, Latin, Russian, Japanese |
| World Loanword Database (WOLD), CLDF dataset v4.0 (lexibank), https://wold.clld.org | Haspelmath, Martin & Tadmor, Uri (eds.) 2009. World Loanword Database. Leipzig: Max Planck Institute for Evolutionary Anthropology. Swahili vocabulary: Thilo Schadeberg. 2009. Swahili vocabulary. In: Haspelmath & Tadmor (eds.), WOLD. Hawaiian vocabulary: ʻŌiwi Parker Jones. 2009. Hawaiian vocabulary. In: Haspelmath & Tadmor (eds.), WOLD | Swahili, and Hawaiian (for the polynesian foundation) |

The two CLDF releases used are archived on Zenodo: https://doi.org/10.5281/zenodo.5121268 and https://doi.org/10.5281/zenodo.5139859.

### What was changed

- Only statistics are kept: which sounds occur and how often, which sound follows which two (per part of speech; runs of three sounds seen only once are left out), word lengths, allowed consonant clusters at the start, inside and at the end of words, and common noun endings.
- The phonetic transcriptions were mapped to the simulator's own sound table, which merges or simplifies many distinctions (tone, length, some vowel qualities).
- No word list is stored. So that invented words and names are never real words of the sources, nor too like them, the file holds one Bloom filter of a rough key of each real word as written (as the source writes it, Russian romanised, and as the simulator would write its sounds), plus a short hand-written list of common little words the sources lack (in `tools/build_foundations.py`). The filter is lossy: it also answers "real" for about 2% of keys that are not, and it cannot be read back. Walking the sound model and asking the filter about every word it can make turns up many times more false "real" words than real ones (in a test, between 0.3% and 7% of the words it flagged were real, depending on the language).
- The parts of Hawaiian compounds were counted as separate words.
- Swahili and Hawaiian words that WOLD marks as clearly or probably borrowed were left out of the statistics.

### Disclaimer

The sources are used as licensed, without endorsement by their authors. As the CC BY 4.0 licence states, they are offered as-is and as-available, with no warranties of any kind, express or implied (including of accuracy, fitness for a purpose or non-infringement); the same applies to the statistics derived from them here.
