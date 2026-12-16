//! Houses, the great buildings, greens, the harbour, and the whole drawing put together.

use std::f64::consts::{PI, TAU};

use super::{arange, escape, layer, n, path, resample, shade, simplify, smooth, steps, wander, Grid, Plan, G, INK, V};

fn bx(x0: f64, y0: f64, x1: f64, y1: f64, fill: &str, extra: &str) -> String {
    format!("<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{fill}\"{extra}/>", n(x0), n(y0), n(x1 - x0), n(y1 - y0))
}

fn gradient(pts: &[V]) -> Vec<f64> {
    // the heading at each point, from NumPy-style differences
    let k = pts.len();
    if k < 2 {
        return vec![0.0; k];
    }
    (0..k)
        .map(|i| {
            let d = if i == 0 {
                pts[1] - pts[0]
            } else if i == k - 1 {
                pts[k - 1] - pts[k - 2]
            } else {
                (pts[i + 1] - pts[i - 1]) * 0.5
            };
            d.1.atan2(d.0)
        })
        .collect()
}

impl Plan {
    /// Add a far house's roof slope to the one path of its tone: relative strokes, so the numbers stay short.
    fn far_add(&mut self, fill: &str, pts: &[V]) {
        let d = self.far.entry(fill.to_string()).or_default();
        d.push_str(&format!("M{} {}", n(pts[0].0), n(pts[0].1)));
        for k in 1..pts.len() {
            d.push_str(&format!("l{} {}", n(pts[k].0 - pts[k - 1].0), n(pts[k].1 - pts[k - 1].1)));
        }
        d.push('z');
    }

    fn far_circle(&mut self, fill: &str, x: f64, y: f64, r: f64) {
        let d = self.far.entry(fill.to_string()).or_default();
        d.push_str(&format!("M{} {}a{r} {r} 0 1 0 {} 0a{r} {r} 0 1 0 {} 0z", n(x - r), n(y), n(2.0 * r), n(-2.0 * r), r = n(r)));
    }

    // ── houses ──
    /// One roof seen from above, w along the street and d back from it, turned a radians.
    pub fn house(&mut self, x: f64, y: f64, a: f64, w: f64, d: f64, roof: Option<&str>, colour: Option<&str>) -> String {
        let roof = roof.unwrap_or(self.mat.roof).to_string();
        let colour: String = match colour {
            Some(c) => c.to_string(),
            None => {
                let k = self.g.below(self.mat.roofs.len());
                self.roof_tone.map_or_else(|| self.mat.roofs[k].to_string(), String::from)
            }
        };
        if self.light && (V(x, y) - self.centre).len() > self.r * 0.4 {
            // in a great city the far houses are drawn plain: the two slopes of the roof as two small polygons (the outline is
            // the page's `.h` style)
            // (the variety comes from the house's place, not the plan's stream: the rest of the plan is as it was)
            let mut h = (x * 10.0) as i64 as u64 ^ ((y * 10.0) as i64 as u64).rotate_left(29);
            h = h.wrapping_mul(0x9E37_79B9_7F4A_7C15) ^ (h >> 31);
            h = h.wrapping_mul(0xBF58_476D_1CE4_E5B9);
            let unit = |k: u32| ((h >> (k * 9)) & 511) as f64 / 511.0;
            let (w, d, a) = (w * (0.82 + 0.4 * unit(0)), d * (0.82 + 0.4 * unit(1)), a + (unit(2) - 0.5) * 0.3);
            let (hw, hd) = (w / 2.0, d / 2.0);
            let tone = 0.9 + 0.2 * (unit(3) * 4.0).floor() / 3.0;
            let (lit, dim) = (shade(&colour, 1.12 * tone), shade(&colour, 0.74 * tone));
            let (sin, cos) = a.sin_cos();
            let at = |px: f64, py: f64| V(x + px * cos - py * sin, y + px * sin + py * cos);
            let mut polys: Vec<([(f64, f64); 4], String)> = Vec::new();
            if roof == "flat" {
                polys.push(([(-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)], colour.clone()));
            } else if w >= d {
                polys.push(([(-hw, -hd), (hw, -hd), (hw, 0.0), (-hw, 0.0)], lit));
                polys.push(([(-hw, 0.0), (hw, 0.0), (hw, hd), (-hw, hd)], dim));
            } else {
                polys.push(([(-hw, -hd), (0.0, -hd), (0.0, hd), (-hw, hd)], lit));
                polys.push(([(0.0, -hd), (hw, -hd), (hw, hd), (0.0, hd)], dim));
            }
            if unit(4) < 0.28 {
                // an annex against one end, lower and flat-roofed
                let side = if unit(5) < 0.5 { -1.0 } else { 1.0 };
                let (ax, aw, ad) = (side * (hw + d * 0.2), d * 0.4, d * (0.5 + 0.3 * unit(6)));
                polys.push(([(ax - aw, -ad / 2.0), (ax + aw, -ad / 2.0), (ax + aw, ad / 2.0), (ax - aw, ad / 2.0)], shade(&colour, 0.9 * tone)));
            }
            for (c, fill) in polys {
                let pts: Vec<V> = c.iter().map(|&(px, py)| at(px, py)).collect();
                self.far_add(&fill, &pts);
            }
            return String::new();
        }
        let accent = self.spec["accent"].as_str().unwrap_or("#3f7f77").to_string();
        let g = &mut self.g;
        let (hw, hd) = (w / 2.0, d / 2.0);
        let (lit, dim) = (shade(&colour, 1.12), shade(&colour, 0.74));
        let ink = format!(" stroke=\"{INK}\" stroke-width=\"0.7\"");
        let mut out: Vec<String> = vec![bx(-hw + 1.6, -hd + 2.0, hw + 1.6, hd + 2.0, "#000", " opacity=\"0.28\"")];
        if roof == "flat" {
            out.push(bx(-hw, -hd, hw, hd, &colour, &ink));
            let lip = (hw * 0.2).min(1.1);
            out.push(bx(-hw + lip, -hd + lip, hw - lip, hd - lip, &shade(&colour, 0.92), &format!(" stroke=\"{INK}\" stroke-width=\"0.35\"")));
            for _ in 0..g.integers(0, 3) {
                let (px, py) = (g.uniform(-hw * 0.55, hw * 0.55), g.uniform(-hd * 0.55, hd * 0.55));
                let pick = g.random();
                if pick < 0.35 {
                    out.push(bx(px - 1.1, py - 1.1, px + 1.1, py + 1.1, "#5b4330", &ink));
                } else if pick < 0.65 {
                    out.push(format!("<circle cx=\"{}\" cy=\"{}\" r=\"1\" fill=\"#a4603a\" stroke=\"{INK}\" stroke-width=\"0.4\"/>", n(px), n(py)));
                } else if hw.min(hd) > 4.0 {
                    let rr = hw.min(hd) * 0.5;
                    out.push(format!(
                        "<circle cx=\"0\" cy=\"0\" r=\"{}\" fill=\"{lit}\" stroke=\"{INK}\" stroke-width=\"0.7\"/><circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{}\"/>",
                        n(rr), n(-rr * 0.25), n(-rr * 0.25), n(rr * 0.35), shade(&colour, 1.3)
                    ));
                }
            }
            if w.min(d) > 7.0 && g.random() < 0.4 {
                // an upper room, set back, with its own shadow
                let (uw, ud) = (w * g.uniform(0.38, 0.62), d * g.uniform(0.38, 0.62));
                let (ux, uy) = ((hw - uw / 2.0 - lip) * g.flip(), (hd - ud / 2.0 - lip) * g.flip());
                out.push(bx(ux - uw / 2.0 + 1.1, uy - ud / 2.0 + 1.4, ux + uw / 2.0 + 1.1, uy + ud / 2.0 + 1.4, "#000", " opacity=\"0.28\""));
                out.push(bx(ux - uw / 2.0, uy - ud / 2.0, ux + uw / 2.0, uy + ud / 2.0, &lit, &ink));
                out.push(bx(ux - uw / 2.0 + 0.9, uy - ud / 2.0 + 0.9, ux + uw / 2.0 - 0.9, uy + ud / 2.0 - 0.9, &colour, &format!(" stroke=\"{INK}\" stroke-width=\"0.3\"")));
            }
            if g.random() < 0.16 {
                // a ladder
                let lx = g.uniform(-hw * 0.5, hw * 0.5);
                out.push(format!(
                    "<path d=\"M{} {}v5.5M{} {}v5.5M{} {}h1.6M{} {}h1.6M{} {}h1.6\" stroke=\"#5b4330\" stroke-width=\"0.45\"/>",
                    n(lx), n(hd - 3.5), n(lx + 1.6), n(hd - 3.5), n(lx), n(hd - 2.5), n(lx), n(hd - 1.0), n(lx), n(hd + 0.5)
                ));
            }
            if g.random() < 0.14 {
                // a rug or washing laid out
                let (rx, ry) = (g.uniform(-hw * 0.5, hw * 0.1), g.uniform(-hd * 0.5, hd * 0.1));
                let c = *g.pick(&["#a04a36", "#3f6f8a", "#c79a3b", "#6d4a7e"]);
                out.push(bx(rx, ry, rx + 3.2, ry + 2.2, c, &format!(" stroke=\"{INK}\" stroke-width=\"0.35\"")));
            }
            if g.random() < 0.2 {
                // an awning over the door
                out.push(
                    bx(-hw * 0.7, -hd - 2.6, hw * 0.2, -hd + 0.3, &accent, &format!(" stroke=\"{INK}\" stroke-width=\"0.5\""))
                        + &format!("<path d=\"M{} {}v2.9M{} {}v2.9\" stroke=\"#fff\" stroke-width=\"0.5\" opacity=\"0.45\"/>", n(-hw * 0.4), n(-hd - 2.6), n(-hw * 0.1), n(-hd - 2.6)),
                );
            }
        } else {
            let long_x = w >= d;
            if roof == "hip" || (roof == "slate" && g.random() < 0.5) {
                let ridge = if long_x { (w - d).abs() / 2.0 } else { 0.0 };
                let ridge_y = if long_x { 0.0 } else { (d - w).abs() / 2.0 };
                let (a1, a2) = (V(-ridge, -ridge_y), V(ridge, ridge_y));
                let c = [V(-hw, -hd), V(hw, -hd), V(hw, hd), V(-hw, hd)];
                let faces: Vec<(Vec<V>, String)> = if long_x {
                    vec![(vec![c[0], c[1], a2, a1], lit.clone()), (vec![c[1], c[2], a2], dim.clone()), (vec![c[2], c[3], a1, a2], shade(&colour, 0.84)), (vec![c[3], c[0], a1], colour.clone())]
                } else {
                    vec![(vec![c[0], c[1], a1], lit.clone()), (vec![c[1], c[2], a2, a1], dim.clone()), (vec![c[2], c[3], a2], shade(&colour, 0.84)), (vec![c[3], c[0], a1, a2], colour.clone())]
                };
                for (pts, fill) in faces {
                    out.push(format!("<path d=\"{}\" fill=\"{fill}\" stroke=\"{INK}\" stroke-width=\"0.55\" stroke-linejoin=\"round\"/>", path(&pts, true)));
                }
            } else {
                let (ridge_path, courses): (String, String);
                if long_x {
                    out.push(bx(-hw, -hd, hw, 0.0, &lit, ""));
                    out.push(bx(-hw, 0.0, hw, hd, &dim, ""));
                    ridge_path = format!("M{} 0H{}", n(-hw), n(hw));
                    courses = arange(-hw + 2.0, hw - 1.0, 2.2).iter().map(|px| format!("M{} {}V{}", n(*px), n(-hd), n(hd))).collect();
                } else {
                    out.push(bx(-hw, -hd, 0.0, hd, &lit, ""));
                    out.push(bx(0.0, -hd, hw, hd, &dim, ""));
                    ridge_path = format!("M0 {}V{}", n(-hd), n(hd));
                    courses = arange(-hd + 2.0, hd - 1.0, 2.2).iter().map(|py| format!("M{} {}H{}", n(-hw), n(*py), n(hw))).collect();
                }
                if matches!(roof.as_str(), "shingle" | "slate" | "thatch") && !courses.is_empty() {
                    out.push(format!("<path d=\"{courses}\" stroke=\"{INK}\" stroke-width=\"0.3\" opacity=\"0.45\" fill=\"none\"/>"));
                }
                if roof == "turf" {
                    for _ in 0..(w * d / 14.0) as usize {
                        let (cx, cy) = (g.uniform(-hw, hw), g.uniform(-hd, hd));
                        let k = *g.pick(&[0.6, 1.3]);
                        out.push(format!("<circle cx=\"{}\" cy=\"{}\" r=\"0.7\" fill=\"{}\"/>", n(cx), n(cy), shade(&colour, k)));
                    }
                }
                out.push(bx(-hw, -hd, hw, hd, "none", &ink));
                out.push(format!("<path d=\"{ridge_path}\" stroke=\"{INK}\" stroke-width=\"{}\" fill=\"none\"/>", if roof == "thatch" { "1.4" } else { "0.8" }));
            }
            if matches!(roof.as_str(), "gable" | "slate" | "shingle" | "thatch") && w.max(d) > 9.0 && g.random() < 0.3 {
                let count = g.integers(1, 3) as usize;
                for &k in [-1.0f64, 1.0].iter().take(count) {
                    // dormers looking out of one slope
                    if long_x {
                        let px = k * hw * 0.42;
                        out.push(bx(px - 1.5, hd * 0.15, px + 1.5, hd * 0.8, &colour, &ink) + &format!("<path d=\"M{} {}V{}\" stroke=\"{INK}\" stroke-width=\"0.4\"/>", n(px), n(hd * 0.15), n(hd * 0.8)));
                    } else {
                        let py = k * hd * 0.42;
                        out.push(bx(hw * 0.15, py - 1.5, hw * 0.8, py + 1.5, &colour, &ink) + &format!("<path d=\"M{} {}H{}\" stroke=\"{INK}\" stroke-width=\"0.4\"/>", n(hw * 0.15), n(py), n(hw * 0.8)));
                    }
                }
            }
            if matches!(roof.as_str(), "gable" | "slate" | "hip") && g.random() < 0.75 {
                let (px, py) = if long_x { (g.uniform(-hw * 0.6, hw * 0.6), -hd * 0.35) } else { (-hw * 0.35, g.uniform(-hd * 0.6, hd * 0.6)) };
                out.push(bx(px - 0.9, py - 0.9, px + 0.9, py + 0.9, "#d8cfc0", &ink));
            }
        }
        format!("<g transform=\"translate({} {}) rotate({})\">{}</g>", n(x), n(y), n(a.to_degrees()), out.concat())
    }

    pub fn round_house(&mut self, x: f64, y: f64, size: f64) -> String {
        let k = self.g.below(self.mat.roofs.len());
        let colour = self.mat.roofs[k];
        let off = self.g.uniform(0.0, 1.0);
        if self.light && (V(x, y) - self.centre).len() > self.r * 0.4 {
            // (plain, in a great city: see `house`)
            self.far_circle(colour, x, y, size);
            return String::new();
        }
        let spokes: String = (0..14)
            .map(|i| {
                let t = TAU * i as f64 / 14.0 + off;
                format!("M0 0L{} {}", n(t.cos() * size), n(t.sin() * size))
            })
            .collect();
        format!(
            "<g transform=\"translate({} {})\"><circle cx=\"1.6\" cy=\"2\" r=\"{}\" fill=\"#000\" opacity=\"0.28\"/><circle r=\"{}\" fill=\"{colour}\" stroke=\"{INK}\" stroke-width=\"0.7\"/>\
             <path d=\"M0 {}A{} {} 0 0 1 0 {}A{} {} 0 0 0 0 {}\" fill=\"{}\" transform=\"rotate(-45)\"/>\
             <path d=\"{spokes}\" stroke=\"{INK}\" stroke-width=\"0.3\" opacity=\"0.55\"/><circle r=\"{}\" fill=\"{}\" stroke=\"{INK}\" stroke-width=\"0.6\"/></g>",
            n(x), n(y), n(size), n(size), n(-size), n(size), n(size), n(size), n(size * 0.7), n(size), n(-size), shade(colour, 0.76), n(size * 0.22), shade(colour, 0.55)
        )
    }

    /// A low domed house, its covered doorway turned from the wind.
    pub fn dome(&mut self, x: f64, y: f64, size: f64, a: f64) -> String {
        let k = self.g.below(self.mat.roofs.len());
        let colour = self.mat.roofs[k];
        let door = size * 0.5;
        if self.light && (V(x, y) - self.centre).len() > self.r * 0.4 {
            // (plain, in a great city: see `house`)
            self.far_circle(colour, x, y, size);
            return String::new();
        }
        let rings: String = [0.09, 0.2, 0.31]
            .iter()
            .map(|k| format!("<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"none\" stroke=\"#8ea6bb\" stroke-width=\"0.5\"/>", n(-size * k), n(-size * k), n(size * (1.0 - 1.9 * k))))
            .collect();
        let ticks: String = (0..12)
            .map(|i| {
                let t = TAU * i as f64 / 12.0;
                format!("M{} {}L{} {}", n(t.cos() * size * 0.78), n(t.sin() * size * 0.78), n(t.cos() * size), n(t.sin() * size))
            })
            .collect();
        format!(
            "<g transform=\"translate({} {})\"><ellipse cx=\"2.6\" cy=\"3\" rx=\"{}\" ry=\"{}\" fill=\"#26485f\" opacity=\"0.3\"/>\
             <g transform=\"rotate({})\"><rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" rx=\"{}\" fill=\"#cfdbe5\" stroke=\"{INK}\" stroke-width=\"0.7\"/>\
             <rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"#33261d\"/></g>\
             <circle r=\"{}\" fill=\"{colour}\" stroke=\"{INK}\" stroke-width=\"0.7\"/>\
             <path d=\"M{} {}A{} {} 0 0 1 {} {}A{} {} 0 0 0 {} {}Z\" fill=\"#a9bfd1\"/>\
             {rings}<path d=\"{ticks}\" stroke=\"#8ea6bb\" stroke-width=\"0.5\"/><circle r=\"{}\" fill=\"#4a3a30\"/></g>",
            n(x), n(y), n(size * 1.05), n(size), n(a.to_degrees()), n(size * 0.5), n(-door * 0.6), n(size * 0.95), n(door * 1.2), n(door * 0.4),
            n(size * 1.2), n(-door * 0.38), n(size * 0.22), n(door * 0.76), n(size),
            n(size * 0.71), n(-size * 0.71), n(size), n(size), n(-size * 0.71), n(size * 0.71), n(size * 1.5), n(size * 1.5), n(size * 0.71), n(-size * 0.71), n(size * 0.13)
        )
    }

    pub fn long_house(&mut self, x: f64, y: f64, a: f64, w: f64, d: f64) -> String {
        let k = self.g.below(self.mat.roofs.len());
        let colour = self.mat.roofs[k];
        let (hw, hd) = (w / 2.0, d / 2.0);
        let hull = format!("M{} {}Q0 {} {} {}L{} {}Q0 {} {} {}Z", n(-hw), n(-hd * 0.55), n(-hd * 1.45), n(hw), n(-hd * 0.55), n(hw), n(hd * 0.55), n(hd * 1.45), n(-hw), n(hd * 0.55));
        let half = format!("M{} 0L{} 0L{} {}Q0 {} {} {}Z", n(-hw), n(hw), n(hw), n(hd * 0.55), n(hd * 1.45), n(-hw), n(hd * 0.55));
        let ribs: String = arange(-hw + 3.0, hw - 2.0, 3.0).iter().map(|px| format!("M{} {}V{}", n(*px), n(-hd * 0.8), n(hd * 0.8))).collect();
        format!(
            "<g transform=\"translate({} {}) rotate({})\"><path d=\"{hull}\" fill=\"#000\" opacity=\"0.28\" transform=\"translate(1.6 2.2)\"/>\
             <path d=\"{hull}\" fill=\"{}\"/><path d=\"{half}\" fill=\"{}\"/><path d=\"{ribs}\" stroke=\"{INK}\" stroke-width=\"0.35\" opacity=\"0.4\"/>\
             <path d=\"{hull}\" fill=\"none\" stroke=\"{INK}\" stroke-width=\"0.9\"/><path d=\"M{} 0H{}\" stroke=\"{INK}\" stroke-width=\"1\"/>\
             <rect x=\"-2\" y=\"-1.4\" width=\"4\" height=\"2.8\" fill=\"#3a2f27\" stroke=\"{INK}\" stroke-width=\"0.5\"/></g>",
            n(x), n(y), n(a.to_degrees()), shade(colour, 1.1), shade(colour, 0.76), n(-hw), n(hw)
        )
    }

    /// Try to set a house at a spot; true if there was room.
    pub fn build_one(&mut self, x: f64, y: f64, a: f64, scale: f64, within: Option<&Grid>) -> bool {
        let class = self.class_at(V(x, y));
        let k = scale * if self.cavern { 1.25 } else { 1.08 } * class.map_or(1.0, |c| c.size());
        match self.scarred(x, y, a, k, within) {
            Some(true) => return true,
            Some(false) => return false,
            None => {}
        }
        self.roof_tone = self.scar_roof(V(x, y)).or_else(|| class.and_then(|c| c.roof()));
        let raised = self.raise_house(x, y, a, k, within);
        self.roof_tone = None;
        if !raised {
            return false;
        }
        self.homes.push((x, y, a));
        true
    }

    fn raise_house(&mut self, x: f64, y: f64, a: f64, scale: f64, within: Option<&Grid>) -> bool {
        let plan = self.trad.plan;
        if plan == "round" {
            let size = self.g.uniform(4.6, 7.4) * scale;
            if !self.ground.take(x, y, a, size * 1.8, size * 1.8, 1.6, within, false) {
                return false;
            }
            if self.mat.stilts {
                let t = self.deck(x, y, a, size * 2.3, size * 2.3);
                self.top.push(t);
            }
            let t = self.round_house(x, y, size);
            self.top.push(t);
            return true;
        }
        if plan == "dome" {
            let size = self.g.uniform(3.8, 6.4) * scale;
            if !self.ground.take(x, y, a, size * 2.2, size * 2.2, 1.6, within, false) {
                return false;
            }
            let turn = 0.45 + self.g.uniform(-0.5, 0.5);
            if self.g.random() < 0.35 {
                // a store dome against its side
                let b = turn + PI * self.g.uniform(0.8, 1.2);
                let (px, py, small) = (x + b.cos() * size * 1.35, y + b.sin() * size * 1.35, size * 0.6);
                if self.ground.take(px, py, a, small * 1.2, small * 1.2, 0.0, within, false) {
                    let t = self.dome(px, py, small, b);
                    self.top.push(t);
                }
            }
            let t = self.dome(x, y, size, turn);
            self.top.push(t);
            return true;
        }
        if plan == "longhouse" {
            if self.stores {
                // a store or byre beside the great houses
                let (w, d) = (self.g.uniform(6.0, 9.0) * scale, self.g.uniform(5.0, 7.0) * scale);
                if !self.ground.take(x, y, a, w, d, 2.0, within, false) {
                    return false;
                }
                let t = self.house(x, y, a, w, d, None, None);
                self.top.push(t);
                return true;
            }
            let (w, d) = (self.g.uniform(20.0, 32.0) * scale, self.g.uniform(8.5, 11.0) * scale);
            if !self.ground.take(x, y, a, w, d * 1.2, 2.2, within, false) {
                return false;
            }
            let t = self.long_house(x, y, a, w, d);
            self.top.push(t);
            return true;
        }
        let (mut w, mut d) = (self.g.uniform(9.0, 17.0) * scale, self.g.uniform(8.0, 12.0) * scale);
        if plan == "courtyard" && self.g.random() < 0.6 {
            w = self.g.uniform(16.0, 24.0) * scale;
            d = self.g.uniform(15.0, 21.0) * scale;
            if !self.ground.take(x, y, a, w, d, 0.5, within, false) {
                return false;
            }
            let (c, s) = (a.cos(), a.sin());
            let wing = w.min(d) * 0.3;
            let k = self.g.below(self.mat.roofs.len());
            let colour = self.mat.roofs[k];
            let court = if self.g.random() < 0.6 { self.mat.street.to_string() } else { shade(self.mat.field, 0.9) };
            let mut base = format!(
                "<g transform=\"translate({} {}) rotate({})\"><rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{court}\" stroke=\"{INK}\" stroke-width=\"0.7\"/>",
                n(x), n(y), n(a.to_degrees()), n(-w / 2.0), n(-d / 2.0), n(w), n(d)
            );
            if self.g.random() < 0.5 {
                base += &format!("<circle r=\"{}\" fill=\"#4f7a3a\" stroke=\"{INK}\" stroke-width=\"0.4\"/>", n(self.g.uniform(1.0, 2.2)));
            }
            base += "</g>";
            self.top.push(base);
            let wings = [(0.0, -d / 2.0 + wing / 2.0, w, wing, false), (-w / 2.0 + wing / 2.0, wing / 2.0, wing, d - wing, false), (w / 2.0 - wing / 2.0, wing / 2.0, wing, d - wing, false), (0.0, d / 2.0 - wing * 0.35, w - 2.0 * wing, wing * 0.7, true)];
            for (lx, ly, lw, ld, back) in wings {
                if back && self.g.random() < 0.35 {
                    continue;
                }
                let t = self.house(x + lx * c - ly * s, y + lx * s + ly * c, a, lw, ld, None, Some(colour));
                self.top.push(t);
            }
            return true;
        }
        let gap = if self.mat.stilts { 1.4 } else { 0.6 };
        if !self.ground.take(x, y, a, w, d, gap, within, false) {
            return false;
        }
        let k = self.g.below(self.mat.roofs.len());
        let colour = self.mat.roofs[k];
        let (c, s) = (a.cos(), a.sin());
        if self.mat.stilts {
            let t = self.deck(x, y, a, w + 3.2, d + 3.2);
            self.top.push(t);
            let t = self.house(x, y, a, w, d, None, Some(colour));
            self.top.push(t);
            return true;
        }
        let kind = self.g.random();
        if kind < 0.18 && w > 12.0 && self.mat.roof != "snowcap" {
            // a row under one range, house by house
            let units = (w / 5.5) as usize;
            let each = w / units as f64;
            for i in 0..units {
                let depth = d * self.g.uniform(0.82, 1.0);
                let (lx, ly) = (-w / 2.0 + each * (i as f64 + 0.5), (depth - d) / 2.0);
                let j = self.g.below(self.mat.roofs.len());
                let rc = self.mat.roofs[j];
                let t = self.house(x + lx * c - ly * s, y + lx * s + ly * c, a, each - 0.2, depth, None, Some(rc));
                self.top.push(t);
            }
            return true;
        }
        let t = self.house(x, y, a, w, d, None, Some(colour));
        self.top.push(t);
        if kind < 0.62 {
            // wings behind: an L, or a U about a yard
            let sides: Vec<f64> = if kind < 0.5 { vec![self.g.flip()] } else { vec![-1.0, 1.0] };
            for side in sides {
                let (ww, wd) = (self.g.uniform(4.5, 7.5) * scale, self.g.uniform(6.0, 11.0) * scale);
                let (lx, ly) = ((w / 2.0 - ww / 2.0) * side, d / 2.0 + wd / 2.0);
                let (px, py) = (x + lx * c - ly * s, y + lx * s + ly * c);
                if self.ground.take(px, py, a, ww, wd - 1.6, 0.4, within, false) {
                    let t = self.house(px, py, a, ww, wd, None, Some(colour));
                    self.top.push(t);
                }
            }
        }
        if self.g.random() < 0.2 {
            // barrels and crates by the wall
            for k in 0..self.g.integers(2, 5) {
                let (lx, ly) = (w / 2.0 + 1.3, -d / 2.0 + 1.5 + k as f64 * 1.7);
                let p = V(x + lx * c - ly * s, y + lx * s + ly * c);
                if !self.ground.full.at(p) && !self.ground.water.at(p) {
                    self.top.push(format!("<circle cx=\"{}\" cy=\"{}\" r=\"0.8\" fill=\"#8a6236\" stroke=\"{INK}\" stroke-width=\"0.4\"/>", n(p.0), n(p.1)));
                }
            }
        }
        true
    }

    pub fn deck(&self, x: f64, y: f64, a: f64, w: f64, d: f64) -> String {
        let planks: String = arange(-w / 2.0 + 1.6, w / 2.0, 1.6).iter().map(|px| format!("M{} {}V{}", n(*px), n(-d / 2.0), n(d / 2.0))).collect();
        let mut posts = String::new();
        for px in [-w / 2.0, w / 2.0] {
            for py in [-d / 2.0, d / 2.0] {
                posts += &format!("<circle cx=\"{}\" cy=\"{}\" r=\"0.8\" fill=\"#4a3522\"/>", n(px), n(py));
            }
        }
        format!(
            "<g transform=\"translate({} {}) rotate({})\"><rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"#000\" opacity=\"0.2\"/>\
             <rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"#a98557\" stroke=\"{INK}\" stroke-width=\"0.6\"/>\
             <path d=\"{planks}\" stroke=\"{INK}\" stroke-width=\"0.25\" opacity=\"0.5\"/>{posts}</g>",
            n(x), n(y), n(a.to_degrees()), n(-w / 2.0 + 2.0), n(-d / 2.0 + 2.4), n(w), n(d), n(-w / 2.0), n(-d / 2.0), n(w), n(d)
        )
    }

    pub fn frontage(&mut self, pts: &[V], width: f64, scale: f64, within: &Grid, chance: f64, spacing: f64) {
        let line = resample(pts, spacing);
        for i in 1..line.len().saturating_sub(1) {
            let tangent = line[i + 1] - line[i - 1];
            let length = tangent.len();
            if length == 0.0 {
                continue;
            }
            let (tx, ty) = (tangent.0 / length, tangent.1 / length);
            let a = ty.atan2(tx);
            for side in [-1.0, 1.0] {
                if self.g.random() > chance {
                    continue;
                }
                let depth = match self.trad.plan {
                    "round" => 6.5,
                    "longhouse" => 8.0,
                    "courtyard" => 9.0,
                    "dome" => 6.0,
                    _ => 5.8,
                };
                let off = width / 2.0 + depth * scale + self.g.uniform(0.2, 1.4);
                let (x, y) = (line[i].0 - ty * off * side, line[i].1 + tx * off * side);
                self.build_one(x, y, if side > 0.0 { a } else { a + PI }, scale, Some(within));
            }
        }
    }

    // ── the great buildings ──
    fn great_spot(&mut self, w: f64, d: f64, near: f64, far: f64) -> Option<V> {
        for _ in 0..400 {
            let (a, dist) = (self.g.uniform(0.0, TAU), self.g.uniform(near, far));
            let p = self.centre + V::dir(a) * dist;
            if self.ground.take(p.0, p.1, 0.0, w, d, 4.0, Some(&self.within), false) {
                self.ground.reserve(p.0, p.1, w + 12.0, d + 12.0);
                return Some(p);
            }
        }
        None
    }

    fn on_the_crag(&mut self, w: f64, d: f64) -> Option<V> {
        let top = self.acropolis?;
        for k in 0..60 {
            let p = top + V(self.g.normal(0.0, 2.0 + k as f64 * 0.8), self.g.normal(0.0, 2.0 + k as f64 * 0.8));
            if self.ground.take(p.0, p.1, 0.0, w, d, 2.0 + (12 - k).max(0) as f64, Some(&self.within), false) {
                self.ground.reserve(p.0, p.1, w + 12.0, d + 12.0);
                return Some(p);
            }
        }
        None
    }

    /// The few buildings that are not houses: a stronghold, a house of worship or meeting, the market.
    pub fn great(&mut self) {
        let (m, r) = (self.mat.clone(), self.r);
        let accent = self.spec["accent"].as_str().unwrap_or("#4a6a9a").to_string();
        let stone = if m.kind != "adobe" { "#b9b2a4" } else { "#dcc298" };
        if self.spec["capital"].as_bool().unwrap_or(false) {
            let mut s = (r * 0.36).min(110.0).max(34.0);
            let mut p = self.on_the_crag(s * 1.15, s);
            if p.is_none() {
                p = self.great_spot(s * 1.15, s, r * 0.55, r * 0.9);
            }
            if p.is_none() {
                s *= 0.7;
                p = self.great_spot(s * 1.15, s, r * 0.3, r * 0.95);
            }
            if let Some(V(x, y)) = p {
                let (hw, hd) = (s * 0.55, s * 0.47);
                let yard = [V(x - hw, y - hd), V(x + hw, y - hd * 0.9), V(x + hw * 0.92, y + hd), V(x - hw * 0.95, y + hd * 0.92)];
                self.top.push(format!(
                    "<path d=\"{}\" fill=\"{}\" stroke=\"{INK}\" stroke-width=\"{}\"/><path d=\"{}\" fill=\"none\" stroke=\"{stone}\" stroke-width=\"{}\"/>",
                    path(&yard, true), shade(m.street, 0.96), n(s * 0.09), path(&yard, true), n(s * 0.062)
                ));
                for (bxx, byy, bw, bd) in [(-0.18, -0.12, 0.5, 0.36), (0.18, 0.1, 0.3, 0.46), (-0.2, 0.2, 0.34, 0.2)] {
                    let t = if self.cavern {
                        self.house(x + bxx * s, y + byy * s, 0.0, bw * s, bd * s, Some("slate"), Some("#8f8798"))
                    } else {
                        let roof = if m.roof == "flat" { "flat" } else if m.roof != "thatch" { "slate" } else { "thatch" };
                        let colour = if m.roof == "flat" { Some(stone) } else if m.roof == "thatch" { None } else { Some("#77808c") };
                        self.house(x + bxx * s, y + byy * s, 0.0, bw * s, bd * s, Some(roof), colour)
                    };
                    self.top.push(t);
                }
                for q in yard {
                    let t = self.tower(q, s * 0.085, stone, false);
                    self.top.push(t);
                }
                self.labels.push((x, y + hd + 14.0, if self.cavern { "Deep hold" } else { "Citadel" }.into(), 1.0));
            }
        }
        // the house of worship or meeting
        let s = (r * 0.15).min(46.0).max(24.0);
        let mut p = self.spots.get("worship").copied();
        if p.is_none() {
            p = self.great_spot(s, s, self.plaza + s * 1.2, (r * 0.55).max(self.plaza + s * 3.0));
        }
        if let Some(V(x, y)) = p {
            let plan = self.trad.plan;
            if plan == "dome" {
                let t = self.dome(x, y, s * 0.55, 0.45);
                self.top.push(t);
                self.labels.push((x, y + s * 0.75 + 8.0, "Meeting house".into(), 0.85));
            } else if self.cavern {
                let t = self.pillared_hall(x, y, s * 1.5, s, &accent);
                self.top.push(t);
            } else if m.roof == "flat" {
                let t = self.house(x, y, 0.0, s, s * 0.9, None, None);
                self.top.push(t);
                self.top.push(format!(
                    "<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{accent}\" stroke=\"{INK}\" stroke-width=\"1.2\"/><circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{}\"/>",
                    n(x), n(y), n(s * 0.3), n(x - s * 0.08), n(y - s * 0.08), n(s * 0.11), shade(&accent, 1.45)
                ));
            } else if plan == "round" {
                let t = self.round_house(x, y, s * 0.55);
                self.top.push(t);
                self.top.push(format!("<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{accent}\" stroke=\"{INK}\" stroke-width=\"0.8\"/>", n(x), n(y), n(s * 0.13)));
            } else if plan == "longhouse" {
                let t = self.long_house(x, y, 0.2, s * 1.9, s * 0.7);
                self.top.push(t);
            } else {
                let t = self.house(x, y, 0.0, s * 1.15, s * 0.45, None, Some("#6d7f8c"));
                self.top.push(t);
                let t = self.house(x - s * 0.12, y, 0.0, s * 0.42, s * 0.95, None, Some("#6d7f8c"));
                self.top.push(t);
                let t = self.tower(V(x + s * 0.58, y), s * 0.17, stone, true);
                self.top.push(t);
            }
            if plan != "dome" {
                let name = if self.cavern || plan == "longhouse" { "Great hall" } else { "Temple" };
                self.labels.push((x, y + s * 0.75 + 8.0, name.into(), 0.85));
            }
        }
        if self.spec["relief"].as_str() == Some("dunes") {
            // an inn for the caravans: a wide court
            let s = (r * 0.3).min(60.0).max(34.0);
            let mut p = self.spots.get("inn").copied();
            if p.is_none() {
                p = self.great_spot(s, s, r * 0.5, r * 0.9);
            }
            if let Some(V(x, y)) = p {
                self.top.push(format!(
                    "<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{}\" stroke=\"{INK}\" stroke-width=\"1\"/>",
                    n(x - s / 2.0), n(y - s / 2.0), n(s), n(s), shade(m.street, 0.94)
                ));
                for (bxx, byy, bw, bd) in [(0.0, -0.38, 1.0, 0.24), (0.0, 0.38, 1.0, 0.24), (-0.38, 0.0, 0.24, 0.52), (0.38, 0.0, 0.24, 0.52)] {
                    let t = self.house(x + bxx * s, y + byy * s, 0.0, bw * s, bd * s, Some("flat"), Some(m.roofs[0]));
                    self.top.push(t);
                }
                self.labels.push((x, y + s * 0.5 + 11.0, "Caravanserai".into(), 0.85));
            }
        }
    }

    /// Open ground the town keeps: a green with its pond, a garden court, a bed of great fungus.
    pub fn greens(&mut self) {
        let mut g = self.stream("greens");
        let m = self.mat.clone();
        let due = super::GREEN_AT.iter().filter(|&&at| self.peak as f64 >= at).count();
        let spots: Vec<_> = self.green_spots.iter().take(due).copied().collect();
        for (made, (p, w, d, turn, size)) in spots.into_iter().enumerate() {
            let ang: Vec<f64> = (0..24).map(|i| TAU * i as f64 / 24.0).collect();
            let wob = smooth(&mut g, 24, 0.12, 4);
            let (c, s) = (turn.cos(), turn.sin());
            let edge: Vec<V> = (0..24)
                .map(|i| {
                    let (ex, ey) = (ang[i].cos() * w / 2.0 * (1.0 + wob[i]), ang[i].sin() * d / 2.0 * (1.0 + wob[i]));
                    p + V(ex * c - ey * s, ex * s + ey * c)
                })
                .collect();
            let dry = matches!(m.kind, "adobe" | "cavern");
            let grass = match m.kind {
                "adobe" => "#a8ad5a",
                "cavern" => "#4b4458",
                "turf" => "#98a57a",
                _ => "#8fb56a",
            };
            self.top.push(format!("<path d=\"{}\" fill=\"{grass}\" stroke=\"{}\" stroke-width=\"2.2\" stroke-linejoin=\"round\"/>", path(&edge, true), shade(grass, 0.55)));
            let w1 = wander(&mut g, edge[0], edge[12], size * 0.08, 8.0);
            let w2 = wander(&mut g, edge[6], edge[18], size * 0.08, 8.0);
            self.top.push(format!("<path d=\"{}{}\" fill=\"none\" stroke=\"{}\" stroke-width=\"2.6\"/>", path(&w1, false), path(&w2, false), m.street));
            let pond = p + (edge[3] - p) * 0.5;
            if made == 0 || g.random() < 0.5 {
                if m.kind == "adobe" {
                    self.top.push(format!("<rect x=\"{}\" y=\"{}\" width=\"10\" height=\"7\" fill=\"{}\" stroke=\"{}\" stroke-width=\"2\"/>", n(pond.0 - 5.0), n(pond.1 - 3.5), m.water, m.wall));
                } else {
                    let wob2 = smooth(&mut g, 24, 0.25, 4);
                    let ring: Vec<V> = (0..24).map(|i| pond + V(ang[i].cos() * size * 0.16 * (1.0 + wob2[i]), ang[i].sin() * size * 0.11 * (1.0 + wob2[i]))).collect();
                    self.top.push(format!("<path d=\"{}\" fill=\"{}\" stroke=\"{}\" stroke-width=\"1.4\"/>", path(&ring, true), m.water, shade(grass, 0.55)));
                }
            }
            let mut i = 0;
            while i < 24 {
                let q = p + (edge[i] - p) * g.uniform(0.74, 0.88);
                let sz = g.uniform(2.6, 4.4);
                let t = self.tree(q, sz);
                self.top.push(t);
                i += if dry { 3 } else { 2 };
            }
            for _ in 0..(size * 0.5) as usize {
                // flowers
                let q = p + (edge[g.below(24)] - p) * g.uniform(0.15, 0.7);
                let c = *g.pick(&["#f3e08a", "#e58aa0", "#f6f1e0", "#b59be0"]);
                self.top.push(format!("<circle cx=\"{}\" cy=\"{}\" r=\"0.7\" fill=\"{c}\"/>", n(q.0), n(q.1)));
            }
            if let Some(name) = self.word_at(5 + made) {
                self.labels.push((p.0, p.1 + 3.0, format!("{name} {}", if dry { "Gardens" } else { "Green" }), 0.8));
            }
        }
    }

    // ── the clutter of living ──
    /// Gardens, pens and stacks between and behind the houses: most in villages.
    pub fn yards(&mut self) {
        if self.homes.is_empty() {
            return;
        }
        let wanted = if self.pop < 1500 { self.pop as f64 / 6.0 } else { (self.pop as f64 / 30.0).min(170.0) } as usize;
        let kinds: &[&str] = match self.mat.kind {
            "snow" => &["sled", "fire", "windbreak", "dogs"],
            "adobe" => &["pots", "shade", "goats", "garden"],
            "cavern" => &["crates", "beds", "ore"],
            "turf" => &["sheep", "woodpile", "hay", "garden", "upturned"],
            "thatch" => &["garden", "pigs", "pots", "orchard"],
            _ => &["garden", "orchard", "woodpile", "pen", "hay"],
        };
        let mut made = 0;
        for _ in 0..wanted * 8 {
            if made >= wanted {
                break;
            }
            let (hx, hy, a) = self.homes[self.g.below(self.homes.len())];
            let (b, far) = (self.g.uniform(0.0, TAU), self.g.uniform(8.0, 24.0));
            let (x, y) = (hx + b.cos() * far, hy + b.sin() * far);
            let (w, d) = (self.g.uniform(6.0, 13.0), self.g.uniform(5.0, 9.0));
            if !self.ground.take(x, y, a, w, d, 0.4, Some(&self.within), false) {
                continue;
            }
            made += 1;
            let kind = *self.g.pick(kinds);
            let art = self.yard(kind, w, d);
            self.top.push(format!("<g transform=\"translate({} {}) rotate({})\">{art}</g>", n(x), n(y), n(a.to_degrees())));
        }
    }

    pub fn yard(&mut self, kind: &str, w: f64, d: f64) -> String {
        let accent = self.spec["accent"].as_str().unwrap_or("#8f3b2f").to_string();
        let g = &mut self.g;
        let (hw, hd) = (w / 2.0, d / 2.0);
        let dot = |x: f64, y: f64, r: f64, fill: &str| format!("<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{fill}\" stroke=\"{INK}\" stroke-width=\"0.4\"/>", n(x), n(y), n(r));
        let rect = |x: f64, y: f64, wd: f64, ht: f64, fill: &str, extra: &str| format!("<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{fill}\"{extra}/>", n(x), n(y), n(wd), n(ht));
        let spot = |g: &mut G| (g.uniform(-hw + 1.0, hw - 1.0), g.uniform(-hd + 1.0, hd - 1.0));
        let fence = rect(-hw, -hd, w, d, "none", " stroke=\"#6b4a33\" stroke-width=\"0.9\" stroke-dasharray=\"2.4 0.7\"");
        match kind {
            "garden" | "beds" => {
                let (soil, leaf): (&str, [&str; 3]) = if kind == "beds" { ("#4b3f55", ["#4fc3b0", "#8f7fd6", "#8f7fd6"]) } else { ("#8a6a45", ["#5f8a3a", "#8aa84a", "#b0a24a"]) };
                let nleaf = if kind == "beds" { 2 } else { 3 };
                let mut rows = String::new();
                for py in arange(-hd + 1.5, hd - 0.5, 2.2) {
                    let c = leaf[g.below(nleaf)];
                    rows += &format!("<path d=\"M{} {}H{}\" stroke=\"{c}\" stroke-width=\"1.3\" stroke-dasharray=\"1.2 0.8\"/>", n(-hw + 1.0), n(py), n(hw - 1.0));
                }
                rect(-hw, -hd, w, d, soil, " opacity=\"0.9\"") + &rows + &fence
            }
            "pen" | "sheep" | "goats" | "pigs" | "dogs" => {
                let colour = match kind {
                    "sheep" => "#efeae0",
                    "goats" => "#c9b596",
                    "pigs" => "#d99f96",
                    "dogs" => "#7a6a5c",
                    _ => "#b08a62",
                };
                let ground = if kind == "dogs" { String::new() } else { rect(-hw, -hd, w, d, "#9c8a63", " opacity=\"0.55\"") + &fence };
                let mut beasts = String::new();
                for _ in 0..g.integers(3, 7) {
                    let (x, y) = spot(g);
                    beasts += &format!(
                        "<ellipse cx=\"{}\" cy=\"{}\" rx=\"1.4\" ry=\"0.9\" fill=\"{colour}\" stroke=\"{INK}\" stroke-width=\"0.4\" transform=\"rotate({} {} {})\"/>",
                        n(x), n(y), n(g.uniform(0.0, 180.0)), n(x), n(y)
                    );
                }
                ground + &beasts
            }
            "orchard" => {
                let mut s = String::new();
                for x in arange(-hw + 2.0, hw - 1.0, 4.6) {
                    for y in arange(-hd + 2.0, hd - 1.0, 4.6) {
                        s += &(dot(x, y, 2.1, "#4f7a34") + &format!("<circle cx=\"{}\" cy=\"{}\" r=\"0.9\" fill=\"#6f9a44\"/>", n(x - 0.5), n(y - 0.5)));
                    }
                }
                s
            }
            "woodpile" => {
                let mut s = String::new();
                for py in arange(-hd + 1.0, 1.0, 1.4) {
                    s += &rect(-hw + 1.0, py, w * 0.55, 1.1, "#9a7048", &format!(" stroke=\"{INK}\" stroke-width=\"0.35\""));
                }
                s + &dot(hw - 2.0, hd - 2.0, 1.4, "#c9a06a")
            }
            "hay" => {
                let mut s = String::new();
                for _ in 0..g.integers(1, 4) {
                    let (x, y) = spot(g);
                    s += &(dot(x, y, 2.4, "#d8b95a") + &format!("<circle cx=\"{}\" cy=\"{}\" r=\"1.1\" fill=\"none\" stroke=\"#9a7c30\" stroke-width=\"0.5\"/>", n(x), n(y)));
                }
                s
            }
            "upturned" => format!(
                "<path d=\"M{} 0Q0 {} {} 0Q0 {} {} 0Z\" fill=\"#6b4a33\" stroke=\"{INK}\" stroke-width=\"0.7\"/><path d=\"M{} 0H{}\" stroke=\"{INK}\" stroke-width=\"0.6\"/>",
                n(-hw * 0.8), n(-hd * 0.9), n(hw * 0.8), n(hd * 0.9), n(-hw * 0.8), n(-hw * 0.8), n(hw * 0.8)
            ),
            "pots" => {
                let mut s = String::new();
                for _ in 0..g.integers(4, 9) {
                    let (x, y) = spot(g);
                    let r = g.uniform(0.7, 1.5);
                    let c = *g.pick(&["#a4603a", "#c07a46", "#8a5638"]);
                    s += &dot(x, y, r, c);
                }
                s
            }
            "shade" => {
                let cloth = *g.pick(&["#a04a36", "#c8b58a", "#3f6f6a", accent.as_str()]);
                let mut s = rect(-hw + 1.4, -hd + 1.8, w * 0.8, d * 0.7, "#000", " opacity=\"0.2\"") + &rect(-hw, -hd, w * 0.8, d * 0.7, cloth, &format!(" stroke=\"{INK}\" stroke-width=\"0.5\""));
                for x in [-hw, -hw + w * 0.8] {
                    for y in [-hd, -hd + d * 0.7] {
                        s += &dot(x, y, 0.7, "#5b4330");
                    }
                }
                s
            }
            "crates" | "ore" => {
                let fills: &[&str] = if kind == "crates" { &["#8a6236", "#7a5230"] } else { &["#8d8a85", "#c58b2c", "#6f7b86"] };
                let mut s = String::new();
                for _ in 0..g.integers(3, 8) {
                    let (x, y) = spot(g);
                    let c = *g.pick(fills);
                    let t = g.uniform(0.0, 90.0);
                    s += &rect(x - 1.0, y - 1.0, 2.2, 2.2, c, &format!(" stroke=\"{INK}\" stroke-width=\"0.45\" transform=\"rotate({} {} {})\"", n(t), n(x), n(y)));
                }
                s
            }
            "sled" => {
                let mut s = format!(
                    "<path d=\"M{} -1.6Q{} -1.6 {} -2.6M{} 1.6Q{} 1.6 {} 2.6\" stroke=\"#5b4330\" stroke-width=\"0.9\" fill=\"none\"/>",
                    n(-hw * 0.6), n(hw * 0.5), n(hw * 0.7), n(-hw * 0.6), n(hw * 0.5), n(hw * 0.7)
                );
                for px in arange(-hw * 0.5, hw * 0.3, 2.0) {
                    s += &rect(px, -1.9, 0.9, 3.8, "#8a6236", "");
                }
                s
            }
            "fire" => {
                let mut s = String::new();
                for i in 0..8 {
                    let t = TAU * i as f64 / 8.0;
                    s += &dot(t.cos() * 2.4, t.sin() * 2.4, 0.8, "#6f6a66");
                }
                s + "<circle r=\"1.6\" fill=\"#e8892f\"/><circle r=\"0.8\" fill=\"#ffd66b\"/>"
            }
            _ => {
                // a windbreak of cut blocks
                let d1 = format!("M{} {}Q0 {} {} {}", n(-hw), n(hd * 0.5), n(-hd * 1.1), n(hw), n(hd * 0.5));
                format!(
                    "<path d=\"{d1}\" fill=\"none\" stroke=\"#7d97ad\" stroke-width=\"3.2\"/><path d=\"{d1}\" fill=\"none\" stroke=\"#f4f8fb\" stroke-width=\"2\" stroke-dasharray=\"2.6 0.5\"/>"
                )
            }
        }
    }

    /// A great hall of the deeps: steps, two rows of pillars, a roof of stone ribs and braziers at the door.
    pub fn pillared_hall(&mut self, x: f64, y: f64, w: f64, d: f64, accent: &str) -> String {
        let (hw, hd) = (w / 2.0, d / 2.0);
        let mut out: Vec<String> = [(5.0, "#7d7067"), (2.5, "#948779")]
            .iter()
            .map(|(k, c)| format!("<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{c}\" stroke=\"{INK}\" stroke-width=\"0.8\"/>", n(x - hw - k), n(y - hd - k), n(w + 2.0 * k), n(d + 2.0 * k)))
            .collect();
        out.push(self.house(x, y, 0.0, w * 0.86, d * 0.7, Some("slate"), Some("#9a8c82")));
        for i in 0..8 {
            let px = x - hw * 0.9 + (hw * 1.8) * i as f64 / 7.0;
            for py in [y - hd * 0.86, y + hd * 0.86] {
                out.push(format!("<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"#c9bcac\" stroke=\"{INK}\" stroke-width=\"0.6\"/>", n(px), n(py), n(d * 0.06)));
            }
        }
        out.push(format!(
            "<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{accent}\" stroke=\"{INK}\" stroke-width=\"1\"/><circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{}\"/>",
            n(x), n(y), n(d * 0.17), n(x - d * 0.04), n(y - d * 0.04), n(d * 0.06), shade(accent, 1.45)
        ));
        for px in [x - w * 0.16, x + w * 0.16] {
            out.push(format!(
                "<circle cx=\"{}\" cy=\"{}\" r=\"9\" fill=\"url(#glow)\"/><circle cx=\"{}\" cy=\"{}\" r=\"2.2\" fill=\"#e8892f\" stroke=\"{INK}\" stroke-width=\"0.8\"/>",
                n(px), n(y + hd + 9.0), n(px), n(y + hd + 9.0)
            ));
        }
        out.concat()
    }

    /// Stalls and a well on the common ground in the middle.
    pub fn market(&mut self) {
        let m = self.mat.clone();
        let accent = self.spec["accent"].as_str().unwrap_or("#4a6a9a").to_string();
        let stone = if m.kind != "adobe" { "#b9b2a4" } else { "#dcc298" };
        let V(x, y) = self.centre;
        let cloths = ["#b5483a", "#3f7f77", "#c79a3b", accent.as_str(), "#7a4e86", "#e8dcc0"];
        let g = &mut self.g;
        for _ in 0..(self.plaza.powi(2) / 55.0).min(40.0) as usize {
            let (a, dist) = (g.uniform(0.0, TAU), g.uniform(self.plaza * 0.25, self.plaza * 0.85));
            let (px, py) = (x + a.cos() * dist, y + a.sin() * dist);
            let fill = cloths[g.below(cloths.len())];
            let (w, d) = (g.uniform(3.0, 4.6), g.uniform(2.4, 3.4));
            let turn = g.uniform(0.0, 180.0);
            self.top.push(format!(
                "<g transform=\"translate({} {}) rotate({})\"><rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"#000\" opacity=\"0.25\"/>\
                 <rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{fill}\" stroke=\"{INK}\" stroke-width=\"0.5\"/>\
                 <path d=\"M{} {}V{}M{} {}V{}\" stroke=\"#fff\" stroke-width=\"0.5\" opacity=\"0.5\"/></g>",
                n(px), n(py), n(turn), n(-w / 2.0 + 0.8), n(-d / 2.0 + 1.0), n(w), n(d), n(-w / 2.0), n(-d / 2.0), n(w), n(d),
                n(-w / 6.0), n(-d / 2.0), n(d / 2.0), n(w / 6.0), n(-d / 2.0), n(d / 2.0)
            ));
        }
        self.top.push(format!(
            "<circle cx=\"{}\" cy=\"{}\" r=\"3.4\" fill=\"{stone}\" stroke=\"{INK}\" stroke-width=\"0.9\"/><circle cx=\"{}\" cy=\"{}\" r=\"1.9\" fill=\"{}\"/>",
            n(x), n(y), n(x), n(y), m.deep
        ));
        self.labels.push((x, y - self.plaza - 5.0, if self.trad.plan == "dome" { "Gathering ground" } else { "Market" }.into(), 1.0));
    }

    pub fn harbour(&mut self) {
        let Some(d) = self.sea_dir else { return };
        let side = V(-d.1, d.0);
        if self.mat.kind == "snow" {
            let mut made = 0;
            for _ in 0..300 {
                if made >= (self.pop / 45).max(4) {
                    break;
                }
                let k = self.g.below(self.shore.len().max(1));
                let Some(&s0) = self.shore.get(k) else { return };
                let p = s0 - d * self.g.uniform(5.0, 14.0);
                if (p - self.centre).len() > self.r || !self.ground.take(p.0, p.1, 0.0, 9.0, 9.0, 0.5, None, false) {
                    continue;
                }
                made += 1;
                let a = d.1.atan2(d.0) + self.g.uniform(-0.3, 0.3);
                let long = self.g.uniform(8.0, 11.0);
                let t = self.boat(p, a, long);
                self.top.push(t);
            }
            return;
        }
        let m = self.mat.clone();
        if self.pop > 900 {
            let mut run: Vec<V> = Vec::new();
            let mut runs: Vec<Vec<V>> = Vec::new();
            for p in resample(&self.shore, 4.0) {
                if self.outer(p) < -self.r * 0.04 && !self.ground.rock.at(p) {
                    run.push(p - d * 1.5);
                } else if !run.is_empty() {
                    runs.push(std::mem::take(&mut run));
                }
            }
            if !run.is_empty() {
                runs.push(run);
            }
            for line in runs {
                if line.len() > 4 {
                    let q = path(&line, false);
                    self.top.push(format!(
                        "<path d=\"{q}\" fill=\"none\" stroke=\"{INK}\" stroke-width=\"7.4\" stroke-linejoin=\"round\"/>\
                         <path d=\"{q}\" fill=\"none\" stroke=\"{}\" stroke-width=\"5.6\" stroke-linejoin=\"round\"/>\
                         <path d=\"{q}\" fill=\"none\" stroke=\"{INK}\" stroke-width=\"5.6\" stroke-dasharray=\"0.5 5\" opacity=\"0.4\"/>",
                        m.wall
                    ));
                }
            }
        }
        let count = (self.pop as f64 / 450.0).max(2.0).min(11.0) as usize;
        let mut placed: Vec<V> = Vec::new();
        for k in 0..60usize {
            if placed.len() >= count {
                break;
            }
            let u = ((k % 2) as f64 * 2.0 - 1.0) * (k / 2) as f64 * self.r * 0.07;
            let mut base: Option<V> = None;
            for dist in arange(0.0, self.w as f64, 2.0) {
                let p = self.centre + side * u + d * dist;
                if self.ground.rock.at(p) {
                    break;
                }
                if self.ground.water.at(p) {
                    base = if self.ground.sea.at(p) { Some(p) } else { None };
                    break;
                }
            }
            let Some(base) = base else { continue };
            if self.outer(base) > self.r * 0.15 {
                continue;
            }
            if placed.iter().any(|&q| (base - q).len() < 16.0) {
                continue;
            }
            let long = self.g.uniform(18.0, 18.0 + self.r * 0.1);
            let end = base + d * long;
            if self.ground.full.at(base + d * 4.0) {
                continue;
            }
            placed.push(base);
            let deck = format!("M{} {}L{} {}", n(base.0 - d.0 * 3.0), n(base.1 - d.1 * 3.0), n(end.0), n(end.1));
            self.top.push(format!(
                "<path d=\"{deck}\" stroke=\"{INK}\" stroke-width=\"5.6\" fill=\"none\"/><path d=\"{deck}\" stroke=\"#a98557\" stroke-width=\"4.2\" fill=\"none\"/>\
                 <path d=\"{deck}\" stroke=\"{INK}\" stroke-width=\"4.2\" stroke-dasharray=\"0.4 2\" opacity=\"0.5\" fill=\"none\"/>"
            ));
            for _ in 0..self.g.integers(1, 3) {
                let q = base + d * self.g.uniform(8.0, long) + side * (self.g.flip() * 5.5);
                if self.ground.water.at(q) {
                    let l = self.g.uniform(9.0, 17.0);
                    let t = self.boat(q, d.1.atan2(d.0), l);
                    self.top.push(t);
                }
            }
        }
        for _ in 0..((self.pop as f64 / 900.0).min(5.0) as usize + 1) {
            // a few out on the water
            for _ in 0..60 {
                let q = self.centre + d * self.g.uniform(self.r * 0.6, self.r * 1.1) + side * self.g.uniform(-self.r, self.r);
                if self.ground.water.at(q) {
                    let (a, l) = (self.g.uniform(0.0, 6.28), self.g.uniform(10.0, 20.0));
                    let t = self.boat(q, a, l);
                    self.top.push(t);
                    break;
                }
            }
        }
        if let Some(&first) = placed.first() {
            let q = first + d * 46.0;
            self.labels.push((q.0, q.1, "Harbour".into(), 1.1));
        }
    }

    pub fn boat(&self, p: V, a: f64, long: f64) -> String {
        let wide = long * 0.3;
        let hull = format!("M{} {}Q{} {} {} 0Q{} {} {} {}Z", n(-long / 2.0), n(-wide / 2.0), n(long * 0.25), n(-wide * 0.7), n(long / 2.0), n(long * 0.25), n(wide * 0.7), n(-long / 2.0), n(wide / 2.0));
        let sail = if long > 13.0 {
            format!("<path d=\"M{} {}Q{} 0 {} {}\" stroke=\"#efe6d2\" stroke-width=\"{}\" fill=\"none\"/>", n(long * 0.05), n(-wide * 0.85), n(long * 0.22), n(long * 0.05), n(wide * 0.85), n(wide * 0.32))
        } else {
            String::new()
        };
        format!(
            "<g transform=\"translate({} {}) rotate({})\"><path d=\"{hull}\" fill=\"{}\" stroke=\"{INK}\" stroke-width=\"0.8\"/><path d=\"M{} 0H{}\" stroke=\"{INK}\" stroke-width=\"0.6\"/>{sail}<circle r=\"0.9\" fill=\"{INK}\"/></g>",
            n(p.0), n(p.1), n(a.to_degrees()), self.mat.boat, n(-long * 0.35), n(long * 0.3)
        )
    }

    // ── the whole ──
    pub fn build(&mut self) -> String {
        self.under_fields.clear();
        self.homes.clear();
        self.river_art.clear();
        self.stores = false;
        let dunes = self.spec["relief"].as_str() == Some("dunes");
        if self.cavern {
            self.sea_dir = None;
            self.g = self.stream("cave");
            self.cave();
        } else {
            self.g = self.stream("sea");
            self.sea();
            self.g = self.stream("floes");
            self.floes();
            self.g = self.stream("river");
            self.river();
            if dunes {
                self.g = self.stream("oasis");
                self.oasis();
                self.g = self.stream("dunes");
                self.dunes();
            } else {
                self.g = self.stream("rocks");
                self.rocks();
            }
        }
        self.g = self.stream("relief");
        self.relief();
        self.laid = Grid::new(self.w, self.h); // (laid-out streets already down)
        self.districts();
        self.scars();
        self.g = self.stream("great");
        self.streets();
        self.g = self.stream("terraces");
        self.terraces();
        self.g = self.stream("snow");
        self.snow();
        self.g = self.stream("buildings");
        self.walls();
        self.market();
        self.harbour();
        self.works();
        // where people live now: all of the town, or its middle if it has dwindled (the rest falls to ruin)
        let extent = self.ring_at.clone();
        let whole = self.within.clone();
        let table = steps();
        let lived_step = self.step_for(self.pop);
        let shrunk = table[lived_step] < self.r * 0.93;
        self.trodden = None;
        let (within, lived_at);
        if shrunk {
            let full = (self.ring.clone(), self.open_side.clone());
            self.bounds(table[lived_step]);
            within = self.within.clone();
            lived_at = self.ring_at.clone();
            self.trodden = Some(self.ring.clone()); // (the deserted streets show against the grass)
            self.ring = full.0;
            self.open_side = full.1;
        } else {
            within = whole.clone();
            lived_at = extent.clone();
        }
        self.within = whole.clone();
        self.ring_at = extent.clone();
        let mut rows = self.roads.clone();
        rows.sort_by_key(|v| !v.2);
        let loose = if self.pop > 1500 { 1.0 } else { 0.7 };
        for (pts, width, _) in &rows {
            self.frontage(pts, *width, 1.0, &within, loose, 2.0);
        }
        let persons = match self.trad.plan {
            "longhouse" => 14.0,
            "round" => 4.5,
            "courtyard" => 6.0,
            "dome" => 5.0,
            _ => 4.2,
        };
        let wanted = self.pop as f64 / persons;
        let mut built = self.homes.len() as f64;
        let mut fill = 0.0;
        let every: Vec<V> = self.roads.iter().flat_map(|r| r.0.iter().copied()).collect();
        let turns: Vec<f64> = self.roads.iter().flat_map(|r| gradient(&r.0)).collect();
        self.stores = true;
        self.ring_at = lived_at;
        let near_road = Nearest::new(&every, 24.0);
        while built < wanted && fill < wanted * 25.0 && !every.is_empty() {
            // the yards and back lots
            fill += 1.0;
            let a = self.g.uniform(0.0, TAU);
            let dist = self.extent(a) * self.g.random().powf(0.62); // (thickest in the middle)
            let p = self.centre + V::dir(a) * dist;
            let nearest = near_road.of(p);
            if self.build_one(p.0, p.1, turns[nearest], 0.85, Some(&within)) {
                built += 1.0;
            }
        }
        self.stores = false;
        self.ring_at = extent;
        if shrunk {
            let mut gone = whole.clone();
            gone.clear_where(&within);
            self.ruins(&rows, &gone);
        }
        // beyond the walls, along the roads
        let mut outside = Grid::new(self.w, self.h);
        for i in 0..outside.v.len() {
            outside.v[i] = !self.within.v[i];
        }
        for (pts, width, _) in rows.iter().take(self.main_angles.len()) {
            let near: Vec<V> = pts.iter().copied().filter(|&p| self.outer(p) < self.r * 0.12).collect();
            if near.len() > 3 {
                self.frontage(&near, *width, 0.85, &outside, 0.3, 6.0);
            }
        }
        self.camp();
        self.racks();
        self.yards();
        self.farms();
        self.palms();
        self.woods();
        self.lamps();
        self.svg()
    }

    pub fn svg(&mut self) -> String {
        let mut g = self.stream("ground");
        let m = self.mat.clone();
        let (x0, y0, w, h) = self.view;
        let area = format!("x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\"", n(x0), n(y0), n(w), n(h));
        let dunes = self.spec["relief"].as_str() == Some("dunes");
        let mut out: Vec<String> = vec![
            format!("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"{} {} {} {}\" font-family=\"Georgia, 'Times New Roman', serif\">", n(x0), n(y0), n(w), n(h)),
            format!("<rect {area} fill=\"{}\"/>", m.ground),
        ];
        if self.light {
            out.push(format!("<style>.h{{stroke:{INK};stroke-width:.7;stroke-linejoin:round}}</style>"));
        }
        let mut tufts = String::new();
        for _ in 0..(w * h / 260.0 / super::coarse(w).powi(2)) as usize {
            let (x, y) = (g.uniform(x0, x0 + w), g.uniform(y0, y0 + h));
            tufts += &format!("M{} {}l{} {}", n(x), n(y), n(g.uniform(-1.0, 1.0)), n(g.uniform(-2.4, -0.6)));
        }
        if self.cavern {
            let last = out.len() - 1;
            out[last] = format!("<rect {area} fill=\"{}\"/>", m.rock);
            out.push("<defs><radialGradient id=\"glow\"><stop offset=\"0\" stop-color=\"#ffcf6a\" stop-opacity=\"0.55\"/><stop offset=\"1\" stop-color=\"#ffb040\" stop-opacity=\"0\"/></radialGradient>\
                      <radialGradient id=\"dusk\" r=\"0.7\"><stop offset=\"0.45\" stop-color=\"#000\" stop-opacity=\"0\"/><stop offset=\"1\" stop-color=\"#000\" stop-opacity=\"0.42\"/></radialGradient></defs>"
                .to_string());
        } else if m.kind != "snow" {
            out.push(format!("<path d=\"{tufts}\" stroke=\"{}\" stroke-width=\"0.9\" fill=\"none\"/>", m.speck));
        }
        for _ in 0..if self.cavern || dunes { 0 } else { 60 } {
            let (x, y) = (g.uniform(x0, x0 + w), g.uniform(y0, y0 + h));
            let (rx, ry) = (g.uniform(20.0, 70.0), g.uniform(14.0, 40.0));
            let k = *g.pick(&[0.93, 1.07]);
            out.push(format!("<ellipse cx=\"{}\" cy=\"{}\" rx=\"{}\" ry=\"{}\" fill=\"{}\" opacity=\"0.5\"/>", n(x), n(y), n(rx), n(ry), shade(m.ground, k)));
        }
        out.extend(self.base_art.iter().cloned());
        for (p, art, clear) in &self.scatter {
            if self.seen(*p, 60.0) && !(*clear && (*p - self.centre).len() < self.r * 1.2) {
                out.push(art.clone());
            }
        }
        out.extend(self.under_fields.iter().cloned());
        if self.town > 0.25 {
            // a town's ground is trodden bare between the houses
            let ring = self.trodden.as_ref().unwrap_or(&self.ring);
            out.push(format!("<path d=\"{}\" fill=\"{}\" opacity=\"{}\"/>", path(ring, true), m.street, n(0.35 + 0.4 * self.town)));
        }
        // the paved ground of the town, and the streets
        // in a great city each street is written once, simplified, and used three times
        let big = self.light;
        let kept: Vec<Vec<V>> = self.roads.iter().map(|(pts, _, _)| if big { simplify(pts, 0.6) } else { pts.clone() }).collect();
        let mut defs = String::new();
        let mut paved = String::new();
        let uses = |i: usize, width: f64| format!("<use href=\"#r{i}\" stroke-width=\"{}\"/>", n(width));
        if big {
            for (i, pts) in kept.iter().enumerate() {
                defs += &format!("<path id=\"r{i}\" d=\"{}\"/>", path(pts, false));
            }
            out.push(format!("<defs>{defs}</defs>"));
        }
        for (i, (_, width, _)) in self.roads.iter().enumerate() {
            let w = width + if self.peak > 900 { 13.0 } else { 6.0 };
            paved += &if big { uses(i, w) } else { format!("<path d=\"{}\" stroke-width=\"{}\"/>", path(&kept[i], false), n(w)) };
        }
        out.push(format!("<g fill=\"none\" stroke=\"{}\" stroke-linecap=\"round\" stroke-linejoin=\"round\" opacity=\"0.45\">{paved}</g>", m.street));
        out.extend(self.river_art.iter().cloned());
        out.extend(self.under.iter().cloned());
        let mut by_main: Vec<usize> = (0..self.roads.len()).collect();
        by_main.sort_by_key(|&i| self.roads[i].2);
        for (colour, extra) in [(shade(m.street, 0.62), 2.4), (m.street.to_string(), 0.0)] {
            let mut lines = String::new();
            for &i in &by_main {
                if self.roads[i].0.len() > 1 {
                    let w = self.roads[i].1 + extra;
                    lines += &if big { uses(i, w) } else { format!("<path d=\"{}\" stroke-width=\"{}\"/>", path(&kept[i], false), n(w)) };
                }
            }
            out.push(format!("<g fill=\"none\" stroke=\"{colour}\" stroke-linecap=\"round\" stroke-linejoin=\"round\">{lines}</g>"));
        }
        out.push(format!(
            "<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{}\" stroke=\"{}\" stroke-width=\"1.4\"/>",
            n(self.centre.0), n(self.centre.1), n(self.plaza), m.street, shade(m.street, 0.62)
        ));
        // bridges where a road crosses the river
        if let Some(river) = &self.river_line {
            for (pts, width, _) in &self.roads {
                let line = resample(pts, 2.0);
                let near: Vec<bool> = line.iter().map(|&p| river.iter().map(|&q| (q - p).len()).fold(f64::MAX, f64::min) < self.river_width / 2.0 + 3.0).collect();
                let mut i = 0;
                while i < line.len() {
                    if near[i] {
                        let mut j = i;
                        while j + 1 < line.len() && near[j + 1] {
                            j += 1;
                        }
                        let (a, b) = (line[i.saturating_sub(2)], line[(j + 2).min(line.len() - 1)]);
                        let span = (b - a).len();
                        if 4.0 < span && span < self.river_width * 2.6 {
                            let d = format!("M{} {}L{} {}", n(a.0), n(a.1), n(b.0), n(b.1));
                            let wide = width.max(5.0);
                            out.push(format!(
                                "<path d=\"{d}\" stroke=\"{INK}\" stroke-width=\"{}\"/><path d=\"{d}\" stroke=\"{}\" stroke-width=\"{}\"/><path d=\"{d}\" stroke=\"{}\" stroke-width=\"{}\"/>",
                                n(wide + 4.0), m.wall, n(wide + 2.4), m.street, n(wide - 1.0)
                            ));
                        }
                        i = j;
                    }
                    i += 1;
                }
            }
        }
        out.extend(self.hillshade());
        out.extend(self.stairs.iter().cloned());
        out.extend(self.walls_of_earth.iter().cloned());
        // the far houses of a great city, one path for each roof tone
        out.extend(self.far.iter().map(|(fill, d)| format!("<path class=\"h\" fill=\"{fill}\" d=\"{d}\"/>")));
        out.extend(self.top.iter().cloned());
        out.push(layer("woods", &self.trees));
        if self.cavern {
            out.push(format!("<rect {area} fill=\"url(#dusk)\"/>"));
        }
        let names = self.names();
        out.extend(names);
        out.push("</svg>".into());
        out.concat()
    }

    /// The great streets named along their own course.
    fn street_names(&self, size: f64) -> Vec<(String, Vec<V>)> {
        let mut out = Vec::new();
        let roads: Vec<&Vec<V>> = self.roads.iter().filter(|r| r.2).map(|r| &r.0).collect();
        let wanted = if self.pop < 700 { 0 } else if self.pop < 3000 { 2 } else { 4 };
        let (x0, y0, w, h) = self.view;
        for (i, pts) in roads.iter().enumerate() {
            if out.len() >= wanted {
                break;
            }
            let line = resample(pts, 6.0);
            let part: Vec<V> = line
                .into_iter()
                .filter(|p| {
                    let d = (*p - self.centre).len();
                    d > self.plaza + 12.0 && d < self.r * 0.95 && p.0 > x0 + 20.0 && p.0 < x0 + w - 20.0 && p.1 > y0 + 20.0 && p.1 < y0 + h - 20.0
                })
                .collect();
            let Some(word) = self.word_at(i) else { continue };
            if part.len() < 12 {
                continue;
            }
            let name = format!("{word} {}", ["Street", "Road", "Way", "Walk"][i % 4]);
            let long = (name.chars().count() as f64 * size * 0.55 / 6.0) as usize + 3;
            if part.len() <= long {
                continue;
            }
            let soft: Vec<V> = (0..part.len())
                .map(|k| {
                    let (a, b) = (k.saturating_sub(3), (k + 4).min(part.len()));
                    let c = (b - a) as f64;
                    let s = part[a..b].iter().fold(V(0.0, 0.0), |s, &p| s + p);
                    V(s.0 / c, s.1 / c)
                })
                .collect();
            let mut heading: Vec<f64> = soft.windows(2).map(|p| (p[1].1 - p[0].1).atan2(p[1].0 - p[0].0)).collect();
            for k in 1..heading.len() {
                // unwrap
                let mut diff = heading[k] - heading[k - 1];
                while diff > PI {
                    heading[k] -= TAU;
                    diff -= TAU;
                }
                while diff < -PI {
                    heading[k] += TAU;
                    diff += TAU;
                }
            }
            if heading.len() < long {
                continue;
            }
            let bends: Vec<f64> = (0..=heading.len() - long)
                .map(|k| {
                    let s = &heading[k..k + long];
                    s.iter().cloned().fold(f64::MIN, f64::max) - s.iter().cloned().fold(f64::MAX, f64::min)
                })
                .collect();
            let at = bends.iter().enumerate().min_by(|a, b| a.1.total_cmp(b.1)).map(|(k, _)| k).unwrap_or(0);
            if bends[at] > 1.1 {
                continue; // too winding to letter
            }
            let mut part: Vec<V> = soft[at..(at + long + 1).min(soft.len())].to_vec();
            if part.last().unwrap().0 < part[0].0 {
                part.reverse(); // (so that the name reads left to right)
            }
            out.push((
                format!(
                    "<path id=\"road{i}\" d=\"{}\" fill=\"none\"/><text font-size=\"{}\" fill=\"#fdf8ea\" stroke=\"{INK}\" stroke-width=\"{}\" paint-order=\"stroke\" letter-spacing=\"{}\" dy=\"{}\">\
                     <textPath href=\"#road{i}\" startOffset=\"50%\" text-anchor=\"middle\">{}</textPath></text>",
                    path(&part, false), n(size * 0.66), n(size * 0.14), n(size * 0.14), n(size * 0.22), escape(&name)
                ),
                part,
            ));
        }
        out
    }

    /// The parts of a large town between its great streets.
    fn quarters(&mut self) {
        if self.pop < 1800 || self.main_angles.len() < 2 {
            return;
        }
        let mut angles: Vec<f64> = self.main_angles.iter().map(|a| a.rem_euclid(TAU)).collect();
        angles.sort_by(|a, b| a.total_cmp(b));
        let mut gaps: Vec<(f64, f64)> = (0..angles.len()).map(|i| ((angles[(i + 1) % angles.len()] - angles[i]).rem_euclid(TAU), angles[i])).collect();
        gaps.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
        let mut made = 0;
        for (width, a) in gaps.into_iter().rev() {
            if made >= if self.pop < 4000 { 2 } else { 3 } || self.word_at(0).is_none() {
                break;
            }
            let mid = a + width / 2.0;
            for far in [0.62, 0.45, 0.75, 0.55, 0.85] {
                let p = self.centre + V::dir(mid) * (self.r * far);
                let wide = self.view.2;
                let across = [-0.08, -0.04, 0.0, 0.04, 0.08].map(|k| p + V(wide * k, 0.0));
                if self.seen(p, -30.0)
                    && self.within.at(p)
                    && !self.ground.water.at(p)
                    && !self.ground.rock.at(p)
                    && !across.iter().any(|&q| self.ground.reserved.at(q))
                {
                    let text = format!("{} {}", self.word_at(8 + made).unwrap_or_default(), if self.cavern { "Deeps" } else { "Quarter" });
                    self.quarter_names.insert(text.clone());
                    self.labels.push((p.0, p.1, text, 1.15));
                    made += 1;
                    break;
                }
            }
        }
    }

    fn names(&mut self) -> Vec<String> {
        let (x0, y0, w, h) = self.view;
        let size = w / 62.0;
        self.district_labels();
        self.scar_labels();
        self.quarters();
        let streets = self.street_names(size);
        let (mut places, mut quarters, mut out) = (Vec::new(), Vec::new(), Vec::new());
        // Labels are set most important first (the larger the type, the more it matters) and a label that finds no clear place is
        // left out: none sits over another, over the title or scale, or out on the water (the harbour's own name apart).
        let (title_h, title_w) = (size * 1.9 * 1.7, size * 1.9 * (0.62 * self.spec["name"].as_str().unwrap_or("Town").chars().count() as f64 + 2.0));
        // (centre x, centre y, half width, half height)
        let mut taken: Vec<(f64, f64, f64, f64)> = vec![
            (x0 + w - title_w / 2.0 - size, y0 + h - size * 1.9 * 2.6 + title_h / 2.0, title_w / 2.0 + 6.0, title_h / 2.0 + 6.0),
            (x0 + size + 112.0, y0 + h - size * 1.6, 124.0, size * 2.6),
        ];
        // a street's name runs along it: the length of the lettering is kept clear (about the middle half of the part drawn)
        for (_, part) in &streets {
            let (from, to) = (part.len() / 4, part.len() - part.len() / 4);
            for p in part[from..to].iter().step_by(((size * 1.2 / 6.0) as usize).max(1)) {
                taken.push((p.0, p.1, size * 0.9, size * 0.55));
            }
        }
        let mut named: std::collections::BTreeSet<String> = Default::default();
        let mut order: Vec<usize> = (0..self.labels.len()).collect();
        order.sort_by(|&a, &b| self.labels[b].3.total_cmp(&self.labels[a].3));
        let wet = |p: V, text: &str| text != "Harbour" && self.ground.water.at(p);
        let mut set: Vec<(usize, String, bool)> = Vec::new();
        for i in order {
            let (lx, ly, text, k) = &self.labels[i];
            let (mut x, mut y) = (*lx, *ly);
            if !self.seen(V(x, y), 20.0) {
                continue;
            }
            // one on the water is brought in toward the middle of the town, or left out
            if wet(V(x, y), text) {
                let (dx, dy) = (self.centre.0 - x, self.centre.1 - y);
                let len = dx.hypot(dy).max(1.0);
                let Some(q) = (1..=14).map(|t| V(x + dx / len * size * 0.8 * t as f64, y + dy / len * size * 0.8 * t as f64)).find(|&q| !wet(q, text) && self.within.at(q)) else { continue };
                (x, y) = (q.0, q.1);
            }
            let lines: Vec<&str> = text.split('\n').collect();
            // a name two quarters share is set once, where it matters most
            if self.quarter_names.contains(lines[0]) && !named.insert(lines[0].to_string()) {
                continue;
            }
            let (first, second) = (size * k, size * k * 0.6);
            let half = lines.iter().enumerate().map(|(n, l)| l.chars().count() as f64 * size * k * if n == 0 { 0.29 } else { 0.18 }).fold(0.0, f64::max) + size * 0.2;
            let (above, below) = (first * 0.9, if lines.len() > 1 { second * 1.35 } else { first * 0.25 });
            x = x.max(x0 + half + 6.0).min(x0 + w - half - 6.0);
            let slides: &[f64] = if *k >= 1.1 { &[0.0, 0.9, -0.9, 1.8, -1.8] } else { &[0.0, 0.7, -0.7] };
            let mut placed = None;
            for step in slides {
                let at = (y + step * first).max(y0 + above + 4.0).min(y0 + h - below - 6.0);
                let (cy, hh) = (at + (below - above) / 2.0, (above + below) / 2.0);
                if taken.iter().all(|&(u, q, hw, hh2)| (x - u).abs() > half + hw || (cy - q).abs() > hh + hh2) && (!wet(V(x, at), text) || text == "Harbour") {
                    placed = Some((at, cy, hh));
                    break;
                }
            }
            let Some((at, cy, hh)) = placed else { continue };
            taken.push((x, cy, half, hh));
            let head = lines[0];
            let mut line = format!(
                "<text x=\"{}\" y=\"{}\" font-size=\"{}\" text-anchor=\"middle\" fill=\"#fdf8ea\" stroke=\"{INK}\" stroke-width=\"{}\" paint-order=\"stroke\" letter-spacing=\"1\">{}",
                n(x), n(at), n(first), n(size * 0.22), escape(head)
            );
            if let Some(sub) = lines.get(1) {
                line += &format!("<tspan x=\"{}\" dy=\"{}\" font-size=\"{}\" stroke-width=\"{}\">{}</tspan>", n(x), n(first * 0.8), n(second), n(size * 0.13), escape(sub));
            }
            line += "</text>";
            set.push((i, line, self.quarter_names.contains(head)));
        }
        set.sort_by_key(|s| s.0);
        for (_, line, is_quarter) in set {
            if is_quarter {
                quarters.push(line);
            } else {
                places.push(line);
            }
        }
        out.push(layer("streets", &streets.iter().map(|s| s.0.clone()).collect::<Vec<_>>()));
        out.push(layer("quarters", &quarters));
        out.push(layer("places", &places));
        let name = self.spec["name"].as_str().unwrap_or("Town").to_string();
        let title = size * 1.9;
        let box_w = title * (0.62 * name.chars().count() as f64 + 2.0);
        out.push(format!(
            "<g class=\"l-title\" transform=\"translate({} {})\"><rect width=\"{}\" height=\"{}\" rx=\"{}\" fill=\"#e9d9ae\" stroke=\"{INK}\" stroke-width=\"2\"/>\
             <text x=\"{}\" y=\"{}\" font-size=\"{}\" text-anchor=\"middle\" fill=\"{INK}\">{}</text></g>",
            n(x0 + w - box_w - size), n(y0 + h - title * 2.6), n(box_w), n(title * 1.7), n(title * 0.2), n(box_w / 2.0), n(title * 1.18), n(title), escape(&name)
        ));
        let bar: f64 = if w < 900.0 { 100.0 } else if w < 2000.0 { 200.0 } else { 500.0 };
        // (a canvas unit is a metre; a city too great to lay out so stands at `metres` metres to the unit)
        let metres = bar * self.metres;
        let said = if metres >= 1000.0 {
            format!("{} km · {} mi", n(metres / 1000.0), n((metres * 0.000_621_371 * 10.0).round() / 10.0))
        } else {
            format!("{} m · {} ft", n(metres), (metres * 3.281) as i64)
        };
        out.push(format!(
            "<g class=\"l-scale\" transform=\"translate({} {})\"><rect x=\"-6\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"#f4ecd6\" opacity=\"0.9\" rx=\"3\"/>\
             <path d=\"M0 -5V5M0 0H{bar}M{bar} -5V5\" stroke=\"{INK}\" stroke-width=\"2.2\" fill=\"none\"/>\
             <text x=\"{}\" y=\"{}\" font-size=\"{}\" text-anchor=\"middle\" fill=\"{INK}\">{said}</text></g>",
            n(x0 + size), n(y0 + h - size * 1.6), n(-size * 1.3), n(bar + 12.0), n(size * 2.0), n(bar / 2.0), n(-size * 0.35), n(size * 0.75)
        ));
        out.push(format!(
            "<text class=\"l-contours\" x=\"{}\" y=\"{}\" font-size=\"{}\" fill=\"{INK}\" stroke=\"#f4ecd6\" stroke-width=\"{}\" paint-order=\"stroke\">Contours every {} m</text>",
            n(x0 + size), n(y0 + h - size * 3.2), n(size * 0.7), n(size * 0.16), n(self.interval * if super::coarse(w) > 1.5 { 2.0 } else { 1.0 })
        ));
        out
    }
}

/// Nearest-point lookups over a fixed set of points, the same answer as scanning them all (the first of equal ones).
struct Nearest {
    points: Vec<V>,
    cell: f64,
    low: V,
    cols: usize,
    rows: usize,
    cells: Vec<Vec<u32>>,
}

impl Nearest {
    fn new(points: &[V], cell: f64) -> Nearest {
        let low = points.iter().fold(V(f64::MAX, f64::MAX), |m, p| V(m.0.min(p.0), m.1.min(p.1)));
        let high = points.iter().fold(V(f64::MIN, f64::MIN), |m, p| V(m.0.max(p.0), m.1.max(p.1)));
        let (cols, rows) = if points.is_empty() { (1, 1) } else { (((high.0 - low.0) / cell) as usize + 1, ((high.1 - low.1) / cell) as usize + 1) };
        let mut cells = vec![Vec::new(); cols * rows];
        for (i, p) in points.iter().enumerate() {
            cells[((p.1 - low.1) / cell) as usize * cols + ((p.0 - low.0) / cell) as usize].push(i as u32);
        }
        Nearest { points: points.to_vec(), cell, low, cols, rows, cells }
    }

    /// The index of the point nearest `p` (the lowest index among equals).
    fn of(&self, p: V) -> usize {
        let (fx, fy) = ((p.0 - self.low.0) / self.cell, (p.1 - self.low.1) / self.cell);
        let inside = fx >= 0.0 && fy >= 0.0 && fx < self.cols as f64 && fy < self.rows as f64;
        if !inside || self.points.is_empty() {
            return self.points.iter().enumerate().min_by(|x, y| (*x.1 - p).len().total_cmp(&(*y.1 - p).len())).map(|(i, _)| i).unwrap_or(0);
        }
        let (cx, cy) = (fx as i64, fy as i64);
        let mut best: Option<(f64, usize)> = None;
        let widest = self.cols.max(self.rows) as i64;
        for ring in 0..=widest {
            for y in (cy - ring).max(0)..=(cy + ring).min(self.rows as i64 - 1) {
                let edge = y == cy - ring || y == cy + ring;
                let step = if edge { 1 } else { (2 * ring).max(1) };
                let mut x = cx - ring;
                while x <= cx + ring {
                    if x >= 0 && x < self.cols as i64 {
                        for &i in &self.cells[y as usize * self.cols + x as usize] {
                            let d = (self.points[i as usize] - p).len();
                            if best.is_none_or(|(bd, bi)| d.total_cmp(&bd).is_lt() || (d.total_cmp(&bd).is_eq() && (i as usize) < bi)) {
                                best = Some((d, i as usize));
                            }
                        }
                    }
                    x += step;
                }
            }
            // nothing in a further ring is nearer than the ring's inner edge
            if best.is_some_and(|(d, _)| d <= ring as f64 * self.cell) {
                break;
            }
        }
        best.map_or(0, |b| b.1)
    }
}

pub fn draw(spec: &serde_json::Value) -> String {
    Plan::new(spec).build()
}
