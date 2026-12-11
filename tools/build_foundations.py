"""Builds histsim/sim/foundations.json, the language foundations, from two word lists (docs/archive/tuning-design.md, Part L).

Run it from the histsim folder, with the folder that holds the unpacked downloads (read only, as data):

    .venv\\Scripts\\python.exe -I tools\\build_foundations.py ..\\downloads

What is kept per foundation is only how words sound: the share of each sound, which sound follows which (a model
of three sounds in a row, apart for nouns, verbs, adjectives and the small words), word lengths, which consonants
may meet at the start, inside and at the end of a word, and the common word endings; runs of three sounds seen only
once are left out. The real words are not kept. So that a coined word is never one of them, nor too like one, the
file holds one Bloom filter (about 2% false matches), shared by all sources, of a rough key of every real word as
written (as the source writes it, and as the simulator would): with a single lossy test, walking the sound model and
asking the filter finds many more false words than real ones, so the words cannot be read back.

Sources (CC BY 4.0; see CREDITS.md):
- NorthEuraLex 0.9, CLDF v4.0 (Dellert et al. 2020): English, German, French, Latin, Russian, Japanese.
- WOLD, CLDF v4.0 (Haspelmath & Tadmor 2009): Swahili, and Hawaiian (for "polynesian"), without the words its
  authors mark as clearly or probably borrowed.

Later foundations (LATER), added without changing the first eight or their filter: their real words go into a second
filter, "spelt_later", which only their own lineages consult.
- mayan: Q'eqchi' (WOLD), checked against Zinacantán Tzotzil (WOLD), another Mayan language: the check is printed
  (how alike the two sound, beside how alike Q'eqchi' is to the others), and Tzotzil's words go into the filter too.
- elvish: Finnish and Latin together (NorthEuraLex), the pairing behind the best-known invented elvish tongues; with
  well-known names and words of those invented tongues in the filter, so that none is coined again.
- sylvan: Welsh (NorthEuraLex).
"""

from __future__ import annotations

import base64
import csv
import json
import math
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))                    # (run with -I: neither this folder nor the data is on the path)

from histsim.sim import tongues_found as F       # noqa: E402
from histsim.sim import tongues_sounds as P      # noqa: E402

OUT = ROOT / "histsim" / "sim" / "foundations.json"
SOURCES = {"english": ("nel", "eng"), "german": ("nel", "deu"), "french": ("nel", "fra"), "latin": ("nel", "lat"),
           "russian": ("nel", "rus"), "japanese": ("nel", "jpn"), "swahili": ("wold", "Swahili"),
           "polynesian": ("wold", "Hawaiian")}
MIN_SHARE = 0.002          # sounds rarer than this share of a language's sounds are left out of its inventory
MIN_PAIR = 2               # consonant meetings seen fewer times than this are not allowed
MIN_TRIPLE = 2             # runs of three sounds seen fewer times than this are left out of the model
BLOOM_RATE = 0.02          # share of words that are not real which the filters still call real
POS_OF = {"N": "N", "V": "V", "A": "A", "Noun": "N", "Verb": "V", "Adjective": "A"}

# IPA segment → our sounds (one segment may become two sounds, or a long vowel a doubled one)
COMMON = {
    "p": "p", "b": "b", "ɓ": "b", "t": "t", "d": "d", "ɗ": "d", "k": "k", "g": "g", "ɡ": "g", "ɠ": "g", "q": "q",
    "ts": "ts", "dz": "dz", "tʃ": "ch", "tʃʲ": "ch", "tɕ": "ch", "dʒ": "jh", "dʑ": "jh", "J/dʒ": "jh",
    "f": "f", "ɸ": "f", "v": "v", "ʋ": "v", "θ": "th", "ð": "dh", "s": "s", "z": "z", "ʃ": "sh", "ɕ": "sh",
    "ʒ": "zh", "ʑ": "zh", "x": "kh", "χ": "kh", "ç": "kh", "ɣ": "gh", "h": "h", "ɦ": "h",
    "m": "m", "M/m": "m", "n": "n", "ɲ": "ny", "nʲ": "ny", "ŋ": "ng", "ɴ": "n", "l": "l", "lˠ": "l", "ɫ": "l",
    "ɬ": "ll", "r": "r", "ɾ": "r", "ɹ": "r", "ʁ": "r", "w": "w", "ɥ": "w", "j": "j",
    "pʲ": "pj", "bʲ": "bj", "tʲ": "tj", "dʲ": "dj", "sʲ": "sj", "zʲ": "zj", "lʲ": "lj", "rʲ": "rj", "mʲ": "mj",
    "vʲ": "vj", "fʲ": "f", "ʒʲ": "zh", "ʃʲː": "shch", "pf": "pf", "kʷ": "kw", "gʷ": "g w", "g̃ʷ": "g w",
    "ⁿg": "ngg", "ⁿb": "mb", "ⁿd": "nd", "ⁿdʒ": "nj", "ⁿz": "nz", "ⁿv": "mb",
    "i": "i", "iː": "i i", "ɪ": "i", "y": "y", "yː": "y y", "ʏ": "y", "e": "e", "eː": "e e", "e̞": "e",
    "ɛ": "e", "ɛː": "e e", "ø": "oe", "øː": "oe oe", "œ": "oe", "œː": "oe oe", "ə": "@", "ɐ": "a", "a": "a",
    "aː": "a a", "ɑ": "a", "ɑː": "a a", "æ": "ae", "ʌ": "u", "ɒ": "o", "ɔ": "o", "ɔː": "o o", "o": "o",
    "oː": "o o", "o̞": "o", "o̞ː": "o o", "ʊ": "u", "u": "u", "uː": "u u", "ɯ": "u", "ɯː": "u u", "ɨ": "ih",
    "ɨˑ": "ih", "ɜː": "@ r", "aˑ": "a", "ɔˑ": "o", "eˑ": "e", "iˑ": "i", "uˑ": "u", "ɛˑ": "e",
    "ɑ̃": "an", "ɑ̃ː": "an", "ɔ̃": "on", "ɔ̃ː": "on", "ɛ̃": "en", "ɛ̃ː": "en", "œ̃": "en", "ã": "a", "ẽ̞": "e",
    "ĩ": "i", "õ̞": "o", "ɯ̃": "u", "ʔ": "",
}
OVERRIDE = {
    "french": {"ɛ": "ae", "ɛː": "ae", "e": "e", "eː": "e", "iː": "i", "uː": "u", "yː": "y", "oː": "o",
               "ɔː": "o", "aː": "a", "ɑː": "a", "œː": "oe", "øː": "oe", "ɑ̃ː": "an", "ɔ̃ː": "on", "ɛ̃ː": "en"},
    "german": {"ɐ": "@ r", "χ": "x"},
    "english": {"ə": "@", "e": "e"},
    "latin": {"ʊ̃": "u m", "ẽː": "e m", "õː": "o n", "ĩː": "i m", "ɛ̃": "e m", "ɪ̃": "i m", "ã": "a m",
              "ãː": "a m", "lː": "l l", "rː": "r r", "kː": "k k", "sː": "s s", "tː": "t t", "pː": "p p",
              "mː": "m m", "nː": "n n", "fː": "f f", "gː": "g g", "dː": "d d", "jː": "j j", "ɛ": "e"},
    "russian": {"ə": "@", "ɪ": "i"},
    "polynesian": {"ʔ": "ʔ"},
}
UNRELEASED = {"t̚", "k̚", "p̚", "d̚"}             # Japanese: the first half of a doubled consonant

# ── the later foundations ──
LATER = {"mayan": [("wold", "Qeqchi")], "elvish": [("nel", "fin"), ("nel", "lat")], "sylvan": [("nel", "cym")]}
CHECKS = {"tzotzil": ("wold", "ZinacantanTzotzil", "mayan")}     # built only to compare, and for the filter
# added after the later ones, all from NorthEuraLex, with a filter of their own
MORE = {"arabic": "arb", "norse": "isl", "greek": "ell", "turkish": "tur", "hindi": "hin", "mandarin": "cmn",
        "spanish": "spa"}
MORE_CODES = {code: name for name, code in MORE.items()}
SPELT_MORE: set[str] = set()


def _long(sounds: str) -> dict:
    """Doubled consonants written with a length mark, as two of the sound."""
    return {s + "ː": f"{t} {t}" for s, t in (p.split(":") for p in sounds.split())}


_ASPIRATED = {s + "ʰ": f"{t} h" for s, t in (("k", "k"), ("g", "g"), ("p", "p"), ("b", "b"), ("t", "t"), ("d", "d"),
                                              ("ʈ", "t"), ("ɖ", "d"), ("tʃ", "ch"), ("dʒ", "jh"), ("ɽ", "r"))}
_BREATHED = {**_ASPIRATED, **{k + "ː": v for k, v in _ASPIRATED.items()}}
_MAYAN = {"ʔ": "ʔ", "pʼ": "p'", "tʼ": "t'", "kʼ": "k'", "qʼ": "q'", "tsʼ": "ts'", "tʃʼ": "ch'",
          "pʰ": "p", "tʰ": "t", "kʰ": "k", "qʰ": "q", "tʃʰ": "ch", "tsʰ": "ts", "sʰ": "s", "ħ": "h", "hʷ": "h",
          "ɓ": "b", "ɓʷ": "b", "pʷ": "p", "xʷ": "kh", "qʷ": "q", "kʷ": "kw", "gʷ": "g w", "ʃː": "sh sh", "c": "k",
          "r": "r", "ɾ": "r"}
OVERRIDE.update({
    "mayan": _MAYAN, "tzotzil": _MAYAN,
    "elvish": {"æ": "a", "æː": "a a", "œ": "e", "ø": "e", "y": "i", "yː": "i i", "ʏ": "i", "kː": "k k", "tː": "t t",
               "pː": "p p", "sː": "s s", "lː": "l l", "mː": "m m", "nː": "n n", "rː": "r r", "ŋː": "ng"},
    "sylvan": {"aɪ": "a i", "ʊɪ": "u i", "ɛʊ": "e u", "aʊ": "a u", "ɔɪ": "o i", "ɛɪ": "e i", "əʊ": "@ u", "ɪʊ": "i u",
               "ɔʊ": "o u", "r̥": "r", "n̥": "n", "ŋ̊": "ng", "m̥": "m", "ə": "@"},
})
OVERRIDE.update({
    "arabic": {"ʕ": "ʔ", "ʔ": "ʔ", "ħ": "h", "tˤ": "t", "sˤ": "s", "dˤ": "d", "ðˤ": "dh", "ɨː": "i i",
               "ħː": "h h", "dˤː": "d d", "tˤː": "t t", "sˤː": "s s", "dʒː": "jh jh", "ʃː": "sh sh", "θː": "th th",
               "ðː": "dh dh", "xː": "kh kh", **_long("j:j r:r l:l b:b n:n m:m f:f d:d k:k w:w z:z s:s q:q t:t")},
    # (Icelandic vowel length follows from the syllable, so it is not written)
    "norse": {"r̥": "r", "l̥": "l", "n̥": "n", "ŋ̊": "ng", "tʰ": "t", "kʰ": "k", "pʰ": "p", "c": "g", "cʰ": "k",
              "ʏ": "u", "aː": "a", "ɑː": "a", "iː": "i", "ɪː": "i", "uː": "u", "ɛː": "e", "ɔː": "o", "ʏː": "u",
              "œː": "oe", **_long("n:n r:r")},
    "greek": {"c": "k", "ɟ": "g", "ʝ": "j"},
    "turkish": {"ɯ": "ih", "ɯː": "ih ih", **_long("l:l v:v k:k n:n z:z s:s d:d m:m t:t")},
    "hindi": {**_BREATHED, "ʈ": "t", "ɖ": "d", "ɳ": "n", "ɽ": "r", "ʂ": "sh", "ãː": "an", "õː": "on", "ẽː": "en",
              "ĩː": "i i", "ĩ": "i", "ũ": "u", "ũː": "u u", "ə̃": "@", "r̥": "r", "ʊ̄": "u u", "ɪ̃": "i", "é": "e",
              "ʈː": "t t", **_long("n:n t:t l:l k:k s:s p:p m:m g:g b:b d:d")},
    # (pinyin's way: the unbreathed stops as b, d, g; the tone marks are left out)
    "mandarin": {"p": "b", "t": "d", "k": "g", "pʰ": "p", "tʰ": "t", "kʰ": "k", "ts": "dz", "tsʰ": "ts",
                 "tɕ": "jh", "tɕʰ": "ch", "ʈʂ": "jh", "ʈʂʰ": "ch", "ʂ": "sh", "ɻ": "r", "ʐ": "r", "x": "h",
                 "ɤ": "@", "ai": "a i", "ô": "o", "⁴": "", "⁵¹": ""},
    "spanish": {"β": "b", "ʝ": "j", "ɱ": "m"},
})
_EJECTABLE = {"p", "t", "k", "q", "ts", "tʃ"}

# Well-known names and words of the best-known invented elvish tongues and their world, so that the elvish and sylvan
# lineages never coin one of them (only kept, like the real words, as rough keys in the lossy filter).
INVENTED = """
elrond galadriel legolas arwen aragorn gandalf bilbo frodo samwise sauron saruman mordor gondor rohan lothlorien lorien
rivendell imladris valinor numenor eregion celeborn elendil isildur earendil feanor fingolfin finrod luthien beren
thranduil glorfindel silmaril silmarillion mithril mellon elbereth gilthoniel namarie quenya sindarin eldar noldor
vanyar teleri sindar valar maiar ainur iluvatar manwe varda ulmo melkor morgoth balrog nazgul palantir anduril narsil
lembas athelas ithilien minas tirith morgul moria khazad dunedain doriath gondolin nargothrond beleriand angband
thangorodrim melian thingol turgon idril tuor hurin turin morwen nienor glaurung smaug ancalagon elessar estel undomiel
tinuviel elwing elros amandil anarion arnor lindon mirkwood fangorn isengard orthanc barad dur erebor dale esgaroth
eriador anduin brandywine shire hobbit hobbits haldir celebrimbor annatar mairon olorin mithrandir curunir radagast
"""


def to_sounds(language: str, segments: list[str]) -> list[str] | None:
    table = {**COMMON, **OVERRIDE.get(language, {})}
    out: list[str] = []
    segments = [s for s in segments if s not in ("+", "_")]
    for k, seg in enumerate(segments):
        if seg in UNRELEASED:
            nxt = segments[k + 1] if k + 1 < len(segments) else None
            if nxt is None or nxt not in table:
                return None
            out.append(table[nxt].split()[0])
            continue
        if language == "japanese" and seg.endswith("ʲ") and seg[:-1] in table:
            nxt = segments[k + 1] if k + 1 < len(segments) else ""
            out += [table[seg[:-1]]] + ([] if nxt.startswith("i") else ["j"])
            continue
        if seg not in table:
            return None
        out += table[seg].split()
    if any(t not in P.SOUNDS for t in out):
        raise ValueError(f"{language}: unknown sound in {out}")
    return out or None


CYRILLIC = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
                    ["a", "b", "v", "g", "d", "e", "yo", "zh", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s",
                     "t", "u", "f", "kh", "ts", "ch", "sh", "shch", "", "y", "", "e", "yu", "ya"]))


def hawaiian(segments: str) -> list[list[str]]:
    """WOLD writes Hawaiian as it is spelled: "`a/a" is the glottal stop before a, "ā/a" a long a. Each part of
    a compound ("+") is a word of its own."""
    words: list[list[str]] = [[]]
    for seg in segments.split():
        if seg in ("+", "_"):
            words.append([])
            continue
        written = seg.split("/")[0]
        if written.startswith("`"):
            words[-1].append("ʔ")
            written = written[1:]
        letter = unicodedata.normalize("NFD", written.lower())
        if "\u0304" in letter:                                       # a macron
            letter = letter.replace("\u0304", "") + "ː"
        words[-1].append(letter)
    return [w for w in words if w]


def mayan(segments: list[str]) -> list[list[str]]:
    """Mayan words as WOLD segments them: an ejective is sometimes a stop then a glottal stop ("k ʔ"), and the parts
    of a phrase ("+") are words of their own."""
    words: list[list[str]] = [[]]
    k = 0
    while k < len(segments):
        seg = segments[k]
        if seg in ("+", "_"):
            words.append([])
        elif seg in _EJECTABLE and k + 1 < len(segments) and segments[k + 1] == "ʔ":
            words[-1].append(seg + "\u02bc")
            k += 1
        else:
            words[-1].append(seg)
        k += 1
    return [w for w in words if w]


def read(folder: Path) -> dict[str, list[tuple[str, list[str]]]]:
    """Per source language, (part of speech, sounds) of its words; and in SPELT, every word as the source writes it
    (Russian romanised; not Japanese, whose writing is not in letters)."""
    csv.field_size_limit(10 ** 8)
    words: dict[str, list] = defaultdict(list)
    missing: Counter = Counter()
    with open(folder / "northeuralex" / "parameters.csv", encoding="utf-8") as handle:
        nel_pos = {row["ID"]: row["NorthEuralex_Gloss"].split("::")[-1] for row in csv.DictReader(handle)}
    wanted = {code: name for name, (src, code) in SOURCES.items() if src == "nel"}
    with open(folder / "northeuralex" / "forms.csv", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            name = wanted.get(row["Language_ID"])
            if name:
                if name != "japanese":
                    SPELT.add(F.norm("".join(CYRILLIC.get(c, c) for c in row["Value"].lower())))
                sounds = to_sounds(name, row["Segments"].split())
                if sounds is None:
                    missing[name] += 1
                    continue
                words[name].append((POS_OF.get(nel_pos.get(row["Parameter_ID"], ""), "F"), sounds))
            more = MORE_CODES.get(row["Language_ID"])
            if more:
                if more in ("norse", "turkish", "spanish"):           # (the others are written in their own scripts)
                    SPELT_MORE.add(F.norm(F.fold(row["Value"])))
                sounds = to_sounds(more, row["Segments"].split())
                if sounds is None:
                    missing[more] += 1
                else:
                    words[more].append((POS_OF.get(nel_pos.get(row["Parameter_ID"], ""), "F"), sounds))
            later = LATER_NEL.get(row["Language_ID"])
            if later:                                                 # (Latin's own words are taken from "latin")
                SPELT_LATER.add(F.norm(row["Value"]))
                sounds = to_sounds(later, row["Segments"].split())
                if sounds is None:
                    missing[later] += 1
                    continue
                words[later].append((POS_OF.get(nel_pos.get(row["Parameter_ID"], ""), "F"), sounds))
    with open(folder / "wold" / "parameters.csv", encoding="utf-8") as handle:
        wold_pos = {row["ID"]: row["Semantic_category"] for row in csv.DictReader(handle)}
    with open(folder / "wold" / "forms.csv", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            name = {"Swahili": "swahili", "Hawaiian": "polynesian"}.get(row["Language_ID"])
            later = LATER_WOLD.get(row["Language_ID"])
            if later:
                SPELT_LATER.add(F.norm(row["Value"]))
                if row["Borrowed"].startswith(("1.", "2.")):
                    continue
                for part in mayan(row["Segments"].split()):
                    sounds = to_sounds(later, part)
                    if sounds is None:
                        missing[later] += 1
                        continue
                    words[later].append((POS_OF.get(wold_pos.get(row["Parameter_ID"], ""), "F"), sounds))
            if name is None:
                continue
            SPELT.add(F.norm(row["Value"]))
            if row["Borrowed"].startswith(("1.", "2.")):             # clearly or probably borrowed
                continue
            parts = hawaiian(row["Segments"]) if name == "polynesian" else [row["Segments"].split()]
            for part in parts:
                sounds = to_sounds(name, part)
                if sounds is None:
                    missing[name] += 1
                    continue
                if name == "polynesian":
                    SPELT.add(F.norm("".join(part)))
                words[name].append((POS_OF.get(wold_pos.get(row["Parameter_ID"], ""), "F"), sounds))
    for name, n in sorted(missing.items()):
        print(f"{name}: {n} words left out (a sound not in the table)")
    return words


SPELT: set[str] = set()
SPELT_LATER: set[str] = set()          # the real words of the later foundations' sources (and of their checks)
LATER_NEL = {code: name for name, srcs in LATER.items() for src, code in srcs if src == "nel" and code != "lat"}
LATER_WOLD = {**{code: name for name, srcs in LATER.items() for src, code in srcs if src == "wold"},
              **{code: name for name, (src, code, _) in CHECKS.items() if src == "wold"}}


def alike(a: dict, b: dict) -> float:
    """How alike two foundations sound, 0 … 1: one minus half the summed difference of their sound shares."""
    sounds = set(a["sounds"]) | set(b["sounds"])
    return 1 - 0.5 * sum(abs(a["sounds"].get(s, 0) - b["sounds"].get(s, 0)) for s in sounds)

# Common little words the concept lists lack (written here, not taken from the sources), refused as names too.
LITTLE_WORDS = """
the and but for not with from this that what when where which who why how all any some very much many more most
only just also than then there here they them their your our out off over under into onto upon about after again
yes yeah okay hello bye good bad big little new old man men woman women boy girl king queen lord lady god love hate
home house town city land sea war money time day year week world life death body hand head face eye ear mouth
aber oder und nicht noch doch auch schon sehr hier dort dann wenn weil also kein keine nein danke bitte hallo
ich du er sie wir ihr mein dein sein unser euer haus herr frau mann kind gott liebe krieg welt leben tod
mais ou et donc car ni non oui merci bonjour salut tres bien mal avec sans pour dans sur sous chez je tu il elle
nous vous ils elles mon ton son roi reine dieu amour guerre monde vie mort maison ville homme femme enfant
et sed aut non est sunt cum sine per pro inter ego tu nos vos rex regina deus amor bellum mundus vita mors domus
urbs homo vir femina puer puella
da net i ili no ne kak chto gde kogda pochemu kto eto vot uzhe eshche ochen privet poka spasibo pozhaluysta
ya ty on ona my vy oni moy tvoy dom bog lyubov voyna mir zhizn smert gorod chelovek zhenshchina
na ya kwa lakini au hapana ndiyo asante jambo habari sana bwana mama baba mtoto rafiki nyumba mungu upendo vita
dunia maisha kifo mji mtu watu
hai iie arigatou konnichiwa sayounara watashi anata kare kanojo sensei san sama kun chan desu masu nani doko
itsu dare naze kami ai sensou sekai inochi shi ie machi hito otoko onna kodomo
"""


def bloom(keys) -> dict:
    """A Bloom filter of these keys with about BLOOM_RATE false matches (positions from tongues_found.bloom_at)."""
    keys = sorted(set(keys))
    n = max(len(keys), 1)
    m = int(math.ceil(-n * math.log(BLOOM_RATE) / math.log(2) ** 2 / 8)) * 8
    k = max(1, round(m / n * math.log(2)))
    bits = bytearray(m // 8)
    for key in keys:
        for p in F.bloom_at(key, m, k):
            bits[p >> 3] |= 1 << (p & 7)
    return {"m": m, "k": k, "bits": base64.b64encode(bytes(bits)).decode("ascii")}


def build(name: str, entries: list[tuple[str, list[str]]]) -> dict:
    seen, unique = set(), []
    for pos, sounds in entries:
        key = (pos, tuple(sounds))
        if key not in seen:
            seen.add(key)
            unique.append((pos, sounds))
    counts = Counter(t for _, w in unique for t in w)
    total = sum(counts.values())
    inventory = {t: n for t, n in counts.items() if n / total >= MIN_SHARE}
    kept = [(pos, w) for pos, w in unique if all(t in inventory for t in w)]
    enc = {t: P.CH[P.SOUNDS[t]] for t in inventory}
    # three sounds in a row, apart per part of speech ("" = all words); "^" starts a word and "$" ends it
    tri: dict[str, Counter] = defaultdict(Counter)
    lengths: dict[str, Counter] = defaultdict(Counter)
    for pos, w in kept:
        s = "^^" + "".join(enc[t] for t in w) + "$"
        for part in ("", pos):
            lengths[part][len(w)] += 1
            for k in range(2, len(s)):
                tri[part][s[k - 2:k + 1]] += 1
    cons = {t for t in inventory if not P.KIND[P.SOUNDS[t]]}
    first, inner, last, starts = Counter(), Counter(), Counter(), Counter()
    runs = Counter()
    endings: Counter = Counter()
    for pos, w in kept:
        if w[0] in cons and len(w) > 1 and w[1] in cons:
            first[w[0] + " " + w[1]] += 1
        for k in range(1, len(w) - 1):
            if w[k] in cons and w[k + 1] in cons:
                inner[w[k] + " " + w[k + 1]] += 1
        last[w[-1]] += 1
        starts[w[0]] += 1
        run = best = 0
        for t in w:
            run = run + 1 if t in cons else 0
            best = max(best, run)
        runs[best] += 1
        if pos == "N" and len(w) >= 3:
            for n in (1, 2, 3):
                if len(w) > n + 1:
                    endings[" ".join(w[-n:])] += 1
    finals = sorted(t for t, n in last.items() if n >= max(MIN_PAIR, 0.004 * len(kept)))
    longest_run = max(r for r, n in runs.items() if n >= MIN_PAIR)
    # word endings common among nouns: the ones that begin with a vowel or are one consonant and a vowel
    good_endings = []
    for e, n in endings.most_common():
        toks = e.split()
        if n < 8 or len(good_endings) >= 14:
            continue
        if toks[-1] not in finals:
            continue
        if len(toks) == 1 and not P.KIND[P.SOUNDS[toks[0]]]:
            continue
        good_endings.append([e, n])
    return {
        "words": len(kept),
        "sounds": {t: round(n / total, 5) for t, n in sorted(inventory.items(), key=lambda x: -x[1])},
        "lengths": {pos or "all": {str(k): v for k, v in sorted(c.items())} for pos, c in sorted(lengths.items())},
        "next": {pos or "all": {k: v for k, v in sorted(c.items()) if v >= MIN_TRIPLE} for pos, c in sorted(tri.items())},
        "initial_pairs": sorted(k for k, n in first.items() if n >= MIN_PAIR),
        "inner_pairs": sorted(k for k, n in inner.items() if n >= MIN_PAIR),
        "finals": finals,
        "initials": sorted(t for t, n in starts.items() if n >= MIN_PAIR),
        "longest_cluster": int(longest_run),
        "noun_endings": good_endings,
    }


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -I tools/build_foundations.py <downloads folder>")
    words = read(Path(sys.argv[1]).resolve())
    out = {"format": "histsim-foundations", "version": 1,
           "about": "Derived from NorthEuraLex 0.9 (CLDF v4.0) and WOLD (CLDF v4.0), both CC BY 4.0; see CREDITS.md. "
                    "'spelt_later' holds the real words of the later foundations' sources only (tools/build_foundations.py). "
                    "Sound statistics only: sounds are the characters of histsim.sim.tongues_sounds "
                    "(chr(0xC0 + sound)), '^' starts and '$' ends a word; 'spelt' is a lossy Bloom filter of rough "
                    "spelling keys of real words (see tongues_found.spelt_key), so that no coined word is written "
                    "as one of them.",
           "foundations": {}}
    for name in SOURCES:
        out["foundations"][name] = build(name, words[name])
        for _, w in words[name]:                       # and as the simulator would write them, in each fashion
            for scheme in (name, None):
                SPELT.add(F.norm(F.spell(P.encode(w), scheme, True)))
        f = out["foundations"][name]
        print(f"{name}: {f['words']} words, {len(f['sounds'])} sounds, finals {' '.join(f['finals'])}, "
              f"cluster {f['longest_cluster']}, endings {[e for e, _ in f['noun_endings']]}")
    SPELT.update(F.norm(w) for w in LITTLE_WORDS.split())
    keys = {F.spelt_key(w) for w in SPELT} - {None}
    out["spelt"] = bloom(keys)
    print(f"spellings: {len(SPELT)}, keys in the filter: {len(keys)}")
    # the later foundations, after the first eight: their words go only into the second filter
    words["elvish"] = words["elvish"] + words["latin"]
    for name in LATER:
        out["foundations"][name] = build(name, words[name])
        for _, w in words[name]:
            for scheme in (name, None):
                SPELT_LATER.add(F.norm(F.spell(P.encode(w), scheme, True)))
        f = out["foundations"][name]
        print(f"{name}: {f['words']} words, {len(f['sounds'])} sounds, finals {' '.join(f['finals'])}, "
              f"cluster {f['longest_cluster']}, endings {[e for e, _ in f['noun_endings']]}")
    for check, (_, _, against) in CHECKS.items():
        c = build(check, words[check])
        for _, w in words[check]:
            SPELT_LATER.add(F.norm(F.spell(P.encode(w), against, True)))
        others = sorted(((alike(out["foundations"][against], f), n) for n, f in out["foundations"].items() if n != against),
                        reverse=True)
        print(f"check: {against} and {check} ({c['words']} words) sound {alike(out['foundations'][against], c):.2f} alike; "
              f"{against} and the others: " + ", ".join(f"{n} {v:.2f}" for v, n in others))
    SPELT_LATER.update(F.norm(w) for w in INVENTED.split())
    later_keys = {F.spelt_key(w) for w in SPELT_LATER} - {None}
    out["spelt_later"] = bloom(later_keys)
    print(f"later spellings: {len(SPELT_LATER)}, keys in the second filter: {len(later_keys)}")
    # the seven added after them, with the third filter
    for name in MORE:
        out["foundations"][name] = build(name, words[name])
        for _, w in words[name]:
            for scheme in (name, None):
                SPELT_MORE.add(F.norm(F.fold(F.spell(P.encode(w), scheme, True))))
        f = out["foundations"][name]
        print(f"{name}: {f['words']} words, {len(f['sounds'])} sounds, finals {' '.join(f['finals'])}, "
              f"cluster {f['longest_cluster']}, endings {[e for e, _ in f['noun_endings']]}")
    more_keys = {F.spelt_key(w) for w in SPELT_MORE} - {None}
    out["spelt_more"] = bloom(more_keys)
    print(f"third spellings: {len(SPELT_MORE)}, keys in the third filter: {len(more_keys)}")
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
