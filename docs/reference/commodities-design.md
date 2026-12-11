# Commodity tree (provisional)

6 December 2026, revised after the first read-through; the animals and the technology tree reworked on 7 December. Data and reader: `histsim/sim/commodities.py`; checks: `tests/test_commodities.py`. The economy (`docs/reference/economy-design.md`) is built on it.

## The idea

Every good has a **path** (super type / sub type / group), a **rarity**, a **value class**, **bulk** and **perishability**, and **needs**: what a patch of land must offer for the good to be had there. The needs are read from the world's own data (Orogen's climate, soil, rock, rivers, volcanoes and deposits, and the magic field), so a good is rare *because its conditions are narrow in this world*. Saffron is rare because few cells are cool, dry, high, on limestone or sandstone and poor of soil; flax is common because many cells are cool and moderately wet.

The label is what we expect. `share()` measures what a world gives (share of land cells that meet the needs), and the tests fail if a good's measured share leaves its rarity's band on the main world, or strays more than a factor of two outside it on the second world. Every good must also exist somewhere (at least 0.05 % of the land).

| Rarity | Share of land that can produce it | Goods |
|---|---|---|
| common | 15 % or more | 42 |
| uncommon | 4 to 15 % | 49 |
| rare | 1 to 4 % | 59 |
| precious | under 1 % | 19 |

**169 goods** in all (the animals went from 14 to 39, bees gave wax as a good of its own). Value classes: 1 cheap and bulky (grain, timber, stone), 2 ordinary (cloth, wine, iron), 3 valuable (copper, silk, sugar), 4 luxury (spices, silver, pearls), 5 treasure (gold, diamonds, the rarest spices, most magic). Bulk (1 = a cartload of stone, 0 = a pouch of saffron) and perishability (1 = fresh fish) decide later what can be carried far.

## Super types

- **Crops**: food, spice, sweetener, drink, textile, dye, oil, medicine.
- **Animals**: herd, mount, farmyard, hide, wild. What most people call animals and their products.
- **Creatures** (new): living things nobody thinks of as animals: insects (bees, silkworms, dye and resin insects), molluscs (shellfish, pearls, murex, cowries), reefs (coral and sponge), fungi (mushrooms, truffles) and worms (leeches).
- **Natural Resources** (was *Forest*): what is neither mineral, crop nor creature: wood and cane, bark, gum and resin, fibre (reed, papyrus), fuel (firewood, peat), fertiliser (guano), wild forage and hot springs.
- **Sea**: fish, great beasts and seals, salt, weed.
- **Minerals**: stone, pigment, salt, chemical, metal, gem, fuel.
- **Magical**: crystal, stone, metal, beast, herb, wood, water; all read from the magic field.

Processed goods (cloth, metalwork, wine, bronze, weapons, tools) are the next layer and are not here yet; they will be made *from* these, which is where technology enters.

## Decisions taken (from the first read-through)

1. **Names stay the ordinary names** (saffron, potato, iron) in every world, fantasy or not. A people may later coin its own word through the language system; the default is the regular name.
2. **Species develop specialties that fit where they live.** Two things decide it: *where a species lives* (which goods its land can make at all) and *aptitude* (how well it takes to the work). Aptitude is its trait for that kind of work (`farming`, `delving`, `magic_affinity`) and its own **knacks**, a table in the scenario of path-or-id = multiplier. `specialties()` ranks what a species' home land is unusually rich in, weighted by aptitude.
3. **The magic list is much wider** (31 goods, from 3).
4. **Quality varies with local conditions**: four grades, from how near the middle of its range a cell sits (and how rich the deposit is, for ores). A fine place sells dearer.
5. **Forest became Natural Resources**, and **Creatures** is a new super type.
6. **Technology**: a tree of 117 technologies in 6 ages (it was 42); each good needs the one that opens it, and a technology needs *every* one of its prerequisites.

## Technology

Six ages: 0 Foraging, 1 Farming, 2 Bronze, 3 Iron, 4 Steel, 5 Industry. A good needs **one technology** (the one that opens it; with none named it is had by foraging) and everything that technology rests on. An id match beats a path prefix; a longer prefix beats a shorter. A technology tends to be found *where the goods it opens are* (smelting among people with copper, wood and clay; riding among horses; silk-rearing among mulberry groves). Three already exist in the simulation: farming (`peoples.farming`), seafaring and delving (`mining`); irrigation matches the farming techniques (canal, flood, terrace); spellcraft is the magic system.

**Gating.** A place can learn a technology only if it knows **every** technology in its `requires`, by whatever means (local finding, trade, spread, inspiration, cascade). Nothing is learned by skipping a step. If a place loses a technology it loses everything that rests on it, down the tree. (Earlier, one missing prerequisite could be leapt; the leaping now happens among technologies whose prerequisites are all known: ferment, cascades, inspiration, learning.) A few have a **gap**: they wait years after a prerequisite has been known at the place (`GAPS` in `economy.py`: iron-working 150 years after bronze-working, steelmaking 120 after iron-working, printing 150 after papermaking, scientific method 80 after printing, germ theory 80 after microscopy, gunpowder, cannon, railways, steam power, banking, bureaucracy, sanitation, the heavy plough).

**Branches** (what the games and history agree on): writing and learning, law and government, agriculture, sanitation and health, transport, building and war, besides the older foundations. Each branch is a tree with depth (the longest chain, germ theory, is 9 technologies deep) and cross-links (writing feeds law, law feeds banking and quarantine, masonry feeds roads, aqueducts and fortification, the wheel feeds carts, watermills, roads and chariots of war). The magic techs (spellcraft, high magic, enchanting, arcane smithing) stay where they were.

**Effects.** Many technologies change the place that knows them (`fx`), summed over its known technologies with diminishing returns and a cap (`FX_CAP`): `farm` (the capacity of farms: `farm_factor` x (1 + 0.6 x effect), at most +36 %), `health` (fewer die in a bad year, x (1 - 0.6 x effect); and the place's size ceiling x (1 + 0.3 x effect)), `admin` (a realm's span and how fast unrest fades; read by realms), `mobility` (cost of land routes, trade), `sea` (cost of sea routes), `learning` (how readily the place finds more technology, up to twice), `defence` and `arms` (read by realms; arms also adds to what the place's best arms give). Read them with `Economy.effect(name)` and `Economy.row_effect(name, territory)`.

### Foundations (the ages of foraging and farming)

| Technology | Age | Rests on | Opens | Effects |
|---|---|---|---|---|
| `foraging` Foraging and hunting | Foraging | — | — | — |
| `farming` Farming (in the sim) | Farming | — | Wheat; Barley; Rye and oats; Millet and sorghum; Maize; 9 more | — |
| `herding` Herding | Farming | — | Cattle (beef and draught); Bison and buffalo; Sheep (mutton and milk); Goats; Pigs; 9 more | — |
| `weaving` Weaving | Farming | `farming` | Flax (linen); Hemp (rope and sailcloth); Cotton; Ramie and jute; made: Linen cloth; made: Woollen cloth; made: Felt | learning 0.02 |
| `pottery` Pottery and brick | Farming | — | Clay (brick, pottery); made: Bricks and tile; made: Pottery | — |
| `tanning` Tanning | Farming | `herding` | made: Tanned leather; made: Fur garments | — |
| `carpentry` Carpentry | Farming | — | made: Planks and beams | — |
| `quarrying` Quarrying | Bronze | — | Marble and fine stone; Jade and lapis; Slate and roofing stone; Rock crystal and quartz | — |
| `lime-burning` Lime-burning | Bronze | `pottery` | Lime and mortar | — |
| `irrigation` Irrigation (in the sim) | Bronze | `farming` | Paddy rice; Dates and figs | farm 0.1 |
| `orcharding` Orcharding and grafting | Bronze | `farming` | Apples and pears; Grapes; Olives; Oranges and lemons; Bananas and mango; 3 more | farm 0.02 |
| `pressing` Pressing and oil-making | Bronze | `farming` | Oilseeds (rape, sesame); made: Olive oil; made: Cheese and butter | — |
| `brewing` Brewing | Bronze | `farming` | Hops and malting barley; made: Beer and ale | — |
| `dyeing` Dyeing | Bronze | `weaving` | Woad and weld; Madder and safflower; Cochineal; Kermes; Lac (shellac and red resin); 1 more; made: Dyed cloth | — |
| `herbalism` Herbalism and physic | Bronze | `farming` | Poppy and medicinal herbs; Leeches | health 0.04 |
| `spice-growing` Spice-growing | Bronze | `orcharding` | Ginger and turmeric; Pepper; Cinnamon and cassia; Cloves and nutmeg; Saffron; 1 more | — |
| `tapping` Tapping trees | Bronze | — | Frankincense and myrrh; Rubber and gutta | — |
| `salt-making` Salt-making | Bronze | `pottery` | Sea salt; made: Salted and dried fish | — |
| `riding` Riding and packing | Bronze | `herding` | Horses; Donkeys; Mules; Camels | mobility 0.03 |
| `seafaring` Seafaring (in the sim) | Bronze | — | — | sea 0.04 |
| `diving` Diving | Bronze | `seafaring` | Pearls; Coral and sponge | — |
| `delving` Delving (deep mining) (in the sim) | Bronze | — | Rock salt; Sulphur and alum; Gold; Diamonds; Gemstones (ruby, emerald, sapphire); 1 more | — |
| `smelting` Smelting | Bronze | `delving`, `pottery` | Copper; Tin; Lead and zinc; Silver; made: Jewellery | — |
| `spellcraft` Spellcraft (in the sim) | Bronze | — | Ley-crystal; Starstone; Emberglass; Tidestone; Frostglass; 14 more | — |
| `charcoal` Charcoal-burning | Bronze | `pottery` | made: Charcoal | — |
| `bronze-working` Bronze-working | Bronze | `smelting` | made: Bronze; made: Bronze tools; made: Bronze arms | arms 0.03 |
| `shipbuilding` Shipbuilding | Bronze | `carpentry`, `seafaring` | made: Ships | sea 0.05 |
| `plantation` Plantation farming | Iron | `irrigation`, `orcharding` | Sugar cane; Tea; Coffee; Cacao; Indigo; 1 more | — |
| `iron-working` Iron-working | Iron | `smelting`, `bronze-working` | Iron; made: Wrought iron; made: Iron tools and plough-shares; made: Iron arms | arms 0.04 |
| `silk-rearing` Silk-rearing | Iron | `weaving`, `orcharding` | Silk; made: Silk cloth | — |
| `whaling` Whaling | Iron | `seafaring` | Whale oil and bone | — |
| `alchemy` Alchemy | Iron | `pottery`, `lime-burning` | Saltpetre; made: Perfume and unguents; made: Potions and tinctures | learning 0.03 |
| `high-magic` High magic | Iron | `spellcraft` | Dragonbone; Frost-wyrm scale; Griffin feather and talon; Unicorn horn; Phoenix ash; 2 more | — |
| `minting` Minting | Iron | `smelting` | made: Coin | admin 0.04, commerce 0.06 |
| `glassmaking` Glassmaking | Iron | `pottery`, `lime-burning` | made: Glass | — |
| `papermaking` Papermaking | Iron | `weaving` | made: Paper and vellum | learning 0.05 |
| `enchanting` Enchanting | Iron | `spellcraft` | made: Ward-lamps | — |
| `blast-furnace` Blast furnace | Steel | `iron-working` | Platinum and chromium; Nickel | — |
| `deep-mining` Deep mining | Steel | `delving`, `engineering` | Coal | — |
| `arcane-smithing` Arcane smithing | Steel | `spellcraft`, `iron-working` | Moonsilver; Deepsteel; Orichalc; Spirit-gold; Starmetal; made: Enchanted blades; made: Wyrm-scale armour | — |
| `steelmaking` Steelmaking | Steel | `iron-working`, `charcoal` | made: Steel; made: Steel arms | arms 0.06 |
| `electrolysis` Electrolysis | Industry | `blast-furnace` | Bauxite and aluminium | — |
| `drilling` Deep drilling | Industry | `blast-furnace` | Oil and gas | — |

### Writing and learning

| Technology | Age | Rests on | Opens | Effects |
|---|---|---|---|---|
| `tally` Counting and tallies | Farming | `farming` | — | learning 0.03, admin 0.01 |
| `numerals` Numerals and reckoning | Bronze | `tally` | — | learning 0.03, admin 0.01 |
| `writing` Writing | Bronze | `tally`, `pottery` | made: Pens and ink; made: Scrolls and tablets | learning 0.12, admin 0.06 |
| `calendar` The calendar | Bronze | `numerals`, `farming` | — | farm 0.04, learning 0.03, admin 0.02 |
| `mathematics` Mathematics | Iron | `writing`, `numerals` | — | learning 0.08 |
| `surveying` Surveying | Iron | `mathematics` | — | admin 0.02 |
| `astronomy` Astronomy | Iron | `calendar`, `mathematics` | — | learning 0.05 |
| `philosophy` Philosophy | Iron | `writing`, `mathematics` | — | learning 0.1, admin 0.04 |
| `schools` Schools and scholars | Iron | `writing`, `philosophy` | — | learning 0.15 |
| `libraries` Libraries | Iron | `schools`, `papermaking` | made: Books | learning 0.1 |
| `universities` Universities | Steel | `schools`, `libraries`, `courts` | — | learning 0.18, admin 0.02 |
| `cartography` Maps and charts | Iron | `surveying`, `writing` | made: Charts and maps | mobility 0.02, sea 0.02 |
| `printing` Printing | Steel | `papermaking`, `writing`, `pressing` | made: Printed books | learning 0.15 |
| `optics` Optics and lenses | Steel | `glassmaking`, `mathematics` | made: Lenses and spectacles | learning 0.05 |
| `natural-philosophy` Natural philosophy | Steel | `philosophy`, `astronomy`, `mathematics` | — | learning 0.12 |
| `clockwork` Clockwork | Steel | `mathematics`, `iron-working` | made: Clocks | learning 0.04, admin 0.02 |
| `scientific-method` The scientific method | Industry | `natural-philosophy`, `printing`, `optics` | — | learning 0.3 |
| `microscopy` Microscopy | Industry | `optics`, `natural-philosophy` | — | learning 0.04 |

### Law and government

| Technology | Age | Rests on | Opens | Effects |
|---|---|---|---|---|
| `customary-law` Customary law and moots | Farming | `farming` | — | admin 0.04 |
| `taxation` Tribute and taxation | Bronze | `customary-law`, `tally` | — | admin 0.08 |
| `code-of-law` A code of laws | Iron | `customary-law`, `writing` | — | admin 0.12 |
| `courts` Courts and judges | Iron | `code-of-law`, `taxation` | — | admin 0.08, commerce 0.02 |
| `census` Census and registers | Iron | `numerals`, `taxation`, `writing` | — | admin 0.08 |
| `bureaucracy` Bureaucracy | Iron | `code-of-law`, `census` | — | admin 0.2 |
| `diplomacy` Diplomacy | Iron | `writing`, `code-of-law` | — | admin 0.04, learning 0.02 |
| `couriers` Couriers and relay posts | Iron | `roads`, `bureaucracy` | — | admin 0.1, mobility 0.03 |
| `guilds` Guilds and charters | Iron | `customary-law`, `minting`, `weaving` | — | commerce 0.1, learning 0.02 |
| `banking` Banking and credit | Steel | `minting`, `mathematics`, `code-of-law` | — | admin 0.06, commerce 0.15 |
| `civil-service` Civil service | Steel | `bureaucracy`, `schools` | — | admin 0.2 |
| `parliament` Parliament and estates | Steel | `courts`, `taxation`, `guilds` | — | admin 0.1, commerce 0.03 |
| `public-finance` Public finance | Industry | `banking`, `civil-service` | — | admin 0.15, commerce 0.05 |
| `constitution` A written constitution | Industry | `parliament`, `printing`, `civil-service` | — | admin 0.15 |
| `telegraph` The telegraph | Industry | `electrolysis`, `couriers` | — | admin 0.12, learning 0.05 |

### Agriculture

| Technology | Age | Rests on | Opens | Effects |
|---|---|---|---|---|
| `ard` Ard plough | Farming | `farming`, `herding` | — | farm 0.08 |
| `manuring` Manuring and composting | Bronze | `farming`, `herding` | — | farm 0.06 |
| `granaries` Granaries | Bronze | `farming`, `carpentry` | — | farm 0.03, health 0.03 |
| `beekeeping` Beekeeping | Bronze | `farming` | Beeswax | — |
| `candlemaking` Candles and rendering | Bronze | `herding` | made: Candles; made: Soap | learning 0.01 |
| `viticulture` Viticulture | Bronze | `orcharding`, `brewing` | made: Wine | — |
| `harness` Harness and the horse collar | Iron | `riding`, `tanning` | made: Saddles and harness | mobility 0.05, farm 0.02 |
| `heavy-plough` Heavy plough | Iron | `iron-working`, `ard`, `harness` | made: Heavy ploughs | farm 0.18 |
| `crop-rotation` Crop rotation | Iron | `ard`, `calendar`, `manuring` | — | farm 0.15 |
| `watermill` Watermill | Iron | `wheel`, `masonry` | made: Milled flour | farm 0.04 |
| `selective-breeding` Selective breeding | Iron | `herding`, `numerals` | Fine wool (breeding flocks) | farm 0.06 |
| `drainage` Drainage and dykes | Iron | `irrigation`, `surveying` | — | farm 0.08 |
| `canal-irrigation` Irrigation canals | Iron | `irrigation`, `surveying`, `masonry` | — | farm 0.1 |
| `windmill` Windmill | Steel | `watermill`, `weaving` | — | farm 0.03 |
| `fertiliser` Fertiliser | Steel | `manuring`, `alchemy` | Guano and bone-meal | farm 0.15 |
| `steam-power` Steam power | Industry | `blast-furnace`, `engineering` | made: Steam engines | farm 0.03 |

### Sanitation and health

| Technology | Age | Rests on | Opens | Effects |
|---|---|---|---|---|
| `wells` Wells and cisterns | Bronze | `pottery` | — | health 0.05 |
| `medicine` Medicine | Iron | `herbalism`, `writing` | — | health 0.1 |
| `aqueducts` Aqueducts | Iron | `masonry`, `surveying`, `wells` | — | health 0.08, admin 0.02 |
| `sewers` Sewers and drains | Iron | `aqueducts`, `pottery` | — | health 0.08 |
| `public-baths` Public baths | Iron | `aqueducts`, `lime-burning` | — | health 0.05 |
| `hospitals` Hospitals | Steel | `medicine`, `bureaucracy` | — | health 0.12 |
| `quarantine` Quarantine | Steel | `medicine`, `code-of-law`, `census` | — | health 0.1 |
| `apothecary` Apothecaries | Steel | `medicine`, `alchemy` | made: Medicines and salves | health 0.06 |
| `sanitation` Sanitation | Steel | `wells`, `aqueducts`, `sewers` | — | health 0.2 |
| `public-health` Public health | Steel | `sanitation`, `bureaucracy`, `census` | — | health 0.15 |
| `germ-theory` Germ theory | Industry | `microscopy`, `medicine`, `sanitation` | — | health 0.3 |

### Transport

| Technology | Age | Rests on | Opens | Effects |
|---|---|---|---|---|
| `wheel` The wheel and cart | Bronze | `carpentry`, `pottery` | made: Carts and wagons | mobility 0.04 |
| `roads` Roads | Iron | `wheel`, `surveying`, `quarrying` | — | mobility 0.15 |
| `bridges` Bridges | Iron | `carpentry`, `masonry` | — | mobility 0.06 |
| `rigging` Rigging and sails | Iron | `shipbuilding`, `weaving` | — | sea 0.08 |
| `canals` Canals and locks | Steel | `engineering`, `canal-irrigation` | — | mobility 0.12 |
| `carriage` Carriages | Steel | `wheel`, `harness`, `iron-working` | made: Carriages | mobility 0.06 |
| `compass` The lodestone compass | Steel | `iron-working`, `astronomy` | — | sea 0.05 |
| `navigation` Navigation | Steel | `cartography`, `compass`, `astronomy` | — | sea 0.1 |
| `full-rigged-ship` Full-rigged ships | Steel | `rigging`, `navigation` | made: Full-rigged ships | sea 0.12 |
| `railways` Railways | Industry | `steam-power`, `roads` | — | mobility 0.35 |

### Building and war

| Technology | Age | Rests on | Opens | Effects |
|---|---|---|---|---|
| `armour` Armour | Bronze | `bronze-working`, `tanning` | — | arms 0.04 |
| `masonry` Masonry | Bronze | `quarrying`, `lime-burning` | — | defence 0.03, health 0.01 |
| `arches` Arches and vaults | Iron | `masonry` | — | — |
| `engineering` Engineering | Iron | `arches`, `mathematics`, `surveying` | — | defence 0.02, admin 0.02 |
| `fortification` Fortification | Iron | `masonry`, `arches` | — | defence 0.15 |
| `siege-engines` Siege engines | Iron | `engineering` | made: Siege towers and engines | arms 0.05 |
| `standing-army` Standing army | Iron | `bureaucracy`, `iron-working`, `taxation` | — | arms 0.1, defence 0.08 |
| `castles` Castles | Steel | `fortification`, `engineering` | — | defence 0.15 |
| `gunpowder` Fire-powder | Steel | `alchemy`, `charcoal` | made: Fire-powder | arms 0.05 |
| `drill` Drill and discipline | Steel | `standing-army`, `steelmaking` | — | arms 0.08, defence 0.06 |
| `cannon` Cannon and firearms | Industry | `gunpowder`, `blast-furnace` | made: Cannon and muskets | arms 0.15 |

Goods by the age they first become possible: Foraging 38, Farming 33, Bronze 70, Iron 18, Steel 8, Industry 2.

## Species, aptitude and knacks

`aptitude = (0.5 + trait) × knack`, about 0.4 to 2, where the trait is 0 to 1 (farming counts above 1 as 1) and neutral work (fish, timber, stone) has base 1. Which trait counts is set by the good's path: Minerals/Metal, Gem, Fuel, Salt and Chemical by `delving`; Magical by `magic_affinity`; Crops and farm herds by `farming`. A species' `knacks` multiply on top. The main scenario gives:

- **Humans** (delving 0.15, magic 0.4, farming 1.0): Sea ×1.2, Animals/Mount ×1.3, Crops/Food ×1.1
- **Highland folk** (delving 0.9, magic 0.3, farming 0.9): Minerals/Stone ×1.4, Minerals/Metal ×1.2, Animals/Herd/Highland stock ×1.3, Animals/Herd/Small stock ×1.2
- **Forest folk** (delving 0.02, magic 0.9, farming 0.5): Natural Resources/Wood ×1.4, Crops/Medicine ×1.3, Creatures ×1.3, Magical/Herb ×1.3

What each species' home land is unusually rich in, weighted by aptitude (`specialties`, main world, magic at the scenario's abundance):

- **Humans**: Maize, Paddy rice, Oranges and lemons, Bananas and mango, Coconut, Cassava and yam, Olives, Millet and sorghum, Dates and figs, Beans, peas and lentils
- **Highland folk**: Yak and llama, Goats, Poppy and medicinal herbs, Jade and lapis, Marble and fine stone, Saffron, Tea, Grapes, Rock crystal and quartz, Gemstones
- **Forest folk**: Sunpetal, Moonbloom and spell-herbs, Ebony, sandalwood and cedar, Bamboo and cane, Hardwood, Oak bark and tannin, Cork, Ghost-silk, Tobacco, Cochineal

A person's skill will later grow by practice on top of this (the species' *aptitude* is its starting lean; the work its people actually do makes the specialty). Humans, who can live almost anywhere, come out as generalist farmers and sailors; the others are shaped by their narrower homes.

## Quality

`quality(good, cell)` is 0 where the good cannot be had and 0 to 1 where it can: for climate, how near the middle of the good's range a cell sits (wheat does best mid-range, not at the edge); for soil, water, volcanic and magic readings, how strong they are; for an ore, the deposit's richness (Orogen's rich grade, 0.7, is 1). Grades: poor (17.0 % of producing cells, ×0.6 the price), fair (43.6 % of producing cells, ×1 the price), fine (32.5 % of producing cells, ×1.6 the price), choice (6.9 % of producing cells, ×2.6 the price). Goods whose conditions have no degree (stone, clay, lime) are all of fine quality.

## What the measurements taught

- **Orogen's deposits are very uneven.** Tin is under 0.2 % of land and platinum and chromium under 1 %, so they are precious here whatever we would like; iron is on a fifth of the land. Bronze, which needs copper and tin, is therefore a *trade* good. Nickel is precious as well.
- **A "poor" grade is plentiful, a "rich" one scarce.** Deposits are read at a level per metal, so the share follows the label.
- **The magic field has a ceiling.** At the usual abundance, 60 % of land has none, a fifth has 0.2 or more, 4 % has 0.5 or more and the top 1 % sits at the field's cap (0.86). The rarest magic goods (dragonbone, kraken ink, starstone) are therefore tied to a second condition (fire mountains, strong coasts, high peaks) to stay under 1 %. Scenarios with more magic abundance will have more of every magic good; they were measured at 0.5.
- Fish uses the sea, a big river or a lake, so inland peoples fish too.

## The tree

Land share is the share of land cells that can make the good, on the main world and on the second (magic goods on the main world only). The last column is the technology the good needs.

### Crops

| Good | Group | Rarity | Value | Needs | Land share (main / second) |
|---|---|---|---|---|---|
| Wheat | Food/Cool grain | common | 1 | Farming | 20.2 % / 24.5 % |
| Barley | Food/Cool grain | common | 1 | Farming | 31.1 % / 37.6 % |
| Rye and oats | Food/Cool grain | common | 1 | Farming | 29.0 % / 30.5 % |
| Millet and sorghum | Food/Warm grain | common | 1 | Farming | 34.4 % / 36.4 % |
| Maize | Food/Warm grain | common | 1 | Farming | 19.6 % / 20.9 % |
| Paddy rice | Food/Paddy grain | uncommon | 2 | Irrigation | 5.8 % / 6.8 % |
| Potato | Food/Root and tuber | common | 1 | Farming | 21.6 % / 25.8 % |
| Cassava and yam | Food/Root and tuber | uncommon | 1 | Farming | 14.4 % / 11.9 % |
| Beans, peas and lentils | Food/Pulse | common | 1 | Farming | 43.2 % / 48.3 % |
| Cabbage, onion and roots | Food/Vegetable | common | 1 | Farming | 25.5 % / 34.0 % |
| Apples and pears | Food/Fruit | common | 1 | Orcharding and grafting | 16.4 % / 18.5 % |
| Grapes | Food/Fruit | uncommon | 2 | Orcharding and grafting | 6.2 % / 6.7 % |
| Olives | Food/Fruit | uncommon | 2 | Orcharding and grafting | 8.8 % / 11.9 % |
| Oranges and lemons | Food/Fruit | uncommon | 3 | Orcharding and grafting | 6.1 % / 11.8 % |
| Dates and figs | Food/Fruit | uncommon | 2 | Irrigation | 4.5 % / 6.4 % |
| Bananas and mango | Food/Fruit | uncommon | 2 | Orcharding and grafting | 9.3 % / 6.1 % |
| Coconut | Food/Fruit | rare | 2 | Orcharding and grafting | 2.0 % / 2.2 % |
| Chestnut, almond and walnut | Food/Nut | uncommon | 2 | Orcharding and grafting | 14.5 % / 17.8 % |
| Garlic, mustard and herbs | Spice/Common seasoning | common | 1 | Farming | 40.6 % / 52.3 % |
| Ginger and turmeric | Spice/Warm spice | uncommon | 3 | Spice-growing | 5.6 % / 5.4 % |
| Pepper | Spice/Warm spice | rare | 4 | Spice-growing | 1.3 % / 0.7 % |
| Cinnamon and cassia | Spice/Warm spice | rare | 4 | Spice-growing | 1.3 % / 0.9 % |
| Cloves and nutmeg | Spice/Island spice | precious | 5 | Spice-growing | 0.2 % / 0.1 % |
| Saffron | Spice/Fine spice | rare | 5 | Spice-growing | 1.7 % / 2.8 % |
| Vanilla | Spice/Fine spice | precious | 5 | Spice-growing | 0.3 % / 0.2 % |
| Sugar cane | Sweetener/Sugar cane | uncommon | 3 | Plantation farming | 4.8 % / 5.0 % |
| Tea | Drink/Leaf | rare | 4 | Plantation farming | 1.2 % / 1.0 % |
| Coffee | Drink/Bean | rare | 4 | Plantation farming | 2.5 % / 1.7 % |
| Cacao | Drink/Bean | rare | 4 | Plantation farming | 3.0 % / 1.8 % |
| Hops and malting barley | Drink/Brewing | uncommon | 2 | Brewing | 11.5 % / 12.5 % |
| Flax (linen) | Textile/Bast fibre | common | 2 | Weaving | 20.1 % / 23.7 % |
| Hemp (rope and sailcloth) | Textile/Bast fibre | common | 2 | Weaving | 22.0 % / 29.8 % |
| Cotton | Textile/Seed fibre | uncommon | 3 | Weaving | 12.2 % / 14.0 % |
| Ramie and jute | Textile/Bast fibre | uncommon | 2 | Weaving | 4.2 % / 4.4 % |
| Mulberry (for silk) | Textile/Silk leaf | uncommon | 2 | Orcharding and grafting | 11.3 % / 17.2 % |
| Woad and weld | Dye/Plant dye | common | 2 | Dyeing | 19.6 % / 24.7 % |
| Madder and safflower | Dye/Plant dye | uncommon | 3 | Dyeing | 10.5 % / 17.0 % |
| Indigo | Dye/Plant dye | rare | 4 | Plantation farming | 4.0 % / 3.4 % |
| Oilseeds (rape, sesame) | Oil/Seed oil | common | 2 | Pressing and oil-making | 37.1 % / 43.2 % |
| Poppy and medicinal herbs | Medicine/Narcotic | rare | 4 | Herbalism and physic | 3.6 % / 3.4 % |
| Tobacco | Medicine/Narcotic | uncommon | 3 | Plantation farming | 13.8 % / 17.0 % |

### Animals

Stock and beasts of burden, farmyard birds, and what they give as goods of their own: milk, wool and other fleece, hides, pelts, feathers, fat and bone (and, under Creatures, wax). Wool, hides and furs used to be bundled into the animal; now `woolcloth` is made from wool, `leather` from hides and bark, `furs` (fur garments) from pelts, `candles` from tallow or wax, `cheese` from milk, `ink` from feathers and bark. Fleece and milk come with herding, mounts with riding, merino wool with selective breeding, wax with beekeeping; hunted goods (hides, pelts, feathers, tallow, bone) with foraging. The species knacks (`Animals/Herd/Small stock`, `Animals/Herd/Highland stock`, `Animals/Mount`) still match.

| Good | Group | Rarity | Value | Needs | Land share (main / second) |
|---|---|---|---|---|---|
| Cattle (beef and draught) | Herd/Large stock | common | 2 | Herding | 25.4 % / 32.4 % |
| Bison and buffalo | Herd/Large stock | uncommon | 2 | Herding | 11.6 % / 16.9 % |
| Sheep (mutton and milk) | Herd/Small stock | common | 2 | Herding | 44.4 % / 53.8 % |
| Goats | Herd/Small stock | common | 1 | Herding | 15.7 % / 15.4 % |
| Pigs | Herd/Small stock | common | 1 | Herding | 33.5 % / 35.9 % |
| Water buffalo | Herd/Wet stock | uncommon | 2 | Herding | 6.3 % / 7.9 % |
| Yak | Herd/Highland stock | rare | 2 | Herding | 1.8 % / 2.6 % |
| Llama and alpaca | Herd/Highland stock | rare | 2 | Herding | 1.2 % / 2.3 % |
| Reindeer and cold herds | Herd/Cold stock | uncommon | 2 | Herding | 14.2 % / 14.3 % |
| Horses | Mount/Riding and war | uncommon | 3 | Riding and packing | 11.9 % / 12.3 % |
| Donkeys | Mount/Pack beast | uncommon | 2 | Riding and packing | 14.9 % / 13.3 % |
| Mules | Mount/Pack beast | uncommon | 3 | Riding and packing | 12.6 % / 12.1 % |
| Camels | Mount/Desert beast | rare | 3 | Riding and packing | 2.3 % / 0.8 % |
| Poultry and eggs | Farmyard/Poultry | common | 1 | Farming | 61.6 % / 64.5 % |
| Geese | Farmyard/Waterfowl | uncommon | 1 | Farming | 13.6 % / 20.6 % |
| Ducks | Farmyard/Waterfowl | uncommon | 1 | Farming | 13.6 % / 20.4 % |
| Rabbits and hares | Farmyard/Warren | common | 1 | Farming | 59.6 % / 63.7 % |
| Milk and cream | Dairy/Milk | common | 1 | Herding | 25.4 % / 32.4 % |
| Wool | Fleece/Wool | common | 2 | Herding | 44.4 % / 53.8 % |
| Fine wool (breeding flocks) | Fleece/Fine wool | uncommon | 3 | Selective breeding | 7.8 % / 14.1 % |
| Goat hair and mohair | Fleece/Hair | uncommon | 2 | Herding | 8.6 % / 8.9 % |
| Camel hair | Fleece/Hair | rare | 3 | Herding | 2.3 % / 0.8 % |
| Alpaca wool | Fleece/Fine wool | rare | 4 | Herding | 1.2 % / 2.3 % |
| Hides and skins | Hide/Skin | common | 2 | Foraging and hunting | 87.1 % / 84.8 % |
| Arctic furs | Pelt/Cold fur | uncommon | 3 | Foraging and hunting | 15.0 % / 14.7 % |
| Beaver pelts | Pelt/Water fur | uncommon | 3 | Foraging and hunting | 12.9 % / 23.5 % |
| Fox and wolf pelts | Pelt/Cold fur | common | 2 | Foraging and hunting | 77.4 % / 84.0 % |
| Sable and marten | Pelt/Fine fur | uncommon | 4 | Foraging and hunting | 14.0 % / 12.4 % |
| Ermine and mink | Pelt/Fine fur | rare | 5 | Foraging and hunting | 1.8 % / 2.6 % |
| Bear and great-cat pelts | Pelt/Great fur | uncommon | 3 | Foraging and hunting | 13.5 % / 8.8 % |
| Feathers and quills | Wild/Feather | common | 1 | Foraging and hunting | 79.8 % / 79.1 % |
| Eiderdown | Wild/Down | rare | 4 | Foraging and hunting | 3.3 % / 3.9 % |
| Tallow and fat | Carcass/Fat | common | 1 | Foraging and hunting | 89.4 % / 86.4 % |
| Bone, horn and sinew | Carcass/Bone | common | 1 | Foraging and hunting | 82.0 % / 80.9 % |
| Ivory and horn | Hide/Tusk and horn | rare | 4 | Foraging and hunting | 3.6 % / 3.3 % |
| Game and wild meat | Wild/Game | common | 1 | Foraging and hunting | 81.9 % / 80.9 % |
| Honey | Insect/Bees | common | 2 | Foraging and hunting | 43.4 % / 47.5 % |
| Beeswax | Insect/Beeswax | common | 2 | Beekeeping | 43.4 % / 47.5 % |

### Creatures

| Good | Group | Rarity | Value | Needs | Land share (main / second) |
|---|---|---|---|---|---|
| Honey | Insect/Bees | common | 2 | Foraging and hunting | 43.4 % / 47.5 % |
| Beeswax | Insect/Beeswax | common | 2 | Beekeeping | 43.4 % / 47.5 % |
| Silk | Insect/Silkworm | rare | 4 | Silk-rearing | 3.0 % / 4.4 % |
| Cochineal | Insect/Dye insect | rare | 4 | Dyeing | 3.5 % / 1.1 % |
| Kermes | Insect/Dye insect | rare | 4 | Dyeing | 2.8 % / 6.1 % |
| Lac (shellac and red resin) | Insect/Resin insect | uncommon | 3 | Dyeing | 12.4 % / 9.8 % |
| Leeches | Worm/Leech | rare | 2 | Herbalism and physic | 2.9 % / 1.4 % |
| Mushrooms | Fungus/Mushroom | common | 1 | Foraging and hunting | 23.0 % / 29.6 % |
| Truffles | Fungus/Truffle | rare | 4 | Foraging and hunting | 2.1 % / 2.1 % |
| Oysters and shellfish | Mollusc/Shellfish | uncommon | 2 | Foraging and hunting | 9.1 % / 10.3 % |
| Cowries and shell money | Mollusc/Shell money | rare | 2 | Foraging and hunting | 3.7 % / 2.9 % |
| Pearls | Mollusc/Pearl | precious | 5 | Diving | 0.6 % / 0.4 % |
| Purple dye (murex) | Mollusc/Sea dye | precious | 5 | Dyeing | 0.5 % / 0.8 % |
| Coral and sponge | Reef/Coral and sponge | rare | 4 | Diving | 3.6 % / 2.8 % |

### Natural Resources

| Good | Group | Rarity | Value | Needs | Land share (main / second) |
|---|---|---|---|---|---|
| Timber | Wood/Softwood | common | 1 | Foraging and hunting | 35.6 % / 42.9 % |
| Hardwood (oak, ash, teak) | Wood/Hardwood | uncommon | 2 | Foraging and hunting | 7.4 % / 8.2 % |
| Ebony, sandalwood and cedar | Wood/Fine wood | rare | 4 | Foraging and hunting | 3.1 % / 1.8 % |
| Bamboo and cane | Wood/Cane | uncommon | 1 | Foraging and hunting | 10.0 % / 6.9 % |
| Cork | Wood/Bark | rare | 2 | Foraging and hunting | 1.6 % / 2.2 % |
| Oak bark and tannin | Wood/Bark | uncommon | 2 | Foraging and hunting | 15.0 % / 19.5 % |
| Pitch, tar and resin | Gum/Naval stores | common | 2 | Foraging and hunting | 29.1 % / 32.0 % |
| Frankincense and myrrh | Gum/Incense | rare | 5 | Tapping trees | 1.9 % / 0.5 % |
| Amber | Gum/Amber | rare | 4 | Foraging and hunting | 1.1 % / 1.2 % |
| Rubber and gutta | Gum/Latex | rare | 3 | Tapping trees | 2.3 % / 1.2 % |
| Reed and thatch | Fibre/Reed | common | 1 | Foraging and hunting | 47.2 % / 64.9 % |
| Papyrus | Fibre/Papyrus | rare | 3 | Foraging and hunting | 3.3 % / 2.7 % |
| Firewood and charcoal wood | Fuel/Firewood | common | 1 | Foraging and hunting | 89.7 % / 87.5 % |
| Peat | Fuel/Peat | uncommon | 1 | Foraging and hunting | 13.4 % / 12.7 % |
| Guano and bone-meal | Fertiliser/Guano | rare | 2 | Foraging and hunting | 2.2 % / 2.2 % |
| Wild fruit, berries and nuts | Forage/Wild fruit | common | 1 | Foraging and hunting | 55.3 % / 57.7 % |
| Hot springs and healing waters | Water/Hot spring | uncommon | 2 | Foraging and hunting | 9.5 % / 10.1 % |

### Sea

| Good | Group | Rarity | Value | Needs | Land share (main / second) |
|---|---|---|---|---|---|
| Fish | Fishery/Fish | common | 1 | Foraging and hunting | 65.6 % / 84.8 % |
| Whale oil and bone | Fishery/Great beast | uncommon | 3 | Whaling | 5.2 % / 6.0 % |
| Seal and walrus | Fishery/Seal | uncommon | 2 | Foraging and hunting | 4.3 % / 5.4 % |
| Sea salt | Salt/Evaporated salt | uncommon | 2 | Salt-making | 4.5 % / 4.8 % |
| Kelp and seaweed (ash, food) | Weed/Kelp | uncommon | 1 | Foraging and hunting | 5.6 % / 6.5 % |

### Minerals

| Good | Group | Rarity | Value | Needs | Land share (main / second) |
|---|---|---|---|---|---|
| Building stone | Stone/Building stone | common | 1 | Foraging and hunting | 68.7 % / 69.0 % |
| Clay (brick, pottery) | Stone/Clay | common | 1 | Pottery and brick | 30.8 % / 30.5 % |
| Lime and mortar | Stone/Limestone | common | 1 | Lime-burning | 17.5 % / 16.5 % |
| Marble and fine stone | Stone/Fine stone | rare | 3 | Quarrying | 1.1 % / 1.5 % |
| Obsidian and flint | Stone/Toolstone | uncommon | 1 | Foraging and hunting | 5.9 % / 6.5 % |
| Jade and lapis | Gem/Hardstone | rare | 4 | Quarrying | 2.9 % / 2.8 % |
| Rock salt | Salt/Rock salt | uncommon | 2 | Delving (deep mining) | 4.1 % / 4.3 % |
| Sulphur and alum | Chemical/Volcanic | rare | 3 | Delving (deep mining) | 4.0 % / 2.0 % |
| Iron | Metal/Iron | common | 2 | Iron-working | 20.2 % / 18.1 % |
| Copper | Metal/Copper | uncommon | 3 | Smelting | 6.0 % / 6.2 % |
| Tin | Metal/Tin | precious | 4 | Smelting | 0.3 % / 0.4 % |
| Lead and zinc | Metal/Base metal | uncommon | 2 | Smelting | 6.1 % / 5.3 % |
| Silver | Metal/Precious metal | rare | 4 | Smelting | 3.1 % / 2.5 % |
| Gold | Metal/Precious metal | rare | 5 | Delving (deep mining) | 2.9 % / 3.2 % |
| Platinum and chromium | Metal/Hard metal | precious | 4 | Blast furnace | 0.8 % / 0.8 % |
| Nickel | Metal/Hard metal | precious | 3 | Blast furnace | 0.8 % / 1.3 % |
| Bauxite and aluminium | Metal/Light metal | uncommon | 2 | Electrolysis | 4.1 % / 3.0 % |
| Diamonds | Gem/Brilliant | precious | 5 | Delving (deep mining) | 0.8 % / 1.6 % |
| Ochre and earth pigments | Stone/Pigment | common | 1 | Foraging and hunting | 45.1 % / 43.6 % |
| Slate and roofing stone | Stone/Slate | uncommon | 1 | Quarrying | 5.5 % / 5.0 % |
| Rock crystal and quartz | Gem/Crystal | uncommon | 2 | Quarrying | 4.5 % / 4.7 % |
| Gemstones (ruby, emerald, sapphire) | Gem/Coloured stone | rare | 5 | Delving (deep mining) | 1.6 % / 2.6 % |
| Saltpetre | Chemical/Nitre | rare | 3 | Alchemy | 2.8 % / 2.0 % |
| Coal | Fuel/Coal | uncommon | 1 | Delving (deep mining) | 5.1 % / 4.8 % |
| Oil and gas | Fuel/Oil | rare | 2 | Deep drilling | 3.5 % / 3.1 % |

### Magical

| Good | Group | Rarity | Value | Needs | Land share (main / second) |
|---|---|---|---|---|---|
| Ley-crystal | Crystal/Ley | rare | 5 | Spellcraft | 1.2 % / n/a |
| Starstone | Crystal/Star crystal | precious | 5 | Spellcraft | 0.3 % / n/a |
| Emberglass | Crystal/Fire glass | rare | 4 | Spellcraft | 3.1 % / n/a |
| Tidestone | Crystal/Sea crystal | rare | 4 | Spellcraft | 3.6 % / n/a |
| Frostglass | Crystal/Ice crystal | rare | 4 | Spellcraft | 2.5 % / n/a |
| Runestone | Stone/Rune stone | rare | 4 | Spellcraft | 2.5 % / n/a |
| Bloodstone | Stone/Blood stone | rare | 4 | Spellcraft | 2.8 % / n/a |
| Whisperstone | Stone/Cave stone | rare | 3 | Spellcraft | 1.4 % / n/a |
| Moonsilver | Metal/Silver | precious | 5 | Arcane smithing | 1.0 % / n/a |
| Deepsteel | Metal/Iron | precious | 5 | Arcane smithing | 1.0 % / n/a |
| Orichalc | Metal/Copper | precious | 5 | Arcane smithing | 1.0 % / n/a |
| Spirit-gold | Metal/Gold | precious | 5 | Arcane smithing | 0.8 % / n/a |
| Starmetal | Metal/Sky iron | precious | 5 | Arcane smithing | 0.9 % / n/a |
| Dragonbone | Beast/Dragon | precious | 5 | High magic | 0.8 % / n/a |
| Frost-wyrm scale | Beast/Wyrm | precious | 5 | High magic | 0.9 % / n/a |
| Griffin feather and talon | Beast/Griffin | rare | 4 | High magic | 3.6 % / n/a |
| Unicorn horn | Beast/Unicorn | precious | 5 | High magic | 1.0 % / n/a |
| Phoenix ash | Beast/Phoenix | precious | 5 | High magic | 0.8 % / n/a |
| Kraken ink and leviathan bone | Beast/Sea beast | precious | 5 | High magic | 0.7 % / n/a |
| Ghost-silk | Beast/Spirit spider | rare | 5 | High magic | 1.7 % / n/a |
| Moonbloom and spell-herbs | Herb/Spell herb | rare | 4 | Spellcraft | 2.3 % / n/a |
| Dreamroot | Herb/Marsh herb | rare | 4 | Spellcraft | 1.1 % / n/a |
| Fireblossom | Herb/Fire herb | rare | 4 | Spellcraft | 3.9 % / n/a |
| Frostlotus | Herb/Cold herb | rare | 4 | Spellcraft | 3.1 % / n/a |
| Lifeleaf | Herb/Healing herb | rare | 4 | Spellcraft | 2.8 % / n/a |
| Sunpetal | Herb/Desert herb | rare | 4 | Spellcraft | 1.8 % / n/a |
| Bloodvine | Herb/Jungle herb | rare | 4 | Spellcraft | 1.1 % / n/a |
| Wyrdwood | Wood/Heartwood | rare | 4 | Spellcraft | 4.0 % / n/a |
| Moonbirch | Wood/Pale wood | rare | 3 | Spellcraft | 2.5 % / n/a |
| Wellspring water | Water/Spring | rare | 3 | Spellcraft | 2.7 % / n/a |
| Mist-dew | Water/Dew | rare | 4 | Spellcraft | 1.5 % / n/a |

## Still open (for you)

1. **Processed goods and recipes**: cloth, wine, bronze, weapons, tools; which technologies and which inputs. This is the next layer, and where Orogen-style "ages" of tools would matter.
2. **How technologies are found and spread**: the proposal is *where the goods are* (seeded by the goods a people can reach) plus the existing spreading by contact, as farming and mining already do.
3. **How skill grows** from the species' starting aptitude by practice.
4. **Wiring**: nothing in settlements, trade, realms or wars reads the tree yet. First use should be trade (which goods a route carries, with bulk and perishability) and settlement wealth.
5. **More magic abundance**: whether the scenario's abundance should also scale how many magic goods a world gets.
