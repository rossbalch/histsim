"""The tables culture.py works from: dyes, cloth, cuts, patterns, headgear, hair, ornament and face paint, and the
charges, tinctures and divisions of emblems. Each choice of dress has a fit to what a people's land and means offer
(a function of their setting, culture.Setting, all 0 to 1) and the plain words that describe it.

Nothing here is drawn from a real people's costume, and nothing depends on a language's founding sound. Charges are
drawn from the meanings of words the history records (names of realms, rulers and what faiths worship) and from the
land; none is a cross, crescent or other real religious, political or national sign.
"""

from __future__ import annotations

# ── dyes: name -> (colour, rare, how it is had) ──
# rare dyes are costly: ordinary cloth takes them only where people are rich, fine cloth where they are at hand or
# can be bought
DYES = {
    "undyed": ("#d6cab0", False, "the plain colour of the cloth"),
    "ochre": ("#b07a3a", False, "earth ochre"),
    "bark brown": ("#6e4b30", False, "bark and nutshell"),
    "root red": ("#a63a2c", False, "a red dye from roots"),
    "leaf blue": ("#41618d", False, "a blue dye from leaves"),
    "deep blue": ("#24355f", False, "a deep blue from the leaves of hot lands"),
    "weed yellow": ("#c7a234", False, "a yellow dye from weeds"),
    "lichen violet": ("#76507a", False, "lichen scraped from rocks"),
    "gall black": ("#2b2723", False, "oak galls and iron"),
    "leaf green": ("#4e7a3c", False, "blue dyed over yellow"),
    "sea purple": ("#5c1e4b", True, "sea snails, a few drops a shell"),
    "insect crimson": ("#b3173c", True, "dried scale insects"),
    "flower saffron": ("#df8a1e", True, "the threads of a flower"),
}
DYE_NAMES = tuple(DYES)
# how much of each a people's land gives (s: culture.Setting); leaf green, dyed over, follows from blue and yellow
DYE_GROWS = {
    "undyed": lambda s: 1.0,
    "ochre": lambda s: 0.55 + 0.35 * s.dry,
    "bark brown": lambda s: s.forest,
    "root red": lambda s: s.farm * (1 - s.cold) * (0.4 + 0.6 * max(s.mild, s.hot)),
    "leaf blue": lambda s: s.farm * max(s.cool, s.mild) * (1 - s.hot),
    "deep blue": lambda s: s.farm * s.hot * (0.4 + 0.6 * s.wet),
    "weed yellow": lambda s: 0.8 * max(s.cool, s.mild) * (1 - 0.5 * s.dry),
    "lichen violet": lambda s: (0.6 * s.cold + 0.5 * s.coast) * (1 - s.hot),
    "gall black": lambda s: s.iron * min(1.0, s.forest + 0.3),
    "sea purple": lambda s: s.coast * max(s.mild, s.hot),
    "insect crimson": lambda s: s.hot * (1 - 0.7 * s.wet),
    "flower saffron": lambda s: s.farm * max(s.mild, s.hot) * s.dry,
}

# ── cloth: name -> (fit, woven, words) ──
MATERIALS = {
    "fur": (lambda s: 0.95 * s.cold + 0.25 * s.cool * s.forage, False, "furs"),
    "hide": (lambda s: 0.5 * s.forage + 0.3 * s.herd + 0.2 * s.cool, False, "worked hide"),
    "wool": (lambda s: 1.2 * s.herd * (1 - 0.7 * s.hot) + 0.1, True, "wool"),
    "felt": (lambda s: 1.1 * s.herd * max(s.dry, s.cold), False, "felt"),
    "linen": (lambda s: s.till * (1 - 0.8 * s.hot) * (1 - 0.5 * s.dry) + 0.05, True, "linen"),
    "cotton": (lambda s: 1.2 * s.till * max(s.hot, 0.5 * s.mild), True, "cotton"),
    "bark cloth": (lambda s: s.forest * s.hot * (0.9 * s.forage + 0.4 * s.till), False, "beaten bark cloth"),
}

# ── the body garment (what a portrait shows of it: neck, shoulders, chest) ──
CUTS = {
    "tunic": (lambda s: 0.45 + 0.35 * s.mild + 0.3 * s.cool - 0.25 * s.hot - 0.3 * s.cold, "a tunic with a round neck"),
    "wrap": (lambda s: 0.85 * s.hot + 0.25 * s.mild - s.cold, "a length of cloth wrapped about the body and over one shoulder"),
    "robe": (lambda s: 0.9 * s.hot * s.dry + 0.3 * s.mild + 0.15 * s.wealth, "a long robe slit at the neck"),
    "crossed": (lambda s: 0.45 * s.cool + 0.45 * s.mild + 0.2 * s.craft, "a coat crossed over at the front"),
    "poncho": (lambda s: 0.7 * s.herd + 0.3 * s.cool + 0.4 * s.high - 0.3 * s.hot, "a broad cloth with a hole for the head"),
    "laced": (lambda s: 0.55 * s.cool + 0.3 * s.cold + 0.2 * s.forage, "a shirt laced at the front"),
    "collared": (lambda s: 0.4 * s.cool + 0.45 * s.cold + 0.3 * s.craft - 0.4 * s.hot, "a coat with a standing collar"),
    "parka": (lambda s: 1.1 * s.cold - 0.2 * s.mild, "a hooded coat trimmed with fur"),
    "mantle": (lambda s: s.hot * (0.5 + 0.8 * s.wet) - 0.6 * s.cold, "little but a short cape or collar over bare shoulders"),
    "cloak": (lambda s: 0.45 * s.cool + 0.4 * s.wet * (1 - s.hot) + 0.25 * s.cold, "a cloak pinned at the shoulder"),
}
CUT_NAMES = tuple(CUTS)
FUR_CUTS = {"parka"}                    # (need furs or hide to hand)

# ── cloth patterns: name -> (fit, words); `woven` is the share of the cloth woven on a loom ──
PATTERNS = {
    "plain": (lambda s, woven: 0.55, "plain cloth"),
    "border": (lambda s, woven: 0.4 + 0.3 * s.craft, "plain cloth with a woven border"),
    "bands": (lambda s, woven: 0.25 + 0.35 * woven, "cloth banded across"),
    "stripes": (lambda s, woven: 0.6 * woven, "striped cloth"),
    "checks": (lambda s, woven: 0.9 * woven * s.craft * (0.6 + 0.6 * s.herd), "cloth woven in checks"),
    "dots": (lambda s, woven: 0.3 + 0.35 * (1 - woven), "dotted cloth"),
    "zigzag": (lambda s, woven: 0.1 + 0.7 * woven * s.craft, "cloth with a band of zigzags"),
    "chevrons": (lambda s, woven: 0.6 * woven * s.craft, "cloth woven in chevrons"),
    "lozenges": (lambda s, woven: 0.8 * woven * s.craft ** 2, "cloth woven in lozenges"),
}
PATTERN_NAMES = tuple(PATTERNS)

# ── headgear: name -> (fit, words) ──
HEADGEAR = {
    "none": (lambda s: 0.5 + 0.3 * s.mild - 0.5 * s.cold - 0.3 * s.hot * s.dry, "nothing on their heads"),
    "cap": (lambda s: 0.15 + 0.6 * s.cool, "soft caps"),
    "brimmed hat": (lambda s: 0.05 + 0.8 * s.till * max(s.hot, s.wet), "broad-brimmed hats"),
    "headcloth": (lambda s: 0.2 * s.hot + 0.9 * s.hot * s.dry, "cloths over the head against the sun"),
    "wound cloth": (lambda s: 0.55 * s.hot + 0.3 * s.dry + 0.1 * s.craft, "cloth wound about the head"),
    "hood": (lambda s: 0.6 * s.cold + 0.6 * s.wet * s.cool, "hoods"),
    "fur hat": (lambda s: 0.9 * s.cold + 0.1 * s.cool, "fur hats"),
    "headband": (lambda s: 0.3 + 0.2 * s.forage + 0.2 * s.mild, "bands about the brow"),
}
FINE_HEADGEAR = {
    "none": (lambda s: 0.45, "nothing on their heads"),
    "circlet": (lambda s: 0.2 + 0.7 * s.metal, "a circlet of metal"),
    "tall hat": (lambda s: 0.15 + 0.45 * s.craft + 0.2 * s.cool, "a tall hat"),
    "plumes": (lambda s: 0.1 + 0.6 * s.forest, "a band with plumes set at one side"),
    "headcloth": (lambda s: 0.1 + 0.8 * s.hot * s.dry, "a fine cloth over the head"),
    "wound cloth": (lambda s: 0.1 + 0.6 * s.hot, "fine cloth wound about the head"),
    "fur hat": (lambda s: 0.85 * s.cold, "a hat of fine fur"),
}
WHO = ("all", "women", "men")
WHO_WEIGHTS = (0.6, 0.25, 0.15)

# hairstyles a custom may favour (portraits.STYLES, less "wrapped", which is headgear), with how hot lands lean
HAIR = {"cropped": 0.0, "short": 0.0, "swept": -0.1, "shaved": 0.3, "long": -0.2, "bob": 0.0, "braids": 0.0,
        "bun": 0.0, "topknot": 0.1, "round": 0.1, "locs": 0.1, "tail": 0.0, "cornrows": 0.1, "parted": 0.0}
HAIR_NAMES = tuple(HAIR)
HAIR_WORDS = {"cropped": "cropped close", "short": "short", "swept": "swept to one side", "shaved": "shaved",
              "long": "long and loose", "bob": "cut level at the jaw", "braids": "in braids", "bun": "in a bun",
              "topknot": "in a knot on top", "round": "full and round", "locs": "in locks", "tail": "tied in a tail",
              "cornrows": "braided close to the head", "parted": "parted and combed"}
HAIR_SEX = {"cropped": "b", "short": "m", "swept": "m", "shaved": "m", "long": "f", "bob": "f", "braids": "f",
            "bun": "f", "topknot": "b", "round": "b", "locs": "b", "tail": "b", "cornrows": "b", "parted": "b"}
BEARDS = {"full": (lambda s: 0.45 + 0.2 * s.cold, "full beards"),
          "trimmed": (lambda s: 0.4 + 0.2 * s.craft, "trimmed beards"),
          "shaven": (lambda s: 0.1 + 0.6 * s.blade, "shaven chins"),
          "free": (lambda s: 0.4, "beards as they please")}

# ── ornament and fastening ──
ORNAMENTS = {"none": (lambda s: 0.45, "little ornament"),
             "earrings": (lambda s: 0.45, "earrings"),
             "beads": (lambda s: 0.35 + 0.3 * s.coast, "strings of beads"),
             "neck ring": (lambda s: 0.1 + 0.6 * s.metal, "neck rings"),
             "hair ornaments": (lambda s: 0.35, "pins and beads in the hair")}
# what ornament and fastening are made of, the finest first: name -> (colour, what must be to hand or bought)
METALS = {"gold": ("#d6ae45", ("gold",)), "silver": ("#c8ccd2", ("silver",)),
          "bronze": ("#a77f3a", ("copper", "tin")), "copper": ("#b4683a", ("copper",)), "iron": ("#77756f", ("iron",)),
          "bone": ("#ece2c8", ())}
METAL_NAMES = tuple(METALS)
# fastenings and the cuts they go with
FASTENINGS = {"pin": ("a pin at the shoulder", {"wrap", "cloak", "tunic", "poncho", "mantle"}),
              "sash": ("a sash", {"robe", "crossed", "wrap", "tunic"}),
              "toggles": ("toggles", {"parka", "collared", "laced", "cloak", "crossed"}),
              "laces": ("laces", {"laced", "tunic", "collared"}),
              "belt": ("a belt", {"tunic", "robe", "poncho", "parka", "laced"}),
              "knot": ("a knot", {"wrap", "mantle", "poncho"})}

# ── face paint: name -> (fit, words) ──
PAINT = {"none": (lambda s: 1.0, "no paint"),
         "cheek bars": (lambda s: 0.12 + 0.25 * s.hot + 0.15 * s.forage - 0.1 * s.cold, "bars painted on the cheeks"),
         "dotted cheeks": (lambda s: 0.1 + 0.2 * s.hot + 0.15 * s.forage, "dots painted under the eyes"),
         "lined eyes": (lambda s: 0.1 + 0.45 * s.hot * s.dry, "dark lines about the eyes against the glare"),
         "ochre cheeks": (lambda s: 0.12 + 0.2 * s.dry + 0.1 * s.forage, "ochre rubbed on the cheeks"),
         "brow dots": (lambda s: 0.08 + 0.15 * s.mild + 0.1 * s.hot, "a row of dots across the brow")}
PAINT_WHO = ("all", "notables", "women", "men")
PAINT_WHO_WEIGHTS = (0.35, 0.35, 0.15, 0.15)
PAINT_COLOURS = {"ochre cheeks": "#b5562a", "lined eyes": "#231a14"}       # others take the dress's accent

# fine dress: the cut notables wear
FINE_CUTS = {"robe": (lambda s: 0.5 + 0.3 * s.hot + 0.2 * s.wealth, "long robes"),
             "cloak": (lambda s: 0.4 + 0.4 * s.cool + 0.3 * s.wet, "cloaks over their tunics"),
             "collared": (lambda s: 0.3 + 0.4 * s.cool + 0.3 * s.cold, "coats with standing collars"),
             "crossed": (lambda s: 0.35 + 0.3 * s.mild + 0.2 * s.craft, "coats crossed over at the front"),
             "mantle": (lambda s: 0.6 * s.hot * s.wet + 0.1, "broad collars of beads over bare shoulders"),
             "parka": (lambda s: 0.9 * s.cold, "coats of fine fur")}

# ── climates, as dress describes the land ──
def climate_word(s) -> str:
    if s.cold > 0.5:
        return "cold"
    if s.hot > 0.5:
        return "hot, dry" if s.dry > 0.4 else "hot, wet" if s.wet > 0.3 else "hot"
    if s.cool > max(s.mild, 0.3):
        return "cool"
    return "mild"


# ── emblems ──
# tinctures: the dyes, with gold and silver for charges (the threads and paints of banners)
TINCTURES = {"gold": "#d9a92e", "silver": "#eeeae0", **{name: colour for name, (colour, _, _) in DYES.items()
                                                         if name not in ("undyed",)}, "white": "#efe9dc"}
PLAIN_COLOUR = {"root red": "red", "deep blue": "dark blue", "leaf blue": "blue", "gall black": "black",
                "leaf green": "green", "weed yellow": "yellow", "sea purple": "purple", "insect crimson": "crimson",
                "flower saffron": "saffron", "lichen violet": "violet", "bark brown": "brown", "undyed": "white"}
COLOUR_WORDS = {"red": "root red", "white": "white", "black": "gall black", "green": "leaf green", "yellow": "weed yellow"}
# a meaning (a word of a name or of what a faith worships) -> the charge that shows it
MEANING_CHARGE = {
    "fire": "flame", "warm": "flame", "smoke": "flame", "burn": "flame", "ash": "burning peak", "stone": "standing stone",
    "wind": "gusts", "sun": "sun", "day": "sun", "dry": "sun", "moon": "full moon", "star": "stars", "sky": "stars",
    "night": "stars", "horn": "horn", "bird": "bird", "feather": "bird", "dog": "hound", "snake": "snake", "fish": "fish",
    "tree": "tree", "forest": "tree", "flower": "flower", "bone": "bone", "blood": "drop", "heart": "heart",
    "hand": "hand", "eye": "eye", "river": "river", "water": "river", "mountain": "peaks", "salt": "salt",
    "ice": "snow crystal", "snow": "snow crystal", "cold": "snow crystal", "rain": "rain", "cloud": "cloud",
    "seed": "sheaf", "sharp": "spearhead", "heavy": "hammer", "far": "arrow", "round": "ring", "home": "tower",
    "sea": "waves", "earth": "furrows", "island": "island",
}
CHARGE_WORDS = {
    "flame": "a flame", "burning peak": "a burning peak", "standing stone": "a standing stone", "gusts": "three gusts of wind",
    "sun": "a rayed sun", "full moon": "a full moon", "stars": "a cluster of stars", "horn": "a horn", "bird": "a bird",
    "hound": "a hound", "snake": "a snake", "fish": "a fish", "tree": "a tree", "flower": "a flower", "bone": "a bone",
    "drop": "a drop of blood", "heart": "a heart", "hand": "an open hand", "eye": "an eye", "river": "a wavy band",
    "peaks": "three peaks", "salt": "salt crystals", "snow crystal": "a snow crystal", "rain": "a cloud raining",
    "cloud": "a cloud", "sheaf": "a sheaf of grain", "spearhead": "a spearhead", "hammer": "a hammer", "arrow": "an arrow",
    "ring": "a ring", "tower": "a tower", "waves": "waves", "furrows": "furrows", "island": "an island",
    "broken chain": "a broken chain", "reeds": "reeds", "ship": "a ship",
}
# the land at a realm's first seat -> a charge, and the words for it
LAND_CHARGES = (("volcano", "burning peak", "the fire mountain near"), ("mountain", "peaks", "the mountains about"),
                ("coast", "waves", "the sea by"), ("river", "river", "the river at"), ("marsh", "reeds", "the marshes of"),
                ("forest", "tree", "the forests about"), ("snow", "snow crystal", "the snows about"),
                ("dry", "sun", "the dry lands about"), ("herding", "horn", "the herds of"), ("plain", "sheaf", "the fields of"))
# a realm name's noun -> how the field is parted
NOUN_DIVISION = {"valley": "chevron", "hill": "mount", "field": "furrows", "earth": "furrows", "sea": "waves",
                 "shore": "waves", "island": "waves"}
DIVISIONS = ("plain", "per pale", "per fess", "per bend", "chevron", "mount", "furrows", "waves")
DIVISION_WORDS = {"per pale": "parted down the middle", "per fess": "parted across", "per bend": "parted slantwise",
                  "chevron": "parted like a valley", "mount": "with a hill below", "furrows": "with furrowed ground below",
                  "waves": "with waves below"}
# a faith's sign: what it worships -> (charge, field, charge colour)
FAITH_COLOURS = {"flame": ("root red", "gold"), "burning peak": ("gall black", "flower saffron"),
                 "full moon": ("deep blue", "silver"), "stars": ("deep blue", "gold"), "snow crystal": ("leaf blue", "white"),
                 "drop": ("silver", "root red"), "bone": ("gall black", "white"), "rain": ("leaf blue", "white"),
                 "cloud": ("leaf blue", "white"), "river": ("leaf blue", "silver"), "sun": ("flower saffron", "root red"),
                 "waves": ("deep blue", "silver"), "gusts": ("white", "leaf blue"), "furrows": ("bark brown", "gold"),
                 "tree": ("leaf green", "gold"), "peaks": ("bark brown", "white")}
# fields a faith may take instead
SIGN_FIELDS = ("deep blue", "gall black", "root red", "leaf green", "white", "bark brown", "weed yellow", "lichen violet")
