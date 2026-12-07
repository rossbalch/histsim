// SPDX-License-Identifier: GPL-3.0-only
// Part of the histsim world exporter, which links World Orogen (GPL-3.0); see ../export-world.mjs.
//
// Each finished cell's twelve months, and the people its land could feed under each climate case and technique mask —
// all with Orogen's own functions, in the order finish.js and the Food tab use them:
//   · the months: climate/core.js cellClimate on the finished surface from the finish's own grid climate (kept by
//     climate-tap.mjs), as finish.js's 'final climate' stage — then, as there, each cell's temperature at its full
//     height (COVER.fullLapse) and its rain scaled toward the cover's regional rain (finish-cover.js coverRain);
//   · a climate case: those months shifted by dT and the rain scaled by p_scale, then the land's cover and the farming's
//     climate parts (farming.js addFarmClimate: growing season, harvests, pasture) worked out again — the soil, slope,
//     wetland and the rivers' and lakes' water held at the finish's values;
//   · the people: farming.js farmPlace, living.js gatherAt and livingPlace (people.js peopleAt) — the People view's
//     per-pixel recipe (living.js livingPeople), here per finished cell.

import { cellClimate, CORE_DEFAULTS } from '../../../orogen/v2/js/climate/core.js';
import { coverRain, coverRainScale, landCover, newCover } from '../../../orogen/v2/js/finish/finish-cover.js';
import { FINISH, COVER } from '../../../orogen/v2/js/finish/finish-config.js';
import { LatLonGrid } from '../../../orogen/v2/js/finish/finish-grid.js';
import { newFarmClimate, addFarmClimate, farmPlace, harvestsAt, CROPS, STAPLES, TECHNIQUES } from '../../../orogen/v2/js/farming/farming.js';
import { gatherAt, livingPlace, LIFESTYLES } from '../../../orogen/v2/js/farming/living.js';
import { KOPPEN_ID } from '../../../orogen/v2/js/climate/koppen.js';
import { corners } from './geom.mjs';

/**
 * Every non-ocean finished cell's months, as the finish's final climate saw them.
 * @returns {{idx: Int32Array (cells in order), row: Int32Array (cell → row or −1), T12, P12 (Float64, 12 a row: as the
 *   climate gives them), dT (the full-height correction subtracted for the cover and farming), Pc (12 a row: the rain
 *   scaled toward the cover's rain, as the cover and farming read it), koppen, tAnnual, pAnnual (cellClimate's own, for the check against the finish's)}}
 */
export function finishedMonths({ tap, mesh, z, ocean, seed }) {
    const n = mesh.numCells, { lat, lon } = tap.cell, pAnn = tap.cell.pAnnual;
    const land = new Uint8Array(n);
    let L = 0;
    for (let c = 0; c < n; c++) if (!ocean[c]) { land[c] = 1; L++; }
    const gridClimate = { grid: tap.grid, surface: tap.surface, months: tap.months, cell: { lat, lon } };
    // (finish.js: the rain the cover reads — from the climate stage's rain (clamped and filled in place by the finish)
    const rainTarget = coverRain(pAnn, lat, lon, c => land[c] === 1, new LatLonGrid(0.5), seed);
    const gamma = CORE_DEFAULTS.lapseRateCPerKm, relief = COVER.fullLapse ? (1 - CORE_DEFAULTS.terrainRelief) * gamma : 0;
    const hLand = tap.surface.meanLandKm, climGrid = { w: tap.grid.w, h: tap.grid.h }, bi = new Int32Array(4), bw = new Float64Array(4);
    const row = new Int32Array(n).fill(-1), idx = new Int32Array(L), T12s = new Float64Array(12 * L), P12s = new Float64Array(12 * L);
    const dTs = new Float64Array(L), Pcs = new Float64Array(12 * L), P12c = new Float64Array(12);
    let r = 0;
    const res = cellClimate(gridClimate, mesh.xyz, z, land, {}, (c, T12, P12) => {
        let dT = 0;
        if (relief) {
            corners(climGrid, lat[c], lon[c], bi, bw);
            let s = 0, k = 0;
            for (let j = 0; j < 4; j++) { const v = hLand[bi[j]]; if (v === v) { s += bw[j] * Math.max(0, v); k += bw[j]; } }
            dT = k > 0 ? relief * (Math.max(0, z[c]) - s / k) : 0;
        }
        coverRainScale(P12, rainTarget[c], P12c);
        row[c] = r; idx[r] = c;
        for (let m = 0; m < 12; m++) { T12s[12 * r + m] = T12[m]; P12s[12 * r + m] = P12[m]; Pcs[12 * r + m] = P12c[m]; }
        dTs[r] = dT;
        r++;
    });
    return { idx: idx.subarray(0, r), row, T12: T12s, P12: P12s, dT: dTs, Pc: Pcs, rows: r, koppen: res.koppen, tAnnual: res.tAnnual, pAnnual: res.pAnnual, rainTarget };
}

/** The 16 technique masks as Orogen's technique objects (bit 0 flood, 1 canal, 2 terrace, 3 raised). */
export const MASKS = Array.from({ length: 16 }, (_, m) => Object.fromEntries(TECHNIQUES.map((k, b) => [k, !!(m >> b & 1)])));

/**
 * People per km² for every land cell of the finish, each climate case and technique mask, summed into the bundle's land
 * rows (`toRow`: finished cell → bundle land row or −1; ocean finished cells feed nobody).
 * @param {Object} o  { mesh, ocean, farming (finish's), koppen (finish's), lat, lon (per finished cell), months
 *   (finishedMonths), ground (living.js gatherGround), cases [{dT, p_scale}], base (index), toRow, L (land rows) }
 * @returns {{sum: Float64Array (C × 16 × L people per km² summed over members), staple, life (base case, all techniques:
 *   people per staple / lifestyle per row), totals (people on the whole finished land, base case, per mask), farmCheck}}
 */
export function capacities({ mesh, ocean, farming: F, koppen, lat, lon, months: M, ground, cases, base, toRow, L, cellKm2, onCase = () => {} }) {
    const n = mesh.numCells, C = cases.length, sum = new Float64Array(C * 16 * L);
    const stapleP = new Float64Array(STAPLES.length * L), lifeP = new Float64Array(LIFESTYLES.length * L);
    const totals = new Float64Array(16), byLife = new Float64Array(LIFESTYLES.length);
    const wildSum = new Float64Array(L), fishSum = new Float64Array(L);     // gatherers' wild food and fish, base case, per row (people per km2 summed over members)
    const fc = newFarmClimate(n), cv = newCover(), T = new Float64Array(12), P = new Float64Array(12);
    const p = {}, e = new Float64Array(2 * CROPS.length), r = { scores: new Float64Array(STAPLES.length), foods: new Float64Array(STAPLES.length) }, g = {}, o = {};
    const EF = KOPPEN_ID.EF;
    let farmCheck = null;
    for (let ci = 0; ci < C; ci++) {
        const { dT, p_scale } = cases[ci];
        // the farming's climate parts under this case (finish.js: landCover, then addFarmClimate, on the cover's months)
        for (let q = 0; q < M.rows; q++) {
            const c = M.idx[q], o12 = 12 * q, d = M.dT[q] - dT;
            for (let m = 0; m < 12; m++) { T[m] = M.T12[o12 + m] - d; P[m] = M.Pc[o12 + m] * p_scale; }
            landCover(T, P, cv, FINISH, COVER, lat[c]);
            addFarmClimate(fc, c, T, P, cv);
        }
        if (ci === base) farmCheck = compareFarm(fc, F, M);
        const sOff = ci * 16 * L;
        for (let q = 0; q < M.rows; q++) {
            const c = M.idx[q];
            if (!koppen[c] || koppen[c] === EF) continue;
            p.soil = F.soil[c] / 255; p.rain = fc.rain[c] / 20; p.warm = fc.warm[c] / 20; p.flood = F.flood[c] / 255; p.canal = F.canal[c] / 255;
            p.slope = 2 * F.slope[c]; p.wetland = F.wetland[c] / 255;
            harvestsAt(fc.crops, c, e);
            const pasture = fc.pasture[c] / 255, row = toRow[c];
            gatherAt(ground, lat[c], lon[c], p, pasture, g);
            if (ci === base && row >= 0) { wildSum[row] += g.wild; fishSum[row] += g.fish; }
            for (let m = 0; m < 16; m++) {
                const tech = MASKS[m];
                farmPlace(p, e, pasture, tech, r);
                livingPlace(r, p, tech, g, o);
                if (row >= 0) sum[sOff + m * L + row] += o.people;
                if (ci === base) {
                    totals[m] += o.people * cellKm2;
                    if (m === 15) {
                        byLife[o.lifestyle] += o.people * cellKm2;
                        if (row >= 0) { stapleP[o.staple * L + row] += o.people; lifeP[o.lifestyle * L + row] += o.people; }
                    }
                }
            }
        }
        onCase(ci);
    }
    return { sum, stapleP, lifeP, totals, byLife, farmCheck, wildSum, fishSum };
}

/** The base case's farming climate against the finish's own bytes (they should be identical). */
function compareFarm(fc, F, M) {
    let diff = 0, maxDiff = 0, n = 0;
    const cmp = (a, b) => { const d = Math.abs(a - b); if (d) diff++; if (d > maxDiff) maxDiff = d; n++; };
    for (let q = 0; q < M.rows; q++) {
        const c = M.idx[q];
        cmp(fc.rain[c], F.rain[c]); cmp(fc.warm[c], F.warm[c]); cmp(fc.pasture[c], F.pasture[c]);
        for (const k of CROPS) { cmp(fc.crops[k][2 * c], F.crops[k][2 * c]); cmp(fc.crops[k][2 * c + 1], F.crops[k][2 * c + 1]); }
    }
    return { bytes: n, differing: diff, maxDiff };
}
