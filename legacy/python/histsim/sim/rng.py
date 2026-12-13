"""Chance, keyed by what it is for: the same seed, system, year and thing always draw the same number, so that
something added to one part of a run does not reshuffle chance everywhere else."""

from __future__ import annotations

import hashlib

import numpy as np


def _key(seed: int, system: str, year: int, salt: int = 0) -> int:
    text = f"{seed}/{system}/{year}/{salt}".encode()
    return int.from_bytes(hashlib.blake2b(text, digest_size=8).digest(), "little")


def uniform(seed: int, system: str, year: int, ids, salt: int = 0) -> np.ndarray:
    """One number in [0, 1) for each id (whole numbers, any shape), independent of the other ids asked for."""
    with np.errstate(over="ignore"):
        x = np.asarray(ids).astype(np.uint64) * np.uint64(0x9E3779B97F4A7C15) + np.uint64(_key(seed, system, year, salt))
        x = (x ^ (x >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
        x = (x ^ (x >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
        x = x ^ (x >> np.uint64(31))
    return (x >> np.uint64(11)).astype(np.float64) * 2.0 ** -53


def generator(seed: int, system: str, year: int, key: int = 0) -> np.random.Generator:
    """A stream of its own for one thing (a community, say) in one year."""
    return np.random.Generator(np.random.PCG64(_key(seed, system, year, key)))
