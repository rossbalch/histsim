// SPDX-License-Identifier: GPL-3.0-only
// Part of the histsim world exporter, which links World Orogen (GPL-3.0); see ../export-world.mjs.
//
// The climate controls (docs/reference/land-side.md, "Climate controls"): two dials, each -1 to +1, turned into Orogen's own
// climate settings.
//   temperature: -1 almost all ice and polar desert, 0 today's worlds, +1 a hot planet with little or no ice
//                → greenhouseWm2 (climate/temperature.js: the planet's heat to space lowered by that many W/m²);
//   rainfall:    -1 nearly all desert on land, 0 today's worlds, +1 very wet
//                → precipScale (climate/rain.js: the water cycle's evaporation scaled).
// The two are separate: warm and dry make the desert world, warm alone can stay green.
// `random` draws a value from a symmetric Beta(shape, shape) on -1..1 (shape 1.5 by default: most likely near the
// middle, flatter-topped than a bell curve, so the ends come up more often), keyed by the world seed and the control's
// name, so one seed always gives one climate. A number given is used as it is, never redrawn.
//
// The mappings are monotone piecewise-linear tables through calibrated knots (exporter/calibrate-climate.mjs; the
// table is in docs/reference/land-side.md). 0 maps exactly to Orogen's defaults (0 W/m², 1×), so a 0/0 export is today's export.
// Orogen's core takes any forcing and any scale; only its pages' sliders stop at ±30 W/m² and 0.5–1.5×.

/** temperature → greenhouse forcing, W/m². The cold side is steep near -1: past about -32 W/m² Orogen's ice runs away
 *  to a snowball (all land ice), so -1 stops just short of it; the warm side needs more forcing for less change. */
export const TEMPERATURE_KNOTS = [[-1, -31], [-0.75, -27.5], [-0.5, -17], [-0.25, -7], [0, 0], [0.5, 15], [1, 45]];
/** rainfall → precipitation (evaporation) scale, interpolated in log space (so equal steps are equal ratios between knots). */
export const RAINFALL_KNOTS = [[-1, 0.025], [-0.75, 0.07], [-0.5, 0.35], [0, 1], [0.5, 2], [1, 4]];
const RAIN_LOG = RAINFALL_KNOTS.map(([x, y]) => [x, Math.log(y)]);
export const DEFAULT_SHAPE = 1.5;
export const CONTROLS = ['temperature', 'rainfall'];

function interp(knots, x) {
    if (x <= knots[0][0]) return knots[0][1];
    for (let i = 1; i < knots.length; i++) {
        const [x1, y1] = knots[i], [x0, y0] = knots[i - 1];
        if (x <= x1) return x === x1 ? y1 : y0 + (y1 - y0) * (x - x0) / (x1 - x0);
    }
    return knots[knots.length - 1][1];
}

/** Orogen's greenhouse forcing (W/m²) for a temperature control value, -1..1. */
export const greenhouseOf = t => interp(TEMPERATURE_KNOTS, t);
/** Orogen's precipitation scale for a rainfall control value, -1..1. */
export const precipScaleOf = r => Math.exp(interp(RAIN_LOG, r));

// ── the seeded draw ──
function hash32(text) {                       // (FNV-1a, then a final mix)
    let h = 0x811c9dc5;
    for (let i = 0; i < text.length; i++) { h ^= text.charCodeAt(i); h = Math.imul(h, 0x01000193); }
    h ^= h >>> 16; h = Math.imul(h, 0x85ebca6b); h ^= h >>> 13; h = Math.imul(h, 0xc2b2ae35); h ^= h >>> 16;
    return h >>> 0;
}
function rng(seed) {                          // (mulberry32: uniform in (0, 1))
    let a = seed >>> 0;
    return () => {
        a = (a + 0x6d2b79f5) >>> 0;
        let t = a;
        t = Math.imul(t ^ (t >>> 15), t | 1);
        t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
        return (((t ^ (t >>> 14)) >>> 0) + 0.5) / 4294967296;
    };
}
function normal(u) { return Math.sqrt(-2 * Math.log(u())) * Math.cos(2 * Math.PI * u()); }
function gamma(a, u) {                        // (Marsaglia and Tsang; a < 1 boosted)
    if (a < 1) return gamma(a + 1, u) * Math.pow(u(), 1 / a);
    const d = a - 1 / 3, c = 1 / Math.sqrt(9 * d);
    for (;;) {
        let x, v;
        do { x = normal(u); v = 1 + c * x; } while (v <= 0);
        v = v * v * v;
        const w = u();
        if (w < 1 - 0.0331 * x ** 4 || Math.log(w) < 0.5 * x * x + d * (1 - v + Math.log(v))) return d * v;
    }
}

/** A draw from Beta(shape, shape) on -1..1, keyed by the world seed and the control's name (deterministic). */
export function drawControl(seed, name, shape = DEFAULT_SHAPE) {
    const u = rng(hash32(`histsim-climate:${seed}:${name}`));
    const x = gamma(shape, u), y = gamma(shape, u);
    return +(2 * x / (x + y) - 1).toFixed(4);
}

function parseValue(v, name) {
    if (v === undefined || v === null || v === '') return { value: 0, random: false };
    if (typeof v === 'string' && v.trim().toLowerCase() === 'random') return { value: null, random: true };
    const x = Number(v);
    if (!(Number.isFinite(x) && x >= -1 && x <= 1)) throw new Error(`${name} must be a number from -1 to 1, or 'random' (got '${v}')`);
    return { value: x, random: false };
}

/**
 * The climate of one world: resolve({ temperature, rainfall, shape, seed }) →
 * { temperature, rainfall, drawn: { temperature, rainfall } | null, greenhouse_wm2, precip_scale, shape }.
 * temperature, rainfall: a number -1..1, 'random', or left out (0). seed: the world seed (a number or its text).
 * `drawn` holds the drawn values (null for a control given as a number); it is null when neither was drawn.
 */
export function resolve({ temperature, rainfall, shape = DEFAULT_SHAPE, seed } = {}) {
    const a = Number(shape ?? DEFAULT_SHAPE);
    if (!(Number.isFinite(a) && a > 0 && a <= 100)) throw new Error(`the climate shape must be a number above 0 (got '${shape}')`);
    const given = { temperature: parseValue(temperature, 'temperature'), rainfall: parseValue(rainfall, 'rainfall') };
    const drawn = {};
    let any = false;
    for (const name of CONTROLS) {
        if (!given[name].random) { drawn[name] = null; continue; }
        if (seed === undefined || seed === null) throw new Error(`a random ${name} needs the world seed`);
        given[name].value = drawControl(String(seed), name, a);
        drawn[name] = given[name].value; any = true;
    }
    const t = given.temperature.value, r = given.rainfall.value;
    return { temperature: t, rainfall: r, drawn: any ? drawn : null, greenhouse_wm2: +greenhouseOf(t).toFixed(4), precip_scale: +precipScaleOf(r).toFixed(4), shape: a };
}
