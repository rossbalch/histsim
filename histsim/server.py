"""A local web server for the viewer. It listens on this computer only. It reads the world, and runs one history in
memory that the viewer may play and pause; it writes no files."""

from __future__ import annotations

import json
import threading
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
          "/style.css": ("style.css", "text/css; charset=utf-8")}


def world_summary(scenario: Scenario, bundle: Bundle) -> dict:
    m = bundle.manifest
    return {
        "name": m.get("name", bundle.folder.name),
        "cells": bundle.cells, "land_cells": m["land_cells"], "raster": m["raster"],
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
# scenario leaves that part off. The recorded frames hold neither wealth, technologies, treasuries nor characters, so for a
# year looked back to these read `past()`: the history re-run to that year by `sim.fork(year)` (from the nearest keyframe,
# at most KEY_EVERY years of replay), kept in a small LRU cache so that scrubbing back and forth is quick. The year is
# that of the recorded frame at or below the one asked for. The climate is a pure function of the year, so it is exact.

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


def wealth_values(runner, year) -> np.ndarray:
    """float32 per bundle cell: the wealth (0 poor to 1 rich) of the place whose hinterland the cell lies in; NaN elsewhere."""
    with runner.lock:
        if runner._need().economy is None:
            raise ValueError("this scenario has no economy")
        frame = runner.frame_at(year)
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
        sim, until = past(runner, year)
        eco = sim.economy
        ids = np.asarray(frame["places"]["id"], np.int64)
        ids = ids[ids < eco.known.shape[1]]
        known = eco.known[:, ids] if ids.size else np.zeros((len(eco.techs), 0), bool)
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
                         "places": int(known[i].sum()), "first": None if first is None else
                         {"year": int(first["year"]), "how": first["how"], "place": place or None},
                         "ways": {k: int(v) for k, v in summary["counts"].get(tech.id, {}).items()}})
        return {"enabled": True, "year": until, "places": int(ids.size), "lost": int(summary["lost"]),
                "now": until >= runner._need().year, "techs": rows}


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
        years = list(range(0, until + 1, 10))
        if years[-1] != until:
            years.append(until)
        series = [[y, round(a, 3), round(b, 4)] for y in years for a, b in [sim.climate.anomaly(y)]]
        return {"enabled": True, "year": until, "degrees": now["degrees"], "rain": now["rain"], "spells": now["spells"],
                "series": series}


def character_cards(runner, query: dict) -> dict:
    """Cards of named people, best first, filtered by calling, rarity and species (an id), and by birth when looking back."""
    with runner.lock:
        if runner._need().characters is None:
            return {"enabled": False, "cards": []}
        sim, until = past(runner, int(query["year"]) if "year" in query else None)
        chars = sim.characters
        most = max(1, min(int(query.get("most", 60)), 300))
        found = chars.cards(query.get("calling") or None, query.get("rarity") or None, query.get("species") or None, 100000)
        found = [c for c in found if c["born"] <= until][:most]
        from .sim import characters as C
        return {"enabled": True, "year": until, "summary": chars.summary(), "cards": found, "callings": list(C.CALLINGS),
                "rarities": [r for _, r in reversed(C.RARITY)],
                "species": [{"id": s["id"], "name": s["name"]} for s in sim.scenario.species]}


def character_card(runner, cid: int, year=None) -> dict:
    with runner.lock:
        if runner._need().characters is None:
            return {"enabled": False}
        chars = past(runner, year)[0].characters
        if not 0 <= cid < len(chars.people):
            raise ValueError("no such character")
        return {"enabled": True, **chars.card(cid)}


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
                              dress=sim.culture.wear_of(language) if language >= 0 else None,
                              hue=sim.looks.hue_of(s, row, c["key"]))
        return cache[key]


def make_server(scenario: Scenario, bundle: Bundle, port: int = 8770) -> ThreadingHTTPServer:
    summary = json.dumps(world_summary(scenario, bundle)).encode()
    allowed_hosts = set()
    runner, making = [None], threading.Lock()

    def history():
        with making:
            if runner[0] is None:
                from .sim.engine import Runner
                runner[0] = Runner(scenario, bundle)
            return runner[0]

    class Handler(BaseHTTPRequestHandler):
        timeout = 30                 # a request that stops part way must not hold its thread for ever

        def do_GET(self):
            # (a page elsewhere must not reach this server through a name that resolves here)
            if self.headers.get("Host", "") not in allowed_hosts:
                return self.fail(HTTPStatus.FORBIDDEN, "unknown host")
            url = urlsplit(self.path)
            query = {k: v[-1] for k, v in parse_qs(url.query).items()}
            try:
                if url.path in STATIC:
                    name, kind = STATIC[url.path]
                    return self.send(kind, (WEB / name).read_bytes())
                if url.path == "/api/world":
                    return self.send("application/json", summary)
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
            except (ValueError, IndexError) as error:
                return self.fail(HTTPStatus.BAD_REQUEST, str(error))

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
            if what == "place_economy":
                return self.json(economy_place(history(), int(query.get("settlement", -1)), year))
            if what == "regimes":
                return self.json(regime_strip(history(), year))
            if what == "regime_layer":
                return self.binary(regime_values(history(), year))
            if what == "climate":
                return self.json(climate_strip(history(), year))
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
            if urlsplit(self.path).path != "/api/history/control":
                return self.fail(HTTPStatus.NOT_FOUND, "not found")
            try:
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length <= 4096:
                    raise ValueError("no command")
                command = json.loads(self.rfile.read(length))
                if not isinstance(command, dict):
                    raise ValueError("a command is an object")
                history().control(command)
                return self.json(history().status())
            except ValueError as error:
                return self.fail(HTTPStatus.BAD_REQUEST, str(error))

        def binary(self, array: np.ndarray):
            self.send("application/octet-stream", np.ascontiguousarray(array).tobytes())

        def json(self, value):
            self.send("application/json", json.dumps(value, default=_plain).encode())

        def send(self, kind: str, body: bytes, status=HTTPStatus.OK, headers=None):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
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
            if runner[0] is not None:
                runner[0].close()
            super().server_close()

    server = Server(("127.0.0.1", port), Handler)
    port = server.server_address[1]
    allowed_hosts.update({f"127.0.0.1:{port}", f"localhost:{port}"})
    return server
