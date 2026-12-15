//! The map symbols shared by the realm map, the region map and the town plans, read from `web/symbols.json` (the same file the
//! atlas loads): each a few paths in a box 20 wide with its foot at the origin, in colour variants, and a table of rules that picks
//! a tree for a climate.

use std::collections::{BTreeMap, BTreeSet};
use std::sync::OnceLock;

use serde_json::Value;

pub struct Part {
    pub d: String,
    pub fill: Option<String>,
    pub stroke: Option<String>,
    pub sw: f64,
    pub opacity: f64,
}

pub struct Symbol {
    pub parts: Vec<Part>,
    pub variants: Vec<Vec<String>>,
}

pub struct Rule {
    pub tree: String,
    pub temp: [f64; 2],
    pub rain: [f64; 2],
    pub weight: f64,
    pub dense: f64,
}

pub struct Set {
    pub ink: String,
    pub symbols: BTreeMap<String, Symbol>,
    pub rules: Vec<Rule>,
}

static SET: OnceLock<Set> = OnceLock::new();

/// The shared symbols.
pub fn set() -> &'static Set {
    SET.get_or_init(|| Set::parse(include_str!("../../web/symbols.json")).expect("web/symbols.json is damaged"))
}

fn pair(v: &Value) -> [f64; 2] {
    [v[0].as_f64().unwrap_or(f64::MIN), v[1].as_f64().unwrap_or(f64::MAX)]
}

impl Set {
    pub fn parse(text: &str) -> Result<Set, String> {
        let v: Value = serde_json::from_str(text).map_err(|e| e.to_string())?;
        let ink = v["ink"].as_str().unwrap_or("#3b2c1d").to_string();
        let mut symbols = BTreeMap::new();
        for (id, s) in v["symbols"].as_object().ok_or("no symbols")? {
            let parts = s["parts"]
                .as_array()
                .ok_or("a symbol has no parts")?
                .iter()
                .map(|p| Part {
                    d: p["d"].as_str().unwrap_or("").to_string(),
                    fill: p["fill"].as_str().map(String::from),
                    stroke: p["stroke"].as_str().map(String::from),
                    sw: p["sw"].as_f64().unwrap_or(1.0),
                    opacity: p["opacity"].as_f64().unwrap_or(1.0),
                })
                .collect();
            let variants = s["variants"].as_array().map(|a| a.iter().map(|x| x.as_array().map(|c| c.iter().filter_map(|y| y.as_str().map(String::from)).collect()).unwrap_or_default()).collect()).unwrap_or_default();
            symbols.insert(id.clone(), Symbol { parts, variants });
        }
        let rules = v["rules"]
            .as_array()
            .map(|a| a.iter().map(|r| Rule { tree: r["tree"].as_str().unwrap_or("").to_string(), temp: pair(&r["temp"]), rain: pair(&r["rain"]), weight: r["weight"].as_f64().unwrap_or(1.0), dense: r["dense"].as_f64().unwrap_or(1.0) }).collect())
            .unwrap_or_default();
        Ok(Set { ink, symbols, rules })
    }

    /// The rule that gives the tree of a climate: among the rules that fit (mean temperature in C, rain in mm a year), one chosen by
    /// weight with `u` in [0, 1).
    pub fn pick(&self, temp: f64, rain: f64, u: f64) -> Option<&Rule> {
        let fits: Vec<&Rule> = self.rules.iter().filter(|r| temp >= r.temp[0] && temp <= r.temp[1] && rain >= r.rain[0] && rain <= r.rain[1]).collect();
        let total: f64 = fits.iter().map(|r| r.weight).sum();
        if fits.is_empty() || total <= 0.0 {
            return None;
        }
        let mut at = u.clamp(0.0, 0.999_999) * total;
        for r in &fits {
            if at < r.weight {
                return Some(r);
            }
            at -= r.weight;
        }
        fits.last().copied()
    }

    /// How many colour variants a symbol has.
    pub fn variants(&self, id: &str) -> usize {
        self.symbols.get(id).map_or(1, |s| s.variants.len().max(1))
    }

    /// The symbol as a group for `<defs>`: its id, at a scale (1 = 20 units wide), in a colour variant.
    pub fn group(&self, id: &str, variant: usize, scale: f64) -> String {
        let Some(s) = self.symbols.get(id) else { return String::new() };
        let colours: &[String] = s.variants.get(variant % s.variants.len().max(1)).map_or(&[], |v| v.as_slice());
        let colour = |c: &str| -> String {
            if c == "ink" {
                self.ink.clone()
            } else if let Some(n) = c.strip_prefix('@') {
                n.parse::<usize>().ok().and_then(|n| colours.get(n)).cloned().unwrap_or_else(|| "#888".into())
            } else {
                c.to_string()
            }
        };
        let mut out = format!("<g id=\"{}\" transform=\"scale({scale})\">", def_id(id, variant, scale));
        for p in &s.parts {
            let fill = p.fill.as_deref().map_or("none".to_string(), &colour);
            let stroke = p.stroke.as_deref().map_or(String::new(), |c| format!(" stroke=\"{}\" stroke-width=\"{}\" stroke-linecap=\"round\" stroke-linejoin=\"round\"", colour(c), p.sw));
            let opacity = if p.opacity < 1.0 { format!(" opacity=\"{}\"", p.opacity) } else { String::new() };
            out += &format!("<path d=\"{}\" fill=\"{fill}\"{stroke}{opacity}/>", p.d);
        }
        out + "</g>"
    }
}

/// A symbol drawn in place (for a plan that has no `<defs>`): its foot at (x, y), `scale` 1 = 20 units wide.
pub fn inline(id: &str, variant: usize, x: f64, y: f64, scale: f64) -> String {
    let g = set().group(id, variant, scale).replacen(&format!(" id=\"{}\"", def_id(id, variant, scale)), "", 1);
    format!("<g transform=\"translate({x:.1} {y:.1})\">{g}</g>")
}

pub fn def_id(id: &str, variant: usize, scale: f64) -> String {
    format!("{id}{variant}-{}", (scale * 100.0).round() as i64)
}

/// The symbols a picture uses: `use_tag` names one and remembers it, `defs` writes each once.
#[derive(Default)]
pub struct Used {
    seen: BTreeSet<(String, usize, i64)>,
}

impl Used {
    pub fn tag(&mut self, id: &str, variant: usize, scale: f64, x: f64, y: f64) -> String {
        let variant = variant % set().variants(id);
        self.seen.insert((id.to_string(), variant, (scale * 100.0).round() as i64));
        format!("<use href=\"#{}\" x=\"{x:.1}\" y=\"{y:.1}\"/>", def_id(id, variant, scale))
    }

    pub fn defs(&self) -> String {
        let s = set();
        format!("<defs>{}</defs>", self.seen.iter().map(|(id, v, sc)| s.group(id, *v, *sc as f64 / 100.0)).collect::<String>())
    }

    pub fn is_empty(&self) -> bool {
        self.seen.is_empty()
    }
}
