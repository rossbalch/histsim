"""Why things happened, and a person's life, told from the annals. Everything here is worked out when it is read, from
records and traits the history already holds, so it draws no chance, changes no history and works on saved ones."""

from __future__ import annotations

import re

NEAR = 6                # years either side of a town's loss in which a happening at it counts as a cause
WAR_LONG = 5            # a war this many years old wears on a realm
STRAIN_YEARS = 25       # famine or an empty treasury this long before a fall from power still counts
LIFE_MOST = 16          # lines in a life

HAZARDS = {"earthquake": "an earthquake", "flood": "a great flood", "eruption": "a volcano's eruption",
           "river_moved": "the river shifting its bed", "sea_rose": "the sea rising"}
FAMINE_FROM = {"war": " after war burned the fields", "cold": " after harvests failed in the cold",
               "drought": " after the rains failed", "routes cut": " with the roads cut"}
MOTIVE = {"grudge": "to settle an old grudge", "envy": "out of envy", "treachery": "by treachery",
          "greed": "out of greed", "pride": "believing no one fitter to rule", "ambition": "out of ambition"}


def join(parts) -> str:
    if len(parts) <= 1:
        return "".join(parts)
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def _once(parts, most=3) -> list[str]:
    return list(dict.fromkeys(p for p in parts if p))[:most]


# ── a town's hard years ──
def _spell(teller, year):
    for a in teller.R.annals.log:
        if a["kind"] == "climate_spell" and a["figures"].get("spell") in ("cold", "dry") \
                and a["year"] <= year <= a["year"] + (a["figures"].get("years") or 0):
            return "a long cold spell" if a["figures"]["spell"] == "cold" else "a long drought"
    return None


def _war_on(teller, r, year):
    """The war realm r was in during `year`: (the other realm, the year it began), or None."""
    on = {}
    for a in teller.R.annals.about("realms", r):
        if a["year"] > year or a["kind"] not in ("war", "peace") or len(a["realms"]) != 2:
            continue
        other = a["realms"][1] if a["realms"][0] == r else a["realms"][0]
        if a["kind"] == "war":
            on[other] = a["year"]
        else:
            on.pop(other, None)
    ended = {o for o in on if (teller.R.realm_list[o].get("ended") or year + 1) <= year}
    on = {o: y for o, y in on.items() if o not in ended}
    return min(on.items(), key=lambda x: x[1]) if on else None


def hardship(teller, a) -> list[str]:
    """What the records show happening to a town when it lost people without a named disaster."""
    town, year = a["settlements"][0], a["year"]
    out = []
    for b in teller.R.annals.about("settlements", town):
        f, k = b["figures"], b["kind"]
        if k == "famine" and f.get("began", b["year"]) - 2 <= year <= b["year"] + 2:
            out.append("famine" + FAMINE_FROM.get(f.get("cause"), ""))
        elif k == "plague" and f.get("began", b["year"]) - 2 <= year <= b["year"] + 2:
            out.append(f.get("name") or "plague")
        elif k == "shortage" and abs(b["year"] - year) <= NEAR:
            out.append(f"a lack of {str(f.get('good', f.get('staple', 'grain'))).replace('_', ' ')}")
        elif k in HAZARDS and abs(b["year"] - year) <= NEAR:
            out.append(HAZARDS[k])
    out.append(_spell(teller, year))
    for r in a["realms"][:1]:
        if _war_on(teller, r, year) and not any("war" in str(x) for x in out):
            out.append("war")
    return _once(out)


# ── trouble in a realm ──
def troubles(teller, r, year, causes) -> list[str]:
    """What had turned a realm against its ruler (or split it) by `year`: the recorded strains first."""
    log = teller.R.annals.log
    out = []
    todo, seen = list(causes), set()
    while todo:
        i = todo.pop(0)
        if not 0 <= i < len(log) or i in seen:
            continue
        seen.add(i)
        c = log[i]
        k, rs, ss = c["kind"], c["realms"], c["settlements"]
        town = teller.town(ss[0]) if ss else None
        if k in ("coup", "ruler_died"):                          # what lay behind that, not the deed itself
            todo += c["causes"]
        elif k == "battle" and len(rs) == 2:
            foe = teller.realm_short(rs[1] if rs[0] == r else rs[0])
            lost = c["figures"].get("winner") != r
            out.append(f"defeat in war with {foe}" if lost else f"the cost of war with {foe}")
        elif k == "taken" and len(rs) == 2:
            out.append(f"the loss of {town} to {teller.realm_short(rs[0])}" if rs[1] == r
                       else f"the cost of war with {teller.realm_short(rs[1])}")
        elif k in ("sacked", "razed") and town:
            out.append(f"the {'sack' if k == 'sacked' else 'razing'} of {town}")
        elif k == "struck" and ss:
            why = hardship(teller, c)
            out.append(f"{why[0]} at {town}" if why else f"hard years at {town}")
        elif k == "succession_crisis":
            out.append("a quarrel over the throne")
        elif k == "crowned" and c["figures"].get("how") == "child":
            out.append("rule by regents for a child")
        elif k == "rising" and town:
            out.append(f"revolt at {town}")
        elif k == "defection" and town:
            out.append(f"{town} going over to {teller.realm_short(rs[1])}")
        elif k == "unrest":
            out.append("a wave of unrest")
    war = _war_on(teller, r, year)
    if war and year - war[1] >= WAR_LONG:
        out.append(f"a war with {teller.realm_short(war[0])} that had dragged on for {year - war[1]} years")
    for a in teller.R.annals.about("realms", r):
        if year - STRAIN_YEARS <= a["year"] <= year:
            if a["kind"] == "famine":
                out.append("famine")
            elif a["kind"] == "bankruptcy":
                out.append("an empty treasury")
    return _once(out)


def faults(teller, rid) -> list[str]:
    """What people had against a ruler themself."""
    t = teller.R.ruler_list[rid].get("traits") or {}
    out = []
    if t.get("cruelty", 0.5) > 0.7:
        out.append("cruelty")
    if t.get("justice", 0.5) < 0.3:
        out.append("unfair dealing")
    if t.get("ability", 0.5) < 0.3:
        out.append("weak and muddled rule")
    return out


def overthrow(teller, a) -> str:
    """The sentences that follow "X was overthrown": why."""
    r, rid = a["realms"][0], a["rulers"][0]
    said = []
    had = troubles(teller, r, a["year"], a["causes"])
    if had:
        said.append(f"The realm had suffered {join(had)}.")
    own = faults(teller, rid)
    if own:
        said.append(f"Many had come to hate their {join(own)}.")
    if not said:
        said.append("No great grievance is recorded: rivals simply wanted the throne.")
    return " " + " ".join(said)


def coup(teller, a) -> str:
    f = a["figures"]
    motive = MOTIVE.get(f.get("motive") or ("ambition" if "ambition" in a["why"] else None))
    had = troubles(teller, a["realms"][0], a["year"], a["causes"])
    own = faults(teller, a["rulers"][0]) if a["rulers"] else []
    said = []
    if motive:
        said.append(f"{f['who']} acted {motive}.")
    if had:
        said.append(f"Discontent was ripe after {join(had)}.")
    if own:
        said.append(f"Few would defend a ruler known for {join(own)}.")
    return (" " + " ".join(said)) if said else ""


# ── a life ──
REIGN = {"war": 5, "taken": 4, "rising": 4, "coup": 4, "famine": 4, "succession_crisis": 3, "peace": 3, "defection": 3,
         "capital_moved": 2, "converted": 3, "realm_founded": 4, "institution": 1, "abandoned": 3, "plague": 4,
         "battle": 2, "sacked": 4, "razed": 4}
LIVED = ("famine", "plague", "earthquake", "flood", "eruption", "sacked", "razed", "taken", "rising", "abandoned")


def life(teller, chars, cid: int, until: int, bonds: bool = True) -> list[dict]:
    """A person's life in order: where they came from, what they did, what they lived through, how it ended."""
    c = chars.people[cid]
    log = teller.R.annals.log
    kind = teller.kind_of(c["species"])
    lines, told = [], set()

    def add(year, text, weight, annal=None):
        if text and year <= until and annal not in told:
            if annal is not None:
                told.add(annal)
            lines.append((int(year), weight, len(lines), text))

    def record(a, weight, lead=""):
        teller.now = a["year"]
        text = teller.sentence(a)
        if text:
            add(a["year"], lead + text, weight, a["id"])

    home = f" in {c['home']}" if c["home"] else ""
    nature = f" They were known as {join(c['traits'])}." if c["traits"] else ""
    add(c["born"], f"{c['name']} was born{home}, one of the {kind}.{nature}", 10)
    if c.get("was"):
        add(c["born"] + 20, f"They first made their name as {'an' if c['was'][0] in 'aeiou' else 'a'} {c['was']}.", 6)
    for d in c["deeds"]:
        d = {**d, "text": re.sub(r"1 (town|battle|rising)s", r"1 ", d["text"])}     # (as older saves have it)
        a = log[d["annal"]] if d.get("annal") is not None and 0 <= d["annal"] < len(log) else None
        if a is not None:
            teller.now = a["year"]
            said = teller.sentence(a)
            if said:
                add(d["year"], f"They {d['text']}. {said}", 8, a["id"])
                continue
        add(d["year"], f"They {d['text']}.", 6)

    rid = c.get("ruler")
    if rid is not None and rid < len(teller.R.ruler_list):                # a reign, and what befell the realm in it
        ruler = teller.R.ruler_list[rid]
        r, start = ruler["realm"], ruler.get("crowned", c["born"])
        end = ruler.get("died") or until
        for a in teller.R.annals.about("realms", r):
            if a["kind"] in ("crowned", "ruler_died", "ruler_left") and rid in a["rulers"][:1]:
                record(a, 9)
            elif start <= a["year"] <= end and a["kind"] in REIGN:
                record(a, REIGN[a["kind"]])
    town = c["place"]                                                     # what they lived through at home
    last = min(c["died"], until) if c["died"] is not None else until
    for a in teller.R.annals.about("settlements", town):
        if c["born"] < a["year"] <= last and a["kind"] in LIVED:
            record(a, 3, "They lived through this: " if a["kind"] != "taken" else "In their time: ")

    if rid is None:                                                       # the wider world they grew old in
        home_realm = c["realm"]
        if home_realm is not None and home_realm < len(teller.R.realm_list):
            for a in teller.R.annals.about("realms", home_realm):
                if c["born"] + 12 < a["year"] <= last and a["kind"] in ("realm_founded", "war", "converted", "succession_crisis",
                                                                        "coup", "realm_fell", "famine", "institution"):
                    record(a, 2, "In their lifetime: ")
    for a in log:
        if a["kind"] == "climate_spell" and c["born"] + 6 < a["year"] <= last:
            record(a, 1, "In their lifetime: ")

    for b in chars.bonds_of(cid)[:3] if bonds else []:         # (bonds are the present's: left out looking back)
        other = chars.people[b["with"]]
        because = f": {join(b['because'][-2:])}" if b["because"] else ""
        add(last, f"They counted {other['name']} the {other['calling']} as {_bond_word(b['kind'])}{because}.", 5)
    if c["died"] is not None and c["died"] <= until:
        if not any(y == c["died"] and "died" in t for y, _, _, t in lines):
            add(c["died"], f"{c['name']} died at {c['died'] - c['born']}.", 10)
    kept = sorted(lines, key=lambda x: (-x[1], x[0], x[2]))[:LIFE_MOST]
    return [{"year": y, "text": t} for y, _, _, t in sorted(kept, key=lambda x: (x[0], x[2]))]


def _bond_word(kind: str) -> str:
    return kind if kind in ("kin",) else f"{'an' if kind[0] in 'aeiou' else 'a'} {kind}"
