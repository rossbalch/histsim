# Economy: made goods, technology, trade and wealth

Code: `histsim/sim/economy.py` (the `Economy` class), `histsim/sim/industry.py` (35 recipes), the tech ladder in `histsim/sim/commodities.py` (42 technologies in six ages). Switch: `[economy] enabled = true` in the scenario (`poc.toml` has it on). With it off every factor it adds is exactly 1, and the main world's fingerprint is unchanged (mining on, economy off: `a72e59ff78427a36`).

Tests: `tests/test_economy.py`.

## What it does

Every 10 years, right after the trade routes are rebuilt, each settlement gets:

1. **Supply** of each raw good from its hinterland (the share of cells that can make it, saturating).
2. **Access** to goods it cannot make itself, relaxed over the trade routes. Bulky goods and perishables lose reach quickly; sea hauls are four times cheaper than land (`SEA_HAUL` 0.25).
3. **Known technologies**, a 0/1 table of places by technology.
4. **Made goods**: a recipe (cloth, wine, bronze, steel, arms, ships, potions...) is made where its technology is known and its inputs are had (geometric mean of the inputs' access, two passes so made goods feed other made goods). Bronze needs copper, tin and fuel; tin and copper rarely lie together, so bronze needs trade. Charcoal is bulky, so furnaces sit by the wood.
5. **Wealth** 0 to 1 (median about 0.5): made goods weighted by scarcity and quality grade, plus access to goods (`W_ACCESS`), plus a commerce term (how well the place's goods complement its trade partners'), plus a bonus for river mouths and harbours.
6. **Arms** from the best arms recipe it can make (bronze arms few, iron many, steel late).

## How technology arises (the mix the user asked for)

Technology mostly arises where the inputs are abundant, rarely where people buy the inputs regularly by trade, and it tends to leap. Five mechanisms run each decade, per place and technology whose prerequisites are known:

| Mechanism | Chance | Notes |
|---|---|---|
| local | `LOCAL` 3e-3 × abundance of the technology's inputs | the main route |
| trade | `TRADE` 0.4 × regular flow of the inputs | rare, scaled by how much of them arrives by trade |
| spread | `SPREAD` 0.10 along routes from a place that knows, × `FRICTION` 0.4, reach by size | needs a carrier |
| leap | `LEAP` 0.04, one prerequisite missing, at most one age past the best known | jumps ahead of the staircase |
| cascade | `CASCADE` 0.25, up to 2 | a find that opens a neighbour technology at once |

A discovery starts a **ferment**: for 80 years (`FERMENT_YEARS`) the place's chance is four times higher (30 % of finds). Knowledge can be **lost** in places far too small (below `LOSS_BELOW` of the age's reference size) with no neighbour who knows. Farming, irrigation and spellcraft are set exactly from the simulation; seafaring and delving are OR-ed with it; foraging is always known.

Grounding from the Grainbound material: invention happens first where the inputs are local; spread needs supply chains and carriers and loses force with distance; sea transport is far cheaper than land; metals form a staircase gated by fuel and knowledge; wealth feeds city size, which feeds trade flow, which feeds wealth.

## Wiring into the rest of the simulation

- **Settlements**: target size multiplied by `1 + 0.6 × (wealth − 0.5)`.
- **Trade**: the flow's "difference" term is half the old resource difference and half `economy.complement`, so places trade for what they lack in goods and made goods.
- **Realms**: might multiplied by `(1 + 0.5 × arms)` and `(1 + 0.3 × (wealth − 0.5))`.
- State is saved in keyframes, restored and forked like the other parts; the digest includes the economy arrays when it is on.

## Measurements (main world, seed 1, 4000 years, economy on against off)

| | on | off |
|---|---|---|
| places at 4000 | 933 | 928 |
| size Gini | 0.719 | 0.692 |
| top-10 % share of people | 0.583 | 0.557 |
| realms alive / ever | 56 / 139 | 56 / 103 |
| wars | 359 | 288 |
| wealth sd / Gini | 0.195 / 0.214 | — |

The economy makes wealth and size concentrate a little more, and raises the number of wars and short-lived realms. The richest 10 % of places are 4 to 5 times the mean size (positive feedback), but the twelve richest places are a mix of coast, river and inland, large and small, so size is not the whole story.

Discoveries by mechanism over the run: spread 8,128, cascade 837, local 520, leap 38, trade 12. First finds: carpentry 1230, pottery 1590, herding 1650, iron-working 2280, steelmaking 2550, bronze-working 2950 (late, only one place), blast furnace 3000, electrolysis 3310, glassmaking 3820 (four places). At 4000: 124 places make iron arms, 105 steel arms, none bronze arms.

## Limits

- The magic layer is fixed at its starting strength when the economy is built.
- Bronze almost never arises (tin is far from copper and the gates are strict); glassmaking is also rare. Both could be eased with a larger `LOCAL` or a lower input threshold if wanted.
- Technology finds do not yet appear in the chronicle.
- The trade mechanism is rare (12 finds), as asked, but is the least tested.
- Goods do not yet raise farm capacity (no iron plough) and characters have no skills from practice.
