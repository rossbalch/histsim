"""The app's world library (docs/app-plan.md, Phase A4 and A5): each world a folder of its own, and building them.

A world folder (under `home()/worlds/<id>/`) holds:
- `world.json`: its name, when it was made, the planet preset it started from, the format version;
- `scenario.toml`: the whole scenario, which the command line runs too (`world.bundle` is "bundle", relative to the
  folder);
- `bundle/`: the built world (the exporter's files), once built. A build writes `bundle.new/` and swaps it in only when
  it is finished, so a world is never half built, and a bundle shared with another world (see `duplicate`) is never
  written to.

Where the library is (`home()`): HISTSIM_HOME when that is set (development and tests); else the folder the user chose
(`choose_home`, remembered in `config.json` in the app's settings folder); else the system's usual place for an app's
data: `%APPDATA%\\histsim` on Windows, `~/Library/Application Support/histsim` on macOS, `$XDG_DATA_HOME/histsim`
(normally `~/.local/share/histsim`) elsewhere.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import scenario as S
from .preview import Previews, key_of as preview_key

FORMAT = 1
BUNDLE = "bundle"


def standard_home() -> Path:
    """The system's usual place for this app's data."""
    if sys.platform == "win32":
        base = os.environ.get("APPDATA")
        return Path(base) / "histsim" if base else Path.home() / "AppData" / "Roaming" / "histsim"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "histsim"
    base = os.environ.get("XDG_DATA_HOME")
    return (Path(base) if base else Path.home() / ".local" / "share") / "histsim"


def config_file() -> Path:
    """Where the app keeps its own settings (the library's place among them): always in the usual place, so it is
    found wherever the library has gone."""
    if sys.platform in ("win32", "darwin"):
        return standard_home() / "config.json"
    base = os.environ.get("XDG_CONFIG_HOME")
    return (Path(base) if base else Path.home() / ".config") / "histsim" / "config.json"


def read_config() -> dict:
    try:
        data = json.loads(config_file().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_config(data: dict) -> None:
    f = config_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".json.new")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(tmp, f)


def _program_settings() -> tuple[Path, Path, str, dict] | None:
    """The settings the desktop window keeps beside itself (desktop/src-tauri/src/data.rs), when it started us: the
    file, the program's folder, this computer's ID and what the file holds."""
    file = os.environ.get("HISTSIM_SETTINGS")
    if not file:
        return None
    try:
        data = json.loads(Path(file).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    return (Path(file), Path(os.environ.get("HISTSIM_PROGRAM") or Path(file).parent),
            os.environ.get("HISTSIM_COMPUTER", ""), data if isinstance(data, dict) else {})


def remember_home(target: Path) -> None:
    """Keep the library's place for the next start."""
    standard = target == standard_home().resolve()
    window = _program_settings()
    if window is None:
        config = read_config()
        if standard:
            config.pop("library", None)
        else:
            config["library"] = str(target)
        write_config(config)
        return
    file, program, computer, data = window
    if target.is_relative_to(program.resolve()):      # (with the program: for any computer it is carried to)
        data["portable"] = target.relative_to(program.resolve()).as_posix()
    else:
        data.pop("portable", None)
        data.setdefault("computers", {})[computer] = {"library": "" if standard else str(target)}
    tmp = file.with_suffix(".json.new")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(tmp, file)


def home() -> Path:
    given = os.environ.get("HISTSIM_HOME")
    if given:
        return Path(given)
    window = _program_settings()
    if window is not None:
        _, program, computer, data = window
        if data.get("portable"):
            return program / data["portable"]
        chosen = data.get("computers", {}).get(computer, {}).get("library")
        return Path(chosen) if chosen else standard_home()
    chosen = read_config().get("library")
    if isinstance(chosen, str) and chosen and Path(chosen).is_absolute():
        return Path(chosen)
    return standard_home()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40]
    return s or "world"


class LibraryError(Exception):
    """A request the library cannot meet, said plainly."""


class Library:
    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root is not None else home()
        self.worlds = self.root / "worlds"
        self.worlds.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.jobs: dict[str, "Build"] = {}
        self.previews = Previews(self.root, node_command)

    # ── where it is ──
    def location(self) -> dict:
        return {"path": str(self.root), "standard": str(standard_home()),
                "fixed": bool(os.environ.get("HISTSIM_HOME")),     # (set for development: not to be changed here)
                "free_gb": round(shutil.disk_usage(self.root).free / 2**30, 1)}

    def choose_home(self, path: str, move: bool = False) -> dict:
        """Keep the library in another folder from now on (remembered for the next start). With `move`, the worlds
        go with it; without, the worlds already there are used (or it starts empty), and the old ones stay put."""
        if os.environ.get("HISTSIM_HOME"):
            raise LibraryError("the library's folder is fixed by HISTSIM_HOME")
        target = Path(str(path or "")).expanduser()
        if not str(path or "").strip() or not target.is_absolute():
            raise LibraryError("give the whole path of a folder")
        target = target.resolve()
        here = self.root.resolve()
        if target == here:
            return self.location()
        if target.is_relative_to(here) or here.is_relative_to(target / "worlds"):
            raise LibraryError("the new folder cannot be inside the old one")
        with self.lock:
            if any(j.state == "running" for j in self.jobs.values()):
                raise LibraryError("wait for the build to finish")
            try:
                (target / "worlds").mkdir(parents=True, exist_ok=True)
                probe = target / ".histsim-write-test"
                probe.write_text("ok", encoding="utf-8")
                probe.unlink()
            except OSError as error:
                raise LibraryError(f"cannot use that folder: {error.strerror or error}") from error
            if move:
                clashes = [f.name for f in self.worlds.iterdir() if (target / "worlds" / f.name).exists()]
                if clashes:
                    raise LibraryError(f"the new folder already has worlds named {', '.join(clashes[:3])}")
                for f in list(self.worlds.iterdir()):
                    shutil.move(str(f), str(target / "worlds" / f.name))
            remember_home(target)
            self.previews.cancel_all()
            self.root, self.worlds = target, target / "worlds"
            self.jobs = {}
            self.previews = Previews(self.root, node_command)
        return self.location()

    # ── reading ──
    def folder(self, wid: str) -> Path:
        if not re.fullmatch(r"[a-z0-9-]{1,60}", wid or ""):
            raise LibraryError("no such world")
        f = self.worlds / wid
        if not (f / "world.json").exists():
            raise LibraryError("no such world")
        return f

    def meta(self, wid: str) -> dict:
        f = self.folder(wid)
        meta = json.loads((f / "world.json").read_text(encoding="utf-8"))
        built = (f / BUNDLE / "manifest.json").exists()
        job = self._job_of(wid)
        state = "building" if job and job.state == "running" else "ready" if built else "unbuilt"
        stale = []
        if built:
            try:
                manifest = json.loads((f / BUNDLE / "manifest.json").read_text(encoding="utf-8"))
                stale = S.differences(self.scenario(wid), manifest.get("generator", {}))
                stale += self._planet_differences(self.scenario(wid), manifest.get("generator", {}))
            except (S.ScenarioError, OSError, ValueError):
                stale = ["the scenario cannot be read"]
        return {**meta, "id": wid, "state": state, "stale": stale, "job": job.id if job else None,
                "thumbnail": (f / "thumbnail.png").exists()}

    @staticmethod
    def _planet_differences(sc: S.Scenario, generator: dict) -> list[str]:
        options = generator.get("planet_options") or {}
        out = []
        for key in S.PLANET_BUILD:
            if sc.build.get(key) != options.get(key) and not (sc.build.get(key) is None and options.get(key) is None):
                out.append(f"world.build.{key} is {sc.build.get(key)}, but the world was built with {options.get(key)}")
        return out

    def list(self) -> list[dict]:
        out = []
        for f in sorted(self.worlds.iterdir()):
            if (f / "world.json").exists():
                try:
                    out.append(self.meta(f.name))
                except (LibraryError, OSError, ValueError):
                    continue
        return sorted(out, key=lambda m: m.get("created", ""), reverse=True)

    def data(self, wid: str) -> dict:
        """The world's scenario as plain data (for the app's forms)."""
        return S.read(self.folder(wid) / "scenario.toml")

    def scenario(self, wid: str) -> S.Scenario:
        f = self.folder(wid)
        return S.from_dict(S.read(f / "scenario.toml"), f / "scenario.toml", base=f)

    def thumbnail(self, wid: str) -> bytes | None:
        f = self.folder(wid) / "thumbnail.png"
        return f.read_bytes() if f.exists() else None

    # ── changing ──
    def create(self, name: str, data: dict, planet: str | None = None) -> dict:
        name = (name or "").strip() or "New world"
        data = self._checked(data)
        with self.lock:
            wid = _slug(name)
            n = 2
            while (self.worlds / wid).exists():
                wid, n = f"{_slug(name)}-{n}", n + 1
            f = self.worlds / wid
            f.mkdir(parents=True)
            self._write_scenario(f, data, name)
            (f / "world.json").write_text(json.dumps({"format": FORMAT, "name": name, "created": _now(),
                                                      "planet": planet}, indent=1), encoding="utf-8")
            try:                                                 # (the planet's preview, if one was made, is its picture)
                image = self.previews.image(preview_key(S.from_dict(data, base=f).build))
                if image:
                    (f / "thumbnail.png").write_bytes(image)
            except (S.ScenarioError, OSError):
                pass
        return self.meta(wid)

    def _checked(self, data: dict) -> dict:
        if not isinstance(data, dict):
            raise LibraryError("a scenario is a table of sections")
        data = json.loads(json.dumps(data))                      # (a copy, plain)
        data.setdefault("world", {})["bundle"] = BUNDLE
        S.from_dict(data, base=self.worlds / "check")            # (raises ScenarioError with the reason)
        return data

    def _write_scenario(self, f: Path, data: dict, name: str):
        text = S.dumps(data, f"{name}: made with the histsim app. The command line runs it too:\n"
                             f"python -m histsim serve \"{f / 'scenario.toml'}\"")
        tmp = f / "scenario.toml.new"
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, f / "scenario.toml")

    def update(self, wid: str, data: dict) -> dict:
        f = self.folder(wid)
        data = self._checked(data)
        with self.lock:
            self._write_scenario(f, data, self.meta(wid)["name"])
        return self.meta(wid)

    def rename(self, wid: str, name: str) -> dict:
        name = (name or "").strip()
        if not name:
            raise LibraryError("a world needs a name")
        f = self.folder(wid)
        with self.lock:
            meta = json.loads((f / "world.json").read_text(encoding="utf-8"))
            meta["name"] = name
            (f / "world.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
        return self.meta(wid)

    def duplicate(self, wid: str, name: str | None = None) -> dict:
        """A copy of a world: the same planet (its built files shared by hard links where the disk allows, else
        copied) and the same scenario, to run another history on."""
        src = self.folder(wid)
        meta = self.meta(wid)
        if meta["state"] == "building":
            raise LibraryError("wait for the build to finish")
        new = self.create(name or f"{meta['name']} (copy)", self.data(wid), meta.get("planet"))
        if (src / BUNDLE / "manifest.json").exists():
            _link_tree(src / BUNDLE, self.worlds / new["id"] / BUNDLE)
        for extra in ("thumbnail.png",):
            if (src / extra).exists():
                shutil.copy2(src / extra, self.worlds / new["id"] / extra)
        return self.meta(new["id"])

    # ── saved histories ──
    # A history is saved by the engine as pickled bytes, and only bytes this library signed are ever resumed (a file
    # put in the folder, or sent from elsewhere, is refused): the signing key is made once and kept in the library.
    def _key(self) -> bytes:
        f = self.root / "key"
        with self.lock:
            if not f.exists():
                f.write_bytes(os.urandom(32))
            return f.read_bytes()

    def _histories(self, wid: str) -> Path:
        return self.folder(wid) / "histories"

    def save_history(self, wid: str, blob: bytes, name: str, year: int) -> dict:
        folder = self._histories(wid)
        with self.lock:
            folder.mkdir(exist_ok=True)
            hid = uuid.uuid4().hex[:10]
            signed = hmac.new(self._key(), blob, hashlib.sha256).digest() + blob
            tmp = folder / f"{hid}.hist.new"
            tmp.write_bytes(signed)
            os.replace(tmp, folder / f"{hid}.hist")
            meta = {"id": hid, "name": (name or "").strip() or f"Year {year}", "year": int(year), "saved": _now(),
                    "mb": round(len(signed) / 2**20, 1)}
            (folder / f"{hid}.json").write_text(json.dumps(meta), encoding="utf-8")
        return meta

    def histories(self, wid: str) -> list[dict]:
        out = []
        for f in self._histories(wid).glob("*.json"):
            try:
                out.append(json.loads(f.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue
        return sorted(out, key=lambda m: m.get("saved", ""), reverse=True)

    def history_blob(self, wid: str, hid: str) -> bytes:
        if not re.fullmatch(r"[0-9a-f]{10}", hid or ""):
            raise LibraryError("no such saved history")
        f = self._histories(wid) / f"{hid}.hist"
        try:
            signed = f.read_bytes()
        except OSError:
            raise LibraryError("no such saved history") from None
        mac, blob = signed[:32], signed[32:]
        if not hmac.compare_digest(mac, hmac.new(self._key(), blob, hashlib.sha256).digest()):
            raise LibraryError("this saved history was not made by this library, so it is not opened")
        return blob

    def delete_history(self, wid: str, hid: str) -> None:
        if not re.fullmatch(r"[0-9a-f]{10}", hid or ""):
            raise LibraryError("no such saved history")
        for ext in ("hist", "json"):
            (self._histories(wid) / f"{hid}.{ext}").unlink(missing_ok=True)

    def delete(self, wid: str) -> None:
        f = self.folder(wid)
        job = self._job_of(wid)
        if job and job.state == "running":
            job.cancel()
            job.thread.join(timeout=30)
        with self.lock:
            _remove(f)

    # ── building ──
    def _job_of(self, wid: str):
        jobs = [j for j in self.jobs.values() if j.world == wid]
        return jobs[-1] if jobs else None

    def build(self, wid: str, example: Path | None = None) -> "Build":
        """Start building a world's planet (a Build job). `example`: an example world built with exactly these
        settings, linked in rather than built again."""
        f = self.folder(wid)
        with self.lock:
            job = self._job_of(wid)
            if job and job.state == "running":
                return job
            if any(j.state == "running" for j in self.jobs.values()):
                raise LibraryError("another world is being built: wait for it, or cancel it")
            self.previews.cancel_all()                       # (previews give way to a build)
            job = Build(self, wid, f, self.scenario(wid), example)
            self.jobs[job.id] = job
            job.start()
            return job

    def job(self, jid: str) -> "Build":
        job = self.jobs.get(jid)
        if job is None:
            raise LibraryError("no such build")
        return job

    def example_for(self, wid: str) -> Path | None:
        """The example world (in the histsim folder's worlds/) built with exactly this world's planet settings, if
        the world still has its planet preset's settings and that example is there: linked in, not built again."""
        from .settings import PLANETS, planet_build
        meta = json.loads((self.folder(wid) / "world.json").read_text(encoding="utf-8"))
        preset = next((p for p in PLANETS if p["id"] == meta.get("planet")), None)
        if preset is None:
            return None
        if self.scenario(wid).build != S.from_dict({"world": {"bundle": "x", "build": planet_build(preset["id"])},
                                                    "species": [{"id": "a", "sounds": "p t k a i",
                                                                 **{r: [0, 1, 2, 3] for r in S.RANGES}}]}).build:
            return None
        folder = S.ROOT / "worlds" / preset["world"]
        return folder if (folder / "manifest.json").exists() else None


def system_memory_mb() -> int | None:
    """The computer's memory in MB (None if it cannot be told)."""
    try:
        if sys.platform == "win32":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                            ("free", ctypes.c_ulonglong), ("pt", ctypes.c_ulonglong), ("pf", ctypes.c_ulonglong),
                            ("vt", ctypes.c_ulonglong), ("vf", ctypes.c_ulonglong), ("ve", ctypes.c_ulonglong)]
            s = Status(); s.length = ctypes.sizeof(Status)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
            return int(s.total // 2**20)
        if sys.platform == "darwin":
            return int(subprocess.check_output(["sysctl", "-n", "hw.memsize"]).strip()) // 2**20
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                return int(line.split()[1]) // 1024
    except Exception:
        pass
    return None


def _remove(folder: Path) -> None:
    """Delete a folder, giving a world just closed time to let go of its files (Windows holds a file that is still
    mapped until its owner is collected)."""
    import gc
    for attempt in range(6):
        gc.collect()
        try:
            shutil.rmtree(folder)
            return
        except PermissionError:
            time.sleep(0.3 * (attempt + 1))
    raise LibraryError("some of the world's files are in use by another program: close it and try again")


def _link_tree(src: Path, dst: Path):
    dst.mkdir(parents=True, exist_ok=True)
    for p in src.iterdir():
        if p.is_dir():
            _link_tree(p, dst / p.name)
            continue
        try:
            os.link(p, dst / p.name)
        except OSError:
            shutil.copy2(p, dst / p.name)


# ── a build ──────────────────────────────────────────────────────────────────────────────────────────────────────────

# Each stage's share of a build's time (measured on a 40,000-cell world; the estimate of time left follows the pace of
# the stages done so far).
STAGES = {"history": 0.14, "finish": 0.33, "picture": 0.02, "cells": 0.01, "climate and farming parts": 0.01,
          "climate states": 0.43, "food capacity": 0.05, "rivers": 0.002, "tectonics": 0.001, "deposits": 0.001,
          "gems, stone, reach and host rock": 0.002, "deposit size": 0.004, "rasters": 0.002, "write": 0.01}
STAGE_NAMES = {"history": "Drifting the plates", "finish": "Shaping the land", "picture": "Painting the surface",
               "cells": "Laying out places", "climate and farming parts": "Working out the climate",
               "climate states": "Working out warmer and colder climates", "food capacity": "Working out what land feeds",
               "rivers": "Tracing rivers", "tectonics": "Recording the plates", "deposits": "Placing ores and stone",
               "gems, stone, reach and host rock": "Placing gems and stone", "deposit size": "Sizing deposits",
               "rasters": "Drawing maps", "write": "Saving the world"}
_LAP = re.compile(r"^\[\s*([\d.]+) s\] ([^:(]+?)(?: \([^)]*\))?: ([\d.]+) s")
NODE_MEMORY_MB = 16000


def node_program() -> str:
    """The Node to run: HISTSIM_NODE, else the one packed beside histsim (tools/package_engine.py), else the system's."""
    packed = S.ROOT.parent / "node" / "node.exe"
    return os.environ.get("HISTSIM_NODE") or (str(packed) if packed.is_file() else "node")


def node_command() -> list[str]:
    return [node_program(), f"--max-old-space-size={NODE_MEMORY_MB}"]


class Build:
    """One planet build: the exporter as a child process, its progress read from the line it prints as each stage
    ends."""

    def __init__(self, library: Library, wid: str, folder: Path, sc: S.Scenario, example: Path | None):
        self.id = uuid.uuid4().hex[:12]
        self.library, self.world, self.folder, self.scenario, self.example = library, wid, folder, sc, example
        self.state = "running"          # running, done, failed, cancelled
        self.stage, self.done_stages, self.error = None, {}, None
        self.started, self.ended = time.time(), None
        self.log: list[str] = []
        self.process: subprocess.Popen | None = None
        self.thread = threading.Thread(target=self._run, daemon=True, name=f"build {wid}")
        self._cancelled = False

    def start(self):
        self.thread.start()

    def cancel(self):
        self._cancelled = True
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()

    def command(self, out: Path) -> list[str]:
        from .__main__ import CLIMATE_OPTIONS, OPTIONS
        command = node_command() + [str(S.ROOT / "exporter" / "export-world.mjs"), "--out", str(out),
                                    "--name", self.world]
        for key, option in OPTIONS.items():
            command += [option, str(self.scenario.build[key])]
        for key, option in CLIMATE_OPTIONS.items():
            if key in self.scenario.build:
                command += [option, str(self.scenario.build[key])]
        return command

    def _run(self):
        new, old = self.folder / (BUNDLE + ".new"), self.folder / (BUNDLE + ".old")
        try:
            for f in (new, old):
                if f.exists():
                    shutil.rmtree(f)
            if self.example is not None:
                self.stage = "copy"
                _link_tree(self.example, new)
            else:
                self.process = subprocess.Popen(self.command(new), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                                text=True, encoding="utf-8", errors="replace", bufsize=1,
                                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                for line in self.process.stdout:
                    self._read(line.rstrip())
                code = self.process.wait()
                if self._cancelled:
                    raise _Cancelled()
                if code != 0 or not (new / "manifest.json").exists():
                    raise RuntimeError(self._reason(code))
            with self.library.lock:
                if (self.folder / BUNDLE).exists():
                    os.replace(self.folder / BUNDLE, old)
                os.replace(new, self.folder / BUNDLE)
                if old.exists():
                    shutil.rmtree(old, ignore_errors=True)
            self._thumbnail()
            self.state = "done"
        except _Cancelled:
            self.state = "cancelled"
        except Exception as error:                     # (any failure is reported to the app, never raised)
            self.state, self.error = "failed", str(error) or type(error).__name__
        finally:
            self.ended = time.time()
            if self.state != "done" and new.exists():
                shutil.rmtree(new, ignore_errors=True)

    def _thumbnail(self):
        """The picture of the built world that the library shows (nothing is lost if it cannot be made)."""
        try:
            from .bundle import Bundle
            from .preview import thumbnail
            bundle = Bundle(self.folder / BUNDLE)
            (self.folder / "thumbnail.png").write_bytes(thumbnail(bundle))
        except Exception:
            pass

    def _read(self, line: str):
        self.log = (self.log + [line])[-200:]
        m = _LAP.match(line)
        if m:
            name = m.group(2).strip()
            self.done_stages[name] = float(m.group(3))
            self.stage = name

    def _reason(self, code) -> str:
        text = "\n".join(self.log[-40:])
        if "heap out of memory" in text or "Allocation failed" in text:
            return "The computer ran out of memory building this world. Try fewer detail cells."
        fails = [l for l in self.log if l.startswith("export-world:") or "Error" in l]
        if isinstance(code, int) and code != 0 and fails:
            return f"The build failed: {fails[-1]}"
        return f"The build stopped (exit code {code})."

    def status(self) -> dict:
        now = (self.ended or time.time()) - self.started
        if self.state == "done":
            fraction = 1.0
        elif self.example is not None:
            fraction = 0.5
        else:
            done = sum(STAGES.get(_stage_key(n), 0.0) for n in self.done_stages)
            nxt = next((k for k in STAGES if k not in {_stage_key(n) for n in self.done_stages}), None)
            elapsed_stages = sum(self.done_stages.values())
            pace = elapsed_stages / done if done > 0 else None          # seconds per unit of weight, so far
            inside = 0.0
            if nxt is not None and pace:
                inside = min(STAGES[nxt] * 0.95, max(0.0, now - elapsed_stages) / pace)
            fraction = min(0.99, done + inside)
        left = None
        if self.state == "running" and fraction > 0.05:
            left = max(0.0, now / fraction - now)
        current = None if self.state != "running" else _next_stage(self.done_stages)
        return {"id": self.id, "world": self.world, "state": self.state, "fraction": round(fraction, 3),
                "stage": STAGE_NAMES.get(current, current) if current else None, "seconds": round(now, 1),
                "left": None if left is None else round(left), "error": self.error}


def _stage_key(name: str) -> str:
    for key in STAGES:
        if name == key or name.startswith(key + " ") or name.startswith(key + "("):
            return key
    return name


def _next_stage(done: dict) -> str | None:
    seen = {_stage_key(n) for n in done}
    return next((k for k in STAGES if k not in seen), None)


class _Cancelled(Exception):
    pass
