"""A small grammar for every language, read from its history and never part of it: nothing here draws on the run's
chance, changes a word or is saved, so the same history gives the same grammar and no grammar changes a history.

What a language has:
- **order** of subject, verb and object, and of owner and thing owned; adjectives stand where the language's place
  names put them (see tongues: head_first);
- a **plural**, a **past** and a **future**, each an ending, a beginning, a little word before or after, or nothing;
- **not**, before or after the verb, and for some a word that makes a **question**.

A founding language takes these from its foundation (an invented one draws them); a daughter language has its
mother's, now and then with one thing changed. The endings and little words are worn-down forms of ordinary words
("many" for the plural, "come" for the future …), as real ones often are. A daughter shows its mother's marker
after its own sound changes; if the word it was worn from has since been replaced, the old marker stays.

`parse` reads a narrow kind of English ("the old dog did not see two fish") into a clause, and `say` puts a clause
into a language. It is for mottos, greetings and inscriptions, not for translating free text.
"""

from __future__ import annotations

import re

from . import rng
from . import tongues_found as F
from . import tongues_sounds as P
from . import tongues_tuning as T
from . import extended as X
from . import vocabulary as V
from .tongues_words import MEANINGS, PART_OF

ORDERS = ("SOV", "SVO", "VSO")
ROLES = ("plural", "past", "future", "question")
SOURCES = {"plural": ("many", "all", "some"), "past": ("old", "far", "die"), "future": ("come", "walk", "near"),
           "question": ("what", "how", "who")}
# order, owner ("first": the owner stands before the thing owned), plural, past, future, not, question
STYLE = {
    "english": ("SVO", "first", "suffix", "suffix", "before", "after", "none"),
    "german": ("SOV", "last", "suffix", "suffix", "before", "after", "none"),
    "french": ("SVO", "last", "suffix", "suffix", "suffix", "after", "before"),
    "latin": ("SOV", "last", "suffix", "suffix", "suffix", "before", "after"),
    "russian": ("SVO", "last", "suffix", "suffix", "before", "before", "none"),
    "swahili": ("SVO", "last", "prefix", "prefix", "prefix", "before", "none"),
    "japanese": ("SOV", "first", "none", "suffix", "none", "after", "after"),
    "polynesian": ("VSO", "last", "before", "before", "before", "before", "before"),
}
# chance that a daughter language differs from its mother in each
CHANGE = {"order": 0.05, "owner": 0.04, "plural": 0.06, "past": 0.05, "future": 0.07, "negation": 0.04,
          "question": 0.05}
DRIFT = {"suffix": ("after", "none"), "prefix": ("before", "none"), "after": ("suffix",), "before": ("prefix",),
         "none": ("after", "before")}
FIELDS = ("order", "owner", "plural", "past", "future", "negation", "question")


def _chance(t, what: str, lid: int, salt: int = 0) -> float:
    return float(rng.uniform(t.seed, f"grammar/{what}", 0, [lid], salt)[0])


def _pick(t, what: str, lid: int, options):
    return options[int(_chance(t, what, lid, 1) * len(options))]


def lineage(t, lid: int) -> list[int]:
    """The language and its forebears, the founding one first."""
    out = [lid]
    while t.l_parent[out[-1]] >= 0:
        out.append(t.l_parent[out[-1]])
    return out[::-1]


def traits(t, lid: int) -> dict:
    """How the language puts words together (see FIELDS), and whether its adjectives follow the noun."""
    chain = lineage(t, lid)
    root = chain[0]
    foundation = t.foundation_of(root)
    if foundation in STYLE:
        have = dict(zip(FIELDS, STYLE[foundation]))
    else:
        options = {"order": ORDERS, "owner": ("first", "last"), "plural": ("suffix", "prefix", "after", "none"),
                   "past": ("suffix", "prefix", "before", "after"), "future": ("suffix", "before", "after", "none"),
                   "negation": ("before", "after"), "question": ("before", "after", "none")}
        have = {k: _pick(t, k, root, options[k]) for k in FIELDS}
    for child in chain[1:]:
        for field in FIELDS:
            if _chance(t, field, child) >= CHANGE[field]:
                continue
            if field == "order":
                k = ORDERS.index(have[field])
                have[field] = ORDERS[1] if k != 1 else _pick(t, field, child, (ORDERS[0], ORDERS[2]))
            elif field in ("owner", "negation"):
                a, b = ("first", "last") if field == "owner" else ("before", "after")
                have[field] = b if have[field] == a else a
            else:
                have[field] = _pick(t, field, child, DRIFT[have[field]])
    have["adjective_last"] = bool(t._language_parts(lid)[3])
    return have


# ── the endings and little words ──
def _vowel(c: str) -> bool:
    return bool(P.KIND[P.CODE[c]])


def _head(word: str) -> str:
    """The first syllable: what a beginning or a little word is worn down to."""
    k = next((i for i, c in enumerate(word) if _vowel(c)), None)
    if k is None:
        return word[:2]
    return word[:k + 1] if k else word[:2]


def _tail(word: str) -> str:
    """The last syllable: what an ending is worn down to."""
    k = next((i for i in range(len(word) - 1, -1, -1) if _vowel(word[i])), None)
    if k is None:
        return word[-2:]
    if k < len(word) - 1:                                    # ends in consonants: the vowel and what follows
        return word[k:k + 3]
    j = k
    while j and _vowel(word[j - 1]):
        j -= 1
    return word[max(j - 1, 0):]


def marker(t, lid: int, role: str, strategy: str) -> str:
    """The sounds of a marker in a language (see the module's note), "" when it marks nothing."""
    if strategy == "none":
        return ""
    chain = lineage(t, lid)
    meaning = _pick(t, f"source/{role}", chain[0], SOURCES[role])
    at = t._at[meaning]
    wear = _tail if strategy == "suffix" else _head
    steps = [(t.l_origin[x], t.l_origin_roots.get(x)) for x in chain if x in t.l_origin]
    words, roots, _ = t._language_lexicon(lid)
    steps.append((words, roots))                             # as it is now
    form, source = "", None
    for lex, ids in steps:
        word = lex[1:-1].split("#")[at]
        root = None if ids is None else int(ids[at])
        if not form or root == source:
            form, source = wear(word), root
    now = set(words) - {"#"}
    form = P.adapt(form, sorted(P.CODE[c] for c in now)) or form
    f = t._language_parts(lid)[2]
    shape = t.foundations[f].bad_re if f >= 0 else P._BAD
    if strategy in ("before", "after") and shape.search(form):       # a little word must be sayable on its own
        vowel = P.CH[t.foundations[f].epenthetic] if f >= 0 else P.CH[P.SOUNDS["a"]]
        short = form
        while short and not _vowel(short[-1]):                  # what cannot end a word is dropped …
            short = short[:-1]
        form = next((w for w in (short, form + vowel, short[-1:]) if w and not shape.search(w)), form)   # … or said on
    return form


class Speech:
    """One language: its words as spoken now (or last), its grammar and how it writes."""

    def __init__(self, t, lid: int):
        if not 0 <= lid < len(t.l_name):
            raise ValueError("no such language")
        self.t, self.lid, self.name = t, lid, t.l_name[lid]
        self.words, self.lex, f, _ = t._language_parts(lid)
        self.foundation = t.foundation_of(lid)
        fd = t.foundations[f] if f >= 0 else None
        self.shape = fd.bad_re if fd else P._BAD
        self.vowel = P.CH[fd.epenthetic] if fd else next((c for c in self.words[t._at["water"]] if _vowel(c)),
                                                   P.CH[P.SOUNDS["a"]])
        self.traits = traits(t, lid)
        self.markers = {role: marker(t, lid, role, self.traits[role]) for role in ROLES}

    def word(self, meaning: str) -> str:
        at = self.t._at.get(meaning)
        return self.words[at] if at is not None else X.of(self.t).word(self.lid, meaning)[0]

    def write(self, sounds: str) -> str:
        return F.spell(sounds, self.foundation)

    def attach(self, stem: str, affix: str, side: str) -> str:
        """The written form of a word with an ending (side "suffix") or a beginning ("prefix"). Where the two
        cannot be said together, a vowel is put between or one dropped; failing that they are written apart."""
        a, b = (stem, affix) if side == "suffix" else (affix, stem)
        tries = [a + b]
        if _vowel(a[-1]) and _vowel(b[0]):
            tries += [a + b[1:], a[:-1] + b] if side == "suffix" else [a[:-1] + b, a + b[1:]]
        else:
            tries.append(a + self.vowel + b)
        for form in tries:
            if form != stem and P.ok(form, T.MAX_WORD + 4, self.shape) and not F.rude(self.write(form)):
                return self.write(form)
        return f"{self.write(a)}-{self.write(b)}"

    def marked(self, items: list, role: str, tag: str) -> list:
        """items (written word, gloss) of a one-word phrase, with a role's mark on it."""
        how, mark = self.traits[role], self.markers[role]
        (word, gloss, sounds), = items
        if how in ("suffix", "prefix"):
            joined = self.attach(sounds, mark, how)
            return [(joined, f"{gloss}-{tag}" if how == "suffix" else f"{tag}-{gloss}", sounds)]
        if how == "before":
            return [(self.write(mark), tag, mark)] + items
        if how == "after":
            return items + [(self.write(mark), tag, mark)]
        return [(word, gloss, sounds)]

    def one(self, meaning: str) -> list:
        sounds = self.word(meaning)
        return [(self.write(sounds), meaning, sounds)]

    def noun_phrase(self, np: dict) -> list:
        noun = self.one(np["head"])
        if np.get("plural"):
            noun = self.marked(noun, "plural", "PL")
        last = self.traits["adjective_last"]
        adjectives = [w for a in np.get("adjectives", ()) for w in self.one(a)]
        noun = noun + adjectives if last else adjectives + noun
        if np.get("count"):
            count = self.one(np["count"])
            noun = noun + count if last else count + noun
        if np.get("owner"):
            owner = self.noun_phrase(np["owner"])
            noun = owner + noun if self.traits["owner"] == "first" else noun + owner
        return noun

    def verb_phrase(self, clause: dict) -> list:
        verb = self.one(clause["verb"])
        tense = clause.get("tense")
        if tense in ("past", "future"):
            verb = self.marked(verb, tense, tense.upper()[:3] if tense == "future" else "PAST")
        if clause.get("negated"):
            no = self.one("not")
            verb = no + verb if self.traits["negation"] == "before" else verb + no
        return verb

    def clause(self, clause: dict) -> list:
        """The clause as (written word, gloss) pairs, in the language's order."""
        part = {"S": self.noun_phrase(clause["subject"]) if clause.get("subject") else [],
                "O": self.noun_phrase(clause["object"]) if clause.get("object") else [], "V": []}
        if clause.get("verb"):
            part["V"] = self.verb_phrase(clause)
        elif clause.get("quality"):                       # "the stone is old": no word for "is"
            quality = self.one(clause["quality"])
            if clause.get("tense") in ("past", "future"):
                quality = self.marked(quality, clause["tense"], "FUT" if clause["tense"] == "future" else "PAST")
            if clause.get("negated"):
                no = self.one("not")
                quality = no + quality if self.traits["negation"] == "before" else quality + no
            part["V"] = quality
        order = self.traits["order"] if clause.get("verb") else ("VSO" if self.traits["order"] == "VSO" else "SVO")
        out = [w for key in order for w in part[key]]
        for adverb in clause.get("adverbs", ()):
            out += self.one(adverb)
        if clause.get("question") and not clause.get("wh") and self.markers["question"]:  # (a wh-word is enough)
            q = [(self.write(self.markers["question"]), "Q", self.markers["question"])]
            out = q + out if self.traits["question"] == "before" else out + q
        return [(w, g) for w, g, _ in out]

    def say(self, clause: dict) -> dict:
        pairs = self.clause(clause)
        text = " ".join(w for w, _ in pairs)
        first = 1 if text.startswith("ʻ") else 0
        text = text[:first] + text[first:first + 1].upper() + text[first + 1:]
        return {"text": text + ("?" if clause.get("question") else "."), "words": [w for w, _ in pairs],
                "gloss": [g for _, g in pairs]}

    def describe(self) -> list[str]:
        """The grammar in plain sentences."""
        tr = self.traits
        order = {"SOV": "subject, object, verb", "SVO": "subject, verb, object", "VSO": "verb, subject, object"}
        out = [f"Sentences run {order[tr['order']]}.",
               f"Adjectives and numbers stand {'after' if tr['adjective_last'] else 'before'} the noun.",
               f"An owner stands {'before' if tr['owner'] == 'first' else 'after'} the thing owned."]
        for role, label in (("plural", "The plural"), ("past", "The past"), ("future", "The future")):
            how = tr[role]
            if how == "none":
                out.append(f"{label} is not marked.")
                continue
            written = self.write(self.markers[role])
            out.append({"suffix": f"{label} is the ending -{written}.",
                        "prefix": f"{label} is the beginning {written}-.",
                        "before": f"{label} is shown by {written} before the word.",
                        "after": f"{label} is shown by {written} after the word."}[how])
        out.append(f"“Not” is {self.write(self.word('not'))}, {tr['negation']} the verb.")
        if tr["question"] == "none":
            out.append("A question is asked by the voice alone.")
        else:
            where = "begins" if tr["question"] == "before" else "ends"
            out.append(f"A question {where} with {self.write(self.markers['question'])}.")
        return out


# ── a narrow English ──
PRONOUNS = {"i": "I", "me": "I", "you": "you", "he": "he", "him": "he", "she": "he", "her": "he", "it": "he",
            "we": "we", "us": "we", "they": "they", "them": "they"}
OWNERS = {"my": "I", "your": "you", "his": "he", "her": "he", "its": "he", "our": "we", "their": "they"}
SYNONYMS = {"large": "big", "little": "small", "people": "person", "folk": "person", "great": "big",
            "stream": "river", "ocean": "sea", "wood": "forest", "woods": "forest", "path": "road", "beast": "animal",
            "hot": "warm", "soil": "earth", "ground": "earth", "coast": "shore", "gray": "grey", "harbor": "harbour",
            "armor": "armour", "neighbor": "neighbour", "color": "colour"}
PLURALS = {"men": "man", "women": "woman", "children": "child", "wives": "wife", "feet": "foot", "teeth": "tooth",
           "lice": "louse", "leaves": "leaf", "fish": "fish", "people": "person", "knives": "knife",
           "wolves": "wolf", "calves": "calf", "thieves": "thief", "loaves": "loaf", "shelves": "shelf",
           "lives": "life", "elves": "elf", "dwarves": "dwarf", "geese": "goose", "mice": "mouse",
           "oxen": "ox", "sheep": "sheep", "deer": "deer", "salmon": "salmon", "trout": "trout"}
PASTS = {"saw": "see", "seen": "see", "ate": "eat", "eaten": "eat", "drank": "drink", "slept": "sleep",
         "knew": "know", "thought": "think", "heard": "hear", "gave": "give", "held": "hold", "came": "come",
         "sat": "sit", "stood": "stand", "fell": "fall", "flew": "fly", "swam": "swim", "fought": "fight",
         "sang": "sing", "said": "say", "threw": "throw", "bit": "bite", "blew": "blow", "froze": "freeze",
         "dug": "dig", "died": "die", "lay down": "lie down", "bitten": "bite", "known": "know", "given": "give",
         "hit": "hit", "cut": "cut", "split": "split", "went": "go", "gone": "go", "ran": "run", "rode": "ride",
         "ridden": "ride", "rose": "rise", "risen": "rise", "sank": "sink", "slid": "slide", "spun": "spin",
         "shook": "shake", "bent": "bend", "knelt": "kneel", "woke": "wake", "wept": "weep", "spoke": "speak",
         "spoken": "speak", "told": "tell", "wrote": "write", "written": "write", "drew": "draw", "taught": "teach",
         "forgot": "forget", "understood": "understand", "chose": "choose", "chosen": "choose", "fed": "feed",
         "grew": "grow", "grown": "grow", "shrank": "shrink", "swore": "swear", "sworn": "swear", "made": "make",
         "built": "build", "broke": "break", "broken": "broken", "brought": "bring", "took": "take",
         "taken": "take", "sent": "send", "kept": "keep", "lost": "lose", "found": "find", "sought": "seek",
         "hid": "hide", "hidden": "hide", "laid": "lay", "wove": "weave", "woven": "weave", "ground": "grind",
         "bought": "buy", "sold": "sell", "paid": "pay", "lent": "lend", "stole": "steal", "stolen": "steal",
         "struck": "strike", "shot": "shoot", "slew": "slay", "slain": "slay", "won": "win", "fled": "flee",
         "led": "lead", "bound": "bind", "drove": "drive", "wrung": "wring", "began": "begin", "became": "become",
         "shone": "shine", "set": "set", "put": "put", "shut": "shut"}
QUANTITIES = ("one", "two", "three", "four", "five", "many", "few", "some", "all", "other", "this", "that") + V.NUMBERS
ADVERBS = ("here", "there", "where", "when", "how")
ASKING = ("who", "what", "where", "when", "how")
KNOWN = {**PART_OF, **V.PART_OF_WIDER}
NOUNS = {m for m, kind in KNOWN.items() if kind == "N"}
VERBS = {m for m, kind in KNOWN.items() if kind == "V"}
ADJECTIVES = {m for m, kind in KNOWN.items() if kind == "A"}
MOST_TEXT = 200


def _noun(word: str):
    """(meaning, plural) for an English noun, or None."""
    if word in PLURALS and PLURALS[word] in NOUNS:
        return PLURALS[word], word != "fish"
    word = SYNONYMS.get(word) or word
    if word in NOUNS:
        return word, False
    for end, put in (("ies", "y"), ("es", ""), ("s", "")):
        if word.endswith(end):
            base = word[:-len(end)] + put
            base = SYNONYMS.get(base) or base
            if base in NOUNS:
                return base, True
    return None


def _verb(word: str):
    """(meaning, is past) for an English verb form, or None."""
    if word in PASTS and PASTS[word] in VERBS:
        return PASTS[word], word not in ("hit", "cut", "split")
    if word in VERBS:
        return word, False
    for end, puts, past in (("ied", ("y",), True), ("ed", ("", "e"), True), ("ies", ("y",), False),
                            ("es", ("", "e"), False), ("s", ("",), False)):
        if word.endswith(end):
            stem = word[:-len(end)]
            for base in [stem + p for p in puts] + ([stem[:-1]] if past and stem[-2:-1] == stem[-1:] else []):
                if base in VERBS:
                    return base, past
    return None


def parse(text: str) -> dict:
    """A short English sentence as a clause: [owner] [number] [adjectives] noun, a verb or "is" with an adjective,
    then an object; "not", "did", "will" and a question mark are understood. Raises ValueError saying what it
    could not read."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("write a short sentence")
    if len(text) > MOST_TEXT:
        raise ValueError("too long: a short sentence only")
    plain = text.lower().replace("’", "'")
    question = "?" in plain
    plain = re.sub(r"\b(don't|doesn't)\b", "not", plain)
    plain = plain.replace("didn't", "did not").replace("won't", "will not").replace("isn't", "is not")
    plain = plain.replace("aren't", "are not").replace("wasn't", "was not").replace("lie down", "lie_down")
    tokens = [w.replace("lie_down", "lie down") for w in re.findall(r"[a-z_]+(?:'s)?", plain)]
    clause: dict = {"tense": "present", "negated": False, "question": question, "adverbs": []}
    phrase: dict = {}

    def close(head: str, plural: bool):
        nonlocal phrase
        np = {**phrase, "head": head, "plural": plural or np_plural(phrase)}
        phrase = {}
        place(np)

    def np_plural(p):
        return p.get("count") in ("two", "three", "four", "five", "many", "few", "some", "all") + V.NUMBERS

    def place(np):
        if "verb" in clause or "copula" in clause and "subject" in clause:
            if "object" in clause:
                raise ValueError("one object at most")
            clause["object"] = np
        elif "subject" in clause:
            raise ValueError("I can read only one subject before the verb")
        else:
            clause["subject"] = np

    k = 0
    while k < len(tokens):
        w = tokens[k]
        k += 1
        after = tokens[k] if k < len(tokens) else None
        if w in ("the", "a", "an", "to", "at", "please"):
            continue
        if w in ("will", "shall"):
            clause["tense"] = "future"
        elif w == "did":
            clause["tense"] = "past"
        elif w in ("do", "does"):
            continue
        elif w == "not":
            clause["negated"] = True
        elif w in ("is", "are", "am", "be", "was", "were"):
            clause["copula"] = True
            if w in ("was", "were"):
                clause["tense"] = "past"
        elif w.endswith("'s") and _noun(w[:-2]):
            head, plural = _noun(w[:-2])
            phrase = {"owner": {**phrase, "head": head, "plural": plural}}
        elif w in OWNERS and after is not None and (_noun(after) or after in ADJECTIVES or after in QUANTITIES):
            phrase["owner"] = {"head": OWNERS[w]}
        elif w in PRONOUNS:
            place({"head": PRONOUNS[w]})
        elif w in ASKING and not phrase:
            clause["question"] = clause["wh"] = True
            if w in ADVERBS:
                clause["adverbs"].append(w)
            else:
                clause["asked"] = w
        elif w in ADVERBS:
            clause["adverbs"].append(w)
        elif w in QUANTITIES:
            if w in ("this", "that") and (after is None or not (_noun(after) or after in ADJECTIVES)):
                place({"head": w})
            else:
                phrase["count"] = w
        elif "copula" in clause and (SYNONYMS.get(w) or w) in ADJECTIVES and not (after and _noun(after)):
            clause["quality"] = SYNONYMS.get(w) or w
        elif (SYNONYMS.get(w) or w) in ADJECTIVES and after is not None and (_noun(after) or after in ADJECTIVES):
            phrase.setdefault("adjectives", []).append(SYNONYMS.get(w) or w)
        elif _verb(w) and "verb" not in clause and "copula" not in clause and not phrase \
                and ("subject" in clause or not _noun(w)):
            verb, past = _verb(w)
            clause["verb"] = verb
            if past and clause["tense"] == "present":
                clause["tense"] = "past"
        elif _noun(w):
            close(*_noun(w))
        elif (SYNONYMS.get(w) or w) in ADJECTIVES:
            raise ValueError(f"a noun is missing after {w}" if "copula" not in clause else "one quality at most")
        else:
            raise ValueError(f"no word for “{w}” here; the languages know {len(KNOWN)} meanings")
    if phrase:
        if phrase.get("count") in ("this", "that") or "owner" in phrase:
            raise ValueError("a noun is missing at the end")
        raise ValueError("a noun is missing after " + " ".join(phrase.get("adjectives", [phrase.get("count", "")])))
    asked = clause.pop("asked", None)
    if asked:                                     # "who sees the dog?" asks for the subject, "what did you see?" not
        np = {"head": asked}
        if "subject" not in clause:
            clause["subject"] = np
        elif "object" not in clause:
            clause["object"] = np
    copula = clause.pop("copula", False)
    if copula and "object" in clause and "quality" not in clause and not asked:     # ("who are you?" is fine)
        raise ValueError("after “is” I can read only a quality, as in “the stone is old”")
    if not any(key in clause for key in ("subject", "object", "verb", "quality")) and not clause["adverbs"]:
        raise ValueError("I could not find a sentence there")
    return clause


# a few things worth having ready: sayings for banners, doorposts and graves
SAYINGS = ("good day", "I see you", "come here", "where is my home?", "the old stone does not fall",
           "we will not die", "our father gave many fish", "the river is cold", "who knows the name of the mountain?",
           "the black dog sleeps", "two birds flew", "your mother will sing", "the king built a golden tower",
           "the old smith makes sharp swords", "seven ships will return")


def sayings(speech: Speech) -> list[tuple[str, dict]]:
    out = []
    for text in SAYINGS:
        text_in = text.replace("the name of the mountain", "the mountain's name")
        out.append((text, speech.say(parse(text_in))))
    return out
