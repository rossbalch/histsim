//! A moving climate: slow swings and rare long spells (legacy/python/histsim/sim/climate.py, where the rules are told). A pure
//! function of year and seed, so a replay or a fork is equal by construction.

use std::f64::consts::PI;

use crate::maths::sin;
use crate::peoples::Conditions;
use crate::rng::Draws;
use crate::scenario::Scenario;
use crate::world::World;

const PERIODS: [f64; 3] = [1100.0, 420.0, 180.0];
const SWING: [f64; 3] = [0.9, 0.5, 0.25]; // degrees, at amplitude 1
const RAIN_PERIODS: [f64; 2] = [700.0, 260.0];
const RAIN_SWING: [f64; 2] = [0.10, 0.06]; // share of the rain
const SPELL_P: f64 = 0.14; // per century
const SPELL_YEARS: (i64, i64) = (30, 90);
const COLD_GAIN: f64 = 0.12;
const HOT_LOSS: f64 = 0.06;
const DRY_GAIN: f64 = 1.2;
const WILD: f64 = 0.5; // gathering feels it this much as farming does
const FLOOR: f64 = 0.5;
const CEIL: f64 = 1.4;

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Kind {
    Cold,
    Warm,
    Dry,
    Wet,
}

#[derive(Debug, Clone, Copy)]
pub struct Spell {
    pub kind: Kind,
    pub start: i64,
    pub end: i64,
    pub degrees: f64,
    pub rain: f64,
}

/// Exported climate states in rising order of their global anomaly, and the blend at anomaly 0.
struct States {
    dts: Vec<f64>,
    temp: Vec<f64>, // (state, rows)
    rain: Vec<f64>,
    temp0: Vec<f64>,
    rain0: Vec<f64>,
}

impl States {
    /// (temperature, rain) per row at global anomaly dt, blended between the bracketing states.
    fn blend(&self, rows: usize, dt: f64) -> (Vec<f64>, Vec<f64>) {
        let d = &self.dts;
        let state = |k: usize| (&self.temp[k * rows..(k + 1) * rows], &self.rain[k * rows..(k + 1) * rows]);
        let beyond = |k: usize| {
            let (t, r) = state(k);
            (t.iter().map(|&t| t + (dt - d[k])).collect(), r.to_vec())
        };
        if dt <= d[0] {
            return beyond(0);
        }
        if dt >= d[d.len() - 1] {
            return beyond(d.len() - 1);
        }
        let k = d.partition_point(|&x| x <= dt) - 1;
        let x = (dt - d[k]) / (d[k + 1] - d[k]).max(1e-9);
        let ((t0, r0), (t1, r1)) = (state(k), state(k + 1));
        (
            (0..rows).map(|l| (1.0 - x) * t0[l] + x * t1[l]).collect(),
            (0..rows).map(|l| (1.0 - x) * r0[l] + x * r1[l]).collect(),
        )
    }
}

pub struct Climate {
    seed: i64,
    amplitude: f64,
    phase: [f64; 5],
    cold: Vec<f64>,
    hot: Vec<f64>,
    dry: Vec<f64>,
    states: Option<States>,
    /// taken off every year's anomaly, where the history starts in the bundle's own climate
    zero: (f64, f64),
}

impl Climate {
    pub fn new(world: &World, scenario: &Scenario, seed: i64) -> Climate {
        let draws = Draws::new(seed, "climate.phase", 0, 0);
        let mut climate = Climate {
            seed,
            amplitude: scenario.climate.amplitude,
            phase: std::array::from_fn(|i| draws.uniform(i as u64) * 2.0 * PI),
            cold: Vec::new(),
            hot: Vec::new(),
            dry: Vec::new(),
            states: None,
            zero: (0.0, 0.0),
        };
        climate.reland(world);
        if scenario.climate.anchor || climate.states.is_some() {
            climate.zero = climate.raw(0);
        }
        climate
    }

    pub fn reland(&mut self, world: &World) {
        let t = &world.temp_year;
        self.cold = t.iter().map(|&t| ((10.0 - t) / 12.0).clamp(0.0, 1.0)).collect();
        self.hot = t.iter().map(|&t| ((t - 24.0) / 8.0).clamp(0.0, 1.0)).collect();
        self.dry = world.rain_year.iter().map(|&r| (1.0 - r / 900.0).clamp(0.0, 1.0)).collect();
        self.states = world.states.as_ref().filter(|s| s.dt.len() >= 2).map(|s| {
            let rows = world.size;
            let mut order: Vec<usize> = (0..s.dt.len()).collect();
            order.sort_by(|&a, &b| s.dt[a].total_cmp(&s.dt[b]));
            let sorted = |v: &[f64]| order.iter().flat_map(|&k| v[k * rows..(k + 1) * rows].iter().copied()).collect();
            let mut states = States {
                dts: order.iter().map(|&k| s.dt[k]).collect(),
                temp: sorted(&s.temp),
                rain: sorted(&s.rain),
                temp0: Vec::new(),
                rain0: Vec::new(),
            };
            (states.temp0, states.rain0) = states.blend(rows, 0.0);
            states
        });
    }

    /// The spell that begins in century c, if one does.
    fn century(&self, c: i64) -> Option<Spell> {
        let draws = Draws::new(self.seed, "climate.spell", c, 0);
        let u: [f64; 5] = std::array::from_fn(|i| draws.uniform(i as u64));
        if u[0] >= SPELL_P {
            return None;
        }
        let kind = [Kind::Cold, Kind::Warm, Kind::Dry, Kind::Wet][((u[1] * 4.0) as usize).min(3)];
        let start = c * 100 + (u[2] * 100.0) as i64;
        let length = SPELL_YEARS.0 + (u[3] * (SPELL_YEARS.1 - SPELL_YEARS.0) as f64) as i64;
        let size = u[4];
        let (degrees, rain) = match kind {
            Kind::Cold => (-(1.2 + 1.4 * size), -0.08),
            Kind::Warm => (0.8 + 0.8 * size, 0.03),
            Kind::Dry => (0.3 * size, -(0.18 + 0.12 * size)),
            Kind::Wet => (-0.2 * size, 0.15 + 0.12 * size),
        };
        Some(Spell { kind, start, end: start + length, degrees, rain })
    }

    fn raw(&self, year: i64) -> (f64, f64) {
        let y = year as f64;
        let waves = |sizes: &[f64], periods: &[f64], first: usize| {
            let sum = sizes.iter().zip(periods).enumerate();
            sum.fold(0.0, |acc, (i, (a, p))| acc + a * sin(2.0 * PI * y / p + self.phase[first + i])) * self.amplitude
        };
        let mut dt = waves(&SWING, &PERIODS, 0);
        let mut dr = waves(&RAIN_SWING, &RAIN_PERIODS, PERIODS.len());
        for c in [year / 100 - 1, year / 100] {
            if c < 0 {
                continue;
            }
            if let Some(s) = self.century(c) {
                // eased in over the first quarter and out over the last
                let x = (year - s.start) as f64 / (s.end - s.start) as f64;
                let ease = if x <= 0.0 || x >= 1.0 { 0.0 } else { (4.0 * x).min(4.0 * (1.0 - x)).min(1.0) };
                let e = ease * self.amplitude;
                dt += s.degrees * e;
                dr += s.rain * e;
            }
        }
        (dt, dr)
    }

    /// (degrees, share of rain) in this year (less year 0's where anchored).
    pub fn anomaly(&self, year: i64) -> (f64, f64) {
        let (dt, dr) = self.raw(year);
        (dt - self.zero.0, dr - self.zero.1)
    }

    /// Every spell that began by year `until`.
    pub fn spells(&self, until: i64) -> Vec<Spell> {
        (0..=until / 100).filter_map(|c| self.century(c)).filter(|s| s.start <= until).collect()
    }

    /// Degrees each row changes by at global anomaly `dt`, where the bundle has climate states.
    pub fn local_temperature(&self, dt: f64) -> Option<Vec<f64>> {
        let s = self.states.as_ref()?;
        Some(s.blend(self.cold.len(), dt).0.iter().zip(&s.temp0).map(|(t, t0)| t - t0).collect())
    }

    /// (farm, wild) multipliers over the world's rows for this year.
    pub fn factors(&self, year: i64) -> (Vec<f64>, Vec<f64>) {
        let (dt, dr) = self.anomaly(year);
        let rows = self.cold.len();
        // with climate states, a cold age has the geography of the cold state instead of one uniform shift
        let local = self.states.as_ref().map(|s| (s, s.blend(rows, dt)));
        let mut farm = Vec::with_capacity(rows);
        let mut wild = Vec::with_capacity(rows);
        for l in 0..rows {
            let (dt, dr) = match &local {
                None => (dt, dr),
                Some((s, (t, r))) => (t[l] - s.temp0[l], r[l] / s.rain0[l].max(1.0) - 1.0 + dr),
            };
            let f = 1.0 + dt * (COLD_GAIN * self.cold[l] - HOT_LOSS * self.hot[l]) + dr * DRY_GAIN * self.dry[l];
            farm.push(f.clamp(FLOOR, CEIL));
            wild.push((1.0 + WILD * (f - 1.0)).clamp(FLOOR, CEIL));
        }
        (farm, wild)
    }

    pub fn apply(&self, world: &World, year: i64, conditions: &mut Conditions) {
        let (farm, wild) = self.factors(year);
        for l in 0..farm.len() {
            if world.drowned[l] {
                conditions.farm_factor[l] = 1.0;
                conditions.wild_factor[l] = 1.0;
            } else {
                conditions.farm_factor[l] *= farm[l];
                conditions.wild_factor[l] *= wild[l];
            }
        }
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_plain_enum!(Kind { Cold = 0, Warm = 1, Dry = 2, Wet = 3 });
crate::snap_struct!(Spell { kind, start, end, degrees, rain });
crate::snap_struct!(States { dts, temp, rain, temp0, rain0 });
crate::snap_struct!(Climate { seed, amplitude, phase, cold, hot, dry, states, zero });
