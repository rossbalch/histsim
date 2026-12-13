//! The basic meanings every language has a word for (made from legacy/python/histsim/sim/tongues_words.py by a script).

/// after the Swadesh lists, plus the landscape words place names need
#[rustfmt::skip]
pub const MEANINGS: [&str; 210] = [
    "I", "you", "he", "we", "you all", "they", "this", "that", "here", "there", "who", "what", "where", "when", "how",
    "not", "all", "many", "some", "few", "other", "one", "two", "three", "four", "five", "big", "long", "wide",
    "thick", "heavy", "small", "short", "narrow", "thin", "woman", "man", "person", "child", "wife", "husband",
    "mother", "father", "animal", "fish", "bird", "dog", "louse", "snake", "worm", "tree", "forest", "stick", "fruit",
    "seed", "leaf", "root", "bark", "flower", "grass", "rope", "skin", "meat", "blood", "bone", "fat", "egg", "horn",
    "tail", "feather", "hair", "head", "ear", "eye", "nose", "mouth", "tooth", "tongue", "fingernail", "foot", "leg",
    "knee", "hand", "wing", "belly", "guts", "neck", "back", "breast", "heart", "liver", "drink", "eat", "bite",
    "suck", "spit", "vomit", "blow", "breathe", "laugh", "see", "hear", "know", "think", "smell", "fear", "sleep",
    "live", "die", "kill", "fight", "hunt", "hit", "cut", "split", "stab", "scratch", "dig", "swim", "fly", "walk",
    "come", "lie down", "sit", "stand", "turn", "fall", "give", "hold", "squeeze", "rub", "wash", "wipe", "pull",
    "push", "throw", "tie", "sew", "count", "say", "sing", "play", "float", "flow", "freeze", "swell", "sun", "moon",
    "star", "water", "rain", "river", "lake", "sea", "salt", "stone", "sand", "dust", "earth", "cloud", "fog", "sky",
    "wind", "snow", "ice", "smoke", "fire", "ash", "burn", "road", "mountain", "red", "green", "yellow", "white",
    "black", "night", "day", "year", "warm", "cold", "full", "new", "old", "good", "bad", "rotten", "dirty",
    "straight", "round", "sharp", "dull", "smooth", "wet", "dry", "near", "far", "right", "left", "name", "hill",
    "ford", "shore", "valley", "marsh", "island", "field", "spring", "home", "bay",
];

/// pronouns and the commonest words, kept short
#[rustfmt::skip]
pub const SHORT: [&str; 37] = [
    "I", "all", "come", "die", "eat", "eye", "few", "fire", "five", "four", "give", "hand", "he", "here", "how",
    "many", "moon", "not", "one", "other", "see", "some", "sun", "that", "there", "they", "this", "three", "two",
    "water", "we", "what", "when", "where", "who", "you", "you all",
];

/// words that travel with trade
#[rustfmt::skip]
pub const TRADE_WORDS: [&str; 28] = [
    "ash", "bark", "bone", "count", "cut", "egg", "fat", "feather", "few", "fish", "five", "four", "fruit", "horn",
    "many", "meat", "one", "road", "rope", "salt", "seed", "sew", "skin", "stick", "stone", "three", "tie", "two",
];

/// the nouns for each kind of land, in the order of the land's marks (bits)
#[rustfmt::skip]
pub const FEATURE_NOUNS: [(&str, &[&str]); 11] = [
    ("river", &["river", "ford", "water"]),
    ("coast", &["shore", "bay", "sea"]),
    ("island", &["island", "sea"]),
    ("mountain", &["mountain", "stone", "snow"]),
    ("hill", &["hill", "valley", "stone"]),
    ("marsh", &["marsh", "water"]),
    ("forest", &["forest", "tree", "leaf"]),
    ("snow", &["snow", "ice"]),
    ("dry", &["sand", "stone", "dust"]),
    ("lake", &["lake", "spring", "water"]),
    ("plain", &["field", "home", "earth", "road", "grass"]),
];

/// colours and qualities that mark a place
#[rustfmt::skip]
pub const ADJECTIVES: [&str; 16] = [
    "white", "black", "red", "green", "yellow", "big", "small", "long", "old", "new", "cold", "warm", "wet", "dry",
    "round", "good",
];

/// things that mark a place
#[rustfmt::skip]
pub const NOUN_MODIFIERS: [&str; 34] = [
    "stone", "fish", "bird", "dog", "snake", "tree", "sun", "moon", "star", "wind", "salt", "fire", "smoke", "seed",
    "flower", "grass", "horn", "father", "mother", "woman", "man", "child", "ash", "bone", "egg", "feather", "fruit",
    "root", "worm", "rain", "cloud", "fog", "night", "day",
];

/// land words a language may be named from
#[rustfmt::skip]
pub const LANGUAGE_NOUNS: [&str; 20] = [
    "river", "mountain", "sea", "forest", "hill", "field", "snow", "sand", "marsh", "valley", "island", "shore",
    "stone", "sun", "wind", "star", "moon", "tree", "spring", "bay",
];

/// meanings names are made of
#[rustfmt::skip]
pub const PERSON_PARTS: [&str; 35] = [
    "fire", "stone", "wind", "sun", "moon", "star", "horn", "bird", "dog", "snake", "fish", "tree", "flower", "bone",
    "blood", "heart", "hand", "eye", "red", "white", "black", "big", "long", "old", "good", "sharp", "heavy", "night",
    "day", "river", "mountain", "salt", "ice", "rain", "seed",
];

/// words only a coast can use
#[rustfmt::skip]
pub const SEA_NOUNS: [&str; 4] = [
    "bay", "island", "sea", "shore",
];

/// the words names are made of
#[rustfmt::skip]
pub const NAME_NOUNS: [&str; 74] = [
    "ash", "bay", "big", "bird", "black", "bone", "child", "cloud", "cold", "day", "dog", "dry", "dust", "earth",
    "egg", "father", "feather", "field", "fire", "fish", "flower", "fog", "ford", "forest", "fruit", "good", "grass",
    "green", "hill", "home", "horn", "ice", "island", "lake", "leaf", "long", "man", "marsh", "moon", "mother",
    "mountain", "new", "night", "old", "person", "rain", "red", "river", "road", "root", "round", "salt", "sand",
    "sea", "seed", "shore", "small", "smoke", "snake", "snow", "spring", "star", "stone", "sun", "tree", "valley",
    "warm", "water", "wet", "white", "wind", "woman", "worm", "yellow",
];

/// part of speech of each meaning, in their order (F: the small words)
pub const PART_OF: &str = "FFFFFFFFFFFFFFFFFFFFFFFFFFAAAAAAAAANNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNNVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVNNNNNNNNNNNNNNNNNNNNNNVNNAAAAANNNAAAAAAAAAAAAAAAAAAAANNNNNNNNNNN";
