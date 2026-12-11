// SPDX-License-Identifier: GPL-3.0-only
// histsim world exporter. Copyright (C) the histsim authors. This program is free software: you can redistribute it
// and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation,
// version 3. It links World Orogen (GPL-3.0), imported by relative path from ../../orogen, which it never changes.
//
// Builds one World Orogen planet headlessly — the Evolution page's history (scene 'cycle', ending 'none') to a moment,
// then that moment's "Add detail" finish — and writes it as a world bundle for the simulator (docs/reference/bundle-format.md).
//
//   node --max-old-space-size=16000 export-world.mjs --out <folder> [--name <name>] [--seed N|word] [--continents 0.3]
//        [--time 300] [--history-cells 20000] [--detail-cells 640000] [--sim-cells 160000] [--raster-width 2048]
//        [--water 0.71 | --sea-level 0] [--radius 6371] [--tilt 23.44]
//
// --history-cells: the page's Plates (its sim mesh); --detail-cells: Add detail's Detail; --sim-cells: the bundle's
// cells. The same seed, continents and time give the world the page shows for ?seed=…&cont=…&sim=… at that moment.
//
// The planet options (each left out: Orogen's own, and the export is byte for byte as before):
//   --water: the share of the planet under the sea (0.3 to 0.95): the sea level is set against the finished surface's own
//            hypsometry (more water, less land); --sea-level <m> instead raises (or, negative, lowers) the sea by metres;
//   --radius: the planet's radius, km (3000 to 12000): its surface area, its cells' areas and the distances between them,
//             and the rivers' discharge (their basins' areas); the map is drawn as on Earth and scaled (no gravity);
//   --tilt: the axial tilt, degrees (0 to 60): the sunlight through the year, so the seasons, the climate and the biomes.
//
// The climate controls (lib/climate-controls.mjs; each left out, or 0: Orogen's own climate, and the export is as before):
//   --temperature <-1..1|random>: -1 almost all ice and polar desert, +1 a hot planet with little or no ice
//            (Orogen's greenhouse forcing);
//   --rainfall <-1..1|random>: -1 nearly all desert on land, +1 very wet (Orogen's precipitation scale);
//   --climate-shape <a>: the random draws' Beta(a, a) on -1..1 (default 1.5), keyed by the world seed and the control;
//   --greenhouse-wm2 <W/m2>, --precip-scale <x>: Orogen's raw settings instead of the controls (for calibration).

import { registerHooks } from 'node:module';
import path from 'node:path';
import fs from 'node:fs';

const USAGE = `usage: node export-world.mjs --out <folder> [--name <name>] [--seed N] [--continents 0.3] [--time 300]
       [--history-cells 20000] [--detail-cells 640000] [--sim-cells 160000] [--raster-width 2048]
       [--water 0.71 | --sea-level 0] [--radius 6371] [--tilt 23.44] [--no-climate-states]
       [--temperature <-1..1|random>] [--rainfall <-1..1|random>] [--climate-shape 1.5] [--greenhouse-wm2 W] [--precip-scale x]`;

/** Every file name the exporter writes (an --out folder holding only these may be written over). */
const OWN_FILES = new Set(['manifest.json', ...['xyz', 'lat', 'lon', 'area_km2', 'neighbor_offsets', 'neighbor_index', 'terrain', 'land_cells', 'elevation_m', 'relief_m',
    'lake_fraction', 'land_km2', 'river_q', 'river_to', 'temp_c', 'precip_mm', 'wind_u', 'wind_v', 'koppen', 'soil', 'flood', 'canal', 'wetland', 'pasture',
    'slope_m_per_km', 'rock', 'boundary', 'volcano', 'resource', 'capacity', 'staple', 'lifestyle', 'raster_cell', 'raster_elevation_m', 'raster_water',
    'river_start', 'river_lat', 'river_lon', 'river_flow', 'gem', 'stone', 'resource_reach', 'rock_age_myr', 'cover_km', 'exhum_km', 'wild_food', 'fish_food', 'river_end', 'coast', 'ice_share',
    'temp_states', 'rain_states', 'state_dt', 'deposit_size', 'shelf_depth_m'].map(k => `${k}.bin`)]);

function fail(msg) { console.error(`export-world: ${msg}\n${USAGE}`); process.exit(2); }

function parseArgs(argv) {
    const spec = { out: null, name: null, seed: '12345', continents: '0.3', time: '300', 'history-cells': '20000', 'detail-cells': '640000', 'sim-cells': '160000', 'raster-width': '2048',
        water: null, 'sea-level': null, radius: null, tilt: null, 'no-climate-states': null,
        temperature: null, rainfall: null, 'climate-shape': null, 'greenhouse-wm2': null, 'precip-scale': null };
    const got = { ...spec };
    for (let i = 0; i < argv.length; i++) {
        const a = argv[i];
        if (a === '--help' || a === '-h') { console.log(USAGE); process.exit(0); }
        if (!a.startsWith('--')) fail(`unexpected argument '${a}'`);
        const [k0, inline] = a.slice(2).split(/=(.*)/s, 2);
        if (!(k0 in spec)) fail(`unknown option --${k0}`);
        if (k0 === 'no-climate-states') { got[k0] = true; continue; }
        const v = inline ?? argv[++i];
        if (v === undefined || (inline === undefined && v.startsWith('--'))) fail(`--${k0} needs a value`);
        got[k0] = v;
    }
    if (!got.out) fail('--out <folder> is required');
    const int = (k, lo, hi) => {
        const v = Number(got[k]);
        if (!Number.isInteger(v) || v < lo || v > hi) fail(`--${k} must be a whole number from ${lo} to ${hi} (got '${got[k]}')`);
        return v;
    };
    const cont = Number(got.continents);
    if (!(cont > 0 && cont < 1)) fail(`--continents is the continental fraction, between 0 and 1 (the page's slider: 0.20–0.40); got '${got.continents}'`);
    const time = Number(got.time);
    if (!(Number.isInteger(time) && time >= 10 && time % 10 === 0)) fail(`--time must be a whole number of Myr, a multiple of 10 (the page's moments come every 10 Myr); got '${got.time}'`);
    if (String(got.seed).trim() === '') fail('--seed is empty');
    const o = {
        out: path.resolve(got.out), name: got.name ?? path.basename(path.resolve(got.out)), seedText: String(got.seed).trim(), continents: cont, time,
        historyCells: int('history-cells', 2000, 2000000), detailCells: int('detail-cells', 10000, 20000000), simCells: int('sim-cells', 1000, 5000000),
        rasterWidth: int('raster-width', 256, 16384),
    };
    const num = (k, lo, hi, what) => {
        if (got[k] === null) return null;
        const v = Number(got[k]);
        if (!(Number.isFinite(v) && v >= lo && v <= hi)) fail(`--${k} must be ${what}, from ${lo} to ${hi} (got '${got[k]}')`);
        return v;
    };
    o.water = num('water', 0.3, 0.95, 'the share of the planet under the sea');
    o.seaLevelM = num('sea-level', -2000, 2000, 'the sea rise in metres');
    if (o.water !== null && o.seaLevelM !== null) fail('give --water or --sea-level, not both');
    o.radiusKm = num('radius', 3000, 12000, 'the planet radius in km');
    o.tiltDeg = num('tilt', 0, 60, 'the axial tilt in degrees');
    o.climateStates = !got['no-climate-states'];
    // (the climate controls: checked here, resolved against the world seed in the pipeline)
    for (const k of ['temperature', 'rainfall']) {
        if (got[k] === null) { o[k] = null; continue; }
        const t = String(got[k]).trim().toLowerCase();
        if (t !== 'random' && !(Number.isFinite(Number(t)) && Number(t) >= -1 && Number(t) <= 1)) fail(`--${k} must be a number from -1 to 1, or 'random' (got '${got[k]}')`);
        o[k] = t === 'random' ? 'random' : Number(t);
    }
    o.climateShape = num('climate-shape', 0.05, 100, 'the Beta shape of the random draws');
    o.greenhouseWm2 = num('greenhouse-wm2', -200, 200, "Orogen's greenhouse forcing in W/m2");
    o.precipScale = num('precip-scale', 0, 10, "Orogen's precipitation scale");
    if (o.greenhouseWm2 !== null && o.temperature !== null) fail('give --temperature or --greenhouse-wm2, not both');
    if (o.precipScale !== null && o.rainfall !== null) fail('give --rainfall or --precip-scale, not both');
    if (o.rasterWidth % 2) fail('--raster-width must be even (the raster is width × width/2)');
    if (o.simCells > o.detailCells) fail(`--sim-cells (${o.simCells}) must not exceed --detail-cells (${o.detailCells}): the bundle's cells are made from the detail cells`);
    if (o.detailCells < 2 * o.simCells) console.warn(`export-world: warning: only ${(o.detailCells / o.simCells).toFixed(1)} detail cells per bundle cell — relief_m and the shares within a cell are coarse`);
    if (!/^[\w.\- ]+$/.test(o.name)) fail(`--name may hold letters, digits, spaces, '.', '-' and '_' only (got '${o.name}')`);
    if (fs.existsSync(o.out)) {
        if (!fs.statSync(o.out).isDirectory()) fail(`--out ${o.out} exists and is not a folder`);
        // (a bundle folder, or one an interrupted export left: only this exporter's own file names)
        const foreign = fs.readdirSync(o.out).filter(f => !OWN_FILES.has(f));
        if (foreign.length) fail(`--out ${o.out} holds files this exporter did not write (${foreign.slice(0, 3).join(', ')}${foreign.length > 3 ? ', ...' : ''}): refusing to write a bundle over it`);
    }
    return o;
}

const opts = parseArgs(process.argv.slice(2));

// The finish keeps only annual climate means; climate-tap.mjs keeps the grid climate it computes, so the exporter can
// work out each cell's months exactly as the finish's last climate step did. Only finish.js's import is redirected.
const TAP = new URL('./lib/climate-tap.mjs', import.meta.url).href;
registerHooks({
    resolve(specifier, context, nextResolve) {
        const r = nextResolve(specifier, context);
        if (context.parentURL?.endsWith('/v2/js/finish/finish.js') && r.url.endsWith('/v2/js/climate/climate.js')) return { ...r, url: TAP };
        return r;
    },
});

const { exportWorld } = await import('./lib/pipeline.mjs');
try {
    await exportWorld(opts);
} catch (err) {
    console.error(`export-world: failed: ${err?.stack ?? err}`);
    process.exit(1);
}
