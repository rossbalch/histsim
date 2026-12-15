//! Seafaring: who knows what ships, how it is learned, and the voyages that carry people over the sea
//! (legacy/python/histsim/sim/seafaring.py, where the rules are told).

use crate::lanes::Lanes;
use crate::maths::expm1;
use crate::peoples::Peoples;
use crate::rng::Draws;
use crate::scenario::Scenario;
use crate::world::World;

pub const EVERY: i64 = 5;
const INVENT: [f64; 4] = [0.0, 4.0e-5, 3.0e-4, 1.0e-3];
const MIN_PEOPLE: [f64; 4] = [0.0, 300.0, 1500.0, 3000.0];
const PEOPLE_FULL: [f64; 4] = [1.0, 3000.0, 10000.0, 20000.0];
const SIGHT_FULL: [f64; 4] = [1.0, 3.0, 3.0, 3.0];
const SPREAD: f64 = 0.05;
const ACROSS: f64 = 0.3;
const TRADE_SPREAD: f64 = 0.05;
const VOYAGE: f64 = 0.004;
const VOYAGE_MIN_POP: f64 = 500.0;
const PARTY_SHARE: f64 = 0.05;
const PARTY_MIN: f64 = 30.0;
const PARTY_MAX: f64 = 400.0;

#[derive(Debug, Clone)]
pub struct Learned {
    pub year: i64,
    pub species: usize,
    pub stage: i8,
    pub row: usize,
    pub invented: bool,
    pub first: bool,
}

#[derive(Debug, Clone)]
pub struct Landfall {
    pub year: i64,
    pub species: usize,
    pub shore: usize,
    pub row: usize,
    pub from_row: usize,
    pub stage: i8,
    pub people: f64,
    pub first: bool,
}

/// What the towns and trade mean to shipbuilding: (row, size, summed route flow) of each living place, and the routes
/// as (row a, row b, flow).
#[derive(Default)]
pub struct Shore<'a> {
    pub places: &'a [(usize, f64, f64)],
    pub routes: &'a [(usize, usize, f64)],
    /// share of each row's woods felled
    pub cleared: Option<&'a [f32]>,
}

pub struct Seafaring {
    seed: i64,
    species: usize,
    rows: usize,
    rate: f64,
    leaning: Vec<f64>,
    pub lanes: Lanes,
    need: Vec<i8>,
    forest: Vec<f64>,
    mouth: Vec<bool>,
    sight: Vec<f64>, // (stage, rows)
    /// (species, rows) stage known, and the year it was reached there
    pub level: Vec<i8>,
    pub since: Vec<i32>,
    pub log: Vec<Learned>,
    pub landfalls: Vec<Landfall>,
    pub lane_used: Vec<i32>,
    pub voyages: u64,
    pub voyagers: f64,
    pub year: i64,
}

fn most(w: &World, forest: &[f64]) -> Vec<f64> {
    let mut near = forest.to_vec();
    for e in w.edges.iter().filter(|e| !e.sea) {
        near[e.src as usize] = near[e.src as usize].max(forest[e.dst as usize]);
    }
    near
}

impl Seafaring {
    /// `lanes`: of this world (`Lanes::build` on the base, `Lanes::changed` for a changed one).
    pub fn new(w: &World, lanes: Lanes, scenario: &Scenario, seed: i64) -> Seafaring {
        let (species, rows) = (scenario.species.len(), w.size);
        let count = lanes.lanes.len();
        let mut s = Seafaring {
            seed,
            species,
            rows,
            rate: scenario.seafaring.rate,
            leaning: scenario.species.iter().map(|s| s.seafaring).collect(),
            lanes: Lanes::default(),
            need: Vec::new(),
            forest: Vec::new(),
            mouth: Vec::new(),
            sight: Vec::new(),
            level: vec![0; species * rows],
            since: vec![0; species * rows],
            log: Vec::new(),
            landfalls: Vec::new(),
            lane_used: vec![-1; count],
            voyages: 0,
            voyagers: 0.0,
            year: 0,
        };
        s.reland(w, lanes);
        s
    }

    pub fn reland(&mut self, w: &World, lanes: Lanes) {
        let rows = w.size;
        self.need = w.edges.iter().map(|e| (e.sea && e.km > 90.0) as i8).collect();
        self.forest = (0..rows)
            .map(|l| ((w.rain_year[l] - 500.0) / 1000.0).clamp(0.0, 1.0) * (w.temp_year[l] > -5.0) as u8 as f64)
            .collect();
        self.mouth = (0..rows).map(|l| w.coast[l] && w.river_q[l] > 50.0).collect();
        let mut sight = vec![0.0; 4 * rows];
        for (e, edge) in w.edges.iter().enumerate() {
            sight[rows + edge.src as usize] += self.need[e] as f64;
        }
        for stage in [2usize, 3] {
            let mut count = vec![0.0; lanes.harbour.len()];
            for lane in lanes.lanes.iter().filter(|l| l.stage as usize == stage) {
                count[lane.a] += 1.0;
                count[lane.b] += 1.0;
            }
            for l in 0..rows {
                sight[stage * rows + l] = lanes.catch[l].map_or(0.0, |h| count[h]);
            }
        }
        self.sight = (0..4 * rows).map(|i| 0.2 + (1.0 - 0.2) * (sight[i] / SIGHT_FULL[i / rows]).min(1.0)).collect();
        self.lanes = lanes;
    }

    /// Which stages each species knows somewhere: (species, 4).
    fn known(&self) -> Vec<[bool; 4]> {
        (0..self.species)
            .map(|s| {
                let best = self.level[s * self.rows..][..self.rows].iter().copied().max().unwrap_or(0);
                std::array::from_fn(|k| k == 0 || best >= k as i8)
            })
            .collect()
    }

    fn had(&self, species: usize, stage: i8) -> bool {
        self.log.iter().any(|e| e.species == species && e.stage == stage)
    }

    /// The best stage known by anyone living in each row; -1 where nobody lives.
    pub fn row_level(&self, pop: &[f64]) -> Vec<i8> {
        (0..self.rows)
            .map(|l| {
                (0..self.species)
                    .map(|s| if pop[s * self.rows + l] > 0.0 { self.level[s * self.rows + l] } else { -1 })
                    .max()
                    .unwrap_or(-1)
            })
            .collect()
    }

    /// Edges someone at either end can cross (all land edges).
    pub fn open_edges(&self, w: &World, pop: &[f64]) -> Vec<bool> {
        let best = self.row_level(pop);
        w.edges
            .iter()
            .zip(&self.need)
            .map(|(e, &need)| need <= best[e.src as usize].max(best[e.dst as usize]).max(0))
            .collect()
    }

    /// After peoples, settlements and trade have stepped.
    pub fn step(&mut self, w: &World, year: i64, peoples: &mut Peoples, comm: &mut [i32], shore: &Shore) {
        self.year = year;
        let rows = self.rows;
        for (s, moved) in peoples.last_settled.iter().enumerate() {
            let carried: Vec<(i8, i32)> =
                moved.iter().map(|&(_, from)| (self.level[s * rows + from], self.since[s * rows + from])).collect();
            for (&(to, _), (level, since)) in moved.iter().zip(carried) {
                (self.level[s * rows + to], self.since[s * rows + to]) = (level, since);
            }
        }
        for i in 0..self.level.len() {
            if peoples.people.pop[i] <= 0.0 && self.level[i] > 0 {
                (self.level[i], self.since[i]) = (0, 0);
            }
        }
        if year % EVERY != 0 {
            return;
        }
        let known = self.known();
        self.invent(w, year, peoples, shore);
        self.spread(w, year, &peoples.people.pop, shore.routes);
        self.sail(year, peoples, comm);
        // each species' first learning of a stage (inventions are logged as they happen)
        let after = self.known();
        for s in 0..self.species {
            for k in 1..4 {
                if !after[s][k] || known[s][k] || self.had(s, k as i8) {
                    continue;
                }
                let pop = &peoples.people.pop[s * rows..][..rows];
                let mut best: Option<usize> = None;
                for l in (0..rows).filter(|&l| self.level[s * rows + l] >= k as i8) {
                    if best.is_none_or(|b| pop[l] > pop[b]) {
                        best = Some(l);
                    }
                }
                let row = best.unwrap_or(0);
                self.log.push(Learned { year, species: s, stage: k as i8, row, invented: false, first: true });
            }
        }
    }

    fn invent(&mut self, w: &World, year: i64, peoples: &Peoples, shore: &Shore) {
        let rows = self.rows;
        // the timber that still stands
        let near = match shore.cleared.filter(|c| c.iter().any(|&v| v != 0.0)) {
            None => most(w, &self.forest),
            Some(cleared) => {
                let standing: Vec<f64> =
                    self.forest.iter().zip(cleared).map(|(f, &c)| f * ((1.0f32 - c) as f64)).collect();
                most(w, &standing)
            }
        };
        let place: Vec<f64> = (0..rows)
            .map(|l| (1.0 + 1.0 * self.mouth[l] as u8 as f64) * (0.3 + (1.0 - 0.3) * near[l]) * w.coast[l] as u8 as f64)
            .collect();
        let capacity = peoples.capacity(None);
        let (mut port, mut flow) = (vec![0.0; rows], vec![0.0; rows]);
        for &(row, size, traffic) in shore.places {
            port[row] = size;
            flow[row] = traffic;
        }
        let draws = Draws::new(self.seed, "seafaring.invent", year, 0);
        let (pop, farming) = (&peoples.people.pop, &peoples.people.farming);
        let mut hits = Vec::new();
        for k in 1..4usize {
            for s in 0..self.species {
                for l in 0..rows {
                    let i = s * rows + l;
                    if self.level[i] != k as i8 - 1 || pop[i] < MIN_PEOPLE[k] || place[l] == 0.0 {
                        continue;
                    }
                    if k == 2 && !(farming[i] >= 0.3f32 && port[l] >= 2000.0) {
                        continue;
                    }
                    if k == 3 && !(port[l] >= 6000.0 && flow[l] >= 0.5 && year - self.since[i] as i64 >= 300) {
                        continue;
                    }
                    let crowd = if capacity[i] > 0.0 { (pop[i] / capacity[i]).min(1.5) } else { 0.0 };
                    let base = self.rate * self.leaning[s] * place[l] * (0.5 + crowd);
                    let hazard = INVENT[k] * base * (pop[i] / PEOPLE_FULL[k]).min(1.0) * self.sight[k * rows + l];
                    if hazard > 0.0 && draws.uniform((i * 4 + k) as u64) < -expm1(-hazard * EVERY as f64) {
                        hits.push((s, l, k as i8));
                    }
                }
            }
        }
        for (s, row, k) in hits {
            self.level[s * rows + row] = k;
            self.since[s * rows + row] = year as i32;
            let first = !self.had(s, k);
            self.log.push(Learned { year, species: s, stage: k, row, invented: true, first });
        }
    }

    /// Coastal rows learn the best level a teacher near them knows.
    fn spread(&mut self, w: &World, year: i64, pop: &[f64], routes: &[(usize, usize, f64)]) {
        let (n, rows) = (self.species, self.rows);
        let lv: Vec<i8> = (0..n * rows).map(|i| if pop[i] > 0.0 { self.level[i] } else { -1 }).collect(); // -1: nobody
        let mut hazard = vec![0.0; n * rows];
        let mut best = vec![-1i8; n * rows];
        let mut count = vec![0u32; rows];
        for t in 0..n {
            let teach = &lv[t * rows..][..rows];
            // over land, or water they can cross
            let taught: Vec<(usize, usize)> = w
                .edges
                .iter()
                .zip(&self.need)
                .filter(|(e, &need)| {
                    let (a, b) = (e.src as usize, e.dst as usize);
                    w.coast[a] && w.coast[b] && teach[a] >= 1 && teach[a] >= need
                })
                .map(|(e, _)| (e.src as usize, e.dst as usize))
                .collect();
            for s in 0..n {
                let base = s * rows;
                let weight = if s == t { SPREAD } else { SPREAD * ACROSS };
                count.fill(0);
                for &(a, b) in &taught {
                    if teach[a] > lv[base + b] && lv[base + b] >= 0 {
                        count[b] += 1;
                        best[base + b] = best[base + b].max(teach[a]);
                    }
                }
                for l in 0..rows {
                    hazard[base + l] += count[l] as f64 * weight;
                    // another species in the same row
                    if s != t && teach[l] > lv[base + l] && lv[base + l] >= 0 && w.coast[l] {
                        hazard[base + l] += SPREAD * ACROSS;
                        best[base + l] = best[base + l].max(teach[l]);
                    }
                }
            }
        }
        if !routes.is_empty() {
            let row_best: Vec<i8> = (0..rows).map(|l| (0..n).map(|s| lv[s * rows + l]).max().unwrap_or(-1)).collect();
            for forward in [true, false] {
                for s in 0..n {
                    for &(a, b, flow) in routes {
                        let (x, y) = if forward { (a, b) } else { (b, a) };
                        let i = s * rows + y;
                        if row_best[x] > lv[i] && lv[i] >= 0 && w.coast[y] {
                            hazard[i] += TRADE_SPREAD * flow;
                            best[i] = best[i].max(row_best[x]);
                        }
                    }
                }
            }
        }
        let draws = Draws::new(self.seed, "seafaring.spread", year, 0);
        for i in 0..n * rows {
            let h = hazard[i] * EVERY as f64;
            if h > 0.0 && draws.uniform(i as u64) < -expm1(-h) {
                self.level[i] = best[i];
                self.since[i] = year as i32;
            }
        }
    }

    /// Founding parties over the lanes. People are moved, never made or lost.
    fn sail(&mut self, year: i64, peoples: &mut Peoples, comm: &mut [i32]) {
        let count = self.lanes.lanes.len();
        if count == 0 {
            return;
        }
        let (n, rows) = (self.species, self.rows);
        let harbours = self.lanes.harbour.len();
        let coastal: Vec<(usize, usize)> = (0..rows).filter_map(|l| self.lanes.catch[l].map(|h| (l, h))).collect();
        let capacity = peoples.capacity(None);
        let pop = &peoples.people.pop;
        let mut everyone = vec![0.0; rows];
        for part in pop.chunks(rows) {
            for (t, p) in everyone.iter_mut().zip(part) {
                *t += p;
            }
        }
        let draws = Draws::new(self.seed, "seafaring.voyage", year, 0);
        let mut sent = Vec::new();
        for s in 0..n {
            // the roomiest row of each harbour's coast
            let mut dest: Vec<Option<(usize, f64)>> = vec![None; harbours];
            for &(l, h) in &coastal {
                let room = (peoples.forage_k[s * rows + l] - everyone[l]).max(0.0);
                if dest[h].is_none_or(|d| room > d.1) {
                    dest[h] = Some((l, room));
                }
            }
            for stage in [2i8, 3] {
                // the most crowded and able sender of each harbour's coast
                let mut source: Vec<Option<(usize, f64)>> = vec![None; harbours];
                for &(l, h) in &coastal {
                    let i = s * rows + l;
                    if self.level[i] >= stage && pop[i] >= VOYAGE_MIN_POP && source[h].is_none_or(|x| pop[i] > x.1) {
                        source[h] = Some((l, pop[i]));
                    }
                }
                // (lanes both ways: the first half a to b, the second b to a)
                for k in 0..2 * count {
                    let lane = &self.lanes.lanes[k % count];
                    if lane.stage != stage {
                        continue;
                    }
                    let (from, to) = if k < count { (lane.a, lane.b) } else { (lane.b, lane.a) };
                    let (Some((a, _)), Some((b, room))) = (source[from], dest[to]) else { continue };
                    let i = s * rows + a;
                    let crowd = if capacity[i] > 0.0 { (pop[i] / capacity[i]).min(1.5) } else { 0.0 };
                    let room = (room / PARTY_MAX).min(1.0);
                    let chance = -expm1(-VOYAGE * self.rate * self.leaning[s] * crowd * room * EVERY as f64);
                    if draws.uniform((k * n + s) as u64) < chance {
                        sent.push((k, s, a, b));
                    }
                }
            }
        }
        // in a fixed order, each party worked out from the people as they are then
        sent.sort_unstable();
        for (k, s, a, b) in sent {
            let people = peoples.people.pop[s * rows + a];
            let there: f64 = (0..n).map(|t| peoples.people.pop[t * rows + b]).sum();
            let room = (peoples.forage_k[s * rows + b] - there).max(0.0);
            let party = PARTY_MAX.min(PARTY_SHARE * people).min(room);
            if party < PARTY_MIN || people - party < VOYAGE_MIN_POP / 2.0 {
                continue;
            }
            let was_empty = peoples.people.pop[s * rows + b] <= 0.0;
            let shore = self.lanes.shore[b];
            let new_shore = !self.landfalls.iter().any(|x| x.species == s && x.shore == shore);
            let nobody = new_shore
                && !(0..rows)
                    .any(|l| self.lanes.shore[l] == shore && (0..n).any(|t| peoples.people.pop[t * rows + l] != 0.0));
            peoples.move_party(s, a, b, party);
            if was_empty {
                comm[s * rows + b] = comm[s * rows + a];
            }
            let (i, j) = (s * rows + a, s * rows + b);
            if self.level[i] > self.level[j] || was_empty {
                self.level[j] = self.level[i].max(self.level[j]);
                self.since[j] = self.since[i];
            }
            self.lane_used[k % count] = year as i32;
            self.voyages += 1;
            self.voyagers += party;
            if new_shore {
                self.landfalls.push(Landfall {
                    year,
                    species: s,
                    shore,
                    row: b,
                    from_row: a,
                    stage: self.lanes.lanes[k % count].stage,
                    people: (party * 10.0).round_ties_even() / 10.0,
                    first: nobody,
                });
            }
        }
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Learned { year, species, stage, row, invented, first });
crate::snap_struct!(Landfall { year, species, shore, row, from_row, stage, people, first });
crate::snap_struct!(Seafaring { seed, species, rows, rate, leaning, lanes, need, forest, mouth, sight, level, since, log, landfalls, lane_used, voyages, voyagers, year });
