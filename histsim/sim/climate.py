"""A moving climate: slow swings and rare long spells of cold, warmth, drought or wet, over the 4,000 years.

The bundle holds one climate (a planet's mean year). Here it is made to drift: a temperature anomaly in degrees and a
rain anomaly as a share, both pure functions of the year and the seed (no state, so a replay or a fork is equal by
construction):

- slow swings: three waves (periods about 1,100, 420 and 180 years, random phases) whose size is the scenario's
  `amplitude` (1 = about +-1.6 degrees at the most);
- spells: each century may hold one (chance SPELL_P), 30 to 90 years long, of cold (-1.2 to -2.6 degrees, drier),
  warmth (+0.8 to +1.6) or a dry or wet spell, eased in and out.

What it does to a place depends on the place: cold land (mean year under about 10 degrees) gains in warmth and loses in
cold, hot land (over 24) the opposite and less, and dry land (under about 900 mm) follows the rain. The result is a
multiplier on what farming and gathering support that year (`farm_factor`, `wild_factor` in Conditions); migrations,
hunger, desertion and the fall of realms follow from the machinery already there. Off, it changes nothing.

Anchoring (`[climate] anchor = true`, and always where the bundle exports climate states): the anomaly at year 0 is
taken off every year's, so the history starts in the bundle's own climate (the bundle's ice is the state at year 0;
without it the random phases start the world up to about 2 degrees away and the glaciers jump in the first steps).
Off by default, because the pinned histories (poc, fifth) were made without it.

Climate states (bundle `temp_states`, `rain_states`, `state_dt`: K exported climates and their global anomalies): the
year's temperature and rain per row are blended between the two states whose anomalies bracket the year's global
anomaly (linearly; beyond the coldest or warmest state, that state shifted by the rest), taken relative to the blend
at anomaly 0, so a cold age has the geography of the cold state (high latitudes and mountains cool most, rain moves)
instead of one uniform shift. The synthetic rain swing is added on top. Without states, the uniform shift as before.
`local(dt)` gives the per-row change for any global anomaly (the glaciers read it too).
"""

from __future__ import annotations

import numpy as np

from . import rng

PERIODS = (1100.0, 420.0, 180.0)
SWING = (0.9, 0.5, 0.25)             # degrees, at amplitude 1
RAIN_PERIODS = (700.0, 260.0)
RAIN_SWING = (0.10, 0.06)            # share of the rain
SPELL_P = 0.14                       # per century
SPELL_YEARS = (30, 90)
COLD_GAIN, HOT_LOSS, DRY_GAIN = 0.12, 0.06, 1.2
WILD = 0.5                           # gathering feels it this much as farming does
FLOOR, CEIL = 0.5, 1.4


class Climate:
    def __init__(self, world, scenario, seed: int):
        self.seed = int(seed)
        self.amplitude = float(scenario.climate["amplitude"])
        self.phase = [rng.uniform(self.seed, "climate.phase", 0, np.arange(len(PERIODS) + len(RAIN_PERIODS))) * 2 * np.pi][0]
        self._spells: dict[int, list[dict]] = {}
        self._land(world)
        self.anchored = bool(scenario.climate.get("anchor", False)) or self.states
        self.zero = self._raw(0) if self.anchored else (0.0, 0.0)

    def reland(self, world) -> None:
        self._land(world)

    def _land(self, world) -> None:
        self.world = world
        t, r = world.temp_year, world.rain_year
        self.cold = np.clip((10.0 - t) / 12.0, 0, 1)
        self.hot = np.clip((t - 24.0) / 8.0, 0, 1)
        self.dry = np.clip(1.0 - r / 900.0, 0, 1)
        b = world.base
        self.states = b.temp_states is not None and b.state_dt is not None and b.state_dt.size >= 2
        if self.states:
            order = np.argsort(b.state_dt, kind="stable")
            self.dts = b.state_dt[order]
            self.t_states, self.r_states = b.temp_states[order], b.rain_states[order]
            self.t0, self.r0 = self._blend(0.0)

    def _blend(self, dt: float) -> tuple[np.ndarray, np.ndarray]:
        """(temperature, rain) per row at global anomaly dt, blended between the bracketing states."""
        d = self.dts
        if dt <= d[0]:
            return self.t_states[0] + (dt - d[0]), self.r_states[0]
        if dt >= d[-1]:
            return self.t_states[-1] + (dt - d[-1]), self.r_states[-1]
        k = int(np.searchsorted(d, dt, side="right")) - 1
        x = (dt - d[k]) / max(d[k + 1] - d[k], 1e-9)
        return ((1 - x) * self.t_states[k] + x * self.t_states[k + 1], (1 - x) * self.r_states[k] + x * self.r_states[k + 1])

    def local(self, dt: float, dr: float = 0.0) -> tuple[np.ndarray | float, np.ndarray | float]:
        """(degrees, share of rain) the rows change by at global anomaly (dt, dr): from the climate states where the
        bundle has them (arrays over the base world's rows), else the uniform (dt, dr) itself."""
        if not self.states:
            return dt, dr
        t, r = self._blend(float(dt))
        return t - self.t0, r / np.maximum(self.r0, 1.0) - 1.0 + dr

    # ── the anomaly ──
    def _century(self, c: int) -> list[dict]:
        """The spells that begin in century c (0, 1, ...): at most one, keyed by seed and century."""
        if c not in self._spells:
            out = []
            u = rng.uniform(self.seed, "climate.spell", c, np.arange(5))
            if u[0] < SPELL_P:
                kind = ("cold", "warm", "dry", "wet")[min(3, int(u[1] * 4))]
                start = c * 100 + int(u[2] * 100)
                length = SPELL_YEARS[0] + int(u[3] * (SPELL_YEARS[1] - SPELL_YEARS[0]))
                size = float(u[4])
                dt = {"cold": -(1.2 + 1.4 * size), "warm": 0.8 + 0.8 * size, "dry": 0.3 * size, "wet": -0.2 * size}[kind]
                dr = {"cold": -0.08, "warm": 0.03, "dry": -(0.18 + 0.12 * size), "wet": 0.15 + 0.12 * size}[kind]
                out.append({"kind": kind, "start": start, "end": start + length, "dt": dt, "dr": dr})
            self._spells[c] = out
        return self._spells[c]

    @staticmethod
    def _ease(spell: dict, year: int) -> float:
        """0 to 1: eased in over the first quarter and out over the last."""
        span = spell["end"] - spell["start"]
        x = (year - spell["start"]) / span
        if x <= 0 or x >= 1:
            return 0.0
        return float(min(1.0, 4 * x, 4 * (1 - x)))

    def anomaly(self, year: int) -> tuple[float, float]:
        """(degrees, share of rain) in this year (less year 0's where anchored)."""
        dt, dr = self._raw(year)
        if self.anchored:
            dt, dr = dt - self.zero[0], dr - self.zero[1]
        return float(dt), float(dr)

    def _raw(self, year: int) -> tuple[float, float]:
        y = float(year)
        dt = sum(a * np.sin(2 * np.pi * y / p + self.phase[i]) for i, (a, p) in enumerate(zip(SWING, PERIODS))) * self.amplitude
        dr = sum(a * np.sin(2 * np.pi * y / p + self.phase[len(PERIODS) + i])
                 for i, (a, p) in enumerate(zip(RAIN_SWING, RAIN_PERIODS))) * self.amplitude
        for c in (year // 100 - 1, year // 100):
            if c < 0:
                continue
            for s in self._century(c):
                e = self._ease(s, year) * self.amplitude
                dt += s["dt"] * e
                dr += s["dr"] * e
        return float(dt), float(dr)

    def spells(self, until: int) -> list[dict]:
        """Every spell that began by year `until`, as plain records."""
        out = []
        for c in range(until // 100 + 1):
            for s in self._century(c):
                if s["start"] <= until:
                    out.append({"kind": s["kind"], "start": s["start"], "end": s["end"],
                                "degrees": round(s["dt"], 2), "rain": round(s["dr"], 2)})
        return out

    # ── what it does ──
    def factors(self, year: int) -> tuple[np.ndarray, np.ndarray]:
        """(farm, wild) multipliers over the world's rows for this year."""
        dt, dr = self.anomaly(year)
        if self.states:
            dt, dr = self.local(dt, dr)
        farm = 1.0 + dt * (COLD_GAIN * self.cold - HOT_LOSS * self.hot) + dr * DRY_GAIN * self.dry
        wild = 1.0 + WILD * (farm - 1.0)
        return np.clip(farm, FLOOR, CEIL), np.clip(wild, FLOOR, CEIL)

    def apply(self, year: int, conditions) -> None:
        farm, wild = self.factors(year)
        conditions.farm_factor = conditions.farm_factor * farm
        conditions.wild_factor = conditions.wild_factor * wild
        drowned = self.world.drowned
        if drowned.any():
            conditions.farm_factor[drowned] = 1.0
            conditions.wild_factor[drowned] = 1.0

    def summary(self, year: int) -> dict:
        dt, dr = self.anomaly(year)
        return {"degrees": round(dt, 2), "rain": round(dr, 3), "spells": self.spells(year)}
