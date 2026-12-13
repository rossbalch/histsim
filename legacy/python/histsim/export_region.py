"""Export a region for a game (docs/archive/m5-design.md, Part D).

From a history at a chosen year, a circle on the map (latitude, longitude, radius in km) gives one zip of plain files
a game master can prepare a session from: README.md, gazetteer.md, realms.md, peoples.md, timeline.md, names.md,
rumours.md, map.svg and region.json (the same facts as data).

Rules kept here:
- Everything is read from the simulation; nothing is invented except the coined names (marked so) and the
  distortions in rumours (each stated in the key).
- Deterministic: the same history, year and circle give the same bytes (fixed zip dates, sorted keys, keyed chance).
- Read only: the history is never changed.
- Past years: the record (snapshot) of the latest recorded year not after the one asked for is used for people,
  towns, borders and faiths; the annals and the events log are cut at that year. What only the present holds (the
  words of the languages) is said to be of the present.
- Kinds of annal or event this module does not know are told plainly from their fields, never dropped.

Entry points: export_zip(sim, lat, lon, radius_km, year=None) -> bytes, and export_files(...) -> {name: bytes}.
Pieces: this file gathers the facts and writes the text; export_map.py draws map.svg; export_tales.py coins
names and tells rumours.
"""

from __future__ import annotations

import io
import json
import math
import zipfile

import numpy as np

EARTH_KM = 6371.0
SMALLEST_KM, LARGEST_KM = 20.0, 2500.0
TOWNS_IN_FULL = 30           # towns described at length in the gazetteer; the rest in a table
RUINS_IN_FULL = 25
WORDS = ("person", "man", "woman", "child", "mother", "father", "name", "home", "water", "fire", "stone", "earth",
         "river", "lake", "sea", "mountain", "hill", "forest", "field", "road", "sun", "moon", "star", "night",
         "day", "salt", "fish", "dog", "blood", "bone", "big", "small", "old", "new", "good", "bad", "white",
         "black", "red", "one", "two", "three", "eat", "drink", "die", "kill", "fight", "see", "give")
UNREST_WORDS = ((0.2, "calm"), (0.45, "uneasy"), (0.75, "troubled"), (1e9, "close to breaking"))
COMPASS = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
SEA_STAGES = ("rafts", "boats", "sailing ships", "ocean-going ships")
AGE_MIN_YEARS = 200          # ages shorter than this are folded into the one before
TIMELINE_PER_AGE = 28        # most entries told in one age (after folding runs together); the rest are counted
RECENT_YEARS = 60            # "now" for the tensions of the README
RIVER_MIN = 150.0            # m3/s that make a river worth naming
SNAP_KM = 5.0                # a river line ending this close to another joins it (the lines are short reaches)
RIVER_STEP_KM = 10.0
FOOT_KM_DAY = 30.0           # travel: on foot or by cart along a road, km a day (an assumption, stated in the files)
SAIL_KM_DAY = 80.0           # by ship, km a day, with fair winds and nights ashore (an assumption, stated)
GOODS_KM = 60.0              # what a town "sits on": deposits within this many km of it         # river lines are given a point at least this often
# Annals about a realm ruled from the region but not about the region's own towns that the timeline tells
REALM_KINDS = {"war", "peace", "realm_founded", "realm_fell", "crowned", "ruler_died", "succession_crisis",
               "converted", "capital_moved", "unrest", "sacked", "razed"}
ABROAD_KINDS = {"sacked", "razed", "taken", "subdued", "battle", "joined", "rising"}
KNOWN_KINDS = REALM_KINDS | {"founded", "named", "resettled", "struck", "abandoned", "joined", "subdued", "battle",
                             "taken", "rising", "faith_founded", "faith_split", "faith_died", "command_void", "sundered"}
KOPPEN = {"Af": "tropical rainforest", "Am": "monsoon forest", "Aw": "tropical grassland with a dry season",
          "As": "tropical grassland with a dry season", "BWh": "hot desert", "BWk": "cold desert",
          "BSh": "hot steppe", "BSk": "cold steppe", "Cfa": "warm wet land", "Cfb": "mild, rainy land",
          "Cfc": "cool, rainy coast", "Csa": "land of hot dry summers", "Csb": "land of warm dry summers",
          "Csc": "cool land of dry summers", "Cwa": "warm land of dry winters", "Cwb": "highland of dry winters",
          "Cwc": "cool highland of dry winters", "ET": "tundra", "EF": "ice"}


# ── small helpers ──────────────────────────────────────────────────────────────────────────────────────────────
def unit(lat, lon) -> np.ndarray:
    la, lo = np.radians(lat), np.radians(lon)
    return np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], axis=-1)


def km_between(a, b) -> float:
    """Great-circle km between two unit vectors (by the chord, which keeps short distances exact)."""
    chord = float(np.linalg.norm(np.asarray(a, np.float64) - np.asarray(b, np.float64)))
    return float(2 * EARTH_KM * math.asin(min(1.0, chord / 2)))


def bearing(lat1, lon1, lat2, lon2) -> float:
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def compass(degrees: float) -> str:
    return COMPASS[int((degrees + 22.5) // 45) % 8]


def latlon(lat, lon) -> str:
    return f"{abs(lat):.2f}° {'N' if lat >= 0 else 'S'}, {abs(lon):.2f}° {'E' if lon >= 0 else 'W'}"


def count(x) -> str:
    """A number as people say it: 1,234 -> 1,200; 56 -> 56."""
    x = int(round(float(x)))
    if x < 100:
        return f"{x:,}"
    if x < 1000:
        return f"{int(round(x, -1)):,}"
    if x < 100000:
        return f"{int(round(x, -2)):,}"
    return f"{int(round(x, -3)):,}"


def years(n) -> str:
    n = int(n)
    return f"{n} year{'s' if n != 1 else ''}"


def join(parts) -> str:
    parts = [p for p in parts if p]
    if len(parts) <= 1:
        return "".join(parts)
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def upper(text: str) -> str:
    return text[:1].upper() + text[1:] if text else text


def plain(kind: str) -> str:
    return str(kind).replace("_", " ")


def koppen_words(code: str) -> str:
    if code in KOPPEN:
        return KOPPEN[code]
    if code.startswith("D"):
        if code[-1] in "cd":
            return "cold northern forest"
        return "land of cold winters and warm summers" if code[-1] in "ab" else "land of cold winters"
    return code


def unrest_word(x: float) -> str:
    return next(w for top, w in UNREST_WORDS if x < top)


def check_circle(lat, lon, radius_km, year=None, world=None) -> None:
    """Raise ValueError for a circle or year no history can export (before any history is run); with a world,
    also for a circle holding no land of it."""
    for name, value in (("lat", lat), ("lon", lon), ("radius_km", radius_km)):
        if isinstance(value, bool) or not isinstance(value, (int, float, np.integer, np.floating))                 or not math.isfinite(value):
            raise ValueError(f"{name} must be a number")
    if not -90 <= lat <= 90 or not -180 <= lon <= 360:
        raise ValueError("latitude is -90 to 90, longitude -180 to 180")
    if not SMALLEST_KM <= radius_km <= LARGEST_KM:
        raise ValueError(f"the radius must be from {SMALLEST_KM:.0f} to {LARGEST_KM:.0f} km")
    if year is not None and (isinstance(year, bool) or not isinstance(year, (int, np.integer)) or year < 0):
        raise ValueError("year must be a whole number, 0 or more")
    if world is not None:
        km = EARTH_KM * np.arccos(np.clip(world.xyz @ unit(float(lat), float(lon)), -1, 1))
        if not (km <= radius_km).any():
            raise ValueError("there is no land in that circle")


# ── the facts ─────────────────────────────────────────────────────────────────────────────────────────────────
class Region:
    """Everything known about one circle at one year, read from a Simulation without changing it."""

    def __init__(self, sim, lat: float, lon: float, radius_km: float, year: int | None = None):
        check_circle(lat, lon, radius_km, year)
        lon = (lon + 180) % 360 - 180
        self.sim = sim
        self.bundle = sim.world.bundle
        self.lat, self.lon, self.radius = float(lat), float(lon), float(radius_km)
        self.centre = unit(self.lat, self.lon)
        self.asked = sim.year if year is None else int(year)
        self.now = sim.year
        if self.asked >= sim.year:
            self.year = sim.year
            self.frame = sim.frames.get(sim.year) or sim.frame()
        else:
            recorded = [y for y in sim.frames if y <= self.asked]
            if not recorded:
                raise ValueError("no year of this history is recorded that early")
            self.year = max(recorded)
            self.frame = sim.frames[self.year]
        self.present = self.year == sim.year
        # the land as it stood that year (sunderings may have drowned some, or raised some from the sea)
        self.world = sim.world_of(self.frame) if hasattr(sim, "world_of") else sim.world
        self.kingdoms = bool(getattr(sim, "kingdoms", False)) and self.frame.get("realms") is not None
        self.km = EARTH_KM * np.arccos(np.clip(self.world.xyz @ self.centre, -1, 1))
        self.rows = np.flatnonzero((self.km <= self.radius) & ~self.world.drowned)
        if self.rows.size == 0:
            raise ValueError("there is no land in that circle")
        self.inside = self.km <= self.radius             # (with drowned land: its sunken ruins and its stories)
        self.species = list(sim.species)
        self.places = sim.settlements
        self.annals = sim.realms.annals.log if self.kingdoms else []
        self.events = [e for e in sim.events.log if e["year"] <= self.year]
        self.R = sim.realms
        self._names = {str(n) for n in self.places.name if n}
        self._teller = None
        self._gather()

    # ── reading the history ──
    def title(self) -> str:
        if self.heart:
            return f"The country round {self.town_name(self.heart['id'])}"
        near = [t for t in self.ruins if math.hypot(t["east_km"], t["north_km"]) <= max(0.35 * self.radius, 40.0)]
        if near:
            return f"The country round the ruins of {self.town_name(near[0]['id'])}"
        return f"The land at {latlon(self.lat, self.lon)}"

    def teller(self):
        if self._teller is None and self.kingdoms:
            from .sim.chronicle import Teller
            region = self

            class AsOf(Teller):
                """The chronicle's sentences, without by-names earned after the year of the export, with towns of
                one name told apart and events named for the town that stood by them."""

                def ruler(self, rid):
                    return region.ruler_name(rid)

                def town(self, i):
                    return region.town_name(i)

                def event(self, eid, start=False):
                    if not 0 <= eid < len(self.events):
                        return None
                    name = region.event_title(self.events[eid])
                    if not name.startswith("The "):
                        name = "the " + name
                    elif not start:
                        name = "the " + name[4:]
                    return name[0].upper() + name[1:] if start else name

            self._teller = AsOf(self.R, self.places, self.sim.events.log, self.species)
        return self._teller

    def ruler_name(self, rid: int) -> str:
        ruler = self.R.ruler_list[rid]
        name = ruler["name"]
        if ruler.get("number", 1) > 1:
            roman = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]
            name += " " + (roman[ruler["number"]] if ruler["number"] < len(roman) else str(ruler["number"]))
        ended = ruler.get("died") if ruler.get("died") is not None else ruler.get("reign_end")
        if ruler.get("epithet") and ended is not None and ended <= self.year:
            name += " " + ruler["epithet"]
        return name

    def sentence(self, record: dict) -> str:
        """An annal as a sentence: the chronicle's own, or plainly from its fields for a kind it does not tell."""
        text = None
        teller = self.teller()
        if teller is not None:
            try:
                text = teller.sentence(record)
            except (KeyError, IndexError, TypeError, ValueError, AttributeError):
                text = None
        return text or self.plain_annal(record)

    def plain_annal(self, a: dict) -> str:
        what = upper(plain(a.get("kind", "happening")))
        towns = [self.town_name(i) for i in a.get("settlements", [])[:4]]
        realms = [self.realm_name(r) for r in a.get("realms", [])[:3]]
        rulers = [self.ruler_name(x) for x in a.get("rulers", [])[:2] if 0 <= x < len(self.R.ruler_list)]
        bits = []
        if towns:
            bits.append("at " + join(towns))
        if realms:
            bits.append("touching " + join(realms))
        if rulers:
            bits.append("in the days of " + join(rulers))
        text = what + (" " + ", ".join(bits) if bits else "")
        f = a.get("figures") or {}
        dead = next((f[k] for k in ("killed", "dead", "deaths") if isinstance(f.get(k), (int, float))), None)
        if dead:
            text += f"; about {count(dead)} died"
        return text + "."

    def event_title(self, e: dict) -> str:
        """An event's name; where the history named it for a made-up place though a town stood within
        TOWN_NAME_KM then (magic and risings are named so), named for that town instead."""
        name = e.get("name") or upper(plain(e.get("type", "happening")))
        row = self.event_row(e)
        ev = self.sim.events
        if row is None or not hasattr(ev, "place"):
            return name
        try:
            made = ev.place(row)
        except (IndexError, ValueError, TypeError, AttributeError):
            return name
        if not made or not name.endswith(" " + made) or name.endswith("Mount " + made) or made in self._names:
            return name
        town = self._town_then(row, int(e.get("year", self.year)))
        return name[: -len(made)] + town if town else name

    def _town_then(self, row, year, most_km=80.0):
        """The name of the settlement lived in in `year` nearest a row, if within most_km."""
        p = self.places
        founded = np.asarray(p.founded)
        gone = np.asarray(p.abandoned)
        alive = np.flatnonzero((founded <= year) & ((gone < 0) | (gone > year)))
        if alive.size == 0:
            return None
        rows = np.asarray(p.row)[alive]
        d = EARTH_KM * np.arccos(np.clip(self.world.xyz[rows] @ self.world.xyz[row], -1, 1))
        k = int(np.argmin(d))
        return self.town_name(int(alive[k])) if d[k] <= most_km and p.name[int(alive[k])] else None

    def event_name(self, e: dict, start=False) -> str:
        name = self.event_title(e)
        if not name.startswith("The ") and not start:
            name = "the " + name[0].lower() + name[1:] if name[:1].isupper() and name.split()[0] in (
                "Rumbling", "Eruption", "Great", "Cataclysm") else name
        return upper(name) if start else name

    def event_sentence(self, e: dict) -> str:
        """An event of the log, as it touched this region."""
        name = self.event_name(e, start=True)
        kind, eff = e.get("type", ""), e.get("effects") or {}
        where = self.where(self.event_row(e), e.get("year"))
        deaths = eff.get("deaths")
        tail = f"; in all it killed about {count(deaths)}" if deaths else ""
        if kind == "eruption":
            ash = f", and ash fell up to {count(e.get('radius_km', 0))} km downwind" if e.get("radius_km") else ""
            cool = f"; the world grew {eff['cooling_c']} °C colder for a few years" if eff.get("cooling_c") else ""
            return f"{name}: the volcano {where} erupted{ash}{cool}{tail}."
        if kind == "curse_winter":
            return (f"{name}: a magical winter, up to {eff.get('cooling_c', '?')} °C colder than usual, "
                    f"centred {where}{tail}.")
        if kind == "wild_surge":
            change = eff.get("magic_change", 0)
            after = " and left the land's magic weaker" if change and change < 0 else \
                " and left the land's magic stronger" if change else ""
            return f"{name}: wild magic broke loose {where}{after}{tail}."
        if kind == "drought":
            n = (e.get("ended") or e["year"]) - e["year"] + 1 if e.get("ended") else None
            span = f" for {years(n)}" if n and n > 1 else ""
            return f"{name}: the rains failed {where}{span}{tail}."
        if kind == "plague":
            here = [p for p in e.get("path") or [] if p.get("settlement") is not None
                    and p["settlement"] in self.region_towns_ever]
            order = list(dict.fromkeys(self.town_name(p["settlement"]) for p in here))
            more = len(order) - 6
            towns = join(order[:6] + ([f"{more} more"] if more > 0 else [])) if more > 0 else join(order)
            struck = f"; here it reached {towns}, in that order" if len(order) > 1 else                 f"; here it reached {towns}" if towns else ""
            return f"{name} came along the roads{struck}{tail}."
        fell = [self.town_name(i) for i in e.get("towns") or []]
        fallen = f"; {join(fell)} {'was' if len(fell) == 1 else 'were'} destroyed" if fell else ""
        if kind == "earthquake":
            return f"{name}: the ground shook {where}{fallen}{tail}."
        if kind == "tsunami":
            area = f", striking about {count(eff['coast_struck_km2'])} km² of low coast" if eff.get("coast_struck_km2") else ""
            return f"{name}: a great wave came ashore {where}{area}{fallen}{tail}."
        if kind == "flood":
            area = f", flooding about {count(eff['flooded_km2'])} km²" if eff.get("flooded_km2") else ""
            wet = " after a wet year" if (eff.get("wetness") or 0) >= 1.3 else ""
            return f"{name}: the river burst its banks {where}{wet}{area}{fallen}{tail}."
        if kind == "sundering":
            if e.get("how") == "rise":
                bridge = " and joined shores the sea had parted" if eff.get("crossings_raised") else ""
                return f"{name}: the land rose from the sea {where}{bridge}{tail}."
            drowned = [self.town_name(i) for i in e.get("towns_drowned") or []]
            lost = f", and {join(drowned)} went down with it" if drowned else ""
            fled = f"; about {count(eff['fled'])} fled to the land left" if eff.get("fled") else ""
            area = f"about {count(eff['sunk_km2'])} km² of " if eff.get("sunk_km2") else ""
            return f"{name}: {area}land sank beneath the sea {where}{lost}{fled}{tail}."
        return f"{name}: {plain(kind)} {where}{tail}."

    def event_row(self, e: dict) -> int | None:
        row = e.get("row")
        if isinstance(row, (int, np.integer)) and 0 <= row < self.world.size:
            return int(row)
        if "lat" in e and "lon" in e:
            return int(np.argmax(self.world.xyz @ unit(e["lat"], e["lon"])))
        return None

    def touches(self, e: dict) -> bool:
        """Whether an event of the log reached this region."""
        path = e.get("path")
        if path:
            return any((p.get("settlement") is not None and p["settlement"] in self.region_towns_ever)
                       or (isinstance(p.get("row"), int) and 0 <= p["row"] < self.world.size and self.inside[p["row"]])
                       for p in path if isinstance(p, dict))
        rows = e.get("rows")
        if isinstance(rows, list) and rows:
            return any(isinstance(r, int) and 0 <= r < self.world.size and self.inside[r] for r in rows)
        if "lat" in e and "lon" in e:
            far = km_between(unit(e["lat"], e["lon"]), self.centre)
        else:
            row = self.event_row(e)
            if row is None:
                return False
            far = float(self.km[row])
        return far <= self.radius + max(float(e.get("radius_km") or 0.0), 30.0)

    # ── names ──
    def town_name(self, i) -> str:
        if i is None or not 0 <= i < len(self.places.row):
            return "a place now unknown"
        alias = getattr(self, "alias", None)
        if alias and i in alias:
            return alias[i]
        return self.places.name[i] or "an unnamed settlement"

    def realm_name(self, r, the=True) -> str:
        if r is None or not 0 <= r < len(self.R.realm_list):
            return "an unknown realm"
        towns = self.peak_towns.get(r, 1)
        kind = "city-state" if towns <= 1 else "empire" if towns >= 25 else "kingdom"
        return f"{'the ' if the else ''}{kind} of {self.R.realm_list[r]['name']}"

    def faith_name(self, f) -> str:
        if f is None or f < 0 or f >= len(self.R.belief.faith):
            return "no faith"
        return f"the {self.R.belief.faith[f]['name']} faith"

    def language_name(self, lid) -> str:
        names = self.sim.tongues.l_name
        return names[lid] if 0 <= lid < len(names) else "an unknown tongue"

    def where(self, row, year=None) -> str:
        """'at Kalimar', 'near Kalimar' or 'about 120 km north-east of Kalimar', by the nearest town of the region
        (or ruin); before that town was founded, 'where Kalimar now stands'."""
        if row is None:
            return "somewhere"
        towns = self.towns or self.ruins
        if not towns:
            return f"at {latlon(self.world.lat[row], self.world.lon[row])}"
        best = min(towns, key=lambda t: (self._row_km(row, t["row"]), t["id"]))
        later = year is not None and year < best["founded"]
        return self.relative(row, best["row"], self.town_name(best["id"]), later, "people" not in best)

    def relative(self, row, anchor_row, anchor_name, later=False, ruin=False) -> str:
        km = self._row_km(row, anchor_row)
        if km < 25:
            if later:
                return f"{'' if km < 1 else 'near '}where {anchor_name} {'later stood' if ruin else 'now stands'}"
            return f"at {anchor_name}" if km < 1 else f"near {anchor_name}"
        way = compass(bearing(self.world.lat[anchor_row], self.world.lon[anchor_row],
                              self.world.lat[row], self.world.lon[row]))
        return f"about {count(km)} km {way} of {anchor_name}"

    def _row_km(self, a, b) -> float:
        return km_between(self.world.xyz[a], self.world.xyz[b])

    def position(self, row) -> dict:
        lat, lon = float(self.world.lat[row]), float(self.world.lon[row])
        dx, dy = self.project(lat, lon)
        return {"lat": round(lat, 2), "lon": round(lon, 2), "east_km": round(dx), "north_km": round(dy)}

    def project(self, lat, lon):
        """Azimuthal equidistant, centred on the circle: (east, north) in km (the map's frame)."""
        p = unit(lat, lon)
        c = math.acos(max(-1.0, min(1.0, float(np.dot(p, self.centre)))))
        if c < 1e-12:
            return 0.0, 0.0
        az = math.radians(bearing(self.lat, self.lon, lat, lon))
        return EARTH_KM * c * math.sin(az), EARTH_KM * c * math.cos(az)

    # ── gathering ──
    def _gather(self):
        sim, w, f = self.sim, self.world, self.frame
        pop = np.asarray(f["pop"], np.float64)
        self.pop = pop[:, self.rows]
        self.people = float(self.pop.sum())
        self.peak_towns = self._peak_towns()
        # towns and ruins as of the year
        living = {int(i): (int(r), float(s), n) for i, r, s, n in
                  zip(f["places"]["id"], f["places"]["row"], f["places"]["size"], f["places"]["name"])}
        self.owner_of = self._owners() if self.kingdoms else {}
        self.towns, self.ruins = [], []
        n = len(self.places.row)
        founded = self.places.founded
        for i in range(n):
            row = int(self.places.row[i])
            if not self.inside[row] or founded[i] > self.year:
                continue
            if i in living:
                self.towns.append(self._town(i, row, living[i][1]))
            elif self._was_lived_in(i):
                self.ruins.append(self._ruin(i, row))
        self.towns.sort(key=lambda t: (-t["people"], t["id"]))
        self.ruins.sort(key=lambda t: (-(t.get("peak") or 0), t["id"]))
        self.region_towns_ever = {t["id"] for t in self.towns} | {t["id"] for t in self.ruins}
        self.chief = self.towns[0] if self.towns else None
        near = max(0.35 * self.radius, 40.0)            # the town the region is named for, and placed from
        self.heart = next((t for t in self.towns if math.hypot(t["east_km"], t["north_km"]) <= near), None)
        self.anchor = self.heart or self.chief
        self.alias = self._aliases()
        for t in self.towns:
            t["where"] = self._where_town(t)
        for t in self.ruins:
            t["where"] = self._where_town(t)
        for t in self.ruins:                            # (told now, with places of one name told apart)
            if t.get("annal") is not None:
                t["why"] = self._why(self.annals[t["annal"]], t["id"])
        self.land = self._land()
        self.rivers = self._rivers()
        self.landmarks = self._landmarks()
        self.realms = self._realms() if self.kingdoms else []
        self.speech = self._speech()
        self.faiths = self._faiths() if self.kingdoms else []
        self.happened = self._timeline()
        self.ages = self._ages()
        self.tensions = self._tensions()
        self.routes = self._routes()
        self.hooks = self._hooks()

    def _peak_towns(self) -> dict:
        """Most towns each realm had held by the year (from the records), for its title."""
        out: dict[int, int] = {}
        for y, frame in sorted(self.sim.frames.items()):
            if y > self.year or not frame.get("realms"):
                continue
            for r in frame["realms"]["realms"]:
                out[r["id"]] = max(out.get(r["id"], 1), int(r.get("towns") or 1))
        if self.frame.get("realms"):
            for r in self.frame["realms"]["realms"]:
                out[r["id"]] = max(out.get(r["id"], 1), int(r.get("towns") or 1))
        return out

    def _owners(self) -> dict:
        """Realm of each settlement in the year of the export, replayed from the annals (the present as the realms
        hold it)."""
        if self.present:
            return {i: int(r) for i, r in enumerate(self.R.owner.tolist()) if r >= 0}
        owner: dict[int, int] = {}
        for a in self.annals:
            if a["year"] > self.year:
                break
            k, ss, rs = a["kind"], a["settlements"], a["realms"]
            if k == "realm_founded" and rs:
                for i in ss:
                    owner[i] = rs[0]
            elif k in ("joined", "subdued", "taken", "colony_founded") and rs and ss:
                owner[ss[0]] = rs[0]
            elif k == "defection" and len(rs) >= 2 and ss:          # (round 5: realms [from, to])
                owner[ss[0]] = rs[1]
            elif k == "personal_union" and len(rs) >= 2 and (a["figures"] or {}).get("how") == "merged":
                senior, junior = rs[0], rs[1]                       # the junior realm's towns pass to the senior
                for i, x in list(owner.items()):
                    if x == junior:
                        owner[i] = senior
            elif k == "rising" and ss and (a["figures"] or {}).get("outcome") == "freed":
                owner.pop(ss[0], None)
            elif k == "realm_fell":
                for i in ss:
                    if owner.get(i) == (rs[0] if rs else None):
                        owner.pop(i, None)
            elif k == "abandoned" and ss:
                owner.pop(ss[0], None)
        return owner

    def founders(self, i) -> str | None:
        """The species that founded settlement i, as the annals have it."""
        if self.kingdoms:
            for a in self.R.annals.about("settlements", i):
                if a["kind"] == "founded":
                    s = (a["figures"] or {}).get("species")
                    return self.species[s] if isinstance(s, int) and 0 <= s < len(self.species) else None
        return None

    def _was_lived_in(self, i) -> bool:
        """A place not lived in in the year: a ruin if it had been lived in (abandoned by then)."""
        if self.kingdoms:
            for a in self.R.annals.about("settlements", i):
                if a["year"] > self.year:
                    break
                if a["kind"] == "abandoned":
                    return True
            return False
        return 0 <= self.places.abandoned[i] <= self.year

    def _setting(self, row) -> str:
        w = self.world
        bits = []
        lat, lon, flow, _ = self._river_points()
        if lat.size:
            if getattr(self, "_rxyz", None) is None:
                self._rxyz = unit(lat, lon)
                spacing = float(np.median(w.edge_km[~w.edge_sea])) if (~w.edge_sea).any() else 50.0
                self._reach = max(20.0, 0.4 * spacing)
            d = EARTH_KM * np.arccos(np.clip(self._rxyz @ w.xyz[row], -1, 1))
            big, some = d[flow >= 1000], d[flow >= RIVER_MIN]
            if big.size and big.min() <= self._reach:
                bits.append("on a great river")
            elif some.size and some.min() <= self._reach:
                bits.append("on a river")
            elif big.size and big.min() <= 3 * self._reach:
                bits.append(f"about {count(big.min())} km from a great river")
        if w.coast[row]:
            bits.append("by the sea")
        e = w.elevation_m[row]
        if w.coast[row] and e >= 600:                   # (the elevation is the mean of the country round)
            bits.append(f"under {'mountains' if e >= 1500 else 'hills'} (the land about it averages {count(e)} m)")
        elif e >= 1500:
            bits.append(f"high in the mountains ({count(e)} m)")
        elif e >= 600:
            bits.append(f"in the hills ({count(e)} m)")
        return join(bits) or "inland, on low ground"

    def _town(self, i, row, size) -> dict:
        p = self.places
        realm = self.owner_of.get(i) if self.kingdoms else None
        faith = None
        if self.kingdoms:
            if self.present:
                held = self.R.belief.held
                faith = int(held[i]) if i < held.size and held[i] >= 0 else None
            else:
                fr = int(self.frame["realms"]["faith"][row])
                faith = fr if fr >= 0 else None
        species = self._species_at(row, p.species[i])
        return {"id": i, "row": row, "name": p.name[i] or "(not yet named)", "meaning": p.meaning[i],
                "language": p.language[i], "people": int(round(size)), "species": species,
                "realm": realm, "faith": faith, "founded": int(p.founded[i]),
                "resettled": self._resettled(i), "setting": self._setting(row), "goods": self._goods(row),
                **self.position(row)}

    def _goods(self, row) -> list[dict]:
        """Deposits of the world's resource layers within GOODS_KM of a place, fair or rich, richest first (what
        the history's trade weighs in what passes between towns)."""
        if "resource" not in self.bundle:
            return []
        if getattr(self, "_res", None) is None:
            self._res = np.asarray(self.bundle["resource"])
            self._res_names = self.bundle.manifest["legends"].get("resource", [])
            self._res_grades = self.bundle.manifest.get("resource_grades", {"moderate": 0.4, "rich": 0.7})
        w = self.world
        near = np.flatnonzero((EARTH_KM * np.arccos(np.clip(w.xyz @ w.xyz[row], -1, 1)) <= GOODS_KM)
                              & ~w.drowned)
        if near.size == 0:
            return []
        best = self._res[:, w.cells[near]].max(axis=1)
        out = []
        for k, v in enumerate(best.tolist()):
            if k < len(self._res_names) and v >= self._res_grades.get("moderate", 0.4):
                out.append({"name": self._res_names[k].lower(), "grade": "rich" if v >= self._res_grades.get(
                    "rich", 0.7) else "fair", "value": round(float(v), 2)})
        out.sort(key=lambda x: (-x["value"], x["name"]))
        return out[:5]

    def _aliases(self) -> dict:
        """Places of the region that share a name, told apart: two by where each lies from the other ('West
        Bibewyuy', 'East Bibewyuy'); more by the nearest town of a name of its own ('Bibewyuy by Tegwi')."""
        places = self.towns + self.ruins
        groups: dict[str, list] = {}
        for t in places:
            groups.setdefault(t["name"], []).append(t)
        plain_towns = [t for t in self.towns if len(groups[t["name"]]) == 1] or             [t for t in self.ruins if len(groups[t["name"]]) == 1]
        out = {}
        for name, same in groups.items():
            if len(same) < 2:
                continue
            if len(same) == 2:
                a, b = same
                dx, dy = b["east_km"] - a["east_km"], b["north_km"] - a["north_km"]
                if abs(dy) >= abs(dx):
                    tags = ("South", "North") if dy > 0 else ("North", "South")
                else:
                    tags = ("West", "East") if dx > 0 else ("East", "West")
                if abs(dx) + abs(dy) >= 1:
                    out[a["id"]], out[b["id"]] = f"{tags[0]} {name}", f"{tags[1]} {name}"
                    continue
            for t in same:
                ref = min((x for x in plain_towns), key=lambda x: (self._row_km(t["row"], x["row"]), x["id"]),
                          default=None)
                out[t["id"]] = f"{name} by {ref['name']}" if ref else f"{name} ({t['id']})"
            if len({out[t["id"]] for t in same}) < len(same):
                for t in same:
                    out[t["id"]] = f"{name} ({t['north_km']:+d} km north, {t['east_km']:+d} km east)"
        return out

    def _species_at(self, row, fallback) -> int:
        here = np.asarray(self.frame["pop"])[:, row]
        return int(np.argmax(here)) if here.sum() > 0 else int(fallback)

    def _resettled(self, i):
        if not self.kingdoms:
            r = self.places.resettled[i]
            return int(r) if 0 <= r <= self.year else None
        last = None
        for a in self.R.annals.about("settlements", i):
            if a["year"] > self.year:
                break
            if a["kind"] == "resettled":
                last = a["year"]
        return last

    def _ruin(self, i, row) -> dict:
        p = self.places
        out = {"id": i, "row": row, "name": p.name[i] or "a nameless ruin", "meaning": p.meaning[i],
               "language": p.language[i], "founded": int(p.founded[i]), "abandoned": None, "why": None, "peak": None,
               "peak_year": None, "setting": self._setting(row), **self.position(row)}
        sunk = self.places.drowned.get(i) if hasattr(self.places, "drowned") else None
        if sunk and sunk["year"] <= self.year:
            out["drowned"] = int(sunk["year"])
            if sunk["rose"] is not None and sunk["rose"] <= self.year:
                out["rose"] = int(sunk["rose"])
            else:
                out["setting"] = "under the sea"
        if self.kingdoms:
            fell = [a for a in self.R.annals.about("settlements", i) if a["kind"] == "abandoned"
                    and a["year"] <= self.year]
            if fell:
                record = fell[-1]
                out["abandoned"] = record["year"]
                out["peak"] = (record["figures"] or {}).get("peak")
                out["peak_year"] = (record["figures"] or {}).get("peak_year")
                out["cause"] = (record["figures"] or {}).get("cause")
                out["annal"] = record["id"]
        else:
            out["abandoned"] = int(p.abandoned[i])
        return out

    def _why(self, record, i) -> str:
        teller = self.teller()
        try:
            why = teller.why(record, i)
            text = self.sentence(record)
            # (not the same happening again: a town drowned by a sinking is not explained by that sinking)
            same = [self.event_title(self.sim.events.log[e]) for e in record.get("events") or []
                    if 0 <= e < len(self.sim.events.log)]
            same += [self.sim.events.log[e].get("name") or "" for e in record.get("events") or []
                     if 0 <= e < len(self.sim.events.log)]
            fresh = lambda t: not any(n and n in t for n in same)
            chain = [x for x in why["chain"] if x["year"] <= self.year and fresh(x["text"])]
            nearby = [n for n in why["nearby"] if fresh(n["text"])]
            if chain:
                text += " Behind it: " + " ".join(f"({x['year']}) {x['text']}" for x in chain[-4:])
            elif nearby:
                text += " Before that: " + " ".join(n["text"] for n in nearby[-3:])
            return text
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            return self.sentence(record)

    def _where_town(self, t) -> str:
        a = self.anchor
        if a is None or t is a or t["id"] == a["id"]:
            dx, dy = t["east_km"], t["north_km"]
            d = math.hypot(dx, dy)
            if d < 25:
                return "at the centre of the region"
            return f"about {count(d)} km {compass(math.degrees(math.atan2(dx, dy)) % 360)} of the centre"
        return self.relative(t["row"], a["row"], self.town_name(a["id"]))

    # land
    def _land(self) -> dict:
        w, rows = self.world, self.rows
        area = w.area_km2[rows]
        circle = math.pi * self.radius ** 2 if self.radius < 2000 else 2 * math.pi * EARTH_KM ** 2 * (
            1 - math.cos(self.radius / EARTH_KM))
        legend = self.bundle.manifest["legends"].get("koppen", [])
        codes = np.asarray(self.bundle["koppen"])[w.cells[rows]]
        climates: dict[str, float] = {}
        for c, a in zip(codes.tolist(), area.tolist()):
            name = koppen_words(legend[c] if 0 <= c < len(legend) else str(c))
            climates[name] = climates.get(name, 0.0) + a
        climates = sorted(climates.items(), key=lambda x: (-x[1], x[0]))
        high = int(rows[np.argmax(w.elevation_m[rows])])
        weights = area / area.sum()
        coast = int(w.coast[rows].sum())
        magic = np.asarray(self.frame.get("magic", np.zeros(w.size)))[rows] / 255.0
        return {"land_km2": round(float(area.sum())), "circle_km2": round(circle),
                "sea_share": round(max(0.0, 1 - float(area.sum()) / circle), 2),
                "climates": [{"kind": k, "share": round(a / float(area.sum()), 2)} for k, a in climates[:4]],
                "temp_year": round(float((w.temp_year[rows] * weights).sum()), 1),
                "temp_cold": round(float((w.temp_cold[rows] * weights).sum()), 1),
                "temp_warm": round(float((w.temp_warm[rows] * weights).sum()), 1),
                "rain_year": round(float((w.rain_year[rows] * weights).sum())),
                "elevation_mean": round(float((w.elevation_m[rows] * weights).sum())),
                "highest_m": round(float(w.elevation_m[high])), "highest_row": high,
                "coast_rows": coast, "rows": int(rows.size),
                "magic_mean": round(float((magic * weights).sum()), 2), "magic_max": round(float(magic.max()), 2),
                "magic_row": int(rows[np.argmax(magic)])}

    def _rivers(self) -> list[dict]:
        """The rivers of the region, from the world's river lines (short reaches, joined where their points meet):
        main streams traced up from where they leave the region or end, then their tributaries, biggest first."""
        b, w = self.bundle, self.world
        lat, lon, flow, start = self._river_points()
        if lat.size == 0:
            return []
        pts = unit(lat, lon)
        dist = EARTH_KM * np.arccos(np.clip(pts @ self.centre, -1, 1))
        near = np.flatnonzero(dist <= self.radius + 60)
        if near.size == 0:
            return []
        line = np.searchsorted(start, near, side="right") - 1
        # where a line ends on (or begins at) another line, the two points are one node
        parent = np.arange(near.size)

        def root(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        cos_snap = math.cos(SNAP_KM / EARTH_KM)
        p = pts[near]
        ends = np.flatnonzero((near == start[line]) | (near == start[line + 1] - 1))
        for i in ends.tolist():
            close = np.flatnonzero((p @ p[i] >= cos_snap) & (line != line[i]))
            for j in close.tolist():
                a, c = root(i), root(j)
                if a != c:
                    parent[max(a, c)] = min(a, c)
        node = np.array([root(i) for i in range(near.size)])
        at = {int(g): k for k, g in enumerate(near.tolist())}
        inside = dist[near] <= self.radius
        q = {}
        for k in range(near.size):
            q[node[k]] = max(q.get(node[k], 0.0), float(flow[near[k]]))
        down: dict[int, set] = {}
        up: dict[int, set] = {}
        exits, entries = set(), set()
        for k, g in enumerate(near.tolist()):
            if g + 1 >= start[line[k] + 1]:
                continue                                       # the last point of its line
            nxt = g + 1
            if nxt not in at:
                if inside[k]:
                    exits.add(node[k])
                continue
            m = at[nxt]
            a, c = node[k], node[m]
            if a == c:
                continue
            if inside[k] and inside[m]:
                if float(flow[nxt]) >= RIVER_MIN:
                    down.setdefault(a, set()).add(c)
                    up.setdefault(c, set()).add(a)
            elif inside[m] and not inside[k] and float(flow[nxt]) >= RIVER_MIN:
                entries.add(c)
            elif inside[k] and not inside[m]:
                exits.add(a)
        nodes = sorted({n for n in down} | {n for n in up}, key=lambda n: (-q[n], n))
        if not nodes:
            return []
        point = {}
        for k in range(near.size):
            point.setdefault(node[k], near[k])
        claimed: dict[int, int] = {}
        streams = []

        def trace(first, joins):
            stem, cur = [first], first
            while True:
                nxt = [x for x in up.get(cur, ()) if x not in claimed and x not in stem]
                if not nxt:
                    break
                cur = max(nxt, key=lambda x: (q[x], -x))
                stem.append(cur)
            for x in stem:
                claimed[x] = len(streams)
            streams.append({"nodes": stem, "joins": joins})

        for n in nodes:
            if n not in claimed and not (down.get(n, set()) - {n}):
                trace(n, None)
        while True:
            fed = [n for n in nodes if n not in claimed and any(d in claimed for d in down.get(n, ()))]
            if not fed:
                break
            n = fed[0]
            d = max((d for d in down[n] if d in claimed), key=lambda d: (q[d], -d))
            trace(n, (claimed[d], d))
        spacing = float(np.median(w.edge_km[~w.edge_sea])) if (~w.edge_sea).any() else 50.0
        reach = max(20.0, 0.4 * spacing)
        out = []
        places = self.towns + self.ruins
        water = w.water_raster()
        height, width = water.shape
        for k, s in enumerate(streams):
            ids = [int(point[n]) for n in s["nodes"]]                  # mouth first, then upstream
            xyz = pts[ids]
            km = float(np.sum(EARTH_KM * np.arccos(np.clip(np.sum(xyz[1:] * xyz[:-1], 1), -1, 1)))) if len(ids) > 1 else 0.0
            if km < 0.6 * spacing:
                continue
            mouth, top = s["nodes"][0], s["nodes"][-1]
            row_of = lambda g: int(np.argmax(w.xyz @ pts[g]))
            end_row = row_of(ids[0])
            if s["joins"] is not None:
                end = "joins"
                end_row = row_of(int(point[s["joins"][1]]))
            elif mouth in exits:
                end = "leaves"
            else:
                y = min(height - 1, max(0, int((90 - lat[ids[0]]) / 180 * height)))
                x = int((lon[ids[0]] + 180) / 360 * width) % width
                box = water[max(0, y - 1):y + 2, [(x - 1) % width, x, (x + 1) % width]]
                end = "sea" if (box == 1).any() or w.coast[end_row] else "lake" if (box == 2).any() else "sinks"
            enters = top in entries or q[top] >= 3 * RIVER_MIN
            on = []
            for t in places:
                d = EARTH_KM * np.arccos(np.clip(xyz @ w.xyz[t["row"]], -1, 1))
                if d.min() <= reach:
                    on.append((-int(np.argmin(d)), t))
            on.sort(key=lambda x: (x[0], x[1]["id"]))                    # upstream first
            out.append({"stream": k, "points": ids, "flow": round(q[mouth]), "km_inside": round(km), "end": end,
                        "end_row": end_row, "joins": s["joins"][0] if s["joins"] else None,
                        "source_row": row_of(ids[-1]), "enters": bool(enters),
                        "towns": [self.town_name(t["id"]) for _, t in on if "people" in t],
                        "ruins": [self.town_name(t["id"]) for _, t in on if "people" not in t],
                        "town_rows": [t["row"] for _, t in on]})
        out.sort(key=lambda r: (-r["flow"], r["stream"]))
        # one river told once: streams that rise and end at the same places (twin lines of one river) are one
        seen, kept = set(), []
        for r in out:
            key = (self.where(r["source_row"]), self.where(r["end_row"]), r["end"])
            if key in seen:
                continue
            seen.add(key)
            kept.append(r)
        out = kept[:8]
        labels: dict[int, str] = {}
        used = set()
        for r in out:
            # named for the biggest town on it not already naming a river; else 'the lesser river of' it; else
            # for a ruin on it; else by where its middle lies from the nearest town (never 'at' a town not on it)
            living = sorted([t for t in self.towns if t["row"] in r["town_rows"]],
                            key=lambda t: (-t["people"], t["id"]))
            ruined = [t for t in self.ruins if t["row"] in r["town_rows"]]
            options = [f"the river of {self.town_name(t['id'])}" for t in living]
            options += [f"the lesser river of {self.town_name(t['id'])}" for t in living[:1]]
            options += [f"the river of ruined {self.town_name(t['id'])}" for t in ruined]
            mid = row_of(r["points"][len(r["points"]) // 2])
            towns = self.towns or self.ruins
            if towns:
                near = min(towns, key=lambda t: (self._row_km(mid, t["row"]), t["id"]))
                km = max(1.0, self._row_km(mid, near["row"]))
                way = compass(bearing(self.world.lat[near["row"]], self.world.lon[near["row"]],
                                      self.world.lat[mid], self.world.lon[mid]))
                options.append(f"the river {count(km)} km {way} of {self.town_name(near['id'])}")
            else:
                options.append(f"the river at {latlon(self.world.lat[mid], self.world.lon[mid])}")
            label = next((o for o in options if o not in used), None)
            n = 2
            while label is None or label in used:
                label, n = f"{options[-1]} ({n})", n + 1
            used.add(label)
            r["name"] = label
            labels[r["stream"]] = label
        for r in out:
            if r["joins"] is not None:
                r["joins_name"] = labels.get(r["joins"], "a larger river")
        return out

    def _river_points(self):
        """The world's river lines that come near the circle, with points added so that none is more than
        RIVER_STEP_KM from the next (lat, lon, flow, start of each line); kept for the map too."""
        if getattr(self, "_rp", None) is not None:
            return self._rp
        b = self.bundle
        start = np.asarray(b["river_start"], np.int64)
        lat, lon, flow = (np.asarray(b[k], np.float64) for k in ("river_lat", "river_lon", "river_flow"))
        out_lat, out_lon, out_flow, out_start = [], [], [], [0]
        if lat.size:
            pts = unit(lat, lon)
            dist = EARTH_KM * np.arccos(np.clip(pts @ self.centre, -1, 1))
            line = np.searchsorted(start, np.arange(lat.size), side="right") - 1
            longest = 0.0
            if lat.size > 1:
                seg = EARTH_KM * np.arccos(np.clip(np.sum(pts[1:] * pts[:-1], 1), -1, 1))
                same = line[1:] == line[:-1]
                longest = float(seg[same].max()) if same.any() else 0.0
            lines = np.unique(line[dist <= self.radius + 60 + longest])
            for k in lines.tolist():
                a, z = int(start[k]), int(start[k + 1])
                for i in range(a, z):
                    out_lat.append(lat[i]), out_lon.append(lon[i]), out_flow.append(flow[i])
                    if i + 1 < z:
                        d = EARTH_KM * math.acos(max(-1.0, min(1.0, float(pts[i] @ pts[i + 1]))))
                        n = int(d // RIVER_STEP_KM)
                        for t in range(1, n + 1):
                            f = t / (n + 1)
                            v = pts[i] * (1 - f) + pts[i + 1] * f
                            v /= np.linalg.norm(v)
                            out_lat.append(math.degrees(math.asin(max(-1.0, min(1.0, v[2])))))
                            out_lon.append(math.degrees(math.atan2(v[1], v[0])))
                            out_flow.append(flow[i] * (1 - f) + flow[i + 1] * f)
                out_start.append(len(out_lat))
        self._rp = (np.array(out_lat), np.array(out_lon), np.array(out_flow), np.array(out_start, np.int64))
        return self._rp

    def _landmarks(self) -> list[dict]:
        w, rows, out = self.world, self.rows, []
        land = self.land
        if land["highest_m"] >= 600:
            out.append({"kind": "heights", "row": land["highest_row"],
                        "text": f"The highest ground, about {count(land['highest_m'])} m, lies "
                                f"{self.where(land['highest_row'])}."})
        ev = self.sim.events
        vents = [int(v) for v in getattr(ev, "vents", np.zeros(0, int)).tolist()
                 if self.inside[int(v)] and not self.world.drowned[int(v)]]
        for v in vents:
            done = [e for e in self.events if e.get("type") == "eruption" and e.get("row") is not None
                    and self._row_km(int(e["row"]), v) < 60]
            name = done[-1]["name"].split("of ", 1)[-1] if done else None
            text = f"A volcano {self.where(v)}"
            times = {1: "once, in", 2: "twice, last in"}.get(len(done), f"{len(done)} times, last in")
            text += (f", {name}; it erupted {times} {done[-1]['year']}." if done
                     else ", quiet in all the years recorded.")
            out.append({"kind": "volcano", "row": v, "name": name, "eruptions": len(done), "text": text})
        if land["magic_max"] >= 0.5:
            out.append({"kind": "magic", "row": land["magic_row"],
                        "text": f"Magic runs strongest {self.where(land['magic_row'])} "
                                f"({land['magic_max']:.2f} of the greatest strength on this world's scale)."})
        boundary = np.asarray(self.bundle["boundary"])[w.cells[rows]]
        names = self.bundle.manifest["legends"].get("boundary", [])
        kinds = sorted({int(x) for x in boundary.tolist() if x > 0})
        for k in kinds:
            at = int(rows[np.flatnonzero(boundary == k)[0]])
            label = names[k] if k < len(names) else str(k)
            out.append({"kind": "fault", "row": at, "text": f"The edge of two plates of the earth ({label}) runs "
                                                            f"{self.where(at)}: ground that shakes and builds mountains."})
        if "resource" in self.bundle:
            legend = self.bundle.manifest["legends"].get("resource", [])
            grades = self.bundle.manifest.get("resource_grades", {"moderate": 0.4, "rich": 0.7})
            res = np.asarray(self.bundle["resource"])[:, w.cells[rows]]
            for k, name in enumerate(legend):
                if k >= res.shape[0]:
                    break
                best = int(np.argmax(res[k]))
                v = float(res[k, best])
                if v >= grades.get("moderate", 0.4):
                    grade = "rich" if v >= grades.get("rich", 0.7) else "fair"
                    state = self._worked(int(rows[best]), k)
                    out.append({"kind": "deposit", "row": int(rows[best]), "name": name, "grade": grade,
                                "text": f"{upper(name)}: {grade} deposits {self.where(int(rows[best]))}{state}."})
        # islands: land pieces wholly inside the circle
        for piece in self._islands():
            big = max(piece, key=lambda r: (w.area_km2[r], -r))
            area = float(w.area_km2[piece].sum())
            towns = [t["name"] for t in self.towns if t["row"] in set(piece)]
            out.append({"kind": "island", "row": int(big), "area_km2": round(area),
                        "text": f"An island of about {count(area)} km² {self.where(int(big))}"
                                + (f", with {join(towns)}." if towns else ", with no town.")})
        return out

    def _islands(self) -> list[list[int]]:
        w = self.world
        land = ~w.edge_sea
        src, dst = w.edge_src[land], w.edge_dst[land]
        seen, out = set(), []
        for r in self.rows.tolist():
            if r in seen:
                continue
            piece, edge, whole = [r], [r], True
            seen.add(r)
            while edge:
                nxt = []
                for x in edge:
                    for y in dst[np.searchsorted(src, x):np.searchsorted(src, x, side="right")].tolist():
                        if y in seen:
                            continue
                        if not self.inside[y]:
                            whole = False
                            continue
                        seen.add(y)
                        piece.append(y)
                        nxt.append(y)
                edge = nxt
            if whole and len(piece) < 0.6 * self.rows.size:
                out.append(sorted(piece))
        return out[:6]

    def _routes(self) -> list[dict]:
        t = self.frame.get("routes")
        if t is None:
            return []
        ids = {x["id"] for x in self.towns}
        out = []
        for k in range(len(t["a"])):
            a, b = int(t["a"][k]), int(t["b"][k])
            if a in ids or b in ids:
                path = t["path"][t["path_start"][k]:t["path_start"][k + 1]].tolist()
                pts = [p for p in path if 0 <= p < self.world.size]
                km = sum(self._row_km(x, y) for x, y in zip(pts, pts[1:])) if len(pts) > 1 else 0.0
                sea = bool(t["sea"][k])
                out.append({"a": a, "b": b, "flow": round(float(t["flow"][k]), 3), "sea": sea,
                            "lane": int(t["lane"][k]) if "lane" in t else 0, "path": path, "km": round(km),
                            "days": max(1, round(km / (SAIL_KM_DAY if sea else FOOT_KM_DAY)))})
        return out

    # realms
    def _realms(self) -> list[dict]:
        owner = np.asarray(self.frame["realms"]["owner"])[self.rows].astype(np.int64)
        people = self.pop.sum(0)
        listed = {r["id"]: r for r in self.frame["realms"]["realms"]}
        held = {}
        for r in np.unique(owner[owner >= 0]).tolist():
            held[r] = float(people[owner == r].sum())
        for t in self.towns:
            if t["realm"] is not None:
                held.setdefault(t["realm"], 0.0)
        out = []
        for r, here in held.items():
            if r not in listed:
                continue
            out.append(self._realm(r, listed[r], here))
        out.sort(key=lambda x: (-x["people_here"], x["id"]))
        return out

    def _realm(self, r, public, here) -> dict:
        realm = self.R.realm_list[r]
        rid = self._ruler_at(realm)
        ruler = None
        if rid is not None:
            x = self.R.ruler_list[rid]
            age = self.year - x["born"]
            span = float(self.R.lifespan[x["species"]])
            ruler = {"id": rid, "name": self.ruler_name(rid), "meaning": x.get("meaning"), "age": int(age),
                     "since": x["crowned"], "how": x["how"], "house": x.get("house"),
                     "traits": self._traits(x["traits"]), "child": x["how"] == "child" and age < 0.27 * span,
                     "old": age >= 0.8 * span}
        capital = public.get("capital", realm["capital"])
        towns_here = [t for t in self.towns if t["realm"] == r]
        wars = []
        for wid in realm["wars"]:
            war = self.R.war[wid]
            if war["began"] > self.year:
                continue
            other = war["b"] if war["a"] == r else war["a"]
            going = war["ended"] is None or war["ended"] > self.year
            wars.append({"id": wid, "with": other, "with_name": self.realm_name(other), "began": war["began"],
                         "ended": None if going else war["ended"], "attacker": war["a"] == r,
                         "why": list(war.get("why") or []),
                         "outcome": None if going else war.get("outcome"),
                         "towns_taken": len([1 for a in self.R.annals.about("realms", r)
                                             if a["kind"] == "taken" and a["year"] <= self.year
                                             and a["realms"][:2] == ([r, other] if war["a"] == r else [other, r])
                                             and war["began"] <= a["year"] <= (war["ended"] or self.year)])})
        rulers = [x for x in realm["rulers"] if self.R.ruler_list[x]["crowned"] <= self.year]
        # the tongue spoken at its seat in the year (its founders' may have died out or changed since)
        speech = np.asarray(self.frame["language"])
        seat = int(self.places.row[capital])
        lid = int(speech[realm["species"], seat]) if realm["species"] < speech.shape[0] else -1
        if lid < 0:
            here = [int(x) for x in speech[:, seat].tolist() if x >= 0]
            lid = here[0] if here else -1
        return {"id": r, "name": realm["name"], "meaning": realm.get("meaning"), "title": self.realm_name(r),
                "species": realm["species"], "language": self.language_name(lid) if lid >= 0 else realm.get("language"),
                "founding_language": realm.get("language"), "capital": capital,
                "capital_name": self.town_name(capital), "capital_inside": self.inside[int(self.places.row[capital])],
                "founded": realm["founded"], "parent": realm.get("parent"), "ruler": ruler,
                "faith": public.get("faith", -1), "towns": public.get("towns"), "people": public.get("people"),
                "share": public.get("share"), "unrest": public.get("unrest", 0.0),
                "people_here": round(here), "share_here": round(here / max(self.people, 1.0), 3),
                "towns_here": [t["id"] for t in towns_here], "wars": wars,
                "rulers": rulers[-8:], "ruler_count": len(rulers), "arms": self._arms(r)}

    def _arms(self, r) -> dict | None:
        """A realm's arms as they stood in the year: drawn (SVG), in words, and how they came to be."""
        from .emblems import banner
        arms = self.sim.culture.arms_of(r, self.year)
        if arms is None:
            return None
        story = self.sim.culture.arms_story(r, self.year)
        return {"blazon": story[-1]["blazon"], "story": story, "svg": banner(arms, 150)}

    def _ruler_at(self, realm):
        best = None
        for x in realm["rulers"]:
            ruler = self.R.ruler_list[x]
            if ruler["crowned"] > self.year:
                continue
            end = ruler.get("died") if ruler.get("died") is not None else ruler.get("reign_end")
            if end is None or end > self.year or (end == self.year and realm.get("ended") is None
                                                  and realm["ruler"] == x):
                best = x
        return best

    @staticmethod
    def _traits(t) -> list[str]:
        out = []
        if t.get("martial", 0) >= 0.7:
            out.append("a warrior")
        if t.get("ambition", 0) >= 0.75:
            out.append("ambitious")
        if t.get("justice", 0.5) >= 0.75:
            out.append("just")
        elif t.get("justice", 0.5) <= 0.2:
            out.append("unjust")
        if t.get("zeal", 0) >= 0.75:
            out.append("zealous")
        if t.get("cruelty", 0) >= 0.75:
            out.append("cruel")
        elif t.get("cruelty", 0.5) <= 0.15:
            out.append("merciful")
        if t.get("ability", 0.5) >= 0.8:
            out.append("able")
        elif t.get("ability", 0.5) <= 0.2:
            out.append("weak")
        return out

    # peoples and speech
    def _speech(self) -> dict:
        tongues = self.sim.tongues
        lang = np.asarray(self.frame["language"])[:, self.rows]
        speakers: dict[int, float] = {}
        towns_of: dict[int, list] = {}
        for s in range(len(self.species)):
            for lid, n in zip(lang[s].tolist(), self.pop[s].tolist()):
                if lid >= 0 and n > 0:
                    speakers[lid] = speakers.get(lid, 0.0) + n
        for t in self.towns:
            row = t["row"]
            s = t["species"]
            lid = int(np.asarray(self.frame["language"])[s, row])
            if lid >= 0:
                towns_of.setdefault(lid, []).append(t["name"])
        tree = {x["id"]: x for x in tongues.tree()}
        langs = []
        for lid, n in sorted(speakers.items(), key=lambda x: (-x[1], x[0])):
            if n < max(100.0, 0.01 * self.people) and lid not in towns_of:
                continue
            x = tree.get(lid, {})
            fam = tongues.family(lid)
            dead = x.get("died")
            try:
                words = tongues.words(lid, list(WORDS))
            except (ValueError, KeyError, IndexError):
                words = []
            langs.append({"id": lid, "name": self.language_name(lid), "species": x.get("species"),
                          "speakers_here": round(n), "family": fam, "family_name": self.language_name(fam),
                          "parent": x.get("parent"), "parent_name": self.language_name(x["parent"])
                          if x.get("parent") is not None else None, "born": x.get("born"), "died": dead,
                          "words": dict(zip(WORDS, words)), "words_year": dead if dead is not None else self.now,
                          "towns": towns_of.get(lid, []), "names": [], "dress": self._dress(lid)})
        self.speech_langs = langs
        used = set()                        # (each place's name told once, under the first tongue it belongs to)
        for x in langs:
            x["names"] = [n for n in self._names_in(x["id"]) if n["name"] not in used]
            used |= {n["name"] for n in x["names"]}
        for x in langs:                     # how well neighbours understand each other (the words as now)
            x["understands"] = {}
            for y in langs:
                if y["id"] != x["id"] and y["family"] == x["family"]:
                    try:
                        v = float(tongues.compare(x["id"], y["id"])["intelligibility"])
                    except (ValueError, KeyError, IndexError, AttributeError):
                        continue
                    x["understands"][y["id"]] = ("each other almost wholly" if v >= 0.85 else "each other mostly"
                                                 if v >= 0.6 else "each other in part" if v >= 0.3 else "little")
        from .sim import grammar
        for x in langs:
            speech = grammar.Speech(tongues, x["id"])
            x["grammar"] = speech.describe()
            x["sayings"] = [{"english": english, "said": said["text"]} for english, said in grammar.sayings(speech)[:4]]
        species = []
        sp = self.sim.scenario.species
        farming = np.asarray(self.frame["farming"], np.float64)[:, self.rows] / 255.0
        sea = self.frame.get("sea")
        for s, name in enumerate(self.species):
            n = float(self.pop[s].sum())
            if n < 1:
                continue
            traits = sp[s] if s < len(sp) else {}
            stage = None
            if sea is not None:
                level = np.asarray(sea["level"])[self.rows]
                lived = (self.pop[s] > 0) & (level >= 0)
                stage = int(level[lived].max()) if lived.any() else None
            species.append({"id": s, "name": name, "people": round(n), "share": round(n / max(self.people, 1), 3),
                            "farming": round(float((farming[s] * self.pop[s]).sum() / n), 2),
                            "lifespan": traits.get("lifespan"), "temperature_c": traits.get("temperature_c"),
                            "elevation_m": traits.get("elevation_m"), "rain_mm": traits.get("rain_mm"),
                            "warlike": traits.get("warlike", 1.0), "seafaring": traits.get("seafaring", 1.0),
                            "magic_affinity": traits.get("magic_affinity"), "sea_stage": stage,
                            "towns": len([t for t in self.towns if t["species"] == s]),
                            "below": self._below(s)})
        species.sort(key=lambda x: (-x["people"], x["id"]))
        return {"languages": langs, "species": species}

    def _below(self, s: int) -> int:
        """How many of species s here live below ground (the history's halls under the mountains)."""
        mined = self.frame.get("mining")
        if mined is None:
            return 0
        under = np.asarray(mined["under"], np.float64)[s, self.rows] / 255.0
        return int(round(float((under * self.pop[s]).sum())))

    def _worked(self, row: int, kind: int) -> str:
        """", worked out" or ", dug now" where the history's mining has taken that deposit."""
        m = getattr(self.sim, "mining", None)
        if m is None or m.kind[row] != kind:
            return ""
        if m.left[row] <= 0.12:
            return ", worked out by the miners"
        return ", dug now" if m.output[row] > 0 else ""

    def _dress(self, lid) -> dict | None:
        """A people's dress as it was in the year, in words, with its last few changes."""
        d = self.sim.culture.describe(lid, self.year)
        return None if d is None else {"ordinary": d["ordinary"], "notable": d["notable"], "history": d["history"][-4:]}

    def _names_in(self, lid) -> list[dict]:
        """Names of the region's places coined in this language or in one it comes down from (names given long
        ago, in a forebear of the tongue spoken there now), with the words they came from as spoken now: first
        the towns where this language is spoken, then any other place named in its line."""
        tongues = self.sim.tongues
        line, x = [], lid
        while x is not None and 0 <= x < len(tongues.l_name) and x not in line:
            line.append(x)
            x = tongues.l_parent[x] if tongues.l_parent[x] >= 0 else None
        names = {tongues.l_name[x]: x for x in line}
        spoken = set(next((y["towns"] for y in self.speech_langs if y["id"] == lid), []))             if getattr(self, "speech_langs", None) else set()
        picks = []
        for t in self.towns + self.ruins:
            if t.get("language") not in names or not t.get("meaning"):
                continue
            picks.append((t["name"] not in spoken, t["id"], t))
        out = []
        for _, _, t in sorted(picks, key=lambda p: (p[0], p[1])):
            parts = t["meaning"].split()
            try:
                words = tongues.words(lid, parts)
            except (ValueError, KeyError, IndexError):
                words = []
            out.append({"name": t["name"], "meaning": t["meaning"], "parts": dict(zip(parts, words)),
                        "named_in": t["language"], "forebear": t["language"] != self.language_name(lid)})
        return out[:12]

    def _faiths(self) -> list[dict]:
        held: dict[int, list] = {}
        for t in self.towns:
            if t["faith"] is not None:
                held.setdefault(t["faith"], []).append(t["name"])
        out = []
        for f, towns in sorted(held.items(), key=lambda x: (-len(x[1]), x[0])):
            if f >= len(self.R.belief.faith):
                continue
            x = self.R.belief.faith[f]
            origin_row = int(x.get("row", self.places.row[x["origin"]]))
            realms = [r["title"] for r in self.realms if r["faith"] == f]
            out.append({"id": f, "name": x["name"], "worships": x.get("worships"), "founded": x["founded"],
                        "prophet": x.get("prophet"), "prophet_meaning": x.get("prophet_meaning"),
                        "origin": self.town_name(x["origin"]), "origin_inside": bool(self.inside[origin_row]),
                        "origin_where": self.where(origin_row) if self.inside[origin_row] else None,
                        "parent": x.get("parent"), "parent_name": self.faith_name(x["parent"])
                        if x.get("parent") is not None else None, "zeal": x.get("zeal"),
                        "towns_here": towns, "realms": realms, "language": x.get("language"),
                        "species": x.get("species")})
        return out

    # history
    def _timeline(self) -> list[dict]:
        """What happened here, oldest first: annals of the region's towns and of realms ruled from here, events
        that reached it, firsts of farming, speech and the sea."""
        out = []
        struck: dict[int, list] = {}
        ids = self.region_towns_ever
        home = self._home_realms()
        for a in self.annals:
            if a["year"] > self.year:
                break
            k = a["kind"]
            local = any(i in ids for i in a["settlements"])
            ruled = any(home.get(r) is not None and home[r](a["year"]) for r in a["realms"][:1])
            if not local and not (ruled and (k in REALM_KINDS or k not in KNOWN_KINDS
                                             or (k == "taken" and (a["figures"] or {}).get("capital")))):
                continue
            if k in ("crowned",) and (a["figures"] or {}).get("how") in ("heir", "founder", "rebel", "elected"):
                continue
            if k == "ruler_died" and (a["figures"] or {}).get("how") in ("old age", "natural") and not local:
                continue
            if k == "peace" and (a["figures"] or {}).get("how") in ("conquered", "fell", "ended"):
                continue
            if k in ("named", "command_void"):
                continue
            if k == "realm_fell" and not ruled and len(a["settlements"]) > 1:
                pass                                      # (a realm holding towns here fell: told)
            f = a["figures"] or {}
            if k == "struck" and local and a["events"] and f.get("loss") is not None and a["settlements"]:
                struck.setdefault(a["events"][0], []).append(a)          # told together, below
                continue
            text = self.sentence(a)
            if not local and a["settlements"] and k not in ("realm_fell", "peace"):
                i = a["settlements"][0]
                if 0 <= i < len(self.places.row) and self.anchor is not None:
                    text += f" ({self.town_name(i)} lies outside the region, " \
                            f"{self.relative(int(self.places.row[i]), self.anchor['row'], self.town_name(self.anchor['id']))}.)"
            item = {"year": a["year"], "kind": k, "source": f"annal {a['id']}", "id": a["id"],
                    "text": text, "weight": self._weight(a) - (0 if local else 1), "local": local}
            if not local and k in ABROAD_KINDS:
                item["abroad"] = True           # (deeds of a realm ruled from here, done far away: counted only)
            out.append(item)
        for eid, records in struck.items():
            out.append(self._struck(eid, records))
        for e in self.events:
            if self.touches(e):
                deaths = (e.get("effects") or {}).get("deaths") or 0
                out.append({"year": e["year"], "kind": e.get("type", "event"), "source": f"event {e['id']}",
                            "id": e["id"], "text": self.event_sentence(e),
                            "weight": 2.0 + min(3.0, math.log10(1 + deaths) / 2) + (e.get("size") or 1) / 2})
        self._once(out)
        out += self._firsts()
        out.sort(key=lambda x: (x["year"], x["source"].split()[0] != "first", x["id"] if isinstance(x["id"], int) else 0))
        return out

    def _once(self, out: list) -> None:
        """One happening told once: a sinking or rising is told by its event (the annal of the land moving, and
        the towns it drowned or destroyed, are folded into it: kept for the towns' own pasts, not the timeline)."""
        told = {x["id"]: x for x in out if x["source"].startswith("event ")}
        for x in out:
            if not x["source"].startswith("annal ") or x.get("sources"):
                continue
            a = self.annals[x["id"]]
            ev = [e for e in a.get("events") or [] if e in told]
            if not ev:
                continue
            e, f = told[ev[0]], a.get("figures") or {}
            if x["kind"] == "sundered":
                x["folded"] = True
                towns = [self.town_name(i) for i in a["settlements"]]
                if f.get("how") == "rise" and towns and "stood dry" not in e["text"]:
                    e["text"] = e["text"].rstrip(".") + f"; the drowned ruins of {join(towns)} stood dry again."
            elif x["kind"] == "abandoned" and f.get("cause") in ("drowned", "destroyed") and a["settlements"]                     and self.town_name(a["settlements"][0]) in e["text"]:
                x["folded"] = True

    def _struck(self, eid, records) -> dict:
        """The towns of the region one disaster struck, in one entry (the worst first)."""
        if len(records) == 1:
            a = records[0]
            return {"year": a["year"], "kind": "struck", "source": f"annal {a['id']}", "id": a["id"],
                    "text": self.sentence(a), "weight": self._weight(a), "local": True}
        kept: dict[int, float] = {}                     # a town struck in two years: what was left of it, in all
        for a in records:
            i = a["settlements"][0]
            kept[i] = kept.get(i, 1.0) * (1 - float(a["figures"]["loss"]))
        if len(kept) == 1:
            i, left = next(iter(kept.items()))
            a = records[0]
            name = self.event_name(next((e for e in self.events if e["id"] == eid), {"id": eid, "type": "disaster"}))
            first, last = min(a["year"] for a in records), max(a["year"] for a in records)
            text = f"{upper(name)} struck {self.town_name(i)} from {first} to {last}: about "                    f"{round(100 * (1 - left))} in 100 of its people died or fled."
            return {"year": first, "kind": "struck", "source": f"annal {a['id']}", "id": a["id"], "text": text,
                    "weight": max(self._weight(a) for a in records), "local": True,
                    "sources": sorted(a["id"] for a in records)}
        name = self.event_name(next((e for e in self.events if e["id"] == eid), {"id": eid, "type": "disaster"}))
        first, last = min(a["year"] for a in records), max(a["year"] for a in records)
        span = f"in {first}" if first == last else f"from {first} to {last}"
        order = sorted(kept.items(), key=lambda kv: (kv[1], kv[0]))
        parts = [f"{self.town_name(i)} about {round(100 * (1 - left))}" for i, left in order]
        text = f"{upper(name)} struck {len(kept)} towns here {span}; the share of their people who died or "                f"fled, in 100: {join(parts)}."
        first_id = min(a["id"] for a in records)
        return {"year": first, "kind": "struck", "source": f"annal {first_id}", "id": first_id, "text": text,
                "weight": max(self._weight(a) for a in records) + 1, "local": True,
                "sources": sorted(a["id"] for a in records)}

    def _home_realms(self) -> dict:
        """Realms whose capital was in the region, as a test of the year."""
        spans: dict[int, list] = {}
        capital: dict[int, int] = {}
        for a in self.annals:
            if a["year"] > self.year:
                break
            if a["kind"] == "realm_founded" and a["settlements"]:
                capital[a["realms"][0]] = a["settlements"][0]
                spans.setdefault(a["realms"][0], []).append([a["year"], None, self._in(a["settlements"][0])])
            elif a["kind"] == "capital_moved" and len(a["settlements"]) > 1 and a["realms"]:
                r = a["realms"][0]
                if spans.get(r):
                    spans[r][-1][1] = a["year"]
                spans.setdefault(r, []).append([a["year"], None, self._in(a["settlements"][1])])
        out = {}
        for r, s in spans.items():
            inside = [(a, b) for a, b, ok in s if ok]
            if inside:
                out[r] = (lambda y, inside=inside: any(a <= y and (b is None or y <= b) for a, b in inside))
        return out

    def _in(self, i) -> bool:
        return 0 <= i < len(self.places.row) and bool(self.inside[int(self.places.row[i])])

    @staticmethod
    def _weight(a) -> float:
        k, f = a["kind"], a.get("figures") or {}
        base = {"realm_founded": 5, "realm_fell": 5, "razed": 5, "sacked": 4.5, "abandoned": 4.5, "war": 3.5,
                "taken": 4, "battle": 3, "rising": 3.5, "faith_founded": 4, "faith_split": 3.5, "struck": 3,
                "capital_moved": 3, "succession_crisis": 2.5, "crowned": 2.5, "ruler_died": 2, "peace": 2,
                "subdued": 3, "joined": 2, "converted": 2.5, "founded": 2, "resettled": 3, "faith_died": 2.5,
                "unrest": 2}.get(k, 3)
        if k == "struck":
            base += 2 * float(f.get("loss", 0))
        if k == "ruler_died" and f.get("how") in ("battle", "overthrown", "plague"):
            base += 1.5
        return float(base)

    def _firsts(self) -> list[dict]:
        out = []
        sim, rows = self.sim, self.rows
        since = np.asarray(self.frame["farmed_since"])[rows]
        farmed = since[since >= 0]
        for h in getattr(sim.peoples, "hearths", []):
            if h["year"] <= self.year and self.inside[h["row"]]:
                out.append({"year": h["year"], "kind": "hearth", "source": "first farming", "id": h["row"],
                            "weight": 5.0, "text": f"{self.species[h['species']]} {self.where(h['row'], h['year'])} began to "
                                                   f"farm, the first anywhere near to do so."})
        if farmed.size and not any(x["kind"] == "hearth" for x in out):
            y = int(farmed.min())
            row = int(rows[np.flatnonzero(since == y)[0]])
            out.append({"year": y, "kind": "farming", "source": "first farming", "id": row, "weight": 4.0,
                        "text": f"Farming reached the region, {self.where(row, y)}."})
        sea = getattr(sim, "seafaring", None)
        if sea is not None:
            for x in sea.log:
                if x["year"] <= self.year and self.inside[x["row"]]:
                    how = "were the first to build" if x["how"] == "invented" and x.get("first") else \
                        "built" if x["how"] == "invented" else "learned to build"
                    out.append({"year": x["year"], "kind": "seafaring", "source": "first ships", "id": x["row"],
                                "weight": 3.5 + x["stage"] / 2,
                                "text": f"{self.species[x['species']]} {self.where(x['row'], x['year'])} {how} "
                                        f"{SEA_STAGES[x['stage']] if x['stage'] < 4 else 'ships'}."})
            for x in sea.landfalls:
                if x["year"] <= self.year and self.inside[x["row"]] and x.get("first"):
                    far = self._row_km(x["row"], x["from_row"])
                    out.append({"year": x["year"], "kind": "landfall", "source": "first landfall", "id": x["row"],
                                "weight": 4.5, "text": f"{self.species[x['species']]} came over the sea from about "
                                                       f"{count(far)} km away and landed {self.where(x['row'], x['year'])}, "
                                                       f"where none of their kind had lived."})
        tongues = sim.tongues
        for lang in self.speech["languages"]:
            x = lang
            if x.get("born") and x["born"] > 0 and x["born"] <= self.year and x.get("parent") is not None:
                out.append({"year": x["born"], "kind": "language", "source": "language born", "id": x["id"],
                            "weight": 2.5, "text": f"The {x['name']} tongue, spoken here, had drifted so far from "
                                                   f"{x['parent_name']} that it was a language of its own."})
        return out

    def _ages(self) -> list[dict]:
        """The region's history cut into ages by who held it, from the records."""
        rows = self.rows
        labels = []
        for y, frame in sorted(self.sim.frames.items()):
            if y > self.year:
                break
            places = frame["places"]
            here = [k for k, r in enumerate(np.asarray(places["row"]).tolist()) if self.inside[r]]
            people = np.asarray(frame["pop"])[:, rows].sum(0)
            total = float(people.sum())
            label = ("people",)
            since = np.asarray(frame["farmed_since"])[rows]
            if (since >= 0).any():
                label = ("farms",)
            if here:
                label = ("towns",)
            if frame.get("realms") is not None and total > 0 and here:
                owner = np.asarray(frame["realms"]["owner"])[rows]
                shares = {}
                for r in np.unique(owner[owner >= 0]).tolist():
                    shares[r] = float(people[owner == r].sum()) / total
                if shares:
                    top = max(shares, key=lambda r: (shares[r], -r))
                    if shares[top] >= 0.5:
                        label = ("realm", top)
                    elif sum(shares.values()) >= 0.5:
                        label = ("divided",)
            labels.append((y, label))
        if not labels:
            labels = [(0, ("people",))]
        runs = []                                    # [start, [(label, start)]]: one label, from its first record
        for y, label in labels:
            if not runs or runs[-1][1][-1][0] != label:
                runs.append([0 if not runs else y, [(label, 0 if not runs else y)]])
        span = lambda k: (runs[k + 1][0] if k + 1 < len(runs) else self.year + 1) - runs[k][0]
        while len(runs) > 1:
            short = [k for k in range(len(runs)) if span(k) < AGE_MIN_YEARS]
            if not short:
                break
            k = min(short, key=lambda k: (span(k), k))
            j = k - 1 if k > 0 else k + 1                # fold into the age before (the first into the next)
            a, b = min(j, k), max(j, k)
            runs[a] = [runs[a][0], runs[a][1] + [x for x in runs[b][1] if x[0] != runs[a][1][-1][0]]]
            del runs[b]
        out = []
        for k, (start, parts) in enumerate(runs):
            end = runs[k + 1][0] - 1 if k + 1 < len(runs) else self.year
            out.append({"start": start, "end": end, "label": [list(p[0]) for p in parts],
                        "title": self._age_title_of(parts, end)})
        return out

    def _age_title_of(self, parts, end) -> str:
        """One label's title, or what held the land in turn ('Free towns, then under the kingdom of X')."""
        lasted = []
        for k, (label, start) in enumerate(parts):
            stop = parts[k + 1][1] if k + 1 < len(parts) else end + 1
            lasted.append((label, max(stop - start, 0)))
        total = sum(n for _, n in lasted) or 1
        main = [label for label, n in lasted if n >= 0.2 * total] or [lasted[0][0]]
        seen = []
        for label in main:
            if label not in seen:
                seen.append(label)
        titles = [self._age_title(label) for label in seen]
        if len(titles) == 1:
            return titles[0]
        return ", then ".join([titles[0]] + [t[0].lower() + t[1:] if t.startswith("Under") else t.lower()
                                            for t in titles[1:]])

    def _age_title(self, label) -> str:
        kind = label[0]
        if kind == "people":
            return "Hunters and gatherers"
        if kind == "farms":
            return "The first farms"
        if kind == "towns":
            return "Free towns"
        if kind == "divided":
            return "A land divided between realms"
        return f"Under {self.realm_name(label[1])}"

    def _tensions(self) -> list[dict]:
        """What is tense now: each with its weight, the sentence and its sources."""
        out = []
        y = self.year
        seen_wars = set()
        for r in self.realms:
            for war in r["wars"]:
                if war["ended"] is None and war["id"] not in seen_wars:
                    seen_wars.add(war["id"])
                    att = r["title"] if war["attacker"] else war["with_name"]
                    dfn = war["with_name"] if war["attacker"] else r["title"]
                    why = {"other faith": "over faith", "other species": "against another people",
                           "lost lands": "to win back lost towns", "turmoil": "while its foe was in turmoil",
                           "stronger": "trusting in greater strength", "rich neighbour": "for its wealth",
                           "better arms": "with better arms", "plunder": "to make good an empty treasury",
                           "hire": "with hired swords", "raid": "to raid and plunder",
                           "expansion": "in a bid for wider lands"}
                    why.update({x: "to have its " + x[7:].replace("_", " ") for x in war["why"] if x.startswith("covets ")})
                    reasons = join([why[x] for x in war["why"] if x in why])
                    taken = f"; {war['towns_taken']} town{'s' if war['towns_taken'] != 1 else ''} have changed hands" \
                        if war["towns_taken"] else ""
                    out.append({"weight": 10, "source": f"war {war['id']}",
                                "text": f"War: {att} has been fighting {dfn} since {war['began']}"
                                        f"{' (' + reasons + ')' if reasons else ''}{taken}."})
            unrest = float(r.get("unrest") or 0)
            if unrest >= 0.45:
                strains = self._strains(r["id"]) or "no one cause stands out in the record"
                out.append({"weight": 6 + 4 * min(unrest, 1.0), "source": f"realm {r['id']}",
                            "text": f"{upper(r['title'])} is {unrest_word(unrest)}"
                                    + (f": {strains}" if strains else "") + "."})
            ruler = r.get("ruler")
            if ruler and ruler["child"]:
                out.append({"weight": 5, "source": f"ruler {ruler['id']}",
                            "text": f"{upper(r['title'])} is ruled in the name of a child, {ruler['name']}, "
                                    f"aged {ruler['age']}."})
            elif ruler and ruler["old"]:
                out.append({"weight": 4, "source": f"ruler {ruler['id']}",
                            "text": f"{ruler['name']} of {r['name']} is old ({ruler['age']}); who comes next is an "
                                    f"open question."})
            elif ruler and ruler["how"] == "usurper" and y - ruler["since"] <= RECENT_YEARS:
                out.append({"weight": 5, "source": f"ruler {ruler['id']}",
                            "text": f"{ruler['name']} seized the throne of {r['name']} only in {ruler['since']}."})
        held = [r for r in self.realms if r["towns_here"]]
        if len(held) >= 2:
            names = join([r["title"] for r in held[:4]])
            out.append({"weight": 5, "source": "borders",
                        "text": f"The region is split between {names}; their towns face each other across it."})
        free = [t for t in self.towns if t["realm"] is None]
        if held and free:
            out.append({"weight": 3, "source": "free towns",
                        "text": f"{join([self.town_name(t['id']) for t in free[:4]])} {'is' if len(free) == 1 else 'are'} free of "
                                f"any realm, with {held[0]['title']} close by."})
        faiths = {t["faith"] for t in self.towns if t["faith"] is not None}
        if len(faiths) >= 2:
            names = join([self.faith_name(f) for f in sorted(faiths)][:4])
            out.append({"weight": 3.5, "source": "faiths",
                        "text": f"Faiths meet here: {names} are each kept in some of the towns."})
        for e in self.events:
            if (e.get("ended") is None or e["ended"] >= y - 2) and self.touches(e) and e["year"] >= y - 15:
                out.append({"weight": 8, "source": f"event {e['id']}",
                            "text": "Lately: " + self.event_sentence(e)})
        for item in self.happened:
            if item.get("folded"):
                continue
            if item.get("local", True) and item["year"] >= y - RECENT_YEARS and item["kind"] in ("sacked", "razed", "abandoned", "rising",
                                                                    "taken", "realm_fell", "faith_founded",
                                                                    "faith_split", "struck"):
                out.append({"weight": 3 + item["weight"] / 2 - (y - item["year"]) / 30, "source": item["source"],
                            "text": f"In {item['year']}: " + ("t" + item["text"][1:] if item["text"].startswith("The ")
                                                                else item["text"])})
        out.sort(key=lambda x: (-x["weight"], x["source"]))
        return out

    def _hooks(self) -> list[dict]:
        """Openings for a game, each read off the history (with its source): ruins and why they fell, towns
        fought over and who claims them, the nearest towns across a war, towns keeping another faith than their
        realm, rich ground no town sits on, a volcano that has woken. Nothing in them is invented."""
        out = []
        y = self.year
        for t in self.ruins[:6]:
            if t.get("abandoned") is None:
                continue
            why = (t.get("why") or "").split(" Behind it:")[0].split(" Before that:")[0].strip()
            near = min(self.towns, key=lambda x: (self._row_km(t["row"], x["row"]), x["id"]), default=None)
            reach = f" The nearest living town is {self.town_name(near['id'])}, {count(self._row_km(t['row'], near['row']))} " \
                    f"km away." if near is not None else ""
            peak = f", once home to about {count(t['peak'])} people ({t['peak_year']})" if t.get("peak") else ""
            state = f"has stood empty for {years(y - t['abandoned'])}"
            if t.get("drowned") is not None:
                state = f"sank beneath the sea in {t['drowned']}" + \
                    (f" and rose from it again in {t['rose']}" if t.get("rose") else " and lies under it still")
                if t["abandoned"] == t["drowned"]:
                    why = ""                                 # (it would tell the same sinking again)
            out.append({"weight": 6 + min(3, (t.get("peak") or 0) / 2000), "source": f"place {t['id']}",
                        "text": f"The ruin of {self.town_name(t['id'])} ({t['where']}){peak}, {state}."
                                + (f" {why}" if why else "") + reach})
        if self.kingdoms:
            ids = {t["id"]: t for t in self.towns}
            hands: dict[int, list] = {}
            for a in self.annals:
                if a["year"] > y:
                    break
                if a["kind"] == "taken" and a["settlements"] and a["settlements"][0] in ids:
                    hands.setdefault(a["settlements"][0], []).append(a)
            for i, got in sorted(hands.items(), key=lambda kv: (-len(kv[1]), kv[0])):
                if len(got) < 2 and y - got[-1]["year"] > 150:
                    continue
                t, last = ids[i], got[-1]
                loser = last["realms"][1] if len(last["realms"]) > 1 else None
                holder = self.realm_name(t["realm"]) if t["realm"] is not None else "no realm"
                claim = ""
                if loser is not None and loser != t["realm"]:
                    gone = self.R.realm_list[loser].get("ended")
                    if gone is None or gone > y:
                        claim = f"; {self.realm_name(loser)}, which lost it in {last['year']}, still stands"
                out.append({"weight": 7 + len(got) / 2, "source": f"annal {last['id']}",
                            "text": (f"{self.town_name(i)} has changed hands {'twice' if len(got) == 2 else str(len(got)) + ' times'} since {got[0]['year']}; "
                                     if len(got) > 1 else f"{self.town_name(i)} was taken in war in {last['year']}; ")
                                    + f"{holder} holds it now{claim}."})
            seen = set()
            for r in self.realms:
                for war in r["wars"]:
                    if war["ended"] is not None or war["id"] in seen:
                        continue
                    seen.add(war["id"])
                    mine = [t for t in self.towns if t["realm"] == r["id"]]
                    theirs = [t for t in self.towns if t["realm"] == war["with"]]
                    if mine and theirs:
                        a, b = min(((a, b) for a in mine for b in theirs),
                                   key=lambda p: (self._row_km(p[0]["row"], p[1]["row"]), p[0]["id"], p[1]["id"]))
                        out.append({"weight": 9, "source": f"war {war['id']}",
                                    "text": f"{upper(r['title'])} and {war['with_name']} have been at war since "
                                            f"{war['began']}; the nearest of their towns here, "
                                            f"{self.town_name(a['id'])} and {self.town_name(b['id'])}, lie "
                                            f"{count(self._row_km(a['row'], b['row']))} km apart."})
            faith_of = {r["id"]: r["faith"] for r in self.realms}
            odd = [t for t in self.towns if t["realm"] is not None and t["faith"] is not None
                   and faith_of.get(t["realm"]) not in (None, -1, t["faith"])]
            for t in odd[:2]:
                out.append({"weight": 5, "source": f"place {t['id']}",
                            "text": f"{self.town_name(t['id'])} keeps {self.faith_name(t['faith'])}, while its realm, "
                                    f"{self.realm_name(t['realm'])}, keeps {self.faith_name(faith_of[t['realm']])}."})
        for m in self.landmarks:
            if m["kind"] == "deposit" and m["grade"] == "rich":
                near = min((self._row_km(m["row"], t["row"]) for t in self.towns), default=None)
                if near is None or near > GOODS_KM:
                    out.append({"weight": 4.5, "source": f"landmark deposit at row {m['row']}",
                                "text": f"Rich {str(m['name']).lower()} lies {self.where(m['row'])}, with no town "
                                        f"within {count(GOODS_KM)} km of it."})
            elif m["kind"] == "volcano" and m.get("eruptions"):
                close = [self.town_name(t["id"]) for t in self.towns if self._row_km(m["row"], t["row"]) <= 100]
                out.append({"weight": 5, "source": f"landmark volcano at row {m['row']}",
                            "text": m["text"] + (f" Towns within 100 km: {join(close)}." if close else "")})
        out.sort(key=lambda x: (-x["weight"], x["source"]))
        return out[:8]

    STRAIN_WORDS = {"succession_crisis": "a quarrel over the throne", "taken": "towns lost",
                     "battle": "battles lost", "struck": "hard years in its towns", "crowned": "a child on the throne",
                     "rising": "risings", "unrest": "unrest", "ruler_died": "the death of its ruler",
                     "sacked": "a town sacked", "razed": "a town razed", "capital_moved": "the loss of its capital",
                     "realm_founded": "towns breaking away"}

    def _strains(self, r) -> str:
        """What has strained a realm lately, from its own record of strains (the present), or from the annals of
        the years before (a past year: the same kinds of happening, read off the record); else the slow strains
        every realm bears (its size, a ruling class long in power), when they are large."""
        realm = self.R.realm_list[r]
        texts, seen = [], set()

        def add(k):
            word = self.STRAIN_WORDS.get(k)
            if k == "crowned" and not any(x["id"] == r and (x.get("ruler") or {}).get("child") for x in self.realms):
                word = None                                  # the child has grown, or is gone
            if word and word not in texts:
                texts.append(word)

        if self.present:
            for aid, amount, when in sorted(realm.get("strains") or [],
                                            key=lambda s: -s[1] * math.exp(-(self.year - s[2]) / 40)):
                if 0 <= aid < len(self.annals) and self.year - when <= 80:
                    add(self.annals[aid]["kind"])
                if len(texts) >= 3:
                    break
        else:
            for a in reversed(list(self.R.annals.about("realms", r))):
                if a["year"] > self.year:
                    continue
                if self.year - a["year"] > 80 or len(texts) >= 3:
                    break
                k, rs, f = a["kind"], a["realms"], a.get("figures") or {}
                lost = (k == "taken" and rs[1:2] == [r]) or (k == "battle" and f.get("winner") not in (None, r))                     or (k in ("sacked", "razed") and rs[1:2] == [r])
                if lost or (k in ("succession_crisis", "rising", "capital_moved", "struck", "unrest")
                            and rs[:1] == [r]) or (k == "crowned" and f.get("how") == "child" and rs[:1] == [r]):
                    add(k)
        if not texts:
            x = next((x for x in self.realms if x["id"] == r), None)
            towns = (x or {}).get("towns") or 0
            if towns >= 15:
                texts.append(f"the weight of ruling {towns} towns")
            if self.year - realm["founded"] >= 250:
                texts.append("a ruling class long in power")
        return join(texts)


# ── the export ────────────────────────────────────────────────────────────────────────────────────────────────
FILES = ("README.md", "gazetteer.md", "realms.md", "peoples.md", "timeline.md", "names.md", "rumours.md", "map.svg",
         "region.json")
ZIP_DATE = (1980, 1, 1, 0, 0, 0)


def _plain_data(x):
    """Numpy values and sets made JSON-able, recursively; dict keys as strings."""
    if isinstance(x, dict):
        return {str(k): _plain_data(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plain_data(v) for v in x]
    if isinstance(x, (set, frozenset)):
        return sorted(_plain_data(v) for v in x)
    if isinstance(x, np.ndarray):
        return _plain_data(x.tolist())
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.floating):
        x = float(x)
    if isinstance(x, float):
        return round(x, 4) if math.isfinite(x) else None
    return x


def region_data(r: Region, coined=None, told=None) -> dict:
    """Every fact of the export as data (region.json)."""
    from .export_tales import coined_names, rumours_data
    return _plain_data({
        "format": "histsim region export 1",
        "circle": {"lat": r.lat, "lon": r.lon, "radius_km": r.radius},
        "year_asked": r.asked, "year": r.year, "present_year": r.now, "is_present": r.present,
        "seed": getattr(r.sim, "seed", None), "species": r.species,
        "people": round(r.people), "chief_town": r.chief["name"] if r.chief else None, "title": r.title(),
        "land": r.land, "rivers": [{k: v for k, v in x.items() if k != "points"} for x in r.rivers],
        "landmarks": r.landmarks, "towns": r.towns, "ruins": r.ruins, "routes": r.routes,
        "realms": r.realms, "faiths": r.faiths, "speech": r.speech,
        "timeline": r.happened, "ages": r.ages, "tensions": r.tensions, "hooks": r.hooks,
        "travel_assumed_km_a_day": {"road": FOOT_KM_DAY, "sea": SAIL_KM_DAY},
        "coined_names": coined_names(r) if coined is None else coined,
        "rumours": rumours_data(r) if told is None else told,
    })


def export_files(sim, lat: float, lon: float, radius_km: float, year: int | None = None) -> dict[str, bytes]:
    """The files of a region export, by name. Raises ValueError for a circle or year it cannot export."""
    from . import export_map, export_tales, export_text
    r = Region(sim, lat, lon, radius_km, year)
    coined = export_tales.coined_names(r)
    told = export_tales.rumours_data(r)
    text = {"README.md": export_text.readme(r), "gazetteer.md": export_text.gazetteer(r),
            "realms.md": export_text.realms(r), "peoples.md": export_text.peoples(r),
            "timeline.md": export_text.timeline(r), "names.md": export_tales.names(r, coined),
            "rumours.md": export_tales.rumours(r, told), "map.svg": export_map.svg(r),
            "region.json": json.dumps(region_data(r, coined, told), sort_keys=True, ensure_ascii=False, indent=1)
            + "\n"}
    return {name: text[name].encode("utf-8") for name in FILES}


def export_zip(sim, lat: float, lon: float, radius_km: float, year: int | None = None) -> bytes:
    """One zip of the region export; the same history, year and circle give the same bytes."""
    files = export_files(sim, lat, lon, radius_km, year)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name in sorted(files):
            info = zipfile.ZipInfo("region/" + name, date_time=ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            info.create_system = 3
            z.writestr(info, files[name], compresslevel=9)
    return buf.getvalue()


def export_name(sim, lat: float, lon: float, radius_km: float, year: int | None = None) -> str:
    """A file name for the zip."""
    y = sim.year if year is None else min(int(year), sim.year)
    return f"region_{lat:.2f}_{lon:.2f}_{radius_km:.0f}km_{y}.zip".replace("-", "m")
