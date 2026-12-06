"""Commodities: a provisional tree of the goods a world can make, and where each can be had.

Contract: docs/commodities-design.md. This is data and a reader only; nothing in the simulation uses it yet.

A commodity has a PATH (super type / sub type / group, e.g. "Crops/Spice"), a RARITY, a VALUE class, how BULKY and
how PERISHABLE it is, and NEEDS: what a land cell must offer for it to be had there. The needs are read from the
world bundle (Orogen's climate, soil, rock, rivers, deposits) and from the magic field, so a good is rare because its
conditions are narrow in this world, not because a list says so. `rarity` is what we expect; `share()` measures what a
given world gives, and the tests compare the two.

Rarity (expected share of land cells that can produce it): common 15 % or more, uncommon 4 to 15 %, rare 1 to 4 %,
precious under 1 %.
Value classes: 1 cheap and bulky (grain, timber, stone), 2 ordinary (cloth, wine, iron), 3 valuable (copper, silk,
sugar), 4 luxury (spices, silver, pearls), 5 treasure (gold, diamonds, the rarest spices).
Bulk 0 to 1: how hard to carry per unit of value (1 = a cartload of stone, 0 = a pouch of saffron).
Perishable 0 to 1: how fast it spoils (1 = fresh fish, 0 = metal).

Needs (all optional; a cell's suitability is the product of those given, each 0 to 1):
  t     (a, b, c, d)  yearly mean temperature, degrees C: 0 below a, rising to 1 at b, 1 to c, falling to 0 at d
  tmin  (a, b)        coldest month's mean temperature: 0 below a, 1 above b (frost-free crops: a = 5, b = 12)
  rain  (a, b, c, d)  yearly rain, mm, the same shape
  soil  (a, b)        soil quality, 0 to 1, as a ramp
  elev  (a, b, c, d)  metres, the same shape as t
  rock  [names]       one of these rocks (names from the bundle's rock legend)
  ore   (name, level) a deposit of this resource of at least this strength (the grades are poor 0.15, moderate
                      0.4, rich 0.7); the factor ramps from half the level up to it
  water (a, b)        the sea, a river of that flow (m3/s as a ramp) or a lake
  coast 1             next to the sea            river (a, b)  river flow, m3/s, as a ramp
  flood (a, b)        flooded plain, as a ramp   wet (a, b)    wetland share      pasture (a, b)  pasture share
  volcano (a, b)      volcanic activity          magic (a, b)  the magic field, 0 to 1 (0 where magic is off)

Super types: Crops, Animals, Creatures (insects, molluscs, reefs, fungi and worms: living things nobody thinks of as
animals), Natural Resources (wood, gum, fibre, fuel, forage, water: not mineral, not crop, not creature), Sea,
Minerals and Magical.

Three more layers sit on the tree:
  TECHS     a ladder of knowledge (each with an age, prerequisites and the goods it opens). A good needs the one
            technology that opens it (tech_of); with none named it is had by foraging. The sim already has some of
            them (farming, seafaring, delving), noted in each tech's `hook`.
  aptitude  how well a species takes to a good: its traits (farming, delving, magic_affinity) by the good's kind,
            times the species' own `knacks` (scenario: path prefix -> multiplier). Where a species lives decides
            what it can make; aptitude decides what it becomes good at. specialties() joins the two.
  quality   how well a cell's conditions suit a good, 0 to 1 (an ore's richness for metals), in four grades; the
            same good is dearer from a fine place.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

RARITIES = ("common", "uncommon", "rare", "precious")
SHARE_BOUNDS = {"common": (0.15, 1.01), "uncommon": (0.04, 0.15), "rare": (0.01, 0.04), "precious": (0.0, 0.01)}


@dataclass(frozen=True)
class Commodity:
    id: str
    name: str
    path: str
    rarity: str
    value: int
    bulk: float
    perishable: float
    needs: dict = field(default_factory=dict)
    note: str = ""

    @property
    def super(self) -> str:
        return self.path.split("/")[0]

    @property
    def sub(self) -> str:
        parts = self.path.split("/")
        return parts[1] if len(parts) > 1 else ""


def _c(id, name, path, rarity, value, bulk, perishable, needs=None, note=""):
    return Commodity(id, name, path, rarity, value, bulk, perishable, needs or {}, note)


# Shapes repeated below
WARM = (8, 14, 30, 36)           # a crop of warm country
COOL = (2, 6, 20, 26)            # a crop of cool country
FROSTFREE = (6, 12)

TREE: list[Commodity] = [
    # ─────────────────────────────── CROPS ───────────────────────────────
    # Food: grains
    _c("wheat", "Wheat", "Crops/Food/Cool grain", "common", 1, 0.6, 0.1, {"t": (3, 7, 18, 24), "rain": (350, 600, 1400, 2200), "soil": (0.2, 0.5)}),
    _c("barley", "Barley", "Crops/Food/Cool grain", "common", 1, 0.6, 0.1, {"t": (1, 5, 19, 25), "rain": (250, 450, 1300, 2000), "soil": (0.1, 0.35)}),
    _c("rye", "Rye and oats", "Crops/Food/Cool grain", "common", 1, 0.6, 0.1, {"t": (-2, 2, 14, 20), "rain": (300, 500, 1300, 2000), "soil": (0.05, 0.25)}),
    _c("millet", "Millet and sorghum", "Crops/Food/Warm grain", "common", 1, 0.6, 0.1, {"t": (14, 18, 30, 36), "rain": (250, 450, 1500, 2500), "soil": (0.05, 0.25)}),
    _c("maize", "Maize", "Crops/Food/Warm grain", "common", 1, 0.6, 0.1, {"t": (13, 17, 28, 34), "tmin": FROSTFREE, "rain": (400, 650, 2000, 3000), "soil": (0.25, 0.55)}),
    _c("rice", "Paddy rice", "Crops/Food/Paddy grain", "uncommon", 2, 0.6, 0.1, {"t": (14, 18, 30, 36), "rain": (800, 1200, 4000, 7000), "flood": (0.1, 0.3)}, "needs standing water: floods, wet plains, canals"),
    # Food: roots and tubers
    _c("potato", "Potato", "Crops/Food/Root and tuber", "common", 1, 0.8, 0.3, {"t": (2, 6, 18, 24), "rain": (350, 600, 1800, 2800), "soil": (0.2, 0.5), "elev": (-100, 0, 3800, 4600)}),
    _c("cassava", "Cassava and yam", "Crops/Food/Root and tuber", "uncommon", 1, 0.8, 0.3, {"t": (20, 24, 32, 38), "tmin": (7, 13), "rain": (900, 1400, 3500, 6000)}),
    # Food: pulses, vegetables
    _c("pulses", "Beans, peas and lentils", "Crops/Food/Pulse", "common", 1, 0.5, 0.1, {"t": (5, 9, 28, 34), "rain": (350, 600, 1800, 3000), "soil": (0.15, 0.4)}),
    _c("veg", "Cabbage, onion and roots", "Crops/Food/Vegetable", "common", 1, 0.7, 0.5, {"t": (2, 6, 24, 30), "rain": (350, 600, 2000, 3500), "soil": (0.3, 0.6)}),
    # Food: fruit and nuts
    _c("apple", "Apples and pears", "Crops/Food/Fruit", "common", 1, 0.5, 0.5, {"t": (3, 7, 18, 24), "rain": (450, 700, 1800, 2800), "soil": (0.25, 0.55)}),
    _c("grape", "Grapes", "Crops/Food/Fruit", "uncommon", 2, 0.5, 0.5, {"t": (8, 11, 19, 24), "rain": (300, 500, 1000, 1700), "soil": (0.1, 0.35), "slope": (0.0, 0.01)}, "wine, raisins; the best on poor, drained slopes"),
    _c("olive", "Olives", "Crops/Food/Fruit", "uncommon", 2, 0.5, 0.2, {"t": (13, 15, 21, 25), "tmin": (3, 7), "rain": (300, 450, 900, 1400), "soil": (0.1, 0.3)}, "oil; mild wet winters, dry summers"),
    _c("orange", "Oranges and lemons", "Crops/Food/Fruit", "uncommon", 3, 0.4, 0.5, {"t": (15, 18, 25, 30), "tmin": (4, 9), "rain": (600, 900, 1800, 2800), "soil": (0.3, 0.6)}),
    _c("date", "Dates and figs", "Crops/Food/Fruit", "uncommon", 2, 0.3, 0.2, {"t": (17, 21, 30, 38), "rain": (0, 20, 500, 900), "river": (5, 30)}, "oases and wadis in hot desert"),
    _c("banana", "Bananas and mango", "Crops/Food/Fruit", "uncommon", 2, 0.5, 0.7, {"t": (20, 23, 30, 34), "tmin": (13, 18), "rain": (1200, 1800, 4000, 6500)}),
    _c("coconut", "Coconut", "Crops/Food/Fruit", "rare", 2, 0.5, 0.2, {"t": (22, 25, 30, 34), "tmin": (16, 20), "rain": (900, 1300, 3500, 5500), "coast": 1}),
    _c("nuts", "Chestnut, almond and walnut", "Crops/Food/Nut", "uncommon", 2, 0.4, 0.1, {"t": (6, 9, 19, 25), "rain": (450, 700, 1700, 2600), "soil": (0.25, 0.5)}),
    # Spices and seasonings
    _c("herbs", "Garlic, mustard and herbs", "Crops/Spice/Common seasoning", "common", 1, 0.3, 0.3, {"t": (3, 7, 24, 30), "rain": (300, 500, 1800, 3000), "soil": (0.15, 0.4)}),
    _c("ginger", "Ginger and turmeric", "Crops/Spice/Warm spice", "uncommon", 3, 0.2, 0.2, {"t": (18, 21, 30, 35), "tmin": FROSTFREE, "rain": (1000, 1500, 4000, 6000), "soil": (0.3, 0.6)}),
    _c("pepper", "Pepper", "Crops/Spice/Warm spice", "rare", 4, 0.1, 0.0, {"t": (21, 24, 30, 34), "tmin": (14, 19), "rain": (1600, 2200, 4500, 7000), "soil": (0.3, 0.6), "elev": (-50, 0, 1000, 1600)}),
    _c("cinnamon", "Cinnamon and cassia", "Crops/Spice/Warm spice", "rare", 4, 0.1, 0.0, {"t": (23, 25, 29, 33), "tmin": (17, 21), "rain": (2000, 2600, 4500, 7000), "coast": 1}, "wet hot coasts"),
    _c("clove", "Cloves and nutmeg", "Crops/Spice/Island spice", "precious", 5, 0.05, 0.0, {"t": (24, 26, 29, 32), "tmin": (19, 22), "rain": (2200, 2800, 4500, 7000), "volcano": (0.05, 0.2), "coast": 1}, "tiny wet volcanic coast islands"),
    _c("saffron", "Saffron", "Crops/Spice/Fine spice", "rare", 5, 0.02, 0.0, {"t": (9, 12, 17, 22), "rain": (200, 350, 700, 1000), "rock": ["Limestone", "Sandstone"], "soil": (0.1, 0.3), "elev": (200, 500, 1800, 2600)}, "dry upland on limestone or sandstone; by hand, a flower at a time"),
    _c("vanilla", "Vanilla", "Crops/Spice/Fine spice", "precious", 5, 0.02, 0.0, {"t": (22, 25, 29, 33), "tmin": (17, 20), "rain": (1800, 2400, 4000, 6000), "volcano": (0.03, 0.15)}),
    # Sweeteners and drinks
    _c("sugar", "Sugar cane", "Crops/Sweetener/Sugar cane", "uncommon", 3, 0.6, 0.1, {"t": (19, 22, 30, 35), "tmin": (9, 15), "rain": (1000, 1500, 4000, 6500), "flood": (0.05, 0.3)}),
    _c("tea", "Tea", "Crops/Drink/Leaf", "rare", 4, 0.1, 0.0, {"t": (12, 15, 24, 29), "rain": (1000, 1500, 3500, 5500), "slope": (0.005, 0.02), "elev": (200, 500, 2300, 3200)}, "wet, cool, high, sloping"),
    _c("coffee", "Coffee", "Crops/Drink/Bean", "rare", 4, 0.2, 0.0, {"t": (16, 18, 26, 30), "tmin": (6, 10), "rain": (1100, 1500, 3200, 4800), "elev": (300, 700, 2200, 3000)}),
    _c("cacao", "Cacao", "Crops/Drink/Bean", "rare", 4, 0.2, 0.0, {"t": (21, 24, 29, 33), "tmin": (16, 20), "rain": (1800, 2300, 4000, 6000), "elev": (-50, 0, 600, 1100)}),
    _c("hops", "Hops and malting barley", "Crops/Drink/Brewing", "uncommon", 2, 0.4, 0.2, {"t": (5, 8, 16, 21), "rain": (500, 700, 1300, 2000), "soil": (0.3, 0.6)}),
    # Textile and fibre crops
    _c("flax", "Flax (linen)", "Crops/Textile/Bast fibre", "common", 2, 0.3, 0.0, {"t": (2, 6, 19, 25), "rain": (450, 650, 1700, 2600), "soil": (0.2, 0.5)}),
    _c("hemp", "Hemp (rope and sailcloth)", "Crops/Textile/Bast fibre", "common", 2, 0.4, 0.0, {"t": (5, 9, 25, 30), "rain": (400, 650, 1800, 2800), "soil": (0.3, 0.6)}),
    _c("cotton", "Cotton", "Crops/Textile/Seed fibre", "uncommon", 3, 0.3, 0.0, {"t": (17, 21, 30, 35), "tmin": (8, 13), "rain": (500, 800, 1500, 2500), "soil": (0.3, 0.6)}),
    _c("ramie", "Ramie and jute", "Crops/Textile/Bast fibre", "uncommon", 2, 0.4, 0.0, {"t": (16, 20, 30, 35), "rain": (1100, 1600, 3500, 6000), "flood": (0.05, 0.3)}),
    _c("mulberry", "Mulberry (for silk)", "Crops/Textile/Silk leaf", "uncommon", 2, 0.3, 0.5, {"t": (8, 12, 24, 30), "rain": (600, 900, 2000, 3200), "soil": (0.25, 0.55)}, "feeds silkworms; see Animals/Silk"),
    # Dye and oil crops
    _c("woad", "Woad and weld", "Crops/Dye/Plant dye", "common", 2, 0.2, 0.0, {"t": (4, 8, 20, 26), "rain": (400, 600, 1600, 2500), "soil": (0.25, 0.5)}),
    _c("madder", "Madder and safflower", "Crops/Dye/Plant dye", "uncommon", 3, 0.2, 0.0, {"t": (11, 15, 24, 29), "rain": (350, 550, 1100, 1800), "soil": (0.35, 0.6)}),
    _c("indigo", "Indigo", "Crops/Dye/Plant dye", "rare", 4, 0.1, 0.0, {"t": (21, 24, 30, 35), "tmin": (12, 16), "rain": (1100, 1600, 3000, 5000), "soil": (0.3, 0.6)}),
    _c("oilseed", "Oilseeds (rape, sesame)", "Crops/Oil/Seed oil", "common", 2, 0.5, 0.1, {"t": (4, 8, 26, 32), "rain": (350, 600, 1700, 2800), "soil": (0.25, 0.5)}),
    _c("poppy", "Poppy and medicinal herbs", "Crops/Medicine/Narcotic", "rare", 4, 0.1, 0.0, {"t": (8, 12, 24, 30), "rain": (250, 400, 800, 1200), "elev": (600, 1000, 2200, 3200)}),
    _c("tobacco", "Tobacco", "Crops/Medicine/Narcotic", "uncommon", 3, 0.2, 0.0, {"t": (13, 17, 27, 33), "rain": (500, 800, 1700, 2800), "soil": (0.3, 0.6)}),

    # ───────────────────────── ANIMALS AND THEIR PRODUCTS ─────────────────────────
    _c("cattle", "Cattle (meat, milk, hides, draught)", "Animals/Herd/Large stock", "common", 2, 0.6, 0.4, {"t": (-2, 4, 26, 32), "rain": (350, 600, 2500, 4000), "pasture": (0.2, 0.5)}),
    _c("sheep", "Sheep (wool and mutton)", "Animals/Herd/Small stock", "common", 2, 0.5, 0.3, {"t": (-4, 2, 22, 28), "rain": (200, 400, 1800, 2800), "pasture": (0.15, 0.45)}),
    _c("goat", "Goats", "Animals/Herd/Small stock", "common", 1, 0.5, 0.3, {"t": (-4, 2, 30, 36), "rain": (80, 200, 1800, 3000), "slope": (0.0, 0.02)}),
    _c("pig", "Pigs", "Animals/Herd/Small stock", "common", 1, 0.5, 0.4, {"t": (3, 7, 28, 34), "rain": (500, 800, 3000, 5000), "soil": (0.2, 0.5)}),
    _c("yak", "Yak and llama", "Animals/Herd/Highland stock", "rare", 2, 0.5, 0.3, {"t": (-10, -4, 12, 18), "elev": (1800, 2800, 5000, 6500), "rain": (100, 250, 1200, 2000)}, "thin air; wool, milk and a beast of burden for the high passes"),
    _c("horse", "Horses", "Animals/Mount/Riding and war", "uncommon", 3, 0.2, 0.2, {"t": (-6, 0, 20, 26), "rain": (200, 350, 900, 1400), "pasture": (0.35, 0.7), "slope": (0.0, 0.006)}, "grass plains and steppe"),
    _c("donkey", "Donkeys and mules", "Animals/Mount/Pack beast", "uncommon", 2, 0.3, 0.2, {"t": (6, 12, 30, 38), "rain": (80, 200, 900, 1500), "slope": (0.0, 0.012)}, "the carrier of dry and hilly country"),
    _c("camel", "Camels", "Animals/Mount/Desert beast", "rare", 3, 0.2, 0.2, {"t": (19, 23, 36, 42), "rain": (0, 5, 150, 300)}, "hot and dry country"),
    _c("reindeer", "Reindeer and cold herds", "Animals/Herd/Cold stock", "uncommon", 2, 0.5, 0.3, {"t": (-20, -14, 0, 5), "rain": (150, 250, 900, 1500)}),
    _c("poultry", "Poultry and eggs", "Animals/Farmyard/Poultry", "common", 1, 0.3, 0.6, {"t": (-2, 4, 30, 36), "rain": (300, 500, 3000, 5000), "soil": (0.1, 0.3)}),
    _c("hides", "Hides and leather", "Animals/Hide/Leather", "common", 2, 0.6, 0.3, {"t": (-6, 0, 28, 34), "pasture": (0.15, 0.4)}),
    _c("fur", "Furs", "Animals/Hide/Fur", "uncommon", 3, 0.2, 0.1, {"t": (-22, -14, 0, 5), "rain": (200, 350, 1500, 2500)}),
    _c("ivory", "Ivory and horn", "Animals/Hide/Tusk and horn", "rare", 4, 0.2, 0.0, {"t": (21, 24, 32, 38), "rain": (700, 1100, 2000, 3500), "pasture": (0.35, 0.65)}, "great beasts of warm savanna and forest"),
    _c("game", "Game and wild meat", "Animals/Wild/Game", "common", 1, 0.5, 0.7, {"t": (-14, -4, 28, 34), "rain": (200, 400, 4000, 6500)}),

    # ───────────────── CREATURES: living things nobody thinks of as animals ─────────────────
    _c("honey", "Honey and beeswax", "Creatures/Insect/Bees", "common", 2, 0.2, 0.0, {"t": (3, 8, 28, 34), "rain": (400, 650, 2200, 3500), "soil": (0.15, 0.4)}, "wax lights the halls; honey was the first sweetener"),
    _c("silk", "Silk", "Creatures/Insect/Silkworm", "rare", 4, 0.05, 0.0, {"t": (11, 14, 23, 28), "rain": (800, 1100, 2000, 3200), "soil": (0.3, 0.6)}, "needs mulberry and a people who learned to rear silkworms"),
    _c("cochineal", "Cochineal", "Creatures/Insect/Dye insect", "rare", 4, 0.05, 0.0, {"t": (21, 25, 26, 29), "rain": (100, 150, 300, 450)}, "a scale insect of dry scrub; the crimson dye"),
    _c("kermes", "Kermes", "Creatures/Insect/Dye insect", "rare", 4, 0.05, 0.0, {"t": (11, 15, 20, 24), "rain": (350, 550, 800, 1200), "rock": ["Limestone", "Sandstone"]}, "a scale insect of oak scrub on dry hills"),
    _c("lac", "Lac (shellac and red resin)", "Creatures/Insect/Resin insect", "uncommon", 3, 0.1, 0.0, {"t": (21, 24, 29, 33), "rain": (1000, 1500, 3000, 4500)}),
    _c("leech", "Leeches", "Creatures/Worm/Leech", "rare", 2, 0.05, 0.7, {"wet": (0.0, 0.02), "t": (6, 10, 30, 36)}, "the physician's creature of marsh and fen"),
    _c("mushroom", "Mushrooms", "Creatures/Fungus/Mushroom", "common", 1, 0.4, 0.8, {"t": (2, 6, 22, 28), "rain": (500, 800, 3500, 6000)}),
    _c("truffle", "Truffles", "Creatures/Fungus/Truffle", "rare", 4, 0.05, 0.6, {"t": (8, 11, 18, 24), "rain": (600, 800, 1200, 1800), "rock": ["Limestone", "Shale & mudstone"], "soil": (0.2, 0.5)}, "under old oak and beech on limestone"),
    _c("shellfish", "Oysters and shellfish", "Creatures/Mollusc/Shellfish", "uncommon", 2, 0.5, 0.9, {"coast": 1, "t": (2, 6, 24, 30)}),
    _c("cowrie", "Cowries and shell money", "Creatures/Mollusc/Shell money", "rare", 2, 0.05, 0.0, {"coast": 1, "t": (22, 25, 31, 35), "tmin": (16, 20)}, "small, even, uncounterfeitable: the first coin"),
    _c("pearl", "Pearls", "Creatures/Mollusc/Pearl", "precious", 5, 0.02, 0.0, {"coast": 1, "t": (26, 28, 31, 34), "tmin": (25, 28)}),
    _c("murex", "Purple dye (murex)", "Creatures/Mollusc/Sea dye", "precious", 5, 0.05, 0.0, {"coast": 1, "t": (15, 18, 24, 28), "rock": ["Limestone"]}),
    _c("coral", "Coral and sponge", "Creatures/Reef/Coral and sponge", "rare", 4, 0.1, 0.0, {"coast": 1, "t": (22, 25, 30, 34), "tmin": (17, 21)}),

    # ───────────────── NATURAL RESOURCES: not mineral, not crop, not creature ─────────────────
    # Wood
    _c("timber", "Timber", "Natural Resources/Wood/Softwood", "common", 1, 1.0, 0.0, {"t": (-6, 0, 22, 28), "rain": (400, 700, 5000, 8000), "ore": ("Wood", 0.2)}),
    _c("hardwood", "Hardwood (oak, ash, teak)", "Natural Resources/Wood/Hardwood", "uncommon", 2, 1.0, 0.0, {"t": (8, 12, 26, 32), "rain": (900, 1300, 5000, 8000), "ore": ("Wood", 0.7), "soil": (0.3, 0.6)}),
    _c("fine_wood", "Ebony, sandalwood and cedar", "Natural Resources/Wood/Fine wood", "rare", 4, 0.3, 0.0, {"t": (20, 23, 29, 34), "rain": (1800, 2400, 4500, 7000), "ore": ("Wood", 0.7), "elev": (-50, 0, 700, 1200)}),
    _c("bamboo", "Bamboo and cane", "Natural Resources/Wood/Cane", "uncommon", 1, 0.8, 0.0, {"t": (14, 18, 30, 35), "rain": (1200, 1800, 4500, 7000)}),
    _c("cork", "Cork", "Natural Resources/Wood/Bark", "rare", 2, 0.3, 0.0, {"t": (11, 14, 20, 25), "rain": (500, 650, 1100, 1700), "rock": ["Granite", "Gneiss", "Shield granite-gneiss", "Slate & schist"]}),
    _c("tanbark", "Oak bark and tannin", "Natural Resources/Wood/Bark", "uncommon", 2, 0.6, 0.0, {"t": (5, 9, 22, 28), "rain": (600, 900, 2500, 4000), "ore": ("Wood", 0.5)}, "what turns hide to leather"),
    # Gum and resin
    _c("resin", "Pitch, tar and resin", "Natural Resources/Gum/Naval stores", "common", 2, 0.5, 0.0, {"t": (-4, 2, 18, 24), "rain": (400, 650, 2000, 3500), "ore": ("Wood", 0.3)}),
    _c("incense", "Frankincense and myrrh", "Natural Resources/Gum/Incense", "rare", 5, 0.05, 0.0, {"t": (20, 24, 32, 38), "rain": (30, 100, 350, 600), "elev": (0, 100, 1600, 2400), "rock": ["Limestone"]}, "dry highland scrub"),
    _c("amber", "Amber", "Natural Resources/Gum/Amber", "rare", 4, 0.1, 0.0, {"t": (-6, 0, 16, 22), "coast": 1, "rock": ["Young sediment"], "rain": (200, 400, 1800, 2800)}, "washed up on cold sandy shores"),
    _c("latex", "Rubber and gutta", "Natural Resources/Gum/Latex", "rare", 3, 0.4, 0.2, {"t": (22, 25, 30, 34), "tmin": (15, 19), "rain": (2000, 2600, 5000, 8000)}, "wet tropical trees; waterproofing and balls for games"),
    # Fibre
    _c("reed", "Reed and thatch", "Natural Resources/Fibre/Reed", "common", 1, 0.8, 0.0, {"water": (6, 40), "t": (0, 5, 28, 34)}, "roofs, mats and baskets from wet ground"),
    _c("papyrus", "Papyrus", "Natural Resources/Fibre/Papyrus", "rare", 3, 0.2, 0.0, {"t": (18, 22, 32, 38), "flood": (0.3, 0.6), "river": (15, 60)}, "marsh reed of warm river floods; the first paper"),
    # Fuel and fertiliser
    _c("firewood", "Firewood and charcoal wood", "Natural Resources/Fuel/Firewood", "common", 1, 1.0, 0.0, {"ore": ("Wood", 0.1), "t": (-8, -2, 34, 40)}),
    _c("peat", "Peat", "Natural Resources/Fuel/Peat", "uncommon", 1, 0.9, 0.0, {"t": (-6, 0, 12, 18), "ore": ("Peat", 0.2)}),
    _c("guano", "Guano and bone-meal", "Natural Resources/Fertiliser/Guano", "rare", 2, 0.5, 0.0, {"coast": 1, "rain": (0, 30, 400, 800), "t": (8, 12, 30, 36)}, "bird colonies on dry coasts; the richest dung"),
    # Forage and water
    _c("forage", "Wild fruit, berries and nuts", "Natural Resources/Forage/Wild fruit", "common", 1, 0.5, 0.7, {"t": (0, 5, 26, 32), "rain": (350, 600, 3500, 6000)}, "what a foraging band lives on"),
    _c("hotspring", "Hot springs and healing waters", "Natural Resources/Water/Hot spring", "uncommon", 2, 1.0, 0.0, {"volcano": (0.04, 0.2)}, "a bathing place, and a shrine"),

    # ─────────────────────────────── SEA ───────────────────────────────
    _c("fish", "Fish", "Sea/Fishery/Fish", "common", 1, 0.6, 1.0, {"water": (3, 30)}),
    _c("whale", "Whale oil and bone", "Sea/Fishery/Great beast", "uncommon", 3, 0.7, 0.2, {"coast": 1, "t": (-12, -4, 12, 18)}),
    _c("seal", "Seal and walrus", "Sea/Fishery/Seal", "uncommon", 2, 0.5, 0.4, {"coast": 1, "t": (-20, -6, 8, 14)}, "hide, oil and ivory of the cold shores"),
    _c("seasalt", "Sea salt", "Sea/Salt/Evaporated salt", "uncommon", 2, 0.7, 0.0, {"coast": 1, "t": (10, 13, 36, 42), "rain": (0, 60, 900, 1400)}, "salt pans on dry warm coasts"),
    _c("kelp", "Kelp and seaweed (ash, food)", "Sea/Weed/Kelp", "uncommon", 1, 0.8, 0.5, {"coast": 1, "t": (-4, 2, 16, 22)}),

    # ─────────────────────────────── MINERALS ───────────────────────────────
    # Stone and earth
    _c("stone", "Building stone", "Minerals/Stone/Building stone", "common", 1, 1.0, 0.0, {"rock": ["Sandstone", "Limestone", "Granite", "Gneiss", "Shield granite-gneiss", "Basalt", "Andesite & rhyolite", "Slate & schist", "Greenstone"], "elev": (-100, 0, 4500, 6000)}),
    _c("clay", "Clay (brick, pottery)", "Minerals/Stone/Clay", "common", 1, 0.9, 0.0, {"rock": ["Young sediment", "Shale & mudstone"]}),
    _c("lime", "Lime and mortar", "Minerals/Stone/Limestone", "common", 1, 0.9, 0.0, {"rock": ["Limestone"]}),
    _c("marble", "Marble and fine stone", "Minerals/Stone/Fine stone", "rare", 3, 1.0, 0.0, {"rock": ["Limestone", "Slate & schist"], "elev": (300, 700, 3000, 4500), "slope": (0.005, 0.03)}, "metamorphosed limestone in old mountain belts"),
    _c("obsidian", "Obsidian and flint", "Minerals/Stone/Toolstone", "uncommon", 1, 0.5, 0.0, {"rock": ["Andesite & rhyolite", "Basalt"]}),
    _c("jade", "Jade and lapis", "Minerals/Gem/Hardstone", "rare", 4, 0.05, 0.0, {"rock": ["Ophiolite & mélange", "Greenstone", "Slate & schist"], "elev": (500, 1000, 3500, 5000)}, "in the rocks of closed oceans"),
    # Salt and chemicals
    _c("rocksalt", "Rock salt", "Minerals/Salt/Rock salt", "uncommon", 2, 0.8, 0.0, {"ore": ("Salt", 0.15), "rock": ["Salt & gypsum", "Young sediment", "Shale & mudstone", "Limestone"]}),
    _c("sulphur", "Sulphur and alum", "Minerals/Chemical/Volcanic", "rare", 3, 0.5, 0.0, {"volcano": (0.4, 0.8)}),
    # Metals
    _c("iron", "Iron", "Minerals/Metal/Iron", "common", 2, 0.9, 0.0, {"ore": ("Iron", 0.4)}),
    _c("copper", "Copper", "Minerals/Metal/Copper", "uncommon", 3, 0.8, 0.0, {"ore": ("Copper", 0.2)}),
    _c("tin", "Tin", "Minerals/Metal/Tin", "precious", 4, 0.6, 0.0, {"ore": ("Tin", 0.1)}, "scarce and far inland, so bronze is a trade"),
    _c("lead", "Lead and zinc", "Minerals/Metal/Base metal", "uncommon", 2, 0.9, 0.0, {"ore": ("Lead and zinc", 0.2)}),
    _c("silver", "Silver", "Minerals/Metal/Precious metal", "rare", 4, 0.3, 0.0, {"ore": ("Silver", 0.2)}),
    _c("gold", "Gold", "Minerals/Metal/Precious metal", "rare", 5, 0.1, 0.0, {"ore": ("Gold", 0.3)}),
    _c("pgm", "Platinum and chromium", "Minerals/Metal/Hard metal", "precious", 4, 0.5, 0.0, {"ore": ("Platinum and chromium", 0.1)}),
    _c("nickel", "Nickel", "Minerals/Metal/Hard metal", "precious", 3, 0.7, 0.0, {"ore": ("Nickel", 0.15)}),
    _c("aluminium", "Bauxite and aluminium", "Minerals/Metal/Light metal", "uncommon", 2, 0.8, 0.0, {"ore": ("Aluminium", 0.4)}, "worthless until a late age"),
    _c("diamond", "Diamonds", "Minerals/Gem/Brilliant", "precious", 5, 0.02, 0.0, {"ore": ("Diamonds", 0.4)}),
    _c("pigment", "Ochre and earth pigments", "Minerals/Stone/Pigment", "common", 1, 0.3, 0.0, {"ore": ("Iron", 0.15)}, "the first paint"),
    _c("slate", "Slate and roofing stone", "Minerals/Stone/Slate", "uncommon", 1, 1.0, 0.0, {"rock": ["Slate & schist"], "slope": (0.0, 0.008)}),
    _c("quartz", "Rock crystal and quartz", "Minerals/Gem/Crystal", "uncommon", 2, 0.2, 0.0, {"rock": ["Granite", "Gneiss", "Shield granite-gneiss"], "elev": (300, 700, 4000, 6000), "slope": (0.003, 0.02)}),
    _c("gemstone", "Gemstones (ruby, emerald, sapphire)", "Minerals/Gem/Coloured stone", "rare", 5, 0.02, 0.0, {"rock": ["Slate & schist", "Gneiss", "Ophiolite & mélange"], "elev": (800, 1500, 4500, 6000), "slope": (0.01, 0.03)}, "in the roots of old mountain belts"),
    _c("saltpetre", "Saltpetre", "Minerals/Chemical/Nitre", "rare", 3, 0.4, 0.0, {"rock": ["Limestone"], "rain": (0, 30, 300, 500)}, "dry caves and old middens; later, the heart of powder"),
    # Fuel
    _c("coal", "Coal", "Minerals/Fuel/Coal", "uncommon", 1, 1.0, 0.0, {"ore": ("Coal", 0.3)}),
    _c("oil", "Oil and gas", "Minerals/Fuel/Oil", "rare", 2, 0.8, 0.0, {"ore": ("Oil and gas", 0.4)}, "bitumen seeps are old; wells are late"),

    # ─────────────────────────────── MAGICAL ───────────────────────────────
    # What the field gives, by where it runs strong (the field is 0 over three fifths of the land at the usual
    # abundance, 0.2 or more on a fifth, 0.5 or more on 4 %, 0.8 or more on 2 %)
    # Crystal and glass
    _c("ley", "Ley-crystal", "Magical/Crystal/Ley", "rare", 5, 0.1, 0.0, {"magic": (0.55, 0.85), "rock": ["Basalt", "Andesite & rhyolite", "Ophiolite & mélange", "Greenstone"]}, "where the field runs strong"),
    _c("starstone", "Starstone", "Magical/Crystal/Star crystal", "precious", 5, 0.05, 0.0, {"magic": (0.4, 0.7), "elev": (2000, 3000, 6000, 8000)}, "high peaks, closest to the sky"),
    _c("emberglass", "Emberglass", "Magical/Crystal/Fire glass", "rare", 4, 0.1, 0.0, {"magic": (0.3, 0.6), "volcano": (0.05, 0.3)}, "volcanic glass the field has charged"),
    _c("tidestone", "Tidestone", "Magical/Crystal/Sea crystal", "rare", 4, 0.1, 0.0, {"magic": (0.18, 0.45), "coast": 1}, "washed up where the field meets the sea"),
    _c("frostglass", "Frostglass", "Magical/Crystal/Ice crystal", "rare", 4, 0.1, 0.0, {"magic": (0.15, 0.4), "t": (-30, -16, -2, 4)}, "cold that does not melt"),
    # Stone
    _c("runestone", "Runestone", "Magical/Stone/Rune stone", "rare", 4, 0.8, 0.0, {"magic": (0.15, 0.4), "rock": ["Granite", "Gneiss", "Shield granite-gneiss"]}, "old granite that holds a carved word"),
    _c("bloodstone", "Bloodstone", "Magical/Stone/Blood stone", "rare", 4, 0.3, 0.0, {"magic": (0.15, 0.4), "ore": ("Iron", 0.4)}, "iron-red stone of the field"),
    _c("whisperstone", "Whisperstone", "Magical/Stone/Cave stone", "rare", 3, 0.5, 0.0, {"magic": (0.1, 0.3), "rock": ["Limestone"]}, "caves that remember what was said in them"),
    # Metal
    _c("moonsilver", "Moonsilver", "Magical/Metal/Silver", "precious", 5, 0.2, 0.0, {"magic": (0.25, 0.55), "ore": ("Silver", 0.2)}, "silver the field has changed; bright in the dark"),
    _c("deepsteel", "Deepsteel", "Magical/Metal/Iron", "precious", 5, 0.5, 0.0, {"magic": (0.15, 0.45), "ore": ("Iron", 0.4), "elev": (500, 1000, 6000, 8000)}, "iron from deep and charged roots; the hall-folk's pride"),
    _c("orichalc", "Orichalc", "Magical/Metal/Copper", "precious", 5, 0.4, 0.0, {"magic": (0.3, 0.6), "ore": ("Copper", 0.2), "volcano": (0.1, 0.35)}, "red-gold copper from a volcanic root"),
    _c("spiritgold", "Spirit-gold", "Magical/Metal/Gold", "precious", 5, 0.1, 0.0, {"magic": (0.2, 0.5), "ore": ("Gold", 0.3)}, "gold that remembers its givers"),
    _c("starmetal", "Starmetal", "Magical/Metal/Sky iron", "precious", 5, 0.4, 0.0, {"magic": (0.5, 0.8), "elev": (1000, 2000, 6000, 8000)}, "fallen iron, found where the sky was strongest"),
    # Beast
    _c("dragonbone", "Dragonbone", "Magical/Beast/Dragon", "precious", 5, 0.4, 0.0, {"magic": (0.72, 0.92), "volcano": (0.15, 0.35), "slope": (0.004, 0.02)}, "wyrms nest in the fire mountains"),
    _c("wyrmscale", "Frost-wyrm scale", "Magical/Beast/Wyrm", "precious", 5, 0.3, 0.0, {"magic": (0.4, 0.7), "t": (-20, -10, 0, 6)}),
    _c("griffin", "Griffin feather and talon", "Magical/Beast/Griffin", "rare", 4, 0.1, 0.0, {"magic": (0.2, 0.45), "elev": (1200, 2000, 5000, 7000)}, "mountain eyries"),
    _c("unicorn", "Unicorn horn", "Magical/Beast/Unicorn", "precious", 5, 0.1, 0.0, {"magic": (0.3, 0.65), "t": (6, 10, 22, 28), "rain": (600, 900, 2500, 4000), "soil": (0.3, 0.6)}, "deep, old, green forest"),
    _c("phoenix", "Phoenix ash", "Magical/Beast/Phoenix", "precious", 5, 0.05, 0.0, {"magic": (0.5, 0.8), "volcano": (0.03, 0.2), "t": (14, 20, 36, 42)}),
    _c("krakeninc", "Kraken ink and leviathan bone", "Magical/Beast/Sea beast", "precious", 5, 0.3, 0.0, {"magic": (0.72, 0.98), "coast": 1, "t": (4, 10, 26, 30)}, "off the strongest shores"),
    _c("ghostsilk", "Ghost-silk", "Magical/Beast/Spirit spider", "rare", 5, 0.05, 0.0, {"magic": (0.1, 0.35), "t": (6, 10, 22, 28), "rain": (900, 1300, 3500, 5500)}, "spun in the damp old woods; lighter than breath"),
    # Herb
    _c("moonbloom", "Moonbloom and spell-herbs", "Magical/Herb/Spell herb", "rare", 4, 0.1, 0.4, {"magic": (0.2, 0.45), "rain": (600, 1000, 3500, 5500), "t": (4, 8, 22, 28)}),
    _c("dreamroot", "Dreamroot", "Magical/Herb/Marsh herb", "rare", 4, 0.1, 0.5, {"magic": (0.1, 0.3), "wet": (0.02, 0.08)}, "fen and bog; sleep and sight"),
    _c("fireblossom", "Fireblossom", "Magical/Herb/Fire herb", "rare", 4, 0.1, 0.5, {"magic": (0.25, 0.5), "volcano": (0.03, 0.2)}, "grows in the warm ash of the fire mountains"),
    _c("frostlotus", "Frostlotus", "Magical/Herb/Cold herb", "rare", 4, 0.1, 0.5, {"magic": (0.15, 0.4), "t": (-14, -8, 2, 8)}),
    _c("lifeleaf", "Lifeleaf", "Magical/Herb/Healing herb", "rare", 4, 0.1, 0.6, {"magic": (0.15, 0.4), "soil": (0.3, 0.6), "rain": (700, 1100, 3000, 5000)}, "rich ground the field has blessed; heals"),
    _c("sunpetal", "Sunpetal", "Magical/Herb/Desert herb", "rare", 4, 0.1, 0.4, {"magic": (0.1, 0.35), "t": (20, 24, 34, 40), "rain": (0, 80, 600, 1000)}),
    _c("bloodvine", "Bloodvine", "Magical/Herb/Jungle herb", "rare", 4, 0.1, 0.5, {"magic": (0.05, 0.2), "t": (21, 24, 31, 36), "rain": (1300, 1900, 6000, 9000)}, "strangling red creeper of the wet tropics"),
    # Wood and water
    _c("wyrdwood", "Wyrdwood", "Magical/Wood/Heartwood", "rare", 4, 0.8, 0.0, {"magic": (0.3, 0.55), "ore": ("Wood", 0.7)}, "old forests the field runs through"),
    _c("moonbirch", "Moonbirch", "Magical/Wood/Pale wood", "rare", 3, 0.6, 0.0, {"magic": (0.25, 0.5), "t": (-4, 2, 10, 16), "ore": ("Wood", 0.5)}),
    _c("wellspring", "Wellspring water", "Magical/Water/Spring", "rare", 3, 0.9, 0.0, {"magic": (0.3, 0.6), "river": (4, 24)}, "a spring the field has touched; heals and wards"),
    _c("mistdew", "Mist-dew", "Magical/Water/Dew", "rare", 4, 0.3, 0.3, {"magic": (0.05, 0.25), "elev": (400, 800, 3200, 4600), "rain": (1200, 1800, 6000, 9000)}, "gathered from cloud forests"),
]

BY_ID = {c.id: c for c in TREE}


def supers() -> list[str]:
    return sorted({c.super for c in TREE}, key=[c.super for c in TREE].index)


def of_path(prefix: str) -> list[Commodity]:
    """Commodities under a path prefix such as "Crops/Spice"."""
    return [c for c in TREE if c.path == prefix or c.path.startswith(prefix + "/")]


# ───────────────────────────── where each can be had ─────────────────────────────

def _trap(x, a, b, c, d):
    up = np.clip((x - a) / max(b - a, 1e-9), 0, 1)
    down = np.clip((d - x) / max(d - c, 1e-9), 0, 1)
    return np.minimum(up, down)


def _ramp(x, a, b):
    return np.clip((x - a) / max(b - a, 1e-9), 0, 1)


def fields(bundle, magic=None) -> dict:
    """The land cells' readings a commodity's needs ask about: arrays over the L land cells. `magic`: the field
    per land cell (sim.magic.strength), or None where magic is off."""
    land = np.asarray(bundle["land_cells"])
    temp = np.asarray(bundle["temp_c"])[:, land]
    offsets, index = np.asarray(bundle["neighbor_offsets"]), np.asarray(bundle["neighbor_index"])
    ocean = np.asarray(bundle["terrain"]) == 0
    coast = np.array([bool(ocean[index[offsets[i]:offsets[i + 1]]].any()) for i in land])
    legend = bundle.manifest["legends"]
    out = {"t": temp.mean(0), "tmin": temp.min(0), "rain": np.asarray(bundle["precip_mm"])[:, land].sum(0),
           "soil": np.asarray(bundle["soil"])[land], "elev": np.asarray(bundle["elevation_m"])[land],
           "rock": np.asarray(bundle["rock"])[land], "coast": coast, "river": np.asarray(bundle["river_q"])[land],
           "flood": np.asarray(bundle["flood"])[land], "wet": np.asarray(bundle["wetland"])[land],
           "pasture": np.asarray(bundle["pasture"])[land], "volcano": np.asarray(bundle["volcano"])[land],
           "slope": np.asarray(bundle["slope_m_per_km"])[land] / 1000.0,
           "rock_names": legend["rock"], "resource_names": legend["resource"],
           "lake": np.asarray(bundle["lake_fraction"])[land],
           "magic": np.zeros(land.size) if magic is None else np.asarray(magic)}
    out["resource"] = np.asarray(bundle["resource"])[:, land] if "resource" in bundle.manifest["arrays"] else None
    return out


def suitability(commodity: Commodity, f: dict) -> np.ndarray:
    """(L,) 0 to 1: how well each land cell offers what the commodity needs."""
    n = f["t"].size
    s = np.ones(n)
    for key, need in commodity.needs.items():
        if key in ("t", "rain", "elev"):
            s = s * _trap(f[key], *need)
        elif key == "tmin":
            s = s * _ramp(f["tmin"], *need)
        elif key in ("soil", "river", "flood", "wet", "pasture", "volcano", "magic", "slope"):
            s = s * _ramp(f[key], *need)
        elif key == "coast":
            s = s * f["coast"]
        elif key == "water":                                    # the sea, a river of this size (m3/s) or a lake
            a, b = need
            s = s * np.maximum.reduce([f["coast"].astype(float), _ramp(f["river"], a, b), _ramp(f["lake"], 0.02, 0.1)])
        elif key == "rock":
            codes = [f["rock_names"].index(r) for r in need if r in f["rock_names"]]
            s = s * np.isin(f["rock"], codes)
        elif key == "ore":
            name, level = need
            if f["resource"] is None or name not in f["resource_names"]:
                s = s * 0.0
            else:
                s = s * _ramp(f["resource"][f["resource_names"].index(name)], level / 2, level)
    return s


def share(commodity: Commodity, f: dict, bar: float = 0.5) -> float:
    """Share of land cells that produce it (suitability at least `bar`)."""
    return float((suitability(commodity, f) >= bar).mean())


# ───────────────────────────────── technology ─────────────────────────────────

AGES = ("Foraging", "Farming", "Bronze", "Iron", "Steel", "Industry")


@dataclass(frozen=True)
class Tech:
    id: str
    name: str
    age: int                  # index into AGES: the earliest age this can turn up in
    requires: tuple = ()      # technologies to know first
    opens: tuple = ()         # goods (ids) and path prefixes it makes worth having
    hook: str = ""            # what in the simulation already stands for it ("" = not simulated yet)
    note: str = ""


def _t(id, name, age, requires=(), opens=(), hook="", note=""):
    return Tech(id, name, age, tuple(requires), tuple(opens), hook, note)


# A good needs the ONE technology that opens it: an id match beats a path prefix, a longer prefix beats a shorter.
# With none, it is had by foraging. A technology tends to be found where the goods it opens are (a people with
# copper and wood finds smelting; one among horses finds riding): `opens` says which goods those are.
TECHS: list[Tech] = [
    _t("foraging", "Foraging and hunting", 0, note="everything not named below: game, fish, timber, stone, wild fruit, honey, hides, peat"),
    _t("farming", "Farming", 1, opens=("Crops/Food/Cool grain", "Crops/Food/Warm grain", "Crops/Food/Root and tuber", "Crops/Food/Pulse",
                                       "Crops/Food/Vegetable", "Crops/Spice/Common seasoning", "Animals/Farmyard"), hook="peoples.farming"),
    _t("herding", "Herding", 1, opens=("Animals/Herd",), note="tamed stock: cattle, sheep, goats, pigs, reindeer, yak"),
    _t("weaving", "Weaving", 1, ("farming",), ("Crops/Textile",), note="fibre has no use without cloth"),
    _t("pottery", "Pottery and brick", 1, opens=("clay",)),
    _t("quarrying", "Quarrying", 2, opens=("Minerals/Stone/Fine stone", "Minerals/Stone/Slate", "Minerals/Gem/Hardstone", "Minerals/Gem/Crystal")),
    _t("lime-burning", "Lime-burning", 2, ("pottery",), ("lime",)),
    _t("irrigation", "Irrigation", 2, ("farming",), ("rice", "date"), hook="peoples.techniques", note="canals, floods and terraces"),
    _t("orcharding", "Orcharding and grafting", 2, ("farming",), ("Crops/Food/Fruit", "Crops/Food/Nut", "mulberry")),
    _t("pressing", "Pressing and oil-making", 2, ("farming",), ("Crops/Oil",)),
    _t("brewing", "Brewing", 2, ("farming",), ("Crops/Drink/Brewing",)),
    _t("dyeing", "Dyeing", 2, ("weaving",), ("Crops/Dye", "Creatures/Insect/Dye insect", "Creatures/Insect/Resin insect", "murex")),
    _t("herbalism", "Herbalism and physic", 2, ("farming",), ("Crops/Medicine/Narcotic", "Creatures/Worm"), note="the healer's craft"),
    _t("spice-growing", "Spice-growing", 2, ("orcharding",), ("Crops/Spice/Warm spice", "Crops/Spice/Island spice", "Crops/Spice/Fine spice")),
    _t("tapping", "Tapping trees", 2, opens=("incense", "latex")),
    _t("salt-making", "Salt-making", 2, ("pottery",), ("seasalt",)),
    _t("riding", "Riding and packing", 2, ("herding",), ("Animals/Mount",)),
    _t("seafaring", "Seafaring", 2, hook="seafaring", note="ships; a prerequisite more than a source of goods"),
    _t("diving", "Diving", 2, ("seafaring",), ("Creatures/Mollusc/Pearl", "Creatures/Reef")),
    _t("delving", "Delving (deep mining)", 2, hook="mining", opens=("gold", "diamond", "gemstone", "coal", "rocksalt", "sulphur")),
    _t("smelting", "Smelting", 2, ("delving", "pottery"), ("copper", "tin", "lead", "silver")),
    _t("spellcraft", "Spellcraft", 2, hook="magic", opens=("Magical/Herb", "Magical/Crystal", "Magical/Stone", "Magical/Water", "Magical/Wood")),
    _t("plantation", "Plantation farming", 3, ("irrigation", "orcharding"), ("Crops/Drink/Leaf", "Crops/Drink/Bean", "Crops/Sweetener", "indigo", "tobacco")),
    _t("iron-working", "Iron-working", 3, ("smelting",), ("iron",)),
    _t("silk-rearing", "Silk-rearing", 3, ("weaving", "orcharding"), ("silk",), note="the secret of the silkworm"),
    _t("whaling", "Whaling", 3, ("seafaring",), ("whale",)),
    _t("alchemy", "Alchemy", 3, ("pottery", "lime-burning"), ("saltpetre",)),
    _t("high-magic", "High magic", 3, ("spellcraft",), ("Magical/Beast",)),
    _t("blast-furnace", "Blast furnace", 4, ("iron-working",), ("pgm", "nickel")),
    _t("arcane-smithing", "Arcane smithing", 4, ("spellcraft", "iron-working"), ("Magical/Metal",)),
    _t("electrolysis", "Electrolysis", 5, ("blast-furnace",), ("aluminium",)),
    _t("tanning", "Tanning", 1, ("herding",), note="leather from hide"),
    _t("carpentry", "Carpentry", 1, note="planks, frames, wheels"),
    _t("charcoal", "Charcoal-burning", 2, ("pottery",), note="the fuel that smelting needs; 5 to 7 tons of wood make a ton"),
    _t("bronze-working", "Bronze-working", 2, ("smelting",), note="copper hardened with a tenth of tin"),
    _t("shipbuilding", "Shipbuilding", 2, ("carpentry", "seafaring")),
    _t("minting", "Minting", 3, ("smelting",), note="coin: weighed, struck, trusted"),
    _t("glassmaking", "Glassmaking", 3, ("pottery", "lime-burning")),
    _t("papermaking", "Papermaking", 3, ("weaving",)),
    _t("enchanting", "Enchanting", 3, ("spellcraft",), note="binding a charge into made things"),
    _t("steelmaking", "Steelmaking", 4, ("iron-working", "charcoal"), note="the narrow middle between brittle and soft"),
    _t("drilling", "Deep drilling", 5, ("blast-furnace",), ("oil",)),
]

TECH_BY_ID = {t.id: t for t in TECHS}


def _opens_index() -> dict:
    """id -> tech id, resolving the rule: an id match, else the longest path prefix, else foraging."""
    out = {}
    for c in TREE:
        best, length = "foraging", -1
        for t in TECHS:
            for o in t.opens:
                if o == c.id:
                    best, length = t.id, 10_000
                elif "/" in o or o in SUPERS:
                    if (c.path == o or c.path.startswith(o + "/")) and len(o) > length:
                        best, length = t.id, len(o)
        out[c.id] = best
    return out


SUPERS = frozenset(c.path.split("/")[0] for c in TREE)
_TECH_OF = _opens_index()


def tech_of(c: Commodity) -> str:
    """The id of the technology a good needs."""
    return _TECH_OF[c.id]


def tech_needed(c: Commodity) -> set:
    """The technology and everything it rests on."""
    out, todo = set(), [tech_of(c)]
    while todo:
        t = todo.pop()
        if t not in out:
            out.add(t)
            todo.extend(TECH_BY_ID[t].requires)
    return out


def available(c: Commodity, known) -> bool:
    """Can a people who know these technologies (ids) make this good?"""
    return tech_needed(c) <= set(known) | {"foraging"}


def age_of(c: Commodity) -> int:
    """The earliest age a good can be had in: the highest age among what it needs."""
    return max(TECH_BY_ID[t].age for t in tech_needed(c))


# ─────────────────────────────── species and skill ───────────────────────────────

# What kind of work a good is, by path prefix (the longest match wins): which trait of a species makes it good at
# the work. Goods matching none are neutral.
TRAIT_OF = (("Minerals/Metal", "delving"), ("Minerals/Gem", "delving"), ("Minerals/Fuel", "delving"),
            ("Minerals/Salt", "delving"), ("Minerals/Chemical", "delving"), ("Magical", "magic_affinity"),
            ("Crops", "farming"), ("Animals/Herd", "farming"), ("Animals/Farmyard", "farming"))


def trait_of(c: Commodity) -> str:
    best, length = "", -1
    for prefix, trait in TRAIT_OF:
        if (c.path == prefix or c.path.startswith(prefix + "/")) and len(prefix) > length:
            best, length = trait, len(prefix)
    return best


def knack(species: dict, c: Commodity) -> float:
    """The species' own multiplier for the good, from its `knacks` (path prefix or good id -> multiplier): the
    longest prefix that matches, 1 if none."""
    best, length = 1.0, -1
    for key, mult in (species.get("knacks") or {}).items():
        if key == c.id:
            return float(mult)
        if (c.path == key or c.path.startswith(key + "/")) and len(key) > length:
            best, length = float(mult), len(key)
    return best


def aptitude(species: dict, c: Commodity) -> float:
    """How well a species takes to a good, about 0.4 to 2: 0.5 + its trait for this kind of work (0 to 1, as the
    scenario gives it; farming above 1 counts as 1), times its knack. Neutral work is 1."""
    trait = trait_of(c)
    base = 1.0 if not trait else 0.5 + min(max(float(species.get(trait, 0.5)), 0.0), 1.0)
    return base * knack(species, c)


def habitat(species: dict, f: dict) -> np.ndarray:
    """(L,) land cells where a species is happy: temperature and height both inside its happy range."""
    t, e = species["temperature_c"], species["elevation_m"]
    return (_trap(f["t"], *t) >= 0.5) & (_trap(f["elev"], *e) >= 0.5)


def specialties(species: dict, f: dict, cells=None, top: int = 8, floor: float = 0.02) -> list:
    """What a species is likely to become known for: the goods its home land is unusually rich in, weighted by its
    aptitude. score = (share of its cells that can make the good / share of all land that can) x aptitude, for goods
    at least `floor` of its cells can make. [(score, commodity), ...] best first."""
    cells = habitat(species, f) if cells is None else np.asarray(cells, bool)
    out = []
    if not cells.any():
        return out
    for c in TREE:
        ok = suitability(c, f) >= 0.5
        here, world = float(ok[cells].mean()), float(ok.mean())
        if here >= floor and world > 0:
            out.append((here / world * aptitude(species, c), c))
    out.sort(key=lambda x: -x[0])
    return out[:top]


# ──────────────────────────────────── quality ────────────────────────────────────

GRADES = ("poor", "fair", "fine", "choice")
GRADE_AT = (0.55, 0.74, 0.95)          # quality at which fair, fine and choice begin (about 17 %, 43 %, 33 %, 8 %)
PLAIN_QUALITY = 0.7                    # a good whose conditions have no degree (stone, clay, lime) is of fine quality
GRADE_PRICE = (0.6, 1.0, 1.6, 2.6)     # what a unit sells for, against the good's value class
_SMOOTH = ("t", "rain", "elev", "tmin", "soil", "river", "flood", "wet", "pasture", "volcano", "magic", "slope", "water")


def _closeness(x, a, b, c, d):
    """1 at the middle of the good range, falling to 0 at its far edges: where in its range a reading sits."""
    return np.clip(1 - np.abs(x - (b + c) / 2) / max((d - a) / 2, 1e-9), 0, 1)


def quality(c: Commodity, f: dict) -> np.ndarray:
    """(L,) 0 to 1 where the good can be had (0 elsewhere): how well the conditions suit it. Climate counts by how
    near the middle of the good's range a cell sits (wheat does best in the middle of its temperature and rain, not
    at the edge); soil, water, volcanic and magical readings by how strong they are; an ore by its deposit's
    richness (0.7, a rich one, is 1). The parts are averaged (geometrically for the smooth ones)."""
    ok = suitability(c, f) >= 0.5
    smooth = []
    for key, need in c.needs.items():
        if key in ("t", "rain") or (key == "elev" and need[3] - need[0] < 4000):
            smooth.append(_closeness(f[key], *need))
        elif key == "water":
            smooth.append(np.maximum.reduce([f["coast"].astype(float), _ramp(f["river"], *need), _ramp(f["lake"], 0.02, 0.1)]))
        elif key in ("tmin", "soil", "river", "flood", "wet", "pasture", "volcano", "magic", "slope"):
            smooth.append(_ramp(f[key], *need))
    parts = []
    if smooth:
        parts.append(np.exp(np.mean([np.log(np.maximum(x, 1e-3)) for x in smooth], axis=0)))
    if "ore" in c.needs and f["resource"] is not None and c.needs["ore"][0] in f["resource_names"]:
        parts.append(np.clip(f["resource"][f["resource_names"].index(c.needs["ore"][0])] / 0.7, 0, 1))
    q = np.mean(parts, axis=0) if parts else np.full(ok.size, PLAIN_QUALITY)
    return np.where(ok, q, 0.0)


def grade(q) -> np.ndarray:
    """Grade index (0 poor .. 3 choice) of a quality."""
    return np.digitize(np.asarray(q), GRADE_AT)
