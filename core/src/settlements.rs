//! Settlements: places where people gather, emerging from the population (legacy/python/histsim/sim/settlements.py, where the rules
//! are told). Naming them needs the languages (stage 5); what a realm's rule does to their growth is handed in.

use std::collections::BTreeSet;

use crate::bundle::Bundle;
use crate::maths::{acos, atan2, cos, exp, log, log1p, pow, sin};
use crate::peoples::Peoples;
use crate::rng::Draws;
use crate::scenario::Scenario;
use crate::world::World;

pub const EVERY: i64 = 5;
const NEAR_WEIGHT: f64 = 0.5;
const REACH_KM2: f64 = 10000.0;
const URBAN_BASE: f64 = 0.025;
const DENSITY_REF: f64 = 4.0;
const SCALE_POWER: f64 = 0.35;
const HALL_TOWN: f64 = 0.3;
const URBAN_MAX: f64 = 0.35;
const FARM_FLOOR: f64 = 0.08;
const TRADE_GAIN: f64 = 0.5;
const MARKET_GAIN: f64 = 1.0;
const MARKET_REF: f64 = 1.0e6;
const HEALTH_SIZE: f64 = 0.3;
const WEALTH_GAIN: f64 = 0.6;
const MARKET_POWER: f64 = 0.5;
const FORTUNE_SD: f64 = 0.6;
const FORTUNE_YEARS: f64 = 500.0;
const FOUND_MIN: f64 = 300.0;
// Added parts [DA], no measured source: mechanisms.claims (hubs for sparse woodland and steppe peoples) and
// mechanisms.confederacies (hubs where herders gather on dry grass, of any people).
const SPARSE_HOLD: f64 = 0.12;
const SPARSE_MIN: f64 = 0.4;
const HERD_HOLD: f64 = 0.1;
const HERD_MIN: f64 = 0.4;
/// grass for herds: rain in this band (mm a year) and not frozen
pub const STEPPE_RAIN: [f64; 2] = [200.0, 650.0];
pub const ABANDON: f64 = 100.0;
const RELAX: f64 = 0.25;
const RELAX_DOWN: f64 = 0.4;
const SPACING_KM: f64 = 70.0;
const SPACING_WEAK_KM: f64 = 50.0;
const MOST_LIVING: usize = 4000;
const PASS_ELEVATION: f64 = 600.0;
const RIVER_MIN: f64 = 50.0;
const BLIGHT_YEARS: f64 = 40.0;
const BLIGHT_MAX: f64 = 6.0;
const BLIGHT_GAIN: f64 = 2.0;
const RESETTLE_BLIGHT: f64 = 0.3;
const DESTROY_BLIGHT: f64 = 2.5;
const SOIL_TOWN: f64 = 1.35;
const SOIL_SURPLUS: f64 = 2.0;
const COLONY_FORTUNE: f64 = 5.0;
use crate::maths::EARTH_KM;

/// What struck a place, as whoever struck it told it.
#[derive(Debug, Clone, PartialEq)]
pub struct Cause {
    pub kind: String,
    pub event: Option<i64>,
    /// its line in the annals
    pub annal: Option<i64>,
    /// the realm that did it, and the realm it came from
    pub realm: Option<i64>,
    pub from: Option<i64>,
}

#[derive(Debug, Clone)]
pub struct Shock {
    pub cause: Cause,
    pub year: i64,
    pub loss: f64,
}

/// Why a ruin was last abandoned.
#[derive(Debug, Clone)]
pub struct Fell {
    pub year: i64,
    pub cause: String,
    pub shock: Option<Shock>,
    /// (for a place destroyed outright, the cause alone)
    pub struck_by: Option<Cause>,
    pub peak: f64,
    pub peak_year: i64,
    /// country, soil, trade, fortune, blight (empty for a place destroyed outright)
    pub drops: Vec<f64>,
}

#[derive(Debug, Clone)]
pub struct Drowned {
    pub year: i64,
    pub event: i64,
    pub rose: Option<i64>,
}

#[derive(Debug, Clone, Default)]
pub struct Town {
    pub row: usize,
    pub founded: i64,
    /// -1 while lived in
    pub abandoned: i64,
    /// -1 if never
    pub resettled: i64,
    pub species: usize,
    pub size: f64,
    pub trade: f64,
    pub market: f64,
    pub wealth: f64,
    pub health: f64,
    pub fortune: f64,
    pub blight: f64,
    pub shock: Option<Shock>,
    pub fell: Option<Fell>,
    /// at its greatest: size, year, then the logs of its aim's parts (country, trade, market, fortune, soil)
    pub peak: [f64; 7],
    pub drowned: Option<Drowned>,
    pub why: Option<String>,
}

impl Town {
    pub fn living(&self) -> bool {
        self.abandoned < 0
    }
}

/// The people as a town's step sees them. `pop`, `farming`: (species, rows).
pub struct Folk<'a> {
    pub pop: &'a [f64],
    pub farming: &'a [f32],
    pub soil: Option<&'a [f64]>,
    /// share of each living in halls under the mountains
    pub below: Option<&'a [f64]>,
}

pub struct Settlements {
    seed: i64,
    rows: usize,
    species: usize,
    spacing: usize,
    spacing_weak: usize,
    pub falls: bool,
    hold: Vec<f64>,
    town_min: Vec<f64>,
    sparse: bool,
    /// herders' hubs on dry grass (mechanisms.confederacies)
    herds: bool,
    steppe: Vec<bool>,
    // the land
    start: Vec<usize>,
    dst: Vec<usize>,
    reach_km2: Vec<f64>,
    pub favour: Vec<f64>,
    luck: Vec<f64>,
    // the places
    pub towns: Vec<Town>,
    /// living place and ruin at each row
    pub at_row: Vec<Option<usize>>,
    pub ruin_row: Vec<Option<usize>>,
    pub year: i64,
    /// destroyed or drowned this year, for the engine
    pub gone_now: Vec<usize>,
}

fn argmax_species(pop: &[f64], rows: usize, row: usize) -> usize {
    let mut best = 0;
    for s in 1..pop.len() / rows {
        if pop[s * rows + row] > pop[best * rows + row] {
            best = s;
        }
    }
    best
}

impl Settlements {
    /// `base`: the world as the bundle has it (the spacing of places is the mesh's, whatever the sea does).
    pub fn new(bundle: &Bundle, base: &World, scenario: &Scenario, seed: i64) -> Settlements {
        let mut km: Vec<f64> = base.edges.iter().filter(|e| !e.sea).map(|e| e.km).collect();
        km.sort_by(f64::total_cmp);
        let step = if km.is_empty() { 1.0 } else { (km[(km.len() - 1) / 2] + km[km.len() / 2]) / 2.0 };
        let spacing = ((SPACING_KM / step).round_ties_even() as usize).max(1);
        let m = &scenario.mechanisms;
        // a woodland or steppe people that names no hold of its own gathers in hubs when claims are on
        let hubs = |s: &crate::scenario::Species| m.claims && s.hold == 0.0 && matches!(s.settlement_style(), "sylvan" | "steppe");
        let hold: Vec<f64> = scenario.species.iter().map(|s| if hubs(s) { SPARSE_HOLD } else { s.hold }).collect();
        let town_min: Vec<f64> =
            scenario.species.iter().map(|s| if hubs(s) && s.town_min == 1.0 { SPARSE_MIN } else { s.town_min.max(0.05) }).collect();
        let herds = m.confederacies;
        let steppe: Vec<bool> = (0..base.size)
            .map(|l| herds && base.rain_year[l] >= STEPPE_RAIN[0] && base.rain_year[l] < STEPPE_RAIN[1] && !base.ice[l])
            .collect();
        let sparse = herds || hold.iter().any(|&h| h > 0.0) || town_min.iter().any(|&t| t != 1.0);
        let draws = Draws::new(seed, "settlements.luck", 0, 0);
        let mut s = Settlements {
            seed,
            rows: base.size,
            species: scenario.species.len(),
            spacing,
            spacing_weak: spacing.min(((SPACING_WEAK_KM / step).round_ties_even() as usize).max(1)),
            falls: scenario.kingdoms.enabled,
            hold,
            town_min,
            sparse,
            herds,
            steppe,
            start: Vec::new(),
            dst: Vec::new(),
            reach_km2: Vec::new(),
            favour: Vec::new(),
            luck: (0..base.size).map(|l| 0.6 + (1.4 - 0.6) * draws.uniform(l as u64)).collect(),
            towns: Vec::new(),
            at_row: vec![None; base.size],
            ruin_row: vec![None; base.size],
            year: 0,
            gone_now: Vec::new(),
        };
        s.reland(bundle, base);
        s
    }

    fn neighbours(&self, row: usize) -> &[usize] {
        &self.dst[self.start[row]..self.start[row + 1]]
    }

    /// x + NEAR_WEIGHT x (its sum over the land neighbours)
    fn near(&self, x: &[f64]) -> Vec<f64> {
        (0..self.rows)
            .map(|l| x[l] + NEAR_WEIGHT * self.neighbours(l).iter().fold(0.0, |sum, &n| sum + x[n]))
            .collect()
    }

    /// The land has changed: neighbours and favour from `w`.
    pub fn reland(&mut self, bundle: &Bundle, w: &World) {
        let rows = w.size;
        self.start = vec![0; rows + 1];
        self.dst.clear();
        for e in w.edges.iter().filter(|e| !e.sea) {
            self.start[e.src as usize + 1] += 1;
            self.dst.push(e.dst as usize);
        }
        for r in 0..rows {
            self.start[r + 1] += self.start[r];
        }
        self.reach_km2 = self.near(&w.area_km2);

        // rivers: where they join and where they meet the sea
        let river_to = bundle.i32s("river_to");
        let land_row = &bundle.land_row;
        let terrain = bundle.u8s("terrain");
        let river: Vec<bool> = w.river_q.iter().map(|&q| q >= RIVER_MIN).collect();
        let down: Vec<i64> = w.cells.iter().map(|&c| river_to[c as usize] as i64).collect();
        let mut inflow = vec![0u32; rows];
        for l in 0..rows {
            if river[l] && down[l] >= 0 && land_row[down[l] as usize] >= 0 {
                inflow[land_row[down[l] as usize] as usize] += 1;
            }
        }
        let passes = self.passes(w);
        self.favour = (0..rows)
            .map(|l| {
                if w.ice[l] || w.drowned[l] {
                    return 0.0;
                }
                let size = (log(w.river_q[l].max(1e-9) / RIVER_MIN) / std::f64::consts::LN_10 / 2.0).clamp(0.0, 1.0);
                let confluence = inflow[l] >= 2 && river[l];
                let mouth = river[l] && w.coast[l] && (down[l] < 0 || terrain[down[l] as usize] != 1);
                let best = (0..16).map(|m| w.capacity[m * rows + l]).fold(f64::NEG_INFINITY, f64::max);
                1.0 + 0.8 * size + 0.5 * (confluence as u8 as f64) + 0.8 * (mouth as u8 as f64)
                    + 0.8 * (w.coast[l] as u8 as f64) + 0.4 * w.soil[l].clamp(0.0, 1.0)
                    + 0.6 * (best / 60.0).clamp(0.0, 1.0) + 0.5 * (passes[l] as u8 as f64)
            })
            .collect();
    }

    /// Saddles: high rows whose land neighbours, round the compass, are higher, lower, higher, lower.
    fn passes(&self, w: &World) -> Vec<bool> {
        (0..self.rows)
            .map(|l| {
                let near = self.neighbours(l);
                if near.len() < 4 || w.coast[l] || w.elevation_m[l] < PASS_ELEVATION {
                    return false;
                }
                let (lat, lon) = (w.lat[l] * (std::f64::consts::PI / 180.0), w.lon[l] * (std::f64::consts::PI / 180.0));
                let mut ring: Vec<(f64, bool)> = near
                    .iter()
                    .map(|&n| {
                        let d: [f64; 3] = std::array::from_fn(|k| w.xyz[n][k] - w.xyz[l][k]);
                        let east = -sin(lon) * d[0] + cos(lon) * d[1];
                        let north = -sin(lat) * cos(lon) * d[0] - sin(lat) * sin(lon) * d[1] + cos(lat) * d[2];
                        (atan2(north, east), w.elevation_m[n] > w.elevation_m[l])
                    })
                    .collect();
                ring.sort_by(|a, b| a.0.total_cmp(&b.0));
                (0..ring.len()).filter(|&i| ring[i].1 != ring[(i + 1) % ring.len()].1).count() >= 4
            })
            .collect()
    }

    /// The size each row's place would have without trade, and everyone by row.
    fn targets(&self, folk: &Folk) -> (Vec<f64>, Vec<f64>) {
        let rows = self.rows;
        let mut total = vec![0.0; rows];
        let mut farmers = vec![0.0; rows];
        let mut below = vec![0.0; rows];
        for s in 0..self.species {
            for l in 0..rows {
                let i = s * rows + l;
                let settled = folk.farming[i] as f64;
                let settled = folk.below.map_or(settled, |b| settled.max(b[i]));
                total[l] += folk.pop[i];
                farmers[l] += folk.pop[i] * settled;
                if let Some(b) = folk.below {
                    below[l] += folk.pop[i] * b[i];
                }
            }
        }
        let reach = self.near(&total);
        let farmers = self.near(&farmers);
        let mut target: Vec<f64> = (0..rows)
            .map(|l| {
                let density = reach[l] / self.reach_km2[l];
                let share = if reach[l] > 0.0 { farmers[l] / reach[l] } else { 0.0 };
                let mut urban = URBAN_BASE * self.favour[l] * self.luck[l] * (FARM_FLOOR + (1.0 - FARM_FLOOR) * share)
                    * pow(density / DENSITY_REF, SCALE_POWER);
                if let Some(soil) = folk.soil {
                    let soil = soil[l].clamp(0.0, 1.0);
                    urban *= soil * soil;
                }
                let mut target = urban.min(URBAN_MAX) * (density * REACH_KM2);
                if folk.below.is_some() {
                    target = target.max(HALL_TOWN * below[l]); // halls are towns in themselves
                }
                target
            })
            .collect();
        if self.sparse {
            // holds of sparse peoples, where they are the most numerous
            let dom: Vec<usize> = (0..rows).map(|l| argmax_species(folk.pop, rows, l)).collect();
            for s in (0..self.species).filter(|&s| self.hold[s] > 0.0) {
                let pop = &folk.pop[s * rows..][..rows];
                let near = self.near(pop);
                for l in 0..rows {
                    if dom[l] == s && pop[l] > 0.0 {
                        target[l] = target[l].max(near[l] / self.reach_km2[l] * REACH_KM2 * self.hold[s]);
                    }
                }
            }
        }
        if self.herds {
            // herders on dry grass gather where the people round them are many: a hub, of any people
            let all = self.near(&total);
            for l in 0..rows {
                if self.steppe[l] && total[l] > 0.0 {
                    target[l] = target[l].max(all[l] / self.reach_km2[l] * REACH_KM2 * HERD_HOLD);
                }
            }
        }
        (target, total)
    }

    /// A year. `rule`: by place, what its realm's rule does to its growth.
    pub fn step(&mut self, year: i64, folk: &Folk, rule: Option<&[f64]>) {
        self.year = year;
        if year % EVERY != 0 {
            return;
        }
        let (target, total) = self.targets(folk);
        if !self.towns.is_empty() {
            let mut alive: Vec<bool> = self.towns.iter().map(Town::living).collect();
            self.wander(year);
            let blighted = self.falls && self.towns.iter().any(|t| t.blight != 0.0);
            let mut gone = Vec::new();
            for (i, t) in self.towns.iter_mut().enumerate() {
                if !alive[i] {
                    t.size = 0.0;
                    continue;
                }
                let mut goal = target[t.row] * (1.0 + TRADE_GAIN * t.trade.sqrt())
                    * (1.0 + MARKET_GAIN * pow(t.market / MARKET_REF, MARKET_POWER)) * exp(t.fortune)
                    * (1.0 + WEALTH_GAIN * (t.wealth - 0.5)) * (1.0 + HEALTH_SIZE * t.health);
                if let Some(rule) = rule {
                    goal *= rule[i];
                }
                if blighted {
                    goal *= exp(-t.blight);
                }
                let rate = if goal < t.size { RELAX_DOWN } else { RELAX };
                t.size += rate * (goal - t.size);
                if t.size < ABANDON * if self.sparse { self.town_min[t.species] } else { 1.0 } {
                    gone.push(i);
                }
            }
            if self.falls {
                self.remember(year, &alive, &target, &gone, folk.soil);
            }
            for i in gone {
                let t = &mut self.towns[i];
                (t.abandoned, t.size, t.trade, t.market) = (year, 0.0, 0.0, 0.0);
                self.at_row[t.row] = None;
                self.ruin_row[t.row] = Some(i);
                alive[i] = false;
            }
            for (i, t) in self.towns.iter_mut().enumerate() {
                if alive[i] && total[t.row] > 0.0 {
                    t.species = argmax_species(folk.pop, self.rows, t.row);
                }
            }
        }
        self.found(year, &target, folk.pop, &total);
    }

    /// Each living place's fortune takes one step of a mean-reverting random walk.
    fn wander(&mut self, year: i64) {
        let draws = Draws::new(self.seed, "settlements.fortune", year, 0);
        let keep = exp(-(EVERY as f64) / FORTUNE_YEARS);
        let spread = FORTUNE_SD * (1.0 - keep * keep).sqrt();
        for (i, t) in self.towns.iter_mut().enumerate().filter(|(_, t)| t.living()) {
            let (u, v) = (draws.uniform(2 * i as u64), draws.uniform(2 * i as u64 + 1));
            let normal = (-2.0 * log(1.0 - u)).sqrt() * cos(2.0 * std::f64::consts::PI * v);
            t.fortune = t.fortune * keep + spread * normal;
        }
    }

    /// Keep each place's aim at its greatest size; say why the forsaken fell; let blight fade.
    fn remember(&mut self, year: i64, alive: &[bool], target: &[f64], gone: &[usize], soil: Option<&[f64]>) {
        let parts = |t: &Town| -> [f64; 5] {
            [
                log(target[t.row].max(1e-9)),
                log1p(TRADE_GAIN * t.trade.sqrt()),
                log1p(MARKET_GAIN * pow(t.market / MARKET_REF, MARKET_POWER)),
                t.fortune,
                soil.map_or(0.0, |s| log(s[t.row].max(1e-9))),
            ]
        };
        let lost: BTreeSet<usize> = gone.iter().copied().collect();
        for (i, t) in self.towns.iter_mut().enumerate() {
            if alive[i] && t.size > t.peak[0] && !lost.contains(&i) {
                t.peak[0] = t.size;
                t.peak[1] = year as f64;
                let p = parts(t);
                t.peak[2..].copy_from_slice(&p);
            }
        }
        for &i in gone {
            let t = &mut self.towns[i];
            let now = parts(t);
            let drop: [f64; 5] = std::array::from_fn(|k| t.peak[2 + k] - now[k]);
            let soil = (SOIL_TOWN + SOIL_SURPLUS) * drop[4]; // the share of the country's fall the soil explains
            let drops = [drop[0] - soil, soil, drop[1] + drop[2], drop[3], t.blight];
            // the greatest; of two alike, the later name in the alphabet
            let named = ["blight", "country", "fortune", "soil", "trade"];
            let values = [drops[4], drops[0], drops[3], drops[1], drops[2]];
            let mut best = 0;
            for k in 1..5 {
                if values[k] >= values[best] {
                    best = k;
                }
            }
            let mut cause = named[best];
            if t.shock.is_some() && t.blight >= RESETTLE_BLIGHT {
                cause = "blight"; // a shock still in force is the reason, not the drift that followed
            }
            t.fell = Some(Fell {
                year,
                cause: cause.to_string(),
                shock: if cause == "blight" { t.shock.clone() } else { None },
                struck_by: None,
                peak: t.peak[0].round_ties_even(),
                peak_year: t.peak[1] as i64,
                drops: drops.to_vec(),
            });
        }
        let fade = exp(-(EVERY as f64) / BLIGHT_YEARS);
        for t in &mut self.towns {
            t.blight *= fade;
            if t.blight < 1e-3 && t.blight > 0.0 {
                t.blight = 0.0;
                t.shock = None;
            }
        }
    }

    /// A shock empties `loss` of a living place at once and blights its aim for a while (kingdoms on).
    pub fn strike(&mut self, i: usize, loss: f64, year: i64, cause: &Cause) {
        let falls = self.falls;
        let t = &mut self.towns[i];
        if !falls || !t.living() || loss <= 0.0 {
            return;
        }
        let loss = loss.min(1.0);
        let add = if loss < 1.0 { (-BLIGHT_GAIN * log1p(-loss)).min(BLIGHT_MAX) } else { BLIGHT_MAX };
        if t.shock.is_none() || add >= t.blight {
            t.shock = Some(Shock { cause: cause.clone(), year, loss });
        }
        t.blight = (t.blight + add).min(BLIGHT_MAX);
        t.size *= 1.0 - loss;
    }

    /// A living place is destroyed outright, drowned, or deserted after a blow (`how`). False if it was not lived in.
    pub fn destroy(&mut self, i: usize, year: i64, cause: &Cause, how: &str) -> bool {
        let falls = self.falls;
        let t = &mut self.towns[i];
        if !t.living() {
            return false;
        }
        let known = falls && t.peak[0] > 0.0;
        let peak = if known { t.peak[0] } else { t.size };
        let peak_year = if known { t.peak[1] as i64 } else { year };
        t.fell = Some(Fell {
            year,
            cause: how.to_string(),
            shock: None,
            struck_by: Some(cause.clone()),
            peak: peak.max(t.size).round_ties_even(),
            peak_year: if peak >= t.size { peak_year } else { year },
            drops: Vec::new(),
        });
        if falls {
            t.shock = Some(Shock { cause: cause.clone(), year, loss: 1.0 });
            t.blight = t.blight.max(DESTROY_BLIGHT);
        }
        (t.abandoned, t.size, t.trade, t.market) = (year, 0.0, 0.0, 0.0);
        let row = t.row;
        self.gone_now.push(i);
        self.at_row[row] = None;
        self.ruin_row[row] = Some(i);
        true
    }

    /// Land rows sank: the places there are drowned. Returns (living places drowned, ruins drowned).
    pub fn drown(&mut self, rows: &[usize], year: i64, event: i64) -> (Vec<usize>, Vec<usize>) {
        let sunk: BTreeSet<usize> = rows.iter().copied().collect();
        let cause = Cause { kind: "sundering".to_string(), event: Some(event), annal: None, realm: None, from: None };
        let (mut living, mut ruins) = (Vec::new(), Vec::new());
        for i in 0..self.towns.len() {
            if !sunk.contains(&self.towns[i].row) {
                continue;
            }
            if self.destroy(i, year, &cause, "drowned") {
                living.push(i);
            } else {
                ruins.push(i);
            }
            self.towns[i].drowned = Some(Drowned { year, event, rose: None });
        }
        (living, ruins)
    }

    /// Drowned land rose again. Returns the ruins dry once more.
    pub fn risen(&mut self, rows: &[usize], year: i64) -> Vec<usize> {
        let up: BTreeSet<usize> = rows.iter().copied().collect();
        let mut out = Vec::new();
        for (i, t) in self.towns.iter_mut().enumerate() {
            if let Some(d) = &mut t.drowned {
                if d.rose.is_none() && up.contains(&t.row) {
                    d.rose = Some(year);
                    out.push(i);
                }
            }
        }
        out
    }

    fn found(&mut self, year: i64, target: &[f64], pop: &[f64], total: &[f64]) {
        let rows = self.rows;
        let living = self.at_row.iter().filter(|a| a.is_some()).count();
        if living >= MOST_LIVING {
            return;
        }
        let mut room = MOST_LIVING - living;
        let found_min: Vec<f64> = (0..rows)
            .map(|l| match (self.sparse, self.herds && self.steppe[l]) {
                (_, true) => FOUND_MIN * HERD_MIN.min(self.town_min[argmax_species(pop, rows, l)]),
                (true, _) => FOUND_MIN * self.town_min[argmax_species(pop, rows, l)],
                _ => FOUND_MIN,
            })
            .collect();
        let mut shunned = vec![false; rows];
        if self.falls && self.towns.iter().any(|t| t.blight != 0.0) {
            for l in 0..rows {
                if let Some(i) = self.ruin_row[l] {
                    shunned[l] = self.towns[i].blight > RESETTLE_BLIGHT;
                }
            }
        }
        let mut near = vec![false; rows]; // within the lesser spacing of a living place
        let mut strong = vec![0.0f64; rows]; // biggest place within the greater
        for l in 0..rows {
            if let Some(i) = self.at_row[l] {
                near[l] = true;
                strong[l] = self.towns[i].size;
            }
        }
        for _ in 0..self.spacing_weak {
            near = (0..rows).map(|l| near[l] || self.neighbours(l).iter().any(|&n| near[n])).collect();
        }
        for _ in 0..self.spacing {
            strong = (0..rows).map(|l| self.neighbours(l).iter().fold(strong[l], |m, &n| m.max(strong[n]))).collect();
        }
        let mut cand: Vec<usize> = (0..rows)
            .filter(|&l| {
                target[l] >= found_min[l] && total[l] > 0.0 && !shunned[l] && !near[l] && strong[l] < target[l]
            })
            .collect();
        let best = |a: &usize, b: &usize| target[*b].total_cmp(&target[*a]).then(a.cmp(b));
        cand.sort_by(best);
        let mut blocked = vec![false; rows];
        for r in cand {
            if room == 0 {
                break;
            }
            if blocked[r] {
                continue;
            }
            let mut site = r;
            if self.ruin_row[r].is_none() {
                // a ruin next door is resettled instead
                let ruin = self
                    .neighbours(r)
                    .iter()
                    .copied()
                    .filter(|&n| {
                        self.ruin_row[n].is_some() && !blocked[n] && !near[n] && !shunned[n]
                            && target[n] >= 0.5 * found_min[n] && total[n] > 0.0
                    })
                    .min_by(|a, b| best(a, b));
                site = ruin.unwrap_or(r);
            }
            self.settle(site, year, target[site], pop);
            room -= 1;
            // block the ring round it
            let (mut seen, mut edge) = (BTreeSet::from([site]), vec![site]);
            for _ in 0..self.spacing {
                let mut next = Vec::new();
                for &r in &edge {
                    for &n in self.neighbours(r) {
                        if seen.insert(n) {
                            next.push(n);
                        }
                    }
                }
                edge = next;
            }
            for n in seen {
                blocked[n] = true;
            }
        }
    }

    fn settle(&mut self, row: usize, year: i64, size: f64, pop: &[f64]) {
        let species = argmax_species(pop, self.rows, row);
        let peak = [0.0, year as f64, 0.0, 0.0, 0.0, 0.0, 0.0];
        let i = match self.ruin_row[row] {
            Some(i) => {
                let falls = self.falls;
                let t = &mut self.towns[i];
                (t.abandoned, t.resettled, t.species, t.size, t.fortune) = (-1, year, species, size, 0.0);
                if falls {
                    (t.blight, t.shock, t.peak) = (0.0, None, peak);
                }
                self.ruin_row[row] = None;
                i
            }
            None => {
                self.towns.push(Town {
                    row,
                    founded: year,
                    abandoned: -1,
                    resettled: -1,
                    species,
                    size,
                    trade: 0.0,
                    market: 0.0,
                    wealth: 0.5,
                    health: 0.0,
                    fortune: 0.0,
                    blight: 0.0,
                    shock: None,
                    fell: None,
                    peak,
                    drowned: None,
                    why: None,
                });
                self.towns.len() - 1
            }
        };
        self.at_row[row] = Some(i);
    }

    /// Found a place at a chosen row (a realm's colony), moving people there from the nearest place of theirs.
    pub fn found_at(
        &mut self, w: &World, row: usize, year: i64, species: usize, people: f64, why: &str, peoples: &mut Peoples,
        comm: &mut [i32], below: Option<&[f64]>,
    ) -> Option<usize> {
        let rows = self.rows;
        if row >= rows || people <= 0.0 || self.favour[row] <= 0.0 {
            return None;
        }
        if self.at_row[row].is_some() || self.neighbours(row).iter().any(|&n| self.at_row[n].is_some()) {
            return None;
        }
        if self.at_row.iter().filter(|a| a.is_some()).count() >= MOST_LIVING {
            return None;
        }
        if species >= self.species || peoples.land.hab[species * rows + row] <= 0.0 {
            return None;
        }
        let mut people = people;
        // the nearest living place of that people that can spare them; of two as near, the earlier
        let at = w.xyz[row];
        let close = |l: usize| w.xyz[l][0] * at[0] + w.xyz[l][1] * at[1] + w.xyz[l][2] * at[2];
        let mut from: Option<(f64, usize, f64)> = None;
        for t in self.towns.iter().filter(|t| t.living() && t.species == species) {
            let spare = 0.5 * peoples.people.pop[species * rows + t.row];
            if spare > 0.0 && from.is_none_or(|f| close(t.row) > f.0) {
                from = Some((close(t.row), t.row, spare));
            }
        }
        if let Some((_, source, spare)) = from {
            let moved = people.min(spare);
            if comm[species * rows + row] < 0 {
                comm[species * rows + row] = comm[species * rows + source];
            }
            peoples.move_party(species, source, row, moved);
            people = moved;
        }
        if people <= 0.0 {
            return None;
        }
        self.settle(row, year, people, &peoples.people.pop);
        let i = self.at_row[row]?;
        let folk = Folk { pop: &peoples.people.pop, farming: &peoples.people.farming, soil: Some(&peoples.people.soil), below };
        let (target, _) = self.targets(&folk);
        let t = &mut self.towns[i];
        t.species = species;
        t.fortune = log(people / target[row].max(1e-9)).clamp(0.0, COLONY_FORTUNE);
        if self.falls {
            t.shock = None;
        }
        t.why = Some(why.to_string());
        Some(i)
    }

    /// The living place nearest a row, as the crow flies, if any within `max_km`.
    pub fn nearest(&self, w: &World, row: usize, max_km: Option<f64>) -> Option<usize> {
        let at = w.xyz[row];
        let close = |l: usize| w.xyz[l][0] * at[0] + w.xyz[l][1] * at[1] + w.xyz[l][2] * at[2];
        let mut best: Option<(f64, usize)> = None;
        for (i, t) in self.towns.iter().enumerate().filter(|(_, t)| t.living()) {
            if best.is_none_or(|b| close(t.row) > b.0) {
                best = Some((close(t.row), i));
            }
        }
        best.filter(|b| max_km.is_none_or(|km| EARTH_KM * acos(b.0.clamp(-1.0, 1.0)) <= km)).map(|b| b.1)
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Cause { kind, event, annal, realm, from });
crate::snap_struct!(Shock { cause, year, loss });
crate::snap_struct!(Fell { year, cause, shock, struck_by, peak, peak_year, drops });
crate::snap_struct!(Drowned { year, event, rose });
crate::snap_struct!(Town { row, founded, abandoned, resettled, species, size, trade, market, wealth, health, fortune, blight, shock, fell, peak, drowned, why });
crate::snap_struct!(Settlements { seed, rows, species, spacing, spacing_weak, falls, hold, town_min, sparse, herds, steppe, start, dst, reach_km2, favour, luck, towns, at_row, ruin_row, year, gone_now });
