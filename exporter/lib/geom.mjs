// SPDX-License-Identifier: GPL-3.0-only
// Part of the histsim world exporter, which links World Orogen (GPL-3.0); see ../export-world.mjs.
// Sphere geometry for the bundle's cells: Voronoi areas, nearest-cell maps, lat/lon.

/** The planet's radius, km: Earth's unless the export asks for another (setRadiusKm, before anything is measured). */
export let R_KM = 6371;
export function setRadiusKm(r) { R_KM = r; }
const DEG = 180 / Math.PI;

/** Latitude and longitude (degrees) of every cell of a z-up unit-vector mesh. */
export function latLonOf(xyz, n) {
    const lat = new Float32Array(n), lon = new Float32Array(n);
    for (let c = 0; c < n; c++) {
        const x = xyz[3 * c], y = xyz[3 * c + 1], z = xyz[3 * c + 2];
        lat[c] = Math.asin(Math.max(-1, Math.min(1, z))) * DEG;
        lon[c] = Math.atan2(y, x) * DEG;
    }
    return { lat, lon };
}

export function unitOf(latDeg, lonDeg, out = [0, 0, 0]) {
    const la = latDeg / DEG, lo = lonDeg / DEG, cl = Math.cos(la);
    out[0] = cl * Math.cos(lo); out[1] = cl * Math.sin(lo); out[2] = Math.sin(la);
    return out;
}

/**
 * Each cell's Voronoi area (km²) on the sphere. The mesh lists each cell's neighbours in ring order (Orogen's
 * sphere-mesh.js circulates half-edges; core/mesh-locate.js relies on the same), so the Voronoi vertices are the
 * circumcentres of (c, a_k, a_k+1) and the cell is the fan of spherical triangles (c, v_k, v_k+1).
 */
export function voronoiAreasKm2(mesh) {
    const { xyz, adjOffset, adjList, numCells: n } = mesh, out = new Float32Array(n);
    const v = [], p = [0, 0, 0];
    let bad = 0;
    for (let c = 0; c < n; c++) {
        p[0] = xyz[3 * c]; p[1] = xyz[3 * c + 1]; p[2] = xyz[3 * c + 2];
        const s = adjOffset[c], e = adjOffset[c + 1], k = e - s;
        v.length = 0;
        for (let i = 0; i < k; i++) {
            const a = adjList[s + i], b = adjList[s + (i + 1) % k];
            const ax = xyz[3 * a] - p[0], ay = xyz[3 * a + 1] - p[1], az = xyz[3 * a + 2] - p[2];
            const bx = xyz[3 * b] - p[0], by = xyz[3 * b + 1] - p[1], bz = xyz[3 * b + 2] - p[2];
            let cx = ay * bz - az * by, cy = az * bx - ax * bz, cz = ax * by - ay * bx;
            const l = Math.hypot(cx, cy, cz) || 1;
            cx /= l; cy /= l; cz /= l;
            if (cx * p[0] + cy * p[1] + cz * p[2] < 0) { cx = -cx; cy = -cy; cz = -cz; }
            v.push(cx, cy, cz);
        }
        let area = 0;
        for (let i = 0; i < k; i++) {
            const j = (i + 1) % k;
            area += triArea(p[0], p[1], p[2], v[3 * i], v[3 * i + 1], v[3 * i + 2], v[3 * j], v[3 * j + 1], v[3 * j + 2]);
        }
        if (!(area > 0)) bad++;
        out[c] = area * R_KM * R_KM;
    }
    return { area: out, bad };
}

/** Spherical triangle area (steradians) of unit vectors a, b, c (Van Oosterom & Strackee). */
function triArea(ax, ay, az, bx, by, bz, cx, cy, cz) {
    const det = ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx);
    const den = 1 + (ax * bx + ay * by + az * bz) + (bx * cx + by * cy + bz * cz) + (cx * ax + cy * ay + cz * az);
    return Math.abs(2 * Math.atan2(det, den));
}

/** For each point of `xyz` (count `n`), the nearest cell of `mesh` (its SphereIndex: exact nearest). */
export function nearestCells(mesh, xyz, n) {
    const out = new Int32Array(n), idx = mesh.index;
    for (let i = 0; i < n; i++) out[i] = idx.nearest(xyz[3 * i], xyz[3 * i + 1], xyz[3 * i + 2]);
    return out;
}

/** The members of each cell (CSR) from an owner map. */
export function membersOf(owner, cells) {
    const offset = new Int32Array(cells + 1);
    for (let i = 0; i < owner.length; i++) offset[owner[i] + 1]++;
    for (let c = 0; c < cells; c++) offset[c + 1] += offset[c];
    const fill = offset.slice(0, cells), list = new Int32Array(owner.length);
    for (let i = 0; i < owner.length; i++) list[fill[owner[i]]++] = i;
    return { offset, list };
}

/** Is b among a's neighbours? */
export function isNeighbour(mesh, a, b) {
    const { adjOffset, adjList } = mesh;
    for (let k = adjOffset[a]; k < adjOffset[a + 1]; k++) if (adjList[k] === b) return true;
    return false;
}

/** The first step from cell a toward cell b over the mesh (a neighbour of a), walking greedily toward b's position. */
export function stepToward(mesh, a, b) {
    const { xyz, adjOffset, adjList } = mesh, bx = xyz[3 * b], by = xyz[3 * b + 1], bz = xyz[3 * b + 2];
    let best = -1, bd = -Infinity;
    for (let k = adjOffset[a]; k < adjOffset[a + 1]; k++) {
        const c = adjList[k];
        if (c === b) return b;
        const d = xyz[3 * c] * bx + xyz[3 * c + 1] * by + xyz[3 * c + 2] * bz;
        if (d > bd) { bd = d; best = c; }
    }
    return best;
}

/** Bilinear read of a field on a lat-lon grid of cell centres (rows north → south, columns from −180°), as finish.js. */
export function corners(g, lat, lon, bi, bw) {
    const { w, h } = g, step = 180 / h;
    const x = (lon + 180) / step - 0.5, y = Math.max(0, Math.min(h - 1, (90 - lat) / step - 0.5));
    const x0 = Math.floor(x), y0 = Math.floor(y), fx = x - x0, fy = y - y0;
    const i0 = ((x0 % w) + w) % w, i1 = i0 + 1 === w ? 0 : i0 + 1, j1 = y0 + 1 < h ? y0 + 1 : y0;
    bi[0] = y0 * w + i0; bi[1] = y0 * w + i1; bi[2] = j1 * w + i0; bi[3] = j1 * w + i1;
    bw[0] = (1 - fx) * (1 - fy); bw[1] = fx * (1 - fy); bw[2] = (1 - fx) * fy; bw[3] = fx * fy;
}

/** The length (km) of the Voronoi edge between cell c and its k-th ring neighbour (between the circumcentres of the two
 *  triangles c shares with that neighbour). */
export function sharedEdgeKm(mesh, c, k) {
    const { xyz, adjOffset, adjList } = mesh, s = adjOffset[c], n = adjOffset[c + 1] - s;
    const cc = (a, b) => {
        const px = xyz[3 * c], py = xyz[3 * c + 1], pz = xyz[3 * c + 2];
        const ax = xyz[3 * a] - px, ay = xyz[3 * a + 1] - py, az = xyz[3 * a + 2] - pz, bx = xyz[3 * b] - px, by = xyz[3 * b + 1] - py, bz = xyz[3 * b + 2] - pz;
        let x = ay * bz - az * by, y = az * bx - ax * bz, z = ax * by - ay * bx;
        const l = Math.hypot(x, y, z) || 1;
        x /= l; y /= l; z /= l;
        if (x * px + y * py + z * pz < 0) { x = -x; y = -y; z = -z; }
        return [x, y, z];
    };
    const prev = adjList[s + (k + n - 1) % n], nb = adjList[s + k], next = adjList[s + (k + 1) % n];
    const u = cc(prev, nb), v = cc(nb, next);
    return R_KM * Math.acos(Math.max(-1, Math.min(1, u[0] * v[0] + u[1] * v[1] + u[2] * v[2])));
}
