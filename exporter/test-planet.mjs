// SPDX-License-Identifier: GPL-3.0-only
// Part of the histsim world exporter, which links World Orogen (GPL-3.0); see export-world.mjs.
//
// The planet options' check (docs/reference/land-side.md, "Planet options"): small exports of one world (seed 4242, 30 %
// continents, 100 Myr; 4,000 history cells, 40,000 detail, 10,000 bundle cells, a 512-px raster), four times:
//   (a) no options: every array byte for byte as before the options existed (the SHA-256 of each array, recorded from
//       the exporter and Orogen at 723a959 before the change);
//   (b) --water 0.8: more of the planet under the sea, so less land;
//   (c) --radius 9556 (1.5 × Earth's): 2.25 × the area, about the same land share, more river water;
//   (d) --tilt 40: a larger seasonal temperature range; the polar zone (the land with a hard winter, coldest month below
//       -3 degC) reaching further from the pole and the tropical one (warmest month above 22 degC) further toward it.
//       (Koppen's E and A classes shrink instead — polar summers grow warm, tropical winters cool: the physical answer,
//       printed, not asserted.)
// About 2 minutes. Usage: node test-planet.mjs [--keep <folder>]   (the exports go to a temporary folder, deleted after)

import { execFileSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const keepAt = process.argv.indexOf('--keep');
const ROOT = keepAt > 0 ? path.resolve(process.argv[keepAt + 1]) : fs.mkdtempSync(path.join(os.tmpdir(), 'planet-test-'));
const BASE_ARGS = ['--seed', '4242', '--continents', '0.3', '--time', '100', '--history-cells', '4000', '--detail-cells', '40000', '--sim-cells', '10000',
    '--raster-width', '512', '--no-climate-states'];

// (SHA-256, first 16 hex digits, of each array of the default export before the planet options were added)
const BEFORE = {"area_km2":"1f8790f3104499e5","boundary":"be07b7fdc8d14732","canal":"075e1e4307e39494","capacity":"9f90d4f333d6ff88","coast":"12151c443a634239","cover_km":"6164ff08bec74be0","elevation_m":"264ed7910b41ab94","exhum_km":"e7882836fa274bf3","fish_food":"5d9a7a5d5244b7a9","flood":"f1a1bdf88f5d31bd","gem":"bd794f3547d39ec3","ice_share":"5706c9f440ecd32a","koppen":"b5b75441461ecfda","lake_fraction":"337b77a9e8348274","land_cells":"01737e86ad009888","land_km2":"0854308556462e7a","lat":"6615fcfcd20398f6","lifestyle":"754213062f4473f2","lon":"8fd4b9a808e63d90","neighbor_index":"ca39f7578accd11a","neighbor_offsets":"0bcf1633cfb27ae2","pasture":"c7566fede3d2d157","precip_mm":"99308bc54151446e","raster_cell":"4dfee82cbbb2bcd3","raster_elevation_m":"8541ef1346057c35","raster_water":"0ff0410231c2b2b0","relief_m":"5b56ef3e03d26c3f","resource":"f918648c2354ede4","resource_reach":"3b6fefccd18082af","river_end":"f0b8e37d5e800308","river_flow":"c2b7462809ef1f20","river_lat":"ce4aa13471ebe98d","river_lon":"01be303c094adaca","river_q":"e782f7f0a0898ddb","river_start":"d5f7d7d3e8607645","river_to":"a8533f9f42463e86","rock":"79377d4178a01e8c","rock_age_myr":"f1fd71add0dadfa5","slope_m_per_km":"d0416982155ef40b","soil":"eb128bee2074deb4","staple":"b27442ec2956e1f7","stone":"6a4c78c5c5d0c0bd","temp_c":"fe88db2883fdee7e","terrain":"4808a4a0d98aaf05","volcano":"b9bfafdb1e8ea6de","wetland":"3fbdd5c872e5d9e6","wild_food":"93010b3cee2f0680","wind_u":"2e798d68a23d8652","wind_v":"ffb1707558e63a56","xyz":"6a135e45d7948504"};

let failed = 0;
const check = (ok, what) => { console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`); if (!ok) failed++; };

function exportOne(name, extra) {
    const out = path.join(ROOT, name), t = performance.now();
    execFileSync(process.execPath, ['--max-old-space-size=8000', path.join(HERE, 'export-world.mjs'), '--out', out, ...BASE_ARGS, ...extra], { stdio: ['ignore', 'ignore', 'inherit'] });
    console.log(`  exported ${name} ${extra.join(' ')} in ${((performance.now() - t) / 1000).toFixed(0)} s`);
    return load(out);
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
    return { man, a, raw };
}

/** Measures of one export: land share by area, total area, land-mean seasonal range, polar-climate land share and its edge. */
function measures({ man, a }) {
    const N = man.cells, kop = man.legends.koppen;
    let area = 0, land = 0, range = 0, landN = 0, polar = 0, tropical = 0, maxQ = 0, hardWinter = 0, hotSummer = 0;
    for (let c = 0; c < N; c++) {
        area += a.area_km2[c];
        if (a.terrain[c] !== 1) continue;
        land += a.area_km2[c]; landN++;
        let lo = Infinity, hi = -Infinity;
        for (let m = 0; m < 12; m++) { const t = a.temp_c[m * N + c]; if (t < lo) lo = t; if (t > hi) hi = t; }
        range += hi - lo;
        if (lo < -3) hardWinter += a.area_km2[c];
        if (hi > 22) hotSummer += a.area_km2[c];
        const k = kop[a.koppen[c]] ?? '';
        if (k.startsWith('E')) { polar += a.area_km2[c]; }
        if (k.startsWith('A')) tropical += a.area_km2[c];
        if (a.river_q[c] > maxQ) maxQ = a.river_q[c];
    }
    return { area, landShare: land / area, seasonalRange: range / landN, polarShare: polar / land, tropicalShare: tropical / land, hardWinterShare: hardWinter / land, hotSummerShare: hotSummer / land, maxRiverQ: maxQ };
}

console.log(`planet options test in ${ROOT}`);
const base = exportOne('default', []);
// (a) defaults: unchanged
const hash = b => crypto.createHash('sha256').update(b).digest('hex').slice(0, 16);
const changed = Object.keys(BEFORE).filter(k => !base.raw[k] || hash(base.raw[k]) !== BEFORE[k]);
check(changed.length === 0, `(a) defaults: all ${Object.keys(BEFORE).length} arrays byte-equal to the export before the options${changed.length ? ` (differ: ${changed.join(', ')})` : ''}`);
check(base.man.planet?.radius_km === 6371 && base.man.planet?.water_level === null && Math.abs(base.man.planet?.tilt_deg - 23.44) < 1e-9 && base.man.sea_level_m === 0,
    `(a) defaults: manifest planet ${JSON.stringify(base.man.planet)}, sea_level_m ${base.man.sea_level_m}`);
const m0 = measures(base);
console.log('  default', JSON.stringify(m0, (k, v) => typeof v === 'number' ? +v.toPrecision(4) : v));

// (b) more water, less land
const wet = exportOne('wet', ['--water', '0.8']), mw = measures(wet);
console.log('  wet    ', JSON.stringify(mw, (k, v) => typeof v === 'number' ? +v.toPrecision(4) : v));
check(mw.landShare < m0.landShare - 0.05, `(b) --water 0.8: land share ${mw.landShare.toFixed(3)} < default ${m0.landShare.toFixed(3)} - 0.05`);
check(Math.abs((1 - mw.landShare) - 0.8) < 0.05, `(b) --water 0.8: sea share ${(1 - mw.landShare).toFixed(3)} within 0.05 of 0.8`);
check(wet.man.sea_level_m > 0 && wet.man.planet.water_level === 0.8, `(b) manifest: sea_level_m ${wet.man.sea_level_m} > 0, water_level ${wet.man.planet.water_level}`);

// (c) a larger planet: more area, the same land share
const big = exportOne('large', ['--radius', '9556']), mb = measures(big);
console.log('  large  ', JSON.stringify(mb, (k, v) => typeof v === 'number' ? +v.toPrecision(4) : v));
check(Math.abs(mb.area / m0.area - (9556 / 6371) ** 2) < 0.01, `(c) --radius 9556: area x${(mb.area / m0.area).toFixed(3)} (expected x${((9556 / 6371) ** 2).toFixed(3)})`);
check(Math.abs(mb.landShare - m0.landShare) < 0.02, `(c) --radius 9556: land share ${mb.landShare.toFixed(3)} within 0.02 of ${m0.landShare.toFixed(3)}`);
check(mb.maxRiverQ > 1.5 * m0.maxRiverQ, `(c) --radius 9556: largest river ${mb.maxRiverQ.toFixed(0)} m3/s > 1.5 x ${m0.maxRiverQ.toFixed(0)}`);
check(big.man.planet.radius_km === 9556 && big.man.radius_km === 9556, `(c) manifest radius ${big.man.planet.radius_km}`);

// (d) more tilt: stronger seasons, wider polar climates
const tilt = exportOne('tilted', ['--tilt', '40']), mt = measures(tilt);
console.log('  tilted ', JSON.stringify(mt, (k, v) => typeof v === 'number' ? +v.toPrecision(4) : v));
check(mt.seasonalRange > m0.seasonalRange + 2, `(d) --tilt 40: land seasonal range ${mt.seasonalRange.toFixed(1)} > default ${m0.seasonalRange.toFixed(1)} + 2 degC`);
check(mt.hardWinterShare > m0.hardWinterShare + 0.05, `(d) --tilt 40: land with a hard winter (coldest month < -3 degC) ${mt.hardWinterShare.toFixed(3)} > ${m0.hardWinterShare.toFixed(3)} + 0.05`);
check(mt.hotSummerShare > m0.hotSummerShare + 0.03, `(d) --tilt 40: land with a tropical summer (warmest month > 22 degC) ${mt.hotSummerShare.toFixed(3)} > ${m0.hotSummerShare.toFixed(3)} + 0.03`);
check(Math.abs(tilt.man.planet.tilt_deg - 40) < 1e-9, `(d) manifest tilt ${tilt.man.planet.tilt_deg}`);
check(Math.abs(mt.landShare - m0.landShare) < 0.02, `(d) --tilt 40: land share ${mt.landShare.toFixed(3)} about the default's`);

if (keepAt < 0) fs.rmSync(ROOT, { recursive: true, force: true });
console.log(failed ? `${failed} check(s) failed` : 'all planet checks passed');
process.exit(failed ? 1 : 0);
