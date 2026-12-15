//! The field of magic: where it lies, the strain its use builds, and the scars of wild surges (legacy/python/histsim/sim/magic.py).

use crate::bundle::Bundle;
use crate::maths::{acos, cos, exp, sin};
use crate::scenario::Scenario;
use crate::world::World;

const HOTSPOT_KM: f64 = 500.0;
const GLOW_KM_MIN: f64 = 150.0;
const GLOW_KM_MAX: f64 = 800.0;
const GLOW_PASSES: usize = 80;
const THRESHOLD_MIN: f64 = 0.05;
const THRESHOLD_MAX: f64 = 0.50;
const VOLCANO_FIELD: f64 = 0.9;
const EVERY: i64 = 5;
const USE_REF: f64 = 0.5;
const BUILD: f64 = 0.01;
const DECAY: f64 = 0.02;
const NEIGHBOUR_SHARE: f64 = 0.5;
const BONUS: f64 = 0.3;
const STRAIN_DULLS: f64 = 0.6;
const RISK_BACKGROUND: f64 = 0.004;
const SCAR_KM: f64 = 1.5;
use crate::maths::EARTH_KM;
const BOUNDARY_FIELD: [(&str, f64); 5] =
    [("ridge", 0.5), ("transform", 0.4), ("trench", 0.7), ("arc", 0.9), ("collision", 0.6)];
const ROCK_FIELD: [(&str, f64); 4] = [("basalt", 0.35), ("andesite", 0.4), ("ophiolite", 0.6), ("greenstone", 0.5)];

#[derive(Debug, Clone, Copy)]
pub struct Scar {
    pub row: usize,
    pub radius_km: f64,
    pub delta: f64,
}

pub struct Magic {
    pub enabled: bool,
    abundance: f64,
    pub power: f64,
    cost: f64,
    volatility: f64,
    affinity: Vec<f64>,
    /// (rows) the field the land was born with, what surges have changed, and the two together
    pub base: Vec<f64>,
    pub shift: Vec<f64>,
    pub strength: Vec<f64>,
    pub strain: Vec<f32>,
    pub scars: Vec<Scar>,
    pub year: i64,
}

fn field(bundle: &Bundle, w: &World, abundance: f64) -> Vec<f64> {
    let mut raw = vec![0.0f64; w.size];
    for (key, table) in [("boundary", &BOUNDARY_FIELD[..]), ("rock", &ROCK_FIELD[..])] {
        let lookup: Vec<f64> = bundle
            .legend(key)
            .iter()
            .map(|name| {
                let name = name.to_lowercase();
                table.iter().filter(|(k, _)| name.contains(k)).map(|&(_, v)| v).fold(0.0, f64::max)
            })
            .collect();
        let codes = bundle.u8s(key);
        for (l, &cell) in w.cells.iter().enumerate() {
            let at = (codes[cell as usize] as usize).min(lookup.len().saturating_sub(1));
            raw[l] = raw[l].max(lookup.get(at).copied().unwrap_or(0.0));
        }
    }
    for (raw, &v) in raw.iter_mut().zip(&w.volcano) {
        *raw = raw.max(VOLCANO_FIELD * v.clamp(0.0, 1.0));
    }
    let radians = std::f64::consts::PI / 180.0;
    for spot in bundle.manifest["hotspots"].as_array().into_iter().flatten() {
        let (la, lo) =
            (spot["lat"].as_f64().unwrap_or(0.0) * radians, spot["lon"].as_f64().unwrap_or(0.0) * radians);
        let p = [cos(la) * cos(lo), cos(la) * sin(lo), sin(la)];
        let strength = spot["strength"].as_f64().unwrap_or(1.0).clamp(0.0, 1.0);
        for (l, raw) in raw.iter_mut().enumerate() {
            let at = w.xyz[l];
            let km = EARTH_KM * acos((at[0] * p[0] + at[1] * p[1] + at[2] * p[2]).clamp(-1.0, 1.0));
            *raw = raw.max(strength * exp(-((km / HOTSPOT_KM) * (km / HOTSPOT_KM))));
        }
    }
    // glow outward along the land's edges: each row takes the most of its neighbours' field, faded by distance
    let glow_km = GLOW_KM_MIN + (GLOW_KM_MAX - GLOW_KM_MIN) * abundance;
    let fade: Vec<f64> = w.edges.iter().map(|e| exp(-e.km / glow_km)).collect();
    let mut field = raw;
    for _ in 0..GLOW_PASSES {
        let mut changed = false;
        let new: Vec<f64> = (0..w.size)
            .map(|l| {
                let mut best = field[l];
                for e in w.edge_start[l]..w.edge_start[l + 1] {
                    best = best.max(field[w.edges[e].dst as usize] * fade[e]);
                }
                changed |= best != field[l];
                best
            })
            .collect();
        field = new;
        if !changed {
            break;
        }
    }
    let threshold = THRESHOLD_MAX + (THRESHOLD_MIN - THRESHOLD_MAX) * abundance;
    field.iter().map(|&v| ((v - threshold) / (1.0 - threshold)).clamp(0.0, 1.0)).collect()
}

impl Magic {
    /// `w`: the world as the history began (the field is the land's from the start).
    pub fn new(bundle: &Bundle, w: &World, scenario: &Scenario) -> Magic {
        let dials = &scenario.magic;
        let base = field(bundle, w, dials.abundance);
        Magic {
            enabled: dials.enabled,
            abundance: dials.abundance,
            power: dials.strength,
            cost: dials.cost,
            volatility: dials.volatility,
            affinity: scenario.species.iter().map(|s| s.magic_affinity).collect(),
            shift: vec![0.0; w.size],
            strength: base.clone(),
            strain: vec![0.0; w.size],
            scars: Vec::new(),
            year: 0,
            base,
        }
    }

    pub fn abundance(&self) -> f64 {
        self.abundance
    }

    pub fn step(&mut self, w: &World, year: i64, pop: &[f64]) {
        self.year = year;
        if !self.enabled || year % EVERY != 0 {
            return;
        }
        let rows = w.size;
        let mut users = vec![0.0; rows];
        for (part, &affinity) in pop.chunks(rows).zip(&self.affinity) {
            for (u, p) in users.iter_mut().zip(part) {
                *u += p * affinity;
            }
        }
        for l in 0..rows {
            users[l] = users[l] / w.area_km2[l] * self.strength[l];
        }
        for l in 0..rows {
            let edges = &w.edges[w.edge_start[l]..w.edge_start[l + 1]];
            let near: f64 = edges.iter().map(|e| users[e.dst as usize]).sum::<f64>() / (edges.len().max(1) as f64);
            let used = (1.0 - NEIGHBOUR_SHARE) * users[l] + NEIGHBOUR_SHARE * near;
            let strain = self.strain[l] as f64;
            let build = BUILD * (2.0 * self.cost) * used / USE_REF;
            let new = strain + EVERY as f64 * (build * (1.0 - strain) - DECAY * strain);
            self.strain[l] = new.clamp(0.0, 1.0) as f32;
        }
    }

    /// (species, rows) multiplier on each species' support from magic; all ones when magic is off.
    pub fn species_factor(&self) -> Vec<f64> {
        let rows = self.strength.len();
        if !self.enabled {
            return vec![1.0; self.affinity.len() * rows];
        }
        let gain: Vec<f64> = (0..rows)
            .map(|l| BONUS * (2.0 * self.power) * self.strength[l] * (1.0 - STRAIN_DULLS * self.strain[l] as f64))
            .collect();
        self.affinity.iter().flat_map(|&a| gain.iter().map(move |&g| 1.0 + a * g)).collect()
    }

    /// (rows) 0 to about 2: how prone each row is to wild surges and curse winters.
    pub fn risk(&self, w: &World) -> Vec<f64> {
        (0..self.strength.len())
            .map(|l| {
                if !self.enabled || w.drowned[l] {
                    return 0.0;
                }
                let strain = self.strain[l] as f64;
                self.strength[l] * (RISK_BACKGROUND + strain * strain) * (2.0 * self.volatility)
            })
            .collect()
    }

    /// A wild surge: the field round `row` changes for good and the strain there is released. Returns the strain
    /// released per row.
    pub fn surge(&mut self, w: &World, row: usize, radius_km: f64, delta: f64) -> Vec<f64> {
        let scar = Scar { row, radius_km, delta };
        self.scars.push(scar);
        let weight = self.mark(w, &scar);
        let mut released = vec![0.0; weight.len()];
        for l in 0..weight.len() {
            let strain = self.strain[l] as f64;
            released[l] = strain * 0.9 * weight[l];
            self.strain[l] = (strain - released[l]).clamp(0.0, 1.0) as f32;
        }
        released
    }

    fn mark(&mut self, w: &World, scar: &Scar) -> Vec<f64> {
        let at = w.xyz[scar.row];
        let weight: Vec<f64> = (0..self.strength.len())
            .map(|l| {
                let p = w.xyz[l];
                let km = EARTH_KM * acos((p[0] * at[0] + p[1] * at[1] + p[2] * at[2]).clamp(-1.0, 1.0));
                let far = km / (scar.radius_km * SCAR_KM);
                let v = exp(-(far * far));
                if v < 0.01 { 0.0 } else { v }
            })
            .collect();
        for l in 0..weight.len() {
            self.shift[l] += scar.delta * weight[l];
            self.strength[l] = (self.base[l] + self.shift[l]).clamp(0.0, 1.0);
        }
        weight
    }

    /// The scars of a saved history, laid on the field again.
    pub fn restore(&mut self, w: &World, scars: &[Scar]) {
        self.scars = scars.to_vec();
        self.shift.fill(0.0);
        self.strength = self.base.clone();
        for scar in scars {
            self.mark(w, scar);
        }
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Scar { row, radius_km, delta });
crate::snap_struct!(Magic { enabled, abundance, power, cost, volatility, affinity, base, shift, strength, strain, scars, year });
