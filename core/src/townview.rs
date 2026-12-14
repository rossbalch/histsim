//! The plan of one of the history's settlements: what its land, its people and its realm make of it, as the spec
//! `townplan::draw` takes (legacy/python/histsim/townview.py). Reading the history is done on the engine's thread; drawing is not.

use std::collections::BTreeMap;
use std::sync::Arc;

use serde_json::{json, Value};

use crate::engine::Engine;
use crate::frames::Frame;
use crate::rng::Stream;

const MOST: f64 = 50000.0; // the most people a plan lays out at true scale (a metre to the unit)
const GREATEST: f64 = 2_000_000.0; // the greatest city a plan draws; the people above MOST are drawn by making the scale wider

const NOUNS: [&str; 38] = [
    "river", "stone", "mountain", "earth", "sea", "tree", "sun", "water", "fire", "horse", "bird", "wind", "salt", "gold", "iron", "fish", "house", "road",
    "hill", "snow", "moon", "star", "wolf", "field", "wood", "dog", "bread", "seed", "night", "day", "king", "mother", "father", "old", "new", "red",
    "white", "black",
];
const ACCENTS: [&str; 8] = ["#8f3b2f", "#2f6a86", "#5c7a34", "#7b3f6e", "#b0792a", "#2f7a6a", "#a8452f", "#44588f"];

fn said(t: &str) -> &'static str {
    match t {
        "courts" => "houses round courts",
        "grid" => "streets laid out square",
        "rings" => "rings about a common",
        "halls" => "great halls",
        "domes" => "domed snow houses",
        _ => "winding lanes",
    }
}

fn ground(r: &str) -> &'static str {
    match r {
        "hills" => "hills",
        "mountain" => "a mountain valley",
        "canyon" => "a canyon",
        "dunes" => "dune country",
        "cavern" => "caverns under the mountain",
        _ => "level ground",
    }
}

fn crc32(data: &[u8]) -> u32 {
    let mut crc = 0xFFFF_FFFFu32;
    for &b in data {
        crc ^= u32::from(b);
        for _ in 0..8 {
            crc = if crc & 1 != 0 { (crc >> 1) ^ 0xEDB8_8320 } else { crc >> 1 };
        }
    }
    !crc
}

fn hash(parts: &[String]) -> u32 {
    crc32(parts.join(":").as_bytes())
}

/// Which way the sea lies from a place (a compass bearing), or None if there is none close by.
fn coast_bearing(e: &Engine, lat: f64, lon: f64) -> Option<f64> {
    let shape = e.bundle.shape("raster_water");
    let (high, wide) = (shape[0] as i64, shape[1] as i64);
    let water = e.bundle.u8s("raster_water");
    let cx = (((lon + 180.0) / 360.0 * wide as f64) as i64).rem_euclid(wide);
    let cy = (((90.0 - lat) / 180.0 * high as f64) as i64).clamp(0, high - 1);
    let narrow = lat.to_radians().cos().max(0.2);
    for reach in [2i64, 4, 8, 16, 32] {
        let span = (reach as f64 / narrow) as i64;
        let (mut count, mut north, mut east) = (0i64, 0.0, 0.0);
        for y in (cy - reach).max(0)..(cy + reach + 1).min(high) {
            for dx in -span..=span {
                if water[(y * wide + (cx + dx).rem_euclid(wide)) as usize] == 1 {
                    count += 1;
                    north += (cy - y) as f64;
                    east += dx as f64 * narrow;
                }
            }
        }
        if count >= 3.max(reach) && (north != 0.0 || east != 0.0) {
            let deg = east.atan2(north).to_degrees().rem_euclid(360.0);
            return Some((deg * 10.0).round_ties_even() / 10.0);
        }
    }
    None
}

/// How a people builds: its language family's way, as far as the land allows.
fn tradition(seed: i64, family: i64, temp: f64, rain: f64, delving: bool) -> &'static str {
    if delving {
        return "lanes";
    }
    let ways: &[&str] = if temp < -6.0 {
        return "domes";
    } else if temp < 3.0 {
        &["halls", "halls", "lanes", "grid"]
    } else if temp > 18.0 && rain < 400.0 {
        &["courts", "courts", "courts", "grid", "lanes"]
    } else if temp > 21.0 && rain > 1400.0 {
        &["rings", "rings", "lanes", "courts"]
    } else {
        &["lanes", "lanes", "lanes", "courts", "grid", "rings", "halls"]
    };
    ways[hash(&[seed.to_string(), "tradition".into(), family.to_string()]) as usize % ways.len()]
}

/// Words a town makes its street and quarter names of, in its own language.
fn words(e: &Engine, language: i64, seed: i64) -> Vec<String> {
    use crate::words::MEANINGS;
    if language < 0 || language as usize >= e.tongues.languages.len() {
        return vec![];
    }
    let at: Vec<usize> = NOUNS.iter().filter_map(|m| MEANINGS.iter().position(|x| x == m)).collect();
    let lid = language as usize;
    let lex = e.tongues.lexicon_of(lid);
    let ws = crate::wordcraft::words_of(&lex.0);
    let plain: Vec<String> = crate::views::spelt(e, lid, &ws, &at).into_iter().filter(|w| !w.is_empty()).collect();
    let mut order: Vec<usize> = (0..plain.len()).collect();
    let mut g = Stream::new(seed, "town/words", 0, 0);
    for i in (1..order.len()).rev() {
        order.swap(i, g.below(i as u64 + 1) as usize);
    }
    let (mut out, mut short): (Vec<String>, String) = (vec![], String::new());
    for i in order {
        let word = format!("{short}{}", plain[i]);
        if word.chars().count() < 4 {
            short = word; // (two short words make one name)
            continue;
        }
        short.clear();
        let mut c = word.chars();
        let name: String = c.next().map(|f| f.to_uppercase().collect::<String>()).unwrap_or_default() + c.as_str();
        if !out.contains(&name) {
            out.push(name);
        }
    }
    out.truncate(16);
    out
}

/// What the history remembers of a place up to a year: when it was first lived in, the most who lived there, and the
/// people and language that founded it.
fn past_of(frames: &BTreeMap<i64, Arc<Frame>>, settlement: usize, year: i64) -> (i64, f64, i64, i64) {
    let (mut founded, mut peak, mut species, mut language) = (year, 0.0f64, -1i64, -1i64);
    for (&when, frame) in frames {
        if when > year {
            break;
        }
        let Some(p) = frame.towns.iter().find(|p| p.id == settlement) else { continue };
        peak = peak.max(f64::from(p.size));
        if species < 0 {
            let rows = frame.rows();
            let pops: Vec<f32> = (0..frame.species).map(|s| frame.pop[s * rows + p.row]).collect();
            if pops.iter().sum::<f32>() > 0.0 {
                let best = pops.iter().enumerate().fold((0, f32::MIN), |b, (i, &v)| if v > b.1 { (i, v) } else { b }).0;
                founded = when;
                species = best as i64;
                language = i64::from(frame.language[p.row]);
            }
        }
    }
    (founded, peak, species, language)
}

/// (what to draw, what to say about it) for a lived-in settlement of the shown history.
pub fn spec_of(e: &Engine, frames: &BTreeMap<i64, Arc<Frame>>, frame: &Frame, settlement: usize) -> Result<Value, String> {
    let place = frame.towns.iter().find(|p| p.id == settlement).ok_or("nobody lives there in that year: only lived-in places have a plan")?;
    let (row, people) = (place.row, f64::from(place.size));
    let name = place.name.clone().filter(|n| !n.is_empty()).unwrap_or_else(|| format!("Settlement {settlement}"));
    let world = &e.world;
    let rows = frame.rows();
    let pop: Vec<f64> = (0..frame.species).map(|s| f64::from(frame.pop[s * rows + row])).collect();
    let total: f64 = pop.iter().sum();
    let species = if total > 0.0 {
        pop.iter().enumerate().fold((0, f64::MIN), |b, (i, &v)| if v > b.1 { (i, v) } else { b }).0
    } else {
        e.settlements.towns.get(settlement).map_or(0, |t| t.species)
    };
    let language = i64::from(frame.language[row]);
    let kind = &e.scenario.species[species.min(e.scenario.species.len() - 1)];
    let mut under = 0.0;
    if let (Some((share, _)), true) = (&frame.mining, total > 0.0) {
        under = (0..frame.species).map(|s| f64::from(share[s * rows + row]) / 255.0 * pop[s]).sum::<f64>() / total;
    }
    let (temp, rain) = (world.temp_year[row], world.rain_year[row]);
    let (relief_m, river) = (world.relief_m[row], world.river_q[row] >= 40.0);
    let (lat, lon) = (world.lat[row], world.lon[row]);
    let mut coast = if world.coast[row] { coast_bearing(e, lat, lon) } else { None };
    let relief = if under > 0.5 {
        coast = None;
        "cavern"
    } else if relief_m > 900.0 {
        "mountain"
    } else if rain < 250.0 && relief_m > 350.0 && river {
        "canyon"
    } else if rain < 150.0 && temp > 15.0 {
        "dunes"
    } else if relief_m > 300.0 {
        "hills"
    } else {
        "plain"
    };
    let cleared = frame.cleared.as_ref().map_or(0.0, |c| f64::from(c[row]) / 255.0);
    let wooded = if relief == "cavern" {
        0.35
    } else if e.woods.wooded[row] {
        0.06 + 0.55 * (1.0 - cleared)
    } else if rain > 600.0 {
        0.2
    } else {
        0.05
    };
    // the streets are the founders': laid their way, named in their tongue, and kept as long as the town
    let (founded, peak, mut first, mut tongue) = past_of(frames, settlement, frame.year);
    let peak = peak.max(people);
    if first < 0 {
        first = species as i64;
        tongue = language;
    }
    let (mut realm, mut capital) = (None, false);
    if e.scenario.kingdoms.enabled {
        if let Some((owner, _)) = &frame.realms {
            let o = i64::from(owner[row]);
            realm = (o >= 0).then_some(o);
            if let Some((realms, _)) = &frame.standing {
                capital = realms.iter().any(|r| r["capital"].as_i64() == Some(settlement as i64));
            }
        }
    }
    let seed = i64::from(hash(&[e.seed.to_string(), "town".into(), settlement.to_string()]));
    let family = if tongue >= 0 && (tongue as usize) < e.tongues.languages.len() { e.tongues.languages[tongue as usize].found.map_or(first, |f| f as i64) } else { first };
    let trad = tradition(e.seed, family, temp, rain, under > 0.5);
    // a city past MOST is laid out as one of MOST people, each drawn house standing for a block of them, and the scale
    // bar says so: `metres` metres to a unit of the plan
    let metres = (peak.max(people).min(GREATEST) / MOST).sqrt().max(1.0);
    let shown = (people.min(GREATEST) / (metres * metres)).max(40.0).min(MOST) as i64;
    let most = (peak.min(GREATEST) / (metres * metres)).max(40.0).min(MOST) as i64;
    let walls = capital || peak >= if e.scenario.kingdoms.enabled { 1500.0 } else { 3000.0 };
    let wet = world.wetland[row] > 0.4 && relief == "plain";
    let has_river = river && relief != "dunes";
    let r1 = |v: f64| (v * 10.0).round_ties_even() / 10.0;
    let r3 = |v: f64| (v * 1000.0).round_ties_even() / 1000.0;
    let accent = ACCENTS[(realm.unwrap_or(family).rem_euclid(ACCENTS.len() as i64)) as usize];
    let mut spec = json!({"name": name, "seed": seed % (1i64 << 31), "population": shown, "peak": most, "metres_per_unit": r3(metres), "temp": r1(temp), "rain": rain.round_ties_even(),
        "relief": relief, "wooded": r3(wooded), "wetland": wet, "coast": coast, "river": has_river, "capital": capital, "walls": walls,
        "tradition": trad, "accent": accent, "words": words(e, tongue, seed % (1i64 << 31))});
    spec["town"] = town_of(e, frame, settlement, tongue, realm);
    spec["works"] = work_names(e, tongue);
    if relief != "cavern" {
        spec["hills"] = json!(r3((relief_m / 900.0).max(0.05).min(1.0)));
    }
    if relief == "dunes" {
        spec["oasis"] = json!(coast.is_none());
    }
    if trad == "rings" && seed % 3 != 0 {
        spec["shape"] = json!("sprawl"); // (rings about a common, but not every such town a plain round)
    }
    let listed: Vec<String> = spec["town"]["known"].as_array().into_iter().flatten().filter_map(|t| t.as_str().map(String::from)).collect();
    let works: Vec<Value> = crate::townplan::works_of(&listed, shown as f64, spec["town"]["mine"].as_f64().unwrap_or(0.0)).into_iter().map(|(n, k)| json!([n, k])).collect();
    let about = json!({"works": works, "peoples": spec["town"]["peoples"].clone(), "faiths": spec["town"]["faiths"].clone(), "id": settlement, "name": name, "year": frame.year, "people": people.round_ties_even() as i64, "drawn": shown, "metres_per_unit": r3(metres), "founded": founded,
        "peak": peak.round_ties_even() as i64, "species": kind.name, "body": kind.body, "capital": capital,
        "language": if tongue >= 0 && (tongue as usize) < e.tongues.languages.len() { json!(e.tongues.languages[tongue as usize].name) } else { Value::Null },
        "ground": ground(relief), "building": said(trad), "walls": walls, "river": has_river, "coast": coast.is_some()});
    Ok(json!({"spec": spec, "about": about}))
}

/// What the town had learned and believed in the year drawn: the technologies it knew, and the faiths of its realm.
fn town_of(e: &Engine, frame: &Frame, settlement: usize, _tongue: i64, realm: Option<i64>) -> Value {
    let mut known: Vec<String> = Vec::new();
    if let (Some(econ), Some(k)) = (&frame.econ, frame.towns.iter().position(|p| p.id == settlement)) {
        if let (Some(eco), Some(have)) = (&e.economy, econ.know.get(k)) {
            known = have.iter().enumerate().filter(|(_, &b)| b).map(|(t, _)| eco.tech_id(t)).collect();
        }
    }
    let mut faiths: Vec<String> = Vec::new();
    if let (Some((_, faith)), Some((_, living))) = (&frame.realms, &frame.standing) {
        let here = frame.towns.iter().find(|p| p.id == settlement).map(|p| i64::from(faith[p.row]));
        let name = |id: i64| living.iter().find(|f| f["id"].as_i64() == Some(id)).and_then(|f| f["name"].as_str().map(String::from));
        if let Some(h) = here.and_then(name) {
            faiths.push(h);
        }
        for f in living.iter().take(6) {
            if let Some(nm) = f["name"].as_str() {
                if !faiths.iter().any(|x| x == nm) && f["towns"].as_i64().unwrap_or(0) > 3 {
                    faiths.push(nm.to_string());
                }
            }
        }
        faiths.truncate(4);
    }
    let wealth = frame.econ.as_ref().zip(frame.towns.iter().position(|p| p.id == settlement)).and_then(|(c, k)| c.wealth.get(k)).map_or(0.4, |&w| f64::from(w) / 255.0);
    let row = frame.towns.iter().find(|p| p.id == settlement).map_or(0, |p| p.row);
    let rows = frame.rows();
    let magic = f64::from(frame.magic.get(row).copied().unwrap_or(0)) / 255.0;
    let mine = frame.mining.as_ref().map_or(0.0, |(_, out)| f64::from(out[row]) / 255.0);
    // the other peoples living there: a share of a tenth or more of the town
    let total: f64 = (0..frame.species).map(|s| f64::from(frame.pop[s * rows + row])).sum();
    let mut peoples: Vec<(String, f64)> = Vec::new();
    if total > 0.0 {
        let share: Vec<f64> = (0..frame.species).map(|s| f64::from(frame.pop[s * rows + row]) / total).collect();
        let main = share.iter().enumerate().fold((0, -1.0), |b, (i, &v)| if v > b.1 { (i, v) } else { b }).0;
        for (i, &v) in share.iter().enumerate() {
            if i != main && v >= 0.1 {
                if let Some(k) = e.scenario.species.get(i) {
                    peoples.push((k.name.clone(), (v * 100.0).round() / 100.0));
                }
            }
        }
        peoples.truncate(2);
    }
    // the regime of its realm that year, and what befell it in the last century and a half: plague, hard years, sack, razing, capture
    let regime = realm.and_then(|r| {
        frame.standing.as_ref()?.0.iter().find(|x| x["id"].as_i64() == Some(r)).and_then(|x| x["regime"].as_str().map(String::from))
    });
    let mut events: Vec<Value> = Vec::new();
    let log = &e.realms.annals.log;
    for &i in e.realms.annals.about_settlement(settlement) {
        let rec = &log[i];
        let age = frame.year - rec.year;
        if !(0..=150).contains(&age) || !matches!(rec.kind, "plague" | "struck" | "sacked" | "razed" | "taken" | "battle") {
            continue;
        }
        let loss = rec.figures["loss"].as_f64().or_else(|| rec.figures["share"].as_f64()).unwrap_or(0.0);
        if rec.kind == "struck" && loss < 0.2 {
            continue;
        }
        let cause = rec.figures["event_type"].as_str().unwrap_or("");
        events.push(json!([rec.kind, rec.year, (loss * 100.0).round() / 100.0, cause]));
    }
    events.sort_by_key(|v| std::cmp::Reverse(v[1].as_i64().unwrap_or(0)));
    events.truncate(6);
    json!({"year": frame.year, "known": known, "faiths": faiths, "regime": regime, "events": events, "wealth": (wealth * 100.0).round() / 100.0, "magic": (magic * 100.0).round() / 100.0,
        "mine": (mine * 100.0).round() / 100.0, "peoples": peoples})
}

/// The names of the town's works in its own language: the two meanings a work is made of, spoken together.
fn work_names(e: &Engine, language: i64) -> Value {
    use crate::words::MEANINGS;
    let mut out = serde_json::Map::new();
    if language < 0 || language as usize >= e.tongues.languages.len() {
        return Value::Object(out);
    }
    let mut meanings: Vec<&str> = Vec::new();
    let extra = [("market", ("trade", "field")), ("temple", ("sky", "home")), ("fish_market", ("fish", "trade"))];
    for m in crate::townplan::WORKS.iter().map(|w| w.mean).chain(extra.iter().map(|x| x.1)) {
        for x in [m.0, m.1] {
            if !meanings.contains(&x) {
                meanings.push(x);
            }
        }
    }
    let at: Vec<usize> = meanings.iter().map(|m| MEANINGS.iter().position(|x| x == m).unwrap_or(usize::MAX)).collect();
    let usable: Vec<usize> = at.iter().copied().filter(|&i| i != usize::MAX).collect();
    let lid = language as usize;
    let lex = e.tongues.lexicon_of(lid);
    let ws = crate::wordcraft::words_of(&lex.0);
    let spelt = crate::views::spelt(e, lid, &ws, &usable);
    let say = |m: &str| -> Option<String> {
        let i = meanings.iter().position(|x| *x == m)?;
        let j = usable.iter().position(|&u| u == at[i])?;
        Some(spelt.get(j)?.clone()).filter(|w| !w.is_empty())
    };
    let cap = |w: String| {
        let mut c = w.chars();
        c.next().map(|f| f.to_uppercase().collect::<String>()).unwrap_or_default() + c.as_str()
    };
    let pairs = crate::townplan::WORKS.iter().map(|w| (w.id, w.mean)).chain(extra.iter().map(|x| (x.0, x.1)));
    for (id, (a, b)) in pairs {
        if let (Some(x), Some(y)) = (say(a), say(b)) {
            out.insert(id.to_string(), json!(cap(format!("{x}{y}"))));
        }
    }
    Value::Object(out)
}
