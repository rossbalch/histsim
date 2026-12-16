'use strict';

// The realm map: the world seen from straight above (one degree of longitude as wide as one of latitude), drawn like
// an old atlas: parchment land, ink coasts with ripples, terrain symbols, rivers, faint realm shading, dashed borders,
// towns and names. It wraps east to west: scroll on in one direction and the world comes round again.
// All drawing is in the raster's pixels (2048 x 1024 for most worlds): x = (lon + 180) / 360 * W, y = (90 - lat) / 180 * H.

const $ = id => document.getElementById(id);
const SERIF = "'Palatino Linotype', 'Book Antiqua', Palatino, Georgia, serif";
const INK = '#4a3a28', PAPER = [239, 228, 200], HALO = 'rgba(239,228,200,0.88)';

async function get(path, type) {
    const response = await fetch(path);
    if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        const error = new Error(body.error || response.statusText);
        if (response.status === 503 && body.loading) error.loading = body;     // "still loading the saved history": a state, not a failure
        throw error;
    }
    return type ? new type(await response.arrayBuffer()) : response.json();
}

/** A number in [0, 1) from whole numbers: the same arguments, the same number (symbols never jump about). */
function hash(a, b, c = 0) {
    let h = (a * 374761393 + b * 668265263 + c * 2147483647) | 0;
    h = Math.imul(h ^ (h >>> 13), 1274126177);
    return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

// ── exporting (atlas-export.js): while a file is drawn, its own choices stand in for the checkboxes and the screen ──
let exporting = null;                 // { layers: {id: bool}, refHeight, base, shade, whole(ox, oy, s), images }
const on = id => exporting ? !!exporting.layers[id] : $(id).checked;
const refHeight = () => exporting ? exporting.refHeight : $('map').height;   // the screen height detail is judged by

/** A Path2D that remembers its points, so that it can be written out as SVG as well as drawn. */
class RecPath extends Path2D {
    constructor() { super(); this.d = []; }
    moveTo(x, y) { super.moveTo(x, y); this.d.push(0, x, y); }
    lineTo(x, y) { super.lineTo(x, y); this.d.push(1, x, y); }
    closePath() { super.closePath(); this.d.push(2, 0, 0); }
}

// ── the world, loaded once ──
let world, W, H, cellOf, elev, water, cells = {};
let paper = null;                     // the land and sea colours, W x H
let coast = null, ripples = [], lakes = null;   // Path2D in raster pixels
let landSoft = null, lakeSoft = null;          // the fields the coast and lakes are drawn from (for filled shapes)
let riverPaths = [];                  // [Path2D, width] by size class
let vents = [];                      // volcanoes: raster x, y and strength
let symbols = null;                   // candidate symbols (see placeSymbols)

// ── the year shown ──
let status = null, shown = { key: '', year: null, realms: [], byId: new Map(), places: [], owner: null };
let tint = null, borderPath = null, labels = [], realmLabel = null;
let view = { scale: 0, x: 0, y: 0 };

// ── the projection ──
let lens = null, mid = 0;             // null: the flat map; else the projection and the raster column kept in the middle
let riverLines = [];                  // the rivers as lists of raster points, by size class
const wrapX = d => ((d + W / 2) % W + W) % W - W / 2;
/** Where a raster point lies on the page, in raster pixels at the equator. */
const at = (px, py) => lens ? [mid + wrapX(px - mid) * lens.f(py), lens.y(py)] : [px, py];
/** Whether raster column x is in x0..x1 (on a projected map the window turns with the globe). */
const inX = (x, x0, x1, pad = 0) => lens ? Math.abs(wrapX(x - (x0 + x1) / 2)) <= (x1 - x0) / 2 + pad : x >= x0 - pad && x <= x1 + pad;
const leastScale = canvas => lens ? Math.min(canvas.height / (lens.bottom - lens.top), canvas.width / W) : canvas.height / H;
const mostScale = canvas => canvas.height / H * 250;
const centreColumn = canvas => (((canvas.width / 2 - view.x) / view.scale) % W + W) % W;

/** The raster point under screen point (x, y), or null off the map. */
function toRaster(x, y) {
    const s = view.scale;
    if (!lens) { const width = W * s; return [(((x - view.x) % width + width) % width) / s, (y - view.y) / s]; }
    const py = lens.inv((y - view.y) / s);
    if (Number.isNaN(py)) return null;
    const dx = (x - $('map').width / 2) / (s * lens.f(py));
    return Math.abs(dx) > W / 2 ? null : [((mid + dx) % W + W) % W, py];
}

/** A line of raster points into the current path, broken where it passes behind the globe. */
function trace(g, line) {
    let last = null;
    for (const [x, y] of line) {
        const d = lens ? wrapX(x - mid) : 0, [X, Y] = at(x, y);
        if (last === null || Math.abs(d - last) > W / 2) g.moveTo(X, Y); else g.lineTo(X, Y);
        last = d;
    }
}

/** The Koppen class name of each cell's code. */
const KOPPEN = ['Ocean', 'Af', 'Am', 'Aw', 'BWh', 'BWk', 'BSh', 'BSk', 'Cfa', 'Cfb', 'Cfc', 'Csa', 'Csb', 'Csc', 'Cwa', 'Cwb',
    'Cwc', 'Dfa', 'Dfb', 'Dfc', 'Dfd', 'Dsa', 'Dsb', 'Dsc', 'Dsd', 'Dwa', 'Dwb', 'Dwc', 'Dwd', 'ET', 'EF'];

/** Pale atlas colours for the land, by climate. */
function landColour(k) {
    if (k === 'Af' || k === 'Am') return [205, 214, 168];
    if (k === 'Aw') return [222, 216, 170];
    if (k === 'BWh') return [238, 220, 170];
    if (k === 'BWk') return [229, 217, 180];
    if (k.startsWith('BS')) return [231, 221, 178];
    if (k.startsWith('Cs')) return [225, 219, 176];
    if (k.startsWith('C')) return [214, 219, 176];
    if (k === 'Dfc' || k === 'Dfd' || k === 'Dsc' || k === 'Dsd' || k === 'Dwc' || k === 'Dwd') return [212, 216, 186];
    if (k.startsWith('D')) return [216, 220, 182];
    if (k === 'ET') return [221, 222, 208];
    if (k === 'EF') return [246, 246, 240];
    return PAPER;
}

// ── contours: marching squares, joined into lines and smoothed ──

/** Segments where `field` crosses `level` (sample (i, j) at pixel centre (i + .5, j + .5)); wraps east to west. */
function contour(field, level) {
    const out = [];
    const at = (i, j) => field[j * W + (i % W)];
    const cross = (a, b) => (level - a) / (b - a);
    for (let j = 0; j < H - 1; j++) {
        for (let i = 0; i < W; i++) {
            const a = at(i, j), b = at(i + 1, j), c = at(i + 1, j + 1), d = at(i, j + 1);
            const code = (a > level) | (b > level) << 1 | (c > level) << 2 | (d > level) << 3;
            if (code === 0 || code === 15) continue;
            const x = i + 0.5, y = j + 0.5;
            const top = [x + cross(a, b), y], right = [x + 1, y + cross(b, c)];
            const bottom = [x + cross(d, c), y + 1], left = [x, y + cross(a, d)];
            const pairs = {
                1: [left, top], 2: [top, right], 3: [left, right], 4: [right, bottom], 5: [left, top, right, bottom],
                6: [top, bottom], 7: [left, bottom], 8: [bottom, left], 9: [top, bottom], 10: [top, right, bottom, left],
                11: [right, bottom], 12: [right, left], 13: [top, right], 14: [left, top],
            }[code];
            for (let k = 0; k < pairs.length; k += 2) out.push(pairs[k][0], pairs[k][1], pairs[k + 1][0], pairs[k + 1][1]);
        }
    }
    return out;
}

/** Joins segments [x1, y1, x2, y2, ...] that meet end to end into polylines (arrays of x, y). */
function join(seg) {
    const n = seg.length / 4, key = (x, y) => Math.round(x * 8) * 65536 + Math.round(y * 8);
    const ends = new Map(), used = new Uint8Array(n), lines = [];
    const add = (k, v) => { const list = ends.get(k); if (list) list.push(v); else ends.set(k, [v]); };
    for (let s = 0; s < n; s++) { add(key(seg[4 * s], seg[4 * s + 1]), 2 * s); add(key(seg[4 * s + 2], seg[4 * s + 3]), 2 * s + 1); }
    const next = (x, y) => {
        for (const v of ends.get(key(x, y)) || []) if (!used[v >> 1]) return v;
        return -1;
    };
    for (let s = 0; s < n; s++) {
        if (used[s]) continue;
        used[s] = 1;
        const ahead = [seg[4 * s + 2], seg[4 * s + 3]], behind = [seg[4 * s], seg[4 * s + 1]];
        for (const part of [ahead, behind]) {             // grown from both ends; `behind` is reversed at the end
            for (;;) {
                const v = next(part[part.length - 2], part[part.length - 1]);
                if (v < 0) break;
                const t = v >> 1, far = (v & 1) ? 0 : 2;
                used[t] = 1;
                part.push(seg[4 * t + far], seg[4 * t + far + 1]);
            }
        }
        const line = [];
        for (let k = behind.length - 2; k >= 0; k -= 2) line.push(behind[k], behind[k + 1]);
        lines.push(line.concat(ahead));
    }
    return lines;
}

/** Chaikin's corner cutting: stair steps become curves. Closed lines stay closed. */
function smooth(line, rounds = 2) {
    for (let r = 0; r < rounds && line.length >= 6; r++) {
        const closed = Math.abs(line[0] - line[line.length - 2]) < 1e-6 && Math.abs(line[1] - line[line.length - 1]) < 1e-6;
        const out = closed ? [] : [line[0], line[1]];
        for (let k = 0; k + 3 < line.length; k += 2) {
            const [x0, y0, x1, y1] = [line[k], line[k + 1], line[k + 2], line[k + 3]];
            out.push(0.75 * x0 + 0.25 * x1, 0.75 * y0 + 0.25 * y1, 0.25 * x0 + 0.75 * x1, 0.25 * y0 + 0.75 * y1);
        }
        if (closed) out.push(out[0], out[1]); else out.push(line[line.length - 2], line[line.length - 1]);
        line = out;
    }
    return line;
}

function toPath(lines, minLength = 0) {
    const path = new RecPath();
    for (const line of lines) {
        if (line.length < minLength * 2) continue;
        path.moveTo(line[0], line[1]);
        for (let k = 2; k < line.length; k += 2) path.lineTo(line[k], line[k + 1]);
    }
    return path;
}

/** A 3 x 3 box blur, wrapping east to west. */
function blur(field, times = 1) {
    let a = field, b = new Float32Array(W * H);
    for (let t = 0; t < times; t++) {
        for (let j = 0; j < H; j++) {
            for (let i = 0; i < W; i++) {
                let sum = 0, n = 0;
                for (let dj = -1; dj <= 1; dj++) {
                    const jj = j + dj;
                    if (jj < 0 || jj >= H) continue;
                    for (let di = -1; di <= 1; di++) { sum += a[jj * W + (i + di + W) % W]; n++; }
                }
                b[j * W + i] = sum / n;
            }
        }
        [a, b] = [b, a];
    }
    return a;
}

/** Chamfer distance (pixels) from every pixel to the nearest pixel where `inside` is false, wrapping east to west. */
function distance(inside) {
    const d = new Float32Array(W * H), far = 1e6, D = Math.SQRT2;
    for (let i = 0; i < W * H; i++) d[i] = inside(i) ? far : 0;
    const pass = (j0, j1, dj, i0, i1, di) => {
        for (let j = j0; j !== j1; j += dj) {
            for (let i = i0; i !== i1; i += di) {
                const p = j * W + i;
                if (!d[p]) continue;
                let best = d[p];
                const back = (i - di + W) % W;
                best = Math.min(best, d[j * W + back] + 1);
                const pj = j - dj;
                if (pj >= 0 && pj < H) {
                    best = Math.min(best, d[pj * W + i] + 1, d[pj * W + back] + D, d[pj * W + (i + di + W) % W] + D);
                }
                d[p] = best;
            }
        }
    };
    for (let turn = 0; turn < 2; turn++) {          // (twice, so that what is found at one edge reaches the other)
        pass(0, H, 1, 0, W, 1);
        pass(H - 1, -1, -1, W - 1, -1, -1);
    }
    return d;
}

// ── the climate of every pixel ──
// A small island can lie wholly inside a cell of the sea, which has no climate: it takes that of the nearest land.
let climateOf = null, landRanks = null;
function spreadClimate() {
    climateOf = new Int32Array(W * H);
    const done = new Uint8Array(W * H), queue = new Int32Array(W * H);
    let head = 0, tail = 0;
    for (let p = 0; p < W * H; p++) {
        const c = cellOf[p];
        climateOf[p] = c;
        if (cells.koppen[c] > 0 && !Number.isNaN(cells.relief[c])) { done[p] = 1; queue[tail++] = p; }
    }
    while (head < tail) {
        const p = queue[head++], x = p % W;
        for (const q of [p - x + (x + 1) % W, p - x + (x + W - 1) % W, p - W, p + W]) {
            if (q < 0 || q >= W * H || done[q]) continue;
            done[q] = 1; climateOf[q] = climateOf[p]; queue[tail++] = q;
        }
    }
}

// ── the base picture ──

function buildPaper() {
    const image = new ImageData(W, H), px = image.data;
    const seaDepth = distance(i => water[i] === 1);
    for (let j = 0; j < H; j++) {
        const squeeze = Math.max(0.2, Math.cos((0.5 - (j + 0.5) / H) * Math.PI));
        for (let i = 0; i < W; i++) {
            const p = j * W + i, grain = (hash(i, j) - 0.5) * 7;
            let rgb;
            if (water[p] === 1) {
                const deep = Math.min(1, seaDepth[p] / 40);
                rgb = [206 - 26 * deep, 222 - 20 * deep, 222 - 12 * deep];
            } else if (water[p] === 2) {
                rgb = [196, 216, 218];
            } else {
                const c = climateOf[p], k = KOPPEN[cells.koppen[c]] || 'Ocean';
                rgb = landColour(k);
                const e = Math.max(0, elev[p]);
                const brown = Math.min(0.35, e / 9000);                         // high ground a little browner
                rgb = [rgb[0] * (1 - brown) + 196 * brown, rgb[1] * (1 - brown) + 176 * brown, rgb[2] * (1 - brown) + 140 * brown];
                const dx = (elev[j * W + (i + 1) % W] - elev[j * W + (i + W - 1) % W]) / squeeze;
                const dy = (j > 0 && j < H - 1) ? elev[p + W] - elev[p - W] : 0;
                const k2 = $('relief').checked ? Math.min(1.06, Math.max(0.86, 1 + (dx + dy) / 6000)) : 1;
                rgb = rgb.map(v => v * k2);
            }
            px[4 * p] = rgb[0] + grain; px[4 * p + 1] = rgb[1] + grain; px[4 * p + 2] = rgb[2] + grain; px[4 * p + 3] = 255;
        }
    }
    paper = new OffscreenCanvas(W, H);
    paper.getContext('2d').putImageData(image, 0, 0);

    // the coast from the land share blurred (smooth, not the pixels' steps); ripples from the distance off shore
    const land = new Float32Array(W * H);
    for (let i = 0; i < W * H; i++) land[i] = water[i] === 1 ? 0 : 1;
    const soft = blur(land, 2);
    landSoft = soft;
    coast = toPath(join(contour(soft, 0.5)).map(l => smooth(l, 1)), 4);
    const off = blur(seaDepth, 2);
    ripples = [2.6, 5.5, 9.5].map(level => toPath(join(contour(off, level)).map(l => smooth(l, 1)), 6));
    const lake = new Float32Array(W * H);
    for (let i = 0; i < W * H; i++) lake[i] = water[i] === 2 ? 1 : 0;
    lakeSoft = blur(lake, 1);
    lakes = toPath(join(contour(lakeSoft, 0.5)).map(l => smooth(l, 1)), 3);
}

/** One reach of a river (in raster pixels): stopped at the shore, and winding the same way every time. */
function reach(path, x0, y0, x1, y1, depth = 3) {
    const wet = (x, y) => water[Math.min(H - 1, Math.max(0, Math.floor(y))) * W + Math.min(W - 1, Math.max(0, Math.floor(x)))] === 1;
    const from = wet(x0, y0), to = wet(x1, y1);
    if (from && to) return;
    if (from !== to) {                                   // end at the shore
        let a = 0, b = 1;
        for (let k = 0; k < 6; k++) { const m = (a + b) / 2; if (wet(x0 + (x1 - x0) * m, y0 + (y1 - y0) * m) === from) a = m; else b = m; }
        if (from) { x0 += (x1 - x0) * b; y0 += (y1 - y0) * b; } else { x1 = x0 + (x1 - x0) * a; y1 = y0 + (y1 - y0) * a; }
    }
    path.moveTo(x0, y0);
    const wander = (ax, ay, bx, by, depth) => {
        if (!depth) { path.lineTo(bx, by); return; }
        const t = Math.sin(ax * 127.1 + ay * 311.7 + bx * 74.7 + by * 53.3) * 43758.5453, off = (t - Math.floor(t) - 0.5) * 0.45;
        const mx = (ax + bx) / 2 - (by - ay) * off, my = (ay + by) / 2 + (bx - ax) * off;
        wander(ax, ay, mx, my, depth - 1); wander(mx, my, bx, by, depth - 1);
    };
    wander(x0, y0, x1, y1, depth);
}

let riverData = null, riverDepth = 3;
/** How many times a reach of river is bent in two: more as the view comes closer, so a close river still winds. */
const riverDepthFor = zoom => zoom > 10 ? 5 : zoom > 4 ? 4 : 3;      // (deeper still makes paths too large to draw)
/** The width of a river on screen, as a multiple of its class width: as before up to a zoom of 4, then still growing. */
const riverBoost = zoom => zoom <= 4 ? Math.min(1.6, 0.8 + 0.2 * zoom) : 1.6 + 0.75 * Math.log2(zoom / 4);

function buildRivers(r, depth = riverDepth) {
    riverData = r; riverDepth = depth;
    const groups = [[30, 150, 0.6], [150, 800, 0.9], [800, 4000, 1.3], [4000, Infinity, 1.8]];
    riverLines = [];
    riverPaths = groups.map(([low, high, width]) => {
        const path = new RecPath(), lines = [];
        const record = { moveTo: (x, y) => { lines.push([[x, y]]); path.moveTo(x, y); }, lineTo: (x, y) => { lines[lines.length - 1].push([x, y]); path.lineTo(x, y); } };
        riverLines.push(lines);
        for (let k = 0; k + 1 < r.start.length; k++) {
            for (let i = r.start[k] + 1; i < r.start[k + 1]; i++) {
                const q = r.flow[i];
                if (q < low || q >= high || Math.abs(r.lon[i] - r.lon[i - 1]) > 180) continue;
                reach(record, (r.lon[i - 1] + 180) / 360 * W, (90 - r.lat[i - 1]) / 180 * H, (r.lon[i] + 180) / 360 * W, (90 - r.lat[i]) / 180 * H, depth);
            }
        }
        return { path, width, low };
    });
}

// ── routes: roads, sea routes and the busiest trade routes of the year shown (served with the year's places) ──
// Each route is a list of [lat, lon] points; `flow` is how busy it is (0 to 1 or so), `sea` a short crossing by boat, and
// `lane` 2 or 3 a long lane of sailing or ocean-going ships. Built once for each year as lines of raster points.
const ROUTE_STYLES = [
    { id: 'land', layer: 'roads', colour: '#8c5a2b', dash: [], word: 'Roads' },
    { id: 'sea', layer: 'seaRoutes', colour: '#2f7391', dash: [4, 3], word: 'Boat crossings' },
    { id: 2, layer: 'seaRoutes', colour: '#1f9070', dash: [9, 4], word: 'Sailing lanes' },
    { id: 3, layer: 'seaRoutes', colour: '#8040b0', dash: [9, 4], word: 'Ocean lanes' },
];
// Routes are ranked by how busy they are, within their own kind, and shown in four bands: the busiest few at every zoom, and
// the lesser ones only as the view comes close enough to have room for them (so the picture holds a few great roads from far
// off and fills in as it nears). [share of the kind's routes at the top of the band, width in pixels]; the least zoom of
// each band, from the lowest, is in ROUTE_ZOOM.
const ROUTE_RANKS = [[0.5, 0.45], [0.2, 0.6], [0.14, 0.85], [0.06, 1.2]];
const ROUTE_ZOOM = { land: [14, 6, 2.5, 0], sea: [10, 4, 1.5, 0], 2: [2, 0.8, 0, 0], 3: [2, 0.8, 0, 0] };
let routeSets = [];                                // [{ style, band, lines, path }]

function buildRoutes(routes) {
    routeSets = [];
    const kindOf = r => r.lane ? r.lane : r.sea ? 'sea' : 'land';
    for (const style of ROUTE_STYLES) {
        const flows = (routes ?? []).filter(r => kindOf(r) === style.id && r.path?.length).map(r => r.flow).sort((a, b) => a - b);
        let below = 0;                                  // (a band is the routes between two ranks of the kind's busyness)
        const starts = ROUTE_RANKS.map(([part]) => { const q = below; below += part; return flows.length ? flows[Math.min(flows.length - 1, Math.floor(flows.length * q))] : 0; });
        for (let b = 0; b < ROUTE_RANKS.length; b++) {
            const band = [starts[b], b + 1 < starts.length ? starts[b + 1] : Infinity, ROUTE_RANKS[b][1], ROUTE_ZOOM[style.id][b]];
            const lines = [];
            for (const r of routes ?? []) {
                if (kindOf(r) !== style.id || !(r.flow >= band[0] && r.flow < band[1]) || !r.path?.length) continue;
                let line = null, lastLon = null;
                for (const [lat, lon] of r.path) {
                    if (lastLon === null || Math.abs(lon - lastLon) > 180 || !line) { line = []; lines.push(line); }
                    line.push([(lon + 180) / 360 * W, (90 - lat) / 180 * H]);
                    lastLon = lon;
                }
            }
            const path = new RecPath();
            for (const line of lines) if (line.length > 1) { path.moveTo(...line[0]); for (let k = 1; k < line.length; k++) path.lineTo(...line[k]); }
            routeSets.push({ style, band, lines: lines.filter(l => l.length > 1), path, busy: b === ROUTE_RANKS.length - 1 });
        }
    }
}

/** The slider's multiplier on every route's width: a quarter at the left, 1 in the middle, 4 times at the right (kept between visits). */
const routeWidthScale = () => Math.pow(2, (+$('routeWidth').value - 50) / 25);
function drawRoutes(g, s, window_) {
    const zoom = s * H / refHeight();
    const roads = $('roads').checked, sea = $('seaRoutes').checked, trade = $('tradeRoutes').checked;
    if (!routeSets.length || !(roads || sea || trade)) return;
    const [wx0, wx1, wy0, wy1] = window_;
    const pathOf = set => {
        if (!lens) return set.path;
        const path = new RecPath();
        for (const line of set.lines) if (line[0][1] >= wy0 - 40 && line[0][1] <= wy1 + 40 && inX(line[0][0], wx0, wx1, 40)) trace(path, line);
        return path;
    };
    g.save();
    g.lineJoin = 'round'; g.lineCap = 'round';
    for (const set of routeSets) {
        if (zoom < set.band[3] || !set.lines.length) continue;
        const on_ = $(set.style.layer).checked;
        if (!on_ && !(trade && set.busy)) continue;
        const path = pathOf(set), boost = Math.min(1.25, 1 + 0.04 * Math.sqrt(Math.max(zoom, 0))) * routeWidthScale();
        const width = (set.band[2] + (typeof set.style.id === 'number' ? 0.5 : 0)) * boost / s;
        if (on_) { g.setLineDash([]); g.globalAlpha = 1; g.strokeStyle = 'rgba(247, 240, 220, 0.45)'; g.lineWidth = width * 1.8; g.stroke(path); }   // a pale edge lifts the line off the land
        if (trade && set.busy) { g.setLineDash([]); g.strokeStyle = 'rgba(232, 176, 48, 0.75)'; g.lineWidth = width * 3.2; g.stroke(path); }
        if (on_) {
            g.setLineDash(set.style.dash.map(d => d / s * Math.pow(boost / routeWidthScale(), 1) * Math.sqrt(routeWidthScale()))); g.strokeStyle = set.style.colour; g.globalAlpha = set.busy ? 1 : 0.9;
            g.lineWidth = width; g.stroke(path); g.globalAlpha = 1;
        }
    }
    g.restore();
}

// ── closer detail: zoomed in, the land is drawn afresh at the screen's own resolution (see detail.js) ──
// Coasts (down to the smallest island), lakes, realm borders and shading, relief and height contours.
const CONTOUR = 400;                              // metres between contour lines
function renderClose(src, canvas, view) {
    const s = view.scale, step = src.step ?? (canvas.width * canvas.height > 2500000 ? 2 : 1);
    const w = Math.ceil(canvas.width / step), h = Math.ceil(canvas.height / step);
    const out = new OffscreenCanvas(w, h), g = out.getContext('2d'), image = g.createImageData(w, h), px = image.data;
    const finest = FINEST(s);
    const kinds = new Uint8Array(w * h), height = new Float32Array(w * h), owner = new Int32Array(w * h);
    const colour = new Map(), land = k => { let c = colour.get(k); if (!c) colour.set(k, c = landColour(KOPPEN[k] || 'Ocean')); return c; };
    for (let j = 0; j < h; j++) {
        const page = (j * step - view.y) / s, mv = src.lens ? src.lens.inv(page) : page, narrow = src.lens && mv >= 0 ? src.lens.f(mv) : 1;
        for (let i = 0; i < w; i++) {
            const q = j * w + i;
            const dx = src.lens ? (i * step - canvas.width / 2) / (s * narrow) : 0;
            if (!(mv >= 0 && mv < H) || Math.abs(dx) > W / 2) { kinds[q] = 255; continue; }
            const mu = (((src.lens ? src.mid + dx : (i * step - view.x) / s) % W) + W) % W;
            const u = mu + 0.9 * Detail.fractal(mu, mv, 11, finest, W) - 0.5, v = mv + 0.9 * Detail.fractal(mu, mv, 71, finest, W) - 0.5;
            const x0 = Math.floor(u), y0 = Math.max(0, Math.min(H - 1, Math.floor(v))), y1 = Math.min(H - 1, y0 + 1);
            const fx = u - x0, fy = Math.max(0, Math.min(1, v - y0)), xa = (x0 + W) % W, xb = (x0 + 1 + W) % W;
            const at = [y0 * W + xa, y0 * W + xb, y1 * W + xa, y1 * W + xb];
            const weight = [(1 - fx) * (1 - fy), fx * (1 - fy), (1 - fx) * fy, fx * fy];
            let sea = 0, lake = 0, e = 0, rough = 0;
            for (let k = 0; k < 4; k++) { if (water[at[k]] === 1) sea += weight[k]; else if (water[at[k]] === 2) lake += weight[k]; e += weight[k] * elev[at[k]]; }
            const kind = sea > 0.5 ? 1 : sea + lake > 0.5 ? 2 : 0;
            kinds[q] = kind;
            if (kind) continue;
            for (let k = 0; k < 4; k++) rough = Math.max(rough, Math.abs(elev[at[k]] - e));
            let r = 0, gr = 0, b = 0, total = 0, best = -1;
            for (let k = 0; k < 4; k++) {
                if (water[at[k]]) continue;
                const c = land(cells.koppen[climateOf[at[k]]]), t = weight[k] + 1e-6;
                r += c[0] * t; gr += c[1] * t; b += c[2] * t; total += t;
                if (t > best) { best = t; owner[q] = src.label ? src.label[at[k]] : 0; }
            }
            height[q] = Math.max(1, e + (50 + 0.9 * rough) * Detail.fractal(mu * 2, mv * 2, 131, finest, W * 2));
            if (total) { px[4 * q] = r / total; px[4 * q + 1] = gr / total; px[4 * q + 2] = b / total; }
            else { px[4 * q] = 226; px[4 * q + 1] = 212; px[4 * q + 2] = 172; }
        }
    }
    const run = 1500 / Math.max(1, s / step), tints = new Map();
    const smooth = soften(height, kinds, w, h, 6);
    for (let j = 0; j < h; j++) {
        for (let i = 0; i < w; i++) {
            const q = j * w + i, kind = kinds[q];
            if (kind === 255) continue;
            let rgb;
            const shore = (i > 0 && !kinds[q - 1] !== !kind) || (i + 1 < w && !kinds[q + 1] !== !kind)
                || (j > 0 && !kinds[q - w] !== !kind) || (j + 1 < h && !kinds[q + w] !== !kind);
            if (kind) rgb = shore ? [92, 74, 54] : kind === 2 ? [196, 216, 218] : [204, 220, 221];
            else {
                const e = height[q], high = Math.min(0.6, e / 5000);      // higher ground browner
                rgb = [px[4 * q] * (1 - high) + 176 * high, px[4 * q + 1] * (1 - high) + 146 * high, px[4 * q + 2] * (1 - high) + 108 * high];
                const m = smooth[q];
                const l = i > 0 && !kinds[q - 1] ? smooth[q - 1] : m, r = i + 1 < w && !kinds[q + 1] ? smooth[q + 1] : m;
                const up = j > 0 && !kinds[q - w] ? smooth[q - w] : m, down = j + 1 < h && !kinds[q + w] ? smooth[q + w] : m;
                const shade = src.shade ? Math.min(1.07, Math.max(0.89, 1 + 0.7 * (r - l + down - up) / run)) : 1;   // lit from the north-west
                rgb = rgb.map(c => c * shade);
                if (src.label && src.tint && owner[q]) {
                    let c = tints.get(owner[q]);
                    if (!c) tints.set(owner[q], c = realmColour(owner[q] - 1));
                    rgb = rgb.map((v, k) => v * 0.9 + c[k] * 0.1);
                }
                const band = Math.floor(smooth[q] / CONTOUR);
                if (src.contours && ((i + 1 < w && !kinds[q + 1] && Math.floor(smooth[q + 1] / CONTOUR) !== band) || (j + 1 < h && !kinds[q + w] && Math.floor(smooth[q + w] / CONTOUR) !== band)))
                    rgb = rgb.map((v, k) => v * 0.72 + [110, 82, 52][k] * 0.28);
                if (shore) rgb = [92, 74, 54];
                if (src.label && src.borders && ((i + 1 < w && !kinds[q + 1] && owner[q + 1] !== owner[q]) || (j + 1 < h && !kinds[q + w] && owner[q + w] !== owner[q])
                    || (i > 0 && !kinds[q - 1] && owner[q - 1] !== owner[q]))) rgb = [122, 43, 43];
            }
            const grain = (hash(i, j) - 0.5) * 6;
            px[4 * q] = rgb[0] + grain; px[4 * q + 1] = rgb[1] + grain; px[4 * q + 2] = rgb[2] + grain; px[4 * q + 3] = 255;
        }
    }
    g.putImageData(image, 0, 0);
    return out;
}

/** The mean of the land heights within `reach` pixels, across then down. */
function soften(height, kinds, w, h, reach) {
    const pass = (from, count, length, step, stride) => {
        const to = new Float32Array(from);
        for (let a = 0; a < count; a++) {
            const first = a * stride;
            let sum = 0, n = 0;
            const take = (b, sign) => { const q = first + b * step; if (b >= 0 && b < length && !kinds[q]) { sum += sign * from[q]; n += sign; } };
            for (let b = 0; b < reach; b++) take(b, 1);
            for (let b = 0; b < length; b++) {
                take(b + reach, 1); take(b - reach - 1, -1);
                if (n) to[first + b * step] = sum / n;
            }
        }
        return to;
    };
    return pass(pass(height, h, w, 1, w), w, h, w, 1);
}

// ── terrain symbols ──
const SYM = { mountain: 1, peak: 2, hill: 3, conifer: 4, broadleaf: 5, jungle: 6, grass: 7, dunes: 8, marsh: 9, ice: 10, field: 11 };
const TREES = new Set([SYM.conifer, SYM.broadleaf, SYM.jungle]);

/** What is drawn for a symbol on cell c in the year shown: a felled tree leaves a field, or nothing. */
function standing(kind, c, seed) {
    if (!TREES.has(kind)) return kind;
    if ((seed * 7.31) % 1 < (shown.cleared?.[c] ?? 0)) return (seed * 13.7) % 1 < 0.55 ? SYM.field : 0;
    return shared ? treeOf(c, seed) || kind : kind;      // the tree of the climate, from the shared symbol set
}

// ── the symbols shared with the region map and the town plans (symbols.json) ──
let shared = null;
const sharedPaths = {};
/** The tree the rules give for cell c's mean temperature and rain, chosen among those that fit by the chance seed. */
function treeOf(c, seed) {
    const t = cells.temp[c], rain = cells.rain[c] * 12;
    const fits = shared.rules.filter(r => t >= r.temp[0] && t <= r.temp[1] && rain >= r.rain[0] && rain <= r.rain[1]);
    let at = seed * fits.reduce((a, r) => a + r.weight, 0);
    for (const r of fits) { if (at < r.weight) return r.tree; at -= r.weight; }
    return fits.length ? fits[fits.length - 1].tree : '';
}
/** A shared symbol standing at (x, y), about s pixels across. */
function sharedSymbol(g, id, x, y, s, seed) {
    const def = shared.symbols[id];
    if (!def) return;
    const paths = sharedPaths[id] ??= def.parts.map(p => new Path2D(p.d));
    const colours = def.variants[Math.floor(seed * 7.7) % def.variants.length];
    const pick = c => c === 'ink' ? shared.ink : c?.[0] === '@' ? colours[+c.slice(1)] : c;
    g.save();
    g.translate(x, y); g.scale(s * 0.05, s * 0.05);
    g.lineCap = g.lineJoin = 'round';
    def.parts.forEach((p, k) => {
        g.globalAlpha = p.opacity ?? 1;
        if (p.fill) { g.fillStyle = pick(p.fill); g.fill(paths[k]); }
        if (p.stroke) { g.strokeStyle = pick(p.stroke); g.lineWidth = p.sw ?? 1; g.stroke(paths[k]); }
    });
    g.restore();
}
const SPACING = [16, 8, 4, 2];                  // raster pixels between candidates, coarse to fine

/** Where symbols may stand, at four densities; the view draws the levels whose spacing is wide enough on screen. */
const score = c => cells.relief[c] + 0.1 * Math.max(0, cells.elevation[c] - 500);
let ranks = null;                                  // the scores above which land counts as hill, mountain, peak

/** What stands on a cell: from its relief, its climate and the chance r. `flat`: leaving mountains and hills out. */
function symbolKind(c, r, flat = false) {
    const { PEAK, MOUNTAIN, HILL } = ranks, k = KOPPEN[cells.koppen[c]] || 'Ocean';
    const rain = cells.rain[c] * 12, m = score(c), wet = cells.wetland[c];
    let kind = 0;
    if (k === 'EF') kind = r < 0.35 ? SYM.ice : 0;
    else if (!flat && m >= PEAK) kind = SYM.peak;
    else if (!flat && m >= MOUNTAIN) kind = SYM.mountain;
    else if (wet > 0.35 && cells.relief[c] < 120) kind = r < 0.6 ? SYM.marsh : 0;
    else if (!flat && m >= HILL) kind = r < 0.75 ? SYM.hill : 0;
    else if (k === 'Af' || k === 'Am') kind = r < 0.92 ? SYM.jungle : 0;
    else if (k === 'Aw') kind = r < 0.3 ? SYM.broadleaf : r < 0.65 ? SYM.grass : 0;
    else if (k === 'BWh') kind = r < 0.3 ? SYM.dunes : 0;
    else if (k === 'BWk') kind = r < 0.12 ? SYM.grass : r < 0.22 ? SYM.dunes : 0;
    else if (k.startsWith('BS')) kind = r < 0.35 ? SYM.grass : 0;
    else if (k.startsWith('Cs')) kind = r < 0.35 ? SYM.broadleaf : r < 0.55 ? SYM.grass : 0;
    else if (k.startsWith('C')) kind = rain > 650 ? (r < 0.7 ? SYM.broadleaf : 0) : (r < 0.35 ? SYM.grass : 0);
    else if (/^D..[cd]$/.test(k) || k === 'Dfc' || k === 'Dfd') kind = rain > 300 ? (r < 0.75 ? SYM.conifer : 0) : (r < 0.3 ? SYM.grass : 0);
    else if (k.startsWith('D')) kind = rain > 450 ? (r < 0.4 ? SYM.broadleaf : r < 0.72 ? SYM.conifer : 0) : (r < 0.35 ? SYM.grass : 0);
    else if (k === 'ET') kind = r < 0.3 ? SYM.grass : 0;
    return kind;
}

// ── symbols close up: made for what is on the screen, ever finer, on the same coast as the close picture ──
/** The place of the symbol in square (i, j) of a grid `step` map pixels wide. A finer grid keeps the coarser one's
 *  symbols where they are and adds new ones round them, so nothing jumps as the view comes closer. */
function spot(i, j, step) {
    if (step < 2) {
        const parent = spot(Math.floor(i / 2), Math.floor(j / 2), step * 2);
        if (Math.floor(parent.x / step) === i && Math.floor(parent.y / step) === j) return parent;
    }
    const s = Math.round(1000 * step);
    return { x: (i + 0.5 + (hash(i, j, s + 1) - 0.5) * 0.8) * step, y: (j + 0.5 + (hash(i, j, s + 2) - 0.5) * 0.8) * step,
        r: hash(i, j, s + 3), seed: hash(i, j, s + 4) };
}

/** The land pixel a point of the map looks at in the close picture (-1: water). */
function landUnder(x, y, finest) {
    const u = x + 0.9 * Detail.fractal(x, y, 11, finest, W) - 0.5, v = y + 0.9 * Detail.fractal(x, y, 71, finest, W) - 0.5;
    const x0 = Math.floor(u), y0 = Math.max(0, Math.min(H - 1, Math.floor(v))), y1 = Math.min(H - 1, y0 + 1);
    const fx = u - x0, fy = Math.max(0, Math.min(1, v - y0)), xa = (x0 + W) % W, xb = (x0 + 1 + W) % W;
    const at = [y0 * W + xa, y0 * W + xb, y1 * W + xa, y1 * W + xb];
    const weight = [(1 - fx) * (1 - fy), fx * (1 - fy), (1 - fx) * fy, fx * fy];
    let wet = 0, best = -1, most = 0;
    for (let k = 0; k < 4; k++) {
        if (water[at[k]]) wet += weight[k];
        else if (weight[k] >= most) { most = weight[k]; best = at[k]; }
    }
    return wet > 0.5 ? -1 : best;
}

const FINEST = s => Math.min(64, Math.max(2, s / 1.5));     // the finest noise of the close picture at this zoom

// Mountains and hills are particular places: close up they are the same ones as further out, drawn larger, never more.
// Only what grows on the ground (woods, grass, dunes, marsh) gets finer as the view comes closer.
const RELIEF = { [SYM.peak]: 1.15, [SYM.mountain]: 1, [SYM.hill]: 0.7 };

// ── woods: a fused canopy under the trees, so a forest reads as one mass with a scalloped edge and not as scattered trees ──
const WOODS = new Set(['broadleaf', 'conifer', 'jungle', 'birch', 'bamboo']);
/** Trees are drawn smaller than the mountains and hills beside them (the symbol set draws them life-size for the other maps). */
const TREE_ART = ['palm', 'acacia', 'cactus', 'scrub', 'olive', 'cypress', 'tundra', 'broadleaf', 'conifer', 'jungle', 'birch', 'bamboo'];
const TREE_SCALE = 0.6;
/** Mountains and hills are drawn larger than their grid spacing alone gives, so they stand over the trees beside them. */
const RELIEF_SCALE = 1.35;
/** How wide (screen pixels) a volcano is drawn at scale s, from its strength v. */
const ventSize = (s, v) => Math.max(14, Math.min(46, s * 7)) * (0.85 + 0.3 * v);
/** Whether (x, y) lies under a volcano's cone: the ground beneath a vent is the volcano's, so mountains, hills and trees give way to it. */
function underVolcano(x, y, s, reach) {
    for (const [vx, vy, v] of vents) {
        const r = ventSize(s, v) * reach / s;
        if (Math.abs(y - vy) < r && Math.abs(lens ? wrapX(x - vx) : x - vx) < r) return true;
    }
    return false;
}
/** Whether the climate of cell c grows trees thickly enough to join into a wood. */
function thick(c) {
    const k = KOPPEN[cells.koppen[c]] || '', rain = cells.rain[c] * 12;
    return k === 'Af' || k === 'Am' || (k[0] === 'D' && rain > 300) || (k[0] === 'C' && k[1] !== 's' && rain > 650);
}
/** Fused crowns (one outline round all, then the fill) under the thick-wood trees of `items` = [screen x, screen y, tree, size, seed, cell]. */
function canopy(g, items) {
    if (!shared) return;
    const wood = items.filter(([, , what, , , c]) => typeof what === 'string' && WOODS.has(what) && thick(c));
    const reach = wood.reduce((m, it) => Math.max(m, it[3]), 0) * 1.3 || 1, near = new Map();
    for (const it of wood) { const k = Math.floor(it[0] / reach) + ',' + Math.floor(it[1] / reach); (near.get(k) ?? near.set(k, []).get(k)).push(it); }
    const paths = new Map();
    for (const it of wood) {
        const [x, y, what, full, seed] = it, size = full * TREE_SCALE, gx = Math.floor(x / reach), gy = Math.floor(y / reach);
        let others = 0;                                  // a lone tree stands alone: only trees with company join a wood
        for (let dx = -1; dx <= 1 && others < 2; dx++) for (let dy = -1; dy <= 1; dy++) {
            for (const o of near.get((gx + dx) + ',' + (gy + dy)) ?? []) if (o !== it && Math.hypot(o[0] - x, o[1] - y) < full * 1.3 && ++others >= 2) break;
        }
        if (others < 2) continue;
        const def = shared.symbols[what];
        const colour = def?.variants?.[1]?.[0] ?? def?.variants?.[0]?.[0] ?? '#5f8a45';
        let p = paths.get(colour);
        if (!p) paths.set(colour, p = new Path2D());
        const r = size * (0.62 + 0.1 * seed);
        if (what === 'conifer') { p.moveTo(x, y - size * 1.2); p.lineTo(x + r * 0.9, y); p.lineTo(x - r * 0.9, y); p.closePath(); }
        else { const cy = y - size * 0.55; p.moveTo(x + r, cy); p.arc(x, cy, r, 0, 2 * Math.PI); }
    }
    g.save();
    g.lineJoin = 'round'; g.strokeStyle = shared.ink; g.lineWidth = 2.4;
    for (const p of paths.values()) g.stroke(p);
    for (const [colour, p] of paths) { g.fillStyle = colour; g.fill(p); }
    g.restore();
}

function drawCloseSymbols(g, ox, oy, s, x0, x1, y0, y1) {
    const step = Math.pow(2, Math.floor(Math.log2(28 / s)));       // 14 to 28 screen pixels apart
    const size = Math.max(11, Math.min(30, step * s * 1.15)), finest = FINEST(s);
    const big = Math.max(24, Math.min(110, 1.5 * s)), reachOut = big / s;
    const stand = [], peaks = [];
    const dry = (x, y, wide) => {
        const land = landUnder(x, y, finest), edge = wide * 0.35 / s;
        return land >= 0 && landUnder(x - edge, y, finest) >= 0 && landUnder(x + edge, y, finest) >= 0 ? land : -1;
    };
    const { x, y, kind, seed } = symbols;
    let lo = 0, hi = x.length;                              // sorted by y: find the band on screen
    while (lo < hi) { const m = (lo + hi) >> 1; if (y[m] < y0 - reachOut) lo = m + 1; else hi = m; }
    for (let k = lo; k < x.length && y[k] <= y1 + reachOut; k++) {
        const tall = RELIEF[kind[k]];
        if (!tall || !inX(x[k], x0, x1, reachOut) || underVolcano(x[k], y[k], s, 0.7) || dry(x[k], y[k], big * tall) < 0) continue;
        const item = [y[k], x[k], kind[k], big * tall, seed[k]];
        stand.push(item); peaks.push(item);
    }
    for (const isle of isles) {
        if (!inX(isle.x, x0, x1, reachOut) || isle.y < y0 - reachOut || isle.y > y1 + reachOut) continue;
        const wide = Math.min(big * RELIEF[isle.kind], Math.max(18, isle.across * s * 0.55));
        const at = [[0, 0], [0.3, 0], [-0.3, 0], [0, 0.3], [0, -0.3]].find(([dx, dy]) => landUnder(isle.x + dx, isle.y + dy, finest) >= 0);
        if (!at) continue;
        const item = [isle.y + at[1], isle.x + at[0], isle.kind, wide, isle.seed];
        stand.push(item); peaks.push(item);
    }
    for (let j = Math.floor(y0 / step); j <= Math.ceil(y1 / step); j++) {
        for (let i = Math.floor(x0 / step); i <= Math.ceil(x1 / step); i++) {
            const around = W / step, p = spot(lens ? ((i % around) + around) % around : i, j, step);
            if (p.y < 0 || p.y >= H) continue;
            if (peaks.some(m => Math.abs(lens ? wrapX(m[1] - p.x) : m[1] - p.x) * s < m[3] * 0.6 && (m[0] - p.y) * s < m[3] * 0.75 && (p.y - m[0]) * s < size * 0.6)) continue;   // not over a mountain
            if (underVolcano(p.x, p.y, s, 0.5)) continue;
            const land = dry(p.x, p.y, size);
            if (land < 0) continue;
            const what = standing(symbolKind(climateOf[land], p.r, true), climateOf[land], p.seed);
            if (what) stand.push([p.y, p.x, what, size, p.seed]);
        }
    }
    stand.sort((a, b) => a[0] - b[0]);                      // nearer ones overlap those behind
    const placed = stand.map(([py, px, what, wide, chance]) => { const [X, Y] = at(px, py); return [ox + X * s, oy + Y * s, what, wide, chance, climateOf[Math.max(0, Math.min(H - 1, Math.floor(py))) * W + ((Math.floor(px) + W) % W)]]; });
    canopy(g, placed);
    for (const [X, Y, what, wide, chance] of placed) symbol(g, what, X, Y, wide, chance);
}

function placeSymbols() {
    const landScore = [];
    for (let c = 0; c < cells.relief.length; c++) if (!Number.isNaN(cells.relief[c])) landScore.push(score(c));
    landScore.sort((a, b) => a - b);
    const pct = q => landScore[Math.min(landScore.length - 1, Math.floor(q * landScore.length))] ?? Infinity;
    ranks = { PEAK: pct(0.985), MOUNTAIN: pct(0.93), HILL: pct(0.82) };
    const xs = [], ys = [], kinds = [], levels = [], seeds = [];
    const taken = new Uint8Array((W / 2) * (H / 2));
    SPACING.forEach((step, level) => {
        for (let j = step / 2; j < H; j += step) {
            for (let i = step / 2; i < W; i += step) {
                const gi = Math.floor(i / 2), gj = Math.floor(j / 2);
                if (taken[gj * (W / 2) + gi]) continue;
                taken[gj * (W / 2) + gi] = 1;
                const x = i + (hash(i, j, 1) - 0.5) * step * 0.8, y = j + (hash(i, j, 2) - 0.5) * step * 0.8;
                const p = Math.floor(y) * W + ((Math.floor(x) + W) % W);
                if (y < 0 || y >= H || water[p] !== 0) continue;
                const kind = symbolKind(climateOf[p], hash(i, j, 3));
                if (!kind) continue;
                xs.push(x); ys.push(y); kinds.push(kind); levels.push(level); seeds.push(hash(i, j, 4));
            }
        }
    });
    // drawn from the top of the map down, so nearer symbols overlap those behind them
    const order = ys.map((_, k) => k).sort((a, b) => ys[a] - ys[b]);
    symbols = {
        x: Float32Array.from(order, k => xs[k]), y: Float32Array.from(order, k => ys[k]),
        kind: Uint8Array.from(order, k => kinds[k]), level: Uint8Array.from(order, k => levels[k]),
        seed: Float32Array.from(order, k => seeds[k]),
    };
    placeIsles();
}

// An island too small to have caught one of the places above still has its height: it gets one mountain or hill of its
// own, at its highest point, seen once the view is close.
let isles = [];

function placeIsles() {
    const marked = new Uint8Array(W * H);
    for (let k = 0; k < symbols.x.length; k++) {
        if (symbols.kind[k] > SYM.hill) continue;
        marked[Math.floor(symbols.y[k]) * W + ((Math.floor(symbols.x[k]) + W) % W)] = 1;
    }
    isles = [];
    const seen = new Uint8Array(W * H), part = [];
    for (let start = 0; start < W * H; start++) {
        if (seen[start] || water[start] !== 0) continue;
        part.length = 0; part.push(start); seen[start] = 1;
        let top = start, has = false;
        for (let h = 0; h < part.length; h++) {
            const p = part[h], x = p % W, row = p - x;
            if (marked[p]) has = true;
            if (elev[p] > elev[top]) top = p;
            for (const dy of [-W, 0, W]) for (const dx of [-1, 0, 1]) {
                const q = row + dy + (x + dx + W) % W;
                if (q < 0 || q >= W * H || seen[q] || water[q] !== 0) continue;
                seen[q] = 1; part.push(q);
            }
        }
        const e = elev[top];
        if (has || part.length > 300 || e < 120) continue;
        isles.push({ x: top % W + 0.5, y: Math.floor(top / W) + 0.5, across: Math.sqrt(part.length),
                     kind: e >= 1500 ? SYM.peak : e >= 500 ? SYM.mountain : SYM.hill, seed: hash(top % W, Math.floor(top / W), 4) });
    }
}

/** A mountain drawn large: broken flanks, ridges running down from the summit, and foothills at its feet. */
function greatMountain(g, x, y, w, h, top, seed, snow) {
    const r = k => { const v = Math.sin((seed + 1) * 91.7 * (k + 3)) * 43758.5453; return v - Math.floor(v); };
    const between = (a, b, t, k) => [a[0] + (b[0] - a[0]) * t + (r(k) - 0.5) * w * 0.05, a[1] + (b[1] - a[1]) * t + (r(k + 1) - 0.5) * h * 0.07];
    const left = [x - w / 2, y], right = [x + w / 2, y], summit = [top, y - h];
    const west = [left, between(left, summit, 0.3, 1), between(left, summit, 0.55, 3), between(left, summit, 0.8, 5), summit];
    const east = [summit, between(summit, right, 0.22, 7), between(summit, right, 0.46, 9), between(summit, right, 0.72, 11), right];
    const spine = [summit, [top + w * (0.02 + 0.05 * r(13)), y - h * 0.68], [top - w * (0.01 + 0.04 * r(14)), y - h * 0.38], [top + w * (0.08 + 0.08 * r(15)), y]];
    const path = points => { g.beginPath(); points.forEach((p, i) => i ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1])); };
    g.lineJoin = 'round';
    path([...west, ...east.slice(1)]); g.fillStyle = '#efe6ce'; g.fill();
    path([...east, ...spine.slice(1).reverse()]); g.fillStyle = '#cdb994'; g.fill();
    g.strokeStyle = INK; g.lineWidth = 1.2; path([...west, ...east.slice(1)]); g.stroke();
    g.lineWidth = 0.9; path(spine); g.stroke();
    g.globalAlpha = 0.55;                                  // lesser ridges and gullies
    for (const [from, to, k] of [[west[3], [x - w * 0.26, y - h * 0.1], 17], [west[2], [x - w * 0.34, y - h * 0.04], 19],
                                 [spine[1], [top - w * 0.14, y - h * 0.18], 21], [east[1], [top + w * 0.2, y - h * 0.28], 23],
                                 [east[2], [x + w * 0.28, y - h * 0.08], 25], [spine[2], [top - w * 0.02, y - h * 0.08], 27]]) {
        path([from, between(from, to, 0.5, k), to]); g.stroke();
    }
    g.globalAlpha = 1;
    if (snow) {
        const lip = (t, side) => side[0] === summit ? between(side[0], side[1], t, 29) : between(side[3], summit, 1 - t, 31);
        const cap = [lip(0.9, west), summit, lip(0.9, east), [top + w * 0.07, y - h * 0.68], [top + w * 0.01, y - h * 0.76],
                     [top - w * 0.05, y - h * 0.66], [top - w * 0.09, y - h * 0.73]];
        path(cap); g.closePath(); g.fillStyle = '#fbfaf5'; g.fill(); g.lineWidth = 0.9; g.stroke();
    }
    for (const [at, size, k] of [[-0.44, 0.3, 33], [0.4, 0.26, 35]]) {      // a spur hill at either side, standing a little in front
        const fw = w * size * (0.85 + 0.3 * r(k)), fx = x + w * at, fy = y + h * (0.04 + 0.04 * r(k + 1));
        const tip = [fx + fw * (r(k + 2) - 0.5) * 0.2, fy - fw * (0.42 + 0.12 * r(k + 3))];
        path([[fx - fw / 2, fy], [fx - fw * 0.2, fy - fw * 0.3], tip, [fx + fw * 0.24, fy - fw * 0.26], [fx + fw / 2, fy]]);
        g.fillStyle = '#e8dcbc'; g.fill(); g.lineWidth = 1; g.stroke();
        path([tip, [fx + fw * 0.24, fy - fw * 0.26], [fx + fw / 2, fy], [fx + fw * 0.06, fy]]);
        g.fillStyle = '#d3c29c'; g.fill();
    }
}

/** One symbol at screen point (x, y) = the middle of its foot, s pixels across. */
function symbol(g, kind, x, y, s, seed) {
    if (typeof kind === 'string') { sharedSymbol(g, kind, x, y, TREE_ART.includes(kind) ? s * TREE_SCALE : s, seed); return; }
    const lean = (seed - 0.5) * 0.3;
    g.beginPath();
    switch (kind) {
        case SYM.peak:
        case SYM.mountain: {
            const big = kind === SYM.peak ? 1.45 : 1, w = s * RELIEF_SCALE * big * (0.9 + 0.3 * seed), h = w * (0.75 + 0.25 * seed);
            const top = x + w * lean;
            if (w > 42 && !exporting) { greatMountain(g, x, y, w, h, top, seed, kind === SYM.peak); return; }
            g.moveTo(x - w / 2, y); g.lineTo(top - w * 0.06, y - h * 0.55); g.lineTo(top, y - h); g.lineTo(x + w / 2, y);
            g.fillStyle = '#efe6ce'; g.fill();
            g.beginPath(); g.moveTo(top, y - h); g.lineTo(x + w / 2, y); g.lineTo(top + w * 0.05, y);    // the shaded side
            g.fillStyle = '#cdb994'; g.fill();
            g.beginPath(); g.moveTo(x - w / 2, y); g.lineTo(top - w * 0.06, y - h * 0.55); g.lineTo(top, y - h); g.lineTo(x + w / 2, y);
            g.strokeStyle = INK; g.lineWidth = 1; g.stroke();
            if (kind === SYM.peak) {                         // a snow cap
                g.beginPath(); g.moveTo(top, y - h); g.lineTo(top - w * 0.13, y - h * 0.72); g.lineTo(top - w * 0.03, y - h * 0.78);
                g.lineTo(top + w * 0.08, y - h * 0.7); g.closePath(); g.fillStyle = '#fbfaf5'; g.fill(); g.stroke();
            }
            return;
        }
        case SYM.hill: {
            const w = s * RELIEF_SCALE * 0.9 * (0.9 + 0.3 * seed);
            g.moveTo(x - w / 2, y); g.quadraticCurveTo(x + w * lean * 0.5, y - w * 0.62, x + w / 2, y);
            g.fillStyle = '#e8dcbc'; g.fill(); g.strokeStyle = INK; g.lineWidth = 0.9; g.stroke();
            g.beginPath(); g.moveTo(x + w * 0.12, y - w * 0.22); g.quadraticCurveTo(x + w * 0.3, y - w * 0.12, x + w * 0.36, y - w * 0.02);
            g.lineWidth = 0.7; g.stroke();
            return;
        }
        case SYM.conifer: {
            const h = s * (0.9 + 0.25 * seed), w = h * 0.5;
            g.moveTo(x, y - h); g.lineTo(x + w / 2, y - h * 0.18); g.lineTo(x - w / 2, y - h * 0.18); g.closePath();
            g.fillStyle = '#a9b78e'; g.fill(); g.strokeStyle = '#4c5a3a'; g.lineWidth = 0.9; g.stroke();
            g.beginPath(); g.moveTo(x, y - h * 0.18); g.lineTo(x, y); g.stroke();
            return;
        }
        case SYM.broadleaf:
        case SYM.jungle: {
            const r = s * (0.3 + 0.08 * seed), cy = y - r * 1.5;
            g.moveTo(x, y); g.lineTo(x, cy + r * 0.6);
            g.strokeStyle = kind === SYM.jungle ? '#3f5532' : '#4c5a3a'; g.lineWidth = 0.9; g.stroke();
            g.beginPath();
            g.arc(x - r * 0.45, cy + r * 0.15, r * 0.62, Math.PI * 0.6, Math.PI * 1.55);
            g.arc(x, cy - r * 0.25, r * 0.7, Math.PI * 1.05, Math.PI * 1.95);
            g.arc(x + r * 0.45, cy + r * 0.15, r * 0.62, Math.PI * 1.45, Math.PI * 0.4);
            g.closePath();
            g.fillStyle = kind === SYM.jungle ? '#93ab7c' : '#b3c193'; g.fill(); g.stroke();
            return;
        }
        case SYM.field: {                               // furrows
            const w = s * 0.34, h = s * 0.13;
            for (let n = 0; n < 3; n++) {
                const across = x - w + n * w * 0.35;
                g.moveTo(across, y - n * h); g.lineTo(across + w * 1.3, y - n * h);
            }
            g.strokeStyle = '#9a7b3c'; g.lineWidth = 0.9; g.stroke();
            return;
        }
        case SYM.grass: {
            const h = s * 0.32;
            g.moveTo(x - h * 0.6, y); g.lineTo(x - h * 0.9, y - h * 0.8);
            g.moveTo(x, y); g.lineTo(x + h * lean, y - h);
            g.moveTo(x + h * 0.6, y); g.lineTo(x + h * 0.9, y - h * 0.8);
            g.strokeStyle = '#7d7448'; g.lineWidth = 0.8; g.stroke();
            return;
        }
        case SYM.dunes: {
            const w = s * 0.7;
            g.moveTo(x - w / 2, y); g.quadraticCurveTo(x - w * 0.1, y - w * 0.32, x + w * 0.25, y);
            g.moveTo(x + w * 0.05, y - w * 0.12); g.quadraticCurveTo(x + w * 0.35, y - w * 0.38, x + w * 0.62, y - w * 0.08);
            g.strokeStyle = '#a3875a'; g.lineWidth = 0.9; g.stroke();
            return;
        }
        case SYM.marsh: {
            const w = s * 0.6;
            g.moveTo(x - w / 2, y); g.lineTo(x + w / 2, y);
            g.moveTo(x - w / 4, y - w * 0.22); g.lineTo(x + w / 3, y - w * 0.22);
            g.moveTo(x - w * 0.1, y); g.lineTo(x - w * 0.15, y - w * 0.45);
            g.moveTo(x + w * 0.1, y); g.lineTo(x + w * 0.16, y - w * 0.38);
            g.strokeStyle = '#5f8080'; g.lineWidth = 0.8; g.stroke();
            return;
        }
        case SYM.ice: {
            const w = s * 0.55;
            g.moveTo(x - w / 2, y); g.lineTo(x - w * 0.1, y - w * 0.55); g.lineTo(x + w * 0.05, y - w * 0.3); g.lineTo(x + w * 0.2, y - w * 0.5); g.lineTo(x + w / 2, y);
            g.strokeStyle = '#8ea4b0'; g.lineWidth = 0.8; g.stroke();
        }
    }
}

// ── the realms of the year shown ──

/** A soft colour for each realm, the same in every year. */
function realmColour(id) {
    const hue = (id * 137.508) % 360, s = 0.5, l = 0.5;
    const f = n => { const k = (n + hue / 30) % 12; return 255 * (l - s * Math.min(l, 1 - l) * Math.max(-1, Math.min(k - 3, 9 - k, 1))); };
    return [f(0), f(8), f(4)].map(Math.round);
}

function buildRealms(owner) {
    const label = new Int32Array(W * H);             // realm id + 1 under every land pixel, 0 for none
    realmLabel = label;
    for (let p = 0; p < W * H; p++) {
        if (water[p] === 1) continue;
        const v = owner[cellOf[p]];
        label[p] = v > 0 ? v : 0;
    }
    // the shading
    const image = new ImageData(W, H), px = image.data, colours = new Map();
    for (let p = 0; p < W * H; p++) {
        const v = label[p];
        if (!v) continue;
        let c = colours.get(v);
        if (!c) { c = realmColour(v - 1); colours.set(v, c); }
        px[4 * p] = c[0]; px[4 * p + 1] = c[1]; px[4 * p + 2] = c[2]; px[4 * p + 3] = 255;
    }
    tint = new OffscreenCanvas(W, H);
    tint.getContext('2d').putImageData(image, 0, 0);
    // the borders: pixel edges between two realms (or a realm and free land), on land only, joined and smoothed
    const seg = [];
    for (let j = 0; j < H; j++) {
        for (let i = 0; i < W; i++) {
            const p = j * W + i;
            if (water[p] === 1) continue;
            const a = label[p], right = j * W + (i + 1) % W;
            if (water[right] !== 1 && label[right] !== a) seg.push(i + 1, j, i + 1, j + 1);
            if (j + 1 < H) {
                const down = p + W;
                if (water[down] !== 1 && label[down] !== a) seg.push(i, j + 1, i + 1, j + 1);
            }
        }
    }
    borderPath = toPath(join(seg).map(l => smooth(l, 3)), 3);
    // where each name goes: the point of the realm farthest from its edges
    const d = distance(p => label[p] > 0 && water[p] !== 1);
    // (the distance above runs to any pixel outside a realm; edges between two realms count as well:)
    const inner = new Float32Array(W * H);
    for (let p = 0; p < W * H; p++) inner[p] = d[p];
    for (let j = 0; j < H; j++) {
        for (let i = 0; i < W; i++) {
            const p = j * W + i, a = label[p];
            if (!a) continue;
            const r = j * W + (i + 1) % W, l = j * W + (i + W - 1) % W;
            if (label[r] !== a || label[l] !== a || (j > 0 && label[p - W] !== a) || (j < H - 1 && label[p + W] !== a)) inner[p] = Math.min(inner[p], 1);
        }
    }
    const best = new Map();
    for (let p = 0; p < W * H; p++) {
        const v = label[p];
        if (!v) continue;
        let b = best.get(v);
        if (!b) { b = { at: p, depth: 0, area: 0 }; best.set(v, b); }
        b.area++;
        if (inner[p] > b.depth) { b.depth = inner[p]; b.at = p; }
    }
    labels = [];
    for (const [v, b] of best) {
        const realm = shown.byId.get(v - 1);
        if (!realm) continue;
        labels.push({ realm, x: b.at % W + 0.5, y: Math.floor(b.at / W) + 0.5, depth: Math.min(b.depth, 60), area: b.area });
    }
    labels.sort((a, b) => b.area - a.area);
}

// ── fetching the year ──

const kingdoms = () => !!world.scenario.kingdoms?.enabled;
const yearShown = () => {
    if (!status?.frames.length || $('follow').checked) return null;
    return status.frames[Math.min(+$('timeline').value, status.frames.length - 1)];
};

let statusBusy = false;
async function refreshStatus() {
    if (statusBusy) return;                          // (never a second status request while one is out)
    statusBusy = true;
    try { await fetchStatus(); } finally { statusBusy = false; }
}

/** A history being opened from a save: how far the replay has got, as a bar and a line, in place of the map. */
function loadingShown() {
    const l = status?.loading?.what === 'open' ? status.loading : null;
    $('loadBar').hidden = !l;
    if (!l) return false;
    $('loadBar').max = Math.max(1, l.to);
    $('loadBar').value = l.year;
    $('year').textContent = `Loading saved history: year ${l.year.toLocaleString()} of ${l.to.toLocaleString()}`;
    $('status').textContent = 'The map is drawn when the history has reached its year.';
    shown.key = null;                                // (so that the year is drawn once the loading is over)
    return true;
}

async function fetchStatus() {
    status = await get('/api/history/status');
    const frames = status.frames;
    $('timeline').max = Math.max(0, frames.length - 1);
    if ($('follow').checked) $('timeline').value = $('timeline').max;
    $('play').textContent = status.playing ? 'Pause' : 'Play';
    await loadYear();
}

let yearBusy = false, yearAgain = false;
/** Draws the year shown; never two at once (a call made meanwhile draws again afterwards). */
async function loadYear() {
    if (yearBusy) { yearAgain = true; return; }
    yearBusy = true;
    try {
        do { yearAgain = false; await loadYearNow(); } while (yearAgain);
    } finally { yearBusy = false; }
}

async function loadYearNow() {
    if (exporting) return;                           // (the year shown holds still while a file is drawn)
    if (loadingShown()) return;                      // (nothing is asked of the engine while it plays a save again)
    if (!status?.frames.length) {
        $('year').textContent = status?.starting ? 'Starting…' : 'Not started';
        $('status').textContent = 'Press Play to begin the history.';
        return;
    }
    const year = yearShown(), at = year === null ? '' : `?year=${year}`;
    const key = `${status.generation}:${year ?? status.frames[status.frames.length - 1]}`;
    $('year').textContent = `Year ${(year ?? status.year).toLocaleString()}${year === null ? ' (now)' : ''}`;
    if (key === shown.key) return;
    shown.key = key;
    $('status').textContent = 'Drawing…';
    try {
        const [net, realms, owner, cleared] = await Promise.all([
            get('/api/history/network' + at),
            kingdoms() ? get('/api/history/realms' + at) : [],
            kingdoms() ? get('/api/history/layer?key=realm' + (at ? '&' + at.slice(1) : ''), Float32Array) : null,
            get('/api/history/layer?key=cleared' + (at ? '&' + at.slice(1) : ''), Float32Array),
        ]);
        if (key !== shown.key) return;
        shown = { key, year, at: net.year, realms, byId: new Map(realms.map(r => [r.id, r])), places: net.places, routes: net.routes, owner, cleared };
        buildRoutes(net.routes);   // (at: the year itself, also when following now)
        shown.capitals = new Set(realms.map(r => r.capital));
        if (owner) buildRealms(owner); else { tint = null; borderPath = null; labels = []; }
        await loadPeoples().catch(error => { $('status').textContent = 'Could not load the peoples: ' + error.message; });
        await loadMarks(year ?? status.frames[status.frames.length - 1]).catch(error => { $('status').textContent = 'Could not load the wars: ' + error.message; });
        if (key !== shown.key) return;
        $('status').textContent = '';
        draw();
    } catch (error) {
        if (error.loading) shown.key = null;         // (still loading: drawn when it is done)
        else $('status').textContent = 'Could not load the year: ' + error.message;
    }
}

// ── peoples: who lives where, and which way they are moving ──
//
// The history keeps a headcount per cell for each species in every saved frame (every 50 years). The atlas sums
// the cells into tiles of 8, 4, 2 or 1 degrees, finer as the view comes closer, and draws a small figure for each
// people in a tile, shaped and coloured by species and sized by headcount. The arrows compare with the frame
// before: where a people's weight has shifted across a tile and its neighbours, a faint arrow points the way.

const PEOPLE_LEVELS = [8, 4, 2, 1];               // tile size in degrees, coarse to fine
const PEOPLE_COLOURS = Lore.PEOPLE_COLOURS;
let cellX = null, cellY = null;                   // raster pixel of each bundle cell
let peoples = null;                               // { key, names, kinds, levels: [{deg, cols, rows, now, before, sx, sy, bx, by}] }

function peopleKind(i) {
    // the shape of each species' figure: humans plain; the fantasy peoples by what they are
    if (i === 0) return 'plain';
    const id = status?.fantasy?.[i - 1]?.id ?? '';
    return id.includes('high') || id.includes('mount') || id.includes('dwar') ? 'stout'
        : id.includes('forest') || id.includes('wood') || id.includes('elf') ? 'tall' : ['hood', 'horned', 'round'][i % 3];
}

/** Sum headcounts into tiles, for now and the frame before, with the people-weighted offsets used for arrows. */
function binPeoples(now, before) {
    const n = now.length, cellCount = cellX.length;
    peoples.levels = PEOPLE_LEVELS.map(deg => {
        const cols = Math.round(360 / deg), rows = Math.round(180 / deg), tiles = cols * rows;
        const tw = W / cols, th = H / rows;
        const level = { deg, cols, rows, tw, th, now: [], before: [], sx: [], sy: [], bx: [], by: [] };
        for (let k = 0; k < n; k++) {
            const a = new Float64Array(tiles), b = new Float64Array(tiles);
            const sx = new Float64Array(tiles), sy = new Float64Array(tiles), bx = new Float64Array(tiles), by = new Float64Array(tiles);
            const pn = now[k], pb = before[k];
            for (let c = 0; c < cellCount; c++) {
                const vn = pn[c], vb = pb ? pb[c] : 0;
                if (!(vn > 0) && !(vb > 0)) continue;
                const x = cellX[c], y = cellY[c];
                const col = Math.min(cols - 1, Math.floor(x / tw)), row = Math.min(rows - 1, Math.floor(y / th)), t = row * cols + col;
                const dx = x - (col + 0.5) * tw, dy = y - (row + 0.5) * th;   // offset from the tile's centre
                if (vn > 0) { a[t] += vn; sx[t] += vn * dx; sy[t] += vn * dy; }
                if (vb > 0) { b[t] += vb; bx[t] += vb * dx; by[t] += vb * dy; }
            }
            level.now.push(a); level.before.push(b); level.sx.push(sx); level.sy.push(sy); level.bx.push(bx); level.by.push(by);
        }
        return level;
    });
}

async function loadPeoples() {
    if (!on('peoples') && !on('migration')) return;
    const frames = status?.frames ?? [];
    if (!frames.length) { peoples = null; return; }
    const year = yearShown() ?? frames[frames.length - 1];
    const index = frames.indexOf(year), prior = index > 0 ? frames[index - 1] : null;
    const key = `${status.generation}:${year}`;
    if (peoples?.key === key) return;
    if (!cellX) {
        const [lat, lon] = await Promise.all([get('/api/lat', Float32Array), get('/api/lon', Float32Array)]);
        cellX = Float32Array.from(lon, v => Math.min(W - 1e-3, (v + 180) / 360 * W));
        cellY = Float32Array.from(lat, v => Math.min(H - 1e-3, (90 - v) / 180 * H));
    }
    const names = status.species ?? [];
    const layer = (k, y) => get(`/api/history/layer?key=headcount&species=${k}&year=${y}`, Float32Array);
    const [now, before] = await Promise.all([
        Promise.all(names.map((_, k) => layer(k, year))),
        prior === null ? names.map(() => null) : Promise.all(names.map((_, k) => layer(k, prior))),
    ]);
    if (`${status.generation}:${yearShown() ?? status.frames[status.frames.length - 1]}` !== key) return;   // moved on meanwhile
    peoples = { key, year, prior, names, kinds: names.map((_, k) => peopleKind(k)), levels: [] };
    binPeoples(now, before);
    let most = 0;
    for (const a of peoples.levels[0].now) for (const v of a) most = Math.max(most, v);
    peoples.most = most;
}

/** Fewest people a tile needs for a figure: 2% of the level's densest tile, and at least 50. */
function peopleLeast(level) {
    if (level.most === undefined) { level.most = 0; for (const a of level.now) for (const v of a) level.most = Math.max(level.most, v); }
    return Math.max(50, level.most * 0.02);
}

function peopleLevel(s) {
    // the coarsest tiles still about 60 pixels across on screen
    const levels = peoples.levels;
    for (const l of levels) if (l.tw * s <= 120) return l;
    return levels[levels.length - 1];
}

/** A small standing figure, feet at (x, y), height h. */
function figure(g, kind, x, y, h, colour) {
    const head = h * 0.17, w = h * (kind === 'stout' ? 0.42 : kind === 'tall' ? 0.26 : 0.32);
    const top = y - h, neck = top + head * 2.1;
    g.fillStyle = colour; g.strokeStyle = INK; g.lineWidth = Math.max(0.8, h / 16); g.lineJoin = 'round';
    g.beginPath();                                   // the body, a cloak widening to the feet
    g.moveTo(x - w * 0.45, neck); g.lineTo(x + w * 0.45, neck);
    g.lineTo(x + w * 0.62, y); g.lineTo(x - w * 0.62, y); g.closePath();
    g.fill(); g.stroke();
    const hy = top + head * (kind === 'stout' ? 1.25 : 1);
    g.fillStyle = '#f2e6cc';
    g.beginPath(); g.arc(x, hy, head * (kind === 'stout' ? 1.1 : 1), 0, 2 * Math.PI); g.fill(); g.stroke();
    g.fillStyle = colour; g.beginPath();
    if (kind === 'stout') {                          // a beard
        g.moveTo(x - head * 0.8, hy + head * 0.3); g.lineTo(x, hy + head * 2.2); g.lineTo(x + head * 0.8, hy + head * 0.3);
        g.closePath(); g.fill(); g.stroke();
    } else if (kind === 'tall') {                    // a pointed hood
        g.moveTo(x - head * 1.15, hy + head * 0.2); g.quadraticCurveTo(x - head, hy - head * 1.2, x, hy - head * 2.4);
        g.quadraticCurveTo(x + head, hy - head * 1.2, x + head * 1.15, hy + head * 0.2); g.closePath(); g.fill(); g.stroke();
    } else if (kind === 'hood') {
        g.arc(x, hy, head * 1.25, Math.PI, 2 * Math.PI); g.closePath(); g.fill(); g.stroke();
    } else if (kind === 'horned') {
        g.moveTo(x - head * 0.7, hy - head * 0.6); g.lineTo(x - head * 1.4, hy - head * 1.8);
        g.moveTo(x + head * 0.7, hy - head * 0.6); g.lineTo(x + head * 1.4, hy - head * 1.8); g.stroke();
    }
}

const shortCount = v => v >= 1e6 ? (v / 1e6).toFixed(v >= 1e7 ? 0 : 1) + 'm' : v >= 1e3 ? Math.round(v / 1e3) + 'k' : String(Math.round(v));

function drawPeoples(g, ox, oy, s, x0, x1, y0, y1) {
    const level = peopleLevel(s), { cols, rows, tw, th } = level, n = peoples.names.length;
    const zoom = s * H / refHeight(), least = peopleLeast(level);
    const c0 = Math.floor(x0 / tw) - 1, c1 = Math.ceil(x1 / tw) + 1;
    const r0 = Math.max(0, Math.floor(y0 / th) - 1), r1 = Math.min(rows - 1, Math.ceil(y1 / th) + 1);
    const showFigures = on('peoples'), showArrows = on('migration');
    g.textAlign = 'center'; g.textBaseline = 'top';
    if (showArrows) for (let row = r0; row <= r1; row++) for (let cc = c0; cc <= c1; cc++) {   // arrows first, under the figures
        const col = ((cc % cols) + cols) % cols;
        for (let k = 0; k < n; k++) arrow(g, level, k, row, col, cc, ox, oy, s, least);
    }
    if (showFigures) for (let row = r0; row <= r1; row++) for (let cc = c0; cc <= c1; cc++) {
        const col = ((cc % cols) + cols) % cols, t = row * cols + col;
        const here = [];
        for (let k = 0; k < n; k++) if (level.now[k][t] >= least) here.push(k);
        if (!here.length) continue;
        here.sort((a, b) => level.now[b][t] - level.now[a][t]);
        const group = here.slice(0, 3), total = here.reduce((sum, k) => sum + level.now[k][t], 0);
        // stand the group at the people-weighted centre of the tile
        let mx = 0, my = 0;
        for (const k of here) { mx += level.sx[k][t]; my += level.sy[k][t]; }
        const [X, Y] = at((cc + 0.5) * tw + mx / total, (row + 0.5) * th + my / total), x = ox + X * s, y = oy + Y * s;
        let offset = -(group.length - 1) / 2;
        for (const k of group) {
            const v = level.now[k][t];
            const h = Math.max(9, Math.min(30, 7 + 5.5 * Math.log10(v / least + 1) * (0.8 + 0.08 * Math.min(zoom, 6))));
            figure(g, peoples.kinds[k], x + offset * h * 0.62, y, h, PEOPLE_COLOURS[k % PEOPLE_COLOURS.length]);
            offset += 1;
        }
        if (zoom >= 1.8) {
            g.font = `italic 10.5px ${SERIF}`; g.letterSpacing = '0px';
            g.fillStyle = INK;
            g.strokeStyle = HALO; g.lineWidth = 3; g.strokeText(shortCount(total), x, y + 2); g.fillText(shortCount(total), x, y + 2);
        }
    }
}

/** Which way people k has moved around tile (row, col): the shift of its weight over the 3 x 3 tiles about it. */
function shift(level, k, row, col) {
    const { cols, rows, tw, th } = level;
    let an = 0, ax = 0, ay = 0, bn = 0, bx = 0, by = 0;
    for (let dr = -1; dr <= 1; dr++) {
        const r = row + dr;
        if (r < 0 || r >= rows) continue;
        for (let dc = -1; dc <= 1; dc++) {
            const t = r * cols + ((col + dc + cols) % cols), cx = dc * tw, cy = dr * th;
            const a = level.now[k][t], b = level.before[k][t];
            an += a; ax += level.sx[k][t] + a * cx; ay += level.sy[k][t] + a * cy;
            bn += b; bx += level.bx[k][t] + b * cx; by += level.by[k][t] + b * cy;
        }
    }
    if (!(an > 0) || !(bn > 0)) return null;
    return { dx: ax / an - bx / bn, dy: ay / an - by / bn, people: an, before: bn };
}

function arrow(g, level, k, row, col, cc, ox, oy, s, least) {
    const t = row * level.cols + col;
    if (level.now[k][t] < least * 2) return;
    const m = shift(level, k, row, col);
    if (!m) return;
    const size = Math.hypot(level.tw, level.th), moved = Math.hypot(m.dx, m.dy);
    if (moved < size * 0.04) return;                 // settled people: no arrow
    const length = Math.max(16, Math.min(0.85, 0.35 + moved / size * 3) * level.tw * s);
    const [X, Y] = at((cc + 0.5) * level.tw + level.sx[k][t] / level.now[k][t], (row + 0.5) * level.th + level.sy[k][t] / level.now[k][t]);
    const x = ox + X * s, y = oy + Y * s - 6;   // from the figures' middle
    const ux = m.dx / moved, uy = m.dy / moved;
    const xa = x + ux * 7, ya = y + uy * 7, x1 = xa + ux * length, y1 = ya + uy * length;    // leaving the group
    const colour = PEOPLE_COLOURS[k % PEOPLE_COLOURS.length];
    g.save();
    g.globalAlpha = Math.min(0.85, 0.45 + moved / size * 3);
    g.strokeStyle = colour; g.fillStyle = colour; g.lineWidth = 2.2; g.lineCap = 'round';
    g.beginPath(); g.moveTo(xa, ya);
    g.quadraticCurveTo((xa + x1) / 2 - uy * length * 0.12, (ya + y1) / 2 + ux * length * 0.12, x1, y1); g.stroke();
    const hx = x1 - ux * 7, hy = y1 - uy * 7;
    g.beginPath(); g.moveTo(x1, y1); g.lineTo(hx - uy * 4, hy + ux * 4); g.lineTo(hx + uy * 4, hy - ux * 4); g.closePath(); g.fill();
    g.restore();
}

/** Lines for the tooltip: the peoples of the tile under the pointer, with their change since the frame before. */
function peoplesHere(px, py) {
    if (!peoples || !on('peoples')) return null;
    const level = peopleLevel(view.scale), col = Math.floor(px / level.tw), row = Math.floor(py / level.th), t = row * level.cols + col;
    const parts = [];
    peoples.names.forEach((name, k) => {
        const a = level.now[k][t], b = level.before[k][t];
        if (!(a >= 1)) return;
        const change = peoples.prior === null || !(b > 0) ? '' : ` <span style="opacity:.75">(${a >= b ? '+' : '−'}${shortCount(Math.abs(a - b))})</span>`;
        parts.push(`<span style="color:${PEOPLE_COLOURS[k % PEOPLE_COLOURS.length]}">■</span> ${escape(name)}: ${Math.round(a).toLocaleString()}${change}`);
    });
    if (!parts.length) return null;
    return `<b>Peoples here</b> <span style="opacity:.75">(${level.deg}° tile${peoples.prior === null ? '' : `, change since ${peoples.prior.toLocaleString()}`})</span><br>` + parts.join('<br>');
}

// ── wars and troubles: badges on the map ──
//
// The wars under way in the year shown (crossed swords between the two capitals, joined by a faint dashed line),
// and the troubles of the 50 years before it, each a small round badge where it struck: quakes, eruptions, floods,
// plague, famine, battles, towns taken, risings, fallen realms. Several at one town share a badge with a count.

let marks = { key: '', wars: [], troubles: [], groups: [] };

const { TROUBLE_KIND, TROUBLE_WORD, glyph, badge, societyHtml } = Lore;   // (shared with the world viewer: lore.js)
const pixelOf = at => [(at[1] + 180) / 360 * W, (90 - at[0]) / 180 * H];

async function loadMarks(year) {
    if (!kingdoms() || year == null || (!on('wars') && !on('troubles'))) return;
    const key = `${status.generation}:${year}`;
    if (marks.key === key) return;
    marks = { key, ...Lore.gather(await get('/api/history/marks?year=' + year)), drawn: [] };
}

function drawMarks(g, ox, oy, s, x0, x1, y0, y1) {
    const width = W;
    const zoomNow = s * H / refHeight(), detail = exporting ? 50 : +$('detail').value;
    if (on('wars')) for (const w of Lore.thin(marks.pairs, { zoom: zoomNow, detail, weight: Lore.warWeight })) {
        let [ax, ay] = pixelOf(w.a_at);
        let [bx, by] = pixelOf(w.b_at);
        if (bx - ax > width / 2) bx -= width; else if (ax - bx > width / 2) bx += width;   // the short way round
        const mx = (ax + bx) / 2, my = (ay + by) / 2;
        if (!lens && (Math.max(ax, bx) < x0 - 50 || Math.min(ax, bx) > x1 + 50) || my < y0 - 50 || my > y1 + 50) continue;
        if (lens && Math.abs(wrapX(ax - mid) - wrapX(bx - mid)) > W / 2) continue;        // behind the globe
        [ax, ay] = at(ax, ay); [bx, by] = at(bx, by);
        const going = w.ended === null;                 // still being fought; else ended within the 50 years
        g.save();
        g.globalAlpha = going ? 1 : 0.55;
        g.strokeStyle = going ? 'rgba(122,43,43,0.6)' : 'rgba(122,43,43,0.35)'; g.lineWidth = going ? 1.6 : 1.1; g.setLineDash([6, 4]);
        g.beginPath(); g.moveTo(ox + ax * s, oy + ay * s); g.lineTo(ox + bx * s, oy + by * s); g.stroke();
        g.setLineDash([]);
        const cx = ox + (ax + bx) / 2 * s, cy = oy + (ay + by) / 2 * s;
        badge(g, 'swords', cx, cy, going ? 10.5 : 8.5, w.list.length, going);
        g.restore();
        marks.drawn.push({ war: w, at: [cx, cy] });
    }
    if (!on('troubles')) return;
    // troubles close together on screen share a badge: the worst one's glyph, and the count
    const clusters = [];
    for (const t of Lore.thin(marks.groups, { zoom: zoomNow, detail, weight: Lore.troubleWeight })) {
        const [px, py] = pixelOf(t.at);
        if (!inX(px, x0, x1) || py < y0 || py > y1) continue;
        const [X, Y] = at(px, py), x = ox + X * s + 11, y = oy + Y * s - 14;
        const near = clusters.find(c => Math.hypot(c.x - x, c.y - y) < 18);
        if (near) near.list.push(...t.list); else clusters.push({ x, y, list: [...t.list] });
    }
    for (const c of clusters) {
        c.list.sort((a, b) => (b.dead ?? 0) - (a.dead ?? 0) || b.year - a.year);
        badge(g, TROUBLE_KIND[c.list[0].kind], c.x, c.y, 8.5, c.list.length, c.list.some(e => (e.dead ?? 0) >= 1000));
        marks.drawn.push({ troubles: c.list, at: [c.x, c.y] });
    }
}

/** Tooltip lines for a badge under the pointer (screen x, y), if any. */
function marksHere(x, y) {
    const hit = marks.drawn?.find(d => Math.hypot(d.at[0] - x, d.at[1] - y) < 15);
    return hit ? Lore.describe(hit) : null;
}

/** Realms at war with realm r in the year shown, by name. */
const enemiesOf = r => marks.wars.filter(w => w.ended === null && (w.a === r || w.b === r)).map(w => w.a === r ? w.b_name : w.a_name);
const foughtOf = r => marks.wars.filter(w => w.ended !== null && (w.a === r || w.b === r)).map(w => w.a === r ? w.b_name : w.a_name);

// ── a society: five people of one tile, opened by clicking a group of figures ──

async function openSociety(px, py) {
    if (!peoples) return false;
    const level = peopleLevel(view.scale), col = Math.floor(px / level.tw), row = Math.floor(py / level.th);
    const t = row * level.cols + col, least = peopleLeast(level);
    if (!peoples.names.some((_, k) => level.now[k][t] >= least)) return false;
    const lat = 90 - row * level.deg, lon = -180 + col * level.deg;
    const panel = $('society');
    const now = $('follow').checked;            // the present needs no replay; a past year is rebuilt, which takes a moment
    panel.innerHTML = `<p class="busy">${now ? 'Finding the people here…' : `Looking back to the year ${peoples.year.toLocaleString()}… (the first look at a past year replays the history to it, which can take half a minute)`}</p>`;
    panel.style.display = 'block';
    try {
        const s = await get(`/api/history/society?lat=${lat}&lon=${lon}&deg=${level.deg}${now ? '' : `&year=${peoples.year}`}`);
        panel.innerHTML = societyHtml(s, level.deg);
    } catch (error) {
        panel.innerHTML = `<button class="close" type="button" aria-label="Close">×</button><p>Could not find them: ${escape(error.message)}</p>`;
    }
    panel.querySelector('.close')?.addEventListener('click', () => { panel.style.display = 'none'; });
    return true;
}

// ── drawing ──

function clampView(canvas) {
    view.scale = Math.min(mostScale(canvas), Math.max(leastScale(canvas), view.scale));
    const width = W * view.scale;
    view.x = ((view.x % width) + width) % width;                   // one copy always starts at or left of the edge
    if (view.x > 0) view.x -= width;
    const top = (lens ? lens.top : 0) * view.scale, bottom = (lens ? lens.bottom : H) * view.scale;
    view.y = bottom - top <= canvas.height ? (canvas.height - top - bottom) / 2 : Math.min(-top, Math.max(canvas.height - bottom, view.y));
}

/** What the close picture is drawn from. */
const closeSource = () => ({ shade: $('relief').checked, contours: $('contours').checked, label: realmLabel, tint: on('tint'), borders: on('borders'),
    version: `${shown.key}:${on('tint')}:${on('borders')}:${$('relief').checked}:${$('contours').checked}`, lens, mid });

// A projected map is always the close picture: coarse at once while the view moves, fine once it stands.
let base = null, baseTimer = null;
function projectedBase(g, canvas) {
    clearTimeout(baseTimer);
    const src = closeSource();
    const key = [view.x.toFixed(1), view.y.toFixed(1), view.scale.toFixed(4), canvas.width, canvas.height, src.version, lens.id].join();
    if (base?.key !== key) base = { key, fine: false, picture: renderClose({ ...src, step: 4 }, canvas, view) };
    g.imageSmoothingEnabled = true;
    g.drawImage(base.picture, 0, 0, canvas.width, canvas.height);
    if (base.fine) return;
    baseTimer = setTimeout(() => { base = { key, fine: true, picture: renderClose(src, canvas, view) }; requestDraw(); }, 140);
}

let fine = false;                                 // the close picture stands in for the paper this time
function draw() {
    const canvas = $('map'), g = canvas.getContext('2d');
    if (!paper || exporting) return;                  // (an export redraws when it is done)
    lens = Projection.lens($('projection').value, W, H);
    clampView(canvas);
    mid = centreColumn(canvas);
    const s = view.scale, width = W * s;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.fillStyle = '#2b2620'; g.fillRect(0, 0, canvas.width, canvas.height);
    marks.drawn = [];                              // (where the badges are on screen, for the tooltip)
    fine = false;
    if (lens) {
        projectedBase(g, canvas);
        fine = true;
        drawCopy(g, canvas, canvas.width / 2 - mid * s, view.y, s);
    } else {
        Detail.over({ drawImage: (...a) => { g.drawImage(...a); fine = true; }, set imageSmoothingEnabled(v) { g.imageSmoothingEnabled = v; } },
            canvas, view, closeSource(), requestDraw, renderClose);
        for (let ox = view.x; ox < canvas.width; ox += width) drawCopy(g, canvas, ox, view.y, s);
    }
    fine = false;                                     // (an export draws everything itself)
    g.setTransform(1, 0, 0, 1, 0, 0);
    drawPin(g, canvas);
    syncLatitude(canvas);
    compass(g, 70, canvas.height - 80);
    const page = (canvas.height / 2 - view.y) / s, row = lens ? lens.inv(page) : page;      // the distances are those at mid-screen
    const middle = Number.isNaN(row) ? H / 2 : Math.max(0, Math.min(H, row));
    Detail.scaleBar(g, 130, canvas.height - 22, W * s * (lens ? lens.f(middle) : 1), 90 - middle / H * 180, world.radius_km, '#2b2620', 'rgba(244, 236, 214, 0.9)');
}

/** One copy of the world with its left edge at screen x = ox. */
function drawCopy(g, canvas, ox, oy, s) {
    g.setTransform(s, 0, 0, s, ox, oy);
    g.imageSmoothingEnabled = true;
    g.layer?.('Land and sea');
    if (fine) { /* the close picture is already on the screen */ }
    else if (!exporting || exporting.base === 'image') {
        g.drawImage(paper, 0, 0, 1, H, W - 0.5, 0, 1.5 / s + 0.5, H);   // (under the next copy, so no hairline shows)
        g.drawImage(paper, 0, 0);
    }
    else if (exporting.base !== 'none') exportBase(g, exporting.base);           // filled shapes (atlas-export.js)
    if (on('tint') && !fine) {
        g.layer?.('Realm shading');
        if (exporting) exportShading(g);
        else if (tint) { g.globalAlpha = 0.09; g.drawImage(tint, 0, 0); g.globalAlpha = 1; }
    }
    // the sea's ripples, the coast and the lakes
    g.layer?.('Coast');
    g.lineJoin = 'round'; g.lineCap = 'round';
    if (!fine && (!exporting || exporting.layers.ripples)) {
        g.strokeStyle = 'rgba(92,120,132,0.45)';
        ripples.forEach((path, k) => { g.lineWidth = (0.75 - 0.15 * k) / s; g.stroke(path); });
    }
    if (!fine) {
        g.strokeStyle = '#5c4a36'; g.lineWidth = 1.2 / s; g.stroke(coast);
        g.strokeStyle = '#6b8794'; g.lineWidth = 0.8 / s; g.stroke(lakes);
    }
    // the raster window on screen: what the grid, the rivers and the symbols need not look past
    const window_ = visible(canvas, ox, oy, s);
    if (lens) {
        g.strokeStyle = '#5c4a36'; g.lineWidth = 1.2 / s; g.beginPath(); outline(g); g.stroke();
    }
    if (on('grid')) { g.layer?.('Grid'); drawGrid(g, s, window_); }
    if (on('rivers')) {
        g.layer?.('Rivers');
        const zoom = s * H / refHeight();
        if (!exporting && riverData && riverDepthFor(zoom) !== riverDepth) buildRivers(riverData, riverDepthFor(zoom));   // (a close view wants finer bends)
        const [wx0, wx1, wy0, wy1] = window_;
        for (const [group, r] of riverPaths.entries()) {
            // the great rivers always, the smaller as the view comes closer
            if ((r.low >= 800 && zoom < 1.2 && r.low < 4000) || (r.low >= 150 && r.low < 800 && zoom < 2.2) || (r.low < 150 && zoom < 4)) continue;
            let path = r.path;
            if (lens) {
                path = new RecPath();
                for (const line of riverLines[group]) if (line[0][1] >= wy0 - 20 && line[0][1] <= wy1 + 20 && inX(line[0][0], wx0, wx1, 20)) trace(path, line);
            }
            const width = r.width / s * riverBoost(zoom);
            if (zoom > 4) { g.strokeStyle = 'rgba(244, 236, 214, 0.55)'; g.lineWidth = width * 1.9; g.stroke(path); }   // a pale edge lifts a close river off the land
            g.strokeStyle = zoom > 4 ? '#3f7da6' : '#6f97b0'; g.lineWidth = width; g.stroke(path);
        }
    }
    if (!exporting) drawRoutes(g, s, window_);
    g.setTransform(1, 0, 0, 1, 0, 0);
    const [x0, x1, y0, y1] = window_;                    // what lies on the screen of this copy, in raster pixels
    // labels and badges are placed from the whole picture, so a tiled export places them the same in every tile
    const [X0, X1, Y0, Y1] = exporting?.whole ? (lens ? [mid - W / 2, mid + W / 2, 0, H] : exporting.whole(ox, oy, s)) : window_;
    const m = 30 / s;                                  // (symbols reach this far past their point)
    if (on('symbols') && symbols) {
        g.layer?.('Terrain'); drawSymbols(g, ox, oy, s, x0 - m, x1 + m, y0 - m, y1 + m);
        if (shared) for (const [vx, vy, v] of vents) {
            if (!inX(vx, x0 - m, x1 + m) || vy < y0 - m || vy > y1 + m) continue;
            const [X, Y] = at(vx, vy);
            sharedSymbol(g, 'volcano', ox + X * s, oy + Y * s, ventSize(s, v), 0);
        }
    }
    if (borderPath && on('borders') && !fine) {
        g.layer?.('Borders');
        g.setTransform(s, 0, 0, s, ox, oy);
        g.strokeStyle = 'rgba(122,43,43,0.16)'; g.lineWidth = 5 / s; g.setLineDash([]); g.stroke(borderPath);
        g.strokeStyle = '#7a2b2b'; g.lineWidth = 1.2 / s; g.setLineDash([5 / s, 3 / s]); g.stroke(borderPath);
        g.setLineDash([]);
        g.setTransform(1, 0, 0, 1, 0, 0);
    }
    if (peoples && (on('peoples') || on('migration'))) { g.layer?.('Peoples'); drawPeoples(g, ox, oy, s, X0, X1, Y0, Y1); }
    if (on('names')) { g.layer?.('Realm names'); drawNames(g, ox, oy, s, X0, X1, Y0, Y1); }   // under the towns, as on a printed atlas
    if (on('places')) { g.layer?.('Settlements'); drawPlaces(g, ox, oy, s, X0, X1, Y0, Y1); }
    if (marks.key && (on('wars') || on('troubles'))) { g.layer?.('Wars and troubles'); drawMarks(g, ox, oy, s, X0, X1, Y0, Y1); }
}

/** The raster window [x0, x1, y0, y1] that shows on the screen from the copy at (ox, oy). */
const visible = (canvas, ox, oy, s) => Projection.visible(lens, mid, W, H, exporting ? Infinity : canvas.width, canvas.height, ox, oy, s);
const outline = g => Projection.outline(g, lens, mid, W);

/** The grid chosen, in page units (the transform is the copy's). */
const drawGrid = (g, s, window_) => Grid.draw(g, { shape: $('gridShape').value, km: +$('gridSize').value, radius: world.radius_km || 6371,
    truly: $('gridTrue').checked, W, H, s, lens, mid, window: window_, ink: ['rgba(90,70,50,0.3)', 'rgba(70,52,36,0.42)'] });

function drawSymbols(g, ox, oy, s, x0, x1, y0, y1) {
    if (!exporting && 2 * s > 28) { drawCloseSymbols(g, ox, oy, s, x0, x1, y0, y1); return; }   // closer than the set reaches
    // the finest level whose spacing is still about 11 pixels on screen
    let finest = 0;
    while (finest + 1 < SPACING.length && SPACING[finest + 1] * s >= 11) finest++;
    const size = Math.max(9, Math.min(24, SPACING[finest] * s * 1.15));
    const { x, y, kind, level, seed } = symbols, n = x.length;
    let lo = 0, hi = n;                                   // the symbols are sorted by y: find the band on screen
    while (lo < hi) { const m = (lo + hi) >> 1; if (y[m] < y0) lo = m + 1; else hi = m; }
    let drawn = 0;
    const placed = [];
    for (let k = lo; k < n && y[k] <= y1 + 3; k++) {
        if (level[k] > finest || !inX(x[k], x0, x1) || underVolcano(x[k], y[k], s, kind[k] <= SYM.hill ? 0.7 : 0.5)) continue;
        const [X, Y] = at(x[k], y[k]);
        const cell = Math.floor(y[k]) * W + ((Math.floor(x[k]) + W) % W);
        const what = standing(kind[k], climateOf[cell], seed[k]);
        if (!what) continue;
        placed.push([ox + X * s, oy + Y * s, what, size, seed[k], climateOf[cell]]);
        if (++drawn > 9000 && !exporting) break;
    }
    canopy(g, placed);
    for (const [X, Y, what, wide, chance] of placed) symbol(g, what, X, Y, wide, chance);
}

function label(g, text, x, y) {
    g.strokeStyle = HALO; g.lineWidth = 3; g.lineJoin = 'round';
    g.strokeText(text, x, y); g.fillText(text, x, y);
}

/** A settlement in its people's own style (symbols.json: home_<style>_<tier>; the delvers' gate in the mountain), when the people have one.
 *  Returns false where the plain mark is to be drawn. */
function peopleMark(g, x, y, p, capital) {
    const style = p.style;
    if (!shared || !style || style === 'common') return false;
    const tier = Lore.tier(p.size), size = { village: 22, town: 27, city: 33, metropolis: 38 }[tier] ?? 20;
    const id = style === 'delve' ? 'dwarf_gate' : `home_${style}_${tier === 'metropolis' ? 'city' : tier}`;
    if (!shared.symbols[id]) return false;
    sharedSymbol(g, id, x, y + 3, size * (capital ? 1.15 : 1), ((Number(p.id) || 0) * 0.137) % 1);
    if (capital) {                                                   // a gold crown over the seat of a realm
        const top = y + 3 - size * 1.15 * 0.05 * 26 - 3;
        g.beginPath(); g.moveTo(x - 4, top + 4); g.lineTo(x - 4.5, top - 1); g.lineTo(x - 2, top + 1.6); g.lineTo(x, top - 2); g.lineTo(x + 2, top + 1.6); g.lineTo(x + 4.5, top - 1); g.lineTo(x + 4, top + 4); g.closePath();
        g.fillStyle = '#d9a53a'; g.strokeStyle = '#3a2c1e'; g.lineWidth = 1; g.fill(); g.stroke();
    }
    return true;
}

function drawPlaces(g, ox, oy, s, x0, x1, y0, y1) {
    const zoom = s * H / refHeight();
    const detail = exporting ? 50 : +$('detail').value, least = Lore.leastWeight(zoom, detail) / 1.5;   // (names: only the larger of those shown, until close)
    const places = Lore.prominent(shown.places, { capitals: shown.capitals, realms: shown.realms, zoom, detail, at: p => {
        const px = (p.at[1] + 180) / 360 * W, py = (90 - p.at[0]) / 180 * H;
        if (!inX(px, x0, x1) || py < y0 || py > y1) return null;
        const [X, Y] = at(px, py);
        return [ox + X * s, oy + Y * s];
    } });
    const boxes = [];
    g.textBaseline = 'alphabetic';
    for (const p of places) {
        const px = (p.at[1] + 180) / 360 * W, py = (90 - p.at[0]) / 180 * H;
        if (!inX(px, x0, x1) || py < y0 || py > y1) continue;
        const [X, Y] = at(px, py), x = ox + X * s, y = oy + Y * s, capital = shown.capitals?.has(p.id);
        if (!peopleMark(g, x, y, p, capital)) Lore.settlement(g, x, y, p, capital, 'paper');   // village, town, city, deep town; a crown on a capital
        if (!p.name || (!capital && p.size < least * 2 && zoom < 4)) continue;
        g.font = capital ? `600 12px ${SERIF}` : `12px ${SERIF}`;
        g.fillStyle = INK;
        const w = g.measureText(p.name).width, bx = x + (p.size >= Lore.METRO ? 15 : p.size >= Lore.CITY || (p.under ?? 0) >= Lore.DEEP || shown.capitals?.has(p.id) ? 11 : 7), by = y - 3;
        const box = [bx - 1, by - 11, bx + w + 1, by + 3];
        if (boxes.some(b => b[0] < box[2] && box[0] < b[2] && b[1] < box[3] && box[1] < b[3])) continue;
        boxes.push(box);
        label(g, p.name, bx, by);
    }
}

function drawNames(g, ox, oy, s, x0, x1, y0, y1) {
    const boxes = [];
    g.textAlign = 'center'; g.textBaseline = 'middle';
    for (const l of labels) {
        if (!inX(l.x, x0, x1, 200) || l.y < y0 - 100 || l.y > y1 + 100) continue;
        let size = Math.min(34, 0.42 * Math.sqrt(l.area) * s);
        const text = l.realm.name.toUpperCase();
        g.font = `600 ${size}px ${SERIF}`;
        g.letterSpacing = `${(size * 0.22).toFixed(1)}px`;
        let w = g.measureText(text).width;
        const room = Math.max(3.4 * l.depth * s * (lens ? lens.f(l.y) : 1), 30);
        if (w > room) { size *= room / w; w = room; }
        if (size < 7.5) continue;
        g.font = `600 ${size}px ${SERIF}`;
        g.letterSpacing = `${(size * 0.22).toFixed(1)}px`;
        w = g.measureText(text).width;
        const [X, Y] = at(l.x, l.y), x = ox + X * s, y = oy + Y * s;
        const box = [x - w / 2, y - size * 0.6, x + w / 2, y + size * 0.6];
        if (boxes.some(b => b[0] < box[2] && box[0] < b[2] && b[1] < box[3] && box[1] < b[3])) continue;
        boxes.push(box);
        g.fillStyle = 'rgba(74,40,32,0.62)';
        label(g, text, x, y);
        const how = l.realm.regime_label;
        if (how && size >= 13) {
            const small = Math.max(10, size * 0.45);
            g.font = `italic ${small}px ${SERIF}`; g.letterSpacing = '0px';
            const y2 = y + size * 0.62 + small * 0.6, w2 = g.measureText(how).width;
            const box2 = [x - w2 / 2, y2 - small * 0.6, x + w2 / 2, y2 + small * 0.6];
            if (!boxes.some(b => b[0] < box2[2] && box2[0] < b[2] && b[1] < box2[3] && box2[1] < b[3])) {
                boxes.push(box2);
                g.fillStyle = 'rgba(74,58,40,0.7)';
                label(g, how, x, y2);
            }
        }
    }
    g.letterSpacing = '0px'; g.textAlign = 'start'; g.textBaseline = 'alphabetic';
}

/** A plain compass rose. */
function compass(g, x, y) {
    g.save();
    g.translate(x, y);
    g.strokeStyle = INK; g.lineWidth = 1;
    g.beginPath(); g.arc(0, 0, 26, 0, 2 * Math.PI); g.fillStyle = 'rgba(239,228,200,0.75)'; g.fill(); g.stroke();
    for (let k = 0; k < 4; k++) {
        g.rotate(Math.PI / 2);
        g.beginPath(); g.moveTo(0, -34); g.lineTo(5, -5); g.lineTo(0, 0); g.closePath(); g.fillStyle = INK; g.fill();
        g.beginPath(); g.moveTo(0, -34); g.lineTo(-5, -5); g.lineTo(0, 0); g.closePath(); g.fillStyle = '#f4ecd6'; g.fill(); g.stroke();
    }
    g.rotate(-2 * Math.PI);
    g.font = `600 12px ${SERIF}`; g.fillStyle = INK; g.textAlign = 'center';
    g.fillText('N', 0, -38);
    g.restore();
}

// ── going to a place by latitude and longitude, and scrolling north and south ──

let pin = null, pinTimer = null;                  // the place last gone to: { px, py }, ringed on the map for a few seconds
function goTo(lat, lon) {
    const canvas = $('map');
    lens = Projection.lens($('projection').value, W, H);
    const px = (lon + 180) / 360 * W, py = (90 - lat) / 180 * H;
    view.scale = Math.min(mostScale(canvas), Math.max(view.scale, leastScale(canvas) * 6));      // near enough to see the land there
    view.x = canvas.width / 2 - px * view.scale;
    view.y = canvas.height / 2 - (lens ? lens.y(py) : py) * view.scale;
    pin = { px, py };
    clearTimeout(pinTimer); pinTimer = setTimeout(() => { pin = null; requestDraw(); }, 8000);
    requestDraw();
}

/** A ring and cross-hair on the place gone to. */
function drawPin(g, canvas) {
    if (!pin) return;
    const s = view.scale;
    let X, Y;
    if (lens) { X = canvas.width / 2 + wrapX(pin.px - mid) * lens.f(pin.py) * s; Y = view.y + lens.y(pin.py) * s; }
    else { X = view.x + pin.px * s; Y = view.y + pin.py * s; const width = W * s; X += Math.round((canvas.width / 2 - X) / width) * width; }
    g.save();
    g.lineWidth = 3; g.strokeStyle = 'rgba(255,255,255,0.85)'; g.beginPath(); g.arc(X, Y, 16, 0, 2 * Math.PI); g.stroke();
    g.lineWidth = 1.6; g.strokeStyle = '#7a2b2b'; g.beginPath(); g.arc(X, Y, 16, 0, 2 * Math.PI);
    g.moveTo(X - 24, Y); g.lineTo(X - 8, Y); g.moveTo(X + 8, Y); g.lineTo(X + 24, Y); g.moveTo(X, Y - 24); g.lineTo(X, Y - 8); g.moveTo(X, Y + 8); g.lineTo(X, Y + 24);
    g.stroke();
    g.restore();
}

/** The latitude at the middle of the screen, kept on the slider by the map's side. */
function syncLatitude(canvas) {
    const page = (canvas.height / 2 - view.y) / view.scale, row = lens ? lens.inv(page) : page;
    if (!Number.isNaN(row)) $('latitude').value = (90 - Math.max(0, Math.min(H, row)) / H * 180).toFixed(1);
}

function jumpControls() {
    $('jump').addEventListener('submit', event => {
        event.preventDefault();
        const where = Nav.parse($('jumpTo').value);
        $('jumpTo').classList.toggle('bad', !where);
        if (!where) { $('status').textContent = 'Give a latitude and longitude, such as 12.5, -45 or 12.5 N 45 W.'; return; }
        $('status').textContent = '';
        goTo(where.lat, where.lon);
    });
    $('jumpTo').addEventListener('input', () => $('jumpTo').classList.remove('bad'));
    $('latitude').addEventListener('input', () => {
        const canvas = $('map'), row = (90 - +$('latitude').value) / 180 * H;
        lens = Projection.lens($('projection').value, W, H);
        view.y = canvas.height / 2 - (lens ? lens.y(row) : row) * view.scale;
        requestDraw();
    });
}

// ── the pointer ──

function interaction() {
    const canvas = $('map'), tip = $('tip');
    const point = e => { const r = canvas.getBoundingClientRect(); return [(e.clientX - r.left) * canvas.width / r.width, (e.clientY - r.top) * canvas.height / r.height]; };
    let drag = null;
    canvas.addEventListener('pointerdown', e => { drag = { from: point(e), x: view.x, y: view.y, moved: false }; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener('pointermove', e => {
        const [x, y] = point(e);
        if (drag) {
            pin = null;
            const dx = x - drag.from[0], dy = y - drag.from[1];
            if (!drag.moved && Math.hypot(dx, dy) < 4) return;
            drag.moved = true; canvas.classList.add('dragging'); tip.style.display = 'none';
            view.x = drag.x + dx; view.y = drag.y + dy;
            requestDraw();
            return;
        }
        hover(x, y, e.clientX, e.clientY);
    });
    canvas.addEventListener('pointerup', e => {
        const clicked = drag && !drag.moved;
        drag = null; canvas.classList.remove('dragging');
        if (!clicked) return;
        const hit = toRaster(...point(e));
        const town = hit && hit[1] >= 0 && hit[1] < H && on('places') ? townAt(...hit) : null;
        if (town) { openPlan(town); return; }
        if (!on('peoples')) return;
        if (hit && hit[1] >= 0 && hit[1] < H) openSociety(...hit);
    });
    canvas.addEventListener('pointerleave', () => { tip.style.display = 'none'; $('coords').textContent = 'Pointer: –'; });
    canvas.addEventListener('wheel', e => {
        $('tip').style.display = 'none';            // what was under the pointer has moved
        e.preventDefault();
        if (e.shiftKey || (e.deltaX && !e.deltaY)) {            // Shift + wheel (or a sideways swipe) scrolls the map instead of zooming it
            const d = e.deltaY || e.deltaX;
            if (e.shiftKey) view.y -= d; else view.x -= d;
            requestDraw();
            return;
        }
        const [x, y] = point(e), before = view.scale;
        view.scale *= Math.exp(-e.deltaY * 0.0015);
        view.scale = Math.min(mostScale(canvas), Math.max(leastScale(canvas), view.scale));
        view.x = x - (x - view.x) * view.scale / before;
        view.y = y - (y - view.y) * view.scale / before;
        requestDraw();
    }, { passive: false });
    window.addEventListener('keydown', e => {                  // arrows pan; the east-west wrap is endless
        const step = 80, page = $('map').height * 0.8;
        const moves = { ArrowLeft: [step, 0], ArrowRight: [-step, 0], ArrowUp: [0, step], ArrowDown: [0, -step], PageUp: [0, page], PageDown: [0, -page] };
        if (!moves[e.key] || e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return;
        e.preventDefault();
        view.x += moves[e.key][0]; view.y += moves[e.key][1];
        requestDraw();
    });
    new ResizeObserver(() => {
        canvas.width = canvas.clientWidth; canvas.height = canvas.clientHeight; draw();
        document.documentElement.style.setProperty('--map-top', `${canvas.offsetTop + 4}px`);     // (panels open below the bar)
    }).observe(canvas);
}

let pending = false;
function requestDraw() {
    if (pending) return;
    pending = true;
    requestAnimationFrame(() => { pending = false; draw(); });
}

/** The town whose mark is at a raster point (the mark stands above its foot), if any: a generous box, the nearest mark wins. */
function townAt(fx, fy) {
    const lon = fx / W * 360 - 180, lat = 90 - fy / H * 180, k = H / 180 * view.scale, kx = W / 360 * view.scale * (lens ? lens.f(fy) : 1);
    let best = null, least = Infinity;
    for (const p of shown.places) {
        const dx = (((p.at[1] - lon + 540) % 360) - 180) * kx, dy = (p.at[0] - lat) * k + 4;     // (the mark's middle is a little above the place)
        if (Math.abs(dx) > 14 || Math.abs(dy) > 17) continue;
        const d = Math.hypot(dx, dy) - Math.min(3, Math.log10(Math.max(p.size, 10)));         // (the bigger of two close marks wins)
        if (d < least) { least = d; best = p; }
    }
    return best;
}

/** The plan of a town as it stands in the year shown (a link, so the one window can show it as a page). */
function openPlan(town) {
    const link = document.createElement('a');
    link.href = `/town?id=${town.id}${$('follow').checked ? '' : `&year=${yearShown()}`}`;
    link.dataset.page = 'town';
    document.body.append(link);
    link.click();
    link.remove();
}

/** The latitude and longitude under screen point (x, y), written in the bar. */
function showCoords(x, y) {
    const hit = toRaster(x, y), out = $('coords');
    if (!hit || hit[1] < 0 || hit[1] >= H) { out.textContent = 'Pointer: –'; return; }
    out.textContent = Nav.format(90 - hit[1] / H * 180, hit[0] / W * 360 - 180);
}

function hover(x, y, cx, cy) {
    const tip = $('tip'), hit = toRaster(x, y);
    showCoords(x, y);
    const px = hit ? Math.floor(hit[0]) : 0, py = hit ? Math.floor(hit[1]) : -1;
    const badge = marksHere(x, y);
    if (badge) { showTip(badge, cx, cy); return; }
    const mark = hit && hit[1] >= 0 && hit[1] < H && on('places') ? townAt(...hit) : null;      // icons come before the terrain under them
    if (mark) {
        $('map').style.cursor = 'pointer';
        showTip(`<b>${escape(mark.name || 'A settlement')}</b><br><i>${Lore.kindOf(mark)}${shown.capitals?.has(mark.id) ? ', capital of its realm' : ''}</i>`
            + `<br>${mark.size.toLocaleString()} people` + ((mark.under ?? 0) > 0.05 ? `, ${Math.round(100 * mark.under)} % under the mountain` : '')
            + '<br><i style="opacity:.75">Click to draw its plan</i>', cx, cy);
        return;
    }
    $('map').style.cursor = '';
    if (py < 0 || py >= H || water[py * W + px] === 1) { tip.style.display = 'none'; return; }
    const cell = cellOf[py * W + px], v = shown.owner ? shown.owner[cell] : 0;
    const lines = [];
    if (water[py * W + px] === 2) lines.push('<b>Lake</b>');
    else { const land = Lore.landTip(cells, landRanks, climateOf[py * W + px], Math.max(0, elev[py * W + px]), shown.cleared?.[climateOf[py * W + px]]); if (land) lines.push(land); }
    const [fx, fy] = hit;                                 // (not rounded: towns by the pointer)
    const lon = fx / W * 360 - 180, lat = 90 - fy / H * 180;
    if (v > 0) {
        const r = shown.byId.get(v - 1);
        if (r) {
            const how = [r.regime_label, r.stance && r.stance !== 'neutral' ? r.stance_label?.toLowerCase() : null].filter(Boolean).join(', ');
            lines.push(`<b>${escape(r.name)}</b> (${escape(r.title)})` + (how ? `<br><i>${escape(how)}</i>` : '')
                + (r.ruler ? `<br>Ruled by <b>${escape(r.ruler.name)}</b>` : '')
                + `<br>${(r.people ?? 0).toLocaleString()} people, ${r.towns ?? 0} ${r.towns === 1 ? 'town' : 'towns'}`
                + (enemiesOf(r.id).length ? `<br><b style="color:#7a2b2b">At war</b> with ${enemiesOf(r.id).map(escape).join(', ')}` : '')
                + (foughtOf(r.id).length ? `<br><span style="color:#7a2b2b">Lately fought</span> ${foughtOf(r.id).map(escape).join(', ')}` : ''));
        }
    } else if (shown.owner) lines.push('<i>Unclaimed land</i>');
    const folk = peoplesHere(px, py);
    if (folk) lines.push(folk);
    if (!lines.length) { tip.style.display = 'none'; return; }
    if (peoples && on('peoples') && lines.some(l => l.startsWith('<b>Peoples here'))) lines.push('<i style="opacity:.75">Click to meet them</i>');
    showTip(lines.join('<hr style="border:none;border-top:1px solid #b9a57e;margin:4px 0">'), cx, cy);
}

function showTip(html, cx, cy) {
    const tip = $('tip');
    tip.innerHTML = html;
    tip.style.display = 'block';
    tip.style.left = Math.min(cx + 14, window.innerWidth - tip.offsetWidth - 8) + 'px';
    tip.style.top = Math.min(cy + 14, window.innerHeight - tip.offsetHeight - 8) + 'px';
}

const escape = text => String(text).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

async function command(action) {
    const response = await fetch('/api/history/control', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Histsim': '1' }, body: JSON.stringify({ action }) });
    if (!response.ok) throw new Error((await response.json().catch(() => ({}))).error || response.statusText);
}

function controls() {
    $('play').addEventListener('click', () => command(status?.playing ? 'pause' : 'play').then(refreshStatus).catch(e => { $('status').textContent = e.message; }));
    $('timeline').addEventListener('input', () => { $('follow').checked = false; loadYear(); });
    $('relief').addEventListener('change', () => { buildPaper(); draw(); });   // (the shading is painted into the land)
    $('contours').addEventListener('change', draw);
    $('follow').addEventListener('change', () => { if ($('follow').checked) $('timeline').value = $('timeline').max; loadYear(); });
    { const v = localStorage.getItem('histsim.routeWidth'); if (v !== null && Number.isFinite(+v)) $('routeWidth').value = v; }
    $('routeWidth').addEventListener('input', () => { localStorage.setItem('histsim.routeWidth', $('routeWidth').value); requestDraw(); });
    $('detail').value = Lore.detail.get();
    $('detail').addEventListener('input', () => { Lore.detail.set($('detail').value); requestDraw(); });
    for (const id of ['tint', 'borders', 'symbols', 'rivers', 'roads', 'seaRoutes', 'tradeRoutes', 'places', 'names', 'projection']) $(id).addEventListener('change', draw);
    const gridControls = () => { $('gridOptions').hidden = !$('grid').checked; $('gridSize').hidden = $('gridTrueLabel').hidden = $('gridShape').value === 'latlon'; };
    for (const id of ['grid', 'gridShape', 'gridSize', 'gridTrue']) $(id).addEventListener('change', () => { gridControls(); draw(); });
    gridControls();
    for (const id of ['wars', 'troubles']) $(id).addEventListener('change', () => loadMarks(yearShown() ?? status?.frames.at(-1)).then(draw).catch(e => { $('status').textContent = e.message; }));
    for (const id of ['peoples', 'migration']) $(id).addEventListener('change', () => loadPeoples().then(draw).catch(e => { $('status').textContent = e.message; }));
    // saving, where the app (not a bare viewer) is serving: as the world viewer's own button does
    fetch('/api/app/current').then(r => r.ok ? r.json() : null).then(c => { if (c) $('saveHistory').hidden = $('saveKind').hidden = $('closeWorld').hidden = false; }).catch(() => {});
    let savedYear = -1;                                  // (the year this page last saved, so closing does not save it again)
    $('closeWorld').addEventListener('click', async () => {      // as the world viewer's own button: save what is new, close the world, go to the worlds
        const post = (url, body) => fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Histsim': '1' }, body: JSON.stringify(body) });
        try {
            $('closeWorld').disabled = true; $('saveNote').textContent = 'Saving and closing…';
            if (status?.frames?.length && !status.loading && status.year !== savedYear) { const r = await post('/api/app/history_save', { auto: true }); if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || 'Could not save.'); }
            await post('/api/app/close', {});
            location.href = '/';
        } catch (e) { $('closeWorld').disabled = false; $('saveNote').textContent = e.message; }
    });
    $('saveHistory').addEventListener('click', async () => {
        const name = prompt('A name for this saved history:', `Year ${status?.year ?? 0}`);
        if (name === null) return;
        $('saveNote').textContent = 'Saving…';
        const r = await fetch('/api/app/history_save', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Histsim': '1' }, body: JSON.stringify({ name, kind: $('saveKind').value }) });
        const b = await r.json().catch(() => ({}));
        $('saveNote').textContent = r.ok ? 'Saved.' : (b.error || 'Could not save.');
        if (r.ok) savedYear = status?.year;
        setTimeout(() => { $('saveNote').textContent = ''; }, 4000);
    });
    setInterval(() => { if (status?.playing || status?.starting || status?.loading) refreshStatus().catch(() => {}); }, 2000);
    window.addEventListener('message', e => { if (e.origin === location.origin && e.data?.histsim === 'shown') refreshStatus().catch(() => {}); });
}

async function start() {
    world = await get('/api/world');
    ({ width: W, height: H } = world.raster);
    $('title').textContent = world.name;
    document.title = `${world.name}: realm map`;
    shared = await fetch('/symbols.json').then(r => r.ok ? r.json() : null).catch(() => null);
    let rs, rlat, rlon, rflow;
    [cellOf, elev, water, rs, rlat, rlon, rflow, cells.koppen, cells.relief, cells.elevation, cells.wetland, cells.rain] = await Promise.all([
        get('/api/raster_cell', Int32Array), get('/api/raster_elevation_m', Int16Array), get('/api/raster_water', Uint8Array),
        get('/api/river_start', Int32Array), get('/api/river_lat', Float32Array), get('/api/river_lon', Float32Array),
        get('/api/river_flow', Float32Array),
        get('/api/layer?key=koppen', Float32Array), get('/api/layer?key=relief_m', Float32Array),
        get('/api/layer?key=elevation_m', Float32Array), get('/api/layer?key=wetland', Float32Array),
        get('/api/layer?key=precip_mm', Float32Array),
    ]);
    cells.temp = await get('/api/layer?key=temp_c&month=-1', Float32Array);
    try {
        const [vent, lat, lon] = await Promise.all([get('/api/layer?key=volcano&month=-1', Float32Array), get('/api/lat', Float32Array), get('/api/lon', Float32Array)]);
        vents = [];
        vent.forEach((v, c) => { if (v >= 0.3) vents.push([(lon[c] + 180) / 360 * W, (90 - lat[c]) / 180 * H, v]); });
        vents.sort((a, b) => b[2] - a[2]);                   // the strongest first, none within 14 pixels of a stronger one
        vents = vents.filter((v, k) => v[2] >= 0.5 && !vents.slice(0, k).some(u => Math.abs(u[0] - v[0]) < 22 && Math.abs(u[1] - v[1]) < 22));
        vents.sort((a, b) => a[1] - b[1]);
    } catch { vents = []; }
    cells.koppen = Uint8Array.from(cells.koppen, v => Number.isNaN(v) ? 0 : v);
    $('status').textContent = 'Drawing the land…';
    await new Promise(r => setTimeout(r, 0));
    spreadClimate();
    landRanks = Lore.landRanks(cells);
    buildPaper();
    buildRivers({ start: rs, lat: rlat, lon: rlon, flow: rflow });
    placeSymbols();
    controls();
    jumpControls();
    interaction();
    view.scale = $('map').clientHeight / H;
    draw();
    $('status').textContent = '';
    await refreshStatus();
}

start().catch(error => { $('status').textContent = 'Could not start: ' + error.message; });
