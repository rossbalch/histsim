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

pub struct Window {
    pub lat: f64,
    pub lon: f64,
    pub width_km: f64,
    pub portrait: bool,
    pub year: i64,
}

/// Draw the region map of a window.
pub fn draw(e: &Engine, win: &Window) -> Result<String, String> {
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
    let (mut temp_r, mut rain_r, mut relief_r) = (raster_of(&cell_of, &row_of, &w.temp_year), raster_of(&cell_of, &row_of, &w.rain_year), raster_of(&cell_of, &row_of, &w.relief_m));
    // (sea pixels hold nothing: let the land's numbers spread a little before blurring so the shore is not pulled to zero)
    for v in [&mut temp_r, &mut rain_r, &mut relief_r] {
        blur(v, eh, ew, 3);
    }
    let sea_mean = |v: &[f64]| -> f64 { let (mut s, mut n) = (0.0, 0.0); for (x, &l) in v.iter().zip(&land_r) { if l > 0.5 { s += x; n += 1.0; } } if n > 0.0 { s / n } else { 0.0 } };
    let _ = sea_mean(&temp_r);
    // where each cell of the picture lies, and what the raster says there, with the finer land made of noise
    struct Sample {
        elev: f64,
        land: f64,
        lake: f64,
        temp: f64,
        rain: f64,
        wet: f64,
    }
    let samples: Vec<Sample> = (0..gw * gh)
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
            Sample { elev, land, lake, temp: bilinear(&temp_r, eh, ew, wla, wlo), rain: bilinear(&rain_r, eh, ew, wla, wlo), wet: fbm(u, 60.0, 2) }
        })
        .collect();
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
    svg.push(furniture(win, pw, ph, mw, mh));
    svg.push("</svg>".to_string());
    Ok(svg.join("\n"))
}

/// The frame, title, scale and compass.
fn furniture(win: &Window, pw: f64, ph: f64, mw: f64, mh: f64) -> String {
    let mut out = String::new();
    out += &format!("<rect x=\"{MARGIN}\" y=\"{MARGIN}\" width=\"{mw:.1}\" height=\"{mh:.1}\" fill=\"none\" stroke=\"{INK}\" stroke-width=\"3\"/>");
    out += &format!("<rect x=\"{:.1}\" y=\"{:.1}\" width=\"{:.1}\" height=\"{:.1}\" fill=\"none\" stroke=\"{INK}\" stroke-width=\"1\"/>", MARGIN - 9.0, MARGIN - 9.0, mw + 18.0, mh + 18.0);
    // the title, on a plate
    let (lat, lon) = (win.lat, win.lon);
    let sub = format!("year {} · {:.0}°{} {:.0}°{} · {} km across", win.year, lat.abs(), if lat >= 0.0 { "N" } else { "S" }, lon.abs(), if lon >= 0.0 { "E" } else { "W" }, win.width_km.round());
    out += &format!("<g class=\"l-title\" transform=\"translate({:.1} {:.1})\"><rect width=\"{:.1}\" height=\"62\" rx=\"6\" fill=\"#efe2bf\" stroke=\"{INK}\" stroke-width=\"2\" opacity=\"0.95\"/><text x=\"16\" y=\"32\" font-size=\"26\" fill=\"{INK}\">Region map</text><text x=\"16\" y=\"52\" font-size=\"14\" fill=\"{INK}\">{sub}</text></g>", MARGIN + 18.0, MARGIN + 18.0, 250.0_f64.max(sub.chars().count() as f64 * 7.6 + 32.0));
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
