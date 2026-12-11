//! Woods: how much of each place's woodland has been cleared, and what that costs (histsim/sim/woods.py, where the
//! rules are told). What it tells in the annals needs realms: stage 4.

use crate::bundle::Bundle;
use crate::maths::exp;
use crate::peoples::Conditions;
use crate::scenario::Scenario;
use crate::world::World;

const FIELD_KM2: f64 = 0.2; // land a farmer keeps open, at clearing 1
const FUEL_KM2: f64 = 0.01; // ... and a gatherer
const CLEAR_YEARS: f64 = 40.0;
const REGROW_YEARS: f64 = 150.0;
const WOOD_RAIN: f64 = 300.0;
const FORAGE_LOST: f64 = 0.5;
const HOME_LOST: f64 = 0.5;
const WOODLAND_BELOW: f64 = 0.6;

pub struct Woods {
    rate: Vec<f64>,
    pub need: Vec<f64>,
    /// (rows) share of the woods felled (kept as 32-bit numbers, as Python keeps it)
    pub cleared: Vec<f32>,
    pub wooded: Vec<bool>,
}

impl Woods {
    pub fn new(bundle: &Bundle, world: &World, scenario: &Scenario) -> Woods {
        let rate: Vec<f64> = scenario.species.iter().map(|s| s.clearing).collect();
        let need = rate.iter().map(|&r| ((WOODLAND_BELOW - r) / WOODLAND_BELOW).clamp(0.0, 1.0)).collect();
        // a forest climate (Koppen A, C, D) with rain enough carries woods
        let forest: Vec<bool> = bundle.legend("koppen").iter().map(|n| n.starts_with(['A', 'C', 'D'])).collect();
        let kind = bundle.u8s("koppen");
        let wooded = (0..world.size)
            .map(|l| forest[(kind[world.cells[l] as usize] as usize).min(forest.len() - 1)] && world.rain_year[l] > WOOD_RAIN)
            .collect();
        Woods { rate, need, cleared: vec![0.0; world.size], wooded }
    }

    /// share of a place that had woods and has lost them; 0 where none would grow
    pub fn gone(&self, row: usize) -> f64 {
        if self.wooded[row] { self.cleared[row] as f64 } else { 0.0 }
    }

    pub fn apply(&self, conditions: &mut Conditions) {
        let rows = self.cleared.len();
        let gone: Vec<f64> = (0..rows).map(|l| self.gone(l)).collect();
        if gone.iter().all(|&g| g == 0.0) {
            return;
        }
        // (in 32-bit numbers, as Python works this one out)
        conditions.standing_forage = Some(gone.iter().map(|&g| (1.0 - FORAGE_LOST as f32 * g as f32) as f64).collect());
        if self.need.iter().any(|&n| n != 0.0) {
            let mut home: Vec<f64> =
                self.need.iter().flat_map(|n| gone.iter().map(move |g| 1.0 - HOME_LOST * n * g)).collect();
            if let Some(standing) = &conditions.standing {
                for (h, s) in home.iter_mut().zip(standing) {
                    *h *= s;
                }
            }
            conditions.standing = Some(home);
        }
    }

    /// A year of felling and regrowth. `pop`, `farming`: (species, rows).
    pub fn step(&mut self, world: &World, pop: &[f64], farming: &[f32]) {
        let rows = self.cleared.len();
        let (fuel, field) = (FUEL_KM2 as f32, (FIELD_KM2 - FUEL_KM2) as f32);
        for l in 0..rows {
            let taken: f64 = (0..self.rate.len())
                .map(|s| self.rate[s] * (pop[s * rows + l] * (fuel + field * farming[s * rows + l]) as f64))
                .sum();
            let target = 1.0 - exp(-taken / world.area_km2[l]);
            let now = self.cleared[l] as f64;
            let years = if target > now { CLEAR_YEARS } else { REGROW_YEARS };
            self.cleared[l] += ((target - now) / years) as f32;
        }
    }
}
