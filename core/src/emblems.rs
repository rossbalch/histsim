//! Emblems drawn in code, as SVG: the arms of realms (culture.rs) as shields, banners and small badges, and the signs
//! of faiths as roundels (legacy/python/histsim/emblems.py). The same arms always draw the same picture.
//!
//! Arms are JSON as culture keeps them: {"field", "division", "field2", "charge": {"kind", "tint", "count"}, "chief",
//! "quarter", "border", "mark"}. Charges are drawn in a box from -1 to 1 (y down).

use std::f64::consts::PI;

use serde_json::Value;

pub const INK: &str = "#1d1a16";

fn n(v: f64) -> String {
    let s = format!("{v:.2}");
    let s = s.trim_end_matches('0');
    let s = s.trim_end_matches('.');
    if s == "-0" { "0".into() } else { s.to_string() }
}

fn uid(kind: &str, parts: &str) -> String {
    let mut crc = 0xFFFF_FFFFu32;
    for &b in kind.as_bytes().iter().chain(parts.as_bytes()) {
        crc ^= u32::from(b);
        for _ in 0..8 {
            crc = if crc & 1 != 0 { (crc >> 1) ^ 0xEDB8_8320 } else { crc >> 1 };
        }
    }
    format!("e{:08x}", !crc)
}

fn esc(s: &str) -> String {
    s.replace('&', "&amp;").replace('<', "&lt;").replace('>', "&gt;").replace('"', "&quot;")
}

/// A tincture's colour (unknown ones are silver, as in the tables).
pub fn tint(name: &str) -> &'static str {
    match name {
        "gold" => "#d9a92e",
        "silver" => "#eeeae0",
        "white" => "#efe9dc",
        "undyed" | "" => "#eeeae0",
        other => crate::culture::dye_colour(other).unwrap_or("#eeeae0"),
    }
}

fn pts(points: &[(f64, f64)]) -> String {
    points.iter().map(|(x, y)| format!("{},{}", n(*x), n(*y))).collect::<Vec<_>>().join(" ")
}

fn star4(x: f64, y: f64, r: f64) -> String {
    let p: Vec<(f64, f64)> = (0..8)
        .map(|k| {
            let a = PI / 4.0 * k as f64 - PI / 2.0;
            let rr = if k % 2 == 0 { r } else { r * 0.28 };
            (x + rr * a.cos(), y + rr * a.sin())
        })
        .collect();
    format!("<polygon points=\"{}\"/>", pts(&p))
}

fn rays(count: usize, r0: f64, r1: f64, half: f64) -> String {
    (0..count)
        .map(|k| {
            let a = 2.0 * PI * k as f64 / count as f64;
            let (b, c) = (a - half, a + half);
            format!("<polygon points=\"{}\"/>", pts(&[(r0 * b.cos(), r0 * b.sin()), (r1 * a.cos(), r1 * a.sin()), (r0 * c.cos(), r0 * c.sin())]))
        })
        .collect()
}

fn line(d: &str, w: f64) -> String {
    format!("<path d=\"{d}\" fill=\"none\" stroke=\"currentColor\" stroke-opacity=\"1\" stroke-width=\"{}\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/>", n(w))
}

fn cloud(y: f64) -> String {
    format!(
        "<path d=\"M-0.85,{} Q-0.95,{} -0.55,{} Q-0.5,{} -0.05,{} Q0.25,{} 0.55,{} Q0.95,{} 0.88,{} Z\"/>",
        n(y + 0.3), n(y - 0.1), n(y - 0.1), n(y - 0.55), n(y - 0.45), n(y - 0.75), n(y - 0.35), n(y - 0.3), n(y + 0.3)
    )
}

fn wavy(y: f64, w: f64, first: &str) -> String {
    let _ = first;
    line(&format!("M-0.95,{} Q-0.72,{} -0.48,{} T0,{} T0.48,{} T0.95,{}", n(y), n(y - 0.3), n(y), n(y), n(y), n(y)), w)
}

/// The shape of a charge, in a box -1..1, for a field colour `f`.
fn shape(kind: &str, f: &str) -> String {
    match kind {
        "flame" => format!("<path d=\"M0,-1 C0.3,-0.6 0.72,-0.35 0.62,0.25 C0.56,0.7 0.25,0.95 0,0.95 C-0.3,0.95 -0.6,0.7 -0.62,0.25 C-0.64,-0.1 -0.38,-0.22 -0.3,-0.58 C-0.12,-0.36 -0.05,-0.3 0,-0.42 C0.02,-0.65 -0.05,-0.8 0,-1 Z\"/><path d=\"M0,0.85 C-0.25,0.85 -0.32,0.55 -0.2,0.3 C-0.1,0.45 0,0.35 0.02,0.1 C0.25,0.35 0.3,0.6 0.2,0.75 C0.13,0.83 0.07,0.85 0,0.85 Z\" fill=\"{f}\" stroke=\"none\"/>"),
        "burning peak" => format!("<path d=\"M-0.95,0.9 L-0.22,-0.25 L-0.08,-0.12 L0.05,-0.3 L0.95,0.9 Z\"/><path d=\"M-0.05,-0.42 C-0.25,-0.6 -0.1,-0.75 -0.05,-0.98 C0.1,-0.8 0.25,-0.7 0.12,-0.45 Z\"/><path d=\"M0.2,-0.5 C0.15,-0.62 0.25,-0.7 0.3,-0.82 C0.4,-0.68 0.38,-0.56 0.28,-0.46 Z\"/><path d=\"M-0.4,0.9 L-0.12,0.2 L0.05,0.55 L0.15,0.15 L0.45,0.9 Z\" fill=\"{f}\" stroke=\"none\" opacity=\"0.35\"/>"),
        "standing stone" => format!("<path d=\"M-0.32,0.82 L-0.38,-0.55 Q-0.3,-0.95 0.05,-0.95 Q0.36,-0.92 0.36,-0.5 L0.3,0.82 Z\"/><rect x=\"-0.85\" y=\"0.8\" width=\"1.7\" height=\"0.14\" rx=\"0.05\"/><path d=\"M-0.12,-0.45 L0.1,-0.45 M-0.12,-0.15 L0.12,-0.15\" stroke=\"{f}\" stroke-width=\"0.07\" fill=\"none\"/>"),
        "gusts" => [-0.5, 0.0, 0.5].iter().map(|&y| line(&format!("M-0.9,{} C-0.55,{} -0.25,{} 0.1,{} S0.6,{} 0.9,{}", n(y), n(y - 0.3), n(y + 0.25), n(y), n(y - 0.28), n(y - 0.05)), 0.15)).collect(),
        "sun" => rays(10, 0.5, 0.98, 0.19) + "<circle r=\"0.48\"/>",
        "full moon" => format!("<circle r=\"0.88\" fill=\"none\" stroke=\"currentColor\" stroke-opacity=\"1\" stroke-width=\"0.09\"/><circle r=\"0.66\"/><circle cx=\"-0.2\" cy=\"-0.15\" r=\"0.13\" fill=\"{f}\" stroke=\"none\" opacity=\"0.25\"/><circle cx=\"0.22\" cy=\"0.2\" r=\"0.09\" fill=\"{f}\" stroke=\"none\" opacity=\"0.25\"/>"),
        "stars" => {
            let spots = [(-0.55, -0.5, 0.36), (0.25, -0.62, 0.26), (0.62, 0.05, 0.32), (-0.1, 0.18, 0.4), (-0.6, 0.66, 0.24)];
            "<path d=\"M-0.55,-0.5 L0.25,-0.62 L0.62,0.05 L-0.1,0.18 L-0.6,0.66\" fill=\"none\" stroke=\"currentColor\" stroke-opacity=\"1\" stroke-width=\"0.04\" opacity=\"0.7\"/>".to_string()
                + &spots.iter().map(|&(x, y, r)| star4(x, y, r)).collect::<String>()
        }
        "horn" => format!("<path d=\"M-0.75,0.7 C-0.65,-0.1 0,-0.72 0.85,-0.72 L0.85,-0.38 C0.2,-0.38 -0.3,0.1 -0.42,0.78 Z\"/><path d=\"M-0.05,-0.3 L0.1,-0.05 M0.35,-0.62 L0.42,-0.35\" stroke=\"{f}\" stroke-width=\"0.08\" fill=\"none\"/>"),
        "bird" => "<path d=\"M-1,-0.3 Q-0.55,-0.62 -0.12,-0.08 Q0,-0.2 0.12,-0.08 Q0.55,-0.62 1,-0.3 Q0.55,-0.18 0.18,0.25 L0.28,0.7 L0,0.52 L-0.28,0.7 L-0.18,0.25 Q-0.55,-0.18 -1,-0.3 Z\"/><circle cy=\"-0.14\" r=\"0.14\"/>".into(),
        "hound" => "<path d=\"M-0.72,-0.05 Q-0.3,-0.22 0.35,-0.15 L0.5,-0.42 L0.62,-0.5 L0.9,-0.42 L0.95,-0.3 L0.7,-0.22 L0.6,0.05 Q0.55,0.15 0.5,0.18 L0.62,0.62 L0.5,0.64 L0.36,0.22 L-0.35,0.2 L-0.5,0.64 L-0.62,0.62 L-0.58,0.12 Q-0.8,0.02 -0.95,-0.45 Q-0.8,-0.15 -0.72,-0.05 Z\"/><path d=\"M0.55,-0.45 L0.52,-0.68 L0.66,-0.48 Z\"/>".into(),
        "snake" => line("M-0.55,0.85 C0.75,0.7 0.65,0.15 0,0.05 S-0.7,-0.55 0.3,-0.72", 0.2) + &format!("<ellipse cx=\"0.42\" cy=\"-0.74\" rx=\"0.2\" ry=\"0.13\"/><circle cx=\"0.47\" cy=\"-0.77\" r=\"0.04\" fill=\"{f}\" stroke=\"none\"/>"),
        "fish" => format!("<path d=\"M-0.85,0 Q-0.25,-0.55 0.45,0 Q-0.25,0.55 -0.85,0 Z\"/><path d=\"M0.38,0 L0.92,-0.4 L0.8,0 L0.92,0.4 Z\"/><circle cx=\"-0.55\" cy=\"-0.06\" r=\"0.06\" fill=\"{f}\" stroke=\"none\"/><path d=\"M-0.3,-0.28 Q-0.2,0 -0.3,0.28\" stroke=\"{f}\" stroke-width=\"0.05\" fill=\"none\"/>"),
        "tree" => "<rect x=\"-0.11\" y=\"0.05\" width=\"0.22\" height=\"0.85\"/><circle cx=\"0\" cy=\"-0.42\" r=\"0.45\"/><circle cx=\"-0.4\" cy=\"-0.08\" r=\"0.35\"/><circle cx=\"0.4\" cy=\"-0.08\" r=\"0.35\"/><rect x=\"-0.6\" y=\"0.86\" width=\"1.2\" height=\"0.1\" rx=\"0.04\"/>".into(),
        "flower" => (0..6).map(|k| format!("<ellipse cx=\"0\" cy=\"-0.5\" rx=\"0.24\" ry=\"0.42\" transform=\"rotate({})\"/>", k * 60)).collect::<String>() + &format!("<circle r=\"0.24\" fill=\"{f}\"/><circle r=\"0.13\"/>"),
        "bone" => "<g transform=\"rotate(-35)\"><rect x=\"-0.62\" y=\"-0.11\" width=\"1.24\" height=\"0.22\"/><circle cx=\"-0.68\" cy=\"-0.15\" r=\"0.17\"/><circle cx=\"-0.68\" cy=\"0.15\" r=\"0.17\"/><circle cx=\"0.68\" cy=\"-0.15\" r=\"0.17\"/><circle cx=\"0.68\" cy=\"0.15\" r=\"0.17\"/></g>".into(),
        "drop" => format!("<path d=\"M0,-0.95 C0.28,-0.45 0.6,-0.05 0.6,0.32 A0.6,0.6 0 0 1 -0.6,0.32 C-0.6,-0.05 -0.28,-0.45 0,-0.95 Z\"/><path d=\"M-0.32,0.3 Q-0.3,0.6 -0.05,0.7\" stroke=\"{f}\" stroke-width=\"0.07\" fill=\"none\" opacity=\"0.6\"/>"),
        "heart" => "<path d=\"M0,0.85 C-0.5,0.45 -0.9,0.1 -0.9,-0.3 C-0.9,-0.75 -0.3,-0.9 0,-0.45 C0.3,-0.9 0.9,-0.75 0.9,-0.3 C0.9,0.1 0.5,0.45 0,0.85 Z\"/>".into(),
        "hand" => {
            let fingers: String = [(-0.42, -0.62, 0.75), (-0.18, -0.85, 0.95), (0.06, -0.8, 0.9), (0.3, -0.6, 0.7)]
                .iter()
                .map(|&(x, y, h)| format!("<rect x=\"{}\" y=\"{}\" width=\"0.2\" height=\"{}\" rx=\"0.1\"/>", n(x), n(y), n(h)))
                .collect();
            fingers + "<path d=\"M-0.45,-0.05 L0.5,-0.05 L0.48,0.45 Q0.4,0.9 0,0.9 Q-0.42,0.9 -0.45,0.45 Z\"/><path d=\"M-0.42,0.35 L-0.8,-0.1 Q-0.78,-0.25 -0.62,-0.2 L-0.35,0.05 Z\"/>"
        }
        "eye" => format!("<path d=\"M-0.95,0 Q0,-0.75 0.95,0 Q0,0.75 -0.95,0 Z\"/><circle r=\"0.34\" fill=\"{f}\" stroke=\"none\"/><circle r=\"0.18\"/><path d=\"M-0.7,-0.45 Q0,-0.95 0.7,-0.45\" fill=\"none\" stroke=\"currentColor\" stroke-opacity=\"1\" stroke-width=\"0.08\"/>"),
        "river" => line("M-0.35,-0.95 C0.45,-0.6 -0.45,-0.25 0.1,0.05 S0.45,0.55 -0.1,0.95", 0.3),
        "peaks" => format!("<path d=\"M-0.98,0.75 L-0.5,-0.2 L-0.25,0.2 L0,-0.75 L0.28,0.15 L0.5,-0.25 L0.98,0.75 Z\"/><path d=\"M-0.12,-0.38 L0,-0.75 L0.12,-0.38 L0.04,-0.45 L0,-0.36 L-0.05,-0.45 Z\" fill=\"{f}\" stroke=\"none\"/>"),
        "salt" => [(0.0, -0.5, 0.42), (-0.48, 0.38, 0.38), (0.48, 0.38, 0.38)]
            .iter()
            .map(|&(x, y, r)| format!("<polygon points=\"{}\"/>", pts(&[(x, y - r), (x + r * 0.8, y), (x, y + r), (x - r * 0.8, y)])))
            .collect(),
        "snow crystal" => {
            let mut out: Vec<String> = Vec::new();
            for k in 0..6 {
                let a = PI / 3.0 * k as f64 - PI / 2.0;
                let (ca, sa) = (a.cos(), a.sin());
                out.push(format!("M0,0 L{},{}", n(0.92 * ca), n(0.92 * sa)));
                for (at, side) in [(0.55, 0.28), (0.3, 0.18)] {
                    let (px, py) = (at * ca, at * sa);
                    for s in [-1.0, 1.0] {
                        let b = a + s * PI / 4.0;
                        out.push(format!("M{},{} L{},{}", n(px), n(py), n(px + side * b.cos()), n(py + side * b.sin())));
                    }
                }
            }
            line(&out.join(" "), 0.1)
        }
        "cloud" => cloud(0.0),
        "rain" => cloud(-0.3) + &[-0.5, -0.15, 0.2, 0.55].iter().map(|&x| line(&format!("M{},0.15 L{},0.8", n(x), n(x - 0.18)), 0.09)).collect::<String>(),
        "sheaf" => {
            let xs = [-0.5, -0.25, 0.0, 0.25, 0.5];
            let stalks: String = xs.iter().map(|&x| line(&format!("M{},0.92 Q0,0.27 {},-0.38", n(x * 0.8), n(x)), 0.07)).collect();
            let ears: String = xs.iter().map(|&x| format!("<ellipse cx=\"{}\" cy=\"-0.6\" rx=\"0.11\" ry=\"0.3\" transform=\"rotate({} {} -0.6)\"/>", n(x * 1.1), n(x * 40.0), n(x * 1.1))).collect();
            stalks + &ears + "<rect x=\"-0.22\" y=\"0.17\" width=\"0.44\" height=\"0.16\" rx=\"0.06\"/>"
        }
        "spearhead" => format!("<path d=\"M0,-0.95 C0.32,-0.5 0.32,0.1 0.1,0.35 L0.1,0.9 L-0.1,0.9 L-0.1,0.35 C-0.32,0.1 -0.32,-0.5 0,-0.95 Z\"/><path d=\"M0,-0.75 L0,0.25\" stroke=\"{f}\" stroke-width=\"0.05\" opacity=\"0.6\"/>"),
        "hammer" => "<rect x=\"-0.08\" y=\"-0.45\" width=\"0.16\" height=\"1.38\" rx=\"0.05\"/><path d=\"M-0.62,-0.82 L0.62,-0.82 L0.62,-0.38 L-0.62,-0.38 L-0.75,-0.6 Z\"/>".into(),
        "arrow" => "<rect x=\"-0.05\" y=\"-0.55\" width=\"0.1\" height=\"1.35\"/><path d=\"M0,-0.98 L0.24,-0.5 L-0.24,-0.5 Z\"/><path d=\"M-0.05,0.45 L-0.3,0.75 L-0.3,0.95 L-0.05,0.68 Z M0.05,0.45 L0.3,0.75 L0.3,0.95 L0.05,0.68 Z\"/>".into(),
        "ring" => "<circle cy=\"0.12\" r=\"0.62\" fill=\"none\" stroke=\"currentColor\" stroke-opacity=\"1\" stroke-width=\"0.2\"/><path d=\"M-0.18,-0.5 L0,-0.85 L0.18,-0.5 L0,-0.42 Z\"/>".into(),
        "waves" => [-0.45, 0.0, 0.45].iter().map(|&y| wavy(y, 0.14, "")).collect(),
        "furrows" => "<path d=\"M-0.95,0.2 Q0,-0.15 0.95,0.2 L0.95,0.9 L-0.95,0.9 Z\" opacity=\"0.35\"/>".to_string()
            + &[-0.95, -0.55, -0.18, 0.18, 0.55, 0.95].iter().map(|&x0| line(&format!("M{},0.9 Q{},0.45 {},0.08", n(x0), n(x0 * 0.6), n(x0 * 0.25)), 0.09)).collect::<String>()
            + "<circle cx=\"0\" cy=\"-0.5\" r=\"0.25\"/>",
        "island" => "<path d=\"M-0.75,0.3 Q-0.5,-0.2 -0.15,-0.15 Q0.05,-0.6 0.35,-0.2 Q0.7,-0.1 0.75,0.3 Z\"/>".to_string()
            + &[0.5, 0.78].iter().map(|&y| line(&format!("M-0.9,{} Q-0.67,{} -0.45,{} T0,{} T0.45,{} T0.9,{}", n(y), n(y - 0.2), n(y), n(y), n(y), n(y)), 0.1)).collect::<String>(),
        "broken chain" => "<ellipse cx=\"-0.55\" cy=\"0.35\" rx=\"0.32\" ry=\"0.2\" fill=\"none\" stroke=\"currentColor\" stroke-opacity=\"1\" stroke-width=\"0.13\" transform=\"rotate(-40 -0.55 0.35)\"/><ellipse cx=\"0.55\" cy=\"-0.35\" rx=\"0.32\" ry=\"0.2\" fill=\"none\" stroke=\"currentColor\" stroke-opacity=\"1\" stroke-width=\"0.13\" transform=\"rotate(-40 0.55 -0.35)\"/>".to_string()
            + &line("M-0.3,0.12 Q-0.2,-0.05 -0.05,0.05", 0.13) + &line("M0.3,-0.12 Q0.2,0.05 0.05,-0.05", 0.13)
            + &line("M-0.12,-0.3 L-0.22,-0.45 M0.12,0.3 L0.22,0.45 M0,-0.25 L0,-0.42 M0,0.25 L0,0.42", 0.05),
        "reeds" => {
            let stems: String = [(-0.45, -0.05), (-0.15, 0.0), (0.15, 0.04), (0.45, 0.08)].iter().map(|&(x, b)| line(&format!("M{},0.9 Q{},0.2 {},-0.6", n(x), n(x + b), n(x + 2.0 * b)), 0.07)).collect();
            let heads: String = [(-0.55, -0.62), (-0.15, -0.85), (0.23, -0.72)].iter().map(|&(x, y)| format!("<rect x=\"{}\" y=\"{}\" width=\"0.14\" height=\"0.36\" rx=\"0.07\"/>", n(x - 0.07), n(y))).collect();
            stems + &heads + &line("M0.55,0.4 Q0.9,0.1 0.85,-0.3", 0.07)
        }
        "ship" => format!("<path d=\"M-0.9,0.35 L0.9,0.35 Q0.75,0.78 0.45,0.78 L-0.45,0.78 Q-0.75,0.78 -0.9,0.35 Z\"/><rect x=\"-0.05\" y=\"-0.9\" width=\"0.1\" height=\"1.25\"/><path d=\"M-0.6,-0.75 Q0,-0.65 0.6,-0.75 Q0.68,-0.25 0.6,0.22 Q0,0.12 -0.6,0.22 Q-0.68,-0.25 -0.6,-0.75 Z\"/><path d=\"M-0.4,-0.3 L0.4,-0.3\" stroke=\"{f}\" stroke-width=\"0.06\"/>"),
        _ => format!("<path d=\"M-0.5,0.9 L-0.45,-0.45 L-0.62,-0.45 L-0.62,-0.85 L-0.38,-0.85 L-0.38,-0.68 L-0.12,-0.68 L-0.12,-0.85 L0.12,-0.85 L0.12,-0.68 L0.38,-0.68 L0.38,-0.85 L0.62,-0.85 L0.62,-0.45 L0.45,-0.45 L0.5,0.9 Z\"/><path d=\"M-0.16,0.9 L-0.16,0.5 Q0,0.3 0.16,0.5 L0.16,0.9 Z\" fill=\"{f}\" stroke=\"none\"/><rect x=\"-0.07\" y=\"-0.3\" width=\"0.14\" height=\"0.28\" rx=\"0.07\" fill=\"{f}\" stroke=\"none\"/>"),
    }
}

/// A charge of tincture colour `colour` (hex) on a field of `field` (hex), centred at (x, y), `r` from centre to edge.
pub fn charge(kind: &str, colour: &str, field: &str, x: f64, y: f64, r: f64, outline: bool) -> String {
    let edge = if outline { format!(" stroke=\"{INK}\" stroke-opacity=\"0.45\"") } else { " stroke=\"none\"".to_string() };
    format!(
        "<g transform=\"translate({},{}) scale({})\" fill=\"{colour}\" color=\"{colour}\"{edge} stroke-width=\"{}\" stroke-linejoin=\"round\">{}</g>",
        n(x), n(y), n(r), n(1.2 / r), shape(kind, field)
    )
}

fn light(name: &str) -> bool {
    let c = tint(name);
    let ch = |i: usize| i64::from_str_radix(&c[i..i + 2], 16).unwrap_or(0) as f64 / 255.0;
    0.299 * ch(1) + 0.587 * ch(3) + 0.114 * ch(5) >= 0.58
}

fn s<'a>(v: &'a Value, key: &str) -> &'a str {
    v[key].as_str().unwrap_or("")
}

/// The parted field of `arms` in the box (drawn past it; the caller clips).
fn field(arms: &Value, x0: f64, y0: f64, x1: f64, y1: f64) -> String {
    let (w, h) = (x1 - x0, y1 - y0);
    let f1 = tint(s(arms, "field"));
    let f2 = tint(arms["field2"].as_str().filter(|x| !x.is_empty()).unwrap_or(s(arms, "field")));
    let mut out = format!("<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{f1}\"/>", n(x0 - 2.0), n(y0 - 2.0), n(w + 4.0), n(h + 4.0));
    let d = arms["division"].as_str().unwrap_or("plain");
    let (xm, ym) = (x0 + w / 2.0, y0 + h / 2.0);
    match d {
        "per pale" => out += &format!("<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{f2}\"/>", n(xm), n(y0 - 2.0), n(w / 2.0 + 2.0), n(h + 4.0)),
        "per fess" => out += &format!("<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{f2}\"/>", n(x0 - 2.0), n(ym), n(w + 4.0), n(h / 2.0 + 2.0)),
        "per bend" => out += &format!("<polygon points=\"{}\" fill=\"{f2}\"/>", pts(&[(x0 - 2.0, y0 - 2.0), (x0 - 2.0, y1 + 2.0), (x1 + 2.0, y1 + 2.0)])),
        "chevron" => out += &format!("<polygon points=\"{}\" fill=\"{f2}\"/>", pts(&[(x0 - 2.0, y1 + 2.0), (x0 - 2.0, y1 - h * 0.12), (xm, y0 + h * 0.42), (x1 + 2.0, y1 - h * 0.12), (x1 + 2.0, y1 + 2.0)])),
        "mount" => out += &format!(
            "<path d=\"M{},{} L{},{} Q{},{} {},{} L{},{} Z\" fill=\"{f2}\"/>",
            n(x0 - 2.0), n(y1 + 2.0), n(x0 - 2.0), n(y1 - h * 0.1), n(xm), n(y1 - h * 0.52), n(x1 + 2.0), n(y1 - h * 0.1), n(x1 + 2.0), n(y1 + 2.0)
        ),
        "furrows" => {
            let top = y1 - h * 0.3;
            out += &format!("<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{f2}\"/>", n(x0 - 2.0), n(top), n(w + 4.0), n(h * 0.3 + 2.0));
            for k in 1..4 {
                let yy = top + h * 0.3 * k as f64 / 4.0;
                out += &format!("<path d=\"M{},{} H{}\" stroke=\"{f1}\" stroke-width=\"{}\"/>", n(x0 - 2.0), n(yy), n(x1 + 2.0), n(h * 0.025));
            }
        }
        "waves" => {
            let top = y1 - h * 0.3;
            let step = w / 4.0;
            let wave = (0..5).map(|_| format!("q{},{} {},0 t{},0", n(step / 4.0), n(-h * 0.04), n(step / 2.0), n(step / 2.0))).collect::<Vec<_>>().join(" ");
            out += &format!("<path d=\"M{},{} {wave} V{} H{} Z\" fill=\"{f2}\"/>", n(x0 - step / 2.0), n(top), n(y1 + 2.0), n(x0 - step / 2.0));
            out += &format!("<path d=\"M{},{} {wave}\" fill=\"none\" stroke=\"{f1}\" stroke-width=\"{}\"/>", n(x0 - step / 2.0), n(top + h * 0.12), n(h * 0.022));
        }
        _ => {}
    }
    out
}

/// The charge (and the quarter, chief and label) of `arms` in the box.
fn charges(arms: &Value, x0: f64, y0: f64, x1: f64, y1: f64, small: bool) -> String {
    let (w, h) = (x1 - x0, y1 - y0);
    let mut out = String::new();
    let mut top = y0;
    let chief = &arms["chief"];
    let has_chief = chief.is_object();
    if has_chief && !small {
        let ch = h * 0.22;
        out += &format!("<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{}\"/>", n(x0 - 2.0), n(y0 - 2.0), n(w + 4.0), n(ch + 2.0), tint(s(chief, "field")));
        out += &format!("<path d=\"M{},{} H{}\" stroke=\"{INK}\" stroke-opacity=\"0.35\" stroke-width=\"{}\"/>", n(x0 - 2.0), n(y0 + ch), n(x1 + 2.0), n(h * 0.008));
        out += &charge(s(chief, "kind"), tint(s(chief, "tint")), tint(s(chief, "field")), x0 + w / 2.0, y0 + ch / 2.0, ch * 0.4, true);
        top = y0 + ch;
    }
    let quarter = &arms["quarter"];
    let has_quarter = quarter.is_object();
    let (mut cx, mut cy) = (x0 + w / 2.0, top + (y1 - top) * if !has_chief { 0.45 } else { 0.42 });
    let mut size = w.min(y1 - top) * if !small { 0.3 } else { 0.36 };
    if has_quarter && !small {
        let q = w * 0.36;
        let (a, b) = if !has_chief { (2.0, 0.0) } else { (0.0, 0.0) };
        let _ = b;
        out += &format!(
            "<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{}\" stroke=\"{INK}\" stroke-opacity=\"0.35\" stroke-width=\"{}\"/>",
            n(x0 - 2.0), n(top - a), n(q + 2.0), n(q + a), tint(s(quarter, "field")), n(h * 0.008)
        );
        out += &charge(s(quarter, "kind"), tint(s(quarter, "tint")), tint(s(quarter, "field")), x0 + q / 2.0, top + q / 2.0, q * 0.36, true);
        cx += w * 0.08;
        cy += h * 0.05;
        size *= 0.9;
    }
    let c = &arms["charge"];
    out += &charge(s(c, "kind"), tint(s(c, "tint")), tint(s(arms, "field")), cx, cy, size, true);
    if arms["mark"].as_str() == Some("label") && !small {
        let y = top + h * 0.07;
        let aside = if has_quarter { 0.12 } else { 0.0 };
        let colour = if !light(s(arms, "field")) { tint("silver") } else { tint("gall black") };
        out += &format!("<path d=\"M{},{} H{}\" stroke=\"{colour}\" stroke-width=\"{}\"/>", n(x0 + w * (0.28 + aside)), n(y), n(x1 - w * (0.28 - aside)), n(h * 0.02));
        for k in 0..3 {
            let px = x0 + w * (0.35 + aside + 0.15 * k as f64);
            out += &format!("<polygon points=\"{}\" fill=\"{colour}\"/>", pts(&[(px - w * 0.025, y), (px + w * 0.025, y), (px + w * 0.035, y + h * 0.06), (px - w * 0.035, y + h * 0.06)]));
        }
    }
    out
}

const SHIELD: &str = "M6,6 H94 V52 C94,86 72,104 50,114 C28,104 6,86 6,52 Z";
const BANNER: &str = "M14,16 H86 V150 L50,128 L14,150 Z";

/// The arms on a shield (`size` px tall).
pub fn shield(arms: &Value, size: i64, title: Option<&str>) -> String {
    let id = uid("shield", &arms.to_string());
    let body = field(arms, 6.0, 6.0, 94.0, 114.0) + &charges(arms, 6.0, 6.0, 94.0, 106.0, false);
    let rim = arms["border"].as_str().map(|b| format!("<path d=\"{SHIELD}\" fill=\"none\" stroke=\"{}\" stroke-width=\"12\"/>", tint(b))).unwrap_or_default();
    let head = title.map(|t| format!("<title>{}</title>", esc(t))).unwrap_or_default();
    format!(
        "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 100 120\" width=\"{}\" height=\"{size}\" class=\"emblem\">{head}<defs><clipPath id=\"{id}\"><path d=\"{SHIELD}\"/></clipPath></defs><g clip-path=\"url(#{id})\">{body}{rim}</g><path d=\"{SHIELD}\" fill=\"none\" stroke=\"{INK}\" stroke-width=\"2.2\" stroke-linejoin=\"round\"/></svg>",
        n(size as f64 * 100.0 / 120.0)
    )
}

/// The arms on a banner hung from a crossbar, tailed below (`size` px tall).
pub fn banner(arms: &Value, size: i64, title: Option<&str>) -> String {
    let id = uid("banner", &arms.to_string());
    let body = field(arms, 14.0, 16.0, 86.0, 150.0) + &charges(arms, 14.0, 16.0, 86.0, 124.0, false);
    let rim = arms["border"].as_str().map(|b| format!("<path d=\"{BANNER}\" fill=\"none\" stroke=\"{}\" stroke-width=\"10\"/>", tint(b))).unwrap_or_default();
    let head = title.map(|t| format!("<title>{}</title>", esc(t))).unwrap_or_default();
    format!(
        "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 100 170\" width=\"{}\" height=\"{size}\" class=\"emblem\">{head}<defs><clipPath id=\"{id}\"><path d=\"{BANNER}\"/></clipPath></defs><path d=\"M50,2 V14\" stroke=\"{INK}\" stroke-width=\"2.5\"/><path d=\"M6,14 H94\" stroke=\"#5a4632\" stroke-width=\"5\" stroke-linecap=\"round\"/><circle cx=\"5\" cy=\"14\" r=\"3.2\" fill=\"#c9a24a\"/><circle cx=\"95\" cy=\"14\" r=\"3.2\" fill=\"#c9a24a\"/><g clip-path=\"url(#{id})\">{body}{rim}</g><path d=\"{BANNER}\" fill=\"none\" stroke=\"{INK}\" stroke-width=\"1.8\" stroke-linejoin=\"round\"/></svg>",
        n(size as f64 * 100.0 / 170.0)
    )
}

/// A faith's sign as a roundel, ringed once more for each split it came from.
pub fn sign(sg: &Value, size: i64, title: Option<&str>) -> String {
    let rings = sg["rings"].as_i64().unwrap_or(1).clamp(1, 4);
    let (fld, colour) = (tint(s(sg, "field")), tint(s(sg, "tint")));
    let mut out = format!("<circle cx=\"50\" cy=\"50\" r=\"47\" fill=\"{fld}\" stroke=\"{INK}\" stroke-width=\"2\"/>");
    for k in 0..rings {
        out += &format!("<circle cx=\"50\" cy=\"50\" r=\"{}\" fill=\"none\" stroke=\"{colour}\" stroke-width=\"2\"/>", n(42.0 - 5.0 * k as f64));
    }
    let inner = 42.0 - 5.0 * (rings - 1) as f64 - 4.0;
    if sg["count"].as_i64().unwrap_or(1) >= 3 {
        for k in 0..3 {
            let a = -PI / 2.0 + 2.0 * PI * k as f64 / 3.0;
            out += &charge(s(sg, "kind"), colour, fld, 50.0 + inner * 0.45 * a.cos(), 50.0 + inner * 0.45 * a.sin(), inner * 0.36, true);
        }
    } else {
        out += &charge(s(sg, "kind"), colour, fld, 50.0, 50.0, inner * 0.72, true);
    }
    let head = title.map(|t| format!("<title>{}</title>", esc(t))).unwrap_or_default();
    format!("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 100 100\" width=\"{size}\" height=\"{size}\" class=\"emblem\">{head}{out}</svg>")
}

/// A small round badge of the arms (for a brooch or pendant in a portrait): SVG elements, not a whole <svg>.
pub fn badge(arms: &Value, x: f64, y: f64, r: f64, metal: &str) -> String {
    let id = uid("badge", &format!("{arms}{x}{y}{r}"));
    let body = field(arms, x - r, y - r, x + r, y + r) + &charges(arms, x - r, y - r, x + r, y + r, true);
    format!(
        "<defs><clipPath id=\"{id}\"><circle cx=\"{}\" cy=\"{}\" r=\"{}\"/></clipPath></defs><g clip-path=\"url(#{id})\">{body}</g><circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"none\" stroke=\"{metal}\" stroke-width=\"{}\"/><circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"none\" stroke=\"{INK}\" stroke-opacity=\"0.5\" stroke-width=\"0.6\"/>",
        n(x), n(y), n(r), n(x), n(y), n(r), n(r * 0.22), n(x), n(y), n(r * 1.11)
    )
}

/// A faith's sign as a small pendant (SVG elements).
pub fn sign_badge(sg: &Value, x: f64, y: f64, r: f64, metal: &str) -> String {
    let (fld, colour) = (tint(s(sg, "field")), tint(s(sg, "tint")));
    format!("<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{fld}\" stroke=\"{metal}\" stroke-width=\"{}\"/>", n(x), n(y), n(r), n(r * 0.2))
        + &charge(s(sg, "kind"), colour, fld, x, y, r * 0.66, false)
}

/// A small tailed banner on a staff, for the corner of a portrait ((x, y) the staff's top).
pub fn pennant(arms: &Value, x: f64, y: f64, h: f64) -> String {
    let id = uid("pennant", &format!("{arms}{x}{y}{h}"));
    let w = h * 0.55;
    let (x0, y0) = (x + 2.0, y + 3.0);
    let path = format!("M{},{} H{} V{} L{},{} L{},{} Z", n(x0), n(y0), n(x0 + w), n(y0 + h), n(x0 + w / 2.0), n(y0 + h * 0.84), n(x0), n(y0 + h));
    let body = field(arms, x0, y0, x0 + w, y0 + h) + &charges(arms, x0, y0, x0 + w, y0 + h * 0.84, true);
    format!(
        "<defs><clipPath id=\"{id}\"><path d=\"{path}\"/></clipPath></defs><path d=\"M{},{} V{}\" stroke=\"#5a4632\" stroke-width=\"2.2\"/><path d=\"M{},{} H{}\" stroke=\"#5a4632\" stroke-width=\"1.6\"/><g clip-path=\"url(#{id})\">{body}</g><path d=\"{path}\" fill=\"none\" stroke=\"{INK}\" stroke-width=\"0.8\"/>",
        n(x), n(y - 2.0), n(y + h * 1.6), n(x - 1.0), n(y + 2.0), n(x0 + w + 1.0)
    )
}
