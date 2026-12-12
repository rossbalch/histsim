//! Emblems and signs told in plain words, from the choices and facts culture.rs keeps (histsim/sim/culture_words.py).

use serde_json::{json, Value};

use crate::engine::Engine;

pub fn colour(name: &str) -> String {
    match name {
        "root red" => "red",
        "deep blue" => "dark blue",
        "leaf blue" => "blue",
        "gall black" => "black",
        "leaf green" => "green",
        "weed yellow" => "yellow",
        "sea purple" => "purple",
        "insect crimson" => "crimson",
        "flower saffron" => "saffron",
        "lichen violet" => "violet",
        "bark brown" => "brown",
        "undyed" => "white",
        other => other,
    }
    .to_string()
}

pub fn charge_words(kind: &str) -> String {
    match kind {
        "flame" => "a flame",
        "burning peak" => "a burning peak",
        "standing stone" => "a standing stone",
        "gusts" => "three gusts of wind",
        "sun" => "a rayed sun",
        "full moon" => "a full moon",
        "stars" => "a cluster of stars",
        "horn" => "a horn",
        "bird" => "a bird",
        "hound" => "a hound",
        "snake" => "a snake",
        "fish" => "a fish",
        "tree" => "a tree",
        "flower" => "a flower",
        "bone" => "a bone",
        "drop" => "a drop of blood",
        "heart" => "a heart",
        "hand" => "an open hand",
        "eye" => "an eye",
        "river" => "a wavy band",
        "peaks" => "three peaks",
        "salt" => "salt crystals",
        "snow crystal" => "a snow crystal",
        "rain" => "a cloud raining",
        "cloud" => "a cloud",
        "sheaf" => "a sheaf of grain",
        "spearhead" => "a spearhead",
        "hammer" => "a hammer",
        "arrow" => "an arrow",
        "ring" => "a ring",
        "tower" => "a tower",
        "waves" => "waves",
        "furrows" => "furrows",
        "island" => "an island",
        "broken chain" => "a broken chain",
        "reeds" => "reeds",
        "ship" => "a ship",
        other => other,
    }
    .to_string()
}

fn division_words(d: &str) -> &'static str {
    match d {
        "per pale" => "parted down the middle",
        "per fess" => "parted across",
        "per bend" => "parted slantwise",
        "chevron" => "parted like a valley",
        "mount" => "with a hill below",
        "furrows" => "with furrowed ground below",
        "waves" => "with waves below",
        _ => "parted",
    }
}

fn land_words(feature: &str) -> &'static str {
    match feature {
        "volcano" => "the fire mountain near",
        "mountain" => "the mountains about",
        "coast" => "the sea by",
        "river" => "the river at",
        "marsh" => "the marshes of",
        "forest" => "the forests about",
        "snow" => "the snows about",
        "dry" => "the dry lands about",
        "herding" => "the herds of",
        "plain" => "the fields of",
        _ => "the land about",
    }
}

fn faith_why(why: &str) -> &'static str {
    match why {
        "eruption" => " after an eruption",
        "curse_winter" => " in a cursed winter",
        "wild_surge" => " after a surge of wild magic",
        "plague" => " in a time of plague",
        "drought" => " in a drought",
        "war" => " in a time of war",
        "wonder" => " where magic ran strong",
        "sea" => " by the sea",
        _ => "",
    }
}

fn upper(text: &str) -> String {
    let mut c = text.chars();
    c.next().map(|f| f.to_uppercase().collect::<String>()).unwrap_or_default() + c.as_str()
}

fn s<'a>(v: &'a Value, key: &str) -> &'a str {
    v[key].as_str().unwrap_or("")
}

fn faith_name(e: &Engine, f: i64) -> Option<String> {
    usize::try_from(f).ok().and_then(|k| e.realms.belief.faiths.get(k)).map(|x| x.name.clone())
}

/// The arms described: field, charge, and whatever was added since.
pub fn blazon(e: &Engine, arms: &Value) -> String {
    let field = colour(s(arms, "field"));
    let division = arms["division"].as_str().filter(|d| !d.is_empty()).unwrap_or("plain");
    let mut parts: Vec<String> = Vec::new();
    if matches!(division, "mount" | "furrows" | "waves") {
        let below = match division {
            "mount" => "a hill",
            "furrows" => "furrowed ground",
            _ => "waves",
        };
        parts.push(format!("{}, with {below} of {} below", upper(&field), colour(s(arms, "field2"))));
    } else if division != "plain" {
        parts.push(format!("{} and {}, {}", upper(&field), colour(s(arms, "field2")), division_words(division)));
    } else {
        parts.push(upper(&field));
    }
    parts.push(format!("{} in {}", charge_words(s(&arms["charge"], "kind")), colour(s(&arms["charge"], "tint"))));
    let chief = &arms["chief"];
    if chief.is_object() {
        let faith = chief["faith"].as_i64().and_then(|f| faith_name(e, f)).map(|n| format!(", the sign of the {n} faith")).unwrap_or_default();
        parts.push(format!("a band of {} above bearing {} in {}{faith}", colour(s(chief, "field")), charge_words(s(chief, "kind")), colour(s(chief, "tint"))));
    }
    let quarter = &arms["quarter"];
    if quarter.is_object() {
        parts.push(format!("in the corner, {} in {} on {}", charge_words(s(quarter, "kind")), colour(s(quarter, "tint")), colour(s(quarter, "field"))));
    }
    if let Some(b) = arms["border"].as_str().filter(|b| !b.is_empty()) {
        parts.push(format!("a border of {}", colour(b)));
    }
    if arms["mark"].as_str() == Some("label") {
        parts.push("a label of three points".into());
    }
    parts.join("; ") + "."
}

struct Names<'a>(&'a Engine<'a>);

impl Names<'_> {
    fn realm(&self, r: i64) -> String {
        self.0.realms.realms.get(r.max(0) as usize).map_or_else(|| "another realm".into(), |x| x.name.clone())
    }
    fn ruler(&self, id: i64) -> String {
        self.0.realms.rulers.get(id.max(0) as usize).map_or_else(|| "a ruler".into(), crate::snapshot::ruler_name)
    }
    fn town(&self, i: i64) -> String {
        match usize::try_from(i).ok().and_then(|k| self.0.town_names.get(k)).and_then(|n| n.as_ref()) {
            Some(n) => n.name.clone(),
            None if i >= 0 && (i as usize) < self.0.settlements.towns.len() => "an unnamed town".into(),
            None => "a town now unknown".into(),
        }
    }
    fn faith(&self, f: i64) -> String {
        faith_name(self.0, f).map_or_else(|| "another faith".into(), |n| format!("the {n} faith"))
    }
}

fn reason(names: &Names, fact: &Value, arms: &Value, r: usize) -> String {
    let e = names.0;
    let kind = fact[0].as_str().unwrap_or("");
    let charge = charge_words(s(&arms["charge"], "kind"));
    let i = |k: usize| fact[k].as_i64().unwrap_or(-1);
    let division = division_words(s(arms, "division"));
    match kind {
        "name" => {
            let (word, role) = (fact[1].as_str().unwrap_or(""), fact[2].as_str().unwrap_or(""));
            let meaning = &e.realms.realms[r].meaning;
            match role {
                "colour" => format!("a {} field, for its name means “{meaning}”", colour(s(arms, "field"))),
                "division" => format!("the field {division} for the “{word}” of its name"),
                _ => format!("{charge} for the “{word}” of its name, “{meaning}”"),
            }
        }
        "cloth" => {
            let lid = i(1);
            let people = if lid >= 0 && (lid as usize) < e.tongues.languages.len() { format!("the {}", e.tongues.languages[lid as usize].name) } else { "its people".into() };
            format!("the colours of the finest cloth of {people}")
        }
        "founder" => {
            let gloss = e.realms.rulers.get(i(1).max(0) as usize).map_or("", |x| x.meaning.as_str());
            format!("{charge} for its founder {}, whose name means “{gloss}”", names.ruler(i(1)))
        }
        "land" => {
            let (feature, role) = (fact[1].as_str().unwrap_or(""), fact[3].as_str().unwrap_or(""));
            let what = if role == "charge" { charge.clone() } else { format!("the field {division}") };
            format!("{what} for {} {}", land_words(feature), names.town(i(2)))
        }
        "seat" => format!("{charge} for its seat, {}", names.town(i(1))),
        "faith" => format!("above, the sign of {}, which its founder {} zealously kept", names.faith(i(1)), names.ruler(i(2))),
        "rising" => format!("a broken chain, for it won its freedom from {} in a rising", names.realm(i(1))),
        "split" => format!("the arms of {}, from which it broke away in civil war, with their colours reversed and a border added", names.realm(i(1))),
        "heir" => format!("{charge} of {}, from whose fall it rose, with a label as the mark of a younger line", names.realm(i(1))),
        _ => String::new(),
    }
}

/// Why a realm's arms look as they do: each version (to `year`) with the recorded facts behind it.
pub fn arms_story(e: &Engine, r: i64, year: i64) -> Vec<Value> {
    let names = Names(e);
    let mut out = Vec::new();
    for v in e.culture.arms.get(&r).into_iter().flatten() {
        if v["year"].as_i64().unwrap_or(0) > year {
            break;
        }
        let (arms, facts) = (&v["arms"], v["facts"].as_array().cloned().unwrap_or_default());
        let kind = facts.first().and_then(|f| f[0].as_str()).unwrap_or("");
        let first = facts.first().cloned().unwrap_or(Value::Null);
        let text = match kind {
            "house" => {
                let how = match first[2].as_str().unwrap_or("") {
                    "usurper" => "by force",
                    "chosen" => "chosen after a crisis of succession",
                    _ => "",
                };
                format!(
                    "{} took the throne {how} and began a new house, which bore {} in {} instead of {}",
                    names.ruler(first[1].as_i64().unwrap_or(-1)), charge_words(s(&arms["charge"], "kind")), colour(s(&arms["charge"], "tint")),
                    colour(first[3].as_str().unwrap_or(""))
                )
            }
            "converted" => format!(
                "Under {}, zealous in it, the realm took up {} and set its sign above",
                names.ruler(first[2].as_i64().unwrap_or(-1)), names.faith(first[1].as_i64().unwrap_or(-1))
            ),
            "put away" => {
                let (old, new) = (first[1].as_i64().unwrap_or(-1), first[2].as_i64().unwrap_or(-1));
                let a = if old >= 0 { format!("The realm left {}", names.faith(old)) } else { "The realm changed its faith".to_string() };
                let b = if new >= 0 { format!(" for {}", names.faith(new)) } else { String::new() };
                format!("{a}{b}, and the old sign was taken down")
            }
            "conquest" => {
                let q = &arms["quarter"];
                format!(
                    "Having conquered {}, it set {} from the arms of {} in the corner",
                    names.realm(first[1].as_i64().unwrap_or(-1)), charge_words(s(q, "kind")), names.realm(first[1].as_i64().unwrap_or(-1))
                )
            }
            "empire" => "It became an empire, and a gold border was added".to_string(),
            _ => {
                let seat = e.realms.realms[r as usize].first_capital as i64;
                let why: Vec<String> = facts.iter().map(|f| reason(&names, f, arms, r as usize)).filter(|x| !x.is_empty()).collect();
                format!("Founded at {}, it took its arms: {}", names.town(seat), why.join("; "))
            }
        };
        out.push(json!({"year": v["year"], "text": text + ".", "blazon": blazon(e, arms)}));
    }
    out
}

/// Why a faith's sign looks as it does.
pub fn sign_story(e: &Engine, f: i64) -> Vec<Value> {
    let names = Names(e);
    let Some(entry) = e.culture.signs.get(&f) else { return vec![] };
    let fact = &entry["facts"][0];
    let sign = &entry["sign"];
    let text = if fact[0].as_str() == Some("faith split") {
        format!("It split from {} at {}, and kept that faith's sign within another ring.", names.faith(fact[1].as_i64().unwrap_or(-1)), names.town(fact[2].as_i64().unwrap_or(-1)))
    } else {
        let (why, i, event, worships) = (fact[1].as_str().unwrap_or(""), fact[2].as_i64().unwrap_or(-1), fact[3].as_i64().unwrap_or(-1), fact[4].as_str().unwrap_or(""));
        let named = usize::try_from(event).ok().and_then(|k| e.events.log.get(k)).map(|x| x.name.clone()).filter(|n| !n.is_empty());
        let cause = match named {
            Some(name) => format!(" after {}", name.strip_prefix("The ").map_or(name.clone(), |rest| format!("the {rest}"))),
            None => faith_why(why).to_string(),
        };
        let three = if sign["count"].as_i64().unwrap_or(1) >= 3 { " three times over" } else { "" };
        format!(
            "{} arose at {}{cause}; it worships {worships}, so its sign is {}{three} in {} on {}.",
            upper(&names.faith(f)), names.town(i), charge_words(s(sign, "kind")), colour(s(sign, "tint")), colour(s(sign, "field"))
        )
    };
    vec![json!({"year": entry["year"], "text": text})]
}
