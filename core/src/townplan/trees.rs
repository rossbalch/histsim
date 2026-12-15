//! Trees and woods, the farmed country about the town, mills and ruins.

use std::f64::consts::{PI, TAU};

use super::streets::remainder;
use super::{arange, coarse, n, path, resample, shade, Grid, Plan, INK, V};

/// A holding's place: (how far out, middle, turn with its front to the road, the track to it).
type Spot = (f64, V, f64, Option<String>);

impl Plan {
    pub fn tree(&mut self, p: V, size: f64) -> String {
        let mut kind = self.mat.trees;
        let V(x, y) = p;
        let (temp, rain) = (self.spec["temp"].as_f64().unwrap_or(10.0), self.spec["rain"].as_f64().unwrap_or(700.0));
        let g = &mut self.g;
        // the trees of the climate, from the shared symbol set, among the plan's own
        let u = g.random();
        let shared = match kind {
            "palm" if u < 0.3 => Some(if rain < 200.0 { "cactus" } else { "acacia" }),
            "palm" if u < 0.4 => Some("scrub"),
            "round" if temp > 15.0 && u < 0.3 => Some(if u < 0.18 { "olive" } else { "cypress" }),
            "round" if temp < 9.0 && u < 0.25 => Some("birch"),
            "jungle" if u < 0.15 => Some("bamboo"),
            "pine" if temp < -1.0 && u < 0.2 => Some("tundra"),
            _ => None,
        };
        if let Some(id) = shared {
            let v = (g.random() * 3.0) as usize;
            return crate::symbols::inline(id, v, x, y + size * 0.9, size / 8.0);
        }
        kind = if kind == "round" || kind == "jungle" || kind == "palm" || kind == "pine" || kind == "fungus" { kind } else { "round" };
        if kind == "fungus" {
            if g.random() < 0.45 {
                // a stalagmite
                return format!(
                    "<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"#6d625b\" stroke=\"{INK}\" stroke-width=\"0.6\"/><circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"#8d8077\"/><circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"#b5a89c\"/>",
                    n(x), n(y), n(size * 0.9), n(x - size * 0.2), n(y - size * 0.2), n(size * 0.5), n(x - size * 0.3), n(y - size * 0.3), n(size * 0.18)
                );
            }
            let cap = *g.pick(&["#4fc3b0", "#8f7fd6", "#5aa9d6", "#c78bd0"]);
            return format!(
                "<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{cap}\" opacity=\"0.13\"/><circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{cap}\" stroke=\"{INK}\" stroke-width=\"0.6\"/><circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"#eafff8\"/>",
                n(x), n(y), n(size * 1.8), n(x), n(y), n(size * 0.75), n(x - size * 0.2), n(y - size * 0.2), n(size * 0.22)
            );
        }
        if kind == "palm" {
            let off = g.uniform(0.0, 1.0);
            let leaves: String = (0..6)
                .map(|k| {
                    let t = TAU * k as f64 / 6.0 + off;
                    format!(
                        "M0 0Q{} {} {} {}Q{} {} 0 0",
                        n((t + 0.3).cos() * size * 0.8), n((t + 0.3).sin() * size * 0.8), n(t.cos() * size * 1.5), n(t.sin() * size * 1.5),
                        n((t - 0.25).cos() * size * 0.7), n((t - 0.25).sin() * size * 0.7)
                    )
                })
                .collect();
            return format!(
                "<g transform=\"translate({} {})\"><path d=\"{leaves}\" fill=\"#63913a\" stroke=\"#2f4a1f\" stroke-width=\"0.35\"/><circle r=\"{}\" fill=\"#8a6236\" stroke=\"#2f4a1f\" stroke-width=\"0.35\"/></g>",
                n(x), n(y), n(size * 0.24)
            );
        }
        if kind == "pine" {
            let k = 8;
            let off = g.uniform(0.0, 1.0);
            let pts: Vec<V> = (0..2 * k)
                .map(|i| {
                    let a = i as f64 * PI / k as f64 + off;
                    let rad = if i % 2 == 1 { size * 0.55 } else { size };
                    V(x + a.cos() * rad, y + a.sin() * rad)
                })
                .collect();
            let fill = if g.random() < 0.7 { "#3d5a45" } else { "#4b6a4e" };
            let snow = if self.spec["temp"].as_f64().unwrap_or(10.0) < -1.0 {
                format!("<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"#e9eee8\"/>", n(x - size * 0.2), n(y - size * 0.2), n(size * 0.3))
            } else {
                format!("<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"#6d8a66\"/>", n(x - size * 0.2), n(y - size * 0.2), n(size * 0.22))
            };
            return format!("<path d=\"{}\" fill=\"{fill}\" stroke=\"{INK}\" stroke-width=\"0.6\"/>{snow}", path(&pts, true));
        }
        let greens: [&str; 4] = if kind == "round" { ["#3f6b33", "#4b7a3a", "#356030", "#568440"] } else { ["#2f6a34", "#3f7f35", "#256040", "#4f8c38"] };
        let fill = greens[g.below(4)];
        format!(
            "<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{fill}\" stroke=\"{}\" stroke-width=\"0.9\"/><circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{}\"/>",
            n(x), n(y), n(size), shade(fill, 0.45), n(x - size * 0.28), n(y - size * 0.28), n(size * 0.45), shade(fill, 1.18)
        )
    }

    pub fn woods(&mut self) {
        let wooded = self.spec["wooded"].as_f64().unwrap_or(0.3);
        let mut size = if self.mat.trees != "jungle" { 4.6 } else { 5.6 };
        let mut free = Grid::new(self.w, self.h);
        for i in 0..free.v.len() {
            free.v[i] = !(self.ground.full.v[i] | self.ground.water.v[i] | self.ground.rock.v[i]);
        }
        if self.cavern {
            size = 3.6;
        }
        let (vx, vy, vw, vh) = self.view;
        size *= coarse(vw);
        // forest in clumps outside the town, with a few trees among the houses
        let mut clumps: Vec<(V, f64)> = Vec::new();
        for _ in 0..(wooded * 70.0) as usize {
            for _ in 0..30 {
                let c = V(self.g.uniform(vx, vx + vw), self.g.uniform(vy, vy + vh));
                if self.outer(c) > self.r * 0.26 {
                    let spread = self.g.uniform(self.r * 0.12, self.r * 0.34);
                    clumps.push((c, spread));
                    break;
                }
            }
        }
        let step = size * 1.35;
        let cleared = self.cleared.clone();
        let mut spots: Vec<(V, f64)> = Vec::new();
        for y in arange(vy, vy + vh, step) {
            for x in arange(vx, vx + vw, step) {
                let p = V(x + self.g.uniform(-step * 0.45, step * 0.45), y + self.g.uniform(-step * 0.45, step * 0.45));
                if !free.at(p) {
                    continue;
                }
                if !cleared.is_empty() {
                    let k = 0.85 + 0.3 * self.g.random();
                    if cleared.iter().any(|(c, far)| (*c - p).len() < far * k) && self.g.random() > 0.01 {
                        continue; // (a lone tree left standing)
                    }
                }
                let deep = if clumps.is_empty() {
                    false
                } else {
                    let ks: Vec<f64> = (0..clumps.len()).map(|_| 0.75 + 0.5 * self.g.random()).collect();
                    clumps.iter().zip(&ks).any(|((c, spread), k)| (*c - p).len() < spread * k)
                };
                let town = self.within.at(p);
                let chance = if !town { 0.012 + wooded * 0.02 } else { (0.004 + wooded * 0.035) * (1.3 - self.town) };
                let loose = self.g.random() < chance;
                if (deep && !town) || loose {
                    let sz = size * self.g.uniform(0.7, 1.15);
                    spots.push((p, sz));
                }
            }
        }
        spots.sort_by(|a, b| a.0 .1.total_cmp(&b.0 .1));
        if coarse(vw) > 1.5 && !matches!(self.mat.trees, "fungus" | "palm" | "pine") {
            // a wide view: the canopies of one green written as one path, and their lights as another
            let greens: [&str; 4] = if self.mat.trees == "round" { ["#3f6b33", "#4b7a3a", "#356030", "#568440"] } else { ["#2f6a34", "#3f7f35", "#256040", "#4f8c38"] };
            let mut crowns: [String; 4] = Default::default();
            let mut lights: [String; 4] = Default::default();
            for (p, sz) in spots {
                let k = self.g.below(4);
                let (r, r2) = (n(sz), n(sz * 0.45));
                crowns[k] += &format!("M{} {}a{r} {r} 0 1 0 {} 0a{r} {r} 0 1 0 {} 0z", n(p.0 - sz), n(p.1), n(2.0 * sz), n(-2.0 * sz));
                let (lx, ly, lr) = (p.0 - sz * 0.28, p.1 - sz * 0.28, sz * 0.45);
                lights[k] += &format!("M{} {}a{r2} {r2} 0 1 0 {} 0a{r2} {r2} 0 1 0 {} 0z", n(lx - lr), n(ly), n(2.0 * lr), n(-2.0 * lr));
            }
            for k in 0..4 {
                if !crowns[k].is_empty() {
                    self.trees.push(format!("<path fill=\"{}\" stroke=\"{}\" stroke-width=\"0.9\" d=\"{}\"/>", greens[k], shade(greens[k], 0.45), crowns[k]));
                    self.trees.push(format!("<path fill=\"{}\" d=\"{}\"/>", shade(greens[k], 1.18), lights[k]));
                }
            }
            return;
        }
        for (p, s) in spots {
            let t = self.tree(p, s);
            self.trees.push(t);
        }
    }

    /// Along the old streets of a dwindled town: footings and broken walls where houses stood.
    pub fn ruins(&mut self, rows: &[(Vec<V>, f64, bool)], wh: &Grid) {
        let mut g = self.stream("ruins");
        let m = self.mat.clone();
        for (pts, width, _) in rows {
            let line = resample(pts, 13.0);
            for i in 1..line.len().saturating_sub(1) {
                let t = line[i + 1] - line[i - 1];
                let a = t.1.atan2(t.0);
                for side in [1.0, -1.0] {
                    if g.random() < 0.45 {
                        continue;
                    }
                    let (w, d) = (g.uniform(7.0, 11.0), g.uniform(5.0, 8.0));
                    let p = line[i] + V(-a.sin(), a.cos()) * (side * (width / 2.0 + d / 2.0 + 2.0));
                    if !wh.at(p) || !self.ground.take(p.0, p.1, a, w, d, 0.5, None, false) {
                        continue;
                    }
                    let dash = format!("{} {}", n(g.uniform(4.0, 9.0)), n(g.uniform(2.0, 5.0)));
                    self.top.push(format!(
                        "<rect transform=\"translate({} {}) rotate({})\" x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{}\" stroke=\"{}\" stroke-width=\"1.3\" stroke-dasharray=\"{dash}\"/>",
                        n(p.0), n(p.1), n(a.to_degrees()), n(-w / 2.0), n(-d / 2.0), n(w), n(d), shade(m.ground, 0.86), shade(m.wall, 0.6)
                    ));
                }
            }
        }
    }

    // ── the farmed country ──
    /// Holdings laid side by side along the roads out of town (or around the oasis): each a farmyard with its house and
    /// barn on the road side and its fields behind, nearest the town taken first.
    pub fn farms(&mut self) {
        self.cleared.clear();
        if self.mat.kind == "snow" {
            return;
        }
        let wanted = ((self.pop as f64 / 120.0) as i64).clamp(5, 44);
        let mut spots = self.holding_spots();
        spots.sort_by(|a, b| a.0.total_cmp(&b.0));
        let mut made = 0;
        for (_, p, a, track) in spots {
            if made >= wanted {
                break;
            }
            let small = if self.cavern || self.mat.kind == "stone" { 0.7 } else { 1.0 };
            let (w, d) = (self.g.uniform(56.0, 80.0) * small, self.g.uniform(54.0, 74.0) * small);
            for (kw, kd) in [(1.0, 1.0), (0.75, 0.9), (0.62, 0.72)] {
                if self.ground.take(p.0, p.1, a, w * kw, d * kd, 1.5, None, false) {
                    self.holding(p, a, w * kw, d * kd);
                    if let Some(around) = self.ground.cells(p.0, p.1, a, w * kw + 9.0, d * kd + 9.0) {
                        for c in around {
                            self.ground.full.v[c] = true;
                        }
                    }
                    self.cleared.push((p, (w * kw).hypot(d * kd) / 2.0 + 24.0));
                    if let Some(t) = track {
                        self.under_fields.push(t);
                    }
                    made += 1;
                    break;
                }
            }
        }
        self.mills();
    }

    fn holding_spots(&mut self) -> Vec<Spot> {
        let m = self.mat.clone();
        let mut out: Vec<Spot> = Vec::new();
        let deep = 62.0 * if self.cavern || m.kind == "stone" { 0.75 } else { 1.0 };
        let near = self.r * if self.cavern { 0.04 } else { 0.1 };
        if self.spec["oasis"].as_bool().unwrap_or(false) {
            // watered ground rings the pool
            for ring in arange(self.r * 0.7, self.r * 2.2, deep + 8.0) {
                for t in arange(0.0, TAU, 76.0 / ring) {
                    let p = self.pool + V::dir(t) * ring;
                    if self.outer(p) > near + deep * 0.35 {
                        let start = resample(&[self.pool, p], 6.0).into_iter().find(|&q| self.outer(q) > 4.0).unwrap_or(p);
                        let lead = format!(
                            "<path d=\"M{} {}L{} {}\" fill=\"none\" stroke=\"{}\" stroke-width=\"1.8\" opacity=\"0.8\"/>",
                            n(start.0), n(start.1), n(p.0), n(p.1), m.water
                        );
                        out.push((ring, p, t - PI / 2.0, Some(lead)));
                    }
                }
            }
            return out;
        }
        for (pts, width, main) in self.roads.clone() {
            if !main || pts.len() < 3 {
                continue;
            }
            let line = resample(&pts, 6.0);
            let mut walked = 0.0;
            for i in 1..line.len().saturating_sub(1) {
                walked += 6.0;
                if walked < 66.0 {
                    continue;
                }
                if self.outer(line[i]) < near {
                    continue;
                }
                walked = 0.0;
                let tangent = (line[(i + 3).min(line.len() - 1)] - line[i.saturating_sub(3)]).unit();
                for side in [1, -1] {
                    let a = tangent.1.atan2(tangent.0) + if side > 0 { 0.0 } else { PI };
                    let away = V(-a.sin(), a.cos());
                    for row in 0..3 {
                        let p = line[i] + away * (width / 2.0 + 7.0 + deep / 2.0 + row as f64 * (deep + 8.0));
                        let far = self.outer(p);
                        if !(near < far && far < self.r * 1.3) {
                            continue;
                        }
                        let mut turn = a;
                        let sl = self.slope(p);
                        if sl.len() > 0.1 {
                            // on a slope the furrows follow the contour
                            let level = sl.0.atan2(-sl.1);
                            let off = remainder(level - a, PI);
                            if off.abs() < 0.6 {
                                turn = a + off;
                            }
                        }
                        let mut track = None;
                        if row > 0 {
                            // a farm track back to the road
                            let side_on = V::dir(a) * 41.0;
                            let end = p + side_on - away * (deep * 0.4);
                            let d = path(&[line[i] + side_on, end, p], false);
                            track = Some(format!(
                                "<path d=\"{d}\" fill=\"none\" stroke=\"{}\" stroke-width=\"3.6\" stroke-linejoin=\"round\"/><path d=\"{d}\" fill=\"none\" stroke=\"{}\" stroke-width=\"2.2\" stroke-linejoin=\"round\"/>",
                                shade(m.street, 0.62), m.street
                            ));
                        }
                        out.push((far + row as f64 * self.r * 0.12, p, turn, track));
                    }
                }
            }
        }
        out
    }

    fn holding(&mut self, p: V, a: f64, w: f64, d: f64) {
        let m = self.mat.clone();
        let (c, s) = (a.cos(), a.sin());
        let world = |x: f64, y: f64| V(p.0 + x * c - y * s, p.1 + x * s + y * c);
        let (hw, hd) = (w / 2.0, d / 2.0);
        let (yw, yd) = ((w * 0.55).min(34.0), (d * 0.42).min(25.0));
        let flip = self.g.flip(); // which end of the front the yard takes
        let x0 = if flip > 0.0 { -hw } else { hw - yw };
        let kind = m.kind;
        let crops: &[&str] = match kind {
            "turf" => &["pasture", "meadow", "grain", "pasture"],
            "stone" => &["pasture", "grain", "meadow", "veg"],
            "thatch" => &["paddy", "paddy", "paddy", "veg", "orchard"],
            "adobe" => &["veg", "grain", "grove", "veg", "pasture"],
            "cavern" => &["beds", "beds", "beds", "pasture"],
            "tile" => &["grain", "vines", "orchard", "veg", "plough", "pasture"],
            _ => &["grain", "plough", "veg", "pasture", "orchard", "meadow"],
        };
        let mut art: Vec<String> = Vec::new();
        // the fields: strips running back from the farm, sharing their boundaries
        let cols = if w < 62.0 { 2 } else { 3 };
        let mut inner: Vec<f64> = (1..cols).map(|k| -hw + w * (k as f64 / cols as f64 + self.g.uniform(-0.06, 0.06))).collect();
        inner.sort_by(|a, b| a.total_cmp(b));
        let mut cuts = vec![-hw];
        cuts.extend(inner);
        cuts.push(hw);
        for k in 0..cuts.len() - 1 {
            let crop = *self.g.pick(crops);
            art.push(self.parcel(crop, cuts[k], -hd + yd, cuts[k + 1] - cuts[k], d - yd));
        }
        let beside = if flip > 0.0 { -hw + yw } else { -hw };
        if w - yw > 10.0 {
            let crop = if self.cavern { "beds" } else { *self.g.pick(&["veg", "veg", "orchard", "pasture"]) };
            art.push(self.parcel(crop, beside, -hd, w - yw, yd));
        }
        // the farmyard
        let trodden = shade(m.street, 0.95);
        art.push(format!(
            "<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{trodden}\" stroke=\"{}\" stroke-width=\"1.2\"/>",
            n(x0), n(-hd), n(yw), n(yd), shade(m.street, 0.55)
        ));
        let first: &[&str] = if self.cavern { &["crates", "ore"] } else { &["hay", "woodpile"] };
        let second: &[&str] = if self.cavern { &["pen", "crates"] } else { &["pen", "sheep", "pots"] };
        let k1 = *self.g.pick(first);
        let k2 = *self.g.pick(second);
        for (kind_, lx, ly) in [(k1, yw * 0.34, yd - 6.0), (k2, yw * 0.62, yd - 6.0)] {
            let y = self.yard(kind_, 9.0, 7.0);
            art.push(format!("<g transform=\"translate({} {})\">{y}</g>", n(x0 + lx), n(-hd + ly)));
        }
        self.under_fields.push(format!("<g transform=\"translate({} {}) rotate({})\">{}</g>", n(p.0), n(p.1), n(a.to_degrees()), art.concat()));
        let end = if flip > 0.0 { x0 + yw - 6.0 } else { x0 + 6.0 }; // the barn across the inner end
        let door = if flip > 0.0 { x0 + yw * 0.36 } else { x0 + yw * 0.64 };
        let hxy = world(door, -hd + 6.5);
        let bxy = world(end, -hd + yd * 0.52);
        let barn = shade(m.roofs[0], 0.78);
        if m.stilts {
            let t = self.deck(hxy.0, hxy.1, a, 15.0, 11.0);
            self.top.push(t);
        }
        if kind == "turf" {
            let t = self.long_house(hxy.0, hxy.1, a, (yw * 0.62).min(20.0), 8.5);
            self.top.push(t);
        } else {
            let t = self.house(hxy.0, hxy.1, a, 12.5, 8.5, None, None);
            self.top.push(t);
        }
        let t = self.house(bxy.0, bxy.1, a + PI / 2.0, (yd - 5.0).min(17.0), 9.0, None, Some(&barn));
        self.top.push(t);
        if yd > 20.0 {
            let sxy = world(door, -hd + yd - 14.0);
            let t = self.house(sxy.0, sxy.1, a, 6.5, 5.0, None, Some(&barn));
            self.top.push(t);
        }
    }

    /// One field, in its holding's own frame: furrows run away from the road.
    fn parcel(&mut self, crop: &str, x: f64, y: f64, w: f64, d: f64) -> String {
        let m = self.mat.clone();
        let bx = |fill: &str, extra: &str| format!("<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{fill}\"{extra}/>", n(x), n(y), n(w), n(d));
        let rows = |gap: f64| -> String { arange(x + gap * 0.8, x + w - 1.0, gap).iter().map(|px| format!("M{} {}V{}", n(*px), n(y + 1.5), n(y + d - 1.5))).collect() };
        let line = |d_: &str, colour: &str, wide: f64, extra: &str| format!("<path d=\"{d_}\" stroke=\"{colour}\" stroke-width=\"{wide}\" fill=\"none\"{extra}/>");
        let spots = |gap: f64| -> Vec<(f64, f64)> {
            let mut v = Vec::new();
            for px in arange(x + gap * 0.7, x + w - gap * 0.4, gap) {
                for py in arange(y + gap * 0.7, y + d - gap * 0.4, gap) {
                    v.push((px, py));
                }
            }
            v
        };
        let ground = m.ground;
        let mut art;
        match crop {
            "grain" => {
                let colour = shade(if m.kind != "turf" { "#d2b45c" } else { "#bcae72" }, self.g.uniform(0.9, 1.1));
                art = bx(&colour, "") + &line(&rows(2.4), &shade(&colour, 0.8), 0.9, "");
            }
            "plough" => {
                let colour = shade("#9a774e", self.g.uniform(0.9, 1.1));
                art = bx(&colour, "") + &line(&rows(2.6), &shade(&colour, 0.72), 1.2, "");
            }
            "veg" => {
                art = bx("#92794f", "");
                for px in arange(x + 2.4, x + w - 1.4, 3.2) {
                    let c = *self.g.pick(&["#4f7f35", "#79a044", "#a3a84a"]);
                    art += &line(&format!("M{} {}V{}", n(px), n(y + 2.0), n(y + d - 2.0)), c, 1.7, " stroke-dasharray=\"1.4 0.9\"");
                }
            }
            "vines" => {
                art = bx(&shade(m.field, 1.1), "") + &line(&rows(3.4), "#5c6e2e", 1.8, " stroke-linecap=\"round\" stroke-dasharray=\"0.3 2.6\"");
            }
            "orchard" => {
                art = bx(&shade(ground, 0.96), "");
                for (px, py) in spots(7.0) {
                    art += &format!(
                        "<circle cx=\"{}\" cy=\"{}\" r=\"2.3\" fill=\"#4d7833\" stroke=\"{INK}\" stroke-width=\"0.4\"/><circle cx=\"{}\" cy=\"{}\" r=\"1\" fill=\"#6f9a44\"/>",
                        n(px), n(py), n(px - 0.6), n(py - 0.6)
                    );
                }
            }
            "grove" => {
                art = bx("#a9a763", " opacity=\"0.85\"");
                for (px, py) in spots(10.0) {
                    art += &self.tree(V(px, py), 3.6);
                }
            }
            "paddy" => {
                art = bx(m.water, "") + &line(&rows(2.8), "#a8cf72", 1.2, " stroke-dasharray=\"0.8 1.3\"");
            }
            "beds" => {
                let glow = *self.g.pick(&["#4fc3b0", "#8f7fd6", "#c78bd0"]);
                art = bx("#453a4e", "") + &line(&rows(3.2), glow, 1.9, " stroke-linecap=\"round\" stroke-dasharray=\"0.4 2.4\"");
            }
            _ => {
                // pasture and hay meadow
                let colour = shade(ground, if crop == "pasture" { 1.12 } else { 1.22 });
                art = bx(&colour, "");
                if crop == "pasture" {
                    let beast = *self.g.pick(&["#efeae0", "#efeae0", "#8a6a4c", "#c9b596"]);
                    let herd = V(self.g.uniform(x + 3.0, x + w - 3.0), self.g.uniform(y + 3.0, y + d - 3.0));
                    for _ in 0..self.g.integers(4, 10) {
                        let bx_ = (herd.0 + self.g.normal(0.0, 5.0)).clamp(x + 2.0, x + w - 2.0);
                        let by_ = (herd.1 + self.g.normal(0.0, 5.0)).clamp(y + 2.0, y + d - 2.0);
                        let turn = self.g.uniform(0.0, 180.0);
                        art += &format!(
                            "<ellipse cx=\"{}\" cy=\"{}\" rx=\"1.5\" ry=\"1\" fill=\"{beast}\" stroke=\"{INK}\" stroke-width=\"0.4\" transform=\"rotate({} {} {})\"/>",
                            n(bx_), n(by_), n(turn), n(bx_), n(by_)
                        );
                    }
                } else {
                    for (px, py) in spots(13.0) {
                        art += &format!("<circle cx=\"{}\" cy=\"{}\" r=\"1.9\" fill=\"#d8b95a\" stroke=\"#8a6f2c\" stroke-width=\"0.5\"/>", n(px), n(py));
                    }
                }
            }
        }
        let edge = match m.kind {
            "turf" => Some(("#7d7a70", 1.8, "2.2 0.6")),
            "stone" => Some(("#8b877e", 1.9, "2.2 0.6")),
            "adobe" => Some(("#a9825a", 1.6, "")),
            "thatch" => Some(("#9c8456", 1.7, "")),
            "cavern" => Some(("#6d625b", 1.8, "2.2 0.6")),
            _ => None,
        };
        if let Some((colour, wide, dash)) = edge {
            let dash = if dash.is_empty() { String::new() } else { format!(" stroke-dasharray=\"{dash}\"") };
            art += &bx("none", &format!(" stroke=\"{colour}\" stroke-width=\"{wide}\"{dash}"));
        } else {
            // a hedge
            art += &bx("none", " stroke=\"#47652f\" stroke-width=\"2.4\" stroke-linecap=\"round\" stroke-dasharray=\"0.1 2.1\"");
        }
        art
    }

    /// A windmill on the highest open ground near the town, and a watermill where the river runs clear of it.
    fn mills(&mut self) {
        let m = self.mat.clone();
        if matches!(m.kind, "timber" | "tile" | "stone") {
            let mut best: Option<(f64, V)> = None;
            for _ in 0..500 {
                let a = self.g.uniform(0.0, TAU);
                let p = self.centre + V::dir(a) * (self.extent(a) + self.g.uniform(0.1, 0.6) * self.r);
                if !self.seen(p, -30.0) {
                    continue;
                }
                if best.is_some_and(|b| self.height(p) <= b.0) {
                    continue;
                }
                let Some(around) = self.ground.cells(p.0, p.1, 0.0, 30.0, 30.0) else { continue };
                if around.iter().any(|&i| self.ground.full.v[i] || self.ground.water.v[i] || self.ground.rock.v[i]) {
                    continue;
                }
                best = Some((self.height(p), p));
            }
            if let Some((_, p)) = best {
                self.ground.take(p.0, p.1, 0.0, 28.0, 28.0, 0.0, None, false);
                let turn = self.g.uniform(10.0, 80.0);
                let sails: String = (0..4)
                    .map(|k| {
                        format!(
                            "<g transform=\"rotate({})\"><path d=\"M0 0H15\" stroke=\"{INK}\" stroke-width=\"1.2\"/><rect x=\"4\" y=\"0\" width=\"11\" height=\"3.6\" fill=\"#efe6cf\" stroke=\"{INK}\" stroke-width=\"0.6\"/><path d=\"M7 0v3.6M10 0v3.6M13 0v3.6\" stroke=\"{INK}\" stroke-width=\"0.35\"/></g>",
                            n(turn + 90.0 * k as f64)
                        )
                    })
                    .collect();
                self.top.push(format!(
                    "<g transform=\"translate({} {})\"><circle cx=\"2.5\" cy=\"3\" r=\"6.5\" fill=\"#000\" opacity=\"0.28\"/><circle r=\"6.5\" fill=\"{}\" stroke=\"{INK}\" stroke-width=\"0.9\"/><circle r=\"4\" fill=\"{}\" stroke=\"{INK}\" stroke-width=\"0.6\"/>{sails}<circle r=\"1.2\" fill=\"{INK}\"/></g>",
                    n(p.0), n(p.1), m.wall, m.roofs[0]
                ));
                self.labels.push((p.0, p.1 + 21.0, "Windmill".into(), 0.75));
            }
        }
        let Some(river) = self.river_line.clone() else { return };
        if self.cavern {
            return; // (no wheel turns in a chasm)
        }
        let line = resample(&river, 8.0);
        if line.len() < 5 {
            return;
        }
        let mut order: Vec<usize> = (2..line.len() - 2).collect();
        order.sort_by(|&a, &b| (self.outer(line[a]) - self.r * 0.25).abs().total_cmp(&(self.outer(line[b]) - self.r * 0.25).abs()));
        for i in order {
            if !self.seen(line[i], -40.0) || self.outer(line[i]) < self.r * 0.08 {
                continue;
            }
            let t = line[i + 2] - line[i - 2];
            let a = t.1.atan2(t.0);
            for side in [1.0, -1.0] {
                let away = V(-a.sin(), a.cos()) * side;
                let p = line[i] + away * (self.river_width / 2.0 + 9.0);
                if !self.ground.take(p.0, p.1, a, 17.0, 11.0, 0.5, None, false) {
                    continue;
                }
                let wheel = line[i] + away * (self.river_width / 2.0 - 1.0);
                let spokes: String = arange(-5.0, 6.0, 2.0).iter().map(|px| format!("M{} -2.4v4.8", n(*px))).collect();
                let h = self.house(p.0, p.1, a, 16.0, 10.5, None, None);
                self.top.push(h);
                self.top.push(format!(
                    "<g transform=\"translate({} {}) rotate({})\"><rect x=\"-6\" y=\"-2.4\" width=\"12\" height=\"4.8\" rx=\"2\" fill=\"#8a6236\" stroke=\"{INK}\" stroke-width=\"0.8\"/><path d=\"{spokes}\" stroke=\"{INK}\" stroke-width=\"0.6\"/></g>",
                    n(wheel.0), n(wheel.1), n(a.to_degrees())
                ));
                self.labels.push((p.0, p.1 + 19.0, "Watermill".into(), 0.75));
                return;
            }
        }
    }
}
