# Settlement styles: how a people's towns are drawn

A settlement is drawn in the style of the people who live in it, so the realm map shows who lives where without turning on the Peoples layer.

## The styles

| Style | Look | Symbols | Who gets it by default |
|---|---|---|---|
| `common` | the plain village, town, city and keep marks (`Lore.settlement`) | none | everyone else |
| `delve` | the gate in the mountain, larger for a city and for a capital | `dwarf_gate` | `delving` of 0.5 or more |
| `sylvan` | tree houses: one tree, two with a rope bridge, a great tree with a hall | `home_sylvan_village / town / city` | rain they like from 900 mm, and `farming` 0.6 or less |
| `tide` | huts on stilts over water, a pier and boat, a sea wall with a light | `home_tide_*` | `seafaring` 1.6 or more |
| `desert` | domes and a palm, a walled city with a great dome and minarets | `home_desert_*` | little rain (middle of their range under 450 mm) and heat to 30 C |
| `steppe` | felt yurts, a standard, a gold great hall among yurts | `home_steppe_*` | `movement` 1.5 or more and `farming` 0.4 or less |

A capital takes a gold crown over its mark in any style. A metropolis uses the city symbol, drawn larger.

## How a settlement gets its style

- Each species has a style: the scenario's `style = "..."` if given (one of the six above), otherwise the one its traits give (`Species::settlement_style` in `core/src/scenario.rs`, first rule that fits in the order delve, tide, steppe, desert, sylvan, else common).
- A settlement takes the style of the species with the most people in its row, written into the network as `style` (`views::network`), and the atlas draws `home_<style>_<tier>` from `web/symbols.json` (`peopleMark` in `web/atlas.js`). Deep (cavern) towns of a people that is not delvers keep the plain deep-town mark.
- The delvers' gate follows the people, not the cave: only a `delve` people draws it.

## Unique peoples

Generated peoples (`app.rs`) get their traits at generation time, so they get a style by the same rule. Their drawn traits sit near the human middle, so most come out `common`. Generation should set `style` outright for some, picked from the climate and body of the homeland they were generated for: wet woods give sylvan, a long coast gives tide, dry heat gives desert, open grass gives steppe, and a high range gives delve. That is not built; for now set `style` in the scenario.

## Cultural evolution (not built)

A style should be able to change over a run, because a people's way of building follows where it settles and what it learns:
- a people that moves to a new climate for a long time takes that climate's style (the town plans already pick a street `tradition` by climate and family: the two should share one source);
- a people that conquers or is ruled by another can take on its style in some towns;
- the change would be an event in the chronicle ("the Atobi began to raise their houses on stilts") and the style per place would then be stored in the frame rather than derived from the species.

## Where it is drawn

- **Realm map (atlas)**: `peopleMark` in `web/atlas.js`.
- **Region map**: `places` in `core/src/regionmap.rs` draws the same symbols for a town of a people with a style (1.5 to 3 times the symbol's size by town size, with a gold crown on a capital); a `common` town keeps the cluster of roofs. Both read the style from `views::place_style`.

## Not yet

- **World viewer**: still the plain marks.
- **Town plans**: the plan's materials and `tradition` already follow climate and family; a species style could set them too (tide: stilts, sylvan: tree houses).
