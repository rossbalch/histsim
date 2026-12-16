//! The painted region map: a window of the world, in an ISO A-series paper ratio, drawn as a picture. Steps 1 and 2 of
//! `docs/region-map-plan.md`: the ground, the sea with its banded rims, the land's wash and hill shade, the coast, and the
//! furniture of a map (frame, title, scale, compass). Rivers, roads, symbols, places and names are the later steps.
//!
//! The window is centred on a point and measured in km across; the projection is azimuthal equidistant about the centre (north
//! up there), as in the region export. The bundle's raster is about 20 km a pixel, so what is finer is made from noise on the
//! real elevation and coast, and the noise is a function of place on the globe, not of the window: the same hills and coves
//! come again in any window that holds them. A picture only. The same window and year give the same file.

use rayon::prelude::*;

use crate::engine::Engine;
use crate::frames::Frame;
use crate::region_map::REALM_COLOURS;
use crate::maths::EARTH_KM;
use crate::region_map::{base64, contours_on, encode_png, inverse, Field, P};

/// The paper, in drawing units, long side first.
const LONG: f64 = 2000.0;
const MARGIN: f64 = 46.0;
/// Drawing units to a picture cell.
const CELL: f64 = 2.0;
const FONT: &str = "Georgia, 'Times New Roman', serif";
const INK: &str = "#3b2c1d";

/// The ISO ratio, 1 : sqrt 2.
pub const RATIO: f64 = std::f64::consts::SQRT_2;

fn hash3(x: i64, y: i64, z: i64) -> f64 {
    let mut h = (x as u64).wrapping_mul(0x9E37_79B9_7F4A_7C15) ^ (y as u64).wrapping_mul(0xC2B2_AE3D_27D4_EB4F) ^ (z as u64).wrapping_mul(0x1656_67B1_9E37_79F9);
    h ^= h >> 32;
    h = h.wrapping_mul(0xD6E8_FEB8_6659_FD93);
    h ^= h >> 32;
    (h & 0xFFFF_FFFF) as f64 / 4_294_967_295.0
}

/// Smooth value noise in 0..1 at a point of 3-space.
fn vnoise(p: [f64; 3]) -> f64 {
    let (fx, fy, fz) = (p[0].floor(), p[1].floor(), p[2].floor());
    let (tx, ty, tz) = (p[0] - fx, p[1] - fy, p[2] - fz);
    let s = |t: f64| t * t * (3.0 - 2.0 * t);
    let (sx, sy, sz) = (s(tx), s(ty), s(tz));
    let (ix, iy, iz) = (fx as i64, fy as i64, fz as i64);
    let mut out = 0.0;
    for dz in 0..2 {
        for dy in 0..2 {
            for dx in 0..2 {
                let w = (if dx == 1 { sx } else { 1.0 - sx }) * (if dy == 1 { sy } else { 1.0 - sy }) * (if dz == 1 { sz } else { 1.0 - sz });
                out += w * hash3(ix + dx, iy + dy, iz + dz);
            }
        }
    }
    out
}

/// Fractal noise of a unit vector: the first wavelength in km, then halving, `octaves` of them; 0..1.
fn fbm(u: [f64; 3], km: f64, octaves: usize) -> f64 {
    let (mut sum, mut amp, mut total, mut f) = (0.0, 1.0, 0.0, EARTH_KM / km);
    for o in 0..octaves {
        let off = 17.0 * o as f64;
        sum += amp * vnoise([u[0] * f + off, u[1] * f - off, u[2] * f + 2.0 * off]);
        total += amp;
        amp *= 0.5;
        f *= 2.0;
    }
    sum / total
}

fn unit(lat: f64, lon: f64) -> [f64; 3] {
    let (la, lo) = (lat.to_radians(), lon.to_radians());
    [la.cos() * lo.cos(), la.cos() * lo.sin(), la.sin()]
}

fn mix(a: [f64; 3], b: [f64; 3], t: f64) -> [f64; 3] {
    let t = t.clamp(0.0, 1.0);
    std::array::from_fn(|c| a[c] + (b[c] - a[c]) * t)
}

fn hex(c: &str) -> [f64; 3] {
    std::array::from_fn(|k| f64::from(u8::from_str_radix(&c[1 + 2 * k..3 + 2 * k], 16).unwrap_or(128)))
}

/// A raster of a per-cell number of the world (the cell each raster pixel falls in).
fn raster_of(cell_of: &[i32], row_of: &[i32], v: &[f64]) -> Vec<f64> {
    cell_of.par_iter().map(|&c| { let r = row_of[c as usize]; if r >= 0 { v[r as usize] } else { 0.0 } }).collect()
}

/// A raster blurred by boxes of `radius` pixels, twice over, wrapping round the world sideways: the world's climate is made
/// per cell, and its cells show as blocks until it is smoothed.
fn blur(v: &mut Vec<f64>, h: usize, w: usize, radius: usize) {
    for _ in 0..2 {
        let src = v.clone();
        let rows: Vec<Vec<f64>> = (0..h)
            .into_par_iter()
            .map(|i| {
                let row = &src[i * w..(i + 1) * w];
                (0..w)
                    .map(|j| (0..=2 * radius).map(|d| row[(j + w + d - radius) % w]).sum::<f64>() / (2 * radius + 1) as f64)
                    .collect()
            })
            .collect();
        for (i, row) in rows.into_iter().enumerate() {
            v[i * w..(i + 1) * w].copy_from_slice(&row);
        }
        let src = v.clone();
        let cols: Vec<Vec<f64>> = (0..w)
            .into_par_iter()
            .map(|j| {
                (0..h)
                    .map(|i| (0..=2 * radius).map(|d| src[(i + d).saturating_sub(radius).min(h - 1) * w + j]).sum::<f64>() / (2 * radius + 1) as f64)
                    .collect()
            })
            .collect();
        for (j, col) in cols.into_iter().enumerate() {
            for (i, x) in col.into_iter().enumerate() {
                v[i * w + j] = x;
            }
        }
    }
}

/// Distance in picture cells from the land, to each sea cell (0 on land): a two-pass chamfer.
fn sea_distance(land: &Field) -> Field {
    let (h, w) = (land.h, land.w);
    let big = 1e9;
    let mut d: Vec<f64> = land.v.iter().map(|&l| if l > 0.5 { 0.0 } else { big }).collect();
    let (a, b) = (1.0, std::f64::consts::SQRT_2);
    for i in 0..h {
        for j in 0..w {
            let mut m = d[i * w + j];
            if j > 0 { m = m.min(d[i * w + j - 1] + a); }
            if i > 0 {
                m = m.min(d[(i - 1) * w + j] + a);
                if j > 0 { m = m.min(d[(i - 1) * w + j - 1] + b); }
                if j + 1 < w { m = m.min(d[(i - 1) * w + j + 1] + b); }
            }
            d[i * w + j] = m;
        }
    }
    for i in (0..h).rev() {
        for j in (0..w).rev() {
            let mut m = d[i * w + j];
            if j + 1 < w { m = m.min(d[i * w + j + 1] + a); }
            if i + 1 < h {
                m = m.min(d[(i + 1) * w + j] + a);
                if j + 1 < w { m = m.min(d[(i + 1) * w + j + 1] + b); }
                if j > 0 { m = m.min(d[(i + 1) * w + j - 1] + b); }
            }
            d[i * w + j] = m;
        }
    }
    Field { h, w, v: d.into_iter().map(|x| if x > 1e8 { 9999.0 } else { x }).collect() }
}

/// A bicubic (Catmull-Rom) sample of an equirectangular raster (row 0 north, column 0 at 180 W): its slope has no seams at the
/// pixels' edges, which a hill shade of a plain bilinear sample shows as a grid.
fn bilinear(raster: &[f64], h: usize, w: usize, lat: f64, lon: f64) -> f64 {
    let fy = ((90.0 - lat) / 180.0 * h as f64 - 0.5).clamp(0.0, h as f64 - 1.0);
    let fx = (lon + 180.0) / 360.0 * w as f64 - 0.5;
    let (y0, x0) = (fy.floor(), fx.floor());
    let (ty, tx) = (fy - y0, fx - x0);
    let weights = |t: f64| [(-t * t * t + 2.0 * t * t - t) / 2.0, (3.0 * t * t * t - 5.0 * t * t + 2.0) / 2.0, (-3.0 * t * t * t + 4.0 * t * t + t) / 2.0, (t * t * t - t * t) / 2.0];
    let (wx, wy) = (weights(tx), weights(ty));
    let mut out = 0.0;
    for (dy, wyk) in wy.iter().enumerate() {
        let y = (y0 as i64 + dy as i64 - 1).clamp(0, h as i64 - 1) as usize;
        let mut row = 0.0;
        for (dx, wxk) in wx.iter().enumerate() {
            let x = (x0 as i64 + dx as i64 - 1).rem_euclid(w as i64) as usize;
            row += wxk * raster[y * w + x];
        }
        out += wyk * row;
    }
    out
}

fn smooth(t: f64) -> f64 {
    let t = t.clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}

/// The colour of dry ground from rain (mm a year), temperature (C) and height (m).
fn ground(rain: f64, temp: f64, elev: f64, wet_noise: f64) -> [f64; 3] {
    let desert = hex("#dcc58f");
    let steppe = hex("#cdc482");
    let meadow = hex("#aebf6f");
    let green = hex("#8aa95b");
    let deep = hex("#6f9553");
    let rain = rain * (0.8 + 0.4 * wet_noise);
    let mut c = if rain < 120.0 {
        desert
    } else if rain < 350.0 {
        mix(desert, steppe, (rain - 120.0) / 230.0)
    } else if rain < 700.0 {
        mix(steppe, meadow, (rain - 350.0) / 350.0)
    } else if rain < 1300.0 {
        mix(meadow, green, (rain - 700.0) / 600.0)
    } else {
        mix(green, deep, ((rain - 1300.0) / 1200.0).min(1.0))
    };
    c = mix(c, hex("#cfd3bd"), smooth((2.0 - temp) / 8.0));
    c = mix(c, hex("#eef0ea"), smooth((-8.0 - temp) / 8.0));
    c = mix(c, hex("#a8977a"), smooth((elev - 1100.0) / 1700.0));
    mix(c, hex("#f1f1ee"), smooth((elev - 3600.0) / 1200.0))
}

/// What the picture knows of one of its cells.
struct Sample {
    elev: f64,
    land: f64,
    lake: f64,
    temp: f64,
    rain: f64,
    wet: f64,
    /// waterlogging, 0 to 1
    marsh: f64,
    /// how much of the woods have been felled, 0 to 1
    cleared: f64,
    /// the realm that holds the ground (-1 none)
    owner: i64,
}

pub struct Window {
    pub lat: f64,
    pub lon: f64,
    pub width_km: f64,
    pub portrait: bool,
    pub year: i64,
}

/// Draw the region map of a window.
pub fn draw(e: &Engine, frame: Option<&Frame>, win: &Window) -> Result<String, String> {
    if !(win.width_km >= 20.0 && win.width_km <= 12000.0) || !win.lat.is_finite() || !win.lon.is_finite() || win.lat.abs() > 90.0 {
        return Err("the window must be 20 to 12,000 km across, on the globe".into());
    }
    let (pw, ph) = if win.portrait { (LONG / RATIO, LONG) } else { (LONG, LONG / RATIO) };
    let (mw, mh) = (pw - 2.0 * MARGIN, ph - 2.0 * MARGIN);
    let km_unit = win.width_km / mw;
    let (gw, gh) = ((mw / CELL) as usize, (mh / CELL) as usize);
    let km_cell = km_unit * CELL;
    let b = e.bundle;
    let (eh, ew) = (b.shape("raster_elevation_m")[0], b.shape("raster_elevation_m")[1]);
    let cell_of = b.i32s("raster_cell");
    let elev_r: Vec<f64> = b.floats("raster_elevation_m").iter().map(|&x| f64::from(x)).collect();
    let water = b.u8s("raster_water");
    let land_r: Vec<f64> = water.iter().map(|&x| if x == 0 { 1.0 } else { 0.0 }).collect();
    let lake_r: Vec<f64> = water.iter().map(|&x| if x == 2 { 1.0 } else { 0.0 }).collect();
    let w = &e.world;
    // the world's rows are the land cells: the row of each simulation cell, -1 under the sea
    let mut row_of = vec![-1i32; cell_of.iter().copied().max().unwrap_or(0) as usize + 1];
    for (row, &cell) in w.cells.iter().enumerate() {
        if let Some(slot) = row_of.get_mut(cell as usize) {
            *slot = row as i32;
        }
    }
    let mut elev_r = elev_r;
    blur(&mut elev_r, eh, ew, 2);
    let mut marsh_r = raster_of(&cell_of, &row_of, &w.wetland);
    blur(&mut marsh_r, eh, ew, 3);
    let mut cleared_r = match frame.and_then(|f| f.cleared.as_ref()) {
        Some(c) if c.len() == w.size => raster_of(&cell_of, &row_of, &c.iter().map(|&b| f64::from(b) / 255.0).collect::<Vec<f64>>()),
        _ => vec![0.0; eh * ew],
    };
    blur(&mut cleared_r, eh, ew, 3);
    let (mut temp_r, mut rain_r, mut relief_r) = (raster_of(&cell_of, &row_of, &w.temp_year), raster_of(&cell_of, &row_of, &w.rain_year), raster_of(&cell_of, &row_of, &w.relief_m));
    // (sea pixels hold nothing: let the land's numbers spread a little before blurring so the shore is not pulled to zero)
    for v in [&mut temp_r, &mut rain_r, &mut relief_r] {
        blur(v, eh, ew, 3);
    }
    let sea_mean = |v: &[f64]| -> f64 { let (mut s, mut n) = (0.0, 0.0); for (x, &l) in v.iter().zip(&land_r) { if l > 0.5 { s += x; n += 1.0; } } if n > 0.0 { s / n } else { 0.0 } };
    let _ = sea_mean(&temp_r);
    // where each cell of the picture lies, and what the raster says there, with the finer land made of noise
    let row_owner: Option<&Vec<i16>> = frame.and_then(|f| f.realms.as_ref()).filter(|_| e.realms.enabled).map(|x| &x.0);
    let mut samples: Vec<Sample> = (0..gw * gh)
        .into_par_iter()
        .map(|k| {
            let (j, i) = (k % gw, k / gw);
            let (x, y) = (((j as f64 + 0.5) * CELL - mw / 2.0) * km_unit, (mh / 2.0 - (i as f64 + 0.5) * CELL) * km_unit);
            let (la, lo) = inverse(win.lat, win.lon, x, y);
            let u = unit(la, lo);
            // the climate is read through a wobble, so that the world's cells do not show
            let (wla, wlo) = (la + (fbm(u, 300.0, 3) - 0.5) * 1.6, lo + (fbm([u[1], u[2], u[0]], 300.0, 3) - 0.5) * 1.6 / la.to_radians().cos().max(0.2));
            let mut elev = bilinear(&elev_r, eh, ew, la, lo);
            let mut land = bilinear(&land_r, eh, ew, la, lo);
            let lake = bilinear(&lake_r, eh, ew, la, lo);
            let relief = bilinear(&relief_r, eh, ew, la, lo);
            // a ragged coast: the land's edge moves with noise as fine as the picture can show
            let coast = (fbm(u, 90.0, 3) - 0.5) * 0.9 + (fbm(u, 14.0, 3) - 0.5) * 0.7 * (1.0 - smooth((km_cell - 4.0) / 12.0));
            land = (land + coast * 0.45 * (1.0 - (land - 0.5).abs() * 1.2).max(0.0)).clamp(0.0, 1.0);
            // hills: rolling noise everywhere, ridged noise (sharp crests) where the land is high or rough
            let hills = (fbm(u, 160.0, 5) - 0.5) * 2.0;
            let ridge = 1.0 - (2.0 * fbm(u, 90.0, 5) - 1.0).abs();
            let rough = (relief * 0.9 + 70.0).min(1500.0);
            let high = smooth((elev - 300.0) / 900.0).max(smooth((relief - 150.0) / 500.0));
            if elev > -50.0 && land > 0.35 {
                elev = (elev + hills * rough * (1.0 - 0.5 * high) + ridge * rough * 1.1 * high).max(1.0);
            }
            // the realm of the land row under the picture cell, the lookup wobbled so that a border is not a staircase of the world's cells
            let owner = row_owner.map_or(-1, |ro| {
                let (ola, olo) = (la + (fbm(u, 28.0, 3) - 0.5) * 0.5, lo + (fbm([u[2], u[0], u[1]], 28.0, 3) - 0.5) * 0.5 / la.to_radians().cos().max(0.2));
                let fy = (((90.0 - ola) / 180.0 * eh as f64).floor().max(0.0) as usize).min(eh - 1);
                let fx = (((olo + 180.0) / 360.0 * ew as f64).floor() as i64).rem_euclid(ew as i64) as usize;
                let cell = cell_of[fy * ew + fx];
                match row_of.get(cell.max(0) as usize) { Some(&row) if row >= 0 => i64::from(ro[row as usize]), _ => -1 }
            });
            Sample { elev, land, lake, temp: bilinear(&temp_r, eh, ew, wla, wlo), rain: bilinear(&rain_r, eh, ew, wla, wlo), wet: fbm(u, 60.0, 2), marsh: bilinear(&marsh_r, eh, ew, wla, wlo).clamp(0.0, 1.0), cleared: bilinear(&cleared_r, eh, ew, wla, wlo).clamp(0.0, 1.0), owner }
        })
        .collect();
    // land the raster calls sea (a ragged coast) takes the realm of the nearest land beside it; then speckle is smoothed away
    if row_owner.is_some() {
        for _ in 0..10 {
            let held: Vec<i64> = samples.iter().map(|s| s.owner).collect();
            for i in 0..gh {
                for j in 0..gw {
                    let k = i * gw + j;
                    if samples[k].land > 0.5 && held[k] < 0 {
                        for (di, dj) in [(0i64, 1i64), (0, -1), (1, 0), (-1, 0)] {
                            let (ii, jj) = (i as i64 + di, j as i64 + dj);
                            if ii >= 0 && jj >= 0 && (ii as usize) < gh && (jj as usize) < gw && held[ii as usize * gw + jj as usize] >= 0 {
                                samples[k].owner = held[ii as usize * gw + jj as usize];
                                break;
                            }
                        }
                    }
                }
            }
        }
        let held: Vec<i64> = samples.iter().map(|s| s.owner).collect();
        for i in 1..gh.saturating_sub(1) {
            for j in 1..gw.saturating_sub(1) {
                let mut count: std::collections::BTreeMap<i64, usize> = std::collections::BTreeMap::new();
                for di in 0..3 { for dj in 0..3 { *count.entry(held[(i + di - 1) * gw + j + dj - 1]).or_default() += 1; } }
                if let Some((&o, &n)) = count.iter().max_by_key(|(&o, &n)| (n, std::cmp::Reverse(o))) {
                    if n >= 5 && samples[i * gw + j].land > 0.5 { samples[i * gw + j].owner = o; }
                }
            }
        }
    }
    let present: Vec<i64> = {
        let mut count: std::collections::BTreeMap<i64, usize> = std::collections::BTreeMap::new();
        for c in samples.iter().filter(|c| c.land > 0.5 && c.owner >= 0) { *count.entry(c.owner).or_default() += 1; }
        count.into_iter().filter(|&(_, n)| n >= 40).map(|(o, _)| o).collect()
    };
    let colour_of: std::collections::BTreeMap<i64, [f64; 3]> = present.iter().enumerate().map(|(k, &o)| (o, hex(REALM_COLOURS[k % REALM_COLOURS.len()]))).collect();
    let realm_names: std::collections::BTreeMap<i64, String> = frame.and_then(|f| f.standing.as_ref())
        .map(|(rs, _)| rs.iter().filter_map(|x| Some((x["id"].as_i64()?, x["name"].as_str()?.to_string()))).collect()).unwrap_or_default();
    let land_f = Field { h: gh, w: gw, v: samples.iter().map(|s| s.land).collect() };
    let dist = sea_distance(&land_f);
    // the picture: sea from shallow to deep, land from its climate, lit from the north-west
    let dry = |i: usize, j: usize| samples[i.min(gh - 1) * gw + j.min(gw - 1)].elev.max(0.0);
    let mut rgb: Vec<u8> = Vec::with_capacity(gw * gh * 3);
    for i in 0..gh {
        for j in 0..gw {
            let s = &samples[i * gw + j];
            let (gx, gy) = ((dry(i, j + 1) - dry(i, j.saturating_sub(1))) / (2.0 * km_cell * 1000.0), (dry(i + 1, j) - dry(i.saturating_sub(1), j)) / (2.0 * km_cell * 1000.0));
            let lit = (1.0 + 16.0 * (-gx + gy) / std::f64::consts::SQRT_2).clamp(0.62, 1.3);
            let mut land_c = ground(s.rain, s.temp, s.elev, s.wet);
            if s.elev < 400.0 {
                land_c = mix(land_c, hex("#7f9c78"), smooth((s.marsh - 0.3) / 0.4) * 0.5);
            }
            if let Some(tint) = colour_of.get(&s.owner) {
                land_c = mix(land_c, *tint, 0.16);
            }
            for c in land_c.iter_mut() {
                *c *= lit;
            }
            let depth = (dist.at(i, j) * km_cell / 320.0).min(1.0).max((-s.elev / 4500.0).clamp(0.0, 1.0));
            let sea_c = mix(mix(hex("#8fc3c4"), hex("#4f8fa8"), (depth * 3.0).min(1.0)), hex("#1f3f5c"), smooth((depth - 0.3) / 0.7));
            let t = smooth((s.land - 0.4) / 0.2);
            let mut c = mix(sea_c, land_c, t);
            c = mix(c, hex("#7fb2cc"), (smooth((s.lake - 0.4) / 0.2) * t).clamp(0.0, 1.0));
            rgb.extend(c.iter().map(|v| v.clamp(0.0, 255.0) as u8));
        }
    }
    let png = encode_png(&rgb, gw, gh)?;
    // vector lines over it: the coast, and the rims of the sea
    let gx: Vec<f64> = (0..gw).map(|k| MARGIN + (k as f64 + 0.5) * CELL).collect();
    let gy: Vec<f64> = (0..gh).map(|k| MARGIN + (k as f64 + 0.5) * CELL).collect();
    let path_of = |lines: &[Vec<P>], least: usize| -> String {
        let out: Vec<String> = lines
            .iter()
            .filter(|l| l.len() >= least)
            .map(|l| format!("M{}", l.iter().map(|&(x, y)| format!("{x:.1},{y:.1}")).collect::<Vec<_>>().join("L")))
            .collect();
        out.join("")
    };
    let coast = contours_on(&land_f, 0.5, &gx, &gy);
    let mut svg = vec![
        format!("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 {pw:.1} {ph:.1}\" font-family=\"{FONT}\">"),
        format!("<title>Region map, year {}</title>", win.year),
        format!("<rect width=\"{pw:.1}\" height=\"{ph:.1}\" fill=\"#e9d9ae\"/>"),
        format!("<defs><clipPath id=\"sheet\"><rect x=\"{MARGIN}\" y=\"{MARGIN}\" width=\"{mw:.1}\" height=\"{mh:.1}\"/></clipPath></defs>"),
        "<g class=\"l-ground\" clip-path=\"url(#sheet)\">".to_string(),
        format!("<image x=\"{MARGIN}\" y=\"{MARGIN}\" width=\"{mw:.1}\" height=\"{mh:.1}\" preserveAspectRatio=\"none\" href=\"data:image/png;base64,{}\"/>", base64(&png)),
        "</g>".to_string(),
        "<g class=\"l-sea\" clip-path=\"url(#sheet)\" fill=\"none\" stroke-linejoin=\"round\" stroke-linecap=\"round\">".to_string(),
    ];
    // the rims of the sea: pale lines at 14, 30 and 52 drawing units from the shore, under a soft broad band
    for (k, (units, width, opacity)) in [(14.0, 1.6, 0.6), (30.0, 1.3, 0.42), (52.0, 1.1, 0.3)].into_iter().enumerate() {
        let level = units / CELL;
        let lines = contours_on(&dist, level, &gx, &gy);
        let d = path_of(&lines, 4);
        if d.is_empty() {
            continue;
        }
        if k == 0 {
            svg.push(format!("<path d=\"{d}\" stroke=\"#d8f0ee\" stroke-width=\"{}\" opacity=\"0.14\"/>", units * 1.1));
        }
        svg.push(format!("<path d=\"{d}\" stroke=\"#e2f4f1\" stroke-width=\"{width}\" opacity=\"{opacity}\"/>"));
    }
    svg.push("</g>".to_string());
    let shore = path_of(&coast, 3);
    svg.push(format!("<g class=\"l-coast\" clip-path=\"url(#sheet)\" fill=\"none\" stroke-linejoin=\"round\" stroke-linecap=\"round\"><path d=\"{shore}\" stroke=\"#f3ead0\" stroke-width=\"5\" opacity=\"0.35\"/><path d=\"{shore}\" stroke=\"{INK}\" stroke-width=\"1.5\"/></g>"));
    // lakes: a shore in ink over a pale inner band
    let lake_f = Field { h: gh, w: gw, v: samples.iter().map(|c| if c.land > 0.5 { c.lake } else { 0.0 }).collect() };
    let lake_lines = contours_on(&lake_f, 0.5, &gx, &gy);
    let lakes = path_of(&lake_lines, 4);
    if !lakes.is_empty() {
        svg.push(format!("<g class=\"l-lakes\" clip-path=\"url(#sheet)\" fill=\"none\" stroke-linejoin=\"round\"><path d=\"{lakes}\" stroke=\"#e6f3f2\" stroke-width=\"4\" opacity=\"0.4\"/><path d=\"{lakes}\" stroke=\"{INK}\" stroke-width=\"1.1\"/></g>"));
    }
    // what the history put on it: rivers and roads under the coast's ink, places over everything
    let map = Mapping { lat: win.lat, lon: win.lon, km_unit, cx: MARGIN + mw / 2.0, cy: MARGIN + mh / 2.0 };
    let clear_of: Vec<P> = frame.map(|f| f.towns.iter().map(|t| map.at(w.lat[t.row], w.lon[t.row])).collect()).unwrap_or_default();
    svg.push(farmland(&samples, (gw, gh), &clear_of));
    svg.push(borders(&samples, &land_f, (gw, gh), &present, &colour_of, (&gx, &gy)));
    svg.push(rivers(e, &map, win, &land_f, (gw, gh)));
    let vents: Vec<P> = frame.map(|f| vent_points(e, f, &map, (pw, ph))).unwrap_or_default();
    svg.push(symbols(&samples, &dist, (gw, gh), &clear_of, &vents, km_unit));
    let mut title = String::from("Region map");
    if let Some(f) = frame {
        svg.push(lake_labels(e, f, &lake_f, (gw, gh), (&water, &cell_of, &row_of, (eh, ew)), (win, km_unit, mw, mh)));
        svg.push(realm_labels(&samples, (gw, gh), &present, &realm_names));
        svg.push(roads(e, f, &map));
        svg.push(ruins(e, f, &map, (pw, ph), win));
        svg.push(mines(f, e, &map, (pw, ph), win));
        svg.push(volcanoes(&vents, km_unit));
        svg.push(places(e, f, &map, (pw, ph), &colour_of));
        let big = f.towns.iter().filter(|t| t.name.as_deref().is_some_and(|n| !n.is_empty())).filter(|t| { let p = map.at(w.lat[t.row], w.lon[t.row]); p.0 > MARGIN && p.0 < pw - MARGIN && p.1 > MARGIN && p.1 < ph - MARGIN }).max_by(|a, b| a.size.total_cmp(&b.size));
        if let Some(t) = big {
            title = format!("The country round {}", t.name.as_deref().unwrap_or(""));
        }
        svg.push(legend(&present, &colour_of, &realm_names, (pw, ph), f, win));
    }
    svg.push(furniture(win, pw, ph, mw, mh, &title));
    svg.push("</svg>".to_string());
    Ok(svg.join("\n"))
}

/// The map's projection, forward: azimuthal equidistant about the window's centre.
struct Mapping {
    lat: f64,
    lon: f64,
    km_unit: f64,
    cx: f64,
    cy: f64,
}

impl Mapping {
    /// Drawing units of a place's latitude and longitude (degrees).
    fn at(&self, lat: f64, lon: f64) -> P {
        let (p0, p) = (self.lat.to_radians(), lat.to_radians());
        let dl = (lon - self.lon).to_radians();
        let cosc = (p0.sin() * p.sin() + p0.cos() * p.cos() * dl.cos()).clamp(-1.0, 1.0);
        let c = cosc.acos();
        let k = if c < 1e-9 { 1.0 } else { c / c.sin() };
        let (x, y) = (EARTH_KM * k * p.cos() * dl.sin(), EARTH_KM * k * (p0.cos() * p.sin() - p0.sin() * p.cos() * dl.cos()));
        (self.cx + x / self.km_unit, self.cy - y / self.km_unit)
    }
}

/// Two rounds of Chaikin corner cutting on an open line.
fn chaikin(line: &[P], rounds: usize) -> Vec<P> {
    let mut v = line.to_vec();
    for _ in 0..rounds {
        if v.len() < 3 {
            break;
        }
        let mut out = vec![v[0]];
        for pair in v.windows(2) {
            out.push((0.75 * pair[0].0 + 0.25 * pair[1].0, 0.75 * pair[0].1 + 0.25 * pair[1].1));
            out.push((0.25 * pair[0].0 + 0.75 * pair[1].0, 0.25 * pair[0].1 + 0.75 * pair[1].1));
        }
        out.push(*v.last().unwrap());
        v = out;
    }
    v
}

/// A line made to wander a little: each point moved across the line by noise of its place, the line then smoothed.
fn wander(line: &[P], amp: f64, seed: f64) -> Vec<P> {
    let n = line.len();
    let moved: Vec<P> = (0..n)
        .map(|i| {
            let (a, b) = (line[i.saturating_sub(1)], line[(i + 1).min(n - 1)]);
            let (dx, dy) = (b.0 - a.0, b.1 - a.1);
            let len = dx.hypot(dy).max(1e-9);
            let u = vnoise([line[i].0 * 0.011 + seed, line[i].1 * 0.011 - seed, seed * 0.5]) - 0.5;
            let off = u * 2.0 * amp * if i == 0 || i + 1 == n { 0.0 } else { 1.0 };
            (line[i].0 - dy / len * off, line[i].1 + dx / len * off)
        })
        .collect();
    spline(&moved, 5)
}

/// A smooth curve through the points (Catmull-Rom, `steps` points to each span), so a river bends where its data does and
/// not in straight runs and corners.
fn spline(p: &[P], steps: usize) -> Vec<P> {
    if p.len() < 3 {
        return p.to_vec();
    }
    let mut out = Vec::with_capacity(p.len() * steps);
    for i in 0..p.len() - 1 {
        let (a, b, c, d) = (p[i.saturating_sub(1)], p[i], p[i + 1], p[(i + 2).min(p.len() - 1)]);
        for k in 0..steps {
            let t = k as f64 / steps as f64;
            let (t2, t3) = (t * t, t * t * t);
            let f = |a: f64, b: f64, c: f64, d: f64| 0.5 * (2.0 * b + (c - a) * t + (2.0 * a - 5.0 * b + 4.0 * c - d) * t2 + (3.0 * b - a - 3.0 * c + d) * t3);
            out.push((f(a.0, b.0, c.0, d.0), f(a.1, b.1, c.1, d.1)));
        }
    }
    out.push(p[p.len() - 1]);
    out
}

fn d_of(line: &[P]) -> String {
    format!("M{}", line.iter().map(|&(x, y)| format!("{x:.1},{y:.1}")).collect::<Vec<_>>().join("L"))
}

/// Rivers: the bundle's lines, those with enough flow for the scale of the window, wandering and widening downstream.
fn rivers(e: &Engine, map: &Mapping, win: &Window, land: &Field, (gw, gh): (usize, usize)) -> String {
    let b = e.bundle;
    let start: Vec<usize> = b.i32s("river_start").iter().map(|&x| x as usize).collect();
    let (lat, lon, flow) = (b.floats("river_lat"), b.floats("river_lon"), b.floats("river_flow"));
    let (lo_x, hi_x, lo_y, hi_y) = (MARGIN - 60.0, map.cx * 2.0 - MARGIN + 60.0, MARGIN - 60.0, map.cy * 2.0 - MARGIN + 60.0);
    // the least flow shown grows with the window: a river of a continent's map is a great one
    let least = (30.0 * (win.width_km / 800.0).powf(1.4)).clamp(6.0, 4000.0);
    // a river ends at the shore the map paints, and does not run out over the sea
    let at_sea = |p: P| -> bool {
        let (j, i) = (((p.0 - MARGIN) / CELL).floor() as i64, ((p.1 - MARGIN) / CELL).floor() as i64);
        i >= 0 && j >= 0 && i < gh as i64 && j < gw as i64 && land.at(i as usize, j as usize) < 0.4
    };
    let mut classes: [String; 6] = Default::default();
    for k in 0..start.len().saturating_sub(1) {
        let (a, z) = (start[k], start[k + 1]);
        if z <= a + 1 || a >= lat.len() {
            continue;
        }
        let mut run: Vec<(P, f64)> = Vec::new();
        let flush = |run: &mut Vec<(P, f64)>, classes: &mut [String; 6]| {
            if run.len() >= 2 {
                let line: Vec<P> = run.iter().map(|r| r.0).collect();
                let f = run.iter().map(|r| r.1).sum::<f64>() / run.len() as f64;
                let class = ((f / least).log10() * 2.2).floor().clamp(0.0, 5.0) as usize;
                let amp = (2.4f64).min(win.width_km / map.km_unit / 400.0 + 1.2);
                let curve = wander(&line, amp, k as f64 * 3.7);
                let mut part: Vec<P> = Vec::new();
                for p in curve {
                    if at_sea(p) {
                        if part.len() >= 2 {
                            classes[class] += &d_of(&part);
                        }
                        part.clear();
                    } else {
                        part.push(p);
                    }
                }
                if part.len() >= 2 {
                    classes[class] += &d_of(&part);
                }
            }
            run.clear();
        };
        for i in a..z.min(lat.len()) {
            let p = map.at(f64::from(lat[i]), f64::from(lon[i]));
            let near = p.0 >= lo_x && p.0 <= hi_x && p.1 >= lo_y && p.1 <= hi_y;
            if near && f64::from(flow[i]) >= least {
                run.push((p, f64::from(flow[i])));
            } else {
                flush(&mut run, &mut classes);
            }
        }
        flush(&mut run, &mut classes);
    }
    let mut out = String::from("<g class=\"l-rivers\" clip-path=\"url(#sheet)\" fill=\"none\" stroke-linecap=\"round\" stroke-linejoin=\"round\">");
    for (c, d) in classes.iter().enumerate() {
        if d.is_empty() {
            continue;
        }
        let width = 1.3 + c as f64 * 0.95;
        out += &format!("<path d=\"{d}\" stroke=\"#2f5e7a\" stroke-width=\"{:.1}\" opacity=\"0.9\"/><path d=\"{d}\" stroke=\"#6fa9c4\" stroke-width=\"{:.1}\"/>", width + 1.2, width);
    }
    out + "</g>"
}

/// Roads and sea routes of the year, as pale tracks with a dark edge; the busier, the wider.
fn roads(e: &Engine, f: &Frame, map: &Mapping) -> String {
    let Some(routes) = &f.routes else { return String::new() };
    let w = &e.world;
    let (mut land, mut sea) = (String::new(), String::new());
    let mut widths: Vec<(f64, String)> = Vec::new();
    for k in 0..routes.a.len() {
        let (s, z) = (routes.path_start[k] as usize, routes.path_start[k + 1] as usize);
        if z < s + 2 || z > routes.path.len() {
            continue;
        }
        let pts: Vec<P> = routes.path[s..z].iter().map(|&row| map.at(w.lat[row as usize], w.lon[row as usize])).collect();
        let (lo, hi) = pts.iter().fold(((f64::MAX, f64::MAX), (f64::MIN, f64::MIN)), |m, p| ((m.0 .0.min(p.0), m.0 .1.min(p.1)), (m.1 .0.max(p.0), m.1 .1.max(p.1))));
        if hi.0 < 0.0 || hi.1 < 0.0 || lo.0 > map.cx * 2.0 || lo.1 > map.cy * 2.0 {
            continue;
        }
        let line = wander(&pts, 2.0, k as f64 * 1.9);
        if routes.sea[k] {
            sea += &d_of(&line);
        } else {
            widths.push((f64::from(routes.flow[k]).min(1.0), d_of(&line)));
        }
    }
    for (flow, d) in &widths {
        let width = 1.4 + 2.2 * flow;
        land += &format!("<path d=\"{d}\" stroke=\"#3b2c1d\" stroke-width=\"{:.1}\" opacity=\"0.55\"/><path d=\"{d}\" stroke=\"#f1e6c4\" stroke-width=\"{:.1}\"/>", width + 1.4, width);
    }
    let mut out = String::from("<g class=\"l-roads\" clip-path=\"url(#sheet)\" fill=\"none\" stroke-linecap=\"round\" stroke-linejoin=\"round\">");
    out += &land;
    if !sea.is_empty() {
        out += &format!("<path d=\"{sea}\" stroke=\"#e8f4f2\" stroke-width=\"1.5\" stroke-dasharray=\"2 6\" opacity=\"0.85\"/>");
    }
    out + "</g>"
}

/// A place: a village of a few roofs, a town of more, a walled city with a keep; the capital of a realm has a castle.
fn icon(id: usize, x: f64, y: f64, tier: usize, capital: bool) -> String {
    let roofs = ["#b4573a", "#c46a43", "#a24a34", "#c98a52", "#8f4a3a", "#b86a4e"];
    let unit = place_unit(id as f64, tier as f64);
    let (count, spread, size) = match tier {
        3 => (13, 17.0, 6.2),
        2 => (8, 11.5, 5.4),
        1 => (4, 7.0, 4.6),
        _ => (2, 4.5, 4.2),
    };
    let mut out = String::new();
    if tier == 3 {
        out += &format!("<circle cx=\"{x:.1}\" cy=\"{y:.1}\" r=\"{:.1}\" fill=\"#d9c9a0\" stroke=\"{INK}\" stroke-width=\"2.2\" opacity=\"0.95\"/>", spread + 6.0);
        out += &format!("<circle cx=\"{x:.1}\" cy=\"{y:.1}\" r=\"{:.1}\" fill=\"none\" stroke=\"#b9ad94\" stroke-width=\"1.4\" stroke-dasharray=\"3 2\"/>", spread + 6.0);
    }
    for k in 0..count {
        let a = place_unit(id as f64 + k as f64 * 7.0, 5.0) * std::f64::consts::TAU + unit * 6.0;
        let d = spread * (0.15 + 0.85 * place_unit(id as f64 + k as f64 * 3.0, 9.0).sqrt()) * if tier == 3 { 0.95 } else { 1.0 };
        let (hx, hy) = (x + a.cos() * d, y + a.sin() * d * 0.8);
        let (w, h) = (size * (0.8 + 0.5 * place_unit(k as f64, id as f64)), size * (0.65 + 0.4 * place_unit(id as f64, k as f64 + 2.0)));
        let roof = roofs[((place_unit(id as f64, k as f64 + 11.0) * 6.0) as usize).min(5)];
        out += &format!(
            "<rect x=\"{:.1}\" y=\"{:.1}\" width=\"{w:.1}\" height=\"{h:.1}\" fill=\"#000\" opacity=\"0.25\"/><rect x=\"{:.1}\" y=\"{:.1}\" width=\"{w:.1}\" height=\"{h:.1}\" fill=\"{roof}\" stroke=\"{INK}\" stroke-width=\"0.9\"/><path d=\"M{:.1},{:.1}h{w:.1}\" stroke=\"{INK}\" stroke-width=\"0.5\"/>",
            hx - w / 2.0 + 1.4, hy - h / 2.0 + 1.6, hx - w / 2.0, hy - h / 2.0, hx - w / 2.0, hy
        );
    }
    if tier >= 2 || capital {
        // a keep or a spire
        let s = if capital { 9.0 } else { 5.0 };
        out += &format!(
            "<rect x=\"{:.1}\" y=\"{:.1}\" width=\"{:.1}\" height=\"{:.1}\" fill=\"#9a948a\" stroke=\"{INK}\" stroke-width=\"1.2\"/><path d=\"M{:.1},{:.1}l{:.1},-{:.1}l{:.1},{:.1}z\" fill=\"#a43a2a\" stroke=\"{INK}\" stroke-width=\"0.9\"/>",
            x - s / 2.0, y - s / 2.0, s, s * 1.2, x - s * 0.7, y - s / 2.0, s * 0.7 + s * 0.0 + 0.0, s * 0.9, s * 0.7, s * 0.9
        );
    }
    out
}

/// Places and their names: the greater first, each kept clear of those already set down.
fn places(e: &Engine, f: &Frame, map: &Mapping, (pw, ph): (f64, f64), colours: &std::collections::BTreeMap<i64, [f64; 3]>) -> String {
    let w = &e.world;
    let capitals: std::collections::BTreeSet<i64> = f.standing.as_ref().map(|(r, _)| r.iter().filter_map(|x| x["capital"].as_i64()).collect()).unwrap_or_default();
    // the realm a capital town belongs to, for its banner
    let realm_of: std::collections::BTreeMap<i64, i64> = f.standing.as_ref().map(|(r, _)| r.iter().filter_map(|x| Some((x["capital"].as_i64()?, x["id"].as_i64()?))).collect()).unwrap_or_default();
    let mut banners = String::new();
    let mut used = crate::symbols::Used::default();
    let mut list: Vec<(&crate::frames::Place, P)> = f.towns.iter().map(|t| (t, map.at(w.lat[t.row], w.lon[t.row]))).filter(|(_, p)| p.0 > MARGIN + 16.0 && p.0 < pw - MARGIN - 16.0 && p.1 > MARGIN + 16.0 && p.1 < ph - MARGIN - 16.0).collect();
    list.sort_by(|a, b| b.0.size.total_cmp(&a.0.size).then(a.0.id.cmp(&b.0.id)));
    let mut taken: Vec<(f64, f64, f64, f64)> = Vec::new();
    let clear = |taken: &[(f64, f64, f64, f64)], b: (f64, f64, f64, f64)| taken.iter().all(|t| b.0 > t.2 || b.2 < t.0 || b.1 > t.3 || b.3 < t.1);
    let (mut icons, mut names) = (String::new(), String::new());
    let cap = 60usize;
    for (place, (x, y)) in list.into_iter().take(400) {
        if taken.len() / 2 >= cap {
            break;
        }
        let people = f64::from(place.size);
        let tier = if people >= 8000.0 { 3 } else if people >= 2000.0 { 2 } else if people >= 500.0 { 1 } else { 0 };
        // a people with a style of its own draws its settlements as that style's symbols, larger than the plain cluster of roofs
        let style = crate::views::place_style(e, f, place.row);
        let home = if style == "common" {
            None
        } else if style == "delve" {
            Some("dwarf_gate".to_string())
        } else {
            Some(format!("home_{style}_{}", ["village", "town", "city", "city"][tier]))
        }
        .filter(|id| crate::symbols::set().symbols.contains_key(id));
        let r = if home.is_some() { [16.0, 20.0, 25.0, 32.0][tier] } else { [7.0, 10.0, 14.0, 22.0][tier] };
        let b = (x - r, y - r, x + r, y + r);
        if !clear(&taken, b) {
            continue;
        }
        let capital = capitals.contains(&(place.id as i64));
        if let Some(id) = &home {
            let scale = [1.5, 1.9, 2.4, 3.0][tier];
            icons += &used.tag(id, (place_unit(place.id as f64, 3.0) * 3.0) as usize, scale, x, y + 10.0 * scale * 0.5);
            if capital {
                let top = y + 5.0 * scale - 26.0 * scale - 5.0;
                icons += &format!("<path d=\"M{:.1},{:.1}l-1,-7l4.5,3.5l2.5,-5l2.5,5l4.5,-3.5l-1,7z\" fill=\"#d9a53a\" stroke=\"{INK}\" stroke-width=\"1.1\"/>", x - 6.5, top + 7.0);
            }
        } else {
            icons += &icon(place.id, x, y, tier, capital);
        }
        if let Some((rid, c)) = realm_of.get(&(place.id as i64)).and_then(|rid| colours.get(rid).map(|c| (*rid, *c))) {
            banners += &format!("<path d=\"M{:.1},{:.1}v-28\" stroke=\"{INK}\" stroke-width=\"1.4\"/><g transform=\"translate({:.1} {:.1}) scale(0.8)\">{}</g>", x + 9.0, y - 4.0, x + 1.0, y - 46.0, arms(rid, c));
        }
        taken.push(b);
        if let Some(name) = place.name.as_deref().filter(|n| !n.is_empty()) {
            let size = [12.0, 14.0, 17.0, 22.0][tier];
            let half = name.chars().count() as f64 * size * 0.29;
            // under the icon, else over it, else beside
            for (dx, dy) in [(0.0, r + size * 0.95), (0.0, -r - size * 0.35), (r + half + 3.0, size * 0.3), (-r - half - 3.0, size * 0.3)] {
                let (tx, ty) = (x + dx, y + dy);
                let tb = (tx - half, ty - size, tx + half, ty + size * 0.3);
                if tb.0 > MARGIN && tb.2 < pw - MARGIN && tb.1 > MARGIN && tb.3 < ph - MARGIN && clear(&taken, tb) {
                    names += &format!("<text x=\"{tx:.1}\" y=\"{ty:.1}\" font-size=\"{size}\" text-anchor=\"middle\" fill=\"{INK}\" stroke=\"#f4ecd2\" stroke-width=\"{:.1}\" paint-order=\"stroke\" font-style=\"italic\">{}</text>", size * 0.28, name.replace('&', "&amp;").replace('<', "&lt;"));
                    taken.push(tb);
                    break;
                }
            }
        }
    }
    let defs = if used.is_empty() { String::new() } else { used.defs() };
    format!("{defs}<g class=\"l-places\" clip-path=\"url(#sheet)\">{icons}</g><g class=\"l-banners\" clip-path=\"url(#sheet)\">{banners}</g><g class=\"l-names\" clip-path=\"url(#sheet)\">{names}</g>")
}

/// The ground distance between the peaks of a range, in drawing units: fixed in km, so it falls as the window narrows.
fn peak_spacing(km_unit: f64) -> f64 {
    (39.0 / km_unit).clamp(10.0, 200.0)
}

fn place_unit(a: f64, b: f64) -> f64 {
    hash3((a * 7.0) as i64, (b * 13.0) as i64, 91)
}

/// Farmland, where the woods have been felled: a patchwork of parcels seen from above, as on a satellite picture. The ground is
/// cut into blocks (the nearest of a jittered set of seeds), each with its own direction, and each block is laid out in its own
/// rows of rectangular parcels, some of which carry furrows; every parcel is tinted a little differently and edged by a thin
/// hedge line, so a farmed plain reads as one continuous patchwork rather than a scatter of marks.
fn farmland(cells: &[Sample], (gw, gh): (usize, usize), clear_of: &[P]) -> String {
    let at = |x: f64, y: f64| -> Option<&Sample> {
        let (j, i) = (((x - MARGIN) / CELL).floor() as i64, ((y - MARGIN) / CELL).floor() as i64);
        if j < 0 || i < 0 || j >= gw as i64 || i >= gh as i64 { None } else { Some(&cells[i as usize * gw + j as usize]) }
    };
    let farmed = |x: f64, y: f64| at(x, y).is_some_and(|c| c.land > 0.65 && c.lake < 0.3 && c.cleared > 0.3 && c.elev < 900.0 && c.rain > 250.0 && c.marsh < 0.5);
    let (mw, mh) = (gw as f64 * CELL, gh as f64 * CELL);
    const BLOCK: f64 = 80.0;
    let seed_of = |bx: i64, by: i64| (MARGIN + (bx as f64 + 0.15 + 0.7 * hash3(bx, by, 201)) * BLOCK, MARGIN + (by as f64 + 0.15 + 0.7 * hash3(bx, by, 202)) * BLOCK);
    const TINTS: [&str; 6] = ["#cfcf86", "#bfcb84", "#d8d095", "#aec378", "#dcc98a", "#c6bd78"];
    let mut tints = vec![String::new(); TINTS.len()];
    let (mut furrows, mut any) = (String::new(), false);
    for by in -1..=(mh / BLOCK) as i64 + 1 {
        for bx in -1..=(mw / BLOCK) as i64 + 1 {
            let (sx, sy) = seed_of(bx, by);
            let theta = hash3(bx, by, 203) * std::f64::consts::PI;
            let (ct, st) = (theta.cos(), theta.sin());
            let (pw, ph) = (11.0 + 9.0 * hash3(bx, by, 204), 8.0 + 8.0 * hash3(bx, by, 205));
            let brick = hash3(bx, by, 206) < 0.5;
            let reach = (BLOCK * 0.95 / pw.min(ph)) as i64 + 1;
            for j in -reach..=reach {
                for i in -reach..=reach {
                    let off = if brick && j % 2 != 0 { 0.5 } else { 0.0 };
                    let (u, v) = ((i as f64 + off) * pw, j as f64 * ph);
                    let (cx, cy) = (sx + u * ct - v * st, sy + u * st + v * ct);
                    if cx < MARGIN - pw || cy < MARGIN - ph || cx > MARGIN + mw + pw || cy > MARGIN + mh + ph {
                        continue;
                    }
                    // this block owns the parcel only if its seed is the nearest of the neighbouring blocks'
                    let (cbx, cby) = (((cx - MARGIN) / BLOCK).floor() as i64, ((cy - MARGIN) / BLOCK).floor() as i64);
                    let own = (-1..=1).flat_map(|dy| (-1..=1).map(move |dx| (cbx + dx, cby + dy))).min_by(|a, b| {
                        let (pa, pb) = (seed_of(a.0, a.1), seed_of(b.0, b.1));
                        (pa.0 - cx).hypot(pa.1 - cy).total_cmp(&(pb.0 - cx).hypot(pb.1 - cy))
                    });
                    if own != Some((bx, by)) {
                        continue;
                    }
                    let h = hash3(bx * 131 + i, by * 137 + j, 207);
                    let c = at(cx, cy);
                    let Some(c) = c else { continue };
                    let corners = [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)].map(|(a, b)| {
                        let (du, dv) = ((u + a * pw), (v + b * ph));
                        (sx + du * ct - dv * st, sy + du * st + dv * ct)
                    });
                    if !farmed(cx, cy) || !corners.iter().all(|k| farmed(k.0, k.1)) || h > 0.98 * smooth((c.cleared - 0.28) / 0.35) || clear_of.iter().any(|t| (t.0 - cx).hypot(t.1 - cy) < 9.0) {
                        continue;
                    }
                    let tone = ((hash3(bx * 131 + i, by * 137 + j, 208) * 3.0) as usize + (hash3(bx, by, 209) * TINTS.len() as f64) as usize) % TINTS.len();
                    let d = &mut tints[tone];
                    d.push_str(&format!("M{:.0},{:.0}l{:.0},{:.0}l{:.0},{:.0}l{:.0},{:.0}z", corners[0].0, corners[0].1, corners[1].0 - corners[0].0, corners[1].1 - corners[0].1, corners[2].0 - corners[1].0, corners[2].1 - corners[1].1, corners[3].0 - corners[2].0, corners[3].1 - corners[2].1));
                    any = true;
                    if hash3(bx * 131 + i, by * 137 + j, 210) < 0.45 {
                        // furrows along the parcel's long side
                        let (dx, dy, n) = if pw >= ph { (ct, st, 3) } else { (-st, ct, 3) };
                        let (len, step) = if pw >= ph { (pw * 0.84, ph / (n + 1) as f64) } else { (ph * 0.84, pw / (n + 1) as f64) };
                        for k in 1..=n {
                            let o = (k as f64 - (n + 1) as f64 / 2.0) * step;
                            let (ox, oy) = (cx + -dy * o - dx * len / 2.0, cy + dx * o - dy * len / 2.0);
                            furrows.push_str(&format!("M{:.0},{:.0}l{:.0},{:.0}", ox, oy, dx * len, dy * len));
                        }
                    }
                }
            }
        }
    }
    if !any {
        return String::new();
    }
    let mut out = String::from("<g class=\"l-farms\" clip-path=\"url(#sheet)\" stroke-linejoin=\"round\">");
    for (k, d) in tints.iter().enumerate().filter(|(_, d)| !d.is_empty()) {
        out += &format!("<path d=\"{d}\" fill=\"{}\" fill-opacity=\"0.85\" stroke=\"#6f7f3c\" stroke-width=\"0.8\" stroke-opacity=\"0.7\"/>", TINTS[k]);
    }
    if !furrows.is_empty() {
        out += &format!("<path d=\"{furrows}\" fill=\"none\" stroke=\"#8a8a44\" stroke-width=\"0.6\" stroke-opacity=\"0.55\"/>");
    }
    out + "</g>"
}

/// Mountains, hills, trees and dunes, chosen from the ground under each and set down on a jittered grid so that none line up;
/// each kind is nearer-last (sorted by y) and merged into one path per tone, so a whole continent stays a few hundred kB.
fn symbols(cells: &[Sample], dist: &Field, (gw, gh): (usize, usize), clear_of: &[P], vents: &[P], km_unit: f64) -> String {
    let cone = vent_scale(km_unit) * 20.0;
    let under_cone = |x: f64, y: f64, reach: f64| vents.iter().any(|v| (v.0 - x).abs() < cone * reach && (v.1 - y).abs() < cone * reach * 0.9);
    let at = |x: f64, y: f64| -> Option<&Sample> {
        let (j, i) = (((x - MARGIN) / CELL) as i64, ((y - MARGIN) / CELL) as i64);
        if j < 0 || i < 0 || j >= gw as i64 || i >= gh as i64 { None } else { Some(&cells[i as usize * gw + j as usize]) }
    };
    let (mw, mh) = (gw as f64 * CELL, gh as f64 * CELL);
    // jittered grid candidates of one kind, sorted from the top of the picture down
    let scatter = |spacing: f64, seed: i64| -> Vec<(f64, f64, f64, &Sample)> {
        let mut v = Vec::new();
        let (nx, ny) = ((mw / spacing) as i64, (mh / spacing) as i64);
        for gy in 0..ny {
            for gx in 0..nx {
                let (jx, jy) = (hash3(gx, gy, seed), hash3(gx, gy, seed + 1));
                let (x, y) = (MARGIN + (gx as f64 + 0.1 + 0.8 * jx) * spacing, MARGIN + (gy as f64 + 0.1 + 0.8 * jy) * spacing);
                let Some(c) = at(x, y) else { continue };
                if c.land < 0.65 || c.lake > 0.35 || [(-5.0, 0.0), (5.0, 0.0), (0.0, -5.0), (0.0, 5.0)].iter().any(|d| at(x + d.0, y + d.1).is_some_and(|n| n.lake > 0.3)) {
                    continue;
                }
                let (j, i) = (((x - MARGIN) / CELL) as usize, ((y - MARGIN) / CELL) as usize);
                if dist.at(i.min(gh - 1), j.min(gw - 1)) > 0.5 || clear_of.iter().any(|t| (t.0 - x).hypot(t.1 - y) < 17.0) || under_cone(x, y, 0.55) {
                    continue;
                }
                v.push((x, y, hash3(gx, gy, seed + 2), c));
            }
        }
        v.sort_by(|a, b| a.1.total_cmp(&b.1).then(a.0.total_cmp(&b.0)));
        v
    };
    let mut tones: std::collections::BTreeMap<&str, String> = std::collections::BTreeMap::new();
    let mut put = |tone: &'static str, d: String| tones.entry(tone).or_default().push_str(&d);
    let cluster = |x: f64, y: f64, k: f64| vnoise([x * 0.017 + k, y * 0.017 - k, k * 0.3]);
    // dunes and scrub where it is dry
    for (x, y, h, c) in scatter(15.0, 11) {
        if c.rain < 260.0 && c.elev < 1600.0 && h < 0.55 * smooth((260.0 - c.rain) / 200.0) * (0.4 + cluster(x, y, 3.0)) {
            let w = 8.0 + 5.0 * hash3(x as i64, y as i64, 5);
            put("dune", format!("M{:.1},{:.1}q{:.1},{:.1} {:.1},0", x - w / 2.0, y, w / 2.0, -w * 0.35, w));
        }
    }
    let mut used = crate::symbols::Used::default();
    let shared = crate::symbols::set();
    // woods of the leafy and needled trees: drawn as one fused canopy (a path of crowns outlined once, so the edge scallops and
    // the ground is gone), with single trees along its rim, and clumps of crowns through its middle, all set from the back of
    // the picture forward; whatever is not wood keeps the scatter below: palms and acacias in the warm and dry, olives and
    // cypresses by the warm sea, birches and pines toward the cold, thinned where the woods are felled
    const WOODS: [&str; 5] = ["broadleaf", "conifer", "jungle", "birch", "bamboo"];
    let wood_at = |x: f64, y: f64| -> Option<(&crate::symbols::Rule, f64)> {
        let c = at(x, y)?;
        if c.land < 0.65 || c.lake > 0.35 || c.elev > 1500.0 {
            return None;
        }
        let kind = smooth((vnoise([x * 0.009, y * 0.009, 4.0]) - 0.25) / 0.5);
        let rule = shared.pick(c.temp, c.rain, kind)?;
        if !WOODS.contains(&rule.tree.as_str()) {
            return None;
        }
        let wet = smooth((c.rain - rule.rain[0]) / ((rule.rain[1].min(3000.0) - rule.rain[0]) * 0.5 + 120.0));
        let d = rule.dense * wet * (0.15 + 1.1 * smooth((cluster(x, y, 9.0) - 0.35) / 0.35)) * (1.0 - 0.7 * smooth((c.cleared - 0.2) / 0.5));
        (d >= 0.5).then_some((rule, d))
    };
    let mut stand: Vec<(f64, f64, String)> = Vec::new();
    // each crown is a whole-number circle (or triangle) set by a move relative to the last one, so a continent of woods stays small
    let mut canopy: std::collections::BTreeMap<(String, usize), (String, i64, i64)> = std::collections::BTreeMap::new();
    for (x, y, h, _) in scatter(7.5, 71) {
        if let Some((rule, d)) = wood_at(x, y).filter(|w| w.1 >= 0.5 + 0.1 * h) {
            let patch = ((vnoise([x * 0.02, y * 0.02, 8.0]) * 3.0) as usize).min(2);
            let r = (7.0 + (2.99 * hash3(x as i64, y as i64, 74)).floor() + if d > 0.9 { 1.0 } else { 0.0 }) as i64;
            let entry = canopy.entry((rule.tree.clone(), patch)).or_default();
            if rule.tree == "conifer" {
                let (sx, sy) = (x.round() as i64, y.round() as i64 - 17);
                entry.0 += &format!("m{},{}l{},17h{}z", sx - entry.1, sy - entry.2, -r, 2 * r);
                (entry.1, entry.2) = (sx, sy);
            } else {
                let (sx, sy) = (x.round() as i64 - r, y.round() as i64 - 8);
                entry.0 += &format!("m{},{}a{r} {r} 0 1 0 {} 0a{r} {r} 0 1 0 -{} 0z", sx - entry.1, sy - entry.2, 2 * r, 2 * r);
                (entry.1, entry.2) = (sx, sy);
            }
        }
    }
    let mut woods = String::new();
    for ((tree, patch), (d, _, _)) in &canopy {
        let Some(sym) = shared.symbols.get(tree) else { continue };
        let colours = sym.variants.get(patch % sym.variants.len().max(1)).cloned().unwrap_or_default();
        let colour = colours.first().map_or("#5f8a45", String::as_str);
        woods += &format!("<path d=\"{d}\" fill=\"{colour}\" stroke=\"{INK}\" stroke-width=\"3\" stroke-linejoin=\"round\"/><path d=\"{d}\" fill=\"{colour}\"/>");
    }
    let rim = |x: f64, y: f64| [(-11.0, 0.0), (11.0, 0.0), (0.0, -11.0), (0.0, 11.0)].iter().any(|d| wood_at(x + d.0, y + d.1).is_none());
    for (x, y, h, _) in scatter(6.5, 72) {
        if let Some((rule, _)) = wood_at(x, y) {
            if rim(x, y) && h < 0.8 {
                let scale = [0.6, 0.72, 0.85][((hash3(x as i64, y as i64, 7) * 3.0) as usize).min(2)];
                stand.push((y, x, used.tag(&rule.tree, (hash3(x as i64, y as i64, 8) * 3.0) as usize, scale, x, y)));
            }
        }
    }
    for (x, y, h, _) in scatter(14.0, 73) {
        if let Some((rule, _)) = wood_at(x, y) {
            if !rim(x, y) && h < 0.9 {
                let g = hash3(x as i64, y as i64, 7);
                let grove = format!("grove_{}", rule.tree);
                let (id, scale) = if shared.symbols.contains_key(&grove) { (grove, [0.5, 0.58, 0.66][((g * 3.0) as usize).min(2)]) } else { (rule.tree.clone(), 0.85) };
                stand.push((y, x, used.tag(&id, (hash3(x as i64, y as i64, 8) * 3.0) as usize, scale, x, y)));
            }
        }
    }
    for (x, y, h, c) in scatter(10.0, 21) {
        if c.elev > 1500.0 || wood_at(x, y).is_some() {
            continue;
        }
        let u = hash3(x as i64, y as i64, 33);
        let Some(rule) = shared.pick(c.temp, c.rain, u) else { continue };
        let wet = smooth((c.rain - rule.rain[0]) / ((rule.rain[1].min(3000.0) - rule.rain[0]) * 0.5 + 120.0));
        let dens = rule.dense * wet * (0.15 + 1.1 * smooth((cluster(x, y, 9.0) - 0.35) / 0.35)) * (1.0 - 0.7 * smooth((c.cleared - 0.2) / 0.5));
        if h >= dens {
            continue;
        }
        let g = hash3(x as i64, y as i64, 7);
        let scale = [0.62, 0.78, 0.94][((g * 3.0) as usize).min(2)];
        stand.push((y, x, used.tag(&rule.tree, ((hash3(x as i64, y as i64, 8)) * 3.0) as usize, scale, x, y)));
    }
    // farmed country keeps its copses and hedgerow trees, in clumps: the climate's own tree where it has one, else a broadleaf
    // (or a pine in the cold), so a cleared plain is never bare
    for (x, y, h, c) in scatter(10.0, 81) {
        if c.cleared < 0.3 || c.elev > 900.0 || c.rain < 250.0 || c.marsh > 0.5 || wood_at(x, y).is_some() {
            continue;
        }
        let p = 0.3 * smooth((cluster(x, y, 17.0) - 0.55) / 0.3) + 0.012;
        if h >= p {
            continue;
        }
        let tree = shared.pick(c.temp, c.rain, hash3(x as i64, y as i64, 33)).map(|r| r.tree.clone()).filter(|t| !WOODS.contains(&t.as_str()) || t != "jungle" && t != "bamboo").unwrap_or_else(|| if c.temp < 5.0 { "conifer".to_string() } else { "broadleaf".to_string() });
        let scale = [0.6, 0.72, 0.85][((hash3(x as i64, y as i64, 7) * 3.0) as usize).min(2)];
        stand.push((y, x, used.tag(&tree, (hash3(x as i64, y as i64, 8) * 3.0) as usize, scale, x, y)));
    }
    stand.sort_by(|a, b| a.0.total_cmp(&b.0).then(a.1.total_cmp(&b.1)));
    let trees = woods + &stand.into_iter().map(|t| t.2).collect::<String>();
    // hills: foothills grow with the mountains of the picture, so they stay in proportion to the peaks they lie round
    let hill_scale = (peak_spacing(km_unit) / 39.0).powf(0.7).clamp(1.0, 3.0);
    for (x, y, h, c) in scatter(19.0 * hill_scale, 31) {
        let p = smooth((c.elev - 220.0) / 320.0) * (1.0 - smooth((c.elev - 950.0) / 350.0)) * (0.2 + 0.9 * smooth((cluster(x, y, 15.0) - 0.3) / 0.4));
        if h < 0.5 * p {
            let w = (11.0 + 5.0 * hash3(x as i64, y as i64, 8)) * hill_scale;
            put("hill", format!("M{:.1},{:.1}q{:.1},{:.1} {:.1},0z", x - w / 2.0, y, w / 2.0, -w * 0.75, w));
            put("hillink", format!("M{:.1},{:.1}q{:.1},{:.1} {:.1},0", x - w / 2.0, y, w / 2.0, -w * 0.75, w));
        }
    }
    // marsh: reed tufts and standing water where the ground is waterlogged and low
    for (x, y, h, c) in scatter(13.0, 51) {
        if c.marsh > 0.35 && c.elev < 500.0 && c.rain > 300.0 && h < 0.75 * smooth((c.marsh - 0.3) / 0.5) {
            put("reed", format!("M{:.1},{:.1}l-1,-5M{:.1},{:.1}l0,-6M{:.1},{:.1}l1,-5", x - 3.0, y, x, y, x + 3.0, y));
            put("pond", format!("M{:.1},{:.1}h{:.1}", x - 6.0, y + 2.5, 12.0));
        }
    }
    // mountains are the peaks of the terrain itself: the high ground that stands above its surroundings, highest first, each
    // kept a fixed ground distance from the next (so a range is a string of peaks along its crest, and the count follows the
    // mountainous ground, about one to every 1,500 km2, whatever the zoom); a symbol is wider than that spacing and grows with the
    // peak's height, so neighbours overlap into a range, and zooming in makes the same peaks larger, not more numerous
    let spacing = peak_spacing(km_unit);
    let rr = ((spacing / CELL) * 0.6).round().clamp(3.0, 18.0) as usize;
    let mut mean: Vec<f64> = cells.iter().map(|c| c.elev).collect();
    blur(&mut mean, gh, gw, rr);
    let mut peaks: Vec<(f64, usize)> = (0..gw * gh)
        .filter(|&k| {
            let c = &cells[k];
            c.land > 0.65 && c.lake < 0.35 && c.elev >= 1000.0 && c.elev - mean[k] >= 40.0 && dist.v[k] <= 0.5
        })
        .map(|k| (cells[k].elev, k))
        .collect();
    peaks.sort_by(|a, b| b.0.total_cmp(&a.0).then(a.1.cmp(&b.1)));
    let mut taken: std::collections::HashMap<(i64, i64), Vec<P>> = std::collections::HashMap::new();
    let mut chosen: Vec<(f64, f64, usize)> = Vec::new();
    for (_, k) in peaks {
        let (x, y) = (MARGIN + ((k % gw) as f64 + 0.5) * CELL, MARGIN + ((k / gw) as f64 + 0.5) * CELL);
        let (bx, by) = ((x / spacing) as i64, (y / spacing) as i64);
        let room = spacing * (0.6 + 0.4 * hash3(k as i64, 5, 95));
        let crowded = (-1..=1).any(|dx| (-1..=1).any(|dy| taken.get(&(bx + dx, by + dy)).is_some_and(|v| v.iter().any(|p| (p.0 - x).hypot(p.1 - y) < room))));
        if crowded || clear_of.iter().any(|t| (t.0 - x).hypot(t.1 - y) < 17.0) || under_cone(x, y, 0.85) {
            continue;
        }
        taken.entry((bx, by)).or_default().push((x, y));
        // set a little off the cell's centre, so peaks do not stand in rows
        chosen.push((x + (hash3(k as i64, 6, 96) - 0.5) * spacing * 0.5, y + (hash3(k as i64, 7, 97) - 0.5) * spacing * 0.3, k));
    }
    chosen.sort_by(|a, b| a.1.total_cmp(&b.1).then(a.0.total_cmp(&b.0)));
    let mut peaks_svg = String::new();
    for (x, y, k) in chosen {
        let c = &cells[k];
        let g = hash3(x as i64, y as i64, 9);
        let grand = smooth((c.elev - 1000.0) / 3500.0);
        let w = spacing * 1.35 * (0.6 + 0.9 * grand) * (0.78 + 0.44 * g);
        let ht = w * (0.78 + 0.22 * grand) * (0.86 + 0.28 * hash3(x as i64, y as i64, 10));
        // never over a lake or the sea
        if [(-0.5, 0.0), (0.5, 0.0), (0.0, -0.4), (-0.4, -0.4), (0.4, -0.4)].iter().any(|d| at(x + d.0 * w, y + d.1 * ht).is_none_or(|n| n.lake > 0.2 || n.land < 0.5)) {
            continue;
        }
        let snow = c.elev > 2900.0 || c.temp < -3.0;
        let (ax, ay) = (x + (g - 0.5) * 0.3 * w, y - ht);
        let (lx, rx, mx) = (x - w / 2.0, x + w / 2.0, x + w * (0.06 + 0.1 * g));
        // each peak whole (light flank, shaded flank, outline) and from the back forward, so a peak in front hides the outline of
        // the one behind it and a range reads as overlapping peaks, not as a wire frame
        let (light, dark) = if snow { ("#f6f6f0", "#9fadbd") } else { ("#d6c9a6", "#8a7b62") };
        peaks_svg += &format!(
            "<path d=\"M{lx:.1},{y:.1}L{ax:.1},{ay:.1}L{mx:.1},{:.1}z\" fill=\"{light}\"/><path d=\"M{ax:.1},{ay:.1}L{rx:.1},{y:.1}L{mx:.1},{y:.1}L{mx:.1},{:.1}z\" fill=\"{dark}\"/><path d=\"M{lx:.1},{y:.1}L{ax:.1},{ay:.1}L{rx:.1},{y:.1}\" fill=\"none\" stroke=\"{INK}\" stroke-width=\"1\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/>",
            y - 1.0,
            y - 1.0
        );
    }
    let fill = |tone: &str, colour: &str| tones.get(tone).map(|d| format!("<path d=\"{d}\" fill=\"{colour}\"/>")).unwrap_or_default();
    let line = |tone: &str, colour: &str, width: f64| tones.get(tone).map(|d| format!("<path d=\"{d}\" fill=\"none\" stroke=\"{colour}\" stroke-width=\"{width}\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/>")).unwrap_or_default();
    let mut out = String::from("<g class=\"l-symbols\" clip-path=\"url(#sheet)\">");
    out += &line("dune", "#a98a52", 1.1);
    out += &line("pond", "#7fb2cc", 1.4);
    out += &line("reed", "#4f6e4a", 1.2);
    out += &fill("hill", "#c4bb84");
    out += &line("hillink", "#6b5a38", 0.9);
    out += &trees;
    out += &peaks_svg;
    if !used.is_empty() {
        out += &used.defs();
    }
    out + "</g>"
}

/// The lake the raster holds at a place: the lowest pixel of its water (the same whatever the window) and its pixel count.
fn lake_identity(water: &[u8], (eh, ew): (usize, usize), lat: f64, lon: f64) -> Option<(usize, usize)> {
    let fy = (((90.0 - lat) / 180.0 * eh as f64).floor().max(0.0) as i64).min(eh as i64 - 1);
    let fx = (((lon + 180.0) / 360.0 * ew as f64).floor() as i64).rem_euclid(ew as i64);
    let start = (-3..=3i64).flat_map(|dy| (-3..=3i64).map(move |dx| (dy, dx))).map(|(dy, dx)| ((fy + dy).clamp(0, eh as i64 - 1) as usize, (fx + dx).rem_euclid(ew as i64) as usize)).find(|&(y, x)| water[y * ew + x] == 2)?;
    let mut seen = std::collections::HashSet::new();
    let mut queue = vec![start];
    seen.insert(start);
    let (mut least, mut head) = (usize::MAX, 0);
    while head < queue.len() && queue.len() < 400_000 {
        let (y, x) = queue[head];
        head += 1;
        least = least.min(y * ew + x);
        for (dy, dx) in [(-1i64, 0i64), (1, 0), (0, -1), (0, 1)] {
            let ny = y as i64 + dy;
            if ny < 0 || ny >= eh as i64 {
                continue;
            }
            let (ny, nx) = (ny as usize, (x as i64 + dx).rem_euclid(ew as i64) as usize);
            if water[ny * ew + nx] == 2 && seen.insert((ny, nx)) {
                queue.push((ny, nx));
            }
        }
    }
    Some((least, queue.len()))
}

/// The names of the large lakes, coined as the history coins its place names (a word for a lake and a word that marks it, in the
/// tongue of the land beside it); the simulation records no lake names, so these are drawn for the map and not kept. A lake keeps
/// its name in every window, being named from its place in the raster.
fn lake_labels(e: &Engine, f: &Frame, lake: &Field, (gw, gh): (usize, usize), (water, cell_of, row_of, (eh, ew)): (&[u8], &[i32], &[i32], (usize, usize)), (win, km_unit, mw, mh): (&Window, f64, f64, f64)) -> String {
    let Some(bit) = crate::words::FEATURE_NOUNS.iter().position(|x| x.0 == "lake") else { return String::new() };
    let mut seen = vec![false; gw * gh];
    // the lakes of the picture: (cells, left, right, top, bottom, a cell inside)
    let mut lakes: Vec<(usize, usize, usize, usize, usize, usize)> = Vec::new();
    for k0 in 0..gw * gh {
        if seen[k0] || lake.v[k0] <= 0.5 {
            continue;
        }
        let (mut queue, mut head) = (vec![k0], 0);
        seen[k0] = true;
        let (mut x0, mut x1, mut y0, mut y1, mut sx, mut sy) = (usize::MAX, 0usize, usize::MAX, 0usize, 0.0, 0.0);
        while head < queue.len() {
            let k = queue[head];
            head += 1;
            let (j, i) = (k % gw, k / gw);
            (x0, x1, y0, y1) = (x0.min(j), x1.max(j), y0.min(i), y1.max(i));
            sx += j as f64;
            sy += i as f64;
            for (dj, di) in [(-1i64, 0i64), (1, 0), (0, -1), (0, 1)] {
                let (jj, ii) = (j as i64 + dj, i as i64 + di);
                if jj >= 0 && ii >= 0 && (jj as usize) < gw && (ii as usize) < gh {
                    let n = ii as usize * gw + jj as usize;
                    if !seen[n] && lake.v[n] > 0.5 {
                        seen[n] = true;
                        queue.push(n);
                    }
                }
            }
        }
        // whole in the picture, and big enough to see
        if queue.len() < 6 || x0 == 0 || y0 == 0 || x1 + 1 == gw || y1 + 1 == gh {
            continue;
        }
        let n = queue.len() as f64;
        let (mj, mi) = (sx / n, sy / n);
        let at = *queue.iter().min_by(|&&a, &&b| (((a % gw) as f64 - mj).powi(2) + ((a / gw) as f64 - mi).powi(2)).total_cmp(&(((b % gw) as f64 - mj).powi(2) + ((b / gw) as f64 - mi).powi(2)))).unwrap();
        lakes.push((queue.len(), x0, x1, y0, y1, at));
    }
    lakes.sort_by(|a, b| b.0.cmp(&a.0).then(a.5.cmp(&b.5)));
    let mut used: std::collections::BTreeSet<String> = std::collections::BTreeSet::new();
    let mut taken: Vec<(f64, f64, f64, f64)> = Vec::new();
    let mut out = String::new();
    for (_, x0, x1, y0, _, at) in lakes {
        if taken.len() >= 16 {
            break;
        }
        let (cj, ci) = (at % gw, at / gw);
        let (la, lo) = inverse(win.lat, win.lon, ((cj as f64 + 0.5) * CELL - mw / 2.0) * km_unit, (mh / 2.0 - (ci as f64 + 0.5) * CELL) * km_unit);
        // the lake as the raster holds it, the same in every window: large enough to be a lake and not a pool
        let Some((key, pixels)) = lake_identity(water, (eh, ew), la, lo) else { continue };
        if pixels < 3 {
            continue;
        }
        // the tongue of the land beside the lake
        let (fy, fx) = (((90.0 - la) / 180.0 * eh as f64).floor().max(0.0) as i64, (((lo + 180.0) / 360.0 * ew as f64).floor() as i64).rem_euclid(ew as i64));
        let row = (1..=14i64).flat_map(|d| (-d..=d).flat_map(move |dy| (-d..=d).map(move |dx| (dy, dx)))).find_map(|(dy, dx)| {
            let (y, x) = ((fy + dy).clamp(0, eh as i64 - 1) as usize, (fx + dx).rem_euclid(ew as i64) as usize);
            let cell = cell_of[y * ew + x].max(0) as usize;
            row_of.get(cell).copied().filter(|&r| r >= 0 && water[y * ew + x] == 0).map(|r| r as usize)
        });
        // (a lake in land no one speaks in takes the tongue of the nearest land that is spoken in)
        let lid = row.and_then(|r| f.language.get(r)).copied().filter(|&l| l >= 0).or_else(|| {
            let p = unit(la, lo);
            let w = &e.world;
            (0..w.size.min(f.language.len())).filter(|&r| f.language[r] >= 0).max_by(|&a, &b| (p[0] * w.xyz[a][0] + p[1] * w.xyz[a][1] + p[2] * w.xyz[a][2]).total_cmp(&(p[0] * w.xyz[b][0] + p[1] * w.xyz[b][1] + p[2] * w.xyz[b][2]))).map(|r| f.language[r])
        });
        let Some(lid) = lid else { continue };
        let mut rng = crate::rng::Stream::new(e.seed, "map.lake", 0, key as i64);
        let (name, _) = e.tongues.coin_place_for(lid as usize, 1u32 << bit, &mut rng, false);
        let name = name.replace('\'', "");
        if name.chars().count() < 3 || used.contains(&name.to_lowercase()) {
            continue;
        }
        let upper = name.to_uppercase().replace('&', "&amp;").replace('<', "&lt;");
        // bigger lakes, bigger letters; the name sits over a wide lake and above a small one
        let size = if pixels >= 50 { 20.0 } else if pixels >= 12 { 16.0 } else { 13.0 };
        let half = upper.chars().count() as f64 * size * 0.52;
        let wide = (x1 - x0 + 1) as f64 * CELL;
        let (x, y) = (MARGIN + (cj as f64 + 0.5) * CELL, if wide >= half * 1.6 { MARGIN + (ci as f64 + 0.5) * CELL + size * 0.3 } else { MARGIN + y0 as f64 * CELL - 5.0 });
        let b = (x - half, y - size, x + half, y + size * 0.3);
        if b.0 < MARGIN || b.2 > MARGIN + mw || b.1 < MARGIN || b.3 > MARGIN + mh || taken.iter().any(|t| b.0 < t.2 && b.2 > t.0 && b.1 < t.3 && b.3 > t.1) {
            continue;
        }
        taken.push(b);
        used.insert(name.to_lowercase());
        out += &format!("<text x=\"{x:.1}\" y=\"{y:.1}\" font-size=\"{size}\" letter-spacing=\"{:.1}\" text-anchor=\"middle\" font-style=\"italic\" fill=\"#2d5a78\" stroke=\"#e6f3f2\" stroke-width=\"{:.1}\" paint-order=\"stroke\">{upper}</text>", size * 0.16, size * 0.2);
    }
    if out.is_empty() { String::new() } else { format!("<g class=\"l-lakenames\" clip-path=\"url(#sheet)\">{out}</g>") }
}

/// A realm's arms on a shield 20 wide and 26 tall, made from its id and colour: one of six divisions in a second tincture and one of
/// six charges, so no two neighbours are likely to bear the same.
fn arms(rid: i64, field: [f64; 3]) -> String {
    let lum = 0.3 * field[0] + 0.59 * field[1] + 0.11 * field[2];
    let hexs = |c: [f64; 3]| format!("#{:02x}{:02x}{:02x}", (c[0] * 0.92).clamp(0.0, 255.0) as u8, (c[1] * 0.92).clamp(0.0, 255.0) as u8, (c[2] * 0.92).clamp(0.0, 255.0) as u8);
    let tinctures = if lum > 120.0 { ["#2a2a2a", "#2c4f8a", "#3b6a3b"] } else { ["#d9b44a", "#ecebe2", "#d9b44a"] };
    let second = tinctures[((hash3(rid, 4, 77) * 3.0) as usize).min(2)];
    let charge = if lum > 150.0 { "#2a2a2a" } else { "#f1e6c4" };
    let division = (hash3(rid, 2, 77) * 6.0) as usize % 6;
    let shape = match division {
        1 => format!("<rect x=\"10\" width=\"10\" height=\"26\" fill=\"{second}\"/>"),
        2 => format!("<rect width=\"20\" height=\"13\" fill=\"{second}\"/>"),
        3 => format!("<path d=\"M0,0H20V20L0,0\" fill=\"{second}\"/>"),
        4 => format!("<path d=\"M-2,20L10,8L22,20\" fill=\"none\" stroke=\"{second}\" stroke-width=\"5\"/>"),
        5 => format!("<path d=\"M0,0L20,24M20,0L0,24\" stroke=\"{second}\" stroke-width=\"4\"/>"),
        _ => String::new(),
    };
    let sym = match (hash3(rid, 3, 77) * 6.0) as usize % 6 {
        0 => {
            let mut d = String::new();
            for k in 0..10 {
                let (r, a) = (if k % 2 == 0 { 5.0 } else { 2.2 }, -std::f64::consts::FRAC_PI_2 + k as f64 * std::f64::consts::PI / 5.0);
                d += &format!("{}{:.1},{:.1}", if k == 0 { "M" } else { "L" }, 10.0 + r * a.cos(), 12.0 + r * a.sin());
            }
            format!("<path d=\"{d}z\" fill=\"{charge}\"/>")
        }
        1 => format!("<path d=\"M13,6A6,6 0 1,0 13,18A4.6,4.6 0 1,1 13,6z\" fill=\"{charge}\"/>"),
        2 => format!("<path d=\"M5,19V9h2v2h2V9h2v2h2V9h2v10z\" fill=\"{charge}\"/>"),
        3 => format!("<circle cx=\"10\" cy=\"10\" r=\"4.6\" fill=\"{charge}\"/><path d=\"M10,13V20\" stroke=\"{charge}\" stroke-width=\"2\"/>"),
        4 => format!("<circle cx=\"10\" cy=\"12\" r=\"3.2\" fill=\"{charge}\"/><path d=\"M10,5V8M10,16V19M3,12H6M14,12H17M5,7L7,9M15,7L13,9M5,17L7,15M15,17L13,15\" stroke=\"{charge}\" stroke-width=\"1.3\"/>"),
        _ => format!("<path d=\"M8,5h4v5h5v4h-5v6h-4v-6h-5v-4h5z\" fill=\"{charge}\"/>"),
    };
    format!("<clipPath id=\"arm{rid}\"><path d=\"M0,0H20V13Q20,22 10,26Q0,22 0,13Z\"/></clipPath><path d=\"M0,0H20V13Q20,22 10,26Q0,22 0,13Z\" fill=\"{}\"/><g clip-path=\"url(#arm{rid})\">{shape}{sym}</g><path d=\"M0,0H20V13Q20,22 10,26Q0,22 0,13Z\" fill=\"none\" stroke=\"{INK}\" stroke-width=\"1.3\"/>", hexs(field))
}

/// The lines between realms, each in its realm's colour, on the land only.
fn borders(cells: &[Sample], land: &Field, (gw, gh): (usize, usize), present: &[i64], colours: &std::collections::BTreeMap<i64, [f64; 3]>, (gx, gy): (&[f64], &[f64])) -> String {
    if present.len() < 2 {
        return String::new();
    }
    let mut out = String::from("<g class=\"l-borders\" clip-path=\"url(#sheet)\" fill=\"none\" stroke-linejoin=\"round\" stroke-linecap=\"round\">");
    let mut all = String::new();
    let mut coloured = String::new();
    for &rid in present.iter().take(24) {
        let mut v: Vec<f64> = cells.iter().zip(&land.v).map(|(c, &l)| if c.owner == rid || l < 0.5 { 1.0 } else { 0.0 }).collect();
        blur(&mut v, gh, gw, 2);
        let lines = contours_on(&Field { h: gh, w: gw, v }, 0.5, gx, gy);
        let d: String = lines.iter().filter(|l| l.len() >= 4).map(|l| d_of(&chaikin(l, 1))).collect();
        if d.is_empty() {
            continue;
        }
        let c = colours.get(&rid).copied().unwrap_or([90.0, 40.0, 110.0]);
        let dark = [c[0] * 0.7, c[1] * 0.7, c[2] * 0.7];
        all += &d;
        coloured += &format!("<path d=\"{d}\" stroke=\"#{:02x}{:02x}{:02x}\" stroke-width=\"1.8\" stroke-dasharray=\"7 4\" opacity=\"0.9\"/>", dark[0] as u8, dark[1] as u8, dark[2] as u8);
    }
    if all.is_empty() {
        return String::new();
    }
    out += &format!("<path d=\"{all}\" stroke=\"#fff7df\" stroke-width=\"4.2\" opacity=\"0.55\"/>");
    out + &coloured + "</g>"
}

/// A realm's name in spaced capitals over the middle of its land, when it holds enough of the picture.
fn realm_labels(cells: &[Sample], (gw, gh): (usize, usize), present: &[i64], names: &std::collections::BTreeMap<i64, String>) -> String {
    let mut out = String::from("<g class=\"l-realms\" fill=\"#3b2c1d\" font-style=\"italic\" text-anchor=\"middle\" opacity=\"0.62\">");
    let total = (gw * gh) as f64;
    for &rid in present {
        let Some(name) = names.get(&rid) else { continue };
        let own: Vec<usize> = (0..cells.len()).filter(|&k| cells[k].owner == rid && cells[k].land > 0.5).collect();
        let frac = own.len() as f64 / total;
        if frac < 0.012 {
            continue;
        }
        let (mut sx, mut sy) = (0.0, 0.0);
        for &k in &own { sx += (k % gw) as f64; sy += (k / gw) as f64; }
        let (cx, cy) = (sx / own.len() as f64, sy / own.len() as f64);
        // (the cell of the realm nearest its middle)
        let k = *own.iter().min_by(|&&a, &&b| (((a % gw) as f64 - cx).powi(2) + ((a / gw) as f64 - cy).powi(2)).total_cmp(&(((b % gw) as f64 - cx).powi(2) + ((b / gw) as f64 - cy).powi(2)))).unwrap();
        let size = (17.0 + 60.0 * frac.sqrt()).min(44.0);
        let upper = name.to_uppercase().replace('&', "&amp;").replace('<', "&lt;");
        let fit = ((gw as f64 * CELL * 0.8) / (upper.chars().count() as f64 * size * 0.8)).min(1.0);
        out += &format!("<text x=\"{:.1}\" y=\"{:.1}\" font-size=\"{:.1}\" letter-spacing=\"{:.1}\" stroke=\"#f4ecd2\" stroke-width=\"{:.1}\" paint-order=\"stroke\">{upper}</text>",
            MARGIN + (k % gw) as f64 * CELL, MARGIN + (k / gw) as f64 * CELL, size * fit, size * 0.22 * fit, size * 0.12);
    }
    out + "</g>"
}

/// Ruins: a broken wall, with the name of the town that stood there in the small windows.
fn ruins(e: &Engine, f: &Frame, map: &Mapping, (pw, ph): (f64, f64), win: &Window) -> String {
    let book = e.book();
    let living: std::collections::BTreeSet<usize> = f.towns.iter().map(|t| t.id).collect();
    let w = &e.world;
    let (mut icons, mut names) = (String::new(), String::new());
    let mut n = 0;
    for (i, t) in e.settlements.towns.iter().enumerate() {
        if t.founded > f.year || living.contains(&i) || f.ground.drowned.get(t.row).copied().unwrap_or(false) {
            continue;
        }
        let (x, y) = map.at(w.lat[t.row], w.lon[t.row]);
        if x < MARGIN + 14.0 || x > pw - MARGIN - 14.0 || y < MARGIN + 14.0 || y > ph - MARGIN - 14.0 {
            continue;
        }
        let fell = if e.realms.enabled {
            book.by_town.get(&i).is_some_and(|l| l.iter().map(|&k| &book.log[k]).any(|a| a["kind"] == "abandoned" && a["year"].as_i64().is_some_and(|y| y <= f.year)))
        } else {
            0 <= t.abandoned && t.abandoned <= f.year
        };
        if !fell || n >= 80 {
            continue;
        }
        n += 1;
        icons += &format!("<path d=\"M{:.1},{:.1}v-5l2,-3h3v3l2,-1v6zM{:.1},{:.1}h3v-4l2,1v3z\" fill=\"#a69e8f\" stroke=\"{INK}\" stroke-width=\"0.9\"/><path d=\"M{:.1},{:.1}h2M{:.1},{:.1}h2\" stroke=\"{INK}\" stroke-width=\"1.4\"/>",
            x - 8.0, y + 4.0, x + 1.0, y + 4.0, x - 11.0, y + 6.0, x + 7.0, y + 6.0);
        if win.width_km <= 3000.0 {
            if let Some(name) = e.town_names.get(i).and_then(|n| n.as_ref()).map(|n| n.name.as_str()).filter(|n| !n.is_empty()) {
                names += &format!("<text x=\"{x:.1}\" y=\"{:.1}\" font-size=\"10.5\" text-anchor=\"middle\" font-style=\"italic\" fill=\"#5e5240\" stroke=\"#f4ecd2\" stroke-width=\"2.6\" paint-order=\"stroke\">{}</text>", y + 17.0, name.replace('&', "&amp;").replace('<', "&lt;"));
            }
        }
    }
    format!("<g class=\"l-ruins\" clip-path=\"url(#sheet)\">{icons}{names}</g>")
}

/// Mines: crossed picks before a dark adit, where the year's mining is, one to a patch of ground.
fn mines(f: &Frame, e: &Engine, map: &Mapping, (pw, ph): (f64, f64), win: &Window) -> String {
    let Some((_, output)) = &f.mining else { return String::new() };
    if win.width_km > 4000.0 {
        return String::new();
    }
    let w = &e.world;
    let mut seen = std::collections::BTreeSet::new();
    let mut out = String::from("<g class=\"l-mines\" clip-path=\"url(#sheet)\">");
    let mut rows: Vec<usize> = (0..output.len().min(w.size)).filter(|&r| output[r] >= 40).collect();
    rows.sort_by_key(|&r| std::cmp::Reverse(output[r]));
    for r in rows.into_iter().take(4000) {
        let (x, y) = map.at(w.lat[r], w.lon[r]);
        if x < MARGIN + 12.0 || x > pw - MARGIN - 12.0 || y < MARGIN + 12.0 || y > ph - MARGIN - 12.0 || f.ground.drowned[r] {
            continue;
        }
        if !seen.insert(((x / 26.0) as i64, (y / 26.0) as i64)) || seen.len() > 40 {
            continue;
        }
        out += &format!("<path d=\"M{:.1},{:.1}a5.5,5.5 0 0,1 11,0z\" fill=\"#3d3128\" stroke=\"{INK}\" stroke-width=\"0.9\"/><path d=\"M{:.1},{:.1}l9,-8M{:.1},{:.1}l-9,-8\" stroke=\"{INK}\" stroke-width=\"1.8\" stroke-linecap=\"round\"/>", x - 5.5, y + 3.0, x - 1.0, y - 3.0, x + 1.0, y - 3.0);
    }
    out + "</g>"
}

/// The volcanoes standing on the picture: their feet, in drawing units.
fn vent_points(e: &Engine, f: &Frame, map: &Mapping, (pw, ph): (f64, f64)) -> Vec<P> {
    let w = &e.world;
    e.events
        .vents
        .iter()
        .filter(|&&v| !f.ground.drowned.get(v).copied().unwrap_or(true))
        .map(|&v| map.at(w.lat[v], w.lon[v]))
        .filter(|&(x, y)| !(x < MARGIN + 16.0 || x > pw - MARGIN - 16.0 || y < MARGIN + 36.0 || y > ph - MARGIN - 12.0))
        .collect()
}

/// The scale of a volcano (1 = 20 units wide): about as wide as the mountains of the same picture, so it stands among them.
fn vent_scale(km_unit: f64) -> f64 {
    (peak_spacing(km_unit) * 1.1 / 20.0).clamp(1.4, 8.0)
}

/// Volcanoes, each a cone at a vent that the sea has not drowned; mountains and trees keep clear of them (see `symbols`).
fn volcanoes(vents: &[P], km_unit: f64) -> String {
    let mut used = crate::symbols::Used::default();
    let out: String = vents.iter().map(|&(x, y)| used.tag("volcano", 0, vent_scale(km_unit), x, y + 6.0)).collect();
    if out.is_empty() { String::new() } else { format!("<g class=\"l-volcanoes\" clip-path=\"url(#sheet)\">{}{out}</g>", used.defs()) }
}

/// A plate of what the colours and signs mean, at the top right: the realms in the picture, then the signs in use.
fn legend(present: &[i64], colours: &std::collections::BTreeMap<i64, [f64; 3]>, names: &std::collections::BTreeMap<i64, String>, (pw, ph): (f64, f64), f: &Frame, win: &Window) -> String {
    let _ = ph;
    let mut rows: Vec<String> = Vec::new();
    let mut widest = 120.0f64;
    for &rid in present.iter().take(8) {
        let (Some(name), Some(c)) = (names.get(&rid), colours.get(&rid)) else { continue };
        widest = widest.max(name.chars().count() as f64 * 7.3 + 34.0);
        rows.push(format!("<g transform=\"translate(0 -15) scale(0.85)\">{}</g><text x=\"26\" y=\"-2\" font-size=\"13\" fill=\"{INK}\">{}</text>",
            arms(rid, *c), name.replace('&', "&amp;").replace('<', "&lt;")));
    }
    let mut signs: Vec<(&str, String)> = Vec::new();
    signs.push(("town", "<circle cx=\"9\" cy=\"-4\" r=\"5\" fill=\"#d9c9a0\" stroke=\"#3b2c1d\" stroke-width=\"1.2\"/>".into()));
    signs.push(("road", "<path d=\"M0,-4h18\" stroke=\"#f1e6c4\" stroke-width=\"3\"/><path d=\"M0,-6.5h18M0,-1.5h18\" stroke=\"#3b2c1d\" stroke-width=\"0.7\" opacity=\"0.6\"/>".into()));
    signs.push(("river", "<path d=\"M0,-4q5,-5 9,0t9,0\" fill=\"none\" stroke=\"#6fa9c4\" stroke-width=\"2.4\"/>".into()));
    if f.mining.is_some() && win.width_km <= 4000.0 {
        signs.push(("mine", "<path d=\"M4,0a5,5 0 0,1 10,0z\" fill=\"#3d3128\"/><path d=\"M3,-9l12,9\" stroke=\"#3b2c1d\" stroke-width=\"1.5\"/>".into()));
    }
    signs.push(("ruin", "<path d=\"M2,0v-5l2,-3h3v3l2,-1v6z\" fill=\"#a69e8f\" stroke=\"#3b2c1d\" stroke-width=\"0.9\"/>".into()));
    if present.len() >= 2 {
        signs.push(("border", "<path d=\"M0,-4h18\" stroke=\"#5b2a6e\" stroke-width=\"1.8\" stroke-dasharray=\"7 4\"/>".into()));
    }
    for (label, _) in &signs {
        widest = widest.max(label.len() as f64 * 7.3 + 34.0);
    }
    let rh = 23.0;
    let height = 16.0 + (rows.len() + signs.len()) as f64 * rh + if rows.is_empty() { 0.0 } else { 6.0 };
    let (x0, y0) = (pw - MARGIN - 18.0 - widest - 16.0, MARGIN + 18.0);
    let mut out = format!("<g class=\"l-legend\" transform=\"translate({x0:.1} {y0:.1})\"><rect width=\"{:.1}\" height=\"{height:.1}\" rx=\"6\" fill=\"#efe2bf\" stroke=\"{INK}\" stroke-width=\"1.6\" opacity=\"0.94\"/>", widest + 16.0);
    let mut y = 22.0;
    for row in &rows {
        out += &format!("<g transform=\"translate(10 {y:.1})\">{row}</g>");
        y += rh;
    }
    if !rows.is_empty() {
        out += &format!("<path d=\"M10,{:.1}h{:.1}\" stroke=\"{INK}\" stroke-width=\"0.6\" opacity=\"0.5\"/>", y - 9.0, widest - 4.0);
        y += 6.0;
    }
    for (label, glyph) in &signs {
        out += &format!("<g transform=\"translate(10 {y:.1})\">{glyph}<text x=\"26\" y=\"0\" font-size=\"13\" fill=\"{INK}\">{label}</text></g>");
        y += rh;
    }
    out + "</g>"
}

/// The frame, title, scale and compass.
fn furniture(win: &Window, pw: f64, ph: f64, mw: f64, mh: f64, title: &str) -> String {
    let mut out = String::new();
    out += &format!("<rect x=\"{MARGIN}\" y=\"{MARGIN}\" width=\"{mw:.1}\" height=\"{mh:.1}\" fill=\"none\" stroke=\"{INK}\" stroke-width=\"3\"/>");
    out += &format!("<rect x=\"{:.1}\" y=\"{:.1}\" width=\"{:.1}\" height=\"{:.1}\" fill=\"none\" stroke=\"{INK}\" stroke-width=\"1\"/>", MARGIN - 9.0, MARGIN - 9.0, mw + 18.0, mh + 18.0);
    // the title, on a plate
    let (lat, lon) = (win.lat, win.lon);
    let sub = format!("year {} · {:.0}°{} {:.0}°{} · {} km across", win.year, lat.abs(), if lat >= 0.0 { "N" } else { "S" }, lon.abs(), if lon >= 0.0 { "E" } else { "W" }, win.width_km.round());
    out += &format!("<g class=\"l-title\" transform=\"translate({:.1} {:.1})\"><rect width=\"{:.1}\" height=\"62\" rx=\"6\" fill=\"#efe2bf\" stroke=\"{INK}\" stroke-width=\"2\" opacity=\"0.95\"/><text x=\"16\" y=\"32\" font-size=\"26\" fill=\"{INK}\">{}</text><text x=\"16\" y=\"52\" font-size=\"14\" fill=\"{INK}\">{sub}</text></g>", MARGIN + 18.0, MARGIN + 18.0, 250.0_f64.max(sub.chars().count() as f64 * 7.6 + 32.0).max(title.chars().count() as f64 * 14.5 + 32.0), title.replace('&', "&amp;").replace('<', "&lt;"));
    // the scale: a round number of km, about a fifth of the width
    let target = win.width_km / 5.0;
    let pow = 10f64.powf(target.log10().floor());
    let km = [1.0, 2.0, 5.0, 10.0].iter().map(|m| m * pow).filter(|&k| k <= target * 1.2).fold(pow, f64::max);
    let len = km / win.width_km * mw;
    let (x0, y0) = (MARGIN + 28.0, ph - MARGIN - 34.0);
    out += &format!("<g class=\"l-scale\"><rect x=\"{:.1}\" y=\"{:.1}\" width=\"{:.1}\" height=\"40\" rx=\"4\" fill=\"#efe2bf\" opacity=\"0.9\"/>", x0 - 12.0, y0 - 18.0, len + 24.0);
    out += &format!("<path d=\"M{x0:.1},{y0:.1}h{len:.1}M{x0:.1},{:.1}v{:.1}M{:.1},{:.1}v{:.1}\" stroke=\"{INK}\" stroke-width=\"2\" fill=\"none\"/>", y0 - 5.0, 10.0, x0 + len, y0 - 5.0, 10.0);
    out += &format!("<text x=\"{:.1}\" y=\"{:.1}\" font-size=\"13\" text-anchor=\"middle\" fill=\"{INK}\">{} km</text></g>", x0 + len / 2.0, y0 + 14.0, km);
    // a compass, north up
    let (cx, cy, r) = (pw - MARGIN - 70.0, ph - MARGIN - 70.0, 40.0);
    out += &format!("<g class=\"l-compass\" transform=\"translate({cx:.1} {cy:.1})\"><circle r=\"{:.1}\" fill=\"#efe2bf\" opacity=\"0.85\"/><circle r=\"{r}\" fill=\"none\" stroke=\"{INK}\" stroke-width=\"1.2\"/><path d=\"M0,-{r}L7,0L0,{r}L-7,0Z\" fill=\"{INK}\" opacity=\"0.8\"/><path d=\"M-{r},0L0,7L{r},0L0,-7Z\" fill=\"#8a7a5a\" opacity=\"0.8\"/><path d=\"M0,-{r}L7,0L-7,0Z\" fill=\"#a43a2a\"/><text y=\"-{:.1}\" font-size=\"16\" text-anchor=\"middle\" fill=\"{INK}\">N</text></g>", r + 12.0, r + 6.0);
    out
}
