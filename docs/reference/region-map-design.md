# Region map: how it is drawn

A painted map of any window of the world, in the ratio of A-series paper (1 : 1.414), drawn on the server from the engine's frame
for a year (`/api/history/regionmap?lat=&lon=&width_km=&portrait=&year=`). Code: `core/src/regionmap.rs`; the box and dialog on the
atlas page: `web/regionbox.js`. The plan it followed: `docs/region-map-plan.md`.

## The window
Azimuthal equidistant about the centre (the projection of the region export), 20 to 12,000 km across, landscape 2000 x 1414 or
portrait 1414 x 2000 drawing units with a 46-unit margin. Below about 60 km the town plan is the better picture.

## Layers (the class names the page switches)
| class | what | from |
|---|---|---|
| `l-ground` | one embedded PNG (about 950 x 660 cells): sea by depth and distance from shore, land by rain, temperature and height, hill-shaded from the north-west, tinted 16% by realm | bundle rasters, world climate, frame realms |
| `l-sea` | three pale rims at fixed widths from the shore | distance field |
| `l-coast` | the shore in ink | land field |
| `l-borders` | each realm's border in a dark shade of its colour, dashed over a pale halo, on land only | frame realms |
| `l-symbols` | mountains, hills, broad-leaved trees, pines, dunes, marsh reeds and water; one path per tone | ground under each symbol |
| `l-lakes` | lake shores in ink over a pale band | raster lake mask |
| `l-lakenames` | the names of lakes of three raster pixels (about 1,100 km2) or more, whole in the picture, kept clear of each other (16 at most) | coined (below) |
| `l-banners` | a pole and the realm's arms over its capital | frame standing |
| `l-rivers` | the bundle's river lines with enough flow for the window, wandering and widening downstream | bundle |
| `l-realms` | realm names in spaced capitals | frame standing |
| `l-roads` | land routes (pale with dark edge, busier wider) and sea routes (dotted) | frame routes |
| `l-ruins` | a broken wall, named in windows under 3,000 km | annals (`abandoned`) |
| `l-mines` | crossed picks, one to a patch, at most 40, windows under 4,000 km | frame mining |
| `l-volcanoes` | a cone, red crater, smoke | the world's vents |
| `l-places`, `l-names` | villages, towns, walled cities, capitals with their names, greatest first, kept clear of each other (60 icons) | frame towns |
| `l-legend` (with each realm's arms), `l-title`, `l-scale`, `l-compass` | plates and furniture | window |

## Mountains follow the terrain
A mountain is a peak of the terrain itself: a cell of the drawn elevation (the raster plus its noise) that is at least 1,000 m and
at least 40 m above the average of its surroundings. Peaks are taken highest first and kept a fixed ground distance apart
(39 km, a peak to about 1,500 km2 of mountain ground), so the count follows the mountainous ground: a window a quarter of the area
holds about a quarter of the peaks (a test window gave 626, 180, 43 and 8 at 2,400, 1,200, 600 and 300 km). A symbol is wider than the
spacing (1.35 times, 0.6 to 1.5 times by the peak's height) so neighbours overlap into a range; zooming in makes the same peaks
larger, not more of them. The spacing is held between 10 and 200 drawing units, so a window under about 250 km shows slightly more
peaks than the terrain's own. A peak whose base would touch a lake or the sea is dropped; other symbols keep 5 units off lakes.

## Lake names
The simulation names no lakes, so they are coined for the map as the history coins place names (`Tongues::coin_place_for` with the
`lake` mark): a word for a lake joined to a word that marks it, in the language of the land beside the lake (or, in land no one
speaks in, of the nearest land that is spoken in). The name is seeded by the lake's lowest pixel in the world raster, so a lake keeps
its name in every window and year (the language, if it changes, changes the name with it). Nothing is recorded in the history.
Bigger lakes get bigger letters; the name sits over a wide lake and above a small one.

## Arms
Each realm bears arms made from its id and colour: one of six divisions (plain, pale, fess, bend, chevron, saltire) and one of six
charges (star, crescent, tower, tree, sun, cross), tinctures chosen to read against the field. They show in the legend and as a banner
over the capital.

## Rules that keep it steady
- Deterministic: the same window and year give the same file. Noise is a function of place on the globe (a 3D value noise on the unit
  vector), so a coast looks the same in any window that holds it.
- Land finer than the 19.5 km raster comes from noise on the real elevation; ground colour from the world's climate read through a
  wobble so its cells do not show; a bilinear sample's hill shade shows the raster as a grid, so a Catmull-Rom sampler is used.
- Symbols are placed on jittered grids (10 to 24 units), accepted by the ground and a clumping noise, sorted top-down so nearer ones
  overlap; they keep 17 units clear of towns.
- Nothing here touches the simulation or its random stream.

## Page
The atlas button "Region map..." lays a frame over the map (move by its title bar, resize by its corner, ratio kept, Turn for
portrait, km across read at its centre). "Draw map" shows the picture inline with a switch for each layer it has; Save as SVG keeps
only the layers switched on; Save as PNG at Screen 1,600, A4 3,508, A3 4,961 or A2 7,016 px on the long side.

## Measured (long history, Year 6000)
1,200 km window: 1.9 MB, 1.2 s. 4,000 km: 2.8 MB, 0.8 s. Aim was under 8 MB at A3 and a few seconds; both met.

## Not done
Other styles (the palette is code, not yet a table); marsh is only reeds on the ground, with no marsh edge line; lakes are named only as coined above, and not recorded.

## Shared symbols

Trees, volcanoes and fields come from `web/symbols.json`, the one file the atlas (`Path2D`), the region map and the town plans (`core/src/symbols.rs`) read. A tree is picked by the rules in it (mean temperature C, rain mm a year, weight, density), so a place has the same kind of tree on all three maps. Add a symbol by adding its paths there.

### Woods

Where the dense trees (broadleaf, conifer, jungle, birch, bamboo) stand thickly the region map draws a wood, not scattered trees: one fused canopy (a path of crowns, outlined once, so the edge scallops and the ground is gone; triangles for conifers), single trees along its rim, and clumps of five crowns (`grove_*` in `web/symbols.json`, group `forest`) through its middle, all set from the back forward. The kind of tree follows a smooth noise over the climate's choices, so a wood is one kind over a stretch; patches vary in shade. Crowns are whole-number moves relative to the last, which keeps a continent's woods to about a megabyte. Palms, acacias, olives, cypresses, scrub and tundra keep the scattered trees. The atlas puts a fused canopy under its trees wherever three or more thick-climate trees stand together.
