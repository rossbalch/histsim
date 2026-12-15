//! Earthquakes, eruptions, great floods, rivers that move and a moving sea (legacy/python/histsim/sim/hazards.py, where the rules
//! are told). This is what they do to land and people; the towns they strike and what the annals say of them come
//! with the realms (stage 4).

use crate::bundle::Bundle;
use crate::climate::Climate;
use crate::maths::{acos, exp, log, pow, sin};
use crate::peoples::Conditions;
use crate::rng::Draws;
use crate::scenario::Scenario;
use crate::world::{Shape, World, NAV_SLOPE};

const QUAKE_C: f64 = 3.0;
const ERUPT_C: f64 = 1.5;
const FLOOD_C: f64 = 3.0;
const RIVER_C: f64 = 0.8;
const QUAKE_REF: f64 = 6.0e6;
const ERUPT_REF: f64 = 3.0e6;
const FLOOD_REF: f64 = 3.0e7;
const RIVER_REF: f64 = 1500.0;
const QUAKE_MIN: f64 = 6.0;
const QUAKE_MAX: f64 = 9.3;
const QUAKE_KM: f64 = 20.0;
const QUAKE_KILL: f64 = 0.003;
const QUAKE_TOWN: f64 = 0.02;
const VEI_MIN: i64 = 3;
const VEI_MAX: i64 = 7;
const ERUPT_KM: f64 = 8.0;
const ERUPT_KILL: f64 = 0.03;
const ERUPT_TOWN: f64 = 0.1;
const ASH_CUT: f64 = 0.5;
const FLOOD_Q: f64 = 2000.0;
const FLOOD_LOW: f64 = 400.0;
const FLOOD_SLOPE: f64 = 6.0;
const FLOOD_KILL: f64 = 0.004;
const FLOOD_TOWN: f64 = 0.02;
const FLOOD_CUT: f64 = 0.5;
const FLOOD_WET: f64 = 5.0;
const RIVER_Q: f64 = 3000.0;
const RIVER_LOW: f64 = 250.0;
const RIVER_RISE: f64 = 10.0;
const RIVER_FLOOD: f64 = 2.5;
const RIVER_KILL: f64 = 0.002;
const SEA_EVERY: i64 = 25;
const SEA_MEMORY: f64 = 300.0;

/// degrees a great eruption cools the world by
fn cooling(vei: i64) -> f64 {
    match vei {
        5 => 0.3,
        6 => 0.6,
        7 => 1.8,
        _ => 0.0,
    }
}

/// The share of the usual harvest at a temperature change (events.py `harvest`), from the bundle's climate cases at
/// usual rain.
pub struct Harvest {
    degrees: Vec<f64>,
    ratio: Vec<f64>, // (case, rows)
    rows: usize,
}

impl Harvest {
    pub fn new(bundle: &Bundle, rows: usize) -> Harvest {
        let cases = bundle.manifest["climate_cases"].as_array().cloned().unwrap_or_default();
        let base = bundle.manifest["base_case"].as_u64().unwrap_or(0) as usize;
        let dt = |i: usize| cases[i]["dT"].as_f64().unwrap_or(0.0);
        let rain = |i: usize| (cases[i]["p_scale"].as_f64().unwrap_or(1.0) - 1.0).abs();
        let usual = (0..cases.len()).map(rain).fold(f64::INFINITY, f64::min);
        let mut chosen: Vec<usize> = (0..cases.len()).filter(|&i| rain(i) == usual).collect();
        chosen.sort_by(|&a, &b| dt(a).total_cmp(&dt(b)));
        // of two cases at one temperature the later counts
        chosen.reverse();
        chosen.dedup_by(|a, b| dt(*a) == dt(*b));
        chosen.reverse();
        let (mut degrees, mut ratio) = (Vec::new(), Vec::new());
        if chosen.len() < 2 {
            degrees = vec![-6.0, 0.0];
            ratio = [0.64, 1.0].iter().flat_map(|&r| std::iter::repeat_n(r, rows)).collect();
        } else {
            let capacity = bundle.f32s("capacity");
            let whole = &capacity[(base * 16 + 15) * rows..][..rows];
            for &i in &chosen {
                let cap = &capacity[(i * 16 + 15) * rows..][..rows];
                let plain = (1.0 + 0.06 * dt(i)).clamp(0.0, 1.2);
                ratio.extend((0..rows).map(|l| if whole[l] > 0.0 { cap[l] as f64 / whole[l] as f64 } else { plain }));
                degrees.push(dt(i));
            }
        }
        Harvest { degrees, ratio, rows }
    }

    pub fn at(&self, row: usize, dt: f64) -> f64 {
        let i = self.degrees.partition_point(|&d| d < dt).saturating_sub(1).min(self.degrees.len() - 2);
        let (lo, hi) = (self.ratio[i * self.rows + row], self.ratio[(i + 1) * self.rows + row]);
        let t = (dt - self.degrees[i]) / (self.degrees[i + 1] - self.degrees[i]);
        (lo + (hi - lo) * t).clamp(0.0, 1.0)
    }
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Kind {
    Quake,
    Eruption,
    Flood,
    RiverMoved,
}

/// What happened in a year: its people are dead already (`Conditions.death`), its towns are not yet struck.
#[derive(Debug, Clone)]
pub struct Event {
    pub kind: Kind,
    pub year: i64,
    pub row: usize,
    pub killed: f64,
    /// magnitude, VEI or flood size
    pub size: f64,
    pub rows: Vec<usize>,
    pub share: Vec<f64>,
    /// chance that a town in each of those rows falls (empty: none do)
    pub town: Vec<f64>,
    /// a moved river's new downstream row, and the old course
    pub to_row: usize,
    pub old: Vec<usize>,
}

pub struct Hazards {
    seed: i64,
    rate: f64,
    quakes: bool,
    eruptions: bool,
    floods: bool,
    rivers: bool,
    sea: bool,
    sea_per_degree: f64,
    /// (row, VEI, year) of eruptions whose ash still lies
    pub ash: Vec<(usize, i64, i64)>,
    pending: Vec<Event>,
    /// the geography's scale on each chance: quake, eruption, flood, river, sea
    geo: [f64; 5],
    w_quake: Vec<f64>,
    w_erupt: Vec<f64>,
    w_flood: Vec<f64>,
    movable: Vec<usize>,
    radius_km: f64,
    harvest: Harvest,
}

fn pick(weight: &[f64], u: f64) -> usize {
    let mut sum = 0.0;
    let cum: Vec<f64> = weight.iter().map(|&w| { sum += w; sum }).collect();
    let at = u * sum;
    cum.partition_point(|&c| c <= at).min(weight.len() - 1)
}

impl Hazards {
    /// `base`: the world as the bundle has it (it sets the chances for the whole history).
    pub fn new(bundle: &Bundle, base: &World, scenario: &Scenario, seed: i64) -> Hazards {
        let t = &scenario.hazards;
        let mut h = Hazards {
            seed,
            rate: t.rate,
            quakes: t.quakes,
            eruptions: t.eruptions,
            floods: t.floods,
            rivers: t.rivers,
            sea: t.sea,
            sea_per_degree: t.sea_per_degree,
            ash: Vec::new(),
            pending: Vec::new(),
            geo: [0.0; 5],
            w_quake: Vec::new(),
            w_erupt: Vec::new(),
            w_flood: Vec::new(),
            movable: Vec::new(),
            radius_km: bundle.radius_km(),
            harvest: Harvest::new(bundle, base.size),
        };
        h.reland(bundle, base);
        let area = &base.area_km2;
        let factor = |exposure: f64, reference: f64| {
            if exposure > 0.0 { pow(exposure / reference, 0.75).clamp(0.05, 5.0) } else { 0.0 }
        };
        let exposed = |w: &[f64]| w.iter().zip(area).map(|(w, a)| w * a).sum::<f64>();
        let cold: f64 = (0..base.size).filter(|&l| base.temp_warm[l] < 10.0 || base.ice[l]).map(|l| area[l]).sum();
        h.geo = [
            factor(exposed(&h.w_quake), QUAKE_REF),
            factor(exposed(&h.w_erupt), ERUPT_REF),
            factor(exposed(&h.w_flood), FLOOD_REF),
            factor(h.movable.len() as f64, RIVER_REF),
            (cold / 1.5e7).clamp(0.2, 2.5),
        ];
        h
    }

    /// The land has changed.
    pub fn reland(&mut self, bundle: &Bundle, w: &World) {
        let size = w.size;
        let relief: Vec<f64> = w.relief_m.iter().map(|&r| (r / 1500.0).clamp(0.0, 1.0)).collect();
        let code: Vec<u8> = if bundle.has("boundary") {
            let all = bundle.u8s("boundary");
            w.cells.iter().map(|&c| all[c as usize]).collect()
        } else {
            vec![0; size]
        };
        let plate: Vec<f64> = code.iter().map(|&c| if c >= 2 { 1.0 } else if c == 1 { 0.3 } else { 0.0 }).collect();
        let mut near = vec![0.0f64; size];
        for e in w.edges.iter().filter(|e| !e.sea) {
            near[e.src as usize] = near[e.src as usize].max(plate[e.dst as usize]);
        }
        let dry = |l: usize| !w.drowned[l];
        self.w_quake = (0..size)
            .map(|l| if dry(l) { plate[l].max(0.5 * near[l]) + 0.15 * relief[l] } else { 0.0 })
            .collect();
        let volcano: Vec<f64> = w.volcano.iter().map(|&v| v.clamp(0.0, 1.0)).collect();
        self.w_erupt = if (0..size).any(|l| dry(l) && volcano[l] > 0.05) {
            (0..size).map(|l| if dry(l) && volcano[l] > 0.05 { volcano[l] * volcano[l] } else { 0.0 }).collect()
        } else {
            (0..size)
                .map(|l| {
                    let arc = matches!(code[l], 3..=5) as u8 as f64;
                    let beside = if code[l] == 0 { 0.5 * near[l] } else { 0.0 };
                    if dry(l) { (arc + beside) * (relief[l] * relief[l]) } else { 0.0 }
                })
                .collect()
        };
        let q = &w.river_q;
        self.w_flood = (0..size)
            .map(|l| {
                let low = dry(l) && q[l] >= FLOOD_Q && w.elevation_m[l] < FLOOD_LOW && w.slope[l] < FLOOD_SLOPE;
                if low { (q[l] / FLOOD_Q).sqrt() * (1.0 + w.flood[l]) } else { 0.0 }
            })
            .collect();
        self.movable = (0..size)
            .filter(|&l| {
                dry(l) && q[l] >= RIVER_Q && w.down[l] >= 0 && w.elevation_m[l] < RIVER_LOW
                    && w.slope[l] < 1.5 * NAV_SLOPE && !w.ice[l]
            })
            .collect();
    }

    fn km(&self, w: &World, row: usize) -> Vec<f64> {
        let at = w.xyz[row];
        w.xyz
            .iter()
            .map(|p| self.radius_km * acos((p[0] * at[0] + p[1] * at[1] + p[2] * at[2]).clamp(-1.0, 1.0)))
            .collect()
    }

    fn hit(&mut self, mut ev: Event, pop: &[f64], conditions: &mut Conditions) {
        let mut killed = 0.0;
        for (&l, share) in ev.rows.iter().zip(&mut ev.share) {
            *share = share.clamp(0.0, 1.0);
            conditions.death[l] = 1.0 - (1.0 - conditions.death[l]) * (1.0 - *share);
            killed += pop[l] * *share;
        }
        ev.killed = killed.round_ties_even();
        self.pending.push(ev);
    }

    /// The rows within `within` km of a row (dry ones, and the row itself), each with its weight exp(-km / radius).
    fn around(&self, w: &World, row: usize, radius: f64, within: f64) -> (Vec<usize>, Vec<f64>) {
        let km = self.km(w, row);
        let rows: Vec<usize> = (0..w.size).filter(|&l| l == row || (km[l] <= within && !w.drowned[l])).collect();
        let weight = rows.iter().map(|&l| if l == row { 1.0 } else { exp(-km[l] / radius) }).collect();
        (rows, weight)
    }

    fn event(kind: Kind, year: i64, row: usize) -> Event {
        Event { kind, year, row, killed: 0.0, size: 0.0, rows: Vec::new(), share: Vec::new(), town: Vec::new(), to_row: 0,
                old: Vec::new() }
    }

    fn quake(&mut self, w: &World, year: i64, row: usize, u: f64, pop: &[f64], conditions: &mut Conditions) {
        let m = (QUAKE_MIN - log(u.max(1e-12)) / std::f64::consts::LN_10).min(QUAKE_MAX);
        let radius = QUAKE_KM * pow(3.0, m - QUAKE_MIN);
        let (rows, weight) = self.around(w, row, radius, 3.0 * radius);
        let kill = (QUAKE_KILL * pow(4.0, m - QUAKE_MIN)).min(0.35);
        let town = (QUAKE_TOWN * pow(3.0, m - QUAKE_MIN)).min(0.9);
        let mut ev = Self::event(Kind::Quake, year, row);
        ev.size = m;
        ev.share = weight.iter().map(|w| kill * w).collect();
        ev.town = weight.iter().map(|w| town * w).collect();
        ev.rows = rows;
        self.hit(ev, pop, conditions);
    }

    fn erupt(&mut self, w: &World, year: i64, row: usize, u: f64, pop: &[f64], conditions: &mut Conditions) {
        let vei = (VEI_MIN + (log(u.max(1e-12)) / log(0.2)).floor() as i64).min(VEI_MAX);
        let step = (vei - VEI_MIN) as f64;
        let radius = ERUPT_KM * pow(2.0, step);
        let (rows, weight) = self.around(w, row, radius, 2.0 * radius);
        let kill = (ERUPT_KILL * pow(2.0, step)).min(0.6);
        let town = (ERUPT_TOWN * pow(2.0, step)).min(0.9);
        let mut ev = Self::event(Kind::Eruption, year, row);
        ev.size = vei as f64;
        ev.share = weight.iter().map(|w| kill * w).collect();
        ev.town = weight.iter().map(|w| town * w).collect();
        ev.rows = rows;
        self.hit(ev, pop, conditions);
        self.ash.push((row, vei, year));
    }

    /// The ash lies on the fields for VEI - 2 years, fading; a great eruption also cools the world as long.
    fn lay_ash(&mut self, w: &World, year: i64, conditions: &mut Conditions) {
        self.ash.retain(|&(_, vei, start)| year - start < vei - 2);
        for &(row, vei, start) in &self.ash {
            let fade = 1.0 - (year - start) as f64 / (vei - 2) as f64;
            let radius = 4.0 * ERUPT_KM * pow(2.0, (vei - VEI_MIN) as f64);
            let km = self.km(w, row);
            for l in (0..w.size).filter(|&l| km[l] <= 2.0 * radius) {
                let cut = ASH_CUT * exp(-km[l] / radius) * fade;
                conditions.farm_factor[l] *= 1.0 - cut;
                conditions.wild_factor[l] *= 1.0 - 0.5 * cut;
            }
            let cool = cooling(vei) * fade;
            if cool > 0.0 {
                for l in 0..w.size {
                    let lat = sin(w.lat[l] * (std::f64::consts::PI / 180.0)).abs();
                    let ratio = self.harvest.at(l, -cool * (0.5 + (1.6 - 0.5) * lat));
                    conditions.farm_factor[l] *= ratio;
                    conditions.wild_factor[l] *= ratio.sqrt();
                }
            }
        }
    }

    fn flood(&mut self, w: &World, year: i64, row: usize, u: f64, v: f64, pop: &[f64], conditions: &mut Conditions) {
        let size = -log(u.max(1e-12));
        let mut rows = std::collections::BTreeSet::from([row]);
        let mut r = row as i64;
        for _ in 0..2 {
            r = w.down[r as usize]; // two rows downstream
            if r < 0 || w.drowned[r as usize] {
                break;
            }
            rows.insert(r as usize);
        }
        let up: Vec<usize> = w
            .edges
            .iter()
            .filter(|e| !e.sea && e.dst as usize == row && w.down[e.src as usize] == row as i64)
            .map(|e| e.src as usize)
            .collect();
        let side: std::collections::BTreeSet<usize> = w
            .edges_from(row)
            .iter()
            .filter(|e| !e.sea)
            .map(|e| e.dst as usize)
            .filter(|&d| w.elevation_m[d] < w.elevation_m[row] + 30.0 && !w.drowned[d])
            .collect();
        rows.extend(up.iter().copied());
        rows.extend(side.iter().copied());
        let rows: Vec<usize> = rows.into_iter().collect();
        let weight: Vec<f64> = rows
            .iter()
            .map(|&l| if side.contains(&l) && l != row && !up.contains(&l) { 0.5 } else { 1.0 })
            .collect();
        let kill = (FLOOD_KILL * (size * size)).min(0.2);
        let town = (FLOOD_TOWN * (size * size)).min(0.6);
        let mut ev = Self::event(Kind::Flood, year, row);
        ev.size = size;
        ev.share = weight.iter().map(|w| kill * w).collect();
        ev.town = weight.iter().map(|w| town * w).collect();
        for (&l, weight) in rows.iter().zip(&weight) {
            conditions.farm_factor[l] *= 1.0 - FLOOD_CUT * (size / 3.0).min(1.0) * weight;
        }
        ev.rows = rows;
        self.hit(ev, pop, conditions);
        if self.rivers && size >= RIVER_FLOOD && v < 0.5 && self.movable.binary_search(&row).is_ok() {
            self.river(w, year, row, pop, conditions);
        }
    }

    /// The lowest neighbour a river at `row` could leave its bed for.
    fn new_bed(&self, w: &World, row: usize) -> Option<usize> {
        let down = &w.down;
        let mut best: Option<(f64, usize)> = None;
        for e in w.edges_from(row).iter().filter(|e| !e.sea) {
            let n = e.dst as usize;
            if n as i64 == down[row] || down[n] == row as i64 || w.drowned[n] || w.ice[n] {
                continue;
            }
            // (Python reads the last row's height where the river has no row downstream)
            let below = if down[row] < 0 { w.size - 1 } else { down[row] as usize };
            if w.elevation_m[n] > w.elevation_m[below] + RIVER_RISE || (down[n] < 0 && !w.coast[n]) {
                continue;
            }
            let (mut r, mut steps, mut round) = (n as i64, 0, false);
            while r >= 0 && steps < w.size {
                if r as usize == row {
                    round = true;
                    break;
                }
                r = down[r as usize];
                steps += 1;
            }
            let key = (w.elevation_m[n], n);
            if !round && best.is_none_or(|best| key < best) {
                best = Some(key);
            }
        }
        best.map(|(_, n)| n)
    }

    fn river(&mut self, w: &World, year: i64, row: usize, pop: &[f64], conditions: &mut Conditions) {
        let Some(new) = self.new_bed(w, row) else { return };
        let mut old = Vec::new();
        let mut r = w.down[row];
        for _ in 0..3 {
            if r < 0 {
                break;
            }
            old.push(r as usize);
            r = w.down[r as usize];
        }
        let mut rows: Vec<usize> = old.iter().copied().chain([row, new]).collect();
        rows.sort_unstable();
        rows.dedup();
        let mut ev = Self::event(Kind::RiverMoved, year, row);
        ev.to_row = new;
        ev.old = old;
        ev.share = vec![RIVER_KILL; rows.len()];
        ev.rows = rows;
        self.hit(ev, pop, conditions);
    }

    /// The year's quake, eruption, flood and river change, before the people's step. `pop`: everyone, by row.
    pub fn apply(&mut self, w: &World, climate: Option<&Climate>, year: i64, pop: &[f64], conditions: &mut Conditions) {
        self.pending.clear();
        let chance = self.rate / 100.0;
        let draws = |system: &str| {
            let d = Draws::new(self.seed, system, year, 0);
            [d.uniform(0), d.uniform(1), d.uniform(2), d.uniform(3)]
        };
        let (quake, eruption, flood, river) =
            (draws("hazards.quake"), draws("hazards.eruption"), draws("hazards.flood"), draws("hazards.river"));
        if self.quakes && self.w_quake.iter().any(|&v| v != 0.0) && quake[0] < QUAKE_C * chance * self.geo[0] {
            self.quake(w, year, pick(&self.w_quake, quake[1]), quake[2], pop, conditions);
        }
        if self.eruptions && self.w_erupt.iter().any(|&v| v != 0.0) && eruption[0] < ERUPT_C * chance * self.geo[1] {
            self.erupt(w, year, pick(&self.w_erupt, eruption[1]), eruption[2], pop, conditions);
        }
        self.lay_ash(w, year, conditions);
        if self.floods && self.w_flood.iter().any(|&v| v != 0.0) {
            let wet = climate.map_or(0.0, |c| c.anomaly(year).1);
            if flood[0] < FLOOD_C * chance * self.geo[2] * (1.0 + FLOOD_WET * wet).clamp(0.3, 3.0) {
                self.flood(w, year, pick(&self.w_flood, flood[1]), flood[2], flood[3], pop, conditions);
            }
        }
        if self.rivers && !self.movable.is_empty() && river[0] < RIVER_C * chance * self.geo[3]
            && !self.pending.iter().any(|e| e.kind == Kind::RiverMoved)
        {
            let n = self.movable.len();
            let row = self.movable[((river[1] * n as f64) as usize).min(n - 1)];
            self.river(w, year, row, pop, conditions);
        }
    }

    /// The climate's slow anomaly, as the sea feels it.
    fn lagged(&self, climate: &Climate, year: i64) -> f64 {
        let (mut total, mut weight) = (0.0, 0.0);
        let zero = climate.anomaly(0).0;
        for back in (0..=(4.0 * SEA_MEMORY) as i64).step_by(SEA_EVERY as usize) {
            let y = year - back;
            if y < 0 {
                break;
            }
            let k = exp(-(back as f64) / SEA_MEMORY);
            total += k * (climate.anomaly(y).0 - zero);
            weight += k;
        }
        if weight != 0.0 { total / weight } else { 0.0 }
    }

    /// After the year: moved rivers and the sea's level go into the land's shape. Returns the year's events, and
    /// whether the shape changed (the caller then changes the world and relands what reads it).
    pub fn step(&mut self, climate: Option<&Climate>, year: i64, shape: &mut Shape) -> (Vec<Event>, bool) {
        let events = std::mem::take(&mut self.pending);
        let mut changed = false;
        for ev in events.iter().filter(|e| e.kind == Kind::RiverMoved) {
            shape.river.retain(|&(row, _)| row != ev.row);
            shape.river.push((ev.row, ev.to_row));
            shape.river.sort_unstable();
            changed = true;
        }
        if let Some(climate) = climate.filter(|_| self.sea && year > 0 && year % SEA_EVERY == 0) {
            // (whole metres)
            let level = (self.sea_per_degree * self.geo[4] * self.lagged(climate, year)).round_ties_even();
            if level != shape.sea_m {
                shape.sea_m = if level == 0.0 { 0.0 } else { level };
                changed = true;
            }
        }
        (events, changed)
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Harvest { degrees, ratio, rows });
crate::snap_plain_enum!(Kind { Quake = 0, Eruption = 1, Flood = 2, RiverMoved = 3 });
crate::snap_struct!(Event { kind, year, row, killed, size, rows, share, town, to_row, old });
crate::snap_struct!(Hazards { seed, rate, quakes, eruptions, floods, rivers, sea, sea_per_degree, ash, pending, geo, w_quake, w_erupt, w_flood, movable, radius_km, harvest });
