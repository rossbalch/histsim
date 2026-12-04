# M3 design: a connected world

Builds on `m1-design.md` and `m2-design.md`. The plan is `..\..\plans\Fantasy history simulator plan.md`.

**Done when:** a plague travels the trade routes, and borrowed words follow them too.

Scope: settlements, trade routes, borrowing along trade, drought, plague, and a check that the language family tree can be recovered from the words.

## Principles

Those of M2 hold: one command queue, replayable from keyed chance and saved state, permanent IDs, everything a layer adds can be switched off. With no trade there is no change to the languages.

## Settlements (`sim/settlements.py`)

Places where people gather, emerging from the population, never placed by hand.

```python
class Settlements:
    def __init__(self, world, scenario, seed): ...
    def step(self, year, peoples, comm, tongues) -> None
    items: ...                    # every settlement ever: permanent id, row, founded, abandoned (None while lived in),
                                  # species, size (people), name, name meaning, naming language
    def living(self) -> list[dict]  # JSON-serialisable
    def state(self) / load(state)
```

- Founded where enough people live within reach and the spot is favoured (river, confluence or mouth, coast, good soil, a pass), spaced from stronger neighbours. Farming land gives most of them; rare gatherer sites are fine.
- Grows and shrinks with the people around it; abandoned when they go, keeping its name as a ruin; may be resettled (same id).
- Named by the people living there from `tongues.place_name(species, row)`. The stored name is as given; the viewer may ask for its present form.
- Takes no people out of the cells: size is a share of the population around it, not a second count.

## Trade (`sim/trade.py`)

```python
class Trade:
    def __init__(self, world, scenario, seed): ...
    def step(self, year, settlements, peoples) -> None
    def routes(self) -> list[dict]   # {"a", "b" (settlement ids), "flow" 0..1, "cost" km of easy travel, "path": [rows], "sea": bool}
    def neighbours(self, settlement_id) -> list[(other_id, flow)]
    def contacts(self, comm) -> list[(from_comm, to_comm, strength)]   # for the languages
    def state() / load(state)
```

- Routes are least-cost paths over `world` edges (`edge_travel`, rivers and coasts cheaper, sea hops dearer but possible), between nearby settlements within a cost limit. Paths over unchanged ground may be cached; the cache must not affect results.
- Flow from the sizes of both ends and the cost between them, with some difference of what each has (climate, resources in `bundle["resource"]` if present) adding to it.
- Contacts: for the ends of each route (and perhaps resting places on it), the communities there, stronger from the larger to the smaller.

## Borrowing (`sim/tongues.py`)

`Tongues.set_contacts(list of (from_comm, to_comm, strength))` replaces the standing long-range contacts. They feed borrowing of words (and weakly nothing else unless justified), are part of `state()`, and with an empty list results are bit-for-bit as before. Borrowed words count as `borrowed`, never `shared`.

## Drought and plague (`sim/events.py`)

- **Drought** (natural): a region, one or more years, harvests cut following the bundle's drier climate cases; likelier where rain is marginal.
- **Plague**: arises in large, busy settlements; carried along trade routes (and to the country round each stricken place) year by year; kills a share that depends on the disease and crowding; survivors resist for a while, fading over generations; ends when it has nowhere left to go. May or may not cross between species, by the disease. The event record keeps its path: which settlement, which year, from where.
- Commands `{type: "plague"|"drought", row | settlement, size, ...}`; without trade routes a plague stays local.
- Events gets the network as `events.network` (the Trade object) and `events.places` (the Settlements object), set by the engine; both may be None.

## The year, in the engine

magic → events → magic factor → peoples → events.after → settlements → trade (every few years) → tongues contacts → tongues.

## Check: can the tree be recovered?

The plan named LingPy for this. It is not installed, so a small check of our own: build a tree from shared-root distances between living languages (UPGMA) and compare it with the true family tree (share of true splits recovered), reported alongside the same measure for shuffled labels.
