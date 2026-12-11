// SPDX-License-Identifier: GPL-3.0-only
// Part of the histsim world exporter, which links World Orogen (GPL-3.0); see export-world.mjs.
//
// The climate controls' calibration (docs/reference/land-side.md, "Climate controls"): small exports (seed 4242 by default, 30 %
// continents, 100 Myr; 4,000 history cells, 40,000 detail, 10,000 bundle cells) at Orogen's raw settings or at control
// values, each measured by its land shares (by area) of the Koppen classes: ice cap (EF), tundra (ET), cold desert (BWk),
// hot desert (BWh), steppe (BS), wet tropics (Af, Am), savanna (Aw), temperate (C), continental (D).
//   node calibrate-climate.mjs [--seed 4242] [--jobs 4] --raw "g:p g:p ..."       (greenhouse W/m2 : precipitation scale)
//   node calibrate-climate.mjs [--seed 4242] [--jobs 4] --controls "t:r t:r ..."  (control values -1..1)
// Prints one line of shares per export (and JSON with --json). The exports go to a temporary folder, deleted after.

import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const arg = (k, d) => { const i = process.argv.indexOf(`--${k}`); return i > 0 ? process.argv[i + 1] : d; };
const seed = arg('seed', '4242'), jobs = Number(arg('jobs', '4')), json = process.argv.includes('--json');
const cont = arg('continents', '0.3'), time = arg('time', '100');
const raw = arg('raw', null), controls = arg('controls', null);
const runs = (raw ?? controls ?? '0:0').trim().split(/\s+/).map(s => s.split(':'));
let ROOT = null;   // (the exports' temporary folder, made when run)

export function shares(dir) {
    const man = JSON.parse(fs.readFileSync(path.join(dir, 'manifest.json'), 'utf8'));
    const rd = (k, T) => { const b = fs.readFileSync(path.join(dir, man.arrays[k].file)); return new T(b.buffer, b.byteOffset, b.byteLength / T.BYTES_PER_ELEMENT); };
    const terrain = rd('terrain', Uint8Array), koppen = rd('koppen', Uint8Array), area = rd('area_km2', Float32Array), ice = rd('ice_share', Float32Array);
    const kop = man.legends.koppen, N = man.cells;
    const s = { ice: 0, ice_share: 0, tundra: 0, cold_desert: 0, hot_desert: 0, steppe: 0, wet_tropics: 0, savanna: 0, temperate: 0, continental: 0 };
    let land = 0;
    for (let c = 0; c < N; c++) {
        if (terrain[c] !== 1) continue;
        const a = area[c], k = kop[koppen[c]];
        land += a; s.ice_share += a * ice[c];
        if (k === 'EF') s.ice += a; else if (k === 'ET') s.tundra += a; else if (k === 'BWk') s.cold_desert += a; else if (k === 'BWh') s.hot_desert += a;
        else if (k.startsWith('BS')) s.steppe += a; else if (k === 'Af' || k === 'Am') s.wet_tropics += a; else if (k.startsWith('A')) s.savanna += a;
        else if (k.startsWith('C')) s.temperate += a; else if (k.startsWith('D')) s.continental += a;
    }
    for (const k in s) s[k] = +(s[k] / land).toFixed(4);
    s.polar = +(s.ice + s.tundra).toFixed(4);
    s.desert = +(s.cold_desert + s.hot_desert).toFixed(4);
    s.forest = +(s.wet_tropics + s.temperate + s.continental).toFixed(4);
    return { ...s, land_rows: man.land_cells, climate: man.climate };
}

function exportOne([a, b]) {
    const out = path.join(ROOT, `${a}_${b}`.replace(/[^\w.-]/g, '_'));
    const flags = raw ? ['--greenhouse-wm2', a, '--precip-scale', b] : ['--temperature', a, '--rainfall', b];
    const args = ['--max-old-space-size=6000', path.join(HERE, 'export-world.mjs'), '--out', out, '--seed', seed, '--continents', cont, '--time', time,
        '--history-cells', '4000', '--detail-cells', '40000', '--sim-cells', '10000', '--raster-width', '512', '--no-climate-states', ...flags];
    const t = performance.now();
    return new Promise((ok, no) => {
        const p = spawn(process.execPath, args, { stdio: ['ignore', 'ignore', 'pipe'] });
        let err = '';
        p.stderr.on('data', d => { err += d; });
        p.on('close', code => {
            if (code) return no(new Error(`${a}:${b} failed (${code}): ${err.slice(-2000)}`));
            const r = { at: `${a}:${b}`, s: +((performance.now() - t) / 1000).toFixed(0), ...shares(out) };
            fs.rmSync(out, { recursive: true, force: true });
            ok(r);
        });
    });
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
    ROOT = fs.mkdtempSync(path.join(os.tmpdir(), 'climate-cal-'));
    const results = [];
    let next = 0;
    const pct = x => (100 * x).toFixed(1).padStart(5);
    const worker = async () => { while (next < runs.length) { const r = await exportOne(runs[next++]); results.push(r);
        console.log(`${(raw ? 'g:p ' : 't:r ') + r.at.padEnd(12)} ice ${pct(r.ice)} (share ${pct(r.ice_share)}) tundra ${pct(r.tundra)} polar ${pct(r.polar)} | colddes ${pct(r.cold_desert)} hotdes ${pct(r.hot_desert)} desert ${pct(r.desert)} steppe ${pct(r.steppe)} | wettrop ${pct(r.wet_tropics)} sav ${pct(r.savanna)} C ${pct(r.temperate)} D ${pct(r.continental)} forest ${pct(r.forest)} | ${r.s} s`); } };
    try { await Promise.all(Array.from({ length: jobs }, worker)); }
    finally { fs.rmSync(ROOT, { recursive: true, force: true }); }
    if (json) console.log(JSON.stringify(results));
}
