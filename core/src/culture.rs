//! Culture: how each people dresses, the emblems of realms and the signs of faiths, kept beside the history
//! (legacy/python/histsim/sim/culture.py and culture_tables.py, where the rules are told). Read only: nothing in the history reads
//! it, and its chance (rng systems "culture.*") is drawn by no other.
//!
//! Left for stage 6: the words that describe a dress or an emblem (`culture_words.py`) and the drawings.

use std::collections::{BTreeMap, BTreeSet, HashMap};

use serde_json::{json, Value};

use crate::rng::Draws;
use crate::world::World;

pub const EVERY: i64 = 25;
const REALM_TURN: i64 = crate::realms::EVERY;
const DRIFT: f64 = 0.012;
const ADAPT: f64 = 0.4;
const POOR: f64 = 0.15;
const FOUND_SHIFT: f64 = 0.25;
const BORROW: f64 = 0.015;
const MOST_BORROWED: usize = 1;
const TRADE_W: f64 = 1.0;
const RULE_W: f64 = 0.8;
const NEAR_W: f64 = 0.6;
const RULE_TOWN: f64 = 0.2;
const NEAR_SHARE: f64 = 0.15;
const TRADE_GOODS: f64 = 0.25;
const TASTE: f64 = 1.5;
const AT_HAND: f32 = 0.4;
const REACH_RINGS: usize = 2;
const METAL_SHARE: f64 = 0.15;
const RICH: f64 = 0.6;
const WEALTH_FLOW: f64 = 1.5;
const ZEAL_SIGN: f64 = 0.6;
const NAME_DIVISION: f64 = 0.5;
const LAND_DIVISION: f64 = 0.25;
const SIGN_KEEP: f64 = 0.4;
const SIGN_THREE: f64 = 0.3;
const LIGHT_FROM: f64 = 0.58;

pub const SLOTS: [&str; 23] = ["material", "cut", "pattern", "colour", "second", "accent", "head", "head_who",
    "hair_f", "hair_m", "beard", "ornament", "metal", "fastening", "paint", "paint_who", "fine_cut", "fine_head",
    "fine_pattern", "fine_colour", "fine_second", "fine_metal", "dwelling"];
const N: usize = SLOTS.len();
const ROW_FEATURES: [&str; 9] = ["cold", "cool", "mild", "hot", "dry", "wet", "coast", "high", "forest"];
pub const METALS: [&str; 5] = ["iron", "copper", "tin", "gold", "silver"];
const COLOURS: [&str; 5] = ["colour", "second", "accent", "fine_colour", "fine_second"];
const PARTED: [&str; 4] = ["per pale", "per fess", "per bend", "chevron"];
const RED: [&str; 2] = ["root red", "insect crimson"];
const PALE: [&str; 2] = ["white", "silver"];

fn slot(name: &str) -> usize {
    SLOTS.iter().position(|&s| s == name).expect("a slot")
}

// ── the tables ──
/// (name, colour, rare)
const DYES: [(&str, &str, bool); 13] = [("undyed", "#d6cab0", false), ("ochre", "#b07a3a", false),
    ("bark brown", "#6e4b30", false), ("root red", "#a63a2c", false), ("leaf blue", "#41618d", false),
    ("deep blue", "#24355f", false), ("weed yellow", "#c7a234", false), ("lichen violet", "#76507a", false),
    ("gall black", "#2b2723", false), ("leaf green", "#4e7a3c", false), ("sea purple", "#5c1e4b", true),
    ("insect crimson", "#b3173c", true), ("flower saffron", "#df8a1e", true)];

type Fit = fn(&Setting) -> f64;

const MATERIALS: [(&str, Fit, bool); 7] = [
    ("fur", |s| 0.95 * s.cold + 0.25 * s.cool * s.forage, false),
    ("hide", |s| 0.5 * s.forage + 0.3 * s.herd + 0.2 * s.cool, false),
    ("wool", |s| 1.2 * s.herd * (1.0 - 0.7 * s.hot) + 0.1, true),
    ("felt", |s| 1.1 * s.herd * s.dry.max(s.cold), false),
    ("linen", |s| s.till * (1.0 - 0.8 * s.hot) * (1.0 - 0.5 * s.dry) + 0.05, true),
    ("cotton", |s| 1.2 * s.till * s.hot.max(0.5 * s.mild), true),
    ("bark cloth", |s| s.forest * s.hot * (0.9 * s.forage + 0.4 * s.till), false),
];

const CUTS: [(&str, Fit); 10] = [
    ("tunic", |s| 0.45 + 0.35 * s.mild + 0.3 * s.cool - 0.25 * s.hot - 0.3 * s.cold),
    ("wrap", |s| 0.85 * s.hot + 0.25 * s.mild - s.cold),
    ("robe", |s| 0.9 * s.hot * s.dry + 0.3 * s.mild + 0.15 * s.wealth),
    ("crossed", |s| 0.45 * s.cool + 0.45 * s.mild + 0.2 * s.craft),
    ("poncho", |s| 0.7 * s.herd + 0.3 * s.cool + 0.4 * s.high - 0.3 * s.hot),
    ("laced", |s| 0.55 * s.cool + 0.3 * s.cold + 0.2 * s.forage),
    ("collared", |s| 0.4 * s.cool + 0.45 * s.cold + 0.3 * s.craft - 0.4 * s.hot),
    ("parka", |s| 1.1 * s.cold - 0.2 * s.mild),
    ("mantle", |s| s.hot * (0.5 + 0.8 * s.wet) - 0.6 * s.cold),
    ("cloak", |s| 0.45 * s.cool + 0.4 * s.wet * (1.0 - s.hot) + 0.25 * s.cold),
];

const PATTERNS: [(&str, fn(&Setting, f64) -> f64); 9] = [
    ("plain", |_, _| 0.55),
    ("border", |s, _| 0.4 + 0.3 * s.craft),
    ("bands", |_, w| 0.25 + 0.35 * w),
    ("stripes", |_, w| 0.6 * w),
    ("checks", |s, w| 0.9 * w * s.craft * (0.6 + 0.6 * s.herd)),
    ("dots", |_, w| 0.3 + 0.35 * (1.0 - w)),
    ("zigzag", |s, w| 0.1 + 0.7 * w * s.craft),
    ("chevrons", |s, w| 0.6 * w * s.craft),
    ("lozenges", |s, w| 0.8 * w * s.craft * s.craft),
];

const HEADGEAR: [(&str, Fit); 8] = [
    ("none", |s| 0.5 + 0.3 * s.mild - 0.5 * s.cold - 0.3 * s.hot * s.dry),
    ("cap", |s| 0.15 + 0.6 * s.cool),
    ("brimmed hat", |s| 0.05 + 0.8 * s.till * s.hot.max(s.wet)),
    ("headcloth", |s| 0.2 * s.hot + 0.9 * s.hot * s.dry),
    ("wound cloth", |s| 0.55 * s.hot + 0.3 * s.dry + 0.1 * s.craft),
    ("hood", |s| 0.6 * s.cold + 0.6 * s.wet * s.cool),
    ("fur hat", |s| 0.9 * s.cold + 0.1 * s.cool),
    ("headband", |s| 0.3 + 0.2 * s.forage + 0.2 * s.mild),
];
const FINE_HEADGEAR: [(&str, Fit); 7] = [
    ("none", |_| 0.45),
    ("circlet", |s| 0.2 + 0.7 * s.metal),
    ("tall hat", |s| 0.15 + 0.45 * s.craft + 0.2 * s.cool),
    ("plumes", |s| 0.1 + 0.6 * s.forest),
    ("headcloth", |s| 0.1 + 0.8 * s.hot * s.dry),
    ("wound cloth", |s| 0.1 + 0.6 * s.hot),
    ("fur hat", |s| 0.85 * s.cold),
];
const WHO: [&str; 3] = ["all", "women", "men"];
const WHO_WEIGHTS: [f64; 3] = [0.6, 0.25, 0.15];

/// (name, how hot lands lean, whom it suits: b, f or m)
const HAIR: [(&str, f64, char); 14] = [("cropped", 0.0, 'b'), ("short", 0.0, 'm'), ("swept", -0.1, 'm'),
    ("shaved", 0.3, 'm'), ("long", -0.2, 'f'), ("bob", 0.0, 'f'), ("braids", 0.0, 'f'), ("bun", 0.0, 'f'),
    ("topknot", 0.1, 'b'), ("round", 0.1, 'b'), ("locs", 0.1, 'b'), ("tail", 0.0, 'b'), ("cornrows", 0.1, 'b'),
    ("parted", 0.0, 'b')];
const BEARDS: [(&str, Fit); 4] = [
    ("full", |s| 0.45 + 0.2 * s.cold),
    ("trimmed", |s| 0.4 + 0.2 * s.craft),
    ("shaven", |s| 0.1 + 0.6 * s.blade),
    ("free", |_| 0.4),
];
const ORNAMENTS: [(&str, Fit); 5] = [
    ("none", |_| 0.45),
    ("earrings", |_| 0.45),
    ("beads", |s| 0.35 + 0.3 * s.coast),
    ("neck ring", |s| 0.1 + 0.6 * s.metal),
    ("hair ornaments", |_| 0.35),
];
const METAL_NAMES: [&str; 6] = ["gold", "silver", "bronze", "copper", "iron", "bone"];
const METAL_RANK: [(&str, f64); 6] =
    [("gold", 1.0), ("silver", 0.9), ("bronze", 0.75), ("copper", 0.6), ("iron", 0.45), ("bone", 0.3)];
/// fastenings and the cuts they go with
const FASTENINGS: [(&str, &[&str]); 6] = [
    ("pin", &["wrap", "cloak", "tunic", "poncho", "mantle"]),
    ("sash", &["robe", "crossed", "wrap", "tunic"]),
    ("toggles", &["parka", "collared", "laced", "cloak", "crossed"]),
    ("laces", &["laced", "tunic", "collared"]),
    ("belt", &["tunic", "robe", "poncho", "parka", "laced"]),
    ("knot", &["wrap", "mantle", "poncho"]),
];
const PAINT: [(&str, Fit); 6] = [
    ("none", |_| 1.0),
    ("cheek bars", |s| 0.12 + 0.25 * s.hot + 0.15 * s.forage - 0.1 * s.cold),
    ("dotted cheeks", |s| 0.1 + 0.2 * s.hot + 0.15 * s.forage),
    ("lined eyes", |s| 0.1 + 0.45 * s.hot * s.dry),
    ("ochre cheeks", |s| 0.12 + 0.2 * s.dry + 0.1 * s.forage),
    ("brow dots", |s| 0.08 + 0.15 * s.mild + 0.1 * s.hot),
];
const PAINT_WHO: [&str; 4] = ["all", "notables", "women", "men"];
const PAINT_WHO_WEIGHTS: [f64; 4] = [0.35, 0.35, 0.15, 0.15];
const FINE_CUTS: [(&str, Fit); 6] = [
    ("robe", |s| 0.5 + 0.3 * s.hot + 0.2 * s.wealth),
    ("cloak", |s| 0.4 + 0.4 * s.cool + 0.3 * s.wet),
    ("collared", |s| 0.3 + 0.4 * s.cool + 0.3 * s.cold),
    ("crossed", |s| 0.35 + 0.3 * s.mild + 0.2 * s.craft),
    ("mantle", |s| 0.6 * s.hot * s.wet + 0.1),
    ("parka", |s| 0.9 * s.cold),
];

fn dye_grows(name: &str, s: &Setting) -> f64 {
    match name {
        "undyed" => 1.0,
        "ochre" => 0.55 + 0.35 * s.dry,
        "bark brown" => s.forest,
        "root red" => s.farm * (1.0 - s.cold) * (0.4 + 0.6 * s.mild.max(s.hot)),
        "leaf blue" => s.farm * s.cool.max(s.mild) * (1.0 - s.hot),
        "deep blue" => s.farm * s.hot * (0.4 + 0.6 * s.wet),
        "weed yellow" => 0.8 * s.cool.max(s.mild) * (1.0 - 0.5 * s.dry),
        "lichen violet" => (0.6 * s.cold + 0.5 * s.coast) * (1.0 - s.hot),
        "gall black" => s.iron * (s.forest + 0.3).min(1.0),
        "sea purple" => s.coast * s.mild.max(s.hot),
        "insect crimson" => s.hot * (1.0 - 0.7 * s.wet),
        "flower saffron" => s.farm * s.mild.max(s.hot) * s.dry,
        _ => 0.0,
    }
}

fn climate_word(s: &Setting) -> &'static str {
    if s.cold > 0.5 {
        "cold"
    } else if s.hot > 0.5 {
        if s.dry > 0.4 { "hot, dry" } else if s.wet > 0.3 { "hot, wet" } else { "hot" }
    } else if s.cool > s.mild.max(0.3) {
        "cool"
    } else {
        "mild"
    }
}

/// The options of a choice of dress.
fn options(slot_name: &str) -> Vec<&'static str> {
    let names = |t: &[(&'static str, Fit)]| t.iter().map(|x| x.0).collect::<Vec<_>>();
    match slot_name {
        "material" => MATERIALS.iter().map(|x| x.0).collect(),
        "cut" => CUTS.iter().map(|x| x.0).collect(),
        "pattern" | "fine_pattern" => PATTERNS.iter().map(|x| x.0).collect(),
        "colour" | "second" | "accent" | "fine_colour" | "fine_second" => DYES.iter().map(|x| x.0).collect(),
        "head" => names(&HEADGEAR),
        "head_who" => WHO.to_vec(),
        "hair_f" | "hair_m" => HAIR.iter().map(|x| x.0).collect(),
        "beard" => names(&BEARDS),
        "ornament" => names(&ORNAMENTS),
        "metal" | "fine_metal" => METAL_NAMES.to_vec(),
        "fastening" => FASTENINGS.iter().map(|x| x.0).collect(),
        "paint" => names(&PAINT),
        "paint_who" => PAINT_WHO.to_vec(),
        "fine_cut" => names(&FINE_CUTS),
        "fine_head" => names(&FINE_HEADGEAR),
        "dwelling" => crate::scenario::STYLES.to_vec(),
        _ => unreachable!("{slot_name}"),
    }
}

fn dye(name: &str) -> &'static (&'static str, &'static str, bool) {
    DYES.iter().find(|d| d.0 == name).expect("a dye")
}

/// A tincture's colour: the dyes, gold and silver.
fn tincture(name: &str) -> &'static str {
    match name {
        "gold" => "#d9a92e",
        "silver" => "#eeeae0",
        "white" => "#efe9dc",
        other => dye(other).1,
    }
}

/// A dye's colour, if there is a dye of the name.
pub fn dye_colour(name: &str) -> Option<&'static str> {
    DYES.iter().find(|d| d.0 == name).map(|d| d.1)
}

static NULL: Value = Value::Null;

/// The record of an id, or null for one that names nothing, so a short or odd record is passed by.
fn at(records: &[Value], id: i64) -> &Value {
    usize::try_from(id).ok().and_then(|k| records.get(k)).unwrap_or(&NULL)
}

fn luminance(colour: &str) -> f64 {
    let channel = |i: usize| i64::from_str_radix(&colour[i..i + 2], 16).unwrap_or(0) as f64 / 255.0;
    0.299 * channel(1) + 0.587 * channel(3) + 0.114 * channel(5)
}

fn light(tint: &str) -> bool {
    luminance(tincture(tint)) >= LIGHT_FROM
}

const MEANING_CHARGE: &[(&str, &str)] = &[("fire", "flame"), ("warm", "flame"), ("smoke", "flame"), ("burn", "flame"),
    ("ash", "burning peak"), ("stone", "standing stone"), ("wind", "gusts"), ("sun", "sun"), ("day", "sun"),
    ("dry", "sun"), ("moon", "full moon"), ("star", "stars"), ("sky", "stars"), ("night", "stars"), ("horn", "horn"),
    ("bird", "bird"), ("feather", "bird"), ("dog", "hound"), ("snake", "snake"), ("fish", "fish"), ("tree", "tree"),
    ("forest", "tree"), ("flower", "flower"), ("bone", "bone"), ("blood", "drop"), ("heart", "heart"),
    ("hand", "hand"), ("eye", "eye"), ("river", "river"), ("water", "river"), ("mountain", "peaks"), ("salt", "salt"),
    ("ice", "snow crystal"), ("snow", "snow crystal"), ("cold", "snow crystal"), ("rain", "rain"), ("cloud", "cloud"),
    ("seed", "sheaf"), ("sharp", "spearhead"), ("heavy", "hammer"), ("far", "arrow"), ("round", "ring"),
    ("home", "tower"), ("sea", "waves"), ("earth", "furrows"), ("island", "island")];
const NOUN_DIVISION: [(&str, &str); 7] = [("valley", "chevron"), ("hill", "mount"), ("field", "furrows"),
    ("earth", "furrows"), ("sea", "waves"), ("shore", "waves"), ("island", "waves")];
const COLOUR_WORDS: [(&str, &str); 5] = [("red", "root red"), ("white", "white"), ("black", "gall black"),
    ("green", "leaf green"), ("yellow", "weed yellow")];
const LAND_CHARGES: [(&str, &str); 10] = [("volcano", "burning peak"), ("mountain", "peaks"), ("coast", "waves"),
    ("river", "river"), ("marsh", "reeds"), ("forest", "tree"), ("snow", "snow crystal"), ("dry", "sun"),
    ("herding", "horn"), ("plain", "sheaf")];
const FAITH_COLOURS: [(&str, &str, &str); 16] = [("flame", "root red", "gold"), ("burning peak", "gall black", "flower saffron"),
    ("full moon", "deep blue", "silver"), ("stars", "deep blue", "gold"), ("snow crystal", "leaf blue", "white"),
    ("drop", "silver", "root red"), ("bone", "gall black", "white"), ("rain", "leaf blue", "white"),
    ("cloud", "leaf blue", "white"), ("river", "leaf blue", "silver"), ("sun", "flower saffron", "root red"),
    ("waves", "deep blue", "silver"), ("gusts", "white", "leaf blue"), ("furrows", "bark brown", "gold"),
    ("tree", "leaf green", "gold"), ("peaks", "bark brown", "white")];
const SIGN_FIELDS: [&str; 8] =
    ["deep blue", "gall black", "root red", "leaf green", "white", "bark brown", "weed yellow", "lichen violet"];

fn meaning_charge(word: &str) -> Option<&'static str> {
    MEANING_CHARGE.iter().find(|x| x.0 == word).map(|x| x.1)
}

fn noun_division(word: &str) -> Option<&'static str> {
    NOUN_DIVISION.iter().find(|x| x.0 == word).map(|x| x.1)
}

/// What a people's land and means offer, each 0 to 1.
#[derive(Clone, Debug, Default)]
pub struct Setting {
    pub cold: f64,
    pub cool: f64,
    pub mild: f64,
    pub hot: f64,
    pub dry: f64,
    pub wet: f64,
    pub coast: f64,
    pub high: f64,
    pub forest: f64,
    pub farm: f64,
    pub herd: f64,
    pub till: f64,
    pub forage: f64,
    pub tech: f64,
    pub wealth: f64,
    pub towns: f64,
    pub rules: f64,
    pub craft: f64,
    pub metals: [f64; 5],
    /// the share of the speakers who are of each style of home (`scenario::STYLES`)
    pub folk: [f64; 6],
    // derived
    iron: f64,
    local: Vec<(&'static str, f64)>,
    dyes: HashMap<&'static str, f64>,
    have: HashMap<&'static str, f64>,
    metal: f64,
    blade: f64,
}

impl Setting {
    fn feature(&mut self, k: usize, v: f64) {
        match k {
            0 => self.cold = v,
            1 => self.cool = v,
            2 => self.mild = v,
            3 => self.hot = v,
            4 => self.dry = v,
            5 => self.wet = v,
            6 => self.coast = v,
            7 => self.high = v,
            _ => self.forest = v,
        }
    }

    /// Dyes and metals a people can have, at hand or (`traded`) by trade.
    fn derive(&mut self, traded: &HashMap<&'static str, f64>) {
        self.iron = self.metals[0];
        let clip = |x: f64| x.clamp(0.0, 1.0);
        let mut local: Vec<(&'static str, f64)> = Vec::new();
        for d in DYES.iter().filter(|d| d.0 != "leaf green") {
            local.push((d.0, clip(dye_grows(d.0, self))));
        }
        let get = |local: &Vec<(&str, f64)>, n: &str| local.iter().find(|x| x.0 == n).map_or(0.0, |x| x.1);
        let green = get(&local, "leaf blue").max(get(&local, "deep blue")).min(get(&local, "weed yellow"))
            * (0.4 + 0.6 * self.craft);
        local.push(("leaf green", green));
        self.dyes = local.iter().map(|&(k, v)| (k, v.max(0.6 * traded.get(k).copied().unwrap_or(0.0)))).collect();
        self.local = local;
        let mut metals: HashMap<&'static str, f64> = HashMap::new();
        for (k, name) in METALS.iter().enumerate() {
            metals.insert(name, self.metals[k].max(0.6 * traded.get(name).copied().unwrap_or(0.0)));
        }
        metals.insert("bronze", metals["copper"].min(metals["tin"]));
        metals.insert("bone", 1.0);
        self.metal = metals["copper"].max(metals["gold"]).max(metals["silver"]);
        self.blade = metals["iron"].max(metals["bronze"]);
        self.have = metals;
    }
}

type Wear = [Option<&'static str>; N];

#[derive(Clone, Debug, PartialEq)]
pub struct Change {
    pub year: i64,
    pub slot: &'static str,
    pub old: &'static str,
    pub new: &'static str,
    pub how: String,
    pub source: Value,
}

/// The living places the dress reads: (its number, row, species, size, trade flow).
pub struct Place {
    pub id: usize,
    pub row: usize,
    pub species: usize,
    pub size: f64,
    pub trade: f64,
}

/// The languages, as the tongues keep them.
pub struct Speech<'a> {
    /// the language of each community (-1: dead)
    pub lang_of: &'a [i64],
    pub parent: &'a [i64],
    pub died: &'a [i64],
    /// the first language each descends from
    pub family: &'a [usize],
}

/// What a step reads of the rest of the history.
pub struct Context<'a> {
    pub year: i64,
    pub speech: Speech<'a>,
    pub rows: usize,
    /// (species, rows)
    pub pop: &'a [f64],
    pub farming: &'a [f64],
    pub tech: &'a [u8],
    pub comm: &'a [i32],
    pub places: &'a [Place],
    /// the row of every settlement ever, by number
    pub town_rows: &'a [usize],
    pub town_species: &'a [usize],
    /// the style of home of each species, as an index into `scenario::STYLES`
    pub styles: &'a [usize],
    /// the realm holding each settlement (-1: none)
    pub owner: &'a [i64],
    pub realms: &'a [Value],
    pub rulers: &'a [Value],
    pub faiths: &'a [Value],
    pub log: &'a [Value],
    /// along the routes, as `Trade::contacts` gives them (None: no trade)
    pub trade: Option<&'a [(i32, i32, f64)]>,
}

pub struct Culture {
    seed: i64,
    kingdoms: bool,
    world: World,
    /// per row, K features (f32 as numpy keeps them)
    rows: Vec<f32>,
    pasture: Vec<f64>,
    reach: Vec<Vec<bool>>,
    pub wear: Vec<Wear>,
    pub born: Vec<(i64, i64)>,
    pub changes: Vec<Vec<Change>>,
    pub land: Vec<&'static str>,
    pub arms: BTreeMap<i64, Vec<Value>>,
    pub signs: BTreeMap<i64, Value>,
    pub empires: BTreeSet<i64>,
    pub read: usize,
}

fn ids(v: &Value) -> Vec<i64> {
    v.as_array().into_iter().flatten().filter_map(Value::as_i64).collect()
}

fn text<'a>(v: &'a Value, key: &str) -> &'a str {
    v[key].as_str().unwrap_or("")
}

impl Culture {
    pub fn new(world: &World, bundle: &crate::bundle::Bundle, seed: i64, kingdoms: bool) -> Self {
        let mut c = Culture {
            seed, kingdoms, world: world.clone(), rows: Vec::new(), pasture: Vec::new(), reach: Vec::new(), wear: Vec::new(),
            born: Vec::new(), changes: Vec::new(), land: Vec::new(), arms: BTreeMap::new(), signs: BTreeMap::new(),
            empires: BTreeSet::new(), read: 0,
        };
        c.reland(world, bundle);
        c
    }

    /// The land as it is now (a sundering changes coasts): what each row offers, and the deposits in reach.
    pub fn reland(&mut self, world: &World, bundle: &crate::bundle::Bundle) {
        self.world = world.clone();
        let n = world.size;
        let clip = |x: f64| x.clamp(0.0, 1.0);
        self.rows = vec![0.0; ROW_FEATURES.len() * n];
        for i in 0..n {
            let (t, r) = (world.temp_year[i], world.rain_year[i]);
            let f = [clip((5.0 - t) / 10.0), clip(1.0 - (t - 6.0).abs() / 8.0), clip(1.0 - (t - 15.0).abs() / 7.0),
                clip((t - 19.0) / 7.0), clip((700.0 - r) / 500.0), clip((r - 900.0) / 1100.0),
                f64::from(u8::from(world.coast[i])), f64::from(u8::from(world.elevation_m[i] > 1500.0)),
                clip((r - 450.0) / 800.0) * clip((t + 3.0) / 10.0) * f64::from(u8::from(!world.ice[i]))];
            for (k, v) in f.iter().enumerate() {
                self.rows[k * n + i] = *v as f32;
            }
        }
        self.pasture = world.pasture.iter().map(|&p| clip(p)).collect();
        let legend: Vec<String> = if bundle.has("resource") {
            bundle.legend("resource").iter().map(|s| s.to_lowercase()).collect()
        } else {
            Vec::new()
        };
        self.reach = vec![vec![false; n]; METALS.len()];
        for (k, metal) in METALS.iter().enumerate() {
            let Some(at) = legend.iter().position(|l| l == metal) else { continue };
            let raw = bundle.f32s("resource");
            let mut near: Vec<bool> = world.cells.iter().map(|&c| raw[at * bundle.cells + c as usize] >= AT_HAND).collect();
            for _ in 0..REACH_RINGS {
                let before = near.clone();
                for row in 0..n {
                    if world.edges_from(row).iter().any(|e| !e.sea && before[e.dst as usize]) {
                        near[row] = true;
                    }
                }
            }
            for row in 0..n {
                self.reach[k][row] = near[row] && !world.drowned[row];
            }
        }
    }

    fn row_feature(&self, k: usize, row: usize) -> f64 {
        f64::from(self.rows[k * self.world.size + row])
    }

    // ── each year ──
    /// One year: the dress changes every EVERY years, and the annals are read for emblems.
    pub fn step(&mut self, cx: &Context) {
        let mut settings = None;
        if cx.year % EVERY == 0 {
            settings = Some(self.settings(cx));
        }
        self.register(cx, settings.as_ref().map(|s| &s.0));
        if let Some((settings, standing)) = settings {
            self.change(cx, settings, standing);
        }
        if self.kingdoms {
            self.symbols(cx);
        }
    }

    /// Every language born since last asked takes its parent's dress, partly made anew; one with none, its own.
    fn register(&mut self, cx: &Context, settings: Option<&BTreeMap<usize, Setting>>) {
        let t = &cx.speech;
        let n = t.parent.len();
        if n <= self.wear.len() {
            return;
        }
        let computed;
        let settings = match settings {
            Some(s) => s,
            None => {
                computed = self.settings(cx).0;
                &computed
            }
        };
        for lid in self.wear.len()..n {
            let parent = t.parent[lid];
            let s = settings.get(&lid).cloned().unwrap_or_else(|| self.fallback());
            let family = t.family[lid];
            self.changes.push(Vec::new());
            self.born.push((cx.year, parent));
            self.land.push(climate_word(&s));
            let mut wear: Wear = [None; N];
            if let Some(p) = usize::try_from(parent).ok().filter(|&p| p < self.wear.len()) {
                wear = self.wear[p];
                let part = Draws::new(self.seed, "culture.part", cx.year, 0);
                let pick = Draws::new(self.seed, "culture.part_pick", cx.year, 0);
                for (k, name) in SLOTS.iter().enumerate() {
                    let id = (lid * 64 + k) as u64;
                    if part.uniform(id) < FOUND_SHIFT {
                        let new = self.pick(k, &s, &wear, pick.uniform(id), family);
                        if Some(new) != wear[k] {
                            self.changes[lid].push(Change { year: cx.year, slot: name, old: wear[k].unwrap_or(""),
                                new, how: "parted".into(), source: json!(parent) });
                            wear[k] = Some(new);
                        }
                    }
                }
            } else {
                let found = Draws::new(self.seed, "culture.found", cx.year, 0);
                for k in 0..N {
                    wear[k] = Some(self.pick(k, &s, &wear, found.uniform((lid * 64 + k) as u64), family));
                }
            }
            self.wear.push(wear);
        }
    }

    /// A mild, middling setting (for a language with no speakers to read).
    fn fallback(&self) -> Setting {
        let mut s = Setting { farm: 0.3, herd: 0.1, till: 0.2, forage: 0.7, craft: 0.3, mild: 1.0, ..Setting::default() };
        s.derive(&HashMap::new());
        s
    }

    // ── what each people has ──
    /// {language: Setting} for every language with speakers now, and {language: standing}.
    fn settings(&self, cx: &Context) -> (BTreeMap<usize, Setting>, BTreeMap<usize, f64>) {
        let lang = cx.speech.lang_of.to_vec();
        let n = cx.speech.parent.len();
        let rows = cx.rows;
        let species = cx.pop.len() / rows;
        let k = ROW_FEATURES.len();
        // sums per language of: features, farm, herd, till, forage, tech, reach (each times the people)
        let width = k + 5 + METALS.len();
        let mut sums = vec![0.0f64; width * n];
        let mut total = vec![0.0f64; n];
        let mut folk = vec![[0.0f64; 6]; n];
        for sp in 0..species {
            for row in 0..rows {
                let pop = cx.pop[sp * rows + row];
                let c = cx.comm[sp * rows + row];
                if c < 0 || pop <= 0.0 {
                    continue;
                }
                let lid = lang[c as usize];
                if lid < 0 {
                    continue;
                }
                let lid = lid as usize;
                let farm = cx.farming[sp * rows + row];
                let pas = self.pasture[row];
                let tech = f64::from(cx.tech[sp * rows + row].count_ones()) / 4.0;
                let base = lid * width;
                for f in 0..k {
                    sums[base + f] += self.row_feature(f, row) * pop;
                }
                sums[base + k] += farm * pop;
                sums[base + k + 1] += farm * pas * pop;
                sums[base + k + 2] += farm * (1.0 - pas) * pop;
                sums[base + k + 3] += (1.0 - farm) * pop;
                sums[base + k + 4] += tech * pop;
                for m in 0..METALS.len() {
                    sums[base + k + 5 + m] += f64::from(u8::from(self.reach[m][row])) * pop;
                }
                total[lid] += pop;
                folk[lid][cx.styles.get(sp).copied().unwrap_or(0).min(5)] += pop;
            }
        }
        // towns: wealth from the flow of trade through them, and how many live in them
        let (mut town_w, mut flow) = (vec![0.0f64; n], vec![0.0f64; n]);
        for p in cx.places {
            let c = cx.comm[p.species * rows + p.row];
            let lid = if c >= 0 { lang[c as usize] } else { -1 };
            if lid >= 0 {
                town_w[lid as usize] += p.size;
                flow[lid as usize] += p.size * p.trade;
            }
        }
        let mut rules = vec![0.0f64; n];
        if self.kingdoms {
            for realm in cx.realms {
                if realm["ended"].is_null() {
                    if let Some(r) = self.ruling(realm, cx, &lang) {
                        rules[r] = 1.0;
                    }
                }
            }
        }
        let (mut out, mut standing) = (BTreeMap::new(), BTreeMap::new());
        for lid in (0..n).filter(|&l| total[l] > 0.0) {
            let m = |f: usize| sums[lid * width + f] / total[lid];
            let wealth = if town_w[lid] > 0.0 { (flow[lid] / town_w[lid] / WEALTH_FLOW).clamp(0.0, 1.0) } else { 0.0 };
            let towns = (town_w[lid] / total[lid] * 3.0).clamp(0.0, 1.0);
            let mut s = Setting { farm: m(k), herd: m(k + 1), till: m(k + 2), forage: m(k + 3), tech: m(k + 4), wealth,
                towns, rules: rules[lid], ..Setting::default() };
            for f in 0..k {
                s.feature(f, m(f));
            }
            for x in 0..METALS.len() {
                s.metals[x] = (m(k + 5 + x) / METAL_SHARE).clamp(0.0, 1.0);
            }
            for i in 0..6 {
                s.folk[i] = folk[lid][i] / total[lid];
            }
            s.craft = (0.15 + 0.35 * s.farm + 0.25 * s.tech + 0.25 * s.wealth + 0.2 * s.towns).clamp(0.0, 1.0);
            s.derive(&HashMap::new());
            standing.insert(lid, 1.0 + 2.0 * s.wealth + 2.0 * s.rules + s.towns);
            out.insert(lid, s);
        }
        (out, standing)
    }

    /// How a people built its homes in `year` (a style of `scenario::STYLES`), none if it did not yet exist.
    pub fn dwelling_at(&self, lid: usize, year: i64) -> Option<&'static str> {
        if self.born.get(lid).is_none_or(|b| b.0 > year) {
            return None;
        }
        let mut v = self.wear.get(lid)?[slot("dwelling")]?;
        for ch in self.changes[lid].iter().rev() {
            if ch.year <= year {
                break;
            }
            if ch.slot == "dwelling" {
                v = ch.old;
            }
        }
        Some(v)
    }

    /// The language spoken at a realm's seat by its ruling species.
    fn ruling(&self, realm: &Value, cx: &Context, lang: &[i64]) -> Option<usize> {
        let row = cx.town_rows[realm["capital"].as_u64()? as usize];
        let species = realm["species"].as_u64()? as usize;
        let c = cx.comm[species * cx.rows + row];
        if c < 0 { None } else { usize::try_from(lang[c as usize]).ok() }
    }

    // ── choosing ──
    fn fit(&self, k: usize, option: &str, s: &Setting, wear: &Wear, apart: bool) -> f64 {
        let name = SLOTS[k];
        let get = |slot_name: &str| wear[slot(slot_name)];
        let find = |table: &[(&str, Fit)], o: &str| table.iter().find(|x| x.0 == o).map_or(0.0, |x| (x.1)(s));
        match name {
            "material" => MATERIALS.iter().find(|x| x.0 == option).map_or(0.0, |x| (x.1)(s)),
            "cut" => {
                let fit = find(&CUTS, option);
                fit * if option == "parka" && !matches!(get("material"), Some("fur" | "hide")) { 0.3 } else { 1.0 }
            }
            "pattern" | "fine_pattern" => {
                let woven_cloth = get("material").and_then(|m| MATERIALS.iter().find(|x| x.0 == m)).is_some_and(|x| x.2);
                let mut woven: f64 = if woven_cloth { 1.0 } else { 0.2 };
                if name == "fine_pattern" {
                    woven = woven.max(s.wealth).max(s.craft * 0.8);
                }
                PATTERNS.iter().find(|x| x.0 == option).map_or(0.0, |x| (x.1)(s, woven))
            }
            _ if COLOURS.contains(&name) => {
                let fine = name.starts_with("fine");
                let mut have = s.dyes[option];
                if dye(option).2 {
                    have *= if fine { 0.3 + s.wealth } else if s.wealth >= RICH { 1.0 } else { 0.05 };
                    have *= if fine { 1.6 } else { 1.0 };
                }
                if apart {
                    let clash: &[&str] = match name {
                        "colour" => &["second", "accent"],
                        "second" => &["colour", "accent"],
                        "accent" => &["colour", "second"],
                        "fine_colour" => &["fine_second"],
                        _ => &["fine_colour"],
                    };
                    if clash.iter().any(|o| get(o) == Some(option)) {
                        return 0.02 * have;
                    }
                    let beside = match name {
                        "second" | "accent" => Some("colour"),
                        "fine_second" => Some("fine_colour"),
                        _ => None,
                    };
                    if let Some(b) = beside.and_then(get) {
                        let gap = (luminance(dye(option).1) - luminance(dye(b).1)).abs();
                        have *= 0.35 + gap * 2.0;
                    }
                }
                have
            }
            "head" => find(&HEADGEAR, option),
            "head_who" => WHO_WEIGHTS[WHO.iter().position(|&w| w == option).unwrap_or(0)],
            "hair_f" | "hair_m" => {
                let sex = if name == "hair_f" { 'f' } else { 'm' };
                let h = HAIR.iter().find(|x| x.0 == option).expect("a hairstyle");
                (0.5 + h.1 * s.hot) * if h.2 == 'b' || h.2 == sex { 1.0 } else { 0.15 }
            }
            "beard" => find(&BEARDS, option),
            "ornament" => find(&ORNAMENTS, option),
            "metal" | "fine_metal" => {
                let have = s.have[option];
                let rank = METAL_RANK.iter().find(|x| x.0 == option).map_or(0.0, |x| x.1);
                have * if name == "fine_metal" { rank * rank * (0.4 + s.wealth) } else { 1.2 - rank }
            }
            "fastening" => {
                let goes = FASTENINGS.iter().find(|x| x.0 == option).is_some_and(|x| get("cut").is_some_and(|c| x.1.contains(&c)));
                if goes { 0.6 } else { 0.03 }
            }
            "paint" => find(&PAINT, option),
            "paint_who" => PAINT_WHO_WEIGHTS[PAINT_WHO.iter().position(|&w| w == option).unwrap_or(0)],
            "fine_cut" => find(&FINE_CUTS, option),
            "fine_head" => find(&FINE_HEADGEAR, option),
            "dwelling" => {
                // how the homes are built: mostly what the people who live there already build (the style of each species among the
                // speakers), a little what the land suits
                let i = crate::scenario::STYLES.iter().position(|&x| x == option).unwrap_or(0);
                let land = match option {
                    "delve" => 0.8 * s.high,
                    "sylvan" => 0.8 * s.forest * (0.5 + 0.5 * s.wet),
                    "tide" => 0.8 * s.coast * (0.4 + 0.6 * s.wet),
                    "desert" => 0.8 * s.hot * s.dry,
                    "steppe" => 0.8 * s.herd * s.dry.max(s.cold),
                    _ => 0.15,
                };
                // (every style stays possible, so one a people takes from its rulers, its trade or its neighbours is kept)
                0.2 + 0.8 * s.folk[i] + 0.5 * land
            }
            _ => unreachable!(),
        }
    }

    /// Whether a choice no longer suits a people.
    fn poor(&self, k: usize, option: &str, s: &Setting, wear: &Wear) -> bool {
        if matches!(SLOTS[k], "metal" | "fine_metal") {
            return s.have[option] < POOR;
        }
        self.fit(k, option, s, wear, false) < POOR
    }

    /// Why a choice suits a people badly: (how, source) — another choice of their dress, or their land.
    fn cause(&self, k: usize, option: &str, s: &Setting, land: &str) -> (String, String) {
        let name = SLOTS[k];
        let dress = |x: &str| ("dress".to_string(), x.to_string());
        if name == "fastening" {
            return dress("cut");
        }
        let pattern_bad = matches!(name, "pattern" | "fine_pattern")
            && PATTERNS.iter().find(|x| x.0 == option).is_some_and(|x| (x.1)(s, 1.0) >= POOR);
        let fur_bad = name == "cut" && option == "parka" && CUTS.iter().find(|x| x.0 == option).is_some_and(|x| (x.1)(s) >= POOR);
        if pattern_bad || fur_bad {
            return dress("material");
        }
        if matches!(name, "hair_f" | "hair_m") {
            let sex = if name == "hair_f" { 'f' } else { 'm' };
            let h = HAIR.iter().find(|x| x.0 == option).expect("a hairstyle");
            if h.2 != 'b' && h.2 != sex {
                return dress(name);
            }
        }
        ("land".into(), land.to_string())
    }

    /// A family's lasting leanings among the options of a choice (keyed: the same for its whole history).
    fn taste(&self, family: usize, k: usize, count: usize) -> Vec<f64> {
        let draws = Draws::new(self.seed, "culture.taste", 0, 0);
        (0..count).map(|i| draws.uniform((family * 4096 + k * 64 + i) as u64)).collect()
    }

    fn pick(&self, k: usize, s: &Setting, wear: &Wear, u: f64, family: usize) -> &'static str {
        let opts = options(SLOTS[k]);
        let taste = self.taste(family, k, opts.len());
        let weight: Vec<f64> = opts
            .iter()
            .zip(&taste)
            .map(|(o, t)| {
                let fit = self.fit(k, o, s, wear, true).max(0.0);
                fit * fit * (1.0 + TASTE * t * t)
            })
            .collect();
        let sum: f64 = weight.iter().sum();
        if sum <= 0.0 {
            return wear[k].unwrap_or(opts[0]);
        }
        let target = u * sum;
        let mut run = 0.0;
        let mut at = opts.len() - 1;
        for (i, w) in weight.iter().enumerate() {
            run += w;
            if run > target {
                at = i;
                break;
            }
        }
        opts[at]
    }

    // ── a step of change ──
    fn change(&mut self, cx: &Context, mut settings: BTreeMap<usize, Setting>, standing: BTreeMap<usize, f64>) {
        let t = &cx.speech;
        let living: Vec<usize> =
            settings.keys().copied().filter(|&l| l < self.wear.len() && t.died[l] < 0).collect();
        let (contact, goods) = self.contacts(cx, &settings);
        for &lid in &living {
            if let Some(g) = goods.get(&lid) {
                let s = settings.get_mut(&lid).unwrap();
                s.derive(g);
            }
            self.land[lid] = climate_word(&settings[&lid]);
        }
        let before: HashMap<usize, Wear> = living.iter().map(|&l| (l, self.wear[l])).collect();
        for &lid in &living {
            let s = &settings[&lid];
            let family = t.family[lid];
            let mut wear = self.wear[lid];
            let mut changed: Vec<usize> = Vec::new();
            let mut donors: Vec<(usize, (f64, &'static str))> =
                contact.get(&lid).map(|m| m.iter().map(|(&d, &v)| (d, v)).collect()).unwrap_or_default();
            donors.sort_by(|a, b| b.1 .0.total_cmp(&a.1 .0).then(a.0.cmp(&b.0)));
            let borrow = Draws::new(self.seed, "culture.borrow", cx.year, 0);
            for (d, (w, how)) in &donors {
                let theirs = before.get(d).copied().unwrap_or(self.wear[*d]);
                let (sd, sl) = (standing.get(d).copied().unwrap_or(1.0), standing.get(&lid).copied().unwrap_or(1.0));
                let chance = BORROW * w * 2.0 * sd / (sd + sl);
                for k in 0..N {
                    let u = borrow.uniform(((lid * 100003 + d) * 32 + k) as u64);
                    if u >= chance {
                        continue;
                    }
                    let name = SLOTS[k];
                    let clashes = |wear: &Wear| match name {
                        "colour" => ["second", "accent"].iter().any(|x| wear[slot(x)] == theirs[k]),
                        "second" => ["colour", "accent"].iter().any(|x| wear[slot(x)] == theirs[k]),
                        "accent" => ["colour", "second"].iter().any(|x| wear[slot(x)] == theirs[k]),
                        "fine_colour" => wear[slot("fine_second")] == theirs[k],
                        "fine_second" => wear[slot("fine_colour")] == theirs[k],
                        _ => false,
                    };
                    if changed.len() >= MOST_BORROWED || changed.contains(&k) || theirs[k] == wear[k] || clashes(&wear) {
                        continue;
                    }
                    let fit = self.fit(k, theirs[k].unwrap_or(""), s, &wear, true);
                    if fit >= POOR && u < chance * fit.min(1.0) {
                        self.changes[lid].push(Change { year: cx.year, slot: name, old: wear[k].unwrap_or(""),
                            new: theirs[k].unwrap_or(""), how: (*how).into(), source: json!(*d) });
                        wear[k] = theirs[k];
                        changed.push(k);
                    }
                }
            }
            let drift = Draws::new(self.seed, "culture.drift", cx.year, 0);
            let pick = Draws::new(self.seed, "culture.pick", cx.year, 0);
            for k in 0..N {
                let u = drift.uniform((lid * 64 + k) as u64);
                if u >= ADAPT.max(DRIFT) || changed.contains(&k) {
                    continue;
                }
                let poor = self.poor(k, wear[k].unwrap_or(""), s, &wear);
                if u < if poor { ADAPT } else { DRIFT } {
                    let new = self.pick(k, s, &wear, pick.uniform((lid * 64 + k) as u64), family);
                    if Some(new) != wear[k] {
                        let (how, source) = if poor {
                            let (how, source) = self.cause(k, wear[k].unwrap_or(""), s, self.land[lid]);
                            (how, json!(source))
                        } else {
                            ("fashion".to_string(), json!(-1))
                        };
                        self.changes[lid].push(Change { year: cx.year, slot: SLOTS[k], old: wear[k].unwrap_or(""), new,
                            how, source });
                        wear[k] = Some(new);
                    }
                }
            }
            self.wear[lid] = wear;
        }
    }
}

impl Culture {
    /// {receiver: {giver: (strength, how)}} between peoples, by trade, rule and shared borders; and {receiver:
    /// {dye or metal: share}} of the goods trade brings it.
    #[allow(clippy::type_complexity)]
    fn contacts(&self, cx: &Context, settings: &BTreeMap<usize, Setting>)
                -> (BTreeMap<usize, BTreeMap<usize, (f64, &'static str)>>, BTreeMap<usize, HashMap<&'static str, f64>>) {
        let lang = cx.speech.lang_of.to_vec();
        let mut pairs: BTreeMap<(usize, usize), [f64; 3]> = BTreeMap::new();
        let mut add = |a: i64, b: i64, value: f64, kind: usize| {
            if a == b || a < 0 || b < 0 || !settings.contains_key(&(a as usize)) || !settings.contains_key(&(b as usize)) {
                return;
            }
            let e = pairs.entry((a as usize, b as usize)).or_insert([0.0; 3]);
            e[kind] = (e[kind] + value).min(1.0);
        };
        if let Some(trade) = cx.trade {
            for &(a, b, w) in trade {
                add(lang[a as usize], lang[b as usize], w, 0);
            }
        }
        if self.kingdoms {
            // rulers to the people of the towns they hold
            let mut seats: HashMap<i64, i64> = HashMap::new();
            for (i, &r) in cx.owner.iter().enumerate().filter(|x| *x.1 >= 0) {
                let seat = *seats.entry(r).or_insert_with(|| {
                    self.ruling(at(&cx.realms, r), cx, &lang).map_or(-1, |x| x as i64)
                });
                let c = cx.comm[cx.town_species[i] * cx.rows + cx.town_rows[i]];
                if c >= 0 {
                    add(seat, lang[c as usize], RULE_TOWN, 1);
                }
            }
        }
        // neighbours: the share of a people's border facing another
        let w = &self.world;
        let species = cx.pop.len() / cx.rows;
        let row_lang: Vec<i64> = (0..w.size)
            .map(|row| {
                let mut top = 0;
                for s in 1..species {
                    if cx.pop[s * cx.rows + row] > cx.pop[top * cx.rows + row] {
                        top = s;
                    }
                }
                let c = cx.comm[top * cx.rows + row];
                if c >= 0 && cx.pop[top * cx.rows + row] > 0.0 { lang[c as usize] } else { -1 }
            })
            .collect();
        let n = row_lang.iter().max().map_or(0, |&m| (m + 1).max(0)) as usize;
        let mut total = vec![0i64; n];
        let mut between: BTreeMap<(usize, usize), i64> = BTreeMap::new();
        for e in w.edges.iter().filter(|e| !e.sea) {
            let (a, b) = (row_lang[e.src as usize], row_lang[e.dst as usize]);
            if a >= 0 && b >= 0 {
                total[b as usize] += 1;
                if a != b {
                    *between.entry((a as usize, b as usize)).or_insert(0) += 1;
                }
            }
        }
        for (&(x, y), &count) in &between {
            add(x as i64, y as i64, count as f64 / (total[y] as f64 * NEAR_SHARE).max(1.0), 2);
        }
        let (mut contact, mut goods): (BTreeMap<usize, BTreeMap<usize, (f64, &'static str)>>, BTreeMap<usize, HashMap<&'static str, f64>>) =
            (BTreeMap::new(), BTreeMap::new());
        for (&(a, b), &[t, r, nb]) in &pairs {
            let strength = (TRADE_W * t + RULE_W * r + NEAR_W * nb).min(1.0);
            let parts = [TRADE_W * t, RULE_W * r, NEAR_W * nb];
            let mut best = 0;
            for k in 1..3 {
                if parts[k] > parts[best] {
                    best = k;
                }
            }
            contact.entry(b).or_default().insert(a, (strength, ["trade", "rule", "neighbours"][best]));
            if t >= TRADE_GOODS {
                let give = &settings[&a];
                let got = goods.entry(b).or_default();
                let share = (t / (2.0 * TRADE_GOODS)).min(1.0);
                let metals: Vec<(&'static str, f64)> = METALS.iter().enumerate().map(|(k, m)| (*m, give.metals[k])).collect();
                for (k, v) in give.local.iter().copied().chain(metals) {
                    let e = got.entry(k).or_insert(0.0);
                    *e = e.max(v * share);
                }
            }
        }
        (contact, goods)
    }

    // ── symbols ──
    /// Read the annals written since last time; make and change emblems and signs as they record.
    fn symbols(&mut self, cx: &Context) {
        while self.read < cx.log.len() {
            let a = &cx.log[self.read];
            self.read += 1;
            match text(a, "kind") {
                "realm_founded" => self.found_arms(cx, a),
                "crowned" if text(&a["figures"], "how") == "usurper" => self.new_house(cx, a),
                "converted" => self.converted(cx, a),
                "realm_fell" if text(&a["figures"], "how") == "conquered" => self.conquered(cx, a),
                "faith_founded" | "faith_split" => self.found_sign(cx, a),
                _ => {}
            }
        }
        if cx.year % REALM_TURN != 0 {
            return; // (titles change only on the realms' turns)
        }
        for realm in cx.realms {
            let Some(r) = realm["id"].as_i64() else { continue };
            if self.empires.contains(&r) || !self.arms.contains_key(&r)
                || realm["ended"].as_i64().is_some_and(|e| e < cx.year) {
                continue;
            }
            for entry in realm["titles"].as_array().into_iter().flatten() {
                let when = entry[0].as_i64().unwrap_or(0);
                if entry[1].as_str() == Some("empire") && when <= cx.year {
                    self.empires.insert(r);
                    let mut arms = self.arms[&r].last().unwrap()["arms"].clone();
                    arms["border"] = json!("gold");
                    self.version(r, when, arms, json!([["empire"]]));
                    break;
                }
            }
        }
    }

    fn version(&mut self, r: i64, year: i64, mut arms: Value, facts: Value) {
        if !arms["field2"].is_null() && arms["field2"] == arms["field"] {
            let (field, tint) = (text(&arms, "field").to_string(), text(&arms["charge"], "tint").to_string());
            arms["field2"] = json!(beside(&field, &tint, &[]));
        }
        if text(&arms["charge"], "kind") == "sun" && RED.contains(&text(&arms["charge"], "tint"))
            && PALE.contains(&text(&arms, "field")) {
            arms["charge"]["tint"] = json!("deep blue");
        }
        self.arms.entry(r).or_default().push(json!({"year": year, "arms": arms, "facts": facts}));
    }

    /// Tinctures of a people's finest cloth and of its everyday cloth, finest first, each once.
    fn palette(&self, lid: i64) -> Vec<String> {
        let Some(wear) = usize::try_from(lid).ok().and_then(|l| self.wear.get(l)) else {
            return vec!["root red".into(), "deep blue".into(), "weed yellow".into()];
        };
        let mut out: Vec<String> = Vec::new();
        for name in ["fine_colour", "fine_second", "colour", "second", "accent"] {
            let w = wear[slot(name)].unwrap_or("");
            let tint = if w == "undyed" { "white" } else { w };
            if !out.iter().any(|x| x == tint) {
                out.push(tint.to_string());
            }
        }
        out
    }

    fn zeal(&self, cx: &Context, realm: &Value, founder: Option<&Value>, arms: &mut Value, facts: &mut Vec<Value>) {
        let faith = realm["faith"].as_i64().unwrap_or(-1);
        if let (Some(f), true) = (founder, faith >= 0) {
            if let Some(sign) = self.signs.get(&faith) {
                if f["traits"]["zeal"].as_f64().unwrap_or(0.0) >= ZEAL_SIGN {
                    let mut chief = sign["sign"].clone();
                    chief["faith"] = json!(faith);
                    arms["chief"] = chief;
                    facts.push(json!(["faith", faith, f["id"]]));
                }
            }
        }
        let _ = cx;
    }

    /// What the land is like at a row, in the words of LAND_CHARGES.
    fn features(&self, row: usize) -> Vec<&'static str> {
        let w = &self.world;
        let mut out = Vec::new();
        if w.volcano[row] >= 0.5 {
            out.push("volcano");
        }
        if w.elevation_m[row] >= 1800.0 || w.slope[row] >= 40.0 {
            out.push("mountain");
        }
        if w.coast[row] {
            out.push("coast");
        }
        if w.river_q[row] >= 200.0 {
            out.push("river");
        }
        if w.wetland[row] >= 0.4 {
            out.push("marsh");
        }
        if self.row_feature(8, row) >= 0.5 {
            out.push("forest");
        }
        if w.temp_year[row] <= -2.0 {
            out.push("snow");
        }
        if w.rain_year[row] <= 300.0 {
            out.push("dry");
        }
        if self.pasture[row] >= 0.5 {
            out.push("herding");
        }
        out.push("plain");
        out
    }

    fn found_arms(&mut self, cx: &Context, a: &Value) {
        let Some(&r) = ids(&a["realms"]).first() else { return };
        let realm = at(&cx.realms, r);
        let year = a["year"].as_i64().unwrap_or(0);
        let how = a["figures"]["how"].as_str().unwrap_or("rose");
        let parent = realm["parent"].as_i64();
        let u = |i: usize| Draws::new(self.seed, "culture.arms", year, 0).uniform((r as usize * 16 + i) as u64);
        let lang_id = realm["lang_id"].as_i64().unwrap_or(-1);
        let palette = self.palette(lang_id);
        let meaning = realm["meaning"].as_str().unwrap_or("");
        let (head, noun) = match meaning.split_once(' ') {
            Some((h, n)) => (h, n),
            None => (meaning, ""),
        };
        let founder = ids(&realm["rulers"]).first().map(|&f| at(&cx.rulers, f));
        let capital = realm["first_capital"].as_u64().unwrap_or(0) as usize;
        let mut facts: Vec<Value> = Vec::new();
        if let (Some(p), true) = (parent, matches!(how, "civil war" | "fall")) {
            if self.arms.contains_key(&p) {
                let mut arms = self.arms[&p].last().unwrap()["arms"].clone();
                arms["quarter"] = Value::Null;
                if how == "civil war" {
                    let (field, tint) = (arms["field"].clone(), arms["charge"]["tint"].clone());
                    arms["field"] = tint.clone();
                    arms["charge"]["tint"] = field.clone();
                    let border = palette.iter().find(|t| Some(t.as_str()) != tint.as_str() && Some(t.as_str()) != field.as_str());
                    arms["border"] = json!(border.cloned().unwrap_or_else(|| "silver".into()));
                    facts.push(json!(["split", p]));
                } else {
                    let field = palette[0].clone();
                    arms["field"] = json!(field);
                    arms["charge"]["tint"] = json!(self.contrast(&field, &palette[1..], u(0)));
                    arms["mark"] = json!("label");
                    arms["border"] = Value::Null;
                    arms["chief"] = Value::Null;
                    facts.push(json!(["heir", p]));
                    facts.push(json!(["cloth", lang_id]));
                    self.zeal(cx, realm, founder, &mut arms, &mut facts);
                }
                if !arms["field2"].is_null() && PARTED.contains(&text(&arms, "division")) {
                    let (field, tint) = (text(&arms, "field").to_string(), text(&arms["charge"], "tint").to_string());
                    arms["field2"] = json!(beside(&field, &tint, &palette));
                }
                self.version(r, year, arms, json!(facts));
                return;
            }
        }
        // the field: a colour named in its name, else its people's finest cloth
        let field = match COLOUR_WORDS.iter().find(|x| x.0 == head) {
            Some(x) => {
                facts.push(json!(["name", head, "colour"]));
                x.1.to_string()
            }
            None => {
                facts.push(json!(["cloth", lang_id]));
                let u5 = u(5);
                palette[if u5 < 0.5 || palette.len() < 3 { 0 } else if u5 < 0.8 { 1 } else { 2 }].clone()
            }
        };
        // the charge: the rising that made it, a word of its name, its founder's name, or the land of its seat
        let mut choices: Vec<(f64, String, Value)> = Vec::new();
        if let (true, Some(p)) = (how == "rising", parent) {
            choices.push((9.0, "broken chain".into(), json!(["rising", p])));
        }
        for word in [head, noun] {
            if let Some(c) = meaning_charge(word).filter(|_| noun_division(word).is_none()) {
                choices.push((3.0, c.into(), json!(["name", word, "charge"])));
            }
        }
        if let Some(f) = founder {
            for word in f["meaning"].as_str().unwrap_or("").split_whitespace() {
                if let Some(c) = meaning_charge(word) {
                    choices.push((2.0, c.into(), json!(["founder", f["id"], word])));
                    break;
                }
            }
        }
        let features = self.features(cx.town_rows[capital]);
        for (feature, charge) in LAND_CHARGES {
            if features.contains(&feature) {
                choices.push((2.0, charge.into(), json!(["land", feature, capital, "charge"])));
                break;
            }
        }
        if choices.is_empty() {
            choices.push((1.0, "tower".into(), json!(["seat", capital])));
        }
        let total: f64 = choices.iter().map(|c| c.0).sum();
        let target = u(1) * total;
        let (mut run, mut at) = (0.0, choices.len() - 1);
        for (i, c) in choices.iter().enumerate() {
            run += c.0;
            if run > target {
                at = i;
                break;
            }
        }
        if choices[0].1 == "broken chain" {
            at = 0;
        }
        let pick = choices[at].clone();
        let tint = self.contrast(&field, &palette, u(2));
        facts.push(pick.2.clone());
        // how the field is parted: by its name, by the land at its seat, or as its makers chose
        let mut division = "plain".to_string();
        if noun_division(noun).is_some() && u(6) < NAME_DIVISION {
            division = noun_division(noun).unwrap().to_string();
            facts.push(json!(["name", noun, "division"]));
        } else if u(3) < LAND_DIVISION && pick.2[0] != "land" {
            for (feature, kind) in [("coast", "waves"), ("mountain", "mount"), ("herding", "furrows")] {
                if features.contains(&feature) {
                    division = kind.to_string();
                    facts.push(json!(["land", feature, capital, "division"]));
                    break;
                }
            }
        }
        if division == "plain" {
            division = ["plain", "plain", "per pale", "per fess", "per bend", "chevron"][(u(4) * 6.0) as usize].to_string();
        }
        let mut field2 = Value::Null;
        if PARTED.contains(&division.as_str()) {
            field2 = json!(beside(&field, &tint, &palette));
        } else if matches!(division.as_str(), "mount" | "furrows" | "waves") {
            let second = match division.as_str() {
                "mount" => "leaf green",
                "furrows" => "bark brown",
                _ => "deep blue",
            };
            field2 = json!(if second == field { if !light(&field) { "silver" } else { "gall black" } } else { second });
        }
        let mut arms = json!({"field": field, "division": division, "field2": field2,
            "charge": {"kind": pick.1, "tint": tint, "count": 1}, "chief": null, "quarter": null, "border": null,
            "mark": null});
        self.zeal(cx, realm, founder, &mut arms, &mut facts);
        self.version(r, year, arms, json!(facts));
    }

    /// A colour for a charge that stands out on the field.
    fn contrast(&self, field: &str, palette: &[String], u: f64) -> String {
        let want = !light(field);
        let mut fits: Vec<String> = palette.iter().filter(|t| light(t) == want && *t != field).take(2).cloned().collect();
        let k = (u * 2.0) as usize % 2;
        fits.push(if want { ["gold", "silver"][k] } else { ["gall black", "deep blue"][k] }.to_string());
        fits[((u * fits.len() as f64) as usize).min(fits.len() - 1)].clone()
    }

    /// A usurper keeps the realm's emblem, and bears it in a colour of the new house.
    fn new_house(&mut self, cx: &Context, a: &Value) {
        let Some(&r) = ids(&a["realms"]).first() else { return };
        if !self.arms.contains_key(&r) {
            return;
        }
        let mut arms = self.arms[&r].last().unwrap()["arms"].clone();
        let (field, old) = (text(&arms, "field").to_string(), text(&arms["charge"], "tint").to_string());
        let mut palette = self.palette(at(&cx.realms, r)["lang_id"].as_i64().unwrap_or(-1));
        palette.extend(["gold", "silver", "gall black", "deep blue"].map(String::from));
        let field2 = arms["field2"].as_str().map(str::to_string);
        let sun = text(&arms["charge"], "kind") == "sun";
        let mut fits: Vec<String> = Vec::new();
        for t in &palette {
            let taken = *t == field || *t == old || field2.as_deref() == Some(t.as_str());
            if light(t) != light(&field) && !taken && !(sun && RED.contains(&t.as_str()) && PALE.contains(&field.as_str()))
                && !fits.contains(t) {
                fits.push(t.clone());
            }
        }
        if fits.is_empty() {
            return;
        }
        let Some(&ruler) = ids(&a["rulers"]).first() else { return };
        let u = Draws::new(self.seed, "culture.house", a["year"].as_i64().unwrap_or(0), 0).uniform(ruler as u64);
        arms["charge"]["tint"] = json!(fits[((u * fits.len().min(3) as f64) as usize).min(fits.len() - 1)]);
        self.version(r, a["year"].as_i64().unwrap_or(0), arms, json!([["house", ruler, a["figures"]["how"], old]]));
    }

    fn converted(&mut self, cx: &Context, a: &Value) {
        let Some(&r) = ids(&a["realms"]).first() else { return };
        let faiths = ids(&a["faiths"]);
        if !self.arms.contains_key(&r) || faiths.is_empty() {
            return;
        }
        let (new, old) = (faiths[0], faiths.get(1).copied().unwrap_or(-1));
        let rid = ids(&a["rulers"]).first().copied();
        let zeal = rid.map_or(0.0, |x| at(&cx.rulers, x)["traits"]["zeal"].as_f64().unwrap_or(0.0));
        let mut arms = self.arms[&r].last().unwrap()["arms"].clone();
        let facts;
        if zeal >= ZEAL_SIGN && self.signs.contains_key(&new) {
            let mut chief = self.signs[&new]["sign"].clone();
            chief["faith"] = json!(new);
            arms["chief"] = chief;
            facts = json!([["converted", new, rid]]);
        } else if !arms["chief"].is_null() {
            arms["chief"] = Value::Null;
            facts = json!([["put away", old, new, rid]]);
        } else {
            return;
        }
        self.version(r, a["year"].as_i64().unwrap_or(0), arms, facts);
    }

    /// A realm that ends conquered gives its charge to the corner of the arms of the realm that took its last town.
    fn conquered(&mut self, cx: &Context, a: &Value) {
        let Some(&r) = ids(&a["realms"]).first() else { return };
        let id = a["id"].as_u64().unwrap_or(0);
        let mut winner = None;
        for record in cx.log.iter().rev() {
            if record["id"].as_u64().unwrap_or(0) >= id || !ids(&record["realms"]).contains(&r) {
                continue;
            }
            let rs = ids(&record["realms"]);
            if text(record, "kind") == "taken" && rs.len() > 1 && rs[1] == r {
                winner = Some(rs[0]);
                break;
            }
        }
        let Some(winner) = winner else { return };
        if !self.arms.contains_key(&winner) || !self.arms.contains_key(&r)
            || !at(&cx.realms, winner)["ended"].is_null() {
            return;
        }
        let theirs = self.arms[&r].last().unwrap()["arms"].clone();
        let mut arms = self.arms[&winner].last().unwrap()["arms"].clone();
        if !arms["quarter"].is_null() || theirs["charge"]["kind"] == arms["charge"]["kind"] {
            return;
        }
        arms["quarter"] = json!({"kind": theirs["charge"]["kind"], "tint": theirs["charge"]["tint"],
            "field": theirs["field"]});
        self.version(winner, a["year"].as_i64().unwrap_or(0), arms, json!([["conquest", r]]));
    }

    fn found_sign(&mut self, cx: &Context, a: &Value) {
        let Some(&f) = ids(&a["faiths"]).first() else { return };
        let faith = at(&cx.faiths, f);
        let parent = faith["parent"].as_i64();
        let year = a["year"].as_i64().unwrap_or(0);
        let (sign, facts);
        if let Some(p) = parent.filter(|p| self.signs.contains_key(p)) {
            let mut s = self.signs[&p]["sign"].clone();
            s["rings"] = json!(s["rings"].as_i64().unwrap_or(1) + 1);
            sign = s;
            facts = json!([["faith split", p, ids(&a["settlements"]).first().copied().unwrap_or(-1)]]);
        } else {
            let worships = text(faith, "worships");
            let kind = meaning_charge(worships).unwrap_or("stars");
            let (mut field, tint) = FAITH_COLOURS.iter().find(|x| x.0 == kind).map_or(("deep blue", "gold"), |x| (x.1, x.2));
            let draws = Draws::new(self.seed, "culture.sign", year, 0);
            let (u0, u1) = (draws.uniform((f * 8) as u64), draws.uniform((f * 8 + 1) as u64));
            let fields: Vec<&str> = SIGN_FIELDS
                .iter()
                .copied()
                .filter(|&x| x != tint && light(x) != light(tint) && !(kind == "sun" && RED.contains(&tint) && PALE.contains(&x)))
                .collect();
            if u0 >= SIGN_KEEP && !fields.is_empty() {
                field = fields[(u0 * 7919.0) as usize % fields.len()];
            }
            sign = json!({"kind": kind, "field": field, "tint": tint, "rings": 1, "count": if u1 < SIGN_THREE { 3 } else { 1 }});
            facts = json!([["faith founded", a["figures"]["why"], ids(&a["settlements"]).first().copied().unwrap_or(-1),
                ids(&a["events"]).first().copied().unwrap_or(-1), worships]]);
        }
        self.signs.insert(f, json!({"year": year, "sign": sign, "facts": facts}));
    }

    /// A people's dress now, with its colours: for portraits (null when the language has none).
    pub fn wear_of(&self, lid: usize) -> Option<Value> {
        let w = self.wear.get(lid)?;
        let mut out: serde_json::Map<String, Value> = SLOTS.iter().enumerate().map(|(k, s)| (s.to_string(), json!(w[k]))).collect();
        let col = |name: &str| dye_colour(w[slot(name)].unwrap_or("undyed")).unwrap_or("#d6cab0");
        out.insert("colours".into(), json!([col("colour"), col("second"), col("accent")]));
        out.insert("fine_colours".into(), json!([col("fine_colour"), col("fine_second"), col("accent")]));
        let metal = |name: &str| match w[slot(name)].unwrap_or("iron") {
            "gold" => "#d6ae45", "silver" => "#c8ccd2", "bronze" => "#a77f3a", "copper" => "#b4683a", "bone" => "#ece2c8", _ => "#77756f",
        };
        out.insert("metal_colour".into(), json!(metal("metal")));
        out.insert("fine_metal_colour".into(), json!(metal("fine_metal")));
        let paint = match w[slot("paint")].unwrap_or("none") {
            "ochre cheeks" => "#b5562a", "lined eyes" => "#231a14", _ => col("accent"),
        };
        out.insert("paint_colour".into(), json!(paint));
        Some(Value::Object(out))
    }

    // ── saving ──
    pub fn state(&self) -> Value {
        let wear: Vec<Value> = self.wear.iter().map(|w| {
            Value::Object(SLOTS.iter().enumerate().map(|(k, s)| (s.to_string(), json!(w[k]))).collect())
        }).collect();
        let changes: Vec<Value> = self.changes.iter().map(|l| {
            json!(l.iter().map(|c| json!([c.year, c.slot, c.old, c.new, c.how, c.source])).collect::<Vec<_>>())
        }).collect();
        json!({"wear": wear, "born": self.born.iter().map(|b| json!([b.0, b.1])).collect::<Vec<_>>(),
            "changes": changes, "land": self.land,
            "arms": self.arms.iter().map(|(k, v)| (k.to_string(), json!(v))).collect::<BTreeMap<_, _>>(),
            "signs": self.signs.iter().map(|(k, v)| (k.to_string(), v.clone())).collect::<BTreeMap<_, _>>(),
            "empires": self.empires, "read": self.read})
    }

    /// Take up a state `state()` made (the tests' way in); a word that is not of the tables is passed by.
    pub fn load(&mut self, state: &Value) {
        let word = |s: &str| -> &'static str {
            // every word of a dress is one of the tables'
            SLOTS.iter().flat_map(|k| options(k)).find(|o| *o == s).unwrap_or("")
        };
        self.wear = state["wear"].as_array().into_iter().flatten().map(|w| {
            let mut out: Wear = [None; N];
            for (k, s) in SLOTS.iter().enumerate() {
                out[k] = w[*s].as_str().map(word);
            }
            out
        }).collect();
        self.born = state["born"].as_array().into_iter().flatten().map(|b| (b[0].as_i64().unwrap_or(0), b[1].as_i64().unwrap_or(-1))).collect();
        self.changes = state["changes"].as_array().into_iter().flatten().map(|l| {
            l.as_array().into_iter().flatten().map(|c| Change {
                year: c[0].as_i64().unwrap_or(0), slot: SLOTS[slot(c[1].as_str().unwrap_or("material"))],
                old: word(c[2].as_str().unwrap_or("")), new: word(c[3].as_str().unwrap_or("")),
                how: c[4].as_str().unwrap_or("").to_string(), source: c[5].clone(),
            }).collect()
        }).collect();
        self.land = state["land"].as_array().into_iter().flatten().map(|l| match l.as_str().unwrap_or("") {
            "cold" => "cold", "hot, dry" => "hot, dry", "hot, wet" => "hot, wet", "hot" => "hot", "cool" => "cool",
            _ => "mild",
        }).collect();
        let keyed = |v: &Value| -> BTreeMap<i64, Value> {
            v.as_object().into_iter().flatten().filter_map(|(k, v)| Some((k.parse().ok()?, v.clone()))).collect()
        };
        self.arms = keyed(&state["arms"]).into_iter().map(|(k, v)| (k, v.as_array().cloned().unwrap_or_default())).collect();
        self.signs = keyed(&state["signs"]);
        self.empires = ids(&state["empires"]).into_iter().collect();
        self.read = state["read"].as_u64().unwrap_or(0) as usize;
    }
}

/// A second colour for a parted field: as light or dark as the first, so the charge stands out on both.
fn beside(field: &str, tint: &str, palette: &[String]) -> String {
    let extra = ["gold", "silver", "gall black", "deep blue", "root red"].map(String::from);
    palette
        .iter()
        .chain(extra.iter())
        .find(|t| t.as_str() != field && t.as_str() != tint && light(t) == light(field))
        .cloned()
        .unwrap_or_else(|| if light(field) { "silver" } else { "gall black" }.to_string())
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Setting { cold, cool, mild, hot, dry, wet, coast, high, forest, farm, herd, till, forage, tech, wealth, towns, rules, craft, metals, folk, iron, local, dyes, have, metal, blade });
crate::snap_struct!(Change { year, slot, old, new, how, source });
crate::snap_struct!(Place { id, row, species, size, trade });
crate::snap_part!(Culture { save: seed, kingdoms, wear, born, changes, land, arms, signs, empires, read; part: ; opt: ; land: rows, pasture, reach; keep: world; skip: });

impl Culture {
    /// (Its picture of the land is the engine's: not saved twice.)
    pub(crate) fn see(&mut self, world: &World) {
        self.world = world.clone();
    }
}
