// SPDX-License-Identifier: GPL-3.0-only
// Part of the histsim world exporter, which links World Orogen (GPL-3.0); see export-world.mjs.
//
// The climate controls' check (docs/reference/land-side.md, "Climate controls"): small exports of the planet test's world (seed
// 4242, 30 % continents, 100 Myr; 4,000 history cells, 40,000 detail, 10,000 bundle cells, a 512-px raster):
//   (a) no flags, and --temperature 0 --rainfall 0: every array byte for byte as before the controls (the planet test's
//       SHA-256 list), and the manifest's climate {0, 0, drawn null, 0 W/m2, x1};
//   (b) colder (-0.5) gives more ice, warmer (+0.5) less; the colder export's climate states are centred on its own
//       climate (state 0 is its temp_c year; the states run around it);
//   (c) drier (-0.5) gives more desert, wetter (+0.5) less;
//   (d) random: the export records the draw, the same seed draws the same values, the draw is the module's; and over
//       2,000 seeds the draws follow Beta(1.5, 1.5) on -1..1: mean 0, sd 0.5, more of them beyond |0.6| than a normal
//       curve with that sd puts there (Beta 28.5 %, normal 23.0 %), and close to the Beta's own shares in five bins.
//       (Beyond |0.8| a bounded Beta(1.5, 1.5) has 10.4 % against the normal's 11.0 %, so that is printed, not asserted.)
// About 2 minutes. Usage: node test-climate.mjs [--keep <folder>]

import { spawn } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { resolve, drawControl } from './lib/climate-controls.mjs';
import { shares } from './calibrate-climate.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const keepAt = process.argv.indexOf('--keep');
const ROOT = keepAt > 0 ? path.resolve(process.argv[keepAt + 1]) : fs.mkdtempSync(path.join(os.tmpdir(), 'climate-test-'));
const BASE_ARGS = ['--seed', '4242', '--continents', '0.3', '--time', '100', '--history-cells', '4000', '--detail-cells', '40000', '--sim-cells', '10000',
    '--raster-width', '512'];
// (the planet test's list: SHA-256, first 16 hex digits, of each array of the default export, made before the planet options)
const BEFORE = {"area_km2":"1f8790f3104499e5","boundary":"be07b7fdc8d14732","canal":"075e1e4307e39494","capacity":"9f90d4f333d6ff88","coast":"12151c443a634239","cover_km":"6164ff08bec74be0","elevation_m":"264ed7910b41ab94","exhum_km":"e7882836fa274bf3","fish_food":"5d9a7a5d5244b7a9","flood":"f1a1bdf88f5d31bd","gem":"bd794f3547d39ec3","ice_share":"5706c9f440ecd32a","koppen":"b5b75441461ecfda","lake_fraction":"337b77a9e8348274","land_cells":"01737e86ad009888","land_km2":"0854308556462e7a","lat":"6615fcfcd20398f6","lifestyle":"754213062f4473f2","lon":"8fd4b9a808e63d90","neighbor_index":"ca39f7578accd11a","neighbor_offsets":"0bcf1633cfb27ae2","pasture":"c7566fede3d2d157","precip_mm":"99308bc54151446e","raster_cell":"4dfee82cbbb2bcd3","raster_elevation_m":"8541ef1346057c35","raster_water":"0ff0410231c2b2b0","relief_m":"5b56ef3e03d26c3f","resource":"f918648c2354ede4","resource_reach":"3b6fefccd18082af","river_end":"f0b8e37d5e800308","river_flow":"c2b7462809ef1f20","river_lat":"ce4aa13471ebe98d","river_lon":"01be303c094adaca","river_q":"e782f7f0a0898ddb","river_start":"d5f7d7d3e8607645","river_to":"a8533f9f42463e86","rock":"79377d4178a01e8c","rock_age_myr":"f1fd71add0dadfa5","slope_m_per_km":"d0416982155ef40b","soil":"eb128bee2074deb4","staple":"b27442ec2956e1f7","stone":"6a4c78c5c5d0c0bd","temp_c":"fe88db2883fdee7e","terrain":"4808a4a0d98aaf05","volcano":"b9bfafdb1e8ea6de","wetland":"3fbdd5c872e5d9e6","wild_food":"93010b3cee2f0680","wind_u":"2e798d68a23d8652","wind_v":"ffb1707558e63a56","xyz":"6a135e45d7948504"};

let failed = 0;
const check = (ok, what) => { console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`); if (!ok) failed++; };
const pct = x => `${(100 * x).toFixed(1)} %`;

function exportOne(name, extra) {
    const out = path.join(ROOT, name), t = performance.now();
    return new Promise((ok, no) => {
        const p = spawn(process.execPath, ['--max-old-space-size=6000', path.join(HERE, 'export-world.mjs'), '--out', out, ...BASE_ARGS, ...extra], { stdio: ['ignore', 'ignore', 'inherit'] });
        p.on('close', code => {
            if (code) return no(new Error(`export ${name} failed (${code})`));
            console.log(`  exported ${name} ${extra.join(' ')} in ${((performance.now() - t) / 1000).toFixed(0)} s`);
            ok(load(out));
        });
    });
}

function load(dir) {
    const man = JSON.parse(fs.readFileSync(path.join(dir, 'manifest.json'), 'utf8'));
    const T = { uint8: Uint8Array, int16: Int16Array, int32: Int32Array, float32: Float32Array };
    const a = {}, raw = {};
    for (const [k, v] of Object.entries(man.arrays)) {
        const buf = fs.readFileSync(path.join(dir, v.file));
        raw[k] = buf;
        a[k] = new T[v.dtype](buf.buffer, buf.byteOffset, buf.byteLength / T[v.dtype].BYTES_PER_ELEMENT);
    }
    return { man, a, raw, s: shares(dir) };
}

console.log(`climate controls test in ${ROOT}`);
const NS = '--no-climate-states';
const jobs = [['default', [NS]], ['zero', [NS, '--temperature', '0', '--rainfall', '0']], ['cold', ['--temperature', '-0.5']], ['warm', [NS, '--temperature', '0.5']],
    ['dry', [NS, '--rainfall', '-0.5']], ['wet', [NS, '--rainfall', '0.5']], ['random', [NS, '--temperature', 'random', '--rainfall', 'random']]];
const got = {};
try {
    // (four at a time)
    let next = 0;
    await Promise.all(Array.from({ length: 4 }, async () => { while (next < jobs.length) { const [n, x] = jobs[next++]; got[n] = await exportOne(n, x); } }));
} catch (e) { console.error(e.message); failed++; }

if (!failed) {
    // (a) the defaults
    const hash = b => crypto.createHash('sha256').update(b).digest('hex').slice(0, 16);
    for (const n of ['default', 'zero']) {
        const changed = Object.keys(BEFORE).filter(k => !got[n].raw[k] || hash(got[n].raw[k]) !== BEFORE[k]);
        check(changed.length === 0, `(a) ${n}: all ${Object.keys(BEFORE).length} arrays byte-equal to the export before the controls${changed.length ? ` (differ: ${changed.join(', ')})` : ''}`);
        const c = got[n].man.climate;
        check(c && c.temperature === 0 && c.rainfall === 0 && c.drawn === null && c.greenhouse_wm2 === 0 && c.precip_scale === 1 && c.shape === 1.5, `(a) ${n}: manifest climate ${JSON.stringify(c)}`);
        check(JSON.stringify(got[n].man.generator.climate) === JSON.stringify({ greenhouseWm2: 0, precipScale: 1 }), `(a) ${n}: generator.climate ${JSON.stringify(got[n].man.generator.climate)}`);
    }
    const s0 = got.default.s;
    const line = n => `ice ${pct(got[n].s.ice_share)}, polar ${pct(got[n].s.polar)}, desert ${pct(got[n].s.desert)}, forest ${pct(got[n].s.forest)}`;
    for (const n of ['default', 'cold', 'warm', 'dry', 'wet', 'random']) console.log(`  ${n.padEnd(8)} ${line(n)}  (${JSON.stringify(got[n].man.climate)})`);
    // (b) temperature
    check(got.cold.s.ice_share > s0.ice_share + 0.03 && got.cold.s.polar > s0.polar + 0.05, `(b) colder: ice ${pct(got.cold.s.ice_share)} > ${pct(s0.ice_share)} + 3, polar ${pct(got.cold.s.polar)} > ${pct(s0.polar)} + 5`);
    check(got.warm.s.ice_share < s0.ice_share && got.warm.s.polar < s0.polar, `(b) warmer: ice ${pct(got.warm.s.ice_share)} < ${pct(s0.ice_share)}, polar ${pct(got.warm.s.polar)} < ${pct(s0.polar)}`);
    {
        const { man, a } = got.cold, L = man.land_cells, N = man.cells, dt = a.state_dt, zero = [...dt].findIndex(v => v === 0);
        let worst = 0;
        for (let r = 0; r < L && zero >= 0; r++) {
            const c = a.land_cells[r]; let y = 0; for (let m = 0; m < 12; m++) y += a.temp_c[m * N + c] / 12;
            worst = Math.max(worst, Math.abs(a.temp_states[zero * L + r] - y));
        }
        check(zero >= 0 && worst < 0.01 && dt[0] < -1 && dt[dt.length - 1] > 0.5, `(b) colder: climate states around its own climate (state_dt ${[...dt].map(v => v.toFixed(2)).join(', ')}; state 0 within ${worst.toExponential(1)} degC of temp_c's year)`);
    }
    // (c) rainfall
    check(got.dry.s.desert > s0.desert + 0.1, `(c) drier: desert ${pct(got.dry.s.desert)} > ${pct(s0.desert)} + 10`);
    check(got.wet.s.desert < s0.desert && got.wet.s.forest > s0.forest, `(c) wetter: desert ${pct(got.wet.s.desert)} < ${pct(s0.desert)}, forest ${pct(got.wet.s.forest)} > ${pct(s0.forest)}`);
    // (d) random: recorded, repeatable, the module's
    const rc = got.random.man.climate, seed = got.random.man.generator.seed, again = resolve({ temperature: 'random', rainfall: 'random', seed });
    check(rc.drawn && rc.drawn.temperature === rc.temperature && rc.drawn.rainfall === rc.rainfall && rc.temperature === again.temperature && rc.rainfall === again.rainfall
        && rc.greenhouse_wm2 === again.greenhouse_wm2 && rc.precip_scale === again.precip_scale, `(d) random: the export's draw ${JSON.stringify(rc.drawn)} is the seed's (${again.temperature}, ${again.rainfall})`);
    check(JSON.stringify(got.random.man.generator.climate) === JSON.stringify({ greenhouseWm2: rc.greenhouse_wm2, precipScale: rc.precip_scale }), `(d) random: generator.climate ${JSON.stringify(got.random.man.generator.climate)} carries it`);
}
// (d) the draw itself (no exports)
{
    const a = resolve({ temperature: 'random', rainfall: 'random', seed: 777001 }), b = resolve({ temperature: 'random', rainfall: 'random', seed: 777001 });
    check(JSON.stringify(a) === JSON.stringify(b), `(d) the same seed draws the same climate (${a.temperature}, ${a.rainfall})`);
    check(a.temperature !== a.rainfall, '(d) the two controls are drawn apart');
    const fixed = resolve({ temperature: 0.3, rainfall: 'random', seed: 777001 });
    check(fixed.temperature === 0.3 && fixed.drawn.temperature === null && fixed.rainfall === a.rainfall, '(d) a value given is never redrawn; the other control draws as before');
    const xs = [];
    for (let s = 1; s <= 2000; s++) xs.push(drawControl(String(s), 'temperature'), drawControl(String(s), 'rainfall'));
    const n = xs.length, mean = xs.reduce((p, x) => p + x, 0) / n, sd = Math.sqrt(xs.reduce((p, x) => p + (x - mean) ** 2, 0) / n);
    const beyond = c => xs.filter(x => Math.abs(x) > c).length / n;
    const erf = x => { const t = 1 / (1 + 0.3275911 * Math.abs(x)), y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x); return x >= 0 ? y : -y; };
    const normalBeyond = c => 1 - erf(c / sd / Math.SQRT2);
    check(Math.abs(mean) < 0.03 && Math.abs(sd - 0.5) < 0.03 && xs.every(x => x >= -1 && x <= 1), `(d) ${n} draws (2,000 seeds x 2 controls): mean ${mean.toFixed(3)}, sd ${sd.toFixed(3)} (Beta(1.5, 1.5): 0, 0.5), all in -1..1`);
    check(beyond(0.6) > normalBeyond(0.6) + 0.02, `(d) beyond |0.6|: ${pct(beyond(0.6))} > a normal with the same sd ${pct(normalBeyond(0.6))} (Beta 28.5 %)`);
    console.log(`  beyond |0.8|: ${pct(beyond(0.8))}, normal ${pct(normalBeyond(0.8))} (Beta 10.4 %: a bounded Beta(1.5, 1.5) has no more there than the normal)`);
    // (the Beta's own shares in five bins of -1..1, integrated numerically, against the draws')
    const K = 200000, dens = u => Math.sqrt(u * (1 - u)); let tot = 0; const bins = [0, 0, 0, 0, 0];
    for (let i = 0; i < K; i++) { const u = (i + 0.5) / K, w = dens(u); tot += w; bins[Math.min(4, Math.floor(u * 5))] += w; }
    const seen = [0, 0, 0, 0, 0]; for (const x of xs) seen[Math.min(4, Math.floor((x + 1) / 2 * 5))]++;
    const worst = Math.max(...bins.map((b, i) => Math.abs(seen[i] / n - b / tot)));
    check(worst < 0.02, `(d) five bins: draws ${seen.map(v => pct(v / n)).join(', ')} against Beta ${bins.map(b => pct(b / tot)).join(', ')} (worst ${pct(worst)})`);
}

if (keepAt < 0) fs.rmSync(ROOT, { recursive: true, force: true });
console.log(failed ? `${failed} check(s) failed` : 'all climate checks passed');
process.exit(failed ? 1 : 0);
