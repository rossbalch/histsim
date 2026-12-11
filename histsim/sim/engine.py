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
from ..scenario import Scenario, ScenarioError, choose
from . import frames, rng
from .culture import Culture
from .events import Events
from .looks import Looks
from .magic import Magic
from .mining import Mining
from .economy import Economy
from .climate import Climate
from .landchange import LandChange, land_changed, land_copy, land_world
from .hazards import Hazards
from .woods import Woods
from .raids import Raids
from .disease import Disease
from .characters import Characters
from .peoples import Peoples
from .realms import COMMAND_TYPES as REALM_COMMANDS, Realms, ruler_name
from .seafaring import STAGES, Seafaring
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
        self._build(scenario, scenario.time["seed"] if seed is None else int(seed), (world or World(bundle)).base)
        groups = self.peoples.found()
        self.looks.found(groups)
        self.tongues.found(groups, self.comm)
        self._name_peoples()
        self.culture.found(0, self.comm)
        if self.seafaring:
            self.tongues.set_crossable(self.seafaring.open_edges(self.peoples.pop))
        self.record()
        self.keep()

    def _build(self, scenario: Scenario, seed: int, world: World):
        self.scenario, self.seed, self.world = scenario, seed, world
        self.species = [s["name"] for s in scenario.species]
        self.magic = Magic(world, scenario, seed)
        self.events = Events(world, scenario, seed, self.magic)
        self.peoples = Peoples(world, scenario, seed)
        self.tongues = Tongues(world, scenario, seed)
        self.looks = Looks(world, scenario, seed)       # read by portraits only: no part of the history
        self.peoples.looks = self.looks
        self.settlements = Settlements(world, scenario, seed)
        self.trade = Trade(world, scenario, seed) if scenario.trade["enabled"] else None
        self.events.places, self.events.network = self.settlements, self.trade
        self.events.namer = self.tongues.local_name
        self.seafaring = Seafaring(world, scenario, seed) if scenario.seafaring["enabled"] else None
        self.peoples.seafaring = self.seafaring
        if self.trade:
            self.trade.seafaring = self.seafaring
        self.realms = Realms(world, scenario, seed)
        self.realms.places, self.realms.happenings = self.settlements, self.events
        self.settlements.politics = self.realms.politics         # (None when politics is off: every effect is then neutral)
        self.culture = Culture(world, scenario, seed, self.tongues, self.realms, self.settlements)   # read only
        self.mining = Mining(world, scenario, seed) if scenario.mining["enabled"] else None
        if self.mining:
            self.mining.peoples, self.mining.magic, self.mining.tongues = self.peoples, self.magic, self.tongues
            self.mining.places = self.settlements
            self.mining.realms = self.realms if scenario.kingdoms["enabled"] else None
        self.looks.mining = self.realms.mining = self.mining
        if self.trade:
            self.trade.mining = self.mining
        self.climate = Climate(world, scenario, seed) if (scenario.climate or {}).get("enabled") else None
        self.landchange = LandChange(world, scenario, seed, self.climate) if (scenario.landchange or {}).get("enabled") else None
        self.economy = Economy(world, scenario, seed, self.magic) if scenario.economy["enabled"] else None
        self.parts = [cls(world, scenario, seed) for cls in (Hazards, Disease)               # optional parts (sim/parts.py)
                      if (getattr(scenario, cls.name, None) or {}).get("enabled")]
        self.woods = Woods(world, scenario, seed)
        self.parts.append(self.woods)
        self.parts.append(Raids(world, scenario, seed))
        self.realms.woods = self.woods
        if self.economy:
            self.economy.woods = self.woods
        if self.seafaring:
            self.seafaring.woods = self.woods
        self.characters = Characters(world, scenario, seed) if (scenario.characters or {}).get("enabled") else None
        if self.characters:
            self.characters.places, self.characters.realms, self.characters.economy = self.settlements, self.realms, self.economy
            self.characters.magic, self.characters.peoples, self.characters.trade = self.magic, self.peoples, self.trade
            self.realms.characters = self.characters
        if self.economy:
            self.economy.peoples, self.economy.mining, self.economy.seafaring = self.peoples, self.mining, self.seafaring
            self.economy.magic = self.magic
            self.trade.economy = self.realms.economy = self.economy
            self.economy.trade = self.trade
            self.economy.politics = self.realms.politics
        self.kingdoms = bool(scenario.kingdoms["enabled"])
        self.comm = np.full((len(self.species), world.size), -1, np.int32)
        self.year = 0
        self.land = {"drowned": [], "raised": []}       # land changed by sunderings (none: the bundle's world)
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
        if command.get("type") in REALM_COMMANDS:
            command = self.realms.check(command)
        else:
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

    def check(self, command: dict):
        """Refuse a command that could never be carried out (one without a place may still be given one)."""
        if command.get("type") in REALM_COMMANDS:
            self.realms.check(command)
        else:
            self.events.check(command if self.placed(command) else {**command, "row": 0})

    @staticmethod
    def placed(command: dict) -> bool:
        return any(key in command for key in ("row", "lat", "lon", "settlement"))

    @property
    def longest(self) -> int:
        return LONGEST * self.scenario.time["years"]

    # ── time ──
    def _world_news(self, year: int) -> None:
        """Into the annals: a spell of the climate beginning, and the first time anywhere a technology is found."""
        if not self.kingdoms:
            return
        if self.climate:
            for s in self.climate.spells(year):
                if s["start"] == year:
                    self.realms.annals.add(year, "climate_spell", figures={"spell": s["kind"], "years": s["end"] - s["start"],
                                                                           "degrees": s["degrees"]})
        if self.economy:
            for tech, info in sorted(self.economy.first.items()):
                if info["year"] == year:
                    self.realms.annals.add(year, "discovery", settlements=[info["place"]],
                                           figures={"tech": tech, "how": info["how"]})
            for r, tech, how, place in self.economy.realm_firsts(year, self.realms):     # each realm's own firsts
                self.realms.annals.add(year, "discovery_realm", realms=[r], settlements=[place], figures={"tech": tech, "how": how})
            for r, tech, how, place in self.economy.inst_firsts:
                self.realms.annals.add(year, "institution", realms=[r], settlements=[place], figures={"tech": tech, "how": how})

    def step(self):
        if self.broken:
            raise RuntimeError(f"this history stopped part way through year {self.year}: {self.broken}")
        year = self.year + 1
        try:
            self.magic.step(year, self.peoples)
            now = [dict(c) for c in self.commands if c["year"] == year]
            conditions = self.events.step(year, self.peoples, [c for c in now if c["type"] not in REALM_COMMANDS])
            if self.kingdoms:                                 # forced happenings that came to nothing, told
                for void in self.events.voided:
                    if void["year"] == year:
                        self.realms.annals.add(year, "command_void", figures={"command": dict(void["command"]),
                                                                              "why": void["why"]})
            conditions.standing = self.magic.species_factor()
            if self.climate:
                self.climate.apply(year, conditions)
            if self.economy:
                self.economy.apply(year, conditions)
            if self.characters:
                self.characters.protect(conditions)
            for part in self.parts:
                part.apply(self, year, conditions)
            self.realms.pressures(year, conditions, self.peoples, self.events, self.settlements)     # war's dead
            if self.mining:
                self.mining.shelter(conditions)
            self.peoples.step(year, self.comm, conditions)
            if self.mining:
                self.mining.step(year)
            self.looks.step(year, self.peoples)
            self.events.after(year, self.peoples)
            self._change_land(year)
            if self.landchange:
                self.landchange.apply(self, year)
            self.settlements.step(year, self.peoples, self.comm, self.tongues)
            if self.trade:
                self.trade.step(year, self.settlements, self.peoples)
                if self.economy:
                    self.economy.step(year, self.settlements, self.trade, self.peoples)
            self._world_news(year)
            for part in self.parts:
                part.step(self, year)
            if self.seafaring:
                self.seafaring.step(year, self.peoples, self.comm, self.settlements, self.trade)
                if year % CONTACTS_EVERY == 0:
                    self.tongues.set_crossable(self.seafaring.open_edges(self.peoples.pop))
            self.realms.step(year, self.peoples, self.comm, self.settlements, self.trade, self.tongues, self.events,
                             self.magic, [c for c in now if c["type"] in REALM_COMMANDS])
            if self.trade and year % CONTACTS_EVERY == 0:
                self.tongues.set_contacts(self.trade.contacts(self.comm) + self.realms.contacts(self.comm))
            if self.characters:
                self.characters.step(year, self.settlements, self.realms, self.economy, self.magic, self.peoples)
            self.tongues.step(year, self.peoples.pop, self.comm)
            self.culture.step(year, self.peoples, self.comm, self.trade)
            self.year = year
            if year % self.scenario.time["snapshot_every"] == 0:
                self.record()
            if year % KEY_EVERY == 0:
                self.keep()
        except Exception as error:
            self.year, self.broken = year, f"{type(error).__name__}: {error}"
            raise

    # ── the land changing (sunderings) ──
    def _change_land(self, year: int) -> None:
        """Make this year's sunderings: the people of sinking land flee to the land left them (those with nowhere
        to go are lost with it), the land sinks or rises, and every part of the history that reads the land reads
        the changed world from now on (World.changed: the bundle's world is never altered)."""
        changes = self.events.take_land()
        if not changes:
            self._fell_now(year)
            return
        drowned = set(self.land["drowned"])
        raised = {tuple(p) for p in self.land["raised"]}
        notes = []
        # where people flee is worked out once against all the land sinking this year (two sinkings near each other
        # must not send people into each other's sea); each row's people go with the first sinking that takes it
        sinking = sorted({r for c in changes if c["how"] == "sink" for r in c["sink"]} - drowned)
        flight = dict(self.events.flight(sinking))
        for change in changes:
            eid = change["event"]
            if change["how"] == "sink":
                mine = [r for r in change["sink"] if r in flight]
                fled, lost = self._flee([(r, flight.pop(r)) for r in mine], eid)
                sunk = [r for r in change["sink"] if r not in drowned]
                drowned |= set(sunk)
                living, ruins = self.settlements.drown(sunk, year, eid)
                effects = self.events.log[eid]["effects"]
                effects["fled"] = effects.get("fled", 0) + round(fled)
                effects["towns_drowned"] = len(living)
                effects["ruins_drowned"] = len(ruins)
                self.events.log[eid]["towns_drowned"] = living
                notes.append((eid, "sink", sunk, living))
            else:
                up = [r for r in change["up"] if r in drowned]
                drowned -= set(up)
                raised |= {(min(a, b), max(a, b)) for a, b in change["raise"]}
                rose = self.settlements.risen(up, year)
                self.events.log[eid]["effects"]["ruins_risen"] = len(rose)
                notes.append((eid, "rise", up, rose))
        raised = {p for p in raised if p[0] not in drowned and p[1] not in drowned}
        self.land = {**self.land, "drowned": sorted(drowned), "raised": sorted([list(p) for p in raised])}
        if self.kingdoms:
            self.realms.sundered(year, notes, self.events, self.trade)
        self._reland(land_world(self.world.base, self.land))
        if self.trade:
            self.trade.prune(self.settlements)
        if self.seafaring:
            self.tongues.set_crossable(self.seafaring.open_edges(self.peoples.pop))
        self._fell_now(year)

    def _fell_now(self, year: int) -> None:
        """Towns destroyed or drowned this year leave their realms and routes at once (not at the next turn or
        rebuild): a capital is handed over, owners and hinterlands cleared."""
        gone = self.settlements.gone_now
        if not gone:
            return
        self.settlements.gone_now = []
        if self.kingdoms:
            self.realms.fell_now(year, gone, self.peoples, self.comm, self.settlements, self.trade, self.events,
                                 self.magic)
        if self.trade:
            self.trade.prune(self.settlements)

    def _flee(self, flee: list, eid: int) -> tuple[float, float]:
        """The survivors of sinking rows go to the row each flees to (with their community, ships and farming);
        where there is nowhere, they are lost with the land (counted among the event's killed). (fled, lost)"""
        pop, fled, lost = self.peoples.pop, 0.0, 0.0
        for row, dst in flee:
            for s in np.flatnonzero(pop[:, row] > 0).tolist():
                people = float(pop[s, row])
                if dst < 0:
                    pop[s, row] = 0.0
                    lost += people
                    continue
                was_empty = pop[s, dst] <= 0
                self.peoples.move_party(s, row, dst, people)
                pop[s, row] = 0.0                                   # (rounding)
                if was_empty or self.comm[s, dst] < 0:
                    self.comm[s, dst] = self.comm[s, row]
                if self.seafaring and self.seafaring.level[s, row] > self.seafaring.level[s, dst]:
                    self.seafaring.level[s, dst] = self.seafaring.level[s, row]
                    self.seafaring.since[s, dst] = self.seafaring.since[s, row]
                fled += people
            self.comm[:, row] = -1
        if lost > 0:
            for active in self.events.active:
                if active["id"] == eid:
                    active["killed"] += lost
            effects = self.events.log[eid]["effects"]
            effects["killed"] = effects.get("killed", 0) + round(lost)
            effects["deaths"] = effects.get("deaths", 0) + round(lost)
            effects["lost_with_land"] = effects.get("lost_with_land", 0) + round(lost)
        return fled, lost

    def _reland(self, world: World) -> None:
        """Every part of the history reads `world` from now on."""
        self.world = world
        for part in (self.magic, self.events, self.peoples, self.mining, self.looks, self.tongues, self.settlements, self.trade,
                     self.seafaring, self.realms, self.culture, self.economy, self.climate, self.characters, *self.parts):
            if part is not None:
                part.reland(world)

    def world_of(self, frame: dict | None = None) -> World:
        """The world as it was in a recorded year (the land may have changed since), or now."""
        land = (frame or {}).get("land") if frame is not None else self.land
        if not land_changed(land):
            return self.world.base
        return land_world(self.world.base, land)

    def run(self, years: int):
        for _ in range(years):
            self.step()

    # ── going back ──
    def pack(self) -> bytes:
        """Everything that changes, as it is now."""
        state = {"year": self.year, "comm": self.comm.copy(), "peoples": self.peoples.state(),
                 "tongues": self.tongues.state(), "looks": self.looks.state(), "magic": self.magic.state(), "events": self.events.state(),
                 "settlements": self.settlements.state(), "trade": self.trade.state() if self.trade else None,
                 "seafaring": self.seafaring.state() if self.seafaring else None,
                 "realms": self.realms.state(annals=False) if self.kingdoms else None,   # (annals: length only)
                 "culture": self.culture.state(),
                 "mining": self.mining.state() if self.mining else None,
                 "economy": self.economy.state() if self.economy else None,
                 "characters": self.characters.state() if self.characters else None,
                 "land": land_copy(self.land),
                 "parts": {p.name: p.state() for p in self.parts}}
        return zlib.compress(pickle.dumps(state, pickle.HIGHEST_PROTOCOL), 1)

    def keep(self):
        self.keyframes[self.year] = self.pack()

    def _restore(self, saved: bytes):
        """Become what was packed. (Only bytes this process made are ever unpickled.)"""
        state = pickle.loads(zlib.decompress(saved))
        self.year = state["year"]
        self.comm = state["comm"]
        land = state.get("land") or {"drowned": [], "raised": []}
        self.land = land_copy(land)
        world = land_world(self.world.base, self.land)
        if world is not self.world:                   # (before the parts load: some keep what they read of it)
            self._reland(world)
        self.peoples.load(state["peoples"])
        for part in self.parts:
            part.load((state.get("parts") or {}).get(part.name, {}))
        self.tongues.load(state["tongues"])
        self.looks.load(state["looks"])
        self.magic.load(state["magic"])
        self.events.load(state["events"])
        self.settlements.load(state["settlements"])
        if self.trade:
            self.trade.load(state["trade"])
        if self.seafaring:
            self.seafaring.load(state["seafaring"])
        if self.kingdoms:
            self.realms.load(state["realms"])
        self.culture.load(state["culture"])
        if self.mining:                                  # (after the peoples: it sets what halls add)
            self.mining.load(state["mining"])
        if self.economy:
            self.economy.load(state["economy"])
        if self.characters:
            self.characters.load(state["characters"])
        self.broken = None

    def fork(self, year: int, progress=None) -> "Simulation":
        """A new run, identical to this one up to the end of `year`, with only the commands of those years."""
        if not 0 <= year <= self.year:
            raise ValueError(f"that history has years 0 to {self.year}")
        if self.broken and year >= self.year:
            raise ValueError("that year was never finished")
        other = object.__new__(Simulation)
        other._build(self.scenario, self.seed, self.world.base)
        if self.kingdoms:                     # the annals are append-only: keyframes keep their length, and the
            other.realms.annals.share(self.realms.annals)     # restore below cuts this copy back to it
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

    # ── saving a history to a file, and resuming it ──
    SAVE_FORMAT = 1

    def save(self) -> bytes:
        """The whole history so far (its present, the keyframes and frames it can be taken back through, the annals
        and the commands), packed to bytes for `resume`. (Pickled: only bytes this program made are ever resumed; the
        app's library signs them, histsim/library.py.)"""
        if self.broken:
            raise ValueError("this history broke: there is nothing to save")
        data = {"format": self.SAVE_FORMAT, "seed": self.seed, "year": self.year, "commands": self.commands,
                "frames": self.frames, "keyframes": self.keyframes, "now": self.pack(),
                "annals": self.realms.annals.state() if self.kingdoms else None}
        return zlib.compress(pickle.dumps(data, pickle.HIGHEST_PROTOCOL), 3)

    @classmethod
    def resume(cls, scenario: Scenario, bundle: Bundle, saved: bytes, world: World | None = None) -> "Simulation":
        """The history `save` packed, as it stood: it runs on from there exactly as the saved one would have."""
        data = pickle.loads(zlib.decompress(saved))
        if data.get("format") != cls.SAVE_FORMAT:
            raise ValueError("this saved history is of another version")
        sim = object.__new__(cls)
        sim._build(scenario, data["seed"], (world or World(bundle)).base)
        if sim.kingdoms and data["annals"] is not None:
            sim.realms.annals.load(data["annals"])        # (before the restore, which cuts the log to the state's)
        sim.keyframes, sim.frames, sim.commands = data["keyframes"], data["frames"], data["commands"]
        sim._restore(data["now"])
        sim._name_peoples()
        return sim

    def _name_peoples(self) -> None:
        """Made-up peoples take their names from their own languages (the same on every replay and resume)."""
        taken = {s["name"] for s in self.scenario.species if not s.get("unique")}
        for s, spec in enumerate(self.scenario.species):
            if not spec.get("unique"):
                continue
            name = self.tongues.people_name(s, taken)
            if name:
                taken.add(name)
                spec["name"] = self.species[s] = self.realms.species[s] = name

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
            "sea": self.seafaring.frame(self.peoples.pop) if self.seafaring else None,
            "realms": self.realms.frame() if self.kingdoms else None,
            "magic": _byte(self.magic.strength),
            "land": land_copy(self.land) if land_changed(self.land) else None,
            "strain": _byte(self.magic.strain),
            "mining": {"under": _byte(self.mining.under), "output": _byte(self.mining.output)} if self.mining else None,
            **frames.extras(self),                      # (economy, politics, characters, climate: see frames.py)
            **{"part_" + p.name: p.frame() for p in self.parts},
            "summary": {
                "mining": self.mining.summary() if self.mining else None,
                "year": self.year, "people": [float(v) for v in people],
                "farming_share": float(farmers.sum() / max(people.sum(), 1.0)),
                "languages": languages,
                "hearths": len(self.peoples.hearths),
                "places": len(self.settlements.living_ids()),
                "seafaring": self.seafaring.summary(self.peoples.pop) if self.seafaring else None,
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
        if self.seafaring:
            sea = self.seafaring
            for array in (sea.level, sea.since, sea.lane_used):
                h.update(np.ascontiguousarray(array).tobytes())
            h.update(json.dumps([sea.log, sea.landfalls, sea.voyages], sort_keys=True).encode())
        if self.kingdoms:
            h.update(json.dumps(self.realms.annals.log, sort_keys=True, default=float).encode())
            h.update(np.ascontiguousarray(self.realms.owner).tobytes())
            h.update(np.ascontiguousarray(self.settlements.blight).tobytes())
            if self.realms.politics is not None:           # regimes, stances and treasuries steer what comes next
                h.update(json.dumps([[x.get("regime"), x.get("stance"), x.get("treasury"), x.get("bankrupt"), x.get("kin"), x.get("broke_year"),
                                      x.get("union"), x.get("inst")]
                                     for x in self.realms.realm_list], sort_keys=True, default=float).encode())
        if land_changed(self.land):
            h.update(json.dumps(self.land, sort_keys=True).encode())
        if self.mining:
            for array in (self.mining.under, self.mining.left, self.mining.knows):
                h.update(np.ascontiguousarray(array).tobytes())
            h.update(json.dumps(self.mining.log, sort_keys=True).encode())
        if self.economy:
            for array in (self.economy.known, self.economy.wealth, self.economy.arms):
                h.update(np.ascontiguousarray(array).tobytes())
            h.update(json.dumps([self.economy.first, self.economy.counts], sort_keys=True).encode())
        if self.climate:
            h.update(json.dumps(self.climate.anomaly(self.year)).encode())
        if self.characters:
            h.update(json.dumps([self.characters.people, self.characters.bonds, self.characters.grudge], sort_keys=True, default=float).encode())
        for part in self.parts:
            h.update(part.digest())
        if self.events.voided:
            h.update(json.dumps(self.events.voided, sort_keys=True).encode())
        return h.hexdigest()


def _byte(share) -> np.ndarray:
    return np.round(np.clip(share, 0, 1) * 255).astype(np.uint8)


class Runner:
    """Plays a history and its branches on a thread of its own. Everything that touches them holds `lock`."""

    def __init__(self, scenario: Scenario, bundle: Bundle):
        self.scenario, self.bundle = scenario, bundle        # (its choice of fantasy species may change at a reset)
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
                if "fantasy" in command:
                    try:
                        self.scenario = choose(self.scenario, command["fantasy"])
                    except ScenarioError as error:
                        raise ValueError(str(error)) from error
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
            if event.get("type") in REALM_COMMANDS:
                self._check_past(sim, event, year - 1)
            else:
                sim.check(event)
            self.playing = False
            self.job = {"kind": "branch", "from": self.active, "year": year - 1, "event": event}

    @staticmethod
    def _check_past(sim: Simulation, event: dict, year: int):
        """A forced happening of the realms for a branch from `year`: its form, and that the realms and the town
        it names stood then (the branch checks it again, fully, as things stood)."""
        if not sim.kingdoms:
            raise ValueError("this scenario has no kingdoms")
        Runner._form(event)
        standing = {r["id"] for r in sim.realms.realms(year)}
        for key in ("realm", "against"):
            value = event.get(key)
            if key in event and (isinstance(value, bool) or not isinstance(value, int) or value not in standing):
                raise ValueError(f"no realm {value} stood in year {year}")
        if event.get("type") == "war" and event.get("realm") == event.get("against"):
            raise ValueError("a realm cannot make war on itself")
        if event.get("type") == "prophet":
            i = event.get("settlement")
            places = sim.settlements
            if isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < len(places.row) \
                    or not places.founded[i] <= year or not Runner._lived_in(sim, i, year):
                raise ValueError(f"no town {i} was lived in in year {year}")

    @staticmethod
    def _form(event: dict):
        kind = event.get("type")
        if kind not in REALM_COMMANDS:
            raise ValueError(f"command type must be one of {', '.join(REALM_COMMANDS)}")
        allowed = {"unrest": {"type", "year", "realm", "amount"}, "war": {"type", "year", "realm", "against"},
                   "prophet": {"type", "year", "settlement"}}[kind]
        unknown = sorted(set(event) - allowed)
        if unknown:
            raise ValueError(f"unknown command field(s): {', '.join(unknown)}")
        need = {"unrest": ("realm",), "war": ("realm", "against"), "prophet": ("settlement",)}[kind]
        if any(key not in event for key in need):
            raise ValueError(f"say {' and '.join(need)}")
        if kind == "unrest":
            amount = event.get("amount", 0.6)
            if isinstance(amount, bool) or not isinstance(amount, (int, float)) or not 0 < amount <= 2:
                raise ValueError("amount must be a number above 0, at most 2")

    @staticmethod
    def _lived_in(sim: Simulation, i: int, year: int) -> bool:
        """Whether settlement i was lived in at the end of `year` (from its present state and the annals)."""
        places = sim.settlements
        if places.founded[i] > year:
            return False
        last = None
        if sim.kingdoms:
            for a in sim.realms.annals.about("settlements", i):
                if a["year"] <= year and a["kind"] in ("founded", "abandoned", "resettled"):
                    last = a["kind"]
        if last is not None:
            return last != "abandoned"
        gone, back = places.abandoned[i], places.resettled[i]
        return not (0 <= gone <= year and not (gone < back <= year))

    def save(self) -> bytes:
        """The history shown (one branch), with what is needed to carry on: packed for `resume`."""
        with self.lock:
            sim = self.simulation
            if sim is None:
                raise ValueError("there is no history yet: play some years first")
            if self.job or self.busy:
                raise ValueError("wait for the branch to be made")
            data = {"seed": self.seed, "left_out": list(self.scenario.left_out), "name": self.branches[self.active]["name"],
                    "sim": sim.save()}
        return zlib.compress(pickle.dumps(data, pickle.HIGHEST_PROTOCOL), 1)

    def resume(self, saved: bytes):
        """Show a saved history instead of this one (the branches go; paused, at the year it was saved)."""
        data = pickle.loads(zlib.decompress(saved))
        with self.lock:
            scenario = self.scenario
            fancy = [s["id"] for s in (scenario.every or scenario.species) if s["fantasy"]]
            scenario = choose(scenario, [f for f in fancy if f not in data["left_out"]])
            if self.world is None:
                self.world = World(self.bundle)
            sim = Simulation.resume(scenario, self.bundle, data["sim"], self.world)
            self.scenario, self.seed = scenario, data["seed"]
            self._clear()
            self._add(sim, data["name"], None, 0)
            self.error = None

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
                "fantasy": [{"id": s["id"], "name": s["name"], "in": s["id"] not in self.scenario.left_out}
                            for s in (self.scenario.every or self.scenario.species) if s["fantasy"]],
                "branch": self.active,
                "branches": [{"id": n, "name": b["name"], "parent": b["parent"], "forked": b["forked"],
                              "year": b["simulation"].year} for n, b in self.branches.items()],
                "events": len(sim.events.log) if sim else 0,
                "queued": [c for c in sim.commands if c["year"] > sim.year] if sim else [],
                "voided": [v for v in sim.events.voided if v["year"] <= sim.year][-8:] if sim else [],
                "frames": sorted(frames),
                "series": [{"year": f["year"], "people": f["summary"]["people"],
                            "farming_share": f["summary"]["farming_share"],
                            "languages": len(f["summary"]["languages"]), "places": f["summary"]["places"],
                            "realms": len(f["realms"]["realms"]) if f["realms"] else 0,
                            "sea_stage": max(f["summary"]["seafaring"]["stage"])
                            if f["summary"].get("seafaring") else None}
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
            world = self._need().world_of(frame)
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
            elif key == "headcount":                    # people in the cell, not per km² (the realm map's peoples)
                values = total
            elif key == "species":
                values = (top if species < 0 else np.full(world.size, species)) + 1.0
            elif key == "farming":
                values = (pick(frame["farming"]) / 255.0 * chosen).sum(axis=0) / np.maximum(total, 1e-9)
            elif key == "farmed_since":
                values = frame["farmed_since"].astype(np.float32)
                lived = values >= 0
            elif key == "language":
                values = pick(frame["language"])[top, rows] + 1.0
            elif key == "cleared":                      # share of the woods felled (sim/woods.py)
                woods = frame.get("part_woods")
                values = woods["cleared"] / 255.0 if woods else np.zeros(world.size)
                lived = np.ones(world.size, bool)
            elif key in ("magic", "strain"):
                values = frame[key] / 255.0
                lived = np.ones(world.size, bool)
            elif key == "sea":                          # stage of seafaring known (best of those living there)
                sea = frame.get("sea")
                level = sea["level"] if sea is not None else np.full(world.size, -1, np.int8)
                values = level.astype(np.float32)
                lived = level >= 0
            elif key in ("realm", "faith"):
                if frame["realms"] is None:
                    raise ValueError("this scenario has no kingdoms")
                values = frame["realms"]["owner" if key == "realm" else "faith"].astype(np.float32) + 1.0
                lived = values > 0
            elif key in ("under", "mines"):
                if frame.get("mining") is None:
                    raise ValueError("this scenario has no mining")
                if key == "under":
                    values = (pick(frame["mining"]["under"]) / 255.0 * chosen).sum(axis=0) / np.maximum(total, 1e-9)
                    lived = values > 0.01
                else:
                    values = frame["mining"]["output"] / 255.0
                    lived = values > 0
            elif key == "difference":
                theirs = pick(against["pop"]).sum(axis=0)
                most = np.maximum(total, theirs)
                values = (total - theirs) / np.maximum(most, 1e-9)
                lived = most > 0
            else:
                raise ValueError(f"no history layer called {key!r}")
            out = np.full(world.bundle.cells, np.nan, np.float32)
            out[world.cells] = np.where(lived & ~world.drowned, values, np.nan)
            return out

    def land(self, year: int | None) -> dict:
        """How the land stood in a recorded year, where sunderings changed it: bundle cells of land drowned under
        the sea ("drowned") and of sea risen to land ("risen", the cells along each raised crossing)."""
        with self.lock:
            frame = self.frame_at(year)
            world = self._need().world_of(frame)
            change = world.land_change()
            return {"year": frame["year"], "drowned": np.flatnonzero(change == 1).tolist(),
                    "risen": np.flatnonzero(change == 2).tolist()}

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
            if frame.get("mining") is not None and places:      # the share of the people there living under the mountain
                rows = np.array([q["row"] for q in places])
                pop = frame["pop"][:, rows]
                below = (frame["mining"]["under"][:, rows] / 255.0 * pop).sum(axis=0) / np.maximum(pop.sum(axis=0), 1e-9)
                for q, share in zip(places, below.tolist()):
                    q["under"] = round(share, 2)
            routes = [] if t is None else [
                {"a": int(t["a"][k]), "b": int(t["b"][k]), "flow": round(float(t["flow"][k]), 3), "sea": bool(t["sea"][k]),
                 "lane": int(t["lane"][k]) if "lane" in t else 0,
                 "path": at(t["path"][t["path_start"][k]:t["path_start"][k + 1]])} for k in range(len(t["a"]))]
            for k, r in enumerate(routes):
                if r["lane"]:              # a sea lane is stored as its two harbours only: draw it over the water
                    ends = t["path"][t["path_start"][k]:t["path_start"][k + 1]]
                    r["path"] = self._by_sea(sim, int(ends[0]), int(ends[-1])) or r["path"]
            return {"year": frame["year"], "places": places, "routes": routes, "ruins": self._ruins(sim, frame)}

    @staticmethod
    def _by_sea(sim: Simulation, ra: int, rb: int) -> list:
        """[lat, lon] points from row ra through the ocean cells of the shortest way by sea to row rb (World.sea_path,
        remembered there); [] if there is none. Asked only for drawing; the simulation does not change."""
        w = sim.world
        cells = w.sea_path(ra, rb)
        if cells.size == 0:
            return []
        lat, lon = np.asarray(w.bundle["lat"])[cells], np.asarray(w.bundle["lon"])[cells]
        return ([[round(float(w.lat[ra]), 2), round(float(w.lon[ra]), 2)]]
                + [[round(float(a), 2), round(float(o), 2)] for a, o in zip(lat, lon)]
                + [[round(float(w.lat[rb]), 2), round(float(w.lon[rb]), 2)]])

    @staticmethod
    def _ruins(sim: Simulation, frame: dict) -> list[dict]:
        """The places founded by a recorded year and not lived in then, placed, with the year each was forsaken
        (None where that is no longer known: without kingdoms only the latest abandoning is kept)."""
        places, until = sim.settlements, frame["year"]
        living = set(frame["places"]["id"].tolist())
        lat, lon = sim.world.lat, sim.world.lon
        out = []
        for i in range(len(places.row)):
            if places.founded[i] > until or i in living:
                continue
            when = None
            if sim.kingdoms:
                for a in sim.realms.annals.about("settlements", i):
                    if a["kind"] == "abandoned" and a["year"] <= until:
                        when = a["year"]
            elif 0 <= places.abandoned[i] <= until:
                when = places.abandoned[i]
            r = places.row[i]
            named = 0 <= places.named[i] <= until
            sunk = Runner._drowned(sim, i, until)
            out.append({"id": i, "row": int(r), "name": places.name[i] if named else None, "abandoned": when,
                        "at": [round(float(lat[r]), 2), round(float(lon[r]), 2)],
                        "drowned": bool(sunk and sunk["rose"] is None)})
        return out

    def seafaring(self, year: int | None) -> dict:
        """Seafaring as of a recorded year: the stages, each invention and each species' first learning of a stage
        (the log), first landfalls on shores reached by voyage, and the lanes in use, placed on the globe.
        {"enabled": False} where the scenario has none."""
        with self.lock:
            sim = self._need()
            sea = sim.seafaring
            if sea is None:
                return {"enabled": False}
            frame = self.frame_at(year)
            until = frame["year"]
            lat, lon = sim.world.lat, sim.world.lon
            at = lambda r: [round(float(lat[r]), 2), round(float(lon[r]), 2)]
            name = lambda s: sim.species[s]
            log = [{**x, "species_name": name(x["species"]), "stage_name": STAGES[x["stage"]], "at": at(x["row"])}
                   for x in sea.log if x["year"] <= until]
            landfalls = [{**x, "species_name": name(x["species"]), "at": at(x["row"]), "from_at": at(x["from_row"])}
                         for x in sea.landfalls if x["year"] <= until]
            used = frame["sea"]["lanes"] if frame.get("sea") is not None else np.zeros(0, np.int32)
            circle = lambda a, b: [[round(float(y), 2), round(float(x), 2)] for y, x in zip(*sim.world.great_circle(a, b))]
            lanes = [{**x, "a_at": at(x["a"]), "b_at": at(x["b"]), "path": circle(x["a"], x["b"])}
                     for x in sea.lane_list(used.tolist())]
            levels = frame["sea"]["level"] if frame.get("sea") is not None else None
            return {"enabled": True, "year": until, "stages": list(STAGES), "log": log, "landfalls": landfalls,
                    "lanes": lanes, "summary": frame["summary"].get("seafaring"),
                    "rows_by_stage": [int((levels == k).sum()) for k in range(len(STAGES))] if levels is not None else None}

    @staticmethod
    def _whole(value, what: str) -> int:
        """A whole number given by the viewer, or ValueError (never a TypeError from deeper in)."""
        if isinstance(value, bool) or not isinstance(value, (int, np.integer)):
            raise ValueError(f"{what} must be a whole number")
        return int(value)

    def _kingdoms(self) -> Simulation:
        sim = self._need()
        if not sim.kingdoms:
            raise ValueError("this scenario has no kingdoms")
        return sim

    def realms(self, year: int | None) -> list[dict]:
        """The realms of a recorded year (None: now) as they stood then, the most peopled first."""
        with self.lock:
            sim = self._kingdoms()
            frame = self.frame_at(year)
            standing = frame["realms"]["realms"] if frame.get("realms") else sim.realms.realms()
            return copy.deepcopy(sorted(standing, key=lambda r: (-(r.get("people") or 0), r["id"])))

    def realm(self, number: int, year: int | None = None) -> dict:
        """One realm with its rulers and wars. For a recorded year in the past: as it stood then (its rulers and
        wars until then; "standing" False if it had not risen yet or had already fallen)."""
        number = self._whole(number, "a realm")
        with self.lock:
            sim = self._kingdoms()
            out = copy.deepcopy(sim.realms.realm(number))
            every = sim.realms.realm_list
            for w in out["wars"]:
                w["a_name"], w["b_name"] = every[w["a"]]["name"], every[w["b"]]["name"]
            frame = self.frame_at(year)
            until = frame["year"]
            out["year"] = until
            places = sim.settlements
            town = lambda i: places.name[i] if i is not None and 0 <= places.named[i] <= until else None
            out["emblem"] = self._emblem(sim, number, until)
            if until >= sim.year:
                out["standing"] = out["ended"] is None
                out["capital_name"] = town(out["capital"])
                return out
            then = next((r for r in (frame["realms"] or {}).get("realms", []) if r["id"] == number), None)
            out["standing"] = then is not None
            if then is not None:
                out.update(copy.deepcopy(then))
            elif out["founded"] > until:
                out.update(ended=None, end=None)
            out["members"] = []
            out["rulers"] = [r for r in out["rulers"] if r["crowned"] <= until]
            for r in out["rulers"]:
                if r["died"] is not None and r["died"] > until:
                    r.update(died=None, end=None, epithet=None)
                    r["full_name"] = ruler_name(r)
            out["wars"] = [w for w in out["wars"] if w["began"] <= until]
            for w in out["wars"]:
                if w["ended"] is not None and w["ended"] > until:
                    w.update(ended=None, outcome=None, dead=None)
            out["capital_name"] = town(out["capital"])
            return out

    @staticmethod
    def _emblem(sim, r: int, until: int) -> dict | None:
        """A realm's arms as they stood in a year, drawn, with their blazon and story (None: none yet)."""
        from ..emblems import banner
        arms = sim.culture.arms_of(r, until)
        if arms is None:
            return None
        story = sim.culture.arms_story(r, until)
        return {"svg": banner(arms, 150, title=story[-1]["blazon"]), "blazon": story[-1]["blazon"], "story": story}

    def faiths(self, year: int | None = None) -> list[dict]:
        """Every faith that had arisen by a recorded year (None: now); "towns" as they were then."""
        with self.lock:
            sim = self._kingdoms()
            frame = self.frame_at(year)
            until = frame["year"]
            every = sim.realms.faiths()
            if until >= sim.year:
                return copy.deepcopy(every)
            then = {f["id"]: f for f in (frame["realms"] or {}).get("faiths", [])}
            out = []
            for f in every:
                if f["founded"] > until:
                    continue
                if f["id"] in then:
                    out.append({**f, **then[f["id"]], "ended": None})
                else:
                    out.append({**f, "towns": 0, "ended": f["ended"] if f["ended"] is not None and f["ended"] <= until
                                else until})
            return copy.deepcopy(out)

    def story(self, settlement: int, year: int | None = None) -> dict:
        """A settlement's story and, for a ruin, why it fell; for a recorded year in the past, as it stood then.
        Without kingdoms only its founding and abandoning are known ("kingdoms": False)."""
        settlement = self._whole(settlement, "a settlement")
        with self.lock:
            sim = self._need()
            places = sim.settlements
            if not 0 <= settlement < len(places.row):
                raise ValueError("no such settlement")
            frame = self.frame_at(year)
            until = frame["year"]
            past = until < sim.year
            if past and places.founded[settlement] > until:
                raise ValueError(f"that settlement was not founded until year {places.founded[settlement]}")
            living = self._lived_in(sim, settlement, until)
            here = np.flatnonzero(frame["places"]["id"] == settlement)
            size = round(float(frame["places"]["size"][here[0]])) if len(here) else 0
            named = 0 <= places.named[settlement] <= until
            if not sim.kingdoms:
                item = {"id": settlement, "name": places.name[settlement] if named else None,
                        "meaning": places.meaning[settlement] if named else None,
                        "language": places.language[settlement] if named else None,
                        "founded": places.founded[settlement], "size": size, "realm": None, "faith": None,
                        "abandoned": None if living else (places.abandoned[settlement]
                                                          if 0 <= places.abandoned[settlement] <= until else None)}
                lines = [{"id": None, "year": places.founded[settlement], "kind": "founded",
                          "text": "It was founded."}]
                item["drowned"] = self._drowned(sim, settlement, until)
                if item["abandoned"] is not None:
                    fell = places.fell[settlement] if settlement < len(places.fell) else None
                    shock = (fell or {}).get("shock") or {}
                    eid = shock.get("event", -1) if fell and fell["cause"] in ("destroyed", "drowned") else -1
                    name = sim.events.log[eid]["name"] if 0 <= eid < len(sim.events.log) else None
                    text = "It was abandoned."
                    if name:
                        text = (f"It sank beneath the sea in {name}." if fell["cause"] == "drowned"
                                else f"It was destroyed by {name}.")
                    lines.append({"id": None, "year": item["abandoned"], "kind": "abandoned", "text": text,
                                  **({"event": eid} if name else {})})
                return {"settlement": item, "story": lines, "why": None, "year": until, "kingdoms": False}
            told = copy.deepcopy(sim.realms.story(settlement))
            if past:
                told["story"] = [line for line in told["story"] if line["year"] <= until]
                item = told["settlement"]
                row = places.row[settlement]
                realms = frame.get("realms")
                item["size"] = size
                if not named:
                    item.update(name=None, meaning=None, language=None)
                owner = int(realms["owner"][row]) if realms is not None else -1
                faith = int(realms["faith"][row]) if realms is not None else -1
                item["realm"] = owner if living and owner >= 0 else None
                item["faith"] = faith if living and faith >= 0 else None
                item["abandoned"] = None
                told["why"] = None
                if not living:
                    fell = [a for a in sim.realms.annals.about("settlements", settlement)
                            if a["kind"] == "abandoned" and a["year"] <= until]
                    if fell:
                        item["abandoned"] = fell[-1]["year"]
                        told["why"] = copy.deepcopy(sim.realms.teller().why(fell[-1], settlement))
            told["settlement"]["drowned"] = self._drowned(sim, settlement, until)
            told["year"], told["kingdoms"] = until, True
            return told

    @staticmethod
    def _drowned(sim: Simulation, settlement: int, until: int) -> dict | None:
        """Whether the place lay under the sea in year `until`: {"year", "event", "rose"} (rose: None, or a year)."""
        entry = sim.settlements.drowned.get(settlement)
        if entry is None or entry["year"] > until:
            return None
        return {**entry, "rose": entry["rose"] if entry["rose"] is not None and entry["rose"] <= until else None}

    def chronicle(self, year: int | None, realm: int | None, most: int = 200) -> list[dict]:
        if realm is not None:
            realm = self._whole(realm, "a realm")
        with self.lock:
            sim = self._kingdoms()
            if realm is not None and not 0 <= realm < len(sim.realms.realm_list):
                raise ValueError("no such realm")
            return copy.deepcopy(sim.realms.chronicle(None, sim.year if year is None else year, realm, most=most))

    def export_region(self, lat: float, lon: float, radius_km: float, year: int | None = None) -> tuple[str, bytes]:
        """One region of the shown history as a zip for a game (docs/archive/m5-design.md, Part D): (file name, bytes)."""
        from ..export_region import export_name, export_zip
        with self.lock:
            sim = self._need()
            return export_name(sim, lat, lon, radius_km, year), export_zip(sim, lat, lon, radius_km, year)

    def dictionary(self, language: int) -> tuple[str, bytes]:
        """A language's dictionary and grammar as a zip, as spoken in the present year of the run."""
        from ..export_dictionary import dictionary_zip, zip_name
        with self.lock:
            sim = self._need()
            if not 0 <= language < len(sim.tongues.l_name):
                raise ValueError("no such language")
            return zip_name(sim, [language]), dictionary_zip(sim, [language])

    def phrase(self, language: int, text: str) -> dict:
        """A short English sentence put into a language (see grammar.parse for what it can read)."""
        from . import grammar
        clause = grammar.parse(text)
        with self.lock:
            sim = self._need()
            speech = grammar.Speech(sim.tongues, language)
            return {"year": sim.year, "language": speech.name, **speech.say(clause),
                    "grammar": speech.describe()}

    def town(self, settlement: int, year: int | None = None) -> dict:
        """The plan of a lived-in settlement of the shown history, drawn (see townview.py)."""
        from .. import townview
        settlement = self._whole(settlement, "a settlement")
        with self.lock:
            spec, about = townview.spec_of(self, settlement, year)
        return {**about, "svg": townview.draw(spec)}              # (drawn without holding the history up)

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
                "kingdoms": self._kingdoms_compared(self._need(), self._need(other), mine, theirs),
            }

    @staticmethod
    def _kingdoms_compared(here: Simulation, there: Simulation, mine: dict, theirs: dict) -> dict | None:
        """Realms, wars and the notable annals of two branches up to one recorded year: the counts in each, and
        the records found only in one (matched on what they say, not their ids, which part after the fork)."""
        if not (here.kingdoms or there.kingdoms):
            return None
        until = mine["year"]

        def notable(sim):
            if not sim.kingdoms:
                return []
            teller = sim.realms.teller()
            out = []
            for a in sim.realms.annals.log:
                if a["year"] > until or not teller.major(a):
                    continue
                text = teller.sentence(a)
                if text:
                    out.append({"year": a["year"], "kind": a["kind"], "text": text})
            return out

        def wars(sim):
            return sum(1 for w in sim.realms.war if w["began"] <= until and (w["ended"] is None or w["ended"] > until))                 if sim.kingdoms else 0

        lists = [notable(here), notable(there)]
        key = lambda x: (x["year"], x["kind"], x["text"])
        seen = [{key(x) for x in one} for one in lists]
        count = lambda f: len(f["realms"]["realms"]) if f.get("realms") else 0
        only_here = [x for x in lists[0] if key(x) not in seen[1]]
        only_there = [x for x in lists[1] if key(x) not in seen[0]]
        return {"realms": [count(mine), count(theirs)], "wars": [wars(here), wars(there)],
                "only_here_count": len(only_here), "only_there_count": len(only_there),
                "only_here": only_here[-50:], "only_there": only_there[-50:]}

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
            frame = self.frame_at(year)
            world = sim.world_of(frame)
            if row < 0:
                return {"land": False, "risen": bool(world.land_change()[cell] == 2)}
            if world.drowned[row]:
                return {"land": False, "drowned": True, "year": frame["year"]}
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
            sea = frame.get("sea")
            mined = []
            if frame.get("mining") is not None:
                below = frame["mining"]["under"][:, row] / 255.0 * frame["pop"][:, row]
                if below.sum() >= 1:
                    mined.append(f"Living under the mountain: some {int(round(float(below.sum()))):,} people.")
                if frame["mining"]["output"][row] > 0 and sim.mining.kind[row] >= 0:
                    mined.append(f"Mines here are worked for {sim.mining.kinds[sim.mining.kind[row]].lower()}.")
            return {"land": True, "year": frame["year"], "groups": groups, "town": town, "mining": mined,
                    "seafaring": (STAGES[int(sea["level"][row])] if sea is not None and sea["level"][row] >= 0
                                  else None),
                    "magic": round(float(frame["magic"][row]) / 255, 2),
                    "strain": round(float(frame["strain"][row]) / 255, 2),
                    "farmed_since": since if since >= 0 else None}
