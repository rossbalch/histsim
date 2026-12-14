//! Settlement plans: a town seen strictly from above, as SVG, built to suit its land, climate and people
//! (legacy/python/histsim/townplan.py, where the rules are told). `draw(spec)` takes what is known of a town and returns a whole SVG
//! document. The same spec gives the same plan. One unit of the drawing is one metre.
//!
//! Chance is the Rust `Stream`, not NumPy's generator, so a plan keeps the Python plan's rules and look but not its
//! exact houses.

mod build;
mod damage;
mod districts;
mod land;
mod streets;
mod trees;
mod works;
pub use works::{works_of, WORKS};

use serde_json::Value;

use crate::rng::Stream;

pub const INK: &str = "#2a2118";

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct V(pub f64, pub f64);

impl std::ops::Add for V {
    type Output = V;
    fn add(self, o: V) -> V {
        V(self.0 + o.0, self.1 + o.1)
    }
}
impl std::ops::Sub for V {
    type Output = V;
    fn sub(self, o: V) -> V {
        V(self.0 - o.0, self.1 - o.1)
    }
}
impl std::ops::Mul<f64> for V {
    type Output = V;
    fn mul(self, k: f64) -> V {
        V(self.0 * k, self.1 * k)
    }
}
impl V {
    pub fn len(self) -> f64 {
        self.0.hypot(self.1)
    }
    pub fn dot(self, o: V) -> f64 {
        self.0 * o.0 + self.1 * o.1
    }
    pub fn dir(angle: f64) -> V {
        V(angle.cos(), angle.sin())
    }
    /// Turned a quarter: (-y, x).
    pub fn left(self) -> V {
        V(-self.1, self.0)
    }
    pub fn unit(self) -> V {
        self * (1.0 / self.len().max(1e-9))
    }
}

/// Chance with the calls the drawing is told in (NumPy's names).
pub struct G(Stream);

impl G {
    pub fn new(seed: i64, name: &str) -> G {
        G(Stream::new(seed, &format!("town/{name}"), 0, 0))
    }
    pub fn random(&mut self) -> f64 {
        self.0.random()
    }
    pub fn uniform(&mut self, a: f64, b: f64) -> f64 {
        a + (b - a) * self.0.random()
    }
    /// A whole number in [0, n).
    pub fn below(&mut self, n: usize) -> usize {
        self.0.below(n.max(1) as u64) as usize
    }
    /// A whole number in [lo, hi).
    pub fn integers(&mut self, lo: i64, hi: i64) -> i64 {
        lo + self.0.below((hi - lo).max(1) as u64) as i64
    }
    pub fn normal(&mut self, mean: f64, sd: f64) -> f64 {
        mean + sd * self.0.normal()
    }
    pub fn flip(&mut self) -> f64 {
        if self.random() < 0.5 { 1.0 } else { -1.0 }
    }
    pub fn pick<'a, T>(&mut self, items: &'a [T]) -> &'a T {
        &items[self.below(items.len())]
    }
    pub fn many(&mut self, a: f64, b: f64, count: usize) -> Vec<f64> {
        (0..count).map(|_| self.uniform(a, b)).collect()
    }
}

// How a people builds, where the land leaves them a choice: how streets run and what a house is shaped like.
#[derive(Clone, Copy)]
pub struct Tradition {
    pub streets: &'static str,
    pub plan: &'static str,
}

pub fn tradition(name: &str) -> Tradition {
    let (streets, plan) = match name {
        "courts" => ("organic", "courtyard"),
        "grid" => ("grid", "ranges"),
        "rings" => ("rings", "round"),
        "halls" => ("organic", "longhouse"),
        "domes" => ("organic", "dome"),
        _ => ("organic", "ranges"),
    };
    Tradition { streets, plan }
}

#[derive(Clone, Default)]
pub struct Materials {
    pub kind: &'static str,
    pub roof: &'static str,
    pub roofs: Vec<&'static str>,
    pub ground: &'static str,
    pub speck: &'static str,
    pub street: &'static str,
    pub wall: &'static str,
    pub field: &'static str,
    pub trees: &'static str,
    pub boat: &'static str,
    pub water: &'static str,
    pub deep: &'static str,
    pub rock: &'static str,
    pub stilts: bool,
}

pub fn materials(spec: &Value) -> Materials {
    let t = spec["temp"].as_f64().unwrap_or(10.0);
    let rain = spec["rain"].as_f64().unwrap_or(700.0);
    let relief = spec["relief"].as_str().unwrap_or("plain");
    let wooded = spec["wooded"].as_f64().unwrap_or(0.3);
    let wetland = spec["wetland"].as_bool().unwrap_or(false);
    if relief == "cavern" {
        return Materials { kind: "cavern", roof: "flat", roofs: vec!["#a89a8c", "#bba98f", "#8f8580", "#b08a6a", "#968aa0", "#7f8a8c"],
            ground: "#74675e", speck: "#4a413d", street: "#9d8e7d", wall: "#a79c90", field: "#5d4f6e", trees: "fungus", boat: "#5b4636",
            water: "#2c5560", deep: "#17353f", rock: "#2b2523", stilts: false };
    }
    if t < -6.0 {
        return Materials { kind: "snow", roof: "snowcap", roofs: vec!["#e6edf2", "#dae4ec", "#eef3f6", "#d2dde6"], ground: "#e9eef2",
            speck: "#c3d0db", street: "#cdd9e3", wall: "#f4f7f9", field: "#b9c6cf", trees: "pine", boat: "#6b4a33", water: "#35586f",
            deep: "#24435a", rock: "#8f857a", stilts: false };
    }
    let mut m = if rain < 350.0 && t > 12.0 {
        let mut m = Materials { kind: "adobe", roof: "flat", roofs: vec!["#e2cba2", "#d9bd8e", "#ead9b6", "#cfae80"], ground: "#c98f55",
            speck: "#a96f3d", street: "#e3d3ae", wall: "#d4b583", field: "#a9a35a", trees: "palm", boat: "#8a5a34", water: "#6f93a8",
            deep: "#557b94", rock: "#8f857a", stilts: false };
        if relief == "dunes" {
            m.ground = "#e0b878";
            m.speck = "#c79a5c";
            m.street = "#ecd7a8";
            m.field = "#7f9a48";
            m.water = "#3f8f8a";
            m.deep = "#2c6f74";
        }
        m
    } else if t < 3.0 {
        let low = wooded < 0.4;
        Materials { kind: "turf", roof: if low { "turf" } else { "shingle" },
            roofs: if low { vec!["#7f8a4e", "#8d9459", "#737b45", "#999468"] } else { vec!["#6b5543", "#7a6450", "#5d4a3a", "#87715b"] },
            ground: if t < -1.0 { "#dfe3dc" } else { "#a9b392" }, speck: if t < -1.0 { "#c4cabd" } else { "#8d9a76" },
            street: "#b8ad9a", wall: "#7a604a", field: "#a5a57a", trees: "pine", boat: "#6b4a33", water: "#4f6e82", deep: "#3c576c",
            rock: "#8f857a", stilts: false }
    } else if wetland || (t > 21.0 && rain > 1400.0) {
        Materials { kind: "thatch", roof: "thatch", roofs: vec!["#c9a45c", "#b98f4c", "#d6b56e", "#a98243"], ground: "#6f9a4d",
            speck: "#57833b", street: "#b79a6b", wall: "#8a6a42", field: "#7fae7a", trees: "jungle", boat: "#7b5432", water: "#4f8a83",
            deep: "#3b726f", rock: "#8f857a", stilts: true }
    } else if relief == "mountain" {
        Materials { kind: "stone", roof: "slate", roofs: vec!["#6f7b86", "#5f6b78", "#808a92", "#74707a"], ground: "#93a374",
            speck: "#7b8c5f", street: "#c9c2b2", wall: "#a8a399", field: "#b3a769", trees: "pine", boat: "#6b4a33", water: "#52798c",
            deep: "#3f6279", rock: "#8f857a", stilts: false }
    } else if t > 15.0 {
        Materials { kind: "tile", roof: "hip", roofs: vec!["#c4643d", "#b3532f", "#d07a4c", "#a8492c", "#cf8a58"], ground: "#a9b46d",
            speck: "#8f9d55", street: "#ded2b4", wall: "#cabfa6", field: "#c2ac5c", trees: "round", boat: "#8a5a34", water: "#3f7f8d",
            deep: "#2c6171", rock: "#8f857a", stilts: false }
    } else {
        Materials { kind: "timber", roof: "gable", roofs: vec!["#a5503a", "#8f4132", "#b86544", "#7f5a45", "#c08a4c"], ground: "#9bb872",
            speck: "#7fa25a", street: "#d6cdb8", wall: "#b7b0a1", field: "#c9ad62", trees: "round", boat: "#7b5432", water: "#3b6f76",
            deep: "#27525c", rock: "#8f857a", stilts: false }
    };
    m.rock = "#8f857a";
    m
}

/// A colour made darker (k < 1) or lighter (k > 1).
pub fn shade(colour: &str, k: f64) -> String {
    let part = |i: usize| i64::from_str_radix(&colour[i..i + 2], 16).unwrap_or(0) as f64;
    let (r, g, b) = (part(1), part(3), part(5));
    let f = |v: f64| -> i64 { if k <= 1.0 { (v * k) as i64 } else { (v + (255.0 - v) * (k - 1.0)) as i64 } };
    format!("#{:02x}{:02x}{:02x}", f(r).clamp(0, 255), f(g).clamp(0, 255), f(b).clamp(0, 255))
}

/// A number as short as a drawing needs: one decimal, no trailing zeros.
pub fn n(v: f64) -> String {
    let s = format!("{v:.1}");
    let s = s.trim_end_matches('0');
    s.trim_end_matches('.').to_string()
}

/// How much coarser a plan is drawn for the width of what it shows: 1 up to 2000 units, then in proportion (a city so great that
/// the page shows the whole canvas is drawn with fewer, larger trees and smoother lines, as it would be seen from far off).
pub fn coarse(view_width: f64) -> f64 {
    (view_width / 2000.0).max(1.0)
}

/// The line through `points` with those that lie within `eps` of a straight run left out (Ramer-Douglas-Peucker).
pub fn simplify(points: &[V], eps: f64) -> Vec<V> {
    if points.len() < 3 || eps <= 0.0 {
        return points.to_vec();
    }
    let mut keep = vec![false; points.len()];
    keep[0] = true;
    keep[points.len() - 1] = true;
    let mut todo = vec![(0usize, points.len() - 1)];
    while let Some((a, b)) = todo.pop() {
        let (p, q) = (points[a], points[b]);
        let run = q - p;
        let length = run.len().max(1e-9);
        let (mut far, mut at) = (0.0, a);
        for k in a + 1..b {
            let from = points[k] - p;
            let off = (run.0 * from.1 - run.1 * from.0).abs() / length;
            if off > far {
                far = off;
                at = k;
            }
        }
        if far > eps {
            keep[at] = true;
            todo.push((a, at));
            todo.push((at, b));
        }
    }
    points.iter().zip(&keep).filter(|(_, &k)| k).map(|(&p, _)| p).collect()
}

pub fn path(points: &[V], closed: bool) -> String {
    let mut s = String::from("M");
    for (k, p) in points.iter().enumerate() {
        if k > 0 {
            s.push('L');
        }
        s.push_str(&format!("{} {}", n(p.0), n(p.1)));
    }
    if closed {
        s.push('Z');
    }
    s
}

/// Wandering noise: `count` values within about ±scale, changing gently over `step` places.
pub fn smooth(g: &mut G, count: usize, scale: f64, step: usize) -> Vec<f64> {
    let knots = g.many(-scale, scale, count / step + 3);
    (0..count)
        .map(|k| {
            let x = k as f64 / step as f64;
            let i = x as usize;
            let f = (1.0 - ((x - i as f64) * std::f64::consts::PI).cos()) / 2.0;
            knots[i] * (1.0 - f) + knots[i + 1] * f
        })
        .collect()
}

/// NumPy's arange for floats.
pub fn arange(a: f64, b: f64, step: f64) -> Vec<f64> {
    let count = ((b - a) / step).ceil().max(0.0) as usize;
    (0..count).map(|i| a + i as f64 * step).collect()
}

pub fn escape(s: &str) -> String {
    s.replace('&', "&amp;").replace('<', "&lt;").replace('>', "&gt;").replace('"', "&quot;").replace('\'', "&#x27;")
}

pub fn draw(spec: &Value) -> String {
    build::draw(spec)
}

pub fn layer(name: &str, parts: &[String]) -> String {
    format!("<g class=\"l-{name}\">{}</g>", parts.concat())
}

/// NumPy's interp: the value at `x` of the line through (xs, ys), held flat beyond its ends.
pub fn interp(x: f64, xs: &[f64], ys: &[f64]) -> f64 {
    if x <= xs[0] {
        return ys[0];
    }
    if x >= xs[xs.len() - 1] {
        return ys[ys.len() - 1];
    }
    let k = xs.partition_point(|&v| v <= x);
    let (x0, x1) = (xs[k - 1], xs[k]);
    if x1 == x0 {
        return ys[k];
    }
    ys[k - 1] + (ys[k] - ys[k - 1]) * (x - x0) / (x1 - x0)
}

pub fn resample(points: &[V], step: f64) -> Vec<V> {
    if points.len() < 2 {
        return points.to_vec();
    }
    let mut d = vec![0.0];
    for w in points.windows(2) {
        d.push(d.last().unwrap() + (w[1] - w[0]).len());
    }
    let end = *d.last().unwrap();
    if end <= 0.0 {
        return vec![points[0]];
    }
    let xs: Vec<f64> = points.iter().map(|p| p.0).collect();
    let ys: Vec<f64> = points.iter().map(|p| p.1).collect();
    let mut at: Vec<f64> = Vec::new();
    let mut t = 0.0;
    while t < end {
        at.push(t);
        t += step;
    }
    at.push(end);
    at.iter().map(|&a| V(interp(a, &d, &xs), interp(a, &d, &ys))).collect()
}

/// A line from a to b that strays from straight.
pub fn wander(g: &mut G, a: V, b: V, sway: f64, step: f64) -> Vec<V> {
    let length = (b - a).len();
    let count = ((length / step) as usize).max(2) + 1;
    let across = V(-(b - a).1, (b - a).0) * (1.0 / length.max(1e-9));
    let mut off = smooth(g, count, sway, 5);
    let (o0, o1) = (off[0], off[count - 1]);
    (0..count)
        .map(|k| {
            let t = k as f64 / (count - 1) as f64;
            off[k] -= o0 * (1.0 - t) + o1 * t;
            a + (b - a) * t + across * off[k]
        })
        .collect()
}

/// A grid of flags, one cell a metre.
#[derive(Clone)]
pub struct Grid {
    pub w: usize,
    pub h: usize,
    pub v: Vec<bool>,
}

impl Grid {
    pub fn new(w: usize, h: usize) -> Grid {
        Grid { w, h, v: vec![false; w * h] }
    }
    pub fn inside(&self, p: V) -> bool {
        p.0 >= 0.0 && p.0 < self.w as f64 && p.1 >= 0.0 && p.1 < self.h as f64
    }
    pub fn at(&self, p: V) -> bool {
        !self.v.is_empty() && self.inside(p) && self.v[p.1 as usize * self.w + p.0 as usize]
    }
    pub fn or(&mut self, o: &Grid) {
        for (a, b) in self.v.iter_mut().zip(&o.v) {
            *a |= *b;
        }
    }
    pub fn clear_where(&mut self, o: &Grid) {
        for (a, b) in self.v.iter_mut().zip(&o.v) {
            *a &= !*b;
        }
    }
}

/// What stands where, one cell a metre: so that nothing is built on water, rock, road or another house.
pub struct Ground {
    pub w: usize,
    pub h: usize,
    pub full: Grid,
    pub water: Grid,
    pub sea: Grid,
    pub rock: Grid,
    /// kept for the great buildings, before the lanes are laid
    pub reserved: Grid,
}

impl Ground {
    pub fn new(w: usize, h: usize) -> Ground {
        Ground { w, h, full: Grid::new(w, h), water: Grid::new(w, h), sea: Grid::new(w, h), rock: Grid::new(w, h), reserved: Grid::new(w, h) }
    }

    /// The cells inside a polygon.
    pub fn polygon(&self, pts: &[V]) -> Grid {
        let mut hit = Grid::new(self.w, self.h);
        for k in 0..pts.len() {
            let (V(x1, y1), V(x2, y2)) = (pts[k], pts[(k + 1) % pts.len()]);
            if y1 == y2 {
                continue;
            }
            let (low, high) = if y1 < y2 { (y1, y2) } else { (y2, y1) };
            let r0 = (low as i64).max(0);
            let r1 = ((high as i64) + 1).min(self.h as i64);
            for row in r0..r1 {
                let ys = row as f64 + 0.5;
                if !(ys >= low && ys < high) {
                    continue;
                }
                let xs = x1 + (ys - y1) / (y2 - y1) * (x2 - x1);
                let base = row as usize * self.w;
                // cells whose centre lies left of xs
                let upto = ((xs - 0.5).ceil().max(0.0) as usize).min(self.w);
                for c in 0..upto {
                    if (c as f64 + 0.5) < xs {
                        hit.v[base + c] ^= true;
                    }
                }
            }
        }
        hit
    }

    pub fn stroke(&self, layer: &mut Grid, points: &[V], radius: f64) {
        let r = radius.ceil() as i64;
        let mut disc: Vec<(i64, i64)> = Vec::new();
        for oy in -r..=r {
            for ox in -r..=r {
                if (ox * ox + oy * oy) as f64 <= radius * radius {
                    disc.push((ox, oy));
                }
            }
        }
        for p in resample(points, (radius / 2.0).max(1.0)) {
            for &(ox, oy) in &disc {
                let (x, y) = ((p.0 + ox as f64) as i64, (p.1 + oy as f64) as i64);
                if x >= 0 && x < self.w as i64 && y >= 0 && y < self.h as i64 {
                    layer.v[y as usize * self.w + x as usize] = true;
                }
            }
        }
    }

    /// The cells of a w by d rectangle turned `angle` about (cx, cy), or None if any lies off the canvas.
    pub fn cells(&self, cx: f64, cy: f64, angle: f64, w: f64, d: f64) -> Option<Vec<usize>> {
        let (nu, nv) = (((w as i64) + 1).max(2) as usize, ((d as i64) + 1).max(2) as usize);
        let (c, s) = (angle.cos(), angle.sin());
        let mut out = Vec::with_capacity(nu * nv);
        for j in 0..nv {
            let v = (-0.5 + j as f64 / (nv - 1) as f64) * d;
            for i in 0..nu {
                let u = (-0.5 + i as f64 / (nu - 1) as f64) * w;
                let (x, y) = ((cx + u * c - v * s) as i64, (cy + u * s + v * c) as i64);
                if x < 0 || y < 0 || x >= self.w as i64 || y >= self.h as i64 {
                    return None;
                }
                out.push(y as usize * self.w + x as usize);
            }
        }
        Some(out)
    }

    /// Claim a rectangle if nothing is there.
    #[allow(clippy::too_many_arguments)]
    pub fn take(&mut self, cx: f64, cy: f64, angle: f64, w: f64, d: f64, gap: f64, within: Option<&Grid>, over_water: bool) -> bool {
        if !(0.0 <= cx && cx < self.w as f64 && 0.0 <= cy && cy < self.h as f64) || self.full.v[cy as usize * self.w + cx as usize] {
            return false;
        }
        let Some(around) = self.cells(cx, cy, angle, w + 2.0 * gap, d + 2.0 * gap) else { return false };
        if around.iter().any(|&i| self.full.v[i] || self.rock.v[i]) {
            return false;
        }
        if !over_water && around.iter().any(|&i| self.water.v[i]) {
            return false;
        }
        if let Some(wi) = within {
            if !around.iter().all(|&i| wi.v.get(i).copied().unwrap_or(false)) {
                return false;
            }
        }
        if let Some(mine) = self.cells(cx, cy, angle, w, d) {
            for i in mine {
                self.full.v[i] = true;
            }
        }
        true
    }

    pub fn reserve(&mut self, cx: f64, cy: f64, w: f64, d: f64) {
        if let Some(at) = self.cells(cx, cy, 0.0, w, d) {
            for i in at {
                self.reserved.v[i] = true;
            }
        }
    }
}

// The land of a site is laid at one scale whatever the town's size, on a canvas large enough for the greatest town,
// and the town is grown on it in fixed steps outward: so the river, the shore and the old streets stay where they
// were as it grows. The page shows as much of the canvas as the town needs.
pub const CANVAS: (usize, usize) = (4000, 2828); // metres, in the ratio of ISO A paper (1 : root 2), landscape
pub const SITE: f64 = 260.0;
pub const GAP: f64 = 44.0;
/// People (at true scale) above which the far houses are drawn plain, to keep a great city's drawing small.
pub const LIGHT_AT: i64 = 15000;
pub const GREEN_AT: [f64; 3] = [300.0, 2500.0, 6000.0];

pub fn steps() -> Vec<f64> {
    (0..32).map(|k| 64.0 * 1.12f64.powi(k)).collect() // (the first 24 steps are the ones a canvas of 2000 metres held)
}

/// The people's standing, 0 for a village to 1 for a city.
pub fn size_of(pop: f64) -> f64 {
    (((pop.max(1.0)).log10() - 2.3) / 1.8).clamp(0.0, 1.0)
}

/// People a square metre: villages lie loose.
pub fn area_of(pop: f64) -> f64 {
    pop / (0.0065 + 0.0095 * size_of(pop))
}

pub fn people_in(area: f64) -> f64 {
    let bisect = |top: f64| {
        let (mut low, mut high) = (0.0, top);
        for _ in 0..30 {
            let mid = (low + high) / 2.0;
            if area_of(mid) < area {
                low = mid;
            } else {
                high = mid;
            }
        }
        low
    };
    // (the search the plans of towns up to 40,000 have always made, and a wider one for the greater cities)
    let people = bisect(40000.0);
    if people < 39999.0 { people } else { bisect(400000.0) }
}

pub struct Plan {
    pub spec: Value,
    pub seed: i64,
    pub g: G,
    pub mat: Materials,
    pub trad: Tradition,
    pub pop: i64,
    pub peak: i64,
    /// metres to a canvas unit (1 up to the greatest city laid out at true scale)
    pub metres: f64,
    /// a great city: the houses far from its middle are drawn plain
    pub light: bool,
    pub town: f64,
    pub cavern: bool,
    pub s: f64,
    pub shape: String,
    pub compact: f64,
    pub r: f64,
    pub w: usize,
    pub h: usize,
    pub view: (f64, f64, f64, f64),
    pub ground: Ground,
    pub centre: V,
    pub base_art: Vec<String>,
    /// (spot, art, kept even where the town stands)
    pub scatter: Vec<(V, String, bool)>,
    pub under: Vec<String>,
    pub river_art: Vec<String>,
    pub tunnels: Vec<(f64, Vec<V>)>,
    /// (points, width, main)
    pub roads: Vec<(Vec<V>, f64, bool)>,
    pub top: Vec<String>,
    pub trees: Vec<String>,
    pub labels: Vec<(f64, f64, String, f64)>,
    pub green_spots: Vec<(V, f64, f64, f64, f64)>,
    pub spots: std::collections::BTreeMap<String, V>,
    pub sea_dir: Option<V>,
    pub shore: Vec<V>,
    pub river_line: Option<Vec<V>>,
    pub river_width: f64,
    pub pool: V,
    pub main_angles: Vec<f64>,
    pub axis: Option<f64>,
    pub step: f64,
    pub high: Vec<f64>,
    pub hw: usize,
    pub hh: usize,
    pub gx: Vec<f64>,
    pub gy: Vec<f64>,
    pub flat: Vec<bool>,
    pub interval: f64,
    pub acropolis: Option<V>,
    pub within: Grid,
    pub laid: Grid,
    pub ring: Vec<V>,
    pub open_side: Vec<bool>,
    pub ring_at: (Vec<f64>, Vec<f64>),
    pub plaza: f64,
    pub walls_of_earth: Vec<String>,
    pub stairs: Vec<String>,
    pub homes: Vec<(f64, f64, f64)>,
    /// the districts: where each lies and its class
    pub district_list: Vec<(V, districts::Class)>,
    /// the roof tone of the district being built in
    pub scar_list: Vec<damage::Scar>,
    pub foreign: std::collections::BTreeMap<usize, String>,
    pub far: std::collections::BTreeMap<String, String>,
    pub roof_tone: Option<&'static str>,
    pub stores: bool,
    pub under_fields: Vec<String>,
    pub cleared: Vec<(V, f64)>,
    pub quarter_names: std::collections::BTreeSet<String>,
    pub trodden: Option<Vec<V>>,
}

impl Plan {
    pub fn new(spec: &Value) -> Plan {
        let seed = spec["seed"].as_i64().unwrap_or(1);
        let mat = materials(spec);
        let trad = tradition(spec["tradition"].as_str().unwrap_or("lanes"));
        let pop = spec["population"].as_i64().unwrap_or(40).max(40);
        let peak = spec["peak"].as_i64().unwrap_or(0).max(pop);
        let town = size_of(peak as f64);
        let metres = spec["metres_per_unit"].as_f64().unwrap_or(1.0).max(1.0);
        let light = peak > LIGHT_AT;
        let relief = spec["relief"].as_str().unwrap_or("plain");
        let cavern = relief == "cavern";
        let s = match relief {
            "cavern" => 320.0,
            "canyon" | "mountain" => 340.0,
            _ => SITE,
        };
        let mut shape = spec["shape"].as_str().map(String::from);
        if shape.is_none() {
            shape = match trad.streets {
                "rings" => Some("round".into()),
                "grid" => Some("square".into()),
                _ => None,
            };
        }
        let shape = shape.unwrap_or_else(|| {
            if trad.plan == "longhouse" {
                "ribbon".into()
            } else {
                let mut g = G::new(seed, "shape");
                ["sprawl", "sprawl", "sprawl", "ribbon", "round"][g.below(5)].to_string()
            }
        });
        let shape = if cavern { "round".to_string() } else { shape };
        let compact = match trad.plan {
            "longhouse" => 0.82 * 0.82,
            "dome" => 0.85 * 0.85,
            _ => 1.0,
        };
        let r = (area_of(peak as f64) * compact / std::f64::consts::PI).sqrt().max(80.0);
        let (w, h) = CANVAS;
        Plan {
            spec: spec.clone(), seed, g: G::new(seed, "buildings"), mat, trad, pop, peak, metres, light, town, cavern, s, shape, compact, r, w, h,
            view: (0.0, 0.0, w as f64, h as f64), ground: Ground::new(w, h), centre: V(w as f64 / 2.0, h as f64 / 2.0),
            base_art: vec![], scatter: vec![], under: vec![], river_art: vec![], tunnels: vec![], roads: vec![], top: vec![],
            trees: vec![], labels: vec![], green_spots: vec![], spots: Default::default(), sea_dir: None, shore: vec![],
            river_line: None, river_width: 0.0, pool: V(0.0, 0.0), main_angles: vec![], axis: None, step: 4.0, high: vec![], hw: 0,
            hh: 0, gx: vec![], gy: vec![], flat: vec![], interval: 5.0, acropolis: None, within: Grid::new(0, 0), laid: Grid::new(0, 0),
            ring: vec![], open_side: vec![], ring_at: (vec![], vec![]), plaza: 13.0, walls_of_earth: vec![], stairs: vec![], homes: vec![], district_list: vec![], roof_tone: None, far: Default::default(), scar_list: vec![], foreign: Default::default(), stores: false, under_fields: vec![], cleared: vec![],
            quarter_names: Default::default(), trodden: None,
        }
    }

    pub fn stream(&self, name: &str) -> G {
        G::new(self.seed, name)
    }

    pub fn seen(&self, p: V, pad: f64) -> bool {
        let (x, y, w, h) = self.view;
        x - pad <= p.0 && p.0 <= x + w + pad && y - pad <= p.1 && p.1 <= y + h + pad
    }

    pub fn word_at(&self, k: usize) -> Option<String> {
        let words = self.spec["words"].as_array()?;
        if words.is_empty() {
            return None;
        }
        words[k % words.len()].as_str().map(String::from)
    }
}
