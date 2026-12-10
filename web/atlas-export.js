// Export of the realm map (atlas.js): the whole world or the view on screen, as an SVG for printing at any size or
// as a large PNG, with a choice of what to include and how much detail.
//
// One drawing for both: the map's own drawing code draws into a stand-in for the canvas. For SVG that stand-in
// (SvgContext) writes every line, shape and word as vector; for PNG a scaled canvas draws tile by tile and the
// tiles are written into one PNG as they come, so the picture can be larger than any one canvas.
//
// Detail: the screen shows more as you zoom in (smaller rivers, finer terrain symbols, smaller towns and their
// names). An export is drawn as the map would look at a chosen zoom over the whole world; the print size then only
// scales that drawing. More detail means more on the page, and smaller lettering for a given print size.

'use strict';

const EXPORT_DETAIL = { overview: 1, regional: 2.5, detailed: 5, finest: 9 };   // the screen zoom each matches
const EXPORT_REF = 900;                         // the screen height (px) the detail levels are judged against
const PAPER_MM = { A4: 297, A3: 420, A2: 594, A1: 841, A0: 1189 };              // long side, landscape
const SEA = '#c6d6d8', LAKE = '#c4d8da', LAND = 'rgb(226,220,184)';

// ── filled shapes: the land, each climate and each realm, as closed outlines ──

/** Closed outlines where `field` (W x H, sampled at pixel centres) is above 0.5, between rows j0 and j1. Past the
 *  map's edges the field carries on as at the edge and then stops, so every outline closes; points are then held
 *  to the map, so outlines meet the edges exactly (copies side by side join without seam or overlap); solid fills
 *  are let `pad` past them, so that the copies overlap a hair and no seam shows between them. */
function closedShapes(field, j0 = 0, j1 = H - 1, rounds = 2, pad = 0) {
    const value = (i, j) => (i < -1 || i > W || j < -1 || j > H) ? 0
        : field[Math.min(H - 1, Math.max(0, j)) * W + Math.min(W - 1, Math.max(0, i))];
    const seg = [], level = 0.5, cross = (a, b) => (level - a) / (b - a);
    const ja = Math.max(-2, j0 - 3), jb = Math.min(H + 1, j1 + 3);
    for (let j = ja; j < jb; j++) {
        for (let i = -2; i <= W; i++) {
            const a = value(i, j), b = value(i + 1, j), c = value(i + 1, j + 1), d = value(i, j + 1);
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
            for (let k = 0; k < pairs.length; k += 2) seg.push(pairs[k][0], pairs[k][1], pairs[k + 1][0], pairs[k + 1][1]);
        }
    }
    const path = new RecPath();
    for (let line of join(seg)) {
        if (line.length < 8) continue;
        line = smooth(line, rounds);
        const x = v => Math.min(W + pad, Math.max(-pad, v)), y = v => Math.min(H + pad, Math.max(-pad, v));
        path.moveTo(x(line[0]), y(line[1]));
        for (let k = 2; k < line.length; k += 2) path.lineTo(x(line[k]), y(line[k + 1]));
        path.closePath();
    }
    return path;
}

/** A 3 x 3 box blur over rows j0..j1 only (wrapping east to west), into `out`. */
function blurRows(field, out, j0, j1) {
    for (let j = Math.max(0, j0); j <= Math.min(H - 1, j1); j++) {
        for (let i = 0; i < W; i++) {
            let sum = 0, n = 0;
            for (let dj = -1; dj <= 1; dj++) {
                const jj = j + dj;
                if (jj < 0 || jj >= H) continue;
                const row = jj * W;
                sum += field[row + (i + W - 1) % W] + field[row + i] + field[row + (i + 1) % W]; n += 3;
            }
            out[j * W + i] = sum / n;
        }
    }
}

const shapes = { land: null, lakes: null, climate: null, realms: null, realmsKey: '' };

const pause = () => new Promise(r => setTimeout(r, 0));

async function prepareLand(say) {
    if (!shapes.land) { say('Tracing the coasts…'); await pause(); shapes.land = closedShapes(landSoft, 0, H - 1, 2, 0.6); shapes.lakes = closedShapes(lakeSoft, 0, H - 1, 1, 0.6); }
}

async function prepareClimate(say) {
    if (shapes.climate) return;
    // one shape per atlas colour: the climates that share a colour share a shape
    const byColour = new Map();
    for (let k = 1; k < KOPPEN.length; k++) {
        const key = landColour(KOPPEN[k]).join(',');
        if (!byColour.has(key)) byColour.set(key, []);
        byColour.get(key).push(k);
    }
    const mask = new Float32Array(W * H), soft = new Float32Array(W * H);
    shapes.climate = [];
    let n = 0;
    for (const [key, codes] of byColour) {
        say(`Tracing the climates… ${++n} of ${byColour.size}`); await pause();
        const wanted = new Uint8Array(KOPPEN.length);
        for (const k of codes) wanted[k] = 1;
        let lo = H, hi = -1;
        mask.fill(0);
        for (let p = 0; p < W * H; p++) {
            if (water[p] === 1 || !wanted[cells.koppen[climateOf[p]]]) continue;
            mask[p] = 1;
            const j = (p / W) | 0;
            if (j < lo) lo = j;
            if (j > hi) hi = j;
        }
        if (hi < 0) continue;
        soft.fill(0);
        blurRows(mask, soft, lo - 1, hi + 1);
        shapes.climate.push({ colour: `rgb(${key})`, path: closedShapes(soft, lo, hi, 2, 0.6) });
    }
}

async function prepareRealms(say) {
    if (!realmLabel || shapes.realmsKey === shown.key) return;
    const rows = new Map();                         // realm label -> [first row, last row]
    for (let p = 0; p < W * H; p++) {
        const v = realmLabel[p];
        if (!v) continue;
        const j = (p / W) | 0, r = rows.get(v);
        if (!r) rows.set(v, [j, j]); else r[1] = j;
    }
    const mask = new Float32Array(W * H), soft = new Float32Array(W * H);
    shapes.realms = [];
    let n = 0;
    for (const [v, [lo, hi]] of rows) {
        if (++n % 4 === 1) { say(`Tracing the realms… ${n} of ${rows.size}`); await pause(); }
        for (let j = Math.max(0, lo - 2); j <= Math.min(H - 1, hi + 2); j++) {
            for (let i = 0; i < W; i++) { const p = j * W + i; mask[p] = realmLabel[p] === v ? 1 : 0; soft[p] = 0; }
        }
        blurRows(mask, soft, lo - 1, hi + 1);
        shapes.realms.push({ colour: realmColour(v - 1), path: closedShapes(soft, lo, hi, 3) });
        for (let j = Math.max(0, lo - 2); j <= Math.min(H - 1, hi + 2); j++) mask.fill(0, j * W, (j + 1) * W);
    }
    shapes.realmsKey = shown.key;
}

/** The land and sea as filled shapes (the transform: raster pixels). kind: 'climate' or 'plain'. */
function exportBase(g, kind) {
    g.fillStyle = SEA; g.fillRect(-0.6, -0.6, W + 1.2, H + 1.2);
    g.fillStyle = LAND; g.fill(shapes.land, 'evenodd');
    if (kind === 'climate') for (const c of shapes.climate) { g.fillStyle = c.colour; g.fill(c.path, 'evenodd'); }
    g.fillStyle = LAKE; g.fill(shapes.lakes, 'evenodd');
}

/** Each realm's soft colour over its land. */
function exportShading(g) {
    for (const r of shapes.realms ?? []) {
        g.fillStyle = `rgba(${r.colour.join(',')},${exporting.shade})`;
        g.fill(r.path, 'evenodd');
    }
}

// ── SVG: a stand-in for the canvas that writes what is drawn ──

const num = v => String(Math.round(v * 10) / 10);
const xml = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&apos;' })[c]);

class SvgContext {
    constructor(width, height) {
        this.width = width; this.height = height;
        this.buckets = new Map(); this.current = this.bucket('Map');
        this.s = { m: [1, 0, 0, 1, 0, 0], fillStyle: '#000', strokeStyle: '#000', lineWidth: 1, lineCap: 'butt', lineJoin: 'miter',
                   dash: [], globalAlpha: 1, font: '10px sans-serif', textAlign: 'start', textBaseline: 'alphabetic', letterSpacing: '0px',
                   shadowBlur: 0, shadowColor: 'transparent', imageSmoothingEnabled: true, lineDashOffset: 0 };
        this.stack = []; this.subs = []; this.sub = null; this.pending = null; this.images = new Map();
        this.ruler = document.createElement('canvas').getContext('2d');
        this.colours = new Map();
    }
    bucket(name) { if (!this.buckets.has(name)) this.buckets.set(name, []); return this.buckets.get(name); }
    layer(name) { this.flush(); this.current = this.bucket(name); }

    // the drawing state
    save() { this.stack.push({ ...this.s, m: [...this.s.m], dash: [...this.s.dash] }); }
    restore() { if (this.stack.length) this.s = this.stack.pop(); }
    setTransform(a, b, c, d, e, f) { this.s.m = [a, b, c, d, e, f]; }
    transform(a, b, c, d, e, f) {
        const [A, B, C, D, E, F] = this.s.m;
        this.s.m = [A * a + C * b, B * a + D * b, A * c + C * d, B * c + D * d, A * e + C * f + E, B * e + D * f + F];
    }
    translate(x, y) { this.transform(1, 0, 0, 1, x, y); }
    scale(x, y) { this.transform(x, 0, 0, y, 0, 0); }
    rotate(a) { const c = Math.cos(a), s = Math.sin(a); this.transform(c, s, -s, c, 0, 0); }
    setLineDash(d) { this.s.dash = [...d]; }
    getLineDash() { return [...this.s.dash]; }
    measureText(text) { this.ruler.font = this.s.font; this.ruler.letterSpacing = this.s.letterSpacing; return this.ruler.measureText(text); }
    get scaleNow() { const [a, b, c, d] = this.s.m; return Math.sqrt(Math.abs(a * d - b * c)); }
    at(x, y) { const [a, b, c, d, e, f] = this.s.m; return [a * x + c * y + e, b * x + d * y + f]; }

    // paths, in screen units as drawn
    beginPath() { this.subs = []; this.sub = null; }
    newSub(x, y) {
        this.sub = { d: `M${num(x)} ${num(y)}`, x0: x, y0: y, x1: x, y1: y, sx: x, sy: y, cx: x, cy: y };
        this.subs.push(this.sub);
    }
    grow(x, y) { const u = this.sub; if (x < u.x0) u.x0 = x; if (x > u.x1) u.x1 = x; if (y < u.y0) u.y0 = y; if (y > u.y1) u.y1 = y; }
    moveTo(x, y) { const [X, Y] = this.at(x, y); this.newSub(X, Y); }
    lineTo(x, y) {
        const [X, Y] = this.at(x, y);
        if (!this.sub) return this.newSub(X, Y);
        this.sub.d += `L${num(X)} ${num(Y)}`; this.grow(X, Y); this.sub.cx = X; this.sub.cy = Y;
    }
    quadraticCurveTo(cx, cy, x, y) {
        if (!this.sub) this.moveTo(cx, cy);
        const [A, B] = this.at(cx, cy), [X, Y] = this.at(x, y);
        this.sub.d += `Q${num(A)} ${num(B)} ${num(X)} ${num(Y)}`; this.grow(A, B); this.grow(X, Y); this.sub.cx = X; this.sub.cy = Y;
    }
    bezierCurveTo(c1x, c1y, c2x, c2y, x, y) {
        if (!this.sub) this.moveTo(c1x, c1y);
        const [A, B] = this.at(c1x, c1y), [C, D] = this.at(c2x, c2y), [X, Y] = this.at(x, y);
        this.sub.d += `C${num(A)} ${num(B)} ${num(C)} ${num(D)} ${num(X)} ${num(Y)}`;
        this.grow(A, B); this.grow(C, D); this.grow(X, Y); this.sub.cx = X; this.sub.cy = Y;
    }
    closePath() { if (this.sub) { this.sub.d += 'Z'; this.sub.cx = this.sub.sx; this.sub.cy = this.sub.sy; } }
    rect(x, y, w, h) { this.moveTo(x, y); this.lineTo(x + w, y); this.lineTo(x + w, y + h); this.lineTo(x, y + h); this.closePath(); this.moveTo(x, y); }
    arc(x, y, r, a0, a1, ccw = false) {
        const TAU = 2 * Math.PI;
        let sweep = ccw ? a0 - a1 : a1 - a0;
        const full = sweep >= TAU - 1e-9;
        if (!full) sweep = ((sweep % TAU) + TAU) % TAU;
        const point = a => this.at(x + r * Math.cos(a), y + r * Math.sin(a));
        const [X0, Y0] = point(a0);
        if (this.sub) { this.sub.d += `L${num(X0)} ${num(Y0)}`; this.sub.cx = X0; this.sub.cy = Y0; } else this.newSub(X0, Y0);
        const R = num(r * this.scaleNow), [a, b, c, d] = this.s.m;
        let flag = ccw ? 0 : 1;
        if (a * d - b * c < 0) flag = 1 - flag;
        const [CX, CY] = this.at(x, y), RR = r * this.scaleNow;
        this.grow(CX - RR, CY - RR); this.grow(CX + RR, CY + RR);
        if (full) {
            const [XM, YM] = point(a0 + (ccw ? -Math.PI : Math.PI));
            this.sub.d += `A${R} ${R} 0 0 ${flag} ${num(XM)} ${num(YM)}A${R} ${R} 0 0 ${flag} ${num(X0)} ${num(Y0)}`;
            this.sub.cx = X0; this.sub.cy = Y0;
        } else if (sweep > 1e-9) {
            const [X1, Y1] = point(a0 + (ccw ? -sweep : sweep));
            this.sub.d += `A${R} ${R} 0 ${sweep > Math.PI ? 1 : 0} ${flag} ${num(X1)} ${num(Y1)}`;
            this.sub.cx = X1; this.sub.cy = Y1;
        }
    }

    /** The subpaths of a recorded path (RecPath), placed by the transform now. */
    recorded(path) {
        const saved = [this.subs, this.sub];
        this.subs = []; this.sub = null;
        // (outlines traced from the raster are dense: points closer than a third of a unit to the last one kept are
        // left out, but never a subpath's last point)
        const d = path.d, near = 0.35 * 0.35, [a, b, c, dd, e, f] = this.s.m;
        let lx = 0, ly = 0;
        for (let k = 0; k < d.length; k += 3) {
            if (d[k] === 0) { this.moveTo(d[k + 1], d[k + 2]); lx = a * d[k + 1] + c * d[k + 2] + e; ly = b * d[k + 1] + dd * d[k + 2] + f; }
            else if (d[k] === 1) {
                const x = a * d[k + 1] + c * d[k + 2] + e, y = b * d[k + 1] + dd * d[k + 2] + f;
                if ((x - lx) ** 2 + (y - ly) ** 2 < near && k + 3 < d.length && d[k + 3] === 1) continue;
                this.lineTo(d[k + 1], d[k + 2]); lx = x; ly = y;
            } else this.closePath();
        }
        const subs = this.subs;
        [this.subs, this.sub] = saved;
        return subs;
    }

    /** The path data of the parts that reach into the picture (the rest is left out). */
    data(subs, pad) {
        let out = '';
        for (const u of subs) if (u.x1 >= -pad && u.x0 <= this.width + pad && u.y1 >= -pad && u.y0 <= this.height + pad) out += u.d;
        return out;
    }

    colour(c) {
        let v = this.colours.get(c);
        if (!v) {
            this.ruler.fillStyle = '#000000'; this.ruler.fillStyle = c;
            const s = this.ruler.fillStyle;
            if (s.startsWith('#')) v = [s, 1];
            else { const p = s.match(/[\d.]+/g).map(Number); v = ['#' + p.slice(0, 3).map(n => n.toString(16).padStart(2, '0')).join(''), p[3] ?? 1]; }
            this.colours.set(c, v);
        }
        return v;
    }
    paint(kind, style) {
        const [hex, a] = this.colour(style), alpha = a * this.s.globalAlpha;
        return { attrs: `${kind}="${hex}"` + (alpha < 1 ? ` ${kind}-opacity="${Math.round(alpha * 1000) / 1000}"` : ''), alpha };
    }
    strokeAttrs() {
        const p = this.paint('stroke', this.s.strokeStyle), k = this.scaleNow;
        let attrs = `${p.attrs} stroke-width="${num(this.s.lineWidth * k)}"`;
        if (this.s.lineCap !== 'butt') attrs += ` stroke-linecap="${this.s.lineCap}"`;
        if (this.s.lineJoin !== 'miter') attrs += ` stroke-linejoin="${this.s.lineJoin}"`;
        if (this.s.dash.length) attrs += ` stroke-dasharray="${this.s.dash.map(v => num(v * k)).join(' ')}"`;
        return { attrs, alpha: p.alpha };
    }

    fill(a, b) {
        const path = a instanceof Path2D ? a : null, rule = (path ? b : a) === 'evenodd' ? 'evenodd' : 'nonzero';
        const d = this.data(path ? this.recorded(path) : this.subs, 0);
        if (!d) return;
        const p = this.paint('fill', this.s.fillStyle);
        this.flush();
        this.pending = { d, attrs: p.attrs + (rule === 'evenodd' ? ' fill-rule="evenodd"' : ''), kind: 'fill',
                         merge: p.alpha >= 1 && rule === 'nonzero' };
    }
    stroke(path) {
        const p = this.strokeAttrs();
        const d = this.data(path instanceof Path2D ? this.recorded(path) : this.subs, this.s.lineWidth * this.scaleNow);
        if (!d) return;
        if (this.pending?.kind === 'fill' && this.pending.d === d) {       // the outline of what was just filled
            this.pending.attrs += ' ' + p.attrs; this.pending.kind = 'both'; this.pending.merge = false;
            return;
        }
        this.flush();
        this.pending = { d, attrs: 'fill="none" ' + p.attrs, kind: 'stroke', merge: p.alpha >= 1 };
    }
    fillRect(x, y, w, h) { const saved = [this.subs, this.sub]; this.beginPath(); this.rect(x, y, w, h); this.fill(); [this.subs, this.sub] = saved; }
    strokeRect(x, y, w, h) { const saved = [this.subs, this.sub]; this.beginPath(); this.rect(x, y, w, h); this.stroke(); [this.subs, this.sub] = saved; }
    clearRect() {}

    /** A word: font, place and alignment as the canvas would set it. */
    text(text, x, y, how) {
        const f = this.s.font.match(/^\s*(italic\s+)?(?:(\d{3}|bold|normal)\s+)?([\d.]+)px\s+(.+)$/) || [null, null, null, '10', 'sans-serif'];
        const size = +f[3];
        const shift = { middle: 0.35, top: 0.8, hanging: 0.75, bottom: -0.22, ideographic: -0.22 }[this.s.textBaseline] ?? 0;
        const [a, b, c, d] = this.s.m, k = this.scaleNow;
        const plain = Math.abs(b) < 1e-9 && Math.abs(c) < 1e-9 && a > 0 && Math.abs(a - d) < 1e-9;
        let place;
        if (plain) { const [X, Y] = this.at(x, y + shift * size); place = `x="${num(X)}" y="${num(Y)}"`; }
        else place = `transform="matrix(${this.s.m.map(v => Math.round(v * 1e4) / 1e4).join(' ')})" x="${num(x)}" y="${num(y + shift * size)}"`;
        const anchor = { center: 'middle', right: 'end', end: 'end' }[this.s.textAlign];
        const spacing = parseFloat(this.s.letterSpacing) || 0;
        let attrs = `${place} font-family="${xml(f[4])}" font-size="${num(plain ? size * k : size)}"`;
        if (f[1]) attrs += ' font-style="italic"';
        if (f[2] && f[2] !== 'normal' && f[2] !== '400') attrs += ` font-weight="${f[2]}"`;
        if (anchor) attrs += ` text-anchor="${anchor}"`;
        if (spacing) attrs += ` letter-spacing="${num(plain ? spacing * k : spacing)}"`;
        return attrs;
    }
    strokeText(text, x, y) {
        const p = this.strokeAttrs();
        this.flush();
        this.pending = { text: String(text), at: this.text(text, x, y), attrs: 'fill="none" ' + p.attrs, kind: 'stroke-text' };
    }
    fillText(text, x, y) {
        const at = this.text(text, x, y), p = this.paint('fill', this.s.fillStyle);
        if (this.pending?.kind === 'stroke-text' && this.pending.text === String(text) && this.pending.at === at) {   // a word with its halo
            this.pending.attrs = this.pending.attrs.replace('fill="none" ', '') + ' ' + p.attrs + ' paint-order="stroke"';
            this.pending.kind = 'text';
            return;
        }
        this.flush();
        this.pending = { text: String(text), at, attrs: p.attrs, kind: 'text' };
    }
    drawImage(image, x, y, w, h) {
        const href = exporting?.images?.get(image);
        if (!href) return;
        w ??= image.width; h ??= image.height;
        this.flush();
        const alpha = this.s.globalAlpha < 1 ? ` opacity="${this.s.globalAlpha}"` : '';
        this.current.push(`<image transform="matrix(${this.s.m.map(v => Math.round(v * 1e6) / 1e6).join(' ')})" x="${x}" y="${y}" width="${w}" height="${h}" preserveAspectRatio="none"${alpha} xlink:href="${href}"/>`);
    }

    flush() {
        const p = this.pending;
        if (!p) return;
        this.pending = null;
        if (p.text !== undefined) { this.current.push(`<text ${p.at} ${p.attrs}>${xml(p.text)}</text>`); return; }
        const last = this.current[this.current.length - 1];
        if (p.merge && last && typeof last === 'object' && last.merge && last.attrs === p.attrs) { last.d += p.d; return; }
        this.current.push(p);
    }

    /** The finished file, as parts for a Blob. */
    parts(widthMm, heightMm, title) {
        this.flush();
        const out = [`<?xml version="1.0" encoding="UTF-8"?>\n`,
            `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" ` +
            `xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="${widthMm}mm" height="${heightMm}mm" ` +
            `viewBox="0 0 ${num(this.width)} ${num(this.height)}">\n<title>${xml(title)}</title>\n` +
            `<defs><clipPath id="frame"><rect width="${num(this.width)}" height="${num(this.height)}"/></clipPath></defs>\n`];
        let n = 0;
        for (const [name, list] of this.buckets) {
            if (!list.length) continue;
            const id = 'layer-' + (++n) + '-' + name.toLowerCase().replace(/[^a-z]+/g, '-');
            out.push(`<g id="${id}" inkscape:groupmode="layer" inkscape:label="${xml(name)}" clip-path="url(#frame)">\n`);
            for (const e of list) out.push(typeof e === 'string' ? e + '\n' : `<path d="${e.d}" ${e.attrs}/>\n`);
            out.push('</g>\n');
        }
        out.push('</svg>\n');
        return out;
    }
}

// the drawing state's settings, as on a canvas (g.fillStyle = …)
for (const key of ['fillStyle', 'strokeStyle', 'lineWidth', 'lineCap', 'lineJoin', 'globalAlpha', 'font', 'textAlign', 'textBaseline',
                   'letterSpacing', 'shadowBlur', 'shadowColor', 'imageSmoothingEnabled', 'lineDashOffset']) {
    Object.defineProperty(SvgContext.prototype, key, { get() { return this.s[key]; }, set(v) { this.s[key] = v; } });
}

// ── PNG: tiles drawn on a scaled canvas, written into one file as they come ──

const CRC = (() => {
    const t = new Uint32Array(256);
    for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; }
    return t;
})();

function chunk(type, data) {
    const out = new Uint8Array(12 + data.length), view = new DataView(out.buffer);
    view.setUint32(0, data.length);
    for (let k = 0; k < 4; k++) out[4 + k] = type.charCodeAt(k);
    out.set(data, 8);
    let c = 0xffffffff;
    for (let k = 4; k < 8 + data.length; k++) c = CRC[(c ^ out[k]) & 255] ^ (c >>> 8);
    view.setUint32(8 + data.length, (c ^ 0xffffffff) >>> 0);
    return out;
}

/** A canvas context whose transforms are all scaled by k (the drawing code sets whole transforms itself). */
function scaledContext(ctx, k) {
    return new Proxy(ctx, {
        get(t, p) {
            if (p === 'setTransform') return (a, b, c, d, e, f) => t.setTransform(a * k, b * k, c * k, d * k, e * k, f * k);
            const v = Reflect.get(t, p, t);
            return typeof v === 'function' ? v.bind(t) : v;
        },
        set(t, p, v) { return Reflect.set(t, p, v, t); },
    });
}

async function writePng(width, height, dpi, paintTile, say) {
    const parts = [new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10])];
    const head = new Uint8Array(13), hv = new DataView(head.buffer);
    hv.setUint32(0, width); hv.setUint32(4, height); head.set([8, 2, 0, 0, 0], 8);   // 8-bit RGB
    parts.push(chunk('IHDR', head));
    const phys = new Uint8Array(9), pv = new DataView(phys.buffer), ppm = Math.round(dpi / 0.0254);
    pv.setUint32(0, ppm); pv.setUint32(4, ppm); phys[8] = 1;
    parts.push(chunk('pHYs', phys));
    const zip = new CompressionStream('deflate'), writer = zip.writable.getWriter(), reader = zip.readable.getReader();
    const reading = (async () => { for (;;) { const { done, value } = await reader.read(); if (done) break; parts.push(chunk('IDAT', value)); } })();
    const BAND = 512, TILE = 8192;
    for (let y = 0; y < height; y += BAND) {
        const bh = Math.min(BAND, height - y), rgba = new Uint8ClampedArray(width * bh * 4);
        for (let x = 0; x < width; x += TILE) {
            const tw = Math.min(TILE, width - x), canvas = new OffscreenCanvas(tw, bh), ctx = canvas.getContext('2d');
            ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, tw, bh);
            paintTile(ctx, x, y, tw, bh);
            const img = ctx.getImageData(0, 0, tw, bh).data;
            for (let r = 0; r < bh; r++) rgba.set(img.subarray(r * tw * 4, (r + 1) * tw * 4), (r * width + x) * 4);
        }
        const rows = new Uint8Array(bh * (1 + 3 * width));
        for (let r = 0, o = 0; r < bh; r++) {
            rows[o++] = 0;                                 // no filter
            for (let i = 0, q = r * width * 4; i < width; i++, q += 4) { rows[o++] = rgba[q]; rows[o++] = rgba[q + 1]; rows[o++] = rgba[q + 2]; }
        }
        await writer.write(rows);
        say(`Drawing the picture… ${Math.min(100, Math.round(100 * (y + bh) / height))} %`);
        await pause();
    }
    await writer.close();
    await reading;
    parts.push(chunk('IEND', new Uint8Array(0)));
    return new Blob(parts, { type: 'image/png' });
}

// ── the export itself ──

/** Where and how large the drawing is, from the choices made. */
function exportPlan(o) {
    const canvas = $('map'), glass = Projection.lens($('projection').value, W, H);
    if (o.area === 'screen') {
        const s = view.scale, width = W * s, copies = [];
        if (glass) copies.push(canvas.width / 2 - centreColumn(canvas) * s);
        else for (let ox = view.x; ox < canvas.width; ox += width) copies.push(ox);
        return { s, Wv: canvas.width, Hv: canvas.height, oy: view.y, copies, refHeight: canvas.height, lens: glass, mid: centreColumn(canvas) };
    }
    const s = EXPORT_DETAIL[o.detail] * EXPORT_REF / H, Wv = W * s;
    if (glass) {                                       // one globe, with the chosen meridian in the middle
        const middle = ((o.centre + 180) / 360 * W + W) % W, row = lat => (90 - lat) / 180 * H;
        const from = glass.y(Math.max(glass.first, row(o.lat))), to = glass.y(Math.min(glass.last, row(-o.lat)));
        return { s, Wv, Hv: (to - from) * s, oy: -from * s, copies: [Wv / 2 - middle * s], refHeight: EXPORT_REF, lens: glass, mid: middle };
    }
    const top = (90 - o.lat) / 180 * H * s, Hv = 2 * o.lat / 180 * H * s;
    let ox = Wv / 2 - (o.centre + 180) / 360 * Wv;
    ox = ((ox % Wv) + Wv) % Wv; if (ox > 0) ox -= Wv;
    return { s, Wv, Hv, oy: -top, copies: [ox, ox + Wv], refHeight: EXPORT_REF };
}

function exportOptions() {
    const f = $('exportForm'), v = name => f.elements[name].value;
    const layers = {};
    for (const box of f.querySelectorAll('input[data-layer]')) layers[box.dataset.layer] = box.checked;
    const paperMm = v('paper') === 'custom' ? 10 * (+v('customCm') || 100) : PAPER_MM[v('paper')];
    return { format: v('format'), area: v('area'), detail: v('detail'), centre: +v('centre') || 0, lat: +v('lat'), base: v('base'),
             shade: +v('shade'), widthMm: paperMm, dpi: +v('dpi'), layers };
}

function titleBox(g, x, y) {
    const year = shown.at, name = world.name;
    g.save();
    g.font = `600 22px ${SERIF}`; g.letterSpacing = '2px';
    const w1 = g.measureText(name.toUpperCase()).width;
    g.font = `italic 14px ${SERIF}`; g.letterSpacing = '0px';
    const sub = year == null ? 'The world before its history' : `The realms in the year ${year.toLocaleString()}`, w2 = g.measureText(sub).width;
    const w = Math.max(w1, w2) + 32;
    g.fillStyle = 'rgba(244,236,214,0.92)'; g.strokeStyle = INK; g.lineWidth = 1.2;
    g.beginPath(); g.rect(x, y, w, 64); g.fill(); g.stroke();
    g.beginPath(); g.rect(x + 4, y + 4, w - 8, 56); g.lineWidth = 0.6; g.stroke();
    g.fillStyle = INK; g.textAlign = 'center'; g.textBaseline = 'alphabetic';
    g.font = `600 22px ${SERIF}`; g.letterSpacing = '2px'; g.fillText(name.toUpperCase(), x + w / 2, y + 30);
    g.font = `italic 14px ${SERIF}`; g.letterSpacing = '0px'; g.fillText(sub, x + w / 2, y + 50);
    g.restore();
}

/** Draws the planned picture, or the part of it at (vx, vy) of size frame, into g (in the plan's units). */
function paintExport(g, plan, frame, vx, vy) {
    exporting.vx = vx; exporting.vy = vy;
    g.setTransform(1, 0, 0, 1, 0, 0);
    lens = plan.lens; if (lens) mid = plan.mid;
    if (lens) {                                        // a projected map: the globe's picture on plain paper
        g.fillStyle = '#efe4c8'; g.fillRect(0, 0, frame.width, frame.height);
        g.layer?.('Land and sea');
        g.drawImage(exporting.globe, -vx, -vy, plan.Wv, plan.Hv);
        fine = true;
    } else if (plan.copies.length > 2 || plan.oy > 0 || plan.oy + H * plan.s < plan.Hv) {   // the screen's dark surround
        g.fillStyle = '#2b2620'; g.fillRect(0, 0, frame.width, frame.height);
    }
    marks.drawn = [];
    for (const ox of plan.copies) drawCopy(g, frame, ox - vx, plan.oy - vy, plan.s);
    fine = false;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.layer?.('Compass and title');
    if (exporting.layers.compass) compass(g, 70 - vx, plan.Hv - 80 - vy);
    if (exporting.layers.scale) {                      // true east to west at one latitude: the picture's middle, named
        const page = (plan.Hv / 2 - plan.oy) / plan.s, row = lens ? lens.inv(page) : page;
        const middle = Number.isNaN(row) ? H / 2 : Math.max(0, Math.min(H, row));
        const lat = 90 - middle / H * 180, where = Math.round(Math.abs(lat));
        const note = where ? `at ${where}° ${lat > 0 ? 'N' : 'S'}` : 'at the equator';
        Detail.scaleBar(g, 130 - vx, plan.Hv - 22 - vy, W * plan.s * (lens ? lens.f(middle) : 1), lat, world.radius_km, INK, 'rgba(244, 236, 214, 0.9)', note);
    }
    if (exporting.layers.title) titleBox(g, 16 - vx, 16 - vy);
}

async function runExport() {
    const say = text => { $('exportStatus').textContent = text; };
    const o = exportOptions(), plan = exportPlan(o);
    const button = $('exportGo');
    button.disabled = true;
    exporting = { layers: o.layers, refHeight: plan.refHeight, base: o.base, shade: o.shade, images: new Map(), Wv: plan.Wv, Hv: plan.Hv,
                  vx: 0, vy: 0 };
    exporting.whole = (ox, oy, s) => [(-exporting.vx - ox) / s - 2, (exporting.Wv - exporting.vx - ox) / s + 2,
                                      (-exporting.vy - oy) / s - 2, (exporting.Hv - exporting.vy - oy) / s + 2];
    try {
        const year = yearShown() ?? status?.frames?.at(-1);
        if (o.layers.peoples || o.layers.migration) { say('Gathering the peoples…'); await loadPeoples(); }
        if (o.layers.wars || o.layers.troubles) { say('Gathering the wars and troubles…'); await loadMarks(year); }
        if (plan.lens) exporting.base = 'image';           // (a projected map's land and sea is always a picture)
        if (exporting.base === 'climate' || exporting.base === 'plain') await prepareLand(say);
        if (exporting.base === 'climate') await prepareClimate(say);
        if (o.layers.tint && !plan.lens) await prepareRealms(say);
        const heightMm = o.widthMm * plan.Hv / plan.Wv;
        const stem = `${world.name}-realms${shown.at == null ? '' : '-y' + shown.at}-${o.area === 'screen' ? 'view' : o.detail}`
            .replace(/[^\p{L}\p{N}._-]+/gu, '_');
        let blob, name;
        if (plan.lens) {
            say('Drawing the globe…'); await pause();
            const across = Math.round(Math.min(5000, o.format === 'png' ? o.widthMm / 25.4 * o.dpi : 4000)), k = across / plan.Wv;
            const source = { ...closeSource(), lens: plan.lens, mid: plan.mid, step: 1 };
            exporting.globe = renderClose(source, { width: across, height: Math.round(plan.Hv * k) }, { scale: plan.s * k, x: plan.copies[0] * k, y: plan.oy * k });
        }
        if (o.format === 'svg') {
            if (plan.lens || o.base === 'image') {
                const url = await new Promise(async resolve => {
                    const reader = new FileReader(); reader.onload = () => resolve(reader.result);
                    reader.readAsDataURL(await (plan.lens ? exporting.globe : paper).convertToBlob({ type: 'image/png' }));
                });
                exporting.images.set(plan.lens ? exporting.globe : paper, url);
            }
            say('Writing the drawing…'); await pause();
            const g = new SvgContext(plan.Wv, plan.Hv);
            paintExport(g, plan, { width: plan.Wv, height: plan.Hv }, 0, 0);
            const title = `${world.name}: realm map${shown.at == null ? '' : ', year ' + shown.at}`;
            blob = new Blob(g.parts(Math.round(o.widthMm * 10) / 10, Math.round(heightMm * 10) / 10, title), { type: 'image/svg+xml' });
            name = stem + '.svg';
        } else {
            const width = Math.round(o.widthMm / 25.4 * o.dpi), height = Math.round(width * plan.Hv / plan.Wv), k = width / plan.Wv;
            blob = await writePng(width, height, o.dpi, (ctx, x, y, tw, th) => {
                paintExport(scaledContext(ctx, k), plan, { width: tw / k, height: th / k }, x / k, y / k);
            }, say);
            name = stem + '.png';
        }
        const link = document.createElement('a');
        link.href = URL.createObjectURL(blob); link.download = name;
        document.body.append(link); link.click(); link.remove();
        setTimeout(() => URL.revokeObjectURL(link.href), 60000);
        say(`Saved ${name} (${(blob.size / 1e6).toFixed(1)} MB) with your browser's downloads.`);
    } catch (error) {
        say('Could not export: ' + error.message);
        console.error(error);
    } finally {
        exporting = null;
        button.disabled = false;
        draw();
    }
}

/** What the choices will give: size, lettering, and how much is on it. */
function describeExport() {
    const o = exportOptions(), plan = exportPlan(o), f = $('exportForm');
    const screen = o.area === 'screen';
    for (const name of ['detail', 'centre', 'lat']) f.elements[name].disabled = screen;
    f.elements.customCm.disabled = f.elements.paper.value !== 'custom';
    f.elements.dpi.disabled = o.format !== 'png';
    f.elements.shade.disabled = !o.layers.tint;
    const heightMm = o.widthMm * plan.Hv / plan.Wv, mmPerUnit = o.widthMm / plan.Wv;
    const pt = 12 * mmPerUnit * 72 / 25.4;               // the towns' names are 12 units high
    let symbolCount = 0;
    if (o.layers.symbols && symbols) {
        let finest = 0;
        while (finest + 1 < SPACING.length && SPACING[finest + 1] * plan.s >= 11) finest++;
        const yTop = -plan.oy / plan.s, yBottom = (plan.Hv - plan.oy) / plan.s;
        for (let k = 0; k < symbols.x.length; k++) if (symbols.level[k] <= finest && symbols.y[k] >= yTop && symbols.y[k] <= yBottom) symbolCount++;
        if (screen) symbolCount = Math.min(symbolCount, 9000);
    }
    const lines = [`Printed ${(o.widthMm / 10).toFixed(1)} × ${(heightMm / 10).toFixed(1)} cm. Town names about ${pt.toFixed(1)} pt` +
        (pt < 5 ? ': too small to read; choose less detail or a larger print.' : pt > 24 ? ': large; more detail would suit this size.' : '.')];
    if (o.format === 'png') {
        const width = Math.round(o.widthMm / 25.4 * o.dpi), height = Math.round(width * plan.Hv / plan.Wv);
        lines.push(`${width.toLocaleString()} × ${height.toLocaleString()} pixels` + (width * height > 6e8 ? ': very large, slow to make and to open.' : '.'));
    } else {
        // (fitted to exports of a 2048 x 1024 world: outlines grow with detail, as fewer of their points can be left out)
        const z = plan.s * H / EXPORT_REF, world = W * H / 2097152;
        const base = { image: W * H * 3.4 / 1e6, climate: (2.6 + 1.5 * z) * world, plain: (0.8 + 0.5 * z) * world, none: 0 }[o.base];
        const mb = symbolCount * 275e-6 + (2 + 0.4 * z) * world + (o.layers.rivers ? 0.3 * z * world : 0) + base + 0.5;
        lines.push(`About ${symbolCount.toLocaleString()} terrain symbols; the file roughly ${mb < 10 ? mb.toFixed(1) : Math.round(mb)} MB.`);
    }
    $('exportInfo').textContent = lines.join(' ');
}

function exportPanel() {
    const dialog = $('exportDialog'), f = $('exportForm');
    $('exportOpen').addEventListener('click', () => {
        // start from what the map shows now
        for (const box of f.querySelectorAll('input[data-layer]')) {
            const id = box.dataset.layer;
            if ($(id) && $(id).type === 'checkbox') box.checked = $(id).checked;
        }
        const canvas = $('map'), width = W * view.scale;
        let centre = ((canvas.width / 2 - view.x) / width) * 360 - 180;
        centre = ((centre + 180) % 360 + 360) % 360 - 180;
        f.elements.centre.value = Math.round(centre);
        $('exportStatus').textContent = '';
        describeExport();
        dialog.showModal();
    });
    f.addEventListener('input', describeExport);
    f.addEventListener('submit', e => { e.preventDefault(); runExport(); });
    $('exportClose').addEventListener('click', () => dialog.close());
}

exportPanel();
