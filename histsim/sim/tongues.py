"""Tongues: speech communities, their words, regular sound change, languages and families, and place names.

How it works, in brief (numbers in `tongues_tuning.py`):

- A **community** is one species' people in connected cells with steady contact. It owns a word, as a sequence of
  sounds, for each basic meaning, and each word carries the ID of its root, so shared ancestry is known exactly.
- **Sound change** (`tongues_sounds.py`): about once a generation a community starts a change drawn from natural
  templates (lenition, palatalisation, vowel shifts, losses, epenthesis …) acting on natural classes; it rewrites
  every matching sound in every word, blocked only where the result would be unpronounceable. Changes spread for a
  while to neighbouring communities, more readily over easy, long borders and from larger to smaller groups; this
  wave makes dialect chains. Changes that merge many words do not catch on. A community starts changes at the
  area rate divided by its measured reach (how many communities changes passing through it reach), so a dialect
  area changes at about one rate however finely it is divided, and isolated groups are not frozen.
- **Words** are replaced now and then: borrowed from a neighbour (adapted to the borrower's sounds), compounded, or
  coined; core words more rarely, homophones sooner. A new word spreads to neighbours like a sound change.
- **Splitting**: cells joined only by hard journeys (mountains, sea) lose contact and the parts become separate
  communities; communities grow too large and halve. Near-identical small neighbours merge; tiny groups beside a
  much larger one may shift to its speech.
- **Languages** are clusters of communities intelligible to the language's core community. When part of a
  language drifts out of reach it becomes a new language whose parent is the old one; when the core no longer
  understands the language as it was at its birth, the old language ends and its successor is its child.
  At frontiers, cells beside a much denser community of another language shift to it.
- **Place names** are coined from the namers' words when a cell is first settled, then follow the sound changes of
  whoever lives there; newcomers of another species take the name over, adapted to their sounds.
- **Trade**: `set_contacts` gives long-range contacts (from, to, strength); along them the receiving community
  borrows words from the giving one, trade words (numbers, goods, tools) far more readily than basic ones, also
  across species. Every borrowing is logged (`loans`, `loans_between`), so one can check that loans follow routes.
"""

from __future__ import annotations

import copy
import heapq
import math
import sys

import numpy as np

from ..scenario import Scenario, ScenarioError
from . import rng
from . import tongues_sounds as P
from . import tongues_tuning as T
from .tongues_words import ADJECTIVES, FEATURE_NOUNS, LANGUAGE_NOUNS, MEANINGS, NOUN_MODIFIERS, SHORT, TRADE_WORDS
from .world import World

SOUNDS = P.SOUNDS          # the supported sound tokens
MAX_NAME = T.MAX_WORD + 3          # sounds in a place name
FEATURES = list(FEATURE_NOUNS)


def _poisson(u: np.ndarray, lam: np.ndarray) -> np.ndarray:
    """Poisson counts from uniform draws (inverse distribution, enough for small means)."""
    counts = np.zeros(u.shape, np.int64)
    term = np.exp(-lam)
    cdf = term.copy()
    for k in range(1, 40):
        more = u > cdf
        if not more.any():
            break
        counts += more
        term = term * lam / k
        cdf = cdf + term
    return counts


def _components(n: int, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Connected components of n nodes over edges (a, b): the smallest node of each component, per node."""
    lab = np.arange(n)
    while True:
        la, lb = lab[a], lab[b]
        m = la != lb
        if not m.any():
            return lab
        np.minimum.at(lab, np.maximum(la[m], lb[m]), np.minimum(la[m], lb[m]))
        while True:
            nl = lab[lab]
            if np.array_equal(nl, lab):
                break
            lab = nl


def _padded(words: list[str]) -> tuple[np.ndarray, np.ndarray]:
    lengths = np.array(list(map(len, words)), np.int64)
    width = int(lengths.max()) if len(words) else 1
    flat = np.frombuffer("".join(words).encode("latin-1"), np.uint8).astype(np.int64) - 0xC0
    start = np.concatenate([[0], np.cumsum(lengths)[:-1]])
    idx = start[:, None] + np.arange(width)[None, :]
    inside = np.arange(width)[None, :] < lengths[:, None]
    out = np.full((len(words), width), P.PAD, np.int64)
    out[inside] = flat[idx[inside]]
    return out, lengths


def edit_distance(a: list[str], b: list[str]) -> np.ndarray:
    """Edit distance between a[i] and b[i] for every i, substitutions weighted by how different the sounds are, in
    whole 1/20ths of a sound (a gap costs 20). Integer arithmetic: exact, whatever else is in the batch."""
    if not a:
        return np.zeros(0, np.int32)
    A, la = _padded(a)
    B, lb = _padded(b)
    n, wb = B.shape
    gap = P.DIST_STEPS
    ar = np.arange(wb + 1, dtype=np.int32) * gap
    prev = np.broadcast_to(ar, (n, wb + 1)).copy()
    out = np.where(la == 0, lb * gap, 0).astype(np.int32)
    flat = P.IDIST.ravel()
    for i in range(1, A.shape[1] + 1):
        sub = flat[(A[:, i - 1] * (P.NS + 1))[:, None] + B]
        best = np.minimum(prev[:, :-1] + sub, prev[:, 1:] + gap)
        cur = np.concatenate([np.full((n, 1), i * gap, np.int32), best], axis=1)
        cur = np.minimum.accumulate(cur - ar, axis=1) + ar
        hit = la == i
        if hit.any():
            out[hit] = cur[hit, lb[hit]]
        prev = cur
    return out


class Tongues:
    def __init__(self, world: World, scenario: Scenario, seed: int):
        self.world, self.seed = world, int(seed)
        self.origin = scenario.languages["origin"]
        self.change_rate = float(scenario.languages["change_rate"])
        self.species_ids = [sp["id"] for sp in scenario.species]
        self.palettes = []
        for sp in scenario.species:
            unknown = [t for t in sp["sounds"] if t not in SOUNDS]
            if unknown:
                raise ScenarioError(f"{sp['id']}.sounds: unknown sound {', '.join(unknown)}; "
                                    f"known sounds are {' '.join(SOUNDS)}")
            palette = P.palette_of(sp["sounds"])
            if sum(P.KIND[palette]) < 2 or sum(~P.KIND[palette]) < 3:
                raise ScenarioError(f"{sp['id']}.sounds needs at least two vowels and three consonants")
            self.palettes.append(palette)
        self.generation = [sp["lifespan"] * T.GENERATION_SHARE for sp in scenario.species]
        self.S, self.L = len(scenario.species), world.size
        self.meanings = list(MEANINGS)
        self.M = len(MEANINGS)
        self._at = {m: i for i, m in enumerate(MEANINGS)}
        self._stability = np.array([T.STABLE_WEIGHT if m in SHORT else 1.0 for m in MEANINGS])
        self._trade_weight = np.where([m in TRADE_WORDS for m in MEANINGS], 1.0, T.TRADE_BASIC * self._stability)
        self._land(world)
        self.crossable = None
        self._reset()

    def _land(self, world) -> None:
        self.world = world
        self._describe_land()
        extra = np.maximum(world.edge_travel - world.edge_km, 0.0)
        self._weight_all = world.edge_km / T.CONTACT_UNIT_KM * np.exp(-extra / T.CONTACT_EXTRA_KM)
        self._easy_all = extra <= T.BREAK_EXTRA_KM
        self._weight, self._easy = self._weight_all, self._easy_all

    def reland(self, world) -> None:
        """The land has changed (a sundering): its marks and who neighbours whom, from `world`. Which edges can be
        crossed is asked again (set_crossable: all, until the engine says)."""
        self._land(world)
        self.set_crossable(None)

    def _describe_land(self):
        w = self.world
        lake = np.zeros(w.size, bool)
        try:
            lake = np.array(w.bundle["lake_fraction"][w.cells]) > 0.2
        except (KeyError, AttributeError, TypeError):
            pass
        mountain = w.elevation_m > T.MOUNTAIN_M
        marks = {
            "river": w.river_q > T.RIVER_Q, "coast": w.coast, "island": np.zeros(w.size, bool),
            "mountain": mountain, "hill": (w.slope > T.HILL_SLOPE) & ~mountain, "marsh": w.wetland > T.MARSH,
            "forest": (w.rain_year > T.FOREST_RAIN) & (w.temp_year > 0), "snow": (w.temp_year < -3) | w.ice,
            "dry": w.rain_year < T.DRY_RAIN, "lake": lake, "plain": np.ones(w.size, bool),
        }
        self.land_marks = np.zeros(w.size, np.int32)
        for bit, key in enumerate(FEATURES):
            self.land_marks |= marks[key].astype(np.int32) << bit

    def _reset(self):
        # communities (index = permanent id)
        self.c_species: list[int] = []
        self.c_parent: list[int] = []
        self.c_born: list[int] = []
        self.c_died: list[int] = []          # -1 while alive
        self.c_lang: list[int] = []
        self.c_cells = np.zeros(0, np.int64)
        self.c_area = np.zeros(0, np.float64)
        self.c_speakers = np.zeros(0, np.float64)
        self.lex: dict[int, str] = {}        # living communities only
        self.roots: dict[int, np.ndarray] = {}
        self.loan: dict[int, np.ndarray] = {}   # per word: the borrowing event it came by (0: never borrowed)
        self.adopted: dict[int, set] = {}
        self.traits: dict[int, dict] = {}
        self.next_root = 0
        self.changes: dict[int, dict] = {}   # active changes: {"rule", "born", "origin"}
        self.next_change = 0
        self.change_log: list[tuple] = []    # (year, change id, community, description), for inspection
        # languages
        self.l_name: list[str] = []
        self.l_parent: list[int] = []        # -1: none
        self.l_born: list[int] = []
        self.l_died: list[int] = []
        self.l_species: list[int] = []
        self.l_speakers: list[float] = []
        self.l_anchor: list[int] = []
        self.l_snapshot: dict[int, tuple] = {}    # (words, roots) of a dead language, as last spoken
        self.l_origin: dict[int, str] = {}          # words of each language when it was born
        self.l_origin_roots: dict[int, np.ndarray] = {}
        # place names
        self.name_of = np.full((self.S, self.L), -1, np.int32)
        self.n_form: list[str] = []
        self.n_meaning: list[str] = []
        self.n_given: list[int] = []
        self.n_lang: list[int] = []
        self.n_original: list[str] = []
        self.n_dormant: list[int] = []
        self.had = np.zeros((self.S, self.L), bool)
        self.year = 0
        self._compiled: dict[int, tuple] = {}
        self._intel_cache: dict = {}       # (lexes, roots) of a pair → intelligibility; derived, not saved
        self._word_distance: dict = {}     # (word, word) → edit distance; derived, not saved
        self._lexicon_words: dict = {}     # lexicon → its words; derived, not saved
        self.next_loan = 1                 # borrowing events: 0 marks a word not borrowed since the founding
        self.trade: list[tuple] = []       # standing long-range contacts (from community, to community, strength)
        self.loan_log: list[tuple] = []    # every borrowing: (year, meaning, from language, into language,
                                           #   from community, into community, kind, event); kinds in LOAN_KINDS

    # ── founding ──
    def found(self, groups: list[tuple[int, np.ndarray]], comm: np.ndarray) -> None:
        protos: dict = {}
        language_of_key: dict = {}
        one_proto = None
        if self.origin == "one" and len({s for s, _ in groups}) > 1:
            s0 = groups[0][0]
            one_proto = self._proto(0, self.palettes[s0])
            proto_lang = self._new_language(-1, 0, s0, None, one_proto[0])
            self.l_died[proto_lang] = 0
            self.l_snapshot[proto_lang] = (one_proto[0], one_proto[1].copy(), np.zeros(self.M, np.int64))
        for g, (s, rows) in enumerate(groups):
            key = 0 if self.origin == "one" else s if self.origin == "per_species" else g
            if key not in protos:
                if one_proto is not None:
                    protos[key] = one_proto
                else:
                    protos[key] = self._proto(len(protos), self.palettes[s])
            lex, roots, traits = protos[key]
            if (key, s) not in language_of_key:
                if one_proto is not None:
                    lex = self._adapt_lexicon(lex, s)
                language_of_key[(key, s)] = (lex, None)
            lex = language_of_key[(key, s)][0]
            cid = self._new_comm(-1, 0, s, lex, roots.copy(), np.zeros(self.M, np.int64), set(), dict(traits))
            if language_of_key[(key, s)][1] is None:
                parent = 0 if one_proto is not None else -1
                lid = self._new_language(parent, 0, s, cid, lex)
                language_of_key[(key, s)] = (lex, lid)
            self.c_lang[cid] = language_of_key[(key, s)][1]
            comm[s, np.asarray(rows, np.int64)] = cid
        self._census(None, comm, 0)
        self._name_new_cells(0, comm)

    def _adapt_lexicon(self, lex: str, s: int) -> str:
        allowed = set(self.palettes[s])
        vowel = P.commonest_vowel(lex)
        vowel = vowel if vowel in allowed else min(v for v in allowed if P.KIND[v])
        words = [P.repair(P.adapt(w, allowed), vowel) or P.adapt(w, allowed) for w in lex[1:-1].split("#")]
        return "#" + "#".join(words) + "#"

    def _proto(self, number: int, palette: list[int]):
        """A founding language: its sounds, syllable habits and a word for every meaning."""
        g = rng.generator(self.seed, "tongues/proto", 0, number)
        vowels = [i for i in palette if P.KIND[i]]
        cons = [i for i in palette if not P.KIND[i]]
        keep = g.uniform(*T.PROTO_KEEP)
        cons = sorted(g.permutation(cons)[:max(4, round(len(cons) * keep))].tolist())
        vowels = sorted(g.permutation(vowels)[:max(2, round(len(vowels) * keep))].tolist())
        cw = 1.0 / (1.0 + g.permutation(len(cons))) ** 0.7
        vw = 1.0 / (1.0 + g.permutation(len(vowels))) ** 0.5
        traits = {"coda": float(g.uniform(*T.CODA_CHANCE)), "cluster": float(g.uniform(*T.CLUSTER_CHANCE)),
                  "head_first": bool(g.random() < 0.5)}
        words, seen = [], set()
        for meaning in MEANINGS:
            low, high = T.SYLLABLES_SHORT if meaning in SHORT else T.SYLLABLES_LONG
            for _ in range(200):
                n = int(g.integers(low, high + 1))
                w = P.make_word(g, cons, cw / cw.sum(), vowels, vw / vw.sum(), n, traits["coda"], traits["cluster"],
                                P.ONSETS)
                if P.ok(w) and w not in seen:
                    break
            seen.add(w)
            words.append(w)
        lex = "#" + "#".join(words) + "#"
        traits["length"] = P.mean_length(lex)
        roots = np.arange(self.next_root, self.next_root + self.M, dtype=np.int64)
        self.next_root += self.M
        return lex, roots, traits

    # ── records ──
    def _new_comm(self, parent, year, s, lex, roots, loan, adopted, traits) -> int:
        cid = len(self.c_species)
        self.c_species.append(int(s))
        self.c_parent.append(int(parent))
        self.c_born.append(int(year))
        self.c_died.append(-1)
        self.c_lang.append(self.c_lang[parent] if parent >= 0 else -1)
        self.c_cells = np.append(self.c_cells, 0)
        self.c_area = np.append(self.c_area, 0.0)
        self.c_speakers = np.append(self.c_speakers, 0.0)
        self.lex[cid], self.roots[cid], self.loan[cid] = lex, roots, loan
        self.adopted[cid], self.traits[cid] = adopted, traits
        return cid

    def _child(self, parent: int, year: int) -> int:
        return self._new_comm(parent, year, self.c_species[parent], self.lex[parent], self.roots[parent].copy(),
                              self.loan[parent].copy(), set(self.adopted[parent]), dict(self.traits[parent]))

    def _kill(self, cid: int, year: int):
        self.c_died[cid] = year
        lid = self.c_lang[cid]
        if lid >= 0 and self.l_anchor[lid] == cid:
            self.l_snapshot[lid] = (self.lex[cid], self.roots[cid].copy(), self.loan[cid].copy())
            others = [c for c in self.lex if c != cid and self.c_lang[c] == lid]
            if others:
                self.l_anchor[lid] = max(others, key=lambda c: (self.c_speakers[c], -c))
            else:
                self.l_died[lid] = year
        for table in (self.lex, self.roots, self.loan, self.adopted, self.traits):
            del table[cid]

    def _new_language(self, parent: int, year: int, s: int, anchor, lex: str) -> int:
        lid = len(self.l_name)
        self.l_name.append(self._language_name(lex, anchor))
        self.l_parent.append(parent)
        self.l_born.append(year)
        self.l_died.append(-1)
        self.l_species.append(int(s))
        self.l_speakers.append(0.0)
        self.l_anchor.append(-1 if anchor is None else int(anchor))
        self.l_origin[lid] = lex
        if anchor is not None:
            self.l_origin_roots[lid] = self.roots[anchor].copy()
        return lid

    def _language_name(self, lex: str, anchor) -> str:
        """The language's own word for its people; if taken, compounded with a word for its land."""
        words = lex[1:-1].split("#")
        person = words[self._at["person"]]
        taken = set(self.l_name)
        name = P.spell(person).capitalize()
        if name not in taken:
            return name
        vowel = P.commonest_vowel(lex)
        marks = int(self.land_marks[self._rows_of(anchor)[0]]) if anchor is not None and self._rows_cache else 0
        nouns = [n for f, key in enumerate(FEATURES) if marks >> f & 1 for n in FEATURE_NOUNS[key]]
        nouns += [n for n in LANGUAGE_NOUNS if n not in nouns]
        for noun in nouns:
            form = self._compose(person, words[self._at[noun]], vowel, True)
            name = P.spell(form).capitalize()
            if name not in taken:
                return name
        n = 2
        while f"{P.spell(person).capitalize()} {n}" in taken:
            n += 1
        return f"{P.spell(person).capitalize()} {n}"

    _rows_cache: dict | None = None

    def _rows_of(self, cid: int) -> np.ndarray:
        return self._rows_cache.get(cid, np.zeros(1, np.int64))

    # ── each year ──
    def step(self, year: int, pop: np.ndarray, comm: np.ndarray) -> None:
        self.year = year
        self._name_new_cells(year, comm)
        if year % T.HEAVY_EVERY == 0:
            self._heavy(year, pop, comm)

    def _heavy(self, year, pop, comm):
        if len(self._lexicon_words) > T.LEXICON_CACHE:       # speed only: results do not depend on these
            self._lexicon_words.clear()
        self._census(pop, comm, year)
        if self._shift(year, pop, comm):
            self._census(pop, comm, year)
        self._split(year, pop, comm)
        self._census(pop, comm, year)
        contact = self._contacts(comm)
        if self._merge(year, comm, contact):
            self._census(pop, comm, year)
            contact = self._contacts(comm)
        applied = self._change(year, contact)
        self._rename(applied, comm)
        self._trade_loans(year)
        self._languages(year, contact)
        cutoff = year - T.WAVE_YEARS
        for x in [x for x, ch in self.changes.items() if ch["born"] < cutoff]:
            del self.changes[x]
            self._compiled.pop(x, None)
        live = set(self.changes)
        for cid in self.adopted:
            self.adopted[cid] &= live

    def _census(self, pop, comm, year):
        n = len(self.c_species)
        cells = np.zeros(n, np.int64)
        area = np.zeros(n, np.float64)
        speakers = np.zeros(n, np.float64)
        rows_cache = {}
        for s in range(self.S):
            inh = np.flatnonzero(comm[s] >= 0)
            c = comm[s, inh]
            cells += np.bincount(c, minlength=n)
            area += np.bincount(c, weights=self.world.area_km2[inh], minlength=n)
            if pop is not None:
                speakers += np.bincount(c, weights=pop[s, inh], minlength=n)
            order = np.argsort(c, kind="stable")
            bounds = np.flatnonzero(np.diff(c[order])) + 1
            for chunk in np.split(inh[order], bounds) if inh.size else ():
                rows_cache[int(comm[s, chunk[0]])] = chunk
        self.c_cells, self.c_area = cells, area
        if pop is not None:
            self.c_speakers = speakers
        self._rows_cache = rows_cache
        for cid in sorted(self.lex):
            if cells[cid] == 0:
                self._kill(cid, year)

    # ── splitting and merging ──
    def _split(self, year, pop, comm):
        w = self.world
        src, dst = w.edge_src, w.edge_dst
        near = self._easy
        for s in range(self.S):
            cs = comm[s]
            inh = cs >= 0
            keep = near & inh[src] & inh[dst] & (cs[src] == cs[dst])
            labels = _components(self.L, src[keep], dst[keep])
            rows = np.flatnonzero(inh)
            pairs = np.unique(cs[rows].astype(np.int64) * self.L + labels[rows])
            owners, counts = np.unique(pairs // self.L, return_counts=True)
            for cid in owners[counts > 1].tolist():
                mine = rows[cs[rows] == cid]
                labs = labels[mine]
                parts = np.unique(labs)
                weight = np.array([pop[s, mine[labs == p]].sum() for p in parts])
                keeper = parts[int(np.argmax(weight))]
                for part in parts:
                    if part != keeper:
                        comm[s, mine[labs == part]] = self._child(cid, year)
            for _ in range(8):
                inh = np.flatnonzero(cs >= 0)
                area = np.bincount(cs[inh], weights=w.area_km2[inh], minlength=len(self.c_species))
                big = np.flatnonzero((area > T.MAX_COMMUNITY_KM2) & (np.bincount(cs[inh], minlength=area.size) > 1))
                if big.size == 0:
                    break
                for cid in big.tolist():
                    self._bisect(cid, s, comm, pop, year)

    def _shift(self, year, pop, comm) -> bool:
        """Language shift at frontiers: a cell beside a much denser community of another language of its species
        (farmers beside foragers, say) takes up that language."""
        w = self.world
        lang = np.array(self.c_lang, np.int64)
        src, dst = w.edge_src, w.edge_dst
        changed = False
        for s in range(self.S):
            cs = comm[s]
            dens = pop[s] / w.area_km2
            ok = (cs[src] >= 0) & (cs[dst] >= 0) & self._easy
            e = np.flatnonzero(ok)
            e = e[(lang[cs[src[e]]] != lang[cs[dst[e]]]) & (dens[src[e]] >= T.SHIFT_RATIO * dens[dst[e]])]
            if e.size == 0:
                continue
            e = e[np.lexsort((src[e], -dens[src[e]], dst[e]))]
            e = e[np.unique(dst[e], return_index=True)[1]]           # the densest neighbour of each cell
            e = e[rng.uniform(self.seed, "tongues/shift", year, dst[e], s) < T.SHIFT_CHANCE]
            for target in np.unique(cs[src[e]]).tolist():
                rows = dst[e][cs[src[e]] == target]
                self._relabel(s, rows, target, comm, True)
                changed = True
        return changed

    def _bisect(self, cid, s, comm, pop, year):
        w = self.world
        cs = comm[s]
        mine = np.flatnonzero(cs == cid)
        local = {int(r): i for i, r in enumerate(mine)}
        adj: list[list] = [[] for _ in mine]
        for i, r in enumerate(mine):
            for e in range(w.edge_start[r], w.edge_start[r + 1]):
                d = int(w.edge_dst[e])
                if d in local:
                    adj[i].append((local[d], float(w.edge_travel[e])))

        def far(start):
            dist = [math.inf] * len(mine)
            dist[start] = 0.0
            heap = [(0.0, start)]
            while heap:
                d0, i = heapq.heappop(heap)
                if d0 > dist[i]:
                    continue
                for j, t in adj[i]:
                    if d0 + t < dist[j]:
                        dist[j] = d0 + t
                        heapq.heappush(heap, (d0 + t, j))
            finite = [(d if d < math.inf else -1.0, -i) for i, d in enumerate(dist)]
            return -max(finite)[1], np.array(dist)

        a, _ = far(0)
        b, da = far(a)
        _, db = far(b)
        side = db < da
        if side.all() or not side.any():
            side = np.arange(len(mine)) >= len(mine) // 2
        if pop[s, mine[side]].sum() > pop[s, mine[~side]].sum():
            side = ~side
        comm[s, mine[side]] = self._child(cid, year)

    def _contacts(self, comm) -> dict:
        """Who talks to whom: directed pairs (a, b, weight) between communities, and each one's inner contact."""
        w = self.world
        n = len(self.c_species)
        weight = self._weight
        keys, values, nears = [], [], []
        easy = self._easy
        inner = np.zeros(n)
        for s in range(self.S):
            for t in range(self.S):
                a, b = comm[s, w.edge_src], comm[t, w.edge_dst]
                ok = (a >= 0) & (b >= 0)
                if self.crossable is not None:
                    ok &= self.crossable
                a, b, ww, near = a[ok].astype(np.int64), b[ok].astype(np.int64), weight[ok], easy[ok]
                if s == t:
                    same = a == b
                    inner += np.bincount(a[same], weights=ww[same], minlength=n)
                    a, b, ww, near = a[~same], b[~same], ww[~same], near[~same]
                else:
                    near = np.zeros(a.size + int(((comm[s] >= 0) & (comm[t] >= 0)).sum()), bool)
                    ww = ww * 0.5
                    both = (comm[s] >= 0) & (comm[t] >= 0)
                    a = np.concatenate([a, comm[s, both].astype(np.int64)])
                    b = np.concatenate([b, comm[t, both].astype(np.int64)])
                    ww = np.concatenate([ww, np.ones(int(both.sum()))])
                keys.append(a * n + b)
                values.append(ww)
                nears.append(near)
        keys = np.concatenate(keys) if keys else np.zeros(0, np.int64)
        values = np.concatenate(values) if values else np.zeros(0)
        uniq, inverse = np.unique(keys, return_inverse=True)
        total = np.bincount(inverse, weights=values, minlength=uniq.size)
        joined = np.bincount(inverse, weights=np.concatenate(nears) if nears else np.zeros(0), minlength=uniq.size) > 0
        a, b = uniq // n, uniq % n
        species = np.array(self.c_species, np.int64)
        outer = np.bincount(a, weights=total, minlength=n)
        return {"a": a, "b": b, "w": total, "same": species[a] == species[b], "inner": inner, "outer": outer,
                "joined": joined,                     # at least one easy journey between them
                "start": np.searchsorted(a, np.arange(n + 1))}

    def _relabel(self, s, rows, cid, comm, adapt: bool):
        comm[s, rows] = cid
        if adapt:
            allowed = P.lexicon_sounds(self.lex[cid])
            vowel = P.commonest_vowel(self.lex[cid])
            for r in rows.tolist():
                n = int(self.name_of[s, r])
                if n >= 0:
                    self.n_form[n] = P.repair(P.adapt(self.n_form[n], allowed), vowel, MAX_NAME) or self.n_form[n]

    def _merge(self, year, comm, contact) -> bool:
        a, b, w, same = contact["a"], contact["b"], contact["w"], contact["same"]
        area, spk = self.c_area, self.c_speakers
        touched, changed = set(), False
        joined = contact["joined"]
        pick = np.flatnonzero(same & joined & (a < b) & (area[a] + area[b] <= T.MERGE_MAX_KM2))
        for i in pick[np.lexsort((b[pick], a[pick], -w[pick]))].tolist():
            x, y = int(a[i]), int(b[i])
            if x in touched or y in touched:
                continue
            wx, wy = self.lex[x].split("#"), self.lex[y].split("#")
            if sum(p == q for p, q in zip(wx, wy)) - 2 < T.MERGE_IDENTICAL * self.M:
                continue
            keep, gone = (x, y) if (spk[x], -x) >= (spk[y], -y) else (y, x)
            s = self.c_species[gone]
            self._relabel(s, np.flatnonzero(comm[s] == gone), keep, comm, False)
            touched |= {x, y}
            changed = True
        small = [c for c in sorted(self.lex) if area[c] <= T.ABSORB_MAX_KM2 and c not in touched]
        if small:
            u = rng.uniform(self.seed, "tongues/absorb", year, np.array(small))
            for c, draw in zip(small, u.tolist()):
                lo, hi = contact["start"][c], contact["start"][c + 1]
                if hi == lo:
                    continue
                cand = [(float(w[i]), -int(b[i])) for i in range(lo, hi)
                        if same[i] and joined[i] and int(b[i]) not in touched]
                if not cand:
                    continue
                wmax, other = max(cand)
                other = -other
                share = wmax / (contact["inner"][c] + contact["outer"][c] + 1e-9)
                if spk[other] >= T.ABSORB_RATIO * max(spk[c], 1.0) and share >= T.ABSORB_SHARE and draw < T.ABSORB_CHANCE:
                    s = self.c_species[c]
                    self._relabel(s, np.flatnonzero(comm[s] == c), other, comm,
                                  self.c_lang[other] != self.c_lang[c])
                    touched |= {c, other}
                    changed = True
        return changed

    # ── change ──
    def _compile(self, x):
        if x not in self._compiled:
            self._compiled[x] = P.compile_rule(self.changes[x]["rule"])
        return self._compiled[x]

    def _change(self, year, contact) -> dict[int, list]:
        living = sorted(self.lex)
        if not living:
            return {}
        living_arr = np.array(living, np.int64)
        adoptions = self._spread(year, contact)
        gen = np.array([self.generation[self.c_species[c]] for c in living])
        steps = T.HEAVY_EVERY * self.change_rate / gen
        reach = np.array([self.traits[c].get("reach", 1.0) for c in living])
        innovations = _poisson(rng.uniform(self.seed, "tongues/innovations", year, living_arr),
                               steps * T.INNOVATIONS_PER_GENERATION / reach)
        homophones = np.array([self.M - len(set(self.lex[c][1:-1].split("#"))) for c in living])
        replacements = _poisson(rng.uniform(self.seed, "tongues/replacements", year, living_arr),
                                steps * (T.REPLACE_PER_WORD_GENERATION * self.M
                                         + T.HOMOPHONE_PRESSURE * homophones) / reach)
        cache: dict = {}
        split: dict[str, list] = {}           # lexicons split into words, once a step
        applied: dict[int, list] = {}
        for k, cid in enumerate(living):
            rules = []
            lex = self.lex[cid]
            taken = adoptions.get(cid, ())
            self.adopted[cid].update(taken)
            words = [self.changes[x]["rule"] for x in taken if self.changes[x]["rule"]["k"] == "word"]
            if words:
                lex = self._take_words(cid, words, lex, contact, split, year)
            for x in taken:
                if self.changes[x]["rule"]["k"] == "word":
                    continue
                key = (x, lex)
                if key not in cache:
                    cache[key] = P.apply(self._compile(x), lex)
                lex = cache[key]
                rules.append(self._compile(x))
            for j in range(int(innovations[k])):
                g = rng.generator(self.seed, "tongues/innovate", year, cid * 64 + j)
                found = self._innovate(g, cid, lex, year)
                if found is not None:
                    x, lex = found
                    rules.append(self._compile(x))
            self.lex[cid] = lex
            for j in range(int(replacements[k])):
                g = rng.generator(self.seed, "tongues/replace", year, cid * 64 + j)
                self._replace(g, cid, contact, year)
            if rules:
                applied[cid] = rules
        return applied

    def _innovate(self, g, cid, lex, year):
        s = self.c_species[cid]
        before = lex.count("#") - 1 - len(set(lex[1:-1].split("#")))
        for _ in range(T.TRIES_PER_CHANGE):
            rule = P.propose(g, self.palettes[s], lex, self.traits[cid]["length"])
            if rule is None:
                continue
            compiled = P.compile_rule(rule)
            new = P.apply(compiled, lex)
            if new == lex:
                continue
            after = new.count("#") - 1 - len(set(new[1:-1].split("#")))
            if after - before > T.HOMOPHONE_TOLERANCE:
                continue
            x = self.next_change
            self.next_change += 1
            self.changes[x] = {"rule": rule, "born": year, "origin": cid}
            self._compiled[x] = compiled
            self.adopted[cid].add(x)
            self.change_log.append((year, x, cid, P.describe(rule)))
            return x, new
        return None

    def _spread(self, year, contact) -> dict[int, list]:
        """Which communities take up which of their neighbours' recent changes this step."""
        active = set(self.changes)
        hc, hx = [], []
        for cid in sorted(self.adopted):
            xs = sorted(self.adopted[cid] & active)
            hc += [cid] * len(xs)
            hx += xs
        if not hx:
            return {}
        hc, hx = np.array(hc, np.int64), np.array(hx, np.int64)
        n = len(self.c_species)
        # reach: how many communities the older changes a community holds have spread to
        born = np.array([self.changes[x]["born"] for x in hx.tolist()])
        holders = np.bincount(hx)[hx]
        old = born <= year - T.WAVE_YEARS // 2
        if old.any():
            total = np.bincount(hc[old], weights=holders[old], minlength=n)
            count = np.bincount(hc[old], minlength=n)
            for cid in np.flatnonzero(count).tolist():
                if cid in self.traits:
                    tr = self.traits[cid]
                    tr["reach"] = T.REACH_MEMORY * tr.get("reach", 1.0) + (1 - T.REACH_MEMORY) * total[cid] / count[cid]
        offer_start = np.searchsorted(hc, np.arange(n + 1))
        same = contact["same"]
        a, b, w = contact["a"][same], contact["b"][same], contact["w"][same]
        spk = np.maximum(self.c_speakers, 1.0)
        prestige = np.clip((spk[b] / spk[a]) ** 0.25, 0.5, 2.0)
        p = np.clip(T.DIFFUSE_MAX * w / (w + T.CONTACT_HALF) * prestige, 0, 0.98)
        count = offer_start[b + 1] - offer_start[b]
        pair = np.repeat(np.arange(a.size), count)
        if pair.size == 0:
            return {}
        within = np.arange(pair.size) - np.repeat(np.cumsum(count) - count, count)
        x = hx[offer_start[b][pair] + within]
        receiver = a[pair]
        key = receiver * (1 << 26) + x
        held = np.sort(hc * (1 << 26) + hx)
        at = np.minimum(np.searchsorted(held, key), held.size - 1)
        new = held[at] != key
        key, prob = key[new], p[pair][new]
        uniq, inverse = np.unique(key, return_inverse=True)
        miss = np.bincount(inverse, weights=np.log1p(-prob), minlength=uniq.size)
        take = rng.uniform(self.seed, "tongues/spread", year, uniq) < 1.0 - np.exp(miss)
        out: dict[int, list] = {}
        for k in uniq[take].tolist():
            out.setdefault(k >> 26, []).append(k & ((1 << 26) - 1))
        return out

    def _take_words(self, cid, rules, lex, contact, split, year) -> str:
        """Take up neighbours' new words: each in the form of the closest neighbour that has it, in our own sounds."""
        lo, hi = contact["start"][cid], contact["start"][cid + 1]
        partners = [(float(contact["w"][i]), int(contact["b"][i])) for i in range(lo, hi)
                    if contact["same"][i] and int(contact["b"][i]) in self.lex]
        partners.sort(key=lambda p: (-p[0], p[1]))
        words = lex[1:-1].split("#")
        allowed = P.lexicon_sounds(lex) & set(self.palettes[self.c_species[cid]])
        vowel = P.commonest_vowel(lex)
        roots = self.roots[cid]
        for rule in rules:
            m, root = rule["m"], rule["root"]
            if roots[m] == root:
                continue
            donor = next((c for _, c in partners if self.roots[c][m] == root), None)
            if donor is None:
                continue
            text = self.lex[donor]
            if text not in split:
                split[text] = text[1:-1].split("#")
            form = P.repair(P.adapt(split[text][m], allowed), vowel)
            if form is None:
                continue
            words[m] = form
            roots[m] = root
            if self.c_lang[donor] == self.c_lang[cid]:
                self.loan[cid][m] = self.loan[donor][m]      # spread within a language: shared, not borrowed
            else:
                self.loan[cid][m] = self.next_loan           # across a language boundary it is a loan
                self._log_loan(year, m, donor, cid, 1)
                self.next_loan += 1
        return "#" + "#".join(words) + "#"

    def _replace(self, g, cid, contact, year):
        words = self.lex[cid][1:-1].split("#")
        seen: dict[str, int] = {}
        for word in words:
            seen[word] = seen.get(word, 0) + 1
        weight = self._stability * (1.0 + T.HOMOPHONE_REPLACE_BOOST * np.array([seen[w] > 1 for w in words]))
        m = int(g.choice(self.M, p=weight / weight.sum()))
        traits = self.traits[cid]
        lex = self.lex[cid]
        vowel = P.commonest_vowel(lex)
        new, root, loan, donor = None, None, 0, None
        r = g.random()
        if r < T.LOAN_SHARE:
            lo, hi = contact["start"][cid], contact["start"][cid + 1]
            cand, ws = [], []
            for i in range(lo, hi):
                c = int(contact["b"][i])
                if c in self.lex and self.roots[c][m] != self.roots[cid][m]:
                    cand.append(c)
                    ws.append(float(contact["w"][i]) * max(float(self.c_speakers[c]), 1.0)
                              * (1.0 if self.c_species[c] == self.c_species[cid] else T.OTHER_SPECIES_LOANS))
            if cand:
                ws = np.array(ws)
                donor = cand[int(g.choice(len(cand), p=ws / ws.sum()))]
                allowed = P.lexicon_sounds(lex) & set(self.palettes[self.c_species[cid]])
                word = self.lex[donor][1:-1].split("#")[m]
                new = P.repair(P.adapt(word, allowed), vowel)
                root, loan = int(self.roots[donor][m]), self.next_loan
                self.next_loan += 1
        if new is None:
            if g.random() < T.COMPOUND_SHARE and self.meanings[m] not in SHORT:
                i, j = (int(v) for v in g.choice(self.M, 2, replace=False))
                new = self._compose(words[i], words[j], vowel, traits["head_first"])
                if new is not None and len(new) > T.COMPOUND_MAX:
                    new = P.repair(new[:T.COMPOUND_MAX], vowel)     # worn down at once, as compounds are
            if new is None or new in seen:
                low, high = T.SYLLABLES_SHORT if self.meanings[m] in SHORT else T.SYLLABLES_LONG
                new = P.coin(g, lex, traits, int(g.integers(low, high + 1)))
            root = self.next_root
            self.next_root += 1
        if new is None or not P.ok(new):
            return
        words[m] = new
        self.lex[cid] = "#" + "#".join(words) + "#"
        self.roots[cid][m] = root
        self.loan[cid][m] = loan
        if loan:
            self._log_loan(year, m, donor, cid, 0, loan)
        self._word_change(year, cid, m, root)

    def _word_change(self, year, cid, m, root):
        x = self.next_change                     # the new word may spread to neighbours like a sound change
        self.next_change += 1
        self.changes[x] = {"rule": {"k": "word", "m": m, "root": int(root), "t": "word"}, "born": year,
                           "origin": cid}
        self.adopted[cid].add(x)

    def _log_loan(self, year, m, donor, cid, kind, event=None):
        self.loan_log.append((year, m, self.c_lang[donor], self.c_lang[cid], donor, cid, kind,
                              self.next_loan if event is None else event))

    # ── seafaring ──
    def set_crossable(self, crossable) -> None:
        """Which of the world's edges people can cross (bool per edge, from seafaring), or None: all of them. An
        edge nobody crosses neither keeps communities together nor carries contact, so an uncrossed strait
        separates tongues. None gives results bit for bit as without seafaring."""
        self.crossable = None if crossable is None else np.array(crossable, bool)
        if self.crossable is None:
            self._weight, self._easy = self._weight_all, self._easy_all
        else:
            self._weight = np.where(self.crossable, self._weight_all, 0.0)
            self._easy = self._easy_all & self.crossable

    # ── long-range contacts ──
    def set_contacts(self, contacts) -> None:
        """Replace the standing long-range contacts: (from community, to community, strength 0 … 1); the `to`
        community borrows words from the `from` one at each heavy step (pass both directions for two-way trade).
        Ids that are not whole numbers ≥ 0, or strengths that are not positive, are dropped; a pair given twice keeps
        its strongest; ids of communities that are dead (or die later) are ignored when borrowing. An empty list ends
        all long-range contact."""
        kept: dict[tuple, float] = {}
        for item in contacts or ():
            try:
                f, t, w = item
                f, t, w = int(f), int(t), float(w)
            except (TypeError, ValueError):
                continue
            if f >= 0 and t >= 0 and f != t and math.isfinite(w) and w > 0:
                kept[f, t] = max(kept.get((f, t), 0.0), min(w, 1.0))
        self.trade = [(f, t, w) for (f, t), w in sorted(kept.items())]

    def _trade_loans(self, year):
        """Borrowing along the long-range contacts. Draws no chance at all when there are none."""
        if not self.trade:
            return
        for f, t, w in self.trade:
            if f not in self.lex or t not in self.lex:
                continue                                  # dead, not yet born, or never a community: ignored
            if self.c_lang[f] == self.c_lang[t]:
                continue                                  # one language: ordinary spread does this
            other = self.c_species[f] != self.c_species[t]
            rate = T.TRADE_RATE * w * (T.TRADE_OTHER_SPECIES if other else 1.0)
            chance = -np.expm1(-rate * self._trade_weight * (self.roots[f] != self.roots[t]))
            draw = rng.uniform(self.seed, "tongues/trade", year, np.arange(self.M), f * (1 << 24) + t)
            ms = np.flatnonzero(draw < chance)
            if ms.size == 0:
                continue
            lex = self.lex[t]
            words, given = lex[1:-1].split("#"), self._words_of(self.lex[f])
            allowed = P.lexicon_sounds(lex) & set(self.palettes[self.c_species[t]])
            vowel = P.commonest_vowel(lex)
            for m in ms.tolist():
                form = P.repair(P.adapt(given[m], allowed), vowel)
                if form is None or not P.ok(form):
                    continue
                words[m] = form
                self.roots[t][m] = self.roots[f][m]
                self.loan[t][m] = self.next_loan
                self._log_loan(year, m, f, t, 2)
                self.next_loan += 1
                self._word_change(year, t, m, int(self.roots[f][m]))
            self.lex[t] = "#" + "#".join(words) + "#"

    @staticmethod
    def _compose(a: str, b: str, vowel: int, head_first: bool, longest: int = T.MAX_WORD) -> str | None:
        first, second = (b, a) if head_first else (a, b)
        for form in (first + second, first + P.CH[vowel] + second):
            if P.ok(form, longest):
                return form
        return P.repair(first + second, vowel, longest)

    # ── languages ──
    def intelligibility(self, pairs: list[tuple[int, int]], lexes=None) -> np.ndarray:
        """How well each pair of communities (or of (lex, roots, …) tuples when `lexes` gives them) understand each
        other, 0 … 1: the mean over meanings of the likeness of words of one root, 0 for words of different roots.
        Loanwords count: a borrowed word is understood as well as an inherited one."""
        get = lexes or (lambda c: (self.lex[c], self.roots[c]))
        out = np.zeros(len(pairs))
        wa, wb, owner = [], [], []
        cache = self._intel_cache if lexes is None else {}
        known = self._word_distance
        fresh, todo = {}, []
        for k, (x, y) in enumerate(pairs):
            lx, rx = get(x)[:2]
            ly, ry = get(y)[:2]
            key = (lx, ly, rx.tobytes(), ry.tobytes())
            if key in cache:
                out[k] = cache[key]
                fresh[key] = cache[key]
                continue
            todo.append((k, key))
            xs, ys = self._words_of(lx), self._words_of(ly)
            cognate = rx == ry
            alike = np.fromiter(map(str.__eq__, xs, ys), bool, len(xs))
            out[k] = np.count_nonzero(cognate & alike)
            for m in np.flatnonzero(cognate & ~alike).tolist():
                wa.append(xs[m])
                wb.append(ys[m])
                owner.append(k)
        if wa:
            d = np.array([known.get((p, q), -1) for p, q in zip(wa, wb)], np.int64)
            missing = np.flatnonzero(d < 0)
            if missing.size:
                ma = [wa[i] for i in missing.tolist()]
                mb = [wb[i] for i in missing.tolist()]
                computed = edit_distance(ma, mb)
                d[missing] = computed
                if len(known) > T.WORD_DISTANCE_CACHE:
                    known.clear()
                known.update(zip(zip(ma, mb), computed.tolist()))
            longest = np.maximum(list(map(len, wa)), list(map(len, wb)))
            sim = np.maximum(0.0, 1.0 - T.SIMILARITY_SLOPE * (d / P.DIST_STEPS) / longest)
            out += np.bincount(np.array(owner), weights=sim, minlength=len(pairs))
        for k, key in todo:
            out[k] /= self.M
            fresh[key] = out[k]
        if lexes is None:
            self._intel_cache = fresh if len(pairs) > 50 else {**cache, **fresh}
        return out

    def _words_of(self, lex: str) -> list[str]:
        """A lexicon's words, remembered between calls."""
        found = self._lexicon_words.get(lex)
        if found is None:
            found = self._lexicon_words[lex] = lex[1:-1].split("#")
        return found

    def _languages(self, year, contact):
        living = sorted(self.lex)
        members: dict[int, list] = {}
        for c in living:
            members.setdefault(self.c_lang[c], []).append(c)
        spk = self.c_speakers
        pairs = []
        for lid, cs in sorted(members.items()):
            if self.l_anchor[lid] not in self.lex or self.c_lang[self.l_anchor[lid]] != lid:
                self.l_anchor[lid] = max(cs, key=lambda c: (spk[c], -c))
        # succession: a language whose core no longer understands the language as it was at its birth has become
        # a new language (as Old English became Middle English); the old one ends, the new one is its child
        olds = [lid for lid in sorted(members) if lid in self.l_origin_roots]
        table = {}
        for lid in olds:
            table[("now", lid)] = (self.lex[self.l_anchor[lid]], self.roots[self.l_anchor[lid]])
            table[("then", lid)] = (self.l_origin[lid], self.l_origin_roots[lid])
        values = self.intelligibility([(("now", lid), ("then", lid)) for lid in olds], lambda k: table[k])
        for lid, value in zip(olds, values.tolist()):
            if value < T.INTELLIGIBLE - T.HYSTERESIS:
                anchor = self.l_anchor[lid]
                new = self._new_language(lid, year, self.l_species[lid], anchor, self.lex[anchor])
                for c in members[lid]:
                    self.c_lang[c] = new
                members[new] = members.pop(lid)
                self.l_snapshot[lid] = (self.lex[anchor], self.roots[anchor].copy(), self.loan[anchor].copy())
                self.l_died[lid] = year
        for lid, cs in sorted(members.items()):
            pairs += [(self.l_anchor[lid], c) for c in cs if c != self.l_anchor[lid]]
        score = self.intelligibility(pairs)
        leavers: dict[int, list] = {}
        for (anchor, c), value in zip(pairs, score.tolist()):
            if value < T.INTELLIGIBLE - T.HYSTERESIS:
                leavers.setdefault(self.c_lang[c], []).append(c)
        for lid in sorted(leavers):
            rest = sorted(leavers[lid], key=lambda c: (-spk[c], c))
            # first, a neighbouring language the leaver understands
            tries = []
            for c in rest:
                lo, hi = contact["start"][c], contact["start"][c + 1]
                langs = sorted({self.c_lang[int(b)] for b, same in zip(contact["b"][lo:hi], contact["same"][lo:hi])
                                if same and int(b) in self.lex} - {lid, -1})
                tries += [(c, other) for other in langs if self.l_died[other] < 0]
            if tries:
                values = self.intelligibility([(c, self.l_anchor[o]) for c, o in tries])
                best: dict[int, tuple] = {}
                for (c, other), v in zip(tries, values.tolist()):
                    if v >= T.INTELLIGIBLE and (c not in best or v > best[c][0]):
                        best[c] = (v, other)
                for c, (_, other) in best.items():
                    self.c_lang[c] = other
                rest = [c for c in rest if c not in best]
            while rest:
                anchor = rest[0]
                new = self._new_language(lid, year, self.c_species[anchor], anchor, self.lex[anchor])
                self.c_lang[anchor] = new
                others = rest[1:]
                values = self.intelligibility([(anchor, c) for c in others])
                join = [c for c, v in zip(others, values.tolist()) if v >= T.INTELLIGIBLE]
                for c in join:
                    self.c_lang[c] = new
                rest = [c for c in others if c not in join]
        speakers: dict[int, float] = {}
        for c in living:
            speakers[self.c_lang[c]] = speakers.get(self.c_lang[c], 0.0) + float(spk[c])
        for lid in range(len(self.l_name)):
            if self.l_died[lid] >= 0:
                continue
            if lid in speakers:
                self.l_speakers[lid] = speakers[lid]
            else:                                    # its last communities now speak another language
                anchor = self.l_anchor[lid]
                if anchor in self.lex:
                    self.l_snapshot[lid] = (self.lex[anchor], self.roots[anchor].copy(), self.loan[anchor].copy())
                self.l_died[lid] = year

    # ── place names ──
    def _name_new_cells(self, year, comm):
        live = comm >= 0
        gone = np.argwhere(self.had & ~live)
        for s, r in gone.tolist():
            n = int(self.name_of[s, r])
            if n >= 0:
                self.n_dormant[n] = year
        for s, r in np.argwhere(live & ~self.had).tolist():
            self._name_cell(s, r, int(comm[s, r]), year, comm)
        self.had = live

    def _name_cell(self, s, r, cid, year, comm):
        lex = self.lex[cid]
        allowed = P.lexicon_sounds(lex)
        vowel = P.commonest_vowel(lex)
        n = int(self.name_of[s, r])
        if n >= 0 and self.n_dormant[n] >= 0 and year - self.n_dormant[n] <= T.NAME_MEMORY_YEARS:
            self.n_form[n] = P.repair(P.adapt(self.n_form[n], allowed), vowel, MAX_NAME) or self.n_form[n]
            self.n_dormant[n] = -1
            return
        for t in range(self.S):
            m = int(self.name_of[t, r])
            if t != s and comm[t, r] >= 0 and m >= 0 and self.n_dormant[m] < 0:
                form = P.repair(P.adapt(self.n_form[m], allowed), vowel, MAX_NAME)
                if form is not None:
                    self._add_name(s, r, form, self.n_meaning[m], self.n_given[m], self.n_lang[m], self.n_original[m])
                    return
        g = rng.generator(self.seed, "tongues/name", year, s * self.L + r)
        marks = int(self.land_marks[r])
        offered = [key for f, key in enumerate(FEATURES) if marks >> f & 1]
        weights = np.array([0.3 if key == "plain" else 1.0 for key in offered])
        feature = offered[int(g.choice(len(offered), p=weights / weights.sum()))]
        nouns = FEATURE_NOUNS[feature]
        noun = nouns[int(g.integers(len(nouns)))]
        words = lex[1:-1].split("#")
        roll = g.random()
        if roll < 0.55:
            mod = ADJECTIVES[int(g.integers(len(ADJECTIVES)))]
        elif roll < 0.85:
            mod = NOUN_MODIFIERS[int(g.integers(len(NOUN_MODIFIERS)))]
        else:
            mod = None
        if mod is None:
            form, meaning = words[self._at[noun]], noun
        else:
            form = self._compose(words[self._at[mod]], words[self._at[noun]], vowel, self.traits[cid]["head_first"],
                                 MAX_NAME) or words[self._at[noun]]
            meaning = f"{mod} {noun}"
            if len(form) > T.NAME_COINED_MAX:                   # long compounds are shortened as they are coined
                form = P.repair(form[:T.NAME_COINED_MAX], vowel, MAX_NAME) or words[self._at[noun]]
        self._add_name(s, r, form, meaning, year, self.c_lang[cid], form)

    def _add_name(self, s, r, form, meaning, given, lang, original):
        self.name_of[s, r] = len(self.n_form)
        self.n_form.append(form)
        self.n_meaning.append(sys.intern(meaning))
        self.n_given.append(int(given))
        self.n_lang.append(int(lang))
        self.n_original.append(original)
        self.n_dormant.append(-1)

    def _rename(self, applied, comm):
        for cid, rules in applied.items():
            if cid not in self.lex:
                continue
            s = self.c_species[cid]
            rows = self._rows_cache.get(cid)
            if rows is None:
                continue
            ids = self.name_of[s, rows]
            ids = ids[ids >= 0].tolist()
            if not ids:
                continue
            lex = "#" + "#".join(self.n_form[n] for n in ids) + "#"
            for compiled in rules:
                lex = P.apply(compiled, lex, MAX_NAME)
            for n, form in zip(ids, lex[1:-1].split("#")):
                self.n_form[n] = form

    # ── questions ──
    def language_of(self) -> np.ndarray:
        out = np.array(self.c_lang, np.int32)
        dead = np.array(self.c_died, np.int64) >= 0
        out[dead] = -1
        return out

    def family(self, lid: int) -> int:
        while self.l_parent[lid] >= 0:
            lid = self.l_parent[lid]
        return lid

    def languages(self) -> list[dict]:
        counts: dict[int, int] = {}
        for c in self.lex:
            counts[self.c_lang[c]] = counts.get(self.c_lang[c], 0) + 1
        return [{"id": lid, "name": self.l_name[lid], "species": self.l_species[lid],
                 "speakers": round(self.l_speakers[lid]), "family": self.family(lid),
                 "communities": counts.get(lid, 0), "since": self.l_born[lid]}
                for lid in range(len(self.l_name)) if self.l_died[lid] < 0]

    def tree(self) -> list[dict]:
        return [{"id": lid, "name": self.l_name[lid], "parent": self.l_parent[lid] if self.l_parent[lid] >= 0 else None,
                 "born": self.l_born[lid], "died": self.l_died[lid] if self.l_died[lid] >= 0 else None,
                 "species": self.l_species[lid], "speakers": round(self.l_speakers[lid])}
                for lid in range(len(self.l_name))]

    def _language_lexicon(self, lid: int) -> tuple[str, np.ndarray, np.ndarray]:
        """(words, roots, borrowing events) of a language as spoken now, or as last spoken."""
        if not 0 <= lid < len(self.l_name):
            raise ValueError("no such language")
        anchor = self.l_anchor[lid]
        if self.l_died[lid] < 0 and anchor in self.lex:
            return self.lex[anchor], self.roots[anchor], self.loan[anchor]
        return self.l_snapshot[lid]

    def words(self, language: int, meanings: list[str] | None = None, at_birth: bool = False) -> list[str]:
        lex = self.l_origin[language] if at_birth and language in self.l_origin else self._language_lexicon(language)[0]
        words = lex[1:-1].split("#")
        if meanings is None:
            return [P.spell(w) for w in words]
        unknown = [m for m in meanings if m not in self._at]
        if unknown:
            raise ValueError(f"unknown meaning {unknown[0]!r}")
        return [P.spell(words[self._at[m]]) for m in meanings]

    def compare(self, a: int, b: int) -> dict:
        """shared: share of meanings both express with a word inherited from a common ancestor (same root, and
        neither borrowed it since they parted; a loan taken before the split counts as inherited).
        borrowed: share of meanings with words of one root whose likeness comes from a loan.
        intelligibility: 0 … 1, counting loans too, since a borrowed word is understood."""
        la, lb = self._language_lexicon(a), self._language_lexicon(b)
        table = {0: la, 1: lb}
        root = la[1] == lb[1]
        inherited = root & (la[2] == lb[2])
        intel = float(self.intelligibility([(0, 1)], lambda k: table[k])[0])
        return {"shared": round(float(inherited.mean()), 3), "borrowed": round(float((root & ~inherited).mean()), 3),
                "intelligibility": round(intel, 3)}

    LOAN_KINDS = ("neighbour", "spread", "trade")   # replaced by a neighbour's word; a neighbour's new word taken
                                                    # up across a language boundary; along a long-range contact

    def loans(self, kind: str | None = None, since: int | None = None) -> list[dict]:
        """Every word borrowed between languages (optionally only one kind, or since a year), in order:
        {year, meaning, from, into (language ids), from_comm, into_comm, kind}."""
        want = None if kind is None else self.LOAN_KINDS.index(kind)
        return [{"year": y, "meaning": self.meanings[m], "from": a, "into": b, "from_comm": fc, "into_comm": tc,
                 "kind": self.LOAN_KINDS[k]}
                for y, m, a, b, fc, tc, k, _ in self.loan_log
                if (want is None or k == want) and (since is None or y >= since)]

    def loans_between(self, a: int, b: int, kind: str | None = None, since: int | None = None) -> dict:
        """Words language `b` borrowed from language `a` (optionally only one kind, or since a year).
        taken: how many borrowings from a into b were logged; held: how many of b's words today (its last words, if
        it is dead) came by a borrowing from a, into b or into one of its forebears; meanings: those meanings."""
        want = None if kind is None else self.LOAN_KINDS.index(kind)
        rows = [(z, e) for y, m, x, z, _, _, k, e in self.loan_log
                if x == a and (want is None or k == want) and (since is None or y >= since)]
        events = {e for _, e in rows}
        _, _, loan = self._language_lexicon(b)
        held = [self.meanings[m] for m in range(self.M) if int(loan[m]) in events]
        return {"taken": sum(1 for z, _ in rows if z == b), "held": len(held), "meanings": held}

    def place_name(self, species: int, row: int) -> dict | None:
        n = int(self.name_of[species, row])
        if n < 0 or self.n_dormant[n] >= 0:
            return None
        lang = self.n_lang[n]
        return {"name": P.spell(self.n_form[n]).capitalize(), "meaning": self.n_meaning[n],
                "given": self.n_given[n], "language": self.l_name[lang] if lang >= 0 else None,
                "original": P.spell(self.n_original[n]).capitalize()}

    # ── saving ──
    # Words are saved as bytes (one per sound) and IDs as int32, about half the size of the live objects; load()
    # restores exactly the same strings and int64 arrays.
    @staticmethod
    def _pack(text: str) -> bytes:
        return text.encode("latin-1")

    @staticmethod
    def _unpack(data: bytes) -> str:
        return data.decode("latin-1")

    @staticmethod
    def _sparse(a: np.ndarray) -> tuple:
        at = np.flatnonzero(a)
        return at.astype(np.int16), a[at].astype(np.int32)

    def _dense(self, pair) -> np.ndarray:
        out = np.zeros(self.M, np.int64)
        out[np.asarray(pair[0], np.int64)] = pair[1]
        return out

    def state(self) -> dict:
        pack, i32, sparse = self._pack, (lambda a: np.array(a, np.int32)), self._sparse
        return copy.deepcopy({
            "year": self.year, "next_root": self.next_root, "next_change": self.next_change,
            "next_loan": self.next_loan,
            "trade": np.array(self.trade, np.float64).reshape(-1, 3),
            "loan_log": np.array(self.loan_log, np.int32).reshape(-1, 8),
            "c_species": self.c_species, "c_parent": self.c_parent, "c_born": self.c_born, "c_died": self.c_died,
            "c_lang": self.c_lang, "c_cells": self.c_cells, "c_area": self.c_area, "c_speakers": self.c_speakers,
            "lex": {c: pack(v) for c, v in self.lex.items()},
            "roots": {c: i32(v) for c, v in self.roots.items()},
            "loan": {c: sparse(v) for c, v in self.loan.items()},
            "adopted": {c: sorted(v) for c, v in self.adopted.items()}, "traits": self.traits,
            "changes": self.changes, "change_log": self.change_log,
            "l_name": self.l_name, "l_parent": self.l_parent, "l_born": self.l_born, "l_died": self.l_died,
            "l_species": self.l_species, "l_speakers": self.l_speakers, "l_anchor": self.l_anchor,
            "l_snapshot": {l: (pack(v[0]), i32(v[1]), sparse(v[2])) for l, v in self.l_snapshot.items()},
            "l_origin": {l: pack(v) for l, v in self.l_origin.items()},
            "l_origin_roots": {l: i32(v) for l, v in self.l_origin_roots.items()},
            "name_of": self.name_of, "n_form": [pack(v) for v in self.n_form], "n_meaning": self.n_meaning,
            "n_given": self.n_given, "n_lang": self.n_lang, "n_original": [pack(v) for v in self.n_original],
            "n_dormant": self.n_dormant, "had": self.had,
            **({} if self.crossable is None else {"crossable": self.crossable}),
        })

    def load(self, state: dict) -> None:
        state = copy.deepcopy(state)
        self._reset()
        unpack, i64 = self._unpack, (lambda a: np.array(a, np.int64))
        convert = {
            "lex": lambda d: {c: unpack(v) for c, v in d.items()},
            "roots": lambda d: {c: i64(v) for c, v in d.items()},
            "loan": lambda d: {c: self._dense(v) for c, v in d.items()},
            "adopted": lambda d: {c: set(v) for c, v in d.items()},
            "l_snapshot": lambda d: {l: (unpack(v[0]), i64(v[1]), self._dense(v[2])) for l, v in d.items()},
            "l_origin": lambda d: {l: unpack(v) for l, v in d.items()},
            "l_origin_roots": lambda d: {l: i64(v) for l, v in d.items()},
            "n_form": lambda v: [unpack(x) for x in v],
            "n_original": lambda v: [unpack(x) for x in v],
            "trade": lambda a: [(int(f), int(t), float(w)) for f, t, w in np.asarray(a).tolist()],
            "loan_log": lambda a: [tuple(int(v) for v in row) for row in np.asarray(a).tolist()],
        }
        crossable = state.pop("crossable", None)
        for key, value in state.items():
            setattr(self, key, convert[key](value) if key in convert else value)
        self.set_crossable(crossable)
