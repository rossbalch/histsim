# Commodity tree (provisional)

6 December 2026, revised after the first read-through. Data and reader: `histsim/sim/commodities.py`; checks: `tests/test_commodities.py`. **Nothing in the simulation uses the tree yet**: it is the vocabulary the economy will be built on, and it can be changed freely.

## The idea

Every good has a **path** (super type / sub type / group), a **rarity**, a **value class**, **bulk** and **perishability**, and **needs**: what a patch of land must offer for the good to be had there. The needs are read from the world's own data (Orogen's climate, soil, rock, rivers, volcanoes and deposits, and the magic field), so a good is rare *because its conditions are narrow in this world*. Saffron is rare because few cells are cool, dry, high, on limestone or sandstone and poor of soil; flax is common because many cells are cool and moderately wet.

The label is what we expect. `share()` measures what a world gives (share of land cells that meet the needs), and the tests fail if a good's measured share leaves its rarity's band on the main world, or strays more than a factor of two outside it on the second world. Every good must also exist somewhere (at least 0.05 % of the land).

| Rarity | Share of land that can produce it | Goods |
|---|---|---|
| common | 15 % or more | 34 |
| uncommon | 4 to 15 % | 39 |
| rare | 1 to 4 % | 54 |
| precious | under 1 % | 19 |

**146 goods** in all. Value classes: 1 cheap and bulky (grain, timber, stone), 2 ordinary (cloth, wine, iron), 3 valuable (copper, silk, sugar), 4 luxury (spices, silver, pearls), 5 treasure (gold, diamonds, the rarest spices, most magic). Bulk (1 = a cartload of stone, 0 = a pouch of saffron) and perishability (1 = fresh fish) decide later what can be carried far.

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
6. **Technology**: a ladder of 32 technologies in 6 ages; each good needs the one that opens it.

## Technology

Six ages: 0 Foraging, 1 Farming, 2 Bronze, 3 Iron, 4 Steel, 5 Industry. A good needs **one technology** (the one that opens it; with none named it is had by foraging) and everything that technology rests on. An id match beats a path prefix; a longer prefix beats a shorter. A technology tends to be found *where the goods it opens are* (smelting among people with copper, wood and clay; riding among horses; silk-rearing among mulberry groves), which is how it will be seeded once the economy runs. Three already exist in the simulation: farming (`peoples.farming`), seafaring and delving (`mining`); irrigation matches the farming techniques (canal, flood, terrace); spellcraft is the magic system.

| Technology | Age | Rests on | Opens |
|---|---|---|---|
| Foraging and hunting | Foraging | — | Hides and leather, Furs, Ivory and horn, Game and wild meat, Honey and beeswax, Mushrooms and 24 more |
| Farming (in the sim) | Farming | — | Wheat, Barley, Rye and oats, Millet and sorghum, Maize, Potato and 5 more |
| Herding | Farming | — | Cattle (meat, milk, hides, draught), Sheep (wool and mutton), Goats, Pigs, Yak and llama, Reindeer and cold herds |
| Weaving | Farming | Farming | Flax (linen), Hemp (rope and sailcloth), Cotton, Ramie and jute |
| Pottery and brick | Farming | — | Clay (brick, pottery) |
| Quarrying | Bronze | — | Marble and fine stone, Jade and lapis, Slate and roofing stone, Rock crystal and quartz |
| Lime-burning | Bronze | Pottery and brick | Lime and mortar |
| Irrigation (in the sim) | Bronze | Farming | Paddy rice, Dates and figs |
| Orcharding and grafting | Bronze | Farming | Apples and pears, Grapes, Olives, Oranges and lemons, Bananas and mango, Coconut and 2 more |
| Pressing and oil-making | Bronze | Farming | Oilseeds (rape, sesame) |
| Brewing | Bronze | Farming | Hops and malting barley |
| Dyeing | Bronze | Weaving | Woad and weld, Madder and safflower, Cochineal, Kermes, Lac (shellac and red resin), Purple dye (murex) |
| Herbalism and physic | Bronze | Farming | Poppy and medicinal herbs, Leeches |
| Spice-growing | Bronze | Orcharding and grafting | Ginger and turmeric, Pepper, Cinnamon and cassia, Cloves and nutmeg, Saffron, Vanilla |
| Tapping trees | Bronze | — | Frankincense and myrrh, Rubber and gutta |
| Salt-making | Bronze | Pottery and brick | Sea salt |
| Riding and packing | Bronze | Herding | Horses, Donkeys and mules, Camels |
| Seafaring (in the sim) | Bronze | — | (a prerequisite) |
| Diving | Bronze | Seafaring | Pearls, Coral and sponge |
| Delving (deep mining) (in the sim) | Bronze | — | Rock salt, Sulphur and alum, Gold, Diamonds, Gemstones (ruby, emerald, sapphire), Coal |
| Smelting | Bronze | Delving (deep mining), Pottery and brick | Copper, Tin, Lead and zinc, Silver |
| Spellcraft (in the sim) | Bronze | — | Ley-crystal, Starstone, Emberglass, Tidestone, Frostglass, Runestone and 13 more |
| Plantation farming | Iron | Irrigation, Orcharding and grafting | Sugar cane, Tea, Coffee, Cacao, Indigo, Tobacco |
| Iron-working | Iron | Smelting | Iron |
| Silk-rearing | Iron | Weaving, Orcharding and grafting | Silk |
| Whaling | Iron | Seafaring | Whale oil and bone |
| Alchemy | Iron | Pottery and brick, Lime-burning | Saltpetre |
| High magic | Iron | Spellcraft | Dragonbone, Frost-wyrm scale, Griffin feather and talon, Unicorn horn, Phoenix ash, Kraken ink and leviathan bone and 1 more |
| Blast furnace | Steel | Iron-working | Platinum and chromium, Nickel |
| Arcane smithing | Steel | Spellcraft, Iron-working | Moonsilver, Deepsteel, Orichalc, Spirit-gold, Starmetal |
| Electrolysis | Industry | Blast furnace | Bauxite and aluminium |
| Deep drilling | Industry | Blast furnace | Oil and gas |

Goods by the age they first become possible: Foraging 30, Farming 22, Bronze 68, Iron 17, Steel 7, Industry 2.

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

| Good | Group | Rarity | Value | Needs | Land share (main / second) |
|---|---|---|---|---|---|
| Cattle (meat, milk, hides, draught) | Herd/Large stock | common | 2 | Herding | 25.4 % / 32.4 % |
| Sheep (wool and mutton) | Herd/Small stock | common | 2 | Herding | 44.4 % / 53.8 % |
| Goats | Herd/Small stock | common | 1 | Herding | 15.7 % / 15.4 % |
| Pigs | Herd/Small stock | common | 1 | Herding | 33.5 % / 35.9 % |
| Yak and llama | Herd/Highland stock | rare | 2 | Herding | 1.8 % / 2.6 % |
| Horses | Mount/Riding and war | uncommon | 3 | Riding and packing | 11.9 % / 12.3 % |
| Donkeys and mules | Mount/Pack beast | uncommon | 2 | Riding and packing | 14.9 % / 13.3 % |
| Camels | Mount/Desert beast | rare | 3 | Riding and packing | 2.3 % / 0.8 % |
| Reindeer and cold herds | Herd/Cold stock | uncommon | 2 | Herding | 14.2 % / 14.3 % |
| Poultry and eggs | Farmyard/Poultry | common | 1 | Farming | 61.6 % / 64.5 % |
| Hides and leather | Hide/Leather | common | 2 | Foraging and hunting | 87.1 % / 84.8 % |
| Furs | Hide/Fur | uncommon | 3 | Foraging and hunting | 15.0 % / 14.7 % |
| Ivory and horn | Hide/Tusk and horn | rare | 4 | Foraging and hunting | 3.6 % / 3.3 % |
| Game and wild meat | Wild/Game | common | 1 | Foraging and hunting | 81.9 % / 80.9 % |

### Creatures

| Good | Group | Rarity | Value | Needs | Land share (main / second) |
|---|---|---|---|---|---|
| Honey and beeswax | Insect/Bees | common | 2 | Foraging and hunting | 43.4 % / 47.5 % |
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
