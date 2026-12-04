# M2 design: first drama

Builds on M1 (`m1-design.md`). The plan is `..\..\plans\Fantasy history simulator plan.md`.

**Done when:** a user forces an eruption and the branch visibly diverges while the earlier years are identical.

Scope: event log, magic field, eruption, curse winter, wild surge, director, trigger, rewind, branch, compare.

## Principles

- **One way in.** Every change from outside the rules is a command in one queue. Chance, the director and the user are senders. A later god game adds senders and command types, nothing else.
- **Replayable.** A run is its scenario, seed and command list. Replaying gives identical state. Adding a command must not reshuffle unrelated chance: draw only from `sim.rng`, keyed by system, year and thing.
- **Magic off** (`magic.enabled = false`) must leave peoples and tongues exactly as without the magic system, and magical events never happen or can be forced only by the user.

## Conditions: how events reach the peoples

`sim/conditions.py`:

```python
@dataclass
class Conditions:
    farm_factor: np.ndarray    # float64 (L,) multiplies what farming land supports this year; 1 = normal
    wild_factor: np.ndarray    # float64 (L,) same for gathering and hunting
    species_factor: np.ndarray # float64 (S, L) further multiplier per species (magic)
    death: np.ndarray          # float64 (L,) share of everyone killed outright this year, 0..1
```

`Peoples.step(year, comm, conditions=None)`: with `None`, results are bit-for-bit those of M1. Deaths apply before growth; a species wiped out in a cell sets `comm` to -1. Falling support must push people to move or die within a few years, not instantly.

## Events

`sim/events.py`:

```python
class Events:
    def __init__(self, world, scenario, seed, magic): ...
    log: list[dict]            # append-only; every event that happened
    def step(self, year, peoples, commands: list[dict]) -> Conditions
    def sites(self, kind) -> ...        # plausible places, for the director and the viewer
    def state(self) / load(state)
```

Event record: `{"id", "type", "year", "month", "lat", "lon", "row", "radius_km", "size", "origin": "chance"|"director"|"user", "causes": [event ids or strings], "effects": {"deaths", "people_affected", ...}, "name"}`. `effects` fills in as the event runs and is final when it ends (`"ended": year`).

Command: `{"type": "eruption"|"curse_winter"|"wild_surge", "year", "row" (or "lat","lon"), "size" (1..4, optional), "month" (optional)}`. A command for a year takes effect in that year's step. Missing fields are filled by keyed chance.

- **Eruption.** At volcanic cells (`world.volcano`). Near the vent: deaths and burial. Ash drifts downwind using the cell's wind for that month (`bundle["wind_u"]`, `["wind_v"]` if present), cutting harvests along the plume, fading over years. Large ones cool the world for a few years, more toward the poles, hitting harvests through the bundle's climate cases (`bundle["capacity"][case, 15]` ratios against the base case, interpolated in dT). Ash may enrich soil mildly later.
- **Curse winter** (magical). A region far colder for several years.
- **Wild surge** (magical). Local destruction, people killed or driven out, and a lasting change to the magic there.
- **Rates.** Chance events use a base frequency per hazard times `events.rate.<hazard>`; 0 switches a hazard off. Eruption size follows a steep distribution.
- **Director** (`events.director`). Occasionally chooses among plausible events to make a story: for example waking a volcano near the most crowded land, with a quiet spell after a big blow. Never impossible ones. Origin `director`.

## Magic

`sim/magic.py`:

```python
class Magic:
    def __init__(self, world, scenario, seed): ...
    strength: np.ndarray   # float64 (L,) 0..1, the field
    strain: np.ndarray     # float64 (L,) 0..1, built up by use
    def step(self, year, peoples) -> None
    def species_factor(self) -> np.ndarray   # (S, L) support bonus from magic, by magic_affinity
    def state(self) / load(state)
```

- Strong along plate boundaries (`bundle["boundary"]`), hotspots (manifest), volcanoes and some rock types; `abundance` sets how widespread, `strength` how large the effects.
- Use (people × affinity × field) builds regional strain; strain decays; `cost` scales build-up. Strain and `volatility` raise the chance of wild surges and curse winters there, and a surge releases it. This loop is the point.
