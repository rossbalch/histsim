# Fantasy symbols (designed, not yet in the simulation)

Twelve landmark symbols are drawn in `web/symbols.json` (group `"fantasy"`), in the same 20 x 26 box and colour-variant form as the trees, so the atlas, the region map and the town plans can all draw them. Nothing places them yet: the simulation has no sites to put them on. They are meant mainly for the region map, and the atlas can show the grander ones at a distance.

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
| `fairy_ring` | a ring of toadstools in a glade; a thin place | red, purple, amber caps | region map |

## When the simulation gets sites

- Each site needs a place (cell), a kind, an age and a state (lived in, empty, ruined). A tower and a lair could be in use or abandoned; the same symbol with a `ruin` tint avoids new art.
- Candidate hooks already in the engine: the `magic` and `strain` layers (crystal nodes, portals, towers), `events.vents` (dragon lairs in volcanic hills), ruins of fallen towns (catacombs, temples).
- Place them with a rule like the shared tree rules (terrain, climate, distance from towns), seeded from the place so a window never changes them.
- A legend entry and a layer switch (`l-landmarks`) are needed on the region map.

Not drawn yet: a haunted hold, a giant skeleton, a shipwreck, a witch's hut, a bridge troll.
