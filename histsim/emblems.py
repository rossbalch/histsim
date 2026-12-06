"""Emblems drawn in code, as SVG: the arms of realms (sim/culture.py) as shields, banners and small badges, and the
signs of faiths as roundels. The same arms always draw the same picture.

Arms: {"field", "division", "field2", "charge": {"kind", "tint", "count"}, "chief" (a faith's sign or None),
"quarter" ({"kind", "tint", "field"} or None), "border" (a tincture or None), "mark" ("label" or None)}. Tinctures are
named in culture_tables.TINCTURES. Charges are drawn in a box from -1 to 1 (y down); none is a cross, crescent,
five-pointed star or other real sign.
"""

from __future__ import annotations

import hashlib
import html
import json
import math

from .sim import culture_tables as C

INK = "#1d1a16"              # outline of charges


def _n(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


def _uid(*parts) -> str:
    return "e" + hashlib.blake2b(json.dumps(parts, sort_keys=True, default=str).encode(), digest_size=5).hexdigest()


def tint(name: str | None) -> str:
    return C.TINCTURES.get(name or "", C.TINCTURES["silver"])


def _pts(points) -> str:
    return " ".join(f"{_n(x)},{_n(y)}" for x, y in points)


def _star4(x, y, r, inner=0.28) -> str:
    pts = []
    for k in range(8):
        a = math.pi / 4 * k - math.pi / 2
        rr = r if k % 2 == 0 else r * inner
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    return f'<polygon points="{_pts(pts)}"/>'


def _rays(n, r0, r1, half) -> str:
    out = []
    for k in range(n):
        a = 2 * math.pi * k / n
        b, c = a - half, a + half
        out.append(f'<polygon points="{_pts([(r0 * math.cos(b), r0 * math.sin(b)), (r1 * math.cos(a), r1 * math.sin(a)), (r0 * math.cos(c), r0 * math.sin(c))])}"/>')
    return "".join(out)


def _line(d, w=0.16) -> str:
    return f'<path d="{d}" fill="none" stroke="currentColor" stroke-opacity="1" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'


# ── charges: kind -> (field colour) -> SVG inside a group whose fill and stroke are the charge's tincture ──
def _flame(f):
    return ('<path d="M0,-1 C0.3,-0.6 0.72,-0.35 0.62,0.25 C0.56,0.7 0.25,0.95 0,0.95 C-0.3,0.95 -0.6,0.7 -0.62,0.25 '
            'C-0.64,-0.1 -0.38,-0.22 -0.3,-0.58 C-0.12,-0.36 -0.05,-0.3 0,-0.42 C0.02,-0.65 -0.05,-0.8 0,-1 Z"/>'
            f'<path d="M0,0.85 C-0.25,0.85 -0.32,0.55 -0.2,0.3 C-0.1,0.45 0,0.35 0.02,0.1 C0.25,0.35 0.3,0.6 0.2,0.75 '
            f'C0.13,0.83 0.07,0.85 0,0.85 Z" fill="{f}" stroke="none"/>')


def _burning_peak(f):
    return ('<path d="M-0.95,0.9 L-0.22,-0.25 L-0.08,-0.12 L0.05,-0.3 L0.95,0.9 Z"/>'
            '<path d="M-0.05,-0.42 C-0.25,-0.6 -0.1,-0.75 -0.05,-0.98 C0.1,-0.8 0.25,-0.7 0.12,-0.45 Z"/>'
            '<path d="M0.2,-0.5 C0.15,-0.62 0.25,-0.7 0.3,-0.82 C0.4,-0.68 0.38,-0.56 0.28,-0.46 Z"/>'
            f'<path d="M-0.4,0.9 L-0.12,0.2 L0.05,0.55 L0.15,0.15 L0.45,0.9 Z" fill="{f}" stroke="none" opacity="0.35"/>')


def _standing_stone(f):
    return ('<path d="M-0.32,0.82 L-0.38,-0.55 Q-0.3,-0.95 0.05,-0.95 Q0.36,-0.92 0.36,-0.5 L0.3,0.82 Z"/>'
            '<rect x="-0.85" y="0.8" width="1.7" height="0.14" rx="0.05"/>'
            f'<path d="M-0.12,-0.45 L0.1,-0.45 M-0.12,-0.15 L0.12,-0.15" stroke="{f}" stroke-width="0.07" fill="none"/>')


def _gusts(f):
    return "".join(_line(f"M-0.9,{y} C-0.55,{y - 0.3} -0.25,{y + 0.25} 0.1,{y} S0.6,{y - 0.28} 0.9,{y - 0.05}", 0.15)
                   for y in (-0.5, 0.0, 0.5))


def _sun(f):
    return _rays(10, 0.5, 0.98, 0.19) + '<circle r="0.48"/>'    # (ten rays: not the twelve of a real national sun)


def _full_moon(f):
    return (f'<circle r="0.88" fill="none" stroke="currentColor" stroke-opacity="1" stroke-width="0.09"/><circle r="0.66"/>'
            f'<circle cx="-0.2" cy="-0.15" r="0.13" fill="{f}" stroke="none" opacity="0.25"/>'
            f'<circle cx="0.22" cy="0.2" r="0.09" fill="{f}" stroke="none" opacity="0.25"/>')


def _stars(f):
    spots = ((-0.55, -0.5, 0.36), (0.25, -0.62, 0.26), (0.62, 0.05, 0.32), (-0.1, 0.18, 0.4), (-0.6, 0.66, 0.24))
    return ('<path d="M-0.55,-0.5 L0.25,-0.62 L0.62,0.05 L-0.1,0.18 L-0.6,0.66" fill="none" stroke="currentColor" stroke-opacity="1" stroke-width="0.04" '
            'opacity="0.7"/>' + "".join(_star4(x, y, r) for x, y, r in spots))


def _horn(f):
    return ('<path d="M-0.75,0.7 C-0.65,-0.1 0,-0.72 0.85,-0.72 L0.85,-0.38 C0.2,-0.38 -0.3,0.1 -0.42,0.78 Z"/>'
            f'<path d="M-0.05,-0.3 L0.1,-0.05 M0.35,-0.62 L0.42,-0.35" stroke="{f}" stroke-width="0.08" fill="none"/>')


def _bird(f):
    return ('<path d="M-1,-0.3 Q-0.55,-0.62 -0.12,-0.08 Q0,-0.2 0.12,-0.08 Q0.55,-0.62 1,-0.3 Q0.55,-0.18 0.18,0.25 '
            'L0.28,0.7 L0,0.52 L-0.28,0.7 L-0.18,0.25 Q-0.55,-0.18 -1,-0.3 Z"/><circle cy="-0.14" r="0.14"/>')


def _hound(f):
    return ('<path d="M-0.72,-0.05 Q-0.3,-0.22 0.35,-0.15 L0.5,-0.42 L0.62,-0.5 L0.9,-0.42 L0.95,-0.3 L0.7,-0.22 '
            'L0.6,0.05 Q0.55,0.15 0.5,0.18 L0.62,0.62 L0.5,0.64 L0.36,0.22 L-0.35,0.2 L-0.5,0.64 L-0.62,0.62 '
            'L-0.58,0.12 Q-0.8,0.02 -0.95,-0.45 Q-0.8,-0.15 -0.72,-0.05 Z"/>'
            '<path d="M0.55,-0.45 L0.52,-0.68 L0.66,-0.48 Z"/>')


def _snake(f):
    return (_line("M-0.55,0.85 C0.75,0.7 0.65,0.15 0,0.05 S-0.7,-0.55 0.3,-0.72", 0.2)
            + '<ellipse cx="0.42" cy="-0.74" rx="0.2" ry="0.13"/>'
            f'<circle cx="0.47" cy="-0.77" r="0.04" fill="{f}" stroke="none"/>')


def _fish(f):
    return ('<path d="M-0.85,0 Q-0.25,-0.55 0.45,0 Q-0.25,0.55 -0.85,0 Z"/>'
            '<path d="M0.38,0 L0.92,-0.4 L0.8,0 L0.92,0.4 Z"/>'
            f'<circle cx="-0.55" cy="-0.06" r="0.06" fill="{f}" stroke="none"/>'
            f'<path d="M-0.3,-0.28 Q-0.2,0 -0.3,0.28" stroke="{f}" stroke-width="0.05" fill="none"/>')


def _tree(f):
    return ('<rect x="-0.11" y="0.05" width="0.22" height="0.85"/>'
            '<circle cx="0" cy="-0.42" r="0.45"/><circle cx="-0.4" cy="-0.08" r="0.35"/>'
            '<circle cx="0.4" cy="-0.08" r="0.35"/><rect x="-0.6" y="0.86" width="1.2" height="0.1" rx="0.04"/>')


def _flower(f):
    petals = "".join(f'<ellipse cx="0" cy="-0.5" rx="0.24" ry="0.42" transform="rotate({k * 60})"/>' for k in range(6))
    return petals + f'<circle r="0.24" fill="{f}"/><circle r="0.13"/>'


def _bone(f):
    return ('<g transform="rotate(-35)"><rect x="-0.62" y="-0.11" width="1.24" height="0.22"/>'
            '<circle cx="-0.68" cy="-0.15" r="0.17"/><circle cx="-0.68" cy="0.15" r="0.17"/>'
            '<circle cx="0.68" cy="-0.15" r="0.17"/><circle cx="0.68" cy="0.15" r="0.17"/></g>')


def _drop(f):
    return ('<path d="M0,-0.95 C0.28,-0.45 0.6,-0.05 0.6,0.32 A0.6,0.6 0 0 1 -0.6,0.32 C-0.6,-0.05 -0.28,-0.45 0,-0.95 Z"/>'
            f'<path d="M-0.32,0.3 Q-0.3,0.6 -0.05,0.7" stroke="{f}" stroke-width="0.07" fill="none" opacity="0.6"/>')


def _heart(f):
    return '<path d="M0,0.85 C-0.5,0.45 -0.9,0.1 -0.9,-0.3 C-0.9,-0.75 -0.3,-0.9 0,-0.45 C0.3,-0.9 0.9,-0.75 0.9,-0.3 C0.9,0.1 0.5,0.45 0,0.85 Z"/>'


def _hand(f):
    fingers = "".join(f'<rect x="{_n(x)}" y="{_n(y)}" width="0.2" height="{_n(h)}" rx="0.1"/>'
                      for x, y, h in ((-0.42, -0.62, 0.75), (-0.18, -0.85, 0.95), (0.06, -0.8, 0.9), (0.3, -0.6, 0.7)))
    return (fingers + '<path d="M-0.45,-0.05 L0.5,-0.05 L0.48,0.45 Q0.4,0.9 0,0.9 Q-0.42,0.9 -0.45,0.45 Z"/>'
            '<path d="M-0.42,0.35 L-0.8,-0.1 Q-0.78,-0.25 -0.62,-0.2 L-0.35,0.05 Z"/>')


def _eye(f):
    return ('<path d="M-0.95,0 Q0,-0.75 0.95,0 Q0,0.75 -0.95,0 Z"/>'
            f'<circle r="0.34" fill="{f}" stroke="none"/><circle r="0.18"/>'
            '<path d="M-0.7,-0.45 Q0,-0.95 0.7,-0.45" fill="none" stroke="currentColor" stroke-opacity="1" stroke-width="0.08"/>')


def _river(f):
    return _line("M-0.35,-0.95 C0.45,-0.6 -0.45,-0.25 0.1,0.05 S0.45,0.55 -0.1,0.95", 0.3)


def _peaks(f):
    return ('<path d="M-0.98,0.75 L-0.5,-0.2 L-0.25,0.2 L0,-0.75 L0.28,0.15 L0.5,-0.25 L0.98,0.75 Z"/>'
            f'<path d="M-0.12,-0.38 L0,-0.75 L0.12,-0.38 L0.04,-0.45 L0,-0.36 L-0.05,-0.45 Z" fill="{f}" stroke="none"/>')


def _salt(f):
    return "".join(f'<polygon points="{_pts([(x, y - r), (x + r * 0.8, y), (x, y + r), (x - r * 0.8, y)])}"/>'
                   for x, y, r in ((0, -0.5, 0.42), (-0.48, 0.38, 0.38), (0.48, 0.38, 0.38)))


def _snow_crystal(f):
    out = []
    for k in range(6):
        a = math.pi / 3 * k - math.pi / 2
        ca, sa = math.cos(a), math.sin(a)
        out.append(f"M0,0 L{_n(0.92 * ca)},{_n(0.92 * sa)}")
        for at, side in ((0.55, 0.28), (0.3, 0.18)):
            px, py = at * ca, at * sa
            for s in (-1, 1):
                b = a + s * math.pi / 4
                out.append(f"M{_n(px)},{_n(py)} L{_n(px + side * math.cos(b))},{_n(py + side * math.sin(b))}")
    return _line(" ".join(out), 0.1)


def _cloud(f, y=0.0):
    return (f'<path d="M-0.85,{_n(y + 0.3)} Q-0.95,{_n(y - 0.1)} -0.55,{_n(y - 0.1)} Q-0.5,{_n(y - 0.55)} -0.05,{_n(y - 0.45)} '
            f'Q0.25,{_n(y - 0.75)} 0.55,{_n(y - 0.35)} Q0.95,{_n(y - 0.3)} 0.88,{_n(y + 0.3)} Z"/>')


def _rain(f):
    return _cloud(f, -0.3) + "".join(_line(f"M{_n(x)},0.15 L{_n(x - 0.18)},0.8", 0.09) for x in (-0.5, -0.15, 0.2, 0.55))


def _sheaf(f):
    stalks = "".join(_line(f"M{_n(x * 0.8)},0.92 Q0,0.27 {_n(x)},-0.38", 0.07) for x in (-0.5, -0.25, 0, 0.25, 0.5))
    ears = "".join(f'<ellipse cx="{_n(x * 1.1)}" cy="-0.6" rx="0.11" ry="0.3" transform="rotate({_n(x * 40)} {_n(x * 1.1)} -0.6)"/>'
                   for x in (-0.5, -0.25, 0, 0.25, 0.5))
    return stalks + ears + '<rect x="-0.22" y="0.17" width="0.44" height="0.16" rx="0.06"/>'


def _spearhead(f):
    return ('<path d="M0,-0.95 C0.32,-0.5 0.32,0.1 0.1,0.35 L0.1,0.9 L-0.1,0.9 L-0.1,0.35 C-0.32,0.1 -0.32,-0.5 0,-0.95 Z"/>'
            f'<path d="M0,-0.75 L0,0.25" stroke="{f}" stroke-width="0.05" opacity="0.6"/>')


def _hammer(f):
    return ('<rect x="-0.08" y="-0.45" width="0.16" height="1.38" rx="0.05"/>'
            '<path d="M-0.62,-0.82 L0.62,-0.82 L0.62,-0.38 L-0.62,-0.38 L-0.75,-0.6 Z"/>')


def _arrow(f):
    return ('<rect x="-0.05" y="-0.55" width="0.1" height="1.35"/>'
            '<path d="M0,-0.98 L0.24,-0.5 L-0.24,-0.5 Z"/>'
            '<path d="M-0.05,0.45 L-0.3,0.75 L-0.3,0.95 L-0.05,0.68 Z M0.05,0.45 L0.3,0.75 L0.3,0.95 L0.05,0.68 Z"/>')


def _ring(f):
    return '<circle cy="0.12" r="0.62" fill="none" stroke="currentColor" stroke-opacity="1" stroke-width="0.2"/><path d="M-0.18,-0.5 L0,-0.85 L0.18,-0.5 L0,-0.42 Z"/>'


def _tower(f):
    return ('<path d="M-0.5,0.9 L-0.45,-0.45 L-0.62,-0.45 L-0.62,-0.85 L-0.38,-0.85 L-0.38,-0.68 L-0.12,-0.68 '
            'L-0.12,-0.85 L0.12,-0.85 L0.12,-0.68 L0.38,-0.68 L0.38,-0.85 L0.62,-0.85 L0.62,-0.45 L0.45,-0.45 '
            'L0.5,0.9 Z"/>'
            f'<path d="M-0.16,0.9 L-0.16,0.5 Q0,0.3 0.16,0.5 L0.16,0.9 Z" fill="{f}" stroke="none"/>'
            f'<rect x="-0.07" y="-0.3" width="0.14" height="0.28" rx="0.07" fill="{f}" stroke="none"/>')


def _waves(f):
    return "".join(_line(f"M-0.95,{y} Q-0.72,{_n(y - 0.3)} -0.48,{y} T0,{y} T0.48,{y} T0.95,{y}", 0.14)
                   for y in (-0.45, 0.0, 0.45))


def _furrows(f):
    return ('<path d="M-0.95,0.2 Q0,-0.15 0.95,0.2 L0.95,0.9 L-0.95,0.9 Z" opacity="0.35"/>'
            + "".join(_line(f"M{_n(x0)},0.9 Q{_n(x0 * 0.6)},0.45 {_n(x0 * 0.25)},0.08", 0.09)
                      for x0 in (-0.95, -0.55, -0.18, 0.18, 0.55, 0.95))
            + '<circle cx="0" cy="-0.5" r="0.25"/>')


def _island(f):
    return ('<path d="M-0.75,0.3 Q-0.5,-0.2 -0.15,-0.15 Q0.05,-0.6 0.35,-0.2 Q0.7,-0.1 0.75,0.3 Z"/>'
            + "".join(_line(f"M-0.9,{y} Q-0.67,{_n(y - 0.2)} -0.45,{y} T0,{y} T0.45,{y} T0.9,{y}", 0.1)
                      for y in (0.5, 0.78)))


def _broken_chain(f):
    return ('<ellipse cx="-0.55" cy="0.35" rx="0.32" ry="0.2" fill="none" stroke="currentColor" stroke-opacity="1" stroke-width="0.13" transform="rotate(-40 -0.55 0.35)"/>'
            '<ellipse cx="0.55" cy="-0.35" rx="0.32" ry="0.2" fill="none" stroke="currentColor" stroke-opacity="1" stroke-width="0.13" transform="rotate(-40 0.55 -0.35)"/>'
            + _line("M-0.3,0.12 Q-0.2,-0.05 -0.05,0.05", 0.13) + _line("M0.3,-0.12 Q0.2,0.05 0.05,-0.05", 0.13)
            + _line("M-0.12,-0.3 L-0.22,-0.45 M0.12,0.3 L0.22,0.45 M0,-0.25 L0,-0.42 M0,0.25 L0,0.42", 0.05))


def _reeds(f):
    stems = "".join(_line(f"M{_n(x)},0.9 Q{_n(x + b)},0.2 {_n(x + 2 * b)},-0.6", 0.07)
                    for x, b in ((-0.45, -0.05), (-0.15, 0.0), (0.15, 0.04), (0.45, 0.08)))
    heads = "".join(f'<rect x="{_n(x - 0.07)}" y="{_n(y)}" width="0.14" height="0.36" rx="0.07"/>'
                    for x, y in ((-0.55, -0.62), (-0.15, -0.85), (0.23, -0.72)))
    return stems + heads + _line("M0.55,0.4 Q0.9,0.1 0.85,-0.3", 0.07)


def _ship(f):
    return ('<path d="M-0.9,0.35 L0.9,0.35 Q0.75,0.78 0.45,0.78 L-0.45,0.78 Q-0.75,0.78 -0.9,0.35 Z"/>'
            '<rect x="-0.05" y="-0.9" width="0.1" height="1.25"/>'
            '<path d="M-0.6,-0.75 Q0,-0.65 0.6,-0.75 Q0.68,-0.25 0.6,0.22 Q0,0.12 -0.6,0.22 Q-0.68,-0.25 -0.6,-0.75 Z"/>'
            f'<path d="M-0.4,-0.3 L0.4,-0.3" stroke="{f}" stroke-width="0.06"/>')


CHARGES = {"flame": _flame, "burning peak": _burning_peak, "standing stone": _standing_stone, "gusts": _gusts,
           "sun": _sun, "full moon": _full_moon, "stars": _stars, "horn": _horn, "bird": _bird, "hound": _hound,
           "snake": _snake, "fish": _fish, "tree": _tree, "flower": _flower, "bone": _bone, "drop": _drop,
           "heart": _heart, "hand": _hand, "eye": _eye, "river": _river, "peaks": _peaks, "salt": _salt,
           "snow crystal": _snow_crystal, "rain": _rain, "cloud": _cloud, "sheaf": _sheaf, "spearhead": _spearhead,
           "hammer": _hammer, "arrow": _arrow, "ring": _ring, "tower": _tower, "waves": _waves, "furrows": _furrows,
           "island": _island, "broken chain": _broken_chain, "reeds": _reeds, "ship": _ship}


def charge(kind: str, colour: str, field: str, x: float, y: float, r: float, outline: bool = True) -> str:
    """A charge of tincture colour `colour` (hex) on a field of `field` (hex), centred at (x, y), `r` from centre to
    edge."""
    draw = CHARGES.get(kind, _tower)
    edge = f' stroke="{INK}" stroke-opacity="0.45"' if outline else ' stroke="none"'
    return (f'<g transform="translate({_n(x)},{_n(y)}) scale({_n(r)})" fill="{colour}" color="{colour}"{edge} '
            f'stroke-width="{_n(1.2 / r)}" stroke-linejoin="round">{draw(field)}</g>')


def _light(name) -> bool:
    from .sim.culture import luminance
    return luminance(tint(name)) >= 0.58


# ── the field and what is set on it, in a box ──
def _field(arms: dict, x0, y0, x1, y1) -> str:
    """The parted field of `arms` in the box (drawn past it; the caller clips)."""
    w, h = x1 - x0, y1 - y0
    f1, f2 = tint(arms["field"]), tint(arms.get("field2") or arms["field"])
    out = [f'<rect x="{_n(x0 - 2)}" y="{_n(y0 - 2)}" width="{_n(w + 4)}" height="{_n(h + 4)}" fill="{f1}"/>']
    d = arms.get("division", "plain")
    xm, ym = x0 + w / 2, y0 + h / 2
    if d == "per pale":
        out.append(f'<rect x="{_n(xm)}" y="{_n(y0 - 2)}" width="{_n(w / 2 + 2)}" height="{_n(h + 4)}" fill="{f2}"/>')
    elif d == "per fess":
        out.append(f'<rect x="{_n(x0 - 2)}" y="{_n(ym)}" width="{_n(w + 4)}" height="{_n(h / 2 + 2)}" fill="{f2}"/>')
    elif d == "per bend":
        out.append(f'<polygon points="{_pts([(x0 - 2, y0 - 2), (x0 - 2, y1 + 2), (x1 + 2, y1 + 2)])}" fill="{f2}"/>')
    elif d == "chevron":
        out.append(f'<polygon points="{_pts([(x0 - 2, y1 + 2), (x0 - 2, y1 - h * 0.12), (xm, y0 + h * 0.42), (x1 + 2, y1 - h * 0.12), (x1 + 2, y1 + 2)])}" fill="{f2}"/>')
    elif d == "mount":
        out.append(f'<path d="M{_n(x0 - 2)},{_n(y1 + 2)} L{_n(x0 - 2)},{_n(y1 - h * 0.1)} Q{_n(xm)},{_n(y1 - h * 0.52)} '
                   f'{_n(x1 + 2)},{_n(y1 - h * 0.1)} L{_n(x1 + 2)},{_n(y1 + 2)} Z" fill="{f2}"/>')
    elif d == "furrows":
        top = y1 - h * 0.3
        out.append(f'<rect x="{_n(x0 - 2)}" y="{_n(top)}" width="{_n(w + 4)}" height="{_n(h * 0.3 + 2)}" fill="{f2}"/>')
        for k in range(1, 4):
            yy = top + h * 0.3 * k / 4
            out.append(f'<path d="M{_n(x0 - 2)},{_n(yy)} H{_n(x1 + 2)}" stroke="{f1}" stroke-width="{_n(h * 0.025)}"/>')
    elif d == "waves":
        top = y1 - h * 0.3
        step = w / 4
        wave = " ".join(f"q{_n(step / 4)},{_n(-h * 0.04)} {_n(step / 2)},0 t{_n(step / 2)},0" for _ in range(5))
        out.append(f'<path d="M{_n(x0 - step / 2)},{_n(top)} {wave} V{_n(y1 + 2)} H{_n(x0 - step / 2)} Z" fill="{f2}"/>')
        out.append(f'<path d="M{_n(x0 - step / 2)},{_n(top + h * 0.12)} {wave}" fill="none" stroke="{f1}" '
                   f'stroke-width="{_n(h * 0.022)}"/>')
    return "".join(out)


def _charges(arms: dict, x0, y0, x1, y1, small=False) -> str:
    """The charge (and the quarter, chief and label) of `arms` in the box."""
    w, h = x1 - x0, y1 - y0
    out = []
    top = y0
    chief = arms.get("chief")
    if chief and not small:
        ch = h * 0.22
        out.append(f'<rect x="{_n(x0 - 2)}" y="{_n(y0 - 2)}" width="{_n(w + 4)}" height="{_n(ch + 2)}" '
                   f'fill="{tint(chief["field"])}"/>')
        out.append(f'<path d="M{_n(x0 - 2)},{_n(y0 + ch)} H{_n(x1 + 2)}" stroke="{INK}" stroke-opacity="0.35" '
                   f'stroke-width="{_n(h * 0.008)}"/>')
        out.append(charge(chief["kind"], tint(chief["tint"]), tint(chief["field"]), x0 + w / 2, y0 + ch / 2,
                          ch * 0.4))
        top = y0 + ch
    quarter = arms.get("quarter")
    cx, cy = x0 + w / 2, top + (y1 - top) * (0.45 if not chief else 0.42)
    size = min(w, y1 - top) * (0.3 if not small else 0.36)
    if quarter and not small:
        q = w * 0.36
        out.append(f'<rect x="{_n(x0 - 2)}" y="{_n(top - (2 if not chief else 0))}" width="{_n(q + 2)}" '
                   f'height="{_n(q + (2 if not chief else 0))}" fill="{tint(quarter["field"])}" stroke="{INK}" '
                   f'stroke-opacity="0.35" stroke-width="{_n(h * 0.008)}"/>')
        out.append(charge(quarter["kind"], tint(quarter["tint"]), tint(quarter["field"]), x0 + q / 2, top + q / 2,
                          q * 0.36))
        cx, cy = cx + w * 0.08, cy + h * 0.05
        size *= 0.9
    c = arms["charge"]
    out.append(charge(c["kind"], tint(c["tint"]), tint(arms["field"]), cx, cy, size))
    if arms.get("mark") == "label" and not small:
        y = top + h * 0.07
        aside = 0.12 if quarter else 0.0                        # (clear of the corner)
        colour = tint("silver") if not _light(arms["field"]) else tint("gall black")
        out.append(f'<path d="M{_n(x0 + w * (0.28 + aside))},{_n(y)} H{_n(x1 - w * (0.28 - aside))}" stroke="{colour}" '
                   f'stroke-width="{_n(h * 0.02)}"/>')
        for k in range(3):
            px = x0 + w * (0.35 + aside + 0.15 * k)
            out.append(f'<polygon points="{_pts([(px - w * 0.025, y), (px + w * 0.025, y), (px + w * 0.035, y + h * 0.06), (px - w * 0.035, y + h * 0.06)])}" fill="{colour}"/>')
    return "".join(out)


SHIELD = "M6,6 H94 V52 C94,86 72,104 50,114 C28,104 6,86 6,52 Z"
BANNER = "M14,16 H86 V150 L50,128 L14,150 Z"


def shield(arms: dict, size: int = 120, title: str | None = None) -> str:
    """The arms on a shield (`size` px tall)."""
    uid = _uid("shield", arms)
    border = arms.get("border")
    body = _field(arms, 6, 6, 94, 114) + _charges(arms, 6, 6, 94, 106)
    rim = (f'<path d="{SHIELD}" fill="none" stroke="{tint(border)}" stroke-width="12"/>' if border else "")
    head = f"<title>{html.escape(title)}</title>" if title else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 120" width="{_n(size * 100 / 120)}" '
            f'height="{size}" class="emblem">{head}<defs><clipPath id="{uid}"><path d="{SHIELD}"/></clipPath></defs>'
            f'<g clip-path="url(#{uid})">{body}{rim}</g>'
            f'<path d="{SHIELD}" fill="none" stroke="{INK}" stroke-width="2.2" stroke-linejoin="round"/></svg>')


def banner(arms: dict, size: int = 170, title: str | None = None) -> str:
    """The arms on a banner hung from a crossbar, tailed below (`size` px tall)."""
    uid = _uid("banner", arms)
    border = arms.get("border")
    body = _field(arms, 14, 16, 86, 150) + _charges(arms, 14, 16, 86, 124)
    rim = f'<path d="{BANNER}" fill="none" stroke="{tint(border)}" stroke-width="10"/>' if border else ""
    head = f"<title>{html.escape(title)}</title>" if title else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 170" width="{_n(size * 100 / 170)}" '
            f'height="{size}" class="emblem">{head}<defs><clipPath id="{uid}"><path d="{BANNER}"/></clipPath></defs>'
            f'<path d="M50,2 V14" stroke="{INK}" stroke-width="2.5"/>'
            f'<path d="M6,14 H94" stroke="#5a4632" stroke-width="5" stroke-linecap="round"/>'
            f'<circle cx="5" cy="14" r="3.2" fill="#c9a24a"/><circle cx="95" cy="14" r="3.2" fill="#c9a24a"/>'
            f'<g clip-path="url(#{uid})">{body}{rim}</g>'
            f'<path d="{BANNER}" fill="none" stroke="{INK}" stroke-width="1.8" stroke-linejoin="round"/></svg>')


def sign(s: dict, size: int = 90, title: str | None = None) -> str:
    """A faith's sign as a roundel, ringed once more for each split it came from."""
    rings = max(1, min(int(s.get("rings", 1)), 4))
    field, colour = tint(s["field"]), tint(s["tint"])
    out = [f'<circle cx="50" cy="50" r="47" fill="{field}" stroke="{INK}" stroke-width="2"/>']
    for k in range(rings):
        out.append(f'<circle cx="50" cy="50" r="{_n(42 - 5 * k)}" fill="none" stroke="{colour}" stroke-width="2"/>')
    inner = 42 - 5 * (rings - 1) - 4
    if int(s.get("count", 1)) >= 3:
        for k in range(3):
            a = -math.pi / 2 + 2 * math.pi * k / 3
            out.append(charge(s["kind"], colour, field, 50 + inner * 0.45 * math.cos(a), 50 + inner * 0.45 * math.sin(a),
                              inner * 0.36))
    else:
        out.append(charge(s["kind"], colour, field, 50, 50, inner * 0.72))
    head = f"<title>{html.escape(title)}</title>" if title else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="{size}" height="{size}" '
            f'class="emblem">{head}{"".join(out)}</svg>')


def badge(arms: dict, x: float, y: float, r: float, metal: str = "#d6ae45") -> str:
    """A small round badge of the arms (for a brooch or pendant in a portrait): field, charge and a metal rim.
    SVG elements, not a whole <svg>."""
    uid = _uid("badge", arms, x, y, r)
    body = _field(arms, x - r, y - r, x + r, y + r) + _charges(arms, x - r, y - r, x + r, y + r, small=True)
    return (f'<defs><clipPath id="{uid}"><circle cx="{_n(x)}" cy="{_n(y)}" r="{_n(r)}"/></clipPath></defs>'
            f'<g clip-path="url(#{uid})">{body}</g>'
            f'<circle cx="{_n(x)}" cy="{_n(y)}" r="{_n(r)}" fill="none" stroke="{metal}" stroke-width="{_n(r * 0.22)}"/>'
            f'<circle cx="{_n(x)}" cy="{_n(y)}" r="{_n(r * 1.11)}" fill="none" stroke="{INK}" stroke-opacity="0.5" '
            f'stroke-width="0.6"/>')


def sign_badge(s: dict, x: float, y: float, r: float, metal: str = "#d6ae45") -> str:
    """A faith's sign as a small pendant (SVG elements)."""
    field, colour = tint(s["field"]), tint(s["tint"])
    return (f'<circle cx="{_n(x)}" cy="{_n(y)}" r="{_n(r)}" fill="{field}" stroke="{metal}" stroke-width="{_n(r * 0.2)}"/>'
            + charge(s["kind"], colour, field, x, y, r * 0.66, outline=False))


def pennant(arms: dict, x: float, y: float, h: float) -> str:
    """A small tailed banner on a staff, for the corner of a portrait (SVG elements; (x, y) the staff's top)."""
    uid = _uid("pennant", arms, x, y, h)
    w = h * 0.55
    x0, y0 = x + 2, y + 3
    path = (f"M{_n(x0)},{_n(y0)} H{_n(x0 + w)} V{_n(y0 + h)} L{_n(x0 + w / 2)},{_n(y0 + h * 0.84)} "
            f"L{_n(x0)},{_n(y0 + h)} Z")
    body = _field(arms, x0, y0, x0 + w, y0 + h) + _charges(arms, x0, y0, x0 + w, y0 + h * 0.84, small=True)
    return (f'<defs><clipPath id="{uid}"><path d="{path}"/></clipPath></defs>'
            f'<path d="M{_n(x)},{_n(y - 2)} V{_n(y + h * 1.6)}" stroke="#5a4632" stroke-width="2.2"/>'
            f'<path d="M{_n(x - 1)},{_n(y + 2)} H{_n(x0 + w + 1)}" stroke="#5a4632" stroke-width="1.6"/>'
            f'<g clip-path="url(#{uid})">{body}</g>'
            f'<path d="{path}" fill="none" stroke="{INK}" stroke-width="0.8"/>')
