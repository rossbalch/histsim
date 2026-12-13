"""The basic meanings every speech community has a word for, and how place names are put together from them."""

# About 200 basic meanings (after the Swadesh lists), plus the landscape words place names need.
MEANINGS = [
    "I", "you", "he", "we", "you all", "they", "this", "that", "here", "there", "who", "what", "where", "when",
    "how", "not", "all", "many", "some", "few", "other", "one", "two", "three", "four", "five", "big", "long",
    "wide", "thick", "heavy", "small", "short", "narrow", "thin", "woman", "man", "person", "child", "wife",
    "husband", "mother", "father", "animal", "fish", "bird", "dog", "louse", "snake", "worm", "tree", "forest",
    "stick", "fruit", "seed", "leaf", "root", "bark", "flower", "grass", "rope", "skin", "meat", "blood", "bone",
    "fat", "egg", "horn", "tail", "feather", "hair", "head", "ear", "eye", "nose", "mouth", "tooth", "tongue",
    "fingernail", "foot", "leg", "knee", "hand", "wing", "belly", "guts", "neck", "back", "breast", "heart",
    "liver", "drink", "eat", "bite", "suck", "spit", "vomit", "blow", "breathe", "laugh", "see", "hear", "know",
    "think", "smell", "fear", "sleep", "live", "die", "kill", "fight", "hunt", "hit", "cut", "split", "stab",
    "scratch", "dig", "swim", "fly", "walk", "come", "lie down", "sit", "stand", "turn", "fall", "give", "hold",
    "squeeze", "rub", "wash", "wipe", "pull", "push", "throw", "tie", "sew", "count", "say", "sing", "play",
    "float", "flow", "freeze", "swell", "sun", "moon", "star", "water", "rain", "river", "lake", "sea", "salt",
    "stone", "sand", "dust", "earth", "cloud", "fog", "sky", "wind", "snow", "ice", "smoke", "fire", "ash",
    "burn", "road", "mountain", "red", "green", "yellow", "white", "black", "night", "day", "year", "warm", "cold",
    "full", "new", "old", "good", "bad", "rotten", "dirty", "straight", "round", "sharp", "dull", "smooth", "wet",
    "dry", "near", "far", "right", "left", "name", "hill", "ford", "shore", "valley", "marsh", "island", "field",
    "spring", "home", "bay",
]
SHORT = set(MEANINGS[:26]) | {"eye", "hand", "fire", "water", "sun", "moon", "eat", "die", "see", "give", "come"}

# Words that travel with trade: numbers and counting, goods, tools and things made. Long-range contacts borrow
# these far more readily than the rest of the basic vocabulary. (All are among MEANINGS: adding meanings would
# change every run.)
TRADE_WORDS = {
    "one", "two", "three", "four", "five", "many", "few", "count",                       # numbers
    "salt", "meat", "fat", "fruit", "seed", "skin", "egg", "fish", "horn", "feather", "bone", "bark",  # goods
    "rope", "stick", "stone", "ash", "road", "sew", "tie", "cut",                       # tools, things made
}

# Landscape: (feature key, noun meaning). A cell offers every feature it has; "field" is always on offer.
FEATURE_NOUNS = {
    "river": ["river", "ford", "water"], "coast": ["shore", "bay", "sea"], "island": ["island", "sea"],
    "mountain": ["mountain", "stone", "snow"], "hill": ["hill", "valley", "stone"], "marsh": ["marsh", "water"],
    "forest": ["forest", "tree", "leaf"], "snow": ["snow", "ice"], "dry": ["sand", "stone", "dust"],
    "lake": ["lake", "spring", "water"], "plain": ["field", "home", "earth", "road", "grass"],
}
ADJECTIVES = ["white", "black", "red", "green", "yellow", "big", "small", "long", "old", "new", "cold", "warm",
              "wet", "dry", "round", "good"]
NOUN_MODIFIERS = ["stone", "fish", "bird", "dog", "snake", "tree", "sun", "moon", "star", "wind", "salt", "fire",
                  "smoke", "seed", "flower", "grass", "horn", "father", "mother", "woman", "man", "child", "ash",
                  "bone", "egg", "feather", "fruit", "root", "worm", "rain", "cloud", "fog", "night", "day"]
LANGUAGE_NOUNS = ["river", "mountain", "sea", "forest", "hill", "field", "snow", "sand", "marsh", "valley",
                  "island", "shore", "stone", "sun", "wind", "star", "moon", "tree", "spring", "bay"]

# Part of speech of each meaning, for foundations (their words are coined from the sounds of that part of speech):
# N noun, V verb, A adjective, F the small words (pronouns, numbers, questions).
VERBS = {"drink", "eat", "bite", "suck", "spit", "vomit", "blow", "breathe", "laugh", "see", "hear", "know", "think",
         "smell", "fear", "sleep", "live", "die", "kill", "fight", "hunt", "hit", "cut", "split", "stab", "scratch",
         "dig", "swim", "fly", "walk", "come", "lie down", "sit", "stand", "turn", "fall", "give", "hold", "squeeze",
         "rub", "wash", "wipe", "pull", "push", "throw", "tie", "sew", "count", "say", "sing", "play", "float", "flow",
         "freeze", "swell", "burn"}
ADJECTIVE_MEANINGS = {"big", "long", "wide", "thick", "heavy", "small", "short", "narrow", "thin", "red", "green",
                      "yellow", "white", "black", "warm", "cold", "full", "new", "old", "good", "bad", "rotten", "dirty",
                      "straight", "round", "sharp", "dull", "smooth", "wet", "dry", "near", "far", "right", "left"}
PART_OF = {m: "F" if i < 26 else "V" if m in VERBS else "A" if m in ADJECTIVE_MEANINGS else "N"
           for i, m in enumerate(MEANINGS)}
# Words that names are made of: kept short when a foundation coins them, as such words are in real languages.
NAME_NOUNS = ({n for nouns in FEATURE_NOUNS.values() for n in nouns} | set(ADJECTIVES) | set(NOUN_MODIFIERS)
              | set(LANGUAGE_NOUNS) | {"earth", "sea", "person", "water", "road"})
# What personal names are made of (a name's gloss): the founders of towns are named from these too.
PERSON_PARTS = ("fire", "stone", "wind", "sun", "moon", "star", "horn", "bird", "dog", "snake", "fish", "tree",
                "flower", "bone", "blood", "heart", "hand", "eye", "red", "white", "black", "big", "long", "old",
                "good", "sharp", "heavy", "night", "day", "river", "mountain", "salt", "ice", "rain", "seed")
SEA_NOUNS = {"shore", "bay", "island", "sea"}
