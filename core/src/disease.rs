//! Plague along the trade routes, famine and shortages, and migrations driven by the climate (legacy/python/histsim/sim/disease.py,
//! where the rules are told). `apply` comes before the peoples step and `step` after settlements, trade and economy.

use std::collections::{BTreeMap, BTreeSet};

use serde_json::json;

use crate::annals::Record;
use crate::climate::Climate;
use crate::economy::Economy;
use crate::goods::tables;
use crate::maths::{acos, exp, expm1, pow};
use crate::peoples::{Conditions, Peoples};
use crate::rng::Draws;
use crate::settlements::{Settlements, Town};
use crate::trade::Route;
use crate::world::World;

const PLAGUE_RATE: f64 = 1.8e-5;
const PLAGUE_REF: f64 = 10000.0;
const PLAGUE_WORLD: f64 = 0.025;
const PLAGUE_MIN: f64 = 1500.0;
const PLAGUE_TRADE: f64 = 1.5;
const PLAGUE_SEA: f64 = 0.5;
const SEA_MOST: usize = 4;
const PLAGUE_NEW: f64 = 2.0;
const NEW_YEARS: i64 = 100;
const MIGHT_POWER: f64 = 3.0;
const LETHAL: (f64, f64) = (0.01, 0.60);
const SPREAD: (f64, f64) = (0.05, 0.95);
const FLOW_POWER: f64 = 0.5;
const SEA_SPREAD: f64 = 1.3;
const CROWD_REF: f64 = 5000.0;
const CROWD: (f64, f64, f64) = (0.25, 0.5, 1.5);
const COUNTRY: f64 = 0.5;
const INFECT_YEARS: i64 = 2;
const INFECT_MIGHT: f64 = 2.0;
const MAX_YEARS: i64 = 30;
const IMMUNE: f64 = 0.7;
const IMMUNE_YEARS: f64 = 80.0;
const CUTS: [(&str, f64); 4] = [("sanitation", 0.25), ("medicine", 0.15), ("public-health", 0.25), ("germ-theory", 0.35)];
const QUARANTINE: f64 = 0.5;
const PLAGUE_RECORD: i64 = 5000;
const GREAT_PLACES: usize = 8;
const GREAT_DEAD: i64 = 20000;
const GREAT_SHARE: f64 = 0.2;
const WORDS: [&str; 10] =
    ["Red", "Grey", "Sweating", "Black", "Coughing", "Spotted", "Wasting", "Burning", "Pale", "Shaking"];
const NOUNS: [&str; 5] = ["Death", "Plague", "Sickness", "Fever", "Pestilence"];
const FAMINE_SHARE: f64 = 0.004;
const FAMINE_MIN: f64 = 30.0;
const FAMINE_RECORD: f64 = 300.0;
const OWN_LOW: f64 = 0.2;
const GOT_HIGH: f64 = 0.4;
const SHORT_SIZE: f64 = 1500.0;
const SHORT_DEATH: f64 = 0.02;
const FUEL_DEATH: f64 = 0.006;
const COLD_C: f64 = 8.0;
const SHORT_YEARS: i64 = 3;
const SPELL_DT: f64 = 0.7;
const SPELL_DR: f64 = 0.10;
const MIG_EVERY: i64 = 5;
const MIG_AT: f64 = 0.92;
const MIG_RATE: f64 = 1.2;
const MIG_MOST: f64 = 0.3;
const MIG_GAIN: f64 = 0.06;
const MIG_RINGS: usize = 5;
const MIG_ROOM: f64 = 0.8;
const MIG_RECORD: f64 = 500.0;
const MIG_NEAR_KM: f64 = 400.0;
use crate::maths::EARTH_KM;

#[derive(Debug, Clone, Default)]
pub struct Strain {
    pub id: usize,
    pub start: i64,
    pub origin: usize,
    pub might: f64,
    pub lethal: f64,
    pub spread: f64,
    pub infect: i64,
    pub name: String,
    /// place -> year struck
    pub struck: BTreeMap<usize, i64>,
    /// (place, from or -1, year)
    pub path: Vec<(usize, i64, i64)>,
    pub dead: f64,
    pub done: bool,
    /// rows of the lands reached, and the people there
    pub seen: Vec<usize>,
    pub exposed: Option<f64>,
}

#[derive(Debug, Clone)]
pub struct Famine {
    pub start: i64,
    pub dead: f64,
    pub people: f64,
    pub last_people: Option<f64>,
    pub cause: String,
}

#[derive(Debug, Clone)]
pub struct Hunger {
    pub place: usize,
    pub start: i64,
    pub until: i64,
    pub share: f64,
    pub staple: String,
    pub good: String,
    pub dead: f64,
    pub lost: usize,
    pub cause: String,
}

#[derive(Debug, Clone)]
pub struct Spell {
    pub cold: bool,
    pub start: i64,
    /// (species, rows)
    pub out: Vec<f64>,
    pub into: Vec<f64>,
    pub to: Vec<i64>,
}

/// What the realms mean to sickness and hunger: each place's realm or -1, whether a realm is at war, and whether a
/// row is being ravaged by war in a year. Empty without kingdoms.
#[derive(Default)]
pub struct Realms<'a> {
    pub owner: Option<&'a [i64]>,
    pub at_war: Option<&'a dyn Fn(usize) -> bool>,
    pub ravaged: Option<&'a dyn Fn(i64, usize) -> bool>,
}

impl Realms<'_> {
    fn of(&self, ids: &[usize]) -> Vec<usize> {
        let Some(owner) = self.owner else { return Vec::new() };
        let set: BTreeSet<usize> =
            ids.iter().filter_map(|&i| owner.get(i).filter(|&&r| r >= 0).map(|&r| r as usize)).collect();
        set.into_iter().collect()
    }
}

/// How much of each part is on (0: off).
#[derive(Debug, Clone, Copy)]
pub struct Rates {
    pub plague: f64,
    pub famine: f64,
    pub shortage: f64,
    pub migration: f64,
}

pub struct Disease {
    seed: i64,
    pub rate: Rates,
    pub strains: Vec<Strain>,
    pub immune: Vec<f64>,
    pub immune_year: Vec<i64>,
    /// "a/b" species pair -> year first linked by trade
    pub met: BTreeMap<(usize, usize), i64>,
    pub famine: BTreeMap<usize, Famine>,
    /// place -> (grain got, fuel got, grain good, fuel good) at the last update
    pub got: BTreeMap<usize, (f64, f64, i64, i64)>,
    pub hunger: Vec<Hunger>,
    pub spell: Option<Spell>,
    /// plague, famine, shortage, migration, outbreaks, great
    pub counts: [u64; 6],
    /// plague, famine, shortage
    pub dead: [f64; 3],
    pub moved: f64,
    pub records: Vec<Record>,
}

type Adjacent = BTreeMap<usize, Vec<(usize, f64, bool)>>;

fn adjacent(routes: &[Route]) -> Adjacent {
    let mut adj = Adjacent::new();
    for r in routes {
        adj.entry(r.a).or_default().push((r.b, r.flow, r.sea));
        adj.entry(r.b).or_default().push((r.a, r.flow, r.sea));
    }
    adj
}

fn knows(econ: Option<&Economy>, place: usize, tech: &str) -> bool {
    econ.is_some_and(|e| e.knows(place, tech))
}

fn alive(town: &Town) -> bool {
    town.abandoned < 0
}

impl Disease {
    pub fn new(seed: i64, rate: Rates) -> Disease {
        Disease {
            seed,
            rate,
            strains: Vec::new(),
            immune: Vec::new(),
            immune_year: Vec::new(),
            met: BTreeMap::new(),
            famine: BTreeMap::new(),
            got: BTreeMap::new(),
            hunger: Vec::new(),
            spell: None,
            counts: [0; 6],
            dead: [0.0; 3],
            moved: 0.0,
            records: Vec::new(),
        }
    }

    // ── each year ──
    #[allow(clippy::too_many_arguments)]
    pub fn apply(&mut self, w: &World, year: i64, towns: &[Town], names: &dyn Fn(usize) -> Option<String>,
                 routes: &[Route], econ: Option<&Economy>, peoples: &Peoples, cond: &mut Conditions, realms: &Realms) {
        if towns.len() > self.immune.len() {
            self.immune.resize(towns.len(), 0.0);
            self.immune_year.resize(towns.len(), 0);
        }
        if towns.is_empty() {
            return;
        }
        if self.rate.plague > 0.0 || self.strains.iter().any(|s| !s.done) {
            self.plague(w, year, towns, names, routes, econ, peoples, cond, realms);
        }
        if !self.hunger.is_empty() {
            self.hungry(year, towns, peoples, cond, realms);
        }
    }

    #[allow(clippy::too_many_arguments)]
    pub fn step(&mut self, w: &World, year: i64, towns: &Settlements, routes: &[Route],
                territory: Option<&[Option<usize>]>, econ: Option<&Economy>, climate: Option<&Climate>,
                peoples: &mut Peoples, comm: &mut [i32], realms: &Realms) {
        if let Some(territory) = territory.filter(|_| self.rate.famine > 0.0) {
            self.famines(year, &towns.towns, territory, peoples, climate, realms);
        }
        if let Some(econ) = econ.filter(|_| self.rate.shortage > 0.0 && territory.is_some()) {
            self.shortage(w, year, &towns.towns, routes, econ, realms);
        }
        if let Some(climate) = climate.filter(|_| self.rate.migration > 0.0 && year % MIG_EVERY == 0) {
            self.migrate(w, year, towns, climate, peoples, comm, realms);
        }
    }

    fn immunity(&self, i: usize, year: i64) -> f64 {
        self.immune[i] * exp(-((year - self.immune_year[i]) as f64) / IMMUNE_YEARS)
    }

    // ── plague ──
    #[allow(clippy::too_many_arguments)]
    fn plague(&mut self, w: &World, year: i64, towns: &[Town], names: &dyn Fn(usize) -> Option<String>,
              routes: &[Route], econ: Option<&Economy>, peoples: &Peoples, cond: &mut Conditions, realms: &Realms) {
        let adj = adjacent(routes);
        let living = |i: usize| towns.get(i).is_some_and(alive);
        let mut struck_now: Vec<(usize, usize)> = Vec::new();
        // spread: each place struck lately passes it along its routes
        for k in 0..self.strains.len() {
            if self.strains[k].done {
                continue;
            }
            let infect = self.strains[k].infect;
            let frontier: Vec<usize> = self.strains[k]
                .struck
                .iter()
                .filter(|(&p, &y)| 0 < year - y && year - y <= infect && living(p))
                .map(|(&p, _)| p)
                .collect();
            for src in frontier {
                let out: Vec<(usize, f64, bool)> = adj.get(&src).map_or(Vec::new(), |l| {
                    l.iter()
                        .copied()
                        .filter(|&(d, _, _)| !self.strains[k].struck.contains_key(&d) && living(d))
                        .collect()
                });
                if out.is_empty() {
                    continue;
                }
                let shut = |i: usize| if knows(econ, i, "quarantine") { 1.0 - QUARANTINE } else { 1.0 };
                let draws =
                    Draws::new(self.seed, &format!("disease.spread/{}/{src}", self.strains[k].id), year, 0);
                let caught: Vec<usize> = out
                    .iter()
                    .filter(|&&(d, flow, sea)| {
                        let mut p = self.strains[k].spread * pow(flow.clamp(0.0, 1.0), FLOW_POWER);
                        p *= if sea { SEA_SPREAD } else { 1.0 };
                        p *= 1.0 - 0.5 * self.immunity(d, year);
                        p *= shut(src);
                        p *= shut(d);
                        draws.uniform(d as u64) < p.clamp(0.0, 1.0)
                    })
                    .map(|&(d, _, _)| d)
                    .collect();
                for d in caught {
                    let strain = &mut self.strains[k];
                    if let std::collections::btree_map::Entry::Vacant(e) = strain.struck.entry(d) {
                        e.insert(year);
                        strain.path.push((d, src as i64, year));
                        struck_now.push((k, d));
                    }
                }
            }
        }
        // new sicknesses
        let ids: Vec<usize> = (0..towns.len()).filter(|&i| alive(&towns[i]) && towns[i].size >= PLAGUE_MIN).collect();
        if !ids.is_empty() {
            let fresh = self.fresh(year, towns, &adj, &ids);
            let mut hazard: Vec<f64> = ids
                .iter()
                .zip(&fresh)
                .map(|(&i, &new)| {
                    let by_sea = adj.get(&i).map_or(0, |l| l.iter().filter(|r| r.2).count()).min(SEA_MOST);
                    PLAGUE_RATE * self.rate.plague * towns[i].size / PLAGUE_REF
                        * (1.0 + PLAGUE_TRADE * towns[i].trade)
                        * (1.0 + PLAGUE_SEA * by_sea as f64)
                        * (1.0 + PLAGUE_NEW * new)
                        * (1.0 - self.immunity(i, year))
                })
                .collect();
            let all: f64 = hazard.iter().sum(); // a crowded world breeds no more than PLAGUE_WORLD a year
            if all > PLAGUE_WORLD * self.rate.plague {
                hazard.iter_mut().for_each(|h| *h *= PLAGUE_WORLD * self.rate.plague / all);
            }
            let draws = Draws::new(self.seed, "disease.plague", year, 0);
            let what = Draws::new(self.seed, "disease.plague.what", year, 0);
            for (&i, &h) in ids.iter().zip(&hazard) {
                if !(draws.uniform(i as u64) < -expm1(-h)) {
                    continue;
                }
                let v: [f64; 4] = std::array::from_fn(|k| what.uniform((i * 4 + k) as u64));
                let might = pow(v[0], MIGHT_POWER);
                let name = names(i).filter(|n| !n.is_empty()).unwrap_or_else(|| "a town".to_string());
                let id = self.strains.len();
                self.strains.push(Strain {
                    id,
                    start: year,
                    origin: i,
                    might: (might * 1e4).round_ties_even() / 1e4,
                    lethal: LETHAL.0 + (LETHAL.1 - LETHAL.0) * might,
                    spread: SPREAD.0 + (SPREAD.1 - SPREAD.0) * might,
                    infect: INFECT_YEARS + (INFECT_MIGHT * might).round_ties_even() as i64,
                    name: format!(
                        "the {} {} of {name}",
                        WORDS[(v[1] * WORDS.len() as f64) as usize],
                        NOUNS[(v[2] * NOUNS.len() as f64) as usize]
                    ),
                    struck: BTreeMap::from([(i, year)]),
                    path: vec![(i, -1, year)],
                    ..Strain::default()
                });
                self.counts[4] += 1;
                struck_now.push((id, i));
            }
        }
        // deaths, in the stricken places and the land round them
        let rows = w.size;
        let species = peoples.people.pop.len() / rows;
        for (k, i) in struck_now {
            let row = towns[i].row;
            let mut reached = vec![(row, 1.0)];
            reached.extend(
                w.edges[w.edge_start[row]..w.edge_start[row + 1]]
                    .iter()
                    .filter(|e| !e.sea)
                    .map(|e| (e.dst as usize, COUNTRY)),
            );
            let crowd = pow(towns[i].size.max(1.0) / CROWD_REF, CROWD.0).max(CROWD.1).min(CROWD.2);
            let mut keep = 1.0; // the share of the deaths a place still suffers, for what it knows
            for (tech, cut) in CUTS {
                if knows(econ, i, tech) {
                    keep *= 1.0 - cut;
                }
            }
            let share = self.strains[k].lethal * crowd * (1.0 - self.immunity(i, year)) * keep;
            let (mut dead, mut new_people) = (0.0, 0.0);
            let strain = &mut self.strains[k];
            let before = strain.seen.len();
            for &(l, weight) in &reached {
                let share = (share * weight).min(0.9);
                cond.death[l] = 1.0 - (1.0 - cond.death[l]) * (1.0 - share);
                let here: f64 = (0..species).map(|s| peoples.people.pop[s * rows + l]).sum();
                dead += here * share;
                if !strain.seen[..before].contains(&l) {
                    new_people += here;
                    strain.seen.push(l);
                }
            }
            strain.exposed = Some(strain.exposed.unwrap_or(0.0) + new_people);
            strain.dead += dead;
            self.dead[0] += dead;
            self.immune[i] = self.immunity(i, year).max(IMMUNE);
            self.immune_year[i] = year;
        }
        // plagues that have run their course
        for k in 0..self.strains.len() {
            let strain = &self.strains[k];
            if strain.done {
                continue;
            }
            let last = strain.struck.values().copied().max().unwrap_or(strain.start);
            if year - last >= strain.infect || year - strain.start >= MAX_YEARS {
                self.strains[k].done = true;
                self.told_plague(w, year, k, towns, realms);
                self.strains[k].seen.clear();
            }
        }
    }

    /// 1 for places with a route to a people first met in trade lately (and note new meetings).
    fn fresh(&mut self, year: i64, towns: &[Town], adj: &Adjacent, ids: &[usize]) -> Vec<f64> {
        let kind = |i: usize| towns[i].species;
        let pair = |a: usize, b: usize| (kind(a).min(kind(b)), kind(a).max(kind(b)));
        for (&a, list) in adj {
            for &(b, _, _) in list {
                if b > a && kind(a) != kind(b) {
                    self.met.entry(pair(a, b)).or_insert(year);
                }
            }
        }
        ids.iter()
            .map(|&i| {
                let new = adj.get(&i).is_some_and(|l| {
                    l.iter().any(|&(b, _, _)| {
                        kind(b) != kind(i) && self.met.get(&pair(b, i)).is_some_and(|&y| year - y < NEW_YEARS)
                    })
                });
                new as u8 as f64
            })
            .collect()
    }

    fn told_plague(&mut self, w: &World, year: i64, k: usize, towns: &[Town], realms: &Realms) {
        let strain = &self.strains[k];
        let dead = strain.dead.round_ties_even() as i64;
        let great = strain.struck.len() >= GREAT_PLACES
            && dead >= GREAT_DEAD
            && strain.dead / strain.exposed.unwrap_or(strain.dead).max(1.0) >= GREAT_SHARE;
        if dead < PLAGUE_RECORD {
            return;
        }
        let mut order: Vec<usize> = strain.struck.keys().copied().collect();
        order.sort_by_key(|p| (strain.struck[p], *p));
        let from = w.xyz[towns[strain.origin].row];
        let far = order.iter().fold(0.0f64, |far, &p| {
            let at = w.xyz[towns[p].row];
            let dot = (at[0] * from[0] + at[2] * from[2]) + at[1] * from[1];
            far.max(EARTH_KM * acos(dot.clamp(-1.0, 1.0)))
        });
        let record = Record {
            year,
            kind: "plague",
            realms: realms.of(&order),
            settlements: order.iter().copied().take(30).collect(),
            figures: json!({"dead": dead, "name": strain.name, "began": strain.start,
                "years": year - strain.start + 1, "places": order.len(), "origin": strain.origin, "great": great,
                "might": strain.might, "farthest_km": far.round_ties_even() as i64,
                "share": (strain.dead / strain.exposed.unwrap_or(0.0).max(1.0) * 1e4).round_ties_even() / 1e4}),
            why: if order.len() > 1 { vec!["trade routes".to_string()] } else { Vec::new() },
            ..Record::default()
        };
        self.counts[0] += 1;
        self.counts[5] += great as u64;
        if realms.owner.is_some() {
            self.records.push(record);
        }
    }

    // ── shortages ──
    fn hungry(&mut self, year: i64, towns: &[Town], peoples: &Peoples, cond: &mut Conditions, realms: &Realms) {
        let rows = cond.death.len();
        let species = peoples.people.pop.len() / rows;
        let mut keep = Vec::new();
        for mut h in std::mem::take(&mut self.hunger) {
            let town = &towns[h.place];
            if alive(town) && year <= h.until {
                let row = town.row;
                cond.death[row] = 1.0 - (1.0 - cond.death[row]) * (1.0 - h.share);
                let dead = (0..species).map(|s| peoples.people.pop[s * rows + row]).sum::<f64>() * h.share;
                h.dead += dead;
                self.dead[2] += dead;
            }
            if year < h.until && alive(town) {
                keep.push(h);
            } else {
                self.counts[2] += 1;
                if realms.owner.is_some() {
                    self.records.push(Record {
                        year,
                        kind: "shortage",
                        realms: realms.of(&[h.place]),
                        settlements: vec![h.place],
                        figures: json!({"good": h.good, "staple": h.staple, "dead": h.dead.round_ties_even() as i64,
                            "began": h.start, "lost": h.lost, "cause": h.cause}),
                        why: vec!["routes cut".to_string()],
                        ..Record::default()
                    });
                }
            }
        }
        self.hunger = keep;
    }

    fn shortage(&mut self, w: &World, year: i64, towns: &[Town], routes: &[Route], econ: &Economy, realms: &Realms) {
        if econ.year != year || year % 10 != 0 {
            return;
        }
        let ids: Vec<usize> = (0..towns.len()).filter(|&i| alive(&towns[i])).collect();
        let n = econ.sup.len();
        if ids.is_empty() || n == 0 {
            return;
        }
        let t = tables();
        let names: Vec<&str> =
            t.goods.iter().map(|g| g.id.as_str()).chain(t.recipes.iter().map(|r| r.id.as_str())).collect();
        let grain: Vec<usize> = (0..t.goods.len())
            .filter(|&i| t.goods[i].path.starts_with("Crops/Food/") && t.goods[i].path.contains("grain"))
            .collect();
        let fuel: Vec<usize> = t.fuels.iter().filter_map(|f| names.iter().position(|n| n == f)).collect();
        let staples = [grain, fuel];
        let adj = adjacent(routes);
        let mut busy: BTreeSet<usize> = self.hunger.iter().map(|h| h.place).collect();
        let mut now = BTreeMap::new();
        for &i in ids.iter().filter(|&&i| i < n) {
            let partners: Vec<usize> =
                adj.get(&i).map_or(Vec::new(), |l| l.iter().map(|r| r.0).filter(|&b| b < n).collect());
            // the best its partners have of each staple, and which good that is
            let best: [(f64, i64); 2] = std::array::from_fn(|s| {
                let mut out = (0.0, -1);
                for &p in &partners {
                    for &col in &staples[s] {
                        let v = econ.sup[p][col] as f64;
                        if out.1 < 0 || v > out.0 {
                            out = (v, col as i64);
                        }
                    }
                }
                out
            });
            now.insert(i, (best[0].0, best[1].0, best[0].1, best[1].1));
            let Some(&before) = self.got.get(&i) else { continue };
            if towns[i].size < SHORT_SIZE || busy.contains(&i) {
                continue;
            }
            let before = [(before.0, before.2), (before.1, before.3)];
            for (s, staple) in ["grain", "fuel"].into_iter().enumerate() {
                if staples[s].is_empty() {
                    continue;
                }
                let own = staples[s].iter().map(|&c| econ.sup[i][c] as f64).fold(f64::NEG_INFINITY, f64::max);
                if own < OWN_LOW && before[s].0 >= GOT_HIGH && best[s].0 < OWN_LOW {
                    let share = if s == 0 {
                        SHORT_DEATH
                    } else {
                        FUEL_DEATH * (w.temp_year[towns[i].row] < COLD_C) as u8 as f64
                    };
                    let good = usize::try_from(before[s].1).map_or(staple, |c| names[c]);
                    let at_war = realms.owner.and_then(|o| o.get(i)).filter(|&&r| r >= 0).is_some_and(|&r| {
                        realms.at_war.is_some_and(|f| f(r as usize))
                    });
                    self.hunger.push(Hunger {
                        place: i,
                        start: year,
                        until: year + SHORT_YEARS,
                        share: share * self.rate.shortage,
                        staple: staple.to_string(),
                        good: good.to_string(),
                        dead: 0.0,
                        lost: adj.get(&i).map_or(0, Vec::len),
                        cause: if at_war { "war" } else { "routes cut" }.to_string(),
                    });
                    busy.insert(i);
                    break;
                }
            }
        }
        self.got = now;
    }

    // ── famine ──
    fn famines(&mut self, year: i64, towns: &[Town], territory: &[Option<usize>], peoples: &Peoples,
               climate: Option<&Climate>, realms: &Realms) {
        let rows = territory.len();
        let species = peoples.people.pop.len() / rows;
        let n = towns.len();
        let (mut dead, mut people) = (vec![0.0; n], vec![0.0; n]);
        for (l, place) in territory.iter().enumerate() {
            if let Some(i) = place.filter(|&i| i < n) {
                dead[i] += (0..species).map(|s| peoples.last_starved[s * rows + l]).sum::<f64>();
                people[i] += (0..species).map(|s| peoples.people.pop[s * rows + l]).sum::<f64>();
            }
        }
        let on: Vec<bool> = (0..n)
            .map(|i| dead[i] >= FAMINE_MIN && dead[i] >= FAMINE_SHARE * people[i].max(1.0) && alive(&towns[i]))
            .collect();
        for i in (0..n).filter(|&i| on[i]) {
            if !self.famine.contains_key(&i) {
                let cause = self.cause(year, i, towns[i].row, climate, realms);
                let first =
                    Famine { start: year, dead: 0.0, people: people[i] + dead[i], last_people: None, cause };
                self.famine.insert(i, first);
            }
            let episode = self.famine.get_mut(&i).expect("just put");
            episode.dead += dead[i];
            episode.last_people = Some(people[i]);
            self.dead[1] += dead[i];
        }
        let ended: Vec<usize> =
            self.famine.keys().copied().filter(|&i| !on.get(i).copied().unwrap_or(false)).collect();
        if ended.is_empty() {
            return;
        }
        let episodes: BTreeMap<usize, Famine> =
            ended.iter().map(|&i| (i, self.famine.remove(&i).expect("under way"))).collect();
        let total: f64 = episodes.values().map(|e| e.dead).sum();
        if total < FAMINE_RECORD {
            return;
        }
        self.counts[1] += 1;
        if realms.owner.is_none() {
            return;
        }
        let fled: f64 =
            episodes.values().map(|e| (e.people - e.last_people.unwrap_or(e.people) - e.dead).max(0.0)).sum();
        let mut by: Vec<usize> = episodes.keys().copied().collect();
        by.sort_by(|a, b| episodes[b].dead.total_cmp(&episodes[a].dead).then(a.cmp(b)));
        let mut causes: BTreeMap<&str, f64> = BTreeMap::new();
        for e in episodes.values() {
            *causes.entry(&e.cause).or_insert(0.0) += e.dead;
        }
        let cause = causes
            .iter()
            .max_by(|a, b| a.1.total_cmp(b.1).then(a.0.cmp(b.0)))
            .map_or_else(String::new, |c| c.0.to_string());
        let began = episodes.values().map(|e| e.start).min().unwrap_or(year);
        self.records.push(Record {
            year,
            kind: "famine",
            realms: realms.of(&by),
            settlements: by.iter().copied().take(12).collect(),
            figures: json!({"dead": total.round_ties_even() as i64, "fled": fled.round_ties_even() as i64,
                "began": began, "years": year - began, "places": by.len(), "cause": cause}),
            why: vec![cause],
            ..Record::default()
        });
    }

    fn cause(&self, year: i64, place: usize, row: usize, climate: Option<&Climate>, realms: &Realms) -> String {
        let cause = if realms.ravaged.is_some_and(|f| f(year, row)) {
            "war"
        } else if self.hunger.iter().any(|h| h.place == place) {
            "routes cut"
        } else {
            match climate.map(|c| c.anomaly(year)) {
                Some((dt, _)) if dt <= -0.5 => "cold",
                Some((_, dr)) if dr <= -0.06 => "drought",
                _ => "dearth",
            }
        };
        cause.to_string()
    }

    // ── migration ──
    #[allow(clippy::too_many_arguments)]
    fn migrate(&mut self, w: &World, year: i64, towns: &Settlements, climate: &Climate, peoples: &mut Peoples,
               comm: &mut [i32], realms: &Realms) {
        let (dt, dr) = climate.anomaly(year);
        let cold = dt <= -SPELL_DT;
        if !cold && !(dr <= -SPELL_DR) {
            if let Some(spell) = self.spell.take() {
                self.told_migration(w, year, &spell, towns, realms);
            }
            return;
        }
        let rows = w.size;
        let species = peoples.people.pop.len() / rows;
        let n = species * rows;
        let spell = self.spell.get_or_insert_with(|| Spell {
            cold,
            start: year,
            out: vec![0.0; n],
            into: vec![0.0; n],
            to: vec![-1; n],
        });
        let farm = climate.factors(year).0;
        let failing: Vec<bool> = farm.iter().map(|&f| f < MIG_AT).collect();
        if !failing.iter().any(|&f| f) {
            return;
        }
        let capacity = peoples.capacity(None);
        let links: Vec<(usize, usize)> =
            w.edges.iter().filter(|e| !e.sea).map(|e| (e.src as usize, e.dst as usize)).collect();
        for s in 0..species {
            let base = s * rows;
            let pop = &peoples.people.pop[base..base + rows];
            let src_ok: Vec<bool> = (0..rows).map(|l| failing[l] && pop[l] > 1.0).collect();
            if !src_ok.iter().any(|&v| v) {
                continue;
            }
            let room: Vec<f64> = (0..rows).map(|l| (capacity[base + l] * farm[l] - pop[l]).max(0.0)).collect();
            // the best land with room: its farming factor first, then the lowest row
            let key: Vec<i64> = (0..rows)
                .map(|l| {
                    let cap = capacity[base + l] * farm[l];
                    let good = room[l] > 0.05 * cap.max(1e-9) && peoples.land.hab[base + l] > 0.0 && !w.drowned[l];
                    if good {
                        (farm[l].clamp(0.0, 9.99) * 1e4).floor() as i64 * rows as i64 + (rows - 1 - l) as i64
                    } else {
                        -1
                    }
                })
                .collect();
            let mut best = key;
            for _ in 0..MIG_RINGS {
                let mut grown = best.clone();
                for &(a, b) in &links {
                    grown[a] = grown[a].max(best[b]);
                }
                best = grown;
            }
            // (from, to, people)
            let mut moves: Vec<(usize, usize, f64)> = Vec::new();
            for l in 0..rows {
                if !src_ok[l] || best[l] < 0 {
                    continue;
                }
                let dest = rows - 1 - (best[l] % rows as i64) as usize;
                let there = (best[l] / rows as i64) as f64 / 1e4;
                if there >= farm[l] + MIG_GAIN && dest != l {
                    let share = (MIG_RATE * self.rate.migration * (MIG_AT - farm[l])).min(MIG_MOST);
                    moves.push((l, dest, pop[l] * share));
                }
            }
            if moves.is_empty() {
                continue;
            }
            let mut want = vec![0.0; rows];
            for &(_, to, people) in &moves {
                want[to] += people;
            }
            for m in &mut moves {
                let scale = if want[m.1] > 0.0 { MIG_ROOM * room[m.1] / want[m.1] } else { 1.0 };
                m.2 *= scale.min(1.0);
            }
            moves.retain(|m| m.2 > 0.5);
            if moves.is_empty() {
                continue;
            }
            let p = &mut peoples.people;
            let (mut come, mut gone) = (vec![0.0; rows], vec![0.0; rows]);
            let (mut farmers_come, mut farmers_gone) = (vec![0.0; rows], vec![0.0; rows]);
            for &(from, to, people) in &moves {
                let farmers = people * p.farming[base + from] as f64;
                gone[from] += people;
                come[to] += people;
                farmers_come[to] += farmers;
                farmers_gone[from] += farmers;
            }
            let empty: Vec<bool> = (0..rows).map(|l| p.pop[base + l] <= 0.0).collect();
            for l in 0..rows {
                let i = base + l;
                let farmers = p.pop[i] * p.farming[i] as f64 + farmers_come[l] - farmers_gone[l];
                p.pop[i] -= gone[l];
                p.pop[i] += come[l];
                p.pop[i] = p.pop[i].max(0.0);
                p.farming[i] =
                    if p.pop[i] > 0.0 { (farmers.max(0.0) / p.pop[i]).clamp(0.0, 1.0) as f32 } else { 0.0 };
            }
            // newly settled rows take the community of their biggest sender
            let mut lead: BTreeMap<usize, (f64, usize)> = BTreeMap::new();
            for &(from, to, people) in &moves {
                let kept = lead.entry(to).or_insert((people, from));
                if people > kept.0 || (people == kept.0 && from < kept.1) {
                    *kept = (people, from);
                }
            }
            for (&to, &(_, from)) in &lead {
                if empty[to] && p.pop[base + to] > 0.0 {
                    comm[base + to] = comm[base + from];
                }
            }
            for &(from, to, people) in &moves {
                spell.out[base + from] += people;
                spell.into[base + to] += people;
                spell.to[base + from] = to as i64;
            }
            self.moved += moves.iter().map(|m| m.2).sum::<f64>();
        }
    }

    fn told_migration(&mut self, w: &World, year: i64, spell: &Spell, towns: &Settlements, realms: &Realms) {
        let rows = w.size;
        for s in 0..spell.out.len() / rows {
            let out = &spell.out[s * rows..][..rows];
            let total: f64 = out.iter().sum();
            if total < MIG_RECORD {
                continue;
            }
            self.counts[3] += 1;
            if realms.owner.is_none() {
                continue;
            }
            let most = |v: &[f64]| (1..rows).fold(0, |best, l| if v[l] > v[best] { l } else { best });
            let from = most(out);
            let to = match usize::try_from(spell.to[s * rows + from]) {
                Ok(to) => to,
                Err(_) => most(&spell.into[s * rows..][..rows]),
            };
            let near_from = towns.nearest(w, from, Some(MIG_NEAR_KM));
            let near_to = towns.nearest(w, to, Some(MIG_NEAR_KM));
            let places: Vec<usize> = [near_from, near_to].into_iter().flatten().collect();
            let (a, b) = (w.xyz[from], w.xyz[to]);
            let km = EARTH_KM * acos(((a[0] * b[0] + a[2] * b[2]) + a[1] * b[1]).clamp(-1.0, 1.0));
            let kind = if spell.cold { "cold" } else { "dry" };
            self.records.push(Record {
                year,
                kind: "migration",
                realms: realms.of(&places),
                settlements: places,
                figures: json!({"from": from, "to": to, "people": total.round_ties_even() as i64, "species": s,
                    "spell": kind, "began": spell.start, "years": year - spell.start,
                    "km": km.round_ties_even() as i64, "from_place": near_from, "to_place": near_to}),
                why: vec![kind.to_string()],
                ..Record::default()
            });
        }
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Strain { id, start, origin, might, lethal, spread, infect, name, struck, path, dead, done, seen, exposed });
crate::snap_struct!(Famine { start, dead, people, last_people, cause });
crate::snap_struct!(Hunger { place, start, until, share, staple, good, dead, lost, cause });
crate::snap_struct!(Spell { cold, start, out, into, to });
crate::snap_struct!(Rates { plague, famine, shortage, migration });
crate::snap_struct!(Disease { seed, rate, strains, immune, immune_year, met, famine, got, hunger, spell, counts, dead, moved, records });
