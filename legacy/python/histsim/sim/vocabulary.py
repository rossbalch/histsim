"""The wider vocabulary: meanings beyond the basic ones in tongues_words.py. The simulation does not carry words for
them; `extended.py` works them out when asked, from the history the simulation records.

Each theme is a line of English headwords. "word=a+b" marks a meaning that languages often build from two others
(modifier first, then head); a part is a basic meaning, or a wider one written without a recipe. Every headword is a
single word, listed once, and differs from the basic meanings.
"""

import zlib

from .tongues_words import MEANINGS

# (part of speech, theme, travels with contact, headwords)
THEMES = [
    ("N", "kin and people", False,
     "family son daughter brother sister baby boy girl grandfather=old+father grandmother=old+mother uncle aunt "
     "cousin nephew niece grandson granddaughter ancestor=far+father heir widow orphan twin bride groom friend enemy "
     "stranger=far+person guest host neighbour=near+person elder youth adult clan tribe nation crowd companion "
     "master servant slave beggar thief liar fool hero coward giant dwarf "),
    ("N", "body and health", False,
     "body face forehead cheek chin lip throat shoulder arm elbow wrist finger thumb chest hip thigh ankle heel "
     "toe beard brain lung kidney stomach womb vein muscle bile sweat tear saliva milk breath voice "
     "pulse wound scar sore fever cough sickness health pain poison medicine plague hunger thirst "
     "dream death birth life soul mind strength weakness beauty age corpse skull rib spine jaw "),
    ("N", "beasts", False,
     "horse cow bull calf ox sheep lamb goat pig cat donkey camel elephant deer wolf bear fox lion tiger "
     "boar hare rabbit mouse rat bat monkey otter beaver badger weasel squirrel seal whale dolphin shark eel "
     "salmon trout crab shellfish oyster octopus turtle frog toad lizard crocodile eagle hawk owl raven crow "
     "dove swan goose duck chicken rooster gull heron crane sparrow parrot bee wasp ant beetle butterfly moth "
     "spider scorpion flea snail herd flock nest den hoof claw fang beak fin mane fur wool venom prey "),
    ("N", "plants and food", True,
     "oak pine birch willow palm bamboo reed moss fern mushroom thorn branch trunk=tree+body berry apple fig "
     "grape olive date nut coconut banana orange lemon melon onion garlic bean pea cabbage carrot turnip yam "
     "taro rice wheat barley oat millet maize flour dough bread porridge soup cheese butter honey oil vinegar "
     "wine beer mead juice sugar spice pepper herb meal feast famine harvest crop weed vine hay straw "
     "timber charcoal sap resin "),
    ("N", "home and village", True,
     "house hut tent hall room door window wall roof floor hearth chimney stair bed pillow blanket table chair "
     "bench shelf lamp candle torch mat curtain pot pan kettle jar jug cup bowl plate spoon knife bucket "
     "barrel basket bag sack box key lock broom mirror comb needle thread yarn cloth linen silk leather dye "
     "yard fence gate well=water+home barn stable pen village town city market square street bridge tower "
     "neighbourhood ruin "),
    ("N", "work and tools", True,
     "tool axe hammer chisel drill spade hoe plough sickle scythe rake net hook trap bait spear bow arrow "
     "quiver sling club blade handle wheel axle cart wagon sled yoke saddle bridle rein whip chain nail peg "
     "wedge lever pulley mill millstone=stone+wheel loom spindle anvil forge bellows furnace kiln mould glue wax "
     "tar paint brush work task craft art labour "),
    ("N", "metals and wealth", True,
     "metal gold silver copper tin bronze iron steel ore gem jewel pearl amber ivory jade crystal glass clay "
     "brick tile marble coin money price debt tax toll wage gift trade merchant=trade+person goods cargo load "
     "weight measure scale wealth poverty share profit loss bargain loan treasure ring necklace crown "),
    ("N", "callings", True,
     "farmer=field+person herder shepherd=sheep+man hunter=hunt+person fisher=fish+person smith potter weaver "
     "carpenter mason miner tanner baker brewer butcher healer midwife teacher pupil scribe judge singer "
     "dancer drummer storyteller sailor=sea+man captain pilot trader porter messenger guard soldier archer rider "
     "chief king queen prince princess lord lady noble peasant priest priestess monk prophet seer witch wizard "
     "sorcerer=black+man "),
    ("N", "rule and war", True,
     "law custom order command council throne realm kingdom empire border land "
     "power freedom justice crime punishment prison oath promise treaty peace war battle raid siege victory "
     "defeat army troop banner shield helmet armour sword dagger mace fort castle=stone+house camp "
     "ambush captive hostage tribute rebel traitor ally rival feud revenge mercy honour shame glory fame "),
    ("N", "sea and travel", True,
     "boat ship canoe raft oar paddle sail mast rudder anchor keel deck hull harbour=boat+home "
     "voyage journey map guide compass wave tide current reef cliff beach cape gulf strait delta "
     "channel port pier crew fleet wreck traveller exile crossing "),
    ("N", "land and sky", False,
     "world peak slope ridge plain meadow pasture grove jungle desert oasis swamp "
     "bog pond pool waterfall=water+fall brook source bank cave rock pebble boulder mud "
     "dune volcano lava earthquake=earth+fall flood drought storm thunder lightning rainbow dew frost "
     "hail breeze gale whirlwind heat chill shadow shade light darkness dawn=new+day noon dusk=old+day evening "
     "morning midnight=black+night horizon heaven planet comet eclipse sunrise=sun+come sunset=sun+fall air "
     "flame spark ember steam bubble foam hole edge middle top bottom side front rear shape line point circle "
     "corner "),
    ("N", "time and number", False,
     "time moment hour week month season summer winter autumn today=this+day tomorrow "
     "yesterday beginning end century half quarter pair dozen number part whole "
     "piece group row heap "),
    ("N", "faith and magic", True,
     "god goddess spirit ghost demon angel fate luck omen sign miracle curse blessing spell charm magic rune "
     "ritual rite prayer hymn offering sacrifice altar temple=god+house shrine idol relic tomb grave=death+home "
     "funeral wedding festival holiday pilgrim faith belief doubt sin virtue paradise underworld "
     "wonder monster dragon unicorn phoenix troll elf fairy "),
    ("N", "speech and learning", True,
     "word speech language story tale legend song poem verse music drum flute harp bell "
     "game toy joke riddle proverb question answer truth news rumour secret message letter "
     "book page ink mark picture statue mask lesson school knowledge wisdom skill thought "
     "idea memory reason meaning cause purpose plan choice mistake "),
    ("N", "feelings", False,
     "love hate joy sorrow grief anger hope despair pride envy greed kindness courage patience "
     "trust surprise disgust calm worry comfort desire need pleasure laughter smile frown sigh shout whisper "
     "silence noise sound taste touch sight hearing "),
    ("V", "doing", False,
     "go run jump climb crawl creep ride march wander follow lead flee chase arrive depart "
     "return enter exit rise sink slide roll spin shake tremble bend stretch kneel dance rest wake "
     "yawn snore weep cry speak tell ask call read write "
     "draw learn teach remember forget understand believe guess decide choose wish want "
     "like enjoy suffer obey rule serve help harm heal "
     "feed starve grow shrink marry bury mourn pray bless offer worship swear "),
    ("V", "making", True,
     "make build break mend carry bring take send receive keep lose find seek hide show open close lift drop "
     "lay put set fill empty pour spill mix stir cook bake boil roast fry brew grind knead chop peel weave "
     "knit braid carve smelt melt cool soak "
     "sow plant reap gather pick mow thresh shear tame breed "
     "buy sell pay owe lend borrow weigh divide join collect waste save "
     "spend earn steal rob cheat "),
    ("V", "struggle", False,
     "attack defend strike shoot pierce slay wrestle punch kick slap crush smash "
     "conquer surrender win fail escape capture free bind watch threaten punish forgive avenge "
     "betray destroy protect rescue scatter drive drag haul press twist wring "
     "snap crack scrape polish sharpen "),
    ("V", "happening", False,
     "begin finish stop continue wait stay change become seem happen appear vanish remain exist shine glow "
     "flash fade darken ripen wither bloom sprout rot decay leak drip splash gush thaw "
     "echo hum roar howl growl neigh bleat chirp hiss buzz "),
    ("A", "qualities", False,
     "tall low high deep shallow broad lean strong weak hard soft fast slow "
     "bright dark loud quiet sweet sour bitter salty fresh stale ripe raw clean pure foul "
     "rough slick flat steep hollow solid loose tight stiff supple blunt pointed crooked level even "
     "odd broken shut rich poor cheap dear rare common young ancient modern "
     "early late first last next same different true false real strange "),
    ("A", "people and worth", False,
     "wise foolish clever brave cowardly kind cruel gentle fierce proud humble honest sly greedy "
     "generous happy sad angry afraid ashamed glad weary tired hungry thirsty sick healthy alive dead "
     "blind deaf mute lame bald naked drunk sleepy awake lonely busy idle lazy eager patient rash careful holy "
     "wicked sacred cursed blessed magical royal wild beautiful ugly pretty grand "
     "famous safe dangerous easy difficult "),
    ("A", "colours", False,
     "blue=sea+green brown=earth+red grey=ash+white purple pink=white+red golden silvery pale vivid "),
]

# the basic word that tells apart two words of a theme which have come to sound alike (as "ear of corn" does)
TELLING = {"kin and people": "person", "body and health": "meat", "beasts": "animal", "plants and food": "leaf",
           "home and village": "home", "work and tools": "stick", "metals and wealth": "stone", "callings": "man",
           "rule and war": "man", "sea and travel": "water", "land and sky": "earth", "time and number": "day",
           "faith and magic": "sky", "speech and learning": "mouth", "feelings": "heart", "doing": "foot",
           "making": "hand", "struggle": "hand", "happening": "come", "qualities": "all", "people and worth": "person",
           "colours": "sun"}

NUMBERS = ("six", "seven", "eight", "nine", "ten", "twenty", "hundred", "thousand")


def _read() -> list[tuple[str, str, bool, tuple]]:
    """(headword, part of speech, travels, recipe parts) for every wider meaning."""
    out, seen = [], set(MEANINGS)
    entries = [("F", True, word) for word in NUMBERS]
    entries += [(pos, travels, item) for pos, _, travels, line in THEMES for item in line.split()]
    for pos, travels, item in entries:
        word, _, recipe = item.partition("=")
        assert word not in seen, word
        seen.add(word)
        out.append((word, pos, travels, tuple(recipe.split("+")) if recipe else ()))
    return out


CONCEPTS = _read()
TELLS = {word: TELLING[theme] for _, theme, _, line in THEMES for word in (x.partition("=")[0] for x in line.split())}
TELLS.update({word: "many" for word in NUMBERS})
WIDER = [c[0] for c in CONCEPTS]
INDEX = {word: k for k, word in enumerate(WIDER)}
KEY = {word: zlib.crc32(word.encode()) for word in WIDER}      # its chances are its own: adding meanings moves none
PART_OF_WIDER = {c[0]: c[1] for c in CONCEPTS}
