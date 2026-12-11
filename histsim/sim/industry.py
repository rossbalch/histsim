"""Industry: processed goods made from the raw commodity tree, and where in the world they can be made.

Contract: docs/reference/economy-design.md. A recipe turns inputs (raw goods from commodities.TREE, earlier recipes, or FUEL)
into a made good with a technology (commodities.TECHS), a value class, bulk and perishability. A place can make a good
when its people know the technology and can lay hands on every input (its own land's, or carried to it along the
trade routes, which is where bulk and perishability bite). An input may be a tuple of alternatives ("linen" or "wool").
FUEL stands for the best fuel to hand: firewood, charcoal, peat or coal. Metal and glass need it, and fuel is bulky,
so smelting goes to the wood, not the town (the Grainbound's point about iron: the forest caps the furnace).

Recipes are listed so that every input comes before the recipe that uses it; the economy relies on that order.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import commodities as K

FUEL = "FUEL"
FUELS = ("firewood", "charcoal", "peat", "outcrop_coal", "coal")


@dataclass(frozen=True)
class Recipe:
    id: str
    name: str
    path: str                 # "Made/Cloth/Linen"
    tech: str
    inputs: tuple             # ids, or tuples of ids (any one), or "FUEL"
    value: int
    bulk: float
    perishable: float
    arms: float = 0.0         # what it adds to an army that has it (the metal staircase); 0 for most
    note: str = ""


def _r(id, name, path, tech, inputs, value, bulk=0.3, perishable=0.0, arms=0.0, note=""):
    return Recipe(id, name, path, tech, tuple(inputs), value, bulk, perishable, arms, note)


RECIPES: list[Recipe] = [
    # Cloth and fleece
    _r("linen", "Linen cloth", "Made/Cloth/Plain cloth", "weaving", ["flax"], 2, 0.3),
    _r("woolcloth", "Woollen cloth", "Made/Cloth/Plain cloth", "weaving", ["wool"], 2, 0.4),
    _r("felt", "Felt", "Made/Cloth/Felt", "weaving", [("wool", "goathair", "camelhair")], 2, 0.4, note="no loom: wet, beaten fleece; the tent, the hat and the boot of the steppe"),
    _r("cottoncloth", "Cotton cloth", "Made/Cloth/Plain cloth", "weaving", ["cotton"], 3, 0.3),
    _r("mohair", "Mohair and camlet", "Made/Cloth/Fine cloth", "weaving", [("goathair", "camelhair", "alpacawool")], 3, 0.3),
    _r("finewoolcloth", "Fine woollen cloth", "Made/Cloth/Fine cloth", "weaving", [("merino", "alpacawool")], 4, 0.3),
    _r("silkcloth", "Silk cloth", "Made/Cloth/Fine cloth", "silk-rearing", ["silk"], 5, 0.05),
    _r("rope", "Rope and cordage", "Made/Cloth/Cordage", "weaving", ["hemp"], 2, 0.5),
    _r("sailcloth", "Sailcloth", "Made/Cloth/Cordage", "weaving", ["hemp", ("flax", "cotton")], 2, 0.4),
    _r("dyedcloth", "Dyed cloth", "Made/Cloth/Fine cloth", "dyeing",
       [("linen", "woolcloth", "cottoncloth"), ("woad", "madder", "indigo", "cochineal", "kermes", "murex", "lac")], 4, 0.3),
    _r("leather", "Tanned leather", "Made/Hide/Leather goods", "tanning", ["hides", "tanbark"], 3, 0.5),
    _r("furs", "Fur garments", "Made/Hide/Fur garments", "tanning", [("fur", "beaver", "fox", "sable", "ermine", "bear", "seal")], 4, 0.2,
       note="cloak, hat and lining: the cold's luxury, and the fine furs a rank's mark"),
    _r("saddlery", "Saddles and harness", "Made/Hide/Leather goods", "harness", ["leather", "rope"], 3, 0.4),
    # Food and drink
    _r("wine", "Wine", "Made/Food/Drink", "viticulture", ["grape"], 3, 0.6, 0.1),
    _r("beer", "Beer and ale", "Made/Food/Drink", "brewing", [("barley", "wheat", "rye")], 2, 0.6, 0.4),
    _r("oliveoil", "Olive oil", "Made/Food/Oil", "pressing", ["olive"], 3, 0.5, 0.05),
    _r("cheese", "Cheese and butter", "Made/Food/Dairy", "pressing", ["milk"], 2, 0.4, 0.3,
       note="the press and the cellar make a day's milk a year's food"),
    _r("flour", "Milled flour", "Made/Food/Milled", "watermill", [("wheat", "barley", "rye", "millet", "maize")], 2, 0.5, 0.1,
       note="the mill-race grinds what the quern could not keep up with"),
    _r("saltfish", "Salted and dried fish", "Made/Food/Preserved", "salt-making", ["fish", ("seasalt", "rocksalt")], 2, 0.5, 0.1,
       note="the way a sea's food reaches the inland"),
    # Fuel and materials
    _r("charcoal", "Charcoal", "Made/Fuel/Charcoal", "charcoal", [("timber", "firewood")], 2, 0.9, 0.0,
       note="brittle to cart, so it is made where the trees are"),
    _r("candles", "Candles", "Made/Material/Light", "candlemaking", [("tallow", "wax")], 2, 0.2, 0.0, note="a hall that can work after dark"),
    _r("soap", "Soap", "Made/Material/Soap", "candlemaking", ["tallow", ("firewood", "kelp", "oliveoil")], 2, 0.3),
    _r("planks", "Planks and beams", "Made/Material/Wood", "carpentry", ["timber"], 2, 1.0),
    _r("bricks", "Bricks and tile", "Made/Material/Ceramic", "pottery", ["clay", FUEL], 1, 1.0),
    _r("pottery", "Pottery", "Made/Material/Ceramic", "pottery", ["clay", FUEL], 2, 0.6),
    _r("glass", "Glass", "Made/Material/Glass", "glassmaking", ["quartz", "lime", FUEL], 4, 0.4),
    _r("paper", "Paper and vellum", "Made/Material/Paper", "papermaking", [("flax", "papyrus", "reed", "hides")], 3, 0.1),
    _r("ink", "Pens and ink", "Made/Learning/Ink", "writing", ["feathers", "tanbark"], 2, 0.1, note="quill and oak-gall ink"),
    _r("scroll", "Scrolls and tablets", "Made/Learning/Writing", "writing", [("papyrus", "hides", "paper", "clay"), "ink"], 3, 0.2),
    _r("book", "Books", "Made/Learning/Writing", "libraries", ["paper", "ink", "leather"], 4, 0.3, note="copied by hand: a farm's price"),
    _r("printedbook", "Printed books", "Made/Learning/Writing", "printing", ["paper", "ink", "lead"], 3, 0.3, note="type cast in lead: the price falls tenfold"),
    _r("charts", "Charts and maps", "Made/Learning/Writing", "cartography", [("paper", "scroll"), "ink"], 4, 0.1),
    _r("lenses", "Lenses and spectacles", "Made/Learning/Optics", "optics", ["glass"], 4, 0.1),
    # Masonry (the land side: dressed stone by the rock a place has; docs/reference/land-side.md)
    _r("cutstone", "Cut stone and ashlar", "Made/Material/Masonry", "masonry", [("granite", "sandstone", "limestone", "basalt", "marble")], 2, 1.0,
       note="blocks dressed square and laid in lime: the wall, the temple and the bridge pier"),
    _r("fortwork", "Walls, towers and gatehouses", "Made/Material/Masonry", "fortification", ["cutstone", "lime"], 3, 1.0,
       note="the stone a town needs before it can be held; only where good stone and lime are both to hand"),
    _r("roofslate", "Roofing slate and flags", "Made/Material/Masonry", "quarrying", ["slate"], 2, 1.0),
    # Metals
    _r("ironware", "Wrought iron", "Made/Metal/Iron", "iron-working", ["iron", FUEL], 3, 0.8),
    _r("bronze", "Bronze", "Made/Metal/Bronze", "bronze-working", ["copper", "tin", FUEL], 4, 0.7,
       note="a tenth tin: and tin lies where copper does not"),
    _r("steel", "Steel", "Made/Metal/Steel", "steelmaking", ["ironware", FUEL, "charcoal"], 4, 0.6),
    _r("coin", "Coin", "Made/Metal/Coin", "minting", [("silver", "gold", "copper")], 5, 0.02),
    _r("jewellery", "Jewellery", "Made/Metal/Jewellery", "smelting",
       [("gold", "silver"), ("gemstone", "pearl", "coral", "jade", "diamond", "quartz")], 5, 0.02),
    _r("tools_bronze", "Bronze tools", "Made/Tool/Tools", "bronze-working", ["bronze", "planks"], 3, 0.5),
    _r("tools_iron", "Iron tools and plough-shares", "Made/Tool/Tools", "iron-working", ["ironware", "planks"], 3, 0.6,
       note="the iron share that opens the heavy soils"),
    _r("plough", "Heavy ploughs", "Made/Tool/Tools", "heavy-plough", ["ironware", "planks"], 3, 0.8),
    _r("clock", "Clocks", "Made/Tool/Instrument", "clockwork", [("bronze", "ironware"), "planks"], 5, 0.2, note="the hours counted by wheel and weight"),
    _r("engine", "Steam engines", "Made/Tool/Engine", "steam-power", ["steel", "coal"], 5, 0.8),
    _r("cart", "Carts and wagons", "Made/Vehicle/Cart", "wheel", ["planks", "rope"], 3, 1.0),
    _r("carriage", "Carriages", "Made/Vehicle/Cart", "carriage", ["planks", "leather", "ironware"], 4, 1.0),
    _r("siegeworks", "Siege towers and engines", "Made/Arms/Siege", "siege-engines", ["planks", "rope"], 3, 1.0),
    _r("arms_bronze", "Bronze arms", "Made/Arms/Arms", "bronze-working", ["bronze", "leather"], 4, 0.5, arms=0.35,
       note="too dear to hand out: war for the rich"),
    _r("arms_iron", "Iron arms", "Made/Arms/Arms", "iron-working", ["ironware", "leather"], 3, 0.6, arms=0.6,
       note="cheap enough for the many: the levy"),
    _r("arms_steel", "Steel arms", "Made/Arms/Arms", "steelmaking", ["steel", "leather"], 4, 0.5, arms=0.9),
    _r("ship", "Ships", "Made/Vessel/Ship", "shipbuilding", ["planks", "sailcloth", "rope", ("resin", "peat")], 4, 1.0),
    _r("oceanship", "Full-rigged ships", "Made/Vessel/Ship", "full-rigged-ship", ["planks", "sailcloth", "rope", ("resin", "peat"), "ironware"], 5, 1.0),
    # Luxury and chemistry
    _r("perfume", "Perfume and unguents", "Made/Luxury/Scent", "alchemy", [("incense", "vanilla", "cinnamon"), "oliveoil"], 5, 0.05),
    _r("medicines", "Medicines and salves", "Made/Luxury/Medicine", "apothecary", [("poppy", "leech", "honey", "herbs"), "glass"], 4, 0.1, 0.2),
    _r("powder", "Fire-powder", "Made/Arms/Powder", "gunpowder", ["saltpetre", "sulphur", "charcoal"], 4, 0.5),
    _r("firearms", "Cannon and muskets", "Made/Arms/Arms", "cannon", ["steel", "powder"], 5, 0.7, arms=1.0,
       note="the levy of the late age: cheap to train, hard to stop"),
    # Magic
    _r("potion", "Potions and tinctures", "Made/Magic/Potion", "alchemy",
       [("moonbloom", "lifeleaf", "dreamroot", "fireblossom", "frostlotus", "sunpetal", "bloodvine"), "glass"], 5, 0.1, 0.2),
    _r("wardlamp", "Ward-lamps", "Made/Magic/Light", "enchanting", [("ley", "starstone", "emberglass"), "glass"], 5, 0.2),
    _r("enchanted", "Enchanted blades", "Made/Magic/Arms", "arcane-smithing", ["steel", ("ley", "moonsilver", "deepsteel", "starmetal")], 5, 0.4,
       arms=1.1),
    _r("wyrmarmour", "Wyrm-scale armour", "Made/Magic/Arms", "arcane-smithing", ["arms_steel", ("dragonbone", "wyrmscale")], 5, 0.5,
       arms=1.3),
]

BY_ID = {r.id: r for r in RECIPES}
ORDER = {r.id: i for i, r in enumerate(RECIPES)}


def of_tech(tech: str) -> list[Recipe]:
    return [r for r in RECIPES if r.tech == tech]
