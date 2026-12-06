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
                     "species": [s["name"] for s in scenario.species],
                     "fantasy": [{"id": s["id"], "name": s["name"], "in": s["id"] not in scenario.left_out}
                                 for s in (scenario.every or scenario.species) if s["fantasy"]]},
    }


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
                return self.json(history().realm(int(query.get("id", -1)), year))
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
            self.send("application/json", json.dumps(value).encode())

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
