//! Woods: how much of each place's woodland has been cleared, and what that costs (legacy/python/histsim/sim/woods.py, where the
//! rules are told). What it tells in the annals needs realms: stage 4.

use std::collections::BTreeMap;

use serde_json::json;

use crate::annals::Record;
use crate::bundle::Bundle;
use crate::maths::exp;
use crate::peoples::Conditions;
use crate::realms::{round_to, Realms};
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
const WOODLAND: f64 = 0.5; // need from which a people counts as a woodland people
const TELL_EVERY: i64 = 10; // years between looks for something worth telling
const BARE: f64 = 0.5; // a realm's woods are "gone" above this much cleared ...
const GROWN: f64 = 0.25; // ... and "back" below this
const REALM_KM2: f64 = 20000.0; // ... if it had at least this much woodland
const HOME_PEOPLE: f64 = 200.0; // a woodland people counts as living in a place from this many

pub struct Woods {
    rate: Vec<f64>,
    pub need: Vec<f64>,
    /// (rows) share of the woods felled (kept as 32-bit numbers, as Python keeps it)
    pub cleared: Vec<f32>,
    pub wooded: Vec<bool>,
    /// what has been told in the annals: "realm:r", or "people:r:s", → the annal
    pub told: BTreeMap<String, usize>,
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
        Woods { rate, need, cleared: vec![0.0; world.size], wooded, told: BTreeMap::new() }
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

    /// Annals, every TELL_EVERY years: a realm's woods gone, or grown back; a woodland people's woods felled by another
    /// people's realm. `territory`: the town whose country each place is.
    pub fn tell(&mut self, world: &World, year: i64, realms: &mut Realms, territory: &[Option<usize>], pop: &[f64], species: &[String]) {
        if year % TELL_EVERY != 0 {
            return;
        }
        let rows = world.size;
        let of: Vec<i64> = (0..rows)
            .map(|l| territory.get(l).copied().flatten().and_then(|t| realms.owner.get(t)).copied().unwrap_or(-1))
            .collect();
        let count = realms.realms.len();
        let wood: Vec<f64> = (0..rows).map(|l| if self.wooded[l] { world.area_km2[l] } else { 0.0 }).collect();
        let (mut total, mut felled) = (vec![0.0; count], vec![0.0; count]);
        for l in (0..rows).filter(|&l| of[l] >= 0 && (of[l] as usize) < count) {
            total[of[l] as usize] += wood[l];
            felled[of[l] as usize] += wood[l] * self.cleared[l] as f64;
        }
        for r in 0..count {
            if realms.realms[r].ended.is_some() || total[r] < REALM_KM2 {
                continue;
            }
            let share = felled[r] / total[r];
            let key = format!("realm:{r}");
            if share >= BARE && !self.told.contains_key(&key) {
                let id = realms.annals.add(Record { year, kind: "woods_felled", realms: vec![r], figures: json!({"share": round_to(share, 2)}), ..Default::default() });
                self.told.insert(key, id);
            } else if share <= GROWN && self.told.contains_key(&key) {
                let cause = self.told.remove(&key).into_iter().collect();
                realms.annals.add(Record { year, kind: "woods_returned", realms: vec![r], figures: json!({"share": round_to(share, 2)}), causes: cause, ..Default::default() });
            }
        }
        for s in (0..self.need.len()).filter(|&s| self.need[s] >= WOODLAND) {
            let home: Vec<usize> = (0..rows).filter(|&l| of[l] >= 0 && (of[l] as usize) < count && self.wooded[l] && pop[s * rows + l] >= HOME_PEOPLE).collect();
            if home.is_empty() {
                continue;
            }
            let (mut there, mut gone) = (vec![0.0; count], vec![0.0; count]);
            for &l in &home {
                there[of[l] as usize] += world.area_km2[l];
                gone[of[l] as usize] += world.area_km2[l] * self.cleared[l] as f64;
            }
            for r in (0..count).filter(|&r| there[r] > 0.0) {
                let key = format!("people:{r}:{s}");
                let realm = &realms.realms[r];
                if realm.ended.is_none() && !self.told.contains_key(&key) && gone[r] / there[r] >= BARE && self.need[realm.species] < WOODLAND {
                    let id = realms.annals.add(Record { year, kind: "woods_taken", realms: vec![r],
                        figures: json!({"people": species.get(s).cloned().unwrap_or_default(), "species": s}), ..Default::default() });
                    self.told.insert(key, id);
                }
            }
        }
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Woods { rate, need, cleared, wooded, told });
