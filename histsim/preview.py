"""Planet previews (docs/app-plan.md, A6): a quick, light build of a planet, drawn as a picture of its land and sea, so a
planet can be chosen before the full build.

A preview is the real planet at less detail: the same plates (so the same coasts and mountains), a coarse finish and no
warmer or colder climate variants. It takes about half a full build's time (35 s against 70 s) and holds the plate stage,
which cannot be made faster without changing the planet. Pictures are cached by the planet's settings (`key`), and only
the picture and a few numbers are kept; the build's files are deleted at once.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import threading
import time
import uuid
import zlib
from pathlib import Path

import numpy as np

from . import scenario as S

DETAIL = {"detail_cells": 10000, "sim_cells": 5000}      # (the plate mesh, history_cells, stays as asked: it shapes the land)
KEEP = 60                                                 # pictures kept
_KEYS = ("seed", "continents", "time_myr", "history_cells", *S.CLIMATE_BUILD, *S.PLANET_BUILD)

# each stage's share of a preview's time (measured)
STAGES = {"history": 0.50, "finish": 0.42, "picture": 0.02, "climate and farming parts": 0.01, "food capacity": 0.02,
          "write": 0.01}


def settings_of(build: dict) -> dict:
    """The settings of a planet that make its preview: those that shape the land, climate and size."""
    return {k: build[k] for k in _KEYS if build.get(k) is not None}


def key_of(build: dict) -> str:
    return hashlib.sha1(json.dumps(settings_of(build), sort_keys=True).encode()).hexdigest()[:16]


# ── the picture ──

def _png(rgb: np.ndarray) -> bytes:
    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[y].tobytes() for y in range(h))

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


_LAND = [(0, (86, 130, 70)), (300, (140, 160, 80)), (900, (170, 150, 90)), (1800, (140, 115, 90)),
         (3000, (170, 160, 150)), (4500, (245, 245, 250))]
_SEA = [(-9000, (14, 30, 70)), (-4000, (28, 60, 120)), (-1000, (50, 100, 160)), (0, (95, 150, 200))]


def _ramp(value: np.ndarray, stops) -> np.ndarray:
    xs = np.array([s[0] for s in stops], float)
    return np.stack([np.interp(value, xs, [s[1][c] for s in stops]) for c in range(3)], axis=-1)


def picture(elevation: np.ndarray, water: np.ndarray) -> bytes:
    """The land and sea as a flat map: seas by depth, land by height, lakes pale, with the relief shaded from the
    north-west."""
    z = elevation.astype(np.float32)
    land = np.where((water == 0)[..., None], _ramp(np.maximum(z, 0), _LAND), _ramp(np.minimum(z, 0), _SEA))
    lake = (water == 2)[..., None]
    land = np.where(lake, np.array([150, 190, 225], float), land)
    dy, dx = np.gradient(np.where(water == 0, z, 0.0))
    shade = np.clip(1.0 + (dx - dy) / 4000.0, 0.7, 1.25)[..., None]
    out = np.where((water == 0)[..., None], land * shade, land)
    return _png(np.clip(out, 0, 255).astype(np.uint8))


def thumbnail(bundle) -> bytes:
    """A small picture of a built world (its raster thinned to about 512 wide)."""
    z, water = bundle["raster_elevation_m"], bundle["raster_water"]
    step = max(1, z.shape[1] // 512)
    return picture(z[::step, ::step], water[::step, ::step])


# ── a preview job ──

_LAP = re.compile(r"^\[\s*([\d.]+) s\] ([^:(]+?)(?: \([^)]*\))?: ([\d.]+) s")


class Previews:
    """The previews of a library: a folder of pictures, and the jobs that make them."""

    def __init__(self, root: Path, node_command):
        self.folder = Path(root) / "previews"
        self.folder.mkdir(parents=True, exist_ok=True)
        self.node_command = node_command
        self.lock = threading.RLock()
        self.jobs: dict[str, "Preview"] = {}
        self.limit = max(1, min(3, (os.cpu_count() or 2) // 2))

    def image(self, key: str) -> bytes | None:
        if not re.fullmatch(r"[0-9a-f]{16}", key or ""):
            return None
        f = self.folder / f"{key}.png"
        return f.read_bytes() if f.exists() else None

    def facts(self, key: str) -> dict | None:
        f = self.folder / f"{key}.json"
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def start(self, build: dict) -> "Preview":
        """A job for this planet's preview: the one running, or a finished one at once if its picture is kept."""
        settings = settings_of(build)
        key = key_of(build)
        with self.lock:
            same = next((j for j in self.jobs.values() if j.key == key and j.state in ("running", "done")), None)
            if same is not None and (same.state == "running" or self.image(key)):
                return same
            job = Preview(self, key, settings)
            if self.image(key):
                job.state = "done"
                job.ended = job.started
                job.facts = self.facts(key)
            else:
                if sum(1 for j in self.jobs.values() if j.state == "running") >= self.limit:
                    raise ValueError(f"{self.limit} previews are being made: wait for one to finish")
                job.start()
            self.jobs[job.id] = job
            return job

    def job(self, jid: str) -> "Preview":
        job = self.jobs.get(jid)
        if job is None:
            raise ValueError("no such preview")
        return job

    def running(self) -> list["Preview"]:
        return [j for j in self.jobs.values() if j.state == "running"]

    def cancel_all(self):
        for j in self.running():
            j.cancel()
        for j in self.running():
            j.thread.join(timeout=15)

    def trim(self):
        pictures = sorted(self.folder.glob("*.png"), key=lambda p: p.stat().st_mtime, reverse=True)
        for p in pictures[KEEP:]:
            p.unlink(missing_ok=True)
            p.with_suffix(".json").unlink(missing_ok=True)


class Preview:
    def __init__(self, owner: Previews, key: str, settings: dict):
        self.id = uuid.uuid4().hex[:12]
        self.owner, self.key, self.settings = owner, key, settings
        self.state = "running"          # running, done, failed, cancelled
        self.error, self.facts = None, None
        self.done_stages: dict[str, float] = {}
        self.started, self.ended = time.time(), None
        self.log: list[str] = []
        self.process = None
        self._cancelled = False
        self.thread = threading.Thread(target=self._run, daemon=True, name=f"preview {key}")

    def start(self):
        self.thread.start()

    def cancel(self):
        self._cancelled = True
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()

    def command(self, out: Path) -> list[str]:
        from .__main__ import CLIMATE_OPTIONS, OPTIONS
        s = {**S.BUILD_DEFAULTS, **DETAIL, **self.settings}
        command = self.owner.node_command() + [str(S.ROOT / "exporter" / "export-world.mjs"), "--out", str(out),
                                               "--name", f"preview-{self.key}", "--raster-width", "512",
                                               "--no-climate-states"]
        for k, option in OPTIONS.items():
            command += [option, str(s[k])]
        for k, option in CLIMATE_OPTIONS.items():
            if k in s:
                command += [option, str(s[k])]
        return command

    def _run(self):
        work = self.owner.folder / f"work-{self.id}"
        outcome = "failed"
        try:
            self.process = subprocess.Popen(self.command(work), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                            text=True, encoding="utf-8", errors="replace", bufsize=1,
                                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            for line in self.process.stdout:
                self.log = (self.log + [line.rstrip()])[-60:]
                m = _LAP.match(line)
                if m:
                    self.done_stages[m.group(2).strip()] = float(m.group(3))
            code = self.process.wait()
            if self._cancelled:
                outcome = "cancelled"
                return
            if code != 0 or not (work / "manifest.json").exists():
                bad = [l for l in self.log if l.startswith("export-world:")]
                raise RuntimeError(bad[-1] if bad else f"the preview stopped (exit code {code})")
            from .bundle import Bundle
            b = Bundle(work)
            picture_bytes = picture(b["raster_elevation_m"], b["raster_water"])
            planet = b.manifest.get("planet", {})
            land = float(b["area_km2"][b["land_cells"]].sum(dtype="float64"))
            facts = {"land_share": round(1 - float(planet.get("ocean_share", 0)), 3),
                     "highest_m": int(b["raster_elevation_m"].max()), "land_km2": land, "settings": self.settings}
            (self.owner.folder / f"{self.key}.json").write_text(json.dumps(facts), encoding="utf-8")
            (self.owner.folder / f"{self.key}.png").write_bytes(picture_bytes)
            self.facts = facts
            self.owner.trim()
            outcome = "done"
        except Exception as error:                     # (any failure is reported to the app)
            self.error = str(error) or type(error).__name__
        finally:
            b = None                                   # (its files closed, so that they can be deleted)
            shutil.rmtree(work, ignore_errors=True)
            self.ended = time.time()
            self.state = outcome                       # (last: a job is "done" only once its files are gone)

    def status(self) -> dict:
        now = (self.ended or time.time()) - self.started
        done = sum(w for n, w in STAGES.items() if any(d == n or d.startswith(n) for d in self.done_stages))
        fraction = 1.0 if self.state == "done" else min(0.97, max(done, min(0.95, now / 40)))
        return {"id": self.id, "key": self.key, "state": self.state, "fraction": round(fraction, 3),
                "seconds": round(now, 1), "error": self.error, "facts": self.facts,
                "image": f"/api/app/preview_image?key={self.key}" if self.state == "done" else None}
