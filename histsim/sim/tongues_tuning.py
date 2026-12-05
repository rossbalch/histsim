"""Every tunable number of the tongues model, in one place. Years are calendar years; "generation" is a third of a
species' lifespan, so long-lived species change more slowly per year."""

# ── cadence ──
HEAVY_EVERY = 25                    # years between the heavy steps (splits, change, borrowing, languages)
GENERATION_SHARE = 1 / 3            # generation length = lifespan × this

# ── sound change ──
INNOVATIONS_PER_GENERATION = 0.4    # new sound changes per generation in a dialect area (× languages.change_rate): a
                                    # community starts this / its reach (the communities its changes usually reach)
WAVE_YEARS = 200                    # a change keeps spreading to neighbours for this long after it starts
DIFFUSE_MAX = 0.92                  # chance per heavy step that a change crosses the strongest contact
CONTACT_HALF = 0.6                  # contact weight at which crossing has half its strongest chance
CONTACT_UNIT_KM = 60.0              # contact over an edge = (edge km / this) × exp(-extra effort / CONTACT_EXTRA_KM),
CONTACT_EXTRA_KM = 80.0             # where extra effort = travel - km (mountains, sea): border length, made harder
REACH_MEMORY = 0.7                  # how slowly a community's measured reach follows new measurements
HOMOPHONE_TOLERANCE = 1             # a change merging more pairs of basic words than this does not catch on
TRIES_PER_CHANGE = 12               # attempts to find a change that does something
LENGTH_PULL = 1.2                   # how hard rule choice leans against words growing too long or too short
LENGTH_BAND = 0.6                   # mean word length may wander this far (sounds) from the founders' before it pulls

# ── words ──
MIN_WORD = 2                        # sounds; changes that would leave a word shorter are blocked in that word
MAX_WORD = 11                       # sounds; longer coinages are clipped, changes that lengthen beyond are blocked
REPLACE_PER_WORD_GENERATION = 0.004  # chance per word per generation of a replacement in a dialect area (divided by reach like sound change)
HOMOPHONE_REPLACE_BOOST = 8.0       # homophonous words are this much likelier to be replaced
HOMOPHONE_PRESSURE = 0.1            # extra replacements per homophonous word per generation in a dialect area
STABLE_WEIGHT = 0.3                 # pronouns, low numbers and core words are replaced this much less often
LOAN_SHARE = 0.4                    # of replacements, share taken from a neighbour (when there is one), weighted by size
OTHER_SPECIES_LOANS = 0.5           # loans across species, relative to loans within one
COMPOUND_MAX = 7                    # sounds; longer compounds are clipped when coined
# Long-range (trade) contacts, from set_contacts: none set → none of this happens and no chance is drawn.
TRADE_RATE = 0.12                   # chance per heavy step that a trade word (TRADE_WORDS) not yet shared is
                                    #   borrowed along a contact of strength 1 (scaled by strength); 0.04 until
                                    #   the foundations, when borrowing through trade was found too faint
TRADE_BASIC = 0.0133                # a basic word's chance relative to a trade word's (core words × STABLE_WEIGHT too);
                                    #   0.02 before TRADE_RATE tripled: basic words now twice as readily as then, with
                                    #   the two brakes below, so that traders' words do not swamp whole families
TRADE_OTHER_SPECIES = 0.7           # trade loans across species, relative to loans within one
TRADE_BASIC_OTHER_SPECIES = 0.2     # and a basic word, across species, a further this much
TRADE_SATURATION = 0.25             # trade loans slow as the share of loanwords grows: × (1 − this × share)
# the wider vocabulary (extended.py), which only dictionaries and sentences read
WIDER_STAYS = 0.6                   # how fast a wider word is replaced, against the basic rate of its foundation
WIDER_TRAVELS = 1.0                 # ... a word for something that travels (goods, tools, crafts, faith, rule)
WIDER_LOANS_TRAVELS = 0.7           # of replacements of such words, share borrowed when there is someone to borrow from
WIDER_LENGTH = (5, 10)              # sounds in a newly coined wider word: rarer words run longer than basic ones
WIDER_COMPOUND = 0.5                # where a meaning can be built from two others, how often it is
COMPOUND_SHARE = 0.4               # of the remaining replacements, share made by compounding two words (else coined)

# ── communities ──
BREAK_EXTRA_KM = 140.0              # cells joined only by journeys this much harder than their distance are out of
                                    # steady contact (a strait, a high pass)
MAX_COMMUNITY_KM2 = 120000.0        # larger communities split in two
MERGE_MAX_KM2 = 55000.0             # neighbours of one species may merge if together no larger than this ...
MERGE_IDENTICAL = 0.985             # ... and at least this share of their words is identical
ABSORB_MAX_KM2 = 10000.0            # a community this small ...
ABSORB_RATIO = 8.0                  # ... next to one this many times larger in speakers ...
ABSORB_SHARE = 0.35                 # ... that takes this share of its contact ...
SHIFT_RATIO = 4.0                   # a cell next to a community of another language this many times denser ...
SHIFT_CHANCE = 0.25                 # ... takes up that language with this chance per heavy step
ABSORB_CHANCE = 0.15                # ... shifts to that neighbour's speech with this chance per heavy step

# ── languages ──
INTELLIGIBLE = 0.68                 # communities this intelligible to a language's core speak that language
HYSTERESIS = 0.04                   # members stay until intelligibility falls below INTELLIGIBLE - this
LEXICON_CACHE = 20000               # lexicons whose split words are remembered between steps (speed only)
WORD_DISTANCE_CACHE = 400000        # word pairs whose distance is remembered between steps (speed only)
SIMILARITY_SLOPE = 1.6              # word similarity = 1 - slope × (weighted edit distance / length), floored at 0

# ── place names ──
NAME_COINED_MAX = 8                 # sounds: a longer new place name is clipped
NAME_MEMORY_YEARS = 300             # an abandoned place's name is remembered by returning settlers for this long
RIVER_Q = 150.0                     # m3/s: a river worth naming
MOUNTAIN_M = 1600.0                 # elevation for "mountain"
HILL_SLOPE = 18.0                   # m/km for "hill"
MARSH = 0.35                        # wetland share for "marsh"
FOREST_RAIN = 1100.0                # mm a year for "forest" (with warmth above freezing)
DRY_RAIN = 300.0                    # mm a year for sand and dust

# ── founding languages ──
PROTO_KEEP = (0.75, 1.0)            # share of its species' sounds a founding language uses
SYLLABLES_SHORT = (1, 2)            # syllables of pronouns and the commonest words
SYLLABLES_LONG = (1, 3)             # syllables of other words
CODA_CHANCE = (0.15, 0.6)           # chance a syllable ends in a consonant
CLUSTER_CHANCE = (0.0, 0.25)        # chance an onset has two consonants

# ── language foundations (tongues_found.py) ──
FOUND_SHORT = (2, 5)                # sounds in a founding word of the commonest meanings (pronouns, low numbers …)
FOUND_NAME = (2, 6)                 # ... of the words names are made of (river, hill, white …)
FOUND_LONG = (3, 9)                 # ... of the rest
NAME_RINGS = 5                      # a new place name may not repeat one given within this many neighbours
NAME_TRIES = 8                      # ... draws before it may
NAME_PART = 4                       # sounds at most of the first part of a compound name
NAME_LETTERS_MIN = 4                # a coined place name of fewer letters (Ma, Ji) is drawn again, if it can be helped
LOCAL_NAME_RINGS = 2                # an event on empty land is named for the nearest place named within this many neighbours
NAME_PLAIN = 0.04                   # new place names: the land word alone ...
NAME_ADJECTIVE = 0.34               # ... with a colour or quality (White-ford) ...
NAME_NOUN = 0.32                    # ... with a thing (Stone-ford); the rest with a founder's name (Edwin's ford)
FOUND_DRIFT = 0.6                   # log chance per sound: how far below its foundation's typical likeness a founded
                                    #   language's sound may drift by change (changes going further do not catch on)
FOUND_GUARD_SPREAD = True           # the drift guard also stops a change spreading to a lexicon it would take too far
FOUND_REPLACE_BOOST = 2.5           # word replacements per generation in a founded language, relative to an invented
                                    #   one: its sound change is held near its foundation (FOUND_DRIFT), so without more
                                    #   new words (coined in its style) founded languages split half as often
