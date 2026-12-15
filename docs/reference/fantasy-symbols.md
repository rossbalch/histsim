# Fantasy symbols (designed, not yet in the simulation)

Twenty-seven landmark symbols are drawn in `web/symbols.json` (group `"fantasy"`), in the same 20 x 26 box and colour-variant form as the trees, so the atlas, the region map and the town plans can all draw them. Nothing places them yet: the simulation has no sites to put them on. They are meant mainly for the region map, and the atlas can show the grander ones at a distance.

| Symbol | Stands for | Variants | Likely home |
|---|---|---|---|
| `wizard_tower` | a mage's tower or school: slim stone shaft, pointed hat roof with a star, a lit window | purple, blue, plum roof | region map, atlas when large |
| `portal` | a gate between places: stone arch with a glowing swirl | cyan, violet, green glow | region map, town plan (outside the walls) |
| `catacomb` | a burial mound with a barred door and a cross | grey, green-grey, tan | region map, near a town |
| `dragons_lair` | a crag with a glowing cave mouth and a dragon over it | brown, grey, tan rock | region map, atlas |
| `standing_stones` | a stone circle or ritual site | grey, green-grey, tan | region map |
| `ruined_temple` | broken columns on a plinth; an old cult or empire | pale stone, grey, sand | region map (could mark ruins of a lost realm) |
| `giant_tree` | a world tree or elder grove | green, violet, gold leaf | region map, atlas |
| `crystal_node` | a ley-line node or magic ore outcrop | cyan, violet, pink | region map (could follow the `magic` layer) |
| `cave_mouth` | a plain cave: shelter, lair, or way down | three greys | region map |
| `floating_island` | a sky island: grass top, small tree and hut, a waterfall off the edge, a shadow on the ground below | grey, blue-grey, brown rock | region map, atlas |
| `sunken_city` | a drowned city: a pool with a broken spire and pale walls under the water | blue, teal, indigo water | region map (in a lake or shallow sea; could mark a flooded realm) |
| `haunted_hold` | a ruined castle with crooked towers, eerie lit windows and a wisp | grey with green, violet or pale glow | region map, atlas |
| `witch_hut` | a thatched hut with a smoking chimney and a cauldron | green, violet, teal glow | region map, deep in woods or marsh |
| `giant_skeleton` | the bones of something huge: ribs, spine, skull | three bone tones | region map, dry or wild country |
| `shipwreck` | a broken hull with a snapped mast and torn sail | three woods | region map, coasts and shoals |
| `troll_bridge` | a stone arch bridge with a troll under it and a club on the rail | three stones | region map, where a road crosses a river |
| `gallows_tree` | a bare twisted tree with a noose and crows | three wood tones | region map, crossroads, battlefields |
| `obelisk` | a stepped pillar with glowing glyphs | cyan, gold, violet glyphs | region map, atlas |
| `colossus` | a huge broken statue, one arm gone | stone, grey, sandstone | region map (an old empire's mark) |
| `kraken` | a sea monster rising from the water: tentacles, eyes | purple, teal, red | region map and atlas, deep sea only |
| `tent_camp` | two tents, a fire and a banner: bandits, goblins or an army | banner red, blue, amber | region map, wild country |
| `lighthouse` | a coast light: striped tower, lit lantern, beams | red, blue, black stripes | region map, atlas on coasts |
| `barrow_mound` | a grave mound with a stone doorway, a standing stone and ghost lights | green with mint, lilac, cream lights | region map |
| `battle_field` | churned ground with crossed swords, a shield and a torn banner | banner red, blue, amber | region map (could mark a battle in the chronicle) |
| `monastery` | a walled cloister, a church with a cross and a bell tower | red, slate, brown roofs | region map, atlas |
| `dwarf_gate` | a great door in a mountain, one leaf open on firelight | bronze, steel, copper doors | atlas: already stands for deep (cavern) towns; region map |
| `fairy_ring` | a ring of toadstools in a glade; a thin place | red, purple, amber caps | region map |

## When the simulation gets sites

- Each site needs a place (cell), a kind, an age and a state (lived in, empty, ruined). A tower and a lair could be in use or abandoned; the same symbol with a `ruin` tint avoids new art.
- Candidate hooks already in the engine: the `magic` and `strain` layers (crystal nodes, portals, towers), `events.vents` (dragon lairs in volcanic hills), ruins of fallen towns (catacombs, temples).
- Place them with a rule like the shared tree rules (terrain, climate, distance from towns), seeded from the place so a window never changes them.
- A legend entry and a layer switch (`l-landmarks`) are needed on the region map.

Not drawn yet: a mage-school campus, a roc's nest, a leviathan skeleton, a burning forest, a frozen ship, a hanging city.

## In use

`dwarf_gate` is the one symbol already placed: on the realm map (atlas) a settlement with at least half its people living under the mountain is drawn as the gate, in place of the plain deep-town mark (larger for a city and for a capital). The town plan for such a town is the cavern plan.
