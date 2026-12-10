'use strict';
// Map projections and ruled grids for the realm map.
//
// Everything on the map is kept in raster pixels (W x H, equirectangular). A projection moves that onto a "page" of the
// same width at the equator: a point's height depends only on its latitude, and its distance from the central meridian
// is shortened by a factor that also depends only on its latitude. So each row of a drawing has one factor, and the map
// can be turned to put any meridian in the middle (here: the one in the middle of the screen).
const Projection = (() => {
    const A1 = 1.340264, A2 = -0.081106, A3 = 0.000893, A4 = 0.003796, M = Math.sqrt(3) / 2;

    // up: the height of a latitude (radians; the equator's circle is 2π); wide: the width factor there
    const KINDS = {
        flat: { name: 'Flat (plate carrée)', limit: 90, up: lat => lat, wide: () => 1 },
        equalearth: {
            name: 'Equal Earth (true areas)', limit: 90,
            up: lat => { const t = Math.asin(M * Math.sin(lat)), t2 = t * t; return t * (A1 + A2 * t2 + t2 * t2 * t2 * (A3 + A4 * t2)) * M * A1; },
            wide: lat => { const t = Math.asin(M * Math.sin(lat)), t2 = t * t; return Math.cos(t) * A1 / (A1 + 3 * A2 * t2 + t2 * t2 * t2 * (7 * A3 + 9 * A4 * t2)); },
        },
        sinusoidal: { name: 'Sinusoidal (true areas, pointed)', limit: 90, up: lat => lat, wide: lat => Math.cos(lat) },
        mercator: {
            name: 'Mercator (true shapes)', limit: 82,
            up: lat => Math.log(Math.tan(Math.PI / 4 + Math.max(-1.55, Math.min(1.55, lat)) / 2)), wide: () => 1,
        },
    };

    /** The projection `id` for a W x H raster, or null for the flat map (which needs no moving). */
    function lens(id, W, H) {
        const kind = KINDS[id];
        if (!kind || id === 'flat') return null;
        const rad = py => (0.5 - py / H) * Math.PI, row = lat => (0.5 - lat / Math.PI) * H;
        const y = py => H / 2 - kind.up(rad(py)) * W / (2 * Math.PI);
        const edge = kind.limit * Math.PI / 180, first = row(edge), last = row(-edge);
        return {
            id, y, first, last, top: y(first), bottom: y(last),
            f: py => Math.max(1e-4, kind.wide(rad(py))),
            /** The raster row at page height Y, or NaN off the map. */
            inv(Y) {
                if (Y < this.top || Y > this.bottom) return NaN;
                let a = first, b = last;
                for (let k = 0; k < 24; k++) { const m = (a + b) / 2; if (y(m) < Y) a = m; else b = m; }
                return (a + b) / 2;
            },
        };
    }

    const wrap = (d, W) => ((d + W / 2) % W + W) % W - W / 2;

    /** A world picture (any size, equirectangular) drawn through the lens, a row of the screen at a time. */
    function warp(g, image, glass, view, canvas, mid, W, H) {
        const s = view.scale, kx = image.width / W, ky = image.height / H, start = ((mid - W / 2) % W + W) % W, first = W - start;
        const from = Math.max(0, Math.floor(view.y + glass.top * s)), to = Math.min(canvas.height, Math.ceil(view.y + glass.bottom * s));
        for (let Y = from; Y < to; Y++) {
            const py = glass.inv((Y + 0.5 - view.y) / s);
            if (Number.isNaN(py)) continue;
            const f = glass.f(py), left = canvas.width / 2 - W * f * s / 2, row = Math.min(image.height - 1, Math.floor(py * ky));
            g.drawImage(image, start * kx, row, first * kx, 1, left, Y, first * f * s + 0.5, 1);
            if (start > 0.01) g.drawImage(image, 0, row, start * kx, 1, left + first * f * s, Y, start * f * s, 1);
        }
    }

    /** The edge of the projected map, as a path in page units. */
    function outline(g, glass, mid, W) {
        const rows = Array.from({ length: 181 }, (_, k) => glass.first + (glass.last - glass.first) * k / 180);
        rows.forEach((py, k) => g[k ? 'lineTo' : 'moveTo'](mid - W / 2 * glass.f(py), glass.y(py)));
        for (const py of [...rows].reverse()) g.lineTo(mid + W / 2 * glass.f(py), glass.y(py));
        g.closePath();
    }

    /** The raster window [x0, x1, y0, y1] on a screen of `wide` x `high`, for a copy drawn at (ox, oy). */
    function visible(glass, mid, W, H, wide, high, ox, oy, s) {
        const across = Number.isFinite(wide) ? wide : 1e9;       // (an export's frame is the whole picture)
        if (!glass) return [-ox / s - 2, (across - ox) / s + 2, -oy / s - 2, (high - oy) / s + 2];
        const row = (Y, off) => { const py = glass.inv(Math.max(glass.top, Math.min(glass.bottom, Y))); return Number.isNaN(py) ? off : py; };
        const y0 = row(-oy / s, glass.first) - 2, y1 = row((high - oy) / s, glass.last) + 2;
        const narrowest = Math.min(glass.f(Math.max(0, y0)), glass.f(Math.min(H, y1)));
        const half = Math.min(W / 2, Number.isFinite(wide) ? wide / 2 / s / narrowest + 2 : W);
        return [mid - half, mid + half, y0, y1];
    }

    return { KINDS, lens, wrap, warp, outline, visible };
})();

// Grids of squares or hexagons. "On the globe", every cell covers about the same ground, so its lines bend and stretch
// with the projection; otherwise it is ruled on the page, regular to the eye and true in size only at the equator.
const Grid = (() => {
    let cache = null;

    /** Latitude and longitude every 30 degrees, as lines of raster points. */
    function graticule(W, H) {
        const lines = [];
        for (let lon = 0; lon <= 12; lon++) lines.push(Array.from({ length: 91 }, (_, k) => [lon / 12 * W, k / 90 * H]));
        for (let k = 1; k < 6; k++) lines.push(Array.from({ length: 181 }, (_, i) => [i / 180 * W, k / 6 * H]));
        return lines;
    }

    /** Squares `km` on a side on a planet of `radius` km: bands of one height, each cut into as many as fit round it. */
    function squares(km, radius, W, H) {
        const bands = Math.max(2, Math.round(Math.PI * radius / km)), lines = [];
        for (let b = 0; b <= bands; b++) {
            if (b > 0 && b < bands) lines.push(Array.from({ length: 181 }, (_, i) => [i / 180 * W, b / bands * H]));
            if (b === bands) break;
            const lat = Math.PI * (0.5 - (b + 0.5) / bands), n = Math.max(1, Math.round(2 * Math.PI * radius * Math.cos(lat) / km));
            for (let k = 0; k < n; k++) {
                const x = k / n * W;
                lines.push(Array.from({ length: 5 }, (_, i) => [x, (b + i / 4) / bands * H]));
            }
        }
        return lines;
    }

    /** Hexagons about `km` across, covering the whole globe (with twelve pentagons): the sides of the cells round the
     *  points of an icosahedron split n ways. */
    function hexes(km, radius, W, H) {
        const cells = 4 * Math.PI * radius * radius / (Math.sqrt(3) / 2 * km * km);
        const n = Math.max(1, Math.round(Math.sqrt(Math.max(0, cells - 2) / 10)));
        const t = (1 + Math.sqrt(5)) / 2;
        const corner = [[-1, t, 0], [1, t, 0], [-1, -t, 0], [1, -t, 0], [0, -1, t], [0, 1, t], [0, -1, -t], [0, 1, -t], [t, 0, -1], [t, 0, 1], [-t, 0, -1], [-t, 0, 1]];
        const faces = [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8],
                       [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]];
        const out = [], open = new Map();
        const place = v => [(Math.atan2(v[1], v[0]) / (2 * Math.PI) + 0.5) * W, (0.5 - Math.asin(v[2] / Math.hypot(...v)) / Math.PI) * H];
        const side = (p, q) => {
            let [ax, ay] = p, [bx, by] = q;
            if (bx - ax > W / 2) bx -= W; else if (ax - bx > W / 2) bx += W;
            out.push(ax, ay, bx, by);
        };
        for (const face of faces) {
            const [A, B, C] = face.map(i => corner[i]);
            const point = (i, j) => { const v = [0, 1, 2].map(k => A[k] + (B[k] - A[k]) * i / n + (C[k] - A[k]) * j / n), len = Math.hypot(...v); return v.map(c => c / len); };
            const mid = (a, b, c) => place([a[0] + b[0] + c[0], a[1] + b[1] + c[1], a[2] + b[2] + c[2]]);
            const up = new Map();
            for (let i = 0; i < n; i++) for (let j = 0; i + j < n; j++) up.set(i * (n + 1) + j, mid(point(i, j), point(i + 1, j), point(i, j + 1)));
            for (let i = 0; i < n; i++) {
                for (let j = 0; i + j < n - 1; j++) {
                    const down = mid(point(i + 1, j), point(i + 1, j + 1), point(i, j + 1));
                    side(down, up.get(i * (n + 1) + j)); side(down, up.get((i + 1) * (n + 1) + j)); side(down, up.get(i * (n + 1) + j + 1));
                }
            }
            // along the face's edges, the other triangle belongs to the face next door
            const rim = (a, b, centre) => {
                const key = [a, b].map(v => v.map(c => Math.round(c * 1e5)).join()).sort().join('|');
                const other = open.get(key);
                if (other) { side(other, centre); open.delete(key); } else open.set(key, centre);
            };
            for (let i = 0; i < n; i++) {
                rim(point(i, 0), point(i + 1, 0), up.get(i * (n + 1)));
                rim(point(0, i), point(0, i + 1), up.get(i));
                rim(point(i + 1, n - 1 - i), point(i, n - i), up.get(i * (n + 1) + n - 1 - i));
            }
        }
        return new Float32Array(out);
    }

    /** The grid on the globe: { lines } of points, or { sides } as x1, y1, x2, y2 in a row; kept until asked another. */
    function globe(shape, km, radius, W, H) {
        const key = [shape, km, radius, W, H].join();
        if (cache?.key !== key) {
            cache = { key, ...(shape === 'hex' ? { sides: hexes(km, radius, W, H) }
                : { lines: shape === 'square' ? squares(km, radius, W, H) : graticule(W, H) }) };
        }
        return cache;
    }

    /** A grid ruled on the page, cells `size` page units across, over the box: calls move and line. */
    function page(shape, size, left, top, right, bottom, move, line) {
        if (shape === 'square') {
            for (let x = Math.floor(left / size) * size; x <= right; x += size) { move(x, top); line(x, bottom); }
            for (let y = Math.floor(top / size) * size; y <= bottom; y += size) { move(left, y); line(right, y); }
            return;
        }
        const r = size / Math.sqrt(3), rise = 1.5 * r;             // pointed top and bottom, `size` from side to side
        for (let row = Math.floor(top / rise) - 1; row * rise <= bottom + r; row++) {
            const cy = row * rise, shift = row & 1 ? size / 2 : 0;
            for (let col = Math.floor((left - shift) / size) - 1; col * size + shift <= right + size; col++) {
                const cx = col * size + shift;
                move(cx - size / 2, cy + r / 2); line(cx - size / 2, cy - r / 2); line(cx, cy - r); line(cx + size / 2, cy - r / 2);
            }
        }
    }

    /**
     * Strokes a grid onto g, whose transform is the copy's (page units times s).
     * o: shape ('latlon' | 'square' | 'hex'), km, radius, truly, W, H, s, lens, mid, window, ink: [faint, strong].
     */
    function draw(g, o) {
        const { shape, W, H, s, lens, mid } = o, [x0, x1, y0, y1] = o.window;
        const size = o.km / (2 * Math.PI * o.radius) * W;          // a cell's width in page units, at the equator
        if (shape !== 'latlon' && size * s < 5) return;            // too fine to see from here
        const around = x => Projection.wrap(x - mid, W);
        const trace = line => {                                    // broken where it passes behind the globe
            let last = null;
            for (const [x, y] of line) {
                const d = lens ? around(x) : 0, X = lens ? mid + d * lens.f(y) : x, Y = lens ? lens.y(y) : y;
                if (last === null || Math.abs(d - last) > W / 2) g.moveTo(X, Y); else g.lineTo(X, Y);
                last = d;
            }
        };
        g.strokeStyle = o.ink[shape === 'latlon' ? 0 : 1]; g.lineWidth = 0.7 / s; g.setLineDash([]);
        g.beginPath();
        if (shape === 'latlon' || o.truly) {
            const grid = globe(shape, o.km, o.radius, W, H);
            const seen = (x, y) => y >= y0 - size && y <= y1 + size
                && (lens ? Math.abs(around(x)) <= (x1 - x0) / 2 + size * 4 : x >= x0 - size * 4 && x <= x1 + size * 4);
            if (grid.sides) {
                const p = grid.sides;
                for (let i = 0; i < p.length; i += 4) {
                    if (!seen(p[i], p[i + 1])) continue;
                    if (!lens) { g.moveTo(p[i], p[i + 1]); g.lineTo(p[i + 2], p[i + 3]); }
                    else trace([[p[i], p[i + 1]], [p[i + 2], p[i + 3]]]);
                }
            } else for (const line of grid.lines) trace(line);
        } else {
            const across = W / Math.max(1, Math.round(W / size));  // a whole number round the world, so copies meet
            const first = lens ? Math.max(lens.top, lens.y(Math.max(0, y0))) : Math.max(0, y0);
            const last = lens ? Math.min(lens.bottom, lens.y(Math.min(H, y1))) : Math.min(H, y1);
            const left = lens ? mid - Math.min(W / 2, x1 - mid) : Math.max(0, x0), right = lens ? mid + Math.min(W / 2, x1 - mid) : Math.min(W, x1);
            if (!lens) page(shape, across, left, first, right, last, (x, y) => g.moveTo(x, y), (x, y) => g.lineTo(x, y));
            else {                                                 // only the parts inside the map's edge
                let from = null;
                const inside = (x, y) => { const py = lens.inv(y); return !Number.isNaN(py) && Math.abs(x - mid) <= W / 2 * lens.f(py); };
                page(shape, across, left, first, right, last, (x, y) => { from = [x, y]; }, (x, y) => {
                    const parts = Math.max(1, Math.min(200, Math.ceil(Math.hypot(x - from[0], y - from[1]) / (across / 4))));
                    let drawing = false;
                    for (let k = 0; k <= parts; k++) {
                        const px = from[0] + (x - from[0]) * k / parts, py = from[1] + (y - from[1]) * k / parts;
                        if (inside(px, py)) { if (drawing) g.lineTo(px, py); else g.moveTo(px, py); drawing = true; } else drawing = false;
                    }
                    from = [x, y];
                });
            }
        }
        g.stroke();
    }

    return { globe, page, draw };
})();

if (typeof module !== 'undefined') module.exports = { Projection, Grid };
