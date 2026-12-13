"""The protocol of an optional part of the history (hazards, disease, and later ones), wired once into the engine.

A part is made from its scenario table when `enabled`, and the engine calls, every year:
  - `apply(sim, year, conditions)`: before the peoples step (may change conditions: farm_factor, wild_factor, death...)
  - `step(sim, year)`: after settlements, trade and the economy, before realms (may change land, towns, annals)
and `state()`/`load(state)` (saved in keyframes), `digest()` (bytes, folded into the fingerprint), `frame()` (a small
dict recorded in snapshot frames for the viewer), `reland(world)`. Off, a part does not exist and changes nothing.

Annals records a part writes are described by the part's module-level `DESCRIBE = {kind: fn(record, teller) -> str}`,
which the chronicle reads through `chronicle.REGISTRY` (see `chronicle.register`).
"""

from __future__ import annotations


class Part:
    name = "part"

    def __init__(self, world, scenario, seed: int):
        self.world, self.scenario, self.seed = world, scenario, int(seed)
        self.table = dict(getattr(scenario, self.name) or {})

    def apply(self, sim, year: int, conditions) -> None:
        pass

    def step(self, sim, year: int) -> None:
        pass

    def state(self) -> dict:
        return {}

    def load(self, state: dict) -> None:
        pass

    def digest(self) -> bytes:
        return b""

    def frame(self) -> dict:
        return {}

    def reland(self, world) -> None:
        self.world = world
