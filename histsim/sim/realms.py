"""Realms: states that grow out of settlements, their rulers, their wars, their falls; the faiths they keep; the
annals of it all, and the shocks that empty towns.

Contract: docs/archive/m4-design.md (Part B). Nothing is placed by hand: realms, rulers and wars follow from the
settlements, the trade network, the peoples and the year's happenings. Rules in brief (numbers below); the work
is done every EVERY years (a turn), on the settlements' update years, except where said.

- Land. A realm is a set of member settlements; its land is their trade hinterlands (trade.territory), so borders
  follow rivers, mountains, travel cost and sea lanes. Without trade there are no realms. Its people are the
  people of that land; its might at a place = soldiers x quality x exp(-km from its capital / REACH_KM), soldiers
  = LEVY x people x the ruling species' `warlike` leaning, quality = (1 + TECH_WAR x mean farming techniques)
  x (1 + MARTIAL x ruler's martial) x (1 + MAGIC_WAR x the species' magic affinity x the mean field) x
  (1 - UNREST_WEAKENS x unrest).
- Founding. A free farming town of at least FOUND_SIZE people with a smaller free neighbour (a trade route) may
  come to rule it: yearly hazard FOUND_RATE x rate x sqrt(size / FOUND_SIZE); at least one neighbour must join.
- Joining. A free town on a route from a member joins (willingly or cowed) with chance JOIN x rate x likeness x
  exp(-km / HOLD_KM) x people / (people + JOIN_WEIGHT x its hinterland); likeness falls for another species,
  tongue and faith. A warlike strong realm may instead take it by force (subdued).
- War. Neighbouring realms (a route joins their towns) go to war with yearly hazard WAR_RATE x war x warlike x
  (0.5 + ruler's ambition) x motive, motive = 1 + its edge in might, another species, another faith, lands it
  lost to that realm, the other's turmoil; never against a far stronger realm. Each turn of a war is a campaign
  for the defender's border town nearest the attacker's capital: the attacker wins with chance
  A^k / (A^k + (DEFENCE x D)^k). Battle deaths fall on both sides' land; the fields round the town are ravaged
  for a turn. A won town changes hands, may be sacked (part killed, part fled) or, rarely, razed. Wars end in
  peace (likelier with every turn, sooner after a gain) or when the defender has nothing left.
- Rulers have keyed traits (martial, ambition, justice, zeal, cruelty, ability) and a natural span drawn from the
  species' lifespan. They die of age or illness, in battle, of plague in the capital, or are overthrown in
  turmoil. An heir (HEIR chance) succeeds, perhaps as a child (regency); else a succession crisis, perhaps a
  split. Epithets are earned by deeds.
- Strain and collapse. Each realm has unrest (fading over UNREST_YEARS, faster under an able ruler: ABLE_CALM),
  raised by succession crises, regencies, lost battles, lost towns and capitals, the shocks that strike its towns,
  size (SPAN_STRAIN x (towns / SPAN_TOWNS) ** SPAN_POWER a turn), and decline; each town won in war calms the
  winner (GLORY), so strong realms hold together. Decline: a ruling class grows slack, DECLINE x
  (1 - exp(-years since `renewed` / COHESION_YEARS)) a turn, where
  `renewed` is the founding year, moved a quarter of the way to now whenever a new house takes the throne. Each
  member has a loyalty that moves toward a target lowered by distance from the capital, another species, tongue
  or faith and unrest, and raised by a just ruler and long membership. Disloyal towns rise (seldom when their odds
  against the garrison are poor: RISE_ODDS): freed or crushed. Past COUP_AT unrest a ruler may be overthrown
  (less often an able one: COUP_ABLE).
  Past FALL_AT unrest a realm splits (a rival takes its far towns) or collapses, likelier the older its ruling
  class; on collapse its greatest towns become the seats of successor realms that take their neighbours
  (how = "fall"), the rest go free. A realm with no town left ends.
- Shocks. Each year (pressures), the share of each town's people the year's happenings kill (Conditions.death,
  species_death) or drive away (lost harvest x FLEE) is gathered; each turn it empties that share of the town
  (settlements.strike, which also leaves a blight that keeps the town small and its ruin shunned for some
  decades) and is put in the annals when large. A town a natural blow emptied by more than DESERT_FROM may be
  left by its last people at once (likelier the smaller what is left: DESERT, DESERT_SIZE). War deaths and
  ravaged fields go into the next year's
  Conditions; the events are told of them (events.other_kill / other_harm) so they are not credited with them.
  With kingdoms off nothing here runs.
- Commands (check, command): unrest in a realm, war of one realm on another, a prophet in a town. A forced war
  is void (a command_void record says why) when the two are already at war, or when no route joins their towns:
  without a border there is nothing to fight over. A razed town leaves its realm at once; towns emptied below
  settlements.ABANDON are not fought over, sacked, risen in or made seats; a town won or joined rises no sooner
  than GRACE years on, and holds its conquest against its rulers ("conquered") only if they took it by force
  within CONQUERED_YEARS.
- Faiths: sim/faiths.py. Annals: sim/annals.py. Sentences: sim/chronicle.py.

Determinism: chance only from sim.rng keyed by system, year and realm, town, ruler or war id; realms, towns and
routes are visited in id order.
"""

from __future__ import annotations

import copy
import math
from types import SimpleNamespace

import numpy as np

from . import rng
from . import tongues_sounds as P
from .annals import Annals
from .faiths import Faiths
from .politics import (CLAIM, COLONY, COLONY_AT, COLONY_COST, COLONY_GAP_KM, COLONY_KM, COLONY_PEOPLE, MARRIED_WAR,
                       MOTIVE_EXTRA, SUCCESSION_CRISIS, UNION_MERGE, UNION_MIGHT, WAR_MOD_MAX, Politics)
from .settlements import ABANDON
from .woods import WOODLAND

# ---------------------------------------------------------------------------------------------------------------
# Tunable constants
# ---------------------------------------------------------------------------------------------------------------
EVERY = 5                    # years between turns (the settlements' update years)
# Founding and joining
FOUND_SIZE = 2500.0          # people a town needs to found a realm
FOUND_FARMING = 0.3          # share of farmers round it it needs
LONE_SIZE = 1.0              # a people whose `found_size` is under this may found a realm of a single town (the Highland and Forest folk: their towns lie far apart)
FOUND_RATE = 0.004           # per year, at FOUND_SIZE
JOIN = 0.015                 # per year, a free neighbour joining a realm, at full likeness and pull, next door
HOLD_KM = 700.0              # joining and holding fall by 1/e over this distance from the capital (tuning: was 500)
JOIN_WEIGHT = 3.0            # a town's own hinterland counts this much against the realm's people
SUBDUE = 0.02                # per year, a strong warlike realm taking a free neighbour by force instead
LIKE_SPECIES, LIKE_FAMILY, LIKE_TONGUE, LIKE_FAITH = 0.35, 0.6, 0.85, 0.7   # likeness factors when they differ
# Might
LEVY = 0.02                  # share of the people under arms, at warlike 1
REACH_KM = 900.0             # might falls by 1/e over this distance from the capital
TECH_WAR = 0.15              # per farming technique known (mean over the land)
ARMS_WAR = 0.5               # x the arms the realm's people can make (economy.py: bronze 0.35, iron 0.6, steel 0.9 ...)
WEALTH_WAR = 0.3             # x (the realm's wealth - 0.5): coin pays for soldiers
MARTIAL = 0.5                # x the ruler's martial trait
MAGIC_WAR = 0.5              # x affinity x mean magic field of the land
UNREST_WEAKENS = 0.5
# War
WAR_RATE = 0.0015            # per year per pair of neighbouring realms, at war 1, warlike 1, motive 1
FEUD = -0.6                  # rulers whose standing with each other is below this (characters.py) are in a feud: they fight sooner
FEUD_WAR = 1.2               # hazard x (1 + this x how far past the feud line + 0.5)
ALLY = 0.5                   # rulers above this are allies: hazard x ALLY_WAR
ALLY_WAR = 0.25
PLUNDER = 2.0                # x how much richer the target is than the attacker's capital, past 0.1: a war for the wealth
COVET = 2.0                  # x how much of worth the target makes that the attacker's capital does not: a war for goods
ARMED = 0.5                  # an attacker with better arms (by 0.25 or more) is the readier
WAR_MIN_RATIO = 0.5          # a realm never attacks one more than 1 / this times as mighty near the front
DEFENCE = 1.3                # the defender's edge (walls, home ground)
BATTLE_POWER = 1.5
FIELD_SHARE = 0.5            # share of the soldiers that take the field in a campaign
DEAD_LOSER, DEAD_WINNER = 0.22, 0.08         # share of the field army killed
CIVIL_DEATH = 0.01           # share of the people round the fought-over town killed by a campaign
RAVAGE = 0.3                 # harvest lost round the fought-over town for the next turn
SACK = 0.35                  # chance a taken town is sacked, at cruelty 0.5 (x 1.5 another species, x 1.3 faith)
SACK_LOSS = (0.3, 0.6)       # share of a sacked town emptied (a third of it killed)
SACK_KILLED = 0.35           # share of the emptied that were killed (the rest fled)
RAZE = 0.25                  # chance a sacked town is razed, at cruelty 1, if under RAZE_MAX people
RAZE_MAX = 6000.0
PEACE = 0.25                 # chance of peace after a campaign, + PEACE_TURN per turn of the war, x 2 after a gain
PEACE_TURN = 0.1
PEACE_LOST = 0.15            # + this per campaign the attacker lost
RULER_FALLS = 0.12           # chance a ruler who leads (martial >= 0.6) dies when the battle is lost
# Rulers
HEIR = 0.88                  # chance a dead ruler leaves a grown or growing heir
HEIR_OLD = 0.6               # of the lifespan: an heir older than this is passed over for the next generation
ADULT = 0.27                 # of the lifespan: age at which an heir rules without a regent
SPAN = (0.5, 1.15)           # natural span, as shares of the species' lifespan
ACCESSION = (0.3, 0.5)       # age of a founder, a chosen ruler or a usurper, as shares of the lifespan
OLD = 0.85                   # of the lifespan: a ruler dying past this age dies of old age
PLAGUE_RULER = 0.8           # x the share of the capital a plague emptied: chance the ruler dies of it
FELLED_AT = 0.4              # woods cleared at a border from which a woodland neighbour takes it ill
FELLED_MOTIVE = 2.0          # ... and what it adds to the wish for war, x the share cleared
HEIR_CONTEST = 0.08          # chance a named heir's accession is contested, x (1 + the heir's traits in HEIR_TRAITS)
HEIR_TRAITS = {"idle": 1.0, "craven": 0.8, "frail": 0.5, "rash": 0.4, "cruel": 0.3, "deceitful": 0.3,
               "diligent": -0.5, "brave": -0.3, "honest": -0.3, "patient": -0.2}
# Skill by practice (with politics): a ruler grows into the office and into war
SKILL_RULE = 0.05            # rule skill gained a turn on the throne (0 to 1)
SKILL_WAR = 0.08             # war skill gained a battle fought
SKILL_EFFECT = 0.25          # ability (martial) as it acts = trait + this x rule (war) skill, at most 1
# Strain
UNREST_YEARS = 40.0
CRISIS, REGENCY, LOST_BATTLE, LOST_TOWN, LOST_CAPITAL = 0.35, 0.15, 0.06, 0.05, 0.4
SHOCK_UNREST = 2.0           # x the people-weighted mean share of its towns emptied by shocks this turn
SPAN_TOWNS = 80              # a realm of n towns gains SPAN_STRAIN x (n / SPAN_TOWNS) ** SPAN_POWER unrest a turn
SPAN_STRAIN = 0.03           # (tuning: SPAN_TOWNS was 15, SPAN_POWER 2: no realm held more than some 45 towns)
SPAN_POWER = 1.5
ABLE_CALM = 0.3              # unrest fades each turn x (1 - this x the ruler's ability) besides (tuning: was 0.15)
GLORY = 0.03                 # unrest a town won in war calms in the winner: strong realms hold together (tuning: new)
FALL_AT = 1.0                # unrest past which a realm may split or fall apart
DECLINE = 0.15               # unrest a turn from a ruling class grown old:
                             # x (1 - exp(-years in power / COHESION_YEARS))
                             # (tuning: was 0.12; with strong realms calmer, old houses must still wear out)
YOUNG_STRAIN = 0.3           # round 6 fix-up: a young realm's weak legitimacy (a founder's untried claim, a first succession)
YOUNG_YEARS = 50.0           # ... adds this much unrest a turn at its founding, fading as exp(-age / YOUNG_YEARS)
COHESION_YEARS = 250.0       # (a new house on the throne takes a quarter off the years counted: fresh rulers)
COUP_AT, COUP = 0.7, 0.1     # unrest past which a ruler may be overthrown, chance a turn (tuning: was 0.7, 0.12)
COUP_ABLE = 0.3              # ... x (1 - this x the ruler's ability) (tuning: new)
# Loyalty
LOYAL_BASE = 0.85
LOYAL_KM = 0.25              # lost per 1000 km from the capital
LOYAL_SPECIES, LOYAL_TONGUE, LOYAL_FAMILY, LOYAL_FAITH = 0.25, 0.1, 0.2, 0.2
LOYAL_UNREST = 0.3
LOYAL_JUST = 0.1
LOYAL_YEARS = 600.0          # membership raises loyalty by up to 0.15 over this long
LOYAL_MOVE = 0.25            # share of the gap to its target closed each turn
RISE_AT, RISE = 0.3, 0.25    # loyalty below which a town may rise, chance a turn at loyalty 0
RISE_ODDS = 2.0              # ... x min(1, this x its odds of winning): hopeless risings are rare (tuning: new)
GRACE = 10                   # years a newly won or joined town is too cowed or content to rise
CONQUERED_YEARS = 100        # a town taken by force within this long by its present rulers bears it a grudge
# Shocks
FLEE = 0.5                   # share of the townsfolk leaving per unit of harvest lost
STRIKE_MIN = 0.03            # a turn's shock smaller than this leaves a town be
NOTE_MIN = 0.12              # and one at least this large is put in the annals
DESERT_FROM = 0.3            # a town a natural blow (great plague, long drought) emptied by more than this share ...
DESERT = 0.8                 # ... is left by its last people, chance DESERT x (loss - DESERT_FROM) / (1 - DESERT_FROM)
DESERT_SIZE = 1500.0         # x DESERT_SIZE / (DESERT_SIZE + the people left): great cities endure, small towns go
# Language: contacts from the rulers' tongue to their subjects', and from a faith's first tongue to its towns'
RULE_CONTACT = 0.3
FAITH_CONTACT = 0.1
# Names (meanings in tongues_words.MEANINGS)
REALM_HEADS = ("big", "old", "white", "red", "black", "good", "long", "new", "green", "round")
REALM_MORE = ("sun", "moon", "star", "river", "mountain", "salt", "ice", "rain", "stone", "wind", "night", "day",
              "far", "dry", "cold", "warm")    # more heads, once the first are taken
REALM_NOUNS = ("home", "field", "earth", "valley", "hill", "sea", "shore", "island")   # (never in a person's name)
PERSON_PARTS = ("fire", "stone", "wind", "sun", "moon", "star", "horn", "bird", "dog", "snake", "fish", "tree",
                "flower", "bone", "blood", "heart", "hand", "eye", "red", "white", "black", "big", "long", "old",
                "good", "sharp", "heavy", "night", "day", "river", "mountain", "salt", "ice", "rain", "seed")
COMMAND_TYPES = ("unrest", "war", "prophet")
EMPIRE_TOWNS = 25

EARTH_KM = 6371.0


VOWEL_LETTERS = set("aeiouæöü")


def _clip(word: str, most: int) -> str:
    """A word cut to at most `most` letters, ending just after a vowel if one is in reach."""
    if len(word) <= most:
        return word
    cut = max((k + 1 for k in range(most) if word[k] in VOWEL_LETTERS), default=most)
    return word[:max(cut, 2)]


def _run(word: str, side: int) -> int:
    """Consonant letters at the end (side -1) or start (side 1) of a word."""
    letters = word[::-1] if side < 0 else word
    n = 0
    for ch in letters:
        if ch in VOWEL_LETTERS:
            break
        n += 1
    return n


class Namer:
    """Names from the tongues as they are spoken now."""

    def __init__(self, seed):
        self.seed = seed
        self.tongues = self.comm = self.lang_of = None

    def bind(self, tongues, comm):
        self.tongues, self.comm = tongues, comm
        self.lang_of = tongues.language_of() if tongues is not None else None

    def language(self, species: int, row: int) -> int:
        if self.lang_of is None:
            return -1
        c = int(self.comm[species, row])
        if c < 0:
            col = self.comm[:, row]
            c = int(col[col >= 0][0]) if (col >= 0).any() else -1
        return int(self.lang_of[c]) if 0 <= c < self.lang_of.size else -1

    def language_name(self, lid: int) -> str | None:
        return self.tongues.l_name[lid] if lid >= 0 and self.tongues is not None else None

    def word(self, lid: int, meaning: str) -> str:
        if lid < 0 or self.tongues is None:
            return meaning
        try:
            return self.tongues.words(lid, [meaning])[0]
        except (ValueError, IndexError, KeyError):
            return meaning

    def _names(self, lid: int) -> bool:
        """The tongues make names themselves (in each language's own fashion: sim/tongues.py)."""
        return lid >= 0 and self.tongues is not None and hasattr(self.tongues, "name_compound")

    def compose(self, lid: int, first: str, second: str) -> str:
        """Two words made one name: each cut short after a vowel, no more than two consonants meeting."""
        if self._names(lid):
            return self.tongues.name_compound(lid, first, second)
        a = _clip(self.word(lid, first).replace("'", ""), 5)
        b = _clip(self.word(lid, second).replace("'", ""), 5)
        while _run(a, -1) + _run(b, 1) > 2:
            if _run(a, -1) and len(a) > 2:
                a = a[:-1]
            elif _run(b, 1) and len(b) > 2:
                b = b[1:]
            else:
                break
        return (a + b).capitalize()

    def short(self, lid: int, meaning: str) -> str:
        """One word as a name, cut short."""
        if self._names(lid):
            return self.tongues.name_word(lid, meaning)
        return _clip(self.word(lid, meaning).replace("'", ""), 7).capitalize()

    def person(self, lid: int, system: str, year: int, key: int) -> tuple[str, str]:
        u = rng.uniform(self.seed, system, year, key * 4 + np.arange(4))
        first = PERSON_PARTS[int(u[0] * len(PERSON_PARTS))]
        second = PERSON_PARTS[int(u[1] * len(PERSON_PARTS))]
        if second == first:
            second = PERSON_PARTS[(PERSON_PARTS.index(first) + 7) % len(PERSON_PARTS)]
        if self._names(lid):
            return self.tongues.person_name(lid, first, second, float(u[2]), float(u[3]))
        if u[2] < 0.35:                                         # a short name: one word
            return self.short(lid, first), first
        return self.compose(lid, first, second), f"{first} {second}"


class Realms:
    def __init__(self, world, scenario, seed: int):
        self.world, self.seed = world, int(seed)
        self.mining = None                         # a Mining, set by the engine when the scenario has it
        self.economy = None                        # an Economy, likewise
        self.characters = None                     # Characters, likewise: heroes add might, feuds raise war
        self.woods = None                          # Woods, likewise: felled woods can be a cause of war
        k = scenario.kingdoms
        self.enabled = bool(k["enabled"])
        self.rate, self.war_rate = float(k["rate"]), float(k["war"])
        self.magic_on = bool(scenario.magic["enabled"])
        self.species = [s["name"] for s in scenario.species]
        self.warlike = np.array([s.get("warlike", 1.0) for s in scenario.species], float)
        self.found_size = np.array([s.get("found_size", 1.0) for s in scenario.species], float)    # a people's own way of founding and holding realms
        self.found_farming = np.array([s.get("found_farming", FOUND_FARMING) for s in scenario.species], float)
        self.unity = np.array([s.get("unity", 0.0) for s in scenario.species], float)
        self.span = np.array([s.get("span", 1.0) for s in scenario.species], float)
        self.lifespan = np.array([s["lifespan"] for s in scenario.species], float)
        self.affinity = np.array([s["magic_affinity"] for s in scenario.species], float)
        self.S, self.L = len(scenario.species), world.size
        self.namer = Namer(self.seed)
        self.annals = Annals()
        self.belief = Faiths(world, scenario, seed, self.annals, self.namer)
        self.politics = Politics(self, scenario) if (getattr(scenario, "politics", None) or {}).get("enabled") and self.enabled else None
        self._reset()

    def reland(self, world) -> None:
        """The land has changed (a sundering)."""
        self.world = world
        self.belief.world = world

    def _reset(self):
        self.realm_list: list[dict] = []
        self.ruler_list: list[dict] = []
        self.war: list[dict] = []
        self.owner = np.full(0, -1, np.int32)        # per settlement: realm id, -1 free
        self.loyal = np.zeros(0, np.float64)
        self.joined = np.zeros(0, np.int32)
        self.lost_by = np.full(0, -1, np.int32)      # per settlement: the realm it was last taken from
        self.taken_by = np.full(0, -1, np.int32)     # per settlement: its present realm, if that took it by force
        self.deposed: list[int] = []                 # rulers whose realm fell under them, living on
        self.pending: list[list] = []                # [year, rows, death share, ravage, war id]
        self.shocks: dict[int, list] = {}            # settlement -> [kept share, event id, its loss, event type]
        self.hard: dict[int, list] = {}              # settlement -> [year, annal id, kind, loss, event id]
        self.seen = 0                                # settlements already in the annals
        self.named = np.zeros(0, bool)
        self.alive = np.zeros(0, bool)
        self.back = np.zeros(0, np.int32)            # per settlement: the resettling year last put in the annals
        self.dead_war = 0.0
        self.year = 0
        self.belief.reset()
        self.annals.load([])
        self._land = None

    # ===========================================================================================================
    # Each year, before the peoples
    def pressures(self, year: int, conditions, peoples, events=None, places=None) -> None:
        """Gather the shocks the year's happenings deal the towns (before war is added); then put this year's war
        deaths and ravaged fields into the conditions."""
        if not self.enabled:
            return
        if places is not None and len(places.row):
            self._gather(conditions, peoples, events, places)
        keep = []
        kill = harm = None
        for item in self.pending:
            when, rows, share, ravage, until = item
            rows = np.asarray(rows, np.int64)
            if when == year and share > 0:
                conditions.death[rows] = 1 - (1 - conditions.death[rows]) * (1 - share)
                kill = np.zeros(self.L) if kill is None else kill
                kill[rows] += share
            if ravage > 0 and when <= year <= until:
                conditions.farm_factor[rows] *= 1 - ravage
                conditions.wild_factor[rows] *= 1 - 0.5 * ravage
                harm = np.zeros(self.L) if harm is None else harm
                harm[rows] += ravage
            if year < until or year < when:
                keep.append(item)
        self.pending = keep
        if events is not None and (kill is not None or harm is not None):
            events.other_kill, events.other_harm = kill, harm      # (not credited to the events)

    def _gather(self, cond, peoples, events, places):
        ids = places.living_ids()
        if ids.size == 0:
            return
        rows = places.rows_of(ids)
        kill = cond.death[rows]
        if cond.species_death is not None:
            pop = peoples.pop[:, rows]
            tot = pop.sum(0)
            sp = np.divide((cond.species_death[:, rows] * pop).sum(0), tot, out=np.zeros(rows.size), where=tot > 0)
            kill = 1 - (1 - kill) * (1 - sp)
        harm = np.clip(1 - cond.farm_factor[rows], 0, 1)
        loss = 1 - (1 - kill) * (1 - FLEE * harm)
        hit = np.flatnonzero(loss > 1e-4)
        if hit.size == 0:
            return
        who = self._culprits(events, rows[hit])
        for k, (eid, kind) in zip(hit.tolist(), who):
            i = int(ids[k])
            entry = self.shocks.setdefault(i, [1.0, -1, 0.0, ""])
            entry[0] *= 1 - float(loss[k])
            if float(loss[k]) > entry[2]:
                entry[1], entry[2], entry[3] = eid, float(loss[k]), kind
        self.shocks = dict(sorted(self.shocks.items()))

    @staticmethod
    def _culprits(events, rows):
        """For each row, the running event that reaches it most (id, type), or (-1, '')."""
        best = np.zeros(rows.size)
        eid = np.full(rows.size, -1, np.int64)
        kinds = [""] * rows.size
        if events is not None:
            for active in events.active:
                foot = events.foot(active)
                w = np.zeros(rows.size)
                if foot["rows"].size:
                    at = np.minimum(np.searchsorted(foot["rows"], rows), foot["rows"].size - 1)
                    w = np.where(foot["rows"][at] == rows, foot["weight"][at], 0.0)
                if active["type"] == "plague":
                    struck = {p["row"] for p in events.log[active["id"]]["path"]}
                    w = np.where(np.isin(rows, list(struck)), 1.0 + w, w)
                if "polar" in foot:                         # a great eruption's cold reaches everywhere
                    w = np.maximum(w, 0.01)
                better = w > best
                best[better], eid[better] = w[better], active["id"]
                for k in np.flatnonzero(better).tolist():
                    kinds[k] = active["type"]
        return list(zip(eid.tolist(), kinds))

    # ===========================================================================================================
    # Each year, after trade
    def step(self, year, peoples, comm, places, trade, tongues, events=None, magic=None, commands=()) -> None:
        if not self.enabled:
            return
        self.year = year
        n = len(places.row)
        self._grow(n)
        self.namer.bind(tongues, comm)
        self.places, self.happenings = places, events
        if trade is not None:
            self._territory = trade.territory
        ctx = self._context(year, peoples, comm, places, trade, events, magic)
        for command in commands:
            self.command(command, ctx)
        if year % EVERY:
            return
        self._chronicle_places(year, ctx)
        self._strike(year, ctx)
        ctx.hard = self.hard
        if trade is None:
            return
        self._land_of(ctx)
        self._rulers(year, ctx)
        self._found(year, ctx)
        self._land_of(ctx)
        self._join(year, ctx)
        if self.politics is not None:
            self._colonies(year, ctx)
        self._wars(year, ctx)
        if self.politics is not None:
            self.politics.money(year, ctx)
        self._strain(year, ctx)
        self._land_of(ctx)
        if self.politics is not None:
            self.politics.review(year, ctx)
            self.politics.roam(year, ctx)
        self.belief.turn(year, ctx)
        self._keep_faith(year, ctx)
        self._figures(year, ctx)

    def _grow(self, n):
        m = self.owner.size
        if n > m:
            self.owner = np.concatenate([self.owner, np.full(n - m, -1, np.int32)])
            self.loyal = np.concatenate([self.loyal, np.zeros(n - m)])
            self.joined = np.concatenate([self.joined, np.zeros(n - m, np.int32)])
            self.lost_by = np.concatenate([self.lost_by, np.full(n - m, -1, np.int32)])
            self.taken_by = np.concatenate([self.taken_by, np.full(n - m, -1, np.int32)])
            self.named = np.concatenate([self.named, np.zeros(n - m, bool)])
            self.alive = np.concatenate([self.alive, np.zeros(n - m, bool)])
            self.back = np.concatenate([self.back, np.full(n - m, -1, np.int32)])
        self.belief.grow(n)

    def _context(self, year, peoples, comm, places, trade, events, magic):
        world = self.world
        ctx = SimpleNamespace(year=year, peoples=peoples, comm=comm, places=places, trade=trade, events=events,
                              magic=magic, owner=self.owner, realms=self.realm_list, rulers=self.ruler_list, hard=self.hard,
                              rate=self.rate, every=EVERY, magic_on=self.magic_on and magic is not None,
                              magic_field=(magic.strength if magic is not None else np.zeros(self.L)),
                              km=lambda row, rows: EARTH_KM * np.arccos(
                                  np.clip(world.xyz[np.asarray(rows, np.int64)] @ world.xyz[int(row)], -1, 1)))
        return ctx

    # ── the settlements' own story ──
    def _chronicle_places(self, year, ctx):
        places = ctx.places
        n = len(places.row)
        for i in range(n):
            if i >= self.seen:
                self.annals.add(places.founded[i], "founded", settlements=[i],
                                figures={"species": places.species[i]})
                self.alive[i] = True
            if not self.named[i] and places.name[i] is not None:
                self.named[i] = True
                self.annals.add(places.named[i], "named", settlements=[i],
                                figures={"name": places.name[i], "meaning": places.meaning[i],
                                         "language": places.language[i]})
            dead = places.abandoned[i] >= 0
            back = places.resettled[i] >= 0 and places.resettled[i] != self.back[i]
            if self.alive[i] and (dead or back):            # (abandoned, and perhaps at once resettled)
                self.alive[i] = False
                self._abandoned(year, i, ctx)
            if not self.alive[i] and not dead:
                self.alive[i] = True
                self.back[i] = places.resettled[i]
                self.annals.add(places.resettled[i], "resettled", settlements=[i],
                                figures={"species": places.species[i]})
        self.seen = n

    def _abandoned(self, year, i, ctx):
        places = ctx.places
        fell = places.fell[i] if i < len(places.fell) else None
        when = fell["year"] if fell else places.abandoned[i]
        figures = {}
        causes, events = [], []
        if fell:
            figures.update({"cause": fell["cause"], "peak": fell["peak"], "peak_year": fell["peak_year"]})
            if fell["cause"] in ("blight", "destroyed", "drowned") and fell["shock"]:
                shock = fell["shock"]
                figures["shock"] = shock.get("kind")
                causes.append(shock.get("annal", -1))
                events.append(shock.get("event", -1))
            else:
                causes += self._recent_harm(i, when, fell["cause"])
        r = int(self.owner[i])
        realms = [r] if r >= 0 else []
        self.annals.add(when, "abandoned", settlements=[i], realms=realms, figures=figures,
                        causes=causes, events=events)
        if r >= 0:
            self._leave(year, i, r, ctx, "abandoned")

    def sundered(self, year, notes, events, trade) -> None:
        """Land sank or rose this year (the engine, before the routes and hinterlands are cut back): one annal
        for each, naming the realms whose land or towns it took or gave."""
        terr = trade.territory if trade is not None else None
        for eid, how, rows, towns in notes:
            record = events.log[eid]
            held = set()
            if terr is not None and rows:
                t = terr[np.asarray(rows, np.int64)]
                held |= {int(self.owner[x]) for x in t[t >= 0].tolist() if x < self.owner.size}
            held |= {int(self.owner[i]) for i in towns if i < self.owner.size}
            held.discard(-1)
            area = float(self.world.base.area_km2[np.asarray(rows, np.int64)].sum()) if rows else 0.0
            self.annals.add(year, "sundered", settlements=towns, realms=sorted(held),
                            figures={"how": how, "area_km2": round(area), "event_name": record["name"],
                                     "towns": len(towns), "fled": record["effects"].get("fled", 0),
                                     "deaths": record["effects"].get("deaths", 0)},
                            events=[eid])

    def fell_now(self, year, ids, peoples, comm, places, trade, events, magic) -> None:
        """Towns destroyed or drowned this year (an earthquake, a wave, a flood, the land sinking): told as
        abandoned and taken out of their realms at once, a capital handed over (as the next turn would)."""
        if not self.enabled:
            return
        self._grow(len(places.row))
        ctx = self._context(year, peoples, comm, places, trade, events, magic)
        for i in sorted(set(ids)):
            if i < self.seen and self.alive[i] and places.abandoned[i] >= 0:
                self.alive[i] = False
                self._abandoned(year, i, ctx)

    def _recent_harm(self, i, year, cause):
        """Annals of shocks, sacks and lost routes behind a slow fall: the town's own and its route neighbours'."""
        out = []
        for record in reversed(self.annals.about("settlements", i)):
            if year - record["year"] > 300:
                break
            if record["kind"] in ("struck", "sacked", "taken", "battle", "rising", "subdued"):
                out.append(record["id"])
            if len(out) >= 3:
                break
        return out

    # ── shocks ──
    def _strike(self, year, ctx):
        places = ctx.places
        realm_loss: dict[int, list] = {}
        for i, (kept, eid, worst, kind) in self.shocks.items():
            loss = 1 - kept
            if loss < STRIKE_MIN or places.abandoned[i] >= 0:
                continue
            lost = float(places.size[i]) * loss
            aid = -1
            if loss >= NOTE_MIN:
                name = ctx.events.log[eid]["name"] if ctx.events is not None and eid >= 0 else None
                aid = self.annals.add(year, "struck", settlements=[i],
                                      realms=[self.owner[i]] if self.owner[i] >= 0 else [],
                                      figures={"loss": round(loss, 3), "event_type": kind or None, "event_name": name,
                                               "size": int(round(float(places.size[i])))},
                                      events=[eid])
            cause = {"kind": kind or "hard years", "event": eid, "annal": aid}
            places.strike(i, loss, year, cause)
            self.hard[i] = [year, aid if aid >= 0 else None, kind or "land", loss, eid if eid >= 0 else None]
            if loss > DESERT_FROM and aid >= 0:          # the survivors give up on the place
                left = float(places.size[i])
                p = DESERT * (loss - DESERT_FROM) / (1 - DESERT_FROM) * DESERT_SIZE / (DESERT_SIZE + left)
                if rng.uniform(self.seed, "realms.desert", year, [i])[0] < p:
                    places.destroy(i, year, cause, how="blight")
            r = int(self.owner[i])
            if r >= 0:
                realm_loss.setdefault(r, []).append((i, loss, aid, kind, lost))
        self.shocks = {}
        self.hard = {i: h for i, h in sorted(self.hard.items()) if year - h[0] <= 60 and places.abandoned[i] < 0}
        for r, hits in sorted(realm_loss.items()):
            realm = self.realm_list[r]
            if realm["ended"] is not None:
                continue
            members = self._members(r)
            weight = float(places.size[members].sum()) + sum(h[4] for h in hits) or 1.0
            mean = sum(h[4] for h in hits) / weight
            worst = max(hits, key=lambda h: (h[1], -h[0]))
            if worst[0] == realm["capital"] and worst[3] == "plague" and realm["ruler"] is not None:
                u = rng.uniform(self.seed, "realms.plague_ruler", year, [r])[0]
                if u < PLAGUE_RULER * worst[1]:
                    self._ruler_dies(year, r, "plague", causes=[worst[2]], ctx=ctx)
            self._unrest(r, SHOCK_UNREST * mean, worst[2], year)

    # ── land and might ──
    def _land_of(self, ctx):
        terr = ctx.trade.territory if ctx.trade is not None else np.full(self.L, -1)
        ok = terr >= 0
        row_realm = np.full(self.L, -1, np.int32)
        own = np.where(ok, self.owner[np.maximum(terr, 0)] if self.owner.size else -1, -1)
        row_realm[ok] = own[ok]
        pop = ctx.peoples.pop.sum(0)
        R = len(self.realm_list)
        have = row_realm >= 0
        people = np.bincount(row_realm[have], pop[have], minlength=R) if R else np.zeros(0)
        area = np.bincount(row_realm[have], self.world.area_km2[have], minlength=R) if R else np.zeros(0)
        tech = np.zeros(R)
        field = np.zeros(R)
        if R and have.any():
            bits = np.array([bin(m).count("1") for m in range(16)], float)
            t = (bits[ctx.peoples.tech.astype(np.intp)] * ctx.peoples.pop).sum(0)
            tech = np.divide(np.bincount(row_realm[have], t[have], minlength=R), people, out=np.zeros(R),
                             where=people > 0)
            if ctx.magic_on:
                f = ctx.magic_field * pop
                field = np.divide(np.bincount(row_realm[have], f[have], minlength=R), people, out=np.zeros(R),
                                  where=people > 0)
        arms, wealth = np.zeros(R), np.full(R, 0.5)
        if self.economy is not None and R and have.any():
            for values, out, fill in ((self.economy.row_arms(terr), arms, 0.0), (self.economy.row_wealth(terr), wealth, 0.5)):
                mean = np.divide(np.bincount(row_realm[have], (values * pop)[have], minlength=R), people, out=np.full(R, fill),
                                 where=people > 0)
                out[:] = mean
        self._land = SimpleNamespace(row_realm=row_realm, people=people, area=area, tech=tech, field=field, arms=arms,
                                     wealth=wealth)

    def _members(self, r) -> np.ndarray:
        return np.flatnonzero(self.owner == r)

    @staticmethod
    def _standing(i, places) -> bool:
        """Lived in and not emptied (a razed or ruined town is no longer fought over, sacked or risen in)."""
        return places.abandoned[i] < 0 and places.size[i] >= ABANDON

    def _might(self, r, row, ctx, alone=False) -> float:
        """A realm's might at a land row (with its partner's share in a personal union, unless `alone`)."""
        realm = self.realm_list[r]
        land = self._land
        people = float(land.people[r]) if r < land.people.size else 0.0
        s = realm["species"]
        martial = skilled(self.ruler_list[realm["ruler"]], "martial") if realm["ruler"] is not None else 0.3
        quality = ((1 + TECH_WAR * float(land.tech[r])) * (1 + MARTIAL * martial)
                   * (1 + ARMS_WAR * float(land.arms[r])) * (1 + WEALTH_WAR * (float(land.wealth[r]) - 0.5))
                   * (1 + MAGIC_WAR * self.affinity[s] * float(land.field[r]))
                   * (1 - UNREST_WEAKENS * min(realm["unrest"], 1.0))
                   * (1.0 + (self.characters.power(r) if self.characters is not None else 0.0)))
        km = float(ctx.km(ctx.places.row[realm["capital"]], [row])[0])
        if self.politics is not None:                     # the regime's levy, a bankrupt realm's thin ranks, hired swords
            quality *= (self.politics.mods(realm)["levy"] * self.politics.levy_factor(realm)
                        * self.politics.hired_factor(realm, self.year))
        might = LEVY * people * self.warlike[s] * quality * math.exp(-km / REACH_KM)
        if not alone and realm.get("union") is not None:      # the other crown of the same ruler sends its share
            p = self._partner(r)
            if p is not None and not self._warring(r, p):
                might += UNION_MIGHT * self._might(p, row, ctx, alone=True)
        return might

    def _town_people(self, i, ctx) -> float:
        """People of a town's hinterland (as trade counted them at its last rebuild), at least the town."""
        market = float(ctx.places.market[i]) if i < ctx.places.market.size else 0.0
        return max(market, float(ctx.places.size[i]))

    # ── rulers ──
    def _new_ruler(self, year, r, how, ctx, house=None, age=None, causes=(), predecessor=None, person=None,
                   extra=None, twin=None) -> int:
        """`person`: a character (characters.py) who takes the throne as themselves (a coup, a named heir).
        `twin`: a ruler of another realm who takes this throne too (a personal union): the same person."""
        realm = self.realm_list[r]
        s = realm["species"]
        rid = len(self.ruler_list)
        u = rng.uniform(self.seed, "realms.ruler", year, rid * 16 + np.arange(10))
        span = self.lifespan[s]
        if person is not None:
            age = float(year - person["born"])
        if age is None:
            age = (ACCESSION[0] + (ACCESSION[1] - ACCESSION[0]) * u[0]) * span
        # the age at death, drawn from SPAN given that the ruler is alive at `age`: an old heir has some years
        # left, not one
        low, high = max(SPAN[0] * span, age), max(SPAN[1] * span, age + 0.1 * span)
        death = low + (high - low) * u[1]
        lid = realm["lang_id"]
        name, meaning = self.namer.person(lid, "realms.ruler_name", year, rid)
        traits = {k: round(float(v), 3) for k, v in zip(("martial", "ambition", "justice", "zeal", "cruelty", "ability"),
                                                         u[2:8])}
        if person is not None:
            name, meaning, death = person["name"], person["meaning"], max(person["death_age"], age + 3.0)
            a = person["attrs"]
            traits = {"martial": (a["might"] - 1) / 9, "ambition": (a["ambition"] - 1) / 9, "justice": (a["charm"] - 1) / 9,
                      "zeal": (a["zeal"] - 1) / 9, "cruelty": 1 - (a["mercy"] - 1) / 9, "ability": (a["wisdom"] - 1) / 9}
            traits = {k: round(float(v), 3) for k, v in traits.items()}
        if twin is not None:
            t = self.ruler_list[twin]
            age, name, meaning = float(year - t["born"]), t["name"], t.get("meaning", "")
            death, traits = float(t["death_age"]), dict(t["traits"])
        same = [x for x in realm["rulers"] if self.ruler_list[x]["name"] == name]
        house = house or f"{name}"
        self.ruler_list.append({"id": rid, "name": name, "meaning": meaning, "number": len(same) + 1, "realm": r,
                           "house": house, "born": int(round(year - age)), "crowned": int(year), "died": None,
                           "end": None, "how": how, "traits": traits, "death_age": round(float(death), 1),
                           "deeds": {"won": 0, "lost": 0, "sacked": 0, "razed": 0, "crushed": 0, "wars": 0,
                                     "joined": 0, "capital_lost": 0, "converted": 0},
                           "epithet": None, "species": s, "skill": {"rule": 0.0, "war": 0.0}})
        if twin is not None:
            self.ruler_list[rid]["twin"] = int(twin)
            self.ruler_list[rid]["skill"] = dict(self.ruler_list[twin].get("skill", {"rule": 0.0, "war": 0.0}))
            self.ruler_list[twin]["twin"] = rid
        realm["rulers"].append(rid)
        realm["ruler"] = rid
        self.annals.add(year, "crowned", realms=[r], rulers=[rid] + ([predecessor] if predecessor is not None else []),
                        figures={"age": int(round(age)), "how": how, "house": house, **(extra or {})}, causes=causes)
        return rid

    def _rulers(self, year, ctx):
        still = []
        for rid in self.deposed:                      # a fallen realm's last ruler lives out the years left
            ruler = self.ruler_list[rid]
            if year - ruler["born"] >= ruler["death_age"]:
                ruler["died"] = int(year)
            else:
                still.append(rid)
        self.deposed = still
        for realm in self.realm_list:
            if realm["ended"] is not None or realm["ruler"] is None:
                continue
            ruler = self.ruler_list[realm["ruler"]]
            if self.politics is not None:                # practice: a ruler grows into the office
                sk = ruler.setdefault("skill", {"rule": 0.0, "war": 0.0})
                sk["rule"] = round(min(1.0, sk["rule"] + SKILL_RULE), 3)
            age = year - ruler["born"]
            if age >= ruler["death_age"]:
                span = self.lifespan[realm["species"]]
                self._ruler_dies(year, realm["id"], "old age" if age >= OLD * span else "natural", ctx=ctx)
            elif self.politics is not None:               # a chosen ruler serves a term (a little longer or shorter by chance)
                term = self.politics.term(realm)
                if term and year - ruler["crowned"] >= term * (
                        0.7 + 0.6 * rng.uniform(self.seed, "realms.term", ruler["crowned"], [ruler["id"]])[0]):
                    self.term_ends(year, realm["id"], "term")

    def _ruler_dies(self, year, r, how, ctx, causes=(), by=None, person=None):
        realm = self.realm_list[r]
        rid = realm["ruler"]
        if rid is None:
            return
        ruler = self.ruler_list[rid]
        ruler["died"], ruler["end"] = int(year), how
        ruler["epithet"] = self._epithet(ruler, realm)
        age = year - ruler["born"]
        aid = self.annals.add(year, "ruler_died", realms=[r], rulers=[rid],
                              figures={"age": int(age), "how": how, "reign": year - ruler["crowned"],
                                       "epithet": ruler["epithet"]}, causes=causes)
        realm["ruler"] = None
        if realm["ended"] is not None:
            return
        if realm.get("union") is not None and self._union_ends(year, r, rid, how, aid, ctx):
            return                                              # (merged into the other crown)
        if how == "overthrown":
            self._new_ruler(year, r, "coup" if person is not None else "usurper", ctx, causes=[aid], predecessor=rid,
                            person=person)
            realm["renewed"] = (3 * realm["renewed"] + year) // 4
            return
        if self.politics is not None and self.politics.succession(realm) != "heir":
            self._elect(year, r, rid, aid, ctx)                 # a regime that chooses its rulers
            return
        span = self.lifespan[realm["species"]]
        heir = self.characters.named_heir(r, year) if (self.characters is not None and self.politics is not None) else None
        if heir is not None:                                     # the named heir (a character) succeeds, or the throne is contested
            self._heir_succeeds(year, r, rid, aid, heir, ctx, ruler)
            return
        u = rng.uniform(self.seed, "realms.heir", year, [rid * 2, rid * 2 + 1])
        if u[0] < HEIR:
            heir_age = max(0.0, age - (0.2 + 0.25 * u[1]) * span)
            while heir_age > HEIR_OLD * span:          # an old ruler has outlived the son: a grandchild follows
                heir_age -= 0.25 * span
            if heir_age < ADULT * span:
                nid = self._new_ruler(year, r, "child", ctx, house=ruler["house"], age=heir_age, causes=[aid],
                                      predecessor=rid)
                self._unrest(r, REGENCY, self.annals.log[-1]["id"], year)
            else:
                self._new_ruler(year, r, "heir", ctx, house=ruler["house"], age=heir_age, causes=[aid],
                                predecessor=rid)
            return
        crisis = self.annals.add(year, "succession_crisis", realms=[r], rulers=[rid], causes=[aid])
        self._unrest(r, CRISIS, crisis, year)
        self._succeed_in_doubt(year, r, rid, crisis, ctx, "chosen")
        realm["renewed"] = (3 * realm["renewed"] + year) // 4

    def _succeed_in_doubt(self, year, r, rid, crisis, ctx, how, person=None, house=None) -> int:
        """The throne is in doubt: a house that married into the realm may press its claim (and if that house rules
        another realm now, its ruler takes this throne too: a personal union), else a ruler is chosen (or `person`, a
        contested heir, keeps it)."""
        realm = self.realm_list[r]
        claim = self.politics.claimant(realm, year) if self.politics is not None else None
        if claim is not None and rng.uniform(self.seed, "realms.claim", year, [rid])[0] < CLAIM:
            head = self._union_head(r, claim)
            if head is not None:
                return self._unite(year, r, head, claim, crisis, rid, ctx)
            return self._new_ruler(year, r, "claim", ctx, house=claim["house"], causes=[crisis], predecessor=rid,
                                   extra={"claim_realm": claim["realm"]})
        if person is not None:
            nid = self._new_ruler(year, r, "heir", ctx, house=house, causes=[crisis], predecessor=rid, person=person)
            self.characters.crowned(person, nid, r, year)
            return nid
        return self._new_ruler(year, r, how, ctx, causes=[crisis], predecessor=rid)

    # ── named heirs (characters.py) ──
    def _heir_succeeds(self, year, r, rid, aid, heir, ctx, ruler) -> None:
        """The named heir takes the throne; a weak or idle heir's accession may be contested (HEIR_TRAITS)."""
        span = self.lifespan[self.realm_list[r]["species"]]
        contest = HEIR_CONTEST * max(0.0, 1.0 + sum(HEIR_TRAITS.get(t, 0.0) for t in heir["traits"]))
        u = rng.uniform(self.seed, "realms.heir_contest", year, [rid])[0]
        if u < contest:
            crisis = self.annals.add(year, "succession_crisis", realms=[r], rulers=[rid], causes=[aid],
                                     figures={"heir": heir["name"]}, why=["heir"])
            self._unrest(r, CRISIS, crisis, year)
            self._succeed_in_doubt(year, r, rid, crisis, ctx, "chosen", person=heir, house=ruler["house"])
            return
        young = year - heir["born"] < ADULT * span
        nid = self._new_ruler(year, r, "child" if young else "heir", ctx, house=ruler["house"], causes=[aid],
                              predecessor=rid, person=heir)
        self.characters.crowned(heir, nid, r, year)
        if young:
            self._unrest(r, REGENCY, self.annals.log[-1]["id"], year)

    # ── personal unions ──
    def _partner(self, r) -> int | None:
        """The realm that shares r's ruler (a personal union), if it still stands."""
        u = self.realm_list[r].get("union")
        if u is None:
            return None
        p = int(u["with"])
        return p if self.realm_list[p]["ended"] is None else None

    def _union_head(self, r, claim) -> int | None:
        """The ruler of the claimant's realm, if the claiming house rules it still and it can take a second crown."""
        o = int(claim["realm"])
        if o == r or not 0 <= o < len(self.realm_list):
            return None
        ro, realm = self.realm_list[o], self.realm_list[r]
        if ro["ended"] is not None or ro["ruler"] is None or ro.get("union") is not None or realm.get("union") is not None:
            return None
        head = self.ruler_list[ro["ruler"]]
        return head["id"] if head["house"] == claim["house"] else None

    def _unite(self, year, r, head, claim, crisis, rid, ctx) -> int:
        """The claimant's ruler takes this throne too: two realms, one ruler. They keep their realms and do not fight."""
        o = int(claim["realm"])
        nid = self._new_ruler(year, r, "union", ctx, house=claim["house"], causes=[crisis], predecessor=rid,
                              extra={"claim_realm": o}, twin=head)
        aid = self.annals.add(year, "personal_union", realms=[o, r], rulers=[head, nid],
                              figures={"how": "formed", "house": claim["house"]}, causes=[crisis], why=["claim"])
        self.realm_list[o]["union"] = {"with": r, "since": int(year), "senior": True, "annal": aid}
        self.realm_list[r]["union"] = {"with": o, "since": int(year), "senior": False, "annal": aid}
        for w in self._at_war(r):
            if o in (self.war[w]["a"], self.war[w]["b"]):
                self._peace(year, self.war[w], "union", ctx)
        return nid

    def _union_ends(self, year, r, rid, how, aid, ctx) -> bool:
        """The shared ruler is gone from realm r's throne. A death ends the reign in both realms: they become one (the
        junior realm joins the senior) or part, each choosing its own ruler. Overthrown in one, the ruler keeps the
        other. True if realm r was merged away (nothing more to do for it)."""
        u = self.realm_list[r]["union"]
        p = int(u["with"])
        rp = self.realm_list[p]
        self.realm_list[r]["union"] = None
        if rp.get("union") is not None and int(rp["union"]["with"]) == r:
            rp["union"] = None
        if rp["ended"] is not None:
            return False
        twin = self.ruler_list[rid].get("twin")
        same = twin is not None and rp["ruler"] == twin
        dead = how not in ("overthrown", "term ended")
        merge = (dead and same and how in ("old age", "natural") and self.politics is not None
                 and rng.uniform(self.seed, "realms.union_end", year, [min(r, p)])[0] < UNION_MERGE)
        senior, junior = (r, p) if u["senior"] else (p, r)
        self.annals.add(year, "personal_union", realms=[senior, junior], rulers=[rid],
                        figures={"how": "merged" if merge else "parted", "death": how},
                        causes=[aid] + ([u["annal"]] if u.get("annal") is not None else []))
        if merge:
            self._merge(year, junior, senior, ctx, aid)
        if dead and same and rp["ended"] is None:            # the same person: the other throne is empty too
            self._ruler_dies(year, p, how, ctx, causes=[aid])
        return merge and junior == r

    def _merge(self, year, junior, senior, ctx, cause) -> None:
        """The junior realm of a union joins the senior: its towns change hands peacefully, and it ends."""
        rj = self.realm_list[junior]
        members = self._members(junior)
        for i in members.tolist():
            self.owner[i], self.taken_by[i], self.joined[i] = senior, -1, year
            self.loyal[i] = max(float(self.loyal[i]), 0.6)
        rj["ended"], rj["end"] = int(year), "union"
        if rj["ruler"] is not None:
            twin = self.ruler_list[rj["ruler"]]
            twin["died"] = twin["died"] or int(year)
            twin["end"] = twin["end"] or "union"
        rj["ruler"] = None
        for w in self._at_war(junior):
            self._peace(year, self.war[w], "union", ctx)

    def _elect(self, year, r, rid, aid, ctx) -> None:
        """The ruler's place is filled by the regime's way (elected, the strongest, chosen by the faithful) rather than
        by an heir; now and then the choice is contested."""
        realm = self.realm_list[r]
        mode = self.politics.succession(realm)
        ruler = self.ruler_list[rid]
        u = rng.uniform(self.seed, "realms.succession", year, [rid * 2, rid * 2 + 1])
        p = SUCCESSION_CRISIS[mode] * self.politics.mods(realm)["crisis"] * self.politics.crisis_factor(realm, ruler)
        how = {"elected": "elected", "strongest": "strongest", "chosen": "chosen"}[mode]
        if u[0] < p:
            crisis = self.annals.add(year, "succession_crisis", realms=[r], rulers=[rid], causes=[aid])
            self._unrest(r, CRISIS * (0.6 if mode == "elected" else 1.0), crisis, year)
            nid = self._succeed_in_doubt(year, r, rid, crisis, ctx, how)
        else:
            nid = self._new_ruler(year, r, how, ctx, causes=[aid], predecessor=rid)
        if mode == "strongest":                                # the strongest is stronger than most
            t = self.ruler_list[nid]["traits"]
            t["martial"] = round(0.4 + 0.6 * t["martial"], 3)
            t["ability"] = round(0.3 + 0.7 * t["ability"], 3)
        realm["renewed"] = (realm["renewed"] + year) // 2 if mode == "elected" else (3 * realm["renewed"] + year) // 4

    def term_ends(self, year, r, why, causes=()) -> None:
        """A ruler leaves office alive (a term ended, or a reform changed how rulers are chosen); the next is chosen."""
        realm = self.realm_list[r]
        rid = realm["ruler"]
        if rid is None or realm["ended"] is not None:
            return
        ruler = self.ruler_list[rid]
        ruler["end"], ruler["reign_end"] = "term ended", int(year)
        ruler["epithet"] = self._epithet(ruler, realm)
        aid = self.annals.add(year, "ruler_left", realms=[r], rulers=[rid],
                              figures={"age": int(year - ruler["born"]), "reign": year - ruler["crowned"], "why": why,
                                       "epithet": ruler["epithet"]}, causes=causes)
        self.deposed.append(rid)
        realm["ruler"] = None
        if realm.get("union") is not None:
            self._union_ends(year, r, rid, "term ended", aid, None)
        if self.politics.succession(realm) == "heir":         # (the regime now has no way to choose: an heir-less line)
            self._new_ruler(year, r, "chosen", None, causes=[aid], predecessor=rid)
        else:
            self._elect(year, r, rid, aid, None)

    def coup_by(self, year, r, person, peoples) -> int | None:
        """A character takes the throne from the ruler (characters.py): the old ruler is overthrown, the character
        rules in their own name, and the regime may become a dictatorship. Returns the new ruler's id."""
        realm = self.realm_list[r]
        old = realm["ruler"]
        if realm["ended"] is not None or old is None:
            return None
        aid = self.annals.add(year, "coup", realms=[r], rulers=[old],
                              figures={"who": person["name"], "calling": person["calling"]},
                              causes=self._recent(realm, year, 2), why=["unrest" if realm["unrest"] > 0.4 else "ambition"])
        first = len(self.annals.log)
        self._ruler_dies(year, r, "overthrown", None, causes=[aid], person=person)
        if self.politics is not None:
            ctx = SimpleNamespace(year=year, places=self.places, peoples=peoples)
            self.politics.after_overthrow(year, r, ctx, [first])
        return realm["ruler"]

    def defect(self, year, r, town, to, person) -> int | None:
        """A general takes a town over to another realm (characters.py)."""
        realm = self.realm_list[r]
        if self.owner[town] != r or realm["ended"] is not None or self.realm_list[to]["ended"] is not None \
                or town == realm["capital"]:
            return None
        self.owner[town], self.loyal[town], self.joined[town] = to, 0.7, year
        self.lost_by[town], self.taken_by[town] = r, -1
        aid = self.annals.add(year, "defection", realms=[r, to], settlements=[town],
                              rulers=[x for x in (realm["ruler"],) if x is not None],
                              figures={"who": person["name"], "calling": person["calling"]},
                              causes=self._recent(realm, year, 1), why=["unrest" if realm["unrest"] > 0.3 else "ambition"])
        self._unrest(r, LOST_TOWN, aid, year)
        return aid

    def _epithet(self, ruler, realm) -> str | None:
        d, t = ruler["deeds"], ruler["traits"]
        span = self.lifespan[realm["species"]]
        age = (ruler["died"] or self.year) - ruler["born"]
        reign = (ruler["died"] or self.year) - ruler["crowned"]
        if realm["ended"] is not None and realm["ended"] <= (ruler["died"] or self.year) and realm["ruler"] == ruler["id"]:
            return "the Last"
        if d["won"] >= 3:
            return "the Conqueror"
        if d["razed"] >= 1 or (d["sacked"] >= 2 and t["cruelty"] >= 0.6):
            return "the Cruel"
        if d["capital_lost"]:
            return "the Unlucky"
        if d["crushed"] >= 2:
            return "the Hammer"
        if d["converted"] and t["zeal"] >= 0.6:
            return "the Pious"
        if d["joined"] >= 4 and reign >= 0.2 * span:
            return "the Great"
        if age < 0.3 * span:
            return "the Young"
        if reign >= 0.7 * span:
            return "the Old"
        if t["justice"] >= 0.95 and not d["wars"]:
            return "the Just"
        return None

    # ── founding and joining ──
    def _found(self, year, ctx):
        places, trade = ctx.places, ctx.trade
        ids = places.living_ids()
        if ids.size == 0:
            return
        free = ids[(self.owner[ids] < 0) & (places.size[ids] >= FOUND_SIZE * self.found_size.min())]
        if free.size == 0:
            return
        pop, farm = ctx.peoples.pop, ctx.peoples.farming
        u = rng.uniform(self.seed, "realms.found", year, free)
        for k, i in enumerate(free.tolist()):
            if self.owner[i] >= 0 or places.abandoned[i] >= 0:
                continue
            row = places.row[i]
            people = pop[:, row].sum()
            share = float((pop[:, row] * farm[:, row]).sum() / people) if people > 0 else 0.0
            dom = int(np.argmax(pop[:, row]))
            need = FOUND_SIZE * self.found_size[dom]
            if share < self.found_farming[dom] or places.size[i] < need:
                continue
            hazard = FOUND_RATE * self.rate * math.sqrt(places.size[i] / need) * EVERY
            if u[k] >= hazard:
                continue
            nbrs = [j for j, _ in trade.neighbours(i)
                    if self.owner[j] < 0 and places.abandoned[j] < 0 and places.size[j] < places.size[i]]
            joining = []
            if nbrs:
                v = rng.uniform(self.seed, "realms.found_join", year, np.array(nbrs) * 2 + 1)
                likeness = [self._likeness(i, j, ctx) for j in nbrs]
                joining = [j for j, x, l in zip(nbrs, v.tolist(), likeness) if x < 0.3 + 0.5 * l]
            if not joining and self.found_size[dom] >= LONE_SIZE:      # a people of small holds may found a realm of one town
                continue
            self._new_realm(year, i, joining, ctx)

    def _new_realm(self, year, capital, joining, ctx, parent=None, causes=(), how="rose", ruler_how="founder"):
        places = ctx.places
        r = len(self.realm_list)
        s = int(places.species[capital])
        row = int(places.row[capital])
        lid = self.namer.language(s, row)
        name, meaning = self._realm_name(lid, year, r)
        self.realm_list.append({"id": r, "name": name, "meaning": meaning, "species": s, "lang_id": lid,
                           "language": self.namer.language_name(lid), "capital": int(capital),
                           "first_capital": int(capital), "founded": int(year), "ended": None, "end": None,
                           "parent": parent, "ruler": None, "rulers": [], "faith": int(self.belief.held[capital]),
                           "unrest": 0.0, "strains": [], "renewed": int(year), "peak_towns": 1, "peak_people": 0.0, "peak_year": int(year),
                           "towns": 1, "people": 0.0, "share": 0.0, "wars": [],
                           "titles": [[int(year), "kingdom" if joining else "city"]]})
        self.owner[capital], self.loyal[capital], self.joined[capital] = r, 1.0, year
        self.taken_by[capital] = -1
        aid = self.annals.add(year, "realm_founded", realms=[r] + ([parent] if parent is not None else []),
                              settlements=[capital] + list(joining), figures={"how": how, "towns": 1 + len(joining)},
                              causes=causes)
        self._new_ruler(year, r, ruler_how, ctx, causes=[aid])
        for j in joining:
            self.owner[j], self.loyal[j], self.joined[j] = r, 0.7, year
            self.taken_by[j] = -1
        if self.politics is not None:
            self.politics.found(self.realm_list[r], ctx, how, parent, joining)
        return r

    def _realm_name(self, lid, year, r) -> tuple[str, str]:
        taken = {x["name"] for x in self.realm_list}
        u = rng.uniform(self.seed, "realms.name", year, r * 32 + np.arange(24))
        taken |= {x["name"] for x in self.ruler_list}
        for t in range(12):
            heads = REALM_HEADS if t < 3 else REALM_HEADS + REALM_MORE
            head = heads[int(u[2 * t] * len(heads))]
            noun = REALM_NOUNS[int(u[2 * t + 1] * len(REALM_NOUNS))]
            name = self.namer.compose(lid, head, noun)
            if name not in taken:
                return name, f"{head} {noun}"
        n = 2                                  # (rare: some 200 pairs per tongue all taken)
        while f"{name} {n}" in taken:
            n += 1
        return f"{name} {n}", f"{head} {noun}"

    def _likeness(self, i, j, ctx) -> float:
        """0..1: how alike two towns' people are (species, tongue, faith)."""
        places = ctx.places
        x = 1.0
        si, sj = int(places.species[i]), int(places.species[j])
        if si != sj:
            x *= LIKE_SPECIES
        else:
            li, lj = self.namer.language(si, places.row[i]), self.namer.language(sj, places.row[j])
            if li != lj:
                fam = ctx_family(self.namer.tongues, li, lj)
                x *= LIKE_TONGUE if fam else LIKE_FAMILY
        fi, fj = int(self.belief.held[i]), int(self.belief.held[j])
        if fi >= 0 and fj >= 0 and fi != fj:
            x *= LIKE_FAITH
        return x

    def _join(self, year, ctx):
        places, trade = ctx.places, ctx.trade
        sea_from: dict[int, dict] = {}                # free town -> {realm: its ports a sea route joins to it}
        if self.politics is not None and trade.a.size:
            for k in np.flatnonzero(trade.sea).tolist():
                for x, y in ((int(trade.a[k]), int(trade.b[k])), (int(trade.b[k]), int(trade.a[k]))):
                    if self.owner[x] >= 0 and self.owner[y] < 0:
                        sea_from.setdefault(y, {}).setdefault(int(self.owner[x]), []).append(x)
        for realm in self.realm_list:
            if realm["ended"] is not None:
                continue
            r = realm["id"]
            members = self._members(r)
            cands = sorted({j for i in members.tolist() for j, _ in trade.neighbours(i)
                            if self.owner[j] < 0 and places.abandoned[j] < 0})
            if not cands:
                continue
            people = float(self._land.people[r]) if r < self._land.people.size else 0.0
            cap_row = places.row[realm["capital"]]
            km = ctx.km(cap_row, places.rows_of(cands))
            u = rng.uniform(self.seed, "realms.join", year, np.array(cands) * 4 + r % 4)
            v = rng.uniform(self.seed, "realms.subdue", year, np.array(cands) * 4 + r % 4)
            pm = self.politics.mods(realm) if self.politics is not None else None
            for k, j in enumerate(cands):
                if self.owner[j] >= 0:
                    continue
                town = self._town_people(j, ctx)
                pull = people / (people + JOIN_WEIGHT * town)
                like = self._likeness(realm["capital"], j, ctx)
                over_sea = pm is not None and r in sea_from.get(j, ())
                dist = km[k]
                if over_sea and realm["stance"] == "colonialist":        # a colony is held from its port, not from the far capital
                    dist = min(float(ctx.km(places.row[x], places.rows_of([j]))[0]) for x in sea_from[j][r])
                near = math.exp(-dist / (HOLD_KM * pm["reach"])) if pm is not None else math.exp(-dist / HOLD_KM)
                p = JOIN * self.rate * like * near * pull * EVERY
                if pm is not None:                      # the stance: expansionists gather, the colonialist reaches over water
                    p *= pm["join"] * (pm["sea_join"] if over_sea else 1.0)
                if u[k] < p:
                    how = "willing" if like >= 0.6 else "cowed"
                    if over_sea and realm["stance"] == "colonialist":
                        how = "colony"
                    self.owner[j], self.loyal[j], self.joined[j] = r, 0.75 if how == "willing" else 0.5, year
                    self.taken_by[j] = -1
                    if realm["ruler"] is not None:
                        self.ruler_list[realm["ruler"]]["deeds"]["joined"] += 1
                    self.annals.add(year, "joined", realms=[r], settlements=[j],
                                    rulers=[realm["ruler"]] if realm["ruler"] is not None else [],
                                    figures={"how": how})
                    continue
                if realm["ruler"] is None:
                    continue
                ruler = self.ruler_list[realm["ruler"]]
                strong = pull > 0.8
                q = SUBDUE * self.war_rate * self.warlike[realm["species"]] * (0.5 + ruler["traits"]["ambition"]) \
                    * near * EVERY
                if pm is not None:
                    q *= pm["subdue"] * (pm["sea_join"] if over_sea else 1.0)
                if strong and v[k] < q:
                    self._subdue(year, r, j, ctx)

    # ── colonies at new sites ──
    def _landmass(self) -> np.ndarray:
        """(L,) a number for each piece of land joined by land edges (a sea hop does not join): what lies across water."""
        w = self.world
        if getattr(self, "_mass_of", None) is not None and self._mass_of[0] is w:
            return self._mass_of[1]
        lab = np.arange(w.size)
        land = ~np.asarray(w.edge_sea, bool)
        a, b = w.edge_src[land], w.edge_dst[land]
        while True:                                       # label propagation: each row takes its smallest neighbour's label
            m = np.minimum(lab[a], lab[b])
            new = lab.copy()
            np.minimum.at(new, a, m)
            np.minimum.at(new, b, m)
            new = new[new]
            if np.array_equal(new, lab):
                break
            lab = new
        self._mass_of = (w, lab)
        return lab

    def _colonies(self, year, ctx):
        """A colonialist realm with coin in hand founds a town on an empty coast across the water from one of its ports
        (settlements.found_at; annals `colony_founded`). The best land among the sites in reach is chosen, with a little
        chance."""
        found_at = getattr(ctx.places, "found_at", None)
        if found_at is None:
            return
        places, w = ctx.places, self.world
        rate = self.politics.rate
        mass = None
        for realm in self.realm_list:
            if realm["ended"] is not None or realm.get("stance") != "colonialist" or realm.get("bankrupt"):
                continue
            income = float(realm.get("income", 0.0))
            if income <= 0 or float(realm["treasury"]) < COLONY_AT * income:
                continue
            r = realm["id"]
            u = rng.uniform(self.seed, "realms.colony", year, [r * 2, r * 2 + 1])
            if u[0] >= COLONY * rate:
                continue
            ports = [int(i) for i in self._members(r).tolist() if w.coast[places.row[i]] and self._standing(int(i), places)]
            if not ports:
                continue
            mass = self._landmass() if mass is None else mass
            living = places.living_ids()
            lived = places.rows_of(living) if living.size else np.zeros(0, np.int64)
            cand = np.flatnonzero(np.asarray(w.coast, bool) & ~np.asarray(w.ice, bool) & ~np.asarray(w.drowned, bool))
            if cand.size == 0:
                continue
            best, port, best_km = None, None, 0.0
            score_of = np.asarray(w.capacity, float)
            if score_of.ndim == 2:                        # (people the land supports, by way of life: the best of them)
                score_of = score_of.max(0)
            for i in ports:
                prow = int(places.row[i])
                km = ctx.km(prow, cand)
                ok = (km >= COLONY_KM[0]) & (km <= COLONY_KM[1]) & (mass[cand] != mass[prow])
                if not ok.any():
                    continue
                rows = cand[ok]
                if lived.size:                            # an empty coast: no place near it
                    near = np.arccos(np.clip(w.xyz[rows] @ w.xyz[lived].T, -1, 1)).min(1) * EARTH_KM
                    keep = near >= COLONY_GAP_KM
                    rows, kms = rows[keep], km[ok][keep]
                else:
                    kms = km[ok]
                if rows.size == 0:
                    continue
                score = score_of[rows] * (1.0 + 0.3 * rng.uniform(self.seed, "realms.colony_site", year, rows))
                k = int(np.lexsort((rows, -score))[0])
                if best is None or score[k] > best[1]:
                    best, port, best_km = (int(rows[k]), float(score[k])), i, float(kms[k])
            if best is None or best[1] <= 0:
                continue
            row = best[0]
            people = float(np.clip(COLONY_PEOPLE[1] * places.size[port], COLONY_PEOPLE[0], COLONY_PEOPLE[2]))
            j = found_at(row, year, int(realm["species"]), people, why="colony")
            if j is None:
                continue
            j = int(j)
            self._grow(len(places.row))
            if self.economy is not None:                # (the colony has a row in the economy at once, not at its next update)
                self.economy._grow(len(places.row), places)
            self.owner[j], self.loyal[j], self.joined[j] = r, 0.7, year
            self.taken_by[j], self.lost_by[j] = -1, -1
            self.politics.flow(realm, "colony", -COLONY_COST * income)
            if realm["ruler"] is not None:
                self.ruler_list[realm["ruler"]]["deeds"]["joined"] += 1
            self.annals.add(year, "colony_founded", realms=[r], settlements=[j, port],
                            rulers=[realm["ruler"]] if realm["ruler"] is not None else [],
                            figures={"km": int(round(best_km)), "people": int(round(people)), "row": row})

    def _subdue(self, year, r, j, ctx):
        """A free town taken by force in one campaign."""
        places = ctx.places
        realm = self.realm_list[r]
        row = int(places.row[j])
        rows = self._country(row)
        pop = ctx.peoples.pop[:, rows].sum()
        killed = CIVIL_DEATH * 2 * pop
        self._pending(year + 1, rows, CIVIL_DEATH * 2, RAVAGE, year + EVERY)
        self.owner[j], self.loyal[j], self.joined[j] = r, 0.35, year
        self.taken_by[j] = r
        ruler = self.ruler_list[realm["ruler"]]
        ruler["deeds"]["won"] += 1
        if self.politics is not None:
            self.politics.plunder(realm, j, ctx)
        aid = self.annals.add(year, "subdued", realms=[r], settlements=[j], rulers=[realm["ruler"]],
                              figures={"killed": int(round(killed))})
        self.dead_war += killed
        self._maybe_sack(year, r, j, ctx, [aid], war=None, victim=None)

    # ── war ──
    def _neighbours(self, ctx):
        """Pairs of realms (low id, high id) whose towns a route joins: (low ids, high ids), each pair once, sorted;
        and per route its pair's low and high owner (-1 where it joins no two realms)."""
        trade = ctx.trade
        none = np.zeros(0, np.int64)
        if trade.a.size == 0 or self.owner.size == 0:
            return none, none, None, None
        oa, ob = self.owner[trade.a].astype(np.int64), self.owner[trade.b].astype(np.int64)
        cross = (oa >= 0) & (ob >= 0) & (oa != ob)
        lo, hi = np.where(cross, np.minimum(oa, ob), -1), np.where(cross, np.maximum(oa, ob), -1)
        if not cross.any():
            return none, none, lo, hi
        key = np.unique(lo[cross] * 100003 + hi[cross])
        return key // 100003, key % 100003, lo, hi

    def _links(self, ctx, a, b, lo, hi) -> list[tuple[int, int]]:
        """The routes joining realms a < b: (a's town, b's town), in route order."""
        trade = ctx.trade
        out = []
        for k in np.flatnonzero((lo == a) & (hi == b)).tolist():
            x, y = int(trade.a[k]), int(trade.b[k])
            out.append((x, y) if self.owner[x] == a else (y, x))
        return out

    def _at_war(self, r) -> list[int]:
        return [w for w in self.realm_list[r]["wars"] if self.war[w]["ended"] is None]

    def _warring(self, a, b) -> bool:
        return any(self.war[w]["a"] in (a, b) and self.war[w]["b"] in (a, b) for w in self._at_war(a))

    # the most a war's motive can be, less the other's unrest (see _war_hazard): edge, species, faith, lost lands
    MOTIVE_MOST = 1.0 + 0.5 * 3.0 + 0.6 + 1.4 + 0.8 + 2.0 + 2.0 + 0.5 + 4.0

    def _wars(self, year, ctx):
        # campaigns of the wars under way
        for war in self.war:
            if war["ended"] is None and war["began"] < year:
                self._campaign(year, war, ctx)
        # new wars
        los, his, lo, hi = self._neighbours(ctx)
        if los.size == 0:
            return
        ids = los * 100003 + his
        u = rng.uniform(self.seed, "realms.war", year, ids)
        side = rng.uniform(self.seed, "realms.war_side", year, ids)
        # a bound on each pair's chance (ambition at most 1, motive at most MOTIVE_MOST + unrest): most pairs
        # are passed over here without the cost of reckoning their might
        unrest = np.array([x["unrest"] for x in self.realm_list])
        species = np.array([x["species"] for x in self.realm_list], np.int64)
        extra, wm = (MOTIVE_EXTRA, WAR_MOD_MAX) if self.politics is not None else (0.0, 1.0)
        extra += FELLED_MOTIVE
        most = lambda att, dfn: (WAR_RATE * self.war_rate * self.warlike[species[att]] * 1.5
                                 * (self.MOTIVE_MOST + extra + unrest[dfn])) * wm
        bound = (most(los, his) + most(his, los)) * EVERY
        for k in np.flatnonzero(u < bound).tolist():
            a, b, draw, pick = int(los[k]), int(his[k]), float(u[k]), float(side[k])
            if self.realm_list[a]["ended"] is not None or self.realm_list[b]["ended"] is not None:
                continue
            if self._warring(a, b):
                continue
            links = self._links(ctx, a, b, lo, hi)
            ha, why_a, causes_a = self._war_hazard(a, b, links, ctx, 0)
            hb, why_b, causes_b = self._war_hazard(b, a, links, ctx, 1)
            total = (ha + hb) * EVERY
            if draw >= total:
                continue
            if pick * (ha + hb) < ha:
                self._declare(year, a, b, why_a, causes_a, ctx)
            else:
                self._declare(year, b, a, why_b, causes_b, ctx)

    def _war_hazard(self, att, dfn, links, ctx, side):
        """Yearly hazard that `att` attacks `dfn`, and why (tags and annal ids)."""
        ra, rd = self.realm_list[att], self.realm_list[dfn]
        if ra["ruler"] is None or self._at_war(att) and any(self.war[w]["a"] == att for w in self._at_war(att)):
            return 0.0, [], []
        if ra.get("union") is not None and self._partner(att) == dfn:     # one ruler does not fight himself
            return 0.0, [], []
        places = ctx.places
        border = np.array(sorted({p[1] if side == 0 else p[0] for p in links}), np.int64)
        border = border[[self._standing(int(i), places) for i in border.tolist()]] if border.size else border
        if border.size == 0:
            return 0.0, [], []
        km = ctx.km(places.row[ra["capital"]], places.rows_of(border))
        target = int(border[int(np.lexsort((border, km))[0])])
        trow = int(places.row[target])
        ma, md = self._might(att, trow, ctx), self._might(dfn, trow, ctx)
        if ma <= 0 or ma < WAR_MIN_RATIO * md:
            return 0.0, [], []
        ruler = self.ruler_list[ra["ruler"]]["traits"]
        why, causes = [], []
        motive = 1.0
        edge = min(ma / max(md, 1e-9), 4.0)
        if edge > 1.3:
            motive += 0.5 * (edge - 1)
            why.append("stronger")
        if ra["species"] != rd["species"]:
            motive += 0.6
            why.append("other species")
        if ra["faith"] >= 0 and rd["faith"] >= 0 and ra["faith"] != rd["faith"]:
            motive += 0.4 + ruler["zeal"]
            why.append("other faith")
        lost = [i for i in self._members(dfn).tolist() if self.lost_by[i] == att]
        if lost:
            motive += 0.8
            why.append("lost lands")
            record = self.annals.last("settlements", lost[0], ("taken", "subdued", "rising"))
            if record:
                causes.append(record["id"])
        if rd["unrest"] > 0.4:
            motive += rd["unrest"]
            why.append("turmoil")
            causes += self._recent(rd, self.year, 1)
        if self.woods is not None:                         # a woodland people against those who felled the woods
            need = self.woods.need
            if need[ra["species"]] >= WOODLAND and need[rd["species"]] < WOODLAND:
                rows = self._country(trow)
                rows = rows[self.woods.wooded[rows]]
                gone = float(self.woods.cleared[rows].mean()) if rows.size else 0.0
                if gone >= FELLED_AT:
                    motive += FELLED_MOTIVE * gone
                    why.append("felled woods")
                    told = self.woods.told.get(f"people:{dfn}:{ra['species']}")
                    if told is not None:
                        causes.append(told)
        if self.economy is not None:                       # what the war is about: wealth, goods, arms
            wa, wd = self.economy.place_wealth(ra["capital"]), self.economy.place_wealth(target)
            if wd - wa > 0.1:
                motive += PLUNDER * (wd - wa)
                why.append("rich neighbour")
            want, good = self.economy.covets(ra["capital"], target)
            if want > 0.1 and good is not None:
                motive += COVET * want
                why.append("covets " + good)
            if self.economy.place_arms(ra["capital"]) - self.economy.place_arms(target) > 0.25:
                motive += ARMED
                why.append("better arms")
        if self.politics is not None:                      # what the treasury, the stance and the regime add
            rich = (self.economy.place_wealth(target) - self.economy.place_wealth(ra["capital"])) if self.economy is not None else 0.0
            motive = self.politics.war_motives(ra, rd, motive, why, ctx, edge=ma / max(md, 1e-9), rich=rich)
        hazard = WAR_RATE * self.war_rate * self.warlike[ra["species"]] * (0.5 + ruler["ambition"]) * motive
        if self.politics is not None:
            hazard *= self.politics.mods(ra)["war"]
            if self.politics.married(att, dfn, self.year):
                hazard *= MARRIED_WAR
        if self.characters is not None:                    # the rulers' standing with each other (bonds from events)
            standing = self.characters.feud(att, dfn)
            if standing < FEUD:
                hazard *= 1.0 + FEUD_WAR * (FEUD - standing + 0.5)       # (how far past the line, and half a point besides)
                why.append("feud")
            elif standing > ALLY:
                hazard *= ALLY_WAR
        return hazard, why, causes

    def _declare(self, year, att, dfn, why, causes, ctx, forced=False):
        wid = len(self.war)
        ra, rd = self.realm_list[att], self.realm_list[dfn]
        aid = self.annals.add(year, "war", realms=[att, dfn],
                              rulers=[x for x in (ra["ruler"], rd["ruler"]) if x is not None],
                              figures={"forced": forced}, causes=causes, why=why or ["ambition"])
        self.war.append({"id": wid, "a": att, "b": dfn, "began": int(year), "ended": None, "annal": aid,
                         "turns": 0, "won": 0, "lost": 0, "taken": [], "dead": 0.0, "outcome": None,
                         "why": list(why)})
        ra["wars"].append(wid)
        rd["wars"].append(wid)
        if ra["ruler"] is not None:
            self.ruler_list[ra["ruler"]]["deeds"]["wars"] += 1
        return wid

    def _campaign(self, year, war, ctx):
        places = ctx.places
        att, dfn = war["a"], war["b"]
        ra, rd = self.realm_list[att], self.realm_list[dfn]
        if ra["ended"] is not None or rd["ended"] is not None:
            self._peace(year, war, "ended", ctx)
            return
        war["turns"] += 1
        targets = self._front(att, dfn, ctx)
        if not targets:
            self._peace(year, war, "no front", ctx)
            return
        cap_row = places.row[ra["capital"]]
        km = ctx.km(cap_row, places.rows_of(targets))
        target = int(targets[int(np.lexsort((targets, km))[0])])
        trow = int(places.row[target])
        ma, md = self._might(att, trow, ctx), self._might(dfn, trow, ctx)
        k = BATTLE_POWER
        walls = DEFENCE if self.mining is None else DEFENCE * self.mining.defence(trow, ctx.peoples.pop)
        if self.politics is not None:
            walls *= self.politics.mods(rd)["defence"]
        p = ma ** k / (ma ** k + (walls * md) ** k) if ma > 0 else 0.0
        u = rng.uniform(self.seed, "realms.battle", year, war["id"] * 8 + np.arange(6))
        won = u[0] < p
        field_a, field_d = FIELD_SHARE * ma / max(self._quality_scale(att, trow, ctx), 1e-9), \
            FIELD_SHARE * md / max(self._quality_scale(dfn, trow, ctx), 1e-9)
        dead_a = field_a * (DEAD_WINNER if won else DEAD_LOSER)
        dead_d = field_d * (DEAD_LOSER if won else DEAD_WINNER)
        rows = self._country(trow)
        civil = CIVIL_DEATH * float(ctx.peoples.pop[:, rows].sum())
        if self.politics is not None:                      # what the battle cost each side
            self.politics.campaign_cost(ra, field_a, won)
            self.politics.campaign_cost(rd, field_d, False)
        self._levy_dead(year, att, dead_a)
        self._levy_dead(year, dfn, dead_d)
        self._pending(year + 1, rows, CIVIL_DEATH, RAVAGE, year + EVERY)
        total = dead_a + dead_d + civil
        war["dead"] += total
        self.dead_war += total
        winner, loser = (att, dfn) if won else (dfn, att)
        if self.politics is not None:                            # practice: a battle teaches both rulers war
            for x in (ra, rd):
                if x["ruler"] is not None:
                    sk = self.ruler_list[x["ruler"]].setdefault("skill", {"rule": 0.0, "war": 0.0})
                    sk["war"] = round(min(1.0, sk["war"] + SKILL_WAR), 3)
        battle = self.annals.add(year, "battle", realms=[att, dfn], settlements=[target],
                                 rulers=[x for x in (ra["ruler"], rd["ruler"]) if x is not None],
                                 figures={"soldiers": [int(round(field_a)), int(round(field_d))],
                                          "dead": [int(round(dead_a)), int(round(dead_d))],
                                          "civilians": int(round(civil)), "winner": winner},
                                 causes=[war["annal"]])
        lr = self.realm_list[loser]["ruler"]
        if lr is not None and self.ruler_list[lr]["traits"]["martial"] >= 0.6 and u[1] < RULER_FALLS:
            self._ruler_dies(year, loser, "battle", ctx, causes=[battle])
        self._unrest(loser, LOST_BATTLE, battle, year)
        if won:
            war["won"] += 1
            self._take(year, att, dfn, target, ctx, battle, war)
        else:
            war["lost"] += 1
        if self.realm_list[dfn]["ended"] is not None:
            self._peace(year, war, "conquered", ctx)
            if self.politics is not None:
                self.politics.after_conquest(year, att, ctx, [battle])
            return
        if self.politics is not None and war["ended"] is None and self.politics.bribe(year, war, dfn if won else att, ctx):
            self._peace(year, war, "bought", ctx)
            return
        q = PEACE + PEACE_TURN * war["turns"] + PEACE_LOST * war["lost"]
        if won:
            q *= 2
        if self.politics is not None:
            q *= math.sqrt(self.politics.mods(ra)["peace"] * self.politics.mods(rd)["peace"])
        if u[2] < q:
            self._peace(year, war, "peace", ctx)

    def _quality_scale(self, r, row, ctx):
        """Might per soldier at a row (so that might / this = soldiers there)."""
        realm = self.realm_list[r]
        people = float(self._land.people[r]) if r < self._land.people.size else 0.0
        soldiers = LEVY * people * self.warlike[realm["species"]]
        return self._might(r, row, ctx) / soldiers if soldiers > 0 else 1.0

    def _levy_dead(self, year, r, dead):
        rows = np.flatnonzero(self._land.row_realm == r)
        people = float(self._land.people[r]) if r < self._land.people.size else 0.0
        if rows.size == 0 or people <= 0 or dead <= 0:
            return
        self._pending(year + 1, rows, min(dead / people, 0.5), 0.0, year + 1)

    def _pending(self, when, rows, share, ravage, until):
        self.pending.append([int(when), [int(x) for x in np.asarray(rows).tolist()], float(share), float(ravage),
                             int(until)])

    def _country(self, row) -> np.ndarray:
        w = self.world
        e = np.arange(w.edge_start[row], w.edge_start[row + 1])
        near = np.unique(w.edge_dst[e[~w.edge_sea[e]]])
        return np.unique(np.concatenate([[row], near])).astype(np.int64)

    def _front(self, att, dfn, ctx) -> list[int]:
        """The defender's standing towns a route joins to the attacker's."""
        trade = ctx.trade
        oa, ob = self.owner[trade.a], self.owner[trade.b]
        out = np.unique(np.concatenate([trade.b[(oa == att) & (ob == dfn)], trade.a[(ob == att) & (oa == dfn)]]))
        return [int(i) for i in out.tolist() if self._standing(int(i), ctx.places)]

    def _take(self, year, att, dfn, target, ctx, battle, war):
        places = ctx.places
        rd = self.realm_list[dfn]
        was_capital = target == rd["capital"]
        self.owner[target], self.loyal[target], self.joined[target] = att, 0.25, year
        self.lost_by[target], self.taken_by[target] = dfn, att
        war["taken"].append(int(target))
        ra = self.realm_list[att]
        if self.politics is not None:
            self.politics.plunder(ra, target, ctx)
        if ra["ruler"] is not None:
            self.ruler_list[ra["ruler"]]["deeds"]["won"] += 1
        if rd["ruler"] is not None:
            self.ruler_list[rd["ruler"]]["deeds"]["lost"] += 1
        taken = self.annals.add(year, "taken", realms=[att, dfn], settlements=[target],
                                rulers=[x for x in (ra["ruler"], rd["ruler"]) if x is not None],
                                figures={"capital": was_capital}, causes=[battle])
        self._unrest(dfn, LOST_CAPITAL if was_capital else LOST_TOWN, taken, year)
        ra["unrest"] = max(0.0, float(ra["unrest"]) - GLORY)          # a victory quiets the winner's grumbling
        self._maybe_sack(year, att, target, ctx, [taken], war=war, holy="other faith" in war["why"], victim=dfn)
        if was_capital:
            if "setback" in rd:
                rd["setback"] = int(year)
            if rd["ruler"] is not None:
                self.ruler_list[rd["ruler"]]["deeds"]["capital_lost"] += 1
            self._move_capital(year, dfn, ctx, [taken], "taken")

    def _maybe_sack(self, year, r, j, ctx, causes, war=None, holy=False, victim=None):
        """Realm r may sack (or raze) town j it has just won; `victim` is the realm it was won from, if any."""
        places = ctx.places
        realm = self.realm_list[r]
        if realm["ruler"] is None or not self._standing(j, places):
            return
        if j in self.hard and self.hard[j][0] == year and self.hard[j][2] == "war":
            return                                    # sacked once already this year
        ruler = self.ruler_list[realm["ruler"]]
        u = rng.uniform(self.seed, "realms.sack", year, j * 4 + np.arange(3))
        p = SACK * (0.5 + ruler["traits"]["cruelty"])
        if places.species[j] != realm["species"]:
            p *= 1.5
        if holy:
            p *= 1.3
        if u[0] >= p:
            return
        size = float(places.size[j])
        razed = size < RAZE_MAX and u[1] < RAZE * ruler["traits"]["cruelty"] * (1.5 if holy else 1.0)
        loss = 1.0 if razed else SACK_LOSS[0] + (SACK_LOSS[1] - SACK_LOSS[0]) * u[2]
        row = int(places.row[j])
        here = float(ctx.peoples.pop[:, row].sum())
        killed_share = SACK_KILLED * loss * min(1.0, 2 * size / max(here, 1.0))
        killed = killed_share * here
        self._pending(year + 1, [row], killed_share, RAVAGE, year + EVERY)
        self.dead_war += killed
        kind = "razed" if razed else "sacked"
        ruler["deeds"][kind] += 1
        if self.politics is not None:
            self.politics.plunder(realm, j, ctx, sacked=True)
        aid = self.annals.add(year, kind, realms=[r] + ([victim] if victim is not None and victim >= 0 else []),
                              settlements=[j], rulers=[ruler["id"]],
                              figures={"killed": int(round(killed)), "loss": round(loss, 3), "size": int(round(size))},
                              causes=causes)
        if war is not None:
            war["dead"] += killed
        places.strike(j, loss, year, {"kind": kind, "event": -1, "annal": aid, "realm": r})
        self.hard[j] = [year, aid, "war", loss, None]
        if razed:                                     # nothing left to hold: no longer a member
            self.owner[j], self.taken_by[j] = -1, -1

    def _move_capital(self, year, r, ctx, causes, why):
        places = ctx.places
        realm = self.realm_list[r]
        members = self._members(r)
        members = members[np.array([places.abandoned[i] < 0 for i in members.tolist()], bool)] if members.size else members
        if members.size == 0:
            self._fall(year, r, "conquered" if why == "taken" else why, ctx, causes)
            return
        sizes = places.size[members]
        new = int(members[np.lexsort((members, -sizes))[0]])
        old = realm["capital"]
        realm["capital"] = new
        self.loyal[new] = max(self.loyal[new], 0.8)
        self.annals.add(year, "capital_moved", realms=[r], settlements=[old, new], figures={"why": why},
                        causes=causes)

    def _peace(self, year, war, how, ctx):
        war["ended"], war["outcome"] = int(year), how
        a, b = war["a"], war["b"]
        self.annals.add(year, "peace", realms=[a, b], settlements=list(war["taken"]),
                        figures={"how": how, "towns": len(war["taken"]), "dead": int(round(war["dead"])),
                                 "years": year - war["began"], "won": war["won"], "lost": war["lost"]},
                        causes=[war["annal"]])
        if self.politics is not None:
            self.politics.tribute(year, war, how)

    # ── strain, risings, splits, falls ──
    def _unrest(self, r, amount, aid, year):
        if amount <= 0 or r < 0:
            return
        realm = self.realm_list[r]
        if realm["ended"] is not None:
            return
        realm["unrest"] = float(realm["unrest"] + amount)
        if aid is not None and aid >= 0:
            realm["strains"].append([int(aid), round(float(amount), 4), int(year)])
            realm["strains"] = realm["strains"][-12:]

    def _strain(self, year, ctx):
        places = ctx.places
        decay = math.exp(-EVERY / UNREST_YEARS)
        for realm in self.realm_list:
            if realm["ended"] is not None:
                continue
            r = realm["id"]
            if places.abandoned[realm["capital"]] >= 0 or self.owner[realm["capital"]] != r:
                self._move_capital(year, r, ctx, [], "abandoned")
                if realm["ended"] is not None:
                    continue
            members = self._members(r)
            ruler = self.ruler_list[realm["ruler"]]["traits"] if realm["ruler"] is not None else None
            ability = skilled(self.ruler_list[realm["ruler"]], "ability") if ruler else 0.3
            realm["unrest"] = float(realm["unrest"] * decay * (1 - ABLE_CALM * ability) * (1 - self.unity[realm["species"]]))
            pm, pm_add = None, 0.0
            if self.politics is not None:
                pm = self.politics.mods(realm)
                factor, pm_add = self.politics.strain(realm, self.ruler_list[realm["ruler"]] if realm["ruler"] is not None else None)
                realm["unrest"] = float(realm["unrest"] * pm["fade"] * factor + pm_add)
                realm["unrest"] += SPAN_STRAIN * (members.size / (SPAN_TOWNS * self.span[realm["species"]] * pm["span"])) ** SPAN_POWER
            else:
                realm["unrest"] += SPAN_STRAIN * (members.size / (SPAN_TOWNS * self.span[realm["species"]])) ** SPAN_POWER
            realm["unrest"] += DECLINE * (1 - self._cohesion(realm, year))
            if YOUNG_STRAIN > 0:
                realm["unrest"] += YOUNG_STRAIN * math.exp(-(year - realm["founded"]) / YOUNG_YEARS)
            # loyalty
            cap = realm["capital"]
            km = ctx.km(places.row[cap], places.rows_of(members))
            target = np.full(members.size, LOYAL_BASE) - LOYAL_KM * (pm["dist"] if pm else 1.0) * km / 1000.0
            for k, i in enumerate(members.tolist()):
                if places.species[i] != realm["species"]:
                    target[k] -= LOYAL_SPECIES
                else:
                    li = self.namer.language(int(places.species[i]), places.row[i])
                    if li != realm["lang_id"]:
                        target[k] -= LOYAL_TONGUE if ctx_family(self.namer.tongues, li, realm["lang_id"]) else LOYAL_FAMILY
                f = int(self.belief.held[i])
                if realm["faith"] >= 0 and f >= 0 and f != realm["faith"]:
                    target[k] -= LOYAL_FAITH * (pm["faith"] if pm else 1.0)
            target -= LOYAL_UNREST * min(realm["unrest"], 1.5)
            if ruler:
                target += LOYAL_JUST * (ruler["justice"] - 0.5) * 2
            target += 0.15 * np.minimum((year - self.joined[members]) / LOYAL_YEARS, 1.0)
            self.loyal[members] += LOYAL_MOVE * (target - self.loyal[members])
            self.loyal[cap] = max(self.loyal[cap], 0.9)
            # coups
            if realm["unrest"] > COUP_AT and realm["ruler"] is not None:
                u = rng.uniform(self.seed, "realms.coup", year, [r])[0]
                if u < COUP * (1 - COUP_ABLE * ability) * (pm["coup"] if pm else 1.0):
                    first = len(self.annals.log)
                    self._ruler_dies(year, r, "overthrown", ctx, causes=self._recent(realm, year, 2))
                    realm["unrest"] *= 0.8
                    if self.politics is not None:             # a new order, or a strongman
                        self.politics.after_overthrow(year, r, ctx, [first])
            # risings
            self._risings(year, r, members, ctx)
            if realm["ended"] is not None:
                continue
            # splits and falls
            if realm["unrest"] > FALL_AT:
                u = rng.uniform(self.seed, "realms.fall", year, r * 2 + np.arange(2))
                if u[0] < 0.15 + 0.5 * (realm["unrest"] - FALL_AT):
                    members = self._members(r)
                    causes = self._recent(realm, year, 3)
                    worn = 1 - self._cohesion(realm, year)
                    if members.size >= 4 and u[1] >= 0.2 + 0.6 * worn:
                        self._split(year, r, members, ctx, causes, "civil war")
                    else:
                        self._fall(year, r, "collapse", ctx, causes)

    @staticmethod
    def _cohesion(realm, year) -> float:
        """1 for rulers new to power, falling as they grow old in it (a new house renews it)."""
        return math.exp(-(year - realm["renewed"]) / COHESION_YEARS)

    def _risings(self, year, r, members, ctx):
        places = ctx.places
        realm = self.realm_list[r]
        cand = [i for i in members.tolist() if i != realm["capital"] and self.loyal[i] < RISE_AT
                and year - self.joined[i] >= GRACE and self._standing(i, places)]
        if not cand:
            return
        u = rng.uniform(self.seed, "realms.rise", year, np.array(cand) * 4 + 1)
        v = rng.uniform(self.seed, "realms.rise_win", year, np.array(cand) * 4 + 2)
        freed = []
        for k, i in enumerate(cand):
            p = RISE * (RISE_AT - self.loyal[i]) / RISE_AT * (1 + realm["unrest"]) * EVERY / 5
            if self.politics is not None:
                p *= self.politics.mods(realm)["rise"]
            if u[k] >= p:
                continue
            row = int(places.row[i])
            rebels = LEVY * 3 * self._town_people(i, ctx) * self.warlike[int(places.species[i])]
            garrison = self._might(r, row, ctx) / max(self._quality_scale(r, row, ctx), 1e-9) * 0.5
            odds = rebels / (rebels + garrison) if rebels + garrison > 0 else 1.0
            if u[k] >= p * min(1.0, RISE_ODDS * odds):        # (the same draw: a hopeless rising is rarely tried)
                continue
            win = v[k] < odds
            rows = self._country(row)
            dead = CIVIL_DEATH * float(ctx.peoples.pop[:, rows].sum())
            self._pending(year + 1, rows, CIVIL_DEATH, RAVAGE * 0.5, year + EVERY)
            self.dead_war += dead
            aid = self.annals.add(year, "rising", realms=[r], settlements=[i],
                                  rulers=[realm["ruler"]] if realm["ruler"] is not None else [],
                                  figures={"outcome": "freed" if win else "crushed", "dead": int(round(dead)),
                                           "loyalty": round(float(self.loyal[i]), 2)},
                                  causes=self._recent(realm, year, 1),
                                  why=self._grievances(r, i, ctx))
            if win:
                freed.append((i, aid))
                self._unrest(r, LOST_TOWN, aid, year)
            else:
                self.loyal[i] = 0.45
                if realm["ruler"] is not None:
                    self.ruler_list[realm["ruler"]]["deeds"]["crushed"] += 1
                    self._maybe_sack(year, r, i, ctx, [aid], victim=None)
        for i, aid in freed:
            self.owner[i], self.lost_by[i], self.taken_by[i] = -1, r, -1
        # a freed town big enough rules the freed towns it trades with, as a new realm
        done = set()
        for i, aid in freed:
            if i in done or places.size[i] < FOUND_SIZE * 0.5:
                continue
            with_it = [j for j, _ in ctx.trade.neighbours(i) if j in {x for x, _ in freed} and j not in done]
            done.add(i)
            done.update(with_it)
            self._new_realm(year, i, with_it, ctx, parent=r, causes=[aid], how="rising", ruler_how="rebel")

    def _grievances(self, r, i, ctx) -> list[str]:
        places = ctx.places
        realm = self.realm_list[r]
        out = []
        if places.species[i] != realm["species"]:
            out.append("other species")
        f = int(self.belief.held[i])
        if realm["faith"] >= 0 and f >= 0 and f != realm["faith"]:
            out.append("other faith")
        km = float(ctx.km(places.row[realm["capital"]], [places.row[i]])[0])
        if km > 800:
            out.append("far from the capital")
        if realm["unrest"] > 0.5:
            out.append("turmoil")
        if self.taken_by[i] == r and self.year - self.joined[i] <= CONQUERED_YEARS:
            out.append("conquered")
        return out or ["hard rule"]

    def _split(self, year, r, members, ctx, causes, why):
        places = ctx.places
        realm = self.realm_list[r]
        cap = realm["capital"]
        others = [i for i in members.tolist() if i != cap]
        if not others:
            return
        sizes = places.size[others]
        loyal = self.loyal[others]
        score = sizes * (1.2 - loyal)
        rival = int(others[int(np.lexsort((np.array(others), -score))[0])])
        rrow, crow = places.row[rival], places.row[cap]
        rows = places.rows_of(others)
        nearer = ctx.km(rrow, rows) < ctx.km(crow, rows)
        going = [i for i, x in zip(others, nearer.tolist()) if x and i != rival]
        for i in [rival] + going:
            self.owner[i], self.taken_by[i] = -1, -1
        nr = self._new_realm(year, rival, going, ctx, parent=r, causes=causes, how=why, ruler_how="rebel")
        for i in [rival] + going:
            self.loyal[i] = 0.7
        realm["unrest"] *= 0.5
        realm["strains"] = []
        if "setback" in realm:
            realm["setback"] = int(year)
        self.realm_list[nr]["unrest"] = 0.2

    @staticmethod
    def _recent(realm, year, most) -> list[int]:
        """The annals behind a realm's unrest now: its strains weighed by size and by how little they have faded
        (UNREST_YEARS), the `most` heaviest still worth 0.04 x FALL_AT."""
        weighed = [(amount * math.exp(-(year - when) / UNREST_YEARS), aid) for aid, amount, when in realm["strains"]]
        weighed = sorted((w for w in weighed if w[0] >= 0.04 * FALL_AT), key=lambda w: -w[0])
        return [aid for _, aid in weighed[:most]]

    def _fall(self, year, r, how, ctx, causes):
        realm = self.realm_list[r]
        if realm["ended"] is not None:
            return
        members = self._members(r)
        realm["ended"], realm["end"] = int(year), how
        if realm.get("union") is not None:                       # the other crown goes on alone
            rp = self.realm_list[int(realm["union"]["with"])]
            if rp.get("union") is not None and int(rp["union"]["with"]) == r:
                rp["union"] = None
            realm["union"] = None
        aid = self.annals.add(year, "realm_fell", realms=[r], settlements=members.tolist(),
                              rulers=[realm["ruler"]] if realm["ruler"] is not None else [],
                              figures={"how": how, "years": year - realm["founded"], "towns": int(members.size),
                                       "peak_towns": realm["peak_towns"], "peak_year": realm["peak_year"],
                                       "worn": round(1 - self._cohesion(realm, year), 2)},
                              causes=causes)
        if realm["ruler"] is not None:
            ruler = self.ruler_list[realm["ruler"]]
            ruler["epithet"] = self._epithet(ruler, realm)
            ruler["end"] = ruler["end"] or "realm fell"
            ruler["reign_end"] = int(year)       # (alive, but no longer ruling: dies later, in _rulers)
            if ruler["died"] is None:
                self.deposed.append(ruler["id"])
        for i in members.tolist():
            self.owner[i], self.taken_by[i] = -1, -1
            self.lost_by[i] = r
        for w in self._at_war(r):
            self._peace(year, self.war[w], "fell", ctx)
        realm["ruler"] = None
        if how == "collapse":
            self._fragments(year, r, members, ctx, aid)
        return aid

    def _fragments(self, year, r, members, ctx, aid):
        """The great towns of a fallen realm become realms of their own, each with the freed towns it trades
        with (biggest first)."""
        places = ctx.places
        left = {int(i) for i in members.tolist() if self._standing(i, places)}
        for i in members[np.lexsort((members, -places.size[members]))].tolist():
            if i not in left or places.size[i] < FOUND_SIZE * 0.5:
                continue
            with_it = [j for j, _ in ctx.trade.neighbours(i) if j in left and j != i]
            left.discard(i)
            left.difference_update(with_it)
            nr = self._new_realm(year, i, with_it, ctx, parent=r, causes=[aid], how="fall", ruler_how="rebel")
            self.realm_list[nr]["unrest"] = 0.2

    def _leave(self, year, i, r, ctx, why):
        """A member is lost (abandoned): the realm goes on, moves its capital, or ends."""
        self.owner[i], self.taken_by[i] = -1, -1
        realm = self.realm_list[r]
        if realm["ended"] is None and i == realm["capital"]:
            record = self.annals.last("settlements", i, ("abandoned",))
            self._move_capital(year, r, ctx, [record["id"]] if record else [], "abandoned")

    # ── faith of realms ──
    def _keep_faith(self, year, ctx):
        for realm in self.realm_list:
            if realm["ended"] is not None:
                continue
            f = int(self.belief.held[realm["capital"]])
            if f != realm["faith"]:
                old = realm["faith"]
                realm["faith"] = f
                if f >= 0:
                    if realm["ruler"] is not None:
                        self.ruler_list[realm["ruler"]]["deeds"]["converted"] += 1
                    self.annals.add(year, "converted", realms=[realm["id"]], faiths=[f] + ([old] if old >= 0 else []),
                                    settlements=[realm["capital"]],
                                    rulers=[realm["ruler"]] if realm["ruler"] is not None else [])

    def _figures(self, year, ctx):
        land = self._land
        total = float(ctx.peoples.pop.sum()) or 1.0
        for realm in self.realm_list:
            if realm["ended"] is not None:
                continue
            r = realm["id"]
            members = self._members(r)
            if members.size == 0:
                self._fall(year, r, "dwindled", ctx, self._recent(realm, year, 2))
                continue
            people = float(land.people[r]) if r < land.people.size else 0.0
            realm["towns"], realm["people"], realm["share"] = int(members.size), round(people), round(people / total, 4)
            now = title(realm)
            titles = realm.setdefault("titles", [[realm["founded"], now]])
            if titles[-1][1] != now:
                titles.append([int(year), now])
            if members.size > realm["peak_towns"] or people > realm["peak_people"]:
                realm["peak_towns"] = max(realm["peak_towns"], int(members.size))
                if people > realm["peak_people"]:
                    realm["peak_people"], realm["peak_year"] = round(people), int(year)

    # ===========================================================================================================
    # Commands (the god game's door): unrest in a realm, war between two, a prophet in a town
    def check(self, command) -> dict:
        if not isinstance(command, dict):
            raise ValueError("a command must be an object")
        kind = command.get("type")
        if kind not in COMMAND_TYPES:
            raise ValueError(f"command type must be one of {', '.join(COMMAND_TYPES)}")
        allowed = {"unrest": ("type", "year", "realm", "amount"), "war": ("type", "year", "realm", "against"),
                   "prophet": ("type", "year", "settlement")}[kind]
        unknown = sorted(set(command) - set(allowed))
        if unknown:
            raise ValueError(f"unknown command field(s): {', '.join(unknown)}")
        out = {"type": kind}

        def whole(key):
            value = command.get(key)
            if isinstance(value, bool) or not isinstance(value, (int, np.integer)) or value < 0:
                raise ValueError(f"{key} must be a whole number")
            return int(value)

        if "year" in command:
            out["year"] = whole("year")
        if kind in ("unrest", "war"):
            out["realm"] = whole("realm")
            if out["realm"] >= len(self.realm_list) or self.realm_list[out["realm"]]["ended"] is not None:
                raise ValueError(f"no living realm {out['realm']}")
        if kind == "unrest":
            amount = command.get("amount", 0.6)
            if isinstance(amount, bool) or not isinstance(amount, (int, float)) or not 0 < amount <= 2:
                raise ValueError("amount must be a number above 0, at most 2")
            out["amount"] = float(amount)
        if kind == "war":
            out["against"] = whole("against")
            if out["against"] >= len(self.realm_list) or self.realm_list[out["against"]]["ended"] is not None \
                    or out["against"] == out["realm"]:
                raise ValueError(f"no other living realm {out['against']}")
        if kind == "prophet":
            out["settlement"] = whole("settlement")
        return out

    def command(self, command, ctx) -> None:
        """Apply a forced happening in this year's step (refused quietly if it can no longer be: the realm ended
        or the town was forsaken in the meantime; the annals say so)."""
        year = ctx.year
        cmd = dict(command)
        kind = cmd["type"]
        if kind in ("unrest", "war"):
            r = cmd["realm"]
            if r >= len(self.realm_list) or self.realm_list[r]["ended"] is not None:
                self.annals.add(year, "command_void", figures={"command": cmd})
                return
        if kind == "unrest":
            aid = self.annals.add(year, "unrest", realms=[cmd["realm"]], figures={"amount": cmd["amount"]},
                                  why=["forced"])
            self._unrest(cmd["realm"], cmd["amount"], aid, year)
        elif kind == "war":
            b = cmd["against"]
            if b >= len(self.realm_list) or self.realm_list[b]["ended"] is not None:
                self.annals.add(year, "command_void", figures={"command": cmd})
                return
            a = cmd["realm"]
            if self._warring(a, b):
                self.annals.add(year, "command_void", realms=[a, b], figures={"command": cmd, "why": "at war"})
                return
            touch = ctx.trade is not None and ctx.trade.a.size and bool(np.any(
                ((self.owner[ctx.trade.a] == a) & (self.owner[ctx.trade.b] == b))
                | ((self.owner[ctx.trade.a] == b) & (self.owner[ctx.trade.b] == a))))
            if not touch:                    # (no route joins their towns: no front to fight on)
                self.annals.add(year, "command_void", realms=[a, b], figures={"command": cmd, "why": "no border"})
                return
            self._declare(year, a, b, ["forced"], [], ctx, forced=True)
        elif kind == "prophet":
            i = cmd["settlement"]
            places = ctx.places
            if i >= len(places.row) or places.abandoned[i] >= 0 or not self.belief.enabled:
                self.annals.add(year, "command_void", figures={"command": cmd})
                return
            self.belief.grow(len(places.row))
            self.belief.found(year, i, ctx, forced=True)

    # ===========================================================================================================
    # Language
    def contacts(self, comm) -> list[tuple[int, int, float]]:
        """(from community, to community, strength): the rulers' tongue to their subjects', and a faith's first
        tongue to the towns that keep it; summed per pair, at most 1, sorted."""
        if not self.enabled or self.places is None:
            return []
        places = self.places
        out: dict[tuple[int, int], float] = {}
        for realm in self.realm_list:
            if realm["ended"] is not None:
                continue
            crow = places.row[realm["capital"]]
            src = int(comm[realm["species"], crow])
            if src < 0:
                continue
            for i in self._members(realm["id"]).tolist():
                if i == realm["capital"] or places.abandoned[i] >= 0:
                    continue
                for c in comm[:, places.row[i]].tolist():
                    if c >= 0 and c != src:
                        out[(src, c)] = min(1.0, out.get((src, c), 0.0) + RULE_CONTACT)
        for f in self.belief.faith:
            if f["ended"] is not None:
                continue
            src = int(comm[f["species"], f["row"]])
            if src < 0:
                continue
            towns = np.flatnonzero(self.belief.held == f["id"])
            for i in towns.tolist():
                if places.abandoned[i] >= 0:
                    continue
                for c in comm[:, places.row[i]].tolist():
                    if c >= 0 and c != src:
                        out[(src, c)] = min(1.0, out.get((src, c), 0.0) + FAITH_CONTACT)
        return [(a, b, v) for (a, b), v in sorted(out.items())]

    places = None            # the Settlements and the Events of the run (set by the engine, and by step)
    happenings = None

    # ===========================================================================================================
    # Reading
    def frame(self) -> dict:
        """For a snapshot: owner realm per land row (int16, -1 none), faith per land row (int16, -1 none), and the
        living realms with their figures."""
        owner = np.full(self.L, -1, np.int16)
        faith = np.full(self.L, -1, np.int16)
        if self._territory is not None:
            terr = np.asarray(self._territory)
            ok = (terr >= 0) & (terr < self.owner.size)
            owner[ok] = self.owner[terr[ok]]
            ok = (terr >= 0) & (terr < self.belief.held.size)
            faith[ok] = self.belief.held[terr[ok]]
        return {"owner": owner, "faith": faith, "realms": self.realms(), "faiths": self.belief.living()}

    _territory = None

    def realms(self, year=None) -> list[dict]:
        """Realms living in `year` (None: now): id, name, meaning, species, language, capital, founded, ruler,
        faith, towns, people, share, parent."""
        out = []
        for realm in self.realm_list:
            if year is None:
                if realm["ended"] is not None:
                    continue
            elif not (realm["founded"] <= year and (realm["ended"] is None or realm["ended"] > year)):
                continue
            out.append(self._public(realm))
        return out

    def _public(self, realm) -> dict:
        ruler = self.ruler_list[realm["ruler"]] if realm["ruler"] is not None else None
        return {"id": realm["id"], "name": realm["name"], "meaning": realm["meaning"],
                "title": title(realm), "species": realm["species"], "language": realm["language"],
                "capital": realm["capital"], "founded": realm["founded"], "ended": realm["ended"],
                "end": realm["end"], "parent": realm["parent"],
                "ruler": None if ruler is None else {"id": ruler["id"], "name": ruler_name(ruler)},
                "faith": realm["faith"], "towns": realm["towns"], "people": realm["people"], "share": realm["share"],
                "unrest": round(realm["unrest"], 3), "peak_towns": realm["peak_towns"],
                "peak_people": realm["peak_people"], "peak_year": realm["peak_year"],
                **(self.politics.public(realm) if self.politics is not None else {})}

    def realm_detail(self, r: int) -> dict:
        realm = self.realm_list[r]
        out = self._public(realm)
        out["rulers"] = [self.ruler_detail(x) for x in realm["rulers"]]
        out["wars"] = [{**self.war[w], "dead": round(float(self.war[w]["dead"]))} for w in realm["wars"]]
        out["members"] = self._members(r).tolist() if realm["ended"] is None else []
        if self.politics is not None:
            out.update(self.politics.detail(realm))
        return out

    def ruler_detail(self, rid: int) -> dict:
        ruler = dict(self.ruler_list[rid])
        ruler["full_name"] = ruler_name(self.ruler_list[rid])
        ruler["traits"] = dict(ruler["traits"])
        ruler["deeds"] = dict(ruler["deeds"])
        return ruler

    def realm(self, r: int) -> dict:
        """One realm, living or ended, with its rulers, wars and (if living) member towns."""
        if isinstance(r, bool) or not isinstance(r, (int, np.integer)) or not 0 <= r < len(self.realm_list):
            raise ValueError("no such realm")
        return self.realm_detail(r)

    def ruler(self, rid: int) -> dict:
        if isinstance(rid, bool) or not isinstance(rid, (int, np.integer)) or not 0 <= rid < len(self.ruler_list):
            raise ValueError("no such ruler")
        return self.ruler_detail(rid)

    def faiths(self) -> list[dict]:
        """Every faith ever: id, name, worships, founded, ended, prophet, origin (town), parent, towns (now), peak."""
        return [dict(f) for f in self.belief.faith]

    def teller(self, places=None, events=None):
        from .chronicle import Teller
        places = places if places is not None else self.places
        events = events if events is not None else self.happenings
        return Teller(self, places, events.log if events is not None else [], self.species)

    def story(self, settlement_id: int, places=None, events=None) -> dict:
        """A settlement's story in order, and for a ruin why it fell: {"settlement", "story": [{"id", "year",
        "kind", "text"}], "why": None | {"text", "abandoned", "chain", "nearby"}}."""
        if isinstance(settlement_id, bool) or not isinstance(settlement_id, (int, np.integer)):
            raise ValueError("a settlement must be a whole number")
        return self.teller(places, events).story(int(settlement_id))

    def chronicle(self, since=None, until=None, realm=None, most=200, places=None, events=None) -> list[dict]:
        """The annals as sentences, [{"id", "year", "kind", "text"}], oldest first (the last `most`)."""
        return self.teller(places, events).chronicle(since, until, realm, most)

    # ── saving ──
    def state(self, annals: bool = True) -> dict:
        """Everything that changes. annals=False (the engine's keyframes): the append-only annals are kept as their
        length only, and load() cuts the live log back to it (a fork first shares its parent's: Annals.share)."""
        return copy.deepcopy({
            "realm": self.realm_list, "ruler": self.ruler_list, "war": self.war, "owner": self.owner, "loyal": self.loyal,
            "joined": self.joined, "lost_by": self.lost_by, "taken_by": self.taken_by, "deposed": self.deposed,
            "pending": self.pending, "shocks": self.shocks,
            "hard": self.hard, "seen": self.seen, "named": self.named, "alive": self.alive, "back": self.back, "dead_war": self.dead_war,
            "year": self.year, "faiths": self.belief.state(), "territory": self._territory}) | (
            {"annals": copy.deepcopy(self.annals.log)} if annals else {"annals_length": len(self.annals.log)})

    def load(self, state: dict) -> None:
        state = copy.deepcopy({k: v for k, v in state.items() if k != "annals"}) | (
            {"annals": state["annals"]} if "annals" in state else {})
        self.realm_list, self.ruler_list, self.war = state["realm"], state["ruler"], state["war"]
        self.owner = np.array(state["owner"], np.int32)
        self.loyal = np.array(state["loyal"], np.float64)
        self.joined = np.array(state["joined"], np.int32)
        self.lost_by = np.array(state["lost_by"], np.int32)
        self.taken_by = np.array(state.get("taken_by", np.full(self.lost_by.size, -1)), np.int32)
        self.deposed = list(state.get("deposed", []))
        self.pending, self.shocks, self.hard = state["pending"], state["shocks"], state["hard"]
        self.seen, self.named, self.alive = int(state["seen"]), np.array(state["named"], bool), np.array(state["alive"], bool)
        self.back = np.array(state["back"], np.int32)
        self.dead_war, self.year = float(state["dead_war"]), int(state["year"])
        self.belief.load(state["faiths"])
        if "annals" in state:
            self.annals.load(state["annals"])
        else:
            self.annals.truncate(int(state["annals_length"]))
        self._territory = state["territory"]
        self._land = None


def skilled(ruler, key: str) -> float:
    """A ruler's `ability` or `martial` as it acts: the trait, raised by rule or war skill learned by practice."""
    t = ruler["traits"][key]
    sk = ruler.get("skill")
    if not sk:
        return t
    return min(1.0, t + SKILL_EFFECT * float(sk.get("rule" if key == "ability" else "war", 0.0)))


def _union_text(a, t):
    rs, f = a.get("realms") or [], a.get("figures") or {}
    if len(rs) < 2:
        return None
    one, two = t.realm(rs[0]), t.realm(rs[1])
    how = f.get("how")
    us = a.get("rulers") or []
    who = t.ruler(us[0]) if us else "one ruler"
    if how == "formed":
        return (f"{who[0].upper() + who[1:]} of {one}, of the house of {f.get('house', '?')}, pressed a claim by marriage "
                f"and took the throne of {two} too: two realms under one ruler.")
    if how == "merged":
        return f"On the death of {who}, {two} was joined to {one}: the two crowns became one realm."
    return f"With {who} gone, {one} and {two} parted, each to choose its own ruler."


def _colony_text(a, t):
    rs, ss, f = a.get("realms") or [], a.get("settlements") or [], a.get("figures") or {}
    if not rs or not ss:
        return None
    realm = t.realm(rs[0])
    home = f" from {t.town(ss[1])}" if len(ss) > 1 else ""
    return (f"{realm[0].upper() + realm[1:]} sent some {t.count(f.get('people', 0))} settlers over the sea{home}, "
            f"and founded {t.town(ss[0])}, a colony some {t.count(f.get('km', 0))} km away.")


DESCRIBE = {"personal_union": _union_text, "colony_founded": _colony_text}


def ctx_family(tongues, a: int, b: int) -> bool:
    """Whether two languages are of one family."""
    if tongues is None or a < 0 or b < 0:
        return False
    return tongues.family(a) == tongues.family(b)


def title(realm) -> str:
    """city (one town), kingdom, or empire (EMPIRE_TOWNS towns or more), as it stands."""
    towns = realm.get("towns", 1)
    if towns <= 1:
        return "city"
    return "empire" if towns >= EMPIRE_TOWNS else "kingdom"


ROMAN = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]


def ruler_name(ruler) -> str:
    name = ruler["name"]
    if ruler.get("number", 1) > 1:
        name += " " + (ROMAN[ruler["number"]] if ruler["number"] < len(ROMAN) else str(ruler["number"]))
    if ruler.get("epithet"):
        name += " " + ruler["epithet"]
    return name
