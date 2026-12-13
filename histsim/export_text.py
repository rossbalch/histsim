"""The text files of a region's export (see export_region.py): README.md, gazetteer.md, realms.md, peoples.md and
timeline.md, each written from a Region's facts."""

from __future__ import annotations

import math

import numpy as np

from .export_region import (FOOT_KM_DAY, GOODS_KM, SAIL_KM_DAY, SEA_STAGES, TIMELINE_PER_AGE, TOWNS_IN_FULL, RUINS_IN_FULL, Region, compass, count,
                            join, latlon, unrest_word, upper, years)


def _where(t) -> str:
    return f"{t['where']} ({latlon(t['lat'], t['lon'])}; map {t['east_km']:+d} km east, {t['north_km']:+d} km north)"


def _named(t) -> str:
    bits = []
    if t.get("meaning"):
        bits.append(f"“{t['meaning']}”")
    if t.get("language"):
        bits.append(f"in {t['language']}")
    return " ".join(bits)


def _title(region: Region) -> str:
    return region.title()


def _when(region: Region) -> str:
    text = f"year {region.year}"
    if region.asked != region.year and region.asked < region.now:
        text += f" (the latest record before year {region.asked})"
    return text


# ── README ──
def readme(region: Region) -> str:
    r, land = region, region.land
    world = r.bundle.manifest.get("name", r.bundle.folder.name)
    out = [f"# {_title(r)}", "",
           f"A circle of {count(r.radius)} km round {latlon(r.lat, r.lon)} on the world *{world}*, as it stood in "
           f"{_when(r)} of a history of {r.now} years (history seed {r.sim.seed}). Everything here comes from that "
           f"history; only the names in `names.md` are newly coined, and the rumours in `rumours.md` are muddled "
           f"on purpose (the key at their end says how).", ""]
    if not r.present:
        out += [f"Present knowledge only: the words of the languages are as spoken in year {r.now}, not {r.year}.", ""]
    cell = float(np.median(r.world.area_km2[r.rows]))
    if math.pi * r.radius ** 2 < 2 * cell:
        out += [f"The circle is small beside the history's cells (about {count(cell)} km² each): the land and the "
                f"people below are those of the {len(r.rows) if len(r.rows) != 1 else 'one'} cell{'s' if len(r.rows) != 1 else ''} whose centre"
                f"{'s' if len(r.rows) != 1 else ''} fall{'' if len(r.rows) != 1 else 's'} inside it.", ""]
    out += ["## The land", ""]
    sea = f", the rest ({int(round(land['sea_share'] * 100))} in 100) sea" if land["sea_share"] >= 0.05 else ""
    kinds = join([f"{c['kind']} ({int(round(c['share'] * 100))} in 100)" for c in land["climates"][:3]])
    out.append(f"About {count(land['land_km2'])} km² of land{sea}: {kinds}. Through the year it is about "
               f"{land['temp_year']:.0f} °C on average, {land['temp_cold']:.0f} °C in the coldest month and "
               f"{land['temp_warm']:.0f} °C in the warmest, with {count(land['rain_year'])} mm of rain. The land "
               f"lies at {count(land['elevation_mean'])} m on average" +
               (f" and rises to {count(land['highest_m'])} m." if land["highest_m"] > land["elevation_mean"] + 50
                else "."))
    if r.rivers:
        big = r.rivers[0]
        along = f", past {join(big['towns'][:3])}" if big.get("towns") else ""
        out.append(f"{len(r.rivers)} river{'s' if len(r.rivers) != 1 else ''} worth naming; the greatest carries "
                   f"about {count(big['flow'])} m³ a second{along}.")
    marks = [m for m in r.landmarks if m["kind"] in ("volcano", "magic", "island")][:2]
    if marks:
        out.append(" ".join(m["text"] for m in marks))
    out += ["", "## Who lives there", ""]
    if r.people < 1:
        out.append("Nobody lives here.")
    else:
        sp = join([f"{s['name']} ({int(round(s['share'] * 100))} in 100)" for s in r.speech["species"]])
        towns = f"{len(r.towns)} town{'s' if len(r.towns) != 1 else ''}" if r.towns else "no town"
        ruins = f" and {len(r.ruins)} ruin{'s' if len(r.ruins) != 1 else ''}" if r.ruins else ""
        out.append(f"About {count(r.people)} people: {sp}; {towns}{ruins}.")
        if sum(t["people"] for t in r.towns) > 0.6 * r.people:
            out.append("(A town's people are drawn from the country round it, beyond the circle too; so its size "
                       "may be large beside the people counted here.)")
        if r.chief:
            c = r.chief
            out.append(f"The chief town is {r.town_name(c['id'])} ({_named(c)}), with about {count(c['people'])} people, "
                       f"{c['setting']}" + ("" if c is r.anchor else f", {c['where']}") + ".")
        langs = r.speech["languages"][:3]
        if langs:
            out.append("They speak " + join([f"{x['name']} ({count(x['speakers_here'])})" for x in langs]) + ".")
        if r.faiths:
            out.append("Faiths: " + join([f"the {f['name']} faith, worshipping the {f['worships']} "
                                          f"({len(f['towns_here'])} town{'s' if len(f['towns_here']) != 1 else ''})"
                                          for f in r.faiths[:3]]) + ".")
    out += ["", "## Who rules", ""]
    if not r.kingdoms:
        out.append("This history has no kingdoms.")
    elif not r.realms:
        out.append("No realm holds any of this land; its towns, if any, govern themselves.")
    else:
        for x in r.realms[:8]:
            ruler = x["ruler"]
            who = f"{ruler['name']}, aged {ruler['age']}" if ruler else "no ruler at present"
            seat = f"from {x['capital_name']}" + ("" if x["capital_inside"] else " (outside the region)")
            out.append(f"- {upper(x['title'])} ({int(round(x['share_here'] * 100))} in 100 of the people here), "
                       f"ruled {seat} by {who}; {unrest_word(x['unrest'] or 0)}.")
        if len(r.realms) > 8:
            out.append(f"- And {len(r.realms) - 8} more realms with a little land here: "
                       f"{join([x['title'] for x in r.realms[8:]])}.")
        free = [t for t in r.towns if t["realm"] is None]
        if free:
            out.append(f"- Free: {join([r.town_name(t['id']) for t in free[:6]] + ([f'{len(free) - 6} more'] if len(free) > 6 else []))}.")
    out += ["", "## What is tense now", ""]
    picked = []
    for t in r.tensions:
        if t["text"] not in [p["text"] for p in picked]:
            picked.append(t)
        if len(picked) >= 6:
            break
    out += [f"- {t['text']}" for t in picked] or ["- Nothing is recorded as stirring: a quiet corner of the world."]
    if r.hooks:
        out += ["", "## Hooks for a session", "",
                "Each is read off the history (sources in region.json); what the players make of it is yours."]
        out += [""] + [f"- {h['text']}" for h in r.hooks]
    out += ["", "## Files", "",
            "| File | Holds |", "|---|---|",
            "| `gazetteer.md` | Towns, ruins and why they fell, rivers, notable land, with positions |",
            "| `realms.md` | The realms holding land here: rulers, faith, strength, wars |",
            "| `peoples.md` | Species, languages (word lists, how names are built) and faiths |",
            "| `timeline.md` | What happened here, oldest first, by age |",
            "| `names.md` | Fresh names coined from the local languages |",
            "| `rumours.md` | What locals say, and a key to the truth |",
            "| `map.svg` | The region: coast, rivers, relief, borders, roads, towns, ruins |",
            "| `region.json` | The same facts as data |", ""]
    return "\n".join(out)


# ── gazetteer ──
def gazetteer(region: Region) -> str:
    r = region
    out = [f"# Gazetteer: {_title(r)}", "",
           f"As of {_when(r)}. Positions are latitude and longitude, and kilometres east and north of the centre "
           f"of the circle (the grid of `map.svg`). Sizes count the people of the town itself. Trade routes are "
           f"the history's own, with their length along the way they run; days of travel assume {count(FOOT_KM_DAY)} "
           f"km a day on foot or by cart and {count(SAIL_KM_DAY)} km a day by ship (an assumption of this export, "
           f"not of the history: weather, war and the season will change them).", ""]
    names = {t["id"]: r.town_name(t["id"]) for t in r.towns}
    roads: dict[int, list] = {}
    for x in r.routes:
        for a, b in ((x["a"], x["b"]), (x["b"], x["a"])):
            if a in names:
                roads.setdefault(a, []).append((b, x["sea"], x["flow"], x.get("km", 0), x.get("days", 1)))
    out += [f"## Towns ({len(r.towns)})", ""]
    if not r.towns:
        out += ["No town stands here.", ""]
    for t in r.towns[:TOWNS_IN_FULL]:
        out += _town(r, t, roads.get(t["id"], []))
    rest = r.towns[TOWNS_IN_FULL:]
    if rest:
        out += ["### Smaller towns", "", "| Town | Meaning | People | Realm | Where |", "|---|---|---|---|---|"]
        for t in rest:
            realm = r.realm_name(t["realm"], the=False) if t["realm"] is not None else "free"
            out.append(f"| {r.town_name(t['id'])} | {t.get('meaning') or ''} | {count(t['people'])} | {realm} | {t['where']} |")
        out.append("")
    out += [f"## Ruins ({len(r.ruins)})", ""]
    if not r.ruins:
        out += ["No ruin is recorded here.", ""]
    for t in r.ruins[:RUINS_IN_FULL]:
        out.append(f"### {r.town_name(t['id'])}")
        out.append("")
        head = [x for x in (_named(t),) if x]
        if t.get("peak"):
            head.append(f"at its greatest about {count(t['peak'])} people ({t['peak_year']})")
        head.append(f"founded {t['founded']}")
        if t.get("abandoned") is not None:
            head.append(f"abandoned {t['abandoned']}")
        if t.get("drowned") is not None:
            head.append(f"sank beneath the sea {t['drowned']}" + (f", rose again {t['rose']}" if t.get("rose") else ""))
        out.append("*" + " · ".join(head) + "*")
        out.append("")
        out.append(f"- Where: {_where(t)}; {t['setting']}.")
        out += _twins(r, t)
        if t.get("why"):
            out.append(f"- Why it fell: {t['why']}")
        near = [x for x in r.towns if r._row_km(x["row"], t["row"]) < 60]
        if near:
            nm = r.town_name(near[0]["id"])
            out.append(f"- Living town near by: {nm} ({r.relative(t['row'], near[0]['row'], nm).replace(' of ' + nm, '').replace('at ' + nm, 'beside it').replace('near ' + nm, 'close by')}).")
        out.append("")
    if len(r.ruins) > RUINS_IN_FULL:
        out += ["Other ruins: " + join([f"{r.town_name(t['id'])} (abandoned {t['abandoned']})" for t in r.ruins[RUINS_IN_FULL:]])
                + ".", ""]
    out += ["## Rivers", ""]
    if not r.rivers:
        out += ["No large river runs here.", ""]
    else:
        out += ["Rivers have no names of their own in the history: each is known by the towns on it. Words for "
                "*river* in the local tongues: " + join([f"{x['name']} *{x['words'].get('river', '?')}*"
                                                         for x in r.speech["languages"][:3]]) + ".", ""]
    for x in r.rivers:
        end, at = x["end"], x["end_row"]
        rise, fall = r.where(x["source_row"]), r.where(at)
        same = rise == fall                      # (a short stretch: both ends by the same town)
        course = [("flows in " if x["enters"] else "rises ") + rise]
        there = "close by" if same else fall
        if end == "joins":
            into = x.get('joins_name', 'a larger river')
            course.append(f"joins {into}" + ("" if there.removeprefix("about ") in into else f" {there}"))
        elif end == "sea":
            course.append(f"reaches the sea {there}")
        elif end == "lake":
            course.append(f"runs into a lake {there}")
        elif end == "leaves":
            course = [f"{'crosses a corner of the region' if x['enters'] else 'rises and soon leaves the region'} "
                      f"{rise}"] if same else course + [f"flows on out of the region {fall}"]
        else:
            course.append(f"sinks into the ground {there}")
        along = f" Towns on it, upstream first: {join(x['towns'])}." if x.get("towns") else ""
        ruins = f" Ruins on its banks: {join(x['ruins'])}." if x.get("ruins") else ""
        out += [f"- **{upper(x['name'])}**: about {count(x['flow'])} m³ of water a second at its lowest point here; "
                f"{count(x['km_inside'])} km of it lies in the region. It {join(course)}.{along}{ruins}"]
    out += ["", "## Notable land", ""]
    out += [f"- {m['text']}" for m in r.landmarks] or ["- Nothing stands out."]
    out.append("")
    return "\n".join(out)


def _twins(r: Region, t) -> list[str]:
    """A line warning of other places here with the same name (the history may give one name to several)."""
    same = [x for x in r.towns + r.ruins if x["name"] == t["name"] and x["id"] != t["id"]]
    if not same:
        return []
    told = [f"{'the ruin' if 'people' not in x else 'the town'} {r.town_name(x['id'])} ({x['where']})" for x in same]
    return [f"- Name: the history calls it {t['name']}, like {join(told)}; this export calls it "
            f"{r.town_name(t['id'])} throughout to tell them apart."]


def _town(r: Region, t, roads) -> list[str]:
    head = [x for x in (_named(t),) if x]
    head.append(f"about {count(t['people'])} people")
    head.append(r.species[t["species"]] if 0 <= t["species"] < len(r.species) else "people")
    if t["realm"] is not None:
        realm = next((x for x in r.realms if x["id"] == t["realm"]), None)
        cap = realm and realm["capital"] == t["id"]
        head.append(("capital of " if cap else "") + r.realm_name(t["realm"]))
    elif r.kingdoms:
        head.append("free")
    if t["faith"] is not None:
        head.append(f"keeps {r.faith_name(t['faith'])}")
    lines = [f"### {r.town_name(t['id'])}", "", "*" + " · ".join(head) + "*", "", f"- Where: {_where(t)}.",
             *_twins(r, t), f"- Setting: {t['setting']}."]
    by = r.founders(t["id"])
    founded = f"- Founded in {t['founded']}" + (f" by {by}" if by else "")
    if t.get("resettled") is not None:
        founded += f"; abandoned, and lived in again from {t['resettled']}"
    lines.append(founded + ".")
    if roads:
        best: dict = {}
        for b, sea, flow, km, days in roads:
            key = (r.town_name(b), sea)
            if key not in best or km < best[key][0]:
                best[key] = (km, days)
        leg = lambda name, km, days, sea: f"{name} ({count(km)} km, {days} day{'s' if days != 1 else ''})"
        land = [leg(n, *best[(n, s)], s) for n, s in sorted(best, key=lambda k: (best[k][0], k[0])) if not s]
        sea = [leg(n, *best[(n, s)], s) for n, s in sorted(best, key=lambda k: (best[k][0], k[0])) if s]
        bits = []
        if land:
            bits.append("by road to " + join(land))
        if sea:
            bits.append("by sea to " + join(sea))
        lines.append(f"- Trade routes: {'; '.join(bits)}.")
    if t.get("goods"):
        lines.append(f"- Within {count(GOODS_KM)} km: " + join([f"{g['grade']} {g['name']}" for g in t["goods"]])
                     + " (deposits; the history's trade weighs them in what passes between towns).")
    past = []
    log = r.R.annals.log if r.kingdoms else []
    for x in r.happened:
        if not x["source"].startswith("annal") or x["kind"] in ("founded", "realm_fell", "peace"):
            continue
        if x.get("sources"):                     # one disaster told for many towns: this town's own part
            mine = [log[i] for i in x["sources"] if log[i]["settlements"][:1] == [t["id"]]]
            if mine:
                past.append({**x, "year": mine[0]["year"], "text": r.sentence(mine[0])})
        elif log[x["id"]]["settlements"][:1] == [t["id"]]:
            past.append(x)
    past.sort(key=lambda x: (-x["weight"], -x["year"]))
    keep = sorted(past[:4], key=lambda x: x["year"])
    if keep:
        lines.append("- Past: " + " ".join(f"({x['year']}) {x['text']}" for x in keep))
    lines.append("")
    return lines


# ── realms ──
def realms(region: Region) -> str:
    r = region
    out = [f"# Realms: {_title(r)}", "", f"As of {_when(r)}: the realms that hold land or towns in the region, the "
           f"greatest here first. Unrest is the realm's strain, from calm through uneasy and troubled to close to "
           f"breaking.", ""]
    if not r.kingdoms:
        return "\n".join(out + ["This history has no kingdoms.", ""])
    if not r.realms:
        out += ["No realm holds land here.", ""]
    for x in r.realms:
        out += _realm(r, x)
    fallen = _fallen(r)
    if fallen:
        out += ["## Realms that once ruled here", ""]
        for f in fallen:
            out.append(f"- {upper(r.realm_name(f['id']))} ({f['founded']}–{f['ended']}), ruled from "
                       f"{r.town_name(f['first_capital'])}: {f['text']}")
        out.append("")
    return "\n".join(out)


def _realm(r: Region, x) -> list[str]:
    meaning = f" (“{x['meaning']}”)" if x.get("meaning") else ""
    out = [f"## {upper(x['title'])}{meaning}", ""]
    seat = x["capital_name"] + (" (in the region)" if x["capital_inside"] else
                                f" (outside the region, {r.where(int(r.places.row[x['capital']]))})")
    out.append(f"- **Seat**: {seat}. Founded in {x['founded']}"
               + (f", breaking from {r.realm_name(x['parent'])}" if x.get("parent") is not None else "") + ".")
    if x.get("arms"):
        story = x["arms"]["story"]
        out.append(f"- **Arms**: {x['arms']['blazon']} " + " ".join(f"{s['text']} ({s['year']})" for s in story[:1] + story[1:][-2:]))
    ruler = x["ruler"]
    if ruler:
        traits = join(ruler["traits"]) or "unremarkable"
        how = {"child": "as a child", "usurper": "by seizing the throne", "chosen": "chosen by the great",
               "heir": "as heir", "founder": "as founder", "rebel": "as leader of a breakaway"}.get(ruler["how"], "")
        meaning = f" (“{ruler['meaning']}”)" if ruler.get("meaning") else ""
        house = f"first of the house of {ruler['house']}" if ruler["house"] == ruler["name"].split()[0] else             f"of the house of {ruler['house']}"
        out.append(f"- **Ruler**: {ruler['name']}{meaning}, aged {ruler['age']}, {house}; "
                   f"on the throne since {ruler['since']}{', ' + how if how else ''}. {upper(traits)}.")
    else:
        out.append("- **Ruler**: none at present.")
    sp = r.species[x["species"]] if 0 <= x["species"] < len(r.species) else "people"
    faith = r.faith_name(x["faith"]) if x["faith"] is not None and x["faith"] >= 0 else "no faith of its own"
    then = x.get("founding_language")
    then = f" (its founders spoke {then})" if then and then != x.get("language") else ""
    out.append(f"- **People**: ruled by {sp}; its seat speaks {x.get('language') or 'an unknown tongue'}{then}; "
               f"keeps {faith}.")
    share = f" ({x['share'] * 100:.1f} in 100 of all the world's people)" if x.get("share") else ""
    here = [r.town_name(i) for i in x["towns_here"]]
    out.append(f"- **Strength**: {x['towns']} town{'s' if x['towns'] != 1 else ''} and about {count(x['people'] or 0)} "
               f"people in all{share}. Here: about {count(x['people_here'])} people"
               + (f", in {join(here[:8] + ([f'{len(here) - 8} more'] if len(here) > 8 else []))}" if here else "")
               + ".")
    strains = r._strains(x["id"]) if (x["unrest"] or 0) >= 0.2 else ""
    out.append(f"- **Mood**: {unrest_word(x['unrest'] or 0)}" + (f" ({strains})" if strains else "") + ".")
    going = [w for w in x["wars"] if w["ended"] is None]
    past = [w for w in x["wars"] if w["ended"] is not None]
    if going:
        out.append("- **At war**: " + "; ".join(
            f"with {w['with_name']} since {w['began']} ({'attacking' if w['attacker'] else 'defending'})" for w in going)
            + ".")
    if past:
        foes: dict[int, list] = {}
        for w in past:
            foes.setdefault(w["with"], []).append(w)
        bits = []
        for other, ws in sorted(foes.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            last = max(ws, key=lambda w: w["began"])
            bits.append(f"{r.realm_name(other)} ({len(ws)} war{'s' if len(ws) != 1 else ''}, the last {last['began']}–"
                        f"{last['ended']})")
        out.append("- **Old quarrels**: " + join(bits[:5]) + ".")
    claims = _claims(r, x["id"])
    if claims:
        out.append("- **Claims**: " + claims)
    rulers = x["rulers"]
    if len(rulers) > 1:
        lines = []
        for rid in rulers[:-1][-5:]:
            q = r.R.ruler_list[rid]
            end = q.get("died") if q.get("died") is not None else q.get("reign_end")
            why = {"old age": "died old", "natural": "died", "battle": "fell in battle", "plague": "died of plague",
                   "overthrown": "overthrown", "realm fell": "the realm fell"}.get(q.get("end"), q.get("end") or "")
            lines.append(f"{r.ruler_name(rid)} ({q['crowned']}–{end if end is not None else '?'}{', ' + why if why else ''})")
        out.append(f"- **Rulers before** ({x['ruler_count'] - 1} in all; the last few): " + "; ".join(lines) + ".")
    out.append("")
    return out


def _claims(r: Region, rid) -> str:
    """Towns this realm lost by war that another realm still holds in the year."""
    lost = {}
    for a in r.R.annals.about("realms", rid):
        if a["year"] > r.year:
            break
        if a["kind"] == "taken" and len(a["realms"]) > 1 and a["realms"][1] == rid and a["settlements"]:
            lost[a["settlements"][0]] = (a["realms"][0], a["year"])
    bits = []
    for i, (by, year) in sorted(lost.items(), key=lambda kv: kv[1][1]):
        if r.owner_of.get(i) == by:
            bits.append(f"{r.town_name(i)}, lost to {r.realm_name(by)} in {year}")
    return (join(bits[-4:]) + ".") if bits else ""


def _fallen(r: Region) -> list[dict]:
    seen = {}
    living = {x["id"] for x in r.realms}
    for a in r.annals:
        if a["year"] > r.year:
            break
        if a["kind"] in ("realm_founded", "joined", "subdued", "taken") and a["realms"] and \
                any(i in r.region_towns_ever for i in a["settlements"]):
            rid = a["realms"][0]
            realm = r.R.realm_list[rid]
            if rid in living or realm.get("ended") is None or realm["ended"] > r.year:
                continue
            seen.setdefault(rid, realm)
    out = []
    for rid, realm in sorted(seen.items(), key=lambda kv: (kv[1]["founded"], kv[0])):
        end = next((a for a in r.R.annals.about("realms", rid) if a["kind"] == "realm_fell"), None)
        text = r.sentence(end) if end else f"it ended in {realm['ended']}."
        out.append({"id": rid, "founded": realm["founded"], "ended": realm["ended"],
                    "first_capital": realm.get("first_capital", realm["capital"]), "text": text})
    return out


# ── peoples ──
def peoples(region: Region) -> str:
    r = region
    out = [f"# Peoples: {_title(r)}", "", f"As of {_when(r)}.", "", "## Species", ""]
    for s in r.speech["species"]:
        out.append(f"### {s['name']}")
        out.append("")
        out.append(f"About {count(s['people'])} here ({int(round(s['share'] * 100))} in 100 of the people), in "
                   f"{s['towns']} of the towns; {int(round(s['farming'] * 100))} in 100 of them farm or herd.")
        if s.get("below"):
            out.append(f"About {count(s['below'])} of them live below ground, in halls dug into the mountains.")
        lines = []
        if s.get("lifespan"):
            lines.append(f"They live to about {count(s['lifespan'])} years.")
        t, e = s.get("temperature_c"), s.get("elevation_m")
        if t and len(t) == 4:
            where = f"They are happiest where the year averages {t[1]} to {t[2]} °C"
            if e and len(e) == 4:
                where += f", at {count(e[1])} to {count(e[2])} m" if e[1] > 0 else f", below {count(e[2])} m"
            lines.append(where + ".")
        if s.get("warlike") not in (None, 1.0):
            lines.append("They are " + ("quick to fight." if s["warlike"] > 1 else "slow to fight."))
        m = s.get("magic_affinity")
        if m is not None and (m >= 0.7 or m <= 0.3):
            lines.append("Magic comes easily to them." if m >= 0.7 else "Magic comes hard to them.")
        if s.get("sea_stage") is not None:
            lines.append(f"The best craft they build here are {SEA_STAGES[s['sea_stage']]}.")
        if lines:
            out.append(" ".join(lines))
        out.append("")
    out += ["## Languages", ""]
    if not r.present:
        out += [f"Words are given as spoken in year {r.now} (the present of the history), the only words kept; a "
                f"language that has died since is given as last spoken.", ""]
    shown = []
    for x in r.speech["languages"]:
        out += _language(r, x, shown)
        shown.append(x)
    out += ["## Faiths", ""]
    if not r.kingdoms:
        out += ["This history has no faiths.", ""]
    elif not r.faiths:
        out += ["No town here keeps a faith.", ""]
    for f in r.faiths:
        where = f"at {f['origin']}" + (f", {f['origin_where']}" if f.get("origin_where") and
                                       not f["origin_where"].startswith("at ") else "" if f["origin_inside"]
                                       else " (outside the region)")
        prophet = f"the prophet {f['prophet']}" + (f" (“{f['prophet_meaning']}”)" if f.get("prophet_meaning") else "")
        zeal = "fiery" if (f.get("zeal") or 1) >= 1.2 else "mild" if (f.get("zeal") or 1) <= 0.8 else "steady"
        parent = f", breaking away from {f['parent_name']}" if f.get("parent_name") else ""
        kept = join(f["towns_here"][:8] + ([f"{len(f['towns_here']) - 8} more"] if len(f["towns_here"]) > 8 else []))
        realms = f" It is the faith of {join(f['realms'])}." if f["realms"] else ""
        out += [f"### The {f['name']} faith", "",
                f"Worships the {f['worships']}. Founded in {f['founded']} {where} by {prophet}{parent}; a {zeal} "
                f"faith. Kept here in {kept}.{realms}", ""]
    return "\n".join(out)


def _language(r: Region, x, shown) -> list[str]:
    sp = r.species[x["species"]] if x.get("species") is not None and 0 <= x["species"] < len(r.species) else "?"
    family = "" if x["family"] == x["id"] else f", of the {x['family_name']} family"
    born = f"; its own tongue since {x['born']}, out of {x['parent_name']}" if x.get("parent_name") else ""
    dead = f" It has since died out (year {x['died']})." if x.get("died") is not None else ""
    out = [f"### {x['name']}", "",
           f"Spoken by {sp}{family}{born}: about {count(x['speakers_here'])} speakers here."
           + (f" Towns: {join(x['towns'][:10])}." if x["towns"] else "") + dead, ""]
    words = x["words"]
    kin = None
    for y in shown:
        if y["family"] == x["family"] and y["words"]:
            same = sum(1 for m in words if words[m] == y["words"].get(m))
            if words and same >= 0.5 * len(words):
                kin = y
                break
    if kin is not None:
        differ = [(m, w) for m, w in words.items() if kin["words"].get(m) != w]
        understood = x.get("understands", {}).get(kin["id"])
        hear = f" Speakers of the two understand {understood}." if understood else ""
        out.append(f"Close kin of {kin['name']}: {len(words) - len(differ)} of the {len(words)} words below are the "
                   f"same.{hear} It differs in: " + ", ".join(f"{m} *{w}*" for m, w in differ) + ".")
        out.append("")
    elif words:
        out += ["| Meaning | Word | Meaning | Word | Meaning | Word |", "|---|---|---|---|---|---|"]
        items = list(words.items())
        third = math.ceil(len(items) / 3)
        for k in range(third):
            cells = []
            for col in range(3):
                j = k + col * third
                cells += [items[j][0], f"*{items[j][1]}*"] if j < len(items) else ["", ""]
            out.append("| " + " | ".join(cells) + " |")
        out.append("")
    if x.get("dress"):
        d = x["dress"]
        out += ["**Dress.** " + d["ordinary"] + " " + d["notable"]
                + (" " + " ".join(f"{h['text']} ({h['year']})" for h in d["history"][-2:]) if d["history"] else ""), ""]
    if x.get("grammar"):
        out += ["**Grammar.** " + " ".join(x["grammar"]), "",
                "**Sayings.** " + "; ".join(f"“{s['english']}”: *{s['said']}*" for s in x["sayings"]), ""]
    if x["names"]:
        out.append("**How place names are built.** A place is named for its land (river, ford, hill, shore, forest "
                   "…), often with a word before or after it (a colour, a size, an animal); then the name wears down "
                   "as the language changes, so old names no longer match today's words exactly. Names here:")
        out.append("")
        for n in x["names"][:6]:
            parts = ", ".join(f"*{w}* “{m}”" for m, w in n["parts"].items())
            given = f", named in {n['named_in']}, a forebear of {x['name']}" if n.get("forebear") else ""
            out.append(f"- {n['name']}: “{n['meaning']}”{given}" + (f" (today: {parts})" if parts else ""))
        out.append("")
    return out


# ── timeline ──
KIND_WORDS = {"founded": ("town founded", "towns founded"), "joined": ("town joining a realm", "towns joining realms"),
              "battle": ("battle", "battles"), "crowned": ("ruler crowned", "rulers crowned"),
              "ruler_died": ("death of a ruler", "deaths of rulers"), "peace": ("peace", "peaces"),
              "war": ("war begun", "wars begun"), "struck": ("town struck by hard years", "towns struck by hard years"),
              "taken": ("town taken", "towns taken"), "subdued": ("town subdued", "towns subdued"),
              "succession_crisis": ("quarrel over a throne", "quarrels over a throne"),
              "converted": ("realm changing faith", "realms changing faith"), "eruption": ("eruption", "eruptions"),
              "drought": ("drought", "droughts"), "language": ("language born", "languages born"),
              "seafaring": ("first at sea", "firsts at sea"), "landfall": ("landfall", "landfalls"),
              "sacked": ("town sacked", "towns sacked"), "razed": ("town razed", "towns razed"),
              "capital_moved": ("capital moved", "capitals moved"), "rising": ("rising", "risings"),
              "faith_founded": ("faith founded", "faiths founded"), "plague": ("plague", "plagues"),
              "resettled": ("ruin resettled", "ruins resettled"), "earthquake": ("earthquake", "earthquakes"),
              "tsunami": ("great wave", "great waves"), "flood": ("flood", "floods"),
              "sundering": ("sundering of the land", "sunderings of the land"),
              "sundered": ("land sunk or risen", "lands sunk or risen"), "abandoned": ("town abandoned", "towns abandoned"),
              "wild_surge": ("wild surge of magic", "wild surges of magic"),
              "curse_winter": ("cursed winter", "cursed winters")}
NUMBER_WORDS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")


def counted(n: int, kind: str) -> str:
    one, many = KIND_WORDS.get(kind, (kind.replace("_", " "), kind.replace("_", " ") + "s"))
    return f"{n} {one if n == 1 else many}"


def _fold(r: Region, items: list) -> list:
    """Runs told as one line: rulers of one realm overthrown again and again, battles fought over one town in
    one stretch of years, a realm changing faith back and forth, faiths founded one after another."""
    log = r.annals
    groups: dict[tuple, list] = {}
    for x in items:
        if not x["source"].startswith("annal ") or x.get("sources"):
            continue
        a = log[x["id"]]
        k, f = a["kind"], a.get("figures") or {}
        if k == "ruler_died" and f.get("how") in ("overthrown", "killed", "murdered") and a["realms"]:
            groups.setdefault(("overthrown", a["realms"][0]), []).append(x)
        elif k in ("battle", "taken") and a["settlements"] and len(a["realms"]) >= 2:
            groups.setdefault(("fight", a["settlements"][0], frozenset(a["realms"][:2])), []).append(x)
        elif k == "converted" and a["realms"]:
            groups.setdefault(("converted", a["realms"][0]), []).append(x)
        elif k == "faith_founded":
            groups.setdefault(("faiths",), []).append(x)
        elif k == "succession_crisis" and a["realms"]:
            groups.setdefault(("crisis", a["realms"][0]), []).append(x)
        elif k == "crowned" and f.get("how") == "chosen" and a["realms"]:
            groups.setdefault(("crisis", a["realms"][0]), []).append(x)
    out, gone = [], set()
    for key, xs in groups.items():
        runs, cur = [], []
        for x in sorted(xs, key=lambda x: (x["year"], x["id"])):     # (a fight: years close together)
            if cur and key[0] == "fight" and x["year"] - cur[-1]["year"] > 40:
                runs.append(cur)
                cur = []
            cur.append(x)
        runs.append(cur)
        for run in runs:
            least = 2 if key[0] == "fight" else 3
            if key[0] == "fight" and sum(1 for x in run if x["kind"] == "battle") < 2:
                continue
            if key[0] == "crisis" and sum(1 for x in run if x["kind"] == "succession_crisis") < 3:
                continue
            if len(run) < least:
                continue
            text = _fold_text(r, key, [log[x["id"]] for x in run])
            if text is None:
                continue
            gone |= {id(x) for x in run}
            first, last = run[0]["year"], run[-1]["year"]
            out.append({"year": first, "end": last, "text": text, "weight": max(x["weight"] for x in run) + 1,
                        "kind": run[0]["kind"], "source": "folded"})
    return [x for x in items if id(x) not in gone] + out


def _fold_text(r: Region, key, annals) -> str | None:
    if key[0] == "overthrown":
        who = [f"{r.ruler_name(a['rulers'][0])} ({a['year']})" for a in annals if a["rulers"]]
        return (f"{len(annals)} rulers of {r.realm_name(key[1])} were overthrown and killed: "
                f"{join(who[:6] + ([f'{len(who) - 6} more'] if len(who) > 6 else []))}.")
    if key[0] == "fight":
        town = r.town_name(key[1])
        battles = [a for a in annals if a["kind"] == "battle"]
        wins: dict[int, int] = {}
        dead = 0
        for a in battles:
            f = a.get("figures") or {}
            if f.get("winner") is not None:
                wins[f["winner"]] = wins.get(f["winner"], 0) + 1
            dead += sum(f.get("dead") or []) + (f.get("civilians") or 0)
        sides = sorted(key[2])
        short = lambda s: r.realm_name(s, the=False).split(" of ")[-1]
        if len([s for s in sides if wins.get(s)]) == 1:
            s = next(s for s in sides if wins.get(s))
            score = f"{short(s)} won {'both' if len(battles) == 2 else 'all of them'}"
        else:
            score = join([f"{short(s)} won {wins.get(s, 0)}" for s in sides])
        hands = [f"{r.realm_name(a['realms'][0], the=False).split(' of ')[-1]} took it in {a['year']}"
                 for a in annals if a["kind"] == "taken"]
        n = len(battles)
        count_word = NUMBER_WORDS[n] if n < len(NUMBER_WORDS) else str(n)
        return (f"{upper(count_word)} battles at {town} between {join([r.realm_name(s) for s in sides])}: {score}; "
                f"about {count(dead)} died." + (f" {upper(join(hands))}." if hands else ""))
    if key[0] == "converted":
        took = [f"the {r.R.belief.faith[a['faiths'][0]]['name']} ({a['year']})" for a in annals
                if a["faiths"] and 0 <= a["faiths"][0] < len(r.R.belief.faith)]
        return f"{upper(r.realm_name(key[1]))} changed its faith {len(took)} times: {join(took)}."
    if key[0] == "faiths":
        told = []
        for a in annals:
            f = a.get("figures") or {}
            faith = r.R.belief.faith[a["faiths"][0]]["name"] if a["faiths"] and 0 <= a["faiths"][0] < len(
                r.R.belief.faith) else "a faith"
            told.append(f"the {faith} at {r.town_name(a['settlements'][0]) if a['settlements'] else 'an unknown place'}"
                        f" ({a['year']}{', the ' + f['worships'] if f.get('worships') else ''})")
        more = [f"{len(told) - 6} more"] if len(told) > 6 else []
        return f"New faiths were taught here, one after another: {join(told[:6] + more)}."
    if key[0] == "crisis":
        crises = [a for a in annals if a["kind"] == "succession_crisis"]
        chosen = [f"{r.ruler_name(a['rulers'][0])} ({a['year']})" for a in annals
                  if a["kind"] == "crowned" and a["rulers"]]
        more = [f"{len(chosen) - 6} more"] if len(chosen) > 6 else []
        return (f"{len(crises)} times a ruler of {r.realm_name(key[1])} died with no heir and the realm was torn "
                f"by a quarrel over the throne" + (f"; the great chose new houses: {join(chosen[:6] + more)}"
                                                   if chosen else "") + ".")
    return None


def timeline(region: Region) -> str:
    r = region
    out = [f"# Timeline: {_title(r)}", "", f"What happened here, oldest first, to {_when(r)}, grouped by who held the "
           f"land. Runs of like happenings are told as one line; what is left out is counted at the end of each "
           f"age. Every entry's source in the history (annal or event number) is in region.json.", ""]
    items = [x for x in r.happened if not x.get("folded")]
    for age in r.ages:
        inside = [x for x in items if age["start"] <= x["year"] <= age["end"]]
        out += [f"## {age['title']} ({age['start']}–{age['end']})", ""]
        abroad = [x for x in inside if x.get("abroad")]
        inside = _fold(r, [x for x in inside if not x.get("abroad")]) if r.kingdoms else inside
        inside.sort(key=lambda x: (x["year"], x.get("end", x["year"])))
        if not inside:
            out += ["Nothing is recorded.", ""]
            continue
        keep = inside
        if len(inside) > TIMELINE_PER_AGE:
            ranked = sorted(range(len(inside)), key=lambda k: (-inside[k]["weight"], inside[k]["year"], k))
            keep = [inside[k] for k in sorted(ranked[:TIMELINE_PER_AGE])]
        lines = []
        for x in keep:
            when = f"{x['year']}–{x['end']}" if x.get("end") and x["end"] != x["year"] else f"{x['year']}"
            last = lines[-1] if lines else None
            if last and last[0] == when and last[1] in ("succession_crisis", "ruler_died") and x["kind"] == "crowned":
                then = x["text"][0].lower() + x["text"][1:] if x["text"].startswith("The ") else x["text"]
                lines[-1] = (when, "joined", last[2].rstrip(".") + "; " + then)    # (one change of ruler, one line)
            else:
                lines.append((when, x["kind"], x["text"]))
        out += [f"- **{when}** {text}" for when, _, text in lines]
        left = [x for x in inside if not any(x is k for k in keep)]
        notes = []
        if left:
            kinds: dict[str, int] = {}
            for x in left:
                kinds[x["kind"]] = kinds.get(x["kind"], 0) + 1
            notes.append("in these years, " + join([counted(n, k) for k, n in
                                                    sorted(kinds.items(), key=lambda kv: (-kv[1], kv[0]))]))
        if abroad:
            notes.append(f"abroad, {counted(len(abroad), 'deed')} of realms ruled from here (towns taken, sacked "
                         f"or fought over beyond the circle)".replace("1 deed", "one deed"))
        if notes:
            out.append(f"- *Also: {'; '.join(notes)}.*")
        out.append("")
    return "\n".join(out)
