//! Emblems and signs told in plain words, from the choices and facts culture.rs keeps (legacy/python/histsim/sim/culture_words.py).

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
        usize::try_from(r).ok().and_then(|k| self.0.realms.realms.get(k)).map_or_else(|| "another realm".into(), |x| x.name.clone())
    }
    fn ruler(&self, id: i64) -> String {
        usize::try_from(id).ok().and_then(|k| self.0.realms.rulers.get(k)).map_or_else(|| "a ruler".into(), crate::snapshot::ruler_name)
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
            let gloss = usize::try_from(i(1)).ok().and_then(|k| e.realms.rulers.get(k)).map_or("", |x| x.meaning.as_str());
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

// ── dress ──
fn dye_how(name: &str) -> &'static str {
    match name {
        "undyed" => "the plain colour of the cloth", "ochre" => "earth ochre", "bark brown" => "bark and nutshell",
        "root red" => "a red dye from roots", "leaf blue" => "a blue dye from leaves", "deep blue" => "a deep blue from the leaves of hot lands",
        "weed yellow" => "a yellow dye from weeds", "lichen violet" => "lichen scraped from rocks", "gall black" => "oak galls and iron",
        "leaf green" => "blue dyed over yellow", "sea purple" => "sea snails, a few drops a shell", "insect crimson" => "dried scale insects",
        "flower saffron" => "the threads of a flower", _ => "",
    }
}

fn material_words(x: &str) -> &'static str {
    match x { "fur" => "furs", "hide" => "worked hide", "wool" => "wool", "felt" => "felt", "linen" => "linen", "cotton" => "cotton", "bark cloth" => "beaten bark cloth", _ => "cloth" }
}

fn cut_words(x: &str) -> &'static str {
    match x {
        "tunic" => "a tunic with a round neck", "wrap" => "a length of cloth wrapped about the body and over one shoulder", "robe" => "a long robe slit at the neck",
        "crossed" => "a coat crossed over at the front", "poncho" => "a broad cloth with a hole for the head", "laced" => "a shirt laced at the front",
        "collared" => "a coat with a standing collar", "parka" => "a hooded coat trimmed with fur", "mantle" => "little but a short cape or collar over bare shoulders",
        "cloak" => "a cloak pinned at the shoulder", _ => "a garment",
    }
}

fn pattern_words(x: &str) -> &'static str {
    match x {
        "plain" => "plain cloth", "border" => "plain cloth with a woven border", "bands" => "cloth banded across", "stripes" => "striped cloth",
        "checks" => "cloth woven in checks", "dots" => "dotted cloth", "zigzag" => "cloth with a band of zigzags", "chevrons" => "cloth woven in chevrons",
        "lozenges" => "cloth woven in lozenges", _ => "cloth",
    }
}

fn head_words(x: &str) -> &'static str {
    match x {
        "none" => "nothing on their heads", "cap" => "soft caps", "brimmed hat" => "broad-brimmed hats", "headcloth" => "cloths over the head against the sun",
        "wound cloth" => "cloth wound about the head", "hood" => "hoods", "fur hat" => "fur hats", "headband" => "bands about the brow", _ => "headgear",
    }
}

fn fine_head_words(x: &str) -> &'static str {
    match x {
        "none" => "nothing on their heads", "circlet" => "a circlet of metal", "tall hat" => "a tall hat", "plumes" => "a band with plumes set at one side",
        "headcloth" => "a fine cloth over the head", "wound cloth" => "fine cloth wound about the head", "fur hat" => "a hat of fine fur", _ => "a headdress",
    }
}

fn hair_words(x: &str) -> &'static str {
    match x {
        "cropped" => "cropped close", "short" => "short", "swept" => "swept to one side", "shaved" => "shaved", "long" => "long and loose",
        "bob" => "cut level at the jaw", "braids" => "in braids", "bun" => "in a bun", "topknot" => "in a knot on top", "round" => "full and round",
        "locs" => "in locks", "tail" => "tied in a tail", "cornrows" => "braided close to the head", "parted" => "parted and combed", _ => "as they please",
    }
}

fn beard_words(x: &str) -> &'static str {
    match x { "full" => "full beards", "trimmed" => "trimmed beards", "shaven" => "shaven chins", _ => "beards as they please" }
}

fn ornament_words(x: &str) -> &'static str {
    match x { "none" => "little ornament", "earrings" => "earrings", "beads" => "strings of beads", "neck ring" => "neck rings", "hair ornaments" => "pins and beads in the hair", _ => "ornament" }
}

fn fastening_words(x: &str) -> &'static str {
    match x { "pin" => "a pin at the shoulder", "sash" => "a sash", "toggles" => "toggles", "laces" => "laces", "belt" => "a belt", "knot" => "a knot", _ => "a fastening" }
}

fn paint_words(x: &str) -> &'static str {
    match x {
        "none" => "no paint", "cheek bars" => "bars painted on the cheeks", "dotted cheeks" => "dots painted under the eyes",
        "lined eyes" => "dark lines about the eyes against the glare", "ochre cheeks" => "ochre rubbed on the cheeks", "brow dots" => "a row of dots across the brow", _ => "paint",
    }
}

fn fine_cut_words(x: &str) -> &'static str {
    match x {
        "robe" => "long robes", "cloak" => "cloaks over their tunics", "collared" => "coats with standing collars", "crossed" => "coats crossed over at the front",
        "mantle" => "broad collars of beads over bare shoulders", "parka" => "coats of fine fur", _ => "fine garments",
    }
}

fn who_words(x: &str) -> &'static str {
    match x { "all" => "everyone", "women" => "the women", "men" => "the men", "notables" => "notables on great days", _ => "some" }
}

fn up(text: &str) -> String {
    let mut c = text.chars();
    c.next().map_or_else(String::new, |f| f.to_uppercase().collect::<String>() + c.as_str())
}

fn joined(parts: &[String]) -> String {
    match parts.len() {
        0 => String::new(),
        1 => parts[0].clone(),
        n => format!("{} and {}", parts[..n - 1].join(", "), parts[n - 1]),
    }
}

/// A style of home as something a people came to do.
pub fn dwelling_words(value: &str) -> String {
    match value {
        "delve" => "cut their homes into the mountain",
        "sylvan" => "raise their homes in the trees",
        "tide" => "build their homes on stilts over the water",
        "desert" => "build their homes in domes of plaster",
        "steppe" => "live in felt tents",
        _ => "build their homes in the common way",
    }
    .to_string()
}

/// One choice of dress as something a people came to do ("wear striped cloth", "go bareheaded").
fn doing(slot: &str, value: &str) -> String {
    match slot {
        "material" => format!("wear {}", material_words(value)),
        "cut" => format!("wear {}", cut_words(value)),
        "pattern" => format!("wear {}", pattern_words(value)),
        "fine_pattern" => format!("dress their notables in {}", pattern_words(value)),
        "colour" => format!("dye their cloth {} ({})", colour(value), dye_how(value)),
        "second" => format!("set {} ({}) beside it", colour(value), dye_how(value)),
        "accent" => format!("trim it in {} ({})", colour(value), dye_how(value)),
        "fine_colour" => format!("dye their finest cloth {} ({})", colour(value), dye_how(value)),
        "fine_second" => format!("set {} ({}) beside it in their finest cloth", colour(value), dye_how(value)),
        "head" => if value == "none" { "go bareheaded".into() } else { format!("wear {}", head_words(value)) },
        "head_who" => if value == "all" { "have everyone wear the headgear".into() } else { format!("leave headgear to {}", who_words(value)) },
        "hair_f" | "hair_m" => format!("have {} wear their hair {}", if slot == "hair_f" { "women" } else { "men" }, hair_words(value)),
        "beard" => format!("keep {}", beard_words(value)),
        "ornament" => if value == "none" { "go without ornament".into() } else { format!("wear {}", ornament_words(value)) },
        "metal" | "fine_metal" => format!("make their {}ornaments of {value}", if slot == "fine_metal" { "finest " } else { "" }),
        "fastening" => format!("hold their clothes with {}", fastening_words(value)),
        "paint" => if value == "none" { "go unpainted".into() } else { format!("wear {}", paint_words(value)) },
        "paint_who" => if value == "all" { "have everyone wear the paint".into() } else { format!("leave paint to {}", who_words(value)) },
        "fine_cut" => format!("dress their notables in {}", fine_cut_words(value)),
        "fine_head" => if value == "none" { "have their notables go bareheaded".into() } else { format!("give their notables {}", fine_head_words(value)) },
        "dwelling" => dwelling_words(value),
        _ => value.to_string(),
    }
}

fn stuff(pattern: &str, material: &str) -> String {
    let named = match material { "fur" => "fur", "hide" => "hide", "felt" => "felt", "bark cloth" => "bark cloth", _ => "cloth" };
    pattern_words(pattern).replacen("cloth", named, 1)
}

type Worn = std::collections::BTreeMap<&'static str, &'static str>;

fn ordinary_words(w: &Worn) -> String {
    let g = |k: &str| *w.get(k).unwrap_or(&"");
    let mut out = vec![format!("Everyday dress, of {}, is {}: {} in {} and {}, trimmed in {}, held with {}.", material_words(g("material")), cut_words(g("cut")),
        stuff(g("pattern"), g("material")), colour(g("colour")), colour(g("second")), colour(g("accent")), fastening_words(g("fastening")))];
    if g("head") != "none" {
        let who = if g("head_who") == "all" { "Everyone wears".to_string() } else { format!("{} wear", up(who_words(g("head_who")))) };
        out.push(format!("{who} {}.", head_words(g("head"))));
    }
    out.push(format!("Women wear their hair {}, men {}, and men keep {}.", hair_words(g("hair_f")), hair_words(g("hair_m")), beard_words(g("beard"))));
    if g("ornament") != "none" {
        out.push(format!("For ornament, {} of {}.", ornament_words(g("ornament")), g("metal")));
    }
    if g("paint") != "none" {
        let who = if g("paint_who") == "all" { "Everyone wears".to_string() } else { format!("{} wear", up(who_words(g("paint_who")))) };
        out.push(format!("{who} {}.", paint_words(g("paint"))));
    }
    out.join(" ")
}

fn notable_words(w: &Worn) -> String {
    let g = |k: &str| *w.get(k).unwrap_or(&"");
    let head = fine_head_words(g("fine_head")).replace("of metal", &format!("of {}", g("fine_metal")));
    format!("Notables wear {}, of {} in {} and {}{}, and ornaments of {}.", fine_cut_words(g("fine_cut")), pattern_words(g("fine_pattern")),
        colour(g("fine_colour")), colour(g("fine_second")), if g("fine_head") != "none" { format!(", {head}") } else { String::new() }, g("fine_metal"))
}

/// A people's dress as it stood in `year`, as slot -> choice (none: the people did not yet exist).
fn worn_at(e: &Engine, lid: usize, year: i64) -> Option<Worn> {
    let c = &e.culture;
    if lid >= c.wear.len() || c.born.get(lid).is_none_or(|b| b.0 > year) {
        return None;
    }
    let mut w: Worn = crate::culture::SLOTS.iter().enumerate().map(|(k, s)| (*s, c.wear[lid][k].unwrap_or(""))).collect();
    for ch in c.changes[lid].iter().rev() {
        if ch.year <= year {
            break;
        }
        w.insert(ch.slot, ch.old);
    }
    Some(w)
}

fn people_of(e: &Engine, lid: i64) -> String {
    usize::try_from(lid).ok().and_then(|l| e.tongues.languages.get(l)).map_or_else(|| "another people".into(), |l| format!("the {}", l.name))
}

/// How a people's dress came to be as it is (to `year`): its beginning, and each change with its cause.
fn dress_story(e: &Engine, lid: usize, year: i64) -> Vec<Value> {
    let c = &e.culture;
    let (born, parent) = c.born[lid];
    let changes: Vec<&crate::culture::Change> = c.changes[lid].iter().filter(|x| x.year <= year).collect();
    let parted: Vec<String> = changes.iter().filter(|x| x.how == "parted").map(|x| doing(x.slot, x.new)).collect();
    let text = if parent >= 0 {
        format!("They parted from {} and dressed as they did{}", people_of(e, parent), if parted.is_empty() { ".".to_string() } else { format!(", but came to {}.", joined(&parted)) })
    } else {
        format!("The first {} dressed as their land and means allowed.", e.tongues.languages[lid].name)
    };
    let mut out = vec![json!({"year": born, "text": text})];
    for x in changes {
        if x.how == "parted" {
            continue;
        }
        let mut text = format!("Came to {}", doing(x.slot, x.new));
        match x.how.as_str() {
            "trade" | "rule" | "neighbours" => {
                let by = match x.how.as_str() { "trade" => "through trade", "rule" => "their rulers", _ => "their neighbours" };
                text += &format!(", as {} did ({by})", people_of(e, x.source.as_i64().unwrap_or(-1)));
            }
            "land" if ["colour", "second", "accent", "fine_colour", "fine_second", "metal", "fine_metal"].contains(&x.slot) => {
                text += &format!(", as {} was no longer to be had", if x.slot.contains("metal") { x.old.to_string() } else { colour(x.old) });
            }
            "land" => text += &format!(", better suited to the {} land they lived in", x.source.as_str().unwrap_or("")),
            "dress" => {
                let worn = worn_at(e, lid, x.year).unwrap_or_default();
                match x.source.as_str().unwrap_or("") {
                    "cut" => text += &format!(", to go with {}", cut_words(worn.get("cut").copied().unwrap_or(""))),
                    "material" => text += &format!(", which suits their {} better", material_words(worn.get("material").copied().unwrap_or(""))),
                    src => text += &format!(", leaving hair {} to the {}", hair_words(x.old), if src == "hair_f" { "men" } else { "women" }),
                }
            }
            _ => text += ", as fashion changed",
        }
        out.push(json!({"year": x.year, "text": text + "."}));
    }
    out
}

/// A people's dress in words as it stood in a year: {ordinary, notable, history}.
pub fn dress_words(e: &Engine, lid: usize, year: i64) -> Option<Value> {
    let w = worn_at(e, lid, year)?;
    let homes = format!("They {}.", dwelling_words(w.get("dwelling").copied().unwrap_or("common")));
    Some(json!({"ordinary": format!("{} {homes}", ordinary_words(&w)), "notable": notable_words(&w), "history": dress_story(e, lid, year)}))
}
