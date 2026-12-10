"""The app's world library and its server routes (docs/app-plan.md, Phase A4 and A5)."""

import json
import os
import shutil
import tempfile
import threading
import time
import unittest
import unittest.mock
import urllib.error
import urllib.request
from pathlib import Path

from histsim import library as L
from histsim import scenario as S
from histsim import settings
from histsim.server import make_server
from tests import fixture


def _wait(job, seconds=120):
    end = time.time() + seconds
    while job.state == "running" and time.time() < end:
        time.sleep(0.05)
    return job


class Library(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.lib = L.Library(Path(self.temp.name) / "home")
        self.example = fixture.make(Path(self.temp.name) / "example")

    def tearDown(self):
        try:
            self.temp.cleanup()
        except PermissionError:
            pass

    def test_make_change_copy_and_delete(self):
        a = self.lib.create("My World!", settings.new_world("islands"), "islands")
        self.assertEqual(a["id"], "my-world")
        self.assertEqual(a["state"], "unbuilt")
        b = self.lib.create("My World!", settings.new_world(), "earthlike")
        self.assertEqual(b["id"], "my-world-2")                       # (names may repeat; ids may not)
        self.assertEqual([m["id"] for m in self.lib.list()], ["my-world-2", "my-world"] if
                         self.lib.list()[0]["id"] == "my-world-2" else ["my-world", "my-world-2"])
        sc = self.lib.scenario("my-world")
        self.assertEqual(sc.bundle, (self.lib.worlds / "my-world" / "bundle").resolve())
        self.assertEqual(sc.build["water"], 0.8)
        # the file the command line runs is the same scenario
        self.assertEqual(S.load(self.lib.worlds / "my-world" / "scenario.toml").build, sc.build)
        data = self.lib.data("my-world")
        data["time"]["years"] = 1234
        self.lib.update("my-world", data)
        self.assertEqual(self.lib.scenario("my-world").time["years"], 1234)
        bad = self.lib.data("my-world")
        bad["kingdoms"]["enabled"] = False                            # (characters need realms)
        with self.assertRaises(S.ScenarioError):
            self.lib.update("my-world", bad)
        self.assertEqual(self.lib.rename("my-world", "Isles")["name"], "Isles")
        with self.assertRaises(L.LibraryError):
            self.lib.rename("my-world", " ")
        self.lib.delete("my-world-2")
        self.assertEqual([m["id"] for m in self.lib.list()], ["my-world"])
        for wid in ("../x", "nope", ""):
            with self.assertRaises(L.LibraryError):
                self.lib.meta(wid)

    def test_build_from_an_example_and_duplicate(self):
        w = self.lib.create("Copy", settings.new_world(), "earthlike")
        job = _wait(self.lib.build(w["id"], self.example))
        self.assertEqual(job.state, "done", job.error)
        self.assertEqual(job.status()["fraction"], 1.0)
        meta = self.lib.meta(w["id"])
        self.assertEqual(meta["state"], "ready")
        twin = self.lib.duplicate(w["id"], "Twin")
        self.assertEqual(twin["state"], "ready")
        self.assertTrue((self.lib.worlds / twin["id"] / "bundle" / "manifest.json").exists())
        self.assertFalse((self.lib.worlds / w["id"] / "bundle.new").exists())

    def test_a_failed_build_leaves_no_half_world(self):
        w = self.lib.create("Broken", settings.new_world(), "earthlike")
        job = self.lib.build(w["id"], Path(self.temp.name) / "missing")
        _wait(job)
        self.assertEqual(job.state, "failed")
        self.assertTrue(job.status()["error"])
        self.assertEqual(self.lib.meta(w["id"])["state"], "unbuilt")
        self.assertFalse((self.lib.worlds / w["id"] / "bundle.new").exists())

    def test_progress_is_read_from_the_exporter(self):
        w = self.lib.create("Lines", settings.new_world(), "earthlike")
        job = L.Build(self.lib, w["id"], self.lib.folder(w["id"]), self.lib.scenario(w["id"]), None)
        for line in ("[   6.3 s] history (155 steps to 310 Myr): 6.26 s (rss 0.22 GB)",
                     "[  20.8 s] finish: 14.59 s (rss 0.56 GB)"):
            job._read(line)
        status = job.status()
        self.assertEqual(status["stage"], L.STAGE_NAMES["picture"])
        self.assertTrue(0.4 < status["fraction"] < 0.6, status)
        job._read("[  41.1 s] climate states (5: -3.29, -1.55, 0.00, 0.99, 1.96 °C): 19.21 s (rss 0.68 GB)")
        self.assertEqual(job.done_stages["climate states"], 19.21)
        command = job.command(Path("out"))
        self.assertIn("--water", command) if "water" in job.scenario.build else self.assertNotIn("--water", command)

    def test_example_worlds_are_used_only_while_settings_match(self):
        w = self.lib.create("Earth", settings.new_world("earthlike"), "earthlike")
        found = self.lib.example_for(w["id"])
        if (S.ROOT / "worlds" / "poc2" / "manifest.json").exists():
            self.assertEqual(found, S.ROOT / "worlds" / "poc2")
        data = self.lib.data(w["id"])
        data["world"]["build"]["seed"] = 99
        self.lib.update(w["id"], data)
        self.assertIsNone(self.lib.example_for(w["id"]))

    @unittest.skipUnless(os.environ.get("HISTSIM_SLOW"), "builds a small planet with the exporter (about a minute)")
    def test_a_real_build(self):
        data = settings.new_world()
        data["world"]["build"].update(history_cells=5000, detail_cells=40000, sim_cells=10000)
        w = self.lib.create("Small", data, None)
        job = _wait(self.lib.build(w["id"]), 600)
        self.assertEqual(job.state, "done", job.error)
        self.assertGreater(len(job.done_stages), 10)
        self.assertEqual(self.lib.meta(w["id"])["stale"], [])


class AppRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.lib = L.Library(Path(cls.temp.name) / "home")
        cls.example = fixture.make(Path(cls.temp.name) / "example")
        cls.server = make_server(port=0, library=cls.lib)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        try:
            cls.temp.cleanup()
        except PermissionError:
            pass

    def get(self, path):
        with urllib.request.urlopen(self.base + path) as r:
            return json.loads(r.read())

    def post(self, path, body):
        req = urllib.request.Request(self.base + path, json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "X-Histsim": "1"})
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())

    def status_of(self, call, *args):
        try:
            call(*args)
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())["error"]
        return 200, None

    def test_the_app_routes(self):
        schema = self.get("/api/app/schema")
        self.assertIn("world.build", [s["id"] for s in schema["sections"]])
        presets = self.get("/api/app/presets")
        self.assertTrue(presets["planets"] and presets["species"])
        self.assertEqual(self.get("/api/app/current"), {"world": None, "open": False})
        code, error = self.status_of(self.get, "/api/world")
        self.assertEqual((code, error), (409, "no world is open"))

        self.assertTrue(self.post("/api/app/check", {"scenario": presets["new_world"]})["ok"])
        bad = json.loads(json.dumps(presets["new_world"]))
        bad["time"]["years"] = -5
        self.assertFalse(self.post("/api/app/check", {"scenario": bad})["ok"])

        made = self.post("/api/app/create", {"name": "Routes", "scenario": presets["new_world"], "planet": "earthlike"})
        self.assertEqual(self.get("/api/app/worlds")["worlds"][0]["id"], made["id"])
        self.assertEqual(self.get(f"/api/app/world?id={made['id']}")["scenario"]["time"]["years"], 4000)
        code, error = self.status_of(self.post, "/api/app/open", {"id": made["id"]})
        self.assertEqual(code, 400)
        code, _ = self.status_of(self.post, "/api/app/create", {"name": "Bad", "scenario": bad})
        self.assertEqual(code, 400)

        # built from a stand-in example (the fixture world), then opened in the viewer
        job = _wait(self.lib.build(made["id"], self.example))
        self.assertEqual(self.get(f"/api/app/job?id={job.id}")["state"], "done")
        self.assertEqual(self.post("/api/app/open", {"id": made["id"]}), {"world": made["id"], "open": True})
        world = self.get("/api/world")
        self.assertEqual(world["library"], made["id"])
        self.assertIn("year", self.get("/api/history/status"))
        code, error = self.status_of(self.post, "/api/app/history_save", {})
        self.assertEqual(code, 400)                                   # (no years played yet)
        self.post("/api/history/control", {"action": "step", "years": 30})
        for _ in range(300):
            state = self.get("/api/history/status")
            if state["year"] >= 30 and not state["playing"]:
                break
            time.sleep(0.1)
        saved = self.post("/api/app/history_save", {"name": "Thirty years"})
        self.assertEqual((saved["name"], saved["year"]), ("Thirty years", 30))
        self.assertEqual(self.get(f"/api/app/histories?id={made['id']}")["histories"][0]["id"], saved["id"])
        self.post("/api/app/history_save", {"auto": True})                  # (an automatic save replaces the last one)
        self.post("/api/app/history_save", {"auto": True})
        names = [h["name"] for h in self.get(f"/api/app/histories?id={made['id']}")["histories"]]
        self.assertEqual(sorted(names), ["Autosave", "Thirty years"])
        self.post("/api/history/control", {"action": "reset"})
        self.assertEqual(self.get("/api/history/status")["year"], 0)
        self.assertEqual(self.post("/api/app/history_load", {"history": saved["id"]})["year"], 30)
        self.post("/api/app/history_delete", {"history": saved["id"]})
        for left in self.get(f"/api/app/histories?id={made['id']}")["histories"]:
            self.post("/api/app/history_delete", {"history": left["id"]})
        self.assertEqual(self.get(f"/api/app/histories?id={made['id']}")["histories"], [])
        self.post("/api/app/close", {})
        self.assertEqual(self.status_of(self.get, "/api/world")[0], 409)
        self.assertEqual(self.post("/api/app/delete", {"id": made["id"]}), {"deleted": made["id"]})

    def test_commands_only_from_the_app(self):
        req = urllib.request.Request(self.base + "/api/app/create", b'{"name": "x"}', method="POST",
                                     headers={"Content-Type": "application/json"})
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(req)
        self.assertEqual(caught.exception.code, 403)


class SavedHistories(unittest.TestCase):
    def test_saves_are_signed_by_the_library(self):
        with tempfile.TemporaryDirectory() as home:
            lib = L.Library(Path(home))
            w = lib.create("Saves", settings.new_world(), "earthlike")
            meta = lib.save_history(w["id"], b"some history", "First", 120)
            self.assertEqual([m["id"] for m in lib.histories(w["id"])], [meta["id"]])
            self.assertEqual(lib.history_blob(w["id"], meta["id"]), b"some history")
            f = lib.folder(w["id"]) / "histories" / f"{meta['id']}.hist"
            data = bytearray(f.read_bytes())
            data[-1] ^= 1                                          # (altered)
            f.write_bytes(bytes(data))
            with self.assertRaises(L.LibraryError):
                lib.history_blob(w["id"], meta["id"])
            forged = lib.folder(w["id"]) / "histories" / "abcdef0123.hist"
            forged.write_bytes(b"x" * 80)                          # (put there by hand)
            with self.assertRaises(L.LibraryError):
                lib.history_blob(w["id"], "abcdef0123")
            lib.delete_history(w["id"], meta["id"])
            self.assertEqual(lib.histories(w["id"]), [])
            for bad in ("../x", "", "zz"):
                with self.assertRaises(L.LibraryError):
                    lib.history_blob(w["id"], bad)


class Previews(unittest.TestCase):
    def test_key_follows_the_planet_only(self):
        from histsim import preview
        a = {"seed": 1, "continents": 0.3, "time_myr": 300, "history_cells": 20000, "detail_cells": 640000,
             "sim_cells": 160000}
        self.assertEqual(preview.key_of(a), preview.key_of({**a, "detail_cells": 480000}))     # (detail is the preview's own)
        self.assertNotEqual(preview.key_of(a), preview.key_of({**a, "seed": 2}))
        self.assertNotEqual(preview.key_of(a), preview.key_of({**a, "tilt_deg": 40}))
        self.assertEqual(preview.key_of(a), preview.key_of({**a, "water": None}))

    def test_the_picture_is_a_png_of_the_land(self):
        import struct
        import zlib
        import numpy as np
        from histsim import preview
        z = np.full((8, 16), -3000, np.int16)
        z[2:6, 4:10] = 1200
        water = np.where(z < 0, 1, 0).astype(np.uint8)
        png = preview.picture(z, water)
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        w, h = struct.unpack(">II", png[16:24])
        self.assertEqual((w, h), (16, 8))
        i = png.index(b"IDAT")
        raw = zlib.decompress(png[i + 4:png.index(b"IEND") - 8])
        rows = [raw[k * (3 * w + 1) + 1:(k + 1) * (3 * w + 1)] for k in range(h)]
        sea, land = rows[0][:3], rows[3][3 * 6:3 * 6 + 3]
        self.assertGreater(sea[2], sea[0])                         # (the sea is blue)
        self.assertGreater(land[1], land[2])                       # (the land is not)

    def test_the_cache_serves_a_kept_picture_at_once(self):
        from histsim import preview
        with tempfile.TemporaryDirectory() as home:
            lib = L.Library(Path(home))
            build = {"seed": 5, "continents": 0.3, "time_myr": 300, "history_cells": 20000}
            key = preview.key_of(build)
            (lib.previews.folder / f"{key}.png").write_bytes(b"png")
            (lib.previews.folder / f"{key}.json").write_text('{"land_share": 0.3}', encoding="utf-8")
            status = lib.previews.start(build).status()
            self.assertEqual((status["state"], status["facts"]), ("done", {"land_share": 0.3}))
            self.assertEqual(lib.previews.image(key), b"png")
            self.assertIsNone(lib.previews.image("../x"))

    @unittest.skipUnless(os.environ.get("HISTSIM_SLOW"), "builds a preview with the exporter (about 40 s)")
    def test_a_real_preview(self):
        with tempfile.TemporaryDirectory() as home:
            lib = L.Library(Path(home))
            job = lib.previews.start({"seed": 4242, "continents": 0.3, "time_myr": 300, "history_cells": 20000})
            end = time.time() + 300
            while job.state == "running" and time.time() < end:
                time.sleep(0.2)
            self.assertEqual(job.state, "done", job.error)
            self.assertEqual(lib.previews.image(job.key)[:4], b"\x89PNG")
            self.assertEqual(list(lib.previews.folder.glob("work-*")), [])      # (its build files are gone)


class Location(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        base = Path(self.temp.name)
        self.patches = [unittest.mock.patch.object(L, "config_file", lambda: base / "config" / "config.json"),
                        unittest.mock.patch.object(L, "standard_home", lambda: base / "standard"),
                        unittest.mock.patch.dict(os.environ, {"HISTSIM_HOME": ""})]
        for patch in self.patches:
            patch.start()
        os.environ.pop("HISTSIM_HOME", None)
        self.base = base

    def tearDown(self):
        for patch in reversed(self.patches):
            patch.stop()
        try:
            self.temp.cleanup()
        except PermissionError:
            pass

    def test_the_usual_place_then_the_chosen_one(self):
        self.assertEqual(L.home(), self.base / "standard")
        lib = L.Library()
        a = lib.create("Kept", settings.new_world(), "earthlike")
        where = self.base / "elsewhere"
        got = lib.choose_home(str(where))                     # without moving: the new folder starts empty
        self.assertEqual(Path(got["path"]), where.resolve())
        self.assertEqual(lib.list(), [])
        self.assertEqual(L.home(), where.resolve())           # (remembered for the next start)
        lib.choose_home(str(self.base / "standard"))          # back, and the old world is there
        self.assertEqual([m["id"] for m in lib.list()], [a["id"]])
        self.assertNotIn("library", L.read_config())
        lib.choose_home(str(where), move=True)                # with moving: the worlds go along
        self.assertEqual([m["id"] for m in L.Library().list()], [a["id"]])
        self.assertFalse((self.base / "standard" / "worlds" / a["id"]).exists())

    def test_the_windows_settings_beside_the_program(self):
        program = self.base / "program"
        program.mkdir()
        file = program / "histsim-settings.json"
        file.write_text('{"portable": "data"}', encoding="utf-8")
        env = {"HISTSIM_SETTINGS": str(file), "HISTSIM_PROGRAM": str(program), "HISTSIM_COMPUTER": "here"}
        with unittest.mock.patch.dict(os.environ, env):
            self.assertEqual(L.home(), program / "data")
            lib = L.Library()
            lib.choose_home(str(self.base / "elsewhere"))      # this computer's own folder from now on
            self.assertEqual(L.home(), (self.base / "elsewhere").resolve())
            os.environ["HISTSIM_COMPUTER"] = "another"         # which another computer does not take over
            self.assertEqual(L.home(), self.base / "standard")
            os.environ["HISTSIM_COMPUTER"] = "here"
            lib.choose_home(str(program / "data"))             # inside the program's folder: for any computer
            self.assertEqual(json.loads(file.read_text(encoding="utf-8"))["portable"], "data")
        self.assertFalse(L.config_file().exists())

    def test_bad_folders_are_refused(self):
        lib = L.Library()
        for path in ("", "relative/folder", str(self.base / "standard" / "inner")):
            with self.assertRaises(L.LibraryError):
                lib.choose_home(path)
        with unittest.mock.patch.dict(os.environ, {"HISTSIM_HOME": str(self.base / "dev")}):
            self.assertEqual(L.home(), self.base / "dev")
            with self.assertRaises(L.LibraryError):
                lib.choose_home(str(self.base / "x"))

    def test_platform_places(self):
        unittest.mock.patch.stopall()
        with unittest.mock.patch.object(L.sys, "platform", "darwin"):
            self.assertEqual(L.standard_home(), Path.home() / "Library" / "Application Support" / "histsim")
        with unittest.mock.patch.object(L.sys, "platform", "linux"),                 unittest.mock.patch.dict(os.environ, {"XDG_DATA_HOME": "/data", "XDG_CONFIG_HOME": "/conf"}):
            self.assertEqual(L.standard_home(), Path("/data") / "histsim")
            self.assertEqual(L.config_file(), Path("/conf") / "histsim" / "config.json")
        self.patches = []


class CommandLine(unittest.TestCase):
    def test_serve_still_needs_a_scenario(self):
        from histsim.__main__ import main
        with self.assertRaises(SystemExit):
            main(["serve"])


if __name__ == "__main__":
    unittest.main()
