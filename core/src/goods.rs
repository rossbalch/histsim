//! Raw goods, recipes and technologies (legacy/python/histsim/sim/commodities.py and industry.py; the tables are written from them
//! by core/tools/tables.py), and where in the world each raw good can be had.

use std::sync::OnceLock;

use serde_json::Value;

use crate::bundle::Bundle;
use crate::maths::{exp, log};

#[derive(Debug)]
pub struct Good {
    pub id: String,
    pub name: String,
    pub path: String,
    pub value: usize,
    pub bulk: f64,
    pub perishable: f64,
    pub needs: Vec<(String, Value)>,
    /// the technology that opens it, and everything that rests under that
    pub tech: String,
    pub needed: Vec<String>,
}

#[derive(Debug)]
pub struct Recipe {
    pub id: String,
    pub name: String,
    pub tech: String,
    /// each a list of alternatives; "FUEL" for the best fuel to hand
    pub inputs: Vec<Vec<String>>,
    pub value: usize,
    pub bulk: f64,
    pub perishable: f64,
    pub arms: f64,
}

#[derive(Debug)]
pub struct Tech {
    pub id: String,
    pub name: String,
    pub age: usize,
    pub requires: Vec<String>,
    pub fx: Value,
}

#[derive(Debug)]
pub struct Tables {
    pub goods: Vec<Good>,
    pub recipes: Vec<Recipe>,
    pub fuels: Vec<String>,
    pub techs: Vec<Tech>,
}

pub fn tables() -> &'static Tables {
    static TABLES: OnceLock<Tables> = OnceLock::new();
    TABLES.get_or_init(|| {
        let data: Value = serde_json::from_str(include_str!("../data/tables.json")).expect("data/tables.json");
        let list = |v: &Value| v.as_array().cloned().unwrap_or_default();
        let text = |v: &Value| v.as_str().unwrap_or("").to_string();
        let texts = |v: &Value| list(v).iter().map(text).collect::<Vec<_>>();
        let float = |v: &Value| v.as_f64().unwrap_or(0.0);
        let whole = |v: &Value| v.as_u64().unwrap_or(0) as usize;
        Tables {
            goods: list(&data["goods"])
                .iter()
                .map(|g| Good {
                    id: text(&g["id"]),
                    name: text(&g["name"]),
                    path: text(&g["path"]),
                    value: whole(&g["value"]),
                    bulk: float(&g["bulk"]),
                    perishable: float(&g["perishable"]),
                    needs: list(&g["needs"]).iter().map(|p| (text(&p[0]), p[1].clone())).collect(),
                    tech: text(&g["tech"]),
                    needed: texts(&g["needed"]),
                })
                .collect(),
            recipes: list(&data["recipes"])
                .iter()
                .map(|r| Recipe {
                    id: text(&r["id"]),
                    name: text(&r["name"]),
                    tech: text(&r["tech"]),
                    inputs: list(&r["inputs"]).iter().map(texts).collect(),
                    value: whole(&r["value"]),
                    bulk: float(&r["bulk"]),
                    perishable: float(&r["perishable"]),
                    arms: float(&r["arms"]),
                })
                .collect(),
            fuels: texts(&data["fuels"]),
            techs: list(&data["techs"])
                .iter()
                .map(|t| Tech {
                    id: text(&t["id"]),
                    name: text(&t["name"]),
                    age: whole(&t["age"]),
                    requires: texts(&t["requires"]),
                    fx: t["fx"].clone(),
                })
                .collect(),
        }
    })
}

const STONE_ROWS: [&str; 7] = ["Limestone", "Sandstone", "Granite and gneiss", "Basalt and tuff", "Marble", "Slate", "Clay"];
const GEM_ROWS: [&str; 10] = [
    "Diamonds", "Rubies and sapphires", "Emeralds", "Aquamarine, tourmaline, topaz", "Opal", "Turquoise",
    "Lapis lazuli", "Amethyst", "Jade", "Garnet",
];
const REACH_ROWS: [&str; 2] = ["Coal (outcrop)", "Bitumen"];
const PROXY: f64 = 0.3;
const PLAIN_QUALITY: f64 = 0.7;
const GRADE_AT: [f64; 3] = [0.55, 0.74, 0.95];
pub const GRADE_PRICE: [f32; 4] = [0.6, 1.0, 1.6, 2.6];

/// The land cells' readings a good's needs ask about, in single precision as the bundle holds them.
pub struct Fields {
    cells: usize,
    readings: Vec<(&'static str, Vec<f32>)>,
    magic: Vec<f64>,
    coast: Vec<bool>,
    rock: Vec<u8>,
    rock_names: Vec<String>,
    names: Vec<String>,
    /// one row of `cells` for each name
    deposits: Vec<Vec<f64>>,
}

fn ramp(x: f32, a: f64, b: f64) -> f32 {
    ((x - a as f32) / (b - a).max(1e-9) as f32).clamp(0.0, 1.0)
}

fn ramp64(x: f64, a: f64, b: f64) -> f64 {
    ((x - a) / (b - a).max(1e-9)).clamp(0.0, 1.0)
}

fn trap(x: f32, [a, b, c, d]: [f64; 4]) -> f32 {
    let down = ((d as f32 - x) / (d - c).max(1e-9) as f32).clamp(0.0, 1.0);
    ramp(x, a, b).min(down)
}

impl Fields {
    /// `magic`: the field per land cell, or None where magic is off.
    pub fn new(bundle: &Bundle, magic: Option<&[f64]>) -> Fields {
        let land: Vec<usize> = bundle.i32s("land_cells").iter().map(|&c| c as usize).collect();
        let n = land.len();
        let pick = |key: &str| -> Vec<f32> {
            let all = bundle.f32s(key);
            land.iter().map(|&c| all[c]).collect()
        };
        let months = |key: &str| -> Vec<[f32; 12]> {
            let all = bundle.f32s(key);
            land.iter().map(|&c| std::array::from_fn(|m| all[m * bundle.cells + c])).collect()
        };
        let temp = months("temp_c");
        let rain = months("precip_mm");
        let terrain = bundle.u8s("terrain");
        let readings = vec![
            ("t", temp.iter().map(|t| t.iter().sum::<f32>() / 12.0).collect()),
            ("tmin", temp.iter().map(|t| t.iter().copied().fold(f32::INFINITY, f32::min)).collect()),
            ("rain", rain.iter().map(|r| r.iter().sum::<f32>()).collect()),
            ("soil", pick("soil")),
            ("elev", pick("elevation_m")),
            ("river", pick("river_q")),
            ("flood", pick("flood")),
            ("wet", pick("wetland")),
            ("pasture", pick("pasture")),
            ("volcano", pick("volcano")),
            ("slope", pick("slope_m_per_km").iter().map(|&v| v / 1000.0).collect()),
            ("lake", pick("lake_fraction")),
        ];
        let rock = bundle.u8s("rock");
        let names: Vec<String> = bundle.legend("resource").iter().map(|s| s.to_string()).collect();
        let mut f = Fields {
            cells: n,
            readings,
            magic: magic.map_or_else(|| vec![0.0; n], <[f64]>::to_vec),
            coast: land.iter().map(|&c| bundle.neighbours(c).iter().any(|&j| terrain[j as usize] == 0)).collect(),
            rock: land.iter().map(|&c| rock[c]).collect(),
            rock_names: bundle.legend("rock").iter().map(|s| s.to_string()).collect(),
            names,
            deposits: Vec::new(),
        };
        if bundle.has("resource") {
            let all = bundle.f32s("resource");
            f.deposits = (0..f.names.len())
                .map(|k| land.iter().map(|&c| all[k * bundle.cells + c] as f64).collect())
                .collect();
        }
        f.land_side(bundle, &land);
        f
    }

    fn reading(&self, key: &str) -> &[f32] {
        &self.readings.iter().find(|r| r.0 == key).unwrap_or_else(|| panic!("no reading '{key}'")).1
    }

    fn in_rock(&self, i: usize, names: &[&str]) -> bool {
        names.iter().any(|&n| self.rock_names.get(self.rock[i] as usize).is_some_and(|r| r == n))
    }

    fn deposit(&self, name: &str) -> Option<&[f64]> {
        self.names.iter().position(|n| n == name).and_then(|k| self.deposits.get(k)).map(Vec::as_slice)
    }

    /// A deposit as the bundle holds it, or nothing there.
    fn found(&self, name: &str, i: usize) -> f32 {
        self.deposit(name).map_or(0.0, |d| d[i] as f32)
    }

    /// 0 to 0.3: how well the old rock, height and slope rules are met for a row the bundle does not have.
    fn proxy(&self, kind: &str, name: &str, i: usize, granite_near: f64) -> f64 {
        let at = |key: &str| self.reading(key)[i];
        let (elev, slope, rain) = (at("elev"), at("slope"), at("rain"));
        let is = |names: &[&str]| self.in_rock(i, names) as u8 as f64;
        let arid = |_: ()| trap(rain, [-1.0, 0.0, 150.0, 300.0]) as f64;
        let s = match (kind, name) {
            ("Stone", "Limestone" | "Sandstone") => is(&[name]),
            ("Stone", "Granite and gneiss") => is(&["Granite", "Gneiss", "Shield granite-gneiss"]),
            ("Stone", "Basalt and tuff") => is(&["Basalt", "Andesite & rhyolite"]),
            ("Stone", "Marble") => {
                is(&["Limestone", "Slate & schist"])
                    * trap(elev, [300.0, 700.0, 3000.0, 4500.0]) as f64
                    * ramp(slope, 0.005, 0.03) as f64
            }
            ("Stone", "Slate") => is(&["Slate & schist"]) * ramp(slope, 0.0, 0.008) as f64,
            ("Stone", "Clay") => is(&["Young sediment", "Shale & mudstone"]),
            ("Gem", "Diamonds") => ((self.found("Diamonds", i) / PROXY as f32).clamp(0.0, 1.0)) as f64,
            ("Gem", "Rubies and sapphires") => {
                is(&["Slate & schist", "Gneiss", "Ophiolite & mélange"])
                    * trap(elev, [800.0, 1500.0, 4500.0, 6000.0]) as f64
                    * ramp(slope, 0.01, 0.03) as f64
            }
            ("Gem", "Emeralds") => {
                is(&["Slate & schist", "Ophiolite & mélange"])
                    * trap(elev, [900.0, 1500.0, 3500.0, 5000.0]) as f64
                    * ramp(slope, 0.012, 0.03) as f64
                    * ramp64(granite_near, 0.1, 0.4)
            }
            ("Gem", "Opal") => is(&["Sandstone"]) * arid(()) * trap(elev, [200.0, 400.0, 900.0, 1400.0]) as f64,
            ("Gem", "Turquoise") => (ramp(self.found("Copper", i), 0.15, 0.4) * arid(()) as f32) as f64,
            ("Gem", "Amethyst") => {
                is(&["Basalt", "Andesite & rhyolite"])
                    * trap(elev, [300.0, 600.0, 1800.0, 2800.0]) as f64
                    * ramp(slope, 0.002, 0.008) as f64
            }
            ("Gem", "Jade") => {
                is(&["Ophiolite & mélange", "Greenstone", "Slate & schist"])
                    * trap(elev, [500.0, 1000.0, 3500.0, 5000.0]) as f64
            }
            ("Gem", "Garnet") => {
                is(&["Slate & schist", "Gneiss"])
                    * trap(elev, [200.0, 500.0, 3500.0, 5000.0]) as f64
                    * ramp(slope, 0.004, 0.02) as f64
            }
            ("Reach", "Coal (outcrop)" | "Bitumen") => {
                let from = if name == "Bitumen" { "Oil and gas" } else { "Coal" };
                ((self.found(from, i) / 0.7).clamp(0.0, 1.0) * ramp(elev, 100.0, 600.0) * 1.4) as f64
            }
            _ => 0.0,
        };
        PROXY * s.clamp(0.0, 1.0)
    }

    /// Stone, gems and what can be dug at the surface: from the bundle, or made from the rock, height and slope.
    fn land_side(&mut self, bundle: &Bundle, land: &[usize]) {
        let volcano = self.reading("volcano").to_vec();
        let granite: Vec<f64> = (0..self.cells)
            .map(|i| {
                let here = self.in_rock(i, &["Granite", "Gneiss", "Shield granite-gneiss"]) as u8 as f64;
                here.max((0.3f32 * ramp(volcano[i], 0.0, 0.1)) as f64)
            })
            .collect();
        let sides: [(&str, &str, &[&str]); 3] =
            [("stone", "Stone", &STONE_ROWS), ("gem", "Gem", &GEM_ROWS), ("resource_reach", "Reach", &REACH_ROWS)];
        let mut deposits = self.deposits.clone();
        let mut names = self.names.clone();
        for (key, kind, wanted) in sides {
            let have: Vec<&str> = if bundle.has(key) { bundle.legend(key) } else { Vec::new() };
            for &name in wanted {
                names.push(format!("{kind}: {name}"));
                deposits.push(match have.iter().position(|&n| n == name) {
                    Some(k) => {
                        let all = bundle.f32s(key);
                        land.iter().map(|&c| all[k * bundle.cells + c] as f64).collect()
                    }
                    None => (0..self.cells).map(|i| self.proxy(kind, name, i, granite[i])).collect(),
                });
            }
        }
        // (with no resource rows of its own the bundle's names have no rows: keep the two in step)
        while deposits.len() < names.len() {
            deposits.insert(0, vec![0.0; self.cells]);
        }
        (self.names, self.deposits) = (names, deposits);
    }

    /// 0 to 1 for each land cell: how well it offers what the good needs.
    pub fn suitability(&self, good: &Good) -> Vec<f64> {
        let mut s = vec![1.0f64; self.cells];
        let four = |v: &Value| -> [f64; 4] { std::array::from_fn(|k| v[k].as_f64().unwrap_or(0.0)) };
        let two = |v: &Value| (v[0].as_f64().unwrap_or(0.0), v[1].as_f64().unwrap_or(0.0));
        for (key, need) in &good.needs {
            match key.as_str() {
                "t" | "rain" | "elev" => {
                    let (x, need) = (self.reading(key), four(need));
                    s.iter_mut().zip(x).for_each(|(s, &x)| *s *= trap(x, need) as f64);
                }
                "tmin" | "soil" | "river" | "flood" | "wet" | "pasture" | "volcano" | "slope" => {
                    let (x, (a, b)) = (self.reading(key), two(need));
                    s.iter_mut().zip(x).for_each(|(s, &x)| *s *= ramp(x, a, b) as f64);
                }
                "magic" => {
                    let (a, b) = two(need);
                    s.iter_mut().zip(&self.magic).for_each(|(s, &x)| *s *= ramp64(x, a, b));
                }
                "coast" => s.iter_mut().zip(&self.coast).for_each(|(s, &c)| *s *= c as u8 as f64),
                "water" => {
                    let (a, b) = two(need);
                    for (i, s) in s.iter_mut().enumerate() {
                        *s *= self.water(i, a, b);
                    }
                }
                "rock" => {
                    let names: Vec<&str> =
                        need.as_array().map_or(Vec::new(), |l| l.iter().filter_map(Value::as_str).collect());
                    for (i, s) in s.iter_mut().enumerate() {
                        *s *= self.in_rock(i, &names) as u8 as f64;
                    }
                }
                "ore" => {
                    let level = need[1].as_f64().unwrap_or(0.0);
                    match self.deposit(need[0].as_str().unwrap_or("")) {
                        None => s.fill(0.0),
                        Some(d) => s.iter_mut().zip(d).for_each(|(s, &x)| *s *= ramp64(x, level / 2.0, level)),
                    }
                }
                _ => {}
            }
        }
        s
    }

    /// The sea, a river of this size, or a lake.
    fn water(&self, i: usize, a: f64, b: f64) -> f64 {
        let river = ramp(self.reading("river")[i], a, b) as f64;
        let lake = ramp(self.reading("lake")[i], 0.02, 0.1) as f64;
        (self.coast[i] as u8 as f64).max(river).max(lake)
    }

    /// (can it be had, the grade 0 poor to 3 choice) for each land cell.
    pub fn graded(&self, good: &Good) -> Vec<(bool, usize)> {
        let suit = self.suitability(good);
        let ore = good.needs.iter().find(|n| n.0 == "ore").and_then(|n| self.deposit(n.1[0].as_str().unwrap_or("")));
        (0..self.cells)
            .map(|i| {
                if suit[i] < 0.5 {
                    return (false, 0);
                }
                let (mut logs, mut smooth) = (0.0, 0u32);
                for (key, need) in &good.needs {
                    let at = |k: usize| need[k].as_f64().unwrap_or(0.0);
                    let x = match key.as_str() {
                        "t" | "rain" => Some(closeness(self.reading(key)[i], std::array::from_fn(at))),
                        "elev" if at(3) - at(0) < 4000.0 => {
                            Some(closeness(self.reading(key)[i], std::array::from_fn(at)))
                        }
                        "water" => Some(self.water(i, at(0), at(1))),
                        "tmin" | "soil" | "river" | "flood" | "wet" | "pasture" | "volcano" | "slope" => {
                            Some(ramp(self.reading(key)[i], at(0), at(1)) as f64)
                        }
                        "magic" => Some(ramp64(self.magic[i], at(0), at(1))),
                        _ => None,
                    };
                    if let Some(x) = x {
                        logs += log(x.max(1e-3));
                        smooth += 1;
                    }
                }
                let (mut total, mut parts) = (0.0, 0u32);
                if smooth > 0 {
                    total += exp(logs / smooth as f64);
                    parts += 1;
                }
                if let Some(d) = ore {
                    total += (d[i] / 0.7).clamp(0.0, 1.0);
                    parts += 1;
                }
                let q = if parts > 0 { total / parts as f64 } else { PLAIN_QUALITY };
                (true, GRADE_AT.iter().filter(|&&g| q >= g).count())
            })
            .collect()
    }
}

/// 1 at the middle of the good range, falling to 0 at its far edges.
fn closeness(x: f32, [a, b, c, d]: [f64; 4]) -> f64 {
    (1.0 - (x - ((b + c) / 2.0) as f32).abs() / ((d - a) / 2.0).max(1e-9) as f32).clamp(0.0, 1.0) as f64
}

// snap:generated (docs/snapshot-plan.md)
crate::snap_struct!(Good { id, name, path, value, bulk, perishable, needs, tech, needed });
crate::snap_struct!(Recipe { id, name, tech, inputs, value, bulk, perishable, arms });
crate::snap_struct!(Tech { id, name, age, requires, fx });
crate::snap_struct!(Tables { goods, recipes, fuels, techs });
crate::snap_struct!(Fields { cells, readings, magic, coast, rock, rock_names, names, deposits });
