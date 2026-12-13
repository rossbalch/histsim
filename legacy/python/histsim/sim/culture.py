"""Culture: how each people dresses, the emblems of realms and the signs of faiths, kept beside the history.

Dress. A people here is the speakers of one language; each has a tradition of dress, a set of choices from the tables
in culture_tables.py: cloth, cut, pattern, three colours from dyes, headgear and who wears it, hair customs, beards,
ornament and what it is made of, fastening, face paint and who wears it, and the finer dress of notables.
- The first peoples choose what suits their land and means, leaning as their family's tastes lean.
- A language born of another takes its parent's dress, and each choice may be made anew (FOUND_SHIFT): peoples who
  part grow apart.
- Every EVERY years each living people may take choices from the peoples it deals with (BORROW): along trade routes,
  from its rulers, from neighbours over a shared border; more readily from the rich and the ruling, and only what
  suits it. A choice that no longer suits it (gone to the cold, lost its herds or its dyes) gives way (ADAPT, POOR),
  and now and then one changes with fashion (DRIFT).
- What suits a people (its Setting) is read from where its speakers live and how: warmth, rain, coasts, mountains,
  forests, gathering, tilling or herding, farming techniques, trade through its towns, towns themselves, and the
  deposits within reach of its land (metals for ornament, iron for black dye and razors). Dyes come from what grows
  and lives there, or by trade; the rare ones (sea purple, insect crimson, saffron) only for the rich, or for fine dress.

Symbols. A realm's emblem is made when the annals record its founding, from what they and the realm's record hold:
the meaning of its name, its founder's name, the land at its seat, the faith of a zealous founder, the colours of
its people's fine cloth; a realm born of civil war keeps its parent's arms with the colours reversed, the heir of a
fallen realm keeps its charge with a label, a rising sets a broken chain. The emblem changes when the annals record a
usurper's new house on the throne (the emblem stays; its colour changes), a change of faith, a conquest, or (in its record of titles) its becoming an empire. A faith's
sign is made from what it worships; a faith that splits keeps its parent's sign within another ring. Every version
keeps the facts it came from, so that it can tell why it looks as it does (story).

Read only: nothing in the history reads this part, and its chance (rng systems "culture.*") is drawn by no other.
"""

from __future__ import annotations

import copy

import numpy as np

from . import culture_tables as C
from . import rng
from .realms import EVERY as REALM_TURN

EVERY = 25                   # years between changes of dress
DRIFT = 0.012                # chance a step that one choice of a living people changes with fashion
ADAPT = 0.4                  # chance a step that a choice that suits a people badly gives way
POOR = 0.15                  # fit below which a choice suits badly
FOUND_SHIFT = 0.25           # chance each choice is made anew when a language parts from its parent
BORROW = 0.015               # chance a step of taking a choice from a people dealt with, at full contact, equal
                             # standing and full fit
MOST_BORROWED = 1            # choices a people takes from others in one step, at most
TRADE_W, RULE_W, NEAR_W = 1.0, 0.8, 0.6   # weight of trade, rule and a shared border in contact
RULE_TOWN = 0.2              # contact from rulers to the people of each town they hold
NEAR_SHARE = 0.15            # share of a people's border edges facing another that counts as full contact
TRADE_GOODS = 0.25           # trade contact from which a people's dyes and metals reach another
TASTE = 1.5                  # how far a family's lasting tastes weigh its choices
AT_HAND = 0.4                # deposit strength that counts as a source
REACH_RINGS = 2              # deposits count this many neighbours away
METAL_SHARE = 0.15           # share of a people living within reach of a deposit that makes it fully at hand
RICH = 0.6                   # wealth from which everyday cloth takes rare dyes
WEALTH_FLOW = 1.5            # summed route flow per town (people-weighted) counting as fully rich
ZEAL_SIGN = 0.6              # a ruler this zealous sets the faith's sign on the realm's arms
NAME_DIVISION = 0.5          # chance a new realm's field is parted for the noun of its name (valley, shore, ...)
LAND_DIVISION = 0.25         # chance a new realm's field is parted for the land at its seat (coast, mountains)
SIGN_KEEP = 0.4              # chance a new faith's sign keeps the usual field for what it worships
SIGN_THREE = 0.3             # chance a new faith's sign shows its charge three times

SLOTS = ("material", "cut", "pattern", "colour", "second", "accent", "head", "head_who", "hair_f", "hair_m", "beard",
         "ornament", "metal", "fastening", "paint", "paint_who", "fine_cut", "fine_head", "fine_pattern",
         "fine_colour", "fine_second", "fine_metal")
OPTIONS = {"material": tuple(C.MATERIALS), "cut": C.CUT_NAMES, "pattern": C.PATTERN_NAMES, "colour": C.DYE_NAMES,
           "second": C.DYE_NAMES, "accent": C.DYE_NAMES, "head": tuple(C.HEADGEAR), "head_who": C.WHO,
           "hair_f": C.HAIR_NAMES, "hair_m": C.HAIR_NAMES, "beard": tuple(C.BEARDS), "ornament": tuple(C.ORNAMENTS),
           "metal": C.METAL_NAMES, "fastening": tuple(C.FASTENINGS), "paint": tuple(C.PAINT),
           "paint_who": C.PAINT_WHO, "fine_cut": tuple(C.FINE_CUTS), "fine_head": tuple(C.FINE_HEADGEAR),
           "fine_pattern": C.PATTERN_NAMES, "fine_colour": C.DYE_NAMES, "fine_second": C.DYE_NAMES,
           "fine_metal": C.METAL_NAMES}
ROW_FEATURES = ("cold", "cool", "mild", "hot", "dry", "wet", "coast", "high", "forest")
METALS = ("iron", "copper", "tin", "gold", "silver")
METAL_RANK = {"gold": 1.0, "silver": 0.9, "bronze": 0.75, "copper": 0.6, "iron": 0.45, "bone": 0.3}
COLOURS = ("colour", "second", "accent", "fine_colour", "fine_second")
CLASH = {"colour": ("second", "accent"), "second": ("colour", "accent"), "accent": ("colour", "second"),
         "fine_colour": ("fine_second",), "fine_second": ("fine_colour",)}
BESIDE = {"second": "colour", "accent": "colour", "fine_second": "fine_colour"}
PARTED = ("per pale", "per fess", "per bend", "chevron")
LIGHT_FROM = 0.58            # luminance from which a colour counts as light (for contrast)
RED, PALE = ("root red", "insect crimson"), ("white", "silver")   # a sun never red on white (a real national sign)


def _clip(x):
    return np.clip(x, 0.0, 1.0)


def luminance(colour: str) -> float:
    r, g, b = (int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.299 * r + 0.587 * g + 0.114 * b


class Setting:
    """What a people's land and means offer, each 0 to 1 (see the module notes)."""

    def __init__(self, **values):
        self.__dict__.update(values)


class Culture:
    def __init__(self, world, scenario, seed: int, tongues, realms, places):
        self.seed = int(seed)
        self.tongues, self.realms, self.places = tongues, realms, places
        self.kingdoms = bool(scenario.kingdoms["enabled"])
        self.reland(world)
        self.wear: list[dict] = []           # per language: its dress now (or as last worn)
        self.born: list[list] = []           # per language: [year, parent language or -1]
        self.changes: list[list] = []        # per language: [year, slot, old, new, how, source], oldest first
        self.land: list[str] = []            # per language: the climate it last lived in (words)
        self.arms: dict[int, list] = {}      # realm -> versions [{"year", "arms", "facts"}]
        self.signs: dict[int, dict] = {}     # faith -> {"year", "sign", "facts"}
        self.empires: set = set()            # realms whose arms took the border of an empire
        self.read = 0                        # annals read

    # ── the land ──
    def reland(self, world) -> None:
        """The land as it is now (a sundering changes coasts): what each row offers, and the deposits in reach."""
        self.world = world
        t, r = world.temp_year, world.rain_year
        f = {"cold": _clip((5 - t) / 10), "cool": _clip(1 - np.abs(t - 6) / 8), "mild": _clip(1 - np.abs(t - 15) / 7),
             "hot": _clip((t - 19) / 7), "dry": _clip((700 - r) / 500), "wet": _clip((r - 900) / 1100),
             "coast": world.coast.astype(float), "high": (world.elevation_m > 1500).astype(float),
             "forest": _clip((r - 450) / 800) * _clip((t + 3) / 10) * ~world.ice}
        self.rows = np.stack([f[k] for k in ROW_FEATURES]).astype(np.float32)
        self.pasture = np.clip(world.pasture, 0, 1)
        bundle = world.bundle
        legend = [x.lower() for x in bundle.manifest["legends"].get("resource", [])] if "resource" in bundle else []
        land = ~world.edge_sea
        src, dst = world.edge_src[land], world.edge_dst[land]          # (sorted by source)
        starts = np.flatnonzero(np.diff(src, prepend=-1))
        reach = np.zeros((len(METALS), world.size), bool)
        for k, metal in enumerate(METALS):
            if metal not in legend:
                continue
            near = np.asarray(bundle["resource"][legend.index(metal)])[world.cells] >= AT_HAND
            for _ in range(REACH_RINGS):
                if starts.size:
                    near = near.copy()
                    near[src[starts]] |= np.add.reduceat(near[dst].astype(np.int32), starts) > 0
            reach[k] = near & ~world.drowned
        self.reach = reach

    # ── each year ──
    def found(self, year: int, comm) -> None:
        """The first peoples' dress (after the tongues are founded)."""
        self._register(year, comm, None)

    def step(self, year: int, peoples, comm, trade=None) -> None:
        settings = None
        if year % EVERY == 0:
            settings, standing = self._settings(peoples, comm)
        self._register(year, comm, peoples, settings)
        if settings is not None:
            self._change(year, peoples, comm, trade, settings, standing)
        if self.kingdoms:
            self._symbols(year)

    def _register(self, year, comm, peoples, settings=None) -> None:
        """Every language born since last asked takes its parent's dress, partly made anew; one with none, its own."""
        tongues = self.tongues
        n = len(tongues.l_name)
        if n <= len(self.wear):
            return
        if settings is None and peoples is not None:
            settings, _ = self._settings(peoples, comm)
        for lid in range(len(self.wear), n):
            parent = tongues.l_parent[lid]
            s = (settings or {}).get(lid)
            if s is None and peoples is None:
                s = self._first_setting(lid, comm)
            if s is None:
                s = self._fallback()
            family = tongues.family(lid)
            self.changes.append([])
            self.born.append([int(year), int(parent)])
            self.land.append(C.climate_word(s))
            if 0 <= parent < len(self.wear):
                wear = dict(self.wear[parent])
                u = rng.uniform(self.seed, "culture.part", year, lid * 64 + np.arange(len(SLOTS)))
                v = rng.uniform(self.seed, "culture.part_pick", year, lid * 64 + np.arange(len(SLOTS)))
                for k, slot in enumerate(SLOTS):
                    if u[k] < FOUND_SHIFT:
                        new = self._pick(slot, s, wear, float(v[k]), family)
                        if new != wear[slot]:
                            self.changes[lid].append([int(year), slot, wear[slot], new, "parted", int(parent)])
                            wear[slot] = new
            else:
                wear = {}
                v = rng.uniform(self.seed, "culture.found", year, lid * 64 + np.arange(len(SLOTS)))
                for k, slot in enumerate(SLOTS):
                    wear[slot] = self._pick(slot, s, wear, float(v[k]), family)
            self.wear.append(wear)

    def _fallback(self) -> Setting:
        """A mild, middling setting (for a language with no speakers to read)."""
        s = Setting(**{k: 0.0 for k in ROW_FEATURES}, farm=0.3, herd=0.1, till=0.2, forage=0.7, tech=0.0,
                    wealth=0.0, towns=0.0, craft=0.3, rules=0.0, metals={m: 0.0 for m in METALS})
        s.mild = 1.0
        self._derive(s)
        return s

    def _first_setting(self, lid, comm):
        """The setting of a founding people, before any step (their land; they all gather at first)."""
        lang = self.tongues.language_of()
        for sp in range(comm.shape[0]):
            have = comm[sp] >= 0
            rows = np.flatnonzero(have)[lang[comm[sp, have]] == lid]
            if rows.size:
                s = Setting(**{k: float(self.rows[i, rows].mean()) for i, k in enumerate(ROW_FEATURES)},
                            farm=0.0, herd=0.0, till=0.0, forage=1.0, tech=0.0, wealth=0.0, towns=0.0,
                            rules=0.0, metals={m: float(np.clip(self.reach[k, rows].mean() / METAL_SHARE, 0, 1))
                                               for k, m in enumerate(METALS)})
                s.craft = 0.15
                self._derive(s)
                return s
        return None

    # ── what each people has ──
    def _settings(self, peoples, comm) -> tuple[dict, dict]:
        """{language: Setting} for every language with speakers now, and {language: standing} (the rich and the
        ruling are looked up to)."""
        lang = self.tongues.language_of()
        n = len(self.tongues.l_name)
        K = len(ROW_FEATURES)
        pop = peoples.pop
        have = (comm >= 0) & (pop > 0)
        sp, row = np.nonzero(have)
        lid = lang[comm[sp, row]]
        ok = lid >= 0
        sp, row, lid = sp[ok], row[ok], lid[ok]
        w = pop[sp, row]
        farm = np.asarray(peoples.farming[sp, row], np.float64)
        pas = self.pasture[row]
        tech = np.unpackbits(np.asarray(peoples.tech[sp, row], np.uint8)[:, None], axis=1).sum(1) / 4.0
        cols = np.vstack([self.rows[:, row], farm, farm * pas, farm * (1 - pas), 1 - farm, tech,
                          self.reach[:, row]]) * w
        order = np.argsort(lid, kind="stable")
        starts = np.flatnonzero(np.diff(lid[order], prepend=-1))
        sums = np.zeros((cols.shape[0], n))
        W = np.zeros(n)
        if order.size:
            keys = lid[order][starts]
            sums[:, keys] = np.add.reduceat(cols[:, order], starts, axis=1)
            W[keys] = np.add.reduceat(w[order], starts)
        mean = np.divide(sums, W, out=np.zeros_like(sums), where=W > 0)
        # towns: wealth from the flow of trade through them, and how many live in them
        places = self.places
        town_w, flow, size = np.zeros(n), np.zeros(n), np.zeros(n)
        ids = places.living_ids()
        if ids.size:
            rows = places.rows_of(ids)
            sp = np.asarray(places.species, np.int64)[ids]
            c = comm[sp, rows]
            lid = np.where(c >= 0, lang[np.maximum(c, 0)], -1)
            ok = lid >= 0
            weight = places.size[ids][ok]
            town_w = np.bincount(lid[ok], weights=weight, minlength=n)
            flow = np.bincount(lid[ok], weights=weight * places.trade[ids][ok], minlength=n)
            size = town_w
        wealth = np.clip(np.divide(flow, town_w, out=np.zeros(n), where=town_w > 0) / WEALTH_FLOW, 0, 1)
        towns = np.clip(np.divide(size, W, out=np.zeros(n), where=W > 0) * 3, 0, 1)
        rules = np.zeros(n)
        for realm in self.realms.realm_list if self.kingdoms else ():
            if realm["ended"] is None:
                r = self._ruling(realm, comm, lang)
                if r >= 0:
                    rules[r] = 1.0
        out, standing = {}, {}
        for lid in np.flatnonzero(W > 0).tolist():
            m = mean[:, lid]
            s = Setting(**{k: float(m[i]) for i, k in enumerate(ROW_FEATURES)},
                        farm=float(m[K]), herd=float(m[K + 1]), till=float(m[K + 2]), forage=float(m[K + 3]),
                        tech=float(m[K + 4]), wealth=float(wealth[lid]), towns=float(towns[lid]),
                        rules=float(rules[lid]),
                        metals={x: float(np.clip(m[K + 5 + k] / METAL_SHARE, 0, 1)) for k, x in enumerate(METALS)})
            s.craft = float(np.clip(0.15 + 0.35 * s.farm + 0.25 * s.tech + 0.25 * s.wealth + 0.2 * s.towns, 0, 1))
            self._derive(s)
            out[lid] = s
            standing[lid] = 1.0 + 2.0 * s.wealth + 2.0 * s.rules + s.towns
        return out, standing

    @staticmethod
    def _derive(s: Setting, traded=None) -> None:
        """Dyes and metals a people can have, at hand or (traded: {name: share}) by trade."""
        s.iron = s.metals["iron"]
        local = {name: float(np.clip(C.DYE_GROWS[name](s), 0, 1)) for name in C.DYE_NAMES if name != "leaf green"}
        local["leaf green"] = min(max(local["leaf blue"], local["deep blue"]), local["weed yellow"]) * (0.4 + 0.6 * s.craft)
        s.local_dyes = local
        traded = traded or {}
        s.dyes = {k: max(v, 0.6 * traded.get(k, 0.0)) for k, v in local.items()}
        metals = dict(s.metals)
        for k in METALS:
            metals[k] = max(metals[k], 0.6 * traded.get(k, 0.0))
        metals["bronze"] = min(metals["copper"], metals["tin"])
        metals["bone"] = 1.0
        s.have = metals
        s.metal = max(metals["copper"], metals["gold"], metals["silver"])
        s.blade = max(metals["iron"], metals["bronze"])

    def _ruling(self, realm, comm, lang) -> int:
        """The language spoken at a realm's seat by its ruling species (-1: none)."""
        row = int(self.places.row[realm["capital"]])
        c = int(comm[realm["species"], row])
        return int(lang[c]) if c >= 0 else -1

    # ── choosing ──
    def _fit(self, slot: str, option: str, s: Setting, wear: dict, apart: bool = True) -> float:
        """How well a choice suits a people (0 to 1, about). With `apart`, a colour also counts how it stands
        beside the dress's other colours (the same colour twice does not suit)."""
        if slot == "material":
            return C.MATERIALS[option][0](s)
        if slot == "cut":
            fit = C.CUTS[option][0](s)
            return fit * (0.3 if option in C.FUR_CUTS and wear.get("material") not in ("fur", "hide") else 1.0)
        if slot in ("pattern", "fine_pattern"):
            woven = 1.0 if C.MATERIALS.get(wear.get("material"), (0, False))[1] else 0.2
            if slot == "fine_pattern":
                woven = max(woven, s.wealth, s.craft * 0.8)
            return C.PATTERNS[option][0](s, woven)
        if slot in COLOURS:
            fine = slot.startswith("fine")
            have = s.dyes[option]
            if C.DYES[option][1]:
                have *= (0.3 + s.wealth) if fine else (1.0 if s.wealth >= RICH else 0.05)
                have *= 1.6 if fine else 1.0
            if apart:
                if any(wear.get(other) == option for other in CLASH[slot]):
                    return 0.02 * have
                beside = BESIDE.get(slot)
                if beside in wear:              # a second colour stands apart from the first
                    gap = abs(luminance(C.DYES[option][0]) - luminance(C.DYES[wear[beside]][0]))
                    have *= 0.35 + gap * 2
            return have
        if slot == "head":
            return C.HEADGEAR[option][0](s)
        if slot == "head_who":
            return C.WHO_WEIGHTS[C.WHO.index(option)]
        if slot in ("hair_f", "hair_m"):
            sex = "f" if slot == "hair_f" else "m"
            return (0.5 + C.HAIR[option] * s.hot) * (1.0 if C.HAIR_SEX[option] in ("b", sex) else 0.15)
        if slot == "beard":
            return C.BEARDS[option][0](s)
        if slot == "ornament":
            return C.ORNAMENTS[option][0](s)
        if slot in ("metal", "fine_metal"):
            have = s.have[option]
            rank = METAL_RANK[option]
            return have * (rank ** 2 * (0.4 + s.wealth) if slot == "fine_metal" else (1.2 - rank))
        if slot == "fastening":
            return 0.6 if wear.get("cut") in C.FASTENINGS[option][1] else 0.03
        if slot == "paint":
            return C.PAINT[option][0](s)
        if slot == "paint_who":
            return C.PAINT_WHO_WEIGHTS[C.PAINT_WHO.index(option)]
        if slot == "fine_cut":
            return C.FINE_CUTS[option][0](s)
        if slot == "fine_head":
            return C.FINE_HEADGEAR[option][0](s)
        raise KeyError(slot)

    def _poor(self, slot: str, option: str, s: Setting, wear: dict) -> bool:
        """Whether a choice no longer suits a people: a dye or metal it can no longer have, or a choice its land
        and means fit badly."""
        if slot in ("metal", "fine_metal"):
            return s.have[option] < POOR
        return self._fit(slot, option, s, wear, apart=False) < POOR

    @staticmethod
    def _cause(slot: str, option: str, s: Setting, land: str) -> tuple:
        """Why a choice suits a people badly: another choice of their dress it does not go with ("dress", that
        choice's slot: a fastening its cut, woven patterns or a fur coat its cloth, a way of hair the other sex), or
        their land and means ("land", the land's word)."""
        if slot == "fastening":
            return "dress", "cut"
        if (slot in ("pattern", "fine_pattern") and C.PATTERNS[option][0](s, 1.0) >= POOR)                 or (slot == "cut" and option in C.FUR_CUTS and C.CUTS[option][0](s) >= POOR):
            return "dress", "material"
        if slot in ("hair_f", "hair_m") and C.HAIR_SEX[option] not in ("b", slot[-1]):
            return "dress", slot
        return "land", land

    def _taste(self, family: int, slot: str) -> np.ndarray:
        """A family's lasting leanings among the options of a choice (keyed: the same for its whole history)."""
        k = SLOTS.index(slot)
        return rng.uniform(self.seed, "culture.taste", 0, family * 4096 + k * 64 + np.arange(len(OPTIONS[slot])))

    def _pick(self, slot: str, s: Setting, wear: dict, u: float, family: int) -> str:
        options = OPTIONS[slot]
        fit = np.array([max(self._fit(slot, o, s, wear), 0.0) for o in options])
        weight = fit ** 2 * (1.0 + TASTE * self._taste(family, slot) ** 2)
        if weight.sum() <= 0:
            return wear.get(slot, options[0])
        return options[min(int(np.searchsorted(np.cumsum(weight), u * weight.sum(), "right")), len(options) - 1)]

    # ── a step of change ──
    def _change(self, year, peoples, comm, trade, settings, standing) -> None:
        tongues = self.tongues
        living = [lid for lid in sorted(settings) if lid < len(self.wear) and tongues.l_died[lid] < 0]
        contact, goods = self._contacts(comm, peoples.pop, trade, settings)
        for lid in living:                                       # trade brings dyes and metals
            if lid in goods:
                self._derive(settings[lid], goods[lid])
            self.land[lid] = C.climate_word(settings[lid])
        before = {lid: dict(self.wear[lid]) for lid in living}  # (what others wear as the step begins)
        n = len(SLOTS)
        for lid in living:
            s, wear, family = settings[lid], self.wear[lid], tongues.family(lid)
            changed = set()
            donors = sorted(contact.get(lid, {}).items(), key=lambda x: (-x[1][0], x[0]))
            if donors:
                keys = np.array([(lid * 100003 + d) * 32 + k for d, _ in donors for k in range(n)], np.uint64)
                u = rng.uniform(self.seed, "culture.borrow", year, keys).reshape(len(donors), n)
                for i, (d, (w, how)) in enumerate(donors):
                    theirs = before.get(d) or self.wear[d]
                    chance = BORROW * w * 2 * standing.get(d, 1.0) / (standing.get(d, 1.0) + standing.get(lid, 1.0))
                    for k in np.flatnonzero(u[i] < chance).tolist():
                        slot = SLOTS[k]
                        if len(changed) >= MOST_BORROWED or slot in changed or theirs[slot] == wear[slot] \
                                or (slot in CLASH and any(wear[x] == theirs[slot] for x in CLASH[slot])):
                            continue
                        fit = self._fit(slot, theirs[slot], s, wear)
                        if fit >= POOR and u[i, k] < chance * min(fit, 1.0):
                            self.changes[lid].append([int(year), slot, wear[slot], theirs[slot], how, int(d)])
                            wear[slot] = theirs[slot]
                            changed.add(slot)
            u = rng.uniform(self.seed, "culture.drift", year, lid * 64 + np.arange(n))
            v = rng.uniform(self.seed, "culture.pick", year, lid * 64 + np.arange(n))
            for k in np.flatnonzero(u < max(ADAPT, DRIFT)).tolist():
                slot = SLOTS[k]
                if slot in changed:
                    continue
                poor = self._poor(slot, wear[slot], s, wear)
                if u[k] < (ADAPT if poor else DRIFT):
                    new = self._pick(slot, s, wear, float(v[k]), family)
                    if new != wear[slot]:
                        how, source = self._cause(slot, wear[slot], s, self.land[lid]) if poor else ("fashion", -1)
                        self.changes[lid].append([int(year), slot, wear[slot], new, how, source])
                        wear[slot] = new

    def _contacts(self, comm, pop, trade, settings) -> tuple[dict, dict]:
        """{receiver: {giver: (strength, how)}} between peoples, by trade, rule and shared borders; and {receiver:
        {dye or metal: share}} of the goods trade brings it."""
        lang = self.tongues.language_of()
        pairs: dict[tuple, list] = {}

        def add(a, b, value, kind):
            if a == b or a < 0 or b < 0 or a not in settings or b not in settings:
                return
            entry = pairs.setdefault((a, b), [0.0, 0.0, 0.0])
            entry[kind] = min(1.0, entry[kind] + value)

        if trade is not None:
            for a, b, w in trade.contacts(comm):
                add(int(lang[a]), int(lang[b]), float(w), 0)
        if self.kingdoms:                                       # rulers to the people of the towns they hold
            owner, places = self.realms.owner, self.places
            seats = {}
            for i in np.flatnonzero(owner >= 0).tolist():
                r = int(owner[i])
                if r not in seats:
                    seats[r] = self._ruling(self.realms.realm_list[r], comm, lang)
                c = int(comm[int(places.species[i]), int(places.row[i])])
                if c >= 0:
                    add(seats[r], int(lang[c]), RULE_TOWN, 1)
        # neighbours: the share of a people's border (the speech of each row's most numerous species) facing another
        w = self.world
        land = ~w.edge_sea
        top = np.argmax(pop, axis=0)
        rows = np.arange(w.size)
        c = comm[top, rows]
        row_lang = np.where((c >= 0) & (pop[top, rows] > 0), lang[np.maximum(c, 0)], -1).astype(np.int64)
        a, b = row_lang[w.edge_src[land]], row_lang[w.edge_dst[land]]
        ok = (a >= 0) & (b >= 0)
        m = ok & (a != b)
        if m.any():
            n = int(row_lang.max()) + 1
            total = np.bincount(b[ok], minlength=n)
            keys, counts = np.unique(a[m] * n + b[m], return_counts=True)
            for key, count in zip(keys.tolist(), counts.tolist()):
                x, y = divmod(key, n)
                add(x, y, count / max(total[y] * NEAR_SHARE, 1.0), 2)
        contact, goods = {}, {}
        for (a, b), (t, r, n) in sorted(pairs.items()):
            strength = min(1.0, TRADE_W * t + RULE_W * r + NEAR_W * n)
            how = ("trade", "rule", "neighbours")[int(np.argmax([TRADE_W * t, RULE_W * r, NEAR_W * n]))]
            contact.setdefault(b, {})[a] = (strength, how)
            if t >= TRADE_GOODS:
                give = settings[a]
                got = goods.setdefault(b, {})
                share = min(1.0, t / (2 * TRADE_GOODS))
                for k, v in list(give.local_dyes.items()) + [(m, give.metals[m]) for m in METALS]:
                    got[k] = max(got.get(k, 0.0), v * share)
        return contact, goods

    # ── symbols ──
    def _symbols(self, year: int) -> None:
        """Read the annals written since last time; make and change emblems and signs as they record."""
        log = self.realms.annals.log
        while self.read < len(log):
            a = log[self.read]
            self.read += 1
            kind = a["kind"]
            if kind == "realm_founded":
                self._found_arms(a)
            elif kind == "crowned" and a["figures"].get("how") == "usurper":
                self._new_house(a)
            elif kind == "converted":
                self._converted(a)
            elif kind == "realm_fell" and a["figures"].get("how") == "conquered":
                self._conquered(a)
            elif kind in ("faith_founded", "faith_split"):
                self._found_sign(a)
        if year % REALM_TURN:                                   # (titles change only on the realms' turns)
            return
        for realm in self.realms.realm_list:
            r = realm["id"]
            if r in self.empires or r not in self.arms or (realm["ended"] is not None and realm["ended"] < year):
                continue
            for when, title in realm.get("titles") or []:
                if title == "empire" and when <= year:
                    self.empires.add(r)
                    arms = copy.deepcopy(self.arms[r][-1]["arms"])
                    arms["border"] = "gold"
                    self._version(r, when, arms, [["empire"]])
                    break

    def _version(self, r, year, arms, facts) -> None:
        if arms.get("field2") == arms["field"]:                # (a parted field keeps two colours)
            arms["field2"] = self._beside(arms["field"], arms["charge"]["tint"], [])
        charge = arms["charge"]
        if charge["kind"] == "sun" and charge["tint"] in RED and arms["field"] in PALE:
            charge["tint"] = "deep blue"
        self.arms.setdefault(r, []).append({"year": int(year), "arms": arms, "facts": facts})

    def _palette(self, lid: int) -> list[str]:
        """Tinctures of a people's finest cloth and of its everyday cloth, finest first, each once."""
        if not 0 <= lid < len(self.wear):
            return ["root red", "deep blue", "weed yellow"]
        wear = self.wear[lid]
        out = []
        for slot in ("fine_colour", "fine_second", "colour", "second", "accent"):
            tint = "white" if wear[slot] == "undyed" else wear[slot]
            if tint not in out:
                out.append(tint)
        return out

    @staticmethod
    def _light(tint: str) -> bool:
        return luminance(C.TINCTURES[tint]) >= LIGHT_FROM

    def _contrast(self, field: str, palette: list[str], u: float) -> str:
        """A colour for a charge that stands out on the field: from the palette if one does, else gold or silver
        on a dark field, black or deep blue on a light one."""
        want = not self._light(field)
        fits = [t for t in palette if self._light(t) == want and t != field][:2]
        fits.append(("gold", "silver")[int(u * 2) % 2] if want else ("gall black", "deep blue")[int(u * 2) % 2])
        return fits[min(int(u * len(fits)), len(fits) - 1)]

    def _beside(self, field: str, tint: str, palette: list[str]) -> str:
        """A second colour for a parted field: as light or dark as the first, so the charge stands out on both."""
        same = [t for t in palette + ["gold", "silver", "gall black", "deep blue", "root red"]
                if t not in (field, tint) and self._light(t) == self._light(field)]
        return same[0] if same else ("silver" if self._light(field) else "gall black")

    def _found_arms(self, a) -> None:
        R = self.realms
        r = a["realms"][0]
        realm = R.realm_list[r]
        year = a["year"]
        how = a["figures"].get("how", "rose")
        parent = realm.get("parent")
        u = rng.uniform(self.seed, "culture.arms", year, r * 16 + np.arange(12))
        palette = self._palette(realm.get("lang_id", -1))
        head, _, noun = (realm.get("meaning") or "").partition(" ")
        founder = R.ruler_list[realm["rulers"][0]] if realm["rulers"] else None
        capital = realm["first_capital"]
        facts = []
        if parent is not None and parent in self.arms and how in ("civil war", "fall"):
            arms = copy.deepcopy(self.arms[parent][-1]["arms"])
            arms["quarter"] = None
            charge = arms["charge"]
            if how == "civil war":
                arms["field"], charge["tint"] = charge["tint"], arms["field"]
                arms["border"] = next((t for t in palette if t not in (arms["field"], charge["tint"])), "silver")
                facts.append(["split", parent])
            else:
                arms["field"] = palette[0]
                charge["tint"] = self._contrast(arms["field"], palette[1:], float(u[0]))
                arms["mark"] = "label"
                arms["border"] = arms["chief"] = None          # (not the parent's empire border or faith sign)
                facts += [["heir", parent], ["cloth", realm.get("lang_id", -1)]]
                self._zeal(realm, founder, arms, facts)
            if arms.get("field2") and arms["division"] in PARTED:
                arms["field2"] = self._beside(arms["field"], charge["tint"], palette)
            self._version(r, year, arms, facts)
            return
        # the field: a colour named in its name, else its people's finest cloth
        if head in C.COLOUR_WORDS:
            field = C.COLOUR_WORDS[head]
            facts.append(["name", head, "colour"])
        else:
            field = palette[0 if u[5] < 0.5 or len(palette) < 3 else 1 if u[5] < 0.8 else 2]
            facts.append(["cloth", realm.get("lang_id", -1)])
        # the charge: the rising that made it, a word of its name, its founder's name, or the land of its seat
        choices = []
        if how == "rising" and parent is not None:
            choices.append((9.0, "broken chain", ["rising", parent]))
        for word in (head, noun):
            if word in C.MEANING_CHARGE and word not in C.NOUN_DIVISION:
                choices.append((3.0, C.MEANING_CHARGE[word], ["name", word, "charge"]))
        if founder is not None:
            for word in (founder.get("meaning") or "").split():
                if word in C.MEANING_CHARGE:
                    choices.append((2.0, C.MEANING_CHARGE[word], ["founder", founder["id"], word]))
                    break
        features = self._features(int(self.places.row[capital]))
        for feature, charge, _ in C.LAND_CHARGES:
            if feature in features:
                choices.append((2.0, charge, ["land", feature, int(capital), "charge"]))
                break
        if not choices:
            choices.append((1.0, "tower", ["seat", int(capital)]))
        weight = np.cumsum([w for w, _, _ in choices])
        pick = choices[min(int(np.searchsorted(weight, u[1] * weight[-1], "right")), len(choices) - 1)]
        if choices[0][1] == "broken chain":
            pick = choices[0]
        charge = {"kind": pick[1], "tint": self._contrast(field, palette, float(u[2])), "count": 1}
        facts.append(pick[2])
        # how the field is parted: by its name, by the land at its seat, or as its makers chose
        division, field2 = "plain", None
        if noun in C.NOUN_DIVISION and u[6] < NAME_DIVISION:
            division = C.NOUN_DIVISION[noun]
            facts.append(["name", noun, "division"])
        elif u[3] < LAND_DIVISION and pick[2][0] != "land":
            for feature, kind in (("coast", "waves"), ("mountain", "mount"), ("herding", "furrows")):
                if feature in features:
                    division = kind
                    facts.append(["land", feature, int(capital), "division"])
                    break
        if division == "plain":
            division = ("plain", "plain", "per pale", "per fess", "per bend", "chevron")[int(u[4] * 6)]
        if division in PARTED:
            field2 = self._beside(field, charge["tint"], palette)
        elif division in ("mount", "furrows", "waves"):
            field2 = {"mount": "leaf green", "furrows": "bark brown", "waves": "deep blue"}[division]
            if field2 == field:
                field2 = "silver" if not self._light(field) else "gall black"
        arms = {"field": field, "division": division, "field2": field2, "charge": charge, "chief": None,
                "quarter": None, "border": None, "mark": None}
        self._zeal(realm, founder, arms, facts)
        self._version(r, year, arms, facts)

    def _zeal(self, realm, founder, arms, facts) -> None:
        """A zealous founder sets the sign of the faith of his seat above."""
        faith = realm.get("faith", -1)
        if founder is not None and faith is not None and faith >= 0 and faith in self.signs \
                and founder["traits"]["zeal"] >= ZEAL_SIGN:
            arms["chief"] = dict(self.signs[faith]["sign"], faith=faith)
            facts.append(["faith", faith, founder["id"]])

    def _features(self, row: int) -> set:
        """What the land is like at a row, in the words of LAND_CHARGES."""
        w = self.world
        out = set()
        if w.volcano[row] >= 0.5:
            out.add("volcano")
        if w.elevation_m[row] >= 1800 or w.slope[row] >= 40:
            out.add("mountain")
        if w.coast[row]:
            out.add("coast")
        if w.river_q[row] >= 200:
            out.add("river")
        if w.wetland[row] >= 0.4:
            out.add("marsh")
        if self.rows[ROW_FEATURES.index("forest"), row] >= 0.5:
            out.add("forest")
        if w.temp_year[row] <= -2:
            out.add("snow")
        if w.rain_year[row] <= 300:
            out.add("dry")
        if self.pasture[row] >= 0.5:
            out.add("herding")
        out.add("plain")
        return out

    def _new_house(self, a) -> None:
        """A usurper keeps the realm's emblem, which people know it by, and bears it in a colour of the new house."""
        r = a["realms"][0]
        if r not in self.arms:
            return
        arms = copy.deepcopy(self.arms[r][-1]["arms"])
        field, old = arms["field"], arms["charge"]["tint"]
        palette = self._palette(self.realms.realm_list[r].get("lang_id", -1)) + ["gold", "silver", "gall black", "deep blue"]
        taken = {field, old, arms.get("field2")}
        fits = list(dict.fromkeys(t for t in palette if self._light(t) != self._light(field) and t not in taken
                                  and not (arms["charge"]["kind"] == "sun" and t in RED and field in PALE)))
        if not fits:
            return
        u = rng.uniform(self.seed, "culture.house", a["year"], [a["rulers"][0]])[0]
        arms["charge"]["tint"] = fits[min(int(u * min(len(fits), 3)), len(fits) - 1)]
        self._version(r, a["year"], arms, [["house", a["rulers"][0], a["figures"]["how"], old]])

    def _converted(self, a) -> None:
        r = a["realms"][0]
        if r not in self.arms or not a["faiths"]:
            return
        R = self.realms
        new, old = a["faiths"][0], (a["faiths"][1] if len(a["faiths"]) > 1 else -1)
        rid = a["rulers"][0] if a["rulers"] else None
        zeal = R.ruler_list[rid]["traits"]["zeal"] if rid is not None else 0.0
        arms = copy.deepcopy(self.arms[r][-1]["arms"])
        if zeal >= ZEAL_SIGN and new in self.signs:
            arms["chief"] = dict(self.signs[new]["sign"], faith=new)
            facts = [["converted", new, rid]]
        elif arms.get("chief"):
            arms["chief"] = None
            facts = [["put away", old, new, rid]]
        else:
            return
        self._version(r, a["year"], arms, facts)

    def _conquered(self, a) -> None:
        """A realm that ends conquered gives its charge to the corner of the arms of the realm that took its last
        town (the first such conquest only; and not a charge the conqueror already bears)."""
        r = a["realms"][0]
        winner = None
        for record in reversed(self.realms.annals.about("realms", r)):
            if record["id"] >= a["id"]:
                continue
            if record["kind"] == "taken" and len(record["realms"]) > 1 and record["realms"][1] == r:
                winner = record["realms"][0]
                break
        if winner is None or winner not in self.arms or r not in self.arms \
                or self.realms.realm_list[winner]["ended"] is not None:
            return
        theirs = self.arms[r][-1]["arms"]
        arms = copy.deepcopy(self.arms[winner][-1]["arms"])
        if arms.get("quarter") or theirs["charge"]["kind"] == arms["charge"]["kind"]:
            return
        arms["quarter"] = {"kind": theirs["charge"]["kind"], "tint": theirs["charge"]["tint"], "field": theirs["field"]}
        self._version(winner, a["year"], arms, [["conquest", r]])

    def _found_sign(self, a) -> None:
        f = a["faiths"][0]
        faith = self.realms.belief.faith[f]
        parent = faith.get("parent")
        if parent is not None and parent in self.signs:
            sign = dict(self.signs[parent]["sign"])
            sign["rings"] = sign.get("rings", 1) + 1
            facts = [["faith split", parent, a["settlements"][0] if a["settlements"] else -1]]
        else:
            kind = C.MEANING_CHARGE.get(faith["worships"], "stars")
            field, tint = C.FAITH_COLOURS.get(kind, ("deep blue", "gold"))
            u = rng.uniform(self.seed, "culture.sign", a["year"], f * 8 + np.arange(2))
            fields = [x for x in C.SIGN_FIELDS if x != tint and self._light(x) != self._light(tint)
                      and not (kind == "sun" and tint in RED and x in PALE)]
            if u[0] >= SIGN_KEEP and fields:                    # (faiths of one worship tell themselves apart)
                field = fields[int(u[0] * 7919) % len(fields)]
            sign = {"kind": kind, "field": field, "tint": tint, "rings": 1, "count": 3 if u[1] < SIGN_THREE else 1}
            fig = a["figures"]
            facts = [["faith founded", fig.get("why"), a["settlements"][0] if a["settlements"] else -1,
                      a["events"][0] if a["events"] else -1, faith["worships"]]]
        self.signs[f] = {"year": int(a["year"]), "sign": sign, "facts": facts}

    # ── reading ──
    def wear_of(self, lid: int, year: int | None = None) -> dict | None:
        """A people's dress as it stood in `year` (None: now), with its colours: for portraits."""
        if not 0 <= lid < len(self.wear) or (year is not None and self.born[lid][0] > year):
            return None
        wear = dict(self.wear[lid])
        if year is not None:
            for when, slot, old, _, _, _ in reversed(self.changes[lid]):
                if when <= year:
                    break
                wear[slot] = old
        dye = lambda name: C.DYES[name][0]
        wear["colours"] = [dye(wear["colour"]), dye(wear["second"]), dye(wear["accent"])]
        wear["fine_colours"] = [dye(wear["fine_colour"]), dye(wear["fine_second"]), dye(wear["accent"])]
        wear["metal_colour"] = C.METALS[wear["metal"]][0]
        wear["fine_metal_colour"] = C.METALS[wear["fine_metal"]][0]
        wear["paint_colour"] = C.PAINT_COLOURS.get(wear["paint"], dye(wear["accent"]))
        wear["language"] = lid
        return wear

    def arms_of(self, r: int, year: int | None = None) -> dict | None:
        """A realm's arms as they stood in `year` (None: now)."""
        versions = [v for v in self.arms.get(r, []) if year is None or v["year"] <= year]
        return copy.deepcopy(versions[-1]["arms"]) if versions else None

    def sign_of(self, f: int, year: int | None = None) -> dict | None:
        entry = self.signs.get(f)
        if entry is None or (year is not None and entry["year"] > year):
            return None
        return dict(entry["sign"])

    def describe(self, lid: int, year: int | None = None) -> dict | None:
        """A people's dress in words: {"name", "ordinary", "notable", "history": [{"year", "text"}]}."""
        wear = self.wear_of(lid, year)
        if wear is None:
            return None
        from .culture_words import dress_story, notable_words, ordinary_words
        return {"language": lid, "name": self.tongues.l_name[lid], "land": self.land[lid],
                "ordinary": ordinary_words(wear), "notable": notable_words(wear),
                "history": dress_story(self, lid, year)}

    def arms_story(self, r: int, year: int | None = None) -> list[dict]:
        from .culture_words import arms_story
        return arms_story(self, r, year)

    def sign_story(self, f: int) -> list[dict]:
        from .culture_words import sign_story
        return sign_story(self, f)

    def blazon(self, arms: dict) -> str:
        from .culture_words import blazon
        return blazon(arms, self.realms)

    def summary(self) -> dict:
        changed = {}
        for log in self.changes:
            for entry in log:
                changed[entry[4]] = changed.get(entry[4], 0) + 1
        return {"peoples": len(self.wear), "changes": changed, "realms with arms": len(self.arms),
                "versions": sum(len(v) for v in self.arms.values()), "signs": len(self.signs)}

    # ── saving ──
    def state(self) -> dict:
        return copy.deepcopy({"wear": self.wear, "born": self.born, "changes": self.changes, "land": self.land,
                              "arms": self.arms, "signs": self.signs, "empires": sorted(self.empires),
                              "read": self.read})

    def load(self, state: dict) -> None:
        state = copy.deepcopy(state)
        self.wear, self.born, self.changes, self.land = state["wear"], state["born"], state["changes"], state["land"]
        self.arms, self.signs, self.empires = state["arms"], state["signs"], set(state["empires"])
        self.read = int(state["read"])
