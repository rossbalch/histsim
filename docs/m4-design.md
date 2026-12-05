# M4 design: seafaring, then kingdoms

The contract between the parts being built. Numbers are starting points for the builder to tune and record as constants.

## Rules that bind every part

- Deterministic. Chance only from `sim.rng`, keyed by system, year and place or identity. No global random state, no iteration over sets whose order could vary.
- One-year steps. Everything that changes is in `state()` / `load()`; a resumed run equals a straight one (fingerprint test).
- Nothing is placed by hand. No named species, places or kinds of society in code; leanings come from species traits.
- With the part switched off in the scenario, the history is bit for bit the one commit `ae65882` gives. The new sections default to off when absent (`scenario.seafaring`, `scenario.kingdoms`; species traits `seafaring`, `warlike`, default 1).
- Frames (snapshots) are never altered once made. Keep memory and time modest: measure on `worlds/poc` and report.
- Plain words in anything the user reads. NumPy only; nothing may be downloaded or installed. No commits.

## Part A: seafaring (builder A)

Today every coast pair within 280 km is crossable from year 0 and nothing farther ever is. Make crossing water something peoples learn.

| Stage | Name (suggestion) | Longest crossing |
|---|---|---|
| 0 | rafts | about 90 km |
| 1 | boats | 280 km (today's sea hops) |
| 2 | sailing ships | about 900 km |
| 3 | ocean-going ships | about 2,500 km |

- Knowledge is per species and land row (a level), meaningful where people live by or can reach the sea.
- **Invention** is emergent and rare: needs a coast and enough people; helped by water in sight (many islands or shores to reach), river mouths, forest for timber, crowding and the species' `seafaring` leaning. Stage 2 needs farming and a real port town; stage 3 needs a large trading port that has had ships for centuries. Different seeds and worlds should invent in different places at different times.
- **Spread** along coasts, across the water they can already cross, and along trade routes; slower between species. Knowledge goes when the people go.
- **Effects.** Which water is crossable decides: migration and settling of empty shores (long voyages send whole founding parties, conserving people, carrying community, farming and techniques), farming contact, language contact (an uncrossed strait separates tongues), trade routes (including long lanes), and through trade, borrowed words and plague.
- `World` stays fixed for a run: build crossing needs and long lanes there (lazily if costly) without changing the existing edge arrays' meaning when seafaring is off.
- A log of firsts for the chronicle: `seafaring.log`, records `{"year", "species", "stage", "row", "how": "invented" | "learned", "first": bool}` (only inventions and a species' first learning of a stage need records).
- For the viewer: `seafaring.frame()` with the level per row (best of the species there), and the lanes in use; routes keep their `sea` flag.
- Owns: `sim/seafaring.py`, `sim/world.py`, `sim/peoples.py`, `sim/trade.py`, `sim/tongues*.py`, `sim/engine.py` (wiring, state, digest, frame, a `sea` layer in `Runner.layer`, log in a question), `tests/test_seafaring.py`, `tests/fixture.py`. Does not touch `sim/settlements.py`, `sim/scenario.py`, `web/`, or any file of builder B.
- **Done when:** on `poc`, land that nobody can reach with today's fixed crossings is settled only after ocean-going ships; inventions differ between seeds; with seafaring off the history equals `ae65882`.

## Part B: kingdoms (builder B)

- **Realms** emerge from settlements: a large farming town may come to rule its neighbours. A realm has a permanent id, a name from its rulers' language, a ruling species, a capital, member settlements, founding and ending years, and a faith (or none). Its land is its members' trade hinterlands (`trade.territory`), so borders follow rivers, mountains, travel cost and sea lanes. Without trade there are no realms.
- **Rulers** have a permanent id, a name, a few traits, a reign and an end (age by species lifespan, war, rising, plague).
- **Growth** by joining (willing or cowed neighbours) and by conquest. Distance from the capital, other species, tongue and faith make holding harder.
- **War** between neighbours with cause; strength from people, techniques, magic, distance, the ruler and the species' `warlike` leaning. Wars kill, ravage harvests, cause flight, sack and sometimes destroy towns. Deaths go through `Conditions` in the next step (`death` per row, `farm_factor`), never by editing populations behind the peoples' back.
- **Collapse and renewal:** strain from size, succession, defeat, famine, plague and disaster; risings, splits, falls. Success criterion: many realms rise and fall; neither one eternal world empire nor nothing. Measure across seeds.
- **Faiths** arise (often in hard or wondrous years), spread along trade and rule, split, and die; they shape loyalty and war.
- **Language:** rule gives contacts from the rulers' tongue to subjects' (and faith its words), returned as `(from community, to community, strength)` so the engine can merge them with trade's before `tongues.set_contacts`.
- **Annals and chronicle.** One append-only log of what happened, each record with id, year, kind, the realms, rulers, faiths and settlements involved, figures, and `causes` (ids of earlier annals or events). A chronicle turns records into plain English sentences by templates (several per kind, picked by keyed chance).
- **Why is this a ruin?** For any settlement: its story in order (founded, named, joined or conquered, struck, sacked, abandoned, resettled), with the chain of causes, readable by someone who has seen nothing else. This must also work for towns that fail without war (record the likely cause: plague, eruption, drought, loss of trade, war). Towns must in fact fall sometimes: today none does.
- **God game door:** forcing happenings (`unrest` in a realm, `war` between two, a `prophet` in a town) are commands in the same queue.
- Interface the engine will call (propose changes if a better one is needed):
  - `Realms(world, scenario, seed)`; `step(year, peoples, comm, settlements, trade, tongues, events, magic)` after trade;
  - `pressures(conditions)` before `peoples.step`, applying war deaths and ravaged fields;
  - `contacts(comm)`; `frame()` (owner realm per land row as int16, realms and their figures, faith per row); `state()`, `load()`;
  - `realms(year=None)`, `realm(id)`, `ruler(id)`, `faiths()`, `story(settlement_id)`, `chronicle(since, until, realm=None, most=...)`;
  - `check(command)`, `command(command)` for the three forced happenings.
- Owns: `sim/realms.py`, `sim/faiths.py`, `sim/annals.py`, `sim/chronicle.py`, `sim/settlements.py` (sacking, history, falling), `sim/events.py` only for small read hooks, `tests/test_realms.py`. Does not edit `sim/engine.py`, `server.py`, `scenario.py`, `web/` or builder A's files: hand back the exact wiring needed, and test with a small driver of your own.
- Settlement changes must obey the "off means unchanged" rule.
- **Done when:** realms rise and fall, and asking about a ruined city explains why.
