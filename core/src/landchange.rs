//! Slow change of the land: glaciers, river deltas and soft coasts (legacy/python/histsim/sim/landchange.py, where the rules are
//! told). What the annals say of it comes with the realms (stage 4).

use std::collections::{BTreeMap, BTreeSet};

use crate::bundle::Bundle;
use crate::climate::Climate;
use crate::maths::exp;
use crate::rng::Draws;
use crate::scenario::Scenario;
use crate::world::{Shape, World};

const ICE_MEMORY: f64 = 120.0;
const ICE_SENSE: f64 = 2.0;
const ICE_RAIN: f64 = 150.0;
const ICE_HIGH: f64 = 1500.0;
const ICE_LAPSE: f64 = 0.0065;
const MARGIN_MIN: f64 = 0.3;
const DELTA_Q: f64 = 5000.0;
const DELTA_RATE: f64 = 0.03;
const DELTA_MAX: f64 = 1.6;
const DELTA_FULL: f64 = 0.97;
const SHELF_M: f64 = 200.0;
const COAST_LOW: f64 = 60.0;
const COAST_EXPOSED: f64 = 0.5;
const COAST_RATE: f64 = 0.015;
const COAST_ODDS: f64 = 0.4;
const COAST_FLOOR: f64 = 0.75;
const DELTA_CELLS: usize = 4;
const DELTA_SIDE: f64 = 0.5;
const DELTA_KM2: f64 = 15.0;
const DELTA_KM2_MAX: f64 = 800.0;
const DROWN_LOW: f64 = 25.0;
const DROWN_RATE: f64 = 0.12;
const DROWN_AT: f64 = 0.1;
const SOFT: [&str; 5] = ["Young sediment", "Sandstone", "Shale & mudstone", "Salt & gypsum", "Limestone"];

pub struct LandChange {
    seed: i64,
    every: i64,
    rate: f64,
    glaciers: bool,
    deltas: bool,
    coasts: bool,
    spread: bool,
    drown: bool,
    /// degrees a row is from its ice coming or going
    margin: Vec<f64>,
    delta_rows: Vec<usize>,
    delta_pull: Vec<f64>,
    coast_rows: Vec<usize>,
    spread_rows: Vec<usize>,
    soft: Vec<bool>,
    shelf: Vec<bool>,
    // the bundle's cells, for deltas that build into the sea
    sea: Vec<bool>,
    sea_depth: Vec<f64>,
    offsets: Vec<usize>,
    index: Vec<usize>,
    cell_area: Vec<f64>,
}

fn floor4(v: f64) -> f64 {
    (v * 1e4).floor() / 1e4
}

impl LandChange {
    /// `base`: the world as the bundle has it. Every change is reckoned from it and the shape so far.
    pub fn new(bundle: &Bundle, w: &World, scenario: &Scenario, seed: i64) -> LandChange {
        let t = &scenario.landchange;
        let size = w.size;
        let margin = (0..size)
            .map(|l| {
                let peak = w.temp_warm[l] - ICE_LAPSE * 0.5 * w.relief_m[l];
                if w.ice[l] { peak.min(-MARGIN_MIN) } else { peak.max(MARGIN_MIN) }
            })
            .collect();
        let sea: Vec<bool> = bundle.u8s("terrain").iter().map(|&t| t == 0).collect();
        let offsets: Vec<usize> = bundle.i32s("neighbor_offsets").iter().map(|&v| v as usize).collect();
        let index: Vec<usize> = bundle.i32s("neighbor_index").iter().map(|&v| v as usize).collect();
        let sea_depth: Vec<f64> = bundle.f32s("elevation_m").iter().map(|&v| -(v as f64)).collect();
        // a shallow shelf: an ocean neighbour of the row shallower than SHELF_M
        let shelf: Vec<bool> = w
            .cells
            .iter()
            .map(|&c| index[offsets[c as usize]..offsets[c as usize + 1]].iter().any(|&n| sea[n] && sea_depth[n] < SHELF_M))
            .collect();
        let q = &w.river_q_open;
        let mouth = |l: usize| w.river_end[l] == 1;
        let delta_rows: Vec<usize> = (0..size)
            .filter(|&l| {
                mouth(l) && q[l] >= DELTA_Q && w.area_km2[l] / w.cell_km2[l].max(1.0) < DELTA_FULL && shelf[l] && !w.ice[l]
            })
            .collect();
        let delta_pull = q.iter().map(|&q| (q / DELTA_Q).min(2.0)).collect();
        let rocks = bundle.legend("rock");
        let soft: Vec<bool> = w
            .rock
            .iter()
            .map(|&r| rocks.get(r as usize).is_some_and(|name| SOFT.contains(name)))
            .collect();
        let coast_rows = (0..size)
            .filter(|&l| {
                w.coast[l] && soft[l] && w.elevation_m[l] < COAST_LOW && w.sea_share[l] >= COAST_EXPOSED
                    && delta_rows.binary_search(&l).is_err() && !w.ice[l]
            })
            .collect();
        let spread_rows = (0..size).filter(|&l| mouth(l) && q[l] >= DELTA_Q && shelf[l] && !w.ice[l]).collect();
        LandChange {
            seed,
            every: t.every as i64,
            rate: t.rate,
            glaciers: t.glaciers,
            deltas: t.deltas,
            coasts: t.coasts,
            spread: t.spread,
            drown: t.drown,
            margin,
            delta_rows,
            delta_pull,
            coast_rows,
            spread_rows,
            soft,
            shelf,
            sea,
            sea_depth,
            offsets,
            index,
            cell_area: bundle.f32s("area_km2").iter().map(|&v| v as f64).collect(),
        }
    }

    /// The temperature anomaly the ice is answering: the climate's, with a memory.
    pub fn lagged(&self, climate: Option<&Climate>, year: i64) -> f64 {
        let Some(climate) = climate else { return 0.0 };
        let (mut total, mut weight) = (0.0, 0.0);
        for back in (0..=(4.0 * ICE_MEMORY) as i64).step_by(10) {
            let y = year - back;
            if y < 0 {
                break;
            }
            let k = exp(-(back as f64) / ICE_MEMORY);
            total += k * climate.anomaly(y).0;
            weight += k;
        }
        if weight != 0.0 { total / weight } else { 0.0 }
    }

    pub fn due(&self, year: i64) -> bool {
        year > 0 && year % self.every == 0
    }

    /// The shape after this year's change. `base` as in `new`; `drowned`: the rows under the sea now. The caller
    /// changes the world where it differs, and moves the people off land the sea took.
    pub fn advance(&self, base: &World, climate: Option<&Climate>, year: i64, shape: &Shape, drowned: &[bool]) -> Shape {
        let mut shape = shape.clone();
        if self.glaciers {
            self.ice(base, climate, year, &mut shape, drowned);
        }
        if year % (2 * self.every) == 0 {
            if self.deltas {
                if self.spread {
                    self.build(base, &mut shape, drowned);
                } else {
                    self.grow(base, &mut shape, drowned);
                }
            }
            if self.coasts {
                if self.drown {
                    self.sink(base, year, &mut shape, drowned);
                } else {
                    self.wear(base, year, &mut shape, drowned);
                }
            }
        }
        shape.ice.sort_unstable();
        shape.delta.sort_by(|a, b| a.0.cmp(&b.0));
        shape.coast.sort_by(|a, b| a.0.cmp(&b.0));
        shape.built.sort_unstable();
        shape
    }

    fn ice_now(base: &World, shape: &Shape) -> Vec<bool> {
        let mut ice = base.ice.clone();
        for &l in &shape.ice {
            ice[l] = !ice[l];
        }
        ice
    }

    fn ice(&self, w: &World, climate: Option<&Climate>, year: i64, shape: &mut Shape, wet: &[bool]) {
        let lag = self.lagged(climate, year);
        let ice = Self::ice_now(w, shape);
        // (per row where there are exported climates: the cold or warm state's geography)
        let local = climate.and_then(|c| c.local_temperature(lag));
        let mut near = vec![false; w.size]; // a row beside ice
        let mut edge = vec![false; w.size]; // an ice row beside ice-free land or the sea
        for e in w.edges.iter().filter(|e| !e.sea) {
            if ice[e.dst as usize] {
                near[e.src as usize] = true;
            }
            if ice[e.src as usize] && !ice[e.dst as usize] {
                edge[e.src as usize] = true;
            }
        }
        let mut flips: BTreeSet<usize> = shape.ice.iter().copied().collect();
        for l in 0..w.size {
            if wet[l] {
                continue;
            }
            let eff = ICE_SENSE * local.as_ref().map_or(lag, |v| v[l]);
            let come = !ice[l] && w.rain_year[l] >= ICE_RAIN && eff < -self.margin[l]
                && (near[l] || w.elevation_m[l] >= ICE_HIGH);
            let go = ice[l] && (edge[l] || w.coast[l]) && eff > -self.margin[l];
            if (come || go) && !flips.remove(&l) {
                flips.insert(l);
            }
        }
        shape.ice = flips.into_iter().collect();
    }

    /// Deltas within their cell.
    fn grow(&self, w: &World, shape: &mut Shape, wet: &[bool]) {
        let mut have: BTreeMap<usize, f64> = shape.delta.iter().copied().collect();
        for &r in self.delta_rows.iter().filter(|&&r| !wet[r]) {
            let ratio = have.get(&r).copied().unwrap_or(1.0);
            let top = DELTA_MAX.min(w.cell_km2[r] * DELTA_FULL / w.area_km2[r]);
            if ratio < top - 1e-9 {
                have.insert(r, floor4(top.min(ratio + DELTA_RATE * self.rate * self.delta_pull[r].sqrt())));
            }
        }
        shape.delta = have.into_iter().collect();
    }

    /// Soft coasts worn a little.
    fn wear(&self, w: &World, year: i64, shape: &mut Shape, wet: &[bool]) {
        let mut have: BTreeMap<usize, f64> = shape.coast.iter().copied().collect();
        let draws = Draws::new(self.seed, "landchange.coast", year / 100, 0);
        for &r in &self.coast_rows {
            if wet[r] || draws.uniform(r as u64) >= COAST_ODDS * self.rate.min(1.0) {
                continue;
            }
            let ratio = have.get(&r).copied().unwrap_or(1.0);
            if ratio > COAST_FLOOR + 1e-9 {
                let new = (ratio - COAST_RATE * (1.0 + (w.sea_share[r] - COAST_EXPOSED))).max(COAST_FLOOR);
                have.insert(r, (new * 1e4).ceil() / 1e4);
            }
        }
        shape.coast = have.into_iter().collect();
    }

    /// The shallowest shallow-shelf sea cell beside the mouth's cell or a cell the delta claimed, not yet taken.
    fn shelf_cell(&self, w: &World, row: usize, mine: &[usize], taken: &BTreeSet<usize>) -> Option<usize> {
        let mut best: Option<(f64, usize)> = None;
        for c in std::iter::once(w.cells[row] as usize).chain(mine.iter().copied()) {
            for &n in &self.index[self.offsets[c]..self.offsets[c + 1]] {
                if !self.sea[n] || taken.contains(&n) || self.sea_depth[n] >= SHELF_M {
                    continue;
                }
                let key = (self.sea_depth[n], n);
                if best.is_none_or(|best| key < best) {
                    best = Some(key);
                }
            }
        }
        best.map(|(_, n)| n)
    }

    /// Deltas that grow past their cell, into the sea (spread).
    fn build(&self, w: &World, shape: &mut Shape, wet: &[bool]) {
        let mut have: BTreeMap<usize, f64> = shape.delta.iter().copied().collect();
        let mut built = shape.built.clone();
        let mut taken: BTreeSet<usize> = built.iter().map(|&(_, c)| c).collect();
        let ice = Self::ice_now(w, shape);
        for &r in self.spread_rows.iter().filter(|&&r| !wet[r]) {
            let area0 = w.area_km2[r];
            let silt = DELTA_KM2 * w.river_q_open[r] / 1000.0;
            let mut g = DELTA_KM2_MAX.min(silt.max(DELTA_RATE * self.delta_pull[r].sqrt() * area0)) * self.rate;
            let mut given = 0.0;
            let sides: BTreeSet<usize> = w
                .edges_from(r)
                .iter()
                .filter(|e| !e.sea)
                .map(|e| e.dst as usize)
                .filter(|&n| self.spread_rows.binary_search(&n).is_err() && w.coast[n] && self.shelf[n] && !ice[n] && !wet[n])
                .collect();
            let room: Vec<(usize, f64)> = sides
                .into_iter()
                .filter_map(|n| {
                    let top = w.cell_km2[n] * DELTA_FULL / w.area_km2[n];
                    (have.get(&n).copied().unwrap_or(1.0) < top - 1e-9).then_some((n, top))
                })
                .collect();
            for &(n, top) in &room {
                let part = DELTA_SIDE * g / room.len() as f64;
                let old = have.get(&n).copied().unwrap_or(1.0);
                let new = floor4(top.min(old + part / w.area_km2[n]));
                if new > old {
                    have.insert(n, new);
                    given += (new - old) * w.area_km2[n];
                }
            }
            g -= given;
            let ratio = have.get(&r).copied().unwrap_or(1.0);
            let mut mine: Vec<usize> = built.iter().filter(|b| b.0 == r).map(|b| b.1).collect();
            let mut cap = w.cell_km2[r] * DELTA_FULL;
            if !mine.is_empty() {
                cap += mine.iter().map(|&c| self.cell_area[c]).sum::<f64>();
            }
            if area0 * ratio + g > cap && mine.len() < DELTA_CELLS {
                if let Some(cell) = self.shelf_cell(w, r, &mine, &taken) {
                    built.push((r, cell));
                    mine.push(cell);
                    taken.insert(cell);
                    cap += self.cell_area[cell];
                }
            }
            let new = floor4(ratio.max((area0 * ratio + g).min(cap) / area0));
            if new > ratio {
                have.insert(r, new);
            }
        }
        shape.delta = have.into_iter().collect();
        shape.built = built;
    }

    /// Soft low coasts that wear down until the sea takes them (drown).
    fn sink(&self, w: &World, year: i64, shape: &mut Shape, wet: &[bool]) {
        let mut have: BTreeMap<usize, f64> = shape.coast.iter().copied().collect();
        let mut gone = wet.to_vec();
        for (&r, &x) in &have {
            if x <= DROWN_AT {
                gone[r] = true;
            }
        }
        let mut near = vec![0u32; w.size];
        for e in w.edges.iter().filter(|e| !e.sea) {
            near[e.src as usize] += gone[e.dst as usize] as u32;
        }
        let ice = Self::ice_now(w, shape);
        let draws = Draws::new(self.seed, "landchange.coast", year / 100, 0);
        for r in 0..w.size {
            let c = w.cells[r] as usize;
            let count = (self.offsets[c + 1] - self.offsets[c]).max(1);
            let share = (w.sea_share[r] + near[r] as f64 / count as f64).min(1.0);
            let delta = self.spread_rows.binary_search(&r).is_ok() || self.delta_rows.binary_search(&r).is_ok();
            if !((w.coast[r] || near[r] > 0) && self.soft[r] && w.elevation_m[r] < COAST_LOW && share >= COAST_EXPOSED)
                || delta || ice[r] || gone[r] || draws.uniform(r as u64) >= COAST_ODDS * self.rate.min(1.0)
            {
                continue;
            }
            let ratio = have.get(&r).copied().unwrap_or(1.0);
            let step = if w.elevation_m[r] < DROWN_LOW { DROWN_RATE } else { COAST_RATE * (1.0 + (share - COAST_EXPOSED)) };
            let mut new = ((ratio - step).max(0.0) * 1e4).ceil() / 1e4;
            if new <= DROWN_AT {
                new = 0.0;
            }
            have.insert(r, new);
        }
        shape.coast = have.into_iter().collect();
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(LandChange { seed, every, rate, glaciers, deltas, coasts, spread, drown, margin, delta_rows, delta_pull, coast_rows, spread_rows, soft, shelf, sea, sea_depth, offsets, index, cell_area });
