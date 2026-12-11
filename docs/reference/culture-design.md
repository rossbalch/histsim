# Culture: dress, arms and signs

What is built, how it ties to the history, and its limits. Code: `histsim/sim/culture.py` (the part), `culture_tables.py` (the choices and their fits), `culture_words.py` (words and stories), `histsim/emblems.py` (drawing emblems), `histsim/portraits.py` (dress on portraits).

## The rule it keeps

Culture is read only. It reads the history (who speaks what where, farming, techniques, towns and their trade, realms and the annals) and nothing in the history reads it. Its chance comes only from the rng systems `culture.*` (and `portraits.dress` when drawing), which no other part draws, so the main world's fingerprint is unchanged: seed 1, all species, year 4000, `fbf8e0c28d73148e`. Its state is saved in keyframes (`pack`), restored, forked and replayed like the other parts, and it reads the land again after a sundering (`reland`).

## Dress

A people is the speakers of one language. Each has a tradition: 22 choices from the tables.

- Everyday dress: cloth (fur, hide, wool, felt, linen, cotton, bark cloth), cut (tunic, wrap over one shoulder, robe, crossed coat, broad cloth over the shoulders, laced shirt, standing collar, fur-trimmed hooded coat, cape over bare shoulders, cloak), pattern (plain, border, bands, stripes, checks, dots, zigzag, chevrons, lozenges), three colours, headgear and who wears it, women's and men's hair, beards, ornament and its metal, fastening, face paint and who wears it.
- Notable dress: its own cut, headgear (circlet, tall hat, plumes at one side, fine headcloth or wrap, fur hat), pattern, two colours and metal.

Where the choices come from:

- **Land and means.** Every 25 years each living people's setting is read from where its speakers live: warmth, rain, coasts, mountains, forest, how many gather, till or herd, techniques, towns, the trade flowing through its towns (its wealth), whether it rules a realm, and the deposits within two cells of its land (copper, tin, gold, silver, iron). Each option has a fit to that setting (`culture_tables.py`). Dyes grow where they grow (woad-like blue on farmed cool land, deep blue in hot wet farmland, lichen violet in the cold and on coasts, gall black where iron and forest meet); the rare ones (sea purple, insect crimson, saffron) go into everyday cloth only where a people is rich, into fine cloth more readily. Metals must be at hand or come by trade.
- **Inheritance.** A language born of another takes its parent's dress, and each choice may be made anew (one in four), so peoples who part grow apart. The first peoples choose what suits their land, leaning as their family's lasting tastes lean.
- **Contact.** Each step a people may take one choice from a people it deals with: along trade routes (`trade.contacts`), from its rulers (towns held by a realm whose seat speaks another language), or over a shared border. The richer and the ruling are copied more; a choice is taken only if it suits the taker. Trade also brings dyes and metals.
- **Change.** A choice that no longer suits (a dye or metal no longer to be had, a cut too cold for the land) gives way; its story names the land, or the other choice of dress it no longer went with (a fastening its cut, a woven pattern or fur coat its cloth, a way of hair kept by the other sex). Now and then a choice changes with fashion.

Each change is logged with its year, the old and new choice, and its cause and source, so a people's dress tells its own story ("Came to wear striped cloth, as the Hanepar did (through trade).").

In the main world at year 4000 a living people changes about one choice every 80 years on average (fashion about one in 170 years, borrowing and land the rest); big traders change faster.

## Arms

A realm's arms are made when the annals record its founding, from recorded facts only:

- the field: a colour word in the realm's name, else a colour of its people's finest cloth;
- the charge: a word in its name, its founder's name, the land at its first seat (a fire mountain, mountains, the sea, a river, marsh, forest, snow, dry land, herds, fields), or a broken chain for a rising;
- the division: from a word in its name (valley, hill, field, sea, shore, island), now and then from the coast or mountains at its seat, else as its makers chose;
- above, the sign of the faith of its seat if the founder was zealous;
- a realm born of civil war keeps its parent's arms with the colours reversed and a border; the heir of a fallen realm keeps its charge with a label (not its parent's empire border or faith sign; its own zealous founder may set his faith's sign above).

They change only when the annals record: a usurper (the realm keeps its emblem, borne in a colour of the new house), a change of faith (a zealous ruler sets the new faith's sign above; otherwise the old sign is taken down), a conquest (the first conquered realm's charge goes in the corner), or the realm's title becoming an empire (a gold border). Every version keeps the facts it came from; `arms_story` turns them into sentences, and `arms_of(realm, year)` gives the arms as they stood in any year.

Faith signs are made when a faith arises: the charge shows what it worships, coloured by that worship, with a different field now and then so that faiths of one worship tell apart; a faith that splits keeps its parent's sign within another ring.

Charges are drawn in code (`emblems.py`): 37 kinds. None is a cross, crescent, swastika, five-pointed star, triskele or other real religious, political or national sign; stars are drawn as a cluster of four-pointed stars, the moon full, wind as three gusts, the sun with ten rays and never red on white or silver. Banners are tall and tailed, not national-flag rectangles.

## Drawing

- Portraits take `dress=culture.wear_of(language)`: cut and neckline, cloth colours and pattern, headgear by who wears it, the custom hairstyle and beard (where the person's hair allows it), ornament and fastening in the right metal, face paint. `notable=True` draws the finer dress; notables may carry the realm's arms on a brooch or pendant, a small banner in the corner, and the faith's sign. Without `dress` a portrait is drawn exactly as before. The face is the same with or without dress (dress draws on its own chance).
- The faces sheet adds "Dress by people" (the largest people of each species and climate first: four portraits, the dress in words, colour swatches, how it came to be) and "Arms of realms" and "Signs of faiths" with their stories.
- The viewer's realm panel shows the realm's banner, blazon and story as of the year shown.
- The region pack gives each realm's arms (blazon, story, SVG in `region.json`; blazon and story in `realms.md`) and each language's dress (`peoples.md`).

## Limits

- Dress is a people's alone: there is no dress by rank beyond everyday and notable, by trade or by age, and no change of dress within a people from place to place.
- A people's land word and setting are its speakers' average; peoples spread over many climates dress for the middle.
- Contact by rule uses the speech at a realm's seat; a realm of mixed speech copies one tongue only.
- Arms change only on the four kinds of record named; capital moves, house names, marriages and wars leave them alone. A conquest only sets the first corner.
- Faith signs never change after they are made.
- The charge vocabulary is limited to the meanings it lists; a name or worship outside it falls back to the land or a tower.
- Portraits show the shoulders only: belts, hems and full garments are told in words but not drawn.
