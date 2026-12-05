"""map.svg of a region's export (see export_region.py): relief and sea as a picture inside the SVG, and over it in
lines and text the coast, rivers, realm borders, trade roads, towns, ruins, volcanoes, a grid in kilometres from the
centre of the circle, a scale, and a legend. Projection: azimuthal equidistant about the centre of the circle, so
distances from the centre and directions from it are true; north is up at the centre.

Everything drawn is read from the history and its world: nothing is placed by hand."""

from __future__ import annotations

import base64
import math
import struct
import zlib
from xml.sax.saxutils import escape

import numpy as np

from .export_region import EARTH_KM, Region, count, unit

SIZE = 1000                  # width of the drawing, px
TOP = 64                     # title band
MAP = 920                    # the square map, px
LEFT = (SIZE - MAP) // 2
GRID = 400                   # picture cells across the map
MARGIN = 1.12                # the map shows this many radii each way
REALM_COLOURS = ("#c0392b", "#2471a3", "#7d3c98", "#d68910", "#138d75", "#a04000", "#2e4053", "#b03a6f",
                 "#5b7d1a", "#6c3483")
FONT = "Georgia, 'Times New Roman', serif"


def svg(region: Region) -> str:
    r = region
    half = r.radius * MARGIN                         # km from the centre to the map's edge
    scale = MAP / (2 * half)                         # px per km
    cx, cy = LEFT + MAP / 2, TOP + MAP / 2
    to_px = lambda x, y: (cx + x * scale, cy - y * scale)

    # the picture grid: km east and north of each cell's centre, and where on the globe it is
    step = 2 * half / GRID
    gx = -half + step * (np.arange(GRID) + 0.5)
    X, Y = np.meshgrid(gx, -gx)                     # rows run north to south
    lat, lon = _inverse(r, X, Y)
    elev = _sample(np.asarray(r.bundle["raster_elevation_m"], np.float64), lat, lon)
    land = _sample((r.world.water_raster() == 0).astype(np.float64), lat, lon)
    lake = _sample((r.world.water_raster() == 2).astype(np.float64), lat, lon)
    owner, colours, legend_realms = _owners(r, lat, lon)
    picture = _picture(elev, land, lake, owner, colours, step)
    png = _png(picture)

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SIZE} {TOP + MAP + 190}" '
             f'width="{SIZE}" height="{TOP + MAP + 190}" font-family="{FONT}">',
             '<title>' + escape(_title(r)) + '</title>',
             f'<rect width="{SIZE}" height="{TOP + MAP + 190}" fill="#fbf8f0"/>',
             '<defs><clipPath id="frame"><rect x="%d" y="%d" width="%d" height="%d"/></clipPath></defs>'
             % (LEFT, TOP, MAP, MAP),
             f'<image x="{LEFT}" y="{TOP}" width="{MAP}" height="{MAP}" preserveAspectRatio="none" '
             f'href="data:image/png;base64,{base64.b64encode(png).decode()}"/>',
             '<g clip-path="url(#frame)">']
    # coast
    coast = _contours(land, 0.5, step, half)
    parts.append(_paths(coast, to_px, 'fill="none" stroke="#3b4d61" stroke-width="1.1" stroke-linejoin="round"'))
    # rivers
    parts.append(_rivers(r, to_px, half))
    # borders between realms, on land only
    parts.append(_borders(owner, land, step, half, to_px))
    # roads
    parts.append(_roads(r, to_px))
    # outside the circle: faded
    rad = r.radius * scale
    parts.append(f'<path fill="#fbf8f0" fill-opacity="0.55" fill-rule="evenodd" d="M{LEFT},{TOP}h{MAP}v{MAP}h-{MAP}z '
                 f'M{cx - rad:.1f},{cy:.1f}a{rad:.1f},{rad:.1f} 0 1,0 {2 * rad:.1f},0a{rad:.1f},{rad:.1f} 0 1,0 '
                 f'-{2 * rad:.1f},0z"/>')
    parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{rad:.1f}" fill="none" stroke="#5d4a36" '
                 f'stroke-width="1.5" stroke-dasharray="6 4"/>')
    parts.append(_grid(r, half, scale, cx, cy))
    # volcanoes
    for m in r.landmarks:
        if m["kind"] == "volcano":
            x, y = to_px(*r.project(float(r.world.lat[m["row"]]), float(r.world.lon[m["row"]])))
            parts.append(f'<path d="M{x:.1f},{y - 7:.1f}l6,11h-12z" fill="#8e2c1a" stroke="#fff" stroke-width="0.8"/>')
    parts.append(_places(r, to_px))
    parts.append('</g>')
    parts.append(f'<rect x="{LEFT}" y="{TOP}" width="{MAP}" height="{MAP}" fill="none" stroke="#5d4a36" '
                 f'stroke-width="1.2"/>')
    parts.append(_header(r))
    parts.append(_legend(r, legend_realms, scale))
    parts.append('</svg>')
    return "\n".join(p for p in parts if p)


def _title(r: Region) -> str:
    name = r.title()
    return f"{name}, year {r.year}"


# ── geometry ──
def _inverse(r: Region, x, y):
    """Latitude and longitude (degrees) of points x km east and y km north of the centre."""
    rho = np.hypot(x, y)
    c = rho / EARTH_KM
    az = np.arctan2(x, y)
    p0, l0 = math.radians(r.lat), math.radians(r.lon)
    lat = np.arcsin(np.clip(np.cos(c) * math.sin(p0) + np.sin(c) * math.cos(p0) * np.cos(az), -1, 1))
    lon = l0 + np.arctan2(np.sin(az) * np.sin(c) * math.cos(p0), np.cos(c) - math.sin(p0) * np.sin(lat))
    return np.degrees(lat), (np.degrees(lon) + 180) % 360 - 180


def _sample(raster, lat, lon):
    """Bilinear sample of an equirectangular raster (row 0 north, column 0 at 180 W)."""
    h, w = raster.shape
    fy = np.clip((90 - lat) / 180 * h - 0.5, 0, h - 1)
    fx = (lon + 180) / 360 * w - 0.5
    y0 = np.floor(fy).astype(np.int64)
    x0 = np.floor(fx).astype(np.int64)
    ty, tx = fy - y0, fx - x0
    y1 = np.minimum(y0 + 1, h - 1)
    x0w, x1w = x0 % w, (x0 + 1) % w
    a, b = raster[y0, x0w], raster[y0, x1w]
    c, d = raster[y1, x0w], raster[y1, x1w]
    return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty


def _owners(r: Region, lat, lon):
    """Realm at each picture cell (-1 none), by the nearest land row; colours; the realms in the legend."""
    owner = np.full(lat.shape, -1, np.int64)
    legend = []
    if not r.kingdoms:
        return owner, {}, legend
    w = r.world
    reach = r.radius * MARGIN * 1.5 + 100
    rows = np.flatnonzero(r.km <= reach)
    if rows.size == 0:
        return owner, {}, legend
    row_owner = np.asarray(r.frame["realms"]["owner"]).astype(np.int64)[rows]
    pts = unit(lat.ravel(), lon.ravel())
    best = np.empty(pts.shape[0], np.int64)
    for a in range(0, pts.shape[0], 20000):
        best[a:a + 20000] = np.argmax(pts[a:a + 20000] @ w.xyz[rows].T, axis=1)
    owner = row_owner[best].reshape(lat.shape)
    shown = [x["id"] for x in r.realms]
    for rid in np.unique(owner[owner >= 0]).tolist():
        if rid not in shown:
            shown.append(rid)
    colours = {rid: REALM_COLOURS[k % len(REALM_COLOURS)] for k, rid in enumerate(shown)}
    legend = [rid for rid in shown if (owner == rid).any()]
    return owner, colours, legend


# ── the picture ──
def _picture(elev, land, lake, owner, colours, step):
    ramp = [(-6000, (120, 158, 196)), (-200, (166, 197, 224)), (0, (190, 215, 235)),
            (1, (178, 202, 150)), (200, (204, 214, 160)), (600, (222, 208, 160)), (1200, (196, 168, 128)),
            (2000, (168, 142, 118)), (3000, (205, 198, 192)), (4500, (245, 245, 245))]
    xs = np.array([p[0] for p in ramp], np.float64)
    rgb = np.stack([np.interp(elev, xs, [p[1][k] for p in ramp]) for k in range(3)], -1)
    sea = np.stack([np.interp(np.minimum(elev, 0), xs[:3], [p[1][k] for p in ramp[:3]]) for k in range(3)], -1)
    land_rgb = np.stack([np.interp(np.maximum(elev, 1), xs[3:], [p[1][k] for p in ramp[3:]]) for k in range(3)], -1)
    # hill shading from the north-west
    gy, gx = np.gradient(np.maximum(elev, 0), step * 1000)
    shade = np.clip(1 + 4.0 * (-gx + gy) / math.sqrt(2), 0.75, 1.2)
    land_rgb = land_rgb * shade[..., None]
    for rid, colour in colours.items():
        mask = owner == rid
        if mask.any():
            c = np.array([int(colour[i:i + 2], 16) for i in (1, 3, 5)], np.float64)
            land_rgb[mask] = land_rgb[mask] * 0.8 + c * 0.2
    lake_rgb = np.array([150, 190, 225], np.float64)
    t = np.clip((land - 0.35) / 0.3, 0, 1)[..., None]
    rgb = sea * (1 - t) + land_rgb * t
    lk = np.clip((lake - 0.35) / 0.3, 0, 1)[..., None]
    rgb = rgb * (1 - lk) + lake_rgb * lk
    return np.clip(rgb, 0, 255).astype(np.uint8)


def _png(rgb: np.ndarray) -> bytes:
    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[y].tobytes() for y in range(h))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


# ── lines ──
def _contours(field, level, step, half):
    """Lines where a picture-grid field crosses a level (marching squares), as lists of (x km, y km)."""
    f = field - level
    h, w = f.shape
    gx = -half + step * (np.arange(w) + 0.5)
    gy = half - step * (np.arange(h) + 0.5)
    segs = []
    a, b, c, d = f[:-1, :-1], f[:-1, 1:], f[1:, 1:], f[1:, :-1]
    code = (a > 0) * 1 + (b > 0) * 2 + (c > 0) * 4 + (d > 0) * 8
    for i, j in zip(*np.nonzero((code > 0) & (code < 15))):
        va, vb, vc, vd = a[i, j], b[i, j], c[i, j], d[i, j]
        x0, x1, y0, y1 = gx[j], gx[j + 1], gy[i], gy[i + 1]
        cut = lambda p, q: p / (p - q) if p != q else 0.5
        top = (x0 + (x1 - x0) * cut(va, vb), y0)
        right = (x1, y0 + (y1 - y0) * cut(vb, vc))
        bottom = (x0 + (x1 - x0) * cut(vd, vc), y1)
        left = (x0, y0 + (y1 - y0) * cut(va, vd))
        k = int(code[i, j])
        pairs = {1: [(left, top)], 2: [(top, right)], 3: [(left, right)], 4: [(right, bottom)],
                 5: [(left, top), (right, bottom)], 6: [(top, bottom)], 7: [(left, bottom)], 8: [(bottom, left)],
                 9: [(bottom, top)], 10: [(top, right), (bottom, left)], 11: [(bottom, right)], 12: [(right, left)],
                 13: [(right, top)], 14: [(top, left)]}[k]
        segs += pairs
    return _chain(segs)


def _chain(segs):
    """Join segments that share ends into lines."""
    key = lambda p: (round(p[0], 3), round(p[1], 3))
    ends: dict = {}
    for n, (p, q) in enumerate(segs):
        ends.setdefault(key(p), []).append(n)
        ends.setdefault(key(q), []).append(n)
    used = [False] * len(segs)
    lines = []
    for n in range(len(segs)):
        if used[n]:
            continue
        used[n] = True
        line = [segs[n][0], segs[n][1]]
        for forward in (True, False):
            while True:
                tip = line[-1] if forward else line[0]
                nxt = next((m for m in ends.get(key(tip), []) if not used[m]), None)
                if nxt is None:
                    break
                used[nxt] = True
                p, q = segs[nxt]
                other = q if key(p) == key(tip) else p
                if forward:
                    line.append(other)
                else:
                    line.insert(0, other)
        lines.append(line)
    return lines


def _paths(lines, to_px, style, least=2) -> str:
    out = []
    for line in lines:
        if len(line) < least:
            continue
        pts = [to_px(x, y) for x, y in line]
        out.append("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in pts))
    if not out:
        return ""
    return f'<path {style} d="{" ".join(out)}"/>'


def _rivers(r: Region, to_px, half) -> str:
    lat, lon, flow, start = r._river_points()
    if lat.size == 0:
        return ""
    xs, ys = _project_many(r, lat, lon)
    ok = (np.abs(xs) <= half * 1.05) & (np.abs(ys) <= half * 1.05)
    dry = _sample((r.world.water_raster() == 0).astype(np.float64), lat, lon) >= 0.5
    groups: dict[int, list] = {}
    least = 40.0
    for k in range(start.size - 1):
        a, z = int(start[k]), int(start[k + 1])
        for i in range(a, z - 1):
            if not (ok[i] or ok[i + 1]) or not (dry[i] or dry[i + 1]) or flow[i + 1] < least:
                continue
            width = round(min(3.2, 0.5 + 0.9 * math.log10(max(flow[i + 1], least) / least)), 1)
            groups.setdefault(width, []).append(((xs[i], ys[i]), (xs[i + 1], ys[i + 1])))
    out = []
    for width, segs in sorted(groups.items()):
        out.append(_paths(_chain(segs), to_px, f'fill="none" stroke="#3a78b5" stroke-width="{width}" '
                                               'stroke-linecap="round" stroke-linejoin="round"'))
    return "\n".join(out)


def _project_many(r: Region, lat, lon):
    p = unit(lat, lon)
    c = np.arccos(np.clip(p @ r.centre, -1, 1))
    p0, l0 = math.radians(r.lat), math.radians(r.lon)
    la, lo = np.radians(lat), np.radians(lon)
    az = np.arctan2(np.sin(lo - l0) * np.cos(la),
                    math.cos(p0) * np.sin(la) - math.sin(p0) * np.cos(la) * np.cos(lo - l0))
    return EARTH_KM * c * np.sin(az), EARTH_KM * c * np.cos(az)


def _borders(owner, land, step, half, to_px) -> str:
    """Lines between realms (and between a realm and land no realm holds), drawn only over land."""
    if owner.max() < 0:
        return ""
    segs = []
    for rid in np.unique(owner[owner >= 0]).tolist():
        field = (owner == rid).astype(np.float64)
        for line in _contours(field, 0.5, step, half):
            for p, q in zip(line[:-1], line[1:]):
                segs.append((p, q))
    # keep segments over land
    h, w = land.shape
    keep = []
    for p, q in segs:
        mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        j = int(min(w - 1, max(0, (mx + half) / step)))
        i = int(min(h - 1, max(0, (half - my) / step)))
        if land[i, j] > 0.5:
            keep.append((p, q))
    seen, unique = set(), []
    for p, q in keep:
        k = tuple(sorted(((round(p[0], 2), round(p[1], 2)), (round(q[0], 2), round(q[1], 2)))))
        if k not in seen:
            seen.add(k)
            unique.append((p, q))
    lines = _chain(unique)
    return (_paths(lines, to_px, 'fill="none" stroke="#fff" stroke-width="3.2" stroke-opacity="0.8"') + "\n"
            + _paths(lines, to_px, 'fill="none" stroke="#5b2a6e" stroke-width="1.4" stroke-dasharray="5 3"'))


def _roads(r: Region, to_px) -> str:
    out = []
    w = r.world
    for x in r.routes:
        rows = x["path"]
        if len(rows) < 2:
            continue
        lat, lon = w.lat[rows], w.lon[rows]
        xs, ys = _project_many(r, lat, lon)
        pts = [to_px(a, b) for a, b in zip(xs, ys)]
        d = "M" + "L".join(f"{a:.1f},{b:.1f}" for a, b in pts)
        width = round(0.8 + 1.6 * min(1.0, x["flow"]), 1)
        if x["sea"]:
            out.append(f'<path d="{d}" fill="none" stroke="#1d4f7a" stroke-width="{width}" stroke-dasharray="2 4" '
                       f'stroke-linecap="round" opacity="0.8"/>')
        else:
            out.append(f'<path d="{d}" fill="none" stroke="#7a4b24" stroke-width="{width}" stroke-dasharray="7 3" '
                       f'opacity="0.75"/>')
    return "\n".join(out)


# ── places and labels ──
def _places(r: Region, to_px) -> str:
    marks, labels, boxes = [], [], []
    capitals = {x["capital"] for x in r.realms}
    items = [(t, True) for t in r.towns] + [(t, False) for t in r.ruins]
    items.sort(key=lambda it: (not it[1], -(it[0].get("people") or it[0].get("peak") or 0), it[0]["id"]))
    placed = []
    k = min(1.0, max(0.45, math.sqrt(400.0 / r.radius)))        # smaller marks when the map covers more land
    for t, alive in items:
        x, y = to_px(t["east_km"], t["north_km"])
        if alive:
            size = k * (2.6 + 1.6 * math.log10(max(t["people"], 100) / 100))
            if t["id"] in capitals:
                marks.append(f'<rect x="{x - size - 1:.1f}" y="{y - size - 1:.1f}" width="{2 * size + 2:.1f}" '
                             f'height="{2 * size + 2:.1f}" fill="#fff" stroke="#222" stroke-width="1.4"/>'
                             f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size * 0.6:.1f}" fill="#222"/>')
            else:
                marks.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size:.1f}" fill="#222" stroke="#fff" '
                             f'stroke-width="1"/>')
            font = max(9.5, k * (11 + min(6, 2 * math.log10(max(t["people"], 100) / 100))))
        else:
            size = 3.5 * k
            sunk = t.get("drowned") is not None and not t.get("rose")          # its ruins under the sea
            marks.append(f'<path d="M{x - size:.1f},{y - size:.1f}l{2 * size:.1f},{2 * size:.1f}m0,{-2 * size:.1f}'
                         f'l{-2 * size:.1f},{2 * size:.1f}" stroke="{"#1d4f7a" if sunk else "#6b5b4b"}" '
                         f'stroke-width="1.6"/>')
            font = max(9.0, 10.5 * k)
        boxes.append((x - size, y - size, x + size, y + size))
        placed.append((t, alive, x, y, size, font))
    for t, alive, x, y, size, font in placed:
        text = t["name"]
        width = 0.56 * font * len(text)
        for dx, dy, anchor in ((size + 3, font * 0.35, "start"), (-size - 3, font * 0.35, "end"),
                               (0, -size - 3, "middle"), (0, size + font, "middle"),
                               (size + 2, -size - 1, "start"), (size + 2, size + font - 2, "start")):
            left = x + dx - (width if anchor == "end" else width / 2 if anchor == "middle" else 0)
            box = (left, y + dy - font * 0.85, left + width, y + dy + font * 0.2)
            inside = LEFT + 2 <= box[0] and box[2] <= LEFT + MAP - 2 and TOP + 2 <= box[1] and box[3] <= TOP + MAP - 2
            if inside and not any(_overlap(box, b) for b in boxes):
                boxes.append(box)
                style = 'font-style="italic" fill="#5a4a3a"' if not alive else 'fill="#1a1a1a"'
                weight = ' font-weight="bold"' if alive and t is r.chief else ""
                labels.append(f'<text x="{x + dx:.1f}" y="{y + dy:.1f}" font-size="{font:.1f}" '
                              f'text-anchor="{anchor}" {style}{weight} stroke="#fbf8f0" stroke-width="3" '
                              f'paint-order="stroke">{escape(text)}</text>')
                break
    return "\n".join(marks + labels)


def _overlap(a, b) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _grid(r: Region, half, scale, cx, cy) -> str:
    step = next(s for s in (25, 50, 100, 200, 250, 500, 1000) if half / s <= 6)
    out = []
    k = int(half // step)
    for n in range(-k, k + 1):
        if n == 0:
            continue
        x = cx + n * step * scale
        y = cy - n * step * scale
        out.append(f'M{x:.1f},{TOP}V{TOP + MAP}M{LEFT},{y:.1f}H{LEFT + MAP}')
    lines = f'<path d="{"".join(out)}" stroke="#5d4a36" stroke-opacity="0.18" stroke-width="0.7"/>'
    lines += (f'<path d="M{cx - 6:.1f},{cy:.1f}h12M{cx:.1f},{cy - 6:.1f}v12" stroke="#5d4a36" stroke-width="1"/>')
    ticks = []
    for n in range(-k, k + 1):
        x = cx + n * step * scale
        ticks.append(f'<text x="{x:.1f}" y="{TOP + MAP + 14}" font-size="10" text-anchor="middle" '
                     f'fill="#5d4a36">{n * step:+d}</text>')
        y = cy - n * step * scale
        ticks.append(f'<text x="{LEFT - 4}" y="{y + 3:.1f}" font-size="10" text-anchor="end" '
                     f'fill="#5d4a36">{n * step:+d}</text>')
    return lines + "\n" + "\n".join(ticks)


def _header(r: Region) -> str:
    sub = (f"A circle of {count(r.radius)} km round {abs(r.lat):.2f}° {'N' if r.lat >= 0 else 'S'}, "
           f"{abs(r.lon):.2f}° {'E' if r.lon >= 0 else 'W'}. Grid: km east and north of the centre; north is up.")
    return (f'<text x="{LEFT}" y="32" font-size="22" fill="#2b2118">{escape(_title(r))}</text>'
            f'<text x="{LEFT}" y="52" font-size="12" fill="#5d4a36">{escape(sub)}</text>')


def _legend(r: Region, realms, scale) -> str:
    y0 = TOP + MAP + 30
    out = []
    # scale bar
    km = next(s for s in (10, 20, 25, 50, 100, 200, 250, 500, 1000) if s * scale >= 90)
    px = km * scale
    out.append(f'<path d="M{LEFT},{y0}h{px:.1f}" stroke="#2b2118" stroke-width="3"/>'
               f'<path d="M{LEFT},{y0 - 4}v8M{LEFT + px:.1f},{y0 - 4}v8" stroke="#2b2118" stroke-width="1.2"/>'
               f'<text x="{LEFT}" y="{y0 + 16}" font-size="11" fill="#2b2118">{km} km</text>')
    # symbols
    x = LEFT + 160
    sym = [('<circle cx="{x}" cy="{y}" r="4" fill="#222"/>', "town"),
           ('<rect x="{xm}" y="{ym}" width="11" height="11" fill="#fff" stroke="#222" stroke-width="1.4"/>'
            '<circle cx="{x}" cy="{y}" r="2.6" fill="#222"/>', "capital"),
           ('<path d="M{xm},{ym}l7,7m0,-7l-7,7" stroke="#6b5b4b" stroke-width="1.6"/>', "ruin"),
           ('<path d="M{xm},{y}h18" stroke="#7a4b24" stroke-width="1.6" stroke-dasharray="7 3"/>', "road"),
           ('<path d="M{xm},{y}h18" stroke="#1d4f7a" stroke-width="1.6" stroke-dasharray="2 4"/>', "sea route"),
           ('<path d="M{xm},{y}h18" stroke="#5b2a6e" stroke-width="1.4" stroke-dasharray="5 3"/>', "border"),
           ('<path d="M{xm},{y}h18" stroke="#3a78b5" stroke-width="2"/>', "river"),
           ('<path d="M{x},{ym}l6,11h-12z" fill="#8e2c1a"/>', "volcano")]
    for k, (shape, label) in enumerate(sym):
        col, row = k % 4, k // 4
        sx, sy = x + col * 150, y0 - 4 + row * 22
        out.append(shape.format(x=sx + 6, y=sy, xm=sx, ym=sy - 5.5) +
                   f'<text x="{sx + 26}" y="{sy + 4}" font-size="11" fill="#2b2118">{label}</text>')
    # realms
    y = y0 + 52
    colours = {rid: REALM_COLOURS[k % len(REALM_COLOURS)] for k, rid in enumerate(
        [x_["id"] for x_ in r.realms] + [rid for rid in realms if rid not in [x_["id"] for x_ in r.realms]])}
    for k, rid in enumerate(realms[:8]):
        col, row = k % 2, k // 2
        sx, sy = LEFT + col * 460, y + row * 20
        out.append(f'<rect x="{sx}" y="{sy - 10}" width="14" height="12" fill="{colours.get(rid, "#888")}" '
                   f'fill-opacity="0.45" stroke="{colours.get(rid, "#888")}"/>'
                   f'<text x="{sx + 20}" y="{sy}" font-size="12" fill="#2b2118">{escape(r.realm_name(rid))}</text>')
    if len(realms) > 8:
        out.append(f'<text x="{LEFT}" y="{y + 4 * 20}" font-size="11" fill="#5d4a36">and {len(realms) - 8} more '
                   f'realms beyond the circle</text>')
    return "\n".join(out)
