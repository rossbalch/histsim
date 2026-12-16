//! Realms and their rulers: founded round great towns, joined by their neighbours, at war with each other, strained
//! by hard times, split by risings and falling (legacy/python/histsim/sim/realms.py, where the rules are told).
//!
//! What politics adds is in politics.rs; what the characters add (named heirs, coups, defections) is here and in
//! characters.rs.

use std::collections::{BTreeMap, BTreeSet, HashSet};

use serde_json::{json, Map, Value};

use crate::annals::{Annals, Record};
use crate::faiths::{Faiths, Hardship, Turn};
use crate::maths::{acos, exp, pow};
use crate::names::Namer;
use crate::characters::{Characters, Minds, Person};
use crate::peoples::{Conditions, Peoples};
use crate::politics::{Order, CLAIM, MARRIED_WAR, MOTIVE_EXTRA, UNION_MERGE, UNION_MIGHT, WAR_MOD_MAX};
use crate::rng::Draws;
use crate::settlements::{Cause, Settlements};
use crate::trade::Route;
use crate::world::World;

pub const EVERY: i64 = 5;
// Confederacies of herders (mechanisms.confederacies). Mean life from Barfield (steppe empires mostly 51 to 95 years, one
// frontier, Medium confidence: decisions-and-targets.md); the rest are design guesses [DA].
/// a hub founds a realm at this share of the size a farming town needs
const HERD_SIZE: f64 = 0.1;
/// years a confederacy lasts on average: gated (enhanced) and not gated (fantastical)
const CONFED_LIFE: f64 = 73.0;
const CONFED_LIFE_FREE: f64 = 150.0;
/// years before a hub whose confederacy fell may found another
const CONFED_REST: i64 = 40;
const FOUND_SIZE: f64 = 2500.0;
pub const FOUND_FARMING: f64 = 0.3;
const LONE_SIZE: f64 = 1.0;
const FOUND_RATE: f64 = 0.004;
const JOIN: f64 = 0.015;
const HOLD_KM: f64 = 700.0;
const JOIN_WEIGHT: f64 = 3.0;
const SUBDUE: f64 = 0.02;
const LIKE_SPECIES: f64 = 0.35;
const LIKE_FAMILY: f64 = 0.6;
const LIKE_TONGUE: f64 = 0.85;
const LIKE_FAITH: f64 = 0.7;
pub(crate) const LEVY: f64 = 0.02;
const SKILL_RULE: f64 = 0.05;
const FEUD: f64 = -0.6;
const FEUD_WAR: f64 = 1.2;
const ALLY: f64 = 0.5;
const ALLY_WAR: f64 = 0.25;
const HEIR_CONTEST: f64 = 0.08;
const SKILL_WAR: f64 = 0.08;
const SUCCESSION_CRISIS: [(&str, f64); 3] = [("elected", 0.06), ("strongest", 0.3), ("chosen", 0.1)];
const REACH_KM: f64 = 900.0;
const TECH_WAR: f64 = 0.15;
const ARMS_WAR: f64 = 0.5;
const WEALTH_WAR: f64 = 0.3;
const MARTIAL: f64 = 0.5;
const MAGIC_WAR: f64 = 0.5;
const UNREST_WEAKENS: f64 = 0.5;
const WAR_RATE: f64 = 0.0015;
const PLUNDER: f64 = 2.0;
const COVET: f64 = 2.0;
const ARMED: f64 = 0.5;
const WAR_MIN_RATIO: f64 = 0.5;
const DEFENCE: f64 = 1.3;
const BATTLE_POWER: f64 = 1.5;
const FIELD_SHARE: f64 = 0.5;
const DEAD_LOSER: f64 = 0.22;
const DEAD_WINNER: f64 = 0.08;
const CIVIL_DEATH: f64 = 0.01;
const RAVAGE: f64 = 0.3;
const SACK: f64 = 0.35;
const SACK_LOSS: (f64, f64) = (0.3, 0.6);
const SACK_KILLED: f64 = 0.35;
const RAZE: f64 = 0.25;
const RAZE_MAX: f64 = 6000.0;
const PEACE: f64 = 0.25;
const PEACE_TURN: f64 = 0.1;
const PEACE_LOST: f64 = 0.15;
const RULER_FALLS: f64 = 0.12;
const HEIR: f64 = 0.88;
const HEIR_OLD: f64 = 0.6;
const ADULT: f64 = 0.27;
const SPAN: (f64, f64) = (0.5, 1.15);
const ACCESSION: (f64, f64) = (0.3, 0.5);
const OLD: f64 = 0.85;
const PLAGUE_RULER: f64 = 0.8;
const WOODLAND: f64 = 0.5;
const FELLED_AT: f64 = 0.4;
const FELLED_MOTIVE: f64 = 2.0;
const SKILL_EFFECT: f64 = 0.25;
const UNREST_YEARS: f64 = 40.0;
const CRISIS: f64 = 0.35;
const REGENCY: f64 = 0.15;
const LOST_BATTLE: f64 = 0.06;
const LOST_TOWN: f64 = 0.05;
const LOST_CAPITAL: f64 = 0.4;
const SHOCK_UNREST: f64 = 2.0;
const SPAN_TOWNS: f64 = 80.0;
const SPAN_STRAIN: f64 = 0.03;
const SPAN_POWER: f64 = 1.5;
const ABLE_CALM: f64 = 0.3;
const GLORY: f64 = 0.03;
const FALL_AT: f64 = 1.0;
const DECLINE: f64 = 0.15;
const YOUNG_STRAIN: f64 = 0.3;
const YOUNG_YEARS: f64 = 50.0;
const COHESION_YEARS: f64 = 250.0;
const COUP_AT: f64 = 0.7;
const COUP: f64 = 0.1;
const COUP_ABLE: f64 = 0.3;
const LOYAL_BASE: f64 = 0.85;
const LOYAL_KM: f64 = 0.25;
const LOYAL_SPECIES: f64 = 0.25;
const LOYAL_TONGUE: f64 = 0.1;
const LOYAL_FAMILY: f64 = 0.2;
const LOYAL_FAITH: f64 = 0.2;
const LOYAL_UNREST: f64 = 0.3;
const LOYAL_JUST: f64 = 0.1;
const LOYAL_YEARS: f64 = 600.0;
const LOYAL_MOVE: f64 = 0.25;
const RISE_AT: f64 = 0.3;
const RISE: f64 = 0.25;
const RISE_ODDS: f64 = 2.0;
const GRACE: i64 = 10;
const CONQUERED_YEARS: i64 = 100;
const FLEE: f64 = 0.5;
const STRIKE_MIN: f64 = 0.03;
const NOTE_MIN: f64 = 0.12;
const DESERT_FROM: f64 = 0.3;
const DESERT: f64 = 0.8;
const DESERT_SIZE: f64 = 1500.0;
const RULE_CONTACT: f64 = 0.3;
const FAITH_CONTACT: f64 = 0.1;
const REALM_HEADS: [&str; 10] = ["big", "old", "white", "red", "black", "good", "long", "new", "green", "round"];
const REALM_MORE: [&str; 16] = ["sun", "moon", "star", "river", "mountain", "salt", "ice", "rain", "stone", "wind",
                                "night", "day", "far", "dry", "cold", "warm"];
const REALM_NOUNS: [&str; 8] = ["home", "field", "earth", "valley", "hill", "sea", "shore", "island"];
const EMPIRE_TOWNS: usize = 25;
use crate::maths::EARTH_KM;
/// as settlements.py
const ABANDON: f64 = crate::settlements::ABANDON;
/// the most a war's motive can be, less the other's unrest: edge, species, faith, lost lands
const MOTIVE_MOST: f64 = 1.0 + 0.5 * 3.0 + 0.6 + 1.4 + 0.8 + 2.0 + 2.0 + 0.5 + 4.0;

/// What the realms need to know of a species.
#[derive(Clone, Copy)]
pub struct Folk {
    pub warlike: f64,
    pub found_size: f64,
    pub found_farming: f64,
    pub unity: f64,
    pub span: f64,
    pub lifespan: f64,
    pub affinity: f64,
}

#[derive(Debug, Clone)]
pub struct Realm {
    pub name: String,
    pub meaning: String,
    pub species: usize,
    pub lang_id: i64,
    pub language: Option<String>,
    pub capital: usize,
    pub first_capital: usize,
    pub founded: i64,
    pub ended: Option<i64>,
    pub end: Option<String>,
    pub parent: Option<usize>,
    pub ruler: Option<usize>,
    pub rulers: Vec<usize>,
    pub faith: i64,
    pub unrest: f64,
    /// (annal, amount, year)
    pub strains: Vec<(usize, f64, i64)>,
    pub renewed: i64,
    pub peak_towns: usize,
    pub peak_people: f64,
    pub peak_year: i64,
    pub towns: usize,
    pub people: f64,
    pub share: f64,
    pub wars: Vec<usize>,
    pub titles: Vec<(i64, String)>,
    /// regime, stance and money (empty without politics)
    pub order: Order,
    /// a personal union
    pub union: Option<Union>,
    /// a loose confederacy of herders round one hub (mechanisms.confederacies)
    pub confed: bool,
}

/// What a character brings to a throne they take.
struct Pretender {
    name: String,
    meaning: String,
    born: i64,
    death_age: f64,
    traits: [f64; 6],
}

impl Pretender {
    fn of(p: &Person) -> Pretender {
        let [might, _, ambition, mercy, zeal, _, charm, wisdom] = p.attrs.map(|a| (a - 1) as f64 / 9.0);
        Pretender {
            name: p.name.clone(),
            meaning: p.meaning.clone(),
            born: p.born,
            death_age: p.death_age,
            traits: [might, ambition, charm, zeal, 1.0 - mercy, wisdom].map(|x| round_to(x, 3)),
        }
    }
}

/// How much a trait of an heir invites a challenge to the accession.
fn heir_trait(t: &str) -> f64 {
    match t {
        "idle" => 1.0,
        "craven" => 0.8,
        "frail" => 0.5,
        "rash" => 0.4,
        "cruel" | "deceitful" => 0.3,
        "diligent" => -0.5,
        "brave" | "honest" => -0.3,
        "patient" => -0.2,
        _ => 0.0,
    }
}

/// One ruler on two thrones.
#[derive(Debug, Clone)]
pub struct Union {
    pub with: usize,
    pub since: i64,
    pub senior: bool,
    pub annal: Option<usize>,
}

#[derive(Debug, Clone, Default)]
pub struct Deeds {
    pub won: i64,
    pub lost: i64,
    pub sacked: i64,
    pub razed: i64,
    pub crushed: i64,
    pub wars: i64,
    pub joined: i64,
    pub capital_lost: i64,
    pub converted: i64,
}

#[derive(Debug, Clone)]
pub struct Ruler {
    pub name: String,
    pub meaning: String,
    pub number: usize,
    pub realm: usize,
    pub house: String,
    pub born: i64,
    pub crowned: i64,
    pub died: Option<i64>,
    pub end: Option<String>,
    pub reign_end: Option<i64>,
    pub how: String,
    /// martial, ambition, justice, zeal, cruelty, ability
    pub traits: [f64; 6],
    pub death_age: f64,
    pub deeds: Deeds,
    pub epithet: Option<String>,
    pub species: usize,
    /// learned by practice: (rule, war)
    pub skill: (f64, f64),
    /// the same person on another throne
    pub twin: Option<usize>,
}

const MARTIAL_T: usize = 0;
const AMBITION_T: usize = 1;
const JUSTICE_T: usize = 2;
const ZEAL_T: usize = 3;
const CRUELTY_T: usize = 4;
const ABILITY_T: usize = 5;

impl Ruler {
    fn martial(&self) -> f64 {
        (self.traits[MARTIAL_T] + SKILL_EFFECT * self.skill.1).min(1.0)
    }

    fn ability(&self) -> f64 {
        (self.traits[ABILITY_T] + SKILL_EFFECT * self.skill.0).min(1.0)
    }
}

#[derive(Debug, Clone)]
pub struct War {
    pub a: usize,
    pub b: usize,
    pub began: i64,
    pub ended: Option<i64>,
    pub annal: usize,
    pub turns: i64,
    pub won: i64,
    pub lost: i64,
    pub taken: Vec<usize>,
    pub dead: f64,
    pub outcome: Option<String>,
    pub why: Vec<String>,
    /// who has hired swords for it
    pub hired: Vec<usize>,
}

/// Deaths and ravaged fields still to be put into the land's conditions.
#[derive(Debug, Clone)]
pub struct Pending {
    pub when: i64,
    pub rows: Vec<usize>,
    pub share: f64,
    pub ravage: f64,
    pub until: i64,
}

/// A blow gathered for a town: what share of it is left, and the worst of what did it.
#[derive(Debug, Clone)]
pub struct Blow {
    pub kept: f64,
    pub event: i64,
    pub worst: f64,
    pub kind: String,
}

/// Where a running event reaches (for telling which event dealt a town its blow).
pub struct Reach {
    pub event: usize,
    pub kind: String,
    /// (ascending)
    pub rows: Vec<usize>,
    pub weight: Vec<f64>,
    /// a plague: the rows it has reached
    pub path: HashSet<usize>,
    /// a great eruption: its cold reaches everywhere
    pub everywhere: bool,
}

/// A place's name as it was first given.
#[derive(Clone)]
pub struct Naming {
    pub year: i64,
    pub name: String,
    pub meaning: Value,
    pub language: Value,
}

/// What the economy knows of the places.
pub trait Coin {
    fn arms(&self) -> &[f64];
    fn wealth(&self) -> &[f64];
    fn covets(&self, mine: usize, theirs: usize) -> (f64, Option<String>);
    /// whether a place knows a technology
    fn knows(&self, place: usize, tech: &str) -> bool;
}

impl Coin for crate::economy::Economy {
    fn arms(&self) -> &[f64] {
        &self.arms
    }

    fn wealth(&self) -> &[f64] {
        &self.wealth
    }

    fn covets(&self, mine: usize, theirs: usize) -> (f64, Option<String>) {
        let (want, good) = crate::economy::Economy::covets(self, mine, theirs);
        (want, good.map(str::to_string))
    }

    fn knows(&self, place: usize, tech: &str) -> bool {
        crate::economy::Economy::knows(self, place, tech)
    }
}

/// The woods as far as they are a cause of war.
pub struct Felled<'a> {
    /// per species
    pub need: &'a [f64],
    pub wooded: &'a [bool],
    pub cleared: &'a [f32],
    /// (the realm's people, the woodland people) → the annal that told of it
    pub told: &'a dyn Fn(usize, usize) -> Option<usize>,
}

/// What the realms see of a year.
pub struct Now<'a> {
    /// (a colony moves people)
    pub peoples: &'a mut Peoples,
    /// (species, rows) the speech community of each, -1 none
    pub comm: &'a mut [i32],
    /// (species, rows) share of each people living under the ground
    pub below: Option<&'a [f64]>,
    pub towns: &'a mut Settlements,
    /// routes and each row's town (None: before there is trade)
    pub trade: Option<(&'a [Route], &'a [Option<usize>])>,
    pub names: &'a [Option<Naming>],
    pub event_name: &'a dyn Fn(usize) -> Option<String>,
    pub magic: Option<&'a [f64]>,
    pub coin: Option<&'a dyn Coin>,
    /// how much a mine's holding strengthens the walls at a row
    pub walls: Option<&'a dyn Fn(usize, &[f64]) -> f64>,
    pub woods: Option<Felled<'a>>,
    pub namer: &'a dyn Namer,
}

/// A forced happening.
#[derive(Clone)]
pub enum Command {
    Unrest { realm: usize, amount: f64 },
    War { realm: usize, against: usize },
    Prophet { settlement: usize },
}

#[derive(Default)]
pub(crate) struct Land {
    row_realm: Vec<i64>,
    pub(crate) people: Vec<f64>,
    tech: Vec<f64>,
    field: Vec<f64>,
    pub(crate) arms: Vec<f64>,
    pub(crate) wealth: Vec<f64>,
}

pub struct Realms {
    pub(crate) seed: i64,
    pub enabled: bool,
    rate: f64,
    war_rate: f64,
    magic_on: bool,
    pub(crate) folk: Vec<Folk>,
    l: usize,
    /// the rate of political change, where politics is on
    pub politics: Option<f64>,
    pub characters: Option<Characters>,
    pub belief: Faiths,
    pub annals: Annals,

    /// 0: no confederacies; 1: they need a settled neighbour worth taking tribute from; 2: they need none
    pub confed: u8,
    pub realms: Vec<Realm>,
    pub rulers: Vec<Ruler>,
    pub wars: Vec<War>,
    /// per settlement: realm id, -1 free
    pub owner: Vec<i64>,
    pub loyal: Vec<f64>,
    pub joined: Vec<i64>,
    /// per settlement: the realm it was last taken from
    pub lost_by: Vec<i64>,
    /// per settlement: its present realm, if that took it by force
    pub taken_by: Vec<i64>,
    /// rulers whose realm fell under them, living on
    pub deposed: Vec<usize>,
    pub pending: Vec<Pending>,
    pub shocks: BTreeMap<usize, Blow>,
    pub hard: BTreeMap<usize, Hardship>,
    /// settlements already in the annals
    pub seen: usize,
    pub named: Vec<bool>,
    pub alive: Vec<bool>,
    /// per settlement: the resettling year last put in the annals
    pub back: Vec<i64>,
    pub dead_war: f64,
    pub year: i64,

    pub(crate) land: Land,
    /// per settlement: the others its routes join it to, by id
    pub(crate) near: Vec<Vec<usize>>,
}

pub(crate) fn round_to(x: f64, places: usize) -> f64 {
    format!("{x:.places$}").parse().unwrap_or(x)
}

pub(crate) fn whole(x: f64) -> i64 {
    x.round_ties_even() as i64
}

pub(crate) fn km(w: &World, from: usize, to: usize) -> f64 {
    let (a, b) = (w.xyz[from], w.xyz[to]);
    EARTH_KM * acos((a[0] * b[0] + a[1] * b[1] + a[2] * b[2]).clamp(-1.0, 1.0))
}

/// A row and its neighbours by land, ascending.
fn country(w: &World, row: usize) -> Vec<usize> {
    let mut out: BTreeSet<usize> =
        w.edges[w.edge_start[row]..w.edge_start[row + 1]].iter().filter(|e| !e.sea).map(|e| e.dst as usize).collect();
    out.insert(row);
    out.into_iter().collect()
}

/// Lived in and not emptied (a razed or ruined town is no longer fought over, sacked or risen in).
pub(crate) fn standing(i: usize, towns: &Settlements) -> bool {
    towns.towns[i].abandoned < 0 && towns.towns[i].size >= ABANDON
}

/// People of a town's hinterland (as trade counted them at its last rebuild), at least the town.
fn town_people(i: usize, towns: &Settlements) -> f64 {
    towns.towns[i].market.max(towns.towns[i].size)
}

/// 1 for rulers new to power, falling as they grow old in it (a new house renews it).
fn cohesion(realm: &Realm, year: i64) -> f64 {
    exp(-((year - realm.renewed) as f64) / COHESION_YEARS)
}

/// The annals behind a realm's unrest now: its strains weighed by size and by how little they have faded.
pub(crate) fn recent(realm: &Realm, year: i64, most: usize) -> Vec<usize> {
    let mut weighed: Vec<(f64, usize)> = realm
        .strains
        .iter()
        .map(|&(aid, amount, when)| (amount * exp(-((year - when) as f64) / UNREST_YEARS), aid))
        .filter(|w| w.0 >= 0.04 * FALL_AT)
        .collect();
    weighed.sort_by(|x, y| y.0.total_cmp(&x.0));
    weighed.into_iter().take(most).map(|w| w.1).collect()
}

/// city (one town), kingdom, or empire, as it stands.
pub fn title(realm: &Realm) -> &'static str {
    if realm.towns <= 1 {
        "city"
    } else if realm.towns >= EMPIRE_TOWNS {
        "empire"
    } else {
        "kingdom"
    }
}

impl Realms {
    #[allow(clippy::too_many_arguments)]
    pub fn new(w: &World, seed: i64, enabled: bool, rate: f64, war_rate: f64, magic_on: bool, faith_on: bool,
               folk: Vec<Folk>) -> Realms {
        Realms {
            seed,
            enabled,
            rate,
            war_rate,
            magic_on,
            folk,
            l: w.size,
            belief: Faiths::new(seed, faith_on),
            annals: Annals::default(),
            confed: 0,
            realms: Vec::new(),
            rulers: Vec::new(),
            wars: Vec::new(),
            owner: Vec::new(),
            loyal: Vec::new(),
            joined: Vec::new(),
            lost_by: Vec::new(),
            taken_by: Vec::new(),
            deposed: Vec::new(),
            pending: Vec::new(),
            shocks: BTreeMap::new(),
            hard: BTreeMap::new(),
            seen: 0,
            named: Vec::new(),
            alive: Vec::new(),
            back: Vec::new(),
            dead_war: 0.0,
            year: 0,
            land: Land::default(),
            politics: None,
            characters: None,
            near: Vec::new(),
        }
    }

    pub fn grow(&mut self, n: usize) {
        if n > self.owner.len() {
            self.owner.resize(n, -1);
            self.loyal.resize(n, 0.0);
            self.joined.resize(n, 0);
            self.lost_by.resize(n, -1);
            self.taken_by.resize(n, -1);
            self.named.resize(n, false);
            self.alive.resize(n, false);
            self.back.resize(n, -1);
        }
        self.belief.grow(n);
    }

    pub(crate) fn note(&mut self, record: Record) -> usize {
        self.annals.add(record)
    }

    // ── each year, before the peoples ──
    /// Gather the shocks the year's happenings deal the towns (before war is added); then put this year's war deaths
    /// and ravaged fields into the conditions. Returns the (rows) deaths and harm that are war's, if any.
    pub fn pressures(&mut self, year: i64, cond: &mut Conditions, pop: &[f64], towns: &Settlements, reaches: &[Reach])
                     -> (Option<Vec<f64>>, Option<Vec<f64>>) {
        if !self.enabled {
            return (None, None);
        }
        self.gather(cond, pop, towns, reaches);
        let l = self.l;
        let (mut kill, mut harm): (Option<Vec<f64>>, Option<Vec<f64>>) = (None, None);
        let mut keep = Vec::new();
        for item in std::mem::take(&mut self.pending) {
            if item.when == year && item.share > 0.0 {
                let kill = kill.get_or_insert_with(|| vec![0.0; l]);
                for &r in &item.rows {
                    cond.death[r] = 1.0 - (1.0 - cond.death[r]) * (1.0 - item.share);
                    kill[r] += item.share;
                }
            }
            if item.ravage > 0.0 && item.when <= year && year <= item.until {
                let harm = harm.get_or_insert_with(|| vec![0.0; l]);
                for &r in &item.rows {
                    cond.farm_factor[r] *= 1.0 - item.ravage;
                    cond.wild_factor[r] *= 1.0 - 0.5 * item.ravage;
                    harm[r] += item.ravage;
                }
            }
            if year < item.until || year < item.when {
                keep.push(item);
            }
        }
        self.pending = keep;
        (kill, harm)
    }

    fn gather(&mut self, cond: &Conditions, pop: &[f64], towns: &Settlements, reaches: &[Reach]) {
        let l = self.l;
        for (i, town) in towns.towns.iter().enumerate().filter(|t| t.1.abandoned < 0) {
            let row = town.row;
            let mut kill = cond.death[row];
            if let Some(species) = &cond.species_death {
                let (mut total, mut died) = (0.0, 0.0);
                for s in 0..self.folk.len() {
                    total += pop[s * l + row];
                    died += species[s * l + row] * pop[s * l + row];
                }
                let share = if total > 0.0 { died / total } else { 0.0 };
                kill = 1.0 - (1.0 - kill) * (1.0 - share);
            }
            let harm = (1.0 - cond.farm_factor[row]).clamp(0.0, 1.0);
            let loss = 1.0 - (1.0 - kill) * (1.0 - FLEE * harm);
            if !(loss > 1e-4) {
                continue;
            }
            // the running event that reaches it most
            let (mut best, mut event, mut kind) = (0.0, -1, "");
            for reach in reaches {
                let mut w = reach.rows.binary_search(&row).map_or(0.0, |at| reach.weight[at]);
                if reach.kind == "plague" && reach.path.contains(&row) {
                    w += 1.0;
                }
                if reach.everywhere {
                    w = w.max(0.01);
                }
                if w > best {
                    (best, event, kind) = (w, reach.event as i64, reach.kind.as_str());
                }
            }
            let entry = self.shocks.entry(i).or_insert(Blow { kept: 1.0, event: -1, worst: 0.0, kind: String::new() });
            entry.kept *= 1.0 - loss;
            if loss > entry.worst {
                (entry.event, entry.worst, entry.kind) = (event, loss, kind.to_string());
            }
        }
    }

    // ── each year, after trade ──
    pub fn step(&mut self, w: &World, year: i64, now: &mut Now, commands: &[Command]) {
        if !self.enabled {
            return;
        }
        self.year = year;
        let n = now.towns.towns.len();
        self.grow(n);
        self.near = vec![Vec::new(); n];
        if let Some((routes, _)) = now.trade {
            for route in routes {
                self.near[route.a].push(route.b);
                self.near[route.b].push(route.a);
            }
            self.near.iter_mut().for_each(|x| x.sort_unstable());
        }
        for command in commands {
            self.command(w, command, year, now);
        }
        if year % EVERY != 0 {
            return;
        }
        self.chronicle_places(w, year, now);
        self.strike(year, now);
        if now.trade.is_none() {
            return;
        }
        self.land_of(now);
        self.rulers_turn(year, now);
        self.found(w, year, now);
        self.disperse(w, year, now);
        self.land_of(now);
        self.join(w, year, now);
        if self.politics.is_some() {
            self.colonies(w, year, now);
        }
        self.wage(w, year, now);
        if self.politics.is_some() {
            self.money(w, year, now);
        }
        self.strain(w, year, now);
        self.land_of(now);
        if self.politics.is_some() {
            self.review(w, year, now);
            self.roam(year, now);
        }
        let realms: Vec<(i64, Option<f64>)> = self
            .realms
            .iter()
            .map(|x| (x.faith, x.ruler.map(|r| self.rulers[r].traits[ZEAL_T])))
            .collect();
        let turn = Turn {
            every: EVERY,
            rate: self.rate,
            towns: &now.towns.towns,
            routes: now.trade.map_or(&[], |t| t.0),
            owner: &self.owner,
            realms: &realms,
            hard: &self.hard,
            magic: now.magic.filter(|_| self.magic_on),
        };
        self.belief.turn(w, year, &turn, now.namer, &mut self.annals);
        self.keep_faith(year);
        self.figures(w, year, now);
    }

    // ── the settlements' own story ──
    fn chronicle_places(&mut self, w: &World, year: i64, now: &mut Now) {
        let n = now.towns.towns.len();
        for i in 0..n {
            let town = &now.towns.towns[i];
            let (founded, abandoned, resettled, species) =
                (town.founded, town.abandoned, town.resettled, town.species);
            let of_species = || json!({"species": species});
            if i >= self.seen {
                self.note(Record {
                    year: founded,
                    kind: "founded",
                    settlements: vec![i],
                    figures: of_species(),
                    ..Default::default()
                });
                self.alive[i] = true;
            }
            if let Some(Some(named)) = now.names.get(i) {
                if !self.named[i] {
                    self.named[i] = true;
                    self.note(Record {
                        year: named.year,
                        kind: "named",
                        settlements: vec![i],
                        figures: json!({"name": named.name, "meaning": named.meaning, "language": named.language}),
                        ..Default::default()
                    });
                }
            }
            let dead = abandoned >= 0;
            let back = resettled >= 0 && resettled != self.back[i];
            if self.alive[i] && (dead || back) {
                // (abandoned, and perhaps at once resettled)
                self.alive[i] = false;
                self.abandoned(w, year, i, now);
            }
            if !self.alive[i] && !dead {
                self.alive[i] = true;
                self.back[i] = resettled;
                self.note(Record {
                    year: resettled,
                    kind: "resettled",
                    settlements: vec![i],
                    figures: of_species(),
                    ..Default::default()
                });
            }
        }
        self.seen = n;
    }

    fn abandoned(&mut self, w: &World, year: i64, i: usize, now: &mut Now) {
        let town = &now.towns.towns[i];
        let when = town.fell.as_ref().map_or(town.abandoned, |f| f.year);
        let mut figures = Map::new();
        let (mut causes, mut events) = (Vec::new(), Vec::new());
        if let Some(fell) = &town.fell {
            figures.insert("cause".into(), json!(fell.cause));
            figures.insert("peak".into(), json!(fell.peak));
            figures.insert("peak_year".into(), json!(fell.peak_year));
            let shock: Option<&Cause> = fell.struck_by.as_ref().or(fell.shock.as_ref().map(|s| &s.cause));
            match shock {
                Some(shock) if ["blight", "destroyed", "drowned"].contains(&fell.cause.as_str()) => {
                    figures.insert("shock".into(), json!(shock.kind));
                    causes.extend(shock.annal.and_then(|a| usize::try_from(a).ok()));
                    events.extend(shock.event.and_then(|e| usize::try_from(e).ok()));
                }
                _ => causes.extend(self.recent_harm(i, when)),
            }
        }
        let r = self.owner[i];
        let realms = usize::try_from(r).into_iter().collect();
        self.note(Record {
            year: when,
            kind: "abandoned",
            settlements: vec![i],
            realms,
            figures: Value::Object(figures),
            causes,
            events,
            ..Default::default()
        });
        if let Ok(r) = usize::try_from(r) {
            self.leave(w, year, i, r, now);
        }
    }

    /// Land sank or rose this year: one annal for each, naming the realms whose land or towns it took or gave.
    /// `w` is the world as it was before any change (for the areas).
    pub fn sundered(&mut self, w: &World, year: i64, notes: &[Sundering], territory: Option<&[Option<usize>]>) {
        for note in notes {
            let mut held = BTreeSet::new();
            if let Some(terr) = territory {
                held.extend(
                    note.rows.iter().filter_map(|&r| terr[r]).filter(|&x| x < self.owner.len()).map(|x| self.owner[x]),
                );
            }
            held.extend(note.towns.iter().filter(|&&i| i < self.owner.len()).map(|&i| self.owner[i]));
            let area: f64 = note.rows.iter().map(|&r| w.area_km2[r]).sum();
            self.note(Record {
                year,
                kind: "sundered",
                settlements: note.towns.clone(),
                realms: held.into_iter().filter_map(|r| usize::try_from(r).ok()).collect(),
                figures: json!({"how": note.how, "area_km2": whole(area), "event_name": note.name,
                                "towns": note.towns.len(), "fled": note.fled, "deaths": note.deaths}),
                events: vec![note.event],
                ..Default::default()
            });
        }
    }

    /// Towns destroyed or drowned this year: told as abandoned and taken out of their realms at once.
    pub fn fell_now(&mut self, w: &World, year: i64, ids: &[usize], now: &mut Now) {
        if !self.enabled {
            return;
        }
        self.grow(now.towns.towns.len());
        let ids: BTreeSet<usize> = ids.iter().copied().collect();
        for i in ids {
            if i < self.seen && self.alive[i] && now.towns.towns[i].abandoned >= 0 {
                self.alive[i] = false;
                self.abandoned(w, year, i, now);
            }
        }
    }

    /// Annals of shocks, sacks and lost routes behind a slow fall.
    fn recent_harm(&self, i: usize, year: i64) -> Vec<usize> {
        let mut out = Vec::new();
        for &id in self.annals.about_settlement(i).iter().rev() {
            let record = &self.annals.log[id];
            if year - record.year > 300 {
                break;
            }
            if ["struck", "sacked", "taken", "battle", "rising", "subdued"].contains(&record.kind) {
                out.push(record.id);
            }
            if out.len() >= 3 {
                break;
            }
        }
        out
    }

    // ── shocks ──
    fn strike(&mut self, year: i64, now: &mut Now) {
        // (town, loss, annal, kind, people lost)
        let mut realm_loss: BTreeMap<usize, Vec<(usize, f64, Option<usize>, String, f64)>> = BTreeMap::new();
        let shocks = std::mem::take(&mut self.shocks);
        for (i, blow) in shocks {
            let loss = 1.0 - blow.kept;
            if loss < STRIKE_MIN || now.towns.towns[i].abandoned >= 0 {
                continue;
            }
            let size = now.towns.towns[i].size;
            let lost = size * loss;
            let event = usize::try_from(blow.event).ok();
            let mut aid = None;
            if loss >= NOTE_MIN {
                let name = event.and_then(|e| (now.event_name)(e));
                let kind = (!blow.kind.is_empty()).then_some(&blow.kind);
                aid = Some(self.note(Record {
                    year,
                    kind: "struck",
                    settlements: vec![i],
                    realms: usize::try_from(self.owner[i]).into_iter().collect(),
                    figures: json!({"loss": round_to(loss, 3), "event_type": kind, "event_name": name,
                                    "size": whole(size)}),
                    events: event.into_iter().collect(),
                    ..Default::default()
                }));
            }
            let or = |word: &str| if blow.kind.is_empty() { word.to_string() } else { blow.kind.clone() };
            let cause = Cause {
                kind: or("hard years"),
                event: Some(blow.event),
                annal: Some(aid.map_or(-1, |a| a as i64)),
                realm: None,
                from: None,
            };
            now.towns.strike(i, loss, year, &cause);
            self.hard.insert(i, Hardship { year, annal: aid, event, kind: or("land"), share: loss });
            if loss > DESERT_FROM && aid.is_some() {
                // the survivors give up on the place
                let left = now.towns.towns[i].size;
                let p = DESERT * (loss - DESERT_FROM) / (1.0 - DESERT_FROM) * DESERT_SIZE / (DESERT_SIZE + left);
                if Draws::new(self.seed, "realms.desert", year, 0).uniform(i as u64) < p {
                    now.towns.destroy(i, year, &cause, "blight");
                }
            }
            if let Ok(r) = usize::try_from(self.owner[i]) {
                realm_loss.entry(r).or_default().push((i, loss, aid, blow.kind, lost));
            }
        }
        let towns = &now.towns.towns;
        self.hard.retain(|&i, h| year - h.year <= 60 && towns[i].abandoned < 0);
        for (r, hits) in realm_loss {
            if self.realms[r].ended.is_some() {
                continue;
            }
            let members = self.members(r);
            let held: f64 = members.iter().map(|&i| now.towns.towns[i].size).sum();
            let lost: f64 = hits.iter().map(|h| h.4).sum();
            let mut weight = held + lost;
            if weight == 0.0 {
                weight = 1.0;
            }
            let mean = lost / weight;
            let worst = hits
                .iter()
                .max_by(|x, y| x.1.total_cmp(&y.1).then(y.0.cmp(&x.0)))
                .cloned()
                .unwrap();
            if worst.0 == self.realms[r].capital && worst.3 == "plague" && self.realms[r].ruler.is_some() {
                let u = Draws::new(self.seed, "realms.plague_ruler", year, 0).uniform(r as u64);
                if u < PLAGUE_RULER * worst.1 {
                    self.ruler_dies(year, r, "plague", worst.2.into_iter().collect(), None, now);
                }
            }
            self.unrest(r, SHOCK_UNREST * mean, worst.2, year);
        }
    }

    // ── land and might ──
    fn land_of(&mut self, now: &Now) {
        let l = self.l;
        let species = self.folk.len();
        let none = [None];
        let terr = now.trade.map_or(&none[..0], |t| t.1);
        let row_realm: Vec<i64> = (0..l)
            .map(|row| match terr.get(row).copied().flatten() {
                Some(t) if t < self.owner.len() => self.owner[t],
                _ => -1,
            })
            .collect();
        let n = self.realms.len();
        let total: Vec<f64> = (0..l).map(|r| (0..species).map(|s| &now.peoples.people.pop[s * l + r]).sum()).collect();
        let by_realm = |value: &dyn Fn(usize) -> f64| -> Vec<f64> {
            let mut out = vec![0.0; n];
            for (row, &r) in row_realm.iter().enumerate() {
                if let Ok(r) = usize::try_from(r) {
                    out[r] += value(row);
                }
            }
            out
        };
        let people = by_realm(&|row| total[row]);
        let mean = |values: Vec<f64>, fill: f64| -> Vec<f64> {
            values.iter().zip(&people).map(|(&v, &p)| if p > 0.0 { v / p } else { fill }).collect()
        };
        let tech = mean(
            by_realm(&|row| {
                (0..species)
                    .map(|s| f64::from((now.peoples.people.tech[s * l + row] & 15).count_ones()) * now.peoples.people.pop[s * l + row])
                    .sum()
            }),
            0.0,
        );
        let field = match now.magic.filter(|_| self.magic_on) {
            Some(field) => mean(by_realm(&|row| field[row] * total[row]), 0.0),
            None => vec![0.0; n],
        };
        let (mut arms, mut wealth) = (vec![0.0; n], vec![0.5; n]);
        if let Some(coin) = now.coin {
            if row_realm.iter().any(|&r| r >= 0) {
                let of = |values: &[f64], row: usize, fill: f64| -> f64 {
                    terr.get(row).copied().flatten().and_then(|t| values.get(t).copied()).unwrap_or(fill)
                };
                arms = mean(by_realm(&|row| of(coin.arms(), row, 0.0) * total[row]), 0.0);
                wealth = mean(by_realm(&|row| of(coin.wealth(), row, 0.5) * total[row]), 0.5);
            }
        }
        self.land = Land { row_realm, people, tech, field, arms, wealth };
    }

    pub fn members(&self, r: usize) -> Vec<usize> {
        (0..self.owner.len()).filter(|&i| self.owner[i] == r as i64).collect()
    }

    fn people_of(&self, r: usize) -> f64 {
        self.land.people.get(r).copied().unwrap_or(0.0)
    }

    /// A realm's might at a land row (with its partner's share in a personal union).
    fn might(&self, w: &World, r: usize, row: usize, towns: &Settlements) -> f64 {
        self.might_of(w, r, row, towns, false)
    }

    fn might_of(&self, w: &World, r: usize, row: usize, towns: &Settlements, alone: bool) -> f64 {
        let realm = &self.realms[r];
        let land = &self.land;
        let at = |v: &[f64]| v.get(r).copied();
        let s = realm.species;
        let martial = realm.ruler.map_or(0.3, |x| self.rulers[x].martial());
        let quality = (1.0 + TECH_WAR * at(&land.tech).unwrap_or(0.0))
            * (1.0 + MARTIAL * martial)
            * (1.0 + ARMS_WAR * at(&land.arms).unwrap_or(0.0))
            * (1.0 + WEALTH_WAR * (at(&land.wealth).unwrap_or(0.5) - 0.5))
            * (1.0 + MAGIC_WAR * self.folk[s].affinity * at(&land.field).unwrap_or(0.0))
            * (1.0 - UNREST_WEAKENS * realm.unrest.min(1.0));
        let mut quality = quality * (1.0 + self.characters.as_ref().map_or(0.0, |c| c.power(r)));
        if self.politics.is_some() {
            // the regime's levy, a bankrupt realm's thin ranks, hired swords
            quality *= self.mods(r).levy * self.levy_factor(r) * self.hired_factor(r, self.year);
        }
        let km = km(w, towns.towns[realm.capital].row, row);
        let mut might = LEVY * self.people_of(r) * self.folk[s].warlike * quality * exp(-km / REACH_KM);
        if !alone && realm.union.is_some() {
            // the other crown of the same ruler sends its share
            if let Some(p) = self.partner(r).filter(|&p| !self.warring(r, p)) {
                might += UNION_MIGHT * self.might_of(w, p, row, towns, true);
            }
        }
        might
    }

    /// Might per soldier at a row (so that might / this = soldiers there).
    fn quality_scale(&self, w: &World, r: usize, row: usize, towns: &Settlements) -> f64 {
        let soldiers = LEVY * self.people_of(r) * self.folk[self.realms[r].species].warlike;
        if soldiers > 0.0 {
            self.might(w, r, row, towns) / soldiers
        } else {
            1.0
        }
    }

    // ── rulers ──
    #[allow(clippy::too_many_arguments)]
    fn new_ruler(&mut self, year: i64, r: usize, how: &str, house: Option<String>, age: Option<f64>,
                 causes: Vec<usize>, predecessor: Option<usize>, now: &Now) -> usize {
        self.enthrone(year, r, how, house, age, causes, predecessor, None, None, None, now)
    }

    /// `claim`: the realm whose house presses it; `twin`: a ruler of another realm who takes this throne too.
    #[allow(clippy::too_many_arguments)]
    fn enthrone(&mut self, year: i64, r: usize, how: &str, house: Option<String>, age: Option<f64>,
                causes: Vec<usize>, predecessor: Option<usize>, claim: Option<usize>, twin: Option<usize>, person: Option<&Pretender>, now: &Now)
                -> usize {
        let s = self.realms[r].species;
        let rid = self.rulers.len();
        let draws = Draws::new(self.seed, "realms.ruler", year, 0);
        let u: [f64; 10] = std::array::from_fn(|k| draws.uniform((rid * 16 + k) as u64));
        let span = self.folk[s].lifespan;
        let age = person.map(|p| (year - p.born) as f64).or(age);
        let age = age.unwrap_or((ACCESSION.0 + (ACCESSION.1 - ACCESSION.0) * u[0]) * span);
        // the age at death, drawn from SPAN given that the ruler is alive at `age`
        let (low, high) = ((SPAN.0 * span).max(age), (SPAN.1 * span).max(age + 0.1 * span));
        let death = low + (high - low) * u[1];
        let (mut name, mut meaning) =
            now.namer.person(self.realms[r].lang_id, "realms.ruler_name", year, rid as u64);
        let mut traits = std::array::from_fn(|k| round_to(u[2 + k], 3));
        let (mut age, mut death, mut skill) = (age, death, (0.0, 0.0));
        if let Some(p) = person {
            (name, meaning, death) = (p.name.clone(), p.meaning.clone(), p.death_age.max(age + 3.0));
            traits = p.traits;
        }
        if let Some(t) = twin.map(|t| &self.rulers[t]) {
            (age, name, meaning) = ((year - t.born) as f64, t.name.clone(), t.meaning.clone());
            (death, traits, skill) = (t.death_age, t.traits, t.skill);
        }
        let number = 1 + self.realms[r].rulers.iter().filter(|&&x| self.rulers[x].name == name).count();
        let house = house.unwrap_or_else(|| name.clone());
        self.rulers.push(Ruler {
            name,
            meaning,
            number,
            realm: r,
            house: house.clone(),
            born: whole(year as f64 - age),
            crowned: year,
            died: None,
            end: None,
            reign_end: None,
            how: how.to_string(),
            traits,
            death_age: round_to(death, 1),
            deeds: Deeds::default(),
            epithet: None,
            species: s,
            skill,
            twin,
        });
        if let Some(t) = twin {
            self.rulers[t].twin = Some(rid);
        }
        self.realms[r].rulers.push(rid);
        self.realms[r].ruler = Some(rid);
        let mut figures = json!({"age": whole(age), "how": how, "house": house});
        if let Some(claim) = claim {
            figures["claim_realm"] = json!(claim);
        }
        self.note(Record {
            year,
            kind: "crowned",
            realms: vec![r],
            rulers: std::iter::once(rid).chain(predecessor).collect(),
            figures,
            causes,
            ..Default::default()
        });
        rid
    }

    fn rulers_turn(&mut self, year: i64, now: &Now) {
        let rulers = &mut self.rulers;
        self.deposed.retain(|&rid| {
            // a fallen realm's last ruler lives out the years left
            let ruler = &mut rulers[rid];
            let done = (year - ruler.born) as f64 >= ruler.death_age;
            if done {
                ruler.died = Some(year);
            }
            !done
        });
        for r in 0..self.realms.len() {
            let realm = &self.realms[r];
            let (None, Some(rid)) = (realm.ended, realm.ruler) else { continue };
            if self.politics.is_some() {
                // practice: a ruler grows into the office
                let skill = &mut self.rulers[rid].skill;
                skill.0 = round_to((skill.0 + SKILL_RULE).min(1.0), 3);
            }
            let realm = &self.realms[r];
            let age = (year - self.rulers[rid].born) as f64;
            if age >= self.rulers[rid].death_age {
                let span = self.folk[realm.species].lifespan;
                let how = if age >= OLD * span { "old age" } else { "natural" };
                self.ruler_dies(year, r, how, Vec::new(), None, now);
            } else if self.politics.is_some() {
                // a chosen ruler serves a term (a little longer or shorter by chance)
                let term = self.term(r);
                let ruler = &self.rulers[rid];
                if term != 0
                    && (year - ruler.crowned) as f64
                        >= term as f64
                            * (0.7 + 0.6 * Draws::new(self.seed, "realms.term", ruler.crowned, 0).uniform(rid as u64))
                {
                    self.term_ends(year, r, "term", Vec::new(), now);
                }
            }
        }
    }

    fn ruler_dies(&mut self, year: i64, r: usize, how: &str, causes: Vec<usize>, person: Option<&Pretender>,
                  now: &Now) {
        let Some(rid) = self.realms[r].ruler else { return };
        self.rulers[rid].died = Some(year);
        self.rulers[rid].end = Some(how.to_string());
        self.rulers[rid].epithet = self.epithet(rid, r);
        let ruler = &self.rulers[rid];
        let (age, reign, epithet) = (year - ruler.born, year - ruler.crowned, ruler.epithet.clone());
        let aid = self.note(Record {
            year,
            kind: "ruler_died",
            realms: vec![r],
            rulers: vec![rid],
            figures: json!({"age": age, "how": how, "reign": reign, "epithet": epithet}),
            causes,
            ..Default::default()
        });
        self.realms[r].ruler = None;
        if self.realms[r].ended.is_some() {
            return;
        }
        if self.realms[r].union.is_some() && self.union_ends(year, r, rid, how, aid, now) {
            return; // (merged into the other crown)
        }
        if how == "overthrown" {
            let how = if person.is_some() { "coup" } else { "usurper" };
            self.enthrone(year, r, how, None, None, vec![aid], Some(rid), None, None, person, now);
            self.realms[r].renewed = (3 * self.realms[r].renewed + year).div_euclid(4);
            return;
        }
        if self.politics.is_some() && self.succession(r) != "heir" {
            self.elect(year, r, rid, aid, now); // a regime that chooses its rulers
            return;
        }
        let named = self.characters.as_ref().filter(|_| self.politics.is_some()).and_then(|c| c.named_heir(r, year));
        if let Some(heir) = named {
            // the named heir (a character) succeeds, or the throne is contested
            self.heir_succeeds(year, r, rid, aid, heir, now);
            return;
        }
        let span = self.folk[self.realms[r].species].lifespan;
        let draws = Draws::new(self.seed, "realms.heir", year, 0);
        let u = [draws.uniform((rid * 2) as u64), draws.uniform((rid * 2 + 1) as u64)];
        let house = self.rulers[rid].house.clone();
        if u[0] < HEIR {
            let mut heir_age = (age as f64 - (0.2 + 0.25 * u[1]) * span).max(0.0);
            while heir_age > HEIR_OLD * span {
                // an old ruler has outlived the son: a grandchild follows
                heir_age -= 0.25 * span;
            }
            let child = heir_age < ADULT * span;
            let how = if child { "child" } else { "heir" };
            self.new_ruler(year, r, how, Some(house), Some(heir_age), vec![aid], Some(rid), now);
            if child {
                let last = self.annals.log.len() - 1;
                self.unrest(r, REGENCY, Some(last), year);
            }
            return;
        }
        let crisis = self.note(Record {
            year,
            kind: "succession_crisis",
            realms: vec![r],
            rulers: vec![rid],
            causes: vec![aid],
            ..Default::default()
        });
        self.unrest(r, CRISIS, Some(crisis), year);
        self.succeed_in_doubt(year, r, rid, crisis, "chosen", None, now);
        self.realms[r].renewed = (3 * self.realms[r].renewed + year).div_euclid(4);
    }

    /// The throne is in doubt: a house that married into the realm may press its claim (and if that house rules
    /// another realm now, its ruler takes this throne too: a personal union), else a ruler is chosen (or a contested
    /// heir keeps it: (the character, the house)).
    #[allow(clippy::too_many_arguments)]
    fn succeed_in_doubt(&mut self, year: i64, r: usize, rid: usize, crisis: usize, how: &str,
                        heir: Option<(usize, String)>, now: &Now) -> usize {
        let claim = if self.politics.is_some() { self.claimant(r, year) } else { None };
        if let Some((realm, house)) = claim {
            if Draws::new(self.seed, "realms.claim", year, 0).uniform(rid as u64) < CLAIM {
                if let Some(head) = self.union_head(r, realm, &house) {
                    return self.unite(year, r, head, realm, house, crisis, rid, now);
                }
                return self.enthrone(year, r, "claim", Some(house), None, vec![crisis], Some(rid), Some(realm), None,
                                     None, now);
            }
        }
        if let Some((cid, house)) = heir {
            return self.crown_heir(year, r, rid, cid, "heir", house, crisis, now);
        }
        self.new_ruler(year, r, how, None, None, vec![crisis], Some(rid), now)
    }

    /// A character who was named heir is crowned.
    #[allow(clippy::too_many_arguments)]
    fn crown_heir(&mut self, year: i64, r: usize, rid: usize, cid: usize, how: &str, house: String, cause: usize,
                  now: &Now) -> usize {
        let person = self.characters.as_ref().map(|c| Pretender::of(&c.people[cid]));
        let nid = self.enthrone(year, r, how, Some(house), None, vec![cause], Some(rid), None, None, person.as_ref(),
                                now);
        let realm = &self.realms[r];
        if let Some(c) = &mut self.characters {
            c.crowned(cid, nid, r, realm.capital, &realm.name, year);
        }
        nid
    }

    /// The named heir takes the throne; a weak or idle heir's accession may be contested.
    fn heir_succeeds(&mut self, year: i64, r: usize, rid: usize, aid: usize, cid: usize, now: &Now) {
        let Some(c) = &self.characters else { return };
        let heir = &c.people[cid];
        let (name, born) = (heir.name.clone(), heir.born);
        let leaning: f64 = heir.traits.iter().map(|t| heir_trait(t)).sum();
        let house = self.rulers[rid].house.clone();
        let span = self.folk[self.realms[r].species].lifespan;
        let contest = HEIR_CONTEST * (1.0 + leaning).max(0.0);
        if Draws::new(self.seed, "realms.heir_contest", year, 0).uniform(rid as u64) < contest {
            let crisis = self.note(Record {
                year,
                kind: "succession_crisis",
                realms: vec![r],
                rulers: vec![rid],
                causes: vec![aid],
                figures: json!({"heir": name}),
                why: vec!["heir".into()],
                ..Default::default()
            });
            self.unrest(r, CRISIS, Some(crisis), year);
            self.succeed_in_doubt(year, r, rid, crisis, "chosen", Some((cid, house)), now);
            return;
        }
        let young = ((year - born) as f64) < ADULT * span;
        self.crown_heir(year, r, rid, cid, if young { "child" } else { "heir" }, house, aid, now);
        if young {
            let last = self.annals.log.len() - 1;
            self.unrest(r, REGENCY, Some(last), year);
        }
    }

    /// A character takes the throne from the ruler: the old ruler is overthrown, and the character rules in their own
    /// name. Returns the new ruler.
    pub(crate) fn coup_by(&mut self, w: &World, year: i64, r: usize, person: &Person, now: &Now) -> Option<usize> {
        let old = self.realms[r].ruler.filter(|_| self.realms[r].ended.is_none())?;
        let why = if self.realms[r].unrest > 0.4 { "unrest" } else { "ambition" };
        let record = Record {
            year,
            kind: "coup",
            realms: vec![r],
            rulers: vec![old],
            figures: json!({"who": person.name, "calling": person.calling}),
            causes: recent(&self.realms[r], year, 2),
            why: vec![why.into()],
            ..Default::default()
        };
        let aid = self.note(record);
        let first = self.annals.log.len();
        self.ruler_dies(year, r, "overthrown", vec![aid], Some(&Pretender::of(person)), now);
        if self.politics.is_some() {
            self.after_overthrow(w, year, r, vec![first], now);
        }
        self.realms[r].ruler
    }

    /// A general takes a town over to another realm.
    pub(crate) fn defect(&mut self, year: i64, r: usize, town: usize, to: usize, person: &Person) -> Option<usize> {
        if self.owner[town] != r as i64
            || self.realms[r].ended.is_some()
            || self.realms[to].ended.is_some()
            || town == self.realms[r].capital
        {
            return None;
        }
        (self.owner[town], self.loyal[town], self.joined[town]) = (to as i64, 0.7, year);
        (self.lost_by[town], self.taken_by[town]) = (r as i64, -1);
        let why = if self.realms[r].unrest > 0.3 { "unrest" } else { "ambition" };
        let record = Record {
            year,
            kind: "defection",
            realms: vec![r, to],
            settlements: vec![town],
            rulers: self.realms[r].ruler.into_iter().collect(),
            figures: json!({"who": person.name, "calling": person.calling}),
            causes: recent(&self.realms[r], year, 1),
            why: vec![why.into()],
            ..Default::default()
        };
        let aid = self.note(record);
        self.unrest(r, LOST_TOWN, Some(aid), year);
        Some(aid)
    }

    /// The characters' turn (every few years, after the realms').
    pub fn characters_turn(&mut self, w: &World, year: i64, now: &mut Now, minds: Option<Minds>) {
        if let Some(mut c) = self.characters.take() {
            c.step(w, year, self, now, minds);
            self.characters = Some(c);
        }
    }

    /// The realm that shares r's ruler, if it still stands.
    fn partner(&self, r: usize) -> Option<usize> {
        self.realms[r].union.as_ref().map(|u| u.with).filter(|&p| self.realms[p].ended.is_none())
    }

    /// The ruler of the claimant's realm, if the claiming house rules it still and it can take a second crown.
    fn union_head(&self, r: usize, o: usize, house: &str) -> Option<usize> {
        if o == r || o >= self.realms.len() {
            return None;
        }
        let (other, realm) = (&self.realms[o], &self.realms[r]);
        if other.ended.is_some() || other.union.is_some() || realm.union.is_some() {
            return None;
        }
        other.ruler.filter(|&x| self.rulers[x].house == house)
    }

    /// The claimant's ruler takes this throne too: two realms, one ruler. They keep their realms and do not fight.
    #[allow(clippy::too_many_arguments)]
    fn unite(&mut self, year: i64, r: usize, head: usize, o: usize, house: String, crisis: usize, rid: usize,
             now: &Now) -> usize {
        let nid = self.enthrone(year, r, "union", Some(house.clone()), None, vec![crisis], Some(rid), Some(o),
                                Some(head), None, now);
        let aid = self.note(Record {
            year,
            kind: "personal_union",
            realms: vec![o, r],
            rulers: vec![head, nid],
            figures: json!({"how": "formed", "house": house}),
            causes: vec![crisis],
            why: vec!["claim".into()],
            ..Default::default()
        });
        self.realms[o].union = Some(Union { with: r, since: year, senior: true, annal: Some(aid) });
        self.realms[r].union = Some(Union { with: o, since: year, senior: false, annal: Some(aid) });
        for x in self.at_war(r) {
            if self.wars[x].a == o || self.wars[x].b == o {
                self.peace(year, x, "union");
            }
        }
        nid
    }

    /// The shared ruler is gone from realm r's throne. A death ends the reign in both realms: they become one or part,
    /// each choosing its own ruler. Overthrown in one, the ruler keeps the other. True if realm r was merged away.
    fn union_ends(&mut self, year: i64, r: usize, rid: usize, how: &str, aid: usize, now: &Now) -> bool {
        let Some(union) = self.realms[r].union.take() else { return false };
        let p = union.with;
        if self.realms[p].union.as_ref().is_some_and(|u| u.with == r) {
            self.realms[p].union = None;
        }
        if self.realms[p].ended.is_some() {
            return false;
        }
        let same = self.rulers[rid].twin.is_some() && self.realms[p].ruler == self.rulers[rid].twin;
        let dead = how != "overthrown" && how != "term ended";
        let merge = dead
            && same
            && (how == "old age" || how == "natural")
            && self.politics.is_some()
            && Draws::new(self.seed, "realms.union_end", year, 0).uniform(r.min(p) as u64) < UNION_MERGE;
        let (senior, junior) = if union.senior { (r, p) } else { (p, r) };
        self.note(Record {
            year,
            kind: "personal_union",
            realms: vec![senior, junior],
            rulers: vec![rid],
            figures: json!({"how": if merge { "merged" } else { "parted" }, "death": how}),
            causes: std::iter::once(aid).chain(union.annal).collect(),
            ..Default::default()
        });
        if merge {
            self.merge_realms(year, junior, senior);
        }
        if dead && same && self.realms[p].ended.is_none() {
            // the same person: the other throne is empty too
            self.ruler_dies(year, p, how, vec![aid], None, now);
        }
        merge && junior == r
    }

    /// The junior realm of a union joins the senior: its towns change hands peacefully, and it ends.
    fn merge_realms(&mut self, year: i64, junior: usize, senior: usize) {
        for i in self.members(junior) {
            (self.owner[i], self.taken_by[i], self.joined[i]) = (senior as i64, -1, year);
            self.loyal[i] = self.loyal[i].max(0.6);
        }
        self.realms[junior].ended = Some(year);
        self.realms[junior].end = Some("union".to_string());
        if let Some(x) = self.realms[junior].ruler {
            let twin = &mut self.rulers[x];
            twin.died.get_or_insert(year);
            twin.end.get_or_insert_with(|| "union".to_string());
        }
        self.realms[junior].ruler = None;
        for x in self.at_war(junior) {
            self.peace(year, x, "union");
        }
    }

    /// The ruler's place is filled by the regime's way (elected, the strongest, chosen by the faithful) rather than by
    /// an heir; now and then the choice is contested.
    fn elect(&mut self, year: i64, r: usize, rid: usize, aid: usize, now: &Now) {
        let mode = self.succession(r);
        let u = Draws::new(self.seed, "realms.succession", year, 0).uniform((rid * 2) as u64);
        let odds = SUCCESSION_CRISIS.iter().find(|x| x.0 == mode).map_or(0.0, |x| x.1);
        let p = odds * self.mods(r).crisis * self.crisis_factor(r, rid);
        let nid = if u < p {
            let crisis = self.note(Record {
                year,
                kind: "succession_crisis",
                realms: vec![r],
                rulers: vec![rid],
                causes: vec![aid],
                ..Default::default()
            });
            self.unrest(r, CRISIS * if mode == "elected" { 0.6 } else { 1.0 }, Some(crisis), year);
            self.succeed_in_doubt(year, r, rid, crisis, mode, None, now)
        } else {
            self.new_ruler(year, r, mode, None, None, vec![aid], Some(rid), now)
        };
        if mode == "strongest" {
            // the strongest is stronger than most
            let t = &mut self.rulers[nid].traits;
            t[MARTIAL_T] = round_to(0.4 + 0.6 * t[MARTIAL_T], 3);
            t[ABILITY_T] = round_to(0.3 + 0.7 * t[ABILITY_T], 3);
        }
        let renewed = self.realms[r].renewed;
        self.realms[r].renewed =
            if mode == "elected" { (renewed + year).div_euclid(2) } else { (3 * renewed + year).div_euclid(4) };
    }

    /// A ruler leaves office alive (a term ended, or a reform changed how rulers are chosen); the next is chosen.
    pub(crate) fn term_ends(&mut self, year: i64, r: usize, why: &str, causes: Vec<usize>, now: &Now) {
        let (Some(rid), None) = (self.realms[r].ruler, self.realms[r].ended) else { return };
        self.rulers[rid].end = Some("term ended".to_string());
        self.rulers[rid].reign_end = Some(year);
        self.rulers[rid].epithet = self.epithet(rid, r);
        let ruler = &self.rulers[rid];
        let figures = json!({"age": year - ruler.born, "reign": year - ruler.crowned, "why": why,
                             "epithet": ruler.epithet});
        let aid = self.note(Record {
            year,
            kind: "ruler_left",
            realms: vec![r],
            rulers: vec![rid],
            figures,
            causes,
            ..Default::default()
        });
        self.deposed.push(rid);
        self.realms[r].ruler = None;
        if self.realms[r].union.is_some() {
            self.union_ends(year, r, rid, "term ended", aid, now);
        }
        if self.succession(r) == "heir" {
            // (the regime now has no way to choose: an heir-less line)
            self.new_ruler(year, r, "chosen", None, None, vec![aid], Some(rid), now);
        } else {
            self.elect(year, r, rid, aid, now);
        }
    }

    fn epithet(&self, rid: usize, r: usize) -> Option<String> {
        let (ruler, realm) = (&self.rulers[rid], &self.realms[r]);
        let (d, t) = (&ruler.deeds, &ruler.traits);
        let span = self.folk[realm.species].lifespan;
        let until = ruler.died.unwrap_or(self.year);
        let age = (until - ruler.born) as f64;
        let reign = (until - ruler.crowned) as f64;
        let name = if realm.ended.is_some_and(|e| e <= until) && realm.ruler == Some(rid) {
            "the Last"
        } else if d.won >= 3 {
            "the Conqueror"
        } else if d.razed >= 1 || (d.sacked >= 2 && t[CRUELTY_T] >= 0.6) {
            "the Cruel"
        } else if d.capital_lost != 0 {
            "the Unlucky"
        } else if d.crushed >= 2 {
            "the Hammer"
        } else if d.converted != 0 && t[ZEAL_T] >= 0.6 {
            "the Pious"
        } else if d.joined >= 4 && reign >= 0.2 * span {
            "the Great"
        } else if age < 0.3 * span {
            "the Young"
        } else if reign >= 0.7 * span {
            "the Old"
        } else if t[JUSTICE_T] >= 0.95 && d.wars == 0 {
            "the Just"
        } else {
            return None;
        };
        Some(name.to_string())
    }

    // ── founding and joining ──
    fn found(&mut self, w: &World, year: i64, now: &mut Now) {
        let mut least = self.folk.iter().map(|f| f.found_size).fold(f64::INFINITY, f64::min);
        if self.confed > 0 {
            least = least.min(HERD_SIZE);
        }
        let free: Vec<usize> = (0..now.towns.towns.len())
            .filter(|&i| {
                let t = &now.towns.towns[i];
                t.abandoned < 0 && self.owner[i] < 0 && t.size >= FOUND_SIZE * least
            })
            .collect();
        if free.is_empty() {
            return;
        }
        let l = self.l;
        let draws = Draws::new(self.seed, "realms.found", year, 0);
        for i in free {
            let town = &now.towns.towns[i];
            if self.owner[i] >= 0 || town.abandoned >= 0 {
                continue;
            }
            let (row, size) = (town.row, town.size);
            let (mut people, mut farmers, mut dom, mut most) = (0.0, 0.0, 0, f64::NEG_INFINITY);
            for s in 0..self.folk.len() {
                let pop = now.peoples.people.pop[s * l + row];
                people += pop;
                farmers += pop * f64::from(now.peoples.people.farming[s * l + row]);
                if pop > most {
                    (dom, most) = (s, pop);
                }
            }
            let share = if people > 0.0 { farmers / people } else { 0.0 };
            // herders on dry grass found a confederacy round their hub, with no farming needed
            let herder = self.confed > 0
                && share < self.folk[dom].found_farming
                && w.rain_year[row] >= crate::settlements::STEPPE_RAIN[0]
                && w.rain_year[row] < crate::settlements::STEPPE_RAIN[1]
                && !w.ice[row];
            let need = FOUND_SIZE * if herder { HERD_SIZE } else { self.folk[dom].found_size };
            if (share < self.folk[dom].found_farming && !herder) || size < need {
                continue;
            }
            if herder && self.lost_by[i] >= 0 && self.realms[self.lost_by[i] as usize].confed
                && self.realms[self.lost_by[i] as usize].ended.is_some_and(|e| year - e < CONFED_REST)
            {
                continue;
            }
            if herder && self.confed == 1 && !self.rich_neighbour(i, now) {
                continue; // a steppe power forms beside a settled land worth its tribute (Barfield), not alone
            }
            let hazard = FOUND_RATE * self.rate * (size / need).sqrt() * EVERY as f64;
            if draws.uniform(i as u64) >= hazard {
                continue;
            }
            let towns = &now.towns.towns;
            let nbrs: Vec<usize> = self.near[i]
                .iter()
                .copied()
                .filter(|&j| self.owner[j] < 0 && towns[j].abandoned < 0 && towns[j].size < size)
                .collect();
            let join = Draws::new(self.seed, "realms.found_join", year, 0);
            let joining: Vec<usize> = nbrs
                .into_iter()
                .filter(|&j| {
                    let likeness = self.likeness(i, j, now);
                    join.uniform((j * 2 + 1) as u64) < 0.3 + 0.5 * likeness
                })
                .collect();
            if joining.is_empty() && self.folk[dom].found_size >= LONE_SIZE && !herder {
                // a people of small holds may found a realm of one town
                continue;
            }
            let made = self.new_realm(w, year, i, &joining, None, Vec::new(), "rose", "founder", now);
            self.realms[made].confed = herder;
        }
    }

    /// A settled realm's town within two routes of this one, that a steppe power could take tribute from.
    fn rich_neighbour(&self, i: usize, now: &Now) -> bool {
        let rich = |j: usize| {
            self.owner[j] >= 0
                && !self.realms[self.owner[j] as usize].confed
                && now.towns.towns[j].size >= FOUND_SIZE * 0.5
        };
        self.near[i].iter().any(|&j| rich(j) || self.near[j].iter().any(|&k| rich(k)))
    }

    /// Confederacies of herders hold together a while and then fall apart, as steppe powers did.
    fn disperse(&mut self, w: &World, year: i64, now: &mut Now) {
        if self.confed == 0 {
            return;
        }
        let life = if self.confed == 1 { CONFED_LIFE } else { CONFED_LIFE_FREE };
        let draws = Draws::new(self.seed, "realms.disperse", year, 0);
        for r in 0..self.realms.len() {
            if self.realms[r].confed && self.realms[r].ended.is_none() && draws.uniform(r as u64) < EVERY as f64 / life {
                self.fall(w, year, r, "collapse", now, Vec::new());
            }
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn new_realm(&mut self, w: &World, year: i64, capital: usize, joining: &[usize], parent: Option<usize>,
                 causes: Vec<usize>, how: &str, ruler_how: &str, now: &Now) -> usize {
        let r = self.realms.len();
        let (s, row) = (now.towns.towns[capital].species, now.towns.towns[capital].row);
        let lid = now.namer.language(s, row);
        let (name, meaning) = self.realm_name(lid, year, r, now.namer);
        self.realms.push(Realm {
            name,
            meaning,
            species: s,
            lang_id: lid,
            language: (lid >= 0).then(|| now.namer.language_name(lid)),
            capital,
            first_capital: capital,
            founded: year,
            ended: None,
            end: None,
            parent,
            ruler: None,
            rulers: Vec::new(),
            faith: i64::from(self.belief.held[capital]),
            unrest: 0.0,
            strains: Vec::new(),
            renewed: year,
            peak_towns: 1,
            peak_people: 0.0,
            peak_year: year,
            towns: 1,
            people: 0.0,
            share: 0.0,
            wars: Vec::new(),
            titles: vec![(year, if joining.is_empty() { "city" } else { "kingdom" }.to_string())],
            order: Order::default(),
            union: None,
            confed: false,
        });
        (self.owner[capital], self.loyal[capital], self.joined[capital]) = (r as i64, 1.0, year);
        self.taken_by[capital] = -1;
        let aid = self.note(Record {
            year,
            kind: "realm_founded",
            realms: std::iter::once(r).chain(parent).collect(),
            settlements: std::iter::once(capital).chain(joining.iter().copied()).collect(),
            figures: json!({"how": how, "towns": 1 + joining.len()}),
            causes,
            ..Default::default()
        });
        self.new_ruler(year, r, ruler_how, None, None, vec![aid], None, now);
        for &j in joining {
            (self.owner[j], self.loyal[j], self.joined[j]) = (r as i64, 0.7, year);
            self.taken_by[j] = -1;
        }
        if self.politics.is_some() {
            self.order_found(w, year, r, how, parent, joining, now);
        }
        r
    }

    fn realm_name(&self, lid: i64, year: i64, r: usize, namer: &dyn Namer) -> (String, String) {
        let taken: HashSet<&str> = self
            .realms
            .iter()
            .map(|x| x.name.as_str())
            .chain(self.rulers.iter().map(|x| x.name.as_str()))
            .collect();
        let draws = Draws::new(self.seed, "realms.name", year, 0);
        let u = |k: usize| draws.uniform((r * 32 + k) as u64);
        let (mut name, mut meaning) = (String::new(), String::new());
        for t in 0..12 {
            let count = if t < 3 { REALM_HEADS.len() } else { REALM_HEADS.len() + REALM_MORE.len() };
            let h = (u(2 * t) * count as f64) as usize;
            let head = if h < REALM_HEADS.len() { REALM_HEADS[h] } else { REALM_MORE[h - REALM_HEADS.len()] };
            let noun = REALM_NOUNS[(u(2 * t + 1) * REALM_NOUNS.len() as f64) as usize];
            name = namer.compose(lid, head, noun);
            meaning = format!("{head} {noun}");
            if !taken.contains(name.as_str()) {
                return (name, meaning);
            }
        }
        let n = (2..).find(|n| !taken.contains(format!("{name} {n}").as_str())).unwrap();
        (format!("{name} {n}"), meaning)
    }

    /// 0..1: how alike two towns' people are (species, tongue, faith).
    fn likeness(&self, i: usize, j: usize, now: &Now) -> f64 {
        let (a, b) = (&now.towns.towns[i], &now.towns.towns[j]);
        let mut x = 1.0;
        if a.species != b.species {
            x *= LIKE_SPECIES;
        } else {
            let li = now.namer.language(a.species, a.row);
            let lj = now.namer.language(b.species, b.row);
            if li != lj {
                x *= if kin(now.namer, li, lj) { LIKE_TONGUE } else { LIKE_FAMILY };
            }
        }
        let (fi, fj) = (self.belief.held[i], self.belief.held[j]);
        if fi >= 0 && fj >= 0 && fi != fj {
            x *= LIKE_FAITH;
        }
        x
    }

    fn join(&mut self, w: &World, year: i64, now: &mut Now) {
        // free town → realm → its ports a sea route joins to it
        let mut sea_from: BTreeMap<usize, BTreeMap<usize, Vec<usize>>> = BTreeMap::new();
        if self.politics.is_some() {
            for route in now.trade.map_or(&[][..], |t| t.0).iter().filter(|x| x.sea) {
                for (x, y) in [(route.a, route.b), (route.b, route.a)] {
                    if let (Ok(r), true) = (usize::try_from(self.owner[x]), self.owner[y] < 0) {
                        sea_from.entry(y).or_default().entry(r).or_default().push(x);
                    }
                }
            }
        }
        for r in 0..self.realms.len() {
            if self.realms[r].ended.is_some() {
                continue;
            }
            let towns = &now.towns.towns;
            let cands: BTreeSet<usize> = self
                .members(r)
                .iter()
                .flat_map(|&i| self.near[i].iter().copied())
                .filter(|&j| self.owner[j] < 0 && towns[j].abandoned < 0)
                .collect();
            if cands.is_empty() {
                continue;
            }
            let people = self.people_of(r);
            let cap_row = towns[self.realms[r].capital].row;
            let join = Draws::new(self.seed, "realms.join", year, 0);
            let subdue = Draws::new(self.seed, "realms.subdue", year, 0);
            for j in cands {
                if self.owner[j] >= 0 {
                    continue;
                }
                let pm = self.politics.map(|_| self.mods(r));
                let ports = sea_from.get(&j).and_then(|x| x.get(&r)).filter(|_| pm.is_some());
                let over_sea = ports.is_some();
                let colonial = over_sea && self.realms[r].order.stance == "colonialist";
                let mut dist = km(w, cap_row, now.towns.towns[j].row);
                let town = town_people(j, now.towns);
                let pull = people / (people + JOIN_WEIGHT * town);
                let like = self.likeness(self.realms[r].capital, j, now);
                if let (true, Some(ports)) = (colonial, ports) {
                    // a colony is held from its port, not from the far capital
                    dist = ports
                        .iter()
                        .map(|&x| km(w, now.towns.towns[x].row, now.towns.towns[j].row))
                        .fold(f64::INFINITY, f64::min);
                }
                let near = exp(-dist / pm.map_or(HOLD_KM, |m| HOLD_KM * m.reach));
                let mut p = JOIN * self.rate * like * near * pull * EVERY as f64;
                if let Some(m) = pm {
                    // the stance: expansionists gather, the colonialist reaches over water
                    p *= m.join * if over_sea { m.sea_join } else { 1.0 };
                }
                let draw = (j * 4 + r % 4) as u64;
                if join.uniform(draw) < p {
                    let mut how = if like >= 0.6 { "willing" } else { "cowed" };
                    if colonial {
                        how = "colony";
                    }
                    let loyal = if how == "willing" { 0.75 } else { 0.5 };
                    (self.owner[j], self.loyal[j], self.joined[j]) = (r as i64, loyal, year);
                    self.taken_by[j] = -1;
                    let ruler = self.realms[r].ruler;
                    if let Some(x) = ruler {
                        self.rulers[x].deeds.joined += 1;
                    }
                    self.note(Record {
                        year,
                        kind: "joined",
                        realms: vec![r],
                        settlements: vec![j],
                        rulers: ruler.into_iter().collect(),
                        figures: json!({"how": how}),
                        ..Default::default()
                    });
                    continue;
                }
                let Some(ruler) = self.realms[r].ruler else { continue };
                let mut q = SUBDUE
                    * self.war_rate
                    * self.folk[self.realms[r].species].warlike
                    * (0.5 + self.rulers[ruler].traits[AMBITION_T])
                    * near
                    * EVERY as f64;
                if let Some(m) = pm {
                    q *= m.subdue * if over_sea { m.sea_join } else { 1.0 };
                }
                if pull > 0.8 && subdue.uniform(draw) < q {
                    self.subdue(w, year, r, j, now);
                }
            }
        }
    }

    /// A free town taken by force in one campaign.
    fn subdue(&mut self, w: &World, year: i64, r: usize, j: usize, now: &mut Now) {
        let row = now.towns.towns[j].row;
        let rows = country(w, row);
        let killed = CIVIL_DEATH * 2.0 * self.people_in(&now.peoples.people.pop, &rows);
        self.pend(year + 1, rows, CIVIL_DEATH * 2.0, RAVAGE, year + EVERY);
        (self.owner[j], self.loyal[j], self.joined[j]) = (r as i64, 0.35, year);
        self.taken_by[j] = r as i64;
        let Some(ruler) = self.realms[r].ruler else { return };
        self.rulers[ruler].deeds.won += 1;
        self.plunder(r, j, now, false);
        let aid = self.note(Record {
            year,
            kind: "subdued",
            realms: vec![r],
            settlements: vec![j],
            rulers: vec![ruler],
            figures: json!({"killed": whole(killed)}),
            ..Default::default()
        });
        self.dead_war += killed;
        self.maybe_sack(year, r, j, now, vec![aid], None, false, None);
    }

    fn people_in(&self, pop: &[f64], rows: &[usize]) -> f64 {
        let mut total = 0.0;
        for s in 0..self.folk.len() {
            for &row in rows {
                total += pop[s * self.l + row];
            }
        }
        total
    }

    // ── war ──
    pub(crate) fn at_war(&self, r: usize) -> Vec<usize> {
        self.realms[r].wars.iter().copied().filter(|&x| self.wars[x].ended.is_none()).collect()
    }

    pub(crate) fn warring(&self, a: usize, b: usize) -> bool {
        self.at_war(a).iter().any(|&x| {
            let war = &self.wars[x];
            (war.a == a || war.a == b) && (war.b == a || war.b == b)
        })
    }

    fn wage(&mut self, w: &World, year: i64, now: &mut Now) {
        // campaigns of the wars under way
        for x in 0..self.wars.len() {
            if self.wars[x].ended.is_none() && self.wars[x].began < year {
                self.campaign(w, year, x, now);
            }
        }
        // new wars: the pairs of realms whose towns a route joins, with those routes (low's town, high's town)
        let Some((routes, _)) = now.trade else { return };
        let mut pairs: BTreeMap<(usize, usize), Vec<(usize, usize)>> = BTreeMap::new();
        for route in routes {
            if self.owner.is_empty() {
                break;
            }
            let (a, b) = (self.owner[route.a], self.owner[route.b]);
            if a >= 0 && b >= 0 && a != b {
                let link = if a < b { (route.a, route.b) } else { (route.b, route.a) };
                pairs.entry((a.min(b) as usize, a.max(b) as usize)).or_default().push(link);
            }
        }
        let draws = Draws::new(self.seed, "realms.war", year, 0);
        let sides = Draws::new(self.seed, "realms.war_side", year, 0);
        // a bound on each pair's chance: most pairs are passed over without reckoning their might
        let before: Vec<(f64, usize)> = self.realms.iter().map(|x| (x.unrest, x.species)).collect();
        let (extra, wm) = if self.politics.is_some() { (MOTIVE_EXTRA, WAR_MOD_MAX) } else { (0.0, 1.0) };
        let extra = extra + FELLED_MOTIVE;
        let most = |att: usize, dfn: usize| {
            (WAR_RATE * self.war_rate * self.folk[before[att].1].warlike * 1.5
                * (MOTIVE_MOST + extra + before[dfn].0))
                * wm
        };
        let tried: Vec<((usize, usize), Vec<(usize, usize)>)> = pairs
            .into_iter()
            .filter(|&((a, b), _)| draws.uniform((a * 100003 + b) as u64) < (most(a, b) + most(b, a)) * EVERY as f64)
            .collect();
        for ((a, b), links) in tried {
            let id = (a * 100003 + b) as u64;
            if self.realms[a].ended.is_some() || self.realms[b].ended.is_some() || self.warring(a, b) {
                continue;
            }
            let (ha, why_a, causes_a) = self.war_hazard(w, a, b, &links, 0, now);
            let (hb, why_b, causes_b) = self.war_hazard(w, b, a, &links, 1, now);
            if draws.uniform(id) >= (ha + hb) * EVERY as f64 {
                continue;
            }
            if sides.uniform(id) * (ha + hb) < ha {
                self.declare(year, a, b, why_a, causes_a, false);
            } else {
                self.declare(year, b, a, why_b, causes_b, false);
            }
        }
    }

    /// Yearly hazard that `att` attacks `dfn`, and why (tags and annal ids).
    fn war_hazard(&self, w: &World, att: usize, dfn: usize, links: &[(usize, usize)], side: usize, now: &Now)
                  -> (f64, Vec<String>, Vec<usize>) {
        let (ra, rd) = (&self.realms[att], &self.realms[dfn]);
        let none = (0.0, Vec::new(), Vec::new());
        let Some(ruler) = ra.ruler else { return none };
        if self.at_war(att).iter().any(|&x| self.wars[x].a == att) {
            return none;
        }
        if ra.union.is_some() && self.partner(att) == Some(dfn) {
            return none; // one ruler does not fight himself
        }
        let towns = &now.towns.towns;
        let border: BTreeSet<usize> = links
            .iter()
            .map(|p| if side == 0 { p.1 } else { p.0 })
            .filter(|&i| standing(i, now.towns))
            .collect();
        let cap_row = towns[ra.capital].row;
        let Some(target) = border
            .into_iter()
            .map(|i| (km(w, cap_row, towns[i].row), i))
            .min_by(|x, y| x.0.total_cmp(&y.0).then(x.1.cmp(&y.1)))
            .map(|x| x.1)
        else {
            return none;
        };
        let trow = towns[target].row;
        let (ma, md) = (self.might(w, att, trow, now.towns), self.might(w, dfn, trow, now.towns));
        if ma <= 0.0 || ma < WAR_MIN_RATIO * md {
            return none;
        }
        let traits = self.rulers[ruler].traits;
        let mut why: Vec<String> = Vec::new();
        let mut causes = Vec::new();
        let mut motive = 1.0;
        let edge = (ma / md.max(1e-9)).min(4.0);
        if edge > 1.3 {
            motive += 0.5 * (edge - 1.0);
            why.push("stronger".into());
        }
        if ra.species != rd.species {
            motive += 0.6;
            why.push("other species".into());
        }
        if ra.faith >= 0 && rd.faith >= 0 && ra.faith != rd.faith {
            motive += 0.4 + traits[ZEAL_T];
            why.push("other faith".into());
        }
        if let Some(lost) = self.members(dfn).into_iter().find(|&i| self.lost_by[i] == att as i64) {
            motive += 0.8;
            why.push("lost lands".into());
            let record = self
                .annals
                .about_settlement(lost)
                .iter()
                .rev()
                .find(|&&x| ["taken", "subdued", "rising"].contains(&self.annals.log[x].kind));
            causes.extend(record.copied());
        }
        if rd.unrest > 0.4 {
            motive += rd.unrest;
            why.push("turmoil".into());
            causes.extend(recent(rd, self.year, 1));
        }
        if let Some(woods) = &now.woods {
            // a woodland people against those who felled the woods
            if woods.need[ra.species] >= WOODLAND && woods.need[rd.species] < WOODLAND {
                let rows: Vec<usize> = country(w, trow).into_iter().filter(|&r| woods.wooded[r]).collect();
                // (as NumPy sums and divides a float32 column)
                let sum: f32 = rows.iter().map(|&r| woods.cleared[r]).sum();
                let gone = if rows.is_empty() { 0.0 } else { f64::from(sum / rows.len() as f32) };
                if gone >= FELLED_AT {
                    motive += FELLED_MOTIVE * gone;
                    why.push("felled woods".into());
                    causes.extend((woods.told)(dfn, ra.species));
                }
            }
        }
        if let Some(coin) = now.coin {
            // what the war is about: wealth, goods, arms
            let wealth = |i: usize| coin.wealth().get(i).copied().unwrap_or(0.5);
            let arms = |i: usize| coin.arms().get(i).copied().unwrap_or(0.0);
            let (wa, wd) = (wealth(ra.capital), wealth(target));
            if wd - wa > 0.1 {
                motive += PLUNDER * (wd - wa);
                why.push("rich neighbour".into());
            }
            let (want, good) = coin.covets(ra.capital, target);
            if let (true, Some(good)) = (want > 0.1, good) {
                motive += COVET * want;
                why.push(format!("covets {good}"));
            }
            if arms(ra.capital) - arms(target) > 0.25 {
                motive += ARMED;
                why.push("better arms".into());
            }
        }
        if self.politics.is_some() {
            // what the treasury, the stance and the regime add
            let rich = now.coin.map_or(0.0, |c| {
                let wealth = |i: usize| c.wealth().get(i).copied().unwrap_or(0.5);
                wealth(target) - wealth(ra.capital)
            });
            motive = self.war_motives(att, dfn, motive, &mut why, ma / md.max(1e-9), rich);
        }
        let mut hazard = WAR_RATE
            * self.war_rate
            * self.folk[ra.species].warlike
            * (0.5 + traits[AMBITION_T])
            * motive;
        if self.politics.is_some() {
            hazard *= self.mods(att).war;
            if self.married(att, dfn, self.year) {
                hazard *= MARRIED_WAR;
            }
        }
        if let Some(c) = &self.characters {
            // the rulers' standing with each other (bonds from events)
            let standing = c.feud(self, att, dfn);
            if standing < FEUD {
                hazard *= 1.0 + FEUD_WAR * (FEUD - standing + 0.5);
                why.push("feud".to_string());
            } else if standing > ALLY {
                hazard *= ALLY_WAR;
            }
        }
        (hazard, why, causes)
    }

    fn declare(&mut self, year: i64, att: usize, dfn: usize, why: Vec<String>, causes: Vec<usize>, forced: bool) {
        let wid = self.wars.len();
        let rulers = [self.realms[att].ruler, self.realms[dfn].ruler];
        let aid = self.note(Record {
            year,
            kind: "war",
            realms: vec![att, dfn],
            rulers: rulers.into_iter().flatten().collect(),
            figures: json!({"forced": forced}),
            causes,
            why: if why.is_empty() { vec!["ambition".into()] } else { why.clone() },
            ..Default::default()
        });
        self.wars.push(War {
            a: att,
            b: dfn,
            began: year,
            ended: None,
            annal: aid,
            turns: 0,
            won: 0,
            lost: 0,
            taken: Vec::new(),
            dead: 0.0,
            outcome: None,
            why,
            hired: Vec::new(),
        });
        self.realms[att].wars.push(wid);
        self.realms[dfn].wars.push(wid);
        if let Some(x) = self.realms[att].ruler {
            self.rulers[x].deeds.wars += 1;
        }
    }

    fn campaign(&mut self, w: &World, year: i64, x: usize, now: &mut Now) {
        let (att, dfn) = (self.wars[x].a, self.wars[x].b);
        if self.realms[att].ended.is_some() || self.realms[dfn].ended.is_some() {
            self.peace(year, x, "ended");
            return;
        }
        self.wars[x].turns += 1;
        let targets = self.front(att, dfn, now);
        let cap_row = now.towns.towns[self.realms[att].capital].row;
        let Some(target) = targets
            .into_iter()
            .map(|i| (km(w, cap_row, now.towns.towns[i].row), i))
            .min_by(|p, q| p.0.total_cmp(&q.0).then(p.1.cmp(&q.1)))
            .map(|p| p.1)
        else {
            self.peace(year, x, "no front");
            return;
        };
        let trow = now.towns.towns[target].row;
        let (ma, md) = (self.might(w, att, trow, now.towns), self.might(w, dfn, trow, now.towns));
        let mut walls = match now.walls {
            Some(defence) => DEFENCE * defence(trow, &now.peoples.people.pop),
            None => DEFENCE,
        };
        if self.politics.is_some() {
            walls *= self.mods(dfn).defence;
        }
        let p = if ma > 0.0 {
            pow(ma, BATTLE_POWER) / (pow(ma, BATTLE_POWER) + pow(walls * md, BATTLE_POWER))
        } else {
            0.0
        };
        let wid = x;
        let draws = Draws::new(self.seed, "realms.battle", year, 0);
        let u: [f64; 3] = std::array::from_fn(|k| draws.uniform((wid * 8 + k) as u64));
        let won = u[0] < p;
        let field_a = FIELD_SHARE * ma / self.quality_scale(w, att, trow, now.towns).max(1e-9);
        let field_d = FIELD_SHARE * md / self.quality_scale(w, dfn, trow, now.towns).max(1e-9);
        let dead_a = field_a * if won { DEAD_WINNER } else { DEAD_LOSER };
        let dead_d = field_d * if won { DEAD_LOSER } else { DEAD_WINNER };
        let rows = country(w, trow);
        let civil = CIVIL_DEATH * self.people_in(&now.peoples.people.pop, &rows);
        if self.politics.is_some() {
            // what the battle cost each side
            self.campaign_cost(att, field_a, won);
            self.campaign_cost(dfn, field_d, false);
        }
        self.levy_dead(year, att, dead_a);
        self.levy_dead(year, dfn, dead_d);
        self.pend(year + 1, rows, CIVIL_DEATH, RAVAGE, year + EVERY);
        let total = dead_a + dead_d + civil;
        self.wars[x].dead += total;
        self.dead_war += total;
        let (winner, loser) = if won { (att, dfn) } else { (dfn, att) };
        if self.politics.is_some() {
            // practice: a battle teaches both rulers war
            for r in [att, dfn] {
                if let Some(x) = self.realms[r].ruler {
                    let skill = &mut self.rulers[x].skill;
                    skill.1 = round_to((skill.1 + SKILL_WAR).min(1.0), 3);
                }
            }
        }
        let rulers = [self.realms[att].ruler, self.realms[dfn].ruler];
        let battle = self.note(Record {
            year,
            kind: "battle",
            realms: vec![att, dfn],
            settlements: vec![target],
            rulers: rulers.into_iter().flatten().collect(),
            figures: json!({"soldiers": [whole(field_a), whole(field_d)], "dead": [whole(dead_a), whole(dead_d)],
                            "civilians": whole(civil), "winner": winner}),
            causes: vec![self.wars[x].annal],
            ..Default::default()
        });
        if let Some(lr) = self.realms[loser].ruler {
            if self.rulers[lr].traits[MARTIAL_T] >= 0.6 && u[1] < RULER_FALLS {
                self.ruler_dies(year, loser, "battle", vec![battle], None, now);
            }
        }
        self.unrest(loser, LOST_BATTLE, Some(battle), year);
        if won {
            self.wars[x].won += 1;
            self.take(w, year, att, dfn, target, now, battle, x);
        } else {
            self.wars[x].lost += 1;
        }
        if self.realms[dfn].ended.is_some() {
            self.peace(year, x, "conquered");
            if self.politics.is_some() {
                self.after_conquest(year, att, vec![battle], now);
            }
            return;
        }
        if self.politics.is_some()
            && self.wars[x].ended.is_none()
            && self.bribe(year, x, if won { dfn } else { att })
        {
            self.peace(year, x, "bought");
            return;
        }
        let war = &self.wars[x];
        let mut q = PEACE + PEACE_TURN * war.turns as f64 + PEACE_LOST * war.lost as f64;
        if won {
            q *= 2.0;
        }
        if self.politics.is_some() {
            q *= (self.mods(att).peace * self.mods(dfn).peace).sqrt();
        }
        if u[2] < q {
            self.peace(year, x, "peace");
        }
    }

    fn levy_dead(&mut self, year: i64, r: usize, dead: f64) {
        let rows: Vec<usize> = (0..self.l).filter(|&row| self.land.row_realm[row] == r as i64).collect();
        let people = self.people_of(r);
        if rows.is_empty() || people <= 0.0 || dead <= 0.0 {
            return;
        }
        self.pend(year + 1, rows, (dead / people).min(0.5), 0.0, year + 1);
    }

    fn pend(&mut self, when: i64, rows: Vec<usize>, share: f64, ravage: f64, until: i64) {
        self.pending.push(Pending { when, rows, share, ravage, until });
    }

    /// The defender's standing towns a route joins to the attacker's.
    fn front(&self, att: usize, dfn: usize, now: &Now) -> Vec<usize> {
        let (a, d) = (att as i64, dfn as i64);
        let mut out = BTreeSet::new();
        for route in now.trade.map_or(&[][..], |t| t.0) {
            let (x, y) = (self.owner[route.a], self.owner[route.b]);
            if x == a && y == d {
                out.insert(route.b);
            }
            if y == a && x == d {
                out.insert(route.a);
            }
        }
        out.into_iter().filter(|&i| standing(i, now.towns)).collect()
    }

    #[allow(clippy::too_many_arguments)]
    fn take(&mut self, w: &World, year: i64, att: usize, dfn: usize, target: usize, now: &mut Now, battle: usize, x: usize) {
        let was_capital = target == self.realms[dfn].capital;
        (self.owner[target], self.loyal[target], self.joined[target]) = (att as i64, 0.25, year);
        (self.lost_by[target], self.taken_by[target]) = (dfn as i64, att as i64);
        self.wars[x].taken.push(target);
        self.plunder(att, target, now, false);
        let rulers = [self.realms[att].ruler, self.realms[dfn].ruler];
        if let Some(r) = rulers[0] {
            self.rulers[r].deeds.won += 1;
        }
        if let Some(r) = rulers[1] {
            self.rulers[r].deeds.lost += 1;
        }
        let taken = self.note(Record {
            year,
            kind: "taken",
            realms: vec![att, dfn],
            settlements: vec![target],
            rulers: rulers.into_iter().flatten().collect(),
            figures: json!({"capital": was_capital}),
            causes: vec![battle],
            ..Default::default()
        });
        self.unrest(dfn, if was_capital { LOST_CAPITAL } else { LOST_TOWN }, Some(taken), year);
        // a victory quiets the winner's grumbling
        self.realms[att].unrest = (self.realms[att].unrest - GLORY).max(0.0);
        let holy = self.wars[x].why.iter().any(|y| y == "other faith");
        self.maybe_sack(year, att, target, now, vec![taken], Some(x), holy, Some(dfn));
        if was_capital {
            if !self.realms[dfn].order.regime.is_empty() {
                self.realms[dfn].order.setback = year;
            }
            if let Some(r) = self.realms[dfn].ruler {
                self.rulers[r].deeds.capital_lost += 1;
            }
            self.move_capital(w, year, dfn, now, vec![taken], "taken");
        }
    }

    /// Realm r may sack (or raze) town j it has just won; `victim` is the realm it was won from, if any.
    #[allow(clippy::too_many_arguments)]
    fn maybe_sack(&mut self, year: i64, r: usize, j: usize, now: &mut Now, causes: Vec<usize>, war: Option<usize>,
                  holy: bool, victim: Option<usize>) {
        let Some(rid) = self.realms[r].ruler else { return };
        if !standing(j, now.towns) {
            return;
        }
        if self.hard.get(&j).is_some_and(|h| h.year == year && h.kind == "war") {
            return; // sacked once already this year
        }
        let draws = Draws::new(self.seed, "realms.sack", year, 0);
        let u: [f64; 3] = std::array::from_fn(|k| draws.uniform((j * 4 + k) as u64));
        let cruelty = self.rulers[rid].traits[CRUELTY_T];
        let town = &now.towns.towns[j];
        let (size, row) = (town.size, town.row);
        let mut p = SACK * (0.5 + cruelty);
        if town.species != self.realms[r].species {
            p *= 1.5;
        }
        if holy {
            p *= 1.3;
        }
        if u[0] >= p {
            return;
        }
        let razed = size < RAZE_MAX && u[1] < RAZE * cruelty * if holy { 1.5 } else { 1.0 };
        let loss = if razed { 1.0 } else { SACK_LOSS.0 + (SACK_LOSS.1 - SACK_LOSS.0) * u[2] };
        let here = self.people_in(&now.peoples.people.pop, &[row]);
        let killed_share = SACK_KILLED * loss * (2.0 * size / here.max(1.0)).min(1.0);
        let killed = killed_share * here;
        self.pend(year + 1, vec![row], killed_share, RAVAGE, year + EVERY);
        self.dead_war += killed;
        let kind = if razed { "razed" } else { "sacked" };
        if razed {
            self.rulers[rid].deeds.razed += 1;
        } else {
            self.rulers[rid].deeds.sacked += 1;
        }
        self.plunder(r, j, now, true);
        let aid = self.note(Record {
            year,
            kind,
            realms: std::iter::once(r).chain(victim).collect(),
            settlements: vec![j],
            rulers: vec![rid],
            figures: json!({"killed": whole(killed), "loss": round_to(loss, 3), "size": whole(size)}),
            causes,
            ..Default::default()
        });
        if let Some(x) = war {
            self.wars[x].dead += killed;
        }
        let cause = Cause {
            kind: kind.to_string(),
            event: Some(-1),
            annal: Some(aid as i64),
            realm: Some(r as i64),
            from: None,
        };
        now.towns.strike(j, loss, year, &cause);
        self.hard.insert(j, Hardship { year, annal: Some(aid), event: None, kind: "war".to_string(), share: loss });
        if razed {
            // nothing left to hold: no longer a member
            (self.owner[j], self.taken_by[j]) = (-1, -1);
        }
    }

    fn move_capital(&mut self, w: &World, year: i64, r: usize, now: &mut Now, causes: Vec<usize>, why: &str) {
        let towns = &now.towns.towns;
        let new = self
            .members(r)
            .into_iter()
            .filter(|&i| towns[i].abandoned < 0)
            .max_by(|&x, &y| towns[x].size.total_cmp(&towns[y].size).then(y.cmp(&x)));
        let Some(new) = new else {
            self.fall(w, year, r, if why == "taken" { "conquered" } else { why }, now, causes);
            return;
        };
        let old = self.realms[r].capital;
        self.realms[r].capital = new;
        self.loyal[new] = self.loyal[new].max(0.8);
        self.note(Record {
            year,
            kind: "capital_moved",
            realms: vec![r],
            settlements: vec![old, new],
            figures: json!({"why": why}),
            causes,
            ..Default::default()
        });
    }

    pub(crate) fn peace(&mut self, year: i64, x: usize, how: &str) {
        if self.wars[x].ended.is_some() {
            return; // a war ends once, whichever way it is told (Rust only: Python ended some wars twice)
        }
        self.wars[x].ended = Some(year);
        self.wars[x].outcome = Some(how.to_string());
        let war = &self.wars[x];
        let record = Record {
            year,
            kind: "peace",
            realms: vec![war.a, war.b],
            settlements: war.taken.clone(),
            figures: json!({"how": how, "towns": war.taken.len(), "dead": whole(war.dead),
                            "years": year - war.began, "won": war.won, "lost": war.lost}),
            causes: vec![war.annal],
            ..Default::default()
        };
        self.note(record);
        self.tribute(year, x, how);
    }

    // ── strain, risings, splits, falls ──
    pub(crate) fn unrest(&mut self, r: usize, amount: f64, aid: Option<usize>, year: i64) {
        if amount <= 0.0 || self.realms[r].ended.is_some() {
            return;
        }
        let realm = &mut self.realms[r];
        realm.unrest += amount;
        if let Some(aid) = aid {
            realm.strains.push((aid, round_to(amount, 4), year));
            let extra = realm.strains.len().saturating_sub(12);
            realm.strains.drain(..extra);
        }
    }

    fn strain(&mut self, w: &World, year: i64, now: &mut Now) {
        let decay = exp(-EVERY as f64 / UNREST_YEARS);
        let mut r = 0;
        while r < self.realms.len() {
            self.strain_realm(w, year, r, decay, now);
            r += 1;
        }
    }

    fn strain_realm(&mut self, w: &World, year: i64, r: usize, decay: f64, now: &mut Now) {
        if self.realms[r].ended.is_some() {
            return;
        }
        let capital = self.realms[r].capital;
        if now.towns.towns[capital].abandoned >= 0 || self.owner[capital] != r as i64 {
            self.move_capital(w, year, r, now, Vec::new(), "abandoned");
            if self.realms[r].ended.is_some() {
                return;
            }
        }
        let members = self.members(r);
        let ruler = self.realms[r].ruler;
        let ability = ruler.map_or(0.3, |x| self.rulers[x].ability());
        let justice = ruler.map(|x| self.rulers[x].traits[JUSTICE_T]);
        let species = self.realms[r].species;
        let folk = self.folk[species];
        let pm = self.politics.map(|_| (self.mods(r), self.order_strain(r)));
        let realm = &mut self.realms[r];
        realm.unrest = realm.unrest * decay * (1.0 - ABLE_CALM * ability) * (1.0 - folk.unity);
        match pm {
            Some((m, (factor, add))) => {
                realm.unrest = realm.unrest * m.fade * factor + add;
                realm.unrest +=
                    SPAN_STRAIN * pow(members.len() as f64 / (SPAN_TOWNS * folk.span * m.span), SPAN_POWER);
            }
            None => realm.unrest += SPAN_STRAIN * pow(members.len() as f64 / (SPAN_TOWNS * folk.span.max(1e-9)), SPAN_POWER),
        }
        let pm = pm.map(|x| x.0);
        realm.unrest += DECLINE * (1.0 - cohesion(realm, year));
        realm.unrest += YOUNG_STRAIN * exp(-((year - realm.founded) as f64) / YOUNG_YEARS);
        // loyalty
        let cap = realm.capital;
        let (unrest, lang, faith) = (realm.unrest, realm.lang_id, realm.faith);
        let cap_row = now.towns.towns[cap].row;
        for &i in &members {
            let town = &now.towns.towns[i];
            let mut target = LOYAL_BASE - LOYAL_KM * pm.map_or(1.0, |m| m.dist) * km(w, cap_row, town.row) / 1000.0;
            if town.species != species {
                target -= LOYAL_SPECIES;
            } else {
                let li = now.namer.language(town.species, town.row);
                if li != lang {
                    target -= if kin(now.namer, li, lang) { LOYAL_TONGUE } else { LOYAL_FAMILY };
                }
            }
            let f = i64::from(self.belief.held[i]);
            if faith >= 0 && f >= 0 && f != faith {
                target -= LOYAL_FAITH * pm.map_or(1.0, |m| m.faith);
            }
            target -= LOYAL_UNREST * unrest.min(1.5);
            if let Some(justice) = justice {
                target += LOYAL_JUST * (justice - 0.5) * 2.0;
            }
            target += 0.15 * ((year - self.joined[i]) as f64 / LOYAL_YEARS).min(1.0);
            self.loyal[i] += LOYAL_MOVE * (target - self.loyal[i]);
        }
        self.loyal[cap] = self.loyal[cap].max(0.9);
        // coups
        if self.realms[r].unrest > COUP_AT && self.realms[r].ruler.is_some() {
            let u = Draws::new(self.seed, "realms.coup", year, 0).uniform(r as u64);
            if u < COUP * (1.0 - COUP_ABLE * ability) * pm.map_or(1.0, |m| m.coup) {
                let causes = recent(&self.realms[r], year, 2);
                let first = self.annals.log.len();
                self.ruler_dies(year, r, "overthrown", causes, None, now);
                self.realms[r].unrest *= 0.8;
                if self.politics.is_some() {
                    // a new order, or a strongman
                    self.after_overthrow(w, year, r, vec![first], now);
                }
            }
        }
        self.risings(w, year, r, &members, now);
        if self.realms[r].ended.is_some() {
            return;
        }
        // splits and falls
        if self.realms[r].unrest > FALL_AT {
            let draws = Draws::new(self.seed, "realms.fall", year, 0);
            let u = [draws.uniform((r * 2) as u64), draws.uniform((r * 2 + 1) as u64)];
            if u[0] < 0.15 + 0.5 * (self.realms[r].unrest - FALL_AT) {
                let members = self.members(r);
                let causes = recent(&self.realms[r], year, 3);
                let worn = 1.0 - cohesion(&self.realms[r], year);
                if members.len() >= 4 && u[1] >= 0.2 + 0.6 * worn {
                    self.split(w, year, r, &members, now, causes, "civil war");
                } else {
                    self.fall(w, year, r, "collapse", now, causes);
                }
            }
        }
    }

    fn risings(&mut self, w: &World, year: i64, r: usize, members: &[usize], now: &mut Now) {
        let capital = self.realms[r].capital;
        let cand: Vec<usize> = members
            .iter()
            .copied()
            .filter(|&i| {
                i != capital && self.loyal[i] < RISE_AT && year - self.joined[i] >= GRACE && standing(i, now.towns)
            })
            .collect();
        if cand.is_empty() {
            return;
        }
        let rise = Draws::new(self.seed, "realms.rise", year, 0);
        let wins = Draws::new(self.seed, "realms.rise_win", year, 0);
        let mut freed: Vec<(usize, usize)> = Vec::new();
        for i in cand {
            let u = rise.uniform((i * 4 + 1) as u64);
            let mut p =
                RISE * (RISE_AT - self.loyal[i]) / RISE_AT * (1.0 + self.realms[r].unrest) * EVERY as f64 / 5.0;
            if self.politics.is_some() {
                p *= self.mods(r).rise;
            }
            if u >= p {
                continue;
            }
            let (row, species) = (now.towns.towns[i].row, now.towns.towns[i].species);
            let rebels = LEVY * 3.0 * town_people(i, now.towns) * self.folk[species].warlike;
            let garrison =
                self.might(w, r, row, now.towns) / self.quality_scale(w, r, row, now.towns).max(1e-9) * 0.5;
            let odds = if rebels + garrison > 0.0 { rebels / (rebels + garrison) } else { 1.0 };
            if u >= p * (RISE_ODDS * odds).min(1.0) {
                continue; // (the same draw: a hopeless rising is rarely tried)
            }
            let win = wins.uniform((i * 4 + 2) as u64) < odds;
            let rows = country(w, row);
            let dead = CIVIL_DEATH * self.people_in(&now.peoples.people.pop, &rows);
            self.pend(year + 1, rows, CIVIL_DEATH, RAVAGE * 0.5, year + EVERY);
            self.dead_war += dead;
            let record = Record {
                year,
                kind: "rising",
                realms: vec![r],
                settlements: vec![i],
                rulers: self.realms[r].ruler.into_iter().collect(),
                figures: json!({"outcome": if win { "freed" } else { "crushed" }, "dead": whole(dead),
                                "loyalty": round_to(self.loyal[i], 2)}),
                causes: recent(&self.realms[r], year, 1),
                why: self.grievances(w, r, i, now),
                ..Default::default()
            };
            let aid = self.note(record);
            if win {
                freed.push((i, aid));
                self.unrest(r, LOST_TOWN, Some(aid), year);
            } else {
                self.loyal[i] = 0.45;
                if let Some(x) = self.realms[r].ruler {
                    self.rulers[x].deeds.crushed += 1;
                    self.maybe_sack(year, r, i, now, vec![aid], None, false, None);
                }
            }
        }
        for &(i, _) in &freed {
            (self.owner[i], self.lost_by[i], self.taken_by[i]) = (-1, r as i64, -1);
        }
        // a freed town big enough rules the freed towns it trades with, as a new realm
        let mut done = HashSet::new();
        for &(i, aid) in &freed {
            if done.contains(&i) || now.towns.towns[i].size < FOUND_SIZE * 0.5 {
                continue;
            }
            let with_it: Vec<usize> = self.near[i]
                .iter()
                .copied()
                .filter(|j| freed.iter().any(|f| f.0 == *j) && !done.contains(j))
                .collect();
            done.insert(i);
            done.extend(with_it.iter().copied());
            self.new_realm(w, year, i, &with_it, Some(r), vec![aid], "rising", "rebel", now);
        }
    }

    fn grievances(&self, w: &World, r: usize, i: usize, now: &Now) -> Vec<String> {
        let realm = &self.realms[r];
        let town = &now.towns.towns[i];
        let mut out: Vec<String> = Vec::new();
        if town.species != realm.species {
            out.push("other species".into());
        }
        let f = i64::from(self.belief.held[i]);
        if realm.faith >= 0 && f >= 0 && f != realm.faith {
            out.push("other faith".into());
        }
        if km(w, now.towns.towns[realm.capital].row, town.row) > 800.0 {
            out.push("far from the capital".into());
        }
        if realm.unrest > 0.5 {
            out.push("turmoil".into());
        }
        if self.taken_by[i] == r as i64 && self.year - self.joined[i] <= CONQUERED_YEARS {
            out.push("conquered".into());
        }
        if out.is_empty() {
            out.push("hard rule".into());
        }
        out
    }

    #[allow(clippy::too_many_arguments)]
    fn split(&mut self, w: &World, year: i64, r: usize, members: &[usize], now: &mut Now, causes: Vec<usize>,
             why: &str) {
        let cap = self.realms[r].capital;
        let others: Vec<usize> = members.iter().copied().filter(|&i| i != cap).collect();
        let towns = &now.towns.towns;
        let score = |i: usize| towns[i].size * (1.2 - self.loyal[i]);
        let Some(rival) =
            others.iter().copied().max_by(|&x, &y| score(x).total_cmp(&score(y)).then(y.cmp(&x)))
        else {
            return;
        };
        let (rrow, crow) = (towns[rival].row, towns[cap].row);
        let going: Vec<usize> = others
            .into_iter()
            .filter(|&i| i != rival && km(w, rrow, towns[i].row) < km(w, crow, towns[i].row))
            .collect();
        for i in std::iter::once(rival).chain(going.iter().copied()) {
            (self.owner[i], self.taken_by[i]) = (-1, -1);
        }
        let nr = self.new_realm(w, year, rival, &going, Some(r), causes, why, "rebel", now);
        for i in std::iter::once(rival).chain(going.iter().copied()) {
            self.loyal[i] = 0.7;
        }
        self.realms[r].unrest *= 0.5;
        self.realms[r].strains.clear();
        if !self.realms[r].order.regime.is_empty() {
            self.realms[r].order.setback = year;
        }
        self.realms[nr].unrest = 0.2;
    }

    fn fall(&mut self, w: &World, year: i64, r: usize, how: &str, now: &mut Now, causes: Vec<usize>) {
        if self.realms[r].ended.is_some() {
            return;
        }
        let members = self.members(r);
        self.realms[r].ended = Some(year);
        self.realms[r].end = Some(how.to_string());
        if let Some(union) = self.realms[r].union.take() {
            // the other crown goes on alone
            if self.realms[union.with].union.as_ref().is_some_and(|u| u.with == r) {
                self.realms[union.with].union = None;
            }
        }
        let realm = &self.realms[r];
        let record = Record {
            year,
            kind: "realm_fell",
            realms: vec![r],
            settlements: members.clone(),
            rulers: realm.ruler.into_iter().collect(),
            figures: json!({"how": how, "years": year - realm.founded, "towns": members.len(),
                            "peak_towns": realm.peak_towns, "peak_year": realm.peak_year,
                            "worn": round_to(1.0 - cohesion(realm, year), 2)}),
            causes,
            ..Default::default()
        };
        let aid = self.note(record);
        if let Some(rid) = self.realms[r].ruler {
            self.rulers[rid].epithet = self.epithet(rid, r);
            let ruler = &mut self.rulers[rid];
            ruler.end.get_or_insert_with(|| "realm fell".to_string());
            ruler.reign_end = Some(year); // (alive, but no longer ruling: dies later)
            if ruler.died.is_none() {
                self.deposed.push(rid);
            }
        }
        for &i in &members {
            (self.owner[i], self.taken_by[i]) = (-1, -1);
            self.lost_by[i] = r as i64;
        }
        for x in self.at_war(r) {
            self.peace(year, x, "fell");
        }
        self.realms[r].ruler = None;
        if how == "collapse" {
            self.fragments(w, year, r, &members, now, aid);
        }
    }

    /// The great towns of a fallen realm become realms of their own, each with the freed towns it trades with
    /// (biggest first).
    fn fragments(&mut self, w: &World, year: i64, r: usize, members: &[usize], now: &mut Now, aid: usize) {
        let mut left: BTreeSet<usize> = members.iter().copied().filter(|&i| standing(i, now.towns)).collect();
        let mut order = members.to_vec();
        let towns = &now.towns.towns;
        order.sort_by(|&x, &y| towns[y].size.total_cmp(&towns[x].size).then(x.cmp(&y)));
        for i in order {
            if !left.contains(&i) || now.towns.towns[i].size < FOUND_SIZE * 0.5 {
                continue;
            }
            let with_it: Vec<usize> =
                self.near[i].iter().copied().filter(|&j| left.contains(&j) && j != i).collect();
            left.remove(&i);
            with_it.iter().for_each(|j| {
                left.remove(j);
            });
            let nr = self.new_realm(w, year, i, &with_it, Some(r), vec![aid], "fall", "rebel", now);
            self.realms[nr].unrest = 0.2;
        }
    }

    /// A member is lost (abandoned): the realm goes on, moves its capital, or ends.
    fn leave(&mut self, w: &World, year: i64, i: usize, r: usize, now: &mut Now) {
        (self.owner[i], self.taken_by[i]) = (-1, -1);
        if self.realms[r].ended.is_none() && i == self.realms[r].capital {
            let record = self
                .annals
                .about_settlement(i)
                .iter()
                .rev()
                .find(|&&x| self.annals.log[x].kind == "abandoned")
                .copied();
            self.move_capital(w, year, r, now, record.into_iter().collect(), "abandoned");
        }
    }

    // ── faith of realms ──
    fn keep_faith(&mut self, year: i64) {
        for r in 0..self.realms.len() {
            if self.realms[r].ended.is_some() {
                continue;
            }
            let f = i64::from(self.belief.held[self.realms[r].capital]);
            let old = self.realms[r].faith;
            if f == old {
                continue;
            }
            self.realms[r].faith = f;
            if f < 0 {
                continue;
            }
            let ruler = self.realms[r].ruler;
            if let Some(x) = ruler {
                self.rulers[x].deeds.converted += 1;
            }
            let record = Record {
                year,
                kind: "converted",
                realms: vec![r],
                faiths: std::iter::once(f).chain(Some(old).filter(|&o| o >= 0)).map(|x| x as usize).collect(),
                settlements: vec![self.realms[r].capital],
                rulers: ruler.into_iter().collect(),
                ..Default::default()
            };
            self.note(record);
        }
    }

    fn figures(&mut self, w: &World, year: i64, now: &mut Now) {
        let mut total: f64 = now.peoples.people.pop.iter().sum();
        if total == 0.0 {
            total = 1.0;
        }
        let mut r = 0;
        while r < self.realms.len() {
            if self.realms[r].ended.is_none() {
                let members = self.members(r);
                if members.is_empty() {
                    let causes = recent(&self.realms[r], year, 2);
                    self.fall(w, year, r, "dwindled", now, causes);
                } else {
                    let people = self.people_of(r);
                    let realm = &mut self.realms[r];
                    (realm.towns, realm.people) = (members.len(), people.round_ties_even());
                    realm.share = round_to(people / total, 4);
                    let called = title(realm);
                    if realm.titles.last().is_none_or(|t| t.1 != called) {
                        realm.titles.push((year, called.to_string()));
                    }
                    if members.len() > realm.peak_towns || people > realm.peak_people {
                        realm.peak_towns = realm.peak_towns.max(members.len());
                        if people > realm.peak_people {
                            (realm.peak_people, realm.peak_year) = (people.round_ties_even(), year);
                        }
                    }
                }
            }
            r += 1;
        }
    }

    // ── forced happenings ──
    /// Refused quietly if it can no longer be (the realm ended or the town was forsaken): the annals say so.
    fn command(&mut self, w: &World, command: &Command, year: i64, now: &mut Now) {
        let told = match *command {
            Command::Unrest { realm, amount } => json!({"type": "unrest", "realm": realm, "amount": amount}),
            Command::War { realm, against } => json!({"type": "war", "realm": realm, "against": against}),
            Command::Prophet { settlement } => json!({"type": "prophet", "settlement": settlement}),
        };
        let void = |realms: Vec<usize>, why: Option<&str>| {
            let figures = match why {
                Some(why) => json!({"command": told, "why": why}),
                None => json!({"command": told}),
            };
            Record { year, kind: "command_void", realms, figures, ..Default::default() }
        };
        let gone = |this: &Realms, r: usize| r >= this.realms.len() || this.realms[r].ended.is_some();
        match *command {
            Command::Unrest { realm, amount } => {
                if gone(self, realm) {
                    self.note(void(Vec::new(), None));
                    return;
                }
                let aid = self.note(Record {
                    year,
                    kind: "unrest",
                    realms: vec![realm],
                    figures: json!({"amount": amount}),
                    why: vec!["forced".into()],
                    ..Default::default()
                });
                self.unrest(realm, amount, Some(aid), year);
            }
            Command::War { realm: a, against: b } => {
                if a == b || gone(self, a) || gone(self, b) {
                    self.note(void(Vec::new(), None));
                } else if self.warring(a, b) {
                    self.note(void(vec![a, b], Some("at war")));
                } else {
                    let (x, y) = (a as i64, b as i64);
                    let touch = now.trade.is_some_and(|(routes, _)| {
                        routes.iter().any(|t| {
                            let (p, q) = (self.owner[t.a], self.owner[t.b]);
                            (p == x && q == y) || (p == y && q == x)
                        })
                    });
                    if !touch {
                        // (no route joins their towns: no front to fight on)
                        self.note(void(vec![a, b], Some("no border")));
                    } else {
                        self.declare(year, a, b, vec!["forced".into()], Vec::new(), true);
                    }
                }
            }
            Command::Prophet { settlement: i } => {
                let towns = &now.towns.towns;
                if i >= towns.len() || towns[i].abandoned >= 0 || !self.belief.enabled {
                    self.note(void(Vec::new(), None));
                    return;
                }
                self.belief.grow(towns.len());
                let realms: Vec<(i64, Option<f64>)> = self
                    .realms
                    .iter()
                    .map(|x| (x.faith, x.ruler.map(|r| self.rulers[r].traits[ZEAL_T])))
                    .collect();
                let turn = Turn {
                    every: EVERY,
                    rate: self.rate,
                    towns,
                    routes: now.trade.map_or(&[], |t| t.0),
                    owner: &self.owner,
                    realms: &realms,
                    hard: &self.hard,
                    magic: now.magic.filter(|_| self.magic_on),
                };
                self.belief.found(w, year, i, &turn, None, 0.0, true, None, now.namer, &mut self.annals);
            }
        }
    }

    // ── language ──
    /// (from community, to community, strength): the rulers' tongue to their subjects', and a faith's first tongue to
    /// the towns that keep it; summed per pair, at most 1, sorted.
    pub fn contacts(&self, comm: &[i32], towns: &Settlements) -> Vec<(i32, i32, f64)> {
        if !self.enabled {
            return Vec::new();
        }
        let l = self.l;
        let species = comm.len() / l;
        let mut out: BTreeMap<(i32, i32), f64> = BTreeMap::new();
        let mut spread = |src: i32, row: usize, strength: f64| {
            for s in 0..species {
                let c = comm[s * l + row];
                if c >= 0 && c != src {
                    let held = out.entry((src, c)).or_insert(0.0);
                    *held = (*held + strength).min(1.0);
                }
            }
        };
        for (r, realm) in self.realms.iter().enumerate().filter(|x| x.1.ended.is_none()) {
            let src = comm[realm.species * l + towns.towns[realm.capital].row];
            if src < 0 {
                continue;
            }
            for i in self.members(r) {
                if i != realm.capital && towns.towns[i].abandoned < 0 {
                    spread(src, towns.towns[i].row, RULE_CONTACT);
                }
            }
        }
        for (f, faith) in self.belief.faiths.iter().enumerate().filter(|x| x.1.ended.is_none()) {
            let src = comm[faith.species * l + faith.row];
            if src < 0 {
                continue;
            }
            for (i, &held) in self.belief.held.iter().enumerate() {
                if held == f as i32 && towns.towns[i].abandoned < 0 {
                    spread(src, towns.towns[i].row, FAITH_CONTACT);
                }
            }
        }
        out.into_iter().map(|((a, b), v)| (a, b, v)).collect()
    }
}

/// Land sinking or rising, as the realms' annals tell it.
pub struct Sundering {
    pub event: usize,
    pub how: String,
    pub rows: Vec<usize>,
    pub towns: Vec<usize>,
    pub name: String,
    pub fled: Value,
    pub deaths: Value,
}

/// Whether two languages are of one family.
fn kin(namer: &dyn Namer, a: i64, b: i64) -> bool {
    a >= 0 && b >= 0 && namer.family(a) == namer.family(b)
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Folk { warlike, found_size, found_farming, unity, span, lifespan, affinity });
crate::snap_struct!(Realm { name, meaning, species, lang_id, language, capital, first_capital, founded, ended, end, parent, ruler, rulers, faith, unrest, strains, renewed, peak_towns, peak_people, peak_year, towns, people, share, wars, titles, order, union, confed });
crate::snap_struct!(Pretender { name, meaning, born, death_age, traits });
crate::snap_struct!(Union { with, since, senior, annal });
crate::snap_struct!(Deeds { won, lost, sacked, razed, crushed, wars, joined, capital_lost, converted });
crate::snap_struct!(Ruler { name, meaning, number, realm, house, born, crowned, died, end, reign_end, how, traits, death_age, deeds, epithet, species, skill, twin });
crate::snap_struct!(War { a, b, began, ended, annal, turns, won, lost, taken, dead, outcome, why, hired });
crate::snap_struct!(Pending { when, rows, share, ravage, until });
crate::snap_struct!(Blow { kept, event, worst, kind });
crate::snap_struct!(Reach { event, kind, rows, weight, path, everywhere });
crate::snap_struct!(Naming { year, name, meaning, language });
crate::snap_struct!(Land { row_realm, people, tech, field, arms, wealth });
crate::snap_struct!(Realms { seed, enabled, confed, rate, war_rate, magic_on, folk, l, politics, characters, belief, annals, realms, rulers, wars, owner, loyal, joined, lost_by, taken_by, deposed, pending, shocks, hard, seen, named, alive, back, dead_war, year, land, near });
crate::snap_struct!(Sundering { event, how, rows, towns, name, fled, deaths });
