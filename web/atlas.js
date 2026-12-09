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
    if (!response.ok) throw new Error((await response.json().catch(() => ({}))).error || response.statusText);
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
let symbols = null;                   // candidate symbols (see placeSymbols)

// ── the year shown ──
let status = null, shown = { key: '', year: null, realms: [], byId: new Map(), places: [], owner: null };
let tint = null, borderPath = null, labels = [], realmLabel = null;
let view = { scale: 0, x: 0, y: 0 };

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

/** Chamfer distance (pixels) from every pixel to the nearest pixel where `inside` is false. */
function distance(inside) {
    const d = new Float32Array(W * H), far = 1e6, D = Math.SQRT2;
    for (let i = 0; i < W * H; i++) d[i] = inside(i) ? far : 0;
    const pass = (j0, j1, dj, i0, i1, di) => {
        for (let j = j0; j !== j1; j += dj) {
            for (let i = i0; i !== i1; i += di) {
                const p = j * W + i;
                if (!d[p]) continue;
                let best = d[p];
                const back = i - di;
                if (back >= 0 && back < W) best = Math.min(best, d[p - di] + 1);
                const pj = j - dj;
                if (pj >= 0 && pj < H) {
                    best = Math.min(best, d[pj * W + i] + 1);
                    if (back >= 0 && back < W) best = Math.min(best, d[pj * W + back] + D);
                    const ahead = i + di;
                    if (ahead >= 0 && ahead < W) best = Math.min(best, d[pj * W + ahead] + D);
                }
                d[p] = best;
            }
        }
    };
    pass(0, H, 1, 0, W, 1);
    pass(H - 1, -1, -1, W - 1, -1, -1);
    return d;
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
                const c = cellOf[p], k = KOPPEN[cells.koppen[c]] || 'Ocean';
                rgb = landColour(k);
                const e = Math.max(0, elev[p]);
                const brown = Math.min(0.35, e / 9000);                         // high ground a little browner
                rgb = [rgb[0] * (1 - brown) + 196 * brown, rgb[1] * (1 - brown) + 176 * brown, rgb[2] * (1 - brown) + 140 * brown];
                const dx = (elev[j * W + (i + 1) % W] - elev[j * W + (i + W - 1) % W]) / squeeze;
                const dy = (j > 0 && j < H - 1) ? elev[p + W] - elev[p - W] : 0;
                const k2 = Math.min(1.06, Math.max(0.86, 1 + (dx + dy) / 6000));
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

function buildRivers(r) {
    const groups = [[30, 150, 0.6], [150, 800, 0.9], [800, 4000, 1.3], [4000, Infinity, 1.8]];
    riverPaths = groups.map(([low, high, width]) => {
        const path = new RecPath();
        for (let k = 0; k + 1 < r.start.length; k++) {
            for (let i = r.start[k] + 1; i < r.start[k + 1]; i++) {
                const q = r.flow[i];
                if (q < low || q >= high || Math.abs(r.lon[i] - r.lon[i - 1]) > 180) continue;
                path.moveTo((r.lon[i - 1] + 180) / 360 * W, (90 - r.lat[i - 1]) / 180 * H);
                path.lineTo((r.lon[i] + 180) / 360 * W, (90 - r.lat[i]) / 180 * H);
            }
        }
        return { path, width, low };
    });
}

// ── terrain symbols ──
const SYM = { mountain: 1, peak: 2, hill: 3, conifer: 4, broadleaf: 5, jungle: 6, grass: 7, dunes: 8, marsh: 9, ice: 10 };
const SPACING = [16, 8, 4, 2];                  // raster pixels between candidates, coarse to fine

/** Where symbols may stand, at four densities; the view draws the levels whose spacing is wide enough on screen. */
function placeSymbols() {
    const landScore = [];
    const score = c => cells.relief[c] + 0.1 * Math.max(0, cells.elevation[c] - 500);
    for (let c = 0; c < cells.relief.length; c++) if (!Number.isNaN(cells.relief[c])) landScore.push(score(c));
    landScore.sort((a, b) => a - b);
    const pct = q => landScore[Math.min(landScore.length - 1, Math.floor(q * landScore.length))] ?? Infinity;
    const PEAK = pct(0.985), MOUNTAIN = pct(0.93), HILL = pct(0.82);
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
                const c = cellOf[p], k = KOPPEN[cells.koppen[c]] || 'Ocean', r = hash(i, j, 3);
                const rain = cells.rain[c] * 12, m = score(c), wet = cells.wetland[c];
                let kind = 0;
                if (k === 'EF') kind = r < 0.35 ? SYM.ice : 0;
                else if (m >= PEAK) kind = SYM.peak;
                else if (m >= MOUNTAIN) kind = SYM.mountain;
                else if (wet > 0.35 && cells.relief[c] < 120) kind = r < 0.6 ? SYM.marsh : 0;
                else if (m >= HILL) kind = r < 0.75 ? SYM.hill : 0;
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
}

/** One symbol at screen point (x, y) = the middle of its foot, s pixels across. */
function symbol(g, kind, x, y, s, seed) {
    const lean = (seed - 0.5) * 0.3;
    g.beginPath();
    switch (kind) {
        case SYM.peak:
        case SYM.mountain: {
            const big = kind === SYM.peak ? 1.45 : 1, w = s * big * (0.9 + 0.3 * seed), h = w * (0.75 + 0.25 * seed);
            const top = x + w * lean;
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
            const w = s * (0.9 + 0.3 * seed);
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

async function refreshStatus() {
    status = await get('/api/history/status');
    const frames = status.frames;
    $('timeline').max = Math.max(0, frames.length - 1);
    if ($('follow').checked) $('timeline').value = $('timeline').max;
    $('play').textContent = status.playing ? 'Pause' : 'Play';
    await loadYear();
}

async function loadYear() {
    if (exporting) return;                           // (the year shown holds still while a file is drawn)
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
        const [net, realms, owner] = await Promise.all([
            get('/api/history/network' + at),
            kingdoms() ? get('/api/history/realms' + at) : [],
            kingdoms() ? get('/api/history/layer?key=realm' + (at ? '&' + at.slice(1) : ''), Float32Array) : null,
        ]);
        if (key !== shown.key) return;
        shown = { key, year, at: net.year, realms, byId: new Map(realms.map(r => [r.id, r])), places: net.places, owner };   // (at: the year itself, also when following now)
        shown.capitals = new Set(realms.map(r => r.capital));
        if (owner) buildRealms(owner); else { tint = null; borderPath = null; labels = []; }
        await loadPeoples().catch(error => { $('status').textContent = 'Could not load the peoples: ' + error.message; });
        await loadMarks(year ?? status.frames[status.frames.length - 1]).catch(error => { $('status').textContent = 'Could not load the wars: ' + error.message; });
        if (key !== shown.key) return;
        $('status').textContent = '';
        draw();
    } catch (error) {
        $('status').textContent = 'Could not load the year: ' + error.message;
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
        const x = ox + ((cc + 0.5) * tw + mx / total) * s, y = oy + ((row + 0.5) * th + my / total) * s;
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
    const x = ox + ((cc + 0.5) * level.tw + level.sx[k][t] / level.now[k][t]) * s;
    const y = oy + ((row + 0.5) * level.th + level.sy[k][t] / level.now[k][t]) * s - 6;   // from the figures' middle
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
    if (on('wars')) for (const w of marks.pairs) {
        const [ax, ay] = pixelOf(w.a_at);
        let [bx, by] = pixelOf(w.b_at);
        if (bx - ax > width / 2) bx -= width; else if (ax - bx > width / 2) bx += width;   // the short way round
        const mx = (ax + bx) / 2, my = (ay + by) / 2;
        if (Math.max(ax, bx) < x0 - 50 || Math.min(ax, bx) > x1 + 50 || my < y0 - 50 || my > y1 + 50) continue;
        const going = w.ended === null;                 // still being fought; else ended within the 50 years
        g.save();
        g.globalAlpha = going ? 1 : 0.55;
        g.strokeStyle = going ? 'rgba(122,43,43,0.6)' : 'rgba(122,43,43,0.35)'; g.lineWidth = going ? 1.6 : 1.1; g.setLineDash([6, 4]);
        g.beginPath(); g.moveTo(ox + ax * s, oy + ay * s); g.lineTo(ox + bx * s, oy + by * s); g.stroke();
        g.setLineDash([]);
        badge(g, 'swords', ox + mx * s, oy + my * s, going ? 10.5 : 8.5, w.list.length, going);
        g.restore();
        marks.drawn.push({ war: w, at: [ox + mx * s, oy + my * s] });
    }
    if (!on('troubles')) return;
    // troubles close together on screen share a badge: the worst one's glyph, and the count
    const clusters = [];
    for (const t of marks.groups) {
        const [px, py] = pixelOf(t.at);
        if (px < x0 || px > x1 || py < y0 || py > y1) continue;
        const x = ox + px * s + 11, y = oy + py * s - 14;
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
    const hit = marks.drawn?.find(d => Math.hypot(d.at[0] - x, d.at[1] - y) < 11);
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
    const least = canvas.height / H;
    view.scale = Math.min(least * 14, Math.max(least, view.scale));
    const width = W * view.scale;
    view.x = ((view.x % width) + width) % width;                   // one copy always starts at or left of the edge
    if (view.x > 0) view.x -= width;
    const height = H * view.scale;
    view.y = height <= canvas.height ? (canvas.height - height) / 2 : Math.min(0, Math.max(canvas.height - height, view.y));
}

function draw() {
    const canvas = $('map'), g = canvas.getContext('2d');
    if (!paper || exporting) return;                  // (an export redraws when it is done)
    clampView(canvas);
    const s = view.scale, width = W * s;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.fillStyle = '#2b2620'; g.fillRect(0, 0, canvas.width, canvas.height);
    marks.drawn = [];                              // (where the badges are on screen, for the tooltip)
    for (let ox = view.x; ox < canvas.width; ox += width) drawCopy(g, canvas, ox, view.y, s);
    g.setTransform(1, 0, 0, 1, 0, 0);
    compass(g, 70, canvas.height - 80);
}

/** One copy of the world with its left edge at screen x = ox. */
function drawCopy(g, canvas, ox, oy, s) {
    g.setTransform(s, 0, 0, s, ox, oy);
    g.imageSmoothingEnabled = true;
    g.layer?.('Land and sea');
    if (!exporting || exporting.base === 'image') g.drawImage(paper, 0, 0);
    else if (exporting.base !== 'none') exportBase(g, exporting.base);           // filled shapes (atlas-export.js)
    if (on('tint')) {
        g.layer?.('Realm shading');
        if (exporting) exportShading(g);
        else if (tint) { g.globalAlpha = 0.09; g.drawImage(tint, 0, 0); g.globalAlpha = 1; }
    }
    // the sea's ripples, the coast and the lakes
    g.layer?.('Coast');
    g.lineJoin = 'round'; g.lineCap = 'round';
    if (!exporting || exporting.layers.ripples) {
        g.strokeStyle = 'rgba(92,120,132,0.45)';
        ripples.forEach((path, k) => { g.lineWidth = (0.75 - 0.15 * k) / s; g.stroke(path); });
    }
    g.strokeStyle = '#5c4a36'; g.lineWidth = 1.2 / s; g.stroke(coast);
    g.strokeStyle = '#6b8794'; g.lineWidth = 0.8 / s; g.stroke(lakes);
    if (on('grid')) {
        g.layer?.('Grid');
        g.strokeStyle = 'rgba(90,70,50,0.25)'; g.lineWidth = 0.7 / s; g.beginPath();
        for (let lon = -180; lon <= 180; lon += 30) { const x = (lon + 180) / 360 * W; g.moveTo(x, 0); g.lineTo(x, H); }
        for (let lat = -60; lat <= 60; lat += 30) { const y = (90 - lat) / 180 * H; g.moveTo(0, y); g.lineTo(W, y); }
        g.stroke();
    }
    if (on('rivers')) {
        g.layer?.('Rivers');
        const zoom = s * H / refHeight();
        g.strokeStyle = '#6f97b0';
        for (const r of riverPaths) {
            // the great rivers always, the smaller as the view comes closer
            if ((r.low >= 800 && zoom < 1.2 && r.low < 4000) || (r.low >= 150 && r.low < 800 && zoom < 2.2) || (r.low < 150 && zoom < 4)) continue;
            g.lineWidth = r.width / s * Math.min(1.6, 0.8 + 0.2 * zoom);
            g.stroke(r.path);
        }
    }
    g.setTransform(1, 0, 0, 1, 0, 0);
    // what lies on the screen of this copy, in raster pixels
    const x0 = -ox / s - 2, x1 = (canvas.width - ox) / s + 2, y0 = -oy / s - 2, y1 = (canvas.height - oy) / s + 2;
    // labels and badges are placed from the whole picture, so a tiled export places them the same in every tile
    const [X0, X1, Y0, Y1] = exporting?.whole ? exporting.whole(ox, oy, s) : [x0, x1, y0, y1];
    const m = 30 / s;                                  // (symbols reach this far past their point)
    if (on('symbols') && symbols) { g.layer?.('Terrain'); drawSymbols(g, ox, oy, s, x0 - m, x1 + m, y0 - m, y1 + m); }
    if (borderPath && on('borders')) {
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

function drawSymbols(g, ox, oy, s, x0, x1, y0, y1) {
    // the finest level whose spacing is still about 11 pixels on screen
    let finest = 0;
    while (finest + 1 < SPACING.length && SPACING[finest + 1] * s >= 11) finest++;
    const size = Math.max(9, Math.min(24, SPACING[finest] * s * 1.15));
    const { x, y, kind, level, seed } = symbols, n = x.length;
    let lo = 0, hi = n;                                   // the symbols are sorted by y: find the band on screen
    while (lo < hi) { const m = (lo + hi) >> 1; if (y[m] < y0) lo = m + 1; else hi = m; }
    let drawn = 0;
    for (let k = lo; k < n && y[k] <= y1 + 3; k++) {
        if (level[k] > finest || x[k] < x0 || x[k] > x1) continue;
        symbol(g, kind[k], ox + x[k] * s, oy + y[k] * s, size, seed[k]);
        if (++drawn > 9000 && !exporting) break;
    }
}

function label(g, text, x, y) {
    g.strokeStyle = HALO; g.lineWidth = 3; g.lineJoin = 'round';
    g.strokeText(text, x, y); g.fillText(text, x, y);
}

function drawPlaces(g, ox, oy, s, x0, x1, y0, y1) {
    const zoom = s * H / refHeight();
    const least = zoom < 1.5 ? 20000 : zoom < 3 ? 6000 : zoom < 6 ? 2000 : 0;
    const places = shown.places.filter(p => p.size >= least || shown.capitals?.has(p.id) || ((p.under ?? 0) >= Lore.DEEP && p.size >= least / 4))
        .sort((a, b) => b.size - a.size);
    const boxes = [];
    g.textBaseline = 'alphabetic';
    for (const p of places) {
        const px = (p.at[1] + 180) / 360 * W, py = (90 - p.at[0]) / 180 * H;
        if (px < x0 || px > x1 || py < y0 || py > y1) continue;
        const x = ox + px * s, y = oy + py * s, capital = shown.capitals?.has(p.id);
        Lore.settlement(g, x, y, p, capital, 'paper');   // village, town, city, deep town; a crown on a capital
        if (!p.name || (!capital && p.size < least * 2 && zoom < 4)) continue;
        g.font = capital ? `600 12px ${SERIF}` : `12px ${SERIF}`;
        g.fillStyle = INK;
        const w = g.measureText(p.name).width, bx = x + (p.size >= Lore.CITY || (p.under ?? 0) >= Lore.DEEP ? 11 : 7), by = y - 3;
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
        if (l.x < x0 - 200 || l.x > x1 + 200 || l.y < y0 - 100 || l.y > y1 + 100) continue;
        let size = Math.min(34, 0.42 * Math.sqrt(l.area) * s);
        const text = l.realm.name.toUpperCase();
        g.font = `600 ${size}px ${SERIF}`;
        g.letterSpacing = `${(size * 0.22).toFixed(1)}px`;
        let w = g.measureText(text).width;
        const room = Math.max(3.4 * l.depth * s, 30);
        if (w > room) { size *= room / w; w = room; }
        if (size < 7.5) continue;
        g.font = `600 ${size}px ${SERIF}`;
        g.letterSpacing = `${(size * 0.22).toFixed(1)}px`;
        w = g.measureText(text).width;
        const x = ox + l.x * s, y = oy + l.y * s;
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

// ── the pointer ──

function interaction() {
    const canvas = $('map'), tip = $('tip');
    const point = e => { const r = canvas.getBoundingClientRect(); return [(e.clientX - r.left) * canvas.width / r.width, (e.clientY - r.top) * canvas.height / r.height]; };
    let drag = null;
    canvas.addEventListener('pointerdown', e => { drag = { from: point(e), x: view.x, y: view.y, moved: false }; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener('pointermove', e => {
        const [x, y] = point(e);
        if (drag) {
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
        if (!clicked || !on('peoples')) return;
        const [x, y] = point(e), width = W * view.scale;
        const px = (((x - view.x) % width) + width) % width / view.scale, py = (y - view.y) / view.scale;
        if (py >= 0 && py < H) openSociety(px, py);
    });
    canvas.addEventListener('pointerleave', () => { tip.style.display = 'none'; });
    canvas.addEventListener('wheel', e => {
        $('tip').style.display = 'none';            // what was under the pointer has moved
        e.preventDefault();
        const [x, y] = point(e), before = view.scale;
        view.scale *= Math.exp(-e.deltaY * 0.0015);
        const least = canvas.height / H;
        view.scale = Math.min(least * 14, Math.max(least, view.scale));
        view.x = x - (x - view.x) * view.scale / before;
        view.y = y - (y - view.y) * view.scale / before;
        requestDraw();
    }, { passive: false });
    window.addEventListener('keydown', e => {                  // arrows pan; the east-west wrap is endless
        const step = 80, moves = { ArrowLeft: [step, 0], ArrowRight: [-step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] };
        if (!moves[e.key] || e.target.tagName === 'INPUT') return;
        view.x += moves[e.key][0]; view.y += moves[e.key][1];
        requestDraw();
    });
    new ResizeObserver(() => { canvas.width = canvas.clientWidth; canvas.height = canvas.clientHeight; draw(); }).observe(canvas);
}

let pending = false;
function requestDraw() {
    if (pending) return;
    pending = true;
    requestAnimationFrame(() => { pending = false; draw(); });
}

function hover(x, y, cx, cy) {
    const tip = $('tip'), width = W * view.scale;
    const px = Math.floor((((x - view.x) % width + width) % width) / view.scale), py = Math.floor((y - view.y) / view.scale);
    const badge = marksHere(x, y);
    if (badge) { showTip(badge, cx, cy); return; }
    if (py < 0 || py >= H || water[py * W + px] === 1) { tip.style.display = 'none'; return; }
    const cell = cellOf[py * W + px], v = shown.owner ? shown.owner[cell] : 0;
    const lines = [];
    const fx = (((x - view.x) % width + width) % width) / view.scale, fy = (y - view.y) / view.scale;   // (not rounded: towns by the pointer)
    const lon = fx / W * 360 - 180, lat = 90 - fy / H * 180;
    const near = shown.places.find(p => Math.abs(((p.at[1] - lon + 540) % 360) - 180) * W / 360 * view.scale < 7
        && Math.abs(p.at[0] - lat + 4 * 180 / H / view.scale) * H / 180 * view.scale < 9);   // (the mark stands above its foot)
    if (near) lines.push(`<b>${escape(near.name || 'A settlement')}</b><br><i>${Lore.kindOf(near)}${shown.capitals?.has(near.id) ? ', capital of its realm' : ''}</i>`
        + `<br>${near.size.toLocaleString()} people` + ((near.under ?? 0) > 0.05 ? `, ${Math.round(100 * near.under)} % under the mountain` : ''));
    if (v > 0) {
        const r = shown.byId.get(v - 1);
        if (r) {
            const how = [r.regime_label, r.stance && r.stance !== 'neutral' ? r.stance_label?.toLowerCase() : null].filter(Boolean).join(', ');
            lines.push(`<b>${escape(r.name)}</b> (${escape(r.title)})` + (how ? `<br><i>${escape(how)}</i>` : '')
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
    $('follow').addEventListener('change', () => { if ($('follow').checked) $('timeline').value = $('timeline').max; loadYear(); });
    for (const id of ['tint', 'borders', 'symbols', 'rivers', 'places', 'names', 'grid']) $(id).addEventListener('change', draw);
    for (const id of ['wars', 'troubles']) $(id).addEventListener('change', () => loadMarks(yearShown() ?? status?.frames.at(-1)).then(draw).catch(e => { $('status').textContent = e.message; }));
    for (const id of ['peoples', 'migration']) $(id).addEventListener('change', () => loadPeoples().then(draw).catch(e => { $('status').textContent = e.message; }));
    setInterval(() => { if (status?.playing || status?.starting) refreshStatus().catch(() => {}); }, 2000);
}

async function start() {
    world = await get('/api/world');
    ({ width: W, height: H } = world.raster);
    $('title').textContent = world.name;
    document.title = `${world.name}: realm map`;
    let rs, rlat, rlon, rflow;
    [cellOf, elev, water, rs, rlat, rlon, rflow, cells.koppen, cells.relief, cells.elevation, cells.wetland, cells.rain] = await Promise.all([
        get('/api/raster_cell', Int32Array), get('/api/raster_elevation_m', Int16Array), get('/api/raster_water', Uint8Array),
        get('/api/river_start', Int32Array), get('/api/river_lat', Float32Array), get('/api/river_lon', Float32Array),
        get('/api/river_flow', Float32Array),
        get('/api/layer?key=koppen', Float32Array), get('/api/layer?key=relief_m', Float32Array),
        get('/api/layer?key=elevation_m', Float32Array), get('/api/layer?key=wetland', Float32Array),
        get('/api/layer?key=precip_mm', Float32Array),
    ]);
    cells.koppen = Uint8Array.from(cells.koppen, v => Number.isNaN(v) ? 0 : v);
    $('status').textContent = 'Drawing the land…';
    await new Promise(r => setTimeout(r, 0));
    buildPaper();
    buildRivers({ start: rs, lat: rlat, lon: rlon, flow: rflow });
    placeSymbols();
    controls();
    interaction();
    view.scale = $('map').clientHeight / H;
    draw();
    $('status').textContent = '';
    await refreshStatus();
}

start().catch(error => { $('status').textContent = 'Could not start: ' + error.message; });
