//! A dictionary of a language as files: its grammar, a few sayings, words both ways, its place names and its kin
//! (legacy/python/histsim/export_dictionary.py). Read only: the same history and language give the same bytes.

use std::fmt::Write as _;

use crate::engine::Engine;
use crate::grammar::{kind, lineage, Grammar};
use crate::tongues::Tongues;
use crate::wider::{concepts, Origin, Wider};
use crate::words::MEANINGS;

const MOST_KIN: usize = 4;
const COMPARED: [&str; 40] = ["one", "two", "three", "I", "you", "we", "who", "not", "mother", "father", "man", "woman",
    "child", "dog", "fish", "bird", "tree", "leaf", "blood", "bone", "eye", "ear", "hand", "foot", "sun", "moon", "star",
    "water", "river", "sea", "stone", "fire", "mountain", "night", "name", "home", "eat", "see", "come", "new"];

struct Entry {
    meaning: String,
    word: String,
    kind: &'static str,
    plural: String,
    past: String,
    future: String,
    origin: String,
}

fn kind_name(k: &str) -> &'static str {
    match k {
        "N" => "noun",
        "V" => "verb",
        "A" => "adjective",
        _ => "small word",
    }
}

fn wider_origin(t: &Tongues, how: &Origin) -> String {
    match how {
        Origin::Apart(before, tell) => format!("{}; joined with “{tell}” to tell it apart", wider_origin(t, before)),
        Origin::Loan(year, donor) => format!("borrowed from {} (year {year})", t.languages[*donor].name),
        Origin::Compound(year, parts) => {
            let mut s = parts.join(" + ");
            if *year != 0 {
                let _ = write!(s, " (since year {year})");
            }
            s
        }
        Origin::New(year) => format!("coined about year {year}"),
        Origin::Old => "from the first speech".into(),
    }
}

fn entries(t: &Tongues, lid: usize) -> Result<Vec<Entry>, String> {
    let mut wider = Wider::new(t);
    let speech = Grammar::new(t, &mut wider, lid)?;
    let mut loans = std::collections::BTreeMap::new();
    for row in &t.loan_log {
        loans.entry(row[7]).or_insert((row[0], row[2]));
    }
    let (_, roots, loan) = t.lexicon_of(lid);
    let first = t.born_roots.get(&lineage(t, lid)[0]);
    let mut out = Vec::new();
    let meant = MEANINGS.iter().map(|m| (*m).to_string()).chain(concepts().iter().map(|c| c.word.clone()));
    for meaning in meant {
        let k = kind(&meaning).unwrap_or("F");
        let [word, plural, past, future] = speech.entry(t, &meaning, k);
        let origin = if let Some(at) = MEANINGS.iter().position(|&m| m == meaning) {
            let event = loan.get(at).copied().unwrap_or(0);
            match loans.get(&event) {
                Some((year, donor)) if event != 0 => format!("borrowed from {} (year {year})", t.languages[*donor as usize].name),
                _ if first.is_some_and(|f| f.get(at) == roots.get(at)) => "from the first speech".into(),
                _ => "a newer word".into(),
            }
        } else {
            wider.word(lid, &meaning).map_or_else(String::new, |(_, how)| wider_origin(t, &how))
        };
        out.push(Entry { meaning, word, kind: kind_name(k), plural, past, future, origin });
    }
    Ok(out)
}

fn flat(text: &str) -> (String, String) {
    let plain: String = text.to_lowercase().chars().map(crate::foundations::unaccented).filter(|c| c.is_alphanumeric() || *c == ' ').collect();
    (plain, text.to_string())
}

fn table(head: &[&str], rows: &[Vec<String>]) -> String {
    let cell = |v: &str| v.replace('|', "/");
    let mut s = format!("| {} |\n|{}\n", head.join(" | "), "---|".repeat(head.len()));
    for r in rows {
        let _ = writeln!(s, "| {} |", r.iter().map(|v| cell(v)).collect::<Vec<_>>().join(" | "));
    }
    s.push('\n');
    s
}

fn title(text: &str) -> String {
    text.split(' ').map(|w| {
        let mut c = w.chars();
        c.next().map_or_else(String::new, |f| f.to_uppercase().chain(c.flat_map(char::to_lowercase)).collect())
    }).collect::<Vec<_>>().join(" ")
}

fn thousands(n: i64) -> String {
    let s = n.to_string();
    let mut out = String::new();
    for (k, c) in s.chars().enumerate() {
        if k > 0 && (s.len() - k) % 3 == 0 {
            out.push(',');
        }
        out.push(c);
    }
    out
}

fn text_of(e: &Engine, lid: usize, words: &[Entry]) -> Result<String, String> {
    let t = &e.tongues;
    let mut wider = Wider::new(t);
    let speech = Grammar::new(t, &mut wider, lid)?;
    let l = &t.languages[lid];
    let name = l.name.clone();
    let mut about = format!("Spoken by {}", e.scenario.species[l.species].name);
    if let Some(f) = t.kit.scheme(l.found) {
        let _ = write!(about, "; its sound descends from the {} foundation", title(f));
    }
    if l.parent >= 0 {
        let _ = write!(about, "; its own tongue since year {}, out of {}", l.born, t.languages[l.parent as usize].name);
    }
    if l.died < 0 {
        let _ = write!(about, ". About {} speakers in year {}.", thousands(l.speakers.round_ties_even() as i64), e.year);
    } else {
        let _ = write!(about, ". It died out in year {}; given as last spoken.", l.died);
    }
    let mut out = format!("# The {name} language\n\n{about}\n\n");
    let _ = write!(out, "The language has words for {} meanings and a small grammar: enough for names, sayings, inscriptions and short sentences, not for translating ordinary prose. The {} basic words are the ones the history itself carries; the rest are worked out from its sound changes and borrowings.\n\n## Grammar\n\n",
        words.len(), MEANINGS.len());
    for line in speech.describe() {
        let _ = writeln!(out, "- {line}");
    }
    out.push_str("\n## Sayings\n\n");
    let rows: Vec<Vec<String>> = speech.sayings(t).into_iter().filter_map(|(english, said)| {
        said.ok().map(|s| vec![english.to_string(), s.text, s.gloss.join(" ")])
    }).collect();
    out.push_str(&table(&["English", &name, "Word for word"], &rows));
    let _ = write!(out, "## English to {name}\n\n");
    let mut sorted: Vec<&Entry> = words.iter().collect();
    sorted.sort_by_key(|e| flat(&e.meaning));
    let rows: Vec<Vec<String>> = sorted.iter().map(|e| {
        let forms: Vec<String> = [("pl.", &e.plural), ("past", &e.past), ("fut.", &e.future)].iter()
            .filter(|(_, v)| !v.is_empty()).map(|(l, v)| format!("{l} {v}")).collect();
        vec![e.meaning.clone(), e.word.clone(), e.kind.to_string(), forms.join(", "), e.origin.clone()]
    }).collect();
    out.push_str(&table(&["English", &name, "Kind", "Forms", "Where from"], &rows));
    let _ = write!(out, "## {name} to English\n\n");
    let mut back: std::collections::BTreeMap<&str, Vec<&str>> = std::collections::BTreeMap::new();
    for e in words {
        back.entry(&e.word).or_default().push(&e.meaning);
    }
    let mut keys: Vec<&&str> = back.keys().collect();
    keys.sort_by_key(|w| flat(w));
    let rows: Vec<Vec<String>> = keys.iter().map(|w| vec![(**w).to_string(), back[**w].join(", ")]).collect();
    out.push_str(&table(&[&name, "English"], &rows));
    let chain: Vec<usize> = lineage(t, lid);
    let rank = |lang: &str| chain.iter().position(|&x| t.languages[x].name == lang);
    let mut towns: Vec<(usize, usize, f64, usize)> = Vec::new();
    for (i, town) in e.settlements.towns.iter().enumerate() {
        if !town.living() {
            continue;
        }
        if let Some(n) = e.town_names.get(i).and_then(|n| n.as_ref()) {
            if let Some(r) = n.language.as_str().and_then(rank) {
                towns.push((r, i, town.size, i));
            }
        }
    }
    towns.sort_by(|a, b| b.0.cmp(&a.0).then(b.2.total_cmp(&a.2)).then(a.1.cmp(&b.1)));
    if !towns.is_empty() {
        let _ = write!(out, "## Place names\n\nTowns first named in {name} or in a language it comes from; other daughters of a forebear share its names. Names wear down as a language changes, so an old name may no longer match today's words.\n\n");
        let rows: Vec<Vec<String>> = towns.iter().take(60).map(|&(_, i, _, _)| {
            let n = e.town_names[i].as_ref().unwrap();
            let s = |v: &serde_json::Value| v.as_str().map_or_else(|| v.to_string(), String::from);
            vec![n.name.clone(), s(&n.meaning), s(&n.language)]
        }).collect();
        out.push_str(&table(&["Town", "Meaning", "Named in"], &rows));
    }
    let family = t.family(lid);
    let mut kin: Vec<usize> = (0..t.languages.len())
        .filter(|&x| x != lid && t.languages[x].died < 0 && t.family(x) == family).collect();
    kin.sort_by(|&a, &b| t.languages[b].speakers.total_cmp(&t.languages[a].speakers).then(a.cmp(&b)));
    kin.truncate(MOST_KIN);
    if !kin.is_empty() {
        out.push_str("## Related languages\n\n");
        let ids: Vec<usize> = std::iter::once(lid).chain(kin).collect();
        let at: Vec<usize> = COMPARED.iter().map(|m| MEANINGS.iter().position(|x| x == m).unwrap_or(0)).collect();
        let columns: Vec<Vec<String>> = ids.iter().map(|&i| {
            let ws = crate::wordcraft::words_of(&t.lexicon_of(i).0);
            crate::views::spelt(e, i, &ws, &at)
        }).collect();
        let head: Vec<&str> = std::iter::once("English").chain(ids.iter().map(|&i| t.languages[i].name.as_str())).collect();
        let rows: Vec<Vec<String>> = COMPARED.iter().enumerate()
            .map(|(k, m)| std::iter::once((*m).to_string()).chain(columns.iter().map(|c| c[k].clone())).collect()).collect();
        out.push_str(&table(&head, &rows));
    }
    Ok(out.trim_end_matches('\n').to_string() + "\n")
}

fn csv(words: &[Entry]) -> Vec<u8> {
    let q = |v: &str| if v.contains([',', '"', '\n', '\r']) { format!("\"{}\"", v.replace('"', "\"\"")) } else { v.to_string() };
    let mut s = String::from("meaning,word,kind,plural,past,future,origin\r\n");
    for e in words {
        let _ = write!(s, "{}\r\n", [&e.meaning, &e.word, &e.kind.to_string(), &e.plural, &e.past, &e.future, &e.origin].iter().map(|v| q(v)).collect::<Vec<_>>().join(","));
    }
    let mut out = vec![0xEF, 0xBB, 0xBF];
    out.extend(s.into_bytes());
    out
}

fn crc(data: &[u8]) -> u32 {
    let mut c = 0xFFFF_FFFFu32;
    for &b in data {
        c ^= u32::from(b);
        for _ in 0..8 {
            c = if c & 1 == 1 { (c >> 1) ^ 0xEDB8_8320 } else { c >> 1 };
        }
    }
    !c
}

/// A zip of files stored without compression (the same bytes whenever the files are the same).
pub fn stored_zip(files: &[(String, Vec<u8>)]) -> Vec<u8> {
    let mut out: Vec<u8> = Vec::new();
    let mut central: Vec<u8> = Vec::new();
    for (name, data) in files {
        let at = out.len() as u32;
        let (crc, size, n) = (crc(data), data.len() as u32, name.len() as u16);
        let head = |v: &mut Vec<u8>, long: bool| {
            v.extend(if long { [0x50, 0x4b, 0x01, 0x02] } else { [0x50, 0x4b, 0x03, 0x04] });
            if long {
                v.extend(20u16.to_le_bytes());
            }
            v.extend(20u16.to_le_bytes());
            v.extend(0x0800u16.to_le_bytes());
            v.extend(0u16.to_le_bytes());
            v.extend(0u16.to_le_bytes());
            v.extend(0x0021u16.to_le_bytes());
            v.extend(crc.to_le_bytes());
            v.extend(size.to_le_bytes());
            v.extend(size.to_le_bytes());
            v.extend(n.to_le_bytes());
            v.extend(0u16.to_le_bytes());
        };
        head(&mut out, false);
        out.extend(name.as_bytes());
        out.extend(data);
        head(&mut central, true);
        central.extend(0u16.to_le_bytes());
        central.extend(0u16.to_le_bytes());
        central.extend(0u16.to_le_bytes());
        central.extend(0u32.to_le_bytes());
        central.extend(at.to_le_bytes());
        central.extend(name.as_bytes());
    }
    let (start, len, count) = (out.len() as u32, central.len() as u32, files.len() as u16);
    out.extend(central);
    out.extend([0x50, 0x4b, 0x05, 0x06, 0, 0, 0, 0]);
    out.extend(count.to_le_bytes());
    out.extend(count.to_le_bytes());
    out.extend(len.to_le_bytes());
    out.extend(start.to_le_bytes());
    out.extend(0u16.to_le_bytes());
    out
}

/// The zip for one language: (file name, bytes).
pub fn zip(e: &mut Engine, lid: i64) -> Result<(String, Vec<u8>), String> {
    if lid < 0 || lid as usize >= e.tongues.languages.len() {
        return Err("no such language".into());
    }
    let lid = lid as usize;
    let words = entries(&e.tongues, lid)?;
    let files = vec![("dictionary.md".to_string(), text_of(e, lid, &words)?.into_bytes()), ("words.csv".to_string(), csv(&words))];
    let plain = crate::foundations::norm(&e.tongues.languages[lid].name);
    let slug = format!("{}-{lid}", if plain.is_empty() { "language" } else { &plain });
    Ok((format!("dictionary_{slug}_{}.zip", e.year), stored_zip(&files)))
}
