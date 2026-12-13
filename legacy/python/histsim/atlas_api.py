"""What the realm map (web/atlas.js) asks the history for, beyond the layers every viewer uses:

- `marks(runner, year)`: the wars under way in a recorded year, and the troubles of the 50 years before it (quakes,
  eruptions, floods, plague, famine, battles, towns taken, risings...) with where they happened, for the map's badges.
- `society(runner, query)`: a few ordinary people of one map tile, drawn as the faces sheet draws them, each with a
  name in their own tongue, an age and a trade that suits the place; and a short account of the tile.
"""
from __future__ import annotations

import numpy as np

from .sim import rng

MARK_WINDOW = 50             # years before the year shown whose troubles are marked (one frame)
MARK_MOST = 400              # ... at most this many, the latest kept
TROUBLES = ("earthquake", "eruption", "flood", "river_moved", "sea_rose", "sea_fell", "plague", "famine", "shortage",
            "battle", "taken", "rising", "coup", "unrest", "sundered", "realm_fell", "bankruptcy", "succession_crisis")
FOLK = 5                     # people in a society view
TOWN_TRADES = ("smith", "merchant", "weaver", "potter", "scribe", "priest", "town guard", "innkeeper", "mason", "baker",
               "carpenter", "tanner")
FARM_TRADES = ("farmer", "farmer", "farmer", "herder", "miller", "farmhand", "midwife", "brewer")
WILD_TRADES = ("hunter", "gatherer", "herder", "trapper", "storyteller", "healer", "tracker")


def _where(sim, a) -> list | None:
    """Where a record happened: its first town, else its first realm's capital."""
    from .server import _at_settlement
    for i in a.get("settlements") or []:
        at = _at_settlement(sim, i)
        if at:
            return at
    for r in a.get("realms") or []:
        try:
            capital = sim.realms.realm_list[r]["capital"]
        except (IndexError, KeyError, AttributeError):
            continue
        if capital is not None:
            at = _at_settlement(sim, capital)
            if at:
                return at
    return None


def marks(runner, year) -> dict:
    from .server import _told
    with runner.lock:
        sim = runner._need()
        until = int(runner.frame_at(year)["year"])
        if not sim.kingdoms:
            return {"year": until, "wars": [], "troubles": []}
        every = sim.realms.realm_list
        wars, since = [], until - MARK_WINDOW
        for w in sim.realms.war:                        # fought in the window: wars here last a few years, frames 50
            if w["began"] <= until and (w["ended"] is None or w["ended"] > since):
                over = w["ended"] is not None and w["ended"] <= until
                wars.append({"id": w["id"], "a": w["a"], "b": w["b"], "began": w["began"],
                             "ended": w["ended"] if over else None, "outcome": w["outcome"] if over else None,
                             "a_name": every[w["a"]]["name"], "b_name": every[w["b"]]["name"],
                             "a_at": _where(sim, {"realms": [w["a"]]}), "b_at": _where(sim, {"realms": [w["b"]]})})
        teller = sim.realms.teller(sim.settlements, sim.events)
        troubles = []
        for a in sim.realms.annals.log:                 # (in order of years)
            if a["year"] <= since or a["kind"] not in TROUBLES:
                continue
            if a["year"] > until:
                break
            at = _where(sim, a)
            if at is None:
                continue
            told = _told(sim, teller, a)
            told["at"] = at
            troubles.append(told)
        return {"year": until, "window": MARK_WINDOW, "wars": wars, "troubles": troubles[-MARK_MOST:]}


def _trade(sim, frame, s: int, row: int, child: bool, age_share: float, key: int, towns: set, warring: set) -> str:
    u = rng.uniform(sim.seed, "atlas.trade", 0, [key, key + 1, key + 2])
    if child:
        return "child"
    if age_share >= 0.8:
        return "elder"
    owner = frame["realms"]["owner"] if frame.get("realms") else None
    realm = int(owner[row]) if owner is not None and row < len(owner) else -1
    if realm in warring and u[0] < 0.3:
        return "soldier"
    if sim.mining is not None and u[1] < float(sim.mining.under[s, row]):
        return "miner"
    if row in towns:
        return TOWN_TRADES[int(u[2] * len(TOWN_TRADES))]
    if float(sim.peoples.farming[s, row]) >= 0.5:
        return FARM_TRADES[int(u[2] * len(FARM_TRADES))]
    return WILD_TRADES[int(u[2] * len(WILD_TRADES))]


def society(runner, query: dict) -> dict:
    """FOLK people of the tile whose top-left corner is (lat, lon) and side `deg` degrees, likelier where more live."""
    from .export_faces import AGES, faces, who
    from .server import past, LIFE_WINDOW, _told
    lat0, lon0, deg = float(query["lat"]), float(query["lon"]), float(query["deg"])
    if not (0 < deg <= 30):
        raise ValueError("a tile is 0 to 30 degrees")
    asked = int(query["year"]) if "year" in query else None
    only = int(query.get("species", -1))
    sim, until = past(runner, asked)
    with runner.lock:
        frame = runner.frame_at(asked)
        w = sim.world
        inside = (w.lat <= lat0) & (w.lat > lat0 - deg) & (((w.lon - lon0) % 360) < deg)
        rows = np.flatnonzero(inside)
        pop = sim.peoples.pop[:, rows] if rows.size else np.zeros((len(sim.scenario.species), 0))
        if only >= 0:
            pop = np.where(np.arange(pop.shape[0])[:, None] == only, pop, 0)
        per = pop.sum(axis=1)
        total = float(per.sum())
        species = sim.scenario.species
        out = {"year": until, "people": round(total), "folk": [],
               "peoples": [{"id": k, "name": species[k]["name"], "people": round(float(v))}
                           for k, v in enumerate(per) if v >= 1]}
        if total < 1:
            return out
        # how many of each people: in proportion, the largest remainders rounding up
        want = per / total * FOLK
        count = np.floor(want).astype(int)
        for k in np.argsort(-(want - count))[:FOLK - int(count.sum())]:
            count[k] += 1
        places = sim.settlements
        alive = [i for i, r in enumerate(places.row) if places.size[i] > 0 and inside[r]]
        towns = {int(places.row[i]) for i in alive}
        warring, fought = set(), set()                  # at war in the year shown; at war in the 50 years before
        if sim.kingdoms:
            for war in sim.realms.war:
                if war["began"] <= until and (war["ended"] is None or war["ended"] > until - MARK_WINDOW):
                    fought |= {war["a"], war["b"]}
                    if war["ended"] is None or war["ended"] > until:
                        warring |= {war["a"], war["b"]}
        salt = int((lat0 + 90) / deg) * 1009 + int((lon0 + 180) / deg) + int(deg * 100) * 100_003
        namer = sim.realms.namer if sim.realms is not None else None
        for s in np.flatnonzero(count):
            s = int(s)
            weight_rows = rows[pop[s] > 0]
            for n, p in enumerate(faces(sim, s, weight_rows, int(count[s]), salt)):
                key = s * 1_000_003 + salt * 7919 + n
                name = None
                if namer is not None:
                    try:
                        lid = namer.language(s, p["row"])
                        name = namer.person(lid, "atlas.folk", until, key)[0]
                    except (IndexError, KeyError, TypeError, ValueError):
                        name = None
                share = AGES[(n // 2 + n % 2 * 3 + salt) % len(AGES)]
                out["folk"].append({"species": species[s]["name"], "svg": p["svg"], "name": name, "who": who(p),
                                    "years": p["years"], "place": p["place"], "language": p["language"],
                                    "trade": _trade(sim, frame, s, p["row"], p["child"], share, key, towns, fought)})
        # the tile: its farming, towns, rulers, and recent troubles
        out["farming"] = round(float((sim.peoples.farming[:, rows] * pop).sum() / max(total, 1e-9)), 2)
        named = [i for i in alive if 0 <= places.named[i] <= until]
        named.sort(key=lambda i: -places.size[i])
        out["towns"] = [{"name": places.name[i], "people": round(float(places.size[i]))} for i in named[:5]]
        out["town_count"] = len(alive)
        top = int(rows[np.argmax(pop.sum(axis=0))])
        place = sim.tongues.place_name(int(np.argmax(per)), top)
        out["place"] = place["name"] if place else None
        realms = []
        owner = frame["realms"]["owner"] if frame.get("realms") else None
        if owner is not None:
            held = owner[rows]
            ids, cells = np.unique(held[held >= 0], return_counts=True)
            for r, c in sorted(zip(ids.tolist(), cells.tolist()), key=lambda x: -x[1])[:3]:
                realm = sim.realms.realm_list[r]
                realms.append({"id": r, "name": realm["name"], "at_war": r in warring, "fought": r in fought})
        out["realms"] = realms
        if sim.kingdoms:
            teller = sim.realms.teller(sim.settlements, sim.events)
            mine = set(alive)
            near = [a for a in sim.realms.annals.log if until - LIFE_WINDOW < a["year"] <= until
                    and a["kind"] in TROUBLES and mine.intersection(a.get("settlements") or [])]
            out["troubles"] = [_told(sim, teller, a) for a in near[-6:]]
        else:
            out["troubles"] = []
        return out
