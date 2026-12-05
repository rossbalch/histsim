"""Words for the wider meanings (vocabulary.py), worked out from the recorded history when they are asked for.

The simulation carries only the basic meanings. A wider word is rebuilt as that history would have shaped it:

- it starts in the founding speech of its family, coined in that speech's style (or, for some meanings, compounded);
- it goes through every sound change the language's core community went through, in order, so related languages show
  the same regular correspondences as their basic words;
- now and then it is replaced, at about the pace basic words are and faster for things that travel: borrowed from a
  community this language is recorded as borrowing from, compounded from other words, or coined anew. These turns are
  keyed to the language they happen in, so its daughters share those made before they parted.

- where two words have come to be written alike, the later one in the list is told apart by joining it to a basic word
  for its kind of thing (as an animal's "bear" might become "beast-bear").

Read only: nothing here changes the history, and the same history gives the same words. A wider word does not itself
act on the simulation (it names no town and counts nothing towards one language understanding another).
"""

from __future__ import annotations

from bisect import bisect_right

from . import rng
from . import tongues_found as F
from . import tongues_sounds as P
from . import tongues_tuning as T
from . import vocabulary as V

DONOR_DEPTH = 2             # a borrowed word's own earlier borrowings are followed this far
PLAIN_TRAITS = {"coda": 0.3, "cluster": 0.1}      # syllable habits of words coined for invented founding speech


def of(t) -> "Wider":
    """The wider vocabulary of a history as it stands (kept until the history moves on)."""
    stamp = (t.year, len(t.h_prev), len(t.loan_log), len(t.l_name))
    if t._wider is None or t._wider[0] != stamp:
        t._wider = (stamp, Wider(t))
    return t._wider[1]


class Wider:
    def __init__(self, t):
        self.t = t
        self._loans: dict = {}               # into language → [(year, from language, from community)], in order
        for year, _, source, into, donor, _, _, _ in t.loan_log:
            self._loans.setdefault(int(into), []).append((int(year), int(source), int(donor)))
        for rows in self._loans.values():
            rows.sort()
        self._chains: dict = {}
        self._compiled: dict = {}
        self._made: dict = {}
        self._spoken: dict = {}              # language → {meaning: (sounds, where from)}

    def word(self, lid: int, meaning: str) -> tuple[str, tuple]:
        """(sounds, where from) of a wider meaning in a language, as spoken now or last. Where from is
        ("old",), ("new", year), ("compound", year, parts), ("loan", year, giving language) or ("told apart", how it
        came before, the basic meaning added)."""
        return self.lexicon(lid)[meaning]

    def lexicon(self, lid: int) -> dict:
        """Every wider meaning of a language, no two written alike (nor like a basic word) where that can be helped."""
        if lid not in self._spoken:
            t = self.t
            until = t.l_died[lid] if t.l_died[lid] >= 0 else t.year
            basic, lex, f, _ = t._language_parts(lid)
            speech = self._speech(self._lineage(lid))
            written = lambda w: F.spell(w, t._scheme(f))
            taken = {written(w) for w in basic}
            out = {}
            for k, meaning in enumerate(V.WIDER):
                word, how = self._word(lid, t.l_anchor[lid], until, k, 0)
                if written(word) in taken:
                    word, how = self._part_from(speech, lex, basic, meaning, k, lid, word, how, taken, written)
                taken.add(written(word))
                out[meaning] = (word, how)
            self._spoken[lid] = out
        return self._spoken[lid]

    def _part_from(self, speech, lex, basic, meaning, k, lid, word, how, taken, written) -> tuple[str, tuple]:
        """Another way to say a word that sounds like one already there."""
        t = self.t
        tell = V.TELLS[meaning]
        mark = basic[t._at[tell]]
        vowel = self._vowel(speech, lex)
        for pair in ((mark, word), (word, mark)):
            whole = pair[0] + pair[1]
            for form in (whole, pair[0] + P.CH[vowel] + pair[1], P.repair(whole, vowel, T.MAX_WORD, speech["bad"])):
                if form and P.ok(form, T.MAX_WORD, speech["bad"]) and written(form) not in taken:
                    return form, ("told apart", how, tell)
        g = rng.generator(t.seed, "tongues/wider/apart", V.KEY[meaning], speech["proto"])
        for _ in range(20):
            new = self._coin(g, speech, lex, V.PART_OF_WIDER[meaning])
            if new and written(new) not in taken:
                return new, ("new", t.l_born[lid])
        return word, how                                     # (left sounding alike, as some words are)

    # ── the parts of a history ──
    def _lineage(self, lid: int) -> list[int]:
        out = [lid]
        while self.t.l_parent[out[-1]] >= 0:
            out.append(self.t.l_parent[out[-1]])
        return out[::-1]

    def _changes(self, comm: int, until: int) -> list[tuple[int, int]]:
        if comm < 0:
            return []
        if comm not in self._chains:
            self._chains[comm] = self.t.changes_of(comm, self.t.year)
        chain = self._chains[comm]
        return chain[:bisect_right(chain, (until, 1 << 60))]

    def _apply(self, x: int, word: str, bad) -> str:
        if x not in self._compiled:
            self._compiled[x] = P.compile_rule(self.t.rules[x])
        return P.apply(self._compiled[x], "#" + word + "#", T.MAX_WORD, bad)[1:-1]

    def _speech(self, chain: list[int]) -> dict:
        """What decides how words are made in a family: its founding words, foundation, vowel and word order."""
        t = self.t
        first = next((x for x in chain if x in t.l_origin_roots), chain[-1])
        f = t.l_found[first]
        sounds = P.lexicon_sounds(t.l_origin[first])
        proto = int(t.l_origin_roots[first][0]) // t.M if first in t.l_origin_roots else first
        fd = t.foundations[f] if f >= 0 else None
        head_first = bool(fd.style["head_first"]) if fd else bool(rng.uniform(t.seed, "tongues/wider/order", 0, proto) < 0.5)
        return {"f": f, "fd": fd, "first": first, "proto": proto, "sounds": sounds, "head_first": head_first,
                "bad": fd.bad if fd else F.PLAIN}

    def _vowel(self, speech: dict, lex: str) -> int:
        fd = speech["fd"]
        if fd and P.CH[fd.epenthetic] in lex:
            return fd.epenthetic
        return P.commonest_vowel(lex)

    def _coin(self, g, speech: dict, lex: str, pos: str) -> str | None:
        """A new root that can be said with the sounds of `lex`."""
        if speech["fd"]:
            word = speech["fd"].draw(g, pos, *T.WIDER_LENGTH, 30)
        else:
            word = P.coin(g, lex, PLAIN_TRAITS, int(g.integers(2, 5)))
        if word is None:
            word = P.coin(g, lex, PLAIN_TRAITS, 2)
        return P.repair(P.adapt(word, P.lexicon_sounds(lex)), self._vowel(speech, lex), T.MAX_WORD, speech["bad"])

    def _join(self, speech: dict, parts: list[str], lex: str) -> str | None:
        t = self.t
        vowel = self._vowel(speech, lex)
        new = t._compose(parts[0], parts[1], vowel, speech["head_first"], T.MAX_WORD, speech["bad"])
        if new is not None and len(new) > T.COMPOUND_MAX + 1:
            new = P.repair(new[:T.COMPOUND_MAX + 1], vowel, T.MAX_WORD, speech["bad"])
        return new

    def _part(self, lid: int, comm: int, until: int, meaning: str, then: int, depth: int) -> str:
        """The word for one part of a compound made in language `then` of the lineage of `lid`."""
        t = self.t
        if meaning in V.INDEX:
            return self._word(lid, comm, until, V.INDEX[meaning], depth)[0]
        lex = t.l_origin[then]                                    # a basic word, as the language had it at its birth
        return lex[1:-1].split("#")[t._at[meaning]]

    # ── one word through its history ──
    def _turns(self, chain: list[int], until: int, k: int, travels: bool) -> list[tuple]:
        """(year, language it happened in, four chances) of every replacement of meaning k along a lineage."""
        t = self.t
        out = []
        for i, lid in enumerate(chain):
            end = t.l_born[chain[i + 1]] if i + 1 < len(chain) else until + 1
            species = t.l_species[lid]
            boost = T.FOUND_REPLACE_BOOST if t.l_found[lid] >= 0 else 1.0
            rate = (T.REPLACE_PER_WORD_GENERATION * boost * t.change_rate / t.generation[species]
                    * (T.WIDER_TRAVELS if travels else T.WIDER_STAYS))
            if rate <= 0 or end <= t.l_born[lid]:
                continue
            g = rng.generator(t.seed, "tongues/wider/turn", V.KEY[V.WIDER[k]], lid)
            year = float(t.l_born[lid])
            while True:
                year += float(g.exponential(1.0 / rate))
                chances = g.random(4)
                if year >= end:
                    break
                out.append((int(year), lid, chances))
        return out

    def _word(self, lid: int, comm: int, until: int, k: int, depth: int) -> tuple[str, tuple]:
        key = (lid, comm, until, k, depth)
        if key in self._made:
            return self._made[key]
        t = self.t
        meaning, pos, travels, recipe = V.CONCEPTS[k]
        pos = "N" if pos == "F" else pos
        chain = self._lineage(lid)
        speech = self._speech(chain)
        founding = t.l_origin[speech["first"]]
        g = rng.generator(t.seed, "tongues/wider/proto", V.KEY[meaning], speech["proto"])
        word, how = None, ("old",)
        if recipe and g.random() < T.WIDER_COMPOUND:
            parts = [self._part(speech["first"], -1, 0, p, speech["first"], depth) for p in recipe]
            word, how = self._join(speech, parts, founding), ("compound", 0, recipe)
        if word is None:
            word, how = self._coin(g, speech, founding, pos) or founding[1:-1].split("#")[0], ("old",)

        changes = self._changes(comm, until)
        done = 0
        for year, where, u in self._turns(chain, until, k, travels):
            while done < len(changes) and changes[done][0] <= year:
                word = self._apply(changes[done][1], word, speech["bad"])
                done += 1
            lex = t.l_origin[where]
            new, source = None, None
            loans = self._loans.get(where, [])
            have = bisect_right(loans, (year, 1 << 60))
            if have and u[0] < (T.WIDER_LOANS_TRAVELS if travels else T.LOAN_SHARE):
                when, giving, donor = loans[int(u[1] * have)]
                if depth < DONOR_DEPTH:
                    given = self._word(giving, donor, when, k, depth + 1)[0]
                    new = P.repair(P.adapt(given, P.lexicon_sounds(lex)), self._vowel(speech, lex), T.MAX_WORD,
                                   speech["bad"])
                    source = ("loan", year, giving)
            if new is None:
                g = rng.generator(t.seed, "tongues/wider/new", k, int(u[3] * (1 << 52)))
                if recipe and u[2] < T.WIDER_COMPOUND:
                    parts = [self._part(where, comm, year, p, where, depth) for p in recipe]
                    new, source = self._join(speech, parts, lex), ("compound", year, recipe)
                if new is None or new == word:
                    new, source = self._coin(g, speech, lex, pos), ("new", year)
            if new is not None:
                word, how = new, source
        for _, x in changes[done:]:
            word = self._apply(x, word, speech["bad"])
        self._made[key] = (word, how)
        return word, how
