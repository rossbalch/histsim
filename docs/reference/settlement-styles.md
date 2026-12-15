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

- **A species** has a style: the scenario's `style = "..."` if given (one of the six above), otherwise the one its traits give (`Species::settlement_style` in `core/src/scenario.rs`, first rule that fits in the order delve, tide, steppe, desert, sylvan, else common).
- **Unique peoples** are given a style when they are generated, from the home they were made for (`unique()` in `core/src/app.rs`; no random draw is spent on it): open grassland steppe, deserts desert, rainforest and cool woodland sylvan, marshes and coasts and islands tide, high mountains delve, the rest common.
- **A people** (a language) builds in a style of its own, kept in the culture layer as one more choice beside its dress (`dwelling`, the last of `culture::SLOTS`). It is chosen like the rest: at its founding by how well each style fits (a style is favoured by the share of its speakers who are of a species of that style, and a little by the land: high ground for the gate, woods for tree houses, a wet coast for stilts, dry heat for domes, grass and herds for tents), carried to a daughter language, and then free to change.
- **A settlement** takes the style of the language spoken in it that year (`views::place_style`, with `Culture::dwelling_at` giving the style as it stood in any recorded year); where no language is spoken, that of the species with most people there. The atlas draws `home_<style>_<tier>` from `web/symbols.json` (`peopleMark` in `web/atlas.js`), the region map the same.
- The delvers' gate follows the people, not the cave: only a `delve` people draws it. Deep (cavern) towns of a people that is not delvers keep the plain deep-town mark on the atlas.

## Cultural change

The culture layer already lets a people's dress change with its land and by borrowing from its trade partners, rulers and neighbours (and drift), and records each change with its cause. Homes ride on the same machinery, so a style changes in the same ways and is told in the same place (the people's dress history, in the region text and the chronicle book: "Came to build their homes on stilts over the water, as the Atobi did (their neighbours)"):
- a people that takes up with a land that suits another style, or that borrows from a ruler, a trading partner or a neighbour who builds another way, can come to build that way;
- every style stays possible for every people (a floor of 0.2 in the fit), so a style taken up is kept rather than reverted at once; a re-pick favours the style of its own speakers, so it slowly drifts back over centuries;
- the culture layer reads the history but nothing reads it, and its chance is its own (`culture.*`), so none of this changes the simulated history or any other draw.

A save with state of an earlier version is played again instead of read (`STATE_VERSION` 2), because the culture layer now holds one choice more.

## Where it is drawn

- **Realm map (atlas)**: `peopleMark` in `web/atlas.js`.
- **Region map**: `places` in `core/src/regionmap.rs` draws the same symbols for a town of a people with a style (1.5 to 3 times the symbol's size by town size, with a gold crown on a capital); a `common` town keeps the cluster of roofs. Both read the style from `views::place_style`.

## Not yet

- **World viewer** still draws the plain marks.
- **Town plans**: the plan's materials and `tradition` already follow climate and family; a style could set them too (tide: stilts, sylvan: tree houses). The plan's `tradition` and the culture's dwelling should share one source.
- **The chronicle timeline** has no event of its own for a style change; the change shows in the people's dress history only.
