// SPDX-License-Identifier: GPL-3.0-only
// Part of the histsim world exporter, which links World Orogen (GPL-3.0); see ../export-world.mjs.
//
// Plate boundaries, volcanic activity and hotspots at the exported moment, from the history's frame (on the history's
// own mesh: one value per history cell, carried to the bundle's cells by the finish's record cells).
//   boundary — tectonics/model/world.js BoundaryKind, as the frame holds it (step/boundaries.js: 1 diverging ridge,
//              2 transform, 3 the down-going side of a subduction zone, 4 the upper plate's edge, 5 continent–continent);
//   volcano  — an index of our own (0…1), from the frame's records:
//                · a plume's eruption — model/crust.js volcType TRACK or LIP, by how recently it last erupted there (volcAt),
//                  and the live hotspots themselves (frame.hotspots, fixed in the mantle frame);
//                · the volcanic front of a live subduction zone — oroType ARC or ANDEAN still active (oroLast within
//                  terrain-config.js coneActiveMyr), the trench side of the belt (beltU), as terrain/volcanoes.js
//                  places its cones;
//                · an active rift (oroType RIFT) and the ridges (boundary RIDGE: submarine).

import { BoundaryKind } from '../../../orogen/v2/js/tectonics/model/world.js';
import { VolcanicType, OrogenyType } from '../../../orogen/v2/js/tectonics/model/crust.js';

// (the trench axis is the subducting plate's edge: terrain/records.js reads its trench depth from BoundaryKind.SUBDUCTING)
export const BOUNDARY_LEGEND = ['none', 'ridge (diverging)', 'transform', 'subducting plate (trench)', 'overriding plate (arc side)', 'collision'];

/** Volcanic activity weights (0…1) and time scales (Myr) — ours, not Orogen's. */
export const VOLCANO = {
    plumeLip: 1, plumeTrack: 0.8, plumeMyr: 4,        // a plume's eruption: strength × e^(−age / plumeMyr)
    hotspotKm: 150,                                   // a live hotspot's reach about its centre…
    hotspot: 0.9,                                     // …and its activity at the centre (× its strength, at most 1)
    arcFront: 0.6, arcBehind: 0.25, arcFrontU: 150,   // a live arc's volcanic front (beltU up to arcFrontU of 255), and behind it
    arcActiveMyr: 15,                                 // a belt counts as live this long after it was last active (coneActiveMyr)
    rift: 0.35, ridge: 0.3,
    floor: 0.05,                                      // a bundle cell's mean below this is set to 0
};

/** Per history cell: volcanic activity (Float32Array) and counts by source, from the frame. */
export function volcanoOfFrame(frame, simMesh, V = VOLCANO) {
    const n = simMesh.numCells, t = frame.time, out = new Float32Array(n), count = { plume: 0, hotspot: 0, arc: 0, rift: 0, ridge: 0 };
    const up = (w, v, k) => { if (v > out[w]) { if (out[w] === 0) count[k]++; out[w] = v; } };
    for (let w = 0; w < n; w++) {
        if (frame.owner[w] < 0) continue;
        const vt = frame.volcType[w];
        if ((vt === VolcanicType.LIP || vt === VolcanicType.TRACK) && frame.volcKm[w] > 0) {
            const age = Math.max(0, t - frame.volcAt[w]);
            up(w, (vt === VolcanicType.LIP ? V.plumeLip : V.plumeTrack) * Math.exp(-age / V.plumeMyr), 'plume');
        }
        const ot = frame.oroType[w], live = t - frame.oroLast[w] <= V.arcActiveMyr;
        if ((ot === OrogenyType.ARC || ot === OrogenyType.ANDEAN) && live) up(w, frame.beltU[w] <= V.arcFrontU ? V.arcFront : V.arcBehind, 'arc');
        if (ot === OrogenyType.RIFT && live) up(w, V.rift, 'rift');
        if (frame.boundary[w] === BoundaryKind.RIDGE) up(w, V.ridge, 'ridge');
    }
    // the live hotspots: cells within hotspotKm of each, fading outward
    const { xyz } = simMesh, cosReach = Math.cos(V.hotspotKm / 6371);
    for (const h of frame.hotspots ?? []) {
        const s = Math.min(1, Math.max(0.2, h.strength ?? 1)), [hx, hy, hz] = h.xyz;
        for (let w = 0; w < n; w++) {
            const d = xyz[3 * w] * hx + xyz[3 * w + 1] * hy + xyz[3 * w + 2] * hz;
            if (d < cosReach) continue;
            const km = 6371 * Math.acos(Math.min(1, d));
            up(w, V.hotspot * s * (1 - 0.5 * km / V.hotspotKm), 'hotspot');
        }
    }
    return { volcano: out, count };
}

/** The frame's live hotspots, for the manifest. */
export function hotspotsOfFrame(frame) {
    return (frame.hotspots ?? []).map(h => {
        const [x, y, z] = h.xyz, l = Math.hypot(x, y, z) || 1;
        return { lat: +(Math.asin(z / l) * 180 / Math.PI).toFixed(3), lon: +(Math.atan2(y, x) * 180 / Math.PI).toFixed(3), strength: +(h.strength ?? 1).toFixed(3),
            name: h.name ?? '', born_myr: h.bornAt ?? null };
    });
}
