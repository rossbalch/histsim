//! How people look: each place's average features, which drift, mix with the neighbours' and slowly suit the climate
//! (legacy/python/histsim/sim/looks.py).

use rayon::prelude::*;

use crate::maths::{cos, exp, pow, sin};
use crate::rng::Stream;
use crate::scenario::Scenario;
use crate::world::World;

pub const HUES: [&str; 5] = ["blue", "green", "yellow", "purple", "red"];
/// skin, build, nose, curl, fair, red, eyes, fold, lips, face, bridge, line_skin, line_hair
pub const N: usize = 13;
const SKIN: usize = 0;
const BUILD: usize = 1;
const NOSE: usize = 2;
const CURL: usize = 3;
const FAIR: usize = 4;
const EYES: usize = 6;
const LINE_SKIN: usize = 11;
const LINE_HAIR: usize = 12;
/// (feature, generations) of those that adapt
const ADAPT: [(usize, f64); 4] = [(SKIN, 200.0), (BUILD, 300.0), (NOSE, 300.0), (CURL, 350.0)];
/// (feature, value at 38 degrees, past 55, generations): what spreads at northern latitudes
const NORTHERN: [(usize, f64, f64, f64); 2] = [(FAIR, 0.28, 0.66, 8.0), (EYES, 0.36, 0.68, 8.0)];
const SPREAD: [f64; N] = [0.13, 0.17, 0.15, 0.14, 0.24, 0.14, 0.24, 0.18, 0.16, 0.18, 0.17, 0.0, 0.0];
const EVERY: i64 = 25;
const GENE_FLOW: f64 = 0.08;
const DRIFT: f64 = 0.004;
const GENERATION_SHARE: f64 = 0.45;
const SELECT_PALE: f64 = 80.0;
const FARMER: f64 = 0.4;
const DRY_NORTH: f64 = 0.35;
const BEND: f64 = 0.12;
const SELECT_BELOW: f64 = 30.0;
const SELECT_LATITUDE: f64 = 7.0;
const CURL_NORTH: f64 = 16.0;
const PALEST: f64 = 0.13;
const LEAN_SKIN: f64 = 0.56;
const LEAN_HAIR: f64 = 0.85;
const FOUNDER: f64 = 0.10;
const DIET_DEEP: f64 = 0.36;
const DIET_SLOWS: f64 = 0.92;
const DIET_HASTE: f64 = 25.0;
const ARCTIC: f64 = -2.0;

fn clip(x: f64, low: f64, high: f64) -> f64 {
    x.clamp(low, high)
}

fn unit(x: f64) -> f64 {
    x.clamp(0.0, 1.0)
}

/// How far a lineage's leaning moves what spreads: the full width only at high latitudes.
fn lineage_hair(feature: usize, leaning: f64, lat: f64) -> f64 {
    let width = LEAN_HAIR * if feature == FAIR { 1.0 } else { 0.75 } * (0.55 + 0.45 * unit((lat.abs() - 38.0) / 17.0));
    (leaning - 0.5) * width
}

pub struct Looks {
    seed: i64,
    pace: f64,
    lifespan: Vec<f64>,
    hues_of: Vec<Vec<usize>>,
    hue_chance: Vec<f64>,
    rows: usize,
    /// (features, rows): what the latitude and climate lean towards
    favoured: Vec<f32>,
    weak: Vec<f64>,
    country: Vec<f64>,
    away: Vec<f64>,
    hunting: Vec<f64>,
    lat: Vec<f64>,
    links: Vec<(usize, usize)>,
    /// (species, features, rows)
    pub avg: Vec<f32>,
    /// (species, rows)
    pub known: Vec<bool>,
    /// (species, hues, rows)
    pub hue: Vec<f32>,
}

impl Looks {
    pub fn new(w: &World, scenario: &Scenario, seed: i64) -> Looks {
        let (species, rows) = (scenario.species.len(), w.size);
        let mut looks = Looks {
            seed,
            pace: scenario.looks_pace,
            lifespan: scenario.species.iter().map(|s| s.lifespan).collect(),
            hues_of: scenario
                .species
                .iter()
                .map(|s| s.hues.iter().filter_map(|h| HUES.iter().position(|x| x == h)).collect())
                .collect(),
            hue_chance: scenario.species.iter().map(|s| s.hue_chance).collect(),
            rows,
            favoured: Vec::new(),
            weak: Vec::new(),
            country: Vec::new(),
            away: Vec::new(),
            hunting: Vec::new(),
            lat: Vec::new(),
            links: Vec::new(),
            avg: vec![0.0; species * N * rows],
            known: vec![false; species * rows],
            hue: vec![0.0; species * HUES.len() * rows],
        };
        looks.reland(w);
        looks
    }

    pub fn reland(&mut self, w: &World) {
        let rows = w.size;
        let radians = std::f64::consts::PI / 180.0;
        // the strength of sunlight, about 1 on a clear tropical lowland
        let sun: Vec<f64> = (0..rows)
            .map(|l| {
                let cloud = unit(w.rain_year[l] / 3000.0);
                pow(cos(w.lat[l] * radians), 2.5)
                    * (1.0 + 0.08 * clip(w.elevation_m[l], 0.0, 5000.0) / 1000.0)
                    * (1.0 - 0.22 * cloud)
            })
            .collect();
        // how weak the sun is, and how strongly fair hair and light eyes spread (cool, moist, high latitudes)
        self.weak = sun.iter().map(|&s| unit((0.60 - s) / 0.28)).collect();
        self.country = (0..rows)
            .map(|l| {
                let moist = unit((w.rain_year[l] - 250.0) / 350.0);
                let cool = unit((17.0 - w.temp_year[l]) / 6.0) * unit((w.temp_year[l] + 12.0) / 8.0);
                unit((w.lat[l].abs() - 36.0) / 8.0) * (DRY_NORTH + (1.0 - DRY_NORTH) * moist * cool)
            })
            .collect();
        let mut favoured = vec![0.5f32; N * rows];
        for l in 0..rows {
            let warm = unit((w.temp_year[l] + 5.0) / 33.0);
            let step = unit((sun[l] - 0.22) / 0.74);
            let middle = sin(std::f64::consts::PI * unit((step - 0.15) / 0.8)); // nothing at either end
            let mut set = |k: usize, v: f64| favoured[k * rows + l] = v as f32;
            set(SKIN, clip(step - BEND * middle, PALEST, 0.92));
            set(BUILD, unit(0.1 + 0.8 * warm));
            set(NOSE, unit(0.1 + 0.55 * warm + 0.25 * unit(w.rain_year[l] / 2000.0)));
            set(CURL, clip(0.65 * sun[l] + 0.65 * warm - 0.35, 0.02, 0.98));
            let high = unit((w.lat[l].abs() - 38.0) / 17.0);
            for (k, near, far, _) in NORTHERN {
                let value = near + (far - near) * high;
                set(k, 0.5 + (value - 0.5) * (self.country[l] > 0.0) as u8 as f64);
            }
        }
        self.favoured = favoured;
        self.away = (0..rows).map(|l| unit((w.lat[l].abs() - 15.0) / 20.0)).collect();
        self.hunting = (0..rows)
            .map(|l| (w.coast[l] as u8 as f64).max(unit((ARCTIC + 2.0 - w.temp_year[l]) / 4.0)))
            .collect();
        self.lat = w.lat.clone();
        self.links = w.edges.iter().filter(|e| !e.sea).map(|e| (e.src as usize, e.dst as usize)).collect();
    }

    // ── founding and movement ──
    /// `groups`: (species, rows) of each founding group.
    pub fn found(&mut self, groups: &[(usize, Vec<usize>)]) {
        let rows = self.rows;
        let mut leans = vec![[0.0f64; 2]; groups.len()];
        for s in 0..self.lifespan.len() {
            // a species' founding groups lean apart, from one another
            let mine: Vec<usize> = (0..groups.len()).filter(|&g| groups[g].0 == s).collect();
            let mut gen = Stream::new(self.seed, "looks.lines", 0, s as i64);
            for k in 0..2 {
                let mut order: Vec<usize> = (0..mine.len()).collect();
                gen.shuffle(&mut order);
                for (&g, place) in mine.iter().zip(order) {
                    leans[g][k] = (place as f64 + gen.random()) / mine.len().max(1) as f64;
                }
            }
        }
        for (g, (s, group)) in groups.iter().enumerate() {
            let s = *s;
            let mut gen = Stream::new(self.seed, "looks.found", 0, g as i64);
            let mut mine: [f64; N] = std::array::from_fn(|_| 0.12 + (0.88 - 0.12) * gen.random()); // its own marks
            let here: [f64; N] = std::array::from_fn(|k| {
                // (in single precision, as the table is kept)
                group.iter().map(|&l| self.favoured[k * rows + l]).sum::<f32>() as f64 / group.len() as f64
            });
            for (k, _) in ADAPT {
                // already suited to the homeland (added in single precision, as in Python)
                mine[k] = unit((here[k] as f32 + (0.05 * gen.normal()) as f32) as f64);
            }
            (mine[LINE_SKIN], mine[LINE_HAIR]) = (leans[g][0], leans[g][1]);
            mine[SKIN] = clip(mine[SKIN] + (leans[g][0] - 0.5) * LEAN_SKIN, 0.03, 0.96);
            let felt = group.iter().map(|&l| self.country[l]).sum::<f64>() / group.len() as f64;
            let lat = group.iter().map(|&l| self.lat[l].abs()).sum::<f64>() / group.len() as f64;
            for (k, ..) in NORTHERN {
                let value = if felt == 0.0 {
                    here[k]
                } else {
                    let there: Vec<f32> = group
                        .iter()
                        .filter(|&&l| self.country[l] > 0.0)
                        .map(|&l| self.favoured[k * rows + l])
                        .collect();
                    (there.iter().sum::<f32>() / there.len() as f32) as f64
                };
                let target = value + lineage_hair(k, leans[g][1], lat);
                mine[k] += felt * (clip(target, 0.05, 0.97) - mine[k]);
            }
            for &l in group {
                for k in 0..N {
                    self.avg[(s * N + k) * rows + l] = mine[k] as f32;
                }
                self.known[s * rows + l] = true;
            }
            self.roll_hue(g, s, group);
        }
    }

    /// A founding group of a species that has hues may carry one.
    fn roll_hue(&mut self, g: usize, s: usize, group: &[usize]) {
        let rows = self.rows;
        for k in 0..HUES.len() {
            for &l in group {
                self.hue[(s * HUES.len() + k) * rows + l] = 0.0;
            }
        }
        if self.hues_of[s].is_empty() {
            return;
        }
        let mut gen = Stream::new(self.seed, "looks.hue", 0, g as i64);
        if gen.random() >= self.hue_chance[s] {
            return;
        }
        let kind = self.hues_of[s][gen.below(self.hues_of[s].len() as u64) as usize];
        let strength = (0.6 + (1.0 - 0.6) * gen.random()) as f32;
        for &l in group {
            self.hue[(s * HUES.len() + kind) * rows + l] = strength;
        }
    }

    /// People went from one row to another and are now `share` of those there.
    pub fn moved(&mut self, s: usize, src: usize, dst: usize, share: f64) {
        let rows = self.rows;
        if !self.known[s * rows + src] {
            return;
        }
        let share = if self.known[s * rows + dst] { unit(share) } else { 1.0 };
        let (keep, take) = ((1.0 - share) as f32, share as f32);
        for k in 0..N {
            let base = (s * N + k) * rows;
            self.avg[base + dst] = keep * self.avg[base + dst] + take * self.avg[base + src];
        }
        for k in 0..HUES.len() {
            let base = (s * HUES.len() + k) * rows;
            self.hue[base + dst] = keep * self.hue[base + dst] + take * self.hue[base + src];
        }
        self.known[s * rows + dst] = true;
    }

    /// A year: settlers bring their looks, and every so often places mix, drift and adapt. `settled`: per species the
    /// rows newly settled with their senders; `below`: (species, rows) share living under the mountains.
    pub fn step(&mut self, year: i64, settled: &[Vec<(usize, usize)>], pop: &[f64], farming: &[f32],
                below: Option<&[f64]>) {
        let rows = self.rows;
        for (s, moved) in settled.iter().enumerate() {
            if moved.is_empty() {
                continue;
            }
            for (planes, count, values) in [(s * N, N, &mut self.avg), (s * HUES.len(), HUES.len(), &mut self.hue)] {
                for k in 0..count {
                    let base = (planes + k) * rows;
                    let carried: Vec<f32> = moved.iter().map(|&(_, from)| values[base + from]).collect();
                    for (&(to, _), v) in moved.iter().zip(carried) {
                        values[base + to] = v;
                    }
                }
            }
            let carried: Vec<bool> = moved.iter().map(|&(_, from)| self.known[s * rows + from]).collect();
            for (&(to, _), known) in moved.iter().zip(carried) {
                self.known[s * rows + to] = known;
            }
            let mut gen = Stream::new(self.seed, "looks.settle", year, s as i64);
            for k in [LINE_SKIN, LINE_HAIR] {
                for &(to, _) in moved {
                    let shift = FOUNDER * gen.normal() * self.known[s * rows + to] as u8 as f64;
                    let at = (s * N + k) * rows + to;
                    self.avg[at] = (self.avg[at] as f64 + shift).clamp(0.0, 1.0) as f32;
                }
            }
        }
        if year.rem_euclid(EVERY) == 0 {
            for s in 0..self.lifespan.len() {
                self.mix(year, s, &pop[s * rows..][..rows], &farming[s * rows..][..rows],
                         below.map(|b| &b[s * rows..][..rows]));
            }
        }
    }

    fn mix(&mut self, year: i64, s: usize, pop: &[f64], farming: &[f32], below: Option<&[f64]>) {
        let rows = self.rows;
        let lived: Vec<bool> = pop.iter().map(|&p| p > 0.0).collect();
        let (first, hue_first) = (s * N * rows, s * HUES.len() * rows);
        for l in 0..rows {
            self.known[s * rows + l] &= lived[l];
            if !lived[l] {
                (0..N).for_each(|k| self.avg[first + k * rows + l] = 0.0);
                (0..HUES.len()).for_each(|k| self.hue[hue_first + k * rows + l] = 0.0);
            }
        }
        let have: Vec<bool> = self.known[s * rows..][..rows].to_vec();
        let mut a: Vec<f64> = self.avg[first..first + N * rows].iter().map(|&v| v as f64).collect();
        let weight: Vec<f64> = (0..rows).map(|l| if have[l] { pop[l] } else { 0.0 }).collect();
        let links: Vec<(usize, usize)> =
            self.links.iter().copied().filter(|&(x, y)| have[x] && have[y]).collect();
        let mut total = vec![0.0; rows];
        for &(x, y) in &links {
            total[x] += weight[y];
        }
        let mixed = |plane: &[f64]| -> Vec<f64> {
            let mut near = vec![0.0; rows];
            for &(x, y) in &links {
                near[x] += weight[y] * plane[y];
            }
            (0..rows).map(|l| if total[l] > 0.0 { near[l] / total[l] } else { plane[l] }).collect()
        };
        // (each plane is its own sum, in the same order as ever, so the cores may take one each)
        a.par_chunks_mut(rows).for_each(|plane| {
            let near = mixed(plane);
            plane.iter_mut().zip(near).for_each(|(v, n)| *v += GENE_FLOW * (n - *v));
        });
        // hues pass between neighbours like the rest, and do not adapt
        if self.hue[hue_first..hue_first + HUES.len() * rows].iter().any(|&v| v != 0.0) {
            self.hue[hue_first..hue_first + HUES.len() * rows].par_chunks_mut(rows).for_each(|out| {
                let plane: Vec<f64> = out.iter().map(|&v| v as f64).collect();
                let near = mixed(&plane);
                for l in 0..rows {
                    let v = (plane[l] + GENE_FLOW * (near[l] - plane[l])) * lived[l] as u8 as f64;
                    out[l] = v as f32;
                }
            });
        }
        let generations = self.pace * EVERY as f64 / (GENERATION_SHARE * self.lifespan[s]);
        let farmed: Vec<f32> = farming.iter().map(|&v| v.clamp(0.0, 1.0)).collect();
        let farmers: Vec<f64> = farmed.iter().map(|&v| (FARMER as f32 + v) as f64).collect();
        // how far people here live by sea and hunt
        let fed: Vec<f64> = (0..rows).map(|l| self.hunting[l] * (1.0f32 - farmed[l]) as f64).collect();
        let leaning: Vec<f64> = a[LINE_SKIN * rows..][..rows].iter().map(|v| v - 0.5).collect();
        for (k, slow) in ADAPT {
            for l in 0..rows {
                let mut target = self.favoured[k * rows + l] as f64;
                let mut haste = 1.0;
                let now = a[k * rows + l];
                if k == SKIN {
                    // weak sun selects for pale skin far harder than strong sun for deep
                    target = clip(target + leaning[l] * LEAN_SKIN + DIET_DEEP * self.weak[l] * fed[l], 0.03, 0.96);
                    let paling = (SELECT_PALE * self.weak[l] + SELECT_LATITUDE * self.away[l]) * farmers[l]
                        * (1.0 - DIET_SLOWS * fed[l]);
                    haste = 1.0 + if target < now { paling } else { DIET_HASTE * self.weak[l] * fed[l] };
                    if let Some(below) = below {
                        // below ground there is no sun at all
                        target = target * (1.0 - below[l]) + PALEST * below[l];
                        haste += SELECT_BELOW * below[l];
                    }
                } else if k == CURL {
                    haste = 1.0 + CURL_NORTH * self.country[l];
                }
                a[k * rows + l] = now + (1.0 - exp(-generations * haste / slow)) * (target - now);
            }
        }
        for (k, _, _, slow) in NORTHERN {
            for l in 0..rows {
                let hair = lineage_hair(k, a[LINE_HAIR * rows + l], self.lat[l]);
                let target = clip(self.favoured[k * rows + l] as f64 + hair, 0.05, 0.97);
                let now = a[k * rows + l];
                // (the pace of this one is in single precision, as in Python)
                let pace = 1.0f32 - exp((-generations as f32 * farmers[l] as f32 / slow as f32) as f64) as f32;
                a[k * rows + l] =
                    now + self.country[l] * (1.0 - DIET_SLOWS * fed[l]) * pace as f64 * (target - now);
            }
        }
        let mut gen = Stream::new(self.seed, "looks.drift", year, s as i64);
        for v in a.iter_mut() {
            *v = unit(*v + DRIFT * gen.normal());
        }
        // people with no looks yet (none should be): the species' average
        if (0..rows).any(|l| lived[l] && !have[l]) {
            let held = have.iter().filter(|&&h| h).count();
            let averages: Vec<f64> = (0..N)
                .map(|k| (0..rows).filter(|&l| have[l]).map(|l| a[k * rows + l]).sum::<f64>() / held as f64)
                .collect();
            for l in (0..rows).filter(|&l| lived[l] && !have[l]) {
                for k in 0..N {
                    a[k * rows + l] =
                        if held > 0 { averages[k] } else { self.favoured[k * rows + l] as f64 };
                }
            }
        }
        for l in (0..rows).filter(|&l| !lived[l]) {
            (0..N).for_each(|k| a[k * rows + l] = 0.0);
        }
        self.avg[first..first + N * rows].iter_mut().zip(&a).for_each(|(out, &v)| *out = v as f32);
        self.known[s * rows..][..rows].copy_from_slice(&lived);
    }

    // ── people ──
    /// The average looks of a species' people at a row (what the climate favours where none are recorded).
    pub fn of(&self, s: usize, row: usize) -> [f64; N] {
        let rows = self.rows;
        if self.known[s * rows + row] {
            std::array::from_fn(|k| self.avg[(s * N + k) * rows + row] as f64)
        } else {
            std::array::from_fn(|k| self.favoured[k * rows + row] as f64)
        }
    }

    /// One person's looks: from their parents if given, else from the people of their home.
    pub fn person(&self, s: usize, row: usize, key: i64, parents: &[[f64; N]]) -> [f64; N] {
        let mut gen = Stream::new(self.seed, "looks.person", s as i64, key);
        let base: [f64; N] = if parents.is_empty() {
            self.of(s, row)
        } else {
            std::array::from_fn(|k| parents.iter().map(|p| p[k]).sum::<f64>() / parents.len() as f64)
        };
        let share = if parents.is_empty() { 1.0 } else { 0.6 };
        std::array::from_fn(|k| unit(base[k] + gen.normal() * (SPREAD[k] * share)))
    }

    /// One person's skin hue (into HUES) and how strong it is.
    pub fn hue_of(&self, s: usize, row: usize, key: i64) -> Option<(usize, f64)> {
        let rows = self.rows;
        let base: [f64; 5] = std::array::from_fn(|k| {
            if self.known[s * rows + row] { self.hue[(s * HUES.len() + k) * rows + row] as f64 } else { 0.0 }
        });
        let total: f64 = base.iter().sum();
        if total < 0.05 {
            return None;
        }
        let mut gen = Stream::new(self.seed, "looks.hue.person", s as i64, key);
        let kind = gen.weighted(&base);
        let strength = unit(total + 0.12 * gen.normal());
        (strength >= 0.12).then_some((kind, strength))
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Looks { seed, pace, lifespan, hues_of, hue_chance, rows, favoured, weak, country, away, hunting, lat, links, avg, known, hue });
