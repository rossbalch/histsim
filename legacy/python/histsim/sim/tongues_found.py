"""Language foundations: founding languages that sound like real ones (docs/archive/tuning-design.md, Part L).

A foundation is a real language's sound style, taken from word lists by `tools/build_foundations.py` into
`foundations.json`: which sounds it has and how often, which sound follows which two (apart for nouns, verbs,
adjectives and the small words), how long its words are, which consonants may meet at the start, inside and at the
end of a word, and its common noun endings. Words are coined from that model, so they sound like the language but are
new; no coined word is written as a real word of any source, nor too like one (the real words are kept only as a
lossy filter of rough keys, which cannot be read back; see `spelt_real`), and none is rude (`rude`).

What a foundation also decides (hand-set here, in STYLE):
- **spelling**: a language is written in the fashion of the foundation it descends from (French-fashion, Russian
  transliterated, Japanese in Hepburn …), whatever its sounds have become; borrowed words and names are respelled by
  their new owners, because spelling follows the speakers, not the word;
- **sound change**: which kinds of change its descendants lean to (French nasal vowels, Russian soft consonants …),
  on top of the shared templates; the consonant meetings it allows hold for its descendants too, so Japanese stays
  open-syllabled and Swahili keeps its vowel endings however its sounds move;
- **names**: compounds in its order, the sound that links them, and how personal names are built.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import unicodedata
from pathlib import Path

import numpy as np

from . import tongues_sounds as P

PATH = Path(__file__).resolve().parents[4] / "core" / "data" / "foundations.json"
NAMES = ("english", "german", "french", "latin", "russian", "swahili", "japanese", "polynesian", "mayan", "elvish",
         "sylvan",
         "arabic", "norse", "greek", "turkish", "hindi", "mandarin", "spanish")
# Foundations added after the first eight. Their real words are kept in a second filter that only their own lineages
# consult, so that adding them changed no word of a history founded on the first eight.
LATER = frozenset({"mayan", "elvish", "sylvan"})
# added after those; their words have a third filter, so that older histories stay as they were
MORE_LANGUAGES = frozenset({"arabic", "norse", "greek", "turkish", "hindi", "mandarin", "spanish"})
POS = ("N", "V", "A", "F")
BACKOFF = 1.5            # weight of the shorter context when a context of two sounds was seldom seen
START, END = "^", "$"

# ── what is decided by hand ──
# head_first: in a compound name the head word (field, river …) comes first. link: sounds put between the parts of a
# compound where they would otherwise meet badly. epenthetic: the vowel that breaks clusters it cannot say.
# person: shares of personal-name shapes (two stems, stem + ending, one word clipped); not_endings: noun endings
# from the data that do not make names. drift: weights of sound-change templates (multipliers; for the two that
# only foundations use, the weight itself).
STYLE = {
    "english": {"head_first": False, "link": "", "epenthetic": "@", "person": (0.5, 0.3, 0.2), "not_endings": ("@ u",),
                "drift": {"vowel": 1.4, "spirant": 0.6, "palatal": 0.7, "umlaut": 0.4}},
    "german": {"head_first": False, "link": "@", "epenthetic": "@", "person": (0.6, 0.25, 0.15),
               "not_endings": ("t @", "d @", "k @"),
               "drift": {"devoice": 2.0, "umlaut": 0.5, "voicing": 0.6, "nasalise": 0.0}},
    "french": {"head_first": True, "link": "", "epenthetic": "@", "person": (0.15, 0.55, 0.3), "not_endings": (),
               "drift": {"nasalise": 1.0, "apocope": 1.6, "final_c": 1.6, "syncope": 1.3, "palatal": 1.3}},
    "latin": {"head_first": True, "link": "i", "epenthetic": "i", "person": (0.15, 0.8, 0.05),
              "not_endings": ("u m", "l u m", "i u m", "t u m", "o o", "k s", "e e s", "l a"),
              "drift": {"rhotacism": 2.0, "vowel": 0.7, "monophthong": 1.5}},
    "russian": {"head_first": False, "link": "o", "epenthetic": "o", "person": (0.45, 0.45, 0.1),
                "not_endings": ("s tj", "i j @", "j @", "@", "ts @", "t @", "n @", "v @"),
                "drift": {"soften": 1.2, "palatal": 1.4, "devoice": 1.5, "vowel": 0.8, "apocope": 0.6}},
    "swahili": {"head_first": True, "link": "a", "epenthetic": "i", "person": (0.2, 0.5, 0.3), "not_endings": (),
                "drift": {"glide": 1.5, "final_c": 0.0, "apocope": 0.3, "syncope": 0.4, "voicing": 0.8}},
    "japanese": {"head_first": False, "link": "", "epenthetic": "u", "person": (0.55, 0.45, 0.0),
                 "not_endings": ("o o", "a n"),
                 "drift": {"palatal": 1.8, "voicing": 1.3, "syncope": 0.3, "apocope": 0.2, "final_c": 0.0}},
    "polynesian": {"head_first": True, "link": "", "epenthetic": "a", "person": (0.4, 0.2, 0.4), "not_endings": (),
                   "drift": {"debuccal": 1.6, "voicing": 0.3, "palatal": 0.4, "syncope": 0.2, "apocope": 0.2,
                             "final_c": 0.0}},
    # Q'eqchi' (checked against Tzotzil): closed syllables kept, vowels between consonants lost, h for older sounds
    "mayan": {"head_first": True, "link": "", "epenthetic": "a", "person": (0.35, 0.35, 0.3), "not_endings": (),
              "drift": {"final_c": 0.1, "apocope": 0.2, "syncope": 1.3, "voicing": 0.2, "debuccal": 1.3,
                        "palatal": 0.8}},
    # elvish: Finnish and Latin together, the way an invented high tongue of the forests might sound; soft changes
    "elvish": {"head_first": False, "link": "e", "epenthetic": "e", "person": (0.5, 0.4, 0.1), "not_endings": (),
               "drift": {"voicing": 1.3, "h_loss": 1.3, "devoice": 0.3, "final_c": 0.7, "palatal": 0.5}},
    # sylvan: Welsh, its consonants softening between vowels (lenition) and its endings worn away
    "sylvan": {"head_first": True, "link": "", "epenthetic": "@", "person": (0.4, 0.4, 0.2), "not_endings": (),
               "drift": {"voicing": 2.0, "spirant": 1.8, "apocope": 1.4, "umlaut": 1.3, "devoice": 0.3}},
    "arabic": {"head_first": True, "link": "a", "epenthetic": "a", "person": (0.2, 0.5, 0.3), "not_endings": (),
               "drift": {"vowel": 1.3, "syncope": 1.3, "umlaut": 0.5, "devoice": 0.4}},
    # norse: from Icelandic, the closest living tongue to Old Norse
    "norse": {"head_first": False, "link": "a", "epenthetic": "u", "person": (0.55, 0.4, 0.05), "not_endings": (),
              "drift": {"umlaut": 1.8, "spirant": 1.2, "syncope": 1.3, "devoice": 1.2}},
    "greek": {"head_first": False, "link": "o", "epenthetic": "o", "person": (0.4, 0.55, 0.05), "not_endings": (),
              "drift": {"palatal": 1.3, "spirant": 1.4, "vowel": 0.8, "voicing": 0.8}},
    "turkish": {"head_first": False, "link": "", "epenthetic": "ih", "person": (0.55, 0.35, 0.1), "not_endings": (),
                "drift": {"umlaut": 1.5, "voicing": 1.2, "syncope": 0.7, "debuccal": 0.7}},
    "hindi": {"head_first": False, "link": "a", "epenthetic": "@", "person": (0.35, 0.45, 0.2), "not_endings": (),
              "drift": {"apocope": 1.3, "voicing": 1.2}},
    # mandarin: without its tones, which the sound model has no place for
    "mandarin": {"head_first": False, "link": "", "epenthetic": "@", "person": (0.8, 0.0, 0.2), "not_endings": (),
                 "drift": {"palatal": 1.5, "final_c": 1.4, "syncope": 0.1, "apocope": 0.4, "voicing": 0.3}},
    "spanish": {"head_first": True, "link": "a", "epenthetic": "e", "person": (0.15, 0.75, 0.1), "not_endings": (),
                "drift": {"spirant": 1.5, "voicing": 1.3, "palatal": 1.2, "h_loss": 1.3}},
}
NAME_STEM = 5            # sounds at most in one part of a personal name


def _load() -> dict:
    return json.loads(PATH.read_text(encoding="utf-8"))


_DATA: dict | None = None
_CACHE: dict[str, "Foundation"] = {}
_SPELT: "Bloom | None" = None
_SPELT_LATER: "Bloom | None" = None
_SPELT_MORE: "Bloom | None" = None


def get(name: str) -> "Foundation":
    global _DATA
    if name not in _CACHE:
        if _DATA is None:
            _DATA = _load()["foundations"]
        if name not in _DATA:
            raise KeyError(name)
        _CACHE[name] = Foundation(name, _DATA[name])
    return _CACHE[name]


def _pairs(pairs) -> set[tuple[int, int]]:
    return {(P.SOUNDS[a], P.SOUNDS[b]) for a, b in (p.split() for p in pairs)}


class Foundation:
    def __init__(self, name: str, data: dict):
        self.name = name
        self.style = STYLE[name]
        self.share = {P.SOUNDS[t]: v for t, v in data["sounds"].items()}
        self.palette = sorted(self.share)
        self.alphabet = [P.CH[i] for i in self.palette] + [END]
        self._index = {c: k for k, c in enumerate(self.alphabet)}
        self.counts = {pos: data["next"].get(pos, {}) for pos in ("all",) + POS}
        self.lengths = {pos: {int(k): v for k, v in data["lengths"].get(pos, {}).items()} for pos in ("all",) + POS}
        self._vectors: dict = {}
        cons = [i for i in P.CONS]
        self.finals = {P.SOUNDS[t] for t in data["finals"]}
        first, inner = _pairs(data["initial_pairs"]), _pairs(data["inner_pairs"])
        bad_first = [(a, b) for a in cons for b in cons if (a, b) not in first]
        bad_inner = [(a, b) for a in cons for b in cons if (a, b) not in inner]
        bad_final = [c for c in cons if c not in self.finals]
        run = int(data["longest_cluster"])
        parts = [P._BAD.pattern, f"^(?:{P._pairs_pattern(bad_first)})", f"(?<=.)(?:{P._pairs_pattern(bad_inner)})",
                 f"[{P.C_CLASS}]{{{run + 1}}}"]
        if bad_final:
            parts.append(f"[{P.cls(bad_final)}]$")
        self.bad_re = re.compile("|".join(parts))
        self.bad = Guard(self.bad_re, name, self)   # what a word of its lineage may not be: unsayable, real or rude
        # coining is stricter than change: a new word also starts as the language's words start, and a cluster of
        # three at its start is two good starts overlapping
        initials = {P.SOUNDS[t] for t in data["initials"]}
        never = [i for i in P.VOWELS + P.CONS if i not in initials]
        more = [f"^[{P.C_CLASS}](?:{P._pairs_pattern(bad_first)})"] + ([f"^[{P.cls(never)}]"] if never else [])
        self.bad_coin = Guard(re.compile("|".join(parts + more)), name, self)
        self.epenthetic = P.SOUNDS[self.style["epenthetic"]]
        self.link = P.encode(self.style["link"].split())
        endings = [(P.encode(e.split()), n) for e, n in data["noun_endings"] if e not in self.style["not_endings"]]
        self.endings = [e for e, _ in endings]
        self.ending_weights = np.array([n for _, n in endings], float) ** 0.5
        self.ending_weights /= self.ending_weights.sum()
        self.ok_ = lambda w, longest=P.T.MAX_WORD: P.ok(w, longest, self.bad)

    # ── the model ──
    def _vector(self, pos: str, ctx: str) -> np.ndarray:
        """Chances of each next sound (and of the word ending) after two sounds, for a part of speech: that part's
        counts, backed off to all words, then to one sound of context, then to the sounds' shares."""
        key = (pos, ctx)
        v = self._vectors.get(key)
        if v is not None:
            return v
        if pos == "all" and len(ctx) == 0:
            v = np.array([self.share.get(P.CODE.get(c, -1), 0.0) for c in self.alphabet[:-1]] + [0.15])
            v = v / v.sum()
        elif pos == "all" and len(ctx) == 1:
            v = self._mix(self.counts["all"], ctx, self._vector("all", ""), one=True)
        elif pos == "all":
            v = self._mix(self.counts["all"], ctx, self._vector("all", ctx[1]))
        else:
            v = self._mix(self.counts[pos], ctx, self._vector("all", ctx))
        self._vectors[key] = v
        return v

    def _mix(self, table: dict, ctx: str, lower: np.ndarray, one: bool = False) -> np.ndarray:
        counts = np.zeros(len(self.alphabet))
        if one:
            for key, n in table.items():         # (built once per sound: the context of one sound is rare to need)
                if key[1] == ctx and key[2] in self._index:
                    counts[self._index[key[2]]] += n
        else:
            for c, k in self._index.items():
                counts[k] = table.get(ctx + c, 0)
        total = counts.sum()
        return (counts + BACKOFF * lower) / (total + BACKOFF)

    def draw(self, g, pos: str, lo: int, hi: int, tries: int = 60) -> str | None:
        """A new word of lo … hi sounds in this foundation's style, never one of its real words."""
        pos = pos if pos in self.counts and self.counts[pos] and pos != "F" else "all"   # (too few small words)
        best = None
        for _ in range(tries):
            ctx, out = START + START, []
            while len(out) <= hi:
                v = self._vector(pos, ctx)
                k = int(np.searchsorted(np.cumsum(v), g.random() * v.sum(), side="right"))
                c = self.alphabet[min(k, len(self.alphabet) - 1)]
                if c == END:
                    break
                out.append(c)
                ctx = ctx[1] + c
            w = "".join(out)
            if lo <= len(w) <= hi and P.ok(w, P.T.MAX_WORD, self.bad_coin):      # (the guard refuses real words)
                return w
            if best is None and len(w) >= lo and self.ok_(w[:hi]):
                best = w[:hi]
        return best

    def is_real(self, word: str) -> bool:
        """Written in this lineage's fashion, a real word of one of the sources, or too like one (see spelt_real)."""
        return spelt_real(spell(word, self.name), self.name)

    def score(self, word: str) -> float:
        """Mean log chance per sound of a word under this foundation's model (for telling foundations apart)."""
        ctx, total = START + START, 0.0
        for c in word + END:
            v = self._vector("all", ctx)
            k = self._index.get(c)
            total += np.log(v[k] if k is not None else 1e-4)
            ctx = ctx[1] + c
        return total / (len(word) + 1)

    # ── how like this foundation a whole lexicon sounds (fast: one table of every three-sound chance) ──
    _table = None

    def _build_table(self):
        n = P.NS + 2                                  # every sound, then the start and the end of a word
        start, end = P.NS, P.NS + 1
        code = lambda c: start if c == START else end if c == END else P.CODE[c]
        floor = np.log(1e-4)
        table = np.full((n, n, n), floor, np.float32)
        unigram = self._vector("all", "")
        known = [START] + self.alphabet[:-1]
        cols = np.array([code(c) for c in self.alphabet])
        for a in known:
            for b in known:
                if b == START and a != START:
                    continue
                v = self._vector("all", (a + b) if a != START or b != START else START + START)
                table[code(a), code(b), cols] = np.log(np.maximum(v, 1e-6))
        for b in known:                               # contexts with a sound the foundation lacks: one sound back
            if b != START:
                v = self._vector("all", b)
                for a in range(P.NS):
                    if P.CH[a] not in self._index:
                        table[a, code(b), cols] = np.log(np.maximum(v, 1e-6))
        for a in range(n):
            for b in range(P.NS):
                if P.CH[b] not in self._index:
                    table[a, b, cols] = np.log(np.maximum(unigram, 1e-6))
        self._table = table
        self._scores: dict = {}
        g = np.random.default_rng(0)
        sample = [w for w in (self.draw(g, "all", 2, 9) for _ in range(300)) if w]
        self.typical = self.lex_score("#" + "#".join(sample) + "#")

    def lex_score(self, lex: str) -> float:
        """Mean log chance per sound (and word end) of a joined lexicon under this foundation's model."""
        if self._table is None:
            self._build_table()
        got = self._scores.get(lex)
        if got is not None:
            return got
        if len(self._scores) > 50000:
            self._scores.clear()
        ids = np.frombuffer(lex.replace("#", "")[1:-2].encode("latin-1"), np.uint8).astype(np.int64)
        ids = np.where(ids == 2, P.NS, np.where(ids == 1, P.NS + 1, P.BYTE[ids]))
        keep = ids[2:] != P.NS
        tri = self._table[ids[:-2], ids[1:-1], ids[2:]]
        got = float(tri[keep].mean())
        self._scores[lex] = got
        return got

    def lengths_for(self, pos: str) -> tuple[np.ndarray, np.ndarray]:
        table = self.lengths.get(pos) or self.lengths["all"]
        ks = np.array(sorted(table))
        return ks, np.array([table[k] for k in ks], float)


# ── sound changes that foundations lean to ──

def t_nasalise(rng, pal, inv, vi, ci, lex):
    """V N > nasal V before a consonant or at the end (French)."""
    nasal_v = [v for v in pal if P.KIND[v] and P.D[v] == 1]
    nasals = [c for c in ci if c in P.NASALS]
    if not nasal_v or not nasals:
        return None
    pairs = [(k, n) for k, n in P._bigrams(lex, set(vi), set(nasals)) if P.D[P.CODE[k[0]]] == 0]
    if not pairs:
        return None
    pair = P._pick(rng, [k for k, _ in pairs], [n for _, n in pairs])
    v, n = P.CODE[pair[0]], P.CODE[pair[1]]
    target = min(nasal_v, key=lambda x: (P.DIST[v, x], x))
    right = P._ctx(P.CONS) if rng.random() < 0.6 else ["#"]
    return {"k": "seq", "from": [int(v), int(n)], "to": [int(target)], "L": [], "R": right}


def t_soften(rng, pal, inv, vi, ci, lex):
    """C > soft C before front vowels (Russian)."""
    m = {c: P._twin(pal, c, second=1) for c in ci if P.D[c] == 0}
    m = {c: t for c, t in m.items() if t is not None}
    if not m:
        return None
    if rng.random() < 0.5:
        keep = P._pick(rng, sorted(m))
        m = {keep: m[keep]}
    return P._sub(m, (), P._ctx(P.FRONT_V))


P._TEMPLATE_FUNCS["nasalise"] = t_nasalise
P._TEMPLATE_FUNCS["soften"] = t_soften


# ── spelling ──
# Each scheme turns sounds into letters, looking at the sounds around. A scheme belongs to a lineage: a language is
# written as its foundation was, whatever its sounds have become.

def _tok(word: str) -> list[str]:
    return [P.TOKEN[P.CODE[c]] for c in word]


V_TOK = {P.TOKEN[i] for i in P.VOWELS}
FRONT_TOK = {"i", "e", "ae", "y", "@", "en", "ih", "oe"}
SOFT = {"tj": "t", "dj": "d", "sj": "s", "zj": "z", "lj": "l", "rj": "r", "pj": "p", "bj": "b", "mj": "m",
        "vj": "v", "ny": "n",
        "p'": "p", "t'": "t", "k'": "k", "q'": "k", "ts'": "ts", "ch'": "ch"}   # (ejectives, in fashions without them)


def _vowel(t) -> bool:
    return t in V_TOK


def _pairs_tokens(ts: list[str]):
    """Tokens with long vowels (two alike) joined into one item ('a:' …)."""
    out, k = [], 0
    while k < len(ts):
        if k + 1 < len(ts) and ts[k] == ts[k + 1] and _vowel(ts[k]):
            out.append(ts[k] + ":")
            k += 2
        else:
            out.append(ts[k])
            k += 1
    return out


def _base(t):
    return t[:-1] if t.endswith(":") else t


def _units(ts: list[str], diphthongs: set) -> list[str]:
    """Long vowels ('a:') and the scheme's diphthongs ('a+i') joined into one item each."""
    out, k = [], 0
    while k < len(ts):
        t = _base(ts[k])
        nxt = _base(ts[k + 1]) if k + 1 < len(ts) else None
        if ts[k].endswith(":"):
            out.append(ts[k])
        elif nxt is not None and (t, nxt) in diphthongs and not ts[k + 1].endswith(":"):
            out.append(t + "+" + nxt)
            k += 1
        else:
            out.append(t)
        k += 1
    return out


def _is_v(u) -> bool:
    return u is not None and (u.endswith(":") or "+" in u or u in V_TOK)


def _short(u) -> bool:
    return u is not None and u in V_TOK and u not in ("an", "on", "en")


_ENG_DIPH = {("a", "i"), ("e", "i"), ("o", "u"), ("@", "u"), ("a", "u"), ("o", "i"), ("i", "@"), ("e", "@"),
             ("u", "@")}


def _spell_english(ts):
    us = _units(ts, _ENG_DIPH)
    n, out = len(us), []
    magic = False
    for k, u in enumerate(us):
        nxt = us[k + 1] if k + 1 < n else None
        prv = us[k - 1] if k else None
        final = nxt is None
        one_c_end = k + 2 == n and not _is_v(nxt)               # one consonant, then the end
        if _is_v(u):
            if "+" in u or u.endswith(":"):
                key = u
                table = {"a+i": ("y", "i", "i"), "e+i": ("ay", "a", "ai"), "o+u": ("ow", "o", "oa"),
                         "@+u": ("ow", "o", "oa"), "a+u": ("ow", "ou", "ou"), "o+i": ("oy", "oi", "oi"),
                         "i+@": ("ear", "ear", "ear"), "e+@": ("air", "air", "air"), "u+@": ("oor", "oor", "oor"),
                         "i:": ("ee", "ee", "ee"), "u:": ("oo", "oo", "oo"), "e:": ("ea", "ea", "ea"),
                         "@:": ("er", "er", "er")}
                if key in ("a:", "o:"):
                    r_near = prv == "r" or nxt == "r"
                    s = ("a" if r_near else "ar") if key == "a:" else ("aw" if r_near or final else "or")
                elif key in table:
                    fin, mag, mid = table[key]
                    s = fin if final else mag if one_c_end else mid
                    magic = one_c_end and s in ("i", "a", "o")
                else:
                    s = _ENGLISH.get(_base(key), _base(key))
            elif u == "i":
                s = "y" if final and k > 0 else "i"
            elif u == "u":
                s = "ew" if final else "u"
            elif u == "@":
                s = "er" if final else "e"
            else:
                s = _ENGLISH.get(u, u)
        else:
            short_before = _short(prv)
            if u == "k" and nxt == "s" and (k + 2 == n):
                out.append("x")
                break
            if u == "k":
                if final:
                    s = "ck" if short_before else "k"
                elif nxt in ("i", "e", "ae", "y", "ih", "i:", "e:", "e+i", "i+@", "e+@", "@", "@:"):
                    s = "k"
                else:
                    s = "c"
            elif final and u == "v":
                s = "ve"
            elif final and u == "z":
                s = "ze"
            elif final and u == "jh":
                s = "dge" if short_before else "ge"
            elif final and u == "ch":
                s = "tch" if short_before else "ch"
            elif final and u in ("l", "s", "f") and short_before and k == n - 1 and n <= 4:
                s = u + u
            else:
                s = _ENGLISH.get(u, u)
            if final and magic:
                s += "e"
        out.append(s)
    return out


_ENGLISH = {"kw": "qu", "ch": "ch", "sh": "sh", "zh": "s", "th": "th", "dh": "th", "kh": "gh", "x": "gh", "gh": "gh",
            "ny": "ni", "ll": "ll", "j": "y", "jh": "j", "ts": "ts", "dz": "ds", "q": "k", "ae": "a", "y": "u", "oe": "ur",
            "ih": "i", "an": "an", "on": "on", "en": "en", "pf": "pf", "shch": "sh", "mb": "mb", "nd": "nd",
            "ngg": "ng", "nj": "nj", "nz": "nz", **SOFT}

_GER_DIPH = {("a", "i"), ("a", "u"), ("o", "i"), ("o", "y")}


_GER_PAIRS = {"ae", "oe", "ue", "ie", "ei", "eu", "au", "ee", "aa", "oo", "ai", "äu", "üe", "öe", "äe", "uu", "ii"}


def _spell_german(ts):
    us = _units(ts, _GER_DIPH)
    n, out = len(us), []
    for k, u in enumerate(us):
        nxt = us[k + 1] if k + 1 < n else None
        prv = us[k - 1] if k else None
        final = nxt is None
        b = _base(u)
        after_v = _is_v(prv) and prv != "@"
        nnx = us[k + 2] if k + 2 < n else None
        if u == "@" and after_v:
            # a schwa after a full vowel: before r it is the r's own colour (Meer), else a written h breaks the hiatus
            s = "" if nxt == "r" else "e" if prv.endswith(":") and prv != "i:" else "he"
        elif u == "a+i":
            s = "ei"
        elif u == "a+u":
            s = "au"
        elif u in ("o+i", "o+y"):
            s = "eu"
        elif u.endswith(":"):
            if b == "i":
                s = "ie"
            elif nxt == "h":
                s = _GERMAN.get(b, b)
            elif nxt == "@":
                s = _GERMAN.get(b, b) + "h"                             # Ruhe, Ehre
            elif final or nxt in ("l", "m", "n", "r"):
                s = _GERMAN.get(b, b) + "h"
            elif b in ("a", "e", "o"):
                s = b + b
            else:
                s = _GERMAN.get(b, b)
        elif u == "sh" and nxt in ("p", "t") and (k == 0 or _is_v(prv)):
            s = "s"
        elif final and u == "k" and _short(prv):
            s = "ck"
        elif final and u == "ts" and _short(prv):
            s = "tz"
        elif u == "s" and final and prv is not None and prv.endswith(":"):
            s = "ß"
        else:
            s = _GERMAN.get(u, u)
        if (_is_v(u) and after_v and u != "@" and s and out and out[-1] and (out[-1][-1] + s[0]) in _GER_PAIRS
                and "h" not in s):
            s = "h" + s                                               # two vowels apart: Ruhe, not Ruee
        out.append(s)
    return out


_GERMAN = {"ts": "z", "sh": "sch", "ch": "tsch", "jh": "dsch", "zh": "sch", "z": "s", "v": "w", "kh": "ch",
           "x": "ch", "gh": "g", "kw": "qu", "y": "ü", "oe": "ö", "ae": "ä", "@": "e", "ih": "i", "th": "th",
           "dh": "d", "ll": "l", "ny": "nj", "q": "k", "dz": "ds", "an": "an", "on": "on", "en": "en",
           "shch": "schtsch", "mb": "mb", "nd": "nd", "ngg": "ng", "nj": "ndsch", "nz": "nz", **SOFT}

_FR_FINAL_E = {"r", "l", "k", "f", "j"}          # final consonants French writes without a mute e
_FR_EAU = {"l", "r", "v", "b", "p", "s", "z", "sh", "zh", "m", "n"}


def _spell_french(ts):
    us = _units(ts, {("w", "a"), ("w", "e"), ("w", "@"), ("w", "i"), ("w", "en"), ("w", "ae")})
    n, out = len(us), []
    for k, u in enumerate(us):
        nxt = us[k + 1] if k + 1 < n else None
        prv = us[k - 1] if k else None
        b = _base(u)
        nb = _base(nxt) if nxt is not None and "+" not in nxt else (nxt.split("+")[0] if nxt else None)
        front = nb in FRONT_TOK or (nxt is not None and "+" in nxt and nxt.split("+")[1] in FRONT_TOK
                                    and nb == "w" and False)
        vow_next = _is_v(nxt) or (nxt is not None and nxt.startswith("w+"))
        two_c = (nxt is not None and not _is_v(nxt) and k + 2 < n and not _is_v(us[k + 2]))
        if u.startswith("w+"):
            s = {"w+a": "oi", "w+e": "oué", "w+@": "oue", "w+i": "oui", "w+en": "oin", "w+ae": "ouè"}[u]
        elif b == "k":
            s = "qu" if front else "c"
        elif b == "g":
            s = "gu" if front else "g"
        elif b == "s":
            if nxt is None:
                s = "ce" if prv in ("an", "on", "en") else "s" if not _is_v(prv) else "ss"
            else:
                s = "ss" if _is_v(prv) and vow_next else "s"
        elif b == "z":
            s = "s" if _is_v(prv) and vow_next else "z"
        elif b == "zh":
            s = "g" if front else "j"
        elif b == "j":
            if prv == "i":
                s = "lle" if nxt is None else "ll"
            elif _is_v(prv):
                s = "il" if nxt is None else "ill"
            else:
                s = "y" if k == 0 else "i"
        elif b == "w":
            s = "ou"
        elif b == "e":
            if two_c or (k + 2 == n and not _is_v(nxt)):
                s = "e"                                            # mer, fer: no accent when closed
            elif nxt is None and k > 0:                            # a final e, written as French writes it
                s = "ez" if prv in ("s", "z", "sh", "zh") else "et" if prv in ("l", "r") else                     "er" if prv in ("p", "b", "f", "v", "m", "n", "k", "g") else "é"
            else:
                s = "é"
        elif b == "ae":
            s = "et" if nxt is None else "ai" if (k + 2 == n) else "e" if two_c else "è"
        elif b == "o":
            s = ("eau" if prv in _FR_EAU else "ot") if nxt is None and k > 0 else "o"
        elif b in ("an", "on", "en"):
            lab = nxt in ("p", "b", "m")
            s = {"an": "am" if lab else "an", "on": "om" if lab else "on", "en": "im" if lab else "in"}[b]
            if nxt == "r":
                s += "d"                                           # (not anr: French put a d there, as in tendre)
        else:
            s = _FRENCH.get(b, b)
        if nxt is None and not _is_v(b) and b not in _FR_FINAL_E and not s.endswith("e"):
            s += "e"                                              # a final consonant is written with a mute e
        out.append(s)
    return out


_FRENCH = {"sh": "ch", "ch": "tch", "jh": "dj", "ny": "gn", "kh": "ch", "x": "ch", "gh": "gu", "kw": "qu",
           "y": "u", "u": "ou", "oe": "eu", "@": "e", "ih": "i", "th": "t", "dh": "d", "ll": "l", "ts": "ts",
           "dz": "dz", "q": "c", "h": "h", "pf": "pf", "shch": "ch", "mb": "mb", "nd": "nd", "ngg": "ng", "nj": "ndj",
           "nz": "nz", **SOFT}


def _spell_latin(ts):
    out = []
    n = len(ts)
    k = 0
    while k < n:
        t = _base(ts[k])
        nxt = ts[k + 1] if k + 1 < n else None
        prv = ts[k - 1] if k else None
        if t == "k" and nxt in ("s", "w"):
            out.append("x" if nxt == "s" else "qu")
            k += 2
            continue
        if t == "ng":
            s = "g" if nxt == "n" else "n"
        elif t == "j":
            s = "i"
        elif t == "w":
            s = "u" if prv is not None and not _vowel(_base(prv)) else "v"
        else:
            s = _LATIN.get(t, t)
        out.append(s)
        k += 1
    return out


_LATIN = {"k": "c", "kw": "qu", "kh": "ch", "x": "ch", "ny": "gn", "sh": "s", "zh": "s", "ch": "c", "jh": "g",
          "ts": "z", "dz": "z", "@": "e", "ih": "i", "ll": "l", "gh": "g", "dh": "d", "q": "c", "an": "an", "on": "on",
          "en": "en", "pf": "f", "shch": "sc", "mb": "mb", "nd": "nd", "ngg": "ng", "nj": "ng", "nz": "nz", **SOFT}


def _spell_russian(ts, name=False):
    out = []
    n = len(ts)
    for k, t in enumerate(ts):
        b = _base(t)
        nxt = _base(ts[k + 1]) if k + 1 < n else None
        prv = _base(ts[k - 1]) if k else None
        soft_before = prv in SOFT or prv == "j"
        if b in SOFT:
            s = SOFT[b]
            if nxt is None or not _vowel(nxt):
                s += "" if name else "'"
        elif b == "j" and prv == "ih" and (nxt is None or not _vowel(nxt)):
            continue                                               # -yy written -y
        elif b == "ih" and (prv in ("zh", "sh", "ch", "shch")
                            or nxt == "j" and k + 2 < n and _vowel(_base(ts[k + 2]))):
            s = "i"                                                # zhi, shi: never zhy; nor yya
        elif b == "j":
            if nxt is not None and _vowel(nxt):
                s = "y"                                            # with the vowel after it: ya, yu, ye
                out.append(s + {"a": "a", "u": "u", "o": "o", "e": "e", "@": "a", "i": "i"}.get(nxt, ""))
                continue
            s = "y" if prv is not None and _vowel(prv) else "y"
        elif _vowel(b) and prv in SOFT:
            s = {"a": "ya", "u": "yu", "o": "yo", "e": "e", "@": "e", "i": "i", "ih": "i"}.get(b, _RUSSIAN.get(b, b))
        elif _vowel(b) and prv == "j" and k >= 1:
            continue                                               # written with the y before it
        elif b == "@":
            s = "e" if soft_before else "a"
        else:
            s = _RUSSIAN.get(b, b)
        out.append(s)
    return out


_RUSSIAN = {"kh": "kh", "x": "kh", "sh": "sh", "zh": "zh", "ch": "ch", "shch": "shch", "ts": "ts", "ih": "y",
            "y": "yu", "oe": "yo", "ae": "ya", "jh": "dzh", "w": "v", "gh": "g", "th": "f", "dh": "d", "ll": "l",
            "kw": "kv", "q": "k", "dz": "dz", "ng": "n", "an": "an", "on": "on", "en": "en", "pf": "pf", "mb": "mb",
            "nd": "nd", "ngg": "ng", "nj": "ndzh", "nz": "nz"}


def _spell_japanese(ts, name=False):
    """Hepburn: the sounds as Japanese writes them, si as shi, tu as tsu, hu as fu, kj as ky …"""
    us = _units(ts, {("o", "u")})
    n, out = len(us), []
    for k, u in enumerate(us):
        b = _base(u)
        nxt = us[k + 1] if k + 1 < n else None
        nb = _base(nxt) if nxt is not None and "+" not in nxt else ("o" if nxt == "o+u" else None)
        prv = us[k - 1] if k else None
        if u == "o+u":
            s = "ō"
        elif u.endswith(":"):
            s = {"a": "ā", "i": "ii", "u": "ū", "e": "ē", "o": "ō"}.get(b, _JAPANESE.get(b, b))
        elif b in ("s", "z", "t", "d") and nb == "i":
            s = {"s": "sh", "z": "j", "t": "ch", "d": "j"}[b]
        elif b in ("t", "d", "h") and nb == "u":
            s = {"t": "ts", "d": "z", "h": "f"}[b]
        elif b == "w" and nb in ("i", "u", "e", "o"):
            s = ""
        elif b == "j" and (nb in ("i", "e") or prv in ("sh", "ch", "jh")):
            s = ""
        elif b == "n" and nb in ("b", "m", "p"):
            s = "m"
        elif nb == b and not _is_v(b):
            s = {"ch": "t", "ts": "t", "sh": "s"}.get(b, _JAPANESE.get(b, b)[0])
        else:
            s = _JAPANESE.get(b, b)
        out.append(s)
    return out


_JAPANESE = {"jh": "j", "j": "y", "kh": "h", "x": "h", "q": "k", "th": "s", "dh": "z", "l": "r", "ll": "r",
             "v": "b", "y": "yu", "oe": "e", "ae": "a", "@": "u", "ih": "i", "ng": "n", "gh": "g", "kw": "k",
             "dz": "z", "zh": "j", "an": "an", "on": "on", "en": "en", "pf": "f", "shch": "sh", "mb": "mb", "nd": "nd",
             "ngg": "ng", "nj": "nj", "nz": "nz", **SOFT}


def _spell_swahili(ts):
    out = []
    for t in ts:
        b = _base(t)
        s = _SWAHILI.get(b, b)
        out.append(s + s if t.endswith(":") and _vowel(b) else s)
    return out


_SWAHILI = {"jh": "j", "j": "y", "ng": "ng'", "ngg": "ng", "x": "kh", "q": "k", "y": "u", "oe": "o", "ae": "e",
            "@": "a", "ih": "i", "ll": "l", "zh": "j", "ts": "ts", "kw": "kw", "an": "an", "on": "on", "en": "en",
            "pf": "f", "shch": "sh", **SOFT}

def _spell_polynesian(ts):
    """As Pacific languages are written: ʻ for the catch in the throat, a bar over a long vowel, and sounds they
    never had written with the letter they would take them as (b as p, s as t, y as i …)."""
    out = []
    for t in ts:
        b = _base(t)
        s = _POLYNESIAN.get(b, b)
        if t.endswith(":") and _vowel(b):
            s = _MACRON.get(s, s + s)
        out.append(s)
    return out


_MACRON = {"a": "ā", "e": "ē", "i": "ī", "o": "ō", "u": "ū"}
_POLYNESIAN = {"ʔ": "ʻ", "b": "p", "d": "t", "g": "k", "q": "k", "kh": "h", "x": "h", "gh": "k", "sh": "s",
               "zh": "s", "z": "s", "ch": "t", "jh": "t", "ts": "t", "dz": "t", "th": "t", "dh": "t", "ll": "l",
               "j": "i", "ny": "n", "kw": "ku", "y": "u", "oe": "e", "ae": "e", "@": "a", "ih": "i", "an": "an",
               "on": "on", "en": "en", "pf": "p", "shch": "s", "mb": "mp", "nd": "nt", "ngg": "ng", "nj": "nt",
               "nz": "ns", **SOFT}

def _spell_mayan(ts):
    """As Mayan languages are written today (the Guatemalan academy's alphabet): an apostrophe for the catch in the
    throat and after an ejective, tz, ch, x for sh, j for the rough h, b' for b, long vowels doubled."""
    out = []
    for t in ts:
        b = _base(t)
        s = _MAYAN.get(b, b)
        out.append(s + s if t.endswith(":") and _vowel(b) else s)
    return out


_MAYAN = {**SOFT, "ʔ": "'", "p'": "p'", "t'": "t'", "k'": "k'", "q'": "q'", "ts'": "tz'", "ch'": "ch'", "ts": "tz", "dz": "tz",
          "sh": "x", "zh": "x", "shch": "x", "kh": "j", "x": "j", "gh": "j", "b": "b'", "j": "y", "jh": "ch", "f": "p",
          "v": "w", "th": "t", "dh": "t", "z": "s", "ll": "l", "ng": "n", "ngg": "nk", "ny": "ñ", "kw": "kw", "y": "u",
          "oe": "e", "ae": "e", "@": "a", "ih": "i", "an": "an", "on": "on", "en": "en", "pf": "p", "mb": "mp",
          "nd": "nt", "nj": "nch", "nz": "ns", "g": "k", "d": "t", "tj": "t", "dj": "t"}


def _spell_elvish(ts):
    """An airy, old-book fashion: c for k, qu, hy and hw, an acute over a long vowel and a diaeresis over a final e or
    over a vowel that does not join the one before."""
    out = []
    for k, t in enumerate(ts):
        b = _base(t)
        if t.endswith(":") and _vowel(b):
            s = _ACUTE.get(_ELVISH.get(b, b), _ELVISH.get(b, b) * 2)
        else:
            s = _ELVISH.get(b, b)
            prev = _base(ts[k - 1]) if k else None
            if b == "e" and (k == len(ts) - 1 and k > 0 and not _vowel(prev) or prev in ("a", "o", "e")):
                s = "ë"
            elif b == "w" and out and out[-1] == "c":       # (k w as qu)
                out[-1], s = "qu", ""
        out.append(s)
    return out


_ACUTE = {"a": "á", "e": "é", "i": "í", "o": "ó", "u": "ú"}
_ELVISH = {**SOFT, "k": "c", "kw": "qu", "q": "c", "q'": "c", "k'": "c", "kh": "h", "x": "h", "gh": "g", "sh": "hy",
           "zh": "s", "shch": "hy", "ch": "ty", "jh": "dy", "ts": "ts", "dz": "s", "z": "s", "dh": "d", "j": "y",
           "ll": "hl", "ny": "ny", "y": "i", "oe": "e", "ae": "ai", "@": "e", "ih": "i", "an": "an", "on": "on",
           "en": "en", "pf": "f", "ngg": "ng", "nj": "ndy", "nz": "ns", "ʔ": "", "tj": "ty", "lj": "ly"}


def _spell_sylvan(ts):
    """Welsh-fashion: c for k, ch for the rough h, dd and th, f for v and ff for f, ll, w for u and y for the dull
    vowel, a circumflex over a long vowel."""
    out = []
    for t in ts:
        b = _base(t)
        s = _SYLVAN.get(b, b)
        if t.endswith(":") and _vowel(b):
            s = _CIRCUMFLEX.get(s, s * 2)
        out.append(s)
    return out


_CIRCUMFLEX = {"a": "â", "e": "ê", "i": "î", "o": "ô", "w": "ŵ", "y": "ŷ", "u": "û"}
_SYLVAN = {**SOFT, "k": "c", "q": "c", "k'": "c", "q'": "c", "kh": "ch", "x": "ch", "gh": "g", "dh": "dd", "v": "f", "f": "ff",
           "u": "w", "@": "y", "ih": "u", "j": "i", "y": "u", "oe": "e", "ae": "e", "ch": "tsh", "jh": "j",
           "sh": "sh", "zh": "s", "z": "s", "shch": "sh", "ts": "ts", "dz": "s", "kw": "cw", "ny": "ni", "an": "an",
           "on": "on", "en": "en", "pf": "ff", "ngg": "ng", "nj": "nj", "nz": "ns", "ʔ": ""}


def _plain(ts, table, longs=None):
    """Sound by sound from a table; a long vowel as `longs` writes it (without one, as a short one)."""
    out = []
    for t in ts:
        b = _base(t)
        s = table.get(b, b)
        out.append(longs.get(s, s) if longs and t.endswith(":") else s)
    return out


def _spell_arabic(ts):
    """As Arabic is romanised: kh, gh, q, an apostrophe for the catch, a bar over a long vowel."""
    return _plain(ts, _ARABIC, {"a": "ā", "i": "ī", "u": "ū", "e": "ē", "o": "ō"})


_ARABIC = {**SOFT, "ʔ": "'", "jh": "j", "j": "y", "x": "kh", "@": "a", "ih": "i", "ae": "a", "oe": "u", "y": "u",
           "ng": "n", "ll": "l", "ny": "ni", "zh": "j", "an": "an", "on": "on", "en": "en", "shch": "sh"}


def _spell_norse(ts):
    """Icelandic-fashion: ð and th, j for y, æ and ö, an acute over a long vowel."""
    us = _units(ts, {("a", "i"), ("a", "u"), ("e", "i"), ("o", "u")})
    pairs = {"a+i": "æ", "a+u": "á", "e+i": "ei", "o+u": "ó"}
    return [pairs[u] if u in pairs else _plain([u], _NORSE, _ACUTE)[0] for u in us]


_NORSE = {**SOFT, "dh": "ð", "w": "v", "kh": "k", "x": "k", "gh": "g", "q": "k", "kw": "kv", "ch": "tj", "jh": "dj",
          "sh": "sj", "zh": "sj", "oe": "ö", "ae": "æ", "@": "u", "ih": "i", "ll": "ll", "ny": "nj", "an": "an",
          "on": "on", "en": "en", "z": "s", "shch": "sk"}


def _spell_greek(ts):
    """As Greek names are romanised: ch, ph, ou, x for ks."""
    out, k = [], 0
    while k < len(ts):
        if _base(ts[k]) == "k" and k + 1 < len(ts) and ts[k + 1] == "s":
            out.append("x")
            k += 2
            continue
        out += _plain([ts[k]], _GREEK)
        k += 1
    return out


_GREEK = {**SOFT, "kh": "ch", "x": "ch", "h": "ch", "gh": "g", "dh": "d", "f": "ph", "u": "ou", "j": "i", "jh": "j",
          "sh": "s", "zh": "z", "ch": "ts", "q": "k", "@": "e", "ae": "e", "oe": "e", "ih": "i", "ny": "ni",
          "ll": "l", "an": "an", "on": "on", "en": "en", "shch": "s"}


def _spell_turkish(ts):
    """The Turkish alphabet: ç, ş, c for j, ö, ü and the dotless ı."""
    return _plain(ts, _TURKISH)


_TURKISH = {**SOFT, "ch": "ç", "jh": "c", "sh": "ş", "zh": "j", "j": "y", "ih": "ı", "oe": "ö", "y": "ü", "kh": "h",
            "x": "h", "gh": "ğ", "q": "k", "th": "t", "dh": "d", "w": "v", "ae": "e", "@": "e", "kw": "kv", "ll": "l",
            "ny": "ny", "ng": "n", "an": "an", "on": "on", "en": "en", "shch": "ş"}


def _spell_hindi(ts):
    """As Hindi is romanised: bh, dh and kh for the breathed stops, aa, ee and oo for long vowels."""
    return _plain(ts, _HINDI, {"a": "aa", "i": "ee", "u": "oo"})


_HINDI = {**SOFT, "jh": "j", "j": "y", "x": "kh", "@": "a", "ih": "i", "ae": "e", "oe": "e", "y": "u", "ll": "l",
          "zh": "j", "ny": "ny", "an": "an", "on": "on", "en": "en", "shch": "sh"}


def _spell_mandarin(ts):
    """Pinyin-fashion (no tones): b, d, g unbreathed; j, q, x before i; z and c; y and w at a syllable's start."""
    out = []
    n = len(ts)
    for k, t in enumerate(ts):
        b = _base(t)
        prv = _base(ts[k - 1]) if k else None
        nxt = _base(ts[k + 1]) if k + 1 < n else None
        front = nxt in ("i", "y", "j")
        starts = prv is None or _vowel(prv)
        if b in ("jh", "ch", "sh"):
            s = {"jh": "j", "ch": "q", "sh": "x"}[b] if front else {"jh": "zh", "ch": "ch", "sh": "sh"}[b]
        elif b == "j":
            s = "y" if starts else "i"
        elif b == "w":
            s = "w" if starts else "u"
        elif b == "y":
            s = "yu" if prv is None else "u" if prv in ("jh", "ch", "sh", "j") else "ü"
        elif b == "i" and prv is None:
            s = "yi"
        elif b == "u" and prv is None:
            s = "wu"
        elif b == "u" and prv == "a":
            s = "o"
        else:
            s = _MANDARIN.get(b, b)
        out.append(s)
    return out


_MANDARIN = {**SOFT, "dz": "z", "ts": "c", "x": "h", "kh": "h", "gh": "g", "q": "k", "@": "e", "ih": "i", "ae": "a",
             "oe": "e", "zh": "r", "dh": "d", "th": "t", "ll": "l", "ny": "ni", "an": "an", "on": "on", "en": "en",
             "shch": "sh"}


def _spell_spanish(ts):
    """Spanish orthography: c and qu, g and gu, ñ, j for the rough h, y, hu at the start of a word."""
    out = []
    n = len(ts)
    for k, t in enumerate(ts):
        b = _base(t)
        prv = _base(ts[k - 1]) if k else None
        nxt = _base(ts[k + 1]) if k + 1 < n else None
        front = nxt in ("e", "i", "en", "ae", "ih")
        if b == "k":
            s = "qu" if front else "c"
        elif b == "g":
            s = "gu" if front else "g"
        elif b == "th":
            s = "c" if front else "z"
        elif b == "w":
            s = "hu" if prv is None else "u"
        elif b == "j":
            s = "y" if prv is None or _vowel(prv) else "i"
        elif b == "i" and nxt is None and prv is not None and _vowel(prv) and prv != "i":
            s = "y"
        else:
            s = _SPANISH.get(b, b)
        out.append(s)
    return out


_SPANISH = {**SOFT, "kw": "cu", "x": "j", "kh": "j", "gh": "g", "ny": "ñ", "sh": "x", "zh": "y", "jh": "y", "z": "s",
            "dh": "d", "ng": "n", "q": "c", "@": "e", "ih": "i", "y": "u", "oe": "e", "ae": "e", "an": "an",
            "on": "on", "en": "en", "shch": "x"}


SCHEMES = {"english": _spell_english, "german": _spell_german, "french": _spell_french, "latin": _spell_latin,
           "russian": _spell_russian, "japanese": _spell_japanese, "swahili": _spell_swahili,
           "polynesian": _spell_polynesian, "mayan": _spell_mayan, "elvish": _spell_elvish, "sylvan": _spell_sylvan, "arabic": _spell_arabic,
           "norse": _spell_norse, "greek": _spell_greek, "turkish": _spell_turkish, "hindi": _spell_hindi,
           "mandarin": _spell_mandarin, "spanish": _spell_spanish}
_GLOTTAL = P.CH[P.SOUNDS["ʔ"]]
_DIGRAPH_LETTERS = {"sh", "ch", "th", "kh", "gh", "ny", "ng", "ts", "dh", "zh", "ll"}


_NG = P.CH[P.SOUNDS["ng"]]
_NG_BEFORE = re.compile(f"{_NG}(?=[{P.CH[P.SOUNDS['k']]}{P.CH[P.SOUNDS['g']]}{P.CH[P.SOUNDS['kw']]}])")
_N = P.CH[P.SOUNDS["n"]]


def spell(word: str, scheme: str | None, name: bool = False) -> str:
    """A word in the fashion of a lineage (None: the plain spelling). Names lose the marks that only help reading."""
    if not scheme:
        s = P.spell(word)
        return s.replace("'", "").lstrip("ʻ") if name else s
    if scheme not in ("polynesian", "mayan", "arabic"):   # (other fashions have no letter for the glottal stop)
        word = word.replace(_GLOTTAL, "")
    if scheme != "latin":                       # (Latin writes it g before n, and n before g, by itself)
        word = _NG_BEFORE.sub(_N, word)         # the velar nasal before k or g is written n everywhere
    ts = _pairs_tokens(_tok(word))
    fn = SCHEMES[scheme]
    parts = fn(ts, name) if scheme in ("russian", "japanese") else fn(ts)
    out = "".join(parts)
    if scheme == "french":
        out = out.replace("eé", "é").replace("eè", "è")
    if name and scheme == "mayan":             # (a Mayan name keeps its apostrophes, but no catch at either end)
        out = out.lstrip("'")
        if len(out) > 1 and out[-1] == "'" and out[-2] in "aeiou":
            out = out[:-1]
    elif name and scheme != "swahili":         # (Swahili's ng' is a letter of its own)
        out = out.replace("'", "")
    if name:
        out = out.lstrip("ʻ")                  # (so that a name begins with a capital letter)
    return out


def tidy_name(text: str) -> str:
    """First letter capital, the rest as spelled."""
    return text[:1].upper() + text[1:] if text else text


# ── what no word or name may be: a real word of a source, or rude ──
# The real words are kept lossily: one Bloom filter, shared by all sources, of a rough key of each real word as written
# (as the source writes it, and as its lineage's fashion here would). A filter answers "yes" for every key it holds and
# for about one key in fifty it does not, and there is only the one test, so the words cannot be read back: walking
# the sound model and asking the filter finds many more false words than real ones. A rough key makes near misses
# real too (voicing, doubled letters, accents, a final mute e ...). A coined form the filter refuses is coined again.

BLOOM_PERSON = b"histsim-bloom"


def bloom_at(key: str, m: int, k: int) -> list[int]:
    """The k bit positions of a key in a filter of m bits."""
    h = hashlib.blake2b(key.encode("utf-8"), digest_size=16, person=BLOOM_PERSON).digest()
    a, b = int.from_bytes(h[:8], "little"), int.from_bytes(h[8:], "little") | 1
    return [(a + i * b) % m for i in range(k)]


class Bloom:
    def __init__(self, data: dict):
        self.m, self.k = int(data["m"]), int(data["k"])
        self.bits = base64.b64decode(data["bits"])

    def __contains__(self, key: str) -> bool:
        bits = self.bits
        return all(bits[p >> 3] >> (p & 7) & 1 for p in bloom_at(key, self.m, self.k))


def fold(text: str) -> str:
    """The letters of the added languages (MORE_LANGUAGES) that taking accents off leaves as they are, made plain, to
    be done before `norm`. (Not part of `norm`: that would change what the older filters refuse.)"""
    return text.lower().replace("ı", "i").replace("ð", "d").replace("þ", "th").replace("æ", "ae")


_NOT_LETTERS = re.compile("[^a-z]+")
_UNFIT: dict = {}                       # (scheme, lineage) -> word -> is it unfit as written


def norm(text: str) -> str:
    """A spelling made plain for comparing: lower case, accents and marks gone, ß as ss, letters a-z only."""
    text = text.lower().replace("ß", "ss")
    if not text.isascii():
        text = unicodedata.normalize("NFKD", text)
    return _NOT_LETTERS.sub("", text)


_KEY_PAIRS = (("sch", "s"), ("sh", "s"), ("ch", "s"), ("zh", "s"), ("th", "t"), ("ph", "f"), ("kh", "k"),
              ("gh", "k"), ("ck", "k"), ("tz", "s"), ("ts", "s"), ("dz", "s"), ("qu", "k"), ("x", "ks"))
_KEY_LETTERS = str.maketrans("bdgvwzcqyjh", "ptkffskkii ")


def rough(plain: str) -> str:
    """The rough key of a plain spelling (see norm): voicing, c/k/q, w/v/f, y/i/j, digraphs, h, doubled letters and a
    final e all ignored. Two spellings with one key are too alike for a coined word to be one and a real word the
    other."""
    for a, b in _KEY_PAIRS:
        plain = plain.replace(a, b)
    plain = plain.translate(_KEY_LETTERS).replace(" ", "")
    out = []
    for c in plain:
        if not out or out[-1] != c:
            out.append(c)
    if len(out) > 3 and out[-1] == "e":
        out.pop()
    return "".join(out)


def spelt_key(plain: str) -> str | None:
    """The one key a plain spelling is looked up by: its rough key, or, where that is under three letters (shi, how),
    the spelling itself; None for spellings under three letters. One key each, so the filter answers once per word."""
    key = rough(plain)
    if len(key) >= 3:
        return key
    return "=" + plain if len(plain) >= 3 else None


def spelt_real(spelt: str, lineage: str | None = None) -> bool:
    """Is this (a word or name as written) a real word of one of the sources as written, or too like one (the same
    rough key)? Lossy: about one key in fifty that no real word has is called real too. `lineage`: for the lineages of
    the later foundations (LATER, MORE_LANGUAGES), the words of their sources too (and, for the LATER ones, of the
    languages checked with them)."""
    global _SPELT, _SPELT_LATER, _SPELT_MORE
    if lineage in MORE_LANGUAGES:
        spelt = fold(spelt)
    n = spelt_key(norm(spelt))
    if n is None:
        return False
    if _SPELT is None:
        data = _load()
        _SPELT, _SPELT_LATER, _SPELT_MORE = (Bloom(data[k]) for k in ("spelt", "spelt_later", "spelt_more"))
    return (n in _SPELT or (lineage in LATER and n in _SPELT_LATER)
            or (lineage in MORE_LANGUAGES and n in _SPELT_MORE))


# Rude, slurring or comic strings, as written (plain letters). PARTS may not appear anywhere in a word or name; WHOLE may
# not be one. Some are real words of the sources too; most are English, where readers will see them.
RUDE_PARTS = ("fuck", "shit", "cunt", "fart", "twat", "wank", "piss", "cock", "dick", "boob", "tits", "nigg", "nigr",
              "faggot", "rape", "slut", "whore", "penis", "vagin", "porn", "jizz", "spunk", "turd", "crap", "poop",
              "dildo", "bitch", "bastard", "nazi", "hitler", "semit", "merde", "putain", "scheis", "fotze", "arsch",
              "fick", "titte", "kacke", "khuy", "khui", "pizd", "blyad", "blyat", "zhopa", "chinko", "manko",
              "mentula", "cunnus", "mboo", "fap", "jerkoff", "boner", "sperm", "arse", "retard", "sushi", "spaz", "pedo",
              "nokia")
RUDE_WHOLE = frozenset("""ass bum tit tits poo pee wee cum fag homo dork nerd twit git prat knob nob willy wang dong
shag bonk hump loo bog puke barf snot leet lol omg wtf sex sexy paki pakis jew jews negro coon chink gook spic kike wop
dago dyke retard moron idiot dumb pooh kaka caca pipi doodoo dookie wiener weenie pecker kuma mavi kuso baka unko suka
cul con bite pute cona futuo futue banana pizza taco sushi burger bacon moo oink quack honk boop beep yum yummy tummy poof
puff bra panties pants nappy diaper toilet potty cola coca nike sony lego ikea google yahoo mario sonic shrek yoda elmo
frodo satan devil hell damn jesus allah tent fanny booty nut nuts balls dung anus butt semen""".split())


def rude(spelt: str) -> bool:
    n = norm(spelt)
    return n in RUDE_WHOLE or any(p in n for p in RUDE_PARTS)


def unfit_spelling(spelt: str) -> bool:
    """A written form no word or name may have: a real word of a source as written, or rude."""
    return rude(spelt) or spelt_real(spelt)


class _Span:
    def __init__(self, s: int, e: int):
        self._s, self._e = s, e

    def start(self) -> int:
        return self._s

    def end(self) -> int:
        return self._e


class Guard:
    """What a word may not be, for a lineage: the sound pattern it cannot say (`regex`), and, as it would be written,
    a real word of a source or something rude. Used wherever words are coined, changed, borrowed or joined (it stands
    in for the pattern P.ok takes). The answers are remembered (derived only: they never change a result)."""

    def __init__(self, regex, scheme: str | None = None, fd: "Foundation | None" = None):
        self.regex, self.scheme, self.fd = regex, scheme, fd
        self.pattern = regex.pattern
        self._memo: dict[str, bool] = _UNFIT.setdefault((scheme, None if fd is None else fd.name), {})

    def search(self, word: str):
        """Like re.search: the regex's match, else for a word that is unfit as a whole a span at its end (so that
        P.repair, which mends a word where the match is, changes its end), else None."""
        m = self.regex.search(word)
        if m is not None:
            return m
        return _Span(len(word) - 1, len(word)) if word and self.unfit(word) else None

    def unfit(self, word: str) -> bool:
        """Written in the lineage's fashion, a real word of a source (for foundations) or rude."""
        bad = self._memo.get(word)
        if bad is None:
            if len(self._memo) > 200_000:
                self._memo.clear()
            bad = self._memo[word] = self._unfit(word)
        return bad

    def _unfit(self, word: str) -> bool:
        written = spell(word, self.scheme)
        if self.scheme in MORE_LANGUAGES:
            written = fold(written)
        return rude(written) or (self.fd is not None and spelt_real(written, self.fd.name))


PLAIN = Guard(P._BAD)          # for languages of no foundation: only the common pattern, and nothing rude
