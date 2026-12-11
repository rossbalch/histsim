# Characters and cards: proposal

6 December 2026, revision 6. Written when only stage 1 was built; stages 2 to 4 have since been built (`histsim/sim/characters.py`).

## Decided by the user

- Portraits are drawn by our own code.
- Everything works without a language model or generated images.
- Characters are rolled afresh in every history; there is no pre-made cast.
- Each has attributes and 3 or 4 traits; traits that make no sense together are ruled out.
- Rivals, allies and deeds come from what happens in the simulation, never rolled or invented.
- Portraits are diverse, with looks that follow human evolution and the climate people live in.
- Fantasy species exist, and whether they take part is chosen before a history starts.
- Characters are not only rulers: the simulation brings them forth as a history runs.

## Aim

Named people with rolled personalities who shape politics, culture and technology, each with a "trading card".

## What exists now

Realms already have rulers with six keyed traits (martial, ambition, justice, zeal, cruelty, ability), houses, heirs, deeds and epithets, and traits already weigh on war and sacking. Nobody else is a person: faiths, inventions and voyages happen without one. Technology is only farming techniques and four stages of seafaring.

## Who gets a card

At least 1,000 characters in a 4,000-year history. The number is not fixed: it follows population, towns, realms and trouble. A setting scales it.

| | Aim (to be tuned on real runs) |
|---|---|
| Whole history | 1,000 to 1,500 |
| Per age of 500 years | about 30 in the first, rising to 250 or more in the busiest |
| Alive and active at once, whole world | about 10 on average, perhaps 30 in busy times |

Rarity keeps the great ones standing out:

| Rarity | Share | In 1,000 |
|---|---|---|
| Common | 60 % | 600 |
| Uncommon | 25 % | 250 |
| Rare | 10 % | 100 |
| Epic | 4 % | 40 |
| Legendary | 1 % | 10 |

Most characters change little; only the upper ranks bend history much, so a thousand people do not drown the other causes. Everyone who gets a card has done at least one thing of note. The gallery filters and searches by age, region, people, calling, rarity and bonds, and the printable sheet takes whatever is selected.

Rulers get a card if their traits or deeds stand out. Everyone else below arises during the run.

## Rolling a character

All chances are keyed to the history's seed, so a history repeats exactly and another seed gives other people.

**Attributes**, 1 to 10, most near the middle: might, cunning, ambition, mercy, zeal, curiosity, charm, wisdom. A child leans towards its parents.

**Traits**, 3 or 4. Never two from the same line below.

| One of | Or |
|---|---|
| brave | craven |
| merciful | cruel, vengeful |
| forgiving | vengeful |
| honest | deceitful |
| generous | greedy |
| humble | proud |
| patient | rash |
| devout | sceptic |
| trusting | suspicious |
| gregarious | solitary |
| content | restless, envious |
| diligent | idle |
| calm | wrathful |
| loyal | treacherous |
| traditional | inventive |
| frail | hardy |

Attributes also bar or favour traits: no "craven" with might 9 or more, no "idle" with ambition 8 or more, "inventive" likelier with high curiosity. The table lives in one data file, so traits can be added without code changes. Species may lean differently.

## Traits act

A trait is only listed if the simulation uses it. Each one shifts the chance of particular choices or how an event is felt: a rash ruler declares war on worse odds, a vengeful one never lets a grudge fade, a restless captain sails sooner. Cards therefore cannot contradict their owner's life without it being a real exception.

## Bonds come from events

Every pair who have dealings keeps a standing, moved only by what happens:

| Happens | Effect |
|---|---|
| fight on opposite sides, sack the other's town | enmity |
| fight on the same side, send relief in famine | trust |
| contest one throne, town or discovery | rivalry |
| marry houses, long trade between their homes | kinship, goodwill |
| break a treaty, desert, usurp | deep enmity; heirs may inherit it |
| share or differ in faith | goodwill or friction, stronger for the devout |

Traits decide how hard each lands and how fast it fades. Past a threshold the pair become **ally**, **friend**, **rival** or **nemesis**, and the card names the events that made them so. Characters who never meet have no bond. A card may well show none.

## Deeds, epithets and rarity

A deed is a chronicle record the character took part in. Epithets follow from deeds. Rarity follows from how much they changed (people affected, realms made or ended, firsts), so it can rise during a life. The motto is a saying chosen by rule from their traits and deeds, put into their language by the grammar.

## How characters arise

Each year every region has a small chance of bringing forth someone notable. Circumstances there raise the chance of particular callings; nobody is scheduled. A rare one appears against the odds. They start with the traits and attributes rolled for them, which lean the way the calling does but do not guarantee it, and a character who never does anything of note gets no card.

| Calling | Arises more where | What they can do |
|---|---|---|
| Scientist | large, settled, peaceful towns with trade | gather knowledge, hurry techniques, later make discoveries |
| Inventor | pressure on food or land, crafts, trade | hurry farming techniques and ship stages, later new inventions |
| Revolutionary | high unrest, harsh rule, famine | lead risings, break realms apart, found new ones |
| Military hero | war and raids | win or save battles, hold a town, seize power |
| Explorer | coasts with ships, empty or unknown land | longer voyages, first landings, settlements, contact |
| Mage | strong magic (worlds with magic) | spells, wards, wild surges, cults |
| Prophet | plague, disaster, conquest | found or reform faiths, holy war or peace |
| Merchant | trade hubs and long routes | new routes, loanwords, spread of techniques, alliances |
| Healer | plague and crowding | fewer deaths |
| Maker or poet | wealthy towns, great events | monuments, songs that keep memory and feuds alive |
| Lawgiver | grown realms after upheaval | lower unrest, lasting laws |

A person can change course: a hero may become a rebel, then a ruler. Callings are a data list, so more can be added. What each does is limited to things the simulation really models; new kinds of effect arrive with discoveries.

## Looks: ancestry and climate

Looks belong first to a **population**, then to a person.

- Each people in each place carries average looks and their spread.
- Founding groups start already suited to their homeland.
- Looks travel with migrants and blend where peoples mix.
- They drift very slowly towards what the local climate favours. 4,000 years is short for this, so a people who moved far recently still look mostly like their ancestors. The pace is a setting.
- A person is drawn from their parents and population, with wide variation: neighbours differ more from each other than the averages of nearby places do.

| Feature | Follows | Support found (search summaries, 6 December 2026) |
|---|---|---|
| Skin tone | strength of sunlight (latitude, height, cloud) | strong: Jablonski and Chaplin found reflectance closely follows UV ([the evolution of human skin coloration](https://pure.psu.edu/en/publications/the-evolution-of-human-skin-coloration/)); little UVB past about 46 degrees ([Penn State](https://www.psu.edu/news/research/story/more-skin-deep-tanning-product-suns-rays)) |
| Nose width | cold, dry or warm, moist air | some local adaptation: [Zaidi et al. 2017](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5354252/) |
| Hair curl | sun | an experiment found tight curls shade the head best ([Lasisi et al. 2023](https://ui.adsabs.harvard.edu/abs/2023PNAS..12001760L)); that this shaped where curl is found is less settled |
| Body build | heat and cold | disputed for Bergmann's rule ([reassessment, for](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3756069/); [review, against](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9003984/)); some support for limb length |
| Fair hair and light eyes | high latitude, more in cool, moist country | a regional historical pattern whose cause is unsettled (see below) |
| Eyelids, lips, face shape, red hair | ancestry and chance | not tied to climate here |

The numbers in `sim/looks.py` are our own choices shaped to these tendencies. They are not fitted to measurements, and the original skin study was not read.

**Firm rule:** looks never affect attributes, traits, abilities or how anyone is treated by the rules. Nor does a language's founding sound decide looks: a Japanese- or Swahili-sounding tongue says nothing about its speakers' faces.

## Portraits drawn by code

Layered vector drawings built from the character's own facts:

- **Born with:** from the looks above: skin, hair colour and texture, nose, eyes, lips, face shape, build; species head and ear shapes
- **Changes in life:** age lines, greying, beard
- **Earned:** scars from battles, an eye lost, a crown, holy marks
- **Worn:** dress by calling and by climate (furs, light cloth, headwraps), colours by realm, ornament by wealth and techniques, hairstyles that differ between cultures
- **Mood:** brow and mouth lean with traits

The same character always draws the same face. A test sheet of many faces from every climate checks that they differ and that no group looks like a caricature. The look needs a few rounds of your judgement.

## Fantasy species

A choice made before a history starts, in the scenario file and on the viewer's start screen:

- **Humans only:** humans take all the founding groups and founding sounds
- **Humans and fantasy species:** any of the species in the scenario, each ticked on or off

Fantasy species have their own head, ear and size ranges and their own homelands, and adapt to climate in the same way over their longer generations. Magic stays a separate switch. Different choices give different histories.

## Card

Portrait, name in their language with its meaning, epithet, species, calling, home, years, attributes, traits, bonds, up to four deeds, motto, rarity. Shown in a viewer gallery and exported as images and a printable sheet.

## Stages

Each adds to a setting that is off by default; off gives today's histories exactly. With it on, history differs.

| Stage | What you get |
|---|---|
| 1. Peoples and faces | the choice of species, population looks, drawn portraits, a face test sheet; changes no history |
| 2. Characters | rulers and spawned characters of every calling, attributes, traits, their actions, cards and gallery |
| 3. Bonds and deeds | rivals, allies and feuds from events, which in turn drive war, peace, marriage and coups |
| 4. Discoveries | new advancements (writing, metals, law, coin) that scientists and inventors can hurry |

## Stage 1 as built

- The species choice: `[peoples] fantasy` in the scenario, `--fantasy`, and tickboxes in the viewer.
- Looks: `sim/looks.py`, kept beside the history; `[peoples] looks_pace` sets how fast they follow a new climate.
- Portraits: `portraits.py`; the test sheet: the `faces` command (`export_faces.py`).
- With all species taking part, the main world's history is the same as before.
- Not yet: portraits in the viewer, scars from real battles, dress by calling or realm (all stage 2).
- Northern lands work faster (changed at the user's wish to see fair northern peoples in lands like central and northern Europe): pale skin is selected far harder in weak sun, more so among farmers, and fair hair, light eyes and straighter hair spread in cool, moist northern country. This is far quicker than in life, on purpose, because humans reach those lands late in the history. Ancient genomes show pale colouring spreading in Europe within the last several thousand years ([UCL summary](https://www.ucl.ac.uk/news/2014/mar/natural-selection-has-altered-appearance-europeans-over-past-5000-years)); why hair and eyes went with it is not settled. `looks_pace` scales all of it.
- Variety inside every species (the user found 99% pale northern humans too high, and Forest folk almost all pale; diversity is wanted in every race):
  - Each founding group draws its own leaning for skin and for hair and eye colour, spread across the species' groups, and settlers shift it a little. So peoples under the same sky differ.
  - Cold coasts and arctic peoples who do not farm live on fish and hunting, and stay deeper in skin and change more slowly (the Inuit are the real example of this; the reason usually given is vitamin D from food, which was not checked here).
  - Individuals differ more widely from their people's average.
- Measured on one recorded history of the main world, in lands like central and northern Europe (individuals; pale, medium, deep on the 0 to 1 skin scale split at 0.25 and 0.6): humans 76 / 21 / 3 %, highland folk 76 / 24 / 0 %, forest folk 43 / 55 / 2 %. Forest folk in the far south are one people and still mostly light; their tropical group is medium to deep. These shares are design choices, tunable in `sim/looks.py`, not fitted to any data.
- Forest folk were never paler for being slender or elf-like: body shape has no part in skin. One of their two founding groups started in cool forest and the northern rules acted on it.
- Latitude counts beside climate (the user's wish): the skin value favoured pales steadily from the equator (a little faster than the sunlight at middle latitudes), paling towards it is quicker the further from the equator, and fair hair and light eyes spread only beyond about 36 degrees, north or south, more the higher, and more in cool moist land than dry. Humans on the same recorded history by latitude (pale / medium / deep): 0-15 degrees 0 / 3 / 97 %, 15-25: 0 / 21 / 79, 25-35: 3 / 59 / 38, 35-45: 45 / 49 / 6, 45-55: 76 / 23 / 2, past 55: 74 / 22 / 4. Fair hair: under 5 % below 35 degrees, then 12, 33 and 70 %.
- Dress, realm arms and faith signs followed: `culture-design.md`.
- Skin hues for fantasy peoples, and mining with life under the mountains: `mining-design.md`.

## Still open

- The trait list above.
- Whether discoveries should come before bonds.

## Heirs and skill (round 5, 8 December 2026)

With `[politics]` on (`characters.py`, `realms.py`):

- **Named heirs.** A ruler whose throne passes to an heir (`politics.succession == "heir"`) and who is at least `HEIR_FROM` (0.35) of the lifespan old names an heir, if none is living: chance `HEIR_NAME` (0.35) a turn. The heir is a character (calling `heir`, works "learned statecraft at the court of X"), of the ruler's house, `HEIR_GAP` (0.2 to 0.45 of the lifespan) younger, with rolled attributes and traits; annals `heir_named` (figures `who`, `age`, `house`, `traits`; sentence in `characters.DESCRIBE`). An heir whose house loses the throne is passed over (`heir_of` cleared).
- **The heir succeeds** (`realms._heir_succeeds`) as themselves: the new ruler's name, age, span and traits come from the character (as in a coup), and the character becomes the ruler (`was: heir`). A child heir brings a regency as before. The heir's traits shape it: the accession is contested with chance `realms.HEIR_CONTEST` (0.08) x (1 + the sum of `HEIR_TRAITS`: idle +1.0, craven +0.8, frail +0.5, rash +0.4, cruel and deceitful +0.3; diligent -0.5, brave and honest -0.3, patient -0.2); a contested accession is a `succession_crisis` (why `heir`), where a claimant by marriage may take the throne (or form a personal union), else the heir is crowned. An heir who dies before the ruler leaves the old rule (an heir by chance `HEIR`, else a crisis).
- **Heirs plot.** An adult heir of high ambition (7) and a plotting trait (treacherous, restless, proud) is among the plotters of a pressed realm (`_plots`) and may seize the throne before the time.
- **Skill by practice** (`c["skill"]`, area -> 0 to 1): a turn at one's calling adds `SKILL_TURN` (0.03) in its area (`SKILL_AREA`: scientists and inventors learning, heroes war, lawgivers law, merchants trade ...); a battle adds `SKILL_DEED` (0.06) war to the heroes of both sides, a discovery 0.06 learning. A calling's force (`_force`, which scales every effect and the chance of works) is x (1 + `SKILL_FORCE` (0.4) x skill). Rulers keep their skill on the ruler record (`realms.py`): rule +`SKILL_RULE` (0.05) a turn on the throne, war +`SKILL_WAR` (0.08) a battle; ability and martial act as trait + `SKILL_EFFECT` (0.25) x skill, at most 1 (`realms.skilled`: unrest fading, coups, might). A ruler's card shows the skill (`card()["skill"]`), and `heir_of` for an heir.
- **Personal unions**: the ruler of two realms is one character (the second ruler record, `twin`, is not made a character again).

