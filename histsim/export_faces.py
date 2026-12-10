"""A sheet of test faces: people drawn from the places of a history, grouped by species and climate, so that their
variety, and how looks follow ancestry and climate, can be judged by eye; then the dress of the largest peoples, with
how it came to be, and the arms of realms and the signs of faiths, each with its story. Read only.

sheet(sim, each=12) -> an HTML page as text.
"""

from __future__ import annotations

import html

import numpy as np

from . import emblems
from .portraits import draw
from .sim import rng
from .sim.culture_words import colour

# climate groups: (name, test of (temperature, rain))
CLIMATES = (("Cold", lambda t, r: t < 3), ("Cool", lambda t, r: (t >= 3) & (t < 11)),
            ("Mild", lambda t, r: (t >= 11) & (t < 20)), ("Hot and dry", lambda t, r: (t >= 20) & (r < 700)),
            ("Hot and wet", lambda t, r: (t >= 20) & (r >= 700)))
AGES = (0.12, 0.3, 0.42, 0.52, 0.65, 0.84)       # shares of a lifespan, taken in turn
LEAST = 2000                                    # people a species needs in a climate to be shown there
PEOPLES = 14                                    # peoples whose dress is shown, the largest first
REALMS = 40                                     # realms whose arms are shown, the living first


def faces(sim, species: int, rows: np.ndarray, count: int, salt: int = 0) -> list[dict]:
    """`count` people of a species living among `rows`, likelier where more of them live."""
    pop = sim.peoples.pop[species, rows]
    total = np.cumsum(pop)
    spec = sim.scenario.species[species]
    out = []
    for n in range(count):
        key = species * 1_000_003 + salt * 7919 + n
        u = rng.uniform(sim.seed, "faces.who", sim.year, [key])[0]
        row = int(rows[min(int(np.searchsorted(total, u * total[-1], "right")), len(rows) - 1)])
        sex = "f" if (n + salt // 6) % 2 == 0 else "m"
        age = AGES[(n // 2 + n % 2 * 3 + salt) % len(AGES)]
        comm = int(sim.comm[species, row])
        language = int(sim.tongues.c_lang[comm]) if comm >= 0 else -1
        temp, rain = float(sim.world.temp_year[row]), float(sim.world.rain_year[row])
        looks = sim.looks.person(species, row, key)
        svg = draw(looks, key=key, seed=sim.seed, body=spec["body"], marks=spec.get("marks", ()), sex=sex, age=age,
                   temp=temp, rain=rain,
                   culture=sim.tongues.family(language) if language >= 0 else species, size=150,
                   dress=sim.culture.wear_of(language) if language >= 0 else None, hue=sim.looks.hue_of(species, row, key),
                   lamp=bool(sim.mining) and age >= 0.2 and
                        rng.uniform(sim.seed, "faces.below", 0, [key])[0] < sim.mining.under[species, row])
        place = sim.tongues.place_name(species, row)
        name = sim.tongues.l_name[language] if language >= 0 else "?"
        out.append({"svg": svg, "row": row, "sex": sex, "years": round(age * spec["lifespan"]),
                    "place": place["name"] if place else "", "language": name, "temp": temp, "rain": rain,
                    "latitude": float(sim.world.lat[row]), "looks": looks, "child": age < 0.2})
    return out


def who(p: dict) -> str:
    if p["child"]:
        return "Girl" if p["sex"] == "f" else "Boy"
    return "Woman" if p["sex"] == "f" else "Man"


def sheet(sim, each: int = 12) -> str:
    out = ["<!doctype html><html lang='en'><meta charset='utf-8'><title>Test faces</title><style>",
           "body{font:13px system-ui,sans-serif;margin:20px;background:#f3efe6;color:#2c2419}",
           ".row{display:flex;flex-wrap:wrap;gap:10px}figure{margin:0;width:150px}figcaption{line-height:1.35}",
           "h2{margin:26px 0 4px}h3{margin:14px 0 6px}h3 small,h4 small{font-weight:normal;color:#6b5d48}",
           ".people{display:flex;gap:16px;align-items:flex-start}.people .row{flex:0 0 560px}figure.small{width:130px}",
           ".words{flex:1;max-width:640px}.words ul,.realm ul{margin:4px 0;padding-left:18px}.note{color:#6b5d48}",
           ".sw{display:inline-block;width:18px;height:18px;border:1px solid #0004;vertical-align:middle}",
           ".swl{margin:0 8px 0 3px;color:#6b5d48;font-size:11px}",
           ".arms{display:grid;grid-template-columns:repeat(auto-fill,minmax(560px,1fr));gap:14px}",
           ".realm,.sign{display:flex;gap:10px;align-items:flex-start}.pics{display:flex;gap:4px;align-items:flex-start}",
           ".realm h4,.sign h4{margin:2px 0}.blazon{font-style:italic;margin:2px 0}",
           ".signs{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:12px}</style>",
           f"<h1>Test faces, year {sim.year}</h1>",
           "<p>People drawn from where each species lives, by climate. Looks follow ancestry and, slowly, climate; they "
           "say nothing about character or ability.</p>"]
    t, r = sim.world.temp_year, sim.world.rain_year
    for s, spec in enumerate(sim.scenario.species):
        out.append(f"<h2>{html.escape(spec['name'])}</h2>")
        shown = False
        for number, (label, test) in enumerate(CLIMATES):
            rows = np.flatnonzero(test(t, r) & (sim.peoples.pop[s] > 0))
            if rows.size == 0 or sim.peoples.pop[s, rows].sum() < LEAST:
                continue
            shown = True
            out.append(f"<h3>{label}</h3><div class='row'>")
            for p in faces(sim, s, rows, each, number):
                out.append(f"<figure>{p['svg']}<figcaption>{who(p)}, {p['years']}"
                           f"<br>{html.escape(p['place'] or 'unnamed country')} · {html.escape(p['language'])}"
                           f"<br>{p['latitude']:.0f}° lat, {p['temp']:.0f} °C, {p['rain']:.0f} mm</figcaption></figure>")
            out.append("</div>")
        if not shown:
            out.append("<p>Too few to show.</p>")
    out += under_section(sim) + dress_section(sim) + emblem_section(sim)
    return "".join(out) + "</html>"


HOLDS = 12                                      # holds shown, the living and greatest first


def under_section(sim) -> list[str]:
    """The halls under the mountains: who lives in the greatest, and what has happened there."""
    m = sim.mining
    if m is None or not m.holds:
        return []
    pop = sim.peoples.pop
    below = lambda h: float(m.under[h["species"], h["row"]] * pop[h["species"], h["row"]])
    order = sorted(m.holds, key=lambda h: (h["ended"] is not None, -(below(h) if h["ended"] is None else h["most"]), h["id"]))
    s = m.summary()
    out = [f"<h2>Under the mountains</h2><p>{s['holds']} halls are lived in, of {s['ever']} ever dug. Those shown "
           "with a lamp live below ground.</p>"]
    for h in order[:HOLDS]:
        species, row = h["species"], h["row"]
        when = f"{h['founded']}–{h['ended']}" if h["ended"] is not None else f"since {h['founded']}"
        now = f", {int(round(below(h), -1)):,} below ground now" if h["ended"] is None else f", at most {h['most']:,}"
        out.append(f"<h3>{html.escape(h['name'])} <small>({html.escape(sim.scenario.species[species]['name'])}, "
                   f"{when}{now})</small></h3>")
        if h["ended"] is None and pop[species, row] > 0:
            out.append("<div class='row'>")
            for p in faces(sim, species, np.array([row]), 6, 100 + h["id"]):
                out.append(f"<figure>{p['svg']}<figcaption>{who(p)}, {p['years']} · {html.escape(p['language'])}"
                           "</figcaption></figure>")
            out.append("</div>")
        told = [e for e in m.log if e["hold"] == h["id"]]
        out.append("<ul>" + "".join(f"<li><b>{e['year']}</b> {html.escape(e['text'])}</li>"
                                    for e in told[:2] + told[2:][-4:]) + "</ul>")
    return out


def _home(sim, lid: int):
    """(species, row) where most speakers of a language live, or None."""
    lang = sim.tongues.language_of()
    best, where = 0.0, None
    for s in range(sim.comm.shape[0]):
        have = sim.comm[s] >= 0
        rows = np.flatnonzero(have)[lang[sim.comm[s, have]] == lid]
        if rows.size:
            pop = sim.peoples.pop[s, rows]
            i = int(np.argmax(pop))
            if pop[i] > best:
                best, where = float(pop[i]), (s, int(rows[i]))
    return where


def _ruled(sim) -> dict:
    """{language: a living realm its speakers rule (the largest)}."""
    if not sim.kingdoms:
        return {}
    lang = sim.tongues.language_of()
    out = {}
    for realm in sim.realms.realm_list:
        if realm["ended"] is None and realm["id"] in sim.culture.arms:
            lid = sim.culture._ruling(realm, sim.comm, lang)
            if lid >= 0 and lid not in out:
                out[lid] = realm
    return out


def _swatches(wear: dict) -> str:
    cells = [(wear["colour"], "everyday"), (wear["second"], ""), (wear["accent"], "trim"), (wear["fine_colour"], "fine"),
             (wear["fine_second"], ""), (wear["metal"], "ornament"), (wear["fine_metal"], "fine")]
    from .sim import culture_tables as C
    out = []
    for name, label in cells:
        hexa = C.DYES[name][0] if name in C.DYES else C.METALS[name][0]
        out.append(f"<span class='sw' title='{html.escape(name)}' style='background:{hexa}'></span>"
                   f"<span class='swl'>{html.escape(label)}</span>")
    return "".join(out)


def dress_section(sim) -> list[str]:
    """The dress of the largest living peoples: everyday and fine, women and men, in words and pictures, with how
    it came to be."""
    c = sim.culture
    living = [x["id"] for x in sim.tongues.languages()]
    living.sort(key=lambda l: (-sim.tongues.l_speakers[l], l))
    first, seen = [], set()                     # the largest of each species and climate first, then the rest
    for lid in living:
        kind = (sim.tongues.l_species[lid], c.land[lid])
        if kind not in seen:
            seen.add(kind)
            first.append(lid)
    living = first + [lid for lid in living if lid not in first]
    ruled = _ruled(sim)
    out = ["<h2>Dress by people</h2><p>The dress of the largest peoples (the speakers of one language), as their "
           "history made it: inherited when they parted from their parent people, borrowed along trade, rule and "
           "borders, and changed with their land, means and fashion. Everyday dress, then the finer dress of notables. "
           "Dress says nothing about character or ability.</p>"]
    for lid in living[:PEOPLES]:
        home = _home(sim, lid)
        d = c.describe(lid)
        if home is None or d is None:
            continue
        s, row = home
        spec = sim.scenario.species[s]
        temp, rain = float(sim.world.temp_year[row]), float(sim.world.rain_year[row])
        wear = c.wear_of(lid)
        realm = ruled.get(lid)
        arms = c.arms_of(realm["id"]) if realm else None
        sign = c.sign_of(realm["faith"]) if realm and realm.get("faith") is not None and realm["faith"] >= 0 else None
        out.append(f"<h3>The {html.escape(d['name'])} <small>({html.escape(spec['name'])}, {html.escape(d['land'])} "
                   f"land)</small></h3><div class='people'><div class='row'>")
        for n, (sex, fine) in enumerate((("f", False), ("m", False), ("f", True), ("m", True))):
            key = 7_000_003 * (lid + 1) + n
            looks = sim.looks.person(s, row, key)
            svg = draw(looks, key=key, seed=sim.seed, body=spec["body"], sex=sex,
                       marks=spec.get("marks", ()), age=0.42 + 0.1 * (n % 2), temp=temp,
                       rain=rain, culture=sim.tongues.family(lid), size=130, dress=wear, notable=fine,
                       arms=arms if fine else None, sign=sign if fine else None, hue=sim.looks.hue_of(s, row, key))
            label = ("Notable " if fine else "") + ("woman" if sex == "f" else "man")
            out.append(f"<figure class='small'>{svg}<figcaption>{label}</figcaption></figure>")
        out.append("</div><div class='words'>")
        out.append(f"<p>{html.escape(d['ordinary'])}</p><p>{html.escape(d['notable'])}</p><p>{_swatches(wear)}</p>")
        if realm:
            out.append(f"<p class='note'>Notables shown with the arms of {html.escape(realm['name'])}, which the "
                       f"{html.escape(d['name'])} rule" + (", and the sign of its faith" if sign else "") + ".</p>")
        out.append("<ul>" + "".join(f"<li><b>{h['year']}</b> {html.escape(h['text'])}</li>" for h in d["history"][-8:])
                   + "</ul></div></div>")
    return out


def emblem_section(sim) -> list[str]:
    """The arms of realms (living first, then the fallen) and the signs of faiths, each with why it looks so."""
    c = sim.culture
    if not sim.kingdoms or not c.arms:
        return []
    R = sim.realms
    order = sorted(c.arms, key=lambda r: (R.realm_list[r]["ended"] is not None, -len(c.arms[r]), r))
    out = ["<h2>Arms of realms</h2><p>Each realm took its arms when it was founded, from what the history records: "
           "the meaning of its name, its founder's name, the land at its seat, its people's finest cloth, the faith of a "
           "zealous founder, the realm it broke from. They changed only when the annals record a usurper's new house (which keeps the emblem and changes its colour), a "
           "change of faith, a conquest or an empire.</p><div class='arms'>"]
    for r in order[:REALMS]:
        realm = R.realm_list[r]
        story = c.arms_story(r)
        when = f"{realm['founded']}–{realm['ended']}" if realm["ended"] is not None else f"since {realm['founded']}"
        out.append(f"<div class='realm'><div class='pics'>{emblems.banner(c.arms_of(r), 150)}"
                   f"{emblems.shield(c.arms_of(r), 84)}</div><div><h4>{html.escape(realm['name'])} "
                   f"<small>“{html.escape(realm.get('meaning') or '')}”, {when}</small></h4>"
                   f"<p class='blazon'>{html.escape(story[-1]['blazon'])}</p><ul>"
                   + "".join(f"<li><b>{s['year']}</b> {html.escape(s['text'])}</li>" if s else "<li>…</li>"
                             for s in story[:1] + ([None] if len(story) > 6 else []) + story[1:][-5:])
                   + "</ul></div></div>")
    out.append("</div><h2>Signs of faiths</h2><div class='signs'>")
    faiths = R.belief.faith
    for f in sorted(c.signs, key=lambda f: (faiths[f].get("ended") is not None, f))[:24]:
        story = c.sign_story(f)
        out.append(f"<div class='sign'>{emblems.sign(c.sign_of(f), 70)}<div><h4>{html.escape(faiths[f]['name'])}</h4>"
                   f"<p>{html.escape(story[0]['text']) if story else ''}</p></div></div>")
    out.append("</div>")
    return out
