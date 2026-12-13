//! Export a region for a game (legacy/python/histsim/export_region.py, export_text.py, export_tales.py, export_map.py): a circle on the
//! map at a year of the history, as one zip of plain files a game master can prepare a session from: README.md,
//! gazetteer.md, realms.md, peoples.md, timeline.md, names.md, rumours.md, map.svg and region.json.
//!
//! This file gathers the facts (`Region`); region_story.rs tells the history, region_text.rs writes the text files,
//! region_tales.rs coins names and tells rumours, region_map.rs draws the map. Everything is read from the history;
//! nothing is invented except the coined names (marked so) and the distortions of the rumours (each stated in their key).
//! Read only: the history is never changed. The same history, year and circle give the same bytes.

use std::collections::{BTreeMap, BTreeSet, HashMap};

use serde_json::{json, Map, Value};

use crate::chronicle::{Book, Teller};
use crate::engine::Engine;
use crate::frames::Frame;

pub use crate::maths::EARTH_KM;
const SMALLEST_KM: f64 = 20.0;
const LARGEST_KM: f64 = 2500.0;
pub const TOWNS_IN_FULL: usize = 30;
pub const RUINS_IN_FULL: usize = 25;
pub const FOOT_KM_DAY: f64 = 30.0;
pub const SAIL_KM_DAY: f64 = 80.0;
pub const GOODS_KM: f64 = 60.0;
pub const RIVER_MIN: f64 = 150.0;
const SNAP_KM: f64 = 5.0;
const RIVER_STEP_KM: f64 = 10.0;
pub const COMPASS: [&str; 8] = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"];
pub const SEA_STAGES: [&str; 4] = ["rafts", "boats", "sailing ships", "ocean-going ships"];

// ── small helpers ──────────────────────────────────────────────────────────────────────────────────────────────
/// Reading a JSON object as Python reads a dict.
pub trait J {
    fn i(&self, k: &str) -> i64;
    fn f(&self, k: &str) -> f64;
    fn s(&self, k: &str) -> &str;
    /// present and not null
    fn ok(&self, k: &str) -> bool;
    /// present, not null, not zero, not empty, not false
    fn yes(&self, k: &str) -> bool;
    fn v(&self, k: &str) -> &[Value];
    fn ids(&self, k: &str) -> Vec<i64>;
}

impl J for Value {
    fn i(&self, k: &str) -> i64 {
        self[k].as_i64().or_else(|| self[k].as_f64().map(|x| x as i64)).unwrap_or(0)
    }
    fn f(&self, k: &str) -> f64 {
        self[k].as_f64().unwrap_or(0.0)
    }
    fn s(&self, k: &str) -> &str {
        self[k].as_str().unwrap_or("")
    }
    fn ok(&self, k: &str) -> bool {
        !self[k].is_null()
    }
    fn yes(&self, k: &str) -> bool {
        match &self[k] {
            Value::Null => false,
            Value::Bool(b) => *b,
            Value::Number(n) => n.as_f64().is_some_and(|x| x != 0.0),
            Value::String(s) => !s.is_empty(),
            Value::Array(a) => !a.is_empty(),
            Value::Object(o) => !o.is_empty(),
        }
    }
    fn v(&self, k: &str) -> &[Value] {
        self[k].as_array().map_or(&[][..], |a| a.as_slice())
    }
    fn ids(&self, k: &str) -> Vec<i64> {
        self.v(k).iter().filter_map(Value::as_i64).collect()
    }
}

pub fn unit(lat: f64, lon: f64) -> [f64; 3] {
    let (la, lo) = (lat.to_radians(), lon.to_radians());
    [la.cos() * lo.cos(), la.cos() * lo.sin(), la.sin()]
}

pub fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

/// Great-circle km between two unit vectors (by the chord, which keeps short distances exact).
pub fn km_between(a: [f64; 3], b: [f64; 3]) -> f64 {
    let chord = ((a[0] - b[0]).powi(2) + (a[1] - b[1]).powi(2) + (a[2] - b[2]).powi(2)).sqrt();
    2.0 * EARTH_KM * (chord / 2.0).min(1.0).asin()
}

pub fn bearing(lat1: f64, lon1: f64, lat2: f64, lon2: f64) -> f64 {
    let (p1, p2, dl) = (lat1.to_radians(), lat2.to_radians(), (lon2 - lon1).to_radians());
    let y = dl.sin() * p2.cos();
    let x = p1.cos() * p2.sin() - p1.sin() * p2.cos() * dl.cos();
    (y.atan2(x).to_degrees() + 360.0).rem_euclid(360.0)
}

pub fn compass(degrees: f64) -> &'static str {
    COMPASS[((degrees + 22.5) / 45.0).floor() as i64 as usize % 8]
}

pub fn latlon(lat: f64, lon: f64) -> String {
    format!("{:.2}° {}, {:.2}° {}", lat.abs(), if lat >= 0.0 { "N" } else { "S" }, lon.abs(), if lon >= 0.0 { "E" } else { "W" })
}

fn grouped(n: i64) -> String {
    let s = n.abs().to_string();
    let mut out = String::new();
    for (i, c) in s.chars().enumerate() {
        if i > 0 && (s.len() - i) % 3 == 0 {
            out.push(',');
        }
        out.push(c);
    }
    if n < 0 { format!("-{out}") } else { out }
}

/// A number as people say it: 1,234 -> 1,200; 56 -> 56.
pub fn count(x: f64) -> String {
    let n = x.round_ties_even() as i64;
    let to = |step: f64| ((n as f64) / step).round_ties_even() as i64 * step as i64;
    grouped(if n < 100 { n } else if n < 1000 { to(10.0) } else if n < 100_000 { to(100.0) } else { to(1000.0) })
}

pub fn years(n: i64) -> String {
    format!("{n} year{}", if n != 1 { "s" } else { "" })
}

pub fn join(parts: &[String]) -> String {
    let parts: Vec<&String> = parts.iter().filter(|p| !p.is_empty()).collect();
    match parts.len() {
        0 => String::new(),
        1 => parts[0].clone(),
        n => format!("{} and {}", parts[..n - 1].iter().map(|s| s.as_str()).collect::<Vec<_>>().join(", "), parts[n - 1]),
    }
}

pub fn upper(text: &str) -> String {
    let mut c = text.chars();
    c.next().map(|f| f.to_uppercase().collect::<String>()).unwrap_or_default() + c.as_str()
}

pub fn lower_first(text: &str) -> String {
    let mut c = text.chars();
    c.next().map(|f| f.to_lowercase().collect::<String>()).unwrap_or_default() + c.as_str()
}

pub fn plain(kind: &str) -> String {
    kind.replace('_', " ")
}

pub fn esc(s: &str) -> String {
    s.replace('&', "&amp;").replace('<', "&lt;").replace('>', "&gt;")
}

pub fn unrest_word(x: f64) -> &'static str {
    if x < 0.2 { "calm" } else if x < 0.45 { "uneasy" } else if x < 0.75 { "troubled" } else { "close to breaking" }
}

fn koppen_words(code: &str) -> String {
    let known = [("Af", "tropical rainforest"), ("Am", "monsoon forest"), ("Aw", "tropical grassland with a dry season"),
        ("As", "tropical grassland with a dry season"), ("BWh", "hot desert"), ("BWk", "cold desert"), ("BSh", "hot steppe"),
        ("BSk", "cold steppe"), ("Cfa", "warm wet land"), ("Cfb", "mild, rainy land"), ("Cfc", "cool, rainy coast"),
        ("Csa", "land of hot dry summers"), ("Csb", "land of warm dry summers"), ("Csc", "cool land of dry summers"),
        ("Cwa", "warm land of dry winters"), ("Cwb", "highland of dry winters"), ("Cwc", "cool highland of dry winters"),
        ("ET", "tundra"), ("EF", "ice")];
    if let Some(x) = known.iter().find(|k| k.0 == code) {
        return x.1.into();
    }
    if code.starts_with('D') {
        let last = code.chars().last().unwrap_or('a');
        return if "cd".contains(last) { "cold northern forest" } else if "ab".contains(last) { "land of cold winters and warm summers" } else { "land of cold winters" }.into();
    }
    code.into()
}

pub fn median(mut v: Vec<f64>) -> Option<f64> {
    if v.is_empty() {
        return None;
    }
    v.sort_by(f64::total_cmp);
    Some((v[(v.len() - 1) / 2] + v[v.len() / 2]) / 2.0)
}

/// Python's `round(x, 4)` on the floats of the data file; non-finite numbers are null.
fn tidy(x: Value) -> Value {
    match x {
        Value::Number(n) if n.is_f64() => {
            let f = n.as_f64().unwrap_or(0.0);
            if !f.is_finite() { Value::Null } else { json!((f * 1e4).round_ties_even() / 1e4) }
        }
        Value::Array(a) => Value::Array(a.into_iter().map(tidy).collect()),
        Value::Object(o) => Value::Object(o.into_iter().map(|(k, v)| (k, tidy(v))).collect()),
        other => other,
    }
}

// ── the river lines of the circle ──────────────────────────────────────────────────────────────────────────────
/// The world's river lines that come near the circle, with points added so that none is more than RIVER_STEP_KM from
/// the next; kept for the map too.
#[derive(Default)]
pub struct RiverPoints {
    pub lat: Vec<f64>,
    pub lon: Vec<f64>,
    pub flow: Vec<f64>,
    pub start: Vec<usize>,
    pub xyz: Vec<[f64; 3]>,
}

// ── the facts ──────────────────────────────────────────────────────────────────────────────────────────────────
/// A place that anchors a description (the region's chief town, or the town it is named for).
#[derive(Clone, Copy)]
pub struct Anchor {
    pub id: usize,
    pub row: usize,
}

pub struct Region<'a> {
    pub e: &'a Engine<'a>,
    pub f: &'a Frame,
    pub book: Book,
    pub lat: f64,
    pub lon: f64,
    pub radius: f64,
    pub centre: [f64; 3],
    pub asked: i64,
    pub now: i64,
    pub year: i64,
    pub present: bool,
    pub kingdoms: bool,
    pub km: Vec<f64>,
    pub rows: Vec<usize>,
    pub inside: Vec<bool>,
    /// people per species over the rows of the circle
    pub pop: Vec<f64>,
    pub people: f64,
    pub events: Vec<Value>,
    pub names: BTreeSet<String>,
    pub owner_of: HashMap<usize, i64>,
    pub towns: Vec<Value>,
    pub ruins: Vec<Value>,
    pub region_towns_ever: BTreeSet<i64>,
    pub chief: Option<usize>,
    pub anchor: Option<Anchor>,
    pub alias: HashMap<i64, String>,
    pub land: Value,
    pub river_pts: RiverPoints,
    pub rivers: Vec<Value>,
    pub landmarks: Vec<Value>,
    pub realms: Vec<Value>,
    pub languages: Vec<Value>,
    pub species_facts: Vec<Value>,
    pub faiths: Vec<Value>,
    pub happened: Vec<Value>,
    pub ages: Vec<Value>,
    pub tensions: Vec<Value>,
    pub routes: Vec<Value>,
    pub hooks: Vec<Value>,
    pub species: Vec<String>,
    pub(crate) reach: f64,
    pub frames: BTreeMap<i64, std::sync::Arc<Frame>>,
}

impl<'a> Region<'a> {
    pub fn new(e: &'a Engine<'a>, f: &'a Frame, frames: BTreeMap<i64, std::sync::Arc<Frame>>, lat: f64, lon: f64, radius: f64, asked: Option<i64>) -> Result<Region<'a>, String> {
        check_circle(lat, lon, radius)?;
        let lon = (lon + 180.0).rem_euclid(360.0) - 180.0;
        let centre = unit(lat, lon);
        let ground = &f.ground;
        let size = e.world.size;
        let km: Vec<f64> = (0..size).map(|r| EARTH_KM * dot(e.world.xyz[r], centre).clamp(-1.0, 1.0).acos()).collect();
        let rows: Vec<usize> = (0..size).filter(|&r| km[r] <= radius && !ground.drowned[r]).collect();
        if rows.is_empty() {
            return Err("there is no land in that circle".into());
        }
        let inside: Vec<bool> = km.iter().map(|&k| k <= radius).collect();
        let species: Vec<String> = e.scenario.species.iter().map(|s| s.name.clone()).collect();
        let nrows = f.rows();
        let mut pop = vec![0.0; species.len()];
        for (s, p) in pop.iter_mut().enumerate() {
            *p = rows.iter().map(|&r| f64::from(f.pop[s * nrows + r])).sum();
        }
        let people: f64 = pop.iter().sum();
        let mut book = (*e.book()).clone();
        // the chronicle's sentences as of the year of the export: no by-names earned after it
        for r in book.rulers.iter_mut() {
            let ended = if r["died"].is_null() { r["reign_end"].as_i64() } else { r["died"].as_i64() };
            if r["epithet"].is_string() && !ended.is_some_and(|x| x <= f.year) {
                r["epithet"] = Value::Null;
            }
        }
        let events: Vec<Value> = book.events.iter().filter(|x| x.i("year") <= f.year).cloned().collect();
        let names: BTreeSet<String> = e.town_names.iter().flatten().map(|n| n.name.clone()).filter(|n| !n.is_empty()).collect();
        let mut r = Region {
            frames, e, f, book, lat, lon, radius, centre, asked: asked.unwrap_or(e.year), now: e.year, year: f.year,
            present: f.year == e.year, kingdoms: e.realms.enabled && f.realms.is_some(), km, rows, inside, pop, people,
            events, names, owner_of: HashMap::new(), towns: Vec::new(), ruins: Vec::new(), region_towns_ever: BTreeSet::new(),
            chief: None, anchor: None, alias: HashMap::new(), land: Value::Null, river_pts: RiverPoints::default(),
            rivers: Vec::new(), landmarks: Vec::new(), realms: Vec::new(), languages: Vec::new(), species_facts: Vec::new(),
            faiths: Vec::new(), happened: Vec::new(), ages: Vec::new(), tensions: Vec::new(), routes: Vec::new(),
            hooks: Vec::new(), species, reach: 20.0,
        };
        r.gather();
        Ok(r)
    }

    pub fn asked_year(&self) -> i64 {
        self.asked
    }

    // ── reading the history ──
    pub fn teller(&self) -> Teller<'_> {
        Teller::new(&self.book)
    }

    pub fn row_km(&self, a: usize, b: usize) -> f64 {
        km_between(self.e.world.xyz[a], self.e.world.xyz[b])
    }

    pub fn lat_of(&self, row: usize) -> f64 {
        self.e.world.lat[row]
    }

    pub fn lon_of(&self, row: usize) -> f64 {
        self.e.world.lon[row]
    }

    pub fn place_row(&self, i: i64) -> Option<usize> {
        usize::try_from(i).ok().and_then(|i| self.e.settlements.towns.get(i as usize)).map(|t| t.row)
    }

    pub fn title(&self) -> String {
        if let Some(h) = self.heart() {
            return format!("The country round {}", self.town_name(self.towns[h].i("id")));
        }
        let near = (0.35 * self.radius).max(40.0);
        if let Some(t) = self.ruins.iter().find(|t| t.f("east_km").hypot(t.f("north_km")) <= near) {
            return format!("The country round the ruins of {}", self.town_name(t.i("id")));
        }
        format!("The land at {}", latlon(self.lat, self.lon))
    }

    /// The town the region is named for, and placed from.
    pub fn heart(&self) -> Option<usize> {
        let near = (0.35 * self.radius).max(40.0);
        self.towns.iter().position(|t| t.f("east_km").hypot(t.f("north_km")) <= near)
    }

    pub fn ruler_name(&self, rid: i64) -> String {
        let Some(ruler) = usize::try_from(rid).ok().and_then(|k| self.book.rulers.get(k)) else { return "an unknown ruler".into() };
        let mut name = ruler.s("name").to_string();
        let number = if ruler.ok("number") { ruler.i("number") } else { 1 };
        if number > 1 {
            const ROMAN: [&str; 13] = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"];
            name += " ";
            name += &if (number as usize) < ROMAN.len() { ROMAN[number as usize].to_string() } else { number.to_string() };
        }
        let ended = if ruler.ok("died") { ruler["died"].as_i64() } else { ruler["reign_end"].as_i64() };
        if ruler["epithet"].is_string() && ended.is_some_and(|x| x <= self.year) {
            name += " ";
            name += ruler.s("epithet");
        }
        name
    }

    /// An annal as a sentence: the chronicle's own, or plainly from its fields for a kind it does not tell.
    pub fn sentence(&self, record: &Value) -> String {
        self.teller().sentence(record).filter(|t| !t.is_empty()).unwrap_or_else(|| self.plain_annal(record))
    }

    pub fn plain_annal(&self, a: &Value) -> String {
        let what = upper(&plain(if a.ok("kind") { a.s("kind") } else { "happening" }));
        let towns: Vec<String> = a.ids("settlements").iter().take(4).map(|&i| self.town_name(i)).collect();
        let realms: Vec<String> = a.ids("realms").iter().take(3).map(|&r| self.realm_name(r, true)).collect();
        let rulers: Vec<String> = a.ids("rulers").iter().take(2).filter(|&&x| x >= 0 && (x as usize) < self.book.rulers.len()).map(|&x| self.ruler_name(x)).collect();
        let mut bits = Vec::new();
        if !towns.is_empty() {
            bits.push(format!("at {}", join(&towns)));
        }
        if !realms.is_empty() {
            bits.push(format!("touching {}", join(&realms)));
        }
        if !rulers.is_empty() {
            bits.push(format!("in the days of {}", join(&rulers)));
        }
        let mut text = what + &if bits.is_empty() { String::new() } else { format!(" {}", bits.join(", ")) };
        let fig = &a["figures"];
        if let Some(dead) = ["killed", "dead", "deaths"].iter().find_map(|k| fig[*k].as_f64()) {
            if dead != 0.0 {
                text += &format!("; about {} died", count(dead));
            }
        }
        text + "."
    }

    /// An event's name; where the history named it for a made-up place though a town stood within 80 km then (magic and
    /// risings are named so), named for that town instead.
    pub fn event_title(&self, e: &Value) -> String {
        let name = if e.yes("name") { e.s("name").to_string() } else { upper(&plain(if e.ok("type") { e.s("type") } else { "happening" })) };
        let Some(row) = self.event_row(e) else { return name };
        let made = self.e.events.place_name(row);
        if made.is_empty() || !name.ends_with(&format!(" {made}")) || name.ends_with(&format!("Mount {made}")) || self.names.contains(&made) {
            return name;
        }
        match self.town_then(row, if e.ok("year") { e.i("year") } else { self.year }, 80.0) {
            Some(town) => format!("{}{town}", &name[..name.len() - made.len()]),
            None => name,
        }
    }

    /// The name of the settlement lived in in `year` nearest a row, if within `most_km`.
    fn town_then(&self, row: usize, year: i64, most_km: f64) -> Option<String> {
        let mut best: Option<(f64, usize)> = None;
        for (i, t) in self.e.settlements.towns.iter().enumerate() {
            if t.founded <= year && (t.abandoned < 0 || t.abandoned > year) {
                let d = self.row_km(t.row, row);
                if best.is_none_or(|b| d < b.0) {
                    best = Some((d, i));
                }
            }
        }
        let (d, i) = best?;
        (d <= most_km && self.has_name(i)).then(|| self.town_name(i as i64))
    }

    pub fn has_name(&self, i: usize) -> bool {
        self.e.town_names.get(i).is_some_and(|n| n.as_ref().is_some_and(|n| !n.name.is_empty()))
    }

    pub fn event_name(&self, e: &Value, start: bool) -> String {
        let name = self.event_title(e);
        let name = if !name.starts_with("The ") && !start {
            let first = name.split_whitespace().next().unwrap_or("");
            if name.chars().next().is_some_and(char::is_uppercase) && ["Rumbling", "Eruption", "Great", "Cataclysm"].contains(&first) {
                format!("the {}", lower_first(&name))
            } else {
                name
            }
        } else {
            name
        };
        if start { upper(&name) } else { name }
    }

    pub fn event_row(&self, e: &Value) -> Option<usize> {
        if let Some(row) = e["row"].as_u64() {
            if (row as usize) < self.e.world.size {
                return Some(row as usize);
            }
        }
        if e.ok("lat") && e.ok("lon") {
            let p = unit(e.f("lat"), e.f("lon"));
            return (0..self.e.world.size).max_by(|&a, &b| dot(self.e.world.xyz[a], p).total_cmp(&dot(self.e.world.xyz[b], p)));
        }
        None
    }

    /// Whether an event of the log reached this region.
    pub fn touches(&self, e: &Value) -> bool {
        let path = e.v("path");
        if !path.is_empty() {
            return path.iter().any(|p| {
                p["settlement"].as_i64().is_some_and(|s| self.region_towns_ever.contains(&s))
                    || p["row"].as_u64().is_some_and(|r| (r as usize) < self.e.world.size && self.inside[r as usize])
            });
        }
        let rows = e.v("rows");
        if !rows.is_empty() {
            return rows.iter().any(|r| r.as_u64().is_some_and(|r| (r as usize) < self.e.world.size && self.inside[r as usize]));
        }
        let far = if e.ok("lat") && e.ok("lon") {
            km_between(unit(e.f("lat"), e.f("lon")), self.centre)
        } else {
            match self.event_row(e) {
                Some(row) => self.km[row],
                None => return false,
            }
        };
        far <= self.radius + e.f("radius_km").max(30.0)
    }

    // ── names ──
    pub fn town_name(&self, i: i64) -> String {
        let Ok(k) = usize::try_from(i) else { return "a place now unknown".into() };
        if k >= self.e.settlements.towns.len() {
            return "a place now unknown".into();
        }
        if let Some(a) = self.alias.get(&i) {
            return a.clone();
        }
        self.e.town_names.get(k).and_then(|n| n.as_ref()).map(|n| n.name.clone()).filter(|n| !n.is_empty()).unwrap_or_else(|| "an unnamed settlement".into())
    }

    /// "the kingdom of X": city-state, kingdom or empire as the realm stood in the year.
    pub fn realm_name(&self, r: i64, the: bool) -> String {
        let Some(realm) = usize::try_from(r).ok().and_then(|k| self.e.realms.realms.get(k)) else { return "an unknown realm".into() };
        let kind = match realm.titles.iter().take_while(|t| t.0 <= self.year).last().or(realm.titles.first()) {
            Some(t) => t.1.as_str(),
            None => if realm.peak_towns <= 1 { "city" } else if realm.peak_towns >= 25 { "empire" } else { "kingdom" },
        };
        let kind = if kind == "city" { "city-state" } else { kind };
        format!("{}{kind} of {}", if the { "the " } else { "" }, realm.name)
    }

    pub fn faith_name(&self, f: i64) -> String {
        match usize::try_from(f).ok().and_then(|k| self.e.realms.belief.faiths.get(k)) {
            Some(x) => format!("the {} faith", x.name),
            None => "no faith".into(),
        }
    }

    pub fn language_name(&self, lid: i64) -> String {
        usize::try_from(lid).ok().and_then(|k| self.e.tongues.languages.get(k)).map_or_else(|| "an unknown tongue".into(), |l| l.name.clone())
    }

    /// 'at Kalimar', 'near Kalimar' or 'about 120 km north-east of Kalimar', by the nearest town of the region (or ruin);
    /// before that town was founded, 'where Kalimar now stands'.
    pub fn where_(&self, row: Option<usize>, year: Option<i64>) -> String {
        let Some(row) = row else { return "somewhere".into() };
        let places: Vec<&Value> = if self.towns.is_empty() { self.ruins.iter().collect() } else { self.towns.iter().collect() };
        let Some(best) = places.iter().min_by(|a, b| {
            self.row_km(row, a.i("row") as usize).total_cmp(&self.row_km(row, b.i("row") as usize)).then(a.i("id").cmp(&b.i("id")))
        }) else {
            return format!("at {}", latlon(self.lat_of(row), self.lon_of(row)));
        };
        let later = year.is_some_and(|y| y < best.i("founded"));
        self.relative(row, best.i("row") as usize, &self.town_name(best.i("id")), later, !best.ok("people"))
    }

    pub fn relative(&self, row: usize, anchor_row: usize, anchor_name: &str, later: bool, ruin: bool) -> String {
        let km = self.row_km(row, anchor_row);
        if km < 25.0 {
            if later {
                return format!("{}where {anchor_name} {}", if km < 1.0 { "" } else { "near " }, if ruin { "later stood" } else { "now stands" });
            }
            return if km < 1.0 { format!("at {anchor_name}") } else { format!("near {anchor_name}") };
        }
        let way = compass(bearing(self.lat_of(anchor_row), self.lon_of(anchor_row), self.lat_of(row), self.lon_of(row)));
        format!("about {} km {way} of {anchor_name}", count(km))
    }

    /// Azimuthal equidistant, centred on the circle: (east, north) in km (the map's frame).
    pub fn project(&self, lat: f64, lon: f64) -> (f64, f64) {
        let p = unit(lat, lon);
        let c = dot(p, self.centre).clamp(-1.0, 1.0).acos();
        if c < 1e-12 {
            return (0.0, 0.0);
        }
        let az = bearing(self.lat, self.lon, lat, lon).to_radians();
        (EARTH_KM * c * az.sin(), EARTH_KM * c * az.cos())
    }

    fn position(&self, row: usize) -> Map<String, Value> {
        let (lat, lon) = (self.lat_of(row), self.lon_of(row));
        let (dx, dy) = self.project(lat, lon);
        let mut m = Map::new();
        m.insert("lat".into(), json!((lat * 100.0).round_ties_even() / 100.0));
        m.insert("lon".into(), json!((lon * 100.0).round_ties_even() / 100.0));
        m.insert("east_km".into(), json!(dx.round_ties_even() as i64));
        m.insert("north_km".into(), json!(dy.round_ties_even() as i64));
        m
    }

    // ── gathering ──
    fn gather(&mut self) {
        self.river_pts = self.river_points();
        let spacing = median(self.e.world.edges.iter().filter(|x| !x.sea).map(|x| x.km).collect()).unwrap_or(50.0);
        self.reach = (0.4 * spacing).max(20.0);
        self.owner_of = if self.kingdoms { self.owners() } else { HashMap::new() };
        let f = self.f;
        let living: HashMap<usize, (usize, f64)> = f.towns.iter().map(|p| (p.id, (p.row, f64::from(p.size)))).collect();
        let (mut towns, mut ruins) = (Vec::new(), Vec::new());
        for (i, t) in self.e.settlements.towns.iter().enumerate() {
            if !self.inside[t.row] || t.founded > self.year {
                continue;
            }
            if let Some(&(row, size)) = living.get(&i) {
                towns.push(self.town(i, row, size));
            } else if self.was_lived_in(i) {
                ruins.push(self.ruin(i, t.row));
            }
        }
        towns.sort_by(|a: &Value, b| b.i("people").cmp(&a.i("people")).then(a.i("id").cmp(&b.i("id"))));
        ruins.sort_by(|a: &Value, b| b.i("peak").cmp(&a.i("peak")).then(a.i("id").cmp(&b.i("id"))));
        self.region_towns_ever = towns.iter().chain(ruins.iter()).map(|t| t.i("id")).collect();
        self.towns = towns;
        self.ruins = ruins;
        self.chief = if self.towns.is_empty() { None } else { Some(0) };
        self.anchor = self.heart().or(self.chief).map(|k| Anchor { id: self.towns[k].i("id") as usize, row: self.towns[k].i("row") as usize });
        self.alias = self.aliases();
        // (towns of one name told apart, for the chronicle too)
        for (&i, name) in &self.alias {
            if let Some(n) = self.book.town_names.get_mut(i as usize) {
                *n = name.clone();
            }
        }
        for k in 0..self.towns.len() {
            let w = self.where_town(&self.towns[k]);
            self.towns[k]["where"] = json!(w);
        }
        for k in 0..self.ruins.len() {
            let w = self.where_town(&self.ruins[k]);
            self.ruins[k]["where"] = json!(w);
        }
        for k in 0..self.ruins.len() {
            if self.ruins[k].ok("annal") {
                let why = self.why(self.ruins[k].i("annal") as usize, self.ruins[k].i("id") as usize);
                self.ruins[k]["why"] = json!(why);
            }
        }
        // events are named for the town that stood by them
        for k in 0..self.book.events.len() {
            let t = self.event_title(&self.book.events[k].clone());
            self.book.events[k]["name"] = json!(t);
        }
        self.land = self.land();
        self.rivers = self.rivers();
        self.landmarks = self.landmarks();
        self.realms = if self.kingdoms { self.realms_facts() } else { Vec::new() };
        self.speech();
        self.faiths = if self.kingdoms { self.faiths_facts() } else { Vec::new() };
        self.happened = self.timeline();
        self.ages = self.ages();
        self.tensions = self.tensions();
        self.routes = self.routes();
        self.hooks = self.hooks();
    }

    /// Realm of each settlement in the year of the export, replayed from the annals (the present as the realms hold it).
    fn owners(&self) -> HashMap<usize, i64> {
        let mut owner: HashMap<usize, i64> = HashMap::new();
        if self.present {
            for (i, &r) in self.e.realms.owner.iter().enumerate() {
                if r >= 0 {
                    owner.insert(i, r);
                }
            }
            return owner;
        }
        for a in &self.book.log {
            if a.i("year") > self.year {
                break;
            }
            let (ss, rs, fig) = (a.ids("settlements"), a.ids("realms"), &a["figures"]);
            match a.s("kind") {
                "realm_founded" if !rs.is_empty() => ss.iter().for_each(|&i| { owner.insert(i as usize, rs[0]); }),
                "joined" | "subdued" | "taken" | "colony_founded" if !rs.is_empty() && !ss.is_empty() => { owner.insert(ss[0] as usize, rs[0]); }
                "defection" if rs.len() >= 2 && !ss.is_empty() => { owner.insert(ss[0] as usize, rs[1]); }
                "personal_union" if rs.len() >= 2 && fig.s("how") == "merged" => {
                    let (senior, junior) = (rs[0], rs[1]);
                    for x in owner.values_mut() {
                        if *x == junior {
                            *x = senior;
                        }
                    }
                }
                "rising" if !ss.is_empty() && fig.s("outcome") == "freed" => { owner.remove(&(ss[0] as usize)); }
                "realm_fell" => ss.iter().for_each(|&i| {
                    if owner.get(&(i as usize)) == rs.first() {
                        owner.remove(&(i as usize));
                    }
                }),
                "abandoned" if !ss.is_empty() => { owner.remove(&(ss[0] as usize)); }
                _ => {}
            }
        }
        owner
    }

    /// The species that founded settlement i, as the annals have it.
    pub fn founders(&self, i: i64) -> Option<String> {
        if !self.kingdoms {
            return None;
        }
        let a = self.book.by_town.get(&(i as usize))?.iter().map(|&k| &self.book.log[k]).find(|a| a.s("kind") == "founded")?;
        let s = a["figures"]["species"].as_u64()? as usize;
        self.species.get(s).cloned()
    }

    /// A place not lived in in the year: a ruin if it had been lived in (abandoned by then).
    fn was_lived_in(&self, i: usize) -> bool {
        if self.kingdoms {
            return self.book.by_town.get(&i).is_some_and(|l| l.iter().map(|&k| &self.book.log[k]).take_while(|a| a.i("year") <= self.year).any(|a| a.s("kind") == "abandoned"));
        }
        let t = &self.e.settlements.towns[i];
        0 <= t.abandoned && t.abandoned <= self.year
    }

    fn setting(&self, row: usize) -> String {
        let w = &self.e.world;
        let mut bits: Vec<String> = Vec::new();
        let rp = &self.river_pts;
        if !rp.lat.is_empty() {
            let d = |min: f64| rp.xyz.iter().zip(&rp.flow).filter(|(_, &fl)| fl >= min).map(|(p, _)| EARTH_KM * dot(*p, w.xyz[row]).clamp(-1.0, 1.0).acos()).fold(f64::INFINITY, f64::min);
            let (big, some) = (d(1000.0), d(RIVER_MIN));
            if big <= self.reach {
                bits.push("on a great river".into());
            } else if some <= self.reach {
                bits.push("on a river".into());
            } else if big <= 3.0 * self.reach {
                bits.push(format!("about {} km from a great river", count(big)));
            }
        }
        if w.coast[row] {
            bits.push("by the sea".into());
        }
        let el = w.elevation_m[row];
        if w.coast[row] && el >= 600.0 {
            bits.push(format!("under {} (the land about it averages {} m)", if el >= 1500.0 { "mountains" } else { "hills" }, count(el)));
        } else if el >= 1500.0 {
            bits.push(format!("high in the mountains ({} m)", count(el)));
        } else if el >= 600.0 {
            bits.push(format!("in the hills ({} m)", count(el)));
        }
        let told = join(&bits);
        if told.is_empty() { "inland, on low ground".into() } else { told }
    }

    fn town(&self, i: usize, row: usize, size: f64) -> Value {
        let t = &self.e.settlements.towns[i];
        let realm = if self.kingdoms { self.owner_of.get(&i).copied() } else { None };
        let faith = if self.kingdoms {
            if self.present {
                self.e.realms.belief.held.get(i).copied().filter(|&h| h >= 0).map(i64::from)
            } else {
                self.f.realms.as_ref().map(|x| i64::from(x.1[row])).filter(|&h| h >= 0)
            }
        } else {
            None
        };
        let nrows = self.f.rows();
        let here: f64 = (0..self.species.len()).map(|s| f64::from(self.f.pop[s * nrows + row])).sum();
        let species = if here > 0.0 {
            (0..self.species.len()).fold((0usize, f64::NEG_INFINITY), |b, s| { let p = f64::from(self.f.pop[s * nrows + row]); if p > b.1 { (s, p) } else { b } }).0
        } else {
            t.species
        };
        let name = self.e.town_names.get(i).and_then(|n| n.as_ref());
        let mut m = self.position(row);
        for (k, v) in [("id", json!(i)), ("row", json!(row)), ("name", json!(name.map_or("(not yet named)".to_string(), |n| n.name.clone()))),
            ("meaning", name.map_or(Value::Null, |n| n.meaning.clone())), ("language", name.map_or(Value::Null, |n| n.language.clone())),
            ("people", json!(size.round_ties_even() as i64)), ("species", json!(species)), ("realm", json!(realm)),
            ("faith", json!(faith)), ("founded", json!(t.founded)), ("resettled", json!(self.resettled(i))),
            ("setting", json!(self.setting(row))), ("goods", json!(self.goods(row)))] {
            m.insert(k.into(), v);
        }
        Value::Object(m)
    }

    /// Deposits of the world's resource layers within GOODS_KM of a place, fair or rich, richest first.
    fn goods(&self, row: usize) -> Vec<Value> {
        let b = self.e.bundle;
        if !b.has("resource") {
            return Vec::new();
        }
        let w = &self.e.world;
        let names = b.manifest["legends"]["resource"].as_array().cloned().unwrap_or_default();
        let (moderate, rich) = (b.manifest["resource_grades"]["moderate"].as_f64().unwrap_or(0.4), b.manifest["resource_grades"]["rich"].as_f64().unwrap_or(0.7));
        let res = b.f32s("resource");
        let cells = b.cells;
        let near: Vec<usize> = (0..w.size).filter(|&r| EARTH_KM * dot(w.xyz[r], w.xyz[row]).clamp(-1.0, 1.0).acos() <= GOODS_KM && !self.f.ground.drowned[r]).collect();
        if near.is_empty() {
            return Vec::new();
        }
        let mut out: Vec<(f64, String, &str)> = Vec::new();
        for (k, name) in names.iter().enumerate() {
            if (k + 1) * cells > res.len() {
                break;
            }
            let best = near.iter().map(|&r| f64::from(res[k * cells + w.cells[r] as usize])).fold(f64::NEG_INFINITY, f64::max);
            if best >= moderate {
                out.push((best, name.as_str().unwrap_or("").to_lowercase(), if best >= rich { "rich" } else { "fair" }));
            }
        }
        out.sort_by(|a, b| b.0.total_cmp(&a.0).then(a.1.cmp(&b.1)));
        out.into_iter().take(5).map(|(v, n, g)| json!({"name": n, "grade": g, "value": (v * 100.0).round_ties_even() / 100.0})).collect()
    }

    /// Places of the region that share a name, told apart: two by where each lies from the other ('West Bibewyuy',
    /// 'East Bibewyuy'); more by the nearest town of a name of its own ('Bibewyuy by Tegwi').
    fn aliases(&self) -> HashMap<i64, String> {
        let places: Vec<&Value> = self.towns.iter().chain(self.ruins.iter()).collect();
        let mut groups: BTreeMap<String, Vec<&Value>> = BTreeMap::new();
        for t in &places {
            groups.entry(t.s("name").to_string()).or_default().push(t);
        }
        let single = |list: &Vec<Value>| -> Vec<Value> { list.iter().filter(|t| groups[t.s("name")].len() == 1).cloned().collect() };
        let mut plain_towns = single(&self.towns);
        if plain_towns.is_empty() {
            plain_towns = single(&self.ruins);
        }
        let mut out: HashMap<i64, String> = HashMap::new();
        for (name, same) in &groups {
            // (places not yet named, and nameless ruins, are not twins for sharing nothing)
            if same.len() < 2 || name == "(not yet named)" || name == "a nameless ruin" {
                continue;
            }
            if same.len() == 2 {
                let (a, b) = (same[0], same[1]);
                let (dx, dy) = (b.f("east_km") - a.f("east_km"), b.f("north_km") - a.f("north_km"));
                let tags = if dy.abs() >= dx.abs() { if dy > 0.0 { ("South", "North") } else { ("North", "South") } } else if dx > 0.0 { ("West", "East") } else { ("East", "West") };
                if dx.abs() + dy.abs() >= 1.0 {
                    out.insert(a.i("id"), format!("{} {name}", tags.0));
                    out.insert(b.i("id"), format!("{} {name}", tags.1));
                    continue;
                }
            }
            for t in same {
                let near = plain_towns.iter().min_by(|x, y| self.row_km(t.i("row") as usize, x.i("row") as usize).total_cmp(&self.row_km(t.i("row") as usize, y.i("row") as usize)).then(x.i("id").cmp(&y.i("id"))));
                out.insert(t.i("id"), match near { Some(r) => format!("{name} by {}", r.s("name")), None => format!("{name} ({})", t.i("id")) });
            }
            let told: BTreeSet<&String> = same.iter().map(|t| &out[&t.i("id")]).collect();
            if told.len() < same.len() {
                for t in same {
                    out.insert(t.i("id"), format!("{name} ({:+} km north, {:+} km east)", t.i("north_km"), t.i("east_km")));
                }
            }
        }
        out
    }

    fn resettled(&self, i: usize) -> Option<i64> {
        if !self.kingdoms {
            let r = self.e.settlements.towns[i].resettled;
            return (0 <= r && r <= self.year).then_some(r);
        }
        self.book.by_town.get(&i).and_then(|l| l.iter().map(|&k| &self.book.log[k]).take_while(|a| a.i("year") <= self.year).filter(|a| a.s("kind") == "resettled").last().map(|a| a.i("year")))
    }

    fn ruin(&self, i: usize, row: usize) -> Value {
        let t = &self.e.settlements.towns[i];
        let name = self.e.town_names.get(i).and_then(|n| n.as_ref());
        let mut m = self.position(row);
        for (k, v) in [("id", json!(i)), ("row", json!(row)), ("name", json!(name.map_or("a nameless ruin".to_string(), |n| n.name.clone()))),
            ("meaning", name.map_or(Value::Null, |n| n.meaning.clone())), ("language", name.map_or(Value::Null, |n| n.language.clone())),
            ("founded", json!(t.founded)), ("abandoned", Value::Null), ("why", Value::Null), ("peak", Value::Null),
            ("peak_year", Value::Null), ("setting", json!(self.setting(row)))] {
            m.insert(k.into(), v);
        }
        if let Some(sunk) = t.drowned.as_ref().filter(|s| s.year <= self.year) {
            m.insert("drowned".into(), json!(sunk.year));
            match sunk.rose.filter(|&r| r <= self.year) {
                Some(r) => { m.insert("rose".into(), json!(r)); }
                None => { m.insert("setting".into(), json!("under the sea")); }
            }
        }
        if self.kingdoms {
            let fell = self.book.by_town.get(&i).into_iter().flatten().map(|&k| &self.book.log[k]).filter(|a| a.s("kind") == "abandoned" && a.i("year") <= self.year).last();
            if let Some(record) = fell {
                m.insert("abandoned".into(), json!(record.i("year")));
                m.insert("peak".into(), record["figures"]["peak"].clone());
                m.insert("peak_year".into(), record["figures"]["peak_year"].clone());
                m.insert("cause".into(), record["figures"]["cause"].clone());
                m.insert("annal".into(), record["id"].clone());
            }
        } else {
            m.insert("abandoned".into(), json!(t.abandoned));
        }
        Value::Object(m)
    }

    /// Why a place is a ruin: the record told, with what lay behind it (not the same happening told again).
    fn why(&self, annal: usize, i: usize) -> String {
        let record = &self.book.log[annal];
        let teller = self.teller();
        let why = teller.why(record, i);
        let mut text = self.sentence(record);
        let mut same: Vec<String> = Vec::new();
        for &e in &record.ids("events") {
            if let Some(ev) = usize::try_from(e).ok().and_then(|k| self.book.events.get(k)) {
                same.push(self.event_title(ev));
            }
        }
        for &e in &record.ids("events") {
            if let Some(ev) = usize::try_from(e).ok().and_then(|k| self.book.events.get(k)) {
                same.push(ev.s("name").to_string());
            }
        }
        let fresh = |t: &str| !same.iter().any(|n| !n.is_empty() && t.contains(n.as_str()));
        let chain: Vec<&Value> = why["chain"].as_array().into_iter().flatten().filter(|x| x.i("year") <= self.year && fresh(x.s("text"))).collect();
        let nearby: Vec<&Value> = why["nearby"].as_array().into_iter().flatten().filter(|n| fresh(n.s("text"))).collect();
        if !chain.is_empty() {
            text += " Behind it: ";
            text += &chain[chain.len().saturating_sub(4)..].iter().map(|x| format!("({}) {}", x.i("year"), x.s("text"))).collect::<Vec<_>>().join(" ");
        } else if !nearby.is_empty() {
            text += " Before that: ";
            text += &nearby[nearby.len().saturating_sub(3)..].iter().map(|n| n.s("text")).collect::<Vec<_>>().join(" ");
        }
        text
    }

    fn where_town(&self, t: &Value) -> String {
        match self.anchor {
            Some(a) if a.id as i64 != t.i("id") => self.relative(t.i("row") as usize, a.row, &self.town_name(a.id as i64), false, false),
            _ => {
                let (dx, dy) = (t.f("east_km"), t.f("north_km"));
                let d = dx.hypot(dy);
                if d < 25.0 { "at the centre of the region".into() } else { format!("about {} km {} of the centre", count(d), compass(dx.atan2(dy).to_degrees().rem_euclid(360.0))) }
            }
        }
    }

    // ── land ──
    fn land(&self) -> Value {
        let (w, b) = (&self.e.world, self.e.bundle);
        let area = &self.f.ground.area_km2;
        let rows = &self.rows;
        let total: f64 = rows.iter().map(|&r| area[r]).sum();
        let circle = if self.radius < 2000.0 { std::f64::consts::PI * self.radius.powi(2) } else { 2.0 * std::f64::consts::PI * EARTH_KM.powi(2) * (1.0 - (self.radius / EARTH_KM).cos()) };
        let legend = b.manifest["legends"]["koppen"].as_array().cloned().unwrap_or_default();
        let codes = b.u8s("koppen");
        let mut climates: BTreeMap<String, f64> = BTreeMap::new();
        for &r in rows {
            let c = codes[w.cells[r] as usize] as usize;
            let name = koppen_words(&legend.get(c).and_then(|v| v.as_str()).map_or_else(|| c.to_string(), str::to_string));
            *climates.entry(name).or_default() += area[r];
        }
        let mut climates: Vec<(String, f64)> = climates.into_iter().collect();
        climates.sort_by(|a, b| b.1.total_cmp(&a.1).then(a.0.cmp(&b.0)));
        let high = rows.iter().copied().fold((rows[0], f64::NEG_INFINITY), |m, r| if w.elevation_m[r] > m.1 { (r, w.elevation_m[r]) } else { m }).0;
        let mean = |v: &Vec<f64>| rows.iter().map(|&r| v[r] * area[r] / total).sum::<f64>();
        let magic: Vec<f64> = rows.iter().map(|&r| f64::from(self.f.magic.get(r).copied().unwrap_or(0)) / 255.0).collect();
        let (mut mrow, mut mbest) = (rows[0], f64::NEG_INFINITY);
        for (k, &m) in magic.iter().enumerate() {
            if m > mbest { mbest = m; mrow = rows[k]; }
        }
        let r2 = |x: f64| (x * 100.0).round_ties_even() / 100.0;
        let r1 = |x: f64| (x * 10.0).round_ties_even() / 10.0;
        json!({"land_km2": total.round_ties_even() as i64, "circle_km2": circle.round_ties_even() as i64,
            "sea_share": r2((1.0 - total / circle).max(0.0)),
            "climates": climates.iter().take(4).map(|(k, a)| json!({"kind": k, "share": r2(a / total)})).collect::<Vec<_>>(),
            "temp_year": r1(mean(&w.temp_year)), "temp_cold": r1(mean(&w.temp_cold)), "temp_warm": r1(mean(&w.temp_warm)),
            "rain_year": mean(&w.rain_year).round_ties_even() as i64, "elevation_mean": mean(&w.elevation_m).round_ties_even() as i64,
            "highest_m": w.elevation_m[high].round_ties_even() as i64, "highest_row": high,
            "coast_rows": rows.iter().filter(|&&r| w.coast[r]).count(), "rows": rows.len(),
            "magic_mean": r2(rows.iter().zip(&magic).map(|(&r, m)| m * area[r] / total).sum::<f64>()), "magic_max": r2(mbest), "magic_row": mrow})
    }

    // ── rivers ──
    fn river_points(&self) -> RiverPoints {
        let b = self.e.bundle;
        let start: Vec<usize> = b.i32s("river_start").iter().map(|&x| x as usize).collect();
        let (lat, lon, flow) = (b.f32s("river_lat"), b.f32s("river_lon"), b.f32s("river_flow"));
        let mut out = RiverPoints { start: vec![0], ..Default::default() };
        if lat.is_empty() {
            return out;
        }
        let pts: Vec<[f64; 3]> = lat.iter().zip(lon).map(|(&a, &o)| unit(f64::from(a), f64::from(o))).collect();
        let dist: Vec<f64> = pts.iter().map(|&p| EARTH_KM * dot(p, self.centre).clamp(-1.0, 1.0).acos()).collect();
        let lines = start.len() - 1;
        let line_of = |i: usize| start.partition_point(|&s| s <= i) - 1;
        let mut longest = 0.0f64;
        for k in 0..lines {
            for i in start[k]..start[k + 1].saturating_sub(1) {
                longest = longest.max(EARTH_KM * dot(pts[i], pts[i + 1]).clamp(-1.0, 1.0).acos());
            }
        }
        let mut near_line = vec![false; lines];
        for (i, &d) in dist.iter().enumerate() {
            if d <= self.radius + 60.0 + longest {
                near_line[line_of(i)] = true;
            }
        }
        for k in (0..lines).filter(|&k| near_line[k]) {
            let (a, z) = (start[k], start[k + 1]);
            for i in a..z {
                out.lat.push(f64::from(lat[i]));
                out.lon.push(f64::from(lon[i]));
                out.flow.push(f64::from(flow[i]));
                if i + 1 < z {
                    let d = EARTH_KM * dot(pts[i], pts[i + 1]).clamp(-1.0, 1.0).acos();
                    let n = (d / RIVER_STEP_KM).floor() as usize;
                    for t in 1..=n {
                        let fr = t as f64 / (n + 1) as f64;
                        let mut v = [0.0; 3];
                        for c in 0..3 {
                            v[c] = pts[i][c] * (1.0 - fr) + pts[i + 1][c] * fr;
                        }
                        let norm = dot(v, v).sqrt();
                        out.lat.push((v[2] / norm).clamp(-1.0, 1.0).asin().to_degrees());
                        out.lon.push((v[1] / norm).atan2(v[0] / norm).to_degrees());
                        out.flow.push(f64::from(flow[i]) * (1.0 - fr) + f64::from(flow[i + 1]) * fr);
                    }
                }
            }
            out.start.push(out.lat.len());
        }
        out.xyz = out.lat.iter().zip(&out.lon).map(|(&a, &o)| unit(a, o)).collect();
        out
    }

    /// The rivers of the region, from the world's river lines (short reaches, joined where their points meet): main
    /// streams traced up from where they leave the region or end, then their tributaries, biggest first.
    fn rivers(&self) -> Vec<Value> {
        let rp = &self.river_pts;
        if rp.lat.is_empty() {
            return Vec::new();
        }
        let w = &self.e.world;
        let pts = &rp.xyz;
        let dist: Vec<f64> = pts.iter().map(|&p| EARTH_KM * dot(p, self.centre).clamp(-1.0, 1.0).acos()).collect();
        let near: Vec<usize> = (0..pts.len()).filter(|&i| dist[i] <= self.radius + 60.0).collect();
        if near.is_empty() {
            return Vec::new();
        }
        let line_of = |g: usize| rp.start.partition_point(|&s| s <= g) - 1;
        let line: Vec<usize> = near.iter().map(|&g| line_of(g)).collect();
        let mut parent: Vec<usize> = (0..near.len()).collect();
        fn root(parent: &mut [usize], mut i: usize) -> usize {
            while parent[i] != i {
                parent[i] = parent[parent[i]];
                i = parent[i];
            }
            i
        }
        let cos_snap = (SNAP_KM / EARTH_KM).cos();
        let p: Vec<[f64; 3]> = near.iter().map(|&g| pts[g]).collect();
        for i in 0..near.len() {
            let g = near[i];
            if !(g == rp.start[line[i]] || g == rp.start[line[i] + 1] - 1) {
                continue;
            }
            for j in 0..near.len() {
                if line[j] != line[i] && dot(p[j], p[i]) >= cos_snap {
                    let (a, c) = (root(&mut parent, i), root(&mut parent, j));
                    if a != c {
                        parent[a.max(c)] = a.min(c);
                    }
                }
            }
        }
        let node: Vec<usize> = (0..near.len()).map(|i| root(&mut parent, i)).collect();
        let at: HashMap<usize, usize> = near.iter().enumerate().map(|(k, &g)| (g, k)).collect();
        let inside: Vec<bool> = near.iter().map(|&g| dist[g] <= self.radius).collect();
        let mut q: BTreeMap<usize, f64> = BTreeMap::new();
        for k in 0..near.len() {
            let e = q.entry(node[k]).or_insert(0.0);
            *e = e.max(rp.flow[near[k]]);
        }
        let mut down: BTreeMap<usize, BTreeSet<usize>> = BTreeMap::new();
        let mut up: BTreeMap<usize, BTreeSet<usize>> = BTreeMap::new();
        let (mut exits, mut entries): (BTreeSet<usize>, BTreeSet<usize>) = (BTreeSet::new(), BTreeSet::new());
        for (k, &g) in near.iter().enumerate() {
            if g + 1 >= rp.start[line[k] + 1] {
                continue;
            }
            let nxt = g + 1;
            let Some(&m) = at.get(&nxt) else {
                if inside[k] {
                    exits.insert(node[k]);
                }
                continue;
            };
            let (a, c) = (node[k], node[m]);
            if a == c {
                continue;
            }
            if inside[k] && inside[m] {
                if rp.flow[nxt] >= RIVER_MIN {
                    down.entry(a).or_default().insert(c);
                    up.entry(c).or_default().insert(a);
                }
            } else if inside[m] && !inside[k] && rp.flow[nxt] >= RIVER_MIN {
                entries.insert(c);
            } else if inside[k] && !inside[m] {
                exits.insert(a);
            }
        }
        let mut nodes: Vec<usize> = down.keys().chain(up.keys()).copied().collect::<BTreeSet<_>>().into_iter().collect();
        nodes.sort_by(|a, b| q[b].total_cmp(&q[a]).then(a.cmp(b)));
        if nodes.is_empty() {
            return Vec::new();
        }
        let mut point: BTreeMap<usize, usize> = BTreeMap::new();
        for k in 0..near.len() {
            point.entry(node[k]).or_insert(near[k]);
        }
        let mut claimed: HashMap<usize, usize> = HashMap::new();
        struct Stream {
            nodes: Vec<usize>,
            joins: Option<(usize, usize)>,
        }
        let mut streams: Vec<Stream> = Vec::new();
        let trace = |first: usize, joins: Option<(usize, usize)>, claimed: &mut HashMap<usize, usize>, streams: &mut Vec<Stream>| {
            let (mut stem, mut cur) = (vec![first], first);
            loop {
                let nxt: Vec<usize> = up.get(&cur).into_iter().flatten().copied().filter(|x| !claimed.contains_key(x) && !stem.contains(x)).collect();
                let Some(&best) = nxt.iter().max_by(|&&a, &&b| q[&a].total_cmp(&q[&b]).then(b.cmp(&a))) else { break };
                cur = best;
                stem.push(cur);
            }
            for &x in &stem {
                claimed.insert(x, streams.len());
            }
            streams.push(Stream { nodes: stem, joins });
        };
        let empty = BTreeSet::new();
        for &n in &nodes {
            if !claimed.contains_key(&n) && down.get(&n).unwrap_or(&empty).iter().all(|&d| d == n) {
                trace(n, None, &mut claimed, &mut streams);
            }
        }
        loop {
            let Some(&n) = nodes.iter().find(|&&n| !claimed.contains_key(&n) && down.get(&n).unwrap_or(&empty).iter().any(|d| claimed.contains_key(d))) else { break };
            let d = *down[&n].iter().filter(|d| claimed.contains_key(d)).max_by(|&&a, &&b| q[&a].total_cmp(&q[&b]).then(b.cmp(&a))).unwrap();
            trace(n, Some((claimed[&d], d)), &mut claimed, &mut streams);
        }
        let spacing = median(w.edges.iter().filter(|x| !x.sea).map(|x| x.km).collect()).unwrap_or(50.0);
        let places: Vec<&Value> = self.towns.iter().chain(self.ruins.iter()).collect();
        let water = self.e.bundle.u8s("raster_water");
        let (height, width) = (self.e.bundle.shape("raster_water")[0], self.e.bundle.shape("raster_water")[1]);
        let row_of = |g: usize| (0..w.size).max_by(|&a, &b| dot(w.xyz[a], pts[g]).total_cmp(&dot(w.xyz[b], pts[g]))).unwrap_or(0);
        let mut out: Vec<Value> = Vec::new();
        for (k, s) in streams.iter().enumerate() {
            let ids: Vec<usize> = s.nodes.iter().map(|n| point[n]).collect();
            let km: f64 = if ids.len() > 1 { ids.windows(2).map(|x| EARTH_KM * dot(pts[x[1]], pts[x[0]]).clamp(-1.0, 1.0).acos()).sum() } else { 0.0 };
            if km < 0.6 * spacing {
                continue;
            }
            let (mouth, top) = (s.nodes[0], *s.nodes.last().unwrap());
            let mut end_row = row_of(ids[0]);
            let end;
            if let Some(j) = s.joins {
                end = "joins";
                end_row = row_of(point[&j.1]);
            } else if exits.contains(&mouth) {
                end = "leaves";
            } else {
                let y = (((90.0 - rp.lat[ids[0]]) / 180.0 * height as f64) as i64).clamp(0, height as i64 - 1) as usize;
                let x = (((rp.lon[ids[0]] + 180.0) / 360.0 * width as f64) as i64).rem_euclid(width as i64) as usize;
                let mut any = (false, false);
                for yy in y.saturating_sub(1)..=(y + 1).min(height - 1) {
                    for xx in [(x + width - 1) % width, x, (x + 1) % width] {
                        match water[yy * width + xx] { 1 => any.0 = true, 2 => any.1 = true, _ => {} }
                    }
                }
                end = if any.0 || w.coast[end_row] { "sea" } else if any.1 { "lake" } else { "sinks" };
            }
            let enters = entries.contains(&top) || q[&top] >= 3.0 * RIVER_MIN;
            let mut on: Vec<(i64, &Value)> = Vec::new();
            for t in &places {
                let tp = w.xyz[t.i("row") as usize];
                let d: Vec<f64> = ids.iter().map(|&g| EARTH_KM * dot(pts[g], tp).clamp(-1.0, 1.0).acos()).collect();
                let (arg, least) = d.iter().enumerate().fold((0usize, f64::INFINITY), |b, (i, &x)| if x < b.1 { (i, x) } else { b });
                if least <= self.reach {
                    on.push((-(arg as i64), t));
                }
            }
            on.sort_by(|a, b| a.0.cmp(&b.0).then(a.1.i("id").cmp(&b.1.i("id"))));
            let live = |t: &&Value| t.ok("people");
            out.push(json!({"stream": k, "points": ids, "flow": q[&mouth].round_ties_even() as i64, "km_inside": km.round_ties_even() as i64,
                "end": end, "end_row": end_row, "joins": s.joins.map(|j| j.0), "source_row": row_of(*ids.last().unwrap()),
                "enters": enters,
                "towns": on.iter().filter(|x| live(&x.1)).map(|x| self.town_name(x.1.i("id"))).collect::<Vec<_>>(),
                "ruins": on.iter().filter(|x| !live(&x.1)).map(|x| self.town_name(x.1.i("id"))).collect::<Vec<_>>(),
                "town_rows": on.iter().map(|x| x.1.i("row")).collect::<Vec<_>>()}));
        }
        out.sort_by(|a, b| b.i("flow").cmp(&a.i("flow")).then(a.i("stream").cmp(&b.i("stream"))));
        // one river told once: streams that rise and end at the same places (twin lines of one river) are one
        let mut seen: BTreeSet<(String, String, String)> = BTreeSet::new();
        let mut kept: Vec<Value> = Vec::new();
        for r in out {
            let key = (self.where_(Some(r.i("source_row") as usize), None), self.where_(Some(r.i("end_row") as usize), None), r.s("end").to_string());
            if seen.insert(key) {
                kept.push(r);
            }
        }
        kept.truncate(8);
        let mut labels: HashMap<i64, String> = HashMap::new();
        let mut used: BTreeSet<String> = BTreeSet::new();
        for r in kept.iter_mut() {
            let rows: Vec<i64> = r.ids("town_rows");
            let mut living: Vec<&Value> = self.towns.iter().filter(|t| rows.contains(&t.i("row"))).collect();
            living.sort_by(|a, b| b.i("people").cmp(&a.i("people")).then(a.i("id").cmp(&b.i("id"))));
            let ruined: Vec<&Value> = self.ruins.iter().filter(|t| rows.contains(&t.i("row"))).collect();
            let mut options: Vec<String> = living.iter().map(|t| format!("the river of {}", self.town_name(t.i("id")))).collect();
            options.extend(living.iter().take(1).map(|t| format!("the lesser river of {}", self.town_name(t.i("id")))));
            options.extend(ruined.iter().map(|t| format!("the river of ruined {}", self.town_name(t.i("id")))));
            let points = r.ids("points");
            let mid = row_of(points[points.len() / 2] as usize);
            let towns: Vec<&Value> = if self.towns.is_empty() { self.ruins.iter().collect() } else { self.towns.iter().collect() };
            if let Some(near) = towns.iter().min_by(|a, b| self.row_km(mid, a.i("row") as usize).total_cmp(&self.row_km(mid, b.i("row") as usize)).then(a.i("id").cmp(&b.i("id")))) {
                let km = self.row_km(mid, near.i("row") as usize).max(1.0);
                let way = compass(bearing(self.lat_of(near.i("row") as usize), self.lon_of(near.i("row") as usize), self.lat_of(mid), self.lon_of(mid)));
                options.push(format!("the river {} km {way} of {}", count(km), self.town_name(near.i("id"))));
            } else {
                options.push(format!("the river at {}", latlon(self.lat_of(mid), self.lon_of(mid))));
            }
            let mut label = options.iter().find(|o| !used.contains(*o)).cloned();
            let mut n = 2;
            while label.as_ref().is_none_or(|l| used.contains(l)) {
                label = Some(format!("{} ({n})", options.last().unwrap()));
                n += 1;
            }
            let label = label.unwrap();
            used.insert(label.clone());
            r["name"] = json!(label);
            labels.insert(r.i("stream"), label);
        }
        for r in kept.iter_mut() {
            if r.ok("joins") {
                let name = labels.get(&r.i("joins")).cloned().unwrap_or_else(|| "a larger river".into());
                r["joins_name"] = json!(name);
            }
        }
        kept
    }
}

// ── the circle ─────────────────────────────────────────────────────────────────────────────────────────────────
/// A circle no history can export.
pub fn check_circle(lat: f64, lon: f64, radius: f64) -> Result<(), String> {
    if !lat.is_finite() || !lon.is_finite() || !radius.is_finite() {
        return Err("lat, lon and radius_km must be numbers".into());
    }
    if !(-90.0..=90.0).contains(&lat) || !(-180.0..=360.0).contains(&lon) {
        return Err("latitude is -90 to 90, longitude -180 to 360".into());
    }
    if !(SMALLEST_KM..=LARGEST_KM).contains(&radius) {
        return Err(format!("the radius must be from {SMALLEST_KM:.0} to {LARGEST_KM:.0} km"));
    }
    Ok(())
}

pub const FILES: [&str; 9] = ["README.md", "gazetteer.md", "realms.md", "peoples.md", "timeline.md", "names.md", "rumours.md", "map.svg", "region.json"];

/// Every fact of the export as data (region.json).
fn region_data(r: &Region, coined: &[Value], told: &[Value]) -> Value {
    let rivers: Vec<Value> = r.rivers.iter().map(|x| { let mut x = x.clone(); if let Some(m) = x.as_object_mut() { m.remove("points"); } x }).collect();
    tidy(json!({"format": "histsim region export 1", "circle": {"lat": r.lat, "lon": r.lon, "radius_km": r.radius},
        "year_asked": r.asked, "year": r.year, "present_year": r.now, "is_present": r.present, "seed": r.e.seed, "species": r.species,
        "people": r.people.round_ties_even() as i64, "chief_town": r.chief.map(|k| json!(r.town_name(r.towns[k].i("id")))), "title": r.title(),
        "land": r.land, "rivers": rivers, "landmarks": r.landmarks, "towns": r.towns, "ruins": r.ruins, "routes": r.routes,
        "realms": r.realms, "faiths": r.faiths, "speech": {"languages": r.languages, "species": r.species_facts},
        "timeline": r.happened, "ages": r.ages, "tensions": r.tensions, "hooks": r.hooks,
        "travel_assumed_km_a_day": {"road": FOOT_KM_DAY, "sea": SAIL_KM_DAY}, "coined_names": coined, "rumours": told}))
}

/// The files of a region export, by name.
pub fn export_files(e: &Engine, f: &Frame, frames: BTreeMap<i64, std::sync::Arc<Frame>>, lat: f64, lon: f64, radius: f64, asked: Option<i64>) -> Result<BTreeMap<String, Vec<u8>>, String> {
    use crate::{region_map, region_tales, region_text};
    let r = Region::new(e, f, frames, lat, lon, radius, asked)?;
    let coined = region_tales::coined_names(&r);
    let told = region_tales::rumours_data(&r);
    let mut files: BTreeMap<String, Vec<u8>> = BTreeMap::new();
    let mut put = |name: &str, text: String| { files.insert(name.to_string(), text.into_bytes()); };
    put("README.md", region_text::readme(&r));
    put("gazetteer.md", region_text::gazetteer(&r));
    put("realms.md", region_text::realms(&r));
    put("peoples.md", region_text::peoples(&r));
    put("timeline.md", region_text::timeline(&r));
    put("names.md", region_tales::names(&r, &coined));
    put("rumours.md", region_tales::rumours(&r, &told));
    put("map.svg", region_map::svg(&r)?);
    put("region.json", serde_json::to_string_pretty(&region_data(&r, &coined, &told)).map_err(|x| x.to_string())? + "\n");
    Ok(files)
}

/// The pack as (file name, zip bytes) for a circle at a recorded year.
pub fn export(e: &Engine, f: &Frame, frames: BTreeMap<i64, std::sync::Arc<Frame>>, lat: f64, lon: f64, radius: f64, asked: Option<i64>) -> Result<(String, Vec<u8>), String> {
    let files = export_files(e, f, frames, lat, lon, radius, asked)?;
    let list: Vec<(String, Vec<u8>)> = files.into_iter().map(|(k, v)| (format!("region/{k}"), v)).collect();
    let lon = (lon + 180.0).rem_euclid(360.0) - 180.0; // (the name says where, in the usual range)
    let name = format!("region_{lat:.2}_{lon:.2}_{radius:.0}km_{}.zip", f.year.min(e.year)).replace('-', "m");
    Ok((name, crate::dictionary::stored_zip(&list)))
}
