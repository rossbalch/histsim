//! Peoples: how many of each species live where, how they live (gathering or farming), what farming techniques they
//! know, and where farming was first invented: legacy/python/histsim/sim/peoples.py, where the rules are told in full.
//!
//! Arrays over species and rows are flat: species s, row l is at `s * rows + l`. The order of the sums follows the
//! Python engine, so that the two can be held against each other number by number.

use rayon::prelude::*;

use crate::maths::{acos, cos, exp, expm1, pow, sin};
use crate::rng::{Draws, Stream};
use crate::scenario::Scenario;
use crate::world::World;

// Gathering and hunting
const FORAGE_MIN: f64 = 0.03;
const FORAGE_MAX: f64 = 0.40;
// Growth
const GROWTH_RATE: f64 = 0.025;
const LIFESPAN_REF: f64 = 60.0;
const LIFESPAN_POWER: f64 = 0.5;
const COMPETITION: f64 = 0.5;
const FAMINE_DEATH: f64 = 0.12; // (times shortfall squared)
const FAMINE_FLIGHT: f64 = 3.0;
const STARVE_RATE: f64 = 0.1;
const EXTINCT_POP: f64 = 2.0;
// Movement
const DIFFUSION_KM2: f64 = 400.0;
const FARMER_MOBILITY: f64 = 0.01;
const DRIFT: f64 = 0.1;
const PUSH: f64 = 2.0;
const MAX_OUT: f64 = 0.25;
const SEA_FACTOR: f64 = 0.25;
const SETTLE_MIN: f64 = 5.0;
// Farming
const REALISED_START: f64 = 0.025;
const REALISED_MAX: f64 = 0.13;
const REALISED_YEARS: f64 = 1500.0;
const SOIL_DEPTH: f64 = 0.7;
const SOIL_FROM: f64 = 0.5;
const SOIL_WEAR_YEARS: f64 = 500.0;
const SOIL_REST_YEARS: f64 = 150.0;
const SOIL_DRY_MM: f64 = 1200.0;
const FRAGILE_FROM: f64 = 0.15;
const FRAGILE_TO: f64 = 0.35;
const ADOPT_RATE: f64 = 0.04;
const CONTACT_KM_YEAR: f64 = 1.0;
const SEED_SHARE: f64 = 0.1;
const MIN_FARMERS: f64 = 10.0;
const FARMER_FLOOR: f64 = 1.0;
const ACROSS_SPECIES: f64 = 0.3;
const FARMED_AT: f32 = 0.2; // (shares of farmers are kept, and compared, as 32-bit numbers)
const CROWD_MAX: f64 = 50.0;
const CHUNK: usize = 2048; // elements a core takes at a time
// Hearths
const HEARTH_HAZARD: f64 = 2.0e-6;
const HEARTH_CELL_KM2: f64 = 4300.0;
const HEARTH_LAND_REF: f64 = 4000.0;
const HEARTH_LAND_MAX: f64 = 100.0;
const CROP_GOOD: f64 = 40.0;
const SEASON_SPAN_C: f64 = 15.0;
const HEARTH_SHARE: f64 = 0.3;
// Techniques
const TECH_EVERY: i64 = 5;
const TECH_INVENT: f64 = 0.002;
const TECH_PAYS: f64 = 0.25;
const TECH_MIN_YEARS: i64 = 200;
const TECH_SPREAD: f64 = 0.02;
const TECH_FARMERS: f32 = 0.3;
pub const TECHNIQUES: u8 = 4;
const MASKS: usize = 1 << TECHNIQUES;
// Founding
const FOUNDERS_MIN: u64 = 300;
const FOUNDERS_MAX: u64 = 3000;
const FOUNDER_HABITAT: f64 = 0.6;
const FOUNDER_APART_KM: f64 = 1500.0;
const FOUNDER_REGION_KM2: f64 = 2.0e6;
use crate::maths::EARTH_KM;

/// What the year's happenings do to the land and the people on it (legacy/python/histsim/sim/conditions.py). Events and magic write
/// this; peoples read it.
pub struct Conditions {
    /// (rows) multiplies what farming supports this year; 1 = as usual
    pub farm_factor: Vec<f64>,
    /// (rows) the same for gathering and hunting
    pub wild_factor: Vec<f64>,
    /// (species, rows) further multiplier per species (magic)
    pub species_factor: Vec<f64>,
    /// (rows) share of everyone killed outright this year
    pub death: Vec<f64>,
    /// (species, rows) support that is always there for a species: part of a usual year
    pub standing: Option<Vec<f64>>,
    /// (species, rows) share of one species killed outright, besides `death`
    pub species_death: Option<Vec<f64>>,
    /// (rows) the same standing sort of thing for gathering and hunting alone (felled woods)
    pub standing_forage: Option<Vec<f64>>,
}

impl Conditions {
    pub fn usual(species: usize, rows: usize) -> Self {
        Conditions {
            farm_factor: vec![1.0; rows],
            wild_factor: vec![1.0; rows],
            species_factor: vec![1.0; species * rows],
            death: vec![0.0; rows],
            standing: None,
            species_death: None,
            standing_forage: None,
        }
    }

    /// Conditions that change nothing (then the step is exactly that without conditions).
    fn changes_nothing(&self) -> bool {
        let all = |v: &[f64], x: f64| v.iter().all(|&a| a == x);
        all(&self.farm_factor, 1.0)
            && all(&self.wild_factor, 1.0)
            && all(&self.species_factor, 1.0)
            && all(&self.death, 0.0)
            && self.standing.as_ref().is_none_or(|v| all(v, 1.0))
            && self.species_death.as_ref().is_none_or(|v| all(v, 0.0))
            && self.standing_forage.as_ref().is_none_or(|v| all(v, 1.0))
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Hearth {
    pub year: i64,
    pub row: usize,
    pub species: usize,
}

/// What can change from year to year, as a saved history keeps it.
#[derive(Clone)]
pub struct People {
    pub pop: Vec<f64>,
    pub farming: Vec<f32>,
    pub tech: Vec<u8>,
    /// (rows) the year farming took hold (-1: not yet)
    pub farmed_since: Vec<i32>,
    /// (rows) share of its farming support the land still gives
    pub soil: Vec<f64>,
    pub hearths: Vec<Hearth>,
    pub year: i64,
}

/// What the land fixes: habitat, gathering and farming support, edges.
pub struct Land {
    pub hab: Vec<f64>,
    /// support from gathering, as the land alone gives it
    pub forage_land: Vec<f64>,
    /// (technique mask, rows) the most the cell supports with the techniques of that mask
    pub best: Vec<f64>,
    pub hearth_land: Vec<f64>,
    pub hearth_area: f64,
    pub hearth_scarce: f64,
    /// (edges) yearly movement and contact
    pub move_e: Vec<f64>,
    pub contact_e: Vec<f64>,
    /// (rows) how many neighbours, at least 1
    pub z: Vec<f64>,
    pub fragile: Vec<f64>,
}

/// Farming support as of a year divisible by TECH_EVERY: a pure function of techniques, farmed_since, soil and that
/// year.
struct Support {
    year: i64,
    real: Vec<f64>,
    farm: Vec<f64>,
    gain: Vec<f64>,
    inv_farm: Vec<f64>,
}

pub struct Peoples {
    pub species: usize,
    pub rows: usize,
    seed: i64,
    hearth_rate: f64,
    spread_rate: f64,
    leaning: Vec<f64>,
    movement: Vec<f64>,
    growth: Vec<f64>,
    ranges: Vec<[[f64; 4]; 3]>,
    homelands: Vec<Option<[f64; 2]>>,
    founders: Vec<usize>,
    /// the cores the step may use (the numbers are the same however many)
    pool: Option<rayon::ThreadPool>, // (None only while a step runs in it)
    pub people: People,
    pub land: Land,
    /// support that halls below ground add (stage 4: mining)
    under: Option<Vec<f64>>,
    pub forage_k: Vec<f64>,
    support: Option<Support>,
    /// the people conditions.death killed in the last step, real deaths from famine and crowding beyond a usual
    /// year, and births a usual year would have had that did not happen
    pub last_killed: Vec<f64>,
    pub last_starved: Vec<f64>,
    pub last_unborn: Vec<f64>,
    /// per species, the rows newly settled in the last step with their biggest senders
    pub last_settled: Vec<Vec<(usize, usize)>>,
}

fn clip(x: f64) -> f64 {
    x.clamp(0.0, 1.0)
}

fn trapezoid(x: f64, [a, b, c, d]: [f64; 4]) -> f64 {
    let up = if b > a { clip((x - a) / (b - a)) } else { (x >= a) as u8 as f64 };
    let down = if d > c { clip((d - x) / (d - c)) } else { (x <= d) as u8 as f64 };
    up.min(down)
}

fn inverse(x: f64) -> f64 {
    if x > 0.0 { 1.0 / x } else { 0.0 }
}

fn gain(farm: f64, forage: f64) -> f64 {
    let both = farm + forage;
    if both > 0.0 { (farm - forage) / both } else { -1.0 }
}

/// share of world.capacity farming has learned to realise, by the years since it came
fn ripe(since: i32, year: i64) -> f64 {
    let t = if since >= 0 { (year - since as i64).max(0) } else { 0 } as f64;
    REALISED_START + (REALISED_MAX - REALISED_START) * (1.0 - exp(-t / REALISED_YEARS))
}

/// One species' migration: what comes into and leaves each row, of everyone and of farmers.
struct Moved {
    pop: Vec<f64>,
    farmers: Vec<f64>,
    settled: Vec<(usize, usize)>,
}

impl Land {
    fn new(world: &World, ranges: &[[[f64; 4]; 3]], spread_rate: f64) -> Land {
        let rows = world.size;
        let mut hab = vec![0.0; ranges.len() * rows];
        for (s, [temp, rain, height]) in ranges.iter().enumerate() {
            for l in 0..rows {
                if !world.ice[l] && !world.drowned[l] {
                    hab[s * rows + l] = trapezoid(world.temp_year[l], *temp)
                        * trapezoid(world.rain_year[l], *rain)
                        * trapezoid(world.elevation_m[l], *height);
                }
            }
        }

        let forage_density: Vec<f64> = (0..rows)
            .map(|l| {
                let warm = clip((world.temp_year[l] + 10.0) / 30.0);
                let wet = clip(world.rain_year[l] / 800.0);
                let water = 0.3 * (world.river_q[l] > 10.0) as u8 as f64
                    + 0.3 * world.coast[l] as u8 as f64
                    + 0.2 * clip(world.wetland[l]);
                let rich = (0.6 * (warm * wet).sqrt() + 0.25 * world.pasture[l] + water).clamp(0.0, 1.2) / 1.2;
                FORAGE_MIN + (FORAGE_MAX - FORAGE_MIN) * rich // persons per km2 of dry land
            })
            .collect();
        let forage_land: Vec<f64> =
            (0..hab.len()).map(|i| hab[i] * (forage_density[i % rows] * world.area_km2[i % rows])).collect();

        // capacity is per km2 of whole cell; the best over the masks a cell knows
        let cap: Vec<f64> = world.capacity.iter().enumerate().map(|(i, &c)| c * world.cell_km2[i % rows]).collect();
        let mut best = cap.clone();
        for mask in 0..MASKS {
            let mut sub = mask;
            while sub != 0 {
                sub = (sub - 1) & mask;
                for l in 0..rows {
                    best[mask * rows + l] = best[mask * rows + l].max(cap[sub * rows + l]);
                }
            }
        }

        // hearth readiness parts that do not change
        let hearth_land: Vec<f64> = (0..rows)
            .map(|l| {
                let crop = clip(world.capacity[l] / CROP_GOOD);
                let season_t = clip((world.temp_warm[l] - world.temp_cold[l]) / SEASON_SPAN_C);
                let month = (world.rain_year[l] / 12.0).max(1e-6);
                let season_r = clip(1.0 - world.rain_driest[l] / month);
                crop * crop * season_t.max(season_r)
            })
            .collect();
        let mean_area = world.area_km2.iter().sum::<f64>() / rows.max(1) as f64;
        let hearth_area = if rows > 0 { (mean_area / HEARTH_CELL_KM2).max(1.0) } else { 1.0 };
        let land = hearth_land.iter().sum::<f64>() * hearth_area;
        let hearth_scarce = if land > 0.0 && land < HEARTH_LAND_REF {
            let short = HEARTH_LAND_REF / land;
            (short * short).min(HEARTH_LAND_MAX)
        } else {
            1.0
        };

        let degree: Vec<usize> = (0..rows).map(|l| world.edge_start[l + 1] - world.edge_start[l]).collect();
        let z: Vec<f64> = degree.iter().map(|&n| n.max(1) as f64).collect();
        let mut move_e = Vec::with_capacity(world.edges.len());
        let mut contact_e = Vec::with_capacity(world.edges.len());
        for e in &world.edges {
            let km = e.km.max(1.0);
            let travel = e.travel.max(km);
            let sea = if e.sea { SEA_FACTOR } else { 1.0 };
            move_e.push(4.0 * DIFFUSION_KM2 / (z[e.src as usize] * km * travel) * sea); // per year
            contact_e.push(CONTACT_KM_YEAR * spread_rate / travel * sea); // yearly chance per farming neighbour
        }

        // how readily farming wears the land out: thin soil, the more so where it is dry
        let fragile = (0..rows)
            .map(|l| {
                let raw = clip(1.0 - world.soil[l]) * (0.4 + 0.6 * clip(1.0 - world.rain_year[l] / SOIL_DRY_MM));
                clip((raw - FRAGILE_FROM) / (FRAGILE_TO - FRAGILE_FROM))
            })
            .collect();
        Land { hab, forage_land, best, hearth_land, hearth_area, hearth_scarce, move_e, contact_e, z, fragile }
    }
}

impl Peoples {
    pub fn new(world: &World, scenario: &Scenario, seed: i64) -> Peoples {
        let species = &scenario.species;
        let (n, rows) = (species.len(), world.size);
        let ranges: Vec<[[f64; 4]; 3]> =
            species.iter().map(|s| [s.temperature_c, s.rain_mm, s.elevation_m]).collect();
        let spread_rate = scenario.farming.spread_rate;
        let land = Land::new(world, &ranges, spread_rate);
        Peoples {
            species: n,
            rows,
            seed,
            hearth_rate: scenario.farming.hearth_rate,
            spread_rate,
            leaning: species.iter().map(|s| s.farming).collect(),
            movement: species.iter().map(|s| s.movement).collect(),
            growth: species
                .iter()
                .map(|s| GROWTH_RATE * s.growth * pow(LIFESPAN_REF / s.lifespan, LIFESPAN_POWER))
                .collect(),
            ranges,
            homelands: species.iter().map(|s| s.homeland).collect(),
            founders: species.iter().map(|s| s.founders).collect(),
            pool: Some(pool(1)),
            people: People {
                pop: vec![0.0; n * rows],
                farming: vec![0.0; n * rows],
                tech: vec![0; n * rows],
                farmed_since: vec![-1; rows],
                soil: vec![1.0; rows],
                hearths: Vec::new(),
                year: 0,
            },
            forage_k: land.forage_land.clone(),
            land,
            under: None,
            support: None,
            last_killed: vec![0.0; n * rows],
            last_starved: vec![0.0; n * rows],
            last_unborn: vec![0.0; n * rows],
            last_settled: vec![Vec::new(); n],
        }
    }

    pub fn set_threads(&mut self, threads: usize) {
        self.pool = Some(pool(threads.max(1)));
    }

    /// The land has changed: what each row offers and who neighbours whom, from `world`.
    pub fn reland(&mut self, world: &World) {
        self.land = Land::new(world, &self.ranges, self.spread_rate);
        self.under = None;
        self.forage_k = self.land.forage_land.clone();
        self.support = None;
    }

    /// Take up a saved state.
    pub fn load(&mut self, people: People) {
        self.people = people;
        self.support = None;
    }

    /// Support that halls below ground add, whatever way of life (species, rows); None: none.
    pub fn set_under(&mut self, extra: Option<Vec<f64>>) {
        self.forage_k = match &extra {
            None => self.land.forage_land.clone(),
            Some(extra) => self.land.forage_land.iter().zip(extra).map(|(a, b)| a + b).collect(),
        };
        self.under = extra;
        self.support = None;
    }

    /// The founding groups: (species, their rows). The communities are the caller's to give.
    pub fn found(&mut self, world: &World) -> Vec<(usize, Vec<usize>)> {
        let rows = self.rows;
        let region = region_km2(world);
        let mut groups = Vec::new();
        let mut placed: Vec<usize> = Vec::new();
        for s in 0..self.species {
            let mut gen = Stream::new(self.seed, "peoples.found", 0, s as i64);
            let hab = &self.land.hab[s * rows..(s + 1) * rows];
            let mut good: Vec<usize> = (0..rows).filter(|&l| hab[l] >= FOUNDER_HABITAT).collect();
            let big: Vec<usize> = good.iter().copied().filter(|&l| region[l] >= FOUNDER_REGION_KM2).collect();
            if !big.is_empty() {
                good = big; // no founding on small islands
            }
            if good.is_empty() {
                let top = hab.iter().copied().fold(0.0, f64::max);
                if top > 0.0 {
                    good = (0..rows).filter(|&l| hab[l] >= top * 0.5).collect();
                }
            }
            if good.is_empty() {
                continue; // nowhere to live: the species never appears
            }
            let mut taken = vec![false; rows];
            for g in 0..self.founders[s] {
                let free: Vec<usize> = good.iter().copied().filter(|&l| !taken[l]).collect();
                if free.is_empty() {
                    break;
                }
                let row = match (g, self.homelands[s]) {
                    (0, Some([lat, lon])) => {
                        let (la, lo) = (lat.to_radians(), lon.to_radians());
                        let p = [cos(la) * cos(lo), cos(la) * sin(lo), sin(la)];
                        let mut best = (f64::NEG_INFINITY, free[0]);
                        for &l in &free {
                            let near = dot(world.xyz[l], p);
                            if near > best.0 {
                                best = (near, l);
                            }
                        }
                        best.1
                    }
                    _ => {
                        let mut far = free;
                        if !placed.is_empty() {
                            let d: Vec<f64> = far
                                .iter()
                                .map(|&l| {
                                    let near = placed.iter().map(|&p| dot(world.xyz[l], world.xyz[p]));
                                    EARTH_KM * acos(near.fold(f64::NEG_INFINITY, f64::max).clamp(-1.0, 1.0))
                                })
                                .collect();
                            let mut least = FOUNDER_APART_KM;
                            if !d.iter().any(|&x| x >= least) {
                                least = percentile(&d, 75.0);
                            }
                            far = far.into_iter().zip(d).filter(|&(_, x)| x >= least).map(|(l, _)| l).collect();
                        }
                        far[gen.below(far.len() as u64) as usize]
                    }
                };
                let mut mine: Vec<usize> = world
                    .edges_from(row)
                    .iter()
                    .filter(|e| !e.sea)
                    .map(|e| e.dst as usize)
                    .filter(|&l| hab[l] >= FOUNDER_HABITAT * 0.5 && !taken[l])
                    .collect();
                mine.push(row);
                mine.sort_unstable();
                mine.dedup();
                let people = (FOUNDERS_MIN + gen.below(FOUNDERS_MAX + 1 - FOUNDERS_MIN)) as f64;
                let total: f64 = mine.iter().map(|&l| hab[l]).sum();
                for &l in &mine {
                    self.people.pop[s * rows + l] = people * hab[l] / total;
                    taken[l] = true;
                }
                placed.push(row);
                groups.push((s, mine));
            }
        }
        groups
    }

    /// (rows) the share of world.capacity realised: what farming has learned, times what the soil still gives.
    fn realised(&self, year: i64) -> Vec<f64> {
        let p = &self.people;
        (0..self.rows).map(|l| ripe(p.farmed_since[l], year) * p.soil[l]).collect()
    }

    fn farm_support(&self, i: usize, real: &[f64]) -> f64 {
        let l = i % self.rows;
        let best = self.land.best[self.people.tech[i] as usize * self.rows + l];
        let farm = self.land.hab[i] * best * real[l];
        match &self.under {
            None => farm,
            Some(under) => farm + under[i],
        }
    }

    /// Every TECH_EVERY years, before the support is refreshed: heavy farming, generation after generation, wears
    /// fragile land out; land left or lightly farmed recovers.
    fn wear(&mut self, year: i64) {
        let (rows, real) = (self.rows, self.realised(year));
        let (down, up) = (-expm1(-(TECH_EVERY as f64) / SOIL_WEAR_YEARS), -expm1(-(TECH_EVERY as f64) / SOIL_REST_YEARS));
        for l in 0..rows {
            let (mut farmers, mut full) = (0.0, f64::NEG_INFINITY);
            for s in 0..self.species {
                let i = s * rows + l;
                farmers += self.people.pop[i] * self.people.farming[i] as f64;
                full = f64::max(full, self.land.hab[i] * self.land.best[self.people.tech[i] as usize * rows + l]);
            }
            let full = full * real[l];
            let used = if full > 0.0 { farmers / full } else { 0.0 };
            let wear = clip((used - SOIL_FROM) / (1.0 - SOIL_FROM));
            let target = 1.0 - SOIL_DEPTH * self.land.fragile[l] * wear;
            let soil = &mut self.people.soil[l];
            let rate = if *soil > target { down } else { up };
            *soil += rate * (target - *soil);
        }
    }

    fn refresh(&mut self, year: i64) {
        let real = self.realised(year);
        let n = self.species * self.rows;
        let farm = filled(n, |i| self.farm_support(i, &real));
        let gain = filled(n, |i| gain(farm[i], self.forage_k[i]));
        let inv_farm = filled(n, |i| inverse(farm[i]));
        self.support = Some(Support { year, real, farm, gain, inv_farm });
    }

    /// Keep the support current where techniques have changed.
    fn recache(&mut self, changed: &[usize]) {
        let Some(mut support) = self.support.take() else { return };
        for &i in changed {
            let farm = self.farm_support(i, &support.real);
            support.farm[i] = farm;
            support.gain[i] = gain(farm, self.forage_k[i]);
            support.inv_farm[i] = inverse(farm);
        }
        self.support = Some(support);
    }

    /// (species, rows) persons each species' cell could support now as it lives (farming share, techniques); with
    /// conditions, under that year's factors.
    pub fn capacity(&self, conditions: Option<&Conditions>) -> Vec<f64> {
        let real = self.realised(self.people.year);
        (0..self.species * self.rows)
            .map(|i| {
                let f = self.people.farming[i] as f64;
                let (mut farm, mut forage) = (self.farm_support(i, &real), self.forage_k[i]);
                if let Some(c) = conditions {
                    let l = i % self.rows;
                    farm = farm * c.farm_factor[l] * c.species_factor[i];
                    forage = forage * c.wild_factor[l] * c.species_factor[i];
                }
                forage * (1.0 - f) + farm * f
            })
            .collect()
    }

    /// (own share of the land, crowding = own share + COMPETITION * the other species' shares)
    fn crowd(&self, pop: &[f64], f: &[f64], farm: &[f64], forage: &[f64], farming: bool) -> (Vec<f64>, Vec<f64>) {
        let (n, rows) = (self.species, self.rows);
        let share = filled(n * rows, |i| {
            let k = if farming { forage[i] + (farm[i] - forage[i]) * f[i] } else { forage[i] };
            let v = if k > 0.0 {
                pop[i] / k
            } else if pop[i] > 0.0 {
                CROWD_MAX
            } else {
                0.0
            };
            v.min(CROWD_MAX)
        });
        let crowd = if n > 1 {
            let total = filled(rows, |l| (0..n).fold(0.0, |sum, s| sum + share[s * rows + l]));
            filled(n * rows, |i| share[i] + COMPETITION * (total[i % rows] - share[i]))
        } else {
            share.clone()
        };
        (share, crowd)
    }

    /// Yearly growth exponent: logistic below full; above it, want kills at a pace no species escapes.
    fn rate(&self, i: usize, crowd: f64) -> f64 {
        if crowd <= 1.0 {
            self.growth[i / self.rows] * (1.0 - crowd)
        } else {
            -STARVE_RATE * (crowd - 1.0)
        }
    }

    /// Where a species has a real farming group.
    fn established(&self, i: usize) -> bool {
        self.people.pop[i] * self.people.farming[i] as f64 >= MIN_FARMERS
    }

    /// Farming support as `year` uses it, if it is not the one in hand. `step` does this itself; a history just loaded
    /// can do it ahead.
    pub fn prepare(&mut self, year: i64) {
        let as_of = year - year.rem_euclid(TECH_EVERY);
        if self.support.as_ref().is_none_or(|s| s.year != as_of) {
            self.refresh(as_of);
        }
    }

    /// One year: deaths from conditions, growth, farming, migration, die-out, hearths and techniques. `comm`
    /// (species, rows): the community of each group, kept up to date. `sea`: with seafaring, the stage of ships each
    /// species knows in each row (-1: nobody).
    pub fn step(&mut self, world: &World, year: i64, comm: &mut [i32], conditions: Option<&Conditions>, sea: Option<&[i8]>) {
        // (taken out while it runs, so that the work in it may have `self`)
        let pool = self.pool.take().expect("a pool between steps");
        let done = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| pool.install(|| self.year(world, year, comm, conditions, sea))));
        // (given back even if the year broke, so that the panic is the only failure)
        self.pool = Some(pool);
        if let Err(broke) = done {
            std::panic::resume_unwind(broke);
        }
    }

    fn year(&mut self, world: &World, year: i64, comm: &mut [i32], conditions: Option<&Conditions>, sea: Option<&[i8]>) {
        let (n, rows) = (self.species, self.rows);
        let size = n * rows;
        if year.rem_euclid(TECH_EVERY) == 0 {
            self.wear(year);
            self.support = None;
        }
        self.prepare(year);
        let conditions = conditions.filter(|c| !c.changes_nothing());
        let mut pop = self.people.pop.clone();
        let mut f: Vec<f64> = self.people.farming.iter().map(|&x| x as f64).collect();
        let farming = f.iter().any(|&x| x != 0.0);
        self.last_killed = vec![0.0; size];
        self.last_starved = vec![0.0; size];
        self.last_unborn = vec![0.0; size];

        // support this year
        let support = self.support.take().expect("refreshed above");
        let standing = |i: usize| conditions.and_then(|c| c.standing.as_ref()).map_or(1.0, |v| v[i]);
        let wild = |i: usize| conditions.and_then(|c| c.standing_forage.as_ref()).map_or(1.0, |v| v[i % rows]);
        let hard = conditions.map(|c| {
            let farm = filled(size, |i| support.farm[i] * standing(i) * c.farm_factor[i % rows] * c.species_factor[i]);
            let forage = filled(size, |i| {
                self.forage_k[i] * standing(i) * wild(i) * c.wild_factor[i % rows] * c.species_factor[i]
            });
            (farm, forage)
        });
        if let Some(c) = conditions {
            for i in 0..size {
                let mut death = clip(c.death[i % rows]);
                if let Some(own) = &c.species_death {
                    death = 1.0 - (1.0 - death) * (1.0 - clip(own[i]));
                }
                self.last_killed[i] = pop[i] * death;
                pop[i] -= self.last_killed[i]; // farming share is unchanged
            }
        }
        let (farm_k, forage_k) = match &hard {
            None => (&support.farm, &self.forage_k),
            Some((farm, forage)) => (farm, forage),
        };
        let hard_gains = hard.as_ref().map(|_| filled(size, |i| gain(farm_k[i], forage_k[i])));
        let gains: &[f64] = hard_gains.as_deref().unwrap_or(&support.gain);

        // crowding, from the people at the start of the year
        let (share, crowd) = self.crowd(&pop, &f, farm_k, forage_k, farming);
        let livable = |i: usize| (self.forage_k[i] > 0.0) as u8 as f64;
        let room_g = filled(size, |i| clip(1.0 - pop[i] * inverse(forage_k[i]) - (crowd[i] - share[i])) * livable(i));
        let room_f = filled(if farming { size } else { 0 }, |i| {
            let inv = if hard.is_none() { support.inv_farm[i] } else { inverse(farm_k[i]) };
            clip(1.0 - pop[i] * inv - (crowd[i] - share[i])) * livable(i)
        });
        // the fuller, the more leave
        let mut push = filled(size, |i| DRIFT + crowd[i].min(1.0) + PUSH * (crowd[i] - 1.0).max(0.0));

        // growth; in a hard year also famine, and flight from it. (Nothing happens where nobody is.)
        match conditions {
            None => pop.par_chunks_mut(CHUNK).enumerate().for_each(|(k, part)| {
                for (j, p) in part.iter_mut().enumerate() {
                    let i = k * CHUNK + j;
                    if *p != 0.0 {
                        *p *= exp(self.rate(i, crowd[i]));
                    }
                }
            }),
            Some(c) => {
                let usual_farm = filled(size, |i| support.farm[i] * standing(i));
                let usual_forage = filled(size, |i| self.forage_k[i] * standing(i) * wild(i));
                let usual_crowd = self.crowd(&pop, &f, &usual_farm, &usual_forage, farming).1;
                let mut starved = std::mem::take(&mut self.last_starved);
                let mut unborn = std::mem::take(&mut self.last_unborn);
                (pop.par_chunks_mut(CHUNK), push.par_chunks_mut(CHUNK), starved.par_chunks_mut(CHUNK),
                 unborn.par_chunks_mut(CHUNK))
                    .into_par_iter()
                    .enumerate()
                    .for_each(|(k, (pop, push, starved, unborn))| {
                        for j in 0..pop.len() {
                            let i = k * CHUNK + j;
                            if pop[j] == 0.0 {
                                continue;
                            }
                            let l = i % rows;
                            let short_farm = clip(1.0 - c.farm_factor[l] * c.species_factor[i]);
                            let short_wild = clip(1.0 - c.wild_factor[l] * c.species_factor[i]);
                            let short = short_wild + (short_farm - short_wild) * f[i];
                            let (sf, sw) = (short_farm * short_farm, short_wild * short_wild);
                            let famine = FAMINE_DEATH * (sw + (sf - sw) * f[i]);
                            let usual = self.rate(i, usual_crowd[i]);
                            let rate = self.rate(i, crowd[i]);
                            // the shortfall kills through famine alone; deaths from crowding are a usual year's
                            let usual_dying = if usual < 0.0 { -expm1(usual) } else { 0.0 };
                            let dying = famine.max(usual_dying);
                            let survivors = pop[j] * (1.0 - dying);
                            starved[j] = pop[j] * (dying - usual_dying);
                            let would = if usual > 0.0 { pop[j] * expm1(usual) } else { 0.0 };
                            let born = if rate > 0.0 { survivors * expm1(rate) } else { 0.0 };
                            unborn[j] = (would - born).max(0.0);
                            pop[j] = if rate > 0.0 { survivors * exp(rate) } else { survivors };
                            push[j] += FAMINE_FLIGHT * short;
                        }
                    });
                self.last_starved = starved;
                self.last_unborn = unborn;
            }
        }

        if farming {
            self.farm(world, year, &pop, &mut f, gains, sea);
        }
        let moved = self.migrate(world, year, &pop, &f, farming, &push, &room_g, &room_f, sea);
        self.support = Some(support);

        // die-out, farming share, communities
        let mut new_pop = Vec::with_capacity(size);
        let mut lost = Vec::new();
        for (s, m) in moved.iter().enumerate() {
            for l in 0..rows {
                let i = s * rows + l;
                let mut here = m.pop[l];
                if here < EXTINCT_POP {
                    here = 0.0;
                    if self.people.tech[i] > 0 {
                        self.people.tech[i] = 0;
                        lost.push(i);
                    }
                }
                new_pop.push(here);
                if farming {
                    let mut farmers = m.farmers[l].max(0.0).min(here);
                    if farmers < FARMER_FLOOR {
                        farmers = 0.0; // a stray farmer or two goes back to gathering
                    }
                    self.people.farming[i] = if here > 0.0 { (farmers / here) as f32 } else { 0.0 };
                }
            }
        }
        if !lost.is_empty() {
            self.recache(&lost);
        }
        self.last_settled = moved
            .into_iter()
            .enumerate()
            .map(|(s, m)| {
                let settled: Vec<(usize, usize)> =
                    m.settled.into_iter().filter(|&(row, _)| new_pop[s * rows + row] > 0.0).collect();
                for &(row, from) in &settled {
                    comm[s * rows + row] = comm[s * rows + from]; // the biggest sender's community
                }
                settled
            })
            .collect();
        for i in 0..size {
            if new_pop[i] == 0.0 {
                comm[i] = -1;
            }
        }
        self.people.pop = new_pop;

        if year.rem_euclid(TECH_EVERY) == 0 {
            self.hearths(world, year, &crowd);
            if farming {
                self.techniques(world, year);
            }
        }
        if farming || !self.people.hearths.is_empty() {
            for l in 0..rows {
                let reached = (0..n).any(|s| {
                    let i = s * rows + l;
                    self.established(i) && self.people.farming[i] >= FARMED_AT
                });
                if reached && self.people.farmed_since[l] < 0 {
                    self.people.farmed_since[l] = year as i32;
                }
            }
        }
        self.people.year = year;
    }

    /// Local conversion where a real farming group exists (abandonment wherever farming does not pay), and conversion
    /// of new cells by contact with farming neighbours: a keyed chance per year.
    fn farm(&self, world: &World, year: i64, pop: &[f64], f: &mut [f64], gains: &[f64], sea: Option<&[i8]>) {
        let (n, rows) = (self.species, self.rows);
        let est: Vec<bool> = (0..n * rows).map(|i| pop[i] * f[i] >= MIN_FARMERS).collect();
        let grows = |i: usize, f: &[f64]| if gains[i] > 0.0 { est[i] } else { f[i] > 0.0 };
        for l in 0..rows {
            if !(0..n).any(|s| grows(s * rows + l, f)) {
                continue;
            }
            for s in 0..n {
                let i = s * rows + l;
                let grow = grows(i, f) as u8 as f64;
                let fc = f[i];
                f[i] = clip(fc + ADOPT_RATE * self.leaning[s] * fc * (1.0 - fc) * gains[i] * grow);
            }
        }

        if self.spread_rate <= 0.0 || !est.iter().any(|&e| e) {
            return;
        }
        let mut best = vec![0.0f64; rows];
        for i in 0..n * rows {
            if est[i] {
                best[i % rows] = 1.0;
            }
        }
        // with seafaring, straits nobody at either end can cross are shut
        let reach: Option<Vec<i8>> = sea.map(|level| {
            let mut reach = vec![0i8; rows];
            for i in 0..n * rows {
                if pop[i] > 0.0 {
                    reach[i % rows] = reach[i % rows].max(level[i]);
                }
            }
            reach
        });
        let mut hazard = vec![0.0; n * rows];
        for l in 0..rows {
            if best[l] == 0.0 {
                continue;
            }
            for e in world.edge_start[l]..world.edge_start[l + 1] {
                let dst = world.edges[e].dst as usize;
                let mut contact = self.land.contact_e[e];
                if let Some(reach) = &reach {
                    contact *= (world.sea_need(e) <= reach[l].max(reach[dst])) as u8 as f64;
                }
                for s in 0..n {
                    let strength = est[s * rows + l] as u8 as f64;
                    hazard[s * rows + dst] += contact * (strength * (1.0 - ACROSS_SPECIES) + ACROSS_SPECIES * best[l]);
                }
            }
        }
        // farmers of another species in the same cell teach as a neighbour at no distance would, at most once a
        // century or so
        let beside = ACROSS_SPECIES * CONTACT_KM_YEAR * self.spread_rate / 100.0;
        let draws = Draws::new(self.seed, "peoples.contact", year, 0);
        for s in 0..n {
            for l in 0..rows {
                let i = s * rows + l;
                let strength = est[i] as u8 as f64;
                hazard[i] += beside * (best[l] - strength).max(0.0);
                hazard[i] *= self.leaning[s]
                    * gains[i].max(0.0)
                    * (pop[i] > 0.0) as u8 as f64
                    * (!est[i]) as u8 as f64;
                if hazard[i] > 0.0 && draws.uniform(i as u64) < hazard[i] {
                    let people = pop[i];
                    let farmers = (people * f[i]).max(people.min(MIN_FARMERS.max(SEED_SHARE * people)));
                    f[i] = farmers / people;
                }
            }
        }
    }

    /// Gatherers and farmers each move toward the room their way of life finds. The species do not touch each other
    /// here, so each may have a core.
    #[allow(clippy::too_many_arguments)]
    fn migrate(&self, world: &World, year: i64, pop: &[f64], f: &[f64], farming: bool, push: &[f64], room_g: &[f64],
               room_f: &[f64], sea: Option<&[i8]>) -> Vec<Moved> {
        let draws = Draws::new(self.seed, "peoples.settle", year, 0);
        let one = |s: usize| {
            let rows = self.rows;
            let own = s * rows..(s + 1) * rows;
            let (pop, f, push) = (&pop[own.clone()], &f[own.clone()], &push[own.clone()]);
            let room_g = &room_g[own.clone()];
            let room_f = if farming { &room_f[own.clone()] } else { &[][..] };
            let level = sea.map(|level| &level[own.clone()]);
            let edges = world.edges.len() as u64;
            let (mut came, mut left) = (vec![0.0; rows], vec![0.0; rows]);
            let (mut came_f, mut left_f) = (vec![0.0; rows], vec![0.0; rows]);
            let mut from = vec![(0.0f64, usize::MAX); rows]; // the biggest sender into each empty row
            let (mut rate, mut rate_f) = (Vec::new(), Vec::new());
            for l in 0..rows {
                if !(pop[l] > 0.0) {
                    continue;
                }
                rate.clear();
                rate_f.clear();
                let mut out = 0.0;
                let here = world.edge_start[l]..world.edge_start[l + 1];
                for e in here.clone() {
                    let dst = world.edges[e].dst as usize;
                    let mut base = self.land.move_e[e] * (self.movement[s] * push[l]);
                    if let Some(level) = level {
                        base *= (level[l] >= world.sea_need(e)) as u8 as f64; // only the water they can cross
                    }
                    let mut r = base * room_g[dst];
                    if farming {
                        let rf = base * FARMER_MOBILITY * room_f[dst];
                        r += (rf - r) * f[l];
                        rate_f.push(rf);
                    }
                    out += r;
                    rate.push(r);
                }
                let scale = if out > MAX_OUT { MAX_OUT / out } else { 1.0 };
                let farmers = pop[l] * f[l];
                for (k, e) in here.enumerate() {
                    let dst = world.edges[e].dst as usize;
                    let mut flow = pop[l] * (rate[k] * scale);
                    let mut flow_f = if farming { farmers * (rate_f[k] * scale) } else { 0.0 };
                    let empty = pop[dst] == 0.0;
                    if empty && flow < SETTLE_MIN && flow > 0.0 {
                        // a trickle cannot settle empty land: now and then a whole party goes instead (same mean)
                        let party = SETTLE_MIN.min(pop[l] * MAX_OUT / self.land.z[l]);
                        let draw = draws.uniform(e as u64 + s as u64 * edges);
                        let times = if draw * SETTLE_MIN < flow { party / flow } else { 0.0 };
                        flow *= times;
                        flow_f *= times;
                    }
                    came[dst] += flow;
                    left[l] += flow;
                    came_f[dst] += flow_f;
                    left_f[l] += flow_f;
                    // (rows come in order, so of equal flows the first, the smaller sender, stays)
                    if empty && flow > 0.0 && (from[dst].1 == usize::MAX || flow > from[dst].0) {
                        from[dst] = (flow, l);
                    }
                }
            }
            let moved = (0..rows).map(|l| (pop[l] + (came[l] - left[l])).max(0.0)).collect();
            let farmers = if farming {
                (0..rows).map(|l| pop[l] * f[l] + (came_f[l] - left_f[l])).collect()
            } else {
                Vec::new()
            };
            let settled =
                from.iter().enumerate().filter(|(_, b)| b.1 != usize::MAX).map(|(dst, b)| (dst, b.1)).collect();
            Moved { pop: moved, farmers, settled }
        };
        (0..self.species).into_par_iter().map(one).collect()
    }

    fn hearths(&mut self, world: &World, year: i64, crowd: &[f64]) {
        if self.hearth_rate <= 0.0 {
            return;
        }
        let (n, rows) = (self.species, self.rows);
        let farmed: Vec<bool> = (0..rows).map(|l| (0..n).any(|s| self.established(s * rows + l))).collect();
        let mut near = farmed.clone();
        for e in &world.edges {
            if farmed[e.src as usize] {
                near[e.dst as usize] = true;
            }
        }
        let often = HEARTH_HAZARD * self.hearth_rate * self.land.hearth_area * self.land.hearth_scarce;
        let draws = Draws::new(self.seed, "peoples.hearth", year, 0);
        let mut done = vec![false; rows];
        for s in 0..n {
            for l in 0..rows {
                let i = s * rows + l;
                if !(self.people.pop[i] > 0.0) || near[l] {
                    continue;
                }
                let dense = clip(self.people.pop[i] / (world.area_km2[l] * FORAGE_MAX).max(1e-9));
                let full = clip(crowd[i]);
                let ready = full * full * dense * self.land.hearth_land[l];
                let hazard = often * self.leaning[s] * ready * TECH_EVERY as f64;
                if hazard > 0.0 && draws.uniform(i as u64) < hazard && !done[l] {
                    done[l] = true;
                    let people = self.people.pop[i];
                    self.people.farming[i] = (people.min(MIN_FARMERS.max(HEARTH_SHARE * people)) / people) as f32;
                    self.people.hearths.push(Hearth { year, row: l, species: s });
                }
            }
        }
    }

    /// Only cells with farmers can invent or adopt.
    fn techniques(&mut self, world: &World, year: i64) {
        let (n, rows) = (self.species, self.rows);
        let farmer: Vec<bool> =
            (0..n * rows).map(|i| self.people.farming[i] >= TECH_FARMERS && self.established(i)).collect();
        let cols: Vec<usize> = (0..rows).filter(|&l| (0..n).any(|s| farmer[s * rows + l])).collect();
        if cols.is_empty() {
            return;
        }
        let count = cols.len();
        // what these cells knew before this year's finds
        let known: Vec<usize> =
            (0..n).flat_map(|s| cols.iter().map(move |&l| s * rows + l)).map(|i| self.people.tech[i] as usize).collect();
        let draws = Draws::new(self.seed, "peoples.tech", year, 0);
        for b in 0..TECHNIQUES {
            let bit = 1u8 << b;
            // (species, cols) the chance of inventing it, where it is wanted
            let mut chance = vec![0.0; n * count];
            let mut want = vec![false; n * count];
            let mut pays = vec![0.0; n * count];
            for s in 0..n {
                for (c, &l) in cols.iter().enumerate() {
                    let (k, i) = (s * count + c, s * rows + l);
                    let base = self.land.best[known[k] * rows + l];
                    let up = self.land.best[(known[k] | bit as usize) * rows + l];
                    let ratio = if base > 0.0 { up / base } else { 1.0 };
                    pays[k] = clip((ratio - 1.0) / TECH_PAYS);
                    want[k] = known[k] & bit as usize == 0 && farmer[i] && pays[k] > 0.0;
                    let since = self.people.farmed_since[l];
                    let old = since >= 0 && year - since as i64 >= TECH_MIN_YEARS;
                    chance[k] = TECH_INVENT * self.leaning[s] * pays[k] * old as u8 as f64;
                }
            }
            if !want.iter().any(|&w| w) {
                continue;
            }
            let knows: Vec<bool> = (0..n * rows).map(|i| farmer[i] && self.people.tech[i] & bit != 0).collect();
            if knows.iter().any(|&k| k) {
                let anyone: Vec<f64> =
                    (0..rows).map(|l| (0..n).any(|s| knows[s * rows + l]) as u8 as f64).collect();
                for s in 0..n {
                    for (c, &l) in cols.iter().enumerate() {
                        let mut heard = 0.0; // from farming neighbours who know it
                        for e in world.edges_from(l) {
                            let nb = e.dst as usize;
                            if (0..n).any(|t| farmer[t * rows + nb]) {
                                heard += (knows[s * rows + nb] as u8 as f64) * (1.0 - ACROSS_SPECIES)
                                    + ACROSS_SPECIES * anyone[nb];
                            }
                        }
                        let k = s * count + c;
                        let local = ACROSS_SPECIES * anyone[l]; // another species in the cell knows it
                        let share = heard / self.land.z[l];
                        chance[k] += TECH_SPREAD * self.spread_rate * self.leaning[s] * share.max(local) * pays[k];
                    }
                }
            }
            let mut got = Vec::new();
            for s in 0..n {
                for (c, &l) in cols.iter().enumerate() {
                    let k = s * count + c;
                    let p = clip(chance[k] * TECH_EVERY as f64) * want[k] as u8 as f64;
                    let i = s * rows + l;
                    if p > 0.0 && draws.uniform(i as u64 * TECHNIQUES as u64 + b as u64) < p {
                        got.push(i);
                    }
                }
            }
            if !got.is_empty() {
                for &i in &got {
                    self.people.tech[i] |= bit;
                }
                self.recache(&got);
            }
        }
    }

    /// A party of species s goes from row src to row dst (a voyage), taking its share of the farmers and the
    /// techniques it knows. People are moved, never made or lost; the caller gives the community. Returns the share
    /// the newcomers make of those now at dst (for the looks of the people there), None if nobody went.
    pub fn move_party(&mut self, s: usize, src: usize, dst: usize, people: f64) -> Option<f64> {
        if src == dst {
            return None;
        }
        let (i, j) = (s * self.rows + src, s * self.rows + dst);
        let p = &mut self.people;
        let people = people.min(p.pop[i]);
        if !(people > 0.0) {
            return None;
        }
        let from = p.farming[i] as f64;
        let farmers = p.pop[j] * p.farming[j] as f64 + people * from;
        p.pop[i] -= people;
        p.pop[j] += people;
        p.farming[j] = (farmers / p.pop[j]) as f32;
        let share = people / p.pop[j];
        if from > 0.0 && p.tech[i] & !p.tech[j] != 0 {
            p.tech[j] |= p.tech[i];
            self.recache(&[j]);
        }
        Some(share)
    }
}

fn pool(threads: usize) -> rayon::ThreadPool {
    rayon::ThreadPoolBuilder::new().num_threads(threads).build().expect("the cores to work with")
}


/// What `make` gives for each of `size` places, worked out by however many cores there are.
fn filled(size: usize, make: impl Fn(usize) -> f64 + Sync + Send) -> Vec<f64> {
    (0..size).into_par_iter().with_min_len(CHUNK).map(make).collect()
}

fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a[0] * b[0] + a[2] * b[2] + a[1] * b[1]
}

/// As NumPy's: between the two nearest ranks.
fn percentile(values: &[f64], q: f64) -> f64 {
    let mut sorted = values.to_vec();
    sorted.sort_by(f64::total_cmp);
    let at = (sorted.len() - 1) as f64 * q / 100.0;
    let low = at.floor() as usize;
    let high = (low + 1).min(sorted.len() - 1);
    sorted[low] + (sorted[high] - sorted[low]) * (at - low as f64)
}

/// Dry land of the landmass (cells joined by land edges) each row belongs to.
fn region_km2(world: &World) -> Vec<f64> {
    let rows = world.size;
    let mut root: Vec<usize> = (0..rows).collect();
    fn find(root: &mut [usize], mut x: usize) -> usize {
        while root[x] != x {
            root[x] = root[root[x]];
            x = root[x];
        }
        x
    }
    for e in world.edges.iter().filter(|e| !e.sea) {
        let (a, b) = (find(&mut root, e.src as usize), find(&mut root, e.dst as usize));
        root[a.max(b)] = a.min(b);
    }
    let mut total = vec![0.0; rows];
    let label: Vec<usize> = (0..rows).map(|l| find(&mut root, l)).collect();
    for l in 0..rows {
        total[label[l]] += world.area_km2[l];
    }
    label.into_iter().map(|l| total[l]).collect()
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Conditions { farm_factor, wild_factor, species_factor, death, standing, species_death, standing_forage });
crate::snap_struct!(Hearth { year, row, species });
crate::snap_struct!(People { pop, farming, tech, farmed_since, soil, hearths, year });
crate::snap_struct!(Land { hab, forage_land, best, hearth_land, hearth_area, hearth_scarce, move_e, contact_e, z, fragile });
crate::snap_struct!(Support { year, real, farm, gain, inv_farm });
crate::snap_struct!(Moved { pop, farmers, settled });

// (what `Engine::new` made from the scenario stays; the people and the land as they have become are saved)
crate::snap_part!(Peoples {
    save: people, under, forage_k, support, last_killed, last_starved, last_unborn, last_settled;
    part: ;
    opt: ;
    land: land;
    keep: species, rows, seed, hearth_rate, spread_rate, leaning, movement, growth, ranges, homelands, founders;
    skip: pool
});
