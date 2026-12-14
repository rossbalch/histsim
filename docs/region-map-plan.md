# Plan: a detailed region map from the screen

Status: steps 1 and 2 built (14 December 2026): the selection box and a first picture (ground, sea with rims, wash, hill shade, coast, frame, title, scale, compass). The rest is not built. Asked for by the user with five reference maps (hand-painted fantasy atlases).

## What is asked
A function that makes a detailed, hand-drawn-looking map of the region on screen, inside a selection box that keeps an ISO A-series
ratio (1 : sqrt 2) and can be moved and resized over the atlas; one button then draws the region as a picture to look at, save as SVG
or print as PNG at a paper size.

## Is it possible
Yes. Everything such a map shows is already in the simulation or the bundle for the year shown; what is new is the drawing and the
selection box. The nearest existing parts are the atlas (`web/atlas.js`, canvas, with a close-detail layer in `web/detail.js`), the
circular region export (`core/src/region.rs`, `region_map.rs`: a map.svg of relief and overlays, with a text story) and the town
plan renderer (`core/src/townplan/`, which already makes large SVGs in layers with level of detail). The new map is a third,
separate drawing: a styled, symbol-based map made on the server, as the town plan is, for one box and one year.

## What the references show, and where each thing comes from
| In the references | From |
|---|---|
| Sea with banded coast glow, ripples, ships | land/sea raster and coast distance; seafaring lanes for the ships |
| Mountains as drawn peaks, snow caps, foothills as hump hills | relief and elevation raster, slope, temperature (snow line), mountain/orogeny ranges |
| Forests of drawn trees (round, pine, dead trees in the cold, palms and baobabs in the dry) | `woods.wooded` and the year's `cleared` share, climate class, rain, temperature |
| Desert dunes and rock | rain and temperature; the town plan's dune ground |
| Marsh, lakes, rivers that widen downstream, bridges and fords | wetland, river start/flow, routes crossing rivers |
| Roads and trade routes as pale lines | the year's routes and flows (width by flow), seafaring lanes |
| Settlements as little town pictures, castles, ruins, towers, mines, ports | the year's places (size, name, walls, capital), ruins from abandoned places, deposits and mines, volcanoes from hazards |
| Realm borders, shading, names in banners and curved capitals | realms and borders for the year, the realm's language for the names |
| Compass rose, scale bar, legend, title banner | scale from the box, the year, the realm names |
| Fog and mist along ranges, shadows | relief shading, drawn as a few soft shapes |

Names for mountains, seas, rivers, forests and deserts do not exist yet; they would be made as the town plan makes street names:
from words of the nearest language, with the kind word of that language ("river", "mountain") and the English beneath on request.

## How it would work
1. **Selection box** on the atlas: a rectangle locked to 1 : sqrt 2 (landscape or portrait, switchable), moved by dragging, resized
   from a corner at fixed ratio, drawn over the map with its size in km. Its corners give a latitude and longitude window.
   The atlas already knows its projection and zoom, so the box is stored as the map's own corners.
2. **Request**: `/api/history/regionmap?year=&lat=&lon=&width_km=&portrait=` returns an SVG (and `format=png&dpi=` later).
3. **Drawing on the server** (new `core/src/regionmap/`, laid out like the town plan: a `Plan`-like struct, a stream of its own so the
   same box and year give the same map, layers with class names for switches):
   - *Ground*: sample the elevation, water and climate rasters into a grid at the map's resolution (aim: about 6 to 10 m per paper
     pixel at A4 for a window of a few hundred km; the bundle's detail cells are the source, finer than the history's cells).
   - *Sea and coast*: contour bands from the water raster, drawn as 3 to 5 concentric tinted rims and ripples, the way the first
     reference does it.
   - *Land colour*: a soft parchment-to-green-to-ochre wash by temperature and rain, hill shading from the slope.
   - *Symbols*: peaks, hills, trees, dunes, reeds chosen by climate and relief, placed by a blue-noise sampler (Poisson disc) so
     they do not clump or line up; sorted by latitude so near ones overlap far ones; mountains drawn as ranges along ridges (the
     boundary data and the relief gradient give the ridge lines). Level of detail: far symbols merge into one path per tone, as in the
     great-city plans, so a whole continent stays a few MB.
   - *Water*: rivers as tapering strokes from the flow data, lakes, marsh, fords and bridges where a road crosses.
   - *Roads and borders*: routes by flow, realm borders as a dashed line with a soft tint, names along them.
   - *Settlements*: the town plan's own art at small size: a walled cluster for a city, a few roofs for a village, a tower, a castle
     for a capital; sized by population; named in its language; abandoned places as ruins; mines as pit heads; volcanoes.
   - *Furniture*: title banner (realm or region and year), compass rose, scale bar, legend, an optional graticule, and a margin
     so the page looks like paper.
4. **Page**: a "Region map" button beside the atlas export, the box, a style choice and layer switches; the result opens in a
   viewer (pan, zoom) with Export (SVG, PNG at A5, A4, A3, A2) like the town page.

## Style and size limits
- One style first (warm parchment, painted symbols, banded sea), set by a table so others (ink-only, modern) are later data not code.
- Size aim: under 8 MB at A3 for the densest window; a drawing time of a few seconds, the history's frame being already loaded.
- Deterministic: same box, year and style give the same file.
- A picture only. Nothing feeds back into the simulation.

## Steps
| # | Step | Check |
|---|---|---|
| 1 | Selection box on the atlas (ratio lock, move, resize, readout in km), request sends the window | box follows pan and zoom; ratio exact at the sphere's ends too |
| 2 | Ground, sea bands, land wash, hill shade | a flat map of a window looks painted, not a data plot |
| 3 | Rivers, lakes, marsh, roads, routes | rivers join and widen; roads cross at fords |
| 4 | Symbols: mountains, hills, forests, desert, by a blue-noise placer with merging | density and size by the zoom; no lines of trees |
| 5 | Settlements, ruins, mines, volcanoes from the year's data | places the atlas shows are all on the map, sized by people |
| 6 | Names, borders, banner, compass, scale, legend | no overlapping labels; names in the language of the place |
| 7 | Page: viewer, layer switches, export; size and speed pass; `docs/reference/region-map-design.md` | A3 under 8 MB; same file twice |

## Decisions for the user
1. **Resolution of the ground.** The history is on 20,000 cells (about 160 km apart at the equator); the bundle has 640,000 detail cells
   (about 28 km). A window of 300 km therefore has 100 detail cells. Finer land is invented by noise on top of the real elevation, as
   the atlas's close view already does. Recommended: reuse the atlas's close-detail noise so the map and the screen agree.
2. **Smallest window.** Below about 40 km the town plans are the better picture and settlements could be drawn as plans. Recommended:
   a minimum of 60 km; below it the button offers the town plan of the nearest place.
3. **Names for features** (ranges, seas, rivers). Recommended: made from the nearest language, English beneath, as for the town plans.
4. **Style.** Recommended: one painted-parchment style first.
5. **Order.** Recommended: steps as listed, step 1 and 2 together first, so there is a box and a first picture to judge the style by.
