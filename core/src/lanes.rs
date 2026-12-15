//! Open-sea lanes between shores the world's edges do not join (legacy/python/histsim/sim/world.py, `lanes`). Built on the world as
//! the bundle has it; a changed world keeps their numbers and closes those that lost a harbour.

use std::collections::{BTreeMap, BTreeSet, HashMap};

use crate::bundle::Bundle;
use crate::maths::{acos, asin, atan2, cos, sin};
use crate::world::World;

const HARBOUR_KM: f64 = 150.0;
const LANE_NEAREST: usize = 4;
const LANE_BIG: usize = 2;
const BIG_KM2: f64 = 1.0e5;
const LANE_TRIES: usize = 3;
const LANE_LAND: f64 = 0.05;
const LANE_SAMPLE_KM: f64 = 15.0;
const SHIP_KM: f64 = 900.0;
const OCEAN_KM: f64 = 2500.0;

#[derive(Debug, Clone, Default)]
pub struct Lane {
    /// harbour numbers, a < b
    pub a: usize,
    pub b: usize,
    pub km: f64,
    /// the stage of ships it needs; 0: closed
    pub stage: i8,
}

#[derive(Debug, Clone, Default)]
pub struct Lanes {
    /// rows
    pub harbour: Vec<usize>,
    /// the harbour whose coast each coastal row belongs to
    pub catch: Vec<Option<usize>>,
    pub lanes: Vec<Lane>,
    /// the landmass (with islands boats reach) of each row, labelled by its lowest row
    pub shore: Vec<usize>,
}

pub fn shores(w: &World) -> Vec<usize> {
    let mut parent: Vec<usize> = (0..w.size).collect();
    fn root(parent: &mut [usize], mut x: usize) -> usize {
        while parent[x] != x {
            parent[x] = parent[parent[x]];
            x = parent[x];
        }
        x
    }
    for e in &w.edges {
        let (a, b) = (root(&mut parent, e.src as usize), root(&mut parent, e.dst as usize));
        if a != b {
            parent[a.max(b)] = a.min(b);
        }
    }
    (0..w.size).map(|l| root(&mut parent, l)).collect()
}

fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

/// Whether the great circles between these pairs of rows stay over water, but for a little of their middle.
fn over_water(bundle: &Bundle, w: &World, pairs: &[(usize, usize)]) -> Vec<bool> {
    let water = bundle.u8s("raster_water");
    let (height, width) = (bundle.shape("raster_water")[0], bundle.shape("raster_water")[1]);
    let mut km: Vec<f64> = w.edges.iter().filter(|e| !e.sea).map(|e| e.km).collect();
    km.sort_by(f64::total_cmp);
    let end = if km.is_empty() { 0.0 } else { (km[(km.len() - 1) / 2] + km[km.len() / 2]) / 2.0 };
    let degrees = 180.0 / std::f64::consts::PI;
    let mut out = Vec::with_capacity(pairs.len());
    for part in pairs.chunks(1024) {
        let angle: Vec<f64> = part
            .iter()
            .map(|&(a, b)| {
                let (p, q) = (w.xyz[a], w.xyz[b]);
                acos(((p[0] * q[0] + p[2] * q[2]) + p[1] * q[1]).clamp(-1.0, 1.0))
            })
            .collect();
        // (as many points along each of these as the longest of them needs)
        let longest = angle.iter().fold(0.0f64, |m, &t| m.max(6371.0 * t));
        let n = (longest / LANE_SAMPLE_KM).ceil() as usize + 1;
        let step = if n > 1 { 1.0 / (n - 1) as f64 } else { 0.0 };
        for (&(a, b), &theta) in part.iter().zip(&angle) {
            let (p, q) = (w.xyz[a], w.xyz[b]);
            let long = 6371.0 * theta;
            let below = sin(theta).max(1e-12);
            let (mut middle, mut land) = (0u32, 0u32);
            for i in 0..n {
                let t = if i + 1 == n && n > 1 { 1.0 } else { i as f64 * step };
                let along = t * long;
                if !(along > end && along < long - end) {
                    continue;
                }
                middle += 1;
                let (wa, wb) = (sin((1.0 - t) * theta) / below, sin(t * theta) / below);
                let v: [f64; 3] = std::array::from_fn(|k| wa * p[k] + wb * q[k]);
                let norm = dot(v, v).sqrt();
                let (x, y, z) = (v[0] / norm, v[1] / norm, v[2] / norm);
                let lat = asin(z.clamp(-1.0, 1.0)) * degrees;
                let lon = atan2(y, x) * degrees;
                let row = (((90.0 - lat) / 180.0 * height as f64) as i64).clamp(0, height as i64 - 1) as usize;
                let col = (((lon + 180.0) / 360.0 * width as f64) as i64).clamp(0, width as i64 - 1) as usize;
                if water[row * width + col] == 0 {
                    land += 1;
                }
            }
            out.push(land as f64 <= LANE_LAND * middle.max(1) as f64);
        }
    }
    out
}

impl Lanes {
    /// The lanes of the world as the bundle has it.
    pub fn build(bundle: &Bundle, w: &World) -> Lanes {
        let shore = shores(w);
        let coast: Vec<usize> = (0..w.size).filter(|&l| w.coast[l]).collect();
        let mut out = Lanes { harbour: Vec::new(), catch: vec![None; w.size], lanes: Vec::new(), shore };
        if coast.len() < 2 {
            return out;
        }
        // harbours: per shore, greedily, river mouths first, at least HARBOUR_KM apart
        let chord = 2.0 * sin(HARBOUR_KM / 6371.0 / 2.0);
        let mut order = coast.clone();
        order.sort_by(|&a, &b| w.river_q[b].total_cmp(&w.river_q[a]).then(a.cmp(&b)));
        let mut boxes: HashMap<(usize, i64, i64, i64), Vec<usize>> = HashMap::new();
        for row in order {
            let p = w.xyz[row];
            let key = p.map(|v| (v / chord).floor() as i64);
            let label = out.shore[row];
            let mut close = false;
            for x in -1..=1 {
                for y in -1..=1 {
                    for z in -1..=1 {
                        if let Some(near) = boxes.get(&(label, key[0] + x, key[1] + y, key[2] + z)) {
                            close |= near.iter().any(|&h| {
                                let d: [f64; 3] = std::array::from_fn(|k| w.xyz[h][k] - p[k]);
                                dot(d, d).sqrt() < chord
                            });
                        }
                    }
                }
            }
            if !close {
                boxes.entry((label, key[0], key[1], key[2])).or_default().push(row);
                out.harbour.push(row);
            }
        }
        out.harbour.sort_unstable();
        let harbour = out.harbour.clone();
        let count = harbour.len();
        let shore_of: Vec<usize> = harbour.iter().map(|&h| out.shore[h]).collect();
        // each coastal row belongs to the nearest harbour of its shore
        let mut by_shore: BTreeMap<usize, Vec<usize>> = BTreeMap::new();
        for (i, &s) in shore_of.iter().enumerate() {
            by_shore.entry(s).or_default().push(i);
        }
        for &row in &coast {
            if let Some(mine) = by_shore.get(&out.shore[row]) {
                let mut best = (f64::NEG_INFINITY, 0);
                for &h in mine {
                    let d = dot(w.xyz[row], w.xyz[harbour[h]]);
                    if d > best.0 {
                        best = (d, h);
                    }
                }
                out.catch[row] = Some(best.1);
            }
        }
        if by_shore.len() < 2 {
            return out;
        }

        // candidate lanes: per harbour, the nearest few harbours of each of its nearest other shores
        let mut area = vec![0.0; w.size];
        for l in 0..w.size {
            area[out.shore[l]] += w.area_km2[l];
        }
        let reach = cos(OCEAN_KM / 6371.0);
        let mut pairs = Vec::new();
        for i in 0..count {
            let near: Vec<f64> = harbour.iter().map(|&h| dot(w.xyz[h], w.xyz[harbour[i]])).collect();
            let mut j: Vec<usize> = (0..count).filter(|&j| near[j] >= reach && shore_of[j] != shore_of[i]).collect();
            if j.is_empty() {
                continue;
            }
            j.sort_by(|&a, &b| shore_of[a].cmp(&shore_of[b]).then(near[b].total_cmp(&near[a])).then(a.cmp(&b)));
            let mut heads = Vec::new();
            let mut ranked = Vec::new();
            let mut rank = 0;
            for (k, &h) in j.iter().enumerate() {
                if k == 0 || shore_of[h] != shore_of[j[k - 1]] {
                    heads.push(h);
                    rank = 0;
                }
                ranked.push((h, rank));
                rank += 1;
            }
            heads.sort_by(|&a, &b| near[b].total_cmp(&near[a]).then(a.cmp(&b)));
            let mut pick: BTreeSet<usize> = heads.iter().take(LANE_NEAREST).map(|&h| shore_of[h]).collect();
            let more: Vec<usize> = heads
                .iter()
                .filter(|&&h| area[shore_of[h]] >= BIG_KM2 && !pick.contains(&shore_of[h]))
                .take(LANE_BIG)
                .map(|&h| shore_of[h])
                .collect();
            pick.extend(more);
            pairs.extend(ranked.iter().filter(|&&(h, r)| r < LANE_TRIES && pick.contains(&shore_of[h])).map(|&(h, _)| (i, h)));
        }
        if pairs.is_empty() {
            return out;
        }
        let rows: Vec<(usize, usize)> = pairs.iter().map(|&(i, j)| (harbour[i], harbour[j])).collect();
        let ok = over_water(bundle, w, &rows);
        // per harbour and shore: the nearest lane that stays over water
        let mut best: BTreeMap<(usize, usize), (f64, usize)> = BTreeMap::new();
        for (&(i, j), ok) in pairs.iter().zip(ok) {
            if !ok {
                continue;
            }
            let (p, q) = (w.xyz[harbour[i]], w.xyz[harbour[j]]);
            let km = 6371.0 * acos(((p[0] * q[0] + p[2] * q[2]) + p[1] * q[1]).clamp(-1.0, 1.0));
            let kept = best.entry((i, shore_of[j])).or_insert((km, j));
            if (km, j) < *kept {
                *kept = (km, j);
            }
        }
        let mut lanes: BTreeMap<(usize, usize), f64> = BTreeMap::new();
        for (&(i, _), &(km, j)) in &best {
            lanes.entry((i.min(j), i.max(j))).or_insert(km);
        }
        out.lanes = lanes
            .into_iter()
            .map(|((a, b), km)| Lane { a, b, km, stage: if km <= SHIP_KM { 2 } else { 3 } })
            .collect();
        out
    }

    /// These lanes (of the base world) on `w`: closed where a harbour has drowned, shores as the land now joins them.
    pub fn changed(&self, w: &World) -> Lanes {
        let mut out = self.clone();
        let lost: Vec<bool> = self.harbour.iter().map(|&h| w.drowned[h]).collect();
        for (l, catch) in out.catch.iter_mut().enumerate() {
            if w.drowned[l] || catch.is_some_and(|h| lost[h]) {
                *catch = None;
            }
        }
        for lane in &mut out.lanes {
            if lost[lane.a] || lost[lane.b] {
                lane.stage = 0;
            }
        }
        out.shore = shores(w);
        out
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Lane { a, b, km, stage });
crate::snap_struct!(Lanes { harbour, catch, lanes, shore });
