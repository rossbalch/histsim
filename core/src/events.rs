//! Events: what happens to the land from outside the yearly rules, and the log of it (legacy/python/histsim/sim/events.py, where
//! the rules are told). Every event starts from a command: the user's, chance's or the director's. Not here: reading
//! a command from the user, and `sites` for the window (stage 6); places' own names (stage 5).

use std::cmp::Reverse;
use std::collections::{BTreeMap, BinaryHeap, HashMap};
use std::rc::Rc;

use serde_json::{json, Map, Value};

use crate::bundle::Bundle;
use crate::magic::Magic;
use crate::maths::{acos, cos, exp, expm1, log, pow, sin};
use crate::peoples::Conditions;
use crate::rng::Draws;
use crate::scenario::Scenario;
use crate::settlements::{Cause, Settlements};
use crate::trade::Route;
use crate::world::World;

pub const TYPES: [&str; 9] = ["eruption", "curse_winter", "wild_surge", "drought", "plague", "earthquake", "tsunami",
                              "flood", "sundering"];
const SITES_MAX: usize = 40;
const SITES_APART_KM: f64 = 400.0;
const ERUPTION: usize = 0;
const CURSE: usize = 1;
const SURGE: usize = 2;
const DROUGHT: usize = 3;
const PLAGUE: usize = 4;
const QUAKE: usize = 5;
const TSUNAMI: usize = 6;
const FLOOD: usize = 7;
const SUNDER: usize = 8;

type Four = [f64; 4];

const ERUPTION_RATE: f64 = 0.0008;
const VENT_MIN: f64 = 0.2;
const VENT_APART_KM: f64 = 150.0;
const VOLCANIC_MIN: f64 = 0.05;
const SNAP_KM: f64 = 300.0;
const KILL_KM: Four = [12.0, 25.0, 50.0, 100.0];
const KILL: Four = [0.02, 0.08, 0.30, 0.60];
const ASH_KM: Four = [80.0, 200.0, 500.0, 1200.0];
const ASH_WIDTH: f64 = 0.3;
const ASH_BASE_KM: f64 = 30.0;
const ASH_UPWIND: f64 = 0.15;
const ASH_CUT: Four = [0.3, 0.5, 0.75, 0.9];
const ASH_YEARS: Four = [0.8, 1.2, 2.0, 3.0];
const COOL_C: Four = [0.0, 0.0, 0.6, 1.8];
const COOL_YEARS: f64 = 1.5;
const POLAR: (f64, f64) = (0.5, 1.6);
const WILD_HARM: f64 = 0.6;
const COLD_WILD: f64 = 0.5;
const CURSE_RATE: f64 = 0.010;
const CURSE_KM: Four = [250.0, 400.0, 650.0, 1000.0];
const CURSE_C: Four = [3.0, 5.0, 7.0, 10.0];
const CURSE_YEARS: [i64; 4] = [2, 4, 6, 9];
const CURSE_KILL: Four = [0.005, 0.01, 0.02, 0.04];
const CURSE_WILD: f64 = 0.7;
const SURGE_RATE: f64 = 0.016;
const SURGE_KM: Four = [40.0, 80.0, 150.0, 250.0];
const SURGE_KILL: Four = [0.08, 0.2, 0.4, 0.6];
const SURGE_CUT: f64 = 0.6;
const SURGE_YEARS: Four = [1.0, 2.0, 3.0, 4.0];
const SURGE_SCAR: Four = [0.1, 0.2, 0.3, 0.45];
const SURGE_DEAD: f64 = 0.35;
const DROUGHT_RATE: f64 = 0.002;
const DROUGHT_KM: Four = [250.0, 400.0, 650.0, 1000.0];
const DROUGHT_RAIN: Four = [0.8, 0.7, 0.6, 0.5];
const DROUGHT_YEARS: [i64; 4] = [1, 2, 3, 5];
const DROUGHT_SWING: f64 = 0.4;
const DROUGHT_WILD: f64 = 0.7;
const PLAGUE_RATE: f64 = 6.0e-6;
const PLAGUE_REF: f64 = 10000.0;
const PLAGUE_MIN: f64 = 1000.0;
const PLAGUE_TRADE: f64 = 2.0;
const PLAGUE_LETHAL: Four = [0.04, 0.10, 0.22, 0.45];
const PLAGUE_CROWD_REF: f64 = 5000.0;
const PLAGUE_CROWD: (f64, f64, f64) = (0.25, 0.5, 2.0);
const PLAGUE_COUNTRY: f64 = 0.5;
const PLAGUE_SPREAD: Four = [0.12, 0.25, 0.4, 0.6];
const PLAGUE_HOPS: usize = 3;
const PLAGUE_HOP_FADE: f64 = 0.6;
const PLAGUE_INFECTIOUS: i64 = 2;
const PLAGUE_MAX_YEARS: i64 = 40;
const PLAGUE_CROSS: Four = [0.15, 0.25, 0.35, 0.5];
const PLAGUE_SNAP_KM: f64 = 150.0;
const RESIST: f64 = 0.8;
const RESIST_YEARS: f64 = 60.0;
const RESIST_MIN: f64 = 0.01;
const PLAGUE_WORDS: [&str; 10] = ["Red", "Grey", "Sweating", "Black", "Coughing", "Spotted", "Wasting", "Burning",
                                  "Pale", "Shaking"];
const PLAGUE_NOUNS: [&str; 4] = ["Death", "Plague", "Sickness", "Fever"];
const FAULT_WEIGHT: [(&str, f64); 7] = [("ridge", 0.35), ("transform", 0.8), ("trench", 1.0), ("subduct", 1.0),
                                        ("arc", 0.9), ("overriding", 0.9), ("collision", 0.8)];
const FAULT_KM: f64 = 250.0;
const FAULT_PASSES: usize = 8;
const FAULT_VOLCANO: f64 = 0.5;
const QUAKE_RATE: f64 = 0.009;
const QUAKE_KM: Four = [35.0, 70.0, 130.0, 220.0];
const QUAKE_KILL: Four = [0.005, 0.03, 0.10, 0.22];
const QUAKE_TOWN: f64 = 1.5;
const QUAKE_CUT: Four = [0.05, 0.15, 0.3, 0.45];
const QUAKE_YEARS: f64 = 0.7;
const QUAKE_FALL: Four = [0.0, 0.05, 0.25, 0.6];
const QUAKE_WORDS: [&str; 4] = ["The Tremor of", "The Earthquake of", "The Great Earthquake of", "The Shattering of"];
const SEA_FAULT_KM: f64 = 400.0;
const TSUNAMI_RATE: f64 = 0.009;
const TSUNAMI_FROM_QUAKE: Four = [0.0, 0.08, 0.35, 0.7];
const TSUNAMI_SEA_FAULT: f64 = 0.3;
const TSUNAMI_KM: Four = [120.0, 300.0, 700.0, 1500.0];
const TSUNAMI_LOW_M: f64 = 400.0;
const TSUNAMI_KILL: Four = [0.02, 0.06, 0.15, 0.3];
const TSUNAMI_TOWN: f64 = 2.0;
const TSUNAMI_CUT: Four = [0.15, 0.3, 0.45, 0.6];
const TSUNAMI_YEARS: f64 = 1.2;
const TSUNAMI_FALL: Four = [0.0, 0.05, 0.2, 0.4];
const TSUNAMI_SNAP_KM: f64 = 500.0;
const TSUNAMI_WORDS: [&str; 4] = ["The Wave of", "The Great Wave of", "The Black Wave of", "The Wall of Water at"];
const OCEAN_KM: f64 = 2500.0;
const FLOOD_Q: f64 = 300.0;
const FLAT_SLOPE: f64 = 12.0;
const LOW_M: f64 = 1500.0;
const FLOOD_RATE: f64 = 0.006;
const FLOOD_WET_SD: f64 = 0.6;
const FLOOD_KM: Four = [60.0, 140.0, 280.0, 500.0];
const FLOOD_UP: f64 = 0.25;
const FLOOD_SPREAD: f64 = 0.4;
const FLOOD_KILL: Four = [0.002, 0.006, 0.015, 0.03];
const FLOOD_TOWN: f64 = 1.0;
const FLOOD_CUT: Four = [0.3, 0.45, 0.6, 0.75];
const FLOOD_SILT: f64 = 0.08;
const FLOOD_FALL: Four = [0.0, 0.0, 0.05, 0.15];
const FLOOD_SNAP_KM: f64 = 300.0;
const FLOOD_WORDS: [&str; 4] = ["The Flood of", "The High Water of", "The Great Flood of", "The Deluge of"];
const SUNDER_RATE: f64 = 4.5e-4;
const SUNDER_MAGIC: f64 = 0.5;
const SUNDER_KM: Four = [40.0, 80.0, 140.0, 220.0];
const SINK_HIGH_M: f64 = 2500.0;
const SINK_SCORE: f64 = 0.45;
const SINK_KILL: Four = [0.15, 0.25, 0.35, 0.5];
const SHAKE_KILL: Four = [0.002, 0.005, 0.01, 0.02];
const SHAKE_CUT: Four = [0.05, 0.1, 0.15, 0.2];
const RISE_HOP_KM: Four = [100.0, 150.0, 220.0, 280.0];
const RISE_SHARE: f64 = 0.35;
const SUNDER_SNAP_KM: f64 = 600.0;
const SINK_WORDS: [&str; 4] = ["The Sinking of", "The Sinking of", "The Drowning of", "The Sundering of"];
const RISE_WORDS: [&str; 4] = ["The Rising of", "The Rising of", "The Upheaval of", "The Raising of"];
const TOWN_NAME_KM: f64 = 80.0;
const DIRECTOR_START: i64 = 300;
const DIRECTOR_CHANCE: f64 = 1.0 / 150.0;
const DIRECTOR_SIZES: Four = [0.0, 0.2, 0.5, 0.3];
const QUIET_YEARS: i64 = 300;
const BLOW_SIZE: i64 = 4;
const BLOW_PEOPLE: i64 = 100_000;
const VENT_REACH_KM: f64 = 400.0;
const WEIGHT_MIN: f64 = 0.02;
const AFFECTED_MIN: f64 = 0.1;
const FADE_END: f64 = 0.03;
const TILE_DEG: f64 = 10.0;
const SETTLED_EMPTY: f64 = 0.05;
const SETTLED_REF: f64 = 0.3;
use crate::maths::EARTH_KM;
const SYLLABLES: [&str; 30] = ["ka", "ra", "vo", "thu", "mel", "dor", "an", "is", "gal", "bre", "um", "tor", "sha",
                               "en", "lo", "kir", "va", "zun", "el", "mor", "ty", "hal", "ost", "ri", "nar", "gu",
                               "fen", "da", "ul", "sor"];
const CURSE_WORDS: [&str; 10] = ["Grey", "Long", "Iron", "White", "Hungry", "Silent", "Bitter", "Pale", "Black",
                                 "Howling"];
const SURGE_WORDS: [&str; 8] = ["Wild", "Burning", "Singing", "Breaking", "Bright", "Shattering", "Weeping", "Green"];

fn sizes(kind: usize) -> Four {
    match kind {
        ERUPTION => [0.55, 0.28, 0.13, 0.04],
        CURSE => [0.45, 0.33, 0.17, 0.05],
        SURGE => [0.5, 0.3, 0.15, 0.05],
        DROUGHT => [0.35, 0.30, 0.23, 0.12],
        PLAGUE => [0.50, 0.30, 0.15, 0.05],
        QUAKE => [0.40, 0.32, 0.20, 0.08],
        TSUNAMI => [0.3, 0.35, 0.25, 0.1],
        FLOOD => [0.35, 0.35, 0.2, 0.1],
        _ => [0.25, 0.35, 0.28, 0.12],
    }
}

fn magical(kind: usize) -> bool {
    kind == CURSE || kind == SURGE
}

fn unit(x: f64) -> f64 {
    x.clamp(0.0, 1.0)
}

/// Index chosen by one uniform draw from weights (they need not sum to 1).
fn pick(weights: &[f64], u: f64) -> usize {
    let total: f64 = weights.iter().sum();
    let mark = u * total;
    let mut run = 0.0;
    weights
        .iter()
        .position(|w| {
            run += w;
            run > mark
        })
        .unwrap_or(weights.len() - 1)
}

/// Years until exp(-t / tau) falls to FADE_END.
fn years(tau: f64) -> i64 {
    ((tau * log(1.0 / FADE_END)).ceil() as i64).max(1)
}

fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

fn angle(a: [f64; 3], b: [f64; 3]) -> f64 {
    acos(dot(a, b).clamp(-1.0, 1.0))
}

fn rounded(x: f64, places: i32) -> f64 {
    let scale = pow(10.0, places as f64);
    (x * scale).round_ties_even() / scale
}

fn whole(x: f64) -> i64 {
    x.round_ties_even() as i64
}

/// Something asked for: by the user, by chance or by the director.
#[derive(Debug, Clone, Default)]
pub struct Command {
    pub kind: usize,
    pub row: Option<usize>,
    /// (lat, lon), degrees
    pub at: Option<(f64, f64)>,
    /// 1 to 4
    pub size: Option<i64>,
    pub month: Option<i64>,
    pub settlement: Option<usize>,
    /// a sundering told how: true to rise
    pub rise: Option<bool>,
    pub wetness: Option<f64>,
    /// why the director did it
    pub why: Option<&'static str>,
}

#[derive(Debug, Clone, Default)]
pub struct Active {
    pub id: usize,
    pub kind: usize,
    pub row: usize,
    pub size: i64,
    pub month: i64,
    pub start: i64,
    pub end: i64,
    pub killed: f64,
    pub starved: f64,
    pub cooling_deaths: Option<f64>,
    pub births_lost: Option<f64>,
    pub new_vent: bool,
    pub settlement: Option<usize>,
    pub rise: Option<bool>,
    pub wetness: Option<f64>,
    /// per species, for a plague
    pub susceptible: Vec<f64>,
    pub sink: Vec<usize>,
    /// (sinking row, where its people flee, or -1)
    pub flee: Vec<(usize, i64)>,
    pub raise: Vec<(usize, usize)>,
    pub up: Vec<usize>,
}

/// A place a plague has struck.
#[derive(Debug, Clone)]
pub struct Step {
    pub year: i64,
    pub settlement: Option<usize>,
    pub from: Option<usize>,
    pub row: usize,
}

#[derive(Debug, Clone, Default)]
pub struct Event {
    pub id: usize,
    pub kind: usize,
    pub year: i64,
    pub month: i64,
    pub lat: f64,
    pub lon: f64,
    pub row: usize,
    pub radius_km: f64,
    pub size: i64,
    pub origin: &'static str,
    pub causes: Vec<Value>,
    pub effects: Map<String, Value>,
    pub name: String,
    pub ended: Option<i64>,
    pub settlement: Option<usize>,
    pub rise: Option<bool>,
    pub rows: Vec<usize>,
    pub path: Vec<Step>,
    pub towns: Vec<usize>,
}

/// Where an event reaches.
#[derive(Debug, Clone, Default)]
pub struct Foot {
    pub rows: Vec<usize>,
    pub weight: Vec<f64>,
    /// eruptions: share killed outright, per row of `rows`
    pub kill: Vec<f64>,
}

/// Land to change at the end of the year (a sundering).
#[derive(Debug, Clone)]
pub struct Change {
    pub event: usize,
    pub rise: bool,
    pub sink: Vec<usize>,
    pub flee: Vec<(usize, i64)>,
    pub raise: Vec<(usize, usize)>,
    pub up: Vec<usize>,
}

/// What a year of events looks at and changes outside itself.
pub struct Env<'a> {
    pub bundle: &'a Bundle,
    pub w: &'a World,
    pub magic: &'a mut Magic,
    pub towns: Option<&'a mut Settlements>,
    pub routes: Option<&'a [Route]>,
    /// (species, rows) people at the start of the year
    pub pop: &'a [f64],
}

struct Harm {
    active: usize,
    /// None: every row
    rows: Option<Rc<Vec<usize>>>,
    harm: Vec<f64>,
    /// counted as deaths of the cold of an eruption, not of hunger
    cooling: bool,
}

/// (changes along an axis, ratios per case and row)
type Table = (Vec<f64>, Vec<Vec<f64>>);

pub struct Events {
    seed: i64,
    species: usize,
    rows: usize,
    pub rate: [f64; 9],
    pub director: bool,
    magic_on: bool,
    pub log: Vec<Event>,
    pub active: Vec<Active>,
    pub quiet_until: i64,
    pub year: i64,
    /// row -> (resistance to plague, year it was gained)
    pub resist: BTreeMap<usize, (f64, i64)>,
    /// commands that came to nothing: (year, kind, why)
    pub voided: Vec<(i64, usize, String)>,
    pub land_changes: Vec<Change>,
    follow: Vec<(Command, Vec<Value>)>,
    activity: f64,
    volcanic: Vec<usize>,
    pub vents: Vec<usize>,
    vent_weight: Vec<f64>,
    vent_weight0: Vec<f64>,
    tile_order: Vec<usize>,
    tile_start: Vec<usize>,
    totals: Vec<f64>,
    year_kill: Vec<(usize, Vec<usize>, Vec<f64>)>,
    year_harm: Vec<Harm>,
    /// deaths and lost harvests this year from outside the events (war), per row
    pub other_kill: Option<Vec<f64>>,
    pub other_harm: Option<Vec<f64>>,
    feet: HashMap<usize, Rc<Foot>>,
    ratio: Option<Table>,
    dry: Option<Table>,
    faults: Option<(Vec<f64>, Vec<f64>)>,
    /// where quakes, waves, floods and droughts are likely, by area: the same until the land changes (stamped by it)
    still: Option<(u64, [Option<Vec<f64>>; 9])>,
    /// (the year, the land's stamp then): the stamp is worked out once a year, not once a kind
    stamped: Option<(i64, u64)>,
}

impl Events {
    pub fn new(w: &World, scenario: &Scenario, seed: i64) -> Events {
        let older = [ERUPTION, CURSE, SURGE, DROUGHT, PLAGUE];
        let mut rate: [f64; 9] = std::array::from_fn(|k| {
            let usual = if older.contains(&k) { 1.0 } else { 0.0 };
            scenario.events.rate.get(TYPES[k]).copied().unwrap_or(usual)
        });
        // the newer parts make their own chance quakes, floods, eruptions, waves and plagues
        if scenario.hazards.enabled {
            [QUAKE, FLOOD, ERUPTION, TSUNAMI].iter().for_each(|&k| rate[k] = 0.0);
        }
        if scenario.disease.get("enabled").and_then(|v| v.as_bool()).unwrap_or(false) {
            rate[PLAGUE] = 0.0;
        }
        let v: Vec<f64> = w.volcano.iter().map(|&v| unit(v)).collect();
        let activity = (0..w.size).map(|l| v[l] * v[l] * w.area_km2[l]).sum::<f64>() / 1e6;
        let volcanic: Vec<usize> = (0..w.size).filter(|&l| v[l] >= VOLCANIC_MIN).collect();
        let (vents, vent_weight) = volcanoes(w, &v, &volcanic);
        let across = (360.0 / TILE_DEG).ceil() as i64;
        let tile: Vec<i64> = (0..w.size)
            .map(|l| ((90.0 - w.lat[l]) / TILE_DEG).floor() as i64 * across
                + ((w.lon[l] + 180.0) / TILE_DEG).floor() as i64)
            .collect();
        let mut tile_order: Vec<usize> = (0..w.size).collect();
        tile_order.sort_by_key(|&l| tile[l]);
        let mut tile_start: Vec<usize> =
            (0..w.size).filter(|&i| i == 0 || tile[tile_order[i]] != tile[tile_order[i - 1]]).collect();
        tile_start.push(w.size);
        Events {
            seed,
            species: scenario.species.len(),
            rows: w.size,
            rate,
            director: scenario.events.director,
            magic_on: scenario.magic.enabled,
            log: Vec::new(),
            active: Vec::new(),
            quiet_until: 0,
            year: 0,
            resist: BTreeMap::new(),
            voided: Vec::new(),
            land_changes: Vec::new(),
            follow: Vec::new(),
            activity,
            volcanic,
            vents,
            vent_weight0: vent_weight.clone(),
            vent_weight,
            tile_order,
            tile_start,
            totals: vec![0.0; w.size],
            year_kill: Vec::new(),
            year_harm: Vec::new(),
            other_kill: None,
            other_harm: None,
            feet: HashMap::new(),
            ratio: None,
            dry: None,
            faults: None,
            still: None,
            stamped: None,
        }
    }

    /// The land has changed (a sundering): what is likely where, and every footprint.
    pub fn reland(&mut self, w: &World) {
        self.feet.clear();
        self.faults = None;
        self.vent_weight = self.vents.iter().zip(&self.vent_weight0)
            .map(|(&v, &x)| if w.drowned[v] { 0.0 } else { x })
            .collect();
    }

    /// This year's land changes, for the engine to make; then forgotten here.
    pub fn take_land(&mut self) -> Vec<Change> {
        std::mem::take(&mut self.land_changes)
    }

    // ── chance and place ──
    /// Salted with the world's size, so that two worlds run with one seed do not share their dates.
    fn draws(&self, system: &str, year: i64) -> Draws {
        Draws::new(self.seed, system, year, self.rows as i64)
    }

    fn draw(&self, system: &str, year: i64, id: usize) -> f64 {
        self.draws(system, year).uniform(id as u64)
    }

    pub(crate) fn place_name(&self, row: usize) -> String {
        self.place(row)
    }

    /// A made-up name for a place, the same every time for the same row and seed.
    fn place(&self, row: usize) -> String {
        let d = self.draws("events.place", 0);
        let u: [f64; 4] = std::array::from_fn(|k| d.uniform((row * 4 + k) as u64));
        let count = 2 + (u[0] * 2.0) as usize;
        let name: String = u[1..1 + count].iter().map(|x| SYLLABLES[(x * 30.0) as usize]).collect();
        name[..1].to_uppercase() + &name[1..]
    }

    fn km(w: &World, row: usize) -> Vec<f64> {
        (0..w.size).map(|l| EARTH_KM * angle(w.xyz[l], w.xyz[row])).collect()
    }

    /// (rows) SETTLED_EMPTY and up to 1 by how settled each row is.
    fn settled(&self, w: &World) -> Vec<f64> {
        (0..w.size)
            .map(|l| {
                let density = self.totals[l] / w.area_km2[l].max(1e-9);
                SETTLED_EMPTY + (1.0 - SETTLED_EMPTY) * (density / SETTLED_REF).min(1.0)
            })
            .collect()
    }

    // ── what is likely where ──
    /// Quake proneness per bundle cell, from every plate boundary and from those under the sea.
    fn cell_faults(&mut self, bundle: &Bundle) -> &(Vec<f64>, Vec<f64>) {
        if self.faults.is_none() {
            let names: Vec<String> = bundle.legend("boundary").iter().map(|n| n.to_lowercase()).collect();
            let mut lookup = vec![0.0f64; names.len().max(1)];
            for (code, name) in names.iter().enumerate() {
                lookup[code] =
                    FAULT_WEIGHT.iter().filter(|(k, _)| name.contains(k)).map(|&(_, v)| v).fold(0.0, f64::max);
            }
            let raw: Vec<f64> =
                bundle.u8s("boundary").iter().map(|&c| lookup[(c as usize).min(lookup.len() - 1)]).collect();
            let offsets = bundle.i32s("neighbor_offsets");
            let index = bundle.i32s("neighbor_index");
            let xyz = bundle.f32s("xyz");
            let at = |c: usize| [xyz[c * 3] as f64, xyz[c * 3 + 1] as f64, xyz[c * 3 + 2] as f64];
            let cells = offsets.len() - 1;
            let mut fade = vec![0.0; index.len()];
            for c in 0..cells {
                for e in offsets[c] as usize..offsets[c + 1] as usize {
                    fade[e] = exp(-EARTH_KM * angle(at(c), at(index[e] as usize)) / FAULT_KM);
                }
            }
            let terrain = bundle.u8s("terrain");
            let spread = |mut field: Vec<f64>| {
                for _ in 0..FAULT_PASSES {
                    let new: Vec<f64> = (0..cells)
                        .map(|c| {
                            (offsets[c] as usize..offsets[c + 1] as usize)
                                .fold(field[c], |best, e| best.max(field[index[e] as usize] * fade[e]))
                        })
                        .collect();
                    if new == field {
                        break;
                    }
                    field = new;
                }
                field
            };
            let sea = raw.iter().zip(terrain).map(|(&r, &t)| if t == 0 { r } else { 0.0 }).collect();
            self.faults = Some((spread(raw.clone()), spread(sea)));
        }
        self.faults.as_ref().unwrap()
    }

    pub fn fault(&mut self, bundle: &Bundle, w: &World) -> Vec<f64> {
        let all = &self.cell_faults(bundle).0;
        (0..w.size)
            .map(|l| {
                if w.drowned[l] { 0.0 } else { all[w.cells[l] as usize].max(FAULT_VOLCANO * unit(w.volcano[l])) }
            })
            .collect()
    }

    pub fn sea_fault(&mut self, bundle: &Bundle, w: &World) -> Vec<f64> {
        let sea = &self.cell_faults(bundle).1;
        (0..w.size)
            .map(|l| if w.drowned[l] { 0.0 } else { pow(sea[w.cells[l] as usize], FAULT_KM / SEA_FAULT_KM) })
            .collect()
    }

    fn flood_land(w: &World) -> Vec<f64> {
        (0..w.size)
            .map(|l| {
                if w.ice[l] || w.drowned[l] {
                    return 0.0;
                }
                let flat = unit(1.0 - w.slope[l] / FLAT_SLOPE);
                let low = unit(1.0 - w.elevation_m[l].max(0.0) / LOW_M);
                flat * low * (0.5 + 0.5 * unit(w.flood[l]))
            })
            .collect()
    }

    fn flood_prone(w: &World) -> Vec<f64> {
        Self::flood_land(w)
            .iter()
            .enumerate()
            .map(|(l, &f)| unit(log(w.river_q[l].max(1e-9) / FLOOD_Q) / std::f64::consts::LN_10 / 2.0) * f)
            .collect()
    }

    /// Where the land may sink or rise: low quake-prone land and strained magic, by area.
    fn sunder_weight(&mut self, env: &Env) -> Vec<f64> {
        let fault = self.fault(env.bundle, env.w);
        let risk = self.magic_on.then(|| env.magic.risk(env.w));
        (0..env.w.size)
            .map(|l| {
                if env.w.drowned[l] {
                    return 0.0;
                }
                let low = (1.0 - env.w.elevation_m[l].max(0.0) / SINK_HIGH_M).clamp(0.2, 1.0);
                let strain = risk.as_ref().map_or(0.0, |r| SUNDER_MAGIC * r[l]);
                (fault[l] + strain) * low * env.w.area_km2[l]
            })
            .collect()
    }

    fn sunder_magical(&mut self, env: &Env, row: usize) -> bool {
        self.magic_on && SUNDER_MAGIC * env.magic.risk(env.w)[row] > self.fault(env.bundle, env.w)[row]
    }

    /// Per tile of the map, how wet this year is (1 usual).
    fn wetness(&self, year: i64) -> Vec<f64> {
        let n = self.tile_start.len() - 1;
        let d = self.draws("events.wet", year);
        (0..n)
            .map(|t| {
                let (a, b) = (d.uniform(t as u64), d.uniform((n + t) as u64));
                let normal = (-2.0 * log(1.0 - a)).sqrt() * cos(2.0 * std::f64::consts::PI * b);
                exp(FLOOD_WET_SD * normal)
            })
            .collect()
    }

    // ── the harvest tables ──
    /// Capacity (all techniques) of the climate cases along one axis, the other held nearest its usual value,
    /// against the base case, per row.
    fn ratios(bundle: &Bundle, rows: usize, along: &str, held: &str, usual_value: f64, fallback: &dyn Fn(f64) -> f64,
              plain: ([f64; 2], [f64; 2])) -> Table {
        let cases = bundle.manifest["climate_cases"].as_array().cloned().unwrap_or_default();
        let base = bundle.manifest["base_case"].as_u64().unwrap_or(0) as usize;
        let usual = |name: &str| if name == "dT" { 0.0 } else { 1.0 };
        let get = |c: &Value, name: &str| c.get(name).and_then(Value::as_f64).unwrap_or_else(|| usual(name));
        let off: Vec<f64> = cases.iter().map(|c| (get(c, held) - usual_value).abs()).collect();
        let nearest = off.iter().copied().fold(f64::INFINITY, f64::min);
        let mut chosen: Vec<(f64, usize)> = Vec::new();
        for (i, c) in cases.iter().enumerate().filter(|&(i, _)| off[i] == nearest) {
            let value = get(c, along);
            match chosen.iter_mut().find(|x| x.0 == value) {
                Some(x) => x.1 = i,
                None => chosen.push((value, i)),
            }
        }
        chosen.sort_by(|a, b| a.0.total_cmp(&b.0));
        if chosen.len() < 2 {
            return (plain.0.to_vec(), plain.1.iter().map(|&r| vec![r; rows]).collect());
        }
        let table = bundle.f32s("capacity");
        let block = |case: usize| &table[case * 16 * rows + 15 * rows..][..rows];
        let whole = block(base);
        let ratios = chosen
            .iter()
            .map(|&(value, i)| {
                block(i).iter().zip(whole)
                    .map(|(&c, &h)| if h > 0.0 { c as f64 / h as f64 } else { fallback(value) })
                    .collect()
            })
            .collect();
        (chosen.iter().map(|x| x.0).collect(), ratios)
    }

    fn interp(table: &Table, x: f64, row: usize) -> f64 {
        let (xs, tab) = table;
        let i = xs.iter().filter(|&&v| v < x).count().saturating_sub(1).min(xs.len() - 2);
        let (lo, hi) = (tab[i][row], tab[i + 1][row]);
        let t = (x - xs[i]) / (xs[i + 1] - xs[i]);
        unit(lo + (hi - lo) * t)
    }

    /// Share of the usual harvest at temperature changes `dt` (per row of `rows`; None: every row).
    fn harvest(&mut self, bundle: &Bundle, dt: &[f64], rows: Option<&[usize]>) -> Vec<f64> {
        let size = self.rows;
        let table = self.ratio.get_or_insert_with(|| {
            Self::ratios(bundle, size, "dT", "p_scale", 1.0, &|d| (1.0 + 0.06 * d).clamp(0.0, 1.2),
                         ([-6.0, 0.0], [0.64, 1.0]))
        });
        dt.iter().enumerate().map(|(i, &d)| Self::interp(table, d, rows.map_or(i, |r| r[i]))).collect()
    }

    fn harvest_dry(&mut self, bundle: &Bundle, rain: &[f64], rows: Option<&[usize]>) -> Vec<f64> {
        let size = self.rows;
        let table = self.dry.get_or_insert_with(|| {
            Self::ratios(bundle, size, "p_scale", "dT", 0.0, &|p| (1.0 - 0.8 * (1.0 - p)).clamp(0.0, 1.2),
                         ([0.5, 1.0], [0.6, 1.0]))
        });
        rain.iter().enumerate().map(|(i, &p)| Self::interp(table, p, rows.map_or(i, |r| r[i]))).collect()
    }

    /// How much a dry spell cuts the harvest, 0..1.
    fn dry_prone(&mut self, bundle: &Bundle, w: &World) -> Vec<f64> {
        let dry = self.harvest_dry(bundle, &vec![0.75; w.size], None);
        (0..w.size).map(|l| if w.capacity[15 * w.size + l] > 0.0 { unit(1.0 - dry[l]) } else { 0.0 }).collect()
    }

    // ── harm done ──
    fn kill(&mut self, active: usize, rows: &[usize], share: &[f64], cond: &mut Conditions) {
        let (mut r, mut s) = (Vec::new(), Vec::new());
        for (&l, &x) in rows.iter().zip(share).filter(|(_, &x)| x > 0.0) {
            cond.death[l] = 1.0 - (1.0 - cond.death[l]) * (1.0 - x);
            r.push(l);
            s.push(x);
        }
        self.year_kill.push((active, r, s));
    }

    /// Support lost on rows: farming loses it, gathering WILD_HARM of it.
    fn harm(&mut self, active: usize, rows: &Rc<Vec<usize>>, mut harm: Vec<f64>, cond: &mut Conditions) {
        for (&l, h) in rows.iter().zip(harm.iter_mut()) {
            *h = unit(*h);
            cond.farm_factor[l] *= 1.0 - *h;
            cond.wild_factor[l] *= 1.0 - WILD_HARM * *h;
        }
        self.year_harm.push(Harm { active, rows: Some(rows.clone()), harm, cooling: false });
    }

    /// Harvests times `ratio` on rows (None: all); gathering times ratio ** `wild`.
    fn ratio_harm(&mut self, active: usize, rows: Option<&Rc<Vec<usize>>>, ratio: Vec<f64>, cond: &mut Conditions,
                  wild: f64, cooling: bool) {
        for (i, &x) in ratio.iter().enumerate() {
            let l = rows.map_or(i, |r| r[i]);
            cond.farm_factor[l] *= x;
            cond.wild_factor[l] *= pow(x, wild);
        }
        let harm = ratio.iter().map(|&x| 1.0 - x).collect();
        self.year_harm.push(Harm { active, rows: rows.cloned(), harm, cooling });
    }

    // ── footprints ──
    /// The sunk and raised rows of a rising here: the crossings becoming land and the drowned rows rising.
    fn rise_at(w: &World, row: usize, s: usize) -> (Vec<(usize, usize)>, Vec<usize>) {
        let reach = SUNDER_KM[s];
        let km = Self::km(w, row);
        let near = |l: usize| km[l] <= 1.5 * reach + RISE_HOP_KM[s] / 2.0;
        let mut pairs: Vec<(usize, usize)> = w
            .edges
            .iter()
            .map(|e| (e, e.src as usize, e.dst as usize))
            .filter(|&(e, a, b)| e.sea && e.km <= RISE_HOP_KM[s] && near(a) && near(b) && a < b)
            .map(|(_, a, b)| (a, b))
            .collect();
        pairs.sort_unstable();
        let up = (0..w.size).filter(|&l| w.drowned[l] && km[l] <= 1.2 * reach + 60.0).collect();
        (pairs, up)
    }

    /// The rows that sink: within reach, low enough, joined to the centre over land.
    fn sink_at(w: &World, row: usize, s: usize) -> Vec<usize> {
        if w.drowned[row] {
            return Vec::new();
        }
        let reach = SUNDER_KM[s];
        let km = Self::km(w, row);
        let ok = |l: usize| {
            let low = (1.0 - w.elevation_m[l].max(0.0) / SINK_HIGH_M).clamp(0.2, 1.0);
            l == row || (exp(-pow(km[l] / reach, 2.0)) * low >= SINK_SCORE && !w.drowned[l])
        };
        let mut got = vec![false; w.size];
        got[row] = true;
        let mut front = vec![row];
        while let Some(a) = front.pop() {
            for e in w.edges_from(a).iter().filter(|e| !e.sea) {
                let b = e.dst as usize;
                if !got[b] && ok(b) {
                    got[b] = true;
                    front.push(b);
                }
            }
        }
        (0..w.size).filter(|&l| got[l]).collect()
    }

    /// Where the people of sinking rows flee: the nearest row left dry by the easiest way; -1: nowhere.
    pub fn flight(w: &World, sink: &[usize]) -> Vec<(usize, i64)> {
        if sink.is_empty() {
            return Vec::new();
        }
        let mut sinking = vec![false; w.size];
        sink.iter().for_each(|&l| sinking[l] = true);
        let mut dist = vec![f64::INFINITY; w.size];
        let mut owner = vec![-1i64; w.size];
        let mut inner = Vec::new();
        for e in &w.edges {
            let (a, b) = (e.src as usize, e.dst as usize);
            let cost = e.travel * if e.sea { 2.0 } else { 1.0 };
            if sinking[b] && !sinking[a] && !w.drowned[a] {
                if cost < dist[b] || (cost == dist[b] && (a as i64) < owner[b]) {
                    (dist[b], owner[b]) = (cost, a as i64);
                }
            } else if sinking[a] && sinking[b] {
                inner.push((a, b, cost));
            }
        }
        loop {
            // all of a pass is worked out from what the last one left
            let mut best: BTreeMap<usize, (f64, usize)> = BTreeMap::new();
            for &(a, b, cost) in &inner {
                let cand = dist[a] + cost;
                if cand < dist[b] && best.get(&b).is_none_or(|&(c, from)| cand < c || (cand == c && a < from)) {
                    best.insert(b, (cand, a));
                }
            }
            if best.is_empty() {
                break;
            }
            let new: Vec<(usize, f64, i64)> = best.into_iter().map(|(b, (c, a))| (b, c, owner[a])).collect();
            for (b, c, from) in new {
                (dist[b], owner[b]) = (c, from);
            }
        }
        let mut sorted = sink.to_vec();
        sorted.sort_unstable();
        sorted.into_iter().map(|r| (r, owner[r])).collect()
    }

    /// Rows along the river through `row`, down to its mouth and up its great tributaries: (row, km along).
    fn river_reach(bundle: &Bundle, w: &World, row: usize, most_km: f64) -> BTreeMap<usize, f64> {
        let to = bundle.i32s("river_to");
        let down: Vec<Option<usize>> = (0..w.size)
            .map(|l| {
                let t = to[w.cells[l] as usize];
                let t = if t >= 0 { bundle.land_row[t as usize] as i64 } else { -1 };
                (!w.drowned[l] && t >= 0 && !w.drowned[t as usize]).then_some(t as usize)
            })
            .collect();
        let mut up: HashMap<usize, Vec<usize>> = HashMap::new();
        for l in 0..w.size {
            if let Some(d) = down[l] {
                up.entry(d).or_default().push(l);
            }
        }
        let km_of = |a: usize, b: usize| EARTH_KM * acos(dot(w.xyz[a], w.xyz[b]).clamp(-1.0, 1.0));
        let mut found = BTreeMap::from([(row, 0.0)]);
        let (mut r, mut along) = (row, 0.0);
        while let Some(d) = down[r].filter(|d| !found.contains_key(d)) {
            along += km_of(r, d);
            if along > most_km {
                break;
            }
            r = d;
            found.insert(r, along);
        }
        let q0 = w.river_q[row].max(1e-9);
        let mut edge = vec![row];
        while !edge.is_empty() {
            let mut next = Vec::new();
            for &r in &edge {
                for &c in up.get(&r).map(Vec::as_slice).unwrap_or(&[]) {
                    if found.contains_key(&c) || w.river_q[c] < FLOOD_UP * q0 {
                        continue;
                    }
                    let d = found[&r] + km_of(r, c);
                    if d <= most_km {
                        found.insert(c, d);
                        next.push(c);
                    }
                }
            }
            next.sort_unstable();
            edge = next;
        }
        found
    }

    /// Coastal rows reached by sea from `row` within OCEAN_KM, and how far (World.sea_km).
    fn sea_km(bundle: &Bundle, w: &World, row: usize) -> Vec<(usize, f64)> {
        let offsets = bundle.i32s("neighbor_offsets");
        let index = bundle.i32s("neighbor_index");
        let xyz = bundle.f32s("xyz");
        let at = |c: usize| [xyz[c * 3] as f64, xyz[c * 3 + 1] as f64, xyz[c * 3 + 2] as f64];
        let terrain = bundle.u8s("terrain");
        let cells = offsets.len() - 1;
        let mut ocean: Vec<bool> = terrain.iter().map(|&t| t == 0).collect();
        let mut dry: Vec<bool> = (0..cells).map(|c| bundle.land_row[c] >= 0).collect();
        for l in (0..w.size).filter(|&l| w.drowned[l]) {
            ocean[w.cells[l] as usize] = true;
            dry[w.cells[l] as usize] = false;
        }
        w.risen_cells.iter().for_each(|&c| ocean[c] = false);
        // (land row, ocean cell beside it, km)
        let mut shore = Vec::new();
        for c in (0..cells).filter(|&c| dry[c]) {
            for e in offsets[c] as usize..offsets[c + 1] as usize {
                let n = index[e] as usize;
                if ocean[n] {
                    shore.push((bundle.land_row[c] as usize, n, EARTH_KM * angle(at(c), at(n))));
                }
            }
        }
        let mut dist = vec![f64::INFINITY; cells];
        for &(r, c, km) in &shore {
            if r == row && km < dist[c] {
                dist[c] = km;
            }
        }
        let key = |d: f64| d.to_bits(); // (never negative: the bits order as the numbers do)
        let mut queue: BinaryHeap<Reverse<(u64, usize)>> =
            (0..cells).filter(|&c| dist[c].is_finite()).map(|c| Reverse((key(dist[c]), c))).collect();
        while let Some(Reverse((d, c))) = queue.pop() {
            if d > key(dist[c]) {
                continue;
            }
            for e in offsets[c] as usize..offsets[c + 1] as usize {
                let n = index[e] as usize;
                if !(ocean[c] && ocean[n]) {
                    continue;
                }
                let cand = dist[c] + EARTH_KM * angle(at(c), at(n));
                if cand < dist[n] && cand <= OCEAN_KM {
                    dist[n] = cand;
                    queue.push(Reverse((key(cand), n)));
                }
            }
        }
        let mut best: BTreeMap<usize, f64> = BTreeMap::new();
        for &(r, c, km) in &shore {
            let reach = dist[c] + km;
            if reach <= OCEAN_KM && r != row {
                let b = best.entry(r).or_insert(f64::INFINITY);
                *b = b.min(reach);
            }
        }
        best.into_iter().collect()
    }

    /// Surface wind (east, north; m/s) at a row in a month: the bundle's, or a plain belt pattern.
    fn wind(bundle: &Bundle, w: &World, row: usize, month: usize) -> (f64, f64) {
        if bundle.has("wind_u") && bundle.has("wind_v") {
            let at = month * (bundle.f32s("wind_u").len() / 12) + w.cells[row] as usize;
            return (bundle.f32s("wind_u")[at] as f64, bundle.f32s("wind_v")[at] as f64);
        }
        let lat = w.lat[row].abs();
        (if lat < 30.0 { -4.0 } else if lat < 60.0 { 6.0 } else { -3.0 }, 0.0)
    }

    /// A place's country: its row and its land neighbours.
    fn country(w: &World, row: usize) -> (Vec<usize>, Vec<f64>) {
        let mut near: Vec<usize> =
            w.edges_from(row).iter().filter(|e| !e.sea).map(|e| e.dst as usize).filter(|&d| d != row).collect();
        near.sort_unstable();
        near.dedup();
        let weight = std::iter::once(1.0).chain(near.iter().map(|_| PLAGUE_COUNTRY)).collect();
        (std::iter::once(row).chain(near).collect(), weight)
    }

    fn footprint(&mut self, a: &Active, env: &Env) -> Foot {
        let (w, bundle) = (env.w, env.bundle);
        let s = (a.size - 1) as usize;
        let row = a.row;
        let by_weight = |weight: Vec<f64>, keep_dry: bool| {
            let rows: Vec<usize> =
                (0..w.size).filter(|&l| weight[l] >= WEIGHT_MIN && !(keep_dry && w.drowned[l])).collect();
            let weight = rows.iter().map(|&l| weight[l]).collect();
            Foot { rows, weight, kill: Vec::new() }
        };
        match a.kind {
            ERUPTION => {
                let (u, v) = Self::wind(bundle, w, row, a.month as usize);
                let speed = (u * u + v * v).sqrt();
                let reach = ASH_KM[s] * (speed / 5.0).max(0.5).min(2.0);
                let radians = std::f64::consts::PI / 180.0;
                let (la, lo) = (w.lat[row] * radians, w.lon[row] * radians);
                let east = [-sin(lo), cos(lo), 0.0];
                let north = [-sin(la) * cos(lo), -sin(la) * sin(lo), cos(la)];
                let km = Self::km(w, row);
                let (mut rows, mut weights, mut kills) = (Vec::new(), Vec::new(), Vec::new());
                for l in 0..w.size {
                    let d: [f64; 3] = std::array::from_fn(|k| w.xyz[l][k] - w.xyz[row][k]);
                    let (e, n) = (EARTH_KM * dot(d, east), EARTH_KM * dot(d, north));
                    let mut weight = if speed < 0.5 {
                        exp(-(e * e + n * n).sqrt() / (reach * 0.5))
                    } else {
                        let along = (e * u + n * v) / speed;
                        let across = (-e * v + n * u) / speed;
                        let down = along.max(0.0);
                        let width = ASH_BASE_KM + ASH_WIDTH * down;
                        let plume = if along >= 0.0 {
                            exp(-down / reach)
                        } else {
                            exp(along.min(0.0) / (reach * ASH_UPWIND))
                        };
                        plume * exp(-pow(across / width, 2.0))
                    };
                    if km[l] > 3.0 * reach + ASH_BASE_KM {
                        weight = 0.0; // (the flat map folds the far side of the world back)
                    }
                    let mut kill = KILL[s] * exp(-pow(km[l] / KILL_KM[s], 2.0));
                    if l == row {
                        (kill, weight) = (KILL[s], 1.0);
                    }
                    if weight >= WEIGHT_MIN || kill >= 1e-4 {
                        rows.push(l);
                        weights.push(weight);
                        kills.push(kill);
                    }
                }
                Foot { rows, weight: weights, kill: kills }
            }
            CURSE | SURGE | DROUGHT => {
                let reach = [CURSE_KM, SURGE_KM, DROUGHT_KM][a.kind - 1][s];
                let mut weight: Vec<f64> = Self::km(w, row).iter().map(|&k| exp(-pow(k / reach, 2.0))).collect();
                if a.kind == SURGE {
                    weight[row] = 1.0;
                }
                by_weight(weight, false)
            }
            PLAGUE => {
                let mut weight: BTreeMap<usize, f64> = BTreeMap::new();
                for step in &self.log[a.id].path {
                    let (rows, w_) = Self::country(w, step.row);
                    for (r, x) in rows.into_iter().zip(w_) {
                        let v = weight.entry(r).or_insert(0.0);
                        *v = v.max(x);
                    }
                }
                Foot { rows: weight.keys().copied().collect(), weight: weight.values().copied().collect(),
                       kill: Vec::new() }
            }
            QUAKE => {
                let mut weight: Vec<f64> = Self::km(w, row).iter().map(|&k| exp(-k / QUAKE_KM[s])).collect();
                weight[row] = 1.0;
                by_weight(weight, true)
            }
            TSUNAMI => {
                let mut weight = vec![0.0; w.size];
                for (l, km) in Self::sea_km(bundle, w, row) {
                    weight[l] = exp(-km / TSUNAMI_KM[s]);
                }
                weight[row] = 1.0;
                for l in 0..w.size {
                    weight[l] *= exp(-w.elevation_m[l].max(0.0) / TSUNAMI_LOW_M);
                    if w.drowned[l] {
                        weight[l] = 0.0;
                    }
                }
                by_weight(weight, false)
            }
            FLOOD => {
                let prone = Self::flood_land(w);
                let mut weight = vec![0.0; w.size];
                for (l, along) in Self::river_reach(bundle, w, row, 3.0 * FLOOD_KM[s]) {
                    weight[l] = exp(-along / FLOOD_KM[s]) * (0.3 + 0.7 * prone[l]);
                }
                weight[row] = weight[row].max(1.0);
                let mut side = vec![0.0f64; w.size];
                for e in w.edges.iter().filter(|e| !e.sea) {
                    let d = e.dst as usize;
                    side[d] = side[d].max(weight[e.src as usize]);
                }
                for l in 0..w.size {
                    weight[l] = if w.drowned[l] { 0.0 } else { weight[l].max(FLOOD_SPREAD * side[l] * prone[l]) };
                }
                by_weight(weight, false)
            }
            _ => {
                let mut weight: Vec<f64> =
                    Self::km(w, row).iter().map(|&k| exp(-pow(k / (2.0 * SUNDER_KM[s]), 2.0))).collect();
                for l in 0..w.size {
                    if w.drowned[l] {
                        weight[l] = 0.0;
                    }
                }
                a.sink.iter().chain(&a.up).for_each(|&l| weight[l] = 1.0);
                by_weight(weight, false)
            }
        }
    }

    fn foot(&mut self, a: &Active, env: &Env) -> Rc<Foot> {
        if let Some(foot) = self.feet.get(&a.id) {
            return foot.clone();
        }
        let mut foot = self.footprint(a, env);
        // no one and nothing under the sea
        if a.kind != SUNDER {
            let keep: Vec<bool> = foot.rows.iter().map(|&l| !env.w.drowned[l]).collect();
            if keep.contains(&false) {
                let mut k = keep.iter();
                foot.rows.retain(|_| *k.next().unwrap());
                let mut k = keep.iter();
                foot.weight.retain(|_| *k.next().unwrap());
                let mut k = keep.iter();
                foot.kill.retain(|_| *k.next().unwrap());
            }
        }
        let foot = Rc::new(foot);
        self.feet.insert(a.id, foot.clone());
        foot
    }

    // ── towns ──
    /// Killing shares, higher where many of a row's people live in its town.
    fn townish(&self, env: &Env, rows: &[usize], share: Vec<f64>, extra: f64) -> Vec<f64> {
        let Some(places) = env.towns.as_deref().filter(|p| !p.towns.is_empty()) else { return share };
        rows.iter()
            .zip(share)
            .map(|(&l, x)| {
                let people = self.totals[l];
                let town = match places.at_row[l] {
                    Some(i) if people > 0.0 => (places.towns[i].size / people).min(1.0),
                    _ => 0.0,
                };
                (x * (1.0 + extra * town)).min(0.95)
            })
            .collect()
    }

    /// Towns in the footprint may be destroyed outright.
    fn topple(&mut self, a: &Active, env: &mut Env, foot: &Foot, chance: f64) {
        self.log[a.id].effects.entry("towns_destroyed").or_insert(json!(0));
        let draws = self.draws(&format!("events.topple/{}/{}", a.start, a.row), a.kind as i64);
        let Some(places) = env.towns.as_deref_mut().filter(|_| chance > 0.0) else { return };
        let mut hit: Vec<usize> = foot
            .rows
            .iter()
            .zip(&foot.weight)
            .filter_map(|(&l, &x)| places.at_row[l].filter(|&i| draws.uniform(i as u64) < chance * x))
            .collect();
        hit.sort_unstable();
        for i in hit {
            let cause = Cause { kind: TYPES[a.kind].to_string(), event: Some(a.id as i64), annal: None, realm: None,
                                from: None };
            if places.destroy(i, a.start, &cause, "destroyed") {
                self.log[a.id].towns.push(i);
            }
        }
        let count = self.log[a.id].towns.len();
        self.log[a.id].effects.insert("towns_destroyed".into(), json!(count));
    }

    /// A disaster's place name: the nearest town lived in (its name, when there are names), else a made-up one.
    fn disaster_place(&self, env: &Env, row: usize) -> String {
        let near = env.towns.as_deref().and_then(|p| p.nearest(env.w, row, Some(TOWN_NAME_KM)));
        self.place(near.and_then(|i| env.towns.as_deref().map(|p| p.towns[i].row)).unwrap_or(row))
    }

    // ── plague ──
    fn resist_now(entry: (f64, i64), year: i64) -> f64 {
        let value = entry.0 * exp(-((year - entry.1) as f64) / RESIST_YEARS);
        if value >= RESIST_MIN { value } else { 0.0 }
    }

    fn resistance(&self, row: usize, year: i64) -> f64 {
        self.resist.get(&row).map_or(0.0, |&e| Self::resist_now(e, year))
    }

    /// A plague reaches a place from another.
    fn strike(&mut self, k: usize, env: &Env, year: i64, settlement: Option<usize>, source: Option<usize>,
              row: usize) {
        let a = self.active[k].clone();
        let old = if self.log[a.id].path.is_empty() { Rc::new(Foot::default()) } else { self.foot(&a, env) };
        self.log[a.id].path.push(Step { year, settlement, from: source, row });
        let (rows, weight) = Self::country(env.w, row);
        let mut merged: BTreeMap<usize, f64> = old.rows.iter().copied().zip(old.weight.iter().copied()).collect();
        let new: Vec<usize> = rows.iter().copied().filter(|r| !merged.contains_key(r)).collect();
        for (r, x) in rows.iter().copied().zip(weight) {
            let v = merged.entry(r).or_insert(0.0);
            *v = v.max(x);
        }
        self.feet.insert(a.id, Rc::new(Foot { rows: merged.keys().copied().collect(),
                                              weight: merged.values().copied().collect(), kill: Vec::new() }));
        let people = whole(new.iter().map(|&l| self.totals[l]).sum());
        let area = whole(new.iter().map(|&l| env.w.area_km2[l]).sum());
        let record = &mut self.log[a.id];
        let had = |record: &Event, key: &str| record.effects.get(key).and_then(Value::as_i64).unwrap_or(0);
        let km = whole(EARTH_KM * acos(dot(env.w.xyz[row], env.w.xyz[record.row]).clamp(-1.0, 1.0)));
        let farthest = had(record, "farthest_km").max(km);
        let (people, area) = (people + had(record, "people_affected"), area + had(record, "area_km2"));
        let struck = record.path.len();
        record.effects.insert("people_affected".into(), json!(people));
        record.effects.insert("area_km2".into(), json!(area));
        record.effects.insert("places_struck".into(), json!(struck));
        record.effects.insert("farthest_km".into(), json!(farthest));
        record.radius_km = farthest as f64;
        let a = &mut self.active[k];
        a.end = a.end.max(year + PLAGUE_INFECTIOUS - 1).min(a.start + PLAGUE_MAX_YEARS - 1);
    }

    /// Deaths in a stricken place and its country; survivors resist later plagues.
    fn plague_kill(&mut self, k: usize, env: &Env, step: &Step, cond: &mut Conditions, year: i64) {
        let a = self.active[k].clone();
        let s = (a.size - 1) as usize;
        let (rows, weight) = Self::country(env.w, step.row);
        let (n_species, size) = (self.species, self.rows);
        let total: Vec<f64> =
            rows.iter().map(|&l| (0..n_species).map(|x| env.pop[x * size + l]).sum()).collect();
        let crowd = match step.settlement.and_then(|i| env.towns.as_deref().map(|p| p.towns[i].size)) {
            Some(people) => people,
            None => total[0],
        };
        let crowd = pow(crowd.max(1.0) / PLAGUE_CROWD_REF, PLAGUE_CROWD.0).max(PLAGUE_CROWD.1).min(PLAGUE_CROWD.2);
        let deaths = cond.species_death.get_or_insert_with(|| vec![0.0; n_species * size]);
        let (mut hit, mut shares) = (Vec::new(), Vec::new());
        for (j, &l) in rows.iter().enumerate() {
            let held = self.resist.get(&l).map_or(0.0, |&e| Self::resist_now(e, year));
            let at_risk = (PLAGUE_LETHAL[s] * crowd * weight[j] * (1.0 - held)).min(0.95);
            let mut dead = 0.0;
            for x in 0..n_species {
                let each = a.susceptible[x] * at_risk;
                let at = x * size + l;
                deaths[at] = 1.0 - (1.0 - deaths[at]) * (1.0 - each);
                dead += each * env.pop[at];
            }
            let share = if total[j] > 0.0 { dead / total[j] } else { 0.0 };
            if share > 0.0 {
                hit.push(l);
                shares.push(share);
            }
        }
        for &l in &hit {
            let level = self.resistance(l, year).max(RESIST);
            self.resist.insert(l, (level, year));
        }
        if !hit.is_empty() {
            self.year_kill.push((a.id, hit, shares));
        }
    }

    fn spread(&mut self, k: usize, env: &Env, year: i64) {
        let (Some(places), Some(routes)) = (env.towns.as_deref(), env.routes) else { return };
        let a = self.active[k].clone();
        let s = (a.size - 1) as usize;
        let mut struck: Vec<usize> = self.log[a.id].path.iter().filter_map(|p| p.settlement).collect();
        let mut frontier: Vec<usize> = self.log[a.id]
            .path
            .iter()
            .filter(|p| year - p.year < PLAGUE_INFECTIOUS)
            .filter_map(|p| p.settlement)
            .collect();
        frontier.sort_unstable();
        frontier.dedup();
        let mut near: HashMap<usize, Vec<(usize, f64)>> = HashMap::new();
        for r in routes {
            near.entry(r.a).or_default().push((r.b, r.flow));
            near.entry(r.b).or_default().push((r.a, r.flow));
        }
        near.values_mut().for_each(|v| v.sort_by(|x, y| x.0.cmp(&y.0).then(x.1.total_cmp(&y.1))));
        let draws = self.draws(&format!("events.plague/{}/{}", a.start, a.row), year);
        for wave in 0..PLAGUE_HOPS {
            let mut new = Vec::new();
            for &src in &frontier {
                let reached: Vec<usize> = near
                    .get(&src)
                    .map(Vec::as_slice)
                    .unwrap_or(&[])
                    .iter()
                    .filter(|&&(d, _)| {
                        !struck.contains(&d)
                            && d < places.towns.len()
                            && places.towns[d].living()
                            && a.susceptible[places.towns[d].species] > 0.0
                    })
                    .filter(|&&(d, flow)| {
                        let town = &places.towns[d];
                        let guard = 1.0 - self.resistance(town.row, year);
                        let p = PLAGUE_SPREAD[s] * unit(flow).sqrt() * a.susceptible[town.species] * guard
                            * pow(PLAGUE_HOP_FADE, wave as f64);
                        draws.uniform(((src as u64 * (1 << 21) + d as u64) * 4) + wave as u64) < p
                    })
                    .map(|&(d, _)| d)
                    .collect();
                for d in reached {
                    if struck.contains(&d) {
                        continue;
                    }
                    struck.push(d);
                    new.push(d);
                    self.strike(k, env, year, Some(d), Some(src), places.towns[d].row);
                }
            }
            new.sort_unstable();
            frontier = new;
            if frontier.is_empty() {
                break;
            }
        }
    }

    // ── commands ──
    fn nearest_row(w: &World, p: [f64; 3], dry: bool) -> usize {
        let score = |l: usize| if dry && w.drowned[l] { -2.0 } else { dot(w.xyz[l], p) };
        (1..w.size).fold(0, |best, l| if score(l) > score(best) { l } else { best })
    }

    fn point(lat: f64, lon: f64) -> [f64; 3] {
        let radians = std::f64::consts::PI / 180.0;
        let (la, lo) = (lat * radians, lon * radians);
        [cos(la) * cos(lo), cos(la) * sin(lo), sin(la)]
    }

    /// Place a command: lat and lon go to the nearest land, an eruption to a volcano near, a plague to a town.
    pub fn validate(&mut self, command: &Command, env: &Env) -> Result<Command, String> {
        let mut cmd = command.clone();
        let w = env.w;
        if cmd.kind == PLAGUE {
            if let (None, Some((lat, lon))) = (cmd.row, cmd.at) {
                cmd.row = Some(Self::nearest_row(w, Self::point(lat, lon), false));
            }
            cmd.at = None;
            let places = env.towns.as_deref();
            match cmd.settlement {
                Some(i) => {
                    if !places.is_some_and(|p| i < p.towns.len() && p.towns[i].living()) {
                        return Err(format!("no living settlement {i}"));
                    }
                }
                None => {
                    cmd.settlement = places.zip(cmd.row).and_then(|(p, r)| {
                        p.at_row[r].or_else(|| p.nearest(w, r, Some(PLAGUE_SNAP_KM)))
                    });
                }
            }
            if let (Some(i), Some(p)) = (cmd.settlement, places) {
                cmd.row = Some(p.towns[i].row);
            }
            if w.drowned[cmd.row.ok_or("no place given")?] {
                return Err("that place lies under the sea".into());
            }
            return Ok(cmd);
        }
        let rise = cmd.kind == SUNDER && cmd.rise == Some(true);
        let mut row = match cmd.row {
            Some(r) => r,
            None => {
                let (lat, lon) = cmd.at.ok_or("no place given")?;
                Self::nearest_row(w, Self::point(lat, lon), !rise)
            }
        };
        cmd.at = None;
        if w.drowned[row] && !rise {
            row = Self::nearest_row(w, w.xyz[row], true);
        }
        if cmd.kind == ERUPTION && w.volcano[row] < VOLCANIC_MIN {
            let mut best: Option<(f64, usize)> = None;
            for &v in self.volcanic.iter().filter(|&&v| !w.drowned[v]) {
                let km = EARTH_KM * angle(w.xyz[v], w.xyz[row]);
                if best.is_none_or(|b| km < b.0) {
                    best = Some((km, v));
                }
            }
            if let Some((km, v)) = best {
                if km <= SNAP_KM {
                    row = v;
                }
            }
        }
        if cmd.kind >= QUAKE {
            row = self.place_land(&cmd, row, env)?;
        }
        cmd.row = Some(row);
        Ok(cmd)
    }

    /// Where a forced natural disaster goes.
    fn place_land(&mut self, cmd: &Command, row: usize, env: &Env) -> Result<usize, String> {
        let w = env.w;
        let nearest = |ok: Vec<bool>, most: f64, what: &str| {
            if ok[row] {
                return Ok(row);
            }
            let mut best: Option<(f64, usize)> = None;
            for l in (0..w.size).filter(|&l| ok[l]) {
                let km = EARTH_KM * angle(w.xyz[l], w.xyz[row]);
                if best.is_none_or(|b| km < b.0) {
                    best = Some((km, l));
                }
            }
            match best {
                Some((km, l)) if km <= most => Ok(l),
                _ => Err(format!("there is no {what} within {most:.0} km of that place")),
            }
        };
        let dry = |l: usize| !w.drowned[l];
        let all = 0..w.size;
        match cmd.kind {
            TSUNAMI => nearest(all.map(|l| w.coast[l] && dry(l)).collect(), TSUNAMI_SNAP_KM, "coast"),
            FLOOD => nearest(all.map(|l| w.river_q[l] >= FLOOD_Q && dry(l)).collect(), FLOOD_SNAP_KM, "big river"),
            SUNDER if cmd.rise == Some(true) => {
                let s = (cmd.size.unwrap_or(2) - 1) as usize;
                let mut ok = w.drowned.clone();
                w.edges.iter().filter(|e| e.sea && e.km <= RISE_HOP_KM[s]).for_each(|e| {
                    ok[e.src as usize] = true;
                    ok[e.dst as usize] = true;
                });
                nearest(ok, SUNDER_SNAP_KM, "short sea crossing or drowned land")
            }
            _ => nearest(all.map(dry).collect(), 2.0 * EARTH_KM, "dry land"),
        }
    }

    /// A queued command, placed again in its year.
    fn queued(&mut self, command: &Command, env: &Env) -> Result<Command, String> {
        let mut cmd = command.clone();
        if let (Some(i), Some(_), Some(p)) = (cmd.settlement, cmd.row, env.towns.as_deref()) {
            if !(i < p.towns.len() && p.towns[i].living()) {
                cmd.settlement = None; // forsaken since: the spot where it stood
            }
        }
        if let Some(row) = cmd.row {
            if env.w.drowned[row] && !(cmd.kind == SUNDER && cmd.rise == Some(true)) {
                return Err("the land there had sunk beneath the sea".into());
            }
        }
        self.validate(&cmd, env)
    }

    // ── chance ──
    /// One draw per tile of the map for whether, by the tile's weight, and one for where in it.
    fn tile_chance(&self, w: &World, kind: usize, year: i64, rate: f64, base: f64, weight: &[f64],
                   scale: Option<&[f64]>) -> Vec<Command> {
        let ordered: Vec<f64> = if magical(kind) {
            self.tile_order.iter().map(|&l| weight[l]).collect()
        } else {
            let settled = self.settled(w);
            self.tile_order.iter().map(|&l| weight[l] * settled[l]).collect()
        };
        let draws = self.draws(&format!("events.{}", TYPES[kind]), year);
        let place = self.draws(&format!("events.{}.where", TYPES[kind]), year);
        let mut out = Vec::new();
        for tile in 0..self.tile_start.len() - 1 {
            let (a, b) = (self.tile_start[tile], self.tile_start[tile + 1]);
            let mut hazard = base * rate * ordered[a..b].iter().sum::<f64>() / 1e6;
            if let Some(scale) = scale {
                hazard *= scale[tile];
            }
            if !(hazard > 0.0 && draws.uniform(tile as u64) < -expm1(-hazard)) {
                continue;
            }
            let v: [f64; 4] = std::array::from_fn(|k| place.uniform((tile * 4 + k) as u64));
            out.push(Command {
                kind,
                row: Some(self.tile_order[a + pick(&ordered[a..b], v[0])]),
                size: Some(pick(&sizes(kind), v[1]) as i64 + 1),
                month: Some((v[2] * 12.0) as i64),
                wetness: scale.filter(|_| kind == FLOOD).map(|s| rounded(s[tile].sqrt(), 2)),
                ..Command::default()
            });
        }
        out
    }

    /// (town, size, how busy its roads are) of living towns
    fn cities(env: &Env) -> Vec<(usize, f64, f64)> {
        let towns = env.towns.as_deref().map(|p| &p.towns[..]).unwrap_or(&[]);
        towns.iter().enumerate().filter(|(_, t)| t.living()).map(|(i, t)| (i, t.size, t.trade)).collect()
    }

    /// The likeliest rows by score, each at least `SITES_APART_KM` from a likelier one.
    fn spaced(&self, w: &World, score: &[f64]) -> (Vec<usize>, Vec<f64>) {
        let mut order: Vec<usize> = (0..score.len()).collect();
        order.sort_by(|&a, &b| score[b].total_cmp(&score[a]));
        order.truncate(3000);
        order.retain(|&l| score[l] > 0.0);
        let chord = 2.0 * sin(SITES_APART_KM / EARTH_KM / 2.0);
        let mut free = vec![true; order.len()];
        let mut picked = Vec::new();
        for i in 0..order.len() {
            if !free[i] {
                continue;
            }
            let r = order[i];
            picked.push(r);
            if picked.len() >= SITES_MAX {
                break;
            }
            for j in i + 1..order.len() {
                let (a, b) = (w.xyz[order[j]], w.xyz[r]);
                let d2 = (a[0] - b[0]) * (a[0] - b[0]) + (a[1] - b[1]) * (a[1] - b[1]) + (a[2] - b[2]) * (a[2] - b[2]);
                if d2 <= chord * chord {
                    free[j] = false;
                }
            }
        }
        let scores = picked.iter().map(|&r| score[r]).collect();
        (picked, scores)
    }

    /// Plausible places for an event of a kind, likeliest first: (row, weight, label, settlement).
    pub fn sites(&mut self, kind: &str, env: &Env) -> Result<Vec<(usize, f64, String, Option<usize>)>, String> {
        let (w, bundle) = (env.w, env.bundle);
        let by_area = |v: Vec<f64>| -> Vec<f64> { v.iter().zip(&w.area_km2).map(|(a, b)| a * b).collect() };
        let (rows, weight, labels, towns): (Vec<usize>, Vec<f64>, Vec<String>, Vec<Option<usize>>) = match kind {
            "eruption" => {
                let mut order: Vec<usize> = (0..self.vents.len()).collect();
                order.sort_by(|&a, &b| self.vent_weight[b].total_cmp(&self.vent_weight[a]));
                order.truncate(200);
                let rows: Vec<usize> = order.iter().map(|&i| self.vents[i]).collect();
                let weight = order.iter().map(|&i| self.vent_weight[i]).collect();
                let labels = rows.iter().map(|&r| format!("Mount {}", self.place(r))).collect();
                let n = rows.len();
                (rows, weight, labels, vec![None; n])
            }
            "curse_winter" | "wild_surge" => {
                let score = if self.magic_on { env.magic.risk(w) } else { env.magic.strength.clone() };
                let (rows, weight) = self.spaced(w, &score);
                let labels = rows.iter().map(|&r| self.place(r)).collect();
                let n = rows.len();
                (rows, weight, labels, vec![None; n])
            }
            "drought" => {
                let score = by_area(self.dry_prone(bundle, w));
                let (rows, weight) = self.spaced(w, &score);
                let labels = rows.iter().map(|&r| self.place(r)).collect();
                let n = rows.len();
                (rows, weight, labels, vec![None; n])
            }
            "plague" => {
                let mut c = Self::cities(env);
                if c.is_empty() {
                    let score: Vec<f64> = self.totals.iter().zip(&w.area_km2).map(|(t, a)| t / a).collect();
                    let (rows, weight) = self.spaced(w, &score);
                    let labels = rows.iter().map(|&r| self.place(r)).collect();
                    let n = rows.len();
                    (rows, weight, labels, vec![None; n])
                } else {
                    let mut scored: Vec<(usize, f64)> = c.drain(..).map(|(i, size, busy)| (i, size * (1.0 + PLAGUE_TRADE * busy))).collect();
                    scored.sort_by(|a, b| b.1.total_cmp(&a.1));
                    scored.truncate(SITES_MAX);
                    let towns = env.towns.as_deref().map(|p| &p.towns[..]).unwrap_or(&[]);
                    let rows: Vec<usize> = scored.iter().map(|&(i, _)| towns[i].row).collect();
                    let labels = rows.iter().map(|&r| self.place(r)).collect();
                    (rows, scored.iter().map(|x| x.1).collect(), labels, scored.iter().map(|x| Some(x.0)).collect())
                }
            }
            "earthquake" | "tsunami" | "flood" | "sundering" => {
                let score = match kind {
                    "earthquake" => by_area(self.fault(bundle, w)),
                    "tsunami" => self.wave_weight(bundle, w),
                    "flood" => by_area(Self::flood_prone(w)),
                    _ => self.sunder_weight(env),
                };
                let (rows, weight) = self.spaced(w, &score);
                let labels = rows.iter().map(|&r| self.disaster_place(env, r)).collect();
                let n = rows.len();
                (rows, weight, labels, vec![None; n])
            }
            _ => return Err(format!("no such event type: {kind:?}")),
        };
        Ok(rows.into_iter().zip(weight).zip(labels).zip(towns).map(|(((r, x), l), t)| (r, x, l, t)).collect())
    }

    /// Commands for this year's chance events of a kind.
    /// A number that changes whenever any of the land these weights read changes.
    fn land_stamp(w: &World) -> u64 {
        let mut h: u64 = 0xcbf29ce484222325;
        let mut put = |x: u64| h = (h ^ x).wrapping_mul(0x100000001b3).rotate_left(5);
        w.drowned.iter().zip(&w.ice).zip(&w.coast).for_each(|((&a, &b), &c)| put(a as u64 | (b as u64) << 1 | (c as u64) << 2));
        for v in [&w.volcano, &w.elevation_m, &w.slope, &w.river_q, &w.flood] {
            v.iter().for_each(|x| put(x.to_bits()));
        }
        w.capacity[15 * w.size..].iter().for_each(|x| put(x.to_bits()));
        put(w.size as u64);
        h
    }

    /// The weight table of one kind of event, worked out once for as long as the land stays as it is.
    fn still_weight(&mut self, kind: usize, env: &Env) -> Vec<f64> {
        let (w, bundle) = (env.w, env.bundle);
        let stamp = match self.stamped {
            Some((y, s)) if y == self.year => s,
            _ => {
                let s = Self::land_stamp(w);
                self.stamped = Some((self.year, s));
                s
            }
        };
        if self.still.as_ref().map(|s| s.0) != Some(stamp) {
            self.still = Some((stamp, Default::default()));
        }
        if let Some(done) = self.still.as_ref().and_then(|s| s.1[kind].as_ref()) {
            return done.clone();
        }
        let by_area = |v: Vec<f64>| -> Vec<f64> { v.iter().zip(&w.area_km2).map(|(a, b)| a * b).collect() };
        let weight = match kind {
            DROUGHT => by_area(self.dry_prone(bundle, w)),
            QUAKE => by_area(self.fault(bundle, w)),
            TSUNAMI => self.wave_weight(bundle, w),
            _ => by_area(Self::flood_prone(w)),
        };
        if let Some(s) = &mut self.still {
            s.1[kind] = Some(weight.clone());
        }
        weight
    }

    fn chance(&mut self, kind: usize, year: i64, rate: f64, env: &Env) -> Vec<Command> {
        let w = env.w;
        let by_area = |v: Vec<f64>| -> Vec<f64> { v.iter().zip(&w.area_km2).map(|(a, b)| a * b).collect() };
        match kind {
            ERUPTION => {
                let hazard = ERUPTION_RATE * rate * self.activity;
                let d = self.draws("events.eruption", year);
                let u: [f64; 4] = std::array::from_fn(|k| d.uniform(k as u64));
                if self.vents.is_empty() || u[0] >= 1.0 - exp(-hazard) || !(self.vent_weight.iter().sum::<f64>() > 0.0) {
                    return Vec::new();
                }
                let settled = self.settled(w);
                let weight: Vec<f64> =
                    self.vents.iter().zip(&self.vent_weight).map(|(&v, &x)| x * settled[v]).collect();
                vec![Command {
                    kind,
                    row: Some(self.vents[pick(&weight, u[1])]),
                    size: Some(pick(&sizes(kind), u[2]) as i64 + 1),
                    month: Some((u[3] * 12.0) as i64),
                    ..Command::default()
                }]
            }
            CURSE | SURGE => {
                let weight = by_area(env.magic.risk(w));
                let base = if kind == CURSE { CURSE_RATE } else { SURGE_RATE };
                self.tile_chance(w, kind, year, rate, base, &weight, None)
            }
            DROUGHT => {
                let weight = self.still_weight(kind, env);
                self.tile_chance(w, kind, year, rate, DROUGHT_RATE, &weight, None)
            }
            PLAGUE => {
                let cities: Vec<(usize, f64)> = Self::cities(env)
                    .iter()
                    .map(|&(i, size, busy)| {
                        let open = (size >= PLAGUE_MIN) as u8 as f64;
                        (i, PLAGUE_RATE * rate * (size / PLAGUE_REF) * (1.0 + PLAGUE_TRADE * busy) * open)
                    })
                    .filter(|&(_, h)| h > 0.0)
                    .collect();
                let d = self.draws("events.plague", year);
                let what = self.draws("events.plague.what", year);
                cities
                    .into_iter()
                    .filter(|&(i, h)| d.uniform(i as u64) < -expm1(-h))
                    .map(|(i, _)| Command {
                        kind,
                        row: env.towns.as_deref().map(|p| p.towns[i].row),
                        settlement: Some(i),
                        size: Some(pick(&sizes(kind), what.uniform(i as u64 * 4)) as i64 + 1),
                        month: Some((what.uniform(i as u64 * 4 + 1) * 12.0) as i64),
                        ..Command::default()
                    })
                    .collect()
            }
            QUAKE => {
                let weight = self.still_weight(kind, env);
                self.tile_chance(w, kind, year, rate, QUAKE_RATE, &weight, None)
            }
            TSUNAMI => {
                let weight = self.still_weight(kind, env);
                self.tile_chance(w, kind, year, rate, TSUNAMI_RATE, &weight, None)
            }
            FLOOD => {
                let wet: Vec<f64> = self.wetness(year).iter().map(|&x| x * x).collect();
                let weight = self.still_weight(kind, env);
                self.tile_chance(w, kind, year, rate, FLOOD_RATE, &weight, Some(&wet))
            }
            _ => {
                let weight = self.sunder_weight(env);
                self.tile_chance(w, kind, year, rate, SUNDER_RATE, &weight, None)
            }
        }
    }

    /// Where waves from quakes out at sea come ashore.
    fn wave_weight(&mut self, bundle: &Bundle, w: &World) -> Vec<f64> {
        let sea = self.sea_fault(bundle, w);
        (0..w.size)
            .map(|l| {
                let low = exp(-w.elevation_m[l].max(0.0) / TSUNAMI_LOW_M);
                sea[l] * w.coast[l] as u8 as f64 * low * w.area_km2[l]
            })
            .collect()
    }

    /// Now and then, a plausible blow where it makes a story.
    fn direct(&mut self, year: i64, env: &Env) -> Option<Command> {
        let (w, bundle) = (env.w, env.bundle);
        let d = self.draws("events.director", year);
        let u: [f64; 6] = std::array::from_fn(|k| d.uniform(k as u64));
        if u[0] >= DIRECTOR_CHANCE || self.totals.iter().sum::<f64>() < 1e4 {
            return None;
        }
        let totals = self.totals.clone();
        let times = |v: Vec<f64>| -> Vec<f64> { v.iter().zip(&totals).map(|(a, b)| a * b).collect() };
        // (kind, the towns or vents the weights belong to (else rows), weights, how likely, why)
        let mut options: Vec<(usize, Option<Vec<usize>>, Vec<f64>, f64, &'static str)> = Vec::new();
        if !self.vents.is_empty() && self.rate[ERUPTION] > 0.0 {
            let chord = 2.0 * sin(VENT_REACH_KM / EARTH_KM / 2.0);
            let crowd: Vec<f64> = self
                .vents
                .iter()
                .zip(&self.vent_weight)
                .map(|(&v, &x)| {
                    let near: f64 = (0..w.size)
                        .filter(|&l| {
                            let g: [f64; 3] = std::array::from_fn(|k| w.xyz[l][k] - w.xyz[v][k]);
                            dot(g, g) <= chord * chord
                        })
                        .map(|l| totals[l])
                        .sum();
                    near * x
                })
                .collect();
            if crowd.iter().any(|&c| c > 0.0) {
                options.push((ERUPTION, Some(self.vents.clone()), crowd, 2.0, "crowded land below a volcano"));
            }
        }
        if self.magic_on {
            let risk = env.magic.risk(w);
            if self.rate[CURSE] > 0.0 {
                options.push((CURSE, None, times(risk.clone()), 1.0, "strain among many people"));
            }
            if self.rate[SURGE] > 0.0 {
                let squared = risk.iter().map(|r| r * r).collect();
                options.push((SURGE, None, times(squared), 1.0, "strain at breaking point"));
            }
        }
        if self.rate[DROUGHT] > 0.0 {
            let dry = times(self.dry_prone(bundle, w));
            options.push((DROUGHT, None, dry, 1.0, "hungry farmers on marginal land"));
        }
        if self.rate[PLAGUE] > 0.0 && env.towns.is_some() {
            let cities = Self::cities(env);
            if !cities.is_empty() {
                let ids = cities.iter().map(|c| c.0).collect();
                let weight = cities
                    .iter()
                    .map(|&(_, size, busy)| {
                        size * (1.0 + PLAGUE_TRADE * busy) * (size >= PLAGUE_MIN) as u8 as f64
                    })
                    .collect();
                options.push((PLAGUE, Some(ids), weight, 1.0, "a great city on busy roads"));
            }
        }
        if self.rate[QUAKE] > 0.0 {
            let fault = self.fault(bundle, w).iter().map(|f| f * f).collect();
            options.push((QUAKE, None, times(fault), 1.0, "crowded land on a fault"));
        }
        if self.rate[TSUNAMI] > 0.0 {
            let sea = self.sea_fault(bundle, w);
            let weight = sea.iter().enumerate().map(|(l, &f)| f * w.coast[l] as u8 as f64 * totals[l]).collect();
            options.push((TSUNAMI, None, weight, 0.5, "crowded coasts facing a fault under the sea"));
        }
        if self.rate[FLOOD] > 0.0 {
            options.push((FLOOD, None, times(Self::flood_prone(w)), 1.0, "crowded floodplains"));
        }
        if self.rate[SUNDER] > 0.0 {
            let land = self.sunder_weight(env);
            let weight = (0..w.size).map(|l| land[l] / w.area_km2[l] * totals[l]).collect();
            let why = if self.magic_on { "crowded low land, strained" } else { "crowded low land on a fault" };
            options.push((SUNDER, None, weight, 0.3, why));
        }
        options.retain(|o| o.2.iter().any(|&x| x > 0.0));
        if options.is_empty() {
            return None;
        }
        let odds: Vec<f64> = options.iter().map(|o| o.3).collect();
        let (kind, ids, weight, _, why) = options.swap_remove(pick(&odds, u[1]));
        // among the likeliest few, mostly the likeliest
        let mut top: Vec<usize> = (0..weight.len()).collect();
        top.sort_by(|&a, &b| weight[b].total_cmp(&weight[a]));
        top.truncate(8);
        let squared: Vec<f64> = top.iter().map(|&i| weight[i] * weight[i]).collect();
        let chosen = top[pick(&squared, u[2])];
        let at = ids.as_ref().map_or(chosen, |v| v[chosen]);
        let plague = kind == PLAGUE;
        Some(Command {
            kind,
            row: if plague { env.towns.as_deref().map(|p| p.towns[at].row) } else { Some(at) },
            settlement: plague.then_some(at),
            size: Some(pick(&DIRECTOR_SIZES, u[3]) as i64 + 1),
            month: Some((u[4] * 12.0) as i64),
            why: Some(why),
            ..Command::default()
        })
    }

    // ── beginning ──
    /// Why a chance event happened.
    fn causes(&mut self, cmd: &Command, year: i64, env: &Env) -> Vec<Value> {
        let row = cmd.row.unwrap_or(0);
        let plain = |s: &str| vec![json!(s)];
        match cmd.kind {
            ERUPTION => plain("volcano"),
            DROUGHT => plain("dry land"),
            PLAGUE => plain("a crowded, busy place"),
            QUAKE => plain(if self.fault(env.bundle, env.w)[row] >= 0.3 {
                "a fault in the earth"
            } else {
                "a volcano stirring"
            }),
            TSUNAMI => plain("a quake under the sea"),
            FLOOD => {
                let mut out = plain("a big river");
                if cmd.wetness.unwrap_or(1.0) >= 1.3 {
                    out.push(json!("a wet year"));
                }
                out
            }
            SUNDER => plain(if self.sunder_magical(env, row) { "strain" } else { "the earth's plates" }),
            _ => {
                let mut causes = plain("strain");
                for record in self.log.iter().rev() {
                    if year - record.year > 500 || causes.len() >= 3 {
                        break;
                    }
                    if record.kind == SURGE || record.kind == CURSE {
                        let km = EARTH_KM * acos(dot(env.w.xyz[record.row], env.w.xyz[row]).clamp(-1.0, 1.0));
                        if km <= 1000.0 {
                            causes.push(json!(record.id));
                        }
                    }
                }
                causes
            }
        }
    }

    fn duration(a: &Active) -> i64 {
        let s = (a.size - 1) as usize;
        match a.kind {
            ERUPTION => years(ASH_YEARS[s]).max(if COOL_C[s] > 0.0 { years(COOL_YEARS) } else { 1 }),
            CURSE => CURSE_YEARS[s],
            SURGE => years(SURGE_YEARS[s]),
            DROUGHT => DROUGHT_YEARS[s],
            PLAGUE => PLAGUE_INFECTIOUS,
            QUAKE => years(QUAKE_YEARS),
            TSUNAMI => years(TSUNAMI_YEARS),
            FLOOD => if a.size >= 2 { 4 } else { 1 },
            _ => 2,
        }
    }

    fn start(&mut self, year: i64, cmd: &Command, origin: &'static str, causes: Vec<Value>, env: &mut Env) {
        let (kind, row) = (cmd.kind, cmd.row.expect("a placed command"));
        let fill = self.draws("events.fill", year);
        let at = ((kind * self.rows + row) * 2) as u64;
        let size = cmd.size.unwrap_or_else(|| pick(&sizes(kind), fill.uniform(at)) as i64 + 1);
        let month = cmd.month.unwrap_or_else(|| (fill.uniform(at + 1) * 12.0) as i64);
        let s = (size - 1) as usize;
        let mut a = Active {
            id: self.log.len(),
            kind,
            row,
            size,
            month,
            start: year,
            new_vent: kind == ERUPTION && env.w.volcano[row] < VOLCANIC_MIN,
            cooling_deaths: (kind == ERUPTION && COOL_C[s] > 0.0).then_some(0.0),
            settlement: cmd.settlement,
            rise: cmd.rise,
            wetness: cmd.wetness,
            ..Active::default()
        };
        a.end = year + Self::duration(&a) - 1;
        let mut effects = Map::new();
        for key in ["deaths", "killed", "starved"] {
            effects.insert(key.into(), json!(0));
        }
        self.log.push(Event {
            id: a.id,
            kind,
            year,
            month,
            lat: rounded(env.w.lat[row], 3),
            lon: rounded(env.w.lon[row], 3),
            row,
            size,
            origin,
            causes,
            effects,
            settlement: cmd.settlement,
            ..Event::default()
        });
        let id = a.id;
        self.active.push(a);
        let k = self.active.len() - 1;
        self.begin(k, env);
        let a = self.active[k].clone();
        let foot = self.foot(&a, env);
        let near: Vec<usize> =
            foot.rows.iter().zip(&foot.weight).filter(|(_, &x)| x >= AFFECTED_MIN).map(|(&l, _)| l).collect();
        let affected = whole(near.iter().map(|&l| self.totals[l]).sum());
        let area = whole(near.iter().map(|&l| env.w.area_km2[l]).sum());
        let effects = &mut self.log[id].effects;
        let people = effects.entry("people_affected").or_insert(json!(affected)).as_i64().unwrap_or(0);
        effects.entry("area_km2").or_insert(json!(area));
        let big = a.size >= BLOW_SIZE && people >= BLOW_PEOPLE;
        if big || origin == "director" {
            self.quiet_until = self.quiet_until.max(year + QUIET_YEARS);
        }
    }

    /// Once, when an event starts: fill in its record, and its first effects.
    fn begin(&mut self, k: usize, env: &mut Env) {
        let a = self.active[k].clone();
        let (id, s, row) = (a.id, (a.size - 1) as usize, a.row);
        match a.kind {
            ERUPTION => {
                let foot = self.foot(&a, env);
                let w = env.w;
                self.log[id].radius_km = rounded(ASH_KM[s], 1);
                let ash: f64 = foot.rows.iter().zip(&foot.weight).filter(|(_, &x)| x >= AFFECTED_MIN)
                    .map(|(&l, _)| w.area_km2[l]).sum();
                self.log[id].effects.insert("ash_km2".into(), json!(whole(ash)));
                if COOL_C[s] > 0.0 {
                    let radians = std::f64::consts::PI / 180.0;
                    let dt: Vec<f64> = (0..w.size)
                        .map(|l| -COOL_C[s] * (POLAR.0 + (POLAR.1 - POLAR.0) * sin(w.lat[l] * radians).abs()))
                        .collect();
                    let ratio = self.harvest(env.bundle, &dt, None);
                    let cooled: Vec<usize> = (0..w.size).filter(|&l| ratio[l] <= 0.95).collect();
                    let people = whole(cooled.iter().map(|&l| self.totals[l]).sum());
                    let area = whole(cooled.iter().map(|&l| w.area_km2[l]).sum());
                    let effects = &mut self.log[id].effects;
                    effects.insert("cooling_c".into(), json!(COOL_C[s]));
                    effects.insert("cooling_deaths".into(), json!(0));
                    effects.insert("people_cooled".into(), json!(people));
                    effects.insert("cooled_km2".into(), json!(area));
                }
                let mount = format!("Mount {}", self.place(row));
                self.log[id].name = match s {
                    0 => format!("Rumbling of {mount}"),
                    1 => format!("Eruption of {mount}"),
                    2 => format!("Great eruption of {mount}"),
                    _ => format!("Cataclysm of {mount}"),
                };
                if a.new_vent {
                    self.log[id].effects.insert("new_vent".into(), json!(true));
                }
            }
            CURSE => {
                let word = CURSE_WORDS[(self.draw("events.curse_name", a.start, row) * 10.0) as usize];
                let name = format!("The {word} Winter of {}", self.place(row));
                let record = &mut self.log[id];
                record.radius_km = CURSE_KM[s];
                record.effects.insert("cooling_c".into(), json!(CURSE_C[s]));
                record.name = name;
            }
            SURGE => {
                self.log[id].radius_km = SURGE_KM[s];
                let dead = self.draw("events.surge_sign", a.start, row) < SURGE_DEAD;
                let scale = if env.magic.enabled { 0.5 + env.magic.power } else { 1.0 };
                let delta = if dead { -1.0 } else { 1.0 } * SURGE_SCAR[s] * scale;
                let released = env.magic.surge(env.w, row, SURGE_KM[s], delta);
                let foot = self.foot(&a, env);
                let core: Vec<f64> = foot.rows.iter().zip(&foot.weight).filter(|(_, &x)| x >= 0.3)
                    .map(|(&l, _)| released[l]).collect();
                let mean = if core.is_empty() { 0.0 } else { core.iter().sum::<f64>() / core.len() as f64 };
                let word = SURGE_WORDS[(self.draw("events.surge_name", a.start, row) * 8.0) as usize];
                let name =
                    format!("The {} Surge at {}", if dead { "Withering" } else { word }, self.place(row));
                let record = &mut self.log[id];
                record.effects.insert("magic_change".into(), json!(rounded(delta, 3)));
                record.effects.insert("strain_released".into(), json!(rounded(mean, 3)));
                record.name = name;
            }
            DROUGHT => {
                let title = ["The Dry Year", "The Dry Years", "The Great Drought", "The Long Drought"][s];
                let name = format!("{title} of {}", self.place(row));
                let record = &mut self.log[id];
                record.radius_km = DROUGHT_KM[s];
                record.effects.insert("dryness".into(), json!(rounded(1.0 - DROUGHT_RAIN[s], 2)));
                record.name = name;
            }
            PLAGUE => {
                let sid = a.settlement;
                let town = sid.and_then(|i| env.towns.as_deref().map(|p| (p.towns[i].species, p.towns[i].row)));
                let (size, count) = (self.rows, self.species);
                let species = town.map_or_else(
                    || (1..count).fold(0, |best, x| {
                        if env.pop[x * size + row] > env.pop[best * size + row] { x } else { best }
                    }),
                    |t| t.0,
                );
                let d = self.draws(&format!("events.plague/{}/{}", a.start, row), 0);
                let u: Vec<f64> = (0..2 * count + 2).map(|i| d.uniform(i as u64)).collect();
                let susceptible: Vec<f64> = (0..count)
                    .map(|x| {
                        if x == species {
                            1.0
                        } else if u[2 * x] < PLAGUE_CROSS[s] {
                            0.4 + 0.6 * u[2 * x + 1]
                        } else {
                            0.0
                        }
                    })
                    .collect();
                let word = PLAGUE_WORDS[(u[u.len() - 2] * 10.0) as usize];
                let noun = PLAGUE_NOUNS[(u[u.len() - 1] * 4.0) as usize];
                let home = self.place(town.map_or(row, |t| t.1));
                let record = &mut self.log[id];
                for key in ["people_affected", "area_km2", "places_struck", "farthest_km"] {
                    record.effects.insert(key.into(), json!(0));
                }
                let shown: Vec<f64> = susceptible.iter().map(|&x| rounded(x, 2)).collect();
                record.effects.insert("susceptible".into(), json!(shown));
                record.name = format!("The {word} {noun} of {home}");
                record.radius_km = 0.0;
                self.active[k].susceptible = susceptible;
                self.strike(k, env, a.start, sid, None, row);
            }
            QUAKE => {
                let name = format!("{} {}", QUAKE_WORDS[s], self.disaster_place(env, row));
                self.log[id].radius_km = QUAKE_KM[s];
                self.log[id].name = name;
                let foot = self.foot(&a, env);
                self.topple(&a, env, &foot, QUAKE_FALL[s]);
                let sea = self.sea_fault(env.bundle, env.w)[row];
                self.log[id].effects.insert("sea_fault".into(), json!(rounded(sea, 2)));
                // beside the sea, near a boundary under it, a quake may raise a great wave
                let rate = self.rate[TSUNAMI];
                if rate > 0.0 && env.w.coast[row] && sea >= TSUNAMI_SEA_FAULT && TSUNAMI_FROM_QUAKE[s] > 0.0 {
                    let p = 1.0 - pow(1.0 - TSUNAMI_FROM_QUAKE[s], rate);
                    let d = self.draws(&format!("events.quake_wave/{}", a.start), 0);
                    if d.uniform(row as u64) < p {
                        let up = (d.uniform((row + self.rows) as u64) < 0.3) as i64;
                        let size = (s as i64 + up).clamp(1, 4);
                        let wave = Command { kind: TSUNAMI, row: Some(row), size: Some(size), month: Some(a.month),
                                             ..Command::default() };
                        self.follow.push((wave, vec![json!(id)]));
                    }
                }
            }
            TSUNAMI | FLOOD => {
                let foot = self.foot(&a, env);
                let w = env.w;
                let km = Self::km(w, row);
                let far: Vec<(usize, f64)> = foot.rows.iter().zip(&foot.weight).filter(|(_, &x)| x >= AFFECTED_MIN)
                    .map(|(&l, &x)| (l, x)).collect();
                let wave = a.kind == TSUNAMI;
                let radius = if far.is_empty() {
                    if wave { 30.0 } else { 20.0 }
                } else {
                    rounded(far.iter().map(|&(l, _)| km[l]).fold(0.0, f64::max), 1)
                };
                let area = whole(far.iter().map(|&(l, x)| w.area_km2[l] * x).sum());
                let words = if wave { TSUNAMI_WORDS } else { FLOOD_WORDS };
                let name = format!("{} {}", words[s], self.disaster_place(env, row));
                let record = &mut self.log[id];
                record.radius_km = radius;
                record.name = name;
                let key = if wave { "coast_struck_km2" } else { "flooded_km2" };
                record.effects.insert(key.into(), json!(area));
                if !wave {
                    record.effects.insert("river_m3s".into(), json!(whole(w.river_q[row])));
                    if let Some(wet) = a.wetness {
                        record.effects.insert("wetness".into(), json!(wet));
                    }
                }
                let fall = if wave { TSUNAMI_FALL[s] } else { FLOOD_FALL[s] };
                self.topple(&a, env, &foot, fall);
            }
            _ => {
                let rise = a.rise.unwrap_or_else(|| {
                    let (pairs, up) = Self::rise_at(env.w, row, s);
                    (!pairs.is_empty() || !up.is_empty())
                        && self.draw("events.sunder_how", a.start, row) < RISE_SHARE
                });
                self.active[k].rise = Some(rise);
                self.log[id].rise = Some(rise);
                let w = env.w;
                let area = |rows: &[usize]| whole(rows.iter().map(|&l| w.area_km2[l]).sum());
                if rise {
                    let (pairs, up) = Self::rise_at(w, row, s);
                    let mut all: Vec<usize> = up.clone();
                    pairs.iter().for_each(|&(x, y)| all.extend([x, y]));
                    all.sort_unstable();
                    all.dedup();
                    let record = &mut self.log[id];
                    record.rows = all.clone();
                    record.effects.insert("crossings_raised".into(), json!(pairs.len()));
                    record.effects.insert("risen_km2".into(), json!(area(&up)));
                    record.effects.insert("ruins_risen".into(), json!(0));
                    self.active[k].raise = pairs;
                    self.active[k].up = all;
                } else {
                    let sink = Self::sink_at(w, row, s);
                    let flee = Self::flight(w, &sink);
                    let record = &mut self.log[id];
                    record.rows = sink.clone();
                    record.effects.insert("rows_sunk".into(), json!(sink.len()));
                    record.effects.insert("sunk_km2".into(), json!(area(&sink)));
                    for key in ["fled", "towns_drowned", "ruins_drowned"] {
                        record.effects.insert(key.into(), json!(0));
                    }
                    self.active[k].sink = sink;
                    self.active[k].flee = flee;
                }
                let magical = self.sunder_magical(env, row);
                let place = self.disaster_place(env, row);
                let words = if rise { RISE_WORDS } else { SINK_WORDS };
                let title = if magical && s >= 2 && !rise { "The Unmaking of" } else { words[s] };
                let a = &self.active[k];
                let record = &mut self.log[id];
                if magical {
                    record.effects.insert("magical".into(), json!(true));
                }
                record.radius_km = SUNDER_KM[s];
                record.name = format!("{title} {place}");
                self.land_changes.push(Change {
                    event: id,
                    rise,
                    sink: a.sink.clone(),
                    flee: a.flee.clone(),
                    raise: a.raise.clone(),
                    up: a.up.iter().copied().filter(|&r| env.w.drowned[r]).collect(),
                });
            }
        }
    }

    // ── each year it runs ──
    fn apply(&mut self, k: usize, year: i64, env: &Env, cond: &mut Conditions) {
        let a = self.active[k].clone();
        let (id, s) = (a.id, (a.size - 1) as usize);
        let t = year - a.start;
        if a.kind == PLAGUE {
            self.spread(k, env, year);
            let steps: Vec<Step> = self.log[id].path.iter().filter(|p| p.year == year).cloned().collect();
            for step in steps {
                self.plague_kill(k, env, &step, cond, year);
            }
            return;
        }
        let foot = self.foot(&a, env);
        let rows = Rc::new(foot.rows.clone());
        let scaled = |c: f64| -> Vec<f64> { foot.weight.iter().map(|&x| c * x).collect() };
        match a.kind {
            ERUPTION => {
                if t == 0 {
                    self.kill(id, &foot.rows, &foot.kill, cond);
                }
                let fade = exp(-(t as f64) / ASH_YEARS[s]);
                if fade >= FADE_END {
                    self.harm(id, &rows, foot.weight.iter().map(|&x| ASH_CUT[s] * x * fade).collect(), cond);
                }
                if COOL_C[s] > 0.0 {
                    let cool = COOL_C[s] * exp(-(t as f64) / COOL_YEARS);
                    if cool >= 0.05 {
                        let radians = std::f64::consts::PI / 180.0;
                        let dt: Vec<f64> = (0..env.w.size)
                            .map(|l| -cool * (POLAR.0 + (POLAR.1 - POLAR.0) * sin(env.w.lat[l] * radians).abs()))
                            .collect();
                        let ratio = self.harvest(env.bundle, &dt, None);
                        self.ratio_harm(id, None, ratio, cond, COLD_WILD, true);
                    }
                }
            }
            CURSE => {
                let length = CURSE_YEARS[s] as f64;
                if t == 0 {
                    self.kill(id, &foot.rows, &scaled(CURSE_KILL[s]), cond);
                }
                let shape = ((length - t as f64) / (0.4 * length).max(1.0)).min(1.0);
                let dt: Vec<f64> = foot.weight.iter().map(|&x| -CURSE_C[s] * x * shape).collect();
                let ratio = self.harvest(env.bundle, &dt, Some(&foot.rows));
                self.ratio_harm(id, Some(&rows), ratio, cond, CURSE_WILD, false);
            }
            SURGE => {
                if t == 0 {
                    let scale = if env.magic.enabled { 0.5 + env.magic.power } else { 1.0 };
                    let share: Vec<f64> =
                        foot.weight.iter().map(|&x| (SURGE_KILL[s] * scale * x).min(0.95)).collect();
                    self.kill(id, &foot.rows, &share, cond);
                }
                let fade = exp(-(t as f64) / SURGE_YEARS[s]);
                if fade >= FADE_END {
                    self.harm(id, &rows, foot.weight.iter().map(|&x| SURGE_CUT * x * fade).collect(), cond);
                }
            }
            DROUGHT => {
                let system = format!("events.drought/{}", a.start);
                let swing = 1.0 - DROUGHT_SWING * self.draw(&system, year, a.row);
                let rain: Vec<f64> =
                    foot.weight.iter().map(|&x| 1.0 - (1.0 - DROUGHT_RAIN[s]) * swing * x).collect();
                let ratio = self.harvest_dry(env.bundle, &rain, Some(&foot.rows));
                self.ratio_harm(id, Some(&rows), ratio, cond, DROUGHT_WILD, false);
            }
            QUAKE => {
                if t == 0 {
                    let share = foot.weight.iter().map(|&x| QUAKE_KILL[s] * pow(x, 1.5)).collect();
                    let share = self.townish(env, &foot.rows, share, QUAKE_TOWN);
                    self.kill(id, &foot.rows, &share, cond);
                }
                let fade = exp(-(t as f64) / QUAKE_YEARS);
                if fade >= FADE_END {
                    self.harm(id, &rows, foot.weight.iter().map(|&x| QUAKE_CUT[s] * x * fade).collect(), cond);
                }
            }
            TSUNAMI => {
                if t == 0 {
                    let share = self.townish(env, &foot.rows, scaled(TSUNAMI_KILL[s]), TSUNAMI_TOWN);
                    self.kill(id, &foot.rows, &share, cond);
                }
                let fade = exp(-(t as f64) / TSUNAMI_YEARS);
                if fade >= FADE_END {
                    self.harm(id, &rows, foot.weight.iter().map(|&x| TSUNAMI_CUT[s] * x * fade).collect(), cond);
                }
            }
            FLOOD => {
                if t == 0 {
                    let share = self.townish(env, &foot.rows, scaled(FLOOD_KILL[s]), FLOOD_TOWN);
                    self.kill(id, &foot.rows, &share, cond);
                    self.harm(id, &rows, scaled(FLOOD_CUT[s]), cond);
                } else if s >= 1 {
                    // the silt the water left
                    for (&l, &x) in foot.rows.iter().zip(&foot.weight) {
                        cond.farm_factor[l] *= 1.0 + FLOOD_SILT * x;
                    }
                }
            }
            _ => {
                let mut sunk = vec![false; self.rows];
                a.sink.iter().for_each(|&l| sunk[l] = true);
                let (ring, weight): (Vec<usize>, Vec<f64>) =
                    foot.rows.iter().zip(&foot.weight).filter(|(&l, _)| !sunk[l]).map(|(&l, &x)| (l, x)).unzip();
                if t == 0 {
                    if !a.sink.is_empty() {
                        let share: Vec<f64> = a
                            .sink
                            .iter()
                            .map(|&r| {
                                if a.flee.iter().any(|&(x, to)| x == r && to < 0) { 1.0 } else { SINK_KILL[s] }
                            })
                            .collect();
                        self.kill(id, &a.sink, &share, cond);
                    }
                    let share: Vec<f64> = weight.iter().map(|&x| SHAKE_KILL[s] * x).collect();
                    self.kill(id, &ring, &share, cond);
                }
                let fade = exp(-(t as f64) / 0.5);
                let harm = weight.iter().map(|&x| SHAKE_CUT[s] * x * fade).collect();
                self.harm(id, &Rc::new(ring), harm, cond);
            }
        }
    }

    // ── the year ──
    /// Start this year's events and give what all running ones do to the year.
    pub fn step(&mut self, year: i64, env: &mut Env, commands: &[Command]) -> Conditions {
        let size = self.rows;
        self.year = year;
        self.totals = vec![0.0; size];
        for plane in env.pop.chunks(size) {
            self.totals.iter_mut().zip(plane).for_each(|(t, &p)| *t += p);
        }
        let mut starts: Vec<(Command, &'static str, Vec<Value>)> = Vec::new();
        for c in commands {
            match self.queued(c, env) {
                Ok(cmd) => starts.push((cmd, "user", vec![json!("user")])),
                Err(why) => self.voided.push((year, c.kind, why)),
            }
        }
        for kind in 0..TYPES.len() {
            let rate = self.rate[kind];
            if rate > 0.0 && (self.magic_on || !magical(kind)) {
                let cmds = self.chance(kind, year, rate, env);
                for cmd in cmds {
                    let why = self.causes(&cmd, year, env);
                    starts.push((cmd, "chance", why));
                }
            }
        }
        if self.director && year >= self.quiet_until.max(DIRECTOR_START) {
            if let Some(cmd) = self.direct(year, env) {
                let why = vec![json!("director"), json!(cmd.why)];
                starts.push((cmd, "director", why));
            }
        }
        for (cmd, origin, causes) in starts {
            self.start(year, &cmd, origin, causes, env);
            while !self.follow.is_empty() {
                let (follow, why) = self.follow.remove(0); // what it set off (a quake's wave), at once
                self.start(year, &follow, origin, why, env);
            }
        }
        let mut cond = Conditions::usual(self.species, size);
        self.year_kill.clear();
        self.year_harm.clear();
        for k in 0..self.active.len() {
            self.apply(k, year, env, &mut cond);
        }
        cond
    }

    /// Where each running event reaches (what the realms read to tell which event dealt a town its blow).
    pub fn reaches(&mut self, env: &Env) -> Vec<crate::realms::Reach> {
        let mut out = Vec::new();
        for k in 0..self.active.len() {
            let a = self.active[k].clone();
            let foot = self.foot(&a, env);
            let path = if a.kind == PLAGUE {
                self.log[a.id].path.iter().map(|p| p.row).collect()
            } else {
                Default::default()
            };
            let everywhere = a.kind == ERUPTION && COOL_C[(a.size - 1) as usize] > 0.0;
            out.push(crate::realms::Reach { event: a.id, kind: TYPES[a.kind].to_string(), rows: foot.rows.clone(),
                                            weight: foot.weight.clone(), path, everywhere });
        }
        out
    }

    /// Record this year's outcomes in the running events and close those that are over. `killed`, `starved` and
    /// `unborn`: per row, all species, from the demography.
    pub fn after(&mut self, year: i64, env: &Env, killed: Option<&[f64]>, starved: Option<&[f64]>,
                 unborn: Option<&[f64]>) {
        let (other_kill, other_harm) = (self.other_kill.take(), self.other_harm.take());
        if self.active.is_empty() {
            return;
        }
        let size = self.rows;
        let place: HashMap<usize, usize> = self.active.iter().enumerate().map(|(k, a)| (a.id, k)).collect();
        if let Some(killed) = killed.filter(|_| !self.year_kill.is_empty()) {
            let mut total = vec![0.0; size];
            for (_, rows, share) in &self.year_kill {
                rows.iter().zip(share).for_each(|(&l, &s)| total[l] += s);
            }
            if let Some(other) = &other_kill {
                total.iter_mut().zip(other).for_each(|(t, o)| *t += o);
            }
            for (id, rows, share) in &self.year_kill {
                let part: f64 = rows
                    .iter()
                    .zip(share)
                    .map(|(&l, &s)| if total[l] > 0.0 { killed[l] * (s / total[l]) } else { 0.0 })
                    .sum();
                self.active[place[id]].killed += part;
            }
        }
        if (starved.is_some() || unborn.is_some()) && !self.year_harm.is_empty() {
            let mut total = vec![0.0; size];
            for h in &self.year_harm {
                match &h.rows {
                    None => total.iter_mut().zip(&h.harm).for_each(|(t, x)| *t += x),
                    Some(rows) => rows.iter().zip(&h.harm).for_each(|(&l, &x)| total[l] += x),
                }
            }
            if let Some(other) = &other_harm {
                total.iter_mut().zip(other).for_each(|(t, o)| *t += o);
            }
            for h in &self.year_harm {
                let at = |i: usize| h.rows.as_ref().map_or(i, |r| r[i]);
                let part = |source: &[f64]| -> f64 {
                    h.harm
                        .iter()
                        .enumerate()
                        .map(|(i, &x)| if total[at(i)] > 0.0 { source[at(i)] * (x / total[at(i)]) } else { 0.0 })
                        .sum()
                };
                let a = &mut self.active[place[&h.active]];
                if let Some(source) = starved {
                    let p = part(source);
                    if h.cooling {
                        a.cooling_deaths = Some(a.cooling_deaths.unwrap_or(0.0) + p);
                    } else {
                        a.starved += p;
                    }
                }
                if let Some(source) = unborn {
                    let p = part(source);
                    a.births_lost = Some(a.births_lost.unwrap_or(0.0) + p);
                }
            }
        }
        let mut still = Vec::new();
        for a in std::mem::take(&mut self.active) {
            let effects = &mut self.log[a.id].effects;
            effects.insert("killed".into(), json!(whole(a.killed)));
            effects.insert("starved".into(), json!(whole(a.starved)));
            if let Some(x) = a.cooling_deaths {
                effects.insert("cooling_deaths".into(), json!(whole(x)));
            }
            if let Some(x) = a.births_lost {
                effects.insert("births_lost".into(), json!(whole(x)));
            }
            let deaths = whole(a.killed + a.starved + a.cooling_deaths.unwrap_or(0.0));
            effects.insert("deaths".into(), json!(deaths));
            if year >= a.end {
                let foot = self.foot(&a, env);
                // (people as they are now, after the year)
                let after: f64 = foot.rows.iter().zip(&foot.weight).filter(|(_, &x)| x >= AFFECTED_MIN)
                    .map(|(&l, _)| env.pop.chunks(size).map(|plane| plane[l]).sum::<f64>())
                    .sum();
                self.log[a.id].effects.insert("people_after".into(), json!(whole(after)));
                self.log[a.id].ended = Some(year);
                self.feet.remove(&a.id);
            } else {
                still.push(a);
            }
        }
        self.active = still;
        self.year_kill.clear();
        self.year_harm.clear();
        if year % 50 == 0 {
            self.resist.retain(|_, v| Self::resist_now(*v, year) > 0.0); // faded to nothing
        }
    }
}

/// The volcanoes: the most active cells, each well apart; each weighs the activity of the volcanic cells nearest it.
fn volcanoes(w: &World, v: &[f64], volcanic: &[usize]) -> (Vec<usize>, Vec<f64>) {
    let mut cand: Vec<usize> = (0..w.size).filter(|&l| v[l] >= VENT_MIN).collect();
    cand.sort_by(|&a, &b| v[b].total_cmp(&v[a]));
    let chord2 = pow(2.0 * sin(VENT_APART_KM / EARTH_KM / 2.0), 2.0);
    let mut vents: Vec<usize> = Vec::new();
    for &c in &cand {
        let apart = |&o: &usize| (0..3).map(|k| pow(w.xyz[c][k] - w.xyz[o][k], 2.0)).sum::<f64>() > chord2;
        if vents.iter().all(apart) {
            vents.push(c);
        }
    }
    let mut weight = vec![0.0; vents.len()];
    if !vents.is_empty() {
        for &l in volcanic {
            let near = (1..vents.len()).fold(0, |best, i| {
                if dot(w.xyz[l], w.xyz[vents[i]]) > dot(w.xyz[l], w.xyz[vents[best]]) { i } else { best }
            });
            weight[near] += v[l] * v[l] * w.area_km2[l];
        }
    }
    (vents, weight)
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Command { kind, row, at, size, month, settlement, rise, wetness, why });
crate::snap_struct!(Active { id, kind, row, size, month, start, end, killed, starved, cooling_deaths, births_lost, new_vent, settlement, rise, wetness, susceptible, sink, flee, raise, up });
crate::snap_struct!(Step { year, settlement, from, row });
crate::snap_struct!(Event { id, kind, year, month, lat, lon, row, radius_km, size, origin, causes, effects, name, ended, settlement, rise, rows, path, towns });
crate::snap_struct!(Foot { rows, weight, kill });
crate::snap_struct!(Change { event, rise, sink, flee, raise, up });
crate::snap_struct!(Harm { active, rows, harm, cooling });
crate::snap_struct!(Events { seed, species, rows, rate, director, magic_on, log, active, quiet_until, year, resist, voided, land_changes, follow, activity, volcanic, vents, vent_weight, vent_weight0, tile_order, tile_start, totals, year_kill, year_harm, other_kill, other_harm, feet, ratio, dry, faults, still, stamped });
