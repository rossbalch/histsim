"""A dictionary of a language as files: its grammar, a few sayings, words both ways, its place names and its kin.

Read only, and the same history and language give the same bytes. Entry points: dictionary_files(sim, language) ->
{name: bytes}, dictionary_zip(sim, languages) -> bytes (one folder a language when there are several),
find_language(sim, wanted) and zip_name(sim, languages).
"""

from __future__ import annotations

import csv
import io
import unicodedata
import zipfile

from .sim import extended as X
from .sim import grammar as G
from .sim import tongues_found as F
from .sim import vocabulary as V
from .sim.tongues_words import MEANINGS

ZIP_DATE = (1980, 1, 1, 0, 0, 0)
KINDS = {"N": "noun", "V": "verb", "A": "adjective", "F": "small word"}
COMPARED = ("one", "two", "three", "I", "you", "we", "who", "not", "mother", "father", "man", "woman", "child", "dog",
            "fish", "bird", "tree", "leaf", "blood", "bone", "eye", "ear", "hand", "foot", "sun", "moon", "star",
            "water", "river", "sea", "stone", "fire", "mountain", "night", "name", "home", "eat", "see", "come", "new")
MOST_KIN = 4
CAVEAT = ("The language has words for {n} meanings and a small grammar: enough for names, sayings, inscriptions "
          "and short sentences, not for translating ordinary prose. The {core} basic words are the ones the history "
          "itself carries; the rest are worked out from its sound changes and borrowings.")
MEANT = list(MEANINGS) + V.WIDER


def find_language(sim, wanted) -> int:
    """A language id from an id or a name (a living language first); ValueError if there is none."""
    tree = sim.tongues.tree()
    text = str(wanted).strip()
    if text.isdigit() and int(text) < len(tree):
        return int(text)
    plain = lambda s: F.norm(s) or s.lower()
    found = [x for x in tree if x["name"].lower() == text.lower()] or [x for x in tree if plain(x["name"]) == plain(text)]
    if not found:
        raise ValueError(f"no language called {text!r}")
    return min(found, key=lambda x: (x["died"] is not None, -x["speakers"], x["id"]))["id"]


def _sorter(text: str):
    flat = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in flat if c.isalnum() or c == " "), text


def _wider_origin(t, how: tuple) -> str:
    if how[0] == "told apart":
        return f"{_wider_origin(t, how[1])}; joined with “{how[2]}” to tell it apart"
    if how[0] == "loan":
        return f"borrowed from {t.l_name[how[2]]} (year {how[1]})"
    if how[0] == "compound":
        return " + ".join(how[2]) + (f" (since year {how[1]})" if how[1] else "")
    return f"coined about year {how[1]}" if how[0] == "new" else "from the first speech"


def _origin(t, speech, meaning: str, loans: dict) -> str:
    if meaning not in t._at:
        return _wider_origin(t, X.of(t).word(speech.lid, meaning)[1])
    at = t._at[meaning]
    _, roots, loan = t._language_lexicon(speech.lid)
    event = int(loan[at])
    if event and event in loans:
        year, donor = loans[event]
        return f"borrowed from {t.l_name[donor]} (year {year})"
    first = t.l_origin_roots.get(G.lineage(t, speech.lid)[0])
    return "from the first speech" if first is not None and int(first[at]) == int(roots[at]) else "a newer word"


def entries(sim, lid: int) -> list[dict]:
    """Every meaning with its word, its kind, the forms the grammar gives it and where the word came from."""
    t = sim.tongues
    speech = G.Speech(t, lid)
    loans: dict = {}
    for row in t.loan_log:
        loans.setdefault(int(row[7]), (int(row[0]), int(row[2])))
    out = []
    for meaning in MEANT:
        kind = G.KNOWN.get(meaning, "F")
        form = lambda role, tag: " ".join(w for w, _, _ in speech.marked(speech.one(meaning), role, tag))
        out.append({"meaning": meaning, "word": speech.write(speech.word(meaning)), "kind": KINDS[kind],
                    "plural": form("plural", "PL") if kind == "N" and speech.traits["plural"] != "none" else "",
                    "past": form("past", "PAST") if kind == "V" and speech.traits["past"] != "none" else "",
                    "future": form("future", "FUT") if kind == "V" and speech.traits["future"] != "none" else "",
                    "origin": _origin(t, speech, meaning, loans)})
    return out


def _about(sim, lid: int) -> str:
    t = sim.tongues
    x = t.tree()[lid]
    species = sim.scenario.species[x["species"]]["name"]
    out = [f"Spoken by {species}"]
    foundation = t.foundation_of(lid)
    if foundation:
        out.append(f"; its sound descends from the {foundation.title()} foundation")
    if x["parent"] is not None:
        out.append(f"; its own tongue since year {x['born']}, out of {t.l_name[x['parent']]}")
    if x["died"] is None:
        out.append(f". About {x['speakers']:,} speakers in year {sim.year}.")
    else:
        out.append(f". It died out in year {x['died']}; given as last spoken.")
    return "".join(out)


def _table(head: list[str], rows: list[list[str]]) -> list[str]:
    cell = lambda v: str(v).replace("|", "/")
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + \
        ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows] + [""]


def dictionary_text(sim, lid: int, words: list[dict] | None = None) -> str:
    t = sim.tongues
    speech = G.Speech(t, lid)
    words = words or entries(sim, lid)
    name = speech.name
    out = [f"# The {name} language", "", _about(sim, lid), "", CAVEAT.format(n=len(MEANT), core=len(MEANINGS)), "", "## Grammar", ""]
    out += [f"- {line}" for line in speech.describe()]
    out += ["", "## Sayings", ""]
    out += _table(["English", name, "Word for word"],
                  [[english, said["text"], " ".join(said["gloss"])] for english, said in G.sayings(speech)])
    out += [f"## English to {name}", ""]
    rows = []
    for e in sorted(words, key=lambda e: _sorter(e["meaning"])):
        forms = ", ".join(f"{label} {e[key]}" for key, label in (("plural", "pl."), ("past", "past"),
                                                                 ("future", "fut.")) if e[key])
        rows.append([e["meaning"], e["word"], e["kind"], forms, e["origin"]])
    out += _table(["English", name, "Kind", "Forms", "Where from"], rows)
    out += [f"## {name} to English", ""]
    back: dict = {}
    for e in words:
        back.setdefault(e["word"], []).append(e["meaning"])
    out += _table([name, "English"], [[w, ", ".join(back[w])] for w in sorted(back, key=_sorter)])
    chain = {t.l_name[x]: k for k, x in enumerate(G.lineage(t, lid))}             # the latest forebear first
    towns = sorted((p for p in sim.settlements.living() if p["language"] in chain),
                   key=lambda p: (-chain[p["language"]], -p["size"], p["id"]))
    if towns:
        out += ["## Place names", "", f"Towns first named in {name} or in a language it comes from; other daughters "
                "of a forebear share its names. Names wear down as a language changes, so an old name may no longer "
                "match today's words.", ""]
        out += _table(["Town", "Meaning", "Named in"], [[p["name"], p["meaning"], p["language"]] for p in towns[:60]])
    tree = t.tree()
    kin = sorted((x for x in tree if x["id"] != lid and x["died"] is None and t.family(x["id"]) == t.family(lid)),
                 key=lambda x: (-x["speakers"], x["id"]))[:MOST_KIN]
    if kin:
        out += ["## Related languages", ""]
        ids = [lid] + [x["id"] for x in kin]
        columns = [t.words(i, list(COMPARED)) for i in ids]
        out += _table(["English"] + [t.l_name[i] for i in ids],
                      [[m] + [c[k] for c in columns] for k, m in enumerate(COMPARED)])
    return "\n".join(out).rstrip("\n") + "\n"


def dictionary_files(sim, lid: int) -> dict[str, bytes]:
    words = entries(sim, lid)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, ["meaning", "word", "kind", "plural", "past", "future", "origin"],
                            lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(words)
    # (the byte order mark lets spreadsheet programs read the accents)
    return {"dictionary.md": dictionary_text(sim, lid, words).encode("utf-8"),
            "words.csv": buf.getvalue().encode("utf-8-sig")}


def _slug(sim, lid: int) -> str:
    return f"{F.norm(sim.tongues.l_name[lid]) or 'language'}-{lid}"


def zip_name(sim, languages: list[int]) -> str:
    which = _slug(sim, languages[0]) if len(languages) == 1 else f"{len(languages)}-languages"
    return f"dictionary_{which}_{sim.year}.zip"


def dictionary_zip(sim, languages: list[int]) -> bytes:
    if not languages:
        raise ValueError("no language to write")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for lid in languages:
            folder = "" if len(languages) == 1 else _slug(sim, lid) + "/"
            for name, data in dictionary_files(sim, lid).items():
                info = zipfile.ZipInfo(folder + name, ZIP_DATE)
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, data)
    return buf.getvalue()


def main_languages(sim) -> list[int]:
    """The biggest living language of every founding sound (or family)."""
    t = sim.tongues
    best: dict = {}
    for x in sorted(t.languages(), key=lambda x: (-x["speakers"], x["id"])):
        best.setdefault(t.foundation_of(x["id"]) or x["family"], x["id"])
    return list(best.values())
