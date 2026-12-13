"""What the year's happenings do to the land and the people on it. Events and magic write this; peoples read it."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class Conditions:
    farm_factor: np.ndarray       # float64 (L,) multiplies what farming supports this year; 1 = as usual
    wild_factor: np.ndarray       # float64 (L,) the same for gathering and hunting
    species_factor: np.ndarray    # float64 (S, L) further multiplier per species (magic)
    death: np.ndarray             # float64 (L,) share of everyone killed outright this year, 0..1
    # float64 (S, L) support that is always there for a species (magic): part of a usual year, so neither a hard
    # year nor a cover for one. None: nothing standing.
    standing: np.ndarray | None = None
    # float64 (S, L) share of one species killed outright, besides `death` (a sickness that not all can catch)
    species_death: np.ndarray | None = None
    # float64 (L,) the same standing sort of thing for gathering and hunting alone (felled woods)
    standing_forage: np.ndarray | None = None

    @classmethod
    def usual(cls, species: int, rows: int) -> "Conditions":
        return cls(np.ones(rows), np.ones(rows), np.ones((species, rows)), np.zeros(rows))
