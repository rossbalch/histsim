"""One run of history: the land's happenings, the peoples and their tongues stepped year by year, with the years
worth looking back at. Every change from outside the rules is a command in one queue, so a run is its scenario,
seed and commands; saved keyframes let it be taken back, or forked into a branch."""

from __future__ import annotations

import copy
import hashlib
import json
import pickle
import threading
import time
import zlib

import numpy as np

from ..bundle import Bundle
from ..scenario import Scenario
from . import rng
from .events import Events
from .magic import Magic
from .peoples import Peoples
from .settlements import Settlements
from .tongues import Tongues
from .trade import Trade
from .world import World

KEY_EVERY = 250             # years between saved keyframes: the most that going back has to replay
LONGEST = 3                 # a run may be played to this many times the scenario's length (memory)
MOST_BRANCHES = 6
CONTACTS_EVERY = 25         # how often the languages are told who trades with whom (they listen as often)
NEAR = float(np.cos(300 / 6371))        # within 300 km, as a dot product of unit vectors


class Simulation:
    def __init__(self, scenario: Scenario, bundle: Bundle, seed: int | None = None, world: World | None = None):
        self._build(scenario, scenario.time["seed"] if seed is None else int(seed), world or World(bundle))
        groups = self.peoples.found()
        self.tongues.found(groups, self.comm)
        self.record()
        self.keep()

    def _build(self, scenario: Scenario, seed: int, world: World):
        self.scenario, self.seed, self.world = scenario, seed, world
        self.species = [s["name"] for s in scenario.species]
        self.magic = Magic(world, scenario, seed)
        self.events = Events(world, scenario, seed, self.magic)
        self.peoples = Peoples(world, scenario, seed)
        self.tongues = Tongues(world, scenario, seed)
        self.settlements = Settlements(world, scenario, seed)
        self.trade = Trade(world, scenario, seed) if scenario.trade["enabled"] else None
        self.events.places, self.events.network = self.settlements, self.trade
        self.comm = np.full((len(self.species), world.size), -1, np.int32)
        self.year = 0
        self.commands: list[dict] = []
        self.frames: dict[int, dict] = {}
        self.keyframes: dict[int, bytes] = {}
        self.broken: str | None = None

    # ── commands ──
    def command(self, command: dict) -> dict:
        """Queue a change from outside the rules. It takes effect in the step of its year, which must be to come."""
        command = dict(command)
        command.setdefault("year", self.year + 1)
        year = command["year"]
        if isinstance(year, bool) or not isinstance(year, int) or not self.year < year <= self.longest:
            raise ValueError(f"a command's year must be from {self.year + 1} to {self.longest}; to change the past, branch")
        command = self.events.validate(self.somewhere(command))
        command["year"] = year
        self.commands.append(command)
        return command

    def somewhere(self, command: dict) -> dict:
        """A command that names no place is given a likely one: the likelier the land, and the more people near
        (someone forcing a happening wants to see what it does), the oftener."""
        if self.placed(command):
            return command
        self.events.check({**command, "row": 0})                       # refuse the rest of it first
        sites = self.events.sites(command["type"])
        if not sites:
            raise ValueError(f"nowhere is likely for that on this world: pick a place")
        people = self.peoples.pop.sum(axis=0)
        xyz = self.world.xyz
        near = np.array([people[xyz @ xyz[s["row"]] > NEAR].sum() for s in sites])
        weights = np.cumsum([s["weight"] for s in sites] * (near + 1.0))
        draw = rng.uniform(self.seed, "command", int(command.get("year", 0)), [len(self.commands)])[0]
        return {**command, "row": sites[min(int(np.searchsorted(weights, draw * weights[-1], "right")), len(sites) - 1)]["row"]}

    @staticmethod
    def placed(command: dict) -> bool:
        return any(key in command for key in ("row", "lat", "lon", "settlement"))

    @property
    def longest(self) -> int:
        return LONGEST * self.scenario.time["years"]

    # ── time ──
    def step(self):
        if self.broken:
            raise RuntimeError(f"this history stopped part way through year {self.year}: {self.broken}")
        year = self.year + 1
        try:
            self.magic.step(year, self.peoples)
            conditions = self.events.step(year, self.peoples, [dict(c) for c in self.commands if c["year"] == year])
            conditions.standing = self.magic.species_factor()
            self.peoples.step(year, self.comm, conditions)
            self.events.after(year, self.peoples)
            self.settlements.step(year, self.peoples, self.comm, self.tongues)
            if self.trade:
                self.trade.step(year, self.settlements, self.peoples)
                if year % CONTACTS_EVERY == 0:
                    self.tongues.set_contacts(self.trade.contacts(self.comm))
            self.tongues.step(year, self.peoples.pop, self.comm)
            self.year = year
            if year % self.scenario.time["snapshot_every"] == 0:
                self.record()
            if year % KEY_EVERY == 0:
                self.keep()
        except Exception as error:
            self.year, self.broken = year, f"{type(error).__name__}: {error}"
            raise

    def run(self, years: int):
        for _ in range(years):
            self.step()

    # ── going back ──
    def pack(self) -> bytes:
        """Everything that changes, as it is now."""
        state = {"year": self.year, "comm": self.comm.copy(), "peoples": self.peoples.state(),
                 "tongues": self.tongues.state(), "magic": self.magic.state(), "events": self.events.state(),
                 "settlements": self.settlements.state(), "trade": self.trade.state() if self.trade else None}
        return zlib.compress(pickle.dumps(state, pickle.HIGHEST_PROTOCOL), 1)

    def keep(self):
        self.keyframes[self.year] = self.pack()

    def _restore(self, saved: bytes):
        """Become what was packed. (Only bytes this process made are ever unpickled.)"""
        state = pickle.loads(zlib.decompress(saved))
        self.year = state["year"]
        self.comm = state["comm"]
        self.peoples.load(state["peoples"])
        self.tongues.load(state["tongues"])
        self.magic.load(state["magic"])
        self.events.load(state["events"])
        self.settlements.load(state["settlements"])
        if self.trade:
            self.trade.load(state["trade"])
        self.broken = None

    def fork(self, year: int, progress=None) -> "Simulation":
        """A new run, identical to this one up to the end of `year`, with only the commands of those years."""
        if not 0 <= year <= self.year:
            raise ValueError(f"that history has years 0 to {self.year}")
        if self.broken and year >= self.year:
            raise ValueError("that year was never finished")
        other = object.__new__(Simulation)
        other._build(self.scenario, self.seed, self.world)
        if year == self.year:                                    # the present needs no replaying
            start, saved = year, self.pack()
        else:
            start = max(y for y in self.keyframes if y <= year)
            saved = self.keyframes[start]
        other.keyframes = {y: k for y, k in self.keyframes.items() if y <= start}
        other.frames = {y: f for y, f in self.frames.items() if y <= start}        # (never altered once made)
        other.commands = [dict(c) for c in self.commands if c["year"] <= year]
        other._restore(saved)
        while other.year < year:
            other.step()
            if progress:
                progress(other.year, year)
        return other

    # ── reading ──
    def frame(self) -> dict:
        """The present, as the viewer and later comparisons read it."""
        pop = np.array(self.peoples.pop, np.float32)
        speakers = np.full(self.comm.shape, -1, np.int32)
        inhabited = self.comm >= 0
        speakers[inhabited] = self.tongues.language_of()[self.comm[inhabited]]
        people = pop.sum(axis=1, dtype=np.float64)
        farmers = (pop * self.peoples.farming).sum(axis=1, dtype=np.float64)
        # speakers are counted from this year's people: the tongues recount only now and then
        count = np.bincount(speakers[inhabited], weights=pop[inhabited]) if inhabited.any() else np.zeros(0)
        languages = [{**x, "speakers": int(round(count[x["id"]])) if x["id"] < len(count) else 0}
                     for x in self.tongues.languages()]
        return {
            "year": self.year, "pop": pop,
            "farming": _byte(self.peoples.farming),
            "language": speakers,
            "farmed_since": np.array(self.peoples.farmed_since, np.int32),
            "places": self.settlements.frame(),
            "routes": self.trade.frame() if self.trade else None,
            "magic": _byte(self.magic.strength),
            "strain": _byte(self.magic.strain),
            "summary": {
                "year": self.year, "people": [float(v) for v in people],
                "farming_share": float(farmers.sum() / max(people.sum(), 1.0)),
                "languages": languages,
                "hearths": len(self.peoples.hearths),
                "places": len(self.settlements.living_ids()),
            },
        }

    def record(self):
        self.frames[self.year] = self.frame()

    def digest(self) -> str:
        """A fingerprint of the present: equal runs give equal fingerprints."""
        h = hashlib.sha256()
        for array in (self.peoples.pop, self.peoples.farming, self.peoples.tech, self.peoples.farmed_since, self.comm):
            h.update(np.ascontiguousarray(array).tobytes())
        for language in self.tongues.languages():
            h.update(repr((language["id"], language["name"], self.tongues.words(language["id"]))).encode())
        for array in (self.settlements.frame()["id"], self.settlements.frame()["row"], self.settlements.frame()["size"]):
            h.update(np.ascontiguousarray(array).tobytes())
        if self.trade:
            for key in ("a", "b", "flow", "path"):
                h.update(np.ascontiguousarray(self.trade.frame()[key]).tobytes())
        if self.events.log:
            h.update(json.dumps(self.events.log, sort_keys=True).encode())
        if self.scenario.magic["enabled"]:
            h.update(np.ascontiguousarray(self.magic.strength).tobytes())
            h.update(np.ascontiguousarray(self.magic.strain).tobytes())
        return h.hexdigest()


def _byte(share) -> np.ndarray:
    return np.round(np.clip(share, 0, 1) * 255).astype(np.uint8)


class Runner:
    """Plays a history and its branches on a thread of its own. Everything that touches them holds `lock`."""

    def __init__(self, scenario: Scenario, bundle: Bundle):
        self.scenario, self.bundle = scenario, bundle
        self.lock = threading.RLock()
        self.wake = threading.Event()
        self.world: World | None = None
        self.seed = scenario.time["seed"]
        self.speed, self.rate = 0.0, 0.0
        self.generation = 0                       # counts every change of which history is shown
        self.stopped = False
        self._clear()
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _clear(self):
        self.branches: dict[int, dict] = {}       # id -> {"name", "parent", "forked", "simulation"}
        self.active = 0
        self.next_branch = 0
        self.playing, self.until, self.busy, self.error = False, 0, False, None
        self.job = None                           # a branch or a going back still to be made
        self.generation += 1

    @property
    def simulation(self) -> Simulation | None:
        branch = self.branches.get(self.active)
        return branch and branch["simulation"]

    def _add(self, simulation: Simulation, name: str, parent: int | None, forked: int) -> int:
        number = self.next_branch
        self.next_branch += 1
        self.branches[number] = {"name": name, "parent": parent, "forked": forked, "simulation": simulation}
        return number

    # ── commands ──
    def control(self, command: dict):
        action = command.get("action")

        def whole(key, default, low, high):
            value = command.get(key, default)
            if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
                raise ValueError(f"{key} must be a whole number from {low} to {high}")
            return value

        with self.lock:
            sim = self.simulation
            longest = LONGEST * self.scenario.time["years"]
            if action in ("play", "step"):
                if self.job:
                    raise ValueError("a branch is still being made")
                year = sim.year if sim else 0
                if sim and sim.broken:
                    raise ValueError("this history broke; go back, change branch or start again")
                if year >= longest:
                    raise ValueError(f"a history may run to year {longest}")
                if action == "step":
                    self.until = min(year + whole("years", 100, 1, 100000), longest)
                else:
                    end = self.scenario.time["years"]
                    self.until = min(end if year < end else year + end, longest)    # past its length, as long again
                self.playing, self.error = True, None
            elif action == "pause":
                self.playing = False
            elif action == "speed":
                self.speed = float(whole("years_a_second", 0, 0, 100000))
            elif action == "reset":
                self.seed = whole("seed", self.seed, 0, 2 ** 31 - 1)
                self._clear()
            elif action in ("trigger", "branch", "rewind"):
                sim = self._need()
                if self.job:
                    raise ValueError("a branch is still being made")
                if action == "trigger":
                    self._trigger(sim, command, whole("year", sim.year + 1, 1, longest))
                else:
                    year = whole("year", sim.year, 0, sim.year)
                    if action == "branch":
                        self._room()
                    self.playing = False
                    self.job = {"kind": action, "from": self.active, "year": year, "event": None}
            elif action == "switch":
                number = whole("branch", self.active, 0, 10 ** 9)
                if number not in self.branches or self.job:
                    raise ValueError("no such branch, or one is still being made")
                self.active, self.playing, self.error = number, False, None
                self.generation += 1
            elif action == "drop":
                number = whole("branch", self.active, 0, 10 ** 9)
                if number not in self.branches or len(self.branches) < 2 or self.job:
                    raise ValueError("that branch cannot be dropped")
                parent = self.branches.pop(number)["parent"]
                for branch in self.branches.values():
                    if branch["parent"] == number:
                        branch["parent"] = parent
                if self.active == number:
                    self.active, self.playing = min(self.branches), False
                    self.generation += 1
            else:
                raise ValueError("unknown action")
        self.wake.set()

    def _room(self):
        if len(self.branches) >= MOST_BRANCHES:
            raise ValueError(f"there are already {MOST_BRANCHES} branches; drop one first")

    def _trigger(self, sim: Simulation, command: dict, year: int):
        """A happening forced by the user. In a year to come it joins this history; in a past one it starts a
        branch, so that what already happened stays as it was."""
        event = command.get("event")
        if not isinstance(event, dict):
            raise ValueError("say which event")
        event = {**event, "year": year}
        if "cell" in event:                                   # a place picked on the map
            cell = event.pop("cell")
            if isinstance(cell, bool) or not isinstance(cell, int) or not 0 <= cell < self.bundle.cells:
                raise ValueError("no such cell")
            row = int(self.bundle.land_row[cell])
            if row >= 0:
                event["row"] = row
            else:
                event["lat"], event["lon"] = float(self.bundle["lat"][cell]), float(self.bundle["lon"][cell])
        if year > sim.year:
            sim.command(event)
            if not self.playing and year == sim.year + 1:     # paused: take the year, so that it is seen
                self.until, self.playing, self.error = year, True, None
        else:
            self._room()
            # refuse a bad one now, not on the thread; one without a place is given it as things stood then
            sim.events.check(event if sim.placed(event) else {**event, "row": 0})
            self.playing = False
            self.job = {"kind": "branch", "from": self.active, "year": year - 1, "event": event}

    def close(self):
        self.stopped = True
        self.wake.set()
        self.thread.join(timeout=10)

    # ── the thread ──
    def _loop(self):
        while not self.stopped:
            if not (self.playing or self.job):
                self.wake.wait(0.5)
                self.wake.clear()
                continue
            started = time.perf_counter()
            generation = self.generation
            try:
                if self.job:
                    self._make()
                    continue
                self._advance()
            except Exception as error:                       # shown in the viewer, not lost in a thread
                with self.lock:
                    if generation == self.generation:
                        self.error, self.playing, self.busy, self.job = f"{type(error).__name__}: {error}", False, False, None
                continue
            spent = time.perf_counter() - started
            pause = 1.0 / self.speed - spent if self.speed else 0.0
            time.sleep(max(pause, 0.001))                    # (leaves the lock free for the viewer's questions)
            self.rate = 1.0 / max(time.perf_counter() - started, 1e-9)

    def _advance(self):
        with self.lock:
            if not self.playing:
                return
            sim, generation = self.simulation, self.generation
            if sim is None:
                self.busy = True
            else:
                if sim.year < self.until:
                    sim.step()
                if sim.year >= self.until:
                    self.playing = False
                return
        # founding takes a while: done without the lock, so that the viewer can be told
        if self.world is None:
            self.world = World(self.bundle)
        made = Simulation(self.scenario, self.bundle, self.seed, self.world)
        with self.lock:
            if generation == self.generation:                # (not reset in the meantime)
                self._add(made, "first history", None, 0)
                self.busy = False

    def _make(self):
        """Make a branch, or take the shown history back. The history it starts from is not stepped meanwhile
        (play is refused while there is a job), so it can be read without the lock."""
        with self.lock:
            job, generation = self.job, self.generation
            source = self.branches[job["from"]]
            self.busy = True
            before = source["simulation"].year
        original = source["simulation"]
        made = original.fork(job["year"])
        if job["kind"] == "branch" and not job["event"] and job["year"] == original.year:
            made.commands += [dict(c) for c in original.commands if c["year"] > original.year]    # still waiting
        if job["event"]:
            made.command(job["event"])
            made.step()
        with self.lock:
            if generation != self.generation:
                return
            if job["kind"] == "rewind":
                source["simulation"] = made
                source["name"] = f"{source['name'].split(' (back')[0]} (back to {made.year})"
                until = None
            else:
                what = job["event"]["type"].replace("_", " ") if job["event"] else "fork"
                number = self._add(made, f"{what} in year {made.year if job['event'] else job['year']}",
                                   job["from"], job["year"])
                self.active = number
                until = before if job["event"] else None     # a forced event: carry on to where the other stands
            self.job, self.busy, self.error = None, False, None
            self.generation += 1
            if until and until > made.year:
                self.until, self.playing = until, True

    # ── questions ──
    def status(self) -> dict:
        with self.lock:
            sim = self.simulation
            frames = sim.frames if sim else {}
            return {
                "seed": self.seed, "generation": self.generation, "year": sim.year if sim else 0,
                "years": self.scenario.time["years"], "playing": self.playing, "starting": self.busy and sim is None,
                "branching": self.job is not None,
                "speed": self.speed, "rate": round(self.rate, 1) if self.playing else 0,
                "error": self.error or (sim.broken if sim else None),
                "species": [s["name"] for s in self.scenario.species],
                "branch": self.active,
                "branches": [{"id": n, "name": b["name"], "parent": b["parent"], "forked": b["forked"],
                              "year": b["simulation"].year} for n, b in self.branches.items()],
                "events": len(sim.events.log) if sim else 0,
                "queued": [c for c in sim.commands if c["year"] > sim.year] if sim else [],
                "frames": sorted(frames),
                "series": [{"year": f["year"], "people": f["summary"]["people"],
                            "farming_share": f["summary"]["farming_share"],
                            "languages": len(f["summary"]["languages"]), "places": f["summary"]["places"]}
                           for _, f in sorted(frames.items())],
            }

    def _need(self, branch: int | None = None) -> Simulation:
        if branch is not None:
            if branch not in self.branches:
                raise ValueError("no such branch")
            return self.branches[branch]["simulation"]
        if self.simulation is None:
            raise ValueError("no history yet: press play")
        return self.simulation

    def frame_at(self, year: int | None, branch: int | None = None) -> dict:
        """The recorded year nearest below `year`, or the present (None)."""
        sim = self._need(branch)
        if year is None or year >= sim.year:
            return sim.frames.get(sim.year) or sim.frame()
        return sim.frames[max((y for y in sim.frames if y <= year), default=0)]

    def _both(self, other: int, year: int | None) -> tuple[dict, dict]:
        """The shown history's frame and another branch's, of the latest year both recorded."""
        mine = self.frame_at(year)
        theirs = self.frame_at(mine["year"], other)
        if theirs["year"] != mine["year"]:
            shared = set(self._need().frames) & set(self._need(other).frames)
            last = max((y for y in shared if y <= mine["year"]), default=0)
            mine, theirs = self.frame_at(last), self.frame_at(last, other)
        return mine, theirs

    def layer(self, key: str, year: int | None, species: int = -1, other: int | None = None) -> np.ndarray:
        """float32 per bundle cell; NaN where there is nothing to say."""
        with self.lock:
            if key == "difference":
                if other is None:
                    raise ValueError("choose a branch to compare with")
                frame, against = self._both(other, year)
            else:
                frame = self.frame_at(year)
            world = self._need().world
            pop = frame["pop"]
            if not -1 <= species < pop.shape[0]:
                raise ValueError("no such species")
            pick = lambda a: a if species < 0 else a[species:species + 1]
            chosen = pick(pop)
            total = chosen.sum(axis=0)
            lived = total > 0
            top = np.argmax(chosen, axis=0)
            rows = np.arange(world.size)
            if key == "people":
                values = total / world.area_km2
            elif key == "species":
                values = (top if species < 0 else np.full(world.size, species)) + 1.0
            elif key == "farming":
                values = (pick(frame["farming"]) / 255.0 * chosen).sum(axis=0) / np.maximum(total, 1e-9)
            elif key == "farmed_since":
                values = frame["farmed_since"].astype(np.float32)
                lived = values >= 0
            elif key == "language":
                values = pick(frame["language"])[top, rows] + 1.0
            elif key in ("magic", "strain"):
                values = frame[key] / 255.0
                lived = np.ones(world.size, bool)
            elif key == "difference":
                theirs = pick(against["pop"]).sum(axis=0)
                most = np.maximum(total, theirs)
                values = (total - theirs) / np.maximum(most, 1e-9)
                lived = most > 0
            else:
                raise ValueError(f"no history layer called {key!r}")
            out = np.full(world.bundle.cells, np.nan, np.float32)
            out[world.cells] = np.where(lived, values, np.nan)
            return out

    def languages(self, year: int | None) -> list[dict]:
        with self.lock:
            return sorted(self.frame_at(year)["summary"]["languages"], key=lambda x: -x["speakers"])

    def tree(self) -> list[dict]:
        with self.lock:
            return self._need().tongues.tree()

    def log(self, year: int | None, most: int = 400) -> list[dict]:
        """The latest happenings that had begun by `year`."""
        with self.lock:
            sim = self._need()
            until = sim.year if year is None else year
            found = copy.deepcopy([e for e in sim.events.log if e["year"] <= until][-most:])
            items = sim.settlements
            for event in found:
                for hop in event.get("path") or []:                    # place the stops of a travelling sickness
                    for key in ("settlement", "from"):
                        stop = hop.get(key) if isinstance(hop, dict) else None
                        if stop is not None:
                            row = int(items.row[stop])
                            hop[f"{key}_at"] = [round(float(sim.world.lat[row]), 2), round(float(sim.world.lon[row]), 2)]
            return found

    def network(self, year: int | None) -> dict:
        """The settlements and routes of a recorded year, placed on the globe."""
        with self.lock:
            frame, sim = self.frame_at(year), self._need()
            lat, lon = sim.world.lat, sim.world.lon
            at = lambda rows: [[round(float(lat[r]), 2), round(float(lon[r]), 2)] for r in rows]
            p, t = frame["places"], frame["routes"]
            places = [{"id": int(i), "row": int(r), "size": round(float(n)), "name": name, "at": at([r])[0]}
                      for i, r, n, name in zip(p["id"], p["row"], p["size"], p["name"])]
            routes = [] if t is None else [
                {"a": int(t["a"][k]), "b": int(t["b"][k]), "flow": round(float(t["flow"][k]), 3), "sea": bool(t["sea"][k]),
                 "path": at(t["path"][t["path_start"][k]:t["path_start"][k + 1]])} for k in range(len(t["a"]))]
            return {"year": frame["year"], "places": places, "routes": routes}

    def sites(self, kind: str) -> list[dict]:
        with self.lock:
            return self._need().events.sites(kind)

    def compare(self, other: int, year: int | None) -> dict:
        """The shown history against another branch in one recorded year."""
        with self.lock:
            mine, theirs = self._both(other, year)
            key = lambda e: json.dumps([e["year"], e["type"], e.get("row")])
            logs = [[e for e in s.events.log if e["year"] <= mine["year"]] for s in (self._need(), self._need(other))]
            seen = [{key(e) for e in log} for log in logs]
            return {
                "year": mine["year"],
                "people": [mine["summary"]["people"], theirs["summary"]["people"]],
                "languages": [len(mine["summary"]["languages"]), len(theirs["summary"]["languages"])],
                "same_people": bool(np.array_equal(mine["pop"], theirs["pop"])),
                "only_here": copy.deepcopy([e for e in logs[0] if key(e) not in seen[1]][:50]),
                "only_there": copy.deepcopy([e for e in logs[1] if key(e) not in seen[0]][:50]),
            }

    def words(self, languages: list[int], count: int = 40) -> dict:
        """The same meanings in several languages, as they are spoken in the present year of the run."""
        with self.lock:
            sim = self._need()
            tongues = sim.tongues
            if not 1 <= len(languages) <= 8:
                raise ValueError("choose one to eight languages")
            names = {x["id"]: x["name"] for x in tongues.tree()}
            if any(i not in names for i in languages):
                raise ValueError("no such language")
            meanings = tongues.meanings[:count]
            columns = [{"id": i, "name": names[i], "words": tongues.words(i, meanings)} for i in languages]
            pairs = [{"a": a, "b": b, **tongues.compare(a, b),
                      "traded": [tongues.loans_between(a, b, "trade")["meanings"][:6],
                                 tongues.loans_between(b, a, "trade")["meanings"][:6]]}
                     for n, a in enumerate(languages) for b in languages[n + 1:]]
            return {"year": sim.year, "meanings": meanings, "languages": columns, "pairs": pairs}

    def place(self, cell: int, year: int | None) -> dict:
        with self.lock:
            sim = self._need()
            if not 0 <= cell < sim.world.bundle.cells:
                raise ValueError("no such cell")
            row = int(sim.world.bundle.land_row[cell])
            if row < 0:
                return {"land": False}
            frame = self.frame_at(year)
            names = {x["id"]: x["name"] for x in sim.tongues.tree()}
            groups = []
            for s, name in enumerate(sim.species):
                people = float(frame["pop"][s, row])
                if people <= 0:
                    continue
                tongue = int(frame["language"][s, row])
                present = frame["year"] == sim.year
                groups.append({"species": name, "people": round(people),
                               "farming": round(float(frame["farming"][s, row]) / 255, 2),
                               "language": tongue, "language_name": names.get(tongue),
                               "place_name": sim.tongues.place_name(s, row) if present else None})
            places = frame["places"]
            here = np.flatnonzero(places["row"] == row)
            town = None
            if len(here):
                k = int(here[0])
                town = {"id": int(places["id"][k]), "name": places["name"][k], "size": round(float(places["size"][k]))}
            since = int(frame["farmed_since"][row])
            return {"land": True, "year": frame["year"], "groups": groups, "town": town,
                    "magic": round(float(frame["magic"][row]) / 255, 2),
                    "strain": round(float(frame["strain"][row]) / 255, 2),
                    "farmed_since": since if since >= 0 else None}
