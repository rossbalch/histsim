// SPDX-License-Identifier: GPL-3.0-only
// Part of the histsim world exporter, which links World Orogen (GPL-3.0); see ../export-world.mjs.
// The export, stage by stage: history → finish → picture → the bundle's cells → food → rivers → tectonics → files.

import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import Delaunator from 'delaunator';
import { setDelaunator } from '../../../orogen/js/sphere-mesh.js';
import { buildSimMesh } from '../../../orogen/v2/js/core/sim-mesh.js';
import { runHistory } from '../../../orogen/v2/js/app/history-runner.js';
import { TERRAIN_SCENES } from '../../../orogen/v2/js/tectonics/scenarios/terrain-scenes.js';
import { TerrainPool, FRAME_FIELDS } from '../../../orogen/v2/js/terrain/terrain-pool.js';
import { GEO_FRAME_FIELDS, GEOLOGY_READS, decodeCoverKm, decodeExhumKm, decodeAge } from '../../../orogen/v2/js/tectonics/model/geology.js';
import { finishPlanet, finishRaster } from '../../../orogen/v2/js/finish/finish.js';
import { driverWidth } from '../../../orogen/v2/js/finish/finish-drivers.js';
import { terrainMesh } from '../../../orogen/v2/js/terrain/terrain-mesh.js';
import { seedOf } from '../../../orogen/v2/js/core/seed.js';
import { KOPPEN_CLASSES } from '../../../orogen/v2/js/climate/koppen.js';
import { CORE_DEFAULTS, cellClimate } from '../../../orogen/v2/js/climate/core.js';
import { findDistricts } from '../../../orogen/v2/js/geology/districts.js';
import { ROCK_INFO } from '../../../orogen/v2/js/geology/rocks.js';
import { DEPOSITS, METALS } from '../../../orogen/v2/js/geology/deposits.js';
import { AGES, resourceField } from '../../../orogen/v2/js/geology/ages.js';
import { GEOLOGY } from '../../../orogen/v2/js/geology/geology-config.js';
import { STAPLES, STAPLE_WORDS, TECHNIQUES } from '../../../orogen/v2/js/farming/farming.js';
import { LIFESTYLES, LIFESTYLE_WORDS, gatherGround, livingPeople } from '../../../orogen/v2/js/farming/living.js';
import { landPeople } from '../../../orogen/v2/js/farming/people.js';
import { taps, realPlanetClimate } from './climate-tap.mjs';
import { resolve as resolveClimate } from './climate-controls.mjs';
import { latLonOf, unitOf, voronoiAreasKm2, nearestCells, membersOf, isNeighbour, stepToward, corners, sharedEdgeKm, R_KM, setRadiusKm } from './geom.mjs';
import { finishedMonths, capacities } from './food.mjs';
import { BOUNDARY_LEGEND, VOLCANO, volcanoOfFrame, hotspotsOfFrame } from './tectonics.mjs';

setDelaunator(Delaunator);
const HERE = path.dirname(fileURLToPath(import.meta.url));
const OROGEN = path.resolve(HERE, '..', '..', '..', 'orogen');
const MESH_SEED = 12345;                     // the Evolution page's sim mesh seed (evolution-main.js MESH_SEED)
const SNAPSHOT_MYR = 10;                     // …and its moments (SNAPSHOT_MYR)
const PAGE_CLIMATE = { greenhouseWm2: 0, precipScale: 1 };   // the page's Greenhouse and Precipitation sliders at rest
const PAGE_RASTER_W = 4096;                  // the desktop page's finish picture (its drivers' width follows from it)
const CASES = [-6, -3, 0, 2].flatMap(dT => [0.5, 0.75, 1, 1.25].map(p => ({ dT, p_scale: p })));
const BASE = CASES.findIndex(c => c.dT === 0 && c.p_scale === 1);
// The climate states (temp_states, rain_states): the same climate again under these global temperature changes (°C, aimed
// at through the energy balance's greenhouse forcing; the anomaly each run reached is what state_dt records)
const STATE_TARGETS = [-3, -1.5, 0, 1, 2], STATE_PROBE_WM2 = -4.5;
// deposit_size: a district's grade × area (km², Orogen's districts.js) read on a log scale, from SIZE_LO (0) to SIZE_HI (1)
const SIZE_LO = 100, SIZE_HI = 1e6;
const ALL = { flood: true, canal: true, terrace: true, raised: true }, NONE = { flood: false, canal: false, terrace: false, raised: false };

export async function exportWorld(o) {
    const t0 = performance.now(), timings = {}, notes = [];
    let tLap = t0, peakRss = 0;
    const lap = name => {
        const t = performance.now(), rss = process.memoryUsage().rss;
        peakRss = Math.max(peakRss, rss);
        timings[name] = +((t - tLap) / 1000).toFixed(2); tLap = t;
        console.log(`[${((t - t0) / 1000).toFixed(1).padStart(6)} s] ${name}: ${timings[name]} s (rss ${(rss / 2 ** 30).toFixed(2)} GB)`);
    };
    const seed = seedOf(o.seedText);
    // (the planet options: each one left out is Orogen's own, and the export is as before)
    const EARTH_KM = 6371;
    setRadiusKm(o.radiusKm ?? EARTH_KM);
    const planetOpt = {};
    if (o.water != null) planetOpt.waterShare = o.water;       // (the share of the planet under the sea)
    if (o.seaLevelM != null) planetOpt.seaLevelKm = o.seaLevelM / 1000;
    if (o.radiusKm != null) planetOpt.radiusKm = o.radiusKm;
    // (the climate controls, lib/climate-controls.mjs: temperature and rainfall -1..1 or drawn from the seed, as Orogen's
    // greenhouse forcing and precipitation scale; left out, or 0, they are the page's sliders at rest — PAGE_CLIMATE)
    const climate = resolveClimate({ temperature: o.temperature, rainfall: o.rainfall, shape: o.climateShape ?? undefined, seed });
    if (o.greenhouseWm2 != null) climate.greenhouse_wm2 = o.greenhouseWm2;    // (raw settings, for calibration)
    if (o.precipScale != null) climate.precip_scale = o.precipScale;
    o.climate = climate;
    const baseClimate = climate.greenhouse_wm2 === 0 && climate.precip_scale === 1 ? PAGE_CLIMATE : { greenhouseWm2: climate.greenhouse_wm2, precipScale: climate.precip_scale };
    o.climateOptions = baseClimate;
    const climateOptions = o.tiltDeg != null ? { ...baseClimate, tiltDeg: o.tiltDeg } : baseClimate;
    if (climate.drawn) console.log(`export-world: climate drawn from the seed: temperature ${climate.temperature}, rainfall ${climate.rainfall} (Beta ${climate.shape})`);
    if (baseClimate !== PAGE_CLIMATE) console.log(`export-world: climate: temperature ${climate.temperature}, rainfall ${climate.rainfall} → greenhouse ${climate.greenhouse_wm2} W/m2, precipitation x${climate.precip_scale}`);
    console.log(`export-world: seed ${o.seedText}${String(seed) !== o.seedText ? ` (= ${seed})` : ''}, continents ${o.continents}, ${o.time} Myr; ` +
        `history ${o.historyCells} cells, detail ${o.detailCells}, bundle ${o.simCells} → ${o.out}`);

    // ── 1. the history, as the Evolution page builds it (app/history-runner.js: scene 'cycle', ending 'none', start
    // {continentalFraction}, a moment every 10 Myr, its sim mesh from MESH_SEED); the history is causal, so running it to
    // just past the moment gives the page's moment however long the page's own history was ──
    const histMesh = buildSimMesh(o.historyCells, MESH_SEED);
    const scene = TERRAIN_SCENES.find(s => s.id === 'cycle');
    let full = null;
    const lengthMyr = Math.ceil((o.time + 10) / 10) * 10;
    const run = await runHistory({ list: 'terrain', scene, ending: 'none', start: { continentalFraction: o.continents }, lengthMyr, keep: false },
        histMesh, seed, SNAPSHOT_MYR, () => {}, f => { if (Math.abs(f.time - o.time) < 1e-6) full = f; });
    if (!full) throw new Error(`the history has no moment at ${o.time} Myr (it ran to ${run.time} Myr; moments come every ${SNAPSHOT_MYR} Myr)`);
    run.frames.length = 0;
    // (the frame as the page hands it to the finish: the terrain's fields, the geological record, the plates' rotations)
    const frame = Object.fromEntries([...FRAME_FIELDS, ...GEO_FRAME_FIELDS, ...GEOLOGY_READS].map(k => [k, full[k]]));
    frame.plates = full.plates.map(p => p && { quat: p.quat });
    lap(`history (${run.steps} steps to ${run.time} Myr)`);

    // ── 2. the finish ("Add detail"), as the page's finish worker runs it ──
    const pool = await TerrainPool.create(histMesh);
    taps.length = 0;
    const out = await finishPlanet({ frame, simMesh: histMesh, seed, cells: o.detailCells, pool, closePool: true, debug: true, climateOptions,
        planet: planetOpt, driversWidth: driverWidth(PAGE_RASTER_W), onStage: s => process.stdout.write(`${s}… `) });
    process.stdout.write('\n');
    if (taps.length !== 1) throw new Error(`expected the finish to compute its climate once, saw ${taps.length} (the climate tap is not in place?)`);
    const tap = taps[0];
    const finishMs = Object.fromEntries(Object.entries(out.ms).map(([k, v]) => [k, +(v / 1000).toFixed(2)]));
    lap('finish');

    // ── 3. the finished picture (finish-worker.js's finishRaster, at the bundle's raster width) and Orogen's own people
    // counts on it (the People view: living.js livingPeople; the C3 count: people.js landPeople) ──
    const W = o.rasterWidth, H = W >> 1;
    const pic = finishRaster(out.mesh, out.z, out.ocean, W, null, out.lake, out.lakeLevel, out.climate.cell, out.geology, out.farming);
    const ground = gatherGround(pic, out.climate.page);
    if (!ground) notes.push('The sea\'s fish could not be read (no sea climate): gatherers live on fresh water and wild food only.');
    const ref = {
        living_all: livingPeople(pic.farming, pic.climate, ground, ALL), living_none: livingPeople(pic.farming, pic.climate, ground, NONE),
        land_all: landPeople(pic.farming, pic.climate, ALL), land_none: landPeople(pic.farming, pic.climate, NONE),
    };
    lap('picture');

    // ── 4. the bundle's cells: a terrain mesh of sim-cells, each finished cell given to the nearest ──
    const D = out.mesh, nd = D.numCells, z = out.z, ocean = out.ocean, lake = out.lake, cellKm2 = 4 * Math.PI * R_KM * R_KM / nd;
    const S = terrainMesh(o.simCells), N = S.numCells;
    const { lat, lon } = latLonOf(S.xyz, N);
    const { area, bad: badAreas } = voronoiAreasKm2(S);
    const owner = nearestCells(S, D.xyz, nd), mem = membersOf(owner, N);
    // (a bundle cell no finished cell fell in takes the one under its centre)
    const centreD = nearestCells(D, S.xyz, N);
    let empty = 0;
    const memberList = c => {
        const s = mem.offset[c], e = mem.offset[c + 1];
        if (e > s) return mem.list.subarray(s, e);
        empty++; return centreD.subarray(c, c + 1);
    };
    const members = Array.from({ length: N }, (_, c) => memberList(c));
    const isLakeD = d => !ocean[d] && (lake?.[d] === 1 || lake?.[d] === 2);
    const terrain = new Uint8Array(N), lakeFrac = new Float32Array(N), elev = new Float32Array(N), relief = new Float32Array(N), landKm2 = new Float32Array(N);
    for (let c = 0; c < N; c++) {
        const m = members[c];
        let nO = 0, nL = 0, nG = 0, s = 0, s2 = 0, sg = 0, sg2 = 0;
        for (const d of m) {
            const h = z[d] * 1000;
            s += h; s2 += h * h;
            if (ocean[d]) nO++; else if (isLakeD(d)) nL++; else { nG++; sg += h; sg2 += h * h; }
        }
        // (dry land of the cell's own finished cells — none for a cell that only borrowed the one under its centre)
        if (mem.offset[c + 1] > mem.offset[c]) landKm2[c] = area[c] * nG / m.length;   // (the dry share of its finished cells, times its area)
        const k = m.length, best = Math.max(nO, nL, nG), cand = [nO === best, nG === best, nL === best];    // ocean, land, lake
        let t;
        // (codes: 0 ocean, 1 land, 2 lake — cand is indexed by them; a tie goes to the finished cell under the centre)
        if (cand.filter(Boolean).length === 1) t = cand.indexOf(true);
        else { const d0 = centreD[c], own = ocean[d0] ? 0 : isLakeD(d0) ? 2 : 1; t = cand[own] ? own : cand[1] ? 1 : 0; }
        terrain[c] = t; lakeFrac[c] = nL / k;
        elev[c] = t === 1 ? sg / nG : s / k;
        // (land cells: the spread of their dry-land heights only — not the sea floor beside a coast)
        relief[c] = t === 1 ? Math.sqrt(Math.max(0, sg2 / nG - (sg / nG) ** 2)) : Math.sqrt(Math.max(0, s2 / k - (s / k) ** 2));
    }
    const landCells = []; for (let c = 0; c < N; c++) if (terrain[c] === 1) landCells.push(c);
    const L = landCells.length, landRow = new Int32Array(N).fill(-1);
    landCells.forEach((c, r) => { landRow[c] = r; });
    if (empty) notes.push(`${empty} bundle cells had no finished cell nearest them and take the finished cell under their centre.`);
    lap(`cells (${N} cells, ${L} land; ${(nd / N).toFixed(2)} finished cells each)`);

    // ── 5. the months and the land's farming parts, per bundle cell ──
    const M = finishedMonths({ tap, mesh: D, z, ocean, seed });
    const kCheck = compareClimate(M, out.climate.cell, D, ocean);
    const temp = new Float32Array(12 * N), precip = new Float32Array(12 * N), windU = new Float32Array(12 * N), windV = new Float32Array(12 * N);
    const iceShare = new Float32Array(N), EF = KOPPEN_CLASSES.findIndex(k => k.code === 'EF');
    const koppen = new Uint8Array(N), soil = new Float32Array(N), flood = new Float32Array(N), canal = new Float32Array(N), wetland = new Float32Array(N),
        pasture = new Float32Array(N), slope = new Float32Array(N), rock = new Uint8Array(N);
    const F = out.farming, rockD = out.geology?.rock ?? null;
    if (!rockD) notes.push('The finish made no geology (no geological record in the frame): rock is 0 everywhere and resource is left out.');
    const G = tap.grid, Gs = G.size, gamma = CORE_DEFAULTS.lapseRateCPerKm, circ = tap.stages?.circulation;
    const Tsl = new Float32Array(12 * Gs);
    for (let g = 0; g < Gs; g++) {
        const h = tap.surface.meanLandKm[g], href = h === h ? Math.max(0, h) : 0;
        for (let m = 0; m < 12; m++) Tsl[m * Gs + g] = tap.months.T[m * Gs + g] + gamma * href;
    }
    const bi = new Int32Array(4), bw = new Float64Array(4), kopCount = new Float64Array(KOPPEN_CLASSES.length), rockCount = new Float64Array(ROCK_INFO.length);
    const readGrid = (f, off) => { let s = 0, w = 0; for (let j = 0; j < 4; j++) { const v = f[off + bi[j]]; if (v === v) { s += bw[j] * v; w += bw[j]; } } return w > 0 ? s / w : NaN; };
    for (let c = 0; c < N; c++) {
        corners(G, lat[c], lon[c], bi, bw);
        // (the circulation's u, v are already the surface wind: climate/circulation.js applies its surface share itself)
        if (circ) for (let m = 0; m < 12; m++) { windU[m * N + c] = readGrid(circ.u, m * Gs); windV[m * N + c] = readGrid(circ.v, m * Gs); }
        const m0 = members[c];
        let k = 0;
        kopCount.fill(0); rockCount.fill(0);
        let so = 0, fl = 0, ca = 0, we = 0, pa = 0, sl = 0;
        for (const d of m0) {
            if (ocean[d]) continue;
            const q = M.row[d];
            if (q >= 0 && terrain[c] !== 0) for (let m = 0; m < 12; m++) { temp[m * N + c] += M.T12[12 * q + m]; precip[m * N + c] += M.P12[12 * q + m]; }
            k++;
            kopCount[out.climate.cell.koppen[d]]++;
            if (rockD) rockCount[rockD[d]]++;
            so += F.soil[d]; fl += F.flood[d]; ca += F.canal[d]; we += F.wetland[d]; pa += F.pasture[d]; sl += F.slope[d];
        }
        if (terrain[c] === 0 || k === 0) {
            // (the sea, or no land part: the grid's months at sea level, as the climate reduces them)
            for (let m = 0; m < 12; m++) { temp[m * N + c] = readGrid(Tsl, m * Gs); precip[m * N + c] = readGrid(tap.months.P, m * Gs); }
            continue;
        }
        for (let m = 0; m < 12; m++) { temp[m * N + c] /= k; precip[m * N + c] /= k; }
        koppen[c] = argmax(kopCount, 1);
        iceShare[c] = EF >= 0 ? kopCount[EF] / k : 0;
        rock[c] = rockD ? argmax(rockCount, 1) : 0;
        soil[c] = so / k / 255; flood[c] = fl / k / 255; canal[c] = ca / k / 255; wetland[c] = we / k / 255; pasture[c] = pa / k / 255; slope[c] = 2 * sl / k;
    }
    if (!circ) notes.push('wind_u, wind_v left out: the climate returned no circulation.');
    // (the check: each non-sea cell's months against the finish's own annual means of its finished cells)
    const annual = { cells: 0, max_abs_t_c: 0, max_abs_p_mm: 0, land_mean_t_bundle: 0, land_mean_t_orogen: 0, land_mean_p_bundle: 0, land_mean_p_orogen: 0 };
    {
        let aw = 0, tb = 0, to = 0, pb = 0, po = 0, dl = 0, tod = 0, pod = 0;
        for (let c = 0; c < N; c++) {
            if (terrain[c] === 0) continue;
            let k = 0, t = 0, p = 0;
            for (const d of members[c]) if (!ocean[d]) { k++; t += out.climate.cell.tAnnual[d]; p += out.climate.cell.pAnnual[d]; }
            if (!k) continue;
            let tm = 0, pm = 0; for (let m = 0; m < 12; m++) { tm += temp[m * N + c] / 12; pm += precip[m * N + c]; }
            annual.cells++;
            annual.max_abs_t_c = Math.max(annual.max_abs_t_c, Math.abs(tm - t / k)); annual.max_abs_p_mm = Math.max(annual.max_abs_p_mm, Math.abs(pm - p / k));
            aw += area[c]; tb += area[c] * tm; pb += area[c] * pm;
        }
        for (let d = 0; d < nd; d++) if (!ocean[d]) { dl++; tod += out.climate.cell.tAnnual[d]; pod += out.climate.cell.pAnnual[d]; }
        annual.land_mean_t_bundle = +(tb / aw).toFixed(3); annual.land_mean_p_bundle = +(pb / aw).toFixed(1);
        annual.land_mean_t_orogen = +(tod / dl).toFixed(3); annual.land_mean_p_orogen = +(pod / dl).toFixed(1);
        annual.max_abs_t_c = +annual.max_abs_t_c.toExponential(2); annual.max_abs_p_mm = +annual.max_abs_p_mm.toExponential(2);
    }
    lap('climate and farming parts');

    // ── 5b. the climate states: the finish's climate again, on the same surface, under a colder or warmer energy balance
    // (climate/temperature.js greenhouseWm2, the pages' Greenhouse); each land row's year mean and rain, as temp_c above ──
    let states = null;
    if (o.climateStates) {
        const tA = new Float32Array(nd), pA = new Float32Array(nd), landD = new Uint8Array(nd);
        for (let d = 0; d < nd; d++) landD[d] = ocean[d] ? 0 : 1;
        const gridMean = r => {          // (the year's global mean of the grid's months, by area)
            const g = r.grid, G0 = g.size, h = g.h, w = g.w;
            let s = 0, a = 0;
            for (let y = 0; y < h; y++) {
                const wt = Math.cos((90 - (y + 0.5) * 180 / h) * Math.PI / 180);
                for (let x = 0; x < w; x++) { let t = 0; for (let m = 0; m < 12; m++) t += r.months.T[m * G0 + y * w + x]; s += wt * t / 12; a += wt; }
            }
            return s / a;
        };
        const rowsOf = (Tq, Pq) => {     // (per finished cell → per land row: the mean over its land parts, as temp_c)
            const T = new Float32Array(L), Pr = new Float32Array(L);
            for (let r = 0; r < L; r++) {
                let k = 0, t = 0, pp = 0;
                for (const d of members[landCells[r]]) if (!ocean[d]) { t += Tq[d]; pp += Pq[d]; k++; }
                if (k) { T[r] = t / k; Pr[r] = pp / k; }
            }
            return { T, P: Pr };
        };
        const base0 = gridMean(tap), baseG = tap.tapOptions.greenhouseWm2 ?? 0;
        const run = g => {
            const r = realPlanetClimate(tap.tapInput, { ...tap.tapOptions, greenhouseWm2: baseG + g });
            const dT = gridMean(r) - base0;
            cellClimate({ ...r, cell: { lat: tap.cell.lat, lon: tap.cell.lon } }, D.xyz, z, landD, {}, (d, T12, P12) => {
                let t = 0, pp = 0; for (let m = 0; m < 12; m++) { t += T12[m]; pp += P12[m]; }
                tA[d] = t / 12; pA[d] = pp;
            });
            return { dT, ...rowsOf(tA, pA) };
        };
        // the base: the finish's own months (M), so state 0 is temp_c's year exactly
        for (let q = 0; q < M.rows; q++) { const d = M.idx[q]; let t = 0, pp = 0; for (let m = 0; m < 12; m++) { t += M.T12[12 * q + m]; pp += M.P12[12 * q + m]; } tA[d] = t / 12; pA[d] = pp; }
        const list = [{ dT: 0, g: 0, ...rowsOf(tA, pA) }];
        const probe = run(STATE_PROBE_WM2), perW = probe.dT / STATE_PROBE_WM2;
        if (!(perW > 0)) throw new Error(`the climate does not warm with the greenhouse forcing (${probe.dT} °C at ${STATE_PROBE_WM2} W/m2)`);
        for (const target of STATE_TARGETS) {
            if (target === 0) continue;
            const g = target / perW;
            list.push({ g, ...(Math.abs(g - STATE_PROBE_WM2) < 0.5 ? probe : run(g)) });
        }
        list.sort((a, b) => a.dT - b.dT);
        const K = list.length, tS = new Float32Array(K * L), pS = new Float32Array(K * L), dTs = new Float32Array(K);
        list.forEach((st, k) => { tS.set(st.T, k * L); pS.set(st.P, k * L); dTs[k] = st.dT; });
        states = { K, temp: tS, rain: pS, dt: dTs, forcing: list.map(st => +st.g.toFixed(3)), perW: +perW.toFixed(4) };
        lap(`climate states (${K}: ${[...dTs].map(v => v.toFixed(2)).join(', ')} °C)`);
    }

    // ── 6. the food: people per km² for each climate case and technique mask (food.mjs) ──
    // (rows: the land cells, then the sea and lake cells with land in them — their people are given to a land neighbour)
    const donors = [];
    for (let c = 0; c < N; c++) if (terrain[c] !== 1 && mem.offset[c + 1] > mem.offset[c]) {
        let any = false; for (const d of members[c]) if (!ocean[d]) { any = true; break; }
        if (any) donors.push(c);
    }
    const RW = L + donors.length, rowOf = Int32Array.from(landRow);
    donors.forEach((c, i) => { rowOf[c] = L + i; });
    const toRow = new Int32Array(nd);
    for (let d = 0; d < nd; d++) toRow[d] = rowOf[owner[d]];
    // (a bundle cell that took the finished cell under its centre — no members of its own — reads its source's capacity)
    const extra = [];
    for (let c = 0; c < N; c++) if (mem.offset[c + 1] === mem.offset[c] && landRow[c] >= 0) extra.push([centreD[c], landRow[c]]);
    const food = capacities({ mesh: D, ocean, farming: F, koppen: out.climate.cell.koppen, lat: tap.cell.lat, lon: tap.cell.lon, months: M, ground, cases: CASES, base: BASE, toRow, L: RW, cellKm2,
        onCase: ci => process.stdout.write(`case ${ci + 1}/${CASES.length} `) });
    process.stdout.write('\n');
    if (extra.length) notes.push(`${extra.length} land cells with no finished cell of their own read the capacity of the land cell owning the finished cell under their centre.`);
    // (people per km² of the cell's area: its finished cells' people (each cellKm2) over its Voronoi area)
    const C = CASES.length, capacity = new Float32Array(C * 16 * L);
    for (let i = 0; i < C * 16; i++) for (let r = 0; r < L; r++) capacity[i * L + r] = food.sum[i * RW + r] * cellKm2 / area[landCells[r]];
    // (wild food and fish, base case, apart from the way of life the land is given: people per km2 of the cell's whole area, as capacity)
    const wildFood = new Float32Array(L), fishFood = new Float32Array(L);
    for (let r = 0; r < L; r++) { wildFood[r] = food.wildSum[r] * cellKm2 / area[landCells[r]]; fishFood[r] = food.fishSum[r] * cellKm2 / area[landCells[r]]; }
    const staple = new Uint8Array(L), lifestyle = new Uint8Array(L);
    for (let r = 0; r < L; r++) {
        let bs = 0, bv = 0; for (let s = 1; s < STAPLES.length; s++) if (food.stapleP[s * RW + r] > bv) { bv = food.stapleP[s * RW + r]; bs = s; }
        staple[r] = bs;
        let bl = 0, lv = 0; for (let s = 1; s < LIFESTYLES.length; s++) if (food.lifeP[s * RW + r] > lv) { lv = food.lifeP[s * RW + r]; bl = s; }
        lifestyle[r] = bl;
    }
    if (extra.length) fillEmptyCapacity(extra, capacity, staple, lifestyle, C, L, owner, landRow);
    for (const [d, r] of extra) { const src = landRow[owner[d]]; wildFood[r] = src >= 0 ? wildFood[src] : 0; fishFood[r] = src >= 0 ? fishFood[src] : 0; }
    // (the land in sea and lake cells: its people, every case and mask, to the land neighbour sharing the longest edge)
    const donated = { cells: donors.length, to_land: 0, dropped_cells: 0, people_moved_base_all: 0, people_dropped_base_all: 0 };
    for (let i = 0; i < donors.length; i++) {
        const c = donors[i], rd = L + i;
        let best = -1, bl = 0;
        for (let k = S.adjOffset[c]; k < S.adjOffset[c + 1]; k++) {
            const nb = S.adjList[k];
            if (terrain[nb] !== 1) continue;
            const len = sharedEdgeKm(S, c, k - S.adjOffset[c]);
            if (len > bl || best < 0) { bl = len; best = nb; }
        }
        const pb = food.sum[(BASE * 16 + 15) * RW + rd] * cellKm2;
        if (best < 0) { donated.dropped_cells++; donated.people_dropped_base_all += pb; continue; }
        donated.to_land++; donated.people_moved_base_all += pb;
        const r = landRow[best];
        for (let j = 0; j < C * 16; j++) capacity[j * L + r] += food.sum[j * RW + rd] * cellKm2 / area[best];
        wildFood[r] += food.wildSum[rd] * cellKm2 / area[best]; fishFood[r] += food.fishSum[rd] * cellKm2 / area[best];
    }
    donated.people_moved_base_all = Math.round(donated.people_moved_base_all); donated.people_dropped_base_all = Math.round(donated.people_dropped_base_all);
    lap('food capacity');

    // ── 7. rivers: the finish's polylines, and each bundle cell's biggest river and where it goes ──
    const Rv = out.rivers, P = Rv.lat.length, K = Rv.start.length;
    const riverStart = new Int32Array(K + 1); riverStart.set(Rv.start); riverStart[K] = P;
    const riverQ = new Float32Array(N), riverTo = new Int32Array(N).fill(-1), riverSea = new Uint8Array(N);
    const tree = reachTree(Rv, riverStart, K);
    const rv = riversOf(S, Rv, riverStart, K, P, terrain, riverQ, riverTo, riverSea, D, ocean, tree);
    const riverEnd = new Uint8Array(N), coastFlag = new Uint8Array(N);
    for (let c = 0; c < N; c++) {
        if (riverQ[c] > 0 && riverTo[c] < 0) riverEnd[c] = riverSea[c] ? 1 : 2;
        if (terrain[c] !== 1) continue;
        for (let k = S.adjOffset[c]; k < S.adjOffset[c + 1]; k++) { const nb = S.adjList[k]; if (terrain[nb] === 0) coastFlag[c] = 1; else if (coastFlag[c] === 0 && (terrain[nb] === 2 || lakeFrac[nb] > 0.3)) coastFlag[c] = 2; }
    }
    // (the sea beside each land row: the depth of its shallowest sea neighbour, m — the shelf a delta would build on and a
    // falling sea would bare; 0 where it has none)
    const shelfDepth = new Float32Array(L);
    for (let r = 0; r < L; r++) {
        const c = landCells[r];
        let best = Infinity;
        for (let j = S.adjOffset[c]; j < S.adjOffset[c + 1]; j++) { const nb = S.adjList[j]; if (terrain[nb] === 0) best = Math.min(best, Math.max(0, -elev[nb])); }
        shelfDepth[r] = best < Infinity ? best : 0;
    }
    rv.largest_200 = checkLargestRivers({ S, D, Rv, riverStart, K, ocean, lake, terrain, lakeFrac, riverTo, riverSea, tree });
    lap(`rivers (${K} reaches, ${P} points)`);

    // ── 8. plate boundaries, volcanoes and hotspots at the moment, read through the finish's record cells ──
    const rec = out.geology?.rec ?? nearestCells(histMesh, D.xyz, nd);
    if (!out.geology?.rec) notes.push('No record cells from the finish: boundaries and volcanoes read the nearest history cell, unwarped.');
    const { volcano: volcW, count: volcCount } = volcanoOfFrame(full, histMesh);
    const boundary = new Uint8Array(N), volcano = new Float32Array(N), bCount = new Float64Array(BOUNDARY_LEGEND.length);
    for (let c = 0; c < N; c++) {
        const m = members[c];
        bCount.fill(0);
        let v = 0;
        for (const d of m) { const w = rec[d]; bCount[full.boundary[w]]++; v += volcW[w]; }
        boundary[c] = argmax(bCount, 0);
        volcano[c] = v / m.length >= VOLCANO.floor ? v / m.length : 0;
    }
    const hotspots = hotspotsOfFrame(full);
    lap('tectonics');

    // ── 9. deposits: each metal's richness (geology/deposits.js METALS rows), the richest grid cell in each bundle cell ──
    let resource = null;
    const Dp = out.geology?.deposits;
    if (Dp) {
        const SYS = DEPOSITS.length, R = METALS.length, Kd = Dp.cells.length;
        resource = new Float32Array(R * N);
        const gi = new Int32Array(Dp.w * Dp.h).fill(-1), u = [0, 0, 0];
        for (let j = 0; j < Kd; j++) {
            const g = Dp.cells[j]; gi[g] = j;
            const y = Math.floor(g / Dp.w), x = g % Dp.w;
            unitOf(90 - (y + 0.5) * Dp.step, (x + 0.5) * Dp.step - 180, u);
            const c = S.index.nearest(u[0], u[1], u[2]);
            for (let i = 0; i < R; i++) { const v = Dp.data[(SYS + i) * Kd + j] / 255; if (v > resource[i * N + c]) resource[i * N + c] = v; }
        }
        for (let c = 0; c < N; c++) {
            const x = Math.min(Dp.w - 1, Math.floor((lon[c] + 180) / Dp.step)), y = Math.min(Dp.h - 1, Math.max(0, Math.floor((90 - lat[c]) / Dp.step))), j = gi[y * Dp.w + x];
            if (j >= 0) for (let i = 0; i < R; i++) { const v = Dp.data[(SYS + i) * Kd + j] / 255; if (v > resource[i * N + c]) resource[i * N + c] = v; }
        }
    } else notes.push('resource left out: the finish made no deposits.');
    lap('deposits');

    // ── 9b. gems, building stone and each ore at its reach (geology/ages.js: the Ages view's maps, per bundle cell), and
    // the host rock's age and burial, read through the finish's record cells ──
    const gemNames = [], stoneNames = [], reachNames = [];
    let gem = null, stone = null, reach = null;
    if (Dp) {
        const Kd = Dp.cells.length, toCell = new Int32Array(Kd), gi2 = new Int32Array(Dp.w * Dp.h).fill(-1), centreJ = new Int32Array(N).fill(-1), u2 = [0, 0, 0];
        for (let j = 0; j < Kd; j++) {
            const g = Dp.cells[j]; gi2[g] = j;
            unitOf(90 - (Math.floor(g / Dp.w) + 0.5) * Dp.step, ((g % Dp.w) + 0.5) * Dp.step - 180, u2);
            toCell[j] = S.index.nearest(u2[0], u2[1], u2[2]);
        }
        for (let c = 0; c < N; c++) {
            const x = Math.min(Dp.w - 1, Math.floor((lon[c] + 180) / Dp.step)), y = Math.min(Dp.h - 1, Math.max(0, Math.floor((90 - lat[c]) / Dp.step)));
            centreJ[c] = gi2[y * Dp.w + x];
        }
        // (each resource's field, the richest grid cell in each bundle cell, as the metals above)
        const stack = list => {
            const o = new Float32Array(list.length * N);
            list.forEach(([, res], i) => {
                const f = resourceField(Dp, res), b = i * N;
                for (let j = 0; j < Kd; j++) { const c = toCell[j]; if (f[j] > o[b + c]) o[b + c] = f[j]; }
                for (let c = 0; c < N; c++) { const j = centreJ[c]; if (j >= 0 && f[j] > o[b + c]) o[b + c] = f[j]; }
            });
            return o;
        };
        const age = id => AGES.find(a => a.id === id) ?? (() => { throw new Error(`Orogen has no age '${id}'`); })();
        const pick = (ageId, id) => age(ageId).resources.find(r => r.id === id) ?? (() => { throw new Error(`Orogen's ${ageId} age has no '${id}'`); })();
        const GEMS = age('gems').resources.map(r => [r.name, r]), STONES = age('building').resources.map(r => [r.name, r]);
        // (the same ore through the reach of each age: the surface only, pits and shafts, a kilometre down — the cut-offs are Orogen's)
        const REACH = [['Flint and chert', pick('stone', 'flint')], ['Obsidian', pick('stone', 'obsidian')], ['Agate', pick('stone', 'agate')], ['Salt', pick('stone', 'salt')],
            ['Bitumen', pick('stone', 'bitumen')], ['Copper (surface)', pick('copper', 'copper')], ['Gold (surface)', pick('copper', 'gold')], ['Silver (surface)', pick('copper', 'silver')],
            ['Copper (shaft)', pick('bronze', 'copper')], ['Tin (shaft)', pick('bronze', 'tin')], ['Gold (shaft)', pick('bronze', 'gold')], ['Lead and silver (shaft)', pick('bronze', 'leadSilver')],
            ['Iron (iron age)', pick('iron', 'iron')], ['Coal (outcrop)', pick('fuel', 'coal')], ['Peat', pick('fuel', 'peat')]];
        gem = stack(GEMS); stone = stack(STONES); reach = stack(REACH);
        gemNames.push(...GEMS.map(x => x[0])); stoneNames.push(...STONES.map(x => x[0])); reachNames.push(...REACH.map(x => x[0]));
    } else notes.push('gem, stone and resource_reach left out: the finish made no deposits.');
    const coverKm = new Float32Array(N), exhumKm = new Float32Array(N), rockAge = new Int16Array(N);
    if (full.coverKm && full.exhumKm) {
        for (let c = 0; c < N; c++) {
            if (terrain[c] === 0) continue;
            let k = 0, cv = 0, ex = 0, ag = 0;
            for (const d of members[c]) {
                if (ocean[d]) continue;
                const w = rec[d], cw = decodeCoverKm(full.coverKm[w]);
                let a = cw > 0.15 ? decodeAge(full.coverMaxAge[w]) : full.oroType[w] ? full.time - full.oroLast[w] : full.time - full.formedAt[w];
                if (!Number.isFinite(a)) a = 0;
                cv += cw; ex += decodeExhumKm(full.exhumKm[w]); ag += Math.min(32000, Math.max(0, a)); k++;
            }
            if (k) { coverKm[c] = cv / k; exhumKm[c] = ex / k; rockAge[c] = Math.round(ag / k); }
        }
    } else notes.push('cover_km, exhum_km and rock_age_myr are 0: the frame holds no geological record.');
    lap('gems, stone, reach and host rock');

    // ── 9c. deposit size: Orogen's districts (geology/districts.js findDistricts — a field's ground connected at moderate
    // or better, split around its peaks; its score the grade × area summed, km²), each metal's; a land row takes the
    // biggest district score among its grid cells, read on a log scale from SIZE_LO km² (0) to SIZE_HI km² (1) ──
    let depositSize = null, districtCount = 0;
    if (Dp) {
        const SYS = DEPOSITS.length, Kd = Dp.cells.length, best = new Float64Array(Kd), aScale = (R_KM / EARTH_KM) ** 2;
        for (let i = 0; i < METALS.length; i++) {
            const field = Dp.data.subarray((SYS + i) * Kd, (SYS + i + 1) * Kd);
            for (const dd of findDistricts(Dp, field, { bytes: true })) { districtCount++; for (const j of dd.cells) if (dd.score * aScale > best[j]) best[j] = dd.score * aScale; }
        }
        const gi3 = new Int32Array(Dp.w * Dp.h).fill(-1), u3 = [0, 0, 0], cellBest = new Float64Array(N);
        for (let j = 0; j < Kd; j++) {
            const g = Dp.cells[j]; gi3[g] = j;
            unitOf(90 - (Math.floor(g / Dp.w) + 0.5) * Dp.step, ((g % Dp.w) + 0.5) * Dp.step - 180, u3);
            const c = S.index.nearest(u3[0], u3[1], u3[2]);
            if (best[j] > cellBest[c]) cellBest[c] = best[j];
        }
        depositSize = new Float32Array(L);
        const lo = Math.log10(SIZE_LO), span = Math.log10(SIZE_HI) - lo;
        for (let r = 0; r < L; r++) {
            const c = landCells[r];
            let v = cellBest[c];
            const x = Math.min(Dp.w - 1, Math.floor((lon[c] + 180) / Dp.step)), y = Math.min(Dp.h - 1, Math.max(0, Math.floor((90 - lat[c]) / Dp.step))), j = gi3[y * Dp.w + x];
            if (j >= 0 && best[j] > v) v = best[j];
            depositSize[r] = v > 0 ? Math.min(1, Math.max(0, (Math.log10(v) - lo) / span)) : 0;
        }
        lap(`deposit size (${districtCount} districts)`);
    }

    // ── 10. the rasters ──
    const rasterCell = new Int32Array(W * H), rasterWater = new Uint8Array(W * H);
    for (let py = 0; py < H; py++) {
        const la = (0.5 - (py + 0.5) / H) * Math.PI, cl = Math.cos(la), sl = Math.sin(la);
        for (let px = 0; px < W; px++) {
            const lo = ((px + 0.5) / W - 0.5) * 2 * Math.PI, i = py * W + px;
            rasterCell[i] = S.index.nearest(cl * Math.cos(lo), cl * Math.sin(lo), sl);
            rasterWater[i] = pic.ocean[i] ? 1 : (pic.water[i] === 1 || pic.water[i] === 2) ? 2 : 0;
        }
    }
    lap('rasters');

    // ── 11. the files ──
    const arrays = {};
    const put = (key, data, dtype, shape, unit, description) => { arrays[key] = { data, dtype, shape, unit, description }; };
    put('xyz', S.xyz.length === 3 * N ? Float32Array.from(S.xyz) : S.xyz.slice(0, 3 * N), 'float32', [N, 3], '', 'cell centre, unit vector, z-up');
    put('lat', lat, 'float32', [N], 'deg', 'latitude'); put('lon', lon, 'float32', [N], 'deg', 'longitude');
    put('area_km2', area, 'float32', [N], 'km2', `Voronoi cell area on a sphere of radius ${R_KM} km`);
    put('neighbor_offsets', Int32Array.from(S.adjOffset), 'int32', [N + 1], '', 'CSR start of each cell\'s neighbours (ring order)');
    put('neighbor_index', Int32Array.from(S.adjList), 'int32', [S.adjList.length], '', 'neighbour cell numbers');
    put('terrain', terrain, 'uint8', [N], '', '0 ocean, 1 land, 2 mostly lake: the largest share of its finished cells (ties: the one under its centre)');
    put('land_cells', Int32Array.from(landCells), 'int32', [L], '', 'cell numbers with terrain 1');
    put('elevation_m', elev, 'float32', [N], 'm', 'mean finished height; land cells: mean of their dry-land parts');
    put('relief_m', relief, 'float32', [N], 'm', 'standard deviation of finished heights inside the cell');
    put('lake_fraction', lakeFrac, 'float32', [N], '', 'share of the cell under fresh or salt lake water');
    put('land_km2', landKm2, 'float32', [N], 'km2', 'dry land in the cell (no sea, no lake water): area_km2 x the dry share of its finished cells');
    put('river_q', riverQ, 'float32', [N], 'm3/s', 'largest river discharge in the cell (land cells); 0 for none');
    put('river_to', riverTo, 'int32', [N], '', 'downstream neighbour of that river, or -1');
    put('temp_c', temp, 'float32', [12, N], 'degC', 'monthly mean air temperature (land: mean of its land parts at their height; sea: sea level)');
    put('precip_mm', precip, 'float32', [12, N], 'mm', 'monthly precipitation');
    if (circ) {
        put('wind_u', windU, 'float32', [12, N], 'm/s', 'surface wind, eastward (climate/circulation.js: already at the surface)');
        put('wind_v', windV, 'float32', [12, N], 'm/s', 'surface wind, northward');
    }
    put('koppen', koppen, 'uint8', [N], '', 'Koppen class of most of its land (legend koppen)');
    put('soil', soil, 'float32', [N], '', 'soil fertility on flat ground 0-1 (farming.js soil)');
    put('flood', flood, 'float32', [N], '', 'flood farming water 0-1');
    put('canal', canal, 'float32', [N], '', 'canal water 0-1');
    put('wetland', wetland, 'float32', [N], '', 'waterlogged share 0-1');
    put('pasture', pasture, 'float32', [N], '', 'pasture 0-1');
    put('slope_m_per_km', slope, 'float32', [N], 'm/km', 'ground slope');
    put('rock', rock, 'uint8', [N], '', 'surface rock of most of its land (legend rock)');
    put('boundary', boundary, 'uint8', [N], '', 'plate boundary class at the moment (legend boundary)');
    put('volcano', volcano, 'float32', [N], '', 'volcanic activity index 0-1 (see notes)');
    if (gem) {
        put('gem', gem, 'float32', [gemNames.length, N], '', 'gem richness 0-1 per Orogen gem (legend gem), geology/ages.js resourceField');
        put('stone', stone, 'float32', [stoneNames.length, N], '', 'building stone richness 0-1 (legend stone), geology/ages.js resourceField');
        put('resource_reach', reach, 'float32', [reachNames.length, N], '', 'ore richness 0-1 as each age could reach it (legend resource_reach)');
    }
    put('rock_age_myr', rockAge, 'int16', [N], 'Myr', 'rough age of the host rock: the cover\'s age under sediment, else since the last orogeny, else since the crust formed');
    put('cover_km', coverKm, 'float32', [N], 'km', 'sediment cover over the basement');
    put('exhum_km', exhumKm, 'float32', [N], 'km', 'depth the ground has been worn since its rocks were at depth');
    put('wild_food', wildFood, 'float32', [L], 'people/km2', 'what gatherers could live on from wild plants and game (base case), per km2 of the cell\'s area; apart from the way of life chosen');
    put('fish_food', fishFood, 'float32', [L], 'people/km2', 'what gatherers could live on from fish (sea and fresh water), base case');
    put('river_end', riverEnd, 'uint8', [N], '', '0 no river end here, 1 a river mouth at the sea, 2 a river ending in a lake or inland');
    put('coast', coastFlag, 'uint8', [N], '', 'land cell: 1 next to the open sea, 2 next to a lake only, 0 neither');
    put('ice_share', iceShare, 'float32', [N], '', 'share of the cell\'s land that is ice cap (Koppen EF)');
    if (resource) put('resource', resource, 'float32', [METALS.length, N], '', 'richest deposit per metal 0-1 (legend resource)');
    put('capacity', capacity, 'float32', [C, 16, L], 'people/km2', 'pre-industrial people per km2 of the cell\'s whole area (ocean parts feed none)');
    put('staple', staple, 'uint8', [L], '', 'staple feeding the most people, base case, all techniques');
    put('lifestyle', lifestyle, 'uint8', [L], '', 'way of life feeding the most people, base case, all techniques');
    put('raster_cell', rasterCell, 'int32', [H, W], '', 'nearest cell of each pixel');
    put('raster_elevation_m', pic.heightM, 'int16', [H, W], 'm', 'finished height');
    put('raster_water', rasterWater, 'uint8', [H, W], '', '0 land, 1 ocean, 2 lake');
    if (states) {
        put('temp_states', states.temp, 'float32', [states.K, L], 'degC', 'year mean air temperature of each land row in each climate state (state_dt), as temp_c\'s year');
        put('rain_states', states.rain, 'float32', [states.K, L], 'mm', 'year rain of each land row in each climate state, as precip_mm\'s year');
        put('state_dt', states.dt, 'float32', [states.K], 'degC', 'global mean temperature anomaly of each climate state (0: the bundle\'s own climate)');
    }
    if (depositSize) put('deposit_size', depositSize, 'float32', [L], '', `relative tonnage 0-1: the biggest Orogen deposit district (grade x km2) reaching the row, log scale ${SIZE_LO} to ${SIZE_HI}`);
    put('shelf_depth_m', shelfDepth, 'float32', [L], 'm', 'depth of the shallowest sea cell next to the land row (its mean floor); 0 where none');
    put('river_start', riverStart, 'int32', [K + 1], '', 'start of each river polyline');
    put('river_lat', Rv.lat, 'float32', [P], 'deg', 'polyline points, downstream');
    put('river_lon', Rv.lon, 'float32', [P], 'deg', '');
    put('river_flow', Rv.q, 'float32', [P], 'm3/s', 'discharge at each point');

    // the people the bundle holds, against Orogen's own counts
    let histAll = 0, histNone = 0, histLand = 0;
    for (let r = 0; r < L; r++) { const a = area[landCells[r]]; histAll += a * capacity[(BASE * 16 + 15) * L + r]; histNone += a * capacity[(BASE * 16) * L + r]; histLand += a; }
    let detailLand = 0; for (let d = 0; d < nd; d++) if (!ocean[d]) detailLand += cellKm2;
    const reference = {
        orogen_living_people_all_techniques: Math.round(ref.living_all.people), orogen_living_people_no_techniques: Math.round(ref.living_none.people),
        orogen_land_people_all_techniques: Math.round(ref.land_all.people), orogen_land_people_no_techniques: Math.round(ref.land_none.people),
        orogen_land_km2: Math.round(ref.living_all.land), orogen_people_by_lifestyle_all: ref.living_all.byLife.map(Math.round),
        finished_cells_people_all_techniques: Math.round(food.totals[15]), finished_cells_people_no_techniques: Math.round(food.totals[0]),
        finished_cells_people_by_lifestyle_all: [...food.byLife].map(Math.round), finished_land_km2: Math.round(detailLand),
        land_in_sea_and_lake_cells_given_to_land: donated,
        bundle_people_all_techniques: Math.round(histAll), bundle_people_no_techniques: Math.round(histNone), bundle_land_km2: Math.round(histLand),
        base_farm_climate_bytes_differing: food.farmCheck.differing, base_farm_climate_bytes: food.farmCheck.bytes,
        climate_recomputed_vs_finish: kCheck, bundle_months_vs_finish_annual: annual, rivers: rv, volcano_sources_history_cells: volcCount, voronoi_cells_without_area: badAreas,
    };
    notes.push(
        `History: app/history-runner.js runHistory as the Evolution page builds it (scene 'cycle', ending 'none', start {continentalFraction: ${o.continents}}, a moment every ${SNAPSHOT_MYR} Myr, sim mesh seed ${MESH_SEED}), run to ${lengthMyr} Myr and the ${o.time} Myr moment kept; the history is causal, so this is the page's moment for ?seed=${o.seedText}&cont=${Math.round(o.continents * 100)}&sim=${o.historyCells}. The page runs it in a worker with helper threads (simulateAsync); Orogen states that gives the same history.`,
        `Finish: finish.js finishPlanet at ${o.detailCells} cells with the page's default climate (Greenhouse 0, Precipitation 0) and drivers width ${driverWidth(PAGE_RASTER_W)} (the desktop page's 4096-px picture); the raster here is ${W} px wide.`,
        'Cells: an Orogen terrain mesh (TERRAIN_MESH_SEED) of the sim-cells size; each finished cell belongs to the nearest cell. Shares, means and modes are over those finished cells, which have equal areas.',
        'Monthly climate: climate/core.js cellClimate on the finished surface from the finish\'s own grid climate (captured from its planetClimate call), exactly as finish.js\'s final climate. temp_c and precip_mm are the climate\'s own months (as its annual means and Koppen classes); the farming reads them at full height (COVER.fullLapse) with rain scaled toward the cover\'s regional rain, as the finish does. Sea cells take the 1-degree grid at sea level.',
        'Climate cases: each land cell\'s months as the farming reads them, temperature + dT and every month\'s rain x p_scale; then finish-cover.js landCover and farming.js addFarmClimate again (growing season, harvests, pasture). Soil, slope, wetland, flood and canal water, rivers, lakes and the sea\'s fish are held at the base finish.',
        'Capacity: living.js livingPlace per finished cell (farmPlace + gatherAt; farming, herding or gathering, whichever the People view picks) with each technique mask, Ice cap (EF) 0; summed over a cell\'s finished cells (each its own area) and divided by the cell\'s area, so capacity x area_km2 is the cell\'s people. The land inside sea- and lake-majority cells is not lost: its people (every case and mask) are added to the land neighbour sharing the longest edge with it (dropped only where no land cell touches it; see orogen_reference.land_in_sea_and_lake_cells_given_to_land). Adding a technique can lower a cell\'s capacity: Orogen\'s rule (watered land is farmed, not grazed; a way of life can switch). The People view samples its picture instead (~0.25 degree); finished_cells_people_* in orogen_reference is the same sum over finished cells.',
        `Volcano: an index of ours from the history's frame (lib/tectonics.mjs): recent plume eruptions (volcType LIP/TRACK, e^(-age/${VOLCANO.plumeMyr} Myr)), live hotspots within ${VOLCANO.hotspotKm} km, live arc/Andean belts (oroLast within ${VOLCANO.arcActiveMyr} Myr; the front ${VOLCANO.arcFront}, behind ${VOLCANO.arcBehind}), active rifts ${VOLCANO.rift}, mid-ocean and other diverging ridges ${VOLCANO.ridge}; read through the finish's record cells and averaged; cell values below ${VOLCANO.floor} set to 0. Not Orogen's own volcano list (terrain/volcanoes.js places cones per crust cell and is not returned).`,
        'Boundary: the frame\'s BoundaryKind of the history cell each finished cell records (finish geology rec: the terrain\'s warped reading), the commonest in the cell. History cells are much coarser than the bundle\'s, so a boundary is a band about one history cell wide.',
        'Rivers: every reach of the finish\'s polylines (at least FINISH.riverMinM3s) is walked through each cell it crosses; river_q is the largest discharge crossing or in the cell. river_to belongs to the river carrying the most water in the cell and follows that river\'s own downstream order, not its discharge (Orogen\'s rivers can lose water downstream): its pass nearest the river\'s end, the last pass through the cell; -1 where it leaves to the sea there (or ends: lake, sink). A cell shared by two rivers follows the bigger, so a smaller river there joins it. Within a river every step goes downstream; a cell where rivers would make a loop takes the river with the most water at its end instead, so there are no loops. orogen_reference.rivers.largest_200 checks that the 200 largest rivers\' main stems reach Orogen\'s ends.',
        `Resource: geology/deposits.js metal rows (METALS: the richest of each metal's sources) on Orogen's deposit grid, here ${resource ? `${Dp.step} degree` : 'none'} (deposits.js picks 0.25, 0.5, 1 or 2 degrees by the finish's detail); each cell takes the richest grid cell nearest it, or the grid cell at its centre. resource_grades: Orogen's poor / moderate / rich thresholds.`,
        'Gems, building stone, resource_reach: geology/ages.js resourceField on the same deposit grid (the Ages view\'s own maps): gem = the Gems age (10 kinds), stone = Building stone (7 kinds, clay included), resource_reach = the same ores through the reach and cut-off of the earlier ages (surface, pits and shafts, outcropping coal); the richest grid cell in each bundle cell. Orogen holds deposit grade only, no tonnage: size is the cell\'s land area times grade.',
        'rock_age_myr, cover_km, exhum_km: the history\'s record cell of each finished cell (the cover\'s age under sediment cover over 0.15 km, else Myr since the last orogeny, else since the crust formed; formedAt < 0 is pre-history, so cratons read as old as the history is long plus their start age), averaged over the cell\'s land. Orogen does not date rocks in the finish; this is a reading of the record, not a geological map age.',
        'wild_food, fish_food: living.js gatherAt per finished cell (base case), apart from the way of life chosen; river_end, coast, ice_share: from the river tree, the cells\' neighbours and the finished Koppen classes.',
        'Wind: the climate circulation\'s monthly surface wind (climate/circulation.js applies its surface share), read bilinearly at the cell centre.',
        'Rain: precip_mm is the climate\'s own months, unclamped (the finish clamps the year at FINISH.rainMaxMm only for its own rivers); expect a few extreme outliers, mostly polar and at sea (tens of thousands of mm a year).',
    );

    if (states) notes.push(`Climate states: climate/climate.js planetClimate run again on the finish's climate surface with the energy balance's greenhouse forcing changed (W/m2: ${states.forcing.join(', ')}; ${states.perW} degC per W/m2 from a probe at ${STATE_PROBE_WM2}), each finished cell's months by climate/core.js cellClimate on the finished surface, and each land row's year mean and rain over its land parts as temp_c. state_dt is the change of the 1-degree grid's area-weighted year mean. The ice, the rivers, the soil and the land are held at the base finish.`);
    else notes.push('temp_states, rain_states and state_dt left out (--no-climate-states).');
    notes.push(`Deposit size: geology/districts.js findDistricts on each metal row of the deposit grid (${districtCount} districts); a row's deposit_size is the largest district score (grade x km2) of any grid cell in it, log scale from ${SIZE_LO} (0) to ${SIZE_HI} (1). A relative tonnage: Orogen holds grade and extent, not tonnes. shelf_depth_m: the depth of the shallowest bundle sea cell beside each land row (the cell's mean floor), 0 inland.`);
    const seaKm = out.stats?.seaLevelKm ?? 0;
    notes.push(`Planet: radius ${R_KM} km, axial tilt ${o.tiltDeg ?? 23.44} degrees, ${o.water != null ? `water share asked ${o.water} (sea level set at ${(seaKm * 1000).toFixed(0)} m against the finished surface's hypsometry)` : o.seaLevelM != null ? `sea level raised ${o.seaLevelM} m` : 'the history\'s own sea'}. Heights are measured from the bundle's own sea; sea_level_m is how far that sea stands above the history's.${o.radiusKm != null ? ' The map is drawn on the unit sphere as on Earth and scaled: cell areas, distances, river discharge and deposit sizes follow the radius; the history, the carving and the climate\'s circulation do not (no gravity or rotation change).' : ''}`);
    const planet = { radius_km: R_KM, water_level: o.water ?? null, tilt_deg: o.tiltDeg ?? 23.44 };
    let seaShare = 0; for (let d = 0; d < nd; d++) if (ocean[d]) seaShare++;
    planet.ocean_share = +(seaShare / nd).toFixed(4);
    writeBundle(o, { planet, seaLevelM: +(seaKm * 1000).toFixed(1), N, L, W, H, seed, arrays, hotspots, notes, reference, timings, finishMs, lengthMyr, legends: { gem: gemNames, stone: stoneNames, resource_reach: reachNames } });
    lap('write');
    const maxRss = process.resourceUsage().maxRSS * 1024;
    console.log(`done in ${((performance.now() - t0) / 1000).toFixed(1)} s; peak memory ${(Math.max(peakRss, maxRss) / 2 ** 30).toFixed(2)} GB (process max RSS, threads included)`);
    console.log(JSON.stringify(reference, null, 1));
    // (rewrite the manifest with the totals and peak memory)
    const mf = path.join(o.out, 'manifest.json'), man = JSON.parse(fs.readFileSync(mf, 'utf8'));
    man.timings_s = timings; man.peak_memory_gb = +(Math.max(peakRss, maxRss) / 2 ** 30).toFixed(2);
    fs.writeFileSync(mf, JSON.stringify(man, null, 1));
}

function argmax(a, from = 0) { let b = from, v = -Infinity; for (let i = from; i < a.length; i++) if (a[i] > v) { v = a[i]; b = i; } return v > 0 ? b : 0; }

/** cellClimate run again against the finish's own climate (they should be identical). */
function compareClimate(M, cell, D, ocean) {
    let kDiff = 0, tMax = 0, pMax = 0, n = 0;
    for (let q = 0; q < M.rows; q++) {
        const d = M.idx[q];
        n++;
        if (M.koppen[d] !== cell.koppen[d]) kDiff++;
        let t = 0, p = 0; for (let m = 0; m < 12; m++) { t += M.T12[12 * q + m] / 12; p += M.P12[12 * q + m]; }
        tMax = Math.max(tMax, Math.abs(t - cell.tAnnual[d])); pMax = Math.max(pMax, Math.abs(p - cell.pAnnual[d]));
    }
    let landD = 0; for (let d = 0; d < D.numCells; d++) if (!ocean[d]) landD++;
    return { land_cells: n, non_ocean_cells: landD, koppen_differing: kDiff, max_abs_tAnnual_diff_c: +tMax.toExponential(2), max_abs_pAnnual_diff_mm: +pMax.toExponential(2) };
}

/** A land cell with no finished cell of its own (rare: the bundle's cells nearly as fine as the finish's) takes the
 *  capacity, staple and lifestyle of the land cell that owns the finished cell under its centre (or 0). */
function fillEmptyCapacity(extra, capacity, staple, lifestyle, C, L, owner, landRow) {
    for (const [d, r] of extra) {
        const src = landRow[owner[d]];
        for (let i = 0; i < C * 16; i++) capacity[i * L + r] = src >= 0 ? capacity[i * L + src] : 0;
        staple[r] = src >= 0 ? staple[src] : 0; lifestyle[r] = src >= 0 ? lifestyle[src] : 0;
    }
}

/**
 * The finish's reaches as a tree: each reach's downstream reach (the reach holding its last point: another reach's head,
 * as at a confluence, or a point inside one), the point index there, its depth (reaches between it and its end) and its
 * river's root (the reach that ends at the sea, a lake or a sink). Points match by their exact coordinates.
 */
function reachTree(Rv, start, K) {
    const at = i => `${Rv.lat[i]},${Rv.lon[i]}`;
    const head = new Map(), point = new Map();
    for (let r = 0; r < K; r++) {
        const h = at(start[r]);
        if (!head.has(h)) head.set(h, []);
        head.get(h).push(r);
        for (let i = start[r] + 1; i < start[r + 1] - 1; i++) { const k = at(i); if (!point.has(k)) point.set(k, i); }   // (inner points: a mouth's point is shared, not a junction)
    }
    const down = new Int32Array(K).fill(-1), joinAt = new Int32Array(K).fill(-1);
    const reachOf = i => { let lo = 0, hi = K - 1; while (lo < hi) { const m = (lo + hi + 1) >> 1; if (start[m] <= i) lo = m; else hi = m - 1; } return lo; };
    for (let r = 0; r < K; r++) {
        const e = at(start[r + 1] - 1);
        const h = (head.get(e) ?? []).find(v => v !== r && start[v + 1] - start[v] > 1) ?? (head.get(e) ?? []).find(v => v !== r);
        if (h !== undefined) { down[r] = h; joinAt[r] = start[h]; continue; }
        const i = point.get(e);
        if (i !== undefined && reachOf(i) !== r) { down[r] = reachOf(i); joinAt[r] = i; }
    }
    // depth and root, a cycle (should there be one) cut where it closes
    const depth = new Int32Array(K).fill(-1), root = new Int32Array(K).fill(-1), onPath = new Uint8Array(K);
    let cut = 0;
    for (let r0 = 0; r0 < K; r0++) {
        if (depth[r0] >= 0) continue;
        const path = [];
        let r = r0;
        while (r >= 0 && depth[r] < 0 && !onPath[r]) { onPath[r] = 1; path.push(r); r = down[r]; }
        if (r >= 0 && onPath[r]) { const last = path[path.length - 1]; down[last] = -1; joinAt[last] = -1; cut++; r = -1; }
        let d = r >= 0 ? depth[r] : -1, rt = r >= 0 ? root[r] : -1;
        for (let k = path.length - 1; k >= 0; k--) {
            const v = path[k]; onPath[v] = 0;
            if (down[v] < 0) { d = 0; rt = v; } else d++;
            depth[v] = d; root[v] = rt;
        }
    }
    return { down, joinAt, depth, root, cut };
}

/**
 * river_q and river_to from the finish's polylines. Every reach is walked point to point through every bundle cell it
 * crosses (the segment sampled finer than the cells; a skipped corner stepped through). river_q is the largest discharge
 * in or crossing the cell. Its river_to comes from the river (reach tree) carrying the most water there; within that
 * river it follows the river's own downstream order, not the discharge (Orogen's rivers can lose water downstream): the
 * pass of its reach nearest the river's end, within that reach its last pass through the cell — to the next cell the
 * reach enters, out to sea (-1, riverSea 1) where it reaches the sea there, or none where it ends (lake, sink). Within a
 * river every step goes strictly downstream, so a loop can only run between rivers; a cell on one takes the river with
 * the most water at its end instead, until none is left (then every step goes down in one order). A run of sea cells
 * inside a reach (a coast-hugging river) joins the land cells on either side if they are neighbours, else is a mouth.
 */
function riversOf(S, Rv, start, K, P, terrain, riverQ, riverTo, riverSea, D, ocean, tree) {
    const N = S.numCells, a = [0, 0, 0], b = [0, 0, 0], step = S.edgeRad / 4;
    const markQ = (c, q) => { if (q > riverQ[c]) riverQ[c] = q; };
    // rank of each river by the discharge at its end (0: the largest)
    const roots = [...new Set(tree.root)].sort((x, y) => Rv.q[start[y + 1] - 1] - Rv.q[start[x + 1] - 1]);
    const rankOf = new Map(roots.map((r, i) => [r, i]));
    // each cell's passes, by river: the largest discharge it carries there, and its exit from its pass nearest the end
    const cand = new Map();                          // cell → Map(river root → {q, d, j, to})
    const offer = (c, r, j, to, q) => {
        const rt = tree.root[r], d = tree.depth[r];
        let m = cand.get(c); if (!m) cand.set(c, m = new Map());
        const e = m.get(rt);
        if (!e) { m.set(rt, { q, d, j, to }); return; }
        if (q > e.q) e.q = q;
        if (d < e.d || (d === e.d && j > e.j)) { e.d = d; e.j = j; e.to = to; }
    };
    let stepped = 0, seaRuns = 0;
    const seq = [], seqQ = [];
    const push = (c, q) => {
        const last = seq.length ? seq[seq.length - 1] : -1;
        if (c === last) return;
        // (a corner skipped: step through neighbours toward c)
        let g = 0;
        while (last >= 0 && !isNeighbour(S, seq[seq.length - 1], c) && g++ < 16) { const nx = stepToward(S, seq[seq.length - 1], c); seq.push(nx); seqQ.push(q); stepped++; }
        seq.push(c); seqQ.push(q);
    };
    for (let r = 0; r < K; r++) {
        seq.length = 0; seqQ.length = 0;
        for (let i = start[r]; i < start[r + 1]; i++) {
            unitOf(Rv.lat[i], Rv.lon[i], b);
            const q = Rv.q[i];
            if (i > start[r]) {
                const ang = Math.acos(Math.max(-1, Math.min(1, a[0] * b[0] + a[1] * b[1] + a[2] * b[2]))), n = Math.max(1, Math.ceil(ang / step)), qa = Rv.q[i - 1];
                for (let k = 1; k < n; k++) {
                    const t = k / n, x = a[0] + (b[0] - a[0]) * t, y = a[1] + (b[1] - a[1]) * t, z = a[2] + (b[2] - a[2]) * t, l = Math.hypot(x, y, z);
                    push(S.index.nearest(x / l, y / l, z / l), Math.max(qa, q));
                }
            }
            push(S.index.nearest(b[0], b[1], b[2]), i > start[r] ? Math.max(Rv.q[i - 1], q) : q);
            a[0] = b[0]; a[1] = b[1]; a[2] = b[2];
        }
        // each land cell's exit along the reach (j: its place in the reach), sea cells passed through
        let x = -1, xj = 0, sea = false;
        for (let j = 0; j < seq.length; j++) {
            const c = seq[j];
            if (terrain[c] === 0) { if (x >= 0) sea = true; continue; }
            markQ(c, seqQ[j]);
            if (x >= 0) {
                if (!sea || isNeighbour(S, x, c)) offer(x, r, xj, c, seqQ[xj]);
                else { offer(x, r, xj, -1, seqQ[xj]); seaRuns++; }
            }
            x = c; xj = j; sea = false;
        }
        if (x < 0) continue;
        // the reach's last cell: on into the downstream reach (which holds the same point, nearer the end), out to sea
        // (a trailing run of sea cells, or the mouth's point in the sea though its bundle cell is mostly land), or none
        const last = start[r + 1] - 1;
        unitOf(Rv.lat[last], Rv.lon[last], b);
        if (sea || (tree.down[r] < 0 && ocean[D.index.nearest(b[0], b[1], b[2])])) offer(x, r, xj, -1, seqQ[xj]);
        else offer(x, r, xj, -2, seqQ[xj]);
    }
    for (let c = 0; c < N; c++) if (terrain[c] === 0) { riverQ[c] = 0; cand.delete(c); }
    // a cell's river: the one carrying the most water there; in a cell where such choices close a loop between rivers,
    // the river with the most water at its end instead (then every step goes down in one order, so loops cannot remain)
    const byEnd = new Uint8Array(N);
    const choose = c => {
        let best = null, bk = Infinity, bq = -1;
        for (const [rt, e] of cand.get(c)) {
            const k = rankOf.get(rt);
            if (byEnd[c] ? k < bk : (e.q > bq || (e.q === bq && k < bk))) { best = e; bk = k; bq = e.q; }
        }
        riverTo[c] = best.to >= 0 ? best.to : -1; riverSea[c] = best.to === -1 ? 1 : 0;
    };
    for (const c of cand.keys()) choose(c);
    let loopCells = 0, passes = 0;
    const state = new Uint8Array(N);
    for (; passes < 10000; passes++) {
        state.fill(0);
        let found = 0;
        for (let s0 = 0; s0 < N; s0++) {
            if (state[s0]) continue;
            const path = [];
            let c = s0;
            while (c >= 0 && state[c] === 0) { state[c] = 1; path.push(c); c = riverTo[c]; }
            if (c >= 0 && state[c] === 1) {
                for (let i = path.indexOf(c); i < path.length; i++) if (!byEnd[path[i]]) { byEnd[path[i]] = 1; loopCells++; }
                found++;
            }
            for (const p of path) state[p] = 2;
        }
        if (!found) break;
        for (let c = 0; c < N; c++) if (byEnd[c] && cand.has(c)) choose(c);
    }
    let loops = 0;
    state.fill(0);
    for (let s0 = 0; s0 < N; s0++) {
        if (state[s0]) continue;
        const path = [];
        let c = s0;
        while (c >= 0 && state[c] === 0) { state[c] = 1; path.push(c); c = riverTo[c]; }
        if (c >= 0 && state[c] === 1) loops++;
        for (const p of path) state[p] = 2;
    }
    let withRiver = 0, toSea = 0, ends = 0, toNoRiver = 0;
    for (let c = 0; c < N; c++) {
        if (riverQ[c] > 0) { withRiver++; if (riverSea[c]) toSea++; else if (riverTo[c] < 0) ends++; }
        if (riverTo[c] >= 0 && !(riverQ[riverTo[c]] > 0)) toNoRiver++;
    }
    return { cells_with_river: withRiver, corner_steps: stepped, mouths_to_sea: toSea, ending_inland_or_lake: ends, sea_runs_as_mouth: seaRuns,
        links_into_cells_without_river: toNoRiver, cells_chosen_by_river_end_to_break_loops: loopCells, loops_left: loops, reach_tree_cycles_cut: tree.cut };
}

/**
 * The check of the largest rivers: the 200 rivers (reach trees) with the most discharge at their end (sea, lake, or a
 * sink), each followed upstream along its main stem (at each confluence the incoming reach of most discharge, while that
 * carries ≥ 20 % of the end's). From the bundle cell of every main-stem point, river_to is followed to its end and compared
 * with where Orogen's river ends: 'ocean' (riverSea), 'lake' (a cell with lake water, or next to one), or inland.
 * Not at Orogen's end (more than 2.5 cells away, or not at the sea where Orogen's reaches it): 'joined' where the path
 * ends at a real end of another river (the sea, a lake, or a cell where one of Orogen's rivers ends: a cell shared with a
 * bigger river follows that one), else broken.
 */
function checkLargestRivers({ S, D, Rv, riverStart, K, ocean, lake, terrain, lakeFrac, riverTo, riverSea, tree }) {
    const u = [0, 0, 0], cellOf = i => { unitOf(Rv.lat[i], Rv.lon[i], u); return D.index.nearest(u[0], u[1], u[2]); };
    const upAt = new Map();                          // reach → the reaches joining at its head
    for (let v = 0; v < K; v++) {
        const r = tree.down[v];
        if (r >= 0 && tree.joinAt[v] === riverStart[r]) { if (!upAt.has(r)) upAt.set(r, []); upAt.get(r).push(v); }
    }
    const term = [];
    for (let r = 0; r < K; r++) {
        if (tree.down[r] >= 0) continue;
        const last = riverStart[r + 1] - 1, e = cellOf(last);
        term.push({ r, q: Rv.q[last], e, kind: ocean[e] ? 'ocean' : (lake?.[e] === 1 || lake?.[e] === 2) ? 'lake' : 'inland sink' });
    }
    term.sort((x, y) => y.q - x.q);
    // (the bundle cells where some river of Orogen's ends: to tell a river joining another from a broken one)
    const endCells = new Set(term.map(t => { const i = riverStart[t.r + 1] - 1; unitOf(Rv.lat[i], Rv.lon[i], u); return S.index.nearest(u[0], u[1], u[2]); }));
    const tally = { ocean: 0, lake: 0, 'inland sink': 0 }, bundleEnds = { ocean: 0, lake: 0, inland: 0 }, broken = [], joined = [];
    let worstKm = 0, startsChecked = 0, fineRivers = 0;
    const lakeNear = c => terrain[c] === 2 || lakeFrac[c] > 0 || [...Array(S.adjOffset[c + 1] - S.adjOffset[c])].some((_, k) => { const nb = S.adjList[S.adjOffset[c] + k]; return terrain[nb] === 2 || lakeFrac[nb] > 0; });
    for (const t of term.slice(0, 200)) {
        tally[t.kind]++;
        const stem = [];
        let r = t.r, guard = 0;
        while (r !== undefined && guard++ < 10000) {
            for (let i = riverStart[r]; i < riverStart[r + 1]; i++) stem.push(i);
            let best, bq = 0.2 * t.q;
            for (const v of upAt.get(r) ?? []) { const q = Rv.q[riverStart[v + 1] - 1]; if (q >= bq) { bq = q; best = v; } }
            r = best;
        }
        const endXyz = [D.xyz[3 * t.e], D.xyz[3 * t.e + 1], D.xyz[3 * t.e + 2]];
        let bad = null, mouthKind = null;
        for (const i of stem) {
            unitOf(Rv.lat[i], Rv.lon[i], u);
            let c = S.index.nearest(u[0], u[1], u[2]);
            if (terrain[c] === 0) continue;
            startsChecked++;
            let g = 0;
            while (riverTo[c] >= 0 && g++ < 100000) c = riverTo[c];
            const km = R_KM * Math.acos(Math.min(1, S.xyz[3 * c] * endXyz[0] + S.xyz[3 * c + 1] * endXyz[1] + S.xyz[3 * c + 2] * endXyz[2]));
            const bundleKind = riverSea[c] ? 'ocean' : lakeNear(c) ? 'lake' : 'inland';
            mouthKind ??= bundleKind;
            const fine = km <= 2.5 * S.edgeKm && (t.kind !== 'ocean' || bundleKind === 'ocean');
            if (km > worstKm && fine) worstKm = km;
            if (!fine) {
                const realEnd = riverSea[c] || lakeNear(c) || endCells.has(c) || [...Array(S.adjOffset[c + 1] - S.adjOffset[c])].some((_, k) => endCells.has(S.adjList[S.adjOffset[c] + k]));
                const b2 = { rank: term.indexOf(t) + 1, end_q: Math.round(t.q), orogen_end: t.kind, bundle_end: bundleKind, km_apart: Math.round(km), from_cell: S.index.nearest(u[0], u[1], u[2]), stopped_at: c, real_end: !!realEnd };
                if (!realEnd) { bad = b2; break; }
                bad ??= b2;
            }
        }
        if (mouthKind) bundleEnds[mouthKind]++;
        if (!bad) fineRivers++; else if (bad.real_end) joined.push(bad); else broken.push(bad);
    }
    return { rivers: Math.min(200, term.length), smallest_end_q: Math.round(term[Math.min(199, term.length - 1)]?.q ?? 0), orogen_ends: tally, bundle_ends: bundleEnds,
        main_stem_points_followed: startsChecked, rivers_whose_every_main_stem_cell_reaches_orogens_end: fineRivers,
        joining_another_river_in_a_shared_cell: joined.length, joined_examples: joined.slice(0, 10),
        broken: broken.length, broken_examples: broken.slice(0, 10), worst_end_km_apart_when_fine: Math.round(worstKm) };
}

function writeBundle(o, { planet, seaLevelM, N, L, W, H, seed, arrays, hotspots, notes, reference, timings, finishMs, lengthMyr, legends = {} }) {
    fs.mkdirSync(o.out, { recursive: true });
    for (const f of fs.readdirSync(o.out)) if (f.endsWith('.bin') || f === 'manifest.json') fs.rmSync(path.join(o.out, f));   // (export-world.mjs allowed only its own names here)
    const BYTES = { uint8: 1, int16: 2, int32: 4, float16: 2, float32: 4 };
    const TYPES = { uint8: Uint8Array, int16: Int16Array, int32: Int32Array, float32: Float32Array };
    const manifestArrays = {};
    for (const [key, a] of Object.entries(arrays)) {
        if (!(a.data instanceof TYPES[a.dtype])) throw new Error(`${key}: ${a.data.constructor.name} is not ${a.dtype}`);
        const count = a.shape.reduce((x, y) => x * y, 1);
        if (a.data.length !== count) throw new Error(`${key}: ${a.data.length} values for shape [${a.shape}]`);
        const file = `${key}.bin`;
        fs.writeFileSync(path.join(o.out, file), Buffer.from(a.data.buffer, a.data.byteOffset, count * BYTES[a.dtype]));
        manifestArrays[key] = { file, dtype: a.dtype, shape: a.shape, unit: a.unit, description: a.description };
    }
    let commit = 'unknown', branch = 'unknown', dirty = null;
    try {
        const OROGEN = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..', 'orogen');
        commit = execFileSync('git', ['-C', OROGEN, 'rev-parse', '--short', 'HEAD'], { encoding: 'utf8' }).trim();
        branch = execFileSync('git', ['-C', OROGEN, 'rev-parse', '--abbrev-ref', 'HEAD'], { encoding: 'utf8' }).trim();
        dirty = execFileSync('git', ['-C', OROGEN, 'status', '--porcelain', '--untracked-files=no'], { encoding: 'utf8' }).trim() !== '';
    } catch { /* (no git: unknown) */ }
    const manifest = {
        format: 'histsim-world', version: 1, name: o.name, radius_km: R_KM, cells: N, land_cells: L, raster: { width: W, height: H },
        generator: { orogen_commit: commit, orogen_branch: branch, orogen_dirty: dirty, seed, seed_text: o.seedText, continents: o.continents, time_myr: o.time,
            history_cells: o.historyCells, detail_cells: o.detailCells, sim_cells: o.simCells, history_run_myr: lengthMyr, climate: o.tiltDeg != null ? { ...o.climateOptions, tiltDeg: o.tiltDeg } : o.climateOptions,
            planet_options: { water: o.water ?? null, sea_level_m: o.seaLevelM ?? null, radius_km: o.radiusKm ?? null, tilt_deg: o.tiltDeg ?? null },
            exporter: 'histsim/exporter/export-world.mjs', node: process.version, created: new Date().toISOString() },
        planet, sea_level_m: seaLevelM,
        climate: o.climate,
        arrays: manifestArrays,
        techniques: TECHNIQUES,
        climate_cases: CASES,
        base_case: BASE,
        legends: {
            koppen: KOPPEN_CLASSES.map(k => k.code), rock: ROCK_INFO.map(r => r.name), boundary: BOUNDARY_LEGEND,
            staple: STAPLE_WORDS, lifestyle: LIFESTYLE_WORDS, resource: METALS.map(m => m.name), ...(legends.gem?.length ? legends : {}),
        },
        hotspots,
        notes,
        resource_grades: { poor: GEOLOGY.deposits.grades[0], moderate: GEOLOGY.deposits.grades[1], rich: GEOLOGY.deposits.grades[2] },
        orogen_reference: reference,
        finish_stage_s: finishMs,
        timings_s: timings,
    };
    fs.writeFileSync(path.join(o.out, 'manifest.json'), JSON.stringify(manifest, null, 1));
}
