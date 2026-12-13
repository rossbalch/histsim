//! How each foundation writes its words (the spelling half of legacy/python/histsim/sim/tongues_found.py). A scheme belongs to a
//! lineage: a language is written as its foundation was, whatever its sounds have become.

use crate::sounds::{self, code, sound, token, TABLE};

/// A table of sound token → letters.
type Letters = &'static [(&'static str, &'static str)];

fn get(table: Letters, key: &str) -> Option<&'static str> {
    table.iter().find(|p| p.0 == key).map(|p| p.1)
}

/// Palatals and ejectives, in fashions without letters of their own for them.
const SOFT: Letters = &[
    ("tj", "t"), ("dj", "d"), ("sj", "s"), ("zj", "z"), ("lj", "l"), ("rj", "r"), ("pj", "p"), ("bj", "b"),
    ("mj", "m"), ("vj", "v"), ("ny", "n"), ("p'", "p"), ("t'", "t"), ("k'", "k"), ("q'", "k"), ("ts'", "ts"),
    ("ch'", "ch"),
];

/// A fashion whose own letters give way to the soft ones.
fn soft_first<'a>(table: Letters, key: &'a str) -> &'a str {
    get(SOFT, key).or_else(|| get(table, key)).unwrap_or(key)
}

/// A fashion whose own letters come before the soft ones.
fn own_first<'a>(table: Letters, key: &'a str) -> &'a str {
    get(table, key).or_else(|| get(SOFT, key)).unwrap_or(key)
}

fn vowel(t: &str) -> bool {
    TABLE.iter().any(|s| s.1 && s.0 == t)
}

fn base(t: &str) -> &str {
    t.strip_suffix(':').unwrap_or(t)
}

/// Tokens with long vowels (two alike) joined into one item ("a:" …).
fn paired(ts: &[&'static str]) -> Vec<String> {
    let mut out = Vec::new();
    let mut k = 0;
    while k < ts.len() {
        if k + 1 < ts.len() && ts[k] == ts[k + 1] && vowel(ts[k]) {
            out.push(format!("{}:", ts[k]));
            k += 2;
        } else {
            out.push(ts[k].to_string());
            k += 1;
        }
    }
    out
}

/// Long vowels ("a:") and the scheme's diphthongs ("a+i") joined into one item each.
fn units(ts: &[String], diphthongs: &[(&str, &str)]) -> Vec<String> {
    let mut out = Vec::new();
    let mut k = 0;
    while k < ts.len() {
        let t = base(&ts[k]);
        let next = ts.get(k + 1);
        if ts[k].ends_with(':') {
            out.push(ts[k].clone());
        } else if let Some(n) = next.filter(|n| !n.ends_with(':') && diphthongs.contains(&(t, n.as_str()))) {
            out.push(format!("{t}+{n}"));
            k += 1;
        } else {
            out.push(t.to_string());
        }
        k += 1;
    }
    out
}

fn is_v(u: Option<&str>) -> bool {
    u.is_some_and(|u| u.ends_with(':') || u.contains('+') || vowel(u))
}

fn short(u: Option<&str>) -> bool {
    u.is_some_and(|u| vowel(u) && !matches!(u, "an" | "on" | "en"))
}

/// The items before and after the k-th.
fn around(us: &[String], k: usize) -> (Option<&str>, Option<&str>) {
    (k.checked_sub(1).map(|p| us[p].as_str()), us.get(k + 1).map(String::as_str))
}

fn one_of(x: Option<&str>, set: &[&str]) -> bool {
    x.is_some_and(|x| set.contains(&x))
}

// ── the fashions ──
const ENGLISH: Letters = &[
    ("kw", "qu"), ("ch", "ch"), ("sh", "sh"), ("zh", "s"), ("th", "th"), ("dh", "th"), ("kh", "gh"), ("x", "gh"),
    ("gh", "gh"), ("ny", "ni"), ("ll", "ll"), ("j", "y"), ("jh", "j"), ("ts", "ts"), ("dz", "ds"), ("q", "k"),
    ("ae", "a"), ("y", "u"), ("oe", "ur"), ("ih", "i"), ("an", "an"), ("on", "on"), ("en", "en"), ("pf", "pf"),
    ("shch", "sh"), ("mb", "mb"), ("nd", "nd"), ("ngg", "ng"), ("nj", "nj"), ("nz", "nz"),
];

fn english(ts: &[String]) -> Vec<String> {
    let us = units(
        ts,
        &[("a", "i"), ("e", "i"), ("o", "u"), ("@", "u"), ("a", "u"), ("o", "i"), ("i", "@"), ("e", "@"), ("u", "@")],
    );
    let n = us.len();
    let mut out: Vec<String> = Vec::new();
    let mut magic = false;
    for k in 0..n {
        let u = us[k].as_str();
        let (prv, nxt) = around(&us, k);
        let last = nxt.is_none();
        let one_c_end = k + 2 == n && !is_v(nxt); // one consonant, then the end
        let mut s: String;
        if is_v(Some(u)) {
            s = if u.contains('+') || u.ends_with(':') {
                let table = match u {
                    "a+i" => Some(("y", "i", "i")),
                    "e+i" => Some(("ay", "a", "ai")),
                    "o+u" | "@+u" => Some(("ow", "o", "oa")),
                    "a+u" => Some(("ow", "ou", "ou")),
                    "o+i" => Some(("oy", "oi", "oi")),
                    "i+@" => Some(("ear", "ear", "ear")),
                    "e+@" => Some(("air", "air", "air")),
                    "u+@" => Some(("oor", "oor", "oor")),
                    "i:" => Some(("ee", "ee", "ee")),
                    "u:" => Some(("oo", "oo", "oo")),
                    "e:" => Some(("ea", "ea", "ea")),
                    "@:" => Some(("er", "er", "er")),
                    _ => None,
                };
                if u == "a:" || u == "o:" {
                    let r_near = prv == Some("r") || nxt == Some("r");
                    if u == "a:" {
                        if r_near { "a" } else { "ar" }.into()
                    } else {
                        if r_near || last { "aw" } else { "or" }.into()
                    }
                } else if let Some((end, magic_e, middle)) = table {
                    let s = if last { end } else if one_c_end { magic_e } else { middle };
                    magic = one_c_end && matches!(s, "i" | "a" | "o");
                    s.into()
                } else {
                    soft_first(ENGLISH, base(u)).into()
                }
            } else {
                match u {
                    "i" => if last && k > 0 { "y" } else { "i" }.into(),
                    "u" => if last { "ew" } else { "u" }.into(),
                    "@" => if last { "er" } else { "e" }.into(),
                    _ => soft_first(ENGLISH, u).into(),
                }
            };
        } else {
            let short_before = short(prv);
            if u == "k" && nxt == Some("s") && k + 2 == n {
                out.push("x".into());
                break;
            }
            s = if u == "k" {
                if last {
                    if short_before { "ck" } else { "k" }.into()
                } else if one_of(nxt, &["i", "e", "ae", "y", "ih", "i:", "e:", "e+i", "i+@", "e+@", "@", "@:"]) {
                    "k".into()
                } else {
                    "c".into()
                }
            } else if last && u == "v" {
                "ve".into()
            } else if last && u == "z" {
                "ze".into()
            } else if last && u == "jh" {
                if short_before { "dge" } else { "ge" }.into()
            } else if last && u == "ch" {
                if short_before { "tch" } else { "ch" }.into()
            } else if last && matches!(u, "l" | "s" | "f") && short_before && n <= 4 {
                format!("{u}{u}")
            } else {
                soft_first(ENGLISH, u).into()
            };
            if last && magic {
                s.push('e');
            }
        }
        out.push(s);
    }
    out
}

const GERMAN: Letters = &[
    ("ts", "z"), ("sh", "sch"), ("ch", "tsch"), ("jh", "dsch"), ("zh", "sch"), ("z", "s"), ("v", "w"), ("kh", "ch"),
    ("x", "ch"), ("gh", "g"), ("kw", "qu"), ("y", "ü"), ("oe", "ö"), ("ae", "ä"), ("@", "e"), ("ih", "i"),
    ("th", "th"), ("dh", "d"), ("ll", "l"), ("ny", "nj"), ("q", "k"), ("dz", "ds"), ("an", "an"), ("on", "on"),
    ("en", "en"), ("shch", "schtsch"), ("mb", "mb"), ("nd", "nd"), ("ngg", "ng"), ("nj", "ndsch"), ("nz", "nz"),
];

const GER_PAIRS: [&str; 17] =
    ["ae", "oe", "ue", "ie", "ei", "eu", "au", "ee", "aa", "oo", "ai", "äu", "üe", "öe", "äe", "uu", "ii"];

fn german(ts: &[String]) -> Vec<String> {
    let us = units(ts, &[("a", "i"), ("a", "u"), ("o", "i"), ("o", "y")]);
    let n = us.len();
    let mut out: Vec<String> = Vec::new();
    let g = |key: &str| -> String { soft_first(GERMAN, key).into() };
    for k in 0..n {
        let u = us[k].as_str();
        let (prv, nxt) = around(&us, k);
        let last = nxt.is_none();
        let b = base(u);
        let after_v = is_v(prv) && prv != Some("@");
        let mut s: String = if u == "@" && after_v {
            // a schwa after a full vowel: before r it is the r's own colour (Meer), else a written h breaks the hiatus
            let long = prv.is_some_and(|p| p.ends_with(':') && p != "i:");
            if nxt == Some("r") { "" } else if long { "e" } else { "he" }.into()
        } else if u == "a+i" {
            "ei".into()
        } else if u == "a+u" {
            "au".into()
        } else if u == "o+i" || u == "o+y" {
            "eu".into()
        } else if u.ends_with(':') {
            if b == "i" {
                "ie".into()
            } else if nxt == Some("h") {
                g(b)
            } else if nxt == Some("@") || last || one_of(nxt, &["l", "m", "n", "r"]) {
                g(b) + "h" // Ruhe, Ehre
            } else if matches!(b, "a" | "e" | "o") {
                format!("{b}{b}")
            } else {
                g(b)
            }
        } else if u == "sh" && one_of(nxt, &["p", "t"]) && (k == 0 || is_v(prv)) {
            "s".into()
        } else if last && u == "k" && short(prv) {
            "ck".into()
        } else if last && u == "ts" && short(prv) {
            "tz".into()
        } else if u == "s" && last && prv.is_some_and(|p| p.ends_with(':')) {
            "ß".into()
        } else {
            g(u)
        };
        if is_v(Some(u)) && after_v && u != "@" && !s.is_empty() && !s.contains('h') {
            if let Some(before) = out.last().and_then(|o| o.chars().last()) {
                let pair: String = [before, s.chars().next().unwrap()].iter().collect();
                if GER_PAIRS.contains(&pair.as_str()) {
                    s = format!("h{s}"); // two vowels apart: Ruhe, not Ruee
                }
            }
        }
        out.push(s);
    }
    out
}

const FRENCH: Letters = &[
    ("sh", "ch"), ("ch", "tch"), ("jh", "dj"), ("ny", "gn"), ("kh", "ch"), ("x", "ch"), ("gh", "gu"), ("kw", "qu"),
    ("y", "u"), ("u", "ou"), ("oe", "eu"), ("@", "e"), ("ih", "i"), ("th", "t"), ("dh", "d"), ("ll", "l"),
    ("ts", "ts"), ("dz", "dz"), ("q", "c"), ("h", "h"), ("pf", "pf"), ("shch", "ch"), ("mb", "mb"), ("nd", "nd"),
    ("ngg", "ng"), ("nj", "ndj"), ("nz", "nz"),
];

fn french(ts: &[String]) -> Vec<String> {
    let us = units(ts, &[("w", "a"), ("w", "e"), ("w", "@"), ("w", "i"), ("w", "en"), ("w", "ae")]);
    let n = us.len();
    let mut out: Vec<String> = Vec::new();
    for k in 0..n {
        let u = us[k].as_str();
        let (prv, nxt) = around(&us, k);
        let b = base(u);
        let nb = nxt.map(|x| if x.contains('+') { x.split('+').next().unwrap() } else { base(x) });
        let front = one_of(nb, &["i", "e", "ae", "y", "@", "en", "ih", "oe"]);
        let vow_next = is_v(nxt) || nxt.is_some_and(|x| x.starts_with("w+"));
        let two_c = nxt.is_some() && !is_v(nxt) && k + 2 < n && !is_v(Some(&us[k + 2]));
        let mut s: String = if u.starts_with("w+") {
            match u {
                "w+a" => "oi",
                "w+e" => "oué",
                "w+@" => "oue",
                "w+i" => "oui",
                "w+en" => "oin",
                _ => "ouè",
            }
            .into()
        } else {
            match b {
                "k" => if front { "qu" } else { "c" }.into(),
                "g" => if front { "gu" } else { "g" }.into(),
                "s" => if nxt.is_none() {
                    if one_of(prv, &["an", "on", "en"]) { "ce" } else if !is_v(prv) { "s" } else { "ss" }
                } else if is_v(prv) && vow_next {
                    "ss"
                } else {
                    "s"
                }
                .into(),
                "z" => if is_v(prv) && vow_next { "s" } else { "z" }.into(),
                "zh" => if front { "g" } else { "j" }.into(),
                "j" => if prv == Some("i") {
                    if nxt.is_none() { "lle" } else { "ll" }
                } else if is_v(prv) {
                    if nxt.is_none() { "il" } else { "ill" }
                } else if k == 0 {
                    "y"
                } else {
                    "i"
                }
                .into(),
                "w" => "ou".into(),
                "e" => if two_c || (k + 2 == n && !is_v(nxt)) {
                    "e" // mer, fer: no accent when closed
                } else if nxt.is_none() && k > 0 {
                    // a final e, written as French writes it
                    if one_of(prv, &["s", "z", "sh", "zh"]) {
                        "ez"
                    } else if one_of(prv, &["l", "r"]) {
                        "et"
                    } else if one_of(prv, &["p", "b", "f", "v", "m", "n", "k", "g"]) {
                        "er"
                    } else {
                        "é"
                    }
                } else {
                    "é"
                }
                .into(),
                "ae" => if nxt.is_none() { "et" } else if k + 2 == n { "ai" } else if two_c { "e" } else { "è" }.into(),
                "o" => if nxt.is_none() && k > 0 {
                    let eau = one_of(prv, &["l", "r", "v", "b", "p", "s", "z", "sh", "zh", "m", "n"]);
                    if eau { "eau" } else { "ot" }
                } else {
                    "o"
                }
                .into(),
                "an" | "on" | "en" => {
                    let lab = one_of(nxt, &["p", "b", "m"]);
                    let mut s: String = match b {
                        "an" => if lab { "am" } else { "an" },
                        "on" => if lab { "om" } else { "on" },
                        _ => if lab { "im" } else { "in" },
                    }
                    .into();
                    if nxt == Some("r") {
                        s.push('d'); // (not anr: French put a d there, as in tendre)
                    }
                    s
                }
                _ => soft_first(FRENCH, b).into(),
            }
        };
        let keeps = matches!(b, "r" | "l" | "k" | "f" | "j");
        if nxt.is_none() && !is_v(Some(b)) && !keeps && !s.ends_with('e') {
            s.push('e'); // a final consonant is written with a mute e
        }
        out.push(s);
    }
    out
}

const LATIN: Letters = &[
    ("k", "c"), ("kw", "qu"), ("kh", "ch"), ("x", "ch"), ("ny", "gn"), ("sh", "s"), ("zh", "s"), ("ch", "c"),
    ("jh", "g"), ("ts", "z"), ("dz", "z"), ("@", "e"), ("ih", "i"), ("ll", "l"), ("gh", "g"), ("dh", "d"), ("q", "c"),
    ("an", "an"), ("on", "on"), ("en", "en"), ("pf", "f"), ("shch", "sc"), ("mb", "mb"), ("nd", "nd"), ("ngg", "ng"),
    ("nj", "ng"), ("nz", "nz"),
];

fn latin(ts: &[String]) -> Vec<String> {
    let mut out: Vec<String> = Vec::new();
    let mut k = 0;
    while k < ts.len() {
        let t = base(&ts[k]);
        let (prv, nxt) = around(ts, k);
        if t == "k" && one_of(nxt, &["s", "w"]) {
            out.push(if nxt == Some("s") { "x" } else { "qu" }.into());
            k += 2;
            continue;
        }
        let s = match t {
            "ng" => if nxt == Some("n") { "g" } else { "n" },
            "j" => "i",
            "w" => if prv.is_some_and(|p| !vowel(base(p))) { "u" } else { "v" },
            _ => soft_first(LATIN, t),
        };
        out.push(s.into());
        k += 1;
    }
    out
}

const RUSSIAN: Letters = &[
    ("kh", "kh"), ("x", "kh"), ("sh", "sh"), ("zh", "zh"), ("ch", "ch"), ("shch", "shch"), ("ts", "ts"), ("ih", "y"),
    ("y", "yu"), ("oe", "yo"), ("ae", "ya"), ("jh", "dzh"), ("w", "v"), ("gh", "g"), ("th", "f"), ("dh", "d"),
    ("ll", "l"), ("kw", "kv"), ("q", "k"), ("dz", "dz"), ("ng", "n"), ("an", "an"), ("on", "on"), ("en", "en"),
    ("pf", "pf"), ("mb", "mb"), ("nd", "nd"), ("ngg", "ng"), ("nj", "ndzh"), ("nz", "nz"),
];

fn russian(ts: &[String], name: bool) -> Vec<String> {
    let mut out: Vec<String> = Vec::new();
    for k in 0..ts.len() {
        let b = base(&ts[k]);
        let nxt = ts.get(k + 1).map(|t| base(t));
        let prv = k.checked_sub(1).map(|p| base(&ts[p]));
        let soft_before = prv.is_some_and(|p| get(SOFT, p).is_some() || p == "j");
        let open = !nxt.is_some_and(vowel);
        let s: String = if let Some(soft) = get(SOFT, b) {
            format!("{soft}{}", if open && !name { "'" } else { "" })
        } else if b == "j" && prv == Some("ih") && open {
            continue; // -yy written -y
        } else if b == "ih"
            && (one_of(prv, &["zh", "sh", "ch", "shch"])
                || (nxt == Some("j") && ts.get(k + 2).is_some_and(|t| vowel(base(t)))))
        {
            "i".into() // zhi, shi: never zhy; nor yya
        } else if b == "j" {
            if let Some(v) = nxt.filter(|n| vowel(n)) {
                // with the vowel after it: ya, yu, ye
                let after = match v {
                    "a" | "@" => "a",
                    "u" => "u",
                    "o" => "o",
                    "e" => "e",
                    "i" => "i",
                    _ => "",
                };
                out.push(format!("y{after}"));
                continue;
            }
            "y".into()
        } else if vowel(b) && prv.is_some_and(|p| get(SOFT, p).is_some()) {
            match b {
                "a" => "ya",
                "u" => "yu",
                "o" => "yo",
                "e" | "@" => "e",
                "i" | "ih" => "i",
                _ => get(RUSSIAN, b).unwrap_or(b),
            }
            .into()
        } else if vowel(b) && prv == Some("j") && k >= 1 {
            continue; // written with the y before it
        } else if b == "@" {
            if soft_before { "e" } else { "a" }.into()
        } else {
            get(RUSSIAN, b).unwrap_or(b).into()
        };
        out.push(s);
    }
    out
}

const JAPANESE: Letters = &[
    ("jh", "j"), ("j", "y"), ("kh", "h"), ("x", "h"), ("q", "k"), ("th", "s"), ("dh", "z"), ("l", "r"), ("ll", "r"),
    ("v", "b"), ("y", "yu"), ("oe", "e"), ("ae", "a"), ("@", "u"), ("ih", "i"), ("ng", "n"), ("gh", "g"),
    ("kw", "k"), ("dz", "z"), ("zh", "j"), ("an", "an"), ("on", "on"), ("en", "en"), ("pf", "f"), ("shch", "sh"),
    ("mb", "mb"), ("nd", "nd"), ("ngg", "ng"), ("nj", "nj"), ("nz", "nz"),
];

/// Hepburn: the sounds as Japanese writes them, si as shi, tu as tsu, hu as fu, kj as ky …
fn japanese(ts: &[String]) -> Vec<String> {
    let us = units(ts, &[("o", "u")]);
    let mut out: Vec<String> = Vec::new();
    for k in 0..us.len() {
        let u = us[k].as_str();
        let b = base(u);
        let (prv, nxt) = around(&us, k);
        let nb = match nxt {
            Some(x) if !x.contains('+') => Some(base(x)),
            Some("o+u") => Some("o"),
            _ => None,
        };
        let s: String = if u == "o+u" {
            "ō".into()
        } else if u.ends_with(':') {
            match b {
                "a" => "ā",
                "i" => "ii",
                "u" => "ū",
                "e" => "ē",
                "o" => "ō",
                _ => soft_first(JAPANESE, b),
            }
            .into()
        } else if matches!(b, "s" | "z" | "t" | "d") && nb == Some("i") {
            match b {
                "s" => "sh",
                "z" | "d" => "j",
                _ => "ch",
            }
            .into()
        } else if matches!(b, "t" | "d" | "h") && nb == Some("u") {
            match b {
                "t" => "ts",
                "d" => "z",
                _ => "f",
            }
            .into()
        } else if b == "w" && one_of(nb, &["i", "u", "e", "o"]) {
            String::new()
        } else if b == "j" && (one_of(nb, &["i", "e"]) || one_of(prv, &["sh", "ch", "jh"])) {
            String::new()
        } else if b == "n" && one_of(nb, &["b", "m", "p"]) {
            "m".into()
        } else if nb == Some(b) && !is_v(Some(b)) {
            match b {
                "ch" | "ts" => "t".into(),
                "sh" => "s".into(),
                _ => soft_first(JAPANESE, b).chars().take(1).collect(),
            }
        } else {
            soft_first(JAPANESE, b).into()
        };
        out.push(s);
    }
    out
}

const SWAHILI: Letters = &[
    ("jh", "j"), ("j", "y"), ("ng", "ng'"), ("ngg", "ng"), ("x", "kh"), ("q", "k"), ("y", "u"), ("oe", "o"),
    ("ae", "e"), ("@", "a"), ("ih", "i"), ("ll", "l"), ("zh", "j"), ("ts", "ts"), ("kw", "kw"), ("an", "an"),
    ("on", "on"), ("en", "en"), ("pf", "f"), ("shch", "sh"),
];

const POLYNESIAN: Letters = &[
    ("ʔ", "ʻ"), ("b", "p"), ("d", "t"), ("g", "k"), ("q", "k"), ("kh", "h"), ("x", "h"), ("gh", "k"), ("sh", "s"),
    ("zh", "s"), ("z", "s"), ("ch", "t"), ("jh", "t"), ("ts", "t"), ("dz", "t"), ("th", "t"), ("dh", "t"),
    ("ll", "l"), ("j", "i"), ("ny", "n"), ("kw", "ku"), ("y", "u"), ("oe", "e"), ("ae", "e"), ("@", "a"), ("ih", "i"),
    ("an", "an"), ("on", "on"), ("en", "en"), ("pf", "p"), ("shch", "s"), ("mb", "mp"), ("nd", "nt"), ("ngg", "ng"),
    ("nj", "nt"), ("nz", "ns"),
];

const MAYAN: Letters = &[
    ("ʔ", "'"), ("p'", "p'"), ("t'", "t'"), ("k'", "k'"), ("q'", "q'"), ("ts'", "tz'"), ("ch'", "ch'"), ("ts", "tz"),
    ("dz", "tz"), ("sh", "x"), ("zh", "x"), ("shch", "x"), ("kh", "j"), ("x", "j"), ("gh", "j"), ("b", "b'"),
    ("j", "y"), ("jh", "ch"), ("f", "p"), ("v", "w"), ("th", "t"), ("dh", "t"), ("z", "s"), ("ll", "l"), ("ng", "n"),
    ("ngg", "nk"), ("ny", "ñ"), ("kw", "kw"), ("y", "u"), ("oe", "e"), ("ae", "e"), ("@", "a"), ("ih", "i"),
    ("an", "an"), ("on", "on"), ("en", "en"), ("pf", "p"), ("mb", "mp"), ("nd", "nt"), ("nj", "nch"), ("nz", "ns"),
    ("g", "k"), ("d", "t"), ("tj", "t"), ("dj", "t"),
];

const ELVISH: Letters = &[
    ("k", "c"), ("kw", "qu"), ("q", "c"), ("q'", "c"), ("k'", "c"), ("kh", "h"), ("x", "h"), ("gh", "g"),
    ("sh", "hy"), ("zh", "s"), ("shch", "hy"), ("ch", "ty"), ("jh", "dy"), ("ts", "ts"), ("dz", "s"), ("z", "s"),
    ("dh", "d"), ("j", "y"), ("ll", "hl"), ("ny", "ny"), ("y", "i"), ("oe", "e"), ("ae", "ai"), ("@", "e"),
    ("ih", "i"), ("an", "an"), ("on", "on"), ("en", "en"), ("pf", "f"), ("ngg", "ng"), ("nj", "ndy"), ("nz", "ns"),
    ("ʔ", ""), ("tj", "ty"), ("lj", "ly"),
];

const ACUTE: Letters = &[("a", "á"), ("e", "é"), ("i", "í"), ("o", "ó"), ("u", "ú")];

const SYLVAN: Letters = &[
    ("k", "c"), ("q", "c"), ("k'", "c"), ("q'", "c"), ("kh", "ch"), ("x", "ch"), ("gh", "g"), ("dh", "dd"),
    ("v", "f"), ("f", "ff"), ("u", "w"), ("@", "y"), ("ih", "u"), ("j", "i"), ("y", "u"), ("oe", "e"), ("ae", "e"),
    ("ch", "tsh"), ("jh", "j"), ("sh", "sh"), ("zh", "s"), ("z", "s"), ("shch", "sh"), ("ts", "ts"), ("dz", "s"),
    ("kw", "cw"), ("ny", "ni"), ("an", "an"), ("on", "on"), ("en", "en"), ("pf", "ff"), ("ngg", "ng"), ("nj", "nj"),
    ("nz", "ns"), ("ʔ", ""),
];

const CIRCUMFLEX: Letters =
    &[("a", "â"), ("e", "ê"), ("i", "î"), ("o", "ô"), ("w", "ŵ"), ("y", "ŷ"), ("u", "û")];

/// An airy, old-book fashion: c for k, qu, hy and hw, an acute over a long vowel and a diaeresis over a final e or over
/// a vowel that does not join the one before.
fn elvish(ts: &[String]) -> Vec<String> {
    let mut out: Vec<String> = Vec::new();
    for k in 0..ts.len() {
        let t = ts[k].as_str();
        let b = base(t);
        let s: String = if t.ends_with(':') && vowel(b) {
            let e = own_first(ELVISH, b);
            get(ACUTE, e).map_or_else(|| e.repeat(2), str::to_string)
        } else {
            let mut s = own_first(ELVISH, b).to_string();
            let prev = k.checked_sub(1).map(|p| base(&ts[p]));
            let final_e = k + 1 == ts.len() && k > 0 && !prev.is_some_and(vowel);
            if b == "e" && (final_e || one_of(prev, &["a", "o", "e"])) {
                s = "ë".into();
            } else if b == "w" && out.last().is_some_and(|o| o == "c") {
                *out.last_mut().unwrap() = "qu".into(); // (k w as qu)
                s = String::new();
            }
            s
        };
        out.push(s);
    }
    out
}

/// Sound by sound from a table; a long vowel as `longs` writes it (without one, as a short one).
fn plain(ts: &[String], table: Letters, longs: Letters) -> Vec<String> {
    ts.iter()
        .map(|t| {
            let s = own_first(table, base(t));
            if t.ends_with(':') { get(longs, s).unwrap_or(s) } else { s }.to_string()
        })
        .collect()
}

const ARABIC: Letters = &[
    ("ʔ", "'"), ("jh", "j"), ("j", "y"), ("x", "kh"), ("@", "a"), ("ih", "i"), ("ae", "a"), ("oe", "u"), ("y", "u"),
    ("ng", "n"), ("ll", "l"), ("ny", "ni"), ("zh", "j"), ("an", "an"), ("on", "on"), ("en", "en"), ("shch", "sh"),
];
const ARABIC_LONG: Letters = &[("a", "ā"), ("i", "ī"), ("u", "ū"), ("e", "ē"), ("o", "ō")];

const NORSE: Letters = &[
    ("dh", "ð"), ("w", "v"), ("kh", "k"), ("x", "k"), ("gh", "g"), ("q", "k"), ("kw", "kv"), ("ch", "tj"),
    ("jh", "dj"), ("sh", "sj"), ("zh", "sj"), ("oe", "ö"), ("ae", "æ"), ("@", "u"), ("ih", "i"), ("ll", "ll"),
    ("ny", "nj"), ("an", "an"), ("on", "on"), ("en", "en"), ("z", "s"), ("shch", "sk"),
];

fn norse(ts: &[String]) -> Vec<String> {
    units(ts, &[("a", "i"), ("a", "u"), ("e", "i"), ("o", "u")])
        .into_iter()
        .map(|u| match u.as_str() {
            "a+i" => "æ".into(),
            "a+u" => "á".into(),
            "e+i" => "ei".into(),
            "o+u" => "ó".into(),
            _ => plain(&[u], NORSE, ACUTE).remove(0),
        })
        .collect()
}

const GREEK: Letters = &[
    ("kh", "ch"), ("x", "ch"), ("h", "ch"), ("gh", "g"), ("dh", "d"), ("f", "ph"), ("u", "ou"), ("j", "i"),
    ("jh", "j"), ("sh", "s"), ("zh", "z"), ("ch", "ts"), ("q", "k"), ("@", "e"), ("ae", "e"), ("oe", "e"),
    ("ih", "i"), ("ny", "ni"), ("ll", "l"), ("an", "an"), ("on", "on"), ("en", "en"), ("shch", "s"),
];

fn greek(ts: &[String]) -> Vec<String> {
    let mut out = Vec::new();
    let mut k = 0;
    while k < ts.len() {
        if base(&ts[k]) == "k" && ts.get(k + 1).is_some_and(|t| t == "s") {
            out.push("x".to_string());
            k += 2;
            continue;
        }
        out.extend(plain(&ts[k..k + 1], GREEK, &[]));
        k += 1;
    }
    out
}

const TURKISH: Letters = &[
    ("ch", "ç"), ("jh", "c"), ("sh", "ş"), ("zh", "j"), ("j", "y"), ("ih", "ı"), ("oe", "ö"), ("y", "ü"), ("kh", "h"),
    ("x", "h"), ("gh", "ğ"), ("q", "k"), ("th", "t"), ("dh", "d"), ("w", "v"), ("ae", "e"), ("@", "e"), ("kw", "kv"),
    ("ll", "l"), ("ny", "ny"), ("ng", "n"), ("an", "an"), ("on", "on"), ("en", "en"), ("shch", "ş"),
];

const HINDI: Letters = &[
    ("jh", "j"), ("j", "y"), ("x", "kh"), ("@", "a"), ("ih", "i"), ("ae", "e"), ("oe", "e"), ("y", "u"), ("ll", "l"),
    ("zh", "j"), ("ny", "ny"), ("an", "an"), ("on", "on"), ("en", "en"), ("shch", "sh"),
];
const HINDI_LONG: Letters = &[("a", "aa"), ("i", "ee"), ("u", "oo")];

const MANDARIN: Letters = &[
    ("dz", "z"), ("ts", "c"), ("x", "h"), ("kh", "h"), ("gh", "g"), ("q", "k"), ("@", "e"), ("ih", "i"), ("ae", "a"),
    ("oe", "e"), ("zh", "r"), ("dh", "d"), ("th", "t"), ("ll", "l"), ("ny", "ni"), ("an", "an"), ("on", "on"),
    ("en", "en"), ("shch", "sh"),
];

/// Pinyin-fashion (no tones): b, d, g unbreathed; j, q, x before i; z and c; y and w at a syllable's start.
fn mandarin(ts: &[String]) -> Vec<String> {
    let mut out: Vec<String> = Vec::new();
    for k in 0..ts.len() {
        let b = base(&ts[k]);
        let prv = k.checked_sub(1).map(|p| base(&ts[p]));
        let nxt = ts.get(k + 1).map(|t| base(t));
        let front = one_of(nxt, &["i", "y", "j"]);
        let starts = prv.is_none_or(vowel);
        let s = match b {
            "jh" => if front { "j" } else { "zh" },
            "ch" => if front { "q" } else { "ch" },
            "sh" => if front { "x" } else { "sh" },
            "j" => if starts { "y" } else { "i" },
            "w" => if starts { "w" } else { "u" },
            "y" => {
                if prv.is_none() { "yu" } else if one_of(prv, &["jh", "ch", "sh", "j"]) { "u" } else { "ü" }
            }
            "i" if prv.is_none() => "yi",
            "u" if prv.is_none() => "wu",
            "u" if prv == Some("a") => "o",
            _ => own_first(MANDARIN, b),
        };
        out.push(s.to_string());
    }
    out
}

const SPANISH: Letters = &[
    ("kw", "cu"), ("x", "j"), ("kh", "j"), ("gh", "g"), ("ny", "ñ"), ("sh", "x"), ("zh", "y"), ("jh", "y"),
    ("z", "s"), ("dh", "d"), ("ng", "n"), ("q", "c"), ("@", "e"), ("ih", "i"), ("y", "u"), ("oe", "e"), ("ae", "e"),
    ("an", "an"), ("on", "on"), ("en", "en"), ("shch", "x"),
];

/// Spanish orthography: c and qu, g and gu, ñ, j for the rough h, y, hu at the start of a word.
fn spanish(ts: &[String]) -> Vec<String> {
    let mut out: Vec<String> = Vec::new();
    for k in 0..ts.len() {
        let b = base(&ts[k]);
        let prv = k.checked_sub(1).map(|p| base(&ts[p]));
        let nxt = ts.get(k + 1).map(|t| base(t));
        let front = one_of(nxt, &["e", "i", "en", "ae", "ih"]);
        let s = match b {
            "k" => if front { "qu" } else { "c" },
            "g" => if front { "gu" } else { "g" },
            "th" => if front { "c" } else { "z" },
            "w" => if prv.is_none() { "hu" } else { "u" },
            "j" => if prv.is_none_or(vowel) { "y" } else { "i" },
            "i" if nxt.is_none() && prv.is_some_and(|p| vowel(p) && p != "i") => "y",
            _ => own_first(SPANISH, b),
        };
        out.push(s.to_string());
    }
    out
}

/// A word in the fashion of a lineage (None: the plain spelling). Names lose the marks that only help reading.
pub fn spell(word: &[u8], scheme: Option<&str>, name: bool) -> String {
    let Some(scheme) = scheme.filter(|s| !s.is_empty()) else {
        let s = sounds::spell(word);
        return if name { s.replace('\'', "").trim_start_matches('ʻ').to_string() } else { s };
    };
    let mut word = word.to_vec();
    // (other fashions have no letter for the glottal stop)
    if !matches!(scheme, "polynesian" | "mayan" | "arabic") {
        let stop = code(token("ʔ"));
        word.retain(|&x| x != stop);
    }
    // the velar nasal before k or g is written n everywhere (Latin writes g before n, and n before g, by itself)
    if scheme != "latin" {
        let (ng, n) = (code(token("ng")), code(token("n")));
        let velar = [code(token("k")), code(token("g")), code(token("kw"))];
        for i in 0..word.len().saturating_sub(1) {
            if word[i] == ng && velar.contains(&word[i + 1]) {
                word[i] = n;
            }
        }
    }
    let tokens: Vec<&'static str> = word.iter().filter_map(|&x| sound(x)).map(|s| TABLE[s].0).collect();
    let ts = paired(&tokens);
    let parts = match scheme {
        "english" => english(&ts),
        "german" => german(&ts),
        "french" => french(&ts),
        "latin" => latin(&ts),
        "russian" => russian(&ts, name),
        "japanese" => japanese(&ts),
        "swahili" | "polynesian" | "mayan" => ts
            .iter()
            .map(|t| {
                let b = base(t);
                let table = match scheme {
                    "swahili" => SWAHILI,
                    "polynesian" => POLYNESIAN,
                    _ => MAYAN,
                };
                let s = if scheme == "mayan" { own_first(table, b) } else { soft_first(table, b) };
                if !(t.ends_with(':') && vowel(b)) {
                    return s.to_string();
                }
                // a long vowel: a bar over it in the Pacific, else doubled
                let macron: Letters = &[("a", "ā"), ("e", "ē"), ("i", "ī"), ("o", "ō"), ("u", "ū")];
                match get(macron, s).filter(|_| scheme == "polynesian") {
                    Some(m) => m.to_string(),
                    None => s.repeat(2),
                }
            })
            .collect(),
        "elvish" => elvish(&ts),
        "sylvan" => ts
            .iter()
            .map(|t| {
                let b = base(t);
                let s = own_first(SYLVAN, b);
                if t.ends_with(':') && vowel(b) {
                    get(CIRCUMFLEX, s).map_or_else(|| s.repeat(2), str::to_string)
                } else {
                    s.to_string()
                }
            })
            .collect(),
        "arabic" => plain(&ts, ARABIC, ARABIC_LONG),
        "norse" => norse(&ts),
        "greek" => greek(&ts),
        "turkish" => plain(&ts, TURKISH, &[]),
        "hindi" => plain(&ts, HINDI, HINDI_LONG),
        "mandarin" => mandarin(&ts),
        "spanish" => spanish(&ts),
        // (a scheme that is none of these is spelt plainly, in the common letters, not refused)
        _ => plain(&ts, &[], &[]),
    };
    let mut out = parts.concat();
    if scheme == "french" {
        out = out.replace("eé", "é").replace("eè", "è");
    }
    if name && scheme == "mayan" {
        // (a Mayan name keeps its apostrophes, but no catch at either end)
        out = out.trim_start_matches('\'').to_string();
        let mut end = out.chars().rev();
        if end.next() == Some('\'') && end.next().is_some_and(|c| "aeiou".contains(c)) {
            out.pop();
        }
    } else if name && scheme != "swahili" {
        // (Swahili's ng' is a letter of its own)
        out = out.replace('\'', "");
    }
    if name {
        out = out.trim_start_matches('ʻ').to_string(); // (so that a name begins with a capital letter)
    }
    out
}

/// First letter capital, the rest as spelled.
pub fn tidy_name(text: &str) -> String {
    let mut chars = text.chars();
    match chars.next() {
        Some(first) => first.to_uppercase().chain(chars).collect(),
        None => String::new(),
    }
}
