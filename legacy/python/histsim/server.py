"""A local web server for the viewer. It listens on this computer only. It reads the world, and runs one history in
memory that the viewer may play and pause; it writes no files."""

from __future__ import annotations

import json
import threading
import zlib
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import numpy as np

from . import layers
from .bundle import Bundle
from .scenario import ROOT, Scenario

WEB = ROOT / "web"
STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8"),
          "/history.js": ("history.js", "text/javascript; charset=utf-8"),
          "/extras.js": ("extras.js", "text/javascript; charset=utf-8"),
          "/style.css": ("style.css", "text/css; charset=utf-8"),
          "/start": ("start.html", "text/html; charset=utf-8"),          # the app's start page (worlds, new world)
          "/start.js": ("start.js", "text/javascript; charset=utf-8"),
          "/wizard.js": ("wizard.js", "text/javascript; charset=utf-8"),
          "/start.css": ("start.css", "text/css; charset=utf-8"),
          "/pages.js": ("pages.js", "text/javascript; charset=utf-8"),
          "/detail.js": ("detail.js", "text/javascript; charset=utf-8"),
          "/projection.js": ("projection.js", "text/javascript; charset=utf-8"),
          "/chronicle": ("chronicle.html", "text/html; charset=utf-8"),   # the chronicle book
          "/chronicle.js": ("chronicle.js", "text/javascript; charset=utf-8"),
          "/town": ("town.html", "text/html; charset=utf-8"),            # the plan of one settlement
          "/town.js": ("town.js", "text/javascript; charset=utf-8"),
          "/atlas": ("atlas.html", "text/html; charset=utf-8"),          # the realm map
          "/atlas.js": ("atlas.js", "text/javascript; charset=utf-8"),
          "/atlas-export.js": ("atlas-export.js", "text/javascript; charset=utf-8"),
    "/lore.js": ("lore.js", "text/javascript; charset=utf-8")}           # shared by the two


def world_summary(scenario: Scenario, bundle: Bundle) -> dict:
    m = bundle.manifest
    return {
        "name": m.get("name", bundle.folder.name),
        "cells": bundle.cells, "land_cells": m["land_cells"], "raster": m["raster"],
        "radius_km": bundle.planet["radius_km"],
        "generator": m.get("generator", {}), "notes": m.get("notes", []),
        "layers": layers.catalogue(bundle),
        "climate_cases": m["climate_cases"], "base_case": m["base_case"],
        "techniques": m.get("techniques", ["flood", "canal", "terrace", "raised"]),
        "hotspots": m.get("hotspots", []),
        "scenario": {"file": scenario.path.name, "magic": scenario.magic, "events": scenario.events,
                     "languages": scenario.languages, "time": scenario.time, "trade": scenario.trade,
                     "seafaring": scenario.seafaring, "kingdoms": scenario.kingdoms, "mining": scenario.mining,
                     "economy": bool((scenario.economy or {}).get("enabled")),
                     "climate": bool((scenario.climate or {}).get("enabled")),
                     "characters": bool((scenario.characters or {}).get("enabled")),
                     "politics": bool((scenario.politics or {}).get("enabled")) and bool((scenario.kingdoms or {}).get("enabled")),
                     "species": [s["name"] for s in scenario.species],
                     "fantasy": [{"id": s["id"], "name": s["name"], "in": s["id"] not in scenario.left_out}
                                 for s in (scenario.every or scenario.species) if s["fantasy"]]},
    }


# ── economy, climate and characters, for the viewer ─────────────────────────────────────────────────────────────
# Each reads the running history (a `Runner`, under its lock) and answers {"enabled": False} (or an empty list) where the
# scenario leaves that part off. Recorded frames carry compact economy, realm and character data (`sim/frames.py`: keys
# "econ", "polit", "chars", "clim"), and a year looked back to is answered from the frame when it has them: wealth layer,
# technology table, regime layer and strip, climate and the card gallery are then instant. What a frame lacks (a place's
# arms and goods, a realm's money and flows, one card's bonds, and every part of a frame made by an older run) reads
# `past()`: the history re-run to that year by `sim.fork(year)` (from the nearest keyframe, at most KEY_EVERY years of
# replay), kept in a small LRU cache so that scrubbing back and forth is quick. The year is that of the recorded frame at
# or below the one asked for. The climate is a pure function of the year, so it is exact.

PAST_KEEP = 3                 # forked histories remembered (each is a whole simulation)


def past(runner, year):
    """(simulation as it stood in a recorded year, that year). The present is the history itself, not a copy."""
    with runner.lock:
        sim = runner._need()
        until = int(runner.frame_at(year)["year"])
        if until >= sim.year:
            return sim, int(sim.year)
        cache = runner.__dict__.setdefault("_viewer_past", {})
        key = (id(sim), runner.generation, until)
        if key in cache:
            cache[key] = cache.pop(key)                    # most recently used last
        else:
            cache[key] = (sim, sim.fork(until))            # (keeps `sim` so that its id is not reused)
            while len(cache) > PAST_KEEP:
                cache.pop(next(iter(cache)))
        return cache[key][1], until


def _plain(value):
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist()
    raise TypeError(f"cannot send a {type(value).__name__}")


def _good_names(eco) -> list[str]:
    """The display name of every column of `Economy.sup`: raw goods, then made goods."""
    return [c.name for c in eco.goods] + [r.name for r in eco.recipes]


def _recorded(runner, frame, key: str, need: str | None = None):
    """The part `key` of a recorded frame of a year before the present, or None (the present, a part left off, or a frame of
    an older run that lacks it, or lacks `need` in it): then the caller reads the history itself."""
    if int(frame["year"]) >= runner._need().year:
        return None
    part = frame.get(key)
    if part is None or (need is not None and part.get(need) is None):
        return None
    return part


def wealth_values(runner, year) -> np.ndarray:
    """float32 per bundle cell: the wealth (0 poor to 1 rich) of the place whose hinterland the cell lies in; NaN elsewhere."""
    with runner.lock:
        if runner._need().economy is None:
            raise ValueError("this scenario has no economy")
        frame = runner.frame_at(year)
        econ = _recorded(runner, frame, "econ", "hinterland")
        if econ is not None:
            world = runner._need().world_of(frame)
            at = np.frombuffer(zlib.decompress(econ["hinterland"]), np.uint16)
            if at.size == world.size:
                wealth = econ["wealth"].astype(np.float32) / 255.0
                values = np.full(world.size, np.nan, np.float32)
                held = at != 65535
                values[held] = wealth[at[held]]
                values[np.asarray(frame["places"]["row"], np.int64)] = wealth
                values[world.drowned] = np.nan
                out = np.full(world.bundle.cells, np.nan, np.float32)
                out[world.cells] = values
                return out
        sim, _ = past(runner, year)
        world = sim.world
        wealth = np.asarray(sim.settlements.wealth, np.float64)
        living = np.asarray(frame["places"]["id"], np.int64)
        living = living[living < wealth.size]
        out = np.full(world.bundle.cells, np.nan, np.float32)
        values = np.full(world.size, np.nan, np.float32)
        territory = getattr(sim.trade, "territory", None) if sim.trade else None
        if territory is not None:
            territory = np.asarray(territory)
            ok = (territory >= 0) & (territory < wealth.size) & np.isin(territory, living)
            values[ok] = wealth[territory[ok]]
        rows = np.asarray(sim.settlements.rows_of(living), np.int64)
        values[rows] = wealth[living]
        values[world.drowned] = np.nan
        out[world.cells] = values
        return out


def _regimes():
    from .sim.politics import REGIMES
    return REGIMES


def realm_view(runner, number: int, year) -> dict:
    """`Runner.realm`, with the regime, stance, ruler's title and money (treasury, income, debt) as they stood in the year shown."""
    out = runner.realm(number, year)
    with runner.lock:
        if "regime" not in out and runner._need().realms.politics is None:
            return out
        sim, until = past(runner, year)
        if until < runner._need().year and 0 <= number < len(sim.realms.realm_list) and out.get("founded", until + 1) <= until:
            then = sim.realms.realm_detail(number)
            for k in ("regime", "regime_label", "ruler_title", "stance", "stance_label", "treasury_years", "bankrupt", "treasury",
                      "income_year", "income_turn", "expenses_turn", "flows", "debt_limit", "regime_log", "stance_log", "kin"):
                if k in then:
                    out[k] = then[k]
        if "treasury" in out:
            out["debt"] = round(max(0.0, -float(out["treasury"])), 1)
        return out


def regime_values(runner, year) -> np.ndarray:
    """float32 per bundle cell for the realms layer coloured by regime: 1 + the regime's place in the table, 0 unruled, NaN sea."""
    with runner.lock:
        owned = runner.layer("realm", year)
        names = list(_regimes())
        of = {r["id"]: names.index(r["regime"]) + 1 for r in runner.realms(year) if r.get("regime") in names}
        out = owned.copy()
        pol = _recorded(runner, runner.frame_at(year), "polit")
        if pol is not None:
            of = {int(i): int(r) + 1 for i, r in zip(pol["id"], pol["regime"])}
        for code in np.unique(owned[np.isfinite(owned) & (owned > 0)]):
            out[owned == code] = of.get(int(code) - 1, 0)
        return out


def regime_strip(runner, year) -> dict:
    """Realms standing by regime: now (in the year shown), and over time to then, read from each realm's regime log (the
    `regime_changed` annals, kept as a list). `regimes` lists the table, in the order of the layer's codes."""
    with runner.lock:
        sim = runner._need()
        if not sim.kingdoms or sim.realms.politics is None:
            return {"enabled": False}
        until = int(runner.frame_at(year)["year"])
        table = _regimes()
        names = list(table)
        step = max(1, until // 80)
        years = list(range(0, until + 1, step))
        if years[-1] != until:
            years.append(until)
        counts = {k: [0] * len(years) for k in names}
        changes = 0
        for realm in sim.realms.realm_list:
            log = realm.get("regime_log")
            if not log:
                continue
            changes += sum(1 for y, _ in log[1:] if y <= until)
            for i, y in enumerate(years):
                if realm["founded"] <= y and (realm["ended"] is None or realm["ended"] > y):
                    here = next((r for yr, r in reversed(log) if yr <= y), log[0][1])
                    counts[here][i] += 1
        used = [k for k in names if any(counts[k])]
        return {"enabled": True, "year": until, "years": years, "changes": changes,
                "regimes": [{"key": k, "label": table[k]["label"], "title": table[k]["title"], "code": names.index(k) + 1,
                             "now": counts[k][-1], "counts": counts[k]} for k in used]}


def economy_table(runner, year) -> dict:
    """The technologies as of a recorded year: where each is known, and the year and way it was first learned."""
    with runner.lock:
        if runner._need().economy is None:
            return {"enabled": False, "techs": []}
        frame = runner.frame_at(year)
        econ = _recorded(runner, frame, "econ", "tech_places")
        if econ is not None and len(econ["tech_places"]) == len(runner._need().economy.techs):
            sim, until = runner._need(), int(frame["year"])     # (the technologies, their first learners and the names do not change)
            eco = sim.economy
            places = np.asarray(econ["tech_places"], np.int64)
            summary = {"first": eco.first, "counts": econ["ways"], "lost": econ["lost"]}
            n_places, recorded = int(len(frame["places"]["id"])), True
        else:
            recorded = False
            sim, until = past(runner, year)
            eco = sim.economy
            ids = np.asarray(frame["places"]["id"], np.int64)
            ids = ids[ids < eco.known.shape[1]]
            known = eco.known[:, ids] if ids.size else np.zeros((len(eco.techs), 0), bool)
            places, n_places = known.sum(axis=1), int(ids.size)
            # (not `eco.summary(settlements)`: it indexes by every living place, and a new one may not yet be in the arrays)
            summary = {"first": eco.first, "counts": eco.counts, "lost": eco.lost}
        from .sim.commodities import AGES
        ages = list(AGES)
        names = sim.settlements.name
        rows = []
        for i, tech in enumerate(eco.techs):
            first = summary["first"].get(tech.id)
            if first is not None and first["year"] > until:
                first = None
            place = None if first is None else names[first["place"]] if first["place"] < len(names) else None
            rows.append({"id": tech.id, "name": tech.name, "age": ages[tech.age], "age_index": int(tech.age),
                         "places": int(places[i]), "first": None if first is None else
                         {"year": int(first["year"]), "how": first["how"], "place": place or None},
                         "ways": {k: int(v) for k, v in summary["counts"].get(tech.id, {}).items()}})
        return {"enabled": True, "year": until, "places": n_places, "recorded": recorded, "lost": int(summary["lost"]),
                "now": until >= runner._need().year, "techs": rows}


def tech_holders(runner, tech: str, year) -> dict:
    """The places that know one technology in a recorded year: id, name, wealth (0..1) of each. A frame's bitset answers; a
    frame of an older run is answered by re-running to that year."""
    with runner.lock:
        sim = runner._need()
        if sim.economy is None:
            return {"enabled": False, "places": []}
        eco = sim.economy
        if tech not in eco.tix:
            raise ValueError("no such technology")
        frame = runner.frame_at(year)
        econ = _recorded(runner, frame, "econ", "know")
        ids = np.asarray(frame["places"]["id"], np.int64)
        if econ is not None and len(econ["tech_places"]) == len(eco.techs):
            i = eco.tix[tech]
            has = (econ["know"][:, i // 8] >> (7 - i % 8)) & 1
            wealth = econ["wealth"].astype(np.float64) / 255.0
            until = int(frame["year"])
            names = sim.settlements.name
        else:
            then, until = past(runner, year)
            eco = then.economy
            names = then.settlements.name
            ok = ids < eco.known.shape[1]
            has = np.zeros(ids.size, np.uint8)
            has[ok] = eco.known[eco.tix[tech], ids[ok]]
            wealth = np.array([eco.place_wealth(int(j)) for j in ids])
        pick = np.flatnonzero(has)
        return {"enabled": True, "year": until, "tech": tech,
                "places": [{"id": int(ids[j]), "name": names[int(ids[j])], "wealth": round(float(wealth[j]), 3)} for j in pick]}


def economy_place(runner, settlement: int, year) -> dict:
    """Wealth, arms, technologies known and the three best goods of one settlement."""
    with runner.lock:
        if runner._need().economy is None:
            return {"enabled": False}
        sim, until = past(runner, year)
        eco = sim.economy
        if not 0 <= settlement < len(sim.settlements.row):
            raise ValueError("no such settlement")
        if sim.settlements.founded[settlement] > until:
            raise ValueError("that settlement was not yet founded")
        if settlement >= eco.known.shape[1]:
            return {"enabled": True, "wealth": None, "arms": None, "techs": 0, "of": len(eco.techs), "goods": []}
        known = int(eco.known[:, settlement].sum())
        names = _good_names(eco)
        sup = eco.sup[settlement] if settlement < eco.sup.shape[0] else np.zeros(0)
        best = [int(i) for i in np.argsort(-(sup * eco.worth[:sup.size]))[:3] if sup[i] > 0.05]
        return {"enabled": True, "wealth": round(eco.place_wealth(settlement), 3), "arms": round(eco.place_arms(settlement), 3),
                "techs": known, "of": len(eco.techs), "goods": [names[i] for i in best]}


def climate_strip(runner, year) -> dict:
    """The anomaly now and its course over the whole history so far, with the spells."""
    with runner.lock:
        sim = runner._need()
        if sim.climate is None:
            return {"enabled": False}
        until = int(runner.frame_at(year)["year"])
        now = sim.climate.summary(until)
        clim = _recorded(runner, runner.frame_at(year), "clim")
        if clim is not None:                                 # (the recorded year's own two numbers)
            now["degrees"], now["rain"] = round(float(clim[0]), 2), round(float(clim[1]), 3)
        years = list(range(0, until + 1, 10))
        if years[-1] != until:
            years.append(until)
        series = [[y, round(a, 3), round(b, 4)] for y in years for a, b in [sim.climate.anomaly(y)]]
        return {"enabled": True, "year": until, "degrees": now["degrees"], "rain": now["rain"], "spells": now["spells"],
                "series": series}


# ── hazards, disease and institutions (round 5): read from the annals, the recorded part frames and the economy frame ──
# Each part falls back where it is missing: no kingdoms (no annals), a part switched off (no "part_*" frame), or a frame
# of an older run. The annals kinds are those of docs/archive/contracts-round5.md.

HAZARD_KINDS = ("earthquake", "eruption", "flood", "river_moved", "sea_rose", "sea_fell")
DISEASE_KINDS = ("plague", "famine", "shortage", "migration")
INSTITUTIONS = ("customary-law", "code-of-law", "courts", "bureaucracy", "census", "taxation", "standing-army",
                "civil-service", "guilds", "banking", "universities", "parliament", "constitution", "public-health",
                "quarantine")
LIFE_WINDOW = 100             # years before the year shown whose hazards and plagues are listed and marked
LIFE_MOST = 40                # ... at most this many of each


def _small(value, depth=0):
    """A part frame made fit to send: scalars and short lists and dicts; arrays as their length; else left out."""
    if isinstance(value, (bool, int, float, str)) or value is None:
        return value
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist() if value.size <= 64 else {"size": int(value.size)}
    if depth > 3:
        return None
    if isinstance(value, dict):
        return {str(k): _small(v, depth + 1) for k, v in list(value.items())[:64]}
    if isinstance(value, (list, tuple)):
        return [_small(v, depth + 1) for v in list(value)[-LIFE_MOST:]]
    return None


def _at_settlement(sim, i):
    try:
        row = int(sim.settlements.row[i])
        return [round(float(sim.world.lat[row]), 2), round(float(sim.world.lon[row]), 2)]
    except (IndexError, TypeError, ValueError):
        return None


def _told(sim, teller, a) -> dict:
    try:
        text = teller.sentence(a) if teller is not None else None
    except (KeyError, IndexError, TypeError, ValueError):
        text = None
    f = a.get("figures", {})
    dead = next((f[k] for k in ("killed", "dead", "deaths") if isinstance(f.get(k), (int, float))), None)
    ss = a.get("settlements") or []
    return {"id": a["id"], "year": a["year"], "kind": a["kind"], "text": text or a["kind"].replace("_", " "),
            "dead": dead, "at": _at_settlement(sim, ss[0]) if ss else None, "towns": len(ss)}


def world_life(runner, year) -> dict:
    """Hazards and disease near the year shown (the annals records, with the recorded part frames), plague and famine
    deaths over time, and the standing realms by the institutions known at their capitals."""
    with runner.lock:
        sim = runner._need()
        frame = runner.frame_at(year)
        until = int(frame["year"])
        log = sim.realms.annals.log if sim.kingdoms else []
        teller = sim.realms.teller(sim.settlements, sim.events) if sim.kingdoms else None
        since = until - LIFE_WINDOW
        near = [a for a in log if since < a["year"] <= until]
        hazards = [_told(sim, teller, a) for a in near if a["kind"] in HAZARD_KINDS][-LIFE_MOST:]
        sick = [_told(sim, teller, a) for a in near if a["kind"] in DISEASE_KINDS][-LIFE_MOST:]
        step = max(10, (until // 60) // 10 * 10 or 10)
        bins = list(range(0, until + 1, step))
        deaths = {k: [0.0] * len(bins) for k in ("plague", "famine")}
        counts: dict[str, int] = {}
        for a in log:
            if a["year"] > until:
                continue
            counts[a["kind"]] = counts.get(a["kind"], 0) + 1
            if a["kind"] in deaths:
                f = a.get("figures", {})
                n = next((f[k] for k in ("dead", "killed", "deaths") if isinstance(f.get(k), (int, float))), 0)
                deaths[a["kind"]][min(a["year"] // step, len(bins) - 1)] += float(n)
        return {"year": until, "window": LIFE_WINDOW,
                "hazards": {"enabled": "part_hazards" in frame or any(k in counts for k in HAZARD_KINDS),
                            "recent": hazards, "part": _small(frame.get("part_hazards")),
                            "counts": {k: counts.get(k, 0) for k in HAZARD_KINDS}},
                "disease": {"enabled": "part_disease" in frame or any(k in counts for k in DISEASE_KINDS),
                            "recent": sick, "part": _small(frame.get("part_disease")),
                            "counts": {k: counts.get(k, 0) for k in DISEASE_KINDS},
                            "series": {"years": bins, **deaths}},
                "institutions": _institutions(runner, sim, frame, log, until)}


def _institutions(runner, sim, frame, log, until) -> dict:
    """Standing realms by the institutions they know: from the economy frame's bits at the capital where they can be
    read (the year's own knowledge), else from the annals' `institution` records up to the year shown."""
    if not sim.kingdoms:
        return {"enabled": False, "realms": []}
    eco = sim.economy
    have = [t for t in INSTITUTIONS if eco is not None and t in eco.tix]
    standing = (frame.get("realms") or {}).get("realms") or []
    econ = frame.get("econ") if eco is not None else None
    pos = {int(i): j for j, i in enumerate(np.asarray(frame["places"]["id"]).tolist())}
    from_annals: dict[int, list[str]] = {}
    for a in log:
        if a["kind"] == "institution" and a["year"] <= until and a.get("realms"):
            from_annals.setdefault(int(a["realms"][0]), []).append(str(a["figures"].get("tech", "?")))
    rows = []
    for r in standing:
        known, source = None, None
        j = pos.get(r.get("capital"))
        if econ is not None and j is not None and econ.get("know") is not None and len(econ["tech_places"]) == len(eco.techs):
            bits = econ["know"][j]
            known = [t for t in have if (bits[eco.tix[t] // 8] >> (7 - eco.tix[t] % 8)) & 1]
            source = "capital"
        elif until >= sim.year and eco is not None and r.get("capital") is not None and r["capital"] < eco.known.shape[1]:
            known = [t for t in have if eco.known[eco.tix[t], r["capital"]]]
            source = "capital"
        if from_annals.get(r["id"]):
            known = sorted(set(known or []) | set(from_annals[r["id"]]))
            source = source or "annals"
        rows.append({"id": r["id"], "name": r["name"], "regime": r.get("regime_label"), "count": len(known or []),
                     "known": known or [], "source": source})
    rows.sort(key=lambda x: (-x["count"], x["id"]))
    return {"enabled": bool(have) or bool(from_annals), "of": len(have), "ids": have, "realms": rows}


def character_cards(runner, query: dict) -> dict:
    """Cards of named people, best first, filtered by calling, rarity and species (an id), and by birth when looking back."""
    with runner.lock:
        if runner._need().characters is None:
            return {"enabled": False, "cards": []}
        asked = int(query["year"]) if "year" in query else None
        frame = runner.frame_at(asked)
        cf = _recorded(runner, frame, "chars", "id")
        if cf is not None:
            return _cards_from_frame(runner._need(), frame, cf, query)
        sim, until = past(runner, asked)
        chars = sim.characters
        most = max(1, min(int(query.get("most", 60)), 300))
        found = chars.cards(query.get("calling") or None, query.get("rarity") or None, query.get("species") or None, 100000)
        found = [c for c in found if c["born"] <= until][:most]
        from .sim import characters as C, mottoes
        from .sim import reasons
        teller = sim.realms.teller()
        for c in found:
            c["motto"] = mottoes.add(runner._need(), {"id": c["id"]}).get("motto")      # (from the present, as everywhere)
            c["life"] = reasons.life(teller, chars, c["id"], until)
        return {"enabled": True, "year": until, "summary": chars.summary(), "cards": found, "callings": list(C.CALLINGS),
                "rarities": [r for _, r in reversed(C.RARITY)],
                "species": [{"id": s["id"], "name": s["name"]} for s in sim.scenario.species]}


def _cards_from_frame(sim, frame, cf, query: dict) -> dict:
    """The gallery of a past year from the cards its frame recorded: each person's rarity and score then, with the deeds and
    death only if they fell by then. (A card's bonds are those of the present, so they are left out: `card` re-runs.)"""
    from .sim import characters as C, mottoes
    chars, until = sim.characters, int(frame["year"])
    most = max(1, min(int(query.get("most", 60)), 300))
    calling, rarity, species = query.get("calling") or None, query.get("rarity") or None, query.get("species") or None
    names = [r for _, r in reversed(C.RARITY)]                   # (lowest first, as the frame's indices)
    keep = []
    for i, cid in enumerate(cf["id"].tolist()):
        c = chars.people[cid]
        if calling and c["calling"] != calling:
            continue
        if species is not None and chars.species[c["species"]]["id"] != species:
            continue
        if rarity and names[int(cf["rarity"][i])] != rarity:
            continue
        keep.append((-float(cf["score"][i]), cid, i))
    keep.sort()
    from .sim import reasons
    cards, teller = [], sim.realms.teller()
    for _, cid, i in keep[:most]:
        card = chars.card(cid)
        card["rarity"], card["score"] = names[int(cf["rarity"][i])], round(float(cf["score"][i]), 2)
        card["deeds"] = sorted((d for d in chars.people[cid]["deeds"] if d["year"] <= until), key=lambda d: -d["weight"])[:4]
        card["bonds"] = []
        card["life"] = reasons.life(teller, chars, cid, until, bonds=False)
        mottoes.add(sim, card)
        if card["died"] is not None and card["died"] > until:
            card["died"] = None
        cards.append(card)
    return {"enabled": True, "year": until, "summary": cf["summary"], "cards": cards, "callings": list(C.CALLINGS),
            "deeds": cf.get("deeds", []), "recorded": True,
            "rarities": [r for _, r in reversed(C.RARITY)],
            "species": [{"id": s["id"], "name": s["name"]} for s in sim.scenario.species]}


def character_card(runner, cid: int, year=None) -> dict:
    with runner.lock:
        if runner._need().characters is None:
            return {"enabled": False}
        sim, until = past(runner, year)
        chars = sim.characters
        if not 0 <= cid < len(chars.people):
            raise ValueError("no such character")
        from .sim import mottoes                       # (the motto from the present history, as the gallery has it, so
        card = chars.card(cid)                         # a character keeps one motto whichever year is shown)
        motto = mottoes.add(runner._need(), {"id": cid}).get("motto")
        from .sim import reasons
        return {"enabled": True, **card, "motto": motto, "life": reasons.life(sim.realms.teller(), chars, cid, until)}


def face_sample(query: dict) -> dict:
    """A sample face for a build and marks, before any history: {"svg"}."""
    from . import scenario as S
    from .portraits import draw
    from .sim.looks import INDEX
    seed = int(query.get("seed", 1))
    body = query.get("body", "human")
    marks = [m for m in query.get("marks", "").split(",") if m in S.MARKS]
    looks = np.random.default_rng(abs(seed)).uniform(0.2, 0.8, len(INDEX))
    hue = (query["hue"], 0.8) if query.get("hue") in S.HUES else None
    return {"svg": draw(looks, key=abs(seed), body=body if body in S.BODIES else "human", marks=marks, hue=hue,
                        sex="m" if seed % 2 else "f", size=96)}


def character_portrait(runner, cid: int, size: int = 120) -> str:
    """The SVG portrait of a character, drawn as export_faces draws a face, and remembered."""
    from .portraits import draw
    with runner.lock:
        sim = runner._need()
        chars = sim.characters
        if chars is None or not 0 <= cid < len(chars.people):
            raise ValueError("no such character")
        c = chars.people[cid]
        size = max(60, min(size, 400))
        key = (cid, size, c["died"], sim.year // 50)
        cache = sim.__dict__.setdefault("_viewer_portraits", {})
        if key not in cache:
            s, row = c["species"], c["row"]
            spec = sim.scenario.species[s]
            comm = int(sim.comm[s, row])
            language = int(sim.tongues.c_lang[comm]) if comm >= 0 else -1
            age = float(np.clip(((c["died"] if c["died"] is not None else sim.year) - c["born"]) / spec["lifespan"], 0.25, 0.9))
            cache[key] = draw(sim.looks.person(s, row, c["key"]), key=c["key"], seed=sim.seed, body=spec["body"], sex=c["sex"],
                              age=age, temp=float(sim.world.temp_year[row]), rain=float(sim.world.rain_year[row]),
                              culture=sim.tongues.family(language) if language >= 0 else s, size=size, notable=True,
                              marks=spec.get("marks", ()),
                              dress=sim.culture.wear_of(language) if language >= 0 else None,
                              hue=sim.looks.hue_of(s, row, c["key"]))
        return cache[key]


def language_sample(name: str, seed: int) -> dict:
    """A few invented nouns and names in the style of a founding language, spelt as that language's people would."""
    from .sim import tongues_found as F
    if name not in F.NAMES:
        raise ValueError(f"no such language {name}")
    fd = F.get(name)
    g = np.random.default_rng(seed)
    words = [F.spell(w, name) for w in (fd.draw(g, "N", 3, 8) for _ in range(40)) if w]
    names = [F.tidy_name(F.spell(w, name, True)) for w in (fd.draw(g, "N", 3, 8) for _ in range(40)) if w]
    return {"foundation": name, "words": list(dict.fromkeys(words))[:6], "names": list(dict.fromkeys(names))[:6]}


class NoWorld(Exception):
    """A request about the open world while none is open."""


def make_server(scenario: Scenario | None = None, bundle: Bundle | None = None, port: int = 8770,
                library=None) -> ThreadingHTTPServer:
    """The viewer's server: one scenario and world given at the start (the command line), or, with a `library`
    (histsim.library.Library), the app: worlds made, built and opened in turn through /api/app/."""
    allowed_hosts = set()
    making = threading.RLock()
    # the open world: its scenario, bundle and summary, its history (made when first asked for) and its library id
    state = {"scenario": None, "bundle": None, "summary": None, "runner": None, "world": None}

    def open_world(sc, b, wid=None):
        with making:
            if state["runner"] is not None:
                state["runner"].close()
            summary = world_summary(sc, b)
            summary["library"] = wid
            if wid is not None:
                summary["name"] = library.meta(wid)["name"]
            state.update(scenario=sc, bundle=b, summary=json.dumps(summary).encode(), runner=None, world=wid)

    def close_world():
        with making:
            if state["runner"] is not None:
                state["runner"].close()
            state.update(scenario=None, bundle=None, summary=None, runner=None, world=None)

    if scenario is not None and bundle is not None:
        open_world(scenario, bundle)

    def current():
        if state["bundle"] is None:
            raise NoWorld("no world is open")
        return state

    def history():
        with making:
            cur = current()
            if cur["runner"] is None:
                from .sim.engine import Runner
                cur["runner"] = Runner(cur["scenario"], cur["bundle"])
            return cur["runner"]

    def app_get(what: str, query: dict):
        from . import settings
        if what == "schema":
            return settings.schema()
        if what == "presets":
            return settings.presets()
        if what == "current":
            return {"world": state["world"], "open": state["bundle"] is not None}
        need_library()
        if what == "worlds":
            return {"worlds": library.list(), "home": str(library.root)}
        if what == "library":
            return library.location()
        if what == "system":
            from .library import system_memory_mb
            return {"memory_mb": system_memory_mb()}
        if what == "world":
            wid = query.get("id", "")
            return {"meta": library.meta(wid), "scenario": library.data(wid)}
        if what == "job":
            return library.job(query.get("id", "")).status()
        if what == "preview":
            return library.previews.job(query.get("id", "")).status()
        if what == "unique":                           # (made-up peoples for the new-world screens)
            from .species_gen import unique
            return {"species": unique(int(query.get("count", 1)), int(query.get("seed", 1)))}
        if what == "face":                             # (what a people of this build and these marks looks like)
            return face_sample(query)
        if what == "sample":                           # (invented words and names in a founding language's style)
            return language_sample(query.get("foundation", ""), int(query.get("seed", 1)))
        if what == "histories":
            return {"histories": library.histories(query.get("id", ""))}
        raise LookupError("not found")

    def app_post(what: str, body: dict):
        from . import scenario as S
        if what == "check":
            try:
                data = dict(body.get("scenario") or {})
                data.setdefault("world", {}).setdefault("bundle", "bundle")
                S.from_dict(data)
                return {"ok": True}
            except S.ScenarioError as error:
                return {"ok": False, "error": str(error)}
        need_library()
        wid = str(body.get("id", ""))
        if what == "create":
            return library.create(str(body.get("name", "")), body.get("scenario"), body.get("planet"))
        if what == "update":
            if state["world"] == wid and state["runner"] is not None:
                close_world()
            return library.update(wid, body.get("scenario"))
        if what == "rename":
            return library.rename(wid, str(body.get("name", "")))
        if what == "duplicate":
            return library.duplicate(wid, body.get("name"))
        if what == "delete":
            if state["world"] == wid:
                close_world()
            library.delete(wid)
            return {"deleted": wid}
        if what == "build":
            if state["world"] == wid:
                close_world()
            return library.build(wid, library.example_for(wid)).status()
        if what == "preview":                           # (a picture of a planet, before building it)
            if any(j.state == "running" for j in library.jobs.values()):
                raise ValueError("a world is being built: previews wait until it is done")
            build = body.get("build")
            if not isinstance(build, dict):
                raise ValueError("preview needs the planet's settings")
            data = {"world": {"bundle": "x", "build": build},
                    "species": [{"id": "a", "sounds": "p t k a i", **{r: [0, 1, 2, 3] for r in S.RANGES}}]}
            S.from_dict(data)                           # (checked as a scenario's planet is)
            return library.previews.start(S.from_dict(data).build).status()
        if what == "history_save":                      # (the history shown in the open world)
            wid = state["world"]
            if wid is None:
                raise ValueError("no world of the library is open")
            runner = history()
            blob = runner.save()
            name = "Autosave" if body.get("auto") else str(body.get("name", ""))
            old = [h["id"] for h in library.histories(wid) if h.get("name") == "Autosave"] if body.get("auto") else []
            saved = library.save_history(wid, blob, name, runner.status()["year"])
            for hid in old:      # (one automatic save per world; the last goes only once the new one is on disk)
                library.delete_history(wid, hid)
            return saved
        if what == "history_load":
            wid = state["world"]
            if wid is None:
                raise ValueError("no world of the library is open")
            history().resume(library.history_blob(wid, str(body.get("history", ""))))
            return history().status()
        if what == "history_delete":
            library.delete_history(state["world"] or wid, str(body.get("history", "")))
            return {"deleted": body.get("history")}
        if what == "cancel_previews":
            library.previews.cancel_all()
            return {"cancelled": True}
        if what == "cancel":
            job = library.job(str(body.get("job", "")))
            job.cancel()
            return job.status()
        if what == "open":
            meta = library.meta(wid)
            if meta["state"] != "ready":
                raise ValueError("this world is not built yet")
            sc = library.scenario(wid)
            b = Bundle(sc.bundle)
            problems = b.check()
            if problems:
                raise ValueError("the built world has problems: " + "; ".join(problems[:3]))
            open_world(sc, b, wid)
            return {"world": wid, "open": True}
        if what == "close":
            close_world()
            return {"world": None, "open": False}
        if what == "library":                          # (keep the library in another folder; move its worlds or not)
            close_world()
            return library.choose_home(str(body.get("path", "")), bool(body.get("move", False)))
        raise LookupError("not found")

    def need_library():
        if library is None:
            raise LookupError("this server has no world library (start it with: python -m histsim app)")

    class Handler(BaseHTTPRequestHandler):
        timeout = 30                 # a request that stops part way must not hold its thread for ever

        def do_GET(self):
            # (a page elsewhere must not reach this server through a name that resolves here)
            if self.headers.get("Host", "") not in allowed_hosts:
                return self.fail(HTTPStatus.FORBIDDEN, "unknown host")
            url = urlsplit(self.path)
            query = {k: v[-1] for k, v in parse_qs(url.query).items()}
            try:
                if url.path == "/" and library is not None and state["bundle"] is None:
                    return self.send("text/html; charset=utf-8", (WEB / "start.html").read_bytes())   # (no world open: the start page)
                if url.path in STATIC:
                    name, kind = STATIC[url.path]
                    return self.send(kind, (WEB / name).read_bytes())
                if url.path == "/api/app/thumbnail":
                    need_library()
                    image = library.thumbnail(query.get("id", ""))
                    if image is None:
                        return self.fail(HTTPStatus.NOT_FOUND, "no picture")
                    return self.send("image/png", image, headers={"Cache-Control": "no-cache"})
                if url.path == "/api/app/preview_image":
                    need_library()
                    image = library.previews.image(query.get("key", ""))
                    if image is None:
                        return self.fail(HTTPStatus.NOT_FOUND, "no such picture")
                    return self.send("image/png", image, headers={"Cache-Control": "max-age=86400"})
                if url.path.startswith("/api/app/"):
                    return self.json(app_get(url.path.removeprefix("/api/app/"), query))
                bundle = current()["bundle"] if url.path.startswith("/api/") and not url.path.startswith("/api/history/") else None
                if url.path == "/api/world":
                    return self.send("application/json", current()["summary"])
                if url.path in ("/api/raster_cell", "/api/raster_elevation_m", "/api/raster_water",
                                "/api/river_start", "/api/river_lat", "/api/river_lon", "/api/river_flow",
                                "/api/lat", "/api/lon"):
                    return self.binary(bundle[url.path.removeprefix("/api/")])
                if url.path == "/api/layer":
                    case = query.get("case")
                    return self.binary(layers.values(
                        bundle, query.get("key", ""), int(query.get("month", -1)),
                        None if case is None else int(case), int(query.get("mask", 15)),
                        int(query.get("index", 0))))
                if url.path == "/api/wind":
                    return self.binary(layers.wind(bundle, int(query.get("month", -1))))
                if url.path == "/api/cell":
                    return self.json(layers.describe(bundle, int(query.get("id", -1))))
                if url.path == "/api/total":
                    case = query.get("case")
                    return self.json({"people": layers.totals(
                        bundle, None if case is None else int(case), int(query.get("mask", 15)))})
                if url.path.startswith("/api/history/"):
                    return self.history(url.path.removeprefix("/api/history/"), query)
                return self.fail(HTTPStatus.NOT_FOUND, "not found")
            except NoWorld as error:
                return self.fail(HTTPStatus.CONFLICT, str(error))
            except LookupError as error:
                return self.fail(HTTPStatus.NOT_FOUND, str(error).strip("'"))
            except (ValueError, IndexError) as error:
                return self.fail(HTTPStatus.BAD_REQUEST, str(error))
            except Exception as error:                # (the library's and the scenario's own errors, said plainly)
                if type(error).__name__ in ("LibraryError", "ScenarioError"):
                    return self.fail(HTTPStatus.BAD_REQUEST, str(error))
                return self.fail(HTTPStatus.INTERNAL_SERVER_ERROR, f"{type(error).__name__}: {error}")

        def history(self, what: str, query: dict):
            year = int(query["year"]) if "year" in query else None
            if what == "status":
                return self.json(history().status())
            if what == "layer":
                other = int(query["other"]) if "other" in query else None
                return self.binary(history().layer(query.get("key", ""), year, int(query.get("species", -1)), other))
            if what == "network":
                return self.json(history().network(year))
            if what == "events":
                return self.json(history().log(year))
            if what == "seafaring":
                return self.json(history().seafaring(year))
            if what == "realms":
                return self.json(history().realms(year))
            if what == "realm":
                return self.json(realm_view(history(), int(query.get("id", -1)), year))
            if what == "town":
                return self.json(history().town(int(query.get("settlement", -1)), year))
            if what == "faiths":
                return self.json(history().faiths(year))
            if what == "story":
                return self.json(history().story(int(query.get("settlement", -1)), year))
            if what == "chronicle":
                realm = int(query["realm"]) if "realm" in query else None
                return self.json(history().chronicle(year, realm, max(1, min(int(query.get("most", 200)), 1000))))
            if what == "export":
                name, body = history().export_region(float(query.get("lat", "")), float(query.get("lon", "")),
                                                     float(query.get("radius", 300)), year)
                return self.send("application/zip", body,
                                 headers={"Content-Disposition": f'attachment; filename="{name}"'})
            if what == "dictionary":
                name, body = history().dictionary(int(query.get("id", -1)))
                return self.send("application/zip", body,
                                 headers={"Content-Disposition": f'attachment; filename="{name}"'})
            if what == "phrase":
                return self.json(history().phrase(int(query.get("id", -1)), query.get("text", "")))
            if what == "sites":
                return self.json(history().sites(query.get("kind", "")))
            if what == "compare":
                return self.json(history().compare(int(query.get("other", -1)), year))
            if what == "languages":
                return self.json(history().languages(year))
            if what == "tree":
                return self.json(history().tree())
            if what == "words":
                ids = [int(v) for v in query.get("ids", "").split(",") if v]
                return self.json(history().words(ids, max(1, min(int(query.get("count", 40)), 250))))
            if what == "land":
                return self.json(history().land(year))
            if what == "place":
                return self.json(history().place(int(query.get("cell", -1)), year))
            if what == "wealth":
                return self.binary(wealth_values(history(), year))
            if what == "economy":
                return self.json(economy_table(history(), year))
            if what == "tech_places":
                return self.json(tech_holders(history(), query.get("tech", ""), year))
            if what == "place_economy":
                return self.json(economy_place(history(), int(query.get("settlement", -1)), year))
            if what == "regimes":
                return self.json(regime_strip(history(), year))
            if what == "regime_layer":
                return self.binary(regime_values(history(), year))
            if what == "climate":
                return self.json(climate_strip(history(), year))
            if what == "marks":                                # the realm map's wars and troubles
                from .atlas_api import marks
                return self.json(marks(history(), year))
            if what == "society":                              # ... and a few people of one map tile
                from .atlas_api import society
                return self.json(society(history(), query))
            if what == "life":
                return self.json(world_life(history(), year))
            if what == "cards":
                return self.json(character_cards(history(), query))
            if what == "card":
                return self.json(character_card(history(), int(query.get("id", -1)), year))
            if what == "portrait":
                return self.send("image/svg+xml", character_portrait(history(), int(query.get("id", -1)),
                                                                     int(query.get("size", 120))).encode())
            return self.fail(HTTPStatus.NOT_FOUND, "not found")

        def do_POST(self):
            # (commands only from the viewer itself: a known host, and a header and content type that another
            # site's page cannot send here without asking first, which is never granted)
            origin = self.headers.get("Origin")
            if (self.headers.get("Host", "") not in allowed_hosts or self.headers.get("X-Histsim") != "1"
                    or self.headers.get("Content-Type", "").split(";")[0] != "application/json"
                    or (origin is not None and origin.removeprefix("http://") not in allowed_hosts)):
                return self.fail(HTTPStatus.FORBIDDEN, "not from the viewer")
            where = urlsplit(self.path).path
            if where != "/api/history/control" and not where.startswith("/api/app/"):
                return self.fail(HTTPStatus.NOT_FOUND, "not found")
            try:
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length <= (1 << 20 if where.startswith("/api/app/") else 4096):
                    raise ValueError("no command")
                command = json.loads(self.rfile.read(length))
                if not isinstance(command, dict):
                    raise ValueError("a command is an object")
                if where.startswith("/api/app/"):
                    return self.json(app_post(where.removeprefix("/api/app/"), command))
                history().control(command)
                return self.json(history().status())
            except NoWorld as error:
                return self.fail(HTTPStatus.CONFLICT, str(error))
            except LookupError as error:
                return self.fail(HTTPStatus.NOT_FOUND, str(error).strip("'"))
            except ValueError as error:
                return self.fail(HTTPStatus.BAD_REQUEST, str(error))
            except Exception as error:
                if type(error).__name__ in ("LibraryError", "ScenarioError"):
                    return self.fail(HTTPStatus.BAD_REQUEST, str(error))
                return self.fail(HTTPStatus.INTERNAL_SERVER_ERROR, f"{type(error).__name__}: {error}")

        def binary(self, array: np.ndarray):
            self.send("application/octet-stream", np.ascontiguousarray(array).tobytes())

        def json(self, value):
            self.send("application/json", json.dumps(value, default=_plain).encode())

        def send(self, kind: str, body: bytes, status=HTTPStatus.OK, headers=None):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            if "Cache-Control" not in (headers or {}):
                self.send_header("Cache-Control", "no-store")
            for key, value in (headers or {}).items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body)

        def fail(self, status, message: str):
            self.send("application/json", json.dumps({"error": message}).encode(), status)

        def log_message(self, *args):
            pass

    class Server(ThreadingHTTPServer):
        def server_close(self):
            close_world()
            if library is not None:                    # (no build or preview outlives the app)
                for job in list(library.jobs.values()):
                    if job.state == "running":
                        job.cancel()
                library.previews.cancel_all()
            super().server_close()

    server = Server(("127.0.0.1", port), Handler)
    port = server.server_address[1]
    allowed_hosts.update({f"127.0.0.1:{port}", f"localhost:{port}"})
    return server
