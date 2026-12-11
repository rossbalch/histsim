"""Commodities: a provisional tree of the goods a world can make, and where each can be had.

Contract: docs/reference/commodities-design.md. Data and a reader; the economy (economy.py) and industry (industry.py) are built on it.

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
  TECHS     a tree of knowledge (each with an age, prerequisites that must ALL be known, the goods it opens and the
            effects it has on a place). A good needs the one technology that opens it (tech_of); with none named it is
            had by foraging. The sim already has some of them (farming, seafaring, delving), noted in each `hook`.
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
    # Stock, beasts of burden, farmyard birds; then what they give (milk, fleece, hide, pelt, feather, fat and bone)
    _c("cattle", "Cattle (beef and draught)", "Animals/Herd/Large stock", "common", 2, 0.6, 0.4, {"t": (-2, 4, 26, 32), "rain": (350, 600, 2500, 4000), "pasture": (0.2, 0.5)}, "the ox pulls the plough; the cow gives milk, hide, tallow and bone"),
    _c("buffalo", "Bison and buffalo", "Animals/Herd/Large stock", "uncommon", 2, 0.6, 0.4, {"t": (-4, 2, 20, 26), "rain": (300, 450, 1100, 1800), "pasture": (0.4, 0.7)}, "wild herds of the open plain, later driven; a heavier draught beast than the ox"),
    _c("sheep", "Sheep (mutton and milk)", "Animals/Herd/Small stock", "common", 2, 0.5, 0.3, {"t": (-4, 2, 22, 28), "rain": (200, 400, 1800, 2800), "pasture": (0.15, 0.45)}, "the fleece is wool, a good of its own"),
    _c("goat", "Goats", "Animals/Herd/Small stock", "common", 1, 0.5, 0.3, {"t": (-4, 2, 30, 36), "rain": (80, 200, 1800, 3000), "slope": (0.0, 0.02)}),
    _c("pig", "Pigs", "Animals/Herd/Small stock", "common", 1, 0.5, 0.4, {"t": (3, 7, 28, 34), "rain": (500, 800, 3000, 5000), "soil": (0.2, 0.5)}),
    _c("waterbuffalo", "Water buffalo", "Animals/Herd/Wet stock", "uncommon", 2, 0.6, 0.4, {"t": (17, 21, 30, 36), "rain": (1000, 1400, 4000, 6500), "flood": (0.03, 0.15)}, "the paddy's plough and milk-giver"),
    _c("yak", "Yak", "Animals/Herd/Highland stock", "rare", 2, 0.5, 0.3, {"t": (-10, -4, 12, 18), "elev": (1800, 2800, 5000, 6500), "rain": (100, 250, 1200, 2000)}, "thin air; milk, hair and a beast of burden for the high passes"),
    _c("llama", "Llama and alpaca", "Animals/Herd/Highland stock", "rare", 2, 0.5, 0.3, {"t": (-2, 5, 16, 22), "elev": (1500, 2500, 5000, 6500), "rain": (100, 250, 1200, 2000)}, "the pack beast and the fine fleece of the high dry country"),
    _c("reindeer", "Reindeer and cold herds", "Animals/Herd/Cold stock", "uncommon", 2, 0.5, 0.3, {"t": (-20, -14, 0, 5), "rain": (150, 250, 900, 1500)}),
    _c("horse", "Horses", "Animals/Mount/Riding and war", "uncommon", 3, 0.2, 0.2, {"t": (-6, 0, 20, 26), "rain": (200, 350, 900, 1400), "pasture": (0.35, 0.7), "slope": (0.0, 0.006)}, "grass plains and steppe"),
    _c("donkey", "Donkeys", "Animals/Mount/Pack beast", "uncommon", 2, 0.3, 0.2, {"t": (6, 12, 30, 38), "rain": (80, 200, 900, 1500), "slope": (0.0, 0.012)}, "the carrier of dry and hilly country"),
    _c("mule", "Mules", "Animals/Mount/Pack beast", "uncommon", 3, 0.3, 0.2, {"t": (8, 13, 28, 34), "rain": (200, 350, 1000, 1600), "slope": (0.0, 0.01)}, "horse and donkey crossed: stronger than either, sure-footed on the pass"),
    _c("camel", "Camels", "Animals/Mount/Desert beast", "rare", 3, 0.2, 0.2, {"t": (19, 23, 36, 42), "rain": (0, 5, 150, 300)}, "hot and dry country"),
    _c("poultry", "Poultry and eggs", "Animals/Farmyard/Poultry", "common", 1, 0.3, 0.6, {"t": (-2, 4, 30, 36), "rain": (300, 500, 3000, 5000), "soil": (0.1, 0.3)}),
    _c("geese", "Geese", "Animals/Farmyard/Waterfowl", "uncommon", 1, 0.3, 0.5, {"t": (-6, 0, 18, 24), "water": (150, 500), "rain": (300, 500, 2200, 3500)}, "grazers of the wet meadow; flesh, fat, feathers and quills"),
    _c("ducks", "Ducks", "Animals/Farmyard/Waterfowl", "uncommon", 1, 0.3, 0.5, {"t": (4, 10, 28, 34), "water": (300, 900), "rain": (400, 600, 4000, 6000)}, "pond and paddy"),
    _c("rabbit", "Rabbits and hares", "Animals/Farmyard/Warren", "common", 1, 0.3, 0.6, {"t": (0, 6, 26, 32), "rain": (250, 450, 1800, 3000), "soil": (0.1, 0.3)}, "warrens: meat and soft fur"),
    _c("milk", "Milk and cream", "Animals/Dairy/Milk", "common", 1, 0.5, 0.9, {"t": (-2, 4, 26, 32), "rain": (350, 600, 2500, 4000), "pasture": (0.2, 0.5)}, "spoils in a day: it is cheese, butter and curds that travel"),
    _c("wool", "Wool", "Animals/Fleece/Wool", "common", 2, 0.4, 0.0, {"t": (-4, 2, 22, 28), "rain": (200, 400, 1800, 2800), "pasture": (0.15, 0.45)}, "the sheep's fleece"),
    _c("merino", "Fine wool (breeding flocks)", "Animals/Fleece/Fine wool", "uncommon", 3, 0.3, 0.0, {"t": (4, 8, 18, 22), "rain": (300, 450, 1000, 1500), "pasture": (0.3, 0.6)}, "long, fine fleece from flocks bred for it"),
    _c("goathair", "Goat hair and mohair", "Animals/Fleece/Hair", "uncommon", 2, 0.4, 0.0, {"t": (-4, 2, 26, 32), "rain": (80, 200, 1500, 2500), "slope": (0.0, 0.03)}, "tent cloth and rope; the soft kinds are worth much more"),
    _c("camelhair", "Camel hair", "Animals/Fleece/Hair", "rare", 3, 0.3, 0.0, {"t": (19, 23, 36, 42), "rain": (0, 5, 150, 300)}, "shed each spring on the hot dry plains"),
    _c("alpacawool", "Alpaca wool", "Animals/Fleece/Fine wool", "rare", 4, 0.2, 0.0, {"t": (-2, 5, 16, 22), "elev": (1500, 2500, 5000, 6500), "rain": (100, 250, 1200, 2000)}, "the finest fleece of the high country"),
    _c("hides", "Hides and skins", "Animals/Hide/Skin", "common", 2, 0.6, 0.3, {"t": (-6, 0, 28, 34), "pasture": (0.15, 0.4)}, "raw: it needs tanning to be leather"),
    _c("fur", "Arctic furs", "Animals/Pelt/Cold fur", "uncommon", 3, 0.2, 0.1, {"t": (-22, -14, 0, 5), "rain": (200, 350, 1500, 2500)}, "hare, wolf, lynx and white fox of the tundra"),
    _c("beaver", "Beaver pelts", "Animals/Pelt/Water fur", "uncommon", 3, 0.2, 0.1, {"t": (-10, -2, 18, 24), "rain": (300, 500, 1800, 3000), "river": (60, 200), "ore": ("Wood", 0.4)}, "dam-builders of wooded streams; the best felting fur"),
    _c("fox", "Fox and wolf pelts", "Animals/Pelt/Cold fur", "common", 2, 0.2, 0.1, {"t": (-20, -8, 24, 30), "rain": (150, 300, 2500, 4000)}, "common hunted fur"),
    _c("sable", "Sable and marten", "Animals/Pelt/Fine fur", "uncommon", 4, 0.1, 0.1, {"t": (-12, -8, 2, 8), "rain": (300, 500, 1500, 2500), "ore": ("Wood", 0.6)}, "the dark fur of the boreal forest"),
    _c("ermine", "Ermine and mink", "Animals/Pelt/Fine fur", "rare", 5, 0.1, 0.1, {"t": (-14, -11, -6, -2), "rain": (300, 450, 900, 1400), "ore": ("Wood", 0.5)}, "white winter coat; worn only by the great"),
    _c("bear", "Bear and great-cat pelts", "Animals/Pelt/Great fur", "uncommon", 3, 0.4, 0.1, {"t": (-2, 2, 12, 18), "rain": (700, 1000, 2500, 4000), "ore": ("Wood", 0.8)}, "forest hunters: pelt, claw and fat"),
    _c("feathers", "Feathers and quills", "Animals/Wild/Feather", "common", 1, 0.2, 0.0, {"t": (-10, -2, 30, 36), "rain": (200, 400, 4000, 6000)}, "fletching, pillows, and the quill pen"),
    _c("down", "Eiderdown", "Animals/Wild/Down", "rare", 4, 0.1, 0.0, {"coast": 1, "t": (-12, -4, 6, 12)}, "the warmest filling there is, from the nests of cold shores"),
    _c("tallow", "Tallow and fat", "Animals/Carcass/Fat", "common", 1, 0.5, 0.2, {"t": (-6, 0, 30, 36), "pasture": (0.1, 0.3)}, "from every slaughtered beast: candles, soap, grease"),
    _c("bone", "Bone, horn and sinew", "Animals/Carcass/Bone", "common", 1, 0.4, 0.0, {"t": (-14, -4, 30, 36), "rain": (200, 400, 4000, 6500)}, "combs, needles, glue, bowstrings"),
    _c("ivory", "Ivory and horn", "Animals/Hide/Tusk and horn", "rare", 4, 0.2, 0.0, {"t": (21, 24, 32, 38), "rain": (700, 1100, 2000, 3500), "pasture": (0.35, 0.65)}, "great beasts of warm savanna and forest"),
    _c("game", "Game and wild meat", "Animals/Wild/Game", "common", 1, 0.5, 0.7, {"t": (-14, -4, 28, 34), "rain": (200, 400, 4000, 6500)}),

    # ───────────────── CREATURES: living things nobody thinks of as animals ─────────────────
    _c("honey", "Honey", "Creatures/Insect/Bees", "common", 2, 0.2, 0.0, {"t": (3, 8, 28, 34), "rain": (400, 650, 2200, 3500), "soil": (0.15, 0.4)}, "robbed from wild hives; the first sweetener"),
    _c("wax", "Beeswax", "Creatures/Insect/Beeswax", "common", 2, 0.2, 0.0, {"t": (3, 8, 28, 34), "rain": (400, 650, 2200, 3500), "soil": (0.15, 0.4)}, "kept bees give it in plenty: candles, seals, waterproofing"),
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
    _c("clay", "Clay (brick, pottery)", "Minerals/Stone/Clay", "common", 1, 0.9, 0.0, {"ore": ("Stone: Clay", 0.2)}),
    _c("lime", "Lime and mortar", "Minerals/Stone/Limestone", "common", 1, 0.9, 0.0, {"ore": ("Stone: Limestone", 0.2)}),
    # Dressed stone: quarried and cut (quarrying), the building stones by rock; each from Orogen's own building-stone map where
    # the bundle has it (`stone` rows), else from the rock (fields())
    _c("granite", "Granite and gneiss blocks", "Minerals/Stone/Dressed stone", "uncommon", 1, 1.0, 0.0, {"ore": ("Stone: Granite and gneiss", 0.2)}, "the roots of mountain belts and the shields, bared; the hardest wall"),
    _c("sandstone", "Sandstone blocks", "Minerals/Stone/Dressed stone", "common", 1, 1.0, 0.0, {"ore": ("Stone: Sandstone", 0.2)}, "easy to cut, and warm to build with"),
    _c("limestone", "Limestone blocks", "Minerals/Stone/Dressed stone", "common", 1, 1.0, 0.0, {"ore": ("Stone: Limestone", 0.2)}, "the platforms of old warm seas; the same rock burns to lime"),
    _c("basalt", "Basalt and tuff blocks", "Minerals/Stone/Dressed stone", "uncommon", 1, 1.0, 0.0, {"ore": ("Stone: Basalt and tuff", 0.2)}, "the dark stone of lava fields; soft tuff for the saw"),
    _c("marble", "Marble and fine stone", "Minerals/Stone/Fine stone", "rare", 3, 1.0, 0.0, {"ore": ("Stone: Marble", 0.2)}, "metamorphosed limestone in old mountain belts"),
    _c("obsidian", "Obsidian and flint", "Minerals/Stone/Toolstone", "uncommon", 1, 0.5, 0.0, {"rock": ["Andesite & rhyolite", "Basalt"]}),
    _c("jade", "Jade and lapis", "Minerals/Gem/Hardstone", "rare", 4, 0.05, 0.0, {"ore": ("Gem: Jade", 0.2)}, "in the rocks of closed oceans"),
    # Salt and chemicals
    _c("rocksalt", "Rock salt", "Minerals/Salt/Rock salt", "uncommon", 2, 0.8, 0.0, {"ore": ("Salt", 0.15), "rock": ["Salt & gypsum", "Young sediment", "Shale & mudstone", "Limestone"]}),
    _c("sulphur", "Sulphur and alum", "Minerals/Chemical/Volcanic", "rare", 3, 0.5, 0.0, {"volcano": (0.4, 0.8)}),
    # Metals
    _c("iron", "Iron", "Minerals/Metal/Iron", "common", 2, 0.9, 0.0, {"ore": ("Iron", 0.4)}),
    _c("copper", "Copper", "Minerals/Metal/Copper", "uncommon", 3, 0.4, 0.0, {"ore": ("Copper", 0.2)}),
    _c("tin", "Tin", "Minerals/Metal/Tin", "precious", 4, 0.2, 0.0, {"ore": ("Tin", 0.02)}, "scarce and far inland, so bronze is a trade"),
    _c("lead", "Lead and zinc", "Minerals/Metal/Base metal", "uncommon", 2, 0.9, 0.0, {"ore": ("Lead and zinc", 0.2)}),
    _c("silver", "Silver", "Minerals/Metal/Precious metal", "rare", 4, 0.3, 0.0, {"ore": ("Silver", 0.2)}),
    _c("gold", "Gold", "Minerals/Metal/Precious metal", "rare", 5, 0.1, 0.0, {"ore": ("Gold", 0.3)}),
    _c("pgm", "Platinum and chromium", "Minerals/Metal/Hard metal", "precious", 4, 0.5, 0.0, {"ore": ("Platinum and chromium", 0.1)}),
    _c("nickel", "Nickel", "Minerals/Metal/Hard metal", "precious", 3, 0.7, 0.0, {"ore": ("Nickel", 0.15)}),
    _c("aluminium", "Bauxite and aluminium", "Minerals/Metal/Light metal", "uncommon", 2, 0.8, 0.0, {"ore": ("Aluminium", 0.4)}, "worthless until a late age"),
    _c("diamond", "Diamonds", "Minerals/Gem/Brilliant", "precious", 5, 0.02, 0.0, {"ore": ("Diamonds", 0.4)}),
    _c("pigment", "Ochre and earth pigments", "Minerals/Stone/Pigment", "common", 1, 0.3, 0.0, {"ore": ("Iron", 0.15)}, "the first paint"),
    _c("slate", "Slate and roofing stone", "Minerals/Stone/Slate", "uncommon", 1, 1.0, 0.0, {"ore": ("Stone: Slate", 0.2)}),
    _c("quartz", "Rock crystal and quartz", "Minerals/Gem/Crystal", "uncommon", 2, 0.2, 0.0, {"rock": ["Granite", "Gneiss", "Shield granite-gneiss"], "elev": (300, 700, 4000, 6000), "slope": (0.003, 0.02)}),
    _c("gemstone", "Gemstones (ruby and sapphire)", "Minerals/Gem/Coloured stone", "rare", 5, 0.02, 0.0, {"ore": ("Gem: Rubies and sapphires", 0.2)}, "in the roots of old mountain belts: marble baked in a collision, and the gravels below"),
    _c("emerald", "Emeralds", "Minerals/Gem/Green stone", "precious", 5, 0.02, 0.0, {"ore": ("Gem: Emeralds", 0.2)}, "where granite veins cut old sea floor, or hot brines the black shale of a fold belt"),
    _c("opal", "Opal", "Minerals/Gem/Fire stone", "precious", 4, 0.02, 0.0, {"ore": ("Gem: Opal", 0.2)}, "silica in the sandstone of the dry country"),
    _c("turquoise", "Turquoise and malachite", "Minerals/Gem/Blue-green stone", "precious", 4, 0.03, 0.0, {"ore": ("Gem: Turquoise", 0.2)}, "copper ore weathered under a desert sky"),
    _c("amethyst", "Amethyst and agate", "Minerals/Gem/Crystal-lined stone", "rare", 3, 0.1, 0.0, {"ore": ("Gem: Amethyst", 0.2)}, "geodes in the flood basalts"),
    _c("garnet", "Garnet", "Minerals/Gem/Dark stone", "uncommon", 2, 0.1, 0.0, {"ore": ("Gem: Garnet", 0.2)}, "grown in schist and gneiss: the commonest gem, a bead before it is a jewel"),
    _c("saltpetre", "Saltpetre", "Minerals/Chemical/Nitre", "rare", 3, 0.4, 0.0, {"rock": ["Limestone"], "rain": (0, 30, 300, 500)}, "dry caves and old middens; later, the heart of powder"),
    # Fuel
    # The fuel ladder: peat and wood from the first; coal where erosion has bared its seams (picked from the outcrop, no
    # tool needed); coal in the seams below (deep-mining); tar where oil seeps (the bitumen of the first ships and roads);
    # oil from wells (drilling)
    _c("outcrop_coal", "Coal (outcrop seams)", "Minerals/Fuel/Outcrop coal", "rare", 1, 1.0, 0.0, {"ore": ("Reach: Coal (outcrop)", 0.2)}, "black rock in a stream bank or a cliff: picked and burned, seldom enough to smelt with"),
    _c("coal", "Coal", "Minerals/Fuel/Coal", "uncommon", 1, 1.0, 0.0, {"ore": ("Coal", 0.3)}, "the seams under the ground: shafts, drains and timber"),
    _c("bitumen", "Bitumen and tar seeps", "Minerals/Fuel/Bitumen", "rare", 2, 0.7, 0.0, {"ore": ("Reach: Bitumen", 0.2)}, "where oil seeps to the surface: pitch for hulls, mortar and roads, long before wells"),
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
    _land_side(bundle, land, out)
    return out


# ── the land side: gems, building stone, ores at their reach ──
# The bundle may hold these as `gem`, `stone` and `resource_reach` (Orogen's own maps: docs/reference/land-side.md); where it does
# not (the first three worlds), they are made here from the rock, the height and the slope. Either way they become rows
# of f["resource"] under names with a prefix, so that a good reads them with an `ore` need like any deposit. An
# ore need of level 0.2 on a proxy row means what the old rock rule meant: a proxy row holds 0.3 times how well the old
# rule's conditions were met (0.15 is half way up the need's ramp).
STONE_ROWS = ("Limestone", "Sandstone", "Granite and gneiss", "Basalt and tuff", "Marble", "Slate", "Clay")
GEM_ROWS = ("Diamonds", "Rubies and sapphires", "Emeralds", "Aquamarine, tourmaline, topaz", "Opal", "Turquoise", "Lapis lazuli",
            "Amethyst", "Jade", "Garnet")
REACH_ROWS = ("Coal (outcrop)", "Bitumen")
PROXY = 0.3


def _in(f, *names):
    return np.isin(f["rock"], [f["rock_names"].index(n) for n in names if n in f["rock_names"]]).astype(float)


def _row(f, name):
    names = f["resource_names"]
    return f["resource_rows"][names.index(name)] if name in names else np.zeros(f["t"].size)


def _proxy(kind: str, name: str, f: dict) -> np.ndarray:
    """0 to 0.3: how well the old rock, height and slope rules were met for this row (see above)."""
    elev, slope, rain, volc = f["elev"], f["slope"], f["rain"], f["volcano"]
    if kind == "Stone":
        s = {"Limestone": lambda: _in(f, "Limestone"), "Sandstone": lambda: _in(f, "Sandstone"),
             "Granite and gneiss": lambda: _in(f, "Granite", "Gneiss", "Shield granite-gneiss"),
             "Basalt and tuff": lambda: _in(f, "Basalt", "Andesite & rhyolite"),
             "Marble": lambda: _in(f, "Limestone", "Slate & schist") * _trap(elev, 300, 700, 3000, 4500) * _ramp(slope, 0.005, 0.03),
             "Slate": lambda: _in(f, "Slate & schist") * _ramp(slope, 0.0, 0.008),
             "Clay": lambda: _in(f, "Young sediment", "Shale & mudstone")}[name]()
    elif kind == "Gem":
        s = {"Diamonds": lambda: np.clip(_row(f, "Diamonds") / PROXY, 0, 1),
             "Rubies and sapphires": lambda: _in(f, "Slate & schist", "Gneiss", "Ophiolite & mélange") * _trap(elev, 800, 1500, 4500, 6000) * _ramp(slope, 0.01, 0.03),
             "Emeralds": lambda: _in(f, "Slate & schist", "Ophiolite & mélange") * _trap(elev, 900, 1500, 3500, 5000) * _ramp(slope, 0.012, 0.03) * _ramp(f["granite_near"], 0.1, 0.4),
             "Opal": lambda: _in(f, "Sandstone") * _trap(rain, -1, 0, 150, 300) * _trap(elev, 200, 400, 900, 1400),
             "Turquoise": lambda: _ramp(_row(f, "Copper"), 0.15, 0.4) * _trap(rain, -1, 0, 150, 300),
             "Amethyst": lambda: _in(f, "Basalt", "Andesite & rhyolite") * _trap(elev, 300, 600, 1800, 2800) * _ramp(slope, 0.002, 0.008),
             "Jade": lambda: _in(f, "Ophiolite & mélange", "Greenstone", "Slate & schist") * _trap(elev, 500, 1000, 3500, 5000),
             "Garnet": lambda: _in(f, "Slate & schist", "Gneiss") * _trap(elev, 200, 500, 3500, 5000) * _ramp(slope, 0.004, 0.02)}.get(name, lambda: np.zeros(elev.size))()
    else:                                                        # Reach
        bare = _ramp(elev, 100, 600)                             # (high ground is eroded: seams outcrop)
        s = {"Coal (outcrop)": lambda: np.clip(_row(f, "Coal") / 0.7, 0, 1) * bare * 1.4,
             "Bitumen": lambda: np.clip(_row(f, "Oil and gas") / 0.7, 0, 1) * bare * 1.4}.get(name, lambda: np.zeros(elev.size))()
    return PROXY * np.clip(s, 0, 1)


def _land_side(bundle, land, f: dict) -> None:
    """Extend f["resource"] and f["resource_names"] with the stone, gem and reach rows (from the bundle or the proxies),
    and add f["cover_km"], f["rock_age"] (None where the bundle has no such array)."""
    arrays, legends = bundle.manifest["arrays"], bundle.manifest["legends"]
    names = list(f["resource_names"])
    rows = [] if f["resource"] is None else [r for r in f["resource"]]
    f["resource_rows"] = rows
    f["resource_names"] = names
    # (how much granite lies near: the emerald proxy, a pegmatite's setting)
    granite = _in(f, "Granite", "Gneiss", "Shield granite-gneiss")
    f["granite_near"] = np.maximum(granite, 0.3 * _ramp(np.asarray(bundle["volcano"])[land], 0.0, 0.1))
    for key, kind, wanted in (("stone", "Stone", STONE_ROWS), ("gem", "Gem", GEM_ROWS), ("resource_reach", "Reach", REACH_ROWS)):
        have = {n: i for i, n in enumerate(legends.get(key, []))} if key in arrays else {}
        block = np.asarray(bundle[key])[:, land] if have else None
        for n in wanted:
            names.append(f"{kind}: {n}")
            rows.append(np.asarray(block[have[n]], float) if n in have else _proxy(kind, n, f))
    f["resource"] = np.array(rows)
    del f["resource_rows"]
    for key in ("cover_km", "exhum_km"):
        f[key] = np.asarray(bundle[key])[land].astype(float) if key in arrays else None
    f["rock_age"] = np.asarray(bundle["rock_age_myr"])[land].astype(float) if "rock_age_myr" in arrays else None
    f["land_side"] = "bundle" if "gem" in arrays else "proxy"


def depth_class(f: dict) -> np.ndarray:
    """0 where rock and seams lie bare (outcrop: sediment cover under 50 m), 1 under shallow cover (pits and shafts, to 400 m),
    2 under deep cover (needs deep-mining). From the bundle's `cover_km`; where it has none, from the height (high ground is eroded)."""
    cover = f["cover_km"] if f.get("cover_km") is not None else 1.0 * (1 - _ramp(f["elev"], 0, 800))
    return np.digitize(cover, (0.05, 0.4)).astype(np.int8)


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
    fx: dict = field(default_factory=dict)    # effects on the place that knows it (see TECHS)


EFFECTS = ("farm", "health", "admin", "mobility", "sea", "learning", "defence", "arms", "commerce")


def _t(id, name, age, requires=(), opens=(), hook="", note="", fx=None):
    return Tech(id, name, age, tuple(requires), tuple(opens), hook, note, dict(fx or {}))


# A good needs the ONE technology that opens it: an id match beats a path prefix, a longer prefix beats a shorter.
# With none, it is had by foraging. A technology tends to be found where the goods it opens are (a people with
# copper and wood finds smelting; one among horses finds riding): `opens` says which goods those are.
#
# GATING: a place must know EVERY technology in `requires` before it can learn one, by any means (economy.py). Nothing
# is learned by skipping a step; a place that loses a technology loses everything that rests on it.
#
# EFFECTS (`fx`): what knowing it does for the place, a small dict summed over a place's known technologies with
# diminishing returns and a cap (economy.FX_CAP):
#   farm      more from the same land (the capacity of farms and gardens)
#   health    fewer deaths in a bad year, and room to be larger
#   admin     how far a realm's rule reaches and how fast unrest fades (read by realms)
#   mobility  cheaper journeys over land (trade routes)         sea  cheaper journeys over water
#   learning  how readily the place finds more technology
#   defence   the edge of those behind walls and in the field   arms  the edge of an army (besides the best arms made)
#   commerce  how much a place's trade adds to its wealth (markets, coin, credit, guilds)
#
# INSTITUTIONS are technologies too (docs/archive/contracts-round5.md): customary-law, code-of-law, courts, bureaucracy, census,
# taxation, standing-army, civil-service, guilds, banking, universities, parliament, constitution, public-health,
# quarantine. Realms read them through economy.tix / knows (politics.py); disease reads public-health and quarantine
# through the health effect.
TECHS: list[Tech] = [
    _t("foraging", "Foraging and hunting", 0, note="everything not named below: game, fish, timber, stone, wild fruit, honey, hides, pelts, feathers, tallow, bone"),
    # ── the first age of farming ──
    _t("farming", "Farming", 1, opens=("Crops/Food/Cool grain", "Crops/Food/Warm grain", "Crops/Food/Root and tuber", "Crops/Food/Pulse",
                                       "Crops/Food/Vegetable", "Crops/Spice/Common seasoning", "Animals/Farmyard"), hook="peoples.farming"),
    _t("herding", "Herding", 1, opens=("Animals/Herd", "Animals/Fleece", "Animals/Dairy"), note="tamed stock and what it gives: cattle, sheep, goats, pigs, milk, wool"),
    _t("weaving", "Weaving", 1, ("farming",), ("Crops/Textile",), note="fibre has no use without cloth", fx={"learning": 0.02}),
    _t("pottery", "Pottery and brick", 1, opens=("clay",)),
    _t("tanning", "Tanning", 1, ("herding",), note="leather from hide"),
    _t("carpentry", "Carpentry", 1, note="planks, frames, wheels"),
    _t("tally", "Counting and tallies", 1, ("farming",), fx={"learning": 0.03, "admin": 0.01}, note="notches and knotted cords: how many sheep, how much grain"),
    _t("ard", "Ard plough", 1, ("farming", "herding"), fx={"farm": 0.08}, note="a scratching plough drawn by oxen"),
    _t("customary-law", "Customary law and moots", 1, ("farming",), fx={"admin": 0.04}, note="what the elders say was always so"),
    # ── the age of bronze ──
    _t("quarrying", "Quarrying", 2, opens=("Minerals/Stone/Dressed stone", "Minerals/Stone/Fine stone", "Minerals/Stone/Slate", "Minerals/Gem/Hardstone", "Minerals/Gem/Crystal",
                                           "Minerals/Gem/Green stone", "Minerals/Gem/Fire stone", "Minerals/Gem/Blue-green stone", "Minerals/Gem/Crystal-lined stone",
                                           "Minerals/Gem/Dark stone")),
    _t("lime-burning", "Lime-burning", 2, ("pottery",), ("lime",)),
    _t("irrigation", "Irrigation", 2, ("farming",), ("rice", "date"), hook="peoples.techniques", note="canals, floods and terraces", fx={"farm": 0.10}),
    _t("orcharding", "Orcharding and grafting", 2, ("farming",), ("Crops/Food/Fruit", "Crops/Food/Nut", "mulberry"), fx={"farm": 0.02}),
    _t("pressing", "Pressing and oil-making", 2, ("farming",), ("Crops/Oil",), note="the screw and beam press; later the cheese press and the printing press"),
    _t("brewing", "Brewing", 2, ("farming",), ("Crops/Drink/Brewing",)),
    _t("dyeing", "Dyeing", 2, ("weaving",), ("Crops/Dye", "Creatures/Insect/Dye insect", "Creatures/Insect/Resin insect", "murex")),
    _t("herbalism", "Herbalism and physic", 2, ("farming",), ("Crops/Medicine/Narcotic", "Creatures/Worm"), note="the healer's craft", fx={"health": 0.04}),
    _t("spice-growing", "Spice-growing", 2, ("orcharding",), ("Crops/Spice/Warm spice", "Crops/Spice/Island spice", "Crops/Spice/Fine spice")),
    _t("tapping", "Tapping trees", 2, opens=("incense", "latex")),
    _t("salt-making", "Salt-making", 2, ("pottery",), ("seasalt",)),
    _t("riding", "Riding and packing", 2, ("herding",), ("Animals/Mount",), fx={"mobility": 0.03}),
    _t("seafaring", "Seafaring", 2, hook="seafaring", note="ships; a prerequisite more than a source of goods", fx={"sea": 0.04}),
    _t("diving", "Diving", 2, ("seafaring",), ("Creatures/Mollusc/Pearl", "Creatures/Reef")),
    _t("delving", "Delving (deep mining)", 2, hook="mining", opens=("gold", "diamond", "gemstone", "rocksalt", "sulphur")),
    _t("smelting", "Smelting", 2, ("delving", "pottery"), ("copper", "tin", "lead", "silver")),
    _t("spellcraft", "Spellcraft", 2, hook="magic", opens=("Magical/Herb", "Magical/Crystal", "Magical/Stone", "Magical/Water", "Magical/Wood")),
    _t("charcoal", "Charcoal-burning", 2, ("pottery",), note="the fuel that smelting needs; 5 to 7 tons of wood make a ton"),
    _t("bronze-working", "Bronze-working", 2, ("smelting",), note="copper hardened with a tenth of tin", fx={"arms": 0.03}),
    _t("shipbuilding", "Shipbuilding", 2, ("carpentry", "seafaring"), fx={"sea": 0.05}),
    _t("manuring", "Manuring and composting", 2, ("farming", "herding"), fx={"farm": 0.06}, note="the dung of the stock goes back to the field"),
    _t("granaries", "Granaries", 2, ("farming", "carpentry"), fx={"farm": 0.03, "health": 0.03}, note="a bad year is survived on the good one's grain"),
    _t("beekeeping", "Beekeeping", 2, ("farming",), ("wax",), note="hives in place of robbed trees: wax in plenty"),
    _t("candlemaking", "Candles and rendering", 2, ("herding",), note="tallow and wax to light the long night", fx={"learning": 0.01}),
    _t("viticulture", "Viticulture", 2, ("orcharding", "brewing"), note="vines pruned, trained and pressed for wine"),
    _t("wells", "Wells and cisterns", 2, ("pottery",), fx={"health": 0.05}, note="clean water without a walk to the river"),
    _t("wheel", "The wheel and cart", 2, ("carpentry", "pottery"), fx={"mobility": 0.04}),
    _t("armour", "Armour", 2, ("bronze-working", "tanning"), fx={"arms": 0.04}, note="scale, leather and bronze plate"),
    _t("masonry", "Masonry", 2, ("quarrying", "lime-burning"), fx={"defence": 0.03, "health": 0.01}, note="cut stone laid in mortar"),
    _t("numerals", "Numerals and reckoning", 2, ("tally",), fx={"learning": 0.03, "admin": 0.01}),
    _t("writing", "Writing", 2, ("tally", "pottery"), fx={"learning": 0.12, "admin": 0.06}, note="marks on clay, then reed and ink: memory outside a head"),
    _t("calendar", "The calendar", 2, ("numerals", "farming"), fx={"farm": 0.04, "learning": 0.03, "admin": 0.02}, note="when to sow and when the festival falls"),
    _t("taxation", "Tribute and taxation", 2, ("customary-law", "tally"), fx={"admin": 0.08}),
    # ── the age of iron ──
    _t("plantation", "Plantation farming", 3, ("irrigation", "orcharding"), ("Crops/Drink/Leaf", "Crops/Drink/Bean", "Crops/Sweetener", "indigo", "tobacco")),
    _t("iron-working", "Iron-working", 3, ("smelting", "bronze-working"), ("iron",), fx={"arms": 0.04}),
    _t("silk-rearing", "Silk-rearing", 3, ("weaving", "orcharding"), ("silk",), note="the secret of the silkworm"),
    _t("whaling", "Whaling", 3, ("seafaring",), ("whale",)),
    _t("alchemy", "Alchemy", 3, ("pottery", "lime-burning"), ("saltpetre",), fx={"learning": 0.03}),
    _t("high-magic", "High magic", 3, ("spellcraft",), ("Magical/Beast",)),
    _t("minting", "Minting", 3, ("smelting",), note="coin: weighed, struck, trusted", fx={"admin": 0.04, "commerce": 0.06}),
    _t("glassmaking", "Glassmaking", 3, ("pottery", "lime-burning")),
    _t("papermaking", "Papermaking", 3, ("weaving",), fx={"learning": 0.05}),
    _t("enchanting", "Enchanting", 3, ("spellcraft",), note="binding a charge into made things"),
    # writing and learning
    _t("mathematics", "Mathematics", 3, ("writing", "numerals"), fx={"learning": 0.08}),
    _t("surveying", "Surveying", 3, ("mathematics",), fx={"admin": 0.02}, note="the rod, the chain and the levelling line"),
    _t("astronomy", "Astronomy", 3, ("calendar", "mathematics"), fx={"learning": 0.05}),
    _t("philosophy", "Philosophy", 3, ("writing", "mathematics"), fx={"learning": 0.10, "admin": 0.04}),
    _t("schools", "Schools and scholars", 3, ("writing", "philosophy"), fx={"learning": 0.15}),
    _t("libraries", "Libraries", 3, ("schools", "papermaking"), fx={"learning": 0.10}, note="books kept, copied and lent"),
    _t("cartography", "Maps and charts", 3, ("surveying", "writing"), fx={"mobility": 0.02, "sea": 0.02}),
    # law and government
    _t("code-of-law", "A code of laws", 3, ("customary-law", "writing"), fx={"admin": 0.12}, note="written, public and the same for a judge in any town"),
    _t("census", "Census and registers", 3, ("numerals", "taxation", "writing"), fx={"admin": 0.08}),
    _t("bureaucracy", "Bureaucracy", 3, ("code-of-law", "census"), fx={"admin": 0.20}, note="officials who answer to a ruler and not to the place"),
    _t("diplomacy", "Diplomacy", 3, ("writing", "code-of-law"), fx={"admin": 0.04, "learning": 0.02}, note="envoys, treaties and the guest-right"),
    _t("couriers", "Couriers and relay posts", 3, ("roads", "bureaucracy"), fx={"admin": 0.10, "mobility": 0.03}),
    _t("courts", "Courts and judges", 3, ("code-of-law", "taxation"), fx={"admin": 0.08, "commerce": 0.02}, note="a standing bench, fees and fines, and a contract that can be enforced"),
    _t("guilds", "Guilds and charters", 3, ("customary-law", "minting", "weaving"), fx={"commerce": 0.10, "learning": 0.02}, note="masters, journeymen and apprentices; a craft kept and taught"),
    # medicine and sanitation
    _t("medicine", "Medicine", 3, ("herbalism", "writing"), fx={"health": 0.10}, note="cases written down, remedies compared"),
    _t("aqueducts", "Aqueducts", 3, ("masonry", "surveying", "wells"), fx={"health": 0.08, "admin": 0.02}),
    _t("sewers", "Sewers and drains", 3, ("aqueducts", "pottery"), fx={"health": 0.08}),
    _t("public-baths", "Public baths", 3, ("aqueducts", "lime-burning"), fx={"health": 0.05}),
    # agriculture
    _t("harness", "Harness and the horse collar", 3, ("riding", "tanning"), fx={"mobility": 0.05, "farm": 0.02}, note="a horse that can pull without choking"),
    _t("heavy-plough", "Heavy plough", 3, ("iron-working", "ard", "harness"), fx={"farm": 0.18}, note="the iron share and mouldboard open the wet heavy soils"),
    _t("crop-rotation", "Crop rotation", 3, ("ard", "calendar", "manuring"), fx={"farm": 0.15}, note="one field in three rests; beans put the nitrogen back"),
    _t("watermill", "Watermill", 3, ("wheel", "masonry"), fx={"farm": 0.04}, note="flour, then sawn planks, fulled cloth and hammers"),
    _t("selective-breeding", "Selective breeding", 3, ("herding", "numerals"), ("merino",), fx={"farm": 0.06}, note="the best ram to the best ewes, and a record of whose lambs"),
    _t("drainage", "Drainage and dykes", 3, ("irrigation", "surveying"), fx={"farm": 0.08}),
    _t("canal-irrigation", "Irrigation canals", 3, ("irrigation", "surveying", "masonry"), fx={"farm": 0.10}),
    # transport
    _t("roads", "Roads", 3, ("wheel", "surveying", "quarrying"), fx={"mobility": 0.15}),
    _t("bridges", "Bridges", 3, ("carpentry", "masonry"), fx={"mobility": 0.06}),
    _t("rigging", "Rigging and sails", 3, ("shipbuilding", "weaving"), fx={"sea": 0.08}),
    # building and war
    _t("arches", "Arches and vaults", 3, ("masonry",), note="a span of stone that holds itself up"),
    _t("engineering", "Engineering", 3, ("arches", "mathematics", "surveying"), fx={"defence": 0.02, "admin": 0.02}),
    _t("fortification", "Fortification", 3, ("masonry", "arches"), fx={"defence": 0.15}, note="curtain walls, towers and gates"),
    _t("siege-engines", "Siege engines", 3, ("engineering",), fx={"arms": 0.05}, note="rams, towers, catapults"),
    _t("standing-army", "Standing army", 3, ("bureaucracy", "iron-working", "taxation"), fx={"arms": 0.10, "defence": 0.08}, note="paid soldiers who are not also farmers"),
    # ── the age of steel ──
    _t("blast-furnace", "Blast furnace", 4, ("iron-working",), ("pgm", "nickel")),
    _t("arcane-smithing", "Arcane smithing", 4, ("spellcraft", "iron-working"), ("Magical/Metal",)),
    _t("deep-mining", "Deep mining", 4, ("delving", "engineering"), ("coal",), note="shafts below the water table, drained and timbered, the ore or coal wound up from a hundred fathoms"),
    _t("steelmaking", "Steelmaking", 4, ("iron-working", "charcoal"), note="the narrow middle between brittle and soft", fx={"arms": 0.06}),
    _t("printing", "Printing", 4, ("papermaking", "writing", "pressing"), fx={"learning": 0.15}, note="movable type: a book is no longer a year's work"),
    _t("optics", "Optics and lenses", 4, ("glassmaking", "mathematics"), fx={"learning": 0.05}),
    _t("natural-philosophy", "Natural philosophy", 4, ("philosophy", "astronomy", "mathematics"), fx={"learning": 0.12}),
    _t("clockwork", "Clockwork", 4, ("mathematics", "iron-working"), fx={"learning": 0.04, "admin": 0.02}),
    _t("banking", "Banking and credit", 4, ("minting", "mathematics", "code-of-law"), fx={"admin": 0.06, "commerce": 0.15}, note="loans, bills of exchange, trust over distance"),
    _t("civil-service", "Civil service", 4, ("bureaucracy", "schools"), fx={"admin": 0.20}, note="posts won by learning, not birth"),
    _t("universities", "Universities", 4, ("schools", "libraries", "courts"), fx={"learning": 0.18, "admin": 0.02}, note="a chartered body of masters and students; law, physic and the arts"),
    _t("parliament", "Parliament and estates", 4, ("courts", "taxation", "guilds"), fx={"admin": 0.10, "commerce": 0.03}, note="no tax without the estates' consent"),
    _t("public-health", "Public health", 4, ("sanitation", "bureaucracy", "census"), fx={"health": 0.15}, note="boards of health, the registers of the dead, the wells kept clean by order"),
    _t("hospitals", "Hospitals", 4, ("medicine", "bureaucracy"), fx={"health": 0.12}),
    _t("quarantine", "Quarantine", 4, ("medicine", "code-of-law", "census"), fx={"health": 0.10}, note="a pestilence stopped at the gate"),
    _t("apothecary", "Apothecaries", 4, ("medicine", "alchemy"), fx={"health": 0.06}),
    _t("sanitation", "Sanitation", 4, ("wells", "aqueducts", "sewers"), fx={"health": 0.20}, note="clean water in, waste out, and the two never meet"),
    _t("windmill", "Windmill", 4, ("watermill", "weaving"), fx={"farm": 0.03}),
    _t("fertiliser", "Fertiliser", 4, ("manuring", "alchemy"), ("guano",), fx={"farm": 0.15}, note="bone-meal, saltpetre-lime and the guano of the dry coasts"),
    _t("canals", "Canals and locks", 4, ("engineering", "canal-irrigation"), fx={"mobility": 0.12}),
    _t("carriage", "Carriages", 4, ("wheel", "harness", "iron-working"), fx={"mobility": 0.06}),
    _t("compass", "The lodestone compass", 4, ("iron-working", "astronomy"), fx={"sea": 0.05}),
    _t("navigation", "Navigation", 4, ("cartography", "compass", "astronomy"), fx={"sea": 0.10}, note="latitude by the star, a heading by the needle"),
    _t("full-rigged-ship", "Full-rigged ships", 4, ("rigging", "navigation"), fx={"sea": 0.12}),
    _t("castles", "Castles", 4, ("fortification", "engineering"), fx={"defence": 0.15}),
    _t("gunpowder", "Fire-powder", 4, ("alchemy", "charcoal"), fx={"arms": 0.05}, note="saltpetre, sulphur and charcoal: a fantasy people keep it as a craft secret"),
    _t("drill", "Drill and discipline", 4, ("standing-army", "steelmaking"), fx={"arms": 0.08, "defence": 0.06}),
    # ── the age of industry ──
    _t("electrolysis", "Electrolysis", 5, ("blast-furnace",), ("aluminium",)),
    _t("drilling", "Deep drilling", 5, ("blast-furnace",), ("oil",)),
    _t("scientific-method", "The scientific method", 5, ("natural-philosophy", "printing", "optics"), fx={"learning": 0.30}, note="hypothesis, experiment, publication"),
    _t("microscopy", "Microscopy", 5, ("optics", "natural-philosophy"), fx={"learning": 0.04}),
    _t("germ-theory", "Germ theory", 5, ("microscopy", "medicine", "sanitation"), fx={"health": 0.30}, note="the unseen cause of fevers, known at last"),
    _t("public-finance", "Public finance", 5, ("banking", "civil-service"), fx={"admin": 0.15, "commerce": 0.05}, note="a treasury, a budget and a public debt"),
    _t("constitution", "A written constitution", 5, ("parliament", "printing", "civil-service"), fx={"admin": 0.15}, note="the ruler's power written down and bounded"),
    _t("steam-power", "Steam power", 5, ("blast-furnace", "engineering"), fx={"farm": 0.03}),
    _t("railways", "Railways", 5, ("steam-power", "roads"), fx={"mobility": 0.35}),
    _t("cannon", "Cannon and firearms", 5, ("gunpowder", "blast-furnace"), fx={"arms": 0.15}),
    _t("telegraph", "The telegraph", 5, ("electrolysis", "couriers"), fx={"admin": 0.12, "learning": 0.05}),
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
            ("Crops", "farming"), ("Animals/Herd", "farming"), ("Animals/Farmyard", "farming"),
            ("Animals/Fleece", "farming"), ("Animals/Dairy", "farming"))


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
