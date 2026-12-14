//! map.svg of a region's export (legacy/python/histsim/export_map.py): relief and sea as a picture inside the SVG, and over it in
//! lines and text the coast, rivers, realm borders, trade roads, towns, ruins, volcanoes, a grid in kilometres from the
//! centre of the circle, a scale, and a legend. Projection: azimuthal equidistant about the centre of the circle, so
//! distances from the centre and directions from it are true; north is up at the centre.

use std::collections::{BTreeMap, BTreeSet, HashMap};

use rayon::prelude::*;
use serde_json::Value;

use crate::region::*;

const SIZE: f64 = 1000.0;
const TOP: f64 = 64.0;
const MAP: f64 = 920.0;
const LEFT: f64 = (SIZE - MAP) / 2.0;
const GRID: usize = 400;
const MARGIN: f64 = 1.12;
pub(crate) const REALM_COLOURS: [&str; 10] = ["#c0392b", "#2471a3", "#7d3c98", "#d68910", "#138d75", "#a04000", "#2e4053", "#b03a6f", "#5b7d1a", "#6c3483"];
const FONT: &str = "Georgia, 'Times New Roman', serif";

pub(crate) type P = (f64, f64);

/// A grid of numbers, rows north to south.
pub(crate) struct Field {
    pub(crate) h: usize,
    pub(crate) w: usize,
    pub(crate) v: Vec<f64>,
}

impl Field {
    pub(crate) fn at(&self, i: usize, j: usize) -> f64 {
        self.v[i * self.w + j]
    }
}

pub fn svg(r: &Region) -> Result<String, String> {
    let half = r.radius * MARGIN;
    let scale = MAP / (2.0 * half);
    let (cx, cy) = (LEFT + MAP / 2.0, TOP + MAP / 2.0);
    let to_px = move |x: f64, y: f64| -> P { (cx + x * scale, cy - y * scale) };
    let step = 2.0 * half / GRID as f64;
    let gx: Vec<f64> = (0..GRID).map(|k| -half + step * (k as f64 + 0.5)).collect();
    let b = r.e.bundle;
    let (eh, ew) = (b.shape("raster_elevation_m")[0], b.shape("raster_elevation_m")[1]);
    let elev_raster: Vec<f64> = b.floats("raster_elevation_m").iter().map(|&x| f64::from(x)).collect();
    let water = b.u8s("raster_water");
    let land_raster: Vec<f64> = water.iter().map(|&x| if x == 0 { 1.0 } else { 0.0 }).collect();
    let lake_raster: Vec<f64> = water.iter().map(|&x| if x == 2 { 1.0 } else { 0.0 }).collect();
    let (clat, clon) = (r.lat, r.lon);
    let ll: Vec<(f64, f64)> = (0..GRID * GRID).into_par_iter().map(|k| inverse(clat, clon, gx[k % GRID], -gx[k / GRID])).collect();
    let sample = |raster: &[f64]| Field { h: GRID, w: GRID, v: ll.iter().map(|&(la, lo)| bilinear(raster, eh, ew, la, lo)).collect() };
    let (elev, land, lake) = (sample(&elev_raster), sample(&land_raster), sample(&lake_raster));
    let (owner, colours, legend_realms) = owners(r, &ll);
    let png = encode_png(&picture(&elev, &land, &lake, &owner, &colours, step), GRID, GRID)?;

    let height = TOP + MAP + 190.0;
    let mut parts: Vec<String> = vec![
        format!("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 {SIZE} {height}\" width=\"{SIZE}\" height=\"{height}\" font-family=\"{FONT}\">"),
        format!("<title>{}</title>", esc(&format!("{}, year {}", r.title(), r.year))),
        format!("<rect width=\"{SIZE}\" height=\"{height}\" fill=\"#fbf8f0\"/>"),
        format!("<defs><clipPath id=\"frame\"><rect x=\"{LEFT}\" y=\"{TOP}\" width=\"{MAP}\" height=\"{MAP}\"/></clipPath></defs>"),
        format!("<image x=\"{LEFT}\" y=\"{TOP}\" width=\"{MAP}\" height=\"{MAP}\" preserveAspectRatio=\"none\" href=\"data:image/png;base64,{}\"/>", base64(&png)),
        "<g clip-path=\"url(#frame)\">".into()];
    let land_field = Field { h: GRID, w: GRID, v: land.v.clone() };
    parts.push(paths(&contours(&land_field, 0.5, step, half), &to_px, "fill=\"none\" stroke=\"#3b4d61\" stroke-width=\"1.1\" stroke-linejoin=\"round\"", 2));
    parts.push(rivers(r, &to_px, half, &land_field));
    parts.push(borders(&owner, &land_field, step, half, &to_px));
    parts.push(roads(r, &to_px));
    let rad = r.radius * scale;
    parts.push(format!("<path fill=\"#fbf8f0\" fill-opacity=\"0.55\" fill-rule=\"evenodd\" d=\"M{LEFT},{TOP}h{MAP}v{MAP}h-{MAP}z M{:.1},{cy:.1}a{rad:.1},{rad:.1} 0 1,0 {:.1},0a{rad:.1},{rad:.1} 0 1,0 -{:.1},0z\"/>", cx - rad, 2.0 * rad, 2.0 * rad));
    parts.push(format!("<circle cx=\"{cx:.1}\" cy=\"{cy:.1}\" r=\"{rad:.1}\" fill=\"none\" stroke=\"#5d4a36\" stroke-width=\"1.5\" stroke-dasharray=\"6 4\"/>"));
    parts.push(grid(half, scale, cx, cy));
    for m in r.landmarks.iter().filter(|m| m.s("kind") == "volcano") {
        let row = m.i("row") as usize;
        let (px, py) = r.project(r.lat_of(row), r.lon_of(row));
        let (x, y) = to_px(px, py);
        parts.push(format!("<path d=\"M{x:.1},{:.1}l6,11h-12z\" fill=\"#8e2c1a\" stroke=\"#fff\" stroke-width=\"0.8\"/>", y - 7.0));
    }
    parts.push(places(r, &to_px));
    parts.push("</g>".into());
    parts.push(format!("<rect x=\"{LEFT}\" y=\"{TOP}\" width=\"{MAP}\" height=\"{MAP}\" fill=\"none\" stroke=\"#5d4a36\" stroke-width=\"1.2\"/>"));
    parts.push(header(r));
    parts.push(legend(r, &legend_realms, &colours, scale));
    parts.push("</svg>".into());
    Ok(parts.into_iter().filter(|p| !p.is_empty()).collect::<Vec<_>>().join("\n"))
}

// ── geometry ──
/// Latitude and longitude (degrees) of the point x km east and y km north of the centre.
pub(crate) fn inverse(lat0: f64, lon0: f64, x: f64, y: f64) -> (f64, f64) {
    let rho = x.hypot(y);
    let c = rho / EARTH_KM;
    let az = x.atan2(y);
    let (p0, l0) = (lat0.to_radians(), lon0.to_radians());
    let lat = (c.cos() * p0.sin() + c.sin() * p0.cos() * az.cos()).clamp(-1.0, 1.0).asin();
    let lon = l0 + (az.sin() * c.sin() * p0.cos()).atan2(c.cos() - p0.sin() * lat.sin());
    (lat.to_degrees(), (lon.to_degrees() + 180.0).rem_euclid(360.0) - 180.0)
}

/// Bilinear sample of an equirectangular raster (row 0 north, column 0 at 180 W).
pub(crate) fn bilinear(raster: &[f64], h: usize, w: usize, lat: f64, lon: f64) -> f64 {
    let fy = ((90.0 - lat) / 180.0 * h as f64 - 0.5).clamp(0.0, h as f64 - 1.0);
    let fx = (lon + 180.0) / 360.0 * w as f64 - 0.5;
    let (y0, x0) = (fy.floor(), fx.floor());
    let (ty, tx) = (fy - y0, fx - x0);
    let y0 = y0 as usize;
    let y1 = (y0 + 1).min(h - 1);
    let x0i = x0 as i64;
    let (xa, xb) = (x0i.rem_euclid(w as i64) as usize, (x0i + 1).rem_euclid(w as i64) as usize);
    let (a, b, c, d) = (raster[y0 * w + xa], raster[y0 * w + xb], raster[y1 * w + xa], raster[y1 * w + xb]);
    (a * (1.0 - tx) + b * tx) * (1.0 - ty) + (c * (1.0 - tx) + d * tx) * ty
}

/// Realm at each picture cell (-1 none), by the nearest land row; colours; the realms of the legend.
fn owners(r: &Region, ll: &[(f64, f64)]) -> (Vec<i64>, BTreeMap<i64, String>, Vec<i64>) {
    let mut owner = vec![-1i64; ll.len()];
    let Some((row_owner, _)) = r.f.realms.as_ref().filter(|_| r.kingdoms) else { return (owner, BTreeMap::new(), Vec::new()) };
    let reach = r.radius * MARGIN * 1.5 + 100.0;
    let rows: Vec<usize> = (0..r.km.len()).filter(|&x| r.km[x] <= reach).collect();
    if rows.is_empty() {
        return (owner, BTreeMap::new(), Vec::new());
    }
    let xyz = &r.e.world.xyz;
    // the rows in bands of latitude, so that a picture cell looks first at the bands about its own and stops once no
    // farther band can hold a nearer row (the angle between two points is never less than their difference of latitude)
    let lat = &r.e.world.lat;
    let (low, high) = rows.iter().fold((f64::INFINITY, f64::NEG_INFINITY), |m, &x| (m.0.min(lat[x]), m.1.max(lat[x])));
    let bands = 96usize;
    let width = ((high - low) / bands as f64).max(1e-6) * (1.0 + 1e-9);
    let band_of = |la: f64| (((la - low) / width).floor().max(0.0) as usize).min(bands - 1);
    let mut held: Vec<Vec<usize>> = vec![Vec::new(); bands];
    for &x in &rows {
        held[band_of(lat[x])].push(x);
    }
    let rad = std::f64::consts::PI / 180.0;
    owner = ll.par_iter().map(|&(la, lo)| {
        let p = unit(la, lo);
        let mut best = (f64::NEG_INFINITY, usize::MAX);
        let scan = |band: usize, best: &mut (f64, usize)| {
            for &x in &held[band] {
                let d = dot(p, xyz[x]);
                if d > best.0 || (d == best.0 && x < best.1) {
                    *best = (d, x);
                }
            }
        };
        let b0 = band_of(la.clamp(low, high));
        scan(b0, &mut best);
        for step in 1..bands {
            let (up, down) = (b0 + step < bands, b0 >= step);
            if !up && !down {
                break;
            }
            // the nearest the next band on each side can be, in angle
            let gap_up = if up { (low + (b0 + step) as f64 * width - la).max(0.0) * rad } else { f64::INFINITY };
            let gap_down = if down { (la - (low + (b0 + 1 - step) as f64 * width)).max(0.0) * rad } else { f64::INFINITY };
            let found = crate::maths::acos(best.0.clamp(-1.0, 1.0));
            if best.1 != usize::MAX && found < gap_up.min(gap_down) {
                break;
            }
            if up && (best.1 == usize::MAX || gap_up <= found) {
                scan(b0 + step, &mut best);
            }
            if down && (best.1 == usize::MAX || gap_down <= found) {
                scan(b0 - step, &mut best);
            }
        }
        i64::from(row_owner[best.1])
    }).collect();
    let mut shown: Vec<i64> = r.realms.iter().map(|x| x.i("id")).collect();
    for rid in owner.iter().copied().filter(|&x| x >= 0).collect::<BTreeSet<_>>() {
        if !shown.contains(&rid) {
            shown.push(rid);
        }
    }
    let colours: BTreeMap<i64, String> = shown.iter().enumerate().map(|(k, &rid)| (rid, REALM_COLOURS[k % REALM_COLOURS.len()].to_string())).collect();
    let present: BTreeSet<i64> = owner.iter().copied().collect();
    let legend = shown.into_iter().filter(|rid| present.contains(rid)).collect();
    (owner, colours, legend)
}

// ── the picture ──
fn interp(x: f64, stops: &[(f64, [f64; 3])]) -> [f64; 3] {
    if x <= stops[0].0 {
        return stops[0].1;
    }
    for pair in stops.windows(2) {
        if x <= pair[1].0 {
            let t = (x - pair[0].0) / (pair[1].0 - pair[0].0);
            return std::array::from_fn(|c| pair[0].1[c] + t * (pair[1].1[c] - pair[0].1[c]));
        }
    }
    stops[stops.len() - 1].1
}

fn picture(elev: &Field, land: &Field, lake: &Field, owner: &[i64], colours: &BTreeMap<i64, String>, step: f64) -> Vec<u8> {
    const RAMP: [(f64, [f64; 3]); 10] = [(-6000.0, [120.0, 158.0, 196.0]), (-200.0, [166.0, 197.0, 224.0]), (0.0, [190.0, 215.0, 235.0]),
        (1.0, [178.0, 202.0, 150.0]), (200.0, [204.0, 214.0, 160.0]), (600.0, [222.0, 208.0, 160.0]), (1200.0, [196.0, 168.0, 128.0]),
        (2000.0, [168.0, 142.0, 118.0]), (3000.0, [205.0, 198.0, 192.0]), (4500.0, [245.0, 245.0, 245.0])];
    let (h, w) = (elev.h, elev.w);
    let dry = |i: usize, j: usize| elev.at(i, j).max(0.0);
    let d = step * 1000.0;
    // np.gradient: central differences inside, one-sided at the edges
    let grad = |a: f64, b: f64, edge: bool| if edge { (b - a) / d } else { (b - a) / (2.0 * d) };
    let mut out = Vec::with_capacity(h * w * 3);
    for i in 0..h {
        for j in 0..w {
            let e = elev.at(i, j);
            let gxv = if w == 1 { 0.0 } else if j == 0 { grad(dry(i, 0), dry(i, 1), true) } else if j == w - 1 { grad(dry(i, w - 2), dry(i, w - 1), true) } else { grad(dry(i, j - 1), dry(i, j + 1), false) };
            let gyv = if h == 1 { 0.0 } else if i == 0 { grad(dry(0, j), dry(1, j), true) } else if i == h - 1 { grad(dry(h - 2, j), dry(h - 1, j), true) } else { grad(dry(i - 1, j), dry(i + 1, j), false) };
            let shade = (1.0 + 4.0 * (-gxv + gyv) / 2f64.sqrt()).clamp(0.75, 1.2);
            let sea = interp(e.min(0.0), &RAMP[..3]);
            let mut land_rgb: [f64; 3] = interp(e.max(1.0), &RAMP[3..]);
            for c in land_rgb.iter_mut() {
                *c *= shade;
            }
            if let Some(colour) = colours.get(&owner[i * w + j]) {
                let rgb: [f64; 3] = std::array::from_fn(|c| f64::from(u8::from_str_radix(&colour[1 + 2 * c..3 + 2 * c], 16).unwrap_or(128)));
                for c in 0..3 {
                    land_rgb[c] = land_rgb[c] * 0.8 + rgb[c] * 0.2;
                }
            }
            let t = ((land.at(i, j) - 0.35) / 0.3).clamp(0.0, 1.0);
            let lk = ((lake.at(i, j) - 0.35) / 0.3).clamp(0.0, 1.0);
            let lake_rgb = [150.0, 190.0, 225.0];
            for c in 0..3 {
                let v = sea[c] * (1.0 - t) + land_rgb[c] * t;
                let v = v * (1.0 - lk) + lake_rgb[c] * lk;
                out.push(v.clamp(0.0, 255.0) as u8);
            }
        }
    }
    out
}

pub(crate) fn encode_png(rgb: &[u8], w: usize, h: usize) -> Result<Vec<u8>, String> {
    let mut out = Vec::new();
    {
        let mut enc = png::Encoder::new(&mut out, w as u32, h as u32);
        enc.set_color(png::ColorType::Rgb);
        enc.set_depth(png::BitDepth::Eight);
        enc.set_compression(png::Compression::Fast);
        let mut writer = enc.write_header().map_err(|e| format!("cannot make the map's picture: {e}"))?;
        writer.write_image_data(rgb).map_err(|e| format!("cannot make the map's picture: {e}"))?;
    }
    Ok(out)
}

pub(crate) fn base64(data: &[u8]) -> String {
    const T: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut out = String::with_capacity(data.len().div_ceil(3) * 4);
    for c in data.chunks(3) {
        let n = (u32::from(c[0]) << 16) | (u32::from(*c.get(1).unwrap_or(&0)) << 8) | u32::from(*c.get(2).unwrap_or(&0));
        out.push(T[(n >> 18) as usize & 63] as char);
        out.push(T[(n >> 12) as usize & 63] as char);
        out.push(if c.len() > 1 { T[(n >> 6) as usize & 63] as char } else { '=' });
        out.push(if c.len() > 2 { T[n as usize & 63] as char } else { '=' });
    }
    out
}

// ── lines ──
type Seg = (P, P);

/// Lines where a picture-grid field crosses a level (marching squares).
fn contours(field: &Field, level: f64, step: f64, half: f64) -> Vec<Vec<P>> {
    let gx: Vec<f64> = (0..field.w).map(|k| -half + step * (k as f64 + 0.5)).collect();
    let gy: Vec<f64> = (0..field.h).map(|k| half - step * (k as f64 + 0.5)).collect();
    contours_on(field, level, &gx, &gy)
}

/// The same on any grid: the x of each column and the y of each row.
pub(crate) fn contours_on(field: &Field, level: f64, gx: &[f64], gy: &[f64]) -> Vec<Vec<P>> {
    let (h, w) = (field.h, field.w);
    let mut segs: Vec<Seg> = Vec::new();
    let cut = |p: f64, q: f64| if p != q { p / (p - q) } else { 0.5 };
    for i in 0..h - 1 {
        for j in 0..w - 1 {
            let (va, vb, vc, vd) = (field.at(i, j) - level, field.at(i, j + 1) - level, field.at(i + 1, j + 1) - level, field.at(i + 1, j) - level);
            let code = usize::from(va > 0.0) + 2 * usize::from(vb > 0.0) + 4 * usize::from(vc > 0.0) + 8 * usize::from(vd > 0.0);
            if code == 0 || code == 15 {
                continue;
            }
            let (x0, x1, y0, y1) = (gx[j], gx[j + 1], gy[i], gy[i + 1]);
            let top = (x0 + (x1 - x0) * cut(va, vb), y0);
            let right = (x1, y0 + (y1 - y0) * cut(vb, vc));
            let bottom = (x0 + (x1 - x0) * cut(vd, vc), y1);
            let left = (x0, y0 + (y1 - y0) * cut(va, vd));
            match code {
                1 => segs.push((left, top)),
                2 => segs.push((top, right)),
                3 => segs.push((left, right)),
                4 => segs.push((right, bottom)),
                5 => { segs.push((left, top)); segs.push((right, bottom)); }
                6 => segs.push((top, bottom)),
                7 => segs.push((left, bottom)),
                8 => segs.push((bottom, left)),
                9 => segs.push((bottom, top)),
                10 => { segs.push((top, right)); segs.push((bottom, left)); }
                11 => segs.push((bottom, right)),
                12 => segs.push((right, left)),
                13 => segs.push((right, top)),
                _ => segs.push((top, left)),
            }
        }
    }
    chain(&segs)
}

fn key(p: P) -> (i64, i64) {
    ((p.0 * 1000.0).round_ties_even() as i64, (p.1 * 1000.0).round_ties_even() as i64)
}

/// Join segments that share ends into lines.
fn chain(segs: &[Seg]) -> Vec<Vec<P>> {
    let mut ends: HashMap<(i64, i64), Vec<usize>> = HashMap::new();
    for (n, &(p, q)) in segs.iter().enumerate() {
        ends.entry(key(p)).or_default().push(n);
        ends.entry(key(q)).or_default().push(n);
    }
    let mut used = vec![false; segs.len()];
    let mut lines = Vec::new();
    for n in 0..segs.len() {
        if used[n] {
            continue;
        }
        used[n] = true;
        let mut line: std::collections::VecDeque<P> = [segs[n].0, segs[n].1].into();
        for forward in [true, false] {
            loop {
                let tip = if forward { *line.back().unwrap() } else { *line.front().unwrap() };
                let Some(&nxt) = ends.get(&key(tip)).and_then(|v| v.iter().find(|&&m| !used[m])) else { break };
                used[nxt] = true;
                let (p, q) = segs[nxt];
                let other = if key(p) == key(tip) { q } else { p };
                if forward { line.push_back(other) } else { line.push_front(other) }
            }
        }
        lines.push(line.into_iter().collect());
    }
    lines
}

fn paths(lines: &[Vec<P>], to_px: &impl Fn(f64, f64) -> P, style: &str, least: usize) -> String {
    let out: Vec<String> = lines.iter().filter(|l| l.len() >= least).map(|l| {
        format!("M{}", l.iter().map(|&(x, y)| { let (a, b) = to_px(x, y); format!("{a:.1},{b:.1}") }).collect::<Vec<_>>().join("L"))
    }).collect();
    if out.is_empty() { String::new() } else { format!("<path {style} d=\"{}\"/>", out.join(" ")) }
}

fn rivers(r: &Region, to_px: &impl Fn(f64, f64) -> P, half: f64, land: &Field) -> String {
    let rp = &r.river_pts;
    if rp.lat.is_empty() {
        return String::new();
    }
    let b = r.e.bundle;
    let water = b.u8s("raster_water");
    let (h, w) = (b.shape("raster_water")[0], b.shape("raster_water")[1]);
    let dry_raster: Vec<f64> = water.iter().map(|&x| if x == 0 { 1.0 } else { 0.0 }).collect();
    let _ = land;
    let xy: Vec<P> = (0..rp.lat.len()).map(|i| r.project(rp.lat[i], rp.lon[i])).collect();
    let ok: Vec<bool> = xy.iter().map(|p| p.0.abs() <= half * 1.05 && p.1.abs() <= half * 1.05).collect();
    let dry: Vec<bool> = (0..rp.lat.len()).map(|i| bilinear(&dry_raster, h, w, rp.lat[i], rp.lon[i]) >= 0.5).collect();
    let least = 40.0;
    let mut groups: BTreeMap<i64, Vec<Seg>> = BTreeMap::new();
    for k in 0..rp.start.len().saturating_sub(1) {
        let (a, z) = (rp.start[k], rp.start[k + 1]);
        for i in a..z.saturating_sub(1) {
            if !(ok[i] || ok[i + 1]) || !(dry[i] || dry[i + 1]) || rp.flow[i + 1] < least {
                continue;
            }
            let width = (3.2f64.min(0.5 + 0.9 * (rp.flow[i + 1].max(least) / least).log10()) * 10.0).round_ties_even() as i64;
            groups.entry(width).or_default().push((xy[i], xy[i + 1]));
        }
    }
    groups.iter().map(|(&width, segs)| paths(&chain(segs), to_px,
        &format!("fill=\"none\" stroke=\"#3a78b5\" stroke-width=\"{:.1}\" stroke-linecap=\"round\" stroke-linejoin=\"round\"", width as f64 / 10.0), 2))
        .collect::<Vec<_>>().join("\n")
}

/// Lines between realms (and between a realm and land no realm holds), drawn only over land.
fn borders(owner: &[i64], land: &Field, step: f64, half: f64, to_px: &impl Fn(f64, f64) -> P) -> String {
    if owner.iter().all(|&x| x < 0) {
        return String::new();
    }
    let (h, w) = (land.h, land.w);
    let mut segs: Vec<Seg> = Vec::new();
    for rid in owner.iter().copied().filter(|&x| x >= 0).collect::<BTreeSet<_>>() {
        let field = Field { h, w, v: owner.iter().map(|&o| if o == rid { 1.0 } else { 0.0 }).collect() };
        for line in contours(&field, 0.5, step, half) {
            segs.extend(line.windows(2).map(|p| (p[0], p[1])));
        }
    }
    let mut seen: BTreeSet<((i64, i64), (i64, i64))> = BTreeSet::new();
    let mut unique: Vec<Seg> = Vec::new();
    for (p, q) in segs {
        let (mx, my) = ((p.0 + q.0) / 2.0, (p.1 + q.1) / 2.0);
        let j = (((mx + half) / step).max(0.0) as usize).min(w - 1);
        let i = (((half - my) / step).max(0.0) as usize).min(h - 1);
        if land.at(i, j) <= 0.5 {
            continue;
        }
        let round2 = |a: P| ((a.0 * 100.0).round_ties_even() as i64, (a.1 * 100.0).round_ties_even() as i64);
        let (a, b) = (round2(p), round2(q));
        if seen.insert(if a <= b { (a, b) } else { (b, a) }) {
            unique.push((p, q));
        }
    }
    let lines = chain(&unique);
    format!("{}\n{}", paths(&lines, to_px, "fill=\"none\" stroke=\"#fff\" stroke-width=\"3.2\" stroke-opacity=\"0.8\"", 2),
        paths(&lines, to_px, "fill=\"none\" stroke=\"#5b2a6e\" stroke-width=\"1.4\" stroke-dasharray=\"5 3\"", 2))
}

fn roads(r: &Region, to_px: &impl Fn(f64, f64) -> P) -> String {
    let mut out = Vec::new();
    for x in &r.routes {
        let rows = x.ids("path");
        if rows.len() < 2 {
            continue;
        }
        let d = format!("M{}", rows.iter().map(|&row| {
            let (a, b) = r.project(r.lat_of(row as usize), r.lon_of(row as usize));
            let (px, py) = to_px(a, b);
            format!("{px:.1},{py:.1}")
        }).collect::<Vec<_>>().join("L"));
        let width = ((0.8 + 1.6 * x.f("flow").min(1.0)) * 10.0).round_ties_even() / 10.0;
        if x["sea"].as_bool() == Some(true) {
            out.push(format!("<path d=\"{d}\" fill=\"none\" stroke=\"#1d4f7a\" stroke-width=\"{width:.1}\" stroke-dasharray=\"2 4\" stroke-linecap=\"round\" opacity=\"0.8\"/>"));
        } else {
            out.push(format!("<path d=\"{d}\" fill=\"none\" stroke=\"#7a4b24\" stroke-width=\"{width:.1}\" stroke-dasharray=\"7 3\" opacity=\"0.75\"/>"));
        }
    }
    out.join("\n")
}

// ── places and labels ──
type Box4 = (f64, f64, f64, f64);

fn overlap(a: Box4, b: Box4) -> bool {
    a.0 < b.2 && b.0 < a.2 && a.1 < b.3 && b.1 < a.3
}

fn places(r: &Region, to_px: &impl Fn(f64, f64) -> P) -> String {
    let (mut marks, mut labels): (Vec<String>, Vec<String>) = (Vec::new(), Vec::new());
    let mut boxes: Vec<Box4> = Vec::new();
    let capitals: BTreeSet<i64> = r.realms.iter().map(|x| x.i("capital")).collect();
    let mut items: Vec<(&Value, bool)> = r.towns.iter().map(|t| (t, true)).chain(r.ruins.iter().map(|t| (t, false))).collect();
    let weight = |t: &Value| if t.ok("people") && t.f("people") != 0.0 { t.f("people") } else if t.ok("peak") { t.f("peak") } else { 0.0 };
    items.sort_by(|a, b| (!a.1).cmp(&!b.1).then(weight(b.0).total_cmp(&weight(a.0))).then(a.0.i("id").cmp(&b.0.i("id"))));
    let k = (400.0 / r.radius).sqrt().clamp(0.45, 1.0);
    let chief = r.chief.map(|c| r.towns[c].i("id"));
    let mut placed: Vec<(&Value, bool, f64, f64, f64, f64)> = Vec::new();
    for (t, alive) in items {
        let (x, y) = to_px(t.f("east_km"), t.f("north_km"));
        let (size, font);
        if alive {
            let people = t.f("people").max(100.0);
            size = k * (2.6 + 1.6 * (people / 100.0).log10());
            if capitals.contains(&t.i("id")) {
                marks.push(format!("<rect x=\"{:.1}\" y=\"{:.1}\" width=\"{:.1}\" height=\"{:.1}\" fill=\"#fff\" stroke=\"#222\" stroke-width=\"1.4\"/><circle cx=\"{x:.1}\" cy=\"{y:.1}\" r=\"{:.1}\" fill=\"#222\"/>",
                    x - size - 1.0, y - size - 1.0, 2.0 * size + 2.0, 2.0 * size + 2.0, size * 0.6));
            } else {
                marks.push(format!("<circle cx=\"{x:.1}\" cy=\"{y:.1}\" r=\"{size:.1}\" fill=\"#222\" stroke=\"#fff\" stroke-width=\"1\"/>"));
            }
            font = 9.5f64.max(k * (11.0 + 6.0f64.min(2.0 * (people / 100.0).log10())));
        } else {
            size = 3.5 * k;
            let sunk = t.ok("drowned") && !t.yes("rose");
            marks.push(format!("<path d=\"M{:.1},{:.1}l{:.1},{:.1}m0,{:.1}l{:.1},{:.1}\" stroke=\"{}\" stroke-width=\"1.6\"/>",
                x - size, y - size, 2.0 * size, 2.0 * size, -2.0 * size, -2.0 * size, 2.0 * size, if sunk { "#1d4f7a" } else { "#6b5b4b" }));
            font = 9.0f64.max(10.5 * k);
        }
        boxes.push((x - size, y - size, x + size, y + size));
        placed.push((t, alive, x, y, size, font));
    }
    for (t, alive, x, y, size, font) in placed {
        let named = r.town_name(t.i("id"));
        let text = named.as_str();
        let width = 0.56 * font * text.chars().count() as f64;
        let tries: [(f64, f64, &str); 6] = [(size + 3.0, font * 0.35, "start"), (-size - 3.0, font * 0.35, "end"), (0.0, -size - 3.0, "middle"),
            (0.0, size + font, "middle"), (size + 2.0, -size - 1.0, "start"), (size + 2.0, size + font - 2.0, "start")];
        for (dx, dy, anchor) in tries {
            let left = x + dx - if anchor == "end" { width } else if anchor == "middle" { width / 2.0 } else { 0.0 };
            let bx = (left, y + dy - font * 0.85, left + width, y + dy + font * 0.2);
            let inside = LEFT + 2.0 <= bx.0 && bx.2 <= LEFT + MAP - 2.0 && TOP + 2.0 <= bx.1 && bx.3 <= TOP + MAP - 2.0;
            if inside && !boxes.iter().any(|&b| overlap(bx, b)) {
                boxes.push(bx);
                let style = if !alive { "font-style=\"italic\" fill=\"#5a4a3a\"" } else { "fill=\"#1a1a1a\"" };
                let bold = if alive && chief == Some(t.i("id")) { " font-weight=\"bold\"" } else { "" };
                labels.push(format!("<text x=\"{:.1}\" y=\"{:.1}\" font-size=\"{font:.1}\" text-anchor=\"{anchor}\" {style}{bold} stroke=\"#fbf8f0\" stroke-width=\"3\" paint-order=\"stroke\">{}</text>",
                    x + dx, y + dy, esc(text)));
                break;
            }
        }
    }
    marks.extend(labels);
    marks.join("\n")
}

fn grid(half: f64, scale: f64, cx: f64, cy: f64) -> String {
    let step = [25.0, 50.0, 100.0, 200.0, 250.0, 500.0, 1000.0].into_iter().find(|s| half / s <= 6.0).unwrap_or(1000.0);
    let k = (half / step).floor() as i64;
    let mut out = String::new();
    for n in -k..=k {
        if n == 0 {
            continue;
        }
        let x = cx + n as f64 * step * scale;
        let y = cy - n as f64 * step * scale;
        out += &format!("M{x:.1},{TOP}V{}M{LEFT},{y:.1}H{}", TOP + MAP, LEFT + MAP);
    }
    let mut text = format!("<path d=\"{out}\" stroke=\"#5d4a36\" stroke-opacity=\"0.18\" stroke-width=\"0.7\"/>");
    text += &format!("<path d=\"M{:.1},{cy:.1}h12M{cx:.1},{:.1}v12\" stroke=\"#5d4a36\" stroke-width=\"1\"/>", cx - 6.0, cy - 6.0);
    let mut ticks = Vec::new();
    for n in -k..=k {
        let x = cx + n as f64 * step * scale;
        ticks.push(format!("<text x=\"{x:.1}\" y=\"{}\" font-size=\"10\" text-anchor=\"middle\" fill=\"#5d4a36\">{:+}</text>", TOP + MAP + 14.0, (n as f64 * step) as i64));
        let y = cy - n as f64 * step * scale;
        ticks.push(format!("<text x=\"{}\" y=\"{:.1}\" font-size=\"10\" text-anchor=\"end\" fill=\"#5d4a36\">{:+}</text>", LEFT - 4.0, y + 3.0, (n as f64 * step) as i64));
    }
    format!("{text}\n{}", ticks.join("\n"))
}

fn header(r: &Region) -> String {
    let sub = format!("A circle of {} km round {:.2}° {}, {:.2}° {}. Grid: km east and north of the centre; north is up.", count(r.radius),
        r.lat.abs(), if r.lat >= 0.0 { "N" } else { "S" }, r.lon.abs(), if r.lon >= 0.0 { "E" } else { "W" });
    format!("<text x=\"{LEFT}\" y=\"32\" font-size=\"22\" fill=\"#2b2118\">{}</text><text x=\"{LEFT}\" y=\"52\" font-size=\"12\" fill=\"#5d4a36\">{}</text>",
        esc(&format!("{}, year {}", r.title(), r.year)), esc(&sub))
}

fn legend(r: &Region, realms: &[i64], colours: &BTreeMap<i64, String>, scale: f64) -> String {
    let y0 = TOP + MAP + 30.0;
    let mut out: Vec<String> = Vec::new();
    let km = [10.0, 20.0, 25.0, 50.0, 100.0, 200.0, 250.0, 500.0, 1000.0].into_iter().find(|s| s * scale >= 90.0).unwrap_or(1000.0);
    let px = km * scale;
    out.push(format!("<path d=\"M{LEFT},{y0}h{px:.1}\" stroke=\"#2b2118\" stroke-width=\"3\"/><path d=\"M{LEFT},{}v8M{:.1},{}v8\" stroke=\"#2b2118\" stroke-width=\"1.2\"/><text x=\"{LEFT}\" y=\"{}\" font-size=\"11\" fill=\"#2b2118\">{km} km</text>",
        y0 - 4.0, LEFT + px, y0 - 4.0, y0 + 16.0));
    let x = LEFT + 160.0;
    let sym: [(&str, &str); 8] = [("circle", "town"), ("capital", "capital"), ("ruin", "ruin"), ("road", "road"), ("sea", "sea route"), ("border", "border"), ("river", "river"), ("volcano", "volcano")];
    for (k, (shape, label)) in sym.iter().enumerate() {
        let (col, row) = (k % 4, k / 4);
        let (sx, sy) = (x + col as f64 * 150.0, y0 - 4.0 + row as f64 * 22.0);
        let (cxp, xm, ym) = (sx + 6.0, sx, sy - 5.5);
        let svg = match *shape {
            "circle" => format!("<circle cx=\"{cxp}\" cy=\"{sy}\" r=\"4\" fill=\"#222\"/>"),
            "capital" => format!("<rect x=\"{xm}\" y=\"{ym}\" width=\"11\" height=\"11\" fill=\"#fff\" stroke=\"#222\" stroke-width=\"1.4\"/><circle cx=\"{cxp}\" cy=\"{sy}\" r=\"2.6\" fill=\"#222\"/>"),
            "ruin" => format!("<path d=\"M{xm},{ym}l7,7m0,-7l-7,7\" stroke=\"#6b5b4b\" stroke-width=\"1.6\"/>"),
            "road" => format!("<path d=\"M{xm},{sy}h18\" stroke=\"#7a4b24\" stroke-width=\"1.6\" stroke-dasharray=\"7 3\"/>"),
            "sea" => format!("<path d=\"M{xm},{sy}h18\" stroke=\"#1d4f7a\" stroke-width=\"1.6\" stroke-dasharray=\"2 4\"/>"),
            "border" => format!("<path d=\"M{xm},{sy}h18\" stroke=\"#5b2a6e\" stroke-width=\"1.4\" stroke-dasharray=\"5 3\"/>"),
            "river" => format!("<path d=\"M{xm},{sy}h18\" stroke=\"#3a78b5\" stroke-width=\"2\"/>"),
            _ => format!("<path d=\"M{cxp},{ym}l6,11h-12z\" fill=\"#8e2c1a\"/>"),
        };
        out.push(format!("{svg}<text x=\"{}\" y=\"{}\" font-size=\"11\" fill=\"#2b2118\">{label}</text>", sx + 26.0, sy + 4.0));
    }
    let y = y0 + 52.0;
    for (k, rid) in realms.iter().take(8).enumerate() {
        let (col, row) = (k % 2, k / 2);
        let (sx, sy) = (LEFT + col as f64 * 460.0, y + row as f64 * 20.0);
        let c = colours.get(rid).map_or("#888", String::as_str);
        out.push(format!("<rect x=\"{sx}\" y=\"{}\" width=\"14\" height=\"12\" fill=\"{c}\" fill-opacity=\"0.45\" stroke=\"{c}\"/><text x=\"{}\" y=\"{sy}\" font-size=\"12\" fill=\"#2b2118\">{}</text>",
            sy - 10.0, sx + 20.0, esc(&r.realm_name(*rid, false))));
    }
    if realms.len() > 8 {
        out.push(format!("<text x=\"{LEFT}\" y=\"{}\" font-size=\"11\" fill=\"#5d4a36\">and {} more realms beyond the circle</text>", y + 80.0, realms.len() - 8));
    }
    out.join("\n")
}
