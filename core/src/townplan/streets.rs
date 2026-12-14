//! Streets, the town's outline and its walls.

use std::f64::consts::{PI, TAU};

use super::{
    area_of, interp, n, path, people_in, resample, shade, smooth, steps, wander, Plan, GAP, GREEN_AT, INK, V,
};

/// IEEE remainder: x - n*y, n the whole number nearest x/y (halves to even).
pub fn remainder(x: f64, y: f64) -> f64 {
    x - (x / y).round_ties_even() * y
}

fn wrap(a: f64) -> f64 {
    remainder(a, TAU)
}

impl Plan {
    /// How far from the middle a ray runs before the sea or rock (a river is no bar: it is bridged).
    pub fn reach(&self, angle: f64, limit: f64) -> f64 {
        let d = V::dir(angle);
        let mut dist = 8.0;
        while dist < limit {
            let p = self.centre + d * dist;
            if self.ground.sea.at(p) || self.ground.rock.at(p) {
                return dist;
            }
            dist += 4.0;
        }
        limit
    }

    fn blocked(&self, p: V) -> bool {
        self.ground.water.at(p) || self.ground.rock.at(p) || self.ground.reserved.at(p)
    }

    pub fn streets(&mut self) {
        let mut g = self.stream("streets");
        let s = self.s;
        let w = self.w as f64;
        // the market: the nearest dry open spot to the middle, on one bank
        for _ in 0..300 {
            let mut clear = true;
            'look: for x in [-s * 0.14, 0.0, s * 0.14] {
                for y in [-s * 0.14, 0.0, s * 0.14] {
                    if self.blocked(self.centre + V(x, y)) {
                        clear = false;
                        break 'look;
                    }
                }
            }
            if clear {
                break;
            }
            self.centre = V(self.w as f64 / 2.0, self.h as f64 / 2.0) + V(g.uniform(-0.45, 0.45), g.uniform(-0.45, 0.45)) * s;
        }
        let want = g.integers(3, 6) as usize; // (the roads that met here before there was a town)
        let start = g.uniform(0.0, TAU);
        let mut angles: Vec<f64> = Vec::new();
        if self.shape == "ribbon" {
            // one long way through, along the shore if there is one
            let axis = match self.sea_dir {
                Some(d) => d.1.atan2(d.0) + PI / 2.0,
                None => g.uniform(-0.3, 0.3),
            };
            self.axis = Some(axis);
            for a in [axis, axis + PI, axis - PI / 2.0] {
                if self.reach(a, w) >= s * 1.25 {
                    angles.push(a);
                }
            }
        }
        let tries = if self.shape != "ribbon" || angles.len() < 2 { 48 } else { 0 };
        for k in 0..tries {
            let a = start + k as f64 * 2.39996; // (the golden angle: well spread)
            if angles.iter().any(|&b| wrap(a - b).abs() < 1.9 / want as f64 * 1.6) {
                continue;
            }
            if self.reach(a, w) < s * 1.25 {
                continue; // ends in the sea or a cliff: no road leaves that way
            }
            angles.push(a);
            if angles.len() == want {
                break;
            }
        }
        if angles.len() < 2 {
            // a canyon: in at one end, out at the other
            for k in 0..72 {
                let a = k as f64 * PI / 36.0;
                if self.reach(a, w) > s * 0.9 && angles.iter().all(|&b| wrap(a - b).abs() > 1.2) {
                    angles.push(a);
                }
                if angles.len() >= 3 {
                    break;
                }
            }
        }
        if self.cavern {
            angles = self.tunnels.iter().map(|t| t.0).collect();
        }
        self.main_angles = angles.clone();
        let table = steps();
        let peak_step = self.step_for(self.peak);
        self.r = table[peak_step];
        let main_w = (self.r * 0.03).clamp(4.5, 12.0);
        for (k, &a) in angles.iter().enumerate() {
            if self.cavern {
                self.roads.push((self.tunnels[k].1.clone(), main_w, true));
                continue;
            }
            let end = self.centre + V::dir(a) * w;
            let sway = s * if self.trad.streets == "grid" { 0.03 } else { 0.11 };
            self.roads.push((wander(&mut g, self.centre, end, sway, 12.0), main_w, true));
        }
        for i in 0..self.roads.len() {
            let fine = resample(&self.roads[i].0, 5.0);
            let wet = fine.iter().position(|&p| self.ground.sea.at(p));
            let cut = match wet {
                Some(k) => fine[..k.max(2).min(fine.len())].to_vec(),
                None => fine,
            };
            self.roads[i].0 = cut;
        }
        if self.spec["oasis"].as_bool().unwrap_or(false) {
            let (rx, ry) = (s * 0.43, s * 0.32);
            for i in 0..self.roads.len() {
                let mut fine = resample(&self.roads[i].0, 5.0);
                for p in fine.iter_mut() {
                    let rel = *p - self.pool;
                    let far = (rel.0 / rx).hypot(rel.1 / ry);
                    if far < 1.0 {
                        *p = self.pool + rel * (1.0 / far.max(0.05));
                    }
                }
                self.roads[i].0 = fine;
            }
        }
        // the way down to the water
        if let Some(d) = self.sea_dir {
            let end = self.centre + d * self.reach(d.1.atan2(d.0), w);
            self.roads.push((wander(&mut g, self.centre, end, s * 0.05, 12.0), main_w, true));
        }
        for i in 0..self.roads.len() {
            let pts = self.roads[i].0.clone();
            self.stamp_full(&pts, 5.0); // (one width here, or the town's size would move what follows)
        }
        let through = self.roads.len();
        // then the town, step by step outward, each step leaving what the earlier ones laid
        let mut made = 0;
        for step in 0..=peak_step {
            self.bounds(table[step]);
            let people = people_in(self.dry_area(table[step]) / self.compact);
            self.reserve_spots(step, people);
            let laid = self.roads.len();
            made = self.side_streets(step, people, made, (table[step] * 0.03).clamp(4.5, 12.0));
            for i in laid..self.roads.len() {
                let (pts, width) = (self.roads[i].0.clone(), self.roads[i].1);
                self.stamp_full(&pts, width / 2.0 + 0.8);
            }
        }
        for i in 0..through {
            let (pts, width) = (self.roads[i].0.clone(), self.roads[i].1);
            self.stamp_full(&pts, width / 2.0 + 0.8);
        }
        self.plaza = (self.r * 0.11).max(13.0);
        let (c, pl) = (self.centre, self.plaza);
        let gw = self.ground.w;
        for y in 0..self.ground.h {
            for x in 0..gw {
                if (x as f64 + 0.5 - c.0).powi(2) + (y as f64 + 0.5 - c.1).powi(2) < pl * pl {
                    self.ground.full.v[y * gw + x] = true;
                }
            }
        }
        self.frame();
        self.great();
        self.greens();
    }

    /// The buildable ground a town of that reach would hold: what water and rock leave of its round.
    pub fn dry_area(&self, radius: f64) -> f64 {
        let total: f64 = (0..48).map(|k| self.reach(TAU * k as f64 / 48.0, radius).powi(2)).sum();
        total * PI / 48.0
    }

    /// The first step of outward growth with room enough for so many.
    pub fn step_for(&self, pop: i64) -> usize {
        let need = area_of(pop as f64) * self.compact;
        let table = steps();
        table.iter().enumerate().find(|(_, &radius)| radius >= 80.0 && self.dry_area(radius) >= need).map_or(table.len() - 1, |(k, _)| k)
    }

    /// What the page shows of the canvas.
    pub fn frame(&mut self) {
        let spread = match self.shape.as_str() {
            "ribbon" => 4.0,
            "sprawl" => 3.5,
            _ => 3.2,
        };
        let (cw, ch) = (self.w as f64, self.h as f64);
        let w = (self.r * spread).max(if self.trad.plan == "dome" { 300.0 } else { 340.0 }).min(cw).trunc();
        let h = (w * std::f64::consts::FRAC_1_SQRT_2).min(ch).trunc(); // (ISO A paper, landscape)
        let x = (self.centre.0 - w / 2.0).max(0.0).min(cw - w).trunc();
        let y = (self.centre.1 - h / 2.0).max(0.0).min(ch - h).trunc();
        self.view = (x, y, w, h);
    }

    /// A spot of the given size, found where the ground is free; kept from the lanes.
    fn spot(&mut self, g: &mut super::G, w: f64, d: f64, near: f64, far: f64, turn: f64, within: bool) -> Option<V> {
        for _ in 0..300 {
            let a = g.uniform(0.0, TAU);
            let dist = g.uniform(near, far.max(near + 1.0));
            let p = self.centre + V::dir(a) * dist;
            let ok = if within {
                let wi = std::mem::replace(&mut self.within, super::Grid::new(0, 0));
                let ok = self.ground.take(p.0, p.1, turn, w, d, 3.0, Some(&wi), false);
                self.within = wi;
                ok
            } else {
                self.ground.take(p.0, p.1, turn, w, d, 3.0, None, false)
            };
            if ok {
                self.ground.reserve(p.0, p.1, w.max(d) + 10.0, w.max(d) + 10.0);
                return Some(p);
            }
        }
        None
    }

    fn green(&mut self, g: &mut super::G, near: f64, far: f64, size: f64, within: bool) {
        let (w, d, turn) = (size * g.uniform(0.9, 1.3), size * g.uniform(0.7, 1.0), g.uniform(0.0, PI));
        if let Some(p) = self.spot(g, w, d, near, far, turn, within) {
            self.green_spots.push((p, w, d, turn, size));
        }
    }

    /// Ground kept from the lanes for what is not a house, chosen as the town first reaches that size.
    pub fn reserve_spots(&mut self, step: usize, people: f64) {
        let table = steps();
        let (r, _s) = (table[step], self.s);
        let mut g = self.stream(&format!("spots{step}"));
        let snow = self.mat.kind == "snow";
        let planned = matches!(self.trad.streets, "grid" | "rings");
        if step == 0 {
            // (before there is any lane to be in the way)
            if let Some(p) = self.spot(&mut g, 46.0, 46.0, 34.0, 110.0, 0.0, false) {
                self.spots.insert("worship".into(), p);
            }
            if planned && !snow {
                // a town laid out to a plan sets its squares out with it
                for (near, far, size) in [(60.0, 120.0, 36.0), (140.0, 220.0, 60.0), (230.0, 320.0, 76.0)] {
                    self.green(&mut g, near, far, size, false);
                }
            }
        }
        if self.spec["relief"].as_str() == Some("dunes") && !self.spots.contains_key("inn") && r >= 140.0 {
            if let Some(p) = self.spot(&mut g, 60.0, 60.0, r * 0.4, r * 0.85, 0.0, true) {
                self.spots.insert("inn".into(), p);
            }
        }
        if !planned && !snow && self.green_spots.len() < GREEN_AT.len() && people >= GREEN_AT[self.green_spots.len()] {
            self.green(&mut g, r * 0.3, r * 0.85, (r * 0.24).min(80.0).max(30.0), true);
        }
    }

    /// The streets laid as the town grows to `STEPS[step]`; returns how many lanes it has by then.
    pub fn side_streets(&mut self, step: usize, people: f64, mut made: i64, main_w: f64) -> i64 {
        let table = steps();
        let mut g = self.stream(&format!("lanes{step}"));
        let r = table[step];
        let narrow = (main_w * 0.5).max(2.6);
        let kind = self.trad.streets;
        let gap = GAP;
        if kind == "grid" {
            let a = self.main_angles.first().copied().unwrap_or(0.0);
            let (u, v) = (V::dir(a), V(-a.sin(), a.cos()));
            let far = r * 1.9;
            for (axis, other) in [(u, v), (v, u)] {
                let lim = (far / gap) as i64;
                for k in -lim..=lim {
                    let mid = self.centre + other * (k as f64 * gap);
                    let line = resample(&[mid - axis * far, mid + axis * far], 10.0);
                    self.add_street(&line, narrow);
                }
            }
            return made;
        }
        if kind == "rings" {
            for k in 1..=((r * 1.9 / gap) as i64) {
                let ring = k as f64 * gap;
                let mut sm = self.stream(&format!("ring{k}"));
                let wob = smooth(&mut sm, 90, gap * 0.1, 8);
                let mut rad: Vec<f64> = wob.iter().map(|w| ring + w).collect();
                rad[89] = rad[0];
                let pts: Vec<V> = (0..90)
                    .map(|i| {
                        let a = TAU * i as f64 / 89.0;
                        self.centre + V(a.cos(), a.sin()) * rad[i]
                    })
                    .collect();
                self.add_street(&pts, narrow);
            }
            return made;
        }
        let c = self.centre;
        let mut taken: Vec<V> = self
            .roads
            .iter()
            .flat_map(|(pts, _, _)| resample(pts, 8.0))
            .filter(|p| (p.0 - c.0).abs() < r * 2.4 && (p.1 - c.1).abs() < r * 2.4)
            .collect(); // what of the streets so far lies within the town
        let mut queue: Vec<Vec<V>> = Vec::new();
        for (pts, _, _) in &self.roads {
            let inside: Vec<V> = resample(pts, 8.0).into_iter().filter(|&p| self.within.at(p)).collect();
            if inside.len() >= 4 {
                queue.push(inside);
            }
        }
        let persons = match self.trad.plan {
            "longhouse" => 14,
            "round" => 5,
            "courtyard" => 7,
            _ => 5,
        };
        let wanted_a = ((r / gap).powi(2) * 3.2) as i64;
        let wanted_b = ((people / persons as f64 / if persons == 14 { 3.0 } else { 11.0 }) as i64).max(2);
        let mut wanted = wanted_a.min(wanted_b) - made;
        let mut tries = 0;
        let mut starts: Vec<V> = self.roads.iter().filter(|r| !r.2).map(|r| r.0[0]).collect();
        while !queue.is_empty() && wanted > 0 && tries < 80 + wanted * 30 {
            tries += 1;
            let src = &queue[g.below(queue.len())];
            let line = resample(src, 8.0);
            if line.len() < 4 {
                continue;
            }
            let i = g.integers(1, line.len() as i64 - 2) as usize;
            if self.outer(line[i]) > -r * 0.08 {
                continue;
            }
            if starts.iter().any(|&q| (line[i] - q).len() < gap * 0.6) {
                continue;
            }
            let tangent = line[i + 1] - line[i - 1];
            let a = tangent.1.atan2(tangent.0) + (PI / 2.0) * g.flip() + g.uniform(-0.35, 0.35);
            let long = g.uniform(gap * 1.2, gap * 3.2);
            let end = line[i] + V::dir(a) * long;
            let mut pts = resample(&wander(&mut g, line[i], end, gap * 0.16, 9.0), 6.0);
            if self.slope(line[i]).len() > 0.07 && g.random() < 0.75 {
                // on a hillside, along it
                let (mut p, mut way, mut walk) = (line[i], V::dir(a), vec![line[i]]);
                for _ in 0..((long / 6.0) as usize) {
                    let sl = self.slope(p);
                    let along = V(-sl.1, sl.0) * (1.0 / sl.len().max(1e-6));
                    way = way * 0.5 + (if along.dot(way) >= 0.0 { along } else { along * -1.0 }) * 0.5;
                    way = way * (1.0 / way.len().max(1e-6));
                    p = p + way * 6.0;
                    walk.push(p);
                }
                pts = walk;
            }
            let mut keep = vec![pts[0]];
            for (k, &p) in pts.iter().enumerate().skip(1) {
                if self.blocked(p) || !self.within.at(p) {
                    break;
                }
                let near = taken.iter().map(|&q| (q - p).len()).fold(f64::MAX, f64::min);
                if near < gap * if (k as f64) * 6.0 > gap * 0.7 { 0.55 } else { 0.04 * k as f64 } {
                    break;
                }
                keep.push(p);
            }
            if (keep.len() as f64) * 6.0 < gap * 0.8 {
                continue;
            }
            starts.push(line[i]);
            self.roads.push((keep.clone(), narrow, false));
            taken.extend(keep.iter().copied());
            queue.push(keep);
            wanted -= 1;
            made += 1;
        }
        made
    }

    /// A laid-out street, broken where it meets water or rock.
    pub fn add_street(&mut self, pts: &[V], width: f64) {
        let mut run: Vec<V> = Vec::new();
        for &p in pts {
            let bad = self.blocked(p) || !self.within.at(p) || self.laid.at(p);
            if bad {
                if run.len() > 2 {
                    self.roads.push((std::mem::take(&mut run), width, false));
                }
                run.clear();
            } else {
                run.push(p);
            }
        }
        if run.len() > 2 {
            self.roads.push((run, width, false));
        }
    }

    // ── walls ──
    /// The line a town of that reach keeps within (where its walls run, if it has any).
    pub fn bounds(&mut self, r: f64) {
        let mut g = self.stream("bounds"); // (the same outline at every size, only larger)
        let angles: Vec<f64> = (0..96).map(|k| TAU * k as f64 / 96.0).collect();
        let rad: Vec<f64> = match self.shape.as_str() {
            "sprawl" => {
                // arms out along the roads, waists between them
                let lobes: Vec<f64> = angles
                    .iter()
                    .map(|&t| self.main_angles.iter().map(|&a| (-(wrap(t - a) / 0.62).powi(2)).exp()).fold(0.0, f64::max))
                    .collect();
                let wob = smooth(&mut g, 96, 0.08, 7);
                let mut rad: Vec<f64> = (0..96).map(|k| (0.85 + 0.38 * lobes[k] + wob[k]).clamp(0.7, 1.35)).collect();
                let mean = (rad.iter().map(|v| v * v).sum::<f64>() / 96.0).sqrt();
                for v in rad.iter_mut() {
                    *v *= r * 1.08 / mean;
                }
                rad
            }
            "ribbon" => {
                let axis = self.axis.unwrap_or_else(|| self.main_angles.first().copied().unwrap_or(0.0));
                let long = 1.75f64.min(0.9 * (2.0 / axis.cos().abs().max(1e-6)).min(1.36 / axis.sin().abs().max(1e-6)));
                let wide = 1.15 / long; // (as much ground, however long)
                let wob = smooth(&mut g, 96, 0.06, 6);
                (0..96)
                    .map(|k| r * long * wide / (wide * (angles[k] - axis).cos()).hypot(long * (angles[k] - axis).sin()) * (1.0 + wob[k]))
                    .collect()
            }
            "square" => {
                let a0 = self.main_angles.first().copied().unwrap_or(0.0);
                let wob = smooth(&mut g, 96, 0.025, 6);
                (0..96)
                    .map(|k| {
                        let t = angles[k] - a0;
                        r * 0.97 / (t.cos().abs().powi(7) + t.sin().abs().powi(7)).powf(1.0 / 7.0) * (1.0 + wob[k])
                    })
                    .collect()
            }
            _ => {
                let wob = smooth(&mut g, 96, 0.05, 8);
                (0..96).map(|k| r * 1.06 * (1.0 + wob[k])).collect()
            }
        };
        let (mut ring, mut open_side) = (Vec::new(), Vec::new());
        for (k, &a) in angles.iter().enumerate() {
            let reach = self.reach(a, rad[k] + 14.0);
            ring.push(self.centre + V::dir(a) * rad[k].min(reach - 5.0));
            open_side.push(reach >= rad[k] + 13.0); // water or rock there guards that side by itself
        }
        self.within = self.ground.polygon(&ring);
        let dists: Vec<f64> = ring.iter().map(|&p| (p - self.centre).len()).collect();
        self.ring = ring;
        self.open_side = open_side;
        self.ring_at = (angles, dists);
    }

    /// How far the town reaches from its middle that way.
    pub fn extent(&self, angle: f64) -> f64 {
        let (xs, ys) = &self.ring_at;
        let mut xs = xs.clone();
        let mut ys = ys.clone();
        xs.push(xs[0] + TAU);
        ys.push(ys[0]);
        interp(angle.rem_euclid(TAU), &xs, &ys)
    }

    /// How far a spot lies beyond the town's line (below zero inside it).
    pub fn outer(&self, p: V) -> f64 {
        let d = p - self.centre;
        d.len() - self.extent(d.1.atan2(d.0))
    }

    pub fn walls(&mut self) {
        if !self.spec["walls"].as_bool().unwrap_or(false) {
            return;
        }
        let (r, m) = (self.r, self.mat.clone());
        let palisade = matches!(m.kind, "turf" | "thatch") || self.peak < 900;
        let width = (r * 0.022).min(7.0).max(2.6);
        let roads: Vec<Vec<V>> = self.roads.iter().filter(|r| r.2).map(|r| resample(&r.0, 3.0)).collect();
        let mut gates: Vec<V> = Vec::new();
        let mut segments: Vec<Vec<V>> = Vec::new();
        let ring = self.ring.clone();
        let open_side = self.open_side.clone();
        for i in 0..ring.len() {
            let (a, b) = (ring[i], ring[(i + 1) % ring.len()]);
            if !(open_side[i] || open_side[(i + 1) % ring.len()]) {
                continue;
            }
            let mut run: Vec<V> = Vec::new();
            for p in resample(&[a, b], 2.5) {
                let near = roads.iter().map(|road| road.iter().map(|&q| (q - p).len()).fold(f64::MAX, f64::min)).fold(1e9, f64::min);
                let wet = self.blocked(p);
                if near < width * 1.3 || wet {
                    if near < width * 1.3 && gates.iter().all(|&q| (p - q).len() > width * 6.0) {
                        gates.push(p);
                    }
                    if run.len() > 1 {
                        segments.push(std::mem::take(&mut run));
                    }
                    run = Vec::new();
                } else {
                    run.push(p);
                }
            }
            if run.len() > 1 {
                segments.push(run);
            }
        }
        let colour = if palisade { "#7a5a3a" } else { m.wall };
        for run in &segments {
            let d = path(run, false);
            self.stamp_full(run, width / 2.0 + 2.5);
            self.top.push(format!("<path d=\"{d}\" fill=\"none\" stroke=\"{INK}\" stroke-width=\"{}\" stroke-linecap=\"round\"/>", n(width + 2.0)));
            self.top.push(format!("<path d=\"{d}\" fill=\"none\" stroke=\"{colour}\" stroke-width=\"{}\" stroke-linecap=\"round\"/>", n(width)));
            if palisade {
                self.top.push(format!("<path d=\"{d}\" fill=\"none\" stroke=\"{}\" stroke-width=\"{}\" stroke-dasharray=\"0.7 2.1\"/>", shade(colour, 0.55), n(width)));
            } else {
                self.top.push(format!(
                    "<path d=\"{d}\" fill=\"none\" stroke=\"{}\" stroke-width=\"{}\" stroke-dasharray=\"{} {}\"/>",
                    shade(colour, 0.7), n(width * 0.35), n(width * 0.5), n(width * 0.5)
                ));
            }
        }
        let (mut spaced, mut walked) = (Vec::new(), 0.0);
        for i in 0..ring.len() {
            let prev = ring[(i + ring.len() - 1) % ring.len()];
            walked += (ring[i] - prev).len();
            if walked >= (r * 0.3).max(28.0) {
                walked = 0.0;
                spaced.push(i);
            }
        }
        for &i in &spaced {
            let p = ring[i];
            if open_side[i] && !self.ground.water.at(p) && !self.ground.reserved.at(p) && gates.iter().all(|&q| (p - q).len() > width * 3.0) {
                let t = self.tower(p, width * 1.15, colour, false);
                self.top.push(t);
            }
        }
        for &p in &gates {
            let a = (p.1 - self.centre.1).atan2(p.0 - self.centre.0) + PI / 2.0;
            for side in [-1.0, 1.0] {
                let q = p + V::dir(a) * (side * width * 2.0);
                let t = self.tower(q, width * 1.2, colour, true);
                self.top.push(t);
                if let Some(cells) = self.ground.cells(q.0, q.1, 0.0, width * 2.4, width * 2.4) {
                    for c in cells {
                        self.ground.full.v[c] = true;
                    }
                }
            }
        }
    }

    pub fn tower(&self, p: V, size: f64, colour: &str, square: bool) -> String {
        let V(x, y) = p;
        if square {
            return format!(
                "<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{colour}\" stroke=\"{INK}\" stroke-width=\"1.2\"/><rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{}\" stroke=\"{INK}\" stroke-width=\"0.6\"/>",
                n(x - size), n(y - size), n(size * 2.0), n(size * 2.0), n(x - size * 0.55), n(y - size * 0.55), n(size * 1.1), n(size * 1.1), shade(colour, 0.75)
            );
        }
        let accent = self.spec["accent"].as_str().unwrap_or("#4a6a9a");
        format!(
            "<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{colour}\" stroke=\"{INK}\" stroke-width=\"1.2\"/><circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{}\" stroke=\"{INK}\" stroke-width=\"0.8\"/>",
            n(x), n(y), n(size), n(x), n(y), n(size * 0.55), shade(accent, 1.0)
        )
    }
}
