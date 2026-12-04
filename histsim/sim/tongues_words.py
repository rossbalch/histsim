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
    "river": ["river", "ford"], "coast": ["shore", "bay"], "island": ["island"], "mountain": ["mountain"],
    "hill": ["hill", "valley"], "marsh": ["marsh"], "forest": ["forest", "tree"], "snow": ["snow", "ice"],
    "dry": ["sand", "stone"], "lake": ["lake", "spring"], "plain": ["field", "home"],
}
ADJECTIVES = ["white", "black", "red", "green", "yellow", "big", "small", "long", "old", "new", "cold", "warm",
              "wet", "dry", "round", "good"]
NOUN_MODIFIERS = ["stone", "fish", "bird", "dog", "snake", "tree", "sun", "moon", "star", "wind", "salt", "fire",
                  "smoke", "seed", "flower", "grass", "horn", "father", "mother", "woman", "man", "child"]
LANGUAGE_NOUNS = ["river", "mountain", "sea", "forest", "hill", "field", "snow", "sand", "marsh", "valley",
                  "island", "shore", "stone", "sun", "wind", "star", "moon", "tree", "spring", "bay"]
