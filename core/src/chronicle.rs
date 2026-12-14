//! The annals told as plain English sentences (legacy/python/histsim/sim/chronicle.py and reasons.py, where the templates are
//! told), by templates, several to a kind of record, one picked by keyed chance so the same history reads the same.
//! Every sentence says only what a record (or the events log) holds. Records are JSON values like Python's, so that
//! what the server stores and what is told are the same thing.
//!
//! Left for stage 6, with the engine: the story's settlement card, `why` with the events that reached a town, and
//! a person's life (it reads the characters' cards).

use std::cell::Cell;
use std::collections::HashMap;
use std::sync::OnceLock;

use serde_json::Value;

use crate::rng::Draws;

const MINOR: [&str; 13] = ["founded", "named", "resettled", "crowned", "joined", "subdued", "command_void",
    "ruler_left", "hired", "stance_changed", "tribute", "heir_named", "raid"];
const NOTABLE_TECHS: [&str; 12] = ["writing", "smelting", "bronze-working", "iron-working", "steelmaking",
    "papermaking", "printing", "minting", "shipbuilding", "navigation", "gunpowder", "banking"];
const NOTABLE_HOW: [&str; 3] = ["local", "inspired", "cascade"];
const MINOR_DEATHS: [&str; 2] = ["old age", "natural"];
const EVENT_WORDS: [(&str, &str); 9] = [("eruption", "eruption"), ("curse_winter", "curse winter"),
    ("wild_surge", "wild surge"), ("drought", "drought"), ("plague", "plague"), ("earthquake", "earthquake"),
    ("tsunami", "great wave"), ("flood", "flood"), ("sundering", "sundering")];
const MINOR_CAVE_IN: f64 = 300.0;
const MINOR_STRUCK: f64 = 0.3;
const MINOR_BATTLE: f64 = 5000.0;

// reasons.py
const NEAR: i64 = 6;
const WAR_LONG: i64 = 5;
const STRAIN_YEARS: i64 = 25;
const ROMAN: [&str; 13] = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"];

/// (id, label, title, what the realm is called by it, if anything)
const REGIMES: [(&str, &str, &str, bool); 8] = [("tribal", "chiefdom", "chief", true),
    ("feudal", "feudal kingdom", "king", false), ("oligarchy", "oligarchy", "high councillor", true),
    ("merchant", "merchant republic", "doge", true), ("republic", "republic", "president", true),
    ("commune", "commune", "general secretary", true), ("dictatorship", "dictatorship", "dictator", false),
    ("theocracy", "theocracy", "high priest", true)];

/// What the teller reads of a history.
#[derive(Default, Clone)]
pub struct Book {
    pub seed: i64,
    /// the annals, as JSON records
    pub log: Vec<Value>,
    /// {name, titles: [[year, kind]], peak_towns, regime_log: [[year, regime]], rulers: [ids], ended}
    pub realms: Vec<Value>,
    /// {name, number, epithet, reign_end, died, species, traits}
    pub rulers: Vec<Value>,
    /// {name, prophet, worships}
    pub faiths: Vec<Value>,
    pub lifespan: Vec<f64>,
    pub town_names: Vec<String>,
    pub town_named: Vec<i64>,
    pub events: Vec<Value>,
    pub species: Vec<String>,
    pub by_realm: HashMap<usize, Vec<usize>>,
    pub by_town: HashMap<usize, Vec<usize>>,
    /// the log's long cold or dry climate spells, in log order: (first year, last year, words)
    pub spells: Vec<(i64, i64, &'static str)>,
    /// per realm, the records of a war or peace between two realms, in log order (the records `war_on` reads)
    pub by_war: HashMap<usize, Vec<usize>>,
    /// the world's rows as unit vectors, and each town's row (only `why` reads them)
    pub xyz: Vec<[f64; 3]>,
    pub town_rows: Vec<usize>,
}

static NULL: Value = Value::Null;

impl Book {
    pub fn realm_at(&self, i: usize) -> &Value {
        self.realms.get(i).unwrap_or(&NULL)
    }
    pub fn ruler_at(&self, i: usize) -> &Value {
        self.rulers.get(i).unwrap_or(&NULL)
    }
    pub fn faith_at(&self, i: usize) -> &Value {
        self.faiths.get(i).unwrap_or(&NULL)
    }
    pub fn log_at(&self, i: usize) -> &Value {
        self.log.get(i).unwrap_or(&NULL)
    }
    fn xyz_at(&self, i: usize) -> [f64; 3] {
        self.xyz.get(i).copied().unwrap_or([0.0; 3])
    }
}

fn techs() -> &'static HashMap<String, String> {
    static TECHS: OnceLock<HashMap<String, String>> = OnceLock::new();
    TECHS.get_or_init(|| {
        let data: Value = serde_json::from_str(include_str!("../data/tables.json")).expect("data/tables.json");
        data["techs"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(|t| Some((t["id"].as_str()?.to_string(), t["name"].as_str()?.to_lowercase())))
            .collect()
    })
}

impl Book {
    /// Index the annals (call once the log is filled).
    pub fn index(&mut self) {
        self.by_realm.clear();
        self.by_town.clear();
        self.by_war.clear();
        self.spells.clear();
        for (i, a) in self.log.iter().enumerate() {
            let k = text(a, "kind");
            if k == "climate_spell" {
                let word = match text(&a["figures"], "spell") {
                    "cold" => Some("a long cold spell"),
                    "dry" => Some("a long drought"),
                    _ => None,
                };
                if let Some(word) = word {
                    let from = a["year"].as_i64().unwrap_or(0);
                    self.spells.push((from, from + a["figures"]["years"].as_i64().unwrap_or(0), word));
                }
            }
            if matches!(k, "war" | "peace") {
                let rs = ids(&a["realms"]);
                if rs.len() == 2 {
                    for &r in &rs {
                        let list = self.by_war.entry(r).or_default();
                        if list.last() != Some(&i) {
                            list.push(i);
                        }
                    }
                }
            }
            for (key, table) in [("realms", &mut self.by_realm), ("settlements", &mut self.by_town)] {
                for x in ids(&a[key]) {
                    let list = table.entry(x).or_default();
                    if list.last() != Some(&i) {
                        list.push(i);
                    }
                }
            }
        }
    }

    fn about_realm(&self, r: usize) -> impl Iterator<Item = &Value> {
        self.by_realm.get(&r).into_iter().flatten().map(|&i| &self.log[i])
    }

    pub fn about_town_records(&self, t: usize) -> Vec<&Value> {
        self.about_town(t).collect()
    }

    fn about_town(&self, t: usize) -> impl Iterator<Item = &Value> {
        self.by_town.get(&t).into_iter().flatten().map(|&i| &self.log[i])
    }
}

// ── reading values as Python's dicts are read ──
/// The `k`th id of a list, or one that names nothing, so that a short record is skipped, not a panic.
fn nth(v: &[usize], k: usize) -> usize {
    v.get(k).copied().unwrap_or(usize::MAX)
}

fn ids(v: &Value) -> Vec<usize> {
    v.as_array().into_iter().flatten().filter_map(|x| x.as_u64().map(|x| x as usize)).collect()
}

fn text<'a>(v: &'a Value, key: &str) -> &'a str {
    v[key].as_str().unwrap_or("")
}

fn num(v: &Value, key: &str) -> Option<f64> {
    v[key].as_f64()
}

/// Python's truth of a figure.
fn truthy(v: &Value) -> bool {
    match v {
        Value::Null => false,
        Value::Bool(b) => *b,
        Value::Number(n) => n.as_f64().is_some_and(|x| x != 0.0),
        Value::String(s) => !s.is_empty(),
        Value::Array(a) => !a.is_empty(),
        Value::Object(o) => !o.is_empty(),
    }
}

/// A figure as Python prints it.
fn show(v: &Value) -> String {
    match v {
        Value::Number(n) if n.is_i64() || n.is_u64() => n.to_string(),
        Value::Number(n) => {
            let x = n.as_f64().unwrap_or(0.0);
            if x.fract() == 0.0 && x.abs() < 1e16 { format!("{x:.1}") } else { x.to_string() }
        }
        Value::String(s) => s.clone(),
        other => other.to_string(),
    }
}

/// `{x:g}`
fn general(x: f64) -> String {
    if x == 0.0 {
        return "0".into();
    }
    let sci = format!("{x:.5e}");
    let (mantissa, exp) = sci.split_once('e').unwrap_or((&sci, "0"));
    let exp: i32 = exp.parse().unwrap_or(0);
    let strip = |s: &str| if s.contains('.') { s.trim_end_matches('0').trim_end_matches('.').to_string() } else { s.into() };
    if !(-4..6).contains(&exp) {
        return format!("{}e{}{:02}", strip(mantissa), if exp < 0 { '-' } else { '+' }, exp.abs());
    }
    strip(&format!("{:.*}", (5 - exp).max(0) as usize, x))
}

pub fn commas_pub(n: i64) -> String {
    commas(n)
}

/// `{n:,}`
fn commas(n: i64) -> String {
    let digits = n.unsigned_abs().to_string();
    let mut out = String::new();
    for (k, c) in digits.chars().enumerate() {
        if k > 0 && (digits.len() - k) % 3 == 0 {
            out.push(',');
        }
        out.push(c);
    }
    if n < 0 { format!("-{out}") } else { out }
}

fn up(s: &str) -> String {
    let mut c = s.chars();
    c.next().map(|f| f.to_uppercase().collect::<String>() + c.as_str()).unwrap_or_default()
}

fn capitalize(s: &str) -> String {
    let mut c = s.chars();
    c.next().map(|f| f.to_uppercase().collect::<String>() + &c.as_str().to_lowercase()).unwrap_or_default()
}

fn art_of(word: &str) -> &'static str {
    if word.starts_with(['a', 'e', 'i', 'o', 'u']) { "an" } else { "a" }
}

pub fn join(parts: &[String]) -> String {
    match parts {
        [] => String::new(),
        [one] => one.clone(),
        _ => format!("{} and {}", parts[..parts.len() - 1].join(", "), parts[parts.len() - 1]),
    }
}

fn plural<'a>(n: i64, one: &'a str, many: &'a str) -> &'a str {
    if n == 1 { one } else { many }
}

/// How many, to two or three figures.
pub fn count(x: f64) -> String {
    let x = x.round_ties_even() as i64;
    let to = |step: f64| ((x as f64) / step).round_ties_even() as i64 * step as i64;
    commas(if x < 100 { x } else if x < 1000 { to(10.0) } else if x < 100_000 { to(100.0) } else { to(1000.0) })
}

pub fn share(x: f64) -> String {
    let pct = x * 100.0;
    if pct >= 95.0 {
        "nearly all".into()
    } else if pct >= 60.0 {
        format!("about {} in 100", ((pct / 10.0).round_ties_even() * 10.0) as i64)
    } else {
        format!("about {} in 100", (pct.round_ties_even() as i64).max(1))
    }
}

pub fn years(n: i64) -> String {
    format!("{n} year{}", if n != 1 { "s" } else { "" })
}

fn once(parts: Vec<Option<String>>) -> Vec<String> {
    let mut out: Vec<String> = Vec::new();
    for p in parts.into_iter().flatten().filter(|p| !p.is_empty()) {
        if !out.contains(&p) {
            out.push(p);
        }
    }
    out.truncate(3);
    out
}

pub struct Teller<'a> {
    pub book: &'a Book,
    /// the year of the record being told: names are as they stood then
    now: Cell<Option<i64>>,
}

impl<'a> Teller<'a> {
    pub fn new(book: &'a Book) -> Self {
        Teller { book, now: Cell::new(None) }
    }

    // ── names ──
    pub fn town(&self, i: Option<i64>) -> String {
        let Some(i) = i.filter(|&i| i >= 0 && (i as usize) < self.book.town_names.len()) else {
            return "a place now unknown".into();
        };
        let name = &self.book.town_names[i as usize];
        if name.is_empty() { "an unnamed settlement".into() } else { name.clone() }
    }

    fn town_at(&self, ss: &[usize], k: usize) -> String {
        self.town(ss.get(k).map(|&x| x as i64))
    }

    fn regime_at(&self, r: usize, year: Option<i64>) -> Option<String> {
        let log = self.book.realm_at(r)["regime_log"].as_array().filter(|l| !l.is_empty())?;
        let year = year.or(self.now.get());
        let mut got = log[0][1].as_str()?;
        for entry in log {
            if year.is_some_and(|y| entry[0].as_i64().unwrap_or(0) > y) {
                break;
            }
            got = entry[1].as_str()?;
        }
        Some(got.to_string())
    }

    pub fn title_of(&self, r: usize) -> &'static str {
        let regime = self.regime_at(r, None).unwrap_or_default();
        REGIMES.iter().find(|x| x.0 == regime).map_or("ruler", |x| x.2)
    }

    /// "the kingdom of X": city-state, kingdom or empire as it stood in the year told.
    pub fn realm(&self, r: usize) -> String {
        self.realm_with(r, true)
    }

    fn realm_with(&self, r: usize, the: bool) -> String {
        let realm = &self.book.realm_at(r);
        let mut kind;
        match realm["titles"].as_array().filter(|t| !t.is_empty()) {
            Some(titles) => {
                kind = titles[0][1].as_str().unwrap_or("").to_string();
                for t in titles {
                    if self.now.get().is_some_and(|n| t[0].as_i64().unwrap_or(0) > n) {
                        break;
                    }
                    kind = t[1].as_str().unwrap_or("").to_string();
                }
            }
            None => {
                let towns = realm["peak_towns"].as_i64().unwrap_or(1);
                kind = if towns <= 1 { "city" } else if towns >= 25 { "empire" } else { "kingdom" }.into();
            }
        }
        let regime = self.regime_at(r, None).unwrap_or_default();
        let word = REGIMES.iter().find(|x| x.0 == regime && x.3).map(|x| x.1);
        kind = match word {
            Some(w) if kind != "empire" => w.to_string(),
            _ if kind == "city" => "city-state".into(),
            _ => kind,
        };
        format!("{}{kind} of {}", if the { "the " } else { "" }, text(realm, "name"))
    }

    pub fn realm_short(&self, r: usize) -> String {
        text(&self.book.realm_at(r), "name").to_string()
    }

    /// A ruler's name, with the epithet only once it was earned (at the end of the reign).
    pub fn ruler(&self, rid: usize) -> String {
        let ruler = &self.book.ruler_at(rid);
        let end = if truthy(&ruler["reign_end"]) { ruler["reign_end"].as_i64() } else { ruler["died"].as_i64() };
        let hide = self.now.get().is_some_and(|n| end.is_none_or(|e| n < e));
        let mut name = text(ruler, "name").to_string();
        let number = ruler["number"].as_i64().unwrap_or(1);
        if number > 1 {
            name.push(' ');
            name.push_str(&if (number as usize) < ROMAN.len() { ROMAN[number as usize].to_string() } else { number.to_string() });
        }
        if !hide && truthy(&ruler["epithet"]) {
            name.push(' ');
            name.push_str(text(ruler, "epithet"));
        }
        name
    }

    fn faith(&self, f: usize) -> String {
        format!("the {} faith", text(&self.book.faith_at(f), "name"))
    }

    fn kind_of(&self, s: Option<i64>) -> String {
        s.filter(|&s| s >= 0).and_then(|s| self.book.species.get(s as usize)).cloned().unwrap_or_else(|| "people".into())
    }

    fn event(&self, eid: usize, start: bool) -> Option<String> {
        let name = text(self.book.events.get(eid)?, "name");
        let mut name = if !name.starts_with("The ") {
            format!("the {name}")
        } else if !start {
            format!("the {}", &name[4..])
        } else {
            name.to_string()
        };
        if start {
            name = up(&name);
        }
        Some(name)
    }

    fn pick(&self, record: &Value, options: Vec<String>) -> String {
        let u = Draws::new(self.book.seed, "chronicle", 0, 0).uniform(record["id"].as_u64().unwrap_or(0));
        let k = ((u * options.len() as f64) as usize).min(options.len() - 1);
        options.into_iter().nth(k).unwrap_or_default()
    }

    // ── the sentence of a record ──
    pub fn sentence(&self, a: &Value) -> Option<String> {
        let f = &a["figures"];
        let k = text(a, "kind");
        self.now.set(a["year"].as_i64());
        let (rs, ss, us, fs) = (ids(&a["realms"]), ids(&a["settlements"]), ids(&a["rulers"]), ids(&a["faiths"]));
        let town = if ss.is_empty() { String::new() } else { self.town_at(&ss, 0) };
        let realm = rs.first().map(|&r| self.realm(r)).unwrap_or_default();
        let short = |k: usize| self.realm_short(rs[k]);
        let first_event = ids(&a["events"]).first().copied();
        let year = a["year"].as_i64().unwrap_or(0);
        Some(match k {
            "founded" => {
                let who = self.kind_of(f["species"].as_i64());
                let later = self.book.town_names.get(nth(&ss, 0)).is_some_and(|n| !n.is_empty())
                    && self.book.town_named.get(nth(&ss, 0)).is_some_and(|&n| n > year + 5);
                let place = if later { format!("the place later called {town}") } else { town };
                self.pick(a, vec![format!("{who} founded a settlement at {place}."),
                    format!("A settlement of {who} grew up at {place}."), format!("{who} settled at {place}.")])
            }
            "named" => {
                let lang = if truthy(&f["language"]) { format!(" in {}", text(f, "language")) } else { String::new() };
                format!("Its people named it {}, meaning “{}”{lang}.", text(f, "name"), text(f, "meaning"))
            }
            "resettled" => {
                let who = self.kind_of(f["species"].as_i64());
                self.pick(a, vec![format!("{who} settled among the ruins of {town}."),
                    format!("The ruins of {town} were lived in again, by {who}.")])
            }
            "struck" => {
                let share = share(num(f, "loss")?);
                if let Some(name) = first_event.and_then(|e| self.event(e, true)) {
                    let plain = self.event(first_event?, false)?;
                    return Some(self.pick(a, vec![format!("{name} struck {town}: {share} of its people died or fled."),
                        format!("{town} lost {share} of its people to {plain}.")]));
                }
                let why = self.hardship(a);
                let lead = if why.is_empty() {
                    format!("Hard years struck {town}, though the chroniclers record no one cause")
                } else {
                    format!("Hard years struck {town}, with {}", join(&why))
                };
                format!("{lead}: {share} of its people died or fled.")
            }
            "abandoned" => self.abandoned(a),
            "sundered" => self.sundered(a),
            "realm_founded" => {
                let ruler = self.first_ruler(nth(&rs, 0));
                let n = f["towns"].as_i64().unwrap_or(1) - 1;
                let name = format!("the {} of {}", if n != 0 { "kingdom" } else { "city-state" }, short(0));
                let s = if n != 1 { "s" } else { "" };
                match text(f, "how") {
                    "rose" => {
                        let towns = format!("{n} neighbouring town{s}");
                        self.pick(a, vec![format!("{ruler} of {town} brought {towns} under its rule, founding {name}."),
                            format!("From {town}, {ruler} came to rule {towns}: {name} was born.")])
                    }
                    how => {
                        let parent = if rs.len() > 1 { self.realm(nth(&rs, 1)) } else { "its old masters".into() };
                        let others = if n != 0 { format!(", with {n} other town{s}") } else { String::new() };
                        match how {
                            "rising" => format!("{town}{} threw off the rule of {parent} and became {name}, under {ruler}.",
                                if n != 0 { format!("{others},") } else { String::new() }),
                            "fall" => format!("From the ruins of {parent}, {ruler} made {town} the seat of {name}{others}."),
                            _ => format!("{} split{}: {ruler} made {town} the seat of {name}{others}.", up(&parent),
                                if text(f, "how").is_empty() { String::new() } else { format!(" in {}", text(f, "how")) }),
                        }
                    }
                }
            }
            "crowned" => {
                let how = text(f, "how");
                let new = self.ruler(nth(&us, 0));
                let old = us.get(1).map(|&u| self.ruler(u)).unwrap_or_else(|| "the one before".into());
                match how {
                    "founder" | "rebel" => return None, // told with the founding
                    "heir" => self.pick(a, vec![format!("{new} succeeded {old} in {realm}."),
                        format!("{new} followed {old} on the throne of {realm}.")]),
                    "child" => format!("{new}, a child of {}, succeeded {old} in {realm}; others ruled in the child's name.",
                        show(&f["age"])),
                    "chosen" => format!("The great of {realm} chose {new}, of a new house, to rule."),
                    "usurper" => format!("{new} seized the throne of {realm}."),
                    "coup" => format!("{new} took the throne of {realm} by a coup."),
                    "elected" => self.pick(a, vec![format!("{new} was chosen {} of {realm}.", self.title_of(nth(&rs, 0))),
                        format!("{} elected {new} as its {}.", up(&realm), self.title_of(nth(&rs, 0)))]),
                    "strongest" => format!("{new} took the lead of {realm} as {}, the strongest of those who sought it.",
                        self.title_of(nth(&rs, 0))),
                    "claim" => format!("{new}, of the house of {}, kin to the old line by marriage, took the throne of {realm}.",
                        if !truthy(&f["house"]) { "a noble family".into() } else { show(&f["house"]) }),
                    _ => format!("{new} came to rule {realm}."),
                }
            }
            "ruler_died" => {
                let who = self.ruler(nth(&us, 0));
                let of = short(0);
                match text(f, "how") {
                    "old age" => {
                        let age = f["age"].as_f64()?;
                        let species = self.book.rulers[nth(&us, 0)]["species"].as_u64()? as usize;
                        let second = if age >= *self.book.lifespan.get(species)? {
                            format!("{who} of {of} died at the great age of {}.", show(&f["age"]))
                        } else {
                            format!("{who} of {of} died of old age at {}.", show(&f["age"]))
                        };
                        self.pick(a, vec![format!("{who} of {of} died of old age at {}, after {} on the throne.",
                            show(&f["age"]), years(f["reign"].as_i64()?)), second])
                    }
                    "natural" => format!("{who} of {of} died at {}, after {} on the throne.", show(&f["age"]),
                        years(f["reign"].as_i64()?)),
                    "battle" => format!("{who} of {of} fell in battle{}", match self.cause_town(a) {
                        Some(w) => format!(" at {w}."),
                        None => ".".into(),
                    }),
                    "plague" => format!("{who} of {of} died of {}.",
                        self.cause_event_name(a).unwrap_or_else(|| "the plague".into())),
                    "overthrown" => format!("{who} of {of} was overthrown and killed.{}", self.overthrow(a)),
                    _ => format!("{who} of {of} died."),
                }
            }
            "succession_crisis" => format!("{} left no heir, and {realm} was torn by a quarrel over the throne.",
                self.ruler(nth(&us, 0))),
            "joined" => match text(f, "how") {
                "colony" => format!("{town} was claimed by {realm} as a colony across the water."),
                "willing" => self.pick(a, vec![format!("{town} joined {realm} of its own will."),
                    format!("{town} chose to join {realm}.")]),
                _ => self.pick(a, vec![format!("{town}, overawed, submitted to {realm}."), format!("{town} bowed to {realm}.")]),
            },
            "subdued" => format!("{} took {town} by force; about {} died.", up(&realm), count(num(f, "killed")?)),
            "war" => {
                let (x, y) = (self.realm(nth(&rs, 0)), self.realm(nth(&rs, 1)));
                let why = self.war_why(a);
                self.pick(a, vec![format!("{} went to war with {y}{why}.", up(&x)),
                    format!("War broke out: {x} attacked {y}{why}.")])
            }
            "battle" => {
                let win = f["winner"].as_u64()? as usize;
                let lose = if win == nth(&rs, 0) { nth(&rs, 1) } else { nth(&rs, 0) };
                let (sw, sl) = {
                    let s = &f["soldiers"];
                    if win == nth(&rs, 0) { (s[0].as_f64()?, s[1].as_f64()?) } else { (s[1].as_f64()?, s[0].as_f64()?) }
                };
                let dead = f["dead"].as_array()?.iter().filter_map(Value::as_f64).sum::<f64>()
                    + num(f, "civilians").unwrap_or(0.0);
                let (w, l) = (self.realm_short(win), self.realm_short(lose));
                self.pick(a, vec![format!("At {town}, {w} ({} under arms) defeated {l} ({}); about {} died.", count(sw),
                    count(sl), count(dead)), format!("{w} beat {l} at {town}; about {} died.", count(dead))])
            }
            "taken" => {
                if truthy(&f["capital"]) {
                    format!("{town}, the capital of {}, fell to {}.", short(1), short(0))
                } else {
                    self.pick(a, vec![format!("{town} fell to {}.", short(0)),
                        format!("{} took {town} from {}.", short(0), short(1))])
                }
            }
            "sacked" => self.pick(a, vec![format!("{} sacked {town}: about {} were killed and {} of its people were gone.",
                short(0), count(num(f, "killed")?), share(num(f, "loss")?)),
                format!("{town} was sacked by {}; about {} died.", short(0), count(num(f, "killed")?))]),
            "razed" => format!("{} razed {town}; about {} were killed and the rest scattered.", short(0),
                count(num(f, "killed")?)),
            "capital_moved" => {
                let (old, new) = (self.town_at(&ss, 0), self.town_at(&ss, 1));
                let why = match text(f, "why") {
                    "taken" => format!(" after {old} was lost"),
                    "abandoned" => format!(" after {old} was abandoned"),
                    "roamed" => " as its people moved on".into(),
                    _ => String::new(),
                };
                format!("{} moved its capital from {old} to {new}{why}.", up(&realm))
            }
            "peace" => {
                let (x, y) = (short(0), short(1));
                if matches!(text(f, "how"), "conquered" | "fell" | "ended") {
                    return None;
                }
                let towns = f["towns"].as_i64()?;
                let what = if towns != 0 {
                    format!("{towns} town{} changed hands", if towns != 1 { "s" } else { "" })
                } else {
                    "no town changed hands".into()
                };
                let n = if truthy(&f["years"]) { f["years"].as_i64()? } else { 5 };
                let after = format!("Peace between {x} and {y} after {}", years(n));
                let dead = num(f, "dead")?;
                if dead < 1.0 && towns == 0 {
                    return Some(format!("{after}, before any battle was fought."));
                }
                let tail = match text(f, "how") {
                    "broke" => "; one side had run out of coin",
                    "bought" => "; the losing side bought it",
                    _ => "",
                };
                format!("{after}: {what}, and about {} died{tail}.", count(dead))
            }
            "rising" => {
                let why = self.grievance(&a["why"]);
                let own = us.first().map(|&u| self.faults(u)).unwrap_or_default();
                let had = if own.is_empty() { String::new() } else { format!(" Their ruler was known for {}.", join(&own)) };
                if text(f, "outcome") == "freed" {
                    format!("{town} rose against {realm}{why} and threw off its rule.{had}")
                } else {
                    format!("{town} rose against {realm}{why}, and was crushed; about {} died.{had}", count(num(f, "dead")?))
                }
            }
            "realm_fell" => {
                let name = up(&self.realm(nth(&rs, 0)));
                let n = years(f["years"].as_i64()?);
                match text(f, "how") {
                    "conquered" => format!("{name} was conquered and ended, after {n}."),
                    "collapse" => format!("{name} fell apart after {n}{}.", self.fall_why(a)),
                    "abandoned" => format!("{name} ended when its last town was abandoned, after {n}."),
                    _ => format!("{name} came to an end after {n}."),
                }
            }
            "unrest" => format!("Unrest swept {realm}."),
            "faith_founded" => {
                let fa = &self.book.faiths[nth(&fs, 0)];
                let mut after = String::new();
                if let Some(e) = first_event {
                    after = format!(" after {}", self.event(e, false)?);
                } else if let Some(&c) = ids(&a["causes"]).first() {
                    let c = &self.book.log_at(c);
                    let cs = ids(&c["settlements"]);
                    match text(c, "kind") {
                        "sacked" => after = format!(" after the sack of {}", self.town_at(&cs, 0)),
                        "razed" => after = format!(" after {} was razed", self.town_at(&cs, 0)),
                        _ => {}
                    }
                }
                let (prophet, worships) = (text(fa, "prophet"), text(fa, "worships"));
                let name = self.faith(nth(&fs, 0));
                self.pick(a, vec![format!("At {town}, the prophet {prophet} taught the worship of the {worships}{after}: {name} was born."),
                    format!("{prophet} of {town} founded {name}, worshipping the {worships}{after}.")])
            }
            "faith_split" => format!("At {town}, the prophet {} broke away from {} and founded {}.",
                text(&self.book.faiths[nth(&fs, 0)], "prophet"), self.faith(nth(&fs, 1)), self.faith(nth(&fs, 0))),
            "faith_died" => format!("{} died out, {} after it began.", up(&self.faith(nth(&fs, 0))), years(f["years"].as_i64()?)),
            "converted" => format!("{} took up {}.", up(&realm), self.faith(nth(&fs, 0))),
            "climate_spell" => match text(f, "spell") {
                "cold" => "A long cold spell began: harvests thinned and herds moved south.".into(),
                "warm" => "A long warm spell began: the growing season lengthened.".into(),
                "dry" => format!("A drought began that would last about {} years.", f["years"].as_i64()?),
                _ => "A wet age began, with floods and rich harvests.".into(),
            },
            _ => return self.other(a, k, f, &rs, &us, &town, &realm),
        })
    }

    /// The kinds that other parts of the history write, and the rest.
    #[allow(clippy::too_many_arguments)]
    fn other(&self, a: &Value, k: &str, f: &Value, rs: &[usize], us: &[usize], town: &str,
             realm: &str) -> Option<String> {
        if let Some(text) = self.registered(a, k) {
            return Some(text);
        }
        if let Some(text) = self.fallback(a, k) {
            return Some(text);
        }
        if matches!(k, "glacier_advance" | "glacier_retreat" | "delta_grown" | "coast_lost") {
            return Some(landchange(a));
        }
        let short = |k: usize| self.realm_short(rs[k]);
        Some(match k {
            "discovery" => {
                let tech = text(f, "tech").replace('-', " ");
                let how = match text(f, "how") {
                    "local" => "worked out",
                    "trade" => "learned through trade",
                    "spread" => "learned",
                    "inspired" => "hit upon",
                    "cascade" => "stumbled on",
                    _ => "found",
                };
                format!("At {town}, people {how} {tech}, the first anywhere to know it.")
            }
            "regime_changed" => self.regime_text(a),
            "stance_changed" => self.stance_text(a),
            "bankruptcy" => {
                let after = if why_has(a, "war") { " after its wars" } else { "" };
                format!("{} went bankrupt{after}, owing about {} years of its income; most of the debt was never paid.",
                    up(realm), general(num(f, "debt_years").unwrap_or(0.0)))
            }
            "tribute" => {
                let (lose, years) = (short(1), general(num(f, "years")?));
                match text(f, "how") {
                    "bribe" => format!("{lose} bought peace from {} with about {years} years of its income.", short(0)),
                    "plunder" => format!("{} carried off the plunder it had come for: about {years} years of {lose}'s income.",
                        short(0)),
                    _ => format!("{lose} paid {} tribute of about {years} years of its income.", short(0)),
                }
            }
            "marriage" => {
                let (ha, hb) = (show(&f["houses"][0]), show(&f["houses"][1]));
                let how = match text(f, "how") {
                    "peace" => "to seal their peace",
                    "friendship" => "in friendship",
                    "alliance" => "in alliance",
                    _ => "",
                };
                format!("The houses of {ha} of {} and {hb} of {} were joined by marriage {how}.", short(0), short(1))
                    .replace(" .", ".")
            }
            "coup" => {
                let old = us.first().map(|&u| self.ruler(u)).unwrap_or_else(|| "the ruler".into());
                let (who, calling) = (show(&f["who"]), show(&f["calling"]));
                let article = art_of(&calling);
                let done = self.pick(a, vec![
                    format!("{who}, {article} {calling}, seized power in {} from {old}.", short(0)),
                    format!("{who} of {}, {article} {calling}, overthrew {old} in a coup.", short(0))]);
                done + &self.coup(a)
            }
            "defection" => {
                let calling = show(&f["calling"]);
                format!("{}, {} {calling} of {}, took {town} over to {}.", show(&f["who"]), art_of(&calling), short(0),
                    short(1))
            }
            "ruler_left" => {
                let why = if text(f, "why") == "reform" { " when the realm changed its ways" } else { "" };
                format!("{} of {} stepped down after {}{why}.", self.ruler(nth(&us, 0)), short(0), years(f["reign"].as_i64()?))
            }
            "hired" => format!("{} hired swords against {}.", up(realm), short(1)),
            "mining" => text(f, "text").to_string(), // (told in full when it happened)
            "command_void" => {
                let why = &f["why"];
                let command = text(&f["command"], "type");
                if command == "war" && rs.len() == 2 && matches!(text(f, "why"), "at war" | "no border") {
                    let reason = if text(f, "why") == "at war" {
                        "they were already at war"
                    } else {
                        "no route joins their lands, so they have no border to fight on"
                    };
                    return Some(format!("The call for war between {} and {} came to nothing: {reason}.", short(0), short(1)));
                }
                match EVENT_WORDS.iter().find(|w| w.0 == command) {
                    Some(w) if truthy(why) => {
                        format!("The {} called down on this year came to nothing: {}.", w.1, show(why))
                    }
                    _ => return None,
                }
            }
            _ => return None,
        })
    }

    // ── the sentences other parts of the history give for their own kinds ──
    fn registered(&self, a: &Value, k: &str) -> Option<String> {
        let f = &a["figures"];
        let rs = ids(&a["realms"]);
        let ss = ids(&a["settlements"]);
        let us = ids(&a["rulers"]);
        let realm = |i: usize| self.realm(rs[i]);
        match k {
            "heir_named" => {
                rs.first()?;
                let who = us.first().map_or_else(|| format!("the {}", self.title_of(nth(&rs, 0))), |&u| self.ruler(u));
                let age = if f["age"].is_null() { String::new() } else { format!(", aged {},", show(&f["age"])) };
                let traits: Vec<String> = f["traits"].as_array().into_iter().flatten().take(2).map(show).collect();
                let known = if traits.is_empty() { String::new() } else { format!(" (thought {})", traits.join(" and ")) };
                let named = if truthy(&f["who"]) { show(&f["who"]) } else { "an heir".into() };
                Some(format!("{} of {} named {named}{age} heir to the throne{known}.", up(&who), realm(0)))
            }
            "plague" => {
                let name = up(f["name"].as_str()?);
                let n = f["places"].as_i64()?;
                if n <= 1 {
                    return Some(format!("{name} broke out in {}; some {} died before it burned out.", show(&f["began"]),
                        count(f["dead"].as_f64()?)));
                }
                let yrs = f["years"].as_i64()?;
                let great = if truthy(&f["great"]) { "A great plague: " } else { "" };
                Some(format!("{great}{name} broke out in {} and spread along the trade roads to {} other {} over {yrs} {}; some {} died.",
                    show(&f["began"]), n - 1, plural(n - 1, "place", "places"), plural(yrs, "year", "years"),
                    count(f["dead"].as_f64()?)))
            }
            "famine" => {
                let why = match text(f, "cause") {
                    "war" => "War burned the fields",
                    "routes cut" => "With the roads cut",
                    "cold" => "The cold ruined the harvests",
                    "drought" => "The rains failed",
                    _ => "The harvests failed",
                };
                let fled = f["fled"].as_f64().unwrap_or(0.0);
                let fled = if fled >= 100.0 { format!(", and {} fled", count(fled)) } else { String::new() };
                Some(format!("{why}: famine in the country round {}; some {} starved{fled}.", self.towns_plain(&ss),
                    count(f["dead"].as_f64()?)))
            }
            "shortage" => {
                let town = if ss.is_empty() { "a town".into() } else { self.town_at(&ss, 0) };
                let good = if !f["good"].is_null() { show(&f["good"]) } else if !f["staple"].is_null() { show(&f["staple"]) } else { "grain".into() };
                let why = if text(f, "cause") == "war" { "at war and cut off" } else { "cut off from those who sold it" };
                let dead = f["dead"].as_f64().unwrap_or(0.0);
                let dead = if dead >= 10.0 { format!("; some {} died", count(dead)) } else { String::new() };
                Some(format!("{town}, {why}, ran short of {}{dead}.", good.replace('_', " ")))
            }
            "migration" => {
                let who = self.kind_of(f["species"].as_i64());
                let what = match text(f, "spell") {
                    "cold" => "Driven by the cold",
                    "dry" => "Driven by drought",
                    _ => "Driven by hard years",
                };
                let from = match f["from_place"].as_i64() {
                    Some(p) => format!(" the country round {}", self.town(Some(p))),
                    None => " their failing land".into(),
                };
                let to = match f["to_place"].as_i64() {
                    Some(p) => format!(" for the land near {}", self.town(Some(p))),
                    None => " for better land".into(),
                };
                Some(format!("{what}, some {} {who} left{from}{to}, about {} km away.", count(f["people"].as_f64()?),
                    count(num(f, "km").unwrap_or(0.0))))
            }
            "earthquake" => {
                let m = f["magnitude"].as_f64()?;
                let word = if m >= 8.0 { "A great earthquake" } else if m >= 7.0 { "A strong earthquake" } else { "An earthquake" };
                Some(format!("{word} (magnitude {m:.1}) shook the land{}: {}{}.", self.near(f), killed(f), ruined(f)))
            }
            "eruption" => {
                let v = f["vei"].as_i64()?;
                let word = if v >= 6 { "A cataclysmic eruption" } else if v >= 5 { "A great eruption" } else { "A volcano erupted" };
                let ash = if v >= 5 { " Ash darkened the fields for years." } else { "" };
                Some(format!("{word}{}: {}{}.{ash}", self.near(f), killed(f), ruined(f)))
            }
            "flood" => {
                let word = if num(f, "size").unwrap_or(0.0) >= 3.0 { "A great flood" } else { "A flood" };
                Some(format!("{word} came down a river of {} m3/s{}: {}{}.",
                    commas(num(f, "river_m3s").unwrap_or(0.0) as i64), self.near(f), killed(f), ruined(f)))
            }
            "river_moved" => {
                let after = if truthy(&f["after_flood"]) { " after a great flood" } else { "" };
                Some(format!("A great river left its bed{after}{} and cut a new course to the sea.", self.near(f)))
            }
            "sea_rose" | "sea_fell" => {
                let rose = k == "sea_rose";
                let km2 = (num(f, "km2").unwrap_or(0.0) as i64).abs();
                let m = f["metres"].as_f64()?;
                let lead = if rose { format!("The sea rose to {m:+.1} m") } else { format!("The sea fell to {m:+.1} m") };
                let land = if km2 >= 100 {
                    if rose { format!(": some {} square kilometres of low coast were lost", commas(km2)) }
                    else { format!(": some {} square kilometres of shore lay bare", commas(km2)) }
                } else { String::new() };
                let towns = if rose { ruined(f).replace("laid in ruins", "drowned") } else { String::new() };
                Some(format!("{lead} against the old shore{land}{towns}."))
            }
            "discovery_realm" | "institution" => {
                let tech = text(f, "tech");
                let name = techs().get(tech).cloned().unwrap_or_else(|| tech.to_string());
                let realm_name = if rs.is_empty() { "a realm".to_string() } else { self.realm(nth(&rs, 0)) };
                let place = if ss.is_empty() { "one of its towns".to_string() } else { self.town_at(&ss, 0) };
                if k == "institution" {
                    return Some(format!("{} took hold at {place}, the seat of {realm_name}.", capitalize(&name)));
                }
                let how = match text(f, "how") {
                    "local" => "worked it out from what lay to hand",
                    "trade" => "learned it from the goods its merchants handled",
                    "spread" => "took it up from its neighbours",
                    "inspired" => "came to it in a flash of insight",
                    "cascade" => "came to it hard on the heels of an earlier find",
                    _ => "learned it",
                };
                Some(format!("{} came to know {name}: {place} {how}.", up(&realm_name)))
            }
            "personal_union" => {
                if rs.len() < 2 {
                    return None;
                }
                let (one, two) = (realm(0), realm(1));
                let who = us.first().map_or_else(|| "one ruler".into(), |&u| self.ruler(u));
                Some(match text(f, "how") {
                    "formed" => format!("{} of {one}, of the house of {}, pressed a claim by marriage and took the throne of {two} too: two realms under one ruler.",
                        up(&who), if f["house"].is_null() { "?".into() } else { show(&f["house"]) }),
                    "merged" => format!("On the death of {who}, {two} was joined to {one}: the two crowns became one realm."),
                    _ => format!("With {who} gone, {one} and {two} parted, each to choose its own ruler."),
                })
            }
            "colony_founded" => {
                if rs.is_empty() || ss.is_empty() {
                    return None;
                }
                let home = if ss.len() > 1 { format!(" from {}", self.town_at(&ss, 1)) } else { String::new() };
                Some(format!("{} sent some {} settlers over the sea{home}, and founded {}, a colony some {} km away.",
                    up(&realm(0)), count(num(f, "people").unwrap_or(0.0)), self.town_at(&ss, 0),
                    count(num(f, "km").unwrap_or(0.0))))
            }
            "woods_felled" => Some(format!("The woods of {} had been felled: little but field and pasture was left where they stood.", realm(0))),
            "woods_returned" => Some(format!("Trees closed over old fields in {}, and the woods came back.", realm(0))),
            "woods_taken" => {
                let who = if f["people"].is_null() { "woodland folk".into() } else { show(&f["people"]) };
                Some(format!("{} cleared away the woods where {who} had lived.", realm(0)))
            }
            "raids_began" | "raid" => {
                let people = if f["people"].is_null() { "folk".to_string() } else { show(&f["people"]) };
                let who = if truthy(&f["tongue"]) { format!("{people} who speak {}", show(&f["tongue"])) } else { people };
                let dead = f["dead"].as_f64().unwrap_or(0.0);
                let cost = if dead != 0.0 { format!("{} died", count(dead)) } else { "the fields were burned".into() };
                let motive = text(f, "motive");
                if k == "raid" {
                    let why = match motive {
                        "hunger" => "Hungry raiders",
                        "felled woods" => "Raiders out of what was left of the woods",
                        _ => "Raiders",
                    };
                    return Some(format!("{why}, {who}, fell on {}; {cost}.", self.town_at(&ss, 0)));
                }
                let r = realm(0);
                let lead = match motive {
                    "hunger" => format!("Hunger drove bands of {who}, who bow to no ruler, to raid {r}"),
                    "felled woods" => format!("Driven from their woods, {who} began to raid {r}"),
                    _ => format!("Bands of {who}, who live by raiding and bow to no ruler, began to harry {r}"),
                };
                Some(format!("{lead}: they fell on {}, and {cost}.", self.town_at(&ss, 0)))
            }
            _ => None,
        }
    }

    fn near(&self, f: &Value) -> String {
        match f["near"].as_i64() {
            Some(n) if n >= 0 => format!(" near {}", self.town(Some(n))),
            _ => String::new(),
        }
    }

    fn towns_plain(&self, ss: &[usize]) -> String {
        let names: Vec<String> = ss.iter().map(|&i| self.town(Some(i as i64))).collect();
        let good: Vec<String> =
            names.iter().filter(|x| *x != "an unnamed settlement" && *x != "a place now unknown").cloned().collect();
        let mut names = if good.is_empty() { names } else { good };
        names.truncate(3);
        match names.len() {
            0 => "a town".into(),
            1 => names[0].clone(),
            n => format!("{} and {}", names[..n - 1].join(", "), names[n - 1]),
        }
    }

    /// The kinds of the round-5 contract, told plainly where their part gives no sentence.
    fn fallback(&self, a: &Value, k: &str) -> Option<String> {
        let f = &a["figures"];
        let ss = ids(&a["settlements"]);
        let rs = ids(&a["realms"]);
        let towns = |most: usize| join(&ss.iter().take(most).map(|&i| self.town(Some(i as i64))).collect::<Vec<_>>());
        let where_ = || {
            let t = towns(3);
            if t.is_empty() { String::new() } else { format!(" at {t}") }
        };
        let dead = |word: &str| match ["killed", "dead", "deaths"].iter().find_map(|k| f[*k].as_f64()) {
            Some(n) if n != 0.0 => format!("; about {} {word}", count(n)),
            _ => String::new(),
        };
        let realm0 = |cap: bool| {
            let t = rs.first().map_or_else(|| "a realm".to_string(), |&r| self.realm(r));
            if cap { up(&t) } else { t }
        };
        let tech = || {
            let v = if truthy(&f["tech"]) { &f["tech"] } else if truthy(&f["what"]) { &f["what"] } else { &Value::Null };
            if v.is_null() { "a new art".to_string() } else { show(v).replace('-', " ") }
        };
        Some(match k {
            "earthquake" => format!("An earthquake shook the land{}{}.", where_(), dead("were killed")),
            "eruption" => format!("A volcano erupted{}{}.", where_(), dead("were killed")),
            "flood" => format!("A great flood came{}{}.", where_(), dead("were killed")),
            "river_moved" => {
                let far = match num(f, "rows") {
                    Some(r) if r != 0.0 => format!(" across {} stretches of land", r as i64),
                    _ => String::new(),
                };
                format!("A river left its bed and found a new course{far}{}.", where_())
            }
            "sea_rose" | "sea_fell" => {
                let m = ["metres", "m"].iter().find_map(|k| f[*k].as_f64()).filter(|&m| m != 0.0);
                let by = m.map_or(String::new(), |m| format!(" by about {m:.1} m"));
                let lost = towns(3);
                format!("The sea {}{by}{}", if k == "sea_rose" { "rose" } else { "fell" },
                    if lost.is_empty() { ".".into() } else { format!(", reaching {lost}.") })
            }
            "plague" => {
                let what = if truthy(&f["name"]) { format!("The {}", show(&f["name"])) } else { "A plague".into() };
                format!("{what} broke out{}{}.", where_(), dead("died"))
            }
            "famine" => format!("Famine struck{}{}.", where_(), dead("starved")),
            "shortage" => {
                let good = if truthy(&f["good"]) { show(&f["good"]) } else { "food".into() };
                format!("A shortage of {} was felt{}.", good.replace('-', " "), where_())
            }
            "migration" => {
                let who = match num(f, "people") {
                    Some(n) if n != 0.0 => format!("About {} people", count(n)),
                    _ => "Many people".into(),
                };
                let names: Vec<String> = ss.iter().take(2).map(|&i| self.town(Some(i as i64))).collect();
                if names.len() == 2 {
                    format!("{who} left {} for {}.", names[0], names[1])
                } else {
                    format!("{who} moved away{}", match names.first() {
                        Some(n) => format!(" from {n}."),
                        None => " to new lands.".into(),
                    })
                }
            }
            "personal_union" => {
                if rs.len() >= 2 {
                    format!("{} and {} came under one ruler.", realm0(true), self.realm(nth(&rs, 1)))
                } else {
                    format!("{} was joined to another crown under one ruler.", realm0(true))
                }
            }
            "colony_founded" => {
                let t = towns(1);
                format!("{} founded a colony{}", realm0(true), if t.is_empty() { " across the water.".into() } else { format!(" at {t}.") })
            }
            "heir_named" => {
                let us = ids(&a["rulers"]);
                let who = us.first().map(|&u| format!("{} as ", self.ruler(u))).unwrap_or_default();
                format!("{} named {who}an heir to the throne.", realm0(true))
            }
            "discovery_realm" => format!("{} came to know {}.", realm0(true), tech()),
            "institution" => format!("{} took up {}.", realm0(true), tech()),
            _ => return None,
        })
    }

    // ── pieces ──
    fn first_ruler(&self, r: usize) -> String {
        match ids(&self.book.realm_at(r)["rulers"]).first() {
            Some(&u) => self.ruler(u),
            None => "its rulers".into(),
        }
    }

    fn cause_town(&self, a: &Value) -> Option<String> {
        ids(&a["causes"]).into_iter().find_map(|c| {
            let ss = ids(&self.book.log_at(c)["settlements"]);
            ss.first().map(|&s| self.town(Some(s as i64)))
        })
    }

    fn cause_event_name(&self, a: &Value) -> Option<String> {
        ids(&a["causes"]).into_iter().find_map(|c| {
            let ev = ids(&self.book.log.get(c)?["events"]);
            ev.first().and_then(|&e| self.event(e, false))
        })
    }

    fn war_why(&self, a: &Value) -> String {
        let b = self.realm_short(nth(&ids(&a["realms"]), 1));
        let wants: Vec<&str> = a["why"].as_array().into_iter().flatten().filter_map(Value::as_str).collect();
        let parts: Vec<String> = wants
            .iter()
            .map(|w| match *w {
                _ if w.starts_with("covets ") => format!("to have its {}", w[7..].replace('_', " ")),
                "other species" => "against a people of another kind".into(),
                "other faith" => "over faith".into(),
                "lost lands" => "to win back towns it had lost".into(),
                "turmoil" => format!("while {b} was in turmoil"),
                "rich neighbour" => format!("for the wealth of {b}"),
                "better arms" => "with better arms".into(),
                "feud" => "in an old feud between their rulers".into(),
                "plunder" => "to plunder a richer neighbour and make good a thin treasury".into(),
                "hire" => "emboldened by the hired swords a full treasury could buy".into(),
                "raid" => "to raid and plunder".into(),
                "expansion" => "in a bid for wider lands".into(),
                "felled woods" => "for the woods that had been cut down".into(),
                _ => String::new(),
            })
            .filter(|p| !p.is_empty())
            .collect();
        if wants.contains(&"stronger") && parts.is_empty() {
            return ", trusting in its greater strength".into();
        }
        match parts.len() {
            0 => String::new(),
            1 => format!(", {}", parts[0]),
            n => format!(", {} and {}", parts[..n - 1].join(", "), parts[n - 1]),
        }
    }

    fn grievance(&self, why: &Value) -> String {
        let parts: Vec<&str> = why
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(Value::as_str)
            .map(|w| match w {
                "other species" => "under rulers of another kind",
                "other faith" => "under rulers of another faith",
                "far from the capital" => "far from the capital",
                "turmoil" => "in a time of turmoil",
                "conquered" => "conquered not long before",
                _ => "",
            })
            .filter(|p| !p.is_empty())
            .collect();
        if parts.is_empty() { String::new() } else { format!(" ({})", parts.join(", ")) }
    }

    fn fall_why(&self, a: &Value) -> String {
        let mut kinds: Vec<String> = Vec::new();
        for c in ids(&a["causes"]) {
            let text = match text(&self.book.log_at(c), "kind") {
                "succession_crisis" => "a quarrel over the throne",
                "taken" => "lost towns",
                "battle" => "lost battles",
                "struck" => "plague and hard years",
                "crowned" => "a child on the throne",
                "realm_founded" => "towns breaking away",
                "rising" => "risings",
                "unrest" => "unrest",
                "ruler_died" => "the death of its ruler",
                "raids_began" => "raiders on its borders",
                _ => continue,
            };
            if !kinds.iter().any(|k| k == text) {
                kinds.push(text.into());
            }
        }
        let f = &a["figures"];
        if f["peak_towns"].as_f64().unwrap_or(0.0) >= 15.0 && f["towns"].as_f64().unwrap_or(0.0) >= 15.0 {
            kinds.push("its own great size".into());
        }
        if f["worn"].as_f64().unwrap_or(0.0) >= 0.6 {
            kinds.push("the slackness of a ruling class long in power".into());
        }
        if kinds.is_empty() { String::new() } else { format!(", worn down by {}", join(&kinds)) }
    }

    fn regime_text(&self, a: &Value) -> String {
        let f = &a["figures"];
        let realm = self.realm_short(nth(&ids(&a["realms"]), 0));
        let label = |id: &str| REGIMES.iter().find(|x| x.0 == id).map_or("", |x| x.1);
        let (old, new) = (label(text(f, "from")), label(text(f, "to")));
        let art = if new.starts_with(['a', 'e', 'i', 'o', 'u']) { "an" } else { "a" };
        let why = |w: &str| why_has(a, w);
        match text(f, "how") {
            "revolution" => format!("A revolution overthrew the {old} of {realm}; it became {art} {new}."),
            "coup" => format!("A strongman took power in {realm}: the {old} became {art} {new}."),
            "conquest" if why("empire") => format!("{realm}, grown too great to be ruled by assemblies, turned to {art} {new}."),
            "conquest" => format!("{realm}, swollen by conquest, remade itself as {art} {new}."),
            "forced" if why("too large") => format!("{realm} grew too large for its {old} and became {art} {new}."),
            "forced" if why("growth") => format!("{realm} grew beyond a chiefdom's reach and became {art} {new}."),
            "forced" => format!("{realm} lost the learning its {old} rested on and became {art} {new}."),
            _ => {
                let tail = if why("wealth") { " as its merchants grew rich" } else if why("new learning") { " as new learning spread" } else { "" };
                format!("{realm} reformed itself from {} {old} to {art} {new}{tail}.", art_of(old))
            }
        }
    }

    fn stance_text(&self, a: &Value) -> String {
        let f = &a["figures"];
        let realm = self.realm_short(nth(&ids(&a["realms"]), 0));
        let text = match text(f, "to") {
            "expansionist" => "turned to conquest and the gathering of lands",
            "isolationist" => "withdrew from its neighbours' quarrels",
            "colonialist" => "began to look overseas for lands to claim",
            "city_state" => "settled into the ways of a fortified trading city-state",
            "nomadic" => "took to the open land and the saddle",
            "neutral" => "gave up its settled aim",
            _ => "changed its aims",
        };
        let tail = if why_has(a, "after defeat") {
            ", after its defeat"
        } else if why_has(a, "too large") {
            ", having outgrown its old ways"
        } else {
            ""
        };
        format!("{realm} {text}{tail}.")
    }

    fn sundered(&self, a: &Value) -> String {
        let f = &a["figures"];
        let name = ids(&a["events"]).first().and_then(|&e| self.event(e, true)).unwrap_or_else(|| "The land moved".into());
        let towns: Vec<String> = ids(&a["settlements"]).iter().map(|&i| self.town(Some(i as i64))).collect();
        let area = count(num(f, "area_km2").unwrap_or(0.0));
        if text(f, "how") == "rise" {
            if !towns.is_empty() {
                return format!("{name}: land rose from the sea, and the drowned ruins of {} stood dry again.", join(&towns));
            }
            return self.pick(a, vec![format!("{name}: new land rose from the sea."),
                format!("{name}: the sea bed rose and became land.")]);
        }
        let lost = if towns.is_empty() { String::new() } else { format!(", taking {} with it", join(&towns)) };
        let (dead, fled) = (num(f, "deaths").unwrap_or(0.0), num(f, "fled").unwrap_or(0.0));
        let toll = if dead != 0.0 || fled != 0.0 {
            format!("; about {} died{}", count(dead), if fled != 0.0 { format!(" and {} fled", count(fled)) } else { String::new() })
        } else {
            String::new()
        };
        format!("{name}: about {area} km² of land sank beneath the sea{lost}{toll}.")
    }

    fn abandoned(&self, a: &Value) -> String {
        let f = &a["figures"];
        let town = self.town(ids(&a["settlements"]).first().map(|&s| s as i64));
        let named = || ids(&a["events"]).first().and_then(|&e| self.event(e, false));
        match text(f, "cause") {
            "drowned" => format!("{town} sank beneath the sea{}", named().map_or(".".into(), |n| format!(" in {n}."))),
            "destroyed" => format!("{town} was destroyed{}", named().map_or(".".into(), |n| format!(" by {n}."))),
            "blight" => {
                let shock = text(f, "shock");
                if matches!(shock, "sacked" | "razed") {
                    let by = ids(&a["causes"]).first().and_then(|&c| ids(&self.book.log_at(c)["realms"]).first().copied())
                        .map_or(String::new(), |r| format!(" by {}", self.realm_short(r)));
                    return format!("{town} lay deserted after it was {shock}{by}.");
                }
                match named() {
                    Some(n) => format!("{town}, emptied by {n}, was abandoned."),
                    None => format!("{town} was abandoned after hard years emptied it."),
                }
            }
            "country" => format!("{town} was abandoned as the people of the country around it died or moved away."),
            "soil" => format!("{town} was abandoned when its fields, farmed hard for generations, wore out."),
            "trade" => format!("{town} was abandoned when the trade that fed it fell away."),
            "fortune" => format!("{town} dwindled as its people drifted to other towns, and at last was abandoned."),
            _ => format!("{town} was abandoned."),
        }
    }

    /// Whether the world chronicle tells it (the small change of history is left to a realm's and a place's own).
    pub fn major(a: &Value) -> bool {
        let (k, f) = (text(a, "kind"), &a["figures"]);
        let dead = || f["dead"].as_array().into_iter().flatten().filter_map(Value::as_f64).sum::<f64>();
        match k {
            "mining" => {
                matches!(text(f, "what"), "invented" | "woke")
                    || (text(f, "what") == "hold" && truthy(&f["first"]))
                    || (text(f, "what") == "cave_in" && f["dead"].as_f64().unwrap_or(0.0) >= MINOR_CAVE_IN)
            }
            _ if MINOR.contains(&k) => {
                (k == "crowned" && matches!(text(f, "how"), "usurper" | "coup" | "claim"))
                    || (k == "command_void" && EVENT_WORDS.iter().any(|w| w.0 == text(&f["command"], "type")))
            }
            "ruler_died" => !MINOR_DEATHS.contains(&text(f, "how")),
            "struck" => f["loss"].as_f64().unwrap_or(0.0) >= MINOR_STRUCK,
            "battle" => dead() + f["civilians"].as_f64().unwrap_or(0.0) >= MINOR_BATTLE,
            "rising" => text(f, "outcome") != "crushed",
            "discovery_realm" => NOTABLE_TECHS.contains(&text(f, "tech")) && NOTABLE_HOW.contains(&text(f, "how")),
            _ => true,
        }
    }

    /// (id, year, kind, text) of the world's chronicle, or one realm's, oldest first, at most `most` of the latest.
    pub fn chronicle(&self, since: Option<i64>, until: Option<i64>, realm: Option<usize>, most: usize)
                     -> Vec<(usize, i64, String, String)> {
        let records: Vec<&Value> = match realm {
            Some(r) => self.book.about_realm(r).collect(),
            None => self.book.log.iter().collect(),
        };
        // the records that may be told, oldest first; a record that has no sentence is passed over, so the telling
        // goes from the newest back until `most` are told, and no sentence is made that would be cut off
        let mut chosen: Vec<(i64, usize, &Value)> = Vec::new();
        for a in records {
            let year = a["year"].as_i64().unwrap_or(0);
            if since.is_some_and(|s| year < s) || until.is_some_and(|u| year > u) {
                continue;
            }
            if realm.is_none() && !Self::major(a) {
                continue;
            }
            if realm.is_some() && matches!(text(a, "kind"), "founded" | "named") {
                continue;
            }
            chosen.push((year, a["id"].as_u64().unwrap_or(0) as usize, a));
        }
        chosen.sort_by_key(|x| (x.0, x.1));
        let mut out = Vec::new();
        for &(year, id, a) in chosen.iter().rev() {
            if most != 0 && out.len() >= most {
                break;
            }
            if let Some(t) = self.sentence(a) {
                out.push((id, year, text(a, "kind").to_string(), t));
            }
        }
        out.reverse();
        out
    }

    /// The lines of one settlement's story, oldest first.
    pub fn story(&self, i: usize) -> Vec<(usize, i64, String, String)> {
        let mut records: Vec<&Value> = self.book.about_town(i).collect();
        records.sort_by_key(|a| (a["year"].as_i64().unwrap_or(0), a["id"].as_u64().unwrap_or(0)));
        let mut lines = Vec::new();
        for a in records {
            if matches!(text(a, "kind"), "realm_fell" | "peace") && ids(&a["settlements"]).len() > 1 {
                continue;
            }
            if let Some(t) = self.sentence(a) {
                lines.push((a["id"].as_u64().unwrap_or(0) as usize, a["year"].as_i64().unwrap_or(0),
                    text(a, "kind").to_string(), t));
            }
        }
        lines
    }

    /// Events of the log that reached the town in the NEAR_YEARS before `year`:
    /// {event, year, type, text}.
    pub fn near_events(&self, i: usize, year: i64) -> Vec<Value> {
        const NEAR_YEARS: i64 = 150;
        let Some(&row) = self.book.town_rows.get(i) else { return Vec::new() };
        let mut out = Vec::new();
        for (k, e) in self.book.events.iter().enumerate() {
            let ey = e["year"].as_i64().unwrap_or(0);
            if !(year - NEAR_YEARS <= ey && ey <= year) {
                continue;
            }
            let hit = if text(e, "type") == "plague" {
                e["path"].as_array().is_some_and(|p| p.iter().any(|h| h["settlement"].as_u64() == Some(i as u64)))
            } else {
                let (a, b) = (self.book.xyz_at(row), self.book.xyz_at(e["row"].as_u64().unwrap_or(0) as usize));
                let dot = (a[0] * b[0] + a[1] * b[1] + a[2] * b[2]).clamp(-1.0, 1.0);
                6371.0 * crate::maths::acos(dot) <= e["radius_km"].as_f64().unwrap_or(0.0).max(30.0)
            };
            if hit {
                let deaths = e["effects"]["deaths"].as_f64().unwrap_or(0.0);
                let named = self.event(k, true).unwrap_or_default();
                let said = if deaths != 0.0 {
                    format!("{named} ({ey}) reached it; in all it killed about {}.", count(deaths))
                } else {
                    format!("{named} ({ey}) reached it.")
                };
                out.push(serde_json::json!({"event": e["id"], "year": ey, "type": text(e, "type"), "text": said}));
            }
        }
        out
    }

    /// Why a place is a ruin: the abandonment, the chain of causes behind it, and happenings round it before.
    pub fn why(&self, record: &Value, i: usize) -> Value {
        // breadth first, nearest causes first, each once, to depth 6
        let id = record["id"].as_u64().unwrap_or(0) as usize;
        let mut seen = vec![id];
        let mut chain: Vec<&Value> = vec![&self.book.log_at(id)];
        let mut edge = vec![id];
        for _ in 0..6 {
            let mut next = Vec::new();
            for &a in &edge {
                for c in ids(&self.book.log_at(a)["causes"]) {
                    if !seen.contains(&c) && c < self.book.log.len() {
                        seen.push(c);
                        chain.push(&self.book.log_at(c));
                        next.push(c);
                    }
                }
            }
            edge = next;
            if edge.is_empty() {
                break;
            }
        }
        let mut steps: Vec<(i64, usize, Value)> = Vec::new();
        for a in &chain[1..] {
            if let Some(t) = self.sentence(a) {
                let (y, k) = (a["year"].as_i64().unwrap_or(0), a["id"].as_u64().unwrap_or(0) as usize);
                steps.push((y, k, serde_json::json!({"id": k, "year": y, "kind": text(a, "kind"), "text": t})));
            }
        }
        steps.sort_by_key(|x| (x.0, x.1));
        let steps: Vec<Value> = steps.into_iter().map(|x| x.2).collect();
        let near = self.near_events(i, record["year"].as_i64().unwrap_or(0));
        let mut summary = self.sentence(record).unwrap_or_default();
        if !steps.is_empty() {
            let last: Vec<&str> = steps[steps.len().saturating_sub(4)..].iter().map(|s| text(s, "text")).collect();
            summary.push_str(&format!(" Behind it: {}", last.join(" ")));
        } else if !near.is_empty() {
            let last: Vec<&str> = near[near.len().saturating_sub(3)..].iter().map(|s| text(s, "text")).collect();
            summary.push_str(&format!(" Before that: {}", last.join(" ")));
        }
        serde_json::json!({"text": summary, "abandoned": {"id": record["id"], "year": record["year"],
            "cause": record["figures"].get("cause")}, "chain": steps, "nearby": near})
    }

    // ── reasons: a town's hard years, a realm's troubles ──
    fn spell(&self, year: i64) -> Option<String> {
        self.book.spells.iter().find(|&&(from, to, _)| from <= year && year <= to).map(|x| x.2.to_string())
    }

    /// The war realm r was in during `year`: (the other realm, the year it began).
    fn war_on(&self, r: usize, year: i64) -> Option<(usize, i64)> {
        let mut on: Vec<(usize, i64)> = Vec::new();
        for a in self.book.by_war.get(&r).into_iter().flatten().map(|&i| &self.book.log[i]) {
            let rs = ids(&a["realms"]);
            let k = text(a, "kind");
            if a["year"].as_i64().unwrap_or(0) > year || !matches!(k, "war" | "peace") || rs.len() != 2 {
                continue;
            }
            let other = if nth(&rs, 0) == r { nth(&rs, 1) } else { nth(&rs, 0) };
            if k == "war" {
                match on.iter_mut().find(|x| x.0 == other) {
                    Some(x) => x.1 = a["year"].as_i64().unwrap_or(0),
                    None => on.push((other, a["year"].as_i64().unwrap_or(0))),
                }
            } else {
                on.retain(|x| x.0 != other);
            }
        }
        on.retain(|&(o, _)| {
            let ended = &self.book.realm_at(o)["ended"];
            let end = if truthy(ended) { ended.as_i64().unwrap_or(year + 1) } else { year + 1 };
            end > year
        });
        on.into_iter().reduce(|best, x| if x.1 < best.1 { x } else { best })
    }

    fn hardship(&self, a: &Value) -> Vec<String> {
        let town = nth(&ids(&a["settlements"]), 0);
        let year = a["year"].as_i64().unwrap_or(0);
        let mut out: Vec<Option<String>> = Vec::new();
        for b in self.book.about_town(town) {
            let (f, k) = (&b["figures"], text(b, "kind"));
            let by = b["year"].as_i64().unwrap_or(0);
            let began = f["began"].as_i64().unwrap_or(by);
            let hazard = match k {
                "earthquake" => Some("an earthquake"),
                "flood" => Some("a great flood"),
                "eruption" => Some("a volcano's eruption"),
                "river_moved" => Some("the river shifting its bed"),
                "sea_rose" => Some("the sea rising"),
                _ => None,
            };
            if k == "famine" && began - 2 <= year && year <= by + 2 {
                out.push(Some(format!("famine{}", match text(f, "cause") {
                    "war" => " after war burned the fields",
                    "cold" => " after harvests failed in the cold",
                    "drought" => " after the rains failed",
                    "routes cut" => " with the roads cut",
                    _ => "",
                })));
            } else if k == "plague" && began - 2 <= year && year <= by + 2 {
                out.push(Some(if truthy(&f["name"]) { show(&f["name"]) } else { "plague".into() }));
            } else if k == "shortage" && (by - year).abs() <= NEAR {
                let good = if !f["good"].is_null() { show(&f["good"]) } else if !f["staple"].is_null() { show(&f["staple"]) } else { "grain".into() };
                out.push(Some(format!("a lack of {}", good.replace('_', " "))));
            } else if let Some(h) = hazard.filter(|_| (by - year).abs() <= NEAR) {
                out.push(Some(h.into()));
            }
        }
        out.push(self.spell(year));
        if let Some(&r) = ids(&a["realms"]).first() {
            if self.war_on(r, year).is_some() && !out.iter().flatten().any(|x| x.contains("war")) {
                out.push(Some("war".into()));
            }
        }
        once(out)
    }

    /// What had turned a realm against its ruler (or split it) by `year`: the recorded strains first.
    fn troubles(&self, r: usize, year: i64, causes: Vec<usize>) -> Vec<String> {
        let log = &self.book.log;
        let mut out: Vec<Option<String>> = Vec::new();
        let mut todo = causes;
        let mut seen: Vec<usize> = Vec::new();
        while !todo.is_empty() {
            let i = todo.remove(0);
            if i >= log.len() || seen.contains(&i) {
                continue;
            }
            seen.push(i);
            let c = &log[i];
            let (k, rs, ss) = (text(c, "kind"), ids(&c["realms"]), ids(&c["settlements"]));
            let town = ss.first().map(|&s| self.town(Some(s as i64)));
            match k {
                "coup" | "ruler_died" => todo.extend(ids(&c["causes"])),
                "battle" if rs.len() == 2 => {
                    let foe = self.realm_short(if nth(&rs, 0) == r { nth(&rs, 1) } else { nth(&rs, 0) });
                    let lost = c["figures"]["winner"].as_u64() != Some(r as u64);
                    out.push(Some(if lost { format!("defeat in war with {foe}") } else { format!("the cost of war with {foe}") }));
                }
                "taken" if rs.len() == 2 => out.push(Some(if nth(&rs, 1) == r {
                    format!("the loss of {} to {}", town.unwrap_or_default(), self.realm_short(nth(&rs, 0)))
                } else {
                    format!("the cost of war with {}", self.realm_short(nth(&rs, 1)))
                })),
                "sacked" | "razed" if town.is_some() => out.push(Some(format!("the {} of {}",
                    if k == "sacked" { "sack" } else { "razing" }, town.unwrap_or_default()))),
                "struck" if !ss.is_empty() => {
                    let why = self.hardship(c);
                    let town = town.unwrap_or_default();
                    out.push(Some(match why.first() {
                        Some(w) => format!("{w} at {town}"),
                        None => format!("hard years at {town}"),
                    }));
                }
                "succession_crisis" => out.push(Some("a quarrel over the throne".into())),
                "crowned" if text(&c["figures"], "how") == "child" => out.push(Some("rule by regents for a child".into())),
                "rising" if town.is_some() => out.push(Some(format!("revolt at {}", town.unwrap_or_default()))),
                "defection" if town.is_some() && rs.len() > 1 => out.push(Some(format!("{} going over to {}",
                    town.unwrap_or_default(), self.realm_short(nth(&rs, 1))))),
                "unrest" => out.push(Some("a wave of unrest".into())),
                _ => {}
            }
        }
        if let Some((other, began)) = self.war_on(r, year) {
            if year - began >= WAR_LONG {
                out.push(Some(format!("a war with {} that had dragged on for {} years", self.realm_short(other), year - began)));
            }
        }
        for a in self.book.about_realm(r) {
            let y = a["year"].as_i64().unwrap_or(0);
            if year - STRAIN_YEARS <= y && y <= year {
                match text(a, "kind") {
                    "famine" => out.push(Some("famine".into())),
                    "bankruptcy" => out.push(Some("an empty treasury".into())),
                    _ => {}
                }
            }
        }
        once(out)
    }

    /// What people had against a ruler themself.
    fn faults(&self, rid: usize) -> Vec<String> {
        let t = &self.book.ruler_at(rid)["traits"];
        let mut out = Vec::new();
        if t["cruelty"].as_f64().unwrap_or(0.5) > 0.7 {
            out.push("cruelty".to_string());
        }
        if t["justice"].as_f64().unwrap_or(0.5) < 0.3 {
            out.push("unfair dealing".into());
        }
        if t["ability"].as_f64().unwrap_or(0.5) < 0.3 {
            out.push("weak and muddled rule".into());
        }
        out
    }

    /// The sentences that follow "X was overthrown": why.
    fn overthrow(&self, a: &Value) -> String {
        let (r, rid) = (nth(&ids(&a["realms"]), 0), nth(&ids(&a["rulers"]), 0));
        let mut said = Vec::new();
        let had = self.troubles(r, a["year"].as_i64().unwrap_or(0), ids(&a["causes"]));
        if !had.is_empty() {
            said.push(format!("The realm had suffered {}.", join(&had)));
        }
        let own = self.faults(rid);
        if !own.is_empty() {
            said.push(format!("Many had come to hate their {}.", join(&own)));
        }
        if said.is_empty() {
            said.push("No great grievance is recorded: rivals simply wanted the throne.".into());
        }
        format!(" {}", said.join(" "))
    }

    fn coup(&self, a: &Value) -> String {
        let f = &a["figures"];
        let motive = if truthy(&f["motive"]) { text(f, "motive") } else if why_has(a, "ambition") { "ambition" } else { "" };
        let motive = match motive {
            "grudge" => Some("to settle an old grudge"),
            "envy" => Some("out of envy"),
            "treachery" => Some("by treachery"),
            "greed" => Some("out of greed"),
            "pride" => Some("believing no one fitter to rule"),
            "ambition" => Some("out of ambition"),
            _ => None,
        };
        let had = self.troubles(nth(&ids(&a["realms"]), 0), a["year"].as_i64().unwrap_or(0), ids(&a["causes"]));
        let own = ids(&a["rulers"]).first().map(|&u| self.faults(u)).unwrap_or_default();
        let mut said = Vec::new();
        if let Some(m) = motive {
            said.push(format!("{} acted {m}.", show(&f["who"])));
        }
        if !had.is_empty() {
            said.push(format!("Discontent was ripe after {}.", join(&had)));
        }
        if !own.is_empty() {
            said.push(format!("Few would defend a ruler known for {}.", join(&own)));
        }
        if said.is_empty() { String::new() } else { format!(" {}", said.join(" ")) }
    }
}

fn why_has(a: &Value, w: &str) -> bool {
    a["why"].as_array().is_some_and(|l| l.iter().any(|x| x.as_str() == Some(w)))
}

fn killed(f: &Value) -> String {
    let k = f["killed"].as_i64().unwrap_or(0);
    if k >= 50 { format!("some {} died", commas(k)) } else { "few died".into() }
}

fn ruined(f: &Value) -> String {
    match f["settlements_destroyed"].as_i64().unwrap_or(0) {
        0 => String::new(),
        1 => " and a town was laid in ruins".into(),
        n => format!(" and {n} towns were laid in ruins"),
    }
}

fn landchange(a: &Value) -> String {
    let f = &a["figures"];
    let lat = f["lat"].as_f64().unwrap_or(0.0);
    let side = if lat >= 0.0 { "north" } else { "south" };
    let where_ = if lat.abs() >= 62.0 {
        format!("the far {side}")
    } else if lat.abs() >= 40.0 {
        format!("the cold {side}")
    } else {
        "the high mountains".into()
    };
    let km2 = commas(f["km2"].as_f64().unwrap_or(0.0) as i64);
    match text(a, "kind") {
        "glacier_advance" => format!("The ice came on in {where_}: some {km2} square kilometres more lay under it."),
        "glacier_retreat" => format!("The ice drew back in {where_}, and about {km2} square kilometres of ground lay bare again."),
        "delta_grown" => format!("A great river built out its delta: some {km2} square kilometres of new land at its mouth in the last century."),
        _ => format!("The sea wore away the soft coast: about {km2} square kilometres of shore gave way."),
    }
}
