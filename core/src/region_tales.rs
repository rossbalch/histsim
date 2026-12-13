//! Names and rumours for a region export (legacy/python/histsim/export_tales.py): names.md and rumours.md.
//!
//! Names are coined here, the way the history coins its own, but are not in the history: nothing is written back.
//! Rumours retell real records; about half are muddled, and the key at the end of rumours.md says for each what is
//! true, where it comes from, and what was changed.

use std::collections::BTreeSet;

use serde_json::{json, Value};

use crate::names::Namer;
use crate::region::*;
use crate::rng::Stream;
use crate::words::FEATURE_NOUNS;

const LANGUAGES_NAMED: usize = 4;
const PEOPLE_NAMES: usize = 12;
const PLACE_NAMES: usize = 10;
const RUMOURS: usize = 12;

/// A whole number for the circle, so that every circle draws its own names and rumours.
pub fn circle_key(r: &Region) -> i64 {
    (((r.lat * 100.0).round_ties_even() as i64 + 9000) * 36001 + ((r.lon * 100.0).round_ties_even() as i64 + 18000)) * 2501 + r.radius.round_ties_even() as i64
}

pub fn coined_names(r: &Region) -> Vec<Value> {
    let e = r.e;
    let nrows = r.f.rows();
    let namer = crate::spoken::Spoken::new(&e.tongues, &r.f.language, nrows, e.seed);
    let mut taken: BTreeSet<String> = r.names.iter().map(|n| n.to_lowercase()).collect();
    taken.extend(r.towns.iter().chain(r.ruins.iter()).map(|t| t.s("name").to_lowercase()));
    if r.kingdoms {
        taken.extend(e.realms.rulers.iter().map(|x| x.name.to_lowercase()));
        taken.extend(e.realms.realms.iter().map(|x| x.name.to_lowercase()));
        for x in &e.realms.belief.faiths {
            taken.insert(x.name.to_lowercase());
            taken.insert(x.prophet.to_lowercase());
        }
    }
    taken.extend(e.tongues.languages.iter().map(|x| x.name.to_lowercase()));
    let key = circle_key(r);
    let mut out = Vec::new();
    for x in r.languages.iter().filter(|x| x["died"].is_null()).take(LANGUAGES_NAMED) {
        let lid = x.i("id");
        let (mut people, mut seen): (Vec<Value>, BTreeSet<String>) = (Vec::new(), BTreeSet::new());
        for k in 0..PEOPLE_NAMES * 4 {
            if people.len() >= PEOPLE_NAMES {
                break;
            }
            let (name, gloss) = namer.person(lid, &format!("export.names/{lid}"), r.year, (key * 64 + k as i64) as u64);
            let low = name.to_lowercase();
            if name.chars().count() < 3 || seen.contains(&low) || taken.contains(&low) {
                continue;
            }
            seen.insert(low);
            people.push(json!({"name": name, "meaning": gloss.replace(' ', "-")}));
        }
        let mut avoid = taken.clone();
        avoid.extend(seen);
        let places = place_names(r, lid, key, &avoid);
        let species = x["species"].as_u64().and_then(|s| r.species.get(s as usize)).cloned();
        out.push(json!({"language": x["name"], "id": lid, "species": species, "towns": x["towns"], "people": people, "places": places}));
    }
    out
}

/// Place names coined as the history coins them, for land of the region.
fn place_names(r: &Region, lid: i64, key: i64, taken: &BTreeSet<String>) -> Vec<Value> {
    let t = &r.e.tongues;
    if lid < 0 || lid as usize >= t.languages.len() {
        return Vec::new();
    }
    let coast = r.land["sea_share"].as_f64().is_none_or(|s| s > 0.02);
    let mut g = Stream::new(r.e.seed, &format!("export.places/{lid}"), r.year, key);
    let (mut out, mut seen): (Vec<Value>, BTreeSet<String>) = (Vec::new(), BTreeSet::new());
    for _ in 0..PLACE_NAMES * 8 {
        if out.len() >= PLACE_NAMES {
            break;
        }
        let row = r.rows[g.below(r.rows.len() as u64) as usize];
        let bits = t.land_marks.get(row).copied().unwrap_or(1 << FEATURE_NOUNS.iter().position(|f| f.0 == "plain").unwrap());
        let (name, meaning) = t.coin_place_for(lid as usize, bits, &mut g, coast);
        let name = name.replace('\'', "");
        let low = name.to_lowercase();
        if name.chars().count() < 3 || taken.contains(&low) || seen.contains(&low) {
            continue;
        }
        seen.insert(low);
        let noun = meaning.split(" of ").next().and_then(|m| m.split_whitespace().last()).unwrap_or("");
        let feature = FEATURE_NOUNS.iter().enumerate().find(|(n, (_, nouns))| bits >> n & 1 != 0 && nouns.contains(&noun)).map_or("plain", |(_, f)| f.0);
        out.push(json!({"name": name, "meaning": if meaning.contains(" of ") { meaning.clone() } else { meaning.replace(' ', "-") }, "feature": feature}));
    }
    out
}

pub fn names(r: &Region, coined: &[Value]) -> String {
    let mut lines: Vec<String> = vec!["# Names".into(), String::new(),
        format!("Coined for this export, in the way the history coins its own names, from the words of the region's languages as they are spoken in year {}. **They are not in the history**: no one in the records bears them. Use them for the people and places a session needs. Place names join a word for a kind of land with a word that marks it, in each language's own order.", r.now),
        String::new()];
    if coined.is_empty() {
        lines.push("No language is spoken in the region, so no names are coined.".into());
        return lines.join("\n") + "\n";
    }
    for x in coined {
        let who = x["species"].as_str().map(|s| format!("spoken by {s}")).unwrap_or_default();
        let towns: Vec<String> = x.v("towns").iter().filter_map(|t| t.as_str().map(str::to_string)).collect();
        let where_ = if towns.is_empty() { String::new() } else {
            let mut shown: Vec<String> = towns.iter().take(4).cloned().collect();
            if towns.len() > 4 { shown.push("elsewhere".into()); }
            format!("in {}", join(&shown))
        };
        lines.push(format!("## In {}", x.s("language")));
        lines.push(String::new());
        if !who.is_empty() || !where_.is_empty() {
            lines.push(upper(&[who, where_].iter().filter(|p| !p.is_empty()).cloned().collect::<Vec<_>>().join(" ")) + ".");
            lines.push(String::new());
        }
        for (label, key) in [("People", "people"), ("Places", "places")] {
            if !x.v(key).is_empty() {
                lines.push(format!("{label}: {}.", x.v(key).iter().map(|p| format!("**{}** ({})", p.s("name"), p.s("meaning"))).collect::<Vec<_>>().join("; ")));
                lines.push(String::new());
            }
        }
    }
    lines.join("\n").trim_end().to_string() + "\n"
}

// ── rumours ──
fn ago(r: &Region, year: i64) -> String {
    let n = r.year - year;
    if n <= 1 {
        return "this past year".into();
    }
    if n < 15 {
        return format!("{n} years back");
    }
    if n < 40 {
        return "when I was young".into();
    }
    if n < 90 {
        return "in my grandmother's day".into();
    }
    if n < 300 {
        return format!("some {} years ago", count(n as f64));
    }
    let hundreds = ((n as f64) / 100.0).round_ties_even() * 100.0;
    let ways = ["long ago".to_string(), "in the old days".to_string(), format!("some {} years ago", count(hundreds)),
        "in the days of our forefathers' forefathers".to_string(), "long before anyone now living was born".to_string()];
    ways[(year * 7 + n).rem_euclid(ways.len() as i64) as usize].clone()
}

fn years_word(n: i64) -> String {
    format!("{n} year{}", if n != 1 { "s" } else { "" })
}

/// A time told wrong: (words, what was changed).
fn shifted(r: &Region, year: i64, u: f64) -> (String, String) {
    let n = r.year - year;
    if n >= 150 {
        return ("not so long ago, in my grandmother's day".into(), format!("it was {} years before {}, not within living memory", count(n as f64), r.year));
    }
    let far = (n as f64 * (3.0 + 4.0 * u)) as i64 + 100;
    (format!("some {} years ago", count(far as f64)), format!("it was {} before {}, not {}", years_word(n), r.year, count(far as f64)))
}

fn more(n: f64, u: f64) -> f64 {
    (n.max(1.0) * (4.0 + 6.0 * u)).floor()
}

struct Cand {
    kind: String,
    source: String,
    year: i64,
    row: Option<usize>,
    weight: f64,
    said: String,
    truth: String,
    muddles: Vec<(String, String)>,
    score: f64,
}

fn cand(kind: &str, source: String, year: i64, row: Option<usize>, weight: f64, said: String, truth: String, muddles: Vec<(String, String)>) -> Cand {
    Cand { kind: kind.into(), source, year, row, weight, said, truth, muddles, score: 0.0 }
}

struct Rumours<'r, 'a> {
    r: &'r Region<'a>,
    g: Stream,
    realm_names: Vec<String>,
    gods: Vec<String>,
}

impl Rumours<'_, '_> {
    fn pick_of<T: Clone>(&mut self, v: &[T]) -> T {
        v[self.g.below(v.len() as u64) as usize].clone()
    }

    fn other_town(&mut self, not_name: &str) -> Option<String> {
        let names: Vec<String> = self.r.towns.iter().take(12).map(|t| self.r.town_name(t.i("id"))).filter(|n| n != not_name).collect();
        if names.is_empty() { None } else { Some(self.pick_of(&names)) }
    }

    fn other_realm(&mut self, not_names: &[String]) -> Option<String> {
        let mut pool: Vec<String> = self.realm_names.iter().filter(|n| !not_names.contains(n)).cloned().collect();
        if pool.is_empty() {
            let set: BTreeSet<String> = self.r.book.log.iter().filter(|a| a.s("kind") == "realm_founded" && a.i("year") <= self.r.year && !a.ids("realms").is_empty())
                .map(|a| self.r.realm_name(a.ids("realms")[0], true)).filter(|n| !not_names.contains(n)).collect();
            pool = set.into_iter().collect();
        }
        if pool.is_empty() { None } else { Some(self.pick_of(&pool)) }
    }

    fn candidates(&mut self) -> Vec<Cand> {
        let r = self.r;
        let mut out: Vec<Cand> = Vec::new();
        for h in r.happened.iter().filter(|h| h.s("source").starts_with("annal ") && h["local"].as_bool() == Some(true) && !h.yes("folded")) {
            let Some(a) = r.book.log.get(h.i("id") as usize) else { continue };
            if let Some(c) = self.from_annal(a, h) {
                out.push(c);
            }
        }
        for h in r.happened.iter().filter(|h| h.s("source").starts_with("event ") && !h.yes("folded")) {
            if let Some(e) = r.events.iter().find(|e| e.i("id") == h.i("id")) {
                out.push(self.from_event(e, h));
            }
        }
        let told: String = r.happened.iter().filter(|h| h.s("source").starts_with("event ") && !h.yes("folded")).map(|h| h.s("text")).collect::<Vec<_>>().join(" ");
        for t in r.ruins.iter().take(8) {
            if t.ok("drowned") && t.i("abandoned") == t.i("drowned") && told.contains(&r.town_name(t.i("id"))) {
                continue;
            }
            if t.ok("abandoned") {
                out.push(self.from_ruin(t));
            }
        }
        for m in &r.landmarks {
            if let Some(c) = self.from_landmark(m) {
                out.push(c);
            }
        }
        for x in &r.tensions {
            if (x.s("source").starts_with("war ") || x.s("source").starts_with("realm ")) && !x.s("text").ends_with("troubled.") {
                let text = x.s("text").strip_prefix("War: ").unwrap_or(x.s("text"));
                let said = format!("They say {}", lower_first(text));
                out.push(cand("now", x.s("source").into(), r.year, None, x.f("weight") - 1.0, said, x.s("text").into(), Vec::new()));
            }
        }
        for x in &r.realms {
            if let Some(c) = self.from_ruler(x) {
                out.push(c);
            }
        }
        out
    }

    fn from_annal(&mut self, a: &Value, h: &Value) -> Option<Cand> {
        let r = self.r;
        let (k, f) = (a.s("kind"), &a["figures"]);
        let ss = a.ids("settlements");
        let town = ss.first().map(|&i| r.town_name(i));
        let row = ss.first().and_then(|&i| r.place_row(i));
        let y = a.i("year");
        let when = ago(r, y);
        let u = self.g.random();
        let rs = a.ids("realms");
        let realm = |i: usize| rs.get(i).map(|&x| r.realm_name(x, true));
        let source = format!("annal {}", a.i("id"));
        let truth = format!("{} (year {y})", h.s("text"));
        let w = h.f("weight");
        match k {
            "battle" if rs.len() >= 2 && town.is_some() => {
                let town = town?;
                let dead: f64 = f.v("dead").iter().filter_map(Value::as_f64).sum::<f64>() + f.f("civilians");
                let win = f["winner"].as_i64()?;
                if !rs[..2].contains(&win) {
                    return None;
                }
                let lose = if win == rs[0] { rs[1] } else { rs[0] };
                let (wn, ln) = (r.realm_name(win, true), r.realm_name(lose, true));
                let said = format!("Plough the fields by {town} and you turn up bones. {} beat {ln} there {when}, and about {} died.", upper(&wn), count(dead));
                let m = more(dead, u);
                let muddles = vec![
                    (said.replace(&format!("about {} died", count(dead)), &format!("{} died, more than any battle since", count(m))), format!("about {} died, not {}", count(dead), count(m))),
                    (format!("Plough the fields by {town} and you turn up bones. {} beat {wn} there {when}, and the crows ate well.", upper(&ln)), format!("{wn} won the battle, not {ln}"))];
                Some(cand(k, source, y, row, w, said, truth, muddles))
            }
            "taken" | "subdued" | "sacked" | "razed" if !rs.is_empty() && town.is_some() => {
                let town = town?;
                let who = realm(0)?;
                let killed = f["killed"].as_f64().filter(|&x| x != 0.0);
                let verb = match k { "taken" => format!("took {town}"), "subdued" => format!("took {town} by force"), "sacked" => format!("sacked {town}"), _ => format!("burned {town}") };
                let said = format!("{} {verb} {when}{}", upper(&who), killed.map_or(".".to_string(), |x| format!("; about {} were killed.", count(x))));
                let mut muddles = Vec::new();
                if let Some(other) = self.other_realm(std::slice::from_ref(&who)) {
                    muddles.push((said.replacen(&upper(&who), &upper(&other), 1), format!("it was {who}, not {other}")));
                }
                if let Some(kd) = killed {
                    let m = more(kd, u);
                    muddles.push((said.replace(&format!("about {} were killed", count(kd)), &format!("{} were put to the sword", count(m))), format!("about {} were killed, not {}", count(kd), count(m))));
                }
                Some(cand(k, source, y, row, w, said, truth, muddles))
            }
            "faith_founded" if town.is_some() => {
                let town = town?;
                let (prophet, god) = (f.s("prophet"), f.s("worships"));
                let faith = a.ids("faiths").first().map_or("a faith".to_string(), |&x| r.faith_name(x));
                let said = if f.yes("prophet") { format!("The prophet {prophet} first taught the worship of the {god} at {town}, {when}.") } else { format!("{} began at {town}, {when}.", upper(&faith)) };
                let mut muddles = Vec::new();
                if let Some(other) = self.other_town(&town) {
                    muddles.push((said.replace(&format!("at {town}"), &format!("at {other}")), format!("it began at {town}, not {other}")));
                }
                let (words, what) = shifted(r, y, u);
                muddles.push((said.replace(&when, &words), what));
                Some(cand(k, source, y, row, w + 1.0, said, truth, muddles))
            }
            "ruler_died" if !["", "old age", "natural"].contains(&f.s("how")) && !a.ids("rulers").is_empty() => {
                let who = r.ruler_name(a.ids("rulers")[0]);
                let how = f.s("how").replace('_', " ");
                let mut said = format!("{who} of {} was {how} {when}{}", realm(0).unwrap_or_else(|| "the old realm".into()),
                    if f.ok("reign") { format!(", only {} after taking the throne.", years_word(f.i("reign"))) } else { ".".into() });
                if how == "overthrown" {
                    said = said.replace("was overthrown", "was overthrown and killed");
                }
                let (words, what) = shifted(r, y, u);
                let m = vec![(said.replace(&when, &words), what)];
                Some(cand(k, source, y, row, w, said, truth, m))
            }
            "realm_fell" if !rs.is_empty() && f.yes("years") => {
                let n = f.i("years");
                let said = format!("{} lasted {} before it fell apart, {when}.", upper(&realm(0)?), years_word(n));
                let longer = n * 3 + 500;
                let m = vec![(said.replace(&years_word(n), &if longer >= 1000 { "a thousand years and more".to_string() } else { years_word(longer) }), format!("it lasted {}", years_word(n)))];
                Some(cand(k, source, y, row, w, said, truth, m))
            }
            "struck" if town.is_some() && f.ok("loss") => {
                let town = town?;
                let ev = a.ids("events").first().and_then(|&i| r.events.iter().find(|e| e.i("id") == i));
                let name = ev.map_or_else(|| if f.yes("event_name") { f.s("event_name").to_string() } else { "a hard year".into() }, |e| r.event_name(e, false));
                let name = name.strip_prefix("The ").map_or(name.clone(), |x| format!("the {x}"));
                let share = (f.f("loss") * 100.0).round_ties_even() as i64;
                let said = format!("{town} lost about {share} in 100 of its people to {name}, {when}.");
                // (a loss of half is muddled the other way, so the muddle is never the truth)
                let mut muddles = if share == 50 {
                    vec![(said.replace("about 50 in 100", "nearly all"), "it lost about 50 in 100, not nearly all".to_string())]
                } else {
                    vec![(said.replace(&format!("about {share} in 100"), "half"), format!("it lost about {share} in 100, not half"))]
                };
                if !self.gods.is_empty() {
                    let god = self.pick_of(&self.gods.clone());
                    muddles.push((format!("{}: the {god} was angry with {town}, the priests say.", said.trim_end_matches('.')), format!("nothing in the record says {name} was sent by any god")));
                }
                Some(cand(k, source, y, row, w, said, truth, muddles))
            }
            _ => None,
        }
    }

    fn from_event(&mut self, e: &Value, h: &Value) -> Cand {
        let r = self.r;
        let u = self.g.random();
        let name = r.event_name(e, false);
        let deaths = e["effects"].f("deaths");
        let row = r.event_row(e);
        let y = e.i("year");
        let when = ago(r, y);
        let kind = if e.ok("type") { e.s("type").replace('_', " ") } else { "event".into() };
        let said = format!("{} came {when}{}", upper(&name), if deaths != 0.0 { format!(", and about {} died of it, all told.", count(deaths)) } else { ", though few died of it.".into() });
        let article = if "aeiou".contains(kind.chars().next().unwrap_or('x')) { "an" } else { "a" };
        let truth = format!("{} ({article} {kind}, year {y})", h.s("text"));
        let mut muddles = Vec::new();
        if deaths != 0.0 {
            let m = more(deaths, u);
            muddles.push((said.replace(&format!("about {} died", count(deaths)), &format!("{} died", count(m))), format!("about {} died, not {}", count(deaths), count(m))));
        }
        if !self.gods.is_empty() {
            let god = self.pick_of(&self.gods.clone());
            muddles.push((format!("{}. The {god} sent it, for the wickedness of the towns.", said.trim_end_matches('.')), format!("the record gives no god a hand in it; it was a {kind}")));
        }
        let (words, what) = shifted(r, y, u);
        muddles.push((said.replace(&when, &words), what));
        cand(if e.ok("type") { e.s("type") } else { "event" }, format!("event {}", e.i("id")), y, row, h.f("weight") + 1.0, said, truth, muddles)
    }

    fn from_ruin(&mut self, t: &Value) -> Cand {
        let r = self.r;
        let y = t.i("abandoned");
        let when = ago(r, y);
        let name = r.town_name(t.i("id"));
        let why = t.s("why").split(" Behind it:").next().unwrap_or("").split(" Before that:").next().unwrap_or("").trim().to_string();
        let why = match why.strip_prefix(&format!("{name} ")) { Some(rest) => format!("It {rest}"), None => why };
        let mut said = format!("{name} was left empty {when}. {}", if why.is_empty() { "No one now remembers why." } else { &why });
        let u = self.g.random();
        let mut muddles = vec![(format!("{name} was left empty {when}. It was cursed; do not sleep there."), "nothing in the record speaks of a curse".to_string())];
        if t.ok("drowned") && !t.yes("rose") {
            said = format!("{name} lies under the sea: it went down {when}.");
            muddles = vec![(format!("{name} lies under the sea: the sea took it for the pride of its people."), "the record tells only of the land sinking, not of any pride".to_string()),
                (format!("On still nights the bells of {name} ring under the waves."), "nothing in the record speaks of bells".to_string())];
        }
        let (words, what) = shifted(r, y, u);
        muddles.push((said.replacen(&when, &words, 1), what));
        let source = if t.ok("annal") { format!("annal {}", t.i("annal")) } else { format!("place {}", t.i("id")) };
        let truth = format!("{name} was abandoned in {y}.{}", if t.yes("why") { format!(" {}", t.s("why")) } else { String::new() });
        cand("ruin", source, y, Some(t.i("row") as usize), 4.0 + 3.0f64.min(t.f("peak") / 1000.0), said, truth, muddles)
    }

    fn from_landmark(&mut self, m: &Value) -> Option<Cand> {
        let r = self.r;
        let row = m.i("row") as usize;
        if m.s("kind") == "volcano" && m.yes("eruptions") {
            let last = r.events.iter().filter(|e| e.s("type") == "eruption" && r.event_row(e).is_some_and(|x| r.row_km(x, row) < 60.0)).map(|e| e.i("year")).max()?;
            let name = if m.yes("name") { m.s("name").to_string() } else { "the burning mountain".into() };
            let times = match m.i("eruptions") { 1 => "once".to_string(), 2 => "twice".to_string(), n => format!("{n} times") };
            let said = format!("{} has woken {times}; the last was {}. It lies {}.", upper(&name), ago(r, last), r.where_(Some(row), None));
            let muddles = if r.year - last > 2 { vec![(said.replace(&ago(r, last), "only last spring"), format!("it last erupted in {last}, not last spring"))] } else { Vec::new() };
            return Some(cand("volcano", format!("landmark volcano at row {row}"), last, Some(row), 5.0, said, m.s("text").into(), muddles));
        }
        if m.s("kind") == "deposit" {
            let here = r.where_(Some(row), None);
            let what = m.s("name").to_lowercase();
            let mut said = format!("There is {what} to be had {here}.");
            if m.s("text").contains("worked out") {
                said = format!("The {what} {here} has been dug away.");
            }
            let mut muddles = Vec::new();
            if let Some(other) = r.towns.iter().take(10).find(|t| r.row_km(t.i("row") as usize, row) > 150.0) {
                let n = r.town_name(other.i("id"));
                muddles.push((format!("There is {what} to be had in the hills by {n}."), format!("the {what} is {here}, not by {n}")));
            }
            let truth = if m.yes("text") { m.s("text").to_string() } else { said.clone() };
            return Some(cand("deposit", format!("landmark deposit at row {row}"), r.year, Some(row), 4.5, said, truth, muddles));
        }
        None
    }

    fn from_ruler(&mut self, x: &Value) -> Option<Cand> {
        let r = self.r;
        let ruler = &x["ruler"];
        if !ruler.is_object() || x.v("towns_here").is_empty() {
            return None;
        }
        let traits: Vec<String> = ruler.v("traits").iter().filter_map(|t| t.as_str().map(str::to_string)).collect();
        let age = ruler["age"].as_i64();
        if traits.is_empty() && age.is_none() {
            return None;
        }
        let name = ruler.s("name");
        let first = format!("{name}, who rules {}", x.s("title"));
        let said = format!("{first}, is {}{}", if traits.is_empty() { "nothing out of the ordinary".to_string() } else { join(&traits) },
            age.map_or(".".to_string(), |a| format!(", and {a} years old.")));
        let mut muddles = Vec::new();
        if let Some(a) = age {
            let wrong = if a < 45 { a + 30 } else { (a - 30).max(12) };
            muddles.push((said.replace(&format!("{a} years old"), &format!("{wrong} years old")), format!("{name} is {a}, not {wrong}")));
        }
        let row = r.place_row(x.i("capital"));
        let truth = format!("{name} of {}, ruling since {}: {}{}.", x.s("title"), ruler.i("since"), if traits.is_empty() { "no marked traits".to_string() } else { join(&traits) }, age.map_or(String::new(), |a| format!("; aged {a}")));
        let heavy = ruler["child"].as_bool() == Some(true) || ruler["old"].as_bool() == Some(true);
        Some(cand("ruler", format!("ruler {}", ruler.i("id")), r.year, row, if heavy { 6.0 } else { 4.5 }, said, truth, muddles))
    }

    fn speaker(&mut self, row: Option<usize>) -> String {
        let towns = &self.r.towns;
        if towns.is_empty() {
            return "a wanderer".into();
        }
        let Some(row) = row else {
            let n = towns.len().min(5) as u64;
            return self.r.town_name(towns[self.g.below(n) as usize].i("id"));
        };
        let mut near: Vec<&Value> = towns.iter().collect();
        near.sort_by(|a, b| self.r.row_km(a.i("row") as usize, row).total_cmp(&self.r.row_km(b.i("row") as usize, row)).then(a.i("id").cmp(&b.i("id"))));
        let mut pool: Vec<&Value> = near.iter().take(4).copied().filter(|t| self.r.row_km(t.i("row") as usize, row) > 1.0).collect();
        if pool.is_empty() {
            pool = near.into_iter().take(1).collect();
        }
        self.r.town_name(pool[self.g.below(pool.len() as u64) as usize].i("id"))
    }

    fn pick(&mut self) -> Vec<Value> {
        let mut cands = self.candidates();
        for c in cands.iter_mut() {
            let age = self.r.year - c.year;
            c.score = c.weight + 2.0 * self.g.random() + if age < 60 { 3.0 } else if age < 200 { 2.0 } else { 0.0 };
        }
        cands.sort_by(|a, b| b.score.total_cmp(&a.score).then(a.source.cmp(&b.source)));
        let mut chosen: Vec<Cand> = Vec::new();
        let mut per: std::collections::BTreeMap<String, usize> = Default::default();
        let mut seen: BTreeSet<String> = BTreeSet::new();
        for c in cands {
            let group = if c.source.starts_with("event ") { "event".to_string() } else { c.kind.clone() };
            let most = if group == "event" { 3 } else if group == "deposit" || group == "now" { 1 } else { 2 };
            if seen.contains(&c.source) || per.get(&group).copied().unwrap_or(0) >= most {
                continue;
            }
            seen.insert(c.source.clone());
            *per.entry(group).or_default() += 1;
            chosen.push(c);
            if chosen.len() >= RUMOURS {
                break;
            }
        }
        chosen.sort_by(|a, b| (a.year, &a.source).cmp(&(b.year, &b.source)));
        let mut can: Vec<usize> = (0..chosen.len()).filter(|&n| !chosen[n].muddles.is_empty()).collect();
        self.g.shuffle(&mut can);
        let muddle: BTreeSet<usize> = can.into_iter().take(chosen.len() / 2).collect();
        let mut out = Vec::new();
        for (n, c) in chosen.iter().enumerate() {
            let (said, is_true, changed) = if muddle.contains(&n) && !c.muddles.is_empty() {
                let (s, w) = &c.muddles[self.g.below(c.muddles.len() as u64) as usize];
                (s.clone(), false, json!(w))
            } else {
                (c.said.clone(), true, Value::Null)
            };
            out.push(json!({"heard_in": self.speaker(c.row), "kind": c.kind, "source": c.source, "year": c.year, "truth": c.truth,
                "said": said, "true": is_true, "changed": changed}));
        }
        out
    }
}

pub fn rumours_data(r: &Region) -> Vec<Value> {
    let mut gods: Vec<String> = r.faiths.iter().filter(|f| f.yes("worships")).map(|f| f.s("worships").to_string()).collect::<BTreeSet<_>>().into_iter().collect();
    gods.sort();
    let mut x = Rumours { r, g: Stream::new(r.e.seed, "export.rumours", r.year, circle_key(r)), realm_names: r.realms.iter().map(|x| x.s("title").to_string()).collect(), gods };
    x.pick()
}

pub fn rumours(_r: &Region, told: &[Value]) -> String {
    let mut lines: Vec<String> = vec!["# Rumours".into(), String::new(),
        "What people in the region say. Each retells something in the history; about half are muddled in the telling. The key at the end says which, what really happened, and where in the history it is.".into(), String::new()];
    if told.is_empty() {
        lines.push("Nothing is told here: no one lives in the region, or nothing has happened.".into());
        lines.push(String::new());
        return lines.join("\n");
    }
    for (n, x) in told.iter().enumerate() {
        lines.push(format!("{}. “{}” — heard in {}.", n + 1, x.s("said"), x.s("heard_in")));
    }
    lines.push(String::new());
    lines.push("## Key (for the game master)".into());
    lines.push(String::new());
    for (n, x) in told.iter().enumerate() {
        let verdict = if x["true"].as_bool() == Some(true) { "True.".to_string() } else { format!("Muddled: {}.", x.s("changed")) };
        lines.push(format!("{}. {verdict} {} [{}]", n + 1, x.s("truth"), x.s("source")));
    }
    lines.join("\n") + "\n"
}
