"""A local web server for the viewer. It listens on this computer only and only reads."""

from __future__ import annotations

import json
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
                     "languages": scenario.languages, "time": scenario.time,
                     "species": [s["name"] for s in scenario.species]},
    }


def make_server(scenario: Scenario, bundle: Bundle, port: int = 8770) -> ThreadingHTTPServer:
    summary = json.dumps(world_summary(scenario, bundle)).encode()
    allowed_hosts = set()

    class Handler(BaseHTTPRequestHandler):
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
                return self.fail(HTTPStatus.NOT_FOUND, "not found")
            except (ValueError, IndexError) as error:
                return self.fail(HTTPStatus.BAD_REQUEST, str(error))

        def binary(self, array: np.ndarray):
            self.send("application/octet-stream", np.ascontiguousarray(array).tobytes())

        def json(self, value):
            self.send("application/json", json.dumps(value).encode())

        def send(self, kind: str, body: bytes, status=HTTPStatus.OK):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def fail(self, status, message: str):
            self.send("application/json", json.dumps({"error": message}).encode(), status)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    port = server.server_address[1]
    allowed_hosts.update({f"127.0.0.1:{port}", f"localhost:{port}"})
    return server
