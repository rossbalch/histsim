'use strict';
// Closer detail on the world view, like levels of detail in a game. The map has one pixel for about 20 km; zoomed in,
// the window is drawn afresh at the screen's own resolution: coasts and borders wander as finer noise bends them, and
// the ground gains texture where it is rough. The noise is fixed to the world, so nothing swims while the map moves.
const Detail = (() => {
    const FROM = 1.8;                                     // screen pixels per map pixel at which it begins
    let cache = null, timer = null;

    const hash = (x, y, s) => {
        let h = Math.imul(x, 374761393) ^ Math.imul(y, 668265263) ^ Math.imul(s, 2246822519);
        h = Math.imul(h ^ (h >>> 13), 1274126177);
        return ((h ^ (h >>> 16)) >>> 0) / 4294967296 - 0.5;
    };
    function noise(x, y, s, wrap) {
        const ix = Math.floor(x), iy = Math.floor(y), fx = x - ix, fy = y - iy;
        const x0 = ((ix % wrap) + wrap) % wrap, x1 = (x0 + 1) % wrap, u = fx * fx * (3 - 2 * fx), v = fy * fy * (3 - 2 * fy);
        const a = hash(x0, iy, s), b = hash(x1, iy, s), c = hash(x0, iy + 1, s), d = hash(x1, iy + 1, s);
        return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
    }
    /** Octaves of noise from one map pixel down to the finest the screen can show. */
    function fractal(x, y, s, finest, W) {
        let sum = 0, amp = 1;
        for (let f = 1; f <= finest; f *= 2) { sum += amp * noise(x * f, y * f, s + f, W * f); amp *= 0.55; }
        return sum;
    }

    function render(src, canvas, view) {
        const { pixels, W, H, water, elev, shade } = src, s = view.scale;
        const step = canvas.width * canvas.height > 1400000 ? 2 : 1;
        const w = Math.ceil(canvas.width / step), h = Math.ceil(canvas.height / step);
        const out = new OffscreenCanvas(w, h), g = out.getContext('2d'), image = g.createImageData(w, h), px = image.data;
        const finest = Math.min(64, Math.max(2, s / 1.5));
        const height = new Float32Array(w * h), kinds = new Uint8Array(w * h);
        const glass = src.lens;
        for (let j = 0; j < h; j++) {
            const page = (j * step - view.y) / s, mv = glass ? glass.inv(page) : page, narrow = glass && mv >= 0 ? glass.f(mv) : 1;
            for (let i = 0; i < w; i++) {
                const q = j * w + i;
                let mu = glass ? (i * step - canvas.width / 2) / (s * narrow) : (i * step - view.x) / s;
                if (!(mv >= 0 && mv < H) || (glass ? Math.abs(mu) > W / 2 : mu < 0 || mu >= W)) { kinds[q] = 255; continue; }
                if (glass) mu = ((src.mid + mu) % W + W) % W;
                // where this screen pixel looks: its own place, bent by the noise
                const u = mu + 0.9 * fractal(mu, mv, 11, finest, W) - 0.5, v = mv + 0.9 * fractal(mu, mv, 71, finest, W) - 0.5;
                const x0 = Math.floor(u), y0 = Math.max(0, Math.min(H - 1, Math.floor(v))), y1 = Math.min(H - 1, y0 + 1);
                const fx = u - x0, fy = Math.max(0, Math.min(1, v - y0));
                const at = [y0 * W + (x0 + W) % W, y0 * W + (x0 + 1 + W) % W, y1 * W + (x0 + W) % W, y1 * W + (x0 + 1 + W) % W];
                const weight = [(1 - fx) * (1 - fy), fx * (1 - fy), (1 - fx) * fy, fx * fy];
                let wet = 0, e = 0, rough = 0;
                for (let k = 0; k < 4; k++) { if (water[at[k]]) wet += weight[k]; e += weight[k] * elev[at[k]]; }
                const sea = wet > 0.5;
                for (let k = 0; k < 4; k++) rough = Math.max(rough, Math.abs(elev[at[k]] - e));
                let r = 0, gr = 0, b = 0, total = 0;       // colour from the neighbours on the same side of the shore
                for (let k = 0; k < 4; k++) {
                    if (!!water[at[k]] !== sea) continue;
                    const p = 4 * at[k], t = weight[k] + 1e-6;
                    r += pixels[p] * t; gr += pixels[p + 1] * t; b += pixels[p + 2] * t; total += t;
                }
                px[4 * q] = r / total; px[4 * q + 1] = gr / total; px[4 * q + 2] = b / total; px[4 * q + 3] = 255;
                kinds[q] = sea ? 1 : 0;
                if (!sea) height[q] = (60 + 1.2 * rough) * fractal(mu * 2, mv * 2, 131, finest, W * 2);
            }
        }
        if (shade) {                                      // light from the north-west over the finer ground
            const run = 1400 / Math.max(1, s / step);
            for (let j = 1; j < h - 1; j++) {
                for (let i = 1; i < w - 1; i++) {
                    const q = j * w + i;
                    if (kinds[q] !== 0 || kinds[q + 1] !== 0 || kinds[q - 1] !== 0) continue;
                    const k = Math.min(1.18, Math.max(0.82, 1 + (height[q + 1] - height[q - 1] + height[q + w] - height[q - w]) / run));
                    px[4 * q] *= k; px[4 * q + 1] *= k; px[4 * q + 2] *= k;
                }
            }
        }
        g.putImageData(image, 0, 0);
        return out;
    }

    /** Draw the finer picture over the map if it is ready; if not, make it once the view has stood still. */
    function over(g, canvas, view, src, redraw, make = render) {
        clearTimeout(timer);
        if (view.scale < FROM || !src) return;
        const key = [view.x.toFixed(1), view.y.toFixed(1), view.scale.toFixed(4), canvas.width, canvas.height, src.version, src.lens?.id].join();
        if (cache?.key === key) { g.imageSmoothingEnabled = true; g.drawImage(cache.picture, 0, 0, canvas.width, canvas.height); return; }
        timer = setTimeout(() => { cache = { key, picture: make(src, canvas, view) }; redraw(); }, 140);
    }
    // ── a scale bar in kilometres and miles ──
    // Both maps are equirectangular, so a screen distance east to west is true only at one latitude: the one given.
    function scaleBar(g, x, y, worldPx, lat, radius = 6371, ink = '#fff', halo = 'rgba(0, 0, 0, 0.65)', note = '') {
        const kmPerPx = 2 * Math.PI * radius * Math.max(0.05, Math.cos(lat * Math.PI / 180)) / worldPx;
        const round = most => { const ten = 10 ** Math.floor(Math.log10(most)); return ten * (most >= 5 * ten ? 5 : most >= 2 * ten ? 2 : 1); };
        const bars = [['km', 1, -1], ['mi', 1.609344, 1]].map(([unit, km, side]) => {
            const length = round(150 * kmPerPx / km);
            return { text: `${length.toLocaleString('en')} ${unit}`, px: length * km / kmPerPx, side };
        });
        g.save();
        g.setTransform(1, 0, 0, 1, 0, 0);
        g.font = '600 12px system-ui, sans-serif'; g.textAlign = 'left'; g.lineJoin = 'round'; g.lineCap = 'butt';
        for (const [colour, width] of [[halo, 5], [ink, 1.5]]) {
            g.strokeStyle = colour; g.lineWidth = width; g.beginPath();
            g.moveTo(x, y); g.lineTo(x + Math.max(...bars.map(b => b.px)), y);
            for (const b of bars) { g.moveTo(x, y); g.lineTo(x, y + 7 * b.side); g.moveTo(x + b.px, y); g.lineTo(x + b.px, y + 7 * b.side); }
            g.stroke();
        }
        for (const b of bars) {
            g.textBaseline = b.side < 0 ? 'bottom' : 'top';
            const ty = y + 3 * b.side;
            g.strokeStyle = halo; g.lineWidth = 4; g.strokeText(b.text, x + 5, ty);
            g.fillStyle = ink; g.fillText(b.text, x + 5, ty);
        }
        if (note) {
            const nx = x + Math.max(...bars.map(b => b.px)) + 8;
            g.textBaseline = 'middle'; g.strokeStyle = halo; g.lineWidth = 4; g.strokeText(note, nx, y);
            g.fillStyle = ink; g.fillText(note, nx, y);
        }
        g.restore();
    }

    return { over, fractal, scaleBar, FROM };
})();
