# Town plans: how they grow (design reference)

Status: built, 14 December 2026. The plan that led here is `docs/town-growth-plan.md`; the dated steps are in `docs/journal.md`.
A town plan is a picture of one settlement in one year, drawn by `core/src/townplan/` from a spec made in `core/src/townview.rs`. It
is a picture only: the simulation has no districts or classes, and nothing here feeds back into it.

## Canvas and scale
- Canvas 4000 x 2828 units (ISO A-series ratio, landscape); one unit is one metre up to 50,000 people.
- Above that a city is laid out as one of 50,000, each drawn house standing for a block of homes: `metres_per_unit =
  sqrt(peak / 50,000)` (greatest drawn: 2,000,000). The scale bar and the page's text follow it.
- Level of detail (`coarse`, `light`): on views over 2,000 units wide trees are larger and fewer, every other contour is left out
  and contours are simplified; above 15,000 people far houses are plain roof polygons. A 50,000-person plan is 5 to 11 MB and draws
  in 1 to 5 s. Not done: true merged blocks.
- The streets are laid in fixed growth steps outward, so a town's early streets stay as it grows. Buildings may come and go.

## What a plan knows (`spec.town`, built in `town_of`)
The technologies the town knew that year, the faiths of its realm, its wealth (0 to 1), magic strength, mine output and the other
peoples living there. `spec.works` holds the names of its works in its own language (two meanings of its lexicon spoken together).
A spec without `town` draws as before.

## Works (`townplan/works.rs`)
A table of 32 works. Each lists the technologies of which the town needs one, the fewest people, one more for so many more, a
maximum and where it stands (market, among houses, edge, gates, river, quay). Taverns and inns, craft workshops (smith, potter,
weaver, dyer, tanner, carpenter, brewery, mason, apothecary, glassworks, papermaker, printer, clockmaker, foundry), civic and learned
halls (court, guildhall, school, library, university, bank, mint, hospital, baths, observatory), stores and yards (granary,
warehouse, shipyard), military (barracks, arsenal), magic and mining (mage tower, pit head), pest house. Also a district market for
each 8,000 people (to six), a fish market on a shore, a temple for each other faith and each 6,000 people (to eight), ward stones
where magic is 0.3 or more, and a precinct wall about the great temple. Labels give the town's own name with the English beneath.
All sit on free ground after the streets and houses, from their own random streams, in layer `l-works`.

## Districts (`townplan/districts.rs`)
Towns of 1,800 or more with a history have 3 to 12 districts. Centres are drawn from their own stream; the nearest decides a house's
district. Classes: noble, merchant, artisan, lower town, works, learned, garrison, foreign (one per other people). A class sets house
size, roof tone and a tint (`l-districts`). Wealth, capital status, river or shore, and technologies pick the classes.

## Page
`web/town.js` and `web/town.html`: layer switches for district colours and works besides the earlier ones; the facts text lists the
works, other peoples, faiths and the district colours.

## Scars, regime and height (`townplan/damage.rs`, `districts.rs`)
`spec.town.events` are the town's sack, razing, capture, battle, plague and great-hardship records of the last 150 years, read from the
annals; `spec.town.regime` is its realm's regime that year. Events become up to four scars, each burnt, ruined, rebuilding,
overgrown, rebuilt, emptied (plague) or common ground, by the time since and whether the town has shrunk; a place hash turns a
third of them to the other outcome so long-term results vary. The regime sets which classes come first and whether there is an
assembly hall or governor's hall. Where the ground varies by over 6 m, noble and learned districts take the high centres.

## Not done
Courts where it is hot, class variants by tradition, merged block polygons for the near-centre houses, and the page not yet seen
against a real history.
