"""Characters: people who rise out of the history, with bonds and deeds, and cards (stages 2 to 4 of characters-design.md).

Nobody is scheduled. Each turn (every EVERY years) each town has a small chance of bringing forth someone notable, and
what the town is like (large and peaceful, wealthy, on a coast, under a harsh ruler, at war, in strong magic) weights
which calling it is. Rulers become characters too, once they have done something.

Everyone has eight attributes (1 to 10) and three or four traits, never two from one line. A trait is only listed if
something here reads it: each one scales how well a calling works (TRAIT_FORCE) or how hard a bond lands and how fast
it fades (TRAIT_BOND). What a calling does is limited to what the history really models:

    scientist, inventor   keep their town in ferment (technologies come faster), and are credited with its discoveries
    merchant, maker       raise their town's wealth
    military hero         add to their realm's might, and take credit for its battles and towns
    mage                  add to the might of a realm that stands on strong magic
    revolutionary         raise unrest in their realm; credited with risings and new realms
    lawgiver              lower it
    healer                fewer die in a bad year in their town
    prophet               credited with faiths that spread or split
    explorer              credited with first landings (kept for later: nothing here moves ships)

Bonds come only from what the annals record: war, battle, a town taken, peace, a rising. They decay unless a trait
says otherwise; past thresholds a pair are `ally`, `friend`, `rival` or `nemesis`, and rulers who are nemeses fight
sooner. A character with no deed has no card. Rarity follows from deeds (their weight).

With `[politics]` on (sim/politics.py) there is more: rulers' houses marry (after a peace, or when rulers are friends:
the marriage keeps the peace for a generation and gives a claim to the throne if a succession is in doubt), and a
hero, lawgiver or revolutionary of high ambition and a treacherous, restless or proud nature may seize the throne of
a realm in unrest or under a weak ruler, or a hero may take a town over to a friend or enemy of the realm.

A ruler of a realm whose throne passes to an heir names one (calling `heir`, annals `heir_named`): a character of the
ruling house, a generation younger, whose traits shape the succession (realms.HEIR_TRAITS: an idle or craven heir is
contested) and who, if ambitious and treacherous, may seize the throne before the time (a plot, as above).

Skill by practice: everyone grows in what they do (SKILL_AREA): a turn at their calling, a deed of it, a battle for a
hero, a discovery for a scientist; skill (0 to SKILL_MAX) raises the force of their work by up to SKILL_FORCE. Rulers'
rule and war skills are kept on the ruler (realms.py, raising ability and martial as they act) and shown here.

Chance is keyed to the history's seed, so histories repeat exactly. Off, nothing here exists.
"""

from __future__ import annotations

import copy

import numpy as np

from . import rng

EVERY = 5                       # years between turns
SPAWN = 0.0025                  # per year per town of 500 people (x sqrt(size / 500)) of bringing forth someone
SPAWN_MIN_SIZE = 150.0
ADULT, PRIME_END = 22, 0.85     # an active life: from ADULT years to this share of the lifespan
WORKS = 0.05                    # chance a turn that a character does something of note in their calling
WORKS_TEXT = {"scientist": "kept a school at {place}", "inventor": "made a device that spread from {place}",
              "revolutionary": "stirred the people of {place}", "hero": "defended {place}",
              "explorer": "went beyond the known lands from {place}", "mage": "worked a great spell at {place}",
              "prophet": "preached at {place}", "merchant": "opened a trading house at {place}",
              "healer": "nursed {place} through a bad year", "maker": "raised a monument at {place}",
              "lawgiver": "gave {place} its laws", "heir": "learned statecraft at the court of {place}"}
HERO_MIGHT = 0.06               # a hero adds this x (might / 10) x trait force to a realm's might (share)
MAGE_MIGHT = 0.04
REVOLT = 0.012                  # unrest a turn a revolutionary adds in their realm, x (ambition / 10)
LAW = 0.02                      # share of its unrest a lawgiver's realm sheds a turn
HEAL = 0.3                      # share of a bad year's deaths a healer's town is spared
WEALTH_PATRON = 0.04            # wealth a merchant or maker adds to their town
MARRY_PEACE = 0.25              # chance a peace between two realms is sealed by a marriage of their houses
MARRY_FRIENDS = 0.03            # a turn, for neighbouring realms whose rulers are friends (x 1.5 if allies)
KIN_MAX = 6                     # marriages a realm remembers
PLOT_AT = 0.45                  # unrest above which a realm may be seized (or under a weak ruler, ability below 0.3)
COUP_CHAR = 0.03                # a turn for a plotter, x (0.5 + unrest above PLOT_AT + 0.5 if the ruler is weak) x ambition / 10
PLOTTERS = ("treacherous", "restless", "proud")
DEFECT = 0.04                   # a turn for a hero in a realm in unrest or at war, x how low the town's loyalty is
BOND_DECAY = 0.03               # share a bond fades towards 0 a turn
GRUDGE_WAR = 0.2                # a quarrel between realms outlives their rulers (the house's grudge): a war declared adds this ...
GRUDGE_TAKEN = 0.22             # ... a town taken adds this
GRUDGE_PEACE = 0.75             # a peace leaves this share of it
GRUDGE_MARRIAGE = 0.5           # a marriage of the houses, this share
GRUDGE_DECAY = 0.025            # share lost a turn (a half-life of about 140 years)
GRUDGE_MAX = 1.5
BOND_MAX = 2.0
CARD_MIN = 2.0                  # deeds' weight a character needs to be worth a card
LABELS = ((1.0, "ally"), (0.5, "friend"), (-1.0, "nemesis"), (-0.5, "rival"))
FEUD = -1.0                     # rulers whose standing is below this fight sooner
HEIR_NAME = 0.35                # chance a turn a ruler whose throne passes to an heir names one, if none is living
HEIR_GAP = (0.2, 0.45)          # the heir is this share of the lifespan younger than the ruler
HEIR_FROM = 0.35                # ... named once the ruler is this share of the lifespan old
SKILL_TURN = 0.03               # skill gained a turn at one's calling (active years)
SKILL_DEED = 0.06               # and a deed of it
SKILL_MAX = 1.0
SKILL_FORCE = 0.4               # a calling's force x (1 + this x skill)
SKILL_AREA = {"scientist": "learning", "inventor": "learning", "hero": "war", "mage": "magic", "revolutionary": "intrigue",
              "lawgiver": "law", "merchant": "trade", "maker": "craft", "healer": "healing", "prophet": "faith",
              "explorer": "sea", "heir": "rule", "ruler": "rule"}
RARITY = ((24.0, "legendary"), (12.0, "epic"), (6.0, "rare"), (3.0, "uncommon"), (0.0, "common"))

ATTRIBUTES = ("might", "cunning", "ambition", "mercy", "zeal", "curiosity", "charm", "wisdom")
CALLINGS = ("scientist", "inventor", "revolutionary", "hero", "explorer", "mage", "prophet", "merchant", "healer",
            "maker", "lawgiver")
LEANS = {"scientist": ("curiosity", "wisdom"), "inventor": ("curiosity", "cunning"), "revolutionary": ("ambition", "charm"),
         "hero": ("might", "ambition"), "explorer": ("curiosity", "might"), "mage": ("wisdom", "zeal"),
         "prophet": ("zeal", "charm"), "merchant": ("cunning", "charm"), "healer": ("mercy", "wisdom"),
         "maker": ("charm", "curiosity"), "lawgiver": ("wisdom", "mercy")}
# the lines of traits: one option from each line chosen, never two from the same line
LINES = (("brave", "craven"), ("merciful", "cruel", "vengeful"), ("forgiving", "vengeful"), ("honest", "deceitful"),
         ("generous", "greedy"), ("humble", "proud"), ("patient", "rash"), ("devout", "sceptic"),
         ("trusting", "suspicious"), ("gregarious", "solitary"), ("content", "restless", "envious"),
         ("diligent", "idle"), ("calm", "wrathful"), ("loyal", "treacherous"), ("traditional", "inventive"),
         ("frail", "hardy"))
# how much a trait helps (+) or hinders (-) a calling's work: calling -> {trait: change}; "all" counts everywhere
TRAIT_FORCE = {"all": {"diligent": 0.2, "idle": -0.3, "hardy": 0.1, "frail": -0.1},
               "hero": {"brave": 0.25, "craven": -0.3, "rash": 0.1, "wrathful": 0.1},
               "scientist": {"inventive": 0.3, "traditional": -0.15, "sceptic": 0.1, "patient": 0.15, "rash": -0.1},
               "inventor": {"inventive": 0.35, "traditional": -0.2, "patient": 0.1},
               "merchant": {"greedy": 0.15, "generous": 0.1, "honest": 0.1, "deceitful": 0.05, "gregarious": 0.15},
               "maker": {"generous": 0.15, "gregarious": 0.1},
               "revolutionary": {"restless": 0.2, "treacherous": 0.2, "envious": 0.15, "calm": -0.15},
               "lawgiver": {"patient": 0.2, "honest": 0.15, "merciful": 0.1, "traditional": 0.1},
               "healer": {"merciful": 0.25, "generous": 0.1, "patient": 0.1},
               "prophet": {"devout": 0.3, "gregarious": 0.1, "sceptic": -0.2},
               "mage": {"patient": 0.1, "curious": 0.0, "devout": 0.1},
               "explorer": {"restless": 0.3, "brave": 0.15, "content": -0.2}}
# how hard a bond lands (enmity) or builds (trust), and how fast it fades
TRAIT_BOND = {"enmity": {"merciful": 0.7, "forgiving": 0.8, "cruel": 1.3, "vengeful": 1.4, "proud": 1.15, "envious": 1.2,
                         "wrathful": 1.3, "calm": 0.85, "suspicious": 1.1},
              "trust": {"trusting": 1.2, "suspicious": 0.8, "loyal": 1.3, "treacherous": 0.7, "honest": 1.1,
                        "deceitful": 0.8, "gregarious": 1.1, "solitary": 0.85, "generous": 1.1, "greedy": 0.9},
              "decay": {"vengeful": 0.0, "forgiving": 2.0, "patient": 0.8, "wrathful": 1.2}}
DEEDS = {"battle won": 1.5, "town taken": 2.0, "realm founded": 4.0, "rising": 2.5, "discovery": 2.5,
         "faith": 2.0, "reign": 1.0, "sacked": 2.0, "razed": 2.5, "crushed": 2.0, "joined": 1.2, "conquered": 1.5,
         "peace": 1.0, "war": 0.5, "work": 1.0, "wealth": 1.0, "law": 1.5, "marriage": 1.5, "coup": 4.0,
         "defection": 2.5, "heir": 0.5}


def _clip(x, lo, hi):
    return max(lo, min(hi, x))



def _town(places, i) -> str:
    """A place's name as the sentences say it: an unnamed one is just a town."""
    name = places.name[i]
    return "a town" if name is None else str(name)


class Characters:
    def __init__(self, world, scenario, seed: int):
        self.seed = int(seed)
        self.rate = float(scenario.characters["rate"])
        self.world = world
        self.species = scenario.species
        self.lifespan = np.array([s["lifespan"] for s in self.species], float)
        self.magic_on = bool(scenario.magic["enabled"])
        self.places = self.realms = self.economy = self.magic = self.peoples = self.trade = None
        self._reset()

    def reland(self, world) -> None:
        self.world = world

    def _reset(self) -> None:
        self.people: list[dict] = []
        self._rulers: dict = {}                         # ruler id -> its first character, of the people read so far
        self._indexed = 0
        self.bonds: dict[str, dict] = {}                # "a:b" (a < b) -> {"v": standing, "why": [short notes]}
        self.grudge: dict[str, float] = {}              # "a:b" (realms, a < b) -> ill will between the houses, lasting beyond one ruler
        self.cursor = 0                                  # annals read so far
        self.seen_rulers = 0                             # rulers considered so far
        self.marry_cursor = 0                            # annals read for marriages so far
        self.hero_power: dict[int, float] = {}
        self.patron: dict[int, float] = {}
        self.healers: dict[int, float] = {}
        self.year = 0

    # ── rolling ──
    def _roll(self, year, key, species, calling, home_row) -> tuple[dict, list[str]]:
        u = rng.uniform(self.seed, "characters.attr", year, key * 16 + np.arange(16))
        attrs = {a: int(_clip(round(5.5 + 3.2 * (u[i] - 0.5) * 1.6 + 0.0), 1, 10)) for i, a in enumerate(ATTRIBUTES)}
        for a in LEANS.get(calling, ()):
            attrs[a] = int(_clip(attrs[a] + 2, 1, 10))
        g = rng.generator(self.seed, "characters.traits", year, key)
        lines = list(range(len(LINES)))
        g.shuffle(lines)
        traits, taken = [], set()
        for li in lines:
            if len(traits) >= 3 + int(g.random() < 0.4):
                break
            options = [o for o in LINES[li] if o not in taken]
            w = []
            for o in options:
                x = 1.0
                if o == "craven" and attrs["might"] >= 9 or o == "brave" and attrs["might"] <= 2:
                    x = 0.0
                if o == "idle" and attrs["ambition"] >= 8:
                    x = 0.0
                if o in ("cruel", "vengeful") and attrs["mercy"] >= 8:
                    x = 0.0
                if o == "merciful":
                    x = attrs["mercy"] / 5.0
                if o == "cruel":
                    x = (11 - attrs["mercy"]) / 5.0
                if o == "inventive":
                    x = 0.4 + attrs["curiosity"] / 5.0
                if o == "devout":
                    x = 0.4 + attrs["zeal"] / 5.0
                if o == "wrathful":
                    x = 1.0 if attrs["mercy"] > 4 else 1.6
                w.append(x)
            if sum(w) <= 0:
                continue
            o = options[int(g.choice(len(options), p=np.array(w) / sum(w)))]
            traits.append(o)
            taken.add(o)
        return attrs, traits

    def _force(self, c: dict, calling: str | None = None) -> float:
        table = TRAIT_FORCE["all"]
        own = TRAIT_FORCE.get(calling or c["calling"], {})
        x = 1.0 + sum(table.get(t, 0) + own.get(t, 0) for t in c["traits"])
        x *= 1.0 + SKILL_FORCE * self.skill(c, SKILL_AREA.get(calling or c["calling"], ""))
        return max(0.1, x)

    @staticmethod
    def skill(c: dict, area: str) -> float:
        return float(c.get("skill", {}).get(area, 0.0))

    @staticmethod
    def _practise(c: dict, area: str, amount: float) -> None:
        sk = c.setdefault("skill", {})
        sk[area] = round(min(SKILL_MAX, float(sk.get(area, 0.0)) + amount), 3)

    def _bond_scale(self, c: dict, kind: str) -> float:
        x = 1.0
        for t in c["traits"]:
            x *= TRAIT_BOND[kind].get(t, 1.0)
        return x

    # ── the people ──
    def _make(self, year, species, calling, row, place, realm, ruler=None, attrs=None, traits=None, born=None, home=None) -> int:
        cid = len(self.people)
        rolled_attrs, rolled_traits = self._roll(year, cid, species, calling, row)
        attrs = attrs or rolled_attrs
        traits = traits or rolled_traits
        u = rng.uniform(self.seed, "characters.life", year, cid * 8 + np.arange(8))
        span = float(self.lifespan[species])
        age = ADULT * (span / 60.0) ** 0.5 + float(u[0]) * 0.25 * span if born is None else year - born
        life = span * (0.55 + 0.6 * float(u[1]))
        if "hardy" in traits:
            life *= 1.2
        if "frail" in traits:
            life *= 0.8
        lid = self.realms.namer.language(species, row) if self.realms is not None else -1
        name, meaning = self.realms.namer.person(lid, "characters.name", year, cid) if self.realms is not None else ("?", "")
        c = {"id": cid, "name": name, "meaning": meaning, "species": int(species), "calling": calling, "place": int(place),
             "row": int(row), "realm": realm, "born": int(round(year - age)) if born is None else int(born), "died": None,
             "death_age": round(float(max(life, age + 3)), 1), "attrs": attrs, "traits": traits, "deeds": [], "score": 0.0,
             "ruler": ruler, "sex": "m" if u[2] < 0.5 else "f", "key": cid * 7919 + 13, "home": home or ""}
        self.people.append(c)
        return cid

    def _alive(self, c, year=None) -> bool:
        year = self.year if year is None else year
        return c["died"] is None and c["born"] + ADULT <= year

    def _active(self, c, year) -> bool:
        age = year - c["born"]
        return c["died"] is None and age >= ADULT and age <= PRIME_END * c["death_age"]

    def _deed(self, c, year, kind, text, annal=None) -> None:
        if any(d["text"] == text for d in c["deeds"]):
            return
        same = sum(1 for d in c["deeds"] if d["kind"] == kind)
        w = DEEDS.get(kind, 1.0) / (1.0 + 0.6 * same)             # the tenth of a kind counts for less than the first
        c["deeds"].append({"year": int(year), "kind": kind, "text": text, "annal": annal, "weight": w})
        c["score"] = round(c["score"] + w, 2)

    # ── a turn ──
    def step(self, year, places, realms, economy, magic, peoples) -> None:
        self.year = int(year)
        if year % EVERY:
            return
        self.places, self.realms, self.economy, self.magic, self.peoples = places, realms, economy, magic, peoples
        self._die(year)
        self._sync_rulers(year)
        self._spawn(year)
        self._read_annals(year)
        self._act(year)
        if self.realms.politics is not None:
            self._marriages(year)
            self._heirs(year)
            self._plots(year)
        self._cool()

    def _die(self, year) -> None:
        for c in self.people:
            if c["died"] is None and year - c["born"] >= c["death_age"]:
                c["died"] = int(year)

    def _sync_rulers(self, year) -> None:
        R = self.realms
        ruled = {c["ruler"] for c in self.people if c["ruler"] is not None}
        for rid in range(len(R.ruler_list)):
            ruler = R.ruler_list[rid]
            if rid in ruled or ruler.get("twin") in ruled:       # (a personal union: one person, one character)
                continue
            reign = (ruler["died"] if ruler["died"] is not None else year) - ruler["crowned"]
            d = ruler["deeds"]
            if (d["won"] + d["sacked"] + d["razed"] + d["crushed"] + d["joined"] + d["converted"] == 0 and reign < 25) \
                    or (ruler["died"] is None and reign < 10):
                continue
            t = ruler["traits"]
            realm = R.realm_list[ruler["realm"]]
            attrs = {"might": 1 + 9 * t["martial"], "cunning": 1 + 9 * ((t["ambition"] + t["ability"]) / 2),
                     "ambition": 1 + 9 * t["ambition"], "mercy": 1 + 9 * (1 - t["cruelty"]), "zeal": 1 + 9 * t["zeal"],
                     "curiosity": 5.0, "charm": 1 + 9 * t["justice"], "wisdom": 1 + 9 * t["ability"]}
            attrs = {a: int(_clip(round(v), 1, 10)) for a, v in attrs.items()}
            traits = []
            if t["martial"] > 0.7:
                traits.append("brave")
            if t["martial"] < 0.25:
                traits.append("craven")
            if t["cruelty"] > 0.7:
                traits.append("cruel")
            if t["cruelty"] < 0.25:
                traits.append("merciful")
            if t["zeal"] > 0.7:
                traits.append("devout")
            if t["justice"] > 0.7:
                traits.append("honest")
            if t["ambition"] > 0.75:
                traits.append("proud")
            if t["ability"] > 0.75:
                traits.append("diligent")
            if not traits:
                traits = ["patient"]
            row = int(self.places.row[realm["capital"]])
            cid = self._make(year, ruler["species"], "ruler", row, realm["capital"], ruler["realm"], ruler=rid, attrs=attrs,
                             traits=traits[:4], born=ruler["born"], home=_town(self.places, realm["capital"]))
            c = self.people[cid]
            c["death_age"] = float(ruler["death_age"])
            c["name"], c["meaning"] = ruler["name"], ruler.get("meaning", "")
            c["died"] = ruler["died"]
            ruled.add(rid)
            self._deed(c, ruler["crowned"], "reign", f"ruled {realm.get('name', 'a realm')} for {max(reign, 1)} years")
            for kind, key, text in (("battle won", "won", "won {n} battles"), ("sacked", "sacked", "sacked {n} towns"),
                                    ("razed", "razed", "razed {n} towns"), ("crushed", "crushed", "crushed {n} risings"),
                                    ("joined", "joined", "brought {n} towns into the realm")):
                if d[key]:
                    self._deed(c, year, kind, text.format(n=d[key]) if d[key] != 1 else
                               text.replace("{n} ", "a ").replace("battles", "battle").replace("towns", "town").replace("risings", "rising"))
                    c["deeds"][-1]["weight"] = DEEDS[kind] * min(d[key], 5) / 2
                    c["score"] = round(c["score"] + c["deeds"][-1]["weight"] - DEEDS[kind], 2)

    def _weights(self, year, ids) -> np.ndarray:
        """(n, calling) how readily each town's circumstances bring forth each calling."""
        P, R, E = self.places, self.realms, self.economy
        n = ids.size
        size = P.size[ids]
        rows = P.rows_of(ids)
        owner = R.owner[ids] if R is not None else np.full(n, -1)
        w = np.ones((n, len(CALLINGS)))
        unrest = np.array([R.realm_list[o]["unrest"] if o >= 0 else 0.0 for o in owner])
        war = np.array([float(o >= 0 and bool(R._at_war(int(o)))) for o in owner])
        wealth = E.wealth[ids] if E is not None and E.wealth.size > ids.max() else np.full(n, 0.5)
        coast = np.asarray(self.world.coast)[rows].astype(float)
        big = np.clip(np.log10(np.maximum(size, 10) / 100.0), 0, 2)
        field = np.asarray(self.magic.strength)[rows] if (self.magic is not None and self.magic_on) else np.zeros(n)
        aff = np.array([self.species[int(P.species[i])]["magic_affinity"] for i in ids.tolist()])
        trade = np.zeros(n)
        if self.trade is not None and self.trade.a.size:
            deg = np.bincount(self.trade.a, minlength=len(P.row)) + np.bincount(self.trade.b, minlength=len(P.row))
            trade = np.clip(deg[ids] / 6.0, 0, 2)
        I = {c: k for k, c in enumerate(CALLINGS)}
        w[:, I["scientist"]] = (0.3 + big) * (1.2 - war) * (0.5 + trade) * (0.5 + wealth)
        w[:, I["inventor"]] = (0.3 + big) * (0.5 + wealth) * (0.5 + trade * 0.5) + 0.3 * (unrest > 0.3)
        w[:, I["revolutionary"]] = 0.1 + 4.0 * np.clip(unrest, 0, 1.5)
        w[:, I["hero"]] = 0.2 + 5.0 * war
        w[:, I["explorer"]] = 0.1 + 1.5 * coast + 0.5 * (size < 800)
        w[:, I["mage"]] = 0.02 + 6.0 * field * aff * (1.0 if self.magic_on else 0.0)
        w[:, I["prophet"]] = 0.2 + 1.0 * np.clip(unrest, 0, 1.2) + 0.5 * war
        w[:, I["merchant"]] = 0.2 + trade * 1.5 + wealth
        w[:, I["healer"]] = 0.4 + 0.3 * big
        w[:, I["maker"]] = 0.1 + 1.8 * np.clip(wealth - 0.4, 0, 1) + 0.3 * big
        w[:, I["lawgiver"]] = 0.1 + 1.5 * np.clip(unrest - 0.2, 0, 1) * (size > 600)
        return w

    def _spawn(self, year) -> None:
        P = self.places
        ids = P.living_ids()
        if ids.size == 0:
            return
        size = P.size[ids]
        ok = size >= SPAWN_MIN_SIZE
        ids, size = ids[ok], size[ok]
        if ids.size == 0:
            return
        p = SPAWN * self.rate * np.sqrt(size / 500.0) * EVERY
        u = rng.uniform(self.seed, "characters.spawn", year, ids)
        hits = np.flatnonzero(u < p)
        if hits.size == 0:
            return
        h = ids[hits]
        w = self._weights(year, h)
        v = rng.uniform(self.seed, "characters.calling", year, h)
        for k, i in enumerate(h.tolist()):
            cum = np.cumsum(w[k] / w[k].sum())
            calling = CALLINGS[int(np.searchsorted(cum, v[k] * cum[-1]))]
            row = int(P.row[i])
            owner = int(self.realms.owner[i]) if self.realms is not None else -1
            self._make(year, int(P.species[i]), calling, row, i, owner if owner >= 0 else None, home=_town(P, i))

    # ── the annals ──
    def _grudge(self, a: int, b: int, add: float, keep: float = 1.0) -> None:
        key = f"{min(a, b)}:{max(a, b)}"
        v = min(self.grudge.get(key, 0.0) * keep + add, GRUDGE_MAX)
        if v >= 0.03:
            self.grudge[key] = round(v, 3)
        else:
            self.grudge.pop(key, None)

    def _bond(self, a: int, b: int, delta: float, why: str, kind: str, year: int) -> None:
        if a == b:
            return
        ca, cb = self.people[a], self.people[b]
        scale = (self._bond_scale(ca, kind) * self._bond_scale(cb, kind)) ** 0.5
        key = f"{min(a, b)}:{max(a, b)}"
        rec = self.bonds.setdefault(key, {"v": 0.0, "why": []})
        rec["v"] = round(_clip(rec["v"] + delta * scale, -BOND_MAX, BOND_MAX), 3)
        if not any(x.startswith(f"{why} (") for x in rec["why"]) and len(rec["why"]) < 6:
            rec["why"].append(f"{why} ({year})")

    def _chars_of_realm(self, r: int, calling=None) -> list[int]:
        out = []
        for c in self.people:
            if c["died"] is not None:
                continue
            if c["calling"] == "ruler":
                live = self.realms.realm_list[c["realm"]]["ruler"] == c["ruler"] if c["realm"] is not None else False
                if live and c["realm"] == r and (calling in (None, "ruler")):
                    out.append(c["id"])
            elif c["realm"] == r and (calling in (None, c["calling"])) and self._active(c, self.year):
                out.append(c["id"])
        return out

    def _read_annals(self, year) -> None:
        R = self.realms
        log = R.annals.log
        for rec in log[self.cursor:]:
            kind, realms = rec["kind"], rec["realms"]
            if kind == "war" and len(realms) == 2:
                att, dfn = realms
                self._grudge(att, dfn, GRUDGE_WAR)
                ra, rd = self._chars_of_realm(att), self._chars_of_realm(dfn)
                for a in ra:
                    for b in rd:
                        both_rulers = self.people[a]["calling"] == "ruler" and self.people[b]["calling"] == "ruler"
                        self._bond(a, b, -0.35 if both_rulers else -0.12, "on opposite sides of a war", "enmity", rec["year"])
                for grp in (ra, rd):
                    for a in grp:
                        for b in grp:
                            if a < b and "ruler" not in (self.people[a]["calling"], self.people[b]["calling"]):
                                self._bond(a, b, 0.1, "fought in the same war", "trust", rec["year"])
            elif kind == "battle" and len(realms) == 2:
                win = rec["figures"].get("winner")
                for r in realms:
                    heroes = self._chars_of_realm(r, "hero")
                    for cid in heroes[:2]:
                        c = self.people[cid]
                        u = rng.uniform(self.seed, "characters.credit", rec["year"], rec["id"] * 8 + cid % 8)
                        self._practise(c, "war", SKILL_DEED)
                        if r == win and u < 0.5:
                            self._deed(c, rec["year"], "battle won", "won a battle", rec["id"])
                        elif r != win and u < 0.15 * (self._force(c, "hero") > 1.0):
                            self._deed(c, rec["year"], "battle won", "held the line in a lost battle", rec["id"])
            elif kind == "taken" and len(realms) == 2:
                att, dfn = realms
                self._grudge(att, dfn, GRUDGE_TAKEN)
                name = _town(self.places, rec["settlements"][0]) if rec["settlements"] else "a town"
                for cid in self._chars_of_realm(att, "hero")[:2]:
                    self._deed(self.people[cid], rec["year"], "town taken", f"took {name}", rec["id"])
                for a in self._chars_of_realm(att, "ruler"):
                    for b in self._chars_of_realm(dfn, "ruler"):
                        self._bond(a, b, -0.3, f"{name} was taken", "enmity", rec["year"])
            elif kind == "peace" and len(realms) == 2:
                self._grudge(realms[0], realms[1], 0.0, GRUDGE_PEACE)
                for a in self._chars_of_realm(realms[0], "ruler"):
                    for b in self._chars_of_realm(realms[1], "ruler"):
                        self._bond(a, b, 0.2, "made peace", "trust", rec["year"])
                        key = f"{min(a, b)}:{max(a, b)}"
                        if key in self.bonds and self.bonds[key]["v"] < 0:
                            self.bonds[key]["v"] = round(self.bonds[key]["v"] * 0.8, 3)
            elif kind == "realm_founded" and realms:
                for cid in self._chars_of_realm(realms[0], "revolutionary")[:1]:
                    self._deed(self.people[cid], rec["year"], "realm founded", "stood at the founding of a realm", rec["id"])
            elif kind == "rising" and realms:
                for cid in self._chars_of_realm(realms[0], "revolutionary")[:1]:
                    c = self.people[cid]
                    self._deed(c, rec["year"], "rising", "led a rising", rec["id"])
                    for r in self._chars_of_realm(realms[0], "ruler"):
                        self._bond(cid, r, -0.4, "rose against the ruler", "enmity", rec["year"])
            elif kind in ("converted", "faith_split"):
                where = rec["realms"] or []
                for r in where[:1]:
                    for cid in self._chars_of_realm(r, "prophet")[:1]:
                        self._deed(self.people[cid], rec["year"], "faith", "was heard when the faith turned", rec["id"])
        self.cursor = len(log)

    # ── what they do ──
    def _act(self, year) -> None:
        R, E = self.realms, self.economy
        self.hero_power, self.patron, self.healers = {}, {}, {}
        recent = getattr(E, "recent", []) if E is not None else []
        for c in self.people:
            if not self._active(c, year) and c["calling"] != "ruler":
                continue
            kind, place, realm = c["calling"], c["place"], c["realm"]
            if self.places.abandoned[place] >= 0 if place < len(self.places.abandoned) else True:
                continue
            if self.realms is not None and kind != "ruler":                         # the realm they live in now
                owner = int(R.owner[place])
                c["realm"] = realm = owner if owner >= 0 else None
            if kind == "ruler":                                              # a ruler's skill is kept on the throne (realms.py)
                if c["ruler"] is not None and c["ruler"] < len(R.ruler_list):
                    for area, v in R.ruler_list[c["ruler"]].get("skill", {}).items():
                        c.setdefault("skill", {})[area] = float(v)
            elif self._active(c, year):
                self._practise(c, SKILL_AREA.get(kind, kind), SKILL_TURN)
            f = self._force(c)
            a = c["attrs"]
            if kind != "ruler":                                              # the ordinary work of a calling, now and then
                u = rng.uniform(self.seed, "characters.works", year, c["id"])
                if u < WORKS * f:
                    self._deed(c, year, "work", WORKS_TEXT[kind].format(place=_town(self.places, place)))
            if kind in ("scientist", "inventor") and E is not None and place < E.ferment.size:
                if f > 0.9:
                    E.ferment[place] = max(int(E.ferment[place]), year + int(30 * f))
            elif kind in ("merchant", "maker"):
                self.patron[place] = self.patron.get(place, 0.0) + WEALTH_PATRON * f
            elif kind == "hero" and realm is not None:
                self.hero_power[realm] = self.hero_power.get(realm, 0.0) + HERO_MIGHT * a["might"] / 10 * f
            elif kind == "mage" and realm is not None:
                self.hero_power[realm] = self.hero_power.get(realm, 0.0) + MAGE_MIGHT * a["wisdom"] / 10 * f
            elif kind == "revolutionary" and realm is not None and R.realm_list[realm]["ended"] is None:
                R.realm_list[realm]["unrest"] = float(R.realm_list[realm]["unrest"] + REVOLT * a["ambition"] / 10 * f)
            elif kind == "lawgiver" and realm is not None and R.realm_list[realm]["ended"] is None:
                u = R.realm_list[realm]["unrest"]
                R.realm_list[realm]["unrest"] = float(u * (1 - LAW * f))
                if u > 0.5 and (year // EVERY) % 8 == c["id"] % 8:
                    self._deed(c, year, "law", f"calmed {R.realm_list[realm].get('name', 'a realm')} in unrest")
            elif kind == "healer":
                self.healers[place] = max(self.healers.get(place, 0.0), HEAL * min(f, 1.5))
        minds: dict[int, list[dict]] = {}
        for c in self.people:
            if c["calling"] in ("scientist", "inventor") and self._active(c, year):
                minds.setdefault(c["place"], []).append(c)
        for (t, p, tech, how) in recent:                                       # credit for discoveries
            since = getattr(E, "since", None)           # credit it once, in the turn it was made (the ledger
            if since is not None and t < since.shape[0] and p < since.shape[1] and year - int(since[t, p]) >= EVERY:
                continue                                # outlives a turn but is not saved, so a fork credited it only once)
            for c in minds.get(p, ()):
                u = rng.uniform(self.seed, "characters.discovery", year, c["id"] * 977 + t % 977)
                if u < 0.5 * min(self._force(c), 1.6):
                    self._deed(c, year, "discovery", f"had a hand in {tech.replace('-', ' ')}")
                    self._practise(c, "learning", SKILL_DEED)
        # a ruler's bond to a revolutionary, and nemeses: rulers' feuds
        if E is not None:
            E.patron = dict(self.patron)

    # ── marriages, coups and defections (with politics) ──
    def _reindex(self) -> None:
        """A character already read has become a ruler: look through them all again when next asked."""
        self._rulers.clear()
        self._indexed = 0

    def _ruler_char(self, rid):
        # (only those new since the last look are read: _reindex is called wherever an old one's ruler changes)
        if rid is None:
            return next((c for c in self.people if c["ruler"] is None), None)
        for c in self.people[self._indexed:]:
            if c["ruler"] is not None:
                self._rulers.setdefault(c["ruler"], c)
        self._indexed = len(self.people)
        return self._rulers.get(rid)

    def _marriages(self, year) -> None:
        """Houses marry after a peace, or when neighbouring rulers are friends."""
        R = self.realms
        log = R.annals.log
        asked = []
        for rec in log[self.marry_cursor:]:
            if rec["kind"] == "peace" and len(rec["realms"]) == 2 and rec["figures"].get("how") in ("peace", "bought", "broke"):
                u = rng.uniform(self.seed, "characters.marry", rec["year"], [rec["id"]])[0]
                if u < MARRY_PEACE:
                    asked.append((rec["realms"][0], rec["realms"][1], "peace", rec["id"]))
        self.marry_cursor = len(log)
        trade = self.trade
        if trade is not None and trade.a.size and R.owner.size:
            oa, ob = R.owner[trade.a].astype(np.int64), R.owner[trade.b].astype(np.int64)
            cross = (oa >= 0) & (ob >= 0) & (oa != ob)
            for key in np.unique(np.minimum(oa, ob)[cross] * 100003 + np.maximum(oa, ob)[cross]).tolist():
                a, b = key // 100003, key % 100003
                bond = self.feud(a, b)
                if bond >= 0.5 and rng.uniform(self.seed, "characters.marry_friends", year, [key])[0] \
                        < MARRY_FRIENDS * (1.5 if bond >= 1.0 else 1.0) * EVERY / 5:
                    asked.append((a, b, "friendship" if bond < 1.0 else "alliance", -1))
        for a, b, how, cause in asked:
            self._marry(year, a, b, how, cause)

    def _marry(self, year, a, b, how, cause) -> None:
        R = self.realms
        ra, rb = R.realm_list[a], R.realm_list[b]
        if ra["ended"] is not None or rb["ended"] is not None or ra["ruler"] is None or rb["ruler"] is None:
            return
        if R.politics.married(a, b, year):
            return
        ha, hb = R.ruler_list[ra["ruler"]], R.ruler_list[rb["ruler"]]
        for realm, other, house, rid in ((ra, b, hb["house"], rb["ruler"]), (rb, a, ha["house"], ra["ruler"])):
            realm["kin"] = (realm["kin"] + [{"realm": int(other), "house": house, "year": int(year), "ruler": int(rid)}])[-KIN_MAX:]
        aid = R.annals.add(year, "marriage", realms=[a, b], rulers=[ra["ruler"], rb["ruler"]],
                           figures={"houses": [ha["house"], hb["house"]], "how": how}, causes=[cause], why=[how])
        self._grudge(a, b, 0.0, GRUDGE_MARRIAGE)
        ca, cb = self._ruler_char(ra["ruler"]), self._ruler_char(rb["ruler"])
        if ca is not None and cb is not None:
            self._bond(ca["id"], cb["id"], 0.6, "the houses were married", "trust", year)
            self.bonds[f"{min(ca['id'], cb['id'])}:{max(ca['id'], cb['id'])}"]["kin"] = int(year)
            self._deed(ca, year, "marriage", f"married into the house of {hb['house']} of {rb['name']}", aid)
            self._deed(cb, year, "marriage", f"married into the house of {ha['house']} of {ra['name']}", aid)

    def _plots(self, year) -> None:
        """A hero, lawgiver or revolutionary of high ambition may seize a throne in unrest; a hero may defect with a town."""
        R = self.realms
        pressed = [x for x in R.realm_list if x["ended"] is None and x["ruler"] is not None
                   and (x["unrest"] > PLOT_AT or R.ruler_list[x["ruler"]]["traits"]["ability"] < 0.3 or R._at_war(x["id"]))]
        if not pressed:
            return
        want = {x["id"] for x in pressed}
        by: dict[int, list] = {}
        for c in self.people:
            if c["calling"] in ("hero", "lawgiver", "revolutionary") and c["realm"] in want and self._active(c, year):
                by.setdefault(c["realm"], []).append(c)
            elif c["calling"] == "heir" and c.get("heir_of") in want and self._active(c, year):     # an heir who will not wait
                by.setdefault(c["heir_of"], []).append(c)
        for realm in pressed:
            r = realm["id"]
            if realm["ruler"] is None or realm["ended"] is not None:
                continue
            ruler = R.ruler_list[realm["ruler"]]
            weak = ruler["traits"]["ability"] < 0.3
            held = self._ruler_char(realm["ruler"])
            for c in by.get(r, ()):
                if c["died"] is not None or c["calling"] == "ruler":
                    continue
                proud = any(t in PLOTTERS for t in c["traits"])
                ambition = c["attrs"]["ambition"]
                if (realm["unrest"] > PLOT_AT or weak) and proud and ambition >= 7:
                    bond = self.bonds.get(f"{min(c['id'], held['id'])}:{max(c['id'], held['id'])}", {"v": 0.0})["v"] if held else 0.0
                    p = COUP_CHAR * (0.5 + max(0.0, realm["unrest"] - PLOT_AT) + (0.5 if weak else 0.0)) * ambition / 10 \
                        * (2.0 if bond <= -0.5 else 1.0) * EVERY / 5
                    if rng.uniform(self.seed, "characters.coup", year, [c["id"]])[0] < p:
                        self._seize(year, realm, c, held)
                        break
                if c["calling"] == "hero" and c["attrs"]["might"] >= 6 and (realm["unrest"] > 0.3 or R._at_war(r)):
                    if self._defect(year, realm, c, held):
                        continue

    def _seize(self, year, realm, c, held) -> None:
        R = self.realms
        rid = R.coup_by(year, realm["id"], c, self.peoples)
        if rid is None:
            return
        grudge = held is not None and self.bonds.get(f"{min(c['id'], held['id'])}:{max(c['id'], held['id'])}",
                                                     {"v": 0.0})["v"] <= -0.4
        motive = "grudge" if grudge else next((m for t, m in (("envious", "envy"), ("treacherous", "treachery"),
                                               ("greedy", "greed"), ("proud", "pride")) if t in c["traits"]), "ambition")
        c["was"], c["calling"], c["ruler"], c["realm"] = c["calling"], "ruler", rid, realm["id"]
        self._reindex()
        c["place"], c["heir_of"] = realm["capital"], None
        coup = next((a["id"] for a in reversed(R.annals.log[-4:]) if a["kind"] == "coup"), None)
        if coup is not None:
            R.annals.log[coup]["figures"]["motive"] = motive          # (told with the coup: sim/reasons.py)
        self._deed(c, year, "coup", f"seized the throne of {realm['name']}", coup)
        if held is not None:
            self._bond(c["id"], held["id"], -0.8, f"overthrew the ruler of {realm['name']}", "enmity", year)

    def _defect(self, year, realm, c, held) -> bool:
        R = self.realms
        town = c["place"]
        if town >= R.owner.size or R.owner[town] != realm["id"] or town == realm["capital"] or self.trade is None:
            return False
        loyal = float(R.loyal[town])
        if loyal >= 0.7:
            return False
        if not any(t in ("treacherous", "restless", "proud", "greedy", "envious") for t in c["traits"]) and c["attrs"]["ambition"] < 7:
            return False
        best, rank = None, 0.0
        for j, _ in self.trade.neighbours(town):
            to = int(R.owner[j])
            if to < 0 or to == realm["id"] or R.realm_list[to]["ended"] is not None:
                continue
            score = 0.3
            if R._warring(realm["id"], to):
                score = 1.0
            standing = self.feud(realm["id"], to)
            if standing >= 0.5:
                score = max(score, 1.5 + standing)
            if score > rank:
                best, rank = to, score
        if best is None:
            return False
        p = DEFECT * (0.5 + 2.0 * (0.7 - loyal)) * EVERY / 5
        if rng.uniform(self.seed, "characters.defect", year, [c["id"]])[0] >= p:
            return False
        aid = R.defect(year, realm["id"], town, best, c)
        if aid is None:
            return False
        c["realm"] = best
        name = R.realm_list[best]["name"]
        self._deed(c, year, "defection", f"took {_town(self.places, town)} over to {name}", aid)
        if held is not None:
            self._bond(c["id"], held["id"], -0.5, f"left {realm['name']} with a town", "enmity", year)
        new = self._ruler_char(R.realm_list[best]["ruler"]) if R.realm_list[best]["ruler"] is not None else None
        if new is not None:
            self._bond(c["id"], new["id"], 0.4, f"came over to {name}", "trust", year)
        return True

    # ── heirs ──
    def _heirs(self, year) -> None:
        """A ruler whose throne passes to an heir names one, if none is living (HEIR_NAME a turn); an heir whose house no
        longer holds the throne is passed over."""
        R, P = self.realms, self.places
        named = {}
        for c in self.people:
            r = c.get("heir_of")
            if r is None or c["died"] is not None:
                continue
            realm = R.realm_list[r]
            ruler = R.ruler_list[realm["ruler"]] if realm["ruler"] is not None else None
            if realm["ended"] is not None or ruler is None or ruler["house"] != c.get("house"):
                c["heir_of"] = None                                     # passed over: the throne went elsewhere
                continue
            named[r] = c["id"]
        for realm in R.realm_list:
            r = realm["id"]
            if realm["ended"] is not None or realm["ruler"] is None or r in named or R.politics.succession(realm) != "heir":
                continue
            ruler = R.ruler_list[realm["ruler"]]
            span = float(self.lifespan[ruler["species"]])
            age = year - ruler["born"]
            if age < HEIR_FROM * span:
                continue
            u = rng.uniform(self.seed, "characters.heir", year, [r * 2, r * 2 + 1])
            if u[0] >= HEIR_NAME:
                continue
            heir_age = age - (HEIR_GAP[0] + (HEIR_GAP[1] - HEIR_GAP[0]) * float(u[1])) * span
            if heir_age < 1:
                continue
            cap = realm["capital"]
            cid = self._make(year, ruler["species"], "heir", int(P.row[cap]), cap, r, born=int(round(year - heir_age)),
                             home=_town(P, cap))
            c = self.people[cid]
            c["heir_of"], c["house"] = r, ruler["house"]
            aid = R.annals.add(year, "heir_named", realms=[r], rulers=[ruler["id"]],
                               figures={"who": c["name"], "age": int(round(heir_age)), "house": ruler["house"],
                                        "traits": list(c["traits"])})
            self._deed(c, year, "heir", f"was named heir to {realm['name']}", aid)

    def named_heir(self, r: int, year: int) -> dict | None:
        """The living heir named to realm r's throne, if any (realms.py crowns them)."""
        for c in self.people:
            if c.get("heir_of") == r and c["died"] is None and c["born"] <= year:
                return c
        return None

    def crowned(self, c: dict, rid: int, r: int, year: int) -> None:
        """The named heir takes the throne: the character is now the ruler."""
        R = self.realms
        c["was"], c["calling"], c["ruler"], c["realm"], c["heir_of"] = "heir", "ruler", int(rid), int(r), None
        self._reindex()
        c["place"] = R.realm_list[r]["capital"]
        self._deed(c, year, "reign", f"took the throne of {R.realm_list[r]['name']}")

    def _cool(self) -> None:
        dead = []
        for key, rec in self.bonds.items():
            a, b = (int(x) for x in key.split(":"))
            ca, cb = self.people[a], self.people[b]
            decay = BOND_DECAY * min(self._decay_scale(ca), self._decay_scale(cb))
            rec["v"] = round(rec["v"] * (1 - decay), 3)
            if abs(rec["v"]) < 0.04:
                dead.append(key)
        for key in dead:
            del self.bonds[key]
        for key in list(self.grudge):
            v = self.grudge[key] * (1 - GRUDGE_DECAY)
            if v < 0.03:
                del self.grudge[key]
            else:
                self.grudge[key] = round(v, 3)

    @staticmethod
    def _decay_scale(c) -> float:
        x = 1.0
        for t in c["traits"]:
            x *= TRAIT_BOND["decay"].get(t, 1.0)
        return x

    # ── what the rest of the history asks ──
    def power(self, realm: int) -> float:
        """Share added to a realm's might by its heroes and mages."""
        return self.hero_power.get(realm, 0.0)

    def feud(self, realm_a: int, realm_b: int) -> float:
        """The standing between two realms: their rulers' bond (if both are characters) less the houses' grudge (below FEUD they
        are nemeses; above 0.8 allies)."""
        R = self.realms
        grudge = self.grudge.get(f"{min(realm_a, realm_b)}:{max(realm_a, realm_b)}", 0.0)
        ra, rb = R.realm_list[realm_a]["ruler"], R.realm_list[realm_b]["ruler"]
        if ra is None or rb is None:
            return -grudge
        one, other = self._ruler_char(ra), self._ruler_char(rb)
        if one is None or other is None:
            return -grudge
        a, b = one["id"], other["id"]
        return float(self.bonds.get(f"{min(a, b)}:{max(a, b)}", {"v": 0.0})["v"]) - grudge

    def protect(self, conditions) -> None:
        """Healers spare their towns some of a bad year's deaths."""
        if not self.healers:
            return
        for place, share in self.healers.items():
            if place < len(self.places.row):
                row = int(self.places.row[place])
                conditions.death[row] = conditions.death[row] * (1 - share)

    # ── cards ──
    def rarity(self, c: dict) -> str:
        for floor, name in RARITY:
            if c["score"] >= floor:
                return name
        return "common"

    def has_card(self, c: dict) -> bool:
        return c["score"] >= CARD_MIN

    def count(self) -> int:
        return sum(1 for c in self.people if self.has_card(c))

    def bonds_of(self, cid: int) -> list[dict]:
        out = []
        for key, rec in self.bonds.items():
            a, b = (int(x) for x in key.split(":"))
            if cid in (a, b):
                other = b if a == cid else a
                label = next((name for edge, name in LABELS if (rec["v"] >= edge if edge > 0 else rec["v"] <= edge)), None)
                if rec.get("kin") is not None:
                    label = "kin"
                if label:
                    out.append({"with": other, "name": self.people[other]["name"], "kind": label, "standing": rec["v"],
                                "because": list(rec["why"])})
        return sorted(out, key=lambda x: -abs(x["standing"]))

    def epithet(self, c: dict) -> str | None:
        if not c["deeds"]:
            return None
        best = max(c["deeds"], key=lambda d: d["weight"])
        return {"battle won": "the Victorious", "town taken": "the Conqueror", "realm founded": "the Founder",
                "rising": "the Rebel", "discovery": "the Finder", "faith": "the Voice", "sacked": "the Merciless",
                "razed": "the Destroyer", "crushed": "the Hammer", "joined": "the Gatherer", "law": "the Lawgiver",
                "reign": "the Steadfast", "coup": "the Usurper", "defection": "the Turncoat"}.get(best["kind"])

    def card(self, cid: int) -> dict:
        c = self.people[cid]
        return {"id": cid, "name": c["name"], "meaning": c["meaning"], "epithet": self.epithet(c),
                "species": self.species[c["species"]]["name"], "calling": c["calling"], "home": c["home"],
                "born": c["born"], "died": c["died"], "attributes": dict(c["attrs"]), "traits": list(c["traits"]),
                "deeds": sorted(c["deeds"], key=lambda d: -d["weight"])[:4], "bonds": self.bonds_of(cid),
                "rarity": self.rarity(c), "score": c["score"], "realm": c["realm"], "ruler": c["ruler"],
                "was": c.get("was"), "skill": {k: round(float(v), 2) for k, v in sorted(c.get("skill", {}).items())},
                "heir_of": c.get("heir_of")}

    def cards(self, calling=None, rarity=None, species=None, most: int = 200) -> list[dict]:
        out = []
        for c in self.people:
            if not self.has_card(c):
                continue
            if calling and c["calling"] != calling:
                continue
            if species is not None and self.species[c["species"]]["id"] != species:
                continue
            r = self.card(c["id"])
            if rarity and r["rarity"] != rarity:
                continue
            out.append(r)
        out.sort(key=lambda x: -x["score"])
        return out[:most]

    def summary(self) -> dict:
        have = [c for c in self.people if self.has_card(c)]
        rar, call = {}, {}
        for c in have:
            rar[self.rarity(c)] = rar.get(self.rarity(c), 0) + 1
            call[c["calling"]] = call.get(c["calling"], 0) + 1
        return {"characters": len(self.people), "cards": len(have), "rarity": rar, "callings": call,
                "bonds": len(self.bonds)}

    # ── saving ──
    def state(self) -> dict:
        return {"people": copy.deepcopy(self.people), "bonds": copy.deepcopy(self.bonds), "grudge": dict(self.grudge), "cursor": self.cursor,
                "marry_cursor": self.marry_cursor,
                "hero_power": dict(self.hero_power), "patron": dict(self.patron), "healers": dict(self.healers),
                "year": self.year}

    def load(self, state: dict) -> None:
        self._reset()
        self.people = copy.deepcopy(state["people"])
        self.bonds = copy.deepcopy(state["bonds"])
        self.grudge = dict(state.get("grudge", {}))
        self.cursor = int(state["cursor"])
        self.marry_cursor = int(state.get("marry_cursor", self.cursor))
        self.hero_power = dict(state["hero_power"])
        self.patron = dict(state["patron"])
        self.healers = dict(state["healers"])
        self.year = int(state["year"])


def _heir_text(a, t):
    rs, us, f = a.get("realms") or [], a.get("rulers") or [], a.get("figures") or {}
    if not rs:
        return None
    realm = t.realm(rs[0])
    who = t.ruler(us[0]) if us else f"the {t.title_of(rs[0])}"
    age = f", aged {f['age']}," if f.get("age") is not None else ""
    traits = f.get("traits") or []
    known = f" (thought {' and '.join(traits[:2])})" if traits else ""
    return f"{who[0].upper() + who[1:]} of {realm} named {f.get('who', 'an heir')}{age} heir to the throne{known}."


DESCRIBE = {"heir_named": _heir_text}
