//! Mining and the halls under the mountains (legacy/python/histsim/sim/mining.py, where the rules are told).

use std::collections::{BTreeMap, BTreeSet};

use crate::bundle::Bundle;
use crate::peoples::{Conditions, Peoples};
use crate::rng::Draws;
use crate::scenario::Scenario;
use crate::world::World;

pub const EVERY: i64 = 25;
const FAINT: f64 = 0.15;
const GOOD: f64 = 0.4;
const ROCK_FROM: f64 = 700.0;
const ROCK_OVER: f64 = 800.0;
const INVENT_PEOPLE: f64 = 150.0;
const INVENT: f64 = 0.0015;
const SPREAD: f64 = 0.22;
const ACROSS: f64 = 0.3;
const LEARNERS: f64 = 50.0;
const MINERS: f64 = 100.0;
const FULL_WORK: f64 = 600.0;
const WEAR: f64 = 0.012;
const SPENT: f64 = 0.12;
const BARE: f64 = 0.15;
const DIGGERS: f64 = 100.0;
const DIG: f64 = 0.12;
const LEAST_UNDER: f64 = 0.06;
const HALL: f64 = 2.0;
const HALL_CAP: f64 = 1.0;
const HALL_RICH: f64 = 2.0;
const SHELTER: f64 = 0.7;
const DEFENCE: f64 = 1.5;
const HOLD_SHARE: f64 = 0.3;
const HOLD_PEOPLE: f64 = 500.0;
const HOLD_KEEP: f64 = 0.15;
const HOLD_LEFT: f64 = 150.0;
const CAVE_IN: f64 = 0.004;
const WAKE: f64 = 0.006;
const WAKE_LEFT: f64 = 0.6;
const TUNNEL_UNDER: f64 = 0.25;
const SHUN: i64 = 300;
// Added parts (mechanisms.early_delving, mechanisms.delve_food): design guesses [DA], no measured source.
/// delving peoples (leaning at least this) are the ones the two parts act on
const DELVERS: f64 = 0.35;
/// early delving: a delving people invents mining at this many times the usual chance, with this share of the usual
/// people and with only a faint deposit near
const EARLY_BOOST: f64 = 4.0;
const EARLY_PEOPLE: f64 = 0.3;
/// food under the mountains: fungus beds stand for this much nearby ore when halls are dug and when they feed people
const FUNGUS: f64 = 0.5;
const UNNAMED: &str = "an unnamed height";

/// How much a kind of deposit is worth digging for.
fn worth(kind: &str) -> f64 {
    let mut name = kind.to_string();
    if !kind.chars().any(char::is_uppercase) {
        if let Some(first) = name.get_mut(..1) {
            first.make_ascii_uppercase();
        }
    }
    match name.as_str() {
        "Gold" | "Diamonds" | "Tin" => 1.0,
        "Silver" | "Copper" => 0.9,
        "Iron" => 0.8,
        "Platinum and chromium" | "Salt" => 0.6,
        "Lead and zinc" => 0.5,
        "Nickel" => 0.4,
        "Coal" => 0.2,
        _ => 0.0,
    }
}

#[derive(Debug, Clone)]
pub struct Hold {
    pub species: usize,
    pub row: usize,
    pub name: String,
    pub founded: i64,
    pub ended: Option<i64>,
    pub why: Option<String>,
    pub spent: bool,
    pub most: i64,
}

#[derive(Debug, Clone)]
pub struct Entry {
    pub year: i64,
    pub kind: String,
    pub species: usize,
    pub row: usize,
    pub text: String,
    pub hold: Option<usize>,
    pub dead: i64,
    /// the first of this kind for this people
    pub first: bool,
}

/// The name a people give a row, where they have one.
pub type Names<'a> = &'a dyn Fn(usize, usize) -> Option<String>;

pub struct Mining {
    seed: i64,
    rate: f64,
    species: usize,
    rows: usize,
    people_names: Vec<String>,
    delving: Vec<f64>,
    early: bool,
    food: bool,
    pub magical: bool,
    pub kinds: Vec<String>,
    ore: Vec<f64>,
    pub kind: Vec<i32>,
    rock: Vec<f64>,
    /// land edges as (src, dst), and how many leave each row (at least 1)
    links: Vec<(usize, usize)>,
    degree: Vec<f64>,
    /// (species, rows)
    pub knows: Vec<bool>,
    pub under: Vec<f64>,
    pub extra: Vec<f64>,
    /// (rows)
    pub left: Vec<f64>,
    pub output: Vec<f64>,
    pub open: Vec<bool>,
    pub shunned: Vec<i32>,
    pub holds: Vec<Hold>,
    pub log: Vec<Entry>,
}

fn thousands(mut n: i64) -> String {
    let mut parts = Vec::new();
    while n >= 1000 {
        parts.push(format!("{:03}", n % 1000));
        n /= 1000;
    }
    parts.push(n.to_string());
    parts.reverse();
    parts.join(",")
}

fn people_told(count: f64) -> String {
    let n = count.round_ties_even() as i64;
    let near = |base: i64| {
        let (mut q, r) = (n / base, n % base);
        if 2 * r > base || (2 * r == base && q % 2 == 1) {
            q += 1;
        }
        q * base
    };
    if n >= 1000 {
        format!("some {}", thousands(near(100)))
    } else if n >= 20 {
        format!("some {}", thousands(near(10)))
    } else {
        "a few".to_string()
    }
}

impl Mining {
    pub fn new(bundle: &Bundle, w: &World, scenario: &Scenario, seed: i64) -> Mining {
        let (species, rows) = (scenario.species.len(), w.size);
        let kinds: Vec<String> = if bundle.has("resource") {
            bundle.legend("resource").iter().map(|s| s.to_string()).collect()
        } else {
            Vec::new()
        };
        let (mut ore, mut kind) = (vec![0.0; rows], vec![-1; rows]);
        if !kinds.is_empty() {
            let raw = bundle.f32s("resource");
            for (l, &cell) in w.cells.iter().enumerate() {
                let (mut best, mut at) = (0.0, 0);
                for (k, name) in kinds.iter().enumerate() {
                    let v = raw[k * bundle.cells + cell as usize] as f64;
                    let value = if v >= FAINT { v } else { 0.0 } * worth(name);
                    if k == 0 || value > best {
                        (best, at) = (value, k as i32);
                    }
                }
                ore[l] = best;
                kind[l] = if best > 0.0 { at } else { -1 };
            }
        }
        let mut m = Mining {
            seed,
            rate: scenario.mining.rate,
            species,
            rows,
            people_names: scenario.species.iter().map(|s| s.name.clone()).collect(),
            delving: scenario.species.iter().map(|s| s.delving).collect(),
            early: scenario.mechanisms.early_delving,
            food: scenario.mechanisms.delve_food,
            magical: scenario.magic.enabled,
            kinds,
            ore,
            kind,
            rock: Vec::new(),
            links: Vec::new(),
            degree: Vec::new(),
            knows: vec![false; species * rows],
            under: vec![0.0; species * rows],
            extra: vec![0.0; species * rows],
            left: vec![1.0; rows],
            output: vec![0.0; rows],
            open: vec![false; rows],
            shunned: vec![0; rows],
            holds: Vec::new(),
            log: Vec::new(),
        };
        m.land(w);
        m
    }

    fn land(&mut self, w: &World) {
        self.rock = (0..self.rows)
            .map(|l| {
                let high = ((w.elevation_m[l] - ROCK_FROM) / ROCK_OVER).clamp(0.0, 1.0);
                if w.drowned[l] || w.ice[l] { 0.0 } else { high }
            })
            .collect();
        self.links = w.edges.iter().filter(|e| !e.sea).map(|e| (e.src as usize, e.dst as usize)).collect();
        self.degree = vec![0.0; self.rows];
        for &(a, _) in &self.links {
            self.degree[a] += 1.0;
        }
        self.degree.iter_mut().for_each(|d| *d = d.max(1.0));
    }

    pub fn reland(&mut self, w: &World, peoples: &mut Peoples) {
        self.land(w);
        for l in (0..self.rows).filter(|&l| w.drowned[l]) {
            for s in 0..self.species {
                let i = s * self.rows + l;
                (self.under[i], self.knows[i], self.extra[i]) = (0.0, false, 0.0);
            }
            (self.output[l], self.open[l]) = (0.0, false);
        }
        self.give(peoples);
    }

    /// The most of `values` at each row or beside it.
    fn nearby(&self, values: &[f64]) -> Vec<f64> {
        let mut out = values.to_vec();
        for &(a, b) in &self.links {
            out[a] = out[a].max(values[b]);
        }
        out
    }

    /// Ease a bad year for those below ground.
    pub fn shelter(&self, conditions: &mut Conditions) {
        if !self.under.iter().any(|&u| u != 0.0) {
            return;
        }
        let gain: Vec<f64> = conditions
            .farm_factor
            .iter()
            .zip(&conditions.wild_factor)
            .map(|(&a, &b)| {
                let harvest = a.max(b);
                if harvest < 1.0 { 1.0 / harvest.clamp(0.2, 1.0) - 1.0 } else { 0.0 }
            })
            .collect();
        for (i, f) in conditions.species_factor.iter_mut().enumerate() {
            *f *= 1.0 + SHELTER * self.under[i] * gain[i % self.rows];
        }
    }

    /// How many times better a town at `row` defends for its people living below.
    pub fn defence(&self, row: usize, pop: &[f64]) -> f64 {
        let at = |s: usize| s * self.rows + row;
        let people: f64 = (0..self.species).map(|s| pop[at(s)]).sum();
        if people > 0.0 {
            1.0 + DEFENCE * (0..self.species).map(|s| self.under[at(s)] * pop[at(s)]).sum::<f64>() / people
        } else {
            1.0
        }
    }

    /// Which of the world's edges run through halls at both ends.
    pub fn tunnels(&self, w: &World) -> Vec<bool> {
        w.edges.iter().map(|e| !e.sea && self.open[e.src as usize] && self.open[e.dst as usize]).collect()
    }

    /// Work out what halls add (at an update only) and give it to the peoples.
    fn support(&mut self, w: &World, peoples: &mut Peoples) {
        let ore = self.nearby(&self.output);
        for i in 0..self.under.len() {
            let l = i % self.rows;
            let fungus = if self.food && self.delving[i / self.rows] >= DELVERS { FUNGUS } else { 0.0 };
            let rich = 1.0 + HALL_RICH * ore[l].max(fungus);
            let wide = self.under[i] * (HALL * self.rock[l] * w.area_km2[l] * rich);
            self.extra[i] = wide.min(HALL_CAP * self.under[i] * peoples.people.pop[i]);
        }
        self.give(peoples);
    }

    fn give(&self, peoples: &mut Peoples) {
        peoples.set_under(self.extra.iter().any(|&v| v != 0.0).then(|| self.extra.clone()));
    }

    pub fn step(&mut self, w: &World, year: i64, peoples: &mut Peoples, strength: Option<&[f64]>, names: Names) {
        if year % EVERY != 0 || self.kinds.is_empty() || self.rate <= 0.0 {
            return;
        }
        for i in 0..self.knows.len() {
            if peoples.people.pop[i] <= 0.0 {
                (self.knows[i], self.under[i]) = (false, 0.0);
            }
        }
        self.learn(year, peoples, names);
        self.work(&peoples.people.pop);
        self.dig(year, &peoples.people.pop);
        self.dangers(year, peoples, strength);
        self.holds_step(w, year, &peoples.people.pop, names);
        self.support(w, peoples);
        self.open = (0..self.rows)
            .map(|l| {
                let most = (0..self.species).map(|s| self.under[s * self.rows + l]).fold(0.0, f64::max);
                most >= TUNNEL_UNDER && self.shunned[l] as i64 <= year && self.rock[l] > 0.0
            })
            .collect();
    }

    fn place(&self, s: usize, row: usize, names: Names) -> String {
        names(s, row).unwrap_or_else(|| UNNAMED.to_string())
    }

    fn name_of(&self, row: usize) -> String {
        if self.kind[row] >= 0 { self.kinds[self.kind[row] as usize].to_lowercase() } else { "stone".to_string() }
    }

    fn tell(&mut self, year: i64, kind: &str, s: usize, row: usize, text: String, hold: Option<usize>, dead: f64) {
        let first = !self.log.iter().any(|e| e.kind == kind && e.species == s);
        self.log.push(Entry {
            year,
            kind: kind.to_string(),
            species: s,
            row,
            text,
            hold,
            dead: dead.round_ties_even() as i64,
            first,
        });
    }

    fn learn(&mut self, year: i64, peoples: &Peoples, names: Names) {
        let rows = self.rows;
        let (pop, farming) = (&peoples.people.pop, &peoples.people.farming);
        let anyone: Vec<bool> = (0..rows).map(|l| (0..self.species).any(|s| self.knows[s * rows + l])).collect();
        let draws = Draws::new(self.seed, "mining.learn", year, 0);
        let mut new = vec![false; self.species * rows];
        for s in 0..self.species {
            let lean = self.delving[s];
            let mut share = vec![0.0; rows];
            for &(a, b) in &self.links {
                share[a] += self.knows[s * rows + b] as u8 as f64 * (1.0 - ACROSS) + ACROSS * anyone[b] as u8 as f64;
            }
            let mut got = Vec::new();
            for l in 0..rows {
                let i = s * rows + l;
                if self.knows[i] {
                    continue;
                }
                let delver = lean >= DELVERS;
                let (few, deposit) = match (self.early && delver, self.food && delver) {
                    (_, true) => (INVENT_PEOPLE * EARLY_PEOPLE, 0.0),
                    (true, false) => (INVENT_PEOPLE * EARLY_PEOPLE, FAINT),
                    _ => (INVENT_PEOPLE, GOOD),
                };
                let can = pop[i] >= few && self.ore[l] >= deposit;
                let boost = if self.early && delver { EARLY_BOOST } else { 1.0 };
                let invent = (boost * INVENT * (0.4 + 2.0 * lean) * (0.25f32 + 0.75f32 * farming[i]) as f64) * can as u8 as f64;
                let near = (share[l] / self.degree[l]).max(ACROSS * anyone[l] as u8 as f64); // others here know it
                let learn = SPREAD * (0.5 + lean) * near * (pop[i] >= LEARNERS) as u8 as f64;
                let chance = (self.rate * (invent + learn)).clamp(0.0, 1.0);
                if chance > 0.0 && draws.uniform(i as u64) < chance {
                    new[i] = true;
                    got.push(l);
                }
            }
            let any = (0..rows).any(|l| self.knows[s * rows + l]);
            if !got.is_empty() && !any && !self.log.iter().any(|e| e.kind == "invented" && e.species == s) {
                let row = got.iter().fold(got[0], |best, &l| if self.ore[l] > self.ore[best] { l } else { best });
                let of = if self.kind[row] >= 0 { format!(" {}", self.name_of(row)) } else { String::new() };
                let name = self.place(s, row, names);
                let at = if name == UNNAMED { String::new() } else { format!(" near {name}") };
                let text = format!("The {} began to mine{of}{at}.", self.people_names[s]);
                self.tell(year, "invented", s, row, text, None, 0.0);
            }
        }
        for (k, n) in self.knows.iter_mut().zip(new) {
            *k |= n;
        }
    }

    fn work(&mut self, pop: &[f64]) {
        let rows = self.rows;
        for l in 0..rows {
            let miners: f64 =
                (0..self.species).map(|s| pop[s * rows + l] * self.knows[s * rows + l] as u8 as f64).sum();
            let mut effort = if miners >= MINERS { (miners / FULL_WORK).clamp(0.0, 1.0) } else { 0.0 };
            if !(self.ore[l] > 0.0 && self.left[l] > SPENT) {
                effort = 0.0;
            }
            self.output[l] = self.ore[l] * self.left[l] * effort;
            self.left[l] = (self.left[l] - WEAR * effort / (0.4 + self.ore[l])).clamp(0.0, 1.0);
        }
    }

    fn dig(&mut self, year: i64, pop: &[f64]) {
        let rows = self.rows;
        let near: Vec<f64> = self.nearby(&self.output).iter().map(|v| (1.5 * v).clamp(0.0, 1.0)).collect();
        for i in 0..self.under.len() {
            let (s, l) = (i / rows, i % rows);
            let free = (self.shunned[l] as i64 <= year) as u8 as f64;
            let beds = if self.food && self.delving[s] >= DELVERS { FUNGUS } else { 0.0 };
            let mut aim = self.delving[s] * (self.rock[l] * free) * (BARE + (1.0 - BARE) * near[l].max(beds));
            if !(self.knows[i] && pop[i] >= DIGGERS && aim >= LEAST_UNDER) {
                aim = 0.0;
            }
            // halls once dug are lived in, if fewer
            let kept = if pop[i] >= DIGGERS { 0.35 * self.under[i] } else { 0.0 };
            let aim = aim.max(kept * free);
            self.under[i] += DIG * (aim - self.under[i]);
            if self.under[i] < 0.005 {
                self.under[i] = 0.0;
            }
        }
    }

    fn dangers(&mut self, year: i64, peoples: &mut Peoples, strength: Option<&[f64]>) {
        let rows = self.rows;
        let draws = Draws::new(self.seed, "mining.danger", year, 0);
        for h in 0..self.holds.len() {
            if self.holds[h].ended.is_some() {
                continue;
            }
            let (s, row, name) = (self.holds[h].species, self.holds[h].row, self.holds[h].name.clone());
            let i = s * rows + row;
            let u: [f64; 4] = std::array::from_fn(|k| draws.uniform((i * 4 + k) as u64));
            let below = self.under[i] * peoples.people.pop[i];
            if below <= 0.0 {
                continue;
            }
            let strange = strength.filter(|_| self.magical).map_or(0.0, |m| m[row]);
            if self.left[row] < WAKE_LEFT && u[0] < WAKE * self.rate * strange {
                let dead = below * (0.2 + 0.4 * u[1]);
                peoples.people.pop[i] -= dead;
                peoples.last_killed[i] += dead;
                for t in 0..self.species {
                    self.under[t * rows + row] = 0.0;
                }
                self.shunned[row] = (year + SHUN) as i32;
                let text = format!(
                    "Something woke in the deep workings of {name}: {} died, and the rest came up into the light.",
                    people_told(dead)
                );
                self.tell(year, "woke", s, row, text, Some(h), dead);
                (self.holds[h].ended, self.holds[h].why) = (Some(year), Some("woke".to_string()));
            } else if u[2] < CAVE_IN * (2.0 - self.left[row]) {
                let dead = below * (0.03 + 0.12 * u[3]);
                peoples.people.pop[i] -= dead;
                peoples.last_killed[i] += dead;
                self.under[i] *= 0.85;
                let text = format!("Galleries fell in at {name}, and {} died.", people_told(dead));
                self.tell(year, "cave_in", s, row, text, Some(h), dead);
            }
        }
    }

    fn beside(w: &World, row: usize) -> impl Iterator<Item = usize> + '_ {
        w.edges[w.edge_start[row]..w.edge_start[row + 1]].iter().map(|e| e.dst as usize)
    }

    fn holds_step(&mut self, w: &World, year: i64, pop: &[f64], names: Names) {
        let rows = self.rows;
        let below: Vec<f64> = self.under.iter().zip(pop).map(|(u, p)| u * p).collect();
        let mut standing = BTreeSet::new();
        for h in 0..self.holds.len() {
            if self.holds[h].ended.is_some() {
                continue;
            }
            let (s, row, name) = (self.holds[h].species, self.holds[h].row, self.holds[h].name.clone());
            let i = s * rows + row;
            if !self.holds[h].spent && self.ore[row] > 0.0 && self.left[row] <= SPENT {
                self.holds[h].spent = true;
                let text = format!("The {} of {name} was worked out.", self.name_of(row));
                self.tell(year, "spent", s, row, text, Some(h), 0.0);
            }
            if self.under[i] < HOLD_KEEP || below[i] < HOLD_LEFT {
                let why = if w.drowned[row] {
                    "the sea took it"
                } else if self.holds[h].spent {
                    "its ore was gone"
                } else {
                    "its people dwindled or left"
                };
                (self.holds[h].ended, self.holds[h].why) = (Some(year), Some(why.to_string()));
                self.tell(year, "deserted", s, row, format!("The halls of {name} were left empty: {why}."), Some(h), 0.0);
            } else {
                self.holds[h].most = self.holds[h].most.max(below[i] as i64);
                standing.insert((s, row));
            }
        }
        let mut new: Vec<usize> =
            (0..below.len()).filter(|&i| self.under[i] >= HOLD_SHARE && below[i] >= HOLD_PEOPLE).collect();
        let mut taken: BTreeMap<usize, BTreeSet<usize>> = BTreeMap::new();
        for (s, row) in standing {
            let t = taken.entry(s).or_default();
            t.insert(row);
            t.extend(Self::beside(w, row));
        }
        new.sort_by(|&a, &b| below[b].total_cmp(&below[a]).then(a.cmp(&b)));
        for i in new {
            let (s, row) = (i / rows, i % rows);
            let t = taken.entry(s).or_default();
            if t.contains(&row) {
                continue;
            }
            t.insert(row);
            t.extend(Self::beside(w, row));
            let name = self.place(s, row, names);
            let id = self.holds.len();
            self.holds.push(Hold {
                species: s,
                row,
                name: name.clone(),
                founded: year,
                ended: None,
                why: None,
                spent: false,
                most: below[i] as i64,
            });
            let by = if self.output[row] > 0.0 { format!(", by the {}", self.name_of(row)) } else { String::new() };
            let text = format!("The {} made their home under the mountain at {name}{by}.", self.people_names[s]);
            self.tell(year, "hold", s, row, text, Some(id), 0.0);
        }
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Hold { species, row, name, founded, ended, why, spent, most });
crate::snap_struct!(Entry { year, kind, species, row, text, hold, dead, first });
crate::snap_struct!(Mining { seed, rate, species, rows, people_names, delving, early, food, magical, kinds, ore, kind, rock, links, degree, knows, under, extra, left, output, open, shunned, holds, log });
