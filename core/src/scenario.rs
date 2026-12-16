//! Reads a scenario file, the one place a user sets up a run: legacy/python/histsim/scenario.py. (Writing scenarios is the app's
//! side: stage 6 of docs/rust-plan.md.)

use std::collections::{BTreeMap, BTreeSet};
use std::fs;
use std::path::{Path, PathBuf};

use toml::{Table, Value};

pub const MAGIC_DIALS: [&str; 4] = ["abundance", "strength", "cost", "volatility"];
const LANGUAGE_ORIGINS: [&str; 3] = ["one", "per_species", "per_founder"];
/// In a scenario's foundations: one drawn from the history's seed when the history begins.
pub const RANDOM_FOUNDATION: &str = "random";
pub const FOUNDATIONS: [&str; 18] = [
    "english", "german", "french", "latin", "russian", "swahili", "japanese", "polynesian", "mayan", "elvish", "sylvan",
    "arabic", "norse", "greek", "turkish", "hindi", "mandarin", "spanish",
];
const BODIES: [&str; 4] = ["human", "stout", "slender", "broad"];
const MARKS: [&str; 14] = [
    "pointed_ears", "long_ears", "horns", "ram_horns", "antlers", "crest", "feathers", "tusks", "brow_ridge",
    "third_eye", "slit_eyes", "scales", "markings", "mane",
];
const HUES: [&str; 5] = ["blue", "green", "yellow", "purple", "red"];
const HAZARDS: [&str; 9] =
    ["eruption", "curse_winter", "wild_surge", "drought", "plague", "earthquake", "tsunami", "flood", "sundering"];
const COMMODITIES: &str = include_str!("../data/commodities.tsv");

type Checked<T> = Result<T, String>;

#[derive(Debug, Clone, PartialEq)]
pub enum Control {
    Random,
    Set(f64),
}

#[derive(Debug, Clone)]
pub struct Build {
    pub seed: i64,
    pub continents: f64,
    pub time_myr: i64,
    pub history_cells: i64,
    pub detail_cells: i64,
    pub sim_cells: i64,
    /// climate controls and planet options: only when given
    pub temperature: Option<Control>,
    pub rainfall: Option<Control>,
    pub climate_shape: Option<f64>,
    pub water: Option<f64>,
    pub radius_km: Option<f64>,
    pub tilt_deg: Option<f64>,
}

#[derive(Debug, Clone)]
pub struct Time {
    pub years: i64,
    pub snapshot_every: i64,
    pub seed: i64,
}

#[derive(Debug, Clone)]
pub struct Magic {
    pub enabled: bool,
    pub abundance: f64,
    pub strength: f64,
    pub cost: f64,
    pub volatility: f64,
}

#[derive(Debug, Clone)]
pub struct Events {
    pub director: bool,
    pub rate: BTreeMap<String, f64>,
}

#[derive(Debug, Clone)]
pub struct Languages {
    pub origin: String,
    pub change_rate: f64,
}

#[derive(Debug, Clone)]
pub struct Farming {
    pub hearth_rate: f64,
    pub spread_rate: f64,
}

/// A part of the simulation that is on or off, and how fast it goes.
#[derive(Debug, Clone)]
pub struct Switch {
    pub enabled: bool,
    pub rate: f64,
}

#[derive(Debug, Clone)]
pub struct Kingdoms {
    pub enabled: bool,
    pub rate: f64,
    pub war: f64,
    pub faiths: bool,
}

#[derive(Debug, Clone)]
pub struct Climate {
    pub enabled: bool,
    pub amplitude: f64,
    pub anchor: bool,
}

#[derive(Debug, Clone)]
pub struct LandChange {
    pub enabled: bool,
    pub every: i64,
    pub rate: f64,
    pub glaciers: bool,
    pub deltas: bool,
    pub coasts: bool,
    pub spread: bool,
    pub drown: bool,
}

/// [hazards], checked when it is on (all defaults when it is off).
#[derive(Debug, Clone)]
pub struct Hazards {
    pub enabled: bool,
    pub quakes: bool,
    pub eruptions: bool,
    pub floods: bool,
    pub rivers: bool,
    pub sea: bool,
    pub rate: f64,
    pub sea_per_degree: f64,
}

#[derive(Debug, Clone)]
pub struct Species {
    pub id: String,
    pub name: String,
    pub temperature_c: [f64; 4],
    pub rain_mm: [f64; 4],
    pub elevation_m: [f64; 4],
    pub growth: f64,
    pub lifespan: f64,
    pub movement: f64,
    pub farming: f64,
    pub magic_affinity: f64,
    pub founders: usize,
    pub seafaring: f64,
    pub warlike: f64,
    pub found_size: f64,
    pub found_farming: f64,
    pub unity: f64,
    pub span: f64,
    pub hold: f64,
    pub town_min: f64,
    pub clearing: f64,
    pub foundations: Vec<String>,
    pub sounds: Vec<String>,
    pub homeland: Option<[f64; 2]>,
    pub fantasy: bool,
    pub body: String,
    pub marks: Vec<String>,
    pub unique: bool,
    pub about: String,
    pub hues: Vec<String>,
    pub hue_chance: f64,
    pub delving: f64,
    /// How its settlements are drawn on the realm map: "" to follow from its traits (see `settlement_style`).
    pub style: String,
    pub knacks: BTreeMap<String, f64>,
}

#[derive(Debug, Clone)]
pub struct Scenario {
    pub path: PathBuf,
    pub bundle: PathBuf,
    pub build: Build,
    pub time: Time,
    pub magic: Magic,
    pub events: Events,
    pub languages: Languages,
    pub farming: Farming,
    pub species: Vec<Species>,
    pub trade: bool,
    pub seafaring: Switch,
    pub kingdoms: Kingdoms,
    /// ids of fantasy species this run goes without
    pub left_out: Vec<String>,
    /// all the species as the file gives them
    pub every: Vec<Species>,
    /// how fast looks drift towards what a climate favours (0: never)
    pub looks_pace: f64,
    pub mining: Switch,
    pub economy: Switch,
    pub climate: Climate,
    pub characters: Switch,
    pub politics: Switch,
    pub hazards: Hazards,
    /// free table, checked by the disease system (stage 2); `enabled` is a switch here
    pub disease: Table,
    pub raids: f64,
    pub landchange: LandChange,
    pub mechanisms: Mechanisms,
}

/// How far a history may go beyond what the research on real societies supports.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum Realism {
    /// the mechanisms the research supports and nothing added for the sake of the story (what every scenario had before)
    #[default]
    Realistic,
    /// species rules that fit a world of several peoples: early delving, steppe confederacies, territory claims
    Enhanced,
    /// everything of Enhanced, and rules the research does not cover (food under the mountains)
    Fantastical,
}

impl Realism {
    pub fn id(self) -> &'static str {
        match self {
            Realism::Realistic => "realistic",
            Realism::Enhanced => "enhanced",
            Realism::Fantastical => "fantastical",
        }
    }
}

/// Parts added to the simulation after the first release. A mode sets them; each can be set on its own in `[mechanisms]`.
/// All off where a file says nothing, so that a scenario written before them gives the history it always did.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct Mechanisms {
    pub realism: Realism,
    /// delving peoples know the mining of rock from the start and invent it at a lower number
    pub early_delving: bool,
    /// food that grows under the mountains (fungus), carried by the halls, for peoples that delve
    pub delve_food: bool,
    /// pastoral peoples form loose confederacies round one hub, with no farming needed
    pub confederacies: bool,
    /// a realm claims the land of its people's habitat, not only its towns
    pub claims: bool,
}

/// Which fantasy species a run takes.
pub enum Fantasy<'a> {
    All,
    None,
    Only(&'a [String]),
}

// ── reading values ──

fn number(value: Option<&Value>, default: f64, at: &str, low: Option<f64>, high: Option<f64>) -> Checked<f64> {
    let v = match value {
        None => default,
        Some(Value::Integer(i)) => *i as f64,
        Some(Value::Float(f)) => *f,
        Some(other) => return Err(format!("{at} must be a number, not {other}")),
    };
    if low.is_some_and(|l| v < l) || high.is_some_and(|h| v > h) {
        let low = low.map_or("any".into(), |l| l.to_string());
        let high = high.map_or("any".into(), |h| h.to_string());
        return Err(format!("{at} = {v} is outside {low} to {high}"));
    }
    Ok(v)
}

/// One [section] of the file, whose settings are named in messages as section.key.
struct Section<'a> {
    name: String,
    table: Option<&'a Table>,
}

impl<'a> Section<'a> {
    fn of(parent: Option<&'a Table>, key: &str, name: &str) -> Checked<Section<'a>> {
        let table = match parent.and_then(|p| p.get(key)) {
            None => None,
            Some(Value::Table(t)) => Some(t),
            Some(_) => return Err(format!("[{name}] must be a section")),
        };
        Ok(Section { name: name.to_string(), table })
    }

    fn known(&self, allowed: &[&str]) -> Checked<()> {
        known(self.table, allowed, &self.name)
    }

    fn get(&self, key: &str) -> Option<&'a Value> {
        self.table.and_then(|t| t.get(key))
    }

    fn number(&self, key: &str, default: f64, low: Option<f64>, high: Option<f64>) -> Checked<f64> {
        number(self.get(key), default, &format!("{}.{key}", self.name), low, high)
    }

    /// A rate or the like: 0 or more.
    fn rate(&self, key: &str) -> Checked<f64> {
        self.number(key, 1.0, Some(0.0), None)
    }

    fn switch(&self, key: &str, default: bool) -> Checked<bool> {
        match self.get(key) {
            None => Ok(default),
            Some(Value::Boolean(b)) => Ok(*b),
            Some(_) => Err(format!("{}.{key} must be true or false", self.name)),
        }
    }
}

fn known(table: Option<&Table>, allowed: &[&str], at: &str) -> Checked<()> {
    let unknown: BTreeSet<&str> =
        table.into_iter().flat_map(|t| t.keys()).map(String::as_str).filter(|k| !allowed.contains(k)).collect();
    if unknown.is_empty() {
        return Ok(());
    }
    Err(format!("unknown setting in [{at}]: {}", unknown.into_iter().collect::<Vec<_>>().join(", ")))
}

fn text(value: &Value) -> String {
    match value {
        Value::String(s) => s.clone(),
        other => other.to_string(),
    }
}

/// A list of words, each from `allowed`.
fn words(value: &Value, allowed: &[&str]) -> Option<Vec<String>> {
    value.as_array()?.iter().map(|v| v.as_str().filter(|s| allowed.contains(s)).map(String::from)).collect()
}

fn numbers<const N: usize>(value: &Value) -> Option<[f64; N]> {
    let list = value.as_array()?;
    let found: Option<Vec<f64>> =
        list.iter().map(|v| v.as_float().or_else(|| v.as_integer().map(|i| i as f64))).collect();
    found?.try_into().ok()
}

/// A species' knacks: goods or parts of the commodity tree it takes to (more than 1) or not (less). Keys are a good's
/// id or a path (or the front of one).
fn knacks(given: Option<&Value>, ident: &str) -> Checked<BTreeMap<String, f64>> {
    let mut out = BTreeMap::new();
    let Some(given) = given else { return Ok(out) };
    let table = given.as_table().ok_or_else(|| format!("{ident}.knacks must be a table of name = multiplier"))?;
    for (key, value) in table {
        let value = value
            .as_float()
            .or_else(|| value.as_integer().map(|i| i as f64))
            .filter(|v| (0.1..=4.0).contains(v))
            .ok_or_else(|| format!("{ident}.knacks.{key} must be a number from 0.1 to 4"))?;
        let found = COMMODITIES.lines().filter_map(|line| line.split_once('\t')).any(|(id, path)| {
            id == key || path.strip_prefix(key.as_str()).is_some_and(|rest| rest.is_empty() || rest.starts_with('/'))
        });
        if !found {
            return Err(format!(
                "{ident}.knacks: {key} is not a good or a part of the commodity tree \
                 (try a path such as Crops/Spice, or an id such as saffron)"
            ));
        }
        out.insert(key.clone(), value);
    }
    Ok(out)
}

/// How readily the ready-made peoples fell woods, for worlds written before species had `clearing`.
fn default_clearing(ident: &str) -> f64 {
    match ident {
        "forest" => 0.15,
        "highland" => 0.7,
        "mountain" => 0.5,
        _ => 1.0,
    }
}

/// The ways a people's settlements are drawn on the realm map (symbols `home_<style>_<tier>`; `delve` is the gate in the mountain).
pub const STYLES: [&str; 6] = ["common", "delve", "sylvan", "tide", "desert", "steppe"];

impl Species {
    /// How its settlements are drawn: the style the scenario names, else one that follows from its traits: those who live under the
    /// mountains, those of the deep wet woods who farm little, of the dry heat, of the open grass who move more than they farm, and
    /// of the sea.
    pub fn settlement_style(&self) -> &str {
        if !self.style.is_empty() {
            return &self.style;
        }
        let wet = self.rain_mm[1];
        let dry = (self.rain_mm[1] + self.rain_mm[2]) / 2.0;
        if self.delving >= 0.5 {
            "delve"
        } else if self.seafaring >= 1.6 {
            "tide"
        } else if self.movement >= 1.5 && self.farming <= 0.4 {
            "steppe"
        } else if dry < 450.0 && self.temperature_c[2] >= 30.0 {
            "desert"
        } else if wet >= 900.0 && self.farming <= 0.6 {
            "sylvan"
        } else {
            "common"
        }
    }
}

fn species(position: usize, entry: &Value, seen: &mut BTreeSet<String>) -> Checked<Species> {
    let at = format!("species {position}");
    let e = entry.as_table().ok_or_else(|| format!("{at} must be a [[species]] section"))?;
    known(
        Some(e),
        &["id", "name", "sounds", "foundations", "homeland", "fantasy", "body", "hues", "hue_chance", "marks", "unique",
          "about", "delving", "style", "knacks", "temperature_c", "rain_mm", "elevation_m", "growth", "lifespan", "movement",
          "farming", "magic_affinity", "founders", "seafaring", "warlike", "found_size", "found_farming", "unity",
          "span", "hold", "town_min", "clearing"],
        &at,
    )?;
    let id = match e.get("id").and_then(Value::as_str) {
        Some(id) if !id.is_empty() && !seen.contains(id) => id.to_string(),
        _ => return Err(format!("{at} needs an id of its own")),
    };
    seen.insert(id.clone());
    let range = |key: &str| -> Checked<[f64; 4]> {
        let found: Option<[f64; 4]> = e.get(key).and_then(numbers);
        let r = found
            .filter(|r| r.windows(2).all(|w| w[0] <= w[1]))
            .ok_or_else(|| format!("{id}.{key} must be four numbers in rising order"))?;
        if key == "rain_mm" && r[0] < 0.0 {
            return Err(format!("{id}.rain_mm cannot be negative"));
        }
        Ok(r)
    };
    let (temperature_c, rain_mm, elevation_m) = (range("temperature_c")?, range("rain_mm")?, range("elevation_m")?);
    let num = |key: &str, default: f64| {
        let low = if key == "lifespan" { 1.0 } else { 0.0 };
        number(e.get(key), default, &format!("{id}.{key}"), Some(low), None)
    };
    let share = |key: &str, default: f64| number(e.get(key), default, &format!("{id}.{key}"), Some(0.0), Some(1.0));
    let switch = |key: &str| match e.get(key) {
        None => Ok(false),
        Some(Value::Boolean(b)) => Ok(*b),
        Some(_) => Err(format!("{id}.{key} must be true or false")),
    };
    let founders = num("founders", 1.0)?;
    if founders < 1.0 || founders.fract() != 0.0 {
        return Err(format!("{id}.founders must be a whole number, 1 or more"));
    }
    let founders = founders as usize;

    // foundations: real languages whose sound style the founding groups' languages take, one per group (or one for
    // all); without them, the species' own sounds make invented ones
    let foundations: Vec<String> = match e.get("foundations") {
        None => Vec::new(),
        Some(Value::String(s)) => vec![s.clone()],
        Some(v) => v
            .as_array()
            .and_then(|a| a.iter().map(|x| x.as_str().map(String::from)).collect())
            .ok_or_else(|| format!("{id}.foundations must be a list of names"))?,
    };
    let unknown: Vec<&str> = foundations
        .iter()
        .map(String::as_str)
        .filter(|f| !FOUNDATIONS.contains(f) && *f != RANDOM_FOUNDATION)
        .collect();
    if !unknown.is_empty() {
        return Err(format!("{id}.foundations: unknown {}; known are {}", unknown.join(", "), FOUNDATIONS.join(", ")));
    }
    if !foundations.is_empty() && foundations.len() != 1 && foundations.len() != founders {
        return Err(format!(
            "{id}.foundations names {}: give one, or one per founding group ({founders})",
            foundations.len()
        ));
    }
    let sounds: Vec<String> = e.get("sounds").map_or(String::new(), text).split_whitespace().map(String::from).collect();
    if sounds.len() < 5 && foundations.is_empty() {
        return Err(format!("{id}.sounds needs at least five sounds, separated by spaces"));
    }
    let homeland = match e.get("homeland") {
        None => None,
        Some(v) => Some(
            numbers::<2>(v)
                .filter(|h| (-90.0..=90.0).contains(&h[0]) && (-180.0..=180.0).contains(&h[1]))
                .ok_or_else(|| format!("{id}.homeland must be [latitude, longitude]"))?,
        ),
    };
    let fantasy = switch("fantasy")?;
    let body = match e.get("body") {
        None => "human".to_string(),
        Some(v) => v
            .as_str()
            .filter(|b| BODIES.contains(b))
            .ok_or_else(|| format!("{id}.body must be one of {}", BODIES.join(", ")))?
            .to_string(),
    };
    let marks = match e.get("marks") {
        None => Vec::new(),
        Some(v) => words(v, &MARKS).ok_or_else(|| format!("{id}.marks must be a list from {}", MARKS.join(", ")))?,
    };
    let hues = match e.get("hues") {
        None if fantasy => HUES.iter().map(|h| h.to_string()).collect(),
        None => Vec::new(),
        Some(v) => words(v, &HUES).ok_or_else(|| format!("{id}.hues must be a list from {}", HUES.join(", ")))?,
    };
    Ok(Species {
        name: e.get("name").map_or_else(|| id.clone(), text),
        temperature_c,
        rain_mm,
        elevation_m,
        growth: num("growth", 1.0)?,
        lifespan: num("lifespan", 60.0)?,
        movement: num("movement", 1.0)?,
        farming: num("farming", 1.0)?,
        magic_affinity: num("magic_affinity", 0.5)?,
        founders,
        seafaring: num("seafaring", 1.0)?,
        warlike: num("warlike", 1.0)?,
        found_size: num("found_size", 1.0)?,
        found_farming: num("found_farming", 0.3)?,
        unity: num("unity", 0.0)?,
        span: num("span", 1.0)?,
        hold: num("hold", 0.0)?,
        town_min: num("town_min", 1.0)?,
        clearing: num("clearing", default_clearing(&id))?,
        foundations,
        sounds,
        homeland,
        fantasy,
        body,
        marks,
        unique: switch("unique")?,
        about: e.get("about").map_or(String::new(), text),
        hues,
        hue_chance: share("hue_chance", 0.4)?,
        delving: share("delving", 0.1)?,
        style: match e.get("style") {
            None => String::new(),
            Some(v) => {
                let v = text(v);
                if !STYLES.contains(&v.as_str()) {
                    return Err(format!("{at}: style must be one of {}", STYLES.join(", ")));
                }
                v
            }
        },
        knacks: knacks(e.get("knacks"), &id)?,
        id,
    })
}

impl Scenario {
    /// The scenario with only some of its fantasy species. The first species that is not fantasy takes over the
    /// founding groups, and their founding sounds, of those left out, so the world is as widely peopled.
    pub fn choose(&self, fantasy: Fantasy) -> Checked<Scenario> {
        let every = if self.every.is_empty() { &self.species } else { &self.every };
        let fancy: Vec<&str> = every.iter().filter(|s| s.fantasy).map(|s| s.id.as_str()).collect();
        let wanted: BTreeSet<&str> = match fantasy {
            Fantasy::All => fancy.iter().copied().collect(),
            Fantasy::None => BTreeSet::new(),
            Fantasy::Only(ids) => {
                let unknown: BTreeSet<&str> = ids.iter().map(String::as_str).filter(|f| !fancy.contains(f)).collect();
                if !unknown.is_empty() {
                    return Err(format!(
                        "no fantasy species {}; there are {}",
                        unknown.into_iter().collect::<Vec<_>>().join(", "),
                        if fancy.is_empty() { "none".to_string() } else { fancy.join(", ") }
                    ));
                }
                ids.iter().map(String::as_str).collect()
            }
        };
        let left = |s: &&Species| s.fantasy && !wanted.contains(s.id.as_str());
        let out: Vec<&Species> = every.iter().filter(left).collect();
        let mut kept: Vec<Species> = every.iter().filter(|s| !left(s)).cloned().collect();
        if !out.is_empty() {
            let heir = kept
                .iter_mut()
                .find(|s| !s.fantasy)
                .ok_or("leaving out fantasy species needs one species that is not fantasy")?;
            let sounds = |s: &Species| -> Vec<String> {
                if s.foundations.is_empty() {
                    return Vec::new();
                }
                (0..s.founders).map(|g| s.foundations[g % s.foundations.len()].clone()).collect()
            };
            let mine = sounds(heir);
            let theirs: Vec<String> = out.iter().flat_map(|s| sounds(s)).collect();
            heir.founders += out.iter().map(|s| s.founders).sum::<usize>();
            if !mine.is_empty() {
                heir.foundations =
                    mine.iter().chain(&theirs).chain(mine.iter().cycle()).take(heir.founders).cloned().collect();
            }
        }
        Ok(Scenario {
            species: kept,
            left_out: out.iter().map(|s| s.id.clone()).collect(),
            every: every.clone(),
            ..self.clone()
        })
    }

    /// Where a bundle was built with other settings than the scenario asks for (`generator`: the manifest's).
    pub fn differences(&self, generator: &serde_json::Value) -> Vec<String> {
        let b = &self.build;
        let control = |c: &Option<Control>| match c {
            Some(Control::Set(v)) => Some(*v),
            _ => None,
        };
        let wanted = [
            ("seed", Some(b.seed as f64)),
            ("continents", Some(b.continents)),
            ("time_myr", Some(b.time_myr as f64)),
            ("history_cells", Some(b.history_cells as f64)),
            ("detail_cells", Some(b.detail_cells as f64)),
            ("sim_cells", Some(b.sim_cells as f64)),
            ("temperature", control(&b.temperature)),
            ("rainfall", control(&b.rainfall)),
            ("climate_shape", b.climate_shape),
            ("water", b.water),
            ("radius_km", b.radius_km),
            ("tilt_deg", b.tilt_deg),
        ];
        wanted
            .into_iter()
            .filter_map(|(key, wanted)| {
                let (wanted, built) = (wanted?, generator.get(key)?.as_f64()?);
                ((built - wanted).abs() > 1e-9)
                    .then(|| format!("world.build.{key} is {wanted}, but the world was built with {built}"))
            })
            .collect()
    }

    /// A scenario file, checked. `base`: the folder world.bundle is relative to (the histsim folder).
    pub fn load(path: impl AsRef<Path>, base: impl AsRef<Path>) -> Checked<Scenario> {
        let path = path.as_ref();
        let data = read(path)?;
        Scenario::from_table(&data, path, base.as_ref())
    }

    /// A scenario from plain data, as a file holds it, checked as `load` checks a file. `path` is the file it stands
    /// for, only named in messages and summaries.
    pub fn from_table(data: &Table, path: &Path, base: &Path) -> Checked<Scenario> {
        known(
            Some(data),
            &["world", "time", "magic", "events", "languages", "farming", "species", "trade", "seafaring", "kingdoms",
              "peoples", "mining", "economy", "climate", "characters", "politics", "landchange", "mechanisms", "hazards", "disease",
              "raids"],
            "top level",
        )?;
        let section = |key: &str| Section::of(Some(data), key, key);

        let world = section("world")?;
        world.known(&["bundle", "build"])?;
        let bundle = world.get("bundle").and_then(Value::as_str).ok_or("world.bundle must name the bundle folder")?;
        let bundle = base.join(bundle);

        let given = Section::of(world.table, "build", "world.build")?;
        given.known(&["seed", "continents", "time_myr", "history_cells", "detail_cells", "sim_cells", "temperature",
                      "rainfall", "climate_shape", "water", "radius_km", "tilt_deg"])?;
        let basic = |key: &str, default: f64| given.number(key, default, Some(0.0), None);
        let whole = |key: &str, v: f64| {
            if v.fract() != 0.0 || !v.is_finite() {
                return Err(format!("world.build.{key} must be a whole number"));
            }
            Ok(v as i64)
        };
        let seed = basic("seed", 12345.0)?;
        let continents = basic("continents", 0.30)?;
        let time_myr = basic("time_myr", 300.0)?;
        let mut cells = [0.0; 3];
        for (slot, (key, default)) in
            cells.iter_mut().zip([("history_cells", 20000.0), ("detail_cells", 640000.0), ("sim_cells", 160000.0)])
        {
            *slot = basic(key, default)?;
            number(None, *slot, &format!("world.build.{key}"), Some(1000.0), None)?;
        }
        let (seed, time_myr) = (whole("seed", seed)?, whole("time_myr", time_myr)?);
        if !(continents > 0.0 && continents < 1.0) {
            return Err("world.build.continents is a share between 0 and 1".into());
        }
        if time_myr < 10 || time_myr % 10 != 0 {
            return Err("world.build.time_myr must be a multiple of 10".into());
        }
        let control = |key: &str| -> Checked<Option<Control>> {
            match given.get(key) {
                None => Ok(None),
                Some(Value::String(s)) if s == "random" => Ok(Some(Control::Random)),
                Some(_) => Ok(Some(Control::Set(given.number(key, 0.0, Some(-1.0), Some(1.0))?))),
            }
        };
        let optional = |key: &str, low: f64, high: f64| -> Checked<Option<f64>> {
            given.get(key).map(|_| given.number(key, 0.0, Some(low), Some(high))).transpose()
        };
        let build = Build {
            seed,
            continents,
            time_myr,
            history_cells: whole("history_cells", cells[0])?,
            detail_cells: whole("detail_cells", cells[1])?,
            sim_cells: whole("sim_cells", cells[2])?,
            temperature: control("temperature")?,
            rainfall: control("rainfall")?,
            climate_shape: optional("climate_shape", 0.05, 100.0)?,
            water: optional("water", 0.3, 0.95)?,
            radius_km: optional("radius_km", 3000.0, 12000.0)?,
            tilt_deg: optional("tilt_deg", 0.0, 60.0)?,
        };

        let given = section("time")?;
        given.known(&["years", "snapshot_every", "seed"])?;
        let years = given.number("years", 4000.0, Some(1.0), None)?;
        let every = given.number("snapshot_every", 50.0, Some(1.0), None)?;
        let seed = given.number("seed", 1.0, Some(0.0), None)?;
        let whole = |key: &str, v: f64| {
            if v.fract() != 0.0 || !v.is_finite() {
                return Err(format!("time.{key} must be a whole number"));
            }
            Ok(v as i64)
        };
        let time = Time { years: whole("years", years)?, snapshot_every: whole("snapshot_every", every)?,
                          seed: whole("seed", seed)? };

        let given = section("magic")?;
        given.known(&["enabled", "abundance", "strength", "cost", "volatility"])?;
        let enabled = given.switch("enabled", true)?;
        let dial = |key: &str| given.number(key, 0.5, Some(0.0), Some(1.0));
        let magic = Magic { enabled, abundance: dial("abundance")?, strength: dial("strength")?, cost: dial("cost")?,
                            volatility: dial("volatility")? };

        let given = section("events")?;
        given.known(&["director", "rate"])?;
        let rates = Section::of(given.table, "rate", "events.rate")?;
        rates.known(&HAZARDS)?;
        let director = given.switch("director", true)?;
        let mut rate = BTreeMap::new();
        for key in rates.table.into_iter().flat_map(|t| t.keys()) {
            rate.insert(key.clone(), rates.rate(key)?);
        }
        let events = Events { director, rate };

        let given = section("languages")?;
        given.known(&["origin", "change_rate"])?;
        let change_rate = given.rate("change_rate")?;
        let origin = match given.get("origin") {
            None => "per_species",
            Some(v) => v
                .as_str()
                .filter(|o| LANGUAGE_ORIGINS.contains(o))
                .ok_or_else(|| format!("languages.origin must be one of {}", LANGUAGE_ORIGINS.join(", ")))?,
        };
        let languages = Languages { origin: origin.to_string(), change_rate };

        let given = section("farming")?;
        given.known(&["hearth_rate", "spread_rate"])?;
        let farming = Farming { hearth_rate: given.rate("hearth_rate")?, spread_rate: given.rate("spread_rate")? };

        let given = section("trade")?;
        given.known(&["enabled"])?;
        let trade = given.switch("enabled", true)?;

        // (off where a file says nothing, so that a scenario written before them gives the history it always did)
        let switched = |key: &str| -> Checked<Switch> {
            let given = section(key)?;
            given.known(&["enabled", "rate"])?;
            Ok(Switch { enabled: given.switch("enabled", false)?, rate: given.rate("rate")? })
        };
        let seafaring = switched("seafaring")?;
        let given = section("kingdoms")?;
        given.known(&["enabled", "rate", "war", "faiths"])?;
        let kingdoms = Kingdoms { enabled: given.switch("enabled", false)?, rate: given.rate("rate")?,
                                  war: given.rate("war")?, faiths: given.switch("faiths", true)? };
        let mining = switched("mining")?;
        let economy = switched("economy")?;
        let given = section("climate")?;
        given.known(&["enabled", "amplitude", "anchor"])?;
        let climate = Climate { enabled: given.switch("enabled", false)?, amplitude: given.rate("amplitude")?,
                                anchor: given.switch("anchor", false)? };
        let characters = switched("characters")?;
        if characters.enabled && !kingdoms.enabled {
            return Err("[characters] needs realms: switch [kingdoms] on, or characters off".into());
        }
        let politics = switched("politics")?;
        if politics.enabled && !kingdoms.enabled {
            return Err("[politics] needs realms: switch [kingdoms] on, or politics off".into());
        }
        if economy.enabled && !trade {
            return Err("[economy] needs trade: switch [trade] on, or the economy off".into());
        }
        let given = section("landchange")?;
        given.known(&["enabled", "every", "rate", "glaciers", "deltas", "coasts", "spread", "drown"])?;
        let landchange = LandChange {
            enabled: given.switch("enabled", false)?,
            every: given.number("every", 50.0, Some(10.0), Some(200.0))? as i64,
            rate: given.rate("rate")?,
            glaciers: given.switch("glaciers", true)?,
            deltas: given.switch("deltas", true)?,
            coasts: given.switch("coasts", true)?,
            spread: given.switch("spread", false)?,
            drown: given.switch("drown", false)?,
        };
        let given = section("mechanisms")?;
        given.known(&["realism", "early_delving", "delve_food", "confederacies", "claims"])?;
        let realism = match given.get("realism") {
            None => Realism::Realistic,
            Some(Value::String(s)) if s == "realistic" => Realism::Realistic,
            Some(Value::String(s)) if s == "enhanced" => Realism::Enhanced,
            Some(Value::String(s)) if s == "fantastical" => Realism::Fantastical,
            Some(_) => return Err(r#"mechanisms.realism must be "realistic", "enhanced" or "fantastical""#.into()),
        };
        let story = realism != Realism::Realistic;
        let mechanisms = Mechanisms {
            realism,
            early_delving: given.switch("early_delving", story)?,
            delve_food: given.switch("delve_food", realism == Realism::Fantastical)?,
            confederacies: given.switch("confederacies", story)?,
            claims: given.switch("claims", story)?,
        };
        let given = section("raids")?;
        given.known(&["rate"])?;
        let raids = given.rate("rate")?;

        let free = |key: &str| -> Checked<(Section, bool)> {
            let given = section(key)?;
            for (k, v) in given.table.into_iter().flatten() {
                if !matches!(v, Value::Boolean(_) | Value::Integer(_) | Value::Float(_) | Value::String(_)) {
                    return Err(format!("{key}.{k} must be a number, a switch or a word"));
                }
            }
            let enabled = given.switch("enabled", false)?;
            Ok((given, enabled))
        };
        let (given, enabled) = free("hazards")?;
        let hazards = hazards(&given, enabled)?;
        let (given, enabled) = free("disease")?;
        let mut disease = given.table.cloned().unwrap_or_default();
        disease.insert("enabled".into(), Value::Boolean(enabled));

        let entries = data.get("species").and_then(Value::as_array).filter(|a| !a.is_empty());
        let entries = entries.ok_or("the scenario needs at least one [[species]]")?;
        let mut seen = BTreeSet::new();
        let every: Vec<Species> = entries
            .iter()
            .enumerate()
            .map(|(i, entry)| species(i + 1, entry, &mut seen))
            .collect::<Checked<_>>()?;

        let given = section("peoples")?;
        given.known(&["fantasy", "looks_pace"])?;
        let looks_pace = given.number("looks_pace", 1.0, Some(0.0), Some(20.0))?;
        let whole = Scenario {
            path: path.to_path_buf(),
            bundle,
            build,
            time,
            magic,
            events,
            languages,
            farming,
            species: every.clone(),
            trade,
            seafaring,
            kingdoms,
            left_out: Vec::new(),
            every,
            looks_pace,
            mining,
            economy,
            climate,
            characters,
            politics,
            hazards,
            disease,
            raids,
            landchange,
            mechanisms,
        };
        let bad = r#"peoples.fantasy must be "all", "none" or a list of species ids"#;
        match given.get("fantasy") {
            None => whole.choose(Fantasy::All),
            Some(Value::String(s)) if s == "all" => whole.choose(Fantasy::All),
            Some(Value::String(s)) if s == "none" => whole.choose(Fantasy::None),
            Some(Value::Array(a)) => {
                let ids: Option<Vec<String>> = a.iter().map(|v| v.as_str().map(String::from)).collect();
                whole.choose(Fantasy::Only(&ids.ok_or(bad)?))
            }
            Some(_) => Err(bad.into()),
        }
    }
}

fn hazards(given: &Section, enabled: bool) -> Checked<Hazards> {
    let mut out = Hazards { enabled, quakes: true, eruptions: true, floods: true, rivers: true, sea: true, rate: 1.0,
                            sea_per_degree: 12.0 };
    if !enabled {
        return Ok(out);
    }
    let keys = ["enabled", "rate", "quakes", "eruptions", "floods", "rivers", "sea", "sea_per_degree"];
    let unknown: BTreeSet<&str> =
        given.table.into_iter().flat_map(|t| t.keys()).map(String::as_str).filter(|k| !keys.contains(k)).collect();
    if !unknown.is_empty() {
        let unknown = unknown.into_iter().collect::<Vec<_>>().join(", ");
        return Err(format!("[hazards]: unknown key(s) {unknown} (known: {})", keys.join(", ")));
    }
    out.quakes = given.switch("quakes", true)?;
    out.eruptions = given.switch("eruptions", true)?;
    out.floods = given.switch("floods", true)?;
    out.rivers = given.switch("rivers", true)?;
    out.sea = given.switch("sea", true)?;
    out.rate = given.number("rate", 1.0, Some(0.0), Some(10.0))?;
    out.sea_per_degree = given.number("sea_per_degree", 12.0, Some(0.0), Some(60.0))?;
    Ok(out)
}

/// A scenario file as plain data (its tables and values, unchecked).
pub fn read(path: &Path) -> Checked<Table> {
    let text = fs::read_to_string(path).map_err(|e| format!("cannot read {}: {e}", path.display()))?;
    let name = path.file_name().map_or(String::new(), |n| n.to_string_lossy().into_owned());
    text.parse::<Table>().map_err(|e| format!("{name}: {e}"))
}
