"""Hold the Rust realms against Python's: states captured in running histories, one year taken forward on both sides
with politics and characters left out, and with the languages, the economy and the mines stood in for by the same
simple rules on both sides.
    python core/tests/realms.py [name ...]"""

import copy
import sys
from types import SimpleNamespace

import numpy as np

from sails import js, run
from histsim.sim.annals import Annals
from histsim.sim.realms import Realms

CASES = {"second": (500, 1000, 1005, 1500, *range(1600, 2600, 45)), "poc": (1000, *range(1400, 2600, 85))}
theirs: dict = {}


class Stub:
    """Names that need no languages; the Rust check uses the same."""
    tongues = None

    def __init__(self):
        self.tongues = SimpleNamespace(family=lambda a: a % 2)

    def bind(self, *_):
        pass

    def language(self, species, row):
        return (int(species) * 31 + int(row)) % 7

    def language_name(self, lid):
        return f"tongue {lid}"

    def short(self, lid, meaning):
        return f"{meaning}{lid}"

    def compose(self, lid, first, second):
        return f"{first}-{second}{lid}"

    def person(self, lid, system, year, key):
        return f"P{key % 23}", f"{system} {year} {lid}"


class Coin:
    def __init__(self, real):
        self.arms, self.wealth = real.arms.copy(), real.wealth.copy()
        self.row_arms, self.row_wealth = real.row_arms, real.row_wealth

    def _grow(self, *_):
        pass

    def covets(self, a, b):
        return ((a * 7 + b) % 10) / 20, "iron" if (a + b) % 3 else None

    def place_wealth(self, i):
        return float(self.wealth[i]) if i < self.wealth.size else 0.5

    def place_arms(self, i):
        return float(self.arms[i]) if i < self.arms.size else 0.0


STRESS = [False]


def stress(t, p, year, trade):
    """Put the realms in a bad way, so a quiet year takes the rarer roads: wars on every border, risings, sacks,
    splits, falls, deaths of rulers and blows to the towns."""
    t.year = year
    alive = [r for r in t.realm_list if r["ended"] is None]
    for r in alive:
        r["unrest"] += 1.1 if r["id"] % 3 else 0.2
    for i in range(t.owner.size):
        if t.owner[i] >= 0:
            if i % 2:
                t.loyal[i] = 0.02
            t.joined[i] = year - 50
            if i % 7 == 0:
                t.lost_by[i] = (int(t.owner[i]) + 1) % len(t.realm_list)
    pairs = set()
    for a, b in zip(trade.a.tolist(), trade.b.tolist()):
        x, y = int(t.owner[a]), int(t.owner[b])
        if x >= 0 and y >= 0 and x != y:
            pairs.add((x, y) if (x + y) % 2 else (y, x))
    for a, b in sorted(pairs):
        if not t._warring(a, b) and t.realm_list[a]["ended"] is None and t.realm_list[b]["ended"] is None:
            t._declare(year - 5, a, b, ["other faith"] if a % 2 else ["stronger"], [], None)
    for r in alive[::3]:
        ruler = t.ruler_list[r["ruler"]]
        ruler["death_age"] = float(year - ruler["born"])
    for i in p.living_ids()[::5].tolist():
        t.shocks[int(i)] = [0.35 if i % 2 else 0.8, -1, 0.65, "plague" if i % 3 else ""]
    for r in alive[::2]:
        t.shocks[int(r["capital"])] = [0.3, -1, 0.7, "plague"]
    t.shocks = dict(sorted(t.shocks.items()))


walls = SimpleNamespace(defence=lambda row, pop: 1 + (row % 7) / 20)


def trial_of(sim, real):
    """A copy of the realms that can be run without touching the history."""
    t = copy.copy(real)
    t.politics = t.characters = None
    t.annals = Annals()
    t.belief = copy.copy(real.belief)
    t.belief.annals = t.annals
    t.namer = t.belief.namer = Stub()
    t.economy = Coin(real.economy) if real.economy is not None else None
    t.mining = walls if real.mining is not None else None
    state = copy.deepcopy(real.state())
    for realm in state["realm"]:
        realm.pop("union", None)
        realm.pop("stance", None)
    t.load(state)
    return t


def places_of(sim, places):
    return copy.deepcopy(places, {id(sim.world): sim.world, id(getattr(places, "world", None)): sim.world})


def towns_state(p):
    s = js(p.state())
    out = {k: s[k] for k in ("size", "abandoned", "resettled", "blight")}
    out["fell"] = [None if f is None else {k: f[k] for k in ("year", "cause", "peak", "peak_year")} for f in s["fell"]]
    return out


REALM_KEYS = ("id name meaning species lang_id language capital first_capital founded ended end parent ruler rulers "
              "faith unrest strains renewed peak_towns peak_people peak_year towns people share wars titles").split()
RULER_KEYS = ("id name meaning number realm house born crowned died end how traits death_age deeds epithet species "
              "skill reign_end").split()


def only(records, keys):
    """(without what politics and the characters hang on them)"""
    return [{k: x[k] for k in keys if k in x} for x in records]


WAR_KEYS = "id a b began ended annal turns won lost taken dead outcome why".split()


def record(r):
    return [r["year"], r["kind"], r["realms"], r["rulers"], r["faiths"], r["settlements"], r["causes"], r["events"],
            r["why"], r["figures"]]


def realms_state(t):
    return js({
        "owner": t.owner.tolist(), "loyal": t.loyal.tolist(), "joined": t.joined.tolist(),
        "lost_by": t.lost_by.tolist(), "taken_by": t.taken_by.tolist(), "deposed": t.deposed,
        "pending": t.pending, "shocks": {str(k): v for k, v in t.shocks.items()},
        "hard": {str(k): v for k, v in t.hard.items()}, "seen": t.seen, "named": t.named.tolist(),
        "alive": t.alive.tolist(), "back": t.back.tolist(), "dead_war": t.dead_war,
        "realm": only(t.realm_list, REALM_KEYS),
        "ruler": only(t.ruler_list, RULER_KEYS), "war": only(t.war, WAR_KEYS),
        "faith": t.belief.faith, "held": t.belief.held.tolist(), "since": t.belief.since.tolist(),
    })


def capture(sim, real, args):
    year, peoples, comm, places, trade, tongues, events, magic, commands = (list(args) + [()])[:9]
    if real is not sim.realms or trade is None:
        return None
    t = trial_of(sim, real)
    p = places_of(sim, places)
    n = len(p.row)
    t._grow(n)
    living = [r["id"] for r in t.realm_list if r["ended"] is None]
    commands = [{"type": "prophet", "settlement": int(p.living_ids()[0])}] if p.living_ids().size else []
    if len(living) > 1:
        commands += [{"type": "unrest", "realm": living[0], "amount": 0.7},
                     {"type": "war", "realm": living[0], "against": living[1]}]
    magic_on = t.magic_on and magic is not None
    if STRESS[0]:
        if len(living) < 2:
            return None
        stress(t, p, year, trade)
        commands = commands[:1]
    woods = None
    if t.woods is not None:
        w = t.woods
        woods = {"need": w.need.tolist(), "wooded": w.wooded.tolist(), "cleared": w.cleared.tolist(),
                 "told": [[int(k.split(":")[1]), int(k.split(":")[2]), v] for k, v in w.told.items()
                          if k.startswith("people:")]}
    state = realms_state(t)
    state["annals"] = [[r["year"], r["kind"], r["settlements"]] for r in t.annals.log]
    before = len(t.annals.log)
    given = js({
        "what": "step", "year": year, "land": sim.land, "state": state,
        "pop": peoples.pop.ravel().tolist(), "farming": peoples.farming.ravel().tolist(),
        "tech": peoples.tech.ravel().tolist(), "comm": comm.ravel().tolist(), "towns": p.state(),
        "routes": [[int(a), int(b), bool(s), float(f)] for a, b, s, f in zip(trade.a, trade.b, trade.sea, trade.flow)],
        "territory": trade.territory.tolist(),
        "names": [None if p.name[i] is None else
                  {"year": p.named[i], "name": p.name[i], "meaning": p.meaning[i], "language": p.language[i]}
                  for i in range(n)],
        "events": [e["name"] for e in events.log] if events is not None else [],
        "magic": magic.strength.tolist() if magic_on else None,
        "coin": None if t.economy is None else {"arms": t.economy.arms.tolist(), "wealth": t.economy.wealth.tolist()},
        "walls": t.mining is not None, "woods": woods, "commands": commands,
    })

    t.step(year, peoples, comm, p, trade, tongues, events, magic, commands)
    # then towns lost within the year, and land sinking
    gone = [int(i) for i in p.living_ids()[::17]]
    for i in gone:
        p.destroy(i, year, {"kind": "quake", "event": -1, "annal": -1}, how="destroyed")
    t.fell_now(year, gone, peoples, comm, p, trade, events, magic)
    rows = np.flatnonzero(trade.territory >= 0)[::29].tolist()
    log = {0: {"name": "the Sinking", "effects": {"fled": 12}}}
    t.sundered(year, [(0, "sunk", rows, gone[:3])], SimpleNamespace(log=log), trade)
    out = realms_state(t)
    out["annals"] = js([record(r) for r in t.annals.log[before:]])
    out["towns"] = towns_state(p)
    out["contacts"] = js([list(c) for c in t.contacts(comm)])
    theirs[(year, "step")] = out
    return given


def capture_pressures(sim, real, args):
    year, cond, peoples, events, places = (list(args) + [None, None])[:5]
    if real is not sim.realms or places is None or not len(places.row) or events is None:
        return None
    t = trial_of(sim, real)
    reaches = []
    for active in events.active:
        foot = events.foot(active)
        path = [x["row"] for x in events.log[active["id"]]["path"]] if active["type"] == "plague" else []
        reaches.append({"event": active["id"], "kind": active["type"], "rows": foot["rows"],
                        "weight": foot["weight"] if foot["rows"].size else [], "path": path,
                        "everywhere": "polar" in foot})

    def conditions(c):
        return {"death": c.death, "farm": c.farm_factor, "wild": c.wild_factor,
                "species_death": None if c.species_death is None else c.species_death.ravel()}

    given = js({"what": "pressures", "year": year, "land": sim.land, "state": realms_state(t) | {"annals": []},
                "towns": places.state(), "pop": peoples.pop.ravel(), "cond": conditions(cond), "reaches": reaches})
    given["state"]["pending"] = js(t.pending)
    c = copy.deepcopy(cond)
    fake = SimpleNamespace(active=events.active, log=events.log, foot=events.foot)
    t.pressures(year, c, peoples, fake, places)
    theirs[(year, "pressures")] = js({
        "cond": conditions(c), "pending": t.pending, "shocks": {str(k): v for k, v in t.shocks.items()},
        "kill": getattr(fake, "other_kill", None), "harm": getattr(fake, "other_harm", None)})
    return given


def report(at, given, out):
    if given["what"] == "pressures":
        print(f"  {at} pressures: {len(out['shocks'])} towns struck, {len(out['pending'])} tolls of war pending,"
              f" {len(given['reaches'])} events running")
        return
    new = out["annals"]
    kinds = {}
    for r in new:
        kinds[r[1]] = kinds.get(r[1], 0) + 1
    alive = sum(r["ended"] is None for r in out["realm"])
    print(f"  {at}: {alive} realms of {len(out['realm'])}, {len(out['faith'])} faiths, {len(new)} new records "
          + ", ".join(f"{v} {k}" for k, v in sorted(kinds.items(), key=lambda x: -x[1])[:9]))


if __name__ == "__main__":
    bad = run(sys.argv[1:], CASES, None, "realms", Realms, "step", capture,
              lambda sim, t, args: theirs[(args[0], "step")], report)
    bad += run(sys.argv[1:], CASES, None, "realms", Realms, "pressures", capture_pressures,
               lambda sim, t, args: theirs[(args[0], "pressures")], report)
    STRESS[0] = True
    print("stressed:")
    bad += run(sys.argv[1:], CASES, None, "realms", Realms, "step", capture,
               lambda sim, t, args: theirs[(args[0], "step")], report)
    sys.exit(bad)
