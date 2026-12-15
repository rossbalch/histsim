//! What each place can make, get and learn, and the wealth that follows (legacy/python/histsim/sim/economy.py, where the rules are
//! told).

use std::collections::BTreeMap;

use crate::bundle::Bundle;
use crate::goods::{tables, Fields, GRADE_PRICE};
use crate::maths::{exp, log, pow};
use crate::peoples::{Conditions, Peoples};
use crate::rng::Draws;
use crate::scenario::Scenario;
use crate::settlements::Town;
use crate::trade::Route;
use crate::world::World;

pub const EVERY: i64 = 10;
const SAT_K: f64 = 25.0;
const HAUL_KM: f64 = 400.0;
const BULK0: f64 = 0.15;
const SEA_HAUL: f64 = 0.25;
const SPOIL_KM: f64 = 300.0;
const ROUNDS: usize = 2;
/// (later technology, earlier one, years the earlier must have been known)
const GAPS: [(&str, &str, i64); 21] = [
    ("iron-working", "bronze-working", 150), ("steelmaking", "iron-working", 120), ("bureaucracy", "code-of-law", 80),
    ("printing", "papermaking", 150), ("banking", "minting", 100), ("gunpowder", "alchemy", 100),
    ("cannon", "gunpowder", 150), ("steam-power", "blast-furnace", 180), ("railways", "steam-power", 60),
    ("scientific-method", "printing", 150), ("germ-theory", "microscopy", 80), ("heavy-plough", "iron-working", 60),
    ("sanitation", "sewers", 50), ("blast-furnace", "iron-working", 120), ("electrolysis", "blast-furnace", 200),
    ("drilling", "blast-furnace", 200), ("microscopy", "optics", 120), ("public-finance", "banking", 150),
    ("constitution", "parliament", 150), ("universities", "libraries", 80), ("public-health", "sanitation", 80),
];
const PROSPECT: usize = 4;
const MIN_INPUT: f64 = 0.05;
const WORTH: [f64; 6] = [0.0, 1.0, 2.0, 4.0, 8.0, 16.0];
const SCARCE_MIN: f64 = 0.1;
const CAP_REF: [f64; 6] = [1.0, 60.0, 150.0, 400.0, 1200.0, 4000.0];
const LOCAL: f64 = 3.0e-3;
const TRADE: f64 = 0.4;
const SPREAD: f64 = 0.08;
const REACH_SHARE: f64 = 0.2;
const REACH_POWER: f64 = 0.35;
const SPREAD_POWER: f64 = 0.35;
const FRICTION: f64 = 0.4;
const PACE: [f64; 6] = [1.0, 1.0, 0.9, 0.55, 0.25, 0.08];
const INSPIRE: f64 = 0.5;
const FERMENT_P: f64 = 0.3;
const FERMENT_YEARS: i64 = 80;
const FERMENT_BOOST: f64 = 4.0;
const CASCADE: f64 = 0.25;
const CASCADES: usize = 2;
const CASCADE_MAX_AGE: usize = 4;
const NO_INPUTS: f64 = 0.25;
const LOSS: f64 = 0.01;
const LOSS_BELOW: f64 = 0.35;
const COMPLEMENT: f64 = 3.0;
const RIVER_MOUTH: f64 = 50.0;
const BIG: u64 = 1_000_000;
const HOWS: [&str; 5] = ["local", "trade", "spread", "inspired", "cascade"];
const INSTITUTIONS: [&str; 15] = [
    "customary-law", "code-of-law", "courts", "bureaucracy", "census", "taxation", "standing-army", "civil-service",
    "guilds", "banking", "universities", "parliament", "constitution", "public-health", "quarantine",
];

/// The effects that knowing a technology has, and the cap of each diminishing sum.
const FX: [(&str, f64); 9] = [
    ("farm", 0.6), ("health", 1.0), ("admin", 1.0), ("mobility", 0.7), ("sea", 0.7), ("learning", 1.0),
    ("defence", 1.0), ("arms", 0.6), ("commerce", 0.5),
];

fn effect_index(name: &str) -> usize {
    FX.iter().position(|e| e.0 == name).expect("an effect")
}

#[derive(Debug, Clone, Copy)]
pub struct First {
    pub year: i64,
    pub place: usize,
    /// into HOWS
    pub how: u8,
}

/// What realms' orders do to their towns (politics, stage 4): per route of the trade network and per place.
#[derive(Default)]
pub struct Orders<'a> {
    pub hop: Option<&'a [f64]>,
    pub learn: Option<&'a [f64]>,
    pub wealth: Option<&'a [f64]>,
    pub farm: Option<&'a [f64]>,
}

/// What the rest of the simulation tells an update.
#[derive(Default)]
pub struct Around<'a> {
    /// (rows) the best ships known there (seafaring.row_level)
    pub ships: Option<&'a [i8]>,
    /// (species, rows) who knows mining
    pub miners: Option<&'a [bool]>,
    /// (rows) share of the woods felled
    pub cleared: Option<&'a [f32]>,
    /// (rows) strength of magic
    pub magic: Option<&'a [f64]>,
    pub orders: Orders<'a>,
}

struct Links {
    a: Vec<usize>,
    b: Vec<usize>,
    flow: Vec<f64>,
    /// (routes, columns)
    keep: Vec<f64>,
}

pub struct Economy {
    seed: i64,
    rate: f64,
    species: usize,
    affinity: Vec<f64>,
    magical: bool,
    goods: usize,
    cols: usize,
    techs: usize,
    age: Vec<usize>,
    requires: Vec<Vec<usize>>,
    /// per column, every technology it rests on
    need: Vec<Vec<usize>>,
    /// per technology, the columns it makes worth having
    opened: Vec<Vec<usize>>,
    worth: Vec<f64>,
    worth_sum: f64,
    bulk: Vec<f64>,
    perish: Vec<f64>,
    arms_level: Vec<f64>,
    inputs: Vec<Vec<Vec<usize>>>,
    fx: Vec<Vec<f64>>,
    mineral: Vec<bool>,
    woody: Vec<bool>,
    /// (goods, rows)
    pub suit: Vec<f32>,
    pub price: Vec<f32>,
    // per place
    pub known: Vec<Vec<bool>>,
    pub since: Vec<Vec<i32>>,
    pub ferment: Vec<i32>,
    pub wealth: Vec<f64>,
    pub arms: Vec<f64>,
    pub sup: Vec<Vec<f32>>,
    pub first: BTreeMap<String, First>,
    pub counts: BTreeMap<String, [u64; 5]>,
    pub lost: u64,
    pub year: i64,
    /// (technology, place, how) learned in the last update
    pub recent: Vec<(usize, usize, u8)>,
    pub recent_year: i64,
    /// what a merchant or maker adds to a place's wealth
    pub patron: BTreeMap<usize, f64>,
    pub realm_known: BTreeMap<usize, Vec<bool>>,
    pub realm_inst: BTreeMap<usize, Vec<bool>>,
}

/// (realm, technology, how, place)
pub type RealmFirst = (usize, usize, u8, usize);

impl Economy {
    /// `magic`: the field as it starts, per land row, or None where magic is off.
    pub fn new(bundle: &Bundle, w: &World, scenario: &Scenario, seed: i64, magic: Option<&[f64]>) -> Economy {
        let t = tables();
        let (goods, recipes, techs) = (t.goods.len(), t.recipes.len(), t.techs.len());
        let cols = goods + recipes;
        let tix: BTreeMap<&str, usize> = t.techs.iter().enumerate().map(|(i, x)| (x.id.as_str(), i)).collect();
        let column: BTreeMap<&str, usize> = t
            .goods
            .iter()
            .map(|g| g.id.as_str())
            .chain(t.recipes.iter().map(|r| r.id.as_str()))
            .enumerate()
            .map(|(i, id)| (id, i))
            .collect();
        let requires: Vec<Vec<usize>> =
            t.techs.iter().map(|x| x.requires.iter().map(|u| tix[u.as_str()]).collect()).collect();
        let foraging = tix["foraging"];
        let mut need: Vec<Vec<usize>> =
            t.goods.iter().map(|g| g.needed.iter().map(|u| tix[u.as_str()]).collect()).collect();
        for r in &t.recipes {
            let (mut todo, mut seen) = (vec![tix[r.tech.as_str()]], vec![false; techs]);
            while let Some(u) = todo.pop() {
                if !seen[u] {
                    seen[u] = true;
                    todo.extend(&requires[u]);
                }
            }
            need.push((0..techs).filter(|&u| seen[u]).collect());
        }
        need.iter_mut().for_each(|n| n.retain(|&u| u != foraging));
        let mut opened = vec![Vec::new(); techs];
        for (i, g) in t.goods.iter().enumerate() {
            opened[tix[g.tech.as_str()]].push(i);
        }
        for (j, r) in t.recipes.iter().enumerate() {
            opened[tix[r.tech.as_str()]].push(goods + j);
        }
        // smiths with copper to hand try alloys before they have the tin
        opened[tix["bronze-working"]].extend([column["copper"], column["tin"]]);
        let worth: Vec<f64> = t
            .goods
            .iter()
            .map(|g| WORTH[g.value])
            .chain(t.recipes.iter().map(|r| WORTH[r.value] * 1.3))
            .collect();
        let fuel: Vec<usize> = t.fuels.iter().map(|f| column[f.as_str()]).collect();
        let inputs = t
            .recipes
            .iter()
            .map(|r| {
                r.inputs
                    .iter()
                    .map(|x| {
                        if x[0] == "FUEL" { fuel.clone() } else { x.iter().map(|y| column[y.as_str()]).collect() }
                    })
                    .collect()
            })
            .collect();
        let fields = Fields::new(bundle, magic);
        let rows = w.size;
        let (mut suit, mut price) = (vec![0.0f32; goods * rows], vec![0.0f32; goods * rows]);
        for (i, g) in t.goods.iter().enumerate() {
            for (l, (ok, grade)) in fields.graded(g).into_iter().enumerate() {
                if ok {
                    suit[i * rows + l] = 1.0;
                    price[i * rows + l] = GRADE_PRICE[grade];
                }
            }
        }
        Economy {
            seed,
            rate: scenario.economy.rate,
            species: scenario.species.len(),
            affinity: scenario.species.iter().map(|s| s.magic_affinity).collect(),
            magical: scenario.magic.enabled,
            goods,
            cols,
            techs,
            age: t.techs.iter().map(|x| x.age).collect(),
            requires,
            need,
            opened,
            worth_sum: worth.iter().sum(),
            worth,
            bulk: t.goods.iter().map(|g| g.bulk).chain(t.recipes.iter().map(|r| r.bulk)).collect(),
            perish: t.goods.iter().map(|g| g.perishable).chain(t.recipes.iter().map(|r| r.perishable)).collect(),
            arms_level: t.recipes.iter().map(|r| r.arms).collect(),
            inputs,
            fx: FX.iter().map(|e| t.techs.iter().map(|x| x.fx[e.0].as_f64().unwrap_or(0.0)).collect()).collect(),
            mineral: t.goods.iter().map(|g| g.path.starts_with("Minerals/")).collect(),
            woody: t
                .goods
                .iter()
                .map(|g| {
                    g.path.starts_with("Natural Resources/Wood") || g.path.starts_with("Natural Resources/Fuel/Firewood")
                })
                .collect(),
            suit,
            price,
            known: Vec::new(),
            since: Vec::new(),
            ferment: Vec::new(),
            wealth: Vec::new(),
            arms: Vec::new(),
            sup: Vec::new(),
            first: BTreeMap::new(),
            counts: BTreeMap::new(),
            lost: 0,
            year: 0,
            recent: Vec::new(),
            recent_year: -1,
            patron: BTreeMap::new(),
            realm_known: BTreeMap::new(),
            realm_inst: BTreeMap::new(),
        }
    }

    pub fn tech(&self, id: &str) -> Option<usize> {
        tables().techs.iter().position(|t| t.id == id)
    }

    /// The id of a technology by its number.
    pub fn tech_id(&self, t: usize) -> String {
        tables().techs[t].id.clone()
    }

    pub fn knows(&self, place: usize, id: &str) -> bool {
        self.tech(id).is_some_and(|t| self.known.get(place).is_some_and(|k| k[t]))
    }

    /// The columns' worth, in the order of `sup`.
    pub fn worth(&self) -> &[f64] {
        &self.worth
    }

    // ── each update ──
    #[allow(clippy::too_many_arguments)]
    pub fn step(&mut self, w: &World, year: i64, towns: &mut [Town], territory: &[Option<usize>],
                routes: &[Route], peoples: &Peoples, around: &Around) {
        self.year = year;
        if year % EVERY != 0 {
            return;
        }
        let all = towns.len();
        let ids: Vec<usize> = (0..all).filter(|&i| towns[i].abandoned < 0).collect();
        self.grow(w, towns, all);
        if ids.is_empty() {
            return;
        }
        let mut pos = vec![None; all];
        for (k, &i) in ids.iter().enumerate() {
            pos[i] = Some(k);
        }
        let rows: Vec<usize> = ids.iter().map(|&i| towns[i].row).collect();
        let sizes: Vec<f64> = ids.iter().map(|&i| towns[i].size).collect();
        self.hooked(&ids, &rows, peoples, around);
        let (share, grades) = self.hinterland(w, territory, &pos, ids.len(), around.cleared);
        let raw: Vec<f64> = share.iter().map(|&v| 1.0 - exp(-SAT_K * v)).collect();
        let links = self.links(routes, &pos, around.orders.hop);
        // what could be made, whatever is known: where the finding of technologies is decided
        let (potential, reach) = self.industry(&raw, &vec![true; ids.len() * self.cols], &links);
        self.discover(year, &ids, &sizes, &links, &potential, &reach, &around.orders);
        // what is made, with what is known
        let gate: Vec<bool> = ids
            .iter()
            .flat_map(|&i| {
                let known = &self.known[i];
                self.need.iter().map(move |n| n.iter().all(|&u| known[u]))
            })
            .collect();
        let (sup, acc) = self.industry(&raw, &gate, &links);
        self.wealth_step(w, &ids, &rows, &links, &sup, &acc, &grades, towns, &around.orders);
    }

    fn grow(&mut self, w: &World, towns: &[Town], n: usize) {
        let have = self.known.len();
        if n <= have {
            return;
        }
        self.known.resize(n, vec![false; self.techs]);
        self.since.resize(n, vec![0; self.techs]);
        self.ferment.resize(n, 0);
        self.wealth.resize(n, 0.5);
        self.arms.resize(n, 0.0);
        self.sup.resize(n, vec![0.0; self.cols]);
        // new places begin with what the nearest older living place knows
        let old: Vec<usize> = (0..have).filter(|&i| towns[i].abandoned < 0).collect();
        if old.is_empty() {
            return;
        }
        for i in have..n {
            let at = w.xyz[towns[i].row];
            let mut best = (f64::NEG_INFINITY, old[0]);
            for &j in &old {
                let p = w.xyz[towns[j].row];
                let d = p[0] * at[0] + p[1] * at[1] + p[2] * at[2];
                if d > best.0 {
                    best = (d, j);
                }
            }
            self.known[i] = self.known[best.1].clone();
            self.since[i] = self.since[best.1].clone();
        }
    }

    /// The technologies the simulation already has, from what each place's people have.
    fn hooked(&mut self, ids: &[usize], rows: &[usize], peoples: &Peoples, around: &Around) {
        let t = |id: &str| tables().techs.iter().position(|x| x.id == id).expect("a technology of the tables");
        let (farming, irrigation, spellcraft) = (t("farming"), t("irrigation"), t("spellcraft"));
        let (foraging, seafaring, delving) = (t("foraging"), t("seafaring"), t("delving"));
        let p = &peoples.people;
        let n = p.pop.len() / self.species;
        for (&i, &row) in ids.iter().zip(rows) {
            let at = |s: usize| s * n + row;
            let farms = (0..self.species).any(|s| p.pop[at(s)] > 0.0 && p.farming[at(s)] >= 0.3);
            let waters = (0..self.species).any(|s| p.tech[at(s)] > 0 && p.pop[at(s)] > 0.0);
            let spells = self.magical
                && around.magic.is_some_and(|m| {
                    m[row] >= 0.05 && (0..self.species).any(|s| self.affinity[s] >= 0.2 && p.pop[at(s)] > 0.0)
                });
            let known = &mut self.known[i];
            known[farming] = farms;
            known[irrigation] = farms && waters;
            known[spellcraft] = spells;
            known[foraging] = true;
            known[seafaring] |= around.ships.is_some_and(|l| l[row] >= 1);
            known[delving] |= around.miners.is_some_and(|m| (0..self.species).any(|s| m[at(s)]));
        }
    }

    // ── supply and access ──
    /// Each land row's place as far as prospectors go.
    fn prospect(&self, w: &World, owner: &[Option<usize>]) -> Vec<Option<usize>> {
        let mut far = owner.to_vec();
        for _ in 0..PROSPECT {
            let mut from = vec![usize::MAX; w.size];
            for e in w.edges.iter().filter(|e| !e.sea) {
                let (a, b) = (e.src as usize, e.dst as usize);
                if far[a].is_some() && far[b].is_none() && !w.drowned[b] {
                    from[b] = from[b].min(a); // the lowest-numbered claimant wins
                }
            }
            let claims: Vec<(usize, Option<usize>)> =
                (0..w.size).filter(|&b| from[b] != usize::MAX).map(|b| (b, far[from[b]])).collect();
            if claims.is_empty() {
                break;
            }
            for (b, owner) in claims {
                far[b] = owner;
            }
        }
        far
    }

    /// (places, goods): the share of each place's hinterland that can make each good, and the mean grade price there.
    fn hinterland(&self, w: &World, territory: &[Option<usize>], pos: &[Option<usize>], n: usize,
                  cleared: Option<&[f32]>) -> (Vec<f64>, Vec<f64>) {
        let (g, rows) = (self.goods, w.size);
        let owner: Vec<Option<usize>> =
            (0..rows).map(|l| territory[l].and_then(|i| pos[i]).filter(|_| !w.drowned[l])).collect();
        let (mut share, mut grades) = (vec![0.0; n * g], vec![1.0; n * g]);
        let mut total = vec![0.0; n];
        let (mut have, mut paid) = (vec![0.0; n * g], vec![0.0; n * g]);
        for l in 0..rows {
            let Some(k) = owner[l] else { continue };
            let area = w.area_km2[l];
            total[k] += area;
            for i in 0..g {
                // timber and firewood only from the woods still standing
                let stands = match cleared {
                    Some(c) if self.woody[i] => area * ((1.0f32 - c[l]) as f64),
                    _ => area,
                };
                have[k * g + i] += self.suit[i * rows + l] as f64 * stands;
                paid[k * g + i] += self.price[i * rows + l] as f64 * stands;
            }
        }
        // deposits are prospected beyond the fields a place works
        let far = self.prospect(w, &owner);
        let minerals: Vec<usize> = (0..g).filter(|&i| self.mineral[i]).collect();
        for k in 0..n {
            for &i in &minerals {
                (have[k * g + i], paid[k * g + i]) = (0.0, 0.0);
            }
        }
        for l in 0..rows {
            let Some(k) = far[l] else { continue };
            for &i in &minerals {
                have[k * g + i] += self.suit[i * rows + l] as f64 * w.area_km2[l];
                paid[k * g + i] += self.price[i * rows + l] as f64 * w.area_km2[l];
            }
        }
        for k in (0..n).filter(|&k| total[k] > 0.0) {
            for i in 0..g {
                let at = k * g + i;
                share[at] = (have[at] / total[k]).min(1.0);
                grades[at] = if have[at] > 0.0 { paid[at] / have[at].max(1e-12) } else { 1.0 };
            }
        }
        (share, grades)
    }

    fn links(&self, routes: &[Route], pos: &[Option<usize>], hop: Option<&[f64]>) -> Links {
        let mut out = Links { a: Vec::new(), b: Vec::new(), flow: Vec::new(), keep: Vec::new() };
        for (r, route) in routes.iter().enumerate() {
            let (Some(a), Some(b)) = (pos[route.a], pos[route.b]) else { continue };
            let mut cost = if route.cost.is_nan() { 1e4 } else { route.cost.min(1e4) };
            if let Some(hop) = hop {
                cost *= hop[r];
            }
            let haul = cost * if route.sea { SEA_HAUL } else { 1.0 };
            out.a.push(a);
            out.b.push(b);
            out.flow.push(route.flow);
            out.keep.extend((0..self.cols).map(|c| {
                route.flow * (exp(-haul * (BULK0 + self.bulk[c]) / HAUL_KM) * exp(-cost * self.perish[c] / SPOIL_KM))
            }));
        }
        out
    }

    fn relax(&self, sup: &[f64], links: &Links) -> Vec<f64> {
        let c = self.cols;
        let mut acc = sup.to_vec();
        if links.a.is_empty() {
            return acc;
        }
        for _ in 0..ROUNDS {
            let mut new = acc.clone();
            for r in 0..links.a.len() {
                let keep = &links.keep[r * c..][..c];
                for (to, from) in [(links.a[r], links.b[r]), (links.b[r], links.a[r])] {
                    for i in 0..c {
                        new[to * c + i] = new[to * c + i].max(keep[i] * acc[from * c + i]);
                    }
                }
            }
            acc = new;
        }
        acc
    }

    /// (supply, access) of all columns: raw goods gated by technology, recipes made from what is to hand.
    fn industry(&self, raw: &[f64], gate: &[bool], links: &Links) -> (Vec<f64>, Vec<f64>) {
        let (g, c) = (self.goods, self.cols);
        let n = raw.len() / g;
        let mut sup = vec![0.0; n * c];
        for k in 0..n {
            for i in 0..g {
                sup[k * c + i] = raw[k * g + i] * gate[k * c + i] as u8 as f64;
            }
        }
        let mut acc = self.relax(&sup, links);
        // (made things can be had by neighbours; again)
        for _ in 0..2 {
            for (j, specs) in self.inputs.iter().enumerate() {
                let col = g + j;
                for k in 0..n {
                    let (mut low, mut logs) = (f64::INFINITY, 0.0);
                    for cols in specs {
                        let a = cols.iter().map(|&i| acc[k * c + i]).fold(f64::NEG_INFINITY, f64::max);
                        low = low.min(a);
                        logs += log(a.max(1e-3));
                    }
                    let made = if low >= MIN_INPUT { exp(logs / specs.len() as f64) } else { 0.0 };
                    let made = made * gate[k * c + col] as u8 as f64;
                    sup[k * c + col] = made;
                    acc[k * c + col] = acc[k * c + col].max(made);
                }
            }
            acc = self.relax(&sup, links);
        }
        (sup, acc)
    }

    // ── knowledge ──
    /// Take away any technology whose prerequisites are not all known.
    fn close(&self, known: &mut [bool]) {
        loop {
            let bad: Vec<usize> =
                (0..self.techs).filter(|&t| known[t] && self.requires[t].iter().any(|&u| !known[u])).collect();
            if bad.is_empty() {
                break;
            }
            bad.into_iter().for_each(|t| known[t] = false);
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn discover(&mut self, year: i64, ids: &[usize], sizes: &[f64], links: &Links, potential: &[f64],
                reachable: &[f64], orders: &Orders) {
        let (t_n, n, c) = (self.techs, ids.len(), self.cols);
        let at = |t: usize, p: usize| t * n + p;
        let mut known = vec![false; t_n * n];
        let mut since = vec![0i32; t_n * n];
        for (p, &i) in ids.iter().enumerate() {
            let mut own = self.known[i].clone();
            self.close(&mut own);
            for t in 0..t_n {
                known[at(t, p)] = own[t];
                since[at(t, p)] = self.since[i][t];
            }
        }
        let managed: Vec<bool> = tables()
            .techs
            .iter()
            .map(|x| matches!(x.id.as_str(), "farming" | "irrigation" | "spellcraft" | "foraging"))
            .collect();
        let tix = |id: &str| tables().techs.iter().position(|x| x.id == id).expect("a technology of the tables");
        let gaps: Vec<(usize, usize, i64)> = GAPS.iter().map(|&(a, b, years)| (tix(a), tix(b), years)).collect();
        let mut cap = vec![0.0; t_n * n];
        let mut reach = vec![0.0; t_n * n];
        let mut local = vec![NO_INPUTS; t_n * n];
        let mut imported = vec![0.0; t_n * n];
        for t in 0..t_n {
            let age = self.age[t];
            let cols = &self.opened[t];
            for p in 0..n {
                cap[at(t, p)] = (sizes[p] / CAP_REF[age]).sqrt().clamp(0.0, 1.0);
                reach[at(t, p)] = pow(sizes[p] / (REACH_SHARE * CAP_REF[age]), REACH_POWER).clamp(0.0, 1.0);
                let mut total = NO_INPUTS;
                if !cols.is_empty() {
                    // any one of the goods it opens, abundant
                    local[at(t, p)] = cols.iter().map(|&i| potential[p * c + i]).fold(f64::NEG_INFINITY, f64::max);
                    total = cols.iter().map(|&i| reachable[p * c + i]).fold(f64::NEG_INFINITY, f64::max);
                }
                imported[at(t, p)] = (total - local[at(t, p)]).max(0.0);
            }
        }
        let mut traffic = vec![0.0; n];
        let mut other = vec![0.0; n];
        for r in 0..links.a.len() {
            traffic[links.a[r]] += links.flow[r];
            other[links.b[r]] += links.flow[r];
        }
        let regular: Vec<f64> = traffic.iter().zip(&other).map(|(a, b): (&f64, &f64)| (a + b).min(1.0)).collect();
        let in_ferment: Vec<bool> = ids.iter().map(|&i| self.ferment[i] as i64 > year).collect();
        let learning = effect_index("learning");
        let learn: Vec<f64> = (0..n)
            .map(|p| {
                let sum: f64 = (0..t_n).map(|t| self.fx[learning][t] * known[at(t, p)] as u8 as f64).sum();
                let v = 1.0 + 1.0 * (FX[learning].1 * (1.0 - exp(-sum / FX[learning].1)));
                orders.learn.map_or(v, |l| v * l[ids[p]])
            })
            .collect();
        let mut new_how = vec![0u8; t_n * n];
        let mut newly = vec![false; t_n * n];
        let mut ready_before: Vec<bool> = Vec::new();
        for step in 0..1 + CASCADES {
            // a technology can be learned only where every prerequisite is known
            let ready: Vec<bool> =
                (0..t_n * n).map(|i| self.requires[i / n].iter().all(|&u| known[at(u, i % n)])).collect();
            let mut eligible: Vec<bool> = (0..t_n * n)
                .map(|i| !known[i] && !managed[i / n] && (step == 0 || (ready[i] && !ready_before[i])))
                .collect();
            for &(tech, first, gap) in &gaps {
                for p in 0..n {
                    let waited = known[at(first, p)] && since[at(first, p)] as i64 + gap <= year;
                    eligible[at(tech, p)] &= waited;
                }
            }
            let boost: Vec<f64> = (0..n)
                .map(|p| (1.0 + (FERMENT_BOOST - 1.0) * in_ferment[p] as u8 as f64) * learn[p])
                .collect();
            let mut spread = vec![0.0; t_n * n];
            for (near, far) in [(&links.a, &links.b), (&links.b, &links.a)] {
                for r in 0..near.len() {
                    let (here, there) = (near[r], far[r]);
                    for t in 0..t_n {
                        spread[at(t, here)] += links.flow[r] * known[at(t, there)] as u8 as f64;
                    }
                }
            }
            let draws = Draws::new(self.seed, &format!("economy.learn{step}"), year, 0);
            let hows = Draws::new(self.seed, &format!("economy.how{step}"), year, 0);
            let mut got: Vec<(usize, u8)> = Vec::new();
            for i in 0..t_n * n {
                let (t, p) = (i / n, i % n);
                if !eligible[i] || !ready[i] {
                    continue;
                }
                let pace = PACE[self.age[t]];
                let carried = if spread[i] > 0.0 { pow(spread[i].min(1.0), SPREAD_POWER) } else { 0.0 };
                let ways = [
                    LOCAL * local[i] * cap[i] * boost[p] * pace,
                    LOCAL * TRADE * imported[i] * regular[p] * cap[i] * boost[p] * pace,
                    SPREAD * (1.0 - FRICTION) * carried * reach[i] * boost[p],
                    LOCAL * INSPIRE * cap[i] * boost[p] * pace,
                ];
                let chance = if step == 0 {
                    ways[0] + ways[1] + ways[2] + ways[3]
                } else if self.age[t] <= CASCADE_MAX_AGE {
                    CASCADE * (local[i] + imported[i]).min(1.0) * cap[i] * pace
                } else {
                    0.0
                };
                let id = t as u64 * BIG + ids[p] as u64;
                if draws.uniform(id) < (chance * self.rate).clamp(0.0, 1.0) {
                    let how = if step > 0 {
                        5
                    } else {
                        let mut sums = ways;
                        for k in 1..4 {
                            sums[k] += sums[k - 1];
                        }
                        let x = hows.uniform(id) * sums[3];
                        sums.iter().filter(|&&s| x >= s).count().min(3) as u8 + 1
                    };
                    got.push((i, how));
                }
            }
            if got.is_empty() {
                break;
            }
            ready_before = ready;
            for (i, how) in got {
                if !known[i] {
                    since[i] = year as i32;
                }
                known[i] = true;
                if !newly[i] {
                    new_how[i] = how;
                }
                newly[i] = true;
            }
        }
        // ferment: a place that learned something may begin to ferment
        let draws = Draws::new(self.seed, "economy.ferment", year, 0);
        for p in 0..n {
            if (0..t_n).any(|t| newly[at(t, p)]) && draws.uniform(ids[p] as u64) < FERMENT_P {
                self.ferment[ids[p]] = (year + FERMENT_YEARS) as i32;
            }
        }
        // loss: far too small, and nobody near knows
        let mut near = vec![false; t_n * n];
        for r in 0..links.a.len() {
            for t in 0..t_n {
                near[at(t, links.a[r])] |= known[at(t, links.b[r])];
                near[at(t, links.b[r])] |= known[at(t, links.a[r])];
            }
        }
        let draws = Draws::new(self.seed, "economy.lose", year, 0);
        let gone: Vec<usize> = (0..t_n * n)
            .filter(|&i| {
                let (t, p) = (i / n, i % n);
                known[i]
                    && !newly[i]
                    && sizes[p] < LOSS_BELOW * CAP_REF[self.age[t]]
                    && self.age[t] >= 2
                    && !managed[t]
                    && !near[i]
                    && draws.uniform(t as u64 * BIG + ids[p] as u64) < LOSS * self.rate
            })
            .collect();
        if !gone.is_empty() {
            let mut kept = known.clone();
            gone.iter().for_each(|&i| kept[i] = false);
            // what rests on a lost technology goes with it
            for p in 0..n {
                let mut own: Vec<bool> = (0..t_n).map(|t| kept[at(t, p)]).collect();
                self.close(&mut own);
                for t in 0..t_n {
                    kept[at(t, p)] = own[t];
                }
            }
            self.lost += known.iter().zip(&kept).filter(|(a, b)| **a && !**b).count() as u64;
            known = kept;
            newly.iter_mut().zip(&known).for_each(|(a, &b)| *a &= b);
        }
        // the ledger
        self.recent.clear();
        self.recent_year = year;
        for i in (0..t_n * n).filter(|&i| newly[i]) {
            let (t, place, how) = (i / n, ids[i % n], new_how[i] - 1);
            self.recent.push((t, place, how));
            let tech = &tables().techs[t].id;
            self.counts.entry(tech.clone()).or_insert([0; 5])[how as usize] += 1;
            self.first.entry(tech.clone()).or_insert(First { year, place, how });
        }
        for (p, &i) in ids.iter().enumerate() {
            for t in 0..t_n {
                self.known[i][t] = known[at(t, p)];
                self.since[i][t] = if known[at(t, p)] { since[at(t, p)] } else { 0 };
            }
        }
    }

    /// The realms' own firsts: for technologies new to a realm in this year's update, and for the institutions its
    /// capital learned. `owner`: each place's realm or -1.
    pub fn realm_firsts(&mut self, year: i64, owner: &[i64], capital: &dyn Fn(usize) -> Option<usize>)
        -> (Vec<RealmFirst>, Vec<RealmFirst>) {
        let (mut out, mut institutions) = (Vec::new(), Vec::new());
        if self.recent_year != year || self.recent.is_empty() {
            return (out, institutions);
        }
        let n = owner.len().min(self.known.len());
        let mut learned: BTreeMap<(usize, usize), (usize, u8)> = BTreeMap::new();
        for &(t, place, how) in &self.recent {
            if place < n && owner[place] >= 0 {
                let kept = learned.entry((owner[place] as usize, t)).or_insert((place, how));
                if place < kept.0 {
                    *kept = (place, how);
                }
            }
        }
        let mut towns: BTreeMap<usize, Vec<usize>> = BTreeMap::new();
        for i in 0..n {
            if owner[i] >= 0 {
                towns.entry(owner[i] as usize).or_default().push(i);
            }
        }
        let inst: Vec<bool> = tables().techs.iter().map(|t| INSTITUTIONS.contains(&t.id.as_str())).collect();
        for (r, own) in towns {
            let have: Vec<bool> = (0..self.techs).map(|t| own.iter().any(|&i| self.known[i][t])).collect();
            let seen = self.realm_known.get(&r);
            for t in 0..self.techs {
                if have[t] && seen.is_none_or(|s| !s[t]) {
                    if let Some(&(place, how)) = learned.get(&(r, t)) {
                        out.push((r, t, how, place));
                    }
                }
            }
            let all: Vec<bool> = match seen {
                None => have,
                Some(s) => s.iter().zip(have).map(|(&a, b)| a || b).collect(),
            };
            self.realm_known.insert(r, all);
            if let Some(cap) = capital(r).filter(|&c| c < n) {
                let at: Vec<bool> = (0..self.techs).map(|t| self.known[cap][t] && inst[t]).collect();
                let before = self.realm_inst.get(&r);
                for t in 0..self.techs {
                    if at[t] && before.is_none_or(|b| !b[t]) {
                        if let Some(&(_, _, how)) = self.recent.iter().find(|x| x.0 == t && x.1 == cap) {
                            institutions.push((r, t, how, cap));
                        }
                    }
                }
                let all: Vec<bool> = match before {
                    None => at,
                    Some(b) => b.iter().zip(at).map(|(&a, b)| a || b).collect(),
                };
                self.realm_inst.insert(r, all);
            }
        }
        (out, institutions)
    }

    // ── wealth ──
    #[allow(clippy::too_many_arguments)]
    fn wealth_step(&mut self, w: &World, ids: &[usize], rows: &[usize], links: &Links, sup: &[f64], acc: &[f64],
                   grades: &[f64], towns: &mut [Town], orders: &Orders) {
        let (n, g, c) = (ids.len(), self.goods, self.cols);
        let weight: Vec<f64> = (0..c)
            .map(|i| {
                let plenty = (0..n).filter(|&k| sup[k * c + i] >= 0.3).count() as f64 / n as f64;
                self.worth[i] * (0.3 + 0.7 * (1.0 - plenty).clamp(SCARCE_MIN, 1.0))
            })
            .collect();
        let mut commerce = vec![0.0; n];
        let mut other = vec![0.0; n];
        for r in 0..links.a.len() {
            let (a, b) = (links.a[r], links.b[r]);
            let diff: f64 =
                (0..c).map(|i| (sup[a * c + i] - sup[b * c + i]).abs() * self.worth[i]).sum::<f64>() / self.worth_sum;
            let term = links.flow[r] * (0.5 + COMPLEMENT * diff);
            commerce[a] += term;
            other[b] += term;
        }
        let mut raw = vec![0.0; n];
        for k in 0..n {
            let (i, row) = (ids[k], rows[k]);
            let made: f64 = (0..c)
                .map(|x| sup[k * c + x] * if x < g { grades[k * g + x] } else { 1.0 } * weight[x])
                .sum::<f64>()
                / self.worth_sum;
            let access: f64 = (0..c).map(|x| acc[k * c + x] * self.worth[x]).sum::<f64>() / self.worth_sum;
            let coast = w.coast[row] as u8 as f64;
            let mouth = (w.coast[row] && w.river_q[row] >= RIVER_MOUTH) as u8 as f64;
            let harbour = coast * self.fx_of(&self.known[i], "sea");
            let trading = 1.0 + 1.0 * self.fx_of(&self.known[i], "commerce") + 1.0 * harbour;
            raw[k] = 1.0 * made + 0.5 * access + 1.0 * 0.2 * (commerce[k] + other[k]) * trading + 0.15 * mouth
                + 0.05 * coast
                + 0.3 * harbour;
        }
        let mut sorted = raw.clone();
        sorted.sort_by(f64::total_cmp);
        let middle = ((sorted[(n - 1) / 2] + sorted[n / 2]) / 2.0).max(1e-9);
        let living: Vec<bool> = towns.iter().map(|t| t.abandoned < 0).collect();
        for k in 0..n {
            let i = ids[k];
            let mut wealth = raw[k] / (raw[k] + middle);
            if !self.patron.is_empty() {
                wealth = (wealth + self.patron.get(&i).copied().unwrap_or(0.0)).clamp(0.0, 1.0);
            }
            if let Some(more) = orders.wealth {
                wealth = (wealth + more[i]).clamp(0.0, 1.0);
            }
            // the best arms each place can make, and what drill, armour and siegecraft add
            let arms = (0..c - g).map(|j| sup[k * c + g + j] * self.arms_level[j]).fold(f64::NEG_INFINITY, f64::max);
            self.wealth[i] = wealth;
            self.arms[i] = arms + self.fx_of(&self.known[i], "arms");
            self.sup[i] = sup[k * c..][..c].iter().map(|&v| v as f32).collect();
        }
        for i in 0..self.wealth.len() {
            if !living[i] {
                self.wealth[i] = 0.5;
                self.arms[i] = 0.0;
                self.sup[i].fill(0.0);
                self.known[i].fill(false);
                self.since[i].fill(0);
            }
        }
        let health = self.effect("health");
        for (i, town) in towns.iter_mut().enumerate() {
            town.wealth = self.wealth[i];
            town.health = health[i];
        }
    }

    // ── effects of what is known ──
    fn fx_of(&self, known: &[bool], name: &str) -> f64 {
        let e = effect_index(name);
        let cap = FX[e].1;
        let sum: f64 = self.fx[e].iter().zip(known).map(|(v, &k)| v * k as u8 as f64).sum();
        cap * (1.0 - exp(-sum / cap))
    }

    /// Per place, the named effect of what it knows.
    pub fn effect(&self, name: &str) -> Vec<f64> {
        self.known.iter().map(|k| self.fx_of(k, name)).collect()
    }

    /// (rows) the effect of the place whose hinterland each row is (0 where none).
    pub fn row_effect(&self, name: &str, territory: &[Option<usize>]) -> Vec<f64> {
        let effect = self.effect(name);
        territory.iter().map(|t| t.and_then(|i| effect.get(i).copied()).unwrap_or(0.0)).collect()
    }

    /// The year's conditions as the arts of each hinterland change them.
    pub fn apply(&self, conditions: &mut Conditions, territory: &[Option<usize>], orders: &Orders) {
        if self.known.is_empty() || !territory.iter().any(Option::is_some) {
            return;
        }
        let farm = self.row_effect("farm", territory);
        let health = self.row_effect("health", territory);
        for l in 0..territory.len() {
            conditions.farm_factor[l] *= 1.0 + 0.6 * farm[l];
            if let Some(more) = orders.farm {
                let plus = territory[l].and_then(|i| more.get(i)).map_or(0.0, |&v| v - 1.0);
                conditions.farm_factor[l] *= 1.0 + plus;
            }
            conditions.wild_factor[l] *= 1.0 + 0.15 * farm[l];
            conditions.death[l] *= 1.0 - 0.6 * health[l];
        }
    }

    // ── read by others ──
    /// 0 to 1: how different what two places make is, by worth.
    pub fn complement(&self, a: usize, b: usize) -> f64 {
        if a >= self.sup.len() || b >= self.sup.len() {
            return 0.0;
        }
        let d: f64 = (0..self.cols)
            .map(|i| (self.sup[a][i] - self.sup[b][i]).abs() as f64 * self.worth[i])
            .sum::<f64>()
            / self.worth_sum;
        (COMPLEMENT * d).clamp(0.0, 1.0)
    }

    /// (0 to 1, the good): how much of worth `theirs` makes and `mine` does not, and the dearest such good.
    pub fn covets(&self, mine: usize, theirs: usize) -> (f64, Option<&'static str>) {
        if mine >= self.sup.len() || theirs >= self.sup.len() {
            return (0.0, None);
        }
        let want: Vec<f64> = (0..self.cols)
            .map(|i| (self.sup[theirs][i] - self.sup[mine][i]).max(0.0) as f64 * self.worth[i])
            .collect();
        let total = want.iter().sum::<f64>() / self.worth_sum;
        let best = (0..self.cols).fold(0, |b, i| if want[i] > want[b] { i } else { b });
        let t = tables();
        let name = if best < self.goods { &t.goods[best].id } else { &t.recipes[best - self.goods].id };
        ((COMPLEMENT * total).clamp(0.0, 1.0), (want[best] > 0.05).then_some(name.as_str()))
    }

    pub fn place_wealth(&self, i: usize) -> f64 {
        self.wealth.get(i).copied().unwrap_or(0.5)
    }

    pub fn place_arms(&self, i: usize) -> f64 {
        self.arms.get(i).copied().unwrap_or(0.0)
    }

    pub fn how_name(how: u8) -> &'static str {
        HOWS[how as usize]
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(First { year, place, how });
crate::snap_struct!(Links { a, b, flow, keep });
crate::snap_part!(Economy { save: seed, rate, species, affinity, magical, goods, cols, techs, age, requires, need, opened, worth, worth_sum, bulk, perish, arms_level, inputs, fx, mineral, woody, known, since, ferment, wealth, arms, sup, first, counts, lost, year, recent, recent_year, patron, realm_known, realm_inst; part: ; opt: ; land: ; keep: suit, price; skip: });
