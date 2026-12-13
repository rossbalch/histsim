"""Portraits drawn in code, as SVG: the same person always draws the same face.

draw(features, ...) -> an <svg> string. `features` are a person's looks (sim/looks.py FEATURES, each 0 to 1). The rest
says who they are today: species build, sex, age (share of a lifespan), the climate they dress for, and the key that
settles the small things (hairstyle, the set of the features, colours of cloth). `style` is shared by people of one
culture, so that hair and dress lean one way within it.

`dress` (sim/culture.py Culture.wear_of) is the tradition of the person's people: their cut, cloth, colours and
pattern, headgear, hair and beard customs, ornament, fastening and face paint. Given it, these follow the tradition
(`notable`: its finer dress), and `arms` (a realm's) and `sign` (a faith's) may be shown on a brooch or pendant and a
small banner. Without it a portrait is drawn as before, from climate alone; the face itself is the same either way.
"""

from __future__ import annotations

import hashlib

import numpy as np

from . import emblems
from .sim import rng
from .sim.looks import INDEX

W, H = 200, 240
SKIN = ("#f7e0d0", "#f0cbae", "#e2b08c", "#cd9670", "#b07a54", "#8f5d3e", "#714830", "#573624", "#46291c")
HUE_SKIN = {"blue": ("#c6dcf2", "#7097c4", "#24365c"), "green": ("#d6e6bc", "#87a566", "#2c4429"),
            "yellow": ("#f7e79c", "#cfae45", "#665016"), "purple": ("#e0cdec", "#9d76b4", "#3d2550"),
            "red": ("#f6c3b4", "#c4604c", "#571b18")}
HAIR = ("#15100e", "#241813", "#3b271a", "#573a22", "#7a5530", "#a47a45", "#c9a466", "#e3c98d")
RED = "#9a3f1d"
EYES = ("#2a1a10", "#46291a", "#6b4423", "#7d6a32", "#58764a", "#5b7f8e", "#6f93bd", "#9db4c6")
CLOTH = ("#7b3b30", "#2f4f6a", "#4f6a3a", "#8a6a2c", "#5a3d63", "#2f6a66", "#8c4a2a", "#55565c", "#a2593b", "#394a2e",
         "#d8cdb4", "#b7a27c")


def _mix(a: str, b: str, t: float) -> str:
    t = float(np.clip(t, 0, 1))
    x, y = [int(a[i:i + 2], 16) for i in (1, 3, 5)], [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(p + (q - p) * t):02x}" for p, q in zip(x, y))


def _ramp(colours, t: float) -> str:
    at = float(np.clip(t, 0, 1)) * (len(colours) - 1)
    i = min(int(at), len(colours) - 2)
    return _mix(colours[i], colours[i + 1], at - i)


def _n(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".")


def _path(d: list, fill: str = "none", stroke: str | None = None, width: float = 1.0, more: str = "") -> str:
    text = " ".join(x if isinstance(x, str) else _n(x) for x in d)
    line = f' stroke="{stroke}" stroke-width="{_n(width)}" stroke-linecap="round" stroke-linejoin="round"' if stroke else ""
    return f'<path d="{text}" fill="{fill}"{line}{more}/>'


def _oval(x, y, rx, ry, fill, more: str = "") -> str:
    return f'<ellipse cx="{_n(x)}" cy="{_n(y)}" rx="{_n(rx)}" ry="{_n(ry)}" fill="{fill}"{more}/>'


def _mirror(parts: list[str]) -> str:
    """The drawing and its mirror image about the middle."""
    body = "".join(parts)
    return f'{body}<g transform="matrix(-1 0 0 1 {W} 0)">{body}</g>'


def _curls(g, points: list[tuple[float, float]], size: float, colour: str, light: str) -> str:
    out = []
    for x, y in points:
        r = size * float(g.uniform(0.8, 1.2))
        out.append(_oval(x + g.normal(0, 1.2), y + g.normal(0, 1.2), r, r, colour))
    for x, y in points[::3]:
        out.append(_path(["M", x - size * 0.5, y, "Q", x, y - size * 0.8, x + size * 0.5, y - size * 0.1], "none", light, 0.8))
    return "".join(out)


def _arc(cx, cy, rx, ry, start, end, count) -> list[tuple[float, float]]:
    angles = np.radians(np.linspace(start, end, count))
    return [(cx + rx * np.cos(a), cy - ry * np.sin(a)) for a in angles]


# head shapes: name -> (cheek width, height of the widest point, jaw, chin width, chin length, forehead), against an oval
SHAPES = {"oval": (1.0, 0, 1.0, 1.0, 0, 1.0), "round": (1.06, 6, 1.12, 1.25, -9, 1.0), "square": (1.02, 5, 1.2, 1.45, -3, 1.04),
          "heart": (1.02, -7, 0.85, 0.7, 0, 1.08), "long": (0.9, 0, 0.99, 1.0, 10, 0.95), "diamond": (1.07, -2, 0.88, 0.75, 4, 0.86)}
# eyes: name -> (width, height, tilt added, lid let down)
EYE_SHAPES = {"almond": (1.0, 1.0, 0.0, 0.0), "round": (0.95, 1.25, -0.3, 0.0), "narrow": (1.06, 0.76, 0.5, 0.0),
              "hooded": (1.0, 1.05, 0.0, 0.42), "downturned": (1.0, 1.0, -2.8, 0.15), "wide": (1.14, 1.08, 0.4, 0.0)}


def _frame(top, wide_out, low, flare, opening, inner_low, neck) -> list:
    """Cloth that goes over the head and falls beside the face: one outline, open where the face shows. `opening` is
    (top of the opening, half its width, height of its widest point)."""
    at, half, mid = opening
    r = lambda x: 100 + x
    l = lambda x: 100 - x
    return ["M", 100, top,
            "C", r(wide_out + 9), top + 6, r(wide_out + 5), 150, r(wide_out + flare), low,
            "Q", r((wide_out + flare + neck) / 2), low + 9, r(neck), inner_low,
            "C", r(half - 8), inner_low - 24, r(half), mid + 34, r(half), mid,
            "C", r(half - 1), mid - 34, r(21), at, 100, at,
            "C", l(21), at, l(half - 1), mid - 34, l(half), mid,
            "C", l(half), mid + 34, l(half - 8), inner_low - 24, l(neck), inner_low,
            "Q", l((wide_out + flare + neck) / 2), low + 9, l(wide_out + flare), low,
            "C", l(wide_out + 5), 150, l(wide_out + 9), top + 6, 100, top, "Z"]


def _bezier(a, b, c, d, count) -> list[tuple[float, float, float, float]]:
    """Points along a curve, each with the direction square to it: (x, y, nx, ny)."""
    out = []
    for t in np.linspace(0, 1, count):
        u = 1 - t
        p = [u ** 3 * a[i] + 3 * u * u * t * b[i] + 3 * u * t * t * c[i] + t ** 3 * d[i] for i in (0, 1)]
        v = [3 * u * u * (b[i] - a[i]) + 6 * u * t * (c[i] - b[i]) + 3 * t * t * (d[i] - c[i]) for i in (0, 1)]
        size = float(np.hypot(*v)) or 1.0
        out.append((p[0], p[1], v[1] / size, -v[0] / size))
    return out


def _fur(g, line: list, colour: str, length: float) -> str:
    """A ragged fur edge along points from _bezier: many short strokes of three shades."""
    shades = (_mix(colour, "#3a2a1c", 0.18), colour, _mix(colour, "#ffffff", 0.22))
    out = []
    for layer, shade in enumerate(shades):
        for x, y, nx, ny in line:
            for _ in range(2):
                reach = length * float(g.uniform(0.45, 1.0)) * (1 - 0.16 * layer)
                lean = float(g.uniform(-0.7, 0.7))
                sx, sy = x + float(g.normal(0, 1.4)), y + float(g.normal(0, 1.4))
                way = 1 if g.random() < 0.6 else -1
                out.append(_path(["M", sx, sy, "l", way * (nx - ny * lean) * reach, way * (ny + nx * lean) * reach],
                                 "none", shade, 3.8 - 0.8 * layer))
    return "".join(out)


# hairstyles: name -> (who wears it most: "f", "m" or "b", needs curl of at least, at most)
STYLES = {"cropped": ("b", 0.0, 1.0), "short": ("m", 0.0, 0.75), "swept": ("m", 0.0, 0.55), "shaved": ("m", 0.0, 1.0),
          "long": ("f", 0.0, 0.7), "bob": ("f", 0.0, 0.7), "braids": ("f", 0.15, 1.0), "bun": ("f", 0.0, 1.0),
          "topknot": ("b", 0.0, 0.8), "round": ("b", 0.6, 1.0), "locs": ("b", 0.55, 1.0), "tail": ("b", 0.0, 0.75),
          "cornrows": ("b", 0.62, 1.0), "parted": ("b", 0.0, 0.5), "wrapped": ("b", 0.0, 1.0)}


def _style(g, culture: int, seed: int, sex: str, curl: float) -> str:
    """A hairstyle: cultures lean to their own few, a person picks among what their hair and custom allow."""
    names = [n for n, (who, low, high) in STYLES.items() if low <= curl <= high]
    liking = rng.uniform(seed, "portraits.custom", 0, np.arange(len(STYLES)) + 64 * (int(culture) % (1 << 40)))
    weight = []
    for name in names:
        who = STYLES[name][0]
        fits = 1.0 if who in ("b", sex) else 0.15
        weight.append(fits * (0.08 + liking[list(STYLES).index(name)] ** 3))
    weight = np.array(weight)
    return names[int(g.choice(len(names), p=weight / weight.sum()))]


# dress: the cut -> the neckline drawn (see draw); a mantle leaves the shoulders bare
NECKLINES = {"tunic": 0, "crossed": 1, "robe": 2, "collared": 3, "cloak": 4, "laced": 5, "wrap": 6, "poncho": 7,
             "parka": 8, "mantle": -1}
FUR = ("#5a4632", "#8d7a63", "#cfc3ab", "#3b332c")
STRAW = "#c9a96a"


def _plan(dress: dict, sex: str, notable: bool, young: float, curl: float, d) -> dict:
    """What a person of a tradition wears: everyday dress, or (notable, grown) the finer."""
    fine = notable and young < 0.5
    main, other, accent = dress["fine_colours"] if fine else dress["colours"]
    if not fine and d.random() < 0.3:                             # each wears either of the two main colours
        main, other = other, main
    cut = dress["fine_cut"] if fine else dress["cut"]
    custom = dress["hair_f" if sex == "f" else "hair_m"]
    who, low, high = STYLES[custom]
    mine = {"f": "women", "m": "men"}[sex]
    if fine and dress["fine_head"] != "none":
        head = dress["fine_head"]
    elif dress["head"] != "none" and dress["head_who"] in ("all", mine):
        head = dress["head"]
    else:
        head = "none"
    if young > 0.5 and head in ("circlet", "tall hat", "plumes", "brimmed hat"):
        head = "none"
    painted = dress["paint"] != "none" and young < 0.5 and (dress["paint_who"] in ("all", mine)
                                                            or (dress["paint_who"] == "notables" and fine))
    return {"cloth": main, "pattern_colour": other, "trim": accent, "cut": cut,
            "pattern": dress["fine_pattern"] if fine else dress["pattern"], "style": custom if low <= curl <= high else None,
            "head": head, "bare": cut == "mantle", "neckline": NECKLINES.get(cut, 0),
            "fur": cut == "parka" or dress["material"] == "fur", "ornament": dress["ornament"],
            "metal": dress["fine_metal_colour"] if fine else dress["metal_colour"], "fastening": dress["fastening"],
            "paint": dress["paint"] if painted else None, "paint_colour": dress["paint_colour"],
            "beard": dress["beard"], "fine": fine}


def _pattern(kind: str, colour: str, accent: str, broad: float) -> str:
    """A cloth pattern over the shoulders and chest (the caller clips it to the garment)."""
    x0, x1 = 100 - broad - 6, 100 + broad + 6
    out = []
    if kind == "border":
        out.append(f'<rect x="{_n(x0)}" y="226" width="{_n(x1 - x0)}" height="9" fill="{colour}"/>')
        out += [_path(["M", x0, y, "H", x1], "none", accent, 1.4) for y in (224.5, 236.5)]
    elif kind == "bands":
        for y in (203, 221):
            out.append(f'<rect x="{_n(x0)}" y="{y}" width="{_n(x1 - x0)}" height="7" fill="{colour}"/>')
            out.append(_path(["M", x0, y + 9.5, "H", x1], "none", accent, 1.2))
    elif kind == "stripes":
        for x in np.arange(x0, x1, 11.0):
            out.append(f'<rect x="{_n(x)}" y="170" width="4" height="72" fill="{colour}"/>')
    elif kind == "checks":
        for x in np.arange(x0, x1, 13.0):
            out.append(f'<rect x="{_n(x)}" y="170" width="5" height="72" fill="{colour}" opacity="0.55"/>')
        for y in np.arange(182.0, 242.0, 13.0):
            out.append(f'<rect x="{_n(x0)}" y="{_n(y)}" width="{_n(x1 - x0)}" height="5" fill="{colour}" opacity="0.55"/>')
            out.append(_path(["M", x0, y + 8.5, "H", x1], "none", accent, 0.8, ' opacity="0.8"'))
    elif kind == "dots":
        for row, y in enumerate(np.arange(190.0, 242.0, 8.0)):
            for x in np.arange(x0 + (4 if row % 2 else 0), x1, 9.0):
                out.append(_oval(x, y, 1.7, 1.7, colour))
    elif kind == "zigzag":
        d = ["M", x0, 222]
        for k, x in enumerate(np.arange(x0 + 6, x1 + 6, 6.0)):
            d += ["L", x, 216 if k % 2 == 0 else 228]
        out.append(_path(d, "none", colour, 3.4))
        out.append(_path(["M", x0, 212, "H", x1, "M", x0, 232, "H", x1], "none", accent, 1.3))
    elif kind == "chevrons":
        for y in (198, 213, 228):
            d = []
            for x in np.arange(x0, x1, 14.0):
                d += ["M", x, y, "L", x + 7, y + 6, "L", x + 14, y]
            out.append(_path(d, "none", colour, 2.6))
    elif kind == "lozenges":
        d = []
        for x in np.arange(x0 - 70, x1, 14.0):
            d += ["M", x, 242, "L", x + 70, 172, "M", x + 70, 242, "L", x, 172]
        out.append(_path(d, "none", colour, 1.7))
        for row, y in enumerate(np.arange(186.0, 242.0, 14.0)):
            for x in np.arange(x0 + (7 if row % 2 == 0 else 0), x1, 14.0):
                out.append(_oval(x, y, 1.6, 1.6, accent))
    return "".join(out)


def _paint(kind: str, colour: str, x, eyey, ew, eh, tilt, cy, by) -> str:
    """Face paint, drawn over the face (both sides, but for dots across the brow)."""
    one = []
    if kind == "cheek bars":
        one = [_path(["M", x - 7, cy + 22 + k * 5, "l", 13, -1], "none", colour, 2.3) for k in range(3)]
    elif kind == "dotted cheeks":
        one = [_oval(x - 7 + k * 4.5, eyey + eh + 8 + (k % 2) * 1.5, 1.4, 1.4, colour) for k in range(4)]
    elif kind == "lined eyes":
        one = [_path(["M", x - ew - 2, eyey + tilt * 0.4, "Q", x - 1, eyey - eh * 1.6, x + ew + 6, eyey - tilt - 3],
                     "none", colour, 2.2),
               _path(["M", x - ew, eyey + tilt * 0.4 + 1, "Q", x, eyey + eh * 1.2, x + ew + 3, eyey - tilt - 1],
                     "none", colour, 1.4)]
    elif kind == "ochre cheeks":
        one = [_oval(x - 1, cy + 27, 11, 7, colour, ' opacity="0.5"')]
    elif kind == "brow dots":
        return "".join(_oval(100 + k * 7, by - 9 - 1.2 * (2 - abs(k)), 1.6, 1.6, colour) for k in range(-2, 3))
    return _mirror(one)


def _uid(*parts) -> str:
    return "p" + hashlib.blake2b(repr(parts).encode(), digest_size=6).hexdigest()


def _attire(plan: dict, garment, bare: bool, neck, broad, arms, sign, uid: str) -> str:
    """What dress adds over the shoulders: the cloth's pattern, how it fastens, ornament at the neck, and a notable's
    badge of the realm's arms or the faith's sign."""
    out = []
    if garment is not None and plan["pattern"] != "plain":
        out.append(f'<defs><clipPath id="{uid}"><path d="{" ".join(x if isinstance(x, str) else _n(x) for x in garment)}"/>'
                   f'</clipPath></defs><g clip-path="url(#{uid})">'
                   f'{_pattern(plan["pattern"], plan["pattern_colour"], plan["trim"], broad)}</g>')
    metal, dim = plan["metal"], _mix(plan["metal"], "#000000", 0.4)
    pin = (100 + neck + 15, 203)
    badge_at = None
    if not bare:
        fasten = plan["fastening"]
        if fasten == "sash":
            out.append(_path(["M", 100 - neck - 22, 196, "L", 100 + broad - 4, 242], "none", _mix(plan["trim"], "#000000", 0.3), 10))
            out.append(_path(["M", 100 - neck - 22, 196, "L", 100 + broad - 4, 242], "none", plan["trim"], 7.5))
        elif fasten == "toggles":
            for y in (214, 226, 238):
                out.append(_path(["M", 95, y, "H", 105], "none", dim, 4.2))
                out.append(_path(["M", 95, y, "H", 105], "none", metal, 2.4))
        elif fasten == "laces" and plan["neckline"] != 5:
            out.append(_path(["M", 96, 210, "l", 8, 7, "l", -8, 7, "l", 8, 7, "M", 104, 210, "l", -8, 7, "l", 8, 7, "l", -8, 7],
                             "none", plan["trim"], 1.6))
        elif fasten == "knot":
            out.append(_oval(pin[0], pin[1], 5.5, 4.5, _mix(plan["cloth"], "#000000", 0.25)))
            out.append(_path(["M", pin[0] - 2, pin[1] + 3, "q", -3, 10, 1, 18, "M", pin[0] + 2, pin[1] + 3, "q", 4, 9, 2, 16],
                             "none", _mix(plan["cloth"], "#000000", 0.25), 3))
        if fasten == "pin" or plan["neckline"] == 4:
            badge_at = pin
            if arms is None:
                out.append(_oval(pin[0], pin[1], 6.5, 6.5, metal, f' stroke="{dim}" stroke-width="1.5"'))
                out.append(_path(["M", pin[0] - 9, pin[1] + 6, "L", pin[0] + 9, pin[1] - 6], "none", dim, 1.5))
    if plan["ornament"] == "beads" and not bare:
        for k, (x, y) in enumerate(_arc(100, 190, neck + 11, 20, 200, 340, 13)):
            out.append(_oval(x, y, 2.6, 2.6, metal if k % 2 else plan["pattern_colour"], f' stroke="{dim}" stroke-width="0.5"'))
    elif plan["ornament"] == "neck ring":
        d = ["M", 100 - neck - 5, 186, "Q", 100, 214, 100 + neck + 5, 186]
        out.append(_path(d, "none", dim, 5.5))
        out.append(_path(d, "none", metal, 3.6))
        out += [_oval(100 + s * (neck + 5), 186, 3.4, 3.4, metal, f' stroke="{dim}" stroke-width="0.8"') for s in (-1, 1)]
    if arms is not None:
        if badge_at is None:                                    # a pendant on a cord
            badge_at = (100, 224)
            out.append(_path(["M", 100 - neck - 2, 190, "Q", 100 - 6, 214, 100, 216, "Q", 100 + 6, 214, 100 + neck + 2, 190],
                             "none", dim, 1.2))
        out.append(emblems.badge(arms, badge_at[0], badge_at[1], 8.5, metal))
    if sign is not None:
        at = (100 - 24, 222) if badge_at == (100, 224) else (100, 224)
        out.append(_path(["M", 100 - neck - 2, 190, "Q", at[0] - 4, at[1] - 10, at[0], at[1] - 7], "none", dim, 1.1))
        out.append(emblems.sign_badge(sign, at[0], at[1], 6.5, metal))
    return "".join(out)


def _headgear(kind: str, wide, top, hl, cy, cloth, trim, other, metal) -> str:
    """Headgear drawn over the hair: soft caps, brimmed hats, brow bands, circlets, tall hats, feathered bands."""
    out = []
    if kind == "cap":
        out.append(_path(["M", 100 - wide - 4, hl + 8, "C", 100 - wide - 9, top - 32, 100 + wide + 9, top - 32, 100 + wide + 4,
                          hl + 8, "Q", 100, hl - 3, 100 - wide - 4, hl + 8, "Z"], cloth, _mix(cloth, "#000000", 0.3), 1.2))
        out.append(_path(["M", 100 - wide - 4, hl + 7, "Q", 100, hl - 4, 100 + wide + 4, hl + 7], "none", trim, 4))
        out.append(_path(["M", 100, top - 22, "Q", 104, top - 4, 100, hl - 2], "none", _mix(cloth, "#000000", 0.25), 1.2))
    elif kind == "brimmed hat":
        hat = _mix(STRAW, cloth, 0.25)
        out.append(_path(["M", 100 - wide * 0.72, hl + 2, "C", 100 - wide * 0.78, top - 26, 100 + wide * 0.78, top - 26,
                          100 + wide * 0.72, hl + 2, "Z"], hat, _mix(hat, "#000000", 0.3), 1.2))
        out.append(_path(["M", 100 - wide * 0.74, hl - 4, "Q", 100, hl - 10, 100 + wide * 0.74, hl - 4], "none", trim, 5))
        out.append(_oval(100, hl + 2, wide + 32, 10, hat, f' stroke="{_mix(hat, "#000000", 0.3)}" stroke-width="1.2"'))
        out.append(_path(["M", 100 - wide - 22, hl + 4, "Q", 100, hl + 14, 100 + wide + 22, hl + 4], "none",
                         _mix(hat, "#000000", 0.25), 1.0))
    elif kind == "headband":
        d = ["M", 100 - wide - 1, hl + 9, "Q", 100, hl - 5, 100 + wide + 1, hl + 9]
        out.append(_path(d, "none", trim, 7))
        out.append(_path(d, "none", other, 2.2, ' stroke-dasharray="2 5"'))
    elif kind == "circlet":
        d = ["M", 100 - wide, hl + 6, "Q", 100, hl - 7, 100 + wide, hl + 6]
        out.append(_path(d, "none", _mix(metal, "#000000", 0.35), 5.5))
        out.append(_path(d, "none", metal, 3.5))
        out.append(_oval(100, hl - 1, 4, 5, trim, f' stroke="{metal}" stroke-width="1.6"'))
    elif kind == "tall hat":
        out.append(_path(["M", 100 - wide * 0.9, hl + 6, "L", 100 - wide * 0.62, top - 50, "Q", 100, top - 58,
                          100 + wide * 0.62, top - 50, "L", 100 + wide * 0.9, hl + 6, "Q", 100, hl - 4, 100 - wide * 0.9,
                          hl + 6, "Z"], cloth, _mix(cloth, "#000000", 0.35), 1.3))
        out.append(_path(["M", 100 - wide * 0.86, hl - 2, "Q", 100, hl - 12, 100 + wide * 0.86, hl - 2], "none", trim, 6))
        out.append(_path(["M", 100 - wide * 0.7, top - 28, "Q", 100, top - 36, 100 + wide * 0.7, top - 28], "none", other, 3))
    elif kind == "plumes":                                      # a band with a few plumes set at one side
        px = 100 + wide * 0.62
        for k, lean in enumerate((8, 22, 36)):
            colour = (other, trim, other)[k]
            out.append(_oval(px, hl - 22, 3.8, 17 - 2 * k, colour,
                             f' transform="rotate({lean} {_n(px)} {_n(hl - 4)})" stroke="{_mix(colour, "#000000", 0.3)}" '
                             f'stroke-width="0.8"'))
        out.append(_path(["M", 100 - wide - 1, hl + 7, "Q", 100, hl - 6, 100 + wide + 1, hl + 7], "none", cloth, 7))
        out.append(_path(["M", 100 - wide - 1, hl + 7, "Q", 100, hl - 6, 100 + wide + 1, hl + 7], "none", trim, 2))
        out.append(_oval(px, hl - 2, 4, 4, metal))
    return "".join(out)


def _marks(marks, r, *, wide, top, cy, chin, eyey, ex, ew, eh, by, my, mw, young, male, eye, skin, shade, deep, hair, light):
    """The marks a made-up people carries on head and face (scenario.MARKS), drawn over the finished face. Ears and slit
    eyes are drawn with the face itself. Horn and paint colours are the same for everyone with the same marks."""
    pick = sum(ord(c) for m in marks for c in m)
    bone = ("#e8dcc0", "#a8957a", "#5a4a3c", "#c8a266")[pick % 4]
    dye = ("#8f2f2a", "#2c5d77", "#e9e2cf", "#2d4a2c", "#5b2f6e")[pick % 5]
    edge = _mix(bone, "#1a100a", 0.55)
    grown = 1 - 0.65 * young                                     # horns and tusks come with age
    out = []
    if "scales" in marks:
        for side in (1, -1):
            for row in range(4):
                for k in range(4):
                    x = 100 + side * (wide * 0.42 + k * 9 + (row % 2) * 4.5)
                    y = cy + 18 + row * 8 + r.uniform(-1, 1)
                    if abs(x - 100) < wide * 0.9:
                        out.append(_path(["M", x - 4, y, "Q", x, y + 6, x + 4, y], "none", deep, 1.4, ' opacity="0.75"'))
            for k in range(3):
                x, y = 100 + side * (wide * 0.5 + k * 8), top + 30 + k * 5
                out.append(_path(["M", x - 4, y, "Q", x, y + 6, x + 4, y], "none", deep, 1.4, ' opacity="0.75"'))
    if "markings" in marks:
        stripes = [_path(["M", 100 + wide * 0.42 + k * 3, cy + 17 + k * 9, "Q", 100 + wide * 0.65, cy + 16 + k * 9,
                          100 + wide * 0.88, cy + 8 + k * 9], "none", dye, 3.2, ' opacity="0.85"') for k in range(3)]
        out.append(_mirror(stripes))
        out.append(_oval(100, by - 9, 3.4, 5.5, dye, ' opacity="0.85"'))
    if "brow_ridge" in marks:
        out.append(_mirror([_path(["M", 104, by - 1, "Q", ex, by - 11, ex + ew + 8, by], "none", deep, 6.5, ' opacity="0.38"'),
                            _path(["M", 106, by - 5, "Q", ex, by - 15, ex + ew + 6, by - 4], "none", light, 1.4, ' opacity="0.3"')]))
    if "third_eye" in marks:
        x, y, w, h = 100, top + 30, ew * 0.95, eh * 1.05
        out.append(_path(["M", x - w, y, "Q", x, y - h * 1.5, x + w, y, "Q", x, y + h * 1.3, x - w, y, "Z"], "#f4efe8", deep, 1.5))
        out.append(_oval(x, y, h * 0.7, h * 0.7, eye))
        out.append(_oval(x, y, h * 0.3, h * 0.3, "#0d0806"))
    if "tusks" in marks:
        up = 15 * grown * (1.15 if male else 0.85)
        out.append(_mirror([_path(["M", 100 + mw * 0.78, my + 3, "Q", 100 + mw * 0.95, my - up * 0.4, 100 + mw * 0.8, my - up,
                                   "Q", 100 + mw * 0.55, my - up * 0.35, 100 + mw * 0.42, my + 2, "Z"], "#f4ecd8", deep, 1.1)]))
    base = top + 16
    if "horns" in marks:
        x, rise = 100 + wide * 0.48, 48 * grown
        out.append(_mirror([_path(["M", x - 8, base + 3, "C", x - 5, base - rise * 0.6, x + 8, base - rise, x + 24, base - rise - 4,
                                   "C", x + 17, base - rise * 0.65, x + 11, base - rise * 0.3, x + 11, base - 2, "Z"], bone, edge, 1.4)]
                           + [_path(["M", x - 5 + k * 3, base - rise * 0.18 * (k + 1), "q", 8, 3, 15, -2], "none", edge, 1.0)
                              for k in range(3) if not young]))
    if "ram_horns" in marks:
        x = 100 + wide * 0.62
        curl = ["M", x, base + 2, "C", x + 36 * grown, base - 22 * grown, x + 52 * grown, base + 46 * grown, x + 22 * grown,
                base + 50 * grown, "Q", x + 6, base + 44 * grown, x + 19 * grown, base + 28 * grown]
        out.append(_mirror([_path(curl, "none", edge, 14 * grown + 2), _path(curl, "none", bone, 11 * grown),
                            _path(curl, "none", edge, 11 * grown, ' stroke-dasharray="1.5 9" opacity="0.6"')]))
    if "antlers" in marks:
        x, rise = 100 + wide * 0.4, (base - 8) * grown
        beam = ["M", x, base, "C", x + 6, base - rise * 0.5, x + 22, base - rise * 0.6, x + 30, base - rise]
        tines = ["M", x + 6, base - rise * 0.32, "q", 14, -2, 22, -14 * grown,
                 "M", x + 15, base - rise * 0.55, "q", -5, -12, -2, -22 * grown,
                 "M", x + 22, base - rise * 0.7, "q", 12, -3, 18, -13 * grown]
        out.append(_mirror([_path(beam, "none", edge, 7), _path(tines, "none", edge, 5.5),
                            _path(beam, "none", bone, 4.6), _path(tines, "none", bone, 3.2)]))
    if "crest" in marks:
        for k in (-3, 3, -2, 2, -1, 1, 0):
            x, y, h = 100 + k * 8.5, top - 3 + abs(k) * 2.5, (27 - abs(k) * 5) * grown
            out.append(_path(["M", x - 5.5, y + 6, "Q", x - 1, y - h * 0.6, x + k * 1.5, y - h, "Q", x + 4, y - h * 0.4,
                              x + 5.5, y + 6, "Z"], bone, edge, 1.2))
    if "feathers" in marks:
        quill = []
        for k, (dx, dy) in enumerate(((20, -44), (31, -26), (36, -5))):
            x0, y0 = 100 + wide - 5, cy - 18 + k * 5
            x1, y1 = x0 + dx * grown, y0 + dy * grown
            mx, myy = (x0 + x1) / 2, (y0 + y1) / 2
            colour = _mix(dye, "#e9e2cf", 0.18 * k)
            quill.append(_path(["M", x0, y0, "Q", mx - dy * 0.17, myy + dx * 0.17, x1, y1, "Q", mx + dy * 0.17,
                                myy - dx * 0.17, x0, y0, "Z"], colour, _mix(colour, "#000000", 0.45), 1.1))
            quill.append(_path(["M", x0, y0, "L", x1, y1], "none", "#f4ecd8", 0.9))
        out.append(_mirror(quill))
    return out


def draw(features, *, key: int, seed: int = 1, body: str = "human", sex: str = "f", age: float = 0.45,
         temp: float = 14.0, rain: float = 700.0, culture: int = 0, scars: int = 0, size: int = 200,
         dress: dict | None = None, notable: bool = False, arms: dict | None = None, sign: dict | None = None,
         hue: tuple | None = None, lamp: bool = False, marks: tuple | list = ()) -> str:
    f = {name: float(features[i]) for name, i in INDEX.items()}
    g = rng.generator(seed, "portraits.face", 0, int(key))
    c = rng.generator(seed, "portraits.culture", 0, int(culture) % (1 << 60))
    j = lambda scale=1.0: float(np.clip(g.normal(0, 0.5), -1, 1)) * scale        # this person's own small differences
    stout, slender, burly = body == "stout", body == "slender", body == "broad"
    male = sex == "m"
    young = max(0.0, (0.3 - age) / 0.3)                       # 1 a child, 0 grown
    old = float(np.clip((age - 0.55) / 0.35, 0, 1))

    skin = _ramp(SKIN, f["skin"] + j(0.025))
    if hue is not None:                                      # as light or deep as the skin would be, in the hue
        skin = _mix(skin, _ramp(HUE_SKIN[hue[0]], f["skin"]), min(hue[1] * 1.15, 1.0))
    shade = _mix(skin, "#3a1d14", 0.22)
    dark = f["skin"]
    deep = _mix(skin, "#140805", 0.42 + 0.2 * dark)
    shine = _mix(skin, "#fff1e4", 0.18 + 0.08 * dark)
    lipc = _mix(skin, "#a8505a", 0.44 - 0.2 * dark)
    fair = f["fair"] * (1 - 0.75 * f["skin"])                # pale hair and eyes seldom go with deep skin
    hair = _ramp(HAIR, fair + j(0.05))
    if f["red"] > 0.72 and f["skin"] < 0.45:
        hair = _mix(hair, RED, (f["red"] - 0.72) * 3)
    grey = float(np.clip((age - 0.5 - 0.1 * g.random()) / 0.35, 0, 1))
    hair = _mix(hair, "#d9d6d0", grey)
    hairlight = _mix(hair, "#f4e6cf", 0.2)
    eye = _ramp(EYES, f["eyes"] * (1 - 0.7 * f["skin"]) + j(0.06))
    if "slit_eyes" in marks:
        eye = _mix(eye, "#d9a316", 0.75)
    line = "#2a1710"

    # the head: its shape (chance, not ancestry), width, jaw and length
    likely = np.array([0.26, 0.17, 0.15 + (0.07 if male else -0.05), 0.15 - (0.05 if male else -0.04), 0.15, 0.12])
    shape = list(SHAPES)[int(g.choice(len(SHAPES), p=likely / likely.sum()))]
    s_wide, s_cheek, s_jaw, s_chin, s_long, s_brow = SHAPES[shape]
    wide = (47 + 11 * f["face"] + j(3.5) + (9 if stout else -4 if slender else 8 if burly else 0) - 3 * young) * s_wide
    jaw = wide * min((0.66 + 0.1 * f["face"] + (0.09 if male else -0.02) + j(0.06)
                      + (0.08 if stout else -0.08 if slender else 0.14 if burly else 0)) * s_jaw, 0.97)
    top = 52 + 8 * young + j(4)
    chin = 184 - 12 * f["face"] + j(6) + s_long * (1 - 0.5 * young) - 14 * young + (6 if slender else -8 if stout else 0) + (3 if male else 0)
    cy = 112 + 6 * young
    chinw = jaw * min((0.42 + (0.1 if male else 0) + j(0.08) - (0.1 if slender else 0)) * s_chin, 0.72)
    ck, brow_wide = cy - 4 + s_cheek, wide * s_brow
    head = ["M", 100, top, "C", 100 + brow_wide * 0.72, top, 100 + brow_wide, top + 24, 100 + wide, ck,
            "C", 100 + wide, ck + 30, 100 + jaw, chin - 30, 100 + jaw * 0.86, chin - 22,
            "C", 100 + jaw * 0.68, chin - 9, 100 + chinw, chin, 100, chin,
            "C", 100 - chinw, chin, 100 - jaw * 0.68, chin - 9, 100 - jaw * 0.86, chin - 22,
            "C", 100 - jaw, chin - 30, 100 - wide, ck + 30, 100 - wide, ck,
            "C", 100 - brow_wide, top + 24, 100 - brow_wide * 0.72, top, 100, top, "Z"]

    style = _style(g, culture, seed, sex, f["curl"])
    if young > 0.5 and style in ("wrapped", "topknot", "locs"):
        style = "short"
    bald = male and style != "wrapped" and g.random() < 0.35 * old
    volume = j(4.5)                                               # how high and full the hair stands
    fringe = style in ("bob", "long", "tail", "short", "braids") and f["curl"] < 0.55 and g.random() < 0.32
    cold, hot, wet = temp < 4, temp > 21, rain > 1100
    wardrobe = c.permutation(len(CLOTH))[:5]                      # a people's few colours; each picks among them
    necklines = c.permutation(6)[:3]
    cloth = CLOTH[int(wardrobe[int(g.integers(4))])]
    trim = CLOTH[int(wardrobe[int(g.integers(1, 5))])]
    if trim == cloth:
        trim = _mix(cloth, "#f3e9d0", 0.5)
    chill = g.random()
    hood = cold and chill < 0.32
    furcap = cold and 0.32 <= chill < 0.55 and style != "wrapped"
    veil = hot and not wet and g.random() < 0.35
    covered = hood or veil or style == "wrapped"
    hr = np.random.Generator(np.random.PCG64(int(key) % (1 << 63)))
    gh, plan = g, None                                            # (what dress settles draws on its own chance)
    if dress is not None:
        if style == "long" and not covered and not bald:         # (draw what the undressed drawing would, so that
            g.normal(0, 0.5)                                      # the face that follows is the same)
        if not (hot and wet):
            g.choice(3, p=(0.55, 0.3, 0.15))
        gh = rng.generator(seed, "portraits.dress", 0, int(key))
        plan = _plan(dress, sex, notable, young, f["curl"], gh)
        cloth, trim = plan["cloth"], plan["trim"]
        hat = plan["head"]
        if hat == "wound cloth":
            style = "wrapped"
        elif style == "wrapped" or plan["style"]:
            style = plan["style"] or ("short" if male else "bun")
        if young > 0.5 and style in ("wrapped", "topknot", "locs"):
            style = "short"
        hood, furcap, veil = hat == "hood", hat == "fur hat" and style != "wrapped", hat == "headcloth"
        bald = bald and style != "wrapped"
        fringe = style in ("bob", "long", "tail", "short", "braids") and f["curl"] < 0.55 and gh.random() < 0.32
        covered = hood or veil or style == "wrapped"

    out = []
    tint = "#c9d6e2" if cold else "#ead3a8" if hot and not wet else "#bcd1b4" if wet else "#d9d3c3"
    out.append(f'<rect width="{W}" height="{H}" fill="{tint}"/>')
    out.append(_oval(100, 105, 96, 100, "#ffffff", ' opacity="0.22"'))

    figure = len(out)                                             # a child is drawn smaller within the card
    # ── behind the head ──
    side = wide + 9
    if not covered and not bald:
        if style == "long":
            low = 214 + float(np.clip(gh.normal(0, 0.5), -1, 1)) * 10
            wave = 6 * f["curl"] + 1
            out.append(_path(["M", 100, top - 9, "C", 100 + side + 12, top - 6, 100 + side + 4, 130, 100 + side + wave, low,
                              "Q", 100, low + 14, 100 - side - wave, low, "C", 100 - side - 4, 130, 100 - side - 12, top - 6,
                              100, top - 9, "Z"], hair))
        elif style == "bob":
            out.append(_path(["M", 100, top - 9, "C", 100 + side + 10, top - 6, 100 + side + 8, 120, 100 + side + 3, chin - 14,
                              "Q", 100, chin + 8, 100 - side - 3, chin - 14, "C", 100 - side - 8, 120, 100 - side - 10, top - 6,
                              100, top - 9, "Z"], hair))
        elif style == "round":
            r = side + 6 + 14 * (f["curl"] - 0.5)
            out.append(_oval(100, top + 36, r, r * 0.96, hair))
            out.append(_curls(hr, _arc(100, top + 36, r, r * 0.96, -25, 205, 38), 6.0, hair, hairlight))
        elif style == "locs":
            for k, (x, y) in enumerate(_arc(100, top + 28, wide + 2, 34, 0, 180, 17)):
                end = 176 + hr.uniform(-14, 30)
                out.append(_path(["M", x, y, "Q", x + (x - 100) * 0.32, (y + end) / 2, x + (x - 100) * 0.2 + hr.uniform(-4, 4), end],
                                 "none", hair, 7.5))
        elif style == "tail":
            out.append(_path(["M", 100 + wide - 8, top + 20, "C", 100 + wide + 40, top + 30, 100 + wide + 20, 160,
                              100 + wide + 30, 196, "C", 100 + wide + 4, 170, 100 + wide + 12, 110, 100 + wide - 14, 80, "Z"], hair))
    if "mane" in marks:                                      # a ruff of hair standing out all round the face
        for out_by, size_of in ((20, 11.0), (9, 9.0)):
            out.append(_curls(hr, _arc(100, cy - 2, wide + out_by, chin - cy + out_by - 4, -50, 230, 30), size_of, hair, hairlight))
    drape = _mix(cloth, "#f1e7cf", 0.35)
    if hood:
        out.append(_path(["M", 100, top - 24, "C", 100 + wide + 36, top - 22, 100 + wide + 34, 140, 100 + wide + 30, 214,
                          "L", 100 - wide - 30, 214, "C", 100 - wide - 34, 140, 100 - wide - 36, top - 22, 100, top - 24, "Z"],
                         _mix(cloth, "#000000", 0.42)))
    if veil:
        low, flare = (192, 14) if male else (222, 30)
        out.append(_path(["M", 100, top - 13, "C", 100 + side + 14, top - 7, 100 + side + 10, 150, 100 + side + flare - 4, low,
                          "Q", 100, low + 20, 100 - side - flare + 4, low,
                          "C", 100 - side - 10, 150, 100 - side - 14, top - 7, 100, top - 13, "Z"], _mix(drape, "#000000", 0.22)))

    # ── neck and shoulders ──
    neck = jaw * (0.52 + (0.14 if male else 0) + (0.14 if stout else -0.1 if slender else 0.24 if burly else 0)) - 5 * young
    broad = 74 + (10 if male else 0) + (12 if stout else -8 if slender else 20 if burly else 0) - 22 * young - 12 * (f["build"] - 0.5)
    out.append(_path(["M", 100 - neck, 140, "L", 100 - neck - 3, 205, "L", 100 + neck + 3, 205, "L", 100 + neck, 140, "Z"], shade))
    bare = hot and wet if plan is None else plan["bare"]
    garment = None
    if bare:
        out.append(_path(["M", 100 - broad, 240, "C", 100 - broad + 4, 205, 100 - neck - 14, 202, 100 - neck - 3, 192,
                          "Q", 100, 208, 100 + neck + 3, 192, "C", 100 + neck + 14, 202, 100 + broad - 4, 205, 100 + broad, 240, "Z"], skin))
        garment = ["M", 100 - broad + 6, 240, "L", 100 - broad + 14, 224, "Q", 100, 238, 100 + broad - 14, 224,
                   "L", 100 + broad - 6, 240, "Z"]
        out.append(_path(garment, cloth))
        for k, (x, y) in enumerate(_arc(100, 188, neck + 14, 24, 200, 340, 11)):
            out.append(_oval(x, y, 3.4, 3.4, trim if k % 2 else "#e9dcb8"))
    else:
        garment = ["M", 100 - broad, 240, "C", 100 - broad + 6, 200, 100 - neck - 18, 196, 100 - neck - 4, 188,
                   "Q", 100, 214, 100 + neck + 4, 188, "C", 100 + neck + 18, 196, 100 + broad - 6, 200, 100 + broad, 240, "Z"]
        neckline = int(necklines[int(gh.choice(3, p=(0.55, 0.3, 0.15)))])
        if plan is not None:
            neckline = plan["neckline"]
        if neckline == 6:                                       # wrapped over one shoulder, the other bare
            out.append(_path(["M", 100 - broad, 240, "C", 100 - broad + 4, 205, 100 - neck - 14, 202, 100 - neck - 3, 192,
                              "Q", 100, 208, 100 + neck + 3, 192, "C", 100 + neck + 14, 202, 100 + broad - 4, 205,
                              100 + broad, 240, "Z"], skin))
            garment = ["M", 100 - broad, 240, "C", 100 - broad + 5, 204, 100 - neck - 18, 194, 100 - neck - 4, 188,
                       "C", 100 - neck + 8, 200, 100 + 10, 214, 100 + broad - 12, 240, "Z"]
        out.append(_path(garment, cloth))
        if neckline == 0 or neckline == 8:
            out.append(_path(["M", 100 - neck - 4, 188, "Q", 100, 214, 100 + neck + 4, 188], "none", trim, 6))
        elif neckline == 1:
            out.append(_path(["M", 100 - neck - 4, 188, "L", 100 + 6, 240], "none", trim, 7))
            out.append(_path(["M", 100 + neck + 4, 188, "L", 100 - 4, 222], "none", trim, 7))
        elif neckline == 2:
            out.append(_path(["M", 100 - neck - 6, 189, "L", 100, 214, "L", 100 + neck + 6, 189], "none", trim, 5))
            out.append(_oval(100, 218, 5, 5, "#c9a84a"))
        elif neckline == 3:                                     # a high collar
            out.append(_path(["M", 100 - neck - 5, 180, "Q", 100, 194, 100 + neck + 5, 180, "L", 100 + neck + 9, 197,
                              "Q", 100, 214, 100 - neck - 9, 197, "Z"], trim))
            out.append(_path(["M", 100, 206, "L", 100, 240], "none", _mix(cloth, "#000000", 0.35), 2))
        elif neckline == 4:                                     # a cloak pinned at one shoulder
            pin = 1 if c.random() < 0.5 else -1
            out.append(_path(["M", 100 - pin * (neck + 8), 191, "C", 100, 214, 100 + pin * 20, 214, 100 + pin * (neck + 20), 197,
                              "C", 100 + pin * (broad - 6), 206, 100 + pin * broad, 220, 100 + pin * broad, 240,
                              "L", 100 - pin * broad, 240, "C", 100 - pin * (broad - 4), 205, 100 - pin * (neck + 24), 196,
                              100 - pin * (neck + 8), 191, "Z"], trim))
            out.append(_path(["M", 100 + pin * (neck + 14), 204, "Q", 100 - pin * 10, 232, 100 - pin * (broad - 18), 240],
                             "none", _mix(trim, "#000000", 0.3), 1.6))
            out.append(_oval(100 + pin * (neck + 15), 203, 6.5, 6.5, "#c9a84a", ' stroke="#6d571f" stroke-width="1.5"'))
        elif neckline == 6:
            out.append(_path(["M", 100 - neck - 4, 188, "C", 100 - neck + 8, 200, 100 + 10, 214, 100 + broad - 12, 240],
                             "none", trim, 5))
        elif neckline == 7:                                     # a broad cloth over the shoulders
            out.append(_path(["M", 100 - neck - 4, 188, "Q", 100, 210, 100 + neck + 4, 188], "none", trim, 5))
            out.append(_mirror([_path(["M", 100 + neck + 20, 197, "Q", 100 + broad - 10, 212, 100 + broad - 4, 240],
                                      "none", _mix(cloth, "#000000", 0.3), 1.4)]))
        else:                                                   # laced at the front
            out.append(_path(["M", 100 - neck - 4, 189, "Q", 100, 214, 100 + neck + 4, 189], "none", trim, 4))
            out.append(_path(["M", 100 - 5, 207, "l", 10, 8, "l", -10, 8, "l", 10, 8, "l", -10, 8, "M", 105, 207, "l", -10, 8,
                              "l", 10, 8, "l", -10, 8, "l", 10, 8], "none", trim, 1.6))
        if cold if plan is None else plan["fur"]:
            out.append(_curls(hr, _arc(100, 184, neck + 20, 22, 192, 348, 15), 8.0, _mix(trim, "#efe6d4", 0.6), "#ffffff"))
    if plan is not None:
        out.append(_attire(plan, garment, bare, neck, broad, arms if notable else None, sign if notable else None,
                           _uid(key, seed, culture, sex, age, notable, sorted((k, str(v)) for k, v in dress.items()))))

    # ── ears ──
    ex, ey = 100 + wide - 2, cy + 6
    big = 1.0 + j(0.18) + (0.12 if stout else 0) + 0.18 * old
    pointed = slender or "long_ears" in marks or "pointed_ears" in marks
    if pointed:
        tip = 24 + j(8)
        tip = 46 + (tip - 24) if "long_ears" in marks else 13 if "pointed_ears" in marks else tip
        ear = [_path(["M", ex - 2, ey - 8, "C", ex + 10, ey - 14, ex + 14, ey - 26, ex + 12 + tip * 0.45, ey - 22 - tip * 0.6,
                      "C", ex + 18, ey - 4, ex + 14, ey + 12, ex - 2, ey + 14, "Z"], skin, shade, 1.2),
               _path(["M", ex + 3, ey + 5, "Q", ex + 8, ey - 6, ex + 11, ey - 16], "none", deep, 1.4)]
    else:
        ear = [_oval(ex + 4, ey, 9 * big, 15 * big, skin, f' stroke="{shade}" stroke-width="1.2"'),
               _path(["M", ex + 3, ey - 7 * big, "Q", ex + 11 * big, ey - 4, ex + 5, ey + 6 * big], "none", deep, 1.3)]
    ring = g.random() < (0.5 if sex == "f" else 0.2)
    if plan is not None and young < 0.5 and plan["ornament"] == "earrings":
        ear.append(_oval(ex + 4, (ey + 17 * big if not slender else ey + 13) + 3, 3.6, 4.2, "none",
                         f' stroke="{plan["metal"]}" stroke-width="1.8"'))
    elif plan is None and ring and young < 0.5:
        ear.append(_oval(ex + 4, ey + 17 * big if not slender else ey + 13, 2.8, 2.8, "#d3b04c"))
    if not (hood or veil or furcap):
        out.append(_mirror(ear))

    # ── face ──
    out.append(_path(head, skin, shade, 1.2))
    out.append(_mirror([_path(["M", 100 + wide * 0.96, cy - 20, "C", 100 + wide * 0.95, cy + 20, 100 + jaw * 0.9, chin - 28,
                               100 + chinw * 0.8, chin - 4, "C", 100 + jaw * 0.7, chin - 26, 100 + wide * 0.74, cy + 18,
                               100 + wide * 0.96, cy - 20, "Z"], shade, more=' opacity="0.35"')]))
    out.append(_oval(100, top + 26, wide * 0.5, 14, shine, ' opacity="0.45"'))
    blush = _mix(skin, "#c4544c", 0.5) if hue is None else _mix(skin, HUE_SKIN[hue[0]][2], 0.4 * min(hue[1] * 1.15, 1.0))
    out.append(_mirror([_oval(100 + wide * 0.55, cy + 30, 10, 7, blush, f' opacity="{_n((0.18 + 0.2 * young) * (1 - 0.7 * dark))}"')]))

    # eyes
    kinds = np.array([0.3, 0.18, 0.14, 0.16, 0.11, 0.11])
    e_wide, e_high, e_tilt, lid = EYE_SHAPES[list(EYE_SHAPES)[int(g.choice(len(EYE_SHAPES), p=kinds / kinds.sum()))]]
    eyey = cy + 5 + j(3.5)
    apart = 21 + 4 * f["face"] + j(4) + (1 if stout else 0)
    ew = (10.5 + j(1.5) + (1.5 if slender else -1 if stout else 0) + 0.5 * young) * e_wide
    eh = (6.0 + j(0.9) + 1.6 * young - 1.2 * old - 1.4 * f["fold"] + (0.5 if not male else -0.4)) * e_high
    tilt = 1.0 + 2.0 * f["fold"] + j(1.6) + (1.0 if slender else 0) + e_tilt
    x = 100 + apart
    lens = ["M", x - ew, eyey + tilt * 0.4, "Q", x - 1, eyey - eh * 1.45, x + ew, eyey - tilt, "Q", x + 1, eyey + eh * 1.05,
            x - ew, eyey + tilt * 0.4, "Z"]
    one = [_path(lens, _mix("#f4efe8", skin, 0.04 + 0.12 * dark)),
           _oval(x - 0.5, eyey - 0.6, eh * 0.84 + 0.5, eh * 0.84 + 0.2, eye),
           _oval(x - 0.5, eyey - 0.6, eh * (0.13 if "slit_eyes" in marks else 0.38),
                 eh * (0.82 if "slit_eyes" in marks else 0.38), "#0d0806"),
           _oval(x + 1.2, eyey - 2.4, 1.3, 1.3, "#ffffff"),
           _path(["M", x - ew - 1, eyey + tilt * 0.4, "Q", x - 1, eyey - eh * 1.55, x + ew + 1.5, eyey - tilt - 0.5],
                 "none", line, 2.4 if not male else 1.8),
           _path(["M", x - ew + 2, eyey + 2.5, "Q", x, eyey + eh * 1.0, x + ew - 2, eyey], "none", shade, 1.0)]
    if f["fold"] > 0.5:
        one.append(_path(["M", x - ew - 2, eyey + tilt * 0.4 + 1, "Q", x - 2, eyey - eh * 1.75, x + ew + 1, eyey - tilt - 2.5],
                         "none", shade, 1.0 + 1.6 * (f["fold"] - 0.5)))
    else:
        one.append(_path(["M", x - ew + 1, eyey - eh * 0.9, "Q", x, eyey - eh * 2.0, x + ew, eyey - tilt - eh * 0.7], "none", shade, 1.3))
    if lid > 0:                                                  # a lid that comes down over the top of the eye
        one.insert(4, _path(["M", x - ew - 0.5, eyey + tilt * 0.4, "Q", x - 1, eyey - eh * 1.6, x + ew + 0.5, eyey - tilt,
                             "Q", x, eyey - eh * (1.15 - 1.9 * lid), x - ew - 0.5, eyey + tilt * 0.4, "Z"], skin))
        one.append(_path(["M", x - ew, eyey + tilt * 0.4, "Q", x, eyey - eh * (1.15 - 1.9 * lid), x + ew, eyey - tilt], "none", line, 1.5))
    if g.random() < 0.22 and young == 0:                          # shadows under the eyes
        one.append(_path(["M", x - ew + 2, eyey + eh + 2, "Q", x, eyey + eh + 5.5, x + ew - 2, eyey + eh], "none", shade, 1.2))
    if old > 0.3:
        one.append(_path(["M", x - ew + 3, eyey + eh + 3, "Q", x + 1, eyey + eh + 7, x + ew - 1, eyey + eh + 1],
                         "none", deep, 1.0, f' opacity="{_n(old * 0.8)}"'))
        one.append(_path(["M", x + ew + 4, eyey - 3, "l", 6, -3, "M", x + ew + 4, eyey + 2, "l", 6, 2], "none", deep, 0.9,
                         f' opacity="{_n(old)}"'))
    out.append(_mirror(one))

    # brows
    by = eyey - 13.5 - j(3.2) + (2.5 if stout else -1.5 if slender else 0) + (1.5 if male else -0.5)
    lift, arch = j(4.0), 3.5 + j(2.0) + (-1.5 if male else 1)
    thick = max((3.8 if male else 2.2) + j(1.5) + (1.6 if stout else -0.6 if slender else 1.4 if burly else 0) - 0.8 * young, 1.2)
    bend = int(g.choice(3, p=(0.45, 0.4, 0.15)))                  # rounded, level, or peaked
    start, end = (x - ew - 1, by + lift * 0.5), (x + ew + 3, by + 2 - lift * 0.5)
    if bend == 0:
        brow = ["M", *start, "Q", x, by - arch, *end]
    elif bend == 1:
        brow = ["M", *start, "Q", x, by - arch * 0.2 + 0.5, *end]
    else:
        brow = ["M", *start, "Q", x, by - arch * 0.55, x + 5, by - arch * 0.5, "Q", x + 9, by - arch * 0.35, *end]
    out.append(_mirror([_path(brow, "none", _mix(hair, "#2a1a12", 0.25), thick)]))

    # nose
    nw = max(7 + 9.5 * f["nose"] + j(2.4) + (3.5 if stout else -2 if slender else 0) - 2.5 * young, 6)
    base = cy + 37 + j(6) - 6 * young + 2 * (1 - f["nose"])
    ridge = 0.25 + 0.75 * f["bridge"]
    hook = j(3.2)
    tip = int(g.integers(3))                                      # round, pointed or upturned
    out.append(_path(["M", 104, eyey - 1, "Q", 103 + hook, (eyey + base) / 2, 105 + nw * 0.35, base - 7], "none", shade, 1.0 + 1.4 * ridge,
                     f' opacity="{_n(0.35 + 0.55 * ridge)}"'))
    out.append(_path(["M", 99, eyey + 2, "Q", 98.5, (eyey + base) / 2, 99.5, base - 8], "none", shine, 2.0 + 1.5 * ridge,
                     f' opacity="{_n(0.2 + 0.4 * dark)}"'))
    out.append(_oval(100, base - 5, nw * 0.5, 5, shine, f' opacity="{_n(0.45 + 0.3 * dark)}"'))
    out.append(_mirror([_path(["M", 100 + nw * 0.48, base - 8, "C", 100 + nw + 2, base - 6, 100 + nw + 1, base + 3, 100 + nw * 0.45, base + 1],
                              "none", deep, 1.4),
                        _oval(100 + nw * 0.45, base + 0.6, 1.6 + 1.2 * f["nose"], 1.3, deep)]))
    if tip == 0:
        out.append(_path(["M", 100 - nw * 0.25, base + 1.5, "Q", 100, base + 4.5, 100 + nw * 0.25, base + 1.5], "none", deep, 1.2))
    elif tip == 1:
        out.append(_path(["M", 100 - nw * 0.3, base + 1, "L", 100, base + 5, "L", 100 + nw * 0.3, base + 1], "none", deep, 1.1))
    else:
        out.append(_path(["M", 100 - nw * 0.32, base + 2.5, "Q", 100, base, 100 + nw * 0.32, base + 2.5], "none", deep, 1.3))
        out.append(_oval(100, base - 5.5, 3.2, 2.6, shine, ' opacity="0.7"'))

    # mouth
    my = min(base + 16 + j(3.5) - 2 * young, chin - 17 + 3 * young)
    mw = 15 + 5 * f["lips"] + j(5) + 0.3 * nw - 4 * young
    peak = 0.55 + j(0.4)                                          # the dip in the upper lip
    full = 2.4 + 6.2 * f["lips"] + j(1.2) - 2.0 * old + (0.6 if not male else -0.6)
    full = max(full, 1.5)
    mood = j(3.2)
    out.append(_path(["M", 100 - mw, my - mood, "C", 100 - mw * 0.5, my - full * 0.9, 100 - 4, my - full, 100, my - full * peak,
                      "C", 100 + 4, my - full, 100 + mw * 0.5, my - full * 0.9, 100 + mw, my - mood,
                      "Q", 100, my + 2, 100 - mw, my - mood, "Z"], _mix(lipc, "#3a1418", 0.14)))
    out.append(_path(["M", 100 - mw, my - mood, "Q", 100, my + 2, 100 + mw, my - mood, "Q", 100 + mw * 0.4, my + full * 1.45,
                      100, my + full * 1.45, "Q", 100 - mw * 0.4, my + full * 1.45, 100 - mw, my - mood, "Z"], lipc))
    out.append(_path(["M", 100 - mw, my - mood, "Q", 100, my + 2.2, 100 + mw, my - mood], "none", deep, 1.3))
    out.append(_path(["M", 100 - 6, my + full * 1.45 + 5, "Q", 100, my + full * 1.45 + 8, 100 + 6, my + full * 1.45 + 5], "none", shade, 1.2))

    if old > 0.05:
        fade = f' opacity="{_n(old * 0.85)}"'
        out.append(_mirror([_path(["M", 100 + nw + 4, base - 5, "Q", 100 + mw + 7, base + 7, 100 + mw + 4, my + 6], "none", deep, 1.2, fade),
                            _path(["M", 100 + 6, top + 33, "Q", 100 + 18, top + 31, 100 + 30, top + 35], "none", deep, 1.0, fade),
                            _path(["M", 100 + 4, top + 41, "Q", 100 + 16, top + 39, 100 + 24, top + 42], "none", deep, 0.9, fade)]))
    if young < 0.3 and g.random() < 0.25 and f["skin"] < 0.35 and f["red"] > 0.5:
        for _ in range(26):
            out.append(_oval(100 + g.normal(0, wide * 0.4), cy + 27 + g.normal(0, 6), 1.1, 1.0, shade, ' opacity="0.8"'))

    # small marks of one's own
    if young == 0 and g.random() < 0.3:                           # cheekbones
        out.append(_mirror([_path(["M", 100 + wide * 0.86, cy + 20, "Q", 100 + wide * 0.62, cy + 33, 100 + wide * 0.42, cy + 40],
                                  "none", shade, 2.2, ' opacity="0.7"')]))
    if g.random() < 0.14:
        out.append(_oval(100 + (1 if g.random() < 0.5 else -1) * g.uniform(12, wide * 0.7), g.uniform(cy + 20, chin - 14), 1.6, 1.6, deep))
    if g.random() < 0.1:                                          # dimples
        out.append(_mirror([_path(["M", 100 + mw + 5, my - 4, "q", 3, 4, 0, 8], "none", deep, 1.1, ' opacity="0.7"')]))
    if male and young == 0 and g.random() < 0.14:                 # a cleft chin
        out.append(_path(["M", 100, chin - 9, "l", 0, 5], "none", deep, 1.4, ' opacity="0.7"'))

    # scars
    for n in range(int(scars)):
        sx = 100 + (-1 if g.random() < 0.5 else 1) * g.uniform(14, wide - 12)
        sy = g.uniform(top + 28, chin - 34)
        out.append(_path(["M", sx - 7, sy - 8, "L", sx + 5, sy + 11], "none", _mix(skin, "#e8aa9c", 0.6), 2.4))
        out.append(_path(["M", sx - 6, sy - 1, "l", 7, -3, "M", sx - 2, sy + 6, "l", 7, -3], "none", deep, 0.8))

    if plan is not None and plan["paint"]:
        out.append(_paint(plan["paint"], plan["paint_colour"], x, eyey, ew, eh, tilt, cy, by))

    # ── hair in front, and headgear ──
    hl = top + 17 + j(6) - 2 * young + (10 * old if male else 0)           # hairline
    crown, swell = top - 9 - volume * (0.3 if style == "cropped" else 1.0), 7 + volume * 0.7
    cap = ["M", 100 - wide - 3, cy - 6, "C", 100 - wide - swell, top + 6, 100 - wide * 0.62, crown, 100, crown,
           "C", 100 + wide * 0.62, crown, 100 + wide + swell, top + 6, 100 + wide + 3, cy - 6,
           "C", 100 + wide - 5, cy - 26, 100 + wide * 0.72, hl + 4, 100 + wide * 0.4, hl,
           "Q", 100, hl - 6 + j(5), 100 - wide * 0.4, hl,
           "C", 100 - wide * 0.72, hl + 4, 100 - wide + 5, cy - 26, 100 - wide - 3, cy - 6, "Z"]
    curly = f["curl"] > 0.55
    wavy = 0.28 < f["curl"] <= 0.55
    if veil:
        low, flare = (196, 16) if male else (232, 32)
        out.append(_path(_frame(top - 15, wide, low, flare, (hl - 1, wide - 3, cy + 2), low - (2 if male else 8),
                                neck + (15 if male else 9)), drape, _mix(cloth, "#000000", 0.2), 1.0))
        fold = _mix(drape, "#000000", 0.2)
        out.append(_mirror([_path(["M", 100 + wide + 5, cy - 18, "C", 100 + wide + 14, cy + 22, 100 + wide + 3, cy + 52,
                                   100 + wide + flare * 0.6, low - 8], "none", fold, 1.8),
                            _path(["M", 100 + wide - 1, cy + 30, "Q", 100 + wide + 4, cy + 56, 100 + neck + 22, low - 6],
                                  "none", fold, 1.2)]))
        brow_line = ["M", 100 - wide - 1, cy - 24, "C", 100 - wide * 0.7, hl - 13, 100 + wide * 0.7, hl - 13, 100 + wide + 1, cy - 24]
        if male:                                                  # a cord holds the cloth
            out.append(_path(brow_line, "none", _mix(trim, "#000000", 0.35), 5.5))
            out.append(_path(brow_line, "none", trim, 1.8, ' stroke-dasharray="5 4"'))
        else:
            out.append(_path(["M", 100 - wide + 4, cy - 14, "C", 100 - wide * 0.75, hl - 8, 100 + wide * 0.75, hl - 8,
                              100 + wide - 4, cy - 14], "none", trim, 3.2))
    elif hood:
        fur = _mix(cloth, "#e8ddc8", 0.72)
        mid, at, half = cy + 8, top + 8, wide - 1
        out.append(_path(_frame(top - 24, wide + 17, 214, 12, (at, half, mid), 206, 9), cloth, _mix(cloth, "#000000", 0.3), 1.2))
        out.append(_mirror([_path(["M", 100 + 12, top - 19, "C", 100 + wide + 12, top - 6, 100 + wide + 20, cy + 24,
                                   100 + wide + 12, 196], "none", _mix(cloth, "#000000", 0.25), 1.8)]))
        edge = (_bezier((100, at), (121, at), (100 + half - 1, mid - 34), (100 + half, mid), 24)
                + _bezier((100 + half, mid), (100 + half, mid + 34), (100 + half - 8, 182), (109, 206), 24))
        roll = ["M", 100, at, "C", 121, at, 100 + half - 1, mid - 34, 100 + half, mid, "C", 100 + half, mid + 34, 100 + half - 8, 182, 109, 206]
        out.append(_mirror([_path(roll, "none", _mix(fur, "#3a2a1c", 0.12), 9)]))
        for flip in ("", f' transform="matrix(-1 0 0 1 {W} 0)"'):
            out.append(f"<g{flip}>{_fur(hr, edge, fur, 6.5)}</g>")
        out.append(_oval(100, 208, 5.5, 5.5, "#8a6a3a", ' stroke="#4d3a1c" stroke-width="1.5"'))
    elif furcap:
        fur = ("#5a4632", "#8d7a63", "#cfc3ab", "#3b332c")[int(wardrobe[0]) % 4]
        brim = hl + 8
        out.append(_path(["M", 100 - wide - 4, brim, "C", 100 - wide - 9, top - 34, 100 + wide + 9, top - 34, 100 + wide + 4, brim,
                          "Q", 100, brim - 11, 100 - wide - 4, brim, "Z"], cloth))
        out.append(_path(["M", 100, top - 19, "Q", 103, top - 6, 100, brim - 8], "none", trim, 3))
        flaps = [_path(["M", 100 + wide - 7, brim - 5, "C", 100 + wide + 13, brim - 3, 100 + wide + 16, cy + 4, 100 + wide + 10, cy + 30,
                        "Q", 100 + wide + 6, cy + 38, 100 + wide + 2, cy + 29, "C", 100 + wide - 4, cy + 12, 100 + wide - 7, cy - 8,
                        100 + wide - 7, brim - 5, "Z"], cloth, _mix(cloth, "#000000", 0.3), 1.2),
                 _path(["M", 100 + wide - 5, brim + 2, "C", 100 + wide - 5, cy - 8, 100 + wide - 2, cy + 12, 100 + wide + 4, cy + 29],
                       "none", fur, 4.5)]
        out.append(_mirror(flaps))
        band = _bezier((100 - wide - 3, brim - 2), (100 - wide * 0.4, brim - 13), (100 + wide * 0.4, brim - 13), (100 + wide + 3, brim - 2), 40)
        out.append(_path(["M", 100 - wide - 3, brim - 2, "C", 100 - wide * 0.4, brim - 13, 100 + wide * 0.4, brim - 13,
                          100 + wide + 3, brim - 2], "none", fur, 15))
        out.append(_fur(hr, band, fur, 7.5))
    elif style == "wrapped":
        # cloth wound round the head: folds that cross at the front, and a knot or a hanging end
        turn = 1 if gh.random() < 0.5 else -1
        high = float(gh.uniform(24, 42))
        low = hl + 15
        dim, lift_c = _mix(cloth, "#000000", 0.24), _mix(cloth, "#ffffff", 0.16)
        X = lambda v: 100 + turn * v
        if gh.random() < 0.45:                                    # an end left hanging
            out.append(_path(["M", X(wide - 2), low - 14, "C", X(wide + 20), low - 4, X(wide + 14), cy + 34, X(wide + 24), cy + 70,
                              "L", X(wide + 7), cy + 72, "C", X(wide + 4), cy + 36, X(wide + 5), cy + 4, X(wide - 8), low, "Z"],
                             cloth, dim, 1.2))
            out.append(_path(["M", X(wide + 8), cy + 62, "L", X(wide + 22), cy + 60], "none", trim, 3))
        out.append(_path(["M", X(-wide - 4), low, "C", X(-wide - 17), top - 4, X(-wide * 0.55), top - high, X(6), top - high + 1,
                          "C", X(wide * 0.75), top - high + 3, X(wide + 15), top - 2, X(wide + 4), low,
                          "C", X(wide * 0.55), hl - 7, X(-wide * 0.55), hl - 7, X(-wide - 4), low, "Z"], cloth, dim, 1.2))
        out.append(_path(["M", X(-wide - 6), low - 10, "C", X(-wide * 0.5), hl - 18, X(0), top - high * 0.55, X(wide * 0.62), top - high * 0.62,
                          "C", X(wide * 0.8), top - high * 0.42, X(wide * 0.86), top - high * 0.28, X(wide * 0.9), top - high * 0.2,
                          "C", X(10), top - 8, X(-wide * 0.45), hl - 6, X(-wide - 3), low - 2, "Z"], lift_c))
        out.append(_path(["M", X(wide + 5), low - 8, "C", X(wide * 0.45), hl - 14, X(-8), top - 8, X(-wide * 0.7), top - high * 0.5,
                          "C", X(-wide * 0.9), top - high * 0.28, X(-wide * 0.95), top - 4, X(-wide - 4), top + 1,
                          "C", X(-18), top + 1, X(wide * 0.45), hl - 7, X(wide + 3), low, "Z"], dim, more=' opacity="0.65"'))
        out.append(_path(["M", X(-wide - 6), low - 10, "C", X(-wide * 0.5), hl - 18, X(0), top - high * 0.55, X(wide * 0.62), top - high * 0.62],
                         "none", dim, 1.6))
        out.append(_path(["M", X(wide + 5), low - 8, "C", X(wide * 0.45), hl - 14, X(-8), top - 8, X(-wide * 0.7), top - high * 0.5],
                         "none", trim, 2.2))
        out.append(_path(["M", X(-wide - 4), low, "C", X(-wide * 0.55), hl - 7, X(wide * 0.55), hl - 7, X(wide + 4), low], "none", trim, 3))
        if gh.random() < 0.4:                                     # a twisted knot on top, to one side
            kx, ky = X(float(gh.uniform(10, 26))), top - high + 5
            out.append(_path(["M", kx - 13, ky + 6, "C", kx - 12, ky - 9, kx + 3, ky - 16, kx + 13, ky - 8,
                              "C", kx + 7, ky - 7, kx + 12, ky + 1, kx + 13, ky + 7, "Q", kx, ky + 2, kx - 13, ky + 6, "Z"], cloth, dim, 1.3))
            out.append(_path(["M", kx - 8, ky + 2, "Q", kx - 4, ky - 8, kx + 8, ky - 9], "none", lift_c, 1.8))
    elif bald:
        out.append(_mirror([_path(["M", 100 + wide - 1, cy - 28, "C", 100 + wide + 8, cy - 16, 100 + wide + 5, cy, 100 + wide - 1, cy + 2,
                                   "C", 100 + wide - 7, cy - 10, 100 + wide - 8, cy - 22, 100 + wide - 1, cy - 28, "Z"], hair)]))
    elif style == "shaved":
        out.append(_path(["M", 100 - wide + 1, cy - 12, "C", 100 - wide, top + 24, 100 - wide * 0.72, top + 1, 100, top + 1,
                          "C", 100 + wide * 0.72, top + 1, 100 + wide, top + 24, 100 + wide - 1, cy - 12,
                          "C", 100 + wide - 6, cy - 30, 100 + wide * 0.7, hl + 3, 100 + wide * 0.4, hl,
                          "Q", 100, hl - 5, 100 - wide * 0.4, hl,
                          "C", 100 - wide * 0.7, hl + 3, 100 - wide + 6, cy - 30, 100 - wide + 1, cy - 12, "Z"], hair, more=' opacity="0.45"'))
    elif style == "cornrows":
        out.append(_path(cap, hair))
        parting = _mix(skin, hair, 0.35)
        for k in np.linspace(-0.82, 0.82, 8):
            root = (100 + k * wide, hl - 4 + abs(k) ** 2.2 * (cy - 24 - hl))
            out.append(_path(["M", *root, "Q", 100 + k * wide * 0.95, (root[1] + crown) / 2 - 2, 100 + k * wide * 0.45, crown + 3 + abs(k) * 5],
                             "none", parting, 1.4))
        for sx in (-1, 1):
            for k in range(2):
                out.append(_path(["M", 100 + sx * (wide - 1), cy - 24 + k * 8, "q", sx * (11 + k * 4), 24, sx * (6 + k * 6), 56 + hr.uniform(-6, 18)],
                                 "none", hair, 5))
    elif style == "parted":
        side_part = float(gh.choice((-0.35, 0.0, 0.35))) * wide
        out.append(_path(["M", 100 - wide - 3, cy - 4, "C", 100 - wide - swell - 2, top + 4, 100 - wide * 0.6, crown - 2, 100 + side_part, crown + 3,
                          "C", 100 + wide * 0.6, crown - 2, 100 + wide + swell + 2, top + 4, 100 + wide + 3, cy - 4,
                          "C", 100 + wide - 6, cy - 28, 100 + wide * 0.75, hl + 5, 100 + side_part, hl - 6,
                          "C", 100 - wide * 0.75, hl + 5, 100 - wide + 6, cy - 28, 100 - wide - 3, cy - 4, "Z"], hair))
        out.append(_path(["M", 100 + side_part, crown + 4, "L", 100 + side_part, hl - 5], "none", hairlight, 1.2))
        for sx in (-1, 1):
            for k in (0.3, 0.55, 0.8):
                out.append(_path(["M", 100 + side_part, crown + 5 + k * 9, "Q", 100 + sx * wide * k, top - 2 + k * 6,
                                  100 + sx * (wide - 3 + 5 * k), cy - 40 + 28 * k], "none", hairlight, 0.9, ' opacity="0.8"'))
    elif style == "locs":
        out.append(_path(cap, hair))
        for x, y in _arc(100, hl + 8, wide * 0.8, hl - top + 12, 15, 165, 11):
            out.append(_path(["M", 100 + (x - 100) * 0.25, top - 7, "Q", x, y - 12, x + (x - 100) * 0.28, y + 6], "none", hairlight, 1.1))
        for sx in (-1, 1):
            for k in range(3):
                out.append(_path(["M", 100 + sx * (wide - 4 - k), cy - 34 + k * 5, "q", sx * (8 + k * 4), 30, sx * (5 + k * 5), 70 + hr.uniform(-8, 16)],
                                 "none", hair, 7))
    else:
        if style in ("bun", "topknot"):
            by2 = top - 17 if style == "topknot" else top - 11
            r = 13 if style == "topknot" else 21
            out.append(_oval(100, by2, r, r * 0.85, hair))
            if curly:
                out.append(_curls(hr, _arc(100, by2, r, r * 0.8, 0, 360, 14), 4.5, hair, hairlight))
            out.append(_path(["M", 100 - r * 0.8, by2 + r * 0.6, "Q", 100, by2 + r, 100 + r * 0.8, by2 + r * 0.6], "none", trim, 3))
        out.append(_path(cap, hair))
        if style == "swept":
            lean = 1 if gh.random() < 0.5 else -1
            out.append(_path(["M", 100 - lean * wide, cy - 26, "C", 100 - lean * wide * 0.8, top - 20, 100 + lean * wide * 0.7, top - 22,
                              100 + lean * (wide + 2), cy - 24, "C", 100 + lean * wide * 0.4, hl - 6, 100 - lean * wide * 0.2, hl + 12,
                              100 - lean * wide, cy - 26, "Z"], hair))
        if style == "braids":
            for sx in (-1, 1):
                bx = 100 + sx * (wide + 2)
                for k in range(8):
                    y = cy - 8 + k * 15
                    out.append(_oval(bx + sx * k * 1.3, y, 8.5 - k * 0.4, 10, hair, f' stroke="{hairlight}" stroke-width="0.9"'))
                out.append(_oval(bx + sx * 10, cy + 112, 5, 4, trim))
            out.append(_path(["M", 100, top - 8, "L", 100, hl - 3], "none", hairlight, 1.4))
        if curly:
            points = _arc(100, cy - 14, wide + 1, cy - top - 8, 5, 175, 24) + _arc(100, cy - 18, wide - 9, cy - top - 22, 20, 160, 15)
            out.append(_curls(hr, points, 3.2 + 3.0 * (0.8 if style not in ("cropped",) else 0.2), hair, hairlight))
        else:
            out.append(_path(["M", 100 - wide * 0.68, top + 4, "Q", 100 - wide * 0.1, crown - 1, 100 + wide * 0.55, top - 1],
                             "none", hairlight, 5.5, ' opacity="0.28"'))
            if fringe:
                d = ["M", 100 - wide * 0.9, cy - 27, "C", 100 - wide * 0.75, top - 2, 100 + wide * 0.75, top - 2, 100 + wide * 0.9, cy - 27]
                for n in range(1, 10):
                    xx = 100 + wide * 0.9 - n * wide * 0.2
                    d += ["Q", xx + wide * 0.12, hl + 13 + float(hr.uniform(-1, 8)), xx, hl + 7 + float(hr.uniform(-3, 4))]
                out.append(_path(d + ["Z"], hair))
            for k in np.linspace(-0.75, 0.75, 7):
                bend = 9 if wavy else 3
                out.append(_path(["M", 100 + k * wide * 0.4, crown + 4, "q", k * wide * 0.4 + (bend if k > 0 else -bend), 5,
                                  k * wide * 0.52, hl - crown - 7 + abs(k) * 10], "none", hairlight, 0.9, ' opacity="0.8"'))
        if style == "long":
            wave = 7 if f["curl"] > 0.28 else 2
            out.append(_mirror([_path(["M", 100 + wide - 4, cy - 30, "C", 100 + wide + 12, cy, 100 + wide - wave, cy + 40,
                                       100 + wide + 8, cy + 82, "C", 100 + wide + 16, cy + 44, 100 + wide + 14 + wave, cy,
                                       100 + wide + 3, cy - 30, "Z"], hair)]))

    if plan is not None:
        if plan["head"] in ("cap", "brimmed hat", "headband", "circlet", "tall hat", "plumes"):
            out.append(_headgear(plan["head"], wide, top, hl, cy, cloth, trim, plan["pattern_colour"], plan["metal"]))
        if plan["ornament"] == "hair ornaments" and not covered and not bald and young < 0.5:
            for px, py in ((100 - wide * 0.8, top + 18), (100 + wide * 0.82, top + 14), (100 + wide * 0.45, top - 3)):
                out.append(_oval(px, py, 3.2, 3.2, plan["metal"], f' stroke="{_mix(plan["metal"], "#000000", 0.4)}" stroke-width="0.8"'))

    # beard
    beard = male and young == 0 and (g.random() < (0.97 if stout else 0.12 if slender else 0.6))
    if plan is not None and male and young == 0 and not stout and plan["beard"] != "free":
        beard = plan["beard"] != "shaven"
    if beard:
        length = gh.uniform(2, 22) + (34 if stout else 0)
        kind = int(gh.integers(5)) if not stout else 0        # full, chin, moustache, stubble, tuft
        if plan is not None and not stout and plan["beard"] == "full":
            kind, length = 0, float(gh.uniform(14, 30))
        elif plan is not None and not stout and plan["beard"] == "trimmed":
            kind, length = (1, 4, 3)[int(gh.integers(3))], float(gh.uniform(1, 6))
        if kind == 3:
            length = 0.0
            out.append(_path(["M", 100 + wide * 0.9, cy + 24, "C", 100 + jaw * 0.98, chin - 18, 100 + chinw, chin - 1, 100, chin - 1,
                              "C", 100 - chinw, chin - 1, 100 - jaw * 0.98, chin - 18, 100 - wide * 0.9, cy + 24,
                              "C", 100 - wide * 0.55, my + 4, 100 - mw - 6, my - 9, 100, my - full - 5,
                              "C", 100 + mw + 6, my - 9, 100 + wide * 0.55, my + 4, 100 + wide * 0.9, cy + 24, "Z"],
                             hair, more=' opacity="0.3"'))
            for _ in range(150):
                sx, sy = float(hr.uniform(-jaw * 0.82, jaw * 0.82)), float(hr.uniform(cy + 30, chin - 3))
                under = sy > chin - 3 - 20 * (sx / (jaw * 0.82)) ** 2
                if not under and not (abs(sx) < mw + 3 and my - full - 3 < sy < my + full * 1.45 + 3) and not (abs(sx) < nw + 4 and sy < base + 5):
                    out.append(_oval(100 + sx, sy, 0.6, 0.6, hair, ' opacity="0.75"'))
        if kind == 4:
            mt = my + full * 1.45 + 5
            out.append(_path(["M", 100 - 10, mt + 2, "Q", 100, mt - 2, 100 + 10, mt + 2, "C", 100 + 15, chin + 2 + length * 0.4,
                              100 + 7, chin + 3 + length * 0.7, 100, chin + 3 + length * 0.7, "C", 100 - 7, chin + 3 + length * 0.7,
                              100 - 15, chin + 2 + length * 0.4, 100 - 10, mt + 2, "Z"], hair, more=' opacity="0.9"'))
            for k in range(-2, 3):
                out.append(_path(["M", 100 + k * 3.5, mt + 3, "q", k * 0.8, 6, k * 1.4, max(chin - mt + length * 0.6 - 2 - abs(k) * 2, 4)],
                                 "none", hairlight, 0.8))
        if kind in (0, 1):
            mt = my + full * 1.45 + 3
            d = ["M", 100 + wide * 0.93, cy + 8, "C", 100 + jaw * 1.02, chin - 22, 100 + chinw + 12, chin + length * 0.7, 100, chin + length,
                 "C", 100 - chinw - 12, chin + length * 0.7, 100 - jaw * 1.02, chin - 22, 100 - wide * 0.93, cy + 8,
                 "C", 100 - wide * 0.7, my - 4, 100 - mw - 8, my - 10, 100 - mw - 2, my + 1,
                 "Q", 100, mt + 10, 100 + mw + 2, my + 1,
                 "C", 100 + mw + 8, my - 10, 100 + wide * 0.7, my - 4, 100 + wide * 0.93, cy + 8, "Z"]
            if kind == 1:
                d = ["M", 100 + mw + 4, my + 2, "C", 100 + mw + 4, chin + length * 0.4, 100 + 10, chin + length, 100, chin + length,
                     "C", 100 - 10, chin + length, 100 - mw - 4, chin + length * 0.4, 100 - mw - 4, my + 2,
                     "Q", 100, mt + 12, 100 + mw + 4, my + 2, "Z"]
            out.append(_path(d, hair))
            if f["curl"] > 0.55:
                out.append(_curls(hr, _arc(100, chin - 14, jaw * 0.72, 16 + length * 0.7, 190, 350, 16), 4.5, hair, hairlight))
            else:
                for k in range(-3, 4):
                    out.append(_path(["M", 100 + k * 9, chin - 6, "q", k * 0.8, 8, k * 1.4, max(length - 4 - abs(k) * 3, 3)], "none", hairlight, 0.8))
        if kind != 3:
            out.append(_path(["M", 100, my - full - 3, "C", 100 + 8, my - full - 7, 100 + mw, my - full - 2, 100 + mw + 5, my + 3,
                          "C", 100 + mw - 4, my - 4, 100 + 8, my - full, 100, my - full + 0.5,
                          "C", 100 - 8, my - full, 100 - mw + 4, my - 4, 100 - mw - 5, my + 3,
                              "C", 100 - mw, my - full - 2, 100 - 8, my - full - 7, 100, my - full - 3, "Z"], hair))
        if stout and gh.random() < 0.7:
            out.append(_mirror([_oval(100 + 17, chin + length * 0.35, 5.5, 4, "#c9a84a")]))

    if marks:
        out += _marks(marks, rng.generator(seed, "portraits.marks", 0, int(key)), wide=wide, top=top, cy=cy, chin=chin,
                      eyey=eyey, ex=100 + apart, ew=ew, eh=eh, by=by, my=my, mw=mw, young=young, male=male, eye=eye,
                      skin=skin, shade=shade, deep=deep, hair=hair, light=hairlight)
    band = age > 0.3 and g.random() < 0.12
    if band and not covered and plan is None:
        out.append(_path(["M", 100 - wide * 0.9, hl + 7, "Q", 100, hl - 9, 100 + wide * 0.9, hl + 7], "none", trim, 5))
    if young > 0:
        s = 1 - 0.22 * young
        out[figure:] = [f'<g transform="translate(100 {H}) scale({s:.3f}) translate(-100 -{H})">', *out[figure:], "</g>"]
    if plan is not None and notable and arms is not None:
        out.append(emblems.pennant(arms, 12, 10, 40))
    out.append(f'<rect x="1.5" y="1.5" width="{W - 3}" height="{H - 3}" fill="none" stroke="#4a3b28" stroke-width="3"/>')
    if lamp:                                                 # a miner's lamp on a leather band
        out.append(_path(["M", 100 - wide - 1, hl + 12, "Q", 100, hl - 6, 100 + wide + 1, hl + 12], "none", "#3f2d1e", 5.5))
        out.append(_oval(100, hl + 3, 15, 15, "#ffd97a", ' opacity="0.28"'))
        out.append(_oval(100, hl + 3, 7.5, 7.5, "#8a6a3a", ' stroke="#4d3a1c" stroke-width="1.4"'))
        out.append(_oval(100, hl + 3, 4.2, 4.2, "#fff1b8"))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{size}" height="{round(size * H / W)}">'
            + "".join(out) + "</svg>")
