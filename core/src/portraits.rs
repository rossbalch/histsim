//! Faces and shoulders drawn in code, as SVG: a person's looks (looks.rs), dress (culture.rs), age, sex and the marks of
//! a made-up people, painted the same way every time (the idea of legacy/python/histsim/portraits.py; the drawing itself is fresh).

use serde_json::Value;

use crate::rng::Stream;

const W: f64 = 200.0;
const H: f64 = 240.0;
const SKIN: [&str; 9] = ["#f7e0d0", "#f0cbae", "#e2b08c", "#cd9670", "#b07a54", "#8f5d3e", "#714830", "#573624", "#46291c"];
const HUE_SKIN: [(&str, [&str; 3]); 5] = [
    ("blue", ["#c6dcf2", "#7097c4", "#24365c"]),
    ("green", ["#d6e6bc", "#87a566", "#2c4429"]),
    ("yellow", ["#f7e79c", "#cfae45", "#665016"]),
    ("purple", ["#e0cdec", "#9d76b4", "#3d2550"]),
    ("red", ["#f6c3b4", "#c4604c", "#571b18"]),
];
const HAIR: [&str; 8] = ["#15100e", "#241813", "#3b271a", "#573a22", "#7a5530", "#a47a45", "#c9a466", "#e3c98d"];
const RED: &str = "#9a3f1d";
const EYES: [&str; 8] = ["#2a1a10", "#46291a", "#6b4423", "#7d6a32", "#58764a", "#5b7f8e", "#6f93bd", "#9db4c6"];

fn n(v: f64) -> String {
    let s = format!("{v:.1}");
    let s = s.trim_end_matches('0').trim_end_matches('.');
    if s == "-0" { "0".into() } else { s.to_string() }
}

fn rgb(c: &str) -> [f64; 3] {
    let h = |i: usize| i64::from_str_radix(c.get(i..i + 2).unwrap_or("00"), 16).unwrap_or(0) as f64;
    [h(1), h(3), h(5)]
}

pub fn mix(a: &str, b: &str, t: f64) -> String {
    let t = t.clamp(0.0, 1.0);
    let (x, y) = (rgb(a), rgb(b));
    format!("#{}", (0..3).map(|i| format!("{:02x}", (x[i] + (y[i] - x[i]) * t).round() as i64)).collect::<String>())
}

/// A colour a fraction `t` of the way along a palette.
fn ramp(p: &[&str], t: f64) -> String {
    let at = t.clamp(0.0, 1.0) * (p.len() - 1) as f64;
    let i = (at.floor() as usize).min(p.len() - 2);
    mix(p[i], p[i + 1], at - i as f64)
}

fn oval(x: f64, y: f64, rx: f64, ry: f64, fill: &str, more: &str) -> String {
    format!("<ellipse cx=\"{}\" cy=\"{}\" rx=\"{}\" ry=\"{}\" fill=\"{fill}\"{more}/>", n(x), n(y), n(rx), n(ry))
}

fn path(d: &str, fill: &str, stroke: Option<(&str, f64)>, more: &str) -> String {
    let st = stroke.map(|(c, w)| format!(" stroke=\"{c}\" stroke-width=\"{}\" stroke-linecap=\"round\" stroke-linejoin=\"round\"", n(w))).unwrap_or_default();
    format!("<path d=\"{d}\" fill=\"{fill}\"{st}{more}/>")
}

fn line(d: &str, stroke: &str, w: f64, more: &str) -> String {
    path(d, "none", Some((stroke, w)), more)
}

/// `f(sign)` drawn on both sides of the face (x = 100 + sign * dx).
fn both(f: impl Fn(f64) -> String) -> String {
    f(1.0) + &f(-1.0)
}

fn word<'a>(dress: &'a Value, key: &str) -> &'a str {
    dress[key].as_str().unwrap_or("")
}

fn colours(dress: &Value, key: &str) -> [String; 3] {
    let c = &dress[key];
    // (only a plain #rrggbb goes into the picture)
    let plain = |s: &&str| s.len() == 7 && s.starts_with('#') && s[1..].bytes().all(|b| b.is_ascii_hexdigit());
    std::array::from_fn(|i| c[i].as_str().filter(plain).unwrap_or("#d6cab0").to_string())
}

pub struct Person<'a> {
    pub features: [f64; crate::looks::N],
    pub key: i64,
    pub seed: i64,
    pub body: &'a str,
    pub male: bool,
    /// the share of a lifespan lived (0.25 – 0.9)
    pub age: f64,
    pub temp: f64,
    pub rain: f64,
    pub size: i64,
    pub notable: bool,
    pub marks: &'a [String],
    pub dress: Option<&'a Value>,
    pub arms: Option<&'a Value>,
    pub hue: Option<(usize, f64)>,
    pub lamp: bool,
}

fn shoulders(cut: &str, cloth: &str, second: &str, accent: &str, metal: &str, pattern: &str, material: &str, fastening: &str,
             sh: f64, neck: f64, id: &str) -> String {
    let (l, r) = (100.0 - sh, 100.0 + sh);
    let body = format!(
        "M{},{} C{},{} {},{} {},{} L{},{} C{},{} {},{} {},{} Z",
        n(l), n(H), n(l), n(205.0), n(100.0 - neck - 14.0), n(192.0), n(100.0 - neck), n(180.0),
        n(100.0 + neck), n(180.0), n(100.0 + neck + 14.0), n(192.0), n(r), n(205.0), n(r), n(H)
    );
    let edge = mix(cloth, "#000000", 0.35);
    let dash = if material == "fur" { " stroke-dasharray=\"3 2\"" } else { "" };
    let mut out = format!("<clipPath id=\"{id}\"><path d=\"{body}\"/></clipPath>{}", path(&body, cloth, Some((&edge, 1.4)), dash));
    let clip = |inner: String| format!("<g clip-path=\"url(#{id})\">{inner}</g>");
    let dim = mix(second, "#000000", 0.1);
    let pat = match pattern {
        "border" => line(&format!("M{},{} C{},{} {},{} {},{}", n(l), n(222.0), n(100.0 - 30.0), n(214.0), n(100.0 + 30.0), n(214.0), n(r), n(222.0)), &dim, 7.0, ""),
        "bands" => (0..3).map(|k| format!("<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"5\" fill=\"{dim}\" opacity=\"0.85\"/>", n(l), n(204.0 + 11.0 * k as f64), n(sh * 2.0))).collect(),
        "stripes" => (0..9).map(|k| format!("<rect x=\"{}\" y=\"190\" width=\"4\" height=\"60\" fill=\"{dim}\" opacity=\"0.8\"/>", n(l + 8.0 + k as f64 * sh * 2.0 / 9.0))).collect(),
        "checks" => (0..4).flat_map(|a| (0..9).filter(move |b| (a + b) % 2 == 0).map(move |b| (a, b)))
            .map(|(a, b)| format!("<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{dim}\" opacity=\"0.7\"/>", n(l + b as f64 * sh * 2.0 / 9.0), n(200.0 + a as f64 * 10.0), n(sh * 2.0 / 9.0), n(10.0))).collect(),
        "dots" => (0..3).flat_map(|a| (0..8).map(move |b| (a, b)))
            .map(|(a, b)| oval(l + 10.0 + b as f64 * sh * 2.0 / 8.0 + (a % 2) as f64 * 8.0, 206.0 + a as f64 * 12.0, 2.3, 2.3, &dim, "")).collect(),
        "zigzag" => (0..2).map(|k| line(&format!("M{},{} {}", n(l), n(212.0 + 14.0 * k as f64), (0..16).map(|i| format!("L{},{}", n(l + (i + 1) as f64 * sh * 2.0 / 16.0), n(212.0 + 14.0 * k as f64 + if i % 2 == 0 { -6.0 } else { 6.0 }))).collect::<String>()), &dim, 2.4, "")).collect(),
        "chevrons" => (0..3).map(|k| line(&format!("M{},{} L100,{} L{},{}", n(l + 6.0), n(206.0 + 10.0 * k as f64), n(220.0 + 10.0 * k as f64), n(r - 6.0), n(206.0 + 10.0 * k as f64)), &dim, 2.6, "")).collect(),
        "lozenges" => (0..2).flat_map(|a| (0..5).map(move |b| (a, b)))
            .map(|(a, b)| { let (x, y) = (l + 14.0 + b as f64 * sh * 2.0 / 5.0 + (a % 2) as f64 * 10.0, 210.0 + a as f64 * 16.0); format!("<polygon points=\"{},{} {},{} {},{} {},{}\" fill=\"{dim}\" opacity=\"0.75\"/>", n(x), n(y - 6.0), n(x + 5.0), n(y), n(x), n(y + 6.0), n(x - 5.0), n(y)) }).collect(),
        _ => String::new(),
    };
    out += &clip(pat);
    // the neckline and what is fastened
    let trim = |d: String, w: f64| line(&d, second, w, "");
    out += &match cut {
        "wrap" | "crossed" => trim(format!("M{},{} L{},{}", n(100.0 - neck), n(180.0), n(100.0 + neck * 0.6), n(226.0)), 6.0) + &trim(format!("M{},{} L{},{}", n(100.0 + neck), n(180.0), n(100.0 - neck * 0.6), n(226.0)), 6.0),
        "robe" => trim(format!("M{},{} L100,{} L{},{}", n(100.0 - neck), n(180.0), n(236.0), n(100.0 + neck), n(180.0)), 6.0),
        "collared" => trim(format!("M{},{} Q100,{} {},{}", n(100.0 - neck - 4.0), n(181.0), n(204.0), n(100.0 + neck + 4.0), n(181.0)), 7.0),
        "parka" => (0..11).map(|k| oval(100.0 + (k as f64 - 5.0) * (neck + 6.0) / 5.0, 184.0 + 14.0 * (1.0 - ((k as f64 - 5.0) / 5.0).powi(2)), 7.0, 7.0, &mix(cloth, "#f2e8d4", 0.7), "")).collect(),
        "poncho" => trim(format!("M{},{} L100,{} L{},{}", n(100.0 - neck), n(180.0), n(216.0), n(100.0 + neck), n(180.0)), 5.0),
        "cloak" => trim(format!("M{},{} Q100,{} {},{}", n(100.0 - neck - 10.0), n(186.0), n(206.0), n(100.0 + neck + 10.0), n(186.0)), 9.0),
        "laced" => trim(format!("M100,{} L100,{}", n(182.0), n(215.0)), 2.0) + &(0..4).map(|k| line(&format!("M{},{} L{},{}", n(94.0), n(190.0 + 8.0 * k as f64), n(106.0), n(194.0 + 8.0 * k as f64)), second, 1.6, "")).collect::<String>(),
        "mantle" => trim(format!("M{},{} Q{},{} {},{}", n(100.0 - neck), n(180.0), n(100.0 + sh * 0.3), n(205.0), n(r - 6.0), n(214.0)), 7.0),
        _ => trim(format!("M{},{} Q100,{} {},{}", n(100.0 - neck - 3.0), n(181.0), n(198.0), n(100.0 + neck + 3.0), n(181.0)), 4.5),
    };
    match fastening {
        "pin" => out += &oval(100.0 + sh * 0.55, 206.0, 4.0, 4.0, metal, &format!(" stroke=\"{}\" stroke-width=\"1\"", mix(metal, "#000000", 0.4))),
        "toggles" => out += &(0..3).map(|k| oval(100.0, 196.0 + 12.0 * k as f64, 2.6, 5.0, accent, "")).collect::<String>(),
        "sash" => out += &line(&format!("M{},{} L{},{}", n(l + 6.0), n(228.0), n(r - 6.0), n(224.0)), accent, 5.0, ""),
        "belt" => out += &line(&format!("M{},{} L{},{}", n(l + 3.0), n(233.0), n(r - 3.0), n(233.0)), &mix(accent, "#000000", 0.3), 5.0, ""),
        "knot" => out += &oval(100.0 - neck * 0.5, 192.0, 4.5, 4.5, accent, ""),
        _ => {}
    }
    out
}

/// A portrait: the SVG of one person.
pub fn draw(p: &Person) -> String {
    let f = &p.features;
    let (skin_f, build, nose_f, curl, fair, red, eye_f, fold, lips, face, bridge) = (f[0], f[1], f[2], f[3], f[4], f[5], f[6], f[7], f[8], f[9], f[10]);
    let mut hr = Stream::new(p.seed, "portraits.hair", 0, p.key);
    let stout = p.body == "stout";
    let slender = p.body == "slender";
    let male = p.male;
    let young = ((0.34 - p.age) / 0.09).clamp(0.0, 1.0);
    let old = ((p.age - 0.62) / 0.28).clamp(0.0, 1.0);

    let mut skin = ramp(&SKIN, skin_f);
    let mut shade = mix(&skin, "#3a1d10", 0.28);
    let mut deep = mix(&skin, "#2a120a", 0.5);
    if let Some((kind, strength)) = p.hue {
        let ramp3 = HUE_SKIN[kind.min(4)].1;
        skin = mix(&skin, &ramp(&ramp3, skin_f), (strength * 1.15).min(1.0));
        shade = mix(&skin, "#222222", 0.28);
        deep = mix(&skin, "#101010", 0.5);
    }
    let mut hair = ramp(&HAIR, fair * 0.95);
    if red > 0.62 && fair > 0.25 {
        hair = mix(&hair, RED, ((red - 0.5) * 2.0).min(0.9));
    }
    hair = mix(&hair, "#d6d2c8", ((old - 0.15) * 1.3).clamp(0.0, 0.95));
    let hairlight = mix(&hair, "#ffffff", 0.22);
    let eye = ramp(&EYES, eye_f);
    let curly = curl > 0.55;

    let wide = 33.0 + 9.0 * face + if stout { 6.0 } else if p.body == "broad" { 3.0 } else { 0.0 } - if slender { 3.0 } else { 0.0 };
    let jaw = wide * (0.78 + 0.1 * build);
    let chinw = jaw * if slender { 0.45 } else { 0.62 };
    let top = 50.0 - if slender { 3.0 } else { 0.0 };
    let chin = 172.0 + if slender { 4.0 } else { 0.0 };
    let (cy, hl, eyey, by) = (112.0, top + 20.0, 114.0, 104.0);
    let my = chin - 20.0;
    let neckw = 17.0 + 4.0 * (1.0 - build) + if stout { 5.0 } else { 0.0 };
    let sh = 66.0 + 14.0 * (1.0 - build) + if stout { 10.0 } else { 0.0 } - if slender { 8.0 } else { 0.0 } - if male { 0.0 } else { 6.0 };

    let notable = p.notable;
    let dress = p.dress;
    let fine = |plain: &str, finer: &str| -> String {
        dress.map(|d| {
            let k = if notable { finer } else { plain };
            word(d, k).to_string()
        }).unwrap_or_default()
    };
    let (cut, head, cols, metal, pattern) = match dress {
        Some(d) if notable => (word(d, "fine_cut").to_string(), word(d, "fine_head").to_string(), colours(d, "fine_colours"), word(d, "fine_metal_colour").to_string(), word(d, "fine_pattern").to_string()),
        Some(d) => (word(d, "cut").to_string(), word(d, "head").to_string(), colours(d, "colours"), word(d, "metal_colour").to_string(), word(d, "pattern").to_string()),
        None => ("tunic".into(), "none".into(), ["#7b7062".into(), "#a2593b".into(), "#d8cdb4".into()], "#c8ccd2".into(), "plain".into()),
    };
    let _ = fine;
    let metal = if metal.is_empty() { "#c8ccd2".to_string() } else { metal };
    let material = dress.map(|d| word(d, "material")).unwrap_or("");
    let fastening = dress.map(|d| word(d, "fastening")).unwrap_or("");
    let ornament = dress.map(|d| word(d, "ornament")).unwrap_or("");
    let head_who = dress.map(|d| word(d, "head_who")).unwrap_or("all");
    let head = if notable || head_who == "all" || (head_who == "women" && !male) || (head_who == "men" && male) { head } else { "none".to_string() };
    let hair_style = dress.map(|d| word(d, if male { "hair_m" } else { "hair_f" })).filter(|s| !s.is_empty()).unwrap_or(if male { "short" } else { "long" }).to_string();
    let beard_kind = dress.map(|d| word(d, "beard")).unwrap_or("free").to_string();

    let mut out: Vec<String> = Vec::new();
    // ground
    let warm = ((p.temp + 5.0) / 35.0).clamp(0.0, 1.0);
    let green = (p.rain / 2500.0).clamp(0.0, 1.0);
    let bg = mix(&mix("#b9c7d3", "#dcc596", warm), "#9fb88d", green * 0.35);
    out.push(format!("<rect width=\"{W}\" height=\"{H}\" fill=\"{bg}\"/>"));
    out.push(format!("<rect y=\"{}\" width=\"{W}\" height=\"{}\" fill=\"#000\" opacity=\"0.06\"/>", n(H * 0.7), n(H * 0.3)));
    let figure = out.len();

    let covering = matches!(head.as_str(), "hood" | "wound cloth" | "headcloth" | "fur hat" | "brimmed hat" | "tall hat" | "cap");
    let hidden = matches!(head.as_str(), "hood" | "wound cloth" | "headcloth" | "fur hat");
    let bald = male && old > 0.5 && hr.random() < 0.4 && !hidden;
    let style = hair_style.as_str();

    // behind the head
    if p.marks.iter().any(|m| m == "mane") {
        out.push(oval(100.0, cy - 6.0, wide + 24.0, wide + 30.0, &hair, " opacity=\"0.95\""));
        for k in 0..16 {
            let a = std::f64::consts::TAU * k as f64 / 16.0;
            out.push(line(&format!("M{},{} L{},{}", n(100.0 + (wide + 8.0) * a.cos()), n(cy - 6.0 + (wide + 12.0) * a.sin()), n(100.0 + (wide + 28.0) * a.cos()), n(cy - 6.0 + (wide + 34.0) * a.sin())), &hairlight, 1.2, " opacity=\"0.6\""));
        }
    }
    if !hidden && !bald {
        match style {
            "long" => out.push(path(&format!("M{},{} C{},{} {},{} {},{} L{},{} C{},{} {},{} {},{} Z", n(100.0 - wide - 4.0), n(cy - 24.0), n(100.0 - wide - 22.0), n(cy + 30.0), n(100.0 - wide - 10.0), n(cy + 70.0), n(100.0 - wide - 4.0), n(215.0), n(100.0 + wide + 4.0), n(215.0), n(100.0 + wide + 10.0), n(cy + 70.0), n(100.0 + wide + 22.0), n(cy + 30.0), n(100.0 + wide + 4.0), n(cy - 24.0)), &hair, Some((&mix(&hair, "#000000", 0.3), 1.0)), "")),
            "bob" => out.push(path(&format!("M{},{} C{},{} {},{} {},{} L{},{} C{},{} {},{} {},{} Z", n(100.0 - wide - 3.0), n(cy - 24.0), n(100.0 - wide - 16.0), n(cy + 10.0), n(100.0 - wide - 12.0), n(chin - 8.0), n(100.0 - wide + 2.0), n(chin + 4.0), n(100.0 + wide - 2.0), n(chin + 4.0), n(100.0 + wide + 12.0), n(chin - 8.0), n(100.0 + wide + 16.0), n(cy + 10.0), n(100.0 + wide + 3.0), n(cy - 24.0)), &hair, Some((&mix(&hair, "#000000", 0.3), 1.0)), "")),
            "round" => out.push(oval(100.0, cy - 14.0, wide + 14.0, wide + 18.0, &hair, "")),
            "tail" => out.push(path(&format!("M{},{} C{},{} {},{} {},{}", n(100.0 + wide - 4.0), n(cy - 40.0), n(100.0 + wide + 24.0), n(cy - 20.0), n(100.0 + wide + 26.0), n(cy + 30.0), n(100.0 + wide + 12.0), n(cy + 70.0)), "none", Some((&hair, 11.0)), "")),
            "braids" => out.push(both(|s| (0..7).map(|k| oval(100.0 + s * (wide + 3.0 + k as f64 * 0.8), cy - 6.0 + k as f64 * 14.0, 7.5 - k as f64 * 0.3, 9.0, &hair, &format!(" stroke=\"{hairlight}\" stroke-width=\"0.8\""))).collect())),
            "locs" => out.push(both(|s| (0..4).map(|k| line(&format!("M{},{} q{},28 {},{}", n(100.0 + s * (wide - 6.0 + k as f64 * 3.0)), n(cy - 36.0 + k as f64 * 6.0), n(s * (8.0 + k as f64 * 3.0)), n(s * (6.0 + k as f64 * 4.0)), n(70.0 + k as f64 * 6.0)), &hair, 7.0, "")).collect())),
            "bun" => out.push(oval(100.0, top - 8.0, 20.0, 17.0, &hair, "")),
            "topknot" => out.push(oval(100.0, top - 14.0, 12.0, 11.0, &hair, "")),
            _ => {}
        }
    }
    // pointed ears behind the face, a neck and the clothes
    let pointed = slender || p.marks.iter().any(|m| m == "long_ears" || m == "pointed_ears");
    let tip = if p.marks.iter().any(|m| m == "long_ears") { 44.0 } else if p.marks.iter().any(|m| m == "pointed_ears") { 20.0 } else if slender { 12.0 } else { 0.0 };
    out.push(both(|s| {
        let (x, y) = (100.0 + s * (wide + 1.0), cy + 6.0);
        if pointed {
            path(&format!("M{},{} L{},{} L{},{} Z", n(x - s * 4.0), n(y - 12.0), n(x + s * (8.0 + tip)), n(y - 18.0 - tip * 0.5), n(x - s * 2.0), n(y + 12.0)), &skin, Some((&shade, 1.2)), "")
        } else {
            oval(x + s * 2.0, y, 6.5, 11.0, &skin, &format!(" stroke=\"{shade}\" stroke-width=\"1.2\""))
        }
    }));
    out.push(path(&format!("M{},{} L{},{} L{},{} L{},{} Z", n(100.0 - neckw), n(chin - 20.0), n(100.0 - neckw - 1.0), n(190.0), n(100.0 + neckw + 1.0), n(190.0), n(100.0 + neckw), n(chin - 20.0)), &skin, Some((&shade, 1.0)), ""));
    out.push(path(&format!("M{},{} Q100,{} {},{} L{},{} L{},{} Z", n(100.0 - neckw), n(chin - 4.0), n(chin + 20.0), n(100.0 + neckw), n(chin - 4.0), n(100.0 + neckw), n(190.0), n(100.0 - neckw), n(190.0)), &shade, None, " opacity=\"0.5\""));
    out.push(shoulders(&cut, &cols[0], &cols[1], &cols[2], &metal, &pattern, material, fastening, sh, neckw, &format!("c{}", p.key.unsigned_abs())));
    if matches!(ornament, "neck ring") || (notable && matches!(ornament, "beads")) {
        out.push(line(&format!("M{},{} Q100,{} {},{}", n(100.0 - neckw - 3.0), n(184.0), n(206.0), n(100.0 + neckw + 3.0), n(184.0)), if ornament == "beads" { &cols[2] } else { &metal }, if ornament == "beads" { 4.0 } else { 3.0 }, if ornament == "beads" { " stroke-dasharray=\"2 4\"" } else { "" }));
    }
    if ornament == "beads" && !notable {
        out.push(line(&format!("M{},{} Q100,{} {},{}", n(100.0 - neckw - 3.0), n(184.0), n(204.0), n(100.0 + neckw + 3.0), n(184.0)), &cols[2], 4.0, " stroke-dasharray=\"2 4\""));
    }
    if notable {
        if let Some(a) = p.arms {
            out.push(crate::emblems::badge(a, 100.0 - sh * 0.55, 214.0, 9.0, &metal));
        }
    }

    // the head
    let head_d = {
        let r = |x: f64, y: f64| format!("{},{}", n(100.0 + x), n(y));
        let l = |x: f64, y: f64| format!("{},{}", n(100.0 - x), n(y));
        format!(
            "M100,{} C{} {} {} C{} {} {} Q100,{} {} C{} {} {} C{} {} {} Z",
            n(top), r(wide * 0.62, top), r(wide, top + 20.0), r(wide, cy - 4.0),
            r(wide, cy + 24.0), r(jaw, chin - 14.0), r(chinw, chin - 2.0), n(chin + 3.0), l(chinw, chin - 2.0),
            l(jaw, chin - 14.0), l(wide, cy + 24.0), l(wide, cy - 4.0),
            l(wide, top + 20.0), l(wide * 0.62, top), "100,".to_string() + &n(top)
        )
    };
    out.push(path(&head_d, &skin, Some((&shade, 1.4)), ""));
    // a little shade down the sides, and the cheeks
    out.push(both(|s| oval(100.0 + s * wide * 0.78, cy + 22.0, wide * 0.22, 26.0, &shade, " opacity=\"0.22\"")));
    let blush = match p.hue { Some((k, st)) => mix(&skin, HUE_SKIN[k.min(4)].1[2], 0.4 * (st * 1.15).min(1.0)), None => mix(&skin, "#c4544c", 0.5) };
    out.push(both(|s| oval(100.0 + s * wide * 0.52, my - 14.0, 9.0, 6.0, &blush, " opacity=\"0.35\"")));

    // eyes
    let apart = 17.0 + 5.0 * face;
    let (ew, eh) = (9.5 + 1.5 * (1.0 - fold), 4.6 + 1.2 * (1.0 - fold));
    let slit = p.marks.iter().any(|m| m == "slit_eyes");
    out.push(both(|s| {
        let x = 100.0 + s * apart;
        let mut e = path(&format!("M{},{} Q{},{} {},{} Q{},{} {},{} Z", n(x - ew), n(eyey), n(x), n(eyey - eh * 1.7), n(x + ew), n(eyey), n(x), n(eyey + eh * 1.3), n(x - ew), n(eyey)), "#f4efe8", Some((&deep, 1.0)), "");
        e += &oval(x, eyey - 0.4, if slit { eh * 0.18 } else { eh * 0.95 }, if slit { eh * 1.0 } else { eh * 0.95 }, &eye, "");
        e += &oval(x, eyey - 0.4, if slit { eh * 0.1 } else { eh * 0.45 }, if slit { eh * 0.95 } else { eh * 0.45 }, "#0d0806", "");
        e += &oval(x - eh * 0.28, eyey - 1.4, 1.0, 1.0, "#ffffff", " opacity=\"0.8\"");
        e += &line(&format!("M{},{} Q{},{} {},{}", n(x - ew - 1.0), n(eyey + 0.5), n(x), n(eyey - eh * 2.0 - fold * 2.0), n(x + ew + 1.0), n(eyey + 0.5)), &deep, 1.5 + fold * 0.8, "");
        // brow
        e += &line(&format!("M{},{} Q{},{} {},{}", n(x - ew - 1.0), n(by + 1.0 + (1.0 - s) * 0.0), n(x), n(by - 6.0 - if male { 0.0 } else { 1.0 }), n(x + ew + 2.0), n(by + 1.5)), &mix(&hair, "#000000", 0.2), if male { 3.4 } else { 2.2 }, "");
        e
    }));
    if p.age > 0.55 {
        out.push(both(|s| line(&format!("M{},{} q{},3 {},0", n(100.0 + s * (apart - 8.0)), n(eyey + 9.0 + old * 2.0), n(s * 5.0), n(s * 10.0)), &shade, 0.9, " opacity=\"0.7\"")));
    }
    // nose
    let nw = 5.5 + 6.5 * nose_f;
    let base = my - 17.0;
    out.push(line(&format!("M{},{} Q{},{} {},{}", n(100.0 - 2.0 - bridge * 1.5), n(eyey + 3.0), n(100.0 - 2.5), n((eyey + base) / 2.0), n(100.0 - nw * 0.7), n(base)), &deep, 1.3, " opacity=\"0.75\""));
    out.push(path(&format!("M{},{} Q100,{} {},{}", n(100.0 - nw), n(base - 0.5), n(base + 5.0), n(100.0 + nw), n(base - 0.5)), "none", Some((&deep, 1.6)), ""));
    out.push(both(|s| oval(100.0 + s * nw * 0.55, base - 0.5, 1.4, 1.1, &deep, " opacity=\"0.8\"")));
    // mouth
    let mw = 9.0 + 2.5 * lips;
    let full = 1.8 + 3.0 * lips;
    let lipc = mix(&skin, "#8a3a38", 0.4 + 0.15 * lips);
    out.push(path(&format!("M{},{} Q{},{} 100,{} Q{},{} {},{} Q100,{} {},{} Z", n(100.0 - mw), n(my), n(100.0 - mw * 0.4), n(my - full), n(my - full * 0.5), n(100.0 + mw * 0.4), n(my - full), n(100.0 + mw), n(my), n(my + full * 1.6), n(100.0 - mw), n(my)), &lipc, Some((&deep, 0.8)), ""));
    out.push(line(&format!("M{},{} Q100,{} {},{}", n(100.0 - mw), n(my), n(my + 1.5), n(100.0 + mw), n(my)), &deep, 1.0, ""));
    if p.age > 0.5 {
        out.push(both(|s| line(&format!("M{},{} q{},{} {},{}", n(100.0 + s * (nw + 3.0)), n(base), n(s * 3.0), n(8.0), n(s * 0.0), n(my - base)), &shade, 1.0, " opacity=\"0.6\"")));
    }
    if !male && young == 0.0 && p.age > 0.0 {
        // a little colour on the lashes
        out.push(both(|s| line(&format!("M{},{} L{},{}", n(100.0 + s * (apart + ew)), n(eyey - 1.0), n(100.0 + s * (apart + ew + 3.0)), n(eyey - 3.0)), &deep, 1.2, "")));
    }

    // paint
    if let Some(d) = dress {
        let who = word(d, "paint_who");
        let shown = match who { "notables" => notable, "women" => !male, "men" => male, _ => true };
        let colour = word(d, "paint_colour");
        let colour = if colour.is_empty() { &cols[2] } else { colour };
        if shown {
            out.push(match word(d, "paint") {
                "cheek bars" => both(|s| (0..3).map(|k| line(&format!("M{},{} L{},{}", n(100.0 + s * (wide * 0.5 + k as f64 * 3.0)), n(my - 22.0 + k as f64 * 4.0), n(100.0 + s * (wide * 0.9)), n(my - 26.0 + k as f64 * 4.0)), colour, 2.2, " opacity=\"0.85\"")).collect()),
                "dotted cheeks" => both(|s| (0..5).map(|k| oval(100.0 + s * (wide * 0.5 + (k % 3) as f64 * 7.0), my - 22.0 + (k / 3) as f64 * 7.0, 1.6, 1.6, colour, " opacity=\"0.9\"")).collect()),
                "lined eyes" => both(|s| line(&format!("M{},{} L{},{}", n(100.0 + s * (apart - ew - 2.0)), n(eyey + 2.0), n(100.0 + s * (apart + ew + 10.0)), n(eyey - 3.0)), colour, 2.0, "")),
                "ochre cheeks" => both(|s| oval(100.0 + s * wide * 0.52, my - 14.0, 10.0, 6.5, colour, " opacity=\"0.6\"")),
                "brow dots" => (-2..=2).map(|k| oval(100.0 + k as f64 * 5.0, by - 12.0, 1.5, 1.5, colour, " opacity=\"0.9\"")).collect(),
                _ => String::new(),
            });
        }
    }

    // hair in front
    let cap = |lift: f64| format!(
        "M{},{} C{},{} {},{} {},{} C{},{} {},{} 100,{} C{},{} {},{} {},{} Z",
        n(100.0 - wide - 3.0), n(cy - 2.0), n(100.0 - wide - 8.0), n(top - 8.0 - lift), n(100.0 + wide + 8.0), n(top - 8.0 - lift), n(100.0 + wide + 3.0), n(cy - 2.0),
        n(100.0 + wide - 4.0), n(cy - 28.0), n(100.0 + wide * 0.55), n(hl + 3.0), n(hl - 4.0),
        n(100.0 - wide * 0.55), n(hl + 3.0), n(100.0 - wide + 4.0), n(cy - 28.0), n(100.0 - wide - 3.0), n(cy - 2.0)
    );
    if !hidden {
        if bald {
            out.push(both(|s| path(&format!("M{},{} C{},{} {},{} {},{} C{},{} {},{} {},{} Z", n(100.0 + s * (wide - 1.0)), n(cy - 28.0), n(100.0 + s * (wide + 8.0)), n(cy - 16.0), n(100.0 + s * (wide + 5.0)), n(cy), n(100.0 + s * (wide - 1.0)), n(cy + 2.0), n(100.0 + s * (wide - 7.0)), n(cy - 10.0), n(100.0 + s * (wide - 8.0)), n(cy - 22.0), n(100.0 + s * (wide - 1.0)), n(cy - 28.0)), &hair, None, "")));
        } else if style == "shaved" {
            out.push(path(&cap(0.0), &hair, None, " opacity=\"0.45\""));
        } else {
            let lift = match style { "cropped" => 0.0, "short" => 3.0, "swept" => 6.0, "round" => 8.0, "parted" => 3.0, "bun" | "topknot" => 1.0, _ => 3.0 };
            out.push(path(&cap(lift), &hair, Some((&mix(&hair, "#000000", 0.3), 0.8)), ""));
            if curly {
                out.push((0..26).map(|k| { let a = 0.1 + 0.8 * k as f64 / 25.0; let (cx, cyy) = (100.0 - (wide + 4.0) * (std::f64::consts::PI * a).cos(), top + 8.0 - 12.0 * (std::f64::consts::PI * a).sin() + 18.0 * (1.0 - (std::f64::consts::PI * a).sin())); oval(cx, cyy, 5.5, 5.5, &hair, &format!(" stroke=\"{hairlight}\" stroke-width=\"0.8\"")) }).collect());
            } else {
                for k in -3..=3 {
                    let kf = k as f64 / 3.0;
                    out.push(line(&format!("M{},{} q{},4 {},{}", n(100.0 + kf * wide * 0.4), n(top + 4.0), n(kf * wide * 0.4), n(kf * wide * 0.55), n(hl - top - 6.0 + kf.abs() * 10.0)), &hairlight, 0.9, " opacity=\"0.7\""));
                }
            }
            if style == "parted" {
                out.push(line(&format!("M100,{} L100,{}", n(top + 2.0), n(hl - 3.0)), &hairlight, 1.2, ""));
            }
            if style == "cornrows" {
                out.push((0..8).map(|k| line(&format!("M{},{} Q{},{} {},{}", n(100.0 + (k as f64 - 3.5) * wide * 0.2), n(hl - 2.0), n(100.0 + (k as f64 - 3.5) * wide * 0.18), n(top + 8.0), n(100.0 + (k as f64 - 3.5) * wide * 0.1), n(top + 2.0)), &mix(&skin, &hair, 0.4), 1.3, "")).collect());
            }
            if style == "swept" {
                out.push(path(&format!("M{},{} C{},{} {},{} {},{} C{},{} {},{} {},{} Z", n(100.0 - wide), n(cy - 26.0), n(100.0 - wide * 0.7), n(top - 18.0), n(100.0 + wide * 0.7), n(top - 18.0), n(100.0 + wide + 1.0), n(cy - 24.0), n(100.0 + wide * 0.4), n(hl - 6.0), n(100.0 - wide * 0.1), n(hl + 12.0), n(100.0 - wide), n(cy - 26.0)), &hair, None, ""));
            }
        }
    }

    // beards
    let beard = male && young == 0.0 && beard_kind != "shaven" && !(beard_kind == "free" && hr.random() < 0.4) || (male && stout && young == 0.0);
    if beard {
        let kind = if stout || beard_kind == "full" { 0 } else if beard_kind == "trimmed" { 1 } else { (hr.below(3)) as i32 };
        let len = if stout { 28.0 + hr.random() * 8.0 } else if kind == 0 { 12.0 + hr.random() * 14.0 } else { 3.0 };
        if kind == 0 {
            out.push(path(&format!("M{},{} C{},{} {},{} 100,{} C{},{} {},{} {},{} C{},{} {},{} 100,{} C{},{} {},{} {},{} Z",
                n(100.0 + wide * 0.93), n(cy + 8.0), n(100.0 + jaw * 1.02), n(chin - 22.0), n(100.0 + chinw + 12.0), n(chin + len * 0.7), n(chin + len),
                n(100.0 - chinw - 12.0), n(chin + len * 0.7), n(100.0 - jaw * 1.02), n(chin - 22.0), n(100.0 - wide * 0.93), n(cy + 8.0),
                n(100.0 - wide * 0.7), n(my - 4.0), n(100.0 - mw - 8.0), n(my - 10.0), n(my + 2.0),
                n(100.0 + mw + 8.0), n(my - 10.0), n(100.0 + wide * 0.7), n(my - 4.0), n(100.0 + wide * 0.93), n(cy + 8.0)), &hair, None, ""));
            out.push((-3..=3).map(|k| line(&format!("M{},{} q{},8 {},{}", n(100.0 + k as f64 * 9.0), n(chin - 6.0), n(k as f64 * 0.8), n(k as f64 * 1.4), n((len - 4.0 - (k as f64).abs() * 3.0).max(3.0))), &hairlight, 0.8, "")).collect());
        } else if kind == 1 {
            out.push(path(&format!("M{},{} C{},{} {},{} {},{} C{},{} {},{} {},{} L{},{} Q100,{} {},{} Z",
                n(100.0 + wide * 0.9), n(cy + 24.0), n(100.0 + jaw * 0.98), n(chin - 16.0), n(100.0 + chinw), n(chin - 1.0), n(100.0), n(chin - 1.0),
                n(100.0 - chinw), n(chin - 1.0), n(100.0 - jaw * 0.98), n(chin - 16.0), n(100.0 - wide * 0.9), n(cy + 24.0),
                n(100.0 - mw - 6.0), n(my - 6.0), n(my - 14.0), n(100.0 + mw + 6.0), n(my - 6.0)), &hair, None, " opacity=\"0.32\""));
        }
        // moustache
        out.push(path(&format!("M100,{} C{},{} {},{} {},{} C{},{} {},{} 100,{} C{},{} {},{} {},{} C{},{} {},{} 100,{} Z",
            n(my - full - 3.0), n(100.0 + 8.0), n(my - full - 7.0), n(100.0 + mw), n(my - full - 2.0), n(100.0 + mw + 6.0), n(my + 3.0),
            n(100.0 + mw - 4.0), n(my - 4.0), n(100.0 + 8.0), n(my - full), n(my - full + 0.5),
            n(100.0 - 8.0), n(my - full), n(100.0 - mw + 4.0), n(my - 4.0), n(100.0 - mw - 6.0), n(my + 3.0),
            n(100.0 - mw), n(my - full - 2.0), n(100.0 - 8.0), n(my - full - 7.0), n(my - full - 3.0)), &hair, None, ""));
    }

    // headgear
    let (c0, c1, c2) = (&cols[0], &cols[1], &cols[2]);
    let hat_top = top - 18.0;
    match head.as_str() {
        "cap" => {
            out.push(path(&format!("M{},{} C{},{} {},{} {},{} Q100,{} {},{} Z", n(100.0 - wide - 4.0), n(hl + 8.0), n(100.0 - wide - 8.0), n(hat_top - 6.0), n(100.0 + wide + 8.0), n(hat_top - 6.0), n(100.0 + wide + 4.0), n(hl + 8.0), n(hl - 4.0), n(100.0 - wide - 4.0), n(hl + 8.0)), c0, Some((&mix(c0, "#000000", 0.3), 1.2)), ""));
            out.push(line(&format!("M{},{} Q100,{} {},{}", n(100.0 - wide - 4.0), n(hl + 7.0), n(hl - 6.0), n(100.0 + wide + 4.0), n(hl + 7.0)), c1, 3.0, ""));
        }
        "brimmed hat" => {
            out.push(oval(100.0, hl + 2.0, wide + 34.0, 11.0, c0, &format!(" stroke=\"{}\" stroke-width=\"1.2\"", mix(c0, "#000000", 0.3))));
            out.push(path(&format!("M{},{} C{},{} {},{} {},{} Z", n(100.0 - wide + 2.0), n(hl), n(100.0 - wide + 4.0), n(hat_top - 4.0), n(100.0 + wide - 4.0), n(hat_top - 4.0), n(100.0 + wide - 2.0), n(hl)), c0, Some((&mix(c0, "#000000", 0.3), 1.2)), ""));
            out.push(line(&format!("M{},{} Q100,{} {},{}", n(100.0 - wide + 2.0), n(hl - 3.0), n(hl + 5.0), n(100.0 + wide - 2.0), n(hl - 3.0)), c1, 4.0, ""));
        }
        "headcloth" => {
            out.push(path(&format!("M{},{} C{},{} {},{} {},{} C{},{} {},{} {},{} Z", n(100.0 - wide - 6.0), n(cy + 24.0), n(100.0 - wide - 10.0), n(top - 14.0), n(100.0 + wide + 10.0), n(top - 14.0), n(100.0 + wide + 6.0), n(cy + 24.0), n(100.0 + wide - 2.0), n(cy - 18.0), n(100.0 + wide * 0.5), n(hl + 2.0), n(100.0), n(hl - 2.0)), c0, Some((&mix(c0, "#000000", 0.3), 1.2)), ""));
            out.push(line(&format!("M{},{} Q100,{} {},{}", n(100.0 - wide - 2.0), n(hl + 6.0), n(hl - 8.0), n(100.0 + wide + 2.0), n(hl + 6.0)), c1, 4.0, ""));
        }
        "wound cloth" => {
            out.push(path(&format!("M{},{} C{},{} {},{} {},{} C{},{} {},{} {},{} Z", n(100.0 - wide - 5.0), n(hl + 14.0), n(100.0 - wide - 14.0), n(top - 30.0), n(100.0 + wide + 14.0), n(top - 30.0), n(100.0 + wide + 5.0), n(hl + 14.0), n(100.0 + wide * 0.5), n(hl - 4.0), n(100.0 - wide * 0.5), n(hl - 4.0), n(100.0 - wide - 5.0), n(hl + 14.0)), c0, Some((&mix(c0, "#000000", 0.3), 1.2)), ""));
            out.push((0..3).map(|k| line(&format!("M{},{} Q100,{} {},{}", n(100.0 - wide - 4.0 + k as f64 * 3.0), n(hl + 10.0 - k as f64 * 9.0), n(hl - 14.0 - k as f64 * 9.0), n(100.0 + wide + 4.0 - k as f64 * 3.0), n(hl + 6.0 - k as f64 * 9.0)), &mix(c0, "#000000", 0.25), 1.4, "")).collect());
            out.push(line(&format!("M{},{} Q100,{} {},{}", n(100.0 - wide - 4.0), n(hl + 14.0), n(hl + 4.0), n(100.0 + wide + 4.0), n(hl + 14.0)), c1, 3.0, ""));
        }
        "hood" => {
            out.push(path(&format!("M{},{} C{},{} {},{} {},{} L{},{} C{},{} {},{} {},{} Q100,{} {},{} C{},{} {},{} {},{} Z",
                n(100.0 - wide - 12.0), n(214.0), n(100.0 - wide - 30.0), n(150.0), n(100.0 - wide - 22.0), n(top - 22.0), n(100.0), n(top - 22.0),
                n(100.0 + 0.0), n(top - 22.0), n(100.0 + wide + 22.0), n(top - 22.0), n(100.0 + wide + 30.0), n(150.0), n(100.0 + wide + 12.0), n(214.0), n(hl + 16.0), n(100.0 + wide - 4.0), n(cy + 20.0), n(100.0 + wide - 2.0), n(hl - 4.0), n(100.0 + wide * 0.5), n(hl - 6.0), n(100.0), n(hl - 6.0)), c0, Some((&mix(c0, "#000000", 0.3), 1.2)), " fill-rule=\"evenodd\""));
            out.push(path(&format!("M{},{} C{},{} {},{} {},{} C{},{} {},{} {},{}", n(100.0 - wide + 2.0), n(cy + 14.0), n(100.0 - wide), n(hl + 2.0), n(100.0 - wide * 0.5), n(hl - 6.0), n(100.0), n(hl - 6.0), n(100.0 + wide * 0.5), n(hl - 6.0), n(100.0 + wide), n(hl + 2.0), n(100.0 + wide - 2.0), n(cy + 14.0)), "none", Some((&mix("#e8ddc8", c0, 0.2), 6.0)), " stroke-dasharray=\"2 3\" opacity=\"0.9\""));
        }
        "fur hat" => {
            let fur = ["#5a4632", "#8d7a63", "#cfc3ab", "#3b332c"][(p.key.unsigned_abs() % 4) as usize];
            out.push(path(&format!("M{},{} C{},{} {},{} {},{} Q100,{} {},{} Z", n(100.0 - wide - 4.0), n(hl + 8.0), n(100.0 - wide - 9.0), n(top - 34.0), n(100.0 + wide + 9.0), n(top - 34.0), n(100.0 + wide + 4.0), n(hl + 8.0), n(hl - 3.0), n(100.0 - wide - 4.0), n(hl + 8.0)), c0, Some((&mix(c0, "#000000", 0.3), 1.2)), ""));
            out.push(both(|s| path(&format!("M{},{} C{},{} {},{} {},{} Q{},{} {},{} Z", n(100.0 + s * (wide - 6.0)), n(hl + 3.0), n(100.0 + s * (wide + 13.0)), n(hl + 5.0), n(100.0 + s * (wide + 16.0)), n(cy + 4.0), n(100.0 + s * (wide + 10.0)), n(cy + 30.0), n(100.0 + s * (wide + 6.0)), n(cy + 38.0), n(100.0 + s * (wide + 2.0)), n(cy + 29.0)), c0, Some((&mix(c0, "#000000", 0.3), 1.0)), "")));
            out.push(line(&format!("M{},{} Q100,{} {},{}", n(100.0 - wide - 3.0), n(hl + 6.0), n(hl - 8.0), n(100.0 + wide + 3.0), n(hl + 6.0)), fur, 14.0, " stroke-dasharray=\"3 2\""));
        }
        "headband" => out.push(line(&format!("M{},{} Q100,{} {},{}", n(100.0 - wide - 1.0), n(hl + 9.0), n(hl - 6.0), n(100.0 + wide + 1.0), n(hl + 9.0)), c1, 5.0, "")),
        "circlet" => {
            out.push(line(&format!("M{},{} Q100,{} {},{}", n(100.0 - wide - 1.0), n(hl + 7.0), n(hl - 6.0), n(100.0 + wide + 1.0), n(hl + 7.0)), &metal, 4.0, ""));
            out.push(oval(100.0, hl - 1.0, 4.0, 4.0, c2, &format!(" stroke=\"{metal}\" stroke-width=\"1.2\"")));
        }
        "tall hat" => {
            out.push(path(&format!("M{},{} L{},{} L{},{} L{},{} Z", n(100.0 - wide + 2.0), n(hl + 6.0), n(100.0 - wide * 0.55), n(hat_top - 34.0), n(100.0 + wide * 0.55), n(hat_top - 34.0), n(100.0 + wide - 2.0), n(hl + 6.0)), c0, Some((&mix(c0, "#000000", 0.3), 1.2)), ""));
            out.push(line(&format!("M{},{} Q100,{} {},{}", n(100.0 - wide + 2.0), n(hl + 2.0), n(hl - 6.0), n(100.0 + wide - 2.0), n(hl + 2.0)), &metal, 4.0, ""));
        }
        "plumes" => {
            out.push(line(&format!("M{},{} Q100,{} {},{}", n(100.0 - wide - 1.0), n(hl + 8.0), n(hl - 6.0), n(100.0 + wide + 1.0), n(hl + 8.0)), c1, 4.0, ""));
            out.push((0..5).map(|k| { let a = -0.9 + 0.45 * k as f64; let (x, y) = (100.0 + a * 12.0, hl - 2.0); path(&format!("M{},{} Q{},{} {},{} Q{},{} {},{} Z", n(x), n(y), n(x + a * 18.0 - 6.0), n(y - 22.0), n(x + a * 30.0), n(y - 44.0 + a.abs() * 8.0), n(x + a * 18.0 + 7.0), n(y - 22.0), n(x), n(y)), if k % 2 == 0 { c1 } else { c2 }, Some((&mix(c1, "#000000", 0.4), 0.8)), "") }).collect());
        }
        _ => {}
    }
    let _ = covering;
    if ornament == "earrings" {
        out.push(both(|s| oval(100.0 + s * (wide + 3.0), cy + 18.0, 2.6, 4.0, &metal, "")));
    }
    if ornament == "hair ornaments" && !hidden && !bald {
        out.push([(-0.8, 16.0), (0.82, 12.0), (0.45, -2.0)].iter().map(|&(x, y)| oval(100.0 + x * wide, top + y, 3.0, 3.0, &metal, &format!(" stroke=\"{}\" stroke-width=\"0.8\"", mix(&metal, "#000000", 0.4)))).collect());
    }

    // the marks of a made-up people
    out.push(marks(p, wide, top, cy, my, chin, eyey, apart, ew, eh, by, mw, young, &skin, &deep, &shade, &eye, &hairlight, male));

    if young > 0.0 {
        let s = 1.0 - 0.22 * young;
        let inner: Vec<String> = out.drain(figure..).collect();
        out.push(format!("<g transform=\"translate(100 {H}) scale({}) translate(-100 -{H})\">{}</g>", n(s), inner.concat()));
    }
    if notable {
        if let Some(a) = p.arms {
            out.push(crate::emblems::pennant(a, 12.0, 10.0, 40.0));
        }
    }
    out.push(format!("<rect x=\"1.5\" y=\"1.5\" width=\"{}\" height=\"{}\" fill=\"none\" stroke=\"#4a3b28\" stroke-width=\"3\"/>", W - 3.0, H - 3.0));
    if p.lamp {
        out.push(line(&format!("M{},{} Q100,{} {},{}", n(100.0 - wide - 1.0), n(hl + 12.0), n(hl - 6.0), n(100.0 + wide + 1.0), n(hl + 12.0)), "#3f2d1e", 5.5, ""));
        out.push(oval(100.0, hl + 3.0, 15.0, 15.0, "#ffd97a", " opacity=\"0.28\""));
        out.push(oval(100.0, hl + 3.0, 7.5, 7.5, "#8a6a3a", " stroke=\"#4d3a1c\" stroke-width=\"1.4\""));
        out.push(oval(100.0, hl + 3.0, 4.2, 4.2, "#fff1b8", ""));
    }
    let size = p.size.max(24);
    format!("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 {W} {H}\" width=\"{size}\" height=\"{}\">{}</svg>", (size as f64 * H / W).round(), out.concat())
}

#[allow(clippy::too_many_arguments)]
fn marks(p: &Person, wide: f64, top: f64, cy: f64, my: f64, _chin: f64, _eyey: f64, apart: f64, ew: f64, eh: f64, by: f64, mw: f64,
         young: f64, _skin: &str, deep: &str, _shade: &str, eye: &str, light: &str, male: bool) -> String {
    let m = |name: &str| p.marks.iter().any(|x| x == name);
    let pick: u32 = p.marks.iter().flat_map(|s| s.bytes()).map(u32::from).sum();
    let bone = ["#e8dcc0", "#a8957a", "#5a4a3c", "#c8a266"][(pick % 4) as usize];
    let dye = ["#8f2f2a", "#2c5d77", "#e9e2cf", "#2d4a2c", "#5b2f6e"][(pick % 5) as usize];
    let edge = mix(bone, "#1a100a", 0.55);
    let grown = 1.0 - 0.65 * young;
    let base = top + 16.0;
    let mut out = String::new();
    if m("scales") {
        for s in [1.0, -1.0] {
            for row in 0..4 {
                for k in 0..4 {
                    let x = 100.0 + s * (wide * 0.42 + k as f64 * 9.0 + (row % 2) as f64 * 4.5);
                    if (x - 100.0).abs() < wide * 0.9 {
                        let y = cy + 18.0 + row as f64 * 8.0;
                        out += &line(&format!("M{},{} Q{},{} {},{}", n(x - 4.0), n(y), n(x), n(y + 6.0), n(x + 4.0), n(y)), deep, 1.4, " opacity=\"0.75\"");
                    }
                }
            }
        }
    }
    if m("markings") {
        out += &both(|s| (0..3).map(|k| line(&format!("M{},{} Q{},{} {},{}", n(100.0 + s * (wide * 0.42 + k as f64 * 3.0)), n(cy + 17.0 + k as f64 * 9.0), n(100.0 + s * wide * 0.65), n(cy + 16.0 + k as f64 * 9.0), n(100.0 + s * wide * 0.88), n(cy + 8.0 + k as f64 * 9.0)), dye, 3.2, " opacity=\"0.85\"")).collect());
        out += &oval(100.0, by - 9.0, 3.4, 5.5, dye, " opacity=\"0.85\"");
    }
    if m("brow_ridge") {
        out += &both(|s| line(&format!("M{},{} Q{},{} {},{}", n(100.0 + s * 4.0), n(by - 1.0), n(100.0 + s * apart), n(by - 11.0), n(100.0 + s * (apart + ew + 8.0)), n(by)), deep, 6.5, " opacity=\"0.38\"") + &line(&format!("M{},{} Q{},{} {},{}", n(100.0 + s * 6.0), n(by - 5.0), n(100.0 + s * apart), n(by - 15.0), n(100.0 + s * (apart + ew + 6.0)), n(by - 4.0)), light, 1.4, " opacity=\"0.3\""));
    }
    if m("third_eye") {
        let (x, y, w, h) = (100.0, top + 30.0, ew * 0.95, eh * 1.05);
        out += &path(&format!("M{},{} Q{},{} {},{} Q{},{} {},{} Z", n(x - w), n(y), n(x), n(y - h * 1.5), n(x + w), n(y), n(x), n(y + h * 1.3), n(x - w), n(y)), "#f4efe8", Some((deep, 1.5)), "");
        out += &oval(x, y, h * 0.7, h * 0.7, eye, "");
        out += &oval(x, y, h * 0.3, h * 0.3, "#0d0806", "");
    }
    if m("tusks") {
        let up = 15.0 * grown * if male { 1.15 } else { 0.85 };
        out += &both(|s| path(&format!("M{},{} Q{},{} {},{} Q{},{} {},{} Z", n(100.0 + s * mw * 0.78), n(my + 3.0), n(100.0 + s * mw * 0.95), n(my - up * 0.4), n(100.0 + s * mw * 0.8), n(my - up), n(100.0 + s * mw * 0.55), n(my - up * 0.35), n(100.0 + s * mw * 0.42), n(my + 2.0)), "#f4ecd8", Some((deep, 1.1)), ""));
    }
    if m("horns") {
        let (x, rise) = (wide * 0.48, 48.0 * grown);
        out += &both(|s| path(&format!("M{},{} C{},{} {},{} {},{} C{},{} {},{} {},{} Z", n(100.0 + s * (x - 8.0)), n(base + 3.0), n(100.0 + s * (x - 5.0)), n(base - rise * 0.6), n(100.0 + s * (x + 8.0)), n(base - rise), n(100.0 + s * (x + 24.0)), n(base - rise - 4.0), n(100.0 + s * (x + 17.0)), n(base - rise * 0.65), n(100.0 + s * (x + 11.0)), n(base - rise * 0.3), n(100.0 + s * (x + 11.0)), n(base - 2.0)), bone, Some((&edge, 1.4)), ""));
    }
    if m("ram_horns") {
        let x = wide * 0.62;
        out += &both(|s| {
            let d = format!("M{},{} C{},{} {},{} {},{} Q{},{} {},{}", n(100.0 + s * x), n(base + 2.0), n(100.0 + s * (x + 36.0 * grown)), n(base - 22.0 * grown), n(100.0 + s * (x + 52.0 * grown)), n(base + 46.0 * grown), n(100.0 + s * (x + 22.0 * grown)), n(base + 50.0 * grown), n(100.0 + s * (x + 6.0)), n(base + 44.0 * grown), n(100.0 + s * (x + 19.0 * grown)), n(base + 28.0 * grown));
            line(&d, &edge, 14.0 * grown + 2.0, "") + &line(&d, bone, 11.0 * grown, "")
        });
    }
    if m("antlers") {
        let (x, rise) = (wide * 0.4, (base - 8.0) * grown);
        out += &both(|s| {
            let beam = format!("M{},{} C{},{} {},{} {},{}", n(100.0 + s * x), n(base), n(100.0 + s * (x + 6.0)), n(base - rise * 0.5), n(100.0 + s * (x + 22.0)), n(base - rise * 0.6), n(100.0 + s * (x + 30.0)), n(base - rise));
            let tines = format!("M{},{} q{},-2 {},{} M{},{} q{},-12 {},{}", n(100.0 + s * (x + 6.0)), n(base - rise * 0.32), n(s * 14.0), n(s * 22.0), n(-14.0 * grown), n(100.0 + s * (x + 15.0)), n(base - rise * 0.55), n(-s * 5.0), n(-s * 2.0), n(-22.0 * grown));
            line(&beam, &edge, 7.0, "") + &line(&tines, &edge, 5.5, "") + &line(&beam, bone, 4.6, "") + &line(&tines, bone, 3.2, "")
        });
    }
    if m("crest") {
        for k in [-3i32, 3, -2, 2, -1, 1, 0] {
            let (x, y, h) = (100.0 + k as f64 * 8.5, top - 3.0 + (k.abs() as f64) * 2.5, (27.0 - k.abs() as f64 * 5.0) * grown);
            out += &path(&format!("M{},{} Q{},{} {},{} Q{},{} {},{} Z", n(x - 5.5), n(y + 6.0), n(x - 1.0), n(y - h * 0.6), n(x + k as f64 * 1.5), n(y - h), n(x + 4.0), n(y - h * 0.4), n(x + 5.5), n(y + 6.0)), bone, Some((&edge, 1.2)), "");
        }
    }
    if m("feathers") {
        for (k, (dx, dy)) in [(20.0, -44.0), (31.0, -26.0), (36.0, -5.0)].iter().enumerate() {
            let (x0, y0) = (100.0 + wide - 5.0, cy - 18.0 + k as f64 * 5.0);
            let (x1, y1) = (x0 + dx * grown, y0 + dy * grown);
            let (mx, myy) = ((x0 + x1) / 2.0, (y0 + y1) / 2.0);
            let c = mix(dye, "#e9e2cf", 0.18 * k as f64);
            out += &path(&format!("M{},{} Q{},{} {},{} Q{},{} {},{} Z", n(x0), n(y0), n(mx - dy * 0.17), n(myy + dx * 0.17), n(x1), n(y1), n(mx + dy * 0.17), n(myy - dx * 0.17), n(x0), n(y0)), &c, Some((&mix(&c, "#000000", 0.45), 1.1)), "");
        }
    }
    out
}

/// A sample face for a build and marks, before any history.
pub fn face_sample(seed: i64, body: &str, marks: &[String], hue: Option<usize>) -> String {
    let seed = if seed == i64::MIN { i64::MAX } else { seed };
    let mut g = Stream::new(seed.abs(), "portraits.sample", 0, 0);
    let features = std::array::from_fn(|_| 0.2 + 0.6 * g.random());
    let person = Person {
        features, key: seed.abs(), seed: seed.abs(), body, male: seed % 2 != 0, age: 0.5, temp: 12.0, rain: 900.0, size: 96,
        notable: false, marks, dress: None, arms: None, hue: hue.map(|k| (k, 0.8)), lamp: false,
    };
    draw(&person)
}
