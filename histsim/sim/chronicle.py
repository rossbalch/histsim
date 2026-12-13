"""The chronicle: the annals told as plain English sentences, by templates (several per kind of record, one picked
by keyed chance, so the same history always reads the same), and the story of one settlement with the chain of
causes behind its fall. Every sentence says only what a record (or the events log) holds.

Record kinds (sim/annals.py) and the figures they carry:
  founded {species}; named {name, meaning, language}; resettled {species}; struck {loss, event_type, event_name,
  size}; abandoned {cause, shock, peak, peak_year}; realm_founded {how, towns}; crowned {age, how, house};
  ruler_died {age, how, reign, epithet}; succession_crisis; joined {how}; subdued {killed}; war {forced} + why;
  battle {soldiers, dead, civilians, winner}; taken {capital}; sacked / razed {killed, loss, size};
  capital_moved {why}; peace {how, towns, dead, years}; rising {outcome, dead, loyalty} + why;
  realm_fell {how, years, towns}; unrest {amount}; faith_founded / faith_split {prophet, worships, why};
  faith_died {peak, years}; converted; mining {what, text, first, species, dead}; command_void {command}; sundered {how, area_km2, event_name, towns, fled,
  deaths} (land sank or rose: the towns drowned, or the drowned ruins that rose again).
  With politics: regime_changed {from, to, how} + why; stance_changed {from, to} + why; bankruptcy {debt_years,
  at_war}; tribute {years, how} (war, bribe or plunder); marriage {houses, how}; coup {who, calling}; defection {who, calling};
  ruler_left {age, reign, why}; hired {cost_years}; crowned also how elected / strongest / claim / coup.
  Round 5 (docs/archive/contracts-round5.md): earthquake, eruption, flood, river_moved, sea_rose, sea_fell (hazards); plague,
  famine, shortage, migration (disease); personal_union, colony_founded, heir_named (realms, characters);
  discovery_realm, institution (economy). Each module may tell its own through DESCRIBE (registered at the end of
  this file); FALLBACK tells any it leaves untold, so every kind reads as a sentence.
"""

from __future__ import annotations

import math

import numpy as np

from . import reasons, rng
from .landchange import LANDCHANGE_KINDS, text as landchange_text
from .politics import REGIMES, STANCES, TITLE_KIND
from .realms import ruler_name

# Sentences other modules give for their own annals kinds: {kind: fn(record, teller) -> str | None}.
# A module adds its kinds with `register(DESCRIBE)` (hazards, disease and later parts do so here, below the class).
REGISTRY: dict = {}


def register(describe: dict) -> None:
    REGISTRY.update(describe)

EARTH_KM = 6371.0
NEAR_YEARS = 150             # a story recalls happenings round a town this long before its fall
# Left out of the world chronicle (kept in a realm's and a place's): the small change of history
MINOR = {"founded", "named", "resettled", "crowned", "joined", "subdued", "command_void", "ruler_left", "hired",
         "stance_changed", "tribute", "heir_named", "raid"}
# a realm's own first knowledge of a technology (discovery_realm) is told in the world chronicle only for these, and
# only where the realm worked it out itself (not learned from neighbours or merchants); the rest stay in its own story
NOTABLE_TECHS = {"writing", "smelting", "bronze-working", "iron-working", "steelmaking", "papermaking", "printing",
                 "minting", "shipbuilding", "navigation", "gunpowder", "banking"}
NOTABLE_HOW = {"local", "inspired", "cascade"}
MINOR_DEATHS = {"old age", "natural"}
EVENT_WORDS = {"eruption": "eruption", "curse_winter": "curse winter", "wild_surge": "wild surge",
               "drought": "drought", "plague": "plague", "earthquake": "earthquake", "tsunami": "great wave",
               "flood": "flood", "sundering": "sundering"}
MINOR_CAVE_IN = 300          # a cave-in with fewer dead is left out of the world chronicle
MINOR_STRUCK = 0.3           # a town struck losing less than this share is left out too
MINOR_BATTLE = 5000          # and a battle with fewer dead (soldiers and townsfolk; a town taken is told anyway),
                             # and a rising crushed (tuning: the world chronicle was crowded with them)


class Teller:
    """Sentences about one history: needs the realms, the settlements and the events log."""

    def __init__(self, realms, places, events_log, species_names):
        self.R, self.places, self.events, self.species = realms, places, events_log or [], species_names
        self.now = None              # the year of the record being told: names are as they stood then

    # ── names ──
    def town(self, i) -> str:
        if i is None or i < 0 or i >= len(self.places.row):
            return "a place now unknown"
        name = self.places.name[i]
        return name if name else "an unnamed settlement"

    def realm(self, r, the=True) -> str:
        """"the kingdom of X": city-state, kingdom or empire as it stood in the year told (self.now)."""
        realm = self.R.realm_list[r]
        titles = realm.get("titles")
        if titles:
            kind = titles[0][1]
            for year, t in titles:
                if self.now is not None and year > self.now:
                    break
                kind = t
        else:
            towns = realm["peak_towns"]
            kind = "city" if towns <= 1 else "empire" if towns >= 25 else "kingdom"
        word = TITLE_KIND.get(self.regime_at(r))
        if word and kind != "empire":
            kind = word[0 if kind == "city" else 1]
        else:
            kind = "city-state" if kind == "city" else kind
        return f"{'the ' if the else ''}{kind} of {realm['name']}"

    def regime_at(self, r, year=None) -> str | None:
        """The regime a realm had in `year` (default: the year of the record being told); None without politics."""
        log = self.R.realm_list[r].get("regime_log")
        if not log:
            return None
        year = self.now if year is None else year
        got = log[0][1]
        for y, reg in log:
            if year is not None and y > year:
                break
            got = reg
        return got

    def title_of(self, r) -> str:
        return REGIMES.get(self.regime_at(r) or "", {}).get("title", "ruler")

    def realm_short(self, r) -> str:
        return self.R.realm_list[r]["name"]

    def ruler(self, rid) -> str:
        """A ruler's name, with the epithet only once it was earned (at the end of the reign)."""
        ruler = self.R.ruler_list[rid]
        end = ruler.get("reign_end") or ruler.get("died")
        if self.now is not None and (end is None or self.now < end):
            ruler = {**ruler, "epithet": None}
        return ruler_name(ruler)

    def faith(self, f) -> str:
        return f"the {self.R.belief.faith[f]['name']} faith"

    def kind_of(self, s) -> str:
        return self.species[s] if 0 <= s < len(self.species) else "people"

    def event(self, eid, start=False) -> str | None:
        """An event's name as it reads in a sentence: "the Eruption of Mount X", "The Black Death of Y"."""
        if not 0 <= eid < len(self.events):
            return None
        name = self.events[eid]["name"]
        if not name.startswith("The "):
            name = "the " + name
        elif not start:
            name = "the " + name[4:]
        return name[0].upper() + name[1:] if start else name

    @staticmethod
    def count(x) -> str:
        x = int(round(x))
        if x < 1000:
            return f"{x:,}" if x < 100 else f"{int(round(x, -1)):,}"
        if x < 100000:
            return f"{int(round(x, -2)):,}"
        return f"{int(round(x, -3)):,}"

    def pick(self, record, options):
        u = rng.uniform(self.R.seed, "chronicle", 0, [record["id"]])[0]
        return options[int(u * len(options))]

    # ── one record ──
    def sentence(self, a: dict) -> str | None:
        k, f = a["kind"], a["figures"]
        self.now = a["year"]
        rs, ss, us, fs = a["realms"], a["settlements"], a["rulers"], a["faiths"]
        town = self.town(ss[0]) if ss else None
        realm = self.realm(rs[0]) if rs else None
        if k == "founded":
            who = self.kind_of(f.get("species", -1))
            later = self.places.named[ss[0]] > a["year"] + 5 if self.places.name[ss[0]] else False
            place = f"the place later called {town}" if later else town
            return self.pick(a, [f"{who} founded a settlement at {place}.",
                                 f"A settlement of {who} grew up at {place}.",
                                 f"{who} settled at {place}."])
        if k == "named":
            lang = f" in {f['language']}" if f.get("language") else ""
            return f"Its people named it {f['name']}, meaning “{f['meaning']}”{lang}."
        if k == "resettled":
            return self.pick(a, [f"{self.kind_of(f.get('species', -1))} settled among the ruins of {town}.",
                                 f"The ruins of {town} were lived in again, by {self.kind_of(f.get('species', -1))}."])
        if k == "struck":
            share = self.share(f["loss"])
            name = self.event(a["events"][0], start=True) if a["events"] else None
            if name:
                return self.pick(a, [f"{name} struck {town}: {share} of its people died or fled.",
                                     f"{town} lost {share} of its people to {self.event(a['events'][0])}."])
            why = reasons.hardship(self, a)
            lead = (f"Hard years struck {town}, with {reasons.join(why)}" if why
                    else f"Hard years struck {town}, though the chroniclers record no one cause")
            return f"{lead}: {share} of its people died or fled."
        if k == "abandoned":
            return self.abandoned(a)
        if k == "sundered":
            return self.sundered(a)
        if k == "realm_founded":
            how = f.get("how")
            ruler = self.first_ruler(rs[0])
            n = f.get("towns", 1) - 1
            name = f"the {'kingdom' if n else 'city-state'} of {self.realm_short(rs[0])}"
            if how == "rose":
                towns = f"{n} neighbouring town{'s' if n != 1 else ''}"
                return self.pick(a, [f"{ruler} of {town} brought {towns} under its rule, founding {name}.",
                                     f"From {town}, {ruler} came to rule {towns}: {name} was born."])
            parent = self.realm(rs[1]) if len(rs) > 1 else "its old masters"
            others = f", with {n} other town{'s' if n != 1 else ''}" if n else ""
            if how == "rising":
                return f"{town}{others + ',' if n else ''} threw off the rule of {parent} and became {name}, under {ruler}."
            if how == "fall":
                return f"From the ruins of {parent}, {ruler} made {town} the seat of {name}{others}."
            return f"{parent[0].upper() + parent[1:]} split{' in ' + how if how else ''}: {ruler} made {town} the seat of {name}{others}."
        if k == "crowned":
            how = f.get("how")
            new = self.ruler(us[0])
            old = self.ruler(us[1]) if len(us) > 1 else "the one before"
            if how in ("founder", "rebel"):
                return None                                          # told with the founding
            if how == "heir":
                return self.pick(a, [f"{new} succeeded {old} in {realm}.", f"{new} followed {old} on the throne of {realm}."])
            if how == "child":
                return f"{new}, a child of {f['age']}, succeeded {old} in {realm}; others ruled in the child's name."
            if how == "chosen":
                return f"The great of {realm} chose {new}, of a new house, to rule."
            if how == "usurper":
                return f"{new} seized the throne of {realm}."
            if how == "coup":
                return f"{new} took the throne of {realm} by a coup."
            if how == "elected":
                return self.pick(a, [f"{new} was chosen {self.title_of(rs[0])} of {realm}.",
                                     f"{realm[0].upper() + realm[1:]} elected {new} as its {self.title_of(rs[0])}."])
            if how == "strongest":
                return f"{new} took the lead of {realm} as {self.title_of(rs[0])}, the strongest of those who sought it."
            if how == "claim":
                return (f"{new}, of the house of {f.get('house') or 'a noble family'}, kin to the old line by marriage, took the throne "
                        f"of {realm}.")
            return f"{new} came to rule {realm}."
        if k == "ruler_died":
            who = self.ruler(us[0])
            how = f.get("how")
            if how == "old age":
                return self.pick(a, [f"{who} of {self.realm_short(rs[0])} died of old age at {f['age']}, after "
                                     f"{self.years(f['reign'])} on the throne.",
                                     f"{who} of {self.realm_short(rs[0])} died at the great age of {f['age']}."
                                     if f["age"] >= self.R.lifespan[self.R.ruler_list[us[0]]["species"]] else
                                     f"{who} of {self.realm_short(rs[0])} died of old age at {f['age']}."])
            if how == "natural":
                return f"{who} of {self.realm_short(rs[0])} died at {f['age']}, after {self.years(f['reign'])} on the throne."
            if how == "battle":
                where = self.cause_town(a)
                return f"{who} of {self.realm_short(rs[0])} fell in battle" + (f" at {where}." if where else ".")
            if how == "plague":
                name = self.cause_event_name(a)
                return f"{who} of {self.realm_short(rs[0])} died of {name or 'the plague'}."
            if how == "overthrown":
                return f"{who} of {self.realm_short(rs[0])} was overthrown and killed." + reasons.overthrow(self, a)
            return f"{who} of {self.realm_short(rs[0])} died."
        if k == "succession_crisis":
            return f"{self.ruler(us[0])} left no heir, and {realm} was torn by a quarrel over the throne."
        if k == "joined":
            if f.get("how") == "colony":
                return f"{town} was claimed by {realm} as a colony across the water."
            if f.get("how") == "willing":
                return self.pick(a, [f"{town} joined {realm} of its own will.", f"{town} chose to join {realm}."])
            return self.pick(a, [f"{town}, overawed, submitted to {realm}.", f"{town} bowed to {realm}."])
        if k == "subdued":
            return f"{realm[0].upper() + realm[1:]} took {town} by force; about {self.count(f['killed'])} died."
        if k == "war":
            a_, b_ = self.realm(rs[0]), self.realm(rs[1])
            why = self.war_why(a)
            return self.pick(a, [f"{a_[0].upper() + a_[1:]} went to war with {b_}{why}.",
                                 f"War broke out: {a_} attacked {b_}{why}."])
        if k == "battle":
            win = f["winner"]
            lose = rs[1] if win == rs[0] else rs[0]
            sw, sl = (f["soldiers"][0], f["soldiers"][1]) if win == rs[0] else (f["soldiers"][1], f["soldiers"][0])
            dead = sum(f["dead"]) + f.get("civilians", 0)
            return self.pick(a, [
                f"At {town}, {self.realm_short(win)} ({self.count(sw)} under arms) defeated {self.realm_short(lose)} "
                f"({self.count(sl)}); about {self.count(dead)} died.",
                f"{self.realm_short(win)} beat {self.realm_short(lose)} at {town}; about {self.count(dead)} died."])
        if k == "taken":
            if f.get("capital"):
                return f"{town}, the capital of {self.realm_short(rs[1])}, fell to {self.realm_short(rs[0])}."
            return self.pick(a, [f"{town} fell to {self.realm_short(rs[0])}.",
                                 f"{self.realm_short(rs[0])} took {town} from {self.realm_short(rs[1])}."])
        if k == "sacked":
            return self.pick(a, [f"{self.realm_short(rs[0])} sacked {town}: about {self.count(f['killed'])} were killed "
                                 f"and {self.share(f['loss'])} of its people were gone.",
                                 f"{town} was sacked by {self.realm_short(rs[0])}; about {self.count(f['killed'])} died."])
        if k == "razed":
            return f"{self.realm_short(rs[0])} razed {town}; about {self.count(f['killed'])} were killed and the rest scattered."
        if k == "capital_moved":
            old, new = self.town(ss[0]), self.town(ss[1])
            why = {"taken": f" after {old} was lost", "abandoned": f" after {old} was abandoned",
                   "roamed": " as its people moved on"}.get(f.get("why"), "")
            return f"{realm[0].upper() + realm[1:]} moved its capital from {old} to {new}{why}."
        if k == "peace":
            a_, b_ = self.realm_short(rs[0]), self.realm_short(rs[1])
            how = f.get("how")
            if how in ("conquered", "fell", "ended"):
                return None
            towns = f["towns"]
            what = f"{towns} town{'s' if towns != 1 else ''} changed hands" if towns else "no town changed hands"
            after = f"Peace between {a_} and {b_} after {self.years(f['years'] or 5)}"
            if f["dead"] < 1 and not towns:
                return f"{after}, before any battle was fought."
            tail = {"broke": "; one side had run out of coin", "bought": "; the losing side bought it"}.get(how, "")
            return f"{after}: {what}, and about {self.count(f['dead'])} died{tail}."
        if k == "rising":
            why = self.grievance(a["why"])
            own = reasons.faults(self, us[0]) if us else []
            had = f" Their ruler was known for {reasons.join(own)}." if own else ""
            if f["outcome"] == "freed":
                return f"{town} rose against {realm}{why} and threw off its rule.{had}"
            return f"{town} rose against {realm}{why}, and was crushed; about {self.count(f['dead'])} died.{had}"
        if k == "realm_fell":
            how = f.get("how")
            name = self.realm(rs[0])
            years = self.years(f["years"])
            if how == "conquered":
                return f"{name[0].upper() + name[1:]} was conquered and ended, after {years}."
            if how == "collapse":
                return f"{name[0].upper() + name[1:]} fell apart after {years}{self.fall_why(a)}."
            if how == "abandoned":
                return f"{name[0].upper() + name[1:]} ended when its last town was abandoned, after {years}."
            return f"{name[0].upper() + name[1:]} came to an end after {years}."
        if k == "unrest":
            return f"Unrest swept {realm}."
        if k == "faith_founded":
            fa = self.R.belief.faith[fs[0]]
            after = ""
            if a["events"]:
                after = f" after {self.event(a['events'][0])}"
            elif a["causes"]:
                c = self.R.annals.log[a["causes"][0]]
                if c["kind"] in ("sacked", "razed"):
                    after = f" after the {c['kind'].replace('ed', '')} of {self.town(c['settlements'][0])}" \
                        if c["kind"] == "sacked" else f" after {self.town(c['settlements'][0])} was razed"
            return self.pick(a, [f"At {town}, the prophet {fa['prophet']} taught the worship of the {fa['worships']}"
                                 f"{after}: {self.faith(fs[0])} was born.",
                                 f"{fa['prophet']} of {town} founded {self.faith(fs[0])}, worshipping the {fa['worships']}{after}."])
        if k == "faith_split":
            fa = self.R.belief.faith[fs[0]]
            return f"At {town}, the prophet {fa['prophet']} broke away from {self.faith(fs[1])} and founded {self.faith(fs[0])}."
        if k == "faith_died":
            return f"{self.faith(fs[0])[0].upper() + self.faith(fs[0])[1:]} died out, {self.years(f['years'])} after it began."
        if k == "converted":
            return f"{realm[0].upper() + realm[1:]} took up {self.faith(fs[0])}."
        if k == "climate_spell":
            what = {"cold": "A long cold spell began: harvests thinned and herds moved south.",
                    "warm": "A long warm spell began: the growing season lengthened.",
                    "dry": "A drought began that would last about %d years." % f["years"],
                    "wet": "A wet age began, with floods and rich harvests."}[f["spell"]]
            return what
        if k in REGISTRY:
            try:
                text = REGISTRY[k](a, self)
            except (KeyError, IndexError, TypeError, ValueError):
                text = None                                  # (a module's sentence that cannot read this record)
            if text:
                return text
        if k in FALLBACK:
            return FALLBACK[k](a, self)
        if k in LANDCHANGE_KINDS:
            return landchange_text(a)
        if k == "discovery":
            tech = f["tech"].replace("-", " ")
            how = {"local": "worked out", "trade": "learned through trade", "spread": "learned",
                   "inspired": "hit upon", "cascade": "stumbled on"}.get(f.get("how"), "found")
            return f"At {town}, people {how} {tech}, the first anywhere to know it."
        if k == "regime_changed":
            return self.regime_text(a)
        if k == "stance_changed":
            return self.stance_text(a)
        if k == "bankruptcy":
            years = f.get("debt_years", 0)
            after = " after its wars" if "war" in a["why"] else ""
            return (f"{realm[0].upper() + realm[1:]} went bankrupt{after}, owing about {years:g} years of its income; "
                    f"most of the debt was never paid.")
        if k == "tribute":
            lose = self.realm_short(rs[1])
            if f.get("how") == "bribe":
                return f"{lose} bought peace from {self.realm_short(rs[0])} with about {f['years']:g} years of its income."
            if f.get("how") == "plunder":
                return f"{self.realm_short(rs[0])} carried off the plunder it had come for: about {f['years']:g} years of {lose}'s income."
            return f"{lose} paid {self.realm_short(rs[0])} tribute of about {f['years']:g} years of its income."
        if k == "marriage":
            ha, hb = f["houses"]
            how = {"peace": "to seal their peace", "friendship": "in friendship", "alliance": "in alliance"}.get(f.get("how"), "")
            return (f"The houses of {ha} of {self.realm_short(rs[0])} and {hb} of {self.realm_short(rs[1])} were joined "
                    f"by marriage {how}.").replace(" .", ".")
        if k == "coup":
            old = self.ruler(us[0]) if us else "the ruler"
            done = self.pick(a, [f"{f['who']}, {art_of(f['calling'])} {f['calling']}, seized power in {self.realm_short(rs[0])} from {old}.",
                                 f"{f['who']} of {self.realm_short(rs[0])}, {art_of(f['calling'])} {f['calling']}, overthrew {old} in a coup."])
            return done + reasons.coup(self, a)
        if k == "defection":
            return (f"{f['who']}, {art_of(f['calling'])} {f['calling']} of {self.realm_short(rs[0])}, took {town} over to "
                    f"{self.realm_short(rs[1])}.")
        if k == "ruler_left":
            who = self.ruler(us[0])
            why = " when the realm changed its ways" if f.get("why") == "reform" else ""
            return f"{who} of {self.realm_short(rs[0])} stepped down after {self.years(f['reign'])}{why}."
        if k == "hired":
            return f"{realm[0].upper() + realm[1:]} hired swords against {self.realm_short(rs[1])}."
        if k == "mining":                      # (told in full when it happened: sim/mining.py)
            return f["text"]
        if k == "command_void":
            why = f.get("why")
            if f.get("command", {}).get("type") == "war" and len(rs) == 2 and why in ("at war", "no border"):
                reason = ("they were already at war" if why == "at war"
                          else "no route joins their lands, so they have no border to fight on")
                return (f"The call for war between {self.realm_short(rs[0])} and {self.realm_short(rs[1])} "
                        f"came to nothing: {reason}.")
            kind = f.get("command", {}).get("type")
            if kind in EVENT_WORDS and why:
                return f"The {EVENT_WORDS[kind]} called down on this year came to nothing: {why}."
            return None
        return None

    # ── pieces ──
    @staticmethod
    def share(x) -> str:
        pct = x * 100
        if pct >= 95:
            return "nearly all"
        if pct >= 60:
            return f"about {int(round(pct, -1))} in 100"
        return f"about {max(1, int(round(pct)))} in 100"

    @staticmethod
    def years(n) -> str:
        n = int(n)
        return f"{n} year{'s' if n != 1 else ''}"

    def first_ruler(self, r) -> str:
        rulers = self.R.realm_list[r]["rulers"]
        return self.ruler(rulers[0]) if rulers else "its rulers"

    def cause_town(self, a):
        for c in a["causes"]:
            ss = self.R.annals.log[c]["settlements"]
            if ss:
                return self.town(ss[0])
        return None

    def cause_event_name(self, a):
        for c in a["causes"]:
            ev = self.R.annals.log[c]["events"] if 0 <= c < len(self.R.annals.log) else []
            if ev:
                return self.event(ev[0])
        return None

    WHY = {"stronger": "", "other species": "against a people of another kind", "other faith": "over faith",
           "lost lands": "to win back towns it had lost", "turmoil": "while {b} was in turmoil",
           "forced": "", "ambition": "", "rich neighbour": "for the wealth of {b}", "better arms": "with better arms",
           "feud": "in an old feud between their rulers", "plunder": "to plunder a richer neighbour and make good a thin treasury",
           "hire": "emboldened by the hired swords a full treasury could buy", "raid": "to raid and plunder",
           "expansion": "in a bid for wider lands", "felled woods": "for the woods that had been cut down"}

    @staticmethod
    def why_text(w, b):
        if w.startswith("covets "):
            return "to have its " + w[7:].replace("_", " ")
        return Teller.WHY.get(w, "").format(b=b)

    def war_why(self, a) -> str:
        b = self.realm_short(a["realms"][1])
        parts = [self.why_text(w, b) for w in a["why"]]
        parts = [p for p in parts if p]
        if "stronger" in a["why"] and not parts:
            return ", trusting in its greater strength"
        if not parts:
            return ""
        if len(parts) == 1:
            return ", " + parts[0]
        return ", " + ", ".join(parts[:-1]) + " and " + parts[-1]

    GRIEF = {"other species": "under rulers of another kind", "other faith": "under rulers of another faith",
             "far from the capital": "far from the capital", "turmoil": "in a time of turmoil",
             "conquered": "conquered not long before", "hard rule": ""}

    def grievance(self, why) -> str:
        parts = [self.GRIEF.get(w, "") for w in why]
        parts = [p for p in parts if p]
        return (" (" + ", ".join(parts) + ")") if parts else ""

    def fall_why(self, a) -> str:
        kinds = []
        for c in a["causes"]:
            k = self.R.annals.log[c]["kind"]
            text = {"succession_crisis": "a quarrel over the throne", "taken": "lost towns", "battle": "lost battles",
                    "struck": "plague and hard years", "crowned": "a child on the throne",
                    "realm_founded": "towns breaking away", "rising": "risings", "unrest": "unrest",
                    "ruler_died": "the death of its ruler", "raids_began": "raiders on its borders"}.get(k)
            if text and text not in kinds:
                kinds.append(text)
        if a["figures"].get("peak_towns", 0) >= 15 and a["figures"].get("towns", 0) >= 15:
            kinds.append("its own great size")
        if a["figures"].get("worn", 0) >= 0.6:
            kinds.append("the slackness of a ruling class long in power")
        return (", worn down by " + _join(kinds)) if kinds else ""

    def regime_text(self, a) -> str:
        f = a["figures"]
        realm = self.realm_short(a["realms"][0])
        old, new = REGIMES[f["from"]]["label"], REGIMES[f["to"]]["label"]
        how, why = f.get("how"), a["why"]
        art = "an" if new[0] in "aeiou" else "a"
        if how == "revolution":
            return f"A revolution overthrew the {old} of {realm}; it became {art} {new}."
        if how == "coup":
            return f"A strongman took power in {realm}: the {old} became {art} {new}."
        if how == "conquest":
            if "empire" in why:
                return f"{realm}, grown too great to be ruled by assemblies, turned to {art} {new}."
            return f"{realm}, swollen by conquest, remade itself as {art} {new}."
        if how == "forced":
            if "too large" in why:
                return f"{realm} grew too large for its {old} and became {art} {new}."
            if "growth" in why:
                return f"{realm} grew beyond a chiefdom's reach and became {art} {new}."
            return f"{realm} lost the learning its {old} rested on and became {art} {new}."
        because = {"wealth": " as its merchants grew rich", "new learning": " as new learning spread"}
        tail = next((because[w] for w in why if w in because), "")
        return f"{realm} reformed itself from {art_of(old)} {old} to {art} {new}{tail}."

    def stance_text(self, a) -> str:
        f = a["figures"]
        realm = self.realm_short(a["realms"][0])
        to = f["to"]
        text = {"expansionist": "turned to conquest and the gathering of lands", "isolationist": "withdrew from its neighbours' quarrels",
                "colonialist": "began to look overseas for lands to claim", "city_state": "settled into the ways of a fortified trading city-state",
                "nomadic": "took to the open land and the saddle", "neutral": "gave up its settled aim"}.get(to, "changed its aims")
        tail = ""
        if "after defeat" in a["why"]:
            tail = ", after its defeat"
        elif "too large" in a["why"]:
            tail = ", having outgrown its old ways"
        return f"{realm} {text}{tail}."

    def sundered(self, a) -> str:
        f = a["figures"]
        name = self.event(a["events"][0], start=True) if a["events"] else "The land moved"
        towns = [self.town(i) for i in a["settlements"]]
        area = self.count(f.get("area_km2", 0))
        if f.get("how") == "rise":
            if towns:
                return f"{name}: land rose from the sea, and the drowned ruins of {_join(towns)} stood dry again."
            return self.pick(a, [f"{name}: new land rose from the sea.", f"{name}: the sea bed rose and became land."])
        lost = f", taking {_join(towns)} with it" if towns else ""
        dead, fled = f.get("deaths", 0), f.get("fled", 0)
        toll = ""
        if dead or fled:
            toll = f"; about {self.count(dead)} died" + (f" and {self.count(fled)} fled" if fled else "")
        return f"{name}: about {area} km² of land sank beneath the sea{lost}{toll}."

    def abandoned(self, a) -> str:
        f = a["figures"]
        town = self.town(a["settlements"][0])
        cause = f.get("cause")
        if cause in ("destroyed", "drowned"):
            name = self.event(a["events"][0]) if a["events"] else None
            if cause == "drowned":
                return f"{town} sank beneath the sea" + (f" in {name}." if name else ".")
            return f"{town} was destroyed" + (f" by {name}." if name else ".")
        if cause == "blight":
            shock = f.get("shock")
            if shock in ("sacked", "razed"):
                c = self.R.annals.log[a["causes"][0]] if a["causes"] else None
                by = f" by {self.realm_short(c['realms'][0])}" if c and c["realms"] else ""
                return f"{town} lay deserted after it was {shock}{by}."
            name = self.event(a["events"][0]) if a["events"] else None
            if name:
                return f"{town}, emptied by {name}, was abandoned."
            return f"{town} was abandoned after hard years emptied it."
        if cause == "country":
            return f"{town} was abandoned as the people of the country around it died or moved away."
        if cause == "soil":
            return f"{town} was abandoned when its fields, farmed hard for generations, wore out."
        if cause == "trade":
            return f"{town} was abandoned when the trade that fed it fell away."
        if cause == "fortune":
            return f"{town} dwindled as its people drifted to other towns, and at last was abandoned."
        return f"{town} was abandoned."

    @staticmethod
    def major(a) -> bool:
        k, f = a["kind"], a["figures"]
        if k == "mining":                      # the large and the new; the rest is a realm's and a place's small change
            return (f["what"] in ("invented", "woke") or (f["what"] == "hold" and f["first"])
                    or (f["what"] == "cave_in" and f["dead"] >= MINOR_CAVE_IN))
        if k in MINOR:
            return (k == "crowned" and f.get("how") in ("usurper", "coup", "claim")) or (
                k == "command_void" and (f.get("command") or {}).get("type") in EVENT_WORDS)
        if k == "ruler_died":
            return f.get("how") not in MINOR_DEATHS
        if k == "struck":
            return f.get("loss", 0) >= MINOR_STRUCK
        if k == "battle":
            return sum(f.get("dead", [])) + f.get("civilians", 0) >= MINOR_BATTLE
        if k == "rising":
            return f.get("outcome") != "crushed"
        if k == "discovery_realm":
            return f.get("tech") in NOTABLE_TECHS and f.get("how") in NOTABLE_HOW
        return True

    # ── many records ──
    def chronicle(self, since=None, until=None, realm=None, most=200) -> list[dict]:
        log = self.R.annals.log
        if realm is not None:
            records = self.R.annals.about("realms", realm)
        else:
            records = log
        out = []
        for a in records:
            if (since is not None and a["year"] < since) or (until is not None and a["year"] > until):
                continue
            if realm is None and not self.major(a):
                continue                                          # the world chronicle leaves out small things
            if realm is not None and a["kind"] in ("founded", "named"):
                continue
            text = self.sentence(a)
            if text:
                out.append({"id": a["id"], "year": a["year"], "kind": a["kind"], "text": text})
        out.sort(key=lambda x: (x["year"], x["id"]))
        return out[-most:] if most else out

    def story(self, i: int) -> dict:
        places, R = self.places, self.R
        if not 0 <= i < len(places.row):
            raise ValueError("no such settlement")
        records = sorted(R.annals.about("settlements", i), key=lambda a: (a["year"], a["id"]))
        lines = []
        for a in records:
            if a["kind"] in ("realm_fell", "peace") and len(a["settlements"]) > 1:
                continue
            text = self.sentence(a)
            if text:
                lines.append({"id": a["id"], "year": a["year"], "kind": a["kind"], "text": text})
        why = None
        fell = [a for a in records if a["kind"] == "abandoned"]
        if places.abandoned[i] >= 0 and fell:
            why = self.why(fell[-1], i)
        item = {"id": i, "name": places.name[i], "meaning": places.meaning[i], "language": places.language[i],
                "founded": places.founded[i], "abandoned": places.abandoned[i] if places.abandoned[i] >= 0 else None,
                "size": int(round(float(places.size[i]))),
                "realm": int(R.owner[i]) if i < R.owner.size and R.owner[i] >= 0 else None,
                "faith": int(R.belief.held[i]) if i < R.belief.held.size and R.belief.held[i] >= 0 else None,
                "drowned": dict(places.drowned[i]) if i in getattr(places, "drowned", {}) else None}
        return {"settlement": item, "story": lines, "why": why}

    def why(self, record, i) -> dict:
        """Why a place is a ruin: the abandonment, the chain of causes behind it, and happenings round it before."""
        R = self.R
        chain = R.annals.chain(record["id"])
        steps = []
        for a in chain[1:]:
            text = self.sentence(a)
            if text:
                steps.append({"id": a["id"], "year": a["year"], "kind": a["kind"], "text": text})
        steps.sort(key=lambda x: (x["year"], x["id"]))
        near = self.near_events(i, record["year"])
        summary = self.sentence(record)
        if steps:
            summary += " Behind it: " + " ".join(s["text"] for s in steps[-4:])
        elif near:
            summary += " Before that: " + " ".join(n["text"] for n in near[-3:])
        return {"text": summary, "abandoned": {"id": record["id"], "year": record["year"],
                                               "cause": record["figures"].get("cause")},
                "chain": steps, "nearby": near}

    def near_events(self, i, year) -> list[dict]:
        """Events of the events log that reached the town in the NEAR_YEARS before `year`."""
        row = int(self.places.row[i])
        xyz = self.R.world.xyz
        out = []
        for e in self.events:
            if not year - NEAR_YEARS <= e["year"] <= year:
                continue
            hit = False
            if e["type"] == "plague":
                hit = any(p.get("settlement") == i for p in e.get("path", []))
            else:
                km = EARTH_KM * math.acos(min(1.0, float(xyz[row] @ xyz[e["row"]])))
                hit = km <= max(e.get("radius_km", 0.0), 30.0)
            if hit:
                deaths = e["effects"].get("deaths", 0)
                out.append({"event": e["id"], "year": e["year"], "type": e["type"],
                            "text": f"{self.event(e['id'], start=True)} ({e['year']}) reached it; in all it killed about {self.count(deaths)}."
                            if deaths else f"{self.event(e['id'], start=True)} ({e['year']}) reached it."})
        return out


def art_of(word: str) -> str:
    return "an" if word[0] in "aeiou" else "a"


def _join(parts):
    if len(parts) <= 1:
        return "".join(parts)
    return ", ".join(parts[:-1]) + " and " + parts[-1]


# ── the kinds of the round-5 contract (docs/archive/contracts-round5.md), told plainly until their module describes them ──
def _num(f, *keys):
    for k in keys:
        v = f.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return float(v)
    return None


def _towns(a, t, most=3) -> str:
    names = [t.town(i) for i in a.get("settlements", [])[:most]]
    return _join(names)


def _where(a, t) -> str:
    towns = _towns(a, t)
    return f" at {towns}" if towns else ""


def _dead(f, t, word="died") -> str:
    n = _num(f, "killed", "dead", "deaths")
    return f"; about {t.count(n)} {word}" if n else ""


def _realm0(a, t, cap=False) -> str:
    rs = a.get("realms") or []
    text = t.realm(rs[0]) if rs else "a realm"
    return text[0].upper() + text[1:] if cap else text


def _tech(f) -> str:
    return str(f.get("tech") or f.get("what") or "a new art").replace("-", " ")


def _hazard(word):
    def tell(a, t):
        return f"{word}{_where(a, t)}{_dead(a['figures'], t, 'were killed')}."
    return tell


def _sea(direction):
    def tell(a, t):
        m = _num(a["figures"], "metres", "m")
        by = f" by about {m:.1f} m" if m else ""
        lost = _towns(a, t)
        return f"The sea {direction}{by}" + (f", reaching {lost}." if lost else ".")
    return tell


def _river_moved(a, t):
    rows = _num(a["figures"], "rows")
    far = f" across {int(rows)} stretches of land" if rows else ""
    return f"A river left its bed and found a new course{far}{_where(a, t)}."


def _plague(a, t):
    f = a["figures"]
    name = f.get("name")
    what = f"The {name}" if name else "A plague"
    return f"{what} broke out{_where(a, t)}{_dead(f, t)}."


def _famine(a, t):
    return f"Famine struck{_where(a, t)}{_dead(a['figures'], t, 'starved')}."


def _shortage(a, t):
    good = str(a["figures"].get("good") or "food").replace("-", " ")
    return f"A shortage of {good} was felt{_where(a, t)}."


def _migration(a, t):
    f = a["figures"]
    n = _num(f, "people")
    who = f"About {t.count(n)} people" if n else "Many people"
    towns = [t.town(i) for i in a.get("settlements", [])[:2]]
    if len(towns) == 2:
        return f"{who} left {towns[0]} for {towns[1]}."
    return f"{who} moved away" + (f" from {towns[0]}." if towns else " to new lands.")


def _personal_union(a, t):
    rs = a.get("realms") or []
    if len(rs) >= 2:
        return f"{_realm0(a, t, True)} and {t.realm(rs[1])} came under one ruler."
    return f"{_realm0(a, t, True)} was joined to another crown under one ruler."


def _colony(a, t):
    town = _towns(a, t, 1)
    return f"{_realm0(a, t, True)} founded a colony" + (f" at {town}." if town else " across the water.")


def _heir(a, t):
    us = a.get("rulers") or []
    who = t.ruler(us[0]) if us else None
    return f"{_realm0(a, t, True)} named {who + ' as ' if who else ''}an heir to the throne."


def _discovery_realm(a, t):
    return f"{_realm0(a, t, True)} came to know {_tech(a['figures'])}."


def _institution(a, t):
    return f"{_realm0(a, t, True)} took up {_tech(a['figures'])}."


FALLBACK = {
    "earthquake": _hazard("An earthquake shook the land"), "eruption": _hazard("A volcano erupted"),
    "flood": _hazard("A great flood came"), "river_moved": _river_moved, "sea_rose": _sea("rose"),
    "sea_fell": _sea("fell"), "plague": _plague, "famine": _famine, "shortage": _shortage, "migration": _migration,
    "personal_union": _personal_union, "colony_founded": _colony, "heir_named": _heir,
    "discovery_realm": _discovery_realm, "institution": _institution,
}
CONTRACT_KINDS = tuple(FALLBACK)


def _register_parts() -> None:
    """The DESCRIBE dicts of the modules that write annals kinds of their own. Imported lazily (here, after the class),
    and a module without DESCRIBE, or one that cannot be imported, is passed over: FALLBACK tells its kinds."""
    import importlib
    for name in ("economy", "realms", "characters", "hazards", "disease", "woods", "raids"):
        try:
            module = importlib.import_module(f"{__package__}.{name}")
        except ImportError:
            continue
        describe = getattr(module, "DESCRIBE", None)
        if isinstance(describe, dict):
            register(describe)


_register_parts()
