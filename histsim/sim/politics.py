"""Politics: how a realm is ruled inside (its REGIME), how it behaves outside (its STANCE), and what it costs
(a TREASURY). Design and tables explained in docs/reference/politics-design.md.

Everything is data. REGIMES and STANCES below are tables of numeric modifiers and prerequisites; nothing in the
code names a regime except the few places that say how a ruler is chosen (`succession`) and how long he or she
serves (`term`). A new regime or stance is a new row. The modifier keys are listed in MULT (factors, 1 = no
change) and ADD (amounts, 0 = no change); `check_tables` says whether a row uses a key nobody reads.

A realm's regime and stance are chosen when it is founded (from how it was founded, its size and wealth, the
technologies known at its capital, the people's leanings, the ruler's zeal and ambition) and are looked at again
every turn: a stance may drift; a regime changes by reform (slowly, when calm), by revolution or coup (when the
ruler is overthrown), by conquest or by size, and at once when what it needs is lost (the technology, the
size). Every change is an annals record (`regime_changed`, `stance_changed`).

Money: each realm has a treasury, a stock in coin. Income = TAX_UNIT x the regime's and stance's tax x people x
(0.4 + wealth) x how well taxes are collected (writing, bureaucracy and banking help, distance from the capital
hurts); expenses = upkeep of the levy under arms, administration, campaigns, hired swords, interest on debt, and a
share of what is saved over a year's income (works and court). Plunder from towns taken, tribute after a war and
bribes for peace move coin between realms. Every flow goes through `flow()` so that treasury = sum of flows
(`realm["flows"]`). A realm owing more than its regime lets it borrow is bankrupt: it repudiates most of the
debt, fields a weaker levy, suffers unrest, and is forced to peace. Amounts are in coin; everything told to the
reader is a multiple of a year's income.

All chance is keyed (sim/rng.py). With `[politics]` off none of this runs and a history is exactly as before.
"""

from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np

from . import rng

EVERY = 5

# ---------------------------------------------------------------------------------------------------------------
# Tunable constants
# ---------------------------------------------------------------------------------------------------------------
STICKY = 3.0                 # the present regime counts this much in a review (inertia)
STICKY_STANCE = 6.0          # ... and the present stance
REFORM = 0.03                # chance a turn (x rate) a calm realm looks again at its regime
STANCE_REVIEW = 0.03         # chance a turn (x rate) a realm looks again at its stance
REVOLUTION = 0.45            # chance a ruler overthrown by unrest brings a new regime ...
DICTATOR = 0.3               # ... or else (if not one already) a general takes the realm
EMPIRE_AT = 25               # towns: a free regime this large is tempted to a dictator
OVERSTRETCH = 0.05           # chance a turn
CONQUEST_AT = 8              # towns: a conqueror of this size may remake itself on taking a whole realm
CONQUEST = 0.3
SETBACK_YEARS = 40           # a lost capital or a split weighs on the stance this long
# Money (coin; see the module notes)
TAX_UNIT = 0.14              # coin per person a year, at tax 1, wealth 0.6 (the 0.4 + wealth term), collection 1
COLLECT_BASE = 0.45          # share of the tax actually reached with no letters, at the capital
COLLECT_TECH = {"writing": 0.15, "bureaucracy": 0.15, "banking": 0.10, "mathematics": 0.05,
                "census": 0.05, "taxation": 0.05, "civil-service": 0.10}     # (registers, assessors, officials: bureaucratic collection)
COLLECT_KM = 1800.0          # collection falls by 1/e over this distance from the capital
SOLDIER_COST = 2.0           # coin per soldier a year (x (1 + ARMS_COST x arms))
ARMS_COST = 0.6
STANDING = 0.2               # share of the levy kept under arms in peace
MOBILISED = 0.35             # ... and at war
ADMIN = 0.30                 # of the year's income, spent on running the realm
CAMPAIGN = 2.0               # a battle costs the soldiers who took the field x SOLDIER_COST x this
SIEGE = 0.5                  # x the campaign's cost more for the side that takes a town
CAMPAIGN_MAX = 0.8           # (round 6, see UPKEEP_PEACE) a battle costs the treasury at most this many years of income (before SIEGE)
WORKS = 0.7                  # share of the treasury above RESERVE years' income spent each turn on works and court
RESERVE = 0.6                # (round 6: was 1.0; with the caps below the treasuries never ran dry, 0.3 to 1.7 bankruptcies a history)
ENDOW = 1.5                  # a new realm starts with this many years' income (what its towns had put by)
INTEREST = 0.03              # of the debt a turn
PLUNDER_YEARS = 3.0          # a town taken yields this many years of its own taxes (twice if sacked)
TRIBUTE = 0.25               # of the loser's treasury, after a war lost, at most TRIBUTE_MAX years of the winner's income
TRIBUTE_MAX = 1.5
DEBT_BANKING = 1.0           # the debt limit x this with banking, x DEBT_NO_BANKING without
DEBT_NO_BANKING = 0.5          # (round 5 fix-up: was 0.25, a feudal realm could owe a fortnight of income)
DEBT_FLOOR = 1.0             # a bankrupt realm's debt past its limit and this many years' income is repudiated again each turn
DEFAULT_KEEP = 0.3           # share of the debt a bankrupt realm still owes after it repudiates the rest
BROKE_MIGHT = 0.7            # a bankrupt realm fields this much of its levy
BROKE_UNREST = 0.06          # a turn, and 0.25 when the bankruptcy comes
RECOVER_AT = 0.25             # a bankrupt realm is solvent again only with this many years of income in hand (no flapping in and out)
UPKEEP_PEACE = 0.4           # soldiers' keep is at most this share of the year's income in peace ... (round 6: 0.65, fix-up 0.4;
UPKEEP_WAR = 0.8             # ... and this at war (the rest of a war's cost: campaigns, hired swords)  round 6 0.85)
UPKEEP_WAR_MIN = 0.8         # round 6 fix-up: at war a court keeps at least this share of the year's income under arms
                             # (a mobilised host costs what the realm can raise, rich or poor; before, only realms whose
                             # levies outran their taxes - the forest folk's groves - ever ran short, so bankruptcy was world-specific)
THRIFT_AT = 0.25             # years of income: a treasury lower than this economises (DEBT_THRIFT); round 5 fix-up 0.5, was 0
DEBT_THRIFT = 0.3            # a realm in debt (or bankrupt) economises: soldiers' keep and administration x (1 - this)
AUSTERITY = 0.25              # after a bankruptcy the court cuts its soldiers' keep and campaigns by up to this share, fading as the drag does
BROKE_PEACE = 0.6            # chance a turn a bankrupt realm is forced to peace
HIRE_AT = 3.5                # years of income in the treasury before hired swords are on offer
HIRE_COST = 0.6              # years of income a turn
HIRE_MIGHT = 0.25            # might x (1 + this) for the turn
HIRE_BASE = 0.4              # chance a turn a rich realm at war hires, + the regime's and stance's `hire`
HIRE_MOTIVE_AT = 2.0         # years of income in the treasury before a realm is the readier for war (tag `hire`)
HIRE_TIPS = 1.3              # a realm already this much the stronger needs no hired swords for a motive (it has `stronger`) ...
HIRE_LEVEL = 1.05            # ... and below this much, the swords bring its might to the neighbour's and past it: the motive
HIRE_MOTIVE = 0.4            # a rich realm is readier for war (tag `hire`)
PLUNDER_MOTIVE = 1.0         # a bankrupt or deep-in-debt realm seeks plunder (tag `plunder`)
PLUNDER_THIN = 1.8           # years of income: a treasury below this is thin, and a weak realm looks to a rich neighbour
PLUNDER_THIN_MOTIVE = 1.0    # ... (tag `plunder`) if the neighbour is not the stronger by this much (PLUNDER_EDGE)
PLUNDER_EDGE = 2.5
PLUNDER_RICH = 0.05          # a neighbour town this much wealthier than the capital, or a treasury of PLUNDER_HOARD years, is a prize
PLUNDER_HOARD = 2.5
PLUNDER_RAID_MOTIVE = 0.5    # a raiding stance (nomads) adds this, and the tag `plunder`, against a prize
LOOT = 0.6                   # a plundering war won by the attacker ends with this many years of the loser's income taken (at least)
BRIBE_AT = 2.5               # years of income a losing realm must hold to buy peace
BRIBE = 0.25                 # chance a turn x peace
BRIBE_COST = 0.8             # years of income
MARRIED_WAR = 0.3            # war hazard between realms whose houses have married (characters.py)
MARRIAGE_YEARS = 30          # a marriage keeps the peace this long
CLAIM_YEARS = 120            # and its claim to a throne lasts this long
CLAIM = 0.5                  # chance a claimant takes the throne when a succession is in doubt
SUCCESSION_CRISIS = {"elected": 0.06, "strongest": 0.3, "chosen": 0.1}   # chance a succession is contested
# development (place_effect): what a realm's order does to its towns
BROKE_DRAG_YEARS = 30        # a bankruptcy weighs on its towns this long (linear fade)
BROKE_DRAG_GROWTH = 0.06     # towns' target size x (1 - this x drag) after a bankruptcy
BROKE_DRAG_WEALTH = 0.05     # and wealth - this x drag
UNREST_DRAG_FROM = 0.3       # unrest above this lowers the towns' growth ...
UNREST_DRAG = 0.06           # ... by up to this share at unrest 1
TAX_FREE = 1.15              # tax (regime x stance) up to this does no harm ...
TAX_DRAG = 0.12              # ... above it, target size x (1 - this x the excess)
WAR_GROWTH = -0.015          # a realm at war: its towns' target size x (1 + this)
CAPITAL_GAIN = 1.2           # a capital's aim x (1 + this x (people of the realm's other towns / CAPITAL_REF) ** CAPITAL_POWER)
CAPITAL_REF = 1.0e5          # (round 5 fix-up: the seat draws on the whole realm, which steepens the rank-size rule)
CAPITAL_POWER = 0.5
CAPITAL_MAX = 4.0
CAPITAL_PRIMACY = 0.0        # round 6 fix-up: the pull stops where the capital would pass this many times the realm's second
                             # town (0: no bound; off: at 3.5 to 4.5 it cost the rank-size exponent about 0.1)
CAPITAL_DRAW = 1.0           # round 6: the people a capital gains come from its realm's other towns (this share of them,
CAPITAL_DRAW_MIN = 0.7       # spread over those towns by size; each keeps at least this share of its aim): the seat
                             # grows at the towns' cost, which steepens the rank-size rule without adding town people
LAW_GROWTH = 0.015           # the capital knows a code of law: size x (1 + this)
WAR_MOD_MAX = 2.5            # the most war factor regime x stance can reach (a bound for the war loop)
MOTIVE_EXTRA = 3.0           # the most the motives here can add to a war's motive (a bound for the war loop)
# Colonies at new sites (realms._colonies): a colonialist realm with coin in hand sends settlers over the water
COLONY = 0.06                # chance a turn (x rate) a colonialist realm founds a colony, if it has a site and the coin
COLONY_AT = 1.0              # years of income it must hold
COLONY_COST = 0.5            # years of income the voyage and the stockade cost
COLONY_KM = (150.0, 1200.0)  # the new site lies this far (great circle) from the port the settlers sail from
COLONY_GAP_KM = 120.0        # and no place lies nearer to it than this
COLONY_PEOPLE = (150.0, 0.04, 600.0)   # settlers: at least, share of the port's people, at most
# Personal unions (realms.py): a claimant who already rules another realm takes this throne too
UNION_MIGHT = 0.5            # share of the partner's might at the front that joins a war with an outsider
UNION_MERGE = 0.35           # chance the two realms become one when the shared ruler dies (else they part)

# ---------------------------------------------------------------------------------------------------------------
# The tables
# ---------------------------------------------------------------------------------------------------------------
MULT = ("war", "join", "subdue", "reach", "sea_join", "span", "levy", "defence", "coup", "crisis", "fade", "dist",
        "rise", "peace", "tax", "collect", "holy", "faith", "upkeep", "learn", "trade", "border", "growth", "farm")
ADD = ("raid", "hire", "debt", "roam", "wealth")
# what each key does (read in realms.py and here):
#   war        war hazard as attacker              join       chance a free neighbour joins
#   subdue     chance of taking one by force       reach      distance scale of joining (HOLD_KM x)
#   sea_join   joining over a sea route (x)        span       towns before strain (SPAN_TOWNS x)
#   levy       share under arms (x)                defence    the defender's edge (x)
#   coup       chance a ruler is overthrown (x)    crisis     chance a succession is contested (x)
#   fade       unrest left after a turn (x)        dist       how fast loyalty falls with distance (x)
#   rise       towns' readiness to rise (x)        peace      chance of peace after a campaign (x)
#   tax        tax rate (x)                        collect    how much of it is reached (x)
#   holy       war over faith (x)                  faith      loyalty lost to another faith (x)
#   upkeep     cost of soldiers (x)                raid       war motive added (plunder as a reason)
#   hire       readiness to hire swords (added)    debt       years of income it may owe (added)
#   roam       chance a turn the capital moves (added)
# development (read through Politics.place_effect by economy.py and settlements.py; modest, so politics does not
# dominate the world; a free town is neutral):
#   learn      chance of finding a technology in the realm's towns (x)
#   trade      cost of a trade hop whose two ends are in the realm (x; below 1 helps)
#   border     cost of a hop that crosses the realm's border (x; isolationists make it dearer, merchants cheaper)
#   growth     target size of the realm's towns (x)             farm   farm factor of the realm's lands (x)
#   wealth     wealth of the realm's towns (added, on the 0 to 1 scale)

HOW = ("rose", "rising", "fall", "civil war")     # how a realm came to be (realms._new_realm's `how`)

REGIMES = {
    "tribal": {
        "label": "chiefdom", "title": "chief", "succession": "heir", "term": 0,
        "need": {"towns": (1, 6), "stay_towns": 8},
        "weight": {"base": 1.2, "how": {"rose": 1.5, "rising": 0.8, "fall": 1.0, "civil war": 0.6},
                   "unity": 1.5, "size": -0.5, "know": {"code-of-law": -0.8, "bureaucracy": -0.8}},
        "mods": {"fade": 0.92, "span": 0.7, "levy": 1.15, "tax": 0.5, "collect": 0.7, "upkeep": 0.45, "join": 0.9,
                 "debt": 0.0, "learn": 0.85, "trade": 1.05, "growth": 0.97, "wealth": -0.02}},
    "feudal": {
        "label": "feudal kingdom", "title": "king", "succession": "heir", "term": 0,
        "need": {},
        "weight": {"base": 1.6, "how": {"rose": 1.5, "rising": 0.6, "fall": 1.3, "civil war": 1.2},
                   "span": 1.5, "size": 0.3, "know": {"civil-service": -0.6, "parliament": -0.5, "constitution": -1.0}},
        "inst": {"courts": {"rise": 0.9, "dist": 0.93}, "standing-army": {"levy": 1.05}},
        "mods": {"dist": 1.4, "span": 1.4, "levy": 1.1, "tax": 0.7, "collect": 0.65, "rise": 1.25, "defence": 1.05,
                 "debt": 0.3, "upkeep": 0.8, "learn": 0.97, "farm": 1.03, "growth": 1.0, "wealth": -0.01}},
    "oligarchy": {
        "label": "oligarchy", "title": "high councillor", "succession": "elected", "term": 30,
        "need": {"tech": ("writing",)},
        "weight": {"base": 0.7, "how": {"rose": 0.6, "rising": 1.4, "fall": 1.0, "civil war": 0.9}, "wealth": 2.0,
                   "unrest": -0.5, "know": {"guilds": 0.5, "banking": 0.3}},
        "inst": {"guilds": {"wealth": 0.008}, "census": {"collect": 1.04}},
        "mods": {"fade": 0.94, "levy": 0.95, "coup": 0.7, "crisis": 0.8, "war": 0.9, "debt": 1.5, "hire": 0.2,
                 "collect": 1.05, "rise": 0.9,
                 "learn": 1.12, "trade": 0.95, "growth": 1.02, "wealth": 0.02}},
    "merchant": {
        "label": "merchant republic", "title": "doge", "succession": "elected", "term": 20,
        "need": {"tech": ("writing",), "any": (("banking", "minting"), ("seafaring", "shipbuilding")),
                 "towns": (1, 12), "stay_towns": 16},
        "weight": {"base": 0.5, "how": {"rose": 0.6, "rising": 1.6, "fall": 1.0, "civil war": 0.8}, "wealth": 4.0,
                   "size": -0.8, "coast": 1.0, "unrest": -0.8, "know": {"guilds": 1.0, "banking": 0.5}},
        "inst": {"guilds": {"wealth": 0.012, "trade": 0.95, "border": 0.95}, "banking": {"collect": 1.05}},
        "mods": {"war": 0.6, "levy": 0.6, "tax": 1.25, "collect": 1.2, "fade": 0.88, "coup": 0.5, "crisis": 0.6,
                 "peace": 1.3, "reach": 0.9, "sea_join": 1.3, "hire": 0.8, "debt": 3.0, "upkeep": 1.1,
                 "learn": 1.2, "trade": 0.85, "border": 0.95, "growth": 1.04, "wealth": 0.04}},
    "republic": {
        "label": "republic", "title": "president", "succession": "elected", "term": 12,
        "need": {"tech": ("writing", "code-of-law"), "any": (("philosophy", "parliament", "constitution"),)},
        "weight": {"base": 1.2, "how": {"rose": 1.0, "rising": 2.0, "fall": 0.8, "civil war": 1.0}, "unity": 1.0,
                   "unrest": -0.3, "know": {"courts": 0.3, "parliament": 1.0, "constitution": 1.2}},
        "inst": {"parliament": {"coup": 0.8, "fade": 0.95}, "constitution": {"crisis": 0.7, "coup": 0.8},
                 "courts": {"rise": 0.9}},
        "revolt": 2.0,
        "mods": {"fade": 0.85, "levy": 0.8, "war": 0.8, "coup": 0.3, "crisis": 0.4, "tax": 0.9, "collect": 1.15,
                 "peace": 1.2, "rise": 0.7, "debt": 1.5, "hire": 0.4,
                 "learn": 1.2, "trade": 0.92, "growth": 1.03, "wealth": 0.02}},
    "commune": {
        "label": "commune", "title": "general secretary", "succession": "elected", "term": 20,
        "need": {"tech": ("bureaucracy", "printing")},
        "weight": {"base": 0.8, "how": {"rose": 0.6, "rising": 2.5, "fall": 0.8, "civil war": 1.0}, "unity": 1.0,
                   "unrest": 0.8, "know": {"civil-service": 0.5, "census": 0.3}},
        "inst": {"civil-service": {"collect": 1.05, "dist": 0.93}, "census": {"collect": 1.04}},
        "revolt": 2.5,
        "mods": {"fade": 0.82, "levy": 1.2, "coup": 0.6, "crisis": 0.6, "tax": 0.85, "collect": 1.2, "dist": 0.9,
                 "debt": 1.0, "upkeep": 0.9, "learn": 1.08, "farm": 1.02, "growth": 0.98, "wealth": -0.02}},
    "dictatorship": {
        "label": "dictatorship", "title": "dictator", "succession": "strongest", "term": 0,
        "need": {},
        "weight": {"base": 0.5, "how": {"rose": 0.5, "rising": 0.8, "fall": 1.6, "civil war": 1.8}, "unrest": 1.5,
                   "size": 0.3, "know": {"standing-army": 0.6, "constitution": -0.8}},
        "inst": {"standing-army": {"coup": 0.8, "levy": 1.05}},
        "revolt": 2.0,
        "mods": {"levy": 1.15, "war": 1.15, "tax": 0.9, "collect": 0.9, "coup": 1.5, "crisis": 1.0, "debt": 0.5,
                 "rise": 0.9, "upkeep": 0.9,
                 "learn": 0.9, "growth": 0.97, "wealth": -0.015}},
    "theocracy": {
        "label": "theocracy", "title": "high priest", "succession": "chosen", "term": 0,
        "need": {"faith": True, "zeal": 0.6},
        "weight": {"base": 0.4, "how": {"rose": 0.8, "rising": 1.0, "fall": 1.0, "civil war": 1.0}, "zeal": 5.0,
                   "know": {"universities": -0.4, "constitution": -0.8}},
        "inst": {"courts": {"faith": 0.9}},
        "mods": {"holy": 1.6, "faith": 0.4, "fade": 0.92, "coup": 0.8, "crisis": 0.8, "war": 1.05, "tax": 0.9,
                 "debt": 0.8, "learn": 0.88, "growth": 1.0, "wealth": -0.01}},
}

STANCES = {
    "neutral": {
        "label": "no settled aim", "need": {}, "weight": {"base": 1.5}, "mods": {}},
    "expansionist": {
        "label": "expansionist", "need": {"ruler": ("ambition", 0.35)},
        "weight": {"base": 0.5, "how": {"rose": 1.3}, "ambition": 3.0, "warlike": 1.0, "wins": 0.3, "setback": -2.0},
        "mods": {"war": 1.6, "join": 1.5, "subdue": 2.0, "reach": 1.1, "levy": 1.1, "peace": 0.7, "upkeep": 1.1, "growth": 0.98}},
    "isolationist": {
        "label": "isolationist", "need": {},
        "weight": {"base": 0.5, "how": {"fall": 2.0, "civil war": 1.3}, "ambition": -2.5, "setback": 3.0},
        "mods": {"war": 0.25, "join": 0.6, "subdue": 0.3, "tax": 1.1, "peace": 1.3, "defence": 1.1, "fade": 0.95,
                 "learn": 0.92, "border": 1.25, "growth": 1.01, "wealth": -0.01}},
    "colonialist": {
        "label": "colonialist", "need": {"tech": ("seafaring", "shipbuilding"), "port": True},
        "weight": {"base": 0.6, "wealth": 3.0, "ambition": 1.0, "coast": 0.0},
        "mods": {"sea_join": 4.0, "reach": 1.4, "war": 0.9, "tax": 1.05, "join": 1.2, "upkeep": 1.05,
                 "learn": 1.05, "border": 0.9, "wealth": 0.015}},
    "city_state": {
        "label": "city-state", "need": {"towns": (1, 3), "stay_towns": 5, "wealth_or": (0.55, ("merchant", "oligarchy"))},
        "weight": {"base": 2.0, "wealth": 2.0},
        "mods": {"war": 0.5, "join": 0.2, "subdue": 0.1, "defence": 1.4, "tax": 1.2, "hire": 0.5, "peace": 1.3,
                 "collect": 1.1, "learn": 1.1, "border": 0.9, "growth": 1.03, "wealth": 0.02}},
    "nomadic": {
        "label": "nomadic", "need": {"any": (("riding", "herding"),), "land": {"farming": (0.0, 0.55), "grass": 0.3, "stay_farming": 0.8, "stay_grass": 0.2}},
        "weight": {"base": 1.5, "how": {"rose": 1.2}, "grass": 4.0, "warlike": 0.5},
        "mods": {"reach": 1.8, "span": 3.0, "defence": 0.75, "war": 1.3, "subdue": 1.2, "levy": 1.2, "tax": 0.6,
                 "collect": 0.6, "fade": 0.9, "raid": 1.2, "roam": 0.05, "upkeep": 0.45,
                 "learn": 0.92, "growth": 0.95, "wealth": -0.02}},
}

# Institutions (technologies of the economy's tree, docs/archive/contracts-round5.md; an id the tree lacks counts as unknown).
# A realm whose capital knows one takes its modifiers, whatever its regime (INSTITUTION_MODS), and a regime may take more
# of it (the row's `inst`) or be likelier or less likely for it (the row's weight `know`). realm["inst"] holds the
# institutions known at the capital, looked at every turn.
INSTITUTIONS = ("customary-law", "code-of-law", "courts", "bureaucracy", "census", "taxation", "standing-army",
                "civil-service", "guilds", "banking", "universities", "parliament", "constitution", "public-health",
                "quarantine")
INSTITUTION_MODS = {
    "customary-law": {"fade": 0.98},                              # what the elders say: quarrels settled
    "courts": {"fade": 0.96, "rise": 0.93},                       # justice heard: grievances do not fester
    "code-of-law": {"rise": 0.96},
    "census": {"collect": 1.03},
    "taxation": {"collect": 1.03, "tax": 1.03},
    "bureaucracy": {"span": 1.1},                                 # officials hold far towns
    "civil-service": {"span": 1.15, "coup": 0.9, "collect": 1.04},
    "standing-army": {"levy": 1.05, "upkeep": 1.05},
    "guilds": {"wealth": 0.006, "trade": 0.98},
    "universities": {"learn": 1.06},
    "parliament": {"coup": 0.85, "crisis": 0.85, "rise": 0.95},
    "constitution": {"coup": 0.8, "crisis": 0.8, "fade": 0.97},
}

TITLE_KIND = {               # what the realm is called by its regime, for a realm of one town or of several
    "tribal": ("chiefdom", "chiefdom"), "merchant": ("merchant republic", "merchant republic"),
    "republic": ("republic", "republic"), "commune": ("commune", "commune"), "oligarchy": ("oligarchy", "oligarchy"),
    "theocracy": ("theocracy", "theocracy"),
}

_NEUTRAL = {**{k: 1.0 for k in MULT}, **{k: 0.0 for k in ADD}}
_cache: dict[tuple, dict] = {}


def mods_of(regime: str | None, stance: str | None, inst=()) -> dict:
    """The regime's and stance's modifiers together, and those of the institutions known (`inst`, ids): factors
    multiplied, amounts added."""
    key = (regime or "", stance or "", tuple(inst))
    got = _cache.get(key)
    if got is None:
        got = dict(_NEUTRAL)
        rows = [REGIMES.get(regime, {}).get("mods", {}), STANCES.get(stance, {}).get("mods", {})]
        for t in inst:
            rows.append(INSTITUTION_MODS.get(t, {}))
            rows.append(REGIMES.get(regime, {}).get("inst", {}).get(t, {}))
        for row in rows:
            for k, v in row.items():
                if k in MULT:
                    got[k] *= v
                else:
                    got[k] += v
        if len(_cache) > 4096:
            _cache.clear()
        _cache[key] = got
    return got


def tech_ids() -> set[str]:
    """Every technology id the tables name."""
    out = set()
    for table in (REGIMES, STANCES):
        for row in table.values():
            need = row.get("need", {})
            out |= set(need.get("tech", ()))
            for group in need.get("any", ()):
                out |= set(group)
            out |= set(row.get("weight", {}).get("know", {})) | set(row.get("inst", {}))
    out |= set(COLLECT_TECH) | set(INSTITUTION_MODS)
    return out


def check_tables() -> list[str]:
    """Problems with the tables (empty when they are consistent)."""
    bad = []
    for name, table in (("regime", REGIMES), ("stance", STANCES)):
        for ident, row in table.items():
            for k in row.get("mods", {}):
                if k not in MULT and k not in ADD:
                    bad.append(f"{name} {ident}: unknown effect {k}")
            for k in row.get("weight", {}).get("how", {}):
                if k not in HOW:
                    bad.append(f"{name} {ident}: unknown way of founding {k}")
            for k in row.get("need", {}):
                if k not in ("tech", "any", "towns", "stay_towns", "faith", "zeal", "coast", "port", "land", "wealth_or", "ruler"):
                    bad.append(f"{name} {ident}: unknown need {k}")
            for k in row.get("weight", {}):
                if k not in WEIGHT_KEYS:
                    bad.append(f"{name} {ident}: unknown weight {k}")
            for t, mods in list(row.get("inst", {}).items()) + [(t, {}) for t in row.get("weight", {}).get("know", {})]:
                if t not in INSTITUTIONS and t not in COLLECT_TECH and t not in ("writing", "printing", "philosophy"):
                    bad.append(f"{name} {ident}: {t} is not an institution")
                for k in mods:
                    if k not in MULT and k not in ADD:
                        bad.append(f"{name} {ident}: unknown effect {k} under {t}")
            if name == "regime":
                if row.get("succession") not in ("heir", "elected", "strongest", "chosen"):
                    bad.append(f"regime {ident}: unknown succession")
                for k in ("label", "title", "term"):
                    if k not in row:
                        bad.append(f"regime {ident}: no {k}")
    for t, mods in INSTITUTION_MODS.items():
        if t not in INSTITUTIONS:
            bad.append(f"institution {t}: not in INSTITUTIONS")
        for k in mods:
            if k not in MULT and k not in ADD:
                bad.append(f"institution {t}: unknown effect {k}")
    return bad


WEIGHT_KEYS = ("base", "how", "wealth", "unity", "span", "zeal", "unrest", "ambition", "warlike", "coast", "grass", "wins",
               "setback", "size", "know")


class Politics:
    def __init__(self, realms, scenario):
        self.R = realms
        self.rate = float((scenario.politics or {}).get("rate", 1.0))
        self.seed = realms.seed
        self.audit: list[tuple] = []          # (year, realm, regime, how, technologies known at the capital): for the tests

    # ── reading the tables ──
    @staticmethod
    def mods(realm: dict) -> dict:
        return mods_of(realm.get("regime"), realm.get("stance"), realm.get("inst", ()))

    def institutions(self, realm: dict) -> list[str]:
        """The institutions known at the realm's capital (contract ids; one the tree lacks is unknown)."""
        return [t for t in INSTITUTIONS if self.know(realm["capital"], t)]

    @staticmethod
    def title(regime: str | None) -> str:
        return REGIMES.get(regime or "", {}).get("title", "ruler")

    @staticmethod
    def succession(realm: dict) -> str:
        return REGIMES.get(realm.get("regime") or "", {}).get("succession", "heir")

    @staticmethod
    def term(realm: dict) -> float:
        return float(REGIMES.get(realm.get("regime") or "", {}).get("term", 0))

    def know(self, place: int, tech: str) -> bool:
        """Whether the place knows a technology (an id the tree lacks is unknown)."""
        E = self.R.economy
        if E is None or tech not in E.tix:
            return False
        return bool(0 <= place < E.known.shape[1] and E.known[E.tix[tech], place])

    # ── development: what the order does to the towns ──
    def drag(self, realm: dict, year: int) -> float:
        """1 while bankrupt, then fading to 0 over BROKE_DRAG_YEARS after the realm last went bankrupt."""
        if realm.get("bankrupt"):
            return 1.0
        b = realm.get("broke_year")
        if b is None:
            return 0.0
        return float(max(0.0, 1.0 - (year - b) / BROKE_DRAG_YEARS))

    def realm_effect(self, realm: dict, year: int) -> dict:
        """The modifiers (learn, trade, border, growth, farm: factors; wealth: added) the realm's order puts on its towns."""
        m = self.mods(realm)
        drag = self.drag(realm, year)
        unrest = float(realm.get("unrest", 0.0))
        tax = m["tax"]
        growth = m["growth"] * (1.0 - BROKE_DRAG_GROWTH * drag)             * (1.0 - UNREST_DRAG * min(max((unrest - UNREST_DRAG_FROM) / (1.0 - UNREST_DRAG_FROM), 0.0), 1.0))             * (1.0 - TAX_DRAG * max(0.0, tax - TAX_FREE))
        if self._at_war(realm):
            growth *= 1.0 + WAR_GROWTH
        if self.know(realm["capital"], "code-of-law"):
            growth *= 1.0 + LAW_GROWTH
        return {"learn": m["learn"], "trade": m["trade"], "border": m["border"], "growth": growth, "farm": m["farm"],
                "wealth": m["wealth"] - BROKE_DRAG_WEALTH * drag}

    def _at_war(self, realm: dict) -> bool:
        return bool(realm.get("wars")) and bool(self.R._at_war(realm["id"]))

    def _per_realm(self, name: str) -> np.ndarray:
        R = self.R
        neutral = 0.0 if name == "wealth" else 1.0
        out = np.full(len(R.realm_list), neutral)
        year = int(R.year)
        for realm in R.realm_list:
            if realm["ended"] is None and "regime" in realm:
                out[realm["id"]] = self.realm_effect(realm, year)[name]
        return out

    def place_effect(self, name: str, n: int | None = None) -> np.ndarray:
        """(n places,) the realm-order effect `name` (learn, trade, growth, farm, wealth) on each place: its realm's, and
        neutral (1, or 0 for wealth) for a free town. `n` is the number of places (default: those the realms know)."""
        R = self.R
        neutral = 0.0 if name == "wealth" else 1.0
        owner = R.owner
        size = owner.size if n is None else int(n)
        out = np.full(size, neutral)
        if not R.realm_list or owner.size == 0:
            return out
        per = self._per_realm(name)
        m = min(size, owner.size)
        o = owner[:m]
        ok = (o >= 0) & (o < per.size)
        out[:m][ok] = per[o[ok]]
        return out

    def capital_pull(self, sizes) -> np.ndarray:
        """(n places,) the seat of a realm draws court, officials, soldiers, rents and trade from all its towns: a
        capital's aim x (1 + CAPITAL_GAIN x (the people of the realm's other towns / CAPITAL_REF) ** CAPITAL_POWER), at
        most CAPITAL_MAX. The realm's other towns pay for it (round 6): each aims at 1 - CAPITAL_DRAW x (the capital's
        gain in people / their people), at least CAPITAL_DRAW_MIN; 1 for free towns. Read from the places' sizes and owners
        (the state), so a replay is equal."""
        R = self.R
        sizes = np.asarray(sizes, np.float64)
        out = np.ones(sizes.size)
        owner = R.owner
        m = min(sizes.size, owner.size)
        if not R.realm_list or m == 0:
            return out
        o = owner[:m]
        ok = o >= 0
        total = np.bincount(o[ok], weights=sizes[:m][ok], minlength=len(R.realm_list))
        draw = np.ones(len(R.realm_list))                 # what the other towns of each realm keep of their aim
        for realm in R.realm_list:
            cap = realm.get("capital")
            if realm["ended"] is not None or cap is None or not 0 <= cap < m or owner[cap] != realm["id"]:
                continue
            rest = max(0.0, float(total[realm["id"]]) - float(sizes[cap]))
            out[cap] = min(CAPITAL_MAX, 1.0 + CAPITAL_GAIN * (rest / CAPITAL_REF) ** CAPITAL_POWER)
            if CAPITAL_PRIMACY > 0 and sizes[cap] > 0:
                mine = sizes[:m][o == realm["id"]]
                second = np.partition(mine, -2)[-2] if mine.size >= 2 else 0.0
                if second > 0:
                    out[cap] = max(1.0, min(out[cap], CAPITAL_PRIMACY * float(second) / float(sizes[cap])))
            if rest > 0 and CAPITAL_DRAW > 0:
                draw[realm["id"]] = max(CAPITAL_DRAW_MIN, 1.0 - CAPITAL_DRAW * (out[cap] - 1.0) * float(sizes[cap]) / rest)
        if CAPITAL_DRAW > 0:
            member = np.flatnonzero(ok & (out[:m] == 1.0))
            out[member] = draw[o[member]]
        return out

    def hop_factor(self, a, b) -> np.ndarray:
        """Cost factor of each trade hop between places a and b: its realm's `trade` where both ends are in one realm,
        else the product of the two realms' `border` (a free town is 1)."""
        R = self.R
        a, b = np.asarray(a, np.int64), np.asarray(b, np.int64)
        out = np.ones(a.size)
        owner = R.owner
        if a.size == 0 or owner.size == 0 or not R.realm_list:
            return out
        inside, border = self._per_realm("trade"), self._per_realm("border")
        ra = np.where(a < owner.size, owner[np.minimum(a, owner.size - 1)], -1)
        rb = np.where(b < owner.size, owner[np.minimum(b, owner.size - 1)], -1)
        same = (ra >= 0) & (ra == rb)
        out[same] = inside[ra[same]]
        cross = ~same
        fa = np.where((ra >= 0) & cross, border[np.maximum(ra, 0)], 1.0)
        fb = np.where((rb >= 0) & cross, border[np.maximum(rb, 0)], 1.0)
        out[cross] = (fa * fb)[cross]
        return out

    # ── facts about a realm ──
    def facts(self, realm: dict, ctx) -> SimpleNamespace:
        R = self.R
        r, cap = realm["id"], realm["capital"]
        places = ctx.places
        row = int(places.row[cap])
        pop = ctx.peoples.pop[:, row]
        total = float(pop.sum())
        farming = float((pop * ctx.peoples.farming[:, row]).sum() / total) if total > 0 else 0.0
        land = R._land
        wealth = float(land.wealth[r]) if land is not None and r < land.wealth.size else 0.5
        ruler = R.ruler_list[realm["ruler"]] if realm["ruler"] is not None else None
        traits = ruler["traits"] if ruler else {"ambition": 0.5, "zeal": 0.3, "martial": 0.3, "ability": 0.3}
        s = realm["species"]
        return SimpleNamespace(
            towns=int((R.owner == r).sum()), wealth=wealth, farming=farming, coast=bool(R.world.coast[row]),
            port=bool(R.world.coast[row]) or bool(R.world.coast[ctx.places.rows_of(R._members(r))].any()),
            grass=float(np.clip(R.world.pasture[row] * (1.2 - R.world.soil[row]), 0.0, 1.0)),
            zeal=traits["zeal"], ambition=traits["ambition"], faith=realm["faith"], unrest=float(realm["unrest"]),
            unity=float(R.unity[s]), span=float(R.span[s]), warlike=float(R.warlike[s]),
            wins=(ruler["deeds"]["won"] if ruler else 0),
            setback=1.0 if ctx.year - realm.get("setback", -999) < SETBACK_YEARS else 0.0,
            regime=realm.get("regime"), stance=realm.get("stance"),
            know=lambda tech, cap=cap: self.know(cap, tech))

    @staticmethod
    def _ok(need: dict, f, staying: bool = False) -> bool:
        for t in need.get("tech", ()):
            if not f.know(t):
                return False
        for group in need.get("any", ()):
            if not any(f.know(t) for t in group):
                return False
        if "towns" in need:
            lo, hi = need["towns"]
            if staying and "stay_towns" in need:
                hi = need["stay_towns"]
            if not lo <= f.towns <= hi:
                return False
        if need.get("faith") and f.faith < 0:
            return False
        if "zeal" in need and f.zeal < need["zeal"] - (0.15 if staying else 0.0):
            return False
        if need.get("coast") and not f.coast:
            return False
        if need.get("port") and not f.port:
            return False
        if "land" in need:                 # herders' country: few farmers about the capital, or grass on poor soil
            spec = need["land"]
            lo, hi = spec["farming"]
            grass = spec["grass"]
            if staying:
                hi, grass = spec.get("stay_farming", hi), spec.get("stay_grass", grass)
            if not (lo <= f.farming <= hi or f.grass >= grass):
                return False
        if "wealth_or" in need:
            floor, regimes = need["wealth_or"]
            if f.wealth < floor - (0.1 if staying else 0.0) and f.regime not in regimes:
                return False
        if "ruler" in need:
            key, floor = need["ruler"]
            if getattr(f, key) < floor:
                return False
        return True

    @staticmethod
    def _weight(row: dict, f, how: str | None, parent: str | None = None, kind: str = "regime") -> float:
        w = row.get("weight", {})
        x = w.get("base", 1.0) * w.get("how", {}).get(how, 1.0)
        x *= math.exp(w.get("wealth", 0.0) * (f.wealth - 0.5) + w.get("unity", 0.0) * f.unity
                      + w.get("span", 0.0) * (f.span - 1.0) + w.get("zeal", 0.0) * (f.zeal - 0.5)
                      + w.get("unrest", 0.0) * f.unrest + w.get("ambition", 0.0) * (f.ambition - 0.5)
                      + w.get("warlike", 0.0) * (f.warlike - 1.0) + w.get("coast", 0.0) * float(f.coast)
                      + w.get("grass", 0.0) * f.grass + w.get("wins", 0.0) * min(f.wins, 6)
                      + w.get("setback", 0.0) * f.setback
                      + sum(v for t, v in w.get("know", {}).items() if f.know(t)))
        x *= (max(f.towns, 1) / 6.0) ** w.get("size", 0.0)
        return max(x, 0.0)

    def _pick(self, table, f, how, u, current=None, parent=None, kind="regime", exclude=(), revolt=False):
        """One id from `table`, weighted by circumstances, among those whose needs are met; None if none."""
        ids, ws = [], []
        for ident, row in table.items():
            if ident in exclude:
                continue
            if not self._ok(row.get("need", {}), f, staying=(ident == current)):
                continue
            w = self._weight(row, f, how, parent, kind)
            if revolt:
                w *= row.get("revolt", 1.0)
            if ident == current:
                w *= STICKY if kind == "regime" else STICKY_STANCE
            if parent is not None and ident == parent:
                w *= {"civil war": 3.0, "rising": 0.4}.get(how, 1.0)
            ids.append(ident)
            ws.append(w)
        if not ids or sum(ws) <= 0:
            return None
        cum = np.cumsum(ws) / sum(ws)
        return ids[min(int(np.searchsorted(cum, u, side="right")), len(ids) - 1)]

    # ── founding ──
    def found(self, realm: dict, ctx, how: str, parent: int | None, joining) -> None:
        """Give a new realm its regime, stance, treasury (called by realms._new_realm before its first ruler)."""
        R = self.R
        realm.update({"regime": "feudal", "stance": "neutral", "regime_log": [], "stance_log": [], "treasury": 0.0,
                      "flows": {}, "turn": {"income": 0.0, "expenses": 0.0}, "income": 0.0, "bankrupt": False,
                      "hired": -1, "kin": [], "setback": -999, "broke_year": None, "inst": [], "union": None})
        realm["inst"] = self.institutions(realm)
        f = self.facts(realm, ctx)
        f.unrest = 0.0
        if R.economy is not None:
            f.wealth = float(np.mean([R.economy.place_wealth(j) for j in [realm["capital"]] + list(joining)]))
        pr = R.realm_list[parent].get("regime") if parent is not None else None
        u = rng.uniform(self.seed, "politics.found", ctx.year, [realm["id"] * 4 + k for k in range(4)])
        regime = self._pick(REGIMES, f, how, float(u[0]), parent=pr) or "feudal"
        realm["regime"] = f.regime = regime
        stance = self._pick(STANCES, f, how, float(u[1])) or "neutral"
        realm["stance"] = stance
        realm["regime_log"] = [[int(ctx.year), regime]]
        realm["stance_log"] = [[int(ctx.year), stance]]
        people = sum(R._town_people(j, ctx) for j in [realm["capital"]] + list(joining))
        m = mods_of(regime, stance, realm["inst"])
        self.flow(realm, "endowment", ENDOW * TAX_UNIT * people * 0.9 * 0.55 * m["tax"] * m["collect"])
        realm["income"] = TAX_UNIT * people * 0.9 * 0.55 * m["tax"] * m["collect"]

    # ── money ──
    @staticmethod
    def flow(realm: dict, kind: str, amount: float) -> None:
        """Every coin in or out of a treasury goes through here, and is booked by kind."""
        if not amount:
            return
        realm["treasury"] = float(realm["treasury"]) + amount
        realm["flows"][kind] = float(realm["flows"].get(kind, 0.0)) + amount
        turn = realm["turn"]
        if amount > 0:
            turn["income"] += amount
        else:
            turn["expenses"] -= amount

    @staticmethod
    def years(realm: dict) -> float | None:
        """The treasury as a multiple of a year's income."""
        inc = float(realm.get("income", 0.0))
        return float(realm["treasury"]) / inc if inc > 1e-9 else None

    @staticmethod
    def broke(realm: dict) -> bool:
        return bool(realm.get("bankrupt"))

    def debt_limit(self, realm: dict) -> float:
        """Coin the realm may owe: its regime's and stance's years of income, less without banking."""
        cap = realm["capital"]
        bank = DEBT_BANKING if self.know(cap, "banking") else DEBT_NO_BANKING
        return max(0.0, self.mods(realm)["debt"]) * bank * float(realm["income"])

    def collection(self, realm: dict) -> float:
        cap = realm["capital"]
        x = COLLECT_BASE + sum(v for t, v in COLLECT_TECH.items() if self.know(cap, t))
        return min(x, 1.2) * self.mods(realm)["collect"]

    def money(self, year: int, ctx) -> None:
        """A turn's accounts for every living realm (after the wars, before strain)."""
        R = self.R
        places = ctx.places
        land = R._land
        for realm in R.realm_list:
            if realm["ended"] is not None or "treasury" not in realm:
                continue
            r = realm["id"]
            realm["inst"] = self.institutions(realm)
            m = self.mods(realm)
            members = R._members(r)
            if members.size == 0:
                continue
            people = float(land.people[r]) if r < land.people.size else 0.0
            wealth = float(land.wealth[r]) if r < land.wealth.size else 0.5
            arms = float(land.arms[r]) if r < land.arms.size else 0.0
            # collection falls with distance: the people-weighted mean over the members
            km = ctx.km(places.row[realm["capital"]], places.rows_of(members))
            w = np.maximum(places.size[members], 1.0)
            reach = float((np.exp(-km / COLLECT_KM) * w).sum() / w.sum())
            income_year = TAX_UNIT * m["tax"] * people * (0.4 + wealth) * self.collection(realm) * reach
            realm["income"] = income_year
            self.flow(realm, "taxes", income_year * EVERY)
            soldiers = _levy() * people * float(R.warlike[realm["species"]]) * m["levy"]
            war = bool(R._at_war(r))
            held = STANDING + ((MOBILISED - STANDING) if war else 0.0)
            # economise before the debt, not after it: at war (the court pays for its campaigns) or with little in hand
            lean = war or realm["treasury"] < THRIFT_AT * income_year
            thrift = (1.0 - AUSTERITY * self.drag(realm, year)) * (1.0 - (DEBT_THRIFT if lean else 0.0))
            keep = soldiers * held * SOLDIER_COST * (1 + ARMS_COST * arms) * m["upkeep"] * EVERY * thrift
            # a court cannot keep more soldiers than its taxes pay for: the men under arms are sent home past this
            # share of the year's income (round 5 fix-up: poor feudal and nomad realms went bankrupt over and over)
            keep = min(keep, (UPKEEP_WAR if war else UPKEEP_PEACE) * income_year * EVERY)
            if war and UPKEEP_WAR_MIN > 0:
                keep = max(keep, UPKEEP_WAR_MIN * income_year * EVERY)
            self.flow(realm, "upkeep", -keep)
            self.flow(realm, "admin", -ADMIN * income_year * EVERY * (1.0 - (DEBT_THRIFT if lean else 0.0)))
            realm["hired"] = -1                # (the campaigns of the next turn see the swords hired now)
            if war and not realm["bankrupt"]:
                self._hire(year, realm, income_year, m)
            t = float(realm["treasury"])
            if t > 0 and not war:                                        # (no building while the realm is at war)
                self.flow(realm, "works", -WORKS * max(0.0, t - RESERVE * income_year))
            elif t < 0:
                self.flow(realm, "interest", INTEREST * t)
            self._bankruptcy(year, ctx, realm, income_year)
            realm["last"] = {"income": realm["turn"]["income"], "expenses": realm["turn"]["expenses"]}
            realm["turn"] = {"income": 0.0, "expenses": 0.0}

    def _hire(self, year, realm, income_year, m) -> None:
        R = self.R
        if realm["treasury"] < HIRE_AT * income_year or income_year <= 0:
            return
        p = HIRE_BASE + m["hire"]
        if p <= 0 or rng.uniform(self.seed, "politics.hire", year, [realm["id"]])[0] >= p:
            return
        self.flow(realm, "hired swords", -HIRE_COST * income_year * EVERY)
        realm["hired"] = int(year)
        for w in R._at_war(realm["id"]):
            war = R.war[w]
            war.setdefault("hired", [])
            if realm["id"] not in war["hired"]:
                war["hired"].append(realm["id"])
                other = war["b"] if war["a"] == realm["id"] else war["a"]
                R.annals.add(year, "hired", realms=[realm["id"], other], causes=[war["annal"]],
                             figures={"cost_years": round(HIRE_COST * EVERY, 2)})

    def _bankruptcy(self, year, ctx, realm, income_year) -> None:
        R = self.R
        limit = self.debt_limit(realm)
        t = float(realm["treasury"])
        if realm["bankrupt"]:
            if t >= RECOVER_AT * income_year:
                realm["bankrupt"] = False
            else:
                R._unrest(realm["id"], BROKE_UNREST, None, year)
                floor = -(limit + DEBT_FLOOR * income_year)
                if t < floor:
                    self.flow(realm, "default", floor - t)
        elif t < -limit:
            realm["bankrupt"] = True
            realm["broke_year"] = int(year)
            debt = -t
            aid = R.annals.add(year, "bankruptcy", realms=[realm["id"]],
                               rulers=[realm["ruler"]] if realm["ruler"] is not None else [],
                               figures={"debt_years": round(debt / max(income_year, 1e-9), 2),
                                        "at_war": bool(R._at_war(realm["id"]))},
                               causes=R._recent(realm, year, 2), why=["war" if R._at_war(realm["id"]) else "spending"])
            self.flow(realm, "default", debt * (1 - DEFAULT_KEEP))
            R._unrest(realm["id"], 0.25, aid, year)
        # a bankrupt realm is forced to peace
        if realm["bankrupt"]:
            for w in R._at_war(realm["id"]):
                if rng.uniform(self.seed, "politics.broke_peace", year, [w])[0] < BROKE_PEACE:
                    R._peace(year, R.war[w], "broke", ctx)

    # ── war hooks ──
    def war_motives(self, ra: dict, rd: dict, motive: float, why: list, ctx, edge: float = 1.0, rich: float = 0.0) -> float:
        """The motives this module adds to a war of ra on rd (tags `plunder`, `hire`, `raid`, `expansion`).
        `edge` is the attacker's might over the defender's at the front, `rich` how much wealthier the defender's town is
        than the attacker's capital. A tag is a motive, not a circumstance: `hire` only where the swords a full treasury can
        buy turn a fight the realm would not pick (it is the weaker, but not by more than hired swords make up) into
        one it will; `plunder` where a thin treasury, or a raiding stance, meets a richer neighbour."""
        m = self.mods(ra)
        years = self.years(ra)
        rd_years = self.years(rd)
        prize = rich > PLUNDER_RICH or (rd_years is not None and rd_years >= PLUNDER_HOARD)    # a neighbour worth robbing
        if ra["bankrupt"] or (years is not None and years < 0):
            motive += PLUNDER_MOTIVE
            why.append("plunder")
        elif years is not None and years < PLUNDER_THIN and prize and edge < PLUNDER_EDGE:
            motive += PLUNDER_THIN_MOTIVE
            why.append("plunder")
        elif (years is not None and years >= HIRE_MOTIVE_AT and m["hire"] + HIRE_BASE > 0.3
              and edge < HIRE_TIPS and edge * (1.0 + HIRE_MIGHT) >= HIRE_LEVEL):
            motive += HIRE_MOTIVE
            why.append("hire")
        if m["raid"] > 0:
            motive += m["raid"]
            why.append("raid")
            if prize and "plunder" not in why:
                motive += PLUNDER_RAID_MOTIVE
                why.append("plunder")
        if ra["stance"] == "expansionist":
            why.append("expansion")
        if m["holy"] != 1.0 and "other faith" in why:
            motive += 0.4 * (m["holy"] - 1.0)
        return motive

    def married(self, a: int, b: int, year: int) -> bool:
        R = self.R
        for x, y in ((a, b), (b, a)):
            for k in R.realm_list[x].get("kin", ()):
                if k["realm"] == y and year - k["year"] <= MARRIAGE_YEARS:
                    return True
        return False

    def claimant(self, realm: dict, year: int) -> dict | None:
        """The house that married into the realm and still has a claim (the newest), if its realm is still standing."""
        best = None
        for k in realm.get("kin", ()):
            if year - k["year"] <= CLAIM_YEARS:
                if best is None or k["year"] > best["year"]:
                    best = k
        return best

    def hired_factor(self, realm: dict, year: int) -> float:
        h = realm.get("hired", -1)
        return 1.0 + HIRE_MIGHT if h >= 0 and year - h <= EVERY else 1.0

    def levy_factor(self, realm: dict) -> float:
        return BROKE_MIGHT if realm.get("bankrupt") else 1.0

    def campaign_cost(self, realm: dict, soldiers: float, took: bool) -> None:
        m = self.mods(realm)
        cost = soldiers * SOLDIER_COST * CAMPAIGN * m["upkeep"] * (1.0 - AUSTERITY * self.drag(realm, int(self.R.year)))
        # an army the treasury cannot pay forages and presses what it needs (round 5 fix-up: nomad hosts, many and
        # lightly taxed, spent several years of income a battle and went bankrupt over and over)
        cost = min(cost, CAMPAIGN_MAX * max(float(realm.get("income", 0.0)), 0.0))
        self.flow(realm, "campaign", -cost * (1 + (SIEGE if took else 0.0)))

    def plunder(self, realm: dict, i: int, ctx, sacked: bool = False) -> None:
        """A town taken: its wealth, in coin, to the taker."""
        R = self.R
        wealth = R.economy.place_wealth(i) if R.economy is not None else 0.5
        value = TAX_UNIT * R._town_people(i, ctx) * (0.4 + wealth)
        self.flow(realm, "plunder", PLUNDER_YEARS * value * (2.0 if sacked else 1.0))

    def tribute(self, year: int, war: dict, how: str) -> None:
        """After a war lost, the loser pays the winner a share of its treasury (annals `tribute`)."""
        R = self.R
        if how != "peace" or war["won"] == war["lost"]:
            return
        a, b = war["a"], war["b"]
        win, lose = (a, b) if war["won"] > war["lost"] else (b, a)
        rw, rl = R.realm_list[win], R.realm_list[lose]
        if "treasury" not in rw or "treasury" not in rl:
            return
        loot = win == a and "plunder" in war.get("why", ())       # a war for plunder, won by the one who sought it
        if rl["treasury"] <= 0 and not loot:
            return
        amount = min(TRIBUTE * max(float(rl["treasury"]), 0.0), TRIBUTE_MAX * float(rw["income"]) * EVERY)
        if loot:                                  # the plunder it came for: what the war's towns did not yield, from the loser's coffers
            income = float(rl["income"])
            amount = max(amount, min(LOOT * income, max(float(rl["treasury"]), 0.0) + 0.3 * income))
        if amount < 0.1 * float(rl["income"]) or amount <= 0:
            return
        self.flow(rl, "tribute paid", -amount)
        self.flow(rw, "plunder" if loot else "tribute", amount)
        R.annals.add(year, "tribute", realms=[win, lose], causes=[war["annal"]],
                     figures={"years": round(amount / max(float(rl["income"]), 1e-9), 2),
                              "how": "plunder" if loot else "war"}, why=["plunder" if loot else "war"])

    def bribe(self, year: int, war: dict, loser: int, ctx) -> bool:
        """A losing realm with a full treasury may buy peace."""
        R = self.R
        rl = R.realm_list[loser]
        income = float(rl.get("income", 0.0))
        if "treasury" not in rl or income <= 0 or rl["treasury"] < BRIBE_AT * income or war["turns"] < 2:
            return False
        m = self.mods(rl)
        u = rng.uniform(self.seed, "politics.bribe", year, [war["id"]])[0]
        if u >= BRIBE * m["peace"]:
            return False
        win = war["b"] if loser == war["a"] else war["a"]
        amount = BRIBE_COST * income * EVERY
        self.flow(rl, "bribe paid", -amount)
        if "treasury" in R.realm_list[win]:
            self.flow(R.realm_list[win], "tribute", amount)
        R.annals.add(year, "tribute", realms=[win, loser], causes=[war["annal"]],
                     figures={"years": round(amount / income, 2), "how": "bribe"}, why=["bribe"])
        return True

    def strain(self, realm: dict, ruler: dict | None) -> tuple[float, float]:
        """(factor, amount) a realm's unrest is moved by this turn beyond the ordinary: a dictator's strength."""
        factor, add = 1.0, 0.0
        if realm["regime"] == "dictatorship" and ruler is not None:
            s = 0.5 * (ruler["traits"]["ability"] + ruler["traits"]["martial"])
            if s >= 0.55:
                factor = 0.85
            elif s < 0.45:
                add = 0.04 * (0.45 - s) / 0.45
        return factor, add

    def crisis_factor(self, realm: dict, ruler: dict) -> float:
        if realm["regime"] == "dictatorship":
            s = 0.5 * (ruler["traits"]["ability"] + ruler["traits"]["martial"])
            return 2.0 if s < 0.4 else 1.0
        return 1.0

    def roam(self, year: int, ctx) -> None:
        """Nomadic realms' capitals move now and then (to a member town, chosen by chance)."""
        R = self.R
        for realm in R.realm_list:
            if realm["ended"] is not None or "stance" not in realm:
                continue
            chance = self.mods(realm)["roam"]
            if chance <= 0:
                continue
            u = rng.uniform(self.seed, "politics.roam", year, [realm["id"] * 2, realm["id"] * 2 + 1])
            if u[0] >= chance:
                continue
            members = [int(i) for i in R._members(realm["id"]).tolist() if i != realm["capital"] and R._standing(i, ctx.places)]
            if not members:
                continue
            new = members[int(u[1] * len(members)) % len(members)]
            old = realm["capital"]
            realm["capital"] = new
            R.loyal[new] = max(R.loyal[new], 0.8)
            R.annals.add(year, "capital_moved", realms=[realm["id"]], settlements=[old, new], figures={"why": "roamed"})

    # ── changes of regime and stance ──
    def set_regime(self, year: int, realm: dict, new: str, how: str, causes=(), why=()) -> int:
        R = self.R
        old = realm["regime"]
        need = REGIMES[new].get("need", {})
        have = all(self.know(realm["capital"], t) for t in need.get("tech", ())) and all(
            any(self.know(realm["capital"], t) for t in g) for g in need.get("any", ()))
        self.audit.append((int(year), realm["id"], new, how, bool(have)))
        realm["regime"] = new
        realm["regime_log"].append([int(year), new])
        aid = R.annals.add(year, "regime_changed", realms=[realm["id"]],
                           rulers=[realm["ruler"]] if realm["ruler"] is not None else [],
                           figures={"from": old, "to": new, "how": how}, causes=causes, why=list(why))
        # a ruler of the old order does not stay on by right in a regime that chooses its rulers
        if how == "reform" and REGIMES[new]["succession"] == "elected" and REGIMES[old]["succession"] != "elected":
            R.term_ends(year, realm["id"], "reform", [aid])
        return aid

    def set_stance(self, year: int, realm: dict, new: str, causes=(), why=()) -> int:
        old = realm["stance"]
        realm["stance"] = new
        realm["stance_log"].append([int(year), new])
        return self.R.annals.add(year, "stance_changed", realms=[realm["id"]],
                                 rulers=[realm["ruler"]] if realm["ruler"] is not None else [],
                                 figures={"from": old, "to": new}, causes=causes, why=list(why))

    def after_overthrow(self, year: int, r: int, ctx, causes) -> None:
        """A ruler was overthrown by unrest or a coup: perhaps a new order, perhaps a strongman."""
        R = self.R
        realm = R.realm_list[r]
        if realm["ended"] is not None or "regime" not in realm:
            return
        u = rng.uniform(self.seed, "politics.revolution", year, [r * 4 + k for k in range(3)])
        f = self.facts(realm, ctx)
        if u[0] < REVOLUTION:
            new = self._pick(REGIMES, f, "rising", float(u[1]), current=realm["regime"], exclude=(realm["regime"],),
                             revolt=True)
            if new:
                self.set_regime(year, realm, new, "revolution", causes, ["unrest"])
                return
        if realm["regime"] != "dictatorship" and u[2] < DICTATOR:
            self.set_regime(year, realm, "dictatorship", "coup", causes, ["unrest"])

    def after_conquest(self, year: int, r: int, ctx, causes) -> None:
        R = self.R
        realm = R.realm_list[r]
        if realm["ended"] is not None or "regime" not in realm or (R.owner == r).sum() < CONQUEST_AT:
            return
        u = rng.uniform(self.seed, "politics.conquest", year, [r * 2, r * 2 + 1])
        if u[0] < CONQUEST and realm["regime"] not in ("dictatorship", "feudal"):
            new = "dictatorship" if u[1] < 0.6 else "feudal"
            self.set_regime(year, realm, new, "conquest", causes, ["conquest"])

    def review(self, year: int, ctx) -> None:
        """Every turn after strain: what a realm needs is lost (at once), or it looks again (by chance)."""
        R = self.R
        for realm in R.realm_list:
            if realm["ended"] is not None or "regime" not in realm:
                continue
            r = realm["id"]
            f = self.facts(realm, ctx)
            u = rng.uniform(self.seed, "politics.review", year, [r * 8 + k for k in range(6)])
            # the regime
            reg = REGIMES[realm["regime"]]
            how, why, new = None, [], None
            if not self._ok(reg.get("need", {}), f, staying=True):
                how = "forced"
                lacked = reg["need"]
                why = ["too large"] if "towns" in lacked and f.towns > lacked.get("stay_towns", lacked["towns"][1]) else ["lost learning"]
                new = self._pick(REGIMES, f, "rose", float(u[0]), exclude=(realm["regime"],)) or "feudal"
                if realm["regime"] == "tribal" and f.towns > 6:
                    new, why = "feudal", ["growth"]
            elif f.towns >= EMPIRE_AT and REGIMES[realm["regime"]]["succession"] == "elected" and u[1] < OVERSTRETCH:
                how, why, new = "conquest", ["empire"], "dictatorship"
            elif f.unrest < 0.5 and u[2] < REFORM * self.rate:
                pick = self._pick(REGIMES, f, "rose", float(u[3]), current=realm["regime"])
                if pick and pick != realm["regime"]:
                    how = "reform"
                    why = ["wealth"] if f.wealth > 0.58 and pick in ("merchant", "oligarchy") else ["new learning"]
                    new = pick
            if new and new != realm["regime"]:
                self.set_regime(year, realm, new, how, R._recent(realm, year, 2), why)
                f.regime = new
            # the stance
            st = STANCES[realm["stance"]]
            how, why, new = None, [], None
            if not self._ok(st.get("need", {}), f, staying=True):
                how = "forced"
                why = ["too large"] if "towns" in st["need"] and f.towns > st["need"].get("stay_towns", 99) else ["no longer possible"]
                new = self._pick(STANCES, f, "rose", float(u[4]), exclude=(realm["stance"],)) or "neutral"
            elif u[5] < STANCE_REVIEW * self.rate:
                pick = self._pick(STANCES, f, "rose", float(rng.uniform(self.seed, "politics.stance", year, [r])[0]),
                                  current=realm["stance"])
                if pick and pick != realm["stance"]:
                    new = pick
                    why = (["after defeat"] if f.setback else []) + (["wealth"] if f.wealth > 0.6 and pick == "colonialist" else []) \
                        + (["ambition"] if pick == "expansionist" else [])
            if new and new != realm["stance"]:
                self.set_stance(year, realm, new, R._recent(realm, year, 2), why)

    # ── reading ──
    def public(self, realm: dict) -> dict:
        if "regime" not in realm:
            return {}
        reg = REGIMES[realm["regime"]]
        years = self.years(realm)
        return {"regime": realm["regime"], "regime_label": reg["label"], "ruler_title": reg["title"],
                "stance": realm["stance"], "stance_label": STANCES[realm["stance"]]["label"],
                "treasury_years": None if years is None else round(years, 2), "bankrupt": bool(realm["bankrupt"])}

    def detail(self, realm: dict) -> dict:
        if "regime" not in realm:
            return {}
        out = self.public(realm)
        income = float(realm["income"])
        last = realm.get("last", {"income": 0.0, "expenses": 0.0})
        out.update({"treasury": round(float(realm["treasury"]), 1), "income_year": round(income, 1),
                    "income_turn": round(last["income"], 1), "expenses_turn": round(last["expenses"], 1),
                    "flows": {k: round(v, 1) for k, v in sorted(realm["flows"].items())},
                    "debt_limit": round(self.debt_limit(realm), 1),
                    "regime_log": [list(x) for x in realm["regime_log"]],
                    "stance_log": [list(x) for x in realm["stance_log"]],
                    "kin": [dict(k) for k in realm.get("kin", ())],
                    "development": self.development(realm)})
        return out

    def development(self, realm: dict) -> dict:
        """How the realm's towns fare, to compare regimes: mean wealth of its towns, technologies known at its capital, and
        what its order does to them (growth factor, learning factor, wealth added, drag from a bankruptcy)."""
        R = self.R
        E = R.economy
        out = {}
        if E is not None and realm["ended"] is None:
            members = R._members(realm["id"])
            if members.size:
                out["mean_wealth"] = round(float(np.mean([E.place_wealth(int(i)) for i in members])), 3)
            cap = realm["capital"]
            if 0 <= cap < E.known.shape[1]:
                out["techs_at_capital"] = int(E.known[:, cap].sum())
        fx = self.realm_effect(realm, int(R.year))
        out["effects"] = {k: round(float(v), 3) for k, v in fx.items()}
        out["bankruptcy_drag"] = round(self.drag(realm, int(R.year)), 3)
        return out


def _levy() -> float:
    from .realms import LEVY
    return LEVY
