"""Dress, emblems and signs told in plain words, from the choices and facts culture.py keeps (and nothing else)."""

from __future__ import annotations

from . import culture_tables as C
from .realms import ruler_name

WHO_WORDS = {"all": "everyone", "women": "the women", "men": "the men", "notables": "notables on great days"}
COLOUR_ROLES = {"colour": "dye their cloth {} ({})", "second": "set {} ({}) beside it", "accent": "trim it in {} ({})",
                "fine_colour": "dye their finest cloth {} ({})", "fine_second": "set {} ({}) beside it in their finest cloth"}
FIGHT = {"usurper": "by force", "chosen": "chosen after a crisis of succession"}
FAITH_WHY = {"eruption": " after an eruption", "curse_winter": " in a cursed winter", "wild_surge": " after a surge of "
             "wild magic", "plague": " in a time of plague", "drought": " in a drought", "war": " in a time of war",
             "wonder": " where magic ran strong", "sea": " by the sea"}
LAND_WORDS = {feature: words for feature, _, words in C.LAND_CHARGES}


def colour(name: str) -> str:
    return C.PLAIN_COLOUR.get(name, name)


def _join(parts: list[str]) -> str:
    parts = [p for p in parts if p]
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1] if parts else ""


def _upper(text: str) -> str:
    return text[:1].upper() + text[1:]


# ── dress ──
def doing(slot: str, value: str) -> str:
    """One choice of dress as something a people came to do ("wear striped cloth", "go bareheaded")."""
    if slot == "material":
        return f"wear {C.MATERIALS[value][2]}"
    if slot == "cut":
        return f"wear {C.CUTS[value][1]}"
    if slot in ("pattern", "fine_pattern"):
        pattern = C.PATTERNS[value][1]
        return f"wear {pattern}" if slot == "pattern" else f"dress their notables in {pattern}"
    if slot in COLOUR_ROLES:
        return COLOUR_ROLES[slot].format(colour(value), C.DYES[value][2])
    if slot == "head":
        return "go bareheaded" if value == "none" else f"wear {C.HEADGEAR[value][1]}"
    if slot == "head_who":
        return "have everyone wear the headgear" if value == "all" else f"leave headgear to {WHO_WORDS[value]}"
    if slot in ("hair_f", "hair_m"):
        return f"have {'women' if slot == 'hair_f' else 'men'} wear their hair {C.HAIR_WORDS[value]}"
    if slot == "beard":
        return f"keep {C.BEARDS[value][1]}"
    if slot == "ornament":
        return "go without ornament" if value == "none" else f"wear {C.ORNAMENTS[value][1]}"
    if slot in ("metal", "fine_metal"):
        return f"make their {'finest ' if slot == 'fine_metal' else ''}ornaments of {value}"
    if slot == "fastening":
        return f"hold their clothes with {C.FASTENINGS[value][0]}"
    if slot == "paint":
        return "go unpainted" if value == "none" else f"wear {C.PAINT[value][1]}"
    if slot == "paint_who":
        return "have everyone wear the paint" if value == "all" else f"leave paint to {WHO_WORDS[value]}"
    if slot == "fine_cut":
        return f"dress their notables in {C.FINE_CUTS[value][1]}"
    if slot == "fine_head":
        return "have their notables go bareheaded" if value == "none" else             f"give their notables {C.FINE_HEADGEAR[value][1]}"
    return value


STUFF = {"fur": "fur", "hide": "hide", "felt": "felt", "bark cloth": "bark cloth"}


def _stuff(pattern: str, material: str) -> str:
    """The words of a pattern on everyday cloth, naming the stuff when it is not woven."""
    return C.PATTERNS[pattern][1].replace("cloth", STUFF.get(material, "cloth"), 1)


def ordinary_words(w: dict) -> str:
    out = [f"Everyday dress, of {C.MATERIALS[w['material']][2]}, is {C.CUTS[w['cut']][1]}: "
           f"{_stuff(w['pattern'], w['material'])} in {colour(w['colour'])} and {colour(w['second'])}, trimmed in "
           f"{colour(w['accent'])}, held with {C.FASTENINGS[w['fastening']][0]}."]
    if w["head"] != "none":
        who = "Everyone wears" if w["head_who"] == "all" else f"{_upper(WHO_WORDS[w['head_who']])} wear"
        out.append(f"{who} {C.HEADGEAR[w['head']][1]}.")
    out.append(f"Women wear their hair {C.HAIR_WORDS[w['hair_f']]}, men {C.HAIR_WORDS[w['hair_m']]}, and men keep "
               f"{C.BEARDS[w['beard']][1]}.")
    if w["ornament"] != "none":
        out.append(f"For ornament, {C.ORNAMENTS[w['ornament']][1]} of {w['metal']}.")
    if w["paint"] != "none":
        who = "Everyone wears" if w["paint_who"] == "all" else f"{_upper(WHO_WORDS[w['paint_who']])} wear"
        out.append(f"{who} {C.PAINT[w['paint']][1]}.")
    return " ".join(out)


def notable_words(w: dict) -> str:
    head = C.FINE_HEADGEAR[w["fine_head"]][1].replace("of metal", f"of {w['fine_metal']}")
    return (f"Notables wear {C.FINE_CUTS[w['fine_cut']][1]}, of {C.PATTERNS[w['fine_pattern']][1]} in "
            f"{colour(w['fine_colour'])} and {colour(w['fine_second'])}"
            + (f", {head}" if w["fine_head"] != "none" else "") + f", and ornaments of {w['fine_metal']}.")


def _people(culture, lid) -> str:
    return f"the {culture.tongues.l_name[lid]}" if 0 <= lid < len(culture.tongues.l_name) else "another people"


def dress_story(culture, lid: int, year: int | None = None) -> list[dict]:
    """How a people's dress came to be as it is (to `year`): its beginning, and each change with its cause."""
    born, parent = culture.born[lid]
    changes = [c for c in culture.changes[lid] if year is None or c[0] <= year]
    parted = [doing(c[1], c[3]) for c in changes if c[4] == "parted"]
    if parent >= 0:
        text = f"They parted from {_people(culture, parent)} and dressed as they did"             + (f", but came to {_join(parted)}." if parted else ".")
    else:
        text = f"The first {culture.tongues.l_name[lid]} dressed as their land and means allowed."
    out = [{"year": born, "text": text}]
    for when, slot, old, new, how, source in changes:
        if how == "parted":
            continue
        text = f"Came to {doing(slot, new)}"
        if how in ("trade", "rule", "neighbours"):
            by = {"trade": "through trade", "rule": "their rulers", "neighbours": "their neighbours"}[how]
            text += f", as {_people(culture, source)} did ({by})"
        elif how == "land" and slot in ("colour", "second", "accent", "fine_colour", "fine_second", "metal",
                                        "fine_metal"):
            text += f", as {colour(old) if 'metal' not in slot else old} was no longer to be had"
        elif how == "land":
            text += f", better suited to the {source} land they lived in"
        elif how == "dress":                    # (it went badly with another choice of their dress, as worn then)
            worn = culture.wear_of(lid, when)
            if source == "cut":
                text += f", to go with {C.CUTS[worn['cut']][1]}"
            elif source == "material":
                text += f", which suits their {C.MATERIALS[worn['material']][2]} better"
            else:
                text += f", leaving hair {C.HAIR_WORDS[old]} to the {'men' if source == 'hair_f' else 'women'}"
        else:
            text += ", as fashion changed"
        out.append({"year": when, "text": text + "."})
    return out


# ── emblems ──
def charge_words(kind: str) -> str:
    return C.CHARGE_WORDS.get(kind, kind)


def blazon(arms: dict, realms=None) -> str:
    """The arms described: field, charge, and whatever was added since."""
    field = colour(arms["field"])
    division = arms.get("division") or "plain"
    if division in ("mount", "furrows", "waves"):
        below = {"mount": "a hill", "furrows": "furrowed ground", "waves": "waves"}[division]
        parts = [f"{_upper(field)}, with {below} of {colour(arms['field2'])} below"]
    elif division != "plain":
        parts = [f"{_upper(field)} and {colour(arms['field2'])}, {C.DIVISION_WORDS[division]}"]
    else:
        parts = [_upper(field)]
    parts.append(f"{charge_words(arms['charge']['kind'])} in {colour(arms['charge']['tint'])}")
    chief = arms.get("chief")
    if chief:
        faith = ""
        if realms is not None and chief.get("faith") is not None and chief["faith"] < len(realms.belief.faith):
            faith = f", the sign of the {realms.belief.faith[chief['faith']]['name']} faith"
        parts.append(f"a band of {colour(chief['field'])} above bearing {charge_words(chief['kind'])} in "
                     f"{colour(chief['tint'])}{faith}")
    quarter = arms.get("quarter")
    if quarter:
        parts.append(f"in the corner, {charge_words(quarter['kind'])} in {colour(quarter['tint'])} on "
                     f"{colour(quarter['field'])}")
    if arms.get("border"):
        parts.append(f"a border of {colour(arms['border'])}")
    if arms.get("mark") == "label":
        parts.append("a label of three points")
    return "; ".join(parts) + "."


def _names(culture):
    R, places, tongues = culture.realms, culture.places, culture.tongues
    realm = lambda r: R.realm_list[r]["name"]
    ruler = lambda rid: ruler_name({**R.ruler_list[rid], "epithet": None})
    town = lambda i: (places.name[i] or "an unnamed town") if 0 <= i < len(places.row) else "a town now unknown"
    faith = lambda f: f"the {R.belief.faith[f]['name']} faith" if 0 <= f < len(R.belief.faith) else "another faith"
    people = lambda lid: _people(culture, lid) if lid >= 0 else "its people"
    return realm, ruler, town, faith, people


def _reason(culture, fact: list, arms: dict, r: int) -> str:
    realm, ruler, town, faith, people = _names(culture)
    R = culture.realms
    kind = fact[0]
    charge = charge_words(arms["charge"]["kind"])
    if kind == "name":
        word, role = fact[1], fact[2]
        meaning = R.realm_list[r].get("meaning")
        if role == "colour":
            return f"a {colour(arms['field'])} field, for its name means “{meaning}”"
        if role == "division":
            return f"the field {C.DIVISION_WORDS.get(arms['division'], 'parted')} for the “{word}” of its name"
        return f"{charge} for the “{word}” of its name, “{meaning}”"
    if kind == "cloth":
        return f"the colours of the finest cloth of {people(fact[1])}"
    if kind == "founder":
        gloss = R.ruler_list[fact[1]].get("meaning")
        return f"{charge} for its founder {ruler(fact[1])}, whose name means “{gloss}”"
    if kind == "land":
        feature, i, role = fact[1], fact[2], fact[3]
        what = charge if role == "charge" else f"the field {C.DIVISION_WORDS.get(arms['division'], 'parted')}"
        return f"{what} for {LAND_WORDS.get(feature, 'the land about')} {town(i)}"
    if kind == "seat":
        return f"{charge} for its seat, {town(fact[1])}"
    if kind == "faith":
        return f"above, the sign of {faith(fact[1])}, which its founder {ruler(fact[2])} zealously kept"
    if kind == "rising":
        return f"a broken chain, for it won its freedom from {realm(fact[1])} in a rising"
    if kind == "split":
        return (f"the arms of {realm(fact[1])}, from which it broke away in civil war, with their colours reversed "
                f"and a border added")
    if kind == "heir":
        return (f"{charge} of {realm(fact[1])}, from whose fall it rose, with a label as the mark of a younger line")
    return ""


def arms_story(culture, r: int, year: int | None = None) -> list[dict]:
    """Why a realm's arms look as they do: each version (to `year`) with the recorded facts behind it."""
    realm, ruler, town, faith, people = _names(culture)
    out = []
    for v in culture.arms.get(r, []):
        if year is not None and v["year"] > year:
            break
        arms, facts = v["arms"], v["facts"]
        kind = facts[0][0] if facts else ""
        if kind == "house":
            rid, how, old = facts[0][1:4]
            text = (f"{ruler(rid)} took the throne {FIGHT.get(how, '')} and began a new house, which bore "
                    f"{charge_words(arms['charge']['kind'])} in {colour(arms['charge']['tint'])} instead of {colour(old)}")
        elif kind == "converted":
            text = f"Under {ruler(facts[0][2])}, zealous in it, the realm took up {faith(facts[0][1])} and set its sign above"
        elif kind == "put away":
            old, new = facts[0][1], facts[0][2]
            text = (f"The realm left {faith(old)}" if old >= 0 else "The realm changed its faith") \
                + (f" for {faith(new)}" if new >= 0 else "") + ", and the old sign was taken down"
        elif kind == "conquest":
            q = arms.get("quarter") or {}
            text = (f"Having conquered {realm(facts[0][1])}, it set {charge_words(q.get('kind', ''))} from the arms of "
                    f"{realm(facts[0][1])} in the corner")
        elif kind == "empire":
            text = "It became an empire, and a gold border was added"
        else:
            seat = culture.realms.realm_list[r]["first_capital"]
            text = f"Founded at {town(seat)}, it took its arms: " + "; ".join(
                x for x in (_reason(culture, f, arms, r) for f in facts) if x)
        out.append({"year": v["year"], "text": text + ".", "blazon": blazon(arms, culture.realms)})
    return out


def sign_story(culture, f: int) -> list[dict]:
    """Why a faith's sign looks as it does."""
    realm, ruler, town, faith, people = _names(culture)
    entry = culture.signs.get(f)
    if entry is None:
        return []
    fact = entry["facts"][0]
    sign = entry["sign"]
    if fact[0] == "faith split":
        text = f"It split from {faith(fact[1])} at {town(fact[2])}, and kept that faith's sign within another ring."
    else:
        why, i, event, worships = fact[1], fact[2], fact[3], fact[4]
        happenings = getattr(culture.realms, "happenings", None)
        if event >= 0 and happenings is not None and event < len(happenings.log) and happenings.log[event].get("name"):
            name = happenings.log[event]["name"]
            cause = f" after {'the ' + name[4:] if name.startswith('The ') else name}"
        else:
            cause = FAITH_WHY.get(why, "")
        three = " three times over" if int(sign.get("count", 1)) >= 3 else ""
        text = (f"{_upper(faith(f))} arose at {town(i)}{cause}; it worships {worships}, so its sign is "
                f"{charge_words(sign['kind'])}{three} in {colour(sign['tint'])} on {colour(sign['field'])}.")
    return [{"year": entry["year"], "text": text}]
