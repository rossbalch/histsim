"""A short motto for a character's card, in the character's own language, with an English gloss.

The motto is read from the history and changes nothing: no random number is drawn from the history's streams (the
choice is a hash of the character's id and key), and the tongues are only read (`Tongues.words`). The language is
that of the speech community where the character lives, as the portraits read it; a character among no speakers
gets no motto.

The basic vocabulary (tongues_words.MEANINGS) has no abstract words, so each virtue is said in concrete words, as old
mottoes often are: strength is stone, honour a straight road, faith the sky, wisdom an old eye. The gloss gives the
plain words and, after a dash, the virtue they stand for.
"""

from __future__ import annotations

import zlib

# virtue -> (the words in the language, as meanings), the English of the words
VIRTUES = {
    "strength": (("stone", "bone"), "stone and bone"),
    "honour": (("straight", "road"), "a straight road"),
    "sea": (("sea", "far"), "the far sea"),
    "faith": (("sky", "fire"), "sky and fire"),
    "wisdom": (("old", "eye"), "the old eye"),
    "knowledge": (("know", "all"), "know all"),
    "courage": (("heart", "fire"), "a heart of fire"),
    "mercy": (("hand", "water"), "the hand of water"),
    "wealth": (("salt", "many"), "much salt"),
    "craft": (("hand", "sharp"), "the sharp hand"),
    "law": (("straight", "stick"), "the straight staff"),
    "freedom": (("wind", "walk"), "the wind walks"),
    "healing": (("root", "water"), "root and water"),
    "endurance": (("mountain", "stand"), "the mountain stands"),
    "kin": (("blood", "home"), "blood and home"),
    "vengeance": (("blood", "fire"), "blood and fire"),
}

BY_CALLING = {
    "ruler": ("honour", "strength", "law", "kin"),
    "hero": ("courage", "strength", "honour"),
    "explorer": ("sea", "freedom", "endurance"),
    "scientist": ("knowledge", "wisdom"),
    "inventor": ("craft", "knowledge"),
    "revolutionary": ("freedom", "courage"),
    "mage": ("wisdom", "faith"),
    "prophet": ("faith", "wisdom"),
    "merchant": ("wealth", "sea"),
    "healer": ("healing", "mercy"),
    "maker": ("craft", "endurance"),
    "lawgiver": ("law", "honour", "wisdom"),
}
BY_TRAIT = {"devout": "faith", "brave": "courage", "merciful": "mercy", "vengeful": "vengeance", "honest": "honour",
            "hardy": "endurance", "greedy": "wealth", "loyal": "kin", "restless": "freedom", "patient": "endurance"}


def _key(c) -> int:
    return zlib.crc32(f"motto:{c.get('id')}:{c.get('key')}".encode())


def virtue_of(c) -> str:
    """The virtue a character's motto names: one of its traits' if it has a telling one, else one of its calling's."""
    h = _key(c)
    traits = [BY_TRAIT[t] for t in c.get("traits", ()) if t in BY_TRAIT]
    choices = BY_CALLING.get(c.get("calling"), ("honour", "strength", "kin"))
    if traits and h % 3 == 0:
        return traits[(h // 3) % len(traits)]
    return choices[(h // 7) % len(choices)]


def language_of(sim, c) -> int:
    """The language spoken where a character lives (now, or as last spoken), or -1."""
    try:
        comm = int(sim.comm[c["species"], c["row"]])
        if comm < 0:
            col = sim.comm[:, c["row"]]
            comm = int(col[col >= 0][0]) if (col >= 0).any() else -1
        return int(sim.tongues.c_lang[comm]) if comm >= 0 else -1
    except (AttributeError, IndexError, KeyError, TypeError, ValueError):
        return -1


def motto(sim, c) -> dict | None:
    """{"text", "gloss", "virtue", "language"} for a character (a dict as `Characters.people` holds it), or None."""
    lid = language_of(sim, c)
    if lid < 0:
        return None
    virtue = virtue_of(c)
    meanings, english = VIRTUES[virtue]
    try:
        words = sim.tongues.words(lid, list(meanings))
    except (ValueError, IndexError, KeyError):
        return None
    text = " ".join(w for w in words if w)
    if not text:
        return None
    try:
        name = sim.tongues.l_name[lid]
    except (AttributeError, IndexError):
        name = None
    return {"text": text[0].upper() + text[1:], "gloss": f"{english[0].upper() + english[1:]} ({virtue})",
            "virtue": virtue, "language": name}


def add(sim, card: dict) -> dict:
    """A card (Characters.card) with its motto added under "motto" (None where it has none)."""
    try:
        c = sim.characters.people[card["id"]]
    except (AttributeError, IndexError, KeyError, TypeError):
        card["motto"] = None
        return card
    card["motto"] = motto(sim, c)
    return card
