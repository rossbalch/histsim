//! The land of a plan: shore, river, rock, caves, sand, ice and the rise and fall of the ground.

use std::collections::HashMap;
use std::f64::consts::{PI, TAU};

use super::{coarse, layer, n, path, simplify, resample, shade, smooth, wander, Grid, Plan, G, INK, V};

fn linspace(a: f64, b: f64, count: usize) -> Vec<f64> {
    (0..count).map(|k| a + (b - a) * k as f64 / (count - 1) as f64).collect()
}

/// The outlines of where a gridded field (a value every `step` metres) is above zero, as closed loops.
pub fn contours(field: &[f64], ny0: usize, nx0: usize, step: f64) -> Vec<Vec<V>> {
    let (ny, nx) = (ny0 + 2, nx0 + 2);
    let mut f = vec![-1.0; ny * nx];
    for y in 0..ny0 {
        for x in 0..nx0 {
            f[(y + 1) * nx + x + 1] = field[y * nx0 + x];
        }
    }
    let inside = |y: usize, x: usize| f[y * nx + x] > 0.0;
    let table = |c: u8| -> &'static [&'static str] {
        match c {
            1 => &["LT"], 2 => &["TR"], 3 => &["LR"], 4 => &["RB"], 5 => &["LT", "RB"], 6 => &["TB"], 7 => &["LB"],
            8 => &["BL"], 9 => &["TB"], 10 => &["TR", "BL"], 11 => &["RB"], 12 => &["LR"], 13 => &["TR"], 14 => &["LT"],
            _ => &[],
        }
    };
    let edge = |c: char, y: usize, x: usize| -> i64 {
        (match c {
            'T' => y * nx + x,
            'B' => (y + 1) * nx + x,
            'L' => ny * nx + y * nx + x,
            _ => ny * nx + y * nx + x + 1,
        }) as i64
    };
    let mut order: Vec<i64> = Vec::new();
    let mut near: HashMap<i64, Vec<i64>> = HashMap::new();
    for y in 0..ny - 1 {
        for x in 0..nx - 1 {
            let c = u8::from(inside(y, x)) + u8::from(inside(y, x + 1)) * 2 + u8::from(inside(y + 1, x + 1)) * 4 + u8::from(inside(y + 1, x)) * 8;
            for pair in table(c) {
                let mut it = pair.chars();
                let (a, b) = (edge(it.next().unwrap(), y, x), edge(it.next().unwrap(), y, x));
                for (k, o) in [(a, b), (b, a)] {
                    if !near.contains_key(&k) {
                        order.push(k);
                    }
                    near.entry(k).or_default().push(o);
                }
            }
        }
    }
    let point = |key: i64| -> V {
        let size = (ny * nx) as i64;
        let (down, key) = (key >= size, key % size);
        let (y, x) = ((key / nx as i64) as usize, (key % nx as i64) as usize);
        let a = f[y * nx + x];
        let b = if down { f[(y + 1) * nx + x] } else { f[y * nx + x + 1] };
        let t = if a != b { a / (a - b) } else { 0.5 };
        if down { V((x as f64 - 1.0) * step, (y as f64 - 1.0 + t) * step) } else { V((x as f64 - 1.0 + t) * step, (y as f64 - 1.0) * step) }
    };
    let mut loops = Vec::new();
    let mut done: std::collections::HashSet<i64> = Default::default();
    for &start in &order {
        if done.contains(&start) {
            continue;
        }
        let (mut chain, mut last, mut here) = (Vec::new(), None::<i64>, start);
        while !done.contains(&here) {
            done.insert(here);
            chain.push(point(here));
            let next = near[&here].iter().copied().find(|k| Some(*k) != last && !done.contains(k));
            let Some(nxt) = next else { break };
            last = Some(here);
            here = nxt;
        }
        if chain.len() > 5 {
            let mut out = Vec::with_capacity(chain.len() * 2);
            for i in 0..chain.len() {
                let (p, q) = (chain[i], chain[(i + 1) % chain.len()]);
                out.push(p * 0.75 + q * 0.25);
                out.push(p * 0.25 + q * 0.75);
            }
            loops.push(out);
        }
    }
    loops
}

fn percentile(values: &[f64], q: f64) -> f64 {
    let mut v: Vec<f64> = values.to_vec();
    v.sort_by(|a, b| a.total_cmp(b));
    let at = q / 100.0 * (v.len() - 1) as f64;
    let (i, f) = (at.floor() as usize, at - at.floor());
    if i + 1 < v.len() { v[i] * (1.0 - f) + v[i + 1] * f } else { v[i] }
}

impl Plan {
    pub fn sea(&mut self) {
        let Some(bearing) = self.spec["coast"].as_f64() else {
            self.sea_dir = None;
            return;
        };
        let a = (bearing - 90.0).to_radians();
        let d = V::dir(a);
        let side = d.left();
        self.sea_dir = Some(d);
        let (w, s) = (self.w as f64, self.s);
        let t = linspace(-w, w, 400);
        let big = smooth(&mut self.g, t.len(), s * 0.13, 12);
        let small = smooth(&mut self.g, t.len(), 7.0, 3);
        let shore: Vec<V> = t
            .iter()
            .enumerate()
            .map(|(k, &tt)| {
                let off = s * 0.42 + big[k] + small[k] - s * 0.2 * (-(tt / (s * 0.45)).powi(2)).exp();
                self.centre + side * tt + d * off
            })
            .collect();
        self.shore = shore.clone();
        let mut poly = shore.clone();
        poly.extend(shore.iter().rev().map(|&p| p + d * (w * 2.0)));
        self.ground.sea = self.ground.polygon(&poly);
        let sea = self.ground.sea.clone();
        self.ground.water.or(&sea);
        let m = self.mat.clone();
        self.under.push(format!("<path d=\"{}\" fill=\"{}\" stroke=\"{}\" stroke-width=\"7\" stroke-linejoin=\"round\"/>", path(&poly, true), m.water, shade(m.ground, 1.35)));
        self.under.push(format!("<path d=\"{}\" fill=\"none\" stroke=\"{INK}\" stroke-width=\"1.6\"/>", path(&poly, true)));
        for (k, grow) in [(1.0, 28.0), (2.0, 70.0)] {
            let mut inner = poly.clone();
            for p in inner.iter_mut().take(shore.len()) {
                *p = *p + d * grow;
            }
            self.under.push(format!("<path d=\"{}\" fill=\"{}\" opacity=\"{}\"/>", path(&inner, true), m.deep, 0.35 * k));
        }
    }

    /// Pack ice along the shore, and loose floes further out.
    pub fn floes(&mut self) {
        let Some(d) = self.sea_dir else { return };
        if self.mat.kind != "snow" {
            return;
        }
        let side = d.left();
        for (far, size, count) in [(7.0, 9.0, 120), (26.0, 12.0, 60), (60.0, 9.0, 70), (130.0, 7.0, 50)] {
            for _ in 0..count {
                let s = self.shore[self.g.below(self.shore.len())];
                let (a, b) = (self.g.uniform(far * 0.4, far * 1.6), self.g.uniform(-8.0, 8.0));
                let p = s + d * a + side * b;
                if !self.ground.sea.at(p) {
                    continue;
                }
                let k = self.g.integers(5, 9) as usize;
                let unit: Vec<V> = (0..k)
                    .map(|i| {
                        let an = i as f64 * TAU / k as f64 + self.g.uniform(-0.3, 0.3);
                        V(an.cos(), an.sin())
                    })
                    .collect();
                let size_k = size * self.g.uniform(0.35, 1.2);
                let pts: Vec<V> = unit.iter().map(|&u| p + u * (size_k * self.g.uniform(0.6, 1.1))).collect();
                let shadow: Vec<V> = pts.iter().map(|&q| q + V(1.5, 2.0)).collect();
                let tone = self.g.uniform(0.94, 1.06);
                self.under.push(format!(
                    "<path d=\"{}\" fill=\"#16303f\" opacity=\"0.35\"/><path d=\"{}\" fill=\"{}\" stroke=\"#6f8ea3\" stroke-width=\"0.8\" stroke-linejoin=\"round\"/>",
                    path(&shadow, true), path(&pts, true), shade("#dce8ef", tone)
                ));
            }
        }
    }

    // ── under the mountain ──
    /// Solid rock, with a great hollow in it and a few passages out; a chasm and a still lake.
    pub fn cave(&mut self) {
        let m = self.mat.clone();
        let (r, w, h) = (self.s, self.w as f64, self.h as f64);
        let t: Vec<f64> = (0..120).map(|k| TAU * k as f64 / 120.0).collect();
        let big = smooth(&mut self.g, t.len(), r * 0.2, 11);
        let small = smooth(&mut self.g, t.len(), r * 0.07, 3);
        let floor: Vec<V> = t
            .iter()
            .enumerate()
            .map(|(k, &tt)| {
                let rad = r * 1.3 + big[k] + small[k];
                self.centre + V(tt.cos() * rad * 1.12, tt.sin() * rad * 0.9)
            })
            .collect();
        for v in self.ground.rock.v.iter_mut() {
            *v = true;
        }
        let hollow = self.ground.polygon(&floor);
        self.ground.rock.clear_where(&hollow);
        let wide = (r * 0.085).max(12.0);
        let start = self.g.uniform(0.0, TAU);
        for k in 0..3 {
            let a = start + k as f64 * 2.1 + self.g.uniform(-0.25, 0.25);
            let end = self.centre + V::dir(a) * w;
            let line = wander(&mut self.g, self.centre, end, r * 0.09, 12.0);
            self.tunnels.push((a, line.clone()));
            let mut clear = Grid::new(self.w, self.h);
            self.ground.stroke(&mut clear, &line, wide);
            self.ground.rock.clear_where(&clear);
        }
        let first = path(&floor, true);
        let lines: Vec<String> = self.tunnels.iter().map(|(_, l)| path(l, false)).collect();
        self.base_art.push(format!("<path d=\"{first}\" fill=\"none\" stroke=\"#0f0b0a\" stroke-width=\"16\" stroke-linejoin=\"round\"/>"));
        for d in &lines {
            self.base_art.push(format!("<path d=\"{d}\" fill=\"none\" stroke=\"#0f0b0a\" stroke-width=\"{}\" stroke-linejoin=\"round\"/>", n(wide * 2.0 + 12.0)));
        }
        self.base_art.push(format!("<path d=\"{first}\" fill=\"{}\"/>", m.ground));
        for d in &lines {
            self.base_art.push(format!("<path d=\"{d}\" fill=\"none\" stroke=\"{}\" stroke-width=\"{}\" stroke-linejoin=\"round\"/>", m.ground, n(wide * 2.0)));
        }
        for _ in 0..(w * h / 900.0) as usize {
            let p = V(self.g.uniform(0.0, w), self.g.uniform(0.0, h));
            if self.ground.rock.at(p) {
                let near = [V(22.0, 0.0), V(-22.0, 0.0), V(0.0, 22.0), V(0.0, -22.0)]
                    .iter()
                    .any(|&q| !self.ground.rock.at(p + q) && self.ground.rock.inside(p + q));
                let tone = if near { self.g.uniform(1.12, 1.45) } else { self.g.uniform(0.9, 1.25) };
                let size = if near { self.g.uniform(8.0, 15.0) } else { self.g.uniform(5.0, 22.0) };
                let art = self.crag(p, size, &shade(m.rock, tone));
                self.scatter.push((p, art, false));
            }
        }
        // a chasm across one side of the hollow, and a lake against the other
        let a = start + 1.05;
        let u = V::dir(a);
        let v = u.left();
        let line = wander(&mut self.g, self.centre + u * (r * 0.55) - v * (r * 1.7), self.centre + u * (r * 0.55) + v * (r * 1.7), r * 0.16, 9.0);
        let width = (r * 0.08).max(10.0);
        self.river_width = width;
        let mut gap = Grid::new(self.w, self.h);
        self.ground.stroke(&mut gap, &line, width / 2.0);
        for (i, g) in gap.v.iter().enumerate() {
            if *g && !self.ground.rock.v[i] {
                self.ground.water.v[i] = true;
            }
        }
        let inside: Vec<V> = resample(&line, 4.0).into_iter().filter(|&p| !self.ground.rock.at(p)).collect();
        self.river_line = Some(line);
        if inside.len() > 2 {
            for (w, colour) in [(width + 5.0, "#a69a8c"), (width + 1.0, "#15100f"), (width * 0.55, "#030202")] {
                self.river_art.push(format!("<path d=\"{}\" fill=\"none\" stroke=\"{colour}\" stroke-width=\"{}\" stroke-linejoin=\"bevel\"/>", path(&inside, false), n(w)));
            }
        }
        let a = start + 3.6;
        let pool = self.centre + V(a.cos() * 1.12, a.sin() * 0.9) * (r * 1.02);
        let wob = smooth(&mut self.g, 40, r * 0.09, 5);
        let edge: Vec<V> = (0..40)
            .map(|i| {
                let k = TAU * i as f64 / 40.0;
                pool + V(k.cos(), k.sin()) * (r * 0.34 + wob[i])
            })
            .collect();
        let lake = self.ground.polygon(&edge);
        for (i, g) in lake.v.iter().enumerate() {
            if *g && !self.ground.rock.v[i] {
                self.ground.water.v[i] = true;
            }
        }
        let inner: Vec<V> = edge.iter().map(|&e| pool + (e - pool) * 0.62).collect();
        self.under.push(format!(
            "<path d=\"{}\" fill=\"{}\" stroke=\"#a69a8c\" stroke-width=\"5\" stroke-linejoin=\"round\"/><path d=\"{}\" fill=\"{}\"/>",
            path(&edge, true), m.water, path(&inner, true), m.deep
        ));
    }

    // ── open sand ──
    pub fn dunes(&mut self) {
        let m = self.mat.clone();
        let (w, h) = (self.w as f64, self.h as f64);
        for _ in 0..(w * h / 3800.0) as usize {
            let c = V(self.g.uniform(0.0, w), self.g.uniform(0.0, h));
            let long = self.g.uniform(30.0, 85.0);
            let a = -0.55 + self.g.uniform(-0.18, 0.18);
            let crest = format!("M{} {}Q0 {} {} {}", n(-long / 2.0), n(long * 0.16), n(-long * 0.24), n(long / 2.0), n(long * 0.16));
            let art = format!(
                "<g transform=\"translate({} {}) rotate({})\"><path d=\"{crest}Q0 {} {} {}Z\" fill=\"{}\"/><path d=\"{crest}\" fill=\"none\" stroke=\"{}\" stroke-width=\"2.2\" stroke-linecap=\"round\"/></g>",
                n(c.0), n(c.1), n(a.to_degrees()), n(long * 0.04), n(-long / 2.0), n(long * 0.16), shade(m.ground, 0.84), shade(m.ground, 1.4)
            );
            self.scatter.push((c, art, true));
        }
    }

    pub fn oasis(&mut self) {
        if !self.spec["oasis"].as_bool().unwrap_or(false) {
            return;
        }
        let (m, r) = (self.mat.clone(), self.s);
        let a = self.g.uniform(0.0, TAU);
        self.pool = self.centre + V::dir(a) * (r * 0.62);
        let wob = smooth(&mut self.g, 48, r * 0.07, 6);
        let pool = self.pool;
        let edge: Vec<V> = (0..48)
            .map(|i| {
                let k = TAU * i as f64 / 48.0;
                pool + V(k.cos() * 1.25, k.sin() * 0.85) * (r * 0.27 + wob[i])
            })
            .collect();
        let lake = self.ground.polygon(&edge);
        self.ground.water.or(&lake);
        let green: Vec<V> = edge.iter().map(|&e| pool + (e - pool) * 1.55).collect();
        let mid: Vec<V> = edge.iter().map(|&e| pool + (e - pool) * 1.22).collect();
        let inner: Vec<V> = edge.iter().map(|&e| pool + (e - pool) * 0.58).collect();
        self.base_art.push(format!("<path d=\"{}\" fill=\"#a8ad5a\" opacity=\"0.8\"/><path d=\"{}\" fill=\"#7f9a48\"/>", path(&green, true), path(&mid, true)));
        self.under.push(format!("<path d=\"{}\" fill=\"{}\" stroke=\"{INK}\" stroke-width=\"1.4\"/><path d=\"{}\" fill=\"{}\"/>", path(&edge, true), m.water, path(&inner, true), m.deep));
    }

    /// Palms crowded about the water.
    pub fn palms(&mut self) {
        if !self.spec["oasis"].as_bool().unwrap_or(false) {
            return;
        }
        let r = self.s;
        for _ in 0..(r * 1.6) as usize {
            let a = self.g.uniform(0.0, TAU);
            let dist = r * self.g.uniform(0.2, 0.58);
            let p = self.pool + V(a.cos() * 1.25, a.sin() * 0.85) * dist;
            if self.ground.full.inside(p) && !self.ground.full.at(p) && !self.ground.water.at(p) {
                let size = self.g.uniform(3.2, 5.4);
                let tree = self.tree(p, size);
                self.trees.push(tree);
                self.stamp_full(&[p, p + V(0.1, 0.1)], 3.5);
            }
        }
    }

    /// Mark ground as taken along a line.
    pub fn stamp_full(&mut self, points: &[V], radius: f64) {
        let mut full = std::mem::replace(&mut self.ground.full, Grid::new(0, 0));
        self.ground.stroke(&mut full, points, radius);
        self.ground.full = full;
    }

    /// Tents pitched outside the walls, where the caravans stop.
    pub fn camp(&mut self) {
        if self.spec["relief"].as_str() != Some("dunes") {
            return;
        }
        let a = self.main_angles.first().copied().unwrap_or(0.0);
        let mid = self.centre + V::dir(a) * (self.extent(a) + self.r * 0.34);
        let accent = self.spec["accent"].as_str().unwrap_or("#8f3b2f").to_string();
        let cloths = ["#a04a36", "#c8b58a", "#5b4a6e", "#3f6f6a", "#d9ceb0", accent.as_str()];
        let mut made = 0;
        for _ in 0..500 {
            if made >= 26 {
                break;
            }
            let p = V(mid.0 + self.g.normal(0.0, self.r * 0.16), mid.1 + self.g.normal(0.0, self.r * 0.16));
            let size = self.g.uniform(3.4, 5.6);
            if !self.ground.take(p.0, p.1, 0.0, size * 2.2, size * 2.2, 2.0, None, false) {
                continue;
            }
            made += 1;
            let k = self.g.integers(6, 9) as usize;
            let a0 = self.g.uniform(0.0, 1.0);
            let angles: Vec<f64> = (0..k).map(|i| i as f64 * TAU / k as f64 + a0).collect();
            let pts: Vec<V> = angles.iter().map(|&t| V(t.cos(), t.sin()) * size).collect();
            let fill = *self.g.pick(&cloths);
            let faces: String = (0..k)
                .map(|i| {
                    let lit = if (angles[i] + PI / k as f64).sin() < 0.0 { 1.15 } else { 0.78 };
                    format!("<path d=\"{}\" fill=\"{}\" stroke=\"{INK}\" stroke-width=\"0.5\"/>", path(&[V(0.0, 0.0), pts[i], pts[(i + 1) % k]], true), shade(fill, lit))
                })
                .collect();
            let shadow: Vec<V> = pts.iter().map(|&q| q + V(2.0, 2.4)).collect();
            self.top.push(format!(
                "<g transform=\"translate({} {})\"><path d=\"{}\" fill=\"#000\" opacity=\"0.25\"/>{faces}<circle r=\"0.9\" fill=\"{INK}\"/></g>",
                n(p.0), n(p.1), path(&shadow, true)
            ));
        }
        if made > 0 {
            self.labels.push((mid.0, mid.1 - self.r * 0.3, "Caravan camp".into(), 0.85));
        }
    }

    // ── frozen ground ──
    pub fn snow(&mut self) {
        if self.mat.kind != "snow" {
            return;
        }
        let (w, h) = (self.w as f64, self.h as f64);
        for _ in 0..(w * h / 700.0) as usize {
            let p = V(self.g.uniform(0.0, w), self.g.uniform(0.0, h));
            let long = self.g.uniform(6.0, 26.0);
            let colour = *self.g.pick(&["#ffffff", "#c6d5e2"]);
            let width = self.g.uniform(0.8, 2.6);
            self.scatter.push((
                p,
                format!(
                    "<path d=\"M{} {}q{} {} {} {}\" fill=\"none\" stroke=\"{colour}\" stroke-width=\"{}\" stroke-linecap=\"round\" opacity=\"0.85\"/>",
                    n(p.0), n(p.1), n(long * 0.5), n(-long * 0.22), n(long), n(long * 0.06), n(width)
                ),
                false,
            ));
        }
        // sled tracks out over the snow
        for a in self.main_angles.clone() {
            let end = self.centre + V::dir(a + 0.18) * w;
            let line = wander(&mut self.g, self.centre, end, self.r * 0.25, 8.0);
            let dry: Vec<V> = line.into_iter().filter(|&p| !self.ground.sea.at(p)).collect();
            if dry.len() > 2 {
                for off in [-1.1, 1.1] {
                    let moved: Vec<V> = dry.iter().map(|&p| p + V(off, off)).collect();
                    self.base_art.push(format!("<path d=\"{}\" fill=\"none\" stroke=\"#9db0c2\" stroke-width=\"0.8\" stroke-dasharray=\"5 1.5\"/>", path(&moved, false)));
                }
            }
        }
    }

    /// Drying racks for fish and hides.
    pub fn racks(&mut self) {
        if self.mat.kind != "snow" {
            return;
        }
        let mut made = 0;
        for _ in 0..600 {
            if made >= (self.pop / 28).max(5) {
                break;
            }
            let a = self.g.uniform(0.0, TAU);
            let dist = self.g.uniform(self.r * 0.35, self.r * 1.05);
            let p = self.centre + V::dir(a) * dist;
            if !self.ground.take(p.0, p.1, 0.3, 13.0, 7.0, 1.0, None, false) {
                continue;
            }
            made += 1;
            let mut fish = String::new();
            for y in [-2.5, 1.0] {
                let mut x = -5.0;
                while x < 6.0 {
                    fish.push_str(&format!("<path d=\"M{} {}l0.6 2.4\" stroke=\"#8a6a5a\" stroke-width=\"1.1\" stroke-linecap=\"round\"/>", n(x), n(y)));
                    x += 1.7;
                }
            }
            let turn = self.g.uniform(0.0, 40.0);
            self.top.push(format!(
                "<g transform=\"translate({} {}) rotate({})\"><path d=\"M-6 -2.5H6M-6 1H6\" stroke=\"#5b4330\" stroke-width=\"0.9\" fill=\"none\"/><path d=\"M-6 -4V3M6 -4V3\" stroke=\"#4a3522\" stroke-width=\"1.4\"/>{fish}</g>",
                n(p.0), n(p.1), n(turn)
            ));
        }
    }

    // ── lamps in the dark ──
    pub fn lamps(&mut self) {
        if !self.cavern {
            return;
        }
        let (mut glow, mut flame) = (Vec::new(), Vec::new());
        for (pts, width, main) in self.roads.clone() {
            let line = resample(&pts, if main { 26.0 } else { 40.0 });
            for i in 1..line.len() {
                let p = line[i];
                if self.ground.rock.at(p) || self.ground.water.at(p) {
                    continue;
                }
                let t = line[i] - line[i - 1];
                let q = p + V(-t.1, t.0) * (1.0 / t.len().max(1e-9)) * (width / 2.0) * if i % 2 == 1 { 1.0 } else { -1.0 };
                glow.push(format!("<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"url(#glow)\"/>", n(q.0), n(q.1), n(self.g.uniform(11.0, 17.0))));
                flame.push(format!("<circle cx=\"{}\" cy=\"{}\" r=\"1.2\" fill=\"#ffe7a3\" stroke=\"{INK}\" stroke-width=\"0.4\"/>", n(q.0), n(q.1)));
            }
        }
        self.top.extend(glow);
        self.top.extend(flame);
    }

    pub fn river(&mut self) {
        self.river_line = None;
        if !self.spec["river"].as_bool().unwrap_or(false) {
            return;
        }
        let d = self.sea_dir.unwrap_or(V(0.25, 0.97)).unit();
        let side = d.left();
        let (s, w) = (self.s, self.w as f64);
        let lean = s * 0.2 * self.g.flip();
        let c = self.centre;
        let points = [
            c - d * w + side * (lean * 2.4),
            c - d * (s * 0.9) + side * (lean * 1.5),
            c + side * lean,
            c + d * (s * 1.1) + side * (lean * 0.7),
            c + d * w + side * (lean * 0.7),
        ];
        let mut line: Vec<V> = Vec::new();
        for k in 0..points.len() - 1 {
            let mut seg = wander(&mut self.g, points[k], points[k + 1], s * 0.07, 9.0);
            seg.pop();
            line.extend(seg);
        }
        let width = s * 0.075;
        self.river_width = width;
        let mut water = std::mem::replace(&mut self.ground.water, Grid::new(0, 0));
        self.ground.stroke(&mut water, &line, width / 2.0);
        self.ground.water = water;
        let m = self.mat.clone();
        if self.sea_dir.is_some() {
            // (drawn only as far as the shore)
            let fine = resample(&line, 3.0);
            let wet: Vec<usize> = fine.iter().enumerate().filter(|(_, p)| self.ground.sea.at(**p)).map(|(i, _)| i).collect();
            if let Some(&first) = wet.first() {
                let lo = first.saturating_sub(3);
                let mouth = &fine[lo..(first + 4).min(fine.len())];
                self.under.push(format!("<path d=\"{}\" fill=\"none\" stroke=\"{}\" stroke-width=\"{}\"/>", path(mouth, false), m.water, n(width - 2.0)));
                line = fine[..(first + 5).min(fine.len())].to_vec();
            } else {
                line = fine;
            }
        }
        for (w, colour) in [(width + 7.0, shade(m.ground, 0.7)), (width + 3.0, shade(m.ground, 1.35)), (width, m.water.to_string()), (width * 0.45, m.deep.to_string())] {
            self.river_art.push(format!("<path d=\"{}\" fill=\"none\" stroke=\"{colour}\" stroke-width=\"{}\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/>", path(&line, false), n(w)));
        }
        self.river_line = Some(line);
    }

    pub fn rocks(&mut self) {
        let relief = self.spec["relief"].as_str().unwrap_or("plain").to_string();
        if relief != "mountain" && relief != "canyon" {
            return;
        }
        let m = self.mat.clone();
        let stone = match m.kind {
            "adobe" => "#9c5a34",
            "turf" => "#8b8f94",
            "stone" => "#8d8a85",
            "thatch" => "#7d7466",
            _ => "#8f857a",
        };
        let base = self.sea_dir.unwrap_or(V(0.0, 1.0));
        let mut sides = vec![base.left(), V(base.1, -base.0)];
        if relief == "mountain" {
            sides.push(base * -1.0);
        }
        let (w, h, s) = (self.w as f64, self.h as f64, self.s);
        for (k, d0) in sides.into_iter().enumerate() {
            let mut d = d0;
            if relief == "mountain" && k == 1 {
                d = (d - base * 0.2).unit();
            }
            let along = d.left();
            let t = linspace(-w, w, 400);
            let reach = s * if relief == "canyon" { 0.86 } else { 0.98 };
            let big = smooth(&mut self.g, t.len(), s * 0.2, 9);
            let small = smooth(&mut self.g, t.len(), s * 0.05, 3);
            let edge: Vec<V> = t.iter().enumerate().map(|(i, &tt)| self.centre + along * tt + d * (reach + big[i] + small[i])).collect();
            let mut poly = edge.clone();
            poly.extend(edge.iter().rev().map(|&p| p + d * (w * 2.0)));
            let hit = self.ground.polygon(&poly);
            for (i, hh) in hit.v.iter().enumerate() {
                if *hh && !self.ground.water.v[i] {
                    self.ground.rock.v[i] = true;
                }
            }
            self.under.push(format!("<path d=\"{}\" fill=\"{}\" stroke=\"{INK}\" stroke-width=\"2.4\" stroke-linejoin=\"round\"/>", path(&poly, true), shade(stone, 1.08)));
            let step = s * 0.085;
            let seen = |p: V| -step * 2.0 <= p.0 && p.0 <= w + step * 2.0 && -step * 2.0 <= p.1 && p.1 <= h + step * 2.0;
            // the face: tall slabs side by side, from the foot of the cliff to its brow
            let foot = resample(&edge, step * 0.62);
            for i in 0..foot.len().saturating_sub(1) {
                let (a, b) = (foot[i], foot[i + 1]);
                if !seen(a) || self.ground.sea.at((a + b) * 0.5) {
                    continue;
                }
                let high = step * self.g.uniform(1.1, 1.9);
                let skew = along * (self.g.uniform(-0.35, 0.35) * step);
                let slab = [
                    a,
                    b,
                    b + d * (high * self.g.uniform(0.7, 1.0)) + skew,
                    (a + b) * 0.5 + d * (high * 1.12) + skew,
                    a + d * (high * self.g.uniform(0.7, 1.0)) + skew,
                ];
                let tone = self.g.uniform(0.68, 1.0);
                self.under.push(format!(
                    "<path d=\"{}\" fill=\"{}\" stroke=\"{INK}\" stroke-width=\"1.5\" stroke-linejoin=\"round\"/><path d=\"{}\" fill=\"{}\"/>",
                    path(&slab, true), shade(stone, tone), path(&[a, (a + b) * 0.5, slab[3], slab[4]], true), shade(stone, tone * 0.78)
                ));
            }
            // the top: ledges, then loose boulders
            let ledge: Vec<V> = edge.iter().map(|&p| p + d * (step * 3.4)).collect();
            for p in resample(&ledge, step * 1.5) {
                if seen(p) && !self.ground.sea.at(p) && self.g.random() < 0.85 {
                    let jitter = V(self.g.uniform(-0.6, 0.6), self.g.uniform(-0.6, 0.6)) * step;
                    let size = step * self.g.uniform(0.6, 1.3);
                    let tone = self.g.uniform(0.9, 1.1);
                    let art = self.crag(p + jitter, size, &shade(stone, tone));
                    self.under.push(art);
                }
            }
            for _ in 0..260 {
                let e = edge[self.g.below(edge.len())];
                let (a, b) = (self.g.uniform(2.2, 14.0), self.g.uniform(-3.0, 3.0));
                let p = e + d * (a * step) + along * (b * step);
                if seen(p) && !self.ground.sea.at(p) {
                    let size = step * self.g.uniform(0.12, 0.45);
                    let tone = self.g.uniform(0.85, 1.12);
                    let art = self.crag(p, size, &shade(stone, tone));
                    self.under.push(art);
                }
            }
        }
    }

    pub fn crag(&mut self, p: V, size: f64, colour: &str) -> String {
        let g: &mut G = &mut self.g;
        let k = g.integers(5, 8) as usize;
        let mut a: Vec<f64> = (0..k).map(|i| g.uniform(0.0, TAU) * 0.35 + i as f64 * TAU / k as f64).collect();
        a.sort_by(|x, y| x.total_cmp(y));
        let pts: Vec<V> = a.iter().map(|&t| p + V(t.cos(), t.sin()) * (size * g.uniform(0.7, 1.15))).collect();
        let peak = p + V(-0.18, -0.2) * size;
        let mut out = vec![format!("<path d=\"{}\" fill=\"{colour}\" stroke=\"{INK}\" stroke-width=\"1.5\" stroke-linejoin=\"round\"/>", path(&pts, true))];
        for i in 0..k {
            if (((a[i] + a[(i + 1) % k]) / 2.0) - PI / 4.0).cos() > 0.45 {
                out.push(format!("<path d=\"{}\" fill=\"{}\"/>", path(&[peak, pts[i], pts[(i + 1) % k]], true), shade(colour, 0.72)));
            }
        }
        out.push(format!(
            "<path d=\"M{} {}L{} {}M{} {}L{} {}\" stroke=\"{INK}\" stroke-width=\"0.8\" fill=\"none\" opacity=\"0.6\"/>",
            n(peak.0), n(peak.1), n(pts[0].0), n(pts[0].1), n(peak.0), n(peak.1), n(pts[k / 2].0), n(pts[k / 2].1)
        ));
        out.concat()
    }

    // ── the rise and fall of the ground ──
    /// Heights on a 4 m grid: broad swells and hills, falling to the water, with a crag for a citadel.
    pub fn relief(&mut self) {
        let (r, step) = (self.s, 4.0);
        self.step = step;
        let kind = self.spec["relief"].as_str().unwrap_or("plain").to_string();
        let mut amount = self.spec["hills"].as_f64().unwrap_or_else(|| match kind.as_str() {
            "hills" => 0.9,
            "mountain" => 0.85,
            "canyon" => 0.4,
            "dunes" => 0.2,
            "cavern" => 0.4,
            _ => 0.3,
        });
        let wetland = self.spec["wetland"].as_bool().unwrap_or(false);
        if wetland {
            amount = amount.min(0.08);
        }
        let tall = 5.0 + 34.0 * amount;
        let (w, h) = (self.w as f64, self.h as f64);
        let (nx, ny) = ((w / step).ceil() as usize, (h / step).ceil() as usize);
        let at = |i: usize, j: usize| V(i as f64 * step, j as f64 * step);
        let mut high = vec![0.0; nx * ny];
        for (cell, part) in [(r * 0.9, 0.34), (r * 0.42, 0.14), (r * 0.2, 0.04)] {
            let (kr, kc) = ((h / cell) as usize + 3, (w / cell) as usize + 3);
            let knots = self.g.many(-1.0, 1.0, kr * kc);
            for j in 0..ny {
                for i in 0..nx {
                    let (u, v) = (i as f64 * step / cell, j as f64 * step / cell);
                    let (iu, jv) = (u as usize, v as usize);
                    let (du, dv) = (u - iu as f64, v - jv as f64);
                    let (fu, fv) = ((3.0 - 2.0 * du) * du * du, (3.0 - 2.0 * dv) * dv * dv);
                    let k = |a: usize, b: usize| knots[a * kc + b];
                    high[j * nx + i] += part * tall
                        * ((k(jv, iu) * (1.0 - fu) + k(jv, iu + 1) * fu) * (1.0 - fv) + (k(jv + 1, iu) * (1.0 - fu) + k(jv + 1, iu + 1) * fu) * fv);
                }
            }
        }
        let mound = |high: &mut Vec<f64>, c: V, size: f64, rise: f64| {
            for j in 0..ny {
                for i in 0..nx {
                    let p = at(i, j);
                    high[j * nx + i] += rise * (-(((p.0 - c.0).powi(2) + (p.1 - c.1).powi(2)) / size.powi(2))).exp();
                }
            }
        };
        for _ in 0..((2.0 + amount * 5.0) as usize * 4) {
            let a = self.g.uniform(0.0, TAU);
            let far = self.g.uniform(0.3, 3.4) * r;
            let c = self.centre + V::dir(a) * far;
            let (size, rise) = (r * self.g.uniform(0.25, 0.55), tall * amount * self.g.uniform(0.35, 0.9));
            mound(&mut high, c, size, rise);
        }
        self.acropolis = None;
        if !wetland {
            for _ in 0..60 {
                let a = self.g.uniform(0.0, TAU);
                let c = self.centre + V::dir(a) * (r * 0.55);
                let offs = [V(0.0, 0.0), V(r * 0.18, 0.0), V(-r * 0.18, 0.0), V(0.0, r * 0.18), V(0.0, -r * 0.18)];
                if !offs.iter().any(|&o| self.ground.water.at(c + o) || self.ground.rock.at(c + o)) {
                    self.acropolis = Some(c);
                    mound(&mut high, c, r * 0.27, 9.0 + tall * 0.55);
                    break;
                }
            }
        }
        if kind == "mountain" {
            for j in 0..ny {
                for i in 0..nx {
                    let p = at(i, j);
                    high[j * nx + i] += ((((p.0 - self.centre.0).hypot(p.1 - self.centre.1)) - r * 0.5) / (r * 0.8)).clamp(0.0, 1.0) * tall * 0.7;
                }
            }
        }
        // level the middle for the market, and let all fall to the water's edge
        let mid = high[((self.centre.1 / step) as usize).min(ny - 1) * nx + ((self.centre.0 / step) as usize).min(nx - 1)];
        let mut flat = vec![0.0; nx * ny];
        mound(&mut flat, self.centre, r * 0.2, 1.0);
        for k in 0..nx * ny {
            high[k] = high[k] * (1.0 - flat[k]) + mid * flat[k];
        }
        let low = percentile(&high, 2.0).min(0.0) - 1.0;
        for v in high.iter_mut() {
            *v -= low;
        }
        let sample = |g: &Grid| -> Vec<bool> {
            (0..nx * ny).map(|k| g.at(V(((k % nx) as f64 * step).trunc(), ((k / nx) as f64 * step).trunc()))).collect()
        };
        let wet = sample(&self.ground.water);
        let rocky = sample(&self.ground.rock);
        let reach = ((r * 0.4).max(tall * 5.0) / step) as i64 + 1;
        let mut far: Vec<i64> = wet.iter().map(|&w| if w { 0 } else { reach }).collect();
        for _ in 0..reach {
            let old = far.clone();
            for j in 0..ny {
                for i in 0..nx {
                    let up = if j > 0 { old[(j - 1) * nx + i] } else { reach };
                    let down = if j + 1 < ny { old[(j + 1) * nx + i] } else { reach };
                    let left = if i > 0 { old[j * nx + i - 1] } else { reach };
                    let right = if i + 1 < nx { old[j * nx + i + 1] } else { reach };
                    far[j * nx + i] = old[j * nx + i].min(up.min(down).min(left.min(right)) + 1);
                }
            }
        }
        for k in 0..nx * ny {
            let near = (far[k] as f64 / reach as f64).clamp(0.0, 1.0);
            high[k] *= near * (2.0 - near);
        }
        // np.gradient: central differences inside, one-sided at the edges
        let (mut gx, mut gy) = (vec![0.0; nx * ny], vec![0.0; nx * ny]);
        for j in 0..ny {
            for i in 0..nx {
                gx[j * nx + i] = if i == 0 {
                    (high[j * nx + 1] - high[j * nx]) / step
                } else if i == nx - 1 {
                    (high[j * nx + i] - high[j * nx + i - 1]) / step
                } else {
                    (high[j * nx + i + 1] - high[j * nx + i - 1]) / (2.0 * step)
                };
                gy[j * nx + i] = if j == 0 {
                    (high[nx + i] - high[i]) / step
                } else if j == ny - 1 {
                    (high[j * nx + i] - high[(j - 1) * nx + i]) / step
                } else {
                    (high[(j + 1) * nx + i] - high[(j - 1) * nx + i]) / (2.0 * step)
                };
            }
        }
        self.flat = (0..nx * ny).map(|k| wet[k] || rocky[k]).collect();
        let span = percentile(&high, 99.0);
        self.interval = [2.0, 3.0, 5.0, 8.0, 10.0].into_iter().find(|v| span / v <= 8.0).unwrap_or(15.0);
        self.high = high;
        self.hw = nx;
        self.hh = ny;
        self.gx = gx;
        self.gy = gy;
        if let Some(a) = self.acropolis {
            self.ground.reserve(a.0, a.1, r * 0.34, r * 0.34);
        }
    }

    fn cell(&self, p: V) -> usize {
        let y = ((p.1 / self.step + 0.5) as i64).clamp(0, self.hh as i64 - 1) as usize;
        let x = ((p.0 / self.step + 0.5) as i64).clamp(0, self.hw as i64 - 1) as usize;
        y * self.hw + x
    }

    pub fn height(&self, p: V) -> f64 {
        self.high[self.cell(p)]
    }

    pub fn slope(&self, p: V) -> V {
        let k = self.cell(p);
        V(self.gx[k], self.gy[k])
    }

    /// Retaining walls along the contours where the town stands steep, and stairs where streets climb them.
    pub fn terraces(&mut self) {
        let m = self.mat.clone();
        self.walls_of_earth.clear();
        self.stairs.clear();
        if matches!(m.kind, "snow" | "thatch" | "turf") || self.peak < 900 {
            return;
        }
        let stone = shade(m.wall, 0.92);
        let top = self.high.iter().cloned().fold(f64::MIN, f64::max);
        let rise = (self.interval * 1.5).max(7.0);
        let roads: Vec<V> = self.roads.iter().flat_map(|(pts, _, _)| resample(pts, 2.0)).collect();
        let wide = (self.roads.iter().map(|r| r.1).sum::<f64>() / self.roads.len().max(1) as f64).max(4.0);
        let mut level = rise;
        while level < top {
            let field: Vec<f64> = self.high.iter().map(|h| h - level).collect();
            for lp in contours(&field, self.hh, self.hw, self.step) {
                let mut run: Vec<V> = Vec::new();
                let mut ring = lp.clone();
                ring.push(lp[0]);
                for p in ring {
                    let s = self.slope(p);
                    let steep = s.len() > 0.25
                        && self.within.at(p)
                        && !self.ground.water.at(p)
                        && !self.ground.rock.at(p)
                        && !self.ground.reserved.at(p)
                        && roads.iter().map(|q| (*q - p).dot(*q - p)).fold(f64::MAX, f64::min) > (wide * 0.8).powi(2);
                    if steep && (run.len() as i64) < self.g.integers(14, 90) {
                        run.push(p);
                        continue;
                    }
                    self.earth_wall(&run, &stone);
                    run = Vec::new();
                }
                self.earth_wall(&run, &stone);
            }
            level += rise;
        }
        for (pts, width, _) in self.roads.clone() {
            let line = resample(&pts, 1.5);
            let mut last: i64 = -9;
            let band: Vec<i64> = line.iter().map(|&p| (self.height(p) / 5.0).floor() as i64).collect();
            for i in 0..band.len().saturating_sub(1) {
                if band[i + 1] == band[i] {
                    continue;
                }
                let p = line[i];
                let s = self.slope(p);
                if (i as i64) - last < 8 || s.len() < 0.17 || !self.within.at(p) {
                    continue;
                }
                last = i as i64;
                let t = (line[(i + 2).min(line.len() - 1)] - line[i.saturating_sub(2)]).unit();
                let side = t.left() * (width / 2.0 + 0.4);
                let treads: String = (-2..3)
                    .map(|k| {
                        let q = p + t * (k as f64 * 1.5);
                        format!("M{} {}L{} {}", n(q.0 - side.0), n(q.1 - side.1), n(q.0 + side.0), n(q.1 + side.1))
                    })
                    .collect();
                self.stairs.push(format!("<path d=\"{treads}\" stroke=\"{INK}\" stroke-width=\"0.8\" opacity=\"0.65\"/>"));
            }
        }
    }

    fn earth_wall(&mut self, run: &[V], stone: &str) {
        if run.len() < 12 {
            return;
        }
        let d = path(run, false);
        let s = self.slope(run[run.len() / 2]);
        let down = V(-s.0, -s.1) * (1.0 / s.len().max(1e-6));
        self.stamp_full(run, 2.2);
        self.walls_of_earth.push(format!(
            "<path d=\"{d}\" fill=\"none\" stroke=\"#000\" opacity=\"0.3\" stroke-width=\"4.5\" transform=\"translate({} {})\"/>\
<path d=\"{d}\" fill=\"none\" stroke=\"{INK}\" stroke-width=\"3.8\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/>\
<path d=\"{d}\" fill=\"none\" stroke=\"{stone}\" stroke-width=\"2.4\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/>\
<path d=\"{d}\" fill=\"none\" stroke=\"{INK}\" stroke-width=\"2.4\" stroke-dasharray=\"0.4 3.2\" opacity=\"0.5\"/>",
            n(down.0 * 3.0), n(down.1 * 3.0)
        ));
    }

    /// The shape of the ground from above: light from the north-west, and contour lines.
    pub fn hillshade(&self) -> Vec<String> {
        let (nx, ny) = (self.hw, self.hh);
        let mut tone: Vec<f64> = (0..nx * ny)
            .map(|k| {
                let (gx, gy) = (self.gx[k] * 2.2, self.gy[k] * 2.2);
                (gx + gy) / (1.0 + gx * gx + gy * gy).sqrt()
            })
            .collect();
        for _ in 0..2 {
            let old = tone.clone();
            let at = |j: i64, i: i64| old[(j.clamp(0, ny as i64 - 1) as usize) * nx + i.clamp(0, nx as i64 - 1) as usize];
            for j in 0..ny {
                for i in 0..nx {
                    let (jj, ii) = (j as i64, i as i64);
                    tone[j * nx + i] = (at(jj - 1, ii) + at(jj + 1, ii) + at(jj, ii - 1) + at(jj, ii + 1) + old[j * nx + i] * 2.0) / 6.0;
                }
            }
        }
        for k in 0..nx * ny {
            if self.flat[k] {
                tone[k] = 0.0;
            }
        }
        let (x0, y0, w, h) = self.view;
        let (i0, j0) = ((x0 / self.step).floor() as usize, (y0 / self.step).floor() as usize);
        let i1 = ((((x0 + w) / self.step).floor() as usize) + 2).min(nx);
        let j1 = ((((y0 + h) / self.step).floor() as usize) + 2).min(ny);
        let (pw, ph) = (i1 - i0, j1 - j0);
        let corner = V(i0 as f64 * self.step, j0 as f64 * self.step);
        let part: Vec<f64> = (j0..j1).flat_map(|j| (i0..i1).map(move |i| (j, i))).map(|(j, i)| tone[j * nx + i]).collect();
        let fill = |field: &[f64], colour: &str, opacity: f64, extra: &str| -> Option<String> {
            let d: String = contours(field, ph, pw, self.step)
                .iter()
                .map(|lp| {
                    let moved: Vec<V> = lp.iter().map(|&q| q + corner).collect();
                    path(&simplify(&moved, if coarse(w) > 1.0 { 1.4 * coarse(w) } else { 0.0 }), true)
                })
                .collect();
            if d.is_empty() {
                None
            } else {
                Some(format!("<path d=\"{d}\" fill=\"{colour}\" fill-opacity=\"{opacity}\" fill-rule=\"evenodd\"{extra}/>"))
            }
        };
        let mut shading = Vec::new();
        for cut in [0.08, 0.2, 0.38, 0.6] {
            let dark: Vec<f64> = part.iter().map(|t| -t - cut).collect();
            let lit: Vec<f64> = part.iter().map(|t| t - cut).collect();
            shading.extend(fill(&dark, "#1d1208", 0.11, ""));
            shading.extend(fill(&lit, "#fff6dc", 0.12, ""));
        }
        let dry: Vec<f64> = (j0..j1)
            .flat_map(|j| (i0..i1).map(move |i| (j, i)))
            .map(|(j, i)| if self.flat[j * nx + i] { -1.0 } else { self.high[j * nx + i] })
            .collect();
        let top = dry.iter().cloned().fold(f64::MIN, f64::max);
        let mut out = Vec::new();
        let mut level = self.interval;
        let mut k = 1;
        let every = if coarse(w) > 1.5 { 2 } else { 1 }; // (seen from far off, every other contour line)
        while level < top {
            if k % every != 0 {
                level += self.interval;
                k += 1;
                continue;
            }
            let field: Vec<f64> = dry.iter().map(|v| v - level).collect();
            let (sw, so) = if k % 4 == 0 { (1.1, 0.45) } else { (0.6, 0.28) };
            out.extend(fill(&field, "#fff6dc", 0.035, &format!(" stroke=\"{INK}\" stroke-width=\"{sw}\" stroke-opacity=\"{so}\"")));
            level += self.interval;
            k += 1;
        }
        vec![layer("shading", &shading), layer("contours", &out)]
    }
}
