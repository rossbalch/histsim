"""Settlement plans: a town seen strictly from above, as SVG, built to suit its land, climate and people.

`draw(spec)` takes what is known of a town and returns a whole SVG document. The same spec gives the same plan.
One unit of the drawing is one metre.

spec: name, seed, population; temp (°C, year's mean), rain (mm a year); relief ("plain", "hills", "mountain", "canyon", "dunes", "cavern"),
hills (0 to 1, how much the ground rises and falls), shape (see SHAPES),
wooded (0 to 1), wetland (bool), oasis (bool), coast (compass bearing of the sea in degrees, or None), river (bool), capital (bool),
walls (bool), tradition (see TRADITIONS), accent (a colour of the people's cloth), words (names in the town's own
language, for its streets, quarters and greens; without them those go unnamed).

Not yet joined to the history: this is the generator alone.
"""

from __future__ import annotations

import functools
import math
import zlib
from html import escape

import numpy as np

INK = "#2a2118"

# How a people builds, where the land leaves them a choice: how streets run and what a house is shaped like.
TRADITIONS = {
    "lanes": {"streets": "organic", "plan": "ranges"},        # winding lanes, long houses and L-shaped yards
    "courts": {"streets": "organic", "plan": "courtyard"},    # blind alleys and houses round a court
    "grid": {"streets": "grid", "plan": "ranges"},            # laid out square
    "rings": {"streets": "rings", "plan": "round"},           # circles about a common
    "halls": {"streets": "organic", "plan": "longhouse"},     # a few great houses, boat-shaped
    "domes": {"streets": "organic", "plan": "dome"},          # low round houses of snow and stone, doors from the wind
}


# The outline a town grows into: a rough round, arms along its roads, a long strip beside a shore or road, or laid
# out foursquare. Without one in the spec it follows the tradition, else chance.
SHAPES = ("round", "sprawl", "ribbon", "square")


def contours(field: np.ndarray, step: float) -> list[np.ndarray]:
    """The outlines of where a gridded field (a value every `step` metres) is above zero, as closed loops."""
    f = np.pad(field, 1, constant_values=-1.0)
    ny, nx = f.shape
    inside = f > 0
    case = (inside[:-1, :-1] * 1 + inside[:-1, 1:] * 2 + inside[1:, 1:] * 4 + inside[1:, :-1] * 8)
    table = {1: "LT", 2: "TR", 3: "LR", 4: "RB", 5: "LT RB", 6: "TB", 7: "LB", 8: "BL", 9: "TB", 10: "TR BL",
             11: "RB", 12: "LR", 13: "TR", 14: "LT"}
    edge = {"T": lambda y, x: y * nx + x, "B": lambda y, x: (y + 1) * nx + x,
            "L": lambda y, x: ny * nx + y * nx + x, "R": lambda y, x: ny * nx + y * nx + x + 1}
    near: dict[int, list[int]] = {}
    for y, x in zip(*np.nonzero((case > 0) & (case < 15))):
        for pair in table[int(case[y, x])].split():
            a, b = edge[pair[0]](int(y), int(x)), edge[pair[1]](int(y), int(x))
            near.setdefault(a, []).append(b)
            near.setdefault(b, []).append(a)

    def point(key: int):
        down, key = key >= ny * nx, key % (ny * nx)
        y, x = divmod(key, nx)
        a, b = f[y, x], f[y + 1, x] if down else f[y, x + 1]
        t = a / (a - b) if a != b else 0.5
        return ((x - 1) * step, (y - 1 + t) * step) if down else ((x - 1 + t) * step, (y - 1) * step)

    loops, done = [], set()
    for start in near:
        if start in done:
            continue
        chain, last, here = [], None, start
        while here not in done:
            done.add(here)
            chain.append(point(here))
            nxt = [k for k in near[here] if k != last and k not in done]
            if not nxt:
                break
            last, here = here, nxt[0]
        if len(chain) > 5:
            p = np.array(chain)
            q = np.roll(p, -1, axis=0)                               # (corners cut once: no stair-steps)
            loops.append(np.stack([p * 0.75 + q * 0.25, p * 0.25 + q * 0.75], axis=1).reshape(-1, 2))
    return loops


# ── what the land and weather give to build with ──
def materials(spec: dict) -> dict:
    """The look of a town's houses and ground from its climate and land."""
    t, rain, relief = spec["temp"], spec["rain"], spec.get("relief", "plain")
    wooded, wetland = spec.get("wooded", 0.3), spec.get("wetland", False)
    if relief == "cavern":                                          # under the mountain: dressed stone
        return dict(kind="cavern", roof="flat", roofs=["#a89a8c", "#bba98f", "#8f8580", "#b08a6a", "#968aa0", "#7f8a8c"],
                    ground="#74675e", speck="#4a413d", street="#9d8e7d", wall="#a79c90", field="#5d4f6e",
                    trees="fungus", boat="#5b4636", water="#2c5560", deep="#17353f", rock="#2b2523")
    if t < -6:                                                      # frozen: snow and stone, hide and driftwood
        return dict(kind="snow", roof="snowcap", roofs=["#e6edf2", "#dae4ec", "#eef3f6", "#d2dde6"],
                    ground="#e9eef2", speck="#c3d0db", street="#cdd9e3", wall="#f4f7f9", field="#b9c6cf",
                    trees="pine", boat="#6b4a33", water="#35586f", deep="#24435a")
    if rain < 350 and t > 12:                                       # hot and dry: mud brick, flat roofs
        m = dict(kind="adobe", roof="flat", roofs=["#e2cba2", "#d9bd8e", "#ead9b6", "#cfae80"],
                 ground="#c98f55", speck="#a96f3d", street="#e3d3ae", wall="#d4b583", field="#a9a35a",
                 trees="palm", boat="#8a5a34", water="#6f93a8", deep="#557b94")
        if relief == "dunes":
            m.update(ground="#e0b878", speck="#c79a5c", street="#ecd7a8", field="#7f9a48", water="#3f8f8a", deep="#2c6f74")
    elif t < 3:                                                     # bitter: low houses banked with turf
        m = dict(kind="turf", roof="turf" if wooded < 0.4 else "shingle",
                 roofs=(["#7f8a4e", "#8d9459", "#737b45", "#999468"] if wooded < 0.4
                        else ["#6b5543", "#7a6450", "#5d4a3a", "#87715b"]),
                 ground="#dfe3dc" if t < -1 else "#a9b392", speck="#c4cabd" if t < -1 else "#8d9a76",
                 street="#b8ad9a", wall="#7a604a", field="#a5a57a", trees="pine", boat="#6b4a33",
                 water="#4f6e82", deep="#3c576c")
    elif wetland or (t > 21 and rain > 1400):                       # hot and wet: reed thatch, raised floors
        m = dict(kind="thatch", roof="thatch", roofs=["#c9a45c", "#b98f4c", "#d6b56e", "#a98243"],
                 ground="#6f9a4d", speck="#57833b", street="#b79a6b", wall="#8a6a42", field="#7fae7a",
                 trees="jungle", boat="#7b5432", water="#4f8a83", deep="#3b726f", stilts=True)
    elif relief == "mountain":                                      # stone and slate
        m = dict(kind="stone", roof="slate", roofs=["#6f7b86", "#5f6b78", "#808a92", "#74707a"],
                 ground="#93a374", speck="#7b8c5f", street="#c9c2b2", wall="#a8a399", field="#b3a769",
                 trees="pine", boat="#6b4a33", water="#52798c", deep="#3f6279")
    elif t > 15:                                                    # warm: whitewash and clay tile
        m = dict(kind="tile", roof="hip", roofs=["#c4643d", "#b3532f", "#d07a4c", "#a8492c", "#cf8a58"],
                 ground="#a9b46d", speck="#8f9d55", street="#ded2b4", wall="#cabfa6", field="#c2ac5c",
                 trees="round", boat="#8a5a34", water="#3f7f8d", deep="#2c6171")
    else:                                                           # mild and cool: timber, tile and thatch
        m = dict(kind="timber", roof="gable", roofs=["#a5503a", "#8f4132", "#b86544", "#7f5a45", "#c08a4c"],
                 ground="#9bb872", speck="#7fa25a", street="#d6cdb8", wall="#b7b0a1", field="#c9ad62",
                 trees="round", boat="#7b5432", water="#3b6f76", deep="#27525c")
    return m


def shade(colour: str, k: float) -> str:
    """A colour made darker (k < 1) or lighter (k > 1)."""
    r, g, b = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    if k <= 1:
        r, g, b = (int(v * k) for v in (r, g, b))
    else:
        r, g, b = (int(v + (255 - v) * (k - 1)) for v in (r, g, b))
    return f"#{r:02x}{g:02x}{b:02x}"


def n(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".")


def path(points, closed=True) -> str:
    return "M" + "L".join(f"{n(x)} {n(y)}" for x, y in points) + ("Z" if closed else "")


def smooth(g, count: int, scale: float, step: int = 6) -> np.ndarray:
    """Wandering noise: `count` values within about ±scale, changing gently over `step` places."""
    knots = g.uniform(-scale, scale, count // step + 3)
    x = np.arange(count) / step
    i = x.astype(int)
    f = (1 - np.cos((x - i) * math.pi)) / 2
    return knots[i] * (1 - f) + knots[i + 1] * f


def layer(name: str, parts: list) -> str:
    """A part of the plan that a viewer may leave out."""
    return f'<g class="l-{name}">{"".join(parts)}</g>'


def resample(points: np.ndarray, step: float) -> np.ndarray:
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(points, axis=0).T))]
    if d[-1] <= 0:
        return points[:1]
    at = np.r_[np.arange(0, d[-1], step), d[-1]]
    return np.c_[np.interp(at, d, points[:, 0]), np.interp(at, d, points[:, 1])]


def wander(g, a, b, sway: float, step: float = 12.0) -> np.ndarray:
    """A line from a to b that strays from straight."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    length = float(np.hypot(*(b - a)))
    count = max(int(length / step), 2) + 1
    t = np.linspace(0, 1, count)
    line = a + (b - a) * t[:, None]
    across = np.array([-(b - a)[1], (b - a)[0]]) / max(length, 1e-9)
    off = smooth(g, count, sway, 5)
    off -= off[0] * (1 - t) + off[-1] * t          # (the ends stay put)
    return line + across * off[:, None]


@functools.lru_cache(maxsize=4096)
def unit_cells(nu: int, nv: int) -> tuple[np.ndarray, np.ndarray]:
    """The spots of a unit square, nu across and nv down: scaled and turned to cover a rectangle."""
    u, v = np.meshgrid(np.linspace(-0.5, 0.5, nu), np.linspace(-0.5, 0.5, nv))
    return u, v


class Ground:
    """What stands where, one cell a metre: so that nothing is built on water, rock, road or another house."""

    def __init__(self, w: int, h: int):
        self.w, self.h = w, h
        self.full = np.zeros((h, w), bool)
        self.water = np.zeros((h, w), bool)
        self.sea = np.zeros((h, w), bool)
        self.rock = np.zeros((h, w), bool)
        self.reserved = np.zeros((h, w), bool)      # kept for the great buildings, before the lanes are laid
        yy, xx = np.mgrid[0:h, 0:w]
        self.xx, self.yy = xx + 0.5, yy + 0.5

    def inside(self, p) -> bool:
        return 0 <= p[0] < self.w and 0 <= p[1] < self.h

    def at(self, layer, p) -> bool:
        return self.inside(p) and bool(layer[int(p[1]), int(p[0])])

    def polygon(self, pts) -> np.ndarray:
        """The cells inside a polygon."""
        pts = np.asarray(pts, float)
        hit = np.zeros((self.h, self.w), bool)
        for (x1, y1), (x2, y2) in zip(pts, np.roll(pts, -1, axis=0)):
            if y1 == y2:
                continue
            low, high = sorted((y1, y2))
            rows = slice(max(int(low), 0), min(int(high) + 1, self.h))
            ys = self.yy[rows, 0]
            cross = (ys >= low) & (ys < high)
            xs = x1 + (ys - y1) / (y2 - y1) * (x2 - x1)
            hit[rows] ^= cross[:, None] & (self.xx[rows] < xs[:, None])
        return hit

    def stroke(self, layer, points, radius: float) -> None:
        r = int(math.ceil(radius))
        oy, ox = np.mgrid[-r:r + 1, -r:r + 1]
        keep = ox * ox + oy * oy <= radius * radius
        ox, oy = ox[keep], oy[keep]
        pts = resample(np.asarray(points, float), max(radius / 2, 1.0))
        x = (pts[:, 0, None] + ox).astype(int).ravel()
        y = (pts[:, 1, None] + oy).astype(int).ravel()
        ok = (x >= 0) & (x < self.w) & (y >= 0) & (y < self.h)
        layer[y[ok], x[ok]] = True

    def cells(self, cx, cy, angle, w, d):
        u, v = unit_cells(max(int(w) + 1, 2), max(int(d) + 1, 2))
        u, v = u * w, v * d
        c, s = math.cos(angle), math.sin(angle)
        x = (cx + u * c - v * s).astype(int).ravel()
        y = (cy + u * s + v * c).astype(int).ravel()
        if x.min() < 0 or y.min() < 0 or x.max() >= self.w or y.max() >= self.h:
            return None
        return y, x

    def take(self, cx, cy, angle, w, d, gap=1.4, within=None, over_water=False) -> bool:
        """Claim a rectangle if nothing is there."""
        if not (0 <= cx < self.w and 0 <= cy < self.h) or self.full[int(cy), int(cx)]:
            return False                              # (most tries fail here, at no cost)
        around = self.cells(cx, cy, angle, w + 2 * gap, d + 2 * gap)
        if around is None or self.full[around].any() or self.rock[around].any():
            return False
        if not over_water and self.water[around].any():
            return False
        if within is not None and not within[around].all():
            return False
        self.full[self.cells(cx, cy, angle, w, d)] = True
        return True

    def reserve(self, cx, cy, w, d) -> None:
        at = self.cells(cx, cy, 0.0, w, d)
        if at is not None:
            self.reserved[at] = True


# The land of a site is laid at one scale whatever the town's size, on a canvas large enough for the greatest town,
# and the town is grown on it in fixed steps outward: so the river, the shore and the old streets stay where they
# were as it grows. The page shows as much of the canvas as the town needs.
CANVAS = (2000, 1600)
SITE = 260.0                                             # the scale of river, shore and hills, in metres
STEPS = [64.0 * 1.12 ** k for k in range(24)]            # how far the town reaches after each step of its growth
GAP = 44.0                                               # between streets
GREEN_AT = (300, 2500, 6000)                             # the people at which a town sets open ground aside


def size_of(pop: float) -> float:
    """The people's standing, 0 for a village to 1 for a city."""
    return min(max((math.log10(max(pop, 1)) - 2.3) / 1.8, 0), 1)


def area_of(pop: float) -> float:
    return pop / (0.0065 + 0.0095 * size_of(pop))        # people a square metre: villages lie loose


def people_in(area: float) -> float:
    low, high = 0.0, 40000.0
    for _ in range(30):
        mid = (low + high) / 2
        low, high = (mid, high) if area_of(mid) < area else (low, mid)
    return low


class Plan:
    def __init__(self, spec: dict):
        self.spec = spec
        self.seed = int(spec.get("seed", 1))
        self.g = self.stream("buildings")
        self.mat = materials(spec)
        self.trad = TRADITIONS[spec.get("tradition", "lanes")]
        self.pop = max(int(spec["population"]), 40)
        self.peak = max(int(spec.get("peak") or 0), self.pop)    # the most who ever lived there: their streets remain
        self.town = size_of(self.peak)
        self.cavern = spec.get("relief") == "cavern"
        self.s = {"cavern": 320.0, "canyon": 340.0, "mountain": 340.0}.get(spec.get("relief"), SITE)
        shape = spec.get("shape")
        if shape is None:
            shape = {"rings": "round", "grid": "square"}.get(self.trad["streets"])
        if shape is None:
            shape = "ribbon" if self.trad["plan"] == "longhouse" else str(
                self.stream("shape").choice(["sprawl", "sprawl", "sprawl", "ribbon", "round"]))
        self.shape = "round" if self.cavern else shape
        self.compact = {"longhouse": 0.82 ** 2, "dome": 0.85 ** 2}.get(self.trad["plan"], 1.0)
        self.r = max(math.sqrt(area_of(self.peak) * self.compact / math.pi), 80.0)     # (settled by `extent_of`)
        self.w, self.h = CANVAS
        self.view = (0.0, 0.0, float(self.w), float(self.h))
        self.ground = Ground(self.w, self.h)
        self.centre = np.array([self.w / 2, self.h / 2])
        self.base_art: list[str] = []   # the lie of the land, under everything
        self.scatter: list = []         # (spot, art): kept only where the page shows and the town does not stand
        self.under: list[str] = []      # water, rock
        self.tunnels: list = []
        self.roads: list = []           # (points, width, main)
        self.top: list[str] = []        # buildings, walls, boats
        self.trees: list[str] = []
        self.labels: list = []
        self.quarter_names: set = set()
        self.green_spots: list = []
        self.spots: dict = {}

    def stream(self, name: str):
        """A run of chance of its own for one part of the drawing, so that one part never shifts another."""
        return np.random.default_rng([self.seed, zlib.crc32(name.encode())])

    def seen(self, p, pad: float = 0.0) -> bool:
        x, y, w, h = self.view
        return x - pad <= p[0] <= x + w + pad and y - pad <= p[1] <= y + h + pad

    def word_at(self, k: int) -> str | None:
        """The town's k-th name word: the same street or green keeps its name."""
        return self.words[k % len(self.words)] if self.words else None

    # ── the land ──
    def sea(self):
        bearing = self.spec.get("coast")
        self.sea_dir = None
        if bearing is None:
            return
        a = math.radians(bearing - 90)
        d = np.array([math.cos(a), math.sin(a)])
        side = np.array([-d[1], d[0]])
        self.sea_dir = d
        t = np.linspace(-self.w, self.w, 400)
        off = self.s * 0.42 + smooth(self.g, t.size, self.s * 0.13, 12) + smooth(self.g, t.size, 7, 3)
        # a bay before the town, for a harbour
        off -= self.s * 0.2 * np.exp(-(t / (self.s * 0.45)) ** 2)
        shore = self.centre + side * t[:, None] + d * off[:, None]
        self.shore = shore
        poly = np.r_[shore, shore[::-1] + d * (self.w * 2)]
        self.ground.sea = self.ground.polygon(poly)
        self.ground.water |= self.ground.sea
        m = self.mat
        self.under.append(f'<path d="{path(poly)}" fill="{m["water"]}" stroke="{shade(m["ground"], 1.35)}" stroke-width="7" stroke-linejoin="round"/>')
        self.under.append(f'<path d="{path(poly)}" fill="none" stroke="{INK}" stroke-width="1.6"/>')
        for k, grow in ((1, 28), (2, 70)):
            inner = poly.copy()
            inner[:len(shore)] += d * grow
            self.under.append(f'<path d="{path(inner)}" fill="{m["deep"]}" opacity="{0.35 * k}"/>')

    def floes(self):
        """Pack ice along the shore, and loose floes further out."""
        if self.mat["kind"] != "snow" or self.sea_dir is None:
            return
        g, d = self.g, self.sea_dir
        side = np.array([-d[1], d[0]])
        for far, size, count in ((7, 9, 120), (26, 12, 60), (60, 9, 70), (130, 7, 50)):
            for _ in range(count):
                s = self.shore[int(g.integers(len(self.shore)))]
                p = s + d * g.uniform(far * 0.4, far * 1.6) + side * g.uniform(-8, 8)
                if not self.ground.at(self.ground.sea, p):
                    continue
                k = int(g.integers(5, 9))
                a = np.arange(k) * 2 * math.pi / k + g.uniform(-0.3, 0.3, k)
                pts = p + np.c_[np.cos(a), np.sin(a)] * (size * g.uniform(0.35, 1.2) * g.uniform(0.6, 1.1, k))[:, None]
                self.under.append(f'<path d="{path(pts + (1.5, 2))}" fill="#16303f" opacity="0.35"/>'
                                  f'<path d="{path(pts)}" fill="{shade("#dce8ef", g.uniform(0.94, 1.06))}" stroke="#6f8ea3" stroke-width="0.8" stroke-linejoin="round"/>')

    # ── under the mountain ──
    def cave(self):
        """Solid rock, with a great hollow in it and a few passages out; a chasm and a still lake."""
        g, m, r = self.g, self.mat, self.s
        t = np.linspace(0, 2 * math.pi, 121)[:-1]
        rad = r * 1.3 + smooth(g, t.size, r * 0.2, 11) + smooth(g, t.size, r * 0.07, 3)
        floor = self.centre + np.c_[np.cos(t) * rad * 1.12, np.sin(t) * rad * 0.9]
        self.ground.rock[:] = True
        self.ground.rock &= ~self.ground.polygon(floor)
        wide = max(r * 0.085, 12.0)
        start = g.uniform(0, 2 * math.pi)
        for k in range(3):
            a = start + k * 2.1 + g.uniform(-0.25, 0.25)
            end = self.centre + np.array([math.cos(a), math.sin(a)]) * self.w
            line = wander(g, self.centre, end, r * 0.09)
            self.tunnels.append((a, line))
            clear = np.zeros_like(self.ground.rock)
            self.ground.stroke(clear, line, wide)
            self.ground.rock &= ~clear
        shapes = [path(floor)] + [path(line, False) for _, line in self.tunnels]
        # outline first, then floor over it, so passages and hollow open into one another
        self.base_art.append(f'<path d="{shapes[0]}" fill="none" stroke="#0f0b0a" stroke-width="16" stroke-linejoin="round"/>')
        for d in shapes[1:]:
            self.base_art.append(f'<path d="{d}" fill="none" stroke="#0f0b0a" stroke-width="{n(wide * 2 + 12)}" stroke-linejoin="round"/>')
        self.base_art.append(f'<path d="{shapes[0]}" fill="{m["ground"]}"/>')
        for d in shapes[1:]:
            self.base_art.append(f'<path d="{d}" fill="none" stroke="{m["ground"]}" stroke-width="{n(wide * 2)}" stroke-linejoin="round"/>')
        for _ in range(int(self.w * self.h / 900)):
            p = g.uniform((0, 0), (self.w, self.h))
            if self.ground.at(self.ground.rock, p):
                near = any(self.ground.at(self.ground.rock, p + q) is False and self.ground.inside(p + q)
                           for q in ((22, 0), (-22, 0), (0, 22), (0, -22)))
                tone = g.uniform(1.12, 1.45) if near else g.uniform(0.9, 1.25)
                self.scatter.append((p, self.crag(p, g.uniform(8, 15) if near else g.uniform(5, 22), shade(m["rock"], tone)), False))
        # a chasm across one side of the hollow, and a lake against the other
        a = start + 1.05
        u = np.array([math.cos(a), math.sin(a)])
        v = np.array([-u[1], u[0]])
        line = wander(g, self.centre + u * r * 0.55 - v * r * 1.7, self.centre + u * r * 0.55 + v * r * 1.7, r * 0.16, 9)
        width = max(r * 0.08, 10.0)
        self.river_line, self.river_width = line, width
        gap = np.zeros_like(self.ground.water)
        self.ground.stroke(gap, line, width / 2)
        self.ground.water |= gap & ~self.ground.rock
        inside = [p for p in resample(line, 4) if not self.ground.at(self.ground.rock, p)]
        if len(inside) > 2:
            for w, colour in ((width + 5, "#a69a8c"), (width + 1, "#15100f"), (width * 0.55, "#030202")):
                self.river_art.append(f'<path d="{path(inside, False)}" fill="none" stroke="{colour}" stroke-width="{n(w)}" stroke-linejoin="bevel"/>')
        a = start + 3.6
        pool = self.centre + np.array([math.cos(a) * 1.12, math.sin(a) * 0.9]) * r * 1.02
        k = np.linspace(0, 2 * math.pi, 41)[:-1]
        edge = pool + np.c_[np.cos(k), np.sin(k)] * (r * 0.34 + smooth(g, k.size, r * 0.09, 5))[:, None]
        self.ground.water |= self.ground.polygon(edge) & ~self.ground.rock
        self.under.append(f'<path d="{path(edge)}" fill="{m["water"]}" stroke="#a69a8c" stroke-width="5" stroke-linejoin="round"/>'
                          f'<path d="{path(pool + (edge - pool) * 0.62)}" fill="{m["deep"]}"/>')

    # ── open sand ──
    def dunes(self):
        g, m = self.g, self.mat
        for _ in range(int(self.w * self.h / 3800)):
            c = g.uniform((0, 0), (self.w, self.h))
            long, a = g.uniform(30, 85), -0.55 + g.uniform(-0.18, 0.18)      # (one wind shapes them all)
            crest = f"M{n(-long / 2)} {n(long * .16)}Q0 {n(-long * .24)} {n(long / 2)} {n(long * .16)}"
            self.scatter.append((c, f'<g transform="translate({n(c[0])} {n(c[1])}) rotate({n(math.degrees(a))})">'
                                 f'<path d="{crest}Q0 {n(long * .04)} {n(-long / 2)} {n(long * .16)}Z" fill="{shade(m["ground"], 0.84)}"/>'
                                 f'<path d="{crest}" fill="none" stroke="{shade(m["ground"], 1.4)}" stroke-width="2.2" stroke-linecap="round"/></g>', True))

    def oasis(self):
        if not self.spec.get("oasis"):
            return
        g, m, r = self.g, self.mat, self.s
        a = g.uniform(0, 2 * math.pi)
        self.pool = self.centre + np.array([math.cos(a), math.sin(a)]) * r * 0.62
        k = np.linspace(0, 2 * math.pi, 49)[:-1]
        edge = self.pool + np.c_[np.cos(k) * 1.25, np.sin(k) * 0.85] * (r * 0.27 + smooth(g, k.size, r * 0.07, 6))[:, None]
        self.ground.water |= self.ground.polygon(edge)
        green = self.pool + (edge - self.pool) * 1.55
        self.base_art.append(f'<path d="{path(green)}" fill="#a8ad5a" opacity="0.8"/><path d="{path(self.pool + (edge - self.pool) * 1.22)}" fill="#7f9a48"/>')
        self.under.append(f'<path d="{path(edge)}" fill="{m["water"]}" stroke="{INK}" stroke-width="1.4"/>'
                          f'<path d="{path(self.pool + (edge - self.pool) * 0.58)}" fill="{m["deep"]}"/>')

    def palms(self):
        """Palms crowded about the water."""
        if not self.spec.get("oasis"):
            return
        g, r = self.g, self.s
        free = ~(self.ground.full | self.ground.water)
        for _ in range(int(r * 1.6)):
            a, dist = g.uniform(0, 2 * math.pi), r * g.uniform(0.2, 0.58)
            p = self.pool + np.array([math.cos(a) * 1.25, math.sin(a) * 0.85]) * dist
            if self.ground.at(free, p):
                self.trees.append(self.tree(p, g.uniform(3.2, 5.4)))
                self.ground.stroke(self.ground.full, [p, p + 0.1], 3.5)

    def camp(self):
        """Tents pitched outside the walls, where the caravans stop."""
        if self.spec.get("relief") != "dunes":
            return
        g = self.g
        mid = self.centre + np.array([math.cos(a := self.main_angles[0]), math.sin(a)]) * (self.extent(a) + self.r * 0.34)
        cloths = ["#a04a36", "#c8b58a", "#5b4a6e", "#3f6f6a", "#d9ceb0", self.spec.get("accent", "#8f3b2f")]
        made = 0
        for _ in range(500):
            if made >= 26:
                break
            p = mid + g.normal(0, self.r * 0.16, 2)
            size = g.uniform(3.4, 5.6)
            if not self.ground.take(p[0], p[1], 0.0, size * 2.2, size * 2.2, 2.0):
                continue
            made += 1
            k = int(g.integers(6, 9))
            a = np.arange(k) * 2 * math.pi / k + g.uniform(0, 1)
            pts = np.c_[np.cos(a), np.sin(a)] * size
            fill = cloths[int(g.integers(len(cloths)))]
            faces = "".join(f'<path d="{path([(0, 0), pts[i], pts[(i + 1) % k]])}" fill="{shade(fill, 1.15 if math.sin(a[i] + math.pi / k) < 0 else 0.78)}" stroke="{INK}" stroke-width="0.5"/>' for i in range(k))
            self.top.append(f'<g transform="translate({n(p[0])} {n(p[1])})"><path d="{path(pts + (2, 2.4))}" fill="#000" opacity="0.25"/>{faces}<circle r="0.9" fill="{INK}"/></g>')
        if made:
            self.labels.append((mid[0], mid[1] - self.r * 0.3, "Caravan camp", 0.85))

    # ── frozen ground ──
    def snow(self):
        if self.mat["kind"] != "snow":
            return
        g = self.g
        for _ in range(int(self.w * self.h / 700)):                  # drifts, all heaped by one wind
            p = g.uniform((0, 0), (self.w, self.h))
            long = g.uniform(6, 26)
            self.scatter.append((p, f'<path d="M{n(p[0])} {n(p[1])}q{n(long * .5)} {n(-long * .22)} {n(long)} {n(long * .06)}" fill="none" '
                                 f'stroke="{g.choice(["#ffffff", "#c6d5e2"])}" stroke-width="{n(g.uniform(0.8, 2.6))}" stroke-linecap="round" opacity="0.85"/>', False))
        # sled tracks out over the snow
        for a in self.main_angles:
            end = self.centre + np.array([math.cos(a + 0.18), math.sin(a + 0.18)]) * self.w
            line = wander(g, self.centre, end, self.r * 0.25, 8)
            dry = [p for p in line if not self.ground.at(self.ground.sea, p)]
            if len(dry) > 2:
                for off in (-1.1, 1.1):
                    self.base_art.append(f'<path d="{path(np.array(dry) + off, False)}" fill="none" stroke="#9db0c2" stroke-width="0.8" stroke-dasharray="5 1.5"/>')

    def racks(self):
        """Drying racks for fish and hides."""
        if self.mat["kind"] != "snow":
            return
        g, made = self.g, 0
        for _ in range(600):
            if made >= max(self.pop // 28, 5):
                break
            a, dist = g.uniform(0, 2 * math.pi), g.uniform(self.r * 0.35, self.r * 1.05)
            p = self.centre + np.array([math.cos(a), math.sin(a)]) * dist
            if not self.ground.take(p[0], p[1], 0.3, 13, 7, 1.0):
                continue
            made += 1
            fish = "".join(f'<path d="M{n(x)} {n(y)}l0.6 2.4" stroke="#8a6a5a" stroke-width="1.1" stroke-linecap="round"/>'
                           for y in (-2.5, 1) for x in np.arange(-5, 6, 1.7))
            self.top.append(f'<g transform="translate({n(p[0])} {n(p[1])}) rotate({n(g.uniform(0, 40))})"><path d="M-6 -2.5H6M-6 1H6" stroke="#5b4330" stroke-width="0.9" fill="none"/>'
                            f'<path d="M-6 -4V3M6 -4V3" stroke="#4a3522" stroke-width="1.4"/>{fish}</g>')

    # ── lamps in the dark ──
    def lamps(self):
        if not self.cavern:
            return
        g = self.g
        glow, flame = [], []
        for pts, width, main in self.roads:
            line = resample(pts, 26 if main else 40)
            for i, p in enumerate(line[1:], 1):
                if self.ground.at(self.ground.rock, p) or self.ground.at(self.ground.water, p):
                    continue
                t = line[i] - line[i - 1]
                q = p + np.array([-t[1], t[0]]) / max(float(np.hypot(*t)), 1e-9) * (width / 2) * (1 if i % 2 else -1)
                glow.append(f'<circle cx="{n(q[0])}" cy="{n(q[1])}" r="{n(g.uniform(11, 17))}" fill="url(#glow)"/>')
                flame.append(f'<circle cx="{n(q[0])}" cy="{n(q[1])}" r="1.2" fill="#ffe7a3" stroke="{INK}" stroke-width="0.4"/>')
        self.top += glow + flame

    def river(self):
        self.river_line = None
        if not self.spec.get("river"):
            return
        d = self.sea_dir if self.sea_dir is not None else np.array([0.25, 0.97])
        d = d / np.linalg.norm(d)
        side = np.array([-d[1], d[0]])
        lean = self.s * 0.2 * (1 if self.g.random() < 0.5 else -1)
        points = [self.centre - d * self.w + side * lean * 2.4, self.centre - d * self.s * 0.9 + side * lean * 1.5,
                  self.centre + side * lean, self.centre + d * self.s * 1.1 + side * lean * 0.7,
                  self.centre + d * self.w + side * lean * 0.7]
        line = np.concatenate([wander(self.g, a, b, self.s * 0.07, 9)[:-1] for a, b in zip(points, points[1:])])
        self.river_line = line
        width = self.s * 0.075
        self.river_width = width
        self.ground.stroke(self.ground.water, line, width / 2)
        m = self.mat
        if self.sea_dir is not None:                    # (drawn only as far as the shore)
            fine = resample(line, 3)
            wet = [i for i, p in enumerate(fine) if self.ground.at(self.ground.sea, p)]
            line = fine[:wet[0] + 5] if wet else fine
            if wet:                                      # (open the sea's shore line at the river's mouth)
                mouth = fine[max(wet[0] - 3, 0):wet[0] + 4]
                self.under.append(f'<path d="{path(mouth, False)}" fill="none" stroke="{m["water"]}" stroke-width="{n(width - 2)}"/>')
        for w, colour in ((width + 7, shade(m["ground"], 0.7)), (width + 3, shade(m["ground"], 1.35)), (width, m["water"]),
                          (width * 0.45, m["deep"])):
            self.river_art.append(f'<path d="{path(line, False)}" fill="none" stroke="{colour}" stroke-width="{n(w)}" stroke-linecap="round" stroke-linejoin="round"/>')

    def rocks(self):
        relief = self.spec.get("relief", "plain")
        if relief not in ("mountain", "canyon"):
            return
        g, m = self.g, self.mat
        stone = {"adobe": "#9c5a34", "turf": "#8b8f94", "stone": "#8d8a85", "thatch": "#7d7466"}.get(m["kind"], "#8f857a")
        base = self.sea_dir if self.sea_dir is not None else np.array([0.0, 1.0])
        sides = [np.array([-base[1], base[0]]), np.array([base[1], -base[0]])]
        if relief == "mountain":
            sides.append(-base)
        for k, d in enumerate(sides):
            if relief == "mountain" and k == 1:
                d = (d - base * 0.2) / np.linalg.norm(d - base * 0.2)
            along = np.array([-d[1], d[0]])
            t = np.linspace(-self.w, self.w, 400)
            reach = self.s * (0.86 if relief == "canyon" else 0.98)
            off = reach + smooth(g, t.size, self.s * 0.2, 9) + smooth(g, t.size, self.s * 0.05, 3)
            edge = self.centre + along * t[:, None] + d * off[:, None]
            poly = np.r_[edge, edge[::-1] + d * (self.w * 2)]
            hit = self.ground.polygon(poly) & ~self.ground.water
            self.ground.rock |= hit
            self.under.append(f'<path d="{path(poly)}" fill="{shade(stone, 1.08)}" stroke="{INK}" stroke-width="2.4" stroke-linejoin="round"/>')
            step = self.s * 0.085
            seen = lambda p: -step * 2 <= p[0] <= self.w + step * 2 and -step * 2 <= p[1] <= self.h + step * 2
            # the face: tall slabs side by side, from the foot of the cliff to its brow
            foot = resample(edge, step * 0.62)
            for i in range(len(foot) - 1):
                a, b = foot[i], foot[i + 1]
                if not seen(a) or self.ground.at(self.ground.sea, (a + b) / 2):
                    continue
                high = step * g.uniform(1.1, 1.9)
                skew = along * g.uniform(-0.35, 0.35) * step
                slab = [a, b, b + d * high * g.uniform(0.7, 1.0) + skew, (a + b) / 2 + d * high * 1.12 + skew, a + d * high * g.uniform(0.7, 1.0) + skew]
                tone = g.uniform(0.68, 1.0)
                self.under.append(f'<path d="{path(slab)}" fill="{shade(stone, tone)}" stroke="{INK}" stroke-width="1.5" stroke-linejoin="round"/>'
                                  f'<path d="{path([a, (a + b) / 2, slab[3], slab[4]])}" fill="{shade(stone, tone * 0.78)}"/>')
            # the top: ledges, then loose boulders
            for p in resample(edge + d * step * 3.4, step * 1.5):
                if seen(p) and not self.ground.at(self.ground.sea, p) and g.random() < 0.85:
                    self.under.append(self.crag(p + g.uniform(-0.6, 0.6, 2) * step, step * g.uniform(0.6, 1.3), shade(stone, g.uniform(0.9, 1.1))))
            for _ in range(260):
                p = edge[int(g.integers(len(edge)))] + d * g.uniform(2.2, 14) * step + along * g.uniform(-3, 3) * step
                if seen(p) and not self.ground.at(self.ground.sea, p):
                    self.under.append(self.crag(p, step * g.uniform(0.12, 0.45), shade(stone, g.uniform(0.85, 1.12))))

    def crag(self, p, size, colour) -> str:
        g = self.g
        k = int(g.integers(5, 8))
        a = np.sort(g.uniform(0, 2 * math.pi, k) * 0.35 + np.arange(k) * 2 * math.pi / k)
        rad = size * g.uniform(0.7, 1.15, k)
        pts = p + np.c_[np.cos(a), np.sin(a)] * rad[:, None]
        peak = p + np.array([-0.18, -0.2]) * size
        out = [f'<path d="{path(pts)}" fill="{colour}" stroke="{INK}" stroke-width="1.5" stroke-linejoin="round"/>']
        dark = [i for i in range(k) if math.cos((a[i] + a[(i + 1) % k]) / 2 - math.pi / 4) > 0.45]
        for i in dark:
            out.append(f'<path d="{path([peak, pts[i], pts[(i + 1) % k]])}" fill="{shade(colour, 0.72)}"/>')
        out.append(f'<path d="M{n(peak[0])} {n(peak[1])}L{n(pts[0][0])} {n(pts[0][1])}M{n(peak[0])} {n(peak[1])}L{n(pts[k // 2][0])} {n(pts[k // 2][1])}" stroke="{INK}" stroke-width="0.8" fill="none" opacity="0.6"/>')
        return "".join(out)

    # ── the rise and fall of the ground ──
    def relief(self):
        """Heights on a 4 m grid: broad swells and hills, falling to the water, with a crag for a citadel."""
        g, r, step = self.g, self.s, 4.0
        self.step = step
        kind = self.spec.get("relief", "plain")
        amount = self.spec.get("hills")
        if amount is None:
            amount = {"hills": 0.9, "mountain": 0.85, "canyon": 0.4, "dunes": 0.2, "cavern": 0.4}.get(kind, 0.3)
        if self.spec.get("wetland"):
            amount = min(amount, 0.08)
        tall = 5 + 34 * amount
        xs, ys = np.arange(0, self.w, step), np.arange(0, self.h, step)
        xx, yy = np.meshgrid(xs, ys)
        high = np.zeros_like(xx)
        for cell, part in ((r * 0.9, 0.34), (r * 0.42, 0.14), (r * 0.2, 0.04)):     # swells upon swells
            knots = g.uniform(-1, 1, (int(self.h / cell) + 3, int(self.w / cell) + 3))
            u, v = xx / cell, yy / cell
            i, j = u.astype(int), v.astype(int)
            fu, fv = (3 - 2 * (u - i)) * (u - i) ** 2, (3 - 2 * (v - j)) * (v - j) ** 2
            high += part * tall * ((knots[j, i] * (1 - fu) + knots[j, i + 1] * fu) * (1 - fv)
                                   + (knots[j + 1, i] * (1 - fu) + knots[j + 1, i + 1] * fu) * fv)
        mound = lambda c, size, rise: rise * np.exp(-(((xx - c[0]) ** 2 + (yy - c[1]) ** 2) / size ** 2))
        for k in range(int(2 + amount * 5) * 4):
            a, far = g.uniform(0, 2 * math.pi), g.uniform(0.3, 3.4) * r
            c = self.centre + np.array([math.cos(a), math.sin(a)]) * far
            high += mound(c, r * g.uniform(0.25, 0.55), tall * amount * g.uniform(0.35, 0.9))
        self.acropolis = None                           # (a rise that can take a stronghold, whether or not one stands)
        if not self.spec.get("wetland"):
            for _ in range(60):
                a = g.uniform(0, 2 * math.pi)
                c = self.centre + np.array([math.cos(a), math.sin(a)]) * r * 0.55
                if not any(self.ground.at(layer, c + off) for layer in (self.ground.water, self.ground.rock)
                           for off in ((0, 0), (r * .18, 0), (-r * .18, 0), (0, r * .18), (0, -r * .18))):
                    self.acropolis = c
                    high += mound(c, r * 0.27, 9 + tall * 0.55)
                    break
        if kind == "mountain":
            high += np.clip((np.hypot(xx - self.centre[0], yy - self.centre[1]) - r * 0.5) / (r * 0.8), 0, 1) * tall * 0.7
        # level the middle for the market, and let all fall to the water's edge
        mid = float(high[min(int(self.centre[1] / step), len(ys) - 1), min(int(self.centre[0] / step), len(xs) - 1)])
        flat = mound(self.centre, r * 0.2, 1.0)
        high = high * (1 - flat) + mid * flat
        high -= min(float(np.percentile(high, 2)), 0.0) - 1.0
        wet = self.ground.water[np.ix_(ys.astype(int), xs.astype(int))]
        reach = int(max(r * 0.4, tall * 5) / step) + 1
        far = np.where(wet, 0, reach)
        for _ in range(reach):
            grown = np.pad(far, 1, constant_values=reach)
            far = np.minimum(far, np.minimum(np.minimum(grown[:-2, 1:-1], grown[2:, 1:-1]),
                                             np.minimum(grown[1:-1, :-2], grown[1:-1, 2:])) + 1)
        near = np.clip(far / reach, 0, 1)
        high *= near * (2 - near)
        self.high = high
        self.gy, self.gx = np.gradient(high, step)
        self.flat = wet | self.ground.rock[np.ix_(ys.astype(int), xs.astype(int))]
        span = float(np.percentile(high, 99))
        self.interval = next((v for v in (2, 3, 5, 8, 10) if span / v <= 8), 15)
        if self.acropolis is not None:                   # (no lane is laid over it)
            self.ground.reserve(*self.acropolis, r * 0.34, r * 0.34)

    def _cell(self, p):
        return (min(max(int(p[1] / self.step + 0.5), 0), self.high.shape[0] - 1),
                min(max(int(p[0] / self.step + 0.5), 0), self.high.shape[1] - 1))

    def height(self, p) -> float:
        return float(self.high[self._cell(p)])

    def slope(self, p) -> tuple[float, float]:
        at = self._cell(p)
        return float(self.gx[at]), float(self.gy[at])

    def terraces(self):
        """Retaining walls along the contours where the town stands steep, and stairs where streets climb them."""
        m = self.mat
        self.walls_of_earth: list[str] = []
        self.stairs: list[str] = []
        if m["kind"] in ("snow", "thatch", "turf") or self.peak < 900:
            return
        stone = shade(m["wall"], 0.92)
        top = float(self.high.max())
        rise = max(self.interval * 1.5, 7)
        levels = np.arange(rise, top, rise)
        roads = np.concatenate([resample(pts, 2) for pts, _, _ in self.roads])
        wide = max(float(np.mean([w for _, w, _ in self.roads])), 4.0)
        for level in levels:
            for loop in contours(self.high - level, self.step):
                run: list = []
                for p in np.r_[loop, loop[:1]]:
                    gx, gy = self.slope(p)
                    steep = (math.hypot(gx, gy) > 0.25 and self.ground.at(self.within, p)
                             and not self.ground.at(self.ground.water, p) and not self.ground.at(self.ground.rock, p)
                             and not self.ground.at(self.ground.reserved, p)
                             and float(((roads - p) ** 2).sum(axis=1).min()) > (wide * 0.8) ** 2)
                    if steep and len(run) < self.g.integers(14, 90):
                        run.append(p)
                        continue
                    self._earth_wall(run, stone)
                    run = []
                self._earth_wall(run, stone)
        for pts, width, main in self.roads:
            line = resample(pts, 1.5)
            last = -9
            band = np.array([int(self.height(p) // 5) for p in line])
            for i in np.nonzero(np.diff(band))[0]:
                p = line[i]
                gx, gy = self.slope(p)
                if i - last < 8 or math.hypot(gx, gy) < 0.17 or not self.ground.at(self.within, p):
                    continue
                last = i
                t = line[min(i + 2, len(line) - 1)] - line[max(i - 2, 0)]
                t = t / max(float(np.hypot(*t)), 1e-6)
                side = np.array([-t[1], t[0]]) * (width / 2 + 0.4)
                treads = "".join(f"M{n(q[0] - side[0])} {n(q[1] - side[1])}L{n(q[0] + side[0])} {n(q[1] + side[1])}"
                                 for q in (p + t * k * 1.5 for k in range(-2, 3)))
                self.stairs.append(f'<path d="{treads}" stroke="{INK}" stroke-width="0.8" opacity="0.65"/>')

    def _earth_wall(self, run, stone):
        if len(run) < 12:
            return
        d = path(run, False)
        gx, gy = self.slope(run[len(run) // 2])
        down = -np.array([gx, gy]) / max(math.hypot(gx, gy), 1e-6)
        self.ground.stroke(self.ground.full, run, 2.2)
        self.walls_of_earth.append(
            f'<path d="{d}" fill="none" stroke="#000" opacity="0.3" stroke-width="4.5" transform="translate({n(down[0] * 3)} {n(down[1] * 3)})"/>'
            f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="3.8" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="{d}" fill="none" stroke="{stone}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="2.4" stroke-dasharray="0.4 3.2" opacity="0.5"/>')

    def hillshade(self) -> list[str]:
        """The shape of the ground from above: light from the north-west, and contour lines."""
        gx, gy = self.gx * 2.2, self.gy * 2.2                    # (heights drawn bolder than they are)
        tone = (gx + gy) / np.sqrt(1 + gx ** 2 + gy ** 2)        # rising to the south-east: lit
        for _ in range(2):
            grown = np.pad(tone, 1, mode="edge")
            tone = (grown[:-2, 1:-1] + grown[2:, 1:-1] + grown[1:-1, :-2] + grown[1:-1, 2:] + tone * 2) / 6
        tone = np.where(self.flat, 0.0, tone)
        out = []
        x0, y0, w, h = self.view
        i, j = int(x0 // self.step), int(y0 // self.step)
        part = np.s_[j:int((y0 + h) // self.step) + 2, i:int((x0 + w) // self.step) + 2]
        corner = np.array([i, j]) * self.step
        tone = tone[part]

        def fill(field, colour, opacity, extra=""):
            d = "".join(path(loop + corner) for loop in contours(field, self.step))
            if d:
                out.append(f'<path d="{d}" fill="{colour}" fill-opacity="{opacity}" fill-rule="evenodd"{extra}/>')

        for cut in (0.08, 0.2, 0.38, 0.6):
            fill(-tone - cut, "#1d1208", 0.11)
            fill(tone - cut, "#fff6dc", 0.12)
        shading, out = out, []
        dry = np.where(self.flat, -1.0, self.high)[part]
        for k, level in enumerate(np.arange(self.interval, float(dry.max()), self.interval), 1):
            fill(dry - level, "#fff6dc", 0.035,
                 f' stroke="{INK}" stroke-width="{1.1 if k % 4 == 0 else 0.6}" stroke-opacity="{0.45 if k % 4 == 0 else 0.28}"')
        return [layer("shading", shading), layer("contours", out)]

    # ── streets ──
    def reach(self, angle: float, limit: float) -> float:
        """How far from the middle a ray runs before the sea or rock (a river is no bar: it is bridged)."""
        d = np.array([math.cos(angle), math.sin(angle)])
        for dist in np.arange(8.0, limit, 4.0):
            p = self.centre + d * dist
            if self.ground.at(self.ground.sea, p) or self.ground.at(self.ground.rock, p):
                return float(dist)
        return float(limit)

    def streets(self):
        g, s = self.stream("streets"), self.s
        # the market: the nearest dry open spot to the middle, on one bank
        for _ in range(300):
            if not any(self.ground.at(layer, self.centre + off)
                       for layer in (self.ground.water, self.ground.rock, self.ground.reserved)
                       for off in (np.array([x, y]) for x in (-s * 0.14, 0, s * 0.14) for y in (-s * 0.14, 0, s * 0.14))):
                break
            self.centre = np.array([self.w / 2, self.h / 2]) + g.uniform(-0.45, 0.45, 2) * s
        want = int(g.integers(3, 6))                     # (the roads that met here before there was a town)
        start = g.uniform(0, 2 * math.pi)
        angles: list[float] = []
        if self.shape == "ribbon":                       # one long way through, along the shore if there is one
            axis = (math.atan2(self.sea_dir[1], self.sea_dir[0]) + math.pi / 2 if self.sea_dir is not None
                    else float(g.uniform(-0.3, 0.3)))
            self.axis = axis
            for a in (axis, axis + math.pi, axis - math.pi / 2):
                if self.reach(a, self.w) >= s * 1.25:
                    angles.append(a)
        for k in range(48 if self.shape != "ribbon" or len(angles) < 2 else 0):
            a = start + k * 2.39996                      # (the golden angle: well spread)
            if any(abs(math.remainder(a - b, 2 * math.pi)) < 1.9 / want * 1.6 for b in angles):
                continue
            if self.reach(a, self.w) < s * 1.25:         # ends in the sea or a cliff: no road leaves that way
                continue
            angles.append(a)
            if len(angles) == want:
                break
        if len(angles) < 2:                              # a canyon: in at one end, out at the other
            for k in range(72):
                a = k * math.pi / 36
                if self.reach(a, self.w) > s * 0.9 and all(abs(math.remainder(a - b, 2 * math.pi)) > 1.2 for b in angles):
                    angles.append(a)
                if len(angles) >= 3:
                    break
        if self.cavern:
            angles = [a for a, _ in self.tunnels]
        self.main_angles = angles
        peak_step = self.step_for(self.peak)
        self.r = STEPS[peak_step]
        main_w = min(max(self.r * 0.03, 4.5), 12)
        for k, a in enumerate(angles):
            if self.cavern:
                self.roads.append((self.tunnels[k][1], main_w, True))
                continue
            end = self.centre + np.array([math.cos(a), math.sin(a)]) * self.w
            self.roads.append((wander(g, self.centre, end, s * (0.03 if self.trad["streets"] == "grid" else 0.11)), main_w, True))
        for i, (pts, width, main) in enumerate(self.roads):
            fine = resample(pts, 5)
            wet = [k for k, p in enumerate(fine) if self.ground.at(self.ground.sea, p)]
            self.roads[i] = (fine[:max(wet[0], 2)] if wet else fine, width, main)
        if self.spec.get("oasis"):
            rx, ry = s * 0.43, s * 0.32
            for i, (pts, width, main) in enumerate(self.roads):
                fine = resample(pts, 5)
                rel = fine - self.pool
                far = np.hypot(rel[:, 0] / rx, rel[:, 1] / ry)
                near = far < 1
                fine[near] = self.pool + rel[near] / np.maximum(far[near], 0.05)[:, None]
                self.roads[i] = (fine, width, main)
        # the way down to the water
        if self.sea_dir is not None:
            end = self.centre + self.sea_dir * self.reach(math.atan2(self.sea_dir[1], self.sea_dir[0]), self.w)
            self.roads.append((wander(g, self.centre, end, s * 0.05), main_w, True))
        for pts, _, _ in self.roads:                    # (one width here, or the town's size would move what follows)
            self.ground.stroke(self.ground.full, pts, 5.0)
        through = len(self.roads)
        # then the town, step by step outward, each step leaving what the earlier ones laid
        made = 0
        for step in range(peak_step + 1):
            self.bounds(STEPS[step])
            people = people_in(self.dry_area(STEPS[step]) / self.compact)
            self.reserve_spots(step, people)
            laid = len(self.roads)
            made = self.side_streets(step, people, made, min(max(STEPS[step] * 0.03, 4.5), 12))
            for pts, width, _ in self.roads[laid:]:
                self.ground.stroke(self.ground.full, pts, width / 2 + 0.8)
        for pts, width, _ in self.roads[:through]:
            self.ground.stroke(self.ground.full, pts, width / 2 + 0.8)
        self.plaza = max(self.r * 0.11, 13.0)
        self.ground.full |= ((self.ground.xx - self.centre[0]) ** 2 + (self.ground.yy - self.centre[1]) ** 2) < self.plaza ** 2
        self.frame()
        self.great()
        self.greens()

    def dry_area(self, radius: float) -> float:
        """The buildable ground a town of that reach would hold: what water and rock leave of its round."""
        total = 0.0
        for a in np.linspace(0, 2 * math.pi, 49)[:-1]:
            total += self.reach(a, radius) ** 2
        return total * math.pi / 48

    def step_for(self, pop: int) -> int:
        """The first step of outward growth with room enough for so many."""
        need = area_of(pop) * self.compact
        return next((k for k, radius in enumerate(STEPS) if radius >= 80 and self.dry_area(radius) >= need), len(STEPS) - 1)

    def frame(self):
        """What the page shows of the canvas."""
        spread = {"ribbon": 4.0, "sprawl": 3.5}.get(self.shape, 3.2)
        w = float(int(min(max(self.r * spread, 300 if self.trad["plan"] == "dome" else 340), self.w)))
        h = float(int(min(w * (0.68 if self.shape == "ribbon" else 0.78), self.h)))
        x = float(int(min(max(self.centre[0] - w / 2, 0), self.w - w)))
        y = float(int(min(max(self.centre[1] - h / 2, 0), self.h - h)))
        self.view = (x, y, w, h)

    def reserve_spots(self, step: int, people: float):
        """Ground kept from the lanes for what is not a house, chosen as the town first reaches that size."""
        r, s = STEPS[step], self.s
        g = self.stream(f"spots{step}")

        def spot(w, d, near, far, turn=0.0, within=None):
            for _ in range(300):
                a, dist = g.uniform(0, 2 * math.pi), g.uniform(near, max(far, near + 1))
                p = self.centre + np.array([math.cos(a), math.sin(a)]) * dist
                if self.ground.take(p[0], p[1], turn, w, d, 3.0, within):
                    self.ground.reserve(p[0], p[1], max(w, d) + 10, max(w, d) + 10)
                    return p
            return None

        def green(near, far, size, within=None):
            w, d, turn = size * g.uniform(0.9, 1.3), size * g.uniform(0.7, 1.0), g.uniform(0, math.pi)
            p = spot(w, d, near, far, turn, within)
            if p is not None:
                self.green_spots.append((p, w, d, turn, size))

        snow = self.mat["kind"] == "snow"
        planned = self.trad["streets"] in ("grid", "rings")
        if step == 0:                                    # (before there is any lane to be in the way)
            p = spot(46, 46, 34, 110)
            if p is not None:
                self.spots["worship"] = p
            if planned and not snow:                     # a town laid out to a plan sets its squares out with it
                for near, far, size in ((60, 120, 36), (140, 220, 60), (230, 320, 76)):
                    green(near, far, size)
        if self.spec.get("relief") == "dunes" and "inn" not in self.spots and r >= 140:
            p = spot(60, 60, r * 0.4, r * 0.85, within=self.within)
            if p is not None:
                self.spots["inn"] = p
        if not planned and not snow and len(self.green_spots) < len(GREEN_AT) and people >= GREEN_AT[len(self.green_spots)]:
            green(r * 0.3, r * 0.85, max(min(r * 0.24, 80), 30), self.within)

    def side_streets(self, step: int, people: float, made: int, main_w: float) -> int:
        """The streets laid as the town grows to `STEPS[step]`; returns how many lanes it has by then."""
        g, r = self.stream(f"lanes{step}"), STEPS[step]
        last = STEPS[step - 1] if step else 0.0
        narrow = max(main_w * 0.5, 2.6)
        kind = self.trad["streets"]
        gap = GAP
        if kind == "grid":
            a = self.main_angles[0] if self.main_angles else 0.0
            u, v = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
            far = r * 1.9
            for axis, other in ((u, v), (v, u)):
                for k in range(-int(far / gap), int(far / gap) + 1):
                    mid = self.centre + other * (k * gap)
                    self.add_street(resample(np.array([mid - axis * far, mid + axis * far]), 10), narrow)
            return made
        if kind == "rings":
            for k in range(1, int(r * 1.9 / gap) + 1):
                ring = k * gap
                a = np.linspace(0, 2 * math.pi, 90)
                rad = ring + smooth(self.stream(f"ring{k}"), a.size, gap * 0.1, 8)
                rad[-1] = rad[0]
                self.add_street(self.centre + np.c_[np.cos(a), np.sin(a)] * rad[:, None], narrow)
            return made
        taken = [p for pts, _, _ in self.roads for p in resample(pts, 8)
                 if abs(p[0] - self.centre[0]) < r * 2.4 and abs(p[1] - self.centre[1]) < r * 2.4]
        queue = []                                       # what of the streets so far lies within the town
        for pts, _, _ in self.roads:
            line = resample(pts, 8)
            inside = line[[self.ground.at(self.within, p) for p in line]]
            if len(inside) >= 4:
                queue.append(inside)
        persons = {"longhouse": 14, "round": 5, "courtyard": 7}.get(self.trad["plan"], 5)
        wanted = min(int((r / gap) ** 2 * 3.2), max(int(people / persons / (3 if persons == 14 else 11)), 2)) - made
        tries = 0
        starts: list = [pts[0] for pts, _, main in self.roads if not main]
        while queue and wanted > 0 and tries < 80 + wanted * 30:
            tries += 1
            src = queue[int(g.integers(len(queue)))]
            line = resample(src, 8)
            if len(line) < 4:
                continue
            i = int(g.integers(1, len(line) - 2))
            if self.outer(line[i]) > -r * 0.08:
                continue
            if any(np.hypot(*(line[i] - q)) < gap * 0.6 for q in starts):
                continue
            tangent = line[i + 1] - line[i - 1]
            a = math.atan2(tangent[1], tangent[0]) + (math.pi / 2) * (1 if g.random() < 0.5 else -1) + g.uniform(-0.35, 0.35)
            long = g.uniform(gap * 1.2, gap * 3.2)
            end = line[i] + np.array([math.cos(a), math.sin(a)]) * long
            pts = resample(wander(g, line[i], end, gap * 0.16, 9), 6)
            if float(np.hypot(*self.slope(line[i]))) > 0.07 and g.random() < 0.75:     # on a hillside, along it
                p, way, walk = line[i].copy(), np.array([math.cos(a), math.sin(a)]), [line[i]]
                for _ in range(int(long / 6)):
                    gx, gy = self.slope(p)
                    along = np.array([-gy, gx]) / max(math.hypot(gx, gy), 1e-6)
                    way = way * 0.5 + (along if along @ way >= 0 else -along) * 0.5
                    way /= max(float(np.hypot(*way)), 1e-6)
                    p = p + way * 6
                    walk.append(p)
                pts = np.array(walk)
            others = np.array(taken)
            keep = [pts[0]]
            for k, p in enumerate(pts[1:], 1):
                if (self.ground.at(self.ground.water, p) or self.ground.at(self.ground.rock, p)
                        or self.ground.at(self.ground.reserved, p) or not self.ground.at(self.within, p)):
                    break
                near = float(np.hypot(*(others - p).T).min())
                if near < gap * (0.55 if k * 6 > gap * 0.7 else 0.04 * k):
                    break
                keep.append(p)
            if len(keep) * 6 < gap * 0.8:
                continue
            keep = np.array(keep)
            starts.append(line[i])
            self.roads.append((keep, narrow, False))
            taken.extend(keep)
            queue.append(keep)
            wanted -= 1
            made += 1
        return made

    def add_street(self, pts, width):
        """A laid-out street, broken where it meets water or rock."""
        run: list = []
        for p in pts:
            bad = (any(self.ground.at(layer, p) for layer in (self.ground.water, self.ground.rock, self.ground.reserved))
                   or not self.ground.at(self.within, p) or self.ground.at(self.laid, p))
            if bad:
                if len(run) > 2:
                    self.roads.append((np.array(run), width, False))
                run = []
            else:
                run.append(p)
        if len(run) > 2:
            self.roads.append((np.array(run), width, False))

    # ── walls ──
    def bounds(self, r: float):
        """The line a town of that reach keeps within (where its walls run, if it has any)."""
        g = self.stream("bounds")                           # (the same outline at every size, only larger)
        angles = np.linspace(0, 2 * math.pi, 97)[:-1]
        if self.shape == "sprawl":                          # arms out along the roads, waists between them
            lobes = np.max([np.exp(-(np.angle(np.exp(1j * (angles - a))) / 0.62) ** 2) for a in self.main_angles], axis=0)
            rad = 0.85 + 0.38 * lobes + smooth(g, angles.size, 0.08, 7)
            rad = np.clip(rad, 0.7, 1.35)
            rad *= r * 1.08 / math.sqrt(float(np.mean(rad ** 2)))
        elif self.shape == "ribbon":
            axis = getattr(self, "axis", self.main_angles[0] if self.main_angles else 0.0)
            long = min(1.75, 0.9 * min(2.0 / max(abs(math.cos(axis)), 1e-6), 1.36 / max(abs(math.sin(axis)), 1e-6)))
            wide = 1.15 / long                                  # (as much ground, however long)
            rad = r * long * wide / np.hypot(wide * np.cos(angles - axis), long * np.sin(angles - axis))
            rad = rad * (1 + smooth(g, angles.size, 0.06, 6))
        elif self.shape == "square":
            turn = angles - (self.main_angles[0] if self.main_angles else 0.0)
            rad = r * 0.97 / (np.abs(np.cos(turn)) ** 7 + np.abs(np.sin(turn)) ** 7) ** (1 / 7)
            rad = rad * (1 + smooth(g, angles.size, 0.025, 6))
        else:
            rad = r * 1.06 * (1 + smooth(g, angles.size, 0.05, 8))
        ring, open_side = [], []
        for a, rr in zip(angles, rad):
            reach = self.reach(a, rr + 14)
            ring.append(self.centre + np.array([math.cos(a), math.sin(a)]) * min(rr, reach - 5))
            open_side.append(reach >= rr + 13)          # water or rock there guards that side by itself
        self.within = self.ground.polygon(ring)
        self.ring, self.open_side = ring, open_side
        self.ring_at = angles, np.array([float(np.hypot(*(p - self.centre))) for p in ring])

    def extent(self, angle: float) -> float:
        """How far the town reaches from its middle that way."""
        return float(np.interp(angle % (2 * math.pi), self.ring_at[0], self.ring_at[1], period=2 * math.pi))

    def outer(self, p) -> float:
        """How far a spot lies beyond the town's line (below zero inside it)."""
        d = p - self.centre
        return float(np.hypot(*d)) - self.extent(math.atan2(d[1], d[0]))

    def walls(self):
        r, g, ring, open_side = self.r, self.g, self.ring, self.open_side
        if not self.spec.get("walls"):
            return
        m = self.mat
        palisade = m["kind"] in ("turf", "thatch") or self.peak < 900
        width = max(min(r * 0.022, 7), 2.6)
        roads = [resample(pts, 3) for pts, _, main in self.roads if main]
        gates = []
        segments = []
        for i in range(len(ring)):
            a, b = ring[i], ring[(i + 1) % len(ring)]
            if not (open_side[i] or open_side[(i + 1) % len(ring)]):
                continue
            pts = resample(np.array([a, b]), 2.5)
            run = []
            for p in pts:
                near = min((float(np.hypot(*(road - p).T).min()) for road in roads), default=1e9)
                wet = any(self.ground.at(layer, p) for layer in (self.ground.water, self.ground.rock, self.ground.reserved))
                if near < width * 1.3 or wet:
                    if near < width * 1.3 and all(np.hypot(*(p - q)) > width * 6 for q in gates):
                        gates.append(p)
                    if len(run) > 1:
                        segments.append(run)
                    run = []
                else:
                    run.append(p)
            if len(run) > 1:
                segments.append(run)
        colour = "#7a5a3a" if palisade else m["wall"]
        for run in segments:
            d = path(run, False)
            self.ground.stroke(self.ground.full, run, width / 2 + 2.5)
            self.top.append(f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="{n(width + 2)}" stroke-linecap="round"/>')
            self.top.append(f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{n(width)}" stroke-linecap="round"/>')
            if palisade:
                self.top.append(f'<path d="{d}" fill="none" stroke="{shade(colour, 0.55)}" stroke-width="{n(width)}" stroke-dasharray="0.7 2.1"/>')
            else:
                self.top.append(f'<path d="{d}" fill="none" stroke="{shade(colour, 0.7)}" stroke-width="{n(width * 0.35)}" stroke-dasharray="{n(width * 0.5)} {n(width * 0.5)}"/>')
        spaced, walked = [], 0.0
        for i, p in enumerate(ring):
            walked += float(np.hypot(*(p - ring[i - 1])))
            if walked >= max(r * 0.3, 28):
                walked = 0.0
                spaced.append(i)
        towers = [p for i, p in enumerate(ring) if i in spaced and open_side[i]
                  and not self.ground.at(self.ground.water, p) and not self.ground.at(self.ground.reserved, p) and all(np.hypot(*(p - q)) > width * 3 for q in gates)]
        for p in towers:
            self.top.append(self.tower(p, width * 1.15, colour, square=False))
        for p in gates:
            a = math.atan2(*(p - self.centre)[::-1]) + math.pi / 2
            for side in (-1, 1):
                q = p + np.array([math.cos(a), math.sin(a)]) * side * width * 2
                self.top.append(self.tower(q, width * 1.2, colour, square=True))
                self.ground.full[self.ground.cells(q[0], q[1], 0, width * 2.4, width * 2.4) or ([], [])] = True

    def tower(self, p, size, colour, square) -> str:
        x, y = p
        if square:
            return (f'<rect x="{n(x - size)}" y="{n(y - size)}" width="{n(size * 2)}" height="{n(size * 2)}" fill="{colour}" stroke="{INK}" stroke-width="1.2"/>'
                    f'<rect x="{n(x - size * .55)}" y="{n(y - size * .55)}" width="{n(size * 1.1)}" height="{n(size * 1.1)}" fill="{shade(colour, 0.75)}" stroke="{INK}" stroke-width="0.6"/>')
        return (f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(size)}" fill="{colour}" stroke="{INK}" stroke-width="1.2"/>'
                f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(size * .55)}" fill="{shade(self.spec.get("accent", "#4a6a9a"), 1.0)}" stroke="{INK}" stroke-width="0.8"/>')

    # ── houses ──
    def house(self, x, y, a, w, d, roof=None, colour=None) -> str:
        """One roof seen from above, w along the street and d back from it, turned a radians."""
        g, m = self.g, self.mat
        roof = roof or m["roof"]
        colour = colour or m["roofs"][int(g.integers(len(m["roofs"])))]
        hw, hd = w / 2, d / 2
        lit, dim = shade(colour, 1.12), shade(colour, 0.74)
        box = lambda x0, y0, x1, y1, fill, extra="": f'<rect x="{n(x0)}" y="{n(y0)}" width="{n(x1 - x0)}" height="{n(y1 - y0)}" fill="{fill}"{extra}/>'
        ink = f' stroke="{INK}" stroke-width="0.7"'
        out = [box(-hw + 1.6, -hd + 2.0, hw + 1.6, hd + 2.0, "#000", ' opacity="0.28"')]        # its shadow
        if roof == "flat":
            out.append(box(-hw, -hd, hw, hd, colour, ink))
            lip = min(1.1, hw * 0.2)
            out.append(box(-hw + lip, -hd + lip, hw - lip, hd - lip, shade(colour, 0.92), f' stroke="{INK}" stroke-width="0.35"'))
            for _ in range(int(g.integers(0, 3))):
                px, py = g.uniform(-hw * 0.55, hw * 0.55), g.uniform(-hd * 0.55, hd * 0.55)
                pick = g.random()
                if pick < 0.35:
                    out.append(box(px - 1.1, py - 1.1, px + 1.1, py + 1.1, "#5b4330", ink))
                elif pick < 0.65:
                    out.append(f'<circle cx="{n(px)}" cy="{n(py)}" r="1" fill="#a4603a" stroke="{INK}" stroke-width="0.4"/>')
                elif min(hw, hd) > 4:
                    rr = min(hw, hd) * 0.5
                    out.append(f'<circle cx="0" cy="0" r="{n(rr)}" fill="{lit}" stroke="{INK}" stroke-width="0.7"/><circle cx="{n(-rr * .25)}" cy="{n(-rr * .25)}" r="{n(rr * .35)}" fill="{shade(colour, 1.3)}"/>')
            if min(w, d) > 7 and g.random() < 0.4:                       # an upper room, set back, with its own shadow
                uw, ud = w * g.uniform(0.38, 0.62), d * g.uniform(0.38, 0.62)
                ux, uy = (hw - uw / 2 - lip) * g.choice([-1, 1]), (hd - ud / 2 - lip) * g.choice([-1, 1])
                out.append(box(ux - uw / 2 + 1.1, uy - ud / 2 + 1.4, ux + uw / 2 + 1.1, uy + ud / 2 + 1.4, "#000", ' opacity="0.28"'))
                out.append(box(ux - uw / 2, uy - ud / 2, ux + uw / 2, uy + ud / 2, lit, ink))
                out.append(box(ux - uw / 2 + .9, uy - ud / 2 + .9, ux + uw / 2 - .9, uy + ud / 2 - .9, colour, f' stroke="{INK}" stroke-width="0.3"'))
            if g.random() < 0.16:                                        # a ladder
                lx = g.uniform(-hw * 0.5, hw * 0.5)
                out.append(f'<path d="M{n(lx)} {n(hd - 3.5)}v5.5M{n(lx + 1.6)} {n(hd - 3.5)}v5.5M{n(lx)} {n(hd - 2.5)}h1.6M{n(lx)} {n(hd - 1)}h1.6M{n(lx)} {n(hd + .5)}h1.6" stroke="#5b4330" stroke-width="0.45"/>')
            if g.random() < 0.14:                                        # a rug or washing laid out
                rx, ry = g.uniform(-hw * 0.5, hw * 0.1), g.uniform(-hd * 0.5, hd * 0.1)
                out.append(box(rx, ry, rx + 3.2, ry + 2.2, str(g.choice(["#a04a36", "#3f6f8a", "#c79a3b", "#6d4a7e"])), f' stroke="{INK}" stroke-width="0.35"'))
            if g.random() < 0.2:                                         # an awning over the door
                cloth = self.spec.get("accent", "#3f7f77")
                out.append(box(-hw * 0.7, -hd - 2.6, hw * 0.2, -hd + 0.3, cloth, f' stroke="{INK}" stroke-width="0.5"')
                           + f'<path d="M{n(-hw * 0.4)} {n(-hd - 2.6)}v2.9M{n(-hw * 0.1)} {n(-hd - 2.6)}v2.9" stroke="#fff" stroke-width="0.5" opacity="0.45"/>')
        else:
            long_x = w >= d
            if roof == "hip" or (roof == "slate" and g.random() < 0.5):
                ridge = (abs(w - d) / 2) if long_x else 0
                ridge_y = 0 if long_x else abs(d - w) / 2
                a1, a2 = (-ridge, -ridge_y), (ridge, ridge_y)
                c = [(-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)]
                if long_x:
                    faces = ([c[0], c[1], a2, a1], lit), ([c[1], c[2], a2], dim), ([c[2], c[3], a1, a2], shade(colour, 0.84)), ([c[3], c[0], a1], colour)
                else:
                    faces = ([c[0], c[1], a1], lit), ([c[1], c[2], a2, a1], dim), ([c[2], c[3], a2], shade(colour, 0.84)), ([c[3], c[0], a1, a2], colour)
                for pts, fill in faces:
                    out.append(f'<path d="{path(pts)}" fill="{fill}" stroke="{INK}" stroke-width="0.55" stroke-linejoin="round"/>')
            else:
                if long_x:
                    out += [box(-hw, -hd, hw, 0, lit), box(-hw, 0, hw, hd, dim)]
                    ridge_path = f"M{n(-hw)} 0H{n(hw)}"
                    courses = "".join(f"M{n(px)} {n(-hd)}V{n(hd)}" for px in np.arange(-hw + 2, hw - 1, 2.2))
                else:
                    out += [box(-hw, -hd, 0, hd, lit), box(0, -hd, hw, hd, dim)]
                    ridge_path = f"M0 {n(-hd)}V{n(hd)}"
                    courses = "".join(f"M{n(-hw)} {n(py)}H{n(hw)}" for py in np.arange(-hd + 2, hd - 1, 2.2))
                if roof in ("shingle", "slate", "thatch") and courses:
                    out.append(f'<path d="{courses}" stroke="{INK}" stroke-width="0.3" opacity="0.45" fill="none"/>')
                if roof == "turf":
                    for _ in range(int(w * d / 14)):
                        out.append(f'<circle cx="{n(g.uniform(-hw, hw))}" cy="{n(g.uniform(-hd, hd))}" r="0.7" fill="{shade(colour, g.choice([0.6, 1.3]))}"/>')
                out.append(box(-hw, -hd, hw, hd, "none", ink))
                out.append(f'<path d="{ridge_path}" stroke="{INK}" stroke-width="{1.4 if roof == "thatch" else 0.8}" fill="none"/>')
            if roof in ("gable", "slate", "shingle", "thatch") and max(w, d) > 9 and g.random() < 0.3:
                for k in (-1, 1)[:int(g.integers(1, 3))]:                # dormers looking out of one slope
                    if long_x:
                        px = k * hw * 0.42
                        out.append(box(px - 1.5, hd * 0.15, px + 1.5, hd * 0.8, colour, ink)
                                   + f'<path d="M{n(px)} {n(hd * .15)}V{n(hd * .8)}" stroke="{INK}" stroke-width="0.4"/>')
                    else:
                        py = k * hd * 0.42
                        out.append(box(hw * 0.15, py - 1.5, hw * 0.8, py + 1.5, colour, ink)
                                   + f'<path d="M{n(hw * .15)} {n(py)}H{n(hw * .8)}" stroke="{INK}" stroke-width="0.4"/>')
            if roof in ("gable", "slate", "hip") and g.random() < 0.75:
                px, py = (g.uniform(-hw * 0.6, hw * 0.6), -hd * 0.35) if long_x else (-hw * 0.35, g.uniform(-hd * 0.6, hd * 0.6))
                out.append(box(px - 0.9, py - 0.9, px + 0.9, py + 0.9, "#d8cfc0", ink))
        return f'<g transform="translate({n(x)} {n(y)}) rotate({n(math.degrees(a))})">{"".join(out)}</g>'

    def round_house(self, x, y, size) -> str:
        g, m = self.g, self.mat
        colour = m["roofs"][int(g.integers(len(m["roofs"])))]
        spokes = "".join(f"M0 0L{n(math.cos(t) * size)} {n(math.sin(t) * size)}" for t in np.linspace(0, 2 * math.pi, 15)[:-1] + g.uniform(0, 1))
        return (f'<g transform="translate({n(x)} {n(y)})"><circle cx="1.6" cy="2" r="{n(size)}" fill="#000" opacity="0.28"/>'
                f'<circle r="{n(size)}" fill="{colour}" stroke="{INK}" stroke-width="0.7"/>'
                f'<path d="M0 {n(-size)}A{n(size)} {n(size)} 0 0 1 0 {n(size)}A{n(size * .7)} {n(size)} 0 0 0 0 {n(-size)}" fill="{shade(colour, 0.76)}" transform="rotate(-45)"/>'
                f'<path d="{spokes}" stroke="{INK}" stroke-width="0.3" opacity="0.55"/>'
                f'<circle r="{n(size * .22)}" fill="{shade(colour, 0.55)}" stroke="{INK}" stroke-width="0.6"/></g>')

    def dome(self, x, y, size, a) -> str:
        """A low domed house, its covered doorway turned from the wind."""
        g = self.g
        colour = self.mat["roofs"][int(g.integers(len(self.mat["roofs"])))]
        door = size * 0.5
        rings = "".join(f'<circle cx="{n(-size * k)}" cy="{n(-size * k)}" r="{n(size * (1 - 1.9 * k))}" fill="none" stroke="#8ea6bb" stroke-width="0.5"/>' for k in (0.09, 0.2, 0.31))
        ticks = "".join(f"M{n(math.cos(t) * size * .78)} {n(math.sin(t) * size * .78)}L{n(math.cos(t) * size)} {n(math.sin(t) * size)}" for t in np.linspace(0, 2 * math.pi, 13)[:-1])
        return (f'<g transform="translate({n(x)} {n(y)})"><ellipse cx="2.6" cy="3" rx="{n(size * 1.05)}" ry="{n(size)}" fill="#26485f" opacity="0.3"/>'
                f'<g transform="rotate({n(math.degrees(a))})"><rect x="{n(size * .5)}" y="{n(-door * .6)}" width="{n(size * .95)}" height="{n(door * 1.2)}" rx="{n(door * .4)}" fill="#cfdbe5" stroke="{INK}" stroke-width="0.7"/>'
                f'<rect x="{n(size * 1.2)}" y="{n(-door * .38)}" width="{n(size * .22)}" height="{n(door * .76)}" fill="#33261d"/></g>'
                f'<circle r="{n(size)}" fill="{colour}" stroke="{INK}" stroke-width="0.7"/>'
                f'<path d="M{n(size * .71)} {n(-size * .71)}A{n(size)} {n(size)} 0 0 1 {n(-size * .71)} {n(size * .71)}A{n(size * 1.5)} {n(size * 1.5)} 0 0 0 {n(size * .71)} {n(-size * .71)}Z" fill="#a9bfd1"/>'
                f'{rings}<path d="{ticks}" stroke="#8ea6bb" stroke-width="0.5"/><circle r="{n(size * .13)}" fill="#4a3a30"/></g>')

    def long_house(self, x, y, a, w, d) -> str:
        g, m = self.g, self.mat
        colour = m["roofs"][int(g.integers(len(m["roofs"])))]
        hw, hd = w / 2, d / 2
        hull = f"M{n(-hw)} {n(-hd * .55)}Q0 {n(-hd * 1.45)} {n(hw)} {n(-hd * .55)}L{n(hw)} {n(hd * .55)}Q0 {n(hd * 1.45)} {n(-hw)} {n(hd * .55)}Z"
        half = f"M{n(-hw)} 0L{n(hw)} 0L{n(hw)} {n(hd * .55)}Q0 {n(hd * 1.45)} {n(-hw)} {n(hd * .55)}Z"
        ribs = "".join(f"M{n(px)} {n(-hd * .8)}V{n(hd * .8)}" for px in np.arange(-hw + 3, hw - 2, 3))
        return (f'<g transform="translate({n(x)} {n(y)}) rotate({n(math.degrees(a))})"><path d="{hull}" fill="#000" opacity="0.28" transform="translate(1.6 2.2)"/>'
                f'<path d="{hull}" fill="{shade(colour, 1.1)}"/><path d="{half}" fill="{shade(colour, 0.76)}"/>'
                f'<path d="{ribs}" stroke="{INK}" stroke-width="0.35" opacity="0.4"/>'
                f'<path d="{hull}" fill="none" stroke="{INK}" stroke-width="0.9"/><path d="M{n(-hw)} 0H{n(hw)}" stroke="{INK}" stroke-width="1"/>'
                f'<rect x="-2" y="-1.4" width="4" height="2.8" fill="#3a2f27" stroke="{INK}" stroke-width="0.5"/></g>')

    def build_one(self, x, y, a, scale=1.0, within=None) -> bool:
        """Try to set a house at a spot; True if there was room."""
        if not self.raise_house(x, y, a, scale * (1.25 if self.cavern else 1.08), within):
            return False
        self.homes.append((x, y, a))
        return True

    def raise_house(self, x, y, a, scale, within) -> bool:
        g, plan = self.g, self.trad["plan"]
        ground = self.ground
        if plan == "round":
            size = g.uniform(4.6, 7.4) * scale
            if not ground.take(x, y, a, size * 1.8, size * 1.8, 1.6, within):
                return False
            if self.mat.get("stilts"):
                self.top.append(self.deck(x, y, a, size * 2.3, size * 2.3))
            self.top.append(self.round_house(x, y, size))
            return True
        if plan == "dome":
            size = g.uniform(3.8, 6.4) * scale
            if not ground.take(x, y, a, size * 2.2, size * 2.2, 1.6, within):
                return False
            turn = 0.45 + g.uniform(-0.5, 0.5)
            if g.random() < 0.35:                                        # a store dome against its side
                b = turn + math.pi * g.uniform(0.8, 1.2)
                px, py, small = x + math.cos(b) * size * 1.35, y + math.sin(b) * size * 1.35, size * 0.6
                if ground.take(px, py, a, small * 1.2, small * 1.2, 0.0, within):
                    self.top.append(self.dome(px, py, small, b))
            self.top.append(self.dome(x, y, size, turn))
            return True
        if plan == "longhouse":
            if self.stores:                                       # a store or byre beside the great houses
                w, d = g.uniform(6, 9) * scale, g.uniform(5, 7) * scale
                if not ground.take(x, y, a, w, d, 2.0, within):
                    return False
                self.top.append(self.house(x, y, a, w, d))
                return True
            w, d = g.uniform(20, 32) * scale, g.uniform(8.5, 11) * scale
            if not ground.take(x, y, a, w, d * 1.2, 2.2, within):
                return False
            self.top.append(self.long_house(x, y, a, w, d))
            return True
        w, d = g.uniform(9, 17) * scale, g.uniform(8, 12) * scale
        if plan == "courtyard" and g.random() < 0.6:
            w, d = g.uniform(16, 24) * scale, g.uniform(15, 21) * scale
            if not ground.take(x, y, a, w, d, 0.5, within):
                return False
            c, s = math.cos(a), math.sin(a)
            wing = min(w, d) * 0.3
            colour = self.mat["roofs"][int(g.integers(len(self.mat["roofs"])))]
            court = self.mat["street"] if g.random() < 0.6 else shade(self.mat["field"], 0.9)
            self.top.append(f'<g transform="translate({n(x)} {n(y)}) rotate({n(math.degrees(a))})"><rect x="{n(-w / 2)}" y="{n(-d / 2)}" width="{n(w)}" height="{n(d)}" fill="{court}" stroke="{INK}" stroke-width="0.7"/>'
                            + (f'<circle r="{n(g.uniform(1, 2.2))}" fill="#4f7a3a" stroke="{INK}" stroke-width="0.4"/>' if g.random() < 0.5 else "") + "</g>")
            for lx, ly, lw, ld in ((0, -d / 2 + wing / 2, w, wing), (-w / 2 + wing / 2, wing / 2, wing, d - wing),
                                   (w / 2 - wing / 2, wing / 2, wing, d - wing), (0, d / 2 - wing * 0.35, w - 2 * wing, wing * 0.7)):
                if ld == wing * 0.7 and g.random() < 0.35:
                    continue
                self.top.append(self.house(x + lx * c - ly * s, y + lx * s + ly * c, a, lw, ld, colour=colour))
            return True
        if not ground.take(x, y, a, w, d, 1.4 if self.mat.get("stilts") else 0.6, within):
            return False
        colour = self.mat["roofs"][int(g.integers(len(self.mat["roofs"])))]
        c, s = math.cos(a), math.sin(a)
        if self.mat.get("stilts"):
            self.top.append(self.deck(x, y, a, w + 3.2, d + 3.2))
            self.top.append(self.house(x, y, a, w, d, colour=colour))
            return True
        roofs = self.mat["roofs"]
        kind = g.random()
        if kind < 0.18 and w > 12 and self.mat["roof"] != "snowcap":     # a row under one range, house by house
            units = int(w // 5.5)
            each = w / units
            for i in range(units):
                depth = d * g.uniform(0.82, 1.0)
                lx, ly = -w / 2 + each * (i + 0.5), (depth - d) / 2
                self.top.append(self.house(x + lx * c - ly * s, y + lx * s + ly * c, a, each - 0.2, depth,
                                           colour=roofs[int(g.integers(len(roofs)))]))
            return True
        self.top.append(self.house(x, y, a, w, d, colour=colour))
        if kind < 0.62:                                                  # wings behind: an L, or a U about a yard
            sides = [g.choice([-1, 1])] if kind < 0.5 else [-1, 1]
            for side in sides:
                ww, wd = g.uniform(4.5, 7.5) * scale, g.uniform(6, 11) * scale
                lx, ly = (w / 2 - ww / 2) * side, d / 2 + wd / 2
                px, py = x + lx * c - ly * s, y + lx * s + ly * c
                if ground.take(px, py, a, ww, wd - 1.6, 0.4, within):
                    self.top.append(self.house(px, py, a, ww, wd, colour=colour))
        if g.random() < 0.2:                                             # barrels and crates by the wall
            for k in range(int(g.integers(2, 5))):
                lx, ly = w / 2 + 1.3, -d / 2 + 1.5 + k * 1.7
                px, py = x + lx * c - ly * s, y + lx * s + ly * c
                if not ground.at(ground.full, (px, py)) and not ground.at(ground.water, (px, py)):
                    self.top.append(f'<circle cx="{n(px)}" cy="{n(py)}" r="0.8" fill="#8a6236" stroke="{INK}" stroke-width="0.4"/>')
        return True

    def deck(self, x, y, a, w, d) -> str:
        planks = "".join(f"M{n(px)} {n(-d / 2)}V{n(d / 2)}" for px in np.arange(-w / 2 + 1.6, w / 2, 1.6))
        posts = "".join(f'<circle cx="{n(px)}" cy="{n(py)}" r="0.8" fill="#4a3522"/>' for px in (-w / 2, w / 2) for py in (-d / 2, d / 2))
        return (f'<g transform="translate({n(x)} {n(y)}) rotate({n(math.degrees(a))})"><rect x="{n(-w / 2 + 2)}" y="{n(-d / 2 + 2.4)}" width="{n(w)}" height="{n(d)}" fill="#000" opacity="0.2"/>'
                f'<rect x="{n(-w / 2)}" y="{n(-d / 2)}" width="{n(w)}" height="{n(d)}" fill="#a98557" stroke="{INK}" stroke-width="0.6"/>'
                f'<path d="{planks}" stroke="{INK}" stroke-width="0.25" opacity="0.5"/>{posts}</g>')

    def frontage(self, pts, width, scale, within, chance=1.0, spacing=2.0):
        g = self.g
        line = resample(pts, spacing)
        for i in range(1, len(line) - 1):
            tangent = line[i + 1] - line[i - 1]
            length = float(np.hypot(*tangent))
            if length == 0:
                continue
            tx, ty = tangent / length
            a = math.atan2(ty, tx)
            for side in (-1, 1):
                if g.random() > chance:
                    continue
                depth = {"round": 6.5, "longhouse": 8.0, "courtyard": 9.0, "dome": 6.0}.get(self.trad["plan"], 5.8)
                off = width / 2 + depth * scale + g.uniform(0.2, 1.4)
                x, y = line[i][0] - ty * off * side, line[i][1] + tx * off * side
                self.build_one(x, y, a if side > 0 else a + math.pi, scale, within)

    def great(self):
        """The few buildings that are not houses: a stronghold, a house of worship or meeting, the market."""
        g, m, r = self.g, self.mat, self.r
        accent = self.spec.get("accent", "#4a6a9a")
        stone = "#b9b2a4" if m["kind"] != "adobe" else "#dcc298"

        def spot(w, d, near, far):
            for _ in range(400):
                a, dist = g.uniform(0, 2 * math.pi), g.uniform(near, far)
                p = self.centre + np.array([math.cos(a), math.sin(a)]) * dist
                if self.ground.take(p[0], p[1], 0.0, w, d, 4.0, self.within):
                    self.ground.reserve(p[0], p[1], w + 12, d + 12)
                    return p
            return None

        def on_the_crag(w, d):
            if self.acropolis is None:
                return None
            for k in range(60):
                p = self.acropolis + g.normal(0, 2 + k * 0.8, 2)
                if self.ground.take(p[0], p[1], 0.0, w, d, 2.0 + max(12 - k, 0), self.within):
                    self.ground.reserve(p[0], p[1], w + 12, d + 12)
                    return p
            return None

        if self.spec.get("capital"):
            s = max(min(r * 0.36, 110), 34)
            p = on_the_crag(s * 1.15, s)
            if p is None:
                p = spot(s * 1.15, s, r * 0.55, r * 0.9)
            if p is None:
                s *= 0.7
                p = spot(s * 1.15, s, r * 0.3, r * 0.95)
            if p is not None:
                x, y = p
                hw, hd = s * 0.55, s * 0.47
                yard = [(x - hw, y - hd), (x + hw, y - hd * 0.9), (x + hw * 0.92, y + hd), (x - hw * 0.95, y + hd * 0.92)]
                self.top.append(f'<path d="{path(yard)}" fill="{shade(m["street"], 0.96)}" stroke="{INK}" stroke-width="{n(s * .09)}"/>'
                                f'<path d="{path(yard)}" fill="none" stroke="{stone}" stroke-width="{n(s * .062)}"/>')
                for bx, by, bw, bd in ((-0.18, -0.12, 0.5, 0.36), (0.18, 0.1, 0.3, 0.46), (-0.2, 0.2, 0.34, 0.2)):
                    if self.cavern:
                        self.top.append(self.house(x + bx * s, y + by * s, 0.0, bw * s, bd * s, roof="slate", colour="#8f8798"))
                        continue
                    self.top.append(self.house(x + bx * s, y + by * s, 0.0, bw * s, bd * s,
                                               roof="flat" if m["roof"] == "flat" else "slate" if m["roof"] != "thatch" else "thatch",
                                               colour=stone if m["roof"] == "flat" else None if m["roof"] == "thatch" else "#77808c"))
                for q in yard:
                    self.top.append(self.tower(q, s * 0.085, stone, square=False))
                self.labels.append((x, y + hd + 14, "Deep hold" if self.cavern else "Citadel", 1.0))
        # the house of worship or meeting
        s = max(min(r * 0.15, 46), 24)
        p = self.spots.get("worship")
        if p is None:
            p = spot(s, s, self.plaza + s * 1.2, max(r * 0.55, self.plaza + s * 3))
        if p is not None:
            x, y = p
            if self.trad["plan"] == "dome":
                self.top.append(self.dome(x, y, s * 0.55, 0.45))
                self.labels.append((x, y + s * 0.75 + 8, "Meeting house", 0.85))
            elif self.cavern:
                self.top.append(self.pillared_hall(x, y, s * 1.5, s, accent))
            elif m["roof"] == "flat":
                self.top.append(self.house(x, y, 0.0, s, s * 0.9))
                self.top.append(f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(s * .3)}" fill="{accent}" stroke="{INK}" stroke-width="1.2"/>'
                                f'<circle cx="{n(x - s * .08)}" cy="{n(y - s * .08)}" r="{n(s * .11)}" fill="{shade(accent, 1.45)}"/>')
            elif self.trad["plan"] == "round":
                self.top.append(self.round_house(x, y, s * 0.55))
                self.top.append(f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(s * .13)}" fill="{accent}" stroke="{INK}" stroke-width="0.8"/>')
            elif self.trad["plan"] == "longhouse":
                self.top.append(self.long_house(x, y, 0.2, s * 1.9, s * 0.7))
            else:
                self.top.append(self.house(x, y, 0.0, s * 1.15, s * 0.45, colour="#6d7f8c"))
                self.top.append(self.house(x - s * 0.12, y, 0.0, s * 0.42, s * 0.95, colour="#6d7f8c"))
                self.top.append(self.tower((x + s * 0.58, y), s * 0.17, stone, square=True))
            if self.trad["plan"] != "dome":
                self.labels.append((x, y + s * 0.75 + 8, "Great hall" if self.cavern or self.trad["plan"] == "longhouse" else "Temple", 0.85))
        if self.spec.get("relief") == "dunes":                      # an inn for the caravans: a wide court
            s = max(min(r * 0.3, 60), 34)
            p = self.spots.get("inn")
            if p is None:
                p = spot(s, s, r * 0.5, r * 0.9)
            if p is not None:
                x, y = p
                self.top.append(f'<rect x="{n(x - s / 2)}" y="{n(y - s / 2)}" width="{n(s)}" height="{n(s)}" fill="{shade(m["street"], 0.94)}" stroke="{INK}" stroke-width="1"/>')
                for bx, by, bw, bd in ((0, -0.38, 1, 0.24), (0, 0.38, 1, 0.24), (-0.38, 0, 0.24, 0.52), (0.38, 0, 0.24, 0.52)):
                    self.top.append(self.house(x + bx * s, y + by * s, 0.0, bw * s, bd * s, roof="flat", colour=m["roofs"][0]))
                self.labels.append((x, y + s * 0.5 + 11, "Caravanserai", 0.85))

    def greens(self):
        """Open ground the town keeps: a green with its pond, a garden court, a bed of great fungus."""
        g, m = self.stream("greens"), self.mat
        due = sum(self.peak >= at for at in GREEN_AT)
        for made, (p, w, d, turn, size) in enumerate(self.green_spots[:due]):
            k = np.linspace(0, 2 * math.pi, 25)[:-1]
            edge = np.c_[np.cos(k) * w / 2, np.sin(k) * d / 2] * (1 + smooth(g, k.size, 0.12, 4))[:, None]
            c, s = math.cos(turn), math.sin(turn)
            edge = p + edge @ np.array([[c, s], [-s, c]])
            dry = m["kind"] in ("adobe", "cavern")
            grass = {"adobe": "#a8ad5a", "cavern": "#4b4458", "turf": "#98a57a"}.get(m["kind"], "#8fb56a")
            self.top.append(f'<path d="{path(edge)}" fill="{grass}" stroke="{shade(grass, 0.55)}" stroke-width="2.2" stroke-linejoin="round"/>')
            self.top.append(f'<path d="{path(wander(g, edge[0], edge[12], size * 0.08), False)}{path(wander(g, edge[6], edge[18], size * 0.08), False)}" fill="none" stroke="{m["street"]}" stroke-width="2.6"/>')
            pond = p + (edge[3] - p) * 0.5
            if made == 0 or g.random() < 0.5:
                if m["kind"] == "adobe":
                    self.top.append(f'<rect x="{n(pond[0] - 5)}" y="{n(pond[1] - 3.5)}" width="10" height="7" fill="{m["water"]}" stroke="{m["wall"]}" stroke-width="2"/>')
                else:
                    ring = pond + np.c_[np.cos(k) * size * 0.16, np.sin(k) * size * 0.11] * (1 + smooth(g, k.size, 0.25, 4))[:, None]
                    self.top.append(f'<path d="{path(ring)}" fill="{m["water"]}" stroke="{shade(grass, 0.55)}" stroke-width="1.4"/>')
            for i in range(0, 24, 2 if not dry else 3):
                q = p + (edge[i] - p) * g.uniform(0.74, 0.88)
                self.top.append(self.tree(q, g.uniform(2.6, 4.4)))
            for _ in range(int(size * 0.5)):                             # flowers
                q = p + (edge[int(g.integers(24))] - p) * g.uniform(0.15, 0.7)
                self.top.append(f'<circle cx="{n(q[0])}" cy="{n(q[1])}" r="0.7" fill="{g.choice(["#f3e08a", "#e58aa0", "#f6f1e0", "#b59be0"])}"/>')
            name = self.word_at(5 + made)
            if name:
                self.labels.append((p[0], p[1] + 3, f"{name} {'Gardens' if dry else 'Green'}", 0.8))

    # ── the clutter of living ──
    def yards(self):
        """Gardens, pens and stacks between and behind the houses: most in villages."""
        g, m = self.g, self.mat
        if not self.homes:
            return
        wanted = int(self.pop / 6 if self.pop < 1500 else min(self.pop / 30, 170))
        kinds = {"snow": ["sled", "fire", "windbreak", "dogs"], "adobe": ["pots", "shade", "goats", "garden"],
                 "cavern": ["crates", "beds", "ore"], "turf": ["sheep", "woodpile", "hay", "garden", "upturned"],
                 "thatch": ["garden", "pigs", "pots", "orchard"]}.get(m["kind"], ["garden", "orchard", "woodpile", "pen", "hay"])
        made = 0
        for _ in range(wanted * 8):
            if made >= wanted:
                break
            hx, hy, a = self.homes[int(g.integers(len(self.homes)))]
            b, far = g.uniform(0, 2 * math.pi), g.uniform(8, 24)
            x, y = hx + math.cos(b) * far, hy + math.sin(b) * far
            w, d = g.uniform(6, 13), g.uniform(5, 9)
            if not self.ground.take(x, y, a, w, d, 0.4, self.within):
                continue
            made += 1
            self.top.append(f'<g transform="translate({n(x)} {n(y)}) rotate({n(math.degrees(a))})">{self.yard(str(g.choice(kinds)), w, d)}</g>')

    def yard(self, kind: str, w: float, d: float) -> str:
        g = self.g
        hw, hd = w / 2, d / 2
        dot = lambda x, y, r, fill: f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" fill="{fill}" stroke="{INK}" stroke-width="0.4"/>'
        rect = lambda x, y, wd, ht, fill, extra="": f'<rect x="{n(x)}" y="{n(y)}" width="{n(wd)}" height="{n(ht)}" fill="{fill}"{extra}/>'
        spot = lambda: (g.uniform(-hw + 1, hw - 1), g.uniform(-hd + 1, hd - 1))
        fence = rect(-hw, -hd, w, d, "none", ' stroke="#6b4a33" stroke-width="0.9" stroke-dasharray="2.4 0.7"')
        if kind in ("garden", "beds"):
            soil, leaf = ("#4b3f55", ["#4fc3b0", "#8f7fd6"]) if kind == "beds" else ("#8a6a45", ["#5f8a3a", "#8aa84a", "#b0a24a"])
            rows = "".join(f'<path d="M{n(-hw + 1)} {n(py)}H{n(hw - 1)}" stroke="{g.choice(leaf)}" stroke-width="1.3" stroke-dasharray="1.2 0.8"/>' for py in np.arange(-hd + 1.5, hd - 0.5, 2.2))
            return rect(-hw, -hd, w, d, soil, ' opacity="0.9"') + rows + fence
        if kind in ("pen", "sheep", "goats", "pigs", "dogs"):
            colour = {"sheep": "#efeae0", "goats": "#c9b596", "pigs": "#d99f96", "dogs": "#7a6a5c"}.get(kind, "#b08a62")
            ground = "" if kind == "dogs" else rect(-hw, -hd, w, d, "#9c8a63", ' opacity="0.55"') + fence
            beasts = "".join(f'<ellipse cx="{n(x)}" cy="{n(y)}" rx="1.4" ry="0.9" fill="{colour}" stroke="{INK}" stroke-width="0.4" transform="rotate({n(g.uniform(0, 180))} {n(x)} {n(y)})"/>' for x, y in (spot() for _ in range(int(g.integers(3, 7)))))
            return ground + beasts
        if kind == "orchard":
            return "".join(dot(x, y, 2.1, "#4f7a34") + f'<circle cx="{n(x - .5)}" cy="{n(y - .5)}" r="0.9" fill="#6f9a44"/>'
                           for x in np.arange(-hw + 2, hw - 1, 4.6) for y in np.arange(-hd + 2, hd - 1, 4.6))
        if kind == "woodpile":
            return "".join(rect(-hw + 1, py, w * 0.55, 1.1, "#9a7048", f' stroke="{INK}" stroke-width="0.35"') for py in np.arange(-hd + 1, 1, 1.4)) + dot(hw - 2, hd - 2, 1.4, "#c9a06a")
        if kind == "hay":
            return "".join(dot(x, y, 2.4, "#d8b95a") + f'<circle cx="{n(x)}" cy="{n(y)}" r="1.1" fill="none" stroke="#9a7c30" stroke-width="0.5"/>' for x, y in (spot() for _ in range(int(g.integers(1, 4)))))
        if kind == "upturned":
            return f'<path d="M{n(-hw * .8)} 0Q0 {n(-hd * .9)} {n(hw * .8)} 0Q0 {n(hd * .9)} {n(-hw * .8)} 0Z" fill="#6b4a33" stroke="{INK}" stroke-width="0.7"/><path d="M{n(-hw * .8)} 0H{n(hw * .8)}" stroke="{INK}" stroke-width="0.6"/>'
        if kind == "pots":
            return "".join(dot(x, y, g.uniform(0.7, 1.5), str(g.choice(["#a4603a", "#c07a46", "#8a5638"]))) for x, y in (spot() for _ in range(int(g.integers(4, 9)))))
        if kind == "shade":
            cloth = str(g.choice(["#a04a36", "#c8b58a", "#3f6f6a", self.spec.get("accent", "#8f3b2f")]))
            return (rect(-hw + 1.4, -hd + 1.8, w * .8, d * .7, "#000", ' opacity="0.2"') + rect(-hw, -hd, w * .8, d * .7, cloth, f' stroke="{INK}" stroke-width="0.5"')
                    + "".join(dot(x, y, 0.7, "#5b4330") for x in (-hw, -hw + w * .8) for y in (-hd, -hd + d * .7)))
        if kind in ("crates", "ore"):
            fills = ["#8a6236", "#7a5230"] if kind == "crates" else ["#8d8a85", "#c58b2c", "#6f7b86"]
            return "".join(rect(x - 1, y - 1, 2.2, 2.2, str(g.choice(fills)), f' stroke="{INK}" stroke-width="0.45" transform="rotate({n(g.uniform(0, 90))} {n(x)} {n(y)})"') for x, y in (spot() for _ in range(int(g.integers(3, 8)))))
        if kind == "sled":
            return (f'<path d="M{n(-hw * .6)} -1.6Q{n(hw * .5)} -1.6 {n(hw * .7)} -2.6M{n(-hw * .6)} 1.6Q{n(hw * .5)} 1.6 {n(hw * .7)} 2.6" stroke="#5b4330" stroke-width="0.9" fill="none"/>'
                    + "".join(rect(px, -1.9, 0.9, 3.8, "#8a6236") for px in np.arange(-hw * .5, hw * .3, 2)))
        if kind == "fire":
            return ("".join(dot(math.cos(t) * 2.4, math.sin(t) * 2.4, 0.8, "#6f6a66") for t in np.linspace(0, 2 * math.pi, 9)[:-1])
                    + '<circle r="1.6" fill="#e8892f"/><circle r="0.8" fill="#ffd66b"/>')
        # a windbreak of cut blocks
        return (f'<path d="M{n(-hw)} {n(hd * .5)}Q0 {n(-hd * 1.1)} {n(hw)} {n(hd * .5)}" fill="none" stroke="#7d97ad" stroke-width="3.2"/>'
                f'<path d="M{n(-hw)} {n(hd * .5)}Q0 {n(-hd * 1.1)} {n(hw)} {n(hd * .5)}" fill="none" stroke="#f4f8fb" stroke-width="2" stroke-dasharray="2.6 0.5"/>')

    def pillared_hall(self, x, y, w, d, accent) -> str:
        """A great hall of the deeps: steps, two rows of pillars, a roof of stone ribs and braziers at the door."""
        hw, hd = w / 2, d / 2
        out = [f'<rect x="{n(x - hw - k)}" y="{n(y - hd - k)}" width="{n(w + 2 * k)}" height="{n(d + 2 * k)}" fill="{c}" stroke="{INK}" stroke-width="0.8"/>'
               for k, c in ((5, "#7d7067"), (2.5, "#948779"))]
        out.append(self.house(x, y, 0.0, w * 0.86, d * 0.7, roof="slate", colour="#9a8c82"))
        for px in np.linspace(x - hw * 0.9, x + hw * 0.9, 8):
            for py in (y - hd * 0.86, y + hd * 0.86):
                out.append(f'<circle cx="{n(px)}" cy="{n(py)}" r="{n(d * 0.06)}" fill="#c9bcac" stroke="{INK}" stroke-width="0.6"/>')
        out.append(f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(d * 0.17)}" fill="{accent}" stroke="{INK}" stroke-width="1"/>'
                   f'<circle cx="{n(x - d * .04)}" cy="{n(y - d * .04)}" r="{n(d * .06)}" fill="{shade(accent, 1.45)}"/>')
        for px in (x - w * 0.16, x + w * 0.16):
            out.append(f'<circle cx="{n(px)}" cy="{n(y + hd + 9)}" r="9" fill="url(#glow)"/><circle cx="{n(px)}" cy="{n(y + hd + 9)}" r="2.2" fill="#e8892f" stroke="{INK}" stroke-width="0.8"/>')
        return "".join(out)

    def market(self):
        """Stalls and a well on the common ground in the middle."""
        g, m = self.g, self.mat
        accent = self.spec.get("accent", "#4a6a9a")
        stone = "#b9b2a4" if m["kind"] != "adobe" else "#dcc298"
        x, y = self.centre
        cloths = ["#b5483a", "#3f7f77", "#c79a3b", accent, "#7a4e86", "#e8dcc0"]
        for _ in range(int(min(self.plaza ** 2 / 55, 40))):
            a, dist = g.uniform(0, 2 * math.pi), g.uniform(self.plaza * 0.25, self.plaza * 0.85)
            px, py = x + math.cos(a) * dist, y + math.sin(a) * dist
            fill = cloths[int(g.integers(len(cloths)))]
            w, d = g.uniform(3, 4.6), g.uniform(2.4, 3.4)
            self.top.append(f'<g transform="translate({n(px)} {n(py)}) rotate({n(g.uniform(0, 180))})"><rect x="{n(-w / 2 + .8)}" y="{n(-d / 2 + 1)}" width="{n(w)}" height="{n(d)}" fill="#000" opacity="0.25"/>'
                            f'<rect x="{n(-w / 2)}" y="{n(-d / 2)}" width="{n(w)}" height="{n(d)}" fill="{fill}" stroke="{INK}" stroke-width="0.5"/>'
                            f'<path d="M{n(-w / 6)} {n(-d / 2)}V{n(d / 2)}M{n(w / 6)} {n(-d / 2)}V{n(d / 2)}" stroke="#fff" stroke-width="0.5" opacity="0.5"/></g>')
        self.top.append(f'<circle cx="{n(x)}" cy="{n(y)}" r="3.4" fill="{stone}" stroke="{INK}" stroke-width="0.9"/><circle cx="{n(x)}" cy="{n(y)}" r="1.9" fill="{m["deep"]}"/>')
        self.labels.append((x, y - self.plaza - 5, "Gathering ground" if self.trad["plan"] == "dome" else "Market", 1.0))

    def harbour(self):
        if self.sea_dir is None:
            return
        g, d = self.g, self.sea_dir
        side = np.array([-d[1], d[0]])
        if self.mat["kind"] == "snow":
            made = 0
            for _ in range(300):
                if made >= max(self.pop // 45, 4):
                    break
                p = self.shore[int(g.integers(len(self.shore)))] - d * g.uniform(5, 14)
                if np.hypot(*(p - self.centre)) > self.r or not self.ground.take(p[0], p[1], 0.0, 9, 9, 0.5):
                    continue
                made += 1
                self.top.append(self.boat(p, math.atan2(d[1], d[0]) + g.uniform(-0.3, 0.3), g.uniform(8, 11)))
            return
        if self.pop > 900:
            run: list = []
            runs = []
            for p in resample(self.shore, 4):
                if self.outer(p) < -self.r * 0.04 and not self.ground.at(self.ground.rock, p):
                    run.append(p - d * 1.5)
                elif run:
                    runs.append(run)
                    run = []
            for line in runs + ([run] if run else []):
                if len(line) > 4:
                    q = path(line, False)
                    self.top.append(f'<path d="{q}" fill="none" stroke="{INK}" stroke-width="7.4" stroke-linejoin="round"/>'
                                    f'<path d="{q}" fill="none" stroke="{self.mat["wall"]}" stroke-width="5.6" stroke-linejoin="round"/>'
                                    f'<path d="{q}" fill="none" stroke="{INK}" stroke-width="5.6" stroke-dasharray="0.5 5" opacity="0.4"/>')
        count = int(min(max(self.pop / 450, 2), 11))
        placed = []
        for k in range(60):
            if len(placed) >= count:
                break
            u = (k % 2 * 2 - 1) * (k // 2) * self.r * 0.07
            base = None
            for dist in np.arange(0, self.w, 2.0):
                p = self.centre + side * u + d * dist
                if self.ground.at(self.ground.rock, p):
                    break
                if self.ground.at(self.ground.water, p):
                    base = p if self.ground.at(self.ground.sea, p) else None
                    break
            if base is None or self.outer(base) > self.r * 0.15:
                continue
            if any(np.hypot(*(base - q)) < 16 for q in placed):
                continue
            long = g.uniform(18, 18 + self.r * 0.1)
            end = base + d * long
            if self.ground.at(self.ground.full, base + d * 4):
                continue
            placed.append(base)
            deck = f'M{n(base[0] - d[0] * 3)} {n(base[1] - d[1] * 3)}L{n(end[0])} {n(end[1])}'
            self.top.append(f'<path d="{deck}" stroke="{INK}" stroke-width="5.6" fill="none"/><path d="{deck}" stroke="#a98557" stroke-width="4.2" fill="none"/>'
                            f'<path d="{deck}" stroke="{INK}" stroke-width="4.2" stroke-dasharray="0.4 2" opacity="0.5" fill="none"/>')
            for _ in range(int(g.integers(1, 3))):
                q = base + d * g.uniform(8, long) + side * g.choice([-1, 1]) * 5.5
                if self.ground.at(self.ground.water, q):
                    self.top.append(self.boat(q, math.atan2(d[1], d[0]), g.uniform(9, 17)))
        for _ in range(int(min(self.pop / 900, 5)) + 1):           # a few out on the water
            for _ in range(60):
                q = self.centre + d * g.uniform(self.r * 0.6, self.r * 1.1) + side * g.uniform(-self.r, self.r)
                if self.ground.at(self.ground.water, q):
                    self.top.append(self.boat(q, g.uniform(0, 6.28), g.uniform(10, 20)))
                    break
        if placed:
            q = placed[0] + d * 46
            self.labels.append((q[0], q[1], "Harbour", 1.1))

    def boat(self, p, a, long) -> str:
        wide = long * 0.3
        hull = f"M{n(-long / 2)} {n(-wide / 2)}Q{n(long * .25)} {n(-wide * .7)} {n(long / 2)} 0Q{n(long * .25)} {n(wide * .7)} {n(-long / 2)} {n(wide / 2)}Z"
        sail = (f'<path d="M{n(long * .05)} {n(-wide * .85)}Q{n(long * .22)} 0 {n(long * .05)} {n(wide * .85)}" stroke="#efe6d2" stroke-width="{n(wide * .32)}" fill="none"/>'
                if long > 13 else "")
        return (f'<g transform="translate({n(p[0])} {n(p[1])}) rotate({n(math.degrees(a))})"><path d="{hull}" fill="{self.mat["boat"]}" stroke="{INK}" stroke-width="0.8"/>'
                f'<path d="M{n(-long * .35)} 0H{n(long * .3)}" stroke="{INK}" stroke-width="0.6"/>{sail}<circle r="0.9" fill="{INK}"/></g>')

    # ── outside the town ──
    # ── the farmed country ──
    def farms(self):
        """Holdings laid side by side along the roads out of town (or around the oasis): each a farmyard with its
        house and barn on the road side and its fields behind, nearest the town taken first."""
        g, m = self.g, self.mat
        self.cleared: list = []                                       # (middle, how far round it is kept open)
        if m["kind"] == "snow":
            return
        wanted = min(max(int(self.pop / 120), 5), 44)
        spots = self.holding_spots()
        made = 0
        for _, p, a, track in sorted(spots, key=lambda v: v[0]):
            if made >= wanted:
                break
            small = 0.7 if self.cavern or m["kind"] == "stone" else 1.0
            w, d = g.uniform(56, 80) * small, g.uniform(54, 74) * small
            for kw, kd in ((1.0, 1.0), (0.75, 0.9), (0.62, 0.72)):
                if self.ground.take(p[0], p[1], a, w * kw, d * kd, 1.5):
                    self.holding(p, a, w * kw, d * kd)
                    around = self.ground.cells(p[0], p[1], a, w * kw + 9, d * kd + 9)
                    if around is not None:
                        self.ground.full[around] = True
                    self.cleared.append((p, math.hypot(w * kw, d * kd) / 2 + 24))
                    if track is not None:
                        self.under_fields.append(track)
                    made += 1
                    break
        self.mills()

    def holding_spots(self) -> list:
        """Where a holding might lie: (how far out, middle, turn with its front to the road, the way to it)."""
        m, out = self.mat, []
        deep = 62 * (0.75 if self.cavern or m["kind"] == "stone" else 1.0)
        near = self.r * (0.04 if self.cavern else 0.1)
        if self.spec.get("oasis"):                                   # watered ground rings the pool
            for ring in np.arange(self.r * 0.7, self.r * 2.2, deep + 8):
                for t in np.arange(0, 2 * math.pi, 76 / ring):
                    way = np.array([math.cos(t), math.sin(t)])
                    p = self.pool + way * ring
                    if self.outer(p) > near + deep * 0.35:
                        start = next((q for q in resample(np.array([self.pool, p]), 6) if self.outer(q) > 4), p)
                        lead = (f'<path d="M{n(start[0])} {n(start[1])}L{n(p[0])} {n(p[1])}" fill="none" '
                                f'stroke="{m["water"]}" stroke-width="1.8" opacity="0.8"/>')
                        out.append((float(ring), p, t - math.pi / 2, lead))
            return out
        for pts, width, main in self.roads:
            if not main or len(pts) < 3:
                continue
            line = resample(pts, 6)
            walked = 0.0
            for i in range(1, len(line) - 1):
                walked += 6
                if walked < 66:
                    continue
                if self.outer(line[i]) < near:
                    continue
                walked = 0.0
                tangent = line[min(i + 3, len(line) - 1)] - line[max(i - 3, 0)]
                tangent = tangent / max(float(np.hypot(*tangent)), 1e-6)
                for side in (1, -1):
                    a = math.atan2(tangent[1], tangent[0]) + (0 if side > 0 else math.pi)
                    away = np.array([-math.sin(a), math.cos(a)])
                    for row in range(3):
                        p = line[i] + away * (width / 2 + 7 + deep / 2 + row * (deep + 8))
                        far = self.outer(p)
                        if not near < far < self.r * 1.3:
                            continue
                        turn = a
                        gx, gy = self.slope(p)
                        if math.hypot(gx, gy) > 0.1:                  # on a slope the furrows follow the contour
                            level = math.atan2(gx, -gy)
                            off = math.remainder(level - a, math.pi)
                            if abs(off) < 0.6:
                                turn = a + off
                        track = None
                        if row:                                       # a farm track back to the road
                            side_on = np.array([math.cos(a), math.sin(a)]) * 41
                            end = p + side_on - away * deep * 0.4
                            d = path(np.array([line[i] + side_on, end, p]), False)
                            track = (f'<path d="{d}" fill="none" stroke="{shade(m["street"], 0.62)}" stroke-width="3.6" stroke-linejoin="round"/>'
                                     f'<path d="{d}" fill="none" stroke="{m["street"]}" stroke-width="2.2" stroke-linejoin="round"/>')
                        out.append((far + row * self.r * 0.12, p, turn, track))
        return out

    def holding(self, p, a, w, d):
        g, m = self.g, self.mat
        c, s = math.cos(a), math.sin(a)
        world = lambda x, y: (p[0] + x * c - y * s, p[1] + x * s + y * c)
        hw, hd = w / 2, d / 2
        yw, yd = min(w * 0.55, 34), min(d * 0.42, 25)
        flip = 1 if g.random() < 0.5 else -1                          # which end of the front the yard takes
        x0 = -hw if flip > 0 else hw - yw
        kind = m["kind"]
        crops = {"turf": ["pasture", "meadow", "grain", "pasture"], "stone": ["pasture", "grain", "meadow", "veg"],
                 "thatch": ["paddy", "paddy", "paddy", "veg", "orchard"], "adobe": ["veg", "grain", "grove", "veg", "pasture"],
                 "cavern": ["beds", "beds", "beds", "pasture"],
                 "tile": ["grain", "vines", "orchard", "veg", "plough", "pasture"],
                 "timber": ["grain", "plough", "veg", "pasture", "orchard", "meadow"]}[kind]
        art = []

        # the fields: strips running back from the farm, sharing their boundaries
        cols = 2 if w < 62 else 3
        cuts = np.r_[-hw, np.sort(-hw + w * (np.arange(1, cols) / cols + g.uniform(-0.06, 0.06, cols - 1))), hw]
        for x1, x2 in zip(cuts, cuts[1:]):
            art.append(self.parcel(str(g.choice(crops)), x1, -hd + yd, x2 - x1, d - yd))
        beside = -hw + yw if flip > 0 else -hw
        if w - yw > 10:
            art.append(self.parcel("beds" if self.cavern else str(g.choice(["veg", "veg", "orchard", "pasture"])),
                                   beside, -hd, w - yw, yd))

        # the farmyard
        trodden = shade(m["street"], 0.95)
        art.append(f'<rect x="{n(x0)}" y="{n(-hd)}" width="{n(yw)}" height="{n(yd)}" fill="{trodden}" stroke="{shade(m["street"], 0.55)}" stroke-width="1.2"/>')
        for kind_, lx, ly in ((str(g.choice(["hay", "woodpile"] if not self.cavern else ["crates", "ore"])), yw * 0.34, yd - 6),
                              (str(g.choice(["pen", "sheep", "pots"] if not self.cavern else ["pen", "crates"])), yw * 0.62, yd - 6)):
            art.append(f'<g transform="translate({n(x0 + lx)} {n(-hd + ly)})">{self.yard(kind_, 9, 7)}</g>')
        self.under_fields.append(f'<g transform="translate({n(p[0])} {n(p[1])}) rotate({n(math.degrees(a))})">{"".join(art)}</g>')

        end = x0 + yw - 6 if flip > 0 else x0 + 6                     # the barn across the inner end
        door = x0 + yw * 0.36 if flip > 0 else x0 + yw * 0.64
        hx, hy = world(door, -hd + 6.5)
        bx, by = world(end, -hd + yd * 0.52)
        barn = shade(m["roofs"][0], 0.78)
        if self.mat.get("stilts"):
            self.top.append(self.deck(hx, hy, a, 15, 11))
        if kind == "turf":
            self.top.append(self.long_house(hx, hy, a, min(yw * 0.62, 20), 8.5))
        else:
            self.top.append(self.house(hx, hy, a, 12.5, 8.5))
        self.top.append(self.house(bx, by, a + math.pi / 2, min(yd - 5, 17), 9, colour=barn))
        if yd > 20:
            sx, sy = world(door, -hd + yd - 14)
            self.top.append(self.house(sx, sy, a, 6.5, 5, colour=barn))

    def parcel(self, crop: str, x, y, w, d) -> str:
        """One field, in its holding's own frame: furrows run away from the road."""
        g, m = self.g, self.mat
        box = lambda fill, extra="": f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(d)}" fill="{fill}"{extra}/>'
        rows = lambda gap: "".join(f"M{n(px)} {n(y + 1.5)}V{n(y + d - 1.5)}" for px in np.arange(x + gap * 0.8, x + w - 1, gap))
        line = lambda d_, colour, wide, extra="": f'<path d="{d_}" stroke="{colour}" stroke-width="{wide}" fill="none"{extra}/>'
        spots = lambda gap: [(px, py) for px in np.arange(x + gap * 0.7, x + w - gap * 0.4, gap)
                             for py in np.arange(y + gap * 0.7, y + d - gap * 0.4, gap)]
        ground = m["ground"]
        if crop == "grain":
            colour = shade("#d2b45c" if m["kind"] != "turf" else "#bcae72", g.uniform(0.9, 1.1))
            art = box(colour) + line(rows(2.4), shade(colour, 0.8), 0.9)
        elif crop == "plough":
            colour = shade("#9a774e", g.uniform(0.9, 1.1))
            art = box(colour) + line(rows(2.6), shade(colour, 0.72), 1.2)
        elif crop == "veg":
            art = box("#92794f") + "".join(line(f"M{n(px)} {n(y + 2)}V{n(y + d - 2)}", str(g.choice(["#4f7f35", "#79a044", "#a3a84a"])), 1.7, ' stroke-dasharray="1.4 0.9"')
                                          for px in np.arange(x + 2.4, x + w - 1.4, 3.2))
        elif crop == "vines":
            art = box(shade(m["field"], 1.1)) + line(rows(3.4), "#5c6e2e", 1.8, ' stroke-linecap="round" stroke-dasharray="0.3 2.6"')
        elif crop == "orchard":
            art = box(shade(ground, 0.96)) + "".join(
                f'<circle cx="{n(px)}" cy="{n(py)}" r="2.3" fill="#4d7833" stroke="{INK}" stroke-width="0.4"/><circle cx="{n(px - .6)}" cy="{n(py - .6)}" r="1" fill="#6f9a44"/>'
                for px, py in spots(7.0))
        elif crop == "grove":
            art = box("#a9a763", ' opacity="0.85"') + "".join(self.tree((px, py), 3.6) for px, py in spots(10.0))
        elif crop == "paddy":
            art = box(m["water"]) + line(rows(2.8), "#a8cf72", 1.2, ' stroke-dasharray="0.8 1.3"')
        elif crop == "beds":
            glow = str(g.choice(["#4fc3b0", "#8f7fd6", "#c78bd0"]))
            art = box("#453a4e") + line(rows(3.2), glow, 1.9, ' stroke-linecap="round" stroke-dasharray="0.4 2.4"')
        else:                                                         # pasture and hay meadow
            colour = shade(ground, 1.12 if crop == "pasture" else 1.22)
            art = box(colour)
            if crop == "pasture":
                beast = str(g.choice(["#efeae0", "#efeae0", "#8a6a4c", "#c9b596"]))
                herd = np.array([g.uniform(x + 3, x + w - 3), g.uniform(y + 3, y + d - 3)])
                for _ in range(int(g.integers(4, 10))):
                    bx = min(max(herd[0] + g.normal(0, 5), x + 2), x + w - 2)
                    by = min(max(herd[1] + g.normal(0, 5), y + 2), y + d - 2)
                    art += f'<ellipse cx="{n(bx)}" cy="{n(by)}" rx="1.5" ry="1" fill="{beast}" stroke="{INK}" stroke-width="0.4" transform="rotate({n(g.uniform(0, 180))} {n(bx)} {n(by)})"/>'
            else:
                for px, py in spots(13.0):
                    art += f'<circle cx="{n(px)}" cy="{n(py)}" r="1.9" fill="#d8b95a" stroke="#8a6f2c" stroke-width="0.5"/>'
        edge = {"turf": ("#7d7a70", 1.8, "2.2 0.6"), "stone": ("#8b877e", 1.9, "2.2 0.6"), "adobe": ("#a9825a", 1.6, ""),
                "thatch": ("#9c8456", 1.7, ""), "cavern": ("#6d625b", 1.8, "2.2 0.6")}.get(m["kind"])
        if edge:
            dash = f' stroke-dasharray="{edge[2]}"' if edge[2] else ""
            art += box("none", f' stroke="{edge[0]}" stroke-width="{edge[1]}"{dash}')
        else:                                                         # a hedge
            art += box("none", ' stroke="#47652f" stroke-width="2.4" stroke-linecap="round" stroke-dasharray="0.1 2.1"')
        return art

    def mills(self):
        """A windmill on the highest open ground near the town, and a watermill where the river runs clear of it."""
        g, m = self.g, self.mat
        if m["kind"] in ("timber", "tile", "stone"):
            best = None
            for _ in range(500):
                a = g.uniform(0, 2 * math.pi)
                p = self.centre + np.array([math.cos(a), math.sin(a)]) * (self.extent(a) + g.uniform(0.1, 0.6) * self.r)
                if not self.seen(p, -30):
                    continue
                if best is not None and self.height(p) <= best[0]:
                    continue
                around = self.ground.cells(p[0], p[1], 0.0, 30, 30)
                if around is None or any(layer[around].any() for layer in (self.ground.full, self.ground.water, self.ground.rock)):
                    continue
                best = self.height(p), p
            if best is not None:
                p = best[1]
                self.ground.take(p[0], p[1], 0.0, 28, 28, 0.0)
                turn = g.uniform(10, 80)
                sails = "".join(f'<g transform="rotate({n(turn + 90 * k)})"><path d="M0 0H15" stroke="{INK}" stroke-width="1.2"/><rect x="4" y="0" width="11" height="3.6" fill="#efe6cf" stroke="{INK}" stroke-width="0.6"/><path d="M7 0v3.6M10 0v3.6M13 0v3.6" stroke="{INK}" stroke-width="0.35"/></g>' for k in range(4))
                self.top.append(f'<g transform="translate({n(p[0])} {n(p[1])})"><circle cx="2.5" cy="3" r="6.5" fill="#000" opacity="0.28"/><circle r="6.5" fill="{m["wall"]}" stroke="{INK}" stroke-width="0.9"/><circle r="4" fill="{m["roofs"][0]}" stroke="{INK}" stroke-width="0.6"/>{sails}<circle r="1.2" fill="{INK}"/></g>')
                self.labels.append((p[0], p[1] + 21, "Windmill", 0.75))
        if self.river_line is None or self.cavern:                    # (no wheel turns in a chasm)
            return
        line = resample(self.river_line, 8)
        for i in sorted(range(2, len(line) - 2), key=lambda i: abs(self.outer(line[i]) - self.r * 0.25)):
            if not self.seen(line[i], -40) or self.outer(line[i]) < self.r * 0.08:
                continue
            t = line[i + 2] - line[i - 2]
            a = math.atan2(t[1], t[0])
            for side in (1, -1):
                away = np.array([-math.sin(a), math.cos(a)]) * side
                p = line[i] + away * (self.river_width / 2 + 9)
                if not self.ground.take(p[0], p[1], a, 17, 11, 0.5):
                    continue
                wheel = line[i] + away * (self.river_width / 2 - 1)
                spokes = "".join(f"M{n(px)} -2.4v4.8" for px in np.arange(-5, 6, 2))
                self.top.append(self.house(p[0], p[1], a, 16, 10.5))
                self.top.append(f'<g transform="translate({n(wheel[0])} {n(wheel[1])}) rotate({n(math.degrees(a))})"><rect x="-6" y="-2.4" width="12" height="4.8" rx="2" fill="#8a6236" stroke="{INK}" stroke-width="0.8"/><path d="{spokes}" stroke="{INK}" stroke-width="0.6"/></g>')
                self.labels.append((p[0], p[1] + 19, "Watermill", 0.75))
                return

    def tree(self, p, size) -> str:
        g, kind = self.g, self.mat["trees"]
        x, y = p
        if kind == "fungus":
            if g.random() < 0.45:                                    # a stalagmite
                return (f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(size * .9)}" fill="#6d625b" stroke="{INK}" stroke-width="0.6"/>'
                        f'<circle cx="{n(x - size * .2)}" cy="{n(y - size * .2)}" r="{n(size * .5)}" fill="#8d8077"/><circle cx="{n(x - size * .3)}" cy="{n(y - size * .3)}" r="{n(size * .18)}" fill="#b5a89c"/>')
            cap = str(g.choice(["#4fc3b0", "#8f7fd6", "#5aa9d6", "#c78bd0"]))
            return (f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(size * 1.8)}" fill="{cap}" opacity="0.13"/>'
                    f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(size * .75)}" fill="{cap}" stroke="{INK}" stroke-width="0.6"/>'
                    f'<circle cx="{n(x - size * .2)}" cy="{n(y - size * .2)}" r="{n(size * .22)}" fill="#eafff8"/>')
        if kind == "palm":
            leaves = "".join(f"M0 0Q{n(math.cos(t + .3) * size * .8)} {n(math.sin(t + .3) * size * .8)} {n(math.cos(t) * size * 1.5)} {n(math.sin(t) * size * 1.5)}Q{n(math.cos(t - .25) * size * .7)} {n(math.sin(t - .25) * size * .7)} 0 0"
                             for t in np.linspace(0, 2 * math.pi, 7)[:-1] + g.uniform(0, 1))
            return f'<g transform="translate({n(x)} {n(y)})"><path d="{leaves}" fill="#63913a" stroke="#2f4a1f" stroke-width="0.35"/><circle r="{n(size * .24)}" fill="#8a6236" stroke="#2f4a1f" stroke-width="0.35"/></g>'
        if kind == "pine":
            k = 8
            a = np.arange(2 * k) * math.pi / k + g.uniform(0, 1)
            rad = np.where(np.arange(2 * k) % 2, size * 0.55, size)
            pts = np.c_[x + np.cos(a) * rad, y + np.sin(a) * rad]
            fill = "#3d5a45" if g.random() < 0.7 else "#4b6a4e"
            snow = f'<circle cx="{n(x - size * .2)}" cy="{n(y - size * .2)}" r="{n(size * .3)}" fill="#e9eee8"/>' if self.spec["temp"] < -1 else f'<circle cx="{n(x - size * .2)}" cy="{n(y - size * .2)}" r="{n(size * .22)}" fill="#6d8a66"/>'
            return f'<path d="{path(pts)}" fill="{fill}" stroke="{INK}" stroke-width="0.6"/>{snow}'
        greens = ["#3f6b33", "#4b7a3a", "#356030", "#568440"] if kind == "round" else ["#2f6a34", "#3f7f35", "#256040", "#4f8c38"]
        fill = greens[int(g.integers(len(greens)))]
        return (f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(size)}" fill="{fill}" stroke="{shade(fill, 0.45)}" stroke-width="0.9"/>'
                f'<circle cx="{n(x - size * .28)}" cy="{n(y - size * .28)}" r="{n(size * .45)}" fill="{shade(fill, 1.18)}"/>')

    def woods(self):
        g = self.g
        wooded = self.spec.get("wooded", 0.3)
        size = 4.6 if self.mat["trees"] != "jungle" else 5.6
        free = ~(self.ground.full | self.ground.water | self.ground.rock)
        if self.cavern:
            size = 3.6
        # forest in clumps outside the town, with a few trees among the houses
        clumps = []
        for _ in range(int(wooded * 70)):
            for _ in range(30):
                c = g.uniform(self.view[:2], (self.view[0] + self.view[2], self.view[1] + self.view[3]))
                if self.outer(c) > self.r * 0.26:
                    clumps.append((c, g.uniform(self.r * 0.12, self.r * 0.34)))
                    break
        spots = []
        step = size * 1.35
        middles = np.array([c for c, _ in clumps]).reshape(-1, 2)
        spread = np.array([rr for _, rr in clumps])
        open_mid = np.array([c for c, _ in self.cleared]).reshape(-1, 2)
        open_far = np.array([rr for _, rr in self.cleared])
        for y in np.arange(self.view[1], self.view[1] + self.view[3], step):
            for x in np.arange(self.view[0], self.view[0] + self.view[2], step):
                p = np.array([x, y]) + g.uniform(-step * 0.45, step * 0.45, 2)
                if not self.ground.at(free, p):
                    continue
                if len(open_far) and (np.hypot(*(open_mid - p).T) < open_far * (0.85 + 0.3 * g.random())).any():
                    if g.random() > 0.01:                             # (a lone tree left standing)
                        continue
                deep = bool(clumps) and bool((np.hypot(*(middles - p).T) < spread * (0.75 + 0.5 * g.random(len(clumps)))).any())
                town = self.ground.at(self.within, p)
                loose = g.random() < (0.012 + wooded * 0.02 if not town else (0.004 + wooded * 0.035) * (1.3 - self.town))
                if (deep and not town) or loose:
                    spots.append((p, size * g.uniform(0.7, 1.15)))
        for p, s in sorted(spots, key=lambda v: v[0][1]):
            self.trees.append(self.tree(p, s))

    def ruins(self, rows, where):
        """Along the old streets of a dwindled town: footings and broken walls where houses stood."""
        g, m = self.stream("ruins"), self.mat
        for pts, width, _ in rows:
            line = resample(pts, 13)
            for i in range(1, len(line) - 1):
                t = line[i + 1] - line[i - 1]
                a = math.atan2(t[1], t[0])
                for side in (1, -1):
                    if g.random() < 0.45:
                        continue
                    w, d = g.uniform(7, 11), g.uniform(5, 8)
                    p = line[i] + np.array([-math.sin(a), math.cos(a)]) * side * (width / 2 + d / 2 + 2)
                    if not self.ground.at(where, p) or not self.ground.take(p[0], p[1], a, w, d, 0.5):
                        continue
                    dash = f"{n(g.uniform(4, 9))} {n(g.uniform(2, 5))}"
                    self.top.append(f'<rect transform="translate({n(p[0])} {n(p[1])}) rotate({n(math.degrees(a))})" x="{n(-w / 2)}" y="{n(-d / 2)}" '
                                    f'width="{n(w)}" height="{n(d)}" fill="{shade(m["ground"], 0.86)}" stroke="{shade(m["wall"], 0.6)}" stroke-width="1.3" stroke-dasharray="{dash}"/>')

    # ── the whole ──
    def build(self) -> str:
        g, m = self.g, self.mat
        self.under_fields: list[str] = []
        self.homes: list = []
        self.words = list(self.spec.get("words") or [])
        self.river_art: list[str] = []
        self.stores = False
        def part(name, draw):
            self.g = self.stream(name)
            draw()

        if self.cavern:
            self.sea_dir = None
            part("cave", self.cave)
        else:
            part("sea", self.sea)
            part("floes", self.floes)
            part("river", self.river)
            if self.spec.get("relief") == "dunes":
                part("oasis", self.oasis)
                part("dunes", self.dunes)
            else:
                part("rocks", self.rocks)
        part("relief", self.relief)
        self.laid = np.zeros_like(self.ground.full)          # (laid-out streets already down)
        part("great", self.streets)
        part("terraces", self.terraces)
        part("snow", self.snow)
        g = self.g = self.stream("buildings")
        self.walls()
        self.market()
        self.harbour()
        # where people live now: all of the town, or its middle if it has dwindled (the rest falls to ruin)
        extent, whole = self.ring_at, self.within
        lived_step = self.step_for(self.pop)
        shrunk = STEPS[lived_step] < self.r * 0.93
        self.trodden = None
        if shrunk:
            full = self.ring, self.open_side
            self.bounds(STEPS[lived_step])
            within, lived_at = self.within, self.ring_at
            self.trodden = self.ring                          # (the deserted streets show against the grass)
            self.ring, self.open_side = full
        else:
            within, lived_at = whole, extent
        self.within, self.ring_at = whole, extent
        rows = sorted(self.roads, key=lambda v: not v[2])
        loose = 1.0 if self.pop > 1500 else 0.7
        for pts, width, _ in rows:
            self.frontage(pts, width, 1.0, within, loose)
        persons = {"longhouse": 14, "round": 4.5, "courtyard": 6, "dome": 5}.get(self.trad["plan"], 4.2)
        wanted = self.pop / persons
        built = len(self.homes)
        fill = 0
        every = np.concatenate([pts for pts, _, _ in self.roads])
        turns = np.concatenate([np.arctan2(*np.gradient(pts, axis=0).T[::-1]) if len(pts) > 1 else np.zeros(len(pts))
                                for pts, _, _ in self.roads])
        self.stores = True
        self.ring_at = lived_at
        while built < wanted and fill < wanted * 25:           # the yards and back lots
            fill += 1
            a = g.uniform(0, 2 * math.pi)
            dist = self.extent(a) * g.random() ** 0.62                               # (thickest in the middle)
            p = self.centre + np.array([math.cos(a), math.sin(a)]) * dist
            turn = float(turns[((every - p) ** 2).sum(axis=1).argmin()])
            if self.build_one(p[0], p[1], turn, 0.85, within):
                built += 1
        self.stores = False
        self.ring_at = extent
        if shrunk:
            self.ruins(rows, whole & ~within)
        # beyond the walls, along the roads
        outside = ~self.within
        for pts, width, _ in rows[:len(self.main_angles)]:
            near = pts[np.array([self.outer(p) < self.r * 0.12 for p in pts])]
            if len(near) > 3:
                self.frontage(near, width, 0.85, outside, 0.3, 6.0)
        self.camp()
        self.racks()
        self.yards()
        self.farms()
        self.palms()
        self.woods()
        self.lamps()
        return self.svg()

    def svg(self) -> str:
        g, m = self.stream("ground"), self.mat
        x0, y0, w, h = self.view
        area = f'x="{n(x0)}" y="{n(y0)}" width="{n(w)}" height="{n(h)}"'
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{n(x0)} {n(y0)} {n(w)} {n(h)}" font-family="Georgia, \'Times New Roman\', serif">',
               f'<rect {area} fill="{m["ground"]}"/>']
        tufts = []
        for _ in range(int(w * h / 260)):
            x, y = g.uniform(x0, x0 + w), g.uniform(y0, y0 + h)
            tufts.append(f"M{n(x)} {n(y)}l{n(g.uniform(-1, 1))} {n(g.uniform(-2.4, -0.6))}")
        if self.cavern:
            out[-1] = f'<rect {area} fill="{m["rock"]}"/>'
            out.append('<defs><radialGradient id="glow"><stop offset="0" stop-color="#ffcf6a" stop-opacity="0.55"/><stop offset="1" stop-color="#ffb040" stop-opacity="0"/></radialGradient>'
                       '<radialGradient id="dusk" r="0.7"><stop offset="0.45" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity="0.42"/></radialGradient></defs>')
        elif m["kind"] != "snow":
            out.append(f'<path d="{"".join(tufts)}" stroke="{m["speck"]}" stroke-width="0.9" fill="none"/>')
        for _ in range(0 if self.cavern or self.spec.get("relief") == "dunes" else 60):
            x, y = g.uniform(x0, x0 + w), g.uniform(y0, y0 + h)
            out.append(f'<ellipse cx="{n(x)}" cy="{n(y)}" rx="{n(g.uniform(20, 70))}" ry="{n(g.uniform(14, 40))}" fill="{shade(m["ground"], g.choice([0.93, 1.07]))}" opacity="0.5"/>')
        out += self.base_art
        out += [art for p, art, clear in self.scatter
                if self.seen(p, 60) and not (clear and np.hypot(*(p - self.centre)) < self.r * 1.2)]
        out += self.under_fields
        if self.town > 0.25:                                   # a town's ground is trodden bare between the houses
            out.append(f'<path d="{path(self.trodden or self.ring)}" fill="{m["street"]}" opacity="{n(0.35 + 0.4 * self.town)}"/>')
        # the paved ground of the town, and the streets
        paved = []
        for pts, width, main in self.roads:
            paved.append(f'<path d="{path(pts, False)}" stroke-width="{n(width + (13 if self.peak > 900 else 6))}"/>')
        out.append(f'<g fill="none" stroke="{m["street"]}" stroke-linecap="round" stroke-linejoin="round" opacity="0.45">{"".join(paved)}</g>')
        out += self.river_art
        out += self.under
        for colour, extra in ((shade(m["street"], 0.62), 2.4), (m["street"], 0.0)):
            lines = []
            for pts, width, main in sorted(self.roads, key=lambda v: v[2]):
                seg = pts
                if len(seg) > 1:
                    lines.append(f'<path d="{path(seg, False)}" stroke-width="{n(width + extra)}"/>')
            out.append(f'<g fill="none" stroke="{colour}" stroke-linecap="round" stroke-linejoin="round">{"".join(lines)}</g>')
        out.append(f'<circle cx="{n(self.centre[0])}" cy="{n(self.centre[1])}" r="{n(self.plaza)}" fill="{m["street"]}" stroke="{shade(m["street"], 0.62)}" stroke-width="1.4"/>')
        # bridges where a road crosses the river
        if self.river_line is not None:
            for pts, width, main in self.roads:
                line = resample(pts, 2)
                near = np.array([np.hypot(*(self.river_line - p).T).min() < self.river_width / 2 + 3 for p in line])
                i = 0
                while i < len(line):
                    if near[i]:
                        j = i
                        while j + 1 < len(line) and near[j + 1]:
                            j += 1
                        a, b = line[max(i - 2, 0)], line[min(j + 2, len(line) - 1)]
                        if 4 < np.hypot(*(b - a)) < self.river_width * 2.6:
                            d = f"M{n(a[0])} {n(a[1])}L{n(b[0])} {n(b[1])}"
                            wide = max(width, 5)
                            out.append(f'<path d="{d}" stroke="{INK}" stroke-width="{n(wide + 4)}"/><path d="{d}" stroke="{m["wall"]}" stroke-width="{n(wide + 2.4)}"/><path d="{d}" stroke="{m["street"]}" stroke-width="{n(wide - 1)}"/>')
                        i = j
                    i += 1
        out += self.hillshade()
        out += self.stairs
        out += self.walls_of_earth
        out += self.top
        out.append(layer("woods", self.trees))
        if self.cavern:
            out.append(f'<rect {area} fill="url(#dusk)"/>')
        out += self.names()
        out.append("</svg>")
        return "".join(out)

    def street_names(self, size: float) -> list[str]:
        """The great streets named along their own course."""
        out = []
        roads = [pts for pts, _, main in self.roads if main]
        wanted = 0 if self.pop < 700 else 2 if self.pop < 3000 else 4
        for i, pts in enumerate(roads):
            if len(out) >= wanted:
                break
            line = resample(pts, 6)
            dist = np.hypot(*(line - self.centre).T)
            part = line[(dist > self.plaza + 12) & (dist < self.r * 0.95)]
            x0, y0, w, h = self.view
            part = part[(part[:, 0] > x0 + 20) & (part[:, 0] < x0 + w - 20) & (part[:, 1] > y0 + 20) & (part[:, 1] < y0 + h - 20)]
            if len(part) < 12 or not self.words:
                continue
            name = f"{self.word_at(i)} {['Street', 'Road', 'Way', 'Walk'][i % 4]}"
            long = int(len(name) * size * 0.55 / 6) + 3             # places of the line the name needs
            if len(part) <= long:
                continue
            soft = np.array([part[max(k - 3, 0):k + 4].mean(axis=0) for k in range(len(part))])
            heading = np.unwrap(np.arctan2(*np.diff(soft, axis=0).T[::-1]))
            bends = [np.ptp(heading[k:k + long]) for k in range(len(heading) - long + 1)]
            at = int(np.argmin(bends))
            if bends[at] > 1.1:                                      # too winding to letter
                continue
            part = soft[at:at + long + 1]
            if part[-1, 0] < part[0, 0]:
                part = part[::-1]                                    # (so that the name reads left to right)
            out.append(f'<path id="road{i}" d="{path(part, False)}" fill="none"/>'
                       f'<text font-size="{n(size * 0.66)}" fill="#fdf8ea" stroke="{INK}" stroke-width="{n(size * .14)}" paint-order="stroke" letter-spacing="{n(size * .14)}" dy="{n(size * .22)}">'
                       f'<textPath href="#road{i}" startOffset="50%" text-anchor="middle">{escape(name)}</textPath></text>')
        return out

    def quarters(self):
        """The parts of a large town between its great streets."""
        if self.pop < 1800 or len(self.main_angles) < 2:
            return
        angles = sorted(a % (2 * math.pi) for a in self.main_angles)
        gaps = sorted(((angles[(i + 1) % len(angles)] - a) % (2 * math.pi), a) for i, a in enumerate(angles))
        made = 0
        for width, a in reversed(gaps):
            if made >= (2 if self.pop < 4000 else 3) or not self.words:
                break
            mid = a + width / 2
            for far in (0.62, 0.45, 0.75, 0.55, 0.85):
                p = self.centre + np.array([math.cos(mid), math.sin(mid)]) * self.r * far
                wide = self.view[2]
                across = [p + (dx, 0) for dx in (-wide * 0.08, -wide * 0.04, 0, wide * 0.04, wide * 0.08)]
                if (self.seen(p, -30) and self.ground.at(self.within, p)
                        and not any(self.ground.at(layer, p) for layer in (self.ground.water, self.ground.rock))
                        and not any(self.ground.at(self.ground.reserved, q) for q in across)):
                    text = f"{self.word_at(8 + made)} {'Deeps' if self.cavern else 'Quarter'}"
                    self.quarter_names.add(text)
                    self.labels.append((p[0], p[1], text, 1.15))
                    made += 1
                    break

    def names(self) -> list[str]:
        x0, y0, w, h = self.view
        size = w / 62
        self.quarters()
        streets = self.street_names(size)
        places, quarters, out = [], [], []
        taken: list = []
        for x, y, text, k in self.labels:
            half, tall = len(text) * size * k * 0.29, size * k
            if not self.seen((x, y), 20):
                continue
            x = min(max(x, x0 + half + 6), x0 + w - half - 6)
            for step in (0, 1.2, -1.2, 2.4, -2.4, 3.6):                 # (names keep out of each other's way)
                at = min(max(y + step * tall, y0 + tall + 4), y0 + h - 6)
                if all(abs(x - u) > half + v or abs(at - q) > (tall + t) * 0.62 for u, q, v, t in taken):
                    break
            y = at
            taken.append((x, y, half, tall))
            (quarters if text in self.quarter_names else places).append(f'<text x="{n(x)}" y="{n(y)}" font-size="{n(size * k)}" text-anchor="middle" fill="#fdf8ea" stroke="{INK}" stroke-width="{n(size * .22)}" paint-order="stroke" letter-spacing="1">{escape(text)}</text>')
        out += [layer("streets", streets), layer("quarters", quarters), layer("places", places)]
        name = self.spec.get("name", "Town")
        title = size * 1.9
        box_w = title * (0.62 * len(name) + 2)
        out.append(f'<g class="l-title" transform="translate({n(x0 + w - box_w - size)} {n(y0 + h - title * 2.6)})">'
                   f'<rect width="{n(box_w)}" height="{n(title * 1.7)}" rx="{n(title * .2)}" fill="#e9d9ae" stroke="{INK}" stroke-width="2"/>'
                   f'<text x="{n(box_w / 2)}" y="{n(title * 1.18)}" font-size="{n(title)}" text-anchor="middle" fill="{INK}">{escape(name)}</text></g>')
        bar = 100 if w < 900 else 200
        out.append(f'<g class="l-scale" transform="translate({n(x0 + size)} {n(y0 + h - size * 1.6)})"><rect x="-6" y="{n(-size * 1.3)}" width="{n(bar + 12)}" height="{n(size * 2)}" fill="#f4ecd6" opacity="0.9" rx="3"/>'
                   f'<path d="M0 -5V5M0 0H{bar}M{bar} -5V5" stroke="{INK}" stroke-width="2.2" fill="none"/>'
                   f'<text x="{n(bar / 2)}" y="{n(-size * .35)}" font-size="{n(size * .75)}" text-anchor="middle" fill="{INK}">{bar} m · {int(bar * 3.281)} ft</text></g>')
        out.append(f'<text class="l-contours" x="{n(x0 + size)}" y="{n(y0 + h - size * 3.2)}" font-size="{n(size * .7)}" fill="{INK}" stroke="#f4ecd6" stroke-width="{n(size * .16)}" paint-order="stroke">Contours every {self.interval} m</text>')
        return out


def draw(spec: dict) -> str:
    return Plan(spec).build()
