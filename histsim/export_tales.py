"""Names and rumours for a region export (docs/m5-design.md, Part D): names.md and rumours.md.

Names are coined here, the way the history coins its own (the words of a language joined in its own order), but they
are not in the history: nothing is written back. Rumours retell real records; about half are muddled, and the key at
the end of rumours.md says for each what is true, where it comes from, and what was changed.
"""

from __future__ import annotations

import numpy as np

from .export_region import Region, count, join, upper
from .sim import rng
from .sim import tongues_sounds as P
from .sim import tongues_tuning as TT
from .sim.realms import Namer
from .sim.tongues import MAX_NAME
from .sim.tongues_words import ADJECTIVES, FEATURE_NOUNS, NOUN_MODIFIERS

LANGUAGES_NAMED = 4          # languages given names of their own
PEOPLE_NAMES = 12
PLACE_NAMES = 10
RUMOURS = 12
SEA_NOUNS = {"shore", "bay", "island", "sea"}


def circle_key(r: Region) -> int:
    """A whole number for the circle, so that every circle draws its own names and rumours."""
    return ((int(round(r.lat * 100)) + 9000) * 36001 + (int(round(r.lon * 100)) + 18000)) * 2501 + int(round(r.radius))


def _seed(r: Region) -> int:
    return int(getattr(r.sim, "seed", 0) or 0)


# ── names ───────────────────────────────────────────────────────────────────────────────────────────────────
def coined_names(r: Region) -> list[dict]:
    """For the region's chief living languages: people's names and place names, with the words they were made from."""
    tongues = r.sim.tongues
    namer = Namer(_seed(r))
    namer.tongues = tongues                         # (read only: bind() is not needed to look words up)
    taken = {str(n).lower() for n in r.places.name if n}
    taken |= {t["name"].lower() for t in r.towns + r.ruins}
    if r.kingdoms:                                  # nor anyone's name in the records
        taken |= {str(x.get("name", "")).lower() for x in r.R.ruler_list}
        taken |= {str(x.get("name", "")).lower() for x in r.R.realm_list}
        for x in r.R.belief.faith:
            taken |= {str(x.get("name", "")).lower(), str(x.get("prophet", "")).lower()}
    taken |= {str(n).lower() for n in r.sim.tongues.l_name}
    key = circle_key(r)
    out = []
    langs = [x for x in r.speech["languages"] if x.get("died") is None]
    for x in langs[:LANGUAGES_NAMED]:
        lid = x["id"]
        people, seen = [], set()
        for k in range(PEOPLE_NAMES * 4):
            if len(people) >= PEOPLE_NAMES:
                break
            try:
                name, gloss = namer.person(lid, f"export.names/{lid}", r.year, key * 64 + k)
            except (ValueError, KeyError, IndexError):
                break
            if len(name) < 3 or name.lower() in seen or name.lower() in taken:
                continue
            seen.add(name.lower())
            people.append({"name": name, "meaning": gloss.replace(" ", "-")})
        places = _place_names(r, lid, key, taken | seen)
        out.append({"language": x["name"], "id": lid, "species": r.species[x["species"]]
                    if x.get("species") is not None and x["species"] < len(r.species) else None,
                    "towns": x["towns"], "people": people, "places": places})
    return out


def _place_names(r: Region, lid: int, key: int, taken: set) -> list[dict]:
    tongues = r.sim.tongues
    try:
        lex = tongues._language_lexicon(lid)[0]
    except (ValueError, KeyError, IndexError, AttributeError):
        return []
    words = lex[1:-1].split("#")
    at = tongues._at
    vowel = P.commonest_vowel(lex)
    anchor = tongues.l_anchor[lid] if lid < len(tongues.l_anchor) else None
    head_first = bool((tongues.traits.get(anchor) or {}).get("head_first", False))
    marks = getattr(tongues, "land_marks", None)
    features = list(FEATURE_NOUNS)
    coast = r.land["sea_share"] > 0.02 if "sea_share" in r.land else True
    g = rng.generator(_seed(r), f"export.places/{lid}", r.year, key)
    rows = r.rows
    out, seen = [], set()
    longest = MAX_NAME
    for _ in range(PLACE_NAMES * 8):
        if len(out) >= PLACE_NAMES:
            break
        row = int(rows[int(g.integers(rows.size))])
        bits = int(marks[row]) if marks is not None else 0
        offered = [f for n, f in enumerate(features) if bits >> n & 1]
        if not offered:
            offered = ["plain"] if "plain" in features else features
        weights = np.array([0.3 if f == "plain" else 1.0 for f in offered])
        feature = offered[int(g.choice(len(offered), p=weights / weights.sum()))]
        nouns = [n for n in FEATURE_NOUNS[feature] if coast or n not in SEA_NOUNS] or FEATURE_NOUNS[feature]
        noun = nouns[int(g.integers(len(nouns)))]
        roll = g.random()
        mod = (ADJECTIVES[int(g.integers(len(ADJECTIVES)))] if roll < 0.55 else
               NOUN_MODIFIERS[int(g.integers(len(NOUN_MODIFIERS)))] if roll < 0.9 else None)
        if noun not in at or (mod is not None and mod not in at) or mod == noun:
            continue
        if mod is None:
            form, meaning = words[at[noun]], noun
        else:
            form = tongues._compose(words[at[mod]], words[at[noun]], vowel, head_first, longest) or words[at[noun]]
            meaning = f"{mod}-{noun}"
            if len(form) > TT.NAME_COINED_MAX:
                form = P.repair(form[:TT.NAME_COINED_MAX], vowel, longest) or words[at[noun]]
        name = P.spell(form).replace("'", "").capitalize()
        if len(name) < 3 or name.lower() in taken or name.lower() in seen:
            continue
        seen.add(name.lower())
        out.append({"name": name, "meaning": meaning, "feature": feature})
    return out


def names(r: Region, coined: list[dict] | None = None) -> str:
    coined = coined_names(r) if coined is None else coined
    lines = ["# Names", "",
             "Coined for this export, in the way the history coins its own names, from the words of the region's "
             f"languages as they are spoken in year {r.now}. **They are not in the history**: no one in the records "
             "bears them. Use them for the people and places a session needs. Place names join a word for a kind "
             "of land with a word that marks it, in each language's own order.", ""]
    if not coined:
        lines.append("No language is spoken in the region, so no names are coined.")
        return "\n".join(lines) + "\n"
    for x in coined:
        who = f"spoken by {x['species']}" if x["species"] else ""
        where = f"in {join(x['towns'][:4] + (['elsewhere'] if len(x['towns']) > 4 else []))}" if x["towns"] else ""
        lines += [f"## In {x['language']}", ""]
        if who or where:
            lines += [upper(" ".join(p for p in (who, where) if p)) + ".", ""]
        if x["people"]:
            lines += ["People: " + "; ".join(f"**{p['name']}** ({p['meaning']})" for p in x["people"]) + ".", ""]
        if x["places"]:
            lines += ["Places: " + "; ".join(f"**{p['name']}** ({p['meaning']})" for p in x["places"]) + ".", ""]
    return "\n".join(lines).rstrip() + "\n"


# ── rumours ─────────────────────────────────────────────────────────────────────────────────────────────────
def _ago(r: Region, year: int) -> str:
    n = r.year - int(year)
    if n <= 1:
        return "this past year"
    if n < 15:
        return f"{n} years back"
    if n < 40:
        return "when I was young"
    if n < 90:
        return "in my grandmother's day"
    if n < 300:
        return f"some {count(n)} years ago"
    ways = ("long ago", "in the old days", f"some {count(round(n, -2))} years ago",
            "in the days of our forefathers' forefathers", "long before anyone now living was born")
    return ways[(int(year) * 7 + n) % len(ways)]


def _shifted(r: Region, year: int, u: float) -> tuple[str, str]:
    """A time told wrong: (words, what was changed)."""
    n = r.year - int(year)
    if n >= 150:
        return "not so long ago, in my grandmother's day", f"it was {count(n)} years before {r.year}, not within living memory"
    far = int(n * (3 + 4 * u)) + 100
    return f"some {count(far)} years ago", f"it was {years_word(n)} before {r.year}, not {count(far)}"


def years_word(n: int) -> str:
    return f"{n} year{'s' if n != 1 else ''}"


def _more(n: float, u: float) -> int:
    return int(max(n, 1) * (4 + 6 * u))


class _Rumours:
    def __init__(self, r: Region):
        self.r = r
        self.key = circle_key(r)
        self.g = rng.generator(_seed(r), "export.rumours", r.year, self.key)
        self.realm_names = [x["title"] for x in r.realms]
        self.gods = sorted({f["worships"] for f in r.faiths if f.get("worships")})
        self.annal = {a["id"]: a for a in r.annals}

    def town_row(self, i):
        p = self.r.places
        return int(p.row[i]) if 0 <= i < len(p.row) else None

    def other_town(self, not_name: str) -> str | None:
        names = [self.r.town_name(t["id"]) for t in self.r.towns[:12]]
        names = [n for n in names if n != not_name]
        return names[int(self.g.integers(len(names)))] if names else None

    def other_realm(self, not_names) -> str | None:
        pool = [n for n in self.realm_names if n not in not_names]
        if not pool:
            pool = sorted({self.r.realm_name(a["realms"][0]) for a in self.r.annals
                           if a["kind"] == "realm_founded" and a["year"] <= self.r.year and a["realms"]} - set(not_names))
        return pool[int(self.g.integers(len(pool)))] if pool else None

    def candidates(self) -> list[dict]:
        r, out = self.r, []
        local = [h for h in r.happened if h["source"].startswith("annal ") and h.get("local")
                 and not h.get("folded")]
        for h in local:
            a = self.annal.get(h["id"])
            if a is None:
                continue
            c = self.from_annal(a, h)
            if c:
                out.append(c)
        for h in r.happened:
            if h["source"].startswith("event ") and not h.get("folded"):
                e = next((e for e in r.events if e["id"] == h["id"]), None)
                if e is not None:
                    out.append(self.from_event(e, h))
        told = " ".join(h["text"] for h in r.happened if h["source"].startswith("event ") and not h.get("folded"))
        for t in r.ruins[:8]:
            if t.get("drowned") is not None and t["abandoned"] == t["drowned"] and r.town_name(t["id"]) in told:
                continue                                     # (its sinking is told as the event)
            if t.get("abandoned") is not None:
                out.append(self.from_ruin(t))
        for m in r.landmarks:
            c = self.from_landmark(m)
            if c:
                out.append(c)
        for x in r.tensions:
            if x.get("source", "").startswith(("war ", "realm ")) and not x["text"].endswith("troubled."):
                text = x["text"][5:] if x["text"].startswith("War: ") else x["text"]
                said = "They say " + text[0].lower() + text[1:]
                out.append({"kind": "now", "source": x["source"], "year": r.year,
                            "row": None, "weight": float(x["weight"]) - 1, "said": said, "truth": x["text"],
                            "muddles": []})
        for x in r.realms:
            c = self.from_ruler(x)
            if c:
                out.append(c)
        return [c for c in out if c]

    # each candidate: kind, source, year, row, weight, said (told true), truth, muddles [(said, what)]
    def from_annal(self, a, h) -> dict | None:
        r, k, f = self.r, a["kind"], a["figures"] or {}
        ss = a["settlements"]
        town = r.town_name(ss[0]) if ss else None
        row = self.town_row(ss[0]) if ss else None
        y = a["year"]
        when = _ago(r, y)
        u = float(self.g.random())
        base = {"kind": k, "source": f"annal {a['id']}", "year": y, "row": row, "weight": h["weight"],
                "truth": h["text"] + f" (year {y})"}
        realm = lambda i: r.realm_name(a["realms"][i]) if len(a["realms"]) > i else None
        if k == "battle" and len(a["realms"]) >= 2 and town:
            dead = sum(f.get("dead") or [0]) + (f.get("civilians") or 0)
            win = f.get("winner")
            if win not in a["realms"][:2]:
                return None
            lose = a["realms"][1] if win == a["realms"][0] else a["realms"][0]
            w, l = r.realm_name(win), r.realm_name(lose)
            said = f"Plough the fields by {town} and you turn up bones. {upper(w)} beat {l} there {when}, " \
                   f"and about {count(dead)} died."
            more = _more(dead, u)
            return {**base, "said": said, "muddles": [
                (said.replace(f"about {count(dead)} died", f"{count(more)} died, more than any battle since"),
                 f"about {count(dead)} died, not {count(more)}"),
                (f"Plough the fields by {town} and you turn up bones. {upper(l)} beat {w} there {when}, and the "
                 f"crows ate well.", f"{w} won the battle, not {l}")]}
        if k in ("taken", "subdued", "sacked", "razed") and a["realms"] and town:
            who = realm(0)
            killed = f.get("killed")
            verb = {"taken": "took {}", "subdued": "took {} by force", "sacked": "sacked {}", "razed": "burned {}"}[k]
            said = f"{upper(who)} {verb.format(town)} {when}" + (f"; about {count(killed)} were killed." if killed else ".")
            other = self.other_realm([who])
            muddles = []
            if other:
                muddles.append((said.replace(upper(who), upper(other), 1), f"it was {who}, not {other}"))
            if killed:
                more = _more(killed, u)
                muddles.append((said.replace(f"about {count(killed)} were killed", f"{count(more)} were put to "
                                f"the sword"), f"about {count(killed)} were killed, not {count(more)}"))
            return {**base, "said": said, "muddles": muddles}
        if k == "faith_founded" and town:
            prophet, god = f.get("prophet"), f.get("worships")
            faith = r.faith_name(a["faiths"][0]) if a["faiths"] else "a faith"
            said = f"The prophet {prophet} first taught the worship of the {god} at {town}, {when}." if prophet \
                else f"{upper(faith)} began at {town}, {when}."
            other = self.other_town(town)
            muddles = [(said.replace(f"at {town}", f"at {other}"), f"it began at {town}, not {other}")] if other else []
            words, what = _shifted(r, y, u)
            muddles.append((said.replace(when, words), what))
            return {**base, "weight": base["weight"] + 1, "said": said, "muddles": muddles}
        if k == "ruler_died" and f.get("how") not in (None, "old age", "natural") and a["rulers"]:
            who = r.ruler_name(a["rulers"][0])
            how = str(f["how"]).replace("_", " ")
            said = f"{who} of {realm(0) or 'the old realm'} was {how} {when}" + \
                   (f", only {years_word(f['reign'])} after taking the throne." if f.get("reign") is not None else ".")
            if how == "overthrown":
                said = said.replace("was overthrown", "was overthrown and killed")
            words, what = _shifted(r, y, u)
            return {**base, "said": said, "muddles": [(said.replace(when, words), what)]}
        if k == "abandoned" and town:
            return None                                          # told from the ruin
        if k == "realm_fell" and a["realms"] and f.get("years"):
            n = int(f["years"])
            said = f"{upper(realm(0))} lasted {years_word(n)} before it fell apart, {when}."
            longer = n * 3 + 500
            return {**base, "row": row, "said": said, "muddles": [
                (said.replace(years_word(n), f"a thousand years and more" if longer >= 1000 else years_word(longer)),
                 f"it lasted {years_word(n)}")]}
        if k == "struck" and town:
            loss = f.get("loss")
            e = next((e for e in r.events if a["events"] and e["id"] == a["events"][0]), None)
            name = r.event_name(e) if e is not None else (f.get("event_name") or "a hard year")
            name = "the " + name[4:] if name.startswith("The ") else name
            if loss is None:
                return None
            share = int(round(float(loss) * 100))
            said = f"{town} lost about {share} in 100 of its people to {name}, {when}."
            god = self.gods[int(self.g.integers(len(self.gods)))] if self.gods else None
            muddles = [(said.replace(f"about {share} in 100", f"half"), f"it lost about {share} in 100, not half")]
            if god:
                muddles.append((said.rstrip(".") + f": the {god} was angry with {town}, the priests say.",
                                f"nothing in the record says {name} was sent by any god"))
            return {**base, "said": said, "muddles": muddles}
        return None

    def from_event(self, e, h) -> dict | None:
        r = self.r
        u = float(self.g.random())
        name = r.event_name(e)
        deaths = (e.get("effects") or {}).get("deaths") or 0
        row = r.event_row(e)
        y = e["year"]
        when = _ago(r, y)
        kind = str(e.get("type", "event")).replace("_", " ")
        said = f"{upper(name)} came {when}" + (f", and about {count(deaths)} died of it, all told." if deaths
                                                 else ", though few died of it.")
        base = {"kind": e.get("type", "event"), "source": f"event {e['id']}", "year": y, "row": row,
                "weight": h["weight"] + 1, "said": said, "truth": h["text"] + f" ({'an' if kind[:1] in 'aeiou' else 'a'} {kind}, year {y})"}
        muddles = []
        if deaths:
            more = _more(deaths, u)
            muddles.append((said.replace(f"about {count(deaths)} died", f"{count(more)} died"),
                            f"about {count(deaths)} died, not {count(more)}"))
        if self.gods:
            god = self.gods[int(self.g.integers(len(self.gods)))]
            muddles.append((said.rstrip(".") + f". The {god} sent it, for the wickedness of the towns.",
                            f"the record gives no god a hand in it; it was a {kind}"))
        words, what = _shifted(r, y, u)
        muddles.append((said.replace(when, words), what))
        return {**base, "muddles": muddles}

    def from_ruin(self, t) -> dict | None:
        r = self.r
        y = t["abandoned"]
        when = _ago(r, y)
        name = r.town_name(t["id"])
        why = (t.get("why") or "").split(" Behind it:")[0].split(" Before that:")[0].strip()
        if why.startswith(name + " "):
            why = "It" + why[len(name):]
        said = f"{name} was left empty {when}. " + (why if why else "No one now remembers why.")
        u = float(self.g.random())
        muddles = [(f"{name} was left empty {when}. It was cursed; do not sleep there.",
                    "nothing in the record speaks of a curse")]
        if t.get("drowned") is not None and not t.get("rose"):
            said = f"{name} lies under the sea: it went down {when}."      # (the why tells the same sinking)
            muddles = [(f"{name} lies under the sea: the sea took it for the pride of its people.",
                        "the record tells only of the land sinking, not of any pride"),
                       (f"On still nights the bells of {name} ring under the waves.",
                        "nothing in the record speaks of bells")]
        words, what = _shifted(r, y, u)
        muddles.append((said.replace(when, words, 1), what))
        return {"kind": "ruin", "source": f"annal {t['annal']}" if t.get("annal") is not None else f"place {t['id']}",
                "year": y, "row": t["row"], "weight": 4 + min(3, (t.get("peak") or 0) / 1000), "said": said,
                "truth": f"{name} was abandoned in {y}." + (f" {t['why']}" if t.get("why") else ""),
                "muddles": muddles}

    def from_landmark(self, m) -> dict | None:
        r = self.r
        if m["kind"] == "volcano" and m.get("eruptions"):
            last = max((e["year"] for e in r.events if e.get("type") == "eruption" and r.event_row(e) is not None
                        and r._row_km(r.event_row(e), m["row"]) < 60), default=None)
            if last is None:
                return None
            name = m.get("name") or "the burning mountain"
            times = {1: "once", 2: "twice"}.get(m["eruptions"], f"{m['eruptions']} times")
            said = f"{upper(name)} has woken {times}; the last was {_ago(r, last)}. " \
                   f"It lies {r.where(m['row'])}."
            return {"kind": "volcano", "source": f"landmark volcano at row {m['row']}", "year": last, "row": m["row"],
                    "weight": 5, "said": said, "truth": m["text"],
                    "muddles": [(said.replace(_ago(r, last), "only last spring"),
                                 f"it last erupted in {last}, not last spring")]
                    if r.year - last > 2 else []}
        if m["kind"] == "deposit":
            here = r.where(m["row"])
            what = str(m["name"]).lower()
            said = f"There is {what} to be had {here}."
            other = next((t for t in r.towns[:10] if r._row_km(t["row"], m["row"]) > 150), None)
            muddles = []
            if other:
                wrong = f"in the hills by {other['name']}"
                muddles.append((f"There is {what} to be had {wrong}.",
                                f"the {what} is {here}, not by {other['name']}"))
            return {"kind": "deposit", "source": f"landmark deposit at row {m['row']}", "year": r.year,
                    "row": m["row"], "weight": 4.5, "said": said, "truth": m.get("text") or said, "muddles": muddles}
        return None

    def from_ruler(self, x) -> dict | None:
        r, ruler = self.r, x.get("ruler")
        if not ruler or not x.get("towns_here"):
            return None
        traits = ruler.get("traits") or []
        age = ruler.get("age")
        if not traits and age is None:
            return None
        name = ruler["name"]
        bits = [f"{name}, who rules {x['title']}"]
        said = f"{bits[0]}, is {join(traits) or 'nothing out of the ordinary'}" + \
               (f", and {age} years old." if age is not None else ".")
        muddles = []
        if age is not None:
            wrong = age + 30 if age < 45 else max(12, age - 30)
            muddles.append((said.replace(f"{age} years old", f"{wrong} years old"),
                            f"{name} is {age}, not {wrong}"))
        capital = x.get("capital")
        row = self.town_row(capital) if capital is not None else None
        return {"kind": "ruler", "source": f"ruler {ruler['id']}", "year": r.year, "row": row,
                "weight": 6 if ruler.get("child") or ruler.get("old") else 4.5, "said": said,
                "truth": f"{name} of {x['title']}, ruling since {ruler.get('since')}: " +
                         (join(traits) or "no marked traits") + (f"; aged {age}" if age is not None else "") + ".",
                "muddles": muddles}

    def speaker(self, row) -> str:
        towns = self.r.towns
        if not towns:
            return "a wanderer"
        if row is None:
            return towns[int(self.g.integers(min(5, len(towns))))]["name"]
        near = sorted(towns, key=lambda t: (self.r._row_km(t["row"], row), t["id"]))
        pool = [t for t in near[:4] if self.r._row_km(t["row"], row) > 1] or near[:1]
        return pool[int(self.g.integers(len(pool)))]["name"]

    def pick(self) -> list[dict]:
        cands = self.candidates()
        for c in cands:
            age = self.r.year - c["year"]
            c["score"] = c["weight"] + 2.0 * float(self.g.random()) + (3 if age < 60 else 2 if age < 200 else 0)
        cands.sort(key=lambda c: (-c["score"], c["source"]))
        chosen, per = [], {}
        seen = set()
        for c in cands:
            group = "event" if c["source"].startswith("event ") else c["kind"]
            most = 3 if group == "event" else 1 if group in ("deposit", "now") else 2
            if c["source"] in seen or per.get(group, 0) >= most:
                continue
            seen.add(c["source"])
            per[group] = per.get(group, 0) + 1
            chosen.append(c)
            if len(chosen) >= RUMOURS:
                break
        chosen.sort(key=lambda c: (c["year"], c["source"]))
        can = [n for n, c in enumerate(chosen) if c["muddles"]]
        order = self.g.permutation(len(can))
        muddle = {can[int(i)] for i in order[: len(chosen) // 2]}
        out = []
        for n, c in enumerate(chosen):
            told = {"said": c["said"], "true": True, "changed": None}
            if n in muddle and c["muddles"]:
                said, what = c["muddles"][int(self.g.integers(len(c["muddles"])))]
                told = {"said": said, "true": False, "changed": what}
            out.append({"heard_in": self.speaker(c["row"]), "kind": c["kind"], "source": c["source"],
                        "year": c["year"], "truth": c["truth"], **told})
        return out


def rumours_data(r: Region) -> list[dict]:
    return _Rumours(r).pick()


def rumours(r: Region, told: list[dict] | None = None) -> str:
    told = rumours_data(r) if told is None else told
    lines = ["# Rumours", "",
             "What people in the region say. Each retells something in the history; about half are muddled in the "
             "telling. The key at the end says which, what really happened, and where in the history it is.", ""]
    if not told:
        return "\n".join(lines + ["Nothing is told here: no one lives in the region, or nothing has happened.", ""])
    for n, x in enumerate(told, 1):
        lines.append(f"{n}. “{x['said']}” — heard in {x['heard_in']}.")
    lines += ["", "## Key (for the game master)", ""]
    for n, x in enumerate(told, 1):
        verdict = "True." if x["true"] else f"Muddled: {x['changed']}."
        lines.append(f"{n}. {verdict} {x['truth']} [{x['source']}]")
    return "\n".join(lines) + "\n"
