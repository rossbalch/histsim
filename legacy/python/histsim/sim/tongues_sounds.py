"""Sounds, words and sound changes for the tongues model.

A word is a Python string with one character per sound (`CH[i]` for sound i of `TABLE`). A lexicon is its words
joined as "#w1#w2#…#wn#", so that one regular expression applies a sound change to every word at once, with "#"
marking word edges. Changes act on natural classes of sounds found through the feature table below.
"""

from __future__ import annotations

import re

import numpy as np

from . import tongues_tuning as T

# token, kind, a, b, c, spelling
#   consonants (C): a = place 0 lips, 1 teeth, 2 ridge, 3 palate, 4 velum, 5 uvula, 6 throat
#                   b = manner 0 stop, 1 affricate, 2 fricative, 3 nasal, 4 lateral, 5 rhotic, 6 glide;  c = voiced
#   vowels (V):     a = height 0 high, 1 mid, 2 low;  b = 0 front, 1 central, 2 back;  c = rounded
TABLE = [
    ("p", "C", 0, 0, 0, "p"), ("b", "C", 0, 0, 1, "b"), ("t", "C", 2, 0, 0, "t"), ("d", "C", 2, 0, 1, "d"),
    ("k", "C", 4, 0, 0, "k"), ("g", "C", 4, 0, 1, "g"), ("q", "C", 5, 0, 0, "q"),
    ("ts", "C", 2, 1, 0, "ts"), ("dz", "C", 2, 1, 1, "dz"), ("ch", "C", 3, 1, 0, "ch"), ("jh", "C", 3, 1, 1, "j"),
    ("f", "C", 0, 2, 0, "f"), ("v", "C", 0, 2, 1, "v"), ("th", "C", 1, 2, 0, "th"), ("dh", "C", 1, 2, 1, "dh"),
    ("s", "C", 2, 2, 0, "s"), ("z", "C", 2, 2, 1, "z"), ("sh", "C", 3, 2, 0, "sh"), ("zh", "C", 3, 2, 1, "zh"),
    ("kh", "C", 4, 2, 0, "kh"), ("gh", "C", 4, 2, 1, "gh"), ("x", "C", 5, 2, 0, "x"), ("h", "C", 6, 2, 0, "h"),
    ("m", "C", 0, 3, 1, "m"), ("n", "C", 2, 3, 1, "n"), ("ny", "C", 3, 3, 1, "ny"), ("ng", "C", 4, 3, 1, "ng"),
    ("l", "C", 2, 4, 1, "l"), ("ll", "C", 2, 4, 0, "ll"), ("r", "C", 2, 5, 1, "r"),
    ("w", "C", 0, 6, 1, "w"), ("j", "C", 3, 6, 1, "y"),
    ("i", "V", 0, 0, 0, "i"), ("y", "V", 0, 0, 1, "ü"), ("e", "V", 1, 0, 0, "e"), ("oe", "V", 1, 0, 1, "ö"),
    ("ae", "V", 2, 0, 0, "æ"), ("a", "V", 2, 1, 0, "a"), ("o", "V", 1, 2, 1, "o"), ("u", "V", 0, 2, 1, "u"),
]
# Added for the language foundations (tongues_found.py), after the first forty so that those keep their numbers.
# d = a second articulation: vowels 1 nasal; consonants 1 palatalised ("soft"), 2 labialised, 3 prenasalised.
MORE = [
    ("@", "V", 1, 1, 0, "ë", 0), ("ih", "V", 0, 1, 0, "ï", 0),
    ("an", "V", 2, 1, 0, "ã", 1), ("on", "V", 1, 2, 1, "õ", 1), ("en", "V", 1, 0, 0, "ẽ", 1),
    ("tj", "C", 2, 0, 0, "ť", 1), ("dj", "C", 2, 0, 1, "ď", 1), ("sj", "C", 2, 2, 0, "ś", 1),
    ("zj", "C", 2, 2, 1, "ź", 1), ("lj", "C", 2, 4, 1, "ľ", 1), ("rj", "C", 2, 5, 1, "ř", 1),
    ("pj", "C", 0, 0, 0, "ṗ", 1), ("bj", "C", 0, 0, 1, "ḃ", 1), ("mj", "C", 0, 3, 1, "ṁ", 1),
    ("vj", "C", 0, 2, 1, "ṿ", 1), ("shch", "C", 3, 2, 0, "šč", 1), ("pf", "C", 0, 1, 0, "pf", 0),
    ("kw", "C", 4, 0, 0, "qu", 2), ("mb", "C", 0, 0, 1, "mb", 3), ("nd", "C", 2, 0, 1, "nd", 3),
    ("ngg", "C", 4, 0, 1, "ngg", 3), ("nj", "C", 3, 1, 1, "nj", 3), ("nz", "C", 2, 2, 1, "nz", 3),
    ("ʔ", "C", 6, 0, 0, "ʻ", 0),         # the glottal stop (Polynesian)
    # the ejectives (Mayan): d = 4. Their characters are below the others' (see CH), so words stay one byte a sound
    ("p'", "C", 0, 0, 0, "p'", 4), ("t'", "C", 2, 0, 0, "t'", 4), ("k'", "C", 4, 0, 0, "k'", 4),
    ("q'", "C", 5, 0, 0, "q'", 4), ("ts'", "C", 2, 1, 0, "ts'", 4), ("ch'", "C", 3, 1, 0, "ch'", 4),
]
TABLE = [row + (0,) for row in TABLE] + MORE
SOUNDS = {row[0]: i for i, row in enumerate(TABLE)}      # token → sound index
NS = len(TABLE)
PAD = NS                                                 # filler in padded word arrays
# sound index → character in a word string: the first 64 from 0xC0 to 0xFF, the rest from 0x80, so that every word is
# one byte a sound in latin-1 (saved histories) and the first 64 keep the characters they always had
CH = [chr(0xC0 + i) if i < 64 else chr(0x80 + i - 64) for i in range(NS)]
BYTE = np.full(256, NS, np.int64)                        # latin-1 byte → sound index (others: PAD)
for _i, _c in enumerate(CH):
    BYTE[ord(_c)] = _i
CODE = {c: i for i, c in enumerate(CH)}
SPELL = [row[5] for row in TABLE]
TOKEN = [row[0] for row in TABLE]

KIND = np.array([row[1] == "V" for row in TABLE])        # True for vowels
A = np.array([row[2] for row in TABLE])
B = np.array([row[3] for row in TABLE])
C = np.array([row[4] for row in TABLE])
D = np.array([row[6] for row in TABLE])
VOWELS = [i for i in range(NS) if KIND[i]]
CONS = [i for i in range(NS) if not KIND[i]]
SONORITY = np.where(KIND, 9, np.array([1, 2, 3, 4, 5, 6, 7])[np.where(KIND, 0, B)])
OBSTRUENT = [i for i in CONS if B[i] <= 2]
SONORANT = [i for i in CONS if B[i] >= 3]
STOPS = [i for i in CONS if B[i] == 0]
FRICATIVES = [i for i in CONS if B[i] == 2]
NASALS = [i for i in CONS if B[i] == 3]
LIQUIDS = [i for i in CONS if B[i] in (4, 5)]
SIBILANTS = [SOUNDS[t] for t in ("s", "z", "sh", "zh", "sj", "zj", "shch")]
FRONT_V = [i for i in VOWELS if B[i] == 0]
HIGH_FRONT_V = [i for i in VOWELS if B[i] == 0 and A[i] == 0]
BACK_V = [i for i in VOWELS if B[i] == 2]


def _distance(i: int, j: int) -> float:
    """How different two sounds sound, 0 … 1."""
    if i == j:
        return 0.0
    if KIND[i] != KIND[j]:
        glide = {i, j} & {SOUNDS["j"], SOUNDS["w"]}
        return 0.6 if glide and (A[i] == 0 if KIND[i] else A[j] == 0) else 1.0
    second = 0.25 * (D[i] != D[j])                       # (0 among the first forty sounds)
    if KIND[i]:
        return min(1.0, 0.25 * abs(A[i] - A[j]) + 0.2 * abs(B[i] - B[j]) + 0.25 * (C[i] != C[j]) + 0.1 + second)
    mi, mj = B[i], B[j]
    if mi == mj:
        manner = 0.0
    elif mi <= 2 and mj <= 2:
        manner = 0.35 * abs(mi - mj)
    elif mi >= 3 and mj >= 3:
        manner = 0.5
    else:
        manner = 0.8
    return min(1.0, 0.1 + 0.15 * min(abs(A[i] - A[j]), 3) + manner + 0.2 * (C[i] != C[j]) + second)


DIST = np.ones((NS + 1, NS + 1), np.float32)
for _i in range(NS):
    for _j in range(NS):
        DIST[_i, _j] = _distance(_i, _j)
DIST_STEPS = 20                                          # every distance above is a whole number of 1/20ths
IDIST = np.rint(DIST.astype(np.float64) * DIST_STEPS).astype(np.int32)   # exact integer costs; a gap costs 20


def cls(indices) -> str:
    return "".join(CH[i] for i in sorted(indices))


V_CLASS, C_CLASS = cls(VOWELS), cls(CONS)


def _pairs_pattern(pairs) -> str:
    """A regex alternative matching any of the given (first, second) sound pairs."""
    by_first: dict[int, list[int]] = {}
    for a, b in pairs:
        by_first.setdefault(a, []).append(b)
    return "|".join(f"{CH[a]}[{cls(bs)}]" for a, bs in sorted(by_first.items()))


def _onset_ok(a: int, b: int) -> bool:
    return a != b and (SONORITY[a] < SONORITY[b] or (a in SIBILANTS and b in STOPS))


def _coda_ok(a: int, b: int) -> bool:
    return a != b and (SONORITY[a] > SONORITY[b] or b in SIBILANTS or SONORITY[a] == SONORITY[b] == 1)


BAD_ONSETS = [(a, b) for a in CONS for b in CONS if not _onset_ok(a, b)]
BAD_CODAS = [(a, b) for a in CONS for b in CONS if not _coda_ok(a, b)]
ONSET_PAIRS = [(a, b) for a in CONS for b in CONS if _onset_ok(a, b)]
_BAD = re.compile("|".join([
    f"^(?:{_pairs_pattern(BAD_ONSETS)})",          # a word may not begin with a falling cluster
    f"(?:{_pairs_pattern(BAD_CODAS)})$",           # nor end in a rising one
    f"[{C_CLASS}](?:{_pairs_pattern(BAD_ONSETS)})",  # three consonants must end in a good onset
    f"[{C_CLASS}]{{4}}", f"[{V_CLASS}]{{3}}", r"(.)\1\1",
    f"^([{C_CLASS}])\\2", f"([{C_CLASS}])\\3$",
]))
_VOWEL = re.compile(f"[{V_CLASS}]")


def ok(word: str, longest: int = T.MAX_WORD, bad=None) -> bool:
    """Pronounceable: long enough, not too long, has a vowel, clusters that a mouth can manage (`bad`: a stricter
    pattern of what may not be said, a foundation's, used instead of the common one)."""
    return (T.MIN_WORD <= len(word) <= longest and _VOWEL.search(word) is not None
            and (bad or _BAD).search(word) is None)


def spell(word: str) -> str:
    """Readable spelling; an apostrophe parts two letters that would otherwise read as one sound."""
    out = []
    for ch in word:
        s = SPELL[CODE[ch]]
        if out and (out[-1][-1] + s[0]) in _DIGRAPHS:
            out.append("'")
        out.append(s)
    return "".join(out)


_DIGRAPHS = {s for s in SPELL if len(s) == 2 and s.isascii()}


def encode(tokens: list[str]) -> str:
    return "".join(CH[SOUNDS[t]] for t in tokens)


def palette_of(tokens: list[str]) -> list[int]:
    return sorted({SOUNDS[t] for t in tokens})


# ── sound changes ──
# A rule is a plain dict: {"k": kind, "L": left context, "R": right context, ...}; a context is a list of items,
# each "#" (word edge) or a list of sound indices. Kinds: "sub" {"map": [[from, to or -1 (lost)], …]},
# "ins" {"s": sound}, "seq" {"from": [a, b], "to": [c, …]}, "degem" {"c": [sounds]}. "t" names the template.

def _env(items) -> str:
    return "".join("#" if x == "#" else f"[{cls(x)}]" for x in items)


def compile_rule(rule: dict):
    left = f"(?<={_env(rule['L'])})" if rule["L"] else ""
    right = f"(?={_env(rule['R'])})" if rule["R"] else ""
    kind = rule["k"]
    if kind == "sub":
        table = {CH[a]: (CH[b] if b >= 0 else "") for a, b in rule["map"]}
        pattern = re.compile(left + f"[{''.join(table)}]" + right)
        return pattern, (lambda m: table[m.group()])
    if kind == "ins":
        return re.compile(left + right), CH[rule["s"]]
    if kind == "seq":
        return re.compile(left + "".join(CH[i] for i in rule["from"]) + right), "".join(CH[i] for i in rule["to"])
    if kind == "degem":
        return re.compile(f"([{cls(rule['c'])}])\\1"), r"\1"
    raise ValueError(kind)


def apply(compiled, lex: str, longest: int = T.MAX_WORD, bad=None) -> str:
    """Apply one change to every word of a joined lexicon. Where the result would be unpronounceable the word keeps
    its old form (the change is blocked there, which is itself regular: it depends only on the sounds)."""
    pattern, repl = compiled
    new = pattern.sub(repl, lex)
    if new == lex:
        return lex
    old_words, new_words = lex.split("#"), new.split("#")
    for i, w in enumerate(new_words):
        if w != old_words[i] and not ok(w, longest, bad):
            new_words[i] = old_words[i]
    return "#".join(new_words)


def describe(rule: dict) -> str:
    """A rule in the usual notation, e.g. "p t k > b d g / V_V"."""
    def env(items):
        return "".join("#" if x == "#" else ("V" if sorted(x) == VOWELS else "C" if sorted(x) == CONS else
                       (TOKEN[x[0]] if len(x) == 1 else "[" + " ".join(TOKEN[i] for i in x) + "]")) for x in items)
    k = rule["k"]
    if k == "sub":
        src = " ".join(TOKEN[a] for a, _ in rule["map"])
        dst = " ".join(TOKEN[b] if b >= 0 else "0" for _, b in rule["map"])
    elif k == "ins":
        src, dst = "0", TOKEN[rule["s"]]
    elif k == "seq":
        src, dst = "".join(TOKEN[i] for i in rule["from"]), "".join(TOKEN[i] for i in rule["to"])
    else:
        return "CC > C (double consonants simplified)"
    where = f" / {env(rule['L'])}_{env(rule['R'])}" if rule["L"] or rule["R"] else ""
    return f"{src} > {dst}{where}"


def _twin(pal: set, i: int, place=None, manner=None, voice=None, height=None, back=None, rounded=None,
          second=None):
    """The sound of the palette that differs from i only in the features given (place may move by one)."""
    want_d = second if second is not None else D[i]
    if KIND[i]:
        want = (height if height is not None else A[i], back if back is not None else B[i],
                rounded if rounded is not None else C[i])
        for j in pal:
            if KIND[j] and (A[j], B[j], C[j]) == want and D[j] == want_d and j != i:
                return j
        return None
    pl = place if place is not None else A[i]
    want_m = manner if manner is not None else B[i]
    want_v = voice if voice is not None else C[i]
    for spread in (0, 1):
        for j in sorted(pal):
            if (not KIND[j] and B[j] == want_m and C[j] == want_v and D[j] == want_d and abs(A[j] - pl) == spread
                    and j != i):
                return j
    return None


def _nearest(pal, i: int, same_kind=True):
    best, bd = None, 9.0
    for j in sorted(pal):
        if j != i and (not same_kind or KIND[j] == KIND[i]) and DIST[i, j] < bd:
            best, bd = j, DIST[i, j]
    return best


def adapt(word: str, allowed: set[int]) -> str:
    """Replace every sound the hearer lacks by the nearest one they have."""
    out = []
    for ch in word:
        i = CODE[ch]
        if i not in allowed:
            j = _nearest(allowed, i) if any(KIND[k] == KIND[i] for k in allowed) else _nearest(allowed, i, False)
            i = j if j is not None else i
        out.append(CH[i])
    return "".join(out)


def repair(word: str, vowel: int, longest: int = T.MAX_WORD, bad=None) -> str | None:
    """Make a word pronounceable by breaking clusters with a vowel and trimming; None if it cannot be done."""
    v = CH[vowel]
    for _ in range(8):
        if len(word) > longest:
            word = word[:longest]
        if ok(word, longest, bad):
            return word
        if _VOWEL.search(word) is None or len(word) < T.MIN_WORD:
            word = word + v
            continue
        m = (bad or _BAD).search(word)
        if m is None:
            return None
        s, e = m.start(), m.end()
        chunk = word[s:e]
        if KIND[CODE[chunk[0]]] and len(chunk) >= 3 and all(KIND[CODE[c]] for c in chunk[:3]):
            word = word[:s + 1] + word[s + 2:]            # three vowels: drop the middle one
        elif len(chunk) >= 3 and chunk[0] == chunk[1] == chunk[2]:
            word = word[:s] + word[s + 1:]
        else:
            cut = s + 1 if s == 0 or e == len(word) or len(chunk) <= 2 else s + 2
            word = word[:cut] + v + word[cut:]
    return word if ok(word, longest, bad) else None


def lexicon_sounds(lex: str) -> set[int]:
    return {CODE[c] for c in set(lex) if c != "#"}


def mean_length(lex: str) -> float:
    n = lex.count("#") - 1
    return (len(lex) - n - 1) / max(n, 1)


def commonest_vowel(lex: str) -> int:
    counts = [(lex.count(CH[v]), -v) for v in VOWELS]
    best = max(counts)
    return -best[1] if best[0] > 0 else SOUNDS["a"]


# ── templates of natural sound changes ──

SHORTEN = {"apocope", "syncope", "final_c", "h_loss", "degem", "monophthong"}
LENGTHEN = {"epenthesis", "paragoge", "prothesis", "hiatus"}
TEMPLATES = {          # name: base weight
    "voicing": 1.0, "spirant": 0.9, "devoice": 0.7, "palatal": 0.8, "vowel": 2.6, "apocope": 0.6,
    "syncope": 0.6, "final_c": 0.6, "h_loss": 0.5, "debuccal": 0.5, "assimilate": 1.0, "degem": 0.5,
    "epenthesis": 0.5, "paragoge": 0.35, "prothesis": 0.2, "glide": 0.4, "monophthong": 0.6, "hiatus": 0.3,
    "fortition": 0.4, "liquid": 0.6, "rhotacism": 0.3, "series": 0.35, "nasal": 0.4, "umlaut": 0.5,
    "reintroduce": 0.0,       # weight set by how many of the species' sounds are missing
    "nasalise": 0.0, "soften": 0.0,     # only where a foundation leans to them (tongues_found.STYLE drift)
}


def _pick(rng, items, weights=None):
    items = list(items)
    if not items:
        return None
    if weights is None:
        return items[int(rng.integers(len(items)))]
    w = np.asarray(weights, np.float64)
    if w.sum() <= 0:
        return None
    return items[int(rng.choice(len(items), p=w / w.sum()))]


def _bigrams(lex: str, first: set, second: set) -> list[tuple[str, int]]:
    counts: dict[str, int] = {}
    for a, b in zip(lex, lex[1:]):
        if a != "#" and b != "#" and CODE[a] in first and CODE[b] in second:
            counts[a + b] = counts.get(a + b, 0) + 1
    return sorted(counts.items())


def propose(rng, palette: list[int], lex: str, target_len: float, drift: dict | None = None) -> dict | None:
    """One candidate sound change for a speech community, drawn from natural templates (`drift`: a foundation's
    leanings, multipliers on the template weights, or the weight itself for a template of weight 0)."""
    pal = set(palette)
    inv = lexicon_sounds(lex)
    vi = sorted(i for i in inv if KIND[i])
    ci = sorted(i for i in inv if not KIND[i])
    names = list(TEMPLATES)
    weights = np.array([TEMPLATES[n] for n in names])
    if drift:
        weights = np.array([TEMPLATES[n] * drift.get(n, 1.0) if TEMPLATES[n] > 0 else drift.get(n, 0.0)
                            for n in names])
    missing = len(pal - inv)
    weights[names.index("reintroduce")] = 0.5 * missing
    drift = mean_length(lex) - target_len
    if abs(drift) > T.LENGTH_BAND:
        lean = np.exp(T.LENGTH_PULL * (abs(drift) - T.LENGTH_BAND))
        for n_, name in enumerate(names):
            if name in (SHORTEN if drift > 0 else LENGTHEN):
                weights[n_] *= lean
            elif name in (LENGTHEN if drift > 0 else SHORTEN):
                weights[n_] /= lean
    name = _pick(rng, names, weights)
    rule = _TEMPLATE_FUNCS[name](rng, pal, inv, vi, ci, lex)
    if rule is not None:
        rule["t"] = name
    return rule


def _sub(mapping: dict, left=(), right=()):
    mapping = {a: b for a, b in mapping.items() if b is not None and a != b}
    if not mapping:
        return None
    return {"k": "sub", "map": [[int(a), int(b)] for a, b in sorted(mapping.items())],
            "L": [list(map(int, x)) if x != "#" else "#" for x in left],
            "R": [list(map(int, x)) if x != "#" else "#" for x in right]}


def _ctx(*items):
    return [x if x == "#" else sorted(int(i) for i in x) for x in items]


def t_voicing(rng, pal, inv, vi, ci, lex):
    src = [c for c in ci if B[c] <= 2 and C[c] == 0]
    if rng.random() < 0.5:
        src = [c for c in src if B[c] == 0]
    m = {c: _twin(pal, c, voice=1) for c in src}
    right = VOWELS if rng.random() < 0.7 else VOWELS + SONORANT
    return _sub(m, _ctx(VOWELS), _ctx(right))


def t_spirant(rng, pal, inv, vi, ci, lex):
    src = [c for c in ci if B[c] == 0 and (rng.random() < 0.5 or C[c] == 1)]
    m = {c: _twin(pal, c, manner=2) for c in src}
    r = rng.random()
    if r < 0.65:
        return _sub(m, _ctx(VOWELS), _ctx(VOWELS))
    if r < 0.85:
        return _sub(m, _ctx(VOWELS))
    return _sub(m)


def t_devoice(rng, pal, inv, vi, ci, lex):
    m = {c: _twin(pal, c, voice=0) for c in ci if B[c] <= 2 and C[c] == 1}
    return _sub(m, (), _ctx("#")) if rng.random() < 0.8 else _sub(m, (), _ctx([c for c in OBSTRUENT if C[c] == 0]))


def t_palatal(rng, pal, inv, vi, ci, lex):
    m = {}
    for c in ci:
        if A[c] in (2, 4) and B[c] in (0, 2):
            target = _twin(pal, c, place=3, manner=1 if B[c] == 0 else 2)
            if target is None:
                target = _twin(pal, c, place=2, manner=1 if B[c] == 0 else 2)
            m[c] = target
    if rng.random() < 0.5:
        m = {c: t for c, t in m.items() if A[c] == 4}
    front = HIGH_FRONT_V if rng.random() < 0.5 else FRONT_V
    return _sub(m, (), _ctx(front))


def t_vowel(rng, pal, inv, vi, ci, lex):
    if not vi:
        return None
    counts = [lex.count(CH[v]) + 1 for v in vi]
    v = _pick(rng, vi, counts)
    options = [_twin(pal, v, height=A[v] + d) for d in (-1, 1) if 0 <= A[v] + d <= 2]
    options += [_twin(pal, v, back=B[v] + d) for d in (-1, 1) if 0 <= B[v] + d <= 2]
    options += [_twin(pal, v, rounded=1 - C[v]), _nearest(pal, v)]
    options = sorted({o for o in options if o is not None})
    target = _pick(rng, options)
    if target is None:
        return None
    contexts = [((), ()), ((), ("#",)), ((), (CONS, "#")), ((), (NASALS,)), (("#",), ()),
                ((), (CONS, HIGH_FRONT_V)), ((), (LIQUIDS,)), ((CONS,), (CONS,))]
    weights = [0.35, 0.15, 0.1, 0.08, 0.05, 0.1, 0.07, 0.1]
    left, right = contexts[int(rng.choice(len(contexts), p=np.array(weights) / sum(weights)))]
    return _sub({v: target}, _ctx(*left), _ctx(*right))


def t_apocope(rng, pal, inv, vi, ci, lex):
    src = vi if rng.random() < 0.4 else [v for v in vi if A[v] < 2]
    if rng.random() < 0.3 and vi:
        src = [_pick(rng, vi)]
    return _sub({v: -1 for v in src}, _ctx(VOWELS, CONS), _ctx("#"))


def t_syncope(rng, pal, inv, vi, ci, lex):
    src = [v for v in vi if A[v] == 0] if rng.random() < 0.6 else [v for v in vi if A[v] < 2]
    return _sub({v: -1 for v in src}, _ctx(VOWELS, CONS), _ctx(CONS, VOWELS))


def t_final_c(rng, pal, inv, vi, ci, lex):
    group = _pick(rng, [STOPS, NASALS, FRICATIVES, LIQUIDS, CONS], [3, 2, 2, 1, 1])
    return _sub({c: -1 for c in ci if c in group}, _ctx(VOWELS), _ctx("#"))


def t_h_loss(rng, pal, inv, vi, ci, lex):
    src = [c for c in ci if A[c] >= 4 and B[c] == 2]
    if not src:
        return None
    src = [_pick(rng, src)] if rng.random() < 0.6 else src
    left, right = _pick(rng, [((), ()), ((VOWELS,), (VOWELS,)), (("#",), ()), ((), (CONS,))])
    return _sub({c: -1 for c in src}, _ctx(*left), _ctx(*right))


def t_debuccal(rng, pal, inv, vi, ci, lex):
    h = SOUNDS["h"]
    if h not in pal:
        h = _twin(pal, SOUNDS["kh"], manner=2)
        if h is None:
            return None
    src = [c for c in ci if B[c] == 2 and C[c] == 0 and c != h]
    if not src:
        return None
    src = [_pick(rng, src)]
    left, right = _pick(rng, [(("#",), ()), ((VOWELS,), (VOWELS,)), ((), (CONS,)), ((), ("#",))])
    return _sub({c: h for c in src}, _ctx(*left), _ctx(*right))


def t_assimilate(rng, pal, inv, vi, ci, lex):
    pairs = [(k, n) for k, n in _bigrams(lex, set(ci), set(ci)) if k[0] != k[1]]
    if not pairs:
        return None
    pair = _pick(rng, [k for k, _ in pairs], [n for _, n in pairs])
    a, b = CODE[pair[0]], CODE[pair[1]]
    r = rng.random()
    same = [c for c in ci if B[c] == B[a] and C[c] == C[a]]
    if B[a] == 3:
        return _sub({c: _twin(pal, c, place=A[b]) for c in same if A[c] != A[b]}, (), _ctx([b]))
    if r < 0.4:
        return _sub({c: b for c in same}, (), _ctx([b]))              # kt > tt
    if r < 0.6:
        return _sub({c: -1 for c in same}, (), _ctx([b]))             # kt > t
    if r < 0.8 and B[a] <= 2 and B[b] <= 2:
        return _sub({c: _twin(pal, c, voice=C[b]) for c in same if C[c] != C[b]}, (), _ctx([b]))
    return _sub({b: -1}, _ctx([a]), ()) if B[b] >= 4 else None                 # kr > k


def t_degem(rng, pal, inv, vi, ci, lex):
    if not any(a == b and CODE[a] in ci for a, b in zip(lex, lex[1:]) if a != "#"):
        return None
    return {"k": "degem", "c": sorted(int(c) for c in ci), "L": [], "R": []}


def _epenthetic(rng, vi, lex):
    if not vi:
        return None
    return commonest_vowel(lex) if rng.random() < 0.6 else _pick(rng, vi)


def t_epenthesis(rng, pal, inv, vi, ci, lex):
    pairs = _bigrams(lex, set(ci), set(ci))
    v = _epenthetic(rng, vi, lex)
    if not pairs or v is None:
        return None
    pair = _pick(rng, [k for k, _ in pairs], [n for _, n in pairs])
    a, b = CODE[pair[0]], CODE[pair[1]]
    left = [c for c in CONS if B[c] == B[a]] if rng.random() < 0.6 else CONS
    return {"k": "ins", "s": int(v), "L": _ctx(left), "R": _ctx([c for c in CONS if B[c] == B[b]])}


def t_paragoge(rng, pal, inv, vi, ci, lex):
    v = _epenthetic(rng, vi, lex)
    if v is None:
        return None
    left = CONS if rng.random() < 0.5 else _pick(rng, [STOPS, OBSTRUENT, SONORANT, CONS])
    return {"k": "ins", "s": int(v), "L": _ctx(left), "R": ["#"]}


def t_prothesis(rng, pal, inv, vi, ci, lex):
    v = _epenthetic(rng, vi, lex)
    if v is None:
        return None
    return {"k": "ins", "s": int(v), "L": ["#"], "R": _ctx(SIBILANTS, CONS)}


def t_glide(rng, pal, inv, vi, ci, lex):
    m = {}
    for v in vi:
        if A[v] == 0:
            g = SOUNDS["j"] if B[v] == 0 else SOUNDS["w"]
            if g in pal:
                m[v] = g
    return _sub(m, (), _ctx(VOWELS))


def t_monophthong(rng, pal, inv, vi, ci, lex):
    pairs = [(k, n) for k, n in _bigrams(lex, set(vi), set(vi)) if k[0] != k[1]]
    if not pairs:
        return None
    pair = _pick(rng, [k for k, _ in pairs], [n for _, n in pairs])
    a, b = CODE[pair[0]], CODE[pair[1]]
    h, bk = round((A[a] + A[b]) / 2), round((B[a] + B[b]) / 2)
    best = min((j for j in pal if KIND[j]), key=lambda j: (abs(A[j] - h) + abs(B[j] - bk), j))
    return {"k": "seq", "from": [int(a), int(b)], "to": [int(best)], "L": [], "R": []}


def t_hiatus(rng, pal, inv, vi, ci, lex):
    glides = [g for g in (SOUNDS["j"], SOUNDS["w"], SOUNDS["h"]) if g in pal]
    if not glides or not _bigrams(lex, set(vi), set(vi)):
        return None
    return {"k": "ins", "s": int(_pick(rng, glides)), "L": _ctx(VOWELS), "R": _ctx(VOWELS)}


def t_fortition(rng, pal, inv, vi, ci, lex):
    m = {}
    for c in ci:
        if B[c] == 6:
            m[c] = _twin(pal, c, manner=_pick(rng, [0, 1, 2])) or _twin(pal, c, manner=2)
    m = {c: t for c, t in m.items() if t is not None}
    if not m:
        return None
    c = _pick(rng, sorted(m))
    return _sub({c: m[c]}, _ctx("#") if rng.random() < 0.5 else (), ())


def t_liquid(rng, pal, inv, vi, ci, lex):
    liquids = [c for c in ci if c in LIQUIDS]
    if not liquids:
        return None
    c = _pick(rng, liquids)
    others = [x for x in pal if x in LIQUIDS and x != c] or [x for x in pal if B[x] == 6 or x in NASALS]
    target = _pick(rng, others)
    left, right = _pick(rng, [((), ()), ((), ("#",)), ((CONS,), ()), ((VOWELS,), (VOWELS,))])
    return _sub({c: target}, _ctx(*left), _ctx(*right))


def t_rhotacism(rng, pal, inv, vi, ci, lex):
    r = SOUNDS["r"] if SOUNDS["r"] in pal else next((x for x in pal if x in LIQUIDS), None)
    src = [c for c in ci if c in SIBILANTS or (B[c] == 2 and C[c] == 1)]
    if r is None or not src:
        return None
    return _sub({_pick(rng, src): r}, _ctx(VOWELS), _ctx(VOWELS))


def t_series(rng, pal, inv, vi, ci, lex):
    r = rng.random()
    if r < 0.4:
        m = {c: _twin(pal, c, manner=2) for c in ci if B[c] == 0 and C[c] == 0}          # p t k > f th x
    elif r < 0.7:
        m = {c: _twin(pal, c, voice=0) for c in ci if B[c] == 0 and C[c] == 1}          # b d g > p t k
    else:
        m = {c: _twin(pal, c, place=3 if A[c] == 4 else 4) for c in ci if B[c] == 0 and A[c] in (4, 5)}
    return _sub(m)


def t_nasal(rng, pal, inv, vi, ci, lex):
    nas = [c for c in ci if c in NASALS]
    if not nas:
        return None
    n = SOUNDS["n"] if SOUNDS["n"] in pal else _pick(rng, sorted(x for x in pal if x in NASALS))
    return _sub({c: n for c in nas if c != n}, (), _ctx("#"))


def t_umlaut(rng, pal, inv, vi, ci, lex):
    m = {v: _twin(pal, v, back=0) or _twin(pal, v, back=0, rounded=0) for v in vi if B[v] > 0}
    if rng.random() < 0.5 and m:
        keep = _pick(rng, sorted(m))
        m = {keep: m[keep]}
    return _sub(m, (), _ctx(CONS, HIGH_FRONT_V))


def t_reintroduce(rng, pal, inv, vi, ci, lex):
    missing = sorted(pal - inv)
    if not missing:
        return None
    m = _pick(rng, missing)
    present = [i for i in inv if KIND[i] == KIND[m]]
    if not present:
        return None
    src = min(present, key=lambda i: (DIST[i, m], i))
    if KIND[m]:
        contexts = [((), ("#",)), ((), (NASALS,)), ((), (CONS, "#")), ((CONS,), (CONS,)), ((), (LIQUIDS,))]
    else:
        contexts = [((VOWELS,), (VOWELS,)), (("#",), ()), ((), ("#",)), ((), (FRONT_V,)), ((), (BACK_V,)),
                    ((NASALS,), ()), ((), (CONS,))]
    left, right = _pick(rng, contexts)
    return _sub({src: m}, _ctx(*left), _ctx(*right))


_TEMPLATE_FUNCS = {name: globals()[f"t_{name}"] for name in TEMPLATES if f"t_{name}" in globals()}


# ── making words ──

def make_word(rng, cons: list[int], cw, vowels: list[int], vw, syllables: int, coda: float, cluster: float,
              onsets: set | None = None) -> str:
    """A fresh word from a community's sounds and syllable habits (not checked)."""
    out = []
    for s in range(syllables):
        if s > 0 or rng.random() < 0.85:
            c1 = cons[int(rng.choice(len(cons), p=cw))]
            out.append(c1)
            if rng.random() < cluster:
                follow = [c for c in cons if (c1, c) in (onsets or ())]
                if follow:
                    out.append(follow[int(rng.integers(len(follow)))])
        out.append(vowels[int(rng.choice(len(vowels), p=vw))])
        if rng.random() < coda:
            out.append(cons[int(rng.choice(len(cons), p=cw))])
    return "".join(CH[i] for i in out)


ONSETS = set(ONSET_PAIRS)


def coin(rng, lex: str, traits: dict, syllables: int, longest: int = T.MAX_WORD) -> str:
    """A new word that sounds like the rest of the lexicon (sound frequencies taken from it)."""
    counts: dict[int, int] = {}
    for ch in lex:
        if ch != "#":
            counts[CODE[ch]] = counts.get(CODE[ch], 0) + 1
    cons = sorted(i for i in counts if not KIND[i])
    vowels = sorted(i for i in counts if KIND[i])
    if not cons or not vowels:
        return CH[SOUNDS["t"]] + CH[SOUNDS["a"]]
    cw = np.array([counts[i] for i in cons], np.float64)
    vw = np.array([counts[i] for i in vowels], np.float64)
    for _ in range(20):
        w = make_word(rng, cons, cw / cw.sum(), vowels, vw / vw.sum(), syllables, traits["coda"], traits["cluster"],
                      ONSETS)
        if ok(w, longest):
            return w
    return repair(w, vowels[int(np.argmax(vw))], longest) or (CH[cons[0]] + CH[vowels[0]])
