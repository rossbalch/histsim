"""The Rust core's stream of random numbers (rng.rs, `Stream`) in Python, for checks: put in place of rng.generator, it
makes Python draw what Rust draws, so that systems that draw can be compared exactly. Draws must be asked for in the
same order on both sides."""

import numpy as np

from towns import ROOT                                  # noqa: F401  (puts histsim on the path)
from histsim.sim import rng

MASK = (1 << 64) - 1
GOLDEN = 0x9E3779B97F4A7C15


class Stream:
    def __init__(self, seed, system, year, thing=0):
        self.x = rng._key(seed, system, year, thing)

    def next(self) -> int:
        self.x = (self.x + GOLDEN) & MASK
        x = self.x
        x = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & MASK
        x = ((x ^ (x >> 27)) * 0x94D049BB133111EB) & MASK
        return x ^ (x >> 31)

    def one(self) -> float:
        return (self.next() >> 11) * 2.0 ** -53

    def gauss(self) -> float:
        radius = np.sqrt(-2.0 * np.log(1.0 - self.one()))
        return radius * np.cos(2 * np.pi * self.one())

    def below(self, n: int) -> int:
        refused = ((1 << 64) - n) % n
        while True:
            wide = self.next() * n
            if wide & MASK >= refused:
                return wide >> 64

    @staticmethod
    def _shaped(draw, size):
        if size is None:
            return float(draw())
        out = np.empty(size)
        out.ravel()[:] = [draw() for _ in range(out.size)]
        return out

    def random(self, size=None):
        return self._shaped(self.one, size)

    def uniform(self, low=0.0, high=1.0, size=None):
        return self._shaped(lambda: low + (high - low) * self.one(), size)

    def exponential(self, scale=1.0, size=None):
        return self._shaped(lambda: -np.log(1.0 - self.one()) * scale, size)

    def standard_normal(self, size=None):
        return self._shaped(self.gauss, size)

    def normal(self, loc=0.0, scale=1.0, size=None):
        return self._shaped(lambda: loc + scale * self.gauss(), size)

    def integers(self, low: int, high: int | None = None):
        if high is None:
            return self.below(int(low))
        return int(low) + self.below(int(high) - int(low))     # (as the Rust core asks: low + below(high - low))

    def permutation(self, n: int):
        items = list(range(n))
        for i in range(n - 1, 0, -1):
            j = self.below(i + 1)
            items[i], items[j] = items[j], items[i]
        return np.array(items, np.int64)

    def shuffle(self, items: list) -> None:
        for i in range(len(items) - 1, 0, -1):
            j = self.below(i + 1)
            items[i], items[j] = items[j], items[i]

    def choice(self, n: int, p):
        mark = self.one() * float(np.sum(p))
        run = 0.0
        for i, w in enumerate(p):
            run += float(w)
            if mark < run:
                return i
        return max(i for i, w in enumerate(p) if w > 0)
