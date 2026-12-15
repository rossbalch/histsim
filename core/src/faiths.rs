//! Faiths: founded by prophets in hard or wondrous times, carried along trade routes and by rulers, splitting far
//! from home and dying when no town holds them (legacy/python/histsim/sim/faiths.py).

use std::collections::BTreeMap;

use serde_json::json;

use crate::annals::{Annals, Record};
use crate::maths::acos;
use crate::names::Namer;
use crate::rng::Draws;
use crate::settlements::Town;
use crate::trade::Route;
use crate::world::World;

const FOUND_SIZE: f64 = 800.0;
const FOUND_RATE: f64 = 6.0e-5;
const HARD_GAIN: f64 = 60.0;
const HARD_YEARS: i64 = 30;
const WONDER_GAIN: f64 = 4.0;
const YOUNG_YEARS: f64 = 300.0;
const SPREAD: f64 = 0.06;
const RULE: f64 = 0.05;
const SPLIT_MIN: usize = 6;
const SPLIT_KM: f64 = 1200.0;
const SPLIT_RATE: f64 = 0.01;
const ZEAL: (f64, f64) = (0.5, 1.5);
use crate::maths::EARTH_KM;

/// What a faith worships, by the kind of shock or wonder that gave rise to it, then by the land.
fn worship(kind: &str) -> &'static [&'static str] {
    match kind {
        "eruption" => &["fire", "mountain", "ash"],
        "curse_winter" => &["snow", "moon", "ice"],
        "wild_surge" => &["star", "sky", "fire"],
        "plague" => &["blood", "bone", "night"],
        "drought" => &["rain", "cloud", "water"],
        "war" => &["sun", "fire", "blood"],
        "wonder" => &["star", "sky", "moon"],
        "sea" => &["sea", "moon", "wind"],
        _ => &["sun", "earth", "sky", "moon", "star", "river", "tree"],
    }
}

#[derive(Debug, Clone, Default)]
pub struct Faith {
    pub name: String,
    pub worships: String,
    pub founded: i64,
    /// the town where it began, and that town's row
    pub origin: usize,
    pub row: usize,
    pub prophet: String,
    pub prophet_meaning: String,
    pub species: usize,
    pub parent: Option<usize>,
    pub zeal: f64,
    pub ended: Option<i64>,
    pub towns: usize,
    pub peak: usize,
    pub language: String,
}

/// A blow a town took lately: what could give rise to a faith.
#[derive(Debug, Clone)]
pub struct Hardship {
    pub year: i64,
    /// its record in the annals, and the event behind it
    pub annal: Option<usize>,
    pub event: Option<usize>,
    pub kind: String,
    /// share of the town it emptied
    pub share: f64,
}

/// What the realms see at one of their turns, as far as faiths ask.
pub struct Turn<'a> {
    pub every: i64,
    pub rate: f64,
    pub towns: &'a [Town],
    pub routes: &'a [Route],
    /// each place's realm or -1
    pub owner: &'a [i64],
    /// per realm: its faith or -1, and its ruler's zeal where it has a ruler
    pub realms: &'a [(i64, Option<f64>)],
    pub hard: &'a BTreeMap<usize, Hardship>,
    /// (rows) strength of magic, where magic is on
    pub magic: Option<&'a [f64]>,
}

pub struct Faiths {
    seed: i64,
    pub enabled: bool,
    pub faiths: Vec<Faith>,
    /// per place: its faith or -1, and the year it took it up
    pub held: Vec<i32>,
    pub since: Vec<i32>,
}

fn km(w: &World, from: usize, to: usize) -> f64 {
    let (a, b) = (w.xyz[from], w.xyz[to]);
    EARTH_KM * acos((a[0] * b[0] + a[1] * b[1] + a[2] * b[2]).clamp(-1.0, 1.0))
}

fn living(town: &Town) -> bool {
    town.abandoned < 0
}

impl Faiths {
    pub fn new(seed: i64, enabled: bool) -> Faiths {
        Faiths { seed, enabled, faiths: Vec::new(), held: Vec::new(), since: Vec::new() }
    }

    pub fn grow(&mut self, n: usize) {
        if n > self.held.len() {
            self.held.resize(n, -1);
            self.since.resize(n, 0);
        }
    }

    // ── a turn ──
    pub fn turn(&mut self, w: &World, year: i64, ctx: &Turn, namer: &dyn Namer, annals: &mut Annals) {
        if !self.enabled {
            return;
        }
        self.grow(ctx.towns.len());
        for (i, town) in ctx.towns.iter().enumerate() {
            if !living(town) {
                self.held[i] = -1;
            }
        }
        self.arise(w, year, ctx, namer, annals);
        self.spread(year, ctx);
        self.split(w, year, ctx, namer, annals);
        self.count(year, annals);
    }

    fn arise(&mut self, w: &World, year: i64, ctx: &Turn, namer: &dyn Namer, annals: &mut Annals) {
        let ids: Vec<usize> = (0..ctx.towns.len())
            .filter(|&i| living(&ctx.towns[i]) && ctx.towns[i].size >= FOUND_SIZE)
            .collect();
        // the chances are all worked out before any faith is founded
        let hazards: Vec<(usize, f64, f64, f64)> = ids
            .iter()
            .map(|&i| {
                let town = &ctx.towns[i];
                let hard = ctx.hard.get(&i).filter(|h| year - h.year <= HARD_YEARS).map_or(0.0, |h| h.share);
                let wonder = ctx.magic.map_or(0.0, |m| m[town.row]);
                let held = self.held[i];
                let young = if held >= 0 {
                    ((year - self.faiths[held as usize].founded) as f64 / YOUNG_YEARS).min(1.0)
                } else {
                    1.0
                };
                let hazard = FOUND_RATE * ctx.rate * (1.0 + HARD_GAIN * hard) * (1.0 + WONDER_GAIN * wonder)
                    * (town.size / FOUND_SIZE).sqrt() * young * ctx.every as f64;
                (i, hazard, hard, wonder)
            })
            .collect();
        let draws = Draws::new(self.seed, "faiths.arise", year, 0);
        for (i, hazard, hard, wonder) in hazards {
            if draws.uniform(i as u64) < hazard {
                let why = ctx.hard.get(&i).filter(|_| hard > 0.0);
                self.found(w, year, i, ctx, why, wonder, false, None, namer, annals);
            }
        }
    }

    /// A prophet at `town` founds a faith, which the town takes up. Returns its number.
    #[allow(clippy::too_many_arguments)]
    pub fn found(&mut self, w: &World, year: i64, town: usize, ctx: &Turn, why: Option<&Hardship>, wonder: f64,
                 forced: bool, parent: Option<usize>, namer: &dyn Namer, annals: &mut Annals) -> usize {
        let place = &ctx.towns[town];
        let (row, species) = (place.row, place.species);
        let species = species as usize;
        let language = namer.language(species, row);
        let id = self.faiths.len();
        let draws = Draws::new(self.seed, "faiths.found", year, 0);
        let u: [f64; 4] = std::array::from_fn(|k| draws.uniform((id * 8 + k) as u64));
        let (kind, worships) = match parent {
            Some(p) => ("split".to_string(), self.faiths[p].worships.clone()),
            None => {
                let kind = match why {
                    Some(h) => h.kind.clone(),
                    None if wonder >= 0.3 => "wonder".to_string(),
                    None if w.coast[row] && u[0] < 0.4 => "sea".to_string(),
                    None => "land".to_string(),
                };
                let choices = worship(&kind);
                let worships = choices[(u[1] * choices.len() as f64) as usize].to_string();
                (kind, worships)
            }
        };
        let taken = |name: &str, faiths: &[Faith]| faiths.iter().any(|f| f.name == name);
        let mut name = namer.short(language, &worships);
        for extra in ["new", "good", "white", "old", "big"] {
            if !taken(&name, &self.faiths) {
                break;
            }
            name = namer.compose(language, extra, &worships);
        }
        let mut n = 2;
        while taken(&name, &self.faiths) {
            name = format!("{} {n}", namer.short(language, &worships));
            n += 1;
        }
        let (prophet, gloss) = namer.person(language, "faiths.prophet", year, id as u64);
        let zeal = ZEAL.0 + (ZEAL.1 - ZEAL.0) * u[2];
        let old = self.held[town];
        self.faiths.push(Faith {
            name,
            worships: worships.clone(),
            founded: year,
            origin: town,
            row,
            prophet: prophet.clone(),
            prophet_meaning: gloss,
            species,
            parent,
            zeal: (zeal * 1000.0).round_ties_even() / 1000.0,
            ended: None,
            towns: 1,
            peak: 1,
            language: namer.language_name(language),
        });
        (self.held[town], self.since[town]) = (id as i32, year as i32);
        let mut figures = json!({"prophet": prophet, "worships": worships,
            "why": if forced { "forced" } else { kind.as_str() },
            "replaced": (old >= 0).then_some(old)});
        if let Some(p) = parent {
            figures["parent"] = json!(p);
        }
        let mut faiths = vec![id];
        faiths.extend(parent);
        if old >= 0 && Some(old as usize) != parent {
            faiths.push(old as usize);
        }
        annals.add(Record {
            year,
            kind: if parent.is_some() { "faith_split" } else { "faith_founded" },
            faiths,
            settlements: vec![town],
            realms: ctx.owner.get(town).filter(|&&r| r >= 0).map(|&r| r as usize).into_iter().collect(),
            figures,
            causes: why.and_then(|h| h.annal).into_iter().collect(),
            events: why.and_then(|h| h.event).into_iter().collect(),
            why: vec![if forced { "forced".to_string() } else { kind }],
            ..Record::default()
        });
        id
    }

    fn spread(&mut self, year: i64, ctx: &Turn) {
        let mut new = self.held.clone();
        let every = ctx.every as f64;
        let differ: Vec<usize> =
            (0..ctx.routes.len()).filter(|&k| self.held[ctx.routes[k].a] != self.held[ctx.routes[k].b]).collect();
        let draws = Draws::new(self.seed, "faiths.spread", year, 0);
        for k in differ {
            let route = &ctx.routes[k];
            let mut draw = draws.uniform(k as u64);
            // one draw per route: the low part carries a's faith to b, the next part b's to a
            for (src, dst) in [(route.a, route.b), (route.b, route.a)] {
                let f = self.held[src];
                if f < 0 {
                    continue;
                }
                let mut p = SPREAD * route.flow * self.faiths[f as usize].zeal * every / 5.0;
                if self.held[dst] >= 0 {
                    p *= 0.5;
                }
                if ctx.owner.get(dst).is_some_and(|&r| r >= 0 && ctx.realms[r as usize].0 == f as i64) {
                    p *= 2.0;
                }
                if draw < p {
                    if new[dst] == self.held[dst] {
                        new[dst] = f; // (a town takes up one new faith a turn)
                    }
                    break;
                }
                draw -= p;
            }
        }
        // by rule
        let draws = Draws::new(self.seed, "faiths.rule", year, 0);
        for i in 0..self.held.len() {
            let Some(&r) = ctx.owner.get(i).filter(|&&r| r >= 0) else { continue };
            let (faith, zeal) = ctx.realms[r as usize];
            if faith < 0 || self.held[i] as i64 == faith || self.faiths[faith as usize].ended.is_some() {
                continue;
            }
            let chance = RULE * (0.5 + zeal.unwrap_or(0.5)) * self.faiths[faith as usize].zeal * every / 5.0;
            if draws.uniform(i as u64) < chance {
                new[i] = faith as i32;
            }
        }
        for (i, f) in new.iter_mut().enumerate() {
            if ctx.towns.get(i).is_some_and(|t| !living(t)) {
                *f = -1;
            }
            if *f != self.held[i] {
                self.since[i] = year as i32;
            }
        }
        self.held = new;
    }

    fn split(&mut self, w: &World, year: i64, ctx: &Turn, namer: &dyn Namer, annals: &mut Annals) {
        let holding: Vec<usize> = (0..self.held.len()).filter(|&i| self.held[i] >= 0).collect();
        let mut present: Vec<i32> = holding.iter().map(|&i| self.held[i]).collect();
        present.sort_unstable();
        present.dedup();
        let draws = Draws::new(self.seed, "faiths.split", year, 0);
        for f in present {
            let towns: Vec<usize> = holding.iter().copied().filter(|&i| self.held[i] == f).collect();
            if towns.len() < SPLIT_MIN {
                continue;
            }
            let origin = self.faiths[f as usize].row;
            let far: Vec<usize> =
                towns.iter().copied().filter(|&i| km(w, origin, ctx.towns[i].row) > SPLIT_KM).collect();
            if far.is_empty() {
                continue;
            }
            let chance = SPLIT_RATE * ctx.rate * far.len() as f64 / towns.len() as f64 * ctx.every as f64;
            if !(draws.uniform(f as u64) < chance) {
                continue;
            }
            // the biggest of the far towns
            let centre = far
                .iter()
                .copied()
                .fold(far[0], |best, i| if ctx.towns[i].size > ctx.towns[best].size { i } else { best });
            let new = self.found(w, year, centre, ctx, None, 0.0, false, Some(f as usize), namer, annals);
            let crow = ctx.towns[centre].row;
            for &i in &far {
                if km(w, crow, ctx.towns[i].row) < km(w, origin, ctx.towns[i].row) {
                    (self.held[i], self.since[i]) = (new as i32, year as i32);
                }
            }
        }
    }

    fn count(&mut self, year: i64, annals: &mut Annals) {
        let mut counts = vec![0usize; self.faiths.len()];
        for &f in self.held.iter().filter(|&&f| f >= 0) {
            counts[f as usize] += 1;
        }
        for (id, f) in self.faiths.iter_mut().enumerate() {
            if f.ended.is_some() {
                continue;
            }
            f.towns = counts[id];
            f.peak = f.peak.max(f.towns);
            if f.towns == 0 {
                f.ended = Some(year);
                annals.add(Record {
                    year,
                    kind: "faith_died",
                    faiths: vec![id],
                    figures: json!({"peak": f.peak, "years": year - f.founded}),
                    ..Record::default()
                });
            }
        }
    }
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Faith { name, worships, founded, origin, row, prophet, prophet_meaning, species, parent, zeal, ended, towns, peak, language });
crate::snap_struct!(Hardship { year, annal, event, kind, share });
crate::snap_struct!(Faiths { seed, enabled, faiths, held, since });
